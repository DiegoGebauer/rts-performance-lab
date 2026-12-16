"""Contraste puro (sin I/O) de un resultado de la app contra observaciones manuales del usuario."""
AGES = ("Dark Age", "Feudal Age", "Castle Age", "Imperial Age")


def sec(s):
    m, x = s.split(":"); return int(m) * 60 + int(x)


def mmss(ms):
    return "—" if ms is None else f"{int(ms) // 60000}:{(int(ms) // 1000) % 60:02d}"


def primary_idle_rows(rows):
    """Selecciona la regla principal de una sola versión, con sus exponentes de lote."""
    primary = [row for row in rows if row.get("multi_tc_rule") == "earliest_finish"
               or ("multi_tc_rule" not in row and row.get("algorithm_version", 1) == 1)]
    version = max((row.get("algorithm_version", 1) for row in primary), default=1)
    return [row for row in primary if row.get("algorithm_version", 1) == version]


def compare(res, obs):
    """Filas (métrica, observado, calculado, diferencia) con lo que `obs` tenga; nada se inventa ni se rellena con 0."""
    m = res["meta"]; me = m.get("me"); rows = []
    civ = {p["number"]: p["civ"] for p in res["players"]}
    if "civs" in obs and me is not None:
        rows.append(("Civ propia", obs["civs"]["me"], civ.get(me), None))
        rows.append(("Civ rival", obs["civs"]["rival"], next((c for n, c in civ.items() if n != me), None), None))
    if obs.get("map"):
        rows.append(("Mapa", obs["map"], m.get("map_name"), None))
    if obs.get("result"):
        rows.append(("Resultado", obs["result"], m.get("my_result"), None))
    if obs.get("duration"):
        d = m["duration_ms"] / 1000; rows.append(("Duración", obs["duration"], mmss(m["duration_ms"]), f"{d - sec(obs['duration']):+.0f} s"))
    A = {a["age"]: a for a in res["tables"].get("age_ups", []) if a["player"] == me}
    for age, ob in (obs.get("arrival") or {}).items():
        got = A.get(age); rows.append((f"Llegada {age}", ob, mmss(got["arrival_ms"]) if got else None,
                                       f"{got['arrival_ms'] / 1000 - sec(ob):+.1f} s" if got else None))
    I = [r for r in primary_idle_rows(res["tables"].get("idle_tc", []))
         if r["player"] == me and r["batch_exponent"] == 1.0]
    for age, ob in (obs.get("idle_by_age") or {}).items():
        values = [r["idle_s"] for r in I if r["age"] == age]
        # Una fila sin estimación deja el total sin valor: una suma parcial engañaría.
        got = sum(values) if I and None not in values else None
        rows.append((f"Idle TC {age} (s)", ob, None if got is None else round(got, 1), None if got is None else f"{got - ob:+.1f} s"))
    tot = obs.get("idle_total", obs.get("idle_tc_total_s"))
    if tot is not None and I:
        values = [r["idle_s"] for r in I]
        got = None if None in values else sum(values)
        rows.append(("Idle TC total (s)", tot, None if got is None else round(got, 1),
                     None if got is None else f"{got - tot:+.1f} s"))
    return rows
