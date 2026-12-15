#!/usr/bin/env python3
"""selftest_game_instance_warm_list.py - the game process list answered by one warm PowerShell (game_instance.warm_list).

The danger it guards: scene.py lists the game processes before each s.run (game_watcher, the fresh reader's repair
1f9fd97de2), and a new powershell.exe for each list took 0.60 to 0.84 s on SteveDesktop (2026-12-14): about 450 s of a
paused game in one DirectSun herd rehearse of about 690 runs. One warm shell answers a list in 0.11 s. The warm shell
must never decide a list by itself when it fails: an ended, silent or malformed shell gives the list to a new
powershell.exe, as before. A fake shell (a Python script) stands in for powershell.exe; no Windows is needed.

    python3 src/RimMandrake/Utils/selftest_game_instance_warm_list.py      exit 0 all pass, 1 a failure
"""
import os
import subprocess
import sys
import tempfile
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import game_instance as G  # noqa: E402

FAILS = []
ROW = "4242|1797309785722|s1|D:\\SteamLibrary\\steamapps\\common\\RimWorld\\RimWorld.exe"
SHELL = r'''import os, re, sys, time
mode, starts = sys.argv[1], sys.argv[2]
with open(starts, "a") as f:
    f.write("start\n")
n = 0
for line in sys.stdin:
    m = re.search(r"'(RMWARM_END_[^']+)'\s*$", line)
    if not m:
        continue
    n += 1
    if mode == "silent":
        time.sleep(60)
    if mode == "die" and n > 1:
        sys.exit(3)
    out = [%r] + ([] if mode == "nolistok" else [%r]) + [m.group(1)]
    sys.stdout.write("\r\n".join(out) + "\r\n")
    sys.stdout.flush()
''' % (ROW, G.LIST_OK)


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


class Fake(object):
    """The shell script on disk, its start count, and the cold list (counted)."""

    def __init__(self, mode):
        self.dir = tempfile.mkdtemp(prefix="warm_list_")
        self.script = os.path.join(self.dir, "shell.py")
        self.starts = os.path.join(self.dir, "starts")
        with open(self.script, "w") as f:
            f.write(SHELL)
        self.mode, self.cold = mode, 0

    def argv(self):
        return [sys.executable, "-u", self.script, self.mode, self.starts]

    def started(self):
        try:
            with open(self.starts) as f:
                return len(f.read().split())
        except FileNotFoundError:
            return 0

    def cold_ps(self, script, timeout=60):
        self.cold += 1
        row = ROW.replace("4242|", "5151|", 1) if self.mode == "nolistok" else ROW
        return subprocess.CompletedProcess([], 0, row + "\r\n" + G.LIST_OK + "\r\n", "")


def run(mode, calls, on=True, warm_s=None):
    f = Fake(mode)
    G.warm_list(False)
    try:
        with patch.object(G, "_warm_argv", f.argv), patch.object(G, "_ps", f.cold_ps), \
                patch.object(G, "WARM_LIST_S", warm_s or G.WARM_LIST_S):
            if on:
                G.warm_list(True)
            rows = [G.games() for _ in range(calls)]
            shell = G._WARM.get("proc")
    finally:
        G.warm_list(False)
    return f, rows, shell


def t_one_warm_shell_answers_every_list():
    f, rows, _ = run("ok", 3)
    want = [{"pid": 4242, "start": 1797309785.722, "session": 1, "cmd": ROW.split("|", 3)[3], "instance": G.owner(ROW.split("|", 3)[3])}]
    check(f.started() == 1 and f.cold == 0, "three lists: one warm shell started, no cold list (started %d, cold %d)"
          % (f.started(), f.cold))
    check(all(r == want for r in rows), "the warm rows are the rows of the list: %s" % rows[:1])


def t_off_by_default():
    f, rows, _ = run("ok", 2, on=False)
    check(f.started() == 0 and f.cold == 2, "without warm_list() every list is cold, as before (started %d, cold %d)"
          % (f.started(), f.cold))


def t_an_ended_shell_hands_the_list_to_a_cold_one():
    f, rows, _ = run("die", 3)
    check(f.cold >= 1 and all(r and r[0]["pid"] == 4242 for r in rows),
          "a shell that ended: its list is read cold and answers the same rows (cold %d)" % f.cold)
    check(f.started() == 2, "the next list starts a new warm shell (started %d)" % f.started())


def t_a_silent_shell_is_ended_and_the_list_read_cold():
    f, rows, shell = run("silent", 1, warm_s=0.5)
    check(f.cold == 1 and rows[0] and rows[0][0]["pid"] == 4242, "a shell silent past WARM_LIST_S: the list is read cold")
    check(shell is None, "the silent shell is dropped")


def t_an_answer_without_the_list_mark_is_never_trusted():
    f, rows, _ = run("nolistok", 1)
    pids = [row["pid"] for row in rows[0]]
    check(f.cold == 1 and pids == [5151],
          "without %s only cold PID 5151 should survive (cold %d, PIDs %s)" % (G.LIST_OK, f.cold, pids))


def main():
    for name, fn in sorted(globals().items()):
        if name.startswith("t_") and callable(fn):
            try:
                fn()
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(False, "%s: %s: %s" % (name, type(e).__name__, e))
    print("%s selftest_game_instance_warm_list: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
