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

## Restart 1 (2026-12-11 22:50 - 2026-12-12 02:00 PST)

Found and fixed (landed d7ecc500b5; polish 0f9855ae1f), each new test red on the old code:
- The standing colonist was ASLEEP: the time pin holds the tick of its arm while staging runs the real clock (30000
  ticks), so the range saved at 00:12 and every read pinned midnight. range_live.save now releases the pin and sets noon.
- The quiet profile held only pawns its arm saw: scene_range.rehearse re-arms quiet() after each stage.
- Free colonists took other runs' work: scene_modcheck confine_to / RUN_AREA (one allowed area, painted per run).
- 12 of 16 colonists had Construction off: validation._colonist switches it on (Research only for researchers); an
  unable colonist is drafted aside and another made (COLONIST_TRIES 3).
- sc_no_handouts: 134 of 180 staged machines destroyed by overlapping levels -> footprint packing (_sizes, _shelf);
  _build refuses a build that destroys a staged thing. sc_no_handouts now PASSES on the range.
- Study records survived the research reset (FinishProject force-completes them): new bridge action
  jawa/study_record action=reset|reset_all (fresh record, never removal); _start calls reset_all. Deployed to ArchSmall.
- jawa/designate_batch now claims a non-player building when adding Uninstall (as Designator_Uninstall does); without
  it WorkGiver_Uninstall refused sc_carry_wreck_home's unowned wreck. Deployed? NO: this C# landed after the last
  ArchSmall deploy (23:43 PST). Deploy before the next rehearsal (block in skills/rimbridge-companion/SKILL.md §1).
- scene.scene_imports reads spec_from_file_location's path: validation.py is now a range input (a stale range was reused).
- sc_component_gate reads the Refurbished smelter's own row; _pin names downed pawns as not cast.

Rehearsal 10 (diagnostic, smelter_comes_home, before the designate claim fix): all nulls clean; sc_no_handouts PASS.
Step replay (harness /mnt/d/ClaudeWork/rimmandrake/scratch/wm_port/harness/stepread.py <clone> <run,run>): smelters of
sc_repair_on_machine (104,136), sc_repair_cancelled (165,136) and sc_component_gate (174,204) STAND after the reads of
sc_no_handouts and sc_carry_wreck_home, and are GONE by their own reads in rehearsal 10.

Fresh read of d7ecc500b5: ENDED (Codex gpt-6.2-sol, 01:56 PST): one FIX on range_scenes.py, withdrawn by the reader's
repair (the packet omitted test_table.json's bars). Record: /mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/d7ecc500b5f6dd1ea34c529dbd885d8e53cad551.
The companion with the designate claim is deployed to ArchSmall (01:55 PST); WreckedMachines redeployed (WRONG_BUILD).

Rehearsal 11 (fresh staging, 02:00-02:20 PST): SITE at the first restore: "Could not load reference to
ResearchProjectDef AdvancedPsychicRituals" + "Null key ... label=knowledge". The dangling Anomaly knowledge key of a
Cherry-Picker-cut project is still written into the saved range after the stage's research reset. It was likely hidden
in rehearsals 5-10: range_live._baseline_errors counts an error only when its repeat count rises, and the long-lived
game had logged it before; each restart (deploys) makes it visible again.

Next (group 1 continues), in this order:
1. Find what writes the knowledge key after research_bulk reset_all (load the empty range, stage one bay, save, grep the
   .rws for AdvancedPsychicRituals; suspects: ResetAllProgress itself, a finish_project of a run's start, Research
   Reinvented). Remove it at its source, or have the stage drop knowledge entries of defs not in DefDatabase before the
   save (a bridge action beside research_bulk). Also make the null's error census count an error seen at a load as new.
2. Then step-replay sc_study_opens_first_project and sc_second_study
   with stepread.py to find what removes the three smelters (suspects: the study flow's bench/research finish, a
   "second wreck needs no study" act; all three are AutomatedSmelter defs, two Wrecked, one Kludged).
3. The clock stall "stood still for 60 s, a window that pauses the game?" recurs (sc_component_gate rehearsal 3,
   sc_study_opens_first_project rehearsal 10, sc_carry_wreck_home step replay): find the window (rimworld window list at
   the stall) and close it in the library.
4. Then full rehearsal on a free game (python3 src/RimMandrake/Utils/range_live.py rehearse WreckedMachines --game
   ArchSmall --speed Ultrafast under waitalive --progress /mnt/d/ClaudeWork/rimmandrake/scratch/bridge_calls.jsonl).
   from_saves_of_play reads UNMEASURED until wm_whole_journey_start and RM_WM_OLD_SAVE_BEFORE_THE_MOD exist.
5. Polish lines left (other boundary pages; large or feature): scene-library polish.md scene.py lines,
   bridge_review polish.md JawaBenchMapTools line, WM polish.md lines 47 (commit via git) and 73 (signal listener: a feature).
Every mod's range is stale after d7ecc500b5 (scene_range.py, range_live.py, scene.py are range inputs): UtilityCreatures
and Ignition rehearse again.
Then groups: ExplosiveKnockback (65 checks), UtilityCreatures (delete _fresh_map/bay-None staging, rehearse), FlowWorks,
GimmeSomeSlack, Graffiti, Pyrelands (joined at restart 1, not started), DirectSun and Ignition when their holders end.

Games: ArchSmall released at 02:00 PST on wreckedmachines_solo with the study_record companion; the staged diagnostic
range is RM_Range_WreckedMachines_DIAGNOSTIC in instance b.
