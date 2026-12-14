import contextlib
import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any
import unittest
from unittest.mock import patch

from rtslab.analysis import resources, spatial
from rtslab.ingest import initial_objects
from rtslab.knowledge import aoe2techtree, bonuses, catalog, extended, gates, halfon, requirements
from scripts import knowledge, spatial_report, validate_knowledge_sage, validate_resources_sage


BUILD = 900001
CIV = "Synthetic"
WIDGET, SPROCKET, SHARED_TECH = 900011, 900012, 900011
TC = min(initial_objects.TC_IDS)
TOWER = min(spatial.TOWER_IDS)
ENTRY = dict(source="aoe2techtree", commit="a" * 40,
             supplemental={"halfon": dict(repo="https://example.invalid/halfon", commit="b" * 40)})


def dump(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(catalog.catalog_bytes(data))


def source_fixture(primary, secondary) -> dict:
    def entity(name, **fields) -> dict:
        return dict(internal_name=name, Cost={"Wood": 17}, **fields)

    def node(kind, ident, name, **fields):
        return dict(use_type=kind, node_id=ident, name=name, age_id=1, node_status="ResearchedCompleted", **fields)

    unit = {str(WIDGET): entity("WID", TrainTime=9, HP=17, Attack=0, Speed=1.25),
            str(SPROCKET): entity("SPR", TrainTime=11)}
    building = {str(TC): entity("HALL", TrainTime=18, Range=0), str(TOWER): entity("TURRET", TrainTime=9, Range=5)}
    raw = dict(civs={CIV: dict(Unit=[WIDGET, SPROCKET], Building=[TC, TOWER], Tech=[], help_string_id=1234)},
               data=dict(Unit=unit, Building=building, Tech={},
                         unit_upgrades={str(SPROCKET): entity("COG", ID=SHARED_TECH, ResearchTime=12)}))
    dump(primary / "data/data.json", raw)
    dump(primary / "data/trees/synthetic.json",
         dict(buildings=[node("Building", TC, "Gadget Hall"), node("Building", TOWER, "Gadget Turret")],
              units_techs=[node("Unit", WIDGET, "Widget", building_id=TC, link_node_type="BuildingNonTech"),
                           node("Unit", SPROCKET, None, building_id=TC, link_node_type="UnitUpgrade", link_id=WIDGET)]))
    dump(primary / extended.STRINGS, {"1234": (
        "Synthetic civ<br>\n<br>\n• Widgets work +15% faster<br>\n"
        "• Gadget Halls cost -50% wood starting in Castle Age<br>\n"
        "• Sprockets +1/<br>\n2 range in Castle/Imperial Age<br>\n"
        "• Widgets are free<br>\n<b>Unique Unit:</b><br>\n• Widgets +99 range<br>\n"
        "<b>Unique Techs:</b><br>\n• Widgets free<br>\n<b>Team Bonus:</b><br>\nGadget Halls work +10% faster"
    )})
    obj = {}
    for ident, row in {**unit, **building}.items():
        obj[ident] = dict(name=row["internal_name"], localised_name={
            "WID": "Alternate Widget", "SPR": "Sprocket", "HALL": "Gadget Hall", "TURRET": "Gadget Turret"
        }[row["internal_name"]], cost=dict(wood=17), type=70 if ident in unit else 80, base_id=int(ident),
            **{"class": 4 if int(ident) == WIDGET else 999})
    for ident, group in enumerate((*halfon.RESOURCE_CLASSES, 10), 910000):
        obj[str(ident)] = dict(name="TEST", localised_name="Synthetic object", type=70, base_id=ident,
                               **{"class": group})
    dump(secondary / halfon.FILE,
         dict(units_buildings=obj, techs={str(SHARED_TECH): dict(name="COG", localised_name="Cog", cost=dict(wood=17))}))
    return raw


class ExtendedCatalogTests(unittest.TestCase):
    def setUp(self):
        tmp = Path(self.enterContext(TemporaryDirectory()))
        self.primary, self.secondary, self.dest = (tmp / key for key in ("primary", "secondary", "dest"))
        self.raw = source_fixture(self.primary, self.secondary)
        self.enterContext(patch.object(catalog, "_default_registry", return_value={str(BUILD): ENTRY, "900002": ENTRY}))
        self.enterContext(patch.object(catalog, "registry", return_value={str(BUILD): ENTRY, "900002": ENTRY}))
        self.old, _ = aoe2techtree.build(self.primary, BUILD)
        self.data, self.provenance = extended.build(self.primary, self.secondary, BUILD, ENTRY)

    def cat(self, data=None, verified=None):
        if data is None:
            data = self.data
        manifest = dict(self.provenance, schema=data["schema"], catalog_sha256=catalog.sha256(catalog.catalog_bytes(data)))
        return catalog.Catalog(data, manifest, verified or {})

    def test_names_stats_registry_and_sources_are_additive(self):
        data, provenance = extended.build(self.primary, self.secondary, BUILD, ENTRY)
        self.assertEqual(catalog.catalog_bytes(self.data), catalog.catalog_bytes(data))
        self.assertEqual(provenance, self.provenance)
        self.assertEqual(data["schema"], 4)
        for kind, rows in self.old["entities"].items():
            for ident, row in rows.items():
                self.assertEqual({k: v for k, v in row.items() if k != "name"},
                                 {k: v for k, v in data["entities"][kind][ident].items()
                                  if k not in ("name", "name_source", "name_alt")})
        widget = data["entities"]["unit"][str(WIDGET)]
        self.assertEqual((widget["name"], widget["name_source"], widget["name_alt"]),
                         ("Widget", "aoe2techtree", "Alternate Widget"))
        self.assertEqual(data["entities"]["tech"][str(SHARED_TECH)]["name"], "Cog")
        self.assertEqual(data["entities"]["unit"][str(SPROCKET)]["name_source"], "halfon")
        self.assertEqual(data["objects"][str(WIDGET)]["name"], "Widget")
        self.assertEqual(self.cat().category(WIDGET), catalog.Fact("villager", "source"))
        self.assertEqual(self.cat().category(0).status, "unknown_id")
        self.assertEqual(self.cat().stat("unit", WIDGET, "attack").value, 0)
        self.assertEqual(self.cat().stat("unit", WIDGET, "range").status, "unknown_field")
        self.assertEqual(self.cat().stat("unit", 0, "range").status, "unknown_id")
        self.assertNotIn("min_range", data["stats"]["building"][str(TC)])
        self.assertEqual(halfon.classify({"class": 15, "type": 80}), ("building", "halfon.type"))
        categories = self.cat().spatial_categories()
        assert categories is not None
        self.assertEqual(categories[WIDGET], "villager")
        legacy = self.cat(self.old)
        self.assertIsNone(legacy.spatial_categories())
        self.assertIsNone(legacy.modifiers(CIV))
        self.assertEqual(legacy.stat("unit", WIDGET, "hp").status, "unknown_id")
        self.assertEqual(legacy.category(WIDGET).status, "unknown_id")
        self.assertIn(extended.STRINGS, provenance["sources"]["aoe2techtree"]["files"])
        self.assertIn(halfon.FILE, provenance["sources"]["halfon"]["files"])
        changes = catalog.diff(self.old, data)
        self.assertIn(f"unit/{WIDGET}", changes["stats"]["added"])
        self.assertEqual(changes["modifiers"]["added"], [CIV])

    def test_verified_facts_hash_is_order_independent_and_includes_effective_values(self):
        facts = [dict(kind="unit", id=WIDGET, field="time_s", value=11, status="verified_game"),
                 dict(kind="unit", id=WIDGET, field="name", value="Widget", status="verified_game")]
        for data in (self.old, self.data):
            baseline = self.cat(data).id
            one = self.cat(data, {"facts": facts})
            two = self.cat(data, {"facts": list(reversed(facts)), "civ_names": {"Alias": CIV}})
            self.assertRegex(one.id, "^" + baseline.removesuffix("+l2") + r"\+v[0-9a-f]{8}\+l2$")
            self.assertEqual(one.id, two.id)
            changed = [dict(facts[0], value=12), facts[1]]
            self.assertNotEqual(one.id, self.cat(data, {"facts": changed}).id)
            self.assertEqual(one.fact("unit", WIDGET, "time_s"), catalog.Fact(11, "verified_game", 9))
        self.assertEqual(self.cat(self.old).id, f"{BUILD}/aoe2techtree@{'a' * 12}/s3+l2")
        self.assertRegex(self.cat().id, r"/s4:[0-9a-f]{8}\+l2$")

    def test_bonus_sections_coverage_and_exact_targets(self):
        rows = self.cat().modifiers(CIV)
        assert rows is not None
        self.assertEqual([row["scope"] for row in rows], ["civ", "civ", "civ", "team"])
        self.assertEqual(rows[0]["targets"], [dict(id=WIDGET, kind="unit")])
        self.assertEqual(rows[1]["ages"], ["Castle Age"])
        self.assertEqual(rows[1]["age_mode"], "starting")
        self.assertEqual(rows[1]["values"], [-50])
        self.assertEqual(rows[2]["values"], [1, 2])
        self.assertEqual(rows[2]["ages"], ["Castle Age", "Imperial Age"])
        self.assertTrue(all(row["executable"] is False for row in rows))
        coverage = self.data["bonus_coverage"]
        self.assertEqual((coverage["total"], coverage["parsed"], coverage["resolved"]), (5, 4, 4))
        self.assertEqual(coverage["by_kind"]["work_rate_percent"]["total"], 2)
        self.assertFalse(self.data["bonus_lines"][CIV][3]["parsed"])

    def test_closed_grammar_rejects_half_matches_and_compound_effects(self):
        names = bonuses._name_index(self.data["entities"])
        valid = {
            "Widgets and Sprockets cost -3 stone": ("cost_flat", "named_unit_only"),
            "Gadget Halls cost -3 stone": ("cost_flat", "exact"),
            "Widgets free": ("free", "named_unit_only"),
            "Widget technologies free": ("free", "unresolved"),
            "Widget upgrades free": ("free", "unresolved"),
            "Widgets and Missing free": ("free", "unresolved"),
            "Infantry +1 range": ("range_add", "unresolved"),
            "Widget-line +1 range": ("range_add", "unresolved"),
            "Widget Units +1 range": ("range_add", "unresolved"),
            "Sprockets +12% HP": ("hp_percent", "named_unit_only"),
            "Widgets +2 line of sight": ("line_of_sight_add", "named_unit_only"),
            "Advancing to the next Age costs -20%": ("age_up_cost_percent", "unresolved"),
            "Advancing to Castle Age costs -20% food": ("age_up_cost_percent", "unresolved"),
        }
        for phrase, expected in valid.items():
            with self.subTest(phrase=phrase):
                row = bonuses.parse(CIV, "civ", phrase, names)
                assert row is not None
                self.assertEqual((row["kind"], row["target_resolution"]), expected)
        for phrase in (
            "Widgets +1/2 range in Castle Age", "Widgets +1/2 range starting in Castle/Imperial Age",
            "Widgets +1/2 range", "Widgets +1 range in Castle/Imperial Age", "Widgets +1 range in Other Age",
            "Widgets +1 range; Cog free", "Widgets (except Cog) +1 range", "Widgets: +1 range",
            "Widgets +1 range and Cog free", "Widgets gather wood and Sprockets +2 range", "Widgets,, Cog free",
            "Widgets +1 range but Cog free", "Widgets +1 range per player", "Widgets maximum +1 range",
            "Advancing to Other Age costs -20%", "Widgets cost -5 rock",
        ):
            with self.subTest(phrase=phrase):
                self.assertIsNone(bonuses.parse(CIV, "civ", phrase, names))

    def test_requirements_follow_the_previous_node(self):
        def made(node_id, use_type, building, link, relation="BuildingTech"):
            return dict(node_id=node_id, use_type=use_type, building_id=building, link_id=link, link_node_type=relation)
        def rule(first: dict[str, Any], *more: dict[str, Any]):
            return dict(source=[first, *more] if more else first, requires="sin tocar")
        tree: dict[str, Any] = dict(
            building={"10": dict(source=made(10, "Building", 10, 10)), "11": dict(source=made(11, "Building", 11, 11))},
            unit={"20": rule(made(20, "Unit", 10, 30)), "21": rule(made(21, "Unit", 10, 10), made(21, "Unit", 11, 11)),
                  "22": rule(made(22, "Unit", 10, 999))},
            tech={"30": rule(made(30, "Tech", 10, 10)), "31": rule(made(31, "Tech", 10, 20))},
        )
        requirements.repair({CIV: tree})
        self.assertEqual(tree["unit"]["20"]["requires"], dict(kind="tech", id=30, relation="BuildingTech"))
        self.assertEqual(tree["unit"]["21"]["requires"]["any_of"], [10, 11])
        self.assertIsNone(tree["unit"]["22"]["requires"])
        self.assertEqual(tree["tech"]["30"]["requires"]["kind"], "building")
        self.assertEqual(tree["tech"]["31"]["requires"], dict(kind="unit", id=20, relation="BuildingTech"))

    def test_targets_stay_conservative(self):
        names = {"Widget": {("unit", 1)}, "Widgetry": {("tech", 2)}, "Gadget Hall": {("building", 3), ("building", 4)},
                 "Twin": {("unit", 5), ("unit", 6)}}
        def read(phrase, **kwargs) -> dict[str, Any]:
            row = bonuses.parse(CIV, "civ", phrase, names, **kwargs)
            assert row is not None
            return row
        self.assertIsNone(bonuses.parse(CIV, "civ", "Widgets available one age earlier and cost -40% food", names))
        self.assertEqual(read("Widgetry cost -20% wood")["target_resolution"], "unresolved")
        self.assertEqual(read("Widgetry free")["targets"], [dict(kind="tech", id=2)])
        self.assertEqual([t["id"] for t in read("Gadget Halls cost -10%")["targets"]], [3, 4])
        self.assertEqual(read("Twins +1 range")["target_resolution"], "unresolved")
        self.assertEqual(read("Widgets +1 range")["target_resolution"], "named_unit_only")

    def test_gate_errors_and_warnings(self):
        def levels(results):
            return {finding["gate"]: finding["level"] for finding in results}

        good = levels(gates.run(self.cat()))
        self.assertNotIn("error", good.values())
        self.assertEqual(good["unknown_fields"], "warning")
        self.assertEqual(good["previous_changes"], "not_applicable")
        invalid = copy.deepcopy(self.data)
        invalid["entities"]["unit"][str(WIDGET)].update(name=None, name_source=None, time_s=-1)
        invalid["entities"]["unit"][str(SPROCKET)].pop("name_source")
        invalid["objects"]["0900011"] = invalid["objects"][str(WIDGET)]
        invalid["civs"][CIV]["unit"].extend([WIDGET, 999999])
        invalid["rules"][CIV]["unit"][str(WIDGET)].update(upgrade_step=True, requires=dict(kind="unit", id=SPROCKET))
        invalid["rules"][CIV]["unit"][str(SPROCKET)]["building"] = 999999
        invalid["rules"][CIV]["building"][str(TC)]["status"] = "not_available"
        invalid["stats"]["unit"]["999999"] = {"hp": 20}
        invalid["modifiers"][CIV][0]["targets"][0]["id"] = 999999
        invalid["upgrade_techs"][str(SPROCKET)]["id"] = 999999
        invalid["substitutions"][CIV] = {str(TC): {"buildings": [999999]}}
        del invalid["objects"][str(TC)]
        invalid["source_checks"].update(internal_name=["unit/example"], cost=["unit/example"], availability=["bad"])
        results = levels(gates.run(self.cat(invalid), self.cat(self.old)))
        for gate in ("name_coverage_regression", "references", "unit_lines", "ids", "required_fields", "category_coverage",
                     "nonnegative_cost_time", "source_internal_names", "availability_ids"):
            self.assertEqual(results[gate], "error", gate)
        for gate in ("missing_names", "source_costs", "civ_availability"):
            self.assertEqual(results[gate], "warning", gate)
        self.assertEqual(results["previous_changes"], "ok")

    def test_checks_raw_source_disagreements_and_duplicate_json_keys(self):
        supplemental = halfon.read(self.secondary)
        supplemental["units_buildings"][str(WIDGET)].update(name="WRONG", cost=dict(wood=18))
        dump(self.secondary / halfon.FILE, supplemental)
        self.raw["data"]["Unit"][str(WIDGET)]["TrainTime"] = -1
        dump(self.primary / "data/data.json", self.raw)
        data, _ = extended.build(self.primary, self.secondary, BUILD, ENTRY)
        self.assertIsNone(data["entities"]["unit"][str(WIDGET)]["time_s"])
        checks = data["source_checks"]
        self.assertEqual(checks["internal_name"], [f"unit/{WIDGET}"])
        self.assertEqual(checks["cost"], [f"unit/{WIDGET}"])
        self.assertEqual(checks["invalid_values"], [f"unit/{WIDGET}/TrainTime"])
        for source in (self.secondary / halfon.FILE, self.primary / extended.STRINGS):
            original = source.read_bytes()
            source.write_text('{"nested":{"1":1,"1":2}}', encoding="utf8")
            with self.assertRaisesRegex(ValueError, "duplicada"):
                extended.build(self.primary, self.secondary, BUILD, ENTRY)
            source.write_bytes(original)

    def cli(self, *args):
        with contextlib.redirect_stdout(io.StringIO()) as output, contextlib.redirect_stderr(io.StringIO()) as error:
            code = knowledge.main([*args, "--dest", str(self.dest)])
        return code, output.getvalue(), error.getvalue()

    def stage(self):
        with patch.object(knowledge, "_checkout", side_effect=[self.primary, self.secondary]), \
                patch.object(knowledge, "_verify_inputs"):
            return self.cli("stage", "--build", str(BUILD), "--accept-personal-use",
                            "--src", str(self.primary), "--halfon-src", str(self.secondary))

    def test_stage_activate_reject_invalid_pointer_and_revert(self):
        catalog.write(self.dest, self.old, ENTRY)
        self.assertEqual(catalog.load(BUILD + 1, self.dest)[1], "not_imported")
        self.assertEqual(catalog.load(BUILD + 2, self.dest)[1], "unsupported_build")
        self.assertNotEqual(self.cli("stage", "--build", str(BUILD + 2), "--accept-personal-use")[0], 0)
        code, output, error = self.stage()
        self.assertEqual(code, 0, error)
        path, candidate = knowledge._candidate(self.dest, BUILD)
        self.assertEqual(json.loads(output)["folder"], path.relative_to(self.dest).as_posix())
        self.assertEqual(self.stage()[0], 0)
        self.assertEqual(knowledge._candidate(self.dest, BUILD)[0], path)
        active_root = self.dest / "knowledge" / str(BUILD)
        self.assertEqual(catalog.load(BUILD, self.dest)[0].schema, 3)
        self.assertEqual(json.loads(self.cli("diff", "--build", str(BUILD))[1])["candidate"], candidate.id)
        self.assertEqual(self.cli("activate", "--build", str(BUILD), "--yes")[0], 0)
        self.assertEqual(self.cli("activate", "--build", str(BUILD), "--yes")[0], 0)
        self.assertEqual(catalog.load(BUILD, self.dest)[0].id, candidate.id)
        selected, _ = spatial_report.select_catalog(BUILD, data_dir=self.dest)
        assert selected is not None
        self.assertEqual(selected.id, candidate.id)
        self.assertEqual(self.cli("deactivate", "--build", str(BUILD))[0], 0)
        self.assertTrue((active_root / path.name / "catalog.json").is_file())
        self.assertEqual(catalog.load(BUILD, self.dest)[0].schema, 3)
        for ref in (dict(folder="../_staging", catalog_sha256="0" * 64),
                    dict(folder=path.name, catalog_sha256="0" * 64),
                    dict(folder=path.name, catalog_sha256=None)):
            dump(active_root / "active.json", ref)
            self.assertEqual(catalog.load(BUILD, self.dest), (None, "invalid"))
        preserved = (active_root / path.name / "catalog.json").read_bytes()
        self.assertEqual(preserved, (path / "catalog.json").read_bytes())

    def test_activate_recomputes_errors_even_if_stored_gates_are_changed(self):
        catalog.write(self.dest, self.old, ENTRY)
        supplemental = halfon.read(self.secondary)
        supplemental["units_buildings"][str(WIDGET)]["name"] = "WRONG"
        dump(self.secondary / halfon.FILE, supplemental)
        self.assertEqual(self.stage()[0], 1)
        path, _ = knowledge._candidate(self.dest, BUILD)
        self.assertEqual(self.cli("activate", "--build", str(BUILD), "--yes")[0], 1)
        dump(path / "gates.json", [])
        self.assertEqual(self.cli("activate", "--build", str(BUILD), "--yes")[0], 1)
        self.assertEqual(catalog.load(BUILD, self.dest)[0].schema, 3)

    def test_checkout_verifies_root_pin_and_clean_worktree(self):
        with patch.object(knowledge, "run", side_effect=[str(self.primary), ENTRY["commit"], ""]):
            with contextlib.ExitStack() as stack:
                self.assertEqual(knowledge._checkout(stack, self.primary, ENTRY, (), download=False), self.primary)
        with patch.object(knowledge, "run", side_effect=[str(self.primary), ENTRY["commit"], "?? untracked"]):
            with contextlib.ExitStack() as stack, self.assertRaises(ValueError):
                knowledge._checkout(stack, self.primary, ENTRY, (), download=False)

    def test_spatial_catalog_matching_and_range_without_coordinates(self):
        self.assertEqual(self.stage()[0], 0)
        path, candidate = knowledge._candidate(self.dest, BUILD)
        selected, _ = spatial_report.select_catalog(BUILD, path)
        assert selected is not None
        self.assertEqual(selected.id, candidate.id)
        for build in (None, BUILD + 1):
            cat, warning = spatial_report.select_catalog(build, path)
            self.assertIsNone(cat)
            assert warning is not None
            self.assertIn("build", warning)
        orders = [dict(kind="building", id=ident, seq=index, t_ms=0, player=1)
                  for index, ident in enumerate((TOWER, TC, max(spatial.TOWER_IDS)))]
        actual = spatial.analyze(orders, players=(1, 2), duel=True, catalog=candidate)["rows"]
        self.assertEqual([(row["range_tiles"], row["range_status"]) for row in actual],
                         [(5, "base_source"), (0, "base_source"), (None, "unknown")])
        self.assertEqual(actual[0]["range_source"], candidate.id)
        self.assertIsNone(actual[0]["nearest_deposits"])
        categories = candidate.spatial_categories()
        assert categories is not None
        previous_huntable = next(i for i, category in initial_objects.CATEGORIES.items() if category == "huntable")
        categories[previous_huntable] = "predator"
        categories[TC] = "gold"
        self.assertEqual(initial_objects.category_for(70, previous_huntable, categories), "huntable")
        self.assertEqual(initial_objects.category_for(80, TC, categories), "town_center")
        self.assertEqual(initial_objects.category_for(70, WIDGET, categories), "villager")
        self.assertEqual(initial_objects.category_for(70, 999990, categories), "unknown")
        new = resources.build([], {}, [], players=(1, 2), category_source=candidate.id)
        self.assertEqual(new["incomplete_categories"], [])
        self.assertEqual(new["category_validation"], "not_independent")
        self.assertEqual(resources.build([], {}, [], players=(1, 2))["incomplete_categories"],
                         list(initial_objects.INCOMPLETE_CATEGORIES))

    def test_sage_corroboration_checks_per_id_and_prefers_gaia(self):
        masters = [dict(id=WIDGET, objectGroup=4, type=70, playerId=0, hp=17),
                   dict(id=WIDGET, objectGroup=4, type=70, playerId=1, hp=25),
                   dict(id=TC, objectGroup=123, type=80, playerId=1, origWeaponRange=0, weaponRange=3),
                   dict(id=TC, objectGroup=123, type=80, playerId=2, origWeaponRange=0, weaponRange=4),
                   dict(id=TOWER, objectGroup=999, type=70, playerId=2, weaponRange=7)]
        validation = validate_knowledge_sage.compare(self.cat(), masters)
        self.assertEqual(validation["ids"][str(WIDGET)]["selection"], "gaia")
        self.assertEqual(validation["ids"][str(WIDGET)]["stats"]["hp"]["status"], "match")
        self.assertEqual(validation["ids"][str(TC)]["object_class"]["status"], "mismatch")
        self.assertEqual(validation["ids"][str(TC)]["stats"]["range"]["sage"], 0)
        self.assertEqual(validation["ids"][str(TOWER)]["object_type"]["status"], "mismatch")
        self.assertEqual(validation["ids"][str(TOWER)]["stats"]["range"]["status"], "mismatch")
        categories, evidence = validate_resources_sage.equivalent_categories(self.cat(), masters)
        self.assertEqual(categories, {WIDGET: "villager"})
        self.assertIn(TC, evidence["mismatched"])
        self.assertIn(TOWER, evidence["equivalent"])
        conflicting = masters + [dict(id=WIDGET, objectGroup=123)]
        self.assertNotIn(WIDGET, validate_resources_sage.equivalent_categories(self.cat(), conflicting)[0])


if __name__ == "__main__":
    unittest.main()
