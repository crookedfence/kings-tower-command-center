# King's Call (Python)

The King's Call desk running locally on your own computer: the NQ overnight high / overnight low (ONH / ONL) first-touch call, the 9:15 game plan, the 9:30 update, and the 4:30 PM grade with sim P&L. It has three pages, **Today**, **History**, and **Journal**. The ORB tab is not included.

**It never places orders.** It only makes a plan and a simulation, and it can send you a desktop alert. Prices come from **tastytrade in real time** (read-only market data, using your tastytrade API app). If tastytrade is down or the keys are missing, it falls back to Yahoo Finance automatically (about 10 minutes delayed, free, no key). The badge at the top of the dashboard shows which one is active: green **tastytrade · live** or amber **Yahoo · delayed**. ES and the VIX are shown for context only (Yahoo).

Lightweight: about 250 MB installed and a few seconds of CPU per job. It runs fine on the i5-6200U / 16 GB Dell.

## Install on Linux Mint (one time)

Copy the `kings-call-python` folder to your home folder (for example, from a USB stick). Then open a Terminal and paste:

```bash
sudo apt update && sudo apt install -y python3-venv python3-pip libnotify-bin
cd ~/kings-call-python
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python kc.py seed
```

`seed` loads the made-up example in `seed/` so a brand-new Journal is not empty. Your real journal is `data/kings_call.db` on this computer. Do not run `seed` again if that database already has your days. It would write the example over those days.

## Add your tastytrade keys (real-time prices)

You need the two values from your tastytrade API app: the **client secret** and the **refresh token**. They live only in a file called `.env` on your laptop. The file is git-ignored and is never in the zip. Don't paste them in chat or email.

```bash
cd ~/kings-call-python
cp .env.example .env
chmod 600 .env
nano .env
```

Replace the two placeholder values after `TASTY_CLIENT_SECRET=` and `TASTY_REFRESH_TOKEN=` (no quotes, no spaces). Save with Ctrl+O, Enter, then exit with Ctrl+X.

Check that it works (prints the latest price and how old it is, never your keys):

```bash
.venv/bin/python - <<'PY'
import pandas as pd
from kings_call import tasty as T
q = T.quote(str(pd.Timestamp.now(tz="America/New_York").date()), "NQ")
print(q["symbol"], q["last"], "at", q["updated_at"])
PY
```

If you see a price, you're set. Without a `.env` the app still works, it just uses Yahoo (delayed). To force Yahoo only, add `TASTY_DISABLE=1` to `.env`. The app only reads prices: it never calls any order or account endpoint.

## Run it

```bash
cd ~/kings-call-python
.venv/bin/python kc.py serve --auto
```

Then open **http://127.0.0.1:8050** in Firefox. Leave the Terminal open. With `--auto`, it runs the jobs by itself on trading days (Eastern time):

| Time (ET) | Job | What you see |
|---|---|---|
| 9:16 AM | 9:15 game plan (live prices) | Call, %, trust flag, entry/stop/TP, T2, MNQ size, plus a desktop pop-up |
| 9:41 AM | 9:30 update | "The open confirms / changes the call" card |
| 4:30 PM | Grade | Right/wrong, first touch time, sim P&L in Journal and History |

To stop it, press Ctrl+C.

Run a job by hand:

```bash
.venv/bin/python kc.py morning                 # 9:15 game plan now
.venv/bin/python kc.py morning --open          # 9:30 update (after 9:31)
.venv/bin/python kc.py grade                   # after 4:00 PM
.venv/bin/python kc.py morning --date 2026-12-07 --at 09:15 --force   # replay a past morning (Yahoo keeps ~30 days of 1-minute data; replays always use Yahoo, because tastytrade only serves today's session)
```

Lock rule: after 9:30 ET a day's plan is final and is not overwritten (unless you add `--force`).

## The dashboard (aurora design)

Frosted-glass cards over a dark green aurora background. **Today** shows: the call ring (ONH or ONL, probability), VIX, expected range, the three levels, the week's results (Mon–Fri), sim P&L and trust; the trade plan (entry, stop, TP1, T2, MNQ size 1/2/3, reward/risk); a real **1-minute candlestick chart** of the session with the overnight high/low, entry, stop and take-profit lines; the 9:41 update; your live record (calls right and sim P&L); the odds, plan notes and the morning report context. **History** and **Journal** use the same style. Use the arrows at the top to move between days.

The chart needs no internet for the library (it is in `static/vendor/`). Its candles come from the same price source as the plan: tastytrade real time for today, Yahoo for earlier days (Yahoo keeps about 30 days of 1-minute bars; older days show "no bars"). The chart is display only and never changes the call, the plan or the database. On a 1366x768 screen the call, plan and the top of the chart fit on the first screen; it also works on phones.

## Rules it uses (same as the original King's Call)

- **Call:** the M0 model (distance to ONH vs ONL in expected-range units, logistic fit 2022–25). The % is calibrated on 2,839 (9:15) / 2,826 (9:30) walk-forward days from 2014–25. Trust is HIGH when that bucket's past hit rate is 80% or more.
- **Entry:** 9:15 plan = market at the 9:30 open. Skip if the level has already traded through or is under 10 pts away. 9:30 call = 9:31 open.
- **Stop:** 90th-percentile adverse move × expected range (about 0.30 × ER), placed from your fill, never tightened.
- **TP1:** 1 tick inside the called level, all contracts out. **T2:** reference only (0.427 × ER snapped to the nearest 100, or the prior-week extreme).
- **Size ladder:** 2 MNQ if 2 × risk ≤ $1,000, else 1, else stand aside. Capped at 2 MNQ.
- **If wrong:** stopped before 11:00 means stand aside, or flip with the same stop. Two losses means you're done for the day.
- **Sim:** 1 tick of slippage, $1.50 per MNQ round turn, $2 per point.
- **Morning report context** (the extra card at the bottom): the H1 rule (daily RSI(2) under 20 and NQ above its 200-day), short watch zones, the 70% range band, and the VIX curve. Context only, not signals.

## Files

- `kc.py`: the command line (serve / morning / grade / seed)
- `kings_call/engine.py`: the model, plan, sizing, and grade logic. `model_data.json` holds the fitted constants.
- `kings_call/web.py` + `templates/` + `static/` (`style.css`, `app.js`): the dashboard. `kings_call/chart.py` feeds the candlestick chart (read-only). `static/vendor/` holds TradingView's Lightweight Charts (Apache 2.0) so the chart works offline.
- `calendar.json`: economic calendar you keep by hand (a HIGH item before 10:30 lowers the suggested size)
- `kings_call/tasty.py`: the read-only tastytrade price feed (auth, front-month contract, 1-minute candles). `kings_call/feed.py` drives the live/delayed badge.
- `.env.example`: copy to `.env` and add your two tastytrade values.
- `data/kings_call.db`: your local database (created on first run). This is the real journal. It is not in git.
