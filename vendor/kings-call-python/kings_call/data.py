"""Free market data from Yahoo Finance (yfinance). No account, no key.
1-minute bars only go back ~30 days on Yahoo, which is all the morning job needs."""
import warnings
import pandas as pd

warnings.filterwarnings("ignore")
NY = "America/New_York"
BAD_BAR_PCT, BAD_BAR_WIN = 0.015, 11   # same bad-bar filter as the original app
_cache = {}


def clean_bars(h, pct=BAD_BAR_PCT, win=BAD_BAR_WIN):
    """Drop Yahoo bars that sit more than 1.5% away from the rolling median of their neighbours."""
    if len(h) < 3:
        return h
    med = h.c.rolling(win, center=True, min_periods=3).median()
    bad = ((h.h > med * (1 + pct)) | (h.l < med * (1 - pct)) | (h.o > med * (1 + pct)) |
           (h.o < med * (1 - pct)) | (h.c > med * (1 + pct)) | (h.c < med * (1 - pct)))
    return h[~bad]


def _flat(x):
    if isinstance(x.columns, pd.MultiIndex):
        x.columns = [c[0] for c in x.columns]
    return x


def minute_bars(ticker, start, end):
    """1-minute OHLCV in New York time between two dates, fetched in 7-day chunks."""
    import yfinance as yf
    key = ("1m", ticker, str(start), str(end))
    if key in _cache:
        return _cache[key]
    out, s = [], pd.Timestamp(start)
    while s < pd.Timestamp(end):
        e = min(s + pd.Timedelta(days=7), pd.Timestamp(end))
        x = yf.download(ticker, start=s.strftime("%Y-%m-%d"), end=e.strftime("%Y-%m-%d"), interval="1m",
                        progress=False, auto_adjust=False, prepost=True)
        if len(x):
            x = _flat(x)
            x.index = x.index.tz_convert(NY)
            x = x.rename(columns=str.lower)[["open", "high", "low", "close", "volume"]]
            x.columns = ["o", "h", "l", "c", "v"]
            out.append(x)
        s = e
    b = pd.concat(out).sort_index() if out else pd.DataFrame(columns=["o", "h", "l", "c", "v"])
    b = b[~b.index.duplicated()]
    b = clean_bars(b.dropna()) if len(b) else b
    _cache[key] = b
    return b


def daily_close(ticker, period="2y"):
    """Daily closes indexed by date (no time zone)."""
    import yfinance as yf
    key = ("1d", ticker, period)
    if key in _cache:
        return _cache[key]
    x = _flat(yf.download(ticker, period=period, interval="1d", progress=False, auto_adjust=False))
    s = x["Close"].squeeze().dropna()
    s.index = pd.to_datetime(s.index).tz_localize(None)
    _cache[key] = s
    return s
