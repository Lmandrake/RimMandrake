A new top-level def or import in src/RimMandrake/rimflow/control.py breaks selftest_game_lock's line-event budget of 850 for 'game_lock query' (it read 856 on 2026-12-03). Put new control logic in a module that control.py imports lazily inside the function that uses it, as one_mod_rule.py is.
item: RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND
