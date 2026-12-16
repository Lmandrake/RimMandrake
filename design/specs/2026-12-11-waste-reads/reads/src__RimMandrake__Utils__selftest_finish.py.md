# Whole waste read: selftest_finish.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 291.
Read all 204 lines (9,079 bytes) at origin/main `84558eb230eef36330163b565e66652ae60b1667` on
2026-12-16, by detached waste worker w2 on the Work Desktop (macOS). Source SHA256:
`7abd31a13847b852d98ad4625be81b05e2bafd27c7d0eb8f48e236b6f820701e`.

## Before the read

The source matched origin/main. The file's newest commit is `53cd6c62ddc11f8e3e1408b9d242a3c1a92d53e7`.
The newest clean record is in `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` (2026-12-05).
No reads/ report and no clean record dated after 2026-12-11 covered this file. The queue entry is
`flagged: false`, `timer_chain: []`.

## Recurring caller

No timer reaches this file: the queue's static chain is empty. Its one recurring caller is the `./publish` door:
`pipeline_tests.d/tests/Utils.selftest_finish.py.json` (declared `seconds: 1`, inputs `list_effect.py`,
`cli.py` and the one-landing-command boundary page, plus its imports `finish.py` and `publish.py`). It runs on a landing
only when the landing touches one of those inputs. Over 2026-12-09..16, 51 commits on origin/main touched those five
inputs (`git log --since=2026-12-09 --oneline -- <inputs> | wc -l`). That count is an upper bound on the door runs.

## Measured findings

- **Run cost, no finding.** Three whole runs on the Desktop measured 1.06 s, 0.59 s and 0.91 s wall, all
  `PASS 9/9 finish promises`. This agrees with the declared `seconds: 1`. Per case (perf_counter, one run):
  `t_literal_publish_staging` 0.520 s, `t_already_on_main_names_the_work` 0.566 s, `t_real_runner` 0.016 s,
  and the other six cases at most 0.001 s each. Each git temp-repo setup (init plus two config calls) measured
  0.057–0.138 s, so most of each git case's time is in the real `publish.commit` subprocesses that the case is there to test.
  At 51 door runs a week, the whole file costs about 1 minute of door time a week: not significant.
- **Duplicated temp-repo setup, polish, listed.** The `git init` and `config` block (5 lines) occurs twice, in
  `t_literal_publish_staging` and `t_already_on_main_names_the_work`. A shared helper would save no measurable
  time, because each case needs its own repository. Not changed.
- **Four blank lines before `t_real_runner`, polish, listed.** No cost. Not changed.

No dead code: `main` runs all nine `t_` cases, and every `Runner` branch is reached by a case. There is no second
decider of one fact, no growth without a bound (each temp directory is removed by its context manager), and
no retired requirement (each case maps to a promise of `finish.py`).

## Tests

Before: `python3 src/RimMandrake/Utils/selftest_finish.py`, PASS 9/9 (three runs). No change was made, so no after run is owed.

## NOT READ

`finish.py` and `publish.py` themselves (separate queue entries); the weekly count of actual door runs of this
test (only the commit-count upper bound was measured); the run time on archmagi or SteveDesktop.
