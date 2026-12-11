# Kings Tower verification map

Drive the GTK window with `python -m kings_tower --demo --shots <dir>`. One window per display. `--demo` never reads `.env`.

## Baseline

- `python -m kings_tower --demo --check` prints `Demo: yes` and does not say `Unavailable`.
- `DISPLAY` is set. ImageMagick `import` is on `PATH`.
- Do not drive a window this run did not start.

## Features

- [City](city.md) is the resting scene, the tower hover, and the sidebar.
- [The Call room](the-call.md) is the zoom, the three signal states, and Back.
