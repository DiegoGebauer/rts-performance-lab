"""Informe experimental de órdenes de construcción para una grabación terminada.

Uso: spatial_report.py <grabación> [--all] [--until mm:ss] [--svg f] [--html f] [--json f] [--diagnose]
"""

import argparse
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from rtslab.analysis import resources, spatial, spatial_view, threat
from rtslab.config import load as load_config
from rtslab.duel import is_confirmed_duel
from rtslab.events.parse import parse_replay
from rtslab.ingest import header as replay_header, initial_objects, start_positions, terrain
from rtslab.knowledge import catalog as knowledge, refdata
from rtslab.metrics.metrics import orders

FOCUS = spatial.THREAT_ROLES
# aocref es anterior a estos edificios o no los nombra.
NAMES = {71: "Town Center", 1808: "Mule Cart", 1889: "Pasture", 2556: "Settlement"}
NOTICE = ("Experimental. Recursos iniciales, sujetos a agotamiento o tala. "
          "Órdenes emitidas, sin datos de alcance. Presión territorial hipotética.")
CATALOG_NOTICE = ("Experimental. Recursos iniciales, sujetos a agotamiento o tala. "
                  "Órdenes emitidas. Alcance base de catálogo. Presión territorial hipotética.")
ORIENTATION = ("Orientación frente al minimapa sin verificar. "
               "Compara las posiciones respecto a los dos TC.")
MAP_SYMBOLS = {
    "gold": ("Oro", "#a36d00", "3"), "stone": ("Piedra", "#526172", "3"),
    "berries": ("Bayas", "#a72760", "3"), "wood": ("Árboles", "#37733a", "1.4"),
    "herdable": ("Pastoreo", "#785323", "3"), "huntable": ("Caza", "#9b4825", "3"),
    "fish": ("Peces", "#187285", "3"), "relic": ("Reliquia", "#7649a5", "4"),
}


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


# Clases de unidad del DAT: arqueros, infantería, caballería, pólvora, asedio y barcos de guerra.
MILITARY_GROUPS = {0, 6, 12, 13, 22, 23, 35, 36, 44, 47, 51, 54, 55}
MILITARY_NAMES = re.compile(
    r"\b(?:archer|crossbowman|arbalester|skirmisher|militia|man-at-arms|swordsman|champion|"
    r"spearman|pikeman|halberdier|scout cavalry|light cavalry|hussar|knight|cavalier|paladin|"
    r"camel rider|battering ram|capped ram|siege ram|mangonel|onager|scorpion|trebuchet|"
    r"bombard cannon|galley|galleon|fire ship|demolition ship|hand cannoneer)\b", re.IGNORECASE)


def phase_orders(replay, catalog=None):
    prod, research, build = orders(replay)
    by_id = catalog.data.get("objects", {}) if catalog is not None else {}
    queue = []
    for row in prod:
        ident = row["unit_id"]
        group = by_id.get(str(ident), {}).get("class")
        military = (False if row["category"] in ("villager", "non_military") else
                    True if group in MILITARY_GROUPS or MILITARY_NAMES.search(row["unit"]) else None)
        queue.append(dict(seq=row["seq"], t_ms=row["t_ms"], player=row["player"], kind="unit",
                          id=ident, military=military))
    walls = []
    for event in replay["events"]:
        if event["action"] == "WALL":
            payload = event["p"]
            walls.append(dict(seq=event["seq"], t_ms=event["t_ms"], player=event["player"], kind="wall",
                              id=payload.get("building_id"), x=payload.get("x"), y=payload.get("y"),
                              end=spatial.position((payload.get("x_end"), payload.get("y_end")))))
    return ([dict(row, kind="building", id=row["building_id"]) for row in build]
            + [dict(row, kind="tech", id=row["tech_id"]) for row in research] + queue + walls)


