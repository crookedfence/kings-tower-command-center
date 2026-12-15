"""Headless King's Call clock.

This is the only process that should run the daily jobs. The window never
calls them. A lock file stops a second copy, and a still-running
``kc.py serve --auto`` is left alone instead of doubled.

Jobs stay inside kings_call (plan, update, grade, sim). This file does not
send trades. Logs go to ~/.config/kings-tower/scheduler.log.
"""

from __future__ import annotations

import datetime as dt
import fcntl
import json
import os
import sys
import time
from pathlib import Path
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
SERVICE_NAME = "kings-tower-scheduler.service"
JOBS = (
    ("09:20", "9:20 AM plan"),
    ("10:00", "10:00 AM update"),
    ("16:30", "4:30 PM grade"),
)
# (key, clock, kings_call phase). The strategy functions are unchanged.
SLOTS = (
    ("pre", "09:20", "premarket"),
    ("open", "10:00", "open"),
    ("grade", "16:30", "grade"),
)
_SECRET_MARKERS = ("bearer", "secret", "token", "password", "refresh", ".env")


def _public_failure(exc: BaseException) -> str:
    """One log line. A message that looks like a credential is reduced to the error type."""
    text = " ".join(str(exc).split())
    lowered = text.lower()
    if not text or any(mark in lowered for mark in _SECRET_MARKERS):
        return type(exc).__name__
    return f"{type(exc).__name__}: {text[:200]}"


def job_failure_line(label: str, exc: BaseException) -> str:
    return f"{label} failed, will retry: {_public_failure(exc)}"


def config_dir() -> Path:
    return Path.home() / ".config" / "kings-tower"


def log_path() -> Path:
    return config_dir() / "scheduler.log"


def status_path() -> Path:
    return config_dir() / "scheduler-status.json"


def lock_path() -> Path:
    return config_dir() / "scheduler.lock"


def log(message: str) -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    line = dt.datetime.now().astimezone().isoformat(timespec="seconds") + " " + message
    print(line, flush=True)
    with log_path().open("a", encoding="utf-8") as handle:
        handle.write(line + "\n")


def now_et() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).astimezone(NY)


def resolve_call_home() -> Path:
    """Folder whose kings_call package, .env, and notebook the jobs should use."""
    from kings_tower.paths import read_config, valid_home, vendored_home

    configured = read_config().get("kings_call_home")
    if configured:
        chosen = Path(configured).expanduser()
        if valid_home(chosen):
            return chosen.resolve()
    env = os.environ.get("KINGS_CALL_HOME")
    if env:
        chosen = Path(env).expanduser()
        if valid_home(chosen):
            return chosen.resolve()
    home = Path.home() / "kings-call-python"
    if valid_home(home):
        return home.resolve()
    return vendored_home().resolve()


def find_kc_auto() -> list[dict]:
    """Other processes already running ``kc.py serve --auto``."""
    found = []
    me = os.getpid()
    proc = Path("/proc")
    if not proc.is_dir():
        return found
    for entry in proc.iterdir():
        if not entry.name.isdigit():
            continue
        pid = int(entry.name)
        if pid == me:
            continue
        try:
            raw = (entry / "cmdline").read_bytes()
        except OSError:
            continue
        cmd = raw.replace(b"\x00", b" ").decode("utf-8", errors="replace")
        if "kc.py" in cmd and "serve" in cmd and "--auto" in cmd:
            found.append({"pid": pid, "cmd": " ".join(cmd.split())[:240]})
    return found


class SingleScheduler:
    """Exclusive lock. A second Kings Tower scheduler exits instead of looping."""

    def __init__(self, path: Path):
        self.path = path
        self.handle = None

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = open(self.path, "a+", encoding="utf-8")
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            self.handle.seek(0)
            holder = self.handle.read().strip() or "unknown"
            self.handle.close()
            self.handle = None
            raise RuntimeError(f"scheduler lock is held ({holder})")
        self.handle.seek(0)
        self.handle.truncate()
        self.handle.write(json.dumps({"pid": os.getpid(), "role": "kings-tower"}) + "\n")
        self.handle.flush()

    def release(self) -> None:
        if self.handle is None:
            return
        try:
            fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
            self.handle.close()
        except OSError:
            pass
        self.handle = None


def next_job(moment: dt.datetime | None = None, session_fn=None) -> dict | None:
    """Next 9:20 / 10:00 / 16:30 slot on a trading day. Display only."""
    moment = moment or now_et()
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=NY)
    else:
        moment = moment.astimezone(NY)
    for offset in range(0, 12):
        day = moment.date() + dt.timedelta(days=offset)
        if session_fn is not None:
            try:
                trade = bool(session_fn(day.isoformat())["trade"])
            except Exception:
                trade = day.weekday() < 5
        else:
            trade = day.weekday() < 5
        if not trade:
            continue
        for hm, label in JOBS:
            hour, minute = (int(part) for part in hm.split(":"))
            stamp = dt.datetime(day.year, day.month, day.day, hour, minute, tzinfo=NY)
            if stamp > moment:
                return {"label": label, "at": stamp.isoformat(timespec="minutes"), "hm": hm}
    return None


