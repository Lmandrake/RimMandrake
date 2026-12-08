# RIMMANDRAKE_RUN_ARCHMAGI_SELFTESTS_READ_CRYSTALLIZED_ROLE_PAGES

## spec

Commit 69de976285 rewrote the 24 role pages in `src/RimMandrake/rimflow/roles/` and the two trap files in `infrastructure/state/facts/`. The work was done on the Work Desktop (a Mac). The note `docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md` lists what nobody ran: Archmagi has not run its copy of the selftests; 12 selftests are red on macOS for lack of `/proc`, `/mnt` or an environment variable and ran nowhere that they can pass; `selftest_ops_watch.py` timed out after 1800 s on the change of the away clock to 20 minutes, so its result is unknown. The commits of the away clock are 3185c3eebb and 8cea844fe1.

This ticket does two things on Archmagi. First, run each selftest that names a file of commit 69de976285, 3185c3eebb or 8cea844fe1, and `selftest_ops_watch.py`. Class each red reading: the page is wrong, the test is wrong, or the machine is the cause; fix it in the same run, test first. Second, read the diff of each role page against the code of its role: the launcher, the gate or the tool that the page describes. Report each rule that the page lost and each line that is false against the code, and restore or correct it.

## verify

`python3 src/RimMandrake/Utils/run_selftests.py --only <the selftests that name a changed file>` on Archmagi, and `python3 src/RimMandrake/Utils/selftest_ops_watch.py` in a quiet clone with no deadline shorter than ten times its longest measured run.

## criteria

- Each named selftest has a reading taken on Archmagi: PASS, or FAIL with its class and its fix. A selftest that gave no reading is recorded as UNMEASURED with the cause.
- `selftest_ops_watch.py` has a PASS or a FAIL, not a timeout.
- Each of the 24 role pages has one line in the result: no loss found, or the losses and false lines with their repair commit.

## refs

file: src/RimMandrake/rimflow/roles/builder.md
file: src/RimMandrake/rimflow/roles/conductor.md
file: infrastructure/state/facts/tool_traps.md
file: infrastructure/state/facts/instrument_traps.md
file: docs/crystallize/REVIEW_BEFORE_DEPLOY_2026-12-08.md