def report_data(replay, header, extracted=None, *, until=None, catalog=None, reference_duel=False) -> dict:
    if catalog is not None and (catalog.schema != knowledge.EXTENDED_SCHEMA
                                or catalog.data["build"] != replay["meta"].get("game_build")):
        catalog = None
    players = sorted((dict(number=p["number"], civ=p.get("civ")) for p in replay["players"]),
                     key=lambda p: p["number"])
    numbers = [p["number"] for p in players]
    duel = (reference_duel and len(numbers) == 2) or is_confirmed_duel(replay["meta"]["mode"], len(numbers))
    rows = [row for row in replay_orders(replay) if until is None or row["t_ms"] <= until] if duel else []
    centers = header["positions"]
    resource_map = None
    mismatch = False
    if extracted is not None and extracted["status"] == "ok":
        nomad = extracted.get("start") == "nomad"
        object_centers = {p: point for p, point in initial_objects.town_centers(extracted["objects"]).items()
                          if p in numbers}
        mismatch = header["status"] == "ok" and {
            p: spatial.position(point) for p, point in centers.items()
        } != object_centers
        if nomad or not mismatch:
            centers = object_centers
            resource_map = resources.build(extracted["objects"], centers, rows, players=numbers,
                                           category_source=extracted.get("category_source"))
            resource_map["map_size"] = extracted["map_size"]
    analysis = spatial.analyze(rows, players=numbers, duel=duel, town_centers=centers,
                               resources=resource_map, catalog=catalog)
    changed = {}
    if analysis["bases"].get("source") == "header":
        estimated = spatial.analyze(rows, players=numbers, duel=duel)
        changed = {a["seq"]: b["label"] for a, b in zip(analysis["rows"], estimated["rows"])
                   if a["label"] != b["label"]}
    extractor = {k: v for k, v in extracted.items() if k != "objects"} if extracted is not None else None
    report = dict(players=players, game_build=replay["meta"].get("game_build"), header=header, analysis=analysis,
                extractor=extractor, tc_mismatch=mismatch, resources=resource_map, until_ms=until,
                estimated_label_changes=changed,
                notice=CATALOG_NOTICE if catalog is not None else NOTICE)
    if catalog is not None:
        report["catalog_id"] = catalog.id
    return report


def json_data(report) -> dict:
    resource_map = report["resources"]
    if resource_map is None:
        return report
    return dict(report, resources=dict(
        resource_map,
        objects=[obj for obj in resource_map["objects"] if obj["category"] != "wood"],
        deposits=[{k: v for k, v in deposit.items() if k != "members"} for deposit in resource_map["deposits"]],
    ))


def diagnose(header, extracted) -> dict:
    return dict(
        start_positions=dict(diagnostics=dict(save_version=header["save_version"], validation=header["validation"],
                                              positions=header["positions"]),
                             checks=dict(unique_positions=header["status"] == "ok"), reason=header["reason"]),
        initial_objects={k: extracted[k] for k in ("diagnostics", "checks", "reason")},
    )


