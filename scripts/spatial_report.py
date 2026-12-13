"""Informe experimental de órdenes de construcción para una grabación terminada.

Uso (desde la raíz): .venv\\Scripts\\python.exe -X utf8 scripts\\spatial_report.py <grabación> [--all] [--svg f] [--json f]
"""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtslab.analysis import spatial
from rtslab.duel import is_confirmed_duel
from rtslab.events.parse import parse_replay
from rtslab.ingest import start_positions
from rtslab.knowledge import refdata
from rtslab.metrics.metrics import orders

FOCUS = {"tower", "castle", "military"}
# aocref es anterior a estos edificios o no los nombra.
NAMES = {71: "Town Center", 1808: "Mule Cart", 1889: "Pasture", 2556: "Settlement"}
NOTICE = ("Experimental. Se muestran órdenes de construcción. La proximidad no confirma "
          "edificios terminados, daño, bajas, alcance ni intención.")
ORIENTATION = ("Orientación frente al minimapa sin verificar. "
               "Compara las posiciones respecto a los dos TC.")


def output_path(path):
    target = path.resolve()
    if target.is_relative_to(ROOT) and not target.is_relative_to(ROOT / "data"):
        raise ValueError("Escribe la salida fuera del repositorio o dentro de data/.")
    return target


def write_new(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", encoding="utf-8") as stream:
        stream.write(content)


def replay_orders(replay):
    _, research, build = orders(replay)
    return [dict(row, kind="building", id=row["building_id"]) for row in build] + [
        dict(row, kind="tech", id=row["tech_id"]) for row in research
    ]


def report_data(replay, header):
    players = sorted((dict(number=p["number"], civ=p.get("civ")) for p in replay["players"]),
                     key=lambda p: p["number"])
    numbers = [p["number"] for p in players]
    duel = is_confirmed_duel(replay["meta"]["mode"], len(numbers))
    rows = replay_orders(replay) if duel else []
    analysis = spatial.analyze(rows, players=numbers, duel=duel, town_centers=header["positions"])
    changed = {}
    if analysis["bases"].get("source") == "header":
        estimated = spatial.analyze(rows, players=numbers, duel=duel)
        changed = {a["seq"]: b["label"] for a, b in zip(analysis["rows"], estimated["rows"])
                   if a["label"] != b["label"]}
    return dict(players=players, game_build=replay["meta"].get("game_build"), header=header, analysis=analysis,
                estimated_label_changes=changed,
                notice=NOTICE)


def _clock(t_ms):
    minutes, seconds = divmod(t_ms // 1000, 60)
    return f"{minutes:02d}:{seconds:02d}"


def _number(value):
    return "—" if value is None else f"{value:.2f}"


def _point(point):
    return "—" if point is None else f"({_number(point[0])}, {_number(point[1])})"


def _building(building_id):
    return NAMES.get(building_id) or refdata.obj(building_id)


def _economy(row):
    if row is None:
        return "—"
    return f'{_building(row["building_id"])} {_clock(row["t_ms"])} ({_number(row["distance"])} casillas)'


def render_text(report, show_all=False):
    header, analysis = report["header"], report["analysis"]
    bases = analysis["bases"]
    lines = [NOTICE, f'Build {report["game_build"] or "desconocido"} (geometría contrastada solo en 175278) · '
             f'guardado {_number(header["save_version"])} · lector {header["validation"]} '
             f'({header["reason"] or header["status"]})',
             f'Motor v{analysis["algorithm_version"]} · {analysis["reason"] or analysis["status"]}']
    for player in report["players"]:
        p = player["number"]
        lines.append(f'Jugador {p} · {player["civ"] or "civ desconocida"}')
        base = bases.get("players", {}).get(p)
        if base:
            lines.append(f'  TC de cabecera {_point(base["header"])} · estimada {_point(base["estimated"])} '
                         f'· separación {_number(base["distance"])} casillas · usada {_point(base["used"])} '
                         f'({bases["source"]})')

    for row in analysis["rows"]:
        if not show_all and row["role"] not in FOCUS:
            continue
        change = report["estimated_label_changes"].get(row["seq"])
        alternative = f" · etiqueta con base estimada {change}" if change else ""
        repeat = f' · repetición de #{row["repeat_of_seq"]}' if row["repeat_of_seq"] is not None else ""
        lines.append(f'{_clock(row["t_ms"])} · J{row["player"]} · {_building(row["building_id"])} '
                     f'{_point((row["x"], row["y"]))} · base propia {_number(row["distance_own"])} '
                     f'· base rival {_number(row["distance_rival"])} casillas · {row["zone"]} / {row["label"]} '
                     f'· economía propia {_economy(row["near_own_economy"])} '
                     f'· rival {_economy(row["near_rival_economy"])}{alternative}{repeat}')

    for p, summary in analysis["summary"].items():
        coverage, signal = summary["coverage"], summary["tower_rush_signal"]
        lines.append(f'J{p} · {coverage["build_orders"]} BUILD, {coverage["with_coordinates"]} con coordenadas, '
                     f'{coverage["with_known_zone"]} con zona · {summary["forward_builds"]} forward '
                     f'· torres {summary["forward_towers"]} forward / {summary["defensive_towers"]} defensivas '
                     f'· castillos {summary["forward_castles"]} forward / {summary["defensive_castles"]} defensivos '
                     f'· {summary["potential_pressure"]} torres o castillos cerca de economía rival '
                     f'· señal tower rush {signal["status"]}' +
                     (f' (órdenes {", ".join(map(str, signal["seqs"]))})' if signal["seqs"] else ""))
    return "\n".join(lines)


def render_svg(report):
    from xml.etree.ElementTree import Element, SubElement, tostring

    analysis = report["analysis"]
    colors = ("#1759ab", "#a73817")
    palette = {p["number"]: colors[i % len(colors)] for i, p in enumerate(report["players"])}
    points = []
    for row in analysis["rows"]:
        point = spatial.position((row["x"], row["y"]))
        if point is not None and row["role"] in FOCUS | {"economy"} and row["repeat_of_seq"] is None:
            label = (f'{_building(row["building_id"])} {_clock(row["t_ms"])}'
                     if row["role"] in FOCUS else "")
            points.append((point, row["player"], row["role"], label))
    for p, base in analysis["bases"].get("players", {}).items():
        for kind in ("header", "estimated"):  # sin texto: forma y color bastan
            if base[kind] is not None:
                points.append((base[kind], p, kind, ""))

    limit = max((max(point) for point, _, _, _ in points), default=1)
    limit = max(limit, 1)

    def project(x, y):
        x, y = x / limit, y / limit
        return 130 + 270 * (x + y), 335 + 270 * (y - x)

    svg = Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 920 725", role="img")
    SubElement(svg, "title").text = "Mapa experimental de órdenes de construcción"
    SubElement(svg, "desc").text = f"{NOTICE} {ORIENTATION}"
    SubElement(svg, "rect", width="920", height="725", fill="white")
    corners = [project(x, y) for x, y in ((0, 0), (limit, 0), (limit, limit), (0, limit))]
    SubElement(svg, "polygon", points=" ".join(f"{x},{y}" for x, y in corners),
               fill="#f5f2e9", stroke="#827d70")
    labels = Element("g", {"font-family": "sans-serif", "font-size": "12"})
    placed = []
    for point, p, kind, label in points:
        x, y = project(*point)
        color = palette.get(p, "#555")
        if kind == "header":
            SubElement(svg, "rect", x=f"{x-5:.2f}", y=f"{y-5:.2f}", width="10", height="10", fill=color)
        else:
            radius = "2" if kind == "economy" else "7" if kind == "estimated" else "4"
            SubElement(svg, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r=radius, stroke=color,
                       fill="none" if kind == "estimated" else color)
        if label:
            tx, ty = x + 8, y - 3
            while any(abs(tx - ox) < 110 and abs(ty - oy) < 14 for ox, oy in placed):
                ty += 14  # baja la etiqueta hasta que no tape otra
            placed.append((tx, ty))
            if ty > y - 3:
                SubElement(svg, "line", x1=f"{x:.2f}", y1=f"{y:.2f}", x2=f"{tx:.2f}", y2=f"{ty-4:.2f}", stroke=color)
            SubElement(labels, "text", x=f"{tx:.2f}", y=f"{ty:.2f}", fill=color).text = label
    for i, player in enumerate(report["players"]):
        SubElement(labels, "text", x="20", y=str(30 + 18 * i), fill=palette[player["number"]]).text = (
            f'Jugador {player["number"]} · {player["civ"] or "civ desconocida"}')
    SubElement(labels, "text", x="20", y="648").text = (
        "Cuadrado: TC · círculo hueco: base estimada · punto: orden económica · círculo con hora: orden militar")
    SubElement(labels, "text", x="20", y="674").text = ORIENTATION
    SubElement(labels, "text", x="20", y="700").text = NOTICE
    svg.append(labels)
    return tostring(svg, encoding="unicode")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--svg", type=Path)
    args = parser.parse_args()
    try:
        json_path = output_path(args.json) if args.json else None
        svg_path = output_path(args.svg) if args.svg else None
        if json_path is not None and json_path == svg_path:
            raise ValueError("Usa rutas de salida distintas para JSON y SVG.")
    except ValueError as error:
        parser.error(str(error))
    try:
        replay = parse_replay(args.recording)
        if not replay["meta"]["usable"]:
            parser.exit(1, "La grabación no es utilizable.\n")
        if not replay["meta"]["end_confirmed"]:
            parser.exit(1, "La grabación no confirma el final de la partida.\n")
        report = report_data(replay, start_positions.read(args.recording))
        if json_path:
            write_new(json_path, json.dumps(report, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        if svg_path:
            write_new(svg_path, render_svg(report))
    except OSError:
        parser.exit(1, "No se pudo leer la grabación o crear la salida. Comprueba que la salida no exista.\n")
    print(render_text(report, show_all=args.all))


if __name__ == "__main__":
    main()
