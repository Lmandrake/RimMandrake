#!/usr/bin/env python3
"""selftest_scratch_reap_repack_age.py -- a repack of a clone's object store is not work in the clone.

Page: design/specs/2026-12-02-reap-age-ignores-repack/boundary.md. Item:
RIMMANDRAKE_GROW_STEVEDESKTOP_WORK_DISK_POOL_REFUSES_NEW_CLONES. The instance: on SteveDesktop, `rm-pool-room.service`
runs `scratch_clone.py dedupe` every hour, a `git repack -a -d -l` in every borrower. The repack writes
`.git/objects/pack/*`, `.git/objects/info/packs` and `.git/info/refs`. The reaper aged each of six Codex job clones
of 2026-12-01 at 0.5 h on 2026-12-02, so none of the clones ever reached the 24 h TTL."""
import os
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / "rimflow")]
import scratch_reap as R  # noqa: E402

R.CTIME_COUNTS = False   # utime ages a fixture's mtime only
DAY = 2 * 24 * 3600
FAILS = []


def check(ok, what):
    print(("PASS " if ok else "FAIL ") + what)
    if not ok:
        FAILS.append(what)


def git(cwd, *a):
    subprocess.run(["git", "-C", str(cwd), *a], check=True, capture_output=True, text=True)


def age(d: Path):
    stamp = time.time() - DAY
    for dp, dns, fns in os.walk(d):
        for n in dns + fns:
            os.utime(os.path.join(dp, n), (stamp, stamp), follow_symlinks=False)
    os.utime(d, (stamp, stamp))


def old(c: Path) -> bool:
    return time.time() - R.Tree(c).newest > 3600


def fixture(td: str) -> Path:
    """A clone with `--shared` alternates and one own commit (so a repack writes a pack), aged a day."""
    origin = Path(td) / "origin"
    origin.mkdir()
    git(origin, "init", "-q")
    (origin / "a.txt").write_text("a\n")
    git(origin, "add", "a.txt")
    git(origin, "commit", "-q", "-m", "a")
    c = Path(td) / "cx-job"
    subprocess.run(["git", "clone", "-q", "--shared", str(origin), str(c)], check=True, capture_output=True)
    (c / "b.txt").write_text("b\n")
    git(c, "add", "b.txt")
    git(c, "commit", "-q", "-m", "b")
    git(c, "push", "-q", "origin", "HEAD:refs/heads/landed")
    age(c)
    check(old(c), "a clone aged a day reads old")
    return c


def t_a_repack_is_not_work(c: Path):
    git(c, "repack", "-a", "-d", "-l", "-q")          # what scratch_clone.py dedupe runs every hour
    git(c, "update-server-info")
    check(old(c), "a-repack-is-not-work: the hourly dedupe repack (pack files, objects/info, info/refs) does not make it young")


def t_a_commit_is_work(c: Path):
    (c / "c.txt").write_text("c\n")
    git(c, "add", "c.txt")
    git(c, "commit", "-q", "-m", "c")
    check(not old(c), "a-commit-is-work: a commit in it makes it young")


def t_an_edit_is_work(c: Path):
    (c / "a.txt").write_text("edited\n")
    check(not old(c), "an-edit-is-work: an edit in its work tree makes it young")


def t_a_fetch_is_work(c: Path):
    git(c, "fetch", "-q", "origin")
    check(not old(c), "a-fetch-is-work: a fetch (FETCH_HEAD, refs) makes it young")


def main():
    keep = {k: os.environ.get(k) for k in ("GIT_AUTHOR_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_NAME", "GIT_COMMITTER_EMAIL")}
    os.environ.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t")
    try:
        for t in (t_a_repack_is_not_work, t_a_commit_is_work, t_an_edit_is_work, t_a_fetch_is_work):
            with tempfile.TemporaryDirectory(prefix="selftest_repack_age_") as td:
                t(fixture(td))
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
    print("FAILED: %d" % len(FAILS) if FAILS else "ALL PASS")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
