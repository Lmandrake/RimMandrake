# One machine, three states, four facings: the method, proved on the tar refinery

Item `RIMMANDRAKE_PROVE_ONE_MACHINE_THREE_STATES_ON_TAR_REFINERY`. Run from 11:32 PM PST 2026-11-29 to 12:30 AM PST
2026-11-30. Nothing is installed: no def, texture or C# changed.

**The matrix for the owner:**
`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261129\pick_redraw\flowworks_tar_refinery_one_machine_three_states.png`.
The rows are pristine, Repaired, Kludged and Wrecked. The columns are south, east, north and west. A vanilla human
stands at the same scale (64 px a cell) in the top-left corner.

**Verdict:** the method works. A judge that drew none of the pictures (Opus) answered YES to "is each state the same
machine?" for all three states. In round 1 it answered MOSTLY to "is each wound in a sensible place in each facing?"
(31 of 35 site-and-facing cells right). After the repairs, three of its four flaws are FIXED. One is NOT FIXED: in
Kludged east, the old drop pipe still stands under the bypass. Codex left that pipe in three rounds, and three is the
cap of the art pipeline.

## His words (about 11:30 PM PST 2026-11-29)

> For desalination and detox works, I see Kludged and Repaired, but I don't see a wrecked version of it to compare, need
> all of them together to evaluate. They really should look like the same machine in different states of destruction &
> strange patched repairs, not totally different machines. I think you should generate these by starting with a pristine
> one, then degrade it to the different levels of "repair" from original->desired level while keeping everything else the
> same. You'll need to figure out how to make the patches/wounds you add rotationally sensible. That's tricky. Same with
> Pumping Station and Tar Refinery. We should do some design work to decide how many cells each of these machines are,
> based on how useful they are. The pump should be VERY powerful compared to a little 1-cell pump. The Tar Refinery should
> almost certainly be around 2x4.

