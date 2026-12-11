"""Which NQ contract the tower quotes.

``auto`` stays on the expiring quarter until that contract's expiry, the
third Friday, which is what TradingView NQ1!/MNQ1! was still showing on
the evening of 2026-12-10 (NQZ6). It does not roll on the CME Thursday
eight days earlier. A config value ``NQZ6`` or ``NQH7`` wins over auto.
The strategy math is not here.
"""

from __future__ import annotations

import datetime as dt

MONTHS = {3: "H", 6: "M", 9: "U", 12: "Z"}
CODES = {"H": 3, "M": 6, "U": 9, "Z": 12}


def _day(value) -> dt.date:
    if isinstance(value, dt.datetime):
        return value.date()
    if isinstance(value, dt.date):
        return value
    return dt.date.fromisoformat(str(value)[:10])


def third_friday(year: int, month: int) -> dt.date:
    first = dt.date(year, month, 1)
    friday = first + dt.timedelta(days=(4 - first.weekday()) % 7)
    return friday + dt.timedelta(days=14)


def front_month(day) -> tuple[int, int]:
    """(year, month) of the expiring front quarter. Expiry day rolls to the next."""
    current = _day(day)
    year = current.year
    for month in (3, 6, 9, 12):
        if current < third_friday(year, month):
            return year, month
    return year + 1, 3


def _parse_code(text: str) -> tuple[int, int] | None:
    raw = text.strip().upper().replace("/", "").replace(" ", "")
    if raw in ("", "AUTO"):
        return None
    if raw.startswith("NQ") and len(raw) >= 4:
        raw = raw[2:]
    letter = raw[0]
    if letter not in CODES or not raw[1:].isdigit():
        raise ValueError(f"contract override must look like NQZ6 or NQH7, got {text!r}")
    year_digit = int(raw[1:]) % 10
    # The decade is the one that contains `day` when we know it; callers pass a full year via from_code.
    return letter, year_digit


def from_code(text: str, day) -> tuple[int, int]:
    parsed = _parse_code(text)
    if parsed is None:
        return front_month(day)
    letter, year_digit = parsed
    anchor = _day(day).year
    decade = anchor - (anchor % 10)
    year = decade + year_digit
    if year < anchor - 5:
        year += 10
    return year, CODES[letter]


def describe(year: int, month: int) -> dict:
    letter = MONTHS[month]
    digit = year % 10
    code = f"NQ{letter}{digit}"
    return {
        "code": code,
        "label": f"NQ {letter}{digit}",
        "tasty": f"/{code}",
        "yahoo": f"NQ{letter}{year % 100:02d}.CME",
        "year": year,
        "month": month,
    }


def resolve(day, override: str | None = None) -> dict:
    """Contract for a session. ``override`` None or ``auto`` uses the CME roll."""
    if override and override.strip().lower() not in ("", "auto"):
        year, month = from_code(override, day)
    else:
        year, month = front_month(day)
    spec = describe(year, month)
    spec["mode"] = "auto" if not override or override.strip().lower() in ("", "auto") else "config"
    return spec


def within_band(value: float, last: float, tol: float = 0.015) -> bool:
    """True when a price is close enough to the header to be the same contract."""
    try:
        value = float(value)
        last = float(last)
    except (TypeError, ValueError):
        return False
    if last == 0:
        return False
    return abs(value - last) / abs(last) <= tol


def settlement_moment(now: dt.datetime) -> dt.datetime:
    """17:00 ET settle that closed before the session now in progress.

    Equity-index settlement is 16:00 CT, which is 17:00 ET. A session opens
    at 18:00 ET, so an evening print uses that calendar day's 17:00 bar.
    """
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    moment = now.astimezone(ny) if now.tzinfo else now.replace(tzinfo=ny)
    day = moment.date()
    if moment.hour < 18:
        day = day - dt.timedelta(days=1)
    while day.weekday() >= 5:
        day -= dt.timedelta(days=1)
    return dt.datetime(day.year, day.month, day.day, 17, 0, tzinfo=ny)


def settlement_from_bars(frame, when: dt.datetime) -> tuple[float, str] | None:
    """Close of the last bar at or before 17:00 ET, if one exists within 10 minutes."""
    import pandas as pd
    from zoneinfo import ZoneInfo

    if frame is None or len(frame) == 0:
        return None
    ny = ZoneInfo("America/New_York")
    data = frame.copy()
    if getattr(data.index, "tz", None) is None:
        data.index = data.index.tz_localize(ny)
    else:
        data.index = data.index.tz_convert(ny)
    when_ts = pd.Timestamp(when).tz_convert(ny)
    window = data[(data.index >= when_ts - pd.Timedelta(minutes=10)) & (data.index <= when_ts)]
    if window.empty:
        return None
    column = "c" if "c" in window.columns else "close"
    stamp = window.index[-1]
    return float(window[column].iloc[-1]), stamp.strftime("%Y-%m-%d %H:%M ET")


def pack_market(spec: dict, last: float, prev: float, candles: list) -> dict:
    """One payload. Quote, previous settle, and candles name the same contract."""
    change = last - prev
    pct = (change / prev * 100.0) if prev else None
    nq = {
        "symbol": "NQ",
        "contract": spec["code"],
        "label": spec["label"],
        "tasty": spec["tasty"],
        "yahoo": spec["yahoo"],
        "settle_symbol": spec["code"],
        "price": last,
        "prev": prev,
        "change": change,
        "pct": pct,
    }
    return {
        "contract": spec["code"],
        "nq": nq,
        "candle_contract": spec["code"],
        "candles": candles,
    }
