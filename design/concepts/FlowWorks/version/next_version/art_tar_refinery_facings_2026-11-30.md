# The tar refinery's Kludged and Repaired levels in the east, north and west facings, by his sheet method

Item `RIMMANDRAKE_DRAW_TAR_REFINERY_KLUDGED_REPAIRED_THREE_FACINGS_HIS_SHEET_METHOD`. Run from 6:05 PM to about 6:25 PM
PST 2026-11-30. The run follows his pass of the refine round (about 5:55 PM PST 2026-11-30: "Wow. That tar refinery
refine round looks superb. Well done.") and his card answer "Do (1)". Nothing is installed: no def, no texture in
`Textures/`, no C#.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_all_facings.png`

- A grid of four rows and four columns. The rows are Pristine, Wrecked, Kludged and Repaired. The columns are south,
  east, north and west.
- The six new pictures are marked NEW. Under each new picture is what the blind judge named it, and its clamps.
- A red frame and the word FAILED mark a failed check. The three new Repaired pictures carry the frame for their clamp
  (below).
- At the bottom: the six new pictures at true scale beside a vanilla human, at 100 px a cell.
- The Wrecked east, north and west pictures are the Wrecked trial of the run before (`TarRefinery_WreckedTrial_*`).
  The south pictures and the Pristine row are the ones that he passed.

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_facings/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-30\tar_refinery_facings\`). `facings.py`
holds every prompt, the sheets, the cut, both checks and the pick image. It builds on `../tar_refinery_refine/refine.py`
and uses that file's crop boxes, site lists, rules (`CLAMP`, `STEADY`, `SURFACE`) and judges.

## Verdict

- **The sheet method held for Kludged.** One sheet edit made all four facings. The turning check: SENSIBLE, one
  machine YES, no flaw. Each new facing alone: named Kludged, "could pass for Pristine" no, confidence high.
- **The sheet method held for Repaired on the place of each mend, after two rounds.** The round-2 sheet passed the
  turning check: SENSIBLE, one machine YES, no flaw. Each new facing alone: named Repaired, "could pass for Pristine"
  no, technology spacer.
- **The Repaired clamp failed in east, north and west.** The judge read the C-clamp on the blue exchanger housing as
  "half" in east and west (the screw presses down on the lid; no lower jaw shows) and as "flat" in north (the screw end
  and the lower jaw rest on the front face). The check cap of the brief allows no third check, so these verdicts stand.
  The pick image shows the three pictures in red frames, because nothing better is in their place: the round-1 set
  gripped in east and north but had three turning flaws.
- **The passed south pictures stay.** The sheet's own south was used only to see if the edit agreed with it. Silhouette
  overlap of the sheet's south with the passed south: Kludged 0.865, Repaired 0.876 [measured, `accepted.json`]. The
  turning check ran on the passed south with the three new facings, so every agreement is with the passed south.
- **Everything that he passed in the south holds in the new facings.**
  - Kludged keeps the knotted rope and cloth ties. The judge listed 6 ties in east, 3 in north and 6 in west: on the
    platform planks, the hose's rag joint, the ladder rungs, the computer box, the blue drum's frame, the stovepipe and
    the gas cylinder.
  - Kludged keeps its yellow ratchet straps round the feed tank and the column. The judge listed some of the straps as
    "flat" clamps (east: 3; north: the tank straps and the bands round the jerry can). By the brief, a strap that goes
    round a part is not a flat clamp, so the straps stay. The pick image counts them as "straps round a part", not as
    failures.
  - The repairs are baseline technology on a spacer machine: cracked white composite with short lit cyan LED lengths
    under the salvage, and on Repaired, steady cyan LED rings and green lights between olive, orange and blue patches.
- **No smoke, flame or moving light is in any new picture.** The judge found none (question 4). The caged work lamps of
  Kludged and the LEDs, readouts and status lights of Repaired are steady.
- **The Pristine and Wrecked pictures were not redrawn.** No turning check found a Kludged or Repaired facing that
  could not agree with them.

## How the sheets were made

- **Sheet A** (his method as he said it): the 2 x 2 sheet of the four Pristine facings of the run before
  (`../tar_refinery_refine/sheet/pristine_sheet.png`, the same crop boxes), degraded in one edit.
- **Sheet B**: the same sheet with its south cell already holding the passed south. The edit keeps that cell and
  degrades the other three to agree with it (`sheet/<Level>_input_B.png`).
- Every edit takes the passed south of the level as image 2.
- Each prompt (`raw/<sheet>.prompt.txt`) is `sheet_prompt` of `facings.py`:
  - the passed south as image 2, with the order to copy each fix onto the same part in each picture (`PASSED`);
  - the level's surface (`SURFACE` of `refine.py`);
  - `EVERY`: the list of the fixes that are the same in all four pictures, read off the passed south. It names, for
    Kludged, the oil drum cap, the plank platform, the hose, the strap round the column, the gas cylinder, the radiator,
    the tank straps, the computer box, the blue drum and the stovepipe. For Repaired, it names the galvanised cap, the
    copper pipe and its joint box, the yellow ladder, the yellow vessel, the blue housing, the orange end cap, the olive
    pump-box lid, the rebuilt tank frame and the two-metal chimney;
  - the per-picture site list of the story table (`site_items` of `refine.py`);
  - `CLAMP` and `STEADY` of `refine.py`.
- For Repaired, the clamp text of the story site is replaced by the clamp that he passed: it hangs on the housing's
  edge on the feed-tank side, its frame in free air, its screw on the lid's lip and its lower jaw under it.

### Kludged: one round

- Round 1 drew sheet A and sheet B. B was taken, by the maker's look. Its north has the gas cylinder low at the right,
  where the story table puts the red vessel's place; A's north has it high beside the column.

### Repaired: two rounds

- Round 1 drew sheet A and sheet B. A was taken, because only A showed the blue housing and its clamp in east. The
  turning check of A found three flaws:
  - west kept the exchanger as bare cyan fins, with no housing and no clamp;
  - east kept a bare fin stack beside the new housing, so the exchanger stood in two places;
  - west put the olive column patch right of the column's display, where the Wrecked and Kludged west pictures have the
    wound on the left.
- Round 2 drew two sheets:
  - C: a focused edit of sheet A that changes only the three flaws (`REPAIRED_FIX`);
  - D: a new sheet A with `EXCHANGER_EVERY` added to the prompt: "In EVERY picture those fins are hidden completely
    inside the bulky faded-blue housing, which stands exactly where the fins stood: draw NO bare cyan fins anywhere. In
    the bottom right picture the olive-green column patch sits on the LEFT side of the column as you see it."
- D was taken. In C, the olive patch of west stayed partly on the right. D passed the turning check with no flaw.

## The answers of both checks

The judge is Opus, through the art evaluation pipeline's own call (`art_eval/runner.py` `call_claude`, by `refine.py`
`one` and `turning`). It drew no picture. Records: `judge/blind_<Level>_<view>_r<round>.json` and
`judge/turning_<Level>_r<round>.json`.

### The blind check (each picture alone at the game's size, then its clamps at full size)

| picture | round | named | could pass for Pristine | confidence | technology | clamps (judge's verdict) |
|---|---|---|---|---|---|---|
| Kludged east | 1 | Kludged | no | high | industrial | grips x1; "flat" x3 = the yellow straps round the column and the tank (straps, by the brief) |
| Kludged north | 1 | Kludged | no | high | industrial | grips x6; "flat" x2 = the straps round the tank and the bands round the jerry can (straps, by the brief) |
| Kludged west | 1 | Kludged | no | high | industrial | grips x4 |
| Repaired east | 1 (sheet A) | Repaired | no | medium | spacer | grips x1 (the C-clamp) |
| Repaired north | 1 (sheet A) | Repaired | no | medium | spacer | grips x1 (the C-clamp) |
| Repaired west | 1 (sheet A) | Repaired | no | medium | industrial | half x2 (bands on the far-left pipe) |
| Repaired east | 2 (sheet D) | Repaired | no | medium | spacer | **half x1**: the C-clamp on top of the blue box, no lower jaw |
| Repaired north | 2 (sheet D) | Repaired | no | medium | spacer | **flat x1**: the C-clamp on the front of the blue box |
| Repaired west | 2 (sheet D) | Repaired | no | medium | spacer | **half x1**: the C-clamp over the blue box, no lower jaw; grips x6 (pipe collars and brackets) |

- No picture had a flaw that would stop it in a game (question 4), except one wrong reading. The judge of Repaired
  north round 1 wrote that the picture is "close to square ... not the 1:2 shape". The run before measured the same
  near-square extent on the Pristine that he passed, so I ruled it a wrong reading, as the run before did.

### The turning check (the passed south and the three new facings, beside the story table)

| set | round | rotation | one machine | flaws | polish |
|---|---|---|---|---|---|
| Kludged | 1 | SENSIBLE | YES | none | 3: the north column wound shows nearly in full; the west gas cylinder stands centre-left, the table puts it right; the south computer box has three lamps, not two |
| Repaired | 1 (sheet A) | MOSTLY | PARTLY | 3 (above) | 6 |
| Repaired | 2 (sheet D) | SENSIBLE | YES | none | 4: the west chimney is galvanised from base to cap; the cap is about as wide as the column, not wider; the tank frame and the pump box are hard to see in east |

## Emitter list of the new facings: where smoke, flame and moving light belong

No picture holds smoke, flame or moving light. A later build animates them as a layer on top of the picture. Each row
names its part by its name in `PARTS` (`../../NextArt_2026-11-29/tar_refinery_three_states/geometry.py`). Each facing
cell says where the place is in that picture, as drawn. The south column is in `art_tar_refinery_refine_2026-11-30.md`.

| level | part (PARTS) | what moves | east | north | west |
|---|---|---|---|---|---|
| Kludged | column | smoke and a flickering orange glow from the open part of the column wound | hidden | the left side of the column, middle height: the gap at the left of the red plate | the left side of the column, upper middle: the gap above the red plate |
| Kludged | column_cap | smoke curling from under the oil drum that replaces the cap | top middle | top, right of middle | top middle |
| Kludged | chimney | black smoke from the stovepipe top | top left, above the drum | upper left, the snapped stovepipe top | right edge, middle height, the snapped stovepipe top |
| Kludged | drop_pipe | a tar drip from the hose's rag-wrapped joint | partial: the hose bend above the drum; the rag joint is behind it | top left, the rag wrap where the hose leaves the column top | top, right of the column, the rag wrap on the hose |
| Kludged | pump_box | the salvaged computer's lamps blinking (moving light) | right, middle height: the lamps beside the green screen | left, low middle: the lamps beside the green screen | hidden |
| Kludged | feed_tank | tar weeping from the seams of the riveted end dish | the tank's right end, low | hidden: the dish is on the far end; tar only from under that end | hidden: only the tank's top shows, behind the radiator |
| Repaired | chimney | thin grey smoke from its top while the machine works | top left, the small galvanised top beside the copper pipe | upper left, the galvanised top | right, the top of the tall galvanised stack |
| Repaired | column | the surviving cyan LED rings pulsing (moving light) | the two rings round the column, middle | the rings round the column, centre | the rings round the column; broken at the left where the olive patch cuts them |
| Repaired | pump_box | status lights that blink (moving light) | hidden behind the blue housing | left, low middle: the green readout under the olive lid | hidden |

## What failed

- **The Repaired clamp in east, north and west** (above). Round 1 had a clamp that gripped in east and north, but the
  exchanger was wrong in two facings. Round 2 fixed the exchanger, and the clamp lost its lower jaw in east and west and
  lay on the face in north. The next try: one focused edit of sheet D that changes only the clamp, with the words of
  `CLAMP_FIX` of `refine.py` (the clamp hangs on an edge of the silhouette, its frame in free air), and with this
  addition for each facing. In west the housing's feed-tank edge faces away, so west shows no clamp. In east and north
  the clamp hangs on the housing's edge beside the tank. That edit could not be checked in this run (the brief's check
  cap), so it is not drawn. It is filed as the item `RIMMANDRAKE_FIX_TAR_REFINERY_REPAIRED_CLAMP_GRIPS_THREE_FACINGS`.
- **The Kludged and Repaired machine bodies read "industrial"** in Kludged (all three) and in Repaired west round 1.
  Repaired round 2 reads "spacer" in all three. The run before saw the same on Kludged south. The brief asks no spacer
  reading of Kludged.

## What it cost

- **Codex `$imagegen` calls: 6.** Kludged: 2 (one round, sheets A and B). Repaired: 4 (round 1, sheets A and B;
  round 2, sheets C and D). That is 1 call per level when the first sheet is taken, against 7 calls for east, north and
  west by the method of one facing at a time on Wrecked (the run before). Each call took about 90 s.
- **Rounds per picture** (the art pipeline's cap is 3): Kludged 1; Repaired 2.
- **Judge calls: 12 Opus calls**: 9 blind checks and 3 turning checks.
- **The Codex account** read 59% left before the first batch, before round 2 and after the last call [measured,
  `./acct status`]: the account shows whole points, and six calls did not move it. The system account read 35% at the
  start and at the end.
- **Wall time:** about 20 minutes.
- **Raw Codex outputs** are kept out of the repo, in agent storage at
  `D:\ClaudeWork\rimmandrake\art\tar_refinery_facings_raw_2026-11-30\`: the six raw sheets with their logs. Every prompt
  is committed in `raw/*.prompt.txt`.

## Polish

- `polish:` Repaired west: the chimney is galvanised from base to cap, where south and north show a rust-brown lower half
  under a galvanised upper half (turning check, round 2).
- `polish:` Repaired, all facings: the galvanised cap is about as wide as the column, not wider (turning check, round 2).
- `polish:` Kludged north: the column wound shows nearly in full, where the table expects only its left edge (turning
  check, round 1).
- `polish:` The sheet draws each facing in a 496 px cell, so the new pictures are softer than the south pictures at the
  large size of the pick image.
