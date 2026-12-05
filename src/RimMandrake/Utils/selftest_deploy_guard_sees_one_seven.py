#!/usr/bin/env python3
"""selftest_deploy_guard_sees_one_seven.py - the two any-game guards before a deploy (art/enact.py game_running, the live
queue's prep_wsl.py game_running) see a RimWorld 1.7 game, whose process is RimWorld.exe.

RimWorld 1.7 (Waylith) runs as RimWorld.exe and its folder holds no RimWorldWin64.exe (ArchBig since 2026-12-03, Steve1
and Steve2 since 2026-12-04). A guard that asked tasklist for RimWorldWin64.exe alone read "no game" under a running 1.7
game and let a deploy write a DLL the game holds open (RIMMANDRAKE_CENSUS_RESIDUAL_ONE_SIX_IN_EVERY_AREA_HE_ASKED).

Every process read is faked in this process (subprocess.run is replaced): the machine's own games are never read.
"""
import os
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
for p in (HERE, os.path.join(HERE, "art"), os.path.join(HERE, "modcheck", "live_queue")):
    sys.path.insert(0, p)
import game_instance as GI  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


class Machine:
    """A fake Windows process table that holds the named exes; blind=True answers nothing a reader can trust."""

    def __init__(self, exes, blind=False):
        self.exes, self.blind = exes, blind

    def run(self, argv, *a, **k):
        s = " ".join(str(x) for x in argv)
        if self.blind:
            raise OSError("no process list")
        out = ""
        if "powershell" in os.path.basename(str(argv[0])).lower():
            for i, x in enumerate(self.exes):
                if "Name=''%s''" % x in s:
                    out += "%d|1796339000000|C:\\Games\\RimWorld\\%s\n" % (4321 + i, x)
            out += GI.LIST_OK + "\n"
        elif "tasklist" in s.lower():
            rows = ['"%s","%d","Console","1","900,000 K"' % (x, 4321 + i) for i, x in enumerate(self.exes)
                    if ("IMAGENAME eq " not in s) or ("IMAGENAME eq %s" % x) in s]
            out = "\n".join(rows) or "INFO: No tasks are running which match the specified criteria."
        return subprocess.CompletedProcess(argv, 0, out, "")


def ask(mod, fn, machine):
    keep = subprocess.run
    subprocess.run = machine.run
    try:
        return getattr(mod, fn)()
    finally:
        subprocess.run = keep


def check_prep_rollback(prep):
    for failure in ("compose", "launch", "exit"):
        calls = []

        def deploy(*args, **kwargs):
            calls.append("deploy")
            if failure == "launch":
                raise OSError("deploy executable unavailable")
            return subprocess.CompletedProcess(args, int(failure == "exit"), "", "deploy failed")

        def compose(_pids):
            calls.append("compose")
            raise OSError("ModsConfig replace failed")

        modules = {
            "runner": SimpleNamespace(swap_to_test_list=lambda: calls.append("minimal"),
                                      compose_test_list=compose, restore_full=lambda: calls.append("restore")),
            "jobs": SimpleNamespace(suite_mods=lambda: ["TestMod"]),
            "suite_set": SimpleNamespace(closure=lambda _: ["test.mod"], deploy_plans=lambda _: [["--mod", "TestMod"]]),
        }
        with patch.dict(sys.modules, modules), patch.object(prep, "game_running", return_value=False), \
                patch.object(subprocess, "run", deploy):
            try:
                rc = prep.main(["--apply"])
            except OSError as e:
                rc = str(e)
        expected = ["minimal", "deploy"] + (["compose"] if failure == "compose" else []) + ["restore"]
        check(rc == 1 and calls == expected, "prep restores FULL after %s failure: %r, %r" % (failure, rc, calls))


def main():
    import enact
    import prep_wsl
    for mod, label, blind_reads in ((enact, "art/enact.py", True), (prep_wsl, "prep_wsl.py", None)):
        got = ask(mod, "game_running", Machine(["RimWorld.exe"]))
        check(got is True, "%s sees a running RimWorld 1.7 game (RimWorld.exe): %r" % (label, got))
        got = ask(mod, "game_running", Machine(["RimWorldWin64.exe"]))
        check(got is True, "%s still sees a running 1.6 game (RimWorldWin64.exe, ArchSmall): %r" % (label, got))
        got = ask(mod, "game_running", Machine([]))
        check(got is False, "%s with no game reads no game: %r" % (label, got))
        got = ask(mod, "game_running", Machine([], blind=True))
        check(got is blind_reads, "%s when the list cannot be read answers %r, never 'no game': %r" % (label, blind_reads, got))
    check_prep_rollback(prep_wsl)
    print(("PASS" if not FAILS else "FAIL") + " selftest_deploy_guard_sees_one_seven: %d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
