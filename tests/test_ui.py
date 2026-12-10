"""Pruebas de la capa de presentación (Alpha 0.2) con resultados SINTÉTICOS: no usan grabaciones ni datos privados."""
import json
import os, shutil, tempfile, unittest
from pathlib import Path
import private_data as P
from rtslab.storage import results as S
from rtslab.ui import data as D


def setUpModule():
    """Ninguna prueba del módulo (gráficos con iconos, app) lee config.local.toml ni la carpeta de grabaciones."""
    root = Path(tempfile.mkdtemp()); unittest.addModuleCleanup(shutil.rmtree, root, True)
    P.isolate_local_config(root, unittest.addModuleCleanup)


MID = "0123456789abcdef"


def synth(**over) -> dict:
    """Resultado mínimo y coherente: jugador 1 (tú) y 2 (rival), 12 min."""
    meta: dict = dict(me=1, duration_ms=720_000, map_name="Arabia", mode="ranked_1v1", ranked_1v1=True, my_result="win", end_confirmed=True, usable=True,
                parser="mgz==x", header_parser="h", refdata="r", save_version=68.9, game_version_header="VER 9.4", header_validated=True,
                parse_complete=True, mode_source="s", result_source="RESIGN (inferido)", result_reliability="medium", errors=[], winner=1, map_status="ok")
    age = lambda p, a, order, arr, w: dict(player=p, age=a, order_ms=order, effective_start_ms=arr - 130_000, arrival_ms=arr, queue_wait_s=w, implied_speed=1.0)
    vil = lambda p, t, n: dict(player=p, t_ms=t, unit="Villager", unit_id=83, amount=n, category="villager", building_ids=[1], seq=t)
    mil = lambda p, t, u, n: dict(player=p, t_ms=t, unit=u, unit_id=74, amount=n, category="military_or_other", building_ids=[2], seq=t)
    bo = lambda p, t, k, w: dict(player=p, t_ms=t, kind=k, what=w, seq=t, evidence="observed")
    res: dict = dict(match_id=MID, sha256=MID * 4, file="a.aoe2record", size=1, played_at="2026-01-02T10:00:00", analyzed_at="x", app_version="t", status="ok", meta=meta,
               players=[dict(number=1, civ="Franks"), dict(number=2, civ="Mongols")], result_schema=2, calibration=None,
               action_counts=[dict(player=1, action="MOVE", n=240), dict(player=2, action="MOVE", n=120)],
               activity=[dict(player=1, minute=0, n=30), dict(player=1, minute=2, n=10), dict(player=2, minute=1, n=5)],
               timeline_extra=[dict(t_ms=300_000, player=1, action="BUY")],
               tables=dict(age_ups=[age(2, "Castle Age", 500_000, 650_000, -0.8), age(1, "Feudal Age", 400_000, 560_000, 12.0), age(2, "Feudal Age", 380_000, 540_000, 5.0)],
                           production_orders=[vil(1, 1000, 4), vil(1, 30_000, 2), vil(1, 400_000, 3), vil(2, 2000, 5), mil(1, 420_000, "Militia", 3), mil(2, 450_000, "Archer", 2)],
                           research_orders=[dict(player=1, t_ms=430_000, tech="Man-at-Arms", is_age_up=False), dict(player=1, t_ms=100_000, tech="Loom", is_age_up=False)],
                           build_order=[bo(1, 5000, "build", "House"), bo(1, 9000, "build", "House"), bo(1, 60_000, "build", "Mill"), bo(2, 7000, "build", "House"),
                                        bo(1, 1000, "train", "Villager x4 (acum. 4)"), bo(1, 30_000, "train", "Villager x2 (acum. 6)"), bo(1, 400_000, "train", "Villager x3 (acum. 9)"),
                                        bo(1, 400_000, "research", "Feudal Age")],
                           idle_tc=[dict(player=1, age=a, batch_exponent=e, idle_s=s, idle_inner_s=s, idle_tail_s=0.0, n_tcs=1, queue_resync_phantom_s=0.0, evidence="estimated")
                                    for a, s in (("Dark Age", 10.0), ("Feudal Age", 20.0), ("Castle Age", 0.0), ("Imperial Age", 0.0)) for e in (1.0, 0.8)]))
    res.update(over); return res


