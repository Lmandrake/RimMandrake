# RIMMANDRAKE_HUNT_RR_ANALYSE_STARVING_BESIDE_FOOD

Research Reinvented on the WreckedMachines small list: a colonist stays in RR_Analyse while starving, with food a few cells away.

## spec
Find why a colonist in Research Reinvented's RR_Analyse job does not leave it to eat. Seen in the WreckedMachines journey run 7 (ArchBig, 2026-12-13, harness food top-up off: three colonists starved at their benches beside 197 survival packs) and reproduced on the save wm_whole_journey_start with RM_WM_AutomatedSmelterKludging chosen: colonist Xavier's food went from 0.08 to 0.00 inside RR_Analyse and the colonists ate only after it ended (log /mnt/d/ClaudeWork/scratch/wm_rr_exp2.log). With the base project Batteries (RR_Research only) nobody starved in 16 quarter days. WreckedMachines' own Research Reinvented defs credit only the Restoration projects, so the Kludging project's analysis tasks are Research Reinvented's generic ones. If the job is Research Reinvented's, the answer is a lesson and a note in the small list's why; if a def of ours sets the task's length, that def is fixed.

## verify
On a fresh debug map or the journey start save with the top-up off, a project whose RR_Analyse tasks run for a day: every colonist's food stays above 0 (the vitals latch never reads starving) while RR_Analyse runs.

## criteria
- the job's cause named from Research Reinvented's source or a live read of the job (its target and duration)
- the verify reading taken once on the WreckedMachines small list
