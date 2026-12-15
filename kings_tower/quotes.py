"""Read-only NQ and VIX prices.

Uses King's Call's own client. No new strategy, and no order or account calls.
Credentials are read from the King's Call .env at runtime and are never printed.

Endpoints, all inside kings_call.tasty:
  POST /oauth/token                  refresh only
  GET  /instruments/futures          front-month NQ contract
  GET  /market-data/by-type          NQ quote (same read as prices.quote)
  GET  /api-quote-tokens             DXLink token for 1-minute candles
VIX and the Yahoo fallback use kings_call.data (daily_close and minute_bars).
A missing credential or a failed stream keeps the last tape and reports OFFLINE.
"""

from __future__ import annotations

import logging
import sys
import threading
import time
from pathlib import Path

from kings_tower.contract import pack_market, resolve
from kings_tower.paths import read_config, valid_home
from kings_tower import yahoo_feed

log = logging.getLogger("kings_tower.quotes")

_lock = threading.Lock()
_cache = {"t": 0.0, "v": None}
_backoff = {"n": 0, "until": 0.0}
_tape = {"t": 0.0, "rows": [], "source": "offline", "busy": False}


def _prepare(home: Path) -> None:
    home_s = str(home)
    if valid_home(home) and home_s not in sys.path:
        sys.path.insert(0, home_s)
    try:
        from dotenv import load_dotenv
        env_file = home / ".env"
        if env_file.is_file():
            load_dotenv(env_file)
    except ImportError:
        pass


def _money_change(last, prev):
    if last is None or prev is None:
        return None, None
    change = last - prev
    pct = (change / prev * 100.0) if prev else None
    return change, pct


def active_contract(day: str) -> dict:
    override = read_config().get("contract")
    text = override if isinstance(override, str) else None
    try:
        return resolve(day, text)
    except ValueError:
        return resolve(day, None)


def _stamp(spec: dict, last: float, prev, source: str, fresh: bool = False, detail: str = "") -> dict:
    prev_price = None
    prev_source = ""
    if isinstance(prev, tuple):
        prev_price, prev_source = prev
    elif prev is not None:
        prev_price = prev
    change, pct = _money_change(last, prev_price)
    packed = pack_market(spec, last, prev_price if prev_price is not None else last, [])
    nq = packed["nq"]
    if prev_price is None:
        nq["change"] = None
        nq["pct"] = None
        nq["prev"] = None
    nq["prev_source"] = prev_source
    nq["source"] = source
    nq["fresh"] = fresh
    nq["detail"] = detail or spec["label"]
    return nq


def _prior_close(spec: dict, day: str):
    """17:00 ET settlement of this exact contract. None if that bar is missing."""
    if yahoo_feed.blocked():
        return None
    try:
        import pandas as pd
        from kings_call.data import minute_bars
        from kings_tower.contract import settlement_from_bars, settlement_moment

        now = pd.Timestamp.now(tz="America/New_York").to_pydatetime()
        when = settlement_moment(now)
        start = (when - pd.Timedelta(hours=2)).strftime("%Y-%m-%d")
        end = (when + pd.Timedelta(days=1)).strftime("%Y-%m-%d")
        frame = minute_bars(spec["yahoo"], start, end)
        found = settlement_from_bars(frame, when)
        if found is None:
            return None
        price, label = found
        return price, f"{spec['yahoo']} {label} close, 17:00 ET settle"
    except Exception:
        return None


def _public_reason(exc: BaseException) -> str:
    """A one-line reason with no token, header, or username in it."""
    if isinstance(exc, yahoo_feed.YahooError):
        return str(exc)
    if type(exc).__name__ == "TastyError":
        text = str(exc)
        if "Bearer" in text or "secret" in text.lower():
            return "tastytrade request failed"
        if any(bit in text for bit in ("HTTP", "missing", "not in", "no quote", "no access_token", "disabled")):
            return text
        return "tastytrade request failed"
    return type(exc).__name__


