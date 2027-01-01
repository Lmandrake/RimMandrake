# Boundary for the way in to an asteroid, from the whole planet to the ground

Code: `src/RimMandrake/BiomesShell/Source/RM_WorldZoomKernel.cs` (how much is seen at each distance, with no game type), `RM_WorldZoom.cs` beside it (the game side),
`RM_WorldAsteroids.cs` (the rock itself, `look.md`).
Selftest: `python3 src/RimMandrake/BiomesShell/selftest_asteroid_zoom.py`.
Live proof: `python3 src/RimMandrake/BiomesShell/prove_asteroid_zoom_live.py` (a game with pictures, held by the caller).
The other heights of the zoom: `design/specs/2026-12-30-world-map-settlements/boundary.md`.

## What a person sees

- Scrolling in, an asteroid grows with each step until it is a large rock with craters that one can count. All the way there it can be clicked, whichever layer is
  chosen. Only then, in the last two steps of the wheel before the camera would go through it, it fades and the ground behind it is there. Scrolling out brings it back at
  the same place. One under the mouse keeps its place on the screen, so it grows there and does not slide away.

The user, 2026-12-31: "When he tried to zoom in on the asteroids, they vanished before he could really see them clearly. He should be able to zoom in enough to see
them well and select them, THEN they should vanish if he scrolls further in still."

## How it works

- The cause of what the user saw: the wheel chooses the ground at the height 1100, where a rock is 20 pixels, and the game hides whatever stands in the orbit as soon as the
  ground is chosen. Ours were then faint marks of at most 20 pixels that no click found. The fade by the distance, which began at 40 units, was never reached.
- Now `RM_WorldZoomKernel.Space(depth)` alone says how much of a thing in orbit shows: whole from 52 units off and farther, gone at 30. Over an asteroid that is the camera
  heights 182 and 160: the game opens the planet at 160, and nothing hides the ground there. The picture, the click, the brackets and the light under the mouse all hang on that number and never on the chosen layer. The same holds
  for a wreck, a platform or another place in orbit that keeps the icon of the game: its icon grows to three times its size.
- `RM_WorldZoom` turns the planet a little at each step, so that the thing under the mouse keeps its place on the screen and stays whole on it. A move of the mouse, a drag
  or a key lets it go.
- What is chosen in orbit stays chosen where the wheel changes the layer. A click finds an asteroid before the settlement behind it; the next click finds the settlement.
- While a target or a way is picked with the ground chosen, everything in orbit is faint and lets the mouse through to the ground.
  A faint rock over a sea looks like a stain or an island, so an asteroid is then seen beside the globe only. A whole one over the globe is a rock.

## ACCEPTS

- Mod Settings of Baroque Biomes: `worldZoomJoined`, on by default. Off: the game's own change between ground and orbit; a rock still grows and fades by its distance.
- `RM_WorldZoom.Switch(what, value)` by the bridge: `wheel` with steps, `layer` with a name, `where` and `find` with a tile, `place` and `unplace` for a proof.

## DOES NOT SURVIVE

- RimWorld 1.6: no layers of this kind are joined, and the game's own icons stay.
- A rock over a pole with the north held up: no camera holds it at its place on the screen, so the wheel goes to the middle of the screen there.

## PROMISES

- **grows-to-a-rock.** On the way in every asteroid grows to a fifth of the height of the screen or more while it is still whole.
- **clicked-on-its-stone.** The click and the brackets take the width of the rock as it is turned, not the square that it is drawn on.
- **no-hole-in-the-stone.** No light from behind comes through the rock where a ridge stands before farther ground.
- **goes-only-after.** It fades only after that, in one to three steps of the wheel, and is gone 30 units before the camera reaches it.
- **found-while-seen.** Wherever it is seen the game finds it under the mouse, and where it is not seen it does not.
- **one-strength.** The picture, the click, the brackets and the light under the mouse hang on one number, whichever layer is chosen.
- **stays-under-the-mouse.** One under the mouse keeps its place on the screen while the wheel turns, in and out again.
- **stays-chosen.** A chosen one stays chosen where the wheel changes the layer.
- **the-ground-keeps-its-picks.** While a target or a way is picked on the ground nothing in orbit takes the mouse, and the orbit of another planet is left alone.
- **the-wheel-holds-it.** The wheel takes hold of what is under the mouse, lets go for a drag, a key or a move of the mouse, and takes nothing while the mouse is outside the window.
- Live, the way in: **grows-to-a-rock**, **goes-only-after**, **found-while-seen**, **stays-under-the-mouse**, **stays-chosen**, **comes-back** (the same size, strength and place
  at the same height on the way out), **clicked-on-its-stone** (measured on pictures), **click** and **double-click**: for an asteroid of the line, one over the day side, one over the night side, and a platform.

## READ IN THE GAME

2026-12-31, Steve4, `ASHKARR_KILN_SMALL_2026-12-31`, 1920x1080. Before: an asteroid was not clickable below the height 1066 and was at most 16 pixels, half its width, while it
was. Now half the width of the stone is 150 to 220 pixels at the last whole step, every step finds it, and every row of the proof passes for all seven walks. Pictures:
`D:\ClaudeWork\art\asteroid_zoom_2026-12-31`.
