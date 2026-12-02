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
