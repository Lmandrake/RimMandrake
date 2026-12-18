#!/usr/bin/env python3
"""Selftest for src/RimMandrake/rimflow/cycle_kit.py.

Tests all cycle_kit promises on design/specs/2026-11-23-visit-and-cycle-kits/boundary.md.
"""
import json
import os
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

import cycle_kit as CK  # noqa: E402

PY = sys.executable


def _make_tree():
    d = tempfile.mkdtemp(prefix="selftest_cycle_kit_")
    with open(os.path.join(d, "a.py"), "w", encoding="utf-8") as fh:
        fh.write("X = 1\nY = 5\n")
    for cmd in (["init", "-q", "-b", "main"], ["add", "."], ["commit", "-qm", "init"]):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", d] + cmd,
            check=True,
            capture_output=True,
            timeout=30,  # budget: fixture
        )
    return d


def _make_patch(old, new, var="X"):
    fd, path = tempfile.mkstemp(prefix="ck_fault_", suffix=".patch")
    body = ("-X = %s\n+X = %s\n Y = 5\n" % (old, new)) if var == "X" else (" X = 1\n-Y = %s\n+Y = %s\n" % (old, new))
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write("--- a/a.py\n+++ b/a.py\n@@ -1,2 +1,2 @@\n" + body)
    return path


DEC_X = {
    "id": "d_x",
    "command": '%s -B -c "import sys; sys.path.insert(0, \'.\'); import a; sys.exit(0 if a.X == 1 else 1)"' % PY,
}


def t_the_kit_writes_no_fault():
    d = _make_tree()
    out = os.path.join(tempfile.mkdtemp(prefix="ck_out_"), "lane2.jsonl")
    r = CK.lane2([], [DEC_X], d, out, deadline_s=10)  # budget: fixture
    assert r["status"] == "empty" and r["rows"] == [] and r["tree_clean"], r
    with open(os.path.join(d, "a.py"), encoding="utf-8") as fh:
        assert fh.read() == "X = 1\nY = 5\n"


def t_clean_baseline_and_build_error_rules():
    d = _make_tree()
    p1 = _make_patch(1, 2, "X")
    p2 = _make_patch(5, 6, "Y")
    out = os.path.join(tempfile.mkdtemp(prefix="ck_out_"), "lane2.jsonl")

    # Caught vs not_caught.
    r = CK.lane2([{"id": "f1", "patch": p1}, {"id": "f2", "patch": p2}], [DEC_X], d, out, deadline_s=10)  # budget: fixture
    assert [row["verdict"] for row in r["rows"]] == ["caught", "not_caught"], r
    with open(out, encoding="utf-8") as fh:
        disk_rows = [json.loads(ln) for ln in fh if ln.strip()]
    assert len(disk_rows) == 2

    # Decider red on clean tree catches nothing -> could_not_look.
    r_red = CK.lane2([{"id": "f1", "patch": p1}], [{"id": "bad_base", "command": "exit 1"}], d, out, deadline_s=10)  # budget: fixture
    assert r_red["rows"][0]["verdict"] == "could_not_look", r_red

    # Build error under fault is NOT a catch -> could_not_look.
    build_err_dec = {
        "id": "build_dec",
        "command": "grep -q 'X = 1' a.py || (echo 'error CS0103: missing symbol' >&2; exit 1)",
    }
    r_be = CK.lane2([{"id": "f1", "patch": p1}], [build_err_dec], d, out, deadline_s=10)  # budget: fixture
    assert r_be["rows"][0]["verdict"] == "could_not_look" and "build error" in r_be["rows"][0]["why"].lower(), r_be


def t_tree_restored_after_every_fault():
    d = _make_tree()
    p_ok = _make_patch(1, 2, "X")
    p_bad = _make_patch(77, 78, "X")
    out = os.path.join(tempfile.mkdtemp(prefix="ck_out_"), "lane2.jsonl")

    # Non-applying fault -> could_not_look, tree clean.
    r_bad = CK.lane2([{"id": "f_bad", "patch": p_bad}], [DEC_X], d, out, deadline_s=10)  # budget: fixture
    assert r_bad["rows"][0]["verdict"] == "could_not_look" and r_bad["tree_clean"], r_bad

    # Hung decider -> could_not_look, child killed promptly, tree restored byte-for-byte.
    r_hung = CK.lane2(
        [{"id": "f_hung", "patch": p_ok}],
        [{"id": "d_hung", "command": "grep -q 'X = 1' a.py || sleep 30"}],
        d,
        out,
        deadline_s=2,  # budget: fixture
    )
    assert r_hung["rows"][0]["verdict"] == "could_not_look" and "hung" in r_hung["rows"][0]["why"].lower(), r_hung
    assert r_hung["tree_clean"], r_hung
    with open(os.path.join(d, "a.py"), encoding="utf-8") as fh:
        assert fh.read() == "X = 1\nY = 5\n", "fault left in tree after hang"

    # Summary skeleton leaves blank Hole and Class lines.
    sdir = tempfile.mkdtemp(prefix="ck_sum_")
    sp = CK.write_cycle_summary(sdir, r_hung["rows"])
    txt = open(sp, encoding="utf-8").read()
    assert "  Hole:\n" in txt and "  Class:\n" in txt, txt


