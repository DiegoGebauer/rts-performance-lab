import asyncio
import logging
import sqlite3
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from threading import Lock
from typing import Annotated, cast, get_args
from uuid import uuid4

from fastapi import Depends, FastAPI, Path, Query, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException
from rtslab.analysis.player_performance import Filters, PerformanceReport
from rtslab.knowledge.catalog import load as load_catalog

from . import icons
from .capacity import Capacity
from .catalogs import name_build
from .engine_schemas import MapResponse, ProductionResponse, TacticalResponse
from .engine_views import coach_removals, engine_view
from .errors import ApiError
from .history import HistoryPage
from .investment import project_investment
from .names import named_event, named_military
from .performance import PerformanceService
from .progression import build_progression
from .repo import Repository, SQLiteRepository
from .review import compose_review
from .sandbox import run_analysis, run_engine
from .schemas import (
    API_VERSION, CONTRACT_VERSION, ID_PATTERN, AnalysisFields, BuildPage, ErrorResponse, Health, Identity,
    IdentityInput, JobStatus, MatchAnalysis, IconCategory, IconStatus, Investment, Profile, ProfileInput,
    RememberProfileInput, Review, Strategy, UploadResult, Version,
)
from .settings import Settings
from .validation import declared_length, receive_upload, validate_header
from .version import signature, versions
from .worker import AnalysisRunner, EngineRunner, Worker, discard_upload, exclusive_instance, sweep

LOGGER = logging.getLogger(__name__)
Identifier = Annotated[str, Path(pattern=ID_PATTERN)]
ERROR = {"model": ErrorResponse}
CAPACITY_ERROR = {**ERROR, "headers": {"Retry-After": {"schema": {"type": "integer"}}}}
UPLOAD_BODY = {"requestBody": {"required": True, "content": {"multipart/form-data": {"schema": {
    "type": "object", "required": ["file"], "properties": {"file": {"type": "string", "format": "binary"}},
}}}}}


