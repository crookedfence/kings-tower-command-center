"""What The Call's signal screen says.

The words follow kings_call.engine.sim_plan and _sim: a 9:15 plan is a
market buy (ONH) or sell (ONL) at the 9:30 open, skipped if that open is
already through the level or under 10 points away. TP1 is one tick before
the called level. This module only reads a stored plan and journal. It
does not place trades and it does not change the strategy.
"""

from __future__ import annotations

import datetime as dt
from zoneinfo import ZoneInfo

# Same MNQ constants as kings_call.engine (TICK, PT, COMM).
TICK = 0.25
PT = 2.0
COMM = 1.50
NY = ZoneInfo("America/New_York")


def _money(value) -> str:
    if value is None:
        return ""
    number = float(value)
    text = f"{abs(number):,.0f}" if float(number).is_integer() else f"{abs(number):,.2f}"
    if number > 0:
        return "+$" + text
    if number < 0:
        return "-$" + text
    return "$0"


def _from_result(text: str, usd) -> dict:
    low = (text or "").lower()
    money = _money(usd)
    if low.startswith("skipped"):
        reason = text.split(":", 1)[-1].strip() if ":" in text else text
        return {"status": "SKIPPED", "detail": reason, "line": f"STATUS: SKIPPED ({reason})"}
    if low.startswith("stop"):
        return {"status": "STOPPED", "detail": money, "line": f"STATUS: STOPPED {money}".rstrip()}
    if low.startswith("tp"):
        return {"status": "TARGET HIT", "detail": money, "line": f"STATUS: TARGET HIT {money}".rstrip()}
    if "time" in low:
        return {"status": "TIME EXIT", "detail": money, "line": f"STATUS: TIME EXIT {money}".rstrip()}
    return {"status": "IN TRADE (SIM)", "detail": money, "line": f"STATUS: IN TRADE (SIM) {money}".rstrip()}


def _mark(side: str, entry: float, stop: float, tp1: float, last: float, size: int) -> dict:
    """One-price reading of the same stop-then-target test _sim uses on each bar."""
    sg = 1 if side == "long" else -1
    contracts = size if size > 0 else 1

    def dollars(fill: float) -> float:
        return round(contracts * (sg * (fill - sg * TICK - entry) * PT - COMM), 2)

    if (last <= stop) if sg == 1 else (last >= stop):
        fill = min(stop, last) if sg == 1 else max(stop, last)
        return _from_result("stop", dollars(fill))
    if (last >= tp1 + TICK) if sg == 1 else (last <= tp1 - TICK):
        return _from_result("TP1", dollars(tp1))
    return _from_result("in trade", dollars(last))


def signal_board(plan: dict | None, journal: dict | None, focus_day: str, moment: dt.datetime, last: float | None = None) -> dict:
    moment = moment.astimezone(NY) if moment.tzinfo else moment.replace(tzinfo=NY)
    target = (plan or {}).get("target_level") or (plan or {}).get("target")
    side = (plan or {}).get("side")
    action = "BUY" if target == "ONH" or side == "long" else "SELL" if target == "ONL" or side == "short" else ""
    aim = "overnight high" if action == "BUY" else "overnight low" if action == "SELL" else ""
    base = {"action": action, "aim": aim, "at": "at the 9:30 open"}
    if not plan or not action:
        return {**base, "status": "NO PLAN YET", "detail": "", "line": "STATUS: NO PLAN YET"}
    today = str(focus_day) == moment.date().isoformat()
    result = str((journal or {}).get("sim_e1b_result") or "")
    usd = (journal or {}).get("sim_usd")
    if usd is None:
        usd = (journal or {}).get("sim_e1b_usd")
    minutes = moment.hour * 60 + moment.minute
    if today and minutes < 9 * 60 + 25 and not result:
        return {**base, "status": "NO PLAN YET", "detail": "", "line": "STATUS: NO PLAN YET"}
    if result and not (today and minutes < 9 * 60 + 30):
        return {**base, **_from_result(result, usd)}
    if minutes < 9 * 60 + 30:
        return {**base, "status": "WAITING FOR OPEN", "detail": "", "line": "STATUS: WAITING FOR OPEN"}
    if last is not None and plan.get("entry") is not None and plan.get("stop") is not None and plan.get("tp1") is not None:
        marked = _mark(
            side or ("long" if action == "BUY" else "short"),
            float(plan["entry"]), float(plan["stop"]), float(plan["tp1"]), float(last),
            int(plan.get("size") or plan.get("size_mnq") or 1),
        )
        if minutes >= 16 * 60 and marked["status"] == "IN TRADE (SIM)":
            return {**base, "status": "TIME EXIT", "detail": marked["detail"], "line": f"STATUS: TIME EXIT {marked['detail']}".rstrip()}
        return {**base, **marked}
    if minutes >= 16 * 60:
        return {**base, "status": "TIME EXIT", "detail": "", "line": "STATUS: TIME EXIT"}
    return {**base, "status": "IN TRADE (SIM)", "detail": "", "line": "STATUS: IN TRADE (SIM)"}
