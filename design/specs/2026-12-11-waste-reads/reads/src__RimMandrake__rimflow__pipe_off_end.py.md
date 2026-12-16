# Whole waste read: pipe_off_end.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 107. Detached waste worker w11
on the Work Desktop (macOS), under the owner's card answer of 2026-12-16 ("load the machine up! Let's see how much
we can do"). Read all 328 lines (15,010 bytes) at origin/main `6f16b51568f9e709d66fec0795db9f530305519e` on
2026-12-16, 08:10–08:30 PST. Source SHA256 before the fix:
`baae6f2510c68bb3c17898ece09f208fefbb157168c510e0154e6ede41ae4bab`; the newest source commit was
`3d0e6d1bbe80ac78ac1cef953cdd10647161035f`.

## Before the read

The newest clean record for this file was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:306`
(2026-12-01). The flag of 2026-12-04 in `infrastructure/state/code_review/flags/BENCH.jsonl` stays as debt;
this read neither clears the flag nor declares the component CLEAN. The later clean records of 2026-12-11 and
2026-12-15 are for `selftest_pipe_off_end.py`, not for this file, so the read was still owed. No reads/ report covered it.

## Recurring callers

- `rm-maturation-dispatch.timer` (`OnUnitActiveSec=60s`) → `maturation_dispatch._tick` → `safe_sweep(True, now)`
  on every applied tick. This is the hot path.
- `idle_assets_check.read_sources` → `prime_git_times`, `check` (readiness and end_check readers), `_end_of`.
- `list_dispatch.readiness_texts` → `prime_git_times`, `newest_readiness`.
- `maturation_now.offs_page` → `rows`; `maturation_restricted` → `_end_of`; `control.cmd_switch` → `parse`.
- The queue's static chain: `rm-clone-return.timer` → `detached_helper.py` → `control.py` → this module (`parse` only).

## Measured findings

- **A whole-ledger replay on every tick that nothing reads, wasteful, fixed.** `safe_sweep` called
  `fleet_mods.ledger()` (a read and replay of every ledger event) before it looked at the switches, although only an
  unheld off with a `closed:` end reads `items`. The control store restored from `infrastructure/state/control/acts.jsonl`
  holds 17 live switches: 14 are his (`said` or owner layer) and 3 are control offs with no end set. None reads
  the ledger. The replay produced 13,485 items. `safe_sweep(False)` took 1.25 s before and 0.042 s after, on this
  Mac against that store: that is about 1.2 s of processor time saved on each 60 s tick while no `closed:` end is live.
  `safe_sweep` now scans the switches first and replays the ledger only when an unheld off has a `closed:` end.
  When one does, the read and the lift are the same as before. A `closed:` off written between that scan and the sweep's
  own read reads "could not look" for one tick, and the next tick lifts it (rare: two events in one instant).
  `t_the_tick_reads_the_ledger_only_for_a_closed_end` failed on the old code (1 ledger read with no unheld
  `closed:` end), then passed with 0 reads. With one such end it records 1 read and the lift.

## Listed, not fixed (below the significance bar or off the timer path)

- `main()` reads the ledger before `show` and `sweep`, whatever the ends are. It is a hand CLI only and not on a
  timer, so the finding is polish.
- `rows()` runs one `SELECT ts FROM acts` for each switch (17 queries; `rows()` took 0.066 s in total). It is on the
  page build only, and the cost is too small to count as waste.
- `_GIT_TIMES` has no bound and is keyed by (path, mtime, size). It grows by one entry for each edit of a readiness
  list during one process life. The tick and the page are short-lived processes. Growth in a long-lived process: NOT READ.

No dead code, second decider or retired requirement met the method's evidence bar. `temporary_stop.safe_sweep` has
the same name but decides a different fact (age-out), so it is not a second decider.

## Tests before and after

- `python3 src/RimMandrake/rimflow/selftest_pipe_off_end.py`: ALL PASS (12) before; ALL PASS (13) after.
- `python3 src/RimMandrake/rimflow/selftest_idle_assets_check.py` (by `run_selftests.py --only`): PASS after.
- `python3 src/RimMandrake/Utils/selftest_maturation_now.py`: crashes with `OSError: cannot open resource` (PIL
  font) on this Mac. The crash is the same with the old module restored, so it is pre-existing and does not come
  from this change.

## What is NOT READ

The real 60 s timer on SteveDesktop (no systemd here). Tick wall time and processor time there: COULD NOT LOOK,
because the timing above is from this Mac against a store restored from `acts.jsonl`. The live readiness lists' git
cost under `prime_git_times` was not re-measured. No game or bridge action was taken.
