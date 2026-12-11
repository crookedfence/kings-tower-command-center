"""NQ session clock. Equity-index futures, America/New_York.

Sunday 6:00 PM through Friday 5:00 PM is the Globex week. Monday through
Thursday halt from 5:00 PM to 6:00 PM. Regular hours are 9:30 AM to 4:00 PM.
The feed status (LIVE, DELAYED, OFFLINE) is a separate label.

Holiday and early-close dates come from kings_call.cme_calendar when that
table is importable. It lists full closures and early closes through 2027.
It does not list every abbreviated Globex reopen, so a holiday session is
treated as closed for the whole trade date.
"""

from __future__ import annotations

import datetime as dt
import sys
from zoneinfo import ZoneInfo

NY = ZoneInfo("America/New_York")
RTH_OPEN = 9 * 60 + 30
RTH_CLOSE = 16 * 60
HALT_START = 17 * 60
REOPEN = 18 * 60


def _as_et(moment: dt.datetime | None) -> dt.datetime:
    if moment is None:
        moment = dt.datetime.now(dt.timezone.utc)
    if moment.tzinfo is None:
        return moment.replace(tzinfo=NY)
    return moment.astimezone(NY)


def _minutes(moment: dt.datetime) -> int:
    return moment.hour * 60 + moment.minute


def trade_date(moment: dt.datetime) -> dt.date:
    """The futures trade date. The evening reopen belongs to the next date."""
    moment = _as_et(moment)
    if _minutes(moment) >= REOPEN:
        return moment.date() + dt.timedelta(days=1)
    return moment.date()


def _calendar(day: dt.date) -> dict | None:
    """None when the holiday table cannot be read. Otherwise a small overlay."""
    try:
        from kings_tower.paths import vendored_home
        home = str(vendored_home())
        if home not in sys.path:
            sys.path.insert(0, home)
        from kings_call.cme_calendar import session
        info = session(day.isoformat())
    except Exception:
        return None
    reason = str(info.get("reason") or "")
    if not info.get("trade") and "weekend" not in reason:
        return {"closed": True, "reason": reason}
    close_min = info.get("close_min")
    if info.get("half") or (isinstance(close_min, int) and close_min < RTH_CLOSE):
        return {"close_min": int(close_min), "reason": reason}
    return {}


def market_phase(moment: dt.datetime | None = None) -> dict:
    moment = _as_et(moment)
    minutes = _minutes(moment)
    weekday = moment.weekday()
    weekend = (
        (weekday == 4 and minutes >= HALT_START)
        or weekday == 5
        or (weekday == 6 and minutes < REOPEN)
    )
    overlay = None if weekend else _calendar(trade_date(moment))
    if weekend:
        phase, label = "weekend", "WEEKEND CLOSED"
    elif overlay and overlay.get("closed"):
        phase, label = "holiday", "HOLIDAY CLOSED"
    elif weekday <= 3 and HALT_START <= minutes < REOPEN:
        phase, label = "halt", "DAILY HALT"
    elif overlay and overlay.get("close_min") and overlay["close_min"] <= minutes < REOPEN:
        phase, label = "early", "EARLY CLOSE"
    else:
        rth_end = RTH_CLOSE
        if overlay and overlay.get("close_min"):
            rth_end = overlay["close_min"]
        if weekday < 5 and RTH_OPEN <= minutes < rth_end:
            phase, label = "rth", "RTH OPEN"
        else:
            phase, label = "globex", "GLOBEX OPEN"
    banner = phase == "rth" and minutes < RTH_OPEN + 20
    clock = moment.strftime("%-I:%M %p ET")
    return {
        "phase": phase,
        "label": label,
        "banner": banner,
        "clock": clock,
        "reason": None if not overlay else overlay.get("reason"),
    }
