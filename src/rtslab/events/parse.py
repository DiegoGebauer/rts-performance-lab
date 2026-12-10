"""Replay -> eventos observados (mgz.fast) + metadatos de partida.

Cabecera: parser propio (ingest/header.py). Cuerpo: mgz.fast. Todo evento aquí es 'observed':
un comando emitido o un mensaje registrado, nunca una acción completada.
Estados: header_ok (cabecera interpretable y coherente con el cuerpo) · parse_complete (cuerpo leído
sin error antes del postgame) · end_confirmed (postgame presente y su world_time == duración del cuerpo).
`usable` = header_ok y parse_complete: solo esas partidas alimentan métricas.
"""
import json, os, re, time
from importlib import metadata
from mgz import fast
from mgz.fast.enums import Operation
from ..duel import NO_DUEL, is_confirmed_duel
from ..ingest import header as H
from ..knowledge import refdata as R

HEADER_PARSER = "rtslab-header 0.2"
POSTGAME_OPCODE = Operation.POSTGAME.value.to_bytes(4, "little")
AGE_MSG = re.compile(r"advanced to the (\w+) Age")
RATING_LEADERBOARDS = {"ranked_1v1": (1, 3, 13), "ranked_team": (2, 4, 14)}


def _json(b):
    try:
        return json.loads(b)
    except Exception:
        return {}


def _mgz_version():
    try:
        return "mgz==" + metadata.version("mgz")
    except Exception:
        return "mgz==?"


