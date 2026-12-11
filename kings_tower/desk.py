"""Build the desk payload the window draws.

Reads King's Call. Does not write the notebook and does not place trades.
"""

from __future__ import annotations

import datetime as dt
import json
import os
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

from kings_tower.bots import Book, bot_snapshots, money
from kings_tower.paths import read_config, valid_home, vendored_home

NY = ZoneInfo("America/New_York")


def now_et() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).astimezone(NY)


def today_et() -> str:
    return now_et().date().isoformat()


def seed_file(home: Path) -> Path:
    candidate = home / "seed" / "kings_call_record.json"
    if candidate.is_file():
        return candidate
    return vendored_home() / "seed" / "kings_call_record.json"


def database_file(home: Path) -> Path:
    override = os.environ.get("KC_DB")
    if override:
        return Path(override).expanduser()
    return home / "data" / "kings_call.db"


def market_phase(moment: dt.datetime | None = None) -> dict:
    from kings_tower.market import market_phase as globex_phase
    return globex_phase(moment)


def _load_seed(home: Path) -> dict:
    path = seed_file(home)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _import_store(home: Path):
    home_s = str(home)
    if home_s not in sys.path:
        sys.path.insert(0, home_s)
    import kings_call.store as store
    return store


def load_book(home: Path, demo: bool) -> tuple[Book, str]:
    """Return the book and a short origin label. Demo never touches the database."""
    if not demo and valid_home(home):
        db_path = database_file(home)
        if db_path.is_file():
            store = _import_store(home)
            plans = store.all_rows("plans")
            levels = store.all_rows("levels")
            journal = store.all_rows("journal")
            book = Book(False, _focus_day(plans, demo=False), plans, levels, journal)
            return book, "notebook"
    data = _load_seed(home)
    plans = list(data.get("trade_plans") or [])
    levels = list(data.get("daily_levels") or [])
    journal = list(data.get("journal") or [])
    book = Book(True, _focus_day(plans, demo=True), plans, levels, journal)
    return book, "sample record"


def _focus_day(plans: list, demo: bool) -> str:
    today = today_et()
    if any(str(row.get("date") or "") == today for row in plans):
        return today
    if demo:
        dates = [str(row.get("date")) for row in plans if row.get("date")]
        if dates:
            return max(dates)
    return today


def _heatmap(journal: list) -> list[dict]:
    cells = []
    for row in journal:
        day = row.get("date")
        sim = row.get("sim_usd")
        if not day or not isinstance(sim, (int, float)):
            continue
        cells.append({"date": str(day), "pnl": round(float(sim), 2)})
    cells.sort(key=lambda cell: cell["date"])
    return cells


def _journal_rows(journal: list) -> list[dict]:
    rows = []
    for row in sorted(journal, key=lambda item: str(item.get("date") or ""), reverse=True):
        if not row.get("date"):
            continue
        mark = row.get("call_correct")
        if mark in (1, True):
            result = "Right"
        elif mark in (0, False):
            result = "Wrong"
        elif row.get("graded_at") or row.get("first_touch"):
            result = "Graded"
        else:
            result = "—"
        rows.append({
            "date": row.get("date"),
            "call": row.get("call") or "—",
            "first_touch": row.get("first_touch") or "—",
            "result": result,
            "sim": money(row.get("sim_usd")),
            "pnl": row.get("sim_usd") if isinstance(row.get("sim_usd"), (int, float)) else None,
        })
    return rows


def _stages(bots: list[dict]) -> list[dict]:
    call = next((bot for bot in bots if bot["id"] == "the_call"), None)
    if not call:
        return []
    plan = call.get("plan") or {}
    signal = call.get("signal") or "No signal"
    grade = call.get("has_grade")
    update = call.get("has_update")
    sim = money(call.get("today_pnl"))
    plan_toast = f"The Call · 9:25 plan · {signal}"
    if plan.get("entry") is not None:
        plan_toast += f" · entry {plan['entry']:,.2f}" if isinstance(plan.get("entry"), (int, float)) else ""
    stages = [
        {
            "id": "overnight",
            "clock": "6:00 PM ET",
            "toast": "Overnight window is building. No signal yet.",
            "banner": False,
            "beams": {"hq": False, "the_call": False},
            "pulse": [],
            "timeline": {"plan": "pending", "update": "pending", "grade": "pending"},
            "scanner_count": 1 if call.get("levels") else 0,
        },
        {
            "id": "plan",
            "clock": "9:25 AM ET",
            "toast": plan_toast,
            "banner": False,
            "beams": {"hq": True, "the_call": True},
            "pulse": ["hq", "the_call"],
            "timeline": {"plan": "done", "update": "pending", "grade": "pending"},
            "scanner_count": 2,
        },
        {
            "id": "open",
            "clock": "9:30 AM ET",
            "toast": "Market open · 9:30 ET",
            "banner": True,
            "beams": {"hq": True, "the_call": True},
            "pulse": ["hq"],
            "timeline": {"plan": "done", "update": "pending", "grade": "pending"},
            "scanner_count": 2,
        },
    ]
    if update:
        stages.append({
            "id": "update",
            "clock": "10:00 AM ET",
            "toast": f"The Call · 10:00 update · {signal}",
            "banner": False,
            "beams": {"hq": True, "the_call": True},
            "pulse": ["hq", "the_call"],
            "timeline": {"plan": "done", "update": "done", "grade": "pending"},
            "scanner_count": 3,
        })
    else:
        stages.append({
            "id": "update",
            "clock": "10:00 AM ET",
            "toast": "10:00 update · no change stored",
            "banner": False,
            "beams": {"hq": bool(call.get("has_plan")), "the_call": bool(call.get("has_plan"))},
            "pulse": [],
            "timeline": {"plan": "done" if call.get("has_plan") else "pending", "update": "pending", "grade": "pending"},
            "scanner_count": 2 if call.get("has_plan") else 1,
        })
    if grade:
        stages.append({
            "id": "grade",
            "clock": "4:30 PM ET",
            "toast": f"The Call graded · {sim or 'sim pending'}",
            "banner": False,
            "beams": {"hq": True, "the_call": True},
            "pulse": ["hq", "the_call"],
            "timeline": {"plan": "done", "update": "done" if update else "pending", "grade": "done"},
            "scanner_count": len(call.get("scanner") or []),
        })
    else:
        stages.append({
            "id": "grade",
            "clock": "4:30 PM ET",
            "toast": "4:30 grade is still ahead",
            "banner": False,
            "beams": {"hq": bool(call.get("has_plan")), "the_call": bool(call.get("has_plan"))},
            "pulse": [],
            "timeline": {
                "plan": "done" if call.get("has_plan") else "pending",
                "update": "done" if update else "pending",
                "grade": "pending",
            },
            "scanner_count": len(call.get("scanner") or []),
        })
    return stages


