# Waste read 349 (light): src/RimMandrake/rimflow/acceptance/step1_outcome_check_accept.py

- source sha256: `a2826ecaa2ccd942f2ace766a804a65c724979a514fc722b6d3b1151ff6a8749`
- origin/main sha: `bdabe6ad701108979c521ed1377429bc937a33de`
- light pass (owner card 2026-12-16: finish at lower cost); no recurring caller: grepped repo-wide
  for `step1_outcome_check_accept` (imports, `src/RimMandrake/Utils/systemd/`, `infrastructure/*/`,
  hooks in `.claude/settings.json`, publish/landing/launch paths, loops over a store). Hits are:
  `design/specs/2026-12-11-tests-earn-their-place/inputs/{nightly,door_tests}.json` (test-list data,
  not a caller), `design/specs/2026-12-11-waste-reads/queue.json` (this worker's own queue), the
  closed item `RIMMANDRAKE_BUILD_LIST_OUTCOME_CHECKS_SEVEN_DONE_NEVER_CLOSED.md` (prose),
  `src/RimMandrake/Utils/time_budgets.json` (a timeout entry, not a caller), the matching
  `pipeline_tests.d/tests/*.json` and `pipeline_files/*.json` rows (test listings, not callers), and
  `selftest_list_dispatch.py` (a string literal it checks `accept_script` can parse — importing-test,
  not a recurring caller). `pipeline_tests.d/_config.json` sets `nightly: false` for this whole set, so
  the nightly sweep does not run it. The only runners are `./publish`'s door (on a matching changed
  input) and a manual `python3 …step1_outcome_check_accept.py` — neither is a recurring caller.

## Findings

- No dead import, function, parameter or constant found: `os`, `subprocess`, `sys`, `tempfile`, and
  `H`/`LE`/`why`/`ROOT`/`need` are all read (checked by per-name grep count and trace through every
  `H.check(...)` lambda and `need()`).

## Tests

- Ran `python3 src/RimMandrake/rimflow/acceptance/step1_outcome_check_accept.py` before any edit:
  PASS 15/15. No edit made, so no after-run needed.

## NOT READ

- `list_effect.py` itself, `_harness.py`'s internals, and the rest of the acceptance suite — out of
  scope for this one-file light pass.
