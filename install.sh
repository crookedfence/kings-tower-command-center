#!/usr/bin/env bash
# Install Kings Tower for Linux Mint: virtual environment, packages,
# and a Cinnamon menu entry that opens its own window.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 is missing. On Linux Mint, run this, then run ./install.sh again:"
  echo "  sudo apt update && sudo apt install -y python3 python3-venv python3-pip libgl1 libglib2.0-0"
  exit 1
fi

PY_OK="$(python3 - <<'PY'
import sys
print("yes" if sys.version_info >= (3, 11) else "no")
PY
)"
if [[ "$PY_OK" != "yes" ]]; then
  echo "Kings Tower needs Python 3.11 or newer. This computer has:"
  python3 --version
  exit 1
fi

if ! python3 -c "import venv" >/dev/null 2>&1; then
  echo "The Python venv module is missing. On Linux Mint, run:"
  echo "  sudo apt update && sudo apt install -y python3-venv python3-pip"
  exit 1
fi

if ! python3 - <<'PY' >/dev/null 2>&1
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("WebKit2", "4.1")
from gi.repository import Gtk, WebKit2
PY
then
  echo "The native window needs GTK and WebKit. On Linux Mint, run:"
  echo "  sudo apt update && sudo apt install -y python3-gi python3-gi-cairo gir1.2-gtk-3.0 gir1.2-webkit2-4.1"
  exit 1
fi

echo "Creating the virtual environment…"
# system-site-packages lets the app use Mint's GTK and WebKit (python3-gi).
python3 -m venv --system-site-packages "$ROOT/.venv"
"$ROOT/.venv/bin/pip" install --upgrade pip
"$ROOT/.venv/bin/pip" install -r "$ROOT/requirements.txt"
"$ROOT/.venv/bin/pip" install -e "$ROOT" --no-deps

echo "Adding Kings Tower to the menu…"
mkdir -p "${HOME}/.local/share/applications"
python3 - "$ROOT" <<'PY'
import sys
from pathlib import Path
root = Path(sys.argv[1])
text = (root / "share" / "kings-tower.desktop.in").read_text(encoding="utf-8")
text = text.replace("__ROOT__", str(root))
dest = Path.home() / ".local" / "share" / "applications" / "kings-tower.desktop"
dest.write_text(text, encoding="utf-8")
print(dest)
PY
chmod +x "$ROOT/scripts/launch.sh" "$ROOT/install.sh" "$ROOT/uninstall.sh"

if command -v update-desktop-database >/dev/null 2>&1; then
  update-desktop-database "${HOME}/.local/share/applications" || true
fi

python3 - <<'PY'
import json
from pathlib import Path
home = Path.home() / "kings-call-python"
cfg = Path.home() / ".config" / "kings-tower" / "config.json"
if (home / "kings_call" / "engine.py").is_file():
    cfg.parent.mkdir(parents=True, exist_ok=True)
    if not cfg.exists():
        cfg.write_text(json.dumps({"kings_call_home": str(home)}, indent=2) + "\n", encoding="utf-8")
        print(f"Pointed Kings Tower at {home}")
    else:
        print(f"Kept the existing config at {cfg}")
else:
    print("Did not find ~/kings-call-python.")
    print("The app will use the built-in King's Call copy until you set the folder.")
PY

echo "Installing the background clock…"
mkdir -p "${HOME}/.config/kings-tower" "${HOME}/.config/systemd/user"
python3 - "$ROOT" "${HOME}" <<'PY'
import json, sys
from pathlib import Path
root, home = Path(sys.argv[1]), Path(sys.argv[2])
call = home / "kings-call-python"
cfg = home / ".config" / "kings-tower" / "config.json"
if cfg.is_file():
    try:
        chosen = Path(json.loads(cfg.read_text()).get("kings_call_home", ""))
        if (chosen / "kings_call" / "engine.py").is_file():
            call = chosen
    except Exception:
        pass
if not (call / "kings_call" / "engine.py").is_file():
    call = root / "vendor" / "kings-call-python"
text = (root / "share" / "kings-tower-scheduler.service.in").read_text(encoding="utf-8")
text = text.replace("__ROOT__", str(root)).replace("__CALL_HOME__", str(call))
dest = home / ".config" / "systemd" / "user" / "kings-tower-scheduler.service"
dest.write_text(text, encoding="utf-8")
print(dest)
print(f"Jobs will use {call}")
PY
if systemctl --user daemon-reload >/dev/null 2>&1; then
  systemctl --user enable --now kings-tower-scheduler.service \
    && echo "Background clock is enabled and will start at login." \
    || echo "The clock unit is installed. If it did not start, open a login session and run: systemctl --user start kings-tower-scheduler.service"
else
  echo "The clock unit is installed at ~/.config/systemd/user/kings-tower-scheduler.service"
  echo "It starts when you log in. If this shell has no user systemd bus, that is normal."
fi

if ! ldconfig -p 2>/dev/null | grep -q "libGL.so.1"; then
  echo
  echo "The 3D window needs OpenGL. If it does not open, run:"
  echo "  sudo apt install -y libgl1 libglib2.0-0 libxrandr2 libx11-6"
fi

echo
echo "Installed. Open the Mint menu and search for Kings Tower."
echo "Or, in a Terminal:"
echo "  cd \"$ROOT\""
echo "  .venv/bin/python -m kings_tower --demo"
echo
echo "If the window does not open, read:"
echo "  ${HOME}/.config/kings-tower/kings-tower.log"
