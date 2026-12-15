"""Catálogo local de conocimiento del juego: uno por build y fuente, inmutable. No depende de ninguna fuente concreta.

Qué commit corresponde a cada build está en `builds.json`; nuestras verificaciones, en `overrides/<build>.json`. Los datos
importados viven en `<data_dir>/knowledge/` (ignorado por Git). Un build sin catálogo propio no usa el de otro.
"""
import hashlib, json, os, re, time
from pathlib import Path
from tempfile import NamedTemporaryFile, TemporaryDirectory
from typing import Any, NamedTuple

SCHEMA = 3
EXTENDED_SCHEMA = 4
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


def catalog_dir(data_dir, build, source, commit, schema=SCHEMA):
    return Path(data_dir) / "knowledge" / str(build) / f"{source}-{commit[:12]}-s{schema}"


def _unique_keys(pairs):
    row = {}
    for key, value in pairs:
        if key in row:
            raise ValueError(f"Clave JSON duplicada: {key}")
        row[key] = value
    return row


def read_json(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=_unique_keys)


def catalog_bytes(data):
    return json.dumps(data, ensure_ascii=False, sort_keys=True, indent=1, allow_nan=False).encode("utf8")


def sha256(body):
    return hashlib.sha256(body).hexdigest()


def atomic_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, prefix=".pointer-", delete=False) as stream:
        tmp = Path(stream.name)
    try:
        tmp.write_bytes(catalog_bytes(data))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def pointer(path):
    return dict(folder=path.name, catalog_sha256=read_json(path / "manifest.json")["catalog_sha256"])


def pointed_catalog(root, pointer_file, *, build, verified=None):
    ref = read_json(pointer_file)
    folder, digest = ref["folder"], ref["catalog_sha256"]
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", folder) or not re.fullmatch(r"[0-9a-f]{64}", digest):
        raise ValueError("Puntero de catálogo inválido.")
    path = root / folder
    if path.resolve().parent != root.resolve():
        raise ValueError("Puntero fuera de su directorio.")
    cat = load_folder(path, expected_hash=digest, verified=verified)
    if cat.schema != EXTENDED_SCHEMA or cat.data["build"] != int(build):
        raise ValueError("El catálogo apunta a otro build o esquema.")
    return path, cat


def load_folder(path, *, expected_hash=None, verified=None):
    """Carga una generación concreta y verifica el hash. Una carpeta inválida lanza ValueError."""
    path = Path(path)
    try:
        manifest = read_json(path / "manifest.json")
        body = (path / "catalog.json").read_bytes()
        digest = sha256(body)
        if digest != manifest["catalog_sha256"] or (expected_hash is not None and digest != expected_hash):
            raise ValueError("Hash de catálogo inválido.")
        data = json.loads(body, object_pairs_hook=_unique_keys)
        schema = manifest["schema"]
        if (type(schema) is not int or not 1 <= schema <= EXTENDED_SCHEMA
                or data.get("schema", schema) != schema or type(data["build"]) is not int
                or manifest["build"] != data["build"] or set(data["entities"]) != set(KINDS)):
            raise ValueError("Esquema, build o entidades inválidos.")
        if schema == EXTENDED_SCHEMA and any(not isinstance(data.get(key), dict)
                                              for key in ("objects", "stats", "civ_texts", "modifiers")):
            raise ValueError("Faltan secciones del esquema 4.")
        return Catalog(data, manifest, verifications(data["build"]) if verified is None else verified)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ValueError("Carpeta de catálogo inválida.") from error


def write(data_dir, catalog, provenance):
    """-> (carpeta, 'nuevo' | 'sin_cambios'). Nunca sobrescribe: contenido distinto con la misma identidad lanza CatalogExists."""
    schema = catalog.get("schema", SCHEMA)
    if schema not in range(1, SCHEMA + 1):
        raise ValueError(f"Esquema de catálogo no admitido: {schema}")
    path = catalog_dir(data_dir, catalog["build"], provenance["source"], provenance["commit"], schema)
    body = json.dumps(catalog, ensure_ascii=False, sort_keys=True, indent=1).encode("utf8")
    return publish(path, catalog, provenance, body=body)


