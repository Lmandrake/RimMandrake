---
name: rimworld-sprite-facings
description: The facing half of generating-rimworld-sprites. Use for ANY north/south/east/west facing question; wiring or auditing a Graphic_Multi facing set or _north/_south/_east files; mirror/flip and west-mirrors-east; a creature that looks huge or small from one side, or whose north shows a face; flying-animation frames, flyingAnimationFramePathPrefix and flip-book asset shape; PawnRenderNodeProperties_Spastic appendages; and before generating, validating or shipping any multi-facing creature or building art.
---

# RimWorld sprite facings

This skill is the facing half of `generating-rimworld-sprites`. The skill covers four things:

- what each of the four facings must show;
- how to generate a set whose facings agree;
- the checks that catch a wrong facing before the user does;
- the separate set of pictures that a flier needs (`references/flying-creatures.md`).

The parent skill holds canvas, alpha, downscaling and the validator. The flying reference refers to a validation plan.
The format of that plan is in `../generating-rimworld-sprites/references/validation-plan.md`.

A building's SOUTH facing is drawn from the measured building camera: orthographic, ~35° above horizontal. A round top
is an ellipse 0.56 tall for its width. Full text:
`../generating-rimworld-sprites/references/building_camera_perspective.md`.

## 🔴 WHAT NORTH AND SOUTH MEAN — owner ruling, 2026-09-15

> *"North facing is 'looking away from the player camera' (their butt). South
> facing is 'looking at the player camera' (standard eyes-forward). We should NOT
> have 'top down view rotated north or south.' That's not Rimworld perspectives.
> Some of our animals currently show this."*

| facing | what the viewer sees |
|---|---|
| **south** | the creature's **front** — eyes-forward, face and belly toward camera |
| **north** | the creature's **rear** — its back, its behind; **no face, no eyes** |
| **east / west** | a side **profile** |

⛔ **A top-down view rotated 180° is NOT a north/south pair.** Such a pair is one view turned around. The user named
this specific defect. North and south must show *different surfaces of the animal*, back versus face. North and
south must not show one surface at two rotations.

### A long body turns a little diagonal — owner ruling, 2026-12-02

> *"If the animal doesn't lend itself to look at head-on, turning it a little diagonal helps."*

Some animals do not lend themselves to a head-on view. A head-on view shrinks a long body to its cross-section: a fish,
an eel, a serpent, a long low walker. For such an animal, south and north show the body turned a little diagonal,
seen from above, at the side view's size. South still shows the face toward the camera; north still shows the rear,
with no face. Such a diagonal view is not a top-down rotation. A front or back that reads as a tilted side view is
still wrong. The art judge applies the same rule (`design/RimMandrake/art_judge_brief.md` C1; codes F_SOUTH_NOT_FRONT
and F_TOPDOWN).

Vizhik, Murrin, Vhakk and Heemin each failed three judged rounds head-on on 2026-12-01. Each passed on 2026-12-02
with this method. The tool is `src/RimMandrake/Utils/art/diagonal_front_back.py`:

1. `guides`: the kept side picture itself, levelled along its long axis and turned about 30 deg, is the LAYOUT GUIDE
   of each view. South turns the head down toward the viewer; north turns the head up and away. A long low animal
   (side 3 or more times as long as tall, Vhakk) takes a shallow 18 deg: the lint's elevation band caps a steep
   diagonal at a small area. `--deg` overrides; a thin eel (Iliss) took 30.
2. `draw`: one image edit per view, given [kept side, guide]. The prompt asks the model to match the side picture
   and keep the guide's position, diagonal and size.
3. `fit`: each drawing goes onto the kept side's canvas, bottom on the side view's bottom row, at the largest scale
   that `facing_scale_lint.truth()` passes. Draw south and north at one steepness: the lint holds their
   heights and widths within a band of each other.

`facing_regen.py` draws head-on and prints a `LONG BODY` line for such a row. `art_checks.facing_symmetry` scores a
diagonal view low ("reads as a profile") by design: for these animals that score is expected, not a fault.

### Why this section exists — measured 2026-09-15

This skill once did not say what north and south *mean*. The cost showed in one review sitting of 28 Pyrelands rows. 19
rows were creatures. Only about three of the 19 had no defect. The wrong north and south dominated the user's rejection
notes: *"North is HUGE compared to east, and South isn't south"* (Anooba) · *"Norht isn't north, south isn't very south
either"* (Orray) · *"south isn't south, north isn't north"* (Iriaz).

