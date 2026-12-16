# Whole waste read: stage_map.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 52.
Read all 572 lines (32,972 bytes) at origin/main `dda1d962a70475e0bbaf59727a15331965a728b8` on
2026-12-16 by detached waste worker w12 (Work Desktop, macOS). Source SHA256 before the fix:
`3c298d36cea474c8c375e7b35db9934d324217581c786c2e6c80fe5c306d250a`.

## Before the read

The newest clean records are `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl` cleanCount 2 and 3,
both dated 2026-12-05, which is before the 2026-12-11 rule date. The flag of 2026-12-10 in
`infrastructure/state/code_review/flags/BENCH.jsonl` (a failed unfogAll could publish a fogged stage) is still debt.
This read does not clear that flag. No `reads/` report and no standard-scan finding covered the file.

## Recurring callers

Queue timer chain: `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py` → `scene.py` →
`range_live.py` → `stage_map.py`. `range_live.py:1438` calls `stage_map.outer(['make', ...])` only when no
reusable empty stage exists (`empty_stage_reusable`). `range_live.py:738` and `:773` also call `empty_map` and
`_clear_band` directly. Other callers are hand or proof runs: `prove_quiet_range.py:38`,
`bridgetools/prove_stage_map.py` (`make`, `register`), and the Ignition, ExplosiveKnockback and DirectSun scenes.
The timer chain is a static may-run path. No enabled timer was seen on this Mac (no systemd), so the firing rate
is COULD NOT LOOK.

## Findings

- **`pick_tile` had no caller, dead, fixed.** Search: `grep -rn "pick_tile"` over the repo (excluding `_pick_tile`
  and `pick_tiles`, which are other functions) found only its definition at `stage_map.py:254` and its selftest
  at `selftest_stage_map_terrain.py:141`, plus history records (the 2026-12-05 outside-reviewer log and an
  observed test log). `make` stopped using it when `settle_stage` (commit `fa80a69904`) took over tile choice through
  `_pick_near`. The fix deletes `pick_tile` (8 lines). The selftest's clamp-at-zero and search-above-home check now
  calls `_pick_near` directly, so the same behaviour stays covered on the live path.
  Its stop message ("no flat settleable tile ... within 2000 tiles") is still at `settle_stage`, line 414.
- **Repeated reads of the loaded maps, wasteful, polish.** Measured with the selftest's `StormWorld` fake through
  a settlement `make` that drops one storm tile: 60 bridge calls, 7 of them `maps()` reads
  (`jawa/set_current_map mapId=-987654`). Two pairs of adjacent reads with no step between them can return
  only the same list: lines 451/452 (the multi-map leave) and 475/476 (the green-room check). The other
  pairs have a generation or a drop between them. This is at most 2 bridge calls in a make that takes 53–150 s
  (the budget comments on lines 84 and 421), and a make runs only when no empty stage is reusable. The saving is
  far below 1 % of one make, so this is not significant, and the file was not changed for it.
- **`dry_sky` steps of 250 ticks, live-wait shape 2, polish.** At most 40 `safe_advance` parts each followed by one
  `weather_get`. The comment on line 318 says a forced Clear read dry within one step, so a typical make uses
  1 step plus the 500-tick margin. The step equals the null run's own interval (line 317). Not changed.

No duplicate-decider or stale-requirement finding met the evidence bar. `OLD_COMPANION` (line 139) supports
companions that do not have the undestroyables helper yet. That helper landed in `438f4b0669` and older companion
DLLs may still be deployed on the games, so this support is not stale. Its deployed state is COULD NOT LOOK from
this Mac. Unbounded growth: the file only writes the stage record and the fixture save, and it reads neither back
whole. No finding.

## Tests

- Before: `python3 src/RimMandrake/Utils/selftest_stage_map_terrain.py` → `PASS ... 15 of 15`.
- After: the same command → `PASS ... 15 of 15`. The dead-code fix removes a function, so there is no failing-first
  test to show. What shows the fix is the search above (no caller) and the repointed check, which passes on `_pick_near`.
- Neighbours, after: `python3 src/RimMandrake/bridgetools/selftest_prove_stage_map_rows.py` → `5 checks passed`;
  `python3 src/RimMandrake/Utils/selftest_scene_range.py` → `PASS quiet range boundary and adapter checks`.

## NOT READ

- `outer()` on WSL (`wslpath`, `python.exe`, `game_lock.py run`): could not run on macOS, COULD NOT LOOK.
- No live game or bridge was used. Live wall time per bridge call and the real number of `dry_sky` steps
  were not measured.
- How often the timer path reaches `make`: no systemd on this Mac, COULD NOT LOOK.
