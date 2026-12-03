# WB-cause-RIMMANDRAKE-SHRINK-GRAFFITI-SCENES-SIX-RAIDS-THREE-WEEKS-20261203-054137

Members: RIMMANDRAKE_CHECK_GRAFFITI_ALL_SEVEN_SCENE_REPLACEMENTS (one group).

## RIMMANDRAKE_CHECK_GRAFFITI_ALL_SEVEN_SCENE_REPLACEMENTS: REAL, fixed

- Class: REAL. The base checker exits 0 on the ticket's fixture (four named replacements in, five old scenes left).
- Home: pipeline:workshop-lane (an outcome check; no Graffiti file touched). Shape: one part,
  `cmd:python3 src/RimMandrake/rimflow/selftest_oversized_scenes_accept.py`.
- Red: 20 of 23 selftest cases red on the base (verify fail recorded at 1e307a9618).
- Fix: `CONTRACT_HELD["Graffiti"]` in `src/RimMandrake/rimflow/acceptance/oversized_scenes_accept.py` reads all seven
  old scenes, replacements by name or `split_from`, the minimum scene contract, no raid, no full list, the bar link.
  Other mods' output is byte-equal to the base on the real tree.
- Green: selftest 23 of 23. Real tree: Graffiti FAIL (expected while held).
- Published 061371d786. Fresh reader: FIX (a non-object test row of a replacement passed silently) and TEST GAP;
  repaired test first at e6df46d79b, file flagged (no third read). Selftest green on origin/main after the repair.
- Outcome: closed on e6df46d79b.