def _bars_failure(exc: BaseException) -> str:
    """Why 1-minute bars failed. Names a missing websockets install. Never a token."""
    if isinstance(exc, ImportError) and "websockets" in str(exc).lower():
        return "websockets is not installed"
    return _public_reason(exc)


def _number(value):
    if value in (None, "", "NaN"):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _quote_symbols(day: str, spec: dict) -> list[str]:
    """The front month, then the instrument's own symbol and streamer symbol."""
    from kings_call import tasty as prices

    symbols = [spec["tasty"]]
    try:
        found = prices.instrument(day)
    except Exception as exc:
        log.warning("tasty instrument: %s", _public_reason(exc))
        return symbols
    for key in ("symbol", "streamer-symbol"):
        extra = found.get(key) if isinstance(found, dict) else None
        if isinstance(extra, str) and extra and extra not in symbols:
            symbols.append(extra)
    return symbols


def _tasty_nq(day: str, spec: dict):
    from kings_call import tasty as prices

    if not prices.enabled():
        log.warning("tasty quote: credentials missing")
        return None
    last_reason = "empty payload"
    for sym in _quote_symbols(day, spec):
        try:
            payload = prices._get("/market-data/by-type", {"future": sym})
        except Exception as exc:
            last_reason = _public_reason(exc)
            log.warning("tasty quote %s: %s", sym, last_reason)
            continue
        items = (payload.get("data") or {}).get("items") or []
        if not items:
            last_reason = "empty payload"
            log.warning("tasty quote %s: empty payload", sym)
            continue
        quote = items[0]
        last = None
        used = ""
        for field in ("last", "mark", "close", "prev-close", "bid", "ask"):
            last = _number(quote.get(field))
            if last is not None:
                used = field
                break
        if last is None:
            last_reason = "last missing"
            log.warning("tasty quote %s: last missing", sym)
            continue
        if used != "last":
            log.warning("tasty quote %s: last missing, used %s", sym, used)
        fresh = False
        updated = quote.get("updated-at")
        if updated and used == "last":
            try:
                import pandas as pd
                age = (pd.Timestamp.now(tz="America/New_York") - pd.Timestamp(updated)).total_seconds()
                fresh = 0 <= age <= 120
            except Exception:
                fresh = False
        prev = _prior_close(spec, day)
        return _stamp(spec, last, prev, "tastytrade", fresh, spec["label"])
    log.warning("tasty quote: %s", last_reason)
    return None


def _yahoo_bars(symbol: str, interval: str, span: str) -> list[dict]:
    rows, _reason = yahoo_feed.chart(symbol, interval, span)
    return rows


def _yahoo_last(symbol: str):
    rows = _yahoo_bars(symbol, "1m", "5d")
    if not rows:
        return None
    return rows[-1]["c"], rows[0]["c"]


def _yahoo_nq(day: str, spec: dict):
    try:
        got = _yahoo_last(spec["yahoo"])
    except yahoo_feed.YahooError as exc:
        log.warning("yahoo nq: %s", exc)
        return None
    if got is None:
        log.warning("yahoo nq: empty payload")
        return None
    last, _open = got
    prev = _prior_close(spec, day)
    return _stamp(spec, last, prev, "yahoo", False, spec["label"])


def _yahoo_vix():
    try:
        rows = _yahoo_bars("^VIX", "1d", "1mo")
    except yahoo_feed.YahooError as exc:
        log.warning("yahoo vix: %s", exc)
        return None
    if len(rows) == 0:
        log.warning("yahoo vix: empty payload")
        return None
    last = rows[-1]["c"]
    prev = rows[-2]["c"] if len(rows) > 1 else last
    change, pct = _money_change(last, prev)
    return {
        "symbol": "VIX",
        "price": last,
        "change": change,
        "pct": pct,
        "source": "yahoo",
        "detail": "Yahoo",
    }


