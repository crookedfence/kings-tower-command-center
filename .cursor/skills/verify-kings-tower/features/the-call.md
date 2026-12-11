# The Call room

Choosing The Call zooms the city, fades into the room, and puts the plan on the six monitors. Back returns to the city.

## Sub-features

- `room-enter` plays the zoom, then the room.
- `room-waiting` shows STATUS: WAITING FOR OPEN.
- `room-trade` shows STATUS: IN TRADE (SIM).
- `room-target` shows STATUS: TARGET HIT.
- `room-back` returns to the unzoomed city.

## How to get to it (user POV)

- On the city, click the tower labeled The Call.
- Read the six monitors.
- Choose Back.

## Driving it with the shot tour

Preconditions:

- The city shot already exists for this run.
- The Call is not marked coming soon in the demo book.

- **Enter.** `KT.select('the_call')` starts the 500ms zoom. `02-transition.png` is the midpoint. The room then fades in.
- **Waiting.** `KTRoom.preview('waiting')` then `03-waiting.png`. The signal monitor reads WAITING FOR OPEN. The other five monitors still show P&L, NQ, record, the plan, and the chart.
- **In trade.** `KTRoom.preview('trade')` then `04-in-trade.png`. The status line reads IN TRADE (SIM).
- **Target.** `KTRoom.preview('target')` then `05-target.png`. The status line reads TARGET HIT.
- **Back.** `KT.resetView()` then `06-back.png`. The city is back, unzoomed, and the room is gone.
- **Proof.** `tools/compare_shots.py` writes `compare-room.png` beside `kt-room-the-call-screens.jpg`. Screens sit inside the bezels. The chart shows both overnight lines.

## Gotchas

- `preview` only changes the signal line. It is the same board the engine fills. Do not treat a different failure (a missing plate) as a signal bug.
- If the live tape has left the overnight band, the chart keeps the plan's candles so price is not pinned under the low. Say so. Do not call that a pass if the lines themselves are clipped.
- Back must call `resetView`. Hiding the room with CSS leaves the camera zoomed, and `06-back.png` will show it.
