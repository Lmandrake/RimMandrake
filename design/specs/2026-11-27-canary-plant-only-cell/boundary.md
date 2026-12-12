# BOUNDARY: the vanilla canary's choice of cell, Design Version 0.2.0

Code: `_empty_cell`, `_soft_by_cell` and `_commonest` in `src/RimMandrake/Utils/modcheck/validity.py`, as `canary` in
the same file calls them. Item: `STEVE_LANE_MONITOR_PAUSE_FINDINGS` (findings `STEVE_LANE_CANARY_RED_8A39DE` and
`STEVE_LANE_CANARY_RED_F99275`; in 0.2.0 `STEVE_LANE_CANARY_RED_DD1B7F` and `STEVE_LANE_CANARY_RED_6B6374`). Written
2026-11-27.
0.2.0 (2026-12-11) lets the canary use a cell that holds filth too. A game kept from an ash-fall job carries Ignition's
`Filth_Ash` on the grass of every cell near the anchor, and the 0.1.0 canary went red there on a healthy session. The
0.1.0 bar on filth named no danger: the cleanup destroys Items only, so it leaves filth where it lies, as it leaves
plants. This page covers the choice of cell only, not the rest of the
canary or of validity.py. Each promise has a test of its name in `src/RimMandrake/Utils/modcheck/selftest_canary.py`.
The test `plant_only_cell_when_no_bare_cell` was seen red on the parent of 0.1.0; the tests
`soft_cell_when_ash_lies_on_the_grass` and `red_names_what_filled_the_cells` were seen red on the parent of 0.2.0. The choice keeps no state between calls, so the
page has no LIFE CYCLES.

## ACCEPTS (the only inputs the choice is built for)

- **a-playing-session.** A rimdrive session on a loaded map. `things_at(x, z)` gives the defNames that
  `rimworld/get_cell_info` lists on one cell, and it raises a RuntimeError off the map. `jawa/list_things` with
  `group=Plant` or `group=Filth` and a rect gives each plant's or filth's `def`, `x` and `z`.
- **an-anchor.** An (x, z) on the map. The rings reach 12 cells out.

## DOES NOT SURVIVE (not promised)

- **a-plant-read-cut-short.** A plant or filth read that the limit cuts short can leave a soft cell unrecognised. Then a
  later cell is taken, or the canary is red. This is never wrong, only red where it could be green. The limit is four
  times the cells of the square.
- **pawns.** `get_cell_info` does not list pawns, so a cell with only a pawn on it reads bare. That was true before this
  page, and the cleanup never removes pawns.

## PROMISES (each one is owed a test of the same name)

- **bare-cell-first.** A cell that holds nothing is taken first, in ring order, and then no plant read is made.
- **plant-only-cell-when-no-bare-cell.** When no cell in the rings is bare, the first cell whose things are all plants
  or filth on that cell (a soft cell) is taken, after one plant read and one filth read. The canary's Item-only cleanup
  leaves the plants there.
- **soft-cell-when-ash-lies-on-the-grass.** When every cell holds a plant and filth (grass under ash), the first such
  cell is taken, and the cleanup leaves the plant and the filth there. A filth-only cell is taken when the plant read is
  refused.
- **never-on-a-hard-thing.** A cell that holds anything that is not a plant or filth on that cell (an item, a building,
  rock) is never spawned on or cleaned.
- **no-usable-cell-is-red.** When no cell is bare or soft, or both reads are refused, the canary is red, names
  "no empty, plant- or filth-only cell", and spawns and destroys nothing.
- **red-names-what-filled-the-cells.** That red line counts the commonest defNames on the occupied cells of the rings,
  so the next red names its cause without a live look.
- **plant-read-never-negative.** Near the map's low edge, the plant read's rect starts at 0 or more and keeps the far
  edges of the square.
