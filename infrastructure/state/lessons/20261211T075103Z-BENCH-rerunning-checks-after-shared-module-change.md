Rerunning checks after a shared-module change of a mod's validation.py does not make their rows count unless the build is deployed again: build_match reads each row's mod_sha from the identity taken at the last deploy, so a rerun row on an old deploy still reads 'changed shared module setup' (Pyrelands visit 1, 2026-12-10: 27 reruns counted only after the next deploy). Deploy (game-repair) and take a fresh identity before such a rerun batch.

Same trap for a scene file: EK visit 6 took the identity (mod_sha 82b8c89b75) before the scene-repair commits 385036dbd4 and c2466f5180, so build_match read both repaired runs RERUN; with the deploy unchanged, re-recording the run with the scene commit as mod_sha made them count.
item: RIMMANDRAKE_DRIVE_PYRELANDS_IN_GAME_VISIT_ONE_RUN_TWO
