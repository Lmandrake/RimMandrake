#!/usr/bin/env python3
"""seat_sync.py — bring a seat clone's local main level with origin/main, losing nothing.   (./sync)

    ./sync                 fetch, then realign main to origin/main when it is provably safe
    ./sync --dry-run       say what it would do, change nothing
    ./sync --no-fetch      use the origin/main ref already present (land.sh calls it this way after a push)
    ./sync --repo DIR      a clone other than the one the cwd is in

Why: land.sh publishes by plumbing, so the clone's main still carries the unpublished originals and reads
"ahead N, behind M" with patch-equivalent duplicates; and `git pull --rebase` refuses on ANY dirty file,
which a seat clone always has. This replaces the manual realign ritual and reconcile_clone.py.

The primitive is `git reset --keep origin/main`: it moves main and the index, rewrites only files that
differ between HEAD and origin/main, and REFUSES (changing nothing) rather than touch a dirty one.
Before it runs, every precondition is checked and the whole plan is refused if one fails:
  * on branch main, no rebase/merge/cherry-pick in progress;
  * every local commit (origin/main..HEAD) is already upstream: patch-equivalent per `git cherry`, or
    content-equivalent (every path it touches has the same bytes AND mode at HEAD and origin/main), or its ledger
    lines are all upstream, or it is a landed twin (landed_twin: its own patch is upstream under another sha);
  * every dirty tracked path that upstream also changes either holds upstream's bytes already (it is then
    staged, so --keep accepts it) or merges cleanly with upstream (reset_merging: a peer's live hunks and ledger
    appends stay in the working tree, on top of upstream's); only a real overlap is named and the sync refused;
  * a dirty DELETE of a path upstream also deleted is already upstream (only the index moves);
  * an untracked file at a path upstream adds is moved aside only when byte-identical to upstream's copy;
  * a file upstream STOPPED TRACKING (deleted from the tree and ignored by upstream's .gitignore files, e.g.
    Transient/ since 2026-10-18) is KEPT on disk with its local bytes: it is renamed aside inside .git,
    dropped from the index, and renamed back after the reset. A plain `reset --keep` would delete it.
Local commits are kept on a backup branch `backup/<seat>-pre-sync-<stamp>-<sha>`; moved files go to
~/.seat-tmp/<SEAT>/sync_<stamp>/. Never stashes, never --hard, never touches an unrelated dirty file.
Prints `SYNCED <old> -> <new>`, `IN SYNC <sha>`, or `REFUSED: <why>` (exit 1).

    python3 src/RimMandrake/Utils/selftest_seat_sync.py
"""
from __future__ import annotations

import argparse
import collections
import ctypes
import fcntl
import functools
import hashlib
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

LEDGER_SHARDS = "infrastructure/state/ledger/events/"


class Refused(Exception):
    pass


def _git_env() -> dict:
    """os.environ as of THIS call plus GIT_LITERAL_PATHSPECS=1 and GIT_OPTIONAL_LOCKS=0: every path this tool hands
    git is a real repo path, never a pattern, so `a[b].txt` must not also match `ab.txt` (review 2026-10-26,
    SEAT_SYNC_HARDEN_LITERAL_PATHSPECS), and read-only git calls never contend on .git/index.lock."""
    return {**os.environ, "GIT_LITERAL_PATHSPECS": "1", "GIT_OPTIONAL_LOCKS": "0"}


GIT_TIMEOUT_S = float(os.environ.get("SEAT_SYNC_GIT_TIMEOUT", "300"))   # one git call (fetch/push included); bounded, never a stall

# Transient lock retry bounds for index/ref mutations and fetch. Danger guarded: an unbounded wait hangs rm-seat-sync.lock
# when a killed git leaves a stale .git/index.lock (same danger as publish.py LOCK_WAIT_S), while zero retries abort
# mid-move under normal timer traffic in /home/mandrake/rm/dispatch (2026-12-09 23:11:53 PST: read-tree -m -u succeeded
# and reset --mixed hit index.lock, leaving 5 files staged under unmoved HEAD; 23:43:33 PST: concurrent fetch lost ref
# update). 12 tries (~3.25 s) outlasts a peer git status/commit (~0.1-1 s) without stalling on a stale lock.
LOCK_RETRY_TRIES = 12
LOCK_RETRY_STEP_S = 0.05   # budget: ends no work: backoff step between transient git lock retries
LOCK_RETRY_CAP_S = 0.5     # budget: danger=uncapped backoff stalls rm-seat-sync.lock on a stale lock; ends no work: pause cap between transient git lock retries
FETCH_RETRY_TRIES = 5


def _is_lock_error(msg: str) -> bool:
    low = msg.lower()
    return ("index.lock" in low
            or "cannot lock ref" in low
            or "incorrect old value" in low
            or ("unable to create" in low and ".lock" in low))


def _run_lock_retry(g: "Git", *a, inp: str | None = None, tries: int = LOCK_RETRY_TRIES) -> str:
    for attempt in range(tries):
        try:
            return g.run(*a, inp=inp)
        except Refused as e:
            if attempt + 1 < tries and _is_lock_error(str(e)):
                time.sleep(min(LOCK_RETRY_STEP_S * (attempt + 1), LOCK_RETRY_CAP_S))
                continue
            raise


def _fetch(g: "Git") -> None:
    """Fetch origin serialized on publish-fetch.lock (shared with publish._fetch) and retrying transient ref-update
    races ('incorrect old value provided', 'cannot lock ref', '.lock')."""
    gd = g.run("rev-parse", "--absolute-git-dir").strip()
    lk_path = os.path.join(gd, "publish-fetch.lock")
    fd = os.open(lk_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        _run_lock_retry(g, "fetch", "-q", "origin", tries=FETCH_RETRY_TRIES)
    finally:
        os.close(fd)


def _run_group(argv, inp=None, **kw):
    """subprocess.run(argv, capture_output=True, timeout=GIT_TIMEOUT_S) in a session of its own, whose timeout or
    interrupt kills git's whole process group, then re-raises. Killing `git fetch` alone left its index-pack running in
    the Dispatcher beat's 1 GB cgroup, and the tick starved (LIVE_RESTORE_DISPATCHER_4D3A102C, Archmagi 2026-12-06)."""
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         stdin=subprocess.PIPE if inp is not None else None, start_new_session=True, **kw)
    try:
        out, err = p.communicate(input=inp, timeout=GIT_TIMEOUT_S)
    except BaseException:
        try:
            os.killpg(p.pid, signal.SIGKILL)
        except OSError:
            pass
        p.communicate()     # reaps git; its pipes close once the group is dead
        raise
    return subprocess.CompletedProcess(argv, p.returncode, out, err)


