# Whole waste read: selftest_new_machinery_review.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 254.
Read all 276 lines (13,857 bytes) at origin/main `4980487841637f6be1320c308b8ebec95f10ed99` on 2026-12-16
by detached waste worker w10 on the Work Desktop. Source SHA256 before:
`b2f676e01586055fb2c359f42280915e3f826c573c327b99ea435f31ea8b184b`; after the repair (284 lines):
`54778f3d8f84c1e836f26b81b4a9ff4225530da902835724b8646f1358caa55e`.

## Before the read

The newest clean record was `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl`, cleanCount 4, dated
2026-12-05, which is before the rule date. No `reads/` report covered this file. The report
`reads/src__RimMandrake__rimflow__new_machinery_review.py.md` covers the module under test, not this selftest.

## Recurring caller

This file is a selftest. No timer, import or script reference names it. The search was
`grep -rln selftest_new_machinery_review src infrastructure`, and it found only its own list rows.
It runs at `./publish` through `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_new_machinery_review.py.json`
when one of its eight declared inputs changes. That is a landing path, so waste here is significant.

## Measured findings

- **A fixture git history is built only to name a commit, wasteful, fixed.** `ticket(commits, root)` used only
  `commits[-1]` to make the ticket id. Each of its four callers built a whole `history()` repo for that (git init,
  four fast-imports, rev-parses and the pipeline_files write), and the repo was deleted before the ticket was used.
  `ticket()` now takes a fixed, commit-shaped `TICKET_SHA`, and the four callers make no repo. Counted by wrapping
  `subprocess.run` over a whole `main()`: 133 calls before and 89 after, which is 11 for each of the four removed
  repos. Wall time on this loaded machine ranged from 5.6 s to 34 s within one minute, so no wall-time saving is
  claimed. The new test `t_the_ticket_fixture_starts_no_git` failed on the old code
  (`TypeError: ticket() missing 2 required positional arguments`). It now passes, with zero subprocess calls and
  the same id and title shape.

The three remaining `history()` users (lines 87, 102 and 189 after the repair) read the commits they build. Line 189
builds a second repo because it checks out and commits in it, so the two repos are not redundant.

## Tests before and after

`python3 src/RimMandrake/rimflow/selftest_new_machinery_review.py`: ALL PASS (7) before the repair, and ALL PASS (8)
after it. The ticket contents that the lane, bundle, holds and independence tests check did not change, apart from
the sha embedded in the id.

## Other categories and what is NOT READ

No dead-code, unbounded-growth, duplicate-decider or stale-requirement finding met the evidence bar. Each test is
listed in `main()`. The legacy `file` command test is still needed because `new_machinery_review.py` still carries
the command. The modules under test (`new_machinery_review.py`, `fresh_reader.py`, `list_dispatch.py`,
`work_bundle.py`) were not re-read. In `t_the_ticket_check_holds_on_a_review_record`, 6.9 s of one profiled run went to
`code_review_status.py check` subprocesses started by the real `FR.holds` path. The test uses those subprocesses on
purpose, and they were not changed. Per-landing frequency (how often `./publish` runs this test): NOT READ.
