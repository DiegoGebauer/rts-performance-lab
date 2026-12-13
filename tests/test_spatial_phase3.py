"""Regresiones de la fase 3 con cabeceras y órdenes sintéticas."""

import json
from pathlib import Path
import re
import struct
from tempfile import TemporaryDirectory
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from rtslab.analysis import exposure, resources, spatial, spatial_view, threat
from rtslab.ingest import terrain
from scripts import spatial_report, validate_threat_sage as sage

BASES = {1: (10, 10), 2: (90, 10)}
BUILD = 188329
TABLE = threat.load_table()


class Catalog:
    schema = 4
    id = "test-catalog"

    def __init__(self, build=BUILD, *, stats=None, wrong_name=None):
        self.data = {"build": build}
        self.stats = {"range": 6, "min_range": 0} if stats is None else stats
        self.names = {r["id"]: r["name"] for r in TABLE[str(BUILD)]["effects"]}
        if wrong_name is not None:
            self.names[wrong_name] = "otra identidad"

    def stat(self, kind, ident, field):
        value = self.stats.get(field)
        return SimpleNamespace(value=value, status="source" if value is not None else "unknown_field")

    def fact(self, kind, ident, field):
        return SimpleNamespace(value=self.names.get(ident))


def order(seq, ident, x=None, y=10, *, player=1, kind="building", t=None, **details):
    return dict(seq=seq, id=ident, x=x, y=y, kind=kind, player=player, t_ms=seq * 100 if t is None else t,
                **details)


def obj(ident, category, x, y=10):
    return dict(instance_id=ident, object_id=ident, owner=0, class_id=10, category=category, x=x, y=y)


OBJECTS = [obj(1, "gold", 84), obj(2, "gold", 85), obj(3, "gold", 98, 30),
           obj(4, "stone", 86), obj(5, "herdable", 13)]


def scenario(orders, *, bases=BASES, objects=OBJECTS, catalog: Catalog | None = Catalog(), partial=False,
             t_ms=1000) -> tuple[dict, dict]:
    index = resources.build(objects, bases, orders, players=BASES) if objects is not None else None
    if index is not None and not partial:
        index["incomplete_categories"] = []
    rows = spatial.analyze(orders, players=BASES, duel=True, town_centers=bases, resources=index)
    report = dict(players=[dict(number=1, civ="</script><script>probe</script>", name="PRIVATE_MARKER",
                                profile_id="PROFILE_MARKER"), dict(number=2, civ=None)],
                  resources=index, analysis=rows, game_build=BUILD)
    return report, spatial_view.analyze(report, orders, catalog, TABLE, t_ms=t_ms)


class TerrainTests(unittest.TestCase):
    @staticmethod
    def grid(height=5):
        return (struct.pack("<8xIIIbx", 60, 60, 0, 1)
                + struct.pack("<bxxb6x", -126, height) * (60 * 60)
                + struct.pack("<I4xIII", 0, 0, 0, 0))

    def parse(self, raw):
        with patch.object(terrain, "read_header", return_value=(None, raw, None, 67.2)), \
                patch.object(terrain, "map_sizes", return_value=[60]):
            return terrain.read("synthetic")

    def test_installed_parser_reads_flat_tiles_and_infers_water(self):
        grid = self.grid()
        result = self.parse(grid)
        self.assertEqual(result["status"], "ok")
        self.assertEqual(result["validation"], "development_67_2")
        self.assertEqual(result["dimension"], 60)
        self.assertEqual(result["terrain"], [130] * 3600)
        self.assertEqual(result["elevation"], [5] * 3600)
        water = terrain.probable_water(result, [obj(3, "fish", 2, 4), obj(4, "fish", 60, 60)])
        self.assertEqual(water, dict(terrain_ids=[130], source="initial_fish", evidence="estimated"))
        self.assertIsNone(terrain.probable_water(result, None))

    def test_invalid_and_ambiguous_map_close_without_tiles(self):
        for raw, reason in [(self.grid()[:-2], "missing_coherent_map"),
                            (self.grid(-1), "missing_coherent_map"),
                            (self.grid() * 2, "ambiguous_map")]:
            with self.subTest(reason=reason):
                result = self.parse(raw)
                self.assertEqual(result["reason"], reason)
                self.assertIsNone(result["terrain"])
                self.assertIsNone(result["elevation"])
        with patch.object(terrain, "read_header", side_effect=OSError):
            self.assertEqual(terrain.read("synthetic")["reason"], "unreadable_header")


