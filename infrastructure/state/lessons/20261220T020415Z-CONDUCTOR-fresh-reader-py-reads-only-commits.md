fresh_reader.py reads only commits of the RimMandrake repo; a fix in the HanSolo repo (~/hansolo/harness) gets its one fresh read through gpt_consult.py with the diff and the changed file.

Also measured 2026-12-20 (line RIMMANDRAKE_BUILD_HANSOLO_LEARNING_LOOP_POINTER_NOT_READ): an rm-consult Opus subagent given the HanSolo files, not the diff, read HanSolo e74f3f63 and found twelve wrong results; the RESULT's FRESH READ line says NOT RUN for fresh_reader.py and names that reader.
home: skills/using-rimflow/SKILL.md
