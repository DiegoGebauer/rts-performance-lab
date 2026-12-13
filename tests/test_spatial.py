"""Pruebas del PoC espacial con órdenes, cabeceras y tablas sintéticas."""

import json
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree.ElementTree import fromstring
import zlib

from rtslab.analysis import spatial
from rtslab.ingest import start_positions
from scripts import spatial_report as report
from scripts import validate_spatial_sage as sage

TC = {1: (0, 0), 2: (100, 0)}


def build(seq, building_id, x=None, y=0, player=1, *, t_ms=None):
    return dict(kind="building", id=building_id, player=player, seq=seq, x=x, y=y,
                t_ms=seq * 1000 if t_ms is None else t_ms)


def click(seq, tech, player=1, *, t_ms=None):
    return dict(kind="tech", id=tech, player=player, seq=seq, t_ms=seq * 1000 if t_ms is None else t_ms)


def analyze(rows, tcs=None):
    return spatial.analyze(rows, players=[2, 1], duel=True, town_centers=tcs)


class SpatialTests(unittest.TestCase):
    def test_zones_and_inclusive_boundaries(self):
        orders = [build(i, 12, x) for i, x in enumerate((0, 39, 40, 50, 60, 61, 100))]
        result = analyze(orders, TC)
        self.assertEqual(result, analyze(reversed(orders), TC))
        self.assertEqual([r["zone"] for r in result["rows"]],
                         ["home", "home", "intermediate", "intermediate", "intermediate", "forward", "forward"])
        self.assertEqual([result["rows"][i]["ratio"] for i in (2, 4)], [0.4, 0.6])
        self.assertEqual(result["rows"][2]["label"], "indeterminate")
        self.assertEqual(analyze([build(1, 12, 0)], {1: (0, 0), 2: (0, 0)})["rows"][0]["zone"],
                         "unknown")

    def test_unavailable_and_missing_bases(self):
        order = build(1, 79, 80)
        for players, duel in (([1, 2], False), ([1, 2, 3, 4], True)):
            result = spatial.analyze([order], players=players, duel=duel)
            self.assertEqual((result["status"], result["reason"], result["rows"]), ("unavailable", "not_duel", []))
        self.assertEqual(analyze([click(1, 101), {"kind": "unit"}])["reason"], "no_build_orders")
        result = analyze([order], {1: (0, 0)})
        self.assertEqual((result["status"], result["reason"]), ("ok", "base_unknown"))
        self.assertEqual((result["rows"][0]["zone"], result["rows"][0]["label"]), ("unknown", "indeterminate"))
        self.assertEqual(result["summary"][1]["tower_rush_signal"]["status"], "unknown")

    def test_economy_requires_earlier_order_and_includes_radius(self):
        orders = [build(1, 68, 10), build(2, 79, 20),
                  build(3, 82, 90, t_ms=4000), build(4, 562, 100, player=2, t_ms=4000),
                  build(5, 1665, 90, t_ms=4000), build(6, 50, 91, player=2)]
        result = analyze(orders, TC)
        tower, castle, donjon = [result["rows"][i] for i in (1, 2, 4)]
        self.assertEqual(tower["label"], "defensive")
        self.assertEqual(tower["near_own_economy"], dict(building_id=68, t_ms=1000, seq=1, distance=10))
        self.assertIsNone(castle["near_rival_economy"])
        self.assertEqual(donjon["near_rival_economy"]["seq"], 4)
        self.assertEqual(result["summary"][1]["potential_pressure"], 1)
        self.assertEqual(analyze(orders)["rows"][4]["near_rival_economy"]["seq"], 4)

    def test_signal_repeats_and_castle_window(self):
        orders = [build(1, 79, 80), build(2, 79, 80), click(4, 102), build(5, 12, 90)]
        result = analyze(orders, TC)
        self.assertEqual(result["rows"][1]["repeat_of_seq"], 1)
        self.assertEqual(result["summary"][1]["forward_towers"], 1)
        self.assertEqual(result["summary"][1]["coverage"]["build_orders"], 3)
        self.assertEqual(result["summary"][1]["tower_rush_signal"], dict(status="not_observed", seqs=[]))
        missing = build(0, 234)
        self.assertEqual(analyze(orders + [missing], TC)["summary"][1]["tower_rush_signal"]["status"], "unknown")
        support = build(3, 79, 90, t_ms=4000)
        self.assertEqual(analyze(orders + [missing, support], TC)["summary"][1]["tower_rush_signal"],
                         dict(status="compatible", seqs=[1, 3]))

    def test_coordinate_validation(self):
        values = (None, True, float("inf"), float("nan"), -1, "1")
        orders = [build(i, 79, x) for i, x in enumerate(values)]
        del orders[0]["x"]
        result = analyze(orders, TC)
        self.assertEqual(result["summary"][1]["coverage"],
                         dict(build_orders=6, with_coordinates=0, with_known_zone=0))
        for row in result["rows"]:
            self.assertIsNone(row["x"])
            self.assertIsNone(row["distance_own"])
            self.assertIsNone(row["repeat_of_seq"])
            self.assertEqual(row["label"], "indeterminate")
        json.dumps(result, allow_nan=False)

    def test_last_feudal_click_and_header_priority(self):
        orders = [build(1, 70, 10), build(2, 70, 10), click(3, 101), build(4, 1808, 12, 2),
                  build(5, 2556, 14, 4), build(6, 68, 50, t_ms=7000), click(7, 101), build(8, 68, 60),
                  build(9, 70, 90, player=2), build(10, 562, 93, player=2), build(11, 1734, 97, player=2)]
        result = analyze(orders, TC)
        self.assertEqual(result, analyze(reversed(orders), TC))
        self.assertEqual([r["seq"] for r in result["rows"] if r["used_for_base"]], [1, 4, 5, 9, 10, 11])
        self.assertEqual(result["bases"]["source"], "header")
        base = result["bases"]["players"][1]
        self.assertEqual(base["estimated"], [12, 2])
        self.assertEqual(base["used"], (0, 0))
        self.assertAlmostEqual(base["distance"], 148 ** 0.5)
        fallback = analyze(orders, {1: (0, 0), 2: (100, False)})["bases"]
        self.assertEqual(fallback["source"], "estimated_from_orders")
        self.assertEqual(fallback["players"][1]["used"], [12, 2])
        self.assertFalse(any(r["used_for_base"] for r in analyze(orders[:4])["rows"]))