class ThreatTests(unittest.TestCase):
    def test_radius_place_order_deduplication_and_research_cut(self):
        orders = [order(1, 79, 10), order(2, 234, 10), order(3, 199, kind="tech", t=400),
                  order(4, 322, kind="tech", t=400), order(5, 201, kind="tech", player=2),
                  order(6, 199, kind="tech"), order(7, 109, 10)]
        result = threat.build(orders, BASES, Catalog(stats={"range": 5, "min_range": 1}),
                              TABLE, game_build=BUILD)
        tower, tc = result["sites"]
        self.assertEqual((tower["seq"], tower["repetitions"], tower["repeat_seqs"]), (1, 1, [2]))
        self.assertIsNone(threat.contains(tower, (15, 10), 99, "potential"))
        self.assertTrue(threat.contains(tower, (13, 14), 100, "nominal"))
        self.assertFalse(threat.contains(tower, (15.001, 10), 100, "nominal"))
        self.assertTrue(threat.contains(tower, (15.5, 10), 100, "nominal", footprint=True))
        self.assertFalse(threat.contains(tower, (15.501, 10), 100, "nominal", footprint=True))
        self.assertTrue(threat.contains(tower, (11, 10), 100, "nominal"))
        self.assertFalse(threat.contains(tower, (10, 10), 399, "potential"))
        self.assertFalse(threat.contains(tower, (10, 10), 400, "potential", seq=3))
        self.assertTrue(threat.contains(tower, (10, 10), 400, "potential", seq=4))
        self.assertEqual(threat.area_at(tower, 900, "potential")["range"], 6)
        self.assertEqual([x["id"] for x in threat.area_at(tower, 900, "potential")["applied"]], [199, 322])
        self.assertEqual(threat.area_at(tower, 400, "nominal")["min_range"], 1)
        self.assertEqual(threat.area_at(tower, 400, "effective")["status"], "unavailable")
        self.assertTrue(tc["garrison_dependent"])
        self.assertEqual(tc["effects"], [])

    def test_provenance_unknown_stats_and_invalid_coordinates(self):
        orders = [order(1, 79, 10), order(2, 199, kind="tech"), order(3, 79, float("nan"))]
        bad = threat.build(orders, BASES, Catalog(wrong_name=199), TABLE, game_build=BUILD)
        self.assertEqual(bad["warnings"][0]["tech_id"], 199)
        first, invalid = bad["sites"]
        self.assertEqual(threat.area_at(first, 400, "potential")["range"], 6)
        self.assertIsNone(threat.contains(invalid, (10, 10), 400, "potential"))
        self.assertIsNone(threat.contains(first, (float("inf"), 0), 400, "potential"))
        for cat, build in [(Catalog(stats={"range": 6}), BUILD), (Catalog(), 175278), (None, BUILD)]:
            result = threat.build(orders, BASES, cat, TABLE, game_build=build)
            self.assertEqual(threat.area_at(result["sites"][0], 400, "potential")["status"], "unknown")
        cross = threat.build(orders, BASES, Catalog(), TABLE, game_build=175278, allow_cross_build=True)
        self.assertTrue(cross["cross_build"])
        self.assertEqual(threat.area_at(cross["sites"][0], 400, "potential")["status"], "ok")


