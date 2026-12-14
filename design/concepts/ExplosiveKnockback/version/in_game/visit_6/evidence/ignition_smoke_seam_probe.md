# Ignition smoke "stopping at section edges": a capture artefact of the off-screen texture render

Item RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES. Probe: `src/RimMandrake/Ignition/proof/scene_smoke_section_seam_probe.py`
at e99785a4e0, run on Steve3 2026-12-14 06:10 PST (run folder on SteveDesktop:
`D:\RimTest\data\scratch\scene_runs\20261214T061002_scene_smoke_section_seam_probe_Steve3_13504`), Ignition DLL sha256
076830c30124c7bc (the repo's DLL), RimWorld 1.7.5028 rev893, tier pyrelands, map fresh:quicktest with the station cleaned.

## What the probe did
A 1-damage Bomb blast of radius 2.9 on a paused tick, the player's camera far away at (64,26), as the visit's sweep did. Blast a at
(14,50) (section lines x = 17 and z = 51); blast b at (32,48) (lines x = 34 and z = 51). On ticks 0, 15, 36 and 300 after each blast,
three readings of the same tick: Ignition's smoke field (smokeHead), the off-screen capture (`s.shot`, `jawa/artboard_capture`
target `texture`, what the visit's judges saw) and the game's own frame (`jawa/artboard_capture` target `frame`).

## Readings
- The smoke field is a round blob on both sides of the lines (blast a, ticks 0 to 36: smokeHead 0.32 at the centre, 0.08 at z = 51,
  0.01 at z = 52; blast b: 0.02 at x = 33, 0.01 at x = 34). The tables of tick 36 are below.
- The game's own frame of each tick draws a round cloud with no straight edge.
- The off-screen texture capture of the same tick cuts the cloud with hard straight edges on the section lines: blast a at x = 17 and
  z = 51, blast b at x = 34 and z = 51. Only the section that holds the blast centre draws the cloud.
- Picture: `ignition_smoke_seam_probe_texture_vs_frame.jpg` (left texture, right frame; red ticks mark the section lines).

## Verdict
A capture artefact: the off-screen texture render (`jawa/artboard_capture` target `texture`) draws Ignition's smoke section by
section and leaves the neighbour sections' smoke out; the game draws it whole. Not an Ignition dirty-marking fault: the item's theory
was also refuted in code (`MarkSmokePaint` dirties the sections at the four corners +-2 cells of every changed cell), and three
other theories were refuted by readings (no roof on the stage save; plume bins of 8 cells registered by radius; no "Could not
regenerate layer" in Steve3's log over the visit run).

## Second run: stale meshes or the texture render itself
Probe at 4e3ebdd8bd on Steve2, 2026-12-14 06:36 PST (run folder on SteveDesktop:
`D:\RimTest\data\scratch\scene_runs\20261214T063635_scene_smoke_section_seam_probe_Steve2_37708`). Each tick also took the
texture capture again AFTER the game's own frame had looked at the rect, and a texture capture of the rect moved 8 cells east.
Picture: `ignition_smoke_seam_probe_second_run.jpg` (columns: texture, frame, texture after the frame, texture of the moved rect).
- The frame again draws a round cloud; the texture again cuts it on the section lines.
- The texture taken after the frame is cut on the same lines: the neighbour meshes are not stale; the texture render itself
  leaves them out.
- In every texture capture the smoke is drawn in exactly one section: the section that holds the capture rect's lower-left
  corner, which is the first section of the rect in MapDrawer's draw order (x outer, z inner). Rect x 8..23 draws section (0,2);
  rect x 16..31 draws only the x = 16 column of section (0,2) and none of section (1,2), though (1,2) fills most of the rect;
  rect x 26..41 draws section (1,2) and none of (2,2); rect x 34..49 draws section (2,2).
- So the off-screen texture render (`jawa/artboard_capture` target `texture`, a manual `cam.Render()` into a RenderTexture) draws
  Ignition's smoke for the first section of the rect only. Its mechanism is the capture tool's to find
  (item RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS); until then, judge smoke from target `frame` or a screen shot.

## Third run: the sections' smoke meshes at render time
Probe at 3516b7421b on Steve3 with the companion built at f543e9a83f (new READ ONLY tool `jawa/section_layers`), 2026-12-14
07:23 PST (run folder on SteveDesktop: `D:\RimTest\data\scratch\scene_runs\20261214T072355_scene_smoke_section_seam_probe_Steve3_43708`).
Each tick read every section over the rect (its smoke layer and sub-meshes) before and after the texture capture.
- Blast a: sections (0,2) and (0,3) both hold the smoke: (0,2) blob 28 vertices, flow sheets 72 + 72; (0,3) blob 12, sheets
  28 + 28. Both are finalized, not disabled, render queue 3150, mesh bounds the section rect +-2 (centre y 0, height 1). (1,2) and
  (1,3) have no smoke to paint (0 vertices, not finalized; smokeHead 0 there). The texture capture draws (0,2) and leaves (0,3) out.
- Blast b: (1,2) blob 12, sheets 60 + 60; (2,2) blob 4, sheets 12 + 12; both finalized, alike in every field but content. The
  texture capture draws (1,2) and leaves (2,2) out.
- The readings before and after the texture capture are the same: nothing is rebuilt by the capture, and nothing was stale.
- So the left-out section's mesh is built, finalized, enabled, in the same queue and inside the camera's view: the drop is inside
  the texture path's single manual `cam.Render()` into a RenderTexture, which the game's own frame (target `frame`) does not share.

## The repair: the texture capture draws in the game frame's order
Item RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS. RimWorld 1.7 runs on the Waylith engine. Its Camera.Render()
hands the frame's queued draws to the texture renderer in raw submission order, map section by map section; the game's own
frame sorts them (opaque first, render queue, a far-to-near depth rank, submission order). Read in the decompiled 1.7.5028
(UnityStubs Camera.Render, RimWorld.dll CameraTextureBaker and MapRenderFeature/TransparentDepthOrder, Waylith DrawSortKey).
Since e18fb82244, `jawa/artboard_capture` target `texture` renders the queued draws in the frame's order
(src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaFrameOrderRender.cs). The deciding scene is
`src/RimMandrake/Ignition/proof/scene_artboard_smoke_sections.py` (the same two blasts, clean plates, per-section reading
`smoke_sections_reading.py`: capture change over frame change on the frame's smoke pixels, 0.5 or more drawn, 0.15 or less left
out, between UNDECIDED and a look decides).
- Red, before the fix: Steve2, companion 41ce8c3faf, Ignition tier list (17 mods), run folder on SteveDesktop
  `D:\RimTest\data\scratch\scene_runs\20261214T083006_scene_artboard_smoke_sections_Steve2_33980`. Texture capture FAIL
  on both blasts at t15 and t36 (later sections 0.0 to 0.125 of the frame); vanilla BlindSmoke over a section corner FAIL
  (0.0 to 0.22). The frame-order renders read PASS (0.61 to 1.02) and also carry the light overlay's tint that raw order lost.
- Green, after the fix: Steve2, companion at 7f91abddee (the fix and its fresh reader's repair a0fd7b44c4), same tier list,
  run folder `D:\RimTest\data\scratch\scene_runs\20261214T085144_scene_artboard_smoke_sections_Steve2_34212`. Texture
  capture PASS on blast a t15 and t36, blast b t15 and the vanilla gas; blast b t36 UNDECIDED (section (2,2) at 0.499 of the
  frame, no section near the cut reading), decided PASS by a fresh Opus judge's look at the frame, the capture and the old
  raw-order render beside it ("D's change from its clean capture has no step at either red line"; the raw-order render "stops
  on straight edges at both red lines"). The raw-order render (`jawa/artboard_variants` base) still reads FAIL on every row.
- VERDICT texture capture: PASS (4 of 4 blast rows: 3 by the reading, 1 by the look).
- So a judge may read smoke and gas from target `texture` again (s.shot's default); the advice above to use target `frame`
  held until this repair.

## smokeHead at tick 36 (rows z, top first; columns x from the rect's left edge)

```
blast a t 36 tick 97 x from 8
  z56   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z55   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z54   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z53   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z52   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z51   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z50   .    .    .    .  0.02 0.16 0.32 0.16 0.02   .    .    .    .    .    .    . 
  z49   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z48   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z47   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z46   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z45   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z44   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
blast b t 36 tick 397 x from 26
  z54   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z53   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z52   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z51   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z50   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z49   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z48   .    .    .    .  0.02 0.16 0.32 0.16 0.02   .    .    .    .    .    .    . 
  z47   .    .    .    .  0.01 0.08 0.16 0.08 0.01   .    .    .    .    .    .    . 
  z46   .    .    .    .    .  0.01 0.02 0.01   .    .    .    .    .    .    .    . 
  z45   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z44   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z43   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
  z42   .    .    .    .    .    .    .    .    .    .    .    .    .    .    .    . 
```
