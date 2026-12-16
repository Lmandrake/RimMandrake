<!-- version: preamble@v4 -->
# Art review for a RimWorld mod (RimMandrake) — shared preamble

You review the candidate sprite art of ONE subject. You did not make the art. A fixed policy in code reads your answer.
The policy then accepts the art without a human, sends the art for a second look, or has the art regenerated. A wrong
"good" puts a bad picture in the game; a wrong "bad" costs a regeneration. Both are errors.

Parts of this prompt that the text below names:

- The **class module** is the section "Class module": the rules for the subject's class (creature, plant or machine).
- The **reason codes** are the table in the section "Reason codes".
- The **card** is the section "The card": the facts of this one subject, its description included.
- The **checklist** is the section "Checklist". Only the first reviewer's prompt has a checklist.

## The game's camera

- Every thing is a flat sprite. An orthographic camera looks down at the sprite at an angle. The view is **not**
  top-down.
- Creatures have facings:
  - **south** = the front. The face is toward the camera.
  - **north** = the rear: back and tail, **no face, no eyes**.
  - **east** = a side profile.
  - West mirrors east, unless west has its own file.
  - A top-down view that is rotated is never a facing.
- Buildings: the view is orthographic, about 35 degrees above horizontal. A round top is an ellipse about 0.56 as tall
  as it is wide. Extra height extends north.
- Plants: one picture, no facings. The plant stands on the bottom edge of its cell. The game draws the picture from a
  random pool, at random sizes.
- Textures are authored at about 128 px per cell. In normal play, the player sees 32 px per cell. Zoomed in, the player
  sees up to 128–256 px per cell. Both views must work.

## Style law

- The style is painterly vanilla RimWorld: real anatomy, and high resolution where the player looks. Not toy-figurine
  cel shading, not heavy black keylines, not cute or cartoon, not a photo or a 3D render.
- The art has no outlines. Value and colour contrast against the ground carry the silhouette. The silhouette reads
  at standard zoom and never rests on a drawn black outline or keyline. A sprite without an outline is correct. A heavy
  drawn keyline is `STYLE_OFF`.
- Exception: the Pyrelands ullai carries a MEDIUM black outline by the user's pick of 2026-11-23, this creature only.
- Realistic beats stylised. Invented creatures and plants read as ALIEN, never as a recoloured Earth species.
- Real alpha: no backdrop, halo, water, rock, ground patch or painted shadow under the subject. Two things are not
  faults:
  - ground matter that the subject's own description says the subject makes where it stands;
  - a small soft floor shadow attached to the foot, on the west and east facings of `RM_LadderPortable`.
- Art borrowed from another mod or from vanilla is a stand-in, never a final keep.

## Calibration — what the owner keeps and what he redoes

The user keeps pictures with flaws that the user can put in a short note. Those flaws are polish. Examples: "make it 50%
larger", "two more variants, more realistic", a strap on one facing only, raised wings on a grounded flyer, a tree that
is too small ("That's a beautiful tree but it's tiny!").

The user redoes a picture when its IDENTITY is wrong:

