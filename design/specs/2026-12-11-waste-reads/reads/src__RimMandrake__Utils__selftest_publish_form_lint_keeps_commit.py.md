# Whole waste read: selftest_publish_form_lint_keeps_commit.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 242.
Read all 330 lines (16,528 bytes) at origin/main `4cb192bfc1c029c1bf0ae5a89406958ac98fbd6b` on 2026-12-16
by detached waste worker w5 on the Work Desktop (macOS). Source SHA256 before the fix:
`3071da01638b13ab59c9b6669c9ecc09fd204770975263cd4af64336c25e6af6`; after the fix (359 lines):
`d1cbba27c41a2fe09718923eefadcb5551c91e745d4d291c424cc89375e78354`.

## Before the read

The file existed and matched origin/main; its newest commit was `dba594915a7500b426e09e5b063ade79a1fd0da9`
(2026-12-07). The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3502`,
2026-12-07, before the rule date; no `reads/` report or later clean record covered it. The queue row is not flagged
and has no static timer chain.

## Callers

This file is the test of `design/specs/2026-12-01-door-form/boundary.md`
(`src/RimMandrake/Utils/boundary_pages.d/2026-12-01-door-form.boundary.md.json`). Its recurring callers are
recorded, not inferred: `design/specs/2026-12-11-tests-earn-their-place/tests.tsv` gives 204 publish-door runs,
127 tip-check runs (`rm-tip-check.timer`) and 7 nightly runs (`rm-selftests-nightly.timer`) between 2026-12-03 and
2026-12-11, door median 49.4 s. The door selects it when `publish.py`, `publish_tree_checks.json`,
`selftest_publish.py` or `run_selftests.py` change (`pipeline_tests.d/tests/Utils.selftest_publish_form_lint_keeps_commit.py.json`).
So its cost is paid on a landing path and a timer path.

## Measured findings

- **A git world built for tests that read no git, wasteful, fixed.** `main()` called `SP.world()` for each of its
  11 tests. `world()` makes a bare remote and two clones with 6 git subprocesses (counted by wrapping `SP.sh`).
  Three tests never touch either clone's history: `t_a_mixed_check_keeps_its_behaviour_result` (writes one JSON and
  calls pure functions), `t_the_ledger_view_repair_reads_only_stale_or_missing_views` (pure string parse) and
  `t_the_nightly_alarm_files_with_a_verb_its_seat_may_use` (mocked `subprocess.run`). Counted with every test body
  stubbed: the old `main()` built 11 worlds, 66 git subprocesses; the new one builds 8 worlds, 48 git subprocesses,
  for 12 tests. One `world()` measured 0.59 to 3.43 s on this Mac at load average 21 to 29; the Linux cost is
  COULD NOT LOOK here. The three tests now get a plain temp folder under the same `SP.ROOT`, named in `NO_REPO`.
  The new `t_pure_checks_build_no_git_world` runs each `NO_REPO` test with `SP.world` patched to raise: on the old
  wiring it failed with `a NO_REPO test built a git world`; on the new wiring it passes, and the three tests pass in
  a folder with no `.git`.

## Tests before and after

`python3 src/RimMandrake/Utils/selftest_publish_form_lint_keeps_commit.py`: before 11/11 PASS (319 s wall, load
about 26); after 12/12 PASS (210 s wall, load about 29). The wall times are on a heavily loaded Mac and are not
claimed as the fix's saving; the counted saving is 18 git subprocesses per run. `boundary_check.py
design/specs/2026-12-01-door-form/boundary.md --tests <this file>`: promises covered 5 of 5 after the change.
What each publishing test checks is unchanged.

## Other categories and unknowns

No dead-code, duplicate-decider, unbounded-growth or stale-requirement finding met the method's evidence bar. Every
`t_*` function is in `main()`'s list. `SP.ROOT` (`~/.cache/publish-selftest`) held 11 entries before and after the
runs; that folder belongs to `selftest_publish.py` and was not read further. The eight publishing tests each run
the real `publish()` against throwaway remotes; whether any of them could share one world was NOT READ, because
each mutates both clones and the remote, and a shared world would change what the checks read. Linux timings,
cgroup slice behaviour and the door's real selection on a live landing: COULD NOT LOOK on macOS.
