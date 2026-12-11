"""Strategy-bot registry.

HQ is not a bot. It is the tower that watches every bot. A bot is one
strategy with its own tower. The Call is the only live bot. Empty slots
are registered here so a future strategy is a new class plus one line
in BOTS.

Each bot implements snapshot(book) and returns plain data:
id, name, strategy, live, coming_soon, status, signal, plan, levels,
scanner, chart, record, grade_note, height.
"""

from __future__ import annotations

import math
from typing import Protocol


class Book:
    """Read-only slice of King's Call history. Bots must not write it."""

    def __init__(self, demo: bool, focus_day: str, plans: list, levels: list, journal: list):
        self.demo = demo
        self.focus_day = focus_day
        self.plans = plans
        self.levels = levels
        self.journal = journal


class StrategyBot(Protocol):
    id: str
    name: str
    strategy: str
    live: bool

    def snapshot(self, book: Book) -> dict:
        ...


def _rows(items: list, day: str) -> list[dict]:
    return [row for row in items if str(row.get("date") or "") == day]


def _prefer(plans: list[dict]) -> dict | None:
    for version in ("open", "premarket"):
        for row in plans:
            if row.get("version") == version:
                return row
    return plans[-1] if plans else None


def money(value) -> str | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    text = f"{number:+,.2f}"
    if text.startswith("+"):
        return "+$" + text[1:]
    if text.startswith("-"):
        return "-$" + text[1:]
    return "$" + text


def _outcome(text: str) -> str:
    low = (text or "").lower()
    if low.startswith("tp"):
        return "TARGET HIT"
    if low.startswith("stop"):
        return "STOPPED"
    if low.startswith("skipped"):
        return "SKIPPED"
    if "time" in low:
        return "TIME EXIT"
    return ""


def _trade_points(row: dict) -> float | None:
    try:
        entry = float(row["practice_entry"])
        exit_ = float(row["practice_exit"])
    except (KeyError, TypeError, ValueError):
        usd = row.get("sim_usd")
        if usd is None:
            usd = row.get("sim_e1b_usd")
        try:
            return round(float(usd) / 2.0, 2)
        except (TypeError, ValueError):
            return None
    side = str(row.get("practice_side") or "")
    sign = -1.0 if side == "short" else 1.0
    return round(sign * (exit_ - entry), 2)


def _week_stats(journal: list[dict], day: str) -> dict:
    import datetime as dt
    try:
        anchor = dt.date.fromisoformat(str(day)[:10])
    except ValueError:
        anchor = dt.date.today()
    start = anchor - dt.timedelta(days=anchor.weekday())
    end = start + dt.timedelta(days=4)
    wins = losses = 0
    pts = 0.0
    counted = False
    for row in journal:
        try:
            stamp = dt.date.fromisoformat(str(row.get("date") or "")[:10])
        except ValueError:
            continue
        if stamp < start or stamp > end:
            continue
        mark = row.get("call_correct")
        if mark in (1, True):
            wins += 1
        elif mark in (0, False):
            losses += 1
        got = _trade_points(row)
        if got is not None:
            pts += got
            counted = True
    graded = wins + losses
    return {
        "wins": wins,
        "losses": losses,
        "label": f"{wins}-{losses}" if graded else "0-0",
        "win_rate": (wins / graded) if graded else None,
        "pts": round(pts, 2) if counted else None,
    }


def _last_plan(book: Book) -> dict | None:
    days = sorted({str(row.get("date")) for row in book.plans if row.get("date")}, reverse=True)
    for day in days:
        chosen = _prefer(_rows(book.plans, day))
        if not chosen:
            continue
        journal = next(iter(_rows(book.journal, day)), None) or {}
        result = str(journal.get("sim_e1b_result") or "")
        usd = journal.get("sim_usd")
        if usd is None:
            usd = journal.get("sim_e1b_usd")
        return {
            "date": day,
            "direction": "Long" if chosen.get("side") == "long" else "Short" if chosen.get("side") == "short" else "",
            "target": chosen.get("target_level") or "",
            "outcome": _outcome(result) or "NO RESULT YET",
            "pnl": money(usd),
            "pnl_value": usd if isinstance(usd, (int, float)) else None,
        }
    return None


def points(value) -> str | None:
    try:
        return f"{float(value):,.2f}"
    except (TypeError, ValueError):
        return None


def record_from_journal(journal: list[dict]) -> dict:
    wins = losses = 0
    total = 0.0
    counted = False
    for row in journal:
        mark = row.get("call_correct")
        if mark in (1, True):
            wins += 1
        elif mark in (0, False):
            losses += 1
        sim = row.get("sim_usd")
        if isinstance(sim, (int, float)):
            total += float(sim)
            counted = True
    graded = wins + losses
    return {
        "wins": wins,
        "losses": losses,
        "n": graded,
        "win_rate": (wins / graded) if graded else None,
        "sim_pnl": total if counted else None,
        "label": f"{wins}-{losses}" if graded else "—",
    }


