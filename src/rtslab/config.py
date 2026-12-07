"""Configuración local: config.local.toml (ignorado por Git) o variables RTSLAB_*."""
import os, tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def load():
    cfg = {"replay_dir": None, "data_dir": "data", "my_profile_ids": [], "assets_dir": "assets"}
    p = ROOT / "config.local.toml"
    if p.exists():
        try:
            cfg.update(tomllib.loads(p.read_text(encoding="utf8")))
        except tomllib.TOMLDecodeError as e:  # mensaje accionable en vez de un traceback
            raise ValueError(f"config.local.toml no es un TOML válido ({e}). Usa config.example.toml como guía; en rutas de Windows usa / o comillas simples.") from None
    if os.environ.get("RTSLAB_REPLAY_DIR"):
        cfg["replay_dir"] = os.environ["RTSLAB_REPLAY_DIR"]
    if os.environ.get("RTSLAB_DATA_DIR"):  # usado por las pruebas de la UI para aislar los datos
        cfg["data_dir"] = os.environ["RTSLAB_DATA_DIR"]
    if os.environ.get("RTSLAB_ASSETS_DIR"):
        cfg["assets_dir"] = os.environ["RTSLAB_ASSETS_DIR"]
    a = Path(cfg["assets_dir"]); cfg["assets_dir"] = a if a.is_absolute() else ROOT / a
    d = Path(cfg["data_dir"])
    cfg["data_dir"] = d if d.is_absolute() else ROOT / d
    return cfg
