cProfile overstates code that makes many small Python calls (AST walks): in one dry pipeline tick, rerun_relation.py_symbols read 15.6 s under cProfile and 4.0 s when timed by wall-clock wrappers, and the profiled tick took 92 s against 50 to 60 s plain. Before you choose a speed fix from a profile, time the candidate functions with perf_counter wrappers and no profiler (2026-11-28, design/specs/2026-11-26-slow-actions/wsl_move.md).
item: RIMMANDRAKE_DECIDE_WHAT_MOVES_INTO_WSL_CARD_PICKED_TIMING
home: skills/rimworld-modding/references/project-engine-facts.md
