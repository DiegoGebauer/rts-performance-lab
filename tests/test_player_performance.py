import unittest
from dataclasses import replace
from datetime import date, timedelta

from rtslab.analysis.player_performance import Filters, Game, ReviewSignals, aggregate, stat
from rtslab.analysis.review_rules import CheckStatus, Verdict


def sample(wins, losses, *, prefix="g", **fields):
    return [Game(f"{prefix}{i}", "synthetic", result=result, **fields)
            for i, result in enumerate(["win"] * wins + ["loss"] * losses)]


class PerformanceTests(unittest.TestCase):
    def test_wilson_and_unknown_results(self):
        result = stat(5, 5, 3)
        self.assertEqual((result.games, result.unknown, result.win_rate), (13, 3, 0.5))
        assert result.low is not None and result.high is not None
        self.assertAlmostEqual(result.low, 0.2366, places=4)
        self.assertAlmostEqual(result.high, 0.7634, places=4)
        empty = stat(0, 0, 3)
        self.assertEqual((empty.win_rate, empty.low, empty.high), (None, None, None))
        self.assertEqual(stat(0, 6).low, 0)
        self.assertEqual(stat(6, 0).high, 1)

    def test_default_filters_and_marginal_results(self):
        games = sample(2, 0, prefix="a", mode="ranked_1v1", build="99")
        games += sample(1, 0, prefix="b", mode="ranked_1v1", build="100")
        games += sample(1, 0, prefix="c", mode="ranked_team", build="100")
        games += sample(4, 0, prefix="d")
        games += [Game("u", None), Game("other", "secondary", mode="ranked_team")]
        report = aggregate(games)
        self.assertEqual(report.filters, Filters("p1", "ranked_1v1", "100", "all"))
        self.assertEqual(report.overall.games, 1)
        self.assertEqual({row.key: row.stat.games for row in report.builds}, {"99": 2, "100": 1})
        self.assertEqual({row.key for row in report.modes}, {"ranked_1v1", "ranked_team"})
        c = report.coverage
        self.assertEqual((c.library_games, c.unidentified, c.other_players, c.filtered_out), (10, 1, 1, 7))
        combined = aggregate(games, Filters(mode="all", build="all"))
        self.assertEqual(combined.overall.games, 8)
        self.assertIn("mixed_patches", combined.warnings)
        self.assertIn("mixed_modes", combined.warnings)
        self.assertIn("ratings_hidden_mixed_modes", combined.warnings)
        self.assertEqual(aggregate(games, Filters(mode="unknown", build="unknown")).overall.games, 4)
        self.assertEqual(aggregate(games, Filters(player="missing")).overall.games, 0)
        self.assertEqual(aggregate(games, Filters(mode="missing")).overall.games, 0)
        self.assertEqual(aggregate(games, Filters(build="missing")).overall.games, 0)
        self.assertEqual(aggregate(games, Filters(map="missing")).overall.games, 0)
        self.assertEqual(aggregate(games, profile="secondary").filters.player, "p2")

    def test_pick_rate_and_multi_openings_compare_to_exclusive_known_rest(self):
        games = sample(0, 5, prefix="a", civ="A", review=ReviewSignals(("x", "y"), "observed_arrival"))
        games += sample(5, 0, prefix="b", civ="B", review=ReviewSignals(("x",), "estimated_arrival"))
        games += sample(5, 0, prefix="c", review=ReviewSignals(("z",), "observed_arrival"))
        games += sample(0, 3, prefix="d")
        report = aggregate(games)
        self.assertEqual([row.pick_rate for row in report.civs], [0.5, 0.5])
        self.assertEqual({row.key: row.stat.games for row in report.openings}, {"x": 10, "y": 5, "z": 5})
        self.assertEqual({(row.civ, row.key) for row in report.civ_openings}, {("A", "x"), ("A", "y"), ("B", "x")})
        y = next(row for row in report.observations if row.key == "y")
        self.assertEqual((y.kind, y.rest_wins, y.rest_losses, y.rest_rate), ("difficulty", 10, 0, 1))
        c = report.coverage
        self.assertEqual((c.opening_observed, c.opening_estimated, c.opening_unknown), (10, 5, 3))

    def test_observation_sample_and_gap_thresholds(self):
        for count, rest, confidence in (
            (4, 10, None), (5, 4, None), (5, 10, "exploratory"), (9, 10, "exploratory"),
            (10, 9, "exploratory"), (10, 10, "consistent"),
        ):
            with self.subTest(count=count, rest=rest):
                games = sample(count, 0, prefix="a", map="A") + sample(0, rest, prefix="b", map="B")
                report = aggregate(games)
                a = next((row for row in report.observations if row.key == "A"), None)
                self.assertEqual(a.confidence if a else None, confidence)
                self.assertEqual(report.groups_examined, 2 if confidence else 0)
        for wins in (10, 11):
            with self.subTest(wins=wins):
                games = sample(wins, 20 - wins, prefix="a", opponent_civ="A")
                games += sample(8, 12, prefix="b", opponent_civ="B")
                report = aggregate(games)
                self.assertEqual(report.groups_examined, 2)
                self.assertEqual(len(report.observations), 2 if wins == 11 else 0)
                self.assertTrue(all(row.confidence == "exploratory" for row in report.observations))

    def test_underused_uses_pick_rate_relative_to_played_civs(self):
        games = sample(9, 1, prefix="a", civ="A") + sample(2, 13, prefix="b", civ="B")
        first, second = aggregate(games).observations
        self.assertEqual((first.kind, second.kind), ("difficulty", "underused"))
        self.assertEqual(second.confidence, "consistent")
        tied = sample(9, 1, prefix="a", civ="A") + sample(2, 8, prefix="b", civ="B")
        self.assertIn("strength", {row.kind for row in aggregate(tied).observations})

    def test_habit_count_share_and_review_windows(self):
        flag: tuple[str, Verdict] = ("finding.age_followthrough", "improvement")
        strength: tuple[str, Verdict] = ("finding.age_window", "strength")
        sparse: tuple[str, Verdict] = ("finding.early_military_gap", "improvement")
        games = []
        for i in range(35):
            checks: tuple[tuple[str, Verdict, CheckStatus], ...] = (
                (*flag, "flagged" if i in (0, 1, 10, 11, 12) else "insufficient" if i >= 30 else "clear"),
                (*strength, "flagged" if i < 3 else "clear" if i < 8 else "no_opportunity"),
                (*sparse, "flagged" if i < 3 else "clear" if i == 3 else "no_opportunity"),
            )
            flags: frozenset[tuple[str, Verdict]] = frozenset(
                (id_, verdict) for id_, verdict, status in checks if status == "flagged")
            games.append(Game(str(i), "synthetic", played_at=(date(2026, 1, 1) + timedelta(days=i)).isoformat(),
                              review=ReviewSignals(flags=flags, reviewed=True, checks=checks)))
        games.append(Game("unreviewed", "synthetic", review=ReviewSignals(flags=frozenset({flag}))))
        report = aggregate(games)
        self.assertEqual(report.coverage.reviewed, 35)
        habit, positive = report.habits
        self.assertEqual((habit.flagged, habit.evaluable, habit.insufficient, habit.share), (5, 30, 5, 5 / 30))
        self.assertEqual((habit.recent_flagged, habit.earlier_flagged), (3, 2))
        self.assertEqual((habit.recent_evaluable, habit.earlier_evaluable), (20, 10))
        shorter = aggregate(games[:29]).habits[0]
        self.assertIsNone(shorter.recent_evaluable)
        self.assertIsNone(shorter.earlier_flagged)
        self.assertEqual((positive.finding_id, positive.evaluable, positive.share), (strength[0], 8, 3 / 8))
        stats = {(rule.id, rule.verdict): rule for rule in report.rules}
        self.assertEqual((stats[sparse].evaluable, stats[sparse].flagged, stats[sparse].no_opportunity), (4, 3, 31))
        self.assertEqual(stats[strength].no_opportunity, 27)
        self.assertEqual(stats[flag].insufficient, 5)

    def test_review_moments_are_not_habits_or_rule_coverage(self):
        moment = ("finding.counter_upgrade_late", "context", "flagged")
        games = [Game(str(i), "synthetic", played_at=(date(2026, 1, 1) + timedelta(days=i)).isoformat(),
                      review=ReviewSignals(reviewed=True, checks=(moment,))) for i in range(30)]
        report = aggregate(games)
        self.assertEqual(report.habits, [])
        self.assertEqual([rule for rule in report.rules if rule.verdict == "context"], [])

    def test_timeline_iso_week_month_boundary_and_ratings(self):
        games = [Game("a", "synthetic", played_at="2021-01-01T12:00:00", rating=1000, mode="ranked_1v1"),
                 Game("b", "synthetic", played_at="2021-05-01T12:00:00", rating=1100, mode="ranked_1v1"),
                 Game("c", "synthetic", rating=900, mode="ranked_1v1")]
        report = aggregate(games)
        self.assertEqual(report.timeline.period, "week")
        self.assertEqual([row.key for row in report.timeline.points], ["2020-W53", "2021-W17"])
        self.assertEqual((report.coverage.dated, report.coverage.rated), (2, 3))
        self.assertEqual([point.rating for point in report.ratings], [1000, 1100])
        games[1] = replace(games[1], played_at="2021-05-02T12:00:00")
        monthly = aggregate(games)
        self.assertEqual(monthly.timeline.period, "month")
        self.assertEqual([row.key for row in monthly.timeline.points], ["2021-01", "2021-05"])
        games[1] = replace(games[1], mode="ranked_team")
        self.assertEqual(aggregate(games, Filters(mode="all")).ratings, [])
