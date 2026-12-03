Never start fresh_reader.py read while your own ./publish still runs in the same clone: the reader checks out its own branch there, and on 2026-12-02 publish then pushed nothing of ours and printed PUBLISHED with origin's sha (publish now refuses that, e798ca85703). Before you put back a file from an unlanded commit, diff it against origin/main: a newer write by another run is lost otherwise (5287ce7eac0 overwrote 0df93dda380's READY read).
distinct: about a reader and a publish sharing one clone, and restoring a stale copy; no lesson covers either
item: RIMMANDRAKE_CALIBRATE_BLIND_ROUND_AND_LIVE_GAME_JUDGE_BRIEFS
home: skills/clone-landing-commits
