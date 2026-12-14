# LeaningScrub 0.1.0 — in-game acceptance visit 1 (Stage 6)

Driver: detached run RIMMANDRAKE_DRIVE_LEANINGSCRUB_IN_GAME_ACCEPTANCE_VISIT_ONE, seat BENCH, game Steve1 (SteveDesktop).

## Progress

- 2026-12-13 02:45 PST: item claimed (a157cec41b); Steve1 bridge taken by BENCH.
- 02:55: no range rehearsal exists for LeaningScrub (`range_live.py check`: COULD NOT LOOK, tile inputs unset). A visit needs a
  FIXTURE_READY saved range, so the rehearsal runs first; it needs 7 map-slot tiles and 6 auxiliary tile inputs, measured
  map-free on the stage world.

- 03:00-03:15: range rehearsal preparation (the prior base save addition) refused four times; each traced and repaired, test first:
  - HARNESS `prior_save_acquisition._call`: `rimworld/get_game_info` carries no payload `success` (only the envelope) [measured]; now judged by its envelope.
  - HARNESS clock check: a bridge load reads the saved `ticksGame` + 1 (1->2, 4503->4504 on Steve1) [measured]; check now requires exactly +1 (`LOAD_TICKS`).
  - HARNESS identity census: vanilla `Map.FinalizeLoading` spawns chunks/buildings after full-saved filth with `WipeMode.FullRefund` and
    `GenSpawn.SpawningWipes` wipes filth under non-Standable things: 1058 filth gone on every load [measured]. `load_wiped_filth` excuses only filth
    whose live cell holds a non-Standable thing; any other loss stays a fault.
  - HARNESS payload manifest: `jawa/get_defs` answers `(no such field)` for `hidden` on all 136 shipped defs [measured]; `hidden()` reads that as shown.
  - MOD (bars bark_wardens_removed, cuts): About.xml and RM_SweetlineWool's description still promised the cut bark-wardens. New offline check
    `selftest_shipped_text_cuts.py` red on the parent (2 promises of 343 texts), green after the text fix; deployed to Steve1 by game-repair.

- 03:20-04:40: rehearsals 6-19 on Steve1 stopped on staging faults of the scene modules, never on a mod reading; each repaired red->green offline:
  - SITE weather_plain: RM_Grellspine is PollutedOnly and RM_Grellbush needs fertility 0.7; each lean plot is polluted/soiled first.
  - HARNESS weather_plain: a mech cast member has MechEnergy, not Food/Rest.
  - SITE geometry maps: generated Scrub maps bring flight-capable wildlife (RM_Shirrel, RSW_Strill); `prune_current` clears them.
  - HARNESS home_workload/home_growth: the scene library takes cells and rects only as tuples, aliases only letters, digits and _.
  - HARNESS cast capability: a random cast colonist's backstory can disable Hauling or Plants (ChildStar74); `colony_walk_range.Port.call`
    swaps such a pawn to two vanilla backstories that disable no work, retries once and keeps the swap as `capability_fixes`.
  - HARNESS home_wind: the battery power row has `isPowerTrader:false` and no output field.
  - SITE home_growth: the edge arm's map-edge cells are natural granite; the claimed edge footprint gets Soil.
  - HARNESS home_growth: an ordered Sow answers success:false with accepted:true when the pawn's job at tick 0 differs; the sown cell decides,
    and the cell is sown before the oak guard beside it (vanilla adjacent-sow blocker failed every order at once).

- 04:45-06:40: rehearsals 20-33; every stop again a staging fault, each repaired red->green offline:
  - HARNESS vine_rooms: the young reference plant is re-planted with clearFirst (live set_plants refuses an occupied cell).
  - HARNESS vine_rooms hoard: vanilla `Pawn.DropAndForbidEverything` drops a dead pawn's knife beside the corpse; that knife is the gear input.
  - HARNESS vine_rooms crown: vanilla `TryTakeOrderedJob` keeps a current Wait that `JobIsSameAs` the ordered Wait and answers true;
    the busy mobber is no longer pen-pinned before its forced Wait.
  - HARNESS vine_rooms cohort: a cast Colonist can be a teenager (body 0.8 = the free threshold); thread/resident actors are aged to 30.
  - HARNESS sweetline: the range already walls each bay rect (`scene_range.wall_cells`); the duplicate outer shell made 0 of 890 walls.
  - HARNESS all scenes: `saved_range.stage` converts list cells/rects to the tuples the scene library takes (one place, every scene).
  - HARNESS selftest_saved_range: `main()` printed 24 cases and ran none of the TestCase methods; it now runs them (all green).
  - HARNESS ecology: pen_pin ticks 2,000,000 exceed the tool's 1..600,000.
  - Reading kept, not a stage gate: venomvine island same-tile regeneration differs. A direct probe (two generations of tile 112483 at
    tick 27049, no ticks between) gave 8196 vs 8243 venomvine with 59/106 cells unique while all other flora matched; the island
    bar's read scores it.

