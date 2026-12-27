#!/usr/bin/env python3
"""selftest_unmeasured_exit.py - a check that could not look reads UNMEASURED, never a pass (unmeasured_exit.py).

Promise (design/specs/2026-12-04-test-time-budgets/boundary.md, tip_check_holds_the_pointer_on_a_check_that_could_not_look):
selftest_game_version_guard.py, run with no .NET SDK it can reach, exits unmeasured_exit.UNMEASURED_RC with the
unmeasured phrase, and the selftest runner and the door read it UNMEASURED. The door's and the tip check's own half (the
pointer stays) is pinned in selftest_test_budgets.py with fixture checks.

The SDK is made unreachable for one child run: a PATH of links to every tool but dotnet, dotnet.exe and wslpath (so no
Windows host is searched), a HOME with no ~/.dotnet, and RM_DOTNET10 naming a fake host whose SDK is 8. Danger guarded:
exit 0 after COULD NOT LOOK read green at 0cea7c3b9cb2 and 5d2167e2c818 on SteveDesktop, where Archmagi read the CS1061
break (design/specs/2026-12-15-tip-check-on-stevedesktop/trial.md).
"""
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import game_version as GV  # noqa: E402
import unmeasured_exit as UE  # noqa: E402
import rmpaths  # noqa: E402
import run_selftests as RS  # noqa: E402
import selftest_game_version_guard as GG  # noqa: E402

FAILS = []
GUARD = os.path.join(HERE, "selftest_game_version_guard.py")
# danger: a hung child would hold the check slot for good; the guard took 60 s with no SDK and 49 s with one
# (SteveDesktop, 2026-12-15): ten times the longest measured run
GUARD_CAP_S = 600


def check(ok, msg):
    print(("ok   " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def t_the_pair_decides():
    P, RC = UE.UNMEASURED_PHRASE, UE.UNMEASURED_RC
    check(UE.could_not_look(RC, "x " + P), "the status and the phrase: could not look")
    check(not UE.could_not_look(RC, "no phrase"), "the status alone is no could-not-look")
    check(not UE.could_not_look(0, P) and not UE.could_not_look(1, P) and not UE.could_not_look(None, P),
          "the phrase alone is no could-not-look")
    check(RS.UNMEASURED_PHRASE == P, "the runner reads the one phrase")


def t_the_guard_s_verdict():
    check(GG.verdict([], []) == ("PASS", 0), "no fail, all looked: PASS, exit 0")
    check(GG.verdict(["x"], ["y"]) == ("FAIL", 1), "a fail beside a could-not-look: FAIL, exit 1")
    check(GG.verdict([], ["y"]) == ("UNMEASURED", UE.UNMEASURED_RC), "no fail, one could-not-look: UNMEASURED")


def blind_env(tmp):
    """An environment in which no .NET SDK can be reached."""
    farm = os.path.join(tmp, "bin")
    os.makedirs(farm)
    for d in os.environ.get("PATH", "").split(os.pathsep):
        if not d or d.startswith("/mnt/") or not os.path.isdir(d):
            continue
        for n in os.listdir(d):
            p, link = os.path.join(d, n), os.path.join(farm, n)
            if n in ("dotnet", "dotnet.exe", "wslpath") or os.path.lexists(link):
                continue
            if os.path.isfile(p) and os.access(p, os.X_OK):
                os.symlink(p, link)
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    fake = os.path.join(tmp, "dotnet")
    with open(fake, "w") as f:
        f.write("#!/bin/sh\necho 8.0.428\n")
    os.chmod(fake, 0o755)
    env = {k: v for k, v in os.environ.items() if k not in ("RM_SELFTEST_NESTED",)}
    env.update(PATH=farm, HOME=home, RM_DOTNET10=fake, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    if not env.get("RM_DATA_ROOT"):
        try:
            env["RM_DATA_ROOT"] = str(rmpaths.rm_data_root())
        except rmpaths.RmDataRootUnset:
            pass
    if not env.get("RM_GAME_BACKUPS_ROOT"):
        # Lodestar's machine table lies in the real HOME, so its helper gives no storage root under this one
        try:
            env["RM_GAME_BACKUPS_ROOT"] = GV.storage_root()
        except GV.CouldNotLook:
            pass
    return env


def t_the_guard_with_no_sdk_reads_unmeasured():
    tmp = tempfile.mkdtemp(prefix="unmeasured_exit_")
    try:
        r = subprocess.run([sys.executable, GUARD], env=blind_env(tmp), capture_output=True, text=True,
                           timeout=GUARD_CAP_S)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    out = r.stdout + r.stderr
    # the child's lines are echoed with the phrase masked: this test's own output must not carry it, or the runner
    # reads this test UNMEASURED (rc 0 and the phrase)
    said = [ln.replace(UE.UNMEASURED_PHRASE, "<the unmeasured phrase>") for ln in out.splitlines()
            if ln.startswith("COULD NOT LOOK") or ln.startswith("FAIL") or "selftest_game_version_guard:" in ln]
    check(r.returncode == UE.UNMEASURED_RC and UE.UNMEASURED_PHRASE in out
          and any(ln.startswith("COULD NOT LOOK companion probe fixture") for ln in said)
          and not any(ln.startswith("FAIL") for ln in said),
          "with no SDK the guard exits the could-not-look status, no FAIL (rc %s: %s)" % (r.returncode, said))
    check(RS.classify(r.returncode, out)[0] == "UNMEASURED",
          "the runner reads that run UNMEASURED: %s" % (RS.classify(r.returncode, out)[0],))


def t_missing_memory_pen():
    child = os.path.join(HERE, "selftest_run_selftests.py")
    r = subprocess.run([sys.executable, child], capture_output=True, text=True, timeout=120,
                       env={**os.environ, "RM_SELFTEST_NO_HARNESS": "1", "RM_SELFTEST_NESTED": "1"})
    check(UE.could_not_look(r.returncode, r.stdout) and "memory pen probe failed" in r.stdout,
          "missing memory pen reports UNMEASURED (rc %s)" % r.returncode)


def t_unreadable_ship_dump():
    import selftest_ship_paint_closure as ship
    output = io.StringIO()
    with patch.object(ship.os, "listdir", return_value=["ThingDef.json"]), \
            patch.object(ship, "open", create=True, side_effect=PermissionError("ThingDef.json")), \
            contextlib.redirect_stdout(output):
        rc = ship.main()
    check(UE.could_not_look(rc, output.getvalue()) and "ThingDef.json" in output.getvalue(),
          "unreadable ThingDef reports UNMEASURED (rc %s)" % rc)


def t_founder_passion_enum():
    import selftest_founders_paint_closure as founders
    with tempfile.TemporaryDirectory() as tmp:
        fragment = Path(tmp) / "founder.xml"
        fragment.write_text("\n<li><def>Minor</def><passion>Minor</passion></li>")
        bad = founders.violations(fragment, set(), set())
    check(bad == [("def", "Minor")], "only passion accepts the enum Minor (got %r)" % bad)


def main():
    for fn in (t_the_pair_decides, t_the_guard_s_verdict, t_the_guard_with_no_sdk_reads_unmeasured,
               t_missing_memory_pen, t_unreadable_ship_dump, t_founder_passion_enum):
        print("-- " + fn.__name__)
        try:
            fn()
        except Exception as e:  # noqa: BLE001 - a crash of one is its FAIL
            check(False, "%s raised %s: %s" % (fn.__name__, type(e).__name__, e))
    print("%s selftest_unmeasured_exit: %d failed" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
