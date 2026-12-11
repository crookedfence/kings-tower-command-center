"""Local web dashboard (Flask). Open http://127.0.0.1:8050 on the laptop. Pages: Today, History, Journal (no ORB)."""
import datetime as dt, re
from collections import defaultdict
from flask import Flask, render_template, request, redirect, url_for, jsonify
from . import store as S, engine as E, feed as FD, chart as CH

app = Flask(__name__, template_folder="../templates", static_folder="../static")
CALIB = {k: dict(n=v["n"], acc=v["acc"], nearer_acc=v["nearer_acc"]) for k, v in E.VCAL.items()}
STATS, LADDER = E.M["onl_stats"], E.M["ladder_backtest"]


# ---------- formatting helpers (same output as the original app's fmt.ts)
def nf(x, d=2):
    return "—" if x is None else f"{x:,.{d}f}"
def pct(x, d=1):
    return "—" if x is None else f"{x * 100:.{d}f}%"
def usd(x, d=0):
    if x is None: return "—"
    sign = "−" if x < 0 else ("+" if x > 0 else "")
    return f"{sign}${abs(x):,.{d}f}"
def money(x):
    if x is None: return "—"
    s = f"{abs(x):,.2f}".rstrip("0").rstrip(".")
    return f"{'−' if x < 0 else '+' if x > 0 else ''}${s}"
def plain_money(x):
    s = f"{abs(x):,.2f}".rstrip("0").rstrip(".")
    return f"${s}"
def sgn(x):
    return "—" if x is None else f"{'+' if x > 0 else ''}{x:.2f}%"
def et_time(iso):
    if not iso: return "never"
    t = dt.datetime.fromisoformat(str(iso).replace(" ", "T"))
    return t.strftime("%b %-d, %-I:%M %p") + " ET"
def day_label(d, long=False):
    t = dt.date.fromisoformat(d)
    return t.strftime("%A, %b %-d") if long else t.strftime("%a, %b %-d")

def spark(vals, w=300, h=46):
    """Tiny inline SVG line of a list of numbers (running sim P&L). Display only."""
    if len(vals) < 2: return ""
    lo, hi = min(vals + [0]), max(vals + [0]); span = (hi - lo) or 1
    pts = [(i * w / (len(vals) - 1), h - 4 - (v - lo) / span * (h - 8)) for i, v in enumerate(vals)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts); zero = h - 4 - (0 - lo) / span * (h - 8)
    return (f'<svg class="spark" viewBox="0 0 {w} {h}" preserveAspectRatio="none" aria-hidden="true"><defs><linearGradient id="sg" x1="0" y1="0" x2="0" y2="1">'
            f'<stop offset="0" stop-color="#3ddc97" stop-opacity=".35"/><stop offset="1" stop-color="#3ddc97" stop-opacity="0"/></linearGradient></defs>'
            f'<line x1="0" x2="{w}" y1="{zero:.1f}" y2="{zero:.1f}" stroke="rgba(150,255,215,.2)" stroke-dasharray="3 4"/>'
            f'<polygon points="0,{h} {line} {w},{h}" fill="url(#sg)"/><polyline points="{line}" fill="none" stroke="#3ddc97" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>')


app.jinja_env.globals.update(nf=nf, pct=pct, usd=usd, money=money, plain_money=plain_money, sgn=sgn, et_time=et_time, day_label=day_label, spark=spark)


@app.context_processor
def inject_feed():
    return dict(feed=FD.status())


def dd(x):
    """Missing keys read as None in the templates."""
    return defaultdict(lambda: None, x or {})


def fill_label(v):
    return "9:30 open fill" if v == "premarket" else "9:31 fill" if v == "open" else ""


def size_for(day, call, plan, ctx, that_day=False):
    n = plan.get("size_mnq") if plan else None
    if n in (1, 2, 3):
        return dict(n=n, reason="Size from that day's locked plan." if that_day else "Size from today's locked plan.")
    flags = [f for f in (S.get("levels", day, call["version"]) or {}).get("on_window", "").split(" · ")[1:]]
    big = next((f"{e['time']} {e['event']}" for e in (ctx or {}).get("calendar", []) if re.search("high", e.get("impact", ""), re.I)), None)
    return E.suggest_size(day, call["call"], call.get("bucket_hist_hit"), call.get("dist_onh_pts"), call.get("dist_onl_pts"), flags, big)


@app.route("/api/bars")
def api_bars():
    """Read-only 1-minute NQ candles for the dashboard chart."""
    day = request.args.get("date", "")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", day):
        return jsonify(error="bad date"), 400
    try:
        return jsonify(CH.session_bars(day))
    except Exception as e:
        return jsonify(date=day, candles=[], source="", delayed=True, note=f"chart data unavailable ({type(e).__name__})", asof=None)


