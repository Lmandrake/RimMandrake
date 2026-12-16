# Whole waste read: close_check.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 112.
Read all 310 lines (13,802 bytes) at origin/main `790b304424d20da19e604db0df4dd191adeb7012` on
2026-12-16 08:30 PST, by detached waste worker w8 on the Work Desktop (macOS). Source SHA256:
`4f9d53787299717b280d4787c3c8a14068057155051779470dc310565b9d32f7`.

## Before the read

No reads/ report covered this file. The newest clean record was
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1439` (2026-12-06), before the rule date, so the read was owed.
The file is not flagged. Its newest commit was `76e3385a3f` (window start held back after a failed reopen).

## Recurring caller

`src/RimMandrake/Utils/systemd/rm-close-check.timer` (daily 06:20) runs `rm-close-check.service`, whose second
`ExecStart` is `close_check.py run --apply`. One run per day. No program calls `fresh`: a whole-repo grep for `close_check.py fresh` finds only the boundary page
(`design/specs/2026-11-23-close-check/boundary.md:13`) and this file. `ops_clocks.json:37` watches the timer, not `fresh`.
No other importer: `direct_line.py:26` cites `SOURCE_EXTS` in a comment only.

## Measured findings

Measured on this clone against the live ledger (119,013 events) and git (89,140 commits), with a 4-day window
(one day plus `OVERLAP_S` of 3 days), calling the module's own functions; no reopen was run:

| step | wall time |
|---|---|
| `_events` (one ledger read) | 0.7 s |
| `_states` (replay 1) | 0.8 s |
| `_unearned` → `close_audit.dones` (replay 2) | 0.8 s |
| `Commits()` (`git rev-list`, one call) | 0.3 s |
| `check` (495 closes, 410 code; one batched `git log --stdin`; 3 `item_files` greps, 1.8 s of the 3.3 s) | 3.3 s |

- **Two replays of the whole ledger in one run, wasteful, listed (polish by size).** `_states` replays the ledger
  for item states, and `close_audit.dones` replays it again with an observer. Count: 2 whole replays per run,
  0.8 s of duplicate work once a day. The service comment already names "two ledger replays". The fix would make
  `close_audit.dones` return or accept the replayed world, a change in `close_audit.py`, outside this file, whose
  `dones` rows also feed `selftest_close_gate.py`. 0.8 s/day does not earn that touch (Test 1).
- **Per-item `git log --grep` in `item_files`, wasteful only in shape, polish.** One `git log --grep <id>` per code
  close that names a source file the close commit does not touch. Count measured: 3 calls in the 4-day window,
  1.8 s together. The calls are already short-circuited behind the cheaper set test; batching them into one
  `git log` with several `--grep` would need per-commit message parsing to attribute paths to items. Not worth the touch.

## Other categories

- Growth with no bound: none. The reading is rewritten whole (atomic `os.replace`), not appended; the window
  is bounded by `OVERLAP_S` plus one day except after a failed reopen, by design.
- Dead code: none by the method's rule. `fresh` has no program caller, but its boundary page documents it as a
  command with a promise (`fresh-says-stale-missing-and-unreadable-apart`) and tests, so a document reaches it.
  Every helper is reached from `cmd_run`.
- Two deciders of one fact: `_unearned` counts "earned" through `close_audit`'s rule instead of recomputing it;
  `_states` uses `model.replay`. No second decider found.
- Stale requirement: `START` (2026-11-01, Auditor era) is still the fallback window start for the first run and
  after an unreadable `since`; reachable, not stale. `READING` names a `/mnt/d` WSL path; the service runs in WSL,
  so it is live, and the env var overrides it.

## Tests

`python3 src/RimMandrake/rimflow/selftest_close_check.py`: ALL PASS before (4.9 s). No code changed, so no after run.

## NOT READ

The service's first `ExecStart` (`handoff_record.py assess --apply`) is a different file. The live WSL run's own
wall time and the reading file's size on D: are COULD NOT LOOK from this Mac (no `/mnt/d`, no systemd). The
timer's enabled state was not measured. `close_audit.py` and `model.py` were read only where this file calls them.
