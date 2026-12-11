"""Globex session clock, including the daylight-saving boundaries."""

from __future__ import annotations

import datetime as dt
import unittest
from zoneinfo import ZoneInfo

from kings_tower.market import market_phase

NY = ZoneInfo("America/New_York")
UTC = dt.timezone.utc


def et(year, month, day, hour, minute):
    return dt.datetime(year, month, day, hour, minute, tzinfo=NY)


class GlobexClockTests(unittest.TestCase):
    def test_thursday_evening_is_open_after_the_halt(self):
        self.assertEqual(market_phase(et(2026, 12, 10, 19, 0))["label"], "GLOBEX OPEN")
        self.assertEqual(market_phase(et(2026, 7, 9, 19, 0))["label"], "GLOBEX OPEN")

    def test_daily_halt_and_weekend_edges(self):
        self.assertEqual(market_phase(et(2026, 12, 10, 17, 0))["label"], "DAILY HALT")
        self.assertEqual(market_phase(et(2026, 12, 10, 17, 59))["label"], "DAILY HALT")
        self.assertEqual(market_phase(et(2026, 12, 10, 18, 0))["label"], "GLOBEX OPEN")
        self.assertEqual(market_phase(et(2026, 12, 11, 16, 30))["label"], "GLOBEX OPEN")
        self.assertEqual(market_phase(et(2026, 12, 11, 17, 0))["label"], "WEEKEND CLOSED")
        self.assertEqual(market_phase(et(2026, 12, 12, 12, 0))["label"], "WEEKEND CLOSED")
        self.assertEqual(market_phase(et(2026, 12, 13, 17, 59))["label"], "WEEKEND CLOSED")
        self.assertEqual(market_phase(et(2026, 12, 13, 18, 0))["label"], "GLOBEX OPEN")

    def test_rth_window(self):
        self.assertEqual(market_phase(et(2026, 12, 10, 9, 29))["label"], "GLOBEX OPEN")
        opened = market_phase(et(2026, 12, 10, 9, 30))
        self.assertEqual(opened["label"], "RTH OPEN")
        self.assertTrue(opened["banner"])
        self.assertEqual(market_phase(et(2026, 12, 10, 15, 59))["label"], "RTH OPEN")
        self.assertEqual(market_phase(et(2026, 12, 10, 16, 0))["label"], "GLOBEX OPEN")

    def test_dst_uses_new_york_wall_time(self):
        # 7:00 PM ET is 23:00 UTC in July (EDT) and 00:00 UTC the next day in December (EST).
        july = dt.datetime(2026, 7, 9, 23, 0, tzinfo=UTC)
        december = dt.datetime(2026, 12, 11, 0, 0, tzinfo=UTC)
        self.assertEqual(market_phase(july)["label"], "GLOBEX OPEN")
        self.assertEqual(market_phase(december)["label"], "GLOBEX OPEN")
        # 5:30 PM ET halt: 21:30 UTC in July, 22:30 UTC in December.
        self.assertEqual(market_phase(dt.datetime(2026, 7, 9, 21, 30, tzinfo=UTC))["label"], "DAILY HALT")
        self.assertEqual(market_phase(dt.datetime(2026, 12, 10, 22, 30, tzinfo=UTC))["label"], "DAILY HALT")
        # Spring forward is Sunday 2026-03-08. Both sides of the jump are still the weekend.
        before = dt.datetime(2026, 3, 8, 6, 30, tzinfo=UTC)   # 1:30 AM EST
        after = dt.datetime(2026, 3, 8, 7, 30, tzinfo=UTC)    # 3:30 AM EDT
        self.assertEqual(market_phase(before)["label"], "WEEKEND CLOSED")
        self.assertEqual(market_phase(after)["label"], "WEEKEND CLOSED")
        # Fall back is Sunday 2026-11-01.
        before_fall = dt.datetime(2026, 11, 1, 5, 30, tzinfo=UTC)  # 1:30 AM EDT
        after_fall = dt.datetime(2026, 11, 1, 6, 30, tzinfo=UTC)   # 1:30 AM EST
        self.assertEqual(market_phase(before_fall)["label"], "WEEKEND CLOSED")
        self.assertEqual(market_phase(after_fall)["label"], "WEEKEND CLOSED")
        # Sunday reopen is 6:00 PM local after the fall change (23:00 UTC in November, 22:00 UTC in July).
        self.assertEqual(market_phase(dt.datetime(2026, 11, 1, 23, 0, tzinfo=UTC))["label"], "GLOBEX OPEN")
        self.assertEqual(market_phase(dt.datetime(2026, 7, 12, 22, 0, tzinfo=UTC))["label"], "GLOBEX OPEN")

    def test_holiday_and_early_close_from_the_kings_call_table(self):
        # MLK Day 2026 is Monday. Sunday 6 PM starts that closed session.
        self.assertEqual(market_phase(et(2026, 1, 18, 18, 0))["label"], "HOLIDAY CLOSED")
        self.assertEqual(market_phase(et(2026, 1, 19, 10, 0))["label"], "HOLIDAY CLOSED")
        # Day after Thanksgiving is an early close at 13:15 ET.
        self.assertEqual(market_phase(et(2026, 11, 27, 10, 0))["label"], "RTH OPEN")
        self.assertEqual(market_phase(et(2026, 11, 27, 13, 15))["label"], "EARLY CLOSE")
        # Thanksgiving 2026 trades a short Globex morning and halts at 1:00 PM.
        self.assertEqual(market_phase(et(2026, 11, 26, 10, 0))["label"], "RTH OPEN")
        self.assertEqual(market_phase(et(2026, 11, 26, 13, 0))["label"], "EARLY CLOSE")


if __name__ == "__main__":
    unittest.main()
