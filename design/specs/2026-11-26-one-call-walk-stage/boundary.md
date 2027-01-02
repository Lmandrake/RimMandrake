# One-call walk staging: boundary page

Code: `src/RimMandrake/Utils/walk_stage.py`. Tests: `src/RimMandrake/Utils/selftest_walk_stage.py` (offline) and
`walk_stage.py accept <Mod> --game <free game>` (live; it writes `design/concepts/<Mod>/version/walk_stage_accept.json`,
and `walk_stage.py verify <Mod>` reads that record). Item: `RIMMANDRAKE_BUILD_ONE_CALL_WALK_STAGING_NO_MODEL_HE_WAITED_FORTY_MINUTES`.

The owner's question, 2026-11-24 9:45 AM PST: *"Boy it feels like writing a testing environment should just be a Python
call -> BRIDGE -> done in under a minute. What are all the delays as it works? Why are LLM calls being used to set up a
testing environment for GSS?"*

## Where the 42 minutes went (Gimme Some Slack 0.2.0 walk, ArchSmall, 2026-11-24)

Read from the timestamps of the model helper's own transcript (`agent-aab61463dec693bf5.jsonl` under the bench seat's
session `6fa1d8fe`), 8:58 to 9:43 AM PST. Each row is wall time.

| span (PST) | minutes | what | kind |
|---|---|---|---|
| 8:58-9:03 | 5 | read the ruling, the brief, the mod's patches, modset_builder, game_instance, the review skill; work out which mods the small list holds | model reading |
| 9:03-9:06 | 3 | write `small_list.json`, tier `gimmesomeslack_walk` and its selftest; publish (2.5 of the 3) | a missing piece, made once |
| 9:06-9:10 | 4 | deploy (3 min) and two hash checks of the deploy | machine (3) + model (1) |
| 9:10-9:14 | 4 | write ModsConfig; find and fix a fault (the swap books of ArchSmall overwrote ArchBig's), test first | a tool fault, fixed once |
| 9:14-9:15 | 0.7 | launch ArchSmall | machine |
| 9:15-9:17 | 2 | find how the walk map is built (human_review.py, visit 2's stand_020.py); write a driver script | model reading |
| 9:17-9:20 | 3.2 | rebuild the walk map (175 s) and its stands (12 s); sweep, pause, save | machine |
| 9:20-9:30 | 10 | read the log, write a capture script, judge station 32, a census, relight lamps that were not lit (they need ticks), draft the colonists | model judging and repair |
| 9:30-9:33 | 3 | try to capture the Restyle menu (the bridge cannot hold it open) | model |
| 9:33-9:37 | 4 | file two lessons and an item; edit the walk brief | paperwork |
| 9:37-9:43 | 6 | selftests, publish (2 min), a note (2 min), release | paperwork |

Machine work: about 8 minutes (deploy 3, list 0.5, launch 0.7, rebuild 3.2, captures under 1). The other 34 minutes were
a model reading code to learn steps that do not change between walks, two one-time fixes, judging, and paperwork.
`walk_stage.py` does the machine steps alone and reads the steps from data. A walk whose save is on the list and whose
game is up on that list costs: list 16 s, deploy plan 80 s (measured 2026-11-26 on ArchSmall, in sync), load, sweep,
pause and 38 captures. A restart adds the cold load; a rebuild adds about 5 minutes. The deploy plan is the slowest
fixed step: its def guard reads every mod over the Windows mount.

Measured on ArchSmall, 2026-11-26 PST, no model in any run: the save loaded on a game already up on the list, READY in
151 s (list 16, deploy plan 107, load 4, pause 2, 38 captures 19); a game on another list, restarted, then the save
copied from ArchBig, loaded and re-saved; the map rebuilt (`--rebuild`) from a stopped game, READY in 534 s (deploy plan
148, launch 39, rebuild 288, captures 21).

A walk of several mods (`walk_stage.py joint <Mod> <Mod>...`, owner 2026-11-28) runs these same steps on the union of
the mods' small lists and each mod's stations; its own promises are on `design/specs/2026-11-28-joint-walk/boundary.md`.

## ACCEPTS

- **a-mod-with-two-files.** `<Mod>` with `design/concepts/<Mod>/version/small_list.json` (a modset_builder tier) and
  `design/concepts/<Mod>/version/walk_stage.json`: `save` (the walk save's name, no `.rws`), `stations` (`name`, `rect` =
  x, z, w, h, optional `number` for a subset of the walk, and optional `holds`: def names its scene stages in the
  rect), and optional `rebuild` (`steps`:
  `{run: <repo path of a python.exe script>, args}` or `{ticks: N}`;
  `save_as`). `{out}` in an arg is the capture folder.
- **a-game-name.** `--game` ArchBig or ArchSmall, in any letter case.
- **a-planted-file.** `--spec` and `--config` read another file instead (a test plants a fault there). `--rebuild`
  rebuilds even when the save is on the list.

## DOES NOT SURVIVE (not handled)

- **a-hung-step.** A rebuild script that does not end in 2400 s, or a bridge phase that does not end in 6000 s: the hang
  guard stops it, `NOT READY ... (the hang guard)`, exit 2.
- **a-silent-bridge.** A game whose bridge does not answer: exit 2, never READY.
- **a-taste-call.** The staging does not judge what the captures show. A fresh judge does, after the staging and
  before READY: `design/specs/2026-12-13-walk-needs-a-judged-look/boundary.md`. `--stage-only` skips that look and
  prints `STAGED`, never READY.

## PROMISES (each one is owed a test of the same name)

- **a-missing-mod-is-named.** A needed mod that is not installed on the game, or a mod that small_list.json names and
  the resolved list lacks, stops the run before the game lock is taken: exit 1, and the NOT READY line names the mod.
- **the-save-is-loaded-only-on-the-list.** The save is loaded when its header holds the list; a header that lacks only
  harness mods (bridge, zoom, Character Editor) is loaded and saved once as `<save>_SMALL`, which later runs load first;
  any other difference, an unreadable header or no file is a rebuild.
- **a-save-comes-with-its-labels.** A save in the other game's Saves is copied in with its sign sidecar (the station
  labels); a save already here is never overwritten.
- **a-game-on-the-list-is-reused.** A game that is up, runs the list (jawa/running_mods) and got no new deploy is reused;
  else it is stopped by pid, ModsConfig is written and read back, and it is launched.
- **a-bad-config-is-refused-by-name.** A walk_stage.json with no save, a bad rect, a repeated station or a bad rebuild
  step is refused with the fault named; an unreadable one is COULD NOT LOOK.
- **a-rebuild-runs-on-the-named-game.** Each rebuild step's `--game` names the game that `--game` named, whatever game
  walk_stage.json was written on; walk_stage.json itself is not changed.
- **an-empty-stage-is-not-ready.** After the load or the rebuild, each station rect is read (jawa/list_things); when
  every station reads a measured 0 things the stage is NOT READY at step `stations` (a count that was not read decides
  nothing). Measured 2026-12-05 (Ignition visit 3): the rebuild kept the map that its scene had cleared at the
  scenario's end, and a judge's look found bare ground at every station.
- **a-station-holds-what-its-scene-staged.** A station with `holds` is read for each def it names in its rect
  (jawa/list_things with defName and includePawns=True, so pawn stations count too); a measured 0 makes the stage NOT
  READY at step `stations`, naming the station, the def and the rect (a count that was not read decides nothing). A
  joint walk keeps each station's `holds`.
  Measured 2026-12-11 (Ignition visit 1): the hand-pinned Red sky rect (65, 55) showed the incoming-fire station
  after the stage map's allocator put sc_red_sun at (121, 55). Test: `selftest_walk_stage.py`
  (a_station_holds_what_its_scene_staged).
- **a-rebuild-keeps-the-save-its-scene-wrote.** A rebuild step `{"load": "<save>"}` loads a save that an earlier step
  wrote (a scene's mid-run keeper), so the rebuilt keeper is that state; an empty name is refused, and a joint walk
  refuses a later mod's load step (it would erase the stations of the mods before it).
- **an-explicit-station-number-stays-in-the-grid-key.** A subset can keep its original station numbers in the grid key.
  The stager refuses a number that is not a positive integer or repeats another station's number.
- **a-load-exception-stops-before-captures.** When the armed tap already records a load exception, staging refuses
  with that exception before taking station pictures. A clean load still captures the stations; the final tap still
  checks for exceptions raised while staging or capturing. The synthetic three-station fixture previously took three
  useless pictures before returning the same load exception.
- **a-logged-exception-is-found.** The first exception line of the cold load's Player.log is found; a clean log has none.
- **no-step-names-a-model-door.** The staging steps name no model door (claude, codex, an API, a helper launcher);
  the one model call is the judged look after them (`walk_look.py`).
- **the-model-watch-can-see.** The live acceptance's watch sees a claude child in the command's process tree, and sees
  none when there is none.
- **the-acceptance-verdict-needs-every-row.** The acceptance is PASS only when every row below passes.
- **a-station-past-the-map-edge-is-clamped.** A station rect is cut to the map's cells before its capture; a rect with
  no cell on the map is named as a missing capture.
- **a-station-wider-than-the-view-is-shot-zoomed-out.** A station rect that the bridge refuses at the camera's zoom
  ("does not fit in the viewport") is shot again zoomed out, a quarter larger root size each time, up to the camera's
  largest; the camera's zoom is then put back. A rect that fits is shot once. A rect that never fits stays a missing
  capture, with the refusal.
- **a-composed-mod-deploys-through-its-compose.** A mod folded into the composed Biomes mod (Biomes.compose.json)
  is deployed with `--compose biomes`, and the other mods of a joint walk ride `--with`; a standalone mod uses `--mod`.
- **an-unknown-game-is-refused-by-name.** `--game` with a name that is no game: exit 1, the name in the line.
- **a-bare-wsl-path-still-finds-windows-python.** On WSL with a bare `PATH` (no Windows dirs, as a systemd unit or bare
  shell gets) or an unset or dead `WSL_INTEROP`, `walk_stage.py` repairs the environment in place by finding `python.exe`
  in the Windows Python install dirs and picking a live `/run/WSL/*_interop` socket, printing a `NOTE (form, repaired):`
  line and continuing; only when no `python.exe` exists on `PATH` or in those dirs does it stop with exit 2.
- **no-save-that-names-a-removed-class-is-loaded.** At the decide step each save the staging will load is read for the
  classes of ours that it names (`save_classes.py`): the walk save itself (a save that names a class the source no longer
  holds is rebuilt, not loaded), each `{load}` step before the first `run` step, and each `run` step's `loads` (a list,
  `[]` for none, `{game}` for the staged game; a `run` step without `loads` is a bad config). A rebuild save that names
  such a class stops the staging there, exit 1, naming the save and the class; a save not on the game is a COULD NOT
  READ row, not a fault. Why: the Pyrelands walk look of 2026-12-13 21:27 PST rebuilt for minutes and then ended NOT
  READY on the one exception its 2026-11-29 site save logged at load (a class Ignition 0.2.0 removed). The fix is a save
  made on the current build, never a filter on the exception and never code that converts old saves.
- **a-rebuild-step-names-its-save-with-the-rebuilds-stamp.** `{stamp}` in a run step's args or a `{load}` name is the
  rebuild's stamp (the suffix of its save_as), so a step's own save never meets the save of an earlier rebuild, which the
  keeper refuses (Pyrelands `--rebuild`, ArchBig, 2026-12-13 22:42 PST: "PYRELANDS_WALK_REBUILT_STAGED.rws already exists").
- **a-save-built-before-a-rebuild-script-edit-is-rebuilt.** When `walk_stage.json` has a `rebuild` block, `walk_stage.py`
  hashes the `rebuild` config and every script file its `run` steps invoke (`rebuild_digest`) and writes a
  `<save>.walk_rebuild.sha256` sidecar beside each rebuilt save (copied alongside `.rws` by `bring_save`). A save whose
  sidecar records a different digest is rebuilt instead of loaded. A missing sidecar is no evidence that a standing
  save is stale; saves made before stamp recording remain loadable. Why: Pyrelands arrival 3
  (2026-12-14) edited `walk_build.py` in `abb151c2f7`, then `walk_stage.py` copied and loaded the older
  `PYRELANDS_0.3.0_WALK.rws` from another game because its mod list still matched, silently dropping every staging fix.
- **a-not-ready-line-stays-one-line.** When a staging stop or game-name error carries a multi-line reason (such as a
  RimWorld `SaveableFromNode` stack trace from `jawa/first_exception`), `walk_stage.py` collapses whitespace in its
  printed `NOT READY` verdict so the final stdout line still starts with `NOT READY <Mod> on <game>: <step>:` and names
  the whole fault, while `walk_stage.json` keeps the raw `why`.
- **despite-hold-stages-under-a-pipe-hold.** With `pipe off game:<g>` set (as `conductor_cards/walk.md` orders before
  staging a walk), `walk_stage.py` (and `walk_stage.py joint`) with `--despite-hold "<why>"` passes the pipe hold at
  `game_lock.run`, `deploy_custom_mods.py --apply`, `game_instance.py stop` and `game_instance.py launch`, leaves the
  `pipe off` switch set, and releases the driver lock when done. Without `--despite-hold` or with a blank reason it
  still refuses (exit 75, naming `--despite-hold` when none was passed); another live driver's lock, his OWNER driver
  lock and an unreadable control store still refuse even with `--despite-hold`.
- **a-staged-walk-leaves-the-game-held.** Before `walk_stage.py` prints READY and its lock frees, it holds the game for the
  user (`pipe off game:<name>`) when no hold stands, so no queued run takes the game that the staged walk stands on; a
  hold that stands is left as it is, `accept` leaves none, and a game that cannot be held or read is NOT READY. Why: the
  Jawa walk on ArchSmall was lost to a queued run between two holds (2026-12-31 3:20 PM PST).
- **a-rebuild-child-shares-the-bridge-lineage.** `bridge_phase` exports `RM_BRIDGE_LINEAGE`
  (`bridge_concurrency_guard.export_lineage`) before connecting RimBridge, so a rebuild script spawned by `_rebuild`
  shares the parent's lineage and `bridge_concurrency_guard.refuse_if_foreign_activity` (called by
  `northstar_site.fresh_quicktest_world` on a reused Playing game) does not mistake `walk_stage.py` for a foreign client
  while a client without that lineage is still stopped.

