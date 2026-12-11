# Waste and rot: `src/RimMandrake/rimflow/list_dispatch.py` (the ticket scheduler)

Read whole (6,141 lines) on 2026-12-11 against `roles/code_review.md` §Waste and rot. Nothing was changed.

## What the program is for

- **Gather**: read the ledger, run records, bundles and host facts, so that each ticket has one current state.
- **Decide**: one row per ticket (close, wait, held, launch), so that no ticket waits on a hand.
- **Act**: launch helpers or bundles, close tickets whose check holds, unblock, name old tickets, so that the list drains.
- **Bind the router, the pauses and the room gates**, so that a start respects providers, stops and machine load.
- **Publish** `reading.json` and Needs Conductor lines, so that a person or alarm sees why a ticket sits.

## One dry tick, measured

The code of the dispatch clone, run in a transient unit with the timer unit's 2G limit and Nice 10, `tick` without
`--apply`. Waiting-start state and bundle store were scratch copies. Probe:
`/mnt/d/ClaudeWork/scratch/list_dispatch_waste_read/probe/`.

**The lane was switched off** (`pipe off family:list_dispatch`, ct_000932, 2026-12-10 8:55 PM PST), so this tick ran
0 checks and could launch nothing: 176 rows, 85 `off`, 56 `walk_wait`, 32 `mod_work`.

| reading | value | how taken |
|---|---|---|
| wall / CPU / peak, unprofiled | 45.9 s / 22.7 s / 1.9 GB | `systemd-run --wait` |
| largest single process | 764 MB | `/usr/bin/time -v` |
| `gather` | 34.7 s | wrapped call (cProfile run, 56.7 s whole) |
| router child `work_router.py plan` | 17.0 s | same |
| host facts over ssh | 8.6 s | same |
| account gate | 4.0 s | same |
| `decide` (the whole decision) | 0.07 s | same |
| ledger: 5 `model.read` + 2 folds | about 16 of 22 s own CPU | thread CPU per wrapped call |
| timer runs, last 24 h | n 144, median 91 s, p90 212 s, max 474 s wall | user journal |

Peak memory is a sum of things alive at once [memory sampled every 0.5 s]: the parent's Python (up to 710 MB), the
router child beside it (about 300 MB), file cache (160 MB) and kernel slab (up to 460 MB). The cgroup rose by 544 MB in
1.5 s while the parent's own memory did not move; by timing, that is the walk of every pool clone.

**Lane-on dry tick** (the same probe, the family switch ignored inside the probe process only; 8:03 AM PST): wall 95.6 s;
service CPU 27 s and peak 1.4 GB. 70 checks took 36.8 s, 21 of them run; the router child 20.7 s for 21 bundles (24
tickets); `gather` 74.1 s; host facts 8.7 s; `model.read` 6.6 s. Checks run in scopes of their own (`list_effect.py`
L165), so systemd's CPU and memory figures leave them out: this process's children used 74 s CPU and the largest was
1,277 MB. 18 of the 70 checks record no reads, so no result of theirs is kept.

## How often one run reads each store

**Ledger (65 MB, 113,439 lines): 10 whole reads**, 9 in the process and 1 in the router child.

| # | call site | why |
|---|---|---|
| 1 | L4210 `LE._world` | the World and `Openings` |
| 2 | L4303 → `visit_first.ledger` | a second read and fold, though `w.items` was passed in |
| 3 | L4344 | `ended_runs` |
| 4 | L4429 | `cited_live`, `refusals` |
| 5 | L4096 `onboard_facts` | `refusals`, `ended_runs` |
| 6-9 | `visit_first.road_back` → `maturation.py` L7547, L7589, L7678, L7702 | four private line scans |
| 10 | L772 child | the router's own read |

An applied tick can add L3462 (`_read_next`) and one per `cli.py` act.

