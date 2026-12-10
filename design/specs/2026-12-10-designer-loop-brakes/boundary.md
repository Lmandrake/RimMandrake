# BOUNDARY: the Designer loop's brakes count only evidence of the loop they guard, Design Version 0.1.0

Code: `src/RimMandrake/rimflow/designer_stage.py` (`hold_lift_at`, `no_result_runs`, `placeholder_charges`,
`_loop_charges`, `loop_start`, `loop_spend`, `loop_placeholders`, `loop_ceiling`, `refusals_since_loop`,
`released_tsns`, `uncited`, `owner_uncited`, `answers_by_who`, `lift_park`, `open_run`, `run_budget`, `abort_run`),
`src/RimMandrake/rimflow/coverage_judge.py` (`hold_lift`, `after_lift`, `releases`, `look_balance`, `counting_window`,
`stop_reason`), `src/RimMandrake/rimflow/role_launch.py` (`close_concept`, `stage_stop`),
`src/RimMandrake/rimflow/control.py` (`owner_lifted_at`) and `src/RimMandrake/rimflow/maturation_autonomy.py`
(`final_stop`). Each promise has a test of its name in `src/RimMandrake/rimflow/selftest_designer_loop_brakes.py`.
Written 2026-12-10 by the direct line `RIMMANDRAKE_REPAIR_DESIGNER_LOOP_BRAKES_TRIPPED_BY_OLD_COUNTS`, on the
Conductor's measurements of the first Designer runs after he lifted the mod holds of 2026-11-16. This page covers only
these rules; the void counting of the ceiling is on `design/specs/2026-11-19-void-counters/boundary.md`, and the
sign-off's reset on `design/specs/2026-11-19-coverage-signoff-and-slots/boundary.md`.

## What each brake guards

- **The loop ceiling** (`loop_ceiling`, `LOOP_CEILING_FACTOR` x the task cap, then the concept parks) and **the
  coverage judge's refusal limit** (`stop_reason`, the store's `coverage.not_covered` with its run, spend, malformed
  and fault caps) guard one danger: a judge-and-rework loop that spends and fixes nothing. Evidence: ExplosiveKnockback,
  2026-11-12, nine coverage refusals in three hours and about 90M tokens against a 4M cap
  (`design/specs/2026-11-12-refusal-contract-for-judges-and-gates.md` §0 and §3).
- A count is evidence of that loop only when it measures the loop's own work on the design it is judging now.
  Three counts measured 2026-12-10 were not:
  - Contagion parked on 8,795,304 tokens: 7,928,045 of them were spent on or before 2026-11-16, before the hold, and
    2,000,000 were four placeholder charges of 500,000 for runs that left no result.
  - Cauldron's first stage-5 run after the lift stopped on two `not_covered` verdicts of 2026-11-16. Stages 3 and 4
    had just been redone, so no verdict had read the present tree, sheet or scenes.
  - The run budget and the Conductor's release are no brakes: see the promises below.

## Which counts restart when, and why

| count | restarts at | why |
|---|---|---|
| the loop's spend (the ceiling) | the first judge round; his word or the Conductor's act that lifts a park (`loop_since`); his mod hold's lift (`hold_lift_at`) | his hold stopped the loop from outside, and his lift sends the mod back to work: spend before the lift is of a loop he ended |
| the refusals that park at the second (`refusals_since_loop`) | a park lift; his mod hold's lift | the same |
| the coverage strikes, judge runs and judge spend (`counting_window`) | a release; a sign-off; his mod hold's lift (a release given before the lift no longer stands) | the same; a release and a sign-off as before |
| the malformed and system-fault counts | a release; his mod hold's lift | they are the brief's and the system's failures, so a sign-off does not reset them (as before) |
| a placeholder charge | never counted on the ceiling (`placeholder_charges`), shown apart | it measures nothing: the reservation of a run that left no result |

**What restarts nothing: a redone stage 3 or 4 by itself.** The loop's own rework is a redone stage 3: each refusal
returns the concept to stage 3, and the Designer rewrites the tree. A restart there would hold the strike count at one
and keep the ceiling out of reach. ExplosiveKnockback's nine rounds were nine redos. A criteria fixer's repair also
earns one more look, not a fresh counter (the refusal-contract spec §2). A design that changed while the mod was held
is covered by the hold's lift: the counts restart there.

