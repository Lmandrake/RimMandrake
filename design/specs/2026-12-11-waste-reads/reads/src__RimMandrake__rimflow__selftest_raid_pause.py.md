# Whole waste read: selftest_raid_pause.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 223.
Read all 454 lines (22,857 bytes) at origin/main `c2b9f08ef01e444e4f424f767488237b22f781c6` on
2026-12-16 by detached waste worker w12 on the Work Desktop (macOS). Source SHA256 before the fix:
`627ec96b647219d3d15a8280d380c832ae4a09204d2dd1ea31ecd5c568868ace`; after the fix (475 lines):
`ea147a42b1438b98e4a0f86357a684919447c1014f59684707b41be0878eafbf`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3467`, 2026-12-07,
before the rule date; no `reads/` report covered the file, so the read was owed. The source's newest commit
was `88e2befaf9`. The queue entry has no static timer chain.

## Recurring caller

`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_raid_pause.py.json` makes this selftest a
pipeline test that `./publish` runs whenever one of its seven inputs changes (`rimbridge_client.py`,
`pipeline_admit.py`, `suite.py`, `runner.py`, the boundary page, `rm-bridge.md`, `builder.md`). That is a
landing path, so its waste is significant. `run_selftests.py --only` also runs it by hand.

## Measured findings

- **Plant loop re-runs every test after a plant is already red, wasteful, fixed.** `missed_plants` ran all
  15 tests for each of the 5 planted faults, but only asks whether any test turned red. Counted by wrapping
  each `t_*` and `subprocess.run` in one in-process run of `main()`: 90 test calls and 36 `git` subprocesses
  before; 38 test calls and 12 `git` subprocesses after (the 15 real tests, then 1+1+4+6+11 calls to reach
  each plant's first red test). Wall time of `python3 src/RimMandrake/rimflow/selftest_raid_pause.py`:
  3.41–5.87 s over 3 runs before, 1.45–1.99 s over 3 runs after (`/usr/bin/time -p`). Every plant still
  turns a test red and the exit code and the summary line are unchanged; the only output change is that
  each `plant` line names the first red test, not all of them. `run_all` gained `first_red`; the plant loop
  passes it. Test first: `plants_stop_at_first_red` (two stand-in tests, one red then one counted) read
  `5 test calls ran after a plant was already red` on the old loop (14 of 15 pass, then red) and 0 on the new.

## Listed, not fixed

- **Dead branch in `t_tagged_scene_does_not_start`, dead, listed.** Line 117 asks
  `hasattr(K.S, "in_game_record")`; `K.S` is `selftest_wrong_check_fixed_in_sitting`, and
  `grep -rn in_game_record src design infrastructure` finds only this line, so the branch is always False and
  the assert only greps `control.py` for the text `RP.said(`. The real call works today:
  `control.to_run_text(MOD, root)` on the test's root returned `... | PAUSED: raid tests wait for the tools: c1;
  open bars: b_one` in 0.013 s. The smallest fix is to assert on that call instead of the source text. It changes
  what the check reads, so this read reports it and does not make it.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_raid_pause.py`: 15 of 15 pass, rc 0, before; 15 of 15 pass, rc 0,
after, all 5 plants red. No pre-existing failure.

## Other categories and NOT READ

No unbounded growth: every write goes to a `tempfile.mkdtemp` folder that `main()` removes; a before/after count
of `raid_pause_*` and `selftest_wrong_check_*` temp folders read 0 and 0. No duplicate decider or stale requirement
met the evidence bar. Imports take 0.14 s (`-X importtime`: `selftest_live_kinds` 50 ms cumulative), not waste.
NOT READ: the imported modules (`raid_pause.py`, `maturation.py`, `selftest_live_kinds.py`, `runner.py`) beyond
the call paths named here; their own reads are separate queue entries. The run on `./publish` under Linux was not
measured here (macOS only).