def week_strip(date, J):
    """Mon-Fri of the week containing 'date': the graded result of each day's call (display only)."""
    d0 = dt.date.fromisoformat(date); mon = d0 - dt.timedelta(days=d0.weekday())
    byd = {r["date"]: r for r in J}; out = []
    for i in range(5):
        d = (mon + dt.timedelta(days=i)).isoformat(); j = byd.get(d, {})
        st = "none" if not j.get("graded_at") else ("right" if j.get("call_correct") else "wrong" if j.get("call_correct") is not None else "neither")
        if st == "none" and d == date: st = "today"
        out.append(dict(date=d, name=dt.date.fromisoformat(d).strftime("%a"), day=dt.date.fromisoformat(d).day, st=st, pnl=j.get("sim_usd"), here=d == date))
    return out


@app.route("/")
def today():
    J = S.all_rows("journal"); synced = S.last_run()
    dates = sorted({c["date"] for c in S.all_rows("calls")}, reverse=True)
    if not dates:
        return render_template("today.html", page="today", date=None, synced=synced, J=J)
    date = request.args.get("date") or dates[0]
    pre, opn = S.get("calls", date, "premarket"), S.get("calls", date, "open")
    call = pre or opn; upd = opn if (pre and opn) else None
    ver = call["version"]; official = ver == "open"
    L = S.get("levels", date, ver) or {}
    plan = S.get("plans", date, ver); ctx = S.get("context", date) or {}
    now = S.now_et(); et_now = now.strftime("%Y-%m-%d %H:%M")
    past_open = et_now[:10] > date or (et_now[:10] == date and et_now[11:] >= "09:30")
    locked = str(call.get("locked_at") or "")
    try: lt = dt.datetime.fromisoformat(locked.replace(" ", "T")); locked_at = lt.strftime("%-I:%M %p"); locked_et = lt.strftime("%Y-%m-%d %H:%M")
    except Exception: locked_at, locked_et = "—", ""
    before925 = et_now[:10] < date or (et_now[:10] == date and et_now[11:] < "09:25")
    fill_note = ("Grading fills at the 9:31 open (official 9:30 call)." if official else
                 "Grading fills at the 9:30 open (plan locked by 9:25)." if (locked_et and locked_et <= f"{date} 09:25") or before925 else
                 "9:15 plan missed the 9:25 lock; grading uses the 9:31 fill (official 9:30 call).")
    flags = (L.get("on_window") or "").split(" · ")[1:]
    jrow = next((r for r in J if r["date"] == date), {})
    wrong = None
    if plan and plan.get("when_wrong"):
        w = re.sub(r"\s*\(E\d[A-C]?\)", "", plan["when_wrong"]); wrong = re.split(r"(?<=\.)\s", w)[0]
    g = [r for r in J if r.get("graded_at") and r.get("call_correct") is not None and r.get("source") == "live"]
    base = dict(c=CALIB.get(ver, CALIB["open"]), m=sum(1 for r in g if r["call_correct"]), nr=sum(1 for r in g if r.get("nearer_correct")), n=len(g))
    events = [e for e in ctx.get("calendar", []) if re.search("high|medium", e.get("impact", ""), re.I) and e.get("status") != "out"]
    i = dates.index(date) if date in dates else None
    prev_d = dates[i + 1] if i is not None and i + 1 < len(dates) else None
    next_d = dates[i - 1] if i is not None and i > 0 else None
    sim_live = sum((r.get("sim_usd") or 0) for r in J if r.get("graded_at") and r.get("source") == "live")
    hi = [r for r in g if (r.get("p_call") or 0) >= 0.8]
    rec = dict(m=base["m"], n=base["n"], hi_m=sum(1 for r in hi if r["call_correct"]), hi_n=len(hi), sim=sim_live)
    cum, run = [], 0.0
    for r in sorted((r for r in J if r.get("graded_at") and r.get("source") == "live" and r.get("sim_usd") is not None), key=lambda r: r["date"]):
        run += r["sim_usd"]; cum.append(round(run, 2))
    risk_pts, rew_pts = (plan or {}).get("stop_pts"), ((plan["entry"] - plan["tp1"]) if plan and plan.get("side") == "short" else (plan["tp1"] - plan["entry"]) if plan else None)
    rr = (rew_pts / risk_pts) if risk_pts and rew_pts is not None else None
    chart_levels = dict(onh=L.get("onh"), onl=L.get("onl"), entry=(plan or {}).get("entry"), stop=(plan or {}).get("stop"), tp1=(plan or {}).get("tp1"),
                        t2=(plan or {}).get("t2_level"), side=(plan or {}).get("side"))
    zones = None
    if L:
        zones = [("Overnight high", L.get("onh")), ("Prior day high", L.get("prev_high")), ("Top of 70% up band", L.get("er_up_70"))]
    return render_template("today.html", page="today", date=date, dates=dates, synced=synced, call=dd(call), upd=upd, official=official, L=dd(L),
                           plan=dd(plan) if plan else None, ctx=dd(ctx), locked_at=locked_at, past_open=past_open, fill_note=fill_note, flags=flags,
                           size=size_for(date, call, plan, ctx) if plan else None, wrong=wrong, jrow=dd(jrow), base=base, ver=ver,
                           anchor_label="9:30 open" if official else "Pre-market", T=STATS["timing"], R=STATS["runpast"],
                           sample=STATS["sample"], LB=LADDER, events=events, zones=zones, prev_d=prev_d, next_d=next_d, rec=rec, cum=cum, rr=rr, week=week_strip(date, J),
                           chart_levels=chart_levels, is_replay=call.get("source") != "live",
                           onh_lv=call["anchor"] + call["dist_onh_pts"], onl_lv=call["anchor"] - call["dist_onl_pts"])


