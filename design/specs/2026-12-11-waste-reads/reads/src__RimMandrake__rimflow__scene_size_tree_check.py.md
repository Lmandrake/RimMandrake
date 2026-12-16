# Whole waste read: scene_size_tree_check.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 364.
Read all 9 lines at origin/main `5d12aad986a3bd97c52e3a337b302b3f7d88904c` on 2026-12-16 by detached waste
worker w6 on the Work Desktop. Source SHA256:
`b8bbf733e577097156d799ab22cd3fc3e6a26135bab27bcca499e153dc4db566`; newest source commit
`077f18f8b035d6ebcbdb59a861ecca2289ba0c85`.

## Before the read

`git pull --rebase` succeeded; the file exists. The newest clean records are
`infrastructure/state/code_review/BENCH.jsonl:5613` (2026-11-28) and `OUTSIDE_REVIEWER.jsonl:1243` (2026-11-24),
both before 2026-12-11, so the read was owed.

## Recurring callers

- **Landing.** `src/RimMandrake/Utils/publish_tree_checks.json:55` runs this file at each `./publish` (row budget 1.5 s,
  inputs `design/concepts/*/version/test_table.json`, `*.py`, `scene_size_known.json`). The light pass's named caller is
  confirmed: a recurring door path, not only a selftest.
- The file is a 9-line wrapper: `sys.exit(scene_size.main(["check"]))`. All its work is in `scene_size.py`, read in full
  at position 111 (`reads/src__RimMandrake__rimflow__scene_size.py.md`).

## Measurements (Work Desktop, macOS)

- Wall time, 3 runs from `src/RimMandrake/rimflow`, `/usr/bin/time -p`: 0.66 / 0.58 / 0.59 s real, 0.54–0.58 s user;
  exit 0 each, `10 table(s), 0 new oversized, 0 known`. A bare `python3 -c pass` is 0.06 s, so ~0.53 s is the check.
- Import of `scene_size`: 21 ms cumulative (`-X importtime`).
- Subprocess starts per call: 0 (no `subprocess`, `os.system` or `Popen` in the wrapper or `scene_size.py`).
- File opens per call: 45 (10 tables, 1 known list, 34 scripts parsed once each), counted by wrapping `builtins.open`.
  No store is read twice.

## Findings

- **Wasteful work: none.** The wrapper adds one import and one call. The cost of the check is `scene_size.py`'s,
  already measured and judged at position 111 (each script parsed once, each table read once).
- **Growth with no bound: none.** Writes nothing.
- **Dead code: none.** All 9 lines run.
- **Two deciders of one fact: none.** The exit codes are `scene_size.main`'s; the docstring states the same three.
- **A requirement that is gone: none.** The publish row still names this file.

Fixes: 0.

## Tests

`python3 src/RimMandrake/rimflow/selftest_scene_size.py`: PASS before (no code changed, so no after run).

## NOT READ

`scene_size.py` itself was not re-read here (covered at position 111). The run under `./publish` on a Linux seat was not
measured; only the Work Desktop run was.
