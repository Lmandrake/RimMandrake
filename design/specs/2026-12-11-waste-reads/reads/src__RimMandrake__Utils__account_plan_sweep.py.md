# Whole waste read: account_plan_sweep.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 192.
Read all 1,699 lines (90,891 bytes) at origin/main `1d7d75b474c555b940317c6bfd30c1cfc85ed6a1` on
2026-12-16, by the detached waste worker w3 on the Work Desktop (macOS). Source SHA256 before the repair:
`a86bbed607f6c4cf3e4550fa8296721418271cc3d08e63b8986bc6a4787b5578`; after:
`b4c858ef062a9fcb6ea27d71b5fef2e103c58703750cbe4afc138ef505541e4f`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3871`, 2026-12-08, and
the later flag `infrastructure/state/code_review/flags/BENCH.jsonl:584` (2026-12-08, the foresight bound) is still
debt. No report in `reads/` and no clean record after 2026-12-11 covered the file, so the read was owed. This
historical waste read neither clears the flag nor declares the component CLEAN. The source's newest commit was
`829f19591524feb8741c07134162aa8d18979a94`.

## Recurring callers

The queue records an empty timer chain, and no `.timer` or `.service` file names the module. These are the
recurring callers:

- **Landing.** `./publish` runs `selftest_account_plan_sweep.py` whenever one of its seven declared inputs changes
  (`src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_account_plan_sweep.py.json`). That selftest runs the
  quick grid in a copy of the code six times (once clean, five times with planted faults), plus direct regimes.
- **Landing.** `testq/selftest_steve_lane_sweep.py` imports the module in `gate_case` (`testq/steve_lane_sweep.py:582`).
- **Landing.** `rimflow/selftest_control_settings.py:2089` imports it in a subprocess probe that runs one regime.

## Measured findings

- **A scratch folder leaks on every landing that runs the sweep (growth with no bound, fixed).** Importing the
  module makes `ROOT` with `tempfile.mkdtemp` (line 31). Each pool worker makes its own sibling folder
  `account_plan_sweep_w_*` (line 583). Only `main()` removed anything, and it removed only the parent's `ROOT`.
  So every pool worker's folder stayed behind, and so did every importer's `ROOT`, because no importer calls
  `main()`.
  - On this machine's temp dir the count of `account_plan_sweep_*` folders rose from 34 to 46 over one
    `quick` run (12 workers: 12 regimes, 16 CPUs). It rose from 46 to 74 over one `selftest_account_plan_sweep.py`
    run. At that point the leftovers held 12,424 KB, about 300 KB each.
  - Nothing trims the temp dir on a long-lived WSL or Linux seat, and macOS cleans it only after days.
  - The repair has two parts. A worker now makes its folder inside the parent's `ROOT`, so the parent's existing
    removal takes it. An `atexit` hook, which runs only in the creating process (pid check, so a forked worker
    never removes its parent's folder), removes `ROOT` for importers.
  - The new test `t_the_sweep_leaves_no_scratch_folder` runs the sweep with `TMPDIR` set to an empty folder. On the
    old code it failed both ways: the `quick` run left 2 worker folders, and an importer's one regime left its
    `ROOT`. It passes on the new code.
  - After the repair, a full selftest, a `quick` run and `testq/selftest_steve_lane_sweep.py` together left
    0 new folders (74 before, 74 after).
- **Dead code (fixed, polish).** Two statements did nothing:
  - Lines 1131–1132 were an `if not rd["ok"] and rc == AP.OK: pass` inside a branch where `rc != AP.OK`, so the
    test could never be true.
  - Line 858 was `stated = e["machine"] == STEVE and False`, which both branches below it overwrite.
  - Both are deleted. Behaviour is unchanged: the quick report lines matched those before the repair, apart from
    the timings.

## Measured, not this file's waste

`cProfile` of one quick regime (144 passes, 22.9 s) puts 99% of the time in the real pass: `account_plan.tick`
22.2 s. Within that, 691 control-store reads take 8.5 s (`account_plan._store_read_plan` →
`control_settings.read_snapshot`, about 4.8 reads per pass), and 390 atomic writes take 5.7 s. The sweep's own
functions take under 0.5 s in total (`advance` 0.50 s, `gate_arch` 0.48 s, `check_pass` 0.21 s). The repeated
store reads belong to `account_plan.py`, and that file's own queue entry should judge them. This read changed
nothing there.

`World.series` is trimmed to 26 h (line 332), and `Machine.burned` is trimmed to the last hour once it passes
200 entries (line 544): both are bounded. `fresh_dirs` empties the scratch world for each regime.

## Tests before and after

- `python3 src/RimMandrake/Utils/selftest_account_plan_sweep.py`: 23 ok, 0 FAIL before (95.5 s wall); 25 ok, 0 FAIL
  after. The two added lines are the new test.
- `python3 src/RimMandrake/Utils/account_plan_sweep.py quick`: 6 OK, 0 VIOLATES, 0 COSTLY before and after (30 s).
- `python3 src/RimMandrake/Utils/testq/selftest_steve_lane_sweep.py`: PASS, 26 cases, 0 failed, after the repair.
- `selftest_control_settings.py` was NOT RUN. Its probe imports the module and runs one regime, which the
  importer half of the new test exercises.

## Other categories and what is NOT READ

- **Duplicate decider.** `codex_week` and `plan_of` each apply `reg["numbers"]` with the same eight-line walk
  (lines 83–88 and 1050–1055). These are two copies of one transform, not two deciders that give different answers.
  This is polish.
- **Stale requirement.** None found. `today_plan` names SteveDesktop's `stevedesktop-wsl` ssh alias and Archmagi as
  the deciding machine. Both are stand-in fixtures of a regime, not live paths.
- **NOT READ:** the correctness of the foresight bound (the open flag's subject) and the oracle's daylight-saving
  rule. Those are correctness, not waste.
- **NOT MEASURED:** the full `grid` (about 130 regions × 4 seeds). Only `quick` and the selftest were measured, and
  their recurring caller is a landing.