| store | reads in the dry tick |
|---|---|
| `handoffs.jsonl` (2.4 MB) | 5 whole (L1643 twice, L1702, L1708, L4200) |
| work-bundle store (915 files) | 1 whole (L4406) |
| run records (`detached/`) | 1 listing and 256 record reads; an applied tick adds all 2,712 records (L5017) |
| `state.json` (2.9 MB) | 1; written once per applied tick and once per routed send (L1446) |
| account usage (3.7 MB) | 4 |
| control store | 1,513 `setting` calls, 836 `blocked` calls |
| kept check results | 0 off; lane on: 70 checks, 10 kept, 20 answered in process, 21 run |

## Findings

### wasteful (caller: `rm-list-dispatch.timer`, every 10 minutes)

- **The router plans an empty list** (L5659, L763). `ready_bundles` returned `[]` and the child still ran: 17.0 s in the
  tick, 23.6 s and 320 MB alone, 4.7 s CPU, answer 0 rows (304 bytes). With 21 bundles it took 20.7 s, so the cost is
  nearly all fixed. Smallest fix: when the bundle list is empty and
  `router.waiting_starts` is off, take `{}` as the routes and start no child. The child's admit step also thaws frozen
  review units, so keep it while the waiting state holds one.
- **The ledger is read 10 times** (table above). `model.read` alone: 5 calls, 9.0 s. Smallest fix: run `tick` inside
  `tick_scope.scope()` (landed by `9c1f6feefcf`) and give `visit_first.Waits` a `ledger_fn` made from `w.items`.
- **Reap reads every run record** (L5017): 2,712 records opened, 10.1 s wall (1.25 s CPU), to look at 474 lane records.
  Applied ticks only. Smallest fix: skip the records that `RECORD_CACHE` already says ended.
- **A switched-off lane still gathers everything**: with the family off, 0 of 176 rows can launch, and the tick still
  runs the router child, 12 ssh calls, the account gate and the clone walk (about 31 s of waits). Smallest fix: read the
  family switch before `host_facts`, `_pool`, `account_gate` and the router.
- **`host_facts` runs `read_facts` for one field** (L641): 7 ssh calls to use `account` only; 2.7 s. Smallest fix: call
  `account_live.read` over the same door.
- **`_pool()` walks every clone** (L3318): 9 `find` processes, 1.1 s, and the memory step above. Smallest fix:
  `pool_reading(risk=False, cached_sizes=True)`, and ask only when a row would take an Archmagi slot.
- **`readiness_texts` starts 18 `git` processes** (L2936 → `pipe_off_end._git_time`), 1.0 s, to pick 3 mods' newest
  file among 9. Smallest fix: one `git log` and one `git status` for all of them.

### unbounded-growth

| store | size now | added in a day | read whole by | smallest fix |
|---|---|---|---|---|
| ledger | 65 MB | 1,270 lines | 10 sites | the shared index (below) |
| bundle store | 915 files, 1.45 MB; 2 live, 4 gated | 27 | L4406, 2.5 s; `overlay` then asks 252 ended units whether they live | skip `live()` for a finished bundle; archive old ones |
| `state.json` | 2,532 ticket entries, 1,297 empty; 477 `codex_lane` items (1.9 of 2.9 MB), 413 `whole_returned` | COULD NOT LOOK | each tick | no empty entry at L5364; drop closed tickets |
| `handoffs.jsonl` | 1,618 lines, 2.4 MB | 348 lines | 5 times a tick (0.3 s) | one read passed to all five |
| run records | 6,566 `.json` of 17,286 files | COULD NOT LOOK | reap, L5017 | the reap fix above |

### dead

- `ENDLESS_END` (L3605): `git grep` finds one user, the one-off `design/specs/2026-11-26-testless-tickets/testless_census.py`.
- `"other_live": 0` (L4212, L4528): written, read by no production code (`git grep`: only fixtures and replays pass it).
- Unused parameters (AST scan): `gemini_slots_full(cfg)`, `block_wait_step(cfg)`, `no_home_cands(now)`,
  `onboard_facts(cfg)`.

### duplicate-decider

