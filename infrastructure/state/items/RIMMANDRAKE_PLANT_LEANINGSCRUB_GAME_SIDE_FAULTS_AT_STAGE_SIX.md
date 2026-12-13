## spec

Design Version: LeaningScrub 0.1.0. Filed by the 0.1.0 blind challenge, cycle 1 (Stages 4 and 5), as a `Problem_stage6`
fault: Stage 6 owes it at its first visit.

Five planted behaviour faults in game-side callers survived every offline suite of the blind challenge
(`design/concepts/LeaningScrub/version/blind_challenge/cycle_1/lane2/planted_results.jsonl`). The offline tests that read
these files (T_WITNESS_RUNTIME, T_ROUTE_RUNTIME, T_ECONOMY_CAPTURE, T_ECONOMICS) read source text or kernels, not the
running behaviour. The bars they touch prove at Stage 6 only, so only the live scenes can show they catch the faults.

| plant (planted_faults.json) | file | the live scene that must go red |
|---|---|---|
| PF_GS_WITNESS_IDENTITY_WITHOUT_CONTACT | EnvironmentalHazards/Source/RM_WitnessEvidence.cs | sc_maker |
| PF_GS_WITNESS_SEES_THROUGH_WALLS | EnvironmentalHazards/Source/RM_WitnessEvidence.cs | sc_maker |
| PF_GS_ROUTE_ALLOWS_AFTER_END | EnvironmentalHazards/Source/RM_ExpeditionRoute.cs | sc_ordered_travel |
| PF_GS_FUEL_CANE_HEAT_ALWAYS | LeaningScrub/Source/RM_MaterialFuel.cs | sc_cane_fuel |
| PF_GS_ECONCAPTURE_DROPS_SPLIT_CONSUME | LeaningScrub/Source/RM_EconomyCapture.cs | sc_economy_production_observer |

## verify

Acceptance test: none as one command: each plant is built into a test DLL, the named scene runs on a small-list game and
must record a failing row, and the real build must pass the same scene. Record both readings beside the scene's row.

## criteria

- Each of the five scenes is seen red on its plant and green on the real build, on a live game.
- A scene that stays green on its plant is a wrong scene (class SITE or HARNESS): repair it and show it both ways.

## refs

file: src/RimMandrake/EnvironmentalHazards/Source/RM_WitnessEvidence.cs
file: src/RimMandrake/EnvironmentalHazards/Source/RM_ExpeditionRoute.cs
file: src/RimMandrake/LeaningScrub/Source/RM_MaterialFuel.cs
file: src/RimMandrake/LeaningScrub/Source/RM_EconomyCapture.cs