def write_status(payload: dict) -> None:
    config_dir().mkdir(parents=True, exist_ok=True)
    path = status_path()
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    tmp.replace(path)


def read_status() -> dict | None:
    path = status_path()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _pid_alive(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def systemctl_state() -> str:
    import subprocess
    try:
        result = subprocess.run(
            ["systemctl", "--user", "is-active", SERVICE_NAME],
            capture_output=True, text=True, timeout=4, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return "unknown"
    return (result.stdout or result.stderr or "unknown").strip().splitlines()[0:1][0] if (result.stdout or result.stderr) else "unknown"


def service_status(home: Path | None = None) -> dict:
    """What the window shows. Does not start or run jobs."""
    foreign = find_kc_auto()
    stored = read_status() or {}
    beat = stored.get("beat")
    fresh = False
    if isinstance(beat, str):
        try:
            when = dt.datetime.fromisoformat(beat)
            if when.tzinfo is None:
                when = when.replace(tzinfo=dt.datetime.now().astimezone().tzinfo)
            fresh = (dt.datetime.now().astimezone() - when).total_seconds() < 90
        except ValueError:
            fresh = False
    pid = int(stored.get("pid") or 0)
    running = bool(fresh and stored.get("state") == "running" and _pid_alive(pid))
    unit = systemctl_state()
    if running:
        label = "running"
    elif foreign:
        label = "blocked"
    elif unit in ("active", "activating"):
        label = "running"
        running = True
    elif unit in ("inactive", "failed", "dead"):
        label = "stopped"
    else:
        label = "stopped" if unit in ("unknown", "") else unit
    upcoming = stored.get("next") if running else None
    if not upcoming:
        upcoming = _next_for_display()
    return {
        "label": label,
        "running": running,
        "unit": unit,
        "pid": pid if running else None,
        "next": upcoming,
        "home": stored.get("home") or (str(home) if home else ""),
        "foreign": foreign,
        "detail": _detail(label, upcoming, foreign),
    }


def _next_for_display() -> dict | None:
    session_fn = None
    try:
        from kings_tower.paths import valid_home
        home = resolve_call_home()
        if valid_home(home) and str(home) not in sys.path:
            sys.path.insert(0, str(home))
        from kings_call import cme_calendar as cal
        session_fn = cal.session
    except Exception:
        session_fn = None
    return next_job(session_fn=session_fn)


def _detail(label: str, upcoming: dict | None, foreign: list) -> str:
    if foreign:
        pid = foreign[0]["pid"]
        return f"kc.py serve --auto is already running (pid {pid}). Kings Tower will not start a second clock."
    when = ""
    if upcoming and upcoming.get("label"):
        when = f" Next: {upcoming['label']}."
    if label == "running":
        return "The clock is running in the background." + when
    return "The background clock is stopped." + when


def recent_job_runs(home: Path, limit: int = 12) -> list[dict]:
    """Read the notebook's job log. Read-only. Empty if there is no database."""
    import sqlite3
    from kings_tower.desk import database_file

    db = database_file(home)
    if not db.is_file():
        return []
    uri = "file:" + str(db) + "?mode=ro"
    try:
        con = sqlite3.connect(uri, uri=True)
    except sqlite3.Error:
        return []
    try:
        rows = con.execute(
            "SELECT at, job, date, ok, msg FROM job_runs ORDER BY rowid DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
    except sqlite3.Error:
        return []
    finally:
        con.close()
    return [
        {"at": row[0], "job": row[1], "date": row[2], "ok": bool(row[3]), "msg": row[4] or ""}
        for row in rows
    ]


def activity(home: Path) -> dict:
    return {"service": service_status(home), "events": recent_job_runs(home)}


def _remember(done: set[str]) -> None:
    stored = read_status() or {}
    stored["fired"] = sorted(done)
    write_status(stored)


def _heartbeat(home: Path, state: str, message: str = "") -> None:
    upcoming = None
    try:
        if str(home) not in sys.path:
            sys.path.insert(0, str(home))
        from kings_call import cme_calendar as cal
        upcoming = next_job(session_fn=cal.session)
    except Exception:
        upcoming = next_job()
    previous = read_status() or {}
    write_status({
        "state": state,
        "pid": os.getpid(),
        "beat": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
        "home": str(home),
        "next": upcoming,
        "message": message,
        "fired": previous.get("fired") or [],
    })


def _watch_for_foreign(home: Path) -> None:
    while True:
        time.sleep(20)
        foreign = find_kc_auto()
        if foreign:
            log(
                "stopping: kc.py serve --auto appeared "
                f"(pid {foreign[0]['pid']}). One clock only."
            )
            _heartbeat(home, "stopped", "blocked by kc.py serve --auto")
            os._exit(0)
        _heartbeat(home, "running")


def _hm_to_minutes(hm: str) -> int:
    hour, minute = (int(part) for part in hm.split(":"))
    return hour * 60 + minute


def _in_window(hm: str, start: str, minutes: int = 20) -> bool:
    now = _hm_to_minutes(hm)
    begin = _hm_to_minutes(start)
    return begin <= now < begin + minutes


def _bind_contract(day: str) -> None:
    """Point kings_call's existing data hooks at the tower's contract. No strategy edit."""
    from kings_tower.contract import resolve
    from kings_tower.paths import read_config

    override = read_config().get("contract")
    spec = resolve(day, override if isinstance(override, str) else None)
    os.environ["KC_NQ_TICKER"] = spec["yahoo"]
    try:
        from kings_call import tasty
        tasty.symbol = lambda _day, root="NQ": spec["tasty"]
    except Exception:
        return


def fired_token(day: str, key: str) -> str:
    return f"{day}|{key}"


def load_fired(now: dt.datetime | None = None) -> set[str]:
    """Jobs already announced. Survives a service restart. Drops tokens older than 4 days."""
    moment = now or now_et()
    cutoff = (moment.date() - dt.timedelta(days=4)).isoformat()
    stored = read_status() or {}
    kept = set()
    for item in stored.get("fired") or []:
        if isinstance(item, str) and item[:10] >= cutoff:
            kept.add(item)
    return kept


def _clock(home: Path) -> None:
    """Run the 9:20 plan, 10:00 update, and 4:30 grade. Retries for 20 minutes."""
    from kings_call import cme_calendar as cal
    from kings_call import jobs

    done = load_fired()
    while True:
        moment = now_et()
        day = moment.date().isoformat()
        hm = moment.strftime("%H:%M")
        try:
            trade = bool(cal.session(day)["trade"])
        except Exception:
            trade = moment.weekday() < 5
        if trade:
            for key, when, phase in SLOTS:
                token = fired_token(day, key)
                if token in done or not _in_window(hm, when):
                    continue
                try:
                    _bind_contract(day)
                    if phase == "grade":
                        message = jobs.grade(day)
                    else:
                        message = jobs.morning(day, phase)
                    log(str(message))
                    done.add(token)
                    _remember(done)
                    from kings_tower.notify import desktop_alert
                    desktop_alert("Kings Tower", str(message)[:180])
                except Exception as exc:
                    label = next((name for hm, name in JOBS if hm == when), key)
                    log(job_failure_line(label, exc))
        entry = fired_token(day, "entry")
        if trade and _in_window(hm, "09:30", 2) and entry not in done:
            from kings_tower.notify import desktop_alert
            desktop_alert("The Call", "9:30 open. The plan is a market order at the open.")
            done.add(entry)
            _remember(done)
        _outcome_alert(home, day, done)
        _heartbeat(home, "running")
        _sync_lan(home)
        time.sleep(5 if _in_window(hm, "09:20", 20) or _in_window(hm, "09:55", 15) else 20)


def _sync_lan(home: Path) -> None:
    try:
        from kings_tower.lan import sync
        sync(home, demo=False)
    except Exception as exc:
        log(f"phone link skipped: {_public_failure(exc)}")


def _outcome_alert(home: Path, day: str, done: set) -> None:
    """One popup when today's sim result first shows a hit, stop, or time exit."""
    try:
        from kings_tower.desk import build_state
        state = build_state(home, "config", False)
    except Exception:
        return
    for bot in state.get("bots") or []:
        if bot.get("id") != "the_call":
            continue
        status = str((bot.get("room_signal") or {}).get("status") or "")
        if status not in ("TARGET HIT", "STOPPED", "TIME EXIT", "SKIPPED"):
            continue
        key = fired_token(day, "outcome-" + status)
        if key in done:
            return
        from kings_tower.notify import desktop_alert
        desktop_alert("The Call", status)
        done.add(key)
        _remember(done)
        return


def serve() -> int:
    """Run until the machine sleeps. Returns 0 if another clock is already up."""
    home = resolve_call_home()
    from kings_tower.paths import valid_home

    if not valid_home(home):
        log(f"King's Call folder is missing: {home}")
        return 1
    foreign = find_kc_auto()
    if foreign:
        log(_detail("blocked", None, foreign))
        _heartbeat(home, "stopped", "blocked by kc.py serve --auto")
        return 0
    lock = SingleScheduler(lock_path())
    try:
        lock.acquire()
    except RuntimeError as exc:
        log(str(exc))
        return 0
    log(f"scheduler started pid={os.getpid()} home={home}")
    _sync_lan(home)
    if str(home) not in sys.path:
        sys.path.insert(0, str(home))
    os.chdir(home)
    import threading
    threading.Thread(target=_watch_for_foreign, args=(home,), daemon=True).start()
    _heartbeat(home, "running")
    try:
        _clock(home)
    except KeyboardInterrupt:
        log("scheduler stopped")
        return 0
    except Exception as exc:
        log(f"scheduler failed: {_public_failure(exc)}")
        return 1
    finally:
        _heartbeat(home, "stopped")
        lock.release()
    return 0


def main() -> int:
    try:
        return serve()
    except Exception as exc:
        log(f"scheduler failed: {_public_failure(exc)}")
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
