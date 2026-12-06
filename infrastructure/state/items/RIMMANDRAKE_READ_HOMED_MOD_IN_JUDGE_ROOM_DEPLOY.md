# RIMMANDRAKE_READ_HOMED_MOD_IN_JUDGE_ROOM_DEPLOY

A mod whose code lies in other mods' folders names those folders in `design/concepts/<Mod>/code_home.json`
(item `RIMMANDRAKE_READ_MOD_CODE_HOME_DIRECTSUN_HAS_NO_FOLDER`). DirectSun is the first such mod. It has seven homes:
CreatureBehaviors, EnvironmentalHazards, TheForge, TerminalBiomes, Greentide, SolarMirrors and LongShade.
`mod_built.py`, `maturation.game_build`, `maturation.run_diff`, `rerun_relation.py` and `small_list.py` read those
homes. The readers below still read only `src/RimMandrake/<Mod>`, so for DirectSun they read nothing.

## The broken promise

- The judge room. `judge_beside.build_room` (step 2, about line 342) and `expand_after_lane_one` (about line 394)
  copy only `src/RimMandrake/<Mod>`. The blind round builds its room there (`judge_beside.py` about line 2058,
  kind `blind_round`), so the Stage 4 and 5 judges of DirectSun see none of its code.
- The deployed build. `judge_beside.deployed_commit` (about line 2493) reads the payload under
  `src/RimMandrake/<Mod>/`. Measured 2026-12-05 at `5a0f0fc001`:
  `deployed_commit('.', 'DirectSun', 'HEAD', '/nonexistent', 0)` raises
  `CouldNotLook: the commit has no deployed payload for DirectSun`. So every Stage 6 look of DirectSun reads COULD NOT
  LOOK.
- `loaded_build.loaded` (line 209) compares the loaded DLLs with `src/RimMandrake/<Mod>`.
- `build_match._mod_src_dir`, `maturation._src_dir` (about line 4667) and `maturation_rescue.read_nudges` (line 277)
  also read one folder.

## Why this run did not fix it (test 2)

- The judge room fix is written and tested: `design/concepts/DirectSun/version/homed_room.patch` (red then green,
  `selftest_report_cards.py` `t_the_room_holds_the_code_of_a_homed_mod`, asserting on a home's `ModSettings.cs`).
  It was reverted before landing (`5a0f0fc001`). The calibration rows of `blind_round`, `live_game`, `code_fix` and
  `repaired_check` hash the text that `judge_beside.py::prepare,look` reaches. The patch moves their hash from
  `e69450e7b229` to `c6a178bf335e`, so all four read UNTESTED. Graffiti is READY and relies on those four rows.
  The fix must land together with a paid recalibration
  (`refusal_contract.py calibrate --model blind_round,live_game,code_fix,repaired_check`), and that run starts judge
  workers. The brief of the run that found this fault starts no workers.
- The deployed build check is not a one-line change. A home with an `only` list deploys inside a member folder of
  `mandrake.rm.biomes` beside files that are not DirectSun's. So `deployed_commit` must compare only the files that
  `only` names, home by home, and must find each home's deployed folder. That is the same edit to `judge_beside.py`,
  so it belongs to the same recalibration.

## Acceptance test

- `selftest_report_cards.py` `t_the_room_holds_the_code_of_a_homed_mod` (in the patch): red on the parent, green with
  the room fix.
- A new case in the selftest of `deployed_commit`: a two-home mod (one whole home, one home with an `only` list)
  reads the payload of each home. It is red today with `the commit has no deployed payload`.
- `loaded_build`: a homed mod's expected DLLs are the DLLs of each home that has a csproj.
- After the landing, `refusal_contract.py calibrate --no-run` reads CALIBRATED for the four briefs.

## Order

DirectSun's Stage 4 and 5 (the blind round) and Stage 6 wait on this ticket. Stage 2 and Stage 3 do not. Land it before
DirectSun's Stage 3 card completes, and recalibrate in the same sitting, so that no ready mod loses its judges for long.

## Watch out

- A green room selftest can pass for the wrong reason: the test's own file (`Kernel.cs`) enters the room anyway.
  Assert on a file that only a home holds.
- Any edit to text that `judge_beside.py::prepare,look` reaches resets the four judge rows. Read
  `refusal_contract.py calibrate --no-run` after the landing.
- Stillsand content is held and is not in `code_home.json`. Do not add it back to make a payload match.
