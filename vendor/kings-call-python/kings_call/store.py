"""Tiny SQLite store (one file: data/kings_call.db). Each row is JSON keyed by date (+ version)."""
import json, os, sqlite3, datetime as dt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB = os.environ.get("KC_DB") or os.path.join(ROOT, "data", "kings_call.db")
TABLES = ("levels", "calls", "plans")   # keyed (date, version); version = 'premarket' (9:15 plan) or 'open' (9:30 update)


def conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB)
    for t in TABLES:
        c.execute(f"CREATE TABLE IF NOT EXISTS {t} (date TEXT, version TEXT, data TEXT, PRIMARY KEY (date, version))")
    c.execute("CREATE TABLE IF NOT EXISTS journal (date TEXT PRIMARY KEY, data TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS context (date TEXT PRIMARY KEY, data TEXT)")
    c.execute("CREATE TABLE IF NOT EXISTS job_runs (at TEXT, job TEXT, date TEXT, ok INTEGER, msg TEXT)")
    return c


def now_et():
    return dt.datetime.now(dt.timezone.utc).astimezone(__import__("zoneinfo").ZoneInfo("America/New_York"))


def put(table, date, data, version=None):
    c = conn()
    if table in TABLES:
        c.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?,?)", (date, version, json.dumps(data)))
    else:
        c.execute(f"INSERT OR REPLACE INTO {table} VALUES (?,?)", (date, json.dumps(data)))
    c.commit()


def get(table, date, version=None):
    c = conn()
    if table in TABLES:
        r = c.execute(f"SELECT data FROM {table} WHERE date=? AND version=?", (date, version)).fetchone()
    else:
        r = c.execute(f"SELECT data FROM {table} WHERE date=?", (date,)).fetchone()
    return json.loads(r[0]) if r else None


def all_rows(table):
    c = conn()
    cols = "date, version, data" if table in TABLES else "date, NULL, data"
    out = []
    for d, v, j in c.execute(f"SELECT {cols} FROM {table} ORDER BY date DESC"):
        x = json.loads(j); x.setdefault("date", d)
        if v: x.setdefault("version", v)
        out.append(x)
    return out


def merge_journal(date, patch):
    cur = get("journal", date) or {"date": date}
    cur.update(patch)
    put("journal", date, cur)
    return cur


def log_run(job, date, ok, msg=""):
    c = conn()
    c.execute("INSERT INTO job_runs VALUES (?,?,?,?,?)", (now_et().isoformat(timespec="seconds"), job, date, int(ok), msg[:500]))
    c.commit()


def last_run():
    r = conn().execute("SELECT at FROM job_runs WHERE ok=1 ORDER BY at DESC LIMIT 1").fetchone()
    return r[0] if r else None
