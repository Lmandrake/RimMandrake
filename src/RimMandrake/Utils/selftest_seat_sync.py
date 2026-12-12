#!/usr/bin/env python3
"""Selftest for seat_sync.py: throwaway bare origin + seat clone + peer clone, every refusal and every sync path."""
import os
import contextlib
import shlex
import time
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import seat_sync as S  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def sh(cwd, *a):
    return subprocess.run(list(a), cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def git(cwd, *a):
    return sh(cwd, "git", *a)


def write(repo, name, text):
    p = Path(repo) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)


def peer_push(peer, files: dict, msg="peer"):
    git(peer, "pull", "-q", "--ff-only", "origin", "main")
    for k, v in files.items():
        write(peer, k, v)
    git(peer, "add", "--", *files)
    git(peer, "commit", "-q", "-m", msg, "--", *files)
    git(peer, "push", "-q", "origin", "HEAD:main")


def run(repo, *extra):
    from io import StringIO
    import contextlib
    buf = StringIO()
    with contextlib.redirect_stdout(buf):
        rc = S.main(["--repo", repo, *extra])
    return rc, buf.getvalue()


def landed_twin_scenario(td):
    """RIMMANDRAKE_SKIP_LANDED_TWINS_PUBLISH_REPLAY_RESURRECTS_FILES: commits landed under other shas whose union-shard
    context differs read '+' to git cherry. Twin T1 touches a file origin later changed (so it is not equal at origin's
    tip); ledger-only L1 is landed while a later local ledger line is not. The sync must call T1 and L1 landed and
    refuse only on the one really unlanded commit, then level once that lands."""
    o, seat, peer = f"{td}/tw.git", f"{td}/tw_seat", f"{td}/tw_peer"
    sh(td, "git", "init", "-q", "--bare", "-b", "main", o)
    sh(td, "git", "clone", "-q", o, seat)
    shard = "infrastructure/state/ledger/events/S.jsonl"
    write(seat, ".gitattributes", "infrastructure/state/ledger/events/*.jsonl merge=union\n")
    write(seat, shard, "seed\n"); write(seat, "r.json", "r1\n")
    git(seat, "add", "--", ".gitattributes", shard, "r.json"); git(seat, "commit", "-qm", "init")
    git(seat, "push", "-q", "origin", "HEAD:main")
    sh(td, "git", "clone", "-q", o, peer)
    peer_push(peer, {shard: "seed\npeer line\n"}, "peer ledger")
    for repo, lines in ((seat, "seed\nT1 line\n"), (peer, "seed\npeer line\nT1 line\n")):
        write(repo, "r.json", "r2\n"); write(repo, shard, lines)
        git(repo, "commit", "-qm", "T1", "--", "r.json", shard)
    for repo, lines in ((seat, "seed\nT1 line\nL1 line\n"), (peer, "seed\npeer line\nT1 line\nL1 line\n")):
        write(repo, shard, lines); git(repo, "commit", "-qm", "L1", "--", shard)
    write(peer, "r.json", "r3\n"); git(peer, "commit", "-qm", "upstream edits r.json", "--", "r.json")
    git(peer, "push", "-q", "origin", "HEAD:main")
    write(seat, shard, "seed\nT1 line\nL1 line\nunlanded\n"); git(seat, "commit", "-qm", "U", "--", shard)
    git(seat, "fetch", "-q")
    check(git(seat, "cherry", "origin/main", "HEAD").count("+") == 3, "twin world: git cherry calls all three unlanded")
    rc, out = run(seat, "--no-fetch")
    check(rc == 1 and "U is NOT on origin/main" in out, "only the really unlanded commit refuses the sync: " + out[-200:])
    peer_push(peer, {shard: "seed\npeer line\nT1 line\nL1 line\nunlanded\n"}, "land U")
    git(seat, "fetch", "-q")
    rc, out = run(seat, "--no-fetch")
    check(rc == 0 and "SYNCED" in out, "with U landed the clone levels: " + out[-200:])
    check(any(" T1  [landed twin " in ln for ln in out.splitlines()), "the twin reads as landed twin: " + out[-300:])
    check(git(seat, "rev-parse", "HEAD") == git(seat, "rev-parse", "origin/main")
          and Path(seat, "r.json").read_text() == "r3\n", "HEAD equals origin/main and r.json holds upstream's edit")


def one_sync_at_a_time_scenario(repo):
    """2026-12-05 1:26 PM on SteveDesktop: rm-verified-pointer and rm-door-reads-refresh synced ~/rm/dispatch at once;
    one met the other's index.lock after its carry, put the file's old bytes back over the other's sync, and every sync
    after refused on that file for six hours. A sync of a clone waits while another sync of it holds the clone's lock."""
    import threading
    lock = S.sync_lock_path(S.Git(repo))
    holder = subprocess.Popen([sys.executable, "-c", "import fcntl,sys,time; f=open(sys.argv[1],'a'); "
                               "fcntl.flock(f, fcntl.LOCK_EX); print('held', flush=True); time.sleep(60)", lock],
                              stdout=subprocess.PIPE, text=True)
    try:
        check(holder.stdout.readline().strip() == "held", "a peer sync holds the clone's sync lock")
        out = []
        t = threading.Thread(target=lambda: out.append(run(repo)), daemon=True)
        t.start()
        t.join(1.5)
        check(t.is_alive() and not out, "a second sync of the same clone waits while the first holds the lock")
    finally:
        holder.kill()
        holder.wait()
    t.join(30)
    check(not t.is_alive() and out and out[0][0] == 0, "it syncs once the first ends: %r" % (out,))


