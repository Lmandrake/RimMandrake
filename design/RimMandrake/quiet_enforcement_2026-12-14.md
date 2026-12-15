# Quiet enforcement: no live test, staging or judge look runs on a map that is not quiet (2026-12-14)

Line: RIMMANDRAKE_FIND_HOW_A_DORMANT_MECHANOID_CLUSTER_PASSED. Measurement that opened it:
`design/RimMandrake/quiet_scan_of_saved_maps_2026-12-14.md`.

This page has five parts: the cause, with evidence, for each mod's saves; the size of the hole; the one place where the
reading is now taken; what a judge sees; and what is not proven on a real game. Times are PST.

## 1. The cause

### ExplosiveKnockback: 35 saves of the second staging round (from 4:02 PM)

- **Where the cluster came from: the map generator, at tick 0, on a fresh quicktest map.** It did not come from a
  storyteller incident during staging, and no scene act made it. [measured]
  - At 4:01:33 PM, the staging run's hand-written script `Transient/sitting/runner_sit.py` called
    `rimworld/start_debug_game_ready`. The game was at the menu after a relaunch on the PROOF build. Its log
    `logs/ek1_runner_trial.log` reads `'status': 'no_game'` and then `start_debug_game: {'success': True, ...
    'programState': 'MapInitializing'}`.
  - That call makes a new quicktest game: Cassandra on Rough, and a new 250×250 settlement map.
  - The map generator put an ancient danger room on the map: six `AncientCryptosleepCasket` at cells 154–163, 182–184,
    and an `AncientHermeticCrate` at 168,184. Inside the room it put a sleeping mechanoid group:
    `RM_CathedralRoach2801` at 163,180, `RM_LivingBolt2802` at 167,189 and `Mech_Cyclops2803` at 162,187. They belong to a
    lord of the Mechanoid faction on `LordJob_SleepThenAssaultColony` with `wakeOnPawnUnfogged=True`.
  - In RimWorld's source, `SymbolResolver_Interior_SleepingMechanoids` and `GenStep_SleepingMechanoids` make this lord.
  - The thing ids 2801–2803 are below the map's wild animals (15785 on) and the staged pawns (15849 on). So the pawns
    were made with the map.
  - The first save of the round, `SITTING_ExplosiveKnockback_1_pawn_flight_and_obstacles__mortar_throw.rws` (4:02:45 PM),
    reads `ticksGame 301` and already holds the lord.
  - Every later save of the round is the same map, with the clock advanced by the runner's scenes, so all 35 carry it.
    The scan of this save names 3 hostile, 1 raid lord, 5 predators and 6 wild animals.
  - The 9 saves of the first round (3:34–3:53 PM) were staged by `scene.py accept` on the standing
    `RM_Stage_ExplosiveKnockback` stage map. `stage_map.empty_map` empties that map of pawns. They are clean.
- **Who held the game.** The detached run `rm-detached-bench-rimmandrake-stage-every-live-scene-of-ex-1797290169`
  (item RIMMANDRAKE_STAGE_EVERY_LIVE_SCENE_OF_EXPLOSIVEKNOCKBACK_AND, Sonnet) held Steve1. It claimed Steve1 at 3:17:42 PM.
  It ran its own script `Transient/sitting/run_ek_runner.sh`, which runs `runner_sit.py` once per scenario, from 4:02 to
  4:06 PM. [measured]
