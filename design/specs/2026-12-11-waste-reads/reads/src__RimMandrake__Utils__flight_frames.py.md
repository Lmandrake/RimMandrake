# Whole waste read: flight_frames.py

Ticket: `RIMMANDRAKE_READ_OWED_PIPELINE_FILES_FOR_WASTE_AND_ROT`, queue position 86.
Read all 395 lines (19,697 bytes) at origin/main `3278bb2fbf9d7a3e03373dac993b445f9b990b9f` on 2026-12-16
(the source is byte-identical at the clone's start `8726d9aef2f4b61b9dc51be4b0a317f6b2752f5c`).
Source SHA256: `5b8d507c62b894729822b1c53100ebd0e24f34d6cece1506698726fecbc23c77`.
Reader: detached waste worker w5 on the Work Desktop (macOS).

## Before the read

The newest clean record is `infrastructure/state/code_review/BENCH.jsonl:5635` (2026-11-28), before the rule date,
so the read was owed. No `reads/` report and no 2026-12-12 standard-scan finding covered this file. The queue entry
keeps its historical flag; this read neither clears the flag nor declares the file CLEAN.
The newest source commit is `31267aa7b0` (2026-12-03).

## Recurring callers

The queue's static timer chain is `rm-clone-return.timer` -> `rm-clone-return.service` -> `detached_helper.py` ->
`scene.py` -> `scene_cond.py` -> `flight_frames.py`. Read on this code, the chain does not run this module on a timer firing:

- `scene.py` names `flight_frames` only as a string in `SCENE_TOOLS` (git pathspecs for `accept_paths`); it does not import it.
- `scene_cond.py` imports `flight_frames` inside `flight(pawn)` only (line 55). The only callers of `flight(` are
  `bridgetools/scene_flight_takeoff_and_flap.py` (the owner's act, refuses without `--with-owner`) and the selftest.
- Other importers: `bridgetools/scene_flight_takeoff_and_flap.py`, `bridgetools/selftest_flight_scene_window.py`,
  `selftest_flight_frames.py`. The `audit` verb with no names delegates to `art/selftest_flier_frames_present.py`.

So every path that executes this module's work is a one-shot owner scene, a selftest or a hand CLI call. Enabled
timers and executed branches were not measured (no systemd on this Mac).

## Findings (none significant; no fix made)

- **Whole-tree XML walk per kind lookup, wasteful, polish (listed).** `kind_of` walks `src/` and parses every
  `Defs` XML file until a match. Measured here: a miss parsed 2,410 files in 2.31 s; a hit (`RSW_Mynock`) parsed
  459 files in 0.70 s. It runs once per kind per scene or CLI call, on no recurring path, so the cost is paid by
  a person waiting about 1–2 s, not by a timer. Not fixed: no recurring path.
- **`sys.path` grows by one entry per `judge_trace` call, rot, polish (listed).** `judge_trace` does
  `sys.path.insert(0, .../rimflow)` on every call. Measured: 5 calls in one process added 6 entries (5 from the
  inserts, 1 from the `scene_judge` import chain). Each scene process calls it once, so the growth has no
  effect on a recurring path. Not fixed: no loop or timer reaches it.
- **`_SKIPPED` cache of `git ls-files -t`, considered, not a finding.** The cache is per process and keyed per
  git top; in a full checkout here the audit of `RSW_Mynock` made 0 skip-worktree lookups (every PNG on disk,
  0 skip-worktree entries under `src/RimStarWars`). Bounded by the number of distinct roots of one call.

No dead code, duplicate decider or retired requirement met the method's evidence bar: `CONTEXT` fields are
recorded on purpose (documented as context for the unavailable-frame counts), and `GAME_DEFAULT` is read by `_game_int`.

## Tests

Before and after (unchanged source): `python3 src/RimMandrake/Utils/selftest_flight_frames.py` -> 10 checks passed;
`python3 src/RimMandrake/bridgetools/selftest_flight_scene_window.py` -> 3 tests OK.

## NOT READ

- Live behaviour of the probes (`JawaBenchCondProbes.cs`) and a real flight trace: no game was used.
- `art/selftest_flier_frames_present.py` (the no-argument `audit` route) was not read whole.
- Whether `rm-clone-return.timer` is enabled on SteveDesktop: COULD NOT LOOK from this Mac (no systemd); the
  finding above rests on the static import reading, not on an executed-branch measurement.
