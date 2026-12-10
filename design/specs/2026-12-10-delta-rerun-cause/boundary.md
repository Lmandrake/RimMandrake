# Visit reruns and an unreadable walk

Code: `src/RimMandrake/rimflow/build_match.py`, `src/RimMandrake/rimflow/maturation.py`.
Tests: `src/RimMandrake/rimflow/selftest_visit_delta_rerun.py`.

The harm is a missing walk save turning a source fix into a full live pass. The evidence is GimmeSomeSlack
0.4.0 visit 1: SUMMARY.md lines 37-39 order 234 checks after a fix whose relation touches 159 checks.

Offline simulation: yes; recorded source commits and temporary build identities decide the rerun list.
No game, deployment, new setting, or alternative cover policy is needed.

## Promises

- **missing-walk-defers-untouched-rows.** An unreadable walk counts no rows. The build match names source-touched
  and unreadable checks, and checks with no row, as reruns. Other rows wait for the walk reading; an unreadable walk
  alone never orders their rerun. A missing relation waits for a reading rather than silently starting a full pass.
- **readable-walk-still-checks-build-and-list.** A readable walk still reruns mismatched game builds and related
  list changes. An untouched source relation never licenses a mismatched game build.
- **sitting-brief-uses-source-relation.** After an in-sitting fix, the driver reads `rerun_relation.py --mod <Mod>`
  against each check's newest row. The walk build check remains the exit reader. Shared commands use their existing
  selectors; a command group does not create an obligation to run unrelated one-off checks.
  The shared fix duties and the rule for skipping another game's rows use the source relation too.
- **gss-poll-fix-reruns-only-related-checks.** With each check standing on `faba43d998~1`, the relation to
  `faba43d998` names 159 checks and keeps 75 untouched. An unreadable walk adds no check to those 159 reruns.

## Limits

A valid site repair can invalidate every scene that shared the faulty site. Declarations can be broad.
A command without row selection can perform extra work. The cover study measures alternatives but changes no policy.