- **Is a ticket ready**: `ready_bundles` (L1036-1222) restates the gates of `_decide` (L1868-2381). Inputs where they
  differ: `claude_pause` on (offered to the router; `_decide` reads `off`, L2435) and a climb conflict (offered;
  `climb_tried`, L2378). Smallest fix: one gate function that both call.
- **Is there room**: L2475-2521, `room()` L2708 and `free_room` L5850. `free_room` takes no account gate, so with the
  Archmagi account refused it still reports a free Archmagi slot to `idle_room` (predicted from the source, not seen).
  Smallest fix: one room function.
- **Pacific time**: `pac()` uses a fixed UTC-8 (L137); `set_pause`, `main` and `visit_first` use the zone. From
  2027-03-14 each time that the lane prints is one hour early. Smallest fix: `ZoneInfo("America/Los_Angeles")`.

### stale-requirement

- `GAME_LIFT` (L3102), printed on every row that the game pause holds, says to `./publish list_dispatch.json`. Retired
  by the control store: "pause %s in the control store (%s, rev %d); it binds immediately" (L6107).
- The file-based pause writers: `set_pause`, `_file_pause_setting`, `_file_game_pause_setting` and the branch at
  L6110-6123, about 65 lines. Since the same move, only tests that override `CFG_PATH` reach them.
- The unit file `rm-list-dispatch.service` still offers `"enabled": false` in `list_dispatch.json`; the switch is
  `ticket_lane.enabled` (ct_000497).

## What a shared current-state index would remove

The item `RIMMANDRAKE_DISPATCHER_TICK_READ_THE_HISTORY_ONCE_A_TICK_AND` holds one note (a lint), and its work landed as
`9c1f6feefcf`: `tick_scope.py` (one read per tick) and `ledger_index.py` (the shard lines that `maturation.py` asks
about, kept across ticks). Neither is a current state per ticket.

- **Adopting the scope now** removes reads 3, 4, 5 and the parse in read 2, and turns reads 6-9 into index questions.
  Left over: one parse and two folds a tick (`replay` with an observer is not shared), plus the child's read.
- **A current-state index per ticket** would also remove L4210's fold, `Openings` (about 70 lines, which moves into the
  index), `ended_runs`, `refusals`, `cited_live`, `_read_next`, the `visit_first` fold and the router child's read. The
  index must keep what `Openings` keeps: last own event, window openings, owner answer, split stamp, filer, block time,
  drop reason, lane-cause events.
- It would remove nothing of the host ssh, checks, bundle store, run records, clone walk or account gate.

## The three fixes that save the most

1. **No router child for an empty bundle list, and no launch-room work while the lane is off**: about 31 s of the 46 s
   switched-off tick (router, host facts, account gate, clone walk) and about 300 MB beside the parent. A few lines in
   this file. It saves nothing on a lane-on tick with bundles.
2. **Read the ledger once** (`tick_scope.scope()` and `ledger_fn`): about 4 of 5 parses and 1 fold gone, so about 8 s
   CPU and some hundreds of MB [guess ~60%: read time measured, saving not run].
3. **Reap from the record cache**: about 10 s of each applied tick (10.1 s measured for the full read).

On a lane-on tick the largest single cost is the checks (37 s), which `check_once.py` and the tickets own, not this
file: giving the 18 unkept checks a recorded read set is the next thing to measure.

## Outside the five kinds (seen, not fixed: this job's order was to change nothing)

- **A dry tick writes live state.** It runs `work_router.py plan --admit` (L767), which saves `waiting_starts.json` even
  with waiting starts off (the scratch copy was rewritten at 7:57 AM PST). The page promises
  `a-dry-tick-writes-nothing`. Smallest fix: pass `--admit` only on an applied tick. My dry ticks also refreshed three
  reader caches (`machine_load.json`, `rules_last_good.json`, `codex_readings_cache.json`).

## Polish

- COULD NOT LOOK: the cost of each single check, which check used 1,277 MB, and an applied tick (it writes live state).
- `_shipped()` loads the whole settings again at each default (L356); `brief_text` writes "at most 2" runs by hand
  (L4562); `_call_router_plan` inspects the signature for old test fakes (L778).
