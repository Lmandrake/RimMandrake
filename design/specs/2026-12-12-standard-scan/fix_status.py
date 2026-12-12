#!/usr/bin/env python3
"""fix_status.py <program path>: is every finding of the standard scan of this program decided?

Reads findings/<name>.json (the scan) and fixes/<name>.json (the fix run's record):
    {"findings": {"<id>": {"verdict": "fixed", "sha": "<commit on origin/main>", "test": "<repo path>::<test name>"},
                  "<id>": {"verdict": "not_reproduced" | "not_worth_it", "why": "<what was run or measured>"}}}
Exit 0 PASS: every finding id has a verdict with its evidence. Exit 1 FAIL: it names each id that has none.
Exit 2 COULD NOT LOOK: a file or git could not be read. No count limit, no time limit.
"""
import json, os, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))


def main(argv):
    if len(argv) != 2:
        print("COULD NOT LOOK: usage: fix_status.py <program path>")
        return 2
    name = argv[1].replace("/", "__")
    try:
        scan = json.load(open(os.path.join(HERE, "findings", name + ".json"), encoding="utf-8"))
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: the scan of %s could not be read: %s" % (argv[1], e))
        return 2
    ids = [f.get("id") for f in scan.get("findings") or []]
    rec_path = os.path.join(HERE, "fixes", name + ".json")
    if not os.path.exists(rec_path):
        print("FAIL: no fix record %s; %d finding(s) undecided: %s" % (os.path.relpath(rec_path, ROOT), len(ids), ", ".join(ids)))
        return 1
    try:
        rec = json.load(open(rec_path, encoding="utf-8")).get("findings") or {}
    except (OSError, ValueError) as e:
        print("COULD NOT LOOK: the fix record could not be read: %s" % e)
        return 2
    bad = []
    for i in ids:
        r = rec.get(i)
        if not isinstance(r, dict) or r.get("verdict") not in ("fixed", "not_reproduced", "not_worth_it"):
            bad.append("%s: no verdict" % i)
        elif r["verdict"] == "fixed":
            test = str(r.get("test") or "").split("::")[0]
            if not test or not os.path.exists(os.path.join(ROOT, test)):
                bad.append("%s: fixed, but its test file %r is not in the tree" % (i, test))
                continue
            g = subprocess.run(["git", "-C", ROOT, "merge-base", "--is-ancestor", str(r.get("sha") or "-"), "origin/main"],
                               capture_output=True, text=True)
            if g.returncode not in (0, 1):
                print("COULD NOT LOOK: git could not read sha %r of %s: %s" % (r.get("sha"), i, g.stderr.strip()))
                return 2
            if g.returncode == 1:
                bad.append("%s: fixed, but sha %r is not on origin/main" % (i, r.get("sha")))
        elif not str(r.get("why") or "").strip():
            bad.append("%s: %s with no why" % (i, r["verdict"]))
    if bad:
        print("FAIL: %d of %d finding(s) undecided:\n  %s" % (len(bad), len(ids), "\n  ".join(bad)))
        return 1
    print("PASS: all %d finding(s) of %s are decided" % (len(ids), argv[1]))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
