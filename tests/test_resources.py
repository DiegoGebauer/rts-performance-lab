"""Contratos sintéticos del extractor, la geometría y la validación."""

from contextlib import redirect_stdout
from io import BytesIO, StringIO
import json
from pathlib import Path
from struct import pack
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile
import zlib

from rtslab.analysis import resources, spatial
from rtslab.ingest import initial_objects
from scripts import spatial_report as report
from scripts import validate_resources_sage as sage
from tests.test_spatial import TC, build, player_record

MARKER = b"\x0b\x00\x03\x00\x00\x00\x02\x00\x00"
END = b"\x00\x0b"
CENTER = {1: (10, 20), 2: (100, 20)}


def item(owner, class_id, object_id, instance_id, x, y=20):
    return pack("<BBH2x4s8xIxff", class_id, owner, object_id, b"\xff" * 4, instance_id, x, y)


def player_block(owner, *first, marker=MARKER, tail=END):
    decorative = item(owner, 20, 77, 200 + owner, 30)
    return marker + b"".join(first) + END + bytes(8) + decorative + END + bytes(8) + decorative + tail


def header(blocks, *, dimensions=(120,), save=67.2):
    raw = b"VER TEST" + bytes(4) + pack("<I", round(save * 65536))
    raw += b"".join(pack("<7I", 2, 1, 3, 0, size, 9, 9) for size in dimensions)
    raw += bytes(16) + player_record(1) + player_record(2) + bytes(16) + b"".join(blocks)
    compressor = zlib.compressobj(wbits=-15)
    compressed = compressor.compress(raw) + compressor.flush()
    return pack("<II", len(compressed) + 8, 0) + compressed


def extract(*, gaia=None, first=None, last=None, **kwargs):
    blocks = (gaia if gaia is not None else player_block(0, item(0, 10, 66, 50, 26),
                                                        item(0, 30, 302, 51, 24)),
              first if first is not None else player_block(1, item(1, 80, 71, 52, 10)),
              last if last is not None else player_block(2, item(2, 80, 142, 53, 100)))
    with TemporaryDirectory() as work:
        path = Path(work) / "header.bin"
        path.write_bytes(header(blocks, **kwargs))
        return initial_objects.read(path)


def obj(instance_id, category, x, y=0, *, object_id=66, owner=0, class_id=10):
    return dict(owner=owner, class_id=class_id, object_id=object_id, instance_id=instance_id,
                x=x, y=y, category=category)


def analyze(rows, resource_map=None, bases=TC):
    return spatial.analyze(rows, players=bases.keys() if len(bases) == 2 else (1, 2),
                           duel=True, town_centers=bases, resources=resource_map)


