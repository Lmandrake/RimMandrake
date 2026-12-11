#!/usr/bin/env python3
"""selftest_certificate_reads_head_in_runner.py: in a runner clone, the certificate reads a test's build as HEAD holds
it, not as the verified-pointer overlay lays the pipeline code on disk.

The instance (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_SIX, 2026-12-11 2:33 AM PST): WreckedMachines'
T_SALVAGE_RULE and T_REPAIR_STATE_WALK read src/RimMandrake/Utils/rmpaths.py. The dispatch clone (a runner clone) held
rmpaths.py at the pointer's older bytes, so the tick read builds 78d88305 and 55dc0beb, while the zero-token rerun (a
pool clone at HEAD) stamped 119b1094 and 9ff0c246. The rerun found every stamp fresh, published nothing, and the step
never reruns the same build: the mod sat refused, and a repair run was filed six times.

Cases, each on a git repo in a temp folder:
  runner-reads-head-bytes-of-a-laid-file   a test that names a laid pipeline file reads the same build in a runner clone
                                           as in a plain clone at HEAD.
  runner-reads-head-in-a-declared-folder   a test that declares a folder holding a laid file, and a file that HEAD holds
                                           and the pointer lacks (absent on disk), reads the plain clone's build.
  as-run-hashes-the-bytes-on-disk          test_build(as_run=True) (what run_offline stamps) hashes the bytes the run uses,
                                           so a runner clone never stamps HEAD's build for a run on the pointer's code.
  a-hand-edit-is-not-laid                  a file whose bytes match no overlay entry is hashed as it is on disk.
  certify-in-the-runner-passes-the-heads-stamp  certify() in the runner clone passes ran_on_this_build for a stamp made
                                           at HEAD (the refusal of the instance).

    python3 src/RimMandrake/rimflow/selftest_certificate_reads_head_in_runner.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import judge_certificate as JC     # noqa: E402

FAILS = []
UT = "src/RimMandrake/Utils"
MOD = "src/RimMandrake/Fix"


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def git(d, *a):
    r = subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr))
    return r.stdout.strip()


def put(d, rel, text):
    p = os.path.join(d, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def blob(text):
    import hashlib
    data = text.encode()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


OLD, NEW = "ROOT = 'old'\n", "ROOT = 'new'\n"


def fixture():
    """-> (repo, pointer): a repo whose pointer commit holds helper.py OLD and whose HEAD holds helper.py NEW and a new
    helper2.py; the working tree at HEAD (a plain clone)."""
    d = tempfile.mkdtemp(prefix="cert_runner_")
    git(d, "init", "-q", "-b", "main")
    git(d, "config", "user.email", "t@example.invalid")
    git(d, "config", "user.name", "t")
    put(d, UT + "/helper.py", OLD)
    put(d, UT + "/other.py", "X = 1\n")
    put(d, MOD + "/selftest_fix.py", "import helper\n")
    put(d, MOD + "/Defs/a.xml", "<Defs/>")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "pointer")
    pointer = git(d, "rev-parse", "HEAD")
    put(d, UT + "/helper.py", NEW)
    put(d, UT + "/helper2.py", "Y = 2\n")
    git(d, "add", "-A")
    git(d, "commit", "-q", "-m", "head")
    return d, pointer


def make_runner(d, pointer):
    """Lay the pointer's helper.py over the clone (helper2.py absent at the pointer: removed) and write the overlay
    record as verified_pointer writes it."""
    put(d, UT + "/helper.py", OLD)
    os.remove(os.path.join(d, UT, "helper2.py"))
    git(d, "config", "rm.runsVerified", "true")
    gitdir = git(d, "rev-parse", "--absolute-git-dir")
    with open(os.path.join(gitdir, "rm-verified-overlay.json"), "w", encoding="utf-8") as f:
        json.dump({"pointer": pointer, "paths": {UT + "/helper.py": {"p": blob(OLD), "mode": "100644"},
                                                 UT + "/helper2.py": {"p": None}}}, f)


# the helper decides the fixture's result, and each row says so: an unstated Utils read is no input of a mod check's stamp
# (judge_certificate.unstated_helper; tests earn their place, part 4)
FILE_ROW = {"file": MOD + "/selftest_fix.py", "reads": [UT + "/helper.py", MOD + "/Defs"],
            "reads_decide": {UT + "/helper.py": "ROOT, the value the check compares"},
            "command": "python3 %s/selftest_fix.py" % MOD, "kind": "offline"}
DIR_ROW = {"file": MOD + "/selftest_fix.py", "reads": [UT, MOD + "/Defs"],
           "reads_decide": {UT: "every helper the check imports"},
           "command": "python3 %s/selftest_fix.py --dir" % MOD, "kind": "offline"}


def main():
    d, pointer = fixture()
    try:
        plain_file, plain_dir = JC.test_build(d, FILE_ROW), JC.test_build(d, DIR_ROW)
        helper = UT + "/helper.py"
        hand_edit = "ROOT = 'hand'\n"
        put(d, helper, hand_edit)
        plain_hand = JC.test_build(d, FILE_ROW)
        put(d, helper, OLD)
        os.remove(os.path.join(d, UT, "helper2.py"))
        disk_file, disk_dir = JC.test_build(d, FILE_ROW), JC.test_build(d, DIR_ROW)
        put(d, UT + "/helper2.py", "Y = 2\n")
        make_runner(d, pointer)
        JC._RUNNER.clear()      # the same folder became a runner inside this process (a real clone is one or the other)
        ok(JC.test_build(d, FILE_ROW) == plain_file,
           "runner-reads-head-bytes-of-a-laid-file: a laid pipeline file reads as HEAD holds it")
        ok(JC.test_build(d, DIR_ROW) == plain_dir,
           "runner-reads-head-in-a-declared-folder: a declared folder reads HEAD's laid and pointer-absent files")
        ok(JC.test_build(d, FILE_ROW, as_run=True) == disk_file != plain_file,
           "as-run-hashes-the-bytes-on-disk: the run's stamp hashes the pointer's bytes it runs on")
        ok(JC.test_build(d, DIR_ROW, as_run=True) == disk_dir != plain_dir,
           "as-run-hashes-the-bytes-on-disk: a declared folder as run hashes the bytes on disk")

        # the certificate's own reading in the runner passes a stamp made at HEAD
        row = dict(FILE_ROW, runs_today={"ran": True, "rc": 0, "result": "PASS", "build": plain_file,
                                         "command": FILE_ROW["command"]})
        p = os.path.join(d, "design", "concepts", "Fix", "version", "test_table.json")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump({"tests": {"T_A": row}, "bars": [{"id": "B1", "proves_at": "2", "offline_decides": ["T_A"],
                                                       "decides": ["T_A"]}]}, f)
        cv = JC.certify(d, "Fix")
        stamp = [r for r in cv.get("rows") or [] if r.get("clause") == "ran_on_this_build"]
        ok(bool(stamp) and all(r.get("status") == "PASS" for r in stamp),
           "certify-in-the-runner-passes-the-heads-stamp: ran_on_this_build PASS (%s)"
           % [(r.get("status"), r.get("observed")) for r in stamp])

        # a hand edit: the bytes match no overlay entry, so they are hashed as they are
        put(d, helper, hand_edit)
        ok(JC.test_build(d, FILE_ROW) == plain_hand != plain_file,
           "a-hand-edit-is-not-laid: the runner reads the same edited bytes as the plain checkout")
    finally:
        shutil.rmtree(d)
    print("selftest_certificate_reads_head_in_runner: %s" % ("FAIL (%d)" % len(FAILS) if FAILS else "PASS"))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
