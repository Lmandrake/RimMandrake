keeper_check.py check <Mod> reads only keeper saves named SITTING_<Mod>_* or GSS_SITTING_* and answers '0 save(s)' for any other name, which reads like an empty pass. To decide a standing save with another name (GSS_STAND_<scene>), run keeper_check.py file <rws> --mod <Mod>: it takes the contract of the longest scene key the save name ends with (2026-12-15: 15 GSS_STAND_ saves HOLDS this way).
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF_5
home: design/specs/2026-12-14-keeper-check/boundary.md