def parse_replay(path, my_profile_ids=()):
    t0 = time.time(); size = os.path.getsize(path)
    meta = dict(parser=_mgz_version(), header_parser=HEADER_PARSER, refdata=R.dataset_id(),
                errors=[], header_ok=False, parse_complete=False, end_confirmed=False, usable=False,
                n_players=0, n_actions=0, duration_ms=0, mode="desconocido", ranked_1v1=None, winner=None,
                me=None, my_result=None, resigned=[], result_source="no determinado", result_reliability="none",
                leaderboard_ids=[], mode_source="no determinado", map_id=None, map_name=None, map_status="no_parseado",
                game_build=None, rating_leaderboard_id=None, postgame_status="absent", postgame_error=None)
    out = dict(meta=meta, players=[], events=[], chat=[], postgame=None)

    def fail(stage, e):
        error = f"{type(e).__name__}: {e}"
        meta["errors"].append(f"{stage}: {error}")
        return error

    try:
        hl, raw, game, save = H.read_header(path)
        meta.update(game_version_header=game, save_version=save, header_len=hl,
                    header_validated=save in H.VALIDATED_SAVE, game_build=H.parse_build(raw, save))
        players = H.parse_players(raw, save); meta.update(H.parse_map(raw, save))
        meta["owner"] = H.parse_owner(raw, save, players)
    except H.HeaderError as e:
        fail("header", e); meta["parse_seconds"] = round(time.time() - t0, 2); return out
    events, chat, post = [], [], None
    t = 0; seq = 0; ids = set()
    with open(path, "rb") as f:
        try:
            f.seek(hl); fast.meta(f)
        except Exception as e:
            fail("meta", e)
        else:
            try:
                while (op_start := f.tell()) < size:
                    try:
                        op, d = fast.operation(f)
                    except Exception as e:
                        # mgz solo devuelve el tipo tras leer la operación. Recupera el id si falla.
                        failed_at = f.tell()
                        f.seek(op_start)
                        if f.read(4) != POSTGAME_OPCODE:
                            f.seek(failed_at)
                            raise
                        meta["postgame_status"] = "unreadable"
                        meta["postgame_error"] = fail("postgame", e)
                        post = None
                        break
                    if op is Operation.SYNC:
                        t += d[0]
                    elif op is Operation.ACTION:
                        a, p = d; seq += 1; ids.add(p.get("player_id"))
                        events.append(dict(seq=seq, t_ms=t, player=p.get("player_id"), action=a.name, p=p))
                    elif op is Operation.CHAT:
                        chat.append((t, _json(d)))
                    elif op is Operation.POSTGAME:
                        post = d
                        meta["postgame_status"] = "ok"
                meta["parse_complete"] = True
            except Exception as e:  # EOF a mitad de operación, formato desconocido...
                fail("body", f"{e!r} en byte {f.tell()}/{size}")
    ids.discard(None)
    nums = {p["number"] for p in players}
    meta["header_ok"] = bool(players) and bool(ids) and ids <= nums
    if players and ids and not ids <= nums:
        fail("header", f"player_id del cuerpo {sorted(ids)} no están en la cabecera {sorted(nums)}")
    meta["usable"] = meta["header_ok"] and meta["parse_complete"]
    lb = (post or {}).get("leaderboards") or []
    meta["end_confirmed"] = bool(post) and post.get("world_time") == t
    meta.update(duration_ms=t, n_actions=len(events), n_players=len(players), body_player_ids=sorted(ids),
                postgame_world_time=(post or {}).get("world_time"))
    # Modalidad inferida del postgame. Combinaciones no validadas -> desconocido (nunca False por defecto).
    lb_ids = [x["id"] for x in lb]; meta["leaderboard_ids"] = lb_ids
    meta["mode_source"] = "postgame.leaderboards (inferido)" if lb else "sin leaderboards en postgame"
    if lb and len(players) == 2 and lb_ids in ([1], [3], [13]):
        meta["mode"], meta["ranked_1v1"] = "ranked_1v1", True
    elif lb and len(players) > 2 and any(i in (2, 4, 14) for i in lb_ids):
        meta["mode"], meta["ranked_1v1"] = "ranked_team", False
    # Rating: solo si los 'number' del postgame son exactamente {player_id-1}; si no, desconocido.
    cands = [x for x in lb if x["id"] in RATING_LEADERBOARDS.get(str(meta["mode"]), ())]
    rows = cands[0]["players"] if len(cands) == 1 else []  # dos candidatos: ambiguo
    pg = {x["number"] + 1: (x["rating"], x["rank"]) for x in rows}
    pg_ok = bool(pg) and len(pg) == len(rows) and set(pg) == nums  # filas duplicadas o ausentes: desconocido
    meta["rating_leaderboard_id"] = cands[0]["id"] if pg_ok else None
    for p in players:
        p["rating_postgame"], p["rank_postgame"] = pg.get(p["number"], (None, None)) if pg_ok else (None, None)
        p["civ"] = R.civ(p["civ_id"])
    meta["rating_mapping_validated"] = False  # number = player_id-1 sigue sin contrastarse con el juego
    # Resultado: solo en duelo confirmado, con 2 ids distintos validados y UN RESIGN de uno de ellos.
    resigns = sorted({e["player"] for e in events if e["action"] == "RESIGN"}); meta["resigned"] = resigns
    mine = [p["number"] for p in players if p["profile_id"] in set(my_profile_ids)]
    meta["me"] = mine[0] if len(mine) == 1 else None
    meta["winner"], meta["result_source"] = (infer_winner(nums, resigns, meta["usable"], len(players))
                                             if is_confirmed_duel(meta["mode"], len(players)) else (None, NO_DUEL))
    if meta["winner"] is not None:
        meta["result_reliability"] = "medium"
    meta["my_result"] = (None if meta["me"] is None or meta["winner"] is None
                         else ("win" if meta["winner"] == meta["me"] else "loss"))
    meta["parse_seconds"] = round(time.time() - t0, 2)
    out.update(players=players, events=events, chat=chat, postgame=post)
    return out


def infer_winner(nums, resigns, usable, n_players):
    """1v1 con 2 ids distintos validados y UN RESIGN de uno de ellos -> el otro gana (inferencia, no medición).
    Cualquier otra combinación no infiere ganador (derrota sin rendición, desconexión, varios RESIGN, ids ajenos)."""
    if usable and n_players == 2 and len(nums) == 2 and len(resigns) == 1 and resigns[0] in nums:
        return next(iter(set(nums) - {resigns[0]})), "RESIGN (inferido)"
    if resigns:
        return None, f"RESIGN anómalo {list(resigns)} (no se infiere ganador)"
    return None, "sin RESIGN: desconocido"


def age_arrivals(chat):
    """Llegada a edad registrada por el juego (mensaje con messageAGP no vacío): {(player, edad): t_ms}."""
    out = {}
    for t, m in chat:
        r = AGE_MSG.search(m.get("message", ""))
        if r and m.get("messageAGP") and t > 1000:  # los de t~100 ms son artefactos de inicio
            out.setdefault((m["player"], r.group(1) + " Age"), t)
    return out
