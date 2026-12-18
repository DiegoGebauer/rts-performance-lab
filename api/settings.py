import math
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
OUTPUT_LIMIT = 5 * 1024 * 1024


@dataclass(frozen=True)
class Settings:
    data_dir: Path = ROOT / "data" / "web"
    max_upload_bytes: int = 25 * 1024 * 1024
    max_header_inflated_bytes: int = 64 * 1024 * 1024
    analysis_timeout_s: float = 60
    analysis_memory_mb: int = 1024
    cors_origin: str = "http://localhost:3000"
    start_worker: bool = True
    assets_dir: Path | None = None
    catalog_dir: Path = ROOT / "data"
    engines: bool = True
    experimental: bool = False
    engine_timeout_s: float = 30
    max_concurrent_uploads: int = 4
    max_pending_jobs: int = 64
    max_pending_bytes: int = 2 * 1024**3
    upload_timeout_s: float = 120

    def __post_init__(self):
        object.__setattr__(self, "data_dir", self.data_dir.resolve())
        object.__setattr__(self, "catalog_dir", self.catalog_dir.resolve())
        if any((directory.parent.name.casefold(), directory.name.casefold()) == ("data", "app")
               for directory in (self.data_dir, *self.data_dir.parents)):
            raise ValueError("La API requiere una carpeta de datos propia.")
        if (min(self.max_upload_bytes, self.max_header_inflated_bytes, self.analysis_memory_mb) <= 0
                or any(type(value) is not int or value <= 0 for value in (
                    self.max_concurrent_uploads, self.max_pending_jobs, self.max_pending_bytes))
                or any(not math.isfinite(timeout) or timeout <= 0
                       for timeout in (self.analysis_timeout_s, self.engine_timeout_s, self.upload_timeout_s))):
            raise ValueError("Los límites de la API deben ser positivos y finitos.")
        if self.max_pending_bytes < self.max_upload_bytes:
            raise ValueError("El presupuesto de subidas debe admitir al menos un archivo de tamaño máximo.")
        origin = urlsplit(self.cors_origin)
        if (origin.scheme not in ("http", "https") or not origin.hostname or "*" in origin.netloc
                or origin.username is not None or origin.path or origin.query or origin.fragment):
            raise ValueError("Configura un único origen HTTP o HTTPS para la API.")

    @classmethod
    def from_env(cls):
        from rtslab.ui.assets import default

        defaults = cls()
        return cls(
            data_dir=Path(os.environ.get("RTSLAB_WEB_DATA_DIR", str(defaults.data_dir))),
            catalog_dir=Path(os.environ.get("RTSLAB_WEB_CATALOG_DIR", str(defaults.catalog_dir))),
            max_upload_bytes=int(os.environ.get("RTSLAB_WEB_MAX_UPLOAD_BYTES", defaults.max_upload_bytes)),
            upload_timeout_s=float(os.environ.get("RTSLAB_WEB_UPLOAD_TIMEOUT_S", defaults.upload_timeout_s)),
            max_concurrent_uploads=int(os.environ.get(
                "RTSLAB_WEB_MAX_CONCURRENT_UPLOADS", defaults.max_concurrent_uploads)),
            max_pending_jobs=int(os.environ.get("RTSLAB_WEB_MAX_PENDING_JOBS", defaults.max_pending_jobs)),
            max_pending_bytes=int(os.environ.get("RTSLAB_WEB_MAX_PENDING_BYTES", defaults.max_pending_bytes)),
            max_header_inflated_bytes=int(os.environ.get(
                "RTSLAB_WEB_MAX_HEADER_INFLATED_BYTES", defaults.max_header_inflated_bytes)),
            analysis_timeout_s=float(os.environ.get("RTSLAB_WEB_ANALYSIS_TIMEOUT_S", defaults.analysis_timeout_s)),
            analysis_memory_mb=int(os.environ.get("RTSLAB_WEB_ANALYSIS_MEMORY_MB", defaults.analysis_memory_mb)),
            cors_origin=os.environ.get("RTSLAB_WEB_CORS_ORIGIN", defaults.cors_origin),
            assets_dir=default().root,
            engines=os.environ.get("RTSLAB_WEB_ENGINES") != "0",
            experimental=os.environ.get("RTSLAB_WEB_EXPERIMENTAL") == "1",
            engine_timeout_s=float(os.environ.get("RTSLAB_WEB_ENGINE_TIMEOUT_S", defaults.engine_timeout_s)),
        )

    @property
    def uploads(self):
        return self.data_dir / "uploads"

    @property
    def tmp(self):
        return self.data_dir / "tmp"
