# Flying creatures: the flip-book asset shape, cut-outs, beat timing and the check before anyone watches

Read this file when the art is a creature that flies: its flying-animation frames, `flyingAnimationFramePathPrefix`,
a cut-out flip-book (`flyer_cutout.py`), its beat timing, or the check of a flip-book. The facings of every creature,
fliers included, are in `skills/rimworld-sprite-facings/SKILL.md`; read that skill first. The flight stat, the race
flags and the engine side are in `skills/rimworld-modding/references/flight.md`.

## 🔴 Flying creatures need a DIFFERENT asset shape — not a runtime wing layer (layered OFFLINE authoring baked into whole-body frames is the way to make them)

**A flier's animation is a whole-body directional flip-book, never a separate wing texture jiggled by a render-tree
node** (the user's ruling 2026-09-19).

- The cause of the ruling: `FIREHAWK_FLIGHT_BEHAVIOR_1` shipped a custom `BodyDef` wing part with a
  `PawnRenderNodeProperties_Spastic` node. The node looked broken live. Sideways, the bird stood still with no visible
  flap. Going north, one wing was missing and the other was misaligned.
- The fault is not a tuning miss. A Spastic node idle-jiggles ONE static texture. The node was never built to express a
  per-facing "wings up" pose against a "wings down" pose. Nothing keeps a single wing texture registered across four
  facings.
- The rule and the user's words: `design/RimMandrake/standing_rulings.md`, section "If it flies in the fiction". The full
  account and the mechanics: `skills/rimworld-modding/references/flight.md`.

**The real mechanism is `PawnKindDef.flyingAnimationFramePathPrefix`.** The mechanism is MEASURED against the installed
game: `Chicken_Flying_*` was extracted from `resources.assets` (UnityPy), and frame 1 was compared with frame 5:

```xml
<flyingAnimationFramePathPrefix>Things/Pawn/Animal/Chicken/Chicken_Flying_</flyingAnimationFramePathPrefix>
<flyingAnimationFrameCount>8</flyingAnimationFrameCount>
<flyingAnimationTicksPerFrame>2</flyingAnimationTicksPerFrame>
<flyingAnimationDrawSize>2.4</flyingAnimationDrawSize>
<flyingAnimationDrawSizeIsMultiplier>true</flyingAnimationDrawSizeIsMultiplier>
<flyingAnimationInheritColors>true</flyingAnimationInheritColors>
```

**What to generate, per commissioned flier:**

- `frameCount` full-body poses. 8 is vanilla's number for Chicken/Duck/Goose/Sparrow. Locust ships 5.
- Each pose shows the WHOLE animal, wings included, at a different point of the wingbeat cycle. Frame 1 is
  tucked/streamlined, and a mid-cycle frame is fully spread. The idea is that of a walk cycle, for flight.
- **Times three directions.** The name is `<prefix><N>_<direction>`, for N = 1..frameCount and direction in
  `north`/`east`/`south`. There is no separate west: west mirrors east, as in every other RimWorld facing set.
- So the total is `frameCount × 3` individual images. Do not reuse `frameCount` images across facings. Do not make a
  2×2-style sheet. The per-facing generation guidance above applies to each frame too.
- A gendered species (vanilla Quail, Peafowl) adds a second full set under `flyingAnimationFramePathPrefixFemale`.

**Before you generate anything**, read `skills/rimworld-modding/references/flight.md`. The user's document
`~/Desktop/RIMWORLD_1_6_NATIVE_ANIMAL_FLIGHT_IMPLEMENTATION.md` (2026-09-19) is also a start point, if present. The file
was not on Archmagi on 2026-11-23. Otherwise derive the same facts from the installed game, as this section did:

- Sparrow (Odyssey) is the cleanest from-scratch template.
- Chicken/Duck/Goose (Core) are the references for an existing grounded animal that becomes a flier.
- `flyingAnimationDrawSize` is a factor on the grounded size; leave `flyingAnimationDrawSizeIsMultiplier` false, or the
  stage's size counts twice (`src/RimMandrake/Utils/art/flyer_size_census.py`). Most vanilla fliers read bigger mid-flight. The size is timing/scale tuning, not art.

🔴 **Standing rule for every flier's flip-book, both at rest and in the air** (the user, verbatim, 2026-09-25, as the user watched
FireHawk's shipped v1 art live): **wings move, the body does not, unless a specific creature has an explicit, unusual
reason to counter it** (none identified yet). FireHawk's own v1 art hit two failure modes. The rule exists to stop them:

- **Grounded/walking sprite: wings fully folded closed, symmetric left-right, in every facing.** A flier that stands or
  walks never shows a raised or asymmetric wing. Keep the raised-wing pose for the flying frames only. FireHawk's v1
  grounded prompt asked for "one wing slightly raised as if about to take flight". That line is the defect, not a
  rendering bug.
- **Flying flip-book: the head, neck and torso stay pixel-stable.** The three keep the same fixed, level position and
  silhouette across every frame of the cycle. Only the wing pose changes from frame to frame.
  - A body that bobs reads as flicker, and it looks silly the instant it moves. A static single-frame QA pass never
    catches the bob.
  - State both invariants explicitly in every frame's prompt and in `style_notes`. The "state the invariants every
    iteration" rule of `skills/generating-rimworld-sprites/SKILL.md` already asks for this in restyles generally.

**Keep the eyes level between frames.**

- Register on the rigid body, never on the ink bounding box. The wings drive that box, so the box couples wing motion
  into the body.
- Place the head on its skull mass. Ignore ears, horns and crests. Where the eyes show, use them. The back view has no
  eyes, so use the head mass.
- The user calls the vanilla Chicken a bird that "satisfies the requirements perfectly". Its head moves 0 px across all
  8 frames of all three facings. Its wings and much of its torso are redrawn from frame to frame.
- **Hold the torso still.** Whether a torso may change as the Chicken's does is a looser bar. The user rules on it, or
  the Conductor may by a mindful act (root `CLAUDE.md`, "Only the user's acts stay his"). No ruling allows it now.

### Cut-out flip-books: what `flyer_cutout.py` can get wrong

A cut-out keeps one master frame as a plate and swings wing layers over it. Its body is still by construction. So the
body gates pass the cut-out, whatever the plate contains. The four faults below all passed those gates, and the user
saw each one.

**Before you build, run `flyer_eye_checks.py parts CONFIG --src DIR --out PNG` and look at the picture.** The picture
shows the plate alone and each wing layer alone. The plate must be a wingless body with its own natural outline. Each
wing layer must hold wing and nothing else. Faults 1 and 3 are obvious on that sheet. No check that exists shows them.

1. **Two wings at once: a wing baked into the plate.** Everything outside the wing polygon stays on screen in every
   frame.
   - Some masters have a folded wing along the flank and a raised wing as well. Then the plate holds the folded wing. So
     the folded wing stays while the moving wing flaps.
   - Pick the master from what its flank shows, not only from where its wing is. A clean source has a thin torso behind
     the wing root and no wing feathers on the flank.
   - To check, measure the torso at a column behind the root against the thinnest source frame. FireHawk's plate was 47 px
     thick at x=80. The clean frame was 32 px.
   - The cut-out pass did not draw this wing. The pass made one bad frame permanent.
2. **Static-like noise when the wing points at the camera: a squash through edge-on.** A side-view pose with `sy` near
   zero projects the wing edge-on, and `turn()` samples rows without an average.
   - At `sy` -0.1, each output row covers ten source rows and reads only a few. So the outlines break into specks, and the
     pattern changes every frame.
   - An area filter removes the specks and leaves a smear. So a filter is not the fix.
   - Keep every side-view pose at |`sy`| 0.5 or above (the SQUASH row of `flyer_eye_checks.py audit`). For mid-stroke,
     use a drawn pose: a wing seen edge-on or folded along the body.
3. **Flesh ripping away: a wing polygon that crosses the body.** The polygon takes whatever is inside it.
   - An inner edge through body texture leaves the plate with a straight sliced side. The lifted wing then carries a
     strip of body away. Route the polygon along the drawn outline of the wing.
   - Where the wing and the body differ in colour, count the body-coloured pixels in the layer. The Porg's south wing held
     514 belly-white pixels of 3478. Its pale moved pixels went from 81 at rest to 738 at full lift.
   - A static sprite has no body drawn under its folded wing. So a large lift uncovers a hole. Use a small lift or a drawn
     wing.
4. **A wing that does not flap, with a sliver of it elsewhere in the quadrant: a mapping error, not art.** The quadrant
   is a quarter of that facing's picture. Some polygon
   or mask does not cover the wing's whole sweep. So the pixels outside it behave differently. Fix the mask. Do not
   redraw.

**A facing with part of its art missing** shows as an empty quadrant. The eye finds the fault at once in motion, because
one side of a symmetric bird does nothing. Motion gates add both wings together and pass it. Compare the two sides
instead (the SIDES row of `flyer_eye_checks.py audit`). Pixels moved left of the axis against right of it read 0.05 on a
frozen or erased wing. Those pixels read 0.94 to 1.00 on every other north and south in `flyer_truth_set.md`.

More traps for this section: [traps.md](traps.md) § Cut-out flip-books: what `flyer_cutout.py` can get wrong.

### Beat timing

**The engine shows frame 1 for one tick and holds the last frame for almost three steps.** Key `i` (from 0) stands at
`i * ticksPerFrame`, the cycle is `(frames + 1) * ticksPerFrame`, and `AnimationWorker_Keyframes.GetKeyframeForTick`
shows the first key at or after the current tick. So frame 1 is on screen 1 tick, each middle frame `ticksPerFrame`
ticks, and the last frame `3 * ticksPerFrame - 1` ticks.

- **A pose that is only in frame 1 is not seen.** Make frame 1 a copy of the last frame. The soorrak's 4-frame book had
  its full raise in frame 1: 1 tick of 30.
- **Put the pose that the eye must read last:** a stroke extreme, or the open glide of a soaring bird.

- The evidence is two sets of identical frames. Only the last frame differed. The user said that the set that held the
  full raise appeared "to beat more and that's better". The other set held a pose part way through the stroke.
- Both sets ran 12 ticks a cycle, 5 beats a second. So the beat count did not change.
- The HOLD row of `flyer_eye_checks.py audit` reports this as advice. The advice rests on that one comparison, and the
  Chicken holds mid-stroke.

### Checking a flip-book before anyone watches it

**Audit:** `flyer_eye_checks.py audit DIR --prefix P --n N --head FACING=x0,y0,x1,y1 [--ref K] [--config JSON]`.

- The rows are FRAMES, HEAD, SIDES, SQUASH, STATIC and HOLD. HEAD tests that the head is held on the skull mass. A person
  places the head box. No box is UNMEASURED.
- The rows are fitted on `flyer_truth_set.md`, the eight birds that the user labelled. The rows are unproven on a
  fresh batch. So green is a lead. Score any new flyer check against that table.

**When a control the user passed goes red, the check is at fault.**

- The Chicken reads OFFENDER at `flier_frame_registration` (17 px, wing mass read as body). The Chicken reads red at
  `flyer_cutout check`, and BROKE at stabilize (`flier_body_stabilize.py`).
- A set started one frame later reads red at `flier_body_stabilize.py`, and at its `--lines` check. The cause: the
  `master` index in the set's config now points at another frame.
- Do not redraw art to satisfy those readings. Fix the check, or set the check aside.

**A pass from stills is not evidence about motion.** The judge passed the double wing, the squash noise and the Porg rip.
The Porg had been accepted from its frames before the user saw it move. Show a judge the `parts` sheet and every frame full
size. Count what the judge catches, never what the judge passes.

**Every flyer review page gets a frame-step control and a slow speed**, beside the true game rate.

- The page has full-size frames and a true-scale view next to a vanilla human. At 5 beats a second a fault goes by too
  fast to diagnose: the user could only call it noise.
- Honour the engine's frame times (above) in the playback. If you do not, the page does not show what ships.
- `src/RimMandrake/Utils/art/flyer_step_page.py` builds such a page from frame folders. The page draws west as east
  mirrored, as the engine does.

**Also verify** these three things:

- The cycle alternates pose, and is not one static image.
- All three facings resolve. A missing `_north_3` silently drops to the bare-path fallback. See "How sprite checks lie" in
  `skills/generating-rimworld-sprites/references/validation-plan.md`.
- The grounded graphic returns cleanly on landing.

A screenshot of the animal as it stands still proves nothing about whether it flies.

**A live flight test is allowed.** Flight is fast and hard to capture: stills show airborne state, track and speed, not animation smoothness (the Pyrelands hawk run).

- Verify by a state read of `Pawn_FlightTracker`. Judge the look of the motion from the flip-book stills and, for smoothness, the user's eye.
- In that joint session, spawn a batch, not one. Read "single spawned pawn is not a sample" in `rimworld-debug-testing`.
- For a flier specifically, `flightStartChanceOnJobStart` makes a lone pawn unlikely to fly at all in any one observation
  window. Spawn ~20 faction-`none` and let the odds work (the user's ruling 2026-09-25).


More traps: [traps.md](traps.md) § 🔴 Flying creatures need a DIFFERENT asset shape — not a wing layer.

More traps for this section: [traps.md](traps.md) § Checking a flip-book before anyone watches it.
