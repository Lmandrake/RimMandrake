## spec
FlowWorks 0.2.0, in-game visit 1 (2026-12-07): five stage-6 checks read PASS but their proofs read no game state, so no
staged known-bad state can turn them red, and their bars stay undecided:

| check | bar | what the proof reads today | what it should read |
|---|---|---|---|
| sc_pit_depth_look | pit_depth_reads_beside_pawn | ProofPitDepthLook: RM_PitLookMath constants | the pit walls drawn per depth beside the pawn on the staged map |
| sc_fountain_liquids | fountain_liquid_reads_by_motion | ProofFountainLiquids: RM_FountainLookMath constants | the staged fountain's drawn motion per liquid |
| sc_works_rebuild_turn | works_on_approved_footprints | ProofWorksFootprint: ThingDefs and port math | a rebuilt work's footprint and ports on the map |
| sc_steel_span_pawn | steel_bridge_pawn_planted | ProofSteelSpanPawn: railing and cable constants | the pawn's drawn layer and feet on a staged steel deck |
| sc_every_switch_off | feature_switches_plain_by_conditions | ProofEverySwitchOff: flips every switch itself, reads its own flips | work stopping on a staged map with every switch off |

The proofs are production C# of the mod (src/RimMandrake/FlowWorks/Source/RM_ConversionProof.cs and the files it calls),
so the repair rebuilds the FlowWorks DLL: an offline_build fix. The fixer runs no live test; it records each of the five
checks UNRUN (`maturation.py unrun`) with its live command from the test table, and the next in-game visit runs them,
each with a planted reading (scene_plants) that reads FAIL and a real run that reads PASS.

A Gemini attempt (codex lane job RIMMANDRAKE_REBUILD_FLOWWORKS_LIVE_PROOFS_TO_READ_THE_MAP-c378db095b5c42c198077272bd38bd82,
voided: timed out at 3,600 s) attached the effect check below but landed no selftest; its unlanded patch is in that job's
patch.diff under /mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/codex_lane/jobs/. Read it as a draft, never as
evidence.

Sent back by the steward run RIMMANDRAKE_ROUTE_FLOWWORKS_VISIT_ONE_FAILURES_BACK_RUN_TWO (road back in_game -> offline_build).

## criteria
Acceptance test: python3 src/RimMandrake/FlowWorks/northstar/selftest_live_proofs_read_the_map.py (absent on main
2026-12-07, so it reads red; the fixer writes it red first): each of the five proofs, against a fake map, reads FAIL on a
known-bad staged state and PASS on the good one.

## launch-checks
must-fail: python3 src/RimMandrake/FlowWorks/northstar/selftest_live_proofs_read_the_map.py
