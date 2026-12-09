import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated
from uuid import uuid4

from fastapi import FastAPI, Path, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException

from .errors import STATUS, ApiError
from .repo import Repository, SQLiteRepository
from .sandbox import run_analysis
from .schemas import (
    API_VERSION, ID_PATTERN, ErrorResponse, Health, JobStatus, MatchAnalysis, UploadResult, Version,
)
from .settings import Settings
from .validation import receive_upload, validate_header
from .version import signature, versions
from .worker import AnalysisRunner, Worker, exclusive_instance, sweep

Identifier = Annotated[str, Path(pattern=ID_PATTERN)]
ERROR = {"model": ErrorResponse}
UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}


def create_app(settings: Settings | None = None, *, runner: AnalysisRunner = run_analysis) -> FastAPI:
    config = settings if settings is not None else Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with exclusive_instance(config.data_dir):
            repo = SQLiteRepository(config.data_dir / "web.sqlite3")
            sweep(config, repo)
            worker = Worker(config, repo, runner)
            app.state.repo = repo
            app.state.worker = worker
            if config.start_worker:
                worker.start()
            try:
                yield
            finally:
                if config.start_worker:
                    await run_in_threadpool(worker.close)

    app = FastAPI(title="RTS Performance Lab API", version=API_VERSION, lifespan=lifespan,
                  docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=[config.cors_origin],
                       allow_methods=["GET", "POST"], allow_headers=["Content-Type"])

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError):
        return JSONResponse(ErrorResponse(error=exc.detail).model_dump(), status_code=STATUS[exc.detail.code])

    @app.exception_handler(RequestValidationError)
    async def invalid_parameter(_request: Request, _exc: RequestValidationError):
        detail = ApiError("bad_request", "El identificador no tiene el formato requerido.").detail
        return JSONResponse(ErrorResponse(error=detail).model_dump(), status_code=422)

    @app.exception_handler(HTTPException)
    async def http_error(_request: Request, exc: HTTPException):
        code = "not_found" if exc.status_code == 404 else "bad_request"
        detail = ApiError(code, "La petición no es válida." if code == "bad_request" else None).detail
        return JSONResponse(ErrorResponse(error=detail).model_dump(), status_code=exc.status_code, headers=exc.headers)

    @app.exception_handler(OSError)
    @app.exception_handler(sqlite3.Error)
    async def storage_error(_request: Request, _exc: Exception):
        detail = ApiError("analysis_failed").detail
        return JSONResponse(ErrorResponse(error=detail).model_dump(), status_code=500)

    @app.post("/api/uploads", status_code=202, response_model=UploadResult,
              responses={200: {"model": UploadResult}, 400: ERROR, 413: ERROR, 415: ERROR, 422: ERROR, 500: ERROR},
              openapi_extra=UPLOAD_BODY)
    async def upload(request: Request, response: Response) -> UploadResult:
        if request.headers.get("origin", config.cors_origin) != config.cors_origin:
            raise ApiError("bad_request", "El origen de la subida no está permitido.")
        job_id = uuid4().hex
        source = config.uploads / job_id
        retained = False
        try:
            sha, size = await receive_upload(request, source, config.max_upload_bytes)
            await run_in_threadpool(validate_header, source, size, config.max_header_inflated_bytes)
            repo: Repository = request.app.state.repo
            result = await run_in_threadpool(repo.create_job, job_id, sha, signature())
            retained = result.job_id == job_id
            if retained:
                request.app.state.worker.notify()
            if result.duplicate:
                response.status_code = 200
            return result
        finally:
            if not retained:
                source.unlink(missing_ok=True)

    @app.get("/api/jobs/{job_id}", responses={404: ERROR, 422: ERROR, 500: ERROR})
    def get_job(job_id: Identifier, request: Request) -> JobStatus:
        repo: Repository = request.app.state.repo
        job = repo.get_job(job_id)
        if job is None:
            raise ApiError("not_found")
        return job

    @app.get("/api/matches/{match_id}", responses={404: ERROR, 422: ERROR, 500: ERROR})
    def get_match(match_id: Identifier, request: Request) -> MatchAnalysis:
        repo: Repository = request.app.state.repo
        match = repo.get_match(match_id, signature())
        if match is None:
            raise ApiError("not_found")
        return match

    @app.get("/api/health")
    def health() -> Health:
        return Health(status="ok")

    @app.get("/api/version")
    def current_version() -> Version:
        return versions()

    return app
