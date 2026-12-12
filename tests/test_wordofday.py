import json
import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from wordofday import index_for, pick  # noqa: E402

VECTORS = json.loads((ROOT / "tests" / "vectors.json").read_text(encoding="utf-8"))["cases"]


class WordOfDayTest(unittest.TestCase):
    def test_same_date_gives_same_word(self):
        pool = [f"w{i}" for i in range(500)]
        self.assertEqual(pick(pool, date(2026, 12, 12)), pick(pool, date(2026, 12, 12)))

    def test_every_word_appears_once_per_cycle(self):
        for length in (1, 2, 7, 922, 2356, 7907, 7919, 7919 * 2):
            with self.subTest(length=length):
                start = date(2026, 1, 1)
                seen = {index_for(start + timedelta(days=i), length) for i in range(length)}
                self.assertEqual(seen, set(range(length)))

    def test_control_values(self):
        for case in VECTORS:
            with self.subTest(case=case):
                day = date.fromisoformat(case["date"])
                self.assertEqual(day.toordinal(), case["ordinal"])
                self.assertEqual(pick(range(case["length"]), day), case["index"])

    def test_empty_pool_is_an_error(self):
        with self.assertRaises(ValueError):
            pick([], date(2026, 12, 12))


if __name__ == "__main__":
    unittest.main()
