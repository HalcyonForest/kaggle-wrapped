#!/usr/bin/env python3
"""Kaggle Wrapped. Python 3.10+, standard library only. All dates are UTC."""

from __future__ import annotations

import argparse
import base64
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from fractions import Fraction
import gzip
import http.client
import json
import math
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
import unicodedata
import zlib
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

HERE = Path(__file__).resolve().parent
API = "https://api.kaggle.com/v1/"
WEB = "https://www.kaggle.com/api/i/"
COMPETITIONS = "competitions.CompetitionApiService/"
MEDALS = {"GOLD": "Золото", "SILVER": "Серебро", "BRONZE": "Бронза"}


class KaggleError(Exception):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        # Never forward the authorization header or introspection body elsewhere.
        return None


def post(method: str, body: dict, auth: str = "", *, deadline=None) -> dict:
    """Only authenticated calls go to api.kaggle.com. Web profile calls are anonymous."""
    headers = {"Content-Type": "application/json", "Accept-Encoding": "gzip",
               "User-Agent": "KaggleWrapped/1.0"}
    if auth:
        headers["Authorization"] = auth
    request = Request((API if auth else WEB) + method, json.dumps(body).encode(), headers)
    for attempt in range(3):
        timeout = 25 if deadline is None else min(25, deadline - time.monotonic())
        if timeout <= 0:
            raise KaggleError("Digital Twin search timed out.")
        try:
            with build_opener(NoRedirect).open(request, timeout=timeout) as response:
                raw = response.read()
                if response.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise KaggleError(f"{method} вернул ошибку.")
                code = str(data.get("code", 0))
                if code in {"429", "500", "502", "503", "504"} and attempt < 2:
                    raise OSError("Transient Kaggle error")
                if data.get("error") or code not in {"0", "200"}:
                    raise KaggleError(f"{method} returned an error.")
                return data
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 2:
                raise KaggleError(f"{method} · HTTP {exc.code}") from None
        except (OSError, http.client.HTTPException, ValueError, EOFError, zlib.error) as exc:
            if attempt == 2:
                raise KaggleError(f"{method} · {type(exc).__name__}") from None
        time.sleep(2 ** attempt)
    raise AssertionError("unreachable")


def credentials() -> tuple[str, str]:
    config = Path(os.getenv("KAGGLE_CONFIG_DIR", "~/.kaggle")).expanduser()
    username, key = os.getenv("KAGGLE_USERNAME"), os.getenv("KAGGLE_KEY")
    token = os.getenv("KAGGLE_API_TOKEN", "").strip()
    if not token and not (username and key) and (config / "access_token").is_file():
        token = (config / "access_token").read_text().strip()
    if not token and not (username and key) and (config / "kaggle.json").is_file():
        legacy = json.loads((config / "kaggle.json").read_text())
        username, key = legacy.get("username"), legacy.get("key")
    if not token and username and key:
        return username, "Basic " + base64.b64encode(f"{username}:{key}".encode()).decode()
    if not token and shutil.which("kaggle"):
        result = subprocess.run(["kaggle", "-W", "auth", "print-access-token"],
                                capture_output=True, text=True, timeout=30)
        if result.returncode == 0:
            token = result.stdout.strip()
    if not token or any(char.isspace() for char in token):
        raise KaggleError("Нужен токен Kaggle или --user ИМЯ для публичного отчёта.")
    return token_identity(token)


def token_identity(token: str) -> tuple[str, str]:
    auth = "Bearer " + token
    identity = post("security.OAuthService/IntrospectToken", {"token": token}, auth)
    if not identity.get("active") or not identity.get("username"):
        raise KaggleError("Kaggle не подтвердил токен. Проверь KAGGLE_API_TOKEN.")
    return identity["username"], auth


def pages(method: str, body: dict, field: str, auth: str = "", *, deadline=None):
    """Search and submissions use opaque page tokens, unlike ListCompetitions."""
    token = ""
    seen = set()
    while True:
        data = post(method, {**body, "pageToken": token}, auth, deadline=deadline)
        if field == "documents" and field not in data and (
                data.get("totalDocuments") or data.keys() - {"nextPageToken", "totalDocuments"}):
            raise KaggleError(f"{method} returned an unexpected response.")
        yield from data.get(field, [])
        token = data.get("nextPageToken")
        if not token:
            return
        if token in seen:
            raise KaggleError(f"{method} повторил страницу.")
        seen.add(token)


def entered_competitions(auth: str, until: str) -> dict[str, str]:
    # Kaggle currently returns 20 items and no token even for pageSize=200.
    entered = {}
    seen = set()
    page = 1
    while True:
        data = post(COMPETITIONS + "ListCompetitions", {"group": 1, "page": page, "sortBy": 4}, auth)
        rows = data.get("competitions", [])
        if not rows:
            return entered
        before = len(seen)
        for row in rows:
            slug = row["ref"].rstrip("/").split("/")[-1]
            seen.add(slug)
            # Old competitions may still accept late submissions.
            if not row.get("enabledDate") or utc_day(row["enabledDate"]) <= until:
                entered[slug] = row.get("title") or slug
        if len(seen) == before:
            raise KaggleError("Kaggle повторил страницу соревнований.")
        page += 1


