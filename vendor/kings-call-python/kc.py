#!/usr/bin/env python3
"""King's Call (Python) — command line.
  python kc.py serve [--auto] [--port 8050]   dashboard at http://127.0.0.1:8050 (--auto runs the jobs on the clock)
  python kc.py morning [--date D] [--at HH:MM] [--open] [--force]   9:15 game plan (or --open for the 9:30 update)
  python kc.py grade [--date D]                4:30 PM grade + sim P&L
  python kc.py seed                            load the made-up example into a new database (do not run this over a journal you want to keep)
Prices: tastytrade real time (read-only) with automatic Yahoo fallback. Plan and simulation only: nothing here can place an order."""
import argparse, threading
from kings_call import jobs

p = argparse.ArgumentParser(description="King's Call (Python)")
sub = p.add_subparsers(dest="cmd", required=True)
s = sub.add_parser("serve"); s.add_argument("--auto", action="store_true"); s.add_argument("--port", type=int, default=8050)
s.add_argument("--host", default="127.0.0.1")
m = sub.add_parser("morning"); m.add_argument("--date"); m.add_argument("--at"); m.add_argument("--open", action="store_true"); m.add_argument("--force", action="store_true")
g = sub.add_parser("grade"); g.add_argument("--date")
sub.add_parser("seed")
a = p.parse_args()

if a.cmd == "serve":
    from kings_call.web import app
    if a.auto:
        threading.Thread(target=jobs.auto_loop, daemon=True).start()
        print("Auto jobs on: 9:16 plan, 9:41 update, 4:30 PM grade (ET, trading days).")
    print(f"King's Call running at http://{a.host}:{a.port}  (Ctrl+C to stop)")
    app.run(host=a.host, port=a.port, debug=False)
elif a.cmd == "morning":
    print(jobs.morning(a.date, "open" if a.open else "premarket", at=a.at, force=a.force))
elif a.cmd == "grade":
    print(jobs.grade(a.date))
elif a.cmd == "seed":
    print(jobs.seed())
