# The automated smelter in the grades Wrecked, Kludged and Refurbished, from his Pristine pick C

**Installed 2026-12-05** (item `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`): on his approval of 2026-12-01, the cold picture of each grade and facing is in `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/<Wrecked|Kludged|Repaired|Pristine>/`, at half size, by `smelter_lights/install_cold.py`; check `selftest_wm_smelter_cold_art.py`. No fire layer and no lit picture is installed.

Item `RIMMANDRAKE_DRAW_SMELTER_THREE_GRADES_FROM_HIS_PRISTINE_PICK_C`. Run from about 10:00 PM to 10:30 PM PST 2026-11-30.
His pick, about 9:53 PM PST 2026-11-30: "I pick C Graphite & copper for Wrecked Machines smelter." His order of about
9:23 PM PST asked for the grades to be made from the new Pristine smelter "like we did for the refinery".

This run installed nothing: no def, no texture in `Textures/`, no C#. His look decided. Files and defs still say Repaired for
the grade Refurbished. The new pictures say Refurbished.

**Pick image:** `D:\ClaudeWork\rimmandrake\showings\wreckedmachines_art_20261130\pick\wreckedmachines_smelter_grades_from_pristineC_pick.png`

- The pick image has four rows: Wrecked, Kludged, Refurbished and Pristine C. Its columns are the facings south, east,
  north and west, large at 120 px a cell. Under each picture are the blind judge's grade for it and its verdict.
- Under the matrix, each row is shown again at true scale beside a vanilla human (100 px a cell), then at play zoom
  (32 px a cell).
- Kludged east and Kludged north failed their second check. They are framed red, and the pick image names the reason
  (below).

