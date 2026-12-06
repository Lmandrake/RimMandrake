#!/usr/bin/env python3
"""How many checks one typical fix of WreckedMachines sends back, read by the real change relation
(src/RimMandrake/rimflow/rerun_relation.py) with the mod's test table as it is on disk.

  python3 replay_wreckedmachines.py <repo root> [--table <test_table.json>] [--out <reading.json>]

Two kinds of fix:
  - real: each commit of 2026-11-27 that changed the mod's shipped files (Source/*.cs outside SelfTest and tests,
    Defs, Patches), replayed against its parent;
  - planted: a one-statement change inside one member of each hub file, written as a dangling commit on HEAD
    (git hash-object and commit-tree with a temporary index: no branch, no working tree and no ref is touched).
The same table is held on both sides, so only the fix's own diff decides. Reads git and the repo only; no game, no model.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile

MOD = "WreckedMachines"
MODDIR = "src/RimMandrake/WreckedMachines"
SHIPPED = [MODDIR + "/Source", MODDIR + "/Defs", MODDIR + "/Patches"]

# (label, path, a line of the member to change, the member's name): one member of each file that most scenes reach
PLANTED = [
    ("repair record (kernel)", MODDIR + "/Source/Kernel/RM_WreckedMachinesRepair.cs", "Work"),
    ("ratios (kernel)", MODDIR + "/Source/Kernel/RM_WreckedMachinesKernel.cs", None),
    ("repair comp", MODDIR + "/Source/RM_MachineRepair.cs", None),
    ("repair jobs", MODDIR + "/Source/RM_RepairJobs.cs", None),
    ("study comp", MODDIR + "/Source/RM_MachineStudy.cs", None),
    ("line def", MODDIR + "/Source/RM_MachineLineDef.cs", None),
    ("settings and patcher", MODDIR + "/Source/WreckedMachinesMod.cs", None),
    ("process lists", MODDIR + "/Source/RM_ProcessLists.cs", None),
    ("ladder and thought worker", MODDIR + "/Source/WreckedMachinesLadder.cs", None),
    ("salvage rule", MODDIR + "/Source/WreckedMachinesSalvage.cs", None),
    ("proof type", MODDIR + "/Source/RM_WreckedMachinesProof.cs", None),
    ("one def file", MODDIR + "/Defs/MachineLines", None),
]


def git(root, *a, env=None, inp=None):
    r = subprocess.run(["git", "-C", root] + list(a), capture_output=True, text=True, env=env, input=inp)
    if r.returncode != 0:
        raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr.strip()))
    return r.stdout


def plant(root, path, base):
    """-> (sha, what) of a dangling commit on `base` whose only change is one statement (int plantedFix = 1;) inside the first method body
    of `path` (a .cs file), or a comment in the first def of an .xml file (a folder: its first .xml file)."""
    if not path.endswith((".cs", ".xml")):
        files = sorted(f for f in git(root, "ls-tree", "-r", "--name-only", base, path).split() if f.endswith(".xml"))
        path = files[0]
    text = git(root, "show", "%s:%s" % (base, path))
    lines = text.split("\n")
    what = None
    if path.endswith(".cs"):
        sig = re.compile(r"^\s+(public|private|internal|protected|static|override)[^;=]*\([^;]*\)\s*$")
        for i, ln in enumerate(lines):
            if sig.match(ln) and i + 1 < len(lines) and lines[i + 1].strip() == "{":
                name = re.search(r"(\w+)\s*\(", ln).group(1)
                lines.insert(i + 2, lines[i + 1].replace("{", "    ") + "int plantedFix = 1;")
                what = "%s: member %s" % (path, name)
                break
    else:
        for i, ln in enumerate(lines):
            if "<defName>" in ln:
                lines.insert(i + 1, "    <!-- planted fix -->")
                what = "%s: def %s" % (path, re.sub(r"\s*</?defName>\s*", "", ln))
                break
    if what is None:
        return None, "no member found in %s" % path
    blob = git(root, "hash-object", "-w", "--stdin", inp="\n".join(lines)).strip()
    with tempfile.TemporaryDirectory() as d:
        env = dict(os.environ, GIT_INDEX_FILE=os.path.join(d, "index"))
        git(root, "read-tree", base, env=env)
        git(root, "update-index", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = git(root, "write-tree", env=env).strip()
    sha = git(root, "commit-tree", tree, "-p", base, "-m", "planted fix (replay_wreckedmachines.py)").strip()
    return sha, what


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("--table", help="a test_table.json to hold on both sides (default: the mod's, on disk)")
    ap.add_argument("--out")
    a = ap.parse_args()
    root = os.path.abspath(a.root)
    sys.path.insert(0, os.path.join(root, "src/RimMandrake/rimflow"))
    import maturation as M          # noqa: E402
    import rerun_relation as RR     # noqa: E402
    if a.table:
        tt = json.load(open(a.table))
    else:
        tt, err = M.read_json(root, MOD, "version/test_table.json")
        if tt is None:
            print("COULD NOT LOOK: test_table.json: %s" % err)
            return 2
    every = {k: v for k, v in (tt.get("tests") or {}).items() if isinstance(v, dict) and v.get("kind") not in ("look",)
             and v.get("kind") != "exploration"}
    ingame = dict(M.ingame_tests(tt))
    base = git(root, "rev-parse", "HEAD").strip()
    fixes = []
    for c in git(root, "log", "--since=2026-11-26", "--reverse", "--pretty=%H", "--", *SHIPPED).split():
        files = [f for f in git(root, "diff", "--name-only", c + "~1", c, "--", *SHIPPED).split()
                 if "/SelfTest/" not in f and "/tests/" not in f and f.endswith((".cs", ".xml"))]
        if files:
            fixes.append(("real", c, git(root, "show", "-s", "--format=%h %s", c).strip()[:110], c + "~1"))
    for label, path, _ in PLANTED:
        sha, what = plant(root, path, base)
        if sha:
            fixes.append(("planted", sha, "%s (%s)" % (label, what), base))
        else:
            print("SKIP %s: %s" % (label, what))
    rows = []
    for kind, sha, what, parent in fixes:
        par = git(root, "rev-parse", parent).strip()
        out = {}
        for name, tests in (("all", every), ("ingame", ingame)):
            RR.forget()
            res = RR.relate(root, MOD, tests, {t: {"mod_sha": par} for t in tests}, new=sha,
                            old_tests={par: tests})
            out[name] = {"touched": len(res["touched"]) + len(res["unreadable"]), "of": len(tests),
                         "unreadable": len(res["unreadable"]),
                         "untouched_names": sorted(set(tests) - set(res["touched"]) - set(res["unreadable"]))}
        rows.append({"kind": kind, "sha": sha[:11], "what": what, **{k: v for k, v in out.items()}})
        print("%-7s %s  all %2d of %d  in-game %2d of %d  %s" % (kind, sha[:10], out["all"]["touched"], out["all"]["of"],
              out["ingame"]["touched"], out["ingame"]["of"], what))
    def med(xs):
        xs = sorted(xs)
        return xs[len(xs) // 2] if xs else None
    summary = {k: {"median_all": med([r["all"]["touched"] for r in rows if r["kind"] == k]),
                   "median_ingame": med([r["ingame"]["touched"] for r in rows if r["kind"] == k]),
                   "n": sum(1 for r in rows if r["kind"] == k)} for k in ("real", "planted")}
    print("summary: %s" % json.dumps(summary))
    if a.out:
        with open(a.out, "w") as f:
            json.dump({"base": base, "table": a.table or "on disk", "rows": rows, "summary": summary}, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
