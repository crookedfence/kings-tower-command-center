"""Yahoo chart reads for the tower, with a backoff and a disk cache.

A 429 from the Dell's address must not be retried on every refresh. The last
good bars stay on disk so a restart can still draw them. Nothing here prints
a header, a token, or a username.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

import requests

from kings_tower.paths import config_path

HOSTS = (
    "https://query1.finance.yahoo.com",
    "https://query2.finance.yahoo.com",
)
_UA = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
_block_until = 0.0
_block_reason = ""


class YahooError(RuntimeError):
    """A reason safe to print. It never carries a header or a body."""


def tape_path() -> Path:
    override = os.environ.get("KINGS_TOWER_TAPE")
    if override:
        return Path(override).expanduser()
    return config_path().parent / "tape.json"


def blocked() -> str:
    if time.time() < _block_until:
        return _block_reason or "HTTP 429"
    return ""


def _retry_after(response: requests.Response) -> float:
    raw = response.headers.get("Retry-After", "")
    try:
        seconds = float(raw)
    except (TypeError, ValueError):
        seconds = 120.0
    return min(900.0, max(30.0, seconds))


def _hold(response: requests.Response) -> None:
    global _block_until, _block_reason
    wait = _retry_after(response)
    _block_until = time.time() + wait
    _block_reason = f"HTTP 429, retry in {int(wait)}s"


def chart(symbol: str, interval: str = "1m", span: str = "5d") -> tuple[list[dict], str]:
    """Return (bars, reason). Raises YahooError when nothing came back.

    A 429 sets a backoff for every later call, including the other host.
    """
    reason = blocked()
    if reason:
        raise YahooError(reason)
    last = "empty payload"
    for host in HOSTS:
        url = host + "/v8/finance/chart/" + requests.utils.quote(symbol, safe="")
        try:
            response = requests.get(
                url,
                params={"interval": interval, "range": span, "includePrePost": "true"},
                headers={"User-Agent": _UA},
                timeout=12,
            )
        except requests.RequestException:
            last = "request failed"
            continue
        if response.status_code == 429:
            _hold(response)
            raise YahooError(blocked())
        if response.status_code == 404:
            last = "symbol not found"
            continue
        if response.status_code >= 400:
            last = f"HTTP {response.status_code}"
            continue
        try:
            payload = response.json()
        except ValueError:
            last = "empty payload"
            continue
        rows = _rows(payload)
        if not rows:
            last = "empty payload"
            continue
        return rows, "ok"
    raise YahooError(last)


def _rows(payload: dict) -> list[dict]:
    result = ((payload.get("chart") or {}).get("result") or [None])[0] or {}
    stamps = result.get("timestamp") or []
    quote = ((result.get("indicators") or {}).get("quote") or [{}])[0]
    opens = quote.get("open") or []
    highs = quote.get("high") or []
    lows = quote.get("low") or []
    closes = quote.get("close") or []
    rows = []
    for index, stamp in enumerate(stamps):
        try:
            close = closes[index]
            if close is None:
                continue
            rows.append({
                "t": int(stamp),
                "o": float(opens[index] if opens[index] is not None else close),
                "h": float(highs[index] if highs[index] is not None else close),
                "l": float(lows[index] if lows[index] is not None else close),
                "c": float(close),
            })
        except (IndexError, TypeError, ValueError):
            continue
    return rows


def load_tape() -> dict | None:
    path = tape_path()
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict):
        return None
    return data


def save_tape(data: dict) -> None:
    path = tape_path()
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data), encoding="utf-8")
        tmp.replace(path)
    except OSError:
        return
