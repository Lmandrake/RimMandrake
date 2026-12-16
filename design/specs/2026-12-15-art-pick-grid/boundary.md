# BOUNDARY: one picture grid for art picks

Code: `src/RimMandrake/Utils/art/pick_image.py`, `build` and `main`.
Item: `RIMMANDRAKE_BUILD_ART_PICK_GRID_JUDGE_SETTLES_REST_FIRST`.

## WHY

The existing pick-image builder splits a large set into separate pictures. The requested
quick scroll needs one picture of the curated remainder. The art judge settles delegated
choices before the remainder is supplied to the builder.

## ACCEPTS

The existing question, reference and label JSON files. `--grid` selects a single picture
with two decisions across. The Python entry is `build(..., grid=True)`.

## PROMISES

- **one-scroll-grid-keeps-each-decision-and-picture.** Grid mode draws every supplied decision
  exactly once, in reading order, in one picture. Each decision stays together. Pictures
  retain the size and pixels of the ordinary pick-image output, including menu-size copies.
  Text-only decisions stay visible. Test:
  `src/RimMandrake/Utils/art/selftest_pick_image_grid.py::t_one_scroll_grid_keeps_each_decision_and_picture`.
- **ordinary-pick-images-still-split-by-decision.** Without grid mode, the existing width,
  labels, picture tiles and splitting by complete decisions remain. Test:
  `src/RimMandrake/Utils/art/selftest_pick_image_grid.py::t_ordinary_pick_images_still_split_by_decision`.

## DOES NOT SURVIVE

A curation missing art, scale, canon or current rulings remains incomplete. Grid mode
lays out the supplied choices; grid mode makes no art verdict and enacts no decision.
A picture larger than available memory can fail to render. No such failure was measured
for this job. This mode is an occasional manual output, with no periodic regeneration.

## Offline simulation

Yes: fixture pictures test both columns, the final incomplete band, unchanged picture
pixels, CLI delivery and the ordinary paginated output. The resulting picture still
needs visual review before presentation.
