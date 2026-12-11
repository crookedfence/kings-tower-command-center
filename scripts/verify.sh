#!/usr/bin/env bash
# Prove the window: unit tests, a demo doctor line, the shot tour, compare images.
# Usage: scripts/verify.sh [outdir]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
OUT="${1:-verify-out}"
mkdir -p "$OUT/shots"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"
PY="${PYTHON:-python3}"

if [[ -z "${DISPLAY:-}" && -S /tmp/.X11-unix/X99 ]]; then
  export DISPLAY=:99
fi
if [[ "${DISPLAY:-}" == ":99" ]]; then
  export GDK_BACKEND="${GDK_BACKEND:-x11}"
  export WEBKIT_DISABLE_COMPOSITING_MODE="${WEBKIT_DISABLE_COMPOSITING_MODE:-1}"
  export WEBKIT_DISABLE_DMABUF_RENDERER="${WEBKIT_DISABLE_DMABUF_RENDERER:-1}"
  export LIBGL_ALWAYS_SOFTWARE="${LIBGL_ALWAYS_SOFTWARE:-1}"
fi

"$PY" -m unittest discover -s tests -q >"$OUT/pytest.txt" 2>&1 || { cat "$OUT/pytest.txt"; exit 1; }
cat "$OUT/pytest.txt"

"$PY" -m kings_tower --demo --check | tee "$OUT/doctor.txt"
if grep -E -q 'CLIENT_SECRET|REFRESH_TOKEN|TASTYTRADE_[A-Z_]*=.' "$OUT/doctor.txt"; then
  echo "doctor output contains a credential. Stop." >&2
  exit 1
fi
if grep -q 'Unavailable' "$OUT/doctor.txt"; then
  echo "demo check is not usable" >&2
  exit 1
fi

"$PY" -m kings_tower --demo --size 1366x768 --shots "$OUT/shots"
"$PY" - "$OUT/shots/robot-motion.json" <<'PY'
import json, sys
path = sys.argv[1]
report = json.load(open(path, encoding="utf-8"))
if not report.get("ok"):
    raise SystemExit("robot clock did not advance:\n" + json.dumps(report, indent=2))
for room in ("call", "hq"):
    row = report[room]
    print("%s currentTime %+0.3f frameTime %+0.3f mode %s" % (
        room, row["currentTimeDelta"], row["frameTimeDelta"], row["second"].get("mode")))
PY
"$PY" "$ROOT/tools/compare_shots.py" "$OUT/shots" "$OUT"

run_plate() {
  local display="$1" size="$2"
  DISPLAY="$display" "$PY" "$ROOT/scripts/check_robot_plate.py" "$size" "$OUT/robot-plate-$size"
}
run_plate "${DISPLAY:-:99}" 1366x768
if [[ -S /tmp/.X11-unix/X100 ]]; then
  run_plate :100 1280x720
  run_plate :100 1920x1080
  run_plate :100 390x844
fi
if [[ -S /tmp/.X11-unix/X101 ]]; then
  run_plate :101 2560x1440
fi
if [[ -S /tmp/.X11-unix/X102 ]]; then
  run_plate :102 3440x1440
fi
echo "proof: $OUT"
