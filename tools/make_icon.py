"""Draw the Kings Tower menu icon. Standard library only."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path


def _chunk(tag: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def write_png(path: Path, rows: list[list[tuple[int, int, int]]]) -> None:
    height = len(rows)
    width = len(rows[0])
    raw = b"".join(b"\x00" + bytes(channel for pixel in row for channel in pixel) for row in rows)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    png = b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", ihdr) + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")
    path.write_bytes(png)


def _circle(cx, cy, r, x, y) -> bool:
    return (x - cx) ** 2 + (y - cy) ** 2 <= r ** 2


def draw(size: int = 256) -> list[list[tuple[int, int, int]]]:
    sky = (18, 22, 46)
    moon = (236, 234, 214)
    hill = (36, 44, 40)
    stone = (150, 138, 120)
    dark = (96, 86, 74)
    roof = (120, 48, 42)
    gold = (240, 196, 96)
    beam = (255, 220, 140)
    window = (255, 176, 72)
    rows = []
    for y in range(size):
        row = []
        for x in range(size):
            color = sky
            if _circle(188, 52, 22, x, y):
                color = moon
            if y > 168:
                color = hill
            if y > 188:
                color = (28, 34, 32)
            # curtain wall
            if 78 <= x <= 176 and 112 <= y <= 176:
                color = stone
            if 78 <= x <= 176 and 112 <= y <= 126 and ((x // 10) % 2 == 0):
                color = dark
            # keep
            if 108 <= x <= 148 and 96 <= y <= 150:
                color = (168, 154, 136)
            if 100 <= x <= 156 and 88 <= y <= 100:
                color = roof
            # The Call, the tall tower on the right
            if 168 <= x <= 214 and 64 <= y <= 188:
                color = (186, 160, 122)
            if 160 <= x <= 222 and 56 <= y <= 70 and ((x // 8) % 2 == 0):
                color = dark
            if 184 <= x <= 198 and 20 <= y <= 64:
                color = beam if (y // 6) % 2 == 0 else gold
            if _circle(191, 58, 8, x, y):
                color = gold
            if 178 <= x <= 188 and 100 <= y <= 118:
                color = window
            if 178 <= x <= 188 and 132 <= y <= 150:
                color = window
            if 196 <= x <= 206 and 116 <= y <= 134:
                color = window
            row.append(color)
        rows.append(row)
    return rows


def main() -> None:
    root = Path(__file__).resolve().parent.parent
    dest = root / "assets" / "kings-tower.png"
    dest.parent.mkdir(parents=True, exist_ok=True)
    write_png(dest, draw())
    print(dest)


if __name__ == "__main__":
    main()
