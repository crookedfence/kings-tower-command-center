"""CME equity-index calendar + front-contract roll for the ONH/ONL app (pure functions, no network).

Sessions: the trade date D has an overnight 18:00 ET (prior calendar day) -> 09:29:59 and RTH 09:30 -> 16:00
(13:15 on CME half days). Skipped days: weekends, CME/cash holidays, and holiday-Monday style sessions where the
cash market is closed (Globex may trade an abbreviated session, but there is no 9:30 open to call).

Roll: NQ/ES quarterly contracts (H, M, U, Z) expire on the 3rd Friday of the month. We follow the CME standard
roll date, 8 calendar days before expiry (the Thursday of the prior week), e.g. NQZ26 -> NQH27 on Thu 2026-12-10.
The research (/workspace/onl_research, Databento NQ.v.0) excluded contract-roll days and the first day after a
contract change; the app does not skip those days, it flags them ('roll') as lower confidence."""
import datetime as dt

# Full closures (no RTH session to trade). Source: CME Group / NYSE holiday calendars 2026-2027.
HOLIDAYS = {
    '2026-01-01': "New Year's Day", '2026-01-19': 'MLK Day', '2026-02-16': "Presidents' Day", '2026-04-03': 'Good Friday',
    '2026-05-25': 'Memorial Day', '2026-06-19': 'Juneteenth', '2026-07-03': 'Independence Day (observed)', '2026-09-07': 'Labor Day',
    # 2026-11-26 Thanksgiving: cash market closed, but CME NQ Globex is open (halt 13:00 ET).
    # We run a normal 9:30 plan and grade with whatever bars exist. Other Thanksgivings stay closed.
    '2026-12-25': 'Christmas',
    '2027-01-01': "New Year's Day", '2027-01-18': 'MLK Day', '2027-02-15': "Presidents' Day", '2027-03-26': 'Good Friday',
    '2027-05-31': 'Memorial Day', '2027-06-18': 'Juneteenth (observed)', '2027-07-05': 'Independence Day (observed)', '2027-09-06': 'Labor Day',
    '2027-11-25': 'Thanksgiving', '2027-12-24': 'Christmas (observed)',
}
# Early closes: CME equity futures stop at 13:15 ET (NYSE 13:00).
HALF_DAYS = {'2026-11-27': 'Day after Thanksgiving', '2026-12-24': 'Christmas Eve', '2027-11-26': 'Day after Thanksgiving'}
# 2026 Thanksgiving: cash market closed; CME Globex traded until a 13:00 ET halt (last bar 12:59, 210 RTH minutes).
# Grade uses those bars. Other Thanksgivings stay fully closed.
CME_SHORT = {
    '2026-11-26': dict(reason='Thanksgiving (CME Globex halt 13:00)', close_min=780, min_bars=200, half=False),
}
CAL_END = dt.date(2027, 12, 31)   # extend HOLIDAYS / HALF_DAYS before this date
RTH_OPEN_MIN, RTH_CLOSE_MIN, HALF_CLOSE_MIN = 570, 960, 795   # minutes after midnight ET
MONTHS = {3: 'H', 6: 'M', 9: 'U', 12: 'Z'}
ROLL_DAYS_BEFORE_EXPIRY = 8

def _d(day): return day if isinstance(day, dt.date) and not isinstance(day, dt.datetime) else dt.date.fromisoformat(str(day)[:10])

def session(day):
    """dict(trade, half, close_min, min_bars, reason). min_bars = RTH 1m bars a grade needs (300 normal, 200 half day)."""
    d = _d(day); k = d.isoformat()
    if d > CAL_END: raise RuntimeError(f'holiday calendar ends {CAL_END}; extend appjobs/cal.py')
    if d.weekday() >= 5: return dict(trade=False, half=False, close_min=None, min_bars=None, reason='weekend')
    if k in HOLIDAYS: return dict(trade=False, half=False, close_min=None, min_bars=None, reason=f'market closed: {HOLIDAYS[k]}')
    if k in CME_SHORT:
        s = CME_SHORT[k]
        return dict(trade=True, half=s['half'], close_min=s['close_min'], min_bars=s['min_bars'], reason=s['reason'])
    if k in HALF_DAYS: return dict(trade=True, half=True, close_min=HALF_CLOSE_MIN, min_bars=200, reason=f'half day ({HALF_DAYS[k]}), 13:15 close')
    return dict(trade=True, half=False, close_min=RTH_CLOSE_MIN, min_bars=300, reason=None)

def prev_trading_day(day):
    d = _d(day) - dt.timedelta(days=1)
    while not session(d)['trade']: d -= dt.timedelta(days=1)
    return d

def third_friday(y, m):
    d = dt.date(y, m, 1); d += dt.timedelta(days=(4 - d.weekday()) % 7); return d + dt.timedelta(days=14)

def roll_date(y, m):
    """First trade date on which the NEXT contract is front (expiry - 8 calendar days)."""
    return third_friday(y, m) - dt.timedelta(days=ROLL_DAYS_BEFORE_EXPIRY)

def front(day):
    """(year, month) of the front quarterly contract for trade date `day` by the roll schedule."""
    d = _d(day); y = d.year
    for m in (3, 6, 9, 12):
        if d < roll_date(y, m): return y, m
    return y + 1, 3

def ticker(day, root='NQ'):
    """Yahoo symbol of the exact contract, e.g. 'NQZ26.CME' (root 'ES' -> 'ESZ26.CME')."""
    y, m = front(day); return f'{root}{MONTHS[m]}{y % 100:02d}.CME'

def is_roll_day(day):
    """True on the first trade date of a new front contract (its prior session belongs to the old contract)."""
    return front(day) != front(prev_trading_day(day))

def flags(day):
    """Short lower-confidence flags for a trade date: 'half day', 'roll'."""
    s = session(day); out = []
    if s['half']: out.append('half day')
    if s['trade'] and is_roll_day(day): out.append(f'roll day ({ticker(prev_trading_day(day))} -> {ticker(day)})')
    return out
