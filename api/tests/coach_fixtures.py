"""Escenarios sintéticos compartidos con Playwright mediante capturas del contrato HTTP."""

import ast
import hashlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient
from rtslab.analysis import review, review_rules, strategy, strategy_rules
from rtslab.knowledge import aoe2techtree, catalog
from rtslab.metrics.metrics import compute, orders

from api.adapter import adapt
from api.investment import order_rows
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
         "noCatalog", "missingCounter", "limitedData", "realShape", "timedCounter")
INVESTMENT_CASES = ("investReady", "investTeam", "investPartial", "investNoCatalog", "investUnavailable")
STRATEGY_CASES = ("strategyComparable", "strategyFastCastle", "strategySignals")
PROGRESSION_CASE = "progression"
UPGRADED_COUNTER_ORDERS = {
    "militiaFeudal": ("Militia", "Spearman", 730),
    "militiaCastle": ("Militia", "Spearman", 1380),
    "lightCavalry": ("Scout Cavalry", "Monk", 1380),
}


def install_catalog(root: Path, *, missing_counter: bool = False, real_shape: bool = False,
                    fast_castle: bool = False, upgraded_counters: bool = False, timed_counter: bool = False):
    unit_ages = {4: 2, 7: 2, 280: 3, 448: 2, 38: 3, 93: 2, 358: 3, 125: 3,
                 329: 3, 546: 3, 74: 1, 75: 2, 77: 3, 2550: 1}
    tech_ages = {22: 1, 213: 2, 249: 3, 202: 2, 203: 3, 14: 2}
    upgrades = {75: (74, 222), 77: (75, 207), 358: (93, 197), 546: (448, 254)}
    prerequisites = {249: 213, 203: 202}
    trees = {}
    civs = {}
    for civ in ("Franks", "Britons", "Armenians"):
        allowed = {7, 280, 93, 358} if real_shape else {7}
        if fast_castle:
            allowed = {7, 38, 93, 125, 280, 358, 448}
        if upgraded_counters:
            allowed = {74, 75, 77, 448, 546}
        if timed_counter and civ == "Britons":
            allowed = {4}
        if missing_counter:
            allowed = set()
        if real_shape and civ == "Britons":
            allowed = {4}
        exception = civ == "Armenians"
        units = []
        for ident, age in unit_ages.items():
            prior = upgrades[ident][0] if ident in upgrades else 74 if ident == 2550 else None
            relation = "UnitUpgrade" if prior in upgrades else "Unit" if prior else "BuildingNonTech"
            status = "ResearchRequired" if ident in upgrades else "ResearchedCompleted"
            name = {4: "Archer", 7: "Skirmisher"}.get(ident, f"Unit {ident}") if timed_counter else f"Unit {ident}"
            units.append(dict(use_type="Unit", node_id=ident, name=name, building_id=12,
                              age_id={77: 2, 93: 1, 358: 2}.get(ident, age) if exception else age,
                              node_status=status if ident in allowed else "NotAvailable",
                              link_id=prior or 12, link_node_type=relation))
        techs = [dict(use_type="Tech", node_id=ident, name=f"Tech {ident}", building_id=12,
                      age_id=2 if exception and ident == 203 else age, node_status="ResearchedCompleted",
                      link_id=prerequisites.get(ident, 12),
                      link_node_type="Research" if ident in prerequisites else "BuildingTech")
                 for ident, age in tech_ages.items()]
        buildings = [dict(use_type="Building", node_id=12, name="Barracks", age_id=1,
                          node_status="ResearchedCompleted")] if timed_counter else []
        trees[civ] = dict(units_techs=units + techs, buildings=buildings)
        civs[civ] = dict(Unit=sorted(allowed), Tech=sorted(tech_ages), Building=[12] if timed_counter else [])
    entities = dict(Unit={str(n): {} for n in unit_ages}, Building={"12": {}} if timed_counter else {},
                    Tech={str(n): {} for n in tech_ages},
                    unit_upgrades={str(target): {"ID": tech} for target, (_, tech) in upgrades.items()})
    with TemporaryDirectory() as directory:
        source = Path(directory)
        tree_dir = source / "data" / "trees"
        tree_dir.mkdir(parents=True)
        for civ, tree in trees.items():
            (tree_dir / f"{civ}.json").write_text(json.dumps(tree), encoding="utf8")
        (tree_dir.parent / "data.json").write_text(json.dumps(dict(data=entities, civs=civs)), encoding="utf8")
        normalized, _ = aoe2techtree.build(source, BUILD)
    return catalog.write(root, normalized, catalog.registry()[str(BUILD)])[0]


