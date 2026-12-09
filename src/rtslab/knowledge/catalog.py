"""Catálogo local de conocimiento del juego: uno por build y fuente, inmutable. No depende de ninguna fuente concreta.

Qué commit corresponde a cada build está en `builds.json`; nuestras verificaciones, en `overrides/<build>.json`. Los datos
importados viven en `<data_dir>/knowledge/` (ignorado por Git). Un build sin catálogo propio no usa el de otro.
"""
import hashlib, json, os, time
from pathlib import Path
from typing import Any, NamedTuple

SCHEMA = 1
KINDS = ("unit", "building", "tech")
HERE = Path(__file__).parent


class CatalogExists(Exception):
    """Ya hay un catálogo con la misma identidad y distinto contenido."""


class Fact(NamedTuple):
    value: Any
    status: str  # source · verified_replay · verified_game · conflict · unknown_field · unknown_id
    source_value: Any = None  # lo que decía la fuente cuando hay una verificación nuestra


def registry():
    return json.loads((HERE / "builds.json").read_text(encoding="utf8"))


_default_registry = registry


def verifications(build):
    p = HERE / "overrides" / f"{int(build)}.json"
    return json.loads(p.read_text(encoding="utf8")) if p.exists() else {}


def catalog_dir(data_dir, build, source, commit):
    return Path(data_dir) / "knowledge" / str(build) / f"{source}-{commit[:12]}-s{SCHEMA}"


def write(data_dir, catalog, provenance):
    """-> (carpeta, 'nuevo' | 'sin_cambios'). Nunca sobrescribe: contenido distinto con la misma identidad lanza CatalogExists."""
    path = catalog_dir(data_dir, catalog["build"], provenance["source"], provenance["commit"])
    body = json.dumps(catalog, ensure_ascii=False, sort_keys=True, indent=1).encode("utf8")
    digest = hashlib.sha256(body).hexdigest()
    if path.exists():
        old = path / "catalog.json"
        if (path / "manifest.json").is_file() and old.is_file() and hashlib.sha256(old.read_bytes()).hexdigest() == digest:
            return path, "sin_cambios"
        raise CatalogExists(f"{path} ya existe con otro contenido. Si cambió el normalizador, sube SCHEMA; si está dañado, bórralo a mano.")
    tmp = path.with_name(path.name + ".part"); tmp.mkdir(parents=True, exist_ok=True)
    (tmp / "catalog.json").write_bytes(body)
    manifest = dict(provenance, schema=SCHEMA, build=catalog["build"], imported_at=time.strftime("%Y-%m-%dT%H:%M:%S"), catalog_sha256=digest)
    (tmp / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf8")
    os.replace(tmp, path)  # la carpeta aparece completa o no aparece
    return path, "nuevo"


def load(build, data_dir, registry=None, verified=None):
    """-> (Catalog | None, 'ok' | 'unsupported_build' | 'not_imported' | 'invalid'). Nunca lanza ni cambia de versión."""
    entry = (_default_registry() if registry is None else registry).get(str(build))
    if not entry:
        return None, "unsupported_build"
    path = catalog_dir(data_dir, build, entry["source"], entry["commit"])
    if not path.exists():
        return None, "not_imported"
    try:
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf8"))
        body = (path / "catalog.json").read_bytes()
        if (hashlib.sha256(body).hexdigest(), manifest["schema"], manifest["commit"]) != (manifest["catalog_sha256"], SCHEMA, entry["commit"]):
            return None, "invalid"
        data = json.loads(body)
        if data["build"] != int(build) or set(data["entities"]) != set(KINDS):
            return None, "invalid"
    except (OSError, ValueError, KeyError, TypeError):
        return None, "invalid"
    return Catalog(data, manifest, verifications(build) if verified is None else verified), "ok"


class Catalog:
    """Consultas por (tipo, id) tal como aparece en el replay: sin alias ni sustituciones por civ."""

    def __init__(self, data, manifest, verified):
        self.data = data
        self.id = f"{data['build']}/{manifest['source']}@{manifest['commit'][:12]}/s{SCHEMA}"
        self._verified = {(f["kind"], f["id"], f["field"]): f for f in verified.get("facts", [])}
        self._civ_names = verified.get("civ_names", {})

    def fact(self, kind, ident, field):
        entity = self.data["entities"][kind].get(str(ident))
        if entity is None:
            return Fact(None, "unknown_id")
        source = entity.get(field)
        own = self._verified.get((kind, int(ident), field))
        if own:
            return Fact(own["value"], own["status"], source)
        if source is None:
            return Fact(None, "conflict" if field in entity.get("conflicts", ()) else "unknown_field")
        return Fact(source, "source")

    def available(self, civ, kind, ident):
        """'available' | 'not_listed' | 'unknown'. 'not_listed' no demuestra que la civ no pueda hacerlo (sustituciones, regionales)."""
        listed = self.data["civs"].get(self._civ_names.get(civ, civ))
        if listed is None or str(ident) not in self.data["entities"][kind]:
            return "unknown"
        return "available" if int(ident) in listed[kind] else "not_listed"


def diff(old, new):
    """Altas, cambios y bajas entre los datos de dos catálogos (p. ej. dos parches), por tipo y por civ."""
    groups = [(k, old["entities"][k], new["entities"][k]) for k in KINDS] + [("civ", old["civs"], new["civs"])]
    return {name: dict(added=sorted(b.keys() - a.keys()), removed=sorted(a.keys() - b.keys()),
                       changed=sorted(i for i in a.keys() & b.keys() if a[i] != b[i]))
            for name, a, b in groups}
