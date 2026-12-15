# The sitting stepper, version 0.1.0

Item: RIMMANDRAKE_BUILD_THE_SITTING_STEPPER_LOAD_A_SAVED_SCENE_SAY.
Code: `src/RimMandrake/Utils/sitting_step.py`. Tests: `src/RimMandrake/Utils/selftest_sitting_step.py`.

The user's order of 2026-12-14 asks for one tool: load a saved test map, say what is about to be tested, run the test
as the pipeline runs it with the camera on the place, say the result without leaving the scenario, and control the
pause and the speed so that the user can see it. The Conductor drives the tool at the game while the user watches.

Offline simulation: yes, for the reading of the plan and the saves, for the order of the steps, for the pause acts and
for the verdict of a step, against a fake driver. No, for what the game does during a step: a fake driver proves the
protocol of the tool, never an observation of RimWorld.

## What it reads

- The scenarios of the mod: `design/concepts/<Mod>/version/live_plan.md` (`live_plan.parse`): the checks each scenario
  runs, the bars it decides, its PASS reading and its FAIL reading.
- The checks: `design/concepts/<Mod>/version/test_table.json` `tests.<check>`: the `command` that the pipeline runs,
  `observes`, `for_bar`.
- The saves: the keeper saves `SITTING_<Mod>_<n>_<scenario>[_<scene>]` (and `GSS_SITTING_<n>_...` for Gimme Some Slack)
  in the Saves folder of each game on this machine, and on SteveDesktop through `ssh mandrake@stevedesktop-wsl`. A name
  that ends `_AFTER` is the scene after its run: it is listed beside its scene and is never the scene.
- The part file: `design/concepts/<Mod>/version/sitting_steps.json` (optional; the mod's own tool writes it, its `doc` line names
  the tool): `parts.<scene part>.<check>` is the command of that check for a save whose scene part is that key. A mod
  uses it for a keeper save of a block of a dense proof (Gimme Some Slack: `proof_all_<block>`), whose checks have no command of
  their own in the test table (the table names the script, not a command that runs one scene).
- The place: the camera that the save remembers (`rememberedCameraPos` in the save file); the staging run framed the
  scene before it saved. A row of a staging page `design/RimMandrake/*scene_sitting*.md` that names the save gives
  the place name.

## The commands

```
python3 src/RimMandrake/Utils/sitting_step.py list  <Mod> [--no-remote]
python3 src/RimMandrake/Utils/sitting_step.py load  <Mod> <scene> --game <G> [--with-owner "<his words>"]
python3 src/RimMandrake/Utils/sitting_step.py run   <Mod> <scene> --game <G> [--step] [--with-owner "<his words>"]
python3 src/RimMandrake/Utils/sitting_step.py next  <Mod> <scene> --game <G>
python3 src/RimMandrake/Utils/sitting_step.py reset <Mod> <scene> --game <G>
```

`<scene>` is a keeper save name, or its part after the scenario number (`1_workshop_floor_and_looks_switch_light`),
or its scene part (`switch_light`). A name that fits more than one save refuses and lists them.

## Promises

- **test_list_names_save_place_bars_and_last_result**: `list` prints one row per keeper save of the mod: the save, the
  scenario, the checks it runs, the bars it decides, the place, the grain, and the last result of the stepper's own
  log, or `no result recorded`. A save on no game reads `no keeper save found`, and a scenario with no save reads so.
  A machine that could not be read is named with its cause, never read as "no save".
- **test_block_keeper_save_runs_the_commands_of_its_part_file**: a save whose scene part is a key of `parts` runs only the
  checks that the part lists and the scenario runs, each by the part's command (never the table's). A part file that does
  not parse refuses with a `REPAIR:` line; it is never read as "no part". Gimme Some Slack's file is written and checked by
  `northstar/sitting_steps.py write|check` (selftest `northstar/selftest_gss_sitting_steps.py`): each command is
  `proof_all.py --live --no-shots --only <block> --rows-of <scene>`, which runs ONE block and prints the scene's verdict over
  that block's rows only (exit 0 PASS, 1 FAIL, 2 UNMEASURED). It is not the scene's whole verdict: the offline rows and the
  other blocks' rows are not read, and `list` says so in the step's grain (the command loads the clean saved site itself).
- **test_scene_part_picks_its_checks**: the scene part of a save name picks the scenario's checks that it names (the
  exact id, an id that starts with it, the stem of the command's script, or the words of the id). A part that names
  none runs every check of the scenario, and `list` says so.
- **test_load_ends_paused_on_the_place_and_prints_the_claims**: `load` claims the game for the caller, copies the save
  to that game when it is absent, refuses before any load when the save needs a mod that the game has not loaded,
  loads the save, checks that the bridge reads that save in play, answers the known load windows, pauses, verifies the
  pause by two tick reads 2 s apart, puts the camera on the place at play zoom, and prints each claim: what the player
  should see, the PASS reading and the FAIL reading. It prints the seconds of each part and the total.