def _leaderboard(bots: list[dict]) -> list[dict]:
    rows = []
    for bot in bots:
        record = bot.get("record") or {}
        rate = record.get("win_rate")
        rows.append({
            "id": bot["id"],
            "name": bot["name"],
            "strategy": bot["strategy"],
            "live": bot["live"],
            "record": record.get("label") or "—",
            "win_rate": None if rate is None else round(rate * 100, 1),
            "sim_pnl": record.get("sim_pnl"),
            "sim": money(record.get("sim_pnl")) if record.get("sim_pnl") is not None else "—",
        })
    rows.sort(key=lambda row: (row["sim_pnl"] is not None, row["sim_pnl"] or 0), reverse=True)
    return rows


def build_state(home: Path, source_kind: str, demo: bool) -> dict:
    try:
        book, origin = load_book(home, demo)
        bots = bot_snapshots(book)
    except Exception as exc:
        text = f"{type(exc).__name__}"
        return {
            "ok": False,
            "message": "Couldn't read the King's Call notebook.",
            "detail": text,
            "demo": demo,
            "home": str(home),
            "home_kind": source_kind,
            "market": market_phase(),
            "bots": [],
            "stages": [],
        }
    stages = _stages(bots)
    resting = stages[-1] if stages else {}
    combined = 0.0
    have = False
    signals = []
    for bot in bots:
        if not bot["live"]:
            continue
        pnl = (bot.get("record") or {}).get("sim_pnl")
        if isinstance(pnl, (int, float)):
            combined += float(pnl)
            have = True
        if bot.get("has_plan"):
            signals.append({"name": bot["name"], "signal": bot.get("signal"), "status": bot.get("status")})
    call = next((bot for bot in bots if bot["id"] == "the_call"), None)
    return {
        "ok": True,
        "demo": book.demo or demo,
        "origin": origin,
        "home": str(home),
        "home_kind": source_kind,
        "focus_day": book.focus_day,
        "market": market_phase(),
        "alerts_muted": bool(read_config().get("alerts_muted")),
        "footnote": "Paper and plan only. Kings Tower never places a trade.",
        "hq": {
            "name": "HQ",
            "combined_sim": combined if have else None,
            "combined": money(combined) if have else "—",
            "signals": signals,
            "bots_live": sum(1 for bot in bots if bot["live"]),
            "bots_waiting": sum(1 for bot in bots if not bot["live"]),
            "today_sim": money(call.get("today_pnl")) if call else None,
        },
        "bots": bots,
        "heatmap": _heatmap(book.journal),
        "journal": _journal_rows(book.journal),
        "leaderboard": _leaderboard(bots),
        "stages": stages,
        "resting_stage": len(stages) - 1 if stages else 0,
        "resting": resting,
    }


def format_check(state: dict) -> str:
    lines = [
        "Kings Tower",
        f"King's Call folder: {state.get('home')}",
        f"Using: {state.get('home_kind')}",
        f"Demo: {'yes' if state.get('demo') else 'no'}",
    ]
    if not state.get("ok"):
        lines.append(state.get("message") or "Unavailable")
        return "\n".join(lines)
    call = next((bot for bot in state.get("bots") or [] if bot["id"] == "the_call"), None)
    lines.append(f"Focus day: {state.get('focus_day')}")
    lines.append(f"Live bots: {state.get('hq', {}).get('bots_live')}")
    if call and call.get("plan"):
        plan = call["plan"]
        lines.append(f"The Call: {call.get('signal')} · size {plan.get('size')} · {call.get('status')}")
    elif call:
        lines.append(f"The Call: {call.get('status')}")
    lines.append(state.get("footnote") or "")
    return "\n".join(lines)
