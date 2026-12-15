"""The three daily jobs: 9:15 game plan, 9:30 update, 4:30 PM grade. Plan + sim only. No orders, ever."""
import datetime as dt, json, os, subprocess
import pandas as pd
from . import engine as E, store as S, cme_calendar as CAL
from .data import NY

ROOT = S.ROOT


def _now(day=None, at=None):
    if day and at:
        return pd.Timestamp(f"{day} {at}").tz_localize(NY)
    return pd.Timestamp.now(tz=NY)


def calendar_for(day):
    """Economic calendar is a hand-kept file (calendar.json): {"2026-12-11": [{"time": "8:30", "event": "CPI", "impact": "high"}]}."""
    p = os.path.join(ROOT, "calendar.json")
    try:
        return json.load(open(p)).get(str(day), [])
    except Exception:
        return []


def notify(title, body):
    """Desktop pop-up on Linux Mint (notify-send). Silent if not available."""
    try:
        subprocess.run(["notify-send", "-a", "King's Call", title, body], timeout=5, check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def morning(day=None, ver="premarket", at=None, force=False):
    now = _now(day, at)
    day = day or now.strftime("%Y-%m-%d")
    ss = CAL.session(day)
    if not ss["trade"]:
        raise RuntimeError(f"no session on {day}: {ss['reason']}")
    lock_at = pd.Timestamp(day).tz_localize(NY) + pd.Timedelta(minutes=570)
    if S.get("calls", day, ver) and now >= lock_at and not force:
        return f"{day} {ver}: already locked, not overwritten (lock rule: rows are final after 9:30 ET)"
    L, anchor, kind, _ = E.levels(day, now=now, ver=ver)
    call = E.make_call(L, anchor, ver)
    plan = E.make_plan(L, call, anchor, ver)
    stamp = now.isoformat(timespec="seconds")
    src = "replay" if at else "live"
    call.update(date=day, version=ver, anchor=anchor, anchor_kind=kind, locked_at=stamp, source=src)
    plan.update(date=day, version=ver, locked_at=stamp)
    S.put("levels", day, L, ver); S.put("calls", day, call, ver); S.put("plans", day, plan, ver)
    ctx = S.get("context", day) or {}
    try:
        ctx["h1"] = E.h1_regime(day)
    except Exception as e:
        ctx["h1"] = dict(text=f"unavailable ({e})")
    ctx["calendar"] = calendar_for(day)
    S.put("context", day, ctx)
    msg = (f"{call['call']} first · {call['confidence']*100:.0f}% · {plan['side'].upper()} {plan['size_mnq']} MNQ · "
           f"entry {plan['entry']:,.2f} stop {plan['stop']:,.2f} TP {plan['tp1']:,.2f}")
    if not at:
        notify("King's Call " + ("9:15 plan locked" if ver == "premarket" else "9:30 update"), msg)
    S.log_run("morning-" + ver, day, True, msg)
    return f"{day} {ver}: {msg}"


def grade(day=None):
    day = day or _now().strftime("%Y-%m-%d")
    ver = "premarket" if S.get("calls", day, "premarket") else "open"
    call, plan, L = S.get("calls", day, ver), S.get("plans", day, ver), S.get("levels", day, ver)
    if not call:
        raise RuntimeError(f"no call stored for {day}")
    b = E.get_bars(E.nq_ticker(day), day, _now())
    j = E.grade(L, call, plan, b, ver)
    j.update(graded_at=_now().isoformat(timespec="seconds"), source=call.get("source", "live"), grade_bars_source=E.bars_source_text(day))
    S.merge_journal(day, j)
    res = ("✓ right" if j["call_correct"] else "✗ wrong") if j["call_correct"] is not None else "neither tagged"
    sim = f"{j['sim_usd']:+,.2f}" if j["sim_usd"] is not None else "no trade"
    msg = f"{j['call']} {res} · first {j['first_touch']} {j['first_touch_time'] or ''} · sim {sim}"
    notify("King's Call graded", msg)
    S.log_run("grade", day, True, msg)
    return f"{day}: {msg}"


def seed(path=None):
    """Load the made-up example record into the local database.

    The live journal is data/kings_call.db. Running this again writes the
    example over days that are already stored.
    """
    path = path or os.path.join(ROOT, "seed", "kings_call_record.json")
    d = json.load(open(path)); n = 0
    lv = {}
    for r in d["daily_levels"]:
        lv[r["date"]] = r
    for r in d["onl_calls"]:
        S.put("calls", r["date"], r, r["version"]); n += 1
        if r["date"] in lv:
            L = dict(lv[r["date"]]); L["version"] = r["version"]
            if r["version"] == "open" and L.get("open_930") is None: L["open_930"] = r["anchor"]
            S.put("levels", r["date"], L, r["version"])
    for r in d["trade_plans"]:
        S.put("plans", r["date"], r, r["version"])
    for r in d["journal"]:
        S.merge_journal(r["date"], {k: v for k, v in r.items() if v is not None or k.startswith("practice")})
    S.log_run("seed", "", True, f"{n} calls imported")
    return f"imported {n} calls, {len(d['journal'])} journal days"


def auto_loop():
    """Runs the jobs on the clock while the app is open: 9:16 plan, 9:41 update, 16:30 grade (ET, trading days only)."""
    import time
    done = set()
    while True:
        n = _now(); day = n.strftime("%Y-%m-%d"); hm = n.strftime("%H:%M")
        try:
            if CAL.session(day)["trade"]:
                for key, when, fn in (("pre", "09:16", lambda: morning(day, "premarket")),
                                      ("open", "09:41", lambda: morning(day, "open")),
                                      ("grade", "16:30", lambda: grade(day))):
                    if (day, key) not in done and when <= hm < (pd.Timestamp(f"{day} {when}") + pd.Timedelta(minutes=30)).strftime("%H:%M"):
                        try:
                            print(fn(), flush=True); done.add((day, key))   # on failure it retries on the next pass (30-minute window)
                        except Exception as e:
                            S.log_run(key, day, False, str(e)); print(f"{key} failed, will retry: {e}", flush=True)
        except Exception as e:
            print("scheduler:", e, flush=True)
        time.sleep(30)