- **Why no detector was asked.**
  - `runner_sit.py` imports `rimbridge_client.RimBridge` directly ("the runner's own client"). It calls
    `start_debug_game_ready`, `jawa/static_call` (Stage, Verdict), `rimworld/save_game` and `knockback_runner.advance_scene`.
  - Neither the script nor `knockback_runner.py` calls `jawa/quiet_site`, `jawa/kill_hostiles`, `jawa/calm_profile`,
    `quiet_site.QuietSite` or a census. Nothing in the shared client took a reading.
  - So no detector was asked, and no detector answered. [measured: the script text, and the route table below,
    knockback_runner.py:144-190]
  - The script printed `PASS` for each scene, for example `SIT calibration PASS p 238,12->241,12`, from the mod's own
    `RM_KnockbackProof.Verdict`. Then it wrote a keeper save.
  - **Had a detector been asked, the old detectors would have answered "none".** [measured on Steve1, 12-14 about 7 PM,
    the save loaded with the game's current 37-mod list, which lacks 8 of the save's 27 mods] With the save loaded,
    `jawa/quiet_site action=read` answered `hostiles: CALM, none` and `jawa/list_pawns faction=hostile` answered 0
    pawns. The three mechs stood spawned on map 0 at their cells, members of the lord, `HostileTo(player)` true, and
    yet absent from the map's pawn list that both tools walk (`map.mapPawns.AllPawnsSpawned`). The lord itself
    (`map.lordManager`) still held them. Whether the save's full mod list registers them in the pawn list is
    `unknown`. The new census reads each hostile lord's own members, so it names all three.
- **Did it spoil a reading?** No reading in the run names the lord, and the mechs did not wake while the run held the game.
  The 35 saves are marked pending, with the reason `interferer`, in `design/concepts/ExplosiveKnockback/version/range_saves.json`.
  Whether a scene's verdict moved because of them is `unknown`. The saves are spoiled for the user's sitting: a walk that
  unfogs the room wakes the cluster.

### Ignition: the range saves `RM_Range_Ignition` (12-10 8:42 PM) and `RM_Range_Ignition_SITE_PROOF` (12-10 1:19 PM)

