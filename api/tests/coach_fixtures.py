"""Escenarios de C1 compartidos con Playwright mediante una captura del contrato HTTP."""

import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from rtslab.knowledge import catalog

from api.adapter import adapt
from api.main import create_app
from api.repo import SQLiteRepository, Work
from api.settings import Settings
from api.version import signature

from .fixtures import DEMO_BLUE

DEMO_RED = "Demo Rojo"
BUILD = 188329
PROFILE = 1001
ORIGIN = {"Origin": "http://localhost:3000"}
CASES = ("victory", "recorder", "absent", "noResign", "unvalidated", "fastCastle", "wheelbarrow",
         "noCatalog", "missingCounter", "limitedData", "realShape")


def install_catalog(root: Path, *, missing_counter: bool = False, real_shape: bool = False):
    units = (4, 7, 280, 448, 38, 358)
    allowed = [] if missing_counter else [7, 280, 358] if real_shape else [7]
    techs = [213, 203, 249, 197] if real_shape else [213]
    entities = {"unit": {str(n): {} for n in units}, "building": {}, "tech": {str(n): {} for n in techs}}
    tech_tree = {"unit": allowed, "building": [], "tech": techs}
    britons = {**tech_tree, "unit": [4]} if real_shape else tech_tree
    return catalog.write(root, {"build": BUILD, "entities": entities, "civs": {"Franks": tech_tree, "Britons": britons}},
                         catalog.registry()[str(BUILD)])[0]


def save_fixture(repo: SQLiteRepository, case: str) -> str:
    players = [dict(number=1, name=DEMO_BLUE, civ="Franks", profile_id=PROFILE),
               dict(number=2, name=DEMO_RED, civ="Britons", profile_id=1002)]
    validated = case != "unvalidated"
    resign = case != "noResign"
    real_shape = case == "realShape"
    meta = dict(header_validated=validated, mode="ranked_1v1", owner=2, winner=1 if resign else None,
                resigned=[2] if resign else [], map_status="ok", map_name="Arabia", save_version=68.9 if validated else 69.1,
                game_build=BUILD, duration_ms=2_100_000)
    events: list[dict[str, object]] = [dict(player=2, action="RESIGN", t_ms=2_100_000)] if resign else []
    events.append(dict(player=1, action="BUY", t_ms=1_599_000, p={"resource_id": 1, "amount": 2}))
    ages, rows = [], []

    def order(player, seconds, kind, name):
        rows.append(dict(player=player, t_ms=seconds * 1000, kind=kind, what=name))

    for player, f, c in [(1, 600, 905 if case == "fastCastle" else 1300), (2, 615 if real_shape else 655, 1310)]:
        if case == "limitedData" and player == 2:
            continue
        for age, arrival, offset in [("Feudal Age", f, 130), ("Castle Age", c, 160)]:
            click = arrival - offset
            ages.append(dict(player=player, age=age, arrival_ms=arrival * 1000, order_ms=click * 1000))
            order(player, click, "research", age)
        for tech, time in [("Loom", f - 25), ("Horse Collar", f + 37), ("Double-Bit Axe", f + 50),
                           ("Bow Saw", c + 35), ("Hand Cart", c + 120)]:
            if real_shape and ((player == 1 and tech == "Bow Saw") or (player == 2 and tech == "Hand Cart")):
                continue
            order(player, time, "research", tech)
        if (real_shape and player == 1) or (not real_shape and
                (player == 2 or case not in ("wheelbarrow", "noCatalog", "limitedData"))):
            order(player, f + 180, "research", "Wheelbarrow")
        order(player, c + 22, "build", "Town Center")
        if real_shape:
            for n in range(1, 36):
                order(player, (n - 1) * 45, "train", f"Villager x1 (acum. {n})")
            if player == 1:
                order(player, 730, "train", "Monk x1 (acum. 1)")
                order(player, 845, "train", "Skirmisher x1")
                order(player, 1380, "train", "Spearman x1")
                for t in (1340, 1370, 1400):
                    order(player, t, "train", "Throwing Axeman x1")
            else:
                order(player, 420, "train", "Militia x5")
                order(player, 680, "train", "Archer x1")
                order(player, 715, "train", "Archer x1")
                order(player, 1340, "train", "Knight x1")
            continue
        if player == 1:
            for t in (760, 790, 807, 830):
                order(player, t, "train", "Scout Cavalry x1")
            order(player, 845, "train", "Skirmisher x1")
        else:
            for t in (680, 715, 724, 813):
                order(player, t, "train", "Archer x1")
            order(player, 1340, "train", "Knight x1")
    idle = [dict(player=1, age=age, batch_exponent=1.0, idle_s=seconds, n_tcs=1)
            for age, seconds in [("Dark Age", 10), ("Feudal Age", 50)]] if case == "missingCounter" else []
    result = adapt(dict(meta=meta, players=players, events=events), "complete",
                   dict(age_ups=ages, build_order=rows, idle_tc=idle))
    sha = hashlib.sha256(case.encode("ascii")).hexdigest()
    return "/api/matches/" + repo.save_match(Work("fixture", sha, signature(), 1), result)


def fixture_profile(client: TestClient, case: str):
    if case not in ("recorder",):
        participant = PROFILE if case not in ("absent", "limitedData") else 1003
        client.put("/api/profile", json={"profile_id": str(participant)}).raise_for_status()


def write_web_fixtures(target: Path):
    exported = {}
    for case in CASES:
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog_dir = root / "catalog"
            if case in ("wheelbarrow", "missingCounter", "victory", "realShape"):
                install_catalog(catalog_dir, missing_counter=case == "missingCounter", real_shape=case == "realShape")
            app = create_app(Settings(data_dir=root / "web", catalog_dir=catalog_dir, start_worker=False))
            with TestClient(app) as client:
                path = save_fixture(app.state.repo, case)
                fixture_profile(client, case)
                payload = client.get(path).raise_for_status().json()
                exported[case] = {key: payload[key] for key in ("identity", "result", "players", "coach", "header")}
    target.write_text("{\n" + ",\n".join(f"  {json.dumps(case)}: {json.dumps(data, ensure_ascii=False)}"
                                       for case, data in exported.items()) + "\n}\n", encoding="utf8")


if __name__ == "__main__":
    write_web_fixtures(Path(sys.argv[1]))
