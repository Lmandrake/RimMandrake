# The quiet range: `range_live.py` check, rehearse and visit

Read this file when you write `design/concepts/<Mod>/version/range.json`, run `range_live.py check`, `rehearse`,
`visit` or `unrun`, or read a rehearsal record. The design and the steering of a whole pass (fast to see, fast to
explain, fast to fix, the stop rule) are in `skills/live-acceptance-design/SKILL.md`; read that skill first. One proof,
one row and the scene contract are in `skills/live-debugging-proof-harness/SKILL.md`.

Before you measure a pass again, query the recorded telemetry (`skills/telemetry/SKILL.md`). Where the bridge time of
a pass went: `src/RimMandrake/Utils/telemetry/telemetry bridge --since 3h --game <Game>`. Who was downed or hurt, and
at which tick: `src/RimMandrake/Utils/telemetry/telemetry events --kind vitals_trigger --since 3h --game <Game>`.
Telemetry does not yet record the phases of a rehearsal (`skills/telemetry/SKILL.md` §What telemetry cannot answer yet).

## The commands, the save and the load

Use the mod's small list on the named game. Run rehearsal only after the build
and offline cards complete, the live plan lands and `report_cards.py live-gate MOD`
reads OPEN. Game permission does not require a prior rehearsal; a production
visit still requires the current COMPLETE saved range.

```bash
python3 src/RimMandrake/Utils/range_live.py check MOD
python3 src/RimMandrake/Utils/range_live.py rehearse MOD --game GAME
python3 src/RimMandrake/Utils/range_live.py visit MOD --game GAME [--scene SCENARIO]
```

- `check` compares the rehearsal record with the current repository inputs on disk.
- Run `rehearse` without `--scene` for a complete production rehearsal. Use
  `rehearse MOD --game GAME --scene SCENARIO` to diagnose a single instrument (§The rehearsal, below).
- Before loading a previous range save, `rehearse` checks the live loaded mod
  list and Def census. A saved range is eligible for reuse only on the named game
  that recorded it. Rehearsal rebuilds stale bays and can reuse a registered empty
  base with a valid record, an available save and enough map space.
- After live-gate authorization and complete current saved-range proof, `visit`
  loads the rehearsed `RM_Range_<Mod>` save and replays the saved stages. Use the rehearsal command
  returned for a stale range.
- Each load drops the Game-scoped pins. The driver rearms them and runs a null
  interval before scene acts. A dirty interval is a SITE fault. Visits and null
  intervals use Normal.
- Each load also closes the bridge session and runs one tick under the shipped settings (§Held settings and churn).
- A visit reads the original save bytes on the game host, so a range rehearsed on one game cannot be visited on
  another: LeaningScrub's rows from ArchBig read UNRUN because its only rehearsal was on Steve1.
- A range save is large and every read loads it (115 MB on LeaningScrub; the reads took 103 of 136 minutes of one
  rehearsal). Smaller scenes and `--scene` rehearsals cost less per load; how to design for that:
  `skills/live-acceptance-design/SKILL.md`.

**Put the game on the mod's small list first.** `rehearse` refuses `MOD_NOT_LOADED` when the game runs another list,
but only after it has made the empty base map (about a minute). Do the whole sequence under one hold,
`python3 src/RimMandrake/rimflow/game_lock.py run <Game> --for "<why>" -- bash <script>`, because another run takes a
game in the gap between two calls. The script, in this order:

