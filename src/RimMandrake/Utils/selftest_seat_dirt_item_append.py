#!/usr/bin/env python3
"""selftest_seat_dirt_item_append.py — an item prose file whose only change is appended text is a safe class.

disk.seat_dirt rang (work_belt-20261205232323, 2026-12-06) for one cause: rimflow's card capture appends a
"## What the card said" section to an item that is already tracked (items/<ID>.md), in the seat clone, and nothing lands
it. seat_dirt landed only an UNTRACKED item file whose `file` event is on origin, so a tracked item that only gained
text stayed dirty past STALE_MIN and rang the alarm; each ring cost a hand land.
Fixture: a bare origin with items/A_ONE.md, A_TWO.md, A_THREE.md (each filed in the ledger); a clone two hours old holding
  (a) A_ONE.md with a section appended                          -> landable
  (b) A_TWO.md with a line of its old text changed              -> stale (never a safe class: text lost)
  (c) A_THREE.md appended, and origin has since changed A_THREE -> stale (landing it whole would lose origin's edit)
Expected after the fix: all ok, 0 FAIL. Base: (a) FAILS.
"""
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_dirt  # noqa: E402

FAILS = []
I = "infrastructure/state/items/"
L = "infrastructure/state/ledger/events/"


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(cwd, *a):
    subprocess.run(["git", "-C", cwd] + list(a), check=True, capture_output=True, text=True)


def write(repo, rel, text, age_s=None):
    p = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    if age_s is not None:
        t = time.time() - age_s
        os.utime(p, (t, t))


def conf(repo):
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        git(repo, "config", k, v)


def main():
    with tempfile.TemporaryDirectory() as td:
        o, c, c2 = (os.path.join(td, x) for x in ("origin.git", "clone", "other"))
        git(td, "init", "-q", "--bare", "-b", "main", o)
        git(td, "clone", "-q", o, c)
        conf(c)
        ids = ("A_ONE", "A_TWO", "A_THREE")
        write(c, L + "BENCH.jsonl", "".join(json.dumps({"seat": "BENCH", "event": "file", "id": i}) + "\n" for i in ids))
        for i in ids:
            write(c, I + i + ".md", "# %s\n\nfirst line\n" % i)
        git(c, "add", "-A")
        git(c, "commit", "-q", "-m", "base")
        git(c, "push", "-q", "origin", "main")
        git(td, "clone", "-q", o, c2)
        conf(c2)
        write(c2, I + "A_THREE.md", "# A_THREE\n\nfirst line\n\norigin's own edit\n")
        git(c2, "commit", "-q", "-am", "origin edit")
        git(c2, "push", "-q", "origin", "main")
        git(c, "fetch", "-q", "origin")
        two_h = 2 * 3600
        write(c, I + "A_ONE.md", "# A_ONE\n\nfirst line\n\n## What the card said\n\nanswer\n", age_s=two_h)
        write(c, I + "A_TWO.md", "# A_TWO\n\nCHANGED line\n", age_s=two_h)
        write(c, I + "A_THREE.md", "# A_THREE\n\nfirst line\n\n## What the card said\n\nanswer\n", age_s=two_h)
        r = seat_dirt.classify(c)
        check(I + "A_ONE.md" in r["landable"], "(a) an item prose file that only gained text is landable: %s" % r)
        check(I + "A_TWO.md" in r["stale"], "(b) an item whose old text changed is stale, never landable: %s" % r)
        check(I + "A_THREE.md" in r["stale"], "(c) an append that would replace origin's newer edit is stale: %s" % r)
        res = seat_dirt.tidy(c, settle_min=0)
        got = subprocess.run(["git", "-C", o, "show", "main:" + I + "A_ONE.md"], capture_output=True, text=True).stdout
        check("What the card said" in got and "PUBLISHED" in res, "tidy lands the appended item: %r (%s)" % (got, res))
        got_two = subprocess.run(
            ["git", "-C", o, "show", "main:" + I + "A_TWO.md"], check=True, capture_output=True, text=True
        ).stdout
        check(got_two == "# A_TWO\n\nfirst line\n", "tidy leaves origin's A_TWO.md intact: %r" % got_two)
        got2 = subprocess.run(["git", "-C", o, "show", "main:" + I + "A_THREE.md"], capture_output=True, text=True).stdout
        check("origin's own edit" in got2 and "What the card said" not in got2, "tidy keeps origin's newer item text: %r" % got2)
    print("%d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