def save_fixture(repo: SQLiteRepository, case: str) -> str:
    early_rules = case in ("earlyRules", "standardRules", "noPrerequisite")
    civ = "Armenians" if case in ("earlyRules", "noPrerequisite") else "Franks"
    duration = 1750 if early_rules else 2100
    players = [dict(number=1, name=DEMO_BLUE, civ=civ, profile_id=PROFILE),
               dict(number=2, name=DEMO_RED, civ="Britons", profile_id=1002)]
    validated = case != "unvalidated"
    resign = case != "noResign"
    real_shape = case == "realShape"
    meta = dict(header_validated=validated, mode="ranked_1v1", owner=2, winner=1 if resign else None,
                resigned=[2] if resign else [], map_status="ok", map_name="Arabia", save_version=68.9 if validated else 69.1,
                game_build=BUILD, duration_ms=duration * 1000)
    events: list[dict[str, object]] = [dict(player=2, action="RESIGN", t_ms=duration * 1000)] if resign else []
    events.append(dict(player=1, action="BUY", t_ms=1_599_000, p={"resource_id": 1, "amount": 2}))
    ages, rows = [], []

    def order(player, seconds, kind, name):
        rows.append(dict(player=player, t_ms=seconds * 1000, kind=kind, what=name))

    def train(player, seconds, ident, name, amount):
        order(player, seconds, "train", f"{name} x{amount}")
        events.append(dict(player=player, action="DE_QUEUE", t_ms=seconds * 1000,
                           p=dict(unit_id=ident, amount=amount, object_ids=[player])))

    rival_castle = 1000 if early_rules else 1310
    for player, f, c in [(1, 600, 905 if case == "fastCastle" else 1300), (2, 615 if real_shape else 655, rival_castle)]:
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
            if early_rules and player == 1 and (tech == "Bow Saw" or
                                                (case == "noPrerequisite" and tech == "Double-Bit Axe")):
                continue
            order(player, time, "research", tech)
        if (real_shape and player == 1) or (not real_shape and
                (player == 2 or case not in ("wheelbarrow", "noCatalog", "limitedData"))):
            order(player, f + 180, "research", "Wheelbarrow")
        order(player, c + 22, "build", "Town Center")
        if case == "timedCounter":
            if player == 1:
                train(1, 810, 83, "Villager", 4)
                train(1, 1010, 7, "Skirmisher", 1)
            else:
                train(2, 710, 4, "Archer", 3)
                train(2, 750, 4, "Archer", 3)
            continue
        if case in UPGRADED_COUNTER_ORDERS:
            own_unit, rival_unit, reply = UPGRADED_COUNTER_ORDERS[case]
            order(player, reply if player == 1 else reply - 30, "train",
                  f"{own_unit if player == 1 else rival_unit} x1")
            continue
        if early_rules:
            order(player, 1180 if player == 1 else 1140, "train", "Spearman x1" if player == 1 else "Knight x1")
            continue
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
    if case == "timedCounter":
        events.sort(key=lambda row: int(str(row["t_ms"])))
        for seq, row in enumerate(events, 1):
            row["seq"] = seq
            row.setdefault("p", {})
    replay = dict(meta=meta, players=players, events=events)
    adjusted_orders = order_rows(*orders(replay), {1, 2}) if case == "timedCounter" else []
    result = adapt(replay, "complete", dict(age_ups=ages, build_order=rows, idle_tc=idle),
                   investment_orders=adjusted_orders)
    sha = hashlib.sha256(case.encode("ascii")).hexdigest()
    return "/api/matches/" + repo.save_match(Work("fixture", sha, signature(), 1), result)


def fixture_profile(client: TestClient, case: str):
    if case not in ("recorder",):
        participant = PROFILE if case not in ("absent", "limitedData") else 1003
        client.put("/api/profile", json={"profile_id": str(participant)}).raise_for_status()


