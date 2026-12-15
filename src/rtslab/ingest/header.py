"""Parser mínimo de cabecera DE para save_version 68.9 (mgz 1.8.51 solo llega a 66.6).

Ingeniería inversa por patrón, validada solo en save_version 68.9 (VALIDATED_SAVE). Principios:
- Cualquier incoherencia -> HeaderError o valor None; nunca se elige "el primer candidato".
- Civilización: campo situado tras una constante fija (CIV_ANCHOR) y delante de la lista de civs
  personalizadas; la lista NO tiene por qué contener la civilización elegida.
- Mapa: dos campos iguales tras la lista de DLC (mgz: rms_map_id); si difieren -> ambiguo.
"""
import os, re, struct, zlib
from ..knowledge import refdata as R

DE_STR = b"\x60\x0a"
BLOCK = re.compile(rb"\x60\x0a\x00\x00\x00\x60\x0a\x00\x00\x60\x0a")
CIV_ANCHOR = 1249084052        # u32 constante observada antes de [flag][civ][nº custom][custom...]
VALIDATED_SAVE = {68.9}        # versiones donde civ/mapa se han contrastado con el juego
# Vacío hasta contrastar el extractor con una grabación real. Al activar una versión,
# subir IDENTITY_VERSION en api/repo.py para que se reevalúe lo ya guardado.
VALIDATED_IDENTIFIER_SAVE: set[float] = set()
SCAN_LIMIT = 4000              # los bloques de jugador están en los primeros bytes
IDENTIFIER_SCAN_LIMIT = 40_000


class HeaderError(ValueError):
    """Cabecera inválida o no interpretable (el motivo va en el mensaje)."""


def read_header(path):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        head = f.read(8)
        if len(head) < 8:
            raise HeaderError("archivo < 8 bytes")
        hl, _ = struct.unpack("<II", head)
        if not 8 < hl <= size:
            raise HeaderError(f"header_len {hl} fuera de rango (archivo {size} B)")
        try:
            raw = zlib.decompress(f.read(hl - 8), wbits=-15)
        except zlib.error as e:
            raise HeaderError(f"deflate inválido: {e}")
    if len(raw) < 64 or not raw.startswith(b"VER "):
        raise HeaderError("cabecera descomprimida sin marca 'VER '")
    save_raw, = struct.unpack("<I", raw[12:16])
    return hl, raw, raw[:7].decode("ascii", "replace"), round(save_raw / 65536, 2)


def _string_end(raw: bytes, i: int) -> int:
    if raw[i:i + 2] != DE_STR or i + 4 > len(raw):
        raise HeaderError(f"de_string inválido en {i}")
    n, = struct.unpack("<H", raw[i + 2:i + 4])
    if i + 4 + n > len(raw):
        raise HeaderError(f"de_string excede la cabecera en {i}")
    return i + 4 + n


def _str(raw: bytes, i: int) -> tuple[str, int]:
    end = _string_end(raw, i)
    return raw[i + 4:end].decode("utf8", "replace"), end


def _u32(raw, p):
    return struct.unpack("<I", raw[p:p + 4])[0] if 0 <= p <= len(raw) - 4 else None


def parse_build(raw, save=None):
    """Número de update del juego (u32 en el byte 16); None en versiones de guardado no validadas."""
    return _u32(raw, 16) if save in VALIDATED_SAVE else None


def parse_owner(raw, save, players):
    """Perspectiva observada, únicamente con un patrón inequívoco en una versión validada."""
    if save not in VALIDATED_SAVE:
        return None
    hit = None
    for k in range(21, min(20_000, len(raw) - 4)):
        if (1 <= raw[k] <= 8 and raw[k + 1] == 0 and 2 <= raw[k + 2] <= 9
                and raw[k + 4] in (0, 1) and 0.3 < struct.unpack_from('<f', raw, k - 21)[0] < 4):
            if hit is not None:
                return None
            hit = k
    if (hit is not None and raw[hit + 2] == len(players) + 1
            and any(p['number'] == raw[hit] for p in players)):
        return raw[hit]
    return None