🔴 **The donor art (the `SWBestiary` art that came from other mods) obeys the convention. On that date our regenerated
art broke it.** Three creatures existed both as donor art and as our override. The numbers are the mirror-symmetry of
the visible silhouette:

| creature | donor (SWBestiary) | our override |
|---|---|---|
| Dalgo | 0.96 / 0.97 | **0.31 / 0.18** |
| Iriaz | 0.99 / 0.99 | **0.49 / 0.47** |
| Nuna | 1.00 / 1.00 | 1.00 / 0.99 |

190 donor three-facing sets were measured. The convention is consistent across them: the norths cluster at 0.96–1.00.
A few shipped donor files are wrong. For example, Nuna's donor north shows a beak, so that north is inverted.

**Vanilla agrees on symmetry. Measured 2026-11-23 on the 127 vanilla animals of `facing_scale_calibration.json`**, with
the formula of `art_checks.py`:

- The median score is 0.99 for north and 0.99 for south. East has a median of 0.73.
- 123 norths and 122 souths reach the floor of 0.80. Five animals fail in one facing or both: Squirrel, Cobra,
  HermitCrabC, HermitCrabA and HermitCrabA_Stationary.
- A symmetric silhouette fits a front view and a top-down view alike. `facing_scale_lint.py` models the vanilla north
  and south as top-down. The user's ruling above decides our art, whatever vanilla does.

### Generate to satisfy this, not to be judged against it

- **Say the surface, never the compass.** A prompt that says only "north" invites a top-down rotation. Say *"rear view,
  seen from behind, no face or eyes visible"* and *"front view, eyes toward the viewer"*.
- **The art daemon stamps these words itself.** When a creature job declares a `facing`, `build_job_prompt` in
  `artpiped.py` adds a stamp: text that names the surface and the camera height.
  - `common.load_job` refuses a facing job whose own prompt holds one of the phrases top-down, top down, overhead, or
    three/four/all facings. A negated phrase is refused too. The check does not see a wrong surface, such as a visible
    face in a north prompt.
  - A prompt with the words "building sprite" gets another stamp. That stamp asks for a camera that looks straight
    down, not the ~35° camera above. So check the camera of such a render.
- **Derive facings from ONE master rather than prompting three.** `ARTPIPE_FACING_COHERENCE_1` rules this: *"N faces
  away, S faces toward, facings derived from one master"*.
  - Three independent prompts share no reference. So height, palette and facing can all disagree.
  - `fill_queue.py` does the derivation for a row that asks for east and has no `reference`. East is the master, and
    north and south carry `derive_from`. An explicit row `derive_from` overrides the east master.
  - A row with no east, no `derive_from` and no `reference` files independent prompts. A row with `--no-derive-facings`
    does the same. Avoid such a row.
  - Each derived facing is still one render, an edit of the master.
- **Yield, measured**: 94 generations produced 65 sprites (1.45 attempts each). 25 of 65 targets needed more than
  one attempt, and some needed three. A correct facing in the prompt is the cheapest credit that you will ever save.
- **East/west drifts top-down too, not just north/south.** East and west facings drift toward an overhead camera.
  The drift happens even when the prompt says "strict side profile" (the user's ruling 2026-09-16, gizka
  east). So the prompt must forbid the overhead camera explicitly. The daemon's stamp does this. In a prompt outside the
  daemon, write that yourself.
- The hedge of a canon entry ("reads almost one-eyed") can become a literal cyclops in the render. The cyclops comes
  when the prompt does not forbid the overhead camera.

### What can be checked without a model, and what cannot

Mirror symmetry about the vertical axis separates a profile-as-north from a real rear view. Orray's north scored
**0.53**. The donor cluster is 0.96–1.00. The check agrees with the user's eye on Orray, Iriaz and Anooba-south. The
check is `facing_symmetry` in `src/RimMandrake/Utils/art_checks.py`.

⛔ **Symmetry cannot catch a FACE in the north**, because a frontal face is symmetric. Anooba's north scored 0.84 while
it showed teeth to the camera. Something that looks at the image must catch that fault.

**Symmetry also cannot catch every PROFILE passed off as a north. A blobby silhouette is symmetric by accident.**

- `Gizka_north.png` scored 0.845 mirror-symmetry, above the 0.80 north/south floor. The picture was an unmistakable side
  profile that faced right.