class ExposureAndTerritoryTests(unittest.TestCase):
    def test_group_overlap_alternatives_military_distances_and_comparison(self):
        _, phase = scenario([order(1, 79, 81), order(2, 79, 82), order(3, 84, 85, player=2),
                             order(4, 584, 84, player=2), order(5, 12, 83)], partial=True)
        potential = phase["exposure"]["potential"]
        side = potential["players"][2]
        self.assertEqual(side["deposits"][0]["coverage"][0], dict(instance_id=1, areas=2))
        self.assertEqual(side["alternatives"]["gold"]["count"], 1)
        self.assertGreater(side["alternatives"]["gold"]["deposits"][0]["base_distance"], 0)
        self.assertEqual(side["expansions"][0]["areas"], [1, 2])
        self.assertEqual(potential["military_distances"][0]["orders"], [dict(seq=5, distance=1)])
        herdable = next(g for g in potential["sites"][0]["groups"] if g["type"] == "herdable")
        self.assertEqual(herdable["reliability"], "incomplete")
        self.assertEqual(herdable["proportion"], 0)
        comparison = exposure.compare(phase["threat"]["sites"][0], [(84, 10), (10, 10)], phase["index"], 1000)
        self.assertEqual(comparison["interpretation"], "hypothetical_positions")
        self.assertIn("gold", {r["type"] for r in comparison["options"][0]["coverage"]})
        self.assertNotIn("gold", {r["type"] for r in comparison["options"][1]["coverage"]})
        _, unknown = scenario([order(1, 79, 40)], objects=None)
        self.assertEqual(unknown["exposure"]["potential"]["status"], "unknown")

    def test_order_instant_and_single_link_concentrations(self):
        _, phase = scenario([order(1, 12, 65), order(2, 79, 74), order(3, 82, 83),
                             order(4, 70, 66, player=2), order(5, 584, 50, player=2),
                             order(9, 70, 84, player=2, t=1500)])
        result = phase["territory"]
        self.assertEqual(result["neutral_expansions"], [5])
        self.assertIn(3, result["disagreements"])
        self.assertEqual(result["concentrations"][1][0]["seqs"], [1, 2, 3])
        self.assertNotIn(9, {r["seq"] for r in result["zones"]})


