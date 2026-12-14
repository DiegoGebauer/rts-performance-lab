"""Pruebas sintéticas de los bloques, las hipótesis y los informes SYNC."""

from contextlib import redirect_stdout
from importlib.util import find_spec
from io import BytesIO, StringIO
import json
from pathlib import Path
from struct import pack, pack_into
from tempfile import TemporaryDirectory
from typing import cast
import unittest
from unittest.mock import patch
from zipfile import ZipFile
import zlib

from mgz.fast.enums import Action, Operation, Postgame

from rtslab.analysis.sync_events import APPEARED, MULTIPLE, REMOVED, SINGLE, TRANSFERRED, CommandIndex, Event, detect
from rtslab.ingest import sync_samples, unit_commands
from scripts import validate_sync_sage as sage, validate_sync_selfcheck as selfcheck


def words(player: int, ids=(), master=23) -> sync_samples.SyncWords:
    return (11, 300, master, 12, 4, 13, len(ids), 26, player, 19, sum(ids) % (1 << 32))


def sample(t: int, *players: sync_samples.SyncWords):
    return t, {w[8]: w for w in players}


def sync(increment, time, *players):
    # Un hueco con recursos a cero se ignora aunque contenga otros datos.
    empty = (9, 0, 0, 0, 0, 0, 12, 0, 99, 0, 4)
    slots = (*players, *((empty,) * (8 - len(players))))
    return pack("<III", Operation.SYNC.value, increment, 0) + b"".join(pack("<11I", *w) for w in slots) + pack("<I", time)


def postgame(time):
    reversed_tail = bytes(8) + pack(">IIII", 1, 1, Postgame.WORLD_TIME.value, 4) + pack("<I", time)[::-1]
    return pack("<I", Operation.POSTGAME.value) + reversed_tail[::-1]


def recording(*operations):
    raw = bytearray(64)
    raw[:7] = b"VER 9.4"
    pack_into("<I", raw, 12, round(67.2 * 65536))
    compressor = zlib.compressobj(wbits=-15)
    compressed = compressor.compress(raw) + compressor.flush()
    meta = pack("<I", 500) + bytes(32)
    return pack("<II", len(compressed) + 8, 0) + compressed + meta + b"".join(operations)


def wire_command(action, player, payload):
    data = pack("<bh", player, len(payload)) + payload
    return pack("<IIB", Operation.ACTION.value, len(data) + 1, Action[action].value) + data + pack("<I", 0)


def command(t, ids, player=1, action="MOVE", source="explicit", **extra):
    return dict(t_ms=t, ids=ids, player=player, action=action, ids_source=source, **extra)


def queue(t, amount):
    return command(t, [50], action="DE_QUEUE", queue=dict(amount=amount))


class SyncReaderTest(unittest.TestCase):
    def test_eleven_words_and_legacy_result_after_multiple_operations(self):
        w1, w2 = words(1, (101, -3)), words(2, (70,))
        blob = recording(sync(1000, 1000, w1, w2), sync(1000, 2000, w1), postgame(2000))
        with patch.object(sync_samples, "open", create=True, side_effect=lambda *_: BytesIO(blob)) as opened:
            self.assertEqual(sync_samples.read_words("synthetic", require_finished=True),
                             ([sample(1000, w1, w2), sample(2000, w1)], None))
            first, second = dict(total_res=300, obj_count=2), dict(total_res=300, obj_count=1)
            self.assertEqual(sync_samples.read("synthetic"), ([(1000, {1: first, 2: second}), (2000, {1: first})], None))
            self.assertEqual([call.args for call in opened.call_args_list], [("synthetic", "rb")] * 2)

    def test_invalid_blocks_discard_partial_read(self):
        good = sync(1000, 1000, words(1))
        for invalid in (sync(1000, 2000, words(9)), sync(1000, 2000, words(1), words(1))):
            with patch.object(sync_samples, "open", create=True, return_value=BytesIO(recording(good, invalid))):
                self.assertEqual(sync_samples.read_words("synthetic"), ([], "sync_layout_unrecognized"))

        actual = sync_samples.fast.operation

        def disagreement(stream):
            op, value = actual(stream)
            payload = cast(tuple[int, int, dict[int, dict[str, int]]], value)
            payload[2][1]["total_res"] += 1
            return op, payload

        with (patch.object(sync_samples, "open", create=True, return_value=BytesIO(recording(good))),
              patch.object(sync_samples.fast, "operation", disagreement)):
            self.assertEqual(sync_samples.read_words("synthetic"), ([], "sync_layout_unrecognized"))

    def test_unverified_end_and_old_sync_without_player_payload(self):
        normal = sync(1000, 1000, words(1))
        legacy = pack("<9I", Operation.SYNC.value, 1000, 0, 0, 5, 0, 0, 0, 0)
        cases = [(recording(normal), "end_unverified"), (recording(normal, postgame(999)), "end_unverified"),
                 (recording(legacy, postgame(1000)), "no_sync_samples")]
        for blob, reason in cases:
            with patch.object(sync_samples, "open", create=True, return_value=BytesIO(blob)):
                self.assertEqual(sync_samples.read_words("synthetic", require_finished=True), ([], reason))


