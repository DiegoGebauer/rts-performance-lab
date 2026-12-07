"""Hoja de validación manual por partida (Markdown en data/validation/, ignorado por Git)."""
import csv
from pathlib import Path


def mmss(ms):
    s = int(round(ms / 1000)); return f"{s // 60}:{s % 60:02d}"


def _rows(proc, name, mid):
    with open(Path(proc) / f"{name}.csv", encoding="utf8") as f:
        return [r for r in csv.DictReader(f) if r["match_id"] == mid]


def make_sheet(proc, out_dir, match_id):
    g = lambda n: _rows(proc, n, match_id)
    m = g("matches")[0]; me = m["me"]; pl = g("players")
    names = {p["number"]: f"{p['civ']} (jugador {p['number']})" for p in pl}
    L = [f"# Validación {m['file']}", "",
         f"match_id `{match_id}` · resultado inferido (RESIGN, fiabilidad media): **{m['my_result']}** · duración {mmss(int(m['duration_ms']))}",
         f"Yo = {names.get(me)}; rival = " + ", ".join(v for k, v in names.items() if k != me), "",
         "Rellena la columna *Visor* con lo que muestra el juego (replay, mismo reloj de partida). Tolerancia sugerida: ±2 s en órdenes y llegadas.", "",
         "## 1. Avances de edad (inicio de investigación vs llegada)", "| Jugador | Edad | Orden (observed) | Inicio efectivo (reconstruido) | Llegada (observed) | Visor inicio | Visor llegada |", "|---|---|---|---|---|---|---|"]
    for r in sorted(g("age_ups"), key=lambda r: (r["player"] != me, int(r["arrival_ms"]))):
        L.append(f"| {names[r['player']]} | {r['age']} | {mmss(int(r['click_ms']))} | {mmss(int(float(r['effective_start_ms'])))} | {mmss(int(r['arrival_ms']))} | | |")
    L += ["", "## 2. Primeras 12 órdenes de mi build order (emitidas, no completadas)", "| t | Orden | Visor (¿se ve en ese momento?) |", "|---|---|---|"]
    bo = [r for r in g("build_order") if r["player"] == me][:12]
    L += [f"| {mmss(int(r['t_ms']))} | {r['kind']}: {r['what']} | |" for r in bo]
    L += ["", "## 3. Idle TC estimado (mis 5 mayores huecos de cola; ESTIMACIÓN; 'tail' = tras la última cola hasta el final)", "| TC (id) | Tipo | Desde | Hasta | Segundos est. | Visor: ¿TC sin producir? | Segundos reales |", "|---|---|---|---|---|---|---|"]
    gp = sorted([r for r in g("idle_tc_gaps") if r["player"] == me], key=lambda r: -float(r["seconds"]))[:5]
    L += [f"| {r['tc_id']} | {r['kind']} | {mmss(int(r['start_ms']))} | {mmss(int(r['end_ms']))} | {float(r['seconds']):.0f} | | |" for r in gp]
    L += ["", "## 4. Mayores intervalos sin órdenes económicas (NO es inactividad real)", "| Desde | Hasta | Segundos | Visor: ¿qué hacías? |", "|---|---|---|---|"]
    og = [r for r in g("order_gaps") if r["player"] == me and r["kind"] == "economic_order"]
    L += [f"| {mmss(int(r['start_ms']))} | {mmss(int(r['end_ms']))} | {float(r['seconds']):.0f} | |" for r in og]
    Path(out_dir).mkdir(parents=True, exist_ok=True)
    p = Path(out_dir) / f"{match_id}.md"; p.write_text("\n".join(L) + "\n", encoding="utf8"); return p