def utc_day(stamp: str) -> str:
    # The API can send nanoseconds. Python 3.10 only accepts 3 or 6 digits.
    stamp = re.sub(r"(?<=\d{2}:\d{2}:\d{2})\.\d+", "", stamp)
    moment = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.astimezone(timezone.utc).date().isoformat()


def submissions(slug: str, username: str, auth: str, start: str, end: str) -> dict:
    own, complete = Counter(), Counter()
    others = unknown = 0
    seen = set()
    for row in pages(COMPETITIONS + "ListSubmissions",
                     {"competitionName": slug, "pageSize": 200}, "submissions", auth):
        if row["ref"] in seen:
            continue
        seen.add(row["ref"])
        day = utc_day(row["date"])
        if not start <= day <= end:
            continue
        author = (row.get("submittedByRef") or "").rstrip("/").split("/")[-1]
        if not author:
            unknown += 1
        elif author.casefold() != username.casefold():
            others += 1
        else:
            own[day] += 1
            if row.get("status") == "COMPLETE":
                complete[day] += 1
    return dict(attempts=own, successful=complete, teammates=others, unknown=unknown)


def profile_results(user_id: int, *, deadline=None) -> list[dict]:
    # The profile list has the team's result and the actual medal. userRank from
    # ListCompetitions alone cannot distinguish a provisional from a final rank.
    body = {
        "filters": {"documentTypes": ["COMPETITION"], "listType": "LIST_TYPE_USER_PROFILE",
                    "ownerUserId": user_id,
                    "competitionFilters": {"role": "SEARCH_COMPETITIONS_ROLE_PARTICIPANT"}},
        "pageSize": 100,
        "competitionsOrderBy": "SEARCH_COMPETITIONS_ORDER_BY_DEADLINE",
    }
    results = {}
    for row in pages("search.SearchContentService/ListSearchContent", body, "documents", deadline=deadline):
        info = row["competitionDocument"]
        if info.get("participantUserId") != user_id:
            raise KaggleError("Kaggle не подтвердил участника в результатах.")
        slug = row["slug"]
        results[slug] = dict(slug=slug, title=row["title"], id=row["id"], team_id=info.get("teamId"),
                             deadline=utc_day(info["deadline"]), rank=info.get("teamRank") or None,
                             teams=info.get("teamCount"), medal=row.get("medal") if row.get("medal") in MEDALS else None,
                             category=info.get("hostSegment", "").removeprefix("HOST_SEGMENT_"))
    return list(results.values())


def longest_streak(days) -> dict:
    best, first, prev = 0, None, None
    result = {"days": 0, "start": None, "end": None}
    for day in sorted(set(days)):
        current = date.fromisoformat(day)
        if first is None or prev is None or (current - prev).days != 1:
            first = current
        length = (current - first).days + 1
        if length > best:
            best = length
            result = {"days": best, "start": first.isoformat(), "end": day}
        prev = current
    return result


def ranking_series(history: list, start: str, end: str) -> dict:
    positions = {}
    for item in history:
        rank = item.get("competitionsRanking")
        day = utc_day(item["achievementTime"])
        if rank and rank > 0 and start <= day <= end:
            positions[day] = rank
    series = [{"day": day, "rank": rank} for day, rank in sorted(positions.items())]
    return dict(first=series[0] if series else None, last=series[-1] if series else None,
                peak=min(series, key=lambda v: v["rank"], default=None), series=series)


def activity_counts(activities: list, start: str, end: str) -> tuple[set, Counter]:
    active, attempts = set(), Counter()
    for item in activities:
        day = utc_day(item["date"])
        if not start <= day <= end:
            continue
        if any(value for field, value in item.items() if field.endswith("Count")):
            active.add(day)
        if item.get("totalSubmissionsCount"):
            attempts[day] += item["totalSubmissionsCount"]
    return active, attempts


