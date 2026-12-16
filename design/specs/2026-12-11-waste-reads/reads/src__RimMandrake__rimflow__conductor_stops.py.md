# Whole waste read: conductor_stops.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 99.
Read all 342 lines (16,670 bytes) at origin/main `d3a67451e5a143c8a7229009224d4cebf3e5a3ff` on
2026-12-16 by detached waste worker w5 (Work Desktop, macOS). Source SHA256:
`735122e243c433a59c5caf87be4477578657534aebe0d5af3a41c55ceb706cd9`. Newest source commit:
`73c3cea929260c461c1255a4ded7104a7331bf96`.

## Before the read

No report in `reads/` and no clean `code_review` record dated after 2026-12-11 covered this file.
The older record is the flag at `infrastructure/state/code_review/flags/BENCH.jsonl:61` (2026-11-27,
a no_bundle why cut); this read neither clears that flag nor declares the component CLEAN.

## Recurring callers

- Queue's static timer chain: `rm-clone-return.timer` -> `detached_helper.py` -> `cli.py` -> this module
  (`cli.py queue --owed` imports it lazily; `load()` and `asks()` run only on that view).
- `seat_restart.py::_compact_owed` calls `load()` and `asks()` once per wake summary.
- `lane_sweep.py` (simulation checks) calls `rows()` per simulated tick; `tick_sweep.py` calls `load()` and `rows()`
  in its plants; `idle_assets_check.py` (`rm-idle-assets.timer`, every 30 min) uses only `reading_path()`.
Enabled timers and executed branches were not measured (macOS: no systemd).

## Findings

- **`rests()` reads every concept folder even when no row needs it, wasteful, polish (not significant).**
  `load()` calls `rests(root)` before it knows whether the lane reading has any `mod_work` row. Measured here:
  51 concept folders, 51 open attempts (19 `stage_record.json` exist, 3 read `passed`), median 2.56 ms, max
  11.08 ms over 20 runs. A reading with only a `stopped` row still made 51 opens. At one view per wake or per
  30-minute firing this is milliseconds; a lazy read would add a second code path for no measured gain. Listed.
- **Unused parameter, dead code, polish.** `sort(..., item=None, ...)` accepts `item` and never reads it
  (1 parameter; `main` and 3 selftest calls pass it). Harmless; listed, not removed, since removal touches the
  selftest's call shape for no runtime gain.
- **Two deciders, retired requirement, growth: none found.** `KINDS`/`NOTICED` hints are the single source for
  rows; `READING_STALE_S` is mirrored as a number in `idle_assets_check.py:31` (`STALE_S = 3 * 3600`) with a
  comment naming this constant: two copies of one fact (count 1). That copy is in the other file and is
  that file's read; listed here only as a pointer.
- The limits (`REST_S`, `READING_STALE_S`, `PUBLISH_DEADLINE_S`, git `timeout=30`) each name their danger and
  evidence; none ends work early. No change.

No significant finding (none on a timer, landing, launch or loop path with a measured cost) had a local fix
that the method calls for; no code changed.

## Tests

`python3 src/RimMandrake/rimflow/selftest_conductor_stops.py`: ALL PASS (7) at the read sha. No code changed,
so no after run is owed.

## NOT READ

- The live lane reading: `reading_path()` resolves to `/mnt/d/ClaudeWork/rimmandrake/dispatcher/list_dispatch/reading.json`,
  absent on this Mac; `load()` returned `could not look: ... FileNotFoundError`. Live row counts and the cost of
  `asks()` (which replays `owner_queue.needs_you`) on the real ledger: COULD NOT LOOK.
- `sort --to lane|next` was not run (it publishes); its git subprocess cost was not measured.
- `owner_queue.py`, `mod_work.py`, `fleet_mods.py`: callees, outside this file's read.
