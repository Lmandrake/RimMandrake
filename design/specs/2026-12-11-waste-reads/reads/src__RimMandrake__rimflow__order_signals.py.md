# Whole waste read: order_signals.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 74.
Read all 490 lines (22,975 bytes) at origin/main `75930e9125315136130282ffc2e6a600689c3046` on
2026-12-16 by detached waste worker w8 on the Work Desktop (macOS). Source SHA256:
`f5dd7f928838fac8aaeece5c879de5fa72e7ebba5896eef97ddfa8da8940e973`.

## Before the read

The source matched origin/main. Its newest commit was `6e062766ec827f2254422c0bc28132752ef9ce1d`.
The only review record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:71` (clean, 2026-11-30),
and its sha256 equals the current source: the file has not changed since that review. No flag names the file.
No reads/ report and no clean record after 2026-12-11 covered it.

## Callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
→ `cli.py` → this module; `detached_helper.py` runs `cli.py note` and `direct close`, which do not call
this module. The recurring callers that do call this module are:

- `cli.py` `file` with no order (`_order_suspected` → `at_filing`), `file-set` (`plan_problems`, `order_line`)
  and `block`/`wait` (`order_line`): once per filing act, at human or run pace.
- `stop_hold.py` → `unordered_sets`: once at each run's end, when the run unit is in the ledger.
- `work_router.py::ticket_order` → `prose_text`: one prose file read for each routed ticket.

The `replay` subcommand has no caller in code, timers or scripts other than its selftest; it is a manual
measurement command.

## Measured cost (ledger of 118,942 events, 975 open of 13,484 items, this clone)

- `unordered_sets` over the whole ledger: 0.016 s per call (10 calls in 0.159 s).
- `run_siblings`: 0.006 s. `open_tickets` (975 prose reads), taken by `at_filing` only when the new check
  reads a missing path: 0.150 s.
- Manual `replay --days 14`: 36.1 s for 1,343 filings. `_git_missing` took 6.1 s of this (337 `git rev-list`
  calls, one for each distinct filing timestamp, for 473 asks). Profiling the fold with git excluded gave
  7.3 s; `observe` builds the open list for each filing by scanning all items (16.9 M `Item.open` calls).

## Findings

- **No significant finding.** No measured waste on a timer, landing, launch or loop path: the per-filing and
  per-run-end costs above are fractions of a second, and each runs once for each act.
- **Polish, listed:** in `_git_missing`, one `git rev-list --before` for each distinct timestamp (337 subprocesses,
  6.1 s), and in `observe`, a scan of all items for each filing. These costs are on the manual replay only.
  One `git log --format=%H %ct` pass, and an open set kept during the fold, would cut both. The replay is not
  on any recurring path, so the change is not worth the touch (Test 1).
- **Dead code, duplicate decider, unbounded growth, retired requirement:** none found. `CONTROL_STORE`
  names the three tickets of the 2026-11-30 failure; `table_text` reports them by design. The module keeps no
  stored state: it writes no file and caches only within one `replay` call.

## Tests

Before and after (no code changed): `python3 src/RimMandrake/rimflow/selftest_order_signals.py` gave 6 of 6
passed, and `python3 src/RimMandrake/rimflow/selftest_file_order.py` gave 9 of 9 passed.

## NOT READ

The callers' own bodies (`cli.py`, `stop_hold.py`, `work_router.py`) beyond the call sites. Enabled timers and
live call frequency on the Linux hosts: COULD NOT LOOK from macOS (no systemd here). Filing-rate per day was
not measured, so no daily total is claimed. The timings were taken on this Mac, not on the hosts that run the timers.