def protected_reset_rehashes_no_file_scenario(td):
    """The overlay's protected paths are taken from the target in a fresh temp index, which holds no file's stat data: a
    refresh after that reset reads and hashes every tracked file (13 s for 75k files in the Dispatch tick's clone,
    2026-12-11). A clean filter that names each file it is given sees which files git read."""
    repo, log = os.path.join(td, "norehash"), os.path.join(td, "norehash.log")
    git(td, "init", "-q", "-b", "main", repo)
    git(repo, "config", "user.email", "t@example.invalid")
    git(repo, "config", "user.name", "t")
    git(repo, "config", "filter.seen.clean", "echo %f >> " + shlex.quote(log) + "; cat")
    write(repo, ".gitattributes", "*.txt filter=seen\n")
    for n in ("far.txt", "moved.txt", "overlaid.txt"):
        write(repo, n, "one\n")
    old = time.time() - 3600      # not racily clean: the real index trusts each file's stat data
    for n in ("far.txt", "moved.txt", "overlaid.txt"):
        os.utime(os.path.join(repo, n), (old, old))
    git(repo, "add", "-A")
    git(repo, "commit", "-q", "-m", "one")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, "moved.txt", "two\n")
    write(repo, "overlaid.txt", "two\n")
    git(repo, "commit", "-q", "-am", "two")
    target = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "-q", "--hard", head)
    write(repo, "overlaid.txt", "the pointer's bytes\n")
    os.utime(os.path.join(repo, "far.txt"), (old, old))
    open(log, "w").close()
    S.reset_keep(S.Git(repo), head, target, protected=["overlaid.txt"])
    seen = Path(log).read_text().split()
    check(git(repo, "rev-parse", "HEAD") == target and Path(repo, "moved.txt").read_text() == "two\n"
          and Path(repo, "overlaid.txt").read_text() == "the pointer's bytes\n"
          and git(repo, "diff", "--cached", "--name-only") == "",
          "a sync with a protected path moves HEAD, the index and the other files, and keeps that path's bytes")
    check("far.txt" not in seen, "a sync with a protected path reads no file the move leaves alone: %r" % seen)


def scan_repo(td, name):
    repo = str(Path(td, name))
    git(td, "init", "-q", "-b", "main", repo)
    git(repo, "config", "user.name", "test")
    git(repo, "config", "user.email", "test@example.invalid")
    write(repo, "seed", "seed\n")
    git(repo, "add", "seed")
    git(repo, "commit", "-qm", "seed")
    return repo


def plan_untracked_shared_decision(td):
    repo = scan_repo(td, "scan-untracked")
    write(repo, ".gitignore", "ignored\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-qm", "ignore")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, "ignored", "upstream\n")
    write(repo, "collision", "upstream\n")
    git(repo, "add", "-f", "ignored", "collision")
    git(repo, "commit", "-qm", "added")
    target = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", target)
    git(repo, "reset", "--keep", head)
    write(repo, "ignored", "local ignored bytes\n")
    try:
        p = S.plan(S.Git(repo))
        check(p["move"] == [], "plan ignores an ignored upstream-added collision")
    except S.Refused as e:
        check(False, "plan ignores an ignored upstream-added collision: " + str(e))
    Path(repo, "collision").mkdir()
    Path(repo, "collision/link").symlink_to("missing")
    try:
        S.plan(S.Git(repo))
    except S.UntrackedConflict as e:
        check(e.paths == ["collision/link"], "plan refuses an unhashable directory child")
    else:
        check(False, "plan refuses an unhashable directory child")


@contextlib.contextmanager
def capped_git_argv():
    """Inject E2BIG at the process boundary used by both direct helpers and Git.run."""
    real_run, real_popen = S.subprocess.run, S.subprocess.Popen

    def cap(cmd, *a, **kw):
        if isinstance(cmd, list) and len(cmd) > 1000:
            raise OSError(7, "Argument list too long")
        return real_run(cmd, *a, **kw)

    def cap_popen(cmd, *a, **kw):
        if isinstance(cmd, list) and len(cmd) > 1000:
            raise OSError(7, "Argument list too long")
        return real_popen(cmd, *a, **kw)

    S.subprocess.run, S.subprocess.Popen = cap, cap_popen
    try:
        yield
    finally:
        S.subprocess.run, S.subprocess.Popen = real_run, real_popen


def argv_cap_detects_unchunked(td):
    repo = scan_repo(td, "scan-argv")
    with capped_git_argv():
        try:
            # The realistic planted fault: omit the 500-path slices on a per-path Git.run call.
            S.Git(repo).lines("ls-files", "-z", "--", *[f"p{i}" for i in range(1200)])
        except OSError as e:
            check(e.errno == 7, "argv cap catches an unchunked Git.run call")
        else:
            check(False, "argv cap catches an unchunked Git.run call")


def immutable_diff_is_shared_but_live_bytes_are_fresh(td):
    repo = scan_repo(td, "scan-diffs")
    write(repo, ".gitattributes", "*.jsonl merge=union\n")
    write(repo, "s.jsonl", "seed\n")
    write(repo, "same", "old\n")
    git(repo, "add", ".gitattributes", "s.jsonl", "same")
    git(repo, "commit", "-qm", "base")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, "s.jsonl", "seed\nupstream\n")
    write(repo, "same", "target\n")
    git(repo, "commit", "-qam", "target")
    target = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", target)
    git(repo, "reset", "--keep", head)
    write(repo, "s.jsonl", "seed\nours\n")
    write(repo, "same", "target\n")
    g = S.Git(repo)
    calls, real = [], g.run

    def traced(*a, **kw):
        calls.append(a)
        return real(*a, **kw)

    g.run = traced
    p = S.plan(g)
    with open(Path(repo, "s.jsonl"), "a") as f:
        f.write("late\n")
    S.apply(g, p, "test")
    diffs = sum(a[0] == "diff" and head in a and target in a for a in calls)
    adds = sum(a[0] == "add" for a in calls)
    check(diffs == 1 and adds == 0,
          f"one immutable diff and no redundant git add: diffs={diffs}, adds={adds}")
    check(Path(repo, "s.jsonl").read_text() == "seed\nupstream\nours\nlate\n"
          and git(repo, "rev-parse", "HEAD") == target and git(repo, "diff", "--cached", "--name-only") == "",
          "sharing immutable reads preserves late appends, target HEAD and clean index")


