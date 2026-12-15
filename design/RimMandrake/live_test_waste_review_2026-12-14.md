# Wasted time in the live test code: a deep check, 2026-12-14

Line `RIMMANDRAKE_DEEP_CHECK_OF_LIVE_TEST_CODE_FOR_WASTED_TIME`, seat BENCH, on the Conductor's brief from the user's order of
10:35 PM PST 2026-12-14: "a deep code check that not only looks for the standard code review items but also scans for
wasted time, unnecessary pauses, unnecessary advancements of long game time (actually increases the odds of something
strange happening, rather than reducing it)".

Each number says MEASURED (with its source), COUNT (read in the source) or GUESS. The enforcer this review built:
`design/specs/2026-12-14-live-wait-lint/boundary.md`.

## How the code was read

- **The whole scope by program.** `src/RimMandrake/Utils/live_wait_lint.py list` reads all 520 live files (14.6 MB of
  Python: the scene library and range runners in `src/RimMandrake/Utils/`, and every mod's live scenes, proofs and
  validations). It finds every fixed wait (231) and every clock advance over 2,500 ticks (91). COUNT.
- **By hand**, the paths that the run records show are slow: `scene.py`'s `s.run` (status, start, wait, trace, finish),
  `scene_modcheck.py`, `range_live.py`'s null interval and enter wait, DirectSun's `walk_trace`, `watch_herd` and
  `scene_sun_by_height`, UtilityCreatures' `left_to_nature` loop, WreckedMachines' wreck and smelter scenes, and
  LeaningScrub's `saved_family_look.identity`.
- **Measured from records**: the scene walls of `design/concepts/<Mod>/version/range_rehearsal.json`, and the per-call
  bridge log on SteveDesktop (`D:\RimTest\data\scratch\bridge_calls.jsonl` and `.1`, 74,428 calls of `scene.py`
  clients, 2026-12-14 PST).

## The cost of one DirectSun forest visit, call by call, before `caf1721784` (MEASURED)

Seven forest-scene rehearsals on Steve1 in the bridge log. The last five ran 402 to 492 s of wall each, with 10,043 to
10,063 bridge calls and 127 to 149 s inside them (median 12 to 13 ms per call, game side). Per visit: 2,826 to 2,864
`jawa/run_until` calls, 2,098 to 2,101 status reads, 1,383 to 1,386 `jawa/map_info`, 1,397 `jawa/session`, 717
`jawa/static_call`, 606 to 614 `jawa/site_census`. About 690 runs of `s.run`, so each 30-tick advance costs about 14
calls and about 0.6 s of wall.

## Findings, ranked by wall seconds saved per visit of the mod

