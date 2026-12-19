"""Offline regression tests. No Kaggle credentials, network, or browser profile required."""

from collections import Counter
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import kaggle_wrapped as wrapped
import build_single


class WrappedTests(unittest.TestCase):
    @patch("kaggle_wrapped.time.sleep")
    @patch("kaggle_wrapped.build_opener")
    def test_truncated_gzip_and_rate_limit_retry_then_recover(self, opener, sleep):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.headers.get.side_effect = ["gzip", None, None]
        response.read.side_effect = [b"\x1f\x8b", b'{"code":"429"}', b'{"userId":42}']
        self.assertEqual(wrapped.post("test", {}), {"userId": 42})
        self.assertEqual(sleep.call_count, 2)
        response.headers.get.side_effect = [None]
        response.read.side_effect = [b'{"code":7,"message":"failure"}']
        with self.assertRaises(wrapped.KaggleError):
            wrapped.post("test", {})

    @patch("kaggle_wrapped.post")
    def test_optional_profile_failures_keep_valid_sections(self, post):
        profile = {"userName": "me", "userId": 1}
        day = {"date": "2020-01-01", "totalSubmissionsCount": 3}
        post.side_effect = [profile, {"rankingPositions": [{}]}, {"documents": [{}]},
                            {"activities": [day]}]
        data = wrapped.collect("https://www.kaggle.com/me/", "", 2020, None)
        self.assertEqual(data["username"], "me")
        self.assertEqual(data["total"], 3)
        self.assertIsNone(data["medal_counts"])
        self.assertIsNone(data["ranking"]["peak"])
        rank = {"achievementTime": "2020-04-01", "competitionsRanking": 5}
        post.side_effect = [profile, {"rankingPositions": [rank]}, {"unexpected": 1}, {"changed": True}]
        data = wrapped.collect("@me", "", 2020, None)
        self.assertEqual(data["ranking"]["peak"]["rank"], 5)
        self.assertIsNone(data["finished"])
        self.assertIsNone(data["total"])
        self.assertTrue(data["activity_limited"])

    def test_best_finish_is_minimum_percentage_even_in_an_old_snapshot(self):
        small = dict(rank=17, teams=20, deadline="2020-01-03", slug="small", medal=None)
        large = dict(rank=19, teams=6299, deadline="2020-01-04", slug="large", medal="GOLD")
        other = dict(rank=1, teams=9999, deadline="2021-01-01", slug="later", medal="GOLD")
        report = wrapped.summarize("me", "2020-01-01", "2020-12-31", {}, [], [],
                                   [small, other, large], None, None, [])
        winner = report["best_finish"]
        self.assertEqual(winner["slug"], "large")
        self.assertEqual(winner["percent_label"], "0.30%")
        self.assertAlmostEqual(winner["top_percent"], 100 * 19 / 6299)
        self.assertEqual(len(report["finished"]), 2)
        report["best_finish"] = small
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "old.json"
            path.write_text(json.dumps(report), encoding="utf-8")
            self.assertEqual(wrapped.read_report(path, 2020)["best_finish"], winner)

    def test_percentage_uses_exact_fractions_and_valid_field_sizes(self):
        def row(rank, teams):
            return dict(rank=rank, teams=teams, deadline="2020-01-01", slug="test")

        def winner(rows):
            result = wrapped.best_finish(rows)
            assert result is not None
            return result

        invalid = [row(0, 100), row(1, None), row(1, 0), row(31, 30)]
        self.assertIsNone(wrapped.best_finish(invalid))
        self.assertIsNone(wrapped.best_finish(None))
        self.assertEqual(winner(invalid + [row(1, 23), row(60, 1899)])["rank"], 60)
        self.assertEqual(winner([row(1, 100), row(2, 200)])["rank"], 2)
        # Both display 0.30%, but the smaller field wins on the unrounded ratio.
        self.assertEqual(winner([row(3, 1000), row(19, 6299)])["rank"], 3)
        self.assertEqual(winner([row(1, 20000)])["percent_label"], "<0.01%")

    @patch("kaggle_wrapped.post")
    def test_both_utc_midnights_and_timezone_offsets(self, post):
        stamps = [
            "2025-12-31T23:59:59.999999999Z", "2026-01-01T00:00:00Z",
            "2025-12-31T23:15:00-02:00", "2026-12-31T23:59:59.999999999Z",
            "2027-01-01T00:01:00+03:00", "2027-01-01T00:00:00Z",
        ]
        post.side_effect = [
            {"competitions": [{"ref": "open", "enabledDate": stamps[4]},
                              {"ref": "next", "enabledDate": stamps[5]}]}, {},
            {"submissions": [dict(date=s, ref=i, submittedByRef="me", status="COMPLETE")
                             for i, s in enumerate(stamps)]}
        ]
        self.assertEqual(wrapped.entered_competitions("fake", "2026-12-31"), {"open": "open"})
        yearly = wrapped.submissions("open", "me", "fake", "2026-01-01", "2026-12-31")
        expected = {"2026-01-01": 2, "2026-12-31": 2}
        self.assertEqual(yearly["attempts"], expected)
        activity = [dict(date=s, totalSubmissionsCount=1) for s in stamps]
        self.assertEqual(wrapped.activity_counts(activity, "2026-01-01", "2026-12-31"),
                         (set(expected), expected))

    @patch("kaggle_wrapped.post")
    def test_current_year_ends_today_and_titles_do_not_choose_the_year(self, post):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return cls(2026, 12, 16, 18, 0, tzinfo=timezone.utc)

        def result(slug, deadline):
            return dict(slug=slug, id=1, title=slug, medal="BRONZE",
                        competitionDocument=dict(participantUserId=1, deadline=deadline, teamRank=2))

        post.side_effect = [
            {"userId": 1, "userName": "me"},
            {"rankingPositions": [dict(achievementTime="2026-12-17", competitionsRanking=1)]},
            {"documents": [result("contest-2025", "2026-01-01"),
                           result("contest-2026", "2027-01-01"), result("later", "2026-12-17")]},
            {"activities": [dict(date=s, totalSubmissionsCount=1) for s in
                            ("2025-12-31", "2026-01-01", "2026-12-16", "2026-12-17")]},
        ]
        with patch.object(wrapped, "datetime", Clock):
            out = wrapped.collect("me", "", 2026, None)
            with self.assertRaises(ValueError):
                wrapped.collect("me", "", 2027, None)
        self.assertEqual((out["start"], out["end"]), ("2026-01-01", "2026-12-16"))
        self.assertEqual(out["activity_dates"], ["2026-01-01", "2026-12-16"])
        self.assertEqual(out["streak"]["days"], 1)
        self.assertIsNone(out["ranking"]["last"])
        self.assertEqual([c["slug"] for c in out["medals"]], ["contest-2025"])

    @patch("kaggle_wrapped.credentials", side_effect=AssertionError("No auth in public mode"))
    @patch("kaggle_wrapped.post")
    def test_public_cli_never_reads_credentials(self, post, credentials):
        post.side_effect = [{"userName": "me", "userId": 1}, {}, {}, {}]
        with tempfile.TemporaryDirectory() as out, patch("builtins.print"), patch(
                "sys.argv", ["wrapped", "--year", "2020", "--user", "me", "--out", out]):
            wrapped.main()
            self.assertTrue((Path(out) / "me-2020-public.html").is_file())
        credentials.assert_not_called()

    def test_streak_counts_days_handles_leap_year_and_breaks_ties_by_earliest(self):
        self.assertEqual(wrapped.longest_streak([]), {"days": 0, "start": None, "end": None})
        days = ["2024-04-02", "2024-04-01", "2024-03-01", "2024-02-28",
                "2024-02-29", "2024-04-03", "2024-04-03"]
        self.assertEqual(wrapped.longest_streak(days),
                         {"days": 3, "start": "2024-02-28", "end": "2024-03-01"})

    def test_profile_dates_and_missing_ranking(self):
        ranking = wrapped.ranking_series([
            {"achievementTime": "2026-12-16T00:00:00Z", "competitionsRanking": 23},
            {"achievementTime": "2026-01-01T00:00:00Z", "kernelRanking": 1},
            {"achievementTime": "2026-01-03T00:00:00Z", "competitionsRanking": 30},
            {"achievementTime": "2026-01-04T00:00:00Z", "competitionsRanking": 0},
            {"achievementTime": "2026-04-01T00:00:00Z", "competitionsRanking": 18},
            {"achievementTime": "2025-12-31T00:00:00Z", "competitionsRanking": 1},
            {"achievementTime": "2026-12-31T00:00:00Z", "competitionsRanking": 2},
        ], "2026-01-01", "2026-12-16")
        self.assertEqual(ranking["first"], {"day": "2026-01-03", "rank": 30})
        self.assertEqual(ranking["peak"]["rank"], 18)
        self.assertEqual(ranking["last"]["rank"], 23)
        self.assertIsNone(wrapped.ranking_series([], "2024", "2025")["peak"])

    @patch("kaggle_wrapped.post")
    def test_own_attempts_paged_deduplicated_utc(self, post):
        def row(ref, stamp, who: str | None = "me", status="COMPLETE"):
            return dict(ref=ref, date=stamp, submittedByRef=who, status=status)

        duplicate = row(1, "2026-01-01T00:05:00.1112223Z")
        post.side_effect = [
            {"submissions": [duplicate, row(2, "2026-01-02T12:00:00Z", "teammate"),
                             row(3, "2026-01-01T00:01:00+01:00")], "nextPageToken": "second"},
            {"submissions": [duplicate, row(4, "2026-01-02T00:00:00Z", "ME", "ERROR"),
                             row(5, "2027-01-01T00:00:00Z"), row(6, "2026-04-01T10:00:00Z", None)]},
        ]
        out = wrapped.submissions("quiz", "me", "fake", "2026-01-01", "2026-12-31")
        self.assertEqual(out["attempts"], {"2026-01-01": 1, "2026-01-02": 1})
        self.assertEqual(out["successful"], {"2026-01-01": 1})
        self.assertEqual((out["teammates"], out["unknown"]), (1, 1))
        self.assertEqual(post.call_args.args[1]["pageToken"], "second")

    @patch("kaggle_wrapped.post")
    def test_competition_pages_and_loop_guard(self, post):
        first = {"competitions": [{"ref": "https://www.kaggle.com/competitions/abc", "title": "ABC"}]}
        second = {"competitions": [{"ref": "xyz", "enabledDate": "2027-01-01"}, {"ref": "def"}]}
        post.side_effect = [first, second, {}]
        self.assertEqual(wrapped.entered_competitions("fake", "2026-12-31"), {"abc": "ABC", "def": "def"})
        self.assertEqual([c.args[1]["page"] for c in post.call_args_list], [1, 2, 3])
        post.side_effect = [first, first]
        with self.assertRaises(wrapped.KaggleError):
            wrapped.entered_competitions("fake", "2026-12-31")
        post.side_effect = [{"nextPageToken": "loop"}] * 2
        with self.assertRaises(wrapped.KaggleError):
            list(wrapped.pages("method", {}, "documents"))

    def test_top_percentage_uses_current_competitions_pool_only(self):
        today = datetime.now(timezone.utc).date()
        summary: dict = dict(summaryType="USER_ACHIEVEMENT_TYPE_COMPETITIONS", rankCurrent=3, rankOutOf=2000)
        profile = dict(achievementSummaries=[dict(summaryType="OTHER", rankCurrent=1), summary])

        def ranking(end):
            return wrapped.summarize("sample", end[:4]+"-01-01", end, profile, [], [],
                                     None, None, None, [])["ranking"]

        self.assertAlmostEqual(ranking(today.isoformat())["top_percent"], 0.15)
        self.assertNotIn("top_percent", ranking("2020-12-31"))
        for total in (None, 0, 2, "invalid"):
            summary["rankOutOf"] = total
            self.assertNotIn("top_percent", ranking(today.isoformat()))

    def test_best_finish_compares_percentages_across_all_categories(self):
        community = dict(category="COMMUNITY", rank=1, teams=23, deadline="2020-01-01")
        featured = dict(category="FEATURED", rank=19, teams=6299, deadline="2020-03-01")
        research = dict(category="RESEARCH", rank=18, teams=40, deadline="2020-03-01")
        self.assertIsNone(wrapped.best_finish([]))
        for rows, expected in (([community, featured, research], "FEATURED"),
                               ([community, research], "COMMUNITY")):
            winner = wrapped.best_finish(rows)
            assert winner is not None
            self.assertEqual(winner["category"], expected)

    def test_offline_report_refreshes_best_finish_without_reordering_results(self):
        results = [dict(category="COMMUNITY", rank=2, teams=20, deadline="2020-01-03", medal=None),
                   dict(category="FEATURED", rank=5, teams=1000, deadline="2020-01-03", medal="GOLD")]
        data = wrapped.summarize("sample", "2020-01-01", "2020-12-31", {}, [], [],
                                 results, None, None, [])
        self.assertEqual(data["best_finish"]["top_percent"], 0.5)
        data["best_finish"] = results[0]
        with tempfile.TemporaryDirectory() as directory:
            _, snapshot = wrapped.write_report(data, Path(directory))
            refreshed = wrapped.read_report(snapshot, None)
        self.assertEqual(refreshed["best_finish"]["top_percent"], 0.5)
        self.assertEqual(refreshed["finished"], results)

    def test_distinct_participations_medals_and_days(self):
        profile_days = [{"date": "2026-01-01", "totalDiscussionsCount": 2},
                        {"date": "2026-02-02", "totalSubmissionsCount": 3},
                        {"date": "2026-01-02", "totalSubmissionsCount": 0}]
        results = [
            dict(slug="team-only", deadline="2026-01-09", rank=1, teams=500, medal=None),
            dict(slug="mine", deadline="2026-01-03", rank=4, teams=100, medal="SILVER"),
            dict(slug="last", deadline="2025-12-31", rank=3, medal="GOLD"),
            dict(slug="open", deadline="2027-01-20", rank=1, medal=None),
        ]
        personal = dict(attempts=Counter({"2026-02-02": 3, "2026-02-03": 2}),
                        successful=Counter({"2026-02-02": 2}), partial=False,
                        contests=[dict(count=0), dict(count=3), dict(count=2)])
        report = wrapped.summarize("me", "2026-01-01", "2026-12-31", {}, [], profile_days,
                                   results, personal, 17, [])
        self.assertEqual(report["entered_with_submissions"], 2)
        self.assertEqual(report["including_teammates"], 3)
        self.assertEqual(len(report["finished"]), 2)
        self.assertEqual(report["medal_counts"], {"GOLD": 0, "SILVER": 1, "BRONZE": 0})
        self.assertEqual(report["best_finish"]["rank"], 1)
        self.assertEqual((report["active_days"], report["visit_days"]), (3, 17))
        self.assertEqual((report["streak"]["days"], report["successful_streak"]["days"]), (2, 1))

    @patch("kaggle_wrapped.post")
    def test_public_old_year_does_not_invent_zero(self, post):
        post.side_effect = [{"userName": "me", "userId": 1}, {}, {}, {}]
        out = wrapped.collect("me", "", 2012, None)
        self.assertIsNone(out["active_days"])
        self.assertIsNone(out["visit_days"])
        self.assertIsNone(out["entered_with_submissions"])
        self.assertIsNone(out["streak"])
        self.assertIsNone(out["total"])
        self.assertTrue(out["submissions_limited"])
        self.assertTrue(all(len(c.args) == 2 or not c.args[2] for c in post.call_args_list))

    def test_local_report_safe_embedded_json(self):
        report = {"username": "me", "mode": "account", "start": "2026-01-01",
                  "title": "</script><script>bad()</script>"}
        with tempfile.TemporaryDirectory() as directory:
            html, data = wrapped.write_report(report, Path(directory))
            markup = html.read_text(encoding="utf-8")
            self.assertNotIn(report["title"], markup)
            self.assertIn('href="https://t.me/pseudolabeling"', markup)
            self.assertLess(markup.index('id="community"'), markup.index('id="user"'))
            self.assertEqual(json.loads(data.read_text(encoding="utf-8")), report)

    def test_creator_link_is_separate_from_report_owner(self):
        template = wrapped.report_template()
        self.assertIn('href="https://x.com/mistyotter_ai"', template)
        self.assertIn('<span>@mistyotter_ai</span>', template)
        self.assertIn('id="user"', template)
        self.assertIn('drawCredit(g);', template)

    def test_standalone_file_offline_has_the_same_templates_and_no_local_imports(self):
        data = wrapped.summarize("sample", "2020-01-01", "2020-12-31", {}, [],
                                 [dict(date="2020-01-03", totalSubmissionsCount=1)], [], None, None, [])
        with tempfile.TemporaryDirectory() as directory:
            tmp = Path(directory)
            html, summary = wrapped.write_report(data, tmp)
            script = tmp / "standalone.py"
            script.write_text(build_single.build(), encoding="utf-8")
            result = subprocess.run([sys.executable, "-I", str(script), "--from-json", str(summary),
                                     "--year", "2020", "--out", str(tmp / "out")],
                                    cwd=tmp, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual((tmp / "out" / html.name).read_bytes(), html.read_bytes())
            self.assertEqual((tmp / "out" / summary.name).read_bytes(), summary.read_bytes())

    def test_offline_report_rejects_mismatched_year_and_out_of_period_activity(self):
        data = wrapped.summarize("sample", "2020-01-01", "2020-12-31", {}, [], [], [], None, None, [])
        with tempfile.TemporaryDirectory() as directory:
            _, summary = wrapped.write_report(data, Path(directory))
            with self.assertRaises(ValueError):
                wrapped.read_report(summary, 2021)
            data["activity_dates"] = ["2019-12-31"]
            _, summary = wrapped.write_report(data, Path(directory))
            with self.assertRaises(ValueError):
                wrapped.read_report(summary, 2020)

    def test_png_export_is_optional_when_no_browser_is_installed(self):
        with patch("kaggle_wrapped.shutil.which", return_value=None):
            self.assertIsNone(wrapped.export_png(Path("report.html")))


if __name__ == "__main__":
    unittest.main()
