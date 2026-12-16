# Whole waste read: pointer_pull.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 158.
Read all 145 lines (6,437 bytes) at origin/main `3ecb520089810d9a1596f4e5d0c5907185271589` on
2026-12-16, by detached waste worker w10 on the Work Desktop (macOS). Source SHA256:
`58267735e12cab57cb08e2b476384309ef6fc3230a30a7d6b9c11b3071a027c8`.

## Before the read

The source exists. No report in `reads/` covered this file. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:2391` (2026-12-06, before the rule date). The flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:362` (2026-12-04, remote path quoting) stays as debt.
This read neither clears that flag nor declares the component CLEAN. The newest source commit is `54b6948df2` (2026-12-07).

## Recurring caller

`src/RimMandrake/Utils/systemd/stevedesktop/rm-verified-pointer.timer` (`OnUnitInactiveSec=5min`, SteveDesktop only)
-> `rm-verified-pointer.service` -> `pointer_pull.py run --from archmagi-wsl --runner /home/mandrake/rm/dispatch`.
That is about 288 runs a day if the timer is enabled. The timer's enabled state was not measured from this Mac. No module imports `pointer_pull`
except its selftest (`selftest_test_budgets.py::t_pointer_pull_copies_the_project_pointer`).

## Findings

- **One ssh start per file, wasteful, listed (not significant).** `pull` calls `_fetch` once for each of the four
  names in `REQUIRED + OPTIONAL` (lines 95–96). Counted in the source: 4 ssh process starts on each run, about 1,152 a day,
  where one remote command could return all four. The page's measurement (`boundary.md` §LIMITS, `SSH_S`) gives
  0.27–0.33 s for the four reads together. The unit's comment gives 1.3 s. So the whole possible saving is under about
  1 s of a 5-minute cycle, in a `Nice=10` unit. One call would also change the per-file "absent" detection
  that the page's promise and the selftest's fake ssh rely on. The fix is not worth the touch (Test 1), so it is listed only.
- **The catch log is copied whole on every run, unbounded-growth, listed (owned elsewhere).** `record.jsonl` is
  read whole over ssh and rewritten locally on each run (lines 96, 108). Its writer is `tip_check.py::_append_record`,
  which appends one line per tip check, and no code found trims it (`grep -rn TIP_RECORD_REL src`: one writer,
  one whole reader `test_budget.record`). Its size now and what one day adds: COULD NOT LOOK. Archmagi's and
  SteveDesktop's `~/rm/tip-check/` cannot be reached from this Mac (`ssh archmagi-wsl`: hostname does not resolve;
  `lodestar_host.py archmagi`: no record). The growth belongs to the tip check's store, not to this copier. A bound
  set here would only hide it. It needs a size and cadence measurement on Archmagi first.
- **Unused return value, polish.** `run` unpacks `rc, last = sync(...)` and never reads `last` (line 121).

No dead code, two deciders of one fact, or gone requirement met the evidence bar. `REQUIRED`, `OPTIONAL` and
`PULLED_REL` each have a reader (the page, `verified_pointer.guarding`, `test_budget.tip_reds`, the unit comment).
The `pull` subcommand is a hand tool named in the docstring and the RUNBOOK.

## Tests

No code changed. `python3 src/RimMandrake/Utils/selftest_test_budgets.py` on unchanged origin/main:
`t_pointer_pull_copies_the_project_pointer` PASS. The run exits 1 with one unrelated failure,
`t_nightly_yields_to_the_machine_line` ("a nightly's door checks under the line run beside each other: 3 ran, 1 at
once"). That failure is pre-existing on unchanged code and is not in this file's scope.

## NOT READ

- Live sizes of `record.jsonl` on Archmagi and SteveDesktop, and the timer's enabled state (COULD NOT LOOK from macOS).
- Wall time of a real `run` (ssh plus `verified_pointer.sync`): not measured here. The page's 2026-12-04 numbers are cited, not re-taken.
- `verified_pointer.sync` itself (separate queue entry).