- **test_every_time_act_is_named_with_tick_and_clock**: each pause or speed change of the tool is one printed line:
  the act, the tick, the Pacific clock time and what the readback showed.
- **test_run_prints_each_step_before_and_after**: before each step `run` prints the step, its command or bridge call,
  the expected reading and what it does to time. After the step it prints the reading, the seconds, the ticks that
  passed, and PASS, FAIL, UNMEASURED or CANNOT LOOK with the cause.
- **test_step_mode_stops_after_each_step_and_next_goes_on**: `run --step` runs one step, pauses, writes its place in
  `Transient/sitting/<Mod>/<scene>.state.json` and ends. `next` runs the following step. No process waits between
  steps, so a caller with no terminal (the Conductor's Bash) can drive it. `next` after the last step says so.
- **test_every_end_is_paused_with_no_reload**: every `run`, every step under `--step`, and every failure ends with the
  tool's pause act. The tool never loads, restores or leaves to the menu in `run` or `next`; only `load` and `reset`
  load. A command of the pipeline that loads a save itself is seen (the game's epoch or save moved) and printed as
  such.
- **test_scene_not_loaded_cannot_look**: a `run` on a game that holds another save reads CANNOT LOOK on its first step
  with the `load` command, and runs no check.
- **test_command_verdict_reads_rows_then_exit_code**: the verdict of a command step comes from the lines of its output
  that name the check with a status word; else from the exit code (0 PASS, 1 FAIL, 2 UNMEASURED, 3 CANNOT LOOK). A
  traceback reads UNMEASURED with its last line. A check with no runnable command reads CANNOT LOOK and names the text
  that the table holds.
- **test_a_script_that_asks_for_windows_python_is_rerun_there**: a command that the table writes `python3 ...` and whose
  script reaches the bridge dies with `Re-run under Windows Python:  python.exe <argv>` (rimbridge_client under WSL: the bridge
  binds Windows loopback). The step runs that line once, says so, and reads the re-run. The refusal is never a reading of the
  scene (found 2026-12-14 on `sc_every_switch_off` and `sc_zero_four_switches_live`, which read UNMEASURED after 3 s).
  A failure with no such line runs once.
- **test_step_log_has_one_line_per_step**: each step appends one line to `Transient/sitting/<Mod>/<scene>.md`.

- **test_a_rows_of_line_decides_the_step_over_a_row_line_with_a_longer_name**: a runner's own `ROWS_OF <check> <STATUS>` line
  (`proof_all.py --rows-of`) is the step's verdict. A row line whose id begins with the check's name (`SC_shock_reach_deck_cord_per_value`
  for `sc_shock_reach`) names the check too, and its detail dict can hold the word FAIL; it read FAIL while the runner read PASS
  (found 2026-12-14). Another scene's `ROWS_OF` line decides nothing.
- **test_exit_one_with_no_failed_row_is_not_a_fail**: with no line that names the check, the rows the output prints decide before the
  exit code: a FAIL row is FAIL; exit 1 with no FAIL row and an UNMEASURED or COULD NOT LOOK row is UNMEASURED; only an output with no
  row falls to the exit code (found 2026-12-14: 7 PASS and 1 UNMEASURED judge-look row read FAIL).
- **test_a_bracket_note_with_a_clause_after_it_is_no_argument**: a table command `<command> (note); clause` keeps the note and the
  clause as prose; the clause's words (`planted: add --planted`) are never arguments (found 2026-12-14: the planted control ran).
- **test_an_output_folder_does_not_carry_the_save_name**: the `<out dir>` of a step is `Transient/sitting/<Mod>/o`, so no path
  that a Windows program gets exceeds MAX_PATH over the `\\wsl.localhost` route.

## The grain, and what the stepper does not cut

The stepper runs each check by the command that `test_table.json` names, the pipeline's own command, through
`game_lock.py run` (the same aim and lock as a pipeline run). A command stages, acts and reads inside itself. The
stepper does not cut a command into smaller steps, because that needs a change of the mod's test. `list` names the
grain of each mod. What a command does to the scenario is the command's own act and is printed:

- `scene_runner.py` and the runners on it (`knockback_runner.py`): saves before and reloads after (its docstring), so
  the scene is not left as the test left it.
- `range_live.py visit`: loads the saved range itself and reads the saved bays (`design/specs/2026-12-10-quiet-range/boundary.md`).
- the other commands: not read by the stepper; the epoch check prints a load when one happens.

## Limits

- No time limit on a command. Danger weighed: a hung command holds the sitting. The user and the Conductor are at the
  game, the run prints each step, and Ctrl-C ends it; a limit would end a long proof (one GSS proof runs about an
  hour) for no named harm.
- The pause check waits 2 s between two tick reads (the same as `walk_stage.py`'s pause check).

## Not promised

- The stepper never judges a capture and never writes a pass row: its verdicts are readings for the sitting.
- A game on the other machine is driven there: run the stepper on SteveDesktop through the route.
