"""Fail if a room paints anything but its plate outside the robot and the screens.

The animated robot must sit in the plate's own robot. A second layer, a
shifted canvas, or a clip background shows up as pixels that are not the plate
and are not a monitor quad.
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

PLATES = {
    "hq": ROOT / "web" / "art" / "kt-room-hq.jpg",
    "the_call": ROOT / "web" / "art" / "kt-room-the-call.jpg",
}
MEAN_LIMIT = 16.0
BLOCK_LIMIT = 32.0
BLOCK = 36


def _grab(path: Path) -> None:
    import subprocess
    path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    subprocess.run(
        ["import", "-window", "root", str(path)],
        check=False, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _poly(draw: ImageDraw.ImageDraw, pts: list, scale: float, fill: int) -> None:
    if len(pts) < 3:
        return
    draw.polygon([(p[0] * scale, p[1] * scale) for p in pts], fill=fill)


def _ignore_mask(width: int, height: int, info: dict, scale: float) -> np.ndarray:
    """1 where the pixel must match the plate."""
    mask = Image.new("L", (width, height), 255)
    draw = ImageDraw.Draw(mask)
    _poly(draw, info.get("poly") or [], scale, 0)
    for quad in info.get("quads") or []:
        _poly(draw, quad, scale, 0)
    loop = info.get("loop") or {}
    if loop.get("w") and loop.get("h"):
        pad = max(6, int(round(10 * scale)))
        x = int(round(loop["x"] * scale)) - pad
        y = int(round(loop["y"] * scale)) - pad
        w = int(round(loop["w"] * scale)) + pad * 2
        h = int(round(loop["h"] * scale)) + pad * 2
        draw.rectangle((x, y, x + w, y + h), fill=0)
    # The matte crop can be a little larger than the silhouette. Keep the
    # silhouette as the only free region, then grow it for the feather.
    ignore = Image.eval(mask, lambda v: 255 if v == 0 else 0)
    pad = max(3, int(round(10 * scale)))
    if pad % 2 == 0:
        pad += 1
    ignore = ignore.filter(ImageFilter.MaxFilter(pad))
    keep = Image.eval(ignore, lambda v: 0 if v else 255)
    # Drop the outer rim; letterboxing antialias is not the robot.
    rim = ImageDraw.Draw(keep)
    rim.rectangle((0, 0, width - 1, 2), fill=0)
    rim.rectangle((0, height - 3, width - 1, height - 1), fill=0)
    rim.rectangle((0, 0, 2, height - 1), fill=0)
    rim.rectangle((width - 3, 0, width - 1, height - 1), fill=0)
    return np.asarray(keep) > 0


def _plate_for(key: str, width: int, height: int) -> np.ndarray:
    image = Image.open(PLATES[key]).convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
    return np.asarray(image).astype(np.int16)


def _score(shot: np.ndarray, plate: np.ndarray, keep: np.ndarray) -> tuple[float, float]:
    if keep.sum() < 100:
        return 0.0, 0.0
    delta = np.abs(shot.astype(np.int16) - plate).mean(axis=2)
    mean = float(delta[keep].mean())
    worst = 0.0
    h, w = delta.shape
    for y in range(0, h, BLOCK):
        for x in range(0, w, BLOCK):
            block_keep = keep[y:y + BLOCK, x:x + BLOCK]
            if block_keep.mean() < 0.6:
                continue
            block = delta[y:y + BLOCK, x:x + BLOCK][block_keep]
            worst = max(worst, float(block.mean()))
    return mean, worst


def _cover_score(shot: Image.Image, banner: dict, info: dict) -> tuple[float, float]:
    """Phone banner is the plate with object-fit: cover and object-position center 42%."""
    bw, bh = int(round(banner["w"])), int(round(banner["h"]))
    if bw < 20 or bh < 20:
        return 999.0, 999.0
    crop = shot.crop((
        int(round(banner["x"])), int(round(banner["y"])),
        int(round(banner["x"] + bw)), int(round(banner["y"] + bh)),
    )).convert("RGB")
    scale = max(bw / 1280.0, bh / 720.0)
    dw, dh = 1280.0 * scale, 720.0 * scale
    ox = (bw - dw) / 2.0
    oy = (bh - dh) * 0.42
    plate = np.asarray(Image.open(PLATES[info["key"]]).convert("RGB")).astype(np.int16)
    src = np.asarray(crop).astype(np.int16)
    keep = np.zeros((bh, bw), dtype=bool)
    recon = np.zeros_like(src)
    poly = info.get("poly") or []
    quads = info.get("quads") or []

    def inside(px: float, py: float, pts: list) -> bool:
        hit = False
        j = len(pts) - 1
        for i, (xi, yi) in enumerate(pts):
            xj, yj = pts[j]
            if ((yi > py) != (yj > py)) and px < (xj - xi) * (py - yi) / ((yj - yi) or 1e-9) + xi:
                hit = not hit
            j = i
        return hit

    for y in range(bh):
        for x in range(bw):
            sx = (x - ox) / scale
            sy = (y - oy) / scale
            if sx < 1 or sy < 1 or sx >= 1278 or sy >= 718:
                continue
            if poly and inside(sx, sy, poly):
                continue
            if any(inside(sx, sy, quad) for quad in quads):
                continue
            keep[y, x] = True
            ix, iy = int(sx), int(sy)
            recon[y, x] = plate[iy, ix]
    return _score(src, recon, keep)


def _seam(shot: np.ndarray, plate: np.ndarray, info: dict, scale: float) -> float:
    """Mean difference in a ring just outside the feathered loop rect."""
    loop = info.get("loop") or {}
    if not loop.get("w"):
        return 0.0
    height, width = shot.shape[:2]
    x0 = int(round(loop["x"] * scale))
    y0 = int(round(loop["y"] * scale))
    x1 = int(round((loop["x"] + loop["w"]) * scale))
    y1 = int(round((loop["y"] + loop["h"]) * scale))
    ring = max(4, int(round(8 * scale)))
    ys, xs = np.mgrid[0:height, 0:width]
    inside = (xs >= x0) & (xs < x1) & (ys >= y0) & (ys < y1)
    near = (xs >= x0 - ring) & (xs < x1 + ring) & (ys >= y0 - ring) & (ys < y1 + ring)
    keep = near & ~inside
    if keep.sum() < 20:
        return 0.0
    delta = np.abs(shot.astype(np.int16) - plate).mean(axis=2)
    return float(delta[keep].mean())


def _check_info(info: dict, shot: Image.Image, label: str) -> list[str]:
    errors = []
    if info.get("canvasCount"):
        errors.append(f"{label}: sprite canvas is present ({info.get('canvasCount')})")
    if info.get("videoCount") != 2:
        errors.append(f"{label}: expected two loop videos, found {info.get('videoCount')}")
    if info.get("stacked"):
        mean, worst = _cover_score(shot, info.get("banner") or {}, info)
        print(f"{label} banner mean {mean:.2f} worst {worst:.2f}", flush=True)
        if mean > MEAN_LIMIT or worst > BLOCK_LIMIT:
            errors.append(f"{label}: banner differs from the plate (mean {mean:.1f}, block {worst:.1f})")
        return errors
    fit = info["fit"]
    loop = info.get("loop") or {}
    box = info.get("loopBox") or {}
    if loop.get("w") and fit.get("w"):
        scale_px = float(fit["w"]) / 1280.0
        expect = {
            "x": float(fit["x"]) + float(loop["x"]) * scale_px,
            "y": float(fit["y"]) + float(loop["y"]) * scale_px,
            "w": float(loop["w"]) * scale_px,
            "h": float(loop["h"]) * scale_px,
        }
        for key, value in expect.items():
            if abs(float(box.get(key, 0)) - value) > 6:
                errors.append(f"{label}: loop is not on its crop ({key})")
                break
    fit = info["fit"]
    x0, y0 = int(round(fit["x"])), int(round(fit["y"]))
    fw, fh = int(round(fit["w"])), int(round(fit["h"]))
    if fw < 50 or fh < 50:
        errors.append(f"{label}: plate box is empty")
        return errors
    crop = shot.crop((x0, y0, x0 + fw, y0 + fh)).convert("RGB")
    scale = fw / 1280.0
    keep = _ignore_mask(fw, fh, info, scale)
    plate = _plate_for(info["key"], fw, fh)
    pixels = np.asarray(crop)
    mean, worst = _score(pixels, plate, keep)
    seam = _seam(pixels, plate, info, scale)
    print(f"{label} plate mean {mean:.2f} worst {worst:.2f} seam {seam:.2f}", flush=True)
    if mean > MEAN_LIMIT or worst > BLOCK_LIMIT:
        errors.append(f"{label}: room differs from the plate outside the loop (mean {mean:.1f}, block {worst:.1f})")
    if seam > 18:
        errors.append(f"{label}: loop edge shows a seam ({seam:.1f})")
    return errors


def _run(size: str, out: Path) -> int:
    import webview
    from kings_tower.paths import resolve_home
    from kings_tower.window import DeskApi, _prefer_webkit_gpu

    width, height = (int(part) for part in size.lower().split("x"))
    home, kind = resolve_home(None)
    _prefer_webkit_gpu()
    api = DeskApi(home, kind, True)
    index = ROOT / "web" / "index.html"
    window = webview.create_window(
        "Kings Tower", index.as_uri(), js_api=api,
        width=width, height=height, x=0, y=0,
        background_color="#07080C", text_select=False,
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
        time.sleep(0.6)
        window.evaluate_js("KT.show('dashboard'); KT.resetView();")
        time.sleep(0.4)
        for room, preview in (("hq", "waiting"), ("the_call", "waiting")):
            window.evaluate_js(f"KT.select('{room}'); KTRoom.preview('{preview}');")
            time.sleep(0.9)
            raw = window.evaluate_js("JSON.stringify(KTRoom.layerAudit())")
            info = json.loads(raw) if isinstance(raw, str) else {}
            shot_path = out / f"{size}-{info.get('key', room)}.png"
            _grab(shot_path)
            time.sleep(0.15)
            shot = Image.open(shot_path).convert("RGB")
            errors.extend(_check_info(info, shot, f"{size} {room}"))
        window.destroy()

    webview.start(go, gui="gtk")
    if errors:
        print("\n".join(errors), file=sys.stderr)
        return 1
    print(f"{size} ok", flush=True)
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: check_robot_plate.py WIDTHxHEIGHT OUTDIR", file=sys.stderr)
        return 2
    return _run(args[0], Path(args[1]))


if __name__ == "__main__":
    raise SystemExit(main())
