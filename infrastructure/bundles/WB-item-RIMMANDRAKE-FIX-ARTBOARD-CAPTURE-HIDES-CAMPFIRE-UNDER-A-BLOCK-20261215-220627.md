# WB-item-RIMMANDRAKE-FIX-ARTBOARD-CAPTURE-HIDES-CAMPFIRE-UNDER-A-BLOCK-20261215-220627 (item)

Unit: rm-detached-bench-rimmandrake-fix-artboard-capture-hides-c-1797372626, seat BENCH, Archmagi. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_FIX_ARTBOARD_CAPTURE_HIDES_CAMPFIRE_UNDER_A_BLOCK | REAL | closed at 1045d84ea3 (L2) | a204767ec2 (instanced route, later removed), b046e9cb70 (scene staging), 1045d84ea3 (scene-grab filter; route removed), a3a51b6e5d (fresh-reader test repair), 383b8ecbfe (lesson + instrument trap) | ArchBig 2026-12-15 15:08 PST, scene_artboard_campfire.py accepted run 20261215T150856: PASS, texture flat 0.000, fire lift 24 vs frame 23 |

Group 1 (one cause): the block over a calm campfire in jawa/artboard_capture target 'texture' is the campfire's
MoteHeatDistortion flecks, whose shader samples the scene grab 'Distortion'. The game's frame records that grab; the
off-screen texture renderer records none, so each such draw painted a patch of the main screen's last grab.
JawaFrameOrderRender.LeaveOutGrab now leaves these draws out and names them (capture field grabSkipped); the artboard
variant 'withgrab' keeps them and shows the block. The first theory (MeshBatchRenderer.RecordBatch draws instanced flecks
without their instances) had no measured effect: routed and unrouted renders were pixel-identical (run 20261215T145703),
so JawaInstancedRoute and its Harmony transpiler were removed.

Evidence: /mnt/d/ClaudeWork/rimmandrake/scratch/scene_runs/20261215T150856_scene_artboard_campfire_ArchBig_3090289/
(reading.json, campfire_texture.png, campfire_frame.png, variant_withgrab.png); offline logs in
/mnt/d/ClaudeWork/scratch/artboard_campfire/ (gf.log, st2.log, bh.log).
Fresh read: sealed /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/1045d84ea35a0a67288d1d242f8bc94b81bbbae4 (2 TEST GAP, repaired by the reader in a3a51b6e5d).
Not covered: another off-screen render path (not JawaFrameOrderRender) would meet the same scene-grab trap; recorded in
infrastructure/state/facts/instrument_traps.md.
Games: ArchBig released (left up, minimal list, companion from 1045d84ea3).
