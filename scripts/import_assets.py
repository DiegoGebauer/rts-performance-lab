#!/usr/bin/env python
"""Importa iconos de AoE2 DE a `assets/` (LOCAL, ignorado por Git) desde el repositorio público SiegeEngineers/aoe2techtree.

Solo para uso PERSONAL y NO comercial (ver research/licensing.md). Los iconos no se versionan ni se redistribuyen.
Una sola descarga agrupada (git parcial + sparse, fijado a un commit), nunca cientos de peticiones; reejecutable sin duplicar.
No toca el juego ni extrae nada de sus archivos. Uso:
    python scripts/import_assets.py --accept-personal-use [--dry-run] [--force] [--ref <sha>] [--src <checkout local>]"""
import argparse, hashlib, json, os, shutil, stat, struct, subprocess, sys, tempfile, time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from rtslab.ui.assets import MAX_BYTES, slug  # noqa: E402

REPO = "https://github.com/SiegeEngineers/aoe2techtree.git"
PINNED = "e56728e76b7d08301fba7b18d5f16bc8554c109a"  # master a 2026-10-27 ("Implement DE Update 188329"); cambiar solo tras revisar
ATTRIBUTION = ("Age of Empires II © Microsoft Corporation. Game icons © Hidden Path Entertainment, Forgotten Empires, SkyBox Labs, Ensemble Studios "
               "(según img/README de SiegeEngineers/aoe2techtree). Esta herramienta se usa de forma personal y no comercial bajo las Game Content "
               "Usage Rules de Microsoft (https://www.xbox.com/en-us/developers/rules) y no está respaldada por ni afiliada a Microsoft. "
               "Los iconos NO se redistribuyen; cada usuario los importa en local.\n")
AGES = {"base_dark_age": "dark_age", "base_feudal_age": "feudal_age", "base_castle_age": "castle_age", "base_imperial_age": "imperial_age"}
UI_ICONS = ("food", "wood", "gold", "stone")
MAX_DIM = 512


