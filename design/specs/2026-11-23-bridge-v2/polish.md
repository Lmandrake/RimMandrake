# Polish list beside `boundary.md` (BRIDGE v2.0)

A record of minor points that are not significant (`CLAUDE.md` §Code is clean when its promises are tested). Nobody works them.

## CALM PROFILE (fresh read of 5f1549339b, 2026-11-25)

- `JawaBenchCalmProfile.Weather`: the condition is registered before its entry is written; a `TransitionTo` that throws leaves the forced weather with no entry.
- `JawaBenchCalmProfile.Gate`: the before value is always "off"; a gate that `jawa/scene_gate` armed first is released at leave and reads as put back.
- `Gate.TakeBack` shares the allow list with `allowIncidents`: with RaidEnemy in both and one firing, the exception reads "closed UNUSED".
- `certified` is taken on the caller's word by the tool; only `calm_profile.arm_args` fills it from the certificate.
- The second-driver path inside `Session.Arm` logs its breach at tick -1 (the tool checks first, so nothing reaches it).
- `Breaches.SinkFaults++` is outside the lock.
- `prove_ordered_rescue.py` R5 prints the ticks before and after but does not compare them, and does not check the reason (the reason is a fixed non-empty string in `JawaBenchForce.cs`).
- `prove_ordered_rescue.py` R3: a hostile that fails to spawn reads FAIL (exit 1); the docstring calls a missing scene NO VERDICT (exit 2).
- `prove_tap_certificate.py` `judge_job`: the think-tree route now also accepts a queued `WorkGiverDef:<defName>` row as evidence (real tree rows are plentiful).
- `JawaBenchCast.cs` `Giver()`: with no node, `workGiverDef` now wins over `j.jobGiver`; no reader depends on the old order.
- A held incident's `caller` names Harmony's replacement (`...IncidentWorker.TryExecute_Patch4`), not the real caller, when the call came from a tool (live, 2026-11-25).
- `JawaBenchTerrainTools.cs` `jawa/spawn_pawn`: with `count` > 1 and no Standable cell within 4 of the root, every pawn silently lands on the root and the reply still reads success; risk: a staged cast stands stacked on one boxed-in cell and never wanders (joint flyer run 1, 2026-11-26: 8 `RM_Skinflap` on one cell for 2,500 ticks). Report a `fellBackToRoot` count on the reply.
- src/RimMandrake/Utils/scene_mutants.py: 395 `_side` collects the green random states in the sorted order of `trace_<request>.jsonl` names, and a request id is `run_<random hex>`, not the order of `s.run`; risk: a listed scene with two or more `s.run` calls gets its red run's random states written back to the wrong runs (the one listed scene today, `scene_storeroom_pit`, has one `s.run`).
- `src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchAllocProbe.cs` `FrameFinBody`: `Find.TickManager?.TicksGame` throws when `Current.Game` is null (`Find.TickManager` is `Current.Game.tickManager`), so a `jawa/alloc_probe` window that runs at the main menu faults on its first GC and reads as a mod FAIL (0 ticks, hook faults=1). Seen 2026-11-26, lane job J20261126T182302Z-6b95ca. Read `Current.Game?.tickManager`, and refuse to open a window with no game loaded.
- `design/specs/2026-11-23-bridge-v2/boundary.md` L665 and L682: list `JoyGiverDef:<defName>` beside `WorkGiverDef` and `ThinkNode_JobGiver` in `via` and `It accepts`, matching L650 and `JawaBenchForce.cs`.
