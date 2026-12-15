import struct
import zlib
from collections import Counter

from api.views import Row

SEEDS = (
    "SYNTHETIC_PLAYER_PRIVATE", "739867560819", "SYNTHETIC_FILE_PRIVATE.aoe2record",
    "SYNTHETIC_PATH_PRIVATE", "SYNTHETIC_CHAT_PRIVATE", "SYNTHETIC_RESULT_PRIVATE",
)
DEMO_BLUE = "Demo Azul"


def recording(raw: bytes | None = None, body: bytes = b"record") -> bytes:
    raw = b"VER 9.4" + b"\x00" * 57 if raw is None else raw
    compressor = zlib.compressobj(wbits=-15)
    stream = compressor.compress(raw) + compressor.flush()
    return struct.pack("<II", len(stream) + 8, 0) + stream + body


def complete_recording(header_suffix: bytes = b"") -> bytes:
    from mgz import fast
    from mgz.fast.enums import Operation
    from rtslab.ingest.header import CIV_ANCHOR, DE_STR

    def text(value: str) -> bytes:
        raw = value.encode("utf8")
        return DE_STR + struct.pack("<H", len(raw)) + raw

    raw = b"VER 9.4\0" + struct.pack("<fII", -1.0, int(68.9 * 65536), 188329) + bytes(36)
    raw += struct.pack("<IIII", CIV_ANCHOR, 0, 24, 0)
    raw += text("") + b"\0" + text("") + text("") + text(DEMO_BLUE)
    raw += struct.pack("<IIII", 2, 1001, 0, 1) + bytes(64)
    duration = 60_000
    body = struct.pack("<I32xII", 500, Operation.SYNC.value, duration)
    body += struct.pack("<IIBbhBI", Operation.ACTION.value, 5, fast.Action.RESIGN.value, 1, 1, 0, 1)
    tail = bytes(8) + struct.pack(">IIII", 1, 1, fast.Postgame.WORLD_TIME.value, 4)
    tail += struct.pack("<I", duration)[::-1]
    body += struct.pack("<I", Operation.POSTGAME.value) + tail[::-1]
    return recording(raw + header_suffix, body)


def engine_replay(case: str, *, with_events: bool = False) -> dict:
    replay = {
        "meta": {
            "header_ok": case != "unreadable", "parse_complete": case != "unreadable",
            "end_confirmed": case in ("complete", "unvalidated"), "header_validated": case != "unvalidated",
            "duration_ms": 120_000, "mode": "ranked_1v1", "game_version_header": "VER 9.4",
            "save_version": 68.9, "game_build": 188329, "map_status": "ok", "map_name": "Arabia",
            "postgame_status": "absent" if case == "awaiting_end" else "unreadable",
            "postgame_error": SEEDS[3], "errors": ["body: " + SEEDS[3]] if case == "unreadable" else [],
            "file": SEEDS[2], "path": SEEDS[3], "me": 1, "my_result": SEEDS[5],
        },
        "players": [{"number": 1, "civ": "Franks", "name": DEMO_BLUE, "profile_id": int(SEEDS[1]),
                     "rating_postgame": None}],
        "chat": [(22_000, {"message": SEEDS[4]})],
        "other": SEEDS[3],
    }
    if with_events:
        replay["events"] = []
    return replay


def engine_tables() -> dict:
    return {
        "age_ups": [{"player": 1, "age": "Feudal Age", "arrival_ms": 30_000,
                     "order_ms": None, "effective_start_ms": 15_000, "name": SEEDS[0]}],
        "production_orders": [
            {"player": 1, "category": "villager", "t_ms": 1_000, "amount": 3},
            {"player": 1, "category": "villager", "t_ms": 30_000, "amount": 2},
        ],
        "build_order": [
            {"player": 1, "kind": "build", "what": "House", "t_ms": i, "evidence": "observed",
             "path": SEEDS[3]} for i in range(81)
        ],
        "idle_tc": [
            {"player": 1, "age": "Dark Age", "batch_exponent": .8, "idle_s": 99, "n_tcs": 1},
            *({"player": 1, "age": age, "batch_exponent": 1., "idle_s": value, "n_tcs": 1,
               "multi_target_orders": 0, "unknown_tc_orders": 0, "evidence": "estimated (FIFO)"}
              for age, value in (("Dark Age", 2.5), ("Feudal Age", 0), ("Castle Age", 0))),
        ],
    }


