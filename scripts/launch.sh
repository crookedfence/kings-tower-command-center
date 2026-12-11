#!/usr/bin/env bash
# Menu launcher. Starts the castle in its own window and keeps a log
# so a problem can be read later without a terminal on screen.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
if [[ ! -x "$PY" ]]; then
  echo "Kings Tower is not installed yet. Open a Terminal and run:"
  echo "  cd \"$ROOT\" && ./install.sh"
  exit 1
fi
mkdir -p "${HOME}/.config/kings-tower"
LOG="${HOME}/.config/kings-tower/kings-tower.log"
{
  echo "----- $(date -Iseconds) -----"
  cd "$ROOT"
  exec "$PY" -m kings_tower "$@"
} >>"$LOG" 2>&1
