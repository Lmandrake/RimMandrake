#!/usr/bin/env python3
"""Class guard for OPS_SEATS_READING_RESTORE_IMJA_SQKP (2026-12-09T23:43:49Z freeze of rm-metronome dispatch).

Instance: on 2026-12-09T23:43:49Z, seat_restart._clone_tidy called scratch_clone.clone_unlanded on a scratch clone
that scratch_clone.clone() had created 12 s earlier with --no-checkout and was still fetching/checking out.
clone_unlanded ran git status on the unchecked-out clone (all ~71k tracked files reported deleted), and then
noise_on_mirror spawned a separate `git cat-file blob` subprocess per file (~48k files once checkout finished),
blocking rm-metronome dispatch for 950.4 s (15 min 50 s), freezing dispatcher/state.json past the 10 min limit,
and firing SEATS_BLIND + a false 23280 dirty file(s) restart alarm.

Fixture-only: real git repos in a temp directory cleaned up in finally; reads no live host paths or settings.
"""
from __future__ import annotations

import fcntl
import io
import os
import shutil
import subprocess
import sys
import tempfile
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

TMP = Path(tempfile.mkdtemp(prefix="selftest_clone_unlanded_creating_"))
os.environ.update({
    "RM_SEAT": "SELFTEST",
    "RM_OBJSTORE": str(TMP / "store.git"),
    "RM_OBJSTORE_SEED": str(TMP / "mirror.git"),
    "RM_SCRATCH_ROOT": str(TMP / "scratch"),
    "RM_OBJSTORE_STATE": str(TMP / "state"),
    "RM_OBJSTORE_SCAN": str(TMP / "scratch" / "*" / "*"),
    "RM_POOL_FLOOR_GB": "1",
    "SCRATCH_REAP_MIRRORS": str(TMP / "mirror.git"),
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_AUTHOR_NAME": "t",
    "GIT_AUTHOR_EMAIL": "t@t",
    "GIT_COMMITTER_NAME": "t",
    "GIT_COMMITTER_EMAIL": "t@t",
})

import scratch_clone as sc  # noqa: E402
import scratch_reap as sr  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str) -> None:
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def sh(*args: str, cwd: Path | None = None) -> str:
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def make_fixture(root: Path) -> tuple[Path, Path, Path]:
    """Create a seed repo, bare mirror (refs/remotes/origin/main), and bare origin (refs/heads/main)."""
    work = root / "work"
    mirror = root / "mirror.git"
    origin = root / "origin.git"
    sh("git", "init", "-q", "-b", "main", str(work))
    sh("git", "-C", str(work), "config", "user.email", "fixture@users.example")
    sh("git", "-C", str(work), "config", "user.name", "Fixture")
    sh("git", "init", "-q", "--bare", str(mirror))
    sh("git", "init", "-q", "--bare", "--initial-branch=main", str(origin))
    for i in range(20):
        (work / f"same_{i:02d}.txt").write_text(f"base same {i}\n")
    for i in range(15):
        (work / f"diff_{i:02d}.txt").write_text(f"base diff {i}\n")
    for i in range(3):
        (work / f"gone_{i:02d}.txt").write_text(f"base gone {i}\n")
    led_dir = work / "infrastructure/state/ledger/events"
    led_dir.mkdir(parents=True)
    (led_dir / "SAME.jsonl").write_text('{"k":1}\n')
    (led_dir / "NEW.jsonl").write_text('{"k":1}\n')
    sh("git", "-C", str(work), "add", ".")
    sh("git", "-C", str(work), "commit", "-q", "-m", "seed")
    sh("git", "-C", str(work), "push", "-q", str(mirror), "HEAD:refs/remotes/origin/main")
    sh("git", "-C", str(work), "push", "-q", str(origin), "HEAD:refs/heads/main")
    sh("git", "-C", str(mirror), "repack", "-q", "-a", "-d")
    return work, mirror, origin


def count_cat_file(fn):
    """Run fn() while counting how many `git cat-file` subprocesses scratch_reap.git spawns."""
    real_git = sr.git
    calls = []

    def spy(repo, *a, **kw):
        if "cat-file" in a:
            calls.append(a)
        return real_git(repo, *a, **kw)

    sr.git = spy
    try:
        res = fn()
    finally:
        sr.git = real_git
    return res, calls