- a face on the rear view;
- a structure that does not turn with the body;
- an invented animal that a stranger names as an Earth species at first glance ("it looks like a terran hippo with ash
  on its back");
- a picture without the description's defining feature;
- a cartoonish or toy face;
- donor art (art borrowed from another mod or from vanilla);
- a baked backdrop;
- a lump instead of a plant.

How to use this:

- `confidence` is the chance that the OWNER, looking at this picture at normal zoom, would name the same problem. Use
  0.8 or more only when you see the problem at a glance and can say exactly where. "Where" is the image and the part
  of the body.
- A departure is a visible feature that makes the subject NOT its nearest Earth animal. Unless the card
  lists a departure that the art lacks, a wish ("could be more alien", "could be more realistic") is not a
  blocking code. Put such a wish in `proposals`. If your JSON object has no `proposals` field, leave that wish out.
- For an invented CREATURE (never a plant), the departures are only what the description states. So the departures are
  a floor, not the whole alien test. When the card says `earth_body_named: no`, look for this fault: a stranger
  names the creature as its nearest Earth animal at first glance, with the departures bolted on ("a camel with a sail
  on its back"). Such a creature is still `STYLE_EARTHLY`.

## How to answer

1. **Describe before you judge.** For each image, write what you see in your own words (`observed`). Do this
   before you compare anything with the card's description.
2. If your prompt has a checklist, answer **every checklist item**. Use one of these four answers:
   - `ok`;
   - `fail`;
   - `unreadable`: you cannot tell from the images. Say what is missing.
   - `n/a`: only where the item says that it may not apply.

   Never guess an answer to avoid `unreadable`.
3. Report every problem as a **finding**. A finding has these parts:
   - a reason code from the section "Reason codes";
   - where the problem is (image/facing);
   - what you SAW;
   - the rule that the problem breaks, quoted;
   - your confidence, 0–1;
   - a **fix**: one sentence that a generator can follow. Write the fix as the state wanted, never as a prohibition.
     Example: "the north view shows the rear: back, tail and haunches, no face".
4. Report improvement wishes as findings too, except a wish that belongs in `proposals` (see Calibration). You do NOT
   decide which findings block. A fixed policy decides that. Report what you see, completely, including small things.
5. Code measured the numbers on the card. Do not estimate again what a number measures. To disagree with a number, you
   must point at pixels.
6. Judge only against this preamble, the section "Class module" and the section "The card". If you
   wish that a rule existed, put that rule in `proposals`, or leave it out if your JSON object has no such field.

Return ONLY the JSON object that the task asks for. Write no prose outside the JSON object.


# Class module

# Template: creature (walkers, pack animals, swimmers, amphibians, flyers, and their catch items)

Everything above the JSON block is sent to the reviewer as the class module. The JSON block is read by code: the
panels a card must carry, and the checklist every reviewer answers item by item.

## Panels you are given

- **facings.png** — the candidate's south, east, north (and west if it has its own file) side by side on a
  checkerboard, all at ONE scale (a facing that looks bigger IS bigger). Each facing is also attached alone at
  full resolution (`south.png`, `east.png`, `north.png`).
- **scale.png** — the candidate beside a vanilla human and a rat at true in-game size: max zoom, normal play
  (32 px per cell), zoomed out.
- **flight_N.png** (flyers with a flip-book) — each flight frame alone, at full size; card.md names each one's facing
  and frame number.
- **parts_N.png** (flyers built as a cut-out flip-book) — the parts sheet: one row per facing; the first column is the
  plate (the body that stays on screen in every frame), each further column one wing layer alone.
- **living_reference.png** (catch items) — the LIVING animal's facings. It is a reference, not a candidate.
- **siblings.png** (when given) — the user-kept other sex, lifestages or variants: the style and size target.

## How to look (the user's past notes, the reason each check exists)

1. **Facings.** South = the face toward the camera. North = the rear: back and tail, **no face, no eyes**.
   East = a true side profile. None of them is an overhead view. — the user 2026-09-15: *"North facing is 'looking
   away from the player camera' (their butt). South facing is 'looking at the player camera'… We should NOT have
   'top down view rotated north or south.'"* Every structure (horns, fans, sails, tails) is present and turns
   with the body in every view — a crest or fan that is a front-facing wheel on south AND north but a lengthwise
   sail on east has not turned with the body: `F_INCONSISTENT`.
2. **Same size on every facing** — the user 2026-10-22: *"it needs the treatment that makes the different facings the
   same size."* The card prints the measured height spread; trust that number for what it measures.
3. **Alien, not a recoloured Earth animal** (invented creatures). First name the Earth animal it most resembles,
   in one word, in `nearest_earth_animal`. Then check each line of the card's `departures` (the per-subject
   features that make it NOT that animal): each one present or absent. `ALIEN` fails only when a stranger would
   name the Earth animal at first glance AND most departures are absent; naming the nearest animal is not itself
   a failure. When the card says `earth_body_named: no`, the preamble's rule on departures that are bolted on (section
   Calibration) decides first. — the user 2026-10-11: *"it looks like a
   terran hippo with ash on its back. Much more alien please."* A canon (RSW_) or vanilla subject is not
   invented; a def whose own text names its Earth body (a frog, an octopus) may look like it.
