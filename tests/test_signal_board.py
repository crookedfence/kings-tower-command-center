"""Signal screen states follow the stored sim, not a new strategy."""

from __future__ import annotations

import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from kings_tower.signal_board import signal_board

NY = ZoneInfo("America/New_York")
PLAN = {
    "side": "short",
    "target_level": "ONL",
    "entry": 26599,
    "stop": 26762.5,
    "tp1": 26581,
    "size": 3,
}


def at(hour, minute, day="2026-12-10"):
    y, m, d = (int(x) for x in day.split("-"))
    return dt.datetime(y, m, d, hour, minute, tzinfo=NY)


class SignalBoardTests(unittest.TestCase):
    def test_graded_day_shows_the_stored_target(self):
        board = signal_board(PLAN, {"sim_e1b_result": "TP1 09:30", "sim_usd": 102.0}, "2026-12-07", at(19, 0))
        self.assertEqual(board["action"], "SELL")
        self.assertEqual(board["aim"], "overnight low")
        self.assertEqual(board["status"], "TARGET HIT")
        self.assertIn("+$102", board["line"])

    def test_stop_and_skip_use_the_sim_words(self):
        stopped = signal_board(PLAN, {"sim_e1b_result": "stop 10:12", "sim_usd": -48}, "2026-12-07", at(19, 0))
        self.assertEqual(stopped["status"], "STOPPED")
        skipped = signal_board(PLAN, {"sim_e1b_result": "skipped: level under 10 pts away"}, "2026-12-07", at(19, 0))
        self.assertEqual(skipped["status"], "SKIPPED")
        self.assertIn("10 pts", skipped["line"])

    def test_clock_states_on_the_focus_day(self):
        self.assertEqual(signal_board(PLAN, None, "2026-12-10", at(9, 10))["status"], "NO PLAN YET")
        self.assertEqual(signal_board(PLAN, None, "2026-12-10", at(9, 20))["status"], "NO PLAN YET")
        self.assertEqual(signal_board(PLAN, None, "2026-12-10", at(9, 26))["status"], "WAITING FOR OPEN")
        trading = signal_board(PLAN, None, "2026-12-10", at(10, 0), last=26590)
        self.assertEqual(trading["status"], "IN TRADE (SIM)")
        hit = signal_board(PLAN, None, "2026-12-10", at(10, 0), last=26580)
        self.assertEqual(hit["status"], "TARGET HIT")

    def test_no_plan(self):
        self.assertEqual(signal_board(None, None, "2026-12-10", at(8, 0))["status"], "NO PLAN YET")


if __name__ == "__main__":
    unittest.main()