def publish(path, catalog, provenance, *, body=None):
    """Publica una carpeta inmutable mediante un renombre en el mismo volumen."""
    if body is None:
        body = catalog_bytes(catalog)
    digest = sha256(body)
    def existing():
        old = path / "catalog.json"
        if (path / "manifest.json").is_file() and old.is_file() and hashlib.sha256(old.read_bytes()).hexdigest() == digest:
            return path, "sin_cambios"
        raise CatalogExists(f"{path} ya existe con otro contenido. Si cambió el normalizador, sube SCHEMA; si está dañado, bórralo a mano.")

    if path.exists():
        return existing()
    path.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=path.parent, prefix=".import-") as directory:
        tmp = Path(directory) / path.name
        tmp.mkdir()
        (tmp / "catalog.json").write_bytes(body)
        manifest = dict(provenance, schema=catalog.get("schema", SCHEMA), build=catalog["build"],
                        imported_at=provenance.get("imported_at", time.strftime("%Y-%m-%dT%H:%M:%S")),
                        catalog_sha256=digest)
        (tmp / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf8")
        try:
            os.replace(tmp, path)  # la carpeta aparece completa o no aparece
        except OSError:
            if path.exists():
                return existing()
            raise
    return path, "nuevo"


def load(build, data_dir, registry=None, verified=None):
    """-> (Catalog | None, 'ok' | 'unsupported_build' | 'not_imported' | 'invalid'). Nunca lanza ni cambia de versión."""
    entry = (_default_registry() if registry is None else registry).get(str(build))
    if not entry:
        return None, "unsupported_build"
    try:
        root = Path(data_dir) / "knowledge" / str(build)
        active = root / "active.json"
        if active.exists() or active.is_symlink():
            _, cat = pointed_catalog(root, active, build=build, verified=verified)
            return cat, "ok"
        for schema in range(SCHEMA, 0, -1):
            path = catalog_dir(data_dir, build, entry["source"], entry["commit"], schema)
            if path.exists():
                break
        else:
            return None, "not_imported"
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf8"))
        body = (path / "catalog.json").read_bytes()
        if (hashlib.sha256(body).hexdigest(), manifest["schema"], manifest["commit"]) != (manifest["catalog_sha256"], schema, entry["commit"]):
            return None, "invalid"
        data = json.loads(body)
        if data.get("schema", schema) != schema or data["build"] != int(build) or set(data["entities"]) != set(KINDS):
            return None, "invalid"
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RuntimeError):
        return None, "invalid"
    return Catalog(data, manifest, verifications(build) if verified is None else verified), "ok"


class ObjectCategories(dict):
    def __init__(self, values, catalog_id):
        super().__init__(values)
        self.catalog_id = catalog_id