All files are in `src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_grades/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\WreckedMachines\art_source\NextArt_2026-11-30\smelter_grades\`):

| path | contents |
|---|---|
| `grades.py` | the story sites, every prompt, the sheet, the fit and cut, the focused repairs, the judges and the pick image |
| `story_table.md` | the seven story sites and where each one shows in each facing |
| `pictures/` | the 12 new pictures (`Smelter_<Grade>_<view>.png`, on the Pristine C canvas at 256 px a cell), plus each picture as it was before a repair (`*_before_*.png`) |
| `prompts/` | each prompt exactly as it was sent |
| `judge/` | every judge record |

## What the player sees

- **Wrecked:** a dead, rust-brown, soot-black hulk. One blast tore open the back-right corner. One coil housing is gone,
  so the outline has a gap, and the other two coil housings are burst, their copper spilling out. A jagged hole is torn
  in the dome on that side. The dome's cap is torn off and every heat segment is dark. The front-left input belt is
  ripped out, the output belt hangs torn over the edge, and the left side panel is torn open with its cables spilling.
  No light is lit.
- **Kludged:** the same wreck, forced back to work with the wrong things:
  - a car alternator stands in for the lost coil, and cloth is tied round the burst housings;
  - a crooked rust-red plate is bolted over the dome's hole, and an upturned cooking pot with a hose replaces the cap;
  - the heat ring is lit only in part, with a white bulb and a red bulb among the segments;
  - planks are roped into the front-left belt, under a hand-painted yellow arrow;
  - a rusty tin roof is wired over the output bay, with a caged work lamp under it;
  - a hazard-striped plate and an old beige computer cover the left side.
- **Refurbished:** the same machine, whole and lit again, mended crudely:
  - an olive-green welded patch covers the dome's wound, and the cap is a round bronze knob;
  - the back-right coil bank is brass and olive instead of graphite;
  - the front-left bay has a tan canvas belt and an olive lip plate;
  - rust-orange plating, weld beads and surviving cyan LEDs show beside the patches.

## The method, and where it differs from the tar refinery

The method is the one in `skills/generating-rimworld-sprites/references/one_machine_grades_and_facings.md`.

1. **Story sites, offline.** There are seven sites, each with one form per grade: `input_left`, `output`,
   `coils_back_right`, `dome_hole`, `cap`, `ring` and `side_left` (`story_table.md`).
   - The camera of set C (the VFE camera) looks almost straight down, so every site shows in every facing. A facing
     only moves the site. Turning the machine maps the south picture's left to the bottom in east, to the right in north
     and to the top in west.
   - So this machine needed no 3D part map and no hidden-site table, which the tar refinery needed.
2. **The south facing of each grade, chained.**
   - Wrecked south is one Codex `$imagegen` edit of the Pristine C south.
   - Kludged south is an edit of the accepted Wrecked south, and Refurbished south an edit of the accepted Kludged
     south. Both edits also got the Pristine south as the size holder (`HOLD`).
   - Each prompt repaints the whole machine (`SURFACE`) and names each site's form in its place.
   - Two candidates were drawn for each grade (A and B), and the maker picked by eye. A was taken each time:
     - Wrecked B kept the outline whole;
     - Kludged B's painted arrow pointed out of the machine;
     - Refurbished B replaced every surviving cyan LED with amber.
3. **The other three facings, in one sheet edit per grade (form B).**
   - The sheet holds the four Pristine C facings, each cropped to its machine at ONE scale, centred in a 640 px cell.
     The cells keep each facing's own aspect: 4:5, or 5:4 for east and west.
   - The accepted south of the grade already sits in the top left cell. Image 2 is that same south, and each prompt
     carries an `EVERY` list of the wounds, fixes or mends that are the same in all four pictures.
   - The cut scales each cell back onto the Pristine canvas and fits it onto the Pristine silhouette. The overlap is
     0.973 to 0.996 [measured, `accepted.json`].
   - Sheet A was taken for each grade.
4. **Focused repairs.** Each repair changed one thing and kept every other pixel. The share of pixels that changed by
   more than 40 grey levels, measured at 128 px and blurred, was 0.0 to 0.0165 [measured, `accepted.json`]. The
   refinery's measure reads 0.023 on a part planted 60 px away, so no part moved, and the turning verdicts carry over.
   - **Kludged north, the painted arrow (the maker's own find, before any judge):** the sheet copied the south's up
     arrow, so the arrow pointed OUT of the machine. One edit turned it to point down.
   - **Kludged, the ties (the judge's find, round 1):** several ropes tied nothing (his clamp rule). One edit fixed
     the south, and then one edit each fixed east, north and west, with the repaired south as image 2.

## The verdicts

The judges are Opus, called through the art evaluation pipeline's own `call_claude`. No judge drew a picture.

- **The facing check** shows a judge the four grades of one facing, shuffled and unlabelled. The judge gets the art
  judge brief, the pictures at 160 px and at 32 px a cell, the real-alpha texture, the true-scale panel beside a
  human, and the picture's whole set of four facings. It answers four things:
  - the brief's checklist (KEEP, REDO or UNSURE), the grade, and whether the picture could pass for Pristine;
  - the clamp and tie question: name the two things that each clamp or tie holds;
  - whether the four pictures are one machine;
  - the wound check: whether each wound and its mend are on the same site across the grades.
- **The turning check** shows the four facings of one grade beside the story table.

| grade | south | east | north | west | turning | one machine (facing check) |
|---|---|---|---|---|---|---|
| Wrecked | PASS | PASS | PASS | PASS | SENSIBLE, no flaw | YES in all four facings |
| Kludged | PASS | **FAILED** (ties) | **FAILED** (tie) | PASS | SENSIBLE, no flaw | YES in all four facings |
| Refurbished | PASS | PASS | PASS | PASS | SENSIBLE, no flaw | YES in all four facings |

- Every new picture was named as its own grade, and no worn picture could pass for Pristine.
  Every picture is KEEP under the brief. Records: `judge/facing_<view>_r2.json` and `judge/turning_<Grade>_r1.json`.
- **Kludged east, its second check:**
  - two twists of wire on the output bay's right side sit on one frame, the lamp post where it meets the rail. They
    hold nothing to anything, so they read as ornaments;
  - twine round the base of the green-screen box ties the box to nothing.
- **Kludged north, its second check:** cloth round the monitor's base ties the monitor to nothing.
- Under the rule of this run (one full inspection, then one check of a repair, never a third look), these two pictures
  are shown to him framed red.
- The repair is one focused edit for each picture, and it is not drawn: wrap each tie round the box AND the deck rail,
  and remove the two wire twists on the lamp post. Then the facing check of that facing runs once more.

**Round 1 of the facing check was a fault of the apparatus.** That round gave the judge no real-alpha texture and no
true-scale panel, so under the brief ("If one of these is missing, answer `UNSURE: not given <what>`") the judge
answered UNSURE on 7 pictures. The apparatus was repaired, and round 2 is the first complete inspection of the
Wrecked and Refurbished pictures. Round 2 also added one sentence to the tie question: a torn cable or debris that
fastens nothing is wreckage, not a tie. Without that sentence, round 1 called a torn wire knot on Wrecked west an
ornament tie.

**The wound check** found no flaw in any facing. Each wound, fix and mend sits on its site in every facing. Its polish
notes say that several Refurbished mends are weak (below).

## Polish (not flaws; one line each)

- `polish:` Refurbished mends the output bay, the heat ring and the left side panel only with weld beads, which show
  only at a large size. Three of four facing judges said this. One judge also said that Refurbished west reads near
  Pristine apart from the dome patch, the cap, the coil bank and the tan belt.
- `polish:` Refurbished shows little of his "clumsy extensions ... bulge out". Only the cap and the output bay's
  header bulge.
- `polish:` the brass of the Refurbished back-right coil bank reads close to the copper glow of the other bank in east.
- `polish:` Kludged east and west add a deck tear that the Wrecked picture does not show at that place.
- `polish:` the Wrecked cap reads as a torn triangular frame in east, north and west, and as a ragged round socket in
  south.
- `polish:` the Kludged alternator's orange cable is not seen running to the dome in north and west.
- `polish:` the readout box of `side_left` sits off the midpoint of its edge in Refurbished east, north and west.

## The judges' proposals (not verdicts; nothing filed)

- Write per-grade "must show" lines for the brief, for example a leak at a Kludged hose, a bulge in Refurbished, and a
  visible mend on every Wrecked wound.
- Write a tie rule into the art judge brief itself. Today the rule lives only in the question of this run and of the
  tar refinery runs.
- Write a brief line on how far a building's output lip may sit past its footprint. The Pristine C set does the same.

## Before an install

The steps from the method page apply: crop to the drawn extent or keep the 2x masters, trim the alpha haze, and switch
the three level defs to the new files. The defs already use `Graphic_Multi`, drawSize (4,5). Install through
`art.py install`. The arrow lamps stay readable in every grade:

- the amber arrows are dark in Wrecked, painted in Kludged and lit in Refurbished;
- the green output arrow is lit in Refurbished.

## What it cost

- **Codex `$imagegen` calls: 22.** That is 6 souths, 6 sheets, 2 arrow repairs and 8 tie repairs, each a candidate A
  or B. Up to 6 ran at once, and each batch took about 1.5 to 2.5 minutes.
- **Judge calls: 11 Opus calls.** That is 7 in round 1 (4 facing checks and 3 turning checks) and 4 facing checks in
  round 2. A facing check took 111 to 150 s, and a turning check 36 to 42 s.
- **Wall time:** about 30 minutes.
- Raw Codex outputs, their logs and the input sheets are in agent storage, at
  `D:\ClaudeWork\rimmandrake\art\smelter_grades_2026-11-30\`. The judges' working folders are at
  `D:\ClaudeWork\rimmandrake\blind_smelter_grades\`.
