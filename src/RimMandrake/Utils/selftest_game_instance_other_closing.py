#!/usr/bin/env python3
"""selftest_game_instance_other_closing.py - another instance's closing game does not blind this instance's list.

HARNESS_REPAIR_CAUSE_8B4ECB27 (testq J20261214T152616Z-a5ee84, 2026-12-14 15:31:49Z): game b's launch wait read
"cannot read the command line of game pid [43380]" because Steve3 was closing its game c at that moment (a closing
RimWorld reads an empty command line before it leaves the list). The same launch process had read pid 43380 as game c
while it ran. A process (pid and creation time) already attributed keeps its owner.

HARNESS_REPAIR_CAUSE_0B3F6FA7 (testq J20261227T032701Z-6f1069.a24, 2026-12-27 04:42:01Z): Steve1's `rw_game.sh up --wait`
starts a new process for each look, so none had read SteveH1's closing game (pid 79192) before. The RimWorld 1.7 log of
that game names its pid, start and command line in its header, and a fresh process reads the owner there. A game that
neither names still blinds. Reads game_instance.py (games, procs) with a fake process list and fake logs. No game, no
Windows.
"""
import contextlib
import datetime
import os
import sys
import tempfile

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


C_MS = 1796339000000        # the creation time of the closing game's process, in ms
H_CMD = ('D:\\ClaudeWork\\rimmandrake\\instances\\h\\game\\RimWorld.dll '
         '-savedatafolder=D:\\ClaudeWork\\rimmandrake\\instances\\h -Headless -NoCrashDialog')
A_CMD = 'D:\\SteamLibrary\\steamapps\\common\\RimWorld\\RimWorld.dll'


@contextlib.contextmanager
def logs(*files):
    """A machine whose only game logs are `files` ((path under the temp root, pid, start in ms, command line)): the
    instances root is <temp>/instances, game a's log folder <temp>/a."""
    keep = {k: os.environ.get(k) for k in ("RM_INSTANCES_ROOT", "RM_GAME_A_LOGDIR")}
    with tempfile.TemporaryDirectory() as d:
        os.makedirs(os.path.join(d, "instances"))
        os.makedirs(os.path.join(d, "a"))
        for rel, pid, ms, cmd in files:
            path = os.path.join(d, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            when = datetime.datetime.fromtimestamp(ms / 1000.0, datetime.timezone(datetime.timedelta(hours=-8)))
            with open(path, "w", encoding="utf-8") as f:
                f.write("=== Waylith log ===\nStarted:   %s.%03d -08:00\nVersion:   1.7.5041.1065\nProcess:   pid %d\n"
                        "Command:   %s\n\n2026-12-26 20:41:38.876  INFO [Game] a body line\nProcess:   pid 999\n"
                        % (when.strftime("%Y-%m-%d %H:%M:%S"), ms % 1000, pid, cmd))
        os.environ.update(RM_INSTANCES_ROOT=os.path.join(d, "instances"), RM_GAME_A_LOGDIR=os.path.join(d, "a"))
        try:
            yield
        finally:
            for k, v in keep.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)


def fresh_process():
    """fresh-process-reads-a-closing-games-owner-in-its-log: the first list this process reads has the empty command line."""
    owners = lambda: [(row["pid"], row["instance"]) for row in G.games()]  # noqa: E731
    row = "79192|%d|s1|\n" % C_MS
    for f in ("Player.log", "Player-prev.log"):
        with logs(("instances/h/Logs/" + f, 79192, C_MS + 468, H_CMD)):
            got = reads([row, row], owners)
            check(got == [("no", [(79192, "h")])] * 2, "the closing game's own %s names its owner h (got %s)" % (f, got))
            got = reads([row])
            check(got == [("no", [])], "game a's list reads no game while game h closes, %s (got %s)" % (f, got))
    with logs(("a/Logs.a/Player.log", 79192, C_MS + 948, A_CMD)):
        got = reads([row])
        check(got == [("no", [79192])], "game a's closing game is game a's by its log in Logs.a (got %s)" % got)
    with logs(("instances/h/Logs/Player.log", 79192, C_MS - 1, H_CMD)):
        got = reads([row])
        check(got[0][0] == "blind", "a log older than the process (its pid used again) names no owner (got %s)" % got)
        got = reads(["79192||s1|\n"])
        check(got[0][0] == "blind", "a process with no creation time takes no owner from a log (got %s)" % got)
    with logs(("instances/h/Logs/Player.log", 79192, C_MS + 467, H_CMD)):
        got = reads(["79192|%d|s1|\n" % (C_MS + 468)])
        check(got[0][0] == "blind", "a log one millisecond older in the same second names no owner (got %s)" % got)
    with logs(("instances/h/Logs/Player.log", 79193, C_MS + 468, H_CMD)):
        got = reads([row, "999|%d|s1|\n" % C_MS])
        check([g[0] for g in got] == ["blind", "blind"],
              "another pid's log, or a pid in a log's body, names no owner (got %s)" % got)
    with logs(("instances/h/Logs/Player.log", 79192, C_MS + 468, H_CMD)):
        got = reads(["79192|%d|s0|\n" % C_MS])
        check(got[0][0] == "blind" and "session 0" in got[0][1],
              "a game in Windows session 0 still blinds and is named, whatever its log says (got %s)" % got)


def main():
    same_process()
    fresh_process()
    print("%s selftest_game_instance_other_closing: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


def same_process():
    """another-instances-closing-game-keeps-its-owner: this process read the game while it ran; no log names it."""
    with logs():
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


if __name__ == "__main__":
    sys.exit(main())
