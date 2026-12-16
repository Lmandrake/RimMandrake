# One planted-fault pass per check, then validation of the original repair

Code: `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/selftest_blind_check_pass.py`.
Tests: `src/RimMandrake/rimflow/selftest_blind_check_pass.py`.
Command: `python3 src/RimMandrake/rimflow/selftest_blind_check_pass.py`.

Item: `RIMMANDRAKE_BLIND_JUDGE_REPAIR_BY_HAND_AFTER_THE_ROOM_WORKER`.
Danger: repeated hunts of a repaired static check can keep a mod in the blind round indefinitely. Ignition's
T_HANDOFF_CENSUS_OFFLINE took six looks and five repairs on December 11. A live scene decides a live bar;
hunting the bar's offline guard adds another decider before that evidence exists.

Offline simulation: yes. Temporary repositories and fake judge transports exercise the real round selection,
repair loop and production cycle callback. No game, bridge or model runs in these checks.

## PROMISES

- **live-decided-guards-read-later-stage.** A bar that proves after the offline stages has no check hunted by the
  blind round, even when `offline_decides` lists a guard. Lane 1 records a deferred `not_kernel` row without a
  source read or a judge launch. The blind packet instructs the judge to return LATER STAGE for that bar.
- **pure-logic-keeps-the-full-round.** A bar that proves offline keeps its offline deciders in the blind round.
- **repaired-checks-validate-the-original-case.** A fresh validation packet carries the original refusals and
  regression commands. Both lanes ask for validation of those cases, with no new probes of repaired checks.
- **failed-validation-does-not-start-another-hunt.** A refusal of a check already repaired in this blind round
  stops its bar instead of starting another repair. Check identity includes suffix and file forms, and a shared
  check is repaired once across bars. Earlier regression tests still decide real returns.
- **cycle-carries-repair-cases-to-the-fresh-look.** The production cycle carries the loop's repair records through
  the fresh inspection into the look options, then into the judge's evidence.

Enforced by: `judge_beside.py` (`round_checks`, `read_lane_one`, `run_judge_loop`, `run_card_remediation`, `run_cycle`).

## What is not promised

The offline checks do not measure a real judge's adherence to the brief. The first real blind round reads that
behavior. Live scenes remain owed to their later card.
