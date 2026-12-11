"""Maximize, un-maximize, and drag-resize must fill the window. No white gap.

Usage: check_resize.py WIDTHxHEIGHT OUTDIR
The display needs a window manager (xfwm4). xdotool drives the frame.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def _grab(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["import", "-window", "root", str(path)],
        check=False, env=os.environ.copy(),
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _xdotool(*args: str) -> None:
    subprocess.run(["xdotool", *args], check=False, env=os.environ.copy(),
                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def _window() -> str:
    for _ in range(20):
        found = subprocess.run(
            ["xdotool", "search", "--name", "Kings Tower"],
            check=False, env=os.environ.copy(), capture_output=True, text=True,
        )
        wid = (found.stdout or "").strip().split()
        if wid:
            return wid[-1]
        time.sleep(0.15)
    return ""


def _geometry(wid: str) -> tuple[int, int, int, int]:
    found = subprocess.run(
        ["xdotool", "getwindowgeometry", "--shell", wid],
        check=False, env=os.environ.copy(), capture_output=True, text=True,
    )
    values = {}
    for line in (found.stdout or "").splitlines():
        if "=" in line:
            key, value = line.split("=", 1)
            values[key] = int(value)
    return values.get("X", 0), values.get("Y", 0), values.get("WIDTH", 0), values.get("HEIGHT", 0)


def _white(image: Image.Image, box: tuple[int, int, int, int]) -> float:
    pixels = np.asarray(image.convert("RGB")).astype(np.float32)
    x, y, width, height = box
    x1 = min(pixels.shape[1] - 1, x + width - 8)
    y1 = min(pixels.shape[0] - 1, y + height // 2)
    sample = pixels[max(0, y1 - 20):y1 + 20, max(0, x1 - 80):x1]
    if sample.size == 0:
        return 255.0
    return float(sample.mean())


def _run(size: str, out: Path) -> int:
    import webview
    from kings_tower.paths import resolve_home
    from kings_tower.window import DeskApi, _prefer_webkit_gpu

    width, height = (int(part) for part in size.lower().split("x"))
    home, kind = resolve_home(None)
    _prefer_webkit_gpu()
    api = DeskApi(home, kind, True)
    window = webview.create_window(
        "Kings Tower", (ROOT / "web" / "index.html").as_uri(), js_api=api,
        width=1100, height=650, x=40, y=40,
        background_color="#0a0a0a", text_select=False,
    )
    errors: list[str] = []

    def go() -> None:
        for _ in range(80):
            try:
                ready = window.evaluate_js("window.KT && window.KT.booted")
            except Exception:
                ready = False
            if ready in (True, "true", "True"):
                break
            time.sleep(0.25)
        time.sleep(0.4)
        wid = _window()
        if not wid:
            errors.append("window not found")
            window.destroy()
            return

        def measure(label: str) -> None:
            time.sleep(0.8)
            raw = window.evaluate_js(
                "JSON.stringify({w: window.innerWidth, h: window.innerHeight,"
                " body: document.body.getBoundingClientRect().width})"
            )
            info = json.loads(raw) if isinstance(raw, str) else {}
            shot = out / f"resize-{size}-{label}.png"
            _grab(shot)
            image = Image.open(shot)
            frame = _geometry(wid)
            white = _white(image, frame)
            print(json.dumps({
                "size": size, "step": label, "inner": [info.get("w"), info.get("h")],
                "body": info.get("body"), "frame": list(frame), "edge": round(white, 1),
            }), flush=True)
            if white > 180:
                errors.append(f"{label}: white edge ({white:.0f})")
            inner_w = float(info.get("w") or 0)
            frame_w = frame[2]
            if frame_w > 200 and abs(inner_w - frame_w) > 80:
                errors.append(f"{label}: page is {inner_w:.0f}px in a {frame_w}px frame")

        measure("small")
        window.maximize()
        measure("maximized")
        from gi.repository import GLib
        from webview.platforms.gtk import BrowserView
        GLib.idle_add(BrowserView.instances[window.uid].window.unmaximize)
        time.sleep(0.5)
        measure("restored")
        _xdotool("windowactivate", wid)
        _xdotool("windowsize", wid, str(width), str(height))
        _xdotool("windowmove", wid, "0", "0")
        measure("grown")
        window.toggle_fullscreen()
        measure("fullscreen")
        window.toggle_fullscreen()
        time.sleep(0.3)
        _xdotool("windowsize", wid, "1100", "650")
        measure("shrunk")
        window.destroy()

    webview.start(go, gui="gtk")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"{size} resize ok", flush=True)
    return 0


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: check_resize.py WIDTHxHEIGHT OUTDIR", file=sys.stderr)
        return 2
    return _run(sys.argv[1], Path(sys.argv[2]))


if __name__ == "__main__":
    raise SystemExit(main())
