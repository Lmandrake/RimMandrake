# Whole waste read: scene_world.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 51.
Read all 732 lines (34,621 bytes) at origin/main `fbdbc3279424c6c075e9fbb92c9fc87b40d621ca` on
2026-12-16 by a detached waste worker on the Work Desktop (macOS). Source SHA256:
`c1dcf6becb303d516ca59484a3746cbf22104bd1947db62a6b294707f35e1eef`. Newest source commit:
`caf172178406fed42d7fa67df0bee32dcff3be74`.

## Before the read

The newest clean record was `infrastructure/state/code_review/BENCH.jsonl:5947`, 2026-12-03, and the
flag at `infrastructure/state/code_review/flags/BENCH.jsonl:393` (2026-12-05) remains debt. No reads/
report or clean record after 2026-12-11 covered this file. This historical waste read neither clears
the flag nor declares the component CLEAN.

## Recurring callers

The queue's static chain is `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` ->
`scene.py` -> `scene_world.py`. `detached_helper.py` names `scene.py` only in help text (line 194); the
timer runs `detached_helper.py return --all`, which does not import the scene library. The real recurring
path is inside a scene run: `scene.Session._trace` polls `RealWorld.read_trace` every `POLL_S` = 0.3 s for
up to `CLOSE_RECORD_S` = 20 s (up to 67 polls per run end); `_require_game_health` calls `game_health`
before each run; `save(..., append=True)` writes one receipt row per run. Other callers (lock, wanted,
canonical, git, stage files, relay) run once per scene open or close.

## Measured findings

- **Trace poll, measured, no waste.** A probe built five trace segments (four of 2,000 rows of earlier
  runs, one live, 1,999,016 bytes) and polled 67 times with a new row every fifth poll. The poll opened
  segment files 18 times in 67 polls (opens only for the live segment when its stamp changed, plus the
  first index of each segment); an unchanged poll cost 0.063 ms, a cold first read 10.0 ms. The
  `_TraceSegment` index reads only the grown tail. No finding.
- **`_import` path growth, measured, bounded.** 1,000 pairs of `_import` calls grew `sys.path` from 10 to
  13 entries (each directory once). No finding.
- **`_folders` per tier call, measured, polish.** `wanted(<tier>)` reads 81 About files in 0.048 s on each
  call; it runs once per scene open, off the poll loop. Not significant; listed only.
- **Duplicate deciders, listed.** `file_stamp` converts `X:\` paths by hand while `save` and `read_trace`
  call `game_paths.win_to_wsl`; the hand form drops the `[\\/]*` tolerance. Two spellings of one fact, one
  call site set (`scene_names.py:1243-1256`), not on a timer path. Polish, not fixed.
- **Dead code: none found.** Every public method has a caller: `relay_env`, `lock_child_env` and
  `serve_relay` (via `main relay`) are reached from the relay and tests; `judge_loaded` and
  `stage_loaded` from `scene.py:439` and `:505`.

No significant finding (none on a timer, landing, launch or loop path with measured waste). No code changed.

## Tests

Run before the read on unchanged origin/main: `selftest_bridge_relay.py` PASS (10/10),
`selftest_bridge_split_record.py` PASS, `selftest_scene_range.py` PASS, `selftest_scene_lock_with_owner.py`
0 failed, `selftest_game_watcher.py` 12 passed, `selftest_scene_identity_ignores_ledger.py` OK,
`selftest_scene_library.py` 71 of 72. The one failure, `test_open_refuses_owner_hold_under_an_inherited_take`,
is pre-existing on unchanged origin/main: its lock setup read a live `game:ArchSmall` pipe-off act
(ct_000035, 2026-12-16 07:26 PST) from the real control store, not the test's own. No re-run was owed
since no code changed.

## NOT READ

- The Windows branches (`os.name == "nt"`: the WSL lock child, UNC git, `RealBridge` socket) and the
  ENOMEM retry on `/mnt/c` 9p: COULD NOT LOOK on macOS (no WSL, no /mnt, no python.exe).
- `game_health`'s process list cost (warm PowerShell): COULD NOT LOOK on macOS.
- Growth of `scratch/scene_stages/` and `scratch/scene_runs/`: one file per stage save and one folder per
  run, no retention here; the live store is on Archmagi and was not measured. Daily growth: NOT READ.