def synthetic_result() -> Row:
    """Las columnas públicas corresponden a las que guarda service.analyze."""
    players = [{"number": 1, "civ": "Franks"}, {"number": 2, "civ": "Britons"}]
    ages = [
        dict(player=1, age="Feudal Age", arrival_ms=510_000, queue_wait_s=2.5, implied_speed=.98),
        dict(player=2, age="Feudal Age", arrival_ms=523_000),
        dict(player=1, age="Castle Age", arrival_ms=850_000),
        dict(player=2, age="Castle Age", arrival_ms=850_000),
        dict(player=2, age="Imperial Age", arrival_ms=1_199_000),
    ]
    production = [
        dict(player=1, seq=1, t_ms=1_000, unit="Villager", category="villager", amount=2, building_ids=[1]),
        dict(player=2, seq=2, t_ms=600_000, unit="Villager", category="villager", amount=2, building_ids=[2, 3, 3]),
        dict(player=1, seq=3, t_ms=600_001, unit="Villager", category="villager", amount=1, building_ids=[1]),
        dict(player=1, seq=4, t_ms=30_000, unit="Militia", category="military_or_other", amount=2, building_ids=[4]),
        dict(player=2, seq=5, t_ms=42_000, unit="Archer", category="military_or_other", amount=3, building_ids=[5, 6]),
        dict(player=2, seq=6, t_ms=580_000, unit="Archer", category="military_or_other", amount=1, building_ids=[5]),
        dict(player=1, seq=7, t_ms=590_000, unit="Spearman", category="military_or_other", amount=1, building_ids=[]),
    ]
    research = [
        dict(player=1, seq=8, t_ms=380_000, tech="Feudal Age", is_age_up=True),
        dict(player=2, seq=9, t_ms=580_000, tech="Fletching", is_age_up=False),
        dict(player=1, seq=10, t_ms=600_000, tech="Loom", is_age_up=False),
    ]
    build = []
    villagers = Counter()
    for row in production:
        qty = row["amount"]
        label = f"{row['unit']} x{qty}"
        if row["category"] == "villager":
            villagers[row["player"]] += qty
            label += f" (acum. {villagers[row['player']]})"
        build.append(dict(player=row["player"], seq=row["seq"], t_ms=row["t_ms"], kind="train",
                          what=label, evidence="observed"))
    for row in research:
        build.append(dict(player=row["player"], seq=row["seq"], t_ms=row["t_ms"], kind="research",
                          what=row["tech"], evidence="observed"))
    build.extend([dict(player=n, seq=11 + n, t_ms=1500, kind="build", what="House", evidence="observed")
                  for n in (1, 2)])
    elapsed = 1_230_000
    extra = [dict(player=n, t_ms=t, action=a) for n, t, a in
             [(1, 10_000, "DELETE"), (2, 40_000, "TOWN_BELL"), (1, 650_000, "BUY"),
              (1, 700_000, "SELL"), (2, 850_001, "BUY"), (1, elapsed, "RESIGN")]]
    activity = [dict(player=n, minute=m, n=c) for n, m, c in [(1, 0, 5), (1, 20, 25), (2, 9, 3)]]
    actions = [dict(player=n, action=a, n=c) for n, a, c in
               [(1, "BUILD", 5), (1, "DE_QUEUE", 25), (2, "MOVE", 3)]]
    idle = [dict(player=n, age=age, batch_exponent=exponent, idle_s=idle_s, n_tcs=n, idle_inner_s=idle_s,
                 idle_tail_s=0., multi_target_orders=0, unknown_tc_orders=0, evidence="estimated")
            for n in (1, 2) for age, idle_s in (("Dark Age", 12.), ("Feudal Age", 50.))
            for exponent in (1., .8)]
    return dict(players=players, meta=dict(mode="ranked_1v1", duration_ms=elapsed, header_validated=True,
                                          winner=2, resigned=[1]),
                tables=dict(production_orders=production, research_orders=research, idle_tc=idle,
                            build_order=sorted(build, key=lambda r: (r["player"], r["t_ms"], r["seq"])), age_ups=ages),
                timeline_extra=extra, activity=activity, action_counts=actions)
