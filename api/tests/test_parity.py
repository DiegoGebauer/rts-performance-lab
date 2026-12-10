import unittest
from importlib import import_module
from importlib.util import find_spec

from api.tests.fixtures import synthetic_result
from api.views import project


@unittest.skipUnless(find_spec("pandas"), "Paridad con Streamlit: ejecutar con .venv, que incluye pandas.")
class ParityTests(unittest.TestCase):
    def setUp(self):
        self.lab = import_module("rtslab.ui.data")
        self.res = synthetic_result()
        arrivals = self.lab.arrivals(self.res)
        self.view, self.build = project(self.res, arrivals)
        self.roles = {row["label"]: n for n, row in self.lab.roles(self.res).items()}

    def test_comparison_participants_and_duel(self):
        expected = self.lab.participant_rows(self.res, [1, 2])
        duel = self.lab.face_to_face(self.res)
        self.assertEqual(len(expected), len(self.view["comparison"]))
        self.assertEqual(len(duel), len(expected))
        mmss = import_module("rtslab.validation.manual").mmss
        for actual, raw, head_to_head in zip(self.view["comparison"], expected, duel):
            with self.subTest(key=actual["key"]):
                self.assertEqual((actual["label"], actual["evidence"]), (raw.label, raw.evidence))
                values = []
                for entry, original in zip(actual["values"], raw.values):
                    metric = entry["metric"]
                    if metric["value"] is None:
                        self.assertEqual(metric["evidence"], "unknown")
                        self.assertTrue(metric["note"])
                        values.append(original)
                    elif metric["unit"] == "s":
                        values.append(mmss(metric["value"] * 1000))
                    else:
                        values.append(str(metric["value"]))
                self.assertEqual(tuple(values), raw.values)
                self.assertEqual(tuple(v.split(" · ")[0] for v in head_to_head.values), raw.values)

    def test_accumulation_and_military_distribution(self):
        economy = self.view["economy"]
        military = self.view["military"]
        for projected, orders, amount in (
            (economy["villager_series"], self.lab.production(self.res, "villager"), "amount"),
            (economy["house_series"], self.lab.houses(self.res), None),
            (military["series"], self.lab.production(self.res, "military"), "amount"),
        ):
            expected = self.lab.cum_orders(orders, self.res, amount).to_dict("records")
            self.assertEqual(len(projected["points"]), len(expected))
            for point, ref in zip(projected["points"], expected):
                self.assertEqual((point["player"], point["minute"], point["total"]),
                                 (self.roles[ref["Jugador"]], ref["minuto"], ref["acumulado"]))
                per_building = ref.get("acumulado_por_edificio", point["total"])
                self.assertEqual(point["per_building"], None if per_building == point["total"] else per_building)
        self.assertEqual(
            [(r["player"], r["unit"], r["ordered_total"], r["ordered_per_building"]) for r in military["units"]],
            list(self.lab.unit_distribution(self.res)[
                ["player", "Unidad", "Pedidas", "Pedidas_por_edificio"]].itertuples(index=False, name=None)),
        )
        archers = next(r for r in military["units"] if r["unit"] == "Archer")
        self.assertEqual(archers["first_order_s"], 42.)

    def test_techs_market_and_timeline(self):
        military, other = self.lab.military_techs(self.res)
        self.assertEqual(
            sorted((r["player"], r["t_s"], r["tech"], r["is_military"]) for r in self.view["military"]["techs"]),
            sorted((r["player"], r["t_ms"] / 1000, r["tech"], kind)
                   for rows, kind in [(military, True), (other, False)] for r in rows),
        )
        for row in self.lab.market_orders(self.res).to_dict("records"):
            item = self.view["economy"]["market"][self.roles[row["Jugador"]]]
            self.assertEqual((item["buys"]["value"], item["sells"]["value"]), (row["Compras"], row["Ventas"]))
        expected = self.lab.timeline_events(self.res)
        self.assertEqual(
            [(r["player"], r["t_s"] * 1000, r["kind"], r["what"], r["age"]) for r in self.view["timeline"]],
            list(expected[["player", "t_ms", "tipo", "evento", "edad"]].itertuples(index=False, name=None)),
        )

    def test_activity_and_commands_per_minute(self):
        activity = self.view["activity"]
        expected = self.lab.activity(self.res)
        self.assertEqual(
            [(r["player"], r["minute"], r["commands"]) for r in activity["per_minute"]],
            [(self.roles[r.Jugador], r.minuto, r.comandos) for r in expected.itertuples(index=False)],
        )
        self.assertEqual({n: v["value"] for n, v in activity["commands_per_min"].items()},
                         self.lab.commands_per_min(self.res))
        self.assertEqual([{k: v for k, v in row.items() if k != "evidence"} for row in activity["by_type"]],
                         self.res["action_counts"])