class Pure(unittest.TestCase):
    def test_age_race_reserves_height_for_rows_and_axes(self):
        from rtslab.ui import charts as C

        for res in (synth(), synth_team()):
            n = len(res["players"])
            with self.subTest(participants=n):
                self.assertGreaterEqual(C.age_race(res).to_dict()["height"], 40 * n + 60)

    def test_age_race_axis_uses_whole_minutes(self):
        from rtslab.ui import charts as C

        spec = C.age_race(synth()).to_dict()
        axes = [layer["encoding"]["x"].get("axis") for layer in spec["layer"] if "axis" in layer["encoding"].get("x", {})]
        self.assertTrue(axes)
        for axis in axes:
            self.assertEqual((axis["format"], axis["tickMinStep"]), ("d", 1))

    def test_amount_text_uses_distinct_buildings_and_keeps_both_readings(self):
        for ids, expected in (([1, 2], "3 o 6"), ([1, 1], "3"), ([1], "3"), ([], "3")):
            with self.subTest(ids=ids):
                self.assertEqual(D.amount_text(*D.order_amounts([dict(amount=3, building_ids=ids)])), expected)
        self.assertEqual(D.order_amounts([dict(amount=3, building_ids=[1, 2]), dict(amount=2)]), (5, 8))

    def test_villager_row_and_group_use_the_same_readings(self):
        r = synth()
        D.production(r, "villager")[0]["building_ids"] = [1, 2]
        self.assertEqual(D.villagers_at_ten(r, [1, 2]), {1: "9 o 13", 2: "5"})
        row = next(row for row in D.face_to_face(r) if row.label.startswith("Aldeanos"))
        self.assertEqual((row.values, row.evidence), (("9 o 13", "5"), "reconstructed"))
        self.assertIn("Aldeanos pedidos ×6 o 10 (acumulado 6;", " ".join(D.group_villagers(D.build_rows(r)).Orden))

    def test_distribution_keeps_players_separate_even_for_the_same_unit(self):
        from rtslab.ui import charts as C
        r = synth()
        one, two = D.production(r, "military")
        one["building_ids"] = [1, 2]
        two["unit"] = one["unit"]
        dist = D.unit_distribution(r)
        self.assertCountEqual(zip(dist.Jugador, dist.Pedidas, dist.Pedidas_por_edificio), [("Tú", 3, 6), ("Rival", 2, 2)])
        spec = C.unit_bars(dist, r).to_dict()
        layers = spec["layer"]
        self.assertEqual([layer["encoding"]["x"]["field"] for layer in layers],
                         ["Pedidas", "Pedidas_por_edificio", "Pedidas_por_edificio"])
        self.assertEqual(layers[1]["encoding"]["x2"]["field"], "Pedidas")
        self.assertEqual([tip["title"] for tip in layers[0]["encoding"]["tooltip"][2:]],
                         ["Lectura total", "Lectura por edificio"])
        self.assertEqual(layers[1]["encoding"]["color"]["legend"]["symbolOpacity"], 1)
        quantity = layers[2]["encoding"]["text"]["field"]
        rows = spec["datasets"][spec["data"]["name"]]
        self.assertCountEqual([(row["Jugador"], row[quantity]) for row in rows], [("Tú", "3 o 6"), ("Rival", "2")])

    def test_military_bars_sort_by_largest_individual_reading(self):
        from rtslab.ui import charts as C
        r = synth()
        one, two = D.production(r, "military")
        one["building_ids"] = [1, 2]  # Militia: 3 o 6
        two["amount"] = 4  # Archer: 4 cada uno, sumar ambos invertiría el orden
        r["tables"]["production_orders"].append(dict(two, player=1))
        spec = C.unit_bars(D.unit_distribution(r), r).to_dict()
        self.assertEqual(spec["layer"][0]["encoding"]["y"]["scale"]["domain"], ["Militia", "Archer"])

    def test_accumulated_chart_draws_alternative_only_when_amounts_differ(self):
        from rtslab.ui import charts as C
        r = synth()
        rows = D.production(r, "military")
        self.assertNotIn("layer", C.steps(D.cum_orders(rows, r), r, "unidades").to_dict())
        rows[0]["building_ids"] = [1, 2]
        df = D.cum_orders(rows, r)
        last = df.drop_duplicates(subset="Jugador", keep="last")
        self.assertCountEqual(zip(last.Jugador, last.acumulado, last.acumulado_por_edificio), [("Tú", 3, 6), ("Rival", 2, 2)])
        layers = C.steps(df, r, "unidades").to_dict()["layer"]
        self.assertNotIn("strokeDash", layers[0]["mark"])
        self.assertIn("strokeDash", layers[1]["mark"])
        homes = D.cum_orders(D.houses(r), r, amount=None)
        self.assertNotIn("acumulado_por_edificio", homes.columns)
        self.assertEqual(homes.groupby("Jugador").acumulado.last().to_dict(), {"Tú": 2, "Rival": 1})

    def test_idle_comparability_checks_every_row_and_requires_both_counters(self):
        r = synth()
        rows = r["tables"]["idle_tc"]
        rows.extend(dict(row, player=2) for row in rows[:])
        self.assertFalse(D.idle_comparable(r, [1, 2]))
        for row in rows:
            row.update(multi_target_orders=0, unknown_tc_orders=0)
        self.assertTrue(D.idle_comparable(r, [1, 2]))
        self.assertFalse(D.idle_comparable(r, [1, 3]))
        for key in ("multi_target_orders", "unknown_tc_orders"):
            with self.subTest(key=key):
                rows[-1][key] = 1
                self.assertFalse(D.idle_comparable(r, [1, 2]))
                del rows[-1][key]
                self.assertFalse(D.idle_comparable(r, [1, 2]))
                rows[-1][key] = 0

    def test_activity_stops_before_the_partial_last_minute(self):
        r = synth()
        r["meta"]["duration_ms"] = 750_000
        r["activity"].append(dict(player=1, minute=12, n=99))
        activity = D.activity(r)
        assert activity is not None
        self.assertEqual(list(activity.minuto.unique()), list(range(12)))
        self.assertNotIn(99, activity.comandos.to_list())

    def test_age_order_is_chronological_not_alphabetical(self):
        ar = D.age_rows(synth()); self.assertEqual(list(ar.edad.unique()), ["Feudal Age", "Castle Age"])  # alfabético sería Castle primero

    def test_negative_wait_flagged_and_raw_value_kept(self):
        ar = D.age_rows(synth()); neg = ar[ar.inconsistente]
        self.assertEqual(len(neg), 1); self.assertEqual(float(neg.espera_cola_s.iloc[0]), -0.8)

    def test_unreached_age_is_none_not_zero(self):
        f = D.idle_by_age(synth(), 1)  # el jugador 1 no llegó a Castillos
        self.assertTrue(f.set_index("edad").loc["Castle Age", "idle_s"] is None or f.set_index("edad").idle_s.isna()["Castle Age"])
        self.assertEqual(f.set_index("edad").loc["Dark Age", "idle_s"], 10.0)

    def test_idle_chart_marks_only_unreached_imperial_in_the_players_slot(self):
        from rtslab.ui import charts as C
        r = synth()
        ages = r["tables"]["age_ups"]
        ages.extend([dict(ages[0], player=1), dict(ages[0], age="Imperial Age", arrival_ms=700_000)])
        rows = r["tables"]["idle_tc"]
        rows.extend(dict(row, player=2, idle_s=25.0) for row in rows[:])
        frames = {"Tú": D.idle_by_age(r, 1), "Rival": D.idle_by_age(r, 2)}
        spec = C.idle_bars(frames, r).to_dict()
        bars, labels, unreached = spec["layer"]
        for layer in (bars, labels, unreached):
            self.assertEqual(layer["encoding"]["x"]["scale"]["domain"], ["Oscura", "Feudal", "Castillos", "Imperial"])
            self.assertEqual(layer["encoding"]["xOffset"]["scale"]["domain"], ["Tú", "Rival"])
        self.assertEqual(unreached["encoding"]["text"]["value"], "no alcanzada")
        missing = spec["datasets"][unreached["data"]["name"]]
        self.assertEqual([(row["Jugador"], row["Edad"], row["idle_s"]) for row in missing], [("Tú", "Imperial", None)])
        measured = spec["datasets"][bars.get("data", spec["data"])["name"]]
        self.assertEqual([(row["Jugador"], row["idle_s"]) for row in measured if row["Edad"] == "Imperial"],
                         [("Rival", 25.0)])

    def test_villager_grouping_keeps_originals(self):
        b = D.build_rows(synth()); g = D.group_villagers(b)
        vil = lambda x: x[x.Orden.str.startswith(("Aldeanos", "Villager"))]
        self.assertEqual(len(vil(b)), 3); self.assertEqual(len(vil(g)), 2)  # 1000 y 30000 ms se agrupan; 400000 queda aparte
        self.assertIn("Aldeanos pedidos ×6 (acumulado 6; 2 órdenes, hasta 0:30)", " ".join(g.Orden)); self.assertEqual(len(b), 8)  # el original no se altera

    def test_houses_compact_marks(self):
        b = D.build_rows(synth()); g = D.group_houses(b)
        self.assertEqual(sum(1 for o in g.Orden if o.startswith("Casas")), 2)  # (jugador 1: 2 casas seguidas) + (jugador 2)

    def test_face_to_face_reports_times_and_amounts_without_causes(self):
        r = synth()
        D.production(r, "military")[0]["building_ids"] = [1, 2]
        rows = {row.label: row for row in D.face_to_face(r)}
        self.assertEqual(rows["Llegada a Feudal"].values, ("9:20", "9:00 · 20 s antes"))
        self.assertEqual(rows["Llegada a Castillos"].values, ("no alcanzada", "10:50"))
        self.assertEqual(rows["Primera orden militar"].values, ("7:00 · 30 s antes", "7:30"))
        self.assertEqual(rows["Unidades militares pedidas"].values, ("3 o 6", "2"))
        self.assertEqual(rows["Unidades militares pedidas"].evidence, "reconstructed")
        self.assertEqual(rows["Casas ordenadas"].evidence, "observed")
        self.assertIn("Comandos/min (no es eAPM)", rows)
        self.assertNotIn("Llegada a Imperial", rows)
        text = str(rows)
        for bad in ("Idle TC", "porque", "debes", "deberías", "recomend"):
            self.assertNotIn(bad, text)
        r["meta"]["duration_ms"] = 599_999
        self.assertFalse(any(row.label.startswith("Aldeanos") for row in D.face_to_face(r)))
        r["tables"] = {}
        r["action_counts"] = []
        self.assertEqual(D.face_to_face(r), [])

    def test_face_to_face_rounds_time_differences_to_whole_seconds(self):
        for diff_ms, expected in ((62_350, "9:00 · 62 s antes"), (620, "9:00 · 1 s antes"), (499, "9:00")):
            with self.subTest(diff_ms=diff_ms):
                res = synth()
                next(row for row in res["tables"]["age_ups"] if row["player"] == 1)["arrival_ms"] = 540_000 + diff_ms
                feudal = next(row for row in D.face_to_face(res) if row.label == "Llegada a Feudal")
                self.assertEqual(feudal.values[1], expected)

    def test_match_label_uses_civs_in_own_first_order_and_only_inferred_duel_result(self):
        r = synth(played_at="2026-12-05T21:14:00")
        r["meta"].update(duration_ms=2_050_000, me=2)
        r["players"][1]["civ"] = "Britons"
        self.assertEqual(D.match_label(r), "Britons vs Franks · Arabia · 34:10 · Victoria (inf.) · 05 dic 21:14")
        r["meta"]["my_result"] = None
        self.assertEqual(D.match_label(r), "Britons vs Franks · Arabia · 34:10 · 05 dic 21:14")
        r["status"] = "no_usable"
        self.assertTrue(D.match_label(r).endswith("Partida no utilizable"))

    def test_team_match_label_drops_duel_fields(self):
        r = synth_team(played_at="2026-12-03T20:02:00")
        r["meta"].update(my_result="win", map_name="Black Forest", duration_ms=3_150_000)
        label = D.match_label(r)
        self.assertEqual(label, "8 jugadores · Tú: Franks · Black Forest · 52:30 · 03 dic 20:02")
        for bad in ("vs", "Rival", "Victoria", "Derrota"):
            self.assertNotIn(bad, label)

    def test_identical_match_labels_remain_distinct_options(self):
        label = D.match_label(synth())
        self.assertEqual(D.distinct_labels({"a": label, "b": label, "c": "Arena"}),
                         {"a": f"{label} · 1 de 2", "b": f"{label} · 2 de 2", "c": "Arena"})

    def test_html_tables_escape_cell_content(self):
        import pandas as pd
        from rtslab.ui.render_helpers import build_table, metric_table
        row = D.MetricRow("<métrica>", "observed", None, ("<valor>",))
        face = metric_table(["<participante>"], [row], [""])
        self.assertIn("&lt;métrica&gt;", face)
        self.assertIn("&lt;valor&gt;", face)
        self.assertIn("&lt;participante&gt;", face)
        build = build_table(pd.DataFrame([("0:02", "Construcción", "<orden>")]), [None])
        self.assertNotIn("<orden>", build)
        self.assertIn("&lt;orden&gt;", build)

    def test_activity_fills_empty_minutes_and_none_for_old_schema(self):
        a = D.activity(synth()); self.assertEqual(int(a[(a.Jugador == "Tú") & (a.minuto == 1)].comandos.iloc[0]), 0)
        self.assertIsNone(D.activity(synth(activity=[])))

    def test_military_tech_split(self):
        mil, other = D.military_techs(synth()); self.assertEqual([r["tech"] for r in mil], ["Man-at-Arms"]); self.assertEqual([r["tech"] for r in other], ["Loom"])

    def test_unknown_me_uses_neutral_labels(self):
        r = synth(); r["meta"]["me"] = None; R = D.roles(r)
        self.assertEqual(sorted(v["label"] for v in R.values()), ["Jugador 1", "Jugador 2"]); self.assertFalse(any(v["is_me"] for v in R.values()))


