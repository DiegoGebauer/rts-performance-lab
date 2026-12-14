import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from rtslab.knowledge import aoe2techtree, catalog

BUILD = 7
ENTRY = {"source": "aoe2techtree", "commit": "abc123abc123ffff"}
STANDARD_UNITS = {4: 2, 7: 2, 38: 3, 74: 1, 75: 2, 77: 3, 93: 2, 125: 3, 280: 3, 329: 3,
                  358: 3, 448: 2, 546: 3, 2550: 1}
STANDARD_TECHS = {14: 2, 22: 1, 202: 2, 203: 3, 213: 2, 249: 3, 900: 2, 901: 3, 902: 3}
LINES = {75: (74, 222), 77: (75, 207), 358: (93, 197), 546: (448, 254)}


def node(kind, ident, age, status="ResearchedCompleted", *, building=None, link=None, relation=None):
    return dict(use_type=kind, node_id=ident, name=f"{kind} {ident}", age_id=age, node_status=status,
                building_id=building, link_id=link, link_node_type=relation)


def standard_tree(exception=False):
    replacements = {562: 1808, 584: 1808, 104: 1806}
    status = lambda unavailable: "NotAvailable" if unavailable else "ResearchedCompleted"
    buildings = [node("Building", ident, 1, status(exception)) for ident in replacements]
    buildings += [node("Building", ident, 1, status(not exception)) for ident in set(replacements.values())]
    buildings += [node("Building", 79, 2), node("Building", 234, 3, "ResearchRequired",
                                               building=79, link=140, relation="Research"),
                  node("Building", 999, 2, "NotAvailable")]
    early = {77: 2, 93: 1, 358: 2}
    units = []
    for unit, age in STANDARD_UNITS.items():
        prior = LINES[unit][0] if unit in LINES else 74 if unit == 2550 else None
        relation = "UnitUpgrade" if prior in LINES else "Unit" if prior else "BuildingNonTech"
        status = "ResearchRequired" if unit in LINES else "ResearchedCompleted"
        units.append(node("Unit", unit, early.get(unit, age) if exception else age, status,
                          building=12, link=prior or 12, relation=relation))
    units.append(node("Unit", 999, 1))  # Edad conocida y tipo de enlace desconocido.
    for tech, age in STANDARD_TECHS.items():
        building = {202: 562, 203: 562, 900: 584, 901: 104, 902: 104}.get(tech, 109)
        production = replacements.get(building, building) if exception else building
        prior = {249: 213, 203: 202}.get(tech)
        units.append(node("Tech", tech, age, building=production, link=prior or production,
                          relation="Research" if prior else "BuildingTech"))
    return dict(buildings=buildings, units_techs=units)


def make_source(root):
    trees = root / "data" / "trees"
    trees.mkdir(parents=True)
    civs = {}
    entities = {kind: {} for kind in ("Unit", "Building", "Tech")}
    for civ in ("Franks", "Armenians"):
        tree = standard_tree(exception=civ == "Armenians")
        listed = civs[civ] = {kind: [] for kind in entities}
        for row in tree["buildings"] + tree["units_techs"]:
            kind, ident = row["use_type"], row["node_id"]
            time_key = "ResearchTime" if kind == "Tech" else "TrainTime"
            entities[kind][str(ident)] = {"Cost": {"Food": 11}, time_key: 7}
            if row["node_status"] != "NotAvailable":
                listed[kind].append(ident)
        (trees / f"{civ.upper()}.json").write_text(json.dumps(tree), encoding="utf8")
    entities["unit_upgrades"] = {str(unit): dict(ID=tech, Cost={"Food": 22}, ResearchTime=9)
                                 for unit, (_, tech) in LINES.items()}
    (trees.parent / "data.json").write_text(json.dumps(dict(data=entities, civs=civs)), encoding="utf8")
    return civs, entities


