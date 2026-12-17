"""Pruebas sintéticas de la herramienta de observaciones de Idle TC."""

import csv
import io
import json
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, mock

from rtslab.metrics.metrics import idle_tc
from rtslab.validation.idle_tc_obs import (
    HEADER, aggregate, evaluate, parse_observations, render_aggregate_markdown, render_markdown, summarize,
)
from rtslab.validation.idle_tc_sessions import SESSIONS, render_template
from test_poc import age_row, ageres, vq

from scripts import idle_tc_eval as cli


def event(clock, kind="empty", *, tc="TC1", tag="single", value: str | int = "", note="", step="control"):
    if isinstance(clock, (float, int)):
        seconds, tenths = divmod(round(clock * 10), 10)
        minute, second = divmod(seconds, 60)
        clock = f"{minute}:{second:02d}" + (f".{tenths}" if tenths else "")
    return (step, clock, tc, kind, value, tag, note)


def csv_text(rows, *, session="S1", source="synthetic", role="development", civ="Franks", build="188329"):
    stream = io.StringIO()
    stream.write(f"# session: {session}\n# source: {source}\n# role: {role}\n# civ: {civ}\n# build: {build}\n")
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(HEADER)
    writer.writerows(rows)
    return stream.getvalue()


def analysis(production, research=(), ages=(), *, duration=300, civ="Franks") -> dict:
    totals, gaps = idle_tc(production, research, ages, duration * 1000, 1.0)
    return dict(production_orders=production, research_orders=research, age_ups=ages, idle_tc=totals,
                idle_tc_gaps=gaps, players=[dict(number=1, civ=civ)], meta=dict(duration_ms=duration * 1000))


def truth(script, *, villager_s=25, batch_discount=1.0, cancellations=None, stalls=None, rejected=None):
    """Simula colas con repartos y efectos observados inyectados en cada pedido.

    Cada entrada contiene la orden grabada, las cantidades observadas por TC y la etiqueta del escenario.
    """
    cancellations = cancellations or {}
    stalls = stalls or {}
    rejected = rejected or {}
    rows = []
    pending = {}
    for order, allocation, tag in script:
        time = order["t_ms"] / 1000
        for tc_id, count in allocation.items():
            tc = f"TC{tc_id}"
            key = order["seq"], tc_id
            if tag == "multi_tc":
                rows.append(event(time, "queue", tc=tc, tag=tag, value=count))
            if key in rejected:
                rows.append(event(time, "ignored", tc=tc, tag=tag, value=rejected[key]))
            removed = cancellations.get(key, 0)
            if removed:
                rows.append(event(time + 1, "cancel", tc=tc, tag=tag, value=removed))
            remaining = count - removed
            if remaining == 0:
                continue
            previous = pending.get(tc)
            if previous is not None and previous[0] <= time:
                rows.append(event(previous[0], tc=tc, tag=previous[1]))
            start = max(time, previous[0]) if previous is not None else time
            batch_factor = batch_discount if count > 1 else 1
            end = start + remaining * villager_s * batch_factor
            if key in stalls:
                delay_at, delay_s = stalls[key]
                rows.append(event(start + delay_at, "stall_start", tc=tc, tag=tag, note="housed"))
                rows.append(event(start + delay_at + delay_s, "stall_end", tc=tc, tag=tag, note="housed"))
                end += delay_s
            pending[tc] = end, tag
    rows.extend(event(end, tc=tc, tag=tag) for tc, (end, tag) in pending.items())
    return rows


def scenario(script, *, duration=300, civ="Franks", **parameters):
    rows = truth(script, **parameters)
    engine = analysis([order for order, _, _ in script], duration=duration, civ=civ)
    return evaluate(parse_observations(csv_text(rows, civ=civ)), engine)


