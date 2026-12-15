"""Punto de entrada aislado de la grabación al JSON público."""
import errno
import os
import re
import runpy
import sys
from pathlib import Path
from typing import cast

MEMORY_EXIT = 86
OUTPUT_EXIT = 87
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


def parse(path: Path):
    from rtslab.events.parse import parse_replay

    replay = parse_replay(path)
    # El parser general captura algunas excepciones de asignación al leer el cuerpo.
    for error in replay["meta"].get("errors", []):
        if re.match(r"^(?:meta|postgame): MemoryError:|^body: str: MemoryError\(", error):
            raise MemoryError
    return replay


def analyse(path: Path):
    from api.adapter import AGES, adapt, unreadable
    from api.investment import order_rows
    from api.schemas import State
    from rtslab.events.parse import age_arrivals
    from rtslab.ingest.completeness import assess
    from rtslab.ingest.header import HeaderError, parse_game_identifier, read_header
    from rtslab.metrics.metrics import compute, orders

    replay = parse(path)
    meta = replay["meta"]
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
    result = adapt(replay, cast(State, completeness.state), tables, investment_orders=investment_orders)
    if meta.get("header_validated") is True:
        try:
            _, raw, _, save = read_header(path)
        except (HeaderError, OSError):
            pass
        else:
            result.game_identifier = parse_game_identifier(raw, save)
    return result


def main():
    # En Windows el padre asigna primero el Job Object. Hasta entonces no se abre la grabación.
    if sys.stdin.buffer.read(1) != START:
        return 1
    source, target, memory, output_limit, *options = sys.argv[1:]
    limit = int(output_limit)
    restrict_child(int(memory), limit)
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]
    engine = None
    catalog_dir = ""
    if options[:1] == ["--engine"]:
        engine, catalog_dir, *stub = options[1:]
    else:
        stub = options
    if stub:
        sys.argv = [stub[0], source, target]
        runpy.run_path(stub[0], run_name="__main__")
        return 0

    from api.transport import MAX_ENGINE_PAYLOAD, OutputError, encode_result, pack

    try:
        if engine is None:
            result = encode_result(analyse(Path(source)), limit)
        else:
            from api.engine_child import compute_engine
            from api.engine_schemas import Engine

            output = compute_engine(cast(Engine, engine), parse(Path(source)), Path(source), Path(catalog_dir))
            result = pack(output.model_dump_json().encode("utf8"), limit, MAX_ENGINE_PAYLOAD)
    except OutputError:
        return OUTPUT_EXIT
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
        if exc.errno == errno.EFBIG:
            os._exit(OUTPUT_EXIT)
        raise
