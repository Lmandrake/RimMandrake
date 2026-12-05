#!/usr/bin/env python3
"""Gimme Some Slack's in-game checks declare the C# members they exercise, not whole files (version/exercises.json).

Item RIMMANDRAKE_NARROW_SLACK_CHECKS_TO_CSHARP_MEMBERS_TOOLTIP_RERUNS_ALL. Three readings, each on a commit planted on
HEAD with a temporary index (no ref moves, no work-tree change):

- narrowed: `narrow_exercises.py --check` reads 0: no whole shipped .cs path, no unlisted in-game check, nothing a
  narrowing now would change.
- tooltip_leaves_switch_light: a tooltip-only edit of the settings window (GimmeSomeSlackMod.cs) leaves sc_switch_light
  untouched. Red on the planted fault: the same check with GimmeSomeSlackMod.cs declared whole reads touched (the
  declarations before this item read touched too: design/specs/2026-11-21-rerun-only-related/evidence/
  gss_030_plant_reach.out.json, plant_settings_tooltip).
- lamp_change_touches_switch_light: a change of the lamp's colour rule (Core/SwitchLight.cs, SwitchLight.Of) still
  touches sc_switch_light: the narrowing does not blind the check to what it exercises.

    python3 src/RimMandrake/GimmeSomeSlack/selftest_gss_exercises_narrowed.py
"""
import os
import subprocess
import sys
import tempfile

REPO = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
sys.path.insert(0, os.path.join(REPO, "design", "concepts", "GimmeSomeSlack", "version"))
import rerun_relation as RR  # noqa: E402
import maturation as M  # noqa: E402
import narrow_exercises as NE  # noqa: E402

MOD = "GimmeSomeSlack"
S = "src/RimMandrake/GimmeSomeSlack/Source/"
CHECK = "sc_switch_light"
TOOLTIP = (S + "GimmeSomeSlackMod.cs", "keeps its corner entry either way.", "keeps its corner entry in either case.")
LAMP = (S + "Core/SwitchLight.cs", "return closed ? SwitchLamp.Green : SwitchLamp.Red;",
        "return closed ? SwitchLamp.Red : SwitchLamp.Green;")


def git(*a, env=None, inp=None):
    return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True, check=True, env=env,
                          input=inp).stdout.strip()


def plant(head, path, old, new):
    """A commit whose tree is HEAD's with one replacement in `path`; HEAD as parent; no ref moves."""
    text = git("show", "%s:%s" % (head, path))
    if old not in text:
        raise SystemExit("COULD NOT LOOK: plant anchor missing in %s: %r" % (path, old))
    blob = git("hash-object", "-w", "--stdin", inp=text.replace(old, new, 1))
    fd, idx = tempfile.mkstemp(prefix="gss_plant_idx_")
    os.close(fd)
    os.remove(idx)
    env = dict(os.environ, GIT_INDEX_FILE=idx)
    try:
        git("read-tree", head, env=env)
        git("update-index", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = git("write-tree", env=env)
    finally:
        if os.path.exists(idx):
            os.remove(idx)
    return git("commit-tree", tree, "-p", head, "-m", "planted: %s" % path)


def state(spec, head, new, decl=None):
    RR.forget()
    rel = RR.Relation(REPO, MOD, {CHECK: spec}, new=new)
    if decl is not None:
        rel.declare(decl)
    return rel.touches(CHECK, head)


def main():
    fails = []

    def ok(name, cond, detail):
        print("%s  %s: %s" % ("PASS" if cond else "FAIL", name, detail))
        if not cond:
            fails.append(name)

    rc = NE.main(["--check"])
    ok("narrowed", rc == 0, "narrow_exercises.py --check exit %d" % rc)

    tt, err = M.read_json(REPO, MOD, "version/test_table.json")
    if tt is None:
        print("COULD NOT LOOK: test_table.json: %s" % err)
        return 2
    spec = dict(M.ingame_tests(tt)).get(CHECK)
    if spec is None:
        print("COULD NOT LOOK: %s is not an in-game check of the table" % CHECK)
        return 2
    head = git("rev-parse", "HEAD")

    tip = plant(head, *TOOLTIP)
    st, why, _ = state(spec, head, tip)
    ok("tooltip_leaves_switch_light", st == "untouched", "%s (%s)" % (st, why[:200]))
    checks, left_out, off = RR.read_declarations(os.path.join(REPO, RR.DECLARATIONS % MOD))
    whole = dict(checks, **{CHECK: [RR._clean(p) if RR._clean(p) == TOOLTIP[0] else p for p in checks.get(CHECK, [])]})
    st, why, _ = state(spec, head, tip, (whole, left_out, off))
    ok("tooltip_leaves_switch_light (planted fault: the settings file declared whole reads touched)", st == "touched",
       "%s (%s)" % (st, why[:200]))

    lamp = plant(head, *LAMP)
    st, why, _ = state(spec, head, lamp)
    ok("lamp_change_touches_switch_light", st == "touched", "%s (%s)" % (st, why[:200]))

    print("%d of 4 readings fail" % len(fails) if fails else "all 4 readings pass")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
