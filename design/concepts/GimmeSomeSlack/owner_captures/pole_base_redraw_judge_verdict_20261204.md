# Pole base redraw: judge verdict (2026-12-04)

Judged against: the owner's order (2026-12-04): "The bases of all power poles should be made to look like actual mountings for a power pole, rather than just a truncated pole. True for all poles art styles." Also the ticket (redraw only the base; keep the rest of each picture and its attach points; the Modern lamp's gusseted collar is the reference) and design/RimMandrake/art_judge_brief.md (B1a, B2, B3, D1, D3, D4).
Evidence: pair_*.png; candidate_*.png compared pixel by pixel with the files in the clone; 3x crops on sand and on near-black, 32 px/cell strip, and base crops of the seven kept pictures, all in /mnt/d/ClaudeWork/scratch/polebase/judgework/.

## 1. Candidates

| Picture | Verdict | Reason |
|---|---|---|
| Scrapper AerialMast (B) | PASS | A rusty riveted steel sleeve with two bolted angle-iron brackets sits on a packed-rubble footing. It reads as a junk-built mounting at 128, 64 and 32 px/cell. The kept wire wraps run down into the sleeve with no seam. No halo on sand or on dark ground. Rows 0-414 are identical to A (max diff 0), so the AerialMastTop overlay (rows 0-127) and the insulator attach points (PoleGeometryTable, all at z of about 3.1-3.4) are untouched. |
| Scrapper AerialLampMast (B) | PASS | The same sleeve, brackets and rubble footing family as the plain mast (B3 sibling match). The kept corrugated wrap and conduit end cleanly at the sleeve rim, with no ghosting. Rows 0-414 are identical to A, so the lamp, the crossarm, the Top overlay and the attach points are unchanged. |
| Modern AerialMast (B) | PASS | A gusseted collar on a bolted flange plate. It matches the Modern lamp's reference collar and reads as a modern street mounting at every scale. The join to the kept concrete shaft is clean, with no halo on dark ground. Rows 0-435 are identical to A. |

Nothing above a base differs from A. In each candidate, the changed pixels start at row 415 or 436 of 512. Each base stays about one cell wide; the widest is the Scrapper mast pad, 135 px against the 128 px cell. That fits D3.

## 2. Pictures proposed to stay

| Picture | Verdict | Reason |
|---|---|---|
| Industrial AerialMast | STAYS | Four gussets on a square bolted base plate: a real mounting. |
| Industrial AerialLampMast | STAYS | A gusseted collar on a bolted octagonal plate: a real mounting. |
| Modern AerialLampMast | STAYS | The reference collar: a sleeve with gussets and a bolted flange. |
| Futuristic AerialMast | STAYS | A faceted flared plinth that widens to the ground. It reads as a footing, not a cut shaft. |
| Futuristic AerialLampMast | STAYS | A stepped plinth with buttress fins around the shaft. It reads as a socket housing. |
| Default AerialMast (unstyled) | STAYS | A wooden pole sunk into a heaped earth-and-rubble socket. The pole is visibly planted in the ground, not cut off. |
| Default AerialLampMast (unstyled) | STAYS | The same: the pole is set in a rubble mound. |

## Polish (blocks nothing, files nothing)
- polish: The Scrapper footings carry an earthen rubble pad with three or four loose stones. I judged the pad to be the pole's backfill, the "socket in the ground" that the order asks for, not D4 scenery. On a paved floor it will show as a small earth disk. A pad of rusted sheet metal instead of soil would sit more neutrally on floors.
- polish: The Modern flange's lowest pixel is row 503, and the Scrapper lamp's is row 507 (A: 511). The base sits 1/16 cell or less above the cell's south edge. This is not visible as floating at any scale that I checked.
- polish: In the Scrapper mast, the loose cable coils that lay at A's foot are gone, replaced by the sleeve. No attach point used them: cords lay from under the foot in code, and the art does not mark that point.
- note (not a finding): All base ellipses follow the kept poles' shallow camera, which is flatter than the 0.56 of C3. Matching the kept upper pole is correct here, and the upper art is out of scope.
