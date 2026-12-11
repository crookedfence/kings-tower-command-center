# Step 18f

The copied skyline is gone. The desktop city is the original 3840×2160 photograph again, centered, with a soft dark haze past its edges. The HQ and the five slot towers are the same pixels, in the same places, so the hit areas did not move.

## The city

A single generated ultrawide was not available. The image tool only makes up to 16:9, and stitching or stretching a generated plate would have repeated the copies from step 18e. The fallback in the request is what shipped.

`scripts/extend_city_plate.py` places `web/art/city-3840.webp` in the middle of a 5520×3660 plate (1840×1220 in the 1280-wide art space). Everything outside that photograph is a gradient taken from the photograph's own sky and floor, darkened toward the corners, and the photograph's edges are feathered into it. No columns are copied, mirrored, or given a drawn spire.

At 3440×1440 the stage is the original picture across the middle, and the far left and right are that haze. Towers the original art already cropped at its own top are still cropped there. At 1920×1080 and 1100×650 the extra height is the same haze above the picture, so the skyline sits under open sky. There is no hard band where the picture ends. The stage check measured that seam at 0.006, 0.0, and 0.0 on the three live windows.

`scripts/check_city_stage.py` still rejects a flat black rectangle with a straight edge. It also rejects a skyline block that matches another block, or the mirror of one. The limit is 0.92 for a copy and 0.90 for a mirror, plus a comb of more than 40 thin bright lines in 360px. The rejected step 18e plate scores 0.976 copy and 0.921 mirror, so it fails. The live windows score:

| Window | Copy | Mirror | Stripes | Hard edges |
|---|---:|---:|---:|---|
| 3440×1440 | 0.597 | 0.576 | 26 | none |
| 1920×1080 | 0.000 | 0.542 | 23 | none |
| 1100×650 | 0.000 | 0.000 | 31 | none |

## 9:20

The Signal Scanner line is "Next plan at 9:20 AM ET." The morning plan in the scheduler, the bots, the desk, the room, and the vendor lock text are 9:20 as well. The seed record's "plan locked by 9:25" notes now say 9:20. Minute bars timestamped 09:25:00, and prices such as 279.25, are market data and were left alone.

## Kept from 18e and 18d

- Size is capped at 2 MNQ. `sizing()` and `suggest_size()` never return 3.
- `TIME_EXIT_MIN` is 720. An open trade closes on the 11:59 ET bar.
- The Nov 11–Dec 7 regrade is unchanged: +$2,782 on the 16 replayed trades, +$1,936 across all 19 days. The pre-cap2 backup is still in the seed folder.
- Maximize and resize still fill the window on a dark background. `python -m kings_tower.doctor` still reports each quote source without printing a secret. Yahoo still backs off on 429 and keeps the last tape.

Nothing in this build places a trade.

## Install

```bash
cd ~
rm -rf kings-tower
unzip -o kings-tower.zip
cd kings-tower
./install.sh
```

The archive is one `kings-tower/` folder. It has no `.env`, `.venv`, `.git`, or `node_modules`.

## Shots

- `shots/city-3440.png`, `shots/city-1920.png`, and `shots/city-1100.png` are the live window at those sizes, native resolution.
- `shots/3440-corner-tl.png`, `3440-corner-tr.png`, `3440-corner-bl.png`, `3440-corner-br.png`, and `3440-top-edge.png` are the stage edges at 3440. The 1920 and 1100 sets use the same names.
- The scanner on these windows reads 9:20. The chart says NO DATA because Yahoo returned 429 on this machine and there is no saved tape here.