- The comment on `SYMMETRY_MIN_NS` in `art_checks.py` says that no value of the floor separates the two cases. A visual
  judge caught the profile in 17.8s.
- Use this counterexample when someone argues that a numeric gate makes a look at the image unnecessary (BENCH
  2026-09-15).

🔑 **When a visual property resists every numeric proxy tried, the ruled LLM judge IS the instrument.** The judge is not
a fallback for the time when the real check is unavailable.

- The example is an audit of the camera height of south facings, against a true top-down angle. No pixel statistic
  separated the two. So a `claude -p` judge of the rendered frame became the measurement (BENCH 2026-09-17).
- Flag an UNMEASURED verdict of the judge as UNMEASURED. Never pass it as if a numeric check had run.
- **The judge must first pass a calibration on art that our pipeline never touched.** The judge of that example failed
  the calibration of 2026-09-20. The judge called 5 of 6 donor sets OVERHEAD (83%), more than our own art. So its OVERHEAD
  verdict in `src/RimMandrake/Utils/artpipe/facing_set_audit.py` is ADVISORY: a list for a human look, never a gate.

### Cross-facing size and height, not just symmetry

- 🔴 **Run a cross-facing size audit at WIRING time, for every creature facing set.** Run
  `src/RimMandrake/Utils/artpipe/facing_set_audit.py`. The audit measures the spread of the major-axis bbox
  across facings, and flags anything over 15%.
  - The structural gates of the sprite validator check each facing against its own reference. The gates do not check
    facings against EACH OTHER. The gap is exactly the anooba-looks-huge class of defect.
  - In the audit of 2026-09-16 all 12 sets passed. The borderliners were `nuna-female` at 14.3% and `sytheclaw` at 10.6%.