class Git:
    def __init__(self, repo: str):
        self.repo = repo
        self._changes = {}
        self._blob_bytes = {}

    def run(self, *a, check=True, inp: str | None = None, index: str | None = None) -> str:
        # surrogateescape: a patch is bytes, and a text file may hold a stray non-UTF-8 byte; it must round-trip into
        # patch-id, never crash the landing (RIMMANDRAKE_DECODE_LANDING_PATCHES_AS_BYTES_STRAY_BYTE_CRASHED).
        env = _git_env()
        if index is not None:
            env["GIT_INDEX_FILE"] = index
        r = _run_group(["git", "-C", self.repo, *a], inp=inp, text=True, errors="surrogateescape", env=env)
        if check and r.returncode:
            raise Refused(f"git {' '.join(a[:3])} failed: {(r.stderr or r.stdout).strip()}")
        return r.stdout

    def ok(self, *a) -> bool:
        return _run_group(["git", "-C", self.repo, *a], env=_git_env()).returncode == 0

    def lines(self, *a) -> list[str]:
        return [x for x in self.run(*a).split("\0" if "-z" in a else "\n") if x]

    def blobs(self, rev: str, paths: list[str]) -> dict[str, str]:
        """path -> blob sha at rev (absent paths omitted)."""
        return {p: e.split()[1] for p, e in self.entries(rev, paths).items()}

    def entries(self, rev: str, paths: list[str]) -> dict[str, str]:
        """path -> "mode blob" at rev (absent paths omitted). A commit's content is its modes too: a chmod-only commit
        changes no blob, and judging it by blobs alone called it landed and dropped the mode (Codex, 2026-11-01)."""
        out: dict[str, str] = {}
        for i in range(0, len(paths), 500):
            for rec in self.lines("ls-tree", "-r", "-z", rev, "--", *paths[i:i + 500]):
                meta, p = rec.split("\t", 1)
                mode, _, sha = meta.split()
                out[p] = f"{mode} {sha}"
        return out

    def blob_bytes(self, shas) -> dict[str, bytes]:
        """Fetch distinct immutable blob ids together, retaining them for this sync only."""
        wanted = list(dict.fromkeys(sha for sha in shas if sha))
        missing = [sha for sha in wanted if sha not in self._blob_bytes]
        if missing:
            r = _run_group(["git", "-C", self.repo, "cat-file", "--batch"],
                           inp=("\n".join(missing) + "\n").encode(), env=_git_env())
            if r.returncode:
                raise Refused("git cat-file --batch failed: " + r.stderr.decode(errors="surrogateescape"))
            off = 0
            for sha in missing:
                end = r.stdout.find(b"\n", off)
                header = r.stdout[off:end].split()
                if len(header) != 3 or header[1] != b"blob":
                    raise Refused(f"git cat-file could not read blob {sha}")
                size = int(header[2])
                off = end + 1
                blob = r.stdout[off:off + size]
                if len(blob) != size or r.stdout[off + size:off + size + 1] != b"\n":
                    raise Refused(f"git cat-file returned a truncated blob {sha}")
                self._blob_bytes[sha] = blob
                off += size + 1
        return {sha: self._blob_bytes[sha] for sha in wanted}

    def changes(self, head: str, target: str) -> dict[str, str]:
        """One diff for immutable object ids; symbolic refs are read anew on every call.

        The cache lasts only as long as this Git instance. Worktree and index reads are never cached:
        plan is a preview, and reset_merging must still see a save or staged edit made after it.
        """
        immutable = all(len(r) == 40 and all(c in "0123456789abcdef" for c in r) for r in (head, target))
        key = (head, target)
        if immutable and key in self._changes:
            return self._changes[key]
        rows = self.lines("diff", "--name-status", "-z", "--no-renames", head, target)
        changes = dict(zip(rows[1::2], rows[::2]))
        if immutable:
            self._changes[key] = changes
        return changes

    def dirty_paths(self, head: str, paths) -> set[str]:
        """Fresh worktree/index differences restricted to the move's paths, in bounded literal batches.

        Full-tree diffs made every preview and carry rehash unrelated dirty files in the dispatch clone.
        Keep these reads fresh: the carry must see edits and staging made after plan().
        """
        paths = sorted(set(paths))
        dirty = set()
        for i in range(0, len(paths), 500):
            batch = paths[i:i + 500]
            dirty.update(self.lines("diff", "--name-only", "-z", "--no-renames", "HEAD", "--", *batch))
            dirty.update(self.lines("diff", "--cached", "--name-only", "-z", "--no-renames", head, "--", *batch))
        return dirty & set(paths)

    def shard_upstream(self, head: str, up: str, path: str) -> bool:
        """True for a ledger shard whose every line at head is upstream. Shards are union-merged, so a landed one differs
        as a blob for ever while losing nothing."""
        if not (path.startswith(LEDGER_SHARDS) and path.endswith(".jsonl")):
            return False
        ours, theirs = (self.run("show", f"{r}:{path}", check=False) for r in (head, up))
        return bool(ours and theirs) and set(ours.splitlines()) <= set(theirs.splitlines())

    def wt_hashes(self, paths: list[str]) -> dict[str, str]:
        """path -> blob sha of the working-tree file (absent / non-file paths omitted)."""
        files = [p for p in paths if os.path.isfile(os.path.join(self.repo, p)) and not os.path.islink(os.path.join(self.repo, p))]
        if not files:
            return {}
        hs = self.run("hash-object", "--stdin-paths", inp="\n".join(files) + "\n").split()
        return dict(zip(files, hs))


def untracked_upstream(g: Git, head: str, up: str) -> list[str]:
    """Paths upstream deleted from the tree that its own .gitignore files now ignore and that still
    exist here: the files a stop-tracking commit (`git rm --cached` + ignore) means to leave on disk.
    Judged against UPSTREAM's .gitignore blobs, written into a throwaway dir, because the worktree's
    .gitignore is still the old one until the reset runs."""
    gone = [p for p, kind in g.changes(head, up).items() if kind == "D"]
    here = [p for p in gone if os.path.lexists(os.path.join(g.repo, p))]
    if not here:
        return []
    candidates = sorted({str(parent / ".gitignore") for p in here for parent in Path(p).parents})
    igs = g.blobs(up, candidates)
    if not igs:
        return []
    blobs = g.blob_bytes(igs.values())
    with tempfile.TemporaryDirectory() as td:
        for ig, sha in igs.items():
            dst = Path(td) / ig
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(blobs[sha])
        initialized = _run_group(["git", "-C", td, "init", "-q"], env=_git_env())
        if initialized.returncode:
            raise Refused("cannot initialize the upstream ignore check: "
                          + initialized.stderr.decode(errors="surrogateescape"))
        # check-ignore reads literal filenames, not pathspecs; it rejects the literal pathspec magic itself.
        r = _run_group(["git", "-C", td, "check-ignore", "--no-index", "-z", "--stdin"],
                       inp="\0".join(here) + "\0", text=True, errors="surrogateescape",
                       env={**_git_env(), "GIT_LITERAL_PATHSPECS": "0"})
        # 0 = some ignored, 1 = none; anything else means the check never ran, and treating that as
        # "nothing to keep" would let reset --keep delete every file upstream merely stopped tracking.
        if r.returncode not in (0, 1):
            raise Refused(f"check-ignore against upstream's .gitignore failed (exit {r.returncode}): "
                          f"{(r.stderr or '').strip()}; cannot tell which files upstream stopped tracking")
        return sorted(x for x in r.stdout.split("\0") if x)


ADDED_PARK = "rm-untracked-added"


def untracked_added(g: Git, head: str, target: str, keep: list[str] | None = None) -> tuple[list[str], list[str]]:
    """(untracked files byte-identical to the target's copy, untracked paths holding something else), at the paths
    the move ADDS. Reads only; changes nothing.

    `git reset --keep` refuses outright on either kind, naming only the first it meets, so a publish stalled with
    `Untracked working tree file ... would be overwritten` even though a peer had already landed byte-identical
    content (RIMMANDRAKE_UNBLOCK_PUBLISH_UNTRACKED_FILE_EQUALS_ORIGIN_COPY; it cost two hand workarounds
    2026-11-17). An identical copy carries nothing of ours, so the move may park it; anything else is named and
    refused, never overwritten.

    A path we cannot HASH is never called identical: a symlink, a directory or an unreadable file is absent from
    wt_hashes, so it lands in the second list and is refused by name. 'Could not look' is not 'equal'.

    Scoped to git's OWN refusal set (--exclude-standard): an IGNORED file at an added path never stopped
    `reset --keep` — git overwrites it silently (measured 2026-11-17, and origin/main added 2 such paths in its
    last 400 commits) — so it is not this function's business and its behaviour is left exactly as it was."""
    added = set([p for p, kind in g.changes(head, target).items() if kind == "A"]) - set(keep or [])
    if not added:
        return [], []
    al, untracked = sorted(added), set()
    for i in range(0, len(al), 500):    # chunked like blobs(): a big landing would overflow one argv (E2BIG)
        untracked.update(g.lines("ls-files", "-z", "--others", "--exclude-standard", "--", *al[i:i + 500]))
    if not untracked:
        return [], []
    ul = sorted(untracked)
    tb, wt = g.blobs(target, ul), g.wt_hashes(ul)
    same = [u for u in ul if u in wt and u in tb and tb[u] == wt[u]]
    return same, [u for u in ul if u not in set(same)]


def _new_park(prefix: str, gd: Path) -> Path:
    """A fresh park dir, made exclusively: a retained park is the only copy left, so it is never reused (two parks can
    share a second and a pid). A failure to make it (ENOSPC, EACCES) is a Refused, so callers roll back as for any
    refusal (RIMMANDRAKE_HARDEN_PUBLISH_PARK_RESTORE_RACE_CODEX_FOUND)."""
    for _ in range(64):
        park = gd / f"{prefix}-{time.strftime('%Y%m%d_%H%M%S')}-{os.getpid()}-{os.urandom(3).hex()}"
        try:
            park.mkdir()
            return park
        except FileExistsError:
            continue
        except OSError as e:
            raise Refused(f"cannot make a park dir under {gd}: {e}; nothing was moved") from e
    raise Refused(f"64 park names under {gd} were all taken; nothing was moved")


def _restore_noreplace(src: Path, dst: Path) -> bool:
    """Move a parked path back only if nothing is at dst, atomically (renameat2 RENAME_NOREPLACE): a check-then-rename
    replaced a save landing between the two. -> False (the copy stays parked) when dst is taken or the move fails."""
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
    except OSError:
        return False
    libc = ctypes.CDLL(None, use_errno=True)
    return libc.renameat2(-100, os.fsencode(src), -100, os.fsencode(dst), 1) == 0   # AT_FDCWD, RENAME_NOREPLACE


def _park_added(g: Git, same: list[str]) -> tuple[Path, list[str]]:
    """Rename each identical untracked file aside inside .git (same filesystem, so instant). -> (park dir, moved)."""
    park = _new_park(ADDED_PARK, Path(g.run("rev-parse", "--absolute-git-dir").strip()))
    moved: list[str] = []
    try:
        for u in same:
            dst = park / u
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.rename(os.path.join(g.repo, u), dst)
            moved.append(u)
    except OSError as e:
        stuck = _unpark_added(g, park, moved)
        raise Refused(f"parking the untracked copy of {u} aside failed: {e}; "
                      + (f"{len(stuck)} parked copy(ies) could not go back and are kept in {park}: {', '.join(stuck[:4])}"
                         if stuck else "nothing was moved")) from e
    return park, moved


