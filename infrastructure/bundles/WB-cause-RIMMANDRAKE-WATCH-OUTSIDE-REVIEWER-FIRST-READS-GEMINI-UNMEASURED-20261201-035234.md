# WB-cause-RIMMANDRAKE-WATCH-OUTSIDE-REVIEWER-FIRST-READS-GEMINI-UNMEASURED-20261201-035234

One member, one group.

## Done

- `RIMMANDRAKE_LAND_OUTSIDE_REVIEW_BRANCHES_HAND_LANDED_EIGHT`: REAL. Built `src/RimMandrake/rimflow/outside_review_lander.py`,
  its page `design/specs/2026-11-30-outside-review-lander/boundary.md` (10 promises) and
  `src/RimMandrake/rimflow/selftest_outside_review_lander.py` (each promise seen red on a planted fault; the acceptance
  case `records_only_branch_lands`). Unit `rm-outside-review-land.{service,timer}` installed and enabled on Archmagi.
  Commits 6591ea9ac2 (the lander), 810cd223c7 (origin decides when publish prints no PUBLISHED line).
- Live: the first beat (20:40 PST) landed 7 branches as 59d7b2a43d, but read not_landed (the dispatch clone's sync
  pushed first); the timer's beat landed 1 more as 65d79731b5 through ./publish. Fixed by 810cd223c7.
- Blind machinery review filed: RIMMANDRAKE_FILE_NEW_MACHINERY_REVIEW_6591EA9AC2_BLIND.

- Polish 68a78e2280 (the NEEDS CONDUCTOR line's label); closed at 810cd223c7 with live line host=archmagi.
  The timer's 20:56 PST beat on the fix landed 398137dbde and named code branch 4F5ABC8ACE once.

## Context after the group

About 200k of 1M (work_bundle.py context: GO ON).
