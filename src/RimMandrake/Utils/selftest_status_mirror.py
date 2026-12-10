#!/usr/bin/env python3
"""selftest_status_mirror.py: offline selftest of status_mirror.py (RIMMANDRAKE_MIRROR_STATUS_PAGES_TO_DRIVE_FOR_HIS_LAPTOP).

    python3 src/RimMandrake/Utils/selftest_status_mirror.py

Promises, on a temporary source folder and a temporary target folder (no Drive, no PowerShell):
1 a page absent from the target is copied, and the target holds the source's bytes
2 a second run with unchanged sources copies nothing and says unchanged
3 a changed source is copied again; an unchanged neighbour stays unchanged
4 a source that is missing says "source missing", exits non-zero, and does not stop the other pages
5 a target whose parent folder is absent (the Drive is not mounted) says "drive not reachable" and exits non-zero
6 an unset config variable fails by its name (exit 2), never a fallback path
7 the PowerShell route: its reading of the target, parsed from the program's own output lines (a fake powershell)
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def run(env_extra, unset=()):
    env = {k: v for k, v in os.environ.items() if not k.startswith("RM_STATUS_MIRROR") and k not in unset}
    env.update(env_extra)
    r = subprocess.run([sys.executable, str(HERE / "status_mirror.py")], env=env, capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr


with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    (td / "src").mkdir()
    (td / "drive").mkdir()
    a, b = td / "src" / "A.md", td / "src" / "B.html"
    a.write_text("alpha 1\n")
    b.write_text("<p>beta</p>\n")
    target = td / "drive" / "status"
    env = {"RM_STATUS_MIRROR_SOURCES": f"{a}:{b}", "RM_STATUS_MIRROR_TARGET": str(target)}

    rc, out = run(env)
    check(rc == 0 and out.count("copied") >= 2 and (target / "A.md").read_bytes() == a.read_bytes()
          and (target / "B.html").read_bytes() == b.read_bytes(), "1 absent pages are copied, bytes equal")
    rc, out = run(env)
    check(rc == 0 and "copied" not in out.replace("unchanged", "") and out.count("unchanged") == 2, "2 second run: both unchanged")
    a.write_text("alpha 2\n")
    rc, out = run(env)
    lines = {ln.split()[1]: ln.split()[0] for ln in out.splitlines() if ln.split()[:1] in (["copied"], ["unchanged"])}
    check(rc == 0 and lines.get("A.md") == "copied" and lines.get("B.html") == "unchanged"
          and (target / "A.md").read_text() == "alpha 2\n", "3 changed source copied, neighbour unchanged")
    missing = td / "src" / "GONE.md"
    a.write_text("alpha 3\n")
    rc, out = run({**env, "RM_STATUS_MIRROR_SOURCES": f"{missing}:{a}"})
    check(rc != 0 and "source missing" in out and (target / "A.md").read_text() == "alpha 3\n",
          "4 missing source: non-zero, named, the other page still copied")
    rc, out = run({**env, "RM_STATUS_MIRROR_TARGET": str(td / "nodrive" / "status")})
    check(rc != 0 and "drive not reachable" in out and not (td / "nodrive").exists(), "5 target parent absent: drive not reachable")
    rc, out = run({}, unset=())
    check(rc == 2 and "RM_STATUS_MIRROR_TARGET" in out, "6 unset config fails by name, exit 2")

    import status_mirror as SM  # noqa: E402
    fake = td / "fakeps.sh"
    fake.write_text("#!/bin/sh\nprintf 'REACHABLE\\nHASH A.md ABCDEF\\nABSENT B.html\\n'\n")
    fake.chmod(0o755)
    t = SM.PowershellTarget(r"G:\My Drive\Sync\x", str(fake))
    got = t.read()
    check(got == {"A.md": "abcdef", "B.html": None}, "7 powershell reading parsed (hash lowercased, absent = None)")
    fake.write_text("#!/bin/sh\nprintf 'UNREACHABLE\\n'\n")
    try:
        SM.PowershellTarget(r"G:\My Drive\Sync\x", str(fake)).read()
        check(False, "7b unreachable raises DriveNotReachable")
    except SM.DriveNotReachable:
        check(True, "7b unreachable raises DriveNotReachable")

print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
sys.exit(1 if FAILS else 0)
