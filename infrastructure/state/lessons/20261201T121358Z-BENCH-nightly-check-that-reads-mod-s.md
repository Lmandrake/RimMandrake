A nightly check that reads a mod's current locked_bars.json goes red the moment the next Design Version locks, because the new bars are unbuilt. Scope such a check to the version that its artifact was built for, and make it red once the new version reaches the stage that builds that artifact (FlowWorks walk: WALK_VERSION vs stage pre_human).
item: SELFTEST_FIX_WALK_MAP_RED_FPEXAD_UJTK
