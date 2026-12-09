"""Pruebas de la capa de presentación (Alpha 0.2) con resultados SINTÉTICOS: no usan grabaciones ni datos privados."""
import os, shutil, tempfile, unittest
from pathlib import Path
from rtslab.storage import results as S
from rtslab.ui import data as D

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
    def test_age_order_is_chronological_not_alphabetical(self):
        ar = D.age_rows(synth()); self.assertEqual(list(ar.edad.unique()), ["Feudal Age", "Castle Age"])  # alfabético sería Castle primero

    def test_negative_wait_flagged_and_raw_value_kept(self):
        ar = D.age_rows(synth()); neg = ar[ar.inconsistente]
        self.assertEqual(len(neg), 1); self.assertEqual(float(neg.espera_cola_s.iloc[0]), -0.8)

    def test_unreached_age_is_none_not_zero(self):
        f = D.idle_by_age(synth(), 1)  # el jugador 1 no llegó a Castillos
        self.assertTrue(f.set_index("edad").loc["Castle Age", "idle_s"] is None or f.set_index("edad").idle_s.isna()["Castle Age"])
        self.assertEqual(f.set_index("edad").loc["Dark Age", "idle_s"], 10.0)

    def test_villager_grouping_keeps_originals(self):
        b = D.build_rows(synth()); g = D.group_villagers(b)
        vil = lambda x: x[x.Orden.str.startswith(("Aldeanos", "Villager"))]
        self.assertEqual(len(vil(b)), 3); self.assertEqual(len(vil(g)), 2)  # 1000 y 30000 ms se agrupan; 400000 queda aparte
        self.assertIn("1–6", " ".join(g.Orden)); self.assertEqual(len(b), 8)  # el original no se altera

    def test_houses_compact_marks(self):
        b = D.build_rows(synth()); g = D.group_houses(b)
        self.assertEqual(sum(1 for o in g.Orden if o.startswith("Casas")), 2)  # (jugador 1: 2 casas seguidas) + (jugador 2)

    def test_findings_are_descriptive_and_from_data(self):
        txt = " ".join(D.findings(synth()))
        self.assertIn("Feudal: Tú 9:20, Rival 9:00", txt); self.assertIn("no es eAPM", txt)
        for w in ("porque", "debes", "deberías", "recomend"):
            self.assertNotIn(w, txt)

    def test_findings_skip_missing_data(self):
        r = synth(); r["tables"] = {}; r["action_counts"] = []
        self.assertEqual(D.findings(r), [])  # sin datos no se inventa nada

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
                self.assertEqual([v["label"] for v in R.values()][:2], ["Tú", "Jugador 2"])
                self.assertEqual(len({v["color"] for v in R.values()}), len(R))
                self.assertIsNone(D.duo(r)); self.assertEqual(D.findings(r), [])

    def test_confirmed_duel_keeps_previous_behaviour(self):
        r = synth(); self.assertEqual(D.duo(r), (1, 2)); self.assertEqual(D.roles(r)[2]["label"], "Rival")

    def test_eight_distinct_colors_when_me_unknown(self):
        r = synth_team(); r["meta"]["me"] = None
        self.assertEqual(len({v["color"] for v in D.roles(r).values()}), 8)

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
            at.radio(key="nav").set_value(s).run()
            if at.exception: bad[s] = str(at.exception[0].value)[:200]
        return at, bad

    def test_all_sections_render_complete_result(self):
        self.assertEqual(self._run(synth())[1], {})

    def test_all_sections_render_incomplete_result(self):
        r = synth(); r["tables"] = dict(age_ups=r["tables"]["age_ups"]); r["activity"] = []; r["timeline_extra"] = []; r["action_counts"] = []
        self.assertEqual(self._run(r)[1], {})  # sin producción, build order ni idle TC: la UI no debe romperse

    def test_team_game_sections_name_no_rival_or_winner(self):
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, synth_team())
        at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run()
        for s in ["Resumen", "Economía", "Militar", "Build order", "Timeline", "Actividad", "Validación técnica"]:
            at.radio(key="nav").set_value(s).run()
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
        at.radio(key="nav").set_value("Historial").run()
        result_filter = next(m for m in at.multiselect if m.label == "Resultado")
        result_filter.set_value(["desconocido"]).run()
        self.assertEqual(len(at.dataframe[0].value), 1)  # solo la de equipo
        next(m for m in at.multiselect if m.label == "Resultado").set_value([]).run()
        self.assertEqual(len(at.dataframe[0].value), 2)
        next(s for s in at.selectbox if s.label == "Abrir partida").set_value("f" * 16).run()
        next(b for b in at.button if b.label == "Abrir esta partida en el resumen").click().run()
        self.assertFalse(at.exception)
        self.assertEqual((at.radio(key="nav").value, at.selectbox(key="hist").value), ("Resumen", "f" * 16))

    def test_unusable_result_shows_error_not_metrics(self):
        r = synth(status="no_usable", tables={}); r["meta"]["errors"] = ["body: EOF"]
        from streamlit.testing.v1 import AppTest
        S.save(self.tmp, r); at = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "src/rtslab/ui/app.py"), default_timeout=60).run()
        self.assertFalse(at.exception); self.assertTrue(any("no es utilizable" in e.value for e in at.error))


if __name__ == "__main__":
    unittest.main()