class TestObservations(TestCase):
    def test_exact_model_includes_observed_three_tc_allocation(self):
        script = [
            (vq(20_000, seq=1), {1: 1}, "single"),
            (vq(80_000, n=5, seq=2), {1: 5}, "batch"),
            (dict(vq(240_000, n=5, seq=3), building_ids=[1, 2, 3]), {1: 2, 2: 2, 3: 1}, "multi_tc"),
        ]
        report = scenario(script, duration=350)
        self.assertEqual(report["tc_map"], {"TC1": 1, "TC2": 2, "TC3": 3})
        self.assertEqual([r["value"] for r in report["queue_observations"]], [2, 2, 1])
        self.assertEqual(len(report["segments"]), 5)
        self.assertTrue(all(s["start_error_s"] == 0 and s["idle_error_s"] == 0 for s in report["segments"]))
        for tag in ("single", "batch", "multi_tc"):
            self.assertEqual(report["summary"]["by_tag"][tag]["coverage"], 1)
        self.assertIn("No mide la precisión del estimador", render_markdown(report))

    def test_injected_civilization_bonus(self):
        script = [(vq(20_000), {1: 1}, "single"), (vq(70_000, n=5, seq=1), {1: 5}, "batch")]
        report = scenario(script, civ="Persians", villager_s=22)
        self.assertEqual([s["start_error_s"] for s in report["segments"]], [3, 15])
        self.assertEqual([s["idle_error_s"] for s in report["segments"]], [-3, -15])
        discounted = scenario(script, villager_s=25, batch_discount=0.8)
        self.assertEqual([s["start_error_s"] for s in discounted["segments"]], [0, 25])

    def test_cancellation_of_two_villagers(self):
        report = scenario([(vq(20_000, n=5), {1: 5}, "cancel")], cancellations={(0, 1): 2})
        segment, = report["segments"]
        self.assertEqual(segment["start_error_s"], 50)
        self.assertEqual(segment["cancel_units"], 2)
        self.assertEqual(segment["cancel_expected_error_s"], 50)
        self.assertIn("descuento por lote", render_markdown(report))

    def test_housed_for_40_seconds(self):
        report = scenario([(vq(20_000), {1: 1}, "housed")], stalls={(0, 1): (10, 40)})
        segment, = report["segments"]
        self.assertEqual(segment["start_error_s"], -40)
        self.assertEqual(segment["stall_cause"], "housed")
        self.assertEqual(segment["stall_s"], 40)
        self.assertEqual(segment["error_after_stall_s"], 0)

    def test_rejected_order_does_not_close_idle_segment(self):
        script = [(vq(20_000), {1: 1}, "single"), (vq(70_000, seq=1), {1: 0}, "rejected")]
        report = scenario(script, duration=145, rejected={(1, 1): 1})
        segment, = report["segments"]
        self.assertEqual(segment["end_ms"], 145_000)
        self.assertEqual(segment["observed_idle_s"], 100)
        self.assertEqual(segment["idle_error_s"], -25)
        self.assertEqual(segment["ignored_units"], 1)

    def test_ignored_value_marks_that_many_orders_and_blank_value_means_one(self):
        engine = analysis([vq(20_000), vq(70_000, seq=1), vq(71_000, seq=2), vq(72_000, seq=3)])
        report = evaluate(parse_observations(csv_text([event(45), event(71, "ignored", value=3)])), engine)
        segment, = report["segments"]
        self.assertEqual(segment["end_ms"], 300_000)
        self.assertEqual(segment["idle_error_s"], -75)
        self.assertEqual(report["warnings"], ["Sin ancla de reloj."])
        blank = evaluate(parse_observations(csv_text([event(45), event(71, "ignored", value="")])), engine)
        self.assertEqual(parse_observations(csv_text([event(71, "ignored", value="")]))["rows"][0]["value"], 1)
        few = evaluate(parse_observations(csv_text([event(45), event(71, "ignored", value=9)])), engine)
        self.assertTrue(any("Solo hay 3 de 9" in w for w in few["warnings"]))

    def test_ages_and_clock_offset(self):
        age = age_row(1, "Feudal Age", 80_000, 225_000)
        engine = analysis([vq(20_000)], [ageres(80_000)], [age])
        rows = [event(23, "anchor", tc=""), event(81, "age_start", tc="", note="Feudal Age"),
                event(228, "age_arrival", tc="", note="Feudal Age")]
        report = evaluate(parse_observations(csv_text(rows)), engine)
        start, arrival = report["age_checks"]
        self.assertEqual(start["age_start_error_s"], 14)
        self.assertEqual(start["evidence"], "reconstructed")
        self.assertEqual(arrival["arrival_error_s"], -3)
        self.assertEqual(report["clock"]["clock_offset_s"], -3)
        self.assertTrue(any("desfase" in w for w in report["warnings"]))

    def test_coverage_and_estimated_gaps_without_observations(self):
        engine = analysis([vq(20_000), vq(260_000)], duration=350)
        rows = [event(10, "window_start", tc=""), event(14), event(300, "window_end", tc="")]
        report = evaluate(parse_observations(csv_text(rows)), engine, match_window_s=5)
        segment, = report["segments"]
        self.assertEqual(segment["status"], "no_engine_gap")
        self.assertIsNone(segment["start_error_s"])
        self.assertEqual(segment["idle_error_s"], -6)
        stats = report["summary"]["total"]
        self.assertEqual(stats["coverage"], 0)
        self.assertIsNone(stats["mae"])
        self.assertIsNone(stats["bias"])
        self.assertEqual(report["unobserved_engine_gaps"], [
            dict(tc="TC1", tc_id=1, start_ms=45_000, end_ms=260_000, seconds=215),
            dict(tc="TC1", tc_id=1, start_ms=285_000, end_ms=350_000, seconds=65),
        ])
        self.assertIsNone(report["clock"]["clock_offset_s"])
        self.assertIn("Sin ancla de reloj.", report["warnings"])

    def test_tc_mapping_player_resolution_and_segment_terminators(self):
        production = [dict(vq(20_000), building_ids=[44, 17]), vq(20_000, p=2)]
        engine = analysis(production, [ageres(90_000, tc=17)])
        engine["players"].append(dict(number=2, civ="Franks"))
        rows = [event(50), event(55, "queue", value=0), event(60, "queue", value=1), event(70),
                event(75, "busy"), event(80), event(101, "ignored", value=1)]
        raw = csv_text(rows)
        with self.assertRaisesRegex(ValueError, "--player"):
            evaluate(parse_observations(raw), engine)
        report = evaluate(parse_observations("# player: 1\n" + raw), engine)
        self.assertEqual(report["tc_map"], {"TC1": 17, "TC2": 44})
        self.assertEqual([s["end_ms"] for s in report["segments"]], [60_000, 75_000, 90_000])
        self.assertTrue(any("Solo hay 0 de 1" in w for w in report["warnings"]))
        mapped = evaluate(parse_observations("# player: 2\n" + raw), engine, player=1, tc_map={"TC1": 44})
        self.assertEqual(mapped["segments"][-1]["end_ms"], 300_000)
        with self.assertRaisesRegex(ValueError, "TC conocidos.*TC2"):
            evaluate(parse_observations(raw), engine, player=1, tc_map={"TC2": 44})

    def test_global_and_local_stall_time_is_counted_once(self):
        engine = analysis([vq(20_000)])
        rows = [event(25, "stall_start", tc="", note="resources"),
                event(35, "stall_start", note="housed"), event(55, "stall_end", tc="", note="resources"),
                event(65, "stall_end", note="housed"), event(85)]
        segment, = evaluate(parse_observations(csv_text(rows)), engine)["segments"]
        self.assertEqual(segment["stall_s"], 40)
        self.assertEqual(segment["stall_cause"], "housed, resources")
        self.assertEqual(segment["error_after_stall_s"], 0)

    def test_csv_validation_and_physical_lines(self):
        data = parse_observations(csv_text([event("1:02:03.4"), event("12:00"), event("")]))
        self.assertEqual([r["t_ms"] for r in data["rows"]], [3_723_400, 720_000])
        self.assertEqual(data["skipped_rows"], 1)
        default = parse_observations("# session: S2\n" + ",".join(HEADER) + "\n")
        self.assertEqual(default["meta"]["source"], "manual_controlled")
        self.assertEqual(default["meta"]["role"], "development")
        for row, message in (
            (event("0:63"), "reloj"), (event("1:3"), "reloj"),
            (event("2:04.55"), "reloj"), (event("1:60:00"), "reloj"),
            (event("1:23", "unknown"), "evento"), (event("1:23", tag="unknown"), "etiqueta"),
            (event("1:23", tag=""), "etiqueta"), (event("1:23", tc=""), "TC"),
        ):
            with self.subTest(row=row):
                text = csv_text([event("")]) + "\n# comentario\n" + ",".join(row) + "\n"
                with self.assertRaisesRegex(ValueError, f"Línea 10.*{message}"):
                    parse_observations(text)
        with self.assertRaisesRegex(ValueError, "Línea 6.*cabecera"):
            parse_observations(csv_text([]).replace("step,clock", "clock,step"))
        with self.assertRaisesRegex(ValueError, "Línea 1.*session"):
            parse_observations("step,clock,tc,event,value,tag,note\n")

    def test_summary_uses_signed_errors_and_reproducible_bootstrap(self):
        def rows(errors):
            return [dict(start_error_s=e, idle_error_s=-2, tag="batch", age="Dark Age",
                         civ="Franks", role="development") for e in errors]

        short = summarize(rows([-5, -1, 2, 3, None]))["total"]
        self.assertEqual(short, dict(n=5, matched=4, coverage=0.8, mae=2.75, bias=-0.25, median=0.5,
                                     p90=5, max_abs=5, idle_error_s=dict(sum=-10, mean=-2), ci95_bias=None))
        cases = rows([-10, -9, -1, -1, 1, 2, 3, 4, 5, 6])
        first = summarize(cases)
        self.assertEqual(first, summarize(cases))
        self.assertEqual(first["by_age"]["Dark Age"]["p90"], 9)
        lo, hi = first["total"]["ci95_bias"]
        self.assertLess(lo, first["total"]["bias"])
        self.assertGreater(hi, first["total"]["bias"])

    def test_aggregate_thresholds_and_evidence(self):
        def report(session, errors, *, kind="controlled_session", role="development", build="188329"):
            return dict(schema_version=1, kind=kind, session=session, civ="Franks", build=build, role=role,
                        segments=[dict(tag="batch", age="Dark Age", start_error_s=e, idle_error_s=-1) for e in errors])

        cases = [
            ([report("S1", [3] * 7)], "insufficient"),
            ([report("S1", [3, 3]), report("S2", [3, 3])], "insufficient"),
            ([report("S1", [3] * 5), report("S2", [3] * 4 + [None])], "consistent"),
            ([report("S1", [3] * 5), report("S2", [3] * 3 + [None, None])], "discrepant"),
            ([report("S1", [3.1] * 5), report("S2", [-3.1])], "discrepant"),
        ]
        for inputs, verdict in cases:
            with self.subTest(verdict=verdict):
                result = aggregate(inputs)
                self.assertEqual(result["verdicts"]["batch"]["verdict"], verdict)
                self.assertIn("Diagnóstico", render_aggregate_markdown(result))
                self.assertNotIn("confirmado", render_aggregate_markdown(result))
        synthetic = report("S3", [-999] * 4, kind="synthetic_tool_check", build="synthetic")
        combined = aggregate([report("S1", [3] * 4), synthetic])
        self.assertEqual(combined["summary"]["total"]["n"], 4)
        self.assertEqual(combined["summary"]["by_build"]["188329"]["bias"], 3)
        self.assertEqual(combined["excluded_synthetic"], 1)
        self.assertIn("sintéticos", render_aggregate_markdown(combined).splitlines()[0])
        self.assertIn("No mide la precisión", render_aggregate_markdown(aggregate([synthetic])))

    def test_protocol_document_lists_every_template_step(self):
        document = (Path(__file__).resolve().parents[1] / "docs" / "idle_tc_validation.md").read_text(encoding="utf-8")
        missing = {step["step"] for session in SESSIONS.values() for step in session["steps"]
                   if step["step"] not in document}
        self.assertEqual(missing, set())

    def test_templates_round_trip_and_required_steps(self):
        self.assertEqual(set(SESSIONS), {"S1", "S2", "S3", "S4"})
        for code, session in SESSIONS.items():
            with self.subTest(session=code):
                self.assertEqual(code, session["id"])
                self.assertTrue(session["title"] and session["lobby"])
                steps = session["steps"]
                self.assertTrue(all(step["note"] for step in steps))
                keys = {(step["step"], step["event"], step["tc"]) for step in steps}
                self.assertEqual(len(keys), len(steps))
                template = render_template(code, civ="Franks", build=188329)
                obs = parse_observations(template)
                self.assertEqual(obs["rows"], [])
                self.assertEqual(obs["skipped_rows"], len(steps))
                self.assertEqual(obs["meta"]["session"], f"{code}-r1")
                self.assertEqual(obs["meta"]["build"], "188329")
                csv_rows = list(csv.DictReader(line for line in template.splitlines() if not line.startswith("#")))
                self.assertTrue(all(not row["clock"] and not row["value"] for row in csv_rows))
        self.assertEqual([s["step"] for s in SESSIONS["S4"]["steps"] if s["optional"]],
                         ["S4-06", "S4-06", "S4-07", "S4-08"])
        self.assertEqual([len(s["steps"]) for s in SESSIONS.values()], [12, 29, 17, 11])


