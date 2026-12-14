# WB-cause-RIMMANDRAKE-TRACE-IGNITION-SMOKE-STOPPING-AT-SECTION-EDGES-20261214-154533

Member: RIMMANDRAKE_REPAIR_ARTBOARD_TEXTURE_CUTTING_SMOKE_AT_SECTIONS (claimed, doing). Class: REAL.

## State (2026-12-14 08:25 PST)
- Split recorded (ledger shape, 2 parts): the texture capture draws smoke in every section (check: evidence page gets the
  scene's VERDICT line); part 2 holds (the evidence page tells judges to use target frame until the repair).
- Landed 6e26bd6bf9 and 41ce8c3faf: jawa/artboard_variants (instrument), scene_artboard_smoke_sections.py (deciding scene),
  smoke_sections_reading.py + selftest (green offline).
- Engine read (decompiled 1.7.5028 in /mnt/d/ClaudeWork/scratch/waylith_decomp/now_{core,stubs,rw}): Camera.Render() ->
  CameraTextureBaker draws pending draws in RAW submission order; the frame (MapRenderFeature) sorts by render queue, a
  transparent depth rank (TransparentDepthOrder) and submission order. TransparentPostLight has depthWrite false. Mechanism
  of the dropped later-section blob not yet read; variants sorted / framesort / uniqueMaterials decide it live.
- Live: not run; every game held 08:00-08:25 PST. Throwaway clone on SteveDesktop: ~/rmbig/scratch/UNKNOWN/smokecut (41ce8c3faf).

## Next
1. A free Steve game with Ignition in its list and the companion at >= 41ce8c3faf (install it with the game down if not).
2. In the smokecut clone: python.exe src/RimMandrake/Utils/scene.py accept src/RimMandrake/Ignition/proof/scene_artboard_smoke_sections.py --game <game>
3. Move ArtboardRenderNow to the variant that reads PASS; rerun; fresh reader; close.
