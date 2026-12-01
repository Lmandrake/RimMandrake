# RIMMANDRAKE_REPAIR_TWO_RED_PUBLISH_CHECKS_REFUSED_A_LANDING

## spec

Two of the 323 publish checks are red on main. `./publish` refused a real landing twice for them on 2026-12-01 (the run
on `RIMMANDRAKE_FIND_WHAT_DROPPED_REVIEW_RECORD_LINE_DISPATCH_CLONE_STUCK`).

- `src/RimMandrake/rimflow/selftest_router_sim.py` crashes with an uncaught `FileNotFoundError`. The trace ends in
  `router_sim.py` line 149 (`codex` calls `R.codex_reading(self.now)`), inside the mutant `codex-stale`. A Claude run
  reports that the test passes when it runs alone.
- `src/RimMandrake/rimflow/selftest_stage_host.py` fails its case `a-remote-run-keeps-its-mod-and-stage`. A Claude run
  reports that the case also fails on origin/main and prints a negative wall time.

Class each red first: the code is wrong, the check is wrong, or the live state of the machine is wrong. Repair the
cause, test first. Do not loosen, skip or delete a check to make it green. No landing skips the publish checks.

The work runs as the Codex job `red_publish_checks` (unit `rm-codex-job-red_publish_checks`), which also lands the
waiting commit 972b2b64371 of the item above.

## verify

Run `/mnt/d/ClaudeWork/rimmandrake/scratch/run_pipeline_checks.sh` on main after the landing. Seen RED at 1:34 PM PST
2026-12-01: 321 PASS, 1 FAIL, 1 CRASH of 323 (log
`/mnt/d/ClaudeWork/rimmandrake/scratch/router_post_land_pipeline_checks_20261201.log`).

## criteria

- Both checks read PASS in one full run of the 323 publish checks on main, and that run's RESULT line reads GREEN.
- Each repaired check was seen red on a planted fault and green on the real code.
- The fresh reader of each code fix is filed.
