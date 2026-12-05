#!/usr/bin/env python3
"""Experiment A (adversary.md): replay each real Ignition commit that changed shipped code or a scene, from the first
live run (2026-12-02 8:00 PM PST) on, through the real change relation (src/RimMandrake/rimflow/rerun_relation.py).
The present test table is held on both sides, so only the commit's own diff decides which in-game checks are touched.

  python3 exp_a_relation_replay.py <repo root>          prints one line per commit: checks touched of 17
Reads git and the repo only. No game."""
import os
import subprocess
import sys

ROOT = os.path.abspath(sys.argv[1])
sys.path.insert(0, os.path.join(ROOT, "src/RimMandrake/rimflow"))
import maturation as M          # noqa: E402
import rerun_relation as RR     # noqa: E402

SHIPPED = ["src/RimMandrake/Ignition/Source/Game", "src/RimMandrake/Ignition/Source/Kernel",
           "src/RimMandrake/Ignition/Defs"]
SCENES = ["src/RimMandrake/Ignition/scenes"]


def git(*a):
    return subprocess.run(["git", "-C", ROOT] + list(a), capture_output=True, text=True, check=True).stdout


def main():
    tt, err = M.read_json(ROOT, "Ignition", "version/test_table.json")
    if tt is None:
        print("COULD NOT LOOK: test_table.json: %s" % err)
        return 2
    tests = dict(M.ingame_tests(tt))
    commits = git("log", "--since=2026-12-02 20:00 -0800", "--until=2026-12-05 00:00 -0800", "--reverse",
                  "--pretty=%H", "--", *(SHIPPED + SCENES)).split()
    out = []
    for c in commits:
        par = git("rev-parse", c + "~1").strip()
        shipped = git("diff", "--name-only", par, c, "--", *SHIPPED).split()
        RR.forget()
        res = RR.relate(ROOT, "Ignition", tests, {t: {"mod_sha": par} for t in tests}, new=c, old_tests={par: tests})
        row = {"commit": c[:11], "at": git("show", "-s", "--format=%ad", "--date=format-local:%m-%d %H:%M", c).strip(),
               "kind": "mod" if shipped else "scene", "touched": len(res["touched"]),
               "unreadable": len(res["unreadable"]), "untouched": len(res["untouched"]),
               "names": res["touched"] if len(res["touched"]) < len(tests) else "ALL", "shipped_files": len(shipped)}
        out.append(row)
        print("%s %s %-5s touched %2d of %d %s" % (row["commit"], row["at"], row["kind"], row["touched"], len(tests),
                                                  "" if row["names"] == "ALL" else row["names"]))
    mod = sorted(r["touched"] for r in out if r["kind"] == "mod")
    print("mod commits: %d; median touched %d; touched 13 or more: %d; touched 4 or fewer: %d" % (
        len(mod), mod[len(mod) // 2], sum(1 for x in mod if x >= 13), sum(1 for x in mod if x <= 4)))
    print("scene commits: %d; touched any check: %d" % (
        sum(1 for r in out if r["kind"] == "scene"), sum(1 for r in out if r["kind"] == "scene" and r["touched"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
