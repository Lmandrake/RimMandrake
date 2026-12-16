# Whole waste read: conductor_closeout.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 101.
Read all 360 lines (16,553 bytes) at origin/main `2d54144179189bd8e8303ce381236812f6ef54a3` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w6. Source SHA256 before the fix:
`92084dd7c20edd876bcb815da21da1964b05d994fb1830a703e4c0af75f95f6f`; after (363 lines):
`3a71ee606f390bcb3b764ec7cc04257161f0d117883731e9bf54545afde72989`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1224`,
dated 2026-11-30 (queue `old_read` at 2026-12-03T05:49:38Z). No reads/ report and no clean record dated
after 2026-12-11 covered the file, and the file had no flag. The read was owed.

## Recurring callers

- Queue timer chain (static): `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
  → `cli.py` → `seat_restart.py` → this module. Enabled timers were not measured (no systemd on this Mac).
- `seat_restart.py::closeout_check` (the Conductor's goodbye request, `seat_restart.py request`) calls
  `evaluate`, `blind_gap`, `still_open`, `merge_gaps` and `report`.
- `seat_restart.py::_wake_gaps` (each wake after a partial or unmeasured close-out) calls `still_open`.
- The `check` and `dismiss` CLI, run by hand by the Conductor window.

So the hot path runs once per Conductor goodbye and once per wake, not once per timer tick.

## Measured findings

- **Full fuzzy comparison for quotes that cannot match, wasteful, fixed.** `covered` ran
  `difflib.SequenceMatcher.ratio()` for every sentence and every ledger quote of four or more words that
  passed the cheaper tests. The ledger now holds 4,544 `ownerSaid` quotes on 20 shards (63 MB). A cProfile
  of `check` on the largest 18-message RimMandrake transcript on this machine (6.6 MB) showed 680,865
  `covered` calls and 355,824 `ratio()` calls, with 13.1 s of the profiled 13.1 s spent in `matches`.
  `real_quick_ratio()` and `quick_ratio()` are upper bounds of `ratio()`, so a quote that fails either
  cannot reach `FUZZY_RATIO`. `covered` now tries both bounds first. On 1,785,600 sampled
  sentence/quote pairs from the live ledger, the old and new tests agreed on every pair. Full `ratio()` calls
  per `evaluate`: 32,522 → 0, 355,824 → 0 and 131 → 0 on the three largest transcripts. Best-of-3 wall
  time: 0.45 s → 0.39 s, 3.52 s → 2.35 s and 0.18 s → 0.18 s. On the six largest transcripts the full
  `evaluate` result was byte-identical between old and new (sorted JSON).
  `t_a_far_quote_skips_the_full_word_comparison` failed on the old code (2 full ratios) and passed
  on the new code (1).

## Listed, not fixed

- **Two whole-ledger reads per goodbye, listed.** `closeout_check` calls `evaluate` and then `still_open`,
  and each calls `ledger_quotes`, which parses all 20 shards. A measured read takes 0.17–0.20 s, so the
  goodbye pays one extra parse (~0.2 s). Removing it means a change to the call shape in
  `seat_restart.py` (pass the quotes in), outside this file's read. The cost is small and the path is not a loop.
- **The scan is O(messages × live quotes × sentences), listed.** After the fix the remaining cost is the
  quick-ratio and negation work per pair (2.35 s for 18 messages). An index by word would cut it further but
  would change the matching code. The method does not ask for that change here.

## Other categories

No dead code, duplicate decider or retired requirement met the evidence bar. The module defers
to `seat_restart` for the reading of his input, and to `cli._norm_said`/`ASSENT_ONLY` for bare assent.
`closeout_dismissed.jsonl` only grows (one line per dismissed key). Its size and growth rate on the live
seat: COULD NOT LOOK (the Conductor's seat log is on the Windows/WSL seat, not this Mac).

## Tests

`python3 src/RimMandrake/rimflow/selftest_conductor_closeout.py`. Before the change, with no control store,
it failed at its first case: `seat_restart._schedule()` raised ScheduleUnreadable (no `control.db`). That
is the environment, not the code. With `RM_CONTROL_DB` pointed at a control store restored from
`infrastructure/state/control/acts.jsonl`, the old code gave 63 ok and 0 FAIL. The new code gives 65 ok and 0 FAIL.
`selftest_conductor_authority.py` and `selftest_human_input_readers_queued.py` passed after the change.

## NOT READ

The live Conductor seat's goodbye and wake were not exercised. Real transcripts were read only from
`~/.claude/projects/-Users-mandrake-dev-RimMandrake/` on this Mac. Timer enablement was not measured.