class Catalog:
    """Consultas por identidad de la orden y reglas del árbol de cada civilización."""

    def __init__(self, data, manifest, verified):
        self.data = data
        self.manifest = manifest
        self.id = f"{data['build']}/{manifest['source']}@{manifest['commit'][:12]}/s{manifest['schema']}"
        self.schema = manifest["schema"]
        if self.schema == EXTENDED_SCHEMA:
            self.id += ":" + manifest["catalog_sha256"][:8]
        self._verified = {(f["kind"], f["id"], f["field"]): f for f in verified.get("facts", [])}
        if self._verified:
            facts = sorted(self._verified.values(), key=lambda f: (f["kind"], f["id"], f["field"]))
            self.id += "+v" + sha256(catalog_bytes(facts))[:8]
        self.id += "+l2"
        self._derived_lines = {}
        self._civ_names = verified.get("civ_names", {})

    def category(self, object_id):
        row = self.data.get("objects", {}).get(str(object_id)) if self.schema >= EXTENDED_SCHEMA else None
        if row is None:
            return Fact(None, "unknown_id")
        value = row.get("category")
        return Fact(value, "source") if value not in (None, "unknown") else Fact(None, "unknown_field")

    def stat(self, kind, ident, field):
        if self.schema < EXTENDED_SCHEMA or str(ident) not in self.data["entities"].get(kind, {}):
            return Fact(None, "unknown_id")
        value = self.data.get("stats", {}).get(kind, {}).get(str(ident), {}).get(field)
        return Fact(value, "source") if value is not None else Fact(None, "unknown_field")

    def modifiers(self, civ):
        if self.schema < EXTENDED_SCHEMA:
            return None
        return self.data["modifiers"].get(self._civ_names.get(civ, civ))

    def civ_text(self, civ):
        if self.schema != EXTENDED_SCHEMA:
            return None
        return self.data["civ_texts"].get(self._civ_names.get(civ, civ))

    def named_ids(self, kind, name):
        """IDs cuyo nombre exacto consta en el catálogo."""
        return tuple(int(ident) for ident in self.data["entities"][kind]
                     if self.fact(kind, ident, "name").value == name)

    def spatial_categories(self):
        from .halfon import SPATIAL_CATEGORIES

        if self.schema < EXTENDED_SCHEMA:
            return None
        return ObjectCategories({int(ident): row["category"] for ident, row in self.data["objects"].items()
                                 if row["category"] in SPATIAL_CATEGORIES}, self.id)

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

    def _rule(self, civ, kind, ident):
        if self.schema < 2:
            return {}
        name = self._civ_names.get(civ, civ)
        return self.data.get("rules", {}).get(name, {}).get(kind, {}).get(str(ident), {})

    def tree_status(self, civ, kind, ident):
        return self._rule(civ, kind, ident).get("status")

    def age(self, civ, kind, ident):
        return self._rule(civ, kind, ident).get("age")

    def building(self, civ, kind, ident):
        return self._rule(civ, kind, ident).get("building")

    def requires(self, civ, kind, ident):
        return self._rule(civ, kind, ident).get("requires")

    def _derived_steps(self, civ, units):
        if civ not in self._derived_lines:
            steps = {}
            for ident, rule in units.items():
                unit_id = int(ident)
                if rule.get("upgrade_step") or rule.get("requires") is not None or self.upgrade_tech(unit_id) is None:
                    continue
                sources = rule.get("source")
                if isinstance(sources, dict):
                    sources = [sources]
                if not isinstance(sources, list) or not sources or any(
                    not isinstance(node, dict) or node.get("link_node_type") not in ("UniqueUnit", "RegionalUnit")
                    for node in sources
                ):
                    continue
                prior = sources[0].get("link_id")
                if (type(prior) is int and prior > 0 and prior != unit_id and str(prior) in units
                        and all(type(node.get("link_id")) is int and node["link_id"] == prior for node in sources)):
                    steps[unit_id] = prior
            self._derived_lines[civ] = steps, set(steps.values())
        return self._derived_lines[civ]

    @staticmethod
    def _predecessor(unit_id, rule, derived):
        if rule.get("upgrade_step") and (requirement := rule.get("requires")) is not None:
            return requirement["id"]
        return derived.get(unit_id)

    def _line_path(self, unit_id, units, derived, roots):
        seen = set()
        while unit_id not in seen:
            seen.add(unit_id)
            rule = units.get(str(unit_id), {})
            if rule.get("status") not in ("available", "requires_research"):
                return None
            prior = self._predecessor(unit_id, rule, derived)
            if prior is None:
                if rule.get("requires") is not None or unit_id in roots:
                    return unit_id, len(seen) - 1
                return None
            unit_id = prior
        return None

    def line_root(self, civ, unit_id):
        if self.schema < 3:
            return None
        name = self._civ_names.get(civ, civ)
        units = self.data.get("rules", {}).get(name, {}).get("unit", {})
        path = self._line_path(unit_id, units, *self._derived_steps(name, units))
        return path[0] if path is not None else None

    def lines(self, civ):
        """Devuelve pasos por raíz, o None si el esquema o la civ no permiten consultar líneas."""
        name = self._civ_names.get(civ, civ)
        if self.schema < 3 or name not in self.data["civs"]:
            return None
        tree = self.data.get("rules", {}).get(name)
        if tree is None:
            return None
        units = tree.get("unit", {})
        derived, roots = self._derived_steps(name, units)
        lines = {}
        for ident, rule in units.items():
            unit_id = int(ident)
            if self._predecessor(unit_id, rule, derived) is None:
                continue
            path = self._line_path(unit_id, units, derived, roots)
            if path is not None:
                root, position = path
                lines.setdefault(root, []).append((position, unit_id))
        for steps in lines.values():
            steps.sort()
        return lines

    def upgrade_tech(self, unit_id):
        if self.schema < 2:
            return None
        row = self.data.get("upgrade_techs", {}).get(str(unit_id), {})
        return row.get("id")

    def substitutes(self, civ, building_id):
        """IDs de los edificios que pueden ocupar el lugar del edificio indicado."""
        name = self._civ_names.get(civ, civ)
        if self.schema < 2:
            return None
        row = self.data.get("substitutions", {}).get(name, {}).get(str(building_id), {})
        return row.get("buildings")


def diff(old, new):
    """Altas, cambios y bajas entre los datos de dos catálogos (p. ej. dos parches), por tipo y por civ."""
    groups = [(k, old["entities"][k], new["entities"][k]) for k in KINDS] + [("civ", old["civs"], new["civs"])]
    for key in ("objects", "stats", "modifiers"):
        if key in old or key in new:
            if key == "stats":
                before, after = ({f"{kind}/{ident}": row for kind, entries in data.get(key, {}).items()
                                  for ident, row in entries.items()} for data in (old, new))
                groups.append((key, before, after))
            else:
                groups.append((key, old.get(key, {}), new.get(key, {})))
    return {name: dict(added=sorted(b.keys() - a.keys()), removed=sorted(a.keys() - b.keys()),
                       changed=sorted(i for i in a.keys() & b.keys() if a[i] != b[i]))
            for name, a, b in groups}
