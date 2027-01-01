# Polish: the game a launch chose is kept for that run

- `boundary.md` and the header of `src/RimMandrake/rimflow/selftest_game_kept_for_its_run.py` still name the retired
  Maturation tick (`maturation.py` `bridge_idle` and `remote_idle`, `maturation_dispatch.py` `keep_chosen_game`,
  `maturation_autonomy.py`). That code is not on main, so those parts promise nothing and no test is owed for them.
