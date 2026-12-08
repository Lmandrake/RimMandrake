# Steering-number migration evidence

The inventory and decisions are in `design/specs/2026-12-08-steering-numbers/inventory.md`.
The tested contract is `design/specs/2026-12-08-steering-numbers/boundary.md`.

## Acceptance

Command: `python3 src/RimMandrake/Utils/run_selftests.py --only selftest_steering_numbers`.

RED on the original published tree `7aafd8ce1793d28f4941058f912acc4739c372f8`.
The new checker read that commit's original role pages and source files in a temporary tree.
`RM_STEERING_CHECK_ROOT` selected that tree; the same acceptance command exited 1.
The diagnostics named the original numeric instructions, `RESUME_WHOLE_MAX_TOKENS`,
`CHECKPOINT_RESUME_MAX_TOKENS`, and `modledger.json:holder_context_ceiling_tokens`.
The temporary tree was removed after the reading.

GREEN on the changed tree. The acceptance command runs the per-setting behaviour cases as well as the prose check.
Each moved setting is changed in an isolated control store. The next real decision or launch input reads the change,
without a publication or Python-module reload. Context tests exercise ordinary, checkpoint, bundle and holder branches.
Judge tests exercise valid refusals, system faults, malformed records, room repair and context escape.
Retry tests exercise provider hand-off, full-build failure, calibration, repair launches and in-game launch arguments.
Queue tests exercise ordering, estimates, dry retries, retirement and the filler cap, including pause before store access.

Planted old fixed readings fail the judge cases; the actual code passes. A missing launcher pointer fails the brief
case; the actual detached, role and whole-job launch messages pass. Written-out counts and unrelated technical values
are positive and negative controls for the prose check.

## Related checks

The changed clients' existing context, holder, judge, refusal, lane, router, role, bridge and queue tests pass.
The queue replay's quick run with two workers passed 22 cases and caught all five planted faults.
The real disk-pass harness passes below, at and past its separate alarm line. The control-store snapshot harness uses
its own fixture store; the queue sweep supplies the filler-cap fixture before its simulated stale-copy interval.
The named boundary and input-declaration checks pass.

## Live readings

The six named migration steps wrote acts `ct_000827` through `ct_000832` on Archmagi.
The migration seeded 52 operational settings with the previous live values.
Act `ct_000833` preserved the owner-away duration and removed the old independent unit-alias rows.
At 2026-12-08 10:54 AM PST, `./pipe settings context.holder_max_tokens` read the imported holder line,
and `./pipe settings ticket_lane.gemini_max_live` read the imported capacity.
`./pipe settings slot_allocator.presence.bench_min` points to the canonical `slot_allocator.presence.afk_min`.
`python3 src/RimMandrake/rimflow/steering_numbers.py` prints `PASS brief_numbers_have_one_home`.

The protected guiding-document switch remains off as the ticket requires. No game or provider job was launched to
claim a setting's production effect. Temporary-store decisions and the live settings readings are separate evidence.
The next ordinary production run is not claimed as observed in this record.

## Final caller and review corrections

The version-total blind-round count and automatic attempts within a visit are distinct policies.
The final migration adds `mod_pipeline.blind_cycles_per_version` at act `ct_000836`, preserving its previous value.
The store now owns 53 moved numbers. A regression sets the visit allowance to zero and changes the version allowance;
version routing and its census follow the version setting, and the per-mod override remains effective.

The fresh reader repaired a generated coverage prompt that retained a fixed refusal count, isolated a selftest from
its caller's settings store, and added the missing continuation and migration cases. The numeric guard also gained
a regression for the former refusal instruction. Split publication of a reader's fix and its matching flag is now
accepted only with the supplied read base and evidence of changed code; stale flags and unchanged code still fail.

## Premature migration incident and repair

The original live alias cleanup ran before the matching reader code was published. Four dispatcher ticks then failed
on missing settings until the Conductor restored the rows at act `ct_000835`. That migration timing was a fault of
this run. The safety repair at `148bac27f4fc664578e0c01445ffd48875444435` refuses deletion of a physical row that
`origin/main` still requires. The regression uses an isolated store and real work-clone git history, reads red before
the repair, and reads green after. The same fixture advances published readers to the alias map and proves that
cleanup then succeeds. An unreadable published declaration refuses cleanup without changing the store.

`python3 src/RimMandrake/Utils/run_selftests.py --only selftest_control_settings selftest_steering_rest` passed both
suites after the repair. The full control-settings suite completed in the run, beyond the publish door's time budget.

After the safety repair reached `origin/main`, act `ct_000837` retired the three physical alias rows. Cleanup ran
from exact published commit `1b39ac6456c2f317bdf9375cc19b53eea2cfbef0`. The canonical owner-away value stayed unchanged;
the three public aliases still resolved their units. All four affected dispatcher services reported `Result=success`.
No dispatcher service was launched for this reading. The structured reading is
`/home/mandrake/rm/runs/conductor_jobs/529480cac1b146f8a1a44fb7bd6ba9c2/settings_retirement_evidence.json`.
