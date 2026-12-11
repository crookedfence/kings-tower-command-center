"""1-minute NQ candles for the dashboard chart. READ-ONLY: it only fetches prices and never touches the plan, the call, the
database or any order endpoint. Today's session comes from tastytrade in real time when that works; any other day (or any
tastytrade error) comes from Yahoo Finance, the same sources the 9:15 job uses. It does not share state with the jobs."""
import time
import pandas as pd
from . import cme_calendar as CAL, engine as E
from .data import minute_bars, NY

_cache = {}


def _window(day):
    D0, ON0, OPEN, CLOSE = E.window(day)
    return D0, ON0, OPEN, CLOSE


def session_bars(day):
    """dict(candles=[{time,open,high,low,close,volume}], source, delayed, asof, note). 'time' is New York wall-clock time
    written as if it were UTC, so the chart axis shows Eastern times with no time-zone maths in the browser."""
    day = str(day)[:10]
    now = pd.Timestamp.now(tz=NY)
    D0, ON0, OPEN, CLOSE = _window(day)
    live = now < CLOSE + pd.Timedelta(hours=1) and now >= ON0
    ttl = 20 if live else 3600
    hit = _cache.get(day)
    if hit and time.time() - hit[0] < ttl:
        return hit[1]
    src, delayed, note, b = "Yahoo Finance", True, "", None
    if live:
        try:
            from . import tasty as TT
            if TT.enabled():
                b = E._live_bars(day, ON0)[["o", "h", "l", "c", "v"]]; src, delayed = "tastytrade", False
        except Exception as e:
            b = None; note = f"tastytrade unavailable ({type(e).__name__}); showing Yahoo (delayed)"
    if b is None or not len(b):
        tk = E.nq_ticker(day)
        lo, hi = (D0 - pd.Timedelta(days=1)).date(), (D0 + pd.Timedelta(days=1)).date()
        try:
            b = minute_bars(tk, lo, hi)
            if not len(b) and tk != "NQ=F":
                b = minute_bars("NQ=F", lo, hi)
        except Exception as e:
            b = pd.DataFrame(columns=["o", "h", "l", "c", "v"]); note = f"Yahoo error ({type(e).__name__})"
        src, delayed = "Yahoo Finance", True
    if len(b):
        b = b[(b.index >= ON0) & (b.index <= CLOSE)]
    if not len(b):
        out = dict(date=day, candles=[], source=src, delayed=delayed, note=note or "No 1-minute bars available for this day (Yahoo only keeps about 30 days).",
                   asof=None, open_t=0, on_t=0)
        _cache[day] = (time.time(), out)
        return out
    ts = (b.index.tz_localize(None) - pd.Timestamp("1970-01-01")) // pd.Timedelta(seconds=1)
    candles = [dict(time=int(t), open=float(o), high=float(h), low=float(l), close=float(c), volume=float(v or 0))
               for t, o, h, l, c, v in zip(ts, b.o, b.h, b.l, b.c, b.v)]
    out = dict(date=day, candles=candles, source=src, delayed=delayed, note=note or ("" if candles else "No 1-minute bars available for this day (Yahoo only keeps about 30 days)."),
               asof=str(b.index[-1].strftime("%-I:%M %p ET")) if len(b) else None,
               open_t=int((OPEN.tz_localize(None) - pd.Timestamp("1970-01-01")).total_seconds()),
               on_t=int((ON0.tz_localize(None) - pd.Timestamp("1970-01-01")).total_seconds()))
    _cache[day] = (time.time(), out)
    return out