def run(*a, cwd=None):
    return subprocess.run(a, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def fetch(dest, ref, paths=("img", "data/trees", "LICENSE"), *, repo=REPO):
    """Descarga solo `paths` del commit `ref` (una sola operación de red) y devuelve el SHA real."""
    run("git", "init", "-q", cwd=dest); run("git", "remote", "add", "origin", repo, cwd=dest)
    run("git", "config", "core.autocrlf", "false", cwd=dest)  # mismos bytes (y hashes) en cualquier equipo
    run("git", "sparse-checkout", "set", *paths, cwd=dest)
    run("git", "fetch", "-q", "--depth", "1", "--filter=blob:none", "origin", ref, cwd=dest)
    run("git", "checkout", "-q", "FETCH_HEAD", cwd=dest)
    return run("git", "rev-parse", "HEAD", cwd=dest)


def png_dims(p):
    """(ancho, alto) si es un PNG válido (firma + IHDR); si no, None. Sin dependencias."""
    with open(p, "rb") as f:
        h = f.read(24)
    return struct.unpack(">II", h[16:24]) if len(h) == 24 and h[:8] == b"\x89PNG\r\n\x1a\n" and h[12:16] == b"IHDR" else None


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def plan(src):
    """Lista de iconos a importar: dict(category, name, slug, source, ids, picture_index, note). Pura (solo lee `src`)."""
    src = Path(src); items = {}; conflicts = []

    def add(cat, name, source, ids=None, pi=None, note=""):
        key = (cat, slug(name))
        if not slug(name):
            return
        if key in items and items[key]["source"] != source:
            if note != "tech>upgrade" and items[key].get("note") == "tech>upgrade":  # un Tech real manda sobre uno derivado de mejora de unidad
                items[key] = dict(category=cat, name=name, slug=key[1], source=source, ids=ids or [], picture_index=pi, note=note); return
            conflicts.append(dict(category=cat, slug=key[1], kept=items[key]["source"], dropped=source)); return
        items.setdefault(key, dict(category=cat, name=name, slug=key[1], source=source, ids=ids or [], picture_index=pi, note=note))
        if ids and key in items:
            items[key]["ids"] = sorted(set(items[key]["ids"]) | set(ids))

    pics = defaultdict(Counter); names = {}; upg = {}
    for f in sorted((src / "data" / "trees").glob("*.json")):
        t = json.loads(f.read_text(encoding="utf8"))
        for n in t.get("units_techs", []) + t.get("buildings", []):
            ut, nid, pi = n.get("use_type"), n.get("node_id", n.get("building_id")), n.get("picture_index")
            if ut in ("Unit", "Building", "Tech") and isinstance(nid, int) and isinstance(pi, int) and n.get("name"):
                pics[(ut, nid)][pi] += 1; names[(ut, nid)] = n["name"]
                if n.get("node_type") == "UnitUpgrade":
                    upg[nid] = n["name"]
    ambiguous = []
    for (ut, nid), c in sorted(pics.items()):
        pi = c.most_common(1)[0][0]
        if len(c) > 1:
            ambiguous.append(dict(use_type=ut, id=nid, name=names[(ut, nid)], picture_indexes=sorted(c)))
        cat = {"Unit": "units", "Building": "buildings", "Tech": "techs"}[ut]
        add(cat, names[(ut, nid)], f"img/{ut}/{pi}.png", [nid], pi)
        if ut == "Unit" and nid in upg:  # la mejora de unidad (p. ej. 'Man-at-Arms') también existe como tecnología en los replays
            add("techs", names[(ut, nid)], f"img/Unit/{pi}.png", [nid], pi, "tech>upgrade")
    for f in sorted((src / "img" / "Civs").glob("*.png")):
        add("civs", f.stem, f"img/Civs/{f.name}")
    for stem, name in AGES.items():
        add("techs", name, f"img/Ages/{stem}.png")
    for r in UI_ICONS:
        add("ui", r, f"img/{r}.png")
    return sorted(items.values(), key=lambda x: (x["category"], x["slug"])), ambiguous, conflicts


def apply(entries, src, dest, force=False, dry=False):
    """Copia validando formato/tamaño; no sobrescribe contenido distinto sin --force; sin duplicar. Devuelve (filas_manifiesto, contadores)."""
    src, dest = Path(src), Path(dest); rows = []; cnt = Counter()
    for e in entries:
        s = src / e["source"]; row = dict(e); target = dest / e["category"] / f"{e['slug']}.png"
        if not s.is_file():
            row["status"] = "falta_en_origen"; cnt[row["status"]] += 1; rows.append(row); continue
        d = png_dims(s)
        if not d or max(d) > MAX_DIM or s.stat().st_size > MAX_BYTES:
            row["status"] = "formato_o_tamano_invalido"; cnt[row["status"]] += 1; rows.append(row); continue
        h = sha(s); row.update(sha256=h, bytes=s.stat().st_size, width=d[0], height=d[1], file=f"{e['category']}/{e['slug']}.png")
        if target.exists():
            if sha(target) == h:
                row["status"] = "sin_cambios"
            elif not force:
                row["status"] = "existe_distinto_no_sobrescrito"
            else:
                row["status"] = "sobrescrito"
        else:
            row["status"] = "nuevo"
        if row["status"] in ("nuevo", "sobrescrito") and not dry:
            target.parent.mkdir(parents=True, exist_ok=True); tmp = target.with_suffix(".part"); shutil.copyfile(s, tmp); os.replace(tmp, target)
        cnt[row["status"]] += 1; rows.append(row)
    return rows, cnt


def _rmtree(p):
    shutil.rmtree(p, ignore_errors=False, onerror=lambda f, path, e: (os.chmod(path, stat.S_IWRITE), f(path)))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--accept-personal-use", action="store_true", help="confirmo uso personal y no comercial (obligatorio)")
    ap.add_argument("--dest", default=str(ROOT / "assets")); ap.add_argument("--ref", default=PINNED)
    ap.add_argument("--src", help="usar un checkout local ya descargado en vez de descargar"); ap.add_argument("--dry-run", action="store_true"); ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    if not a.accept_personal_use:
        print("Detenido: los iconos son contenido de Microsoft/estudios y solo se importan para uso personal y no comercial.\n"
              "Lee research/licensing.md y repite con --accept-personal-use."); return 2
    tmp = None
    try:
        if a.src:
            src = Path(a.src)
            try:
                commit = run("git", "rev-parse", "HEAD", cwd=src)  # checkout local con git: se registra su SHA real
            except (subprocess.CalledProcessError, OSError):
                commit = "local (sin git)"
        else:
            tmp = Path(tempfile.mkdtemp(prefix="rtslab_src_")); commit = fetch(tmp, a.ref); src = tmp
        entries, ambiguous, conflicts = plan(src); rows, cnt = apply(entries, src, a.dest, a.force, a.dry_run)
        dest = Path(a.dest)
        if not a.dry_run:
            dest.mkdir(parents=True, exist_ok=True)
            man = dict(source=REPO, commit=commit, fetched_at=time.strftime("%Y-%m-%dT%H:%M:%S"), code_license="MIT (código de aoe2techtree)",
                       images_note="Imágenes © titulares del juego; solo uso personal no comercial; no redistribuir", counts=dict(cnt),
                       ambiguous_ids=ambiguous, name_conflicts=conflicts, files=rows)
            (dest / "_manifest.json.part").write_text(json.dumps(man, indent=1, ensure_ascii=False), encoding="utf8"); os.replace(dest / "_manifest.json.part", dest / "_manifest.json")
            (dest / "ATTRIBUTION.txt").write_text(ATTRIBUTION, encoding="utf8")
        print(f"commit {commit}\n{dict(cnt)}\nids ambiguos: {len(ambiguous)} · conflictos de nombre: {len(conflicts)}" + (" (dry-run: nada escrito)" if a.dry_run else ""))
    finally:
        if tmp:
            _rmtree(tmp)
    return 0


if __name__ == "__main__":
    sys.exit(main())
