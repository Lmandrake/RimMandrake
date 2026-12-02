# Judge verdict v2: RSW_CarbonFreezingPress (south, east, north)

Judge: claude-opus-5-5, fresh, did not make the art. Date 2026-12-02.
Pictures: `/mnt/d/ClaudeWork/scratch/carbon_art/out_v2/RSW_CarbonFreezingPress_{south,east,north}.png` (512x512 RGBA).
Def (read from `src/RimStarWars/Cuisine/Defs/RSW_CarbonFreezing.xml`): Graphic_Multi, drawSize (3,3), size (2,2),
interactionCellOffset (0,0,-1). Footprint on the canvas: x 85-427, 2 cells of 171 px. No canon folder exists for this
subject in `design/RimStarWars/canon_references/`, so the A lines do not apply.
Rules applied: `design/RimMandrake/art_judge_brief.md` (B1a, B2, C2, C3, D3, D4); the camera rule
`skills/generating-rimworld-sprites/references/building_camera_perspective.md`; "No lit light in permanent object art"
(`skills/generating-rimworld-sprites/SKILL.md`); one machine in every facing
(`skills/generating-rimworld-sprites/references/one_machine_grades_and_facings.md`); the rule that a judge refuses flaws, not polish.
Evidence folder: `/mnt/d/ClaudeWork/scratch/carbon_art/judge_v2/` (trio.png, fits.png, details.png, play32.png,
fit2.py, progress.md).

## Measurements

**The chamber's top ellipse (H/W).** Method (`judge_v2/fit2.py`): for each facing, I took the outer edge of the light ring-top
band (luminance >= 150) on columns every 4 px (top and bottom edge) and on rows every 4 px (left and right edge). I fitted an
axis-aligned least-squares ellipse and trimmed outliers, which removes the clamp brackets that cross the rim. I checked each fit
by eye in `fits.png`. Each fitted ellipse lies on the drawn rim.

