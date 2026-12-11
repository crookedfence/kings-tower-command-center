"""Which price feed is active right now, for the dashboard badge. Read-only probe of the tastytrade quote (cached 30 s)."""
import time
import pandas as pd
from . import tasty as TT
from .data import NY

_c = {"t": 0, "v": None}


def status():
    if time.time() - _c["t"] < 30 and _c["v"]:
        return _c["v"]
    if not TT.enabled():
        why = "tastytrade is turned off (TASTY_DISABLE=1)" if TT.os.environ.get("TASTY_DISABLE") == "1" else "no tastytrade keys in .env"
        v = dict(level="delayed", label="Yahoo · delayed ~10 min", detail=why + ". Using Yahoo Finance.")
    else:
        try:
            q = TT.quote(str(pd.Timestamp.now(tz=NY).date()), "NQ")
            px = q["last"] if q["last"] is not None else q["bid"]
            age = (pd.Timestamp.now(tz=NY) - q["updated_at"]).total_seconds() if q["updated_at"] is not None else None
            at = q["updated_at"].strftime("%a %-I:%M:%S %p ET") if q["updated_at"] is not None else "?"
            quiet = age is not None and age > 300
            v = dict(level="live", label="tastytrade · live" + (" (market closed or quiet)" if quiet else ""),
                     detail=f"Real-time. {q['symbol']} last {px:,.2f} at {at}" + (f", {age/60:.0f} min ago" if quiet else f", {age:.0f}s ago") + ". Yahoo is the automatic backup.")
        except Exception as e:
            v = dict(level="delayed", label="Yahoo · delayed ~10 min", detail=f"tastytrade unavailable ({type(e).__name__}: {str(e)[:80]}). Using Yahoo Finance as the fallback.")
    _c.update(t=time.time(), v=v)
    return v
