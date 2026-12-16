# Whole waste read: scene_stations.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 154.
Read all 132 lines (7,116 bytes) at origin/main `45967501b7d234519993e3042cb6673afb41229c` on
2026-12-16, 09:08 PST, by detached waste worker w1 on the Work Desktop. Source SHA256:
`903f3b09b6a3042dc2c781f439203a52ca09fcae05e42778bd9a41af2c820fd7`. The source's newest commit is
`0b884ef3bf39093881629855abadd6db7f5bea2f`.

## Before the read

The older read is `infrastructure/state/code_review/OUTSIDE_REVIEWER.jsonl:1215` (2026-11-24). The newest
clean record, `infrastructure/state/code_review/BENCH.jsonl:5553`, is dated 2026-11-28, before the rule date.
No `reads/` report covered this file. The file is not flagged.

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` → `rm-clone-return.service` → `detached_helper.py`
→ `scene.py` → this module. That chain is a may-run path. The module runs only when a scene stages:

- `Stage.give`, `retire` and `to_json`: only from `scene_names.py::_take_station` (a scene's `s.stage`), once per
  station request, followed each time by one stage-file write and one live bridge clean of the station.
- `Stage.from_json`: from `scene.py::_stage_kind`, once per save load in a scene session.
- `Stage(...)` with `to_json`: from `stage_map.py` and `range_live.py`, once per stage save made.

No timer runs a loop over a store through this module.

## Findings

- **Exhaustive cell scan in `give`, polish.** `give` tests every cell position against every taken station:
  O(cells × stations). Measured on this machine with Python 3 (pure module, no game): a 15×15 request with margin 3 on a
  250×250 settlement map took 0.0000 s with 0 stations, 0.0001 s with 5 and 0.0066 s with 20. The worst case, a
  30×30 request with margin 5 on a full 250×250 map (36 stations given), took 0.202 s to refuse with NO_ROOM. The call
  runs once per station request, beside a bridge clean and a game action that each take far longer. Not significant;
  no fix.
- **Repeated list filters in `give`, polish.** The `free` list filter runs once per non-overlapping candidate, but
  the function returns at the first such candidate, so the filter runs at most once per call. No waste.
- **Dead code:** none. Every public name (`KINDS`, `POCKET_CANNOT`, `REQUEST_KEYS`, `EDGE_BAND`, `SCHEMA`,
  `Refused`, `Stage` and its methods) has a caller in `scene_names.py`, `scene.py`, `stage_map.py`, `range_live.py`
  or the two selftests.
- **Two deciders of one fact:** none found. `range_live.py:336` reads `SCHEMA` from this module, not its own copy.
- **Growth with no bound:** `stations` grows by one entry per new rectangle and stays in the per-stage file. The
  growth is bounded by the map area (36 stations fill a 250×250 map with 30×30 requests). A retired station is
  kept by promise (never given again). No finding.
- **Gone requirement:** none found.

No significant finding. No code changed.

## Tests

Before and after (no change): `python3 src/RimMandrake/bridgetools/selftest_stage_stations.py` → 8 checks passed, rc 0;
`python3 src/RimMandrake/Utils/selftest_scene_stage_station.py` → 7 checks passed, rc 0.

## NOT READ

The live cadence of scene staging (how many `give` calls a day) was not measured: the scene runs on the Windows and
Linux machines, and this Mac has no systemd and no game. The callers were read only at their call sites, not whole.
Whether `rm-clone-return.timer` ever reaches `scene.py` at run time was not measured; the chain is static.
