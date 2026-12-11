"""Upscale the city, room, and glow plates with Real-ESRGAN x4plus.

The 4x image is resized with Lanczos to 1.5x, 2x, and 3x (1920, 2560, and
3840 on a 1280-wide plate). The downscale takes the edge halos off the
4x pass. Text is not drawn into these files.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "web" / "art"
SCALES = (1920 / 1280, 2560 / 1280, 3840 / 1280)


def _upscaler():
    os.environ.setdefault("LD_LIBRARY_PATH", "/tmp/omp/usr/lib/x86_64-linux-gnu")
    from realesrgan_ncnn_py import Realesrgan

    return Realesrgan(gpuid=0, model=4, tilesize=256)


def _variants(source: Path, stem: str, up) -> None:
    image = Image.open(source).convert("RGB")
    big = up.process_pil(image)
    width, height = image.size
    for factor, tag in ((1.5, "1920"), (2.0, "2560"), (3.0, "3840")):
        size = (round(width * factor), round(height * factor))
        frame = big.resize(size, Image.Resampling.LANCZOS)
        dest = ART / f"{stem}-{tag}.webp"
        frame.save(dest, "WEBP", quality=92, method=6)
        print(dest.name, frame.size, flush=True)


def main() -> int:
    up = _upscaler()
    jobs = [
        (ART / "kt-scene-1x.jpg", "city"),
        (ART / "kt-room-the-call.jpg", "room"),
    ]
    for path in sorted(ART.glob("glow-*.png")):
        jobs.append((path, path.stem))
    for source, stem in jobs:
        print("upscaling", source.name, flush=True)
        _variants(source, stem, up)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
