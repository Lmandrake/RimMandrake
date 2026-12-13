# WB-item-RIMMANDRAKE-FIX-STANDARD-SCAN-FINDINGS-OF-LIST-DISPATCH-20261213-194829

State: done. 1 member (RIMMANDRAKE_FIX_STANDARD_SCAN_FINDINGS_OF_LIST_DISPATCH). Segment 1, 2026-12-13 11:49 to 12:50 PST,
detached unit rm-detached-bench-rimmandrake-fix-standard-scan-findings-o-1797191323 on SteveDesktop.

## At the start

`fix_status.py src/RimMandrake/rimflow/list_dispatch.py` read FAIL, 8 of 13 undecided. A Codex run of 2026-12-12
(rm-codex-job-c09c6d5f...) had fixed 5 and recorded 4: per-ticket-pause-settings-and-json-reparse was fixed at
2fc2bd172e with `t_scan_pause_reads_once_per_gather` but had no record.

## Groups

- game_paused duplicate decider: real (red: an unreadable intake ticket read off, not blind; game_work ran twice).
  Fixed at 022e28f76f, `t_scan_game_pause_has_one_decider`. The same commit repairs
  `selftest_mod_build_past_lane_switch.py`, whose 2-argument stubs had been broken since 2fc2bd172e.
- Waste findings, measured on Archmagi's live state and ledger, and on a dry tick of the live ledger here (314 s, 275 s
  of it check subprocesses): each fails Test 1. Three cheap ones were done under the polish rule, each in its own
  `polish:` commit with a red-then-green count test: ledger scans b0cf84d992, shipped settings aead628968, mod readings
  2d5f9da393. Two are not worth the touch (deepcopy and decide passes: under 0.5 s CPU a tick; ssh probes: ~4 s of idle
  wall a tick, 5.1 s of which is a PowerShell read that no fold removes).
- onboard_step cap: not reproduced (role_models refuses any builder model but opus or sonnet; both caps are set).

## Evidence

Record: `design/specs/2026-12-12-standard-scan/fixes/src__RimMandrake__rimflow__list_dispatch.py.json` (0583648c82);
`fix_status.py` reads PASS. Boundary entries: `design/specs/2026-11-23-list-dispatch/boundary.md` (5dfbfa2033).
Fresh read (Codex gpt-6.2-sol): no finding on list_dispatch.py; two test gaps in older tests, which it repaired at
84a75f1e97.
