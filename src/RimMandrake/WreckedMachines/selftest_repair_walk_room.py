#!/usr/bin/env python3
"""T_REPAIR_STATE_WALK runs in a room that holds only what its test-table row declares (bar inv_grade_changed_signal).

    python3 src/RimMandrake/WreckedMachines/selftest_repair_walk_room.py

A judge's room is built from each check's `file` and `reads` (judge_beside._scope_read_paths); a declared folder brings
every tracked file under it (git ls-tree). When the check needs a repo file that its row does not declare, the judge
cannot run it and the bar goes unjudged (blind_round look of 2026-12-06: the self-test stage could not rsync
src/Directory.Build.targets and src/Directory.Build.props, "COULD NOT LOOK (the self-test build failed, rc 23)").
This test copies only the declared files of T_REPAIR_STATE_WALK into an empty room and runs the row's command there.

  room_runs_the_check  the command reaches "T_REPAIR_STATE_WALK: PASS" in the room, as it does on the full tree. A
                       missing declared read shows as the file the check or its build could not open.

Exit 0 PASS; 1 FAIL (the room is missing a file the check reads); 2 COULD NOT LOOK (the check is not green on the full
tree, so the room cannot be blamed, or the table or git cannot be read).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TABLE = os.path.join(REPO, "design", "concepts", "WreckedMachines", "version", "test_table.json")
TEST_ID = "T_REPAIR_STATE_WALK"
OK_LINE = "T_REPAIR_STATE_WALK: PASS"
TIMEOUT_S = 1800


def declared(spec):
    out = set()
    for p in list(spec.get("reads") or ()) + [spec.get("file")]:
        if isinstance(p, str) and p:
            out.add(p.split("::", 1)[0].strip().lstrip("./"))
    return sorted(out)


def tracked(rel):
    """-> the tracked files at or under rel, as the room builder's git ls-tree takes them."""
    r = subprocess.run(["git", "-C", REPO, "ls-files", "-z", "--", rel], capture_output=True, text=True, timeout=60)
    if r.returncode != 0:
        raise OSError("git ls-files %s: %s" % (rel, r.stderr.strip()))
    return [p for p in r.stdout.split("\0") if p]


def run(command, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
    return r.returncode, r.stdout + r.stderr


def missing_in(text):
    """The paths the check or its staging could not open, as the output names them."""
    found = re.findall(r"No such file or directory: '([^']+)'", text)
    found += re.findall(r'link_stat "([^"]+)" failed', text)
    found += re.findall(r"error CS2001: Source file '([^']+)' could not be found", text)
    return found


def main():
    try:
        with open(TABLE, encoding="utf-8") as f:
            spec = json.load(f)["tests"][TEST_ID]
        command = spec["command"]
        rels, absent = [], []
        for d in declared(spec):
            got = tracked(d)
            (rels.extend(got) if got else absent.append(d))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as e:
        print("COULD NOT LOOK: %s row of %s: %r" % (TEST_ID, os.path.relpath(TABLE, REPO), e))
        return 2
    if absent:
        print("FAIL room_runs_the_check: the row declares paths the tree does not track: %s" % absent)
        return 1
    rels = sorted(set(rels))
    # the harness helpers (src/RimMandrake/Utils/*.py) are no declared read of a mod check (5d712269e1); the check's
    # own sys.path line reaches them, so the room carries them as the judge's harness does
    helpers = [h for h in tracked("src/RimMandrake/Utils") if h.count("/") == 3 and h.endswith(".py")]
    rels = sorted(set(rels) | set(helpers))
    room = tempfile.mkdtemp(prefix="repair_walk_room_")
    try:
        for rel in rels:
            dst = os.path.join(room, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(REPO, rel), dst)
        rc, text = run(command, room)
        if rc == 0 and OK_LINE in text:
            print("PASS room_runs_the_check: %d declared files; %s" % (len(rels), OK_LINE))
            return 0
        full_rc, full_text = run(command, REPO)
        if full_rc != 0 or OK_LINE not in full_text:
            print("COULD NOT LOOK: %s is not green on the full tree (rc %d): %s" % (TEST_ID, full_rc, full_text[-400:]))
            return 2
        named = sorted({p.replace(room, "<room>") for p in missing_in(text)})
        print("FAIL room_runs_the_check: %s is green on the full tree but rc %d in a room of its %d declared files; "
              "it could not open %s. Last output: %s" % (TEST_ID, rc, len(rels), named or "UNMEASURED", text[-600:].replace(room, "<room>")))
        return 1
    finally:
        shutil.rmtree(room, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
