#!/usr/bin/env python3
"""Selftest for src/RimMandrake/Utils/redgreen.py.

Covers every promise on design/specs/2026-11-23-one-test-call/boundary.md plus planted-fault cases.
"""
import hashlib
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
RIMFLOW = os.path.abspath(os.path.join(HERE, "..", "rimflow"))
for _p in (HERE, RIMFLOW):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import judge_certificate as JC  # noqa: E402
import redgreen as RG  # noqa: E402

TEST_PY = (
    "import sys\n"
    "sys.path.insert(0, '.')\n"
    "import a\n"
    "for i in range(50):\n"
    "    print('ok line %d' % i)\n"
    "ok = a.f() == 2\n"
    "print('FAIL f gives %s' % a.f() if not ok else 'PASS')\n"
    "sys.exit(0 if ok else 1)\n"
)
CMD = [sys.executable, "-B", "t.py"]


def _git(d, *args):
    return subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d] + list(args),
        check=True,
        capture_output=True,
        text=True,
        timeout=30,  # budget: fixture
    ).stdout


def _make_repo(old="def f():\n    return 1\n", new="def f():\n    return 2\n", test_at_parent=True, test=TEST_PY):
    d = tempfile.mkdtemp(prefix="selftest_redgreen_")
    _git(d, "init", "-q", "-b", "main")
    with open(os.path.join(d, "a.py"), "w", encoding="utf-8") as fh:
        fh.write(old)
    with open(os.path.join(d, "notes.txt"), "w", encoding="utf-8") as fh:
        fh.write("n\n")
    if test_at_parent:
        with open(os.path.join(d, "t.py"), "w", encoding="utf-8") as fh:
            fh.write(test)
    _git(d, "add", ".")
    _git(d, "commit", "-qm", "parent")
    with open(os.path.join(d, "a.py"), "w", encoding="utf-8") as fh:
        fh.write(new)
    with open(os.path.join(d, "notes.txt"), "w", encoding="utf-8") as fh:
        fh.write("n\nmy own uncommitted line\n")
    with open(os.path.join(d, "t.py"), "w", encoding="utf-8") as fh:
        fh.write(test)
    return d


def _make_patch(old_expr, new_expr):
    fd, path = tempfile.mkstemp(prefix="rg_fault_", suffix=".patch")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("--- a/a.py\n+++ b/a.py\n@@ -1,2 +1,2 @@\n def f():\n-    return %s\n+    return %s\n" % (old_expr, new_expr))
    return path


def _snap(d):
    files = {}
    for root, dirs, names in os.walk(d):
        dirs[:] = [x for x in dirs if x != ".git"]
        for n in names:
            p = os.path.join(root, n)
            with open(p, "rb") as fh:
                files[os.path.relpath(p, d)] = fh.read()
    return files, _git(d, "status", "--porcelain")


def t_the_tree_is_as_it_was():
    d = _make_repo()
    p_good = _make_patch(2, 9)
    p_stale = _make_patch(77, 78)
    before = _snap(d)
    r = RG.redgreen(d, CMD, faults=[p_good, p_stale])
    assert r["answer"] == "COULD_NOT_LOOK", r
    assert _snap(d) == before, "tree or index changed after redgreen"
    # Also after a hung fault leg, the fault must be reversed cleanly.
    d2 = _make_repo(test="import sys, time\nsys.path.insert(0, '.')\nimport a\nif a.f() == 9:\n    time.sleep(20)\nsys.exit(0 if a.f() == 2 else 1)\n")
    before2 = _snap(d2)
    r2 = RG.redgreen(d2, CMD, faults=[p_good], deadline_s=1)  # budget: fixture
    assert r2["answer"] == "COULD_NOT_LOOK" and "hung" in r2["why"].lower(), r2
    assert _snap(d2) == before2, "tree was not restored after hung fault leg"
    # No __pycache__ leaked.
    assert not os.path.exists(os.path.join(d2, "__pycache__"))