def dirty_merge_batches_objects_and_hashes(td):
    repo = scan_repo(td, "scan-batch")
    paths = [f"f{i}" for i in range(5)]
    base = "one\ntwo\nthree\nfour\nfive\n"
    target_text = "one\ntwo\nthree\nfour\nupstream\n"
    ours = "ours\ntwo\nthree\nfour\nfive\n"
    for p in paths:
        write(repo, p, base + p + "\n")
    git(repo, "add", *paths)
    git(repo, "commit", "-qm", "base")
    head = git(repo, "rev-parse", "HEAD")
    for p in paths:
        write(repo, p, target_text + p + "\n")
    git(repo, "commit", "-qam", "target")
    target = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", target)
    git(repo, "reset", "--keep", head)
    for p in paths:
        write(repo, p, (target_text if p == "f4" else ours) + p + "\n")
    from math import isfinite
    from unittest.mock import Mock, patch
    real_popen = S.subprocess.Popen

    def hang_merge_file(cmd, *a, **kw):
        if "merge-file" not in cmd:
            return real_popen(cmd, *a, **kw)

        def communicate(input=None, timeout=None):
            if timeout is not None and isfinite(timeout) and timeout > 0:
                raise subprocess.TimeoutExpired(cmd, timeout)
            return b"", b""

        return Mock(pid=123, returncode=0, communicate=communicate)

    with patch.object(S.subprocess, "Popen", hang_merge_file), patch.object(S.os, "killpg"):
        rc, out = run(repo, "--no-fetch", "--dry-run")
    check(rc == 1 and "REFUSED:" in out and "merge-file" in out and "timed out" in out,
          "a merge-file wait has a finite deadline and expiry is a named refusal: " + out.strip())

    calls, reads = [], []
    real_popen, real_read = S.subprocess.Popen, S._read_wt

    def traced(cmd, *a, **kw):
        calls.append(cmd)
        return real_popen(cmd, *a, **kw)

    def read(g, p):
        reads.append(p)
        return real_read(g, p)

    g = S.Git(repo)
    with patch.object(S.subprocess, "Popen", traced), patch.object(S, "_read_wt", read):
        items, stuck = S.dirty_merges(g, head, target, [])
        preview_reads = list(reads)
        park = Path(td, "batch-park")
        park.mkdir()
        for item in items:
            S._carry(g, item, park)
    hashes = sum("hash-object" in cmd for cmd in calls)
    blobs = sum("cat-file" in cmd for cmd in calls)
    check(hashes == 1 and blobs == 1 and "f4" not in preview_reads,
          f"dirty merges batch hashes and immutable blobs and defer reads: hashes={hashes}, blobs={blobs}, reads={preview_reads}")
    check(not stuck and len(items) == 5 and all(Path(repo, p).read_text() ==
          ((target_text if p == "f4" else "ours\ntwo\nthree\nfour\nupstream\n") + p + "\n") for p in paths),
          "batched dirty merge preserves every clean merge and already-upstream file")


def untrack_reads_only_ancestor_ignores(td):
    repo = scan_repo(td, "scan-ignores")
    for p, text in {".gitignore": "*.root\n", "near/.gitignore": "*.log\n!keep.log\n",
                    "far/.gitignore": "*\n", "near/drop.log": "ours\n", "near/keep.log": "keep\n",
                    "near/raw.root": "root\n", "far/other": "unrelated\n"}.items():
        write(repo, p, text)
    git(repo, "add", "-f", ".gitignore", "near/.gitignore", "far/.gitignore", "near/drop.log", "near/keep.log", "near/raw.root", "far/other")
    git(repo, "commit", "-qm", "base")
    head = git(repo, "rev-parse", "HEAD")
    git(repo, "rm", "--cached", "near/drop.log", "near/keep.log", "near/raw.root")
    git(repo, "commit", "-qm", "untrack")
    target = git(repo, "rev-parse", "HEAD")
    for p in ("near/drop.log", "near/keep.log", "near/raw.root"):
        Path(repo, p).unlink()
    git(repo, "reset", "--keep", head)
    from unittest.mock import patch
    real = S.subprocess.Popen
    calls = []

    def traced(cmd, *a, **kw):
        calls.append(cmd)
        return real(cmd, *a, **kw)

    with patch.object(S.subprocess, "Popen", traced):
        kept = S.untracked_upstream(S.Git(repo), head, target)
    full = sum("ls-tree" in cmd and "--" not in cmd for cmd in calls)
    blobs = sum("cat-file" in cmd for cmd in calls)
    check(full == 0 and blobs == 1, f"untrack scopes ancestor ignores and batches blobs: full scans={full}, blobs={blobs}")
    check(kept == ["near/drop.log", "near/raw.root"], "ancestor ignore lookup preserves nested negation and root rules")


def landed_twin_batches_history(td):
    repo = scan_repo(td, "scan-twins")
    write(repo, ".gitattributes", "*.jsonl merge=union\n")
    write(repo, "s.jsonl", "seed\n")
    write(repo, "code", "old\n")
    git(repo, "add", ".gitattributes", "s.jsonl", "code")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    write(repo, "code", "landed\n")
    write(repo, "s.jsonl", "seed\nours\n")
    git(repo, "commit", "-qam", "local")
    local = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "--keep", base)
    write(repo, "s.jsonl", "seed\npeer\n")
    git(repo, "commit", "-qam", "peer")
    write(repo, "code", "landed\n")
    write(repo, "s.jsonl", "seed\npeer\nours\n")
    git(repo, "commit", "-qam", "twin")
    twin = git(repo, "rev-parse", "HEAD")
    for i in range(8):
        write(repo, "code", f"later{i}\n")
        git(repo, "commit", "-qam", f"later{i}")
    up = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "--keep", local)
    g = S.Git(repo)
    calls, real = [], g.run

    def traced(*a, **kw):
        calls.append(a)
        return real(*a, **kw)

    g.run = traced
    rows = list(S._local_commits(g, local, up))
    patches = sum(a[0] == "patch-id" for a in calls)
    metadata = sum(a[0] == "show" and "-s" in a or a[0] == "rev-list" and "--parents" in a for a in calls)
    check(patches <= 2 and metadata == 0,
          f"twin inspection batches candidate patch ids and local metadata: patch-id={patches}, metadata={metadata}")
    check(len(rows) == 1 and rows[0]["how"] == f"landed twin {twin[:10]}",
          "batched history proves a twin even after upstream edits its file")


