Archmagi's Windows python.exe (the interpreter of every live driver) had no numpy until 2026-12-12: sc_burn_line_walks' watch read UNMEASURED 'No module named numpy' on its first live run (visit_2 burn_line_t1). python.exe -m pip install --user numpy fixed it (2.5.5). Before the first live run of a check whose verdict imports an offline model, run python.exe -c 'import <model>' from the mod folder.
distinct: the earlier lesson is SteveDesktop's tzdata; this is Archmagi's numpy and the pre-run import check
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO
