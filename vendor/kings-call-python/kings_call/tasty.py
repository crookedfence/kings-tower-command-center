"""Real-time NQ/MNQ prices from tastytrade. READ-ONLY market data: this file has no order, account or trading code.
Based on Jarvis's appjobs/tasty.py (same auth, front-month symbol rule and DXLink candle fetch).

Credentials come from the environment only: TASTY_CLIENT_SECRET and TASTY_REFRESH_TOKEN
(on your laptop they are loaded from the git-ignored .env file next to kc.py). Nothing here prints, logs or writes
a secret, an access token or a quote token. The short-lived access token is kept in memory only.

Endpoints used (all GET except the OAuth token refresh):
  POST /oauth/token                 refresh-token grant -> 15-minute access token
  GET  /instruments/futures         find the front contract's streamer symbol
  GET  /market-data/by-type         real-time quote
  GET  /api-quote-tokens            DXLink (market data websocket) token
Set TASTY_DISABLE=1 to force the Yahoo fallback."""
import os, json, time, asyncio
import requests
import pandas as pd
from . import cme_calendar as CAL

NY = "America/New_York"
BASE = os.environ.get("TASTY_BASE", "https://api.tastyworks.com")
UA = {"User-Agent": "kings-call-python/1.0"}
_mem = {}


class TastyError(RuntimeError):
    pass


def enabled():
    return (os.environ.get("TASTY_DISABLE") != "1" and bool(os.environ.get("TASTY_CLIENT_SECRET"))
            and bool(os.environ.get("TASTY_REFRESH_TOKEN")))


def access_token(force=False):
    if not enabled():
        raise TastyError("tastytrade disabled or credentials missing (.env)")
    now = time.time()
    if not force and _mem.get("tok") and _mem.get("exp", 0) - now > 90:
        return _mem["tok"]
    r = requests.post(BASE + "/oauth/token", timeout=15, headers={**UA, "Content-Type": "application/json"},
                      json={"grant_type": "refresh_token", "refresh_token": os.environ["TASTY_REFRESH_TOKEN"],
                            "client_secret": os.environ["TASTY_CLIENT_SECRET"]})
    if r.status_code >= 300:
        raise TastyError("oauth HTTP %d" % r.status_code)          # response body is never echoed
    j = r.json(); tok = j.get("access_token")
    if not tok:
        raise TastyError("oauth: no access_token in response")
    _mem.update(tok=tok, exp=now + float(j.get("expires_in") or 900))
    return tok


def _get(path, params=None, retry=True):
    r = requests.get(BASE + path, params=params, timeout=15, headers={**UA, "Authorization": "Bearer " + access_token()})
    if r.status_code == 401 and retry:
        access_token(force=True)
        return _get(path, params, False)
    if r.status_code >= 300:
        raise TastyError("GET %s HTTP %d" % (path, r.status_code))
    return r.json()


def symbol(day, root="NQ"):
    """tastytrade symbol of the front contract, e.g. '/NQZ6' (same roll rule as the Yahoo ticker)."""
    y, m = CAL.front(day)
    return "/%s%s%d" % (root, CAL.MONTHS[m], y % 10)


def instrument(day, root="NQ"):
    sym = symbol(day, root)
    d = _get("/instruments/futures", {"product-code[]": root})
    for it in d.get("data", {}).get("items", []):
        if it.get("symbol") == sym:
            return it
    raise TastyError(sym + " not in tastytrade instruments")


def _f(x):
    try:
        return None if x in (None, "", "NaN") else float(x)
    except (TypeError, ValueError):
        return None


def quote(day=None, root="NQ"):
    """Real-time quote of the front contract: dict(symbol, last, bid, ask, updated_at (NY))."""
    day = day or str(pd.Timestamp.now(tz=NY).date()); sym = symbol(day, root)
    items = _get("/market-data/by-type", {"future": sym}).get("data", {}).get("items", [])
    if not items:
        raise TastyError("no quote for " + sym)
    q = items[0]; ts = q.get("updated-at")
    out = dict(symbol=sym, last=_f(q.get("last")), bid=_f(q.get("bid")), ask=_f(q.get("ask")),
               updated_at=pd.Timestamp(ts).tz_convert(NY) if ts else None)
    if out["last"] is None and out["bid"] is None and out["ask"] is None:
        raise TastyError(sym + ": quote has no last/bid/ask")
    return out


async def _candles(streamer, start_ms, timeout=15.0, settle=2.5):
    import websockets
    qt = _get("/api-quote-tokens")["data"]; url = qt["dxlink-url"]; tok = qt["token"]
    bars = {}
    async with websockets.connect(url, open_timeout=10, max_size=2 ** 24) as ws:
        async def send(m): await ws.send(json.dumps(m))

        async def until(pred, secs=10.0):
            end = time.time() + secs
            while time.time() < end:
                try: m = json.loads(await asyncio.wait_for(ws.recv(), timeout=max(0.1, end - time.time())))
                except asyncio.TimeoutError: break
                if m.get("type") == "ERROR": raise TastyError("dxlink error %s: %s" % (m.get("error"), str(m.get("message"))[:120]))
                if pred(m): return m
            raise TastyError("dxlink handshake timeout")
        await send({"type": "SETUP", "channel": 0, "version": "0.1-DXF-JS/0.3.0", "keepaliveTimeout": 60, "acceptKeepaliveTimeout": 60})
        await until(lambda m: m.get("type") == "AUTH_STATE")
        await send({"type": "AUTH", "channel": 0, "token": tok})
        await until(lambda m: m.get("type") == "AUTH_STATE" and m.get("state") == "AUTHORIZED")
        await send({"type": "CHANNEL_REQUEST", "channel": 3, "service": "FEED", "parameters": {"contract": "AUTO"}})
        await until(lambda m: m.get("type") == "CHANNEL_OPENED" and m.get("channel") == 3)
        await send({"type": "FEED_SETUP", "channel": 3, "acceptAggregationPeriod": 0.1, "acceptDataFormat": "COMPACT",
                    "acceptEventFields": {"Candle": ["eventType", "eventSymbol", "time", "open", "high", "low", "close", "volume", "eventFlags"]}})
        await send({"type": "FEED_SUBSCRIPTION", "channel": 3, "reset": True,
                    "add": [{"type": "Candle", "symbol": streamer + "{=1m}", "fromTime": int(start_ms)}]})
        t_end = time.time() + timeout; last_data = None
        while time.time() < t_end:
            if last_data and time.time() - last_data > settle: break
            try: raw = await asyncio.wait_for(ws.recv(), timeout=1.0)
            except asyncio.TimeoutError: continue
            m = json.loads(raw); t = m.get("type")
            if t == "ERROR": raise TastyError("dxlink error %s: %s" % (m.get("error"), str(m.get("message"))[:120]))
            elif t == "FEED_DATA":
                d = m.get("data") or []
                flat = d[1] if (len(d) == 2 and isinstance(d[1], list)) else d
                for i in range(0, len(flat) - 8, 9):
                    ev = flat[i:i + 9]
                    if ev[0] != "Candle": continue
                    tms, o, h, l, c, v = ev[2], _f(ev[3]), _f(ev[4]), _f(ev[5]), _f(ev[6]), _f(ev[7])
                    if None in (o, h, l, c) or not tms: continue
                    bars[int(tms)] = (o, h, l, c, v or 0.0)
                last_data = time.time()
            elif t == "KEEPALIVE": await send({"type": "KEEPALIVE", "channel": 0})
    return bars


def bars_1m(day=None, start=None, root="NQ"):
    """1-minute bars (NY index, columns o,h,l,c,v) of the front contract from start (default 18:00 ET the prior evening)."""
    day = day or str(pd.Timestamp.now(tz=NY).date())
    start = pd.Timestamp(start) if start is not None else (pd.Timestamp(day).tz_localize(NY) - pd.Timedelta(hours=6))
    streamer = instrument(day, root).get("streamer-symbol")
    if not streamer:
        raise TastyError("no streamer-symbol")
    ms = start.value // 10 ** 6
    try: raw = asyncio.run(_candles(streamer, ms))
    except Exception: time.sleep(1); raw = asyncio.run(_candles(streamer, ms))   # one retry
    if not raw:
        raise TastyError("no candles for " + streamer)
    df = pd.DataFrame.from_dict(raw, orient="index", columns=["o", "h", "l", "c", "v"])
    df.index = pd.to_datetime(df.index, unit="ms", utc=True).tz_convert(NY)
    df = df.sort_index()
    return df[df.index >= start]