CIVS = ["Franks", "Mongols", "Britons", "Aztecs", "Goths", "Persians", "Huns", "Celts"]


def synth_team(n=8, mode="ranked_team", **over):
    """Misma partida sintética con n participantes y sin duelo confirmado."""
    r = synth(**over)
    r["meta"].update(mode=mode, ranked_1v1=False if mode == "ranked_team" else None, my_result=None, winner=None)
    r["players"] = [dict(number=i + 1, civ=CIVS[i], rating_postgame=None, rank_postgame=None) for i in range(n)]
    r["result_schema"] = over.get("result_schema", 3)
    return r


class NoDuel(unittest.TestCase):
    def test_no_rival_ally_or_pairing_without_confirmed_duel(self):
        for r in (synth_team(), synth_team(2, "desconocido"), synth_team(4, "desconocido")):
            with self.subTest(n=len(r["players"]), mode=r["meta"]["mode"]):
                R = D.roles(r)
                self.assertEqual([v["label"] for v in R.values()][:2], ["Tú", "Mongols (J2)"])
                self.assertEqual(len({v["color"] for v in R.values()}), len(R))
                self.assertIsNone(D.duo(r)); self.assertEqual(D.face_to_face(r), [])

    def test_confirmed_duel_keeps_previous_behaviour(self):
        r = synth(); self.assertEqual(D.duo(r), (1, 2)); self.assertEqual(D.roles(r)[2]["label"], "Rival")

    def test_eight_distinct_colors_when_me_unknown(self):
        r = synth_team(); r["meta"]["me"] = None
        self.assertEqual(len({v["color"] for v in D.roles(r).values()}), 8)
        from rtslab.ui import theme as T
        self.assertTrue(set(D.OTHERS).isdisjoint({D.RIVAL, T.GOLD}))
        r["players"][4]["civ"] = None
        self.assertEqual(D.roles(r)[5]["label"], "J5")

    def test_old_result_view_drops_unsupported_claims_without_rewriting_file(self):
        with tempfile.TemporaryDirectory() as d:
            old = synth_team(2, "desconocido", result_schema=2)
            old["meta"].update(winner=1, my_result="win", result_source="RESIGN (inferido)")
            old["players"][0].update(rating_postgame=1500, rank_postgame=9)
            S.save(d, old); f = next(Path(d).rglob("*.json")); before = f.read_bytes()
            r = S.load(d, MID) or {}
            self.assertEqual((r["meta"]["winner"], r["meta"]["my_result"], r["players"][0]["rating_postgame"]), (None, None, None))
            self.assertIsNone(S.history(d)[0]["my_result"]); self.assertEqual(f.read_bytes(), before)
            S.save(d, synth()); self.assertEqual((S.load(d, MID) or {})["meta"]["my_result"], "win")  # 1v1 ranked intacto

    def test_history_keeps_team_games_without_rival(self):
        with tempfile.TemporaryDirectory() as d:
            S.save(d, synth_team()); h = D.history_frame(d).iloc[0]
            self.assertEqual((h["Jugadores"], h["Tu civ"], h["Civ rival"], h["Resultado"]), (8, "Franks", "—", "desconocido"))


