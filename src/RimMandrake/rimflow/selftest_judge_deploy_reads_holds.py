#!/usr/bin/env python3
"""Selftest: judge_beside.deployed_commit leaves out the files the deploy holds (DEPLOY_HOLD.txt), as the deploy does.

Danger guarded: deploy_custom_mods keeps every file a DEPLOY_HOLD.txt pattern names out of the game copy (for
GimmeSomeSlack, `GimmeSomeSlack/northstar/*`: proof and validation JSONs, evidence, not game content), and reads the mod
in sync. judge_beside compared the commit's whole shippable list with the deployed folder, so four committed proof JSONs
that the deploy holds made every live judge look on GimmeSomeSlack refuse "the deployed payload has a different file
list" (ArchSmall, 2026-12-10), and no live look could ever start. Still refused: a missing file that no hold names, and a
deployed file that differs from the commit.
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), "Utils")]
import judge_beside as JB  # noqa: E402
import deploy_custom_mods as D  # noqa: E402

FAILS = []
MOD = "FakeHeldMod"


def ok(cond, what):
    print(("PASS " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def put(folder, rel, text):
    p = os.path.join(folder, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)


def main():
    root = tempfile.mkdtemp(prefix="jdh-")
    run = lambda *a: subprocess.run(["git", "-C", root] + list(a), check=True, capture_output=True)  # noqa: E731
    run("init", "-q")
    run("config", "user.email", "t@example.invalid")
    run("config", "user.name", "t")
    files = {"About/About.xml": "<ModMetaData/>", "Defs/A.xml": "<Defs/>", "northstar/proof_all_1.json": "{}"}
    for rel, text in files.items():
        put(os.path.join(root, "src", "RimMandrake", MOD), rel, text)
    run("add", "-A")
    run("commit", "-q", "-m", "x")
    commit = subprocess.check_output(["git", "-C", root, "rev-parse", "HEAD"]).decode().strip()
    dep = os.path.join(tempfile.mkdtemp(prefix="jdh-dep-"), MOD)
    for rel in ("About/About.xml", "Defs/A.xml"):         # the deploy left the held proof JSON out
        put(dep, rel, files[rel])
    start = time.time() + 600
    real = D.load_holds
    D.load_holds = lambda: [{"pattern": MOD + "/northstar/*", "reason": "evidence, not game content", "lineno": 1,
                             "hits": 0}]

    def read():
        try:
            return JB.deployed_commit(root, MOD, commit, dep, start)
        except JB.Refused as e:
            return "refused: %s" % e
        except JB.CouldNotLook as e:
            return "unreadable: %s" % e
    try:
        r = read()
        ok(str(r).startswith("sha256:"), "a held file the deploy left out does not refuse the look (%s)" % r)
        put(dep, "northstar/proof_all_old.json", "left as-is in the game copy")
        r = read()
        ok(str(r).startswith("sha256:"), "a held file left as-is in the game copy does not refuse the look (%s)" % r)
        broad_hold = D.load_holds
        D.load_holds = lambda: [{"pattern": MOD + "/northstar/proof_all_1.json", "reason": "held proof",
                                 "lineno": 1, "hits": 0}]
        r = read()
        ok("different file list" in str(r), "an extra file beside a held proof still refuses (%s)" % r)
        D.load_holds = broad_hold
        os.remove(os.path.join(dep, "Defs", "A.xml"))
        r = read()
        ok("different file list" in str(r), "a missing file no hold names still refuses (%s)" % r)
        # the refusal names the file, so nobody diffs the payload by hand (rehearsal 51b: an unnamed .pytest_cache)
        ok("missing: Defs/A.xml" in str(r), "the refusal names the missing file (%s)" % r)
        put(dep, "Defs/A.xml", "<Defs>changed</Defs>")
        r = read()
        ok("differs from" in str(r), "a deployed file that differs from the commit still refuses (%s)" % r)
        D.load_holds = lambda: []
        put(dep, "Defs/A.xml", files["Defs/A.xml"])
        os.remove(os.path.join(dep, "northstar", "proof_all_old.json"))
        r = read()
        ok("different file list" in str(r), "with no hold, the proof JSON missing from the game copy refuses (%s)" % r)
    finally:
        D.load_holds = real
    print("%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
