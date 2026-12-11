"""Re-size Nov 11–Dec 7 under the cap-2 ladder and the noon exit.

One run backs up the seed record, then rewrites sizes and simulated P&L.
Days with no bars keep the stored per-contract result and are marked estimated.
This never places a trade.
"""
from __future__ import annotations

import csv
import json
import shutil
from pathlib import Path

import pandas as pd

from kings_call import engine as E

ROOT = Path(__file__).resolve().parent.parent
SEED = ROOT / "seed" / "kings_call_record.json"
BACKUP = ROOT / "seed" / "kings_call_record.pre-cap2.json"
BARS = ROOT / "seed" / "bars_NQZ26_1m.csv"
REFERENCE = ROOT / "seed" / "the_call_backtest_by_day.csv"
START, END = "2026-11-11", "2026-12-07"
SIZE_LINE = "Size: 2 MNQ if 2 x risk fits $1,000, else 1, else stand aside. Capped at 2."
OLD_SIZE = "Size: 3 MNQ if risk fits $1,000, else 2, else 1, else stand aside."


def _bars() -> pd.DataFrame:
    frame = pd.read_csv(BARS, index_col=0, parse_dates=True)
    if frame.index.tz is None:
        frame.index = frame.index.tz_localize("America/New_York")
    return frame


def _session(bars: pd.DataFrame, day: str) -> pd.DataFrame:
    _d0, _on, open_, close = E.window(day)
    return bars[(bars.index >= open_) & (bars.index < close)]


def _rewrite_text(text: str) -> str:
    if not isinstance(text, str):
        return text
    text = text.replace(OLD_SIZE, SIZE_LINE)
    text = text.replace("otherwise flat at the close.", "otherwise flat at 12:00 ET.")
    return text


def _resize(plan: dict) -> dict:
    risk = plan.get("risk_usd")
    if risk is None or plan.get("entry") is None or plan.get("tp1") is None:
        return plan
    sized = E.sizing(plan["entry"], plan["tp1"], float(risk))
    plan["size_mnq"] = sized["size_mnq"]
    plan["risk_total_usd"] = sized["risk_total_usd"]
    plan["reward_per_mnq"] = sized["reward_per_mnq"]
    plan["reward_total_usd"] = sized["reward_total_usd"]
    plan["management"] = _rewrite_text(plan.get("management"))
    plan["t2_stop_plan"] = _rewrite_text(plan.get("t2_stop_plan"))
    return plan


def _replay(bars: pd.DataFrame, day: str, plan: dict, levels: dict):
    frame = _session(bars, day)
    if len(frame) < 30:
        return None
    call = plan.get("target_level") or plan.get("side")
    level = {"onh": levels.get("onh"), "onl": levels.get("onl"), "date": day}
    return E.sim_plan(frame, call, level, plan, plan.get("version") or "premarket")


def _apply_journal(row: dict, plan: dict, replay, estimated: bool) -> None:
    n = int(plan.get("size_mnq") or 0)
    row["sim_size"] = n
    row["regrade"] = "estimated" if estimated else "replayed"
    if replay is None:
        per = row.get("sim_e1b_usd")
        row["sim_usd"] = None if per is None or n <= 0 else round(n * float(per), 2)
        note = row.get("bars_source") or ""
        if "estimated" not in note:
            row["bars_source"] = (note + " · estimated: no bars, noon exit not re-run").strip(" ·")
        return
    result, per, _idx = replay
    row["sim_e1b_result"] = result
    row["sim_e1b_usd"] = per
    row["sim_usd"] = None if per is None or n <= 0 else round(n * float(per), 2)
    if row.get("sim_e1a_usd") is not None and row.get("sim_e1a_result") == row.get("sim_e1b_result"):
        row["sim_e1a_usd"] = per
        row["sim_e1a_result"] = result


