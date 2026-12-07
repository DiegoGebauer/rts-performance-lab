"""Resolución de iconos locales OPCIONALES. Los archivos viven en `assets/<categoría>/<nombre_normalizado>.<ext>` (carpeta ignorada por Git)
y nunca se versionan. Sin archivo -> `None`: quien llama muestra texto o un placeholder. Sin dependencias ni red."""
import base64, os, re, unicodedata
from functools import lru_cache
from pathlib import Path

CATEGORIES = ("civs", "units", "buildings", "techs", "ui")
EXTS = (".png", ".webp", ".jpg", ".jpeg", ".gif", ".svg")
MAX_BYTES = 300_000  # un icono más grande se ignora: evita incrustar archivos enormes en la página
MIME = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif", ".svg": "image/svg+xml"}


def slug(name):
    """'Town Center' -> 'town_center'; 'Man-at-Arms' -> 'man_at_arms'; 83 -> '83'. Quita acentos, símbolos y separadores de ruta."""
    s = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


# Nombres que difieren entre el dataset de los replays (aocref) y el de los iconos (aoe2techtree). Verificado con las 62 civs; ampliar si aparece otro.
ALIASES = {"civs": {"maya": "mayans"}, "units": {"trebuchet": "trebuchet_packed"}}


class Assets:
    def __init__(self, root):
        self.root = Path(root)

    def path(self, category, name, alt=None):
        """Ruta del icono para `name` (o, si no está, para `alt`, p. ej. un id numérico); None si no existe o no es válido."""
        if category not in CATEGORIES or not self.root.is_dir():
            return None
        base = (self.root / category).resolve()
        for n in (name, alt):
            s = slug(n) if n is not None else ""
            if not s:
                continue
            for cand in (s, ALIASES.get(category, {}).get(s)):
                for ext in EXTS if cand else ():
                    p = (base / f"{cand}{ext}")
                    if p.is_file() and p.resolve().parent == base and p.stat().st_size <= MAX_BYTES:
                        return p
        return None

    def exists(self, category, name, alt=None):
        return self.path(category, name, alt) is not None

    def data_uri(self, category, name, alt=None):
        p = self.path(category, name, alt)
        return _uri(str(p), p.stat().st_mtime_ns) if p else None


@lru_cache(maxsize=512)
def _uri(path, _mtime):
    p = Path(path)
    return f"data:{MIME[p.suffix.lower()]};base64," + base64.b64encode(p.read_bytes()).decode()


_state = {}


def default():
    """Assets de la configuración actual (RTSLAB_ASSETS_DIR o `assets_dir`); se recalcula si cambia la config."""
    from ..config import ROOT, load
    f = ROOT / "config.local.toml"
    key = (os.environ.get("RTSLAB_ASSETS_DIR"), f.stat().st_mtime_ns if f.exists() else None)
    if _state.get("key") != key:
        try:
            _state.update(key=key, obj=Assets(load()["assets_dir"]))
        except ValueError:  # config corrupta: la app lo informa por otro lado; los iconos simplemente no se usan
            _state.update(key=key, obj=Assets(ROOT / "assets_inexistente"))
    return _state["obj"]