class SyncDetectionTest(unittest.TestCase):
    def test_single_appearance_and_removal(self):
        samples = [sample(1000, words(1, (40, 70))), sample(2000, words(1, (40, 70, 200))),
                   sample(3000, words(1, (70, 200)))]
        commands = CommandIndex([command(1000, [40, 70]), command(2500, [200])])
        self.assertEqual(detect(samples, commands), [Event(APPEARED, 1, 200, 1000, 2000, SINGLE),
                                                     Event(REMOVED, 1, 40, 2000, 3000, SINGLE)])
        late = CommandIndex([command(1000, [40, 70]), command(14000, [40, 200])])
        self.assertEqual([e.kind for e in detect(samples, late)], [APPEARED])

    def test_multiple_with_wire_queue_and_selections(self):
        q = wire_command("DE_QUEUE", 1, pack("<h4xhhh4xI", 1, 109, 83, 2, 50))
        own = wire_command("STOP", 1, pack("<4I", 3, 50, 51, 70))
        new = wire_command("STOP", 1, pack("<3I", 2, 110, 120))
        a, b, c = words(1, (50, 51, 70)), words(1, (50, 51, 70, 110, 120)), words(1, (70, 110, 120))
        blob = recording(sync(1000, 1000, a), q, own, sync(1000, 2000, b), new, sync(1000, 3000, c))
        with patch.object(unit_commands, "open", create=True, return_value=BytesIO(blob)):
            parsed = unit_commands.read("synthetic")
        self.assertEqual(parsed["status"], "ok")
        samples = [sample(1000, a), sample(2000, b), sample(3000, c)]
        events = detect(samples, CommandIndex(parsed["by_seq"].values()))
        self.assertEqual([(event.kind, event.object_id, event.method) for event in events],
                         [(APPEARED, 110, MULTIPLE), (APPEARED, 120, MULTIPLE),
                          (REMOVED, 50, MULTIPLE), (REMOVED, 51, MULTIPLE)])

    def test_ambiguous_sums_missing_queue_and_causal_id_frontier(self):
        samples = [sample(1000, words(1, (50,))), sample(2000, words(1, (50, 110, 130)))]
        self.assertEqual(detect(samples, CommandIndex([queue(1000, 2), command(2200, [110, 115, 125, 130])])), [])
        self.assertEqual(detect(samples, CommandIndex([command(2200, [110, 130])])), [])
        self.assertEqual(detect(samples, CommandIndex([queue(2500, 2), command(2600, [110, 130])])), [])
        older = [sample(1000, words(1, (50,))), sample(2000, words(1, (50, 110)))]
        self.assertEqual(detect(older, CommandIndex([command(1000, [120], player=2)])), [])
        self.assertEqual(detect(older, CommandIndex([command(800, [110], source="reused")])), [])

    def test_mixed_change_needs_a_unique_explicit_delete(self):
        samples = [sample(1000, words(1, (50, 70))), sample(2000, words(1, (70, 150)))]
        rows = [queue(1000, 1), command(900, [70]), command(2100, [150])]
        self.assertEqual(detect(samples, CommandIndex(rows)), [])
        events = detect(samples, CommandIndex([*rows, command(1500, [50], action="DELETE")]))
        self.assertEqual([(e.kind, e.object_id, e.method) for e in events],
                         [(APPEARED, 150, MULTIPLE), (REMOVED, 50, MULTIPLE)])
        rows.extend([command(1500, [50], action="DELETE"), command(1600, [70], action="DELETE")])
        self.assertEqual(detect(samples, CommandIndex(rows)), [])

    def test_efimeros_restos_y_transformacion(self):
        samples = [sample(1000, words(1, (50,))), sample(2000, words(1, (50, -10))),
                   sample(3000, words(1, (50,), master=500)), sample(4000, words(1, (811,))),
                   sample(5000, words(1, ()))]
        # El residuo positivo no tiene un tipo demostrable por el bloque.
        self.assertEqual(detect(samples, CommandIndex()), [Event(REMOVED, 1, 811, 4000, 5000, SINGLE)])

    def test_transfer_requires_matching_gain_and_loss(self):
        before = sample(1000, words(1, (81,)), words(2, (50,)))
        after = sample(2000, words(1, ()), words(2, (50, 81)))
        commands = CommandIndex([command(500, [81]), command(2500, [81], player=2)])
        self.assertEqual(detect([before, after], commands), [Event(TRANSFERRED, 1, 81, 1000, 2000, SINGLE, to_player=2)])
        self.assertEqual(detect([sample(1000, words(2, (50,))), after], commands), [])
        continued = CommandIndex([command(500, [81]), command(2500, [81]), command(2500, [81], player=2)])
        self.assertEqual(detect([before, after], continued), [])


