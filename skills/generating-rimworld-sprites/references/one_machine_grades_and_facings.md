# One machine in grades of wear and in four facings: Pristine first, then the grades, then the facings

This page tells you how to draw one building in several grades of wear (for example Wrecked, Kludged, Refurbished and
Pristine) and in the four facings (south, east, north, west), so that every picture is plainly the SAME machine and
every wound, fix and patch sits on the same part in every facing.

The method was made on the FlowWorks tar refinery in four runs. The user passed the result. This page writes the
order that those runs really used, with what failed on the way. It does not write the order from one sentence.

The user's words that ordered this page (about 9:40 PM PST 2026-11-30):

> Save the technique of drawing the pristine version of something, THEN learning how to degrade it various stages, THEN
> learning how to rotate it (if that is indeed what you did) by recording that in the art generation skills please as
> well as within the Wrecked Machines mod so we don't lose this useful technique.

## When to use this method

Use it when one thing needs pictures in two or more grades of wear AND in two or more facings. Examples: a FlowWorks
works machine in four grades, a Wrecked Machines machine line (Wrecked, Kludged, Refurbished, and the Pristine picture
that they come from).

Do not use it for one picture in one facing. Do not use it for a creature: a creature turns its body, and this method
holds a rigid part map.

## The grade names

The user's names, from Wrecked to new: **Wrecked, Kludged, Refurbished, Pristine** (the user's words of about 9:22 PM PST
2026-11-30). Older pages and the tar refinery's file names say **Repaired** for the grade Refurbished. They are the same
grade. Wrecked Machines calls the fourth level **Original**; its picture is the Pristine picture.

The user's guidance for each grade, and the improved prompts that drew them, are in
`old-designs:design/concepts/FlowWorks/version/next_version/works_four_levels_guidance_2026-11-30.md` and
`old-designs:design/concepts/FlowWorks/version/next_version/art_tar_refinery_four_levels_2026-11-30.md`. In short:

- **Wrecked:** the whole surface is ruined (rust, soot, dents), named key parts are GONE, big dark holes, nothing lit.
- **Kludged:** each wound of the wreck has a WRONG fix in the same place (a wrong-colour plate, a hose for a pipe, a
  car radiator for fins, a gas bottle for a lost vessel, rope and knotted cloth ties). A few lamps are lit.
- **Refurbished:** each wrong fix is now a permanent mend that still reads wrong (wrong-colour welded plates, a pipe of
  the wrong metal, a bulging housing, a clamp that holds a lid shut). No straps, rope, leaks or open holes.
- **Pristine:** the factory-new machine. For FlowWorks the user asked that it be spacer technology (white composite, steady
  cyan LEDs, status lights), so that the baseline repairs stand out against it.

The binding rule: each grade reads LOUDLY as its own grade at a glance, and no worn grade can pass for Pristine.

## The order that the record shows

