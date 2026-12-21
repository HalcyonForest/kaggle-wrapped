"""Offline checks for public candidate discovery, scoring and the two-card CLI."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import kaggle_wrapped as w


def finish(i, medal=None, rank=10, year=2020):
    return dict(id=i, slug=f"comp-{i}", title=f"Contest {i}", rank=rank, medal=medal,
                deadline=f"{year}-03-01", teams=100)


def board(i):
    def team(n, *names):
        return dict(teamId=n, teamMembers=[dict(userName=u, progressionOptOut=u == "hidden") for u in names])
    return dict(privateLeaderboard=[dict(teamId=n, rank=9+n) for n in range(1, 5)],
                teams=[team(1, "ME", "mate") if i == 1 else team(1, "ME"),
                       team(2, "Best"), team(3, "hidden"), team(4, "mate") if i != 1 else team(4, "once")])


def anonymous(method, body, auth="", **kwargs):
    assert not auth, "Account credentials forwarded during public matching"
    if method.endswith("/GetLeaderboard"):
        return board(body["competitionId"])
    if method.endswith("/GetProfile"):
        name = body["userName"].lower()
        assert name in ("me", "best"), name
        return dict(userName=name, userId=1 if name == "me" else 2, achievementSummaries=[
            dict(summaryType="USER_ACHIEVEMENT_TYPE_COMPETITIONS", rankCurrent=777)])
    if method.endswith("/GetUserRankingHistory"):
        return {"rankingPositions": [dict(achievementTime="2020-12-30", competitionsRanking=body["userId"]*100),
                                     dict(achievementTime="2021-01-01", competitionsRanking=1)]}
    if method.endswith("/GetUserActivity"):
        return {}
    raise AssertionError(method)


def results(uid, **kwargs):
    return [finish(1, "SILVER", rank=uid*10), finish(2), finish(3), finish(4, "GOLD", year=2021)]


class TwinTest(unittest.TestCase):
    def test_distance_is_local_and_privacy_aware(self):
        def distance(pair):
            return w.twin_distance(pair, list(map(w.public_bio, pair)))
        a = dict(country="United States", city="New York", organization="NDA")
        b = dict(country="United Kingdom", city="London", organization="Institute", occupation="Student")
        self.assertIsNone(w.public_bio(a)["organization"])
        self.assertEqual(w.public_bio(b)["organization"], "Institute")
        self.assertEqual(distance([a, b]), {"basis": "cities", "km": 5570})
        self.assertEqual(distance([a, dict(b, city="")])["basis"], "capitals")
        self.assertIsNone(distance([a, dict(b, locationSharingOptOut=True)]))
        self.assertIsNone(distance([a, dict(a, city="")]))
        self.assertIsNone(distance([a, dict(b, country="")]))
        self.assertEqual(distance([a, a]), {"basis": "cities", "km": 0})

    def test_same_team_or_unverified_tie_outside_sample(self):
        own = {"comp-9": finish(9, year=2019)}
        other = [finish(9, year=2019)]
        self.assertTrue(w.team_conflict(own, other, set(), "2020-12-31"))
        self.assertFalse(w.team_conflict(own, other, {"comp-9"}, "2020-12-31"))
        self.assertFalse(w.team_conflict(own, other, set(), "2018-12-31"))
        own["comp-9"]["team_id"] = 7
        other[0].update(team_id=7, rank=14)
        self.assertTrue(w.team_conflict(own, other, set(), "2020-12-31"))
        other[0].update(team_id=8, rank=10)
        self.assertFalse(w.team_conflict(own, other, set(), "2020-12-31"))

    @patch.object(w, "post", side_effect=anonymous)
    def test_prior_teammate_cannot_win(self, post):
        def history(uid, **kwargs):
            return results(uid) + [finish(9, year=2019)]
        with patch.object(w, "profile_results", side_effect=history):
            data = w.collect("me", "", 2020, None)
        self.assertEqual(len(data["finished"]), 3)
        self.assertEqual(data["twin"]["reason"], "no_match")

    def test_similar_percentiles_improve_match(self):
        left = {"a": finish(1), "b": finish(2)}
        close = {"a": finish(1, rank=11), "b": finish(2, rank=13)}
        far = {"a": finish(1, rank=80), "b": finish(2, rank=90)}
        self.assertGreater(w.twin_similarity(left, close, [5, 5])["score"],
                           w.twin_similarity(left, far, [5, 5])["score"])

    @patch.object(w, "profile_results", side_effect=results)
    def test_id_lookup_and_identity_validation(self, profiles):
        def by_id(method, body, auth="", **kwargs):
            if method.endswith("GetLeaderboard"):
                result = board(body["competitionId"])
                for team in result["teams"]:
                    for member in team["teamMembers"]:
                        member["userId"] = {"ME":1,"Best":2,"hidden":3,"mate":4,"once":5}[member["userName"]]
                return result
            if method.endswith("GetProfile"):
                self.assertIn("userId", body)
                uid = body["userId"]
                return dict(userId=uid, userName={1:"me", 2:"renamed"}[uid])
            return anonymous(method, body, auth, **kwargs)
        with patch.object(w, "post", side_effect=by_id):
            data = w.collect(1, "", 2020, None)
        self.assertEqual(data["username"], "me")
        self.assertEqual(data["twin"]["username"], "renamed")
        with patch.object(w, "post", return_value={"userId":99,"userName":"wrong"}):
            with self.assertRaises(w.KaggleError):
                w.collect(1, "", 2020, None)

    def test_scoring_and_highlight(self):
        left = {"a": finish(1, "GOLD"), "b": finish(2, "BRONZE")}
        right = {"a": finish(1, "GOLD", 20), "b": finish(2), "c": finish(3, "SILVER")}
        match = w.twin_similarity(left, right, [10, 20])
        level = 1 - (.2**.5 - .1**.5) / 2
        self.assertAlmostEqual(match["score"], .45 * 2/3 + .20/2 + .15/2 + .20*level)
        self.assertEqual(match["ahead"], [1, 0])
        self.assertEqual(match["highlight"]["medal"], "GOLD")
        self.assertEqual(match["highlight"]["ranks"], [10, 20])
        self.assertIsNone(w.twin_similarity(left, {"a": finish(1)}, [10, 10]))

    def test_unranked_and_no_medals(self):
        left = {"a": finish(1), "b": finish(2)}
        right = {**left, "c": finish(3)}
        self.assertAlmostEqual(w.twin_similarity(left, right, [None, 42])["score"], 50/65)
        self.assertAlmostEqual(w.twin_similarity(left, right, [5, 5])["score"], 70/85)

    def test_insufficient_data_never_requests_boards(self):
        with patch.object(w, "post", side_effect=AssertionError):
            for rows, reason in [(None, "missing_results"), ([], "too_few"), ([finish(1)], "too_few")]:
                self.assertEqual(w.find_twin({"finished": rows}, {})["reason"], reason)
            self.assertEqual(w.find_twin({}, {"progressionOptOut": True})["reason"], "opted_out")

    def test_candidate_limit_and_deterministic_ties(self):
        positions = {f"user{i:02}": (.1, None) for i in reversed(range(80))}
        boards = [({"user00"}, positions), (set(), positions)]
        self.assertEqual(w.twin_shortlist(boards, {m: 0 for m in w.MEDALS}),
                         [f"user{i:02}" for i in range(1, w.TWIN_PROFILES + 1)])

    @patch.object(w, "profile_results", side_effect=results)
    @patch.object(w, "post", side_effect=anonymous)
    def test_interrupted_search_preserves_wrapped(self, post, profiles):
        with tempfile.TemporaryDirectory() as out, patch("builtins.print"), patch.object(
                w, "find_twin", side_effect=KeyboardInterrupt), patch("sys.argv", [
                    "wrapped", "--user", "me", "--year", "2020", "--out", out]):
            with self.assertRaises(KeyboardInterrupt):
                w.main()
            self.assertTrue((Path(out) / "me-2020-public.html").exists())
            saved = json.loads((Path(out) / "me-2020-public.json").read_text())
            self.assertNotIn("twin", saved)
            self.assertEqual(len(saved["finished"]), 3)

    @patch.object(w, "profile_results", side_effect=results)
    @patch.object(w, "post", side_effect=anonymous)
    def test_default_and_offline_cli(self, post, profiles):
        with tempfile.TemporaryDirectory() as out, patch("builtins.print"), patch.object(w, "export_png") as export:
            args = ["wrapped", "--user", "me", "--year", "2020", "--png", "--out", out]
            with patch("sys.argv", args):
                w.main()
            path = Path(out) / "me-2020-public.json"
            match = json.loads(path.read_text())["twin"]
            self.assertEqual(match["username"], "best")
            self.assertEqual(match["ranks"], [100, 200])
            self.assertEqual(match["finishes"], [3, 3])
            self.assertEqual(match["medals"][1]["GOLD"], 0)
            self.assertEqual(match["candidates"], 1)
            self.assertEqual(match["boards"], 3)
            self.assertEqual([c.kwargs["twin"] for c in export.call_args_list], [False, True])
            post.reset_mock()
            export.reset_mock()
            with patch("sys.argv", ["wrapped", "--from-json", str(path), "--png", "--out", out]):
                w.main()
            post.assert_not_called()
            self.assertEqual([c.kwargs["twin"] for c in export.call_args_list], [False, True])
            export.reset_mock()
            with patch("sys.argv", args + ["--wrapped-only"]):
                w.main()
            self.assertNotIn("twin", json.loads(path.read_text()))
            self.assertFalse(any(c.args[0].endswith("GetLeaderboard") for c in post.call_args_list))
            export.assert_called_once_with(path.with_suffix(".html"), twin=False)

    @patch.object(w, "profile_results", side_effect=results)
    def test_outage_and_partial_boards(self, profiles):
        for unavailable in (1, 3):
            def api(method, body, auth="", **kwargs):
                if method.endswith("GetLeaderboard") and body["competitionId"] <= unavailable:
                    raise w.KaggleError("Unavailable")
                if method.endswith("GetProfile") and body["userName"] == "mate":
                    return dict(userName="mate", userId=5, progressionOptOut=True)
                return anonymous(method, body, auth, **kwargs)
            with patch.object(w, "post", side_effect=api):
                data = w.collect("me", "", 2020, None)
            self.assertEqual(len(data["finished"]), 3)
            if unavailable == 1:
                self.assertEqual(data["twin"]["boards"], 2)
                self.assertEqual(data["twin"]["shared"], 3)
            else:
                self.assertEqual(data["twin"], dict(status="unavailable", reason="network"))


if __name__ == "__main__":
    unittest.main()
