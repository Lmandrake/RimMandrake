# Ignition 0.1.0, in-game acceptance visit 2 (ArchSmall)

Driver: item RIMMANDRAKE_DRIVE_IGNITION_IN_GAME_ACCEPTANCE_VISIT_TWO, 2026-12-04, from 3:12 PM PST.

## Why this visit runs every scenario

`build_match.py check --mod Ignition` (3:15 PM PST): 17 of 17 checks to run, because each test-table entry changed
since 0cff8e86 (c3c3acdd narrowed the declared reads) and the mod changed (b7f57b81 ash, c98c4c4f and cc57935b sky).

## Progress

- 3:16 PM PST: bridge of ArchSmall taken (gen 590). ArchSmall stopped. Deploy next.
- 3:22 PM PST: dn_turning_wind SUCCESS (33/33), run 20261204T151851_dn_turning_wind_ArchSmall_29972. ArchSmall reads build 1.6.4871 rev591.
- 3:33 PM PST: dn_fire_edge SUCCESS (28/28, 20261204T152233), dn_embers SUCCESS (19/19, 20261204T152733).
- 3:42 PM PST: dn_fire_weather SUCCESS (25/25, 20261204T153426), dn_red_sun SUCCESS (11/11, 20261204T153815; captures looked at: thick pall reddens, clear reads grey-brown).
- 3:58 PM PST: dn_steady_works SUCCESS (hot_wall 24, fan 28, fire_orders 27, blast 18; 20261204T154221), dn_steady_front SUCCESS (black 18/18; 20261204T155309).
- 4:05 PM PST: dn_turn_north MOD FAILURE as a scene (20261204T155839): sc_plumes 23/23, sc_ash 38/38 PASS; sc_whole_fire (walk bar) 23/24, mound_marks_payload FAIL. Diagnose after the pass.
- 4:21 PM PST: dn_calm_air SUCCESS (cover 26, breathing 34, shelter 19, shimmer 27; 20261204T160634), sc_settings SUCCESS (16/16; 20261204T161922). Pass done; diagnosing sc_whole_fire:mound_marks_payload.
- 4:38 PM PST: rows for the 17 checks written (all PASS). sc_whole_fire FAIL classed SITE and repaired at 4032ad37 (OutsideHome now holds the station; offline AshPayloadOutsideHomeTests red then green, red-seen recorded); dn_turn_north rerun at 4032ad37 SUCCESS (whole_fire 24/24, plumes 23, ash 38; 20261204T162755). Next: the walk save.