def t_could_not_look_is_never_red():
    # Missing test at parent without overlay (Python exits 2) -> could_not_look, never red.
    d_miss = _make_repo(test_at_parent=False)
    r_miss = RG.redgreen(d_miss, CMD)
    assert r_miss["parent"]["verdict"] == "could_not_look" and r_miss["answer"] == "COULD_NOT_LOOK", r_miss

    # Crash / import error (exit 3) -> could_not_look, never red.
    d_crash = _make_repo(test="import sys\nsys.exit(3)\n")
    r_crash = RG.redgreen(d_crash, CMD)
    assert r_crash["answer"] == "COULD_NOT_LOOK", r_crash

    # Hung test -> could_not_look with "hung" in why.
    d_hung = _make_repo(test="import time\ntime.sleep(20)\n")
    r_hung = RG.redgreen(d_hung, CMD, deadline_s=1)  # budget: fixture
    assert r_hung["answer"] == "COULD_NOT_LOOK" and "hung" in r_hung["why"].lower(), r_hung

    # Unstartable command -> could_not_look.
    d_bad = _make_repo()
    r_bad = RG.redgreen(d_bad, ["/no/such/binary"])
    assert r_bad["answer"] == "COULD_NOT_LOOK", r_bad

    # Non-applying fault -> could_not_look.
    r_stale = RG.redgreen(d_bad, CMD, faults=[_make_patch(77, 78)])
    assert r_stale["faults"][0]["verdict"] == "could_not_look" and r_stale["answer"] == "COULD_NOT_LOOK", r_stale


def t_each_leg_names_its_build():
    d = _make_repo()
    with open(os.path.join(d, "m.dll"), "wb") as fh:
        fh.write(b"built bytes")
    h = hashlib.sha256(b"built bytes").hexdigest()
    head = _git(d, "rev-parse", "HEAD").strip()[:10]
    r = RG.redgreen(d, CMD, reads_build=["m.dll", "gone.dll"])
    assert head in r["parent"]["tree"], r["parent"]["tree"]
    assert "work" in r["work"]["tree"].lower(), r["work"]["tree"]
    assert r["work"]["build"] == {"m.dll": h, "gone.dll": "absent"}, r["work"]["build"]
    assert r["answer"] == "COULD_NOT_LOOK", r


def t_parent_red_work_green_gives_red_then_green():
    d = _make_repo()
    p_catch = _make_patch(2, 9)
    p_equiv = _make_patch(2, "1 + 1")

    r_ok = RG.redgreen(d, CMD, faults=[p_catch])
    assert r_ok["answer"] == "RED_THEN_GREEN", r_ok
    assert r_ok["parent"]["verdict"] == "red" and r_ok["work"]["verdict"] == "green"
    assert r_ok["faults"][0]["verdict"] == "red"

    r_eq = RG.redgreen(d, CMD, faults=[p_equiv])
    assert r_eq["answer"] == "GREEN_ON_FAULT" and r_eq["faults"][0]["verdict"] == "green", r_eq

    r_gp = RG.redgreen(_make_repo(old="def f():\n    return 2\n"), CMD)
    assert r_gp["answer"] == "GREEN_ON_PARENT", r_gp

    r_rw = RG.redgreen(_make_repo(new="def f():\n    return 3\n"), CMD)
    assert r_rw["answer"] == "RED_ON_WORK", r_rw


def t_overlay_applies_new_test_to_parent():
    d = _make_repo(test_at_parent=False)
    r = RG.redgreen(d, CMD, overlay=["t.py"])
    assert r["answer"] == "RED_THEN_GREEN", r
    assert r["parent"]["verdict"] == "red" and r["work"]["verdict"] == "green"


def t_shares_planting_code_with_red_seen():
    # Verify both redgreen and judge_certificate use judge_certificate.plant_and_run.
    assert hasattr(JC, "plant_and_run") and callable(JC.plant_and_run)
    calls = []
    orig = JC.plant_and_run

    def spy(*args, **kwargs):
        calls.append(args[1])
        return orig(*args, **kwargs)

    d = _make_repo()
    p = _make_patch(2, 9)
    JC.plant_and_run = spy
    try:
        r = RG.redgreen(d, CMD, faults=[p])
    finally:
        JC.plant_and_run = orig
    assert r["answer"] == "RED_THEN_GREEN" and calls == [p], (r, calls)


def t_failing_lines_extracted_not_whole_output():
    d = _make_repo()
    r = RG.redgreen(d, CMD)
    assert any("FAIL f gives 1" in ln for ln in r["parent"]["lines"]), r["parent"]["lines"]
    assert len(r["parent"]["lines"]) < 10, "should not dump all 50 passing lines: %d" % len(r["parent"]["lines"])
    assert r["work"]["lines"] == [], r["work"]["lines"]


def main():
    tests = [
        t_the_tree_is_as_it_was,
        t_could_not_look_is_never_red,
        t_each_leg_names_its_build,
        t_parent_red_work_green_gives_red_then_green,
        t_overlay_applies_new_test_to_parent,
        t_shares_planting_code_with_red_seen,
        t_failing_lines_extracted_not_whole_output,
    ]
    for fn in tests:
        fn()
        print("PASS %s" % fn.__name__)
    print("PASS %d/%d" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
