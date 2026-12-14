"""Selección por metadatos y bootstrap del Benchmark Dataset, con datos sintéticos."""

import unittest

from scripts import benchmark_sage


def game(prefix, map_name="arabia", elos=(1800, 1900), civs=("Franks", "Mayans"), names=None, minutes=20):
    names = names or (f"Player_a{prefix}", f"Player_b{prefix}")
    return dict(gameName=f"{prefix}_x", isRanked=True, mapName=map_name, durationMs=minutes * 60_000,
                players=[dict(name=n, elo=e, civName=c) for n, e, c in zip(names, elos, civs)],
                paths=dict(aoe2rec=f"aoe2rec/{prefix}", export={"60000": dict(parquet=f"export/{prefix}.parquet")}))


class SelectionTest(unittest.TestCase):
    def test_excludes_used_matches_players_and_short_games(self):
        games = [
            game("01328", names=("Player_seen", "Player_other")),
            game("10001", names=("Player_seen", "Player_x")),
            game("10002", minutes=10),
            game("10003"),
        ]
        chosen = benchmark_sage.select(games, quota=dict(arabia=("low",)))
        self.assertEqual([r["prefix"] for r in chosen], ["10003"])
        self.assertNotIn("name", str(chosen))

    def test_is_deterministic_prefers_low_elo_and_never_repeats_a_player(self):
        games = [game("10001", elos=(1500, 1500)), game("10002", elos=(1900, 1900)),
                 game("10003", elos=(2400, 2400), names=("Player_a10001", "Player_c")),
                 game("10004", elos=(2400, 2400))]
        quota = dict(arabia=("low", "high"))
        first = benchmark_sage.select(games, quota=quota)
        self.assertEqual([r["prefix"] for r in first], ["10001", "10004"])
        self.assertEqual(first, benchmark_sage.select(list(reversed(games)), quota=quota))

    def test_fallback_labels_do_not_block_other_matches(self):
        games = [game("10001", names=("Player1", "Player2")), game("10002", names=("Player1", "Player2"))]
        self.assertEqual(len(benchmark_sage.select(games, quota=dict(arabia=("low", "low")))), 2)


class BootstrapTest(unittest.TestCase):
    def test_resamples_matches_and_reports_how_often_the_gate_holds(self):
        def summarize(items):
            share = sum(items) / len(items)
            return dict(metric=dict(value=share, **{"pass": share >= .5}), verdict="go" if share >= .5 else "no_go",
                        label="arabia")

        result = benchmark_sage.bootstrap([1, 1, 1, 0], summarize, resamples=200, seed=1)
        self.assertEqual(result["n_matches"], 4)
        self.assertEqual(result["point"]["metric.value"], .75)
        low, high = result["ci95"]["metric.value"]
        self.assertTrue(0 <= low < high <= 1)
        self.assertEqual(result["pass_rate"]["metric.pass"], result["pass_rate"]["verdict"])
        self.assertTrue(.5 < result["pass_rate"]["verdict"] < 1)
        self.assertNotIn("label", result["point"])
        self.assertEqual(result, benchmark_sage.bootstrap([1, 1, 1, 0], summarize, resamples=200, seed=1))


if __name__ == "__main__":
    unittest.main()