class ExtractorTests(unittest.TestCase):
    def test_header_objects_and_diagnostics(self):
        result = extract()
        self.assertEqual((result["status"], result["reason"], result["map_size"]), ("ok", None, 120))
        self.assertEqual(result["validation"], "sage_67_2")
        self.assertEqual(initial_objects.town_centers(result["objects"]), CENTER)
        self.assertEqual([o["instance_id"] for o in result["objects"]], [50, 51, 52, 53])
        self.assertEqual(result["diagnostics"]["markers_found"], [0, 1, 2])
        self.assertEqual(result["diagnostics"]["blocks"], {0: [2, 0, 0], 1: [1, 0, 0], 2: [1, 0, 0]})
        self.assertEqual(result["diagnostics"]["category_counts"], {"gold": 1, "town_center": 2, "wood": 1})
        new = extract(save=68.9)
        self.assertEqual((new["status"], new["validation"]), ("ok", "unverified"))

    def test_fail_closed(self):
        second_tc = item(1, 80, 109, 61, 11)
        for case, kwargs in (
            ("missing_map_size", dict(dimensions=())),
            ("ambiguous_map_size", dict(dimensions=(120, 200))),
            ("invalid_object_position", dict(gaia=player_block(0, item(0, 10, 66, 50, 121)))),
            ("invalid_object_position", dict(gaia=player_block(0, item(0, 10, 66, 50, float("nan"))))),
            ("duplicate_instance_id", dict(first=player_block(1, item(1, 80, 71, 50, 10)))),
            ("invalid_town_centers", dict(first=player_block(1, item(1, 70, 83, 52, 10)))),
            ("invalid_town_centers", dict(first=player_block(1, item(1, 80, 71, 52, 10), second_tc))),
            ("missing_gaia_resources", dict(gaia=player_block(0, item(0, 70, 302, 50, 10)))),
            ("missing_object_marker", dict(last=player_block(2, item(2, 80, 71, 53, 100), marker=b""))),
            ("missing_block_end", dict(last=player_block(2, item(2, 80, 71, 53, 100), tail=b""))),
        ):
            with self.subTest(case=case):
                result = extract(**kwargs)
                self.assertEqual((result["status"], result["reason"], result["objects"]), ("unavailable", case, []))
                self.assertIn("blocks", result["diagnostics"])
        self.assertEqual(extract(dimensions=(120, 120))["status"], "ok")
        self.assertEqual(extract(first=player_block(1, item(1, 80, 71, 52, 10), item(1, 80, 109, 61, 10)))["status"],
                         "ok")

    def test_categories_and_bounded_corruption(self):
        for class_id, object_id, kind in (
            (10, 66, "gold"), (10, 102, "stone"), (10, 1059, "berries"), (30, 414, "wood"),
            (70, 305, "herdable"), (70, 2589, "huntable"), (70, 450, "fish"), (70, 285, "relic"),
            (70, 83, "villager"), (80, 109, "town_center"), (30, 412, "unknown"), (70, 302, "unknown"),
            (80, 348, "unknown"), (20, 66, "unknown"), (30, 65500, "unknown"),
        ):
            with self.subTest(object_id=object_id):
                self.assertEqual(initial_objects.category_for(class_id, object_id), kind)
        gaia = player_block(0, item(0, 10, 66, 50, 24), item(0, 30, 412, 51, 24))
        self.assertEqual(extract(gaia=gaia)["diagnostics"]["uncategorized_ids"], 1)
        raw = END + bytes(20) + item(0, 10, 66, 50, 23)
        with self.assertRaisesRegex(ValueError, "missing_block_end"):
            initial_objects._object_block(raw, 0, 0)
        with self.assertRaisesRegex(ValueError, "truncated_object"):
            initial_objects._object_block(item(0, 10, 66, 50, 23)[:13] + END, 0, 0)
        with patch.object(initial_objects, "MAX_OBJECTS_PER_BLOCK", 1):
            self.assertEqual(extract()["reason"], "object_limit")