- **Where the hostiles came from: the map generator of the game's first map, map 0.** The range bays are on map 1.
  [measured]
  - Each save holds two maps. Map 0 is 250×250: the map of the game that the stage builder started from. Map 1 is the
    stage that `stage_map.py make --kind settlement` generated and emptied, 464×464 for the range and 100×100 for the
    site proof. `<currentMapIndex>` is 1.
  - `RM_Range_Ignition`: a fleshbeast lord of the Entities faction (`LordJob_FleshbeastAssault`) owns `Fingerspike4431`
    at 24,230 and `Bulbfreak4432` at 24,222 on map 0. It stands beside six `AncientCryptosleepCasket` at cells 17–20,
    224–228. The pawn ids are low (the save's highest id is 204968), so the pawns are from map generation. In RimWorld's
    source, `SymbolResolver_RandomFleshbeastGroup` makes this lord.
  - `RM_Range_Ignition_SITE_PROOF`: a `LordJob_SleepThenAssaultColony` lord owns `RM_LivingBolt4857` at 137,45 on map 0,
    beside six caskets at 135–141, 38–42.
- **Why the range null passed them.**
  - The range census (`range_live.LibraryDriver.snapshot`) reads `jawa/list_pawns faction=hostile`.
  - `jawa/list_pawns` takes no map argument and reads `Find.CurrentMap` only
    (`JawaBenchSituationalTools.cs`, the pawn filter). The bays are on map 1, the current map, so the census never read
    map 0. [measured: the tool's parameters]
  - `stage_map.empty_map` empties the new stage map only. Map 0 keeps what its generator put there.
  - The Ignition rehearsal record on SteveDesktop (`/mnt/d/RimTest/data/scratch/scene_ranges/Ignition/rehearsal.json`,
    written 12-14 3:21 PM) reads UNRUN. So no record shows what the null of 12-10 read. Its `diagnostic.json` (12-14 5:49 PM)
    reads null PASS on its own map.
- **Who held the game:** `prove_quiet_range.py` for `_SITE_PROOF` (12-10). For `RM_Range_Ignition`: `unknown`, because
  its rehearsal record was overwritten.

### LeaningScrub: `RM_Range_LeaningScrub` (12-14 9:03 AM)

- **Where the hostiles came from: the map generator of the range's own extra maps.** [measured]
  - The save holds 24 maps. Three `LordJob_SleepThenAssaultColony` lords are on maps with uniqueID 13, 14 and 30. Those
    maps were generated at tick 27049, which is range staging. The lords own `RM_LivingBolt`, `RM_HullBolt`,
    `Mech_CentipedeGunner` and `Mech_Pikeman` pawns.
  - One `LordJob_FleshbeastAssault` lord is in the save too.
  - The save holds 20 `AncientCryptosleepCasket`.
- **Why nothing named them.** The census reads only the current map, as for Ignition, and the hostiles are on maps that
  are not current at a null. Whether any null ran with one of these maps current is `unknown`. The rehearsal record
  (`/mnt/d/RimTest/data/scratch/scene_ranges/LeaningScrub/rehearsal.json`, 12-14 8:39 AM) reads INCOMPLETE and keeps no
  null.
- **Who held the game:** `range_live.py rehearse LeaningScrub --game Steve1`, by the record's command.

### The common cause

- **One:** RimWorld's map generator places sleeping hostiles inside ancient danger rooms on ordinary maps. They sleep
  and are fogged, so a capture or a walk does not show them.
- **Two:** taking the quiet reading was each script's choice. EK's runner made no reading. The range readers read one map
  of many.
- **Three:** no verdict and no judge packet asked for the reading.

## 2. The hole

### 2.1 The routes, before this change

Each route that drives a live game, and whether it took a quiet reading. "Reading" means a census of the map for
hostiles, fires and downed pawns; "acted on" means what a breach did to the result. [measured: an Explore read of each
route's code, 12-14]

| route | mod | reading taken | breach acted on |
|---|---|---|---|
| `scene.py` sessions | all | only at open, and only when the scene asks `needs={'calm': ...}`; none after an advance or before the verdict | a BREACH line in text; the verdict stood |
| range null (`range_live.py`) | Ignition, LeaningScrub, ranges | yes, before the scenes; the current map only | SITE recorded |
| `stage_map.py` | stage maps | empties the new map | refuses leftovers on that map |
| `scene_runner` | several | none | none |
| `validation_core` `site_calm` / `prepare_site` | FlowWorks, others | yes | `site_recover` removes or heals, and the run goes on |
| `proof_hose` / `proof_all` / `live_session` | FlowWorks | calm per block; `proof_all` P3 reads hostiles | P3 only |
| modcheck Suite `_hold_site` | modcheck | `kill_hostiles` | UNMEASURED |
| EK `runner_sit.py` / `knockback_runner.py` / proofs | ExplosiveKnockback | none | none |
| UtilityCreatures runners | UtilityCreatures | calm; `hostile_arrival` stopOn | raises CouldNotAsk |
| DirectSun runners | DirectSun | none | none |
| Pyrelands runners | Pyrelands | `kill_hostiles`, no read-back | none |
| `walk_stage.py` | every walk | `kill_hostiles`, then 0 hostiles required | refuses |
| `sitting_step` | sittings | prints HOSTILES | ignored |
| `walk_look.py` | every walk | none (it reads pictures, no game) | none |
| `judge_beside.py` | every live look | tick and scene fingerprint only | none |
| testq `stage6_site` | Stage 6 visits | refuses hostiles | refuses |
| `northstar_driver` preflight | FlowWorks | refuses | refuses |

The calm's breach journal was read by `prove_calm_profile.py` only. Every route reached the game through
`rimbridge_client.RimBridge.call` (scene.py through the python.exe relay, `scene_world.RealBridge`), except the
read-only `call_many` batches of `northstar_driver/transport.py`.

### 2.2 Unguarded live runs, 12-07 to 12-14

[measured: every scene.py run folder under `scratch/scene_runs/` on both machines, by its `receipts.jsonl`]

| machine | scene.py runs | no calm at all | a calm at open only | a reading after an advance or before the verdict |
|---|---|---|---|---|
| Archmagi | 158 | 87 | 71 | 0 |
| SteveDesktop | 351 | 150 | 201 | 0 |
| both | 509 | 237 | 272 | 0 |

- So 509 of 509 scene.py runs of the last 7 days ran with no quiet reading after a clock advance or before the verdict.
- Runs outside scene.py (hand-written sitting scripts such as EK's `runner_sit.py`, validation runs, proofs) keep no
  common run folder: their count is `could not count`.

## 3. The one place

### 3.1 Where the reading is taken, and why there

- **The bridge client, not the game lock's run wrapper.** Every route reaches the game through `RimBridge.call`
  (§2.1), and so does a script that bypasses every library, as EK's runner did. `game_lock.py run` holds the lock for a
  command's whole life; it does not see the calls, so it cannot read after each advance.
- `RimBridge.call` calls `site_watch.after_call` after each load or new game, each clock advance that moved the clock
  60 ticks or more since the last reading (`SAMPLE_TICKS`), and each pause or speed change (`_SITE_TRIGGERS`, equal to
  `site_watch.LOAD_TOOLS + CLOCK_TOOLS + REALTIME_TOOLS`). The hook never raises and never changes the game.
- **The census.** `jawa/site_census` (new, READ ONLY, `JawaBenchSiteCensusTools.cs`) reads every map in one main-thread
  call: hostile pawns with `dormant`, `fogged`, `downed`, mental state and lord; hostile lords; threat structures;
  downed or mental colonists; fires and their cells; game conditions; the storyteller switch and the incident queue.
  On a companion without it, the census reads the current map through `jawa/quiet_site action=read` and
  `jawa/list_pawns`, and names every other map UNREAD. A client asks for `jawa/site_census` once: after "not found",
  each later reading of that client goes straight to the fallback (DirectSun's range rehearse asked ArchBig 1,275 times,
  2026-12-14).
- **A run is read by its ticks.** A `jawa/run_until` or `jawa/scene_slice` reply that names its stage and tick takes a
  reading when the tick moved `SAMPLE_TICKS` or more since the last reading; a closed run's repeated status reads take
  none. On a companion without `jawa/site_census` a live run takes none: the companion refuses the fallback's read
  while a run is live (RUN_ACTIVE, 695 refused reads in the same rehearse). The run's state at the verdict is read by
  the verdict's reading. Tests: `selftest_site_watch.py` `t_an_absent_census_tool_is_asked_once_per_client`,
  `t_a_live_run_on_a_companion_without_census_takes_no_reading`.
- **The journal.** Each reading is appended to `<RM data root>/scratch/site_watch/port_<port>.jsonl` on the machine
  that reaches the game (python.exe on Windows; WSL reaches no game). It is cut to its newest half past 20 MB.
- **The one decider.** `site_watch.judge(readings, declared)` -> QUIET, BREACH or UNREAD, with each breach's kind, map
  and cell. Breaches: a hostile pawn (asleep, dormant, fogged or downed too), a manhunter, a hostile lord, a threat
  structure, a fire, a downed or mental colonist, a game condition other than the calm's forced weather, a storyteller
  that is on, and a queued incident. UNREAD: no reading, or a reading that could not see every map.
- **Declared.** A scene that needs an interferer declares it (`declared: [{kind, def?, id?, faction?, why}]`) in its
  judge scene contract, in `scene.open(needs=...)` or on its live row. Only that thing is excused. A declared
  `hostile` also excuses its own lord. A declaration needs a kind of `site_watch.KINDS` and a why of three words or more.

### 3.2 Where a breach changes the result

- `scene.py` close takes one more reading (the verdict reading), judges the session's journal with it, and keeps
  `site.json` in the run folder. `scene_judge.site_gate` makes a run with a BREACH `ENVIRONMENT FAULT` (row 4, the
  interferer named and placed, `site_breach`), and a run with no complete reading `COULD NOT LOOK`. A run made before
  `site_watch` existed stands.
- `maturation.record_early_row` and `record_visit_row` (the `live-row` and `visit-row` recorders) read the journal of
  the row's game over `[run_started, now]`. A PASS or FAIL row with no `run_started` is refused. A BREACH turns it into
  UNMEASURED, class SITE, `site_breach`; an UNREAD into UNMEASURED, COULD NOT LOOK. The row's writer no longer attests
  `site_checked`: the recorder sets it.
- `live_kinds` spends no trial on a row with `site_breach`.
- A breach never becomes PASS or FAIL, and no route can opt out: the reading is taken by the client every route uses,
  and the gates read the journal, not the route's word.

### 3.3 Promises and their tests

All in `src/RimMandrake/Utils/selftest_site_watch.py` unless named.

| promise | test |
|---|---|
| A dormant cluster, a lone dormant mech, a fogged hostile, a raid lord, a manhunter, a fire and a downed colonist each turn a would-be PASS into SITE, through the real `RimBridge.call` and the journal | `t_each_planted_interferer_turns_a_pass_into_site` |
| A storyteller that is on and a queued incident are breaches | `t_storyteller_on_and_a_queued_incident_are_breaches` |
| A quiet site keeps its PASS | `t_a_quiet_site_keeps_its_pass` |
| A declared hostile is excused, and nothing beside it | `t_a_declared_hostile_is_excused_and_nothing_else` |
| No reading is COULD NOT LOOK; a PASS row with no run_started is refused | `t_no_reading_is_could_not_look_never_pass` |
| The fallback reads the current map and names the others UNREAD | `t_the_fallback_reads_the_current_map_and_names_the_others_unread` |
| The hook fires on loads, advances and pauses only, and never breaks a call | `t_the_hook_fires_on_loads_and_clock_advances_only` |
| The client's trigger list is site_watch's | `t_the_triggers_are_one_list` |
| A fake bridge on WSL never writes a real game's journal | `t_the_journal_is_off_where_no_game_is_reached` |
| No module sends a bridge call around `RimBridge.call` (a route that skips the reading fails here) | `t_no_route_reaches_a_game_around_the_hook` |
| scene_judge: BREACH is ENVIRONMENT, missing is COULD NOT LOOK | `t_scene_judge_makes_a_breach_environment_and_a_missing_reading_no_look` |
| A breach spends no trial | `t_a_breach_spends_no_trial` |
| judge_beside and walk_look refuse a breach as SITE before any judge | `t_a_live_look_with_an_undeclared_breach_is_site_before_any_judge`, `t_a_walk_look_with_an_undeclared_breach_is_site_before_any_judge` |

Each test was checked against planted faults in the code (the hook removed; dormant, lords and fires skipped; UNREAD
read as QUIET; judge_beside's reading skipped; walk_look's check skipped): each one goes red.

### 3.4 Offline simulation: yes, and why

Yes. The decider is a pure function of readings, and the hook runs in the real `RimBridge.call` with only the socket
faked, so every planted interferer is tested offline. The C# census cannot be tested offline. Its live proof is §5.

## 4. What judges and debuggers see

- **A live look (`judge_beside.py`).** Before any capture or judge, `site_reading` takes a census through the look's
  bridge (`LiveEvidence.site_census`) and judges it against the scene contract's `declared`. A breach raises
  `SiteBreach` ("SITE: ..."), and no judge is started; an incomplete reading is COULD NOT LOOK. A quiet reading goes
  into the packet as `evidence.site` (state, tick, maps, storyteller, queue, excused, unread). The judge's instructions
  say where it is.
- **A walk look (`walk_look.py`).** `walk_stage.py` takes the census with the tiles and writes it into
  `look_stations.json` (`site`, with `declared` = `walk_look.WALK_DECLARED`: the walk save's own storyteller and queue,
  because the captures are taken paused and the tick is checked unmoved). `walk_look.judge` judges it before any judge
  or route: a breach makes the look NOT READY with lines `SITE: ...` and `site_breach`; no reading is COULD NOT LOOK.
  Each judge's prompt carries one `site:` line.
- **A debugger or Test Pilot.** `python3 src/RimMandrake/Utils/site_watch.py show <Game> [--since <unix>]` prints the
  journal judged (exit 0 quiet, 1 breach, 2 unread). A scene run's reading is `site.json` in its run folder; a live
  row's is its `site` field. `src/RimMandrake/rimflow/roles/builder.md` §The live pass says so in one line.

## 5. The live proof, and what it does not prove

### 5.1 The live proof on Steve1 (12-14, 6:53-7:10 PM)

Steve1 was free after the EK staging run ended. The proof ran under `game_lock.py run Steve1` from a clone of
origin/main on SteveDesktop: it deployed the companion with `build.py --gm --apply --instance Steve1` (the game was
stopped), launched the game, loaded two saves through the WSL relay, and took the census.
Script: `/mnt/d/RimTest/data/scratch/quiet_enf/live_proof.py`; output: `live_proof3.out` beside it (third run). [measured]

- **The EK save** (`SITTING_ExplosiveKnockback_1_pawn_flight_and_obstacles__mortar_throw`, tick 302): BREACH. The
  census names `RM_CathedralRoach2801` at 163,180, `RM_LivingBolt2802` at 167,189 and `Mech_Cyclops2803` at 162,187,
  each dormant, fogged and on the `LordJob_SleepThenAssaultColony` lord, and the storyteller ON.
  `site_watch.gate("PASS", ...)` reads SITE.
- **`RM_Range_Ignition`** (tick 18000, map 1 current): BREACH on map 0, which the old census never read:
  `Fingerspike4431` at 24,230 and `Bulbfreak4432` at 24,222 on the `LordJob_FleshbeastAssault` lord, and six
  `AncientSoldier` sleepers held in the caskets at 17-20, 224-228. Conditions `RM_SheenExposureLock` and
  `RM_MoldyEnvironment` read as breaches too.
- **The old detectors on the same loaded games:** `quiet_site read` and `list_pawns faction=hostile` read none on both.
- **The journal:** the client's hook took one reading after each `load_game_ready`, on the Windows side. WSL read it
  back from `/mnt/d/RimTest/data/scratch/site_watch/port_5174.jsonl`: the same folder on both sides.
- **Two census faults the proof found and fixed:**
  - The pawn list misses lord-held pawns, so the census now reads each hostile lord's members.
  - The census missed pawns held in containers (the caskets' sleepers), so it now walks `mapPawns.AllPawns` with
    `held`, and it also counts pawns of a hostile faction or lord whose `HostileTo` is false.

- **The landed companion (a4bbbcf9d2), fourth run, 7:09 PM:** the same two BREACH readings, and the calm's
  `quiet_site read` now names all three EK mechs (`NOT_CALM, 3 found`). `jawa/list_pawns` is unchanged and still reads
  0; nothing that decides reads it now. Steve1 was left stopped with this companion deployed. Output: `live_proof4.out`.

### 5.2 What is not proven

- **The other games run the old companion.** Only Steve1 has `jawa/site_census`. Until a game has it, the client
  reads that game's current map through the fallback, and a game with more than one map reads UNREAD: its rows become
  COULD NOT LOOK, and its looks cannot start. Deploy the companion to each game while it is stopped:
  `python3 src/RimMandrake/bridgetools/build.py --gm --apply --instance <Game>`.
- **The EK save loaded with 8 of its 27 mods missing** (Steve1's list). Whether the save's own list puts the mechs in
  the map's pawn list is `unknown`; the census reads them through the lord either way.
- **The fresh reader's repair (3547c17d08)** came after the fourth run and is not live-proven. It does three things:
  a missing incident count reads UNREAD; only the calm's own forced weather is excused; and `kill_hostiles` uses the
  census rule for hostility.
- **No scene.py session, live row or judge look has run end to end on a real game with the census.** Those parts are
  proven offline only (§3.3).