| step | input | output | who decides |
|---|---|---|---|
| 1. Part map and story sites, offline | one picture of the machine, its footprint | a list of parts in cells, a list of story sites, and a table: for each site and facing, full, partial or hidden | the maker; a program draws the table |
| 2. Pristine in all four facings | the blockout of each facing (or a donor's four facings) and a look source | four Pristine pictures | a blind turning check; the user's look |
| 3. Each worn grade, SOUTH facing only, chained | the Pristine south; then each accepted grade | Wrecked south from Pristine south, Kludged south from Wrecked south, Refurbished south from Kludged south | a blind level check of each picture; a one-machine check of the four souths; the user's look |
| 4. The other three facings of each grade, all at once | ONE 2 x 2 sheet of the four Pristine facings, plus the accepted south of the grade | the grade's east, north and west, cut from one edited sheet | a blind turning check; a blind level check of each picture |
| 5. Focused repairs | one accepted picture (or sheet) with one flaw | the same picture with only that flaw changed | the same check that found the flaw, once more |
| 6. The pick image | the accepted pictures | one image: grades by facings, at true scale beside a vanilla human | the user |

**Where the record differs from the sentence "pristine, THEN degrade, THEN rotate":**

- The Pristine is turned to all four facings FIRST, before any damage. The damaged pictures are never turned.
- The degrade is learned on ONE facing (south), with the user's look, before any other facing of a worn grade is
  drawn.
- The other facings of a worn grade are not drawn by turning the south picture. They are drawn by degrading the four
  Pristine facings together, in one edit of one sheet, with the accepted south of that grade as the model of each
  wound.
- Before any picture, a part map and a list of story sites are written offline. The map says which facing can see each
  wound, and on which side of the picture.
- On the south facing the grades are chained (each from the grade before it). On the sheet, each grade is drawn from
  the Pristine sheet, not from the sheet of the grade before it.

The user proposed the sheet step the user, after the per-facing method kept a turning flaw: "you may need to generate
all the rotations of the Pristine building first, then attempt to degrade all of them at the same time to get
consistent effects" (about 8:05 AM PST 2026-11-30).

## Facing names: a trap that comes first

RimWorld names a texture by the rotation of the thing. The machine's front turns to face the rotation, and the camera
always looks from the bottom of the screen. So for a long machine:

| texture | what the camera sees |
|---|---|
| `_south` | the machine's front; its right end is on the right |
| `_east` | the machine's LEFT end (as south shows it); its long body runs away up the picture |
| `_north` | the machine's back; its left and right ends are swapped |
| `_west` | the machine's RIGHT end |

A wound on the machine's right end shows in full in **west**, at the right edge of south, at the left edge of north,
and is hidden in east. Write these words into every prompt (`FACING` in `draw4.py`, `WORDS` in `refine.py`). A prompt
that says only "east" gets the wrong end.

## Step 1: the part map and the story sites (offline)

- Write the machine as a list of parts in cells (`PARTS` in `geometry.py`): name, colour, kind (box or cylinder) and
  size. The tar refinery had 15 parts on a 4 x 2 footprint, read off its one shipping picture.
- `geometry.py` renders each facing with the RimWorld building camera (orthographic, 35 degrees above the horizon)
  into a flat-colour **blockout**, and finds which pixels of each site are the nearest surface.
- Write the story sites (`SITES` in `story.py`). A site is one place on the machine: a part, an arc of its surface and
  a band of height, or a whole part. Each site has one form per worn grade: the Wrecked wound, the Kludged fix of that
  wound, the Refurbished mend of that fix. One place carries the whole story. The tar refinery had 12 sites.
- A wound at one END of a part gets an `ENDS` entry, so each facing knows which end it sees.
- `story.py` writes `story_table.md` and `story_table.json`: for each site and facing, full, partial or hidden, where
  in the picture, and on which side of its part.
- The hand work is the parts and the sites: about 15 to 20 minutes for one machine on the tar refinery.

Commands (run from any folder; each script finds its files beside itself):

```
python3 src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/tar_refinery_three_states/geometry.py build
python3 src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/tar_refinery_four_levels/story.py
```

In the commands below, `.../` stands for `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/` before
`tar_refinery_three_states/`, and for `src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-30/` before every other
folder.

**When a donor has all four facings** (a Vanilla Expanded machine, for example), the donor facings can hold the layout
instead of a blockout. The story table still needs a part map: a donor picture says where a part is, not which facing
sees which side of it. A part map for a donor machine is not tried (UNMEASURED).

## Step 2: Pristine in all four facings

- **South first.** One Codex `$imagegen` edit. Image 1 holds the camera, the shape and the place of each part (the
  blockout, or the earlier Pristine). Image 2, if any, holds the look. The prompt says "every part in exactly its place
  and at exactly its size" and names each part with its new form (`PRISTINE_SOUTH` in `refine.py`).
- **Then east, north and west.** One edit each. Image 1 is that facing's blockout (or the earlier Pristine of that
  facing) for the camera and the place of each part. Image 2 is the accepted Pristine south for the look
  (`PRISTINE_TURN` in `refine.py`). East and west also get `KEEP_END`: "keep image 1's narrow END view; never turn it
  into the long front view of image 2".
