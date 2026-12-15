"""Failure, clock, and safety checks that do not touch a live broker."""

import datetime as dt
import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from zoneinfo import ZoneInfo

from kings_tower.contract import resolve, settlement_from_bars
from kings_tower.market import market_phase
from kings_tower.paths import read_config

NY = ZoneInfo("America/New_York")
ROOT = Path(__file__).resolve().parent.parent


class FeedFailureTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["KINGS_TOWER_CONFIG"] = str(Path(self.tmp.name) / "missing.json")
        import kings_tower.quotes as quotes
        quotes._cache["v"] = None
        quotes._cache["t"] = 0.0
        quotes._backoff["n"] = 0
        quotes._backoff["until"] = 0.0
        self.quotes = quotes

    def tearDown(self):
        os.environ.pop("KINGS_TOWER_CONFIG", None)
        self.tmp.cleanup()

    def _fetch(self, tasty, yahoo, vix):
        q = self.quotes
        original = (q._tasty_nq, q._yahoo_nq, q._yahoo_vix)
        q._tasty_nq = tasty
        q._yahoo_nq = yahoo
        q._yahoo_vix = vix
        try:
            return q._fetch(Path(self.tmp.name))
        finally:
            q._tasty_nq, q._yahoo_nq, q._yahoo_vix = original

    def test_auth_failure_falls_through_to_yahoo(self):
        def yahoo(day, spec):
            return {"symbol": "NQ", "price": 25000.0, "source": "yahoo", "contract": spec["code"], "label": spec["label"]}
        got = self._fetch(lambda day, spec: None, yahoo, lambda: None)
        self.assertEqual(got["nq"]["source"], "yahoo")
        self.assertEqual(got["nq"]["price"], 25000.0)
        self.assertEqual(got["vix"]["source"], "offline")

    def test_yahoo_down_still_uses_the_feed(self):
        def tasty(day, spec):
            return {"symbol": "NQ", "price": 25100.0, "source": "tastytrade", "contract": spec["code"], "label": spec["label"]}
        def boom(day, spec):
            raise RuntimeError("yahoo down")
        got = self._fetch(tasty, boom, lambda: None)
        self.assertEqual(got["nq"]["source"], "tastytrade")

    def test_both_feeds_down_is_offline_without_a_price(self):
        def boom(*_a, **_k):
            raise RuntimeError("down")
        got = self._fetch(boom, boom, boom)
        self.assertIsNone(got["nq"]["price"])
        self.assertEqual(got["nq"]["source"], "offline")
        self.assertIsNone(got["vix"]["price"])

    def test_missing_settle_hides_the_change(self):
        self.assertIsNone(settlement_from_bars(None, dt.datetime(2026, 12, 11, 17, 0, tzinfo=NY)))


class ClockAndRecordTests(unittest.TestCase):
    def test_weekend_globex_is_closed(self):
        saturday = dt.datetime(2026, 12, 12, 11, 0, tzinfo=NY)
        phase = market_phase(saturday)
        self.assertEqual(phase["phase"], "weekend")
        self.assertIn("CLOSED", phase["label"])

    def test_roll_day_moves_to_h7(self):
        self.assertEqual(resolve("2026-12-17")["code"], "NQZ6")
        self.assertEqual(resolve("2026-12-18")["code"], "NQH7")

    def test_missing_config_is_empty(self):
        os.environ["KINGS_TOWER_CONFIG"] = "/tmp/kt-no-such-config.json"
        try:
            self.assertEqual(read_config(), {})
        finally:
            os.environ.pop("KINGS_TOWER_CONFIG", None)

    def test_corrupt_record_does_not_raise(self):
        from kings_tower.desk import load_book
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            seed = home / "seed"
            seed.mkdir()
            (seed / "kings_call_record.json").write_text("{not json", encoding="utf-8")
            book, _origin = load_book(home, True)
            self.assertIsNotNone(book)

    def test_mute_blocks_the_alert(self):
        from kings_tower.notify import alerts_enabled, desktop_alert, set_muted
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KINGS_TOWER_CONFIG"] = str(Path(tmp) / "config.json")
            try:
                set_muted(True)
                self.assertFalse(alerts_enabled())
                self.assertFalse(desktop_alert("Kings Tower", "should not show"))
                mode = Path(os.environ["KINGS_TOWER_CONFIG"]).stat().st_mode & 0o777
                self.assertEqual(mode, 0o600)
            finally:
                os.environ.pop("KINGS_TOWER_CONFIG", None)

    def test_video_fallback_keeps_the_plate(self):
        text = (ROOT / "web" / "js" / "room.js").read_text(encoding="utf-8")
        self.assertIn("this.plate.hidden = false", text)
        self.assertIn(".webm", text)
        self.assertNotIn(".mp4", text)
        self.assertIn("currentTime", text)
        self.assertIn("_startFrames", text)
        self.assertIn('setAttribute("playsinline"', text)
        self.assertIn("motionSample", text)
        self.assertIn("esc(String(plan.direction", text)
        self.assertIn("esc(quote.label", text)
        self.assertNotIn("Rotate for the full room", text)
        self.assertNotIn("scroll for full room", text.lower())
        css = (ROOT / "web" / "css" / "app.css").read_text(encoding="utf-8")
        self.assertIn("transition: opacity 180ms linear", css)
        self.assertNotIn("scale(1.06)", css)
        self.assertIn("prefers-reduced-motion", css)

    def test_no_order_route_on_the_phone_page(self):
        text = (ROOT / "kings_tower" / "lan.py").read_text(encoding="utf-8")
        for needle in ("place_order", "submit_order", "/orders", "order-entry"):
            self.assertNotIn(needle, text)
        self.assertIn("405", text)


class InstallTwiceTests(unittest.TestCase):
    def test_install_sh_is_safe_to_run_twice(self):
        home = Path(tempfile.mkdtemp(prefix="kt-install-"))
        env = os.environ.copy()
        env["HOME"] = str(home)
        env.pop("XDG_RUNTIME_DIR", None)
        script = ROOT / "install.sh"
        first = subprocess.run(["bash", str(script)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(first.returncode, 0, first.stderr[-500:])
        cfg = home / ".config" / "kings-tower" / "config.json"
        if cfg.is_file():
            cfg.write_text(json.dumps({"kings_call_home": "/keep/this", "lan": {"enabled": False}}) + "\n", encoding="utf-8")
        second = subprocess.run(["bash", str(script)], cwd=ROOT, env=env, capture_output=True, text=True, timeout=180)
        self.assertEqual(second.returncode, 0, second.stderr[-500:])
        if cfg.is_file():
            saved = json.loads(cfg.read_text(encoding="utf-8"))
            self.assertEqual(saved.get("kings_call_home"), "/keep/this")


if __name__ == "__main__":
    unittest.main()
