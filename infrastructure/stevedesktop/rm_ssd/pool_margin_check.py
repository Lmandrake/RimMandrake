#!/usr/bin/env python3
"""pool_margin_check.py - two outcome checks of SteveDesktop's run-clone pool, run from Archmagi over ssh.
(RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS)

    margin --min GB      SteveDesktop's `scratch_clone.py pool` reads margin_gb >= GB (free space on the pool's disk,
                         less the largest clone, less the disk floor: the room for more run clones)
    run-after --since T  a detached run there that started at or after T (ISO UTC) ended "success", and its clone sat
                         on the pool's disk, and the pool's clones folder is on the NVMe ~/rm disk
                         (infrastructure/stevedesktop/RUNBOOK.md, "Rule: the clones stay on this disk")

Exit 0 holds, 1 fails, 5 could not look (ssh down, a reading that is no JSON). A could-not-look is never a fail.
"""
import argparse
import calendar
import json
import subprocess
import sys
import time

HOST = "stevedesktop-wsl"
SSH_TIMEOUT_S = 600  # budget: danger=an ssh or a pool reading that never returns holds the list_effect tick; evidence=Windows-side and ssh calls to SteveDesktop have hung (RUNBOOK); longest=25s (one measured run, scratch_clone.py pool over ssh with 7 clones, 2026-11-29), so 600 s is far over 10 times it

# Runs on SteveDesktop: every detached record since T, with its clone's device and the pool's and ~/rm's devices.
RUNS_PY = r"""
import glob, json, os, sys
sys.path.insert(0, os.path.expanduser("~/rm/bench/src/RimMandrake/rimflow"))
import detached_helper as h
since = float(sys.argv[1])
dev = lambda p: os.stat(p).st_dev
out = {"pool_dev": dev(os.path.join(h.pool_root(), "clones")), "rm_dev": dev(os.path.expanduser("~/rm")), "runs": []}
for f in glob.glob(os.path.join(h.runs_dir(), "*.json")):
    if f.endswith(".out.json"):
        continue
    try:
        r = json.load(open(f))
        at = float(r.get("at") or 0)
    except (OSError, ValueError, TypeError, AttributeError):     # another tool's file there is a list, not a run record
        continue
    if at < since:
        continue
    c = r.get("clone") or ""
    try:
        cdev = dev(c)
    except OSError:
        cdev = None
    out["runs"].append({"unit": r.get("unit"), "item": r.get("item"), "at": at, "result": r.get("result"), "clone": c,
                        "clone_dev": cdev})
print(json.dumps(out))
"""


def ssh(cmd, stdin=None):
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", HOST, cmd], input=stdin,
                           capture_output=True, text=True, timeout=SSH_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "ssh %s: %s: %s" % (HOST, type(e).__name__, e)
    if r.returncode:
        return None, "ssh %s exit %d: %s" % (HOST, r.returncode, (r.stderr or r.stdout).strip()[-300:])
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, "the reading is no JSON: %r" % r.stdout[-300:]


def margin(min_gb):
    d, why = ssh("cd ~/rm/bench && python3 src/RimMandrake/Utils/scratch_clone.py pool")
    if d is None:
        return 5, "COULD NOT LOOK: " + why
    m = d.get("margin_gb")
    if not isinstance(m, (int, float)):
        return 5, "COULD NOT LOOK: margin_gb is %r (%s)" % (m, d.get("floor_error"))
    line = "margin_gb %.2f (free %s GB, floor %s GB, largest clone %s GB, %s clones, root %s)" % (
        m, d.get("root_free_gb"), d.get("floor_gb"), d.get("largest_clone_gb"), d.get("count"), d.get("root"))
    return (0, "HOLDS " + line) if m >= min_gb else (1, "FAILS %s < %g" % (line, min_gb))


def run_after(since_iso):
    since = calendar.timegm(time.strptime(since_iso, "%Y-%m-%dT%H:%M:%SZ"))
    d, why = ssh("python3 - %d" % since, stdin=RUNS_PY)
    if d is None:
        return 5, "COULD NOT LOOK: " + why
    if d["pool_dev"] != d["rm_dev"]:
        return 1, ("FAILS the pool's clones folder is on device %s, not on the NVMe ~/rm disk (device %s): a clone is on "
                   "the hard disk" % (d["pool_dev"], d["rm_dev"]))
    good = [r for r in d["runs"] if str(r.get("result") or "").startswith("success") and r["clone_dev"] == d["pool_dev"]]
    if good:
        return 0, "HOLDS %d run(s) since %s ended success in a clone on the pool's disk, first %s (%s)" % (
            len(good), since_iso, good[0]["unit"], good[0]["item"])
    return 1, "FAILS no run since %s ended success in a clone on the pool's disk (%d run(s) since: %s)" % (
        since_iso, len(d["runs"]), ", ".join("%s %s" % (r["unit"], r.get("result")) for r in d["runs"][:5]) or "none")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("margin").add_argument("--min", type=float, required=True)
    sub.add_parser("run-after").add_argument("--since", required=True, help="ISO UTC, e.g. 2026-11-29T14:00:00Z")
    a = ap.parse_args(argv)
    rc, line = margin(a.min) if a.cmd == "margin" else run_after(a.since)
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