1. `eval "$(python3 src/RimMandrake/Utils/game_instance.py env <Game>)"` (game a sets nothing; that is correct).
2. `python3 src/RimMandrake/Utils/game_instance.py stop --instance <letter> --for "<why>"`.
3. `python3 src/RimMandrake/Utils/deploy_custom_mods.py --mod <Mod> --apply` (and each mod of the small list's `also`).
   Deploy before the list: `modset_builder.py` refuses `NOT INSTALLED` for a mod that the game's Mods folder lacks.
4. `python3 src/RimMandrake/Utils/modset_builder.py --tier <tier of small_list.json> --apply`.
5. `python3 src/RimMandrake/Utils/game_instance.py launch <Game> --wait`.
6. `python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <Game> [--scene <scenario>]`.

A Steve1, Steve2 or Steve3 game is driven on SteveDesktop only: from Archmagi the scene library refuses it
`GAME_HELD`. Run the sequence there (`ssh mandrake@stevedesktop-wsl`), in a run clone that you make under
`~/rm/runs/clones` (`infrastructure/stevedesktop/RUNBOOK.md`), never in `~/rm/runner` or `~/rm/runner_b`. Publish
the `range_rehearsal.json` that a production rehearsal writes from that clone.

If rehearsal cannot run, record the reason and rerun command with
`python3 src/RimMandrake/Utils/range_live.py unrun <Mod> --game <Game> --why "<reason>"`.
UNRUN never satisfies the saved-range requirement for a visit or PASS live row.
Record authorized non-pass live rows even when their rehearsal leaves the range incomplete.

## The rehearsal

Move each mod's live tests to the shared scene library and range when that mod
next reaches a live visit. The port is complete when its scenes have been
rehearsed on that range. Give each bar its own reading and reuse a bay for
related bars when the readings can decide them separately.

In `design/concepts/<Mod>/version/range.json`, set `mod`, positive `null_ticks`
and `scenes`. Declare the held Defs in `defs` as `DefType/defName`. Each scene
sets `name`, `bars`, `module`, `size` (width and height), `disturbs` and
`interferers`. Use `reads_needs` when the scene reads a pawn need.
Disturbances are `fire`, `smoke`, `wind`, `weather`, `time`, `temperature`,
`explosion`, `liquid` and `none` (alone). Fire, smoke and explosion get
separate bays with firebreaks. For interferer names see `skills/rimbridge/SKILL.md`
§ Map authoring.

Finish the build and offline tests, complete the Offline build and Blind challenge
cards, and land the live plan. Require `report_cards.py live-gate <Mod>` to read OPEN.
Then run `python3 src/RimMandrake/Utils/range_live.py rehearse <Mod> --game <Game>`
on a free game running the mod's small list. The shared program calls the
module's `stage(session, bay)` for new bays. Return JSON-serializable staged
state from `stage` and a mapping from bar ID to `value` and `evidence` from
`read(session, staged)`.

Before the first read in either mode, the driver saves and reloads the staged
range and requires a clean null interval recorded in `null_before_first_scene`.
Reserve each fixture's complete rotated footprint clear of divider walls.
On reload, check that the power source is still installed and the powered
baseline holds before using the instrument readings.

After all requested scenes finish and the restored range passes its null check,
the driver saves the quiet range again and reloads it for `null_after_final_load`.
The rehearsal record
contains the hash of that final save, the loaded mod list, and each bar's reading
and evidence. Each scene row records the combined staging and reading wall time
in `wall_seconds`. A FAIL reading can complete a
rehearsal. UNMEASURED leaves it incomplete. Where cheap, rehearse a planted fault
to see a red reading.

To debug a new or later scene's instrument, run
`python3 src/RimMandrake/Utils/range_live.py rehearse MOD --game GAME --scene SCENARIO`.
Since a44ed666ff (2026-12-14) the diagnostic run builds, stages and saves only the selected scene's maps; before it,
`--scene` staged every scene and skipped only the other reads, so it cost 35 to 70 minutes on LeaningScrub instead of a
few. Measured 2026-12-14 on Steve2: UtilityCreatures `--scene command_yard` took 986 s in all, 815 s of it the scene
(14 bars read, four null runs clean). The diagnostic run writes a separate map save and `diagnostic.json` in
`scratch/scene_ranges/MOD/` under the game machine's data root (`rmpaths`; on SteveDesktop
`/mnt/d/RimTest/data/scratch/scene_ranges/MOD/`), not in the repository.
`rehearsal.json` and the production save are preserved. A successful diagnostic
records PARTIAL and does not satisfy saved-range acceptance. Then run the default
`rehearse MOD --game GAME` to measure all planned scenarios for a current COMPLETE
production rehearsal.

