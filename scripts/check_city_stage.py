"""Fail if the city stage has an empty rectangle or a seam.

Samples the stage (between the sidebar, the right panel and the bottom bar)
on a 40px grid. A tile is near-uniform when its standard deviation is under 2.
An empty black fill is a near-uniform tile whose mean is under 4: the night
sky in the photograph is darker than the towers but sits well above that.
The check fails when such a tile shares a border with a neighbor whose mean
differs by more than 8, and that border stays straight for 3 or more tiles.
That is the black rectangle from the rejected 3440 view. The skyline's own
night does not trip it.

Also reports a copied or mirrored skyline, and a comb of vertical stripes.
A block of the skyline that matches another block, or its own mirror, is
the repeated tower from the rejected plate. A run of thin bright columns
is the stripe artifact.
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

TILE = 40
FLAT_STD = 2.0
FLAT_MEAN = 4.0
STEP = 8.0
SEAM_LIMIT = 4.0
COPY_LIMIT = 0.92
MIRROR_LIMIT = 0.90
STRIPE_LIMIT = 40


def _grab(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    subprocess.run(
        ["import", "-window", "root", str(path)],
        check=False, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def _stage_rect() -> str:
    return """JSON.stringify((() => {
      const node = document.querySelector('.scene-root');
      const rect = node.getBoundingClientRect();
      const seam = rect.top + (window.KTScene ? KTScene.ty : 0);
      return {
        left: rect.left, top: rect.top, width: rect.width, height: rect.height,
        seam: seam
      };
    })())"""


def _skyline(lum: np.ndarray) -> np.ndarray:
    spread = lum.std(axis=1)
    active = np.where(spread > 5)[0]
    start = int(active[0]) if len(active) else 0
    end = min(lum.shape[0], start + int(lum.shape[0] * 0.45))
    return lum[start:end]


def _repeats(lum: np.ndarray) -> dict:
    """Column-block autocorrelation, including a flipped copy of each block."""
    band = _skyline(lum)
    height, width = band.shape
    if width < 80 or height < 16:
        return {"copy": 0.0, "mirror": 0.0, "stripes": 0, "ok": True}
    window = max(40, width // 28)
    step = max(6, window // 5)
    energy = band.std(axis=0)
    best_copy = 0.0
    best_mirror = 0.0
    for x in range(0, width - window, step):
        if float(energy[x:x + window].mean()) < 8:
            continue
        block = band[:, x:x + window]
        centered = block - block.mean()
        norm = float(np.sqrt((centered * centered).sum())) + 1e-6
        stop = min(width - window, x + window * 6)
        for other in range(x + window, stop, step):
            if float(energy[other:other + window].mean()) < 8:
                continue
            nxt = band[:, other:other + window]
            if abs(float(block.mean() - nxt.mean())) > 8:
                continue
            if float(np.abs(block - nxt).mean()) <= 4:
                nxt_c = nxt - nxt.mean()
                corr = float((centered * nxt_c).sum() / (norm * (np.sqrt((nxt_c * nxt_c).sum()) + 1e-6)))
                best_copy = max(best_copy, corr)
            flipped = nxt[:, ::-1]
            if float(np.abs(block - flipped).mean()) <= 4:
                flip_c = flipped - flipped.mean()
                corr = float((centered * flip_c).sum() / (norm * (np.sqrt((flip_c * flip_c).sum()) + 1e-6)))
                best_mirror = max(best_mirror, corr)
    peaks = band.max(axis=0)
    lines: list[int] = []
    for i in range(4, len(peaks) - 4):
        if peaks[i] > 36 and peaks[i] > peaks[i - 4] + 10 and peaks[i] > peaks[i + 4] + 10:
            if not lines or i - lines[-1] > 8:
                lines.append(i)
    stripes = 0
    for index, start in enumerate(lines):
        stop = int(np.searchsorted(np.array(lines), start + 360))
        stripes = max(stripes, stop - index)
    ok = best_copy <= COPY_LIMIT and best_mirror <= MIRROR_LIMIT and stripes <= STRIPE_LIMIT
    return {
        "copy": round(best_copy, 3),
        "mirror": round(best_mirror, 3),
        "stripes": int(stripes),
        "ok": ok,
    }


def analyze(image: Image.Image, rect: dict) -> dict:
    pixels = np.asarray(image.convert("RGB")).astype(np.float32)
    x0 = max(0, int(round(rect["left"])))
    y0 = max(0, int(round(rect["top"])))
    x1 = min(pixels.shape[1], int(round(rect["left"] + rect["width"])))
    y1 = min(pixels.shape[0], int(round(rect["top"] + rect["height"])))
    crop = pixels[y0:y1, x0:x1]
    height, width = crop.shape[:2]
    rows, cols = height // TILE, width // TILE
    std = np.zeros((rows, cols))
    mean = np.zeros((rows, cols))
    for y in range(rows):
        for x in range(cols):
            tile = crop[y * TILE:(y + 1) * TILE, x * TILE:(x + 1) * TILE]
            std[y, x] = tile.std()
            mean[y, x] = tile.mean()
    flat = (std < FLAT_STD) & (mean < FLAT_MEAN)
    edges = []
    for x in range(cols - 1):
        flag = (flat[:, x] | flat[:, x + 1]) & (np.abs(mean[:, x] - mean[:, x + 1]) > STEP)
        run = 0
        for i, on in enumerate(flag):
            run = run + 1 if on else 0
            if run == 3:
                edges.append({"dir": "vertical", "x": int(x * TILE), "y": int((i - 2) * TILE)})
                run = 0
    for y in range(rows - 1):
        flag = (flat[y] | flat[y + 1]) & (np.abs(mean[y] - mean[y + 1]) > STEP)
        run = 0
        for i, on in enumerate(flag):
            run = run + 1 if on else 0
            if run == 3:
                edges.append({"dir": "horizontal", "y": int(y * TILE), "x": int((i - 2) * TILE)})
                run = 0

    lum = crop.mean(axis=2)
    repeats = _repeats(lum)
    seam_y = int(round(rect.get("seam", y0))) - y0
    seam_y = min(max(seam_y, 1), height - 2)
    steps = []
    for d in range(-1, 2):
        a = seam_y + d
        b = a - 1
        if b < 0 or a >= height:
            continue
        steps.append(abs(float(lum[a].mean() - lum[b].mean())))
    seam_step = round(max(steps), 3) if steps else None
    return {
        "stage": [x0, y0, x1 - x0, y1 - y0],
        "tiles": int(rows * cols),
        "flat": int(flat.sum()),
        "edges": edges,
        "repeats": repeats,
        "seamStep": seam_step,
    }


def _run(size: str, out: Path, fullscreen: bool) -> int:
    import webview
    from kings_tower.paths import resolve_home
    from kings_tower.window import DeskApi, _prefer_webkit_gpu

    width, height = (int(part) for part in size.lower().split("x"))
    home, kind = resolve_home(None)
    _prefer_webkit_gpu()
    api = DeskApi(home, kind, True)
    window = webview.create_window(
        "Kings Tower", (ROOT / "web" / "index.html").as_uri(), js_api=api,
        width=width, height=height, x=0, y=0,
        background_color="#07080C", text_select=False,
    )
    report: dict = {"size": size, "fullscreen": fullscreen}

    def go() -> None:
        for _ in range(80):
            try:
                ready = window.evaluate_js("window.KT && window.KT.booted")
            except Exception:
                ready = False
            if ready in (True, "true", "True"):
                break
            time.sleep(0.25)
        if fullscreen and hasattr(window, "toggle_fullscreen"):
            window.toggle_fullscreen()
            time.sleep(0.6)
        window.evaluate_js("KT.show('dashboard'); KT.resetView();")
        for _ in range(40):
            raw = window.evaluate_js(
                "(window.KT && KT.quotes && KT.quotes.candles && KT.quotes.candles.length) || 0"
            )
            try:
                if int(raw) > 10:
                    break
            except (TypeError, ValueError):
                pass
            time.sleep(0.25)
        window.evaluate_js("KT.paintRight()")
        time.sleep(0.4)
        raw = window.evaluate_js(_stage_rect())
        rect = json.loads(raw) if isinstance(raw, str) else {}
        candles = window.evaluate_js(
            "(window.KT && KT.quotes && KT.quotes.candles && KT.quotes.candles.length) || 0"
        )
        label = size + ("-full" if fullscreen else "")
        shot = out / f"city-{label}.png"
        _grab(shot)
        time.sleep(0.2)
        image = Image.open(shot)
        found = analyze(image, rect)
        found["candles"] = int(candles or 0)
        found["image"] = [image.size[0], image.size[1]]
        report.update(found)
        window.destroy()

    webview.start(go, gui="gtk")
    print(json.dumps(report), flush=True)
    failed = bool(report.get("edges")) or not (report.get("repeats") or {}).get("ok", False) or (
        report.get("seamStep") is not None and report["seamStep"] > SEAM_LIMIT
    )
    if report.get("stage", [0, 0, 0, 0])[2] < 100:
        failed = True
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    fullscreen = False
    if "--fullscreen" in args:
        fullscreen = True
        args.remove("--fullscreen")
    if len(args) != 2:
        print("usage: check_city_stage.py WIDTHxHEIGHT OUTDIR [--fullscreen]", file=sys.stderr)
        return 2
    return _run(args[0], Path(args[1]), fullscreen)


if __name__ == "__main__":
    raise SystemExit(main())
