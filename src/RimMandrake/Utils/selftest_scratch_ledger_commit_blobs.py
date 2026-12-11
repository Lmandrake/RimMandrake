#!/usr/bin/env python3
"""ledger_commit_on_mirror compares blob ids before it reads a blob, and reads the mirror's blob once (design/specs/
2026-12-11-waste-reads/ops_watch.md: one stranded-clone pass made 13 `git cat-file blob` calls, 349 MB, one 39.8 MB blob
4 times, at a 556 MB traced Python peak).
  same     a commit whose shard is the tip's own blob reads no blob (its ids are equal), and holds;
  held     a commit whose lines the tip holds holds, and the tip's blob is read once for every commit that asks;
  new      a commit with a line the tip lacks is work, as before;
  absent   a shard the tip lacks, or a commit that touches another path, is work, as before.
Fixture-only: a throwaway repo under the scratch root, every path env-overridden."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
BASE = Path("/home/mandrake/rm/scratch") / os.environ.get("RM_SEAT", "BENCH") / f"_selftest_ledger_blobs_{os.getpid()}"
os.environ.update({"RM_SEAT": "SELFTEST", "RM_OBJSTORE": str(BASE / "store.git"), "RM_OBJSTORE_SEED": str(BASE / "mirror.git"),
                   "RM_SCRATCH_ROOT": str(BASE / "scratch"), "RM_OBJSTORE_STATE": str(BASE / "state"),
                   "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
                   "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"})
import scratch_clone as sc  # noqa: E402
import scratch_reap as sr  # noqa: E402

FAILS = []
LED = "infrastructure/state/ledger/events/BENCH.jsonl"
OTHER = "infrastructure/state/ledger/events/NEW.jsonl"


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def sh(*a):
    return subprocess.run(a, cwd=str(REPO), check=True, capture_output=True, text=True).stdout.strip()


def commit(parent, files, msg):
    """-> the sha of one commit on `parent` whose tree adds `files` {path: text}."""
    sh("git", "checkout", "-q", "--detach", parent)
    for p, t in files.items():
        (REPO / p).parent.mkdir(parents=True, exist_ok=True)
        (REPO / p).write_text(t)
        sh("git", "add", p)
    sh("git", "commit", "-q", "-m", msg)
    return sh("git", "rev-parse", "HEAD")


real = sr.git
try:
    REPO = BASE / "repo"
    REPO.mkdir(parents=True)
    sh("git", "init", "-q")
    (REPO / "README").write_text("x\n")
    sh("git", "add", "README")
    sh("git", "commit", "-q", "-m", "root")
    root = sh("git", "rev-parse", "HEAD")
    LINES = "".join('{"n":%d}\n' % i for i in range(1, 6))
    tip = commit(root, {LED: LINES, OTHER: '{"o":1}\n'}, "main holds five lines")
    next_tip = commit(root, {LED: '{"n":1}\n{"n":2}\n'}, "new tip drops lines 3 to 5")
    same = commit(root, {LED: LINES}, "a re-made close: the tip's own bytes")
    held1 = commit(root, {LED: '{"n":2}\n{"n":4}\n'}, "two of the five lines")
    held2 = commit(root, {LED: '{"n":1}\n{"n":5}\n'}, "two others")
    new = commit(root, {LED: '{"n":2}\n{"never":"landed"}\n'}, "a line main lacks")
    elsewhere = commit(root, {OTHER.replace("NEW", "ELSE"): '{"o":1}\n'}, "a shard main lacks")
    code = commit(root, {"src/x.py": "print(1)\n"}, "code, not a shard")
    sh("git", "checkout", "-q", "--detach", tip)

    reads = []

    def counted(repo, *a, **k):
        if a[:2] == ("cat-file", "blob"):
            reads.append(a[2])
        return real(repo, *a, **k)
    sr.git = counted
    sc.forget_tip_lines()
    ok = lambda sha: sc.ledger_commit_on_mirror(REPO, sha, tip)      # noqa: E731

    del reads[:]
    check(ok(same) is True and reads == [], "same: the tip's own bytes hold, and no blob is read (%s)" % reads)
    del reads[:]
    r1 = ok(held1)
    check(r1 is True and len(reads) == 2, "held: lines the tip holds hold; this commit's blob and the tip's are read (%d)" % len(reads))
    del reads[:]
    r2 = ok(held2)
    check(r2 is True and len(reads) == 1, "held: the next commit reads only its own blob, the tip's is kept (%d)" % len(reads))
    sc.forget_tip_lines()
    del reads[:]
    check(ok(held2) is True and len(reads) == 2, "forgotten: the tip's blob is read again after forget_tip_lines (%d)" % len(reads))
    check(sc.ledger_commit_on_mirror(REPO, held2, next_tip) is False,
          "changed tip: the old cached shard cannot prove lines held by the new tip")
    check(ok(new) is False, "new: a line the tip lacks is work")
    check(ok(elsewhere) is False, "absent: a shard the tip lacks is work")
    check(ok(code) is False, "absent: a commit that touches another path is work")
finally:
    sr.git = real
    shutil.rmtree(BASE, ignore_errors=True)
print("\n%d failed" % len(FAILS))
sys.exit(1 if FAILS else 0)
