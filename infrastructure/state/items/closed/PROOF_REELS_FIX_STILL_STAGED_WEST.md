## spec
The FlowWorks proof stagers built every hose reel facing West with `validation_core.reel_west`, so a reel whose hose
target lay elsewhere could not lay its straight lead-out. Each stager builds its reels with
`validation_core.reel_toward(c, target)` instead (landed at 7372e9f1959, with the follow-up fixes 23f2151ebc12 and
534092a88d26): `proof_hose.py`, `lines_proof.py`, `walk_gaps_proof.py`, `pipe_levelling_perf_proof.py`.

## verify
No proof stager outside a selftest stub calls `reel_west` or `reel_west_ops`. The four selftests pass. Live: walk_gaps
PORTS_CORNER_REFUSED and PORTS_ONE_HOSE_PER_SIDE PASS on a fresh map (2026-10-23 round 3a).

## criteria
- A1 (L0): the four selftests pass, with every staged reel built by `reel_toward`.
- A2 (L2): the rows that passed with West reels still pass (walk_gaps ports, realflow, lines, ponds).
- A3 (L2): walk_gaps PORTS_CORNER_REFUSED measures on its own pump; the `--rehearsal` half reads layFailures.

## refs
file: src/RimMandrake/FlowWorks/northstar/proof_hose.py
file: src/RimMandrake/FlowWorks/northstar/lines_proof.py
file: src/RimMandrake/FlowWorks/northstar/walk_gaps_proof.py
file: src/RimMandrake/FlowWorks/northstar/pipe_levelling_perf_proof.py
file: src/RimMandrake/Utils/validation_core.py