### Station labels (the user, 2026-12-06: "You failed to title the stations and what is needed at each for testing purposes yet again. Permanently modify the human walk preparation script/save to include this from now on, and ensure they are updated with what is being tested now.")

After the load and before the captures, the step `labels` places one floating label at each station through
`jawa/review_label` with the tag `walk_station`, and writes the save's sign sidecar, so a later load of the save shows
the labels with no new staging. The title is `STATION <n>: <NAME>` (a joint walk adds ` (<Mod>)`). The body has up to
three parts: LOOK (the station's `look`), TEST NOW (the station's `test_now`: what changed since his last walk of the
mod, at this station) and OPEN (one line for each deciding row that is not PASS, and each line of the station's `open`).

- **each-station-gets-a-label.** Each station of walk_stage.json gets exactly one label, at the station, in the cells of
  the map; the bridge phase clears the old `walk_station` labels first and reads back one label per station, else the
  stage is NOT READY at step `labels`.
- **a-label-holds-look-test-now-and-open.** The label body holds the station's LOOK, TEST NOW and OPEN parts, and the grid
  key `grid_key.md` shows the same three parts for each station.
- **a-label-size-is-tiny-small-or-medium.** No op is sent with a size outside tiny, small and medium; a walk_stage.json
  `label_size` outside them is a fault of form: medium is used and a note says so.
- **a-station-with-no-test-now-still-gets-a-label.** A station with no `test_now` is a fault of form: its label is written
  from its name (and its LOOK and OPEN), a `note:` line names it, and READY is not withheld.
- **the-labels-go-in-the-save-sidecar.** After the labels are placed and the keeper (if any) is saved, the bridge phase
  writes the sidecar of the save that READY names (`review_label save_sidecar`); a sidecar that does not hold every
  station label is NOT READY at step `labels`.
- **a-joint-walk-labels-each-mod.** A joint walk labels each station of each mod, with that mod's own OPEN lines.
- **a-stale-test-now-is-named.** When a commit changed the mod's source folder after the commit that last wrote a
  `test_now` line of walk_stage.json, the READY line says the TEST NOW text is stale and names those commits.
- **the-ready-line-counts-the-labels.** READY names the count of labels placed.

## Live acceptance (`walk_stage.py accept`, recorded in walk_stage_accept.json)

The acceptance stages with `--stage-only`: it proves the staging, which starts no model; the judged look has its own page.

Rows: `planted_exits_nonzero`, `planted_names_the_mod`, `real_exits_0_ready`, `read_save_loaded` (a fresh bridge read,
another process: the save named and Playing), `read_paused`, `read_zero_hostiles`, `capture_per_station` (one picture
file per station, on disk), `no_model_process`. READY is printed only after the bridge reads the save loaded and Playing,
0 hostile pawns, the tick unmoved over 2 s and after the captures, one picture per station, and no exception since the
load (jawa/first_exception) or in the cold load's Player.log. The game is held for the whole staging (game_lock.run): a
held game is refused, exit 75, and work goes to another game.

## Standing walk recovery (2026-12-15)

The configured walk name is a family: keepers written by staging have the suffix `_YYYYMMDD_HHMMSS`.
Offline simulation: yes; temporary Saves folders and a compressed store copy decide file selection, byte identity,
sidecar copying and stage dispatch without a game.

- **a-dated-walk-is-loaded-without-rebuilding.** Before rebuilding, staging tries the configured name and its SMALL
  twin, then dated keepers newest first, in the named game and the other local games. A compatible candidate passes
  the same mod-list, removed-class and recorded rebuild-stamp checks. A candidate from another game is copied with
  its labels and rebuild stamp under its own name; existing local saves are never overwritten. An incompatible
  candidate does not hide a later compatible candidate. `--rebuild` still asks for a rebuild.
- **a-stored-walk-is-loaded-without-rebuilding.** If games hold no compatible keeper, staging tries the same family
  in the runtime `range_saves/<Mod>` store and the repo's `version/range_saves` store. A gzip store copy is expanded
  into the game's Saves folder with identical save bytes, under its own name, and with any label and stamp sidecars.
  Other walk families are never selected.
- **a-walk-restart-does-not-wait-for-a-graceful-close.** A staging restart sends `game_instance stop --force` for
  its named instance. The existing stop's process ownership, pipe hold and bridge checks still decide permission.
  An unsuccessful stop is a staging fault; a game that is already down receives no stop.
- **walk-config-declared-interferers-reach-look-stations.** A mod's `walk_stage.json` may declare intentional walk-site
  elements in `declared` (validated via `site_watch.check_declared`, merged in joint walks, forwarded by `stage_job`,
  and appended to `walk_look.WALK_DECLARED` in `look_stations.json`), so `walk_look.site_check` excuses only what the
  walk explicitly declares (such as Ignition's staged fires and `RM_SmokySky`) while still refusing undeclared
  interferers such as a lingering `WeatherController` or map-0 hostiles.
- **a-rebuild-failure-shows-the-refusal-not-telemetry.** When a rebuild child exits non-zero, `walk_stage._rebuild`
  summarizes its trailing substantive lines (skipping trailing `[scene-telemetry]` and `[bridge split]` footers when
  preceded by output such as `REFUSED: ...`, and falling back to the raw tail when only telemetry lines were printed)
  so the `NOT READY` verdict names the real refusal instead of only bridge telemetry.
- **a-stale-clone-refuses-to-deploy.** Before taking the game lock (and before running `deploy_custom_mods.py` if
  `deploy()` is called directly), `walk_stage.py` fetches `origin/main` (`--no-tags`) and checks
  `HEAD..FETCH_HEAD -- src/RimMandrake` (`clone_behind`). Unrelated ledger publishes outside `src/RimMandrake` do not
  block staging; a clone behind `origin/main` under `src/RimMandrake` stops at step `deploy` (exit 1), naming the
  commit count, up to five commits it is behind and `./sync`, and neither holds the game lock nor deploys; a failed
  fetch or rev-list stops `COULD NOT LOOK` (exit 2) with git's error. Why: on 2026-12-15 `walk_stage.py` deployed from
  an unsynced bench seat clone and put an old FlowWorks DLL back on ArchBig.

Enforced by: `src/RimMandrake/Utils/selftest_walk_stage.py`.
