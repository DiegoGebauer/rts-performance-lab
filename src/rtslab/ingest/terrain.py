"""Lectura experimental de la cuadrícula inicial de una cabecera DE."""

from io import BytesIO
from struct import pack, unpack_from

from mgz.fast.header import parse_map
from mgz.util import Version

from .header import read_header
from .initial_objects import map_sizes


class _ExactReads(BytesIO):
    def read(self, size: int | None = -1):
        if size is not None and size >= 0 and self.tell() + size > self.getbuffer().nbytes:
            raise EOFError("Lectura fuera de la cabecera.")
        return super().read(size)


def read(path) -> dict:
    diagnostics: dict = dict(save_version=None, map_candidates=[], signatures=0, coherent=0)
    result: dict = dict(status="unavailable", reason="unreadable_header", dimension=None,
                        terrain=None, elevation=None, validation="unverified", diagnostics=diagnostics)
    try:
        _, raw, _, save = read_header(path)
        diagnostics["save_version"] = save
        sizes = diagnostics["map_candidates"] = map_sizes(raw)
        if len(sizes) != 1:
            result["reason"] = "ambiguous_dimension" if sizes else "missing_dimension"
            return result
        dimension = result["dimension"] = sizes[0]
        pattern = pack("<II", dimension, dimension)
        cursor = 8
        tiles = None
        result["reason"] = "missing_coherent_map"
        while (anchor := raw.find(pattern, cursor)) != -1:
            cursor = anchor + 1
            diagnostics["signatures"] += 1
            if anchor + 12 > len(raw):
                continue
            zones, = unpack_from("<I", raw, anchor + 8)
            # Cada zona ocupa al menos este espacio antes de los datos de casillas.
            if zones * (2048 + 2 * dimension**2 + 8) > len(raw) - anchor - 12:
                continue
            try:
                stream = _ExactReads(raw)
                stream.seek(anchor - 8)
                candidate = parse_map(stream, Version.DE, save)
                grid = candidate["tiles"]
                if (candidate["dimension"] != dimension or not isinstance(grid, list) or len(grid) != dimension**2
                        or not all(0 <= height <= 31 for _, height in grid)):
                    continue
            except Exception:
                # El parser instalado intenta leer estructuras variables a partir del anclaje.
                continue
            diagnostics["coherent"] += 1
            if tiles is not None:
                result["reason"] = "ambiguous_map"
                return result
            tiles = grid
        if tiles is not None:
            result.update(status="ok", reason=None, terrain=[kind & 255 for kind, _ in tiles],
                          elevation=[height for _, height in tiles], evidence="reconstructed",
                          validation="development_67_2" if save == 67.2 else "unverified")
    except Exception:
        # El contrato del lector admite cabeceras y rutas desconocidas.
        return result
    return result


def probable_water(terrain, objects):
    if terrain["status"] != "ok" or objects is None:
        return None
    size = terrain["dimension"]
    ids = {terrain["terrain"][int(obj["y"]) * size + int(obj["x"])]
           for obj in objects if obj["category"] == "fish"
           and 0 <= obj["x"] < size and 0 <= obj["y"] < size}
    return dict(terrain_ids=sorted(ids), source="initial_fish", evidence="estimated")
