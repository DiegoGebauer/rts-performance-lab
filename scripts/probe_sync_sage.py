"""Contrasta los valores periódicos de SYNC (mgz) con el estado de SAGE a 1 s. Solo muestras públicas.

Uso: .venv\\Scripts\\python.exe -I scripts\\probe_sync_sage.py data\\external\\sage <salida.json>
La definición de referencia de obj_count se elige en la primera partida y se confirma en las otras dos.
"""
import bisect, collections, hashlib, io, json, platform, statistics, struct, sys, zipfile
from importlib import metadata as md
from pathlib import Path
from typing import Any
import numpy as np
import pyarrow.parquet as pq
from mgz import fast
from mgz.fast.enums import Operation

GAMES = ("01328", "01864", "02280")  # la primera es la de selección


def sync_samples(path):
    rows = []
    with open(path, "rb") as f:
        hl, _ = struct.unpack("<II", f.read(8))
        f.seek(0, 2); size = f.tell()
        f.seek(hl); fast.meta(f)
        while f.tell() < size:
            op, value = fast.operation(f)
            d: Any = value  # mgz no tipa la carga de cada operación
            if op is Operation.SYNC and d[2]:
                p = dict(d[2]); t = p.pop("current_time")
                rows.append((t, p))
    return rows


def main(sage, out):
    result: dict[str, Any] = dict(games={}, selection_game=GAMES[0],
                  versions=dict(python=platform.python_version(), mgz=md.version("mgz")), inputs={})
    for pre in GAMES:
        samples = sync_samples(sage / "aoe2rec" / f"sage_may2026_{pre}.aoe2record")
        zpath = sage / "export1s" / pre / "export1s_parquet.zip"
        result["inputs"][pre] = hashlib.sha256(zpath.read_bytes()).hexdigest()
        z = zipfile.ZipFile(zpath)
        table = lambda n, c: pq.read_table(io.BytesIO(z.read(n + ".parquet")), columns=c).to_pandas()
        world = table("world", ["sage:windowId", "time"])
        times = world["time"].tolist(); wins = world["sage:windowId"].tolist()
        pl = table("players", ["sage:windowId", "id", "food", "wood", "stone", "gold", "population"])
        pl["res"] = pl[["food", "wood", "stone", "gold"]].sum(axis=1)
        pl = pl.set_index(["sage:windowId", "id"])
        ent = table("entities", ["sage:windowId", "ownerId", "type", "state"])
        ent = ent[ent["ownerId"] > 0]
        alive = ent["state"] <= 2
        defs = {
            "todas": np.ones(len(ent), bool),
            "unidades_y_edificios": ent["type"].isin((70, 80)).to_numpy(),
            "unidades_y_edificios_vivos": (ent["type"].isin((70, 80)) & alive).to_numpy(),
            "unidades": (ent["type"] == 70).to_numpy(),
        }
        counts = {n: ent[m].groupby(["sage:windowId", "ownerId"]).size().to_dict() for n, m in defs.items()}
        rows = collections.defaultdict(list); third = collections.defaultdict(list); end = samples[-1][0]
        for t, players in samples:
            i = bisect.bisect_left(times, t)
            i = min((j for j in (i - 1, i) if 0 <= j < len(times)), key=lambda j: abs(times[j] - t))
            w = wins[i]
            if abs(times[i] - t) > 1100:
                continue
            for p, v in players.items():
                if (w, p) not in pl.index:
                    continue
                rows["res"].append(v["total_res"] - float(pl.loc[(w, p), "res"]))
                k = min(2, int(3 * t / (end + 1)))
                third[("res", k)].append(abs(rows["res"][-1])); third[("obj", k)].append(abs(v["obj_count"] - counts["unidades_y_edificios"].get((w, p), 0)))
                rows["pop"].append(v["obj_count"] - float(pl.loc[(w, p), "population"]))
                for n in defs:
                    rows[n].append(v["obj_count"] - counts[n].get((w, p), 0))
        gaps = [b[0] - a[0] for a, b in zip(samples, samples[1:])]
        stats = lambda d: dict(n=len(d), median_abs=round(statistics.median(map(abs, d)), 2),
                               mean_abs=round(statistics.fmean(map(abs, d)), 2), median_signed=round(statistics.median(d), 2),
                               within_1=round(sum(abs(x) < 1.5 for x in d) / len(d), 3),
                               within_5=round(sum(abs(x) <= 5 for x in d) / len(d), 3))
        result["games"][pre] = dict(samples=len(samples), median_gap_ms=statistics.median(gaps),
                                    total_res=stats(rows["res"]),
                                    by_third={f"{n}_{k}": dict(median=round(statistics.median(d), 2), within_5=round(sum(x <= 5 for x in d) / len(d), 3), n=len(d)) for (n, k), d in sorted(third.items())}, obj_count={n: stats(rows[n]) for n in [*defs, "pop"]})
    out.write_text(json.dumps(result, indent=1), encoding="utf8")
    print(json.dumps(result, indent=1))


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    sage_dir, output = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    data = (root / "data").resolve()
    if sage_dir.is_relative_to(data) and not sage_dir.is_relative_to(data / "external"):
        sys.exit("<sage-dir> apunta a una carpeta privada de data/; solo se admiten datos públicos de SAGE")
    if output.is_relative_to(root) and not output.is_relative_to(data):
        sys.exit("<salida.json> va fuera del repositorio o en data/")
    main(sage_dir, output)