class TestCLI(TestCase):
    def test_template_run_players_and_aggregate_without_recording_io(self):
        engine = analysis([vq(20_000)])
        output = io.StringIO()
        with redirect_stdout(output):
            cli.main(["template", "S1", "--civ", "Franks", "--build", "188329"])
        self.assertEqual(parse_observations(output.getvalue())["skipped_rows"], 12)

        with TemporaryDirectory() as directory:
            scratch = Path(directory)
            template_path = scratch / "template.csv"
            cli.main(["template", "S1", "--civ", "Franks", "--build", "188329", "--out", str(template_path)])
            self.assertTrue(template_path.read_text(encoding="utf-8").startswith("# session: S1-r1"))
            obs = scratch / "observations.csv"
            obs.write_text(csv_text([event(45), event(20, "anchor", tc="")], source="manual_controlled"),
                           encoding="utf-8")
            report, md = scratch / "report.json", scratch / "report.md"
            with mock.patch.object(cli, "analysis_from_recording", return_value=engine) as load, \
                    mock.patch.object(cli, "parse_replay", side_effect=AssertionError("Lectura inesperada")):
                cli.main(["run", "unused", "--obs", str(obs), "--out", str(report), "--md", str(md),
                          "--player", "1", "--tc-map", "TC1=1", "--match-window", "20"])
                output = io.StringIO()
                with redirect_stdout(output):
                    cli.main(["players", "unused"])
                self.assertEqual(load.call_args_list, [mock.call(Path("unused"))] * 2)
            self.assertIn("1\tFranks\t1\t0:20", output.getvalue())
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["segments"][0]["start_error_s"], 0)
            self.assertIn("una sola ronda", md.read_text(encoding="utf-8"))
            summary, js = scratch / "summary.md", scratch / "summary.json"
            cli.main(["aggregate", str(report), "--out", str(summary), "--json", str(js)])
            self.assertIn("insufficient", summary.read_text(encoding="utf-8"))
            self.assertEqual(json.loads(js.read_text(encoding="utf-8"))["sessions"], 1)

    def test_errors_in_spanish_and_no_overwrite(self):
        args = ["template", "S1", "--civ", "Franks", "--build", "188329", "--out"]
        with TemporaryDirectory() as directory:
            occupied = Path(directory) / "existing.csv"
            occupied.write_text("intacto", encoding="utf-8")
            invalid_json = Path(directory) / "broken.json"
            invalid_json.write_text("¿", encoding="utf-8")
            ignored_target = Path(directory) / "summary.md"
            for command, expected in (
                (args + [str(occupied)], "La salida ya existe"),
                (args + [str(Path(cli.__file__).resolve().parents[1] / "salida.csv")],
                 "fuera del repositorio"),
                (["template", "S9", "--civ", "Franks", "--build", "188329"], "Sesión desconocida"),
                (["template", "S1"], "Faltan argumentos"),
                (["aggregate", str(invalid_json), "--out", str(ignored_target)], "informe JSON válido"),
            ):
                with self.subTest(command=command), redirect_stderr(io.StringIO()) as errors:
                    with self.assertRaises(SystemExit):
                        cli.main(command)
                    self.assertIn(expected, errors.getvalue())
                    self.assertNotIn("Traceback", errors.getvalue())
            self.assertEqual(occupied.read_text(encoding="utf-8"), "intacto")
            self.assertFalse(ignored_target.exists())
