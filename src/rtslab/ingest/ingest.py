"""Ingesta: escanear (solo lectura), copiar a data/raw, SHA-256, manifiesto, sin duplicados.

Fuente siempre en 'rb'. Duplicado = mismo SHA-256 (aunque cambie nombre o perfil). Copia atómica:
temporal -> verificación de hash -> os.replace; el manifiesto se reescribe atómicamente bajo un lock.
"""
import hashlib, json, os, re, shutil, time
from contextlib import contextmanager
from pathlib import Path

GAME_VER = re.compile(r"v(\d+\.\d+\.\d+\.\d+)")


def sha256(path, chunk=1 << 20):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while b := f.read(chunk):
            h.update(b)
    return h.hexdigest()


def scan(replay_dir):
    """Lista .aoe2record de un directorio (cualquier perfil: pasar otro replay_dir)."""
    return sorted(Path(replay_dir).rglob("*.aoe2record"), key=lambda p: p.stat().st_mtime)


def load_manifest(path):
    """Filas válidas del manifiesto. Una línea corrupta lanza ValueError (no se ignora en silencio)."""
    path = Path(path)
    if not path.exists():
        return []
    rows = []
    for n, l in enumerate(path.read_text(encoding="utf8").splitlines(), 1):
        if not l.strip():
            continue
        try:
            r = json.loads(l)
            assert {"name", "sha256", "match_id", "size"} <= r.keys() and Path(r["name"]).name == r["name"]  # sin rutas: el nombre es un archivo dentro de raw
        except Exception:
            raise ValueError(f"manifiesto corrupto en la línea {n}: {path}")
        rows.append(r)
    return rows


def verify(raw_dir, rows):
    """Problemas de integridad: copia ausente, tamaño o hash distintos del manifiesto."""
    bad = []
    for r in rows:
        p = Path(raw_dir) / r["name"]
        if not p.exists():
            bad.append((r["name"], "copia ausente"))
        elif p.stat().st_size != r["size"] or sha256(p) != r["sha256"]:
            bad.append((r["name"], "hash/tamaño no coincide con el manifiesto"))
    return bad


@contextmanager
def _lock(path):
    lock = Path(str(path) + ".lock")
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        raise RuntimeError(f"otra ingesta en curso (lock {lock}); bórralo si es residuo de una interrupción")
    try:
        yield
    finally:
        os.close(fd); lock.unlink(missing_ok=True)


def _write_manifest(path, rows):
    tmp = Path(str(path) + ".tmp")
    tmp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf8")
    os.replace(tmp, path)


def ingest(sources, raw_dir, manifest_path):
    """Copia fuentes nuevas (por hash) a raw_dir. Re-copia las que el manifiesto da por buenas pero faltan o están dañadas."""
    raw_dir = Path(raw_dir); raw_dir.mkdir(parents=True, exist_ok=True)
    with _lock(manifest_path):
        rows = load_manifest(manifest_path)
        broken = {n for n, _ in verify(raw_dir, rows)}
        by_hash = {r["sha256"]: r for r in rows}
        new = []
        for src in map(Path, sources):
            digest = sha256(src)
            known = by_hash.get(digest)
            if known and known["name"] not in broken:
                continue
            name = known["name"] if known else src.name
            dst = raw_dir / name
            if dst.exists() and not known:  # mismo nombre y otro contenido: nunca sobrescribir
                dst = raw_dir / f"{src.stem}.{digest[:8]}{src.suffix}"
                if dst.exists():
                    raise FileExistsError(dst)
            tmp = dst.with_name(dst.name + ".part")
            shutil.copyfile(src, tmp)
            if sha256(tmp) != digest:
                tmp.unlink(); raise IOError(f"copia no coincide con el original: {src.name}")
            os.replace(tmp, dst)
            if not known:
                m = GAME_VER.search(src.name)
                row = dict(name=dst.name, size=dst.stat().st_size, sha256=digest, match_id=digest[:16],
                           game_version=m.group(1) if m else None,
                           source_mtime=time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(src.stat().st_mtime)))
                rows.append(row); by_hash[digest] = row
            new.append(by_hash[digest])
            _write_manifest(manifest_path, rows)  # tras cada copia: una interrupción no deja copias sin registrar
    return new
