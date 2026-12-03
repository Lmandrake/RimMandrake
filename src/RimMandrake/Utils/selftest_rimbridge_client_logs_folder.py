#!/usr/bin/env python3
"""The bridge client finds a RimWorld 1.7 game's token in Logs\\Player.log.

RimWorld 1.7 (Waylith) writes Player.log and Player-prev.log in a Logs folder under the LocalLow game folder (ArchBig,
1.7.5028, 2026-12-03 15:25 PST) and removed the root Player.log. The client read only the root file and said "no bridge
token found" while the bridge ran on port 5174. Its default log is now the newer of the two. Temp dirs only, no game.
"""
import os
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import rimbridge_client as C  # noqa: E402

FAILS = []
LINE = "2026-12-03 15:36:17.597  INFO [Verse] [RimBridge] Bridge token: %s\n"


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def main():
    base = tempfile.mkdtemp(prefix="rbc_logs_")
    os.makedirs(os.path.join(base, "Logs"))
    root, logs = os.path.join(base, "Player.log"), os.path.join(base, "Logs", "Player.log")
    pick = getattr(C, "newer_player_log", lambda b: os.path.join(b, "Player.log"))
    with open(logs, "w") as f:
        f.write(LINE % "seventoken")
    check(pick(base) == logs, "with no root Player.log, the Logs one is read (%s)" % pick(base))
    with open(root, "w") as f:
        f.write(LINE % "sixtoken")
    os.utime(root, (1000, 1000))
    os.utime(logs, (2000, 2000))
    got = pick(base)
    check(got == logs and C.discover_from_log(got)[2] == "seventoken", "a newer Logs\\Player.log wins (%s)" % got)
    os.utime(root, (3000, 3000))
    check(pick(base) == root, "a newer root Player.log (a game back on 1.6) wins (%s)" % pick(base))
    print("%s selftest_rimbridge_client_logs_folder: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