class HypothesisTests(unittest.TestCase):
    def test_each_hypothesis_in_each_state(self):
        safe_orders = [order(1, 70, 10), order(2, 70, 90, player=2)]
        _, negative = scenario(safe_orders)
        _, unknown = scenario(safe_orders, bases={}, objects=None, catalog=None)
        cases = dict(
            tower_rush=(1, [order(3, 79, 81)]),
            defensive_towers=(1, [order(3, 68, 11), order(4, 79, 12)]),
            forward_castle=(1, [order(3, 82, 80)]),
            castle_drop=(1, [order(3, 82, 86)]),
            gold_pressure=(2, [order(3, 79, 81)]),
            stone_pressure=(2, [order(3, 79, 81)]),
            exposed_expansion=(2, [order(3, 584, 50, player=2)]),
            forward_military=(1, [order(3, 12, 81), order(4, 4, kind="unit", military=True)]),
        )
        for name, (p, extra) in cases.items():
            with self.subTest(hypothesis=name):
                _, positive = scenario(safe_orders + extra)
                for expected, result in (("compatible", positive), ("unknown", unknown), ("not_observed", negative)):
                    actual = result["strategy"]["hypotheses"][p][name]
                    self.assertEqual(actual["status"], expected)
                    self.assertEqual(actual["interpretation"], "hypothesis")
                    self.assertEqual(bool(actual["seqs"]), expected == "compatible")

    def test_timing_tech_resource_entry_wall_response_and_defensive_counterevidence(self):
        builds = [order(1, 68, 11), order(2, 79, 12), order(3, 79, 77), order(4, 199, kind="tech"),
                  order(5, 72, 81, y=20, end=(84, 10), player=2, kind="wall"),
                  order(6, 12, 44, player=2), order(7, 584, 83, player=2)]
        _, phase = scenario(builds)
        timeline = phase["strategy"]["timeline"]
        for level, expected in (("nominal", 0), ("potential", 1)):
            site = next(s for s in phase["exposure"][level]["sites"] if s["seq"] == 3)
            deposit = next(r for r in site["groups"] if r["id"] == "gold:1")
            self.assertEqual(deposit["within"], expected)
            self.assertEqual(deposit["min_distance"], 7)
        self.assertTrue(any(r["kind"] == "initial_resource_enters_area" and r["seq"] == 4
                            and r["type"] == "gold" for r in timeline))
        self.assertTrue(any(r["kind"] == "subsequent_rival_order" and r["seq"] == 5 and r["after_seq"] == 4
                            for r in timeline))
        self.assertFalse(any(r["kind"] == "subsequent_rival_order" and r["seq"] == 6 for r in timeline))
        self.assertTrue(any(r["kind"] == "new_economic_order_in_area" and r["seq"] == 7 for r in timeline))
        _, defensive = scenario(builds[:2])
        rush = defensive["strategy"]["hypotheses"][1]["tower_rush"]
        self.assertEqual(rush["status"], "not_observed")
        self.assertEqual(rush["evidence_against"][0]["seqs"], [2, 1])
        _, after_castle = scenario([order(1, 102, kind="tech"), order(2, 79, 81)])
        self.assertEqual(after_castle["strategy"]["hypotheses"][1]["tower_rush"]["status"], "not_observed")

    def test_missing_range_and_resources_on_home_or_forward_candidates(self):
        _, phase = scenario([order(1, 79, 54), order(2, 82, 82)], catalog=None, objects=None)
        p = phase["strategy"]["hypotheses"]
        self.assertEqual(p[1]["tower_rush"]["status"], "unknown")
        self.assertEqual(p[1]["forward_castle"]["status"], "compatible")
        self.assertEqual(p[1]["castle_drop"]["status"], "unknown")
        self.assertEqual(p[2]["gold_pressure"]["status"], "unknown")

    def test_tower_rush_potential_branch_respects_same_time_castle_click(self):
        tower = order(2, 79, 57)
        eco = order(1, 584, 64, player=2)
        tech = order(4, 199, kind="tech", t=400)
        deposits = [obj(8, "gold", 64)]
        _, before = scenario([eco, tower, tech, order(5, 102, kind="tech", t=400)], objects=deposits)
        _, after = scenario([eco, tower, tech, order(3, 102, kind="tech", t=400)], objects=deposits)
        a = before["strategy"]["hypotheses"][1]["tower_rush"]
        b = after["strategy"]["hypotheses"][1]["tower_rush"]
        self.assertEqual(a["status"], "compatible")
        self.assertEqual(a["seqs"], [1, 2, 4])
        self.assertEqual(b["status"], "not_observed")


