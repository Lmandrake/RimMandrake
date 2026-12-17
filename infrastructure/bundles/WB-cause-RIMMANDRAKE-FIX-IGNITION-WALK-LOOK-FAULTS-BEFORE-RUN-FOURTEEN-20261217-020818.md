# WB-cause-RIMMANDRAKE-FIX-IGNITION-WALK-LOOK-FAULTS-BEFORE-RUN-FOURTEEN-20261217-020818 (cause:RIMMANDRAKE_FIX_IGNITION_WALK_LOOK_FAULTS_BEFORE_RUN_FOURTEEN)

Unit: rm-detached-bench-rimmandrake-calibrate-walk-look-judge-th-1797473314, seat BENCH, SteveDesktop. Restarts: 0.

| member | class | outcome | commits | live reading |
|---|---|---|---|---|
| RIMMANDRAKE_CALIBRATE_WALK_LOOK_JUDGE_THIN_BODY_SOIL | REAL | closed | 2ee0e571d3, 9d62d461cc (polish 611dee9e29) | none: the next Ignition walk look (run fourteen) is the live reading |

Group 1 (one cause, a judge brief that is missing two base-game looks): `walk_look.BRIEF` now names two looks.
First, a Thin-body colonist seen from the side (vanilla `ShirtBasic_Thin_east.png`, mirrored for west) is drawn with a
slanted body under the head; a pawn tilted whole, lying, or with its body apart from its head stays judged. Second, a
faint see-through wash looks fainter over the coarser side of the soil's grain line by contrast alone; a patch that
stops on the line stays a fault. Boundary entry `the-brief-names-the-thin-body-side-lean-and-a-wash-over-coarser-grain`;
selftest case `t_the_brief_names_the_thin_body_side_lean_and_a_wash_over_coarser_grain`: red 4, then green.
The slant was seen on the vanilla texture and on tile `t02_x177_z52.png`, both fetched from Archmagi.
Fresh read at 2ee0e571d3 (Codex, sealed, record 41555338ba01): TEST GAP on the older run-five case (stations 93/94).
Codex then reached its leave line (9% left, line 10%), so the reader's repair could not start; this run made the
repair at 9d62d461cc (red on the reader's weakened LOOK, green on walk_stage.json). walk_look.py was not owed a read.
Polish: the boundary page's malformed-answer line now says the second unreadable answer stops the asking (611dee9e29).

Context after group 1: 131901 tokens (GO ON).
Evidence: Transient/wl_thin_red.log, Transient/wl_thin_green.log in the run clone;
/mnt/d/ClaudeWork/scratch/thinbody/ (red.log, runfive_red.log, pub2.log, pub3.log).
Not covered: whether the judge model reads the new lines correctly on pictures (offline tests check only that the
lines reach the prompt).
