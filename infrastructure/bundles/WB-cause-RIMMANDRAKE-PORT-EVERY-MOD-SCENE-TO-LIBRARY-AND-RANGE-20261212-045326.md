# WB-cause-RIMMANDRAKE-PORT-EVERY-MOD-SCENE-TO-LIBRARY-AND-RANGE-20261212-045326

State: working. 5 members, 0 closed. Segment 1 (2026-12-11, Archmagi clone `RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE.det`).

## Classes (read 2026-12-11 21:00 PST)

- `RIMMANDRAKE_PORT_WRECKEDMACHINES_SCENES_ONTO_QUIET_RANGE`: REAL. `range_live.py check WreckedMachines` reads
  REFUSED "no range.json". 27 live runs are modcheck chains in `src/RimMandrake/WreckedMachines/validation.py`
  (`modcheck/cli.py run WreckedMachines --chains scene_<x>`); each chain's staging ends at `START_MARK(t, sid)`.
- `RIMMANDRAKE_PORT_DIRECTSUN_SCENES_ONTO_QUIET_RANGE`: REFUSED files-held,
  run:rm-detached-bench-rimmandrake-drive-directsun-in-game-acce-1797037217 (SteveDesktop, alive 21:00 PST).
- `RIMMANDRAKE_PORT_IGNITION_SCENES_ONTO_QUIET_RANGE`: REFUSED files-held,
  run:rm-detached-bench-rimmandrake-ignition-0-2-0-walk-make-the-1797046565 (Archmagi, holds ArchBig, edits Ignition staging).
- `RIMMANDRAKE_PORT_EXPLOSIVEKNOCKBACK_SCENES_ONTO_QUIET_RANGE`: REAL, large (65 live checks). Its repair run ended; free.
- `RIMMANDRAKE_PORT_UTILITYCREATURES_SCENES_ONTO_QUIET_RANGE`: REAL, small. Adapter exists; range stale; old staging
  left in `validation.py` (`_fresh_map`, `_map_centre`, bay-None branches, `sc_*` chains, `main --scene`).
  The mod rests (version passed).

## Group 1 (in hand): WreckedMachines

Design taken (the ticket asks to decide it):
- One generic library piece, `src/RimMandrake/Utils/scene_modcheck.py`, runs a modcheck chain on a range bay.
  `stage` runs the chain up to its START_MARK and records the bay writes; `read` runs the chain again: before the mark,
  bay writes come from the record (they are in the saved range) and every other call (reads, research, settings) is
  live; after the mark, all is live. `jawa/safe_advance` maps to the session clock; a save and load inside a scene is
  a session-aware reload. Any mod whose live checks are modcheck chains reuses it.
- Runs that generate world maps read in `read` and drop their maps (`jawa/settlement_remove mode=map`).


Built (segment 1, landed in one publish):
- `src/RimMandrake/Utils/scene_modcheck.py` + `selftest_scene_modcheck.py` (8 tests, each red on a planted fault).
- `src/RimMandrake/WreckedMachines/range_scenes.py` + `selftest_wm_range.py` (6 tests, each red on a planted fault);
  `range.json`; live plan 3 -> 5 scenarios (same 27 runs): smelter_comes_home, wrecks_in_the_world,
  ancient_factory_floor, switches_off, from_saves_of_play. `live_plan.py check` reads OK once landed.
- Library fault fixed: `range_live.LibraryDriver.stage` renews the pins (test_long_stage_renews_pins, red first).
- validation.py: `_items` lays full stacks; `_loaded_maps` reads the listing under `details`; `_hour` reads
  `game.hour` (jawa/time_clock has no hour, so sc_three_looks_rows' start could never pass).
- Decisions: `sc_cannery_tier` reads on the solo range (solo holds Vanilla Cooking Expanded);
  `sc_study_without_research_reinvented` stays on its own tier through its modcheck chain (the range loads RR);
  map-generating and save-loading runs place their start in the read (LIVE_START).

Rehearsal 3 (ArchSmall, Ultrafast, 2026-12-11 21:53-22:14 PST): staged all bays, null runs PASS, saved, restore
clean; smelter_comes_home read in 1118 s, 11 of 12 bars read, then INCOMPLETE: `inv_ancient_component` UNMEASURED
(sc_component_gate: "the range clock stopped after 1945 of 2500 tick(s): fault"; the clock's detail is now in the
message). Record: `design/concepts/WreckedMachines/version/range_rehearsal.json`.

Landed 1ae1f3f366. Fresh read (Codex) of it: one FIX, repaired by the reader at 66f2cc0d16 (a replay that left a
staged write unconsumed could reach the mark and act live; now UNMEASURED at the mark); the other finding withdrawn.
Read ended. Filing refusal for the load error resolved `--did-it 1ae1f3f366`.

Rehearsal 4 (`--scene smelter_comes_home`, 22:24-22:40 PST): PARTIAL as a diagnostic, all 12 bars read, the clock
fault did not recur. FAILs remain; their common sign is a colonist that does not work.
Experiment (raw bridge, no session, 22:45 PST): load RM_Range_WreckedMachines_DIAGNOSTIC; `jawa/stop_job` on
Human82328 (sc_carry_wreck_home's colonist; beforeJob Wait); Uninstall designation on the wreck at (130,44), 6 cells
away; 1000 ticks of `jawa/safe_advance`: the colonist stays at (136,40), no MinifiedThing. Probe script:
`/mnt/d/ClaudeWork/rimmandrake/scratch/wm_port/workprobe.py` (run with python.exe, RM_GAME_INSTANCE=b).

Next (group 1 continues), in this order:
1. Find why a staged colonist stands still after the load: read its stun, job and Construction priority
   (list_pawns gives stunned/stunTicksLeft; pawn_get gives no job); compare with a colonist spawned after the load.
   Theories: a Wait pin outlives stop_job; the colonist is stunned or unable to construct; the load leaves the map's
   pawns unticked off the current map (the green room is current after load).
2. Suspected instrument faults on the range (HARNESS/SITE until proven MOD): colonists released from `jawa/pen_pin`
   do not work (sc_carry_wreck_home: no uninstall; sc_repair_on_machine: levels stay Wrecked); sc_no_handouts' read
   finds no alloy-forge wreck at its staged cell after the load; sc_marks_agree's start: Refurbished smelter unpowered;
   sc_uninstall_during_repair's start: no materials delivered. Starts that want "a starting save of play"
   (sc_second_study, sc_repair_needs_ground) read FAIL by the chain's own design.
3. Then full rehearsal; from_saves_of_play reads UNMEASURED until `wm_whole_journey_start` and
   `RM_WM_OLD_SAVE_BEFORE_THE_MOD` exist (neither is on Archmagi): that scene is last, so all others record first.
Then groups: ExplosiveKnockback (65 checks; check its chains for a start mark), UtilityCreatures (delete
`_fresh_map`/bay-None staging, rehearse), DirectSun and Ignition when their holders end.

Games: ArchSmall released 22:50 PST, left running on wreckedmachines_solo; RM_Range_WreckedMachines(_DIAGNOSTIC) saves in instance b.
