# Every pipeline check on main: the reading of 2026-12-07 and what repaired each red

Line: RIMMANDRAKE_MAKE_EVERY_PIPELINE_CHECK_GREEN_ON_MAIN. Reason for the full pass: the user's order of 2026-12-07 10:40 PM PST,
"I'd really like to wake up to a fully functional pipeline passing all its internal checks".

## Part 1: the reading before any repair

- Scope of the pass: the 1362 selftest files that are the union of the `pipeline_tests.d` selftest rows, every
  `selftest*.py` under `src/RimMandrake/rimflow/` and every `selftest*.py` directly under `src/RimMandrake/Utils/`, run with
  `python3 src/RimMandrake/Utils/run_selftests.py --no-cache --only <files>`. The pass of all 2455 selftests of the repo was
  stopped after 425 tests: the mods' own tests are not this line's subject, and this clone holds no media files.
- Tree checks of `publish_tree_checks.json` read separately (see Part 2).
- First fault found before any test ran: `run_selftests.py` refused the whole sweep because
  `src/RimMandrake/WreckedMachines/selftest_wm_smelter_cold_art.py` carried `# selftest-tier: offline`, a tier that does not exist.
  Repaired to `default`.

(The list of non-PASS tests with their first failing line is filled in below as the pass ends.)