def _offline(symbol: str, detail: str) -> dict:
    return {
        "symbol": symbol,
        "price": None,
        "change": None,
        "pct": None,
        "source": "offline",
        "detail": detail,
    }


def _fetch(home: Path) -> dict:
    _prepare(home)
    import pandas as pd

    day = str(pd.Timestamp.now(tz="America/New_York").date())
    spec = active_contract(day)
    nq = None
    try:
        nq = _tasty_nq(day, spec)
    except Exception:
        nq = None
    if nq is None:
        try:
            nq = _yahoo_nq(day, spec)
        except Exception:
            nq = None
    if nq is None:
        nq = _offline("NQ", spec["label"])
        nq["contract"] = spec["code"]
        nq["label"] = spec["label"]
        nq["settle_symbol"] = spec["code"]
    try:
        vix = _yahoo_vix()
    except Exception:
        vix = None
    if vix is None:
        vix = _offline("VIX", "Offline")
    return {"nq": nq, "vix": vix}


def _rows(frame) -> list[dict]:
    rows = []
    if frame is None or len(frame) == 0:
        return rows
    cols = {str(name).lower(): name for name in frame.columns}

    def cell(row, *names):
        for name in names:
            if name in cols:
                return float(row[cols[name]])
        raise KeyError(names[0])

    for stamp, row in frame.tail(80).iterrows():
        try:
            rows.append({
                "t": str(stamp),
                "o": round(cell(row, "open", "o"), 2),
                "h": round(cell(row, "high", "h"), 2),
                "l": round(cell(row, "low", "l"), 2),
                "c": round(cell(row, "close", "c"), 2),
            })
        except (KeyError, TypeError, ValueError):
            continue
    return rows


def _five_minute(frame):
    if frame is None or len(frame) == 0:
        return frame
    cols = {str(name).lower(): name for name in frame.columns}
    renamed = frame.rename(columns={cols[key]: key for key in ("o", "h", "l", "c") if key in cols})
    gap = renamed.index.to_series().diff().dt.total_seconds().median()
    if gap and gap >= 240:
        return renamed.tail(78)
    five = renamed.resample("5min").agg({"o": "first", "h": "max", "l": "min", "c": "last"}).dropna()
    return five.tail(78)


def _candles(day: str) -> tuple[list[dict], str, str]:
    """5-minute bars of the active contract. Tasty first, then the same Yahoo symbol.

    Read-only. The returned code is the contract the bars belong to.
    """
    spec = active_contract(day)
    try:
        from kings_call import tasty
        if tasty.enabled():
            original = tasty.symbol
            tasty.symbol = lambda _day, root="NQ": spec["tasty"]
            try:
                frame = tasty.bars_1m(day, root="NQ")
            finally:
                tasty.symbol = original
            rows = _rows(_five_minute(frame))
            if rows:
                return rows, "tastytrade", spec["code"]
    except Exception as exc:
        log.warning("tasty bars: %s", _bars_failure(exc))
    try:
        bars = _yahoo_bars(spec["yahoo"], "1m", "5d")
        if bars:
            return bars[-78:], "yahoo", spec["code"]
    except yahoo_feed.YahooError as exc:
        log.warning("yahoo bars: %s", exc)
    return [], "offline", spec["code"]


def _refresh_tape(day: str) -> None:
    try:
        rows, source, _code = _candles(day)
    except Exception:
        rows, source = [], "offline"
    with _lock:
        if rows:
            _tape["rows"] = rows
            _tape["source"] = source
            _tape["t"] = time.time()
        _tape["busy"] = False
    if rows:
        saved = yahoo_feed.load_tape() or {}
        saved["candles"] = rows
        saved["candle_source"] = source
        saved.setdefault("nq", {})
        saved.setdefault("vix", {})
        _remember_disk(saved)