def migrate(record: Path = SEED, backup: Path = BACKUP) -> list[dict]:
    """Rewrite the seed record. The first run copies the old file aside."""
    if not backup.is_file():
        shutil.copyfile(record, backup)
    source = json.loads(backup.read_text(encoding="utf-8"))
    data = json.loads(json.dumps(source))
    bars = _bars()
    levels = {row["date"]: row for row in data.get("daily_levels") or []}
    plans = {(row["date"], row.get("version")): row for row in data.get("trade_plans") or []}
    for plan in data.get("trade_plans") or []:
        if START <= str(plan.get("date")) <= END:
            _resize(plan)
    report = []
    for row in data.get("journal") or []:
        day = str(row.get("date") or "")
        if not (START <= day <= END):
            continue
        version = row.get("graded_version") or "premarket"
        plan = plans.get((day, version)) or plans.get((day, "premarket"))
        old = next((item for item in source["journal"] if item.get("date") == day), {})
        old_plan = next((item for item in source["trade_plans"] if item.get("date") == day and item.get("version") == version), None)
        if old_plan is None:
            old_plan = next((item for item in source["trade_plans"] if item.get("date") == day), {})
        if plan is None:
            continue
        replay = _replay(bars, day, plan, levels.get(day) or {})
        estimated = replay is None
        _apply_journal(row, plan, replay, estimated)
        report.append({
            "date": day,
            "version": version,
            "old_size": old_plan.get("size_mnq"),
            "new_size": plan.get("size_mnq"),
            "before": old.get("sim_usd"),
            "per_mnq_before": old.get("sim_e1b_usd"),
            "after": row.get("sim_usd"),
            "per_mnq_after": row.get("sim_e1b_usd"),
            "result_before": old.get("sim_e1b_result"),
            "result_after": row.get("sim_e1b_result"),
            "basis": "estimated" if estimated else "replayed",
        })
    record.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8")
    return report


def reference_rows(path: Path = REFERENCE) -> dict[str, dict]:
    out = {}
    with path.open(encoding="utf-8") as handle:
        for row in csv.DictReader(handle):
            out[row["date"]] = row
    return out


def compare(report: list[dict], reference: dict[str, dict] | None = None) -> list[dict]:
    reference = reference if reference is not None else reference_rows()
    rows = []
    for item in report:
        ref = reference.get(item["date"], {})
        ref_usd = ref.get("app_usd_sized") or ""
        try:
            ref_value = float(ref_usd) if ref_usd else None
        except ValueError:
            ref_value = None
        before = item["before"]
        disagree = ref_value is not None and before is not None and abs(float(before) - ref_value) > 0.01
        if ref_value is None and before not in (None, "") and ref.get("matches_app") == "yes":
            disagree = True
        item = dict(item)
        item["reference"] = ref_value
        item["reference_result"] = ref.get("result") or ""
        item["disagree"] = disagree
        rows.append(item)
    return rows


def max_drawdown(values: list[float]) -> float:
    equity = peak = 0.0
    worst = 0.0
    for value in values:
        equity += value
        peak = max(peak, equity)
        worst = min(worst, equity - peak)
    return round(worst, 2)


def main() -> int:
    rows = compare(migrate())
    replayed = [row for row in rows if row["basis"] == "replayed" and isinstance(row["after"], (int, float))]
    print(f"{'date':<12} {'size':>7} {'before':>10} {'after':>10} {'ref':>10}  result")
    for row in rows:
        size = f"{row['old_size']}→{row['new_size']}"
        before = "—" if row["before"] is None else f"{row['before']:.2f}"
        after = "—" if row["after"] is None else f"{row['after']:.2f}"
        ref = "—" if row["reference"] is None else f"{row['reference']:.2f}"
        flag = " DISAGREE" if row["disagree"] else ""
        est = " estimated" if row["basis"] == "estimated" else ""
        changed = ""
        if row["result_before"] != row["result_after"]:
            changed = f"  {row['result_before']} → {row['result_after']}"
        print(f"{row['date']:<12} {size:>7} {before:>10} {after:>10} {ref:>10}  {row['result_after']}{changed}{est}{flag}")
    before_sum = round(sum(row["before"] or 0 for row in rows), 2)
    after_sum = round(sum(row["after"] or 0 for row in rows), 2)
    replay_after = round(sum(row["after"] or 0 for row in replayed), 2)
    print(f"before {before_sum}  after {after_sum}  replayed-after {replay_after}  maxDD {max_drawdown([row['after'] for row in rows if isinstance(row['after'], (int, float))])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