def _clock(t_ms):
    minutes, seconds = divmod(t_ms // 1000, 60)
    return f"{minutes:02d}:{seconds:02d}"


def _number(value):
    return "—" if value is None else f"{value:.2f}"


def _base_range_text(row, catalog_id):
    if catalog_id is None or (row["role"] not in spatial.FORTIFICATIONS and row["building_id"] not in spatial.TC_IDS):
        return None
    if row["range_status"] == "base_source":
        return f'alcance base {_number(row["range_tiles"])} casillas ({row["range_source"]})'
    return "alcance base desconocido"


def _point(point):
    return "—" if point is None else f"({_number(point[0])}, {_number(point[1])})"


def _building(building_id):
    return NAMES.get(building_id) or refdata.obj(building_id)


def _economy(row):
    if row is None:
        return "—"
    return f'{_building(row["building_id"])} {_clock(row["t_ms"])} ({_number(row["distance"])} casillas)'


KINDS = {kind: symbol[0].lower() for kind, symbol in MAP_SYMBOLS.items()}


def _side(territory, players):
    named = dict(zip(("a", "b"), (f"J{p}" for p in players)))
    return f"lado {named[territory]}" if territory in named else f"lado {territory}"


def _deposit(entry, resource_map):
    if entry is None:
        return "—"
    deposit = next(d for d in resource_map["deposits"] if d["id"] == entry["id"])
    return (f'{KINDS[entry["type"]]} {_point((deposit["x"], deposit["y"]))} a {_number(entry["distance"])} casillas, '
            f'{_side(entry["territory"], resource_map["players"])}')


def _resource_lines(resource_map):
    players = resource_map["players"]
    if resource_map.get("category_validation") == "not_independent":
        yield ("Categorías del catálogo con respaldo de la tabla interna. Cobertura sin validación independiente. "
               "La caza puede incluir fauna que no da comida.")
    else:
        yield (f'Listas incompletas: {", ".join(KINDS[k] for k in initial_objects.INCOMPLETE_CATEGORIES)}. '
               'Que algo no aparezca no significa que no exista. Oro y piedra, completos en SAGE.')
    for side in ("a", "b", "neutral", "unknown"):
        deposits = [entry for entry in resource_map["deposits"] if entry["territory"] == side]
        if not deposits:
            continue
        wood = [entry for entry in deposits if entry["type"] == "wood"]
        wood_label = "madera reconocida" if resource_map.get("category_validation") == "not_independent" else "madera"
        yield (f'Recursos, {_side(side, players)} · {wood_label}: {len(wood)} depósitos, '
               f'{sum(entry["count"] for entry in wood)} árboles')
        for entry in deposits:
            if entry["type"] != "wood":
                distances = ", ".join(f"J{p} {_number(d)}" for p, d in entry["base_distances"].items())
                yield (f'  {KINDS[entry["type"]]} {_point((entry["x"], entry["y"]))} · {entry["count"]} objetos · '
                       f'a las bases: {distances}')
    for camp in resource_map["camps"]:
        nearby = camp["deposits"]
        nearest = (_deposit(nearby[0], resource_map) if nearby
                   else "coordenadas ausentes" if nearby is None else "sin depósito reconocido cerca")
        yield f'{_clock(camp["t_ms"])} · J{camp["player"]} · {_building(camp["building_id"])} · {nearest}'


def render_text(report, show_all=False):
    header, analysis = report["header"], report["analysis"]
    bases = analysis["bases"]
    lines = [report.get("notice", NOTICE), f'Build {report["game_build"] or "desconocido"} (geometría contrastada solo en 175278) · '
             f'guardado {_number(header["save_version"])} · lector {header["validation"]} '
             f'({header["reason"] or header["status"]})',
             f'Motor v{analysis["algorithm_version"]} · {analysis["reason"] or analysis["status"]}']
    if report["until_ms"] is not None:
        lines.append(f'Órdenes hasta {_clock(report["until_ms"])}')
    extractor = report["extractor"]
    if extractor is not None:
        counts = ", ".join(f"{kind} {n}" for kind, n in extractor["diagnostics"]["category_counts"].items())
        lines.append(f'Objetos iniciales · {extractor["status"]} · {extractor["validation"]}'
                     + (f' · {extractor["reason"]}' if extractor["reason"] else ""))
        if extractor.get("start") == "nomad":
            lines.append("Inicio Nomad · sin centros urbanos iniciales.")
        elif report["tc_mismatch"]:
            lines.append("Los lectores discrepan sobre los TC iniciales. Se usa el lector de TC.")
        if counts:
            lines.append(f'Recuento del extractor · {counts}')
    for player in report["players"]:
        p = player["number"]
        lines.append(f'Jugador {p} · {player["civ"] or "civ desconocida"}')
        base = bases.get("players", {}).get(p)
        if base:
            lines.append(f'  TC de cabecera {_point(base["header"])} · estimada {_point(base["estimated"])} '
                         f'· separación {_number(base["distance"])} casillas · usada {_point(base["used"])} '
                         f'({bases["source"]})')

    if report["resources"] is not None:
        lines.extend(_resource_lines(report["resources"]))

    for row in analysis["rows"]:
        catalog_range = _base_range_text(row, report.get("catalog_id"))
        if not show_all and row["role"] not in FOCUS and not catalog_range:
            continue
        change = report["estimated_label_changes"].get(row["seq"])
        alternative = f" · etiqueta con base estimada {change}" if change else ""
        repeat = f' · repetición de #{row["repeat_of_seq"]}' if row["repeat_of_seq"] is not None else ""
        lines.append(f'{_clock(row["t_ms"])} · J{row["player"]} · {_building(row["building_id"])} '
                     f'{_point((row["x"], row["y"]))} · base propia {_number(row["distance_own"])} '
                     f'· base rival {_number(row["distance_rival"])} casillas · {row["zone"]} / {row["label"]} '
                     f'· economía propia {_economy(row["near_own_economy"])} '
                     f'· rival {_economy(row["near_rival_economy"])}{alternative}{repeat}')
        if catalog_range:
            lines[-1] += f" · {catalog_range}"
        if row["role"] in spatial.FORTIFICATIONS:
            deposits = row["nearest_deposits"] or {}
            near = [_deposit(deposits.get(kind), report["resources"]) if deposits.get(kind)
                    else f"{KINDS[kind]} sin depósito reconocido" if report.get("catalog_id") else f"sin {KINDS[kind]}"
                    for kind in ("gold", "stone")]
            lines.append(f'  Más cercanos: {near[0]} · {near[1]}'
                         f' · campamento propio {_economy(row["nearest_own_camp"])}'
                         f' · rival {_economy(row["nearest_rival_camp"])}')

    for p, summary in analysis["summary"].items():
        coverage, signal = summary["coverage"], summary["tower_rush_signal"]
        lines.append(f'J{p} · {coverage["build_orders"]} BUILD, {coverage["with_coordinates"]} con coordenadas, '
                     f'{coverage["with_known_zone"]} con zona · {summary["forward_builds"]} forward '
                     f'· torres {summary["forward_towers"]} forward / {summary["defensive_towers"]} defensivas '
                     f'· castillos {summary["forward_castles"]} forward / {summary["defensive_castles"]} defensivos '
                     f'· {summary["potential_pressure"]} torres o castillos cerca de economía rival '
                     f'· señal tower rush {signal["status"]}' +
                     (f' (órdenes {", ".join(map(str, signal["seqs"]))})' if signal["seqs"] else ""))
        pressure = summary["territorial_pressure"]
        near = summary["near_rival_resources"]
        rival_counts = "—" if near is None else f'oro {len(near["gold"])}, piedra {len(near["stone"])}'
        cluster = summary["forward_cluster"]
        seqs = ", ".join(map(str, pressure["seqs"]))
        lines.append(f'  Torres y castillos cerca de depósitos del lado rival · {rival_counts}'
                     f' · grupo forward {cluster if cluster is not None else "—"}'
                     f' · presión territorial {pressure["status"]}' + (f' (órdenes {seqs})' if seqs else ""))
    return "\n".join(lines)


def render_svg(report):
    from xml.etree.ElementTree import Element, SubElement, tostring

    analysis = report["analysis"]
    colors = ("#1759ab", "#a73817")
    palette = {p["number"]: colors[i % len(colors)] for i, p in enumerate(report["players"])}
    points = []
    for row in analysis["rows"]:
        point = spatial.position((row["x"], row["y"]))
        if point is not None and row["repeat_of_seq"] is None:
            label = (f'{_building(row["building_id"])} {_clock(row["t_ms"])}'
                     if row["role"] in FOCUS else "")
            points.append((point, row["player"], row["role"], label, row["t_ms"],
                           _base_range_text(row, report.get("catalog_id"))))
    for p, base in analysis["bases"].get("players", {}).items():
        for kind in ("header", "estimated"):  # sin texto: forma y color bastan
            if base[kind] is not None:
                points.append((base[kind], p, kind, "", None, None))

    resource_map = report["resources"]
    if not analysis["bases"]:
        centers = (initial_objects.town_centers(resource_map["objects"]) if resource_map is not None
                   else report["header"]["positions"])
        points.extend((point, p, "header", "", None, None) for p, point in centers.items())
    limit = max((max(point) for point, *_ in points), default=1)
    if resource_map is not None:
        limit = max(limit, resource_map["map_size"])
    limit = max(limit, 1)

    def project(x, y):
        x, y = x / limit, y / limit
        return 130 + 270 * (x + y), 335 + 270 * (y - x)

    svg = Element("svg", xmlns="http://www.w3.org/2000/svg", viewBox="0 0 920 725", role="img")
    SubElement(svg, "title").text = "Mapa experimental de órdenes de construcción"
    notice = report.get("notice", NOTICE)
    SubElement(svg, "desc").text = f"{notice} {ORIENTATION}"
    SubElement(svg, "rect", width="920", height="725", fill="white")
    corners = [project(x, y) for x, y in ((0, 0), (limit, 0), (limit, limit), (0, limit))]
    SubElement(svg, "polygon", points=" ".join(f"{x},{y}" for x, y in corners),
               fill="#f5f2e9", stroke="#827d70")
    if resource_map is not None:
        for obj in resource_map["objects"]:
            symbol = MAP_SYMBOLS.get(obj["category"])
            if symbol is None:
                continue
            _, fill, size = symbol
            x, y = project(obj["x"], obj["y"])
            SubElement(svg, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r=size, fill=fill,
                       stroke=palette.get(obj["owner"], "none"))
    labels = Element("g", {"font-family": "sans-serif", "font-size": "12"})
    placed = []
    for point, p, kind, label, time, range_text in points:
        x, y = project(*point)
        color = palette.get(p, "#555")
        if time is not None:
            group = SubElement(svg, "g", {"data-t": str(time), "font-family": "sans-serif", "font-size": "12"})
            if range_text is not None:
                SubElement(group, "title").text = range_text
            d = 4 if label else 2.5
            vertices = ((x, y - d), (x + d, y), (x, y + d), (x - d, y))
            SubElement(group, "polygon", points=" ".join(f"{px:.2f},{py:.2f}" for px, py in vertices), fill=color)
            if label:
                tx, ty = x + 8, y - 3
                while any(abs(tx - ox) < 110 and abs(ty - oy) < 14 for ox, oy in placed):
                    ty += 14
                placed.append((tx, ty))
                if ty > y - 3:
                    SubElement(group, "line", x1=f"{x:.2f}", y1=f"{y:.2f}", x2=f"{tx:.2f}", y2=f"{ty-4:.2f}", stroke=color)
                SubElement(group, "text", {"paint-order": "stroke", "stroke-width": "3"}, x=f"{tx:.2f}", y=f"{ty:.2f}",
                           fill=color, stroke="white").text = label
        elif kind == "header":
            SubElement(svg, "rect", x=f"{x-5:.2f}", y=f"{y-5:.2f}", width="10", height="10", fill=color)
        else:
            SubElement(svg, "circle", cx=f"{x:.2f}", cy=f"{y:.2f}", r="7", stroke=color, fill="none")
    for i, player in enumerate(report["players"]):
        SubElement(labels, "text", x="20", y=str(30 + 18 * i), fill=palette[player["number"]]).text = (
            f'Jugador {player["number"]} · {player["civ"] or "civ desconocida"}')
    if resource_map is not None:
        for i, (kind, (name, fill, size)) in enumerate(MAP_SYMBOLS.items()):
            if kind in resource_map["incomplete_categories"]:
                name += "*"
            elif kind in resource_map.get("unreliable_categories", ()):
                name += "?"
            x = 24 + 106 * i
            SubElement(labels, "circle", cx=str(x), cy="646", r=size, fill=fill)
            SubElement(labels, "text", x=str(x + 10), y="650").text = name
    SubElement(labels, "text", x="20", y="669").text = (
        "Cuadrado: TC inicial · círculo hueco: base estimada · rombo: orden · puntos: recursos iniciales "
        + ("(cobertura sin validación independiente)" if resource_map is not None
           and resource_map.get("category_validation") == "not_independent" else "(* lista incompleta)"))
    SubElement(labels, "text", x="20", y="688").text = ORIENTATION
    SubElement(labels, "text", x="20", y="707").text = notice
    svg.append(labels)
    return tostring(svg, encoding="unicode")


def render_html(report):
    latest = max((row["t_ms"] for row in report["analysis"]["rows"]), default=0)
    seconds = ((report["until_ms"] if report["until_ms"] is not None else latest) + 999) // 1000
    return f'''<!doctype html>
<html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Mapa espacial experimental</title>
<style>body {{ font: 1rem system-ui; margin: 1rem; }} svg {{ display: block; max-width: 100%; width: 920px; }}</style>
<label>Órdenes hasta <input id="time" type="range" min="0" max="{seconds}" value="{seconds}">
<output id="clock" for="time">{_clock(seconds * 1000)}</output></label>
{render_svg(report)}
<script>
const slider = document.getElementById("time"), clock = document.getElementById("clock");
const orders = document.querySelectorAll("[data-t]");
slider.addEventListener("input", () => {{
  const s = Number(slider.value), pad = n => String(n).padStart(2, "0");
  clock.value = pad(Math.floor(s / 60)) + ":" + pad(s % 60);
  for (const order of orders) order.style.display = Number(order.dataset.t) > s * 1000 ? "none" : "";
}});
</script></html>
'''


def _parse_clock(value):
    match = re.fullmatch(r"([0-9]+):([0-5][0-9])", value)
    if match is None:
        raise argparse.ArgumentTypeError("Usa mm:ss con segundos entre 00 y 59.")
    return (60 * int(match[1]) + int(match[2])) * 1000


def select_catalog(build, directory=None, *, data_dir=None):
    if directory is not None:
        try:
            catalog = knowledge.load_folder(directory)
        except ValueError:
            return None, "Se rechazó --catalog porque la carpeta o el hash es inválido."
        if build is None or catalog.data["build"] != build:
            return None, "Se rechazó --catalog porque el build de la grabación es desconocido o distinto."
        if catalog.schema < knowledge.EXTENDED_SCHEMA:
            return None, "Se rechazó --catalog porque Spatial requiere un catálogo del esquema 4."
        return catalog, None
    if build is not None:
        catalog, status = knowledge.load(build, data_dir if data_dir is not None else load_config()["data_dir"])
        if status == "invalid":
            return None, "Se rechazó el catálogo del build porque su puntero o contenido es inválido."
        if catalog is not None and catalog.schema == knowledge.EXTENDED_SCHEMA:
            return catalog, None
    return None, None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--json", type=Path)
    parser.add_argument("--svg", type=Path)
    parser.add_argument("--html", type=Path)
    parser.add_argument("--until", type=_parse_clock)
    parser.add_argument("--diagnose", action="store_true")
    parser.add_argument("--catalog", type=Path)
    args = parser.parse_args()
    if args.diagnose:
        build = None
        try:
            _, raw, _, save = replay_header.read_header(args.recording)
            build = replay_header.parse_build(raw, save)
        except (OSError, ValueError):
            pass
        catalog, warning = select_catalog(build, args.catalog)
        if warning:
            print(warning, file=sys.stderr)
        extracted = initial_objects.read(args.recording, catalog.spatial_categories() if catalog else None)
        diagnostics = diagnose(start_positions.read(args.recording), extracted)
        if catalog:
            diagnostics["initial_objects"].update(category_source=catalog.id, category_validation="not_independent")
        print(json.dumps(diagnostics, ensure_ascii=False, allow_nan=False, indent=2))
        return
    try:
        json_path = output_path(args.json) if args.json else None
        svg_path = output_path(args.svg) if args.svg else None
        html_path = output_path(args.html) if args.html else None
        targets = [p for p in (json_path, svg_path, html_path) if p is not None]
        if len(targets) != len(set(targets)):
            raise ValueError("Usa rutas de salida distintas para JSON, SVG y HTML.")
    except ValueError as error:
        parser.error(str(error))
    try:
        replay = parse_replay(args.recording)
        if not replay["meta"]["usable"]:
            parser.exit(1, "La grabación no es utilizable.\n")
        if not replay["meta"]["end_confirmed"]:
            parser.exit(1, "La grabación no confirma el final de la partida.\n")
        catalog, warning = select_catalog(replay["meta"].get("game_build"), args.catalog)
        if warning:
            print(warning, file=sys.stderr)
        extracted = initial_objects.read(args.recording, catalog.spatial_categories() if catalog else None)
        report = report_data(replay, start_positions.read(args.recording), extracted, until=args.until, catalog=catalog)
        if json_path:
            write_new(json_path, json.dumps(json_data(report), ensure_ascii=False, allow_nan=False, indent=2) + "\n")
        if svg_path:
            write_new(svg_path, render_svg(report))
        if html_path:
            land = terrain.read(args.recording)
            cutoff = replay["meta"]["duration_ms"] if args.until is None else min(args.until, replay["meta"]["duration_ms"])
            phase = spatial_view.analyze(report, phase_orders(replay, catalog), catalog, threat.load_table(),
                                         t_ms=cutoff, dimension=land["dimension"], include_exposure=False)
            model = spatial_view.build(report, phase, land, label_building=_building, t_ms=cutoff)
            write_new(html_path, spatial_view.render_html(model))
    except OSError:
        parser.exit(1, "No se pudo leer la grabación o crear la salida. Comprueba que la salida no exista.\n")
    except ValueError as error:
        parser.exit(1, f"{error}\n")
    print(render_text(report, show_all=args.all))


if __name__ == "__main__":
    main()
