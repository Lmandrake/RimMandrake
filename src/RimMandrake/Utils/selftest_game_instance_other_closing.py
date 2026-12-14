#!/usr/bin/env python3
"""selftest_game_instance_other_closing.py - another instance's closing game does not blind this instance's list.

HARNESS_REPAIR_CAUSE_8B4ECB27 (testq J20261214T152616Z-a5ee84, 2026-12-14 15:31:49Z): game b's launch wait read
"cannot read the command line of game pid [43380]" because Steve3 was closing its game c at that moment (a closing
RimWorld reads an empty command line before it leaves the list). The same launch process had read pid 43380 as game c
while it ran. A process (pid and creation time) already attributed keeps its owner; one never attributed still blinds.
Reads game_instance.py (games, procs) with a fake process list. No game, no Windows.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import game_instance as G  # noqa: E402

FAILS = []
C_CMD = ('"D:\\ClaudeWork\\rimmandrake\\instances\\c\\game\\RimWorld.exe" '
         '-savedatafolder=D:\\ClaudeWork\\rimmandrake\\instances\\c')


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


class R:
    returncode, stderr = 0, ""


def reads(answers, read=lambda: G.pids("a")):
    """Run one read per fake list and record its result or Blind diagnostic."""
    seen = getattr(G, "_SEEN", None)
    if seen is not None:
        seen.clear()
    queue = list(answers)

    def fake(script, timeout=60):
        r = R()
        r.stdout = queue.pop(0) + G.LIST_OK + "\n"
        return r
    keep, G._ps = G._ps, fake
    out = []
    try:
        for _ in answers:
            try:
                out.append(("no", read()))
            except G.Blind as e:
                out.append(("blind", str(e)))
    finally:
        G._ps = keep
        if seen is not None:
            seen.clear()
    return out


def main():
    check(os.path.dirname(os.path.abspath(G.__file__)) == HERE, "tests the copy beside it")
    got = reads(["43380|1796339000000|s1|%s\n" % C_CMD, "43380|1796339000000|s1|\n"])
    check(got == [("no", []), ("no", [])],
          "game c, read while it ran, keeps its owner while it closes: game a's list reads no game (got %s)" % got)
    got = reads(["43380|1796339000000|s1|%s\n" % C_CMD, "43380|1796339000000|s1|\n"],
                lambda: [(row["pid"], row["instance"]) for row in G.games()])
    check(got[-1] == ("no", [(43380, "c")]),
          "games still lists the closing pid with owner c (got %s)" % got)
    got = reads(["43380|1796339000000|s1|\n"])
    check(got[0][0] == "blind", "a game never read with its command line still blinds the list (got %s)" % got)
    got = reads(["43380|1796339000000|s1|%s\n" % C_CMD, "43380|1796339999000|s1|\n"])
    check(got[-1][0] == "blind", "a reused pid (a new creation time) is not given the old process's owner (got %s)" % got)
    got = reads(["43380||s1|%s\n" % C_CMD, "43380||s1|\n"])
    check(got[-1][0] == "blind", "a process with no creation time is not matched by pid alone (got %s)" % got)
    got = reads(["43380|1796339000000|s1|%s\n" % C_CMD, "", "43380|1796339000000|s1|\n"],
                lambda: (G.pids("a"), dict(G._SEEN)))
    check(got[0] == ("no", ([], {(43380, "1796339000000"): "c"}))
          and got[1] == ("no", ([], {}))
          and got[2][0] == "blind",
          "_SEEN holds only the games of the newest list and forgets a process once it leaves (got %s)" % got)
    print("%s selftest_game_instance_other_closing: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