def shard_merge_avoids_repeated_splits_and_chunk_copies(td):
    from unittest.mock import patch
    splits, copies = [], []

    class Counted(bytes):
        def splitlines(self, *a, **kw):
            splits.append(len(self))
            return super().splitlines(*a, **kw)

    class Chunk(bytes):
        def __radd__(self, left):
            copies.append(len(left) + len(self))
            return bytes(left) + bytes(self)

    target = Counted(b"seed\npeer\n")
    result = S.union_merge(b"seed\nours\n", b"seed\n", target)
    check(result == b"seed\npeer\nours\n" and len(splits) == 1,
          f"union_merge splits upstream once, preserving order: splits={len(splits)}")
    splits.clear()
    full = Path(td, "large.jsonl")
    before = b"x\n" * (2 * 1024 * 1024)
    merged = Counted(before + b"peer\n")
    full.write_bytes(before)
    inode, read = full.stat().st_ino, S.os.read
    g = type("G", (), {"repo": td})()
    it = {"path": "large.jsonl", "union": True, "base": "B", "blob": "T"}
    park = Path(td, "shard-park")
    park.mkdir()
    with patch.object(S, "_blob", lambda _g, sha: b""), \
            patch.object(S, "union_merge", lambda *a: merged), \
            patch.object(S.os, "read", lambda *a: Chunk(read(*a))):
        S._carry(g, it, park)
        carry_splits = len(splits)
        with full.open("ab") as f:
            f.write(b"late\n")
        undone = S._uncarry(g, it, park)
    check(carry_splits == 0 and not copies,
          f"whole shard carry skips a tail scan and joins read chunks: splits={carry_splits}, concatenated bytes={sum(copies)}")
    check(undone and full.read_bytes() == before + b"late\n" and full.stat().st_ino == inode,
          "large-shard carry and undo preserve the inode and late append")


def plan_sees_index_only_changes(td):
    repo = scan_repo(td, "scan-index")
    write(repo, ".gitattributes", "*.jsonl merge=union\n")
    write(repo, "s.jsonl", "seed\n")
    git(repo, "add", ".gitattributes", "s.jsonl")
    git(repo, "commit", "-qm", "base")
    head = git(repo, "rev-parse", "HEAD")
    write(repo, "s.jsonl", "seed\npeer\n")
    git(repo, "commit", "-qam", "target")
    target = git(repo, "rev-parse", "HEAD")
    git(repo, "update-ref", "refs/remotes/origin/main", target)
    git(repo, "reset", "--keep", head)
    git(repo, "rm", "--cached", "s.jsonl")
    index = git(repo, "write-tree")
    rc, out = run(repo, "--no-fetch", "--dry-run")
    check(rc == 1 and "s.jsonl" in out and "WOULD SYNC" not in out,
          "dry-run refuses an index-only shard deletion: " + out.strip())
    check(git(repo, "rev-parse", "HEAD") == head and git(repo, "write-tree") == index
          and Path(repo, "s.jsonl").read_text() == "seed\n",
          "index-only refusal preserves HEAD, staged deletion and file")

    git(repo, "reset", "-q", "HEAD", "--", "s.jsonl")
    write(repo, "s.jsonl", "index-only third version\n")
    git(repo, "add", "s.jsonl")
    write(repo, "s.jsonl", "seed\n")
    index = git(repo, "write-tree")
    rc, out = run(repo, "--no-fetch", "--dry-run")
    check(rc == 1 and "s.jsonl" in out and "WOULD SYNC" not in out,
          "dry-run refuses an index-only third blob: " + out.strip())
    check(git(repo, "rev-parse", "HEAD") == head and git(repo, "write-tree") == index
          and Path(repo, "s.jsonl").read_text() == "seed\n",
          "index-only third-blob refusal preserves HEAD, index and file")

def sync_ref_writes_retry_lock_contention(td):
    from unittest.mock import patch

    class Git:
        def __init__(self):
            self.calls = []

        def ok(self, *a):
            return False

        def run(self, *a, **kw):
            self.calls.append(a)
            if a[0] in ("branch", "update-ref") and sum(c[0] == a[0] for c in self.calls) == 1:
                raise S.Refused("cannot lock ref: peer holds a transient lock")
            return "displaced\n" if a[0] == "rev-parse" else ""

    with patch.object(S.time, "sleep", lambda _: None), patch.object(S, "reset_merging", lambda *a, **kw: ""):
        g = Git()
        try:
            S.apply(g, {"local": [("local", "landed")], "head": "HEAD", "up": "UP", "move": [], "keep": []}, "test")
        except S.Refused:
            pass
        check(sum(a[0] == "branch" for a in g.calls) == 2, "backup branch retries a transient ref lock")
        g = Git()
        try:
            S._check_displaced(g, "old", "target")
        except S.Refused as e:
            check("kept at refs/rm-rescued/displaced" in str(e)
                  and sum(a[0] == "update-ref" for a in g.calls) == 2,
                  "displaced commit is pinned after a transient ref lock: " + str(e))
        else:
            check(False, "displaced commit rescue is reported")


def landed_twin_bounds_large_path_argv(td):
    repo = scan_repo(td, "scan-large-twin")
    paths = [f"many/p{i:04d}.txt" for i in range(1200)]
    binary = {paths[i] for i in (499, 500, 999, 1000)}
    write(repo, ".gitattributes", "*.jsonl merge=union\n")
    write(repo, "s.jsonl", "seed\n")
    for p in paths:
        write(repo, p, "old\0\n" if p in binary else "old\n")
    git(repo, "add", ".")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    for p in paths:
        write(repo, p, "landed\0\n" if p in binary else "landed\n")
    write(repo, "s.jsonl", "seed\nours\n")
    git(repo, "commit", "-qam", "local")
    local = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "--keep", base)
    write(repo, "s.jsonl", "seed\npeer\n")
    git(repo, "commit", "-qam", "peer")
    for p in paths:
        write(repo, p, "landed\0\n" if p in binary else "landed\n")
    write(repo, "s.jsonl", "seed\npeer\nours\n")
    git(repo, "commit", "-qam", "twin")
    twin = git(repo, "rev-parse", "HEAD")
    write(repo, paths[0], "later\n")
    git(repo, "commit", "-qam", "later")
    up = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "--keep", local)
    with capped_git_argv():
        try:
            found = S.landed_twin(S.Git(repo), up, local)
        except OSError as e:
            check(False, f"large twin pathspec is bounded: {e}")
        else:
            check(found == twin, "large twin pathspec is bounded and preserves whole-commit patch identity")

    git(repo, "reset", "--keep", base)
    write(repo, paths[-1], "another base\n")
    write(repo, "s.jsonl", "seed\npeer\n")
    git(repo, "commit", "-qam", "different prior patch")
    for p in paths:
        write(repo, p, "landed\0\n" if p in binary else "landed\n")
    write(repo, "s.jsonl", "seed\npeer\nours\n")
    git(repo, "commit", "-qam", "same resulting bytes, different last-path patch")
    wrong = git(repo, "rev-parse", "HEAD")
    with capped_git_argv():
        try:
            found = S.landed_twin(S.Git(repo), wrong, local)
        except OSError as e:
            check(False, f"large twin rejection is bounded: {e}")
        else:
            check(found is None, "large twin proof checks the last path's patch as well as resulting bytes")