def civ_field(raw, s):
    """-> (civ_id|None, status). status: ok | not_found | ambiguous."""
    hits = []
    for k in range(0, 64):
        p = s - 16 - 4 * k
        if p >= 0 and _u32(raw, p) == CIV_ANCHOR and _u32(raw, p + 12) == k:
            hits.append(_u32(raw, p + 8))
    if len(hits) == 1:
        return hits[0], "ok"
    return None, ("not_found" if not hits else "ambiguous")


def _player_blocks(raw: bytes, limit: int = SCAN_LIMIT):
    for m in BLOCK.finditer(raw, 0, limit):
        i = m.start()
        try:
            i = _string_end(raw, i) + 1  # bandera tras el primer string
            i = _string_end(raw, _string_end(raw, i))
            name_start = i
            i = _string_end(raw, i)
        except HeaderError:
            continue
        if i + 16 <= len(raw):
            yield m.start(), name_start, i


def parse_players(raw, save=None):
    """Jugadores humanos. civ solo si la versión está validada; números de jugador únicos."""
    out = []
    for s, name_start, i in _player_blocks(raw):
        typ, prof = struct.unpack("<II", raw[i:i + 8]); number, = struct.unpack("<i", raw[i + 12:i + 16])
        if typ != 2:  # 2 = humano; huecos vacíos = tipo 1
            continue
        civ, st = civ_field(raw, s) if save in VALIDATED_SAVE else (None, "version_no_validada")
        name, _ = _str(raw, name_start)
        out.append(dict(number=number, name=name,
                        profile_id=prof, civ_id=civ, civ_status=st, type=typ))
    nums = [p["number"] for p in out]
    if len(set(nums)) != len(nums):
        raise HeaderError(f"números de jugador duplicados: {sorted(nums)}")
    return out


def locate_game_identifier(raw: bytes) -> int | None:
    """Devuelve el desplazamiento de los 16 bytes si la estructura es inequívoca."""
    end_players = max((end + 16 for _, _, end in _player_blocks(raw, IDENTIFIER_SCAN_LIMIT)), default=0)
    if not end_players:
        return None
    hit = None
    # La primera cadena empieza 36 bytes después del inicio de la secuencia.
    for match in re.finditer(DE_STR, raw[end_players + 36:IDENTIFIER_SCAN_LIMIT]):
        start = end_players + match.start()
        if raw[start:start + 12] != bytes(12):
            continue
        try:
            _string_end(raw, _string_end(raw, start + 36) + 8)
        except HeaderError:
            continue
        if hit is not None:
            return None
        hit = start + 20
    return hit


def parse_game_identifier(raw: bytes, save: float) -> str | None:
    if not isinstance(raw, bytes) or not isinstance(save, (int, float)) or save not in VALIDATED_IDENTIFIER_SAVE:
        return None
    offset = locate_game_identifier(raw)
    if offset is None:
        return None
    identifier = raw[offset:offset + 16]
    return identifier.hex() if len(set(identifier)) > 1 else None


def parse_map(raw, save=None):
    """-> dict(map_id, map_name, map_status). Anclado a la lista de DLC: [n][n ids ascendentes][skip][dim][a][b]."""
    if save not in VALIDATED_SAVE:
        return dict(map_id=None, map_name=None, map_status="version_no_validada")
    w = [struct.unpack("<I", raw[i:i + 4])[0] for i in range(0, min(400, len(raw) - 3), 4)]
    maps = R.map_names(); cands = []
    for j in range(len(w) - 8):
        n = w[j]
        if not 1 <= n <= 40 or j + n + 5 >= len(w):
            continue
        run = w[j + 1:j + 1 + n]
        if all(x < 1000 for x in run) and all(a < b for a, b in zip(run, run[1:])):
            dim, a, b = w[j + n + 2], w[j + n + 3], w[j + n + 4]
            if 60 <= dim <= 1000 and str(a) in maps:
                cands.append((a, b))
    if len(set(cands)) != 1:
        return dict(map_id=None, map_name=None, map_status="not_found" if not cands else "ambiguous")
    a, b = cands[0]
    if a != b:
        return dict(map_id=None, map_name=None, map_status=f"campos_distintos({a},{b})")
    return dict(map_id=a, map_name=maps[str(a)], map_status="ok")
