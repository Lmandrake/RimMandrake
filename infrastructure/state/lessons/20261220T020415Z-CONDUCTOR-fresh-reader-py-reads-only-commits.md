fresh_reader.py reads only commits of the RimMandrake repo; a fix in the HanSolo repo (~/hansolo/harness) gets its one fresh read through gpt_consult.py with the diff and the changed file.

Also measured 2026-12-20 (line RIMMANDRAKE_BUILD_HANSOLO_LEARNING_LOOP_POINTER_NOT_READ): an rm-consult Opus subagent given the HanSolo files, not the diff, read HanSolo e74f3f63 and found twelve wrong results; the RESULT's FRESH READ line says NOT RUN for fresh_reader.py and names that reader.

Also for MandrakeWorkflows (augur doing line, 2026-12-20): a bounded rm-consult reader given the commits and the stated promises (not the author's conclusions) found 7 real faults in 3 commits that the author's tests passed; the line then closes with an evidence string, not a sha.

Another route for that read: a spawned rm-builder agent given the hansolo sha and diff (a bare Agent call is blocked); the direct line then closes with an evidence string, not the sha.
home: skills/using-rimflow/SKILL.md
