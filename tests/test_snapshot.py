import hashlib
import os
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from unittest import mock

from rtslab.ingest import snapshot as S


class SnapshotTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.src = self.root / "source.aoe2record"
        self.content = b"synthetic replay bytes"
        self.src.write_bytes(self.content)
        self.digest = hashlib.sha256(self.content).hexdigest()
        self.out = self.root / "snapshots"
        self.dst = self.out / f"{self.digest}.aoe2record"

    def test_verified_copy_reads_origin_only(self):
        before = self.src.stat()
        open_path = Path.open
        with mock.patch.object(Path, "open", autospec=True, side_effect=open_path) as opened:
            result = S.snapshot_stable(self.src, self.out, chunk=4)
        opened.assert_called_once_with(self.src, "rb")
        self.assertEqual(result, S.Snapshot(self.dst, self.digest, before.st_size, before.st_mtime_ns))
        self.assertEqual(self.dst.read_bytes(), self.content)
        self.assertEqual(hashlib.sha256(self.src.read_bytes()).hexdigest(), self.digest)
        after = self.src.stat()
        self.assertEqual((after.st_size, after.st_mtime_ns), (before.st_size, before.st_mtime_ns))
        self.assertEqual(list(self.out.iterdir()), [self.dst])

    def test_source_changes_while_reading(self):
        open_path = Path.open

        for append in (True, False):
            with self.subTest(size_changes=append):
                self.src.write_bytes(self.content)

                @contextmanager
                def changing_source(path, mode):
                    with open_path(path, mode) as source:
                        def read(size):
                            block = source.read(size)
                            if source.tell() == 4:
                                if append:
                                    with open_path(path, "ab") as writer:
                                        writer.write(b"new bytes")
                                else:
                                    current = path.stat()
                                    os.utime(path, ns=(current.st_atime_ns, current.st_mtime_ns + 2_000_000_000))
                            return block

                        yield mock.Mock(read=read)

                with mock.patch.object(Path, "open", autospec=True, side_effect=changing_source):
                    with self.assertRaises(S.ChangedWhileReading):
                        S.snapshot_stable(self.src, self.out, chunk=4)
                self.assertEqual(list(self.out.iterdir()), [])

    def test_fewer_bytes_than_reported(self):
        with mock.patch.object(Path, "open") as opened:
            opened.return_value.__enter__.return_value.read.side_effect = [b"short", b""]
            with self.assertRaises(S.ChangedWhileReading):
                S.snapshot_stable(self.src, self.out)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_identical_destination_is_reused(self):
        first = S.snapshot_stable(self.src, self.out)
        with mock.patch.object(S.os, "replace") as replace:
            self.assertEqual(S.snapshot_stable(self.src, self.out), first)
        replace.assert_not_called()
        self.assertEqual(list(self.out.iterdir()), [self.dst])

    def test_conflicting_destination_is_preserved(self):
        self.out.mkdir()
        other = b"x" * len(self.content)
        self.dst.write_bytes(other)
        with self.assertRaises(FileExistsError):
            S.snapshot_stable(self.src, self.out)
        self.assertEqual(self.dst.read_bytes(), other)
        self.assertEqual(list(self.out.iterdir()), [self.dst])

    def test_concurrent_calls_share_one_destination(self):
        with mock.patch.object(S.os, "replace", wraps=os.replace) as replace:
            with ThreadPoolExecutor(max_workers=2) as pool:
                first = pool.submit(S.snapshot_stable, self.src, self.out, 4)
                second = pool.submit(S.snapshot_stable, self.src, self.out, 4)
                self.assertEqual(first.result(), second.result())
        replace.assert_called_once()
        self.assertEqual(list(self.out.iterdir()), [self.dst])

    def test_missing_or_locked_source_creates_nothing(self):
        with self.assertRaises(FileNotFoundError):
            S.snapshot_stable(self.root / "missing", self.out)
        self.assertFalse(self.out.exists())

        error = PermissionError("source locked")
        with mock.patch.object(Path, "open", side_effect=error), self.assertRaises(PermissionError) as raised:
            S.snapshot_stable(self.src, self.out)
        self.assertIs(raised.exception, error)
        self.assertFalse(self.out.exists())

    def test_read_failure_after_copy_starts_cleans_up(self):
        error = OSError("read failed")
        with mock.patch.object(Path, "open") as opened:
            opened.return_value.__enter__.return_value.read.side_effect = [b"some bytes", error]
            with self.assertRaises(OSError) as raised:
                S.snapshot_stable(self.src, self.out)
        self.assertIs(raised.exception, error)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_publish_failure_cleans_up(self):
        error = PermissionError("destination locked")
        with mock.patch.object(S.os, "replace", side_effect=error), self.assertRaises(PermissionError) as raised:
            S.snapshot_stable(self.src, self.out)
        self.assertIs(raised.exception, error)
        self.assertEqual(list(self.out.iterdir()), [])