def object_record(owner, x, y, building_id=71, cls=80):
    return pack("<BBH19xff", cls, owner, building_id, x, y)


def player_record(number):
    empty = b"\x60\x0a\x00\x00"
    return empty + b"\x00" + empty * 3 + pack("<IIii", 2, 0, 0, number)


def header_record(*objects, save=67.2):
    raw = (b"VER TEST" + bytes(4) + pack("<I", round(save * 65536)) + bytes(64)
           + player_record(1) + player_record(2) + b"".join(objects))
    compressor = zlib.compressobj(wbits=-15)
    compressed = compressor.compress(raw) + compressor.flush()
    return pack("<II", len(compressed) + 8, 0) + compressed


class HeaderTests(unittest.TestCase):
    def test_conservative_scan(self):
        one, two = object_record(1, 15, 20.5), object_record(2, 80, 90, building_id=142)
        other = object_record(1, 30, 40, cls=70)
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "synthetic.bin"
            cases = (
                (header_record(one, two, one, other, object_record(3, 20, 50)),
                 "ok", None, "sage_67_2"),
                (header_record(one, two, object_record(1, 15.5, 20.5)),
                 "unavailable", "ambiguous_positions", "sage_67_2"),
                (header_record(one, object_record(2, 1.25, 3), object_record(2, float("nan"), 3)),
                 "unavailable", "missing_positions", "sage_67_2"),
                (header_record(two, other, save=68.9), "unavailable", "missing_positions", "unverified"),
                (b"invalid", "unavailable", "unreadable_header", "unverified"),
            )
            for binary, status, reason, validation in cases:
                with self.subTest(reason=reason, validation=validation):
                    path.write_bytes(binary)
                    result = start_positions.read(path)
                    self.assertEqual((result["status"], result["reason"], result["validation"]),
                                     (status, reason, validation))
                    self.assertEqual(result["positions"], {1: [15, 20.5], 2: [80, 90]} if status == "ok" else {})