class ViewAndValidatorTests(unittest.TestCase):
    def test_json_escape_aliases_and_no_terrain(self):
        report, phase = scenario([order(1, 79, 80)], catalog=None)
        model = spatial_view.build(report, phase, None, label_building=spatial_report._building, t_ms=1000)
        self.assertIsNone(model["terrain"])
        self.assertEqual(model["players"][0]["player"], "J1")
        text = spatial_view.render_html(model)
        self.assertNotIn("PRIVATE_MARKER", text)
        self.assertNotIn("PROFILE_MARKER", text)
        self.assertNotIn("</script><script>probe", text)
        self.assertNotRegex(text, r'<(?:script|link|img)[^>]+(?:src|href)="')
        match = re.search(r'id="spatial-model">(.*?)</script>', text)
        assert match is not None
        self.assertIn(r"\u003c/script", match[1])
        self.assertEqual(json.loads(match[1])["players"][0]["civ"], report["players"][0]["civ"])
        self.assertLess(len(text.encode("utf8")), 5_000_000)

    def test_html_cli_uses_phase3_without_a_catalog(self):
        replay = dict(meta=dict(mode="ranked_1v1", usable=True, end_confirmed=True, duration_ms=1000),
                      players=[dict(number=1, civ="Example"), dict(number=2)],
                      events=[dict(seq=1, t_ms=100, player=1, action="BUILD", p=dict(building_id=79, x=80, y=10))])
        header = dict(status="ok", reason=None, validation="test", positions=BASES, save_version=67.2)
        extracted = dict(status="unavailable", reason="test", validation="test", diagnostics=dict(category_counts={}))
        with TemporaryDirectory() as tmp:
            out = Path(tmp) / "map.html"
            with (patch("sys.argv", ["spatial_report", "synthetic", "--html", str(out)]),
                  patch.object(spatial_report, "parse_replay", return_value=replay),
                  patch.object(spatial_report, "select_catalog", return_value=(None, None)),
                  patch.object(spatial_report.start_positions, "read", return_value=header),
                  patch.object(spatial_report.initial_objects, "read", return_value=extracted),
                  patch.object(terrain, "read", return_value=dict(status="unavailable", reason="test",
                                    dimension=None, terrain=None, elevation=None, validation="unverified")),
                  patch("builtins.print") as printed):
                spatial_report.main()
            html = out.read_text(encoding="utf8")
            self.assertIn('id="spatial-model">{"version":3', html)
            self.assertIn('"catalog_id":null', html)
            self.assertIn(spatial_report.NOTICE, printed.call_args.args[0])

    def test_mounted_gunpowder_units_count_as_military(self):
        catalog = SimpleNamespace(data={"objects": {"771": {"class": 23}, "17": {"class": 2}}})
        queue = [dict(seq=i, t_ms=i, player=1, unit_id=ident, unit=name, category="other")
                 for i, (ident, name) in enumerate(((771, "Unidad"), (17, "Barco")))]
        with patch.object(spatial_report, "orders", return_value=(queue, [], [])):
            rows = spatial_report.phase_orders(dict(events=[]), catalog)
        self.assertEqual([row["military"] for row in rows], [True, None])

    def test_replaced_town_center_counts_once(self):
        def row(ident, master, window):
            return {"sage:windowId": window, "sage:modelType": "BuildingEntity", "id": ident, "masterId": master,
                    "ownerId": 1, "worldX": 40, "worldY": 12, "built": True}
        found = sage.reference_fortifications([row(1, 621, 3), row(2, 109, 4), row(3, 618, 4)], BASES)
        self.assertEqual([(e["family"], e["window"], e["built"]) for e in found], [("town_center", 3, True)])

    def test_validator_threshold_inputs_and_no_initial_tc_matches(self):
        land = dict(dimension=2, status="ok", reason=None, terrain=[1, 2, 3, 4], elevation=[0, 1, 0, 1])
        tiles = [dict(x=i % 2, y=i // 2, terrainType=i + 1, elevationLevel=i % 2) for i in reversed(range(4))]
        result = sage.terrain_comparison(land, tiles, 2)
        self.assertEqual(result["terrain"]["rate"], 1)
        self.assertEqual(result["elevation"]["rate"], 1)
        _, phase = scenario([order(1, 79, 82), order(2, 109, 90, player=2)])
        entities = [dict(player=1, family="tower", point=(82.5, 10), initial=False, built=True),
                    dict(player=2, family="town_center", point=(90, 10), initial=True, built=True)]
        compared = sage.placement_comparison(phase["threat"]["sites"], entities, phase["index"], 1000)
        self.assertEqual(compared["fortifications"]["coverage"], 1)
        self.assertEqual(compared["completed"], 1)
        self.assertEqual(compared["initial_town_centers"], 1)
        self.assertEqual(compared["geometry"]["potential"]["jaccard"], 1)
        verdict = sage._phase_verdict([dict(terrain=result, placements=compared, analysis_seconds=0.1)] * 9)
        self.assertEqual(verdict["terrain"], "pass")
        self.assertEqual(verdict["jaccard"]["potential"], "pass")


if __name__ == "__main__":
    unittest.main()
