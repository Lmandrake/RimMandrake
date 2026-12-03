# WB-cause-RIMMANDRAKE-REHEARSE-NOON-HOLDS-OFF-ONLY-IGNITION-STARTS-20261203-082805

Worker: BENCH detached helper, clone `/home/mandrake/rm/runs/clones/RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND.det` (SteveDesktop).

## Group 1: RIMMANDRAKE_CLOSE_ONE_MOD_LEAKS_THE_BLIND_READ_FOUND

- Fix `ee3cbeaa06` adds one reader: `one_mod_rule.not_advancing`, inside `control.blocking_run`. `admit`, the start check
  and `blocked` read it. Game work of a mod that is not on `mod_pipeline.advancing` is refused. Art, design text,
  pipeline work and probes pass.
- The four leaks of the blind read are closed: stop_resume resumes, testq submit and pending admission, the gemini
  worker, and the judge_beside, hand launch and `./pipe bundle` doors. `judge_beside.py` and
  `look_judge_calibration.py` are unchanged (the Conductor's constraint).
- The test cases are in `src/RimMandrake/rimflow/selftest_one_mod_rule.py`. They were red on the parent (15 failures)
  and are green on the fix.
- Polish:
  - `d694da2f0e`: steve_lane_sweep, the stop_resume dead give-up branch, the selftest_control lock line, and the false
    discovered-concept clause on the testq page.
  - `cc1e450528`: the failure_counter_list row.
- Fresh read of `ee3cbeaa06`, sealed in `/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/ee3cbeaa06786e71ec7fe9b73c7f7ec9a85721f0/`:
  - one FIX, withdrawn by the reader;
  - two TEST GAPs, filled in `c1e95dfb07`. Each test is red on its planted fault and green on the code.
- Check D1, the rehearsal on Archmagi (`/mnt/d/ClaudeWork/scratch/oneread-d1-0557/run/out`):
  - mat_tick and mat_next: no launch of any mod but Ignition, and each waiting mod reads `not_advancing`.
  - lane_tick: the would_launch rows are art only.
  - red_dispatch read `would_launch` for the reds of ExplosiveKnockback and FlowWorks: a fifth door. Fixed in
    `2515ba9a01`, test first.
- Not rehearsable on SteveDesktop: the local control store there is a stale replica (its advancing list is the old 6).