def _chart(plan: dict | None, levels: dict | None, journal: dict | None) -> dict:
    entry = (plan or {}).get("entry")
    stop = (plan or {}).get("stop")
    tp1 = (plan or {}).get("tp1")
    side = str((plan or {}).get("side") or "")
    hit = str((journal or {}).get("sim_e1b_result") or "")
    toward_tp = "TP" in hit
    onh = None if not levels else levels.get("onh")
    onl = None if not levels else levels.get("onl")
    try:
        anchor = float(entry)
        other = float(tp1 if toward_tp and tp1 is not None else stop if stop is not None else entry)
        hi = float(onh) if onh is not None else max(anchor, other) + 40
        lo = float(onl) if onl is not None else min(anchor, other) - 40
    except (TypeError, ValueError):
        return {"source": "none", "candles": [], "lines": []}
    candles = []
    span = max(hi - lo, 1.0)
    for i in range(40):
        t = i / 39.0
        path = lo + span * (0.22 + 0.55 * math.sin(t * math.pi * 0.92))
        base = path + math.sin(i * 0.85) * span * 0.045
        body = span * 0.018
        wick = span * 0.028
        open_ = base - body * (0.4 if i % 2 == 0 else -0.3)
        close = base + body * (0.5 if i % 3 else -0.6)
        high = min(hi - span * 0.04, max(open_, close) + wick * (0.35 + (i % 4) * 0.12))
        low = max(lo + span * 0.04, min(open_, close) - wick * (0.35 + (i % 5) * 0.1))
        candles.append({"o": round(open_, 2), "h": round(high, 2), "l": round(low, 2), "c": round(close, 2)})
    lines = []
    if levels:
        if levels.get("onh") is not None:
            lines.append({"name": "OVERNIGHT HIGH", "value": levels["onh"], "tone": "gold", "dash": True})
        if levels.get("onl") is not None:
            lines.append({"name": "OVERNIGHT LOW", "value": levels["onl"], "tone": "gold", "dash": True})
    return {
        "source": "sample",
        "note": "Sample path drawn from the saved levels and plan. Not a live tape.",
        "candles": candles,
        "lines": lines,
        "side": side,
    }


def _scanner(plan_pre, plan_open, levels, journal) -> list[dict]:
    lines = []
    shown = plan_pre or plan_open
    if levels and (levels.get("onh") is not None or levels.get("onl") is not None):
        lines.append({
            "t": "18:00",
            "text": (
                f"Overnight window. High {points(levels.get('onh')) or '—'}, "
                f"low {points(levels.get('onl')) or '—'}."
            ),
        })
    if shown:
        side = "Long" if shown.get("side") == "long" else "Short" if shown.get("side") == "short" else "—"
        level = shown.get("target_level") or "—"
        lines.append({
            "t": "09:20",
            "text": (
                f"Setup forming. First touch {level}. {side}. "
                f"Entry {points(shown.get('entry')) or '—'}, "
                f"stop {points(shown.get('stop')) or '—'}, "
                f"TP1 {points(shown.get('tp1')) or '—'}, "
                f"T2 {points(shown.get('t2_level') if shown.get('t2_level') is not None else shown.get('tp2')) or '—'}, "
                f"size {shown.get('size_mnq') if shown.get('size_mnq') is not None else '—'} MNQ. Paper plan."
            ),
        })
    if plan_open and plan_open is not plan_pre:
        side = "Long" if plan_open.get("side") == "long" else "Short" if plan_open.get("side") == "short" else "—"
        lines.append({
            "t": "10:00",
            "text": (
                f"9:30 update. {side} · {plan_open.get('target_level') or '—'}. "
                f"Entry {points(plan_open.get('entry')) or '—'}."
            ),
        })
    if journal and (journal.get("graded_at") or journal.get("call_correct") is not None or journal.get("sim_usd") is not None):
        mark = journal.get("call_correct")
        if mark in (1, True):
            verdict = "The call was right"
        elif mark in (0, False):
            verdict = "The call was wrong"
        else:
            verdict = "Graded"
        sim = money(journal.get("sim_usd"))
        touch = journal.get("first_touch") or "—"
        result = str(journal.get("sim_e1b_result") or "")
        if sim and "TP" in result:
            close = f"Profit locked. Sim P&L {sim}."
        elif sim:
            close = f"Sim P&L {sim}."
        else:
            close = "No sim P&L stored."
        lines.append({
            "t": "16:30",
            "text": f"Grade. {verdict}. First touch {touch}. {close}",
        })
    return lines