class GeometryTests(unittest.TestCase):
    def test_linkage_territory_and_camps(self):
        objects = [obj(3, "gold", 65), obj(1, "gold", 59), obj(2, "gold", 62), obj(4, "stone", 65),
                   obj(5, "berries", 60), obj(6, "wood", 80), obj(7, "wood", 82), obj(8, "wood", 84),
                   obj(9, "gold", 15), obj(10, "gold", 52)]
        orders = [build(3, 2556, 64), build(2, 584, 71), build(1, 562, 90), build(4, 68)]
        result = resources.build(objects, TC, orders, players=[2, 1])
        self.assertEqual(result, resources.build(reversed(objects), TC, reversed(orders), players=[1, 2]))
        gold = result["deposits"][0]
        self.assertEqual((gold["x"], gold["count"], gold["territory"]), (62, 3, "b"))
        self.assertEqual(gold["base_distances"], {1: 59, 2: 35})
        self.assertEqual(result["objects"][0]["territory"], "neutral")
        self.assertEqual(result["objects"][0]["evidence"], "reconstructed")
        self.assertEqual(result["objects"][8]["territory"], "a")
        self.assertEqual(result["camps"][0]["deposits"][0]["distance"], 6)
        self.assertEqual([d["type"] for d in result["camps"][1]["deposits"]], ["gold", "stone"])
        self.assertEqual([d["type"] for d in result["camps"][2]["deposits"]], ["gold", "stone", "berries"])
        self.assertIsNone(result["camps"][3]["deposits"])
        no_base = resources.build(objects, {1: TC[1]}, [], players=TC)
        self.assertTrue(all(d["territory"] == "unknown" for d in no_base["deposits"]))
        self.assertEqual(resources.territory({1: 40, 2: 60}, [1, 2]), "neutral")

    def test_large_wood_component(self):
        trees = [obj(i, "wood", i // 45, i % 45) for i in range(2000)]
        result = resources.build(trees, TC, (), players=TC)
        self.assertEqual([d["count"] for d in result["deposits"]], [2000])

    def test_threat_camps_order_and_forward_cluster(self):
        orders = [build(1, 584, 0), build(2, 562, 100, player=2), build(3, 79, 85),
                  build(4, 82, 87), build(5, 79, 85), build(6, 584, 85, player=2),
                  build(7, 142, 80), build(8, 12, 10), build(9, 12, 76)]
        objects = [obj(1, "gold", 85), obj(2, "stone", 90), obj(3, "wood", 75)]
        result = analyze(orders, resources.build(objects, TC, orders, players=TC))
        tower = result["rows"][2]
        self.assertEqual(tower["nearest_own_camp"]["distance"], 85)
        self.assertEqual(tower["nearest_rival_camp"]["seq"], 2)
        self.assertEqual(tower["nearest_deposits"]["stone"]["territory"], "b")
        self.assertEqual([d["type"] for d in tower["near_deposits"]], ["gold", "stone", "wood"])
        self.assertIsNone(tower["range_tiles"])
        self.assertEqual(tower["range_status"], "unknown")
        self.assertIsNotNone(result["rows"][6]["nearest_deposits"])
        summary = result["summary"][1]
        self.assertEqual(summary["near_rival_resources"], {"gold": [3, 4], "stone": [3, 4]})
        self.assertEqual(summary["forward_cluster"], 4)
        self.assertEqual(summary["territorial_pressure"]["seqs"], [3, 4, 9])
        self.assertEqual(summary["territorial_pressure"]["status"], "compatible")
        self.assertEqual(result["summary"][2]["territorial_pressure"]["status"], "not_observed")

    def test_without_resources_and_economy_only_support(self):
        orders = [build(1, 68, 88, player=2), build(2, 79, 82), build(3, 12, 90)]
        legacy = spatial.analyze(orders, players=TC, duel=True, town_centers=TC)
        self.assertEqual(legacy, analyze(orders))
        self.assertEqual([row["zone"] for row in legacy["rows"]], ["home", "forward", "forward"])
        self.assertEqual(legacy["summary"][1]["tower_rush_signal"], dict(status="compatible", seqs=[2, 3]))
        self.assertEqual(legacy["summary"][1]["territorial_pressure"]["status"], "compatible")
        self.assertEqual(analyze(orders[1:])["summary"][1]["territorial_pressure"]["status"], "unknown")
        self.assertEqual(analyze(orders, bases={})["summary"][1]["territorial_pressure"]["status"], "unknown")
        self.assertIsNone(legacy["rows"][1]["nearest_deposits"])
        self.assertIsNone(legacy["summary"][1]["forward_cluster"])


class ReportTests(unittest.TestCase):
    def setUp(self):
        self.extracted = extract()
        self.header = dict(status="ok", reason=None, validation="sage_67_2", save_version=67.2, positions=CENTER)
        self.replay = dict(meta={"mode": "ranked_1v1"}, players=[
            dict(number=1, name="PRIVATE_MARKER", civ="<script>markup</script>"), dict(number=2),
        ], events=[
            dict(seq=1, t_ms=60_000, player=1, action="BUILD", p=dict(building_id=79, x=30, y=20)),
            dict(seq=2, t_ms=60_001, player=1, action="BUILD", p=dict(building_id=82, x=32, y=20)),
        ])

    def test_cutoff_map_html_and_json(self):
        data = report.report_data(self.replay, self.header, self.extracted, until=60_000)
        svg, html = report.render_svg(data), report.render_html(data)
        self.assertIn(svg, html)
        self.assertIn('data-t="60000"', svg)
        self.assertNotIn('data-t="60001"', svg)
        self.assertIn("&lt;script&gt;markup&lt;/script&gt;", html)
        self.assertNotIn("<script>markup</script>", html)
        self.assertNotRegex(html, r"<(?:script|link|img)[^>]+(?:src|href)=")
        self.assertIn('type="range" min="0" max="60"', html)
        self.assertEqual(len(fromstring(svg).findall(".//{*}circle")), 10)  # recursos más leyenda
        rendered = report.render_text(data)
        self.assertIn("Órdenes hasta 01:00", rendered)
        self.assertIn("Más cercanos: oro (26.00, 20.00) a 4.00 casillas, lado J1 · sin piedra", rendered)
        self.assertNotIn("Castle", rendered)
        payload = report.json_data(data)
        self.assertFalse(any(o["category"] == "wood" for o in payload["resources"]["objects"]))
        self.assertFalse(any("members" in d for d in payload["resources"]["deposits"]))
        self.assertEqual(payload["analysis"]["rows"][0]["range_status"], "unknown")
        for output in (rendered, svg, html, json.dumps(payload, allow_nan=False)):
            self.assertNotIn("PRIVATE_MARKER", output)
        before_build = report.report_data(self.replay, self.header, self.extracted, until=0)
        self.assertEqual(len(fromstring(report.render_svg(before_build)).findall("{*}rect")), 3)

    def test_disagreement_fallback_and_diagnose(self):
        disagree = dict(self.header, positions={1: (9, 20), 2: (100, 20)})
        data = report.report_data(self.replay, disagree, self.extracted)
        self.assertTrue(data["tc_mismatch"])
        self.assertIsNone(data["resources"])
        self.assertEqual(data["analysis"]["bases"]["players"][1]["used"], (9, 20))
        self.assertIn("discrepan", report.render_text(data))
        missing = dict(self.header, status="unavailable", positions={})
        data = report.report_data(self.replay, missing, self.extracted)
        self.assertEqual(data["analysis"]["bases"]["players"][1]["used"], (10, 20))
        output = StringIO()
        with (patch("sys.argv", ["report", "unused.bin", "--diagnose"]),
              patch.object(report.start_positions, "read", return_value=missing),
              patch.object(report.initial_objects, "read", return_value=self.extracted),
              patch.object(report, "parse_replay") as parse, redirect_stdout(output)):
            report.main()
        parse.assert_not_called()
        self.assertTrue(all(set(reader) == {"diagnostics", "checks", "reason"}
                            for reader in json.loads(output.getvalue()).values()))


class ValidationTests(unittest.TestCase):
    def test_reference_independent_of_extractor(self):
        def master(group, *attrs):
            return dict(objectGroup=group, attributesHeld=[dict(type=a, amount=5) for a in attrs])

        for cls, mid, data, kind in (
            (10, 1111, master(0, 3), "gold"), (10, 66, master(0, 2), "stone"),
            (10, 59, master(0, 1), "wood"), (10, 0, master(0, 0), "berries"),
            (70, 1, master(58, 0), "herdable"), (70, 2, master(0, 0), "huntable"),
            (70, 3, master(33, 0), "fish"), (10, 4, master(5, 0), "fish"),
            (30, 1, master(42), "relic"), (70, 17, master(4, 0), "villager"),
            (80, 142, {}, "town_center"), (20, 66, master(0, 3), "other"),
        ):
            self.assertEqual(sage.reference_category(cls, mid, data), kind)

    def test_scoring_confusion_coverage_and_geometry(self):
        truth = [obj(i, "gold", 80) for i in range(10)]
        truth += [obj(10, "stone", 20), obj(11, "other", 0)]
        found = [dict(truth[i], x=81) for i in range(9)] + [dict(truth[10], category="gold"),
                                                         obj(55, "wood", 21), obj(55, "wood", 21)]
        extraction = dict(status="ok", objects=found)
        orders = [build(1, 79, 80), build(2, 12, 20), build(3, 82, None)]
        stats = sage.summarize([sage.compare(truth, extraction, orders, TC, one_second=False)])
        gold = stats["categories"]["gold"]
        self.assertEqual((gold["tp"], gold["fp"], gold["fn"]), (9, 1, 1))
        self.assertEqual((gold["precision"], gold["recall"], gold["f1"], gold["position"]["median"]),
                         (0.9, 0.9, 0.9, 1))
        self.assertEqual(stats["verdict"], "no_go")
        self.assertEqual(stats["coverage"], 10 / 11)
        self.assertEqual(stats["confusion"]["gold"]["missing"], 1)
        self.assertEqual(stats["confusion"]["stone"]["gold"], 1)
        self.assertEqual(stats["confusion"]["not_in_reference"]["wood"], 1)
        self.assertEqual(stats["duplicates"]["extracted"], 1)
        self.assertEqual(stats["geometry"]["side_gold"]["b"]["tp"], 9)
        self.assertEqual(stats["geometry"]["near_stone"]["near"]["fn"], 1)
        self.assertEqual(stats["geometry"]["near_gold"]["near"]["n"], 3)
        unavailable = sage.compare(truth, dict(extraction, status="unavailable"), orders, TC, one_second=False)
        self.assertEqual(sage.summarize([unavailable])["categories"]["gold"]["fn"], 10)

    def test_moving_position_gate_and_owner(self):
        truth = [obj(i, "villager", 5, owner=1, object_id=83) for i in range(10)]
        extracted = [dict(o, x=20, owner=2) for o in truth]
        results = []
        for one_second, failures in ((False, ["owner_accuracy"]), (True, ["median_error", "owner_accuracy"])):
            comparison = sage.compare(truth, dict(status="ok", objects=extracted), (), TC, one_second=one_second)
            results.append(comparison)
            stats = sage.summarize([comparison])["categories"]["villager"]
            self.assertEqual(stats["position"]["median"], 15)
            self.assertEqual(stats["verdict"]["failed"], failures)
        aggregate = sage.summarize(results)["categories"]["villager"]
        self.assertEqual((aggregate["position"]["n"], aggregate["eligible_position"]["n"]), (20, 10))

    def test_small_parquet_archive(self):
        try:
            import pyarrow as pa
            import pyarrow.compute as pc
            import pyarrow.parquet as pq
        except ImportError:
            self.skipTest("pyarrow opcional")
        entities = [dict(id=i, masterId=222, ownerId=0, worldX=2, worldY=3, type=10,
                         **{sage.WINDOW: window, sage.CREATION: creation})
                    for i, window, creation in ((1, 2, 0), (2, 1, 5), (3, 1, 0))]
        tables = {
            "entities": entities,
            "masters": [dict(id=222, objectGroup=0, attributesHeld=[dict(type=i, amount=100)]) for i in (3, 2)],
            "players": [dict(id=p, startX=x, startY=y, **{sage.WINDOW: 1}) for p, (x, y) in TC.items()],
        }
        archive = BytesIO()
        with ZipFile(archive, "w") as zipped:
            for name, rows in tables.items():
                table = BytesIO()
                pq.write_table(pa.Table.from_pylist(rows), table, row_group_size=1)
                zipped.writestr(f"{name}.parquet", table.getvalue())
        archive.seek(0)
        objects, bases = sage._read_reference(archive, pq, pc)
        self.assertEqual(bases, TC)
        self.assertEqual([(obj["instance_id"], obj["category"]) for obj in objects], [(3, "gold")])


if __name__ == "__main__":
    unittest.main()
