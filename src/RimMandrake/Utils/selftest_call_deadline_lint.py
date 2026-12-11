#!/usr/bin/env python3
"""Offline selftest of call_deadline_lint.py (CALL_DEADLINES_ENFORCE_130_OPEN_ENDED).

    python3 src/RimMandrake/Utils/selftest_call_deadline_lint.py

1. Synthetic tree in a temp dir: an unbounded run() is RED unless allowlisted; timeout= and a **kwargs splat
   are bounded; `import subprocess as sp` and `from subprocess import check_output as co` are followed; one
   call past the allowance is RED; a literal external call (powershell.exe, git push) is RED even when
   allowlisted; a passed burn-down date is RED; selftest files are skipped; an empty tree scans 0 calls.
2. robocopy: in .py an unbounded run, a missing timeout= and any Popen are RED, /R:2 /W:5 with timeout= is
   GREEN; in .ps1 the /R /W bounds decide; a .sh line also needs `timeout N`; comments never count.
3. main on a fixture repo: an allowlisted call is green; a new open call, allowlist slack and a missing burn-down
   date are red; a blind scan is UNMEASURED. The live tree is never read here (one fault, one red).
"""
import contextlib
import datetime as dt
import io
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import call_deadline_lint as L  # noqa: E402

FAILS = []
N = [0]


def check(cond, msg):
    N[0] += 1
    if not cond:
        FAILS.append(msg)


SRC = '''import subprocess
import subprocess as sp
from subprocess import check_output as co

def a():
    subprocess.run(["git", "status"])                       # open, local

def b():
    subprocess.run(["git", "status"], timeout=30)           # bounded
    sp.check_call(["ls"], **{"timeout": 5})                 # splat: bounded

def c():
    sp.call(["ls"])                                         # open via alias
    co(["ls"])                                              # open via from-import

def d():
    subprocess.run(["powershell.exe", "-Command", "x"])     # external
    subprocess.run(["git", "-C", ".", "push", "origin"])    # external: git network
'''

with tempfile.TemporaryDirectory() as td:
    root = os.path.join(td, "src", "pkg")
    os.makedirs(root)
    open(os.path.join(root, "m.py"), "w").write(SRC)
    open(os.path.join(root, "selftest_m.py"), "w").write(SRC)       # skipped
    total, opened, unparsed = L.scan_deadlines(td, ("src/pkg",))
    check(total == 7, "fixture: 7 blocking calls in m.py only, got %d" % total)
    keys = sorted((s, c, e) for _r, s, c, _l, e in opened)
    check(keys == [("a", "run", False), ("c", "call", False), ("c", "check_output", False),
                   ("d", "run", True), ("d", "run", True)], "fixture: open calls %s" % keys)
    check(not unparsed, "fixture: unparsed %s" % unparsed)

    today = dt.date(2026, 11, 3)
    reds = L.check_deadlines(opened, {"calls": {}}, today)
    check(len(reds) == 5, "no allowlist: 5 reds, got %d" % len(reds))
    allow = {"burn_down_by": "2027-01-31", "calls": {
        "src/pkg/m.py::a::run": 1, "src/pkg/m.py::c::call": 1, "src/pkg/m.py::c::check_output": 1,
        "src/pkg/m.py::d::run": 2}}
    reds = L.check_deadlines(opened, allow, today)
    check(len(reds) == 2 and all("never allowlisted" in r for r in reds), "external stays red: %s" % reds)
    local = [o for o in opened if not o[4]]
    check(L.check_deadlines(local, allow, today) == [], "allowlisted local calls are green")
    check(len(L.check_deadlines(local + [local[0]], allow, today)) == 1, "one call past the allowance is red")
    check(any("burn-down" in r for r in L.check_deadlines(local, allow, dt.date(2027, 2, 1))),
          "a passed burn-down date is red")
    allow["calls"]["src/pkg/m.py::gone::run"] = 1
    check(sorted(L.slack(local, allow)) == ["src/pkg/m.py::d::run", "src/pkg/m.py::gone::run"],
          "slack finds fixed calls (and an external entry, which can never count)")

    empty = os.path.join(td, "src", "empty")
    os.makedirs(empty)
    check(L.scan_deadlines(td, ("src/empty",))[0] == 0, "empty tree scans 0")

    # robocopy
    open(os.path.join(td, "r.py"), "w").write(
        'import subprocess\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/E"])\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/R:2", "/W:5"])\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/R:2", "/W:5"], timeout=900)\n'
        'subprocess.Popen(["robocopy.exe", "a", "b", "/R:2", "/W:5"])\n'
        '# subprocess.run(["robocopy", "x"]) in a comment\n'
        'x = "robocopy in a plain string is not a call"\n')
    open(os.path.join(td, "c.ps1"), "w").write(
        "# robocopy a b in a comment\nrobocopy a b /E\nrobocopy a b /E /R:2 /W:5\nrobocopy a b /R:9 /W:5\n")
    open(os.path.join(td, "s.sh"), "w").write(
        "robocopy.exe a b /R:2 /W:5\ntimeout 600 robocopy.exe a b /R:2 /W:5\n"
        "robocopy.exe a b /R:2 /W:5 # timeout 600\n")
    reds = L.scan_robocopy(td, ["r.py", "c.ps1", "s.sh"])
    lines = sorted(r.split(" ")[0] for r in reds)
    check(lines == ["c.ps1:2", "c.ps1:4", "r.py:2", "r.py:3", "r.py:5", "s.sh:1", "s.sh:3"], "robocopy reds %s" % lines)
    check(any("Popen" in r for r in reds), "Popen robocopy names the fix")
    # the caps themselves (/R:<=5, /W:<=30), pinned at the boundary in every file kind
    open(os.path.join(td, "cap.py"), "w").write(
        'import subprocess\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/R:6", "/W:5"], timeout=60)\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/R:2", "/W:31"], timeout=60)\n'
        'subprocess.run(["robocopy.exe", "a", "b", "/R:5", "/W:30"], timeout=60)\n')
    open(os.path.join(td, "cap.ps1"), "w").write(
        "robocopy a b /R:6 /W:5\nrobocopy a b /R:2 /W:31\nrobocopy a b /R:5 /W:30\n")
    open(os.path.join(td, "cap.sh"), "w").write(
        "timeout 60 robocopy a b /R:6 /W:5\ntimeout 60 robocopy a b /R:2 /W:31\n"
        "timeout 60 robocopy a b /R:5 /W:30\n")
    creds = L.scan_robocopy(td, ["cap.py", "cap.ps1", "cap.sh"])
    clines = sorted(r.split(" ")[0] for r in creds)
    check(clines == ["cap.ps1:1", "cap.ps1:2", "cap.py:2", "cap.py:3", "cap.sh:1", "cap.sh:2"],
          "robocopy caps: /R:6 and /W:31 red, /R:5 /W:30 green: %s" % clines)