def _unpark_added(g: Git, park: Path, moved: list[str]) -> list[str]:
    """Put every parked file back at its path (the reset refused, or died). -> the paths whose copy stays in the park.

    A path re-created meanwhile is left alone (_restore_noreplace), and its copy stays in the park."""
    stuck = [u for u in moved if not _restore_noreplace(park / u, Path(g.repo) / u)]
    if not stuck:
        shutil.rmtree(park, ignore_errors=True)
    return stuck


def _held_open(park: Path) -> bool:
    """Does any process hold a file under the park open? A handle is only had by opening a name (inside .git here) or
    from a holder, so once none is held no later save can reach the parked file. /proc unreadable: True (keep it)."""
    root = str(park) + os.sep
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return True
    for pid in pids:
        try:
            fds = os.listdir(f"/proc/{pid}/fd")
        except OSError:
            continue    # gone, or another user's (this estate runs its clones as one user)
        for fd in fds:
            try:
                if os.readlink(f"/proc/{pid}/fd/{fd}").startswith(root):
                    return True
            except OSError:
                continue
    return False


def _drop_park_if_restored(g: Git, park: Path, moved: list[str]) -> str:
    """After the move: the park is deleted only once every file is back at its path with the SAME bytes git was
    told to write. A mismatch keeps the park and says so — it is the only copy left."""
    kept = []
    for u in moved:
        dst = Path(g.repo) / u
        if not (dst.is_file() and not dst.is_symlink()) or dst.read_bytes() != (park / u).read_bytes():
            kept.append(u)
    if kept:
        return (f"{len(kept)} untracked file(s) identical to upstream's were parked and did NOT come back as "
                f"expected ({', '.join(kept[:4])}): the copies are in {park}, read them before deleting")
    if _held_open(park):    # RIMMANDRAKE_GUARD_PARK_DROP_AGAINST_LATE_FD_SAVE: a save through that handle lands only here
        return (f"{len(moved)} untracked file(s) already identical to upstream's were parked past the move; a process "
                f"still holds one open, so the park is kept in {park} (a later save there is the only copy)")
    shutil.rmtree(park, ignore_errors=True)
    return f"{len(moved)} untracked file(s) already identical to upstream's were parked past the move"


class Displaced(Refused):
    """The move replaced `orig`, not the `head` it was asked to replace: a peer's commit landed inside the move. The
    branch is at `target`; `orig` is pinned at refs/rm-rescued/<orig>. reset_merging puts it back when it can."""
    def __init__(self, msg: str, orig: str, head: str, target: str):
        super().__init__(msg)
        self.orig, self.head, self.target = orig, head, target


def _check_displaced(g: Git, head: str, target: str) -> None:
    """After `reset --keep`: proof it replaced the commit we meant to replace. A peer's bare `git commit` can land between
    any check and git reading HEAD, and no lock here covers it, so the branch would silently lose that commit. ORIG_HEAD
    says what was really replaced: pin it, so it can never be pruned, and say so."""
    orig = g.run("rev-parse", "-q", "--verify", "ORIG_HEAD", check=False).strip()
    if orig and orig != head and orig != target:
        _run_lock_retry(g, "update-ref", f"refs/rm-rescued/{orig}", orig)
        raise Displaced(f"a commit landed during the move: {orig[:12]} is no longer on the branch but is kept at "
                        f"refs/rm-rescued/{orig}. Run `git cherry-pick {orig[:12]}`, then re-run.", orig, head, target)


def _reapply_displaced(g: Git, d: Displaced) -> str:
    """Put the commits a move displaced back on the branch: re-create head..orig on the new HEAD (`target`) by plumbing
    (merge-tree + commit-tree, as publish.replay does) and move the branch there. A peer's plain `git commit` made inside
    a move is the peer's work; leaving it on a rescue ref only lost it in practice: BENCH 2026-12-19 09:51:02 PST, a
    publish moved past 7118de48f8 and the next ./publish printed PUBLISHED without it
    (RIMMANDRAKE_FIX_PUBLISH_DROPPING_A_SEAT_S_OWN_LOCAL_COMMIT). -> the note for the caller. Raises `d` (with the
    reason it could not) when the displaced commits are not on top of `head`, hold a merge, or conflict with `target`;
    the rescue ref then stays the only copy, as before."""
    orig, head, target = d.orig, d.head, d.target

    def refuse(why: str):
        d.args = (f"{d.args[0]} (not put back: {why})",)
        return d
    if g.run("rev-parse", "HEAD", check=False).strip() != target:
        raise refuse("HEAD is no longer the move's target")
    if not g.ok("merge-base", "--is-ancestor", head, orig):
        raise refuse(f"{orig[:12]} is not on top of {head[:12]}")
    if g.run("rev-list", "--merges", f"{head}..{orig}").strip():
        raise refuse("it holds a merge")
    tip = target
    for c in g.lines("rev-list", "--reverse", f"{head}..{orig}"):
        r = _run_group(["git", "-C", g.repo, "merge-tree", "--write-tree", "--name-only", f"--merge-base={c}^", tip, c],
                       text=True, errors="surrogateescape", env=_git_env())
        if r.returncode:
            raise refuse(f"replaying {c[:12]} onto {target[:12]} conflicts in "
                         + ", ".join(r.stdout.split("\n\n", 1)[0].splitlines()[1:][:8]))
        tree = r.stdout.split("\n", 1)[0].strip()
        if tree == g.run("rev-parse", f"{tip}^{{tree}}").strip():
            continue
        an, ae, ad = g.run("show", "-s", "--format=%an%x00%ae%x00%aI", c).strip("\n").split("\0")
        env = {**_git_env(), "GIT_AUTHOR_NAME": an, "GIT_AUTHOR_EMAIL": ae, "GIT_AUTHOR_DATE": ad}
        r = _run_group(["git", "-C", g.repo, "commit-tree", tree, "-p", tip, "-F", "-"],
                       inp=g.run("show", "-s", "--format=%B", c), text=True, errors="surrogateescape", env=env)
        if r.returncode:
            raise refuse(f"git commit-tree failed: {(r.stderr or r.stdout).strip()}")
        tip = r.stdout.strip()
    if tip == target:
        note = ""
    else:
        try:
            note = reset_merging(g, target, tip)
        except Refused as e:
            raise refuse(f"moving the branch onto the replay {tip[:12]} refused: {e}") from e
    g.run("update-ref", "-d", f"refs/rm-rescued/{orig}", orig, check=False)
    put = f"a commit made in this clone during the move ({orig[:12]}) was put back on top of {target[:12]} as {tip[:12]}"
    return f"{put}; {note}" if note else put


def _reset_putting_back(reset, g: Git, head: str, target: str, keep, protected) -> str:
    """reset(); when a peer's commit landed inside the move, put it back on top (not under a runner's protected overlay:
    that overlay was planned for head -> target only, so there the refusal and the rescue ref stand)."""
    try:
        return reset(g, head, target, keep)
    except Displaced as d:
        if protected:
            raise
        return _reapply_displaced(g, d)


def reset_keep(g: Git, head: str, target: str, keep: list[str] | None = None, protected=()) -> str:
    """`git reset --keep <target>` that never deletes a file upstream merely STOPPED TRACKING, and is not
    stopped by an untracked file that already holds exactly what the move would write.

    A file upstream stopped tracking (see untracked_upstream) is renamed aside inside .git (same filesystem,
    so instant even for 25k files), dropped from the index so --keep sees index == target, the reset runs, and
    every file is renamed back. An untracked file at a path the move ADDS (see untracked_added) is parked the
    same way when it is byte-identical to the target's copy — it carries nothing of ours, so git refusing on it
    stalled the clone for nothing; an untracked path holding anything else, or one we cannot hash, is named and
    REFUSED, never overwritten. Raises Refused (with index, parked copies and files restored) if the reset
    itself refuses. publish.py calls this too, so both ways a seat clone moves main keep the files."""
    if keep is None:
        keep = untracked_upstream(g, head, target)
    keep = [p for p in keep if p not in protected]
    same, other = untracked_added(g, head, target, [*keep, *protected])
    if other:
        raise Refused(f"{len(other)} untracked path(s) sit where the move adds a DIFFERENT file (or cannot be "
                      f"hashed: a symlink, a directory, an unreadable file): " + ", ".join(other[:8])
                      + ("" if len(other) <= 8 else " ...")
                      + ". Nothing was changed. Move them aside yourself, then re-run")
    park, parked = None, []
    if same:
        park, parked = _park_added(g, same)
    try:
        note = _reset_keep_moved(g, head, target, keep, protected)
    except BaseException:
        if park is not None and g.run("rev-parse", "HEAD", check=False).strip() != target:
            stuck = _unpark_added(g, park, parked)  # the branch did not move: put our copies back
            if stuck:
                print(f"seat_sync: {len(stuck)} parked copy(ies) could not go back (the path was taken meanwhile) "
                      f"and are kept in {park}: {', '.join(stuck[:4])}", file=sys.stderr)
        raise
    if park is not None:
        back = _drop_park_if_restored(g, park, parked)
        note = f"{note}; {back}" if note else back
    return note