## LIMITS

- `LOOP_CEILING_FACTOR` (2): danger, a loop that spends and fixes nothing; evidence, ExplosiveKnockback 2026-11-12
  (above). Unchanged.
- `coverage.not_covered` and its caps (control store, `./pipe settings coverage.not_covered`): the same danger and
  evidence. Unchanged.
- Removed: the run budget's cut to what the task has left. It named no danger: the task budget is advisory, and nothing
  stops a run at its budget. Its harm was measured: Cauldron 2026-12-10 opened a run with a budget of 31,667 that could
  not finish its stage.
- Runs that die with no result are braked by `rejection_parked` (the same rejection twice parks for the arbiter) and
  the role's daily chain cap (`./pipe settings role_schedule.roles.chain_max_per_day`), not by the ceiling.

## ACCEPTS (the only inputs this is built for)

- **lift-acts-in-the-control-store.** His hold's lift is the store's act of kind `lift` on scope `mod:<Mod>`, with its
  `ts`, written by `mod_owner_hold.py lift` (his words or the Conductor's lift).
- **a-stage-state-that-names-its-mod.** `stage.json` names its `mod`; the lift is read by that name.
- **a-conductor-act-on-the-item.** A Conductor act is an OWNER-shard event that `conductor_acts.is_conductor_event`
  accepts. His word is an event carrying `ownerSaid` or `byCard`.

## DOES NOT SURVIVE (not handled)

- **an-unreadable-control-store.** No lift is read, so the counts run on from before the hold: the stricter reading.
- **a-hold-set-and-lifted-at-once.** A lift restarts the counts however short the hold was. A lift is his act or the
  Conductor's recorded act (`RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE`), never a program's.
- **a-conductor-design-act-filed-while-parked.** A Conductor act on the item after a park, read at the open that lifts
  that park, is recorded as a release and taken as no design input. A Conductor design decision is filed after the
  lift, or cited by the Designer as `CONDUCTOR:<tsn>`.
- **a-never-closed-run-that-worked.** A run that never closed is a placeholder even when it worked before it died: its
  spend is unknown, so the ceiling does not count it.
- **parks-lifted-before-this-page.** A park lifted by a Conductor act before 2026-12-10 has no `released_by`. Contagion's
  release `1796893606763344883` is cited in its `record.json` since its stage-2 run of 2026-12-10, so it is not
  uncited input either.

## PROMISES (each one is owed a test of the same name)

- **placeholder-charges-are-not-loop-spend.** A charge of kind `unmeasured` for a run whose every result is a rejection
  for `no result.json`, or for a run that never closed, does not count on the loop ceiling. The ceiling's line names
  how many it left out. An unmeasured run that left a result still counts at its reservation, and a loop of 8M of
  counted spend still parks.
- **hold-lift-restarts-the-loop.** After his mod hold's latest lift, the loop's spend and its refusals count only
  charges and rounds from the lift. With no lift, the old count parks as before, and a loop after the lift that spends
  8M parks again.
- **hold-lift-restarts-refusal-strikes.** The coverage stop counts strikes, runs and spend from the later of his mod
  hold's lift, the last release and the last sign-off. A release given before the lift no longer stands, and two
  refusals after the lift stop judging again.
- **conductor-release-is-not-owner-input.** The Conductor's act that lifts a park is recorded on that park as
  `released_by` (`CONDUCTOR:<tsn>`). It is left out of the owner feed, so it reopens no stage, and the history line
  names the Conductor's act, never his word. His own word that lifts a park reopens stage 2 to take it in, and the
  history line names it as his word.
- **run-budget-has-no-cliff.** A run's budget is the run cap (scaled by the mod's model pin), whatever the task has
  spent: a concept just under its cap, a fresh one and one over it get the same run. With no run cap, the run gets the
  task's cap less its reserve.
- **judge-stopped-run-leaves-no-rejection.** A run that the stage-5 coverage judge stopped before any model started is
  dropped through `abort_run`, with the stop named in the history. Nothing is charged, and no rejected result and no
  retry are recorded, for a Claude run and for a Codex run alike. Before this, the close read "no result.json; Codex
  transport failed: no Codex transport result" (Cauldron 2026-12-10). No transport had failed: Codex never started.

Later lists beside this page: `polish.md` and `next_version.md` (none yet).
