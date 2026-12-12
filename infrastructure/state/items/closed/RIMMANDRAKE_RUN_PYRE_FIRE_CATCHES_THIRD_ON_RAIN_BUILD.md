# RIMMANDRAKE_RUN_PYRE_FIRE_CATCHES_THIRD_ON_RAIN_BUILD

Caused by RIMMANDRAKE_ROUTE_PYRELANDS_VISIT_ONE_FAILURES_BACK_RUN_THREE (steward of Pyrelands 0.3.0 in-game visit 1,
2026-12-11). Line: `sc_fire_catches_and_runs` (bar `fire_catches_and_runs`), class HARNESS on its last row `fcr_f2`
(UNRESOLVED, classed APPARATUS FAULT: judge noise on a state PASS). Lowest stage that can show it: the game. Needs:
game-up.

## spec

The check is not wrong: it was rebuilt on Ignition's edge kernel (b15e667749, captures 969a5bbb06, end-blind judge prompt
5e9ccb629c), seen FAIL on the planted vanilla fire (fcr_c6_plant) and PASS on the real build (fcr_c8). `fcr_f2`'s every
state component read PASS; its one fresh judge read NO, and the same six frames given to two more fresh judges both read
YES (`design/concepts/Pyrelands/version/in_game/visit_1/evidence/judges/fcr_f2_rep1.txt`, `fcr_f2_rep2.txt`). Over the visit the
judge read YES 4 times and NO 2 times (c7's NO was the capture set, since repaired). The judge step is left as it is
(steward's delegated call: one noisy NO costs at most one rerun inside the kind-B budget of 2 of 3; a majority-of-three
judge is not worth the touch on this evidence).

Every SUCCESS so far ran on an earlier DLL (fcr_c8, fcr_c9 on b15e667749; fcr_f1 on b12c073d0d). The Burn's rain
(b60237c605) changed the DLL after them, so build_match counts none of them on the walk build. Run
`sc_fire_catches_and_runs` on the final DLL until its x_of_y (2 of 3 valid runs, `x_of_y_mark` needed) is decided, with a
fresh judge per run; record rows with `maturation.py live-row` (or the next visit's rows).

## verify

The rows of `sc_fire_catches_and_runs` on the final DLL, read by `maturation.py next Pyrelands`.

## criteria

- `sc_fire_catches_and_runs` reaches 2 SUCCESS of its valid runs on the final DLL, each with a fresh judge YES.

## Acceptance test

2 SUCCESS rows of `sc_fire_catches_and_runs` on the final DLL, each with its fresh judge YES. Command:
`python.exe src/RimMandrake/Utils/northstar_driver/cli.py run --mod Pyrelands --plan src/RimMandrake/Pyrelands/northstar_plan.py --no-record --chains fire_catches_and_runs`.
Acceptance test (offline): none, the check reads a live Burn on Ignition's kernel and a judge's look at its captures.

## refs

file: design/concepts/Pyrelands/version/in_game/visit_1/rows.jsonl
file: design/concepts/Pyrelands/version/in_game/visit_1/SUMMARY.md
