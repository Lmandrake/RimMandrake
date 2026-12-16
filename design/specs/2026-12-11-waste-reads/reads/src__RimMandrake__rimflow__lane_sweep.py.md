# Whole waste read: lane_sweep.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 206.
Read all 650 lines (34,516 bytes) at origin/main `4f52ee052da5a8edde6f7bcf0c14fe3c9271bd1d` on
2026-12-16, on the Work Desktop (macOS). Source SHA256:
`a90f98a29853e6274be01014c531202ecba81e10c3163a781f8c988ddd03aebe`.

## Before the read

The source matched origin/main; its newest commit was `3f7e3689d09098ae68a1689a596a48e33d382153`.
The newest clean record for this path was `infrastructure/state/code_review/BENCH.jsonl:5459`, dated
2026-11-28, before the 2026-12-11 rule date. No `reads/` report covered the file, so the read was owed.
The queue's older flag stays as debt. This historical waste read does not clear that flag and does not declare the component CLEAN.

## Recurring caller

No `.timer` or `.service` chain reaches this file: the queue's `timer_chain` is empty, and a search of
`src/` and `infrastructure/` found no unit that names it. Its one recurring caller is the landing:
`./publish` runs `src/RimMandrake/rimflow/selftest_lane_sweep.py` whenever one of the declared inputs in
`src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_lane_sweep.py.json` changes. Those inputs include
`list_dispatch.py`, `work_bundle.py`, `left_open_continue.py`, `conductor_stops.py`, `model.py` and `detached_helper.py`,
so the selftest runs on many landings. A person can also run it by hand with `python3 lane_sweep.py`.

## Measurements

- The whole selftest took 43.9 s wall, 11.9 s user, 21.4 s sys and 64 MB max RSS (`/usr/bin/time -l`, macOS).
  The record in the pipeline test budget is 21.2 s, measured on Archmagi (Linux).
- One full sweep run under `cProfile` (ten regimes, 144 ticks each, 4,501 cases, 0 findings) took 31.0 s.
  The code in `lane_sweep.py` itself took little of it. `check` took 0.50 s for 1,440 calls. `Sim.world`
  (`model.replay` over the in-memory events) took 0.20 s for 1,532 calls. `split`, `conduct` and `counts`
  took 0.02 s or less each.
- The real `list_dispatch.tick` took 26.8 s of the 31.0 s. Inside it, `control.read` opened 16,297 SQLite
  connections: 11.4 s cumulative, 9.9 s in `execute` and 6.0 s in `close`.

## Findings

- **None significant in this file.** The file's own work per tick is one `model.replay` of a list of under
  100 events, plus loops over at most six tickets and their bundles. Over all 1,440 ticks it
  measures 0.7 s. That is not more work than the answer needs.
- **The sweep's cost lies in the code it drives, listed and not fixed here.** 16,297 control-store connections in one
  sweep (about 11 per tick) come from `list_dispatch.py`, `control.py`, `control_settings.py` and `role_models.py`.
  The sweep must run the real tick: replacing those reads with stand-ins would change what the check reads, and that
  is not a small fix. Those files carry their own waste reads.
- **macOS has no `/dev/shm`, polish.** `scratch_dir()` falls back to the temp dir on disk, so each control-store commit
  waits for fsync. That matches the 21.4 s sys share measured here. The selftest's budget and the landing checks
  run on Linux hosts where `MEMORY_DIR` exists, so this is not on a landing path that was measured. Recorded only.
- **Dead code: none found.** `LEFT_OUT`, `FILER_UNIT`, `CLEARS`, `MEMORY_DIR`, `_MEMO`, `told_of`, `PLANTS` and every
  plant branch each have a reader in this file, its selftest or `design/specs/2026-11-27-lane-bundle-sweep/boundary.md`.
  The search was `grep -rlw` over `src/` and the boundary folder.
- **Unbounded growth: none.** All the stores live in a per-regime temp folder that `run_regime` deletes. `_MEMO` holds
  at most one entry per (regime, plant, ticks) within one process.
- **Two deciders, retired requirement: none found.** The plants reproduce old code on purpose, so the sweep can be seen to find each fault it was built to find.
  They are not retired code.

## Tests

`python3 src/RimMandrake/rimflow/selftest_lane_sweep.py`: ALL PASS (43.76 s elapsed, 33.26 s CPU as the
selftest itself prints). No code changed, so there is no before and after.

## NOT READ

The callees named above were not read; their waste belongs to their own queue entries. Linux timing of the
sweep on Archmagi or SteveDesktop was not taken in this read (COULD NOT LOOK from the Mac: no `/dev/shm`). The
number of landings a day that run this selftest was not measured.