def _index_entries(g: Git, paths: list[str]) -> dict[str, str]:
    """path -> 'mode blob' currently in .git/index for each path in `paths` (absent paths omitted)."""
    out: dict[str, str] = {}
    for i in range(0, len(paths), 500):
        for rec in g.lines("ls-files", "-s", "-z", "--", *paths[i:i + 500]):
            meta, p = rec.split("\t", 1)
            mode, sha = meta.split()[:2]
            out[p] = f"{mode} {sha}"
    return out


def _reset_worktree(g: Git, head: str, target: str, protected) -> None:
    """Move the tree without forgetting an unrelated already-staged deletion.

    reset --keep and reset --mixed both replace the index. Outside a sparse
    cone, restoring HEAD's skipped entry erases the only record of a deletion:
    the absent working file is then just an ordinary sparse omission. Restore
    only deletions whose committed entry the move leaves unchanged; never infer
    a deletion from a missing working file or remove a peer's new index blob.
    """
    deleted = set(g.lines("diff", "--cached", "--name-only", "-z", "--no-renames", "--diff-filter=D", head))
    changing = set(g.changes(head, target)) if deleted else set()
    keep_deleted = sorted(deleted - changing)
    expected = g.entries(head, keep_deleted) if keep_deleted else {}
    snapshot = g.run("write-tree").strip() if keep_deleted else None
    if keep_deleted and g.entries(snapshot, keep_deleted):
        raise Refused("index changed before staged deletions could be captured; nothing moved")
    original = None
    try:
        _reset_worktree_moved(g, head, target, protected)
    except BaseException as exc:
        original = exc
        raise
    finally:
        if keep_deleted:
            try:
                now = g.run("rev-parse", "HEAD").strip()
                tree, index = g.entries(now, keep_deleted), _index_entries(g, keep_deleted)
                restore = [p for p in keep_deleted if tree.get(p) == expected.get(p) and index.get(p) == expected.get(p)]
                changed = [p for p in keep_deleted if index.get(p) is not None and p not in restore]
                if restore:
                    # Git owns the index lock while validating the patch's old
                    # binary blobs and applying it. A peer staging a new blob
                    # after the comparison above must refuse, never be removed.
                    patch = g.run("diff", "--binary", "--full-index", "--no-renames", head, snapshot, "--", *restore)
                    _run_lock_retry(g, "apply", "--cached", "--binary", "--whitespace=nowarn", inp=patch)
                if changed:
                    raise Refused("staged deletion could not be restored because its HEAD/index entry changed meanwhile: "
                                  + ", ".join(repr(p) for p in changed))
            except BaseException as exc:
                # Preserve the entire captured index intent when a real overlap
                # prevents restoration after HEAD moved. A tree ref is local;
                # no file or peer's newly-staged blob is rewritten to resolve it.
                rescued = f"refs/rm-index-rescued/{snapshot}"
                try:
                    _run_lock_retry(g, "update-ref", rescued, snapshot)
                    recovery = f"captured staged tree kept at {rescued}"
                except Refused as rescue_error:
                    recovery = f"captured staged tree {snapshot}; rescue ref failed: {rescue_error}"
                if original is None:
                    raise Refused(f"{exc} ({recovery})") from exc
                original.args = (f"{original} (staged deletion restore also failed: {exc}; {recovery})",)


def _reset_worktree_moved(g: Git, head: str, target: str, protected) -> None:
    if not protected:
        _run_lock_retry(g, "reset", "-q", "--keep", target)
        return
    # Use the target's entries on both sides of the worktree update for protected paths. Git then carries their
    # working files through even when the target deletes a path. The mixed reset updates only the index and refs.
    with tempfile.TemporaryDirectory(prefix="rm-sync-index-", dir=os.path.dirname(sync_lock_path(g))) as tmp:
        index = os.path.join(tmp, "index")
        g.run("read-tree", head, index=index)
        # --no-refresh: this fresh index holds no stat data, so a refresh reads and hashes every tracked file (13 s
        # for 75k files, the Dispatch tick's clone, 2026-12-11)
        g.run("reset", "-q", "--no-refresh", target, "--pathspec-from-file=-", "--pathspec-file-nul",
              inp="\0".join(sorted(protected)) + "\0", index=index)
        base = g.run("write-tree", index=index).strip()
    diff_bt = g.lines("diff-tree", "-r", "--name-only", "-z", "--no-renames", base, target)
    pre_idx = _index_entries(g, diff_bt) if diff_bt else {}
    _run_lock_retry(g, "read-tree", "-m", "-u", base, target)
    try:
        _run_lock_retry(g, "reset", "-q", "--mixed", "--no-refresh", target)
    except Refused as e:
        # read-tree -m -u already wrote target's non-protected files into both .git/index and the working tree without
        # moving HEAD. If reset --mixed refused before moving HEAD to target, roll back only the paths read-tree moved
        # (pre_idx != target), leaving protected paths and carried items untouched for reset_merging's own rollback
        # (Archmagi 2026-12-09 23:11:53 PST: OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW).
        if g.run("rev-parse", "HEAD", check=False).strip() != target and diff_bt:
            target_entries = g.entries(target, diff_bt)
            to_revert = [p for p in diff_bt if pre_idx.get(p) != target_entries.get(p)]
            if to_revert:
                try:
                    with tempfile.TemporaryDirectory(prefix="rm-sync-rollback-",
                                                     dir=os.path.dirname(sync_lock_path(g))) as tmp:
                        rb_index = os.path.join(tmp, "index")
                        g.run("read-tree", target, index=rb_index)
                        g.run("reset", "-q", "--no-refresh", base, "--pathspec-from-file=-", "--pathspec-file-nul",
                              inp="\0".join(sorted(to_revert)) + "\0", index=rb_index)
                        rollback_tree = g.run("write-tree", index=rb_index).strip()
                    _run_lock_retry(g, "read-tree", "-m", "-u", target, rollback_tree)
                except Refused as rbe:
                    raise Refused(f"{e} (rollback of worktree/index after read-tree also failed: {rbe})") from e
        raise


def _reset_keep_moved(g: Git, head: str, target: str, keep: list[str], protected=()) -> str:
    if not keep:
        _reset_worktree(g, head, target, protected)
        _check_displaced(g, head, target)
        return ""
    aside = _new_park("rm-untrack-keep", Path(g.run("rev-parse", "--absolute-git-dir").strip()))
    moved, notes = [], []
    nul = "\0".join(keep) + "\0"
    try:
        for k in keep:
            dst = aside / k
            dst.parent.mkdir(parents=True, exist_ok=True)
            os.rename(os.path.join(g.repo, k), dst)
            moved.append(k)
        _run_lock_retry(g, "rm", "-q", "--cached", "--ignore-unmatch", "--pathspec-from-file=-", "--pathspec-file-nul",
                        inp=nul)
        try:
            _reset_worktree(g, head, target, protected)
        except Refused:
            _run_lock_retry(g, "reset", "-q", "--pathspec-from-file=-", "--pathspec-file-nul", inp=nul)
            raise
    finally:
        stuck = [k for k in moved if not _restore_noreplace(aside / k, Path(g.repo) / k)]
        if not stuck:
            shutil.rmtree(aside, ignore_errors=True)
        else:
            notes.append(f"{len(stuck)} kept file(s) could not go back (path re-created); copies in {aside}")
    _check_displaced(g, head, target)
    notes.append(f"{len(keep)} file(s) upstream stopped tracking kept on disk")
    return "; ".join(notes)


# ---- moving main under live dirty files -------------------------------------------------------------------------
# PUBLISH_SHARDS_FIX_APPENDS_BLOCK_LANDING. A bare `reset --keep` refuses on any dirty file the move would rewrite, and
# in a live clone there always is one: a shard a helper is appending to, or a peer's half-done hunks. One such file
# held bench 19 behind origin. And for a CLEAN shard --keep is not safe either: git unlinks and rewrites the file, so
# an append that opened the old inode vanishes.
# The move below never lets git touch these files. The merged bytes go into the working tree first, in place or by
# compare-and-swap; only then is each path's INDEX entry set to the target blob. `reset --keep` then keeps it without
# looking at the working tree (two-way merge cases 18/19: index already equals the target), so the file keeps its inode.
# The order is the safety. If we die anywhere, the working tree already holds everything (the peer's bytes plus
# upstream's), a later run merges to the same result, and nothing has to be replayed.
PARK_DIR = "rm-dirty-parked"


class UntrackedConflict(Refused):
    """Untracked files sit where upstream adds a DIFFERENT file. Nothing was changed. `paths` names them
    (role_clones.park_untracked parks them in a role clone: RIMMANDRAKE_GRILL_DISPATCHER_AND_TICKS_LAUNCH_LATENCY_AND_LOSSES)."""
    def __init__(self, paths: list[str]):
        super().__init__(f"{len(paths)} untracked file(s) sit where upstream adds a DIFFERENT file: "
                         + ", ".join(paths[:8]) + ". Move them aside yourself, then sync")
        self.paths = paths


class DirtyConflict(Refused):
    """A dirty file really overlaps upstream. Nothing was changed. `paths` names them."""
    def __init__(self, paths: list[str]):
        super().__init__("dirty file(s) that really overlap upstream's change: " + ", ".join(paths[:8])
                         + ("" if len(paths) <= 8 else " ..."))
        self.paths = paths


