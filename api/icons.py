"""Resolución local de iconos de uso privado."""

import ast
from pathlib import Path

from rtslab.ui.assets import ALIASES, MAX_BYTES, MIME, slug

from .schemas import IconCategory, IconStatus

EXTENSIONS = (".png", ".webp", ".jpg")
CONTENT_TYPES = tuple(MIME[suffix] for suffix in EXTENSIONS)
HEADERS = {"X-Content-Type-Options": "nosniff", "Content-Security-Policy": "default-src 'none'",
           "Cache-Control": "private, no-store"}


def matches_format(content: bytes, suffix: str) -> bool:
    if suffix == ".webp":
        return content.startswith(b"RIFF") and content[8:12] == b"WEBP"
    return content.startswith(b"\x89PNG\r\n\x1a\n" if suffix == ".png" else b"\xff\xd8\xff")


def status(root: Path | None) -> IconStatus:
    if root is None or not root.is_dir():
        return IconStatus(enabled=False, attribution=None)
    resolved = root.resolve()
    attribution = (resolved / "ATTRIBUTION.txt").resolve()
    if attribution.parent == resolved and attribution.is_file() and attribution.stat().st_size <= 8192:
        try:
            text = attribution.read_text(encoding="utf-8-sig").strip()
            if text:
                return IconStatus(enabled=True, attribution=text)
        except (OSError, UnicodeError):
            pass
    # Se reutiliza el texto de Streamlit sin importar la UI ni sus dependencias.
    from .settings import ROOT

    source = ROOT / "src" / "rtslab" / "ui" / "app.py"
    for node in ast.parse(source.read_text(encoding="utf8")).body:
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "ATTRIBUTION" for t in node.targets):
            return IconStatus(enabled=True, attribution=ast.literal_eval(node.value))
    return IconStatus(enabled=True, attribution=None)


def read_icon(root: Path | None, category: IconCategory, name: str) -> tuple[bytes, str] | None:
    if root is None or any(part in name for part in ("..", "/", "\\", ":", "\x00")):
        return None
    key = slug(name)
    if not key:
        return None
    root = root.resolve()
    base = (root / category).resolve()
    if base.parent != root:
        return None
    for candidate in (key, ALIASES.get(category, {}).get(key)):
        if not candidate:
            continue
        for suffix in EXTENSIONS:
            path = (base / f"{candidate}{suffix}").resolve()
            if path.parent != base or path.suffix.lower() != suffix or not path.is_file():
                continue
            if path.stat().st_size > MAX_BYTES:
                continue
            with path.open("rb") as icon:
                content = icon.read(MAX_BYTES + 1)
            if len(content) <= MAX_BYTES and matches_format(content, suffix):
                return content, MIME[suffix]
    return None
