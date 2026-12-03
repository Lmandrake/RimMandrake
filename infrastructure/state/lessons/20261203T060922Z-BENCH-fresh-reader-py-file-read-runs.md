fresh_reader.py file/read runs the whole live read inline (a Codex reader, 30+ min). Run it under waitalive.py run, never as a plain Bash call: the harness moves a long call to the background and kills it at 10 min, and the reader's repair is then committed in your clone but may not be landed. After such a kill, run fresh_reader.py holds and git status before anything else.
item: RIMMANDRAKE_FIX_DOOR_STARVED_BY_LOAD_LINE_PROCESSORS_IDLE
home: skills/using-rimflow/SKILL.md
