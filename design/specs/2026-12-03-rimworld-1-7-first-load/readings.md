# RimWorld 1.7 on ArchBig: the first loads (2026-12-03)

Item `RIMMANDRAKE_READY_ARCHBIG_ONE_SEVEN_FOR_HIS_SITTING_TONIGHT`. ArchBig runs RimWorld 1.7.5028 rev893 (Waylith,
Harmony Mod 3.0.4.0, Harmony library 3.0.0.0-rc.7) since Steam updated it at 13:38 PST. All loads were started by
`game_instance.py launch ArchBig`, behind his windows. Times are PST. The 1.6 figures come from ArchSmall (1.6.4871
rev591). ArchSmall was not started or changed by this run.

## Start the sitting

ArchBig is stopped and its lock is free. Its `ModsConfig.xml` holds the sitting list: 22 mods, stamped
`1.7.5028 rev893`. The list is the joint list of Ignition, FlowWorks and Gimme Some Slack, and it includes the zoom mod
`ray1203.simplecamerasetting`. Load 4 proved that this list loads. The one command:

    python3 src/RimMandrake/Utils/game_instance.py launch ArchBig --wait --front "the owner's sitting on RimWorld 1.7" --despite-hold "the owner's sitting on RimWorld 1.7 tonight"

`--despite-hold` is needed while `pipe off game:ArchBig` (act ct_000588) stands. Saves staged in ArchBig's Saves folder:

- `EarlyLook_Ignition_0.1.0`: Ignition's early look. Grid key:
  `design/concepts/Ignition/version/in_game/visit_1/early_look_grid_key.md`.
- `GSS_030_WALK_REBUILT_20261201_074844`: Gimme Some Slack's 0.3.0 walk map. Its stations are in
  `design/concepts/GimmeSomeSlack/version/walk_stage.json`. On the 39-mod list it opened eleven VEF "New faction"
  dialogs that pause the game (a list effect). Close each with "Do nothing". On the 22-mod sitting list this was not
  tried.

To write the sitting list again (for example after a `--restore`):
`python3 src/RimMandrake/Utils/modset_builder.py --tier joint__mods__mandrake_rm_ignition__mandrake_rm_biomes__ray1203_simplecamerasetting__void_charactereditor__flowworks_list__gimmesomeslack_walk --apply`.
That name parses only with the joint repair that landed with this page (see "Tool changes").

## One row for each load

| load | mod list | seconds to the bridge | first exception | errors by mod | tick rate at speed 3 | 1.6 reading beside it |
|---|---|---|---|---|---|---|
| 1 (15:24) | Ignition's small list as written (17 mods, stamped 1.6.4871 rev591); the game reset it to Core + 5 DLC (6 mods) | none: no bridge mod after the reset, and no main menu came in 8 min (UNRESOLVED, below) MEASURED | 15:25:24.068 `Root level exception in OnGUI(): System.NullReferenceException` at `Verse.Prefs.get_UIScale()`, before `Root.Start` ran MEASURED | 4 ERROR, all that OnGUI exception (engine); 0 of our mods MEASURED | UNMEASURED: no map | 1.6 keeps a 1.6-stamped list; no reset |
| 2 (15:35) | Ignition's small list, 17 mods, stamped 1.7 | 36 s from the launch command to `[RimBridge] GABP server running standalone on port 5174` MEASURED | none MEASURED | 1 ERROR: the TruffleMole texture (`swanimals/BiomesTeam/BMT_Caverns/...`), also on 1.6. WARN of ours: 15 `probably needs a StaticConstructorOnStartup` (the same 15 on 1.6); 1 JawaBench `null-texture probe NOT installed` (new on 1.7) MEASURED | Ignition early-look save: 104.8 ticks/s over 618 ticks with the grass field burning (mean tick 9.3 ms); 231.9 ticks/s over 3012 ticks after it burned down MEASURED | 119 s to the bridge on 17 mods (Ignition live pass 1, ArchSmall). 16 to 55 ticks/s in pass 1's scripted scenarios: not the same conditions, so no same-save 1.6 rate exists |
| 3 (15:51) | joint list of ExplosiveKnockback, FlowWorks, Gimme Some Slack, Pyrelands, WreckedMachines: 39 mods | 62 s MEASURED | none MEASURED | 48 ERROR, all list faults: RimUtinni Patches 27 (`PatchOperationConditional` on genes of mods not on the list), 10 `VAEWaste_*` PawnKindDefs, 3 JobDefs, 2 HediffDefs, 3 `OuterRim_StormtrooperTraining` cross-references, 3 config errors (`PirateYttakin`, `CannibalPirate`, `BasicMechtech`). The same set shows in two 1.6 logs of similar lists. WARN of ours: 15 StaticConstructorOnStartup, JawaBench null-texture probe MEASURED | Gimme Some Slack walk save: 325.9 ticks/s over 689 ticks (mean tick 1.8 ms), after its eleven faction dialogs were closed MEASURED | 1.6 has no reading of this list: UNMEASURED |
| 4 (16:09) | the sitting list: Ignition, FlowWorks and Gimme Some Slack joint, 22 mods | 64 s MEASURED | none MEASURED | 1 ERROR: TruffleMole texture (as 1.6); no Harmony miss MEASURED | not read: this load proved only the list | 1.6 has no reading of this list: UNMEASURED |