def price_touch(candles: list[dict], levels: dict | None, last: float | None) -> str | None:
    """Same first-touch test King's Call grades with: a bar through ONH or ONL."""
    levels = levels or {}
    onh = levels.get("onh")
    onl = levels.get("onl")
    if candles:
        for bar in candles[-30:]:
            if onh is not None and bar["h"] >= float(onh):
                return "ONH"
            if onl is not None and bar["l"] <= float(onl):
                return "ONL"
    if last is not None and onh is not None and float(last) >= float(onh):
        return "ONH"
    if last is not None and onl is not None and float(last) <= float(onl):
        return "ONL"
    return None


def _status(nq: dict, candle_source: str) -> str:
    if nq.get("source") == "tastytrade":
        # A fresh tastytrade quote is the client's real-time market-data path.
        # A stale timestamp is labeled delayed. Entitlement still depends on the account.
        return "LIVE" if nq.get("fresh") else "DELAYED"
    if nq.get("source") == "yahoo" or candle_source == "yahoo":
        return "DELAYED"
    return "OFFLINE"


def _paint_tape(value: dict, levels: dict | None) -> dict:
    with _lock:
        rows = list(_tape["rows"])
        source = _tape["source"]
    if not rows:
        value.setdefault("candles", [])
        value.setdefault("candle_source", source)
        return value
    painted = dict(value)
    painted["candles"] = rows
    painted["candle_source"] = source
    painted["lines"] = []
    if levels:
        if levels.get("onh") is not None:
            painted["lines"].append({"name": "OVERNIGHT HIGH", "value": levels["onh"], "tone": "gold", "dash": True})
        if levels.get("onl") is not None:
            painted["lines"].append({"name": "OVERNIGHT LOW", "value": levels["onl"], "tone": "gold", "dash": True})
    last = (painted.get("nq") or {}).get("price")
    painted["touch"] = price_touch(rows, levels, last)
    return painted


def _disk_value() -> dict | None:
    saved = yahoo_feed.load_tape()
    if not saved or not isinstance(saved.get("nq"), dict):
        return None
    value = {
        "nq": dict(saved.get("nq") or {}),
        "vix": dict(saved.get("vix") or _offline("VIX", "Offline")),
        "candles": list(saved.get("candles") or []),
        "candle_source": saved.get("candle_source") or "cache",
        "status": "STALE",
        "stale": True,
    }
    value["nq"]["source"] = value["nq"].get("source") or "cache"
    return value


def _remember_disk(payload: dict) -> None:
    yahoo_feed.save_tape({
        "nq": payload.get("nq") or {},
        "vix": payload.get("vix") or {},
        "candles": payload.get("candles") or [],
        "candle_source": payload.get("candle_source") or "",
        "saved_at": time.time(),
    })


def _remember(value: dict) -> None:
    previous = yahoo_feed.load_tape() or {}
    _remember_disk({
        "nq": value.get("nq") or previous.get("nq") or {},
        "vix": value.get("vix") or previous.get("vix") or {},
        "candles": value.get("candles") or previous.get("candles") or [],
        "candle_source": value.get("candle_source") or previous.get("candle_source") or "",
    })


