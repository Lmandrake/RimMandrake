# LeaningScrub live scenes: the walk of 2026-12-15 (Steve3)

Line `RIMMANDRAKE_WALK_EVERY_LIVE_SCENE_OF_LEANING_SCRUB_AS_THE`, on his order of 10:40 PM PST 2026-12-14 ("Do you
think you can walk through the rest of the Leaning scrub now yourself and do what we just did yourself?"). One run
held Steve3 from 2026-12-14 22:43 to 2026-12-15 11:26 PST on LeaningScrub's walk list. Each scene ran
alone by its own entry point: `python3 src/RimMandrake/Utils/range_live.py rehearse LeaningScrub --game Steve3 --scene
<scene>`, a diagnostic rehearsal that loads the standing save `RM_Range_LeaningScrub` and saves nothing over it.

## What no run could decide

Every LeaningScrub bar in these seven scenes is sealed by a judge's look (`saved_family_look.py`). Two holds stop each
look before a judge starts, and both stood before this run began:

- family `card_look` OFF, act ct_001040 of 11:51 AM PST 2026-12-14: "no new Claude start by a program until tonight's
  debugging sorts live testing out; runs already live go on; on again by his word".
- mod `LeaningScrub` OFF, act ct_001027 of 11:12 AM PST 2026-12-14 ("write where you are and end; the mod is off, so no run carries it on until it is switched on").

So the best end of any run is **UNRUN (held)**: the scene stages, the site reads quiet, the look captures its frames,
and the judge start is refused. No bar has a PASS or a FAIL from this walk. The holds are his to lift. The run reads
"STOPPED (poisoned): SITE: original range restore failed: HookBlocked" at that point. That label is wrong in its class:
a blocked look keeps its unsealed original by design, and nothing in the site failed.

The brief asked for five runs per scene on one build. No scene has five on one build: each fault below moved the
build, and with the holds in place a run past the quiet check proves nothing more than the first one did.

## The table

| scene | runs | PASS | FAIL | reached the held look | other ends (first fault) | wall of a held run | paused share |
|---|---|---|---|---|---|---|---|
| weather_plain | 5 | 0 | 0 | 1 | HARNESS: not on origin/main 1, no standing save 1, WrongBuild 1, the calm's weather (labelled SITE) 1 | 488 | 0.82 |
| home_routes_expedition | 12 | 0 | 0 | 2 (run 9 only by a false declaration, since deleted; run 12 clean) | HARNESS: venom switch 2, the calm's weather (labelled SITE) 3, stale pins 2, NO_GAME 1; SITE: hive 1; not explained 1 | 601 | 0.95 |
| vine_rooms | 2 | 0 | 0 | 2 | none | 536 | 0.97 |
| fire_accountability | 10 | 0 | 0 | 2 | HARNESS: play zoom 2, unpriced judge 3, dead driver's calm 2, not on origin/main 1 | 370 | 1.00 |
| sweetline_economy | 4 | 0 | 0 | 1 | HARNESS: the calm's weather (labelled SITE) 1, not on origin/main 1, live gate NOT BUILT 1 | 1174 | 0.99 |
| runway_ecology | 3 | 0 | 0 | 0 | HARNESS: the calm's weather (labelled SITE) 1, stale observation 1, live gate NOT BUILT 1 | none reached (1082 to the site breach) | none reached (0.99 in run 1) |
| loaded_colony | 3 | 0 | 0 | 0 | HARNESS: the calm's weather (labelled SITE) 1, WrongBuild 1, live gate NOT BUILT 1 | none reached (2348 to the WrongBuild) | none reached (0.34 in run 2) |

- **Runs** counts every rehearsal of the scene in this walk, on any build. **Wall** is the whole rehearsal (load,
  stage, read, capture) in seconds, from the run that reached the held look.
- **Paused share** is `rm_game_paused_frac` averaged over the run's window. The paused share reads near 1 for these runs, and that is
  not a finding: the bridge ticks the game while the game's own clock stays paused (lesson
  `infrastructure/state/lessons/20261215T101324Z-BENCH-paused-frac-reads-one-under-bridge.md`). The bridge split in
  each run's log (load, ticks, reads, seconds outside bridge calls) is the measure that works.
