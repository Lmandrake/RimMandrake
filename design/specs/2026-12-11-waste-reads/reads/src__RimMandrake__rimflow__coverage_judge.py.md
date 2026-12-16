# Whole waste read: coverage_judge.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 2.
Read all 2,428 lines (149,604 bytes) at origin/main `97aad0fa4324e73944d6557a549a124877622477` on
2026-12-16, after position 1's existing whole-read evidence was checked. Source SHA256:
`1da6678de80b98c96039dbe053c9a2bdae2da2d564085f584057b0a2e5e590cf`.

## Before the read

The stop hook printed no order. `git fetch origin main` succeeded; the source matched origin/main.
The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3631`,
2026-12-08. The later flag at `infrastructure/state/code_review/flags/BENCH.jsonl:572` remains debt;
this historical waste read neither clears the flag nor declares the component CLEAN.
`systemctl --user list-units --state=running 'rm-*'` showed this job and the useful-allowance job
`rm-codex-job-da108906e0ea484a86531c51f3d4491a`; the other job's prompt did not claim this file.
The source's newest commit was `747db742635ad032da1334eb6a943299462a9c7f`. Checks and the complete
source read ran between 00:51 and 00:55 PST. Subsequent work repaired the measured local findings.

## Recurring caller and measured findings

The Designer role's timer reaches `role_launch.py::coverage_pre` and `stage5_judge`, which calls this
module at stage 5. These counts concern an eligible judge launch, not every timer firing. No model was launched
for the measurements.

- **Repeated entry parsing, wasteful, fixed.** `delta_plan` rendered `entries` once for returned entries
  and once again for their hashes: two reads of each of six inputs, 12 reads per plan. `_judge` separately
  rendered the same entries for hashes and stored texts: two more renderings, reduced to one. Hashing and text
  formatting now receive the same local dictionary; no cache or retained state was added. The dictionary is
  released before the judge runs. `t_delta_plan_reads_each_input_once` failed with 12 reads, then passed with 6;
  `t_judge_shares_entry_renderings` failed with 2 renderings, then passed with 1 while still signing unchanged inputs.
- **Repeated final freshness reads, wasteful, fixed.** After detecting changed inputs on a covered answer,
  `_judge` called `fresh_key` inside the loop over its five hashed files, although one observation answers the
  whole question. The final check and its moved-file list now share one reading. The scripted changed-sheet case
  took 8 freshness readings before and 3 after: the start, answer-time movement check and final signing check.
  Both versions refuse the signature with exactly `the sheet.md changed while the judge read it: not signed`.
  `t_changed_covered_inputs_are_read_once` failed with 8, then passed with 3.

The new promises and their test mapping are in `design/specs/2026-12-16-coverage-waste/boundary.md`.
The pipeline did not find these repeated reads; the ordered whole-file audit did.

## Preserved results and scope

The recorded LeaningScrub, FeverWood and ExplosiveKnockback inputs produced equal complete delta-plan
objects, equal hashes and equal rendered texts before and after; their plan reads fell from 12 to 6.
The unchanged-input signing case, changed-input refusal and existing coverage delta, signing and
Designer gate tests passed. The three new count checks were run against the old module loaded from
the recorded git revision; all three failed on the old implementation and passed on the repair.

Commands: `python3 src/RimMandrake/rimflow/selftest_coverage_judge.py`,
`python3 src/RimMandrake/rimflow/selftest_coverage_delta.py`,
`python3 src/RimMandrake/rimflow/selftest_judge_gates_designer_close.py`.
The acceptance probe is in this job's run folder; the job result names its absolute path.

## Other categories and unknowns

No additional dead-code, duplicate-decider or retired-requirement finding met the method's evidence bar.
Coverage rounds append to stage.json and are read whole, but the audit did not measure daily additions or show
that required history can be removed. Daily growth and retained bytes: NOT READ; a live-store size and cadence
measurement is still needed before calling that archive waste. Legacy budget records have reachable readers
in `rounds`, so their age alone does not prove dead code. No daily savings or elapsed-time improvement is claimed.
Model judgment quality and a real Designer launch were not exercised.

The two measured findings are also recorded in the adjacent JSON file as `code_review` refusal records.
