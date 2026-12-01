# Work bundle WB-cause-RIMMANDRAKE-MERGE-BLIND-REVIEW-INTO-REPORT-CARDS-DESIGN-ONCE-20261201-211644: state

Saved 2026-12-01 1:40 PM PST, on the account-end stop order (act ct_000021). Nothing of the code is landed.

## Members

- `RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT`: claimed; code written, NOT landed; 12 of 16 tests pass.
- `RIMMANDRAKE_BUILD_JUDGE_BESIDE_LISTED_ROOM_PROGRAM_EVIDENCE`: not started.

## Where the work is

- The whole unlanded diff on SteveDesktop: `/mnt/d/ClaudeWork/scratch/rimmandrake/RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT/wip_2026-12-01.patch`
  (base commit in `base_sha.txt` beside it; the two new files are also copied there whole). Apply it with
  `git apply --3way` in a fresh clone. The helper clone
  `/home/mandrake/rm/runs/clones/RIMMANDRAKE_COMPLETE_CARDS_IN_ONE_RUN_STOPS_REACH_IT.det` also still holds it.
- New: `src/RimMandrake/rimflow/report_cards.py` (cards, delta, completion, card_state with the git delta, stop
  causes, the cut after two acts, kill_split, hour and segment readings, `observe` for the tick, readers, CARDS_RULE
  for the builder brief, `show <Mod>`), `src/RimMandrake/rimflow/selftest_report_cards.py` (16 tests, one per
  promise of this ticket).
- Changed: `control.py` (order_runs takes kind "stop"), `maturation.py` (brief_text adds CARDS_RULE),
  `maturation_autonomy.py` (act `autocard`: card_and_land, _autocard, _cards_wait at pre_human, the MET_DECISION
  branch before STEWARD_ON, PAUSE_WHY cards_open), `maturation_dispatch.py` (decide: ready read beside a live
  builder; stop_ended_why keeps a stopped or cut run from being judged; _off_ceiling counts a killed run's kept
  part; system_killed; builder_units; decide_blind starts the judge beside a builder; decide_ingame reads exit met
  beside a builder; one_run_fence lets a beside row by; cards_fx, _pipe_off, live_ceiling; the tick calls
  RC.read_kill_splits before decide and RC.observe after), `maturation_hands.py` (a program card move is no hand).

## Next, in order

1. Fix the 4 red tests: three raise `control store: not initialised` (the selftest must initialise its temporary
   control store, as selftest_maturation_dispatch does, before decide reads PC.limit/PC.used); one is
   `t_a_passed_spend_line_reaches_a_live_run` (read its line in the log).
2. See each test red on a planted fault, then remove this item's 16 `(PLANNED: ...)` marks from boundary.md.
3. Add the rows: `shared_lists.py add-test` for selftest_report_cards.py and `add-file` for report_cards.py.
4. Run selftest_maturation_dispatch.py, selftest_maturation_autonomy.py, selftest_maturation_hands.py and
   selftest_failure_class.py (the decide, autonomy and control changes touch them).
5. Rewrite the texts of design.md section 14 ticket 1 (the tick's docstring "the program never advances", the
   Maturation Pipeline spec section 5, root CLAUDE.md section Touching code ("moves the mod back a stage"),
   standing_rulings.md section Owner hold ("A run that is already live finishes"), maturation_pipeline.md section 9).
6. Publish, file the fresh reader and the new-machinery review, close; then member 2.
