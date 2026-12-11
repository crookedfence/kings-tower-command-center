# Design review

Use this on the Kings Tower window (1366×768, dark glass, gold line). Grade what a person sees. Do not call outside design tools. Each finding is high, medium, or polish, with the screen it is on.

## Hierarchy

- One focal point on the city (HQ) and one inside a room (the signal monitor).
- The header reads as status, the scene as the work, the footer as the day's three beats.
- Nothing fights the tower labels. Gold is the accent, not a second background.
- Squint: the title, the live numbers, and the selected tower still separate.

## Type

- At most three families: Cinzel for the name, a sans for the UI, the room panels in DejaVu/Inter.
- Room type matches the mockup sizes, then the perspective warp scales it. Do not shrink it to fit a guess.
- Numbers that update (price, P&L, record) stay aligned. Use tabular figures where a column ticks.
- Body UI at least 12px. The header clock stays readable at arm's length on a 1366×768 laptop.

## Contrast

- Gold on near-black, green for up, red for down. The same meaning on every screen.
- Body text against the panel clears WCAG AA (4.5:1). Large titles clear 3:1.
- Do not encode state by color alone. The signal line says WAITING, IN TRADE, or TARGET HIT.
- Text is off-white, not pure white, on the black panels.

## Spacing

- An 8px step for chrome (header, sidebar, cards). The painted scene uses the art's own pixels, not a CSS grid.
- Related rows sit closer than separate monitors.
- Screen panels sit 2–3px inside the gold bezel. Content does not spill past the frame.
- The robot covers the game-plan monitor where the plate already does.

## Hover and focus

- Every tower and every sidebar button has a hover state. The tower hover is the static glow, not a live blur.
- Focus is visible on buttons. Do not set `outline: none` without a replacement ring.
- Disabled or "coming soon" towers do not look clickable.
- The pointer is a hand on a hit target and the default arrow elsewhere.

## Motion

- One move per action: the city zoom, then the room fade (about 500ms, then 400ms).
- Hover does not animate a filter. Opacity on the visor, if it returns, is the only loop, and it stays off in low-graphics mode.
- Honor `prefers-reduced-motion`: fade only, no zoom.
- Motion uses opacity and transform. No `transition: all`. Nothing blurs on the Dell's HD 520.

## Performance

- The idle city does not repaint on a timer. Pointer work stays on one animation frame.
- The room overlay redraws when the numbers change, not every frame.
- The unzoomed city uses the 1x plate. The 2x plate is for the zoom.
- A change that adds a per-pixel filter or a second WebGL context fails this check.

## AI slop

Flag these. They do not belong on this desk:

- Purple gradients, glassmorphism on every card, or a 3-column icon grid.
- "Welcome to Kings Tower", "Unlock", "all-in-one", or a hero with two generic buttons.
- Emoji as icons, fake testimonials, or three big vanity numbers.
- A new font, a new accent, or a card stack that the mockup does not have.
- Placeholder copy, lorem ipsum, or a button that says Submit.

The test: would the approved mockup still be the same picture, apart from the live numbers?
