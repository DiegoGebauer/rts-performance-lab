"""JSON acotado entre el subproceso y el padre."""

import base64
import zlib

from pydantic import TypeAdapter

from .schemas import ChildAnalysis, PackedAnalysis, Unreadable

MAX_UNPACKED = 32 * 1024 * 1024
WIRE = TypeAdapter(ChildAnalysis | Unreadable | PackedAnalysis)
RESULT = TypeAdapter(ChildAnalysis | Unreadable)


def encode_result(result: ChildAnalysis | Unreadable, limit: int) -> bytes:
    data = result.model_dump_json().encode("utf8")
    if len(data) <= limit:
        return data
    if len(data) > MAX_UNPACKED:
        raise ValueError("El análisis supera el límite de expansión.")
    compressed = base64.b64encode(zlib.compress(data)).decode("ascii")
    return PackedAnalysis(compressed=compressed).model_dump_json().encode("ascii")


def decode_result(data: bytes) -> ChildAnalysis | Unreadable:
    wire = WIRE.validate_json(data)
    if not isinstance(wire, PackedAnalysis):
        return wire
    stream = zlib.decompressobj()
    unpacked = stream.decompress(base64.b64decode(wire.compressed, validate=True), MAX_UNPACKED + 1)
    if len(unpacked) > MAX_UNPACKED or not stream.eof or stream.unused_data:
        raise ValueError("La salida comprimida no es válida.")
    return RESULT.validate_json(unpacked)

