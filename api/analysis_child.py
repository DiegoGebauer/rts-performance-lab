"""Punto de entrada aislado de la grabación al JSON público."""
import errno
import os
import re
import runpy
import sys
from pathlib import Path
from typing import cast

MEMORY_EXIT = 86
START = b"\x01"
ROOT = Path(__file__).resolve().parents[1]


def restrict_child(memory: int, output_limit: int):
    if os.name != "nt":
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (memory, memory))
        resource.setrlimit(resource.RLIMIT_FSIZE, (output_limit, output_limit))

    def deny_network(event, _args):
        if event.startswith("socket."):
            raise PermissionError("El análisis local no usa la red.")

    sys.addaudithook(deny_network)


def analyse(path: Path):
    from api.adapter import AGES, adapt, unreadable
    from api.investment import order_rows
    from api.schemas import State
    from rtslab.events.parse import age_arrivals, parse_replay
    from rtslab.ingest.completeness import assess
    from rtslab.metrics.metrics import compute, orders

    replay = parse_replay(path)
    meta = replay["meta"]
    # El parser general captura algunas excepciones de asignación al leer el cuerpo.
    for error in meta.get("errors", []):
        if re.match(r"^(?:meta|postgame): MemoryError:|^body: str: MemoryError\(", error):
            raise MemoryError

    completeness = assess(meta)
    if completeness.state == "unreadable":
        return unreadable(meta)

    tables = {}
    investment_orders = []
    if completeness.state == "complete":
        if meta.get("header_validated") is True:
            tables, _ = compute(replay)
            investment_orders = order_rows(*orders(replay), {player["number"] for player in replay["players"]})
        else:
            tables = {"age_ups": [
                {"player": player, "age": age, "arrival_ms": arrival}
                for (player, age), arrival in age_arrivals(replay["chat"]).items() if age in AGES[1:]
            ]}
    return adapt(replay, cast(State, completeness.state), tables, investment_orders=investment_orders)


def main():
    # En Windows el padre asigna primero el Job Object. Hasta entonces no se abre la grabación.
    if sys.stdin.buffer.read(1) != START:
        return 1
    source, target, memory, output_limit, *stub = sys.argv[1:]
    restrict_child(int(memory), int(output_limit))
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    if stub:
        sys.argv = [stub[0], source, target]
        runpy.run_path(stub[0], run_name="__main__")
        return 0
    from api.transport import encode_result

    result = encode_result(analyse(Path(source)), int(output_limit))
    if len(result) > int(output_limit):
        return 1
    with Path(target).open("xb") as output:
        output.write(result)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except MemoryError:
        os._exit(MEMORY_EXIT)
    except OSError as exc:
        if exc.errno == errno.ENOMEM or getattr(exc, "winerror", None) in (8, 14, 1455):
            os._exit(MEMORY_EXIT)
        raise
