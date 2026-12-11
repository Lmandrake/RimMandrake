#!/usr/bin/env python3
"""pool_margin_check.py - two outcome checks of SteveDesktop's run-clone pool, run from Archmagi over ssh.
(RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS)

    margin --min GB      SteveDesktop's `scratch_clone.py pool` reads margin_gb >= GB (free space on the pool's disk,
                         less the largest clone, less the disk floor: the room for more run clones)
    run-after --since T  a detached run there that started at or after T (ISO UTC) ended "success", and its clone sat
                         on the pool's disk, and the pool's clones folder is on the NVMe ~/rm disk
                         (infrastructure/stevedesktop/RUNBOOK.md, "Rule: the clones stay on this disk")
    room --runs N        rm-pool-room.timer's last reading (~/.local/state/rm-ssd/pool_room.json, rm_pool_room.py) is
                         under ROOM_MAX_AGE_S old and says the pool holds N runs or more over its floor
    trees --max N        ~/rm/treecheck-kept holds N kept check trees or fewer (the owner's card of 2026-11-29: one)

Exit 0 holds, 1 fails, 5 could not look (ssh down, a reading that is no JSON, a stale or COULD_NOT_LOOK room reading).
A could-not-look is never a fail. Page: design/specs/2026-11-30-stevedesktop-pool-checks/boundary.md.
"""
import argparse
import calendar
import json
import shlex
import subprocess
import sys
import time

HOST = "stevedesktop-wsl"
SSH_UNREACHED = 255     # ssh's own exit code when it cannot reach the machine; any other code is the command's
# budget: ends no work: an older reading is read as could not look. danger=a dead rm-pool-room.timer leaves an old ROOM
# budget: that reads as room now; evidence=the timer runs hourly, and rm-deadman's 3 h live promise on pool_room_ok.json
# budget: (RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG) is the quick alarm for a dead timer;
# budget: longest=3700s (the hourly timer's gap and one run of its service, rm-pool-room.timer)
ROOM_MAX_AGE_S = 37000
SSH_TIMEOUT_S = 600  # budget: danger=an ssh or a pool reading that never returns holds the list_effect tick; evidence=Windows-side and ssh calls to SteveDesktop have hung (RUNBOOK); longest=25s (one measured run, scratch_clone.py pool over ssh with 7 clones, 2026-11-29), so 600 s is far over 10 times it

# Runs on SteveDesktop: every detached record since T, with its clone's device and the pool's and ~/rm's devices.
RUNS_PY = r"""
import glob, json, os, sys
sys.path.insert(0, os.path.expanduser("~/rm/bench/src/RimMandrake/rimflow"))
import detached_helper as h
since = float(sys.argv[1])
dev = lambda p: os.stat(p).st_dev
roots = [os.path.join(r, "clones") for r in getattr(h, "pool_roots", lambda: [h.pool_root()])()]
out = {"pool_dev": dev(roots[0]), "rm_dev": dev(os.path.expanduser("~/rm")), "runs": [],
       "pool_devs": [dev(r) for r in roots if os.path.isdir(r)]}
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
                        "clone_dev": cdev, "in_pool": os.path.dirname(os.path.realpath(c) if cdev is not None else c)
                        in [os.path.realpath(r) for r in roots]})
print(json.dumps(out))
"""


def ssh(cmd, stdin=None):
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=20", HOST, cmd], input=stdin,
                           capture_output=True, text=True, timeout=SSH_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "ssh %s: %s: %s" % (HOST, type(e).__name__, e)
    # a command that printed its reading and exited non-zero still read (scratch_clone.py pool exits 1 on a breach and
    # prints the margin): only ssh's own failure, or no JSON, is could not look
    if r.returncode == SSH_UNREACHED:
        return None, "ssh %s exit %d: %s" % (HOST, r.returncode, (r.stderr or r.stdout).strip()[-300:])
    try:
        return json.loads(r.stdout.strip().splitlines()[-1]), ""
    except (ValueError, IndexError):
        return None, "ssh %s exit %d, the reading is no JSON: %r %s" % (HOST, r.returncode, r.stdout[-300:],
                                                                       r.stderr.strip()[-200:])


def room(runs):
    d, why = ssh("cat ~/.local/state/rm-ssd/pool_room.json | tr -d '\\n'; echo")
    if d is None:
        return 5, "COULD NOT LOOK: " + why
    try:
        age = time.time() - calendar.timegm(time.strptime(d.get("at") or "", "%Y-%m-%dT%H:%M:%SZ"))
    except ValueError:
        return 5, "COULD NOT LOOK: the room reading's time is %r" % d.get("at")
    if age > ROOM_MAX_AGE_S:
        return 5, "COULD NOT LOOK: the room reading is %.1f h old (rm-pool-room.timer not running?)" % (age / 3600)
    n = d.get("runs_it_holds")
    if d.get("verdict") not in ("ROOM", "SHORT") or not isinstance(n, int):
        return 5, "COULD NOT LOOK: the room reading says %s (%s)" % (d.get("verdict"), d.get("why"))
    line = "%d runs at %s: %s" % (n, d.get("at"), d.get("why"))
    return (0, "HOLDS " + line) if n >= runs else (1, "FAILS %s < %d" % (line, runs))


TREES_PY = "import json, os; p = os.path.expanduser('~/rm/treecheck-kept'); " \
           "print(json.dumps(sorted(n for n in os.listdir(p) if os.path.isdir(os.path.join(p, n))) " \
           "if os.path.isdir(p) else None))"


def trees(most):
    d, why = ssh("python3 -c %s" % shlex.quote(TREES_PY))
    if why:
        return 5, "COULD NOT LOOK: " + why
    if d is None:
        return 5, "COULD NOT LOOK: ~/rm/treecheck-kept is not there"
    line = "%d kept check tree(s): %s" % (len(d), ", ".join(d) or "none")
    return (0, "HOLDS " + line) if len(d) <= most else (1, "FAILS %s > %d" % (line, most))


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
    # a finished run's clone goes back to the pool and is parked under another name (warm-*) or removed, so it is often
    # gone when this looks: a gone clone that sat in the pool's folder sat on the pool's disk, which is ~/rm's (above).
    # A helper's clone may sit in the large volume's pool (work_disk.py; design/specs/2026-12-11-stevedesktop-two-disks/):
    # that pool's disk is a pool's disk too.
    devs = d.get("pool_devs") or [d["pool_dev"]]
    good = [r for r in d["runs"] if str(r.get("result") or "").startswith("success")
            and (r["clone_dev"] in devs or (r["clone_dev"] is None and r.get("in_pool")))]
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
    sub.add_parser("room").add_argument("--runs", type=int, required=True)
    sub.add_parser("trees").add_argument("--max", type=int, required=True)
    a = ap.parse_args(argv)
    rc, line = {"margin": lambda: margin(a.min), "run-after": lambda: run_after(a.since), "room": lambda: room(a.runs),
                "trees": lambda: trees(a.max)}[a.cmd]()
    print(line)
    return rc


if __name__ == "__main__":
    sys.exit(main())
