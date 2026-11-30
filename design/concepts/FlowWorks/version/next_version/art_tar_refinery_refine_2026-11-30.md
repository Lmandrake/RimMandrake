# The tar refinery's four levels, refined, and the first step on the rotations

Item `RIMMANDRAKE_REFINE_TAR_REFINERY_CLAMPS_GRIP_PRISTINE_GLOWS`. Run from 8:23 AM to 8:55 AM PST 2026-11-30. The run
follows his verdict of about 8:05 AM (`works_four_levels_guidance_2026-11-30.md`, the last section). Nothing is
installed: no def, no texture in `Textures/`, no C#.

Pick image: `D:\ClaudeWork\rimmandrake\showings\flowworks_art_sheets_20261130\pick\flowworks_tar_refinery_refine.png`

- Row 1: the four levels in the south facing, large. Beside each one is the picture that he judged this morning, small,
  marked "before".
- Row 2: the new Pristine in four facings.
- Row 3: the Wrecked trial in four facings.
- At the bottom: each picture at true scale beside a vanilla human, at 100 px a cell.
- Under each picture: what the blind judge named it, the technology that it saw, and its verdict on each clamp.

All files: `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_refine/`
(`D:\Luke\dev\RimMandrake\src\RimMandrake\FlowWorks\art_source\NextArt_2026-11-30\tar_refinery_refine\`). `refine.py`
holds every prompt, the draw, the sheet, the blind check and the pick image.

## Verdict

- **Clamps grip.** On every picture, the judge listed every clamp and said whether its jaws close on something. The
  only C-clamp is on Repaired. That clamp hangs on the left edge of the blue exchanger housing, and the lid's lip lies
  between its screw pad and its lower jaw. The judge's verdict: "grips". Every other clamp that the judge listed is a
  band round a hose or pipe joint, and all of them read "grips".
- **One exception, on Kludged.** The judge of Kludged round 2 listed the two yellow ratchet straps round the split
  feed tank as a clamp, and called them "flat": "bands around the tank body alone; they hold no patch or seam". The
  same straps were in Kludged round 1, and that judge did not call them clamps. They are straps, not clamps. The blind
  check allows no third check, so this verdict stands as the judge wrote it. The pick image shows it in red, with its
  place.
- **The cloth ties are kept.** Kludged keeps the knotted rope and cloth lashings of the picture that he judged. The
  judge listed seven ties on Kludged round 1: on the hose, the ladder rungs, the plank platform, the blue drum, the
  computer box, the radiator and the corrugated sheet.
- **Pristine reads as science fiction.** The blind judge named the technology of all four Pristine facings "spacer".
  The pictures show white ceramic composite shells, cyan LED rings on the column and the receiver, green and amber
  status lights, a level gauge on the feed tank, a glass readout on the pump box and a lit line along the base plate.
  For each facing the judge also answered "yes" to "does it still read as a refinery of tar or oil?".
- **The repairs stand out on Repaired, and only weakly on Kludged.**
  - Repaired: the judge named its technology "spacer". White composite and lit cyan LED rings survive between olive,
    orange and blue patches, copper pipe and big bolts.
  - Kludged: the judge named its technology "industrial" in both rounds. Round 2 kept every fix and brought back large
    areas of cracked white composite and short lengths of lit cyan LED. That shows at the large size. At the game's
    size, the judge still saw "cyan status-light strips ... the only sci-fi touch".
- **Each level reads loudly.** Each of the 11 offered pictures was shown alone at the game's size. The judge named the
  level of each one right, and answered "no" to "could this pass for Pristine?" for each one that is not Pristine. The
  four new south levels side by side: "one machine in four states" YES, every level mapped right, in both checks.
- **His method for the rotations holds.** One Codex edit of one 2 x 2 sheet of the four Pristine facings degraded all
  four together. Its second draw passed the turning check with no flaw: each wound is in the right place for each
  facing. It took 3 calls; one call is enough when the prompt is right from the start (see below).

## Changes against the image that he judged

### Pristine: a spacer machine

The new Pristine south is one Codex edit of the pristine south of 2026-11-29. The edit keeps each part, its place and
its size. Its silhouette overlaps the old one by 0.967 [measured, `accepted.json`]. The prompt (`PRISTINE_SOUTH` and
`SPACER` in `refine.py`):

> Redraw this SAME machine, every part in exactly its place and at exactly its size, as a spacer machine of science
> fiction: seamless white and pale-grey ceramic composite shells with fine panel lines, dark graphite trim and frames,
> brushed titanium pipes with neat chrome couplings, thin glowing cyan LED light strips set into the shells (rings
> round the column and the receiver, a line along the skid), small green and amber status lights, a dark glass control
> panel with a steady glowing cyan readout. Keep every part and its shape: [each part, with its spacer form] ... Nothing
> is timber any more. It still reads at a glance as a tar refinery, only built by a far more advanced civilisation.

- The red vessel stays red, and the feed tank stays black, so that each part keeps its look across the levels.
- The timber skid and the timber frames became graphite. The words of `story.py` that say "timber" are taken out
  (`_despace`).

### Each level drawn from the new Pristine, with what he accepted carried over

- Wrecked south is drawn from the new Pristine south. Kludged south is drawn from the new Wrecked, and Repaired south
  from the new Kludged, as before.
- New: each level also gets the picture of the same level that he judged ("before") as image 2. The prompt says that
  he accepted it, so its wounds, fixes, patches and lashings carry over, except where the new rules differ.
- `SURFACE` now puts spacer parts under the ruin: cracked white composite and dead LED strips at Wrecked, a few broken
  lengths of LED lit again at Kludged, and LED strips that survive between the crude patches at Repaired.
- Kludged and Repaired name their repair materials as baseline technology: plain steel, bolts, rubber hoses, a car
  radiator, a gas bottle, plastic drums, rope and knotted cloth strips.

### No smoke, flame or moving light in the pictures

- Every prompt carries `STEADY`: "Draw no smoke, no steam, no flame, no sparks and no glow from inside a hole; a steady
  lamp, LED or screen may be lit". Kludged says that the open holes are dark.
- The forms of `story.py` that held smoke, a glow or a blinking lamp are replaced in `OVERRIDES`: the column wound,
  the column top, the chimney and the pump box at Kludged.
- The judge found no smoke, flame or sparks in any picture. Its question 4 asks about them as a flaw.

### Clamps

- Every prompt of Kludged and Repaired carries `CLAMP`: "Every clamp in the picture GRIPS something, and both of its
  jaws show ... Draw NO clamp lying flat on a face with nothing between its jaws, and NO half clamp. Where a clamp
  cannot show both jaws, use bolts instead."
- Repaired had two clamps before. The one on the pump box lid is replaced with a row of big hex bolts. The one on the
  exchanger housing stays, because it is his own image ("Like a computer with a clamp still holding the case closed").
- **Three rounds for that clamp:**
  - Round 1 (A, B): the rule above, and a clamp "at the housing's top front CORNER". Codex drew the clamp flat on the
    front face both times.
  - Round 2 (C, D): a lid flange and a box flange that stick out toward the camera, with the clamp squeezing them. Codex
    drew no flange, and drew the clamp flat on the face again both times.
  - Round 3 (E, F): a focused edit of C that changes only the clamp, with the prompt `CLAMP_FIX`. The clamp hangs on
    the housing's LEFT edge "like a clamp on the edge of a table". The back of its C-frame stands outside the housing,
    its screw presses down on the lid's overhanging lip, and its lower jaw presses up under that lip. E grips; E is
    taken.
- **The lesson:** Codex draws a clamp that grips when the clamp hangs on an edge of the silhouette, so that its frame is
  in free air. On a face seen head-on, Codex lays it flat, whatever the words.

### Kludged round 2: more of the spacer machine under the salvage

The judge of round 1 named Kludged's technology "industrial". Round 2 is a focused edit of the round-1 picture with
the prompt `SPACER_SHOW`. The edit keeps every fix and brings back the white composite and broken LED strips where no
fix covers. It was taken, for what it shows at the large size.

It cost one thing: the feed tank turned pale, where the other levels have it dark. The one-machine judge called that
polish ("the colour shift weakens the same-part reading a little"). The round-1 picture is kept in agent storage at
`D:\ClaudeWork\rimmandrake\art\tar_refinery_refine_raw_2026-11-30\Kludged_south_round1_accepted.png`.

## The rotations: his method, tried on Wrecked

- **The Pristine first.** Pristine east, north and west are each one Codex edit of the 2026-11-29 pristine picture of
  that facing (for the camera and the place of each part), with the new Pristine south as image 2 (for the look).
  Their silhouettes overlap the old ones by 0.974 to 0.986.
- **Turning check of the four Pristine facings:** MOSTLY, one machine YES, no flaw. Six polish notes, four of them on
  east:
  - its pipe route ends in an extra stack;
  - the tank flange moved to the tank's side;
  - the exchanger is set back;
  - the tank frame cannot be found.
- **The trial.** `make_sheet` crops the four new Pristine facings to one common square, at one scale, and lays them out
  as one 2 x 2 sheet (`sheet/pristine_sheet.png`). One Codex edit degrades all four. Its inputs:
  - the sheet, as image 1;
  - the new Wrecked south, as image 2, for the look;
  - the visible wound list of each facing, from `story_table.md`.
  `cut_sheet` cuts the result back into four facings, puts each on the 1024 canvas, and fits it onto its Pristine
  silhouette (overlap 0.81 to 0.84).
- **Sheet round 1 (A, B; A taken).** Turning check: MOSTLY, with one flaw. North kept the tank frame whole with both
  tanks, while south has it collapsed. Every other wound was in its place: the column wound is on the right in south,
  on the left in west, at the left edge in north, and absent in east. The tank's caved end is right in east, and its
  back end is whole in north.
- **Sheet round 2 (C).** The prompt adds `EVERY`, a short list of the wounds that are the same in every picture: the
  overhead pipe gone, the red vessel gone, the cap gone, the platform torn, the chimney snapped, the tank frame half
  collapsed "in every picture, the back view too", and the fins gone. Turning check: MOSTLY, one machine YES, **no
  flaw**, and four polish notes (the skid's broken corner at the near right in north, no ladder stub in west, no tar
  seep in north, the receiver hole a little high in west). Each facing alone: named Wrecked, "could pass for Pristine"
  no.
- **Does his method hold? Yes.** Before, each facing was one edit that saw only that facing, plus the south picture
  for the look. That method cost Wrecked 7 calls for east, north and west, and its Kludged east kept a turning flaw
  after two draws. The sheet method cost 3 calls for the four facings: two in round 1, and one in round 2 after the
  `EVERY` list was added. With `EVERY` in the prompt from the start, expect 1 or 2 calls per level for the four
  facings [guess ~65%].
- **What the sheet costs in detail.** Each facing is drawn in a 496 px cell, not on a 1024 canvas. The game shows the
  canvas at about 385 px, so the detail is enough for the game, but the large pictures are softer than the south
  pictures. An edit at a larger sheet size would keep more detail. The image tool chooses its own output size here
  (1254 x 1254).
- **Not done in this run, by the brief:** Kludged and Repaired in east, north and west. Those wait for his verdict on
  this image.

## The blind check

The judge is Opus, through the art evaluation pipeline's own call (`art_eval/runner.py` `call_claude`), and it drew no
picture. It sees each picture alone, at the game's size on plain ground, under a random name. It names the level,
answers "could this pass for Pristine?" and names the technology. Then it reads the same picture at full size and lists
every clamp and every cloth tie. Records: `judge/blind_<picture>_r<round>.json`.

| picture | named | could pass for Pristine | confidence | technology | clamps (judge's verdict) | check |
|---|---|---|---|---|---|---|
| Wrecked south | Wrecked | no | high | industrial | none | 1 |
| Kludged south | Kludged | no | high | industrial | grips x4, flat x1 (the tank straps) | 2 (round 1: Kludged, no, grips x3) |
| Repaired south | Repaired | no | high | spacer | grips x4 (the C-clamp and three sets of pipe bands) | 1 |
| Pristine south | Pristine | yes | high | spacer | grips x2 (pipe collars) | 1 |
| Pristine east | Pristine | yes | high | spacer | grips x3 | 1 |
| Pristine north | Pristine | yes | high | spacer | grips x4 | 1 |
| Pristine west | Pristine | yes | high | spacer | grips x4 | 1 |
| Wrecked trial south | Wrecked | no | high | industrial | none | 2 (round 1: Wrecked, no) |
| Wrecked trial east | Wrecked | no | high | industrial | none | 2 (round 1: Wrecked, no) |
| Wrecked trial north | Wrecked | no | high | industrial | none | 2 (round 1: Wrecked, no) |
| Wrecked trial west | Wrecked | no | high | industrial | none | 2 (round 1: Wrecked, no) |

- **One machine** (`judge/machine_south_r<n>.json`), the four new south levels shuffled: YES with every level mapped
  right, both before and after Kludged round 2.
- **Turning** (`judge/turning_<set>_r<n>.json`): Pristine MOSTLY with no flaw; Wrecked trial MOSTLY with no flaw in
  round 2.
- **A flaw that I ruled a wrong reading.** The round-1 judge of Wrecked trial south wrote that the picture is "roughly
  square (about 300x277 px at game size), not the 2:1 shape a 2x4-cell footprint calls for". At the game's size, the
  trial south measures 271 x 252 px and the new Pristine south 261 x 243 px [measured]: the same extent. The tall
  column makes the picture near square, as in the picture that he judged. The run before ruled the same reading on
  Repaired north.

## Emitter list: where smoke, flame and moving light belong

No picture holds smoke, flame or moving light. A later build animates them as a layer on top of the picture.

- Each row names its part by its name in `PARTS` (`../../NextArt_2026-11-29/tar_refinery_three_states/geometry.py`).
- Each facing column says whether the place shows (full, partial or hidden), from `story_table.json`.
- A steady LED or screen stays in the picture.
- The cost of the layer in the game is not measured.

| level | part (PARTS) | what moves | south | east | north | west |
|---|---|---|---|---|---|---|
| Pristine | column | a slow pulse along the cyan LED rings (moving light) | full | full | full | full |
| Pristine | pump_box | status lights that blink (moving light) | full | partial | partial | hidden |
| Pristine | chimney | a faint heat shimmer at its top while the machine works | partial | partial | full | full |
| Wrecked | none | the wreck is dead: nothing moves | | | | |
| Kludged | column | smoke and a flickering orange glow from the open part of the column wound | full | hidden | partial | full |
| Kludged | column_cap | smoke curling from under the oil drum that replaces the cap | full | full | full | full |
| Kludged | chimney | black smoke from the stovepipe top | partial | partial | full | full |
| Kludged | drop_pipe | a tar drip from the hose's rag-wrapped joint (the hose replaces overhead_pipe and drop_pipe) | full | partial | full | full |
| Kludged | pump_box | the salvaged computer's lamps blinking (moving light) | full | partial | partial | hidden |
| Kludged | feed_tank | tar weeping from the seams of the riveted end dish | full | full | full | partial |
| Repaired | chimney | thin grey smoke from its top while the machine works | partial | partial | full | full |
| Repaired | column | the surviving cyan LED ring pulsing, broken where the olive patch cuts it (moving light) | full | full | full | full |
| Repaired | pump_box | status lights that blink (moving light) | full | partial | partial | hidden |

`refine.py emitters` prints this table from `EMITTERS`.

## What failed

- **The clamp, rounds 1 and 2.** Four drawings laid the C-clamp flat on the housing's face, against prompts that said
  not to. Round 3 fixed it with a focused edit (above).
- **Kludged does not read as spacer at the game's size.** Two rounds; the judge named its technology "industrial" both
  times. Round 2 shows the white composite at the large size. Next I would try one of these:
  - keep the Pristine feed tank black and the column white with lit LED rings, and let the fixes cover less of the
    column;
  - draw Kludged from Wrecked with fewer, larger fixes, so that more bare composite shows.
- **Wrecked reads as "industrial"** in all five Wrecked pictures. The brief asks spacer of Pristine and contrast at the
  repair levels, not of Wrecked, so this is no failure of the brief. But only the dead column display and a little
  white composite tell that the wreck was once a spacer machine.
- **The Kludged feed tank** turned pale in round 2 (above).

## What it cost

- **Codex `$imagegen` calls: 20.**
  - Pristine: south 2 candidates; east, north and west 1 each.
  - Wrecked south: 2.
  - Kludged south: 2, then 2 in round 2.
  - Repaired south: 6, in three rounds of 2.
  - Wrecked sheet: 3 (2 in round 1, 1 in round 2).
- **Rounds per picture** (the art pipeline's cap is 3): Repaired south 3; Kludged south 2; Wrecked sheet 2; each other
  picture 1.
- **Judge calls: 21 Opus calls.** That is 16 single-picture checks, 2 one-machine checks and 3 turning checks.
- **The Codex account** read 60% left before the first batch and 59% after the last [measured, `./acct status`]. The
  system account read 38% at the start and 37% at the end.
- **Wall time:** about 32 minutes.
- **Raw Codex outputs** are kept out of the repo, in agent storage at
  `D:\ClaudeWork\rimmandrake\art\tar_refinery_refine_raw_2026-11-30\`. That folder holds the 20 raw PNGs (every rejected
  candidate among them) with their logs, the round-1 Kludged picture, and the four trial pictures of sheet round 1
  (`trial_r1\`). Every prompt is committed in `raw/*.prompt.txt`.

## Polish

- `polish:` On the pick image, row 3's pictures are softer than row 1's, because the sheet draws each facing in a 496
  px cell.
- `polish:` Pristine east: the judge's four polish notes (above). Fix them at the next Pristine redraw, before Kludged
  and Repaired turn.
