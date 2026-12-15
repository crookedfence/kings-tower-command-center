"""Quote feed stays read-only and survives a dead stream."""

from __future__ import annotations

import sys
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
        quotes.yahoo_feed._block_until = 0.0
        empty = Path("/tmp/kt-quote-test-missing.json")
        if empty.exists():
            empty.unlink()
        quotes.yahoo_feed.tape_path = lambda: empty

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
        self.assertEqual(value["status"], "STALE")
        self.assertTrue(value["stale"])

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

    def test_yahoo_429_backs_off_and_does_not_call_again(self):
        calls = {"n": 0}

        class Response:
            status_code = 429
            headers = {"Retry-After": "45"}

            def json(self):
                return {}

        def fake_get(*_args, **_kwargs):
            calls["n"] += 1
            return Response()

        original = quotes.yahoo_feed.requests.get
        quotes.yahoo_feed.requests.get = fake_get
        quotes.yahoo_feed._block_until = 0.0
        try:
            with self.assertRaises(quotes.yahoo_feed.YahooError) as caught:
                quotes.yahoo_feed.chart("NQZ26.CME")
            self.assertIn("HTTP 429", str(caught.exception))
            with self.assertRaises(quotes.yahoo_feed.YahooError):
                quotes.yahoo_feed.chart("^VIX", "1d", "1mo")
        finally:
            quotes.yahoo_feed.requests.get = original
            quotes.yahoo_feed._block_until = 0.0
        self.assertEqual(calls["n"], 1)

    def test_disk_tape_is_served_stale_when_the_feed_is_down(self):
        path = Path("/tmp/kt-quote-test-tape.json")
        quotes.yahoo_feed.tape_path = lambda: path
        quotes.yahoo_feed.save_tape({
            "nq": {"symbol": "NQ", "price": 25000.0, "change": 1.0, "pct": 0.1, "source": "yahoo"},
            "vix": {"symbol": "VIX", "price": 16.0, "change": 0.0, "pct": 0.0, "source": "yahoo"},
            "candles": [{"t": "a", "o": 1, "h": 2, "l": 1, "c": 2}],
            "candle_source": "yahoo",
        })

        def boom(_home):
            raise RuntimeError("feed down")

        quotes._fetch = boom
        value = quotes.get_quotes(Path("/tmp/nowhere"), max_age=0)
        self.assertEqual(value["nq"]["price"], 25000.0)
        self.assertEqual(len(value["candles"]), 1)
        self.assertTrue(value["stale"])
        self.assertEqual(value["status"], "STALE")

    def test_a_reason_never_includes_the_exception_text(self):
        secret = "SECRETTOKENVALUE"
        reason = quotes._public_reason(RuntimeError("Authorization Bearer " + secret))
        self.assertEqual(reason, "RuntimeError")
        self.assertNotIn(secret, reason)

    def test_doctor_reports_probe_reasons_only(self):
        from kings_tower import doctor

        saved = {
            "tasty_auth": doctor.tasty_auth,
            "tasty_instrument": doctor.tasty_instrument,
            "tasty_quote": doctor.tasty_quote,
            "yahoo_nq": doctor.yahoo_nq,
            "yahoo_vix": doctor.yahoo_vix,
            "bars": doctor.bars,
        }
        doctor.tasty_auth = lambda _home: "HTTP 401"
        doctor.tasty_instrument = lambda _home: "credentials missing"
        doctor.tasty_quote = lambda _home: "credentials missing"
        doctor.yahoo_nq = lambda _home: "HTTP 429, retry in 120s"
        doctor.yahoo_vix = lambda: "HTTP 429, retry in 120s"
        doctor.bars = lambda _home: "yahoo HTTP 429, retry in 120s"
        try:
            lines = doctor.report(Path("/tmp/nowhere"))
        finally:
            for name, fn in saved.items():
                setattr(doctor, name, fn)
        self.assertEqual(lines[0], "tastytrade auth: HTTP 401")
        self.assertTrue(all("Bearer" not in line and "token" not in line.lower() for line in lines))

    def test_stale_tasty_quote_is_delayed(self):
        self.assertEqual(quotes._status({"source": "tastytrade", "fresh": False}, "offline"), "DELAYED")
        self.assertEqual(quotes._status({"source": "yahoo"}, "yahoo"), "DELAYED")
        self.assertEqual(quotes._status({"source": "offline"}, "offline"), "OFFLINE")

    def test_missing_websockets_is_named(self):
        self.assertEqual(
            quotes._bars_failure(ImportError("No module named 'websockets'")),
            "websockets is not installed",
        )
        self.assertEqual(quotes._bars_failure(ImportError("No module named 'pandas'")), "ImportError")

    def test_doctor_names_missing_websockets_when_yahoo_still_has_bars(self):
        from kings_tower import doctor

        home = Path(__file__).resolve().parent.parent / "vendor" / "kings-call-python"
        if str(home) not in sys.path:
            sys.path.insert(0, str(home))
        from kings_call import tasty
        saved_enabled = tasty.enabled
        saved_bars = tasty.bars_1m
        saved_yahoo = doctor._yahoo_bars

        def missing(*_args, **_kwargs):
            raise ImportError("No module named 'websockets'")

        tasty.enabled = lambda: True
        tasty.bars_1m = missing
        doctor._yahoo_bars = lambda *_args, **_kwargs: [{"c": 1}]
        try:
            self.assertEqual(doctor.bars(home), "websockets is not installed; yahoo ok")
        finally:
            tasty.enabled = saved_enabled
            tasty.bars_1m = saved_bars
            doctor._yahoo_bars = saved_yahoo
        root = Path(__file__).resolve().parent.parent
        requirements = (root / "requirements.txt").read_text(encoding="utf-8")
        project = (root / "pyproject.toml").read_text(encoding="utf-8")
        self.assertIn("websockets==", requirements)
        self.assertIn("websockets==", project)
        self.assertIn("segno==", project)


if __name__ == "__main__":
    unittest.main()
