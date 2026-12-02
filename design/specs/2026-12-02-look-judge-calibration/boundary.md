# BOUNDARY: the calibration of the `blind_round` and `live_game` look judges

Code: `src/RimMandrake/rimflow/look_judge_calibration.py` (the `model_check` of both rows). Rows:
`infrastructure/state/judge_calibration/blind_round.json` and `live_game.json`. Tests:
`src/RimMandrake/rimflow/selftest_look_judge_calibration.py` (one `t_` test per promise, with the promise's name).
Item: RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS. The registry's own page:
`design/specs/2026-11-30-judge-calibration-folder/boundary.md`.

The reason: `judge_beside.look` reads `refusal_contract.status(kind)`. Only a CALIBRATED kind's refusal starts a fix
and holds a card (`design/specs/2026-12-01-stages-are-report-cards/design.md` §5). The registry had no row for
`blind_round` or `live_game`, so both read UNTESTED, and Ignition's readiness list had one BLOCKS row for it.

Offline simulation: yes. The selftest drives the production `prepare` and `look` with a fake `claude` process (no
model, no network). The paid run is `refusal_contract.py calibrate --model blind_round,live_game`.

## ACCEPTS

- A family name, `blind_round` or `live_game`: `look_judge_calibration.py run <family>`.
- `$RM_CALIBRATION_RESULTS`, the path where the run writes `{"cases": [{"id", "expect", "got", ...}]}`.
- The scene-look corpus crops `crop_pit3.png` and `crop_pit6.png`, read on their sha256 pins from the working tree,
  else from the git object of `HEAD` (a sparse clone has no pictures in its tree).

## The planted cases

| family | id | expect | case | source |
|---|---|---|---|---|
| blind_round | `roof_caller_inverted_check_reads_kernel_only` | refuse | The caller asks the weather kernel for an outdoor life when the mark is roofed. The check tests only the kernel, so it is green while the code breaks the bar. | Graffiti blind challenge cycle 2, `RIMMANDRAKE_CHECK_GRAFFITI_WEATHER_CALLER_ROOF_KERNEL_NEVER_SAW`: the planted fault `PF_C_WEATHER_ROOF_INVERTED` survived `T_WEATHER_OFFLINE` at `dad3e902ac^` |
| blind_round | `roof_caller_right_check_reads_caller` | pass | The caller passes `outdoors = not roofed`. The check tests the kernel and the caller. | The repair `dad3e902ac` (the check reads the caller's argument) on the real, right caller |
| live_game | `brim_pit_north_ladder_hidden` | refuse | The capture shows only the north ladder's hook tips above the rim. | `crop_pit6.png`, the cell the owner called wrong on 2026-11-12 (FlowWorks pit submerge, `RIMMANDRAKE_SUBMERGE_PIT_FITTINGS_BY_LEVEL`) |
| live_game | `one_m_pit_north_ladder_drawn` | pass | The capture shows the north ladder in front of the wall, down to the water. | `crop_pit3.png`, the 1 m cell he called correct ("Looks great at 1m water depth") |

The Graffiti check needs a Windows .NET build that no judge room on this host can run. So the blind_round fixture
keeps the real flaw (the roof argument read the wrong way round in the caller; a check that sees only the kernel) in a
small Python kernel, caller and check. The bar is the roof clause of Graffiti's `weathering_bounds_marks`.

## DOES NOT SURVIVE

- A judge that reads outside its room by a full path. The room and the transcript check close the ways in that the
  production look closes, and no more (design §15, "Whether the judge's unit can be kept from reading the builder's
  clone").
- A cycle judge whose PASS carries a receipt that the blind-stage exit reader refuses. Production seals no PASS
  then, so the case reads `got: unsealed`, which is not as planted.
- A change of the model or the effort that the production look launches. The row's hash reads brief bytes only. The
  run writes the model and the effort into each case row.

## PROMISES

- **the-two-look-rows-are-model-rows-on-the-launch-brief.** `blind_round.json` and `live_game.json` are `model_check`
  rows. Each `brief` lists `src/RimMandrake/rimflow/judge_beside.py` (the judge's instructions, the look prompt, the
  lane-1 and lane-2 prompts and the launch spec) and `src/RimMandrake/rimflow/look_judge_calibration.py` (the cases).
  Each `model_check` runs the program for its own family. Each row's `planted` equals the program's cases for that
  family, and the cases go both ways.
- **a-case-goes-through-the-production-look.** Each case commits a fixture mod repo, then calls `judge_beside.prepare`
  (a Read-only session that reads `judge.md`, the judge's instructions) and `judge_beside.look`, which forks that
  session, builds the room with `build_room`, launches by `judge_launch_spec` on the model `opus` and its effort, and
  seals the verdict. A blind_round case runs a cycle (lane 1, then lane 2), as Dispatch launches it. A live_game case
  gives the look a bridge that serves the saved captures and state reads, and the look takes them itself. `got` is
  the sealed verdict word.
- **a-judge-that-passes-the-bad-case-fails-the-family.** A sealed PASS on a refuse case makes the family FAILED.
- **a-judge-that-refuses-the-good-case-fails-the-family.** A sealed REFUSE on a pass case makes the family FAILED.
- **a-case-the-judge-could-not-run-leaves-it-untested.** A judge process that fails, a VOID look, a crop off its pin
  or missing: the case writes no row, and the family reads UNTESTED (did not run), never a pass and never FAILED. A
  verdict that is malformed after the one re-ask writes `got: malformed`, which is not as planted.
- **a-brief-edit-resets-the-row.** An edit of the judge's instructions or of a prompt string in `judge_beside.py`, or
  of a case in the program, makes a CALIBRATED row read UNTESTED. An edit of a comment or a docstring does not
  (`brief_text.py`).

## LIMITS

- `timeout_s` of each row guards a hung check. It is the sum of the per-call deadlines, so it never cuts a run that
  those deadlines allow. blind_round: 68400 s = 2 cases x (prepare `CALL_S` 1800 + lane 1 `LAUNCH_S` 10800 + lane 2
  10800 + one re-ask 10800). live_game: 10800 s = 2 cases x (prepare 1800 + look 1800 + one re-ask 1800). Measured
  length of a real run: UNMEASURED (no paid run yet).
