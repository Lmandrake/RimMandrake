jawa/order_pawn waitTicks runs the game at Normal speed (60 ticks a wall second) and waits the whole count even after the pawn arrived (waitEnded 'ticks'). sc_slime spends 211 of 246 s there. Replacing it with waitTicks=0 plus t.wait_ticks steps and pawn_get reads (2026-12-15) took 188 s (call overhead) and the watch flagged RM_LiquidCoat as an unexpected injury: reverted. The cut needs one bridge call that runs fast until a pawn stands on a square (jawa/run_until pawn position).
item: RIMMANDRAKE_REPAIR_SHORTEN_AND_CHECK_EVERY_LIVE_TEST_OF
home: skills/rimbridge/SKILL.md
