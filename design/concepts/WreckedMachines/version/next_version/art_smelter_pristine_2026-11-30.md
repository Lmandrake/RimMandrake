# The Pristine automated smelter, redrawn from the Vanilla Expanded smelter: three candidates

**Installed 2026-12-05** (item `RIMMANDRAKE_INSTALL_APPROVED_SMELTER_ART_COLD_BASES_LAYERS_KEPT`): on his approval of 2026-12-01, the cold picture of each grade and facing is in `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/<Wrecked|Kludged|Repaired|Pristine>/`, at half size, by `smelter_lights/install_cold.py`; check `selftest_wm_smelter_cold_art.py`. No fire layer and no lit picture is installed.

Item `RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE`. Run from 9:32 PM to about 10:00 PM PST 2026-11-30.
The run follows his order of about 9:23 PM PST 2026-11-30, word for word:

> The Smelter art should be redone as well, based on the pristine Smelter. I'd like to see what our modern graphics
> pipeline can do for it instead of my old CODEX based experiments. Base it on the pristine VFE Smelter for inspiration
> (and it needs better art on top of it... so I guess the order of operations would be to regenerate the VFE smelter at
> the very top pristine, THEN go back and generate the others like we did for the refinery).

This run installed nothing: no def, no texture in `Textures/`, no C#. His pick decided. The grades Wrecked, Kludged and
Refurbished (the files say Repaired) follow in a later run, from the Pristine set that he picks.

**Pick image:** `D:\ClaudeWork\rimmandrake\showings\wreckedmachines_art_20261130\pick\wreckedmachines_smelter_pristine_pick.png`

- Candidates A, B and C, each a whole set of four facings (south, east, north, west), large at 140 px a cell.
- Under each candidate: true scale beside a vanilla human at 100 px a cell, then the game's play zoom at 32 px a cell.
- Under each candidate's name: the blind judge's verdict on each facing, its turning check, and its pick.
- At the bottom, at the same scales: the VFE smelter (the source) and today's most Pristine smelter (the Repaired
  level of his old Codex experiments, `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter/Repaired/`).

