"""CLI del PoC.  PYTHONPATH=src python -m rtslab.cli <comando>
  classify [N]   parsea (solo lectura) las N partidas MP más recientes del replay_dir y propone 10
  ingest         copia la selección a data/raw con SHA-256 + manifiesto
  sheet <match_id..>  hoja de validación manual
  process        procesa data/raw -> data/processed (CSV) y escribe un informe de tiempos
"""
import json, sys, time
from pathlib import Path
from .config import load
from .ingest import ingest as I
from .events.parse import parse_replay
from .metrics.metrics import compute
from .storage.store import write_csv


def _row(path, r):
    m = r["meta"]
    return dict(file=Path(path).name, size_mb=round(Path(path).stat().st_size / 1e6, 2), n_players=m["n_players"],
                mode=m["mode"], leaderboard_ids=m["leaderboard_ids"], ranked_1v1=m["ranked_1v1"], my_result=m["my_result"],
                header_ok=m["header_ok"], parse_complete=m["parse_complete"], usable=m["usable"], duration_min=round(m["duration_ms"] / 60000, 1),
                parse_s=m["parse_seconds"])


def classify(n=40):
    if n < 1:
        raise SystemExit("N debe ser >= 1")
    cfg = load(); rows = []
    files = [p for p in I.scan(cfg["replay_dir"]) if p.name.startswith("MP Replay")][-n:]
    for p in reversed(files):
        try:
            rows.append(_row(p, parse_replay(p, cfg["my_profile_ids"])))
        except Exception as e:
            rows.append(dict(file=p.name, error=f"{type(e).__name__}: {e}"))
    out = cfg["data_dir"] / "validation" / "candidates.csv"; write_csv(out, rows)
    ok = [r for r in rows if r.get("ranked_1v1") and r.get("my_result") and r.get("usable") and 2 <= r["size_mb"] <= 8]
    wins = [r for r in ok if r["my_result"] == "win"][:5]; loss = [r for r in ok if r["my_result"] == "loss"][:5]
    sel = sorted(wins + loss, key=lambda r: r["file"], reverse=True)[:10]
    if len(sel) < 10:  # completa con las más recientes que cumplan
        sel += [r for r in ok if r not in sel][:10 - len(sel)]
    files = {p.name: p for p in I.scan(cfg["replay_dir"])}
    (cfg["data_dir"] / "validation" / "selection.json").write_text(json.dumps([dict(name=r["file"], sha256=I.sha256(files[r["file"]])) for r in sel], indent=1), encoding="utf8")
    for r in rows: print(r)
    print("seleccion:", len(sel), "wins", sum(r["my_result"] == "win" for r in sel))


def do_ingest():
    cfg = load(); sel = json.loads((cfg["data_dir"] / "validation" / "selection.json").read_text(encoding="utf8"))
    want = {(s["name"], s["sha256"]) for s in sel}  # nombre Y hash: otro archivo con el mismo nombre no entra
    srcs = [p for p in I.scan(cfg["replay_dir"]) if (p.name, I.sha256(p)) in want]
    if len(srcs) != len(want):
        raise SystemExit(f"selección inconsistente: {len(srcs)} archivos coinciden de {len(want)}")
    new = I.ingest(srcs, cfg["data_dir"] / "raw", cfg["data_dir"] / "raw" / "manifest.jsonl")
    print(f"{len(srcs)} seleccionadas, {len(new)} copiadas nuevas")


def process():
    cfg = load(); raw = cfg["data_dir"] / "raw"; man = I.load_manifest(raw / "manifest.jsonl")
    if not man:
        raise SystemExit("manifiesto vacío o ausente: nada que procesar (ejecuta ingest)")
    damaged = dict(I.verify(raw, man))  # copias ausentes o alteradas: no se procesan
    T = {}; matches, players, events, timing = [], [], [], []
    for row in man:
        mid = row["match_id"]; t0 = time.time()
        if row["name"] in damaged:
            timing.append(dict(match_id=mid, ok=False, excluded=damaged[row["name"]], seconds=0)); continue
        try:
            r = parse_replay(raw / row["name"], cfg["my_profile_ids"])
        except Exception as e:
            timing.append(dict(match_id=mid, ok=False, excluded=f"{type(e).__name__}: {e}", seconds=round(time.time() - t0, 2))); continue
        m = r["meta"]
        matches.append(dict(match_id=mid, file=row["name"], sha256=row["sha256"], game_version_file=row["game_version"],
                            **{k: v for k, v in m.items() if k != "body_player_ids"}))
        if not m["usable"]:  # parcial o cabecera inválida: se diagnostica pero NO se calculan ni exportan métricas
            timing.append(dict(match_id=mid, ok=False, excluded="; ".join(m["errors"]) or "no usable", seconds=round(time.time() - t0, 2))); continue
        tabs, cal = compute(r)
        matches[-1].update(speed_factor=cal["speed"], speed_note=cal["speed_note"])
        players += [dict(match_id=mid, **p) for p in r["players"]]
        events += [dict(match_id=mid, seq=e["seq"], t_ms=e["t_ms"], player=e["player"], action=e["action"], evidence="observed",
                        params=e["p"]) for e in r["events"]]
        for k, v in tabs.items():
            T.setdefault(k, []).extend(dict(match_id=mid, **x) for x in v)
        timing.append(dict(match_id=mid, ok=True, seconds=round(time.time() - t0, 2), end_confirmed=m["end_confirmed"]))
    out = cfg["data_dir"] / "processed"
    for name, rows in dict(matches=matches, players=players, events=events, timing=timing, **T).items():
        write_csv(out / f"{name}.csv", rows)
    ok = [t for t in timing if t["ok"]]
    print(f"{len(ok)}/{len(man)} partidas usables; max {max(t['seconds'] for t in timing)} s; excluidas: {[t['excluded'] for t in timing if not t['ok']]}")


def sheets(ids):
    from .validation.sheet import make_sheet
    cfg = load()
    for i in ids:
        print(make_sheet(cfg["data_dir"] / "processed", cfg["data_dir"] / "validation", i))


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    {"classify": lambda: classify(int(sys.argv[2]) if len(sys.argv) > 2 else 40), "ingest": do_ingest, "process": process, "sheet": lambda: sheets(sys.argv[2:])}[cmd]()
