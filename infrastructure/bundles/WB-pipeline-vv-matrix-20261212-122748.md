# WB-pipeline-vv-matrix-20261212-122748 (pipeline:vv_matrix)

Unit: rm-detached-bench-ops-vv-matrix-repair-vahx-1797078485, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| OPS_VV_MATRIX_REPAIR_VAHX | REAL | closed (closed at b6611aa1e7, the guard test's latest commit) | 7f4bb05f72 (fix + guard extension), ec09323986 (fresh-reader repair) | rm-vv-matrix.service on Archmagi 2026-12-12 05:10-05:58 PST: VERDICT PASS, vv_matrix_reading MEASURED 0 |

Group 1 (one cause): 5cf5a121c5 moved retention's cm-to-dL conversion out of `SyncParams` into `RetentionFromSettings()`.
Two FlowWorks SelfTest source laws (BlindCycle3Checks `Sheet_every_setting_reaches_the_kernel_and_its_own_inflow`,
BlindCycle4Checks `Sheet_settings_reach_the_kernel_in_its_units`) regexed `SyncParams` alone and went stale. The class guard
`src/RimMandrake/Utils/selftest_flowworks_source_patterns.py` did not see them: it did not read `Body()`-bound text or
`Regex.IsMatch`. It now reads both, plus `Path.Combine` paths and lambda-shadowed names (2194 patterns, was 1246).
It is red on the pre-fix BlindCycle4Checks.cs and green at HEAD.

Context after group 1: 209448 tokens (GO ON).
Evidence: /mnt/d/ClaudeWork/scratch/vahx_1212/ (red.log, green.log, plant.log, after_read.log, redseen.log, guard_red_prefix.txt).
Not covered: patterns built by string concatenation (261 skipped uses) stay read only by the nightly vv matrix.