All files: `src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_pristine/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\WreckedMachines\art_source\NextArt_2026-11-30\smelter_pristine\`).
`pristine.py` holds every prompt, the draw, the fit, the judge call and the pick image. `pictures/` holds the 12
candidate pictures. `prompts/` holds each prompt exactly as it was sent.

## The source picture

- The mod: Vanilla Furniture Expanded - Factory (`VanillaExpanded.VFEFactory`), Steam workshop 3686924415. He calls
  it the VFE smelter.
- The def: `VFEFactory_AutomatedSmelter`, Graphic_Multi, drawSize (4,5) on a 3 x 4 footprint. Our three level defs copy
  that shape (`src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_AutomatedSmelter.xml`).
- The pictures:
  `C:\Program Files (x86)\Steam\steamapps\workshop\content\294100\3686924415\Textures\Things\Building\Factories\AutomatedSmelter\AutomatedSmelter_<south|east|north|west>.png`.
  South and north are 512 x 640; east and west are 640 x 512. A copy for this run is in agent storage at
  `D:\ClaudeWork\rimmandrake\art\smelter_pristine_2026-11-30\vfe\`. The VFE pictures are donor art, so they are not
  committed.
- The parts, south facing: three input conveyor bays along the front edge, each with an amber arrow lamp that points
  into the machine; one output conveyor bay at the back edge in the middle, with a green arrow lamp that points out; a
  bank of three magnet-coil housings in each back corner; the furnace dome on its drum, on an octagonal heat plate, with
  a ring of glowing orange segments and a triangular cap block; a steel deck and frame.

## The method

1. **South first, for each candidate.** One Codex `$imagegen` edit. Image 1 is the VFE south at 2x (1024 x 1280). Image 1
   holds the camera, the outline and the place of each part. The prompt names each part and its place (`PARTS`), the
   camera (`CAMERA`), the candidate's finish (`LOOKS`) and the house style (`STYLE`). `STYLE` asks for no drawn
   outline, factory-new parts, clear seams round each panel, real alpha, and no smoke or flame.
2. **East, north and west, for each candidate.** One edit for each facing. Image 1 is the VFE picture of that facing at
   2x, for the layout. Image 2 is the candidate's accepted south, for the look (`LOOK_FROM_SOUTH`). This is the method
   that held for the Pristine tar refinery (`design/concepts/FlowWorks/version/next_version/art_tar_refinery_refine_2026-11-30.md`).
   His 2 x 2 sheet method is for the grades. It degrades the four Pristine facings in one edit, so it waits for his
   pick.
3. **The fit** (`fit`): the machine in each edit is laid onto the VFE silhouette at 2x with one uniform scale and a
   shift, chosen by alpha overlap. Alpha 1 to 15 is trimmed. The masters are 2x the VFE canvas: 1024 x 1280 for south and
   north, 1280 x 1024 for east and west, which is 256 px a cell. Overlap with the VFE silhouette is 0.983 to 0.994
   [measured, `accepted.json`].
4. **The validator** (`skills/generating-rimworld-sprites/scripts/validate_sprite.py`). It ran on a 1x copy of each
   picture (512 x 640 or 640 x 512, 128 px a cell) against the VFE picture of the same facing. All 12 passed (rc 0).
   Each has one WARN: 0.58% to 0.82% of pixels are faint (alpha 1 to 31) inside the silhouette, which is the edge
   antialiasing of the downscale [measured, `judge/validate_1x.txt`].
5. **The blind judge:** one Opus call through the art evaluation pipeline's own `call_claude`
   (`src/RimMandrake/Utils/art_eval/runner.py`). The judge drew no picture. It read the art judge brief in full, the
   VFE source sheet, and each candidate's four facings at 160 px a cell and at 32 px a cell. It gave each facing a
   verdict, ran the turning check, and named its pick. Record: `judge/verdict_r1.json`. Its question and reply are in
   `D:\ClaudeWork\rimmandrake\blind_smelter_pristine\r1_ae9b74\`.

## The candidates

| | name | finish |
|---|---|---|
| A | Factory steel | the industrial machine at its best: painted and brushed steel, hazard stripes on the bays, copper coil windings in slots, a heat-tinted brushed-steel dome with heavy flange bolts |
| B | Spacer ceramic | the science-fiction look that he asked of the Pristine tar refinery: white ceramic composite, graphite trim, cyan LED strips, a glass readout; the heat ring stays the one warm light |
| C | Graphite and copper | between the two: dark graphite armour, polished copper coils behind smoked glass, a dark titanium dome, the amber heat ring, thin cyan LED status lines |

The three looks give him a real choice of direction. B carries his tar refinery wish for a science-fiction Pristine, so
that the baseline-technology repairs of Kludged and Refurbished stand out against it. A stays closest to the VFE
machine's industrial nature.

## The verdicts

| candidate | south | east | north | west | turning | one machine | better than VFE | Pristine and damageable | passes |
|---|---|---|---|---|---|---|---|---|---|
| A | KEEP | KEEP | KEEP | KEEP | SENSIBLE | YES | yes | yes | yes |
| B | KEEP | KEEP | KEEP | KEEP | SENSIBLE | YES | yes | yes | yes |
| C | KEEP | KEEP | KEEP | KEEP | SENSIBLE | YES | yes | yes | yes |

**The judge's pick: C.** Its words: "All three pass with every facing KEEP and turning SENSIBLE. C stays closest to the
source's grey-steel machine and RimWorld's muted industrial look, and its bolted plates, coil housings and bays are
separate, clearly seamed parts that a later artist can damage one at a time."

- Every disagreement that the judge found is polish. In all three, small greebles do not follow the turn exactly: a
  vent grille, a status screen and a lamp. Each one sits in a different corner in different facings. In B, the input
  bays carry their cyan strips on the front lip in south and on the side rails in north.
- **The judge's polish notes:**
  - A's chrome dome carries blue-purple sky reflections that look glossier than RimWorld's muted metal.
  - B's white painted shell moves furthest from the VFE machine's grey steel.
  - C's dome could be a shade lighter, so that its top separates more at 32 px.
- **The judge's proposals** are not verdicts. A proposal files nothing.
  - Give building judges the true-scale panel beside a vanilla human, which D1 names. This judge saw no human: it
    judged scale from the footprint and the drawSize. The pick image shows each candidate beside a human, and the
    validator measured span and footprint against the VFE picture.
  - Give the judge real alpha. On plain ground a judge cannot confirm D4. The validator measured alpha, corners and
    fringe on all 12 pictures (step 4 above).
  - If he rules B4 (colour reads as material, not paint), B's ivory shell and A's chrome are the cases that it decides.
- **Not checked by the judge:** C3, the building camera at 35 degrees. The judge read the heat ring as "a flattened
  ellipse at about the building camera". The candidates keep the VFE camera, which is steeper than 35 degrees. That
  camera came with the brief: "the same machine, the same footprint, the same parts in the same places".

No candidate failed, so the pick image shows all three. The run made no repair, so it did not run a second look.

## What it cost

- **Codex `$imagegen` calls: 12.** That is 3 souths, then 9 facings, each accepted on the first draw. Each call took
  58 to 130 s [measured, the call logs]. Up to 9 ran at once. The whole draw took 1 min 22 s for the souths and 2 min 19 s for the facings.
- **Judge calls: 1 Opus call**, 72 s.
- **Wall time:** about 30 minutes.
- **Raw Codex outputs** are kept out of the repo, in agent storage at
  `D:\ClaudeWork\rimmandrake\art\smelter_pristine_2026-11-30\raw\`, with their logs. The judge's contact sheets are in
  `...\judge_sheets\`.

## For the run that makes the grades

- Use the Pristine set that he picks: `pictures/Smelter_Pristine<X>_<view>.png`.
- His method for the grades: crop the four facings to one 2 x 2 sheet, and degrade all four in one edit
  (`art_tar_refinery_facings_2026-11-30.md` and `works_four_levels_guidance_2026-11-30.md` in
  `design/concepts/FlowWorks/version/next_version/`).
- The canvas is not square (4:5 and 5:4), so each sheet cell must hold its facing's own aspect.
- The green and amber arrow lamps show the player where the hoppers go. Keep them readable at every grade, or say
  why not.
- Before an install: a canvas choice (2x masters or 1x at 128 px a cell; the defs keep drawSize (4,5)).

## Polish

- `polish:` In all three candidates, the vent grilles, status screens and lamps do not follow the turn exactly (turning
  check, round 1).
- `polish:` B: the cyan strips of the input bays sit on the lip in south and on the side rails in north.
- `polish:` A: the dome's chrome reflections are glossier than RimWorld metal.
- `polish:` C: the dome could be a shade lighter for 32 px.
- `polish:` `validate_sprite.py --drawsize` takes one number, so a non-square drawSize such as (4,5) cannot be judged
  at 2x. This run validated a 1x copy instead.