| facing | centre (x,y) | W px | H px | H/W | rms | camera band 0.48-0.64 |
|---|---|---|---|---|---|---|
| south | (255.6, 206.6) | 198.4 | 118.2 | **0.596** | 0.46 px | inside |
| north | (255.5, 209.7) | 203.5 | 125.9 | **0.619** | 0.35 px | inside |
| east  | (253.3, 201.2) | 227.5 | 151.6 | **0.666** | 0.46 px | **outside** (also outside the validator's 0.46-0.66 warn band) |

I cross-checked the result with run edges at the centre column and centre row. South gives outer top 147, bottom 266, left 156 and right 355, so
120/200 = 0.60. North gives 146, 273, 154 and 357, so 128/204 = 0.63.

**The plinth, alpha >= 128, against the footprint x 85-427.**

| facing | x | y | width | height |
|---|---|---|---|---|
| south | 83-428 | 124-426 | 346 | 303 |
| north | 83-429 | 123-428 | 347 | 306 |
| east | 76-435 | 101-422 | 360 | 322 |

The south and north plinths agree to 1-3 px. The east plinth is 4 % wider and 6 % taller. Its chamber is 15 % wider and 28 % taller
than the south chamber (227.5 vs 198.4 W, 151.6 vs 118.2 H). A circle under the fixed camera must draw the same on every turn.

**Lit light.** I looked at each facing at 2x (`details.png`). Both console screens on the south are dark, cold panes. The
toggles, vents, handwheels and chamber interior show no glow, flame or emissive colour on any facing. All three pass.

**Alpha.** There is no backdrop, halo or ground shadow. Only south and north have stray pixels outside the plinth:
272 on the south and 7,403 on the north, all alpha 1-2 and black. They are invisible (polish).

## Verdicts

### south: PASS
- C3 camera: the chamber top is an ellipse of 0.596, inside the measured band 0.48-0.64. The lit top and the front band
  (about 82 px of 303) read as the building camera.
- D3 footprint: x 83-428 against 85-427, within 2 px. The plinth fills the footprint and does not float.
- Lit light: none. The screens are dark fixtures.
- B2 at 32 px/cell (`play32.png`): it reads as a few bold shapes (ring, console, plinth) and is not grey mud.
- One machine: I use this facing as the anchor for the turning check.
- Polish: a thin near-black keyline (2-3 px at 512, about 1 px in game) runs round the silhouette and the parts. It is
  thin and like vanilla building art, not a "heavy drawn keyline" (B1a). The silhouette does not rest on it: the grey
  top of value ~140 stands clear of the floor.

### east: REFUSED
1. **Camera.** Quote: "A round thing's top rim is an ellipse 0.56 tall for its width (measured 0.48-0.64 ...)"
   (`building_camera_perspective.md`). The brief's C3 says the same: "a round top is an ellipse 0.56 tall for its width". Measured
   **0.666** (W 227.5, H 151.6). That is above the band and above the validator's own 0.66 warn line. The camera does not turn
   with the building, so the east facing is drawn from a steeper camera than the south.
2. **Size across facings.** Quote, C2: "Facings agree on size, proportions and palette. If one facing looks huge or small,
   that is REDO." The chamber is 15 % wider and 28 % taller than on the south. The plinth is 360x322 against 346x303. At
   play zoom (`play32.png`) the east plainly reads as a bigger machine. Quote, D3: "A picture that overflows the
   footprint ... is REDO." The plinth runs to x 76-435 against the footprint x 85-427, 8-9 px past each side.
3. **Not the same machine turned.** Quote (`one_machine_grades_and_facings.md`): "so that every picture is plainly the
   SAME machine"; "every part in exactly its place and at exactly its size". The south's console is a low box at the
   front edge that rises about 25 px above the deck. On the east it becomes a tall upright cabinet: a top 30 px deep over a face
   143 px tall at x 385-440, y 157-330. The south shows a pipe on both sides of the chamber. The east shows only the near-side
   run, and the far side (screen top) has no pipe.
- **Repair:** redraw east with the south as image 2 and a blockout as image 1. Use the same 2x2 plinth rectangle as the south
  (fills x 85-427, top face about 221 px deep, front band about 82 px). Use the same chamber at W about 198 px with a rim at
  0.56-0.60. Lay the console along the right (front) edge at the south's height, seen end-on with its long top face running
  up the screen. Show the side pipe runs on both sides, the far one in the strip between the chamber and the top edge.
  Lit light: none (pass). One full redraw.

### north: REFUSED
1. **Not the same machine turned.** Quote (`one_machine_grades_and_facings.md`): "so that every picture is plainly the
   SAME machine and every wound, fix and patch sits on the same part in every facing"; "every part in exactly its place".
   - The south's front console stands at the deck's front edge, rises about 25 px above it and is 135 px wide. Turned to
     north, it must show its back and top at the far edge, standing above the plinth's top line at y 123. The north draws
     the far edge bare (`details.png` row 4).
   - The north adds a three-handwheel valve manifold across the near (back) deck edge, y about 340-365. On the south, that edge
     is the far edge, y 125-150, and it is bare (`details.png` row 5). The east does not show the manifold either.
   - A player who turns the building sees the console vanish and three valves appear.
   - The size matches the south (plinth within 3 px). The rim is 0.619, inside the band. Lit light: none. These pass.
- **Repair:** redraw north as the south turned 180°. Show the console's back and top at the far edge, rising above
  the plinth line by the south's console height. Run the side pipes as the south runs them. The near deck edge stays bare, or
  carries only parts that the south also shows at its far edge. A plain hatch on the back face (the plinth's band) is
  allowed: no other facing can see that face. The other route is to keep the manifold as the machine's back part: then
  add it to the south's far deck edge and the east's left end, and still add the console to the north. The first route
  is one edit and leaves the passed south untouched.
- Polish: the rim at 0.619 is near the band's top. Matching the south's 0.596 would make the turn seamless.

## Notes (not verdicts)
- Test 2 (why I fix nothing): the Conductor ordered "edit no file in the repo". The repair is an image-model redraw,
  which is the artist's tool and not in this judge's brief. My verdict must stay independent of the work. A fresh judge
  checks the repairs: one check of the listed refusals only.
- Not given: a true-scale panel beside a vanilla human, and sibling keeps. The Conductor's brief scoped this judgement
  to the camera, lit-light and turning rules, which need neither. D1 and B3 were not judged.
- Brief wording: "_east shows the machine's LEFT side". With the front turned to screen right and the camera to the
  south, the camera sees the machine's right flank. The machine is left/right symmetric, so this decides nothing here.

## Verdict table

| picture | verdict | rule | measured | repair |
|---|---|---|---|---|
| south | PASS | C3 band; D3; no lit light | rim 0.596; plinth x 83-428 | none (polish: thin keyline, alpha-1 dust) |
| east | REFUSED | camera 0.48-0.64; C2 size; D3 footprint; one machine | rim **0.666**; chamber W 227.5 vs 198.4 on the south; plinth x 76-435 | redraw at the south's size and camera, console lying along the front edge, pipes both sides |
| north | REFUSED | one machine ("every part in exactly its place") | rim 0.619 (pass); console missing at far edge; valve manifold that the south lacks | redraw as the south turned 180°: console back at the far edge, no manifold |
