# Whole waste read: selftest_steering_judges.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 280.
Read all 201 lines (10,319 bytes) at origin/main `dec59d316025daa14c8ac30738ae9c0a692c6f0d` on
2026-12-16 by detached waste worker w7 on the Work Desktop (macOS). Source SHA256:
`22583c4ca732449e854fbe1396f3d705dd021cd509b8a7a8b77d7e33c2d4a8aa`.

## Before the read

The source exists on origin/main; its newest commit is `54f4a140b2`. The older clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3857` (2026-12-08); no reads/ report or clean
record dated after 2026-12-11 covered this file. The queue entry records no flag and an empty timer chain.

## Callers

- No timer chain: `queue.json` lists `timer_chain: []`, and no file under `src/RimMandrake/Utils/systemd`
  or `infrastructure/*/` names this module.
- One importer: `selftest_steering_numbers.py::t_store_change_reaches_next_call` loads the `SteeringJudges`
  case with five sibling cases. That test runs at `./publish` only when a change touches one of its declared
  inputs (`pipeline_tests.d/tests/rimflow.selftest_steering_numbers.py.json`, which lists this file).
  The path is a landing path, gated on touched inputs; it does not run on every landing.

## Measurements

- Whole case: 12 tests, all OK, `Ran 12 tests in 1.558s`; standalone wall clock 2.13 s, most of it import.
- Per test (in-process, after import): 0.016 s to 0.204 s each, 0.56 s summed; the slowest is
  `test_coverage_row_reasks` at 0.204 s (it runs `coverage_judge.run` twice on scripted answers).
- Disk: every test writes only under its own `TemporaryDirectory` (control DB, refusal and ops-watch dirs are
  redirected by environment); after the run, 0 `steering-judges-*` directories were left and `git status` was clean.
- No model, subprocess, network or sleep call: all judge runners and fixers are lambdas or patches.

## Findings

- **Wasteful work:** none. 0.56 s of test work on a gated landing path; no repeated expensive call was found.
- **Growth with no bound:** none. All state lives in a per-test temp directory that `addCleanup` removes (0 left over).
- **Dead code:** none. Every helper (`set`, `rounds`, `run_look`) has at least two callers in the file;
  the class has one live importer.
- **Two deciders of one fact:** none. The file asserts on decisions made by `coverage_judge`, `judge_beside`
  and `refusal_contract`; it decides nothing itself.
- **A requirement that is gone:** none found. Each test reads a setting the store still seeds
  (`coverage.*`, `judge.*`) and every test passed at this sha, so each setting still changes its decision.

No significant finding; no code change.

## Tests

`python3 src/RimMandrake/rimflow/selftest_steering_judges.py`: 12 OK before; no change, so no after run.

## NOT READ

- The modules under test (`coverage_judge.py`, `judge_beside.py`, `refusal_contract.py`, `control_settings.py`)
  were not read here; each owes or has its own read.
- How often `./publish` triggers `selftest_steering_numbers.py`: NOT MEASURED (no landing-frequency count taken).
- Linux timer state (systemd) COULD NOT LOOK from macOS; the static timer chain from `queue.json` stands in for it.
