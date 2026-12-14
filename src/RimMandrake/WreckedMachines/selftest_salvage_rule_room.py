#!/usr/bin/env python3
"""T_SALVAGE_RULE runs in a room that holds only what its test-table row declares (bar inv_one_salvage_rule).

    python3 src/RimMandrake/WreckedMachines/selftest_salvage_rule_room.py

A judge's room is built from each check's `file` and `reads` (judge_beside._scope_read_paths). When a check opens a
repo file that its row does not declare, the judge cannot run it and the bar goes unjudged (blind_round look of
2026-12-06: FileNotFoundError on _Shared/SettingsKit/SettingsKitCore.cs). This test copies only the declared files of
T_SALVAGE_RULE into an empty room and runs the row's command there.

  room_runs_the_check  the command reaches its verdict in the room and prints "salvage rule: OK", as it does on the full
                       tree. A missing declared read shows as the file the check could not open.

Exit 0 PASS; 1 FAIL (the room is missing a file the check reads); 2 COULD NOT LOOK (the check is not green on the full
tree, so the room cannot be blamed, or the table cannot be read).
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
TEST_ID = "T_SALVAGE_RULE"
OK_LINE = "salvage rule: OK"
TIMEOUT_S = 1800


def declared(spec):
    out = set()
    for p in list(spec.get("reads") or ()) + [spec.get("file")]:
        if isinstance(p, str) and p:
            out.add(p.split("::", 1)[0].strip().lstrip("./"))
    return sorted(out)


def run(command, cwd):
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1")
    r = subprocess.run(command, shell=True, cwd=cwd, capture_output=True, text=True, timeout=TIMEOUT_S, env=env)
    return r.returncode, r.stdout + r.stderr


def missing_in(text):
    """The paths the check could not open, as the output names them."""
    found = re.findall(r"No such file or directory: '([^']+)'", text)
    found += re.findall(r'link_stat "([^"]+)" failed', text)
    found += re.findall(r"cannot read (\[[^\]]*\])", text)
    return found


def main():
    try:
        with open(TABLE, encoding="utf-8") as f:
            spec = json.load(f)["tests"][TEST_ID]
        command = spec["command"]
    except (OSError, ValueError, KeyError) as e:
        print("COULD NOT LOOK: %s row of %s: %r" % (TEST_ID, os.path.relpath(TABLE, REPO), e))
        return 2
    rels = declared(spec)
    absent = [r for r in rels if not os.path.isfile(os.path.join(REPO, r))]
    if absent:
        print("FAIL room_runs_the_check: the row declares files the tree does not hold: %s" % absent)
        return 1
    # the harness helpers (src/RimMandrake/Utils/*.py) are no declared read of a mod check (5d712269e1); the check's
    # own sys.path line reaches them, so the room carries them as the judge's harness does
    udir = os.path.join("src", "RimMandrake", "Utils")
    rels = sorted(set(rels) | {os.path.join(udir, n) for n in os.listdir(os.path.join(REPO, udir)) if n.endswith(".py")})
    room = tempfile.mkdtemp(prefix="salvage_room_")
    try:
        for rel in rels:
            dst = os.path.join(room, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(REPO, rel), dst)
        rc, text = run(command, room)
        if rc == 0 and OK_LINE in text:
            print("PASS room_runs_the_check: %d declared files; %s" % (len(rels), [l for l in text.splitlines() if l.startswith(OK_LINE)][0]))
            return 0
        full_rc, full_text = run(command, REPO)
        if full_rc != 0 or OK_LINE not in full_text:
            print("COULD NOT LOOK: %s is not green on the full tree (rc %d): %s" % (TEST_ID, full_rc, full_text[-400:]))
            return 2
        named = [p.replace(room, "<room>") for p in missing_in(text)]
        print("FAIL room_runs_the_check: %s is green on the full tree but rc %d in a room of its %d declared files; "
              "it could not open %s. Last output: %s" % (TEST_ID, rc, len(rels), named or "UNMEASURED", text[-600:].replace(room, "<room>")))
        return 1
    finally:
        shutil.rmtree(room, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