def create_app(settings: Settings | None = None, *, runner: AnalysisRunner = run_analysis,
               engine_runner: EngineRunner = run_engine) -> FastAPI:
    config = settings if settings is not None else Settings.from_env()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        with exclusive_instance(config.data_dir):
            repo = SQLiteRepository(config.data_dir / "web.sqlite3", catalog_dir=config.catalog_dir)
            sweep(config, repo)
            app.state.capacity = Capacity(config, repo)
            worker = Worker(config, repo, runner, engine_runner)
            app.state.repo = repo
            app.state.performance = PerformanceService(config)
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
                       allow_methods=["GET", "POST", "PUT", "DELETE"], allow_headers=["Content-Type"])

    def require_local_origin(request: Request):
        origins = request.headers.getlist("origin")
        if origins and origins != [config.cors_origin]:
            raise ApiError("bad_request", "El origen de la petición no está permitido.")

    mutating = [Depends(require_local_origin)]

    @app.exception_handler(ApiError)
    async def api_error(_request: Request, exc: ApiError):
        # RFC 9110: 503 admite Retry-After; con 408 el servidor debería cerrar la conexión (el cuerpo quedó a medias).
        headers = {"capacity_exceeded": {"Retry-After": "5"}, "upload_timeout": {"Connection": "close"}}.get(exc.detail.code)
        return JSONResponse(ErrorResponse(error=exc.detail).model_dump(), status_code=exc.status, headers=headers)

    @app.exception_handler(RequestValidationError)
    async def invalid_parameter(_request: Request, _exc: RequestValidationError):
        detail = ApiError("bad_request", "La petición contiene parámetros o campos con un formato no válido.").detail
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
              responses={200: {"model": UploadResult}, 400: ERROR, 413: ERROR, 415: ERROR, 422: ERROR,
                         408: ERROR, 500: ERROR, 503: CAPACITY_ERROR},
              openapi_extra=UPLOAD_BODY, dependencies=mutating)
    async def upload(request: Request, response: Response) -> UploadResult:
        job_id = uuid4().hex
        source = config.uploads / job_id
        # Cancelar la espera no detiene el hilo. Solo el propietario limpia la entrada.
        handoff = Lock()
        started = cancelled = False
        capacity: Capacity = request.app.state.capacity

        def finish_upload(retained: bool = False) -> None:
            try:
                if not retained:
                    discard_upload(source)
            except Exception:
                LOGGER.warning("Falló la limpieza de una subida.")
            # release es idempotente incluso si el fallo ocurre después de retirar la reserva.
            for _ in range(2):
                try:
                    capacity.release(job_id)
                    break
                except Exception:
                    LOGGER.error("Falló la liberación de una reserva de subida.")

        def validate_and_queue() -> UploadResult:
            nonlocal started
            with handoff:
                if cancelled:
                    raise ApiError("bad_request")
                started = True
            retained = False
            try:
                validate_header(source, size, config.max_header_inflated_bytes)
                with handoff:
                    if cancelled:
                        raise ApiError("bad_request")
                repo: Repository = request.app.state.repo
                result = repo.create_job(job_id, sha, signature(), engines=config.engines, played_at=played_at)
                retained = result.job_id == job_id
                if retained:
                    request.app.state.worker.notify()
                return result
            finally:
                finish_upload(retained)

        reserved = False
        try:
            capacity.reserve(job_id, declared_length(request, config.max_upload_bytes))
            reserved = True
            deadline = asyncio.timeout(config.upload_timeout_s)
            try:
                async with deadline:
                    sha, size, played_at = await receive_upload(request, source, config.max_upload_bytes)
            except TimeoutError:
                if not deadline.expired():
                    raise
                raise ApiError("upload_timeout") from None
            result = await run_in_threadpool(validate_and_queue)
            if result.duplicate:
                response.status_code = 200
            return result
        except ApiError:
            raise
        except Exception:
            # Uvicorn registra la traza de las excepciones que salen de ASGI.
            LOGGER.error("Falló la preparación de una subida.")
            raise ApiError("analysis_failed") from None
        finally:
            with handoff:
                cancelled = True
            if reserved and not started:
                finish_upload()

    @app.get("/api/jobs/{job_id}", responses={404: ERROR, 422: ERROR, 500: ERROR})
    def get_job(job_id: Identifier, request: Request) -> JobStatus:
        repo: Repository = request.app.state.repo
        job = repo.get_job(job_id)
        if job is None:
            raise ApiError("not_found")
        return job

    @app.get("/api/history", responses={422: ERROR, 500: ERROR})
    def get_history(request: Request, offset: Annotated[int, Query(ge=0)] = 0,
                    limit: Annotated[int, Query(ge=1, le=100)] = 50) -> HistoryPage:
        repo: Repository = request.app.state.repo
        return repo.get_history(signature(), offset, limit)

    @app.get("/api/performance", responses={422: ERROR, 500: ERROR})
    def get_performance(request: Request, player: str | None = None, mode: str | None = None,
                        build: str | None = None, map: str | None = None) -> PerformanceReport:
        repo: Repository = request.app.state.repo
        service: PerformanceService = request.app.state.performance
        return service.report(repo, signature(), Filters(player, mode, build, map))

    @app.get("/api/matches/{match_id}", responses={404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def get_match(match_id: Identifier, request: Request) -> MatchAnalysis:
        repo: Repository = request.app.state.repo
        match = repo.get_report_data(match_id, signature())
        if match is None:
            raise ApiError("not_found")
        analysis, identity, build_rows, investment_orders = match
        build = name_build(analysis)
        catalog, catalog_state = None, "no_build"
        if build is not None:
            catalog, catalog_state = load_catalog(build, config.catalog_dir)
        removals = coach_removals(repo, match_id, analysis, config)
        orders = [order.model_dump() for order in investment_orders]
        composed = compose_review(analysis, identity, orders, build_rows, catalog, catalog_state,
                                  removals=removals)
        investment, strategy, report = composed.investment, composed.strategy, composed.report
        payload = {field: getattr(analysis, field) for field in AnalysisFields.model_fields}
        payload.update(military=named_military(analysis.military, catalog, orders),
                       timeline=[named_event(event, catalog) for event in analysis.timeline])
        return MatchAnalysis(**payload, contract_version=CONTRACT_VERSION, identity=identity,
                             investment=Investment.model_validate(project_investment(investment)),
                             progression=build_progression(analysis, orders, catalog, investment),
                             review=Review.model_validate(report),
                             strategy=Strategy.model_validate(dict(strategy, experimental=True)))

    @app.get("/api/matches/{match_id}/map", responses={404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def get_map(match_id: Identifier, request: Request) -> MapResponse:
        return engine_view(request.app.state.repo, match_id, "spatial", config, MapResponse)

    @app.get("/api/matches/{match_id}/tactical", responses={404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def get_tactical(match_id: Identifier, request: Request) -> TacticalResponse:
        return engine_view(request.app.state.repo, match_id, "tactical", config, TacticalResponse)

    @app.get("/api/matches/{match_id}/production", responses={404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def get_production(match_id: Identifier, request: Request) -> ProductionResponse:
        return engine_view(request.app.state.repo, match_id, "production", config, ProductionResponse)

    @app.get("/api/matches/{match_id}/build-order", responses={404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def get_build_order(match_id: Identifier, request: Request, player: int | None = None,
                        offset: Annotated[int, Query(ge=0)] = 0,
                        limit: Annotated[int, Query(ge=1, le=500)] = 200) -> BuildPage:
        repo: Repository = request.app.state.repo
        return repo.get_build_order(match_id, signature(), player, offset, limit)

    @app.put("/api/matches/{match_id}/identity", dependencies=mutating,
             responses={400: ERROR, 404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def put_identity(match_id: Identifier, data: IdentityInput, request: Request) -> Identity:
        repo: Repository = request.app.state.repo
        return repo.set_identity(match_id, signature(), data.player)

    @app.put("/api/matches/{match_id}/profile", dependencies=mutating,
             responses={400: ERROR, 404: ERROR, 409: ERROR, 422: ERROR, 500: ERROR})
    def remember_profile(match_id: Identifier, data: RememberProfileInput, request: Request) -> Identity:
        repo: Repository = request.app.state.repo
        return repo.remember_profile(match_id, signature(), data.player)

    @app.get("/api/profile", responses={500: ERROR})
    def get_profile(request: Request) -> Profile:
        repo: Repository = request.app.state.repo
        return repo.get_profile()

    @app.put("/api/profile", dependencies=mutating, responses={400: ERROR, 422: ERROR, 500: ERROR})
    def put_profile(data: ProfileInput, request: Request) -> Profile:
        repo: Repository = request.app.state.repo
        return repo.set_profile(data.profile_id)

    @app.delete("/api/profile", status_code=204, dependencies=mutating, responses={400: ERROR, 500: ERROR})
    def delete_profile(request: Request) -> Response:
        repo: Repository = request.app.state.repo
        repo.set_profile(None)
        return Response(status_code=204)

    def require_loopback(request: Request):
        if request.client is None or request.client.host not in ("127.0.0.1", "::1"):
            raise HTTPException(403)

    local_icon = [Depends(require_loopback), Depends(require_local_origin)]

    @app.get("/api/icons/status", dependencies=local_icon, responses={403: ERROR})
    def icon_status() -> IconStatus:
        return icons.status(config.assets_dir)

    @app.get("/api/icons/{category}", dependencies=local_icon, response_class=Response,
             responses={200: {"content": {mime: {"schema": {"type": "string", "format": "binary"}}
                                          for mime in icons.CONTENT_TYPES}},
                        400: ERROR, 403: ERROR, 404: ERROR, 422: ERROR})
    def icon(category: str, name: Annotated[str, Query(min_length=1, max_length=160)]) -> Response:
        if category not in get_args(IconCategory):
            raise ApiError("not_found")
        result = icons.read_icon(config.assets_dir, cast(IconCategory, category), name)
        if result is None:
            raise ApiError("not_found")
        content, mime = result
        return Response(content, media_type=mime, headers=icons.HEADERS)

    @app.get("/api/health")
    def health() -> Health:
        return Health(status="ok")

    @app.get("/api/version")
    def current_version() -> Version:
        return versions()

    return app
