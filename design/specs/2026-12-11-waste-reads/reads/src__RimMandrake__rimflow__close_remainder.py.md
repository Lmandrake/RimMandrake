# Whole waste read: close_remainder.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 136.
Read all 197 lines (9,668 bytes) at origin/main `b1f9317d0b96a635a6371d1e23622a440953e504` on
2026-12-16, by detached waste worker w11 on the Work Desktop (macOS). Source SHA256 before the fix:
`dcb81bd98bc7a04d4a14bf0f0303c07021280268d319875dd9d0c4edf963c92e`. That hash is the same as the one in the newest clean record,
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:287` (2026-12-01). The newest change to the source was `fa38ec28d7`.

## Before the read

The source matched origin/main. No reads/ report and no clean record after 2026-12-11 covered the file, so the read was still owed.
The file is pure: it does no ledger write, starts no subprocess and calls no model.

## Recurring callers

- `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` (static chain from queue.json).
  `detached_helper.READ_ITEM` runs on each detached run's finish and calls `last_start`, `linked`, `name` and `holds`.
  `file_remainder` calls `declared`, `ids` and `title`.
- `cli.py close` (`_remainder_gate`, `_note_older_than_work`, `_file_remainder`) runs on each landing close and calls
  `last_note_event`, `named`, `untested`, `owed`, `linked`, `name`, `repair`, `work_commits`, `stale` and `to_file`.

## Measured findings

- **Dead code, fixed.** `last_note(evs, iid)` (lines 89-95) had no call site. A search of `src`, `infrastructure/agents`,
  `skills` and `design` for `last_note` found only the definition. The other hits were the unrelated private
  `testpilot_route._last_note` and `last_note_event`. Also, `last_note` was a second decider of the fact that
  `last_note_event` decides: it returned the same note's text by a copied loop. The fix deleted the function
  (9 lines; the file is now 188 lines). No test referred to it.
- **Wasteful work on the finish path: measured, not significant.** The ledger here has 119,048 events and 13,486 items.
  In `READ_ITEM`, the close_remainder part took 0.0139 s per finish (mean of 20 repeats). That part is one `last_start`
  scan (0.0056 s), `linked`, `name` and one `holds` pass over every item. The ledger read before it took 0.44 s, and the
  replay took 1.53 s. The scan of the event list is 1% of the ledger work that the run already does, so there is
  nothing to fix. `_remainder_gate` calls `last_start` up to twice per close (`last_note_event`, then `linked` only when
  parts are named): two scans of about 0.006 s each on a hand or run close. This is polish.

## Tests

`python3 src/RimMandrake/rimflow/selftest_close_remainder.py`: PASS before the fix (0 failed, 47 s wall)
and PASS after it (0 failed). `import detached_helper` succeeded after the fix. A deletion of dead code needs no new
count test (code_review.md §Waste and rot: the existing tests stay green and the search shows no reference left).

## Other categories and unknowns

No growth with no bound: the module writes nothing. No stale requirement was found: every regex and every
function serves the page `design/specs/2026-11-24-close-files-its-remainder/boundary.md` or a named misfire item.
The quality of the remainder regex (false positives and false negatives on real reports) is a correctness question, NOT READ.
The timer's enabled state and its real firing rate on SteveDesktop were not measured: COULD NOT LOOK from this Mac (no systemd).
