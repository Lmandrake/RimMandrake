# Wrecked Machines: the art method "Pristine first, then the grades, then the facings"

The owner's words (about 9:40 PM PST 2026-11-30):

> Save the technique of drawing the pristine version of something, THEN learning how to degrade it various stages, THEN
> learning how to rotate it (if that is indeed what you did) by recording that in the art generation skills please as
> well as within the Wrecked Machines mod so we don't lose this useful technique.

The method, step by step, with its checks, failures and tools, is in the skill reference
`skills/generating-rimworld-sprites/references/one_machine_grades_and_facings.md`. Read it first. This page says only
what is particular to Wrecked Machines.

## The order, in one paragraph

Before any picture, write the machine's part map and its story sites offline: which facing sees each wound, and on which
side. Draw the Pristine machine in all four facings. Then draw each worn grade on the south facing alone, each from the
grade before it (Wrecked from Pristine, Kludged from Wrecked, Refurbished from Kludged), and let the owner look. Then
draw each grade's east, north and west in ONE edit of a 2 x 2 sheet of the four Pristine facings, with the accepted
south of that grade as the model of each wound. A blind judge checks every picture. The worn pictures are never turned:
the Pristine is turned, and each grade is worn down on all four Pristine facings at once.

## The grades in this mod

- This mod's levels are **Wrecked, Kludged, Refurbished and Original** (`design/concepts/WreckedMachines/sheet.md`). The
  Original is there only for comparison; no research and no repair reaches it.
- The Pristine picture of the method is the picture of the Original. In this mod it is the art source of the three
  worn grades.
- Older files say **Repaired** for Refurbished. The smelter's def still names the folder `Repaired/`.

## The machines and where their files are

- **The machine list** is the register in `src/RimMandrake/WreckedMachines/MACHINES.md`: the 18 factory machines of
  Vanilla Furniture Expanded - Factory (`TREATED` in `Source/grab_source_art.py`), and the power cell, the emanator and
  the component icon (`SMALL`). `python3 Source/grab_source_art.py --list` prints both tables (run it from
  `src/RimMandrake/WreckedMachines/`).
- **Pictures:** `src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/<Short>/{Wrecked,Kludged}/<Short>_<facing>.png`
  and `Textures/WreckedMachines/Mobile/<Short>/...`. The smelter also has `Repaired/`.
- **Defs:** `src/RimMandrake/WreckedMachines/Defs/ThingDefs_Buildings/Buildings_WreckedMachines_<Short>.xml` (the
  `texPath` of each level) and `Defs/MachineLines/MachineLines_WreckedMachines_<line>.xml`.
- **Art judge records:** `design/concepts/WreckedMachines/version/evidence/art/<Short>.json`.
- **Donor pictures:** the Vanilla Expanded machine's own four facings. `Source/grab_source_art.py <defName>` copies
  them to `<root>/<Short>/restored/` (git-ignored: not ours to redistribute), with `MANIFEST.json`.

## What exists, and how this method differs

Every machine in the register except the component has Wrecked and Kludged pictures today. The older lane of
`MACHINES.md` ("How a picture is made") drew them one facing per call: the donor facing to Wrecked, the fitted Wrecked
facing to Kludged, with the smelter's approved pictures as the style anchor. The current redraw gives Refurbished its own competent wrong-technology repair; donor art on an unfinished line is a remaining redraw obligation.

This method differs in four ways:

- The Pristine is drawn first, as a new picture better than the donor, with the donor only as inspiration.
- The worn grades are designed on the south facing alone, with the owner's look, before any other facing.
- Each grade's other facings come from one edit of one sheet, so the wounds agree across the facings.
- Refurbished gets a picture of its own, made from the Kludged picture.

## The smelter is the first machine

- His order (about 9:23 PM PST 2026-11-30), item `RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FIRST_THEN_GRADES_HE_ORDERED`:
  first redraw the Pristine smelter with today's art pipeline, with the VFE smelter as inspiration and better art
  than it. Show him the Pristine picture before the grades. Then make Wrecked, Kludged and Refurbished from that
  Pristine picture, as one machine in each facing, the way the tar refinery was done.
- The Pristine run is live on item `RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE`. It takes each VFE
  smelter facing as image 1 for the layout, and the candidate's south as image 2 for the look. It draws two or three
  candidate sets for his pick. Its result page names its folder and pick image.
- The grades follow in a later run, from his pick, by the skill reference.
- The smelter pictures in the `Wrecked/` and `Kludged/` folders show the wear that he sought: the whole surface changes
  at each grade. He calls them his original work, "based on the VFE actual smelter" (about 8:05 AM PST 2026-11-30).
  They are a reference for the look of each grade, not a source of layout.

## No lit light in the permanent picture; the smelter's light is its fire

- The rule for every picture of this mod: the permanent picture shows no lit light, flame, glow or smoke. Each lamp,
  LED, screen and heat ring is a dark, cold fixture. The light is a layer that the game draws only while the machine
  works. His words: "For the smelter art, you should not encode glowing lights into an object. Lights should turn on when power is connected not as part of permanent art. But it's ok to keep them as suggestions. I think it would be very cool if the light flickered and erratically shone in the kludged and held solid in the refurbished with occasional pulses of power from within." (about 10:36 PM PST 2026-11-30)
- The smelter's light is its fire: "The smelter's lights don't come from bulbs. It is a smelter. It's the presence of (or malfunctioning levels of) flame and smoke within." (about 10:48 PM PST 2026-11-30). The glow in the heat ring is flame seen
  through the openings; smoke belongs to the same story.
- Where the smelter's pictures are (`src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_lights/`):
  `bases/Smelter_<Grade>_<view>_cold.png` (the permanent picture), `layers/Smelter_<Grade>_<view>_fire.png` (the
  layer), `working/Smelter_Kludged_<view>_working.png` (Kludged at work: malfunctioning flame and smoke; the other
  grades use their lit picture as the working picture). Grades Kludged, Refurbished (files: Repaired) and Pristine.
  Wrecked has no layer: it is cold and dark (measured: no glowing blob). The tool: `lights.py`; the check: `check.json`.
- Result page: `version/next_version/art_smelter_lights_2026-11-30.md`. The behaviour is on the next-version list
  (`version/next_version/README.md` §The light of a machine is a layer). The approved cold Smelter bases are installed in 0.1.0. The animated fire layers remain next-version work.

## What is particular to this mod

- **A donor has all four facings,** so the Pristine facings take their layout from the donor facings, not from a
  blockout. The story table still needs a part map. A part map for a donor machine is not tried (UNMEASURED).
- **Size:** this mod's canvases are 128 px a cell (the smelter is 512 x 640 for a drawSize of 4 x 5; a 6 x 6 machine is
  768 x 768). The sheet gives each facing a cell of about 496 px. That is below the canvas of the larger machines, so the
  cut picture is scaled up. UNMEASURED: try it on the smelter first and look at the cut pictures at true size before a
  large machine.
- **Mirrored facings:** the autofarmer ships no west file (the game mirrors east), and the power cell ships two files.
  A mirror puts the left end's wounds where the right end should show. Either draw a file for that facing, or keep the
  wounds on the machine's ends the same on both ends. Not tried (UNMEASURED).
- **Count of pictures:** the current redraw covers all four grades for every machine on walk stations 1 to 4, under
  `RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE`. Multi-facing machines also get staged rotation grids;
  the single-facing emanator owes no grid. The component icon is not a machine on those stations.
- **The bars do not move.** Bar `levels_told_apart` (a player tells a Wrecked, a Kludged and a whole machine apart by
  eye) is what the blind level check reads. This page changes no bar of 0.1.0.