def union_paths(g: Git, paths: list[str]) -> set[str]:
    """The paths .gitattributes marks merge=union (the append-only shards)."""
    if not paths:
        return set()
    f = g.run("check-attr", "-z", "--stdin", "merge", inp="\0".join(paths) + "\0").split("\0")
    return {f[i] for i in range(0, len(f) - 2, 3) if f[i + 2] == "union"}


def landed_twin(g: Git, up: str, c: str, base: str | None = None, *, parents=None, touched=None) -> str | None:
    """The upstream commit that already landed local commit c under another sha, "" when c touches only union shards
    whose added lines are all upstream, or None (not proven landed).

    `git cherry` hashes a patch with its context, and a merge=union shard's context differs between a clone and origin
    for ever, so a landed commit that touches one reads '+'. Replaying such a twin re-added prose origin had moved to
    closed/ (the orphan hook refused every publish), and where nothing stopped it origin took one commit 27 times
    (RIMMANDRAKE_SKIP_LANDED_TWINS_PUBLISH_REPLAY_RESURRECTS_FILES). Proof here: every line c adds to a union path is in
    origin's copy and none it removes is; the rest of its patch has the `patch-id --stable` of an upstream commit since
    the merge base, and that commit left each of those paths with c's exact mode and bytes."""
    if parents is None:
        parents = g.run("rev-list", "--parents", "-n1", c).split()[1:]
    if len(parents) != 1:
        return None
    if touched is None:
        touched = g.lines("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", "--no-renames", c)
    if not touched:
        return None
    union = union_paths(g, touched)
    for u in sorted(union):
        theirs = set(g.run("show", f"{up}:{u}", check=False).splitlines())
        for ln in g.run("diff-tree", "-p", "--no-renames", "--no-commit-id", c, "--", u).splitlines():
            if ln.startswith(("+++", "---")):
                continue
            if (ln[:1] == "+" and ln[1:] not in theirs) or (ln[:1] == "-" and ln[1:] in theirs):
                return None
    rest = [t for t in touched if t not in union]
    if not rest:
        return ""

    def pid(text: str) -> str:
        return g.run("patch-id", "--stable", inp=text).split(" ", 1)[0].strip()
    mine = pid("".join(g.run("diff-tree", "-p", "--binary", "--no-renames", "--no-commit-id", c,
                            "--", *rest[i:i + 500]) for i in range(0, len(rest), 500)))
    if not mine:
        return None
    want = g.entries(c, rest)
    base = base or g.run("merge-base", up, c).strip()
    # Stable patch ids ignore file order, but every file's patch must contribute. Assemble
    # each commit across path chunks before hashing, rather than comparing chunk ids.
    by_commit = collections.defaultdict(list)
    for i in range(0, len(rest), 500):
        text = g.run("log", "--format=commit %H", "-p", "--binary", "--no-renames", "--no-merges",
                     f"{base}..{up}", "--", *rest[i:i + 500])
        current = None
        chunk = collections.defaultdict(list)
        for line in text.splitlines(True):
            if line.startswith("commit ") and len(line.split()) == 2:
                current = line.split()[1]
            elif current is not None:
                chunk[current].append(line)
        for u, lines in chunk.items():
            by_commit[u].append("".join(lines).strip("\n"))
    patches = "".join(f"commit {u}\n" + "\n".join(parts) + "\n" for u, parts in by_commit.items())
    for row in g.run("patch-id", "--stable", inp=patches).splitlines():
        patch, u = row.split()
        if patch == mine and g.entries(u, rest) == want:
            return u
    return None


def derived_paths(g: Git, paths: list[str]) -> set[str]:
    """The paths .gitattributes marks rm-derived (a mod ledger's views, printed from the ledger): a dirty one that does not
    merge cleanly takes upstream's bytes at a move instead of stranding the branch; the next append prints it again."""
    if not paths:
        return set()
    f = g.run("check-attr", "-z", "--stdin", "rm-derived", inp="\0".join(paths) + "\0").split("\0")
    return {f[i] for i in range(0, len(f) - 2, 3) if f[i + 2] == "set"}


def union_delta(ours: bytes, base: bytes, theirs: bytes) -> bytes | None:
    """The bytes to APPEND so `ours` also holds everything in `theirs`, or None if these are not plain appends (a base
    line gone from either side, or a torn last line that no line of `theirs` finishes). Counted, not collapsed, but a
    line both sides appended is held once, as git's own union merge does: every event carries seat and timestamp, so
    equal bytes are the same record. A tail `theirs` finishes is a carry that died mid-write: this run completes it."""
    if theirs and not theirs.endswith(b"\n"):
        return None
    tail, rest = ours[ours.rfind(b"\n") + 1:], b""
    if tail:
        whole = next((ln for ln in theirs.splitlines(True) if ln.startswith(tail)), None)
        if whole is None:
            return None
        rest = whole[len(tail):]
        ours += rest
    co, ct = (collections.Counter(b.splitlines(True)) for b in (ours, theirs))
    if any(co[ln] < n or ct[ln] < n for ln, n in collections.Counter(base.splitlines(True)).items()):
        return None
    owed = ct - co
    out = []
    for ln in theirs.splitlines(True):
        if owed[ln]:
            owed[ln] -= 1
            out.append(ln)
    return rest + b"".join(out)


def union_merge(ours: bytes, base: bytes, theirs: bytes) -> bytes | None:
    """The shard as it must read after the move: upstream's bytes in upstream's ORDER, then every line of `ours` that
    upstream does not hold, in our order (the appends not yet landed). None where union_delta refuses.
    BENCHSHARD_DIAGNOSE_SAME_EVENTS_NEW_ORDER: appending union_delta after `ours` kept every event but, once landing had
    put a peer's line BEFORE one of ours upstream, left the shard holding HEAD's lines in another order: dirty for good,
    blocking restarts and hiding real appends. With this the diff against the target is a pure append."""
    if theirs and not theirs.endswith(b"\n"):
        return None
    theirs_lines = theirs.splitlines(True)
    tail = ours[ours.rfind(b"\n") + 1:]
    if tail:
        whole = next((ln for ln in theirs_lines if ln.startswith(tail)), None)
        if whole is None:
            return None
        ours += whole[len(tail):]
    ours_lines = ours.splitlines(True)
    co, ct = collections.Counter(ours_lines), collections.Counter(theirs_lines)
    if any(co[ln] < n or ct[ln] < n for ln, n in collections.Counter(base.splitlines(True)).items()):
        return None
    extra = []
    for ln in ours_lines:
        if ct[ln]:
            ct[ln] -= 1
        else:
            extra.append(ln)
    return theirs + b"".join(extra)


def merge3(ours: bytes, base: bytes, theirs: bytes) -> bytes | None:
    """git merge-file on bytes: the clean result, or None on any overlap, binary file or error."""
    with tempfile.TemporaryDirectory() as td:
        names = []
        for n, b in (("ours", ours), ("base", base), ("theirs", theirs)):
            names.append(os.path.join(td, n))
            Path(names[-1]).write_bytes(b)
        r = _run_group(["git", "merge-file", "-p", *names], env=_git_env())
    return r.stdout if r.returncode == 0 else None


def _read_wt(g: Git, p: str) -> bytes | None:
    full = os.path.join(g.repo, p)
    if os.path.islink(full) or not os.path.isfile(full):
        return None
    return Path(full).read_bytes()


def _read_shard(g: Git, p: str) -> bytes | None:
    """A shard as of no append in flight: the lock model.append takes, so the preview never sees half a line."""
    full = os.path.join(g.repo, p)
    if os.path.islink(full) or not os.path.isfile(full):
        return None
    with open(full, "rb") as f:
        fcntl.flock(f, fcntl.LOCK_SH)
        return f.read()


def _blob(g: Git, sha: str) -> bytes:
    return g.blob_bytes([sha])[sha]


