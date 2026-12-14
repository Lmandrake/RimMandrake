# RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS

The off-screen capture `jawa/artboard_capture` with target `texture` (what `s.shot` takes by default) draws Ignition's painted
smoke only in the first section of the capture rect. It cuts the cloud on 17-cell section lines where the game's own frame draws
a round cloud. Judges read these captures, and two of them (Explosive Knockback 0.3.0 visit 6) saw a fault in Ignition that is
not there.

Filed by RIMMANDRAKE_TRACE_IGNITION_SMOKE_STOPPING_AT_SECTION_EDGES (the capture tool's owner gets a capture artefact).

## refs
file: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchArtboardTools.cs
file: src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchSectionLayerTools.cs
file: src/RimMandrake/Ignition/proof/scene_smoke_section_seam_probe.py
file: design/concepts/ExplosiveKnockback/version/in_game/visit_6/evidence/ignition_smoke_seam_probe.md

## spec
Measured on Steve3 and Steve2, 2026-12-14, Ignition DLL 076830c3 (the repo's), RimWorld 1.7.5028:
- On the same paused tick, the smoke field is a round blob, the game's frame (`target frame`) draws it round, and the texture
  capture draws only the section that holds the rect's lower-left corner (the first of the rect in MapDrawer's x-then-z order).
  Moving the rect 8 cells east moves the cut with it.
- The texture taken again after the frame is cut the same: no mesh was stale.
- `jawa/section_layers` before and after the capture: the left-out section's smoke mesh is built, finalized, enabled, render
  queue 3150, mesh bounds the section rect +-2 like the drawn section's. The drop is inside the single manual `cam.Render()` into
  a RenderTexture.
- The texture path is ArtboardRenderNow in JawaBenchArtboardTools.cs. A twin suspect is
  RIMMANDRAKE_IDENTIFY_BROWN_SQUARES_UNDER_BURNING_VENT_GAS (brown cell squares seen only in artboard captures).
- Suspects not yet tested: Unity's dynamic batching of small same-material DrawMesh meshes in a manual render; the post-light
  pass (TransparentPostLight) of the 1.7 renderer; a per-camera state that only the game's own frame sets.

## verify
Run `python.exe src\RimMandrake\Utils\scene.py accept src\RimMandrake\Ignition\proof\scene_smoke_section_seam_probe.py --game
<free Steve game with the current companion>`. In ArtboardRenderNow, try one change at a time: each section's smoke mesh
drawn alone with `Graphics.DrawMesh(..., cam)`, a second `cam.Render()`, and the vanilla gas layer as a control.

## criteria
- The probe's texture capture shows smoke in every section where the frame shows it (red now: blast a leaves out section
  (0,3), blast b leaves out (2,2)), seen red on the current build and green after the repair.
- Until the repair lands, a judge brief that judges smoke takes `target frame` or a screen shot, or the item names why not.