class CallBot:
    """NQ overnight high / overnight low first-touch. Reads kings_call data only."""

    id = "the_call"
    name = "The Call"
    strategy = "NQ ONH / ONL first touch"
    live = True

    def snapshot(self, book: Book) -> dict:
        day = book.focus_day
        day_plans = _rows(book.plans, day)
        pre = next((row for row in day_plans if row.get("version") == "premarket"), None)
        opened = next((row for row in day_plans if row.get("version") == "open"), None)
        plan = opened or pre
        levels = next(iter(_rows(book.levels, day)), None)
        journal = next(iter(_rows(book.journal, day)), None)
        record = record_from_journal(book.journal)
        scanner = _scanner(pre, opened, levels, journal)
        if journal and journal.get("call_correct") is not None:
            status = "Graded"
        elif plan:
            status = "Plan active"
        else:
            status = "Waiting"
        if plan and plan.get("side") and plan.get("target_level"):
            side = "Long" if plan.get("side") == "long" else "Short"
            signal = f"{side} · {plan.get('target_level')}"
        else:
            signal = "No signal"
        rate = record["win_rate"]
        height = 2.8 + (1.8 * rate if rate is not None else 0.6)
        plan_view = None
        if plan:
            plan_view = {
                "side": plan.get("side"),
                "direction": "Long" if plan.get("side") == "long" else "Short" if plan.get("side") == "short" else "—",
                "target": plan.get("target_level"),
                "entry": plan.get("entry"),
                "stop": plan.get("stop"),
                "tp1": plan.get("tp1"),
                "t2": plan.get("t2_level") if plan.get("t2_level") is not None else plan.get("tp2"),
                "size": plan.get("size_mnq"),
                "version": plan.get("version") or "premarket",
                "active": True,
            }
        grade_note = ""
        if journal:
            sim = money(journal.get("sim_usd"))
            grade_note = scanner[-1]["text"] if scanner else (sim or "")
        today_pnl = None
        if journal:
            raw = journal.get("sim_usd")
            if raw is None:
                raw = journal.get("sim_e1b_usd")
            if isinstance(raw, (int, float)):
                today_pnl = raw
        from kings_tower.signal_board import signal_board
        import datetime as dt
        from zoneinfo import ZoneInfo
        now = dt.datetime.now(dt.timezone.utc).astimezone(ZoneInfo("America/New_York"))
        board = signal_board(plan_view, journal, day, now)
        last = _last_plan(book)
        live_now = (
            str(day) == now.date().isoformat()
            and board.get("status") in ("WAITING FOR OPEN", "IN TRADE (SIM)")
        )
        return {
            "id": self.id,
            "name": self.name,
            "strategy": self.strategy,
            "live": True,
            "coming_soon": False,
            "status": status,
            "signal": signal,
            "plan": plan_view,
            "levels": {
                "onh": None if not levels else levels.get("onh"),
                "onl": None if not levels else levels.get("onl"),
            },
            "scanner": scanner,
            "chart": _chart(plan, levels, journal),
            "record": record,
            "grade_note": grade_note,
            "height": round(height, 2),
            "today_pnl": today_pnl,
            "room_signal": board,
            "room_mode": "live" if live_now else "idle",
            "week": _week_stats(book.journal, now.date().isoformat()),
            "last_plan": last,
            "focus_day": day,
            "has_plan": plan is not None,
            "has_update": opened is not None and pre is not None,
            "has_grade": bool(journal and (journal.get("graded_at") or journal.get("call_correct") is not None)),
        }


class ComingSoon:
    def __init__(self, bot_id: str, name: str, strategy: str):
        self.id = bot_id
        self.name = name
        self.strategy = strategy
        self.live = False

    def snapshot(self, book: Book) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "strategy": self.strategy,
            "live": False,
            "coming_soon": True,
            "status": "Coming soon",
            "signal": "—",
            "plan": None,
            "levels": None,
            "scanner": [],
            "chart": {"source": "none", "candles": [], "lines": [], "note": ""},
            "record": {"wins": 0, "losses": 0, "n": 0, "win_rate": None, "sim_pnl": None, "label": "—"},
            "grade_note": "",
            "height": 0.45,
            "today_pnl": None,
            "focus_day": book.focus_day,
            "has_plan": False,
            "has_update": False,
            "has_grade": False,
        }


# Add a future strategy by appending a class with snapshot() here.
BOTS: list = [
    CallBot(),
    ComingSoon("slot_2", "Open slot", "Coming soon"),
    ComingSoon("slot_3", "Open slot", "Coming soon"),
    ComingSoon("slot_4", "Open slot", "Coming soon"),
]


def bot_snapshots(book: Book) -> list[dict]:
    return [bot.snapshot(book) for bot in BOTS]
