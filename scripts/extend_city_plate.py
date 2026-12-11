"""Desktop city plate: the original photograph, centered, with haze beyond it.

The approved 3840x2160 picture is the only building art. Extra width and
height are a soft dark vignette sampled from that picture's own sky and
floor. Nothing is tiled, mirrored, stretched, or given a drawn spire.
"""
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

# Art units. The photograph is the 1280x720 hit picture.
PHOTO_W, PHOTO_H = 1280, 720
SIDE = 280
SKY = 460
FLOOR = 40
SCALE = 3  # city-3840.webp is exactly 3x
PAD_X = SIDE
PAD_Y = SKY
PLATE_W = PHOTO_W + SIDE * 2
PLATE_H = SKY + PHOTO_H + FLOOR

ROOT = Path(__file__).resolve().parent.parent
PHOTO = ROOT / "web" / "art" / "city-3840.webp"
OUT = ROOT / "web" / "art" / "kt-scene-city-ext.webp"


def _feather(height: int, width: int, left: int, right: int, top: int, bottom: int) -> np.ndarray:
    alpha = np.ones((height, width), np.float32)
    if left > 1:
        alpha[:, :left] *= np.linspace(0, 1, left)[None, :] ** 1.4
    if right > 1:
        alpha[:, -right:] *= np.linspace(1, 0, right)[None, :] ** 1.4
    if top > 1:
        alpha[:top, :] *= np.linspace(0, 1, top)[:, None] ** 1.2
    if bottom > 1:
        alpha[-bottom:, :] *= np.linspace(1, 0, bottom)[:, None] ** 1.2
    return alpha


def build() -> Image.Image:
    photo = np.asarray(Image.open(PHOTO).convert("RGB")).astype(np.float32)
    if photo.shape[1] != PHOTO_W * SCALE or photo.shape[0] != PHOTO_H * SCALE:
        photo = np.asarray(
            Image.fromarray(photo.astype(np.uint8)).resize(
                (PHOTO_W * SCALE, PHOTO_H * SCALE), Image.Resampling.LANCZOS)
        ).astype(np.float32)
    ph, pw = photo.shape[:2]
    side = SIDE * SCALE
    sky = SKY * SCALE
    floor = FLOOR * SCALE
    canvas_h, canvas_w = sky + ph + floor, side * 2 + pw

    sky_color = np.median(photo[:40].reshape(-1, 3), axis=0)
    floor_color = np.median(photo[-30:].reshape(-1, 3), axis=0)
    gradient = np.linspace(0, 1, canvas_h)[:, None, None]
    field = sky_color * (1 - gradient) + floor_color * gradient
    # Darken toward the top and the far sides so the vignette is haze, not a new picture.
    field = field * np.linspace(0.72, 1.0, canvas_h)[:, None, None]
    side_shade = np.ones(canvas_w, np.float32)
    vignette = min(side, canvas_w // 5)
    side_shade[:vignette] = np.linspace(0.55, 1, vignette)
    side_shade[-vignette:] = np.linspace(1, 0.55, vignette)
    field = field * side_shade[None, :, None]

    plate = np.broadcast_to(field, (canvas_h, canvas_w, 3)).copy()
    alpha = _feather(ph, pw, left=220, right=220, top=420, bottom=140)
    y0, x0 = sky, side
    plate[y0:y0 + ph, x0:x0 + pw] = (
        plate[y0:y0 + ph, x0:x0 + pw] * (1 - alpha[:, :, None])
        + photo * alpha[:, :, None]
    )
    # A last soft blur only on the haze, so the photograph itself stays sharp.
    haze = Image.fromarray(np.clip(np.round(plate), 0, 255).astype(np.uint8))
    blurred = haze.filter(ImageFilter.GaussianBlur(18))
    blurred_px = np.asarray(blurred).astype(np.float32)
    keep = np.zeros((canvas_h, canvas_w), np.float32)
    keep[y0:y0 + ph, x0:x0 + pw] = alpha
    plate = blurred_px * (1 - keep[:, :, None]) + plate * keep[:, :, None]
    return Image.fromarray(np.clip(np.round(plate), 0, 255).astype(np.uint8))


def main() -> None:
    image = build()
    image.save(OUT, quality=82, method=6)
    print(
        f"wrote {OUT.name} {image.size[0]}x{image.size[1]} "
        f"art {PLATE_W}x{PLATE_H} pad {PAD_X},{PAD_Y}"
    )


if __name__ == "__main__":
    main()
