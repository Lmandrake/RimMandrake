If you add an existing file to pipeline_files in src/RimMandrake/Utils/pipeline_tests.json, ./publish's whole-tree lints (time budget, could-not-look) then read every old line of that file, and the landing is refused. Measured 2026-11-28: walk_stage.py gave 2 old budget lines and 5 old could-not-look places. Add the file only in a run that also fixes those lines; a new test that imports the file still runs at the door through its other pipeline inputs.
item: RIMMANDRAKE_ENACT_WALK_MAY_HOLD_SEVERAL_MODS_AT_ONCE
home: skills/clone-landing-commits/SKILL.md
