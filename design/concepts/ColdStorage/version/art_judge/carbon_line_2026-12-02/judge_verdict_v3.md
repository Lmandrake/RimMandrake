# Judge verdict v3: RSW_CarbonFreezingPress east and north

Judge: claude-opus-5-5. I am a fresh judge and I did not make this art. Date: 2026-12-02.
Brief: `design/RimMandrake/art_judge_brief.md@9f723ada0c`. I also applied:
- the camera rule (`skills/generating-rimworld-sprites/references/building_camera_perspective.md`);
- "No lit light in permanent object art" (`skills/generating-rimworld-sprites/SKILL.md` and `references/one_machine_grades_and_facings.md`);
- `standing_rulings.md` §The judge refuses flaws, not polish;
- the Conductor's four open points, which carry the owner's authority.

Pictures judged (sha256 prefix):
- `out/RSW_CarbonFreezingPress_east.png`: 04ab3426306c.
- `out/RSW_CarbonFreezingPress_north.png`: d52f633c7f62.

The reference is `out/RSW_CarbonFreezingPress_south.png` (9a6aea77d5a6). It already passed, and I did not re-judge it.

Evidence folder: `/mnt/d/ClaudeWork/scratch/carbon_art/judge_v3/`. It holds:
- `trio.png`: the south, east and north pictures on a checkerboard, with the footprint box x/y 85-427;
- `*_2x.png`: each facing at 2x on floor colour;
- `fit_*.png` and `fits_en.png`: the fitted ellipses drawn on the pictures;
- `north_pipes.png`: a crop of the north pipes;
- `rayfit.py` and `prof.py`: the measurement scripts;
- `progress.md`.

## Measurements

**(1) The top ellipse of the chamber.** Method (`rayfit.py`):
- From the centre of the chamber I cast a ray every 1.5°.
- On each ray, the rim point is the end of the first run of ring-top pixels with luminance of 150 or more that is at least 8 px long.
- I fitted an axis-aligned least-squares ellipse to those points and trimmed the outliers. The trim takes out the four clamp brackets that cross the rim.
- I checked each fit by eye (`fits_en.png`). The magenta ellipse lies on the drawn outer rim in both pictures.
- Cross-check by hand from the luminance runs on the east picture (`prof.py`):
  - the outline on column 239 is at y 145 and y 262/263;
  - the outline on row 204 is at x 135 and x 340;
  - so the ratio is 117/205 = 0.57.

| facing | centre (x,y) | W px | H px | H/W | rms | band 0.48-0.64 |
|---|---|---|---|---|---|---|
| south (reference) | (255.6, 206.5) | 198.5 | 118.6 | 0.597 | 0.46 | inside |
| east | (238.1, 204.3) | 201.6 | 116.1 | **0.576** | 0.35 | inside |
| north | (255.5, 206.6) | 199.5 | 118.8 | **0.595** | 0.42 | inside |

**(2) The size and place of the plinth and the chamber.** Opaque bounds at alpha 128 or more:
- south: x 83-428, y 124-426;
- east: x 83-428, y 124-426, the same as south to the pixel;
- north: plinth x 83-429, y 124-427. The console back adds x 190-322 at y 96-123.

The chamber against south:
- east: width +1.6 %, height -2.1 %. Its centre is 17.5 px west of the south centre and 2 px higher.
- north: width +0.5 %, height +0.2 %. Its centre is within 0.1 px of the south centre.

**(3) Parts against south turned.** South has these parts:
- the plinth;
- the round chamber with its ring, its inner plate and two inner posts;
- 4 clamp brackets on the diagonals;
- a front console with 2 screens, 4 toggles and a vent;
- two double pipe runs. Each run leaves a side of the chamber, runs toward the front, turns inward and enters a side of the console.

East:
- The console is on the screen-right edge, as the front faces east.
- It has the same 4 clamps, the same chamber and the same plinth.
- The pipes still feed the console at both ends:
  - a short run from the NE clamp enters the north end of the console;
  - a double run enters the south end of the console after it runs along the machine's south side.
- Nothing is missing.

North:
- The console is at the far edge. Its back box (x 190-322) lines up with the south console (x 185-325).
- The chamber, the 4 clamps and the plinth match south.
- **The two pipe runs do not turn with the machine** (`north_pipes.png`):
  - each run leaves the chamber's side;
  - it runs DOWN to the near (south) edge, which is the machine's back in this facing;
  - it turns inward and plugs into the front of the chamber base.