- **Check where each part landed before any grade is drawn.** A painting can move a part away from its blockout (the
  first run's north exchanger). Then the story table is wrong for that facing. Redraw that Pristine, or correct the
  table from the painting (`OVERRIDES` in `geometry.py`).
- **The check:** the blind turning check of the four Pristine facings (Step 7) answers one machine YES with no flaw.

Commands used on the tar refinery:

```
python3 .../tar_refinery_three_states/draw.py pristine south east north west
python3 .../tar_refinery_refine/refine.py draw Pristine_south@A Pristine_south@B
python3 .../tar_refinery_refine/refine.py accept Pristine_south --tag A
python3 .../tar_refinery_refine/refine.py draw Pristine_east@A Pristine_north@A Pristine_west@A
python3 .../tar_refinery_refine/refine.py turning Pristine 1
```

## Step 3: each worn grade on the south facing alone, chained

- Wrecked south is one edit of the Pristine south. Kludged south is one edit of the accepted Wrecked south.
  Refurbished south is one edit of the accepted Kludged south. Each edit sees the picture of the grade before it, so
  each fix sits on its wound (`LEVEL_SOUTH` and `level_south()` in `refine.py`). In the refine round, each edit also
  got the earlier picture of the same grade that the user had judged, as image 2, so that what the user accepted carried
  over. A first draw of a new machine has no such picture.
- **Repaint the WHOLE machine.** The first run kept every pristine pixel outside small wound regions (a paste-back).
  That made the same machine exactly, and the user refused it: "the wrecked isn't wrecked enough". On the next run,
  which the user called "MUCH closer", about 70% of the machine's pixels changed by more than 40 grey levels against the
  Pristine.
- Every prompt carries:
  - `SURFACE[grade]`: what every surface shows at that grade, not only the sites;
  - the story sites that this facing shows, each at its place and side (`site_items()`), and the places that it hides,
    so that the model draws no wound there;
  - for Kludged and Refurbished, the Pristine picture of the same facing as a **size holder** (`HOLD`): "every part
    keeps exactly the width, height and place it has in image 3". Without it, a chained edit grew the column up to
    1.4 times as wide;
  - `CLAMP`, `STEADY` and `CAM` (see "Rules that every prompt carries").
- After each draw, `accept` fits the picture onto its input's silhouette (`fit()` in `draw4.py`: a scale from 0.75 to
  1.25 and a shift, best alpha overlap). A chained edit redraws the machine larger or higher, and the fit undoes that.
- Draw two candidates of each prompt (`@A`, `@B`). The maker picks one by eye; the blind checks then judge it.
- **The checks:** each picture alone in the blind level check, and the four souths in the one-machine check (Step 7).
  Then the user looks at the four souths. On the tar refinery, the Kludged and Refurbished sheets waited for the user's pass
  of the souths; the Wrecked sheet was a trial in the same run as the new souths.

```
python3 .../tar_refinery_refine/refine.py draw Wrecked_south@A Wrecked_south@B
python3 .../tar_refinery_refine/refine.py accept Wrecked_south --tag A
python3 .../tar_refinery_refine/refine.py judge 1 Wrecked_south Kludged_south Repaired_south Pristine_south
python3 .../tar_refinery_refine/refine.py machine 1
```

## Step 4: the other three facings of each grade, in one edit of one sheet

- `make_sheet()` (`refine.py sheet`) crops the four accepted Pristine facings to ONE square of one size, so that each
  part has one scale, and lays them out as one 2 x 2 sheet: south top left, east top right, north bottom left, west
  bottom right. It writes `sheet/pristine_sheet.png` and the crop boxes `sheet/boxes.json`.
- One Codex edit degrades the whole sheet (`sheet_prompt()` in `facings.py`, or in `refine.py` for Wrecked):
  - image 1 is the sheet (form A). Form B is the same sheet with its south cell already holding the accepted south of
    the grade, which the edit keeps (`FORM_B`); form B gave the Kludged set that was taken;
  - image 2 is the accepted south of the grade: "copy every fix onto the SAME part in each picture, seen from that
    picture's side" (`PASSED`);
  - `EVERY[grade]`: a short list of the wounds or fixes that are the same in all four pictures, read off the accepted
    south. Without this list, the first Wrecked sheet kept the north tank frame whole while south had it collapsed.
    With it, the next draw passed the turning check with no flaw;
  - the per-picture site list of the story table, named by the sheet place ("In the top right picture (its LEFT
    END ...)");
  - "Keep the sheet: four pictures in the same four places, each at the same size and in the same view, with
    transparent space between them. Every loose piece lies ON the skid, inside its picture, never between the
    pictures."