# 3. The lint's main on a fixture repo (never the live tree: the live tree is the lint's own row in
#    publish_tree_checks.json and the style door's reading of a change's files; one fault, one red,
#    design/specs/2026-12-11-tests-earn-their-place/boundary.md).
def run_main(repo, allow):
    old = (L.REPO, L.ALLOWLIST)
    path = os.path.join(repo, "allow.json")
    with open(path, "w") as fh:
        fh.write(__import__("json").dumps(allow))
    L.REPO, L.ALLOWLIST = repo, path
    buf = io.StringIO()
    try:
        with contextlib.redirect_stdout(buf):
            rc = L.main([])
    finally:
        L.REPO, L.ALLOWLIST = old
    return rc, buf.getvalue()


with tempfile.TemporaryDirectory() as repo:
    pkg = os.path.join(repo, "src", "RimMandrake", "Utils")
    os.makedirs(pkg)
    os.makedirs(os.path.join(repo, "src", "RimMandrake", "rimflow"))
    with open(os.path.join(pkg, "tool.py"), "w") as fh:
        fh.write("import subprocess\n\ndef go():\n    subprocess.run(['ls'], timeout=60)\n    subprocess.run(['ls'])\n")
    import subprocess as _sp
    _sp.run(["git", "init", "-q", repo], check=True, timeout=60)
    _sp.run(["git", "-C", repo, "add", "-A"], check=True, timeout=60)
    entry = "src/RimMandrake/Utils/tool.py::go::run"
    rc, out = run_main(repo, {"burn_down_by": "2099-01-01", "calls": {entry: 1}})
    check(rc == 0, "fixture main: an allowlisted open call is green (exit %d)\n%s" % (rc, out))
    rc, out = run_main(repo, {"burn_down_by": "2099-01-01", "calls": {}})
    check(rc == 1 and "new call: pass timeout=" in out, "fixture main: a new open call is red (exit %d)" % rc)
    rc, out = run_main(repo, {"burn_down_by": "2099-01-01", "calls": {entry: 2}})
    check(rc == 1 and "allowlist slack" in out, "fixture main: allowlist slack is red (exit %d)" % rc)
    rc, out = run_main(repo, {"calls": {entry: 1}})
    check(rc == 1 and "no burn-down date" in out, "fixture main: an allowlist with no burn-down date is red (exit %d)" % rc)
    empty = os.path.join(repo, "empty")
    os.makedirs(empty)
    rc, out = run_main(empty, {"burn_down_by": "2099-01-01", "calls": {}})
    check(rc == 2 and "UNMEASURED" in out, "fixture main: a scan that sees no call is UNMEASURED (exit %d)" % rc)

for f in FAILS:
    print("FAIL " + f)
print("RESULT: %d/%d %s" % (N[0] - len(FAILS), N[0], "PASS" if not FAILS else "FAIL"))
sys.exit(1 if FAILS else 0)