def helpers_use_group_and_roundtrip_non_utf8(td):
    repo = scan_repo(td, "scan-helpers")
    odd = os.fsdecode(b"odd-\xff.log")
    write(repo, ".gitignore", "*.log\n")
    write(repo, odd, "local bytes\n")
    git(repo, "add", "-f", ".gitignore", odd)
    git(repo, "commit", "-qm", "base")
    head = git(repo, "rev-parse", "HEAD")
    git(repo, "rm", "-q", "--cached", odd)
    git(repo, "commit", "-qm", "untrack")
    up = git(repo, "rev-parse", "HEAD")
    git(repo, "reset", "--keep", head)
    git(repo, "update-ref", "refs/remotes/origin/main", head)
    from unittest.mock import patch
    calls, real = [], S._run_group

    def traced(cmd, *a, **kw):
        calls.append((cmd, kw))
        return real(cmd, *a, **kw)

    with patch.object(S, "_run_group", traced):
        try:
            kept = S.untracked_upstream(S.Git(repo), head, up)
        except UnicodeError as e:
            kept = None
            check(False, "upstream ignore check roundtrips non-UTF-8 names: " + str(e))
        else:
            check(kept == [odd], "upstream ignore check roundtrips non-UTF-8 names")
        merged = S.merge3(b"ours\ntwo\nthree\n", b"one\ntwo\nthree\n", b"one\ntwo\ntheirs\n")
        rc, out = run(repo, "--no-fetch", "--dry-run")
    expected = ("init", "check-ignore", "merge-file", "--show-toplevel")
    seen = [tag for tag in expected if any(tag in cmd and kw.get("env", {}).get("GIT_OPTIONAL_LOCKS") == "0"
                                         for cmd, kw in calls)]
    check(len(seen) == len(expected), f"every helper uses the timed process group and git environment: seen={seen}")
    check(merged == b"ours\ntwo\ntheirs\n" and rc == 0 and "IN SYNC" in out,
          "bounded helper calls preserve merging and clone discovery")

    def hung_discovery(cmd, *a, **kw):
        if "--show-toplevel" in cmd:
            raise subprocess.TimeoutExpired(cmd, 0.01)
        return real(cmd, *a, **kw)

    with patch.object(S, "_run_group", hung_discovery):
        rc, out = run(repo, "--no-fetch", "--dry-run")
    check(rc == 1 and "REFUSED:" in out and "timed out" in out,
          "a discovery timeout is a named refusal: " + out.strip())