def dirty_merges(g: Git, head: str, target: str, keep: list[str]) -> tuple[list[dict], list[str]]:
    """(items the move must carry itself, the paths that cannot be carried). Reads only; changes nothing. Items are
    every dirty path the move would rewrite, plus every shard it would rewrite (its mode unchanged), because a clean
    shard can gain an append at any moment and must keep its inode."""
    changing = set(g.changes(head, target)) - set(keep)
    if not changing:
        return [], []
    dirty = g.dirty_paths(head, changing)
    union = union_paths(g, sorted(changing))
    derived = derived_paths(g, sorted(dirty))
    paths = sorted(dirty | union)
    if not paths:
        return [], []
    a, b = {}, {}
    for side, rev in ((a, head), (b, target)):
        for i in range(0, len(paths), 500):
            for rec in g.lines("ls-tree", "-r", "-z", rev, "--", *paths[i:i + 500]):
                meta, q = rec.split("\t", 1)
                mode, _, sha = meta.split()
                side[q] = (mode, sha)
    idx = {}
    for i in range(0, len(paths), 500):
        for rec in g.lines("ls-files", "-s", "-z", "--", *paths[i:i + 500]):
            meta, q = rec.split("\t", 1)
            idx[q] = meta
    hashes = g.wt_hashes(paths)
    needed = []
    for p in paths:
        here, there = a.get(p), b.get(p)
        entry = idx[p].split() if p in idx else None
        if (entry and entry[2] != "0") or (p not in dirty and (not here or not there or here[0] != there[0])):
            continue
        staged = entry[1] if entry else None
        if staged not in (hashes.get(p), here and here[1], there and there[1]):
            if staged is None or p not in union:
                continue
            needed.append(staged)
        if here and there and here[0] == there[0] and here[0].startswith("100"):
            needed.extend((here[1], there[1]))
    g.blob_bytes(needed)
    items, stuck = [], []
    for p in paths:
        here, there = a.get(p), b.get(p)
        ours = None
        wt_sha = hashes.get(p)
        staged = idx[p].split()[1] if p in idx else None
        if p in idx and idx[p].split()[2] != "0":
            stuck.append(p)                             # unmerged: the index holds stages no single entry can restore
            continue
        if p not in dirty and (not here or not there or here[0] != there[0]):
            continue                                    # a clean shard added, deleted or given another mode upstream:
            #                                             plain reset is right, and git refuses if an append lands first
        if staged not in (wt_sha, here and here[1], there and there[1]) and p in union and staged is not None:
            ours = _read_shard(g, p)
        if staged not in (wt_sha, here and here[1], there and there[1]) and not (
                # `git commit -- path` reads the file twice, so a live shard leaves an older snapshot in the index.
                # No index entry at all (staged None: `git rm --cached`) is no snapshot: stuck, never _blob(None)
                # (RIMMANDRAKE_REFUSE_UNINDEXED_SHARD_NOT_CRASH_SEAT_SYNC)
                staged is not None and ours is not None and p in union
                and union_delta(ours, b"", _blob(g, staged)) == b""):
            stuck.append(p)                             # a third version sits in the index: not ours to drop
            continue
        it = {"path": p, "mode": there and there[0], "blob": there and there[1], "base": here and here[1],
              "index": idx.get(p), "union": p in union, "dirty": p in dirty, "derived": p in derived}
        if there and wt_sha == there[1] and there[0].startswith("100") and (not here or here[0] == there[0]):
            items.append(it)                            # already upstream's bytes: only the index moves
            continue
        if p in dirty and here and not there and not os.path.lexists(os.path.join(g.repo, p)):
            # SEAT_SYNC_FIX_DELETE_MATCHES_UPSTREAM: a dirty DELETE of a path upstream also deleted is already upstream
            # (land.sh -m landed the Designer's result.json rename from a temp index, leaving this clone's delete
            # dirty); only the index moves, to absent. Mode "0" and the null sha are update-index's removal record.
            it.update(mode="0", blob="0" * 40, base=None, deleted=True)
            items.append(it)
            continue
        if ours is None:
            ours = (_read_shard if p in union else _read_wt)(g, p)
        if not here or not there or ours is None or here[0] != there[0] or not here[0].startswith("100"):
            stuck.append(p)                             # added, deleted, symlink, mode change: no merge is defined
            continue
        base, theirs = _blob(g, here[1]), _blob(g, there[1])
        if union_delta(ours, base, theirs) is not None if p in union else merge3(ours, base, theirs) is not None:
            items.append(it)
        elif p in derived:
            items.append(it)                            # a view: _carry gives it upstream's bytes
        elif p in dirty:
            stuck.append(p)
        # else a clean shard rewritten upstream, not appended to: plain reset is right (shards are append-only by
        # contract, so this and the added/deleted case above are a retirement, not traffic)
    return items, stuck


