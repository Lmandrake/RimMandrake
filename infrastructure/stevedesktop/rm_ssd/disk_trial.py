#!/usr/bin/env python3
"""Time the same job on SteveDesktop's two Linux volumes: the fast disk (~/rm, the NVMe) and the large volume (/, the
14 TB hard disk). The measurements of design/specs/2026-12-11-stevedesktop-two-disks/measurements.md.

    disk_trial.py clone <root> slim|full [--name N]     make a pool-style clone under <root>/clones/<N> (scratch_clone.py,
                                                        as detached_helper.take_clone does); then its file work: git status,
                                                        and (full) a read of every file of one mod folder
    disk_trial.py tip <top> <tree-root> <tip> <tests.json> [--workers 3]
                                                        one tip-check pass of the named checks: the tree (publish.full_head_tree
                                                        in <tree-root>), then the checks as the tip check runs them
    disk_trial.py tests-of <record.jsonl> <at-prefix>  the checks of one recorded tip-check pass, as a JSON list

Each prints one JSON line. It removes nothing: the caller removes its trial trees (they hold no work).
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
SCRATCH_CLONE = os.path.join(UTILS, "scratch_clone.py")


# budget: danger=a hung clone holds the trial, and its unit, for good; ends only this trial run, whose reading is then
# budget: UNMEASURED; evidence=a full clone on the hard-disk volume, 2026-12-11; longest=86.1s (measurements.md)
CLONE_S = 900
# budget: danger=a hung git status or read holds the trial for good; ends only this reading (UNMEASURED);
# budget: evidence=a cold read of 0.67 GB on the hard-disk volume, 2026-12-11; longest=66.3s (measurements.md)
READ_S = 700


def _du(path):
    r = subprocess.run(["du", "-sb", path], capture_output=True, text=True)
    return round(int(r.stdout.split()[0]) / 1e9, 2) if r.returncode == 0 and r.stdout else None


def _timed(argv, **kw):
    t0 = time.monotonic()
    r = subprocess.run(argv, capture_output=True, text=True, **kw)
    return round(time.monotonic() - t0, 2), r


def clone(root, shape, name):
    name = name or "disktrial-%s-%d" % (shape, int(time.time()))
    env = dict(os.environ, RM_SCRATCH_ROOT=root, RM_SEAT="clones")
    dest = os.path.join(root, "clones", name)
    s, r = _timed(["python3", SCRATCH_CLONE, "clone", "disk trial", "--name", name,
                   "--checkout" if shape == "full" else "--slim", "--fetch"], env=env,
                  timeout=CLONE_S)
    out = {"what": "clone", "shape": shape, "root": root, "dest": dest, "rc": r.returncode, "clone_s": s,
           "gb": _du(dest) if r.returncode == 0 else None}
    if r.returncode:
        out["error"] = ((r.stdout or "") + (r.stderr or ""))[-600:]
        return out

    def measure(key, argv):
        out[key], result = _timed(argv, timeout=READ_S)
        if result.returncode:
            out["rc"] = result.returncode
            out["error"] = "%s: %s" % (key, (result.stderr or result.stdout)[-600:])
        return result.returncode == 0

    status = ["git", "-C", dest, "status", "--porcelain"]
    if not measure("git_status_s", status) or not measure("git_status_again_s", status):
        return out
    if shape == "full":
        import glob
        # an in-game visit's file work: the deploy reads every file of its mod (src/<tier>/<Mod>), textures included
        biggest = max((os.path.dirname(t) for t in glob.glob(os.path.join(dest, "src", "*", "*", "Textures"))),
                      key=_du, default=None)
        if biggest:
            out["mod"] = biggest
            out["mod_gb"] = _du(biggest)
            # a pipe, never tar's own /dev/null: GNU tar reads nothing when its archive is /dev/null (0.02 s for 0.67 GB)
            measure("mod_read_s", ["bash", "-o", "pipefail", "-c", 'tar cf - -C "$1" . | wc -c', "-", biggest])
    return out


def tip(top, tree_root, tip_sha, tests_file, workers):
    sys.path.insert(0, UTILS)
    os.environ["PUBLISH_KEPT_ROOT"] = tree_root           # publish.KEPT_ROOT_ENV: the trial tree goes here
    os.environ["RM_DOOR_CACHE_MODE"] = "off"              # door_result_cache: the trial writes no cached result
    import publish as P
    tests = set(json.load(open(tests_file)))
    out = {"what": "tip", "top": top, "tree_root": tree_root, "tip": tip_sha, "tests": len(tests), "workers": workers}
    t0 = time.monotonic()
    with P.full_head_tree(top, rev=tip_sha, what="disk trial", lands=True, lane=P.CHECKTREE_PREFIX + "trial") as tree:
        out["tree_s"] = round(time.monotonic() - t0, 2)
        out["tree"] = tree
        cfg, pcfg = P._committed(tree, P.TREE_CHECKS), P.pipeline_cfg(tree)
        rows = [("tree check", c) for c in (cfg or {}).get("checks", ()) if c["test"] in tests]
        seen = {c["test"] for _, c in rows}
        rows += [("pipeline check", c) for c in (pcfg or {}).get("tests", ()) if c["test"] in tests - seen]
        out["found"] = len(rows)
        reds, timings = [], []
        t1 = time.monotonic()
        for what, conf in (("tree check", cfg), ("pipeline check", pcfg)):
            part = [c for w, c in rows if w == what]
            if not part:
                continue
            import door_timing as DT
            rec = DT.begin(tree)
            try:
                P._run_tree_checks(tree, {"checks": part, "timeout_s": (conf or {}).get("timeout_s", P.CHECK_CAP_S)},
                                   what=what, base=None, committed=True, unmeasured=set(), max_workers=workers)
            except P.Refuse as e:
                reds += sorted(e.reds or [])
            finally:
                if rec in DT._STACK:
                    DT._STACK.remove(rec)
            timings += [{"test": c["test"], "s": c["s"], "rc": c["rc"]} for c in rec["checks"]]
        out["checks_s"] = round(time.monotonic() - t1, 2)
        out["sum_check_s"] = round(sum(c["s"] or 0 for c in timings), 1)
        out["ran"] = len(timings)
        out["reds"] = reds
        out["timings"] = timings
    out["total_s"] = round(time.monotonic() - t0, 2)
    return out


def tests_of(record, at):
    for line in open(record):
        d = json.loads(line)
        if d.get("at", "").startswith(at):
            return [c["test"] for c in d["checks"]]
    return None


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clone")
    c.add_argument("root")
    c.add_argument("shape", choices=("slim", "full"))
    c.add_argument("--name")
    t = sub.add_parser("tip")
    t.add_argument("top")
    t.add_argument("tree_root")
    t.add_argument("tip")
    t.add_argument("tests")
    t.add_argument("--workers", type=int, default=3)
    o = sub.add_parser("tests-of")
    o.add_argument("record")
    o.add_argument("at")
    a = ap.parse_args(argv)
    if a.cmd == "clone":
        res = clone(a.root, a.shape, a.name)
    elif a.cmd == "tip":
        res = tip(a.top, a.tree_root, a.tip, a.tests, a.workers)
    else:
        res = tests_of(a.record, a.at)
        if res is None:
            print("tests-of: no pass at %s in %s" % (a.at, a.record), file=sys.stderr)
            return 3
    print(json.dumps(res))
    return 0 if not (isinstance(res, dict) and res.get("rc")) else 1


if __name__ == "__main__":
    sys.exit(main())
