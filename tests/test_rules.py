"""Cap-2 sizing and the noon exit. No orders."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "vendor" / "kings-call-python"))

from kings_call import engine as E


class RuleTests(unittest.TestCase):
    def test_sizing_never_returns_three(self):
        self.assertEqual(E.sizing(100, 120, 400)["size_mnq"], 2)
        self.assertEqual(E.sizing(100, 120, 600)["size_mnq"], 1)
        self.assertEqual(E.sizing(100, 120, 1500)["size_mnq"], 0)
        self.assertLessEqual(E.sizing(100, 120, 1)["size_mnq"], 2)

    def test_suggest_size_uses_the_same_cap(self):
        hinted = E.suggest_size("2026-12-10", "ONH", 0.91, 20, 200)
        self.assertEqual(hinted["n"], 2)
        self.assertNotIn("3 MNQ", hinted["reason"])

    def test_noon_exit_closes_before_the_cutoff(self):
        self.assertEqual(E.TIME_EXIT_MIN, 720)
        # A long that would stop at the last bar is closed on the 11:59 bar instead.
        opened = [100, 100, 100]
        high = [101, 101, 101]
        low = [99, 99, 90]
        close = [100.5, 100.25, 95]
        minutes = [600, 719, 720]
        kind, _pnl, index = E._sim(opened, high, low, close, 1, 100, 94, 110, start=0, mins=minutes, exit_min=720)
        self.assertEqual(kind, "time exit")
        self.assertEqual(index, 1)


if __name__ == "__main__":
    unittest.main()
