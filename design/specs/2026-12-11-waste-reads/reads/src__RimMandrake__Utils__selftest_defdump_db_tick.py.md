# Whole waste read: selftest_defdump_db_tick.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 305.
Read all 186 lines (7,985 bytes) at origin/main `8b42ed3fbb466b4746eee0771c1e5ed0b573df8a` on
2026-12-16, on the Work Desktop (macOS), by detached waste worker w6. Source SHA256:
`16a75544f7cdc129740032ef6b529ebfd602d0c72025c583a38002e11586e060`.

## Before the read

The file exists; its newest commit is `9f3ac8ff7d` (2026-12-03). The older review is the flag at
`infrastructure/state/code_review/flags/OUTSIDE_REVIEWER.jsonl:18` (2026-12-03, same SHA256 as read now).
No clean record or reads/ report dated after 2026-12-11 covers this file; the adjacent report
`reads/src__RimMandrake__Utils__defdump_db_tick.py.md` covers the module under test, not this selftest.

## Callers

- No timer chain: `queue.json` position 305 records `timer_chain: []`. The file is not imported by any module.
- `src/RimMandrake/Utils/pipeline_tests.d/tests/Utils.selftest_defdump_db_tick.py.json` runs it at `./publish`
  when `dump_manifest.py` or the boundary page changes (declared 8 s).
- `lint_def_existence.baseline.json` lists it as an exempt file; `boundary_pages.d` maps it to its page.
- So the only recurring path is a landing that touches its two declared inputs.

## Measurements

- Wall clock of one whole run, with `MEASURE_SKILL_HOME` pointed at the skill checkout: 2.69 s, 1.14 s, 0.84 s
  over three runs (first run cold). Below the 8 s declared in the pipeline test record.
- Subprocesses per run: 8 `subprocess.run` calls (counted by wrapping `subprocess.run` for one run). Each test
  builds a real db only where its promise needs the skill's own staleness verdict; the counting builder in
  `t_a_current_db_is_left_alone` and `t_no_capture_builds_nothing` confirms zero builds where none are owed.
- Temp directories left behind after a run: 0 (`ddbt_*` under `$TMPDIR` counted before and after).
- Without `MEASURE_SKILL_HOME` on this Mac the run exits 2 in 0.09 s with the UNMEASURED line: the skill has
  no `~/.claude/skills/` link here. That exit names could-not-look; it is not a failure and not a pass.

## Findings (the five kinds)

- Wasteful work: none significant. 8 subprocesses and under 3 s on a landing-only path.
- Growth with no bound: none. Each test uses its own `tempfile.mkdtemp` root, removed in `finally`; 0 left.
- Dead code: none. All six tests are listed in `main`; `Counting`, `capture` and `recent_id` are all used.
- Two deciders of one fact: none. The staleness verdict comes from the real `measure build` and `T.db_state`,
  not a copy in the test.
- Stale requirement: none. `RM_DEFDUMP_DB_DIR` and `BUILD_TIMEOUT_S` still exist in `defdump_db_tick.py`
  (lines 37 and the reading-path override) and the env var is restored after the run.
- Polish (not fixed, listed): `t_a_failed_build_is_named_cut_and_old_db_stays` mutates the module global
  `T.BUILD_TIMEOUT_S` and restores it in `finally`; correct, but a parameter would avoid the global write.
  Not worth the touch on a landing-only test.

## Tests

`MEASURE_SKILL_HOME=~/dev/MandrakeWorkflows/skills/measuring-large-artifacts python3 src/RimMandrake/Utils/selftest_defdump_db_tick.py`:
**6 of 6 passed**, exit 0. No code changed, so before and after are the same run.

## NOT READ

- The live dump root and a real capture's build time: this Mac has no live dump and no systemd.
- Whether `./publish` on this Mac sets `MEASURE_SKILL_HOME`; if it does not, this test reads UNMEASURED there.