def t_clone_unlanded_batches_mirror_blob_checks(work: Path, mirror: Path, scr: Path) -> None:
    """clone_unlanded checks dirty files against the mirror in O(1) cat-file subprocesses while preserving every verdict."""
    c = scr / "batch_case"
    sh("git", "clone", "-q", "--shared", str(work), str(c))
    # Advance mirror with new content for same_*, SAME.jsonl, NEW.jsonl
    for i in range(20):
        (work / f"same_{i:02d}.txt").write_text(f"landed same {i}\n")
    led_dir = work / "infrastructure/state/ledger/events"
    (led_dir / "SAME.jsonl").write_text('{"k":1}\n{"k":2}\n{"k":3}\n')
    (led_dir / "NEW.jsonl").write_text('{"k":1}\n{"k":2}\n')
    sh("git", "-C", str(work), "add", ".")
    sh("git", "-C", str(work), "commit", "-q", "-m", "mirror advances")
    sh("git", "-C", str(work), "push", "-q", str(mirror), "HEAD:refs/remotes/origin/main")

    # Dirty the clone with 20 mirror-matching files, 15 locally modified files, 3 deleted files,
    # 1 mirror-held shard, 1 shard with an unlanded line, and 1 symlink.
    for i in range(20):
        (c / f"same_{i:02d}.txt").write_text(f"landed same {i}\n")
    for i in range(15):
        (c / f"diff_{i:02d}.txt").write_text(f"unlanded diff {i}\n")
    for i in range(3):
        (c / f"gone_{i:02d}.txt").unlink()
    (c / "infrastructure/state/ledger/events/SAME.jsonl").write_text('{"k":1}\n{"k":3}\n')
    (c / "infrastructure/state/ledger/events/NEW.jsonl").write_text('{"k":1}\n{"k":"only_here"}\n')
    os.symlink(str(c / "same_00.txt"), str(c / "link.txt"))

    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()
    (holds, _), calls = count_cat_file(lambda: sc.clone_unlanded(c))
    check(holds == ["20 dirty file(s)"],
          f"mirror-matching files and held shard excused; 15 edits + 3 deletions + 1 unlanded shard + 1 symlink kept: {holds}")
    check(len(calls) <= 2,
          f"clone_unlanded batches mirror blob checks in <=2 cat-file calls instead of 1 per file (got {len(calls)})")