- loaded_colony reads 0.34: its colony walk plays the game's own clock, unlike the other scenes.
- At about 6 TPS at Normal with 25 maps loaded, the clock is slow: a phase that wants a day of game time costs minutes.

## Faults, by class

Each class was decided by an experiment, with the theory written first (`infrastructure/state/testpilot/surprise_book.jsonl`).

**MOD: none found.** No run reached a reading of the mod's behaviour, so this says only that nothing in the mod stopped
a run.

**HARNESS, fixed in this run (all landed on origin/main):**

- The capture refused at play zoom: `play_zoom.Calibration` learnt the view size from a viewRect that holds partial
  cells, so it asked for a rectangle one cell too big (Steve3 at 22.5: read 67-68 x 47-48, took 64 x 45). Fixed:
  dcaa6faf7c, test `selftest_play_zoom_fit.py`.
- The judge was routed to an unpriced model: a stale judge route file of a closed item (`judge_route.json` in
  LeaningScrub's version folder, now deleted), and a Codex pin in `saved_family_look.seal()`. Both removed (fb580f2db1).
- A dead driver's calm profile (`jawa/calm_profile`, the bridge tool that holds weather and threats quiet) stayed armed and blocked the next run's settings writes (NOT_THE_DRIVER). Fixed:
  `scene.py end-session` leaves the dead driver's calm (7f4c80d233).
- The route fixture refused "requires enabled contactVenomEnabled": it checked the venom switch at staging, under the
  range's own hold of that switch. Fixed: the switches are read when the scene reads (fb580f2db1).
- The quiet reading ignored the scene's declared conditions: `bind_frame` dropped `declared` (2603b6aa7d).
- The phase producer pins in `judge_look_scenes.json` were stale ("committed phase producer source changed").
  Re-pinned, with an offline check that the pins match their source (ff5f0a44cf).
- **The site census found WeatherController conditions on the expedition maps** (home_routes, sweetline, runway,
  loaded). The runs labelled this SITE. The breach was HARNESS: the calm profile's own forced weather. A save made while the
  calm was armed held its conditions, and a later reload in the same run brought them back after the calm had
  forgotten their ids. Proven by a poll of the census and the calm every 15 s through home_routes run 11
  (maps 4-6 read two unowned conditions beside the re-armed one). Fixed in two steps: the re-arm adopts its saved
  condition (1848888cf5), and the calm never forgets an id and ends its own duplicates on arm (e785d5a51f). Home
  run 12 on e785d5a51f passed the quiet reading.
- The look stamped the game HUD into every tile of the stitched capture (the judge's first finding). Fixed: the capture
  turns on the player's screenshot mode for the grid and puts it back (7307017514). Seen live in sweetline run 3: the
  4000 px stitched capture holds no HUD and no tile seams (`D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\judge\sw3_after.png`).
- runway_ecology run 2 refused at staging, "native observer refused: FAIL observation already active", right after
  sweetline run 3 in the same game process. `RM_StallFormsObservation.Active` is a static: a reload while a capture ran
  left it on a component of the discarded game, and `Stop()` (which works on the current map) never cleared it. Fixed:
  an observation whose map is not in this game is not active (27979c9b2d, test
  `src/RimMandrake/LeaningScrub/selftest_stall_observation_stale_active.py`, red then green). Not yet seen live (below).

**HARNESS, not fixed in this run:**

- The live gate now reads "mod-built NOT BUILT LeaningScrub": `version/build_state.md` is older than the Source change
  27979c9b2d. The page is brought up to date only by a census (a run that did not write the code reads the change against the page, `src/RimMandrake/rimflow/roles/builder.md`
  §The census beside the build); this run may start no such run. Filed: `RIMMANDRAKE_CENSUS_LEANINGSCRUB_WALK_FIXES_THEN_RERUN_TWO`. sweetline run 4, runway run 3 and loaded
  run 3 stopped at this gate in under 35 s each.
- loaded_colony run 2 read for 33 minutes and then refused WrongBuild: the running game's `rimmandrake.weepingstones.dll`
  was not the deployed file. The deploy plan read no drift afterwards; who changed the file under the running game was
  not found. A restart cleared it.
- sweetline run 2 refused "look commit must be on origin/main": this run committed its lessons during the run and
  published after. Process, not code.

**HARNESS, process (no code change):** the look refuses a commit that is not on origin/main, and a deployed build that
differs from HEAD (WrongBuild). Each fix was published and deployed before its next run. `maturation.py game-repair`
deploys but does not start a stopped game (home run 5: NO_GAME).

**SITE, fixed:** a hive and other insect structures, asleep or fogged, on an expedition map of the standing save. The
hidden-hostile clear now also removes threat structures (`JawaBenchHostileTools kill_hostiles hiddenOnly`, fb580f2db1).

**SITE, false declarations deleted:** home_routes, sweetline and runway had declared WeatherController, which excused
the harness fault above. Deleted (7307017514). weather_plain's declaration is true and stays: that scene forces its
own weather on its own map.

**Not explained:** home run 2 read "No loaded map has uniqueID 1" at staging, once, and never again in 10 runs.

## What the picture showed that the tests could not

Two fresh judges (rm-judge, opus), one after the other, read the captures against the bars, blind to this run's
reasoning. Their words are in `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\judge\VERDICT.md` (four scenes)
and `VERDICT2.md` (sweetline_economy).

- The HUD was copied into every tile and hid subject pawns in home_routes (fixed since, by the screenshot-mode capture of 7307017514).
- The one captured phase of fire_accountability and of sweetline_economy advanced **0 ticks** before its "after" frame,
  and home_routes's only 96, so these pictures show no fire, stamping giant, scratching animal, route carrying work or
  vine spread. The 0 ticks are not the look's phases failing to run
  (`RIMMANDRAKE_FIND_LEANINGSCRUB_LOOK_PHASES_THAT_RUN_ZERO_TICKS`):
  - Each of the two captures is the scene's first epoch, an instant act that closes at its own tick. fire's first epoch
    (group `fire.property`) is the first positive property `Take`, and `fire_family_range.PropertyPort` saves and reloads
    the game at that tick, which is a phase boundary. sweetline's first epoch (group `sweetline.landmark`) is a gizmo
    read of a named tree, and `sweetline_range._landmark` saves and reloads at that tick.
  - The judge start of that first seal was refused by the holds, so the hook latched `HookBlocked` and the read ended.
    The epochs that play the clock (walks, expiry, ignition, maker, bias and stamping; shed, scratch, bank, traces and
    comfort) never ran.
  - An unheld look runs them. A replay of Take, reload, a 60-tick walk and a second Take through the shipped
    `SavedFamilyHooks` sealed three epochs of 0, 60 and 0 ticks. The same replay with the judge refused stopped
    after the first seal with the clock unmoved (`scene_walk_LeaningScrub_2026-12-15/epoch_replay.py`, run from the
    repo root).
  - An unheld look still shows a judge some 0-tick epochs, one for each instant act. Such an act's claim is in the
    epoch's events channel, not in the frames.
- weather_plain's claim is a hediff (`RM_GaleDeafened`): it is not in the reads and cannot be in a map frame.
- The three wild giants in fire_accountability are drawn stacked as one.
- In vine_rooms, the vine forms cannot be told apart at the capture's scale (about 6 px per cell in the 1400 px copy
  the judge read; the originals are about 3000 px).
- A soft orange glow at fixed screen spots near tile edges (a capture artifact: the game was paused and its state did
  not change), and a row of orange chevrons in the sworn-vine room that no read names.

## The scenes

### weather_plain

The scene puts one colonist indoors, one in the open and a mechanoid under a forced gale, and asks that the open-air
pawn is deafened and recovers. The picture agrees with the reads on where everyone stands, but shows no gale, and the
reads hold no deafening, so this capture cannot show the bar.

- Faults: HARNESS (not on origin/main, WrongBuild, the calm profile's own weather), SITE (its own WeatherController, a true declaration).
- Captures: `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\weather_plain\phase_1\` (before, after,
  current; `state.json`, `observations.json`). Judge: DOES NOT SHOW.

### home_routes_expedition

The scene stages a route bay with two colonists and a muffalo, venomvine islands and an expedition of 40 pawns, and asks
that maintained dirt routes carry work and keep the vine out. Twelve runs found seven harness faults and one site fault;
run 12 is the first that reached the held look clean, and its 96-tick phase is too short to show a route or a creep.

- Faults: HARNESS (venom switch under the range hold, stale pins, declared list dropped, the calm's weather), SITE
  (hives on map 4, fixed), not explained (uniqueID 1, once).
- Captures: `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\home_routes_expedition\phase_1\`. Judge: DOES
  NOT SHOW.

### vine_rooms

The scene builds a 4 x 4 grid of rooms, one per venomvine form. Each room holds a colonist, a muffalo and a resident
in a vine trench, and the scene asks that each form does its own harm. Both runs reached the held look: 28 residents are hurt and 14
blood stains appear, which the picture and the reads agree on, but the forms cannot be told apart in the capture.

- Faults: none past the shared harness fixes.
- Captures: `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\vine_rooms\phase_1\`. Judge: PARTLY.

### fire_accountability

The scene stages grass patches, a campfire and three marked wild giants, and asks that fire spreads downwind and the
giants converge and stamp it. The run reached the held look after nine harness faults. Its one captured phase is the
instant first property `Take` (0 ticks), and the hold ended the read before the epochs that light and stamp a fire, so
neither the picture nor the reads hold a fire.

- Faults: HARNESS (play zoom, the unpriced judge, the dead driver's calm, origin/main).
- Captures: `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\fire_accountability\phase_1\`. Judge: DOES
  NOT SHOW.

### sweetline_economy

The scene stages two named sweetline trees, two huts and a wreck ruin on an expedition map, and asks that a tree is a
named landmark, sheds felt, is scratched by animals and banks felt. Run 3 reached the held look with a clean capture,
but its one captured phase is the instant landmark read (0 ticks), and the hold ended the read before the shed, scratch,
bank, traces and comfort families, so the picture shows only the two trees.

- Faults: HARNESS (the calm's weather, this run's own unpublished commit, the live gate).
- Captures: `D:\ClaudeWork\rimmandrake\testpilot_LEANINGSCRUB_WALK\cap\sweetline_economy3\phase_1\`. Judge
  (`judge\VERDICT2.md`): PARTLY. The trees stand where the reads put them ("Where the Sheep Fell Silent" at x 193, z 48)
  but are about 35 px in a whole-map frame; the after native-values file is empty; the look's phase contract names only the landmark
  bars while the look lists seven checks.

### runway_ecology

The scene stages small wild animals on marked cover, a stall hunter, windbreaks and corpses, and asks that animals hide
by shimmer, freeze in Stall and are hunted. No run reached the look: run 1 tripped on the calm's weather, run 2 on the
stale observation that sweetline left, and run 3 on the live gate.

- Faults: HARNESS only (above). No capture of this scene was judged.

### loaded_colony

The scene loads the full colony with its payloads and ruins, and asks that the colony walk, persistence cycles and
biome cast hold on a lived-in map. Run 2 read for 33 minutes and then met WrongBuild, so no run reached the look.

- Faults: HARNESS only (above). No capture of this scene was judged.

## What I did not see

- No bar was judged: both holds stand.
- runway_ecology and loaded_colony never reached the look, so no picture of them exists.
- The stale-observation fix (27979c9b2d) has not run live: the live gate stopped every run after it.
- No scene was run five times on one build.
- The one fresh read of this walk's code changes did not run: LeaningScrub is OFF (act ct_001027), and a read of a fix
  on an OFF mod needs the order to travel with the launch (`detached_helper.py launch --ordered-fix`). Owed in
  `RIMMANDRAKE_CENSUS_LEANINGSCRUB_WALK_FIXES_THEN_RERUN_TWO`.
- No sound, and no motion: the captures are stills.

## Where his eye is needed

- Lift `card_look` and the LeaningScrub OFF when he wants the looks to run (`./pipe on ...`).
  `runway_ecology` and `loaded_colony` still need the build census and a live rerun of each scene to verify that they
  reach the look.
- The 0-tick captures of fire_accountability and sweetline_economy come from the hold, not the look: the hold ended each
  read after its instant first epoch, and an unheld look goes on to the epochs that play the clock (above, "What the
  picture showed"). home_routes's 96-tick phase is not examined here.
- weather_plain's bar is a hediff a still cannot show: its look needs the health tab or the inspect text.