## Exit

(not yet written)

## Progress 08:18

- Rehearsal 38 stopped on "actual forty food budgets unread": `jawa/thing_read` read only direct members. HARNESS (instrument): the companion's `jawa/thing_read` now walks dotted members (`JawaBenchCompanionProbeTools.cs`); Steve1 rebuilt and relaunched 07:51 on the same 24-mod list (md5 b5502f6c). Rehearsal 39 passed that read.
- Rehearsal 39 stopped on "actual arm-eater roster exceeds declared fixture footprint". The Scrub list loads 29 arm-eaters (measured live: 10 RM_ and 19 RSW_ kinds); the vissler station held 18 cages. HARNESS: `ecology_range._eater_cells` lays 30 cages in five rows clear of the fuzz strip; selftest red then green.
- Rehearsal 40 running.

## Progress 08:43

- Rehearsal 40 stopped on 390 RM_Fuzz cells refused on Sand in the surrik bloom arms. SITE: the bloom arms now lie on Soil, a surrik swim terrain that fuzz grows on (`ecology_range._arm_terrain`); selftest red then green.
- Rehearsal 41 has run past staging for 15+ minutes (reading).

## Progress 08:57

- Rehearsal 41 stopped: `jawa/pawn_gear wear Apparel_PowerArmor` left every pawn unarmored with no log line. Cause measured: Cherry Picker (`Owlchemist.CherryPicker`, prefix on `Pawn_ApparelTracker.Wear`) blocks defs cut on the SHIP list (`infrastructure/state/cherrypicker/CherryPicker.SHIP.xml`), which cuts all power-class armor. SITE: the thorn blocked victim wears legendary plasteel plate armor. A new selftest scans every literal def name in `*_range.py` against the SHIP list; it also found the cut `Cat` (thorn ordinary control, now `RSW_Lothcat`) and `Gun_BoltActionRifle` (ripple observer, now `Gun_HuntingRifle`). Red then green.
- Rehearsal 42 running.

## Progress 09:24

- Rehearsal 42 stopped: `Gun_HuntingRifle` is no ThingDef (a guessed replacement). The ripple hunter now carries `Bow_Recurve` (IN_GAME per `game_defs.py`); the range selftest requires every `pawn_gear` def to read IN_GAME. Red then green.
- Rehearsal 43 running 17 minutes (past staging). Lesson filed: cut defs fail silently in scenes.

## Progress 09:52

- Rehearsal 43 stopped on alias `ls_hunt_10_10_cage_-1_-1` (stall-forms cage walls named by negative offsets). HARNESS: offsets named 0..2; a range-wide AST scan refuses aliases built from negative literals. Red then green.
- Rehearsal 44 stopped: the ripple observer backstory disabled Hunting, and ripple's Port chain (fire_accountability_range.Port) lacked the backstory swap. HARNESS: the swap moved to one helper, `cast_capability.py`, now used by the colony_walk, fire_accountability (and so loaded_payload and ripple) and weather_plain Ports. Red then green on all four Ports.
- Rehearsal 45 running.

## Progress 14:58

- Rehearsal 47 attempts 1-3 stopped: gate stale (fixed by the plant run), an orphan scene session (ended), then a 99.7 s tick in the null run.
- The 99.7 s tick: MOD perf in EnvironmentalHazards route filters (785M per-cell calls, 108 GB in one venom sample). Fixed test first at 3192edab8c, deployed to Steve1; the tick reads 1.9 s. Instruments added on the way: map_comp_timing allMaps (d8b58a0189, d51a7715c0), alloc_probe thread counter (5dcd294fbd).
- Rehearsal 47 attempt 4 next.

## Progress 15:58

- Attempt 4 refused at the stall-forms preflight (healthy-cast check) with no reading; the refusal now names the pawn and hediffs (4e362b81a7). Attempt 5 passed that point.
- Attempt 5 staged all seven scenes, then lost the sweetline nonhome Camp map (vanilla removal of a Camp with no colonist). Fixed ef999f1952. Attempt 6 next.

## Progress 16:24