def t_clone_unlanded_skips_unchecked_and_creating_clones(work: Path, mirror: Path, origin: Path, scr: Path) -> None:
    """clone_unlanded never reads an unchecked-out or actively creating clone as thousands of dirty files."""
    sr._MIRROR_TIPS = sc._MAIN_PRINTS = None
    sr._TRUE_TIP.clear()

    # 1) --no-checkout clone (no .git/index, no files outside .git)
    nc = scr / "no_checkout_clean"
    sh("git", "clone", "-q", "--shared", "--no-checkout", str(work), str(nc))
    (holds, _), calls = count_cat_file(lambda: sc.clone_unlanded(nc))
    check(holds == [], f"a clean --no-checkout clone reads no dirty files: {holds}")
    check(len(calls) == 0, f"a clean --no-checkout clone spawns 0 cat-file calls (got {len(calls)})")

    # 2) --no-checkout clone WITH an unpushed commit still reports that commit
    unpushed_env = {**os.environ, "GIT_AUTHOR_DATE": "1700009999 +0000", "GIT_COMMITTER_DATE": "1700009999 +0000"}
    unpushed = subprocess.run(
        ["git", "-C", str(nc), "commit-tree", "HEAD^{tree}", "-p", "HEAD", "-m", "unpushed on no-checkout"],
        check=True, capture_output=True, text=True, env=unpushed_env,
    ).stdout.strip()
    sh("git", "-C", str(nc), "update-ref", "HEAD", unpushed)
    holds_commit, _ = sc.clone_unlanded(nc)
    check("1 commit(s) on no remote" in holds_commit,
          f"an unpushed commit on a --no-checkout clone is still held: {holds_commit}")
    # Restore HEAD to mirror tip, then add a real working-tree file outside .git -> must report dirty
    sh("git", "-C", str(nc), "update-ref", "HEAD", "HEAD~1")
    (nc / "stray.txt").write_text("real stray file\n")
    holds_stray, _ = sc.clone_unlanded(nc)
    check(any("dirty file(s)" in h for h in holds_stray),
          f"a --no-checkout clone with a file outside .git still reads dirty: {holds_stray}")

    # 3) Normal checked-out clone (.git/index exists) with deleted files MUST stay dirty
    del_c = scr / "checked_out_deleted"
    sh("git", "clone", "-q", "--shared", str(work), str(del_c))
    (del_c / "diff_00.txt").unlink()
    (del_c / "diff_01.txt").unlink()
    holds_del, _ = sc.clone_unlanded(del_c)
    check(holds_del == ["2 dirty file(s)"],
          f"real deletions in a checked-out clone still read dirty: {holds_del}")

    # 4) Active creation flock vs stale lock file after a crash
    lk_c = scr / "lock_case"
    sh("git", "clone", "-q", "--shared", str(work), str(lk_c))
    (lk_c / "diff_00.txt").write_text("mid-checkout partial write\n")
    lock_file = lk_c / ".git" / "scratch_clone.creating.lock"
    holder = open(lock_file, "a+")
    try:
        fcntl.flock(holder.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        holds_locked, _ = sc.clone_unlanded(lk_c)
        check(holds_locked == [],
              f"a clone with an active scratch_clone.creating.lock flock reads clean while creating: {holds_locked}")
    finally:
        holder.close()
    # Lock file remains on disk (as after SIGKILL) with no live holder -> must NOT excuse dirty files
    holds_stale, _ = sc.clone_unlanded(lk_c)
    check(holds_stale == ["1 dirty file(s)"],
          f"a stale scratch_clone.creating.lock with no live flock holder still reads dirty: {holds_stale}")

    # 5) End-to-end race reproduction: scratch_clone.clone() interrupted during fetch & read-tree
    os.environ["RM_IDENTITY_FROM"] = str(work)
    sh("git", "-C", str(work), "push", "-q", str(origin), "HEAD:refs/heads/main")
    real_origin = sc.ORIGIN_URL
    real_sc_git = sc.git
    seen_during_fetch: list[tuple[list[str], int]] = []
    seen_during_checkout: list[tuple[list[str], int]] = []

    def spy_sc_git(*a, cwd=None, timeout=300):
        if a and a[0] == "fetch" and cwd is not None:
            (h, _), cc = count_cat_file(lambda: sc.clone_unlanded(Path(cwd)))
            seen_during_fetch.append((h, len(cc)))
        if a and a[0] == "read-tree" and cwd is not None:
            # Simulate a partial working tree file already on disk while read-tree is in flight
            (Path(cwd) / "diff_00.txt").write_text("partial\n")
            (h, _), cc = count_cat_file(lambda: sc.clone_unlanded(Path(cwd)))
            seen_during_checkout.append((h, len(cc)))
            (Path(cwd) / "diff_00.txt").unlink()
        return real_sc_git(*a, cwd=cwd, timeout=timeout)

    sc.ORIGIN_URL = str(origin)
    sc.git = spy_sc_git
    try:
        buf = io.StringIO()
        with redirect_stdout(buf):
            rc = sc.clone("guard race", "creating-race", checkout=True, sparse=[], fetch=True, dissociate=False)
        dest = Path(buf.getvalue().strip())
    finally:
        sc.ORIGIN_URL = real_origin
        sc.git = real_sc_git

    check(rc == 0 and dest.is_dir(), f"scratch_clone.clone succeeded: rc={rc} dest={dest}")
    check(seen_during_fetch == [([], 0)],
          f"clone_unlanded during scratch_clone fetch reads clean with 0 cat-file calls: {seen_during_fetch}")
    check(seen_during_checkout == [([], 0)],
          f"clone_unlanded during scratch_clone read-tree reads clean with 0 cat-file calls: {seen_during_checkout}")
    check(not (dest / ".git" / "scratch_clone.creating.lock").exists(),
          "scratch_clone.clone removes scratch_clone.creating.lock when done")


def main() -> int:
    try:
        work, mirror, origin = make_fixture(TMP)
        scr = TMP / "scratch" / "BENCH"
        scr.mkdir(parents=True, exist_ok=True)
        t_clone_unlanded_batches_mirror_blob_checks(work, mirror, scr)
        t_clone_unlanded_skips_unchecked_and_creating_clones(work, mirror, origin, scr)
        print("selftest_clone_unlanded_creating: %s" % ("FAIL " + ", ".join(FAILS) if FAILS else "OK"))
        return 1 if FAILS else 0
    finally:
        shutil.rmtree(TMP, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
