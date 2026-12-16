import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import date
from pathlib import Path

from visits import visit_days


class VisitDaysTest(unittest.TestCase):
    def test_formats_boundaries_and_hosts(self):
        schemas = (
            ("visits", "urls", "url", "visit_time", 1601, 1_000_000),
            ("moz_historyvisits", "moz_places", "place_id", "visit_date", 1970, 1_000_000),
            ("history_visits", "history_items", "history_item", "visit_time", 2001, 1),
        )
        for visits, urls, key, stamp, epoch, scale in schemas:
            with self.subTest(browser=visits), tempfile.TemporaryDirectory() as tmp:
                path = Path(tmp) / "History #1"
                day = 86400 * scale
                start = (date(2024, 1, 1) - date(epoch, 1, 1)).days * day
                tick = 1 if scale > 1 else 0.0001
                data = [
                    (-tick, "https://kaggle.com/"),
                    (0, "https://kaggle.com"),
                    (day - tick, "http://www.kaggle.com/competitions"),
                    (59 * day, "https://WWW.KAGGLE.COM:443/code"),
                    (366 * day - tick, "https://kaggle.com?foo"),
                    (366 * day, "https://www.kaggle.com/"),
                    (day, "https://kaggle.com.example.com/"),
                    (day, "https://www.kaggle.com@other.example/"),
                    (day, "https://api.kaggle.com/v1/"),
                    (day, "https://other.example/?url=https://kaggle.com/"),
                ]
                with closing(sqlite3.connect(path)) as db:
                    db.execute(f"CREATE TABLE {urls}(id INTEGER PRIMARY KEY, url TEXT)")
                    db.execute(f"CREATE TABLE {visits}({key} INTEGER, {stamp} NUMERIC)")
                    for i, (offset, url) in enumerate(data):
                        db.execute(f"INSERT INTO {urls} VALUES (?,?)", (i, url))
                        db.execute(f"INSERT INTO {visits} VALUES (?,?)", (i, start + offset))
                    db.commit()
                before = path.read_bytes()
                self.assertEqual(visit_days(path, 2024), {"2024-01-01", "2024-02-29", "2024-12-31"})
                self.assertEqual(visit_days(path, 2022), set())
                self.assertEqual(path.read_bytes(), before)

    def test_missing_or_unrecognized(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "History"
            with self.assertRaises(FileNotFoundError):
                visit_days(path, 2026)
            self.assertFalse(path.exists())
            for data in (b"", b"not a database"):
                path.write_bytes(data)
                with self.assertRaisesRegex(ValueError, "Chromium"):
                    visit_days(path, 2026)
            path.write_bytes(b"")
            with closing(sqlite3.connect(path)) as db:
                db.executescript("CREATE TABLE visits(id); CREATE TABLE urls(id);")
            with self.assertRaisesRegex(ValueError, "Chromium"):
                visit_days(path, 2026)


if __name__ == "__main__":
    unittest.main()