- `cut` cuts the sheet back into four facings, scales each tile back to its crop box, puts it on the 1024 canvas, and
  fits it onto its Pristine silhouette. The sheet's own south is used only to see if the edit agreed with the passed
  south: the passed south stays.
- **The checks:** the blind turning check of the passed south with the three new facings, and the blind level check of
  each new facing.

```
python3 .../tar_refinery_refine/refine.py draw Wrecked_sheet@C
python3 .../tar_refinery_refine/refine.py accept Wrecked_sheet --tag C
python3 .../tar_refinery_facings/facings.py draw Kludged@A Kludged@B
python3 .../tar_refinery_facings/facings.py look Kludged Kludged_sheet_A Kludged_sheet_B
python3 .../tar_refinery_facings/facings.py cut Kludged Kludged_sheet_B
python3 .../tar_refinery_facings/facings.py judge 1 Kludged_east Kludged_north Kludged_west
python3 .../tar_refinery_facings/facings.py turning Kludged 1
```

**What the sheet cost, against one facing at a time** (measured on the tar refinery): Wrecked by one facing at a time
took 7 Codex calls for east, north and west, and Kludged east kept a turning flaw after two draws. The sheet took 2 to
4 calls per grade for all three facings (two candidates a round), and each passed the turning check with no flaw.

**What the sheet costs in detail:** each facing gets a cell of about 496 px, against a 1024 canvas for one facing
alone. The tar refinery shows at about 385 px in the game, so that was enough. The pictures are softer at a large
size. For a machine that the game shows larger than the cell, see "What is not known".

## Step 5: focused repairs

- When a check finds one flaw, edit only that flaw. The prompt names the one thing to change and says "keep every
  other pixel of the machine as it is" (`CLAMP_FIX`, `SPACER_SHOW` in `refine.py`; `REPAIRED_FIX`, `CLAMP_SHEET_FIX`,
  `NORTH_CLAMP_FIX`, `LID_VIEW` in `facings.py`).
- For a fix that must agree across facings, edit the south first, then give the accepted south as image 2 to the edit
  of each other facing (`facings.py lid <view>@<tag>@<south tag>`).
- Measure that nothing else moved: at 128 px, blurred, the share of pixels that changed by more than 40, outside the
  flaw's box (`north_accept()` and `lid_accept()` in `facings.py`). The measure read 0.0 outside the box on a good repair, and 0.023 on a
  part planted 60 px away, so it sees a moved part. Codex re-renders every texture, so a full-size difference is no
  measure.
- A repair that moved no part keeps the turning verdict of the picture before it. A repair that moved a part needs the
  turning check again.

## Step 6: the pick image