- No pipe reaches the console at the far edge. South turned 180° puts these runs between the chamber's sides and the console at the FAR edge.

**(4) Lit light.** I looked at both pictures at 2x:
- The east console screens are dark panes. The toggles are grey metal.
- The chamber interior is cold grey. No glow, flame or emissive colour shows.

The pixel scan agrees. In each facing, 0 pixels have saturation > 0.25 together with luminance > 0.5. Saturation peaks at 0.44 on 3-7 dark pixels.

**Alpha (D4):**
- There is no halo, backdrop or ground shadow on either picture.
- North has one column of anti-alias pixels at x 82, with alpha 37 or less. That is negligible.

## Verdicts

### east: PASS
- (1) The ellipse is 0.576, inside the band 0.48-0.64. The chamber matches south within 2 % on both axes.
- (2) The plinth matches south to the pixel.
- (3) Every part of south is present, and the console faces east.
- (4) No lit light.

Polish (blocks nothing):
- The chamber sits 17.5 px (0.10 cell, about 3 px at 32 px/cell) west of south's centred place. The artist moved it to clear the console. South turned would keep it centred.
- The long pipe run takes off at the NW clamp and runs down the screen-left side, which is the machine's back, before the south side. South turned would take it straight off the chamber's south side. The run still feeds the console.
- The vent grille and T-plate on the chamber base face the camera. South turned would put them on the console side (east).

### north: REFUSED
- Passed:
  - (1) The ellipse is 0.595.
  - (2) The plinth and the chamber match south within 1 px.
  - (4) No lit light.
  - The console is on the far edge and lines up with south.
- Refused on (3). The promise, from the Conductor's brief: "every part sits where south turned would put it, and nothing is added or missing".
  - Also the one-machine rule (`one_machine_grades_and_facings.md` l.4-5): "every picture is plainly the SAME machine and every wound, fix and patch sits on the same part in every facing".
- What I saw:
  - In south, both double pipe runs join the chamber to the console.
  - In north, both runs go to the NEAR edge, which is the machine's back, and loop back into the front of the chamber base.
  - The runs that feed the console are missing, and two runs on the back are added. The console at the far edge is fed by no pipe.
  - Turning the machine shows the plumbing jump from the console side to the opposite side.
- would_pass: north shows each pipe run on the console side, the far edge, as south turned 180° puts it, and shows no pipe on the near edge.
- smallest_fix: one edit of north.png, with south.png as image 2.
  - Keep the plinth, chamber, clamps and console exactly in place.
  - Paint the two near-edge pipe loops out to plain plinth top.
  - Draw each double run from the side bracket of the chamber (left and right, where it leaves now) UP the plinth's side to the far edge. Turn it inward along the far edge, above the ring at y ≈ 130, and into the base of the console box (x 190-322).
  - The parts behind the ring may hide.
  - Attainable: yes. Cost: one rerun.
  - After the fix, re-measure the ellipse: it must stay in 0.48-0.64 with width within 3 % of 198.5. Re-check that nothing else moved.
- criterion_verdict: sound. A 180° turn of a fixed machine moves the plumbing with the console. The fix is a drawable redraw.
- new_since: first. I am a fresh judge, and this is my first look at these files.

Polish (blocks nothing):
- The console box is drawn wholly beyond the far edge (y 96-123). By south's depth it would overlap the far strip of the top face by about 15-20 px.
- The vent grille and T-plate face the camera. South turned would hide them on the far side.
- There is a faint anti-alias column at x 82.

Why I did not fix north myself: the Conductor's brief scopes this run to verdicts plus a named repair ("Stop when the two have verdicts"). The repair is a generative redraw of the pipe runs across the top face, so it belongs to the drawing seat. A script-painted pipe would risk E2. A new judge must look at the redrawn north, and that look checks only this refusal (Rule 2).

## Verdict table

| picture | verdict | ellipse H/W | size and place against south | parts against south turned | lit light |
|---|---|---|---|---|---|
| RSW_CarbonFreezingPress_east.png | **PASS** | 0.576 | plinth identical; chamber ±2 %, 17.5 px west (polish) | all present; pipe take-off point moved (polish) | none |
| RSW_CarbonFreezingPress_north.png | **REFUSED** | 0.595 | plinth and chamber within 1 px | pipe runs on the near (back) edge looping into the chamber; no pipe to the console at the far edge | none |
