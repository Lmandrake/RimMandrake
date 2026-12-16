# Whole waste read: bundle_replay.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 54.
Read all 587 lines (32,423 bytes) at origin/main `1155d42336acc92b004f80c33bf82211badb3dcc` on
2026-12-16 between 07:27 and 07:31 PST, by detached waste worker w5 on the Work Desktop (macOS). Source SHA256:
`8330bfc0268e098f520eb462bd0d843881c7ca7b958472b37d1bf8474a7ff47a` (equal to origin/main's blob).

## Before the read

The newest clean record was `infrastructure/state/code_review/BENCH.jsonl:5498` (2026-11-28), dated before the
rule date. The flag at `infrastructure/state/code_review/flags/BENCH.jsonl:161` (2026-11-29) is still debt. This read
does not clear the flag and does not declare the component CLEAN. No `reads/` report covered the file.

## Recurring callers

The queue's timer chain (`rm-clone-return.timer` → … → `control_settings.py` → `bundle_replay.py`) is not an
import path. `control_settings.py:796` names `bundle_replay.py` only inside the evidence string of the
`ticket_lane.bundle_hold_h` declaration. A search of `src` and `infrastructure` for `import bundle_replay` /
`from bundle_replay` finds only `selftest_kind_bundles.py:12` and `selftest_bundle_hold.py` (six local imports).
No `.service`, `.timer` or shell script names the file. The file has no timer, landing, launch or store-loop caller.
The only recurring callers are those two selftests, which run when a check that reads them runs. Every waste
finding below is therefore polish by the method's "Where it counts" rule.

## Measurements (macOS, control store restored from `acts.jsonl` into a temporary db)

- `bundle_replay.py` (default replay): 0.19 s wall. `--sweep`: 0.49 s. `--live`: 0.30 s. `--live --sweep`: 1.46 s.
- A `--live --sweep` loop (5 rules × 7 holds = 35 `replay_live` calls over 1,291 arrivals) called
  `list_dispatch.load_cfg` 35 times through `review_rx()` (once per call) and `_day` 11,178 times. The time of 35
  `load_cfg` calls was measured separately at 0.219 s, or 6 ms per call.
- `selftest_bundle_hold.py`: 1.08 s, PASS (0 failed). `selftest_kind_bundles.py`: 0.94 s, 8 PASS.

## Findings

- **Config re-read in a sweep, wasteful, polish.** `review_rx()` calls `LD.load_cfg()` on each `replay_live` call:
  35 reads in one `--live --sweep`, 0.21 s of a 1.46 s run. `main` already holds `cfg`. A person runs this path by
  hand, and no timer runs it. Polish; no change made.
- **`_day` builds a ZoneInfo datetime per bundle, wasteful, polish.** There were 11,178 calls in the 35-replay
  sweep, all of them on the hand-run path. Polish.
- **Unused `import time` (line 34), dead, polish.** An AST walk finds 0 `Name` uses of `time`. A search finds no
  `bundle_replay.time` / `R.time` / `replay.time` reference in `src`. A trial removal kept both selftests green.
  The removal was reverted because the line is not on a recurring path, so it does not pay for a fresh read.
  Polish.
- **Unbounded growth: none.** The module writes only `LIVE_ARRIVALS`, through `--build-live`, which runs once and
  is frozen. It appends to no store.
- **Two deciders of one fact: none found.** `live_route`, `replay` and `replay_live` deliberately model the lane's
  routes over recorded fixtures. They call the real `work_bundle.system_of`, `group`, `hold_systems` and `urgent_why`
  and do not copy them. `kind_tick` calls the real `list_dispatch.decide`.
- **Stale requirement: none proven.** `RULES` holds the rule variants of 2026-11-27, which the frozen-fixture replay
  of those days compares. `PAST_WAIT_S` replays the 24-hour wait of 2026-11-23 to 27, as the docstring states.
  `selftest_bundle_hold.py` reads both, so their age alone does not prove dead code.

## Tests before and after

No code changed. Both selftests passed on unchanged origin/main with no `RM_CONTROL_DB` set.
A trap is filed as a lesson: with `RM_CONTROL_DB` set to a store restored from `acts.jsonl`,
`selftest_bundle_hold.py` fails 9 cases on unchanged origin/main. The restored store carries the live Claude pause,
"until after the system account reset, Wed 2026-12-16 12:00 PM PST", and the hold cases read `off`. These failures
come from the environment and are not a fault of this file.

## NOT READ / COULD NOT LOOK

- `--lane` and `--build-live`: COULD NOT LOOK. Both read `ticks.jsonl` and the bundle store under the dispatcher state
  root (`/mnt/d/...`), which does not exist on this Mac (`FileNotFoundError`).
- `--kind --day 2026-12-02`: COULD NOT LOOK. There is no bundle store here (it printed UNMEASURED, rc 2).
- The live store sizes of `ticks.jsonl` and `work_bundle/bundles/*.json`, which `live_lane` reads whole on each call
  (`build_live` calls it three times): NOT READ. These are hand-run, one-time paths.
- Imported modules (`work_bundle`, `list_dispatch`, `list_effect`, `kind_bundles`, `model`) were not read under
  this position.
