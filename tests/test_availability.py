"""Disponibilidad y auditoría sobre un árbol sintético."""

import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from rtslab.knowledge.availability import check_catalog, equivalent_units, resolve, unlock_age
from rtslab.knowledge.catalog import Catalog, catalog_bytes, sha256


def availability_catalog() -> Catalog:
    entities = {
        "unit": {"1": {"name": "Copper Guard"}, "2": {"name": "Copper Guard"},
                 "3": {"name": "Copper Guard"}, "4": {"name": "Copper Rider"}},
        "tech": {"10": {"name": "Copper Drills"}, "11": {"name": "Copper Lances"},
                 "12": {"name": "Elm Drills"}, "13": {"name": "Oak Drills"}},
        "building": {"20": {"name": "Copper Hall"}, "21": {"name": "Elm Hall"}},
    }
    rules = {"unit": {"1": {"status": "requires_research"},
                      "4": {"status": "available", "requires": {"kind": "unit", "id": 3}},
                      "3": {"status": "not_available"}},
             "tech": {"12": {"status": "available", "building": 20, "requires": {"kind": "tech", "id": 13}},
                      "13": {"status": "not_available"}},
             "building": {"20": {"status": "not_available"},
                          "21": {"status": "available", "requires": {"kind": "building", "id": 20}}}}
    data = dict(build=123, schema=4, civs={"Aland": {"unit": [1, 4], "tech": [10, 12], "building": [21]}},
                entities=entities, rules={"Aland": rules}, stats={}, objects={}, civ_texts={}, modifiers={},
                upgrade_techs={"1": {"id": 10}, "2": {"id": 10}, "3": {"id": 11}})
    manifest = dict(source="synthetic", commit="a" * 40, schema=4, build=123,
                    catalog_sha256=sha256(catalog_bytes(data)))
    return Catalog(data, manifest, {})


class AvailabilityTests(unittest.TestCase):
    def test_listing_tree_variants_and_unknown(self):
        catalog = availability_catalog()
        self.assertEqual(resolve(catalog, "Aland", "unit", 1).via, "listed")
        self.assertEqual(resolve(catalog, "Aland", "unit", 2).via, "variant")
        self.assertEqual(equivalent_units(catalog, 1), (1, 2))
        self.assertEqual(equivalent_units(catalog, 3), (3,))
        self.assertEqual(resolve(catalog, "Aland", "unit", 3).state, "not_in_tree")
        self.assertIn("not_listed", resolve(catalog, "Aland", "unit", 3).notes)
        self.assertEqual(resolve(catalog, "Aland", "unit", 999).state, "unknown")
        self.assertEqual(resolve(catalog, "Nowhere", "tech", 10).state, "unknown")
        catalog.data["civs"]["Aland"]["unit"].remove(1)
        self.assertEqual(resolve(catalog, "Aland", "unit", 1).via, "tree_status")

    def test_technology_without_rule_and_tree_links(self):
        catalog = availability_catalog()
        availability = resolve(catalog, "Aland", "tech", 10)
        self.assertEqual((availability.state, availability.via), ("available", "unit_upgrade"))
        catalog.data["civs"]["Aland"]["tech"].remove(10)
        self.assertEqual(resolve(catalog, "Aland", "tech", 10).via, "unit_upgrade")
        self.assertEqual(resolve(catalog, "Aland", "tech", 12).state, "available")
        self.assertEqual(resolve(catalog, "Aland", "unit", 4).state, "available")
        self.assertEqual(resolve(catalog, "Aland", "building", 21).state, "available")

    def test_audit_distinguishes_four_forms(self):
        catalog = availability_catalog()
        rows = check_catalog(catalog)
        self.assertEqual([(row.kind, row.item_kind, row.item_id, row.related_id) for row in rows], [
            ("building_unavailable_for_available_item", "tech", 12, 20),
            ("requirement_link_unavailable", "building", 21, 20),
            ("requirement_link_unavailable", "tech", 12, 13),
            ("requirement_link_unavailable", "unit", 4, 3),
            ("tech_without_rule", "tech", 10, None),
            ("variant_upgrade_key", "unit", 2, 10),
        ])
        self.assertEqual((rows[-1].item_name, rows[-1].related_name, rows[-1].count),
                         ("Copper Guard", "Copper Drills", 1))
        self.assertEqual(rows, check_catalog(catalog))

    def test_unlock_age_uses_the_tree_unit_for_the_variant_and_its_upgrade(self):
        catalog = availability_catalog()
        rules = catalog.data["rules"]["Aland"]
        rules["unit"]["1"]["age"] = "Castle Age"
        rules["unit"]["2"] = {"status": "not_available", "age": "Imperial Age"}
        rules["tech"]["12"]["age"] = "Feudal Age"
        self.assertEqual(unlock_age(catalog, "Aland", "tech", 10), "Castle Age")
        self.assertEqual(unlock_age(catalog, "Aland", "unit", 2), "Castle Age")
        self.assertEqual(unlock_age(catalog, "Aland", "tech", 12), "Feudal Age")
        self.assertIsNone(unlock_age(catalog, "Aland", "unit", 3))
        self.assertIsNone(unlock_age(catalog, "Unknown", "tech", 10))
        self.assertIsNone(unlock_age(catalog, "Aland", "tech", 999))
        del rules["unit"]["1"]["age"]
        self.assertIsNone(unlock_age(catalog, "Aland", "tech", 10))

    def test_audit_script_is_deterministic_and_rejects_overwrite(self):
        catalog = availability_catalog()
        script = Path(__file__).resolve().parents[1] / "scripts" / "check_availability.py"
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            (folder / "catalog.json").write_bytes(catalog_bytes(catalog.data))
            (folder / "manifest.json").write_text(json.dumps(catalog.manifest), encoding="utf8")
            outputs = [folder / "report1.json", folder / "report2.json"]
            for output in outputs:
                run = subprocess.run([sys.executable, str(script), str(folder), str(output)],
                                     capture_output=True, text=True)
                self.assertEqual(run.returncode, 0, run.stderr)
            original = outputs[0].read_bytes()
            self.assertEqual(original, outputs[1].read_bytes())
            self.assertEqual(json.loads(original)["counts"]["requirement_link_unavailable"], 3)
            run = subprocess.run([sys.executable, str(script), str(folder), str(outputs[0])],
                                 capture_output=True, text=True)
            self.assertNotEqual(run.returncode, 0)
            self.assertNotIn(tmp, run.stderr)
            self.assertEqual(outputs[0].read_bytes(), original)
