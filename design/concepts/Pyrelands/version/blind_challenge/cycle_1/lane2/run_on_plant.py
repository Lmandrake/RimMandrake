#!/usr/bin/env python3
"""Run one test with one planted fault of planted_faults.json in the tree; restore byte for byte; exit with the test's own rc.

    python3 run_on_plant.py --fault PF_ID -- <test command...>

The record of a repaired check: on the plant the repaired check must exit non-zero (red); on the real build (the same command
with no plant) zero (green). Exit 3 when the fault cannot be planted (its text not found exactly once); restores on SIGTERM,
SIGINT and SIGHUP and refuses to leave src/RimMandrake/Pyrelands dirty (exit 4)."""
import json, os, signal, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, *[".."] * 7))
saved = {}


def restore(*_):
    for p, b in list(saved.items()):
        open(p, "wb").write(b)
        saved.pop(p)


def on_sig(sig, frame):
    restore()
    sys.exit(128 + sig)


for s in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
    signal.signal(s, on_sig)
argv = sys.argv[1:]
if len(argv) < 4 or argv[0] != "--fault" or "--" not in argv:
    print(__doc__)
    sys.exit(2)
fid, cmd = argv[1], argv[argv.index("--") + 1:]
f = next((x for x in json.load(open(os.path.join(HERE, "planted_faults.json")))["faults"] if x["id"] == fid), None)
if f is None or f.get("create") or f.get("png_flat"):
    print("run_on_plant: %s is not a text-replace fault of planted_faults.json" % fid)
    sys.exit(3)
p = os.path.join(REPO, f["file"])
b = open(p, "rb").read()
t = b.decode("utf-8")
if t.count(f["old"]) != 1:
    print("run_on_plant: %s: its old text is found %d times; not planted" % (fid, t.count(f["old"])))
    sys.exit(3)
saved[p] = b
try:
    open(p, "wb").write(t.replace(f["old"], f["new"]).encode("utf-8"))
    rc = subprocess.run(cmd, cwd=REPO).returncode
finally:
    restore()
if subprocess.run(["git", "diff", "--quiet", "--", "src/RimMandrake/Pyrelands/Source", "src/RimMandrake/Pyrelands/Defs"], cwd=REPO).returncode:
    print("run_on_plant: the tree is not clean after the restore")
    sys.exit(4)
print("run_on_plant: %s planted, test rc %d, restored" % (fid, rc))
sys.exit(rc)
