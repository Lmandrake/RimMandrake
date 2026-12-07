# BOUNDARY: the exported-PNG body equality of the flyer body-lock gate, Design Version 0.1.0

Code: `src/RimMandrake/Utils/art/flier_body_stabilize.py` (`_wing_envelopes`, `exported_body_equality`).
Item: `FLYER_TIER_ONE_REBUILD_REDO_ROWS_FIRST`, written 2026-12-06 by work bundle WB-game-flight-20261206-025828.
Tests: `src/RimMandrake/Utils/art/selftest_flier_body_stabilize.py`.

This page covers only the two functions named above. The rest of `flier_body_stabilize.py` (the localisers, the parts
check, the line test, coverage) has no page yet.

`exported_body_equality` re-reads the exported flight frames and compares the plate region's solid pixels with the
master frame, byte for byte. A pixel that a near ("over") wing can paint in that frame is excused and counted.
`_wing_envelopes` gives that set: the near wing bent through its configured pose, dilated 2 px.

The cause of this page: `flyer_cutout.py` `wing_src` (study 3.1 recipe 2) takes a wing from its own layer, and that
layer may lie over `protect`. The envelope subtracted `protect`, so the body under BloodropMoth's near east wing read
CHANGED (2026-12-06: 28439 px changed, 7577 not excused) on frames that are body-locked.

## ACCEPTS (the only inputs this is built for)

- **a-cut-out-facing.** A facing of a `flyer_cutout_sets/<Set>.json` with `protect` and `wings`, each wing with a
  `poly`, `hinge` and poses; a wing or the facing may set `wing_src` (`{"path", "rev", "pad"}`, as `flyer_cutout`
  reads it), and a facing may set `falloff_exclude` (polygons excluded from the falloff distance map, as `flyer_cutout`
  reads it). Its exported frames on one canvas size, at least 2.

## DOES NOT SURVIVE (not promised)

- **a-wing-source-that-moved.** A `wing_src` with `rev` null reads the working tree; a redrawn layer changes the
  envelope the gate uses, not the frames it reads.

## PROMISES

- **a-near-wing-source-is-excused.** For a near wing with `wing_src`, the envelope is the source layer's opaque pixels
  in the wing polygon, `protect` included, bent through each pose. The body under that wing is excused and counted, and
  a body-locked bake reads IDENTICAL.
- **a-body-edit-beside-a-near-wing-is-changed.** The wider envelope hides nothing else: a body edit outside the near
  wing's sweep still reads CHANGED by its exact pixel count.
- **a-near-wing-with-falloff-exclude-is-excused.** For a near wing whose facing sets `falloff_exclude`, `_wing_envelopes`
  excludes those same polygons from its falloff distance map so the body under the wider wing sweep reads IDENTICAL,
  while a body edit outside the sweep still reads CHANGED.
