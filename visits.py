"""Count Kaggle visits in a browser history file explicitly supplied by the user."""

import re
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path


# Visit table, URL table, foreign key, timestamp, epoch, units per second.
_SCHEMAS = (
    ("visits", "urls", "url", "visit_time", 1601, 1_000_000),
    ("moz_historyvisits", "moz_places", "place_id", "visit_date", 1970, 1_000_000),
    ("history_visits", "history_items", "history_item", "visit_time", 2001, 1),
)
_PAGE = re.compile(r"https?://(?:www\.)?kaggle\.com(?::[0-9]+)?(?:[/?#]|$)", re.I | re.ASCII)
_UNSUPPORTED = "Нужен файл истории Chromium (History), Firefox (places.sqlite) или Safari (History.db)."


def visit_days(path: Path, year: int) -> set[str]:
    """Return unique UTC dates of Kaggle page visits. Never open a profile automatically."""
    uri = path.expanduser().resolve(strict=True).as_uri() + "?mode=ro"
    start = date(year, 1, 1)
    with closing(sqlite3.connect(uri, uri=True)) as db:
        try:
            tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError as exc:
            raise ValueError(_UNSUPPORTED) from exc
        for visits, urls, key, stamp, epoch, scale in _SCHEMAS:
            if {visits, urls} <= tables:
                break
        else:
            raise ValueError(_UNSUPPORTED)

        # Keep microseconds as integers so the last instant before midnight stays on that day.
        day = 86_400 * scale
        origin = date(epoch, 1, 1)
        lo = (start - origin).days * day
        hi = (date(year + 1, 1, 1) - origin).days * day
        db.create_function("kaggle_page", 1, lambda url: bool(_PAGE.match(url)))
        # Table and column names come exclusively from _SCHEMAS. Only dates leave the query.
        sql = f"""
            SELECT DISTINCT CAST((v.{stamp} - :lo) / :day AS INTEGER)
            FROM {visits} v JOIN {urls} u ON v.{key} = u.id
            WHERE v.{stamp} >= :lo AND v.{stamp} < :hi
              AND (u.url LIKE 'https://kaggle.com%' OR u.url LIKE 'https://www.kaggle.com%'
                OR u.url LIKE 'http://kaggle.com%' OR u.url LIKE 'http://www.kaggle.com%')
              AND kaggle_page(u.url)
        """
        try:
            rows = db.execute(sql, {"lo": lo, "hi": hi, "day": day})
        except sqlite3.OperationalError as exc:
            if "no such column" in str(exc):
                raise ValueError(_UNSUPPORTED) from exc
            raise
        return {(start + timedelta(days=n)).isoformat() for (n,) in rows}