def t_undecodable_decider_output_is_a_row_not_a_crash():
    d = _make_tree()
    p1 = _make_patch(1, 2, "X")
    out = os.path.join(tempfile.mkdtemp(prefix="ck_out_"), "lane2.jsonl")
    # Prints a non-UTF-8 byte; exits 1 only under the fault, 0 on the clean tree.
    dec = {"id": "d_bytes", "command": "grep -q 'X = 1' a.py || { printf '\\377\\376'; exit 1; }; printf '\\377'"}
    r = CK.lane2([{"id": "f1", "patch": p1}, {"id": "f2", "patch": p1}], [dec], d, out, deadline_s=10)  # budget: fixture
    assert [row["fault"] for row in r["rows"]] == ["f1", "f2"], r
    assert all(row["verdict"] in ("caught", "could_not_look") for row in r["rows"]), r
    assert r["tree_clean"], r


def t_sigterm_during_plant_restores_tree():
    d = _make_tree()
    p1 = _make_patch(1, 2, "X")
    root = tempfile.mkdtemp(prefix="ck_sig_")
    out = os.path.join(root, "lane2.jsonl")
    started = os.path.join(root, "started")
    # Green on the clean tree; under the fault it signals it has started, then sleeps.
    cmd = "grep -q 'X = 1' a.py || { touch %s; sleep 20; }" % started
    manifest = os.path.join(root, "m.json")
    with open(manifest, "w", encoding="utf-8") as fh:
        json.dump({"faults": [{"id": "f1", "patch": p1}], "deciders": [{"id": "d1", "command": cmd}]}, fh)
    proc = subprocess.Popen([PY, "-B", os.path.join(HERE, "cycle_kit.py"), "lane2", "--manifest", manifest,
                             "--root", d, "--out", out, "--deadline", "60"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    try:
        for _ in range(200):  # budget: fixture
            if os.path.exists(started) or proc.poll() is not None:
                break
            time.sleep(0.1)
        assert os.path.exists(started), "decider never ran under the fault: %s" % (proc.poll(),)
        proc.send_signal(signal.SIGTERM)
        proc.communicate(timeout=30)  # budget: fixture
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.communicate()
    st = subprocess.run(["git", "-C", d, "status", "--porcelain"], capture_output=True, text=True, timeout=30)  # budget: fixture
    assert st.stdout.strip() == "", "tree dirty after SIGTERM: %r" % st.stdout
    with open(os.path.join(d, "a.py"), encoding="utf-8") as fh:
        assert fh.read() == "X = 1\nY = 5\n", "fault left in tree after SIGTERM"


def t_leftover_plant_record_stops_lane2():
    d = _make_tree()
    p1 = _make_patch(1, 2, "X")
    PR = CK.PR
    with open(PR.path(d), "w", encoding="utf-8") as fh:  # an unreadable record: whether a fault is planted is unknown
        fh.write("not json")
    assert PR.check(d)["state"] in PR.STOPS, PR.check(d)
    out = os.path.join(tempfile.mkdtemp(prefix="ck_out_"), "lane2.jsonl")
    r = CK.lane2([{"id": "f1", "patch": p1}], [DEC_X], d, out, deadline_s=10)  # budget: fixture
    assert [row["verdict"] for row in r["rows"]] == ["could_not_look"], r


def main():
    tests = [
        t_the_kit_writes_no_fault,
        t_clean_baseline_and_build_error_rules,
        t_tree_restored_after_every_fault,
        t_undecodable_decider_output_is_a_row_not_a_crash,
        t_sigterm_during_plant_restores_tree,
        t_leftover_plant_record_stops_lane2,
    ]
    for fn in tests:
        fn()
        print("PASS %s" % fn.__name__)
    print("PASS %d/%d" % (len(tests), len(tests)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
