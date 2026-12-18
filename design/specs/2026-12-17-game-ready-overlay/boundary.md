# Boundary for `game_ready.py` and `capture_overlay.py`

Code: `src/RimMandrake/Utils/game_ready.py` and `src/RimMandrake/Utils/capture_overlay.py`.
Selftest: `python3 src/RimMandrake/Utils/selftest_game_ready_overlay.py`.

## Accepts

`game_ready.py debug` or `load <saveName>` drives a bridge given as a `call(tool, params)` callable (the live bridge in `main`). `capture_overlay.py` takes a screenshot PNG and a `jawa/screen_cells` reading (file path or JSON string) whose schema is `{success, screen{w,h}, cellPx, origin{x,z,sx,sy}, view{minX,minZ,maxX,maxZ}, things[{id,def,x,z,sx,sy}]}`; origin is the top-left-based screen pixel of the bottom-left corner of cell (x,z).

## Does not survive

A game that reads Playing right after `go_to_main_menu` is waited on only until Entry or 120 s. `game_ready.py` never saves the game it leaves. The mod-mismatch hint is a text match on the refusal, so a refusal worded without those words gets no hint. Label text is drawn in the default bitmap font and can overlap in dense scenes. `jawa/screen_cells` itself is not tested here.

## Promises

- **debug leaves a playing game.** From Playing, Entry, or a state that is neither, `debug` ends Playing, calling `go_to_main_menu` only from Playing, and prints one JSON line with `ok`, `from_state`, `steps`, `seconds`.
- **debug fails fast with the last state.** A menu that never arrives, or a map that never loads, exits 1 with one `FAIL:` line that names the step and the last state seen.
- **load passes ignore flag.** `load` sends `ignoreModCompatibility` only when `--ignore-mod-compat` is given.
- **load hints on mod refusal.** A refusal that mentions mods together with missing, compat, mismatch, not loaded or version adds the `--ignore-mod-compat` hint; other refusals do not.
- **overlay grid on predicted pixels.** Grid lines fall on the columns and rows predicted from origin, cellPx and view, heavier every `--every` cells.
- **overlay draws things.** Pixels near each thing's point differ from the background.
- **overlay counts offscreen.** Things outside the image are counted in `things_offscreen` and not drawn.
- **overlay scales.** A screenshot of other size than `screen` has coordinates scaled by the ratio, and `scale` reports it.
- **overlay keeps input.** The input PNG is byte-identical afterwards and the output is a new file.