class ScriptTests(unittest.TestCase):
    def test_report_outputs_and_estimated_label_change(self):
        replay = dict(meta={"mode": "ranked_1v1", "usable": True}, players=[
            dict(number=1, civ="Teutons", name="PRIVATE_MARKER", profile_id="PROFILE_MARKER"),
            dict(number=2, civ="Spanish"),
        ], events=[
            dict(seq=1, t_ms=62_000, player=1, action="BUILD", p=dict(building_id=79, x=100, y=0)),
            dict(seq=2, t_ms=63_000, player=1, action="BUILD", p=dict(building_id=70, x=1, y=0)),
        ])
        header = dict(status="ok", reason=None, validation="sage_67_2", save_version=67.2, positions=TC)
        data = report.report_data(replay, header)
        with patch.object(report.refdata, "obj", side_effect={79: "Watch Tower", 70: "House"}.get):
            rendered = report.render_text(data)
            all_builds = report.render_text(data, show_all=True)
            svg = report.render_svg(data)
        payload = json.dumps(data, allow_nan=False)
        self.assertEqual(fromstring(svg).tag, "{http://www.w3.org/2000/svg}svg")
        self.assertIn("01:02", svg)
        self.assertIn("Orientación frente al minimapa sin verificar", svg)
        self.assertIn("Jugador 1 · Teutons", rendered)
        self.assertIn("forward / forward", rendered)
        self.assertIn("etiqueta con base estimada indeterminate", rendered)
        self.assertNotIn("House", rendered)
        self.assertIn("House", all_builds)
        for output in (payload, rendered, all_builds, svg):
            self.assertNotIn("PRIVATE_MARKER", output)
            self.assertNotIn("PROFILE_MARKER", output)

    def test_route_guards_without_opening_inputs(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp).resolve() / "repo"
            private = root.joinpath("data", "raw")
            external = root.joinpath("data", "external", "sage")
            with patch.object(sage, "ROOT", root), patch.object(report, "ROOT", root):
                self.assertTrue(sage._private_data(private))
                self.assertFalse(sage._private_data(external))
                with self.assertRaises(ValueError):
                    sage.inside(private, root)
                with self.assertRaises(ValueError):
                    sage.inside(root / "other", external)
                with self.assertRaises(ValueError):
                    report.output_path(root / "outside-data.json")
                self.assertEqual(report.output_path(external / "report.json"), external / "report.json")

    def test_sage_extraction_and_one_to_one_matching(self):
        source = [dict(t, **{"sage:windowId": w}) for w, t in [
            (2, dict(id=1, startX=90, startY=90)), (1, dict(id=1, startX=0, startY=0)),
            (1, dict(id=0, startX=0, startY=0)), (1, dict(id=2, startX=100, startY=0)),
        ]]
        self.assertEqual(sage.sage_positions(source), TC)
        commands = [dict(worldTime=1000, issuer=1, objId=79, location1X=x, location1Y=0,
                         **{"sage:modelType": typ}) for x, typ in [(0.5, "build"), (1.5, "build"), (0, "train")]]
        truth = sage.sage_builds(commands)
        parsed = [build(1, 79, 1), build(2, 79, 0, t_ms=1000), build(3, 79, 1.5)]
        stats = sage.build_coords(parsed, truth)
        self.assertEqual((stats["n"], stats["n_parsed"], stats["matched"], stats["unmatched_parsed"]), (2, 3, 2, 1))
        self.assertEqual(stats, sage.build_coords(list(reversed(parsed)), list(reversed(truth))))

    def test_sage_cuts_thresholds_and_aggregate(self):
        rows = [build(i, 70, x, player=p) for i, (x, p) in enumerate(
            ((0, 1), (1, 1), (2, 1), (100, 2), (101, 2), (102, 2)), 1)]
        rows += [build(7, 79, 90), build(8, 82, 60.5)]
        header = dict(status="ok", reason=None, save_version=67.2, validation="sage_67_2",
                      positions={1: (0.49, 0), 2: (100.5, 0)})
        match = sage.evaluate_match("00001", rows, rows, TC, header, 480_000)
        self.assertEqual(match["header"]["matched"], 1)
        self.assertEqual(match["header"]["failures"], 1)
        self.assertEqual(match["estimator"]["errors"], [1, 1])
        self.assertEqual(match["labels"]["all"]["n"], 8)
        primary = match["labels"]["not_used_for_base"]
        self.assertEqual((primary["n"], primary["agreement"]), (2, 0.5))
        self.assertEqual(primary["confusion"]["forward"], dict(home=0, intermediate=1, forward=1))
        self.assertEqual(match["go_no_go"]["status"], "no_go")
        second = sage.evaluate_match("00002", rows[:-1], rows[:-1], TC, header, 480_000)
        self.assertEqual(second["go_no_go"]["status"], "go")
        aggregate = sage.aggregate([match, second])
        self.assertEqual(aggregate["labels"]["not_used_for_base"]["agreement"], 2 / 3)
        self.assertEqual(aggregate["estimator"]["n"], 4)
        short = sage.evaluate_match("00003", [rows[-1]], [], TC, header, 479_999)
        self.assertEqual(short["labels"]["real_forward"]["unknown_in_home_forward"], 1)
        self.assertEqual(short["estimator"]["n"], 0)
        self.assertEqual(short["go_no_go"]["status"], "inconclusive")
        self.assertEqual(sage.aggregate([])["go_no_go"]["status"], "inconclusive")


if __name__ == "__main__":
    unittest.main()
