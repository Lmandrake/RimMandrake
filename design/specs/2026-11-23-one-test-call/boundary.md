# BOUNDARY: one test call across parent, fix, and planted faults (`redgreen.py`), Design Version 0.1.0

Code: `src/RimMandrake/Utils/redgreen.py`, `src/RimMandrake/Utils/selftest_redgreen.py`, and shared fault-planting helper `plant_and_run` in `src/RimMandrake/rimflow/judge_certificate.py`.

Item: `RIMMANDRAKE_BUILD_ONE_TEST_CALL_PARENT_FIX_AND_FAULT`. Acceptance: `design/specs/2026-11-23-agent-work-to-code/acceptance/rank4_one_test_call_accept.py`.

Every detached brief offers the command in its filled command block (`brief_commands.py`, promise
`the-test-command-is-offered`).

Offline simulation: **yes**. Every promise is tested offline in disposable temporary git repositories with synthetic code, tests, overlays, fault patches, built-file fixtures, crashes, and timeouts, with no live game or network call required.

## ACCEPTS

- **a-git-repo-and-test-command.** `redgreen(root, command, parent="HEAD", overlay=(), faults=(), reads_build=(), deadline_s=600)` takes a git repository root, an argv list (or command) for one offline test, a parent commit ref, optional repo-relative `overlay` paths copied from the working tree onto the parent export, optional unified-diff `faults` patch paths, optional `reads_build` artifact paths, and a positive `deadline_s` in seconds.
- **offline-tests-only.** The call runs offline test commands from the tree root; live-game checks whose faults touch game-loaded extensions (`.cs`, `.csproj`, `.xml`, `.dll`) are refused when invoked with `--live-check`, matching `judge_certificate.red_seen`.

## DOES NOT SURVIVE

- **a-sigkill-during-a-fault-leg.** A `SIGKILL` skips Python `finally` blocks; `plant_and_run` writes `plant_record` before `git apply` so the next `red-seen`, `certificate`, `redgreen`, or `./publish` reverses any leftover fault from the recorded bytes.
- **a-test-mutating-outside-the-repo.** Files written by a test outside `root` or external side effects are not snapshotted or restored.
- **an-equivalent-mutant-not-supplied.** `redgreen` never invents or chooses faults; it reports `GREEN_ON_FAULT` when a supplied fault leaves the test green.

## LIMITS

- `DEFAULT_DEADLINE_S = 600`. Danger: a hung test blocks the caller and leaves a planted fault in the working tree. Evidence: `rank4_one_test_call_accept.py` contract sets `deadline_s=600`; single offline Python selftests run in <= 5 s (measured 2026-12-18), giving >10x headroom while bounding hangs.
- `MAX_FAIL_LINES = 40`. Danger: dumping full verbose logs into an agent's turn inflates context (2026-11-23 census: 123.3M weighted tokens in test turns). Evidence: failing assertion lines sit within 40 lines while passing logs run to hundreds of lines.

## PROMISES

- **the-tree-is-as-it-was.** After every `redgreen` call — including passing faults, failing faults, non-applying patches, hangs, and crashes — the caller's working tree, git index, and uncommitted edits are byte-identical to before, and `PYTHONDONTWRITEBYTECODE=1` prevents cached `.pyc` leakage between legs.
- **could-not-look-is-never-red.** Only exit code `1` counts as `red` and exit code `0` as `green`; any other exit code (such as `2` for a missing test file or `3` for an import error crash), a timeout (`hung` in `why`), an unstartable command, a non-applying fault patch, or an absent `reads_build` file yields verdict `could_not_look` and overall answer `COULD_NOT_LOOK`.
- **each-leg-names-its-build.** Every leg (`parent`, `work`, and each fault leg) reports the tree it read (parent commit SHA vs working tree) and `build`, mapping each requested `reads_build` path to its SHA-256 hex digest in that leg's tree or `"absent"`; any absent build yields `COULD_NOT_LOOK`.
- **parent-red-work-green-gives-red-then-green.** A test that exits `1` on `parent`, `0` on `work`, and `1` on every supplied fault yields `RED_THEN_GREEN`; green on parent yields `GREEN_ON_PARENT`; red on work yields `RED_ON_WORK`; green on any fault yields `GREEN_ON_FAULT`.
- **overlay-applies-new-test-to-parent.** Paths listed in `overlay` are copied from the working tree onto the temporary clean parent export so a new test absent at `parent` can prove `RED_THEN_GREEN` without modifying `root`.
- **shares-planting-code-with-red-seen.** Both `redgreen.redgreen` and `judge_certificate.red_seen` plant, signal-guard, record via `plant_record`, reverse, and byte-verify faults through the same shared `judge_certificate.plant_and_run` helper.
- **failing-lines-extracted-not-whole-output.** Failing legs return concise failing lines in `leg["lines"]` rather than dumping full verbose passing output; green legs return `[]`.