def install_investment_catalog(root: Path, *, progression: bool = False, age_window: bool = False):
    def item(name, food=0, wood=0, gold=0, stone=0):
        return dict(name=name, cost=dict(food=food, wood=wood, gold=gold, stone=stone))

    units = {
        "83": item("Villager", food=41),
        "38": item("Knight", food=57, gold=31),
        "125": item("Monk", gold=89),
        "4": item("Archer", wood=25, gold=45),
        "448": item("Scout Cavalry", food=80),
        "9004": dict(cost=dict(food=7, wood=13, gold=11, stone=19)),
        "9005": dict(name="Synthetic Unit Without Cost"),
    }
    buildings = {"70": item("House", wood=117, stone=53),
                 "87": item("Archery Range", wood=175), "101": item("Stable", wood=175)}
    techs = {
        "22": item("Loom", wood=71, gold=37),
        "101": item("Feudal Age", food=419),
        "102": item("Castle Age", food=713, gold=163),
        "103": item("Imperial Age", food=947, gold=761),
    }
    entities = dict(unit=units, building=buildings, tech=techs)
    civs = {"Demo Civ": {kind: list(map(int, rows)) for kind, rows in entities.items()}}
    civ_rules: dict[str, dict[str, object]] = {
        unit: dict(status="available", requires={}) for unit in ("4", "448")
    }
    rules = {"Demo Civ": {"unit": civ_rules}}
    if age_window:
        for ident in ("38", "125"):
            civ_rules[ident] = dict(status="available", age="Castle Age", requires=dict(kind="building", id=101))
    upgrades = {}
    if progression:
        for root_id, name in ((74, "Militia"), (448, "Scout Cavalry")):
            units[str(root_id)] = item(name, food=30)
            civ_rules[str(root_id)] = dict(status="available", requires={})
        for unit, name, prior, tech, age in (
            (75, "Man-at-Arms", 74, 222, "Feudal Age"),
            (77, "Long Swordsman", 75, 207, "Castle Age"),
            (473, "Two-Handed Swordsman", 77, 217, "Imperial Age"),
            (546, "Light Cavalry", 448, 254, "Castle Age"),
        ):
            units[str(unit)] = item(name, food=30)
            techs[str(tech)] = item(name, food=40)
            del techs[str(tech)]["name"]  # como el catálogo real: la tecnología de mejora no tiene nombre
            civ_rules[str(unit)] = dict(status="requires_research", age=age, upgrade_step=True,
                                       requires=dict(kind="unit", id=prior))
            upgrades[str(unit)] = dict(id=tech)
        civs = {"Demo Civ": {kind: list(map(int, rows)) for kind, rows in entities.items()}}
    body = dict(build=BUILD, entities=entities, civs=civs, rules=rules)
    if progression:
        body["upgrade_techs"] = upgrades
    catalog.write(root, body,
                  catalog.registry()[str(BUILD)])


def save_investment_fixture(repo: SQLiteRepository, case: str) -> str:
    team = case == "investTeam"
    count = 8 if team else 2
    players = [dict(number=n, name=f"Demo Inv {n}", civ="Demo Civ") for n in range(1, count + 1)]
    meta = dict(header_validated=True, mode="ranked_team" if team else "ranked_1v1",
                owner=None, winner=None, resigned=[], map_status="ok", map_name="Demo Map",
                save_version=68.9, game_build=BUILD, duration_ms=2_400_000)
    chat, events = [], []

    def event(player, seconds, action, **payload):
        events.append(dict(player=player, t_ms=seconds * 1000, action=action, p=payload))

    if case == PROGRESSION_CASE:
        event(1, 350, "DE_QUEUE", unit_id=74, amount=3, object_ids=[10, 11])
        event(1, 640, "RESEARCH", technology_id=222)
        event(1, 680, "RESEARCH", technology_id=222)
        event(1, 710, "DE_QUEUE", unit_id=75, amount=2, object_ids=[10])
        event(1, 730, "DE_QUEUE", unit_id=4, amount=4, object_ids=[20])
        event(1, 740, "RESEARCH", technology_id=199)
        event(1, 2400, "RESEARCH", technology_id=207)
        event(2, 810, "DE_QUEUE", unit_id=74, amount=2, object_ids=[30])
        event(2, 1290, "RESEARCH", technology_id=254)
    elif case in STRATEGY_CASES:
        meta["map_name"] = "Arabia"
        for player in (1, 2):
            feudal = 600 + 45 * (player - 1)
            castle = 900 if (case, player) in (("strategyFastCastle", 1), ("strategySignals", 2)) else 1400
            for tech, age, arrival, duration in ((101, "Feudal Age", feudal, 130),
                                                 (102, "Castle Age", castle, 160)):
                event(player, arrival - duration, "RESEARCH", technology_id=tech)
                if not (case == "strategySignals" and player == 2 and tech == 102):
                    chat.append((arrival * 1000, dict(player=player, message=f"advanced to the {age}",
                                                       messageAGP="demo")))
            if (case, player) != ("strategyFastCastle", 1):
                event(player, feudal + 20, "BUILD", building_id=101, x=1.0, y=2.0)
                event(player, feudal + 60, "DE_QUEUE", unit_id=448, amount=3, object_ids=[20])
            if case == "strategySignals" and player == 1:
                event(player, feudal + 30, "BUILD", building_id=87, x=2.0, y=3.0)
                event(player, feudal + 70, "DE_QUEUE", unit_id=4, amount=3, object_ids=[30])
    elif case != "investUnavailable":
        for player in range(1, count if team else count + 1):
            for i, age in enumerate(("Feudal Age", "Castle Age", "Imperial Age")):
                arrival = 580 + 600 * i + 10 * player
                click = arrival - (130, 160, 190)[i]
                chat.append((arrival * 1000, dict(player=player, message=f"advanced to the {age}", messageAGP="demo")))
                event(player, click, "RESEARCH", technology_id=101 + i)
            for seconds in range(30, 1700, 120):
                event(player, seconds, "DE_QUEUE", unit_id=83, amount=player + 1, object_ids=[10])
            for seconds in range(670, 2300, 200):
                event(player, seconds, "DE_QUEUE", unit_id=38, amount=player + seconds // 400, object_ids=[20, 21])
            event(player, 170, "BUILD", building_id=70, x=1.0, y=2.0)
            event(player, 178, "BUILD", building_id=70, x=1.0, y=2.0)
            event(player, 670, "RESEARCH", technology_id=22)
            event(player, 1250, "DE_QUEUE", unit_id=125, amount=2, object_ids=[30])
            event(player, 1930, "DE_QUEUE", unit_id=9004, amount=1, object_ids=[40])
        if case == "investPartial":
            event(2, 900, "DE_QUEUE", unit_id=9005, amount=10, object_ids=[20])

    events.sort(key=lambda row: row["t_ms"])
    for seq, row in enumerate(events, 1):
        row["seq"] = seq
    replay = dict(meta=meta, players=players, events=events, chat=chat)
    tables, _ = compute(replay)
    result = adapt(replay, "complete", tables,
                   investment_orders=order_rows(*orders(replay), set(range(1, count + 1))))
    sha = hashlib.sha256(case.encode("ascii")).hexdigest()
    return "/api/matches/" + repo.save_match(Work("fixture", sha, signature(), 1), result)


def message_ids():
    limits = set()
    # Los límites se emiten como literales y algunos no aparecen en los escenarios.
    for module in (review, strategy):
        path = module.__file__
        assert path is not None
        source = ast.parse(Path(path).read_text(encoding="utf8"))
        for node in ast.walk(source):
            if isinstance(node, ast.Assign) and any(
                isinstance(target, ast.Name) and target.id == "limits" for target in node.targets
            ) and isinstance(node.value, ast.Set):
                limits.update(ast.literal_eval(node.value))
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and isinstance(node.func.value, ast.Name) and node.func.value.id == "limits"
                    and node.func.attr == "add"):
                limits.add(ast.literal_eval(node.args[0]))
    return dict(
        findings=sorted(review_rules.RULES),
        types=sorted({rule.type for rule in review_rules.RULES.values()}),
        habits=sorted({rule.practice_habit for rule in review_rules.RULES.values() if rule.practice_habit}),
        labels=sorted(rule["label"] for rule in strategy_rules.RULES),
        limits=sorted(limits),
    )


