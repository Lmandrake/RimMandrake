#!/usr/bin/env python3
"""Run one test of the fix sha (optionally with one planted fault) against the tree of another sha (LeaningScrub blind cycle 1 of 0.1.0, fixes.jsonl evidence).
    python3 red_green.py --tree <sha> --test <repo path of the test> [--test-from <sha>] [--out <rows.jsonl> --fault <id> --side red|green]
Exports src/RimMandrake/LeaningScrub and src/RimMandrake/Utils at --tree with
git archive under <agent storage>/scratch/leaningscrub_blind_c1_redgreen/<sha>, overlays the test file as it stands at
--test-from (default: --tree), runs it there with a private WINBUILD_ROOT, prints `rc=<n> | <last line>` and exits with the
test's rc. No worktree, no checkout of the clone."""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
PARTS = ["src/RimMandrake/LeaningScrub", "src/RimMandrake/Utils"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--test-from")
    ap.add_argument("--out")
    ap.add_argument("--fault")
    ap.add_argument("--side")
    ap.add_argument("--plant", help="a fault id of planted_faults.json, planted in the exported tree before the run")
    ap.add_argument("--in-repo", action="store_true", help="run in this clone (the test reads more of the repo than the export "
                    "holds, e.g. a defs lint scanning every mod's C#): refuses unless --tree's bytes of the planted file and the "
                    "test equal the clone's and HEAD is --tree or descends from it; plants in place and restores on exit or signal")
    a = ap.parse_args()
    if a.in_repo:
        return in_repo(a)
    root = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")], capture_output=True, text=True,
                          check=True).stdout.strip()
    sha = subprocess.run(["git", "-C", REPO, "rev-parse", a.tree], capture_output=True, text=True, check=True).stdout.strip()
    tree = os.path.join(root, "scratch", "leaningscrub_blind_c1_redgreen", sha[:12])
    if os.path.isdir(tree):
        shutil.rmtree(tree)
    os.makedirs(tree)
    arc = subprocess.run(["git", "-C", REPO, "archive", sha] + PARTS, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", tree], input=arc, check=True)
    src = a.test_from or a.tree
    body = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (src, a.test)], capture_output=True, check=True).stdout
    os.makedirs(os.path.dirname(os.path.join(tree, a.test)), exist_ok=True)
    open(os.path.join(tree, a.test), "wb").write(body)
    if a.plant:
        f = next(x for x in json.load(open(os.path.join(HERE, "planted_faults.json")))["faults"] if x["id"] == a.plant)
        path = os.path.join(tree, f["file"])
        text = open(path, encoding="utf-8").read()
        if text.count(f["old"]) != 1:
            print("rc=2 | NOT PLANTED: %s anchor occurs %d times" % (a.plant, text.count(f["old"])))
            return 2
        open(path, "w", encoding="utf-8", newline="").write(text.replace(f["old"], f["new"]))
    env = dict(os.environ, WINBUILD_ROOT=os.path.join(root, "scratch", "leaningscrub_blind_c1_redgreen_build", sha[:12]))
    p = subprocess.run([sys.executable, os.path.join(tree, a.test)], cwd=tree, capture_output=True, text=True, timeout=520, env=env)
    lines = [l for l in (p.stdout + "\n" + p.stderr).splitlines() if l.strip()]
    last = lines[-1].strip() if lines else ""
    print("rc=%d | %s" % (p.returncode, last))
    if a.out:
        cmd = "python3 %s --tree %s --test %s --test-from %s" % (os.path.relpath(os.path.abspath(__file__), REPO), sha, a.test,
                                                                 subprocess.run(["git", "-C", REPO, "rev-parse", src], capture_output=True,
                                                                                text=True).stdout.strip()) + (" --plant " + a.plant if a.plant else "")
        with open(a.out, "a") as f:
            f.write(json.dumps({"fault": a.fault, "side": a.side, "on": sha, "cmd": cmd, "rc": p.returncode, "line": last[:400]}) + "\n")
    shutil.rmtree(tree, ignore_errors=True)
    return p.returncode


def in_repo(a):
    import signal
    sha = subprocess.run(["git", "-C", REPO, "rev-parse", a.tree], capture_output=True, text=True, check=True).stdout.strip()
    if subprocess.run(["git", "-C", REPO, "merge-base", "--is-ancestor", sha, "HEAD"]).returncode:
        print("rc=2 | REFUSED: HEAD does not contain %s" % sha); return 2
    fault = next(x for x in json.load(open(os.path.join(HERE, "planted_faults.json")))["faults"] if x["id"] == a.plant) if a.plant else None
    paths = [a.test] + ([fault["file"]] if fault else [])
    if subprocess.run(["git", "-C", REPO, "diff", "--quiet", sha, "--"] + paths).returncode:
        print("rc=2 | REFUSED: the clone's %s differ from %s" % (paths, sha)); return 2
    saved = {}
    def restore(*_):
        for path, data in saved.items():
            open(path, "wb").write(data)
        saved.clear()
    for sg in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(sg, lambda n, f: (restore(), sys.exit(128 + n)))
    try:
        if fault:
            path = os.path.join(REPO, fault["file"]); data = open(path, "rb").read(); text = data.decode("utf-8")
            if text.count(fault["old"]) != 1:
                print("rc=2 | NOT PLANTED"); return 2
            saved[path] = data
            open(path, "w", encoding="utf-8", newline="").write(text.replace(fault["old"], fault["new"]))
        p = subprocess.run([sys.executable, os.path.join(REPO, a.test)], cwd=REPO, capture_output=True, text=True, timeout=520)
    finally:
        restore()
    lines = [l for l in (p.stdout + "\n" + p.stderr).splitlines() if l.strip()]
    last = lines[-1].strip() if lines else ""
    print("rc=%d | %s" % (p.returncode, last))
    if a.out:
        cmd = "python3 %s --in-repo --tree %s --test %s" % (os.path.relpath(os.path.abspath(__file__), REPO), sha, a.test) + (" --plant " + a.plant if a.plant else "")
        with open(a.out, "a") as f:
            f.write(json.dumps({"fault": a.fault, "side": a.side, "on": sha, "cmd": cmd, "rc": p.returncode, "line": last[:400]}) + "\n")
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())
