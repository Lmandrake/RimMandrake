# Polish beside design/specs/2026-11-24-play-vs-step/boundary.md

- src/RimMandrake/Utils/scene_compare.py: 255 `render()` divides `s["ticks"] / s["wall_s"]` when `wall_s` is set; an arm whose `ticks` is None (no `tick_from`) raises TypeError instead of printing an empty cell.
- src/RimMandrake/Utils/scene_compare.py: 1 the docstring names `bridge-v2/boundary.md` §PLAY AGAINST STEP; the page is `design/specs/2026-11-24-play-vs-step/boundary.md`.