One image for the user: the grades as rows, the facings as columns, a vanilla human at the same scale, and each
picture again at true scale. Under each picture: what the blind judge named it. A picture that failed a check gets a red
frame and the word FAILED. `refine.py pick <out.png>`, `facings.py pick <out.png>`, `facings.py clamppick <out.png>`.
Put it under `D:\ClaudeWork\rimmandrake\showings\` and look at it before the user does.

## Step 7: the checks

Codex draws. The judge is Opus through the art evaluation pipeline's own call (`call_claude` in
`src/RimMandrake/Utils/art_eval/runner.py`), so the judge never drew the picture. Each call works in its own folder,
with the picture under a random name. Records go to `judge/` beside the script.

| check | what the judge sees | the question | pass |
|---|---|---|---|
| **level** (`refine.py one`, `judge`) | one picture alone, at the game's size (64 px a cell) on plain ground, then at full size | which grade is it; could it pass for Pristine; what technology; any flaw that stops it in a game | the grade named right; "no" for every worn grade |
| **one machine** (`refine.py machine`) | the four grades of one facing side by side, unlabelled, shuffled | is this one machine in four states; map each picture to a grade | YES, and every grade mapped right |
| **turning** (`refine.py turning`, `facings.py turning`) | the four facings of one grade, beside the story table and the site forms | is each wound, fix and patch where the table puts it, on the right side for each facing | SENSIBLE (or MOSTLY with no item of severity flaw), one machine YES |
| **clamp** (question 5 of the level check, `CLAMP_QUESTION`) | the same picture at full size | for each clamp, name the TWO separate things between its jaws; do both pads touch; is the screw tight | `clamp_holds()` true for every clamp |

- A picture that no judge checked does not reach the user. After a repair, the check that found the flaw runs again
  on the repaired picture.
- The judge can misread a single picture. Twice it called a near-square picture "not the 2:1 shape of a 2 x 4
  footprint". The maker measured the same extent on the passed Pristine and ruled it a wrong reading, with the numbers
  on the result page. Rule a misreading only with a measurement.
- The clamp scoring has its own selftest: `python3 .../tar_refinery_refine/refine.py selftest-clamp` (red on an old
  "grips" answer or a bare verdict).

## Rules that every prompt carries

- **`CAM`** (`draw4.py`): the building camera (orthographic, about 35 degrees above the horizon, light from overhead
  and in front, round tops are ellipses about 0.56 as tall as wide), real transparent background, no ground, no cast
  shadow, no text, no drawn outline, and "make the changes big and bold, not fine detail".
- **`STEADY`** (`refine.py`): no smoke, steam, flame, sparks or glow from a hole in the picture. No lamp, LED or
  screen is lit either (§No lit light in permanent object art). Smoke, flame and light belong to a layer; `EMITTERS`
  lists where, by part and facing (`refine.py emitters`).
- **`CLAMP`** (`refine.py`), sharpened by the user (about 9:08 PM PST 2026-11-30): "Just please make sure the Clamps
  are actually applying useful pressure to clamp two things together: clamp something shut, clamp two objects
  together. That's what they're for. They are not adhered on the side of a box like an ornament." A clamp presses two
  named things together. Draw it where two parts meet at an edge of the silhouette (`LID_PARTS` and `LID_CLAMP` in
  `facings.py`: a separate lid slab on a rim flange, the clamp squeezing the two). A strap or a cloth tie round a part
  is a tie, not a clamp.
- **The footprint:** every fallen or added piece lies ON the skid, inside the outline. Nothing lies on the ground
  beside the machine.

## No lit light in permanent object art

The user, about 10:36 PM PST 2026-11-30: "For the smelter art, you should not encode glowing lights into an object. Lights should turn on when power is connected not as part of permanent art. But it's ok to keep them as suggestions. I think it would be very cool if the light flickered and erratically shone in the kludged and held solid in the refurbished with occasional pulses of power from within."

- **The rule, for all object art:** the permanent picture shows no lit light, flame or glow. Each lamp, LED strip,
  screen and heat ring stays in the picture as a dark, cold fixture. The light is a separate layer that the game draws
  only while the object works.
- **A machine's light is what it is.** For the smelter the user said, about 10:48 PM PST 2026-11-30: "The smelter's lights don't come from bulbs. It is a smelter. It's the presence of (or malfunctioning levels of) flame and smoke within." So the smelter's
  light is its fire, seen through the openings of its heat ring, with its smoke. Ask what makes the light of each
  machine before you draw it as bulbs.
- **The grades tell the story through the light:** its colour, how regularly it is present, and its animation (flicker
  or pulse). Kludged: malfunctioning, erratic, uneven colour, missing in some places. Refurbished: present everywhere,
  one colour, solid with occasional pulses. Pristine: steady and clean. Wrecked: cold and dark.

The method (the smelter, `src/RimMandrake/WreckedMachines/art_source/NextArt_2026-11-30/smelter_lights/lights.py`; result page
`old-designs:design/concepts/WreckedMachines/version/next_version/art_smelter_lights_2026-11-30.md`):

1. The lit picture is the suggestion. It shows where each light is and how it looks when on. Keep it on disk.
2. One edit draws the COLD picture: the same machine with no flame, glow or smoke, and every light a dark fixture. Where
   the lit picture shows the wrong light (bulbs where fire belongs), a second edit draws the WORKING picture.
3. Lay each edit onto its source canvas (Codex kept the framing: scale 0.998 to 1.000 and shift 0 on all 18 edits) and take only
   the zone that it changed on purpose. Outside that zone the result is the source picture to the pixel.
4. The layer is the exact alpha-over difference (working = cold, then the layer with a plain alpha blend). The game
   drives the layer's alpha by a strength: per region (each opening, wisp or lamp) for a flicker, one for the whole
   machine for a pulse.
5. The check by program: the pair rebuilds; nothing outside the zone changed; the zone is small. It is red on a planted
   moved part, a missing flame and a redrawn base. A blind judge decides whether each light reads as off.

What failed:

| failure | repair |
|---|---|
| A program cannot tell bright paint (a hazard stripe, a painted arrow, an orange cable) from a lamp left lit: both are bright, saturated pixels in the cold picture | the program reports such blobs as a reading; the blind judge decides "reads as off" |
| Codex left short cyan LED strips lit in two cold edits (Kludged east and north) | darken them by program at the strips of the working picture (`lights.py douse`); one repair look |
| The first prompt turned off bulbs; the user then said the smelter's light is its fire | ask what makes the light before the first draw |
| A pulse from 0.88 to 1.0 of the layer's strength was too faint to see | hold at 0.8 and pulse with a hotter, whiter glow of the same openings |

## What failed, and the repair

| failure | where it was seen | repair |
|---|---|---|
| The worn grades were timid; the user refused them | first run: per-facing edits pasted back only inside wound regions | repaint the whole machine at each grade (Step 3) |
| A correct wound was cut off | first run, north: the Pristine painting put the exchanger lower than the blockout | check where each part landed on the Pristine before drawing grades; correct the table (`OVERRIDES`) or redraw the Pristine |
| Wounds did not agree between facings (an open glowing hole on a face that hides that wound; a wound on the wrong side; the front's end cap drawn on the back end) | per-facing edits of Kludged east, Wrecked west, Repaired north | the 2 x 2 sheet with `EVERY` (Step 4); side and end words in each site (`ENDS`) |
| One facing kept a part whole that another facing showed broken | first Wrecked sheet: the north tank frame | the `EVERY` list |
| A part stood in two places, or vanished, in one facing | Repaired sheet round 1: bare fins beside the new housing in east, no housing in west | a per-part `EVERY` line that says where the part is in each sheet place (`EXCHANGER_EVERY`) |
| A chained edit grew the machine 7% to 40% | Kludged and Repaired south | the Pristine as a size holder (`HOLD`), and `fit()` |
| An end view became the long front view | Repaired west | `KEEP_END` |
| A fallen piece lay on the ground beside the skid | Wrecked east | the footprint rule |
| A clamp lay flat on a face, or showed one jaw (an ornament) | Repaired, south then three facings, over several rounds | words alone did not fix it. A clamp drawn on a face seen head-on comes out flat. Make the clamp squeeze two parts at an edge of the silhouette: a separate lid on a rim, in profile; on a facing that cannot see that edge, draw no clamp. Then ask the clamp question that names two things |
| The judge passed a clamp that the user refused | the old clamp question ("does it grip an edge?") | the new question: name the two things between the jaws, or it is an "ornament" |
| Kludged did not read as spacer under the salvage at the game's size | Kludged, all facings | a focused edit (`SPACER_SHOW`) helped only at a large size. Not solved: see "What is not known" |
| A part changed colour between grades (the feed tank turned pale) | Kludged south round 2 | keep each part's base colour in every prompt; the one-machine judge calls it polish |
| A raw edit changed a part that no wound named (a red vessel turned green) | first run, Kludged east | a redraw; on the passed method, the one-machine and turning checks catch it |

## Before an install

The pictures are 1024 canvases at 170 px a cell, larger than the machine. Before an install:

- crop each picture to the machine's drawn extent, and set `drawSize` and `drawOffset` from that crop;
- trim the alpha haze (alpha below 16) that Codex leaves round the machine;
- switch the def to `Graphic_Multi` with `_south`, `_east`, `_north`, `_west` files;
- install through the art ledger (`art.py install`), never by hand.

None of these steps was done on the tar refinery yet. Its builder does them in the next FlowWorks version.

## What is not known

- **A machine that the game shows larger than a sheet cell.** The sheet gave each facing about 496 px. A large machine
  (for example a 6 x 6 cell machine at 128 px a cell) is larger than that, so the cut picture is scaled up. Not tried:
  UNMEASURED. One untried repair is a per-facing detail pass: each facing's full-size Pristine as image 1, and its
  sheet-cut picture as image 2 for the wounds.
- **A part map for a machine that has a donor in all four facings.** Not tried: UNMEASURED.
- **A non-rectangular or very tall machine.** Only the tar refinery (2 x 4 cells) ran this method.
- **Kludged that reads as spacer under the salvage** at the game's size. Two rounds failed. Untried: let the fixes
  cover less of the composite, or draw fewer, larger fixes.
- **The cost of the animated layer** for smoke, flame and moving light in the game: UNMEASURED. The light layers of
  the smelter exist offline (§No lit light in permanent object art); no game code draws them yet.
- **How many Codex calls a new machine needs** with every rule above in the prompts from the start: the tar refinery
  runs guessed 1 or 2 calls per grade for the three facings; that is a guess, not a measurement.

## The tools, and how to start on a new machine

All tar refinery files are in `src/RimMandrake/FlowWorks/art_source/`:

| file | what it holds |
|---|---|
| `NextArt_2026-11-29/tar_refinery_three_states/geometry.py` | `PARTS`, the renderer and blockouts, the first wound sites, `OVERRIDES` |
| `NextArt_2026-11-29/tar_refinery_three_states/draw.py` | the Pristine per facing from the blockout (`pristine`); the paste-back states (refused by the user: do not reuse) |
| `NextArt_2026-11-29/common.py` | `codex_one()`: one Codex `$imagegen` call through `codex_image.py` (path from `src/RimMandrake/Utils/image_skills.py`) |
| `NextArt_2026-11-30/tar_refinery_four_levels/story.py` | the story `SITES`, `SURFACE`, `ENDS`, `story_table.md` |
| `NextArt_2026-11-30/tar_refinery_four_levels/draw4.py` | `CAM`, `FACING`, `fit()`, `stats()`, `media()` |
| `NextArt_2026-11-30/tar_refinery_four_levels/blind.py` | `DEFS` (the grade definitions the judge reads), `GAME`, `GROUND` |
| `NextArt_2026-11-30/tar_refinery_refine/refine.py` | the spacer Pristine, `SURFACE`, `CLAMP`, `STEADY`, the sheet (`make_sheet`, `cut_sheet`), the checks (`one`, `machine`, `turning`, `CLAMP_QUESTION`, `clamp_holds`), `EMITTERS`, the pick image |
| `NextArt_2026-11-30/tar_refinery_facings/facings.py` | the sheet of each grade (forms A and B, `PASSED`, `EVERY`), `cut`, the focused repairs, the lid and clamp redraw, the pick images |

Each script holds the tar refinery's names and paths. To start on a new machine:

1. Make a new folder under the mod's `art_source/`. Copy `geometry.py`, `story.py`, `draw4.py`, `blind.py`, `refine.py`
   and `facings.py` into it, and correct the `sys.path` lines and the paths at the top of each.
2. Write the new `PARTS`, `NAMES`, `SITES`, `ENDS` and the per-part words of `PRISTINE_SOUTH`. Replace every tar
   refinery word in the prompts ("tar", "feed tank", "skid") with the new machine's words.
3. Run Steps 1 to 7 in order. Write `EVERY` for each grade from the accepted south of that grade, before its sheet.
4. Keep raw Codex outputs out of the repo, in agent storage (`D:\ClaudeWork\rimmandrake\art\<run>\`). Commit every
   prompt (`raw/*.prompt.txt`), every judge record and the accepted pictures.
5. Write a result page beside the mod's design with the pick image path, the verdict of each check, what failed and
   what it cost.

In a slim clone the pictures are not on disk. Run `python3 src/RimMandrake/Utils/scratch_clone.py shape . --full`
first, or let `media()` read them from the seat clone.

The result pages of the four runs, in order: `art_one_machine_three_states_2026-11-29.md`,
`art_tar_refinery_four_levels_2026-11-30.md`, `art_tar_refinery_refine_2026-11-30.md`,
`art_tar_refinery_facings_2026-11-30.md`, `art_tar_refinery_clamp_fix_2026-11-30.md` and
`art_tar_refinery_clamps_hold_2026-11-30.md`, all in `design/concepts/FlowWorks/version/next_version/`.
