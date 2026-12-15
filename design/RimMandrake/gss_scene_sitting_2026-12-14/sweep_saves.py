#!/usr/bin/env python3
"""sweep_saves.py - drive sitting_step.py once over each keeper save: `load`, then `run --step` and `next` to the last step.

Run from the repo root with python3 (WSL), the game up on the tier that the saves need and held by the caller:
    python3 design/RimMandrake/gss_scene_sitting_2026-12-14/sweep_saves.py --game ArchBig --out Transient/sweep_t1.json <save>...
Each `<save>` is a whole keeper save name. For each save it prints one TABLE row and appends the row's JSON to --out:
  save, load seconds (the stepper's own `total`), per step {name, verdict, seconds}, and `failure` (the stepper's own cause) for a
  load or step that did not end as the tool promises (a load that did not print its SECONDS line, a step with no RESULT line, a
  non-zero exit that is not a verdict: 3 refused). A verdict (PASS, FAIL, UNMEASURED, CANNOT LOOK) is the stepper's reading, not a failure of the tool.
Never loads anything itself: only `sitting_step.py load` does.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", ".."))
STEP = os.path.join(ROOT, "src", "RimMandrake", "Utils", "sitting_step.py")
MOD = "GimmeSomeSlack"


def sh(args, game):
    t = time.time()
    p = subprocess.run([sys.executable, STEP] + args + ["--game", game], cwd=ROOT, stdout=subprocess.PIPE,
                       stderr=subprocess.STDOUT, text=True, errors="replace", timeout=7200)
    return p.returncode, p.stdout, round(time.time() - t, 1)


def one(save, game):
    row = {"save": save, "load_s": None, "steps": [], "failure": None}
    try:
        rc, out, wall = sh(["load", MOD, save], game)
    except subprocess.TimeoutExpired as exc:
        row["failure"] = "load timed out after %s s" % exc.timeout
        return row
    m = re.search(r"SECONDS: .*total ([\d.]+) s", out)
    row["load_wall_s"] = wall
    if m:
        row["load_s"] = float(m.group(1))
    if rc != 0 or not m:
        row["failure"] = "load exit %d: %s" % (rc, " | ".join(l.strip() for l in out.splitlines() if re.search(
            r"REFUSED|CANNOT LOOK|Traceback|Error", l))[:600] or out.strip().splitlines()[-1][:300] if out.strip() else "no output")
        row["load_tail"] = out.strip().splitlines()[-6:]
        if rc != 0:
            return row
    verb = ["run", MOD, save, "--step"]
    for _ in range(40):
        try:
            rc, out, wall = sh(verb, game)
        except subprocess.TimeoutExpired as exc:
            row["failure"] = "%s timed out after %s s" % (verb[0], exc.timeout)
            break
        found = re.findall(r"RESULT (.+?): (PASS|FAIL|UNMEASURED|CANNOT LOOK) in ([\d.]+) s", out)
        for name, v, secs in found:
            row["steps"].append({"name": name, "verdict": v, "seconds": float(secs)})
        if not found:
            row["failure"] = "run exit %d printed no RESULT line: %s" % (rc, " | ".join(out.strip().splitlines()[-4:])[:500])
            break
        if "ALL STEPS DONE" in out:
            break
        if "STOPPED PAUSED after step" not in out:
            row["failure"] = "run exit %d neither finished nor stopped paused: %s" % (rc, " | ".join(out.strip().splitlines()[-4:])[:500])
            break
        verb = ["next", MOD, save]
    return row


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--game", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("saves", nargs="+")
    a = ap.parse_args(argv)
    for save in a.saves:
        row = one(save, a.game)
        with open(a.out, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        print("TABLE | %s | load %s s | %s | %s" % (
            save, row["load_s"], "; ".join("%s %s %.1f s" % (s["name"], s["verdict"], s["seconds"]) for s in row["steps"]) or "no step",
            "FAILURE: " + row["failure"] if row["failure"] else "tool ok"), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
