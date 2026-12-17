"""Evalúa Idle TC con observaciones manuales de partidas de control terminadas."""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from rtslab.events.parse import parse_replay
from rtslab.metrics.metrics import compute
from rtslab.validation.idle_tc_obs import (
    aggregate, evaluate, parse_observations, render_aggregate_markdown, render_markdown, villager_orders,
)
from rtslab.validation.idle_tc_sessions import render_template
from rtslab.validation.manual import mmss

if __package__:
    from .spatial_report import output_path, write_new
else:
    from spatial_report import output_path, write_new


def analysis_from_recording(path):
    replay = parse_replay(path)
    if not replay["meta"]["usable"] or not replay["meta"]["end_confirmed"]:
        raise ValueError("Se requiere una grabación utilizable con final confirmado.")
    tables, _ = compute(replay)
    return dict(tables, players=replay["players"], meta=replay["meta"])


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        required = "the following arguments are required: "
        unknown = "unrecognized arguments: "
        if message.startswith(required):
            detail = "Faltan argumentos obligatorios " + message[len(required):] + "."
        elif message.startswith(unknown):
            detail = "Argumentos desconocidos " + message[len(unknown):] + "."
        else:
            detail = "Argumentos inválidos. Consulta --help."
        self.exit(2, f"Error. {detail}\n")


def _tc_map(raw):
    mapping = {}
    for pair in raw.split(","):
        label, separator, raw_id = pair.partition("=")
        label = label.strip()
        if not separator or not label or not re.fullmatch(r"[0-9]+", raw_id.strip()):
            raise ValueError("Usa --tc-map con el formato TC1=ID,TC2=ID.")
        tc_id = int(raw_id)
        if label in mapping or tc_id in mapping.values():
            raise ValueError("--tc-map requiere etiquetas e identificadores distintos.")
        mapping[label] = tc_id
    return mapping


def _outputs(*paths):
    resolved = [output_path(path) if path is not None else None for path in paths]
    targets = [path for path in resolved if path is not None]
    if len(set(targets)) != len(targets):
        raise ValueError("Usa rutas de salida distintas.")
    if any(path.exists() for path in targets):
        raise ValueError("La salida ya existe. Usa una ruta nueva.")
    return resolved


def _json_text(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"


def _read_reports(paths):
    try:
        return [json.loads(path.read_text(encoding="utf-8")) for path in paths]
    except (UnicodeError, json.JSONDecodeError):
        raise ValueError("Se requiere un informe JSON válido en UTF-8.") from None


def _read_observations(path):
    try:
        return parse_observations(path.read_text(encoding="utf-8"))
    except UnicodeError:
        raise ValueError("El CSV de observaciones debe estar en UTF-8.") from None


def main(argv=None):
    parser = _Parser(description=__doc__)
    commands = parser.add_subparsers(dest="comando", required=True)

    template = commands.add_parser("template", help="Genera una plantilla de observación.")
    template.add_argument("session", metavar="SESIÓN")
    template.add_argument("--civ", required=True)
    template.add_argument("--build", required=True)
    template.add_argument("--round", default="r1", help="Identifica la ronda: r1, r2…")
    template.add_argument("--out", type=Path)

    players = commands.add_parser("players", help="Identifica los jugadores de una grabación.")
    players.add_argument("recording", metavar="GRABACIÓN", type=Path)

    run = commands.add_parser("run", help="Compara una sesión con Idle TC.")
    run.add_argument("recording", metavar="GRABACIÓN", type=Path)
    run.add_argument("--obs", type=Path, required=True)
    run.add_argument("--player", type=int)
    run.add_argument("--tc-map")
    run.add_argument("--match-window", type=float, default=120)
    run.add_argument("--out", type=Path, required=True)
    run.add_argument("--md", type=Path)

    combine = commands.add_parser("aggregate", help="Resume varias sesiones.")
    combine.add_argument("reports", metavar="INFORME.json", nargs="+", type=Path)
    combine.add_argument("--out", type=Path, required=True)
    combine.add_argument("--json", type=Path)

    args = parser.parse_args(argv)
    try:
        if args.comando == "template":
            out, = _outputs(args.out)
            text = render_template(args.session, civ=args.civ, build=args.build, round_label=args.round)
            if out is None:
                print(text, end="")
            else:
                write_new(out, text)
        elif args.comando == "players":
            analysis = analysis_from_recording(args.recording)
            print("Jugador\tCivilización\tÓrdenes de aldeano\tPrimera orden")
            for player in analysis["players"]:
                orders = villager_orders(analysis["production_orders"], player["number"])
                first = min((o["t_ms"] for o in orders), default=None)
                print(f'{player["number"]}\t{player.get("civ") or "—"}\t{len(orders)}\t{mmss(first)}')
        elif args.comando == "run":
            out, md = _outputs(args.out, args.md)
            obs = _read_observations(args.obs)
            tc_map = _tc_map(args.tc_map) if args.tc_map is not None else None
            analysis = analysis_from_recording(args.recording)
            report = evaluate(obs, analysis, player=args.player, tc_map=tc_map, match_window_s=args.match_window)
            markdown = render_markdown(report) if md is not None else None
            write_new(out, _json_text(report))
            if markdown is not None:
                write_new(md, markdown)
        else:
            out, json_path = _outputs(args.out, args.json)
            report = aggregate(_read_reports(args.reports))
            json_report = _json_text(report) if json_path is not None else None
            write_new(out, render_aggregate_markdown(report))
            if json_report is not None:
                write_new(json_path, json_report)
    except FileExistsError:
        parser.exit(1, "Error. La salida ya existe. Usa una ruta nueva.\n")
    except (OSError, RuntimeError):
        parser.exit(1, "Error. No se pudo leer una entrada o crear la salida. Comprueba las rutas y permisos.\n")
    except (KeyError, TypeError, AttributeError):
        parser.exit(1, "Error. La entrada no tiene la estructura esperada.\n")
    except ValueError as error:
        parser.exit(1, f"Error. {error}\n")


if __name__ == "__main__":
    main()