class App(unittest.TestCase):
    """Recorre todas las secciones con AppTest sobre datos sintéticos, completos e incompletos."""
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, self.tmp, True)
        self._old = os.environ.get("RTSLAB_DATA_DIR"); os.environ["RTSLAB_DATA_DIR"] = str(self.tmp)
        self.addCleanup(lambda: os.environ.pop("RTSLAB_DATA_DIR") if self._old is None else os.environ.__setitem__("RTSLAB_DATA_DIR", self._old))

    def _run(self, res):
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, res)
        app = str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")
        at = AppTest.from_file(app, default_timeout=60).run(); bad = {}
        for s in ["Resumen", "Economía", "Militar", "Build order", "Timeline", "Actividad", "Historial", "Validación técnica"]:
            at.segmented_control(key="nav").set_value(s).run()
            if at.exception: bad[s] = str(at.exception[0].value)[:200]
        return at, bad

    def test_idle_selector_shows_exactly_the_selected_participant(self):
        from streamlit.testing.v1 import AppTest
        r = synth()
        rows = r["tables"]["idle_tc"]
        rows.extend(dict(row, player=2, n_tcs=2) for row in rows[:])
        for row in rows:
            row.update(multi_target_orders=int(row["player"] == 2), unknown_tc_orders=0)
        S.save(self.tmp, r)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        at.segmented_control(key="nav").set_value("Economía").run()
        self.assertEqual(at.segmented_control[1].options, ["Tú", "Rival"])
        self.assertEqual(at.segmented_control[1].value, 1)
        for player, label, n_tcs in ((1, "Tú", 1), (2, "Rival", 2)):
            at.segmented_control[1].set_value(player).run()
            self.assertFalse(at.exception)
            spec = json.loads(at.get("vega_lite_chart")[-1].proto.spec)
            self.assertEqual(spec["layer"][0]["encoding"]["color"]["scale"]["domain"], [label])
            self.assertEqual(spec["layer"][1]["encoding"]["text"]["field"], "idle_s")
            self.assertEqual([c.value for c in at.caption if "TC-segundos" in c.value],
                             [f"{label}: TC-segundos, suma de {n_tcs} TC"])
            self.assertTrue(any(c.value.startswith(f"Idle TC acumulado en edades con estimación · {label}:")
                                for c in at.caption))
            self.assertEqual(len(at.dataframe), 1)  # solo Mercado
        self.assertTrue(any("órdenes dirigidas a varios TC" in c.value for c in at.caption))
        at.segmented_control(key="nav").set_value("Validación técnica").run()
        idle = next(t.value for t in at.dataframe if "multi_target_orders" in t.value.columns)
        self.assertEqual(len(idle), len(rows))
        self.assertEqual(set(idle.Jugador), {"Tú", "Rival"})

        for row in rows:
            row["multi_target_orders"] = 0
        S.save(self.tmp, r)
        at.segmented_control(key="nav").set_value("Economía").run()
        self.assertEqual(len(at.segmented_control), 2)
        self.assertTrue(any("distinto número de TC" in c.value for c in at.caption))

        for row in rows:
            row["n_tcs"] = 1
        S.save(self.tmp, r)
        at.run()
        self.assertEqual(len(at.segmented_control), 1)  # navegación
        self.assertTrue(any("El mismo número de TC no implica el mismo tiempo operativo" in c.value for c in at.caption))
        self.assertFalse(any("Idle TC acumulado" in c.value for c in at.caption))
        spec = json.loads(at.get("vega_lite_chart")[-1].proto.spec)
        self.assertEqual(spec["layer"][0]["encoding"]["color"]["scale"]["domain"], ["Tú", "Rival"])
        self.assertEqual(len(at.dataframe), 1)

        del rows[-1]["n_tcs"]
        S.save(self.tmp, r)
        at.run()
        self.assertEqual(len(at.segmented_control), 2)
        self.assertTrue(any("falta el número de TC" in c.value for c in at.caption))

    def test_economy_housed_has_no_number_and_market_reports_zero_or_unknown(self):
        from streamlit.testing.v1 import AppTest
        r = synth()
        S.save(self.tmp, r)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        at.segmented_control(key="nav").set_value("Economía").run()
        housed = next(m.value for m in at.markdown if "Housed: no disponible" in m.value)
        self.assertNotRegex(housed, r"\d")
        self.assertIn("población ni bloqueos", housed)
        self.assertEqual(at.dataframe[0].value.set_index("Jugador").to_dict("index"),
                         {"Tú": {"Compras": 1, "Ventas": 0}, "Rival": {"Compras": 0, "Ventas": 0}})
        del r["timeline_extra"]
        S.save(self.tmp, r)
        at.run()
        self.assertTrue(any("Mercado desconocido" in c.value for c in at.caption))
        self.assertFalse(at.dataframe)

    def test_view_warnings_and_house_evidence(self):
        from rtslab.ui import theme as T
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, synth())
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        face = next(el.proto.body for el in at.get("html") if "face-table" in el.proto.body and "<table" in el.proto.body)
        self.assertIn(f'Casas ordenadas {T.tag("observed")}', face)
        self.assertTrue(any("TC-segundos, suma de 1 TC" in c.value for c in at.caption))
        self.assertTrue(any("error medio fue de ~34 s por edad" in m.value for m in at.markdown))
        for section, warning in (("Economía", "“No alcanzada” no equivale a 0 s."),
                                 ("Timeline", "son órdenes emitidas, no completadas"),
                                 ("Actividad", "no es eAPM (no distingue los comandos efectivos)")):
            with self.subTest(section=section):
                at.segmented_control(key="nav").set_value(section).run()
                self.assertTrue(any(warning in c.value for c in at.caption))
                if section == "Economía":
                    house_title = next(m.value for m in at.markdown if "Casas ordenadas" in m.value)
                    self.assertIn(T.tag("observed"), house_title)

    def test_player_views_do_not_expose_t_ms(self):
        from streamlit.testing.v1 import AppTest
        r = synth()
        S.save(self.tmp, r)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        for section in ("Resumen", "Economía", "Militar", "Build order", "Timeline", "Actividad", "Historial"):
            with self.subTest(section=section):
                at.segmented_control(key="nav").set_value(section).run()
                self.assertFalse(at.exception)
                for table in at.dataframe:
                    self.assertNotIn("t_ms", table.value.columns)
                self.assertNotIn("t_ms", " ".join(x.value for x in (*at.markdown, *at.caption, *at.header)))
                for chart in at.get("vega_lite_chart"):
                    self.assertNotIn('"t_ms"', chart.proto.spec)
        self.assertIn("t_ms", D.build_rows(r).columns)
        self.assertIn("t_ms", D.timeline_events(r).columns)

    def test_history_chart_filters_duels_and_uses_ascending_dates(self):
        from unittest.mock import patch
        from rtslab.ui import charts as C
        from streamlit.testing.v1 import AppTest
        older = "a" * 16
        team = "b" * 16
        S.save(self.tmp, synth())
        S.save(self.tmp, synth(match_id=older, played_at="2026-01-01T10:00:00"))
        S.save(self.tmp, synth_team(match_id=team, played_at="2025-12-31T10:00:00"))
        no_feudal = synth(match_id="c" * 16, played_at="2025-12-30T10:00:00")
        no_feudal["tables"]["age_ups"] = []
        S.save(self.tmp, no_feudal)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        with patch.object(C, "history_points", wraps=C.history_points) as chart:
            at.segmented_control(key="nav").set_value("Historial").run()
            chart_input = chart.call_args.args[0]
        self.assertFalse(at.exception)
        self.assertEqual(at.dataframe[0].value["Fecha"].tolist(),
                         ["2026-01-02 10:00", "2026-01-01 10:00", "2025-12-31 10:00", "2025-12-30 10:00"])
        self.assertCountEqual(chart_input.match_id, [MID, older])
        spec = json.loads(at.get("vega_lite_chart")[0].proto.spec)
        self.assertEqual(spec["encoding"]["x"]["sort"], "ascending")
        self.assertEqual(spec["encoding"]["y"]["axis"]["format"], ".2~f")
        self.assertEqual(spec["encoding"]["tooltip"][-1]["title"], "Llegada a Feudal (min)")
        self.assertIn("Con 2 partidas no hay base para hablar de tendencia: se muestran los puntos, sin línea ni promedio.",
                      [c.value for c in at.caption])

        for day in range(3, 21):
            S.save(self.tmp, synth(match_id=f"{day:016x}", played_at=f"2026-01-{day:02d}T10:00:00"))
        at.run()
        self.assertIn("Interpreta con cautela: la muestra mezcla mapas y rivales.", [c.value for c in at.caption])

    def test_all_sections_render_complete_result(self):
        self.assertEqual(self._run(synth())[1], {})

    def test_all_sections_render_incomplete_result(self):
        r = synth(); r["tables"] = dict(age_ups=r["tables"]["age_ups"]); r["activity"] = []; r["timeline_extra"] = []; r["action_counts"] = []
        self.assertEqual(self._run(r)[1], {})  # sin producción, build order ni idle TC: la UI no debe romperse

    def test_team_game_sections_name_no_rival_or_winner(self):
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, synth_team())
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run()
        for s in ["Resumen", "Economía", "Militar", "Build order", "Timeline", "Actividad", "Historial", "Validación técnica"]:
            at.segmented_control(key="nav").set_value(s).run()
            self.assertFalse(at.exception, s)
            text = " ".join(str(x.value) for x in (*at.markdown, *at.caption))
            for bad in ('>Rival', "Rival 1", "Victoria", "Derrota", "frente a"):
                self.assertNotIn(bad, text, s)
            if s == "Resumen":
                for civ in CIVS:
                    self.assertIn(civ, text)

    def test_all_sections_render_unranked_two_players(self):
        self.assertEqual(self._run(synth_team(2, "desconocido"))[1], {})

    def test_open_team_game_from_history(self):
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, synth()); S.save(self.tmp, synth_team(match_id="f" * 16, played_at="2026-01-01T10:00:00"))
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run()
        at.segmented_control(key="nav").set_value("Historial").run()
        result_filter = next(m for m in at.multiselect if m.label == "Resultado")
        result_filter.set_value(["desconocido"]).run()
        self.assertEqual(len(at.dataframe[0].value), 1)  # solo la de equipo
        next(m for m in at.multiselect if m.label == "Resultado").set_value([]).run()
        self.assertEqual(len(at.dataframe[0].value), 2)
        next(s for s in at.selectbox if s.label == "Abrir partida").set_value("f" * 16).run()
        next(b for b in at.button if b.label == "Abrir esta partida en el resumen").click().run()
        self.assertFalse(at.exception)
        self.assertEqual((at.segmented_control(key="nav").value, at.selectbox(key="hist").value), ("Resumen", "f" * 16))

    def test_global_team_selection_limits_build_columns_and_survives_navigation(self):
        from streamlit.testing.v1 import AppTest
        r = synth_team()
        S.save(self.tmp, r)
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        key = f"players_{MID}"
        at.segmented_control(key="nav").set_value("Build order").run()

        def columns():
            return [el.proto.id.split("-build-j")[-1] for el in at.get("flex_container")
                    if "-build-j" in el.proto.id]

        self.assertEqual(columns(), ["1"])
        at.pills(key=key).set_value([3, 2, 1, 4]).run()
        self.assertEqual(columns(), ["3", "2", "1"])
        self.assertEqual(at.pills(key=key).value, [3, 2, 1])
        self.assertTrue(any("3 primeros" in c.value for c in at.caption))
        at.segmented_control(key="nav").set_value("Historial").run()
        self.assertFalse(at.pills)
        at.segmented_control(key="nav").set_value("Build order").run()
        self.assertEqual(columns(), ["3", "2", "1"])
        at.pills(key=key).set_value([]).run()
        self.assertEqual(columns(), ["1"])
        self.assertEqual(at.pills(key=key).value, [1])
        build = next(el.proto.body for el in at.get("html") if el.proto.body.startswith('<table class="match-table build-table">'))
        self.assertIn("Aldeanos pedidos", build)
        self.assertNotIn('<th class="icon-cell"', build)
        self.assertFalse(at.exception)

    def test_attribution_is_visible_outside_data_popover_with_local_icons(self):
        from unittest.mock import patch
        from streamlit.testing.v1 import AppTest
        assets = self.tmp / "assets"
        civs = assets / "civs"
        civs.mkdir(parents=True)
        (civs / "franks.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"/>', encoding="utf-8")
        S.save(self.tmp, synth())
        with patch.dict(os.environ, {"RTSLAB_ASSETS_DIR": str(assets)}):
            at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
            hero = next(m.value for m in at.markdown if 'class="hero"' in m.value)
            self.assertIn('src="data:image/svg+xml;base64,', hero)
            for section in at.segmented_control(key="nav").options:
                at.segmented_control(key="nav").set_value(section).run()
                self.assertTrue(any("Sin afiliación" in m.value for m in at.main.markdown if 'class="section-footer"' in m.value))
            at.segmented_control(key="nav").set_value("Historial").run()
            spec = json.loads(at.get("vega_lite_chart")[0].proto.spec)
            self.assertEqual([layer["mark"]["type"] for layer in spec["layer"]], ["point", "image"])

    def test_duel_summary_blocks_are_keyed_and_grid_never_hides_data(self):
        from rtslab.ui import theme as T
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, synth())
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py")).run()
        keys = [block.proto.id.split("-", maxsplit=2)[-1] for block in at.get("flex_container")]
        self.assertTrue({"resumen-grid", "resumen-edades", "resumen-frente", "resumen-idle",
                         "resumen-aldeanos", "resumen-militar", "resumen-casas"}.issubset(keys))
        for key in ("resumen-grid", "economia-grid", "historial-grid", "build-grid"):
            self.assertIn(f".st-key-{key}", T.CSS)
        self.assertNotRegex(T.CSS, r"st-key-[^{{]+{{[^}}]*display:\s*none")
        self.assertNotRegex(T.CSS, r"block-container[^{{]*{{[^}}]*max-width")
        self.assertEqual(at.segmented_control(key="nav").options,
                         ["Resumen", "Militar", "Build order", "Economía", "Timeline", "Actividad", "Historial", "Validación técnica"])

    def test_unusable_result_shows_error_not_metrics(self):
        r = synth(status="no_usable", tables={}); r["meta"]["errors"] = ["body: EOF"]
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, r); at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run()
        self.assertFalse(at.exception); self.assertTrue(any("no es utilizable" in e.value for e in at.error))