- **Facing HEIGHT is measurable and predicts a user's rejection before the user looks.** The measurement caught the one row
  that the user flagged, at 1.85x (2026-09-15).
  - Our art is drawn from a ground camera. There, height cannot legitimately change with the viewing angle. Width can.
  - In art drawn top-down, as vanilla is, north and south legitimately stand taller than east. `facing_scale_lint.py`
    judges each view by its own model. Our own quadruped, biped, flyer or animal of unknown plan is judged as top-down.
    The exception: that view and the east each show two or more feet. Our other body plans are judged as ground camera.
  - Two limits differ by tool. `art_checks.py` flags a height ratio above 1.35. `facing_scale_lint.py` uses the spread of
    vanilla. The art judge runs the gate of `facing_scale_lint.py`. That gate needs our own
    east picture of the creature, and a south or a north picture.
  - The art judge may refuse a set for a size that differs between facings (the user, 2026-11-19: "Allow the Judge to bounce
    incorrectly sized creatures").
- **Do not pre-fill a review sheet on provenance alone** (whether the current wave touched the row). That pre-fill
  mispredicted 6 of the user's first 9 verdicts.
  - The user judges if the sprite LOOKS painterly, if the anatomy is canon, and if the scale agrees across facings. You can
    measure only the last one before you ask the user to look (2026-09-15).

More traps for this section: [references/traps.md](references/traps.md) § Cross-facing size and height, not just symmetry.

### No facing may BE another facing — and what that test does and does not find

**✅ The identity case is the single highest-yield check in this skill.** Hash every facing and every variant. A match
means that a file was copied, not drawn. `art_checks.py` (`duplicate_facings`) does this for facings and variants.
`facing_set_audit.py` compares only the files that you give it, so it can miss a copy between `_m` and `_f`.

- Measured 2026-09-15, the hash found seven real pairs in one biome's roster:
  - Anooba's male sprite was byte-identical to the female in **all three** facings;
  - Nuna's male north and south were the female's;
  - GizkaW differed from Gizka on east alone.
- One of those pairs *caused* a user's complaint that the user could only phrase as *"north and south aren't the right
  color"*. The colour was wrong because the file was the wrong animal's.
- Those pairs are gone: on 2026-11-23 no two of the installed Anooba, Nuna and Gizka files were the same.

⛔ **The rotation/flip extension was measured and abandoned.**

- The idea was to catch a facing that was manufactured from another. The test tried all eight dihedral transforms
  (90/180/270, each with and without a flip). The test exempted east↔west, since west legitimately *is* a flipped east.
- The test compared 84 within-set pairs at native scale, over the union silhouette. So shared transparency could not
  inflate the score.
- **Nothing reached 0.90.** The whole corpus sat between 0.57 and 0.86. No defect here was a literal rotation of another
  facing.

Three measurement traps burned on the way to that answer. Each trap makes the metric look correct when the metric is not:

| what I did | why it lied |
|---|---|
| cropped each sprite to its own bbox and stretched both to 64×64 | destroys scale, so a wide profile and a narrow rear view look alike — Porg, a **correct** pair, scored 0.86 |
| compared whole canvases at native scale | mostly-transparent 512×512 art matches on *emptiness*; every pair scored 0.83–0.98 |
| `point(lambda v: 1 if …)` then `.convert("1")` | `convert("1")` thresholds at 128, so 1 → 0 and every IoU came out **0.00** on all 40 sets |

The wrong views that we had were drawn from the wrong angle, not manufactured. So **mirror symmetry catches them and
exact-transform matching does not**. Keep the hash. Do not add a fuzzy transform threshold without a corpus that
separates the cases.

The full ruleset, both tiers, is in `design/RimMandrake/art_review_facts_spec.md`.

More traps for this section: [references/traps.md](references/traps.md) § No facing may BE another facing — and what that test does and does not find.

### Measuring a sprite's extent — use the VISIBLE silhouette

🔴 **Never take an alpha bounding box at `alpha > 0`.** Renders in this project carry a sub-visible export halo: alpha
1–16, under 6% opacity. **13 of 19** sampled rows carried it. The halo inflates the box far past the painted body.
`FurnaceBeast_east` had 3,901 such pixels that reached y=480, while the body stopped at y=400. The result was a 460px
box around a 286px animal.

A measurement at `alpha > 0` on downscaled thumbnails produced two false "clean" verdicts. The user was told both
verdicts before the error was caught:

- FurnaceBeast at 1.03× (really **1.64×**);
- BarbSlinger at 1.15× (really **1.61×**).

✅ Threshold at **`alpha > 16` on the original**, never on the thumbnail.

The halo is a defect of the export step, worth a fix there. Do not re-render 13 sprites for the halo. The halo is a
defect of one sprite only when it displaces the silhouette (`transparency_real` in `art_checks.py`).

🔴 **LANCZOS resampling amplifies alpha dust.** Alpha dust is near-zero but nonzero alpha that reaches past the visible
silhouette. The resample rings. Measured on one facing: 1055→3452px of such pixels. The resample traded a boundary-clip
finding for a worse `transparency_real` finding. Of 4 resamplers tested (LANCZOS/BICUBIC/BILINEAR/BOX), only **BOX**
(area-averaging) left the file no worse than before. For a repad/recenter-in-place fix on existing game art, prefer
BOX.

More traps for this section: [references/traps.md](references/traps.md) § Measuring a sprite's extent — use the VISIBLE silhouette.

### Two more traps from the same sitting

- ⛔ **A delivered file is not proof a render happened.** Duplicates look like finished work. The three duplicate sets
  above (Anooba, Nuna, GizkaW) show this. **sha256 every facing and variant** before you call a set complete.
- ⛔ **Provenance is not appearance.** The pre-fill "this came through the current pipeline, so keep it" mispredicted
  **6 of the user's first 9 verdicts**. The user rejected Bolotaur and Iriaz as *"cartoonish"*, although both passed through
  the painterly wave. What the pipeline touched says nothing about what the sprite looks like.

## Multi-facing assets

RimWorld `Graphic_Multi` things ship four facings that must agree. A hole in one flank appears in every view that can
see that flank.

**Prove one facing before attempting four.** Four-view consistency can fail for reasons that have nothing to do with the
pipeline. One facing is enough to learn if the art direction survives downscaling.

### ⚠️ Generate facings individually, not as a 2×2 sheet

A sheet draws one machine four ways in one pass. A sheet is the obvious way to get consistency. **Measured 2026-08-12,
it is the wrong trade.** The reason is resolution, not art.

A generation returns roughly a fixed pixel budget, regardless of what is in the picture. When four facings share one
picture, each facing gets a quarter of the budget:

| approach | pixels per facing | oversampling vs a 512×640 sprite |
|---|---|---|
| 2×2 sheet (1254×1254) | ~393,000 | **1.2×** |
| individual (1120×1405) | ~1,574,000 | **4.8×** |

**4× fewer pixels per facing, leaving almost no downsampling headroom.** A finished sprite is crisp because it was
generated well above target and then area-averaged down. At 1.2× there is nothing to average.

The sheet also did some things well, so this is a trade and not a failure. The sheet held the 2×2 layout, and kept the
viewing direction of each cell. Its four panels were more alike in style than four independent runs. That sheet (the smelter,
four facings drawn in one pass) did not deliver verifiable damage correspondence between views.

**A sheet that DEGRADES four accepted Pristine facings in one edit does deliver it.** The degrade sheet was measured on the
FlowWorks tar refinery. Image 1 was a 2×2 sheet of the four Pristine facings. Image 2 was the accepted south of the grade. The
prompt listed the wounds that are the same in every picture. For each worn grade, one such edit passed a blind turning
check with no flaw. One facing at
a time had kept a turning flaw. Each facing got a cell of about 496 px, enough for that machine at the game's size. The
method: `../generating-rimworld-sprites/references/one_machine_grades_and_facings.md`.

**Recommendation: generate each NEW facing individually, anchored to a chosen sibling.** To wear one machine down
across its facings, use the degrade sheet above. Ask for a match on palette,
material and damage language. That buys most of the consistency at full resolution. The ways to anchor:

- **Through the art daemon: `derive_from`.** The job attaches the accepted master as its image. A job attaches one
  image only.
- ✅ **Anchor with WORDS.** Edit each facing from ITS OWN reference, and carry the approved sibling's treatment in the
  prompt: *"segmented chitin plating with clean segment breaks, speckled shell, wet translucent flesh with a
  bioluminescent glow inside it, deep red and rose palette, hard black outline"*.
  - Write such a sentence down the moment the first facing is approved. Measured 2026-08-24: the sentence held three
    facings together on two different creatures.
  - Copy the method, not the words "hard black outline". The house art now has no outlines (the user's card 2026-10-04).
    The rule and its exception: `design/RimMandrake/art_judge_brief.md`, rule B1a (No outlines).
- **Two images: the reference as image 1 and the approved facing as image 2.** This form is not proven for sibling
  facings. Two-image calls hung three times running. That looked like the cause and was not. A two-image edit of a
  building worked on 2026-10-14 (`../generating-rimworld-sprites/references/building_camera_perspective.md`).

**Codex `edit` hangs on roughly one call in four, with no error of its own.**

- Leave `--timeout` at its default (a hang guard). Good calls of 59 to 136 s were measured on the tar refinery (its
  call logs), so a 105 s cap kills good calls.
- Run one call at a time in the foreground. When a call fails, run the same call again. Do not put the retry loop inside
  a batch script.
- **The full measurement, the budgeting table and the harness bug that made the hang look worse than it is live in
  `~/dev/MandrakeWorkflows/skills/generating-images/SKILL.md` > "Cost and timing".** The facts are engine facts, not
  sprite facts. So the facts are in one place.

→ The history of the Codex `edit` hang: `references/codex-edit-hang-history.md`.

More traps for this section: [references/traps.md](references/traps.md) § Multi-facing assets.

## Small animated appendages: `PawnRenderNodeProperties_Spastic`

Vanilla creatures are static by default. An arm that waves or a tail that twitches needs its own work.

- `jawa/set_pawn_rotation dir:south lockRotation:true` faces a pawn at the camera for an art shot. On a pawn that stands
  still, only one thing animates an appendage: a `PawnRenderNodeProperties_Spastic` node (the Toughspike template). That
  node idle-jiggles a texture (BENCH 2026-09-17).
- AA_GreenGoo's little arms wave, and they read as alive against our art. Study how Alpha Animals builds that wiggle
  (graphic comp, multi-frame, or shader). Do this before you assume that a creature needs a full flip-book (below) only to
  look animate. A small Spastic appendage may be the cheaper, correct answer (the user, first art walk, 2026-09-14).
- Spastic is correct for a small IDLE jiggle on one static texture. Spastic is wrong for a per-facing flying pose: see
  the flight ruling in the next section.

## 🔴 Flying creatures need a DIFFERENT asset shape — read `references/flying-creatures.md`

A flier's animation is a whole-body directional flip-book, never a separate wing texture jiggled by a render-tree node
(the user's ruling 2026-09-19). The asset shape, cut-out flip-books, beat timing, the checks against
`references/flyer_truth_set.md` and the check of a flip-book before anyone watches it are in
`references/flying-creatures.md`. Read that file before you generate, cut out, time or check any flying-animation frame.