def _exchange(a: Path | str, b: Path | str) -> None:
    """Swap two paths atomically (renameat2 RENAME_EXCHANGE), so what `b` held at that instant survives in `a`. A plain
    rename would destroy a save landing after the last compare. No fallback: the clones are on ext4, and a filesystem
    without it refuses rather than races."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(a), -100, os.fsencode(b), 2):   # AT_FDCWD, AT_FDCWD, RENAME_EXCHANGE
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), str(b))


def _write_all(fd: int, blob: bytes) -> None:
    view = memoryview(blob)
    while view:
        view = view[os.write(fd, view):]


REORDER_PARK = "reordered"     # a shard's bytes before an in-place rewrite; left behind only by a death mid-write


def _overwrite_locked(full: str, fd: int, ours: bytes, merged: bytes, park: Path) -> None:
    """Rewrite a shard in place to `merged`, the caller holding the append lock on `fd` (a carry whose upstream order
    differs from ours, or the undo of one). The inode stays (an appender may hold it open). Only bytes past the common
    prefix are overwritten, and the file is cut only at the end, to its final length, so git, which reads without the
    lock, never sees it emptied. `ours` is parked and fsynced first and the park file goes only once the write is whole,
    so a death mid-write leaves it under REORDER_PARK, and the next run refuses until it is merged back by hand."""
    keep = len(os.path.commonprefix([ours, merged]))
    dst = park / REORDER_PARK / f"{hashlib.sha1(full.encode()).hexdigest()}.jsonl"
    dst.parent.mkdir(parents=True, exist_ok=True)
    with open(dst, "wb") as f:
        f.write(ours)
        f.flush()
        os.fsync(f.fileno())
    w = os.open(full, os.O_WRONLY)                      # no O_APPEND: pwrite must land at the offset given
    try:
        view, off = memoryview(merged)[keep:], keep
        while view:
            n = os.pwrite(w, view, off)
            view, off = view[n:], off + n
        if len(merged) < len(ours):
            os.ftruncate(w, len(merged))
        os.fsync(w)
    finally:
        os.close(w)
    os.lseek(fd, 0, os.SEEK_END)
    dst.unlink()


def _read_fd(fd: int) -> bytes:
    chunks = []
    while chunk := os.read(fd, 1 << 20):
        chunks.append(chunk)
    return b"".join(chunks)


def _carry(g: Git, it: dict, park: Path) -> None:
    """Put upstream's change into the working file, keeping whatever is there NOW. Shards: under the lock model.append takes
    on the same file, one O_APPEND write, or (when upstream's order differs from ours) an in-place rewrite to
    union_merge's bytes, so a live append lands before or after but is never lost; the inode stays, always: an appender
    may hold it open. Others: an atomic swap, then proof of what the swap displaced, and a
    save that slipped in goes back and is merged again. A real overlap raises DirtyConflict before the branch moves."""
    p, full = it["path"], os.path.join(g.repo, it["path"])
    if it["base"] is None:                              # no base means the preview found upstream's bytes already here
        return
    base, theirs = _blob(g, it["base"]), _blob(g, it["blob"])
    if it["union"]:
        fd = os.open(full, os.O_RDWR | os.O_APPEND)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            ours = _read_fd(fd)
            merged = union_merge(ours, base, theirs)
            if merged is not None:
                # what _uncarry puts back if the move then fails: ours, with a torn tail the carry completed kept whole
                # (cutting the completion out would glue the next append onto half a line)
                cut = ours.rfind(b"\n") + 1
                tail = ours[cut:]
                before = ours
                if tail:
                    whole = next((ln for ln in merged.splitlines(True) if ln.startswith(tail)), tail)
                    before = ours[:cut] + whole
                it["carried"] = (before, merged)
                if merged.startswith(ours):             # the common case: a plain append
                    _write_all(fd, merged[len(ours):])
                else:
                    _overwrite_locked(full, fd, ours, merged, park)
                return
        finally:
            os.close(fd)                                # closing releases the flock
        raise DirtyConflict([p])
    tmp = park / f"swap-{hashlib.sha1(p.encode()).hexdigest()}.tmp"   # per path: two files can share a target blob
    for _ in range(5):
        cur = _read_wt(g, p)
        merged = None if cur is None else (cur if cur == theirs else merge3(cur, base, theirs))
        if merged is None and cur is not None and it.get("derived"):
            merged = theirs                             # a view printed from the ledger: the next append prints it again
        if merged is None:
            raise DirtyConflict([p])
        if merged == cur:
            return
        tmp.write_bytes(merged)
        shutil.copymode(full, tmp)
        if _read_wt(g, p) != cur:
            continue
        _exchange(tmp, full)
        if tmp.read_bytes() == cur:
            it["displaced"] = (tmp, cur)                # read again before the park goes: see reset_merging
            it["carried"] = (cur, merged)
            return
        _exchange(tmp, full)                            # a save landed in the gap: it goes back, and we merge again
        if tmp.read_bytes() != merged:                  # and a second one landed: tmp holds it, the park keeps it
            tmp.rename(park / f"late-{it['blob']}.save")
            raise DirtyConflict([p])
    raise DirtyConflict([p])


def _uncarry(g: Git, it: dict, park: Path) -> bool:
    """Take upstream's change back out of one carried file after the move failed, so the clone does not read as
    holding a peer's edit that is really upstream's (Codex, 2026-11-01). Only when nothing has written the file since
    the carry; a later write wins and the file is reported (False) instead. Shards: under the append lock, the file goes
    back to its bytes before the carry with any later appends kept, inode unchanged. Others: compare-and-swap back to the bytes before."""
    if "carried" not in it:
        return True
    full = os.path.join(g.repo, it["path"])
    if it["union"]:
        before, written = it["carried"]
        fd = os.open(full, os.O_RDWR)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            now = _read_fd(fd)
            if not now.startswith(written):
                return False
            _overwrite_locked(full, fd, now, before + now[len(written):], park)
        finally:
            os.close(fd)
        del it["carried"]
        return True
    before, merged = it["carried"]
    if _read_wt(g, it["path"]) != merged:
        return False
    tmp = park / f"undo-{hashlib.sha1(it['path'].encode()).hexdigest()}.tmp"
    tmp.write_bytes(before)
    shutil.copymode(full, tmp)
    _exchange(tmp, full)
    if tmp.read_bytes() != merged:                      # a save landed in the gap: it goes back, the file is reported
        _exchange(tmp, full)
        return False
    tmp.unlink()
    del it["carried"]
    return True


def _undo_carries(g: Git, items: list[dict], park: Path) -> str:
    """_uncarry every carried item; the note for the refusal says what could not be taken back out."""
    kept = [it["path"] for it in reversed(items) if not _uncarry(g, it, park)]
    if not kept:
        return f"upstream's change was taken back out of the working tree (originals in {park})"
    return (f"upstream's change could NOT be taken back out of {', '.join(kept)} (written since the carry): those "
            f"files hold the peer's bytes plus upstream's; originals in {park}")


def reset_merging(g: Git, head: str, target: str, keep: list[str] | None = None, protected=()) -> str:
    """reset_keep that carries live dirty files across the move instead of refusing on them (see the block above).
    Raises DirtyConflict, with every carry already made taken back out, only on a real overlap. Each dirty file's bytes are parked under
    .git/rm-dirty-parked/ first and stay there if anything fails after the first write."""
    if keep is None:
        keep = untracked_upstream(g, head, target)
    reset = functools.partial(reset_keep, protected=protected) if protected else reset_keep
    items, stuck = dirty_merges(g, head, target, [*keep, *protected])
    if stuck:
        raise DirtyConflict(stuck)
    if not items:
        return _reset_putting_back(reset, g, head, target, keep, protected)
    parks = Path(g.run("rev-parse", "--absolute-git-dir").strip()) / PARK_DIR
    left = sorted(d.name for d in parks.iterdir()) if parks.is_dir() else []    # a run that died: its originals stay
    torn = sorted(str(f) for f in parks.glob(f"*/{REORDER_PARK}/*.jsonl")) if parks.is_dir() else []
    if torn:    # a shard rewrite died part-way: a line may be gone from the file, its only copy is parked
        raise Refused(f"a ledger shard rewrite died mid-write; its bytes before it are parked in {', '.join(torn[:3])}: "
                      f"put back any line the shard lacks (model.append), delete the parked file, then re-run")
    park = parks / f"{time.strftime('%Y%m%d_%H%M%S')}-{os.getpid()}-{os.urandom(3).hex()}"
    for it in items:
        if it["dirty"] and os.path.isfile(os.path.join(g.repo, it["path"])):
            dst = park / it["path"]
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(os.path.join(g.repo, it["path"]), dst)
    park.mkdir(parents=True, exist_ok=True)
    # A refusal from here on must leave the working tree as it found it: a carried file left holding upstream's change
    # with the branch unmoved reads as a peer's edit (Codex, 2026-11-01). A CRASH still leaves the carry in place,
    # which is safe: the next run merges to the same result.
    try:
        for it in items:
            try:
                _carry(g, it, park)
            except OSError as e:                        # ENOSPC and kin: refuse, so the carries made are taken back
                raise Refused(f"carrying {it['path']} failed: {e}") from e
        if g.run("rev-parse", "HEAD").strip() != head:
            raise Refused(f"HEAD moved under the merge of {len(items)} dirty file(s); not resetting. Nothing was lost; "
                          f"re-run.")
        _run_lock_retry(g, "update-index", "-z", "--index-info",
                        inp="".join(f"{it['mode']} {it['blob']}\t{it['path']}\0" for it in items))
        try:
            note = _reset_putting_back(reset, g, head, target, keep, protected)
        except Refused as re_err:
            if g.run("rev-parse", "HEAD").strip() == head:   # only the old HEAD owns the pre-carry index
                back = "".join((f"{it['index'].split()[0]} {it['index'].split()[1]}\t{it['path']}\0" if it["index"]
                                else f"0 {'0' * 40}\t{it['path']}\0") for it in items)
                try:
                    _run_lock_retry(g, "update-index", "-z", "--index-info", inp=back)
                except Refused as ue:
                    raise Refused(f"{re_err} (index restore for carried paths also failed: {ue})") from re_err
            raise
    except Refused as e:
        # Undo only while HEAD is still the one we carried from. A concurrent checkout can write the same bytes
        # as the carry, so a byte comparison alone would let _uncarry remove lines from that checkout.
        if g.run("rev-parse", "HEAD").strip() != head:
            raise
        undo = _undo_carries(g, items, park)
        if isinstance(e, DirtyConflict):
            e.args = (f"{e.args[0]}; {undo}",)
            raise
        raise Refused(f"{e} ({undo})") from e
    # An editor that held the old file open writes to the displaced inode, not the path: keep that, like any late save.
    late = [i["path"] for i in items if "displaced" in i and i["displaced"][0].read_bytes() != i["displaced"][1]]
    if not late:
        shutil.rmtree(park, ignore_errors=True)
    done = f"{sum(1 for i in items if i['dirty'])} dirty file(s) merged in place, {len(items)} carried past git"
    if late:
        done += f"; WRITE LANDED ON THE OLD FILE, {', '.join(late)}: it is in {park}, merge it by hand"
    if left:
        done += f"; {len(left)} older set(s) of parked originals still in {parks}, read them before deleting"
    return f"{note}; {done}" if note else done


def _local_commits(g: Git, head: str, up: str, named: set | frozenset = frozenset()):
    """Each commit in up..head, oldest first: {"sha", "subject", "parents", "touched", "how", "diff"}. `how` names why
    it is already upstream (patch-, content-equivalent, a landed twin ...), or is None for a commit NOT on origin/main,
    whose `diff` lists the paths that differ. Yields lazily: plan() stops at the first unlanded one."""
    cherry = {ln[2:].split()[0]: ln[0] for ln in g.lines("cherry", up, head)}
    log = g.run("log", "--reverse", "-z", "--format=%H%x00%h %s%x00%P", f"{up}..{head}").split("\0")
    for i in range(0, len(log) - 2, 3):
        c, subject, raw_parents = log[i:i + 3]
        parents = raw_parents.split()
        row = {"sha": c, "subject": subject, "parents": parents, "touched": [], "how": None, "diff": []}
        if cherry.get(c) == "-":
            yield dict(row, how="patch-equivalent")
            continue
        if c in named:                    # a person's word, not a proof: the backup branch keeps it
            yield dict(row, how="named superseded")
            continue
        touched = (g.lines("diff", "--name-only", "-z", "--no-renames", parents[0], c) if len(parents) > 1
                   else g.lines("diff-tree", "--no-commit-id", "--name-only", "-r", "-z", "--root", c))
        row.update(parents=parents, touched=touched)
        a, b = g.entries(head, touched), g.entries(up, touched)
        if all(a.get(t) == b.get(t) for t in touched):
            yield dict(row, how="content-equivalent")
            continue
        diff = [t for t in touched if a.get(t) != b.get(t) and not g.shard_upstream(head, up, t)]
        if not diff:
            yield dict(row, how="ledger lines upstream")
            continue
        # Judged by its own patch, not by HEAD's bytes: a twin whose file origin changed later, or a shard commit
        # followed by a still-unlanded line, is landed all the same (RIMMANDRAKE_SKIP_LANDED_TWINS_PUBLISH_REPLAY_RESURRECTS_FILES).
        twin = landed_twin(g, up, c, parents=parents, touched=touched)
        if twin is not None:
            yield dict(row, how=f"landed twin {twin[:10]}" if twin else "ledger lines upstream")
            continue
        yield dict(row, diff=diff)


def unlanded(g: Git) -> list[dict]:
    """Every local commit on HEAD that is NOT on refs/remotes/origin/main, oldest first, judged exactly as plan() judges
    them (no fetch here: the caller fetches): [{"sha", "subject", "parents", "touched", "diff"}]. [] = none; a git
    failure raises (could not look is never "none")."""
    head = g.run("rev-parse", "HEAD").strip()
    up = g.run("rev-parse", "refs/remotes/origin/main").strip()
    if head == up:
        return []
    return [r for r in _local_commits(g, head, up) if not r["how"]]


def _check_protected(g: Git, head: str, target: str, protected, *, changing: set[str] | None = None) -> None:
    """Refuse a branch move that collides with held runner-overlay code: a file/directory layout change across any
    protected path, or a staged edit to a protected path that differs from both head and target."""
    if not protected:
        return
    if changing is None:
        changing = set(g.changes(head, target))
    parents = {str(parent) for path in changing for parent in Path(path).parents}
    overlap = sorted(path for path in protected if path in parents or any(
        str(parent) in changing for parent in Path(path).parents))
    if overlap:
        raise Refused(f"the move changes the file/directory layout of held code: {', '.join(overlap[:8])}")
    staged = set(g.lines("diff", "--cached", "--name-only", "-z", "--no-renames", head)) & set(protected)
    if staged:
        staged.intersection_update(g.lines("diff", "--cached", "--name-only", "-z", "--no-renames", target))
    if staged:
        raise Refused(f"staged edits to held code: {', '.join(sorted(staged)[:8])}")


def plan(g: Git, superseded: tuple = (), *, protected=()) -> dict:
    gd = Path(g.run("rev-parse", "--absolute-git-dir").strip())
    for marker in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        if (gd / marker).exists():
            raise Refused(f"a {marker} is in progress in {g.repo}; finish or abort it first")
    branch = g.run("symbolic-ref", "-q", "--short", "HEAD", check=False).strip()
    if branch != "main":
        raise Refused(f"HEAD is on '{branch or 'detached'}', not main")
    head = g.run("rev-parse", "HEAD").strip()
    up = g.run("rev-parse", "refs/remotes/origin/main").strip()
    p = {"head": head, "up": up, "local": [], "stage": [], "move": [], "keep": [], "merge": [], "already": head == up}
    if head == up:
        return p
    # 1. local commits must already be upstream
    # 🔴 A --superseded name resolves to ONE commit or the sync refuses. It was a bare prefix match, so an empty value
    # (`--superseded "$SHA"` with SHA unset) or a one-letter one waved through every unlanded local commit (wave 81).
    named = set()
    for x in superseded:
        full = g.run("rev-parse", "--verify", "--quiet", f"{x}^{{commit}}", check=False).strip() \
            if len(x) >= 7 and all(ch in "0123456789abcdef" for ch in x.lower()) else ""
        if not full:
            raise Refused(f"--superseded {x!r} does not name exactly one commit (give at least 7 hex digits of a real sha)")
        named.add(full)
    for row in _local_commits(g, head, up, named):
        if row["how"]:
            p["local"].append((row["subject"], row["how"]))
            continue
        raise Refused(f"local commit {row['subject']} is NOT on origin/main ({len(row['diff'])} path(s) differ, e.g. "
                      f"{row['diff'][0]}). Land it first (land.sh <sha> <paths>), then sync")
    # 2. files upstream stopped tracking stay on disk (with any local edit), so they never block the move
    p["keep"] = [path for path in untracked_upstream(g, head, up) if path not in protected]
    # 3. dirty tracked paths that the move would rewrite
    changing = set(g.changes(head, up))
    _check_protected(g, head, up, protected, changing=changing)
    changing -= set(p["keep"]) | set(protected)
    dirty = g.dirty_paths(head, changing)
    if dirty:
        dl = sorted(dirty)
        ub, wt = g.blobs(up, dl), g.wt_hashes(dl)
        bad = [d for d in dl if ub.get(d) != wt.get(d)]
        p["stage"] = [d for d in dl if d not in bad]
        stuck = set(dirty_merges(g, head, up, [*p["keep"], *protected])[1])
        if stuck:
            bl = sorted(stuck)
            raise Refused(f"{len(bl)} dirty file(s) really overlap upstream's change: "
                          + ", ".join(bl[:8]) + ("" if len(bl) <= 8 else " ...")
                          + ". Publish or move aside YOUR edit to those paths, then sync")
        p["merge"] = [d for d in bad]
    # 4. untracked files where upstream adds a file
    same, other = untracked_added(g, head, up, [*p["keep"], *protected])
    if other:
        raise UntrackedConflict(other)
    p["move"] = same
    return p


def apply(g: Git, p: dict, seat: str, *, protected=()) -> str:
    stamp = time.strftime("%Y%m%d_%H%M%S")
    notes = []
    if p["local"]:
        br = f"backup/{seat}-pre-sync-{stamp}-{p['head'][:7]}"
        if not g.ok("rev-parse", "-q", "--verify", f"refs/heads/{br}"):
            _run_lock_retry(g, "branch", br, p["head"])
        notes.append(f"backup branch {br}")
    if p["move"]:
        dest = Path.home() / ".seat-tmp" / seat.upper() / f"sync_{stamp}"
        for u in p["move"]:
            (dest / u).parent.mkdir(parents=True, exist_ok=True)
            shutil.move(os.path.join(g.repo, u), dest / u)
        notes.append(f"{len(p['move'])} identical untracked file(s) moved to {dest}")
    try:
        note = reset_merging(g, p["head"], p["up"], p["keep"], protected)
    except Refused as e:   # say what already happened (moved files, backup branch) before the refusal
        raise Refused(f"{e}" + (f" (already done: {'; '.join(notes)})" if notes else ""))
    if note:
        notes.append(note)
    return "; ".join(notes)


def sync_lock_path(g: Git) -> str:
    """The clone's one sync lock, in its git dir: every sync of the clone (./sync, ./publish, the runner units) holds it
    through the overlay update."""
    return os.path.join(g.run("rev-parse", "--absolute-git-dir").strip(), "rm-seat-sync.lock")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo")
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--superseded", action="append", default=[], metavar="SHA",
                    help="a local commit you have checked is landed in another form (a replay after a merge)")
    a = ap.parse_args(argv)
    start = a.repo or os.getcwd()
    try:
        r = _run_group(["git", "-C", start, "rev-parse", "--show-toplevel"],
                       text=True, errors="surrogateescape", env=_git_env())
    except (OSError, subprocess.SubprocessError) as e:
        print(f"REFUSED: clone discovery failed: {e}")
        return 1
    if r.returncode:
        print(f"REFUSED: {start} is not inside a git clone")
        return 1
    g = Git(r.stdout.strip())
    if a.dry_run:
        return _main_locked(g, a)
    # one sync of a clone at a time (one_sync_at_a_time_scenario): two at once met on index.lock, and the loser's undo put
    # old bytes back over the winner's sync (SteveDesktop ~/rm/dispatch, 2026-12-05). No timeout: the danger is a hung
    # sync holding the lock, and each caller's own deadline (a unit's TimeoutStartSec, publish's) ends that process,
    # which frees the lock.
    with open(sync_lock_path(g), "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        return _main_locked(g, a)


def _main_locked(g, a) -> int:
    seat = os.path.basename(g.repo)
    runner = None
    try:
        # Some offline users load seat_sync directly by path.
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import verified_pointer as VP
        if VP.is_runner(g.repo):
            runner = VP
        return _sync(g, a, seat, runner=runner)
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        print(f"REFUSED: {e}")
        return 1


def _sync(g, a, seat, runner=None):
    try:
        if not a.no_fetch:
            _fetch(g)
        overlay = None
        if runner is not None:
            head = g.run("rev-parse", "HEAD").strip()
            up = g.run("rev-parse", "refs/remotes/origin/main").strip()
            if not a.dry_run:      # a runner clone has no hands: a hand's code is parked first (park_hand_paths)
                runner.park_hand_paths(g.repo, head, up, say=lambda s: print(s, file=sys.stderr))
            overlay = runner.plan_overlay(g, head, up)
            if not a.dry_run:
                overlay.check_or_refuse(head_rev=head, say=lambda s: print(s, file=sys.stderr))
        protected = overlay.protected if overlay is not None else ()
        p = plan(g, tuple(a.superseded), protected=protected)
        if overlay is not None and (p["head"], p["up"]) != (head, up):
            raise Refused("HEAD or origin/main moved while reading the runner overlay. Re-run sync.")
        def finish():
            if overlay is not None and not a.dry_run:
                overlay.apply(say=lambda s: print(s, file=sys.stderr))

        if p["already"]:
            finish()
            print(f"IN SYNC {p['head'][:9]}")
            return 0
        for subj, how in p["local"]:
            print(f"  local {subj}  [{how}]")
        if p["stage"]:
            print(f"  {len(p['stage'])} dirty path(s) already hold upstream's bytes (will be staged)")
        if p["merge"]:
            print(f"  {len(p['merge'])} dirty path(s) merge cleanly with upstream (will be carried in place)")
        if p["move"]:
            print(f"  {len(p['move'])} untracked file(s) identical to upstream's (will be moved aside)")
        if p["keep"]:
            print(f"  {len(p['keep'])} file(s) upstream stopped tracking (will stay on disk, now ignored)")
        if a.dry_run:
            print(f"WOULD SYNC {p['head'][:9]} -> {p['up'][:9]}")
            return 0
        try:
            note = apply(g, p, seat, protected=protected)
        except Refused:
            # If apply() moved HEAD to target under protected paths and then refused (e.g. _check_displaced pinning a
            # concurrent commit), still record the overlay while HEAD == target so rm-verified-overlay.json tracks every
            # newly-protected code path (Archmagi 2026-12-09: OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW).
            if overlay is not None and not a.dry_run and g.run("rev-parse", "HEAD", check=False).strip() == p["up"]:
                try:
                    finish()
                except (OSError, RuntimeError, subprocess.SubprocessError) as oe:
                    print(f"verified_pointer: WARNING: updating overlay after moved branch failed: {oe}",
                          file=sys.stderr)
            raise
        finish()
    except Refused as e:
        print(f"REFUSED: {e}")
        return 1
    print(f"SYNCED {p['head'][:9]} -> {p['up'][:9]}" + (f"  ({note})" if note else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
