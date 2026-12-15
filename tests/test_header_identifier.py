import struct
import unittest
from unittest.mock import patch

from rtslab.ingest import header
from rtslab.ingest.header import DE_STR, locate_game_identifier, parse_game_identifier


def de_string(value: bytes = b"") -> bytes:
    return DE_STR + struct.pack("<H", len(value)) + value


PLAYER = de_string() + b"\0" + de_string() + de_string() + de_string(b"demo") + struct.pack("<IIII", 2, 1, 0, 1)
IDENTIFIER = bytes(range(16))


def candidate(identifier: bytes = IDENTIFIER) -> bytes:
    return bytes(12) + b"arbitrary"[:8] + identifier + de_string(b"first") + bytes(8) + de_string(b"second")


class IdentifierTests(unittest.TestCase):
    def setUp(self):
        patcher = patch.object(header, "VALIDATED_IDENTIFIER_SAVE", {68.9})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_no_version_is_enabled_without_real_validation(self):
        patch.stopall()
        self.assertIsNone(parse_game_identifier(PLAYER + candidate(), 68.9))

    def test_validated_and_structural_lookup(self):
        raw = PLAYER + candidate()
        self.assertEqual(locate_game_identifier(raw), len(PLAYER) + 20)
        self.assertEqual(parse_game_identifier(raw, 68.9), IDENTIFIER.hex())
        self.assertIsNone(parse_game_identifier(raw, 68.8))

    def test_rejects_missing_ambiguous_uniform_and_truncated_candidates(self):
        for suffix in (b"", candidate() * 2, candidate(bytes(16)), candidate(b"x" * 16),
                       candidate()[:-1], candidate(bytes(16)) + candidate()):
            with self.subTest(suffix=suffix):
                self.assertIsNone(parse_game_identifier(PLAYER + suffix, 68.9))
        self.assertIsNone(parse_game_identifier(candidate(), 68.9))

    def test_search_window_and_last_player(self):
        self.assertEqual(parse_game_identifier(PLAYER + candidate() + PLAYER + candidate(), 68.9), IDENTIFIER.hex())
        self.assertIsNone(parse_game_identifier(PLAYER + candidate() + PLAYER, 68.9))
        self.assertIsNone(parse_game_identifier(PLAYER + bytes(40_000) + candidate(), 68.9))
