#!/usr/bin/env python3
"""selftest_seat_dirt_sitting_list.py — a map table sitting's list (world/map_table/<name>.jsonl) is a safe class.

OPS_SEAT_CLONE_DIRT_RESTORE_VTLF, 2026-12-29: `maptable start` writes the list into the checkout it runs from (the seat
clone) and only `maptable land` commits it, so a sitting left with no land (dec29: the head line alone, replaced by
dec29b) rang disk.seat_dirt. The list only grows (record.py appends), so the tidy may land it.
Fixture: a bare origin and a clone holding lists two hours old:
  new.jsonl untracked -> landable; grown.jsonl appended -> landable; cut.jsonl lost a line -> stale;
  torn.jsonl ends mid-line -> stale; passed.jsonl, origin holds lines that the clone's copy lacks -> stale.
"""
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seat_dirt  # noqa: E402

FAILS = []
D = "world/map_table/"
HEAD, E1, E2 = '{"sitting": "s"}\n', '{"n": 1}\n', '{"n": 2}\n'


def check(cond, msg):
    print(("ok   " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(cwd, *a):
    return subprocess.run(["git", "-C", cwd] + list(a), check=True, capture_output=True, text=True).stdout


def write(repo, name, text):
    p = os.path.join(repo, D + name + ".jsonl")
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        f.write(text)
    t = time.time() - 7200
    os.utime(p, (t, t))


def clone(td, origin, name):
    c = os.path.join(td, name)
    git(td, "clone", "-q", origin, c)
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        git(c, "config", k, v)
    return c


def main():
    with tempfile.TemporaryDirectory() as td:
        o = os.path.join(td, "origin.git")
        git(td, "init", "-q", "--bare", "-b", "main", o)
        c = clone(td, o, "clone")
        for name in ("grown", "cut", "passed"):
            write(c, name, HEAD + E1)
        git(c, "add", "-A")
        git(c, "commit", "-q", "-m", "base")
        git(c, "push", "-q", "origin", "main")
        peer = clone(td, o, "peer")
        write(peer, "passed", HEAD + E1 + E2)
        git(peer, "commit", "-q", "-am", "origin append")
        git(peer, "push", "-q", "origin", "main")
        git(c, "fetch", "-q", "origin")
        write(c, "new", HEAD)
        write(c, "grown", HEAD + E1 + E2)
        write(c, "cut", HEAD)
        write(c, "torn", HEAD + '{"n":')
        write(c, "passed", HEAD + E1 + '{"n": 3}\n')
        r = seat_dirt.classify(c)
        for name in ("new", "grown"):
            check(D + name + ".jsonl" in r["landable"], "%s is landable: %s" % (name, r))
        for name in ("cut", "torn", "passed"):
            path = D + name + ".jsonl"
            check(path in r["stale"] and path not in r["landable"], "%s is stale, never landable" % name)
        res = seat_dirt.tidy(c, settle_min=0)
        show = lambda n: subprocess.run(["git", "-C", o, "show", "main:" + D + n + ".jsonl"], capture_output=True,  # noqa: E731
                                        text=True).stdout
        check(show("new") == HEAD and show("grown") == HEAD + E1 + E2, "the tidy lands both lists: %s" % res)
        check(show("passed") == HEAD + E1 + E2 and show("cut") == HEAD + E1, "the tidy loses no line of origin")
        check(not git(o, "ls-tree", "main", "--", D + "torn.jsonl"), "the tidy keeps the torn list off origin")
    print("%d FAIL" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
