## spec
The bridge's off-screen capture `jawa/artboard_capture` (target `texture`, the default of the scene library's `s.shot`)
draws an opaque dark block, about 2.5 × 2 cells, over a calm campfire and its smoke, and the campfire does not show. The
game's own screen at play zoom shows the same instant correctly: the campfire under a translucent grey haze. Judges read
`s.shot` pictures, so a judge of smoke or of a campfire sees a fault the player does not see (Ignition night order,
2026-12-15: a judge refused embers with GROUNDS PLAYER for this block).

Tried and refuted (ArchBig, 2026-12-15; evidence `D:\ClaudeWork\rimmandrake\evidence_artboard_campfire_2026-12-15`):

- Draw order. `jawa/artboard_variants` base (raw order), nowater, sorted and framesort all show the same block.
- Stale property arena. `CameraTextureBaker.Render` resolves each draw's `PropertyRange` against
  `MeshDrawSubmission.ActiveArena`, and `CaptureSnapshot` flips and clears that arena. A companion that rendered against
  the snapshot's arena found no snapshot at capture time (`arena: active`), and the block did not change.

Next theory, untested: the smoke fleck's texture is not bound in the texture renderer (`MaterialBindingResolver`,
`DrawItemFactory.TryMake`), so its quads draw black at full alpha. Decompiled sources on Archmagi:
`D:\ClaudeWork\rimmandrake\IGN_NIGHT_ORDER\decomp`. Stage scripts: `exp_artboard_campfire.py` and `exp2_artboard_arena.py` in
the evidence folder (calm campfire, 1800 ticks, then the captures).

## verify
Stage the calm campfire as `exp_artboard_campfire.py` does. Take `jawa/artboard_capture` and the screen twin
(`s.shot(..., screen=True)`) of the same rect at the same tick. Today the capture shows the block: the test is red.

## criteria
The off-screen capture of the staged calm campfire shows the campfire sprite under translucent smoke, as the screen twin
does, and no opaque block.
