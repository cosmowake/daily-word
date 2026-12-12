import json
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from pick import schedule  # noqa: E402
from wordofday import index_for, pick  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))["cases"]


class WordOfDayTest(unittest.TestCase):
    def test_word_changes_every_six_hours(self):
        pool = [f"w{i}" for i in range(500)]
        words = [pick(pool, datetime(2026, 12, 12, hour, 59)) for hour in range(24)]
        for start in (0, 6, 12, 18):
            self.assertEqual(len(set(words[start:start + 6])), 1)
        self.assertEqual(len(set(words)), 4)

    def test_every_word_appears_once_per_cycle(self):
        for length in (1, 2, 7, 922, 2350, 7907, 7919, 7919 * 2):
            with self.subTest(length=length):
                start = datetime(2026, 1, 1)
                seen = {index_for(start + timedelta(hours=6 * i), length) for i in range(length)}
                self.assertEqual(seen, set(range(length)))

    def test_control_values(self):
        for case in VECTORS:
            with self.subTest(case=case):
                day = date.fromisoformat(case["date"])
                self.assertEqual(day.toordinal(), case["ordinal"])
                moment = datetime(day.year, day.month, day.day, case["hour"], 30)
                self.assertEqual(pick(range(case["length"]), moment), case["index"])

    def test_schedule_covers_two_days(self):
        pool = [{"en": f"w{i}", "ru": "слово", "level": "A1"} for i in range(50)]
        result = schedule({"a1": pool}, date(2026, 12, 31))
        self.assertEqual(list(result)[::7], ["2026-12-31T00", "2027-01-01T18"])
        self.assertEqual(result["2026-12-31T12"]["a1"]["en"], pick(pool, datetime(2026, 12, 31, 17))["en"])
        self.assertEqual(result["2026-12-31T12"]["a1"]["hour"], 12)

    def test_empty_pool_is_an_error(self):
        with self.assertRaises(ValueError):
            pick([], datetime(2026, 12, 12))


if __name__ == "__main__":
    unittest.main()
