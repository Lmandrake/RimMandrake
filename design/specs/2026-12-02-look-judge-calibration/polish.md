# Later list: polish for the look-judge calibration

One line per claim, beside `boundary.md`. Nothing here is owed for Ignition 0.1.0.

- The judge's brief text lives inside `src/RimMandrake/rimflow/judge_beside.py` (`JUDGE_INSTRUCTIONS` and the look,
  lane-1 and lane-2 prompt strings), so every code edit of that 2,700-line file resets `blind_round` and `live_game`
  to UNTESTED. A role file (for example `roles/look_judge.md`) that holds only the text would reset them only on a
  text edit. record: the rows' `brief` lists `judge_beside.py`; brief_text.py strips comments and docstrings only.
- Further blind_round candidates, one each: Graffiti cycle 2 `PF_C_NETBEAUTY_SCRAWL_AS_TAG` past `T_UGLINESS_OFFLINE`
  (fixed at `dad3e902ac`); ExplosiveKnockback cycle 1 `P_SCENE_CASE_RENAMED`, seen by no inv_proof_scenes decider;
  Pyrelands cycle 1 `PF_CALLER_BONUS_SWITCH_IGNORED`, caught by nothing (fixed at `14f90d8f00`).
- Further live_game candidates, one each: the ExplosiveKnockback knockback grid (owner: "It looks AWESOME"); the
  incendiary Station 6 (owner: "Full pass"); the four dry reference pits of the 2026-11-12 pit matrix, which a judge
  with an expectation sentence called WRONG.
- Design §15 asks whether a forked judge catches what a cold judge catches. The same planted cases, run once with
  `prep=None` (a cold look), would give that measure for these two kinds.
- `src/RimMandrake/Utils/pipeline_tests.d/tests/rimflow.selftest_look_judge_calibration.py.json` lists only
  `blind_round.json` and `live_game.json` in `inputs`; adding `code_fix.json` and `repaired_check.json` lets `./publish`
  rerun the calibration selftest when either of those two rows changes alone.
- `src/RimMandrake/rimflow/selftest_look_judge_calibration.py` can tighten three assertions on its next edit: assert
  `set(LJ.FAMILIES) == {"blind_round", "live_game", "code_fix", "repaired_check"}` instead of looping only over
  `LJ.FAMILIES`; compare the prepared session's `--model` and effort against `"opus"` rather than `LJ.MODEL`; and
  exercise a VOID look (a judge transcript reading outside its room) in `t_a_case_the_judge_could_not_run_leaves_it_untested`.

- `infrastructure/state/judge_calibration/live_game.json` (`note`) still says `brief` includes the calibration program and resets on case edits, predating the 2026-12-07 narrowing.
- `infrastructure/state/judge_calibration/repaired_check.json` (`note`) still says `brief` includes the calibration program and resets on case edits, predating the 2026-12-07 narrowing.