Harmony, every load with our mods: the 18 `[RimMandrake.*] Harmony: patched N, missing M` self-reports equal ArchSmall's
1.6 log line for line, every one `missing 0`. No line of the 1.7 logs names a rejected, failed or invalid patch.
Bridge and JawaBench: `rimbridge/get_bridge_status` answers through our client, JawaBench registers 468 tools,
1 companion warning.

Save loads on 1.7: the Ignition save loaded in 2.8 s with 1 ERROR (`Tried to get CurKindLifeStage from humanlike pawn`
from FlowWorks' `RM_Swim.ProfileOf`, also on 1.6) and the expected `Loaded file (Map) is from version 1.6.4871 rev591`.
The Gimme Some Slack save loaded in 7.5 s with 6 `Could not load reference to Verse.ThingDef named Meat_RM_Bileworm`
(the save holds meat of a mod not on the list) and 1 `CurKindLifeStage` (as 1.6).

## What Ignition looks like on 1.7

Captures of the three grid-key stations, at tick 3743 and at tick 6702, are in
`C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Screenshots\rm17_ign_*.png`. The 1.6
reference is ArchSmall's `whole_fire_whole_fire_END_settled.png` of `dn_turn_north` at tick 6702
(`D:\ClaudeWork\rimmandrake\scratch\scene_runs\20261203T115233_dn_turn_north_ArchSmall_60084\`).

- At tick 6702 the whole-fire station draws as on 1.6: the same orange morning light, the long wall shadows of both
  rooms, the burn scars, the embers and the pawns.
- At tick 3743 (06:30) the whole map is deep red and the rooms cast no shadow. That is the dawn light, not a fault:
  the same station turns orange with shadows by tick 6702.
- The burning field draws its flames and flame glow. The plume station shows the campfire and a pale smoke streak
  north of it.
- No smoke, ember, shader or texture fault was seen. No log line names one.

## Gimme Some Slack on 1.7 (the Conductor's probe, ct_000592)

Captures of stations 1, 5, 15, 25, 33, 39, 43 and 47 are in the same Screenshots folder (`rm17_gss_*.png`). The 1.6
reference is the walk capture of the same save,
`D:\ClaudeWork\rimmandrake\showings\walk_stage_GimmeSomeSlack_20261201_074821\`.

- Draws right: the cord paths with their loops and tangles, the poles and the overhead spans, the plugs and junction
  knots, the cut-end sparks, switches, lamps, batteries, wall shadows, the gravship pad and the grav core's glow.
- Draws wrong: the ground cords lose their texture. On 1.6 the scrapper cords at station 1 are rust-flecked and the
  cords at stations 15 and 39 are striped. On 1.7 every ground cord draws as a flat dark brown line. No log line names
  the fault.
- The station signs (JawaBench review signs) draw their text larger on 1.7, so the title of station 1 runs past its
  capture.

## Not plug and play

Each line names the log line or the capture that shows it.

- Our tools could not see a 1.7 game. The process is `RimWorld.exe`; every process read of ours named
  `RimWorldWin64.exe` (`game_instance`, the `launch_behind` focus guard, and through them `modset_builder`'s
  game-running guard). Fixed at `f79779bc`.
- 1.7 moved the log: `Log file:  C:\Users\Mandrake\AppData\LocalLow\Ludeon Studios\RimWorld by Ludeon Studios\Logs\Player.log`.
  The first start also removed the root `Player.log` and `Player-prev.log`. The bridge client said
  `No bridge token found (CLI, env GABP_TOKEN, or Player.log)` while the bridge ran. Fixed at `f79779bc` in
  `game_paths` and `rimbridge_client`. Many more tools still name the root file, `RimWorldWin64` or
  `RimWorldWin64_Data` and are not on the sitting path, among them `rimflow/wrapup.py` (`PREV_LOG_*`),
  `belt_watchdog.py`, `coldstart_crashes.py`, `focus_probe.py` and `game_focus.py`. The census of all of them (54
  files outside the selftests, and 87 C# build files that name the old reference folder) is in
  `design/specs/2026-12-03-rimworld-1-7-move/strategy.md` §4.
- The log has a new format: `2026-12-03 15:36:17.594  INFO [Verse] text`, and a stack under every line, warnings
  included. A count of error lines must count only the timestamped head lines.
- A list stamped 1.6 is thrown away: `Mods config data is from version 1.6.4871 rev591 while we are running
  1.7.5028 rev893. Resetting.` The game writes Core + 5 DLC to disk. `modset_builder` now stamps the reading game's
  version (fixed at `f79779bc`). A list copied back whole (`--restore`,
  `modlist_swap.py --restore`) still carries 1.6 and is reset again.
- Load 1 stalled. After the reset to Core + 5 DLC, the load stopped in `LoadAllPlayData` with no main menu for 8 min.
  The process was idle (0.1 core, no disk reads, GPU drawing). It was the first 1.7 start, and the `launch_behind`
  guard sent an Alt key at 15:25:23 (its log, `route: alt`) before `Root.Start`. The OnGUI exception at
  `Prefs.get_UIScale` came from that key pass. Loads 2, 3 and 4 did not stall. UNRESOLVED: no cause is known.
- JawaBench, our bridge companion, loses two instruments on 1.7:
  `[JawaBench] null-texture probe NOT installed: overload UnityEngine.GUI.DrawTexture(...) not found` and
  `[JawaBench] TPS sampler disabled after an exception: tick-prefix: MissingMethodException: Method not found: 'Int64 UnityEngine.Profiling.Profiler.GetAllocatedMemoryForGraphicsDriver()'`.
  The tick-rate readings on this page come from `jawa/time_clock` and do not use the sampler.
- Gimme Some Slack's ground cords draw flat on 1.7 (above). No log line.
- The station signs draw larger text on 1.7 (above).
- The debug log window opens at the main menu on the mods' metadata warnings (`needs to have <downloadUrl>`), before
  JawaBench's suppressor loads. Whether 1.6 does the same on these lists: UNMEASURED.
- A joint list that includes Ignition was refused by name: `modset_builder has no tier joint__mods__...`. Ignition's
  small list names a `mods__` tier, and the `joint__` parser took only named tiers. Repaired in this run. A joint of all
  five advancing mods still makes a name over 160 characters (`MODS_TIER_MAX`) and is refused with the same message,
  which does not name the cap.

## Tool changes of this run

- `f79779bc`: `game_instance` and `launch_behind` see `RimWorld.exe`; `game_paths` and `rimbridge_client` read the newer
  of the root and `Logs` `Player.log`; `modset_builder.write_config` stamps the reading game's version when the
  major.minor differs. Each with a test, red on the parent and green on the fix.
- The landing of this page: `modset_builder.joint_parts` takes a `mods__` part. Test
  `t_joint_tier_takes_a_mods_tier_part` in `src/RimMandrake/rimflow/selftest_joint_walk.py`, red on the parent and
  green on the fix.

## Evidence

Logs of loads 1 to 4, copied before each restart: `D:\ClaudeWork\scratch\rm17\` (`load1_Player.log`,
`load3_Player.log`, `load3b_gss_Player.log`, `load4_sitting_Player.log`). Load 2's log was not kept whole: 1.7 keeps
one previous log, and loads 3 and 4 rotated it away. Its error and warning lines are in `load2_err.txt` there, and its
readings are in the item's PROGRESS note of 15:40. The log strings that decide each row were written before the first launch: `D:\ClaudeWork\scratch\rm17\deciding_strings.md`. Captures: ArchBig's Screenshots folder, `rm17_*`. The probes:
`Transient/rm17/part3.py` and `Transient/rm17/advance.py` in the run's clone (not committed).
