A selftest that calls maturation.evaluate on the live repo's stage record goes red as soon as the mod moves on (selftest_ignition_start_blockers asked preflight->offline_build after Ignition reached blind_challenge, so the move was refused as out of order). Copy the concept into a scratch root and set the stage under test there.
item: RIMMANDRAKE_FIX_STAGE_THREE_EXIT_PASSES_WITH_NO_RUNTIME
home: skills/live-debugging-proof-harness or NONE
