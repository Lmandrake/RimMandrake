# Whole waste read: selftest_accept_router_model.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 218.
Read all 538 lines (25,182 bytes) at origin/main `67214039076fa9caa457d1714ed8b21df9f88c60` on
2026-12-16 by detached waste worker w11 (Work Desktop, macOS). Source SHA256 at read:
`17ecc246bf1c5b666534988ac2bacf683d825c45483c599df2c83870573fd5fc`; after the fix:
`0037156a03e33bd2a4c87f07217b0cf8f77be2b95dec4ca7b7ba856de067c1e2` (527 lines).

## Before the read

The file exists. The newest clean record is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:3717`,
2026-12-07; it predates the rule date, and no `reads/` report covered this file. The file is not flagged.

## Recurring caller

The queue records no timer chain. No module imports this file (`grep` over `src` and `infrastructure` for
`import selftest_accept_router_model` found none). Its one recurring caller is the landing: the
`pipeline_tests.d/tests/rimflow.selftest_accept_router_model.py.json` record makes `./publish` run it when
any of its seven declared inputs changes (`work_router.py`, `list_dispatch.py`, `gemini_lane.py`, `codex_lane.py`,
`effort.py`, `control_settings.py`, `whole_jobs.py`). Those inputs have 126 commits from 2026-12-09 to 2026-12-16
(`git log --since/--until -- <inputs> <file>`), so the landing path runs it often.

## Findings

- **Dead argument, dead, fixed.** `_snapshot(work_desktop=...)` and `_Harness(work_desktop=...)` built a
  Work Desktop machine row, but no scenario passed `work_desktop=True`. `grep -n work_desktop` found only the
  definition, the stored field and the pass-through (5 lines), and nothing imports this test. The 11 lines are removed.
  There is no new test: by the method, the existing tests stay green and the search shows no reference left.
- **Repeated config load, wasteful, listed (polish).** `_cfg()` calls `list_dispatch.load_cfg()` 12 times in one run,
  which opens the control store each time. cProfile: 0.116 s cumulative of a 0.83 s profiled run. Two loads
  return equal dicts and one `tick` leaves the dict unchanged (measured). One load plus `copy.deepcopy` (0.06 ms)
  would save about 0.1 s per landing run. This is polish because the saving is small and it adds shared state between
  scenarios that are independent now. Not done.
- No other wasteful-work finding: the whole run takes 0.54–0.79 s wall (`/usr/bin/time -p`, 3 runs), and most of
  the time is the real `tick`/`plan` code under test (control-store reads 0.33 s, imports 0.15 s), not this file.
- No growth with no bound: all state goes in one `tempfile.mkdtemp` folder, removed at exit, and
  `_fresh()` resets the two dirs between scenarios.
- No duplicate decider and no stale requirement: expected models come from `LD.pick_model` and `EF.level`/
  `EF.route_start`, not from a second copy. The `router_sim_cases.json` fixture the `order_router` scenario reads
  still exists and `router_sim.py` still uses it.

## Tests

Before (origin/main): `python3 src/RimMandrake/rimflow/selftest_accept_router_model.py`, rc=0,
`6 of 6 router-model acceptance scenarios passed`. After: rc=0, same 6 of 6.

## NOT READ

The seven input modules were not read; only the paths this test exercises were profiled. Whether the
`router.binds` and reservation promises match `work_router.py` today is the test's own job; the test passes.
Linux-only measurements (`/usr/bin/time -v` peak memory) were not taken on macOS: COULD NOT LOOK.