def personal_stats(auth: str, username: str, start: str, end: str, warnings: list) -> dict:
    entered = entered_competitions(auth, end)
    attempts, successful = Counter(), Counter()
    contests = []
    errors = []

    def fetch(slug):
        try:
            return submissions(slug, username, auth, start, end)
        except (KaggleError, KeyError, ValueError, TypeError) as exc:
            return str(exc) if isinstance(exc, KaggleError) else "формат данных изменился"

    print(f"Проверяю историю сабмитов. Соревнований в списке — {len(entered)}.", file=sys.stderr)
    with ThreadPoolExecutor(4) as pool:
        for slug, result in zip(entered, pool.map(fetch, entered)):
            if isinstance(result, str):
                errors.append(f"{slug} ({result})")
                continue
            if result["unknown"]:
                errors.append(f"{slug} (есть сабмиты без автора)")
            attempts.update(result["attempts"])
            successful.update(result["successful"])
            if result["attempts"] or result["teammates"]:
                contests.append(dict(slug=slug, title=entered[slug], count=sum(result["attempts"].values()),
                                     first_day=min(result["attempts"], default=None),
                                     last_day=max(result["attempts"], default=None),
                                     successful=sum(result["successful"].values()),
                                     teammates=result["teammates"]))
    if errors:
        warnings.append("История сабмитов неполная. Не удалось проверить " + ", ".join(errors) + ".")
    return dict(attempts=attempts, successful=successful, contests=contests, partial=bool(errors))


def best_finish(finished: list[dict] | None) -> dict | None:
    """Compare exact leaderboard fractions before rounding anything for display."""
    eligible = [row for row in finished or []
                if type(row.get("rank")) is int and type(row.get("teams")) is int
                and 1 <= row["rank"] <= row["teams"]]
    if not eligible:
        return None
    winner = min(eligible, key=lambda r: (Fraction(r["rank"], r["teams"]), -r["teams"],
                                          r["deadline"], r.get("slug", "")))
    percent = 100 * winner["rank"] / winner["teams"]
    label = f"{percent:.2f}%" if percent >= .01 else "<0.01%"
    return {**winner, "top_percent": percent, "percent_label": label}


def summarize(username, start, end, profile, history, activities, results, personal, visits, warnings):
    warnings_en = [msg if msg.replace("·", "").isascii() else
                   "Some Kaggle requests failed. The report may be incomplete." for msg in warnings]

    def warn(ru, en):
        warnings.append(ru)
        warnings_en.append(en)

    try:
        public_days, public_counts = activity_counts(activities or [], start, end)
    except (KeyError, ValueError, TypeError, AttributeError):
        activities = None
        public_days, public_counts = set(), Counter()
        warn("Не удалось прочитать календарь Kaggle.", "Could not read the Kaggle activity calendar.")
    try:
        ranks = ranking_series(history or [], start, end)
    except (KeyError, ValueError, TypeError, AttributeError):
        ranks = ranking_series([], start, end)
    summary = next((s for s in profile.get("achievementSummaries", [])
                    if s.get("summaryType") == "USER_ACHIEVEMENT_TYPE_COMPETITIONS"), {})
    today = datetime.now(timezone.utc).date()
    ranks["current"] = summary.get("rankCurrent") if end == today.isoformat() else None
    total = summary.get("rankOutOf")
    if type(ranks["current"]) is int and type(total) is int and 0 < ranks["current"] <= total:
        ranks["out_of"] = total
        ranks["top_percent"] = 100 * ranks["current"] / total
    finished = sorted((r for r in results or [] if start <= r["deadline"] <= end and r["rank"]),
                      key=lambda r: (r["rank"], r["deadline"]))
    medals = [row for row in finished if row["medal"]]
    by_medal = {key: sum(r["medal"] == key for r in medals) for key in MEDALS}
    own = personal is not None
    attempts = personal["attempts"] if own else public_counts
    successful = personal["successful"] if own else None
    contests = personal["contests"] if own else []
    limited = activities is None or date.fromisoformat(start) < today - timedelta(days=365)
    active = sorted(public_days | attempts.keys())
    partial = bool(personal["partial"]) if own else limited
    if own and (public_counts - attempts):
        partial = True
        warn("В календаре Kaggle есть попытки, которых нет в персональной выгрузке. "
             "Для серии использована персональная выгрузка.",
             "Some submissions visible in the profile calendar are missing from the account history. "
             "Streaks use the account history.")
    if not own:
        warn("Публичный режим показывает завершённые соревнования из профиля. "
             "Для подсчёта соревнований с личными сабмитами нужен ключ.",
             "Public mode counts ranked finishes. A Kaggle token enables a count of competitions "
             "with personal submissions.")
    if not history or not ranks["series"]:
        warn("За этот период в истории нет мест в рейтинге Competitions.",
             "No Competitions rankings are available for this period.")
    if results is None:
        warn("Результаты и медали профиля недоступны.", "Results and medals are unavailable.")
    if limited:
        warn("Календарь профиля охватывает примерно последний год. "
             "Активность за выбранный период может быть неполной.",
             "The profile calendar only covers about a year. Some activity may be missing.")
    return {
        "username": username, "start": start, "end": end, "timezone": "UTC",
        "mode": "account" if own else "public", "warnings": warnings, "warnings_en": warnings_en,
        "visit_days": visits, "active_days": len(active) if active or not limited else None,
        "activity_dates": active, "activity_limited": limited, "submissions_limited": partial,
        "ranking": ranks,
        "finished": finished if results is not None else None,
        "best_finish": best_finish(finished),
        "medals": medals if results is not None else None,
        "medal_counts": by_medal if results is not None else None,
        "entered_with_submissions": sum(r["count"] > 0 for r in contests) if own else None,
        "including_teammates": len(contests) if own else None,
        "contests": contests if own else None,
        "submissions": dict(sorted(attempts.items())),
        "total": sum(attempts.values()) if attempts or not partial else None,
        "streak": longest_streak(attempts) if attempts or not partial else None,
        "successful": dict(sorted(successful.items())) if successful is not None else None,
        "successful_streak": longest_streak(successful) if successful is not None else None,
    }


