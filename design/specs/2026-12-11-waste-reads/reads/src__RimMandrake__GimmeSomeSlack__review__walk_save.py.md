# Whole waste read: walk_save.py (GimmeSomeSlack review)

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 284.
Read all 197 lines (10,084 bytes) of `src/RimMandrake/GimmeSomeSlack/review/walk_save.py` at origin/main
`f5b29453970be485c82bf469e4f35d95a00da017` on 2026-12-16 on the Work Desktop (macOS). Source SHA256:
`43b84aecb81001da74d1fe1057195e0ccc57f4a1a066792e0aab5b13bc0250b7`.

## Before the read

The source matched origin/main; its newest commit is `e7dcbe9e3f` (2026-12-15). The newest clean record is
`infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:4081` (2026-12-10). The later flag at
`infrastructure/state/code_review/flags/BENCH.jsonl:623` (2026-12-10, refused terrain reset) remains debt;
this historical waste read neither clears the flag nor declares the component CLEAN. No `reads/` report or
clean record after 2026-12-11 covered the file.

## Callers

- queue.json gives an empty `timer_chain`. No `.timer`/`.service` file, rimflow module or Utils module imports
  or runs it (grep of `src` and `infrastructure`).
- `design/concepts/GimmeSomeSlack/version/walk_stage.json` `rebuild.steps` loads
  `GSS_040_GROUPED_WALK_20261215_072004` and runs `wall_feed_station.py`, not this file. The config's `why`
  names `review/walk_save.py --fresh-map` as the hand route to a fresh map only.
- `src/RimMandrake/Utils/selftest_walk_order.py` imports it (lines 89 and 200);
  `selftest_stations_040.py` reads its source text.

So the file runs only when a person or worker stages a fresh GSS walk map by hand. By the method, waste here is polish.

## Findings (all polish; no fix owed)

- **Bridge calls per staging run, counted.** 15 `bridge.call` sites and 12 `bridge.ap` sites in the source; the
  reset loop adds 10 strip destroys (`_clear_strip_rects()` returns 10 rects of 250x25). Fixed tick advances total
  240 (3, 200, 2, 35) plus whatever the station modules advance. This is one hand-run staging run; it is not a loop
  over a store. Polish.
- **Two map-wide Filth destroys (lines 95 and 167), counted 2.** The second runs after the station staging and
  about 1,300 ticks of other stations, when new filth can appear. Not shown to be redundant. Polish.
- **`wireWorkIsJob=false` set twice (lines 142 and 153), counted 2.** Not redundant: `stations_030.stage_pump`
  calls `B.ap("defaults")` (stations_030.py:203) between them, which resets the setting.
- **`lamp_rows` (line 110) collects rows that nothing reads, counted 1 discarded list.** The rows of
  `scene_rows.wall_lamp_looks(..., phase="stage")` are dropped; faults of that phase do not reach the
  `faults` check at the end. Dead output on a hand-run path. Polish (a fix would change what the staging check
  reads, so it is not small).
- **Hard-coded 250 map extent in 7 literals** beside `MAP_SIZE = 250`. Two sources for one fact. It is not wasteful
  at runtime; it is a rot risk only if the map size changes. Polish.

No dead function, retired requirement or growth with no bound was found: the file keeps no state and writes one
`walk_layout.json` per run into the caller's out folder.

## Tests

Before (unchanged origin/main, no code change, so before = after):
`python3 src/RimMandrake/GimmeSomeSlack/review/selftest_stations_040.py` rc 0 (`PASS station 49 + walk run 2/3/5 staging`);
`python3 src/RimMandrake/Utils/selftest_walk_order.py` rc 0 (`PASS six walk-order promises`; it also prints one
`COULD NOT LOOK 49 dead switch opened` row from its own probe fixture);
`python3 src/RimMandrake/GimmeSomeSlack/review/selftest_walk_battery_lookup.py` rc 0.

## NOT READ

- The live staging was not run: no game or bridge on this Mac. Wall-clock time of one staging run: COULD NOT LOOK.
- The imported station modules (`human_review`, `stations_030`, `stations_040`, `station_048_rejoin`,
  `scene_rows`, `wall_feed_station`) were read only at the lines this file calls; they have their own queue entries.