## The method as used

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/`.

1. **The machine is one 3D part map** (`geometry.py`, `PARTS`). There are 15 parts in cells, on a 4 x 2 footprint,
   taken from the Repaired refinery that ships: the black feed tank lying on its side, the finned exchanger, the
   red vessel, the tall column with its ladder and ring platform, the overhead pipe and its drop pipe, the receiver,
   the pump box, the timber frame of small tanks, the chimney, the manifold and the skid.
2. **The wound map is a list of sites on that machine** (`SITES`, also `wound_map.json`). Each site is a part, an arc
   of its surface (a compass direction and a width) and a band of height, or a whole part. Each site has one form per
   state, or none. One place carries the whole story: the Wrecked gash in the column's right flank becomes the
   Kludged crooked plate with a ratchet strap, and the Repaired neat welded patch.
3. **A small renderer** draws each facing with the RimWorld building camera (orthographic, 35 degrees above the
   horizon). It uses surface points and a depth buffer. For each facing it gives (a) a flat-colour **blockout**, and
   (b) for each site, the pixels where that site is the nearest surface. That is the **wound table**: full, partial (at
   an edge) or hidden, and where it sits in the picture.
4. **Pristine** (`draw.py pristine`): one Codex `$imagegen` edit per facing. Image 1 is the blockout, which holds the
   camera, shape and place of each part. Image 2 is the style source: the shipping Repaired picture for the south
   facing, and the accepted pristine south for the other facings. Each painting overlaps its blockout's silhouette by
   0.93 to 0.95.
5. **Each state in each facing** (`draw.py state`): one Codex edit of that facing's pristine picture. The prompt names
   only the wounds that the table lists for that facing, at the table's places.
6. **Paste-back** (`draw.py compose`): the edit is registered to the pristine picture by phase correlation (shifts of
   0 to 3 px). The edit is kept only (a) inside the table's regions, and (b) in changed blobs that touch those regions.
   A change never lands on a part that no listed wound names. So every pixel outside the kept mask is the pristine
   pixel (measured: 0 changed pixels in all 12 pictures).
7. **The check** (`checks.json`): each listed wound changed at least 15% of its region, and nothing outside the kept
   mask changed.

**Why the paste-back is better than the brief's plain edit:** a raw Codex edit drifts everywhere by a mean of 0.9 to
3.5 grey levels, plus 2,000 to 21,000 px of stray changed blobs per picture (`rejected_px` in `checks.json`). One raw
edit (Kludged east, round 1) turned the red vessel green, a part that no wound names. Raw edits alone would give the
same machine almost, never exactly. The paste-back makes it exact, by the same check.

**Facing names:** the names follow RimWorld rotation, which names the texture files. The machine's front turns to face
the rotation, and the camera always looks from the bottom of the screen. So the `_east` texture shows the machine's
LEFT end, and `_west` shows its RIGHT end. The brief's example says that a wound on the east side shows in full "on the
east facing". In texture names, that wound shows in full in **west**, at the right edge of south, and at the left edge
of north, and is hidden in east. The matrix labels say this under each column.

## The wound table (after the overrides)

| state | site | south | east | north | west |
|---|---|---|---|---|---|
| Repaired | column_right_flank | partial (middle, middle height) | hidden | partial (middle, middle height) | full (middle, middle height) |
| Repaired | overhead_pipe | full (right, high) | full (middle, high) | full (left, high) | full (middle, high) |
| Repaired | receiver_back | hidden | partial (left, middle height) | full (left, low) | partial (right, low) |
| Kludged | column_right_flank | partial (middle, middle height) | hidden | partial (middle, middle height) | full (middle, middle height) |
| Kludged | feed_tank | full (left, low) | full (middle, low) | full (right, low) | partial (middle, middle height) |
| Kludged | overhead_pipe | full (right, high) | full (middle, high) | full (left, high) | full (middle, high) |
| Kludged | receiver_back | hidden | partial (left, middle height) | full (left, low) | partial (right, low) |
| Kludged | exchanger | full (left, low) | full (right, low) | full (right, middle height) | partial (left, middle height) |
| Wrecked | column_right_flank | partial (middle, middle height) | hidden | partial (middle, middle height) | full (middle, middle height) |
| Wrecked | feed_tank_front_end | full (left, low) | full (right, low) | hidden | partial (left, middle height) |
| Wrecked | overhead_pipe | full (right, high) | partial (middle, high) | full (left, high) | full (middle, high) |
| Wrecked | receiver_back | hidden | partial (left, middle height) | full (left, low) | partial (right, low) |
| Wrecked | exchanger | full (left, low) | full (right, low) | full (right, middle height) | partial (left, middle height) |
| Wrecked | column_top_soot | full (middle, high) | full (middle, high) | full (middle, high) | full (middle, high) |

The wound forms:
- **Repaired:** a neat welded patch on the column flank, a new pipe section between fresh flanges, and a welded plate
  on the receiver's back.
- **Kludged:** a crooked rust-red plate with a ratchet strap, a different (green, salvaged) feed tank, a bypass of
  mismatched pipe with a hose joint and clamps, corrugated iron wired over the receiver's back, and scrap plates in the
  exchanger frame.
- **Wrecked:** a torn gash, the tank's front end caved in with a tar spill, the overhead span broken off and fallen
  onto the pump box, a hole in the receiver's back, the exchanger fins torn out, and soot on the column top.

Two overrides (in `geometry.py`, `OVERRIDES`) make the table follow the painted pristine north picture where that
picture departs from its blockout:
- **The exchanger in north** has a measured region. The pristine painting put it lower and in full view.
- **The tank's front end in north** is hidden.

## What the judge said

The judge is Opus, called through the art evaluation pipeline's own `call_claude` (`judge_opus.py`), against
`design/RimMandrake/art_judge_brief.md` and the machine template. The pipeline's machine route would hold a machine
that has no in-game capture, so the judge was asked the item's two questions directly. Records: `judge/verdict_round1.json`,
`judge/verdict_round2.json`.

- **Q1, same machine:** Repaired YES, Kludged YES, Wrecked YES. "Only the listed sites differ from pristine."
- **Q2, sensible places:** MOSTLY in round 1, with four flaws:
  - **Kludged north and Wrecked north, exchanger left intact.** FIXED in round 2, with no new drawing. Codex had drawn
    both correctly, but the paste-back cut the change, because the pristine north painting put the exchanger where
    the blockout does not. The fix is the measured override.
  - **Wrecked north, a tar pool on the near side.** FIXED. Codex had caved in the visible back end of the tank, and
    the paste-back kept the pool. The site is now hidden in north.
  - **Kludged east, the old grey drop pipe left beside the bypass.** NOT FIXED after rounds 2 and 3, each with a
    stronger prompt. The cap is reached.
- **Round 2 found one new flaw:** a hairline crack on the tank's back cap in Wrecked north. Narrowing the protection
  border cut most of it. A faint streak a few pixels wide remains, inside the exchanger's grown region.
- **The judge's polish notes:**
  - The ratchet strap is absent in Kludged east.
  - The kludged hoses and the bypass material differ a little between facings.
  - The charred frame barely reads in Wrecked south.
  - All 16 pictures carry 5k to 14k px of alpha 1 to 15 haze that the pristine pictures put there (trim at alpha < 16
    before an install).
  - The pristine north and east paintings have small depth faults against the blockout: the north pump box and
    exchanger sit too far forward, and the east has an extra finned panel.

## What failed

- **The drop pipe in Kludged east:** see the judge's Q2 above.
- **The presence check is blind to a neat repair.** Repaired south (the new pipe section) and Repaired east (the receiver
  weld seam) read MISSING at the 15% / 40-level threshold. Both are present by a zoomed look. A Repaired wound changes
  too few pixels for that threshold, so for the Repaired state the look decides, not the number.
- **A painting can depart from its blockout.** Codex then paints a correct wound outside the table's region, and the
  paste-back cuts it (the north exchanger). The overrides were measured by eye after the judge found the cut. For the
  next machine, check where each part lands on the pristine painting before the states are drawn, and redraw a pristine
  that moves a part.

## What one machine costs

- **Codex `$imagegen` calls:** 19.
  - Pristine: 4, plus 1 redraw of west, whose timber frame came out with fins.
  - States: 12, plus 2 redraws of Kludged east (round 1 turned the red vessel green; rounds 2 and 3 kept the drop pipe).
  - Each call took 59 to 136 s (measured in the call logs). Up to 4 ran at once.
- **Judge calls:** 2 Opus calls: the full set (291 s) and the re-check of the three changed pictures (76 s).
- **Rounds per picture:** 1 for 13 pictures, 2 for pristine west, and 3 for Kludged east (cap reached).
- **Wall time:** about 1 hour for one machine, from the part map to the matrix. Writing the part map and the wound map
  by hand was about 15 minutes of it. The Codex account read 62% left before the first batch and after the last.

## What the other three works need

The method carries over unchanged. Per work:
- **A footprint first:** `RIMMANDRAKE_DESIGN_FOUR_WORKS_FOOTPRINTS_BY_USEFULNESS_WITH_HIM` sets the cells. The pumping
  station must look VERY powerful beside a 1-cell pump.
- **A part map:** about 12 to 16 parts, read off the shipping Repaired picture, and a wound map of about 5 to 6 sites,
  each with its three forms. This is the only hand work: about 15 minutes per machine.
- **Pictures:** 4 pristine and 12 state edits, plus about 3 redraws. That is about 19 Codex calls per machine, so
  about 57 for the three.
- **The pristine check before the states are drawn:** see "What failed", third point.
- **One judge pass and one re-check.**

Before an install, these pictures also need:
- a canvas and drawSize choice. Today each picture is a 1024 canvas at 170 px a cell, about 6 x 6 cells. That is far
  larger than the machine, so crop it to the machine's drawn extent and set `drawSize` and `drawOffset` from that crop;
- the alpha haze trim;
- a switch of the defs from `Graphic_Single` to `Graphic_Multi`.

That is a later item. This run proves the method only.

## Nits

- In the composite of Wrecked north, a faint streak a few pixels wide sits on the tank's left edge, inside the grown
  region of the exchanger.
- The wound-table words name a third of the machine's picture. "middle" for a wound on the column's edge is true but
  coarse. The prompts also name the place on the part ("at its RIGHT edge"), and those words did the work.
