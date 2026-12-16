# Light waste read: selftest_scene_size.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 299.
Light pass (owner card 2026-12-16 ~11:25 AM PST: "Finish at lower cost" for the last small files,
none of which a timer, landing or launch runs). Source SHA256:
`f5fe5b9c4f596a903aaaada552cc46feafaa97b86d2df2cd3e1e0ff14fedca6f`, 181 lines, read whole on
2026-12-16 at origin/main `77a0dccf98dd6eb44f2fd848152537d934e8759d`. Newest source commit
`4980c8dcdd1da6d0724ab2732145261fc90a8867`.

## Before the read

File exists; no `reads/` report covers it before now. Newest clean record:
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1335` (2026-12-03, same source sha256).
That predates 2026-12-11, so the read was owed.

## No recurring caller

Grepped repo-wide for `selftest_scene_size` (imports, `src/RimMandrake/Utils/systemd/`,
`infrastructure/*/`). It is only ever invoked as a subprocess test by
`pipeline_tests.d/tests/rimflow.selftest_scene_size.py.json` (declared inputs: the boundary page
and `design/concepts/*/version/test_table.json`), and listed in `boundary_pages.d/2026-11-24-scene-size.boundary.md.json`
and `selftest_door_record_files.py`. No module imports it, and no systemd timer or launch path
names it. It is a selftest run by the pipeline's test door, not a recurring code caller — not
blocked.

## Read and findings

Read the whole file: a selftest of `scene_size.py` against `design/specs/2026-11-24-scene-size/boundary.md`.
Checked every top-level name (constants, helpers, the 11 `t_*` test functions) for a reader: all
appear more than once (definition + call in `main()`'s `tests` list, or use inside another test).
No unused import, function, parameter, or constant found by repo-wide grep. `python3 -I -m pyflakes`
is not installed on this clone; checked by hand instead (name-occurrence count per top-level
symbol, all ≥ 2).

- **Dead code: none found.**
- Two deciders, growth with no bound, requirement-that-is-gone: not checked under the light pass
  (owner's card scopes this file to a dead-code check only); not claimed clean on those axes.

## Tests

`python3 src/RimMandrake/rimflow/selftest_scene_size.py`: PASS (all 11 sub-tests), run once before
any edit. No code changed, so no after-run was owed or made.

## Fixes

None.

## NOT READ

`scene_size.py` itself (the module under test) was read only as needed to confirm callers; its own
waste read, if owed, is a separate queue entry.
