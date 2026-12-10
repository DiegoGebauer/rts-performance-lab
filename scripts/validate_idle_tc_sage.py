"""Valida Idle TC frente a la cola real de los TC en SAGE (export de 1 s). Herramienta de investigación, no del producto.

Uso (desde la raíz, con .venv, que incluye pyarrow y pandas de requirements-ui.lock):
    set PYTHONUTF8=1
    .venv\\Scripts\\python.exe scripts\\validate_idle_tc_sage.py --out <salida.json> 01328 02280 01864
    .venv\\Scripts\\python.exe scripts\\validate_idle_tc_sage.py --src <otro worktree>\\src --out <v1.json> 01328 02280 01864

Entradas (solo lectura, nunca se descargan ni se copian):
- `<sage-dir>/export1s/<prefijo>/export1s_parquet.zip`: verdad de campo (tablas world, players, entities).
- `<sage-dir>/aoe2rec/sage_may2026_<prefijo>*.aoe2record`: la grabación pública de esa partida.
  Por defecto `<sage-dir>` es `data/external/sage`, ignorado por Git. La descarga es manual, con la revisión fijada
  en `research/sage_s2c.md` §1 (dataset Siewart/sage, revisión 4a5f4331).
- `--src`: el código cuyo estimador se evalúa (por defecto `src/` de este repositorio). Para comparar versiones,
  apunta a la carpeta `src` de un worktree o de una copia de otro commit.

Salida: un JSON con, por jugador, la verdad y la estimación por edad, y las versiones usadas (Python, pyarrow,
pandas, mgz, `IDLE_TC_VERSION` e identificador del dataset de referencia), y los hashes de las entradas. Se
escribe fuera del repositorio o en data/ (ignorado). Por consola, el error y el MAE por jugador.

Método (idéntico a S2c, `research/sage_s2c.md` §2): la verdad son los tramos con la cola de cada TC vacía, a
partir de su primera orden de aldeano, ignorando huecos de menos de 2 s y repartidos por edad según
`players.currentAge`. El estimador se ejecuta sin modificar sobre la grabación, con las llegadas de edad tomadas de
SAGE, para aislar el error de Idle TC del de la detección de edades. Variante principal: exponente de lote 1,0 y, si
existe, la regla `earliest_finish`.

Límites: solo builds y partidas de SAGE (hoy, 3 partidas de Arabia 1v1 en el build 175278, ELO 2100–2300); las
mismas sirvieron para diagnosticar E6a, así que no es una evaluación independiente. No modela cancelaciones,
órdenes rechazadas, housed ni bonificaciones de civ. Se niega a leer fuera de `<sage-dir>` y a usar como
`<sage-dir>` cualquier carpeta privada de data/ (raw, processed, web…): nunca procesa grabaciones privadas.
"""
import argparse, collections, glob, hashlib, importlib.metadata as md, io, json, platform, re, sys, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AGES = ["Dark Age", "Feudal Age", "Castle Age", "Imperial Age"]
MIN_S = 2.0


def args():
    p = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    p.add_argument("prefixes", nargs="+", help="prefijos numéricos de las partidas de SAGE, p. ej. 01328")
    p.add_argument("--sage-dir", type=Path, default=ROOT / "data" / "external" / "sage")
    p.add_argument("--src", type=Path, default=ROOT / "src", help="carpeta src del código que se evalúa")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    sage = a.sage_dir.resolve(); data = (ROOT / "data").resolve()
    if sage.is_relative_to(data) and not sage.is_relative_to(data / "external"):
        p.error("--sage-dir apunta a una carpeta privada de data/; solo se admiten datos públicos de SAGE")
    out = a.out.resolve()
    if out.is_relative_to(ROOT.resolve()) and not out.is_relative_to(data):
        p.error("--out dentro del repositorio: escríbelo fuera o en data/, que Git ignora")
    bad = [x for x in a.prefixes if not re.fullmatch(r"\d{3,6}", x)]
    if bad:
        p.error(f"prefijos no válidos: {bad}")
    return a, sage, out


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def inside(path, base):
    path = Path(path).resolve()
    if not path.is_relative_to(base):
        raise SystemExit(f"entrada fuera de --sage-dir: {path.name}")
    return path


def split(a, b, bounds):
    cuts = [("Dark Age", 0)] + [(g, bounds[g]) for g in AGES[1:] if g in bounds]; out = []
    for i, (name, start) in enumerate(cuts):
        end = cuts[i + 1][1] if i + 1 < len(cuts) else float("inf"); lo, hi = max(a, start), min(b, end)
        if hi > lo:
            out.append((name, (hi - lo) / 1000))
    return out


def primary(rows):
    rules = {r.get("multi_tc_rule") for r in rows}
    main = "earliest_finish" if "earliest_finish" in rules else None
    return [r for r in rows if r["batch_exponent"] == 1.0 and r.get("multi_tc_rule") == main]