- Attempt 6 (r47f) staged all seven scenes and stopped SITE in `null_before_save`. The damage log shows every hit at one tick (27360): the contact-venom pass scratched the vine_rooms residents standing on their own vines, the Twitcher lash killed two immune Thornhold residents, and natural thickets scratched wildlife on the generated side maps (maps 15-34). Plus natural life on those maps: lure fruit, venom pools, rubble and plant spread.
- Class: SITE/HARNESS. The hold between staging and reading leaves the mod's hazards on, while every vine_rooms reader sets its own hazard regime. Fix designed next: the range holds declared mod hazards off between scenes and lifts them for each read.

## Progress 17:00

- The quiet range now holds declared mod settings between scenes and lifts them for each read. It also records declared natural churn (filth everywhere, plants on generated side maps) in the null reading instead of failing on it (c424a09de6, f46752dce0; boundary `design/specs/2026-12-10-quiet-range/boundary.md`). LeaningScrub's `range.json` declares contact venom and the ten vine-form switches as held.
- Attempt 7 stopped at once: the hold's settings writes lacked the session driver (NOT_THE_DRIVER). Fixed test first at a00d94f932.
- Fresh reads of this run's five code fixes are done; each reader landed a test-gap or fix repair (e6e6aa3c76, 31a1494e68, 691d726d9c, e5624d8bff, 9dba5952ef).
- Attempt 8 running on Steve1.

## Progress 17:28

- Planted-fault harness arms published (ab01ef4284): three heat rooms (cane, wood, wood) in loaded_colony read the premium-cane heat factor; a late observer in fire_accountability reads that identity needs physical contact.
- Attempt 8 (r47h) stopped SITE in `null_before_save` again: lure fruit, sleeper wakes and animal deaths while those switches were held off. Cause: a load closes the bridge session, and the bridge then puts the driver's settings back, so a scene whose staging reloads lifted the hold. Class HARNESS. Fixed test first: the range writes the hold again after each stage. Rehearsal 48 (with the arms) next.

## Progress 18:37

- Rehearsal 48 stopped SITE in `null_before_save` again (venom scratches and sleeper wakes inside the null). Cause: the multi-map driver closes the bridge session on every map switch, the snapshot before each null switches across all maps, and the bridge puts the driver's settings back on each close. Class HARNESS. Fixed test first at 2e379520bf: the driver writes the hold again at the start of each null advance. The same commit makes an undeclared auxiliary map a poisoning stop (selftest_range_maps was red on HEAD since c7e479e279).
- Offline first, per the one-pass order landed in c7e479e279: offline stage check GREEN (56 sources); small list deployed to Steve1 with the companion FRESH (game-repair ok; six list-mates had been stale); Offline build card re-read: certificate rerun, new red proofs for sc_route_observer and sc_economy_observer, sweetline selftest repaired for the fixed cast (8d3ed8e379). Live gate OPEN.
- Three offline tests (T_NATIVE_HATCHER_PROGRESS, T_RIPPLE_TARGETING, T_HOME_WALK_NATIVE) read decompiled-source inputs that exist only on Archmagi; on SteveDesktop they read FAIL for that gap, not for the mod.
- Rehearsal 49 running on Steve1 (fingerprint of 8d3ed8e379).

## Progress 19:16

