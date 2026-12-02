A fresh_reader.py file/read run works and publishes in the fixer's own clone; its ./publish replays every local commit at HEAD when it pushes, so a commit you make in the clone while the reader's publish waits for a check slot lands with the reader's checks, not yours. Make no commit in the clone until the reader's publish has printed PUBLISHED; and run the reader in the foreground (waitalive), never as a backgrounded Bash call that the harness kills at 10 minutes.
item: RIMMANDRAKE_LAND_FIVE_OUTSIDE_REVIEW_BRANCHES_DOOR_FIX_FIRST
home: skills/clone-landing-commits/SKILL.md
