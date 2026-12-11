"""Desktop popup and a short chime. Read-only. No orders and no secrets.

Muted when config.json has ``alerts_muted: true``. The scheduler calls this
with the window closed. The window uses the same function for live events.
"""

from __future__ import annotations

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

from kings_tower.paths import config_path, read_config


def alerts_enabled() -> bool:
    return not bool(read_config().get("alerts_muted"))


def set_muted(muted: bool) -> None:
    from kings_tower.paths import write_config
    data = read_config()
    data["alerts_muted"] = bool(muted)
    write_config(data)


def desktop_alert(title: str, body: str) -> bool:
    if not alerts_enabled():
        return False
    title = str(title)[:80]
    body = str(body)[:240]
    sender = shutil.which("notify-send")
    if sender:
        subprocess.run([sender, "-a", "Kings Tower", title, body], check=False, timeout=5)
    _chime()
    return True


def _chime() -> None:
    player = shutil.which("paplay") or shutil.which("aplay")
    if not player:
        return
    path = Path("/tmp/kings-tower-chime.wav")
    _write_tone(path)
    subprocess.run([player, str(path)], check=False, timeout=3, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _write_tone(path: Path) -> None:
    rate = 22050
    seconds = 0.18
    frames = int(rate * seconds)
    with wave.open(str(path), "w") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        for i in range(frames):
            env = 1.0 - (i / frames)
            sample = int(9000 * env * math.sin(2 * math.pi * 880 * i / rate))
            handle.writeframes(struct.pack("<h", sample))
