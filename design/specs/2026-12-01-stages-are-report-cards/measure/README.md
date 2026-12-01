# The measure of today, behind `design.md` §9

Read-only scripts, run from the repo root on Archmagi on 2026-12-01. Each reads records that live outside the repo
(the dispatcher's run records and tick log under `D:\ClaudeWork\rimmandrake\dispatcher`, and the session transcripts
under `~/.claude/projects`), so each runs only on the machine that holds them. The outputs beside them are the
readings that the design cites.

| script | what it reads | output |
|---|---|---|
| `measure.py` (`-v` lists each run) | each mod's `version/stage_record*.json` and `version/run_spend.jsonl` | `out_measure.txt`: runs, moves, runs that crossed a stage, each move with the run before and after it |
| `measure2.py measure.py` | the same, by kind of run (work, driver, judge, boundary) | `out_measure2.txt`: runs, wall hours and tokens by kind; the gap at each measured move |
| `ticks.py` | `dispatcher/maturation/ticks.jsonl` | `out_ticks.txt`: the hours that each mod spent in each decision state of the tick |
| `coldread.py` | the transcripts of the runs, with the functions of `design/specs/2026-11-25-sleep-and-resume/measure_pairs.py` | `out_coldread.txt`: weighted tokens before each run's first new act; requests, mean context and context growth by kind of run |
| `cold_loads.py` | the deploy units' records, `dispatcher/maturation/game_deploy/<Mod>.log` | `out_cold_loads.txt`: the minutes of each cold deploy before a visit or a walk (the game stopped, the mod deployed, the game started) |
| `fresh_reads.py` | the ledger's fresh-reader tickets and `code_review_status.py list --flagged` | `out_fresh_reads.txt`: how many fresh reads of a fix ended in a flag (a second significant finding) |
| `act_gaps.py` | the transcripts of the work and driver runs | `out_act_gaps.txt`: the time between two recorded acts of a working run (for the progress reading of `design.md` §8) |

The three versions and their windows are the `VERS` list at the top of `measure.py`. A boundary run is a run whose
unit name holds `-steward-`, `-confirm-`, `-route-`, `-advance-` or `-seal-steward-`. The first two scripts were
started by the Opus run that held this item before the design run. The last three were added with the merge of the
blind review, which found no output for the figures that they give. `coldread.py` reads each transcript from the
start of its run to the end of the file, so for a session that a later run resumed it counts that later run's
requests on the earlier run; use its split by kind of run with that in mind.
