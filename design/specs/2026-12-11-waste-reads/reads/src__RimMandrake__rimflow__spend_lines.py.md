# Whole waste read: spend_lines.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 109.
Read all 271 lines (14,406 bytes) at origin/main `4e5986875dae27dfc131d2c23dc2904130ca67f4` on
2026-12-16, on the Work Desktop (macOS). Source SHA256:
`0daeadaaf77b2f1fa488b2673bbbadb547e4d21fec6b9bd5b208dedbb68793de`.

## Before the read

No reads/ report and no clean record after 2026-12-11 covered this file. The two older flags at
`infrastructure/state/code_review/flags/BENCH.jsonl:267` and `:269` (2026-12-03) remain debt; this historical
waste read neither clears them nor declares the component CLEAN. The source's newest commit was `f9cea8cf5f`.

## Recurring caller

The queue's timer chain: `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` -> `cli.py` ->
`maturation_dispatch.py`. The tick calls `size_spend_lines` (`maturation_dispatch.py:10623`), which calls
`set_at_lock` once a tick with the advancing mods. Enabled timers were not measured here (macOS, no systemd).

## Measured findings

- **Ordinary tick, no waste.** With every one of the 32 concept mods already sized for its current version,
  `set_at_lock` returned `{}` in 0.002 s, made zero `set_limit` calls and never called `measure`. The finished-version
  scan (`finished_versions`) is lazy and runs at most once a tick, only when a mod reaches its lock. Measured by a
  stub `set_limit` and `measure` on the live tree.
- **Repeated `git show` of a pass tag's locked bars, wasteful, listed.** One `finished_versions` scan on the live tree
  (16 finished versions, 0 skipped) started 23 `git show` subprocesses; 5 were repeats of the same
  `(tag, locked_bars.json)`: a set-aside version's tag is read once as its own bars and once more as its successor's
  previous bars (ExplosiveKnockback v0.1.0, GimmeSomeSlack v0.1.0, v0.1.1, v0.2.0, Pyrelands v0.1.0). The 23 calls
  took 0.76 s of a 0.86 s scan, about 33 ms each, so the repeats cost about 0.17 s. This is on the timer path but runs
  only on the tick at which a version locks (a few times a week), not on each firing. Not fixed: a per-scan memo of
  `_ids_at` saves about 0.17 s per lock, below the cost of a code touch and its fresh read
  (`standing_rulings.md` §Touching code has a cost, test 1). Measured by counting wrappers on `maturation._tag_show`
  and `maturation.read_run_spend`.
- **`run_spend.jsonl` read once per record, not wasteful.** `read_run_spend` ran 16 times for 16 records (twice to five
  times per mod with set-aside records); all `run_spend.jsonl` files together are 252,322 bytes and the reads took
  0.01 s in total.
- **Comment rot, polish.** `STATE_KEY`'s comment says the state holds `"lines" | "said"`; the only writer
  (`set_at_lock`) writes `"lines"`. One word; no code reads `"said"` (grep of `src/RimMandrake/rimflow/*.py`).

No dead function, second decider or retired requirement met the evidence bar: every function has a call site in this
file or `maturation_dispatch.py`, and `MARGIN` and `FLOOR_RUNS` each name their danger and evidence.
Growth: this file appends nothing; the tick state's `spend_lines` entry is one small object per mod, overwritten.

## Tests

`python3 src/RimMandrake/rimflow/selftest_spend_lines.py`: ALL PASS before. No code changed, so no after run and no
fresh read are owed.

## NOT READ

`maturation.round_scope`, `version_spend_rows`, `spend_by_stage` and `control.set_limit` were read only at their
call contract, not whole. The enabled state of `rm-clone-return.timer` and the tick's real firing cadence: COULD NOT
LOOK (macOS, no systemd). A real lock event on the live control store was not exercised.
