#!/usr/bin/env bash
# Remove the Kings Tower menu entry and the virtual environment.
# Leaves this folder in place, and does not touch King's Call or its .env.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
if systemctl --user disable --now kings-tower-scheduler.service >/dev/null 2>&1; then
  echo "Stopped the background clock."
fi
rm -f "${HOME}/.config/systemd/user/kings-tower-scheduler.service"
rm -f "${HOME}/.config/kings-tower/scheduler.lock"
systemctl --user daemon-reload >/dev/null 2>&1 || true
rm -f "${HOME}/.local/share/applications/kings-tower.desktop"
if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${HOME}/.local/share/applications" || true
fi
if [[ -d "$ROOT/.venv" ]]; then
  rm -rf "$ROOT/.venv"
  echo "Removed the virtual environment."
fi
echo "Removed Kings Tower from the menu."
echo "The project folder is still here: $ROOT"
echo "Your King's Call folder and its .env were left alone."
echo "A config file may still be at ${HOME}/.config/kings-tower/config.json"