def truth_idle(series, first, times, ages_truth):
    """TC-segundos con cola vacía por jugador y edad (verdad de SAGE)."""
    wins = sorted(times); truth = collections.defaultdict(lambda: collections.defaultdict(float))

    def close(p, run, t, bounds):
        if run is not None and t - run >= MIN_S * 1000:
            for name, sec in split(run, t, bounds):
                truth[p][name] += sec

    for (p, b), f in first.items():
        start = 0 if f < 10_000 else f; s = series.get(b, {}); run = None
        bounds = {name: t for (pp, name), t in ages_truth.items() if pp == p}
        for w in wins:
            t = times[w]
            if t < start or w not in s:
                close(p, run, t, bounds); run = None; continue
            if s[w] == 0 and run is None:
                run = t
            elif s[w] != 0 and run is not None:
                close(p, run, t, bounds); run = None
        close(p, run, times[wins[-1]], bounds)
    return truth


def main():
    a, sage, out = args()
    sys.path.insert(0, str(a.src.resolve()))
    import pyarrow as pa, pyarrow.compute as pc, pyarrow.parquet as pq
    from rtslab.events.parse import parse_replay
    from rtslab.knowledge import refdata as R
    from rtslab.metrics import metrics as M

    result = dict(src=a.src.name, inputs={}, players={}, versions=dict(
        python=platform.python_version(), pyarrow=pa.__version__, pandas=md.version("pandas"), mgz=md.version("mgz"),
        idle_tc_version=getattr(M, "IDLE_TC_VERSION", 1), dataset=R.dataset_id()))
    for pre in a.prefixes:
        zpath = inside(sage / "export1s" / pre / "export1s_parquet.zip", sage)
        recs = sorted(glob.glob(str(sage / "aoe2rec" / f"sage_may2026_{pre}*.aoe2record")))
        if len(recs) != 1:
            raise SystemExit(f"{pre}: se esperaba una grabación de SAGE y hay {len(recs)}")
        rec = inside(recs[0], sage)
        result["inputs"][pre] = dict(export=sha256(zpath), recording=sha256(rec))
        z = zipfile.ZipFile(zpath)
        table = lambda n, cols=None: pq.read_table(io.BytesIO(z.read(n + ".parquet")), columns=cols)
        world = table("world").to_pandas(); times = dict(zip(world["sage:windowId"], world["time"]))
        pl = table("players", ["sage:windowId", "id", "currentAge", "civilization"]).to_pandas()
        civ = {int(p): int(g["civilization"].iloc[-1]) for p, g in pl.groupby("id")}
        ages_truth = {}
        for p, g in pl.groupby("id"):
            g = g.sort_values("sage:windowId"); base = g["currentAge"].iloc[0]
            for k, name in enumerate(AGES[1:], start=1):
                h = g[g["currentAge"] >= base + k]
                if len(h):
                    ages_truth[(int(p), name)] = int(times[int(h["sage:windowId"].iloc[0])])
        r = parse_replay(rec, ()); prod, research, _ = M.orders(r); dur = r["meta"]["duration_ms"]
        ages = []
        for (p, name), t in sorted(ages_truth.items()):
            clicks = [o["t_ms"] for o in research if o["player"] == p and o["tech"] == name and o["t_ms"] <= t]
            click = clicks[-1] if clicks else None
            ages.append(dict(player=p, age=name, order_ms=click, click_ms=click,
                             effective_start_ms=t - R.TC_SECONDS[name] * 1000, arrival_ms=t))
        est = primary(M.idle_tc(prod, research, ages, dur, 1.0)[0])
        tc_ids = sorted({b for o in prod if o["category"] == "villager" for b in o["building_ids"]})
        ent = table("entities", ["sage:windowId", "id", "masterId", "ownerId", "productionQueue"])
        ent = ent.filter(pc.is_in(ent["id"], value_set=pa.array(tc_ids, pa.int32()))).to_pandas()  # pyright: ignore[reportAttributeAccessIssue]
        series = collections.defaultdict(dict)
        for x in ent.itertuples(index=False):
            series[int(x.id)][int(x[0])] = 0 if x.productionQueue is None else len(x.productionQueue)
        first = {}
        for o in sorted(prod, key=lambda o: o["t_ms"]):
            if o["category"] == "villager":
                for b in o["building_ids"]:
                    first.setdefault((o["player"], b), o["t_ms"])
        truth = truth_idle(series, first, times, ages_truth)
        for p in sorted(truth):
            rows = [e for e in est if e["player"] == p]
            result["players"][f"{pre}:{p}"] = dict(
                civ_id=civ.get(p), n_tcs=rows[0]["n_tcs"] if rows else None,
                multi=rows[0]["multi_target_orders"] if rows else None,
                ambiguous=rows[0].get("ambiguous_multi_orders") if rows else None,
                truth={g: round(truth[p].get(g, 0.0), 1) for g in AGES}, est={e["age"]: e["idle_s"] for e in rows})
    errors = {k: round(sum(v["est"].values()) - sum(v["truth"].values()), 1) for k, v in result["players"].items()}
    result["error_total_s"] = errors
    result["mae_s"] = round(sum(abs(e) for e in errors.values()) / len(errors), 1) if errors else None
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf8")
    for k, e in errors.items():
        print(f"{k}\terror {e:+.1f} s")
    print(f"MAE {result['mae_s']} s · Idle TC v{result['versions']['idle_tc_version']}")


if __name__ == "__main__":
    main()
