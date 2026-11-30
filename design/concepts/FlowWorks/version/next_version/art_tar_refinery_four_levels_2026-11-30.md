# The tar refinery at four levels, redrawn by his guidance of 2026-11-30

Item `RIMMANDRAKE_REDRAW_TAR_REFINERY_FOUR_LEVELS_EACH_READS_LOUDLY`. Run from 6:49 AM to 7:40 AM PST 2026-11-30. Nothing is
installed: no def, no texture in `Textures/`, no C#.

**The pick image for the owner:**
`D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_four_levels.png`.
The rows are Wrecked, Kludged, Repaired and Pristine. The columns are south, east, north and west. Every picture, a
vanilla human and his smelter strip are at one scale, 100 px a cell. Under each picture is what the blind judge named it.

**Verdict.**
- **Each level reads loudly.** All 16 pictures passed the blind check, each shown alone at the game's size. The judge
  named every picture's level right, and it answered "no" to "could this pass for the pristine machine?" for all 12
  pictures of Wrecked, Kludged and Repaired.
- **One machine.** For each of the four facings, the judge saw the four levels side by side in a mixed order. It
  answered YES to "is this one machine in four states?" and mapped every level right.
- **What failed: Kludged east** keeps one flaw from the rotation check. It shows open, glowing holes on the column and the
  receiver, on faces where the part map hides those two wounds. On the pick image it is framed in red and marked as
  failed. The level has nothing better: the first drawing of Kludged east had more flaws.

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_four_levels/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-30\tar_refinery_four_levels\`).

## His paragraphs and the improved prompts

He allowed better prompts. His words stay unchanged on
`design/concepts/FlowWorks/version/next_version/works_four_levels_guidance_2026-11-30.md`. Each improved prompt below is
the one that drew the pictures, written so that it carries to the other three works. `story.py` (`SURFACE` and `SITES`)
holds the refinery's own form of each prompt.

### Wrecked

His paragraph:
> The device is ancient, scavenged, abused, and has clearly survived a devastating attack. Rusted, corroded, missing key
> parts, and utterly non-operational. It is a broken memory of what it once was, holding only enough of its original
> shape to inspire visions of what it could once have been.

The improved prompt:
> The WHOLE machine is an ancient, scavenged, abused wreck that has survived a devastating attack. Almost all the paint is
> gone. Deep orange-brown rust and corrosion cover every steel surface. Black soot, scorch and old stains run down every
> part, and every shell is dented. Nothing shines and no lamp is lit. Key parts are GONE (for the refinery: the overhead
> pipe and its drop, the small red vessel, the column's cap, half the chimney and one small tank). So the outline of the
> machine is broken and gappy. Big ragged holes go through the shells, and they are dark inside. It is utterly dead: a
> broken memory of the machine, holding only enough of its shape to show what it was. Every part that remains keeps its
> place and size. Every fallen piece lies on the skid, inside the footprint.

What changed, and why:
- **Mood words became things a painter can draw:** the paint gone, rust on every surface, holes, a broken outline.
- **"Missing key parts" names the parts for each machine.** A model that is told to remove "key parts" removes nothing
  that a viewer can name.
- **Each wound has a place on the part map** (12 places for the refinery). This place carries the wrong fix at Kludged
  and the patch at Repaired.
- **The footprint rule was added after judge round 1.** The first Wrecked east left a fallen small tank on the ground
  beside the skid, and the judge called it a part that comes and goes between levels.

### Kludged

His paragraph:
> The wrong hoses, pipes, plates, cables, computers, and other technology have been brought to bear to force the old
> machine back to life. It's wrong... very much wrong... for smelters, flames and smoke leak out of yet-unrepaired holes.
> Hoses leak, conveyor belts remain half-jammed and nonfunctional. But some functionality has returned enough to value the
> machine.

The improved prompt:
> The SAME wreck forced back to life by desperate scavengers with the wrong salvage. Each wound of the wreck has a wrong
> fix in the same place:
> - a plate of the wrong colour, bolted on crooked and held by a ratchet strap;
> - a rubber hose where a pipe was;
> - a riveted dish of mismatched sheet over a split end;
> - a car radiator with a strapped-on fan where fins were;
> - a gas bottle or a plastic drum where a vessel or tank was lost;
> - an old computer box with a lit green screen, strapped on;
> - planks and rope where a platform or ladder was.
>
> Rust stays wherever no fix covers it. It works, badly: a few added lamps are lit, a dull orange glow shows through the
> holes that are still open, smoke and steam escape from them, and the machine's own fluid (tar here) leaks and drips
> into pools. Each fix sits over its wound as this facing shows that wound. The machine is no bigger than the wreck, and
> nothing lies beside the skid.

What changed, and why:
- **One story: each fix is tied to one wound of the wreck.** The fix is in the same place as the wound, so Kludged reads
  as that wreck brought back. It does not read as a new machine.
- **"The wrong things" is a list.** A list draws; a general phrase does not.
- **"For smelters" became "the machine's own fluid".** "Conveyor belts" is kept only for a machine that has belts. The
  refinery has none.
- **The last two sentences were added after the first draws.**
  - Kludged north put the column plate in the middle of the column's back, copied from the front view.
  - Kludged south and north grew 7 to 25% larger than the wreck.

### Repaired

His paragraph:
> It's not what it was, but it's ressurection is complete. Wrong-colored metal patches seal over the old damage
> more-or-less competently. Insides are again inside, though clumsy extensions of once elegant shapes bulge out to
> contain the messy repairs that remain within. It reads immediately wrong still: "This is a device that was mended by
> those who do not understand it fully." Like a computer with a clamp still holding the case closed.

The improved prompt:
> The SAME machine after its resurrection is complete, whole and closed again, but plainly mended by people who did not
> understand it. Each wrong fix of the Kludged machine is now a permanent mend in the same place:
> - a welded patch plate of the WRONG colour: olive-green primer, rust-orange primer, bare galvanised steel or faded blue;
> - a pipe of the wrong metal (bright copper) with an oversized bolted joint box;
> - a bulky housing that bulges out of the old elegant shape;
> - a lid held shut by a big steel C-clamp;
> - a vessel of another shape and colour where the original was lost.
>
> The surface is a patchwork of mismatched plates and thick lumpy weld beads. The original paint survives only in pieces
> between the patches. Nothing of the Kludged state is left: no ratchet straps, rope, wire lashings, hoses, smoke, steam,
> leaks, drips or tar pools. It is clean and working, and it still reads at a glance as wrong, nothing like the
> factory-new machine.

What changed, and why:
- **"Wrong-colored" names the colours.** A model told "wrong colour" paints a near match.
- **His clamp image is drawn literally:** a C-clamp on the exchanger housing and one on the pump box lid.
- **The removal list was added after the first draws.** Repaired east and north kept the Kludged yellow straps round the
  feed tank, and the Repaired south has none.

## The method

The scripts are in the folder named above.

- **`story.py`: the one story.**
  - The machine is the part map of 2026-11-29 (`PARTS` in `../../NextArt_2026-11-29/tar_refinery_three_states/geometry.py`).
  - There are 12 story sites. Each site has its Wrecked wound, Kludged fix and Repaired patch: the column wound, the
    column top, the overhead pipe, the feed tank, the exchanger, the red vessel, the receiver hole, the pump box, the
    tank frame, the chimney, the ladder and the skid.
  - The 3D renderer of 2026-11-29 gives, for each site and facing, full, partial or hidden, where the site sits in the
    picture, and on which side of its part. Output: `story_table.md`.
  - A wound that sits at one END of its part also gets the end's place for each facing (`ENDS`). Today that is the feed
    tank's caved front end and the skid's broken corner.
  - The prompt also names the places that a facing hides, so that the model draws no wound there.
- **`draw4.py`: one Codex `$imagegen` edit per picture. Each level repaints the whole machine.**
  - Wrecked is drawn from the pristine picture of that facing.
  - Kludged is drawn from the accepted Wrecked picture of that facing.
  - Repaired is drawn from the accepted Kludged picture of that facing.
  - Each facing other than south also gets the accepted south picture of its level. That picture holds the look of each
    wound, fix and patch.
  - Kludged and Repaired also get the pristine picture of the facing as a size holder.
  - There is no paste-back. The 2026-11-29 run kept every pixel of the pristine picture outside a few small regions, and
    that is why its levels were timid.
  - On average 70% of the machine's pixels changed by more than 40 levels against the pristine picture
    (`accepted.json`).
- **The fit.** A chained edit redraws the machine up to 25% larger and higher (Kludged north was drawn at 1/0.80 of its
  wreck). `fit` searches scale 0.75 to 1.25. For each scale it tries two shifts: phase correlation, and the bottom-centre
  of the solid machine laid on the input's. It keeps the scale and shift with the best silhouette overlap. Each accepted
  picture's silhouette overlaps the pristine picture's by 0.80 to 0.94.
- **`blind.py`: the judge.** The judge is Opus, called through the art evaluation pipeline's own call
  (`art_eval/runner.py` `call_claude`). It drew no picture: Codex drew them.
  - **levels:** each picture alone, at 64 px a cell, on plain ground, under a random name, in its own folder, in a mixed
    order, one call per picture. The judge names the level, answers "could this pass for pristine?", and lists flaws.
  - **machine:** the four levels of one facing, unlabelled and shuffled. "Is this one machine in four states?", plus the
    level map.
  - **rotation:** the four facings of one level, beside the story table. "Is each wound, fix and patch where the part
    map puts it?"
- **`pick.py`** builds the pick image.
- **Kept out of the repo.** The raw Codex outputs (29 PNGs, 37 MB, among them each rejected candidate) are in agent
  storage at `D:\ClaudeWork\rimmandrake\art\tar_refinery_four_levels_raw_2026-11-30\`. Every prompt is committed in
  `raw/*.prompt.txt`.

## The judge's answers, picture by picture

The blind check is each picture alone. The judge answered every picture of the first check in round 1. It answered the
three pictures redrawn after it (Wrecked east, Kludged east and Repaired north) once more, in round 2. Records:
`judge/blind_<facing>_r<round>.json`.

| picture | named | could pass for pristine | judge's confidence | round |
|---|---|---|---|---|
| Wrecked south | Wrecked | no | high | 1 |
| Kludged south | Kludged | no | high | 1 |
| Repaired south | Repaired | no | medium | 1 |
| Pristine south | Pristine | yes | high | 1 |
| Wrecked east | Wrecked | no | high | 2 (round 1: Wrecked, no) |
| Kludged east | Kludged | no | high | 2 (round 1: Kludged, no) |
| Repaired east | Repaired | no | medium | 1 |
| Pristine east | Pristine | yes | medium | 1 |
| Wrecked north | Wrecked | no | high | 1 |
| Kludged north | Kludged | no | medium | 1 |
| Repaired north | Repaired | no | high | 2 (round 1: Repaired, no) |
| Pristine north | Pristine | yes | high | 1 |
| Wrecked west | Wrecked | no | high | 1 |
| Kludged west | Kludged | no | medium | 1 |
| Repaired west | Repaired | no | medium | 1 |
| Pristine west | Pristine | yes | high | 1 |

**One machine** (`judge/machine_<facing>_r<round>.json`):
- south YES, west YES;
- north YES in round 1, and YES again after Repaired north was redrawn;
- east PARTLY in round 1. Its two flaws: Kludged east spilled past the footprint, and Wrecked and Kludged east had a
  fallen small tank outside the frame. After the redraws, east is YES.

**Rotation** (`judge/rotation_<Level>_r<round>.json`):
- **Wrecked:** MOSTLY in round 1 with no flaw, SENSIBLE in round 2.
- **Kludged:** MOSTLY in round 1, with two flaws in east: the chimney on the wrong side, and an extra stubbed cylinder
  with an unpatched hole. Kludged east was redrawn. Round 2 is still MOSTLY, with one flaw in east, in two places: open
  glowing holes on the column and on the receiver, where the table hides those wounds. **Not fixed.**
- **Repaired:** MOSTLY in round 1, with one flaw: north drew the front's orange end cap on the feed tank's back end.
  Repaired north was redrawn. Round 2 is MOSTLY with no flaw.

**A flaw that I ruled a wrong reading.** In the second check of Repaired north, the judge wrote that the footprint is
"roughly square, about 4 x 4 cells" and that the camera is "straight-on". At the game's size the pristine north measures
283 x 260 px and Repaired north 275 x 253 px [measured]: the same extent, from the same camera. The judge saw the picture
alone, with nothing to compare it with. The same judge answered "Repaired" and "no" for this picture.

## What failed

- **Kludged east: the rotation flaw above.** It had two draws and two checks, and the brief allows no third check. The
  cause: Wrecked east has general holes on the faces of the column and the receiver that this facing shows. Kludged
  rightly leaves holes that are "still open" glowing, and the judge reads them as the named wounds on the wrong side. Next
  I would try one of these:
  - redraw Wrecked east with its general holes kept off the faces of the column and the receiver that the east facing
    shows;
  - add to the story a "general holes" site per part with its own Kludged form: small scrap patches, never a glow, on the
    faces where a named wound is hidden.
- **Codex grows a chained edit.**
  - Kludged south A and B, and Repaired south A and B, drew the column and the receiver up to 1.4 times as wide as the
    pristine ones.
  - The size holder (the pristine picture as an extra image) and the fit brought the silhouette overlap back to 0.84 to
    0.90. Rounds C and D used them.
- **Wound sides in round 1.** Wrecked west put the column wound on the column's back side, and Wrecked north caved in
  the tank's visible back end. The side and end words fixed both in round 2.
- **Repaired west drew the wrong view in round 1:** the long front view of image 2. The rule "keep image 1's narrow end
  view" fixed it.
- **Polish that the judge listed.** Each item is minor and none stops a picture:
  - Repaired west has its olive blister on the right side of the column (the table says left).
  - The skid's repaired corner moves between facings.
  - Repaired east shows olive panels on the column, bare exchanger fins and an olive tank in the frame.
  - Kludged north has grey smoke where the other facings have black.
  - The pump box clamp in Repaired south reads as a pipe elbow.

## What it cost

- **Codex `$imagegen` calls: 29.** Wrecked south 2 candidates; Kludged south 4; Repaired south 4; Wrecked east, north and
  west 7; Kludged 5; Repaired 7.
- **Rounds per picture (the art pipeline's cap is 3):**
  - 3 rounds: Wrecked east and Repaired north;
  - 1 round: Wrecked south and Kludged west;
  - 2 rounds: each of the other eight.
- **Judge calls: 31 Opus calls.** That is 19 single-picture level checks, 6 one-machine checks and 6 rotation checks, of
  14 to 62 s each [measured].
- **The Codex account** read 60% left before the first batch and 60% after the last. The system account read 44% at the
  start and 41% at the end.
- **Wall time:** about 50 minutes.

## What the other three works need

The Desal Plant, the Detox Works and the Pumping Station follow his verdict on this image.
- **A footprint first** (`RIMMANDRAKE_DESIGN_FOUR_WORKS_FOOTPRINTS_BY_USEFULNESS_WITH_HIM`). The pumping station must look
  VERY powerful beside a 1-cell pump.
- **A part map and four pristine pictures per work, by the method of 2026-11-29.** Only the tar refinery has them today.
- **A story map per work:** about 12 sites, each with its Wrecked, Kludged and Repaired form, in a copy of `story.py`.
  This is the only hand work, about 20 minutes a machine. Give an `ENDS` entry to each part whose wound sits at one end.
- **The prompts carry over unchanged.** `draw4.py`, `blind.py` and `pick.py` are generic except for their paths.
  - With all of this run's prompt rules in place from the start, expect about 18 to 20 Codex calls and about 25 judge
    calls per work, not 29 and 31 [guess ~60%].
  - Expect about 50 minutes per work [guess ~60%].
- **Before an install** (a later item), as on 2026-11-29:
  - crop the 1024 canvas to the machine and set `drawSize` and `drawOffset` from the crop;
  - trim the alpha haze;
  - switch the def to `Graphic_Multi`.

## Polish

- `polish:` On the pick image, the human stands in the label column, not on a cell grid. A faint cell grid under one
  picture would show the 2 x 4 footprint.
