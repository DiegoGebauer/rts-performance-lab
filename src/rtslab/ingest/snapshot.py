"""Copia de solo lectura de una grabación, verificada antes de publicarse."""

import hashlib
import os
import stat
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from typing import NamedTuple

from .ingest import sha256


class ChangedWhileReading(OSError):
    """El origen cambió durante la copia."""


class Snapshot(NamedTuple):
    path: Path
    sha256: str
    size: int
    mtime_ns: int


_publish_lock = Lock()  # Serializa la comprobación y el renombrado entre hilos.


def snapshot_stable(
    src: str | os.PathLike[str], dst_dir: str | os.PathLike[str], chunk: int = 1 << 20,
) -> Snapshot:
    """Copia el origen y publica la instantánea completa con su SHA-256 como nombre."""
    if chunk <= 0:
        raise ValueError("chunk debe ser mayor que cero")
    src, dst_dir = Path(src), Path(dst_dir)
    before = src.stat()
    digest = hashlib.sha256()
    size = 0
    part = None
    try:
        with src.open("rb") as source:
            dst_dir.mkdir(parents=True, exist_ok=True)
            with NamedTemporaryFile(dir=dst_dir, suffix=".part", mode="wb", delete=False) as target:
                part = Path(target.name)
                while block := source.read(chunk):
                    target.write(block)
                    digest.update(block)
                    size += len(block)

        after = src.stat()
        if size != before.st_size or (after.st_size, after.st_mtime_ns) != (before.st_size, before.st_mtime_ns):
            raise ChangedWhileReading("El origen cambió durante la lectura.")

        hash_hex = digest.hexdigest()
        dst = dst_dir / f"{hash_hex}.aoe2record"
        snapshot = Snapshot(dst, hash_hex, size, before.st_mtime_ns)
        with _publish_lock:
            try:
                existing = dst.lstat()
            except FileNotFoundError:
                os.replace(part, dst)
                return snapshot
        if not stat.S_ISREG(existing.st_mode) or existing.st_size != size or sha256(dst, chunk) != hash_hex:
            raise FileExistsError(f"Ya existe un destino con otro contenido: {dst.name}")
        return snapshot
    finally:
        if part is not None:
            part.unlink(missing_ok=True)
