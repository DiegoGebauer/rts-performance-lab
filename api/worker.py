import logging
import os
import shutil
import time
from collections.abc import Callable
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from .engine_schemas import ENGINE_OUTPUTS, Engine, EngineOutput, Failure
from .errors import ApiError
from .repo import Repository, Work
from .sandbox import EngineFailure, run_analysis, run_engine
from .schemas import ChildAnalysis, Reason, StoredAnalysis, Unreadable
from .settings import Settings
from .version import signature

LOGGER = logging.getLogger(__name__)
AnalysisRunner = Callable[[Path, Path, Settings], ChildAnalysis | Unreadable]
EngineRunner = Callable[[Engine, Path, Path, Settings], EngineOutput]
REASONS: dict[Reason, str] = {
    "header": "El motor rechazó la cabecera.",
    "meta": "El motor no pudo leer los metadatos del cuerpo.",
    "body": "El motor no pudo leer el cuerpo de la grabación.",
    "inconsistent_header": "El motor no pudo validar la cabecera o su coherencia con el cuerpo.",
}


@contextmanager
def exclusive_instance(data_dir: Path):
    """Impide que otro servidor barra archivos mientras los usa esta instancia."""
    data_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (data_dir / "worker.lock").open("a+b") as lock:
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def sweep(settings: Settings, repo: Repository):
    try:
        _sweep(settings, repo)
    except OSError:
        raise RuntimeError("No se pudo limpiar el almacenamiento temporal.") from None


def _sweep(settings: Settings, repo: Repository):
    for directory in (settings.uploads, settings.tmp):
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or getattr(directory, "is_junction", lambda: False)():
            raise RuntimeError("La API requiere directorios temporales propios.")
    retained = repo.recover(settings.uploads, signature(), engines=settings.engines)
    for directory, keep in ((settings.uploads, retained), (settings.tmp, set())):
        for item in directory.iterdir():
            if item.name in keep:
                continue
            if getattr(item, "is_junction", lambda: False)():
                item.rmdir()
            elif item.is_symlink() or not item.is_dir():
                item.unlink()
            else:
                shutil.rmtree(item)


def discard_upload(source: Path):
    for attempt in range(2):
        try:
            source.unlink(missing_ok=True)
            return
        except OSError:
            if attempt:
                LOGGER.warning("No se pudo eliminar una subida. Se reintentará al iniciar.")
            else:
                time.sleep(0.05)


@contextmanager
def analysis_directory(root: Path):
    temp = TemporaryDirectory(prefix="analysis-", dir=root, ignore_cleanup_errors=True)
    folder = Path(temp.name)
    try:
        yield folder
    finally:
        # Windows puede conservar el directorio ocupado al terminar un proceso.
        with suppress(Exception):
            temp.cleanup()
        with suppress(Exception):
            if folder.exists():
                time.sleep(0.05)
                shutil.rmtree(folder, ignore_errors=True)


class Worker:
    def __init__(self, settings: Settings, repo: Repository, runner: AnalysisRunner = run_analysis,
                 engine_runner: EngineRunner = run_engine):
        self.settings = settings
        self.repo = repo
        self.runner = runner
        self.engine_runner = engine_runner
        self.stopped = Event()
        self.ready = Event()
        self.thread = Thread(target=self.run, name="rtslab-web-worker")

    def start(self):
        self.thread.start()

    def close(self):
        self.stopped.set()
        self.ready.set()
        self.thread.join()

    def notify(self):
        self.ready.set()

    def run(self):
        while not self.stopped.is_set():
            self.ready.clear()
            try:
                work = self.repo.claim_next()
                if work is not None:
                    self.process(work)
                    continue
            except Exception:
                LOGGER.error("Error en la cola de análisis local.")
            self.ready.wait(0.25)

    def process(self, work: Work):
        source = self.settings.uploads / work.job_id
        retain = True
        error = None
        match_id = None
        analysis = None
        try:
            try:
                match_id = self.repo.find_match(work.sha, work.signature)
                if work.identity_only and match_id is not None:
                    self.refresh_identity(work, match_id, source)
                if match_id is None:
                    with analysis_directory(self.settings.tmp) as folder:
                        result = self.runner(source, folder, self.settings)
                        if isinstance(result, Unreadable):
                            details = " ".join(REASONS[reason] for reason in result.reasons)
                            raise ApiError("unreadable_recording", details or None)
                    match_id = self.repo.save_match(work, result)
                    analysis = result.analysis
            except ApiError as exc:
                error = exc.detail
            except Exception:
                if work.attempts < 2 and source.is_file():
                    self.repo.retry_job(work.job_id)
                    return
                error = ApiError("analysis_failed").detail

            if match_id is not None and self.settings.engines:
                try:
                    if analysis is None:
                        analysis = self.repo.get_analysis(match_id, work.signature)
                    if analysis is not None:
                        self.process_engines(match_id, analysis, source)
                except Exception:
                    LOGGER.error("No se pudo preparar la ejecución de los motores.")
            try:
                self.repo.finish_job(work.job_id, match_id=match_id, error=error)
            except Exception:
                LOGGER.error("No se pudo guardar el resultado del trabajo.")
                if work.attempts < 2 and source.is_file():
                    self.repo.retry_job(work.job_id)
                    return
                self.repo.finish_job(work.job_id, error=ApiError("analysis_failed").detail)
            # Si tampoco se pudo persistir la recuperación, recover necesitará la entrada.
            retain = False
        finally:
            if not retain:
                discard_upload(source)

    def refresh_identity(self, work: Work, match_id: str, source: Path) -> None:
        result = None
        try:
            with analysis_directory(self.settings.tmp) as folder:
                candidate = self.runner(source, folder, self.settings)
                if isinstance(candidate, ChildAnalysis):
                    result = candidate
        except Exception:
            pass  # El análisis existente sigue disponible si la identificación falla.
        try:
            self.repo.refresh_recording_identity(work, match_id, result)
        except Exception:
            LOGGER.error("No se pudo completar la identidad de la grabación.")

    def process_engines(self, match_id: str, analysis: StoredAnalysis, source: Path):
        for engine in self.repo.pending_engines(match_id):
            if self.stopped.is_set():
                break
            outcome: EngineOutput | Failure
            if analysis.completeness.state != "complete":
                outcome = ENGINE_OUTPUTS[engine].model_validate(dict(
                    status="unsupported", reason="incomplete_match", catalog_id=None, start=None,
                    limitations=[], data=None,
                ))
            else:
                try:
                    with analysis_directory(self.settings.tmp) as folder:
                        outcome = self.engine_runner(engine, source, folder, self.settings)
                except EngineFailure as exc:
                    outcome = exc.reason
                except Exception:
                    outcome = "engine_error"
            try:
                self.repo.save_engine_result(match_id, engine, analysis, outcome)
            except Exception:
                LOGGER.error("No se pudo guardar el resultado del motor %s.", engine)
