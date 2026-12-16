# Whole waste read: account_end.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 92.
Read all 360 lines (17,960 bytes) at origin/main `7ad676f7b83a28b0914174f30e1a62355d892909` on
2026-12-16, 08:00–08:25 PST, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256 before:
`7ca1a906111d660ebf759e384f43d6f15576b24e56a1f6becccce8f3c1c8b064`; after the fix:
`3ddec26f7e8a51b344551a93016b0fa44002e754ad6f9cf5f1d6fca58aff92f0`.

## Before the read

The queue's older review is `infrastructure/state/code_review/BENCH.jsonl:5596` (clean, 2026-11-28). A later
flag, `infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:29` (2026-12-03, the `minutes_to` None
guard and the `burn` COULD NOT LOOK exit), remains debt. Both of its repairs are present in the source that was read.
No clean record and no `reads/` report dated after 2026-12-11 covered this file.

## Recurring callers

- `account-plan.timer` (`OnCalendar=*:0/5`) → `account_plan.tick` → `account_actuator.check`. Each pass calls
  `burn_now` → `default_burn` → `AE.read_burn` once, and once more after a poll. Near an account's end, the pass
  repeats every `REPEAT_S` = 60 s (up to 4 repeats a beat). The pass calls the text functions, `Orders` and
  `ledger_events` only on the warn, save or emergency step.
- The queue's static chain also goes through `rm-clone-return.timer` → `detached_helper.py` → `account_plan.py`.
- `account_end.py burn` is a manual command that no timer runs.

## Measured findings

- **Dead function `target_line`, dead, fixed.** `grep -rn target_line` over the whole repo (code, design, skills)
  found 0 callers, 0 tests and 0 mutants. The only trace in prose is the separate `entry_margin_pct` limit in
  `design/specs/2026-11-24-account-plan-one-file/boundary.md:356`, which `account_plan` enforces itself. The function
  was removed.
- **Stale-burn dictionary written three times, two deciders of one shape, polish on a changed file, fixed.**
  `read_burn` and `burn_of` each spelled out the literal that `stale_burn` returns. Both now call `stale_burn`.
  Every key and value is the same as before.
- **`read_burn` tail read on the timer path, measured, not waste.** A synthetic series of 9,000 records was built,
  shaped as `RECORD_KEYS` with 3 accounts at a 5-min poll. Each record took 453 bytes. The 400,000-byte tail
  holds 883 lines, about 24.5 h of readings. The burn window needs 45 min. One `read_burn` took 2.18 ms (mean of
  50 calls). At most about 6 calls in a 5-min beat cost about 13 ms. This is not significant, and the tail is
  bounded. No change was made, because a smaller tail changes what the check reads, which is not small.
  Note: the comment on line 22 says "about 800 lines, over two days". The real `rm-account-usage.timer` polls every
  15 min, not every 5 min, so the 5-min synthetic case undercounts the covered time. The comment was left as is,
  because the live poll cadence and account count were not measured on this machine.
- **`Orders.saved` 300,000-byte ledger-shard tail per ordered run, listed, not measured.** This runs only on the
  save/switch step, once per ordered unit, so it is not on every beat. The live shard sizes are on Archmagi
  (`/mnt/d`), and macOS has no `/mnt/d`: COULD NOT LOOK.
- **`ledger_events` re-loads `testq/ingest.py` through `importlib` on each call, listed.** The call happens only on
  an account-end step (a few times per account week), so it is not significant.

## Tests before and after

- `python3 src/RimMandrake/Utils/selftest_account_end.py`: PASS before and after, with 162 `ok` lines each time.
- `python3 src/RimMandrake/Utils/selftest_account_actuator_drain.py` and `selftest_account_plan_sweep.py`: exit 0
  after the change.
- `python3 src/RimMandrake/Utils/account_end_mutants.py`: 49 of 50 caught before the anchor fix, control green.
  The one MISSED mutant was pre-existing and has nothing to do with the `account_end.py` edit.
  `an-order-spends-no-trial-and-blocks-nothing` in `control.py` read "anchor found 0 times", because
  `control.py:3474` now wraps the `VALUES` tuple onto the INSERT line. The anchor was moved to the tuple's
  current last line (one match): 50 of 50 caught after, control green. The removed `target_line` had no
  mutant and no test. No new test was written, because a removal of a function with zero callers has no
  behaviour to pin, and the existing 162 checks cover the `stale_burn` shape that both edited returns now use.

## NOT READ

- The live `series.jsonl` and its real size, poll cadence and account count: these live on Archmagi `/mnt/d`.
  On macOS the read was COULD NOT LOOK. The tail measurement above is synthetic.
- The live ledger shard sizes for `Orders.saved`: COULD NOT LOOK.
- `account_actuator.py`, `control.py` and `handoff_record.py` were read only at the call sites named above.
  Their own waste reads are separate queue entries.
- No timer, account switch or live order was run.
