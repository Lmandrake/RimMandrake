# BOUNDARY: a judge look on a game held for the user's walk

## ACCEPTS

`judge_beside.py look <Mod> live_game --game <game> --scene <scene> --despite-hold <reason>`,
with the game's driver lock held by the calling run. The control store decides which hold the reason passes.
Files: `src/RimMandrake/rimflow/judge_beside.py`, `src/RimMandrake/rimflow/work_router.py`.

## DOES NOT SURVIVE

An unavailable bridge, an unreadable control store or no judge capacity stops the look with its existing reading.
No live game is needed to test the transfer of the reason: offline simulation uses a temporary control store and
fake model processes; game rendering remains outside this check.

## PROMISES

- **game-hold-reason-reaches-every-look.** The CLI's reason reaches the model admission check and every route of
  preparation and validation in the remediation loop. A nonblank reason passes the named game's control hold.
  No reason, a blank reason, an owner hold, a mod hold, a stage hold, an all hold or a run stop still refuses.
  Enforced by: `src/RimMandrake/rimflow/selftest_judge_beside_despite_hold.py` (`t_game_hold_reason_reaches_every_look`,
  `t_control`, `t_holder`).

Walk staging already starts `walk_look.py` while `game_lock.run` holds the game; no walk staging change is needed.
Evidence command: `python3 src/RimMandrake/rimflow/selftest_walk_look.py t_the_look_runs_under_the_walk_hold t_the_stager_prints_ready_only_after_the_look`.
