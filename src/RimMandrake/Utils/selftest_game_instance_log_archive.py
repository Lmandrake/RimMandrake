#!/usr/bin/env python3
"""selftest_game_instance_log_archive.py -- every game launch keeps a copy of the log it is about to lose.

    python3 src/RimMandrake/Utils/selftest_game_instance_log_archive.py

Danger guarded: a relaunch rotates Player.log to a single .prev (Unity's Player-prev.log in 1.7, our own os.replace in
1.6), so the session before that is gone: SharedWorkSpots-20261217T032942Z lost about 900,000 ticks of log evidence,
and every HanSolo run was taught to copy the log by hand before each relaunch (recall
relaunch-or-reload-moves-player-log). Offline: temp files stand in for the logs; no game starts.
"""
import os
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import game_instance as GI  # noqa: E402

FAILS = []


def ok(cond, what):
    print(("PASS  " if cond else "FAIL  ") + what)
    if not cond:
        FAILS.append(what)


with tempfile.TemporaryDirectory() as td:
    log, log17 = os.path.join(td, "Player.log"), os.path.join(td, "Logs", "Player.log")
    os.makedirs(os.path.dirname(log17))
    arch = os.path.join(td, "archive")
    with patch.object(GI, "_logs_of", return_value=[log, log17]), patch.object(GI, "_log_archive_dir",
                                                                               return_value=arch):
        ok(GI.archive_logs("b") == [], "no log yet: nothing archived, nothing raised")
        for i, text in enumerate(("session one\n", "session two\n", "session three\n")):
            with open(log17, "w") as f:
                f.write(text)
            os.utime(log17, (1_800_000_000 + i * 60,) * 2)
            got = GI.archive_logs("b")
            ok(len(got) == 1 and os.path.isfile(got[0]), "launch %d archives the 1.7 log it will rotate away" % (i + 1))
            ok(os.path.isfile(log17), "the live log is copied, never moved (a reader of it still finds it)")
        kept = sorted(os.listdir(arch))
        texts = {open(os.path.join(arch, k)).read() for k in kept}
        ok(texts == {"session one\n", "session two\n", "session three\n"},
           "three relaunches keep all three sessions, not just the last two (kept %s)" % kept)
        ok(GI.archive_logs("b") == [], "a second launch with the same log copies nothing twice")
        with patch.object(GI, "LOG_ARCHIVE_KEEP", 2):
            with open(log, "w") as f:
                f.write("1.6 session\n")
            os.utime(log, (1_800_000_000 + 600,) * 2)
            GI.archive_logs("b")
            ok(len(os.listdir(arch)) == 2, "the archive keeps only the newest LOG_ARCHIVE_KEEP copies per game")
            retained = {open(os.path.join(arch, k)).read() for k in os.listdir(arch)}
            ok(retained == {"1.6 session\n", "session three\n"}, "the two newest sessions survive (%r)" % retained)
print("\n%s" % ("ALL PASS" if not FAILS else "%d failed" % len(FAILS)))
sys.exit(1 if FAILS else 0)
