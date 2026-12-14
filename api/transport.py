"""JSON acotado entre el subproceso y el padre."""

import base64
import zlib

from pydantic import TypeAdapter

from .engine_schemas import ENGINE_OUTPUTS, Engine, EngineOutput
from .schemas import ChildAnalysis, PackedAnalysis, Unreadable

MAX_UNPACKED = 32 * 1024 * 1024
MAX_ENGINE_PAYLOAD = 8 * 1024 * 1024
WIRE = TypeAdapter(ChildAnalysis | Unreadable | PackedAnalysis)
RESULT = TypeAdapter(ChildAnalysis | Unreadable)


class OutputError(ValueError):
    pass


def encode_result(result: ChildAnalysis | Unreadable, limit: int) -> bytes:
    return pack(result.model_dump_json().encode("utf8"), limit, MAX_UNPACKED)


def decode_result(data: bytes) -> ChildAnalysis | Unreadable:
    wire = WIRE.validate_json(data)
    if not isinstance(wire, PackedAnalysis):
        return wire
    return RESULT.validate_json(_unpack_wire(wire, MAX_UNPACKED))


def pack(data: bytes, limit: int, max_unpacked: int) -> bytes:
    if len(data) > max_unpacked:
        raise OutputError("El resultado supera el límite de expansión.")
    if len(data) <= limit:
        return data
    compressed = base64.b64encode(zlib.compress(data)).decode("ascii")
    result = PackedAnalysis(compressed=compressed).model_dump_json().encode("ascii")
    if len(result) > limit:
        raise OutputError("El resultado supera el límite de transporte.")
    return result


def unpack_zlib(data: bytes, max_unpacked: int) -> bytes:
    stream = zlib.decompressobj()
    unpacked = stream.decompress(data, max_unpacked + 1)
    if len(unpacked) > max_unpacked or not stream.eof or stream.unused_data:
        raise OutputError("La salida comprimida no es válida.")
    return unpacked


def _unpack_wire(wire: PackedAnalysis, max_unpacked: int) -> bytes:
    return unpack_zlib(base64.b64decode(wire.compressed, validate=True), max_unpacked)


def decode_engine(data: bytes, engine: Engine) -> EngineOutput:
    try:
        packed = PackedAnalysis.model_validate_json(data)
    except ValueError:
        unpacked = data
    else:
        unpacked = _unpack_wire(packed, MAX_ENGINE_PAYLOAD)
    if len(unpacked) > MAX_ENGINE_PAYLOAD:
        raise OutputError("El resultado supera el límite de expansión.")
    return ENGINE_OUTPUTS[engine].model_validate_json(unpacked)

