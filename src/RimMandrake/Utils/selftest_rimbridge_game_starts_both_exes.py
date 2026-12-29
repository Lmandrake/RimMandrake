#!/usr/bin/env python3
"""selftest_rimbridge_game_starts_both_exes.py - rimbridge_client.game_starts() counts a RimWorld 1.7 game (RimWorld.exe)
as a running RimWorld, as it counts a 1.6 game (RimWorldWin64.exe).

game_starts() answers "which games run" for the in-flight call markers: a marker whose game is gone is moot. It read
RimWorldWin64.exe alone, so on a 1.7 game (ArchBig since 2026-12-03, Steve1 and Steve2 since 2026-12-04) it read "no
game runs" and called a marker moot while its game ran (RIMMANDRAKE_CENSUS_RESIDUAL_ONE_SIX_IN_EVERY_AREA_HE_ASKED).

game_starts() is Windows only (Toolhelp snapshot), so the reading runs under Windows python (python.exe) with the process
snapshot faked: Process32FirstW/NextW walk a fixed table. No real process is read.
"""
import glob
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def windows_python(path=None, apps_glob="/mnt/c/Users/*/AppData/Local/Microsoft/WindowsApps/python.exe"):
    """Windows python.exe: on PATH, else in a Windows user's WindowsApps folder.

    A timer's service runs with PATH=/usr/bin:/bin and no Windows folders, so shutil.which alone read "could not look"
    and the door's refresh counted the test red while the same test passes under a login shell."""
    return shutil.which("python.exe", path=path) or next(iter(sorted(glob.glob(apps_glob))), None)

PROBE = r'''
import sys, ctypes
sys.path.insert(0, sys.argv[1])
import rimbridge_client as R
table = sys.argv[2].split(",") if sys.argv[2] else []

class Snap:                     # a callable that takes .restype, as a ctypes function does
    def __call__(self, *a):
        return 7

class K:
    def __init__(self):
        self.i = 0
        self.CreateToolhelp32Snapshot = Snap()
    def _fill(self, e):
        if self.i >= len(table):
            return 0
        e.szExeFile = table[self.i]
        e.th32ProcessID = 1000 + self.i
        self.i += 1
        return 1
    def Process32FirstW(self, snap, ref):
        self.i = 0
        return self._fill(ref._obj)
    def Process32NextW(self, snap, ref):
        return self._fill(ref._obj)
    def CloseHandle(self, h):
        return 1

class W:
    kernel32 = K()
ctypes.windll = W()
R._proc_start = lambda pid: R._FILETIME_EPOCH + 10 ** 7 * 1796339000
print("STARTS", R.game_starts())
'''


def main():
    fails = []
    py = windows_python()
    if not py:
        print("COULD NOT LOOK selftest_rimbridge_game_starts_both_exes: no Windows python.exe on PATH")
        return 2
    # rimbridge_client asks rmpaths for the data root when it is imported. Guardian's Windows user has none, so give one.
    env = dict(os.environ, RM_DATA_ROOT="C:\\rm-selftest-data-root",
               WSLENV=":".join([p for p in os.environ.get("WSLENV", "").split(":")
                                if p and p.split("/")[0] != "RM_DATA_ROOT"] + ["RM_DATA_ROOT"]))
    utils = subprocess.run(["wslpath", "-w", HERE], capture_output=True, text=True).stdout.strip()
    for table, want, label in (("RimWorld.exe", 1, "a 1.7 game (RimWorld.exe) is a running RimWorld"),
                               ("RimWorldWin64.exe", 1, "a 1.6 game (RimWorldWin64.exe) is a running RimWorld"),
                               ("RimWorld.exe,explorer.exe,RimWorldWin64.exe", 2, "both games, and nothing else"),
                               ("explorer.exe", 0, "no game: [] (gone), never None")):
        r = subprocess.run([py, "-I", "-c", PROBE, utils, table], capture_output=True, text=True, timeout=120, env=env)
        line = [ln for ln in r.stdout.splitlines() if ln.startswith("STARTS")]
        got = line[0][len("STARTS "):] if line else None
        ok = got is not None and got != "None" and len(eval(got)) == want
        print(("ok   " if ok else "FAIL ") + "%s: %s %s" % (label, got, r.stderr.strip()[-200:]))
        if not ok:
            fails.append(label)
    print(("PASS" if not fails else "FAIL") + " selftest_rimbridge_game_starts_both_exes: %d failed" % len(fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
