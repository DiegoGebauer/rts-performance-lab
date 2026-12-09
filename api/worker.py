import logging
import os
import shutil
import time
from collections.abc import Callable
from contextlib import contextmanager, suppress
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread

from .errors import ApiError
from .repo import Repository, Work
from .sandbox import run_analysis
from .schemas import MatchAnalysis, Reason, Unreadable
from .settings import Settings
from .version import signature

LOGGER = logging.getLogger(__name__)
AnalysisRunner = Callable[[Path, Path, Settings], MatchAnalysis | Unreadable]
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
    for directory in (settings.uploads, settings.tmp):
        directory.mkdir(mode=0o700, exist_ok=True)
        if directory.is_symlink() or getattr(directory, "is_junction", lambda: False)():
            raise RuntimeError("La API requiere directorios temporales propios.")
    retained = repo.recover(settings.uploads, signature())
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
    def __init__(self, settings: Settings, repo: Repository, runner: AnalysisRunner = run_analysis):
        self.settings = settings
        self.repo = repo
        self.runner = runner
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
        retain = False
        error = None
        match_id = None
        try:
            match_id = self.repo.find_match(work.sha, work.signature)
            if match_id is None:
                with analysis_directory(self.settings.tmp) as folder:
                    result = self.runner(source, folder, self.settings)
                    if isinstance(result, Unreadable):
                        details = " ".join(REASONS[reason] for reason in result.reasons)
                        raise ApiError("unreadable_recording", details or None)
                match_id = self.repo.save_match(work, result)
        except ApiError as exc:
            error = exc.detail
        except Exception:
            if work.attempts < 2 and source.is_file() and match_id is None:
                self.repo.retry_job(work.job_id)
                retain = True
                return
            if match_id is None:
                error = ApiError("analysis_failed").detail
        finally:
            if not retain:
                with suppress(OSError):
                    source.unlink(missing_ok=True)
        self.repo.finish_job(work.job_id, match_id=match_id, error=error)
