# Waste and rot: `src/RimMandrake/rimflow/red_dispatch.py`

Queue position 26, read whole: all 952 original lines in 1–320 / 321–640 / 641–952.
Source commit `1ce422b069012c540cd3cae140c122d8d450f1e9`, SHA-256
`e9380b3eeed55241528c0f2392acd5e8b54f50eb89192e35f9e316822bd28a7d`.
Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`.

## Preflight

2026-12-16 01:45:30 PST: hook silent, origin fetched at `33eeffcd1d24c4634078d43c8cd9f137f42be567`;
source matched origin/main. Exact source review records and current read reports showed no newer whole/clean
completion. BENCH flag 137 retained. Only this ticket service and door-refresh timer ran. Parent owned position 25
and earlier publications/readers; this job's position 24 report was the only dirty path at preflight. No other ticket
worker owned this source. No queue, ledger or review-status write occurred.

## Measured local Problem and repair

The documented recurring red-dispatch timer enters `tick -> gather`. When open alarm IDs exist, gather calls
`detached_runs`, which enumerates DH.all_records, and then `mod_runs`, which enumerates the same folder again.
Both calls default to shared=False; red-dispatch does not establish a maturation read-cache or tick scope.
DH's optional shared snapshot therefore does not make these two calls one read. The two selectors write no run
record between them. Permission, bundle and execution-time switch rechecks remain separate fresh decisions.

A read-only production DH.all_records(create=False) snapshot of
`/mnt/d/ClaudeWork/rimmandrake/dispatcher/detached` returned 928 records, zero malformed names, in 3.7088 seconds.
The directory had 2,077 .json entries totaling 10,894,723 bytes, including sidecars; those bytes are NOT claimed as
all parsed run-record bytes. Source tracing gives two full scans / up to 1,856 record-reader calls for that fixed
928-record input. No real red-dispatch tick, live-status/classifier probe, model or launch was run. One scan's
uncontrolled wall time is not a measured before/after tick saving or a daily cost.

The local repair adds an optional records input to detached_runs and gathers one list for both selectors. The
standalone helpers keep their fresh defaults. Gather collects the same unreadable names and keeps the original
blind mod reading and cause; it creates no persistent cache or index. Next gather reads again.

Saved fixture `src/RimMandrake/rimflow/fixtures/red_dispatch_gather_records.json` projects selector/classifier fields
from three actual current detached records; source file hashes are recorded. Its alarms, ledger items, statuses,
stop/system readings and external readers are isolated test inputs, not claimed as an actual current tick.
The original gather's facts digest is `c8fcb66a3ea51629535355c7452056fdb60a116f8ba480b2b7760a937fe943a4`.
The new test preserved that digest while going red for two scans. After the repair it observes at most one scan,
the same digest, and a subsequent gather freshly reporting a torn record. Existing bundle gather tests were
updated for the optional inputs and explicitly replace DH.all_records with an empty reader to avoid live store reads.

## Tests and outcome

- Focused `t_gather_reads_run_records_once`, with FAILS propagated to process exit: original code exit 1 (two scans),
  repaired code exit 0 (three assertions pass).
- `python3 src/RimMandrake/rimflow/selftest_red_dispatch_build_live.py`: GREEN, zero failures, including the existing
  older-decisions subprocess test and all launch/rerun/hold/bundle promises. An initial run exposed old fixture
  lambda signatures; repaired the isolated fixtures and reran to green.
- `python3 src/RimMandrake/Utils/boundary_check.py design/specs/2026-11-28-red-dispatch-rerun-and-live-build/boundary.md
  --tests src/RimMandrake/rimflow/selftest_red_dispatch_build_live.py`: 22/22 covered.

Read the red-dispatch rerun/live-build boundary, relevant existing tests, DH's record cache and classifier/caller
context. Attempts and clear history serve explicit owner-authorized retry accounting. ticks.jsonl is appended but
this source does not read it whole; no growth Problem asserted without a whole reader and measured growth.
Retired Relentless routing is not executed here: live launching delegates current permission to detached_helper.
No other significant waste/rot finding established. Fleet timings, cold-drive cost, daily calls and CPU totals are
COULD NOT LOOK. Published as `4b48d6d699c552c3df4c742703c1c72f2316d1c8`; the required reader returned a sealed TEST GAP decision. Existing flag 137 is untouched.

## Finding and refusal evidence

```json
{
  "id": "red-gather-double-record-scan",
  "class": "problem",
  "reason": "wasteful",
  "page_entry": "rm-red-dispatch timer -> tick -> gather -> detached_runs and mod_runs",
  "why": "One gather executes two default shared=False detached-record scans; a current read-only store scan yielded 928 records in 3.709 seconds, while the recorded facts fixture requires the same digest with at most one scan.",
  "fix": "4b48d6d699c552c3df4c742703c1c72f2316d1c8; selftest_red_dispatch_build_live.py::t_gather_reads_run_records_once RED then GREEN"
}
```

```json
{
  "family": "code_review",
  "evidence": "src/RimMandrake/rimflow/red_dispatch.py:gather; Waste and rot: same whole store read twice in one recurring gather",
  "observed": "Two DH.all_records scans for one set of run facts, despite neither selector writing the record store.",
  "would_pass": "One scan shared by both selectors, identical recorded facts, next gather fresh, torn record blind.",
  "smallest_fix": "Refuse no new input; pass the one locally read list to the two existing selectors; keep standalone readers fresh."
}
```

Publication: `4b48d6d699c552c3df4c742703c1c72f2316d1c8`; required fresh reader invoked. Historical source flags remain debt.

The Gemini reader sealed decision `99ae9c2d5c684db797dd8ac5eb3556ed` for the test file. Its repair commit
`e5aed84bb5759f207b1cc54142a412943644aa59` conflicted with upstream `bfac6dba95`, which independently added
live mod-ownership coverage. The parent preserved that upstream case and added the reader's lazy torn-record
generator plus item-id/COP classification cases. The integrated full suite prints GREEN (0 fail). The original
reader repair did not acquire a completion receipt; this is recorded rather than inventing a seal.
