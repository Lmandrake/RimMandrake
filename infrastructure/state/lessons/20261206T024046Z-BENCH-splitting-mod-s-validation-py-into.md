Splitting a mod's validation.py into scenes/*.py breaks every selftest and ticket acceptance test that greps validation.py (Graffiti: play_zoom S1 read 0 shots, v1_live wanted a non-partial class); grep the repo for the old file name and widen each reader to the new modules in the same run.
item: RIMMANDRAKE_LIFT_GRAFFITI_HOLD_AND_START_ITS_BUNDLE_WHEN_PREP_LANDS