def entity(ident, window, born, *, gone=None, owner=1, kind=70, state=2):
    return {sage.WINDOW: window, sage.CREATION: born, sage.DELETION: gone, "id": ident,
            "masterId": 40, "ownerId": owner, "state": state, "type": kind}


class SyncValidationTest(unittest.TestCase):
    def test_sage_metrics_scope_tolerance_distinct_coverage_and_errors(self):
        world = [{sage.WINDOW: i, "time": i * 1000} for i in range(1, 11)]
        entities = [entity(10, 4, 4000), entity(10, 5, 4000), entity(20, 5, 5000, kind=80),
                    entity(21, 9, 9000), entity(22, 1, 1000), entity(30, 7, 0, gone=7000, state=8),
                    entity(31, 7, 0, gone=7000, kind=80), entity(32, 7, 0),
                    entity(33, 7, 0, gone=7000, owner=2, state=8), entity(90, 7, 2000, gone=7000, kind=30),
                    # Muere en la ventana 7: pasa a Gaia y el cuerpo se borra después.
                    entity(34, 6, 0), entity(34, 7, 0, owner=0, state=4), entity(34, 9, 0, gone=9000, owner=0, state=8),
                    *(entity(ident, 10, born, kind=kind) for ident, born, kind in
                      ((10, 4000, 70), (20, 5000, 80), (21, 9000, 70), (22, 1000, 70), (32, 0, 70)))]
        ref = sage.reference_from_rows(reversed(world), reversed(entities))
        predictions = [Event(APPEARED, 1, 10, 2000, 3000, SINGLE), Event(APPEARED, 1, 10, 3000, 4000, MULTIPLE),
                       Event(APPEARED, 1, 20, 7000, 8500, MULTIPLE), Event(APPEARED, 1, 21, 6000, 7000, SINGLE),
                       Event(APPEARED, 1, 22, 1000, 2000, SINGLE), Event(APPEARED, 1, 99, 5000, 6000, SINGLE),
                       Event(REMOVED, 1, 30, 7000, 8000, SINGLE), Event(REMOVED, 1, 31, 7000, 8000, SINGLE),
                       Event(REMOVED, 1, 32, 7000, 8000, SINGLE), Event(REMOVED, 1, 33, 7000, 8000, MULTIPLE),
                       Event(REMOVED, 1, 90, 7000, 8000, SINGLE), Event(REMOVED, 1, 34, 6000, 7000, SINGLE)]
        result = sage.evaluate(predictions, ref, 1000, 9000, CommandIndex([command(4500, [10])]))
        report = sage.summarize([result])
        births = report["scores"][APPEARED]
        self.assertEqual((births["precision"], births["coverage"], births["covered"]), (0.5, 2 / 3, 2))
        self.assertEqual(births["by_class"]["buildings"]["precision"], 0)
        self.assertEqual(births["by_method"][MULTIPLE]["by_class"]["units"]["coverage"], 0.5)
        self.assertEqual(births["errors"]["outside_time_window"], 2)
        self.assertEqual(births["errors"]["nonexistent_id"], 1)
        deaths = report["scores"][REMOVED]
        self.assertEqual((deaths["precision"], deaths["coverage"]), (0.5, 0.75))
        for error in ("ephemeral_or_other_object", "wrong_owner", "no_reference_event"):
            self.assertEqual(deaths["errors"][error], 1)
        self.assertEqual(report["game_state_complement"], dict(correct_distinct=2, referenced=1,
                                                              never_referenced=1, median_lead_seconds=1.5))
        self.assertEqual(sage.summarize([result, result])["scores"][APPEARED]["covered"], 4)
        self.assertEqual(sage.gates(report, True)[APPEARED]["status"], "rejected")
        self.assertEqual(sage.gates(report, False)[APPEARED]["status"], "not_evaluated")

    def test_coherence_boundaries_and_visibility(self):
        events = [Event(APPEARED, 1, 101, 5000, 6000, SINGLE), Event(APPEARED, 1, 102, 5000, 6000, SINGLE),
                  Event(APPEARED, 1, 103, 5000, 6000, MULTIPLE), Event(APPEARED, 1, 104, 5000, 6000, MULTIPLE),
                  Event(APPEARED, 1, 105, 5000, 6000, MULTIPLE), Event(REMOVED, 1, 201, 5000, 6000, SINGLE),
                  Event(REMOVED, 1, 202, 5000, 6000, SINGLE), Event(REMOVED, 1, 203, 5000, 6000, SINGLE)]
        commands = CommandIndex([command(3000, [101]), command(2999, [102]), command(5000, [103]),
                                 command(17000, [103], player=2), command(1000, [104], source="reused"),
                                 command(16000, [201]), command(16001, [202], source="reused")])
        report = selfcheck.summarize_checks(selfcheck.checks(events, commands))
        births, deaths = report[APPEARED], report[REMOVED]
        self.assertEqual((births["tested"], births["consistent"], births["never_referenced"],
                          births["no_explicit_reference"]), (3, 1, 1, 2))
        self.assertEqual((deaths["tested"], deaths["consistent"], deaths["never_referenced"]), (3, 2, 1))

    @unittest.skipUnless(find_spec("pyarrow"), "pyarrow no está disponible")
    def test_both_clis_are_deterministic_and_sage_reads_only_permitted_members(self):
        import pyarrow as pa
        import pyarrow.parquet as pq

        def parquet(rows):
            data = BytesIO()
            pq.write_table(pa.Table.from_pylist(rows), data)
            return data.getvalue()

        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            rec = folder / "aoe2rec" / "sage_may2026_01328.aoe2record"
            archive_path = folder / "export1s" / "01328" / "export1s_parquet.zip"
            rec.parent.mkdir()
            archive_path.parent.mkdir(parents=True)
            select = wire_command("STOP", 1, pack("<II", 1, 654321))
            rec.write_bytes(recording(sync(1000, 1000, words(1, (50,))),
                                      sync(1000, 2000, words(1, (50, 654321))), select, postgame(2000)))
            world = [{sage.WINDOW: 1, "time": 1000}, {sage.WINDOW: 2, "time": 2000}]
            entities = [entity(50, 1, 0), entity(654321, 2, 1500)]
            with ZipFile(archive_path, "w") as archive:
                archive.writestr("world.parquet", parquet(world))
                archive.writestr("entities.parquet", parquet(entities))
                archive.writestr("players.parquet", b"forbidden")
                archive.writestr("descriptor.json", b"forbidden")
            read = ZipFile.read

            def allowed_members(archive, name):
                self.assertIn(name, {"world.parquet", "entities.parquet"})
                return read(archive, name)

            for validator, args in ((selfcheck, [str(rec)]), (sage, [str(folder), "01328"])):
                outputs = []
                for _ in range(2):
                    with redirect_stdout(StringIO()) as out, patch.object(ZipFile, "read", allowed_members):
                        self.assertEqual(validator.main(args), 0)
                    outputs.append(out.getvalue())
                self.assertEqual(*outputs)
                self.assertNotIn("654321", outputs[0])
                self.assertNotIn(str(folder), outputs[0])
                result = json.loads(outputs[0])
                if validator is selfcheck:
                    self.assertEqual(result["save_version"], 67.2)
                    self.assertEqual(result["coherence"][APPEARED]["coherence"], 1)
                else:
                    self.assertEqual(result["thresholds"][APPEARED]["status"], "approved")
                    self.assertEqual(result["thresholds"][REMOVED]["status"], "not_evaluated")


if __name__ == "__main__":
    unittest.main()
