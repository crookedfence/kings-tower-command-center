"""Quote feed stays read-only and survives a dead stream."""

from __future__ import annotations

import unittest
from pathlib import Path

import pandas as pd

from kings_tower import quotes


class QuoteFeedTests(unittest.TestCase):
    def setUp(self):
        self._fetch = quotes._fetch
        self._candles = quotes._candles
        quotes._cache["t"] = 0.0
        quotes._cache["v"] = None
        quotes._backoff["n"] = 0
        quotes._backoff["until"] = 0.0
        quotes._tape["t"] = 0.0
        quotes._tape["rows"] = []
        quotes._tape["source"] = "offline"
        quotes._tape["busy"] = False

    def tearDown(self):
        quotes._fetch = self._fetch
        quotes._candles = self._candles
        quotes._tape["busy"] = False

    def test_touch_uses_the_same_bar_test_as_the_grade(self):
        candles = [{"t": "a", "o": 100, "h": 110, "l": 99, "c": 108}]
        self.assertEqual(quotes.price_touch(candles, {"onh": 109, "onl": 90}, 108), "ONH")
        candles = [{"t": "a", "o": 100, "h": 101, "l": 88, "c": 95}]
        self.assertEqual(quotes.price_touch(candles, {"onh": 120, "onl": 90}, 95), "ONL")
        self.assertIsNone(quotes.price_touch(candles, {"onh": 120, "onl": 80}, 95))

    def test_rows_read_the_tasty_column_names(self):
        frame = pd.DataFrame(
            {"o": [10, 11], "h": [12, 14], "l": [9, 10], "c": [11, 13]},
            index=pd.date_range("2026-12-10 09:30", periods=2, freq="min"),
        )
        rows = quotes._rows(frame)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[-1]["h"], 14)

    def test_missing_stream_returns_offline_without_raising(self):
        def boom(_home):
            raise RuntimeError("no credentials")

        quotes._fetch = boom
        quotes._candles = lambda _day: (_ for _ in ()).throw(AssertionError("candles should not run"))
        value = quotes.get_quotes(Path("/tmp/nowhere"), max_age=0)
        self.assertEqual(value["status"], "OFFLINE")
        self.assertIsNone(value["nq"]["price"])

    def test_backoff_keeps_the_last_tape(self):
        saved = {
            "nq": {"symbol": "NQ", "price": 100.0, "change": 1.0, "pct": 1.0, "source": "tastytrade"},
            "vix": {"symbol": "VIX", "price": 15.0, "change": 0.0, "pct": 0.0, "source": "yahoo"},
            "candles": [],
            "status": "LIVE",
        }
        quotes._cache["v"] = saved
        quotes._cache["t"] = 0.0
        quotes._backoff["until"] = 10**12
        value = quotes.get_quotes(Path("/tmp/nowhere"), max_age=0)
        self.assertEqual(value["nq"]["price"], 100.0)
        self.assertEqual(value["status"], "OFFLINE")

    def test_fake_tasty_stream_marks_a_fresh_quote_live(self):
        frame = pd.DataFrame(
            {"o": [100, 101], "h": [110, 102], "l": [99, 100], "c": [105, 101]},
            index=pd.date_range("2026-12-10 09:30", periods=2, freq="min"),
        )
        quotes._tape["rows"] = quotes._rows(frame)
        quotes._tape["source"] = "tastytrade"
        quotes._tape["t"] = quotes.time.time()

        def fake_fetch(_home):
            return {
                "nq": {
                    "symbol": "NQ",
                    "price": 105.0,
                    "change": 1.0,
                    "pct": 1.0,
                    "source": "tastytrade",
                    "fresh": True,
                    "detail": "/NQZ6",
                },
                "vix": {"symbol": "VIX", "price": 14.8, "change": -0.3, "pct": -2.0, "source": "yahoo"},
            }

        quotes._fetch = fake_fetch
        value = quotes.get_quotes(Path("/tmp/nowhere"), max_age=0, levels={"onh": 109, "onl": 90})
        self.assertEqual(value["status"], "LIVE")
        self.assertEqual(value["touch"], "ONH")
        self.assertEqual(value["nq"]["detail"], "/NQZ6")
        self.assertEqual(value["lines"][0]["name"], "OVERNIGHT HIGH")
        self.assertEqual(len(value["candles"]), 2)

    def test_cached_quote_picks_up_candles_when_the_tape_arrives(self):
        quotes._cache["v"] = {
            "nq": {"symbol": "NQ", "price": 100.0, "change": 1.0, "pct": 1.0, "source": "yahoo"},
            "vix": {"symbol": "VIX", "price": 15.0, "change": 0.0, "pct": 0.0, "source": "yahoo"},
            "candles": [],
            "status": "DELAYED",
        }
        quotes._cache["t"] = quotes.time.time()
        quotes._tape["rows"] = [{"t": "a", "o": 1, "h": 2, "l": 1, "c": 2}]
        quotes._tape["source"] = "yahoo"
        value = quotes.get_quotes(Path("/tmp/nowhere"), max_age=20, levels={"onh": 3, "onl": 0})
        self.assertEqual(len(value["candles"]), 1)
        self.assertEqual(value["status"], "DELAYED")

    def test_stale_tasty_quote_is_delayed(self):
        self.assertEqual(quotes._status({"source": "tastytrade", "fresh": False}, "offline"), "DELAYED")
        self.assertEqual(quotes._status({"source": "yahoo"}, "yahoo"), "DELAYED")
        self.assertEqual(quotes._status({"source": "offline"}, "offline"), "OFFLINE")


if __name__ == "__main__":
    unittest.main()
