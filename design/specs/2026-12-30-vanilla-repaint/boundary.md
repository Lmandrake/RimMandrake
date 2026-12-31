# BOUNDARY: the base game's own pictures go out as guide sheets and come back painted, judged and in their own places, Design Version 0.1.0

Line: `RIMMANDRAKE_FILL_THE_CODEX_ART_QUEUE_BEFORE_ITS_REFILL`, written 2026-12-30. The user, that day: "We will absolutely be repainting all of
vanilla for our total conversion".

Code: `src/RimMandrake/Utils/repaint/vanilla_repaint.py`. Tests: `src/RimMandrake/Utils/repaint/selftest_vanilla_repaint.py`, each `t_` function
one promise by name. No test asks a live model or draws.

## ACCEPTS

- The defs of the installed game and the extracted pictures of `vanilla_art.py` (through `Utils/clothes/census.py`).
- `<work>/extra.json`, optional: pictures of ours that still show a donor's drawing, in the form of `<work>/census.json`.
- The queue folder of the art pipeline (`ARTPIPE_STATE_DIR`). Each sheet is filed through `fill_queue.py`.
- The work folder is `RM_REPAINT_WORK`, else `vanilla_repaint` under the data root of the project.

## PROMISES

- **a-family-never-splits.** All sides and stack sizes of one thing stand on one sheet, at most six pictures, so that one hand paints them at
  once. Only a thing with more than six pictures comes on several sheets, each alone. Small signs come twelve to a sheet.
- **a-painting-comes-back-in-its-own-place.** Each painting lies on the canvas of the game's own picture, its subject where the game's subject
  lies, up to sixteen times as fine.
- **a-missing-painting-is-none.** An empty place on the sheet is never filled with its neighbour.
- **the-mask-covers-the-old-line.** The tint mask is the game's own, grown into the place of its black outline, because the painting has the
  material there.
- **only-the-refused-thing-is-drawn-again.** The new order names it alone and carries the judge's words. What passed stays.
- **rounds-end.** A thing is drawn as often as `testing.art_eval.regen_rounds_before_escalate` says; then it stays REDO in the book.
- **a-no-of-the-image-service-stands.** A sheet that the image service refused for its safety rules is marked REFUSED. No program orders it
  again, in these words or others.
- **no-verdict-is-no-pass.** A judge that fails or leaves out a thing gives no verdict; the next call asks again.
- **what-is-kept-is-never-ordered.** A path that a mod of ours ships, doors, walls and all that joins, clothes and living beasts are left out.
- **an-unknown-name-is-said.** An order for a name that is not in the list stops with that name.

## RETURNS

- `<work>/passed/<the game's texture path>.png`, with the game's mask beside it, and `<work>/book.json` with every sheet, verdict and judge.
- Nothing is installed. Which mod ships these pictures, and when, is not decided here.

## NOT PROMISED

- That the painter keeps every outline. A painting of another shape keeps its own shape inside the old place, and the judge looks.
- Thin see-through things (stubble, ash, an oil stain, thin ice): the painter makes them solid, and the judge has refused them three times.