# Keep the public search bounded. Never send account credentials to profile or leaderboard calls.
TWIN_BOARDS = 16
TWIN_PROFILES = 12
TWIN_ERRORS = (KaggleError, OSError, KeyError, TypeError, AttributeError, ValueError, IndexError)


def positive_rank(value):
    return value if type(value) is int and value > 0 else None


def place_data():
    # Natural Earth, 1:10m Populated Places (simple). Bundled in the standalone file.
    return (HERE / "assets" / "places.tsv").read_text(encoding="utf-8")


def normalize_place(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold()) if c.isalnum())


def profile_field(profile, key):
    value = profile.get(key)
    if not isinstance(value, str):
        return None
    value = " ".join(value.split())
    if value.casefold() in {"", "-", "n/a", "none", "null", "nda", "private", "unknown", "not specified"}:
        return None
    return value[:120]


def public_bio(profile):
    """Only keep fields visible on the public profile. Affiliations are self-reported."""
    joined = profile_field(profile, "userJoinDate")
    return dict(country=None if profile.get("locationSharingOptOut") else profile_field(profile, "country"),
                organization=profile_field(profile, "organization"),
                occupation=profile_field(profile, "occupation"),
                joined=int(joined[:4]) if joined and re.match(r"^\d{4}-", joined) else None)


def twin_distance(profiles, bios):
    """Compute locally from public place names. Never geocode a person or guess from a workplace."""
    if not all(b["country"] for b in bios):
        return None
    try:
        table = place_data()
    except OSError:
        return None
    aliases = {"unitedstates": "us", "usa": "us", "uk": "gb", "russianfederation": "ru",
               "turkiye": "tr", "republicofkorea": "kr", "vietnam": "vn"}
    countries = [normalize_place(b["country"]) for b in bios]
    cities = [normalize_place(profile_field(p, "city") or "") for p in profiles]
    local, capitals = [set(), set()], [set(), set()]
    for row in table.splitlines():
        code, name, city, capital, lat, lon = row.split("\t")
        for i, country in enumerate(countries):
            if aliases.get(country, country) not in (code.lower(), normalize_place(name)):
                continue
            point = (float(lat), float(lon))
            if cities[i] and cities[i] == normalize_place(city):
                local[i].add(point)
            if capital == "1":
                capitals[i].add(point)
    if all(len(points) == 1 for points in local):
        basis, pair = "cities", local
    elif all(len(points) == 1 for points in capitals) and capitals[0] != capitals[1]:
        basis, pair = "capitals", capitals
    else:
        return None
    (a, x), (b, y) = [map(math.radians, next(iter(points))) for points in pair]
    hav = math.sin((b-a)/2)**2 + math.cos(a)*math.cos(b)*math.sin((y-x)/2)**2
    km = 12742 * math.asin(math.sqrt(min(1, hav)))
    return dict(basis=basis, km=int(round(km, -1)) if km >= 10 else round(km))


def team_conflict(own_results, other_results, separate, end):
    """Reject same-team finishes, including older seasons. Unverified equal ranks are ambiguous."""
    for other in other_results:
        slug = other["slug"]
        own = own_results.get(slug)
        if not own or other["deadline"] > end or own["deadline"] > end:
            continue
        if own.get("team_id") and other.get("team_id"):
            if own["team_id"] == other["team_id"]:
                return True
        elif slug not in separate and positive_rank(own["rank"]) and own["rank"] == other["rank"]:
            return True
    return False


def twin_board(contest, username, deadline, user_id=None):
    """Keep only final positions, public handles and teammates for one contest."""
    board = post("competitions.LeaderboardService/GetLeaderboard",
                 {"competitionId": contest["id"]}, deadline=deadline)
    ranks = {r["teamId"]: r for r in board["privateLeaderboard"] if positive_rank(r.get("rank"))}
    members = {}
    owner = None
    for team in board["teams"]:
        team_id = team.get("teamId")
        if not team_id or team_id not in ranks:
            continue
        for member in team["teamMembers"]:
            handle = member.get("userName", "")
            if not member.get("progressionOptOut") and re.fullmatch(r"[a-zA-Z0-9_-]+", handle):
                uid = positive_rank(member.get("userId") or member.get("id"))
                members[uid or handle.casefold()] = team_id
                is_owner = uid == user_id if uid and user_id else handle.casefold() == username.casefold()
                if is_owner:
                    owner = team_id
    if not owner:
        raise KaggleError("Could not verify the participant on this leaderboard.")
    mates = {name for name, team in members.items() if team == owner}
    positions = {name: (abs(ranks[team]["rank"] - ranks[owner]["rank"]) / len(ranks),
                        ranks[team].get("medal")) for name, team in members.items() if team != owner}
    return mates, positions


