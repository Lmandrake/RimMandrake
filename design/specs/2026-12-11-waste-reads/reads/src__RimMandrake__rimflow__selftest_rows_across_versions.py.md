# Whole waste read: selftest_rows_across_versions.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 256.
Read all 246 lines (13,553 bytes) at origin/main `c33cf4f6245afa58c3e3989f3d69ef4ff9807a05` on
2026-12-16, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`17dca29b8865445a4697a6cfdb435ae48a4b625b211127893849075c86ac49bd`.

## Before the read

The file exists; its newest commit is `924630a91e`. The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` dated 2026-12-01, before the 2026-12-11 rule
date, and no report under `reads/` covered the file, so the read was owed. No flag names the file.

## Callers

- `src/RimMandrake/rimflow/selftest_rerun_relation.py:2679-2684` runs this file as a child (timeout 1200 s)
  and reports each promise under its own name.
- `src/RimMandrake/Utils/pipeline_tests.d/pipeline_files/rimflow.selftest_rows_across_versions.py.json`
  makes `./publish` run it when a landing touches this file or what `selftest_rerun_relation.py` covers.
- No timer, unit or import reaches it otherwise (`grep -rn selftest_rows_across_versions` over the repo:
  only the two callers above, ledger/code-review records and design history). Its only recurring path is a landing.

## Measurements (macOS, this clone)

- Whole run: 4 of 4 ok, rc 0, 5.07 s real, 0.45 s user, 0.96 s sys, 39.1 MB max RSS (`/usr/bin/time -l`).
- Import: `maturation` 51.9 ms cumulative (`python3 -X importtime`).
- Subprocess count (wrapped `subprocess.run`, one in-process run, 8.6 s with the wrapper): the fixture
  starts 36 `git` calls (4 init, 8 config, 8 add, 8 commit, 8 rev-parse; 4.5 s), the code under test starts
  70 `git` calls (3.7 s). One `Tree` fixture costs 0.27-0.38 s (4 measured); a `shutil.copytree` of one
  built tree costs 0.078 s.
- Temp cleanup: 0 `rows_across_versions_*` dirs left in `$TMPDIR` after the plain run and after both mutations.
- Mutations: `--mutate lexical_versions` and `--mutate no_stale_split` each exit 1 with "1 of 4 checks failed".
- Every symbol the tests call still exists: `build_match._before_open:1464`, `early_rows:1509`,
  `_semver_key:1519`, `carried_rows:1694`, `rows_before:1713`, `check_runs:1729`;
  `maturation.numbered_evidence:2366`, `read_ingame_exit:6722`, `ingame_to_run:8934`;
  `visit_first.red_deciders:86`; `rerun_relation.relate:2689`, `main:3029`.

## Findings

- **Four fixture repositories built from scratch, wasteful, polish.** Each test builds its own `Tree`
  (git init, 2 commits). Building one base and copying it would save about 3 x (0.3 - 0.08) = 0.7 s
  per run, measured, and only on a landing that touches these files. `t_new_or_changed_check_in_the_version_runs`
  edits the table before the second commit, so it would still need its own tree. The saving is under a
  second, on a landing-only path, and it changes how the fixture is built. Listed as polish and not changed.
- **Code-under-test git calls (70 per run), not this file's.** These belong to `build_match.py`,
  `rerun_relation.py` and `maturation.py`, each a separate queue entry. Not counted here.
- Unbounded growth: none. The file writes only under its own `mkdtemp` and removes it in `main`'s `finally` (measured 0 left).
- Dead code: none. All 9 imports, all `Tree` methods, the constants and both mutations are reached (source read).
- Two deciders of one fact / gone requirement: none found. The `--mutate` hooks patch the live deciders
  `_semver_key` and `_before_open`, and each mutation goes red.

## Tests before/after

No code changed. `python3 src/RimMandrake/rimflow/selftest_rows_across_versions.py`: 4 of 4 ok, rc 0.

## NOT READ

- The 70 git calls inside the code under test, and that code's own waste (separate queue entries).
- Linux timing (the landing runs on other machines). Wall times here are macOS only; on Linux the times are COULD NOT LOOK.
- `selftest_rerun_relation.py` beyond its call site at lines 2679-2684.
