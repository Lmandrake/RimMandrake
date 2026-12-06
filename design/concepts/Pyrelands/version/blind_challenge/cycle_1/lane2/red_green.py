#!/usr/bin/env python3
"""Run one test of the fix sha (optionally with one planted fault) against the tree of another sha (Pyrelands blind cycle 1 of 0.3.0, fixes.jsonl evidence).
    python3 red_green.py --tree <sha> --test <repo path of the test> [--test-from <sha>] [--out <rows.jsonl> --fault <id> --side red|green]
Exports src/RimMandrake/Pyrelands, src/RimMandrake/Utils and design/specs/2026-11-21-guiding-principles at --tree with
git archive under <agent storage>/scratch/pyrelands_blind_c1_redgreen/<sha>, overlays the test file as it stands at
--test-from (default: --tree), runs it there with a private WINBUILD_ROOT, prints `rc=<n> | <last line>` and exits with the
test's rc. No worktree, no checkout of the clone."""
import argparse, json, os, shutil, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
PARTS = ["src/RimMandrake/Pyrelands", "src/RimMandrake/Utils", "design/specs/2026-11-21-guiding-principles"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tree", required=True)
    ap.add_argument("--test", required=True)
    ap.add_argument("--test-from")
    ap.add_argument("--out")
    ap.add_argument("--fault")
    ap.add_argument("--side")
    ap.add_argument("--plant", help="a fault id of planted_faults.json, planted in the exported tree before the run")
    a = ap.parse_args()
    root = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")], capture_output=True, text=True,
                          check=True).stdout.strip()
    sha = subprocess.run(["git", "-C", REPO, "rev-parse", a.tree], capture_output=True, text=True, check=True).stdout.strip()
    tree = os.path.join(root, "scratch", "pyrelands_blind_c1_redgreen", sha[:12])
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
    env = dict(os.environ, WINBUILD_ROOT=os.path.join(root, "scratch", "pyrelands_blind_c1_redgreen_build", sha[:12]))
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


if __name__ == "__main__":
    sys.exit(main())