| rank | finding (kind) | where | the reading | saved per visit | state |
|---|---|---|---|---|---|
| 1 | **Stop-and-read loop** (2): the herd watch advanced 5,000 ticks in 167 runs of 30 ticks; a walk advances up to 3,000 ticks in runs of 6 (up to 500 runs) | `CreatureBehaviors/live_direct_sun_scenes.py` `watch_herd` (was SAMPLE 30), `walk_trace` (step 6; called at 5 places) | MEASURED: about 690 runs per forest visit, 402 to 492 s wall, game paused 81% (median) | herd watch: 284 s (504 s to 220 s on Steve1, same PASS on every component, `caf1721784`); walks: GUESS, the cover and casters scene (1,181 s on ArchSmall) walks, its share COULD NOT LOOK | herd watch **FIXED** by the parallel line `caf1721784` (one recorded run); walks listed (below) |
| 2 | **Advance longer than the claim needs** (3): a positive herd watch runs all 5,000 ticks after the first dash already decides it | `live_direct_sun_scenes.py` `watch_herd` at 1246, 1279, 2646 (hot herd) | `need(got["dashed"])`: PASS on any dash in the window | GUESS up to 2,500 ticks (half a watch) per positive watch | listed: shortens an advance (below) |
| 3 | **Advance longer than the claim needs** (3): a fixed 12,500-tick Cold Snap lerp, then a fixed 6,000-tick Heatstroke wait | `live_direct_sun_scenes.py` `scene_sun_by_height`, lines 1725 and 1755 | MEASURED: 1 run in 9 failed on the map's own heat reaching the roofed control (brief, 2026-12-14) | GUESS 30 to 120 s; the larger gain is the failure that the shorter exposure removes | listed (below) |
| 4 | **A check that can refuse, after slow work** (4): an identity key that changes by itself was found only after the slow identity read | `LeaningScrub/saved_family_look.py` `identity()` | MEASURED: 5 reads refused after 214 to 1,604 s each, 53 min 10 s of one sitting (`scene_sitting_LeaningScrub_2026-12-14.md`) | up to the whole read (214 to 1,604 s) each time the key is unsteady; 0 s when it is steady | **FIXED**: two readings of the key before the slow read; an unsteady key refuses at once |
| 5 | **Read repeated when its answer cannot change** (5): `s.run` read the bridge status in `_begin` and again in `_play`, with only a read of the live run between | `Utils/scene.py` `_begin`, `_play` | MEASURED: 1 extra call of about 13 ms per run; about 690 runs per forest visit before `caf1721784`, fewer now | at least 9 s per visit of 690 runs (in-call time only); every scene-library run pays one call less | **FIXED** |
| 6 | **Read repeated when its answer cannot change** (5): each short advance of a walk read the current map before it, although the advance before had just read it back as home | `CreatureBehaviors/live_direct_sun_angle.py` `advance`; its caller `walk_trace` | COUNT: 1 extra `jawa/map_info` (about 12 ms, MEASURED) per walk step, up to 500 per walk | GUESS a few seconds per visit of a walking scene | **FIXED** (the herd watch's copy left with `caf1721784`) |
| 7 | **Fixed advance where a poll decides** (3): after an install blueprint, half a game day (30,000 ticks, 12 runs of 2,500) before the claim "a Wrecked machine stands at the far cell" is read; also 0.25 and 2 days at 1080, 1601, 2218 | `WreckedMachines/validation.py` `scene_carry_wreck_home` line 1373 (`_wait_days`) | COUNT: 12 runs of 2,500 ticks per wreck, two wrecks | GUESS 20 to 60 s per visit | listed (below) |
| 8 | **Two status polls per short run** (5): a 30-tick run is started, then polled about 3 times until it closes | `Utils/scene.py` `_wait`; `jawa/run_until` | MEASURED: about 4 `jawa/run_until` calls per run, 2,826 per forest visit | GUESS 20 to 40 s per forest visit | listed: a start that answers a short run when it closes needs companion C# |
| 9 | **Fixed waits on recurring paths** (1): `ENTER_POLL_S` 2.0 s after each chain reload; a fixed 1 s first wait and a 1 s stability wait per save; a 2.0 s stability wait per sitting keeper | `Utils/scene_modcheck.py:153`, `Utils/range_live.py:612`, `Utils/validation_core.py:1028`, `Utils/scene_sitting.py:141` | COUNT: 1 s mean per reload, 2 s per save | GUESS under 10 s per visit | standing, counted by the lint |
| 10 | **Fixed waits in hand-run probes** (1): 231 fixed waits in all, most in probes and looks that a person runs a few times (GimmeSomeSlack 70, FlowWorks 83) | the lint's list | COUNT | polish: no recurring caller | standing, counted by the lint |

Largest scenes with no waste found by this read (the split of their wall is COULD NOT LOOK): WreckedMachines
`wrecks_in_the_world` 5,771 s (ArchSmall, rehearsal record): it generates 52 maps by its own count (6 and 6 ruin maps,
20 and 20 ordinary, the Y of a kind B check written before the first run), so its time is map generation that the
claim needs; `smelter_comes_home` 2,269 s; UtilityCreatures `command_yard` 1,183 s and `left_to_nature` 553 s.

## The fixes that move a reading: proposed, not made

The brief: "A fix that shortens a clock advance or changes what a claim reads is not small". Each of these is for the
Conductor.

1. **One recorded run per walk** (rank 1). The herd watch is now one recorded run (`caf1721784`, `recorded_run` with
   `herd_probes`). `walk_trace` can follow it: one run `until` the pawn stands on its destination, with a track of its
   cell, instead of up to 500 runs of 6 ticks. The reading that proves it: on the same tile, the cells walked agree with
   the stepped version (a walk recorded at each change of cell holds the cells the 6-tick steps saw).
2. **Stop a positive herd watch at its first dash** (rank 2). For the hot-sun, forest and hot-band watches, end the
   recorded run `until` an animal's job is `RM_ShadeDash`; the switched-off and gentle-sun watches keep the full window (their
   claim is that no dash comes). The shortest advance that decides: the tick of the first dash. The reading that proves
   it: the verdict cannot change (a dash seen early is in the full window too; with none, the watch runs to its end as
   now); the evidence then holds the samples up to the dash.
3. **Advance `scene_sun_by_height` until the reading decides** (rank 3). Cold Snap: advance in parts of 500 ticks until
   the roofed control's felt air reads under the line its tag needs (26 C hot, 0 C cold), at most 12,500. Heatstroke:
   advance in parts of 500 until the open colonist reads Heatstroke over 0.01, at most 6,000, and read the roofed control
   at that tick. The reading that proves it: PASS when open over 0.01 and roofed at most 0.001 at the deciding tick; FAIL
   when 6,000 ticks pass with the open colonist under 0.01 or the roofed over 0.001. The roofed control then stands in
   the map's own heat for fewer ticks, which is the cause of the 1-in-9 failure.
4. **Poll the WreckedMachines install** (rank 7): advance 2,500 ticks at a time and stop when a Wrecked machine stands at
   the far cell, at most half a day (12 parts). The reading that proves it: the same machine at the same cell, read at
   the first part where it stands.
5. **UtilityCreatures `left_to_nature`**: 120,000 to 360,000 ticks (2 to 6 game days) in parts of 5,000. Its claims are
   work shares over the bar's own two-day window, so no shorter advance decides them; a shorter window is a bar change.

## What the enforcer now refuses

`live_wait_lint.py check` at `./publish` refuses a new or changed fixed wait, or a clock advance over 2,500 ticks, in
live test code with no reason beside it (`# wait-for: ...` / `# advance-for: ...`). The cases standing on
2026-12-14 are its baseline, which may shrink and never grow. `code_review.md` §Waste and rot names the seven shapes,
each with its enforcement line.

## What this check did not read

- Most of the 108,000 lines of the scope were read by the program, not by hand. Kinds 2, 4, 5, 6 and 7 were looked for by
  hand only on the paths named above.
- The per-scene wall split of WreckedMachines, UtilityCreatures, LeaningScrub, Ignition, Pyrelands, FlowWorks,
  ExplosiveKnockback, Graffiti and GimmeSomeSlack (no per-call log of their latest visits is on this machine).
- The scene library's speed-1 clock (59% of its wall, `live_test_time_2026-12-14.md`), already ordered for measurement.