def main() -> int:
    with tempfile.TemporaryDirectory() as td:
        os.environ["HOME"] = td
        for k, v in {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
                     "GIT_COMMITTER_EMAIL": "t@t", "GIT_CONFIG_GLOBAL": "/dev/null"}.items():
            os.environ[k] = v
        o, seat, peer = f"{td}/o.git", f"{td}/bench", f"{td}/peer"
        sh(td, "git", "init", "-q", "--bare", "-b", "main", o)
        sh(td, "git", "clone", "-q", o, seat)
        write(seat, "a.txt", "a1\n"); write(seat, "b.txt", "b1\n")
        git(seat, "add", "--", "a.txt", "b.txt"); git(seat, "commit", "-q", "-m", "init"); git(seat, "push", "-q", "origin", "HEAD:main")
        sh(td, "git", "clone", "-q", o, peer)

        rc, out = run(seat)
        check(rc == 0 and "IN SYNC" in out, "level clone reports IN SYNC")

        # land.sh -m shape: the seat's dirty a.txt was published from elsewhere with the same bytes
        write(seat, "a.txt", "a2\n"); write(seat, "dirty_unrelated.txt", "x\n")
        write(seat, "b.txt", "b-mine\n")                       # unrelated dirty tracked file upstream does not touch
        peer_push(peer, {"a.txt": "a2\n"}, "land a2")
        rc, out = run(seat)
        check(rc == 0 and "SYNCED" in out, "-m landing: dirty path holding upstream bytes syncs")
        check(git(seat, "rev-parse", "HEAD") == git(seat, "rev-parse", "origin/main"), "HEAD now equals origin/main")
        check(Path(seat, "b.txt").read_text() == "b-mine\n", "an unrelated dirty tracked file is untouched")
        check(Path(seat, "dirty_unrelated.txt").exists(), "an unrelated untracked file is untouched")
        check("a.txt" not in git(seat, "status", "--porcelain"), "the landed path reads clean")

        # dirty path upstream changes with OTHER bytes -> refused, nothing moves
        write(seat, "a.txt", "a-mine\n")
        peer_push(peer, {"a.txt": "a3\n"}, "a3")
        before = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat)
        check(rc == 1 and "REFUSED" in out and "a.txt" in out, "conflicting dirty path is refused and named")
        check(git(seat, "rev-parse", "HEAD") == before and Path(seat, "a.txt").read_text() == "a-mine\n",
              "a refusal changes nothing")
        write(seat, "a.txt", "a3\n")
        rc, out = run(seat)
        check(rc == 0, "same path syncs once it holds upstream bytes")

        # SEAT_SYNC_FIX_DELETE_MATCHES_UPSTREAM: the Designer's land.sh -m landed result.json's deletion from a temp
        # index; this clone still holds the delete as a dirty change. Unstaged and staged, it is already upstream.
        for staged in (False, True):
            write(seat, "r.json", "r\n"); git(seat, "add", "--", "r.json"); git(seat, "commit", "-qm", "r")
            git(seat, "push", "-q", "origin", "HEAD:main")
            git(seat, "rm", "-q", "--", "r.json") if staged else os.remove(Path(seat, "r.json"))
            git(peer, "pull", "-q", "--ff-only", "origin", "main"); git(peer, "rm", "-q", "--", "r.json")
            git(peer, "commit", "-qm", "land r.json delete"); git(peer, "push", "-q", "origin", "HEAD:main")
            rc, out = run(seat)
            check(rc == 0 and "SYNCED" in out, "a dirty delete upstream also made syncs (staged=%s): %s" % (staged, out))
            check(git(seat, "rev-parse", "HEAD") == git(seat, "rev-parse", "origin/main"), "HEAD now equals origin/main")
            check(not Path(seat, "r.json").exists() and "r.json" not in git(seat, "status", "--porcelain"),
                  "the deleted path is absent and reads clean")
            check(Path(seat, "b.txt").read_text() == "b-mine\n", "the unrelated dirty file still survives")
        # a dirty delete of a path upstream MODIFIED is a real overlap: refused, nothing moves
        write(seat, "r.json", "r\n"); git(seat, "add", "--", "r.json"); git(seat, "commit", "-qm", "r")
        git(seat, "push", "-q", "origin", "HEAD:main")
        os.remove(Path(seat, "r.json"))
        peer_push(peer, {"r.json": "r2\n"}, "r2")
        before = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat)
        check(rc == 1 and "r.json" in out and git(seat, "rev-parse", "HEAD") == before and not Path(seat, "r.json").exists(),
              "a dirty delete against upstream's edit is refused and changes nothing")
        write(seat, "r.json", "r2\n")
        rc, out = run(seat)
        check(rc == 0, "it syncs once the path holds upstream's bytes")

        # a peer's live hunk upstream also moved, away from upstream's lines -> carried in place
        write(seat, "m.txt", "1\n2\n3\n4\n5\n6\n7\n8\n9\n")
        git(seat, "add", "m.txt"); git(seat, "commit", "-qm", "m"); git(seat, "push", "-q", "origin", "HEAD:main")
        write(seat, "m.txt", "1\n2\n3\n4\n5\n6\n7\n8\nPEER\n")
        peer_push(peer, {"m.txt": "ORIGIN\n2\n3\n4\n5\n6\n7\n8\n9\n"}, "m2")
        rc, out = run(seat)
        check(rc == 0 and "SYNCED" in out, "a dirty file that merges cleanly does not stop the sync")
        check(Path(seat, "m.txt").read_text() == "ORIGIN\n2\n3\n4\n5\n6\n7\n8\nPEER\n", "both sides kept in the file")
        check("+PEER" in git(seat, "diff", "HEAD") and "-1\n" not in git(seat, "diff", "HEAD"), "only the peer's hunk is dirty")
        write(seat, "m.txt", "ORIGIN\n2\n3\n4\n5\n6\n7\n8\n9\n")

        # land.sh sha shape: a local commit replayed upstream (patch-equivalent duplicate)
        write(seat, "c.txt", "c1\n"); git(seat, "add", "--", "c.txt"); git(seat, "commit", "-q", "-m", "c1", "--", "c.txt")
        local = git(seat, "rev-parse", "HEAD")
        peer_push(peer, {"d.txt": "d\n"}, "unrelated upstream")
        git(peer, "fetch", "-q", seat, local); git(peer, "cherry-pick", local); git(peer, "push", "-q", "origin", "HEAD:main")
        rc, out = run(seat)
        check(rc == 0 and "patch-equivalent" in out and "backup branch" in out, "patch-equivalent local commit syncs with backup")
        check(git(seat, "rev-parse", "HEAD") == git(seat, "rev-parse", "origin/main"), "duplicate is gone from main")
        check(any(b.strip().startswith("backup/") for b in git(seat, "branch", "--list", "backup/*").splitlines()),
              "backup branch keeps the original")

        # a local commit NOT upstream -> refused
        write(seat, "e.txt", "e\n"); git(seat, "add", "--", "e.txt"); git(seat, "commit", "-q", "-m", "e only here", "--", "e.txt")
        peer_push(peer, {"f.txt": "f\n"}, "f")
        before = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat)
        check(rc == 1 and "NOT on origin/main" in out, "unpublished local commit is refused")
        check(git(seat, "rev-parse", "HEAD") == before, "refusal leaves the local commit in place")
        git(peer, "fetch", "-q", seat, before); git(peer, "cherry-pick", before); git(peer, "push", "-q", "origin", "HEAD:main")
        run(seat)

        # untracked file where upstream adds one
        write(seat, "g.txt", "g\n")
        peer_push(peer, {"g.txt": "g\n"}, "g")
        rc, out = run(seat)
        check(rc == 0 and "moved" in out and Path(seat, "g.txt").read_text() == "g\n", "identical untracked copy is moved aside")
        write(seat, "h.txt", "mine\n")
        peer_push(peer, {"h.txt": "theirs\n"}, "h")
        rc, out = run(seat)
        check(rc == 1 and "h.txt" in out and Path(seat, "h.txt").read_text() == "mine\n", "different untracked file is refused")
        os.remove(Path(seat, "h.txt")); run(seat)

        # upstream STOPS TRACKING a dir (git rm --cached + .gitignore): the files stay on disk here,
        # a local edit to one of them survives, and a real upstream delete still deletes
        peer_push(peer, {"T/x.html": "x\n", "T/y.json": "y\n", "T/z.decisions.json": "z\n", "gone.txt": "g\n"}, "T")
        run(seat)
        write(seat, "T/y.json", "y-mine\n")
        git(peer, "pull", "-q", "--ff-only", "origin", "main")
        write(peer, "T/.gitignore", "*\n!*/\n!/.gitignore\n!*.decisions.json\n")
        git(peer, "rm", "-q", "--cached", "--", "T/x.html", "T/y.json")
        git(peer, "rm", "-q", "--", "gone.txt")
        git(peer, "add", "--", "T/.gitignore")
        git(peer, "commit", "-q", "-m", "untrack T")
        git(peer, "push", "-q", "origin", "HEAD:main")
        rc, out = run(seat)
        check(rc == 0 and "stopped tracking kept on disk" in out, "stop-tracking commit syncs and says it kept files")
        check(git(seat, "rev-parse", "HEAD") == git(seat, "rev-parse", "origin/main"), "HEAD equals origin/main after untrack")
        check(Path(seat, "T/x.html").read_text() == "x\n", "an untracked-upstream file stays on disk")
        check(Path(seat, "T/y.json").read_text() == "y-mine\n", "a local edit to an untracked-upstream file survives")
        check(not Path(seat, "gone.txt").exists(), "a real upstream delete still deletes")
        check("T/" not in git(seat, "status", "--porcelain"), "the kept files read as ignored, not dirty")
        check(not list(Path(seat, ".git").glob("rm-untrack-keep-*")), "the aside dir is cleaned up")

        # the stop-tracking check itself fails (check-ignore exit 128): refuse, delete nothing. Before
        # 2026-10-26 a failed check read as "nothing to keep" and reset --keep deleted the files.
        peer_push(peer, {"U/k.html": "k\n"}, "U")
        run(seat)
        git(peer, "pull", "-q", "--ff-only", "origin", "main")
        write(peer, "U/.gitignore", "*.html\n")
        git(peer, "rm", "-q", "--cached", "--", "U/k.html")
        git(peer, "add", "--", "U/.gitignore")
        git(peer, "commit", "-q", "-m", "untrack U")
        git(peer, "push", "-q", "origin", "HEAD:main")
        real_group = S._run_group

        def blind(cmd, *a, **kw):
            if "check-ignore" in cmd:
                return subprocess.CompletedProcess(cmd, 128, stdout="", stderr="fatal: stub")
            return real_group(cmd, *a, **kw)
        S._run_group = blind
        before = git(seat, "rev-parse", "HEAD")
        try:
            rc, out = run(seat)
        finally:
            S._run_group = real_group
        check(rc == 1 and "check-ignore" in out, "a failed stop-tracking check refuses the sync")
        check(git(seat, "rev-parse", "HEAD") == before and Path(seat, "U/k.html").is_file()
              and Path(seat, "U/k.html").read_text() == "k\n",
              "the refusal deletes nothing")
        rc, out = run(seat)
        check(rc == 0 and Path(seat, "U/k.html").is_file() and Path(seat, "U/k.html").read_text() == "k\n", "with the check working it syncs and keeps the file")

        # upstream adds more files than one argv can carry: every per-path git call must be chunked.
        # Before 2026-10-26 the untracked-collision check passed ALL added paths to one `ls-files`,
        # so a big landing (thousands of files) crashed ./sync with E2BIG. Simulated with a low limit.
        many = {f"M/f{i:04d}.txt": f"{i}\n" for i in range(1200)}
        peer_push(peer, many, "many")

        with capped_git_argv():
            try:
                rc, out = run(seat)
            except OSError as e:
                rc, out = -1, f"crashed: {e}"
        check(rc == 0 and "SYNCED" in out and Path(seat, "M/f1199.txt").is_file(),
              f"a landing of 1200 added files syncs with per-call argv capped ({out.strip()[-80:]})")

        # literal pathspecs: upstream adds `G/a[b].txt`; an unrelated untracked `G/ab.txt` here is not that path
        # (as a glob, `a[b].txt` matches `ab.txt`, and the sync refused over a file upstream never touches)
        write(seat, "G/ab.txt", "mine, unrelated\n")
        peer_push(peer, {"G/a[b].txt": "upstream\n"}, "bracket name")
        rc, out = run(seat)
        check(rc == 0 and "SYNCED" in out and Path(seat, "G/a[b].txt").read_text() == "upstream\n"
              and Path(seat, "G/ab.txt").read_text() == "mine, unrelated\n",
              f"a bracketed upstream path is matched literally, not as a glob ({out.strip()[-120:]})")

        # wrong branch / dry run
        git(seat, "checkout", "-q", "-b", "side")
        rc, out = run(seat)
        check(rc == 1 and "not main" in out, "a non-main branch is refused")
        git(seat, "checkout", "-q", "main")
        peer_push(peer, {"i.txt": "i\n"}, "i")
        before = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat, "--dry-run")
        check(rc == 0 and "WOULD SYNC" in out and git(seat, "rev-parse", "HEAD") == before, "dry run changes nothing")
        shard = "infrastructure/state/ledger/events/SEAT.jsonl"
        run(seat)
        peer_push(peer, {shard: "base\n"}, "shard")
        run(seat)
        write(seat, shard, "base\nmine\n")
        git(seat, "commit", "-q", "-m", "ledger", "--", shard)
        peer_push(peer, {shard: "base\nmine\ntheirs\n"}, "shard landed by union")
        rc, out = run(seat)
        check(rc == 0 and Path(seat, shard).read_text() == "base\nmine\ntheirs\n", "a shard whose lines are all upstream syncs: " + out[-160:])
        write(seat, shard, "base\nmine\ntheirs\nunpublished\n")
        git(seat, "commit", "-q", "-m", "ledger two", "--", shard)
        peer_push(peer, {shard: "base\nmine\ntheirs\nmore\n"}, "other line")
        rc, out = run(seat)
        check(rc == 1 and "NOT on origin/main" in out, "a shard line not upstream is still refused")
        sha = git(seat, "rev-parse", "--short", "HEAD")
        rc, out = run(seat, "--dry-run", "--superseded", "0000000")
        check(rc == 1, "another commit's name frees nothing")
        for bad in ("", sha[:1]):
            rc, out = run(seat, "--dry-run", "--superseded", bad)
            check(rc == 1 and "does not name exactly one commit" in out, "--superseded %r frees nothing: %s" % (bad, out[-120:]))
        superseded_head = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat, "--superseded", sha)
        check(rc == 0 and "unpublished" not in Path(seat, shard).read_text() and "named superseded" in out, "a named commit goes: " + out[-120:])
        backup_tips = git(seat, "for-each-ref", "--format=%(objectname)", "refs/heads/backup/").splitlines()
        check(superseded_head in backup_tips, "a backup branch points to the superseded commit")

        # PUBLISH_EDGES_FIX_MODE_GLOB_DLL_RESET: a chmod-only local commit changes no blob; it is NOT already upstream
        run(seat, "--superseded", sha) if rc else None
        peer_push(peer, {"x.txt": "x\n"}, "x")
        run(seat)
        os.chmod(Path(seat, "x.txt"), 0o755)
        git(seat, "commit", "-q", "-m", "chmod only", "--", "x.txt")
        peer_push(peer, {"y.txt": "y\n"}, "unrelated upstream")
        before = git(seat, "rev-parse", "HEAD")
        rc, out = run(seat)
        check(rc == 1 and "NOT on origin/main" in out and "x.txt" in out, "a mode-only local commit is refused: " + out[-160:])
        check(git(seat, "rev-parse", "HEAD") == before and os.stat(Path(seat, "x.txt")).st_mode & 0o100,
              "the mode-only commit and the mode stay")

        # BENCHSHARD_DIAGNOSE_SAME_EVENTS_NEW_ORDER: landing put a peer's line BEFORE ours upstream. Appending the
        # missing line after ours left the shard holding HEAD's lines in another order: dirty, blocking restarts.
        run(seat, "--superseded", git(seat, "rev-parse", "--short", "HEAD"))
        peer_push(peer, {".gitattributes": "infrastructure/state/ledger/events/*.jsonl merge=union\n"}, "union")
        run(seat)
        c = Path(seat, shard).read_text()
        write(seat, shard, c + "ours\n")
        git(seat, "commit", "-q", "-m", "ours", "--", shard)
        peer_push(peer, {shard: c + "peer\nours\n"}, "landed after a peer's line")
        with open(Path(seat, shard), "a") as f:
            f.write("unlanded\n")
        torn = Path(seat, ".git", S.PARK_DIR, "dead", S.REORDER_PARK, "x.jsonl")
        torn.parent.mkdir(parents=True)
        torn.write_bytes(b"lost\n")
        rc, out = run(seat)
        check(rc == 1 and "died mid-write" in out, "a rewrite that died mid-write blocks the next carry: " + out[-120:])
        torn.unlink()
        ino = os.stat(Path(seat, shard)).st_ino
        rc, out = run(seat)
        check(rc == 0 and Path(seat, shard).read_text() == c + "peer\nours\nunlanded\n",
              "a shard landed in another order syncs to upstream's order plus the unlanded line: " + out[-160:])
        diff = git(seat, "diff", "-U0", "HEAD", "--", shard).splitlines()
        check([d for d in diff if d[:1] in "+-" and d[:3] not in ("+++", "---")] == ["+unlanded"],
              "the shard differs from HEAD only by the unlanded append: %r" % diff[-4:])
        check(os.stat(Path(seat, shard)).st_ino == ino, "the reordered shard keeps its inode")
        check(S.union_merge(b"b\nours\nU\n", b"b\nours\n", b"b\npeer\nours\n") == b"b\npeer\nours\nU\n"
              and S.union_merge(b"b\nours\nU\n", b"b\nours\n", b"b\nours\npeer\n") == b"b\nours\npeer\nU\n"
              and S.union_merge(b"b\nou", b"b\n", b"b\npeer\nours\n") == b"b\npeer\nours\n"
              and S.union_merge(b"x\n", b"b\n", b"b\npeer\n") is None, "union_merge: upstream's order, then our unlanded lines")
        f = Path(td, "undo.jsonl")
        f.write_bytes(b"b\nours\npeer\nU\n")      # a reorder carry wrote this; one more append landed after it
        with open(f, "ab") as fh:
            fh.write(b"late\n")
        it = {"path": "undo.jsonl", "union": True, "carried": (b"b\nours\nU\n", b"b\nours\npeer\nU\n")}
        ok = S._uncarry(type("G", (), {"repo": td})(), it, Path(td))
        check(ok and f.read_bytes() == b"b\nours\nU\nlate\n", "a rewrite carry is undone with the late append kept: %r" % f.read_bytes())
        # a torn tail (a carry that died mid-write) completed by a reordering carry, then undone: no glued line
        f.write_bytes(b"b\nou")
        ino, blobs, real_blob = os.stat(f).st_ino, {"B": b"b\n", "T": b"b\npeer\nours\n"}, S._blob
        S._blob = lambda _g, sha: blobs[sha]
        try:
            it = {"path": "undo.jsonl", "union": True, "base": "B", "blob": "T"}
            g = type("G", (), {"repo": td})()
            Path(td, "park").mkdir()
            S._carry(g, it, Path(td, "park"))
            check(f.read_bytes() == b"b\npeer\nours\n" and os.stat(f).st_ino == ino,
                  "a torn shard is rewritten to upstream's order in place: %r" % f.read_bytes())
            with open(f, "ab") as fh:
                fh.write(b"late\n")
            check(S._uncarry(g, it, Path(td, "park")) and f.read_bytes() == b"b\nours\nlate\n",
                  "its undo keeps the completed line whole: %r" % f.read_bytes())
        finally:
            S._blob = real_blob
        git(seat, "checkout", "-q", "--", ".")
        one_sync_at_a_time_scenario(seat)
        landed_twin_scenario(td)
        protected_reset_rehashes_no_file_scenario(td)
        plan_untracked_shared_decision(td)
        argv_cap_detects_unchunked(td)
        immutable_diff_is_shared_but_live_bytes_are_fresh(td)
        dirty_merge_batches_objects_and_hashes(td)
        untrack_reads_only_ancestor_ignores(td)
        landed_twin_batches_history(td)
        shard_merge_avoids_repeated_splits_and_chunk_copies(td)
        plan_sees_index_only_changes(td)
        sync_ref_writes_retry_lock_contention(td)
        landed_twin_bounds_large_path_argv(td)
        helpers_use_group_and_roundtrip_non_utf8(td)
    print(f"{'ALL PASS' if not FAILS else f'{len(FAILS)} FAIL'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