class CompletionNotes(unittest.TestCase):
    def test_status_notes_distinguish_all_new_states_and_keep_details(self):
        cases = [
            ("incompleta", "awaiting_end", "Aún no se encontró el postgame.", ["body: preserved"]),
            ("final_no_verificado", "end_unverified", "No se pudo leer el postgame.", ["postgame: preserved"]),
            ("no_usable", "unreadable", "Cabecera inválida.", ["header: preserved"]),
            ("ok", "complete", "El final coincide.", []),
        ]
        notes = []
        for status, state, reason, errors in cases:
            result: dict = {"status": status, "completeness": {"state": state, "reasons": [reason]}, "meta": {"errors": errors}}
            note = D.status_note(result); notes.append(note)
            self.assertTrue(note)
            self.assertIn(reason, note)
            for error in errors:
                self.assertIn(error, note)
        self.assertEqual(len(set(notes)), 4)

    def test_old_result_note_and_match_markers(self):
        old = synth(status="ok")
        old.pop("completeness", None)
        self.assertTrue(D.status_note(old))
        incomplete = synth(status="incompleta")
        unverified = synth(status="final_no_verificado")
        self.assertIn("Grabación incompleta", D.match_label(incomplete))
        self.assertIn("Final no verificado", D.match_label(unverified))

    def test_history_only_contains_ok_and_loads_legacy_schema(self):
        with tempfile.TemporaryDirectory() as d:
            old = synth()
            old.pop("completeness", None)
            old["result_schema"] = 3
            S.save(d, old)
            for status in ("incompleta", "final_no_verificado", "no_usable"):
                S.save(d, synth(match_id=(str(len(status)) * 16)[:16], status=status))
            loaded = S.load(d, MID)
            self.assertIsNotNone(loaded)
            if loaded is not None:
                self.assertEqual(len(loaded["match_id"]), 16)
            self.assertEqual(len(D.history_frame(d)), 1)


if __name__ == "__main__":
    unittest.main()
