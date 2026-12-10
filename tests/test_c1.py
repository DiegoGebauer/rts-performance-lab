import struct
import unittest

from rtslab.ingest.header import DE_STR, parse_owner, parse_players


class OwnerTests(unittest.TestCase):
    @staticmethod
    def header(*candidates: tuple[int, int, int], humans: int = 2):
        raw = bytearray(21_000)
        for offset, owner, count in candidates:
            raw[offset - 21:offset - 17] = bytes.fromhex("ec51d83f")
            raw[offset:offset + 5] = bytes((owner, 0, count, 0, 1))
        empty = DE_STR + b"\0\0"
        for player in range(1, humans + 1):
            name = f"Demo {player}".encode()
            block = empty + b"\0" + empty * 2 + DE_STR + struct.pack("<H", len(name)) + name
            block += struct.pack("<IIII", 2, player, 0, player)
            index = 500 + 100 * player
            raw[index:index + len(block)] = block
        return raw

    def test_owner_is_observed_only_for_one_qualifying_candidate(self):
        for hits, humans, version, expected in (
            (((80, 2, 3),), 2, 68.9, 2), ((), 2, 68.9, None), ((), 1, 68.9, None),
            (((80, 1, 3), (200, 2, 3)), 2, 68.9, None),
            (((80, 1, 3), (200, 8, 3)), 2, 68.9, None),
            (((80, 8, 3),), 2, 68.9, None), (((80, 2, 2),), 2, 68.9, None),
            (((80, 2, 3),), 2, 69.1, None), (((19_999, 2, 3),), 2, 68.9, 2),
            (((20_000, 2, 3),), 2, 68.9, None),
        ):
            with self.subTest(hits=hits, humans=humans, version=version):
                raw = self.header(*hits, humans=humans)
                players = parse_players(raw, version)
                self.assertEqual(len(players), humans)
                self.assertEqual(parse_owner(raw, version, players), expected)
