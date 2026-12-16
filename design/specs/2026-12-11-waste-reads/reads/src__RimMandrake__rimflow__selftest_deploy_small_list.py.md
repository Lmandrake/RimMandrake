# Whole waste read: selftest_deploy_small_list.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 219.
Read all 446 lines (23,752 bytes) at origin/main `1f8c98361447c70c55b642648ea4031c4909a022` on
2026-12-16 at about 10:05 PST, by detached waste worker w4 on the Work Desktop (macOS). Source SHA256 before:
`d3c30176b40365e5699150e6ffced12d7822ba6f9ff42f4bae48c7663ed1db56`; after the repair:
`38f54a50e6c66acb3dfc0ac02ec5ffc0a04cd7222ef47789528f63b491b178da` (450 lines).

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1478`, 2026-12-06 (cleanCount 3,
dated 2026-12-05), before the rule date; no `reads/` report covered the file. The file is not flagged. The source's
newest commit was `8c5cab3aba` (2026-12-04).

## Recurring caller

No timer reaches the file (queue.json `timer_chain: []`). Its recurring caller is a landing: the row
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_deploy_small_list.py.json` puts it in `./publish`'s
pipeline checks, and publish's import reader (`publish.py:2148`) ties it to every file it imports or names:
`maturation.py`, `build_match.py` and `maturation_autonomy.py`. Those files and the test's own inputs had 163 commits on
origin/main between 2026-12-02 and 2026-12-16 [measured, `git log --since/--until`]; each such landing may run it.

## Measured findings

- **One whole-repo git grep run twice, wasteful, fixed.** `t_the_name_search_is_one_pass` called
  `M._named_in_repo` twice through a counting runner that passed both calls on to the real `subprocess.run`. Each
  call is one `git grep -o` over every `src/*.xml` and `src/*.cs`; the repo does not change between the calls. One
  call took 1.59 s and 1.89 s wall on this machine; the check took 3.32 s, the largest of the eleven. The runner now
  replays the first call's output to the second, still recording both argv lists, so the check's assertion (two calls
  of equal length: one pass, not one `-e` per name) is unchanged. Probe (counting real `git grep` runs inside the
  check): old file 2 runs, exit 1; new file 1 run, exit 0. A planted `_named_in_repo` that adds one `-e` per name
  still turns the check red. Whole selftest user CPU: 8.19 s to 8.55 s before, 4.38 s to 4.58 s after; wall
  8.16 s before, 5.98 s and 6.05 s after (other workers share the machine; two earlier wall readings of 29 s and 35 s
  were load, not the test).
- **Recorded runtime is ten times short, listed.** The pipeline row records `"seconds": 0.6` ("measured 0.5 s").
  This read measured about 6 s after the repair (8 s before). Publish's nightly deadline uses recorded seconds to
  decide whether a check still fits (`publish.py:3420`, `:3534`), so the short figure can start a check that does not
  fit. Not changed here: the figure was taken on another host, this Mac is under load, and the row is another file's
  scheduling record; a re-measure on the host that runs the nightly decides it.
- **Polish, not changed.** `t_a_list_mod_change_makes_the_deploy_stale` (2.02 s) spends about 0.55 s to 1.9 s in
  `deploy_paths`, almost all of it the first import of `modset_builder`/`game_paths.game_data`, which is
  `maturation.py`'s cost, not this file's. The two `Tree` deploy checks (0.75 s, 0.85 s) run the fake deploy tool as
  subprocesses by design.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_deploy_small_list.py`: 11 of 11 pass before, 11 of 11 pass after.
The probe lives in the worker's scratch folder; its logic is quoted above.

## Other categories and unknowns

No dead code, duplicate decider or retired requirement met the evidence bar: every check maps to a promise of
`design/specs/2026-11-29-deploy-small-list-mods/boundary.md`, and `FIX`/`GIT_ROOT` are read. NOT READ: the boundary
page and the three imported modules (other queue positions); publish's actual run frequency of this check (no
landing log read); a Linux-host timing.
