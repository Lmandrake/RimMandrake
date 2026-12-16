# Whole waste read: stations_040.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 247.
Read all 259 lines (15,133 bytes) of `src/RimMandrake/GimmeSomeSlack/review/stations_040.py` at origin/main
`064b799a3e92a60f985c789570316656f385d4b0` on 2026-12-16, by the detached waste worker w1 on the Work Desktop.
Source SHA256: `2851608eba69a8fff820113a91f982c93fba27e1d4ec35da3f0369503783d839`.

## Before the read

The file exists on origin/main; its newest commit is `cd5c433484`. The older review is the flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:609` (2026-12-10, Station 49 passed with the strips reversed);
no reads/ report and no clean record dated after 2026-12-11 covers the file. That flag stays debt: this
historical waste read neither clears it nor declares the file CLEAN.

## Callers

- No timer. The queue's static timer chain for this file is empty (`queue.json` position 247, `timer_chain: []`).
- `src/RimMandrake/GimmeSomeSlack/review/walk_save.py` imports it and calls `configure_walk` and `stage` once per
  walk-save build; that build runs by hand when a GimmeSomeSlack walk save is rebuilt. The current
  `design/concepts/GimmeSomeSlack/version/walk_stage.json` loads a standing save and does not name this file
  (search for `stations_040` and `walk_save.py` in the walk_stage files: no hit in GimmeSomeSlack's).
- Its own command line (`<out dir> [--no-stage | --stage-only]`), run by hand on a held bridge.
- Tests: `selftest_stations_040.py` and `src/RimMandrake/Utils/selftest_walk_order.py`.

So no path in the method's "where it counts" list (timer, landing, launch, loop over a store) runs this file, and
every waste finding here is polish at most.

## Measurements

One `stage()` run against a counting fake bridge (all plots free, all anchors present), taken in this clone:
60 bridge calls and 582 game ticks advanced in 8 advances: list_things 6, destroy_batch 6, build_batch 8,
set_terrain_batch 4, map_commit 3, set_fog 3, set_roof_batch 3, battery_set 3, AerialProbe `census` 2,
`set` 5, `link` 3, `cut` 3, `defaults` 1, `poll` 1, probe 1, ticks 8. The live game's wall time per call:
COULD NOT LOOK (no game on this Mac).

## Findings

- **Wasteful work: none significant.** The two `census` reads in `stage` are separated by new masts being built,
  so the second answer differs; `read` takes its own census after staging, also changed state. Each `list_things`
  answers a different rect or def. No subprocess, no store read, no loop-invariant recomputation found.
- **Clock advances (live-test shape 3), polish.** The longest advances are 300 ticks (`stage`, station 51: smoke
  dissipation before the walk save pauses) and 260 ticks (station 50: liquid sources rebuild on the aerial sweep).
  Both name their reason on the line and are under the 2,500-tick line of `live_wait_lint.py`; the file is not in
  `LIVE_GLOBS`, so the lint does not read it. Shortening them would shorten a clock advance: not a small fix, not made.
- **Growth with no bound: none.** The file writes one `stations_040_rows.json` per run into the given out dir,
  overwritten, and reads no store.
- **Dead code: none.** `configure_walk` is called by `walk_save.py:28`; `--no-stage` and `--stage-only` are on the
  documented command line; `rows` is cleared and read by `walk_save.py:158,176`.
- **Two deciders of one fact: none found.** `plot_free` decides only this file's plot check.
- **Stale requirement: none found.** The docstring's "walk_stage.json's rebuild step" comment on `--stage-only` describes
  a mode the current GimmeSomeSlack walk_stage.json does not use (it loads a standing save); the mode is still a
  documented hand-run option, so this is not a retired requirement.

No code changed.

## Tests

Before and after (no change): `python3 src/RimMandrake/GimmeSomeSlack/review/selftest_stations_040.py` rc=0
(`PASS station 49 + walk run 2/3/5 staging`); `python3 src/RimMandrake/Utils/selftest_walk_order.py` rc=0
(`PASS six walk-order promises`).

## NOT READ

Live bridge wall time and the game's own cost per call (no game on this Mac: COULD NOT LOOK). The called helpers
(`validation.py`, `validation_aerial.py`, `modcheck/reviewmap.py`, `walk_save.py`) were read only at their call
sites, not as whole files. Whether the flagged Station 49 promise is now kept was not judged.
