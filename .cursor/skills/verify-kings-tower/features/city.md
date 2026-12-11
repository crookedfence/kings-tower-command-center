# City

The city is the painted scene with the header clock and the tower hit targets.

## Sub-features

- `city-rest` shows the scene, the header, and the footer.
- `city-hover` lights The Call's glow and shows its tip.
- `city-nav` opens Journal from the sidebar and can return.

## How to get to it (user POV)

- Open Kings Tower. The dashboard is the city.
- Move the pointer onto The Call.
- Choose Journal in the sidebar, then Dashboard.

## Driving it with the shot tour

Preconditions:

- `--demo --check` is healthy.
- No other Kings Tower window is on this display.

- **Rest.** The tour grabs `01-city.png` after `KT.show('dashboard')`. The header shows a clock and a session, and the scene is the dark city.
- **Hover.** The tour calls `KTScene._setHover('the_call', …)` and grabs `07-hover.png`. The Call's glow is on, and a tip names the bot. The city underneath has not changed.
- **Journal.** The tour calls `KT.show('journal')` and grabs `06-journal.png`. The journal table replaces the scene.

## Gotchas

- A hover that only sets a CSS class and skips `_setHover` does not count. The glow image has to be visible.
- The 1x plate is the resting image. A shot of the 2x plate means the camera was left zoomed.
- Journal is not proof that Back from the room works. That is `06-back.png`.