def twin_shortlist(boards, medals):
    # Mix maximum overlap with similar finishes so prolific entrants don't take every slot.
    teammates = set()
    entrants = {}
    for mates, positions in boards:
        teammates.update(mates)
        for name, result in positions.items():
            entrants.setdefault(name, []).append(result)
    eligible = [name for name, rows in entrants.items() if len(rows) >= 2 and name not in teammates]

    def distance(name):
        rows = entrants[name]
        counts = Counter(m for _, m in rows if m in MEDALS)
        medal_gap = sum(abs(counts[m] - medals[m]) for m in MEDALS)
        return sum(delta for delta, _ in rows) + .28 * (len(boards) - len(rows)) + .15 * medal_gap

    by_result = sorted(eligible, key=lambda u: (distance(u), str(u)))
    by_overlap = sorted(by_result, key=lambda u: -len(entrants[u]))
    return list(dict.fromkeys(by_overlap[:TWIN_PROFILES // 2] + by_result))[:TWIN_PROFILES]


def twin_similarity(left, right, ranks):
    common = left.keys() & right.keys()
    if len(common) < 2:
        return None
    medals = [{m: sum(r["medal"] == m for r in rows.values()) for m in MEDALS}
              for rows in (left, right)]
    weight = 45
    points = 45 * len(common) / len(left.keys() | right.keys())
    if all(ranks):
        weight += 20
        points += 20 * min(ranks) / max(ranks)
    # Square roots give extra resolution near the top of a large field.
    closeness = []
    ahead = [0, 0]
    for slug in sorted(common):
        a, b = left[slug]["rank"], right[slug]["rank"]
        ahead[0] += a < b
        ahead[1] += b < a
        teams = positive_rank(left[slug].get("teams")) or positive_rank(right[slug].get("teams"))
        if teams and max(a, b) <= teams:
            closeness.append(1 - abs(math.sqrt(a / teams) - math.sqrt(b / teams)))
    if closeness:
        weight += 20
        points += 20 * sum(closeness) / len(closeness)
    total = sum(sum(counts.values()) for counts in medals)
    if total:
        weight += 15
        points += 15 * 2 * sum(min(medals[0][m], medals[1][m]) for m in MEDALS) / total

    def common_medal(slug):
        m = left[slug]["medal"]
        return m if m in MEDALS and m == right[slug]["medal"] else None

    # Favor a shared medal, then the smallest difference in finishing positions.
    slug = min(common, key=lambda s: (not common_medal(s), abs(left[s]["rank"] - right[s]["rank"]), s))
    highlight = dict(title=left[slug]["title"], slug=slug, medal=common_medal(slug),
                     ranks=[left[slug]["rank"], right[slug]["rank"]])
    return dict(shared=len(common), score=points / weight, ranks=ranks, medals=medals,
                finishes=[len(left), len(right)], ahead=ahead, highlight=highlight)


def find_twin(data, profile, history_results=None):
    if profile.get("progressionOptOut"):
        return dict(status="unavailable", reason="opted_out")
    if data["finished"] is None:
        return dict(status="unavailable", reason="missing_results")
    left = {r["slug"]: r for r in data["finished"] if positive_rank(r["rank"])}
    if len(left) < 2:
        return dict(status="unavailable", reason="too_few")
    own_results = {r["slug"]: r for r in history_results or left.values()}
    start, end = data["start"], data["end"]
    current = end == datetime.now(timezone.utc).date().isoformat()
    ranking = data["ranking"]
    rank = positive_rank(ranking["current"] if current else (ranking["last"] or {}).get("rank"))
    contests = sorted(left.values(), key=lambda c: (not c["medal"], c["deadline"], c["slug"]))
    deadline = time.monotonic() + 180
    board_deadline = deadline - 95  # Reserve time for the shortlisted profiles.

    def fetch_board(contest):
        return contest["slug"], twin_board(contest, data["username"], board_deadline, profile["userId"])

    def compare(key):
        query = {"userId": key} if isinstance(key, int) else {"userName": key}
        other = post("users.ProfileService/GetProfile", query, deadline=deadline)
        handle = other.get("userName", "")
        if (other.get("progressionOptOut") or not positive_rank(other.get("userId")) or
                other["userId"] == profile["userId"] or not re.fullmatch(r"[a-zA-Z0-9_-]+", handle)
                or handle.casefold() == data["username"].casefold()
                or (other["userId"] if isinstance(key, int) else handle.casefold()) != key):
            return None
        uid = other["userId"]
        if current:
            other_rank = next((s.get("rankCurrent") for s in other.get("achievementSummaries", [])
                               if s.get("summaryType") == "USER_ACHIEVEMENT_TYPE_COMPETITIONS"), None)
        else:
            history = post("users.RankingService/GetUserRankingHistory", {"userId": uid}, deadline=deadline)
            last = ranking_series(history.get("rankingPositions", []), start, end)["last"]
            other_rank = last and last["rank"]
        results = profile_results(uid, deadline=deadline)
        separate = {slug for slug, (_, positions) in checked if key in positions}
        if team_conflict(own_results, results, separate, end):
            return None
        right = {r["slug"]: r for r in results if start <= r["deadline"] <= end and positive_rank(r["rank"])}
        match = twin_similarity(left, right, [rank, positive_rank(other_rank)])
        if match:
            return dict(username=handle, **match), other
        return None

    def batch(fn, items):
        results, failures = [], 0
        with ThreadPoolExecutor(max_workers=4) as pool:
            futures = [pool.submit(fn, item) for item in items]
            for future in futures:
                try:
                    result = future.result()
                    if result:
                        results.append(result)
                except TWIN_ERRORS:
                    failures += 1
        return results, failures

    checked, missed = batch(fetch_board, contests[:TWIN_BOARDS])
    shortlist = twin_shortlist([board for _, board in checked], data["medal_counts"])
    matches, errors = batch(compare, shortlist)
    if not matches:
        return dict(status="unavailable", reason="network" if missed or errors else "no_match")
    best, other = min(matches, key=lambda r: (-r[0]["score"], -r[0]["shared"], r[0]["username"].casefold()))
    bios = [public_bio(p) for p in (profile, other)]
    return dict(status="matched", candidates=len(matches), boards=len(checked), available=len(left),
                attempted=len(shortlist), profiles=bios, distance=twin_distance([profile, other], bios), **best)


def collect(username: str | int, auth: str, year: int, visits: int | None, language: str = "ru", *,
            twin=True, on_wrapped=None) -> dict:
    user_id = username if isinstance(username, int) else None
    if user_id is not None:
        if not positive_rank(user_id) or auth:
            raise ValueError("Use a positive public Kaggle user ID.")
    else:
        if not auth:
            username = re.sub(r"^https?://(?:www\.)?kaggle\.com/", "", username.strip(), flags=re.I)
            username = username.rstrip("/").removeprefix("@")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", username):
            raise ValueError("Укажи ник Kaggle без адреса сайта. Use your Kaggle username.")
    if not 2010 <= year <= datetime.now(timezone.utc).year:
        raise ValueError("Проверь год. Choose a year between 2010 and the current year.")
    start = f"{year}-01-01"
    end = min(f"{year}-12-31", datetime.now(timezone.utc).date().isoformat())
    warnings = []
    try:
        query = {"userId": user_id} if user_id else {"userName": username}
        profile = post("users.ProfileService/GetProfile", query)
        if user_id:
            username = profile.get("userName", "")
            if profile.get("userId") != user_id or not re.fullmatch(r"[A-Za-z0-9_-]+", username):
                raise KaggleError("Could not verify the public Kaggle ID.")
        if not profile.get("userId") or profile.get("userName", "").casefold() != username.casefold():
            raise KaggleError("Не удалось подтвердить публичный профиль Kaggle.")
    except KaggleError as exc:
        if not auth:
            raise
        warnings.append(str(exc))
        profile = {}
    history = activities = results = personal = None
    if profile:
        uid = profile["userId"]
        try:
            history = post("users.RankingService/GetUserRankingHistory", {"userId": uid}).get("rankingPositions", [])
        except KaggleError as exc:
            warnings.append(str(exc))
        try:
            results = profile_results(uid)
        except KaggleError as exc:
            warnings.append(str(exc))
        except (KeyError, ValueError, TypeError, AttributeError):
            warnings.append("Unexpected Kaggle competition result format.")
    try:
        calendar = post("users.ProfileService/GetUserActivity", {"userName": username})
        if calendar and not isinstance(calendar.get("activities"), list):
            raise KaggleError("Unexpected Kaggle activity calendar format.")
        activities = calendar.get("activities", [])
    except KaggleError as exc:
        warnings.append(str(exc))
    if auth:
        personal = personal_stats(auth, username, start, end, warnings)
    data = summarize(username, start, end, profile, history, activities, results, personal, visits, warnings)
    data["language"] = language
    if on_wrapped:
        on_wrapped(data)
    if twin:
        try:
            data["twin"] = find_twin(data, profile, results)
        except TWIN_ERRORS:
            data["twin"] = dict(status="unavailable", reason="network")
    return data


def print_report(data: dict) -> None:
    def rank(point):
        return f"#{point['rank']} ({point['day']})" if point else "—"

    def streak(item):
        if not item["days"]:
            return "0 дней"
        return f"{item['days']} дн. ({item['start']} — {item['end']})"

    print(f"Kaggle Wrapped · @{data['username']} · {data['start']} — {data['end']} UTC")
    if data["visit_days"] is not None:
        print("Дней посещений по истории браузера", data["visit_days"])
    else:
        print("Дни посещений без действий недоступны через Kaggle.")
    print("Дней с активностью" + (" (минимум)" if data["activity_limited"] else ""),
          data["active_days"] if data["active_days"] is not None else "—")
    ranks = data["ranking"]
    print("Мировой рейтинг Competitions", rank(ranks["first"]), "→", rank(ranks["last"]))
    print("Лучшее место в рейтинге", rank(ranks["peak"]))
    if ranks.get("top_percent"):
        pct = ranks["top_percent"]
        top = "<0.01" if pct < 0.01 else f"{pct:.2f}"
        print(f"Текущее место в профиле #{ranks['current']} из {ranks['out_of']} · Топ {top}%")
    elif ranks["current"] and (not ranks["last"] or ranks["current"] != ranks["last"]["rank"]):
        print(f"Текущее место в шапке профиля #{ranks['current']}")
    if data["entered_with_submissions"] is not None:
        print("Соревнований с личными сабмитами", data["entered_with_submissions"])
        print("С учётом отправок команды", data["including_teammates"])
    if data["finished"] is not None:
        print("Завершено с местом в профиле", len(data["finished"]))
        if best := data["best_finish"]:
            print(f"Лучший финиш · топ {best['percent_label']} · #{best['rank']} из {best['teams']} · {best['title']}")
        print("Медали по году дедлайна · " + " · ".join(
            f"{label} {data['medal_counts'][key]}" for key, label in MEDALS.items()))
        for item in data["medals"]:
            print(f"  {MEDALS[item['medal']]} · {item['title']} · #{item['rank']}")
    if data["streak"] is not None:
        print(f"Сабмитов {data['total']} за {len(data['submissions'])} дн. · серия {streak(data['streak'])}")
    else:
        print("Сабмиты и серия недоступны за этот период.")
    if data["successful"] is not None and data["streak"] is not None:
        print(f"Успешных {sum(data['successful'].values())} · серия {streak(data['successful_streak'])}")
    for warning in data["warnings"]:
        print("⚠", warning)


def report_template() -> str:
    try:
        template = (HERE / "report.html").read_text(encoding="utf-8")
        return template.replace("/*__SHARE_SCRIPT__*/", (HERE / "share.js").read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise KaggleError("Missing report.html or share.js. Download the standalone file from "
                          "https://github.com/HalcyonForest/kaggle-wrapped/releases/latest/download/kaggle_wrapped.py") from None


def read_report(path: Path, year: int | None) -> dict:
    """Offline rendering accepts only a Kaggle Wrapped snapshot for one UTC year."""
    data = json.loads(path.read_text(encoding="utf-8"))
    start, end = date.fromisoformat(data["start"]), date.fromisoformat(data["end"])
    if (start != date(start.year, 1, 1) or end.year != start.year or
            end > datetime.now(timezone.utc).date() or data["timezone"] != "UTC" or
            (year is not None and start.year != year)):
        raise ValueError("Период в JSON не соответствует году отчёта. Check the year in the JSON file.")
    dates = [*data["activity_dates"], *data["submissions"], *(data["successful"] or {})]
    dates.extend(p["day"] for p in data["ranking"]["series"])
    dates.extend(r["deadline"] for r in data["finished"] or [])
    dates.extend(c[k] for c in data["contests"] or [] for k in ("first_day", "last_day") if c.get(k))
    if any(not start <= date.fromisoformat(day) <= end for day in dates):
        raise ValueError("Даты в JSON выходят за границы отчёта. Dates outside the report period.")
    # v1.0 and v1.1 snapshots cached the smallest absolute rank.
    data["best_finish"] = best_finish(data["finished"])
    return data


def write_report(data: dict, directory: Path) -> tuple[Path, Path]:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", data["username"]):
        raise ValueError("Invalid Kaggle username.")
    date.fromisoformat(data["start"])
    directory.mkdir(parents=True, exist_ok=True)
    name = f"{data['username']}-{data['start'][:4]}" + ("-public" if data["mode"] == "public" else "")
    json_path, html_path = directory / (name + ".json"), directory / (name + ".html")
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    html = report_template().replace("__REPORT_DATA__", payload.replace("<", r"\u003c"))
    json_path.write_text(payload + "\n", encoding="utf-8")
    html_path.write_text(html, encoding="utf-8")
    return html_path, json_path


def export_png(html: Path, *, twin=False) -> Path | None:
    """Use the same offline canvas as the download button, with a fresh browser profile."""
    browsers = ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome", "msedge",
                "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                "/Applications/Chromium.app/Contents/MacOS/Chromium",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")
    browser = next((path for name in browsers if (path := shutil.which(name))), None)
    if not browser:
        return None
    try:
        with tempfile.TemporaryDirectory() as profile:
            result = subprocess.run(
                [browser, "--headless", "--disable-background-networking", "--no-first-run",
                 f"--user-data-dir={profile}", "--dump-dom",
                 html.resolve().as_uri() + ("#export-twin" if twin else "#export-png")],
                capture_output=True, timeout=35)
        found = re.search(rb"data:image/png;base64,([A-Za-z0-9+/=]+)", result.stdout)
        if result.returncode or not found:
            return None
        image = base64.b64decode(found[1], validate=True)
        if not image.startswith(b"\x89PNG\r\n\x1a\n"):
            return None
        target = html.with_name(html.stem + "-twin.png") if twin else html.with_suffix(".png")
        target.write_bytes(image)
        return target
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def main():
    parser = argparse.ArgumentParser(description="Год в Kaggle Competitions, даты в UTC.")
    today = datetime.now(timezone.utc).date()
    parser.add_argument("--year", type=int, help="год, по умолчанию текущий или из JSON")
    parser.add_argument("--lang", choices=("ru", "en"), help="язык HTML и PNG")
    parser.add_argument("--png", action="store_true", help="также сохранить карточку через установленный Chrome")
    parser.add_argument("--wrapped-only", action="store_true", help="Skip Digital Twin and generate only Wrapped.")
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--user", help="публичный профиль, без чтения ключей и личной истории сабмитов")
    source.add_argument("--user-id", type=int, help="Public numeric Kaggle user ID")
    source.add_argument("--from-json", type=Path, metavar="FILE", help="собрать отчёт офлайн из JSON Kaggle Wrapped")
    parser.add_argument("--history", type=Path, action="append", metavar="FILE",
                        help="файл истории Chrome, Firefox или Safari для подсчёта визитов. Можно несколько")
    parser.add_argument("--out", type=Path, default=HERE / "reports", help="каталог для HTML и JSON")
    args = parser.parse_args()
    output = args.out.expanduser()

    def save_card(html, twin):
        if not args.png:
            return
        path = export_png(html, twin=twin)
        if path:
            print(path.resolve(), flush=True)
        else:
            label = "Digital Twin" if twin else "Wrapped"
            print(f"{label} PNG · Открой HTML для скачивания. Download from the HTML report.")

    def save_wrapped(data):
        print_report(data)
        html, summary = write_report(data, output)
        print(html.resolve(), flush=True)
        print(summary.resolve(), flush=True)
        save_card(html, False)
        if not args.wrapped_only and not args.from_json and len(data["finished"] or []) >= 2:
            print("Searching public leaderboards for your Digital Twin…", flush=True)
        return html

    if args.year is not None and not 2010 <= args.year <= today.year:
        parser.error(f"Укажи год от 2010 до {today.year}.")
    try:
        if args.from_json:
            if args.history:
                parser.error("--history можно добавить только при загрузке данных с Kaggle.")
            data = read_report(args.from_json.expanduser(), args.year)
            if args.wrapped_only and "twin" in data:
                if args.from_json.expanduser().resolve().parent == output.resolve():
                    output = output / "wrapped-only"
                data.pop("twin")
            if args.lang:
                data["language"] = args.lang
            html = save_wrapped(data)
        else:
            year = args.year or today.year
            public = args.user_id if args.user_id is not None else args.user
            username, auth = (public, "") if public is not None else credentials()
            visits = None
            if args.history:
                from visits import visit_days
                visited = set()
                for path in args.history:
                    visited.update(visit_days(path, year))
                visits = sum(day <= today.isoformat() for day in visited)
            data = collect(username, auth, year, visits, args.lang or "ru",
                           twin=not args.wrapped_only, on_wrapped=save_wrapped)
        twin = data.get("twin")
        if twin:
            # The first card is already on disk even if the public search stalls.
            if not args.from_json:
                html, _ = write_report(data, output)
            if twin.get("status") == "matched":
                print(f"Digital Twin · @{twin['username']} · {twin['shared']} shared competitions · "
                      f"{twin['candidates']} candidates")
                save_card(html, True)
            else:
                print("Digital Twin unavailable · " + twin["reason"])
    except (KaggleError, OSError, ValueError, sqlite3.Error, subprocess.TimeoutExpired) as exc:
        parser.exit(1, f"Не удалось собрать отчёт. {exc}\n")
    except (KeyError, TypeError, AttributeError):
        parser.exit(1, "Неожиданный формат ответа Kaggle. Проверь доступность профиля.\n")


if __name__ == "__main__":
    main()
