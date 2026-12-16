# Whole waste read: selftest_blind_one_round.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 226.
Read all 382 lines (20,825 bytes) at origin/main `7426e7d3e25595341ecf3fd22aa3b29586df3f5a` on
2026-12-16, by detached waste worker w11 on the Work Desktop (macOS). Source SHA256:
`40384ab868bba9d53ad407dffd7e4ab9358a59e6da9ca3a1f8e56e03d192a88f`.

## Before the read

The source matched origin/main. Its newest commit was `54f4a140b2373f7f9863317e2fbcddc914317801`.
The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3854`, 2026-12-08,
with the same SHA256 as the source read here. No reads/ report or clean record dated after 2026-12-11
covered this file. The queue entry has no flag and an empty static timer chain.

## Recurring caller

No timer reaches this file (queue.json `timer_chain: []`). Its recurring caller is the landing:
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_blind_one_round.py.json` runs it at
`./publish` when `maturation.py`, `maturation_dispatch.json` or the boundary page
`design/specs/2026-11-30-one-blind-round-new-tests/boundary.md` changes. The boundary page's index
(`src/RimMandrake/Utils/boundary_pages.d/2026-11-30-one-blind-round-new-tests.boundary.md.json`) names it.

## Measurements

- One run: 1.06 s wall under cProfile, 1.37 s real under `/usr/bin/time -l`, 40.8 MB peak resident set,
  `PASS: 0 failed`. The declared budget in the tests record is 6 s.
- Subprocess starts, counted by wrapping `subprocess.Popen.__init__`: 19 per run, all `git`. 17 come from
  `maturation.py` internals (`conductor_assert.commit_now` 8 calls, `mod_built.read` 3 calls, and the
  dispatch path's `rev-parse`/`merge-base`), most against the temp tree, which is not a git repo. 2 are this
  file's own `git show` of the ExplosiveKnockback table and record at the judged commit `9f7f74f3d1`,
  each a different path: no repeat. The 17 git starts in `maturation.py` cost about 0.77 s of the 1.06 s
  (poll time in `subprocess.communicate`); they belong to that file's read, not this one.
- Import: `import maturation` takes 101 ms cumulative (`python3 -X importtime`).

## Findings

- **Wasteful work:** none in this file. Each of the ten tests builds its own fixture with `make()`, which
  writes five small JSON or text files; this rebuild is the isolation each case needs, not repeat work.
- **Growth with no bound:** none. All writes go into one `tempfile.mkdtemp` tree, removed in `finally`.
- **Dead code:** none. Every helper (`table`, `tree`, `fake_show`, `make`, `write_cycle`, `evaluate_one_round`,
  `advance_past_other_clauses`) has a call site. Each of the five redirected environment variables is still read
  by non-test pipeline code (`grep -rl` over `src/RimMandrake`: RM_REFUSAL_DIR 8 files, RM_OPS_WATCH_DIR 18,
  RM_DISPATCHER_STATE 36, RM_JUDGE_CALIBRATION 3, RM_MATURATION_DISPATCH_DIR 15). The monkeypatched names
  `M._tag_show`, `M.certificate`, `M.round_scope`, `M._node_words`, `M._sources` and `rerun_relation._HOMES`
  all exist.
- **Two deciders of one fact:** none. The test of the one-round limit reads both the fixture settings file and
  `control_settings.setting("mod_pipeline.blind_auto_cycles_per_visit")`; it checks that they agree, which is the
  test's purpose, not a second decider.
- **A requirement that is gone:** none found. The one-round ruling (owner card 2026-11-29) still stands in
  `CLAUDE.md` §Each mod version gets one blind round.

Fixed: none. Listed: none. Polish: none.

## Tests

`python3 src/RimMandrake/rimflow/selftest_blind_one_round.py`: `PASS: 0 failed`, rc 0. No code changed, so no
after-run and no fresh read is owed.

## NOT READ

- `maturation.py` and its helpers are outside this read. Their 17 git starts for each run of this selftest
  are recorded above as a measurement, not judged here.
- How often `./publish` runs this test in a day: NOT READ (no measurement of landing cadence was taken).