The range's visit gate (its null readings and their interferers) and its code stamp (a hash of each scene module and
its repo imports) are read for each scene (a44ed666ff). A null interferer on a map (or, on a shared map, a
bay rect) that one scene owns refuses only that scene. An interferer with no map, a game-wide log error, or one on
map 0 still refuses every scene. A fix to one scene's module and its repo imports makes only that scene stale; a fix to
shared range code makes every scene stale. A current saved cast is loaded, not generated again, and the record says
when a rehearsal had to generate a cast.

**Held settings and churn.** A null over a living biome map is never quiet: the mod's hazards act on the staged cast,
and side maps grow filth and plants. Declare `hold_settings` (held between scenes, lifted for each read) and the churn
groups in `range.json`; never hand-clear them. The range writes the hold again after each stage, at the start of each
null advance and over each load's tick (`range_live.guard_load_tick`), because a load or a map switch closes the bridge
session and the bridge then puts every setting the driver wrote back, and each load runs one tick under the shipped
settings before it pauses. Details: `skills/rimbridge/references/traps/lifecycle.md`.

**Long loads and long runs.** A scene port's own reload inside a range read sets `session.range_quiet_down` before the
load and clears it after the restore. Without the mark, a pin renewal that falls due during a multi-minute load of a
large range save reads as "SITE: range environment pins expired during the scene". The pins also stay valid through an
active bounded native run with no scene call in it; a long pending run once read the same SITE fault. A faster
rehearsal clock does not repair the default visit path, so verify the long-run path before you call a scene rehearsed.

**The time pin is not the clock.** On the quiet range the time pin (`jawa/range_environment`) holds the absolute tick of
its arm while the real clock runs, and a save keeps the real clock: a range staged at a pinned noon was saved and loaded
at midnight with its cast asleep. A colonist that "stands still" with its Rest need rising is asleep. Read the hour and
the Rest trend before you theorise about jobs.

**When a rehearsal stops SITE, read the first fault.** Its cleanup (the calm profile's release, the session close) can
raise a second error that hides the first. Read the record's `why` and the null readings' interferers in the `out` file that
`waitalive.py run` writes for the job (`<waitalive data folder>/<unit>/<job>/out`; on SteveDesktop the folder is
`/mnt/d/RimTest/data/waitalive`), not the last traceback line.

Rehearsal defaults to Normal. Only `rehearse` accepts alternate clocks through
`--speed {Fast,Superfast,Ultrafast,Step}`. All rehearsals check readability and
produce no mod acceptance verdict. Visits and null intervals use Normal.

For the site proof, `python3 src/RimMandrake/Utils/prove_quiet_range.py --game GAME --mod Ignition --out FILE`
keeps the initial rehearsal and clock-probe saves under separate names so both
reported hashes can be checked.

The program takes a null run before staging, before saving and after each load.
A failed null run is a SITE fault. The rehearsal lists every fault with its class and goes on; only a fault that
poisons what follows (the game or a range map gone, the save not made or not loaded) stops it (c7e479e279). The census checks for
fire, hostiles, downed pawns, new things, errors and weather changes.
Let the census see those conditions before any clearing.
`report_cards.py live-gate <Mod>` authorizes rehearsal after the build, offline
cards and landed plan. A production visit and a PASS `maturation.py live-row`
additionally require the current saved range with a timed attempt of every planned scene; a row of selected scenes
reads only those scenes' gates (a44ed666ff). UNRUN never satisfies that saved-range requirement. Record authorized
non-pass runs even when their rehearsal leaves the range incomplete.

Run pipeline visits with
`python3 src/RimMandrake/Utils/range_live.py visit MOD --game GAME [--scene SCENARIO]`.
The visit requires live-gate authorization and the current saved range, then loads and replays the saved stages. A
visit with `--scene` reads only the selected scenes' code stamps and the null readings that touch them. Every scene
must still have its timed attempt in the rehearsal record (a44ed666ff;
`design/specs/2026-12-12-range-check-acceptance/boundary.md`). Use standalone
scene commands in the live plan as recipes and context for individual collectors.
Use the visit's separate bar readings and captures in the existing live judgement
process. Give the fresh judge the evidence and the bar through `judge_beside.py`
and record each run with `maturation.py live-row`.
