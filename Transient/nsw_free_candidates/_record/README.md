# Redrawn rear views of 20 not-kept creatures, 2026-12-04 (item RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES)

- `nsw.py`: the writer named by each `art install` (`gen`: an image-model edit from [south, east] with the per-creature
  pose note in `extras.json`; `fit`: crop, scale to the south's height, seat on the south's feet row, and keep the first
  scale that `facing_scale_lint.truth` passes). Rounds that differ from `extras.json` (Harrok r2, Knocker r2,
  Dessicated_RSW_TaozinGrub r3, GutkurrVariant r2, WoolamanderYoung r4: a one-tail edit of its r2 drawing, mirrored)
  answer the blind judges' refusals in `judge/verdict_*.md`.
- `judge/`: the packets and verdicts of four fresh blind Opus judges (a, b; c re-judged the four repairs; d the last
  Woolamander). Each installed picture's final PASS is its delegated KEEP record in
  `infrastructure/state/delegated/2026-12-04/*__nsw_redraw.json` (`write_keeps.py`).
- `install_plan.tsv`: def, mod folder, texture path and candidate of each of the 20 installs.
