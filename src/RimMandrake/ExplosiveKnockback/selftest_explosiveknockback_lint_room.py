#!/usr/bin/env python3
"""T_LINT runs in a room that holds only what a judge's room holds (bar every_harmful_blast_throws).

    python3 src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_lint_room.py

A judge's room is built from the mod's own folder and each check's `file` and `reads` (judge_beside.build_room,
_scope_read_paths); a declared folder brings every tracked file under it (git ls-tree). When the check needs a repo
file that its row does not declare, the judge cannot run it and the bar goes unjudged (blind_round look of 2026-12-06 on
414bf4f26de7: "ModuleNotFoundError: No module named 'lint_mod_defs'", and with that stubbed "0 in KineticArms (want >=
1): the lint cannot see what it checks"). This test copies only those files into an empty room and runs the row's
command there.

  room_runs_the_check  the command exits 0 in the room with "explosiveknockback data:" and 0 ERROR, as on the full tree.
                       A missing declared read shows as the module or file the lint could not open.
  plant_fire_full      Flame's force set to 1.0 in the room's damage-def patch: the lint exits 1 with
                       "ERROR ek-pins: DamageDef Flame force is 1.0" (fire throws at half).
  plant_emp_throws     EMP's force set to 1.0: the lint exits 1 with "ERROR ek-pins: DamageDef EMP force is 1.0"
                       (a harmless burst throws nothing).

Exit 0 PASS; 1 FAIL (the room is missing a file the check reads, or a plant is not caught); 2 COULD NOT LOOK (the check
is not green on the full tree, so the room cannot be blamed, or the table or git cannot be read).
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
TABLE = os.path.join(REPO, "design", "concepts", "ExplosiveKnockback", "version", "test_table.json")
MOD_DIR = "src/RimMandrake/ExplosiveKnockback"
PATCH = MOD_DIR + "/Patches/RM_Knockback_DamageDefs.xml"
TEST_ID = "T_LINT"
OK_LINE = "explosiveknockback data:"
TIMEOUT_S = 600
EXT = '<li Class="RimMandrake.ExplosiveKnockback.RM_KnockbackExtension">'
# plant id -> (damage def, the force it is given, the line that must name it)
PLANTS = {
    "plant_fire_full": ("Flame", "1.0", "ERROR ek-pins: DamageDef Flame force is 1.0"),
    "plant_emp_throws": ("EMP", "1.0", "ERROR ek-pins: DamageDef EMP force is 1.0"),
}


def declared(spec):
    out = {MOD_DIR}          # build_room always copies the mod's own folder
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


def green(rc, text):
    return rc == 0 and OK_LINE in text and not re.search(r"^ERROR ", text, re.M)


def missing_in(text):
    """The modules and paths the lint could not open, as the output names them."""
    found = re.findall(r"No module named '([^']+)'", text)
    found += re.findall(r"No such file or directory: '([^']+)'", text)
    found += re.findall(r"ERROR [\w-]+: .*(?:does not exist|cannot see what it checks).*", text)
    return found


def plant(room, dd, force):
    """Set the force of the patch operation on DamageDef `dd` in the room's copy. -> True when planted."""
    p = os.path.join(room, PATCH)
    with open(p, encoding="utf-8") as f:
        txt = f.read()
    pat = re.compile(r'(DamageDef\[defName="%s"\]</xpath>\s*<value>\s*%s<force>)[^<]*(</force>)' % (re.escape(dd), re.escape(EXT)))
    new, n = pat.subn(r"\g<1>%s\g<2>" % force, txt, count=1)
    if n != 1:
        return False
    with open(p, "w", encoding="utf-8") as f:
        f.write(new)
    return True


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
    room = tempfile.mkdtemp(prefix="ek_lint_room_")
    try:
        for rel in rels:
            dst = os.path.join(room, rel)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.join(REPO, rel), dst)
        with open(os.path.join(room, PATCH), encoding="utf-8") as f:
            shipped = f.read()
        rc, text = run(command, room)
        if not green(rc, text):
            full_rc, full_text = run(command, REPO)
            if not green(full_rc, full_text):
                print("COULD NOT LOOK: %s is not green on the full tree (rc %d): %s" % (TEST_ID, full_rc, full_text[-400:]))
                return 2
            named = sorted({p.replace(room, "<room>") for p in missing_in(text)})
            print("FAIL room_runs_the_check: %s is green on the full tree but rc %d in a room of its %d declared files; "
                  "it could not open or see %s. Last output: %s"
                  % (TEST_ID, rc, len(rels), named or "UNMEASURED", text[-600:].replace(room, "<room>")))
            return 1
        print("PASS room_runs_the_check: %d room files; %s" % (len(rels), [l for l in text.splitlines() if OK_LINE in l][0]))
        failed = 0
        for pid, (dd, force, want) in PLANTS.items():
            with open(os.path.join(room, PATCH), "w", encoding="utf-8") as f:
                f.write(shipped)
            if not plant(room, dd, force):
                print("FAIL %s: could not plant %s force %s (the patch operation's shape changed)" % (pid, dd, force))
                failed += 1
                continue
            prc, ptext = run(command, room)
            if prc == 1 and want in ptext:
                print("PASS %s: rc 1, %s" % (pid, want))
            else:
                print("FAIL %s: %s force %s in the room gave rc %d without %r: %s"
                      % (pid, dd, force, prc, want, ptext[-400:].replace(room, "<room>")))
                failed += 1
        print("explosive knockback lint room: %s (%d/%d plants caught)"
              % ("PASS" if not failed else "FAIL", len(PLANTS) - failed, len(PLANTS)))
        return 1 if failed else 0
    finally:
        shutil.rmtree(room, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
