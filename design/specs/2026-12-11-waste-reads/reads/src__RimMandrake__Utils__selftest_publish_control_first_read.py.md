# Whole waste read: selftest_publish_control_first_read.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 351.
Light pass (owner card 2026-12-16: finish at lower cost). Read all 83 lines at origin/main
`807a0aeac6358ace0187312fcf75ea05466c4ba8` on 2026-12-16 by detached waste worker w6 on the Work Desktop
(macOS). Source SHA256: `fafa7b95c02c94a2c724c3179810d693137628305db4d008904c00d53fcbb880`. No code changed.

## No recurring caller

Checked: no `.timer`/`.service` file under `src/RimMandrake/Utils/systemd` or `infrastructure/*/` names
this file; no hook in `.claude/settings.json` names it. It is registered in
`pipeline_tests.d/tests/Utils.selftest_publish_control_first_read.py.json` and
`pipeline_tests.d/pipeline_files/Utils.selftest_publish_control_first_read.py.json`, so `publish.py` runs it
at the landing door when its declared input
(`src/RimMandrake/rimflow/fixtures/settings/rimflow/list_dispatch.json`) changes — same shape as the landing
path noted a recurring caller in the queue-238 report (`selftest_accept_bundle_route.py`), not a timer/service.
A boundary page (`design/specs/2026-12-03-publish-control-first-read/boundary.md`) also names it as the test
for that page. Door-run record: `design/specs/2026-12-11-tests-earn-their-place/tests.tsv:322` — 66 runs,
median 0.028 s, max 1.48 s.

## Findings

No dead code: every import (`ThreadPoolExecutor`, `os`, `Path`, `sys`, `tempfile`, `Barrier`, `Event`, `patch`,
`treecheck_slots`, `control_settings`), function, and module-level constant (`C`, `READERS`, `WAIT_S`) is read
in the 83 lines. Nothing fixed.

## Tests

`python3 src/RimMandrake/Utils/selftest_publish_control_first_read.py`: PASS (all 6 concurrent readers saw
the seeded control store). No change was made, so one run was enough.

## NOT READ

`control_settings.py`, `treecheck_slots.py` (the modules under test) — each has its own queue entry. No
unbounded-growth, duplicate-decider or stale-requirement finding was checked for under the light pass.
