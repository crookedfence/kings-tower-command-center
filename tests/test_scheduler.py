import json
import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from kings_tower.scheduler import (
    SingleScheduler,
    _public_failure,
    find_kc_auto,
    fired_token,
    job_failure_line,
    load_fired,
    next_job,
    read_status,
    recent_job_runs,
    write_status,
)

NY = ZoneInfo("America/New_York")


class SchedulerTests(unittest.TestCase):
    def test_next_job_is_in_the_future_on_a_weekday(self):
        moment = datetime(2026, 12, 10, 8, 0, tzinfo=NY)  # Thursday
        upcoming = next_job(moment, session_fn=lambda day: {"trade": True})
        self.assertEqual(upcoming["hm"], "09:20")
        self.assertIn("plan", upcoming["label"])

    def test_next_job_skips_weekends_when_told(self):
        moment = datetime(2026, 12, 12, 10, 0, tzinfo=NY)  # Saturday
        upcoming = next_job(moment, session_fn=lambda day: {"trade": datetime.fromisoformat(day).weekday() < 5})
        self.assertEqual(upcoming["at"][:10], "2026-12-14")
        self.assertEqual(upcoming["hm"], "09:20")

    def test_lock_allows_one_holder(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "scheduler.lock"
            first = SingleScheduler(path)
            second = SingleScheduler(path)
            first.acquire()
            with self.assertRaises(RuntimeError):
                second.acquire()
            first.release()
            second.acquire()
            second.release()

    def test_foreign_scan_ignores_this_process(self):
        found = find_kc_auto()
        self.assertFalse(any(row["pid"] == os.getpid() for row in found))

    def test_missing_notebook_has_no_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            os.environ.pop("KC_DB", None)
            self.assertEqual(recent_job_runs(home), [])

    def test_window_does_not_run_jobs(self):
        root = Path(__file__).resolve().parent.parent
        for name in ("window.py", "desk.py", "cli.py", "bots.py"):
            text = (root / "kings_tower" / name).read_text(encoding="utf-8")
            self.assertNotIn("auto_loop", text, name)
            self.assertNotIn("jobs.morning", text, name)
        ui = (root / "web" / "js" / "ui.js").read_text(encoding="utf-8")
        self.assertNotIn("auto_loop", ui)

    def test_next_job_after_midnight_is_the_morning_plan(self):
        moment = datetime(2026, 12, 10, 23, 50, tzinfo=NY)
        upcoming = next_job(moment, session_fn=lambda day: {"trade": datetime.fromisoformat(day).weekday() < 5})
        self.assertEqual(upcoming["at"][:10], "2026-12-11")
        self.assertEqual(upcoming["hm"], "09:20")

    def test_dst_morning_still_lands_on_nine_twenty_five(self):
        # 2026-03-08 is the US spring-forward. The plan is after the jump.
        moment = datetime(2026, 3, 8, 8, 30, tzinfo=NY)
        upcoming = next_job(moment, session_fn=lambda day: {"trade": True})
        self.assertEqual(upcoming["hm"], "09:20")

    def test_restart_does_not_repeat_a_fired_alert(self):
        with tempfile.TemporaryDirectory() as tmp:
            os.environ["KINGS_TOWER_CONFIG"] = str(Path(tmp) / "nope.json")
            # status file lives under ~/.config unless we patch config_dir
            import kings_tower.scheduler as scheduler
            original = scheduler.config_dir
            scheduler.config_dir = lambda: Path(tmp)
            try:
                write_status({"fired": [
                    fired_token("2026-12-11", "pre"),
                    fired_token("2026-12-01", "pre"),
                ]})
                loaded = load_fired(datetime(2026, 12, 11, 9, 30, tzinfo=NY))
                self.assertIn(fired_token("2026-12-11", "pre"), loaded)
                self.assertNotIn(fired_token("2026-12-01", "pre"), loaded)
            finally:
                scheduler.config_dir = original

    def test_scheduler_calls_kings_call_at_the_new_clock(self):
        text = (Path(__file__).resolve().parent.parent / "kings_tower" / "scheduler.py").read_text(encoding="utf-8")
        self.assertIn('("09:20", "9:20 AM plan")', text)
        self.assertIn('("10:00", "10:00 AM update")', text)
        self.assertIn("jobs.morning", text)
        self.assertIn("jobs.grade", text)
        self.assertNotIn("auto_loop", text)
        self.assertNotIn("place_order", text)
        self.assertNotIn("/home/daddy", text)

    def test_a_failed_job_logs_the_reason_without_a_secret(self):
        line = job_failure_line("9:20 AM plan", RuntimeError("yahoo download failed"))
        self.assertIn("9:20 AM plan failed, will retry:", line)
        self.assertIn("yahoo download failed", line)
        hidden = _public_failure(RuntimeError("refresh token SECRETVALUE"))
        self.assertEqual(hidden, "RuntimeError")
        self.assertNotIn("SECRETVALUE", hidden)

    def test_call_home_prefers_this_user_over_a_fixed_account(self):
        """Config, then this user's folder. A fixed /home/<name> path must not win."""
        import kings_tower.paths as paths
        import kings_tower.scheduler as scheduler

        user_root = Path("/tmp/kt-this-user")
        user_call = user_root / "kings-call-python"
        other = Path("/home/daddy/kings-call-python")
        saved_env = os.environ.get("KINGS_CALL_HOME")
        saved_config = os.environ.get("KINGS_TOWER_CONFIG")
        os.environ.pop("KINGS_CALL_HOME", None)
        os.environ["KINGS_TOWER_CONFIG"] = "/tmp/kt-no-such-config.json"
        real_valid = paths.valid_home
        real_home = scheduler.Path.home

        def fake_valid(path):
            return Path(path) in (user_call, other)

        try:
            paths.valid_home = fake_valid
            scheduler.Path.home = classmethod(lambda cls: user_root)
            found = scheduler.resolve_call_home()
        finally:
            paths.valid_home = real_valid
            scheduler.Path.home = real_home
            if saved_env is None:
                os.environ.pop("KINGS_CALL_HOME", None)
            else:
                os.environ["KINGS_CALL_HOME"] = saved_env
            if saved_config is None:
                os.environ.pop("KINGS_TOWER_CONFIG", None)
            else:
                os.environ["KINGS_TOWER_CONFIG"] = saved_config
        self.assertEqual(found, user_call.resolve())

    def test_call_home_expands_a_tilde_in_config(self):
        import json
        import kings_tower.paths as paths
        import kings_tower.scheduler as scheduler

        user_root = Path("/tmp/kt-tilde-user")
        user_call = user_root / "kings-call-python"
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp) / "config.json"
            cfg.write_text(json.dumps({"kings_call_home": "~/kings-call-python"}), encoding="utf-8")
            saved = {
                "KINGS_TOWER_CONFIG": os.environ.get("KINGS_TOWER_CONFIG"),
                "KINGS_CALL_HOME": os.environ.get("KINGS_CALL_HOME"),
                "HOME": os.environ.get("HOME"),
            }
            os.environ["KINGS_TOWER_CONFIG"] = str(cfg)
            os.environ.pop("KINGS_CALL_HOME", None)
            os.environ["HOME"] = str(user_root)
            real_valid = paths.valid_home
            real_home = scheduler.Path.home
            try:
                paths.valid_home = lambda path: Path(path) == user_call
                scheduler.Path.home = classmethod(lambda cls: Path("/tmp/kt-not-this-home"))
                found = scheduler.resolve_call_home()
            finally:
                paths.valid_home = real_valid
                scheduler.Path.home = real_home
                for key, value in saved.items():
                    if value is None:
                        os.environ.pop(key, None)
                    else:
                        os.environ[key] = value
        self.assertEqual(found, user_call.resolve())


if __name__ == "__main__":
    unittest.main()
