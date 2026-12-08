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

## Premature migration incident and compatibility repair

The original live alias cleanup ran before the matching reader code was published. Four dispatcher ticks then failed
on missing settings until the Conductor restored the rows at act `ct_000835`. That migration timing was a fault of
this run. The first safety repair refused deletion of a row that `origin/main` still required, with a red-first
work-clone regression. That repair did not protect the deployed dispatch checkout, which still ran older code.

After the first safety repair reached `origin/main`, act `ct_000837` retired the three physical alias rows from exact
published commit `1b39ac6456c2f317bdf9375cc19b53eea2cfbef0`. Initial service properties reported success while a tick
was still running. A later reading found `rm-list-dispatch.service` failed with `SettingMissing` for the old seconds
key. The deployed dispatch checkout at `fbe422cfcaa21249bdfd236c5dc0bac745c72219` had no alias map.

Act `ct_000838` restored the three compatibility rows without changing the canonical owner-away value. The final
repair keeps those rows as derived mirrors. Canonical writes refresh mirror values in the same transaction, including
the minutes-to-seconds projection. Alias writes change the canonical value. No deletion depends on publication or on
the lifetime of a deployed reader. The work-clone regression verifies that old readers keep their physical rows.

The structured live readings and both cleanup outcomes are in
`/home/mandrake/rm/runs/conductor_jobs/529480cac1b146f8a1a44fb7bd6ba9c2/settings_retirement_evidence.json`.
The evidence distinguishes published code, deployed code, transient service properties, and a completed tick.


## Journal replay after compatibility restoration

A read-only export of all 839 production control acts failed an isolated restore at `ct_000835`.
The restoration act had an empty before map and restored only the three derived compatibility rows. The earlier
unrecorded deletion side effect left those rows present during replay. A separate regression also showed that a
canonical-only journal write restored the canonical value but left physical mirrors at the old value.

The repaired replay accepts an empty or null before map only for alias-only restoration whose values exactly equal
the current canonical row and its unit conversions. Ordinary before-value mismatches still refuse. Replay finishes
all historical comparisons before materializing current mirror values and their latest relevant metadata.
The two regressions were red before the repair and green after; wrong ordinary before values, wrong derived values
and non-null alias before mismatches still refuse.

The same 839-act production export then restored into a temporary store. The canonical row and all three physical
mirrors matched the production store in value, revision and act id. The canonical row referred to `ct_000837` and
its value remained unchanged; the restored physical mirrors retained their later `ct_000838` restoration metadata.
The structured comparison is in the same `settings_retirement_evidence.json` cited above.


## Published mirror write and final production replay

Published commit `5891d6cc9a2fed8f634f161650eb62aa3f3330ce` supplied the mirror and replay repair.
An audited canonical write at `ct_000840` preserved the owner-away value at 20 minutes and refreshed all three
physical compatibility rows in the same transaction: 20 minutes, 20 minutes and 1200 seconds. The canonical row
and each physical mirror carried revision 840 and act `ct_000840`; public alias reads returned the same projections.

A separate process imported the actual deployed dispatch checkout at
`5d5b026cf0c474553a36b301c84ca5ab387a7566`. That checkout had no alias mapping; its
`dispatcher.load_schedule()` still read the physical seconds row as 1200. A fresh read-only export of all 840
production acts restored into a temporary store and matched the live canonical row and three physical mirrors
in value, revision and act id. Changing an ordinary canonical before value in that export caused restore to refuse.

No services were launched for this proof. The naturally completed list tick reported success with exit status 0
and exit time `Tue Dec 8 12:22:22 PST`; quiet-scan and red-dispatch also reported completed success.
Maturation-dispatch was still starting when read, so this record does not claim its completion. The final write,
deployed-reader reading, complete replay comparison and service properties are under `final_mirror_solution`
in the absolute evidence file cited above. This completes the correction to the earlier transient success reading.
