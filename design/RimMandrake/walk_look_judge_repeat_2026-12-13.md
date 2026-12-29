# Does the walk look's judge name the same faults twice on the same pictures?

Line: RIMMANDRAKE_MEASURE_WHETHER_THE_WALK_LOOK_S_JUDGE_NAMES_THE. Measured 2026-12-13 on SteveDesktop, on the
Conductor's order. No game, no new capture, no pipeline code changed.

## The answer in plain words

A look on this page is one judging pass of `walk_look.py judge` over one capture folder. The judge is stable on what
is wrong, and unstable on how much of it each look names.

- On the same pictures, three looks named 142 distinct defects at 34 stations. 54 were named by all three, 38 by
  two, 50 by one.
- Each judging pass over these pictures names about 95 defects. Of those, about 56 % are named by both other looks, about 83 % by at least one
  other look, and about 17 % by that look alone.
- 10 defects named by one look only, drawn at random, were all present in the pictures (10 of 10). One of the 10
  is ordinary base-game art that the judge's brief says is never a fault (the vanilla battery). No defect of the
  10 was invented.
- So a one-look-only fault is not a phantom: it is a real thing that the other two looks missed. The judge
  misses; it does not hallucinate (on this sample of 10).
- The walk's look-fix-look loop (a look, a fix run by the mod's builder, the next look) is sound but slow, and a
  fault count after a fix says little by itself. The same pictures gave 103,
  97 and 92 faults at the same 34 stations. Between two looks at the same pictures, 12 stations had more faults
  and 12 had fewer. Between look 1 and look 2 of FlowWorks, with a fix run between them, 8 stations had more and 13
  fewer. That movement is the size of the judge's own spread, so it is no evidence that the fix helped or hurt.

## What was measured

- The pictures: FlowWorks's look 2 (record `old-designs:design/concepts/FlowWorks/version/walk_brief/walk_look_arrival_4.json`,
  commit 64d230d65d), the showing folder
  `D:\ClaudeWork\rimmandrake\showings\walk_look_FlowWorks_20261213_224855_rm_walk_look_flowworks_1797230925` on
  Archmagi: 72 capture pictures at 35 stations. The pictures were copied to SteveDesktop byte for byte. The copy holds
  the `look/` folder, the 35 station pictures and `look_stations.json`.
- The judges: the recorded look (called "rec" below), then `walk_look.py judge <copy> --mod FlowWorks --model
  opus` twice, on two separate copies, at the same time ("r2", "r3"). Each part of each station is one cold judge
  process with Read only, the same brief, crops and model as the recorded look. Each repeat took 15 minutes and
  about 3.2 million weighted tokens; the recorded look took 2.9 million.
- The judge step runs on stored pictures with no record outside its folder: it writes only `walk_look.json` and
  `walk_look.md` into the capture folder. The repeats wrote into their own copies; the recorded look is untouched.
- The recorded look could not judge station 96 (Works turned four ways): cutting its captures failed with
  `OSError: [Errno 12] Cannot allocate memory` on Archmagi. Both repeats judged it. Station 96 is left out of the
  three-way counts. Filed as `RIMMANDRAKE_RETRY_WALK_LOOK_CUT_ON_ENOMEM_NOT_SKIP`.
- The matching: one reader (this run) grouped the 300 faults into defects by what each fault points at (the
  station, the tile and the thing), not by words. A fault whose own words name two defects joins both (9 of 300).
  At the pit stations 2 to 7 and 86, every "the walls or corners do not match" fault is one defect per station.
  The full grouping is `design/RimMandrake/walk_look_judge_repeat_2026-12-13.data/defects.txt`, the faults
  `faults.json` beside it, and `count.py` beside it recounts both and redraws the step-4 sample.

## The three counts (34 stations judged by all three)

| named by | defects | share |
|---|---|---|
| 3 of 3 | 54 | 38 % |
| 2 of 3 | 38 (rec+r2 16, rec+r3 12, r2+r3 10) | 27 % |
| 1 of 3 | 50 (rec 15, r2 18, r3 17) | 35 % |
| all | 142 | |

| look | defects it named | also named by both others | by one other | by itself alone |
|---|---|---|---|---|
| rec | 97 | 54 | 28 | 15 |
| r2 | 98 | 54 | 26 | 18 |
| r3 | 93 | 54 | 22 | 17 |

- Every look read NOT READY. 31 of 34 stations were faulted by all three; stations 3, 4 and 27 were faulted by
  two of three and CLEAN in the third. On station 96, r2 and r3 named the same 4 defects.
