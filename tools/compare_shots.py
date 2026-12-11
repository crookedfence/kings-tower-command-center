"""Place verification shots beside the approved refs.

The window is 1366x768. The stage starts under the 64px header, right of the
168px sidebar, and stops above the 92px footer. The room plate is the 1280x720
art letterboxed inside that stage.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

SIDE, TOP, BOTTOM, RIGHT = 168, 64, 92, 360
ART_W, ART_H = 1280, 720


def _refs() -> Path | None:
    env = os.environ.get("KINGS_TOWER_REFS")
    candidates = [Path(env)] if env else []
    candidates.append(Path("/cursor/stores/bot/kings-tower-refs"))
    for path in candidates:
        if path.is_dir():
            return path
    return None


def _window(shot: Image.Image) -> tuple[int, int]:
    if shot.width >= 1800:
        return 1920, 1080
    return 1366, 768


def _stage(shot: Image.Image, right: int) -> Image.Image:
    win_w, win_h = _window(shot)
    scale = min(shot.width / win_w, shot.height / win_h)
    x0 = int(SIDE * scale)
    y0 = int(TOP * scale)
    x1 = int((win_w - right) * scale)
    y1 = int((win_h - BOTTOM) * scale)
    return shot.crop((x0, y0, max(x0 + 2, x1), max(y0 + 2, y1)))


def _pair(left: Image.Image, right: Image.Image, dest: Path) -> None:
    height = 720
    lw = int(left.width * height / left.height)
    rw = int(right.width * height / right.height)
    canvas = Image.new("RGB", (lw + rw + 12, height), (8, 8, 8))
    canvas.paste(left.convert("RGB").resize((lw, height), Image.Resampling.LANCZOS), (0, 0))
    canvas.paste(right.convert("RGB").resize((rw, height), Image.Resampling.LANCZOS), (lw + 12, 0))
    dest.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(dest)


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    if len(args) != 2:
        print("usage: compare_shots.py SHOTS_DIR OUT_DIR", file=sys.stderr)
        return 2
    shots = Path(args[0])
    out = Path(args[1])
    refs = _refs()
    if refs is None:
        print("No refs folder. Set KINGS_TOWER_REFS.", file=sys.stderr)
        return 1
    required = ["01-city.png", "07-hover.png", "03-waiting.png", "04-in-trade.png", "05-target.png", "06-back.png", "08-idle.png"]
    missing = [name for name in required if not (shots / name).is_file() or (shots / name).stat().st_size < 1000]
    if missing:
        print("missing shots: " + ", ".join(missing), file=sys.stderr)
        return 1
    city = Image.open(shots / "01-city.png")
    hover = Image.open(shots / "07-hover.png")
    room = Image.open(shots / "04-in-trade.png")
    scene = Image.open(refs / "kt-scene-base.jpg")
    screens = Image.open(refs / "kt-room-the-call-screens.jpg")
    _pair(scene, _stage(city, right=RIGHT), out / "compare-city.png")
    _pair(screens, _stage(room, right=0), out / "compare-room.png")
    _pair(_stage(city, right=RIGHT), _stage(hover, right=RIGHT), out / "compare-hover.png")
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
