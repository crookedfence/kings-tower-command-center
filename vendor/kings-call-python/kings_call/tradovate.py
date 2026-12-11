"""Tradovate placeholder. Not used yet.

King's Call is plan + simulation only. This file is where a READ-ONLY Tradovate market-data feed could be added later
(not needed now: live prices come from tastytrade in tasty.py). There is deliberately no order code here.

When you're ready, put your keys in a file named .env next to kc.py (never in this code):
    TRADOVATE_USERNAME=...
    TRADOVATE_PASSWORD=...
    TRADOVATE_APP_ID=...
    TRADOVATE_CID=...
    TRADOVATE_SECRET=...
    TRADOVATE_ENV=demo
"""
import os


def configured():
    return all(os.environ.get(k) for k in ("TRADOVATE_USERNAME", "TRADOVATE_PASSWORD", "TRADOVATE_CID", "TRADOVATE_SECRET"))


def quotes(symbol="MNQZ6"):
    raise NotImplementedError("Tradovate data feed not wired yet; the app uses Yahoo Finance (free, no account).")
