"""Cronología local para anotar las partidas de control P1."""

import argparse
from collections import Counter
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
sys.path.insert(1, str(Path(__file__).resolve().parent))

from rtslab.analysis import game_state_v2
from rtslab.events.parse import parse_replay
from rtslab.ingest import queue_commands, unit_commands
from rtslab.knowledge import refdata
from rtslab.knowledge.catalog import Fact

if __package__:
    from .spatial_report import output_path, write_new
else:
    from spatial_report import output_path, write_new


class _ControlTimes:
    """Duraciones nominales del TC disponibles sin abrir un catálogo."""

    id = "refdata.TC_SECONDS"
    data: dict = {}

    def fact(self, kind, ident, field):
        name = refdata.tech(ident) if kind == "tech" else refdata.obj(ident) if kind == "unit" else None
        time = refdata.TC_SECONDS.get(name) if name is not None and field == "time_s" else None
        return Fact(time, "source" if time is not None else "unknown_field")


def _clock(ms):
    minute, second = divmod(ms // 1000, 60)
    return f"{minute}:{second:02d}.{ms // 100 % 10}"


def _named(kind, ident):
    if type(ident) is not int:
        return "—"
    name = refdata.tech(ident) if kind == "tech" else refdata.obj(ident)
    return f"{ident} {name}"


def _selection(ids):
    return f'{len(ids)} ({", ".join(str(i) for i in ids)})' if ids else "—"


def diagnose(replay, commands, unit_rows=None):
    catalog = _ControlTimes()
    state = game_state_v2.build(replay, catalog, None, commands=commands)
    unit_state = game_state_v2._build(replay, catalog, None, commands=commands, cancel_slots="unit")
    events, _, _ = game_state_v2._event_rows(replay, commands)
    unit_cancellations = {(row["seq"], row["building_instance_id"]): row for row in unit_state["cancellations"]}
    extended_count = sum(bool(event.get("cancel", {}).get("extend")) for event in events)
    cancellations = {}
    for cancel in state["cancellations"]:
        cancellations.setdefault(cancel["seq"], []).append(cancel)
    orders = {o["seq"]: o for o in state["orders"]}
    buildings = {q["instance_id"]: q["building_type"] for q in state["queues"]}
    coverage = state["command_coverage"]
    read_count = commands["actions"] if commands.get("status") == "ok" else "—"
    mismatches = ", ".join(f"{action} {n}" for action, n in coverage["layout_mismatch"].items()) or "ninguno detectado"
    decoded = commands["by_seq"] if coverage["status"] == "ok" else {}
    undecoded = Counter(
        decoded.get(e["seq"], {}).get("action", e["action"])
        for e in replay["events"] if
        (decoded.get(e["seq"], {}).get("layout_mismatch")
         or e["action"] == "ERROR" and e["seq"] not in decoded
         or e["action"] in queue_commands.LAYOUTS and e["seq"] not in decoded))
    lines = [
        "# Partida de control P1", "",
        f"- Acciones del parser {len(events)}. Acciones del lector crudo {read_count}.",
        f'- Alineación del lector crudo {coverage["status"]}.',
        f"- Formatos no reconocidos ({mismatches}).",
        f"- Acciones sin decodificar {sum(undecoded.values())}" +
        (" (" + ", ".join(f"{key} {n}" for key, n in sorted(undecoded.items())) + ")." if undecoded else "."),
        f"- Cancelaciones con extend=1: {extended_count}.",
        "", "«Ítem» usa huecos por grupo. Ambas lecturas usan tiempos nominales de TC de refdata.",
        "", "| Reloj | Jugador | Acción | Productor o edificio | Ítem | Cantidad | Selección | Hueco | Hueco individual | Recursos | Cola en pantalla | Notas |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]

    def cancellation_item(row):
        value = row["item"]["value"]
        return _named(value["kind"], value["id"]) if value is not None else "—"

    def append(event, action, building="—", item="—", amount="—", ids=None, slot="—", unit_slot="—", notes=""):
        player = event["player"] if type(event["player"]) is int else "—"
        fields = (_clock(event["t_ms"]), player, action, building, item, amount,
                  _selection(event["ids"] if ids is None else ids), slot, unit_slot, "", "", notes)
        lines.append("| " + " | ".join(str(v).replace("|", r"\|").replace("\n", " ") for v in fields) + " |")

    for event in events:
        seq, action = event["seq"], event["action"]
        if action == "DE_QUEUE":
            order = orders[seq]
            amount = order["amount"] if type(order["amount"]) is int else "—"
            append(event, action, _named("building", order["building_type"]), _named("unit", order["ordered_id"]), amount)
        elif seq in cancellations:
            for row in cancellations[seq]:
                ident = row["building_instance_id"]
                unit_row = unit_cancellations[seq, ident]
                append(event, f'SPECIAL / {row["status"]}', _named("building", buildings.get(ident)),
                       item=cancellation_item(row), ids=[ident] if ident is not None else [], slot=row["slot"],
                       unit_slot=f'{cancellation_item(unit_row)} / {unit_row["status"]}',
                       notes="extend=1" if event["cancel"].get("extend") else "")
        elif action == "RESEARCH":
            append(event, action, item=_named("tech", orders[seq]["id"]))
        elif action == "BUILD":
            append(event, action, _named("building", event["p"].get("building_id")))
        elif action == "DELETE":
            append(event, action)
    if unit_rows is not None:
        lines.extend(["", "## Comandos de juego con formato no reconocido", ""])
        aligned = unit_rows["status"] == "ok" and unit_rows["actions"] == len(events)
        if not aligned:
            lines.append("No se pudo alinear el lector de comandos.")
        elif not unit_rows["unrecognized"]:
            lines.append("Ninguno detectado.")
        else:
            by_seq = {event["seq"]: event for event in events}
            lines.extend(["| Reloj | Jugador | Acción | Longitud del cuerpo | Bytes del comando (hexadecimal) |",
                          "| --- | --- | --- | --- | --- |"])
            for row in unit_rows["unrecognized"]:
                event = by_seq[row["seq"]]
                player = row["player"] if type(row["player"]) is int else event["player"]
                lines.append(f'| {_clock(event["t_ms"])} | {player if player is not None else "—"} | '
                             f'{row["action"]} | {row["length"]} | `{row["raw_hex"]}` |')
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("recording", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    try:
        output = output_path(args.out) if args.out else None
        replay = parse_replay(args.recording)
        if not replay["meta"]["usable"] or not replay["meta"]["end_confirmed"]:
            parser.exit(1, "Se requiere una grabación utilizable con final confirmado.\n")
        markdown = diagnose(replay, queue_commands.read(args.recording), unit_commands.read(args.recording))
        if output is not None:
            write_new(output, markdown)
        else:
            print(markdown, end="")
    except OSError:
        parser.exit(1, "No se pudo leer la grabación o crear la salida.\n")
    except ValueError:
        parser.exit(1, "Escribe la salida fuera del repositorio o dentro de data/.\n")


if __name__ == "__main__":
    main()