- Defect kinds are steadier than defect places. A one-look defect is often a kind that the other looks named at a
  sibling station: r3 alone named the hangers that cross the deck at station 62, and all three named the same at
  station 63; the plain black rectangle round a pit is named 3 of 3 at station 26, 2 of 3 at 60, 61, 63 and 86, and
  1 of 3 at 78.
- An estimate, not a measurement: the 50 single and 38 double defects suggest about 20 more real defects that no
  look named (Chao's estimate for three samples). Then each look names about 60 % of the defects in the pictures
  [guess ~60%: the estimate assumes every defect is equally easy to see, which is false].

### Ten defects named by 3 of 3

| station | defect | tile (cells x, z, w, h) |
|---|---|---|
| 1 | deeper water drawn lighter than shallow water | `t11_x38_z42_c04_x42_z45.png` (42,45,4,3) |
| 1 | the outer pit rim has no lip band; the inner steps have one | `t09_x14_z42_c06_x14_z48.png` (14,48,4,2) |
| 5 | the pit's side walls and corners do not match | `t00_x71_z18_c00_x71_z18.png` (71,18,3,3) |
| 26 | the sluice post's knob sticks past the canal edge | `t00_x14_z58_c00_x14_z58.png` (14,58,4,3) |
| 64 | the chains run past the south landing and hang loose | `t00_x52_z164_c00_x52_z164.png` (52,164,3,3) |
| 65 | the landing is pale concrete, pasted on | `t00_x57_z164_c00_x57_z164.png` (57,164,3,3) |
| 67 | the north struts and cables run past the abutment | `t00_x67_z164_c01_x67_z167.png` (67,167,3,3) |
| 90 | the living colonist in the tar has no sign | `t00_x140_z108_c04_x144_z111.png` (144,111,4,3) |
| 91 | the pool's top-left cell has a notch | `t00_x175_z61_c00_x175_z61.png` (175,61,4,3) |
| 92 | the pipe in the cut is darker, with thick brown collars | `t00_x175_z69_c05_x183_z72.png` (183,72,4,3) |

### Ten defects named by 2 of 3

| station | defect | looks | tile (cells) |
|---|---|---|---|
| 2 | the colonist is drawn whole, not standing low | rec, r2 | `t00_x56_z18_c00_x56_z18.png` (56,18,3,3) |
| 4 | the pit's side walls and corners do not match | r2, r3 | `t00_x66_z18_c00_x66_z18.png` (66,18,3,3) |
| 26 | a light band inside the water half | rec, r2 | `t00_x14_z58_c00_x14_z58.png` (14,58,4,3) |
| 28 | the two gate pieces do not match | rec, r3 | `t00_x28_z58_c00_x28_z58.png` (28,58,4,3) |
| 61 | the pit is framed by a black rectangle | r2, r3 | `t00_x22_z159_c00_x22_z159.png` (22,159,4,3) |
| 91 | the inner cut is a light grey frame unlike the pit walls | r2, r3 | `t00_x175_z61_c05_x183_z64.png` (183,64,4,3) |
| 91 | a lone grey clamp on the copper pipe east of the pit | rec, r2 | `t00_x175_z61_c05_x183_z64.png` (183,64,4,3) |
| 93 | the cairn's jet is painted down the stone front | rec, r3 | `t01_x187_z100_c01_x187_z103.png` (187,103,4,3) |
| 95 | the wrecked pump has no east port | rec, r2 | `t00_x200_z100_c06_x200_z106.png` (200,106,4,3) |
| 97 | each deck is two strips with a seam down the middle | rec, r2 | `t01_x215_z149_c04_x219_z152.png` (219,152,4,3) |

### Ten defects named by 1 of 3

| station | defect | look | tile (cells) |
|---|---|---|---|
| 1 | the black edge line is drawn crisp on top of the water | r3 | `t02_x38_z15_c04_x42_z18.png` (42,18,4,3) |
| 6 | the colonist is at full brightness in a 4 m pit | rec | `t00_x76_z18_c00_x76_z18.png` (76,18,3,3) |
| 62 | the hanger rods run across the whole deck | r3 | `t00_x30_z159_c00_x30_z159.png` (30,159,4,3) |
| 83 | cell-sized dark squares round the pool | rec | `t00_x100_z150_c07_x104_z156.png` (104,156,4,3) |
| 90 | the tar is a flat black fill | r3 | `t00_x140_z108_c03_x140_z111.png` (140,111,4,3) |
| 91 | the curved pipe to the near tank is thicker and greener | r2 | `t00_x175_z61_c03_x175_z64.png` (175,64,4,3) |
| 91 | hard-edged shading patches on the dirt | r3 | `t00_x175_z61_c01_x179_z61.png` (179,61,4,3) |
| 91 | the pipe jogs sideways inside the pit | r2 | `t00_x175_z61_c05_x183_z64.png` (183,64,4,3) |
| 92 | the far tank is already nearly full before the test | r3 | `t01_x187_z69_c02_x187_z72.png` (187,72,4,3) |
| 95 | the repaired detox basins hold different fills | r3 | `t01_x212_z100_c00_x212_z100.png` (212,100,4,3) |

## Step 4: is a one-look defect in the picture?

This run cut the crops with `walk_look.crops()` from the copied captures and read each crop at 192 px a cell. The
10 were drawn at random from the 50 one-look defects (`random.seed(20261213)` in `count.py`).

| station | defect (look) | in the picture? |
|---|---|---|
| 66 | the pit's south wall has no lighter rim (r2) | yes: the west and east walls have a band, the south edge has none |
| 78 | the hangers under the far chain stop short of the deck rail (rec) | yes, slight: a gap of a few pixels above the rail |
| 98 | loose dark soil squares with hard edges south of the holes (r2) | yes |
| 89 | the west arm of the water cross is dark brown, the other arms grey (r3) | yes: plain in the whole tile, faint in the crop |
| 88 | the pipe enters the central monitor with no fitting (rec) | yes: the sprinkler has orange flanges, the monitor none |
| 91 | the pipe jogs sideways inside the pit (r2) | yes |
| 87 | the empty tank's gauge glass is blue-grey like water (r3) | yes: the glass is blue-grey; whether it reads as water is taste |
| 94 | the box beside each tank is a flat yellow placeholder (r2) | present, but it is RimWorld's own battery: `Building_Battery.BatteryBarFilledMat` is yellow (0.9, 0.85, 0.2); the brief says base-game art is never a fault |
| 6 | the colonist is at full brightness in a 4 m pit (rec) | yes |
| 1 | a square of water shows where two step faces should join (r2) | yes |

- Present and a fault under the brief: 9 of 10. Present but excluded by the brief's own rule: 1 of 10. Not in
  the picture: 0 of 10.
- The base-game battery is not only a one-look error: at station 92, all three looks named the battery above the
  pump as "a flat yellow placeholder" (3 of 3). Agreement among judges is not proof that a fault is real.

## What it means for the loop

- The builder is not sent after phantoms: a fault that the next look does not repeat is, on this sample, a real
  thing that the next look missed. The fix run's work is not wasted.
- A look is a sample of the defects, not a census. Each look names roughly three in five of what is there. So
  after a fix, the next look names defects that the last look missed, and "newly faulted" or "more faults at a
  station" is mostly the judge's spread, not a fix that broke something.
- The loop converges only when the pool of real defects empties, and the count per look moves by about as much
  from the judge alone as from one fix run. Read convergence from the defects fixed and from the 3-of-3 set, not
  from the fault count.
- A station that reads CLEAN once can still hold a defect: on these pictures, three stations (3, 4, 27) read
  CLEAN in one look of three while the other two named a real defect there.
- The faults are stable enough to steer the work: the 54 defects that all three looks named are a firm list for a
  builder.

## What was not measured

- Only FlowWorks's look 2, one model (opus), one brief text. GimmeSomeSlack and look 1 were not re-judged.
- The grouping of faults into defects is one reader's reading. On 2026-12-14 the walk look's own grouping reader
  (`walk_look.defects`, one Opus reader per station) grouped the same faults once: 153 defects, 59, 37 and 57 named by
  3, 2 and 1 looks; pairwise agreement with `defects.txt` precision 0.90, recall 0.945 (`group_measure.py` and
  `group_measure.json` beside the faults).
- Step 4 looked at 10 of the 50 one-look defects only. The 2-of-3 and 3-of-3 defects were not looked at, except the
  battery at station 92.
- Step 4 checks that the thing is in the picture. Step 4 does not check that the user would call the thing a fault.
- The estimate of about 20 unnamed defects is a model's estimate, not a count.
- Whether the judge's spread differs on SteveDesktop and on Archmagi was not measured; the recorded look ran on
  Archmagi and the repeats on SteveDesktop, with the same model and brief.