class CatalogV3Tests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.dest = root / "dest"
        self.civs, self.raw = make_source(root)
        self.v3, warnings = aoe2techtree.build(root, BUILD)
        self.assertEqual(warnings, [])

    def load(self, build=BUILD):
        return catalog.load(build, self.dest, registry={str(BUILD): ENTRY, "8": ENTRY}, verified={})

    def get_catalog(self):
        catalog.write(self.dest, self.v3, ENTRY)
        cat, state = self.load()
        self.assertEqual(state, "ok")
        assert cat
        return cat

    def test_rules_match_standard_unlocks_and_button_roots(self):
        cat = self.get_catalog()
        ages = ("Dark Age", "Feudal Age", "Castle Age")
        for ident, age in STANDARD_UNITS.items():
            self.assertEqual(cat.age("Franks", "unit", ident), ages[age - 1], ident)
        for ident, age in STANDARD_TECHS.items():
            self.assertEqual(cat.age("Franks", "tech", ident), ages[age - 1], ident)
        for unit, (prior, tech) in LINES.items():
            self.assertEqual(cat.upgrade_tech(unit), tech)
            self.assertEqual(cat.age("Franks", "tech", tech), ages[STANDARD_UNITS[unit] - 1])
            self.assertEqual(cat.building("Franks", "tech", tech), 12)
            self.assertEqual(cat.tree_status("Franks", "tech", tech), "requires_research")
            relation = "UnitUpgrade" if unit == 77 else "Unit"
            self.assertEqual(cat.requires("Franks", "unit", unit), dict(kind="unit", id=prior, relation=relation))
            self.assertTrue(self.v3["rules"]["Franks"]["unit"][str(unit)]["upgrade_step"])
            rule = self.v3["rules"]["Franks"]["tech"][str(tech)]
            self.assertEqual((rule["line_from"], rule["line_to"]), (prior, unit))
            self.assertEqual((rule["evidence"], rule["source"]["unit_upgrade"]), ("source", tech))
        self.assertEqual(cat.requires("Franks", "tech", 222), dict(kind="unit", id=74, relation="Unit"))
        for tech, prior in ((249, 213), (203, 202), (207, 222)):
            self.assertEqual(cat.requires("Franks", "tech", tech), dict(kind="tech", id=prior, relation="Research"))
        self.assertEqual(cat.tree_status("Franks", "building", 234), "requires_research")

    def test_button_roots_follow_only_confirmed_upgrade_steps(self):
        cat = self.get_catalog()
        for unit, root in ((77, 74), (75, 74), (358, 93), (546, 448), (74, 74)):
            self.assertEqual(cat.line_root("Franks", unit), root)
        self.assertEqual(cat.requires("Franks", "unit", 2550), dict(kind="unit", id=74, relation="Unit"))
        self.assertFalse(self.v3["rules"]["Franks"]["unit"]["2550"].get("upgrade_step"))
        self.assertIsNone(cat.upgrade_tech(2550))
        self.assertEqual(cat.line_root("Franks", 2550), 2550)

    def test_exception_rules_and_substitutions_follow_the_civ_tree(self):
        cat = self.get_catalog()
        for ident in (77, 358):
            self.assertEqual(cat.age("Armenians", "unit", ident), "Feudal Age")
            self.assertEqual(cat.age("Franks", "unit", ident), "Castle Age")
        self.assertEqual(cat.age("Armenians", "unit", 93), "Dark Age")
        self.assertEqual(cat.age("Armenians", "tech", 207), "Feudal Age")
        self.assertEqual(cat.age("Franks", "tech", 207), "Castle Age")
        for civ in ("Armenians", "Franks"):
            self.assertEqual(cat.age(civ, "tech", 222), "Feudal Age")
            self.assertEqual(cat.requires(civ, "tech", 207), dict(kind="tech", id=222, relation="Research"))
        self.assertEqual(cat.building("Armenians", "tech", 203), 1808)
        self.assertEqual(cat.building("Franks", "tech", 203), 562)
        for replaced, replacement in ((562, 1808), (584, 1808), (104, 1806)):
            self.assertEqual(cat.tree_status("Armenians", "building", replaced), "not_available")
            self.assertEqual(cat.substitutes("Armenians", replaced), [replacement])
            self.assertIsNone(cat.substitutes("Franks", replaced))
            entry = self.v3["substitutions"]["Armenians"][str(replaced)]
            self.assertEqual((entry["evidence"], entry["source"]["unavailable"]["node_status"]),
                             ("derived", "NotAvailable"))
        rule = self.v3["rules"]["Armenians"]["tech"]["203"]
        self.assertEqual((rule["source"]["age_id"], rule["source"]["building_id"], rule["source"]["link_id"]),
                         (3, 1808, 202))
        self.assertIsNone(cat.substitutes("Armenians", 999))

    def test_missing_data_or_other_build_never_supplies_an_answer(self):
        cat = self.get_catalog()
        self.assertIsNone(cat.age("Unknown", "unit", 77))
        self.assertIsNone(cat.line_root("Unknown", 77))
        self.assertIsNone(cat.substitutes("Unknown", 562))
        self.assertIsNone(cat.age("Franks", "unit", 888))
        self.assertIsNone(cat.building("Franks", "unit", 999))
        self.assertIsNone(cat.requires("Franks", "unit", 999))
        self.assertIsNone(cat.line_root("Franks", 999))
        self.assertIsNone(cat.upgrade_tech(93))
        self.assertEqual(self.load(8), (None, "not_imported"))

    def test_legacy_schemas_are_readable_and_highest_schema_wins(self):
        entities = {}
        for kind, key in (("unit", "Unit"), ("tech", "Tech"), ("building", "Building")):
            entities[kind] = {ident: dict(name=f"{key} {ident}", internal_name=None,
                                         cost=dict(food=11, wood=0, gold=0, stone=0), time_s=7)
                              for ident in self.raw[key]}
        for unit, (_, tech) in LINES.items():
            entities["tech"][str(tech)] = dict(name=None, internal_name=None, upgrades_units=[unit],
                                               cost=dict(food=22, wood=0, gold=0, stone=0), time_s=9)
        civs = {civ: dict(unit=sorted(row["Unit"]), building=sorted(row["Building"]),
                          tech=sorted(row["Tech"] + [tech for _, tech in LINES.values()]))
                for civ, row in self.civs.items()}
        legacy = dict(schema=1, build=BUILD, entities=entities, civs=civs)
        path_one, _ = catalog.write(self.dest, legacy, ENTRY)
        old, state = self.load()
        self.assertEqual(state, "ok")
        assert old
        self.assertTrue(old.id.endswith("/s1+l2"))
        self.assertIsNone(old.age("Franks", "unit", 77))
        self.assertIsNone(old.upgrade_tech(77))
        legacy_rules = {"Franks": {"unit": {"77": dict(age="Castle Age", status="available",
                                                       requires=dict(kind="unit", id=75, relation="UnitUpgrade"))}}}
        path_two, _ = catalog.write(self.dest, dict(legacy, schema=2, rules=legacy_rules), ENTRY)
        second, state = self.load()
        self.assertEqual(state, "ok")
        assert second
        self.assertTrue(second.id.endswith("/s2+l2"))
        self.assertEqual(second.age("Franks", "unit", 77), "Castle Age")
        self.assertIsNone(second.line_root("Franks", 77))
        bodies = {path: path.read_bytes() for path in (path_one / "catalog.json", path_two / "catalog.json")}
        new = self.get_catalog()
        self.assertTrue(new.id.endswith("/s3+l2"))
        for path, body in bodies.items():
            self.assertEqual(path.read_bytes(), body)
        self.assertTrue(all(not ids for changes in catalog.diff(old.data, new.data).values() for ids in changes.values()))

    def test_concurrent_imports_of_the_same_catalog_publish_once(self):
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _: catalog.write(self.dest, self.v3, ENTRY), range(2)))
        self.assertEqual({state for _, state in results}, {"nuevo", "sin_cambios"})
        self.assertEqual(self.load()[1], "ok")
