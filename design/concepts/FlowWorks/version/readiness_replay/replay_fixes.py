#!/usr/bin/env python3
"""What one typical FlowWorks fix sends back (readiness.md, row "Declarations and delta reruns").

Replays each real commit that changed FlowWorks' shipped code (Source outside SelfTest, Defs, Patches) through the real
change relation (src/RimMandrake/rimflow/rerun_relation.py). The present test table is held on both sides, so only the
commit's own diff decides which checks are touched. Form of the Ignition grill's experiment A
(design/specs/2026-12-05-in-game-acceptance-grill/experiments/exp_a_relation_replay.py).

  python3 replay_fixes.py <repo root> [--since 2026-11-24] [--limit N] [--out FILE]
prints one line per commit: in-game checks touched of N, offline checks touched of M; then the medians. Reads git and the
repo only. No game, no model."""
import argparse
import json
import os
import subprocess
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("root")
ap.add_argument("--since", default="2026-11-24")
ap.add_argument("--limit", type=int, default=0)
ap.add_argument("--out")
a = ap.parse_args()
ROOT = os.path.abspath(a.root)
sys.path.insert(0, os.path.join(ROOT, "src/RimMandrake/rimflow"))
import maturation as M          # noqa: E402
import rerun_relation as RR     # noqa: E402

MOD = "FlowWorks"
SHIPPED = ["src/RimMandrake/FlowWorks/Source", "src/RimMandrake/FlowWorks/Defs", "src/RimMandrake/FlowWorks/Patches",
           ":!src/RimMandrake/FlowWorks/Source/SelfTest", ":!src/RimMandrake/FlowWorks/Source/Replay"]


def git(*x):
    return subprocess.run(["git", "-C", ROOT] + list(x), capture_output=True, text=True, check=True).stdout


def median(xs):
    xs = sorted(xs)
    return xs[len(xs) // 2] if xs else None


def main():
    tt, err = M.read_json(ROOT, MOD, "version/test_table.json")
    if tt is None:
        print("COULD NOT LOOK: test_table.json: %s" % err)
        return 2
    tests = dict(tt["tests"])
    ingame = set(dict(M.ingame_tests(tt)))
    commits = git("log", "--since=%s" % a.since, "--no-merges", "--pretty=%H", "--", *SHIPPED).split()
    if a.limit:
        commits = commits[:a.limit]
    rows = []
    for c in reversed(commits):
        t0 = time.time()
        par = git("rev-parse", c + "~1").strip()
        files = git("diff", "--name-only", par, c, "--", *SHIPPED).split()
        RR.forget()
        res = RR.relate(ROOT, MOD, tests, {t: {"mod_sha": par} for t in tests}, new=c, old_tests={par: tests})
        back = set(res["touched"]) | set(res["unreadable"])
        row = {"commit": c[:10], "subject": git("show", "-s", "--format=%s", c).strip()[:90],
               "files": files, "ingame_back": len(back & ingame), "ingame_of": len(ingame),
               "offline_back": len(back - ingame), "offline_of": len(tests) - len(ingame),
               "unreadable": len(res["unreadable"]), "seconds": round(time.time() - t0, 1),
               "ingame_names": sorted(back & ingame)}
        rows.append(row)
        print("%s in-game %2d/%d offline %3d/%d unreadable %d (%ss) %s | %s" % (
            row["commit"], row["ingame_back"], row["ingame_of"], row["offline_back"], row["offline_of"],
            row["unreadable"], row["seconds"], ",".join(os.path.basename(f) for f in files)[:80], row["subject"][:60]),
            flush=True)
    summ = {"commits": len(rows), "median_ingame_back": median([r["ingame_back"] for r in rows]),
            "median_offline_back": median([r["offline_back"] for r in rows]),
            "ingame_of": len(ingame), "offline_of": len(tests) - len(ingame),
            "ingame_back_all": sum(1 for r in rows if r["ingame_back"] == len(ingame)),
            "ingame_back_le_5": sum(1 for r in rows if r["ingame_back"] <= 5)}
    print(json.dumps(summ))
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump({"summary": summ, "rows": rows, "head": git("rev-parse", "HEAD").strip()}, fh, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