def write_web_fixtures(target: Path):
    exported = {}
    for case in (*CASES, *INVESTMENT_CASES, *STRATEGY_CASES, PROGRESSION_CASE):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            catalog_dir = root / "catalog"
            if case in ("wheelbarrow", "missingCounter", "victory", "realShape", "fastCastle", "timedCounter"):
                install_catalog(catalog_dir, missing_counter=case == "missingCounter", real_shape=case == "realShape",
                                fast_castle=case == "fastCastle", timed_counter=case == "timedCounter")
            elif case in ("investReady", "investTeam", "investPartial", *STRATEGY_CASES):
                install_investment_catalog(catalog_dir)
            elif case == PROGRESSION_CASE:
                install_investment_catalog(catalog_dir, progression=True)
            app = create_app(Settings(data_dir=root / "web", catalog_dir=catalog_dir, start_worker=False))
            with TestClient(app) as client:
                if case in (*INVESTMENT_CASES, *STRATEGY_CASES, PROGRESSION_CASE):
                    path = save_investment_fixture(app.state.repo, case)
                    if case != "investTeam":
                        client.put(path + "/identity", json={"player": 2}, headers=ORIGIN).raise_for_status()
                    payload = client.get(path).raise_for_status().json()
                    build_order = client.get(path + "/build-order", params={"limit": 500}).raise_for_status().json()
                    exported[case] = dict(payload, build_order_rows=build_order["rows"])
                else:
                    path = save_fixture(app.state.repo, case)
                    fixture_profile(client, case)
                    payload = client.get(path).raise_for_status().json()
                    exported[case] = {key: payload[key] for key in
                                      ("contract_version", "identity", "result", "players", "header",
                                       "investment", "progression", "review", "strategy")}
    exported["messageIds"] = message_ids()
    target.write_text("{\n" + ",\n".join(f"  {json.dumps(case)}: {json.dumps(data, ensure_ascii=False)}"
                                       for case, data in exported.items()) + "\n}\n", encoding="utf8")


if __name__ == "__main__":
    write_web_fixtures(Path(sys.argv[1]))
