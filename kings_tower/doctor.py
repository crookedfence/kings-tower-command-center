"""One line per price source. Never prints a token, a secret, a username, or a header.

    python -m kings_tower.doctor
"""
from __future__ import annotations

import pandas as pd

from kings_tower.paths import resolve_home
from kings_tower.quotes import (
    _bars_failure,
    _prepare,
    _public_reason,
    _quote_symbols,
    _yahoo_bars,
    active_contract,
)
from kings_tower import yahoo_feed


def _line(name: str, reason: str) -> str:
    return f"{name}: {reason}"


def tasty_auth(home) -> str:
    _prepare(home)
    from kings_call import tasty

    if not tasty.enabled():
        return "credentials missing"
    try:
        tasty.access_token(force=True)
    except Exception as exc:
        return _public_reason(exc)
    return "ok"


def tasty_instrument(home) -> str:
    _prepare(home)
    from kings_call import tasty

    if not tasty.enabled():
        return "credentials missing"
    day = str(pd.Timestamp.now(tz="America/New_York").date())
    try:
        found = tasty.instrument(day)
    except Exception as exc:
        return _public_reason(exc)
    if not isinstance(found, dict) or not found.get("symbol"):
        return "symbol not found"
    return "ok"


def tasty_quote(home) -> str:
    _prepare(home)
    from kings_call import tasty

    if not tasty.enabled():
        return "credentials missing"
    day = str(pd.Timestamp.now(tz="America/New_York").date())
    spec = active_contract(day)
    last_reason = "empty payload"
    for sym in _quote_symbols(day, spec):
        try:
            payload = tasty._get("/market-data/by-type", {"future": sym})
        except Exception as exc:
            last_reason = _public_reason(exc)
            continue
        items = (payload.get("data") or {}).get("items") or []
        if not items:
            last_reason = f"{sym}: empty payload"
            continue
        quote = items[0]
        if quote.get("last") not in (None, "", "NaN"):
            return "ok"
        for field in ("mark", "close", "prev-close", "bid", "ask"):
            if quote.get(field) not in (None, "", "NaN"):
                return f"last missing, used {field}"
        last_reason = f"{sym}: last missing"
    return last_reason


def yahoo_nq(home) -> str:
    _prepare(home)
    day = str(pd.Timestamp.now(tz="America/New_York").date())
    spec = active_contract(day)
    try:
        rows = _yahoo_bars(spec["yahoo"], "1m", "5d")
    except yahoo_feed.YahooError as exc:
        return str(exc)
    if not rows:
        return "empty payload"
    return "ok"


def yahoo_vix() -> str:
    try:
        rows = _yahoo_bars("^VIX", "1d", "1mo")
    except yahoo_feed.YahooError as exc:
        return str(exc)
    if not rows:
        return "empty payload"
    return "ok"


def bars(home) -> str:
    _prepare(home)
    day = str(pd.Timestamp.now(tz="America/New_York").date())
    spec = active_contract(day)
    from kings_call import tasty

    tasty_reason = "credentials missing"
    if tasty.enabled():
        try:
            original = tasty.symbol
            tasty.symbol = lambda _day, root="NQ": spec["tasty"]
            try:
                frame = tasty.bars_1m(day, root="NQ")
            finally:
                tasty.symbol = original
            if frame is not None and len(frame):
                return "ok"
            tasty_reason = "empty payload"
        except Exception as exc:
            tasty_reason = _bars_failure(exc)
    try:
        rows = _yahoo_bars(spec["yahoo"], "1m", "5d")
    except yahoo_feed.YahooError as exc:
        yahoo_reason = str(exc)
        rows = []
    else:
        yahoo_reason = "ok" if rows else "empty payload"
    if rows and tasty_reason == "websockets is not installed":
        return "websockets is not installed; yahoo ok"
    if rows:
        return "ok"
    return f"tastytrade {tasty_reason}; yahoo {yahoo_reason}"


def report(home) -> list[str]:
    return [
        _line("tastytrade auth", tasty_auth(home)),
        _line("tastytrade instrument", tasty_instrument(home)),
        _line("tastytrade quote", tasty_quote(home)),
        _line("yahoo nq", yahoo_nq(home)),
        _line("yahoo vix", yahoo_vix()),
        _line("bars", bars(home)),
    ]


def main() -> int:
    home, _kind = resolve_home(None)
    for line in report(home):
        print(line)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
