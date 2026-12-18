import hashlib
import logging
import re
import struct
import zlib
from datetime import datetime
from pathlib import Path
from typing import BinaryIO

from python_multipart import MultipartParser
from python_multipart.exceptions import MultipartParseError
from python_multipart.multipart import parse_options_header
from starlette.requests import ClientDisconnect, Request

from .errors import ApiError

# El parser registra bytes de entrada antes de lanzar MultipartParseError.
logging.getLogger("python_multipart.multipart").setLevel(logging.CRITICAL + 1)

BLOCK = 64 * 1024
MULTIPART_OVERHEAD = 16 * 1024
HEADER_BYTES = 8 * 1024
PLAYED_AT = re.compile(rb"@([0-9]{4}\.[0-9]{2}\.[0-9]{2} [0-9]{6})(?![0-9])")


def played_at_from_filename(filename: bytes) -> str | None:
    basename = re.split(rb"[/\\]", filename)[-1]
    dates = PLAYED_AT.findall(basename)
    if len(dates) == 1:
        try:
            return datetime.strptime(dates[0].decode("ascii"), "%Y.%m.%d %H%M%S").isoformat()
        except ValueError:
            pass
    return None


class Upload:
    def __init__(self, target: BinaryIO, limit: int, declared: int | None = None):
        self.target = target
        self.limit = limit
        self.declared = declared
        self.size = 0
        self.digest = hashlib.sha256()
        self.parts = 0
        self.finished = False
        self.headers: dict[bytes, bytes] = {}
        self.field = bytearray()
        self.value = bytearray()
        self.header_bytes = 0
        self.played_at: str | None = None

    def begin(self):
        self.parts += 1
        if self.parts != 1:
            raise ApiError("bad_request")

    def append_header(self, buffer: bytearray, data: bytes, start: int, end: int):
        self.header_bytes += end - start
        if self.header_bytes > HEADER_BYTES:
            raise ApiError("bad_request")
        buffer.extend(data[start:end])

    def header_field(self, data: bytes, start: int, end: int):
        self.append_header(self.field, data, start, end)

    def header_value(self, data: bytes, start: int, end: int):
        self.append_header(self.value, data, start, end)

    def header_end(self):
        field = bytes(self.field).lower()
        if field == b"content-disposition":
            if field in self.headers:
                raise ApiError("bad_request")
            self.headers[field] = bytes(self.value)
        self.field.clear()
        self.value.clear()

    def headers_finished(self):
        kind, options = parse_options_header(self.headers.get(b"content-disposition"))
        if kind != b"form-data" or options.get(b"name") != b"file" or b"filename" not in options:
            raise ApiError("bad_request")
        if not options[b"filename"].lower().endswith(b".aoe2record"):
            raise ApiError("bad_extension")
        self.played_at = played_at_from_filename(options[b"filename"])

    def data(self, data: bytes, start: int, end: int):
        self.size += end - start
        if self.size > self.limit:
            raise ApiError("too_large")
        # No escribir fuera de la reserva. Seguimos contando para conservar
        # el 413 si además se rebasa el límite, o el 400 final por longitud.
        if self.declared is not None and self.size > self.declared:
            return
        block = memoryview(data)[start:end]
        self.target.write(block)
        self.digest.update(block)

    def end(self):
        self.finished = True


def declared_length(request: Request, limit: int) -> int | None:
    max_body = limit + MULTIPART_OVERHEAD
    lengths = request.headers.getlist("content-length")
    declared = None
    if lengths:
        if len(lengths) != 1 or "transfer-encoding" in request.headers:
            raise ApiError("bad_request")
        length = lengths[0]
        if not re.fullmatch(r"[0-9]+", length):
            raise ApiError("bad_request")
        digits = length.lstrip("0") or "0"
        if len(digits) > len(str(max_body)) or int(digits) > max_body:
            raise ApiError("too_large")
        declared = int(digits)
    return declared


async def receive_upload(request: Request, path: Path, limit: int) -> tuple[str, int, str | None]:
    """Escribe el contenido del archivo mientras llega el multipart."""
    max_body = limit + MULTIPART_OVERHEAD
    declared = declared_length(request, limit)
    content_type, options = parse_options_header(request.headers.get("content-type"))
    boundary = options.get(b"boundary", b"")
    if content_type.lower() != b"multipart/form-data" or not re.fullmatch(rb"[ -~]{1,70}", boundary):
        raise ApiError("bad_request")

    with path.open("xb") as target:
        upload = Upload(target, limit, declared)
        parser = MultipartParser(boundary, {
            "on_part_begin": upload.begin,
            "on_header_field": upload.header_field,
            "on_header_value": upload.header_value,
            "on_header_end": upload.header_end,
            "on_headers_finished": upload.headers_finished,
            "on_part_data": upload.data,
            "on_end": upload.end,
        })
        received = 0
        try:
            async for chunk in request.stream():
                for offset in range(0, len(chunk), BLOCK):
                    block = chunk[offset:offset + BLOCK]
                    received += len(block)
                    if received > max_body:
                        raise ApiError("too_large")
                    parser.write(block)
                    # Incluye el delimitador que el parser puede tener pendiente.
                    if received - upload.size > MULTIPART_OVERHEAD:
                        raise ApiError("too_large")
            parser.finalize()
        except (ClientDisconnect, MultipartParseError, ValueError) as exc:
            raise ApiError("bad_request") from exc
        if declared is not None and declared != received:
            raise ApiError("bad_request")
        if not upload.finished or upload.parts != 1:
            raise ApiError("bad_request")
        if upload.size == 0:
            raise ApiError("empty_file")
        return upload.digest.hexdigest(), upload.size, upload.played_at


def validate_header(path: Path, size: int, limit: int):
    with path.open("rb") as source:
        prefix = source.read(8)
        if len(prefix) != 8:
            raise ApiError("invalid_header")
        header_len, _ = struct.unpack("<II", prefix)
        if not 8 < header_len <= size:
            raise ApiError("invalid_header")
        remaining = header_len - 8
        inflater = zlib.decompressobj(-15)
        inflated = 0
        marker = bytearray()
        try:
            while remaining:
                chunk = source.read(min(BLOCK, remaining))
                if not chunk:
                    raise ApiError("invalid_header")
                remaining -= len(chunk)
                # El byte extra distingue el tope exacto de una expansión mayor.
                output = inflater.decompress(chunk, min(BLOCK, limit - inflated + 1))
                while True:
                    inflated += len(output)
                    if inflated > limit:
                        raise ApiError("header_too_large")
                    if len(marker) < 4:
                        marker.extend(output[:4 - len(marker)])
                    if inflater.eof or not inflater.unconsumed_tail:
                        break
                    output = inflater.decompress(inflater.unconsumed_tail, min(BLOCK, limit - inflated + 1))
                if inflater.eof:
                    if remaining or inflater.unused_data:
                        raise ApiError("invalid_header")
                    break
        except zlib.error as exc:
            raise ApiError("invalid_header") from exc
        if not inflater.eof or inflated < 64 or marker != b"VER ":
            raise ApiError("invalid_header")