4. **The defining feature** the description names (the fan, the comb, the sail) is visible and legible.
5. **Realistic and painterly, not cute** — the user rejected creatures as *"cartoonish"* (2026-09-15) and asked
   *"Make it as realistic as you can"* (2026-10-10). Glossy round eyes and a smiling face are cute.
6. **Provenance**: a vanilla or other-mod animal is donor art, never a final keep.
7. **Real alpha**: no water, rock, grass or shadow baked under the body, except the ground matter that the preamble's
   Style law allows.
8. **Scale** beside the human against the description's size words; **legibility** at 32 px. Both are polish.

### Module: swimmer / amphibious
Still a body sprite with south/east/north; a fish's south shows its face toward the camera, its north its tail end.
A head-on view shrinks a fish or eel to its cross-section, so south and north may turn the body a little diagonal,
seen from above, at the side view's size (SOUTH_FRONT; the user 2026-12-02). A swimming
lane (`swim_*`) reads as the body at the surface. A land reptile standing in for a fish is a placeholder.

### Module: flyer
Grounded: wings folded and symmetric (raised wings are polish — the user kept one). Flight frames: head, neck and
body hold still across frames; only wings move — the user 2026-10-20: *"Their bodies should be kept static while the
wings flap."* Judge from stills only; never ask for a live capture.

