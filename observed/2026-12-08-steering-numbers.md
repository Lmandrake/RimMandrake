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
