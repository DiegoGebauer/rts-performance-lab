from stat import S_ISREG
from threading import Lock

from .errors import ApiError
from .repo import Repository
from .settings import Settings


class Capacity:
    """Una instancia por servidor, bajo exclusive_instance."""

    def __init__(self, settings: Settings, repo: Repository):
        self.settings = settings
        self.repo = repo
        self._lock = Lock()
        self._receiving: dict[str, int] = {}

    def reserve(self, job_id: str, declared: int | None) -> None:
        limits = self.settings
        # Content-Length incluye el multipart. Solo el archivo ocupa disco.
        size = limits.max_upload_bytes if declared is None else min(declared, limits.max_upload_bytes)
        with self._lock:
            if len(self._receiving) >= limits.max_concurrent_uploads:
                raise ApiError("capacity_exceeded")
            # Entre el commit y la liberación, el mismo trabajo figura en ambos.
            if len(self.repo.pending_job_ids().union(self._receiving)) >= limits.max_pending_jobs:
                raise ApiError("capacity_exceeded")
            used = sum(self._receiving.values())
            for path in limits.uploads.iterdir():
                if path.name in self._receiving:
                    continue
                try:
                    info = path.lstat()
                    if S_ISREG(info.st_mode):
                        used += info.st_size
                except FileNotFoundError:
                    # El worker ya terminó y descartó el archivo.
                    continue
            if used + size > limits.max_pending_bytes:
                raise ApiError("capacity_exceeded")
            self._receiving[job_id] = size

    def release(self, job_id: str) -> None:
        with self._lock:
            self._receiving.pop(job_id, None)