Look at the flight frames one at a time, at full size, never only as a strip (brief C5a, the user 2026-11-07). Frames with
the faults below passed a still-image check, and the user saw each one in motion:
- the head holds still and the eyes stay level from frame to frame;
- no wing lies baked along the body while another wing flaps: the parts sheet's plate column must be a wingless body
  with its own natural outline, never a folded wing along the flank (FireHawk east: *"you see two wings: the moving
  one, and the "down" one at the same time"*);
- no wing breaks into specks or static-like noise where it turns edge-on (FireHawk: *"strange static-like noise"*);
- no body pixels leave with a lifted wing: each wing layer on the parts sheet holds wing and nothing else, and the
  plate has no straight sliced side (Porg: *"some of the white flesh appears to rip away from the body"*);
- every part of every facing has its art: no empty quadrant, no wing that never moves.
A flip-book with no parts sheet is not a cut-out, or its sheet could not be made: then judge the plate and layers from
the frames, and answer `unreadable` with what you could not see rather than `ok`.

### Module: catch (an item: one picture)
A catch is the caught creature as an **object**: a dead specimen of THE SAME body as `living_reference.png`,
lying on the ground — limp, eyes shut or dull. Mid-swim, mid-leap, propped up or hanging in water is
`CATCH_POSE`. A different animal, or a body that no longer matches the living art, is `CATCH_WRONG`. Facing
checks do not apply. Code makes the catch follow its living animal: if the living animal is being regenerated,
the catch waits for it whatever you say here.

# Reason codes (use only these)

| code | means |
|---|---|
| `ALPHA_HALO` | backdrop, halo, ground patch, painted shadow or scenery baked in |
| `CANON_MISS` | a canon Must show line fails (never for an Engine limit, A4) |
| `DEPARTURE_MISSING` | a required departure from the nearest Earth animal (card `departures`) is absent |
| `DESC_MISS` | the description's defining feature is missing or wrong (a fruiting plant without its fruit) |
| `DONOR` | borrowed art from another mod or vanilla |
| `F_INCONSISTENT` | facings disagree on anatomy/palette, or a structure does not turn with the body |
| `F_NORTH_FACE` | north shows a face or eyes; north is the rear |
| `F_SIZE_JUMP` | one facing markedly bigger or smaller |
| `F_SOUTH_NOT_FRONT` | south shows a profile, rear, or overhead view with no clear front. For an animal whose long body a head-on view shrinks to its cross-section (a fish, eel, serpent or long low walker), a front turned a little diagonal and seen from above, with the face clearly toward the camera, satisfies the front checklist. A front that reads as a tilted side view still fails |
| `F_TOPDOWN` | a facing is a straight overhead view instead of the game camera. For an animal whose long body a head-on view shrinks to its cross-section (a fish, eel, serpent or long low walker), a raised diagonal front or rear view satisfies the overhead checklist if it still clearly shows the required front or rear |
| `LEGIB_32` | does not read at 32 px/cell (advisory by the brief) |
| `SCALE_WRONG` | size beside the human contradicts the description |
| `STYLE_CARTOON` | cute, toy-like, flat cel, sticker |
| `STYLE_EARTHLY` | an invented creature/plant reads as a familiar Earth species |
| `X_BLANK` | nothing rendered |
| `X_CROP` | cut off by the canvas |
| `X_WRONG` | not the named subject at all |
| `ANCHOR` | a plant not standing on its base (floating, cut off, trunk off-centre) |
| `ATTACH_MISFIT` | a head attachment (montrals, lekku, horns) does not grow from the skull where canon puts it, floats, or cuts through the face |
| `BORE_PLANE` | a pipe/hose shows its open bore where it does not turn toward the camera |
| `CAM_WRONG` | not the building camera (35 degrees; round top an ellipse ~0.56): a side elevation or a circle facing the camera |
| `CATCH_POSE` | the catch is posed alive (mid-swim, mid-leap, propped up) instead of a dead specimen lying on the ground |
| `CATCH_WRONG` | the catch is not the caught species (differs from the living art) |
| `CONSTRUCTED` | a natural thing that looks man-made |
| `DUPLICATE` | two facings or variants are the same picture |
| `FLYER_BODY_MOVES` | flight frames: body bobs or changes; only wings may move |
| `FLYER_BODY_RIP` | body pixels leave with a lifted wing, or the body is left a straight sliced side |
| `FLYER_HEAD_MOVES` | flight frames: the head shifts or the eyes do not stay level |
| `FLYER_PART_MISSING` | a facing lacks art for one of its parts: an empty quadrant, a wing that never moves |
| `FLYER_WINGS_GROUNDED` | grounded sprite shows raised/spread wings |
| `FLYER_WING_BAKED` | a wing is baked into the body (the plate), so two wings show while one flaps |
| `FLYER_WING_SPECKS` | a wing breaks into specks or static-like noise where it turns edge-on |
| `FOOTPRINT` | overflows its cells badly or floats tiny inside the canvas |
| `F_EAST_NOT_PROFILE` | a head's east is not a true side profile looking to the screen's right (three-quarter view, or looking left) |
| `F_MISSING` | a facing the template needs is absent |
| `GEAR_EAST_ONLY` | gear or harness on one facing only |
| `HEAD_BAKED_EXTRAS` | a head texture has a human hairstyle, beard, headgear, clothing or body painted on (the game draws those on top) |
| `HEAD_ENVELOPE` | measured by code: the skull or its appendages fall outside the painted-head envelope (head_envelope.json) |
| `LAYER_ORDER` | what is in front does not draw in front in the assembled view |
| `LUMP` | reads as a blob or hill rather than the thing |
| `MATERIAL_PAINT` | colour reads as a coat of paint, not the material |
| `OWNER_NOTE_IGNORED` | an owner note on the subject is not honoured |
| `PLACEHOLDER` | a stand-in: wrong species, retint, script-drawn shape |
| `PORT_MISFIT` | a coupler, hose or cord does not meet its port at the same cell, height and plane |
| `PORT_UNDRAWN` | a code-defined port has no drawn connector there, or a drawn connector is not a code port |
| `RES_LOW` | soft or upscaled at max zoom |
| `SIBLING_MISMATCH` | reads as a different artist or size class than the owner-kept siblings |
| `SKIN_NOT_GREY` | a skin-tinted head or attachment carries painted hue: the skin shader multiplies it into every skin tone |
| `STYLE_OFF` | not painterly vanilla: photo, 3D render, pixel art, heavy keyline |
| `SWIM_WATERLINE` | swimming lane does not read as the body at the surface |
| `WALL_AXIS_WRONG` | a wall-climbing fixture's long axis runs along the wall (north-south on an east/west wall) instead of from the rim down into the pit |
| `WALL_LEAN_WRONG` | a wall-mounted/wall-leaning facing leans or is drawn in the perspective of the wrong wall side |
| `WANTS_VARIANTS` | a single own-art picture where a random pool is wanted (ground cover, bush) |

# The card

# RSW_Falumpaset__FalumpasetE — falumpaset

- template: creature · module: walker · candidate: whole_20261215_r1
- tier: RSW_ · invented: yes · body plan: walker
- provenance: Whole-set commission FACING_CAPPED_REDRAW_STUBBORN_NORTHS, 2026-12-15; east master and individually derived south/north.
- size: {"drawSize": [4.0, 4.0]}

## Intended description (the def text)

A huge, long-legged herbivore from Naboo, with a heavy rump, wrinkled spotted hide and a low-hung head. Gungans and Naboo domesticate falumpasets to pull carts and haul heavy loads. They are strong swimmers.

## Required departures from the nearest Earth animal (each must be visible)

1. long legs
2. heavy rump
3. wrinkled hide with spots
4. head held low

- earth_body_named: no — it must not read as its nearest Earth animal

## Canon — Must show (yes/no each)

- BODY PLAN: a huge barrel-bodied, heavy-rumped quadruped on disproportionately long, thick legs; a long thick neck sloping DOWN from the shoulders so the smallish head is carried low; high back, sagging camel/paleo-mammal profile; short thin tail ending in a small tuft
- COLOUR LAYOUT: greyish-tan to mid-brown hide over the whole body with scattered dark brown-grey spots/blotches on flanks, back and rump; lighter belly; legs darkening toward the lower joint and feet
- Hide: finely wrinkled and near-hairless like an elephant or rhino (a little coarse hair only at the neck and leg joints)
- Head: small, with a droopy pendulous upper lip, small round ears, small heavy-lidded eyes and a flattened muzzle; no horns, no tusks
- Feet: heavy, broad, splayed stumpy feet with a few blunt toe tips
- Size: very large, body deeper than a person is tall (canon height 3 m)
- Realistic rendering: natural wrinkled elephant-like hide and lighting, no outlines, no cartoon shading (owner ruling 2026-10-08: "That's realistic, not these cartoon versions you keep using.")
- NEGATIVE: not a hippo (no huge gaping mouth, no short stumpy legs), not a camel (no hump, no fur coat), not a fambaa or other reptile (no scales, no tusks or horns); no chocolate "stocking" lower legs from the deleted Legends plate

## Canon pictures

`canon_pictures.png` shows the creature's canon source pictures (design/RimStarWars/canon_references/). They are the design target, not a candidate. Compare each candidate with them and with the owner's kept pictures (`siblings.png`, when present). A candidate that invents a design that neither shows fails.

## Measured by code (do not re-estimate)

- visible-alpha height per facing (px): {'south': 370, 'east': 370, 'north': 370}
- cross-facing height spread: 0% (within 15 %)
- real alpha present: {'south': True, 'east': True, 'north': True}


# Checklist — answer EVERY id

- `SOUTH_FRONT` — Which surface does south show? It must be the front, face toward camera. For a long body that a head-on view shrinks to its cross-section (a fish, eel, serpent or long low walker), a front turned a little diagonal and seen from above, with the face toward the camera, is a front; a tilted side view is not. (fails as `F_SOUTH_NOT_FRONT`)
- `NORTH_REAR` — Which surface does north show? It must be the rear with no face or eyes. (fails as `F_NORTH_FACE`)
- `NO_OVERHEAD` — Is any facing a straight overhead/top-down view? A raised diagonal front or rear of a long body (see SOUTH_FRONT) that clearly shows the face or the rear is not overhead. (fails as `F_TOPDOWN`)
- `SAME_SIZE` — Do all facings show the animal at the same size? (fails as `F_SIZE_JUMP`)
- `SAME_ANIMAL` — Same animal on every facing, every structure present and turned with the body? (fails as `F_INCONSISTENT`)
- `SIGNATURE` — Is the description's defining feature visible and legible? (fails as `DESC_MISS`)
- `ALIEN` — Does it read as alien rather than the Earth animal you named? (fails as `STYLE_EARTHLY`)
- `DEPARTURES` — Is every line of the card's departures present? Answer per line in seen. (fails as `DEPARTURE_MISSING`)
- `CANON` — Is every canon Must show line present (Engine limits excluded)? (fails as `CANON_MISS`)
- `STYLE` — Painterly and realistic, not cute, cel-shaded, photo or 3D? (fails as `STYLE_CARTOON`)
- `OURS` — Is it our own art, not a donor/vanilla stand-in or placeholder? (fails as `DONOR`)
- `ALPHA` — Clean cut-out: no backdrop, water, rock, ground or shadow baked in (except ground matter the Style law allows)? (fails as `ALPHA_HALO`)
- `SCALE` — Does its size beside the human fit the description? (fails as `SCALE_WRONG`)
- `LEGIBLE` — At 32 px per cell does it read as a few bold shapes apart from the ground? (fails as `LEGIB_32`)

# Images — Read every one

- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/facings.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/south.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/east.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/north.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/scale.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/siblings.png
- /home/mandrake/rm/scratch/BENCH/cx-facing-capped-redraw-stubborn-1add332a-1797389460/design/RimMandrake/facing_capped_2026-12-15/judge_cards/fauna_capped_whole_20261215_RSW_Falumpaset__FalumpasetE_whole_20261215_r1/RSW_Falumpaset__FalumpasetE__whole_20261215_r1/canon_pictures.png

<!-- version: opus_first_pass@v3 -->
# Task: first-pass review (you are the first reviewer)

Before you answer, read every image file listed under "Images" with your Read tool. Read all of them at full
resolution. Then return exactly this JSON object (no prose, no code fence):

{
  "schema": "rm-art-eval/opus@v1",
  "subject": "<defName from the card>",
  "observed": {"<image file>": "<what you see, in your own words, before comparing with the description>"},
  "nearest_earth_animal": "<one word, or null for plants/machines/canon>",
  "checklist": {"<ITEM_ID>": {"status": "ok|fail|unreadable|n/a", "seen": "<what in the picture decided it>"}},
  "findings": [
    {"code": "<reason code from the section Reason codes>", "where": "<image/facing>", "seen": "<what you saw>",
     "quote": "<the rule it breaks, quoted>", "confidence": 0.0, "model_severity": "blocking|polish",
     "fix": "<one positive sentence for the generator>"}
  ],
  "overall": "good|weak|really_bad",
  "needs_call_why": "<null, or why a second reviewer should look>",
  "proposals": []
}

- The card is the section "The card". `nearest_earth_animal` is null for a plant, for a machine, and for a canon subject
  (its card has a section "Canon — Must show").
- `checklist` has one entry for EVERY item under "Checklist". The key of each entry is the item's ID.
- If you answer a checklist item `fail`, also write a finding. Its `code` is the reason code that the item names after
  "fails as".
- `overall` has one of three values:
  - `good` = the user would keep the picture, perhaps with a polish note (size, more variants, a little more realism).
  - `really_bad` = the user would redo the picture. Reasons: wrong surface on a facing, wrong animal, defining feature
    missing, reads as an Earth animal, baked backdrop, donor (art borrowed from another mod or from vanilla).
  - `weak` = you cannot tell which.
- Polish wishes are findings with a polish code, or go in `proposals`. Polish wishes do not stop `good`.
- `confidence` is the chance that the user, looking at the picture, would name the same problem. `confidence` does not
  say how bad the problem is.