- Rehearsal 49 has run past 40 min on Steve1, further than any earlier attempt (its record prints at the end).
- T_SELFTEST was red since c7e479e279 for the same cause as the sweetline selftest (validation._spawn now applies the fixed cast; the selftest's fake answered no disabled-work read). Repaired in the selftest; 365/365 components healthy and 271 breaks each turn exactly their component red.
- Commits wait until the visit rows are written: a publish syncs the clone, and a foreign commit to a fingerprinted file would make rehearsal 49 stale.

## Progress 19:50

Rehearsal 49 faults, batch fixes so far (local, uncommitted): hoard save of save-compressible keys (MOD, DLL rebuilt); census readers accept omitted null fields (HARNESS); conduits no longer staged under the wind turbine and battery in home_wind and colony_walk (SITE: load wiped them). Open: native wildlife downed on generated auxiliary maps 18 and 33; vine_rooms bind timeout; pin expiry in long reads.

## Progress 20:04

All six rehearsal-49 fault classes fixed locally, each test first: wildlife cleared from generated auxiliary maps after their census (venom downed native Ribbonwhips); the LeaningScrub reload and the vine restart mark the quiet range down (pins read as expired after long loads); the bridge bind uses a per-frame id index (the vine bind ran past 60 s). Companion compiles. Next: one publish, deploy (game-repair), rehearsal 50.

## Progress 20:24

Batch e951752d0c deployed to Steve1 (gen 3549). A fresh build_state read found that the hoard fix reset save-compressible clocks at every save; fixed in 583bdde630 (clocks saved by def and cell, restored at the first sweep after a load; red-then-green kernel test). Fresh reads of 2e379520bf (done), e951752d0c and 583bdde630 running; build_state re-read running. Then redeploy and rehearsal 50.

## Progress 21:34

Rehearsal 50 running on Steve1 (gen 3552, build 491abb4859).

## Progress 21:41

Rehearsal 50 still staging on Steve1.

## Progress 21:50

Rehearsal 50 running (about 25 min in).

## Progress 21:58

Rehearsal 50 running (about 33 min in).

## Progress 22:08

Rehearsal 50 running (about 42 min in); bridge take renewed.

## Progress 22:16

Rehearsal 50 running (about 50 min in).

## Progress 22:20

Rehearsal 50 in its reads; every sweetline_economy family read UNMEASURED (reason in the record at the end). Waiting for the run to finish.

## Progress 22:28

Rehearsal 50 reads continue.

## Progress 22:36

Rehearsal 50 reads continue.

## Progress 22:47

Rehearsal 50 reads continue; bridge take renewed.

## Progress 22:56

Rehearsal 50 at 93 min: no record line for 24 min, the bridge script waits on one call while Steve1 RimWorld works (CPU rising, responding). Waiting.

## Progress 23:04

Rehearsal 50 at 103 min: Steve1 is loading a scene save (Player.log active); no new record line yet.

## Progress 23:12

Rehearsal 50 at 111 min: reads moving again (production persistence worst=1; ecology shokka UNMEASURED).

## Progress 23:21

Rehearsal 50 reads continue; bridge take renewed.

## Progress 23:29

Rehearsal 50 reads continue: every ecology family so far UNMEASURED, like the sweetline families; reasons come with the record.

## Progress 23:37

Rehearsal 50 still running (about 2 h 10 min).

## Progress 23:59

Rehearsal 50 ended INCOMPLETE with seven faults, all classed HARNESS or SITE (none MOD):
- weather_plain, fire_accountability, loaded_colony, runway_ecology: "the deployed payload has a different file list from <HEAD>". This run's own ledger publishes synced the clone past the deployed carrier during the rehearsal. Rehearsal 51 makes no clone-syncing write while it runs.
- sweetline_economy (14 readings): judge_beside.LiveEvidence.identity compared the game NAME "Steve1" with the letter "a" and asked for an instance folder that Steam's install lacks. Fixed: the name is resolved to its letter.
- home_routes_expedition: jawa/read_paths sends numbers as doubles, so StartRoute got "N.0,6096". Fixed: Journey.number gives the integer.
- vine_rooms: the idle check before Begin also demanded completeness, so a Failure that an earlier capture left on the map refused it. Fixed, and the refusal now names failure and errors.
- null_before_save "new thing: 2:RUT_WickingWrap191199": the staged growth worker Human191198 took off its wrap. Fixed: the worker's apparel is locked at staging.
Each fix was red on HEAD before it went green. Next: publish, redeploy, rehearsal 51.

## Progress 00:20

Redeployed 3010e481aa on Steve1 (gen 3555). Rehearsal 51 started 00:19. Ledger writes come from a scratch clone during the run.

## Progress 00:35

Rehearsal 51 first try (00:19) answered NO_GAME: a FlowWorks testq filler job took Steve1 during the 4-minute release (00:13), stopped it gracefully, deployed 3 FlowWorks files from a03aa598a3 and left the game down. A second game-repair put the deploy back (FlowWorks bytes match this clone) and `game_instance.py launch Steve1` started the game. Rehearsal 51b started 00:27.

## Progress 00:46

Rehearsal 51b running (loading and staging the range). Found the cause of the RUNNER close: the testq worker took the guard without naming its job's mod, so the keep for LeaningScrub never refused it. Fixed test-first (worker passes for_mod; selftest_steve_worker red then green); it lands after the last visit-row.

## Progress 00:55

Rehearsal 51b staging (game log current).

## Progress 01:15

Rehearsal 51b still staging/reading (started 00:27). Bridge take renewed 00:56 (gen 3555 kept).

## Progress 01:24

Rehearsal 51b reading scenes. The Sweetline families again stopped at once (worst=None); the reason comes with the record.

## Progress 01:41

Rehearsal 51b past the Sweetline families; reading the next scenes.

## Progress 01:49

Rehearsal 51b still reading (fire/persistence scenes).

## Progress 02:06

Rehearsal 51b still reading (game log current).

## Progress 02:15

Rehearsal 51b still reading. Fresh read of 137066f183 started from the scratch clone.

## Progress 02:23

Rehearsal 51b still reading.
- 02:33 r51b still running: ecology families all worst=None (shokka..crust); bridge lock ours since 00:16, holder alive; note f3e57f8e22.
- 02:59 r51b past ecology roll (all ecology worst=None); waiting for the record to name the cause.
- 03:14 r51b INCOMPLETE. Causes: (HARNESS) deploy shipped src .pytest_cache, so the judge payload read refused 6 of 7 scenes; (SITE) vine_rooms staged before Sweetline/fire/payload/ecology stages, whose reloads drop the session hold, so the saved range held 2 armed residents downed by their own vines and a woken young Sleeper (vine read: 'original contact identity absent'). Batch fix: deploy_def_guard excludes .pytest_cache/.mypy_cache; vine_rooms stages last; payload refusal names files; RUNNER worker passes for_mod. All red first, then green.
- 03:29 published 9dcfded631; game-repair deployed it (gen 3556), Steve1 up pid 41592; take gen 3557 (12699c9351); r52 started 03:28. RUNNER filing refusal resolved --did-it 9dcfded631; fresh_reader: no paths need a fresh read.
- 03:46 r52 staging (18 min in); Player.log active; note c0274facc5.
- 03:54 r52 maps built, range save/load in progress.
- 04:12 r52 still staging (loads at 04:09); out silent since 03:29 as in r51b staging.
- 04:29 r52 staging 1h, alive (cpu 5m51s); waitalive wrapper ended STILL RUNNING; watching pid 1154789.
- 04:38 r52 reading: scene log worst=0, prior base worst=0, route station worst=None (cause in record).
- 04:51 r52 SITE, stopped (poisoned) at home_routes_expedition restore. Causes: (HARNESS) judge_look_scenes.json producer hashes stale since 12-12 (16/17 files), so phase_observation refused 'committed phase producer source changed'; (SITE) one vine contact pass after load downed a generated frail resident (Human870051: Frail, BadBack, cataracts, old head gunshot); (HARNESS) runway_ecology stall stage refused a generated Hare with an old Gunshot; weather_plain 'scene moved during capture' (part unnamed). Batch: regenerated document + selftest_phase_producers_current; healAll vine cohort/lash/rear actors and stall hunter+prey at stage; capture refusal names the moved part.
- 05:03 published cb7726ad2c, game-repair gen 3558, Steve1 pid 42012, take gen 3559 (1c6afa79a0); offline: deployed payload matches HEAD, producer hashes current. r53 started.
- 05:12 r53 staging (pid 2541079).
- 05:21 r53 staging, alive.
- 05:30 r53 staging, alive (loads at 05:26).
- 05:38 r53 staging, alive.
- 05:47 r53 staging, alive.
- 05:56 r53 staging, alive.
- 06:05 r53 staging, alive.
- 06:22 r53 SITE: a healed twitcher armed resident downed at the first load; weather_plain read 43 min then 'pins expired during the scene'. Cause of the first [measured]: Game.cs runs DoSingleTick() after every load when PauseOnLoad is on, under shipped settings (the session hold is gone at load). Fix: range_live.guard_load_tick writes the range hold standalone before a load, reverts it after the settle. Live probe on Steve1 (r53 save): unguarded load scratched 30/48 vine residents, guarded load 0/48, none downed. Pin expiry now names the call gap and renewal age. Ended dead r53 session scn_23ba3b1cd713.
- 06:35 Redeployed cd12be5026 (deployed paths identical at HEAD 3b724297ce), gen 3562; rehearsal 54 started.
- 06:45 r54 staging (silent until scenes print, ~60 min).
- 06:58 r54 still staging; fresh read of cd12be5026 closed (one test gap, repaired by the reader in 3b724297ce); lessons 74d43cfd36.
- 07:08 r54 staging.
- 07:18 r54 staging.
- 07:29 r54 staging.
- 07:39 r54 staging.
- 07:49 r54 running.
- 07:59 r54 staging (84 min).
- 08:09 r54 reading scenes (range saved 07:00).
- 08:25 r54 SITE (poisoned) in weather_plain: the look packet was 280,573 chars against the 120,000 guard (whole-bay station census 780 things inlined twice); read took 4,303 s because LiveEvidence.identity() (≈3 min payload compose) was asked 11 times per capture+seal. Fixes test-first: station census goes to an evidence file with a bounded summary; identity read once per (process, running-mods receipt). Vine load-tick guard not reached.