def get_quotes(home: Path, max_age: float = 20.0, levels: dict | None = None) -> dict:
    now = time.time()
    cached = None
    forced_offline = False
    with _lock:
        if _cache["v"] is None:
            disk = _disk_value()
            if disk is not None:
                _cache["v"] = disk
                _cache["t"] = 0.0
                if disk.get("candles"):
                    _tape["rows"] = list(disk["candles"])
                    _tape["source"] = disk.get("candle_source") or "cache"
                    _tape["t"] = 0.0
        if _cache["v"] is not None and now - _cache["t"] < max_age and not _cache["v"].get("stale"):
            cached = _cache["v"]
        elif now < _backoff["until"]:
            if _cache["v"] is not None:
                cached = dict(_cache["v"])
                cached["stale"] = True
                cached["status"] = "STALE" if (cached.get("nq") or {}).get("price") is not None else "OFFLINE"
                forced_offline = True
            else:
                cached = {
                    "nq": _offline("NQ", "Price feed offline"),
                    "vix": _offline("VIX", "Offline"),
                    "candles": list(_tape["rows"]),
                    "candle_source": _tape["source"],
                    "status": "STALE" if _tape["rows"] else "OFFLINE",
                    "stale": bool(_tape["rows"]),
                }
                forced_offline = True
    if cached is not None:
        painted = _paint_tape(cached, levels)
        if forced_offline:
            painted["status"] = cached["status"]
            painted["stale"] = cached.get("stale", True)
        return painted
    box: dict = {}

    def run():
        try:
            import pandas as pd
            value = _fetch(home)
            day = str(pd.Timestamp.now(tz="America/New_York").date())
            spec = active_contract(day)
            value["contract"] = (value.get("nq") or {}).get("contract") or spec["code"]
            with _lock:
                rows = list(_tape["rows"])
                source = _tape["source"]
                stale = (not rows) or (time.time() - _tape["t"] > 60)
                start_tape = stale and not _tape["busy"]
                if start_tape:
                    _tape["busy"] = True
            if start_tape:
                threading.Thread(target=_refresh_tape, args=(day,), daemon=True).start()
            value["candles"] = rows
            value["candle_source"] = source
            value["candle_contract"] = value["contract"]
            value["lines"] = []
            if levels:
                if levels.get("onh") is not None:
                    value["lines"].append({"name": "OVERNIGHT HIGH", "value": levels["onh"], "tone": "gold", "dash": True})
                if levels.get("onl") is not None:
                    value["lines"].append({"name": "OVERNIGHT LOW", "value": levels["onl"], "tone": "gold", "dash": True})
            last = (value.get("nq") or {}).get("price")
            value["touch"] = price_touch(rows, levels, last)
            value["status"] = _status(value.get("nq") or {}, source)
            value["stale"] = False
            if value["status"] == "OFFLINE":
                disk = _disk_value()
                if disk is not None:
                    if last is None and (disk.get("nq") or {}).get("price") is not None:
                        value["nq"] = disk["nq"]
                    if not value["candles"] and disk.get("candles"):
                        value["candles"] = disk["candles"]
                        value["candle_source"] = disk.get("candle_source") or "cache"
                    vix = value.get("vix") or {}
                    if vix.get("price") is None and (disk.get("vix") or {}).get("price") is not None:
                        value["vix"] = disk["vix"]
                    value["stale"] = True
                    value["status"] = "STALE" if (value.get("nq") or {}).get("price") is not None else "OFFLINE"
            box["v"] = value
            box["ok"] = value["status"] != "OFFLINE" or bool(value.get("candles"))
        except Exception:
            box["ok"] = False

    worker = threading.Thread(target=run, daemon=True)
    worker.start()
    worker.join(8.0)
    with _lock:
        if box.get("ok") and box.get("v"):
            _backoff["n"] = 0
            _backoff["until"] = 0.0
            _cache["t"] = time.time()
            _cache["v"] = box["v"]
            if not box["v"].get("stale"):
                _remember(box["v"])
            return box["v"]
        _backoff["n"] = min(_backoff["n"] + 1, 5)
        _backoff["until"] = time.time() + min(60.0, 5.0 * (2 ** (_backoff["n"] - 1)))
        if _cache["v"] is not None:
            stale = dict(_cache["v"])
            stale["stale"] = True
            stale["status"] = "STALE" if (stale.get("nq") or {}).get("price") is not None else "OFFLINE"
            return stale
    return {
        "nq": _offline("NQ", "Price feed offline"),
        "vix": _offline("VIX", "Offline"),
        "candles": [],
        "lines": [],
        "touch": None,
        "status": "OFFLINE",
        "candle_source": "offline",
    }
