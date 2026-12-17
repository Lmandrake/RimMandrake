# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-THIRTEEN-20261217-003647 (cause:RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_THIRTEEN)

Unit: rm-detached-bench-rimmandrake-calibrate-walk-look-judge-em-1797467821, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_EMBERS_AND_SOIL_SEAM | REAL | closed | 935d7f9f68 | none: the next Ignition walk look (run thirteen, parent RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_THIRTEEN) is the live reading |

Group 1 (one cause, a judge brief that is missing two base-game looks): `walk_look.BRIEF` now names two looks.
First, a live fire's paused rising ember sparks hang over a nearby ground mark; a dot on a mark with no fire near it
stays judged. Second, vanilla `Soil.png`'s own upright grain lines run on through bare soil beyond an ash or smoke
patch; a patch that stops or turns faint on the line stays a fault. The boundary entry is
`the-brief-names-rising-embers-and-the-soil-grain-line`, and the selftest case is
`t_the_brief_names_rising_embers_and_the_soil_grain_line`: red 4, then green.
The Soil.png claim was measured on the vanilla 1.7 texture on Archmagi. No line spans the full height at x=500.
In 12 of 14 three-cell bands, a grain step near x=500 ranks 39th to 167th of 1016 columns.
Fresh read at 935d7f9f: selftest_walk_look.py PASS (Gemini, sealed). walk_look.py is FLAGGED from an earlier read, so
it gets no further read.

Context after group 1: 102502 tokens (GO ON).
Evidence: Transient/wl_red.log, Transient/wl_green.log, Transient/fresh1.log in the run clone;
/mnt/d/ClaudeWork/scratch/rimmandrake/fresh_reads/935d7f9f685887ba46a3b350caa94da0921c1d54/.
Not covered: whether the judge model reads the new lines correctly on pictures (offline tests check only that the
lines reach the prompt).
