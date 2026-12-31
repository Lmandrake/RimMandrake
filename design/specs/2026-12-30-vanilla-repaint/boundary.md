# BOUNDARY: the base game's own pictures go out as guide sheets and come back painted, judged and in their own places, and ship as the mod Repaint, Design Version 0.2.0

Line: `RIMMANDRAKE_FILL_THE_CODEX_ART_QUEUE_BEFORE_ITS_REFILL`, written 2026-12-30. The user, that day: "We will absolutely be repainting all of
vanilla for our total conversion".

Code: `src/RimMandrake/Utils/repaint/vanilla_repaint.py` (order, cut, judge), `src/RimMandrake/Utils/repaint/repaint_mod.py` (the mod
`src/RimMandrake/Repaint` from what passed) and `src/RimMandrake/Repaint/repaint_live.py` (the proof and the review map in a running game). Tests: `src/RimMandrake/Utils/repaint/selftest_vanilla_repaint.py`, each `t_` function one promise by
name, for all three. No test asks a live model or draws.

The mod: `src/RimMandrake/Repaint` (packageId `mandrake.rm.repaint`), the first part of the big mod Baroque Basics (`src/big_mods.json`). It replaces
the game's pictures at the game's own paths. It is pictures only and has no switch between the old and the new look, so it has no settings screen.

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

- **the-mod-leaves-out-what-may-not-ship.** What the judge of the contact sheet dropped, a picture of another mod (droids and people of films and games
  among them), a door, a path that another mod of ours ships, a thing of which not every picture passed, and what `LEAVE_OUT` in `repaint_mod.py`
  names. Each one is listed with its reason in `infrastructure/state/evidence/2026-12-31-repaint-mod/left_out.txt`.
- **a-painting-out-of-its-place-is-put-right.** What the look in the running game found out of place is corrected at the build, by name, in
  `repaint_mod.py`: `PUT_RIGHT` (the box of the painted part), `ALSO` (a south side that the running game has and the census of its pictures lacks)
  and `TINTED` (a tint mask that the census lacks: the game drops its own mask when ours is a picture of another size).
- **an-expansion-that-is-absent-costs-nothing.** The pictures of an expansion stand in a folder that the game opens only with that expansion.
- **a-stored-picture-fits-the-game.** 128 pixels a cell, 256 to 1024, each edge a power of two (a sign: 128); a mask has the size of its picture; a
  clear point beside the edge has the colour of the edge, so that no dark rim shows; no file is over 50 MB.
- **a-picture-counts-once.** The game reads a folder of pictures from each mod and from its own data and keeps both pictures of one name. One Harmony
  patch in the mod (`src/RimMandrake/Repaint/Source/OnePictureOnce.cs`) keeps one of each. Without it, a meal cannot be drawn at all and a stack
  shows a wrong size. `repaint_live.py prove` asks the running game for the count of each folder; the test plants a doubled folder in that answer.
  The live reading: `infrastructure/state/evidence/2026-12-31-repaint-mod/README.md`.
- **an-old-export-proves-nothing.** `repaint_live.py prove` removes what an earlier run left at a picture's place before it asks the game for that picture, so
  an export that fails reads COULD NOT LOOK.
- **no-board-holds-two-things-in-one-place.** `repaint_live.py stage` puts each repainted thing that can stand on a map on a labelled board of one new
  map, on cells of its own, and takes one picture of each board.
- **the-review-save-stands-at-noon.** `repaint_live.py stage --save NAME` saves the map at its brightest hour, read from the game at 24 hours, with its name signs, and without the
  things that act or change the sky (a hive, a pit, a machine that causes a game condition).

## RETURNS

- `<work>/passed/<the game's texture path>.png`, with the game's mask beside it, and `<work>/book.json` with every sheet, verdict and judge.
- `repaint_mod.py build` writes the mod's `Textures` folders; `repaint_mod.py check` names each fault of the pictures that stand in the mod.
- The pictures of ours that still show a donor's drawing (`extra.json`, cat Donor) are not in Repaint: each belongs in the mod that ships its path.

## NOT PROMISED

- That the painter keeps every outline. A painting of another shape keeps its own shape inside the old place, and the judge looks.
- Thin see-through things (stubble, ash, an oil stain, thin ice): the painter makes them solid, and the judge has refused them three times.
