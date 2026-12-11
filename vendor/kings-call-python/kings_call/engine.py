"""King's Call engine: overnight high/low (ONH/ONL) first-touch call, trade plan, sizing, and the 4:30 PM grade.
Ported from the original King's Call jobs (appjobs/core.py). Plan and simulation only: this code never places orders."""
import json, math, os
import numpy as np
import pandas as pd
from . import cme_calendar as CAL
from .data import minute_bars, daily_close, NY

M = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "model_data.json")))
FIT, ERF, VCAL = M["m0_fit"], M["expected_range_fit"], M["calibration"]
PD = M["plan_dists"]
TICK, PT, COMM, DLL = 0.25, 2.0, 1.50, 1000.0     # MNQ: $2/pt, $1.50 round-turn fees, $1,000 ladder cap
PREVIEW_CUT = 555                                   # 9:15 ET: the 9:15 game plan uses the overnight range 18:00-09:14
T2_RUN_ER, T2_MIN_PTS, T2_WEEK_LO, T2_WEEK_HI = 0.427, 20, 0.20, 0.50
T2_STOP_PLAN = ("Stop stays at the original level until TP1 fills (all out) or the stop is hit; otherwise flat at the close. "
                "T2 is a reference level only and is not graded.")


def r4(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(x * 4) / 4


def nq_ticker(day):
    """Exact front NQ contract on Yahoo (e.g. NQZ26.CME), or NQ=F if KC_NQ_TICKER says so."""
    return os.environ.get("KC_NQ_TICKER") or CAL.ticker(day)


def window(day):
    D0 = pd.Timestamp(day).tz_localize(NY)
    cm = CAL.session(day)["close_min"] or 960
    return D0, D0 - pd.Timedelta(hours=6), D0 + pd.Timedelta(minutes=570), D0 + pd.Timedelta(minutes=cm)


def rth_ranges(b):
    """Prior regular sessions (9:30-16:00) with enough 1-minute bars."""
    t = b.index.hour * 60 + b.index.minute
    r = b[(t >= 570) & (t < 960) & (b.index.dayofweek < 5)]
    g = r.groupby(r.index.normalize())
    s = pd.DataFrame(dict(h=g.h.max(), l=g.l.min(), c=g.c.last(), n=g.o.size()))
    s.index = s.index.tz_localize(None)
    s = s[s.n >= 200]
    s["R"] = s.h - s.l
    return s


FEED = {}   # how the last get_bars() call was priced: source, symbol, delayed, fallback, error, asof


def _live_bars(day, ON0):
    """tastytrade 1-minute bars for the session, cached ~20 s (real time, read-only)."""
    import time
    from . import tasty as TT
    key = ("tasty", str(day)); hit = _live_cache.get(key)
    if hit and time.time() - hit[0] < 20:
        return hit[1]
    tb = TT.bars_1m(str(day), start=ON0); _live_cache[key] = (time.time(), tb)
    return tb


_live_cache = {}


def get_bars(tk, day, now, live=None):
    """Prior days from Yahoo (needed for the 14-day average range). Today's overnight + session bars come from tastytrade
    in real time when it works; any error falls back to Yahoo (FEED records which one was used and why).
    live=None -> automatic: only when 'now' is the real clock and the day is today (replays always use Yahoo)."""
    D0, ON0 = pd.Timestamp(day).tz_localize(NY), pd.Timestamp(day).tz_localize(NY) - pd.Timedelta(hours=6)
    real = pd.Timestamp.now(tz=NY)
    if live is None:
        live = abs((now - real).total_seconds()) < 120 and real.strftime("%Y-%m-%d") in (str(day)[:10], (D0 - pd.Timedelta(days=1)).strftime("%Y-%m-%d")) and real >= ON0
    lo = max(D0 - pd.Timedelta(days=28), pd.Timestamp.now(tz=NY).normalize() - pd.Timedelta(days=29))
    b = minute_bars(tk, lo.date(), (D0 + pd.Timedelta(days=1)).date())
    if not len(b) and tk != "NQ=F":
        b = minute_bars("NQ=F", lo.date(), (D0 + pd.Timedelta(days=1)).date())
    FEED.clear(); FEED.update(source="yahoo", symbol=tk, delayed=True, fallback=False, error=None)
    if live:
        from . import tasty as TT
        try:
            tb = _live_bars(day, ON0); tb = tb[tb.index >= ON0]
            if len(tb) < 100:
                raise RuntimeError(f"only {len(tb)} tastytrade bars")
            b = pd.concat([b[b.index < ON0], tb[["o", "h", "l", "c", "v"]]])
            b = b[~b.index.duplicated(keep="last")].sort_index()
            FEED.update(source="tastytrade", symbol=TT.symbol(str(day)), delayed=False)
        except Exception as e:
            FEED.update(fallback=TT.enabled(), error=f"{type(e).__name__}: {str(e)[:120]}")
    b = b[b.index <= now]
    if len(b):
        FEED.update(asof=str(b.index[-1]), age_s=round((now - b.index[-1]).total_seconds()))
    return b


def bars_source_text(day):
    """Text stored in each plan's bars_source."""
    if FEED.get("source") == "tastytrade":
        return f"tastytrade {FEED['symbol']} 1-minute real time (DXLink) for today; earlier days Yahoo Finance {nq_ticker(day)} 1-minute"
    t = f"Yahoo Finance {nq_ticker(day)} 1-minute (bad bars filtered)"
    if FEED.get("fallback"):
        t += f" — DELAYED fallback, tastytrade unavailable ({FEED['error']})"
    elif FEED.get("error"):
        t += " (tastytrade not set up; add the keys to .env for real time)"
    return t


def vix_prior(day):
    v = daily_close("^VIX", "3mo")
    v = v[v.index < pd.Timestamp(day)]
    return float(v.iloc[-1]), float(v.iloc[-1] - v.iloc[-2])


def vix_term_ratio(day):
    try:
        vix, _ = vix_prior(day)
        t = daily_close("^VIX3M", "3mo")
        t = t[t.index < pd.Timestamp(day)]
        return round(vix / float(t.iloc[-1]), 4) if len(t) else None
    except Exception:
        return None


def week_hl(day, prior):
    d = pd.Timestamp(str(day)[:10]); monday = d - pd.Timedelta(days=int(d.dayofweek))
    wk = prior[(prior.index >= monday - pd.Timedelta(days=7)) & (prior.index < monday)]
    return (float(wk.h.max()), float(wk.l.min())) if len(wk) else (None, None)


# ------------------------------------------------------------------ levels + expected range
def levels(day, now=None, ver="premarket"):
    """ver='premarket': the 9:15 game plan (overnight range 18:00-09:14 + last pre-market price).
    ver='open': the 9:30 update (full overnight 18:00-09:29 + the 9:30 open)."""
    now = now or pd.Timestamp.now(tz=NY)
    D0, ON0, OPEN, CLOSE = window(day)
    tk = nq_ticker(day)
    b = get_bars(tk, day, now)
    cut = OPEN if ver == "open" else D0 + pd.Timedelta(minutes=PREVIEW_CUT)
    on = b[(b.index >= ON0) & (b.index < cut)]
    if len(on) < 100:
        raise RuntimeError(f"not enough overnight bars for {day} ({len(on)}); Yahoo 1-minute data only reaches ~30 days back")
    T = rth_ranges(b); prior = T[T.index < pd.Timestamp(day)]
    pr = prior.iloc[-1]; avg14 = float(prior.R.iloc[-14:].mean())
    rth = b[(b.index >= OPEN) & (b.index < CLOSE)]
    onh, onl = float(on.h.max()), float(on.l.min())
    open_ = float(rth.o.iloc[0]) if len(rth) and rth.index[0] == OPEN else None
    flags = CAL.flags(day)
    vix, vchg = vix_prior(day)
    on_rr = (onh - onl) / avg14; vix_move = vix / 100 / math.sqrt(252) * float(pr.c)
    c, C = ERF["coef"], ERF["C"]
    Mx = avg14 * math.exp(c["b0"] + c["l_on"] * math.log(max(on_rr, 0.05)) + c["l_vix"] * math.log(vix_move / avg14))
    wh, wl = week_hl(day, prior)
    L = dict(date=str(day), version=ver, prev_date=str(prior.index[-1].date()), prev_high=float(pr.h), prev_low=float(pr.l),
             prev_close=float(pr.c), onh=onh, onl=onl, on_mid=r4((onh + onl) / 2),
             onh_time=on.h.idxmax().strftime("%a %H:%M"), onl_time=on.l.idxmin().strftime("%a %H:%M"),
             on_window=("18:00-09:30 ET" if ver == "open" else "18:00-09:15 ET (preview)") + "".join(" · " + f for f in flags),
             open_930=open_, avg14=round(avg14, 2), er_median=round(Mx * C["R"][1], 1), er_band_lo=round(Mx * C["R"][0], 1),
             er_band_hi=round(Mx * C["R"][2], 1), vix_prior=round(vix, 2), vix_chg=round(vchg, 2), vix_ts=vix_term_ratio(day),
             week_high=r4(wh) if wh is not None else None, week_low=r4(wl) if wl is not None else None,
             bars_source=bars_source_text(day))
    if ver == "open":
        if open_ is None:
            raise RuntimeError(f"no 9:30 bar yet for {tk} on {day}")
        anchor, kind = open_, "open"
    else:
        pm = b[(b.index >= ON0) & (b.index < OPEN)]
        anchor = float(pm.c.iloc[-1]); age = (now - pm.index[-1]).total_seconds() / 60
        kind = "premarket last" + (f" ({age:.0f} min old)" if age > 5 else "")
        if FEED.get("source") == "tastytrade":
            kind += " (tastytrade real time)"
        elif FEED.get("fallback"):
            kind += " DELAYED (Yahoo fallback: tastytrade unavailable)"
    up, up70, dn, dn70 = Mx * C["up"][1], Mx * C["up"][2], Mx * C["dn"][1], Mx * C["dn"][2]
    L.update(er_up_typ=r4(anchor + up), er_up_70=r4(anchor + up70), er_dn_typ=r4(anchor - dn), er_dn_70=r4(anchor - dn70),
             gap_pts=round(anchor - float(pr.c), 2), nq_on_pct=round((anchor / float(pr.c) - 1) * 100, 3))
    try:   # ES is context only
        e = minute_bars("ES=F", (D0 - pd.Timedelta(days=5)).date(), (D0 + pd.Timedelta(days=1)).date())
        e = e[e.index <= now]; er = rth_ranges(e); er = er[er.index < pd.Timestamp(day)]
        ecut = OPEN if ver == "open" else D0 + pd.Timedelta(minutes=PREVIEW_CUT)
        eo = e[e.index >= OPEN]
        ea = float(eo.o.iloc[0]) if (ver == "open" and len(eo)) else float(e[e.index < ecut].c.iloc[-1])
        L["es_on_pct"] = round((ea / float(er.c.iloc[-1]) - 1) * 100, 3)
    except Exception:
        L["es_on_pct"] = None
    return L, anchor, kind, b


# ------------------------------------------------------------------ the call
def bucket_of(conf, ver):
    conf = round(conf, 2)
    B = VCAL[ver]["buckets"]
    for c in B:
        if c["lo"] <= conf < (c["hi"] if c["hi"] < 1 else 1.01):
            return dict(bucket=f"{c['lo']:.2f}-{c['hi']:.2f}", hit=c["hit"], n=c["n"])
    return dict(bucket=f"{B[-1]['lo']:.2f}-{B[-1]['hi']:.2f}", hit=B[-1]["hit"], n=B[-1]["n"])


def make_call(L, anchor, ver):
    """M0 distance-only logistic: which overnight extreme is closer, measured in expected-range units."""
    er = L["er_median"]; dup = (L["onh"] - anchor) / er; ddn = (anchor - L["onl"]) / er
    dlog = math.log((max(dup, 0) + 0.01) / (max(ddn, 0) + 0.01))
    z = FIT["w"][0] + FIT["w"][1] * (dlog - FIT["mu"][0]) / FIT["sd"][0]
    p = 1 / (1 + math.exp(-z)); conf = max(p, 1 - p); bk = bucket_of(conf, ver)
    return dict(p_onh=round(p, 4), call="ONH" if p > 0.5 else "ONL", confidence=round(conf, 4), bucket=bk["bucket"],
                bucket_hist_hit=bk["hit"], bucket_hist_n=bk["n"], trustworthy=int(bk["hit"] >= 0.8),
                nearer="ONH" if dup < ddn else "ONL", dist_onh_pts=round(L["onh"] - anchor, 2), dist_onl_pts=round(anchor - L["onl"], 2),
                dist_onh_er=round(dup, 3), dist_onl_er=round(ddn, 3), pos_in_range=round((anchor - L["onl"]) / (L["onh"] - L["onl"]), 4))


# ------------------------------------------------------------------ the plan
def sizing(entry, tp1, risk_per_mnq):
    """Ladder: 2 MNQ if 2 x risk <= $1,000, else 1, else stand aside. Capped at 2 MNQ (never 3), changed Dec 10, 2026."""
    n = next((k for k in (2, 1) if k * risk_per_mnq <= DLL), 0)
    rew = round((abs(tp1 - entry) - TICK) * PT - COMM, 2)
    return dict(size_mnq=n, risk_total_usd=round(n * risk_per_mnq, 2), reward_per_mnq=rew, reward_total_usd=round(n * rew, 2))


def _hhmm(s):
    try:
        h, m = str(s).split()[-1].split(":")[:2]; return int(h) * 60 + int(m)
    except Exception:
        return None


def snap_round100(measured, lev, sg, min_pts=T2_MIN_PTS):
    lo, hi = math.floor(measured / 100.0) * 100.0, math.ceil(measured / 100.0) * 100.0
    if lo == hi: picked = lo
    elif abs(measured - lo) < abs(measured - hi): picked = lo
    elif abs(measured - hi) < abs(measured - lo): picked = hi
    else: picked = hi if sg == 1 else lo
    if sg * (picked - lev) < min_pts:
        picked = (math.ceil((lev + min_pts) / 100.0) * 100.0) if sg == 1 else (math.floor((lev - min_pts) / 100.0) * 100.0)
    return float(picked)


def continuation_read(L, call):
    parts = ["T2 is ~a coin flip (49% by close historically)."]
    ts = L.get("vix_ts")
    if ts is not None and float(ts) > 1:
        parts.append("Inverted VIX curve leans continuation.")
    t = _hhmm(L.get("onh_time") if call["call"] == "ONH" else L.get("onl_time"))
    if t is not None and 9 * 60 <= t < 16 * 60:
        parts.append("Overnight extreme after 9:00 leans stall.")
    return " ".join(parts)


def second_target(L, call):
    sg = 1 if call["call"] == "ONH" else -1
    lev = L["onh"] if sg == 1 else L["onl"]; er = float(L["er_median"])
    t2, src = snap_round100(r4(lev + sg * T2_RUN_ER * er), lev, sg), "round100"
    week = L.get("week_high") if sg == 1 else L.get("week_low")
    if week is not None and T2_WEEK_LO * er - 1e-9 <= sg * (float(week) - lev) <= T2_WEEK_HI * er + 1e-9:
        t2, src = r4(week), "week"
    return dict(t2_level=r4(t2), t2_source=src, t2_read=continuation_read(L, call), t2_stop_plan=T2_STOP_PLAN)


def make_plan(L, call, anchor, ver="premarket"):
    er = L["er_median"]; sg = 1 if call["call"] == "ONH" else -1
    lev = L["onh"] if sg == 1 else L["onl"]; oth = L["onl"] if sg == 1 else L["onh"]
    stop_pts = r4(PD["mae_q90"] * er); run = r4(PD["run_q50"] * er)
    entry = r4(anchor); stop = r4(entry - sg * stop_pts); risk = round(stop_pts * PT + 2 * TICK * PT + COMM, 2)
    tp1 = r4(lev - sg * TICK)
    if ver == "premarket":
        trigger = f"9:30 market {'buy' if sg == 1 else 'sell'} at the open if {call['call']} is not already traded through; skip if under 10 pts away"
    else:
        trigger = f"9:31 market {'buy' if sg == 1 else 'sell'} if {call['call']} was not tagged in the 9:30 bar; skip if under 10 pts away"
    return dict(side="long" if sg == 1 else "short", target_level=call["call"], entry=entry, stop=stop, tp1=tp1,
                tp2=r4(lev + sg * run), **sizing(entry, tp1, risk), **second_target(L, call), stop_pts=stop_pts, risk_usd=risk,
                trigger=trigger,
                when_wrong=f"If stopped before 11:00: stand aside, or flip toward {'ONL' if sg == 1 else 'ONH'} {r4(oth):,} "
                           f"with the same {stop_pts:.0f}-pt stop. Two losses = done for the day.")


HALF_DAYS = set(CAL.HALF_DAYS)


def suggest_size(day, call, conf, dH, dL, flags=(), big_event=None):
    """Display-only suggestion (used only when a plan has no stored size). First match wins."""
    if dH is None or dL is None or conf is None:
        return None
    near, far = min(dH, dL), max(dH, dL); ratio = near / far if far > 0 else 1
    fl = []
    if day in HALF_DAYS: fl.append("half day")
    if any("roll" in f for f in flags): fl.append("contract roll day")
    if big_event: fl.append(f"big data ({big_event})")
    if ratio > 0.6: fl.append("levels about equally far (close to a coin flip)")
    r, p0 = f"{ratio:.2f}", f"{conf * 100:.1f}%"
    if near < 10: return dict(n=1, reason=f"Level is {near:.0f} pts from the open, so little room for the trade.")
    if conf >= 0.8:
        if ratio < 0.25 and not fl:
            return dict(n=2, reason=f"High confidence: {p0} past hit, and price is much closer to {call} (ratio {r}). Days like this hit about 86–89%. Capped at 2 MNQ.")
        return dict(n=2, reason=f"Confidence {p0} past hit" + (f", but {', '.join(fl)}." if fl else f"; ratio {r} isn't a clear-cut lean."))
    if conf >= 0.75 and ratio <= 0.6 and not fl:
        return dict(n=2, reason=f"Middling: {p0} past hit, ratio {r}. Your usual 2.")
    return dict(n=1, reason=f"Riskier day: {p0} past hit (under {'80' if conf >= 0.75 else '75'}%), ratio {r}" + (f", {', '.join(fl)}" if fl else "") + ".")


# ------------------------------------------------------------------ grade (4:30 PM)
TIME_EXIT_MIN = 720   # 12:00 ET noon time exit (changed Dec 10, 2026): a trade still open is closed at the 11:59 bar's close


def _sim(O, H, L, C, side, e, stop, tgt, end=None, start=1, mins=None, exit_min=None):
    """All out at TP (limit fills only on a 1-tick trade-through), else the fixed stop (checked first), else time exit.
    With mins (bar minute-of-day) and exit_min, bars at/after exit_min are not traded and the exit is the last bar before it."""
    end = len(O) - 1 if end is None else min(end, len(O) - 1)
    if mins is not None and exit_min is not None:
        while end > start and mins[end] >= exit_min:
            end -= 1
    for i in range(start, end + 1):
        if (L[i] <= stop) if side == 1 else (H[i] >= stop):
            fill = min(stop, O[i]) if side == 1 else max(stop, O[i])
            return "stop", round(side * (fill - side * TICK - e) * PT - COMM, 2), i
        if (H[i] >= tgt + TICK) if side == 1 else (L[i] <= tgt - TICK):
            return "TP1", round(side * (tgt - e) * PT - COMM, 2), i
    return "time exit", round(side * (C[end] - side * TICK - e) * PT - COMM, 2), end


def sim_plan(r, side_level, L, plan, ver="premarket"):
    """9:15 plan fills at the 9:30 open + 1 tick; a 9:30 call fills at the 9:31 open + 1 tick. $1.50 per round turn."""
    O, H, Lo, C = r.o.values, r.h.values, r.l.values, r.c.values
    sg = 1 if side_level == "ONH" else -1; lev = L["onh"] if sg == 1 else L["onl"]
    start = 0 if ver == "premarket" else 1
    if start >= len(O): return ("skipped: no entry bar", None, 0)
    if ver != "premarket" and ((H[0] >= lev) if sg == 1 else (Lo[0] <= lev)):
        return ("skipped: level tagged in the 9:30 bar", None, 0)
    o = float(O[start])
    if (o >= lev) if sg == 1 else (o <= lev):
        return (f"skipped: {'9:30' if start == 0 else '9:31'} open already past the level", None, 0)
    if abs(lev - o) < 10: return ("skipped: level under 10 pts away", None, 0)
    e = o + sg * TICK; stop = o - sg * plan["stop_pts"]
    mins = r.index.hour * 60 + r.index.minute
    res = _sim(O, H, Lo, C, sg, e, stop, plan["tp1"], None, start=start, mins=mins, exit_min=TIME_EXIT_MIN)
    return (f"{res[0]} {r.index[res[2]].strftime('%H:%M')}", res[1], res[2])


def grade(L, call, plan, b, ver="premarket"):
    day = L["date"]; D0, ON0, OPEN, CLOSE = window(day)
    r = b[(b.index >= OPEN) & (b.index < CLOSE)]
    need = CAL.session(day)["min_bars"] or 300
    if len(r) < need: raise RuntimeError(f"regular session not complete for {day} ({len(r)} bars)")
    onh, onl = L["onh"], L["onl"]
    iH = r.index[r.h >= onh]; iL = r.index[r.l <= onl]
    tH = iH[0] if len(iH) else None; tL = iL[0] if len(iL) else None
    first = None if (tH is None and tL is None) else ("ONH" if tL is None or (tH is not None and tH < tL) else ("ONL" if tH is None or tL < tH else "same bar"))
    ft = tH if first == "ONH" else (tL if first == "ONL" else (tH if first == "same bar" else None))
    run = back = None
    if first in ("ONH", "ONL"):
        after = r[r.index >= ft]; lev = onh if first == "ONH" else onl
        run = float((after.h.max() - lev) if first == "ONH" else (lev - after.l.min()))
        back = int(bool(((after.c.iloc[1:] < lev) if first == "ONH" else (after.c.iloc[1:] > lev)).any()))
    res = sim_plan(r, call["call"], L, plan, ver)
    opp = "ONL" if call["call"] == "ONH" else "ONH"
    ores = sim_plan(r, opp, L, make_plan(L, dict(call=opp), plan["entry"], ver), ver)
    rand = round(((res[1] or 0) + (ores[1] or 0)) / 2, 2)
    t2h = t2t = None
    if plan.get("t2_level") is not None and first == call["call"]:
        aft = r[r.index >= ft]; hit = aft[aft.h >= plan["t2_level"]] if first == "ONH" else aft[aft.l <= plan["t2_level"]]
        t2h, t2t = (1, hit.index[0].strftime("%H:%M")) if len(hit) else (0, None)
    elif plan.get("t2_level") is not None:
        t2h = 0
    n = int(plan.get("size_mnq") or 0)
    fmt = lambda x: x.strftime("%H:%M") if x is not None else None
    return dict(date=day, call=call["call"], p_call=round(call["confidence"], 4), bucket=call["bucket"], nearer=call["nearer"],
                onh_hit_time=fmt(tH), onl_hit_time=fmt(tL), first_touch=first or "neither", first_touch_time=fmt(ft),
                both_hit=int(tH is not None and tL is not None), run_past_pts=round(run, 2) if run is not None else None, back_inside=back,
                call_correct=(int(first == call["call"]) if first in ("ONH", "ONL") else None),
                nearer_correct=(int(first == call["nearer"]) if first in ("ONH", "ONL") else None),
                sim_e1b_result=res[0], sim_e1b_usd=res[1], sim_size=n,
                sim_usd=None if (n <= 0 or res[1] is None) else round(n * res[1], 2), sim_rand_usd=round(n * rand, 2),
                graded_version=ver, t2_hit=t2h, t2_hit_time=t2t)


# ------------------------------------------------------------------ morning-report extras (context only)
def rsi2(c):
    d = c.diff(); u = d.clip(lower=0).ewm(alpha=0.5, adjust=False).mean(); v = (-d.clip(upper=0)).ewm(alpha=0.5, adjust=False).mean()
    return 100 - 100 / (1 + u / v.replace(0, np.nan))


def h1_regime(day):
    """H1 rule from the morning report: long setup only if daily RSI(2) < 20 AND NQ is above its 200-day average."""
    c = daily_close("NQ=F", "2y"); c = c[c.index < pd.Timestamp(day)]
    r = float(rsi2(c).iloc[-1]); sma = float(c.rolling(200).mean().iloc[-1]); last = float(c.iloc[-1])
    sig = r < 20 and last > sma
    text = ("H1 LONG setup (buy ~3:55 PM close if still valid)" if sig else
            ("Stand aside: RSI(2) under 20 but NQ below its 200-day" if r < 20 else "Stand aside: RSI(2) above the under-20 trigger"))
    return dict(rsi2=round(r, 1), sma200=round(sma), close=last, above200=int(last > sma), signal=int(sig), text=text)
