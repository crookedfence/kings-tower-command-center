---
name: verify-kings-tower
description: Prove the Kings Tower desktop window. Launch it headless with --demo, capture the city, a tower hover, The Call room in each signal state, and the return to the city, then compare those shots to the refs and run the unit tests. Use before calling a step done.
---

# Verify Kings Tower

The surface is the GTK window. `--demo` uses the saved sample and does not read a `.env`. One display at a time. Do not start a second window on the same `DISPLAY`.

Proof is the pictures and the test run, not a claim that the code looks right. A step is unfinished until this skill has been run on that build and the named files exist.

## Launch

From the repo root, with a display (on this agent, `DISPLAY=:99`):

```bash
scripts/verify.sh verify-out
```

That runs the unit tests, `python -m kings_tower --demo --check`, then:

```bash
python -m kings_tower --demo --size 1366x768 --shots verify-out/shots
```

Ready means `window.KT.booted` is true. The tour then grabs the shots below and closes the window it opened. Teardown is that close. Do not `killall` Python.

## Doctor

Run this first when a shot is blank or the window never appears:

```bash
python -m kings_tower --demo --check
echo "DISPLAY=${DISPLAY:-unset}"
command -v import
```

A useful doctor print names the King's Call folder, says `Demo: yes`, and does not say `Unavailable`. `import` is ImageMagick. If it is missing, the shots will be empty files and the run fails.

## Drive

The tour in `kings_tower/window.py` is the harness. It drives the real window:

| Shot | What the user did |
|---|---|
| `01-city.png` | Dashboard, city at rest |
| `07-hover.png` | Pointer over The Call |
| `02-transition.png` | Click The Call, mid zoom |
| `03-waiting.png` | Room, STATUS: WAITING FOR OPEN |
| `04-in-trade.png` | Room, STATUS: IN TRADE (SIM) |
| `05-target.png` | Room, STATUS: TARGET HIT |
| `06-back.png` | Back on the city |
| `06-journal.png` | Journal page |

Hover and the room previews go through `KTScene._setHover` and `KTRoom.preview`, which are the same functions the pointer and the signal board use. There is no test-only endpoint.

## Evidence

`scripts/verify.sh` writes:

- `verify-out/doctor.txt`
- `verify-out/pytest.txt`
- `verify-out/shots/*.png`
- `verify-out/compare-city.png` (ref scene beside the city crop)
- `verify-out/compare-room.png` (ref room beside the in-trade crop)
- `verify-out/compare-hover.png` (city beside the hover shot)

Refs come from `KINGS_TOWER_REFS`, or `/cursor/stores/bot/kings-tower-refs` when that folder exists. The compare is a side-by-side for a person. It is not a pixel hash. Read both images. Fail the step if a screen sits outside its bezel, the signal line is wrong, the hover glow is missing, or Back did not return to the city.

`--demo` must not open a broker session. Doctor output must not contain a client secret or a refresh token. If it does, stop and redact the file.

## Cleanup

The tour destroys its window. Leave `verify-out/` in place. The packer skips that directory, so proof is not shipped in the zip. Delete the folder only when starting a fresh run.

## Helpers

- `scripts/verify.sh <outdir>` runs the whole proof.
- `python -m kings_tower.pack <zip>` builds the archive the tests require.
- Feature recipes: `features/README.md`.