@app.route("/history")
def history():
    J = {r["date"]: r for r in S.all_rows("journal")}
    days = sorted({c["date"] for c in S.all_rows("calls")}, reverse=True)[:20]
    cards, hits, graded, pnl_sum, traded = [], 0, 0, 0.0, 0
    for d in days:
        c = S.get("calls", d, "premarket") or S.get("calls", d, "open")
        p = S.get("plans", d, c["version"]); j = J.get(d, {})
        if not p:
            cards.append(dict(date=d, noData=True)); continue
        size = size_for(d, c, p, S.get("context", d), that_day=True)
        skipped = j.get("sim_usd") is None and str(j.get("sim_e1b_result") or j.get("sim_e1a_result") or "").startswith("skip")
        pnl = j.get("sim_usd")
        if j.get("call_correct") is not None:
            graded += 1; hits += int(bool(j["call_correct"]))
        if pnl is not None:
            pnl_sum += pnl; traded += 1
        cards.append(dict(date=d, c=dd(c), p=dd(p), j=dd(j), size=size, skipped=skipped, pnl=pnl, live=c.get("source") == "live" or j.get("source") == "live",
                          fill=fill_label(j.get("graded_version"))))
    return render_template("history.html", page="history", cards=cards, hits=hits, graded=graded, pnl_sum=pnl_sum, traded=traded,
                           ndays=len(days), synced=S.last_run(), first=days[-1] if days else None, last=days[0] if days else None)


@app.route("/journal", methods=["GET", "POST"])
def journal():
    if request.method == "POST":
        f = request.form
        side, qty = f.get("side") or None, int(f.get("qty") or 1)
        entry = float(f["entry"]) if f.get("entry") else None; exit_ = float(f["exit"]) if f.get("exit") else None
        pnl = float(f["pnl"]) if f.get("pnl") else (round(((exit_ - entry) if side == "long" else (entry - exit_)) * 2 * qty - 1.5 * qty, 2)
                                                     if (entry is not None and exit_ is not None and side) else None)
        S.merge_journal(f["date"], dict(practice_side=side, practice_entry=entry, practice_exit=exit_, practice_qty=qty,
                                        practice_pnl_usd=pnl, practice_notes=f.get("notes") or None))
        return redirect(url_for("journal"))
    graded = S.all_rows("journal"); calls = S.all_rows("calls")
    by_day = {}
    for c in calls:
        if c["date"] not in by_day or c["version"] == "premarket": by_day[c["date"]] = c
    graded_set = {r["date"] for r in graded if r.get("graded_at")}
    rows = []
    for d in sorted(set(by_day) | {r["date"] for r in graded}, reverse=True):
        j = next((r for r in graded if r["date"] == d), {})
        c = by_day.get(d)
        if c and c.get("source") != "live" and not j.get("graded_at"): continue
        row = dd(j); row.setdefault("call", c and c["call"]); row.setdefault("p_call", c and c["confidence"])
        row["pending"] = d not in graded_set
        row["fill"] = fill_label(j.get("graded_version"))
        rows.append(row)
    g = [r for r in graded if r.get("graded_at") and r.get("call_correct") is not None and r.get("source") == "live"]
    hi = [r for r in g if (r.get("p_call") or 0) >= 0.8]   # original keyed on an old bucket name and always showed "—"
    sim = sum((r.get("sim_usd") or 0) for r in graded if r.get("graded_at") and r.get("source") == "live")
    near = [r for r in g if r.get("nearer_correct") is not None]
    rnd = [r for r in g if r.get("sim_rand_usd") is not None]
    prac = [r for r in graded if r.get("practice_pnl_usd") is not None]
    replays = [r for r in graded if r.get("graded_at") and r.get("source") != "live"]
    return render_template("journal.html", page="journal", rows=rows, g=g, hi=hi, sim=sim, near=near, rnd=rnd,
                           rnd_sum=sum(r["sim_rand_usd"] for r in rnd), prac=prac, prac_sum=sum(r["practice_pnl_usd"] for r in prac),
                           synced=S.last_run(), today=S.now_et().strftime("%Y-%m-%d"), replays=replays)
