#!/usr/bin/env python
"""Importa el catálogo de conocimiento a `<data_dir>/knowledge/` (LOCAL, ignorado por Git) desde SiegeEngineers/aoe2techtree.

Usa exactamente el commit registrado para el build en `src/rtslab/knowledge/builds.json`. Reejecutable sin cambios y nunca
sobrescribe un catálogo. Solo para uso personal (ver research/licensing.md). No toca el juego. Uso:
    python scripts/import_knowledge.py --accept-personal-use [--build 188329] [--src <checkout local>] [--dest <data_dir>]"""
import argparse, subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "scripts")]
from import_assets import _rmtree, fetch, run  # noqa: E402
from rtslab.config import load as load_config  # noqa: E402
from rtslab.knowledge import aoe2techtree as TT, catalog as C  # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser(description="Importa el catálogo de conocimiento local de un build del juego.")
    ap.add_argument("--accept-personal-use", action="store_true", help="confirmo uso personal y no comercial (obligatorio)")
    ap.add_argument("--build", default="188329", help="build del juego, tal como aparece en builds.json")
    ap.add_argument("--src", help="usar un checkout local ya descargado en vez de descargar"); ap.add_argument("--dest", help="data_dir (por defecto, el configurado)")
    a = ap.parse_args(argv)
    if not a.accept_personal_use:
        print("Detenido: los datos derivan del juego y solo se importan para uso personal.\n"
              "Lee research/licensing.md y repite con --accept-personal-use."); return 2
    entry = C.registry().get(a.build)
    if not entry:
        print(f"El build {a.build} no tiene commit registrado en knowledge/builds.json; no se usa el de otra versión."); return 2
    tmp = None
    try:
        if a.src:
            src = Path(a.src)
            try:
                commit, dirty = run("git", "rev-parse", "HEAD", cwd=src), run("git", "status", "--porcelain", "--", "data", cwd=src)
            except (subprocess.CalledProcessError, OSError):
                print("--src debe ser un checkout git: sin commit no hay procedencia."); return 2
        else:
            tmp = Path(tempfile.mkdtemp(prefix="rtslab_src_")); src = tmp
            commit, dirty = fetch(tmp, entry["commit"], ("data/trees",)), ""
        if commit != entry["commit"] or dirty:
            print(f"La fuente no es el commit registrado para el build {a.build} ({entry['commit'][:12]}) o tiene cambios locales."); return 2
        cat, warnings = TT.build(src, a.build)
        try:
            path, state = C.write(a.dest or load_config()["data_dir"], cat, TT.provenance(src, commit, warnings))
        except C.CatalogExists as e:
            print(e); return 1
        counts = ", ".join(f"{k} {len(v)}" for k, v in cat["entities"].items())
        print(f"{state}: build {a.build}, commit {commit[:12]}\n{counts}, civs {len(cat['civs'])}, avisos {len(warnings)}\n{path}")
    finally:
        if tmp:
            _rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
