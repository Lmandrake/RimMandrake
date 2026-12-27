#!/usr/bin/env python3
"""Commit named paths and land them with plain git — the thin wrapper agents already know.

    ./publish -m "subject" path/one path/two     commit those paths, rebase, push, print PUBLISHED <sha>
    ./publish -F msg.txt path/one                message from a file ('-' = stdin)
    ./publish                                    push local commits already made (no new commit)
    ./publish --ledger -m "subject" <shards>     land only these ledger shards' new lines (land_ledger: no clone lock, no
                                                 peer's commit); any other path takes the ordinary route

It is exactly: `git add --all -- <paths>` + `git commit -- <paths>` (pathspec on the commit, so
nothing else staged rides along) + a replay of the local commits onto origin/main by plumbing, moved
there with `git reset --keep` (see rebase()) + push, retried while origin advances, never forced. It pushes a seat clone
(/home/mandrake/rm/<seat>) to HEAD:main. Each attempt's fetch, replay and push run under one machine-wide flock
(push_lock: RM_ROOT/.publish-push.lock), so this machine's publishers take turns at the push instead of racing.

A push that fails for any reason other than a clean non-fast-forward is AMBIGUOUS (the remote may
have accepted it before the client gave up): it fetches and checks `merge-base --is-ancestor HEAD
<target>` before retrying, and an ancestor means it landed. A rebase that stops on a real conflict
leaves your commit intact locally and names the conflicted paths; so does an uncommitted edit to a file
origin changed and that really overlaps it. Unrelated dirty files are never touched.

Live dirty files do not stop a landing (PUBLISH_SHARDS_FIX_APPENDS_BLOCK_LANDING). A peer's hunks or a shard being
appended to, in a file origin also moved, are merged in the working tree and the branch moves over them
(seat_sync.reset_merging). If a dirty file REALLY overlaps origin, the replayed commits are still pushed; only the
clone's branch stays where it is, the output says so, and the peer's file is left exactly as it was.

Committed mod DLLs are landed here, never by hand: a replay conflict on ONLY .dll/.dll.srchash pairs takes
origin's side and then rebuilds each such DLL from the source committed at the new HEAD, in a throwaway src-only
`git clone --shared` (never the worktree, so a peer's uncommitted C# cannot leak in), and commits the pair; a
pre-push DLL_SOURCE_STAMP_GUARD_1 refusal does the same rebuild and retries once (rebuild_dlls()).

The work runs in a worker of its own session that outlives the command that started it (publish_job.py): a caller
killed by a tool's time limit, `timeout` or a closed terminal leaves the publish running, and the same ./publish called
again in the clone follows it, or prints its output and PUBLISHED <sha> when it ended unread. PUBLISH_INLINE=1 runs
it in the calling process.

It REFUSES in the /mnt/d tree: that tree becomes a read-only mirror of origin/main (§2.3), and the
old plumbing route that published from it (temp index, --catchup, --sync, --commit, --worktrees)
is deleted, not kept for emergencies. With no owned clone, make one on ext4.
"""
import argparse
import collections
import concurrent.futures
import contextlib
import fcntl
import fnmatch
import glob
import inspect
import io
import itertools
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

REMOTE, BRANCH = "origin", "main"
_RESTORE_EJECTED = None  # explicit CLI request; never inherited by child test processes
_REPLAY_RESOLUTION = None  # exact observed blobs; never an automatic semantic conflict choice
OWNER_SHARD = "infrastructure/state/ledger/events/OWNER.jsonl"
MACHINE_RM_ROOT = "/home/mandrake/rm"      # the machine's own root: MACHINE_KEPT_ROOT_ENV serves its clones only
RM_ROOT = os.environ.get("PUBLISH_RM_ROOT", MACHINE_RM_ROOT)
# Bound rejections that look like a race but have no observed remote advance. Actual races retry as long as
# origin makes progress. Without this bound a protected branch's "[rejected]" could hold the clone lock forever.
MAX_TRIES = 80
# A push that failed while origin did not move (not a race) is retried this many times, paused up to 20 s between.
# Danger: an origin that is down or refuses this machine would loop with no end. It is the value the race limit shared
# until 2026-11-24; its need is unmeasured (push_refusal_census.py counts the "push failed (...); retrying" lines).
PUSH_FAIL_TRIES = 8
# The pause after a lost race grows 0.5 s a try up to this top, the pause the old limit reached at its 8th try. Danger:
# uncapped, the pauses of 80 lost races sum to 27 min (0.5 s x 80 x 81 / 2).
# budget: danger=uncapped, the pauses of 80 lost races sum to 27 min; ends no work: a pause between two tries
RACE_PAUSE_MAX_S = 4.0
PUSH_LOCK_NAME = ".publish-push.lock"
# A waiter for the push lock names the holder this often. Not a limit: it waits while the holder lives (the kernel drops
# a flock when its holder exits or is killed), and a holder's own git calls are each bounded by GIT_TIMEOUT_S.
PUSH_LOCK_SAY_S = 30.0     # budget: ends no work: a waiting line on stderr; the wait goes on
GIT_TIMEOUT_S = float(os.environ.get("PUBLISH_GIT_TIMEOUT", "300"))   # one git call, push included; a hang is a loud TimeoutExpired, not a stall
# The tree checks' full clone and checkout write the whole tree: a hang guard only, far above a real run. 300 s was
# reached by that checkout twice at load 40 on 2026-11-24 and refused two publishes.
CHECKTREE_GIT_TIMEOUT_S = float(os.environ.get("PUBLISH_CHECKTREE_GIT_TIMEOUT", "1800"))
before_push = None          # selftest hook: called(attempt) between rebase and push
before_reset = None         # selftest hook: called() between the replay and the HEAD check


class Refuse(Exception):
    """A refusal. `reds`: the door checks that were red (their paths), or None when it is not a door check's red;
    `outputs`: each red check's output; `form_only`: True when every red is a fault of form (the commit stays on HEAD)."""

    def __init__(self, msg, reds=None, outputs=None, *, form_only=False):
        super().__init__(msg)
        self.reds, self.outputs, self.form_only = reds, outputs or {}, form_only


class ReplayConflict(Refuse):
    """Git found overlapping edits on the base fetched for this replay."""

    def __init__(self, commit, paths):
        self.paths = paths
        super().__init__("replaying %s onto origin/main stopped on a conflict in: %s. Your commit is intact on HEAD."
                         % (commit[:12], ", ".join(paths)))


_VIEW_REPAIR = re.compile(r"^FAIL\s+VIEW_(?:STALE|MISSING)\s.*modledger\.py views --mod (\S+)\s*$", re.M)


def stale_view_mods(output):
    """-> the mods whose ledger views selftest_modledger_tree found missing or stale (never a hand-edited view: its
    fact must be appended first), sorted."""
    return sorted(set(_VIEW_REPAIR.findall(output or "")))


def _repair_views(top, output):
    """Rebuild each stale or missing view; -> the view paths the repair changed or added."""
    changed = []
    for mod in stale_view_mods(output):
        r = subprocess.run([sys.executable, os.path.join(top, "src", "RimMandrake", "rimflow", "modledger.py"), "views",
                            "--mod", mod], cwd=top, capture_output=True, text=True, timeout=GIT_TIMEOUT_S)
        if r.returncode == 0:
            # run(), not out(): out() strips the whole output, and the first line's status column (" M") lost its space, so p[3:]
            # cut a letter off its path (selftest_publish_view_paths.py)
            changed += [p for p in run(top, "status", "--porcelain", "--untracked-files=all").stdout.splitlines()
                        if "/views/" in p]
    return sorted({p[3:] for p in changed})


def _repair_canonical_saves(top, _output):
    generator = os.path.join(top, "src", "RimMandrake", "Utils", "canonical_saves.py")
    result = subprocess.run([sys.executable, generator, "write"], cwd=top, capture_output=True,
                            text=True, timeout=GIT_TIMEOUT_S)
    if result.returncode:
        return []
    return ["src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchCanonicalSaves.cs"]


def _repair_calibration(top, output):
    directory = os.path.join(top, "infrastructure", "state", "judge_calibration")
    changed = []
    for family in re.findall(r"^FAIL\s+([\w-]+)'s file carries no generated field", output, re.M):
        path = os.path.join(directory, family + ".json")
        with open(path, encoding="utf-8") as source:
            row = json.load(source)
        for field in ("status", "hash", "last_run"):
            row.pop(field, None)
        with open(path, "w", encoding="utf-8") as target:
            json.dump(row, target, indent=2, ensure_ascii=False)
            target.write("\n")
        changed.append(os.path.relpath(path, top))
    return changed


MECHANICAL = {
    "selftest_modledger_tree.py": _repair_views,
    "selftest_canonical_saves_current.py": _repair_canonical_saves,
    "selftest_calibration_rows_current.py": _repair_calibration,
}


# A git call that finds .git/index.lock held retries until this many seconds have passed. Danger it guards: a lock a
# killed git left behind never goes away, so an unbounded wait would stall every landing in the clone (2026-11-12: a
# git killed at deploy_update's budget left index.lock and blocked every later pass). A live peer's hold is short: the
# 2026-11-18 failures (7:28 PM, 8:00 PM PST) passed on the next try by hand.
LOCK_WAIT_S = float(os.environ.get("PUBLISH_INDEX_LOCK_WAIT", "60"))
LOCK_HELD_EXIT = 75         # EX_TEMPFAIL: the index lock stayed held; nothing was published; try again


class IndexLockHeld(Refuse):
    """.git/index.lock stayed held past LOCK_WAIT_S. Its text names the holder (pid and command) or says none has it open."""


def lock_holders(top):
    """-> [(pid, command)] of the processes that have this clone's .git/index.lock open, read from /proc/*/fd; or a str
    naming why the lock's path could not be read (could not look is not "nobody holds it")."""
    try:
        r = subprocess.run(["git", "rev-parse", "--absolute-git-dir"], cwd=top, capture_output=True, text=True,
                           timeout=30)  # budget: danger=a hung git holds the refusal; longest=1s (one rev-parse)
    except (OSError, subprocess.SubprocessError) as e:
        return "git rev-parse: %s" % e
    if r.returncode or not r.stdout.strip():
        return "git rev-parse: %s" % (r.stderr.strip() or "no git dir")
    lock = os.path.realpath(os.path.join(r.stdout.strip(), "index.lock"))
    out = []
    for d in glob.glob("/proc/[0-9]*/fd/*"):
        try:
            if os.readlink(d) != lock:
                continue
        except OSError:
            continue
        pid = int(d.split("/")[2])
        try:
            with open("/proc/%d/cmdline" % pid, "rb") as f:
                cmd = f.read().replace(b"\0", b" ").decode("utf-8", "replace").strip()
        except OSError:
            cmd = "?"
        if (pid, cmd) not in out:
            out.append((pid, cmd))
    return out


def lock_wait(top, attempt, started):
    """After a git call failed on a held index.lock: sleep and return True to retry, or raise IndexLockHeld."""
    if time.monotonic() - started >= LOCK_WAIT_S:
        held = lock_holders(top)
        raise IndexLockHeld("%s/.git/index.lock stayed held for %d s; %s. Nothing was published. Run ./publish again "
                            "once it is free." % (
                                top, LOCK_WAIT_S,
                                "who holds it could not be read (%s)" % held if isinstance(held, str) else
                                "held by " + "; ".join("pid %d: %s" % h for h in held) if held else
                                "no process has it open: a git that was killed left it (remove it only when no git "
                                "runs in this clone)"))
    time.sleep(min(0.25 * (attempt + 1), 2.0))
    return True


class Stranded(Refuse):
    """The replay at `tip` is good but a dirty file really overlaps it, so this clone's branch cannot move yet."""
    def __init__(self, why, tip):
        super().__init__(why)
        self.tip = tip


class Carried(Stranded):
    """The replay at `tip` is good and the branch moved past it: a commit another writer made in this clone during the
    move was put back on top of `tip` (seat_sync._reapply_displaced). Land `tip` only; the commit on top did not pass
    this publish's door, so it stays on the branch, unlanded, and the line names it."""


HOOKED = ("commit", "push")                              # git calls that run this repo's hooks


def git_env(**extra):
    """os.environ plus GIT_LITERAL_PATHSPECS=1: every path publish hands git is a real repo path, never a pattern, so
    `./publish a[b].txt` must not also commit `ab.txt` (Codex, 2026-11-01; seat_sync has done this since 2026-10-26).
    🔴 Never for a call that runs hooks: they inherit the env, and a hook's own glob (game_art.py's `-- '*.html'`)
    would then match nothing and pass. commit() spells its paths `:(literal)` instead."""
    return dict(os.environ, GIT_LITERAL_PATHSPECS="1", **extra)


def literal(paths):
    return [":(literal)" + p for p in paths]


def run(top, *args, check=True):
    env = None if args[:1] and args[0] in HOOKED else git_env()
    started, i = time.monotonic(), 0
    while True:                                          # a plain-git peer may hold .git/index.lock (LOCK_WAIT_S)
        r = subprocess.run(["git", *args], cwd=top, capture_output=True, text=True, errors="surrogateescape",
                           timeout=GIT_TIMEOUT_S, env=env)
        if not (r.returncode and "index.lock" in r.stderr):
            break
        if not check and time.monotonic() - started >= LOCK_WAIT_S:
            break
        lock_wait(top, i, started)
        i += 1
    if check and r.returncode:
        raise Refuse("git %s failed: %s" % (" ".join(args[:3]), (r.stderr or r.stdout).strip()))
    return r


def out(top, *args):
    return run(top, *args).stdout.strip()


def lock_path(top):
    return os.path.join(out(top, "rev-parse", "--absolute-git-dir"), "publish.lock")


@contextlib.contextmanager
def clone_lock(top):
    """Serialize a clone's publishers through commit and land. A live writer's flock releases on exit."""
    path = lock_path(top)
    fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("publish: waiting for the other writer at %s" % path, file=sys.stderr, flush=True)
            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)


def push_lock_path():
    return os.path.join(RM_ROOT, PUSH_LOCK_NAME)


_LOCK_UNOPENED = set()      # the push locks that this process could not open and has told of


class PushLock:
    """The machine-wide exclusive flock one attempt holds across its fetch, replay and push (2026-11-24: ./publish lost
    the race 8 times in a row and refused, with ~13 runs on this machine landing at once). Never across the tree or
    pipeline checks: those take minutes and stay parallel. The wait is a guard on progress, not a fixed wait: it waits
    while the holder lives, and the kernel drops the flock when the holder exits or is killed. A lock file that cannot be
    opened (a read-only or missing RM_ROOT) is said on stderr in one line and the push goes on without it: could not
    look is not a refusal."""

    def __init__(self, *, priority=False):
        self.path, self.priority, self.fd = push_lock_path(), priority, None
        self.prio_path = self.path + ".recovery"

    def _recovery_state(self):
        """-> 'held' while a live recovery publisher waits for the push lock, 'free' otherwise, or 'unreadable'."""
        try:
            fd = os.open(self.prio_path, os.O_RDONLY)
        except FileNotFoundError:
            return "free"
        except OSError:
            return "unreadable"
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "held"
        except OSError:
            return "unreadable"
        finally:
            os.close(fd)
        return "free"

    def take(self):
        fd, whys = None, []
        for flags in (os.O_CREAT | os.O_RDWR, os.O_RDONLY):      # read-only still locks: flock needs no write access
            try:
                fd = os.open(self.path, flags, 0o644)
                break
            except OSError as e:
                if (e.strerror or str(e)) not in whys:
                    whys.append(e.strerror or str(e))
        if fd is None:
            if self.path not in _LOCK_UNOPENED:         # one landing takes the lock for each push; it says this once
                _LOCK_UNOPENED.add(self.path)
                print("publish: could not open the push lock %s (%s); pushing without it" % (self.path, "; ".join(whys)),
                      file=sys.stderr, flush=True)
            return
        pfd = None
        if self.priority:
            for flags in (os.O_CREAT | os.O_RDWR, os.O_RDONLY):
                try:
                    pfd = os.open(self.prio_path, flags, 0o644)
                    break
                except OSError:
                    pass
            if pfd is not None:
                try:
                    fcntl.flock(pfd, fcntl.LOCK_EX)
                except OSError:
                    os.close(pfd)
                    pfd = None
        began, said = time.monotonic(), 0
        try:
            while True:
                if not self.priority and self._recovery_state() == "held":
                    if time.monotonic() - began >= said + PUSH_LOCK_SAY_S:
                        said += PUSH_LOCK_SAY_S
                        print("publish: waiting %d s for the push lock %s (yielding to a recovery publish)"
                              % (time.monotonic() - began, self.path), file=sys.stderr, flush=True)
                    time.sleep(0.05)
                    continue
                try:
                    fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
                    break
                except BlockingIOError:
                    if time.monotonic() - began >= said + PUSH_LOCK_SAY_S:
                        said += PUSH_LOCK_SAY_S
                        print("publish: waiting %d s for the push lock %s, held by %s" % (
                            time.monotonic() - began, self.path, self._holder() or "a publisher"), file=sys.stderr, flush=True)
                    time.sleep(0.05)
                except OSError as e:                                   # a filesystem with no flock
                    os.close(fd)
                    print("publish: could not lock the push lock %s (%s); pushing without it" % (self.path, e.strerror or e),
                          file=sys.stderr, flush=True)
                    return
        finally:
            if pfd is not None:
                os.close(pfd)
        self.fd = fd
        try:
            os.ftruncate(fd, 0)
            os.write(fd, ("%d %s\n" % (os.getpid(), " ".join(sys.argv)[:200])).encode())   # cut-ok: the lock-holder line (pid and command), not stored text
        except OSError:
            pass                                                   # opened read-only: the lock holds all the same

    def _holder(self):
        try:
            with open(self.path) as f:
                return f.read().strip()
        except OSError:
            return ""

    def drop(self):
        if self.fd is not None:
            os.close(self.fd)                                      # closing releases the flock
            self.fd = None

    @contextlib.contextmanager
    def released(self):
        """Let the machine's other publishers push while this one does something slow (a DLL rebuild)."""
        self.drop()
        try:
            yield
        finally:
            self.take()


@contextlib.contextmanager
def push_lock(*, priority=False):
    lk = PushLock(priority=priority)
    lk.take()
    try:
        yield lk
    finally:
        lk.drop()


def toplevel(cwd="."):
    r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd,
                       capture_output=True, text=True)
    if r.returncode:
        raise Refuse("not inside a git repository")
    return r.stdout.strip()


def guard_mnt(top):
    real = os.path.realpath(top)
    if real.startswith("/mnt/"):
        raise Refuse(
            "%s is on the Windows drive. That tree is becoming a read-only mirror of origin/main and "
            "nothing publishes from it any more. Work in your seat clone — /home/mandrake/rm/bench "
            "(i.e. /home/mandrake/rm/<seat>) — or make an ext4 clone: "
            "git clone git@github.com:Lmandrake/RimMandrake.git /home/mandrake/rm/<seat>" % real)


def target_ref(top):
    """(refspec destination, remote-tracking ref to check ancestry against, label)."""
    return "refs/heads/" + BRANCH, "refs/remotes/%s/%s" % (REMOTE, BRANCH), BRANCH


def rel_paths(top, paths, cwd):
    root = os.path.realpath(top)
    res = []
    for p in paths:
        ap = os.path.abspath(os.path.join(cwd, p))
        full = os.path.join(os.path.realpath(os.path.dirname(ap)), os.path.basename(ap))
        rp = os.path.relpath(full, root)
        if rp.startswith(".."):
            raise Refuse("outside this repo: %s" % p)
        res.append(rp)
    return sorted(set(res))


def commit(top, paths, msg):
    """Commit exactly these paths. Returns the new sha, or None when they carry no change."""
    # A staged deletion is absent from the index and worktree. Do not restore
    # it merely to add it again: a restored sparse entry stays omitted and Git
    # cannot stage its deletion. The full commit pathspec still names it.
    add_paths = []
    for p in paths:
        staged_deletion = (not os.path.lexists(os.path.join(top, p))
                           and run(top, "ls-files", "--error-unmatch", "--", p, check=False).returncode
                           and not run(top, "cat-file", "-e", "HEAD:" + p, check=False).returncode)
        if not staged_deletion:
            add_paths.append(p)
    if add_paths:
        run(top, "add", "--sparse", "--all", "--", *add_paths)
    if not run(top, "diff", "--cached", "--quiet", "--", *paths, check=False).returncode:
        return None
    started, i = time.monotonic(), 0
    while True:
        r = subprocess.run(["git", "commit", "-q", "-F", "-", "--", *literal(paths)], cwd=top,
                           input=msg, capture_output=True, text=True)
        if not (r.returncode and "index.lock" in r.stderr):
            break
        lock_wait(top, i, started)
        i += 1
    if r.returncode:
        raise Refuse("git commit failed: %s" % (r.stderr or r.stdout).strip())
    return out(top, "rev-parse", "HEAD")


def is_ancestor(top, a, b):
    return run(top, "merge-base", "--is-ancestor", a, b, check=False).returncode == 0


def ref_exists(top, ref):
    return run(top, "rev-parse", "-q", "--verify", ref, check=False).returncode == 0


def _move_branch(top, head, target, *, moved_msg=None):
    """Move `top`'s branch from `head` to `target` under the clone's sync lock (rm-seat-sync.lock), keeping a runner
    clone's verified overlay intact across the move (RIMMANDRAKE_FIND_WRITER_OF_NO_COMMIT_BYTES_IN_DISPATCH_RUNNER)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import seat_sync
    g = seat_sync.Git(top)
    with open(seat_sync.sync_lock_path(g), "a") as lk:
        fcntl.flock(lk, fcntl.LOCK_EX)
        now = out(top, "rev-parse", "HEAD")
        if now != head:
            if moved_msg is not None:
                msg = moved_msg % now[:12] if "%s" in moved_msg else moved_msg
            else:
                msg = "HEAD moved from %s to %s" % (head[:12], now[:12])
            raise Refuse(msg)
        import verified_pointer as VP
        try:
            is_runner = VP.is_runner(top)
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            raise seat_sync.Refused(str(e)) from e
        if not is_runner:
            return seat_sync.reset_merging(g, head, target)

        def _say(s):
            print(s, file=sys.stderr)

        try:
            VP.park_hand_paths(top, head, target, say=_say)
            overlay = VP.plan_overlay(g, head, target)
            overlay.check_or_refuse(head_rev=head, say=_say)
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            raise seat_sync.Refused(str(e)) from e
        if out(top, "rev-parse", "HEAD") != head:
            raise seat_sync.Refused("HEAD moved while reading the runner overlay. Re-run.")
        seat_sync._check_protected(g, head, target, overlay.protected)
        try:
            note = seat_sync.reset_merging(g, head, target, protected=overlay.protected)
        except seat_sync.Refused:
            # If reset_merging moved HEAD to target under protected paths and then refused (e.g. _check_displaced),
            # still record the overlay while HEAD == target so rm-verified-overlay.json stays current.
            if run(top, "rev-parse", "HEAD", check=False).stdout.strip() == target:
                try:
                    overlay.apply(say=_say)
                except (OSError, RuntimeError, subprocess.SubprocessError) as oe:
                    _say("verified_pointer: WARNING: updating overlay after moved branch failed: %s" % oe)
            raise
        try:
            overlay.apply(say=_say)
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            raise Refuse("the branch moved to %s, but updating the runner overlay failed: %s"
                         % (target[:12], e)) from e
        return note


def _fetch(top, *, check=True):
    """Fetch origin serialized per clone (avoiding concurrent refs/remotes/origin/main.lock races across pinned jobs
    in the same clone) and retrying a transient ref-lock loss against external fetchers."""
    gd = out(top, "rev-parse", "--absolute-git-dir")
    lk_path = os.path.join(gd, "publish-fetch.lock")
    fd = os.open(lk_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        for attempt in range(3):
            r = run(top, "fetch", "-q", REMOTE, check=False)
            if r.returncode == 0:
                return r
            err = (r.stderr or r.stdout or "").lower()
            if attempt < 2 and ("cannot lock ref" in err or "incorrect old value" in err or ".lock" in err):
                time.sleep(0.05 * (attempt + 1))
                continue
            if check:
                raise Refuse("git fetch -q %s failed: %s" % (REMOTE, (r.stderr or r.stdout).strip()))
            return r
    finally:
        os.close(fd)


def rebase(top, pinned=None):
    """Replay the local commits onto origin/main WITHOUT touching the working tree's dirty files.

    `git pull --rebase` refuses on any unstaged change, and `--autostash` re-applies it afterwards, which in a dirty
    seat clone conflicted and stranded peers' work in stash@{0} (53 files, 2026-10-10). Instead each local commit
    that is not already upstream (git cherry) is re-created on the new tip by `git merge-tree` + `commit-tree`
    (plumbing: no index, no worktree), and the branch moves there with `git reset --keep`, which rewrites only
    files that differ between the old HEAD and the new tip (upstream's changes) and refuses rather than overwrite
    a dirty one. reset_merging first carries dirty files and shards past that refusal. Your commit is intact on HEAD
    after any refusal. When `pinned` is set, replay `pinned` instead of HEAD; if HEAD moved after the ask, raise
    Stranded(tip) so land() pushes the pinned replay without moving the clone's branch."""
    _fetch(top, check=False)
    _, track, _ = target_ref(top)
    rebuilt = set()
    if not ref_exists(top, track):
        if pinned is not None:
            cur_head = out(top, "rev-parse", "HEAD")
            if cur_head != pinned:
                raise Stranded("HEAD moved from %s to %s after the ask; landed pinned commit %s without moving this "
                               "clone's branch." % (pinned[:12], cur_head[:12], pinned[:12]), pinned)
        return rebuilt
    up = out(top, "rev-parse", track)
    cur_head = out(top, "rev-parse", "HEAD")
    head = pinned if pinned is not None else cur_head
    tip, rebuilt, _up = replay_current(top, track, up, head)
    if pinned is not None and cur_head != pinned:
        msg = ("HEAD moved from %s to %s after the ask; landed pinned commit %s without moving this clone's branch."
               % (pinned[:12], cur_head[:12], pinned[:12]))
        if rebuilt:
            raise Refuse(msg + " A DLL rebuild requires moving the branch.")
        raise Stranded(msg, tip)
    if tip == head:
        return rebuilt
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    # seat_sync.reset_keep: a plain --keep would DELETE every file upstream stopped tracking (Transient/,
    # 2026-10-18); it keeps them on disk and otherwise behaves exactly like `git reset --keep`.
    if before_reset:
        before_reset()
    try:
        with clone_lock(top) if pinned is not None else contextlib.nullcontext():
            note = _move_branch(
                top, head, tip,
                moved_msg="HEAD moved from %s to %%s while the replay ran (a commit landed in this clone from outside "
                          "this publish). Not resetting: that would discard it. Nothing was lost; re-run ./publish."
                          % head[:12])
    except Refuse as e:
        if pinned is not None and not rebuilt and "HEAD moved" in str(e):
            raise Stranded(str(e), tip) from e
        raise
    except seat_sync.DirtyConflict as e:
        msg = ("origin/main changed a file with uncommitted edits, and they really overlap, so this clone's branch was "
               "not moved. Your commit is intact on HEAD and the edit was not touched. Commit or move that edit, then "
               "re-run ./publish or ./sync.\n%s%s" % (blockers(top, head, tip), e))
        if rebuilt:                                      # the DLL rebuild needs the branch moved; do not land half of it
            raise Refuse(msg)
        raise Stranded(msg, tip)
    except seat_sync.Refused as e:
        now = run(top, "rev-parse", "HEAD", check=False).stdout.strip()
        if isinstance(e, seat_sync.Displaced) or now != head:
            # the branch DID move: never say "nothing was lost" here (BENCH 2026-12-19: it said so while a peer's commit
            # sat only on a rescue ref; RIMMANDRAKE_FIX_PUBLISH_DROPPING_A_SEAT_S_OWN_LOCAL_COMMIT)
            raise Refuse("NOT LANDED: nothing was pushed. This clone's branch moved from %s to %s, and %s"
                         % (head[:12], now[:12], e))
        raise Refuse("the branch was not moved. Your commit is intact on HEAD and nothing was lost; re-run ./publish.\n"
                     "%s%s" % (blockers(top, head, tip), e))
    if note:
        print("moved the branch: %s" % note)
    now = out(top, "rev-parse", "HEAD")
    if now != tip:
        # a commit made in this clone during the move was put back on top of the replay (seat_sync._reapply_displaced)
        on_top = [ln[:12] + ln[40:] for ln in out(top, "log", "--format=%H %s", "%s..%s" % (tip, now)).splitlines()]
        msg = ("%d commit(s) made in this clone while this publish moved the branch, now on top of this publish's replay %s: "
               "%s. They did not pass this publish's door; run ./publish to land them."
               % (len(on_top), tip[:12], "; ".join(on_top)))
        if rebuilt or pinned is None:
            # a DLL rebuild commits on HEAD, and an unpinned retry replays HEAD: either would land the commits on top
            # unchecked, so nothing is pushed
            raise Refuse("NOT LANDED: nothing was pushed. " + msg + " This run's commit is on the branch under them.")
        raise Carried(msg, tip)
    return rebuilt


def validate_replay_resolution(top, head, up):
    """Refuse changed observed blobs after replay, prepared repair or an origin retry."""
    import publish_replay_resolution
    publish_replay_resolution.validate(sys.modules[__name__], top, head, up, _REPLAY_RESOLUTION)


def validate_ejected_repair(top, head, up):
    """Every restored candidate passes its original ejecting checks immediately before push."""
    import publish_ejected_repair
    publish_ejected_repair.validate(sys.modules[__name__], top, head, up, _RESTORE_EJECTED)


def restores_ejected(top, up, head):
    """True when a commit of up..head restores an ejected one: only then does validate_ejected_repair run checks."""
    import publish_ejected_repair
    return bool(_RESTORE_EJECTED or publish_ejected_repair.markers(sys.modules[__name__], top, up, head))


def replay(top, up, head, say=print):
    """-> (tip, rebuilt): HEAD's local commits re-created on `up` by plumbing only (merge-tree + commit-tree; no index,
    no worktree, no ref moved), and the DLLs whose pairs took origin's side. rebase() moves the branch to `tip`;
    landing_rev() judges `tip` at the door. Raises Refuse on a merge or a real conflict."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    rebuilt = set()
    # Nothing local but behind: still move, carrying dirty files, or an unattended clone (the dispatch clone) whose
    # publishes find nothing to commit stays behind for good and lints its stale HEAD
    # (RIMMANDRAKE_UNSTICK_DISPATCH_CLONE_PUBLISH_LINT_REFUSES_HEAD).
    behind_only = is_ancestor(top, head, up)
    # git cherry never lists a merge, so a resolution edited inside one would vanish at the reset: ask rev-list
    merges = [] if behind_only else out(top, "rev-list", "--merges", "%s..%s" % (up, head)).split()
    if merges:
        raise Refuse("local commit %s is a merge; publish cannot replay it" % merges[0][:12])
    todo = [] if behind_only else [ln[2:].strip() for ln in out(top, "cherry", up, head).splitlines()
                                   if ln.startswith("+")]
    # git cherry calls a landed commit unlanded when it touches a union shard (the patch-id context differs), and its
    # replay re-adds files origin has since moved or deleted (RIMMANDRAKE_SKIP_LANDED_TWINS_PUBLISH_REPLAY_RESURRECTS_FILES)
    if todo:
        sg, base = seat_sync.Git(top), out(top, "merge-base", up, head)
        kept = []
        for c in todo:
            try:
                twin = seat_sync.landed_twin(sg, up, c, base)
            except seat_sync.Refused:                    # a git error proves nothing: replay it as before
                twin = None
            if twin is None:
                kept.append(c)
            else:
                say("%s is already on origin%s; not replaying it" % (c[:12], " as " + twin[:12] if twin else ""))
        todo = kept
    import publish_ejected_repair
    tip = publish_ejected_repair.restore(sys.modules[__name__], top, up, head, _RESTORE_EJECTED, say=say)
    for c in todo:
        resolved = None
        r = run(top, "merge-tree", "--write-tree", "--name-only", "--merge-base=%s^" % c, tip, c, check=False)
        tree = r.stdout.split("\n", 1)[0].strip()
        if r.returncode:
            paths = r.stdout.split("\n\n", 1)[0].splitlines()[1:]
            if not paths:
                raise Refuse("git merge-tree failed replaying %s: %s" % (c[:12], r.stderr.strip()))
            conflicts = [p for p in paths if not is_dll_pair_path(p)]
            if conflicts:
                import publish_replay_resolution
                tree, resolved = publish_replay_resolution.resolve(
                    sys.modules[__name__], top, up, head, c, tree, conflicts, _REPLAY_RESOLUTION)
                say("used observed committed replay resolution for " + ", ".join(conflicts))
            paths = [p for p in paths if is_dll_pair_path(p)]
            # Only committed DLL/.srchash pairs conflict: take origin's side; land() rebuilds them from the
            # committed source once the branch has moved, so neither side's binary is trusted.
            if paths:
                tree = take_side(top, tree, tip, c, paths)
            rebuilt.update(dll_of(p) for p in paths)
            if paths:
                say("replay of %s: DLL conflict in %s; took origin's side, will rebuild from committed source"
                  % (c[:12], ", ".join(sorted(set(paths)))))
        tree = dedupe_shards(top, tree, tip, c)
        if tree == out(top, "rev-parse", tip + "^{tree}"):
            continue                                     # nothing left of it: a DLL pair, or already on origin
        meta = out(top, "show", "-s", "--format=%an%x00%ae%x00%aI", c).split("\0")
        env = git_env(GIT_AUTHOR_NAME=meta[0], GIT_AUTHOR_EMAIL=meta[1], GIT_AUTHOR_DATE=meta[2])
        body = out(top, "show", "-s", "--format=%B", c) + "\n"
        if resolved:
            body += "\nPublish-resolves-replay: " + resolved + "\n"
        tip = subprocess.run(["git", "commit-tree", tree, "-p", tip, "-F", "-"], cwd=top, input=body, env=env,
                             capture_output=True, text=True, check=True, timeout=GIT_TIMEOUT_S).stdout.strip()
    return tip, rebuilt


# ---- committed mod DLLs at landing -------------------------------------------------------------------------
# A DLL cannot merge, and a rebuilt one depends on every commit under it, so publish (the one place a commit is
# landed) owns it: a replay conflict on DLL/.srchash pairs alone takes origin's side and rebuilds; a
# DLL_SOURCE_STAMP_GUARD_1 refusal rebuilds and retries once. The build runs in a throwaway src-only clone at the
# COMMITTED HEAD, never the seat's worktree, so peers' uncommitted C# cannot leak into it (2026-10-22).
SCRATCH_ROOT = os.environ.get("PUBLISH_SCRATCH_ROOT")      # default: <RM_ROOT>/scratch/<SEAT>
GUARD_TAG = "DLL_SOURCE_STAMP_GUARD_1"


def is_dll_pair_path(p):
    return p.endswith(".dll.srchash") or (p.endswith(".dll") and "/Assemblies/" in p)


def dll_of(p):
    return p[:-len(".srchash")] if p.endswith(".srchash") else p


def take_side(top, tree, tip, c, paths):
    """`tree` with every path in `paths` set to origin's (`tip`) blob, or the commit's when origin has none."""
    import tempfile
    fd, idx = tempfile.mkstemp(prefix="publish-idx-", dir=out(top, "rev-parse", "--absolute-git-dir"))
    os.close(fd)
    env = git_env(GIT_INDEX_FILE=idx)
    try:
        def g(*a):
            return subprocess.run(["git", *a], cwd=top, env=env, capture_output=True, text=True, errors="surrogateescape",
                                  check=True).stdout
        g("read-tree", tree)
        for p in paths:
            ent = out(top, "ls-tree", tip, "--", p) or out(top, "ls-tree", c, "--", p)
            if ent:
                mode, _, blob = ent.split("\t", 1)[0].split()
                g("update-index", "--add", "--cacheinfo", "%s,%s,%s" % (mode, blob, p))
            else:
                g("update-index", "--force-remove", "--", p)
        return g("write-tree").strip()
    finally:
        os.unlink(idx)


def _blob(top, rev, path):
    """`path` at `rev` as bytes, or None where it does not exist."""
    r = subprocess.run(["git", "cat-file", "blob", "%s:%s" % (rev, path)], cwd=top, capture_output=True,
                       env=git_env(), timeout=GIT_TIMEOUT_S)
    return r.stdout if r.returncode == 0 else None


def dedupe_shards(top, tree, tip, c):
    """`tree` with each append-only (merge=union) shard `c` touched rebuilt as origin's bytes plus only the lines `c`
    appended that origin does not already hold (LEDGER_UNION_DEDUPE_PUBLISH_DOUBLED_LINES). git's union keeps BOTH
    sides of a hunk, so a line origin already landed under other lines (another clone, the belt) was written again
    on every replay: 268 byte-identical twins in BENCH.jsonl. seat_sync.union_delta is the rule the clone's own move
    uses; where it says these are not plain appends (None), merge-tree's result stands untouched."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    touched = out(top, "diff", "--name-only", "%s^" % c, c).splitlines()
    shards = sorted(seat_sync.union_paths(seat_sync.Git(top), touched)) if touched else []
    fixed = {}
    for p in shards:
        mine, base, theirs = _blob(top, c, p), _blob(top, c + "^", p), _blob(top, tip, p)
        if mine is None or (base is None and theirs is None):
            continue                                     # deleted, or new/renamed by c: not an append, merge-tree's
        theirs, base = theirs or b"", base or b""
        delta = seat_sync.union_delta(theirs, base, mine)
        if delta is None:
            continue
        want = theirs + delta
        if want != _blob(top, tree, p):
            fixed[p] = want
    if not fixed:
        return tree
    import tempfile
    fd, idx = tempfile.mkstemp(prefix="publish-idx-", dir=out(top, "rev-parse", "--absolute-git-dir"))
    os.close(fd)
    env = git_env(GIT_INDEX_FILE=idx)
    try:
        def g(*a, inp=None):
            return subprocess.run(["git", *a], cwd=top, env=env, input=inp, capture_output=True, check=True,
                                  timeout=GIT_TIMEOUT_S).stdout
        g("read-tree", tree)
        for p, data in fixed.items():
            blob = g("hash-object", "-w", "--stdin", inp=data).decode().strip()
            mode = (out(top, "ls-tree", tree, "--", p).split() or ["100644"])[0]
            g("update-index", "--add", "--cacheinfo", "%s,%s,%s" % (mode, blob, p))
        return g("write-tree").decode().strip()
    finally:
        os.unlink(idx)


def blockers(top, head, tip):
    """Which uncommitted paths stopped `reset --keep`, with their mtimes (git cannot say whose they are)."""
    moved = set(out(top, "diff", "--name-only", head, tip).splitlines())
    dirty = [ln[3:] for ln in run(top, "status", "--porcelain", "--untracked-files=no").stdout.splitlines()]
    hit = sorted(p for p in dirty if p in moved)
    if not hit:
        return ""
    stamp = lambda p: time.strftime("%H:%M", time.localtime(os.path.getmtime(os.path.join(top, p)))) \
        if os.path.exists(os.path.join(top, p)) else "deleted"
    return ("Blocking uncommitted paths (owner unknown to git; edited at): %s\n"
            % ", ".join("%s (%s)" % (p, stamp(p)) for p in hit))


def winbuild(scratch, csproj):
    """Build `csproj` (absolute, inside `scratch`) with scratch's own winbuild.py. Selftest hook."""
    r = subprocess.run([sys.executable or "python3", os.path.join(scratch, "src/RimMandrake/Utils/winbuild.py"),
                        csproj, "--", "--no-incremental"],          # obj/ cache built a stale DLL once (lesson 22:36Z)
                       # budget: danger=a hung winbuild holds a landing; never reached in the 14 days to 2026-11-24; no record
                       # budget: of its run
                       cwd=scratch, capture_output=True, text=True, timeout=1200)
    return r.returncode, (r.stdout + r.stderr).strip()


def rebuild_dlls(top, dlls):
    """Rebuild each DLL from the source committed at HEAD and commit the .dll+.srchash pairs. Returns the sha."""
    import shutil
    import tempfile
    dlls = sorted(dlls)
    pairs = [q for d in dlls for q in (d, d + ".srchash")]
    dirty = [ln[3:] for ln in run(top, "status", "--porcelain", "--", *pairs).stdout.splitlines()]
    if dirty:
        raise Refuse("a DLL needs rebuilding from committed source, but this clone has uncommitted edits to: %s "
                     "(not mine to overwrite). Your commit is intact on HEAD." % ", ".join(dirty))
    head = out(top, "rev-parse", "HEAD")
    root = SCRATCH_ROOT or os.path.join(RM_ROOT, "scratch", os.path.basename(top).upper())
    os.makedirs(root, exist_ok=True)
    scratch = tempfile.mkdtemp(prefix="publish-dll-", dir=root)
    try:
        for a in (["clone", "-q", "--shared", "--no-checkout", top, scratch],
                  ["-C", scratch, "sparse-checkout", "set", "src"],
                  ["-C", scratch, "checkout", "-q", "--detach", head]):
            r = subprocess.run(["git", *a], capture_output=True, text=True)
            if r.returncode:
                raise Refuse("scratch clone for the DLL rebuild failed: git %s: %s" % (a[0], r.stderr.strip()))
        projects = {}
        for d in dlls:
            first = out(top, "show", "%s:%s.srchash" % (head, d)).splitlines()[:1]
            if not first or not first[0].startswith("# project:"):
                raise Refuse("%s.srchash at HEAD names no '# project:'; cannot tell what to rebuild" % d)
            projects.setdefault("src/" + first[0][len("# project:"):].strip(), []).append(d)
        for proj, ds in sorted(projects.items()):
            print("rebuilding %s from committed source %s (scratch clone)" % (proj, head[:12]), flush=True)
            rc, log = winbuild(scratch, os.path.join(scratch, proj))
            if rc:
                raise Refuse("rebuild of %s failed (rc %d); your commit is intact on HEAD:\n%s"
                             % (proj, rc, "\n".join(log.splitlines()[-15:])))
            for d in ds:
                for q in (d, d + ".srchash"):
                    if not os.path.exists(os.path.join(scratch, q)):
                        raise Refuse("rebuild of %s wrote no %s" % (proj, q))
        install_pairs(top, head, scratch, pairs)
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
    sha = commit(top, pairs, "Rebuild %s from committed source at landing\n\nBuilt by ./publish in a src-only "
                 "scratch clone of %s.\n" % (", ".join(os.path.basename(d) for d in dlls), head[:12]))
    if sha:
        print("committed rebuilt %s as %s" % (", ".join(dlls), sha[:12]))
    return sha


def install_pairs(top, head, scratch, pairs):
    """Put the rebuilt files into the worktree only where each still holds HEAD's bytes. The build takes minutes and the
    dirty check ran before it, so a peer's save in between was overwritten by a blind replace (Codex, 2026-11-01). Each
    file goes in by atomic swap (seat_sync._exchange) and the displaced bytes are checked: anything but HEAD's goes
    straight back, every file already swapped is swapped back too, and the landing refuses naming the path. The undo
    displaces atomically too and checks what it displaced (PUBLISH_ROLLBACK_FIX_RACE_STILL_AJAR): a compare-then-swap
    or compare-then-unlink lost a save landing in between. No side file is deleted unless it holds bytes this call
    owns (HEAD's or the rebuild's); any other is kept and named on stderr."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    def at_head(q):
        r = subprocess.run(["git", "cat-file", "blob", "%s:%s" % (head, q)], cwd=top, capture_output=True,
                           timeout=GIT_TIMEOUT_S)
        return r.stdout if r.returncode == 0 else None
    def read(path):
        return open(path, "rb").read() if os.path.isfile(path) and not os.path.islink(path) else None
    def settle(side, *ours):                             # delete a side file only when it holds bytes we own
        if not os.path.lexists(side):
            return
        b = read(side)
        if b is not None and any(b == o for o in ours if o is not None):
            os.unlink(side)
        else:
            print("KEPT %s: it holds bytes publish did not write (a save landing during the DLL install); "
                  "nothing was deleted" % side, file=sys.stderr, flush=True)
    def undo(dst, tmp, want, new):
        """Take one installed file back out. Displace first (atomic), then prove the displaced bytes were ours."""
        if tmp is None:                                  # absent at HEAD: move it aside, never unlink blind
            hold = "%s.publish-undo-%d" % (dst, os.getpid())
            try:
                os.rename(dst, hold)
            except FileNotFoundError:
                return
            if read(hold) == new:
                os.unlink(hold)
                return
            try:                                         # a peer saved over ours: put it back, never clobbering
                os.link(hold, dst)
            except FileExistsError:
                pass
            else:
                os.unlink(hold)
                return
            settle(hold)
            return
        seat_sync._exchange(tmp, dst)                    # tmp held HEAD's bytes; now it holds what dst held
        if read(tmp) == new:
            settle(tmp, new)
            return
        seat_sync._exchange(tmp, dst)                    # a peer's save was displaced: it goes back to dst
        settle(tmp, want, new)
    done = []                                            # (worktree path, tmp holding HEAD's bytes, HEAD's, new)
    try:
        for q in pairs:
            dst, tmp, want = os.path.join(top, q), os.path.join(top, q) + ".publish-tmp", at_head(q)
            new = open(os.path.join(scratch, q), "rb").read()
            if read(dst) != want:
                raise Refuse("%s changed in the worktree while the DLL rebuilt (a save that is not mine to overwrite); "
                             "left as it is, nothing installed. Your commit is intact on HEAD." % q)
            with open(tmp, "wb") as f:
                f.write(new)
            if want is None:                             # absent at HEAD and still absent: link never clobbers
                try:
                    os.link(tmp, dst)
                except FileExistsError:
                    raise Refuse("%s appeared in the worktree while the DLL rebuilt; left as it is." % q)
                finally:
                    os.unlink(tmp)
                done.append((dst, None, None, new))
                continue
            seat_sync._exchange(tmp, dst)
            if read(tmp) != want:                        # a save landed between the compare and the swap
                seat_sync._exchange(tmp, dst)
                settle(tmp, new)
                raise Refuse("%s changed in the worktree while the DLL rebuilt (a save that is not mine to "
                             "overwrite); left as it is, nothing installed. Your commit is intact on HEAD." % q)
            done.append((dst, tmp, want, new))
    except BaseException:
        for dst, tmp, want, new in reversed(done):       # put HEAD's bytes back, unless someone wrote since
            undo(dst, tmp, want, new)
        raise
    else:
        for _, tmp, want, _ in done:
            if tmp:
                settle(tmp, want)


def guard_dlls(err):
    """DLL paths a DLL_SOURCE_STAMP_GUARD_1 refusal names, or an empty set when it is not that refusal."""
    if GUARD_TAG not in err:
        return set()
    return {m.group(2) for m in re.finditer(r"^(?:remote: )?\s*(MISMATCH|STAMP_MISSING) (\S+\.dll)\s*$", err, re.M)}


def warn_stranded(stranded):
    if isinstance(stranded, Carried):
        print("LANDED; LEFT ON THIS CLONE'S BRANCH, NOT LANDED: %s" % stranded)
    elif stranded:
        print("LANDED, CLONE NOT MOVED: %s" % stranded)


def _carry_landed_repair(top, unrepaired, landed):
    import seat_sync
    try:
        _move_branch(top, unrepaired, landed,
                     moved_msg="HEAD moved during the publish repair. The repair is on origin.")
    except (Refuse, seat_sync.Refused, OSError, subprocess.SubprocessError) as error:
        return str(error)
    return None


class Landed(str):
    """The sha land() returns. `pushed` is False when nothing of this clone was left to push (origin already held it, so
    the sha is origin's tip, which may be another writer's later commit), else True: the sha is the replay this try
    pushed."""
    def __new__(cls, sha, pushed):
        self = super().__new__(cls, sha)
        self.pushed = pushed
        return self


def land(top, *, push_fence=None, prepare=None, priority=False, pinned=None, recheck=None):
    """Replay onto origin and push, retried while origin moves under it. Each try's fetch, replay and push hold the
    machine-wide push lock (push_lock); the classification and the pause between tries do not. A retry repeats only
    what the moved origin can change. A repair is prepared on the replay each time outside the machine lock.
    `pinned`: when set, replay and push that commit rather than HEAD if HEAD moved after the ask. `recheck`: callable
    (candidate, up) run outside push_lock when origin moved since the door checks finished (`recheck.needed(up)`).
    -> a Landed sha."""
    dest, track, label = target_ref(top)
    guard_retried, fails, unconfirmed = False, 0, 0
    for attempt in itertools.count():
        stranded = landed = None
        with (push_lock(priority=True) if priority else push_lock()) as lk:
            try:
                rebuilt = rebase(top, pinned=pinned)
                if rebuilt:
                    with lk.released(), (clone_lock(top) if pinned is not None else contextlib.nullcontext()):
                        rebuild_dlls(top, rebuilt)
                head = out(top, "rev-parse", "HEAD")
                if pinned is not None and not ref_exists(top, track):
                    head = pinned
                elif pinned is not None:
                    # this publish moved the branch itself (the replay, a DLL rebuild commit): the ask follows it, so a
                    # retry after origin moves does not read its own commit as "HEAD moved after the ask"
                    # (selftest_publish_own_move_keeps_ask.py; three refusals in a row, FlowWorks landing 2026-12-12)
                    pinned = head
            except Stranded as s:
                stranded, head = s, s.tip                # land the replay; only this clone's branch waits
            up = out(top, "rev-parse", track) if ref_exists(top, track) else None
            unrepaired = head
            if recheck is not None and up and not (label == BRANCH and is_ancestor(top, head, track)):
                # given up only for real work: a lock given up for nothing let a peer push in the gap, and cost a whole try
                with lk.released() if recheck.needed(up) else contextlib.nullcontext():
                    recheck(head, up)
            if prepare is not None:
                with lk.released():
                    head = prepare(head)
            if up:
                validate_replay_resolution(top, head, up)
                with lk.released() if restores_ejected(top, up, head) else contextlib.nullcontext():
                    validate_ejected_repair(top, head, up)
            if label == BRANCH and is_ancestor(top, head, track):
                landed = "nothing local left to push"
            else:
                if before_push:
                    before_push(attempt)
                # A specialised publisher can bind its evidence to the replay each try.
                # Run the same push and hooks under that publisher's final admission.
                with push_fence(head, up) if push_fence else contextlib.nullcontext():
                    r = run(top, "push", "-q", REMOTE, "%s:%s" % (head, dest), check=False)
                # A push that exited 0 has already moved the tracking ref (git updates it on push), so no fetch follows
                # it (tail_profile REPORT.md 2026-12-16: 0.9-3.0 s a fetch, inside the push lock). On failure the fetch
                # is the ambiguity check before any retry: the remote may have taken it before we gave up.
                if r.returncode:
                    _fetch(top, check=False)
                if not r.returncode:
                    landed = "pushed"
                elif ref_exists(top, track) and is_ancestor(top, head, track):
                    print("push reported failure but %s already contains %s — it landed" % (label, head[:12]))
                    landed = "taken"
                err = (r.stderr or r.stdout).strip()
                # origin moved since this try's fetch: the failure is the race, whatever words it took (two pushes at
                # once read "[remote rejected] ... cannot lock ref", "failed to push some refs"), as land_ledger reads it
                moved = ref_exists(top, track) and out(top, "rev-parse", track) != up
        if landed:
            if not stranded and head != unrepaired:
                with clone_lock(top) if pinned is not None else contextlib.nullcontext():
                    stranded = _carry_landed_repair(top, unrepaired, head)
            warn_stranded(stranded)
            return Landed(head, landed != "nothing local left to push")
        if moved and label == BRANCH:
            fails, unconfirmed = 0, 0
            print("origin moved (attempt %d); rebasing and retrying" % (attempt + 1))
            time.sleep(min(0.5 * (attempt + 1), RACE_PAUSE_MAX_S))
            continue
        bad = guard_dlls(err)
        if bad:
            if stranded:
                raise Refuse("the DLL/source-stamp guard refused, and this clone's branch cannot move to rebuild:\n"
                             "%s\n%s" % (stranded, err))
            if guard_retried:
                raise Refuse("the DLL/source-stamp guard refused again after a rebuild from committed source:\n%s"
                             % err)
            guard_retried = True
            print("pre-push %s refused %s; rebuilding from committed source and retrying once"
                  % (GUARD_TAG, ", ".join(sorted(bad))))
            with clone_lock(top) if pinned is not None else contextlib.nullcontext():
                rebuild_dlls(top, bad)
            continue
        race = moved or re.search(r"non-fast-forward|fetch first|\[rejected\]|failed to update ref", err)
        if not race and re.search(r"^pre-push REFUSED", err, re.M):
            # RIMMANDRAKE_STOP_RETRYING_A_PRE_PUSH_REFUSAL: a hook's verdict, not a race; retrying hid its reason
            raise Refuse("push refused by the pre-push hook (nothing pushed):\n%s" % err)
        if not race:
            fails += 1
            if fails < PUSH_FAIL_TRIES:
                print("push failed (%s); retrying" % err.splitlines()[-1] if err else "push failed")
                time.sleep(min(2 ** (fails - 1), 20))
                continue
            raise Refuse("push failed: %s" % err)
        if label != BRANCH:
            raise Refuse("%s already holds a submission this one does not contain — the seat has not "
                         "landed it yet (it deletes the submit ref when it does). Not forcing.\n%s"
                         % (label, err))
        unconfirmed += 1
        if unconfirmed >= MAX_TRIES:
            raise Refuse("origin did not move: could not land after %d push rejections (limit %d): %s"
                         % (unconfirmed, MAX_TRIES, err))
        print("push rejected without a readable move of origin (attempt %d); retrying" % (attempt + 1))
        time.sleep(min(0.5 * (attempt + 1), RACE_PAUSE_MAX_S))


def _owed_lines(ours, base, theirs):
    """-> the bytes this clone appended to a shard that origin does not hold, each line once, in our order; None when they
    cannot be told (a torn last line). A base line that origin removed is not an append, so it is not put back."""
    if (ours and not ours.endswith(b"\n")) or (theirs and not theirs.endswith(b"\n")):
        return None
    held = collections.Counter(base.splitlines(True))
    up = set(theirs.splitlines(True))
    new = []
    for ln in ours.splitlines(True):
        if held[ln]:
            held[ln] -= 1
        elif ln not in up:
            up.add(ln)
            new.append(ln)
    return b"".join(new)


def land_ledger(top, named, msg, *, priority=False):
    """Land ONLY these ledger shards' new lines on origin/main by plumbing: no clone lock, no local commit, no peer's
    commit, no whole-tree check (the list skips ledger shards anyway). Then level the clone when no publish holds it.
    -> the landed sha, or None when this cannot be done here (the caller takes the ordinary route).
    Why: 1,146 ledger landings of 2026-11-22/23 waited 17 s at p50, 96 s at p90 and 677 s at p99 behind a peer's publish
    and its tests (boundary design/specs/2026-11-22-ledger-write-lands-its-shard/boundary.md)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    g = seat_sync.Git(top)
    dest, track, _ = target_ref(top)

    def blob(rev, p):
        """-> the shard's bytes at rev, b"" where rev has no such path, None when it is there and cannot be read."""
        r = subprocess.run(["git", "cat-file", "blob", "%s:%s" % (rev, p)], cwd=top, capture_output=True,
                           timeout=GIT_TIMEOUT_S)
        if not r.returncode:
            return r.stdout
        there = subprocess.run(["git", "rev-parse", "-q", "--verify", "%s:%s" % (rev, p)], cwd=top, capture_output=True,
                               timeout=GIT_TIMEOUT_S)
        return None if not there.returncode else b""

    def one(attempt):
        """One try, under the push lock: fetch, replay the lines, push. -> ("landed"|"held", sha), ("race", None) or
        ("route", None) when the ordinary route must take it."""
        if _fetch(top, check=False).returncode or not ref_exists(top, track):
            return "route", None
        up = out(top, "rev-parse", track)
        base = run(top, "merge-base", "HEAD", up, check=False).stdout.strip()
        if not base:
            return "route", None
        idx = os.path.join(out(top, "rev-parse", "--absolute-git-dir"), "ledger-landing.%d.idx" % os.getpid())
        env = git_env(GIT_INDEX_FILE=idx)

        def plumb(*a, inp=None):
            r = subprocess.run(["git", *a], cwd=top, env=env, input=inp, capture_output=True, timeout=GIT_TIMEOUT_S)
            if r.returncode:
                raise Refuse("git %s failed: %s" % (a[0], r.stderr.decode("utf-8", "replace").strip()))
            return r.stdout.decode().strip()
        try:
            plumb("read-tree", up)
            changed, taken_out = False, False
            for p in named:
                ours, theirs, was = seat_sync._read_shard(g, p), blob(up, p), blob(base, p)
                new = None if None in (ours, theirs, was) else _owed_lines(ours, was, theirs)
                if new is None:
                    return "route", None
                taken_out |= bool(collections.Counter(was.splitlines(True)) - collections.Counter(ours.splitlines(True)))
                if new:
                    changed = True
                    sha = plumb("hash-object", "-w", "--stdin", inp=theirs + new)
                    plumb("update-index", "--add", "--cacheinfo", "100644,%s,%s" % (sha, p))
            if not changed:
                if taken_out:                            # a line removed here is no append: the ordinary route commits it
                    return "route", None
                # another writer's landing in this clone carried our lines: they are on origin, in the commit that says so
                held = out(top, "log", "-1", "--format=%H", up, "--", *named)
                if held:
                    print("already on %s/%s: another landing carried these lines" % (REMOTE, BRANCH))
                    return "held", held
                return "route", None
            tip = plumb("commit-tree", plumb("write-tree"), "-p", up, "-F", "-", inp=msg.encode())
        finally:
            for f in (idx, idx + ".lock"):
                if os.path.exists(f):
                    os.unlink(f)
        if before_push:
            before_push(attempt)
        with judge_file_publication(named):
            r = run(top, "push", "-q", REMOTE, "%s:%s" % (tip, dest), check=False)
        if r.returncode:                                 # a push that exited 0 moved the tracking ref itself (as in land())
            _fetch(top, check=False)
        if not r.returncode or (ref_exists(top, track) and is_ancestor(top, tip, track)):
            return "landed", tip
        err = (r.stderr or r.stdout).strip()
        # origin moved since this try's fetch: the failure is the race, whatever words it took (git's "[remote rejected]
        # cannot lock ref", or the lint's NOT_APPEND against the newer tip). A verdict on the lines repeats on the next try.
        moved = ref_exists(top, track) and out(top, "rev-parse", track) != up
        if not moved and re.search(r"^pre-push REFUSED", err, re.M):
            raise Refuse("push refused by the pre-push hook (nothing pushed):\n%s" % err)
        if not moved and not re.search(r"non-fast-forward|fetch first|\[rejected\]|failed to update ref", err):
            return "route", None                         # the ordinary route retries it and names the cause
        return ("race" if moved else "unconfirmed"), None
    unconfirmed = 0
    for attempt in itertools.count():
        with (push_lock(priority=True) if priority else push_lock()):
            how, sha = one(attempt)
        if how in ("landed", "held"):
            _level_if_free(top, landed_sha=sha)          # outside the push lock: a sync is this clone's business
            return sha
        if how == "route":
            return None
        unconfirmed = unconfirmed + 1 if how == "unconfirmed" else 0
        if unconfirmed >= MAX_TRIES:
            return None
        time.sleep(min(0.5 * (attempt + 1), RACE_PAUSE_MAX_S))


def _replay_unlanded_after_ledger(top, track, sync_out):
    """When seat_sync refused because `main` holds unlanded local commits, replay those local commits onto `track`
    by plumbing and move `main` via `_move_branch` (never pushing them and never rebuilding DLLs). -> None when moved,
    else the plain cause string for LANDED, CLONE NOT MOVED."""
    import seat_sync
    cause = next((ln.strip() for ln in reversed(sync_out.splitlines()) if ln.strip()), "seat_sync refused")
    gd = out(top, "rev-parse", "--absolute-git-dir")
    for marker in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD"):
        if os.path.exists(os.path.join(gd, marker)):
            return cause
    branch = run(top, "symbolic-ref", "-q", "--short", "HEAD", check=False).stdout.strip()
    if branch != BRANCH or not ref_exists(top, track):
        return cause
    up = out(top, "rev-parse", track)
    head = out(top, "rev-parse", "HEAD")
    if is_ancestor(top, head, up):
        return cause
    try:
        tip, rebuilt = replay(top, up, head, say=lambda *_: None)
        if rebuilt:
            return "local commit has a DLL conflict with %s (%s); %s" % (track, ", ".join(sorted(rebuilt)), cause)
        if tip != head:
            _move_branch(
                top, head, tip,
                moved_msg="HEAD moved from %s to %%s while levelling after ledger landing" % head[:12])
        return None
    except (Refuse, seat_sync.Refused, OSError, subprocess.SubprocessError) as e:
        return "%s: %s" % (type(e).__name__, e)


def _level_if_free(top, landed_sha=None):
    """After land_ledger: move this clone onto origin/main as ./sync does, unless a publish holds the clone (it moves the
    branch itself). When `main` holds unlanded local commits, replay them onto origin/main in place (never pushing them)
    so the landed ledger lines sit in HEAD's ancestry and the writer's shard stays clean. What cannot move stays as it is
    and prints LANDED, CLONE NOT MOVED with its cause. Never a refusal."""
    import seat_sync
    fd = os.open(lock_path(top), os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return
    try:
        _, track, _ = target_ref(top)
        if landed_sha and (not ref_exists(top, track) or not is_ancestor(top, landed_sha, track)):
            _fetch(top, check=False)
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = seat_sync.main(["--repo", top, "--no-fetch"])
        if rc == 0:
            if landed_sha and (not ref_exists(top, track) or not is_ancestor(top, landed_sha, track)):
                print("LANDED, CLONE NOT MOVED: %s does not yet hold %s" % (track, landed_sha[:12]))
            return
        reason = _replay_unlanded_after_ledger(top, track, buf.getvalue().strip())
        if reason:
            print("LANDED, CLONE NOT MOVED: %s" % reason)
    except Exception as e:  # noqa: BLE001  the landing is done
        print("LANDED, CLONE NOT MOVED: %s: %s" % (type(e).__name__, e))
    finally:
        os.close(fd)


def judge_room(cwd):
    room = os.environ.get("RM_JUDGE_ROOM")
    if room:
        sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "rimflow"))
        import judge_beside as JB
        try:
            JB.refuse_room_publish(cwd, room)
        except JB.Refused as exc:
            raise Refuse(str(exc)) from exc


@contextlib.contextmanager
def judge_file_publication(paths):
    rf = os.path.join(os.path.dirname(__file__), "..", "rimflow")
    if rf not in sys.path:
        sys.path.insert(0, rf)
    import judge_beside as JB
    store = os.path.join(JB.look_store(), "file_holds")
    try:
        with JB.FileHold(store).publication(paths, fixer=os.environ.get("RM_JUDGE_FIXER")):
            yield
    except JB.Refused as exc:
        raise Refuse(str(exc)) from exc


def _verify_recovery(recovery):
    """Verify a --recovery incident claim against told.jsonl, raising Refuse with its path to pass when invalid."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import treecheck_slots
    inc, why = treecheck_slots.verify_recovery_incident(recovery)
    if inc is None:
        raise Refuse(why)
    return inc


def _publish_job():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import publish_job
    return publish_job


def _pin_ref(top, job_id, sha):
    if job_id and sha:
        run(top, "update-ref", "refs/publish-jobs/%s" % job_id, sha, check=False)


def _unpin_ref(top, job_id):
    if job_id:
        run(top, "update-ref", "-d", "refs/publish-jobs/%s" % job_id, check=False)


def publish(top, paths, msg, cwd=None, ledger=False, *, push_fence=None, recovery=None, pinned=None):
    """Paths are relative to `cwd` (the caller's directory; defaults to the repo top). `ledger`: when every path is a
    ledger shard, land only their new lines, past the clone lock (land_ledger); anything else goes the ordinary way.
    `recovery`: an open publish incident id to claim the reserved recovery slot, tree, check slots and push priority.
    `pinned`: optional commit SHA pinned for this publish job.
    Each call appends one line to the door's timing record (door_timing.py; door_keeps_a_timing_record)."""
    DT = _door_timing()
    PJ = _publish_job()
    rec, result = DT.begin(top), "ERROR: the publish ended without a result"
    try:
        sha = _publish_once(top, paths, msg, cwd, ledger, push_fence=push_fence, recovery=recovery, pinned=pinned)
        result = "PUBLISHED %s" % sha if sha else "NOTHING PUBLISHED"
        return sha
    except PJ.JobReplaced as e:
        result = "REPLACED: %s" % e.by
        raise
    except Refuse as e:
        result = DT.result_of_refusal(e)
        raise
    except BaseException as e:
        result = "ERROR: %s" % type(e).__name__
        raise
    finally:
        DT.finish(rec, result)


def _publish_once(top, paths, msg, cwd=None, ledger=False, *, push_fence=None, recovery=None, pinned=None):
    judge_room(cwd or top)
    guard_mnt(top)
    recovery_verified = False
    if recovery is not None:
        inc = _verify_recovery(recovery)
        recovery = inc["id"]
        recovery_verified = True
        _door_timing().note(recovery_incident=recovery)
        print("publish: recovery route claimed for open publish incident %s (cause %s)"
              % (recovery, inc.get("cause")), flush=True)
    with judge_file_publication(rel_paths(top, paths, cwd or top)):
        pass
    if ledger and paths and msg and msg.strip() and not door_skips():
        named = rel_paths(top, paths, cwd or top)
        if all(p.startswith(LEDGER_SHARDS) and p.endswith(".jsonl") for p in named) and not carried_prose_moves(top, named):
            sha = land_ledger(top, named, msg if msg.endswith("\n") else msg + "\n", priority=bool(recovery))
            if sha:
                warn_owner_shard(top, named)
                print("PUBLISHED %s" % sha)
                return sha

    @contextlib.contextmanager
    def fence(head, up):
        cmd = ("diff", "--name-only", "--no-renames", "-z", up, head) if up else (
            "ls-tree", "-r", "--name-only", "-z", head)
        changed = run(top, *cmd).stdout.split("\0")
        with judge_file_publication([p for p in changed if p]), \
             push_fence(head, up) if push_fence else contextlib.nullcontext():
            yield
    return _publish(top, paths, msg, cwd, push_fence=fence, recovery=recovery,
                    _recovery_verified=recovery_verified, pinned=pinned)


def warn_owner_shard(top, named):
    """`--owner-said`, `--by-card`, `ack` and an OWNER-seat `file` write OWNER.jsonl, not the seat's shard, so a landing that names
    only the seat's shard ends green with his ruling still unpublished. Loud, not refused: a helper may rightly not own those lines.
    Silent when origin/main holds every line of the clone's copy: in a held clone land_ledger lands them without moving
    the branch, so `git status` still shows them."""
    if OWNER_SHARD in named or not run(top, "status", "--porcelain", "--", OWNER_SHARD).stdout.strip():
        return
    _, track, _ = target_ref(top)
    try:
        with open(os.path.join(top, OWNER_SHARD), "rb") as f:
            ours = f.read()
    except OSError:
        ours = None
    theirs = _blob(top, track, OWNER_SHARD) if ours is not None and ref_exists(top, track) else None
    if theirs is not None and _owed_lines(ours, b"", theirs) == b"":
        return
    print("WARNING: %s has unpublished events and you did not name it. His rulings stay on this clone until it lands: name it." % OWNER_SHARD)


TREE_CHECKS = os.path.join("src", "RimMandrake", "Utils", "publish_tree_checks.json")


def tree_selection(top, changed, cfg, *, missing=(), modes=None):
    """Select whole-tree checks from declared inputs and the local Python import graph, less the Maturation tests that
    maturation_tests_off.json switches off (a skip line says how many)."""
    kept, skipped = _maturation_off().split(_tree_selection(top, changed, cfg, missing=missing, modes=modes), top)
    _maturation_off().say(len(skipped), "tree checks", "check")
    return kept


def _tree_selection(top, changed, cfg, *, missing=(), modes=None):
    # the_could_not_look_lint_reports_and_does_not_block: a `nightly_only` row runs in the nightly alone, never at the door
    # or the tip check (tree_selection is their one selection of whole-tree rows)
    checks = [c for c in cfg.get("checks", ()) if not c.get("nightly_only")]
    if changed is None or TREE_CHECKS in changed:
        return list(checks)
    if not changed:
        return []
    changes = set(changed)
    code_changes = {p for p in changes if p.endswith((".py", ".json"))}
    pipeline = pipeline_cfg(top) if any(c.get("pipeline_suffixes") for c in checks) else None
    selected = []
    for c in checks:
        inputs = c.get("inputs")
        excluded = c.get("exclude_inputs", ())
        suffixes = c.get("pipeline_suffixes", ())
        if (not isinstance(inputs, list) or not all(isinstance(g, str) and g for g in inputs)
                or not isinstance(excluded, (list, tuple)) or not all(isinstance(g, str) and g for g in excluded)
                or not isinstance(suffixes, (list, tuple)) or not all(isinstance(s, str) and s for s in suffixes)
                or (suffixes and pipeline is None)):
            selected.append(c)
            continue
        relevant = {p for p in changes if not any(fnmatch.fnmatchcase(p, x) for x in excluded)}
        listed = any(fnmatch.fnmatchcase(p, g) for p in relevant for g in inputs)
        listed |= bool(suffixes and any(p.endswith(tuple(suffixes)) and pipeline_scope([p], pipeline) for p in relevant))
        if listed or (c.get("file_modes") and (modes is None or modes & changes)) or c["test"] in changes:
            selected.append(c)
        elif code_changes and not c.get("inputs_only"):     # inputs_only: a style-door reader reads the change's files
            try:
                reads = door_inputs(top, c["test"], missing, strict=True)
            except (OSError, SyntaxError, ValueError):
                selected.append(c)
            else:
                if reads & code_changes:
                    selected.append(c)
    return selected


def changed_modes(top, base, rev="HEAD"):
    """True path set for new, removed and mode-changed files in the candidate."""
    r = run(top, "diff", "--raw", "-z", "--no-renames", base, rev, check=False)
    if r.returncode:
        return None
    fields = r.stdout.split("\0")
    modes = set()
    for meta, path in zip(fields[0::2], fields[1::2]):
        old, new, *_ = meta.split()
        if old.removeprefix(":") != new:
            modes.add(path)
    return modes


def _tree_selected(top, changed, cfg, base, *, committed, bypass=True, rev="HEAD"):
    """-> the whole-tree checks the change selects ([] when none or skipped; the reason is printed). bypass=False: the
    door's bypass does not apply (the tip check runs what the door skipped: tip_check_runs_under_the_door_bypass)."""
    if not cfg or changed == [] or (changed and runs_no_tree_check(top, changed, cfg.get("skip_when_only", ()), rev=rev)):
        return []
    skip = door_bypass("RM_PUBLISH_SKIP_TREE_CHECKS", top) if bypass else ""
    if skip:
        print("tree checks SKIPPED by RM_PUBLISH_SKIP_TREE_CHECKS: %s" % skip)
        return []
    listed = _gained_or_lost(top, base[0], rev) if base[0] and committed else None
    missing = {p for p in listed or () if p.endswith(".py") and not os.path.exists(os.path.join(top, p))}
    modes = changed_modes(top, base[0], rev) if base[0] and committed else None
    selected = style_judged_out(tree_selection(top, changed, cfg, missing=missing, modes=modes))
    # style_lints_are_never_deferred: a lint row owed a whole-tree reading runs at this door, selected or not
    selected += [c for c in cfg.get("checks", ()) if c["test"] in _STYLE["whole"] and c not in selected]
    if not selected:
        print("tree checks: no check reads a changed path")
    return selected


def _run_selected_tree(top, changed, cfg, base, *, committed, forms=None, selected=None, deadline=None,
                       estimate=None, allow_mechanical=True, recovery=False):
    if selected is None:
        selected = _tree_selected(top, changed, cfg, base, committed=committed)
    if selected:
        _run_tree_checks(top, dict(cfg, checks=selected), base=base, committed=committed, changed=changed, forms=forms,
                         deadline=deadline, estimate=estimate, allow_mechanical=allow_mechanical, recovery=recovery)


def tree_checks(top, changed, gate=None, *, landing=None):
    """Run the selected whole-tree checks on the committed candidate."""
    if not os.path.isfile(os.path.join(top, TREE_CHECKS)):
        return
    cfg = _committed(top, TREE_CHECKS)
    if changed and runs_no_tree_check(top, changed, cfg.get("skip_when_only", ())):
        return
    # The standalone check has no known delta when called with no paths.
    changed = changed or None
    if gate is not None:
        gate.take("tree checks")
    if not is_clone_top(top):
        return _run_selected_tree(top, changed, cfg, (None, "no committed origin"), committed=False)
    rev, what = landing or landing_rev(top)
    base = door_base(top, rev)
    with full_head_tree(top, rev=rev, what=what, lands=True) as full:
        return _run_selected_tree(full, changed, _committed(full, TREE_CHECKS), base, committed=True)


def runs_no_tree_check(top, changed, skip_globs, rev="HEAD"):
    """True when every changed path is a skip_when_only path or the old half of a close's prose move: items/<ID>.md that
    HEAD no longer holds, with items/closed/<ID>.md in the same change (skip_when_only names items/closed/*.md). So the
    publish of `rimflow close`, a ledger line and that move, takes no tree-check slot
    (RIMMANDRAKE_UNJAM_PUBLISH_DOOR_LEDGER_WAITED_THIRTY_MINUTES: the tick's own close waited 30 min behind two pipeline
    runs, 2026-11-26). New live item prose is not skipped: selftest_retired_era_gone judges item file names."""
    ch = set(changed)
    for p in changed:
        if any(fnmatch.fnmatch(p, g) for g in skip_globs):
            continue
        rest = p[len(ITEMS_DIR):] if p.startswith(ITEMS_DIR) else ""
        if not (rest.endswith(".md") and "/" not in rest and ITEMS_DIR + "closed/" + rest in ch
                and run(top, "cat-file", "-e", "%s:%s" % (rev, p), check=False).returncode != 0):
            return False
    return True


def landing_rev(top, *, require_fetch=False, head_rev="HEAD"):
    """-> (rev, what): head_rev or its replay onto origin/main, with no move of the branch, index or working tree.
    Publish requires a fresh fetch before checking the replay. Standalone whole-tree checks can use the last
    tracking ref if a fetch fails. A replay that cannot be made raises Refuse before either door runs."""
    _fetch(top, check=require_fetch)
    _, track, _label = target_ref(top)
    label = "HEAD" if head_rev == "HEAD" else head_rev[:12]
    if not ref_exists(top, track):
        return head_rev, label
    up, head = out(top, "rev-parse", track), out(top, "rev-parse", head_rev)
    try:
        tip, _rebuilt, up = replay_current(top, track, up, head, say=lambda *_a: None)
    except subprocess.SubprocessError as e:
        raise Refuse("replaying %s onto origin/main %s failed: %s" % (label, up[:12], e)) from e
    return (head, label) if tip == head else (tip, "%s replayed onto origin/main %s" % (label, up[:12]))


def replay_current(top, track, up, head, say=print):
    """Retry a conflict when a fresh fetch supplies different inputs. Preserve a stable overlap for its writers."""
    while not is_ancestor(top, up, head):
        try:
            tip, rebuilt = replay(top, up, head, say=say)
            return tip, rebuilt, up
        except ReplayConflict as error:
            if _fetch(top, check=False).returncode:
                raise
            fresh = out(top, "rev-parse", track)
            if fresh == up or not run(top, "diff", "--quiet", up, fresh, "--", *error.paths, check=False).returncode:
                raise
            print("another writer moved the replay input; retrying the conflict")
            up = fresh
    return head, set(), up


PIPELINE_TESTS = os.path.join("src", "RimMandrake", "Utils", "pipeline_tests.d")   # one file per row (shared_lists.py)
TREECHECK_GATE = ".treecheck-slots"      # under RM_ROOT: one line per machine (treecheck_slots.py)
CHECK_GATE = ".check-slots"              # under RM_ROOT: the machine's bound on live door checks (treecheck_slots.check_slot)


def pipeline_cfg(tree):
    """-> the pipeline test list of the tree at `tree` (shared_lists.read_pipeline_tests: the folder PIPELINE_TESTS, one
    file per row), or None when the tree has none. Raises shared_lists.Unreadable (a ValueError) when a row is bad."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import shared_lists
    return _maturation_off().apply_to_cfg(shared_lists.read_pipeline_tests(tree), tree)


def _maturation_off():
    """The one switch that leaves the Maturation Pipeline's tests out (maturation_tests_off.py, his order 2026-12-20)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import maturation_tests_off
    return maturation_tests_off


# Where the selection and style trees are made: this folder when set (SteveDesktop: /dev/shm/rm-publish, RAM; the same tree
# took 4.4 s there and 22 to 32 s on a disk that stalled, study 2026-12-12), else the clone's .git, as before.
PUBLISH_TREE_ENV = "RM_PUBLISH_TREE_DIR"
# budget: danger=a publish killed mid-run leaves its 821 MB selection tree in RAM until a reboot, and the tmpfs fills; evidence=a tree is deleted only by its own publish's exit (TemporaryDirectory), and a kill skips that; longest=374s (the whole of one publish on SteveDesktop, 2026-12-12), so 86400 s is over 10 times it
PUBLISH_TREE_STALE_S = 86400


def tree_room(gitdir):
    """-> the folder a selection or style tree is made in: PUBLISH_TREE_ENV's folder (made when absent; a tree there older
    than PUBLISH_TREE_STALE_S is removed first), else `gitdir`. A folder that cannot be made falls back to `gitdir`, said."""
    base = os.environ.get(PUBLISH_TREE_ENV, "").strip()
    if not base:
        return gitdir
    try:
        os.makedirs(base, exist_ok=True)
        cutoff = time.time() - PUBLISH_TREE_STALE_S
        for n in os.listdir(base):
            p = os.path.join(base, n)
            if n.startswith(CHECKTREE_PREFIX) and os.path.isdir(p) and os.lstat(p).st_mtime < cutoff:
                shutil.rmtree(p, ignore_errors=True)
        return base
    except OSError as e:
        print("publish: %s=%s cannot be used (%s); the selection and style trees are made in the clone's .git"
              % (PUBLISH_TREE_ENV, base, e), file=sys.stderr, flush=True)
        return gitdir


@contextlib.contextmanager
def selection_tree(top, rev):
    """A candidate index and its Python and JSON files, for selection before any wide slot."""
    gitdir = tree_room(out(top, "rev-parse", "--absolute-git-dir"))
    with tempfile.TemporaryDirectory(prefix=CHECKTREE_PREFIX + "selection-", dir=gitdir) as room:
        run(top, "clone", "-q", "--shared", "--no-checkout", top, room)
        run(room, "sparse-checkout", "set", "--no-cone", "*.py", "*.json")
        run(room, "checkout", "-q", "--detach", rev)
        yield room


# style lints first at the door (design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 1): style_door.py judges
# the change's own files before any other check, with no deadline. 30 of the 38 form-lint breaks of 2026-12-04..11 whose
# culprit commit was found had the lint deferred by the door's budget fit; the style door reads 28 of the 28 culprits red.
STYLE_DOOR = "src/RimMandrake/Utils/style_door.py"
STYLE_TREE = ("/src/RimMandrake/Utils/", "/src/RimMandrake/rimflow/", "/infrastructure/stevedesktop/",
              "/design/specs/*/*.md")
STYLE_SUFFIXES = (".py", ".json", ".sh", ".service", ".timer", ".conf", ".slice", ".path", ".md")
# the door's own reading of its style door, for its own selection only (a tip check or nightly never sets it):
# judged = the whole-tree lint rows that the style door read green on the change (the door does not run them again);
# whole = the rows owed a whole-tree reading (the change edits the lint or its list): never deferred at the door
_STYLE = {"judged": frozenset(), "whole": frozenset()}


@contextlib.contextmanager
def style_tree(top, rev, changed):
    """A sparse checkout of `rev` that holds the lints, their lists, the boundary pages and every changed path."""
    gitdir = tree_room(out(top, "rev-parse", "--absolute-git-dir"))
    with tempfile.TemporaryDirectory(prefix=CHECKTREE_PREFIX + "style-", dir=gitdir) as room:
        run(top, "clone", "-q", "--shared", "--no-checkout", top, room)
        pats = list(STYLE_TREE) + ["/" + re.sub(r"([\[\]*?!#\\])", r"\\\1", p) for p in changed]
        run(room, "sparse-checkout", "set", "--no-cone", *pats)
        run(room, "checkout", "-q", "--detach", rev)
        yield room


def style_gate(top, rev, changed, clone):
    """style_lints_first_at_the_door: -> {"judged": rows, "whole": rows}. Runs the candidate's style_door.py on the paths
    the change edits, before any other check and with no deadline (style_lints_are_never_deferred). A fault refuses the
    publish as a fault of form (Refuse form_only, one REPAIR line each), and writes no record of any mod
    (a_style_red_touches_no_mod_stage). COULD NOT LOOK keeps every whole-tree row (none judged)."""
    none = {"judged": frozenset(), "whole": frozenset()}
    if not changed:
        return none
    t0 = time.monotonic()
    with (style_tree(top, rev, changed) if clone else contextlib.nullcontext(top)) as tree:
        script = os.path.join(tree, STYLE_DOOR)
        if not os.path.isfile(script):
            return none
        listing = os.path.join(tree, ".style_door_paths")
        with open(listing, "w", encoding="utf-8") as fh:
            fh.write("\n".join(changed) + "\n")
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import progress_guard
        try:
            r = progress_guard.run([sys.executable, script, "--files-from", listing], cwd=tree,
                                   env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        except subprocess.TimeoutExpired as e:
            print("style door: ended (%s): UNMEASURED; the whole-tree lint rows run as before" % e, flush=True)
            return none
        finally:
            if not clone:
                os.remove(listing)
    lines = (r.stdout or "").splitlines()
    _door_timing().check("style door", STYLE_DOOR, time.monotonic() - t0, 0.0, r.returncode)
    rows = lambda tag: frozenset(x.split()[-1] for x in lines if x.startswith(tag))   # noqa: E731
    got = {"judged": rows("JUDGED: "), "whole": rows("WHOLE: ")}
    repairs = [x for x in lines if x.startswith("REPAIR: ")]
    if r.returncode == 1 and repairs:
        raise Refuse("style door: %d fault(s) of form in the files this change edits (style_door.py, before every other "
                     "check):\n%s" % (len(repairs), "\n".join("  " + x for x in repairs)),
                     reds=[STYLE_DOOR], outputs={STYLE_DOOR: "\n".join(repairs)}, form_only=True)
    if r.returncode not in (0, 2):
        print("style door: exit %d with no REPAIR line (%s): UNMEASURED; the whole-tree lint rows run as before"
              % (r.returncode, " ".join(((r.stderr or "") + (r.stdout or "")).split()[-30:])), flush=True)
        return none
    for x in lines:
        if x.startswith("UNREAD: "):
            print("style door: " + x, flush=True)
    print("style door: green on %d changed path(s) in %.1f s: %d lint row(s) judged on the change, %d owed a whole-tree "
          "reading with no deadline" % (len(changed), time.monotonic() - t0, len(got["judged"]), len(got["whole"])),
          flush=True)
    return {"judged": frozenset(t for t in got["judged"] if t not in set(changed)), "whole": got["whole"]}


# budget: danger=running slow whole-tree checks outside the wide slot reproduces the wide queue (02-gpt.md A3); ends no work: classifies form checks as inexpensive enough to run before waiting for a wide slot
EARLY_FORM_MAX_S = 5.0


def _is_early_form_check(check):
    """True when `check` is an inexpensive form check suitable to run before waiting for a wide slot."""
    return check.get("form") is True and float(check.get("seconds", 0) or 0) <= EARLY_FORM_MAX_S


def _diff_paths(top, old_rev, new_rev):
    """-> sorted repo-relative paths changed between old_rev and new_rev, or None when git cannot say."""
    r = run(top, "diff", "--name-only", "--no-renames", "-z", old_rev, new_rev, check=False)
    if r.returncode:
        return None
    return sorted({p for p in (r.stdout or "").split("\0") if p})


def _touched_pipeline_checks(tree, checks, moved_paths, moved_listed, store):
    """-> subset of previously-checked pipeline `checks` whose inputs `moved_paths` touched."""
    if not checks:
        return []
    if moved_paths is None or any(p.startswith(PIPELINE_TESTS) for p in moved_paths):
        return list(checks)
    if not moved_paths:
        return []
    from shared_lists import row_name
    DR = _door_reads()
    paths = set(moved_paths) | set(moved_listed or ())
    names = paths if moved_listed is None else set(moved_listed)
    missing = {p for p in (moved_listed or ()) if p.endswith(".py") and not os.path.exists(os.path.join(tree, p))}
    code_changes = {p for p in paths if p.endswith((".py", ".json"))}
    touched = []
    for c in checks:
        test = c["test"]
        row = os.path.join(PIPELINE_TESTS, "tests", row_name(test))
        if (test in paths or row in paths
                or any(fnmatch.fnmatchcase(p, g) for g in c.get("inputs", ()) for p in paths)
                or DR.observed_input(store, test, paths, names)):
            touched.append(c)
            continue
        if code_changes:
            try:
                reads = door_inputs(tree, test, missing, strict=True)
            except (OSError, SyntaxError, ValueError):
                touched.append(c)
            else:
                if reads & code_changes:
                    touched.append(c)
    return touched


def door_checks(top, changed, *, landing=None, forms=None, look=None, allow_mechanical=True, recovery=None,
                _recovery_verified=False, head_rev="HEAD", job_id=None, job_dir=None, check_state=None):
    """Plan on the candidate, run cheap form checks before any wide-slot wait, take a wide slot only when pipeline
    tests will run (enforcing one wide job per run and replacing any unstarted queued wide job of the same run, or
    taking the reserved recovery slot when `recovery` names an open publish incident), and re-run any check whose
    inputs an origin/main move touched against the commit that lands. look: None, or a callable (the publish's
    work_on_main_look) read at each wait report of the slot and before each check batch under it; a true answer ends
    the door with treecheck_slots.LeftTheLine (no further check runs)."""
    if recovery is not None and not _recovery_verified:
        recovery = _verify_recovery(recovery)["id"]
    cfg = _committed(top, TREE_CHECKS)
    pcfg = pipeline_cfg(top)
    if not cfg and not pcfg:
        return tree_checks(top, changed, landing=landing)
    clone = is_clone_top(top)
    _, track, _label = target_ref(top)
    rev, what = (landing or landing_rev(top, head_rev=head_rev)) if clone else ("HEAD", "working tree")
    base = door_base(top, rev) if clone else (None, "no committed origin")
    early_up = out(top, "rev-parse", track) if (clone and ref_exists(top, track)) else None
    legacy = legacy_pipeline_selection()

    def _delta_changed(b, r, cur):
        if not (clone and b[0] and cur is not None):
            return cur
        delta = run(top, "diff", "--name-only", "--no-renames", "-z", b[0], r, check=False)
        if delta.returncode:
            return None
        paths = set(filter(None, delta.stdout.split("\0")))
        return sorted(paths.union(cur) if legacy else paths)

    changed = _delta_changed(base, rev, changed)
    DT = _door_timing()
    DT.note(candidate=rev, base=base[0], changed_paths=changed)
    # style_lints_first_at_the_door: before the selection, any slot or tree wait, the budget and every other check
    _STYLE.update(judged=frozenset(), whole=frozenset())
    style_paths = [p for p in changed or () if not p.startswith("infrastructure/state/")]
    if any(p.endswith(STYLE_SUFFIXES) for p in style_paths):
        _STYLE.update(style_gate(top, rev, style_paths, clone))
    skip_pipe = door_bypass("RM_PUBLISH_SKIP_PIPELINE_CHECKS", top)
    if cfg and changed and runs_no_tree_check(top, changed, cfg.get("skip_when_only", ()), rev=head_rev):
        if not pipeline_scope(changed, pcfg) and (not clone or
                run(top, "diff", "--quiet", rev, "--", TREE_CHECKS, PIPELINE_TESTS, check=False).returncode == 0):
            return
    if clone and run(top, "diff", "--quiet", rev, "--", TREE_CHECKS, PIPELINE_TESTS, check=False).returncode:
        planning = selection_tree(top, rev)
    elif clone and legacy and pipeline_scope(changed, pcfg) and not skip_pipe:
        planning = selection_tree(top, rev)
    else:
        planning = contextlib.nullcontext(top)
    with planning as tree:
        cfg, pcfg = _committed(tree, TREE_CHECKS), pipeline_cfg(tree)
        plan_rev = "HEAD" if tree != top else rev
        in_pipeline = pipeline_scope(changed, pcfg) if legacy else bool(pcfg and changed != [])
        if in_pipeline and skip_pipe:
            print("pipeline checks SKIPPED by RM_PUBLISH_SKIP_PIPELINE_CHECKS: %s" % skip_pipe)
        selected = selected_pipeline(tree, changed, pcfg, base, plan_rev) if in_pipeline and not skip_pipe else []
        planned_tree_sel = _tree_selected(tree, changed, cfg, base, committed=clone, rev=plan_rev)
    is_text = (legacy or not selected) and cfg and text_only(
        changed, cfg.get("skip_when_only", ()), pcfg.get("pipeline_files", ()) if pcfg else ())
    # a fixture repo, or a door run inside a selftest, never reads the machine's budget (a machine setting reaches every
    # door check the process starts: lesson 20261204T060515Z machine-setting-environment-reaches-every-door)
    budget = door_budget(top) if (not recovery and clone and not legacy and changed is not None and holds_the_door(top)
                                  and not os.environ.get("RM_UNDER_SELFTEST")) else None
    wide = not recovery and takes_wide_slot(len(selected), bool(is_text)) and budget is None   # door_never_waits_for_a_slot
    DT.note(lane="recovery" if recovery else ("wide" if wide else "independent"))
    import treecheck_slots
    PJ = _publish_job()
    # A3: run inexpensive form checks BEFORE entering the wide-slot queue, so form faults refuse in seconds.
    early_ran, early_ran_names = [], set()
    if wide and clone:
        early_checks = [c for c in planned_tree_sel if _is_early_form_check(c)]
        if early_checks:
            with full_head_tree(top, rev=rev, what=what, lands=True, lane=TEXT_LANE) as etree:
                _run_selected_tree(etree, changed, _committed(etree, TREE_CHECKS), base, committed=clone, forms=forms,
                                   selected=early_checks, allow_mechanical=allow_mechanical, recovery=False)
            early_ran = list(early_checks)
            early_ran_names = {c["test"] for c in early_ran}

    def batch_look():
        # a holder of the wide or recovery slot looks before each check batch: work that landed meanwhile frees the slot now
        answer = look() if (look is not None and (wide or recovery)) else None
        if answer:
            raise treecheck_slots.LeftTheLine(answer)

    if not wide:
        if recovery:
            slot = treecheck_slots.recovery_gate(os.path.join(RM_ROOT, TREECHECK_GATE), look=look)
            print("door: recovery route (%s), using the reserved recovery slot and tree" % recovery, flush=True)
        else:
            slot = contextlib.nullcontext()
            print("door: %s, using the independent tree lane" % (
                "a text-only change" if is_text else "no pipeline test selected" if not selected else
                "%d pipeline test(s) selected; the budget takes no wide slot" % len(selected) if budget is not None else
                "%d pipeline test(s) selected, under the small-lane line of %d" % (len(selected), small_lane_max())),
                flush=True)
        with slot as gate:
            if gate is not None:
                t_slot = time.monotonic()
                try:
                    gate.take("tree checks")
                finally:        # a publish killed while it waits records the wait it had, not a measured zero
                    DT.add("slot_wait_s", time.monotonic() - t_slot)
                batch_look()
            checkout = full_head_tree(top, rev=rev, what=what, lands=True,
                                      lane=RECOVERY_LANE if recovery else TEXT_LANE)
            if budget is not None:
                _LANE_DEADLINE[0] = lane_deadline(budget, selected, changed)
                try:
                    with checkout as tree:
                        _LANE_DEADLINE[0] = None
                        _budgeted_checks(tree, changed, base, selected, pcfg, budget, committed=clone, forms=forms,
                                         allow_mechanical=allow_mechanical)
                except NoTreeInBudget as e:
                    names = sorted({c["test"] for c in selected})
                    print("door budget: %s; the tree checks and %d pipeline test(s) are DEFERRED to the tip check, and the "
                          "publish lands" % (e, len(names)))
                    DT.note(deferred=names + ["(every selected tree check)"])
                finally:
                    _LANE_DEADLINE[0] = None
                return
            with checkout if clone else contextlib.nullcontext(top) as tree:
                tcfg = _committed(tree, TREE_CHECKS)
                all_tree_sel = _tree_selected(tree, changed, tcfg, base, committed=clone)
                _run_selected_tree(tree, changed, tcfg, base, committed=clone, forms=forms, selected=all_tree_sel,
                                   allow_mechanical=allow_mechanical, recovery=bool(recovery))
                if selected:
                    batch_look()
                    run_selected_pipeline(tree, selected, pcfg, base, committed=clone, forms=forms, changed=changed,
                                          allow_mechanical=allow_mechanical, recovery=bool(recovery))
            if check_state is not None:
                check_state.update(up=early_up, rev=rev, tree_checks=all_tree_sel, pipeline_checks=selected,
                                   changed=changed, allow_mechanical=allow_mechanical, recovery=bool(recovery))
        return

    # Wide lane: for publish jobs (job_id set), enforce one wide job per run and let a later ask replace an unstarted
    # queued job of the same run. Direct door_checks() calls with no job_id use the machine gate directly.
    rq = PJ.RunWideQueue(RM_ROOT, PJ.run_id(top)) if job_id is not None else None
    if rq is not None:
        rq.enqueue(job_id, job_dir, head_rev)
    slot = None
    try:
        while True:
            if rq is not None:
                rq.wait_for_running_turn(job_id, job_dir)
                def _cancel():
                    by = rq.check_replaced(job_id, job_dir)
                    return PJ.Replaced(by) if by else None
            else:
                _cancel = None
            slot = treecheck_slots.Gate(os.path.join(RM_ROOT, TREECHECK_GATE), look=look, cancel=_cancel)
            t_slot = time.monotonic()
            try:
                slot.take("tree checks")
            except treecheck_slots.LeftTheLine as e:
                slot.drop()
                slot = None
                if isinstance(e.args[0], PJ.Replaced):
                    raise PJ.JobReplaced(job_id, e.args[0].by) from e
                raise
            finally:        # a publish killed while it waits records the wait it had, not a measured zero
                DT.add("slot_wait_s", time.monotonic() - t_slot)
            if rq is None:
                break
            started, why = rq.try_start(job_id, job_dir, head_rev)
            if started:
                break
            slot.drop()
            slot = None
            if why and why.startswith("running:"):
                continue
            raise PJ.JobReplaced(job_id, why)
        batch_look()
        # A3: if origin/main moved after early checks finished, replay onto the new origin/main and re-run every
        # early check whose inputs the move touched against the commit that lands.
        up_now = early_up
        if clone and early_up:
            _fetch(top, check=False)
            if ref_exists(top, track):
                up_now = out(top, "rev-parse", track)
        origin_moved = bool(clone and early_up and up_now and up_now != early_up)
        moved_paths, moved_modes, moved_listed = None, None, None
        if origin_moved:
            moved_paths = _diff_paths(top, early_up, up_now)
            moved_modes = changed_modes(top, early_up, up_now)
            moved_listed = _gained_or_lost(top, early_up, up_now)
            rev, what = landing_rev(top, require_fetch=False, head_rev=head_rev)
            base = door_base(top, rev)
            changed = _delta_changed(base, rev, changed)
            DT.note(candidate=rev, base=base[0], changed_paths=changed)
        checkout = full_head_tree(top, rev=rev, what=what, lands=True, lane=None)
        with checkout if clone else contextlib.nullcontext(top) as tree:
            tree_cfg = _committed(tree, TREE_CHECKS)
            tree_pcfg = pipeline_cfg(tree)
            all_tree_sel = _tree_selected(tree, changed, tree_cfg, base, committed=clone)
            if origin_moved:
                moved_missing = {p for p in (moved_listed or ()) if p.endswith(".py")
                                 and not os.path.exists(os.path.join(tree, p))}
                touched_early = tree_selection(tree, moved_paths, {"checks": early_ran},
                                               missing=moved_missing, modes=moved_modes) if early_ran else []
                touched_names = {c["test"] for c in touched_early}
                if forms is not None:
                    for t in touched_names:
                        forms.pop(t, None)
                to_run_tree = [c for c in all_tree_sel
                               if (c["test"] not in early_ran_names) or (c["test"] in touched_names)]
                in_pipeline = pipeline_scope(changed, tree_pcfg) if legacy else bool(tree_pcfg and changed != [])
                selected = selected_pipeline(tree, changed, tree_pcfg, base, "HEAD") if in_pipeline and not skip_pipe else []
            else:
                to_run_tree = [c for c in all_tree_sel if c["test"] not in early_ran_names]
            _run_selected_tree(tree, changed, tree_cfg, base, committed=clone, forms=forms, selected=to_run_tree,
                               allow_mechanical=allow_mechanical, recovery=False)
            if selected:
                batch_look()
                run_selected_pipeline(tree, selected, tree_pcfg, base, committed=clone, forms=forms, changed=changed,
                                      allow_mechanical=allow_mechanical, recovery=False)
        if check_state is not None:
            check_state.update(up=up_now, rev=rev, tree_checks=all_tree_sel, pipeline_checks=selected,
                               changed=changed, allow_mechanical=allow_mechanical, recovery=False)
    finally:
        if slot is not None:
            slot.drop()
        if rq is not None:
            rq.finish(job_id)


class NoTreeInBudget(Exception):
    """No independent check tree freed within the door's budget (door_never_waits_for_a_slot)."""


_LANE_DEADLINE = [None]     # the door budget's end while _take_lane waits for a tree (None: no end)


def _test_budget():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import test_budget
    return test_budget


def door_budget(top):
    """-> None (today's full door), or the door's budget: {deadline, rec, red, t0}. On while the one setting is on,
    whether or not the last-verified pointer guards (door_keeps_its_budget_when_the_pointer_is_stale;
    design/specs/2026-12-04-test-time-budgets/boundary.md). The deadline counts from the publish's start (the door's
    timing record), less the landing's measured tail, so the publish ends inside DOOR_BUDGET_S from start to PUBLISHED
    (door_counts_from_the_publish_start). Says which, in one line."""
    TB = _test_budget()
    try:
        on, why = TB.budget_on(RM_ROOT)
    except (OSError, RuntimeError, ValueError, subprocess.SubprocessError) as e:
        on, why = False, "the budget could not be read (%s)" % e
    if not on:
        print("door budget: off, today's full checks (%s)" % why, flush=True)
        _door_timing().note(budget="off: " + why)
        return None
    now = time.monotonic()
    open_rec = _door_timing().current()
    start = open_rec.get("_t0", now) if open_rec is not None else now
    red = set(refresh_reds()) | set(TB.tip_reds(RM_ROOT))
    rec = TB.record(top)
    tail = rec.tail_s()
    deadline = start + TB.DOOR_BUDGET_S - tail
    print("door budget: on, %d s from the publish's start to PUBLISHED: %d s left for checks (%d s gone, %d s kept for "
          "the landing) (%s)" % (TB.DOOR_BUDGET_S, max(0, deadline - time.monotonic()), now - start, tail, why),
          flush=True)
    _door_timing().note(budget="on: %d s" % TB.DOOR_BUDGET_S)
    return {"deadline": deadline, "rec": rec, "red": red, "t0": start}


# door_never_defers_an_edited_check: the key on a check row (a copy, never the shared list) that runs it with no deadline
NEVER_DEFERRED = "_never_deferred"


def lane_deadline(budget, selected, changed):
    """door_never_defers_an_edited_check: -> the deadline of the door's wait for its independent tree: None (no
    deadline) when the change edits a selected pipeline test, so the edited check is not deferred with the whole door,
    or when a style lint row is owed a whole-tree reading (style_lints_are_never_deferred), else the budget's deadline
    (door_never_waits_for_a_slot)."""
    edited = (set(changed or ()) & {c["test"] for c in selected or ()}) | set(_STYLE["whole"])
    if edited:
        print("door budget: the change edits %s, or owes it a whole-tree style reading: the door waits for its tree with no "
              "deadline" % ", ".join(sorted(edited)), flush=True)
        return None
    return budget["deadline"]


def _budgeted_checks(tree, changed, base, selected, pcfg, budget, *, committed, forms=None, allow_mechanical=True):
    """door_fits_its_budget, door_skips_red_on_main, door_runs_a_class_guard_first, door_never_defers_an_edited_check,
    door_never_defers_a_cheap_class_guard, door_fits_the_shortest_first, door_runs_the_checks_near_the_change_first:
    the selected tree checks and pipeline tests, less the checks red on main, in record order (the checks near the
    change after the edited checks and the guards), kept while they fit the rest of the budget; the others are deferred
    to the tip check. A check whose own file the change edits, and a
    door_first guard of CHEAP_S or less, run with no deadline, in the fit or beside it (a check-slot wait or its estimate
    at run time would defer it too)."""
    TB = _test_budget()
    cfg = _committed(tree, TREE_CHECKS)
    tree_sel = _tree_selected(tree, changed, cfg, base, committed=committed)
    names = list(dict.fromkeys([c["test"] for c in tree_sel] + [c["test"] for c in selected]))
    # EVER RED OR CHEAP (design/specs/2026-12-11-tests-earn-their-place/boundary.md, part 5): of today's selection the
    # door runs a test with a recorded red, a median of CHEAP_S or less, an edited test or row, or a door_first row; the
    # tip check reads the same range with the same rule, and the rest run in the nightly
    rows = {}
    for c in tree_sel:
        rows.setdefault(c["test"], ("tree check", c))
    for c in selected:
        rows.setdefault(c["test"], ("pipeline check", c))
    # door_runs_the_checks_near_the_change_first: a check whose row names a changed file, or whose own file imports one,
    # earns its place and goes before the shortest-first rest (the door of 74df0a76d2 deferred two such checks among
    # 405 selected; both went red on main and held the verified pointer)
    try:
        near = TB.near_the_change(tree, rows, changed)
    except (ImportError, OSError, SyntaxError, ValueError) as e:
        near = {}
        print("door budget: which checks are near the change could not be read (%s): the fit order stays" % e)
    if near:
        print("door budget: %d selected check(s) near the change go first: %s"
              % (len(near), ", ".join("%s (%s)" % (t, w) for t, w in sorted(near.items()))))
        _door_timing().note(near=sorted(near))
    earned, _why, to_nightly = TB.landing_selection(rows, budget["rec"], changed, keep=_STYLE["whole"], near=near)
    if to_nightly:
        print("door budget: %d of %d selected check(s) earn a place at a landing (ever red or cheap); %d go to the "
              "nightly: %s" % (len(earned), len(names), len(to_nightly), ", ".join(to_nightly)))
        _door_timing().note(to_nightly=sorted(to_nightly))
        names = [t for t in names if t in set(earned)]
    # style_lints_are_never_deferred: a lint row owed a whole-tree reading (the change edits the lint or its list) runs as
    # an edited check does, red on main or not
    red = [t for t in names if t in budget["red"] and t not in _STYLE["whole"]]
    rest = [t for t in names if t not in red]
    left_s = max(0.0, budget["deadline"] - time.monotonic())
    workers, wwhy = TB.workers_now()
    # door_runs_a_class_guard_first: a row's `door_first` names the danger its class guard keeps off main
    guards = {c["test"] for c in list(tree_sel) + list(selected) if str(c.get("door_first") or "").strip()}
    edited = [t for t in rest if t in set(changed or ()) or t in _STYLE["whole"]]
    # door_fits_the_shortest_first: after the edited checks and the guards, the shortest median first, so the door
    # runs the most selected checks inside its time (the score order stays for the tip check and the nightly)
    kept, left = TB.fit(rest, budget["rec"], left_s, first=[t for t in rest if t in set(edited) or t in guards],
                        workers=workers, by=TB.SHORTEST, near=near)
    over = [t for t in left if t in set(edited)]
    if over:
        print("door budget: %d check(s) that the change edits do not fit and run anyway, with no deadline (never "
              "deferred): %s" % (len(over), ", ".join(over)))
        kept, left = kept + over, [t for t in left if t not in set(over)]
    typical = budget["rec"].typical_s()
    # door_never_defers_a_cheap_class_guard: a door_first guard of CHEAP_S or less runs past a spent budget, as an edited
    # check does (the door of 7f4bb05f72 began with 0 s left and deferred a 1 s guard; its red landed)
    cheap = [t for t in left if t in guards and budget["rec"].median_s(t, typical) <= TB.CHEAP_S]
    if cheap:
        print("door budget: %d class guard(s) of %g s or less do not fit and run anyway, with no deadline (never "
              "deferred): %s" % (len(cheap), TB.CHEAP_S, ", ".join(cheap)))
        kept, left = kept + cheap, [t for t in left if t not in set(cheap)]
    keep, unbound = set(kept), set(edited) | set(cheap)

    def marked(c):
        if c["test"] not in unbound:
            return c
        return dict(c, **{NEVER_DEFERRED: "the change edits it" if c["test"] in set(edited) else "a cheap class guard"})

    def estimate(test):
        return budget["rec"].median_s(test, typical)
    if red:
        print("door budget: %d check(s) red on main do not run at the door (the tip check runs them): %s"
              % (len(red), ", ".join(red)))
    if left:
        print("door budget: %d check(s) do not fit the %d s left on %d at once (%s), DEFERRED to the tip check: %s"
              % (len(left), left_s, workers, wwhy, ", ".join(left)))
    if red or left:
        _door_timing().note(deferred=sorted(red + left))
    print("door budget: %d of %d selected check(s) run now" % (len(kept), len(names)), flush=True)
    _run_selected_tree(tree, changed, cfg, base, committed=committed, forms=forms,
                       selected=[marked(c) for c in tree_sel if c["test"] in keep], deadline=budget["deadline"],
                       estimate=estimate, allow_mechanical=allow_mechanical)
    pipe = [marked(c) for c in selected if c["test"] in keep]
    if pipe:
        run_selected_pipeline(tree, pipe, pcfg, base, committed=committed, forms=forms, changed=changed,
                              deadline=budget["deadline"], estimate=estimate, allow_mechanical=allow_mechanical)


def takes_wide_slot(n_selected, is_text):
    """small_publish_passes_held_slots: True when a publish that selected `n_selected` pipeline tests waits for a
    tree-check slot. No pipeline test, rule text, or fewer than SMALL_LANE_MAX tests take the independent lane; a
    one-tree machine (text_in_slot) keeps every publish with a pipeline test in the wide slot."""
    return n_selected > 0 and (text_in_slot() or (not is_text and n_selected >= small_lane_max()))


def small_lane_max():
    """-> SMALL_LANE_MAX, or SMALL_LANE_ENV when it holds a whole number (a test of the wide slot sets 1)."""
    v = os.environ.get(SMALL_LANE_ENV, "").strip()
    return int(v) if v.isdigit() else SMALL_LANE_MAX


# Rule and design text: a .md path outside these folders (code, hooks and briefs live in them) that no pipeline_files
# glob names. Page: design/specs/2026-11-24-treecheck-slots/boundary.md, a-text-publish-passes-held-slots.
CODE_DIRS = ("src/", ".claude/", "infrastructure/githooks/")


def text_only(changed, skip_globs, pipeline_globs):
    """True when the change is rule or design text: every changed path is a skip_when_only path or a .md file outside
    CODE_DIRS that no pipeline_files glob names, and at least one is such a .md file. A change to code, a def, a test,
    a hook, a brief or a pipeline page is never text only. None (the change set is unknown) is never text only."""
    if not changed:
        return False
    rest = [p for p in changed if not any(fnmatch.fnmatch(p, g) for g in skip_globs)]
    return bool(rest) and all(p.endswith(".md") and not p.startswith(CODE_DIRS)
                              and not any(fnmatch.fnmatch(p, g) for g in pipeline_globs) for p in rest)


def polish_door_check(top, rev="HEAD"):
    """A helper run's new polish.md line about a file it changed, with no `risk:` part, is returned to the run with the
    rule (polish_door.py; CLAUDE.md §Touching code has a cost). The landing continues."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import polish_door
    _, track, _label = target_ref(top)
    msg = polish_door.check(top, track, rev=rev)
    if msg:
        form_line({"test": "polish_door.py", "fix": "do the polish and remove its line"}, " ".join(msg.split()))


def door_inputs(top, test, missing=(), *, strict=False):
    """-> repo-relative paths a pipeline test's verdict is taken to depend on: the test, the repo .py files it imports or
    names (transitively; run_selftests' reader, without its whole-directory sweep, which would tie every rimflow test to
    every rimflow file), and each one's same-stem .json beside it (red_dispatch.json, maturation_dispatch.json)."""
    from pathlib import Path
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import run_selftests as RS
    root = Path(top).resolve()
    t = (root / test).resolve()
    if strict and not t.is_file():
        raise FileNotFoundError(test)
    seen, todo = set(), [t]
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        if f.is_file():
            todo += [c for c in RS._direct_deps(f, root, missing, strict=strict) if c not in seen]
    out = set()
    for f in seen:
        out.add(f.relative_to(root).as_posix())
        j = f.with_suffix(".json")
        if j.is_file():
            out.add(j.relative_to(root).as_posix())
    if root / "src/RimMandrake/rimflow/settings_source.py" in seen:
        fixtures = root / "src/RimMandrake/rimflow/fixtures/settings"
        out.update(p.relative_to(root).as_posix() for p in fixtures.glob("*/*.json"))
    return out


def pipeline_selection(top, changed, cfg):
    """-> the pipeline tests (not live_excluded) whose inferred or explicit inputs the change touches.

    Fleet settings are never inferred from imports. Tests use fixtures (settings_source.py), and the door
    refuses live settings reads. Explicit `inputs` still apply to every changed path.
    """
    live = set(cfg.get("live_excluded", {}))
    if changed is None:
        return [c for c in cfg.get("tests", ()) if c["test"] not in live]
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from rimflow.settings_source import SETTINGS

    ch = set(changed)
    import_changes = ch.difference("src/RimMandrake/" + path for path in SETTINGS)
    touched = any(fnmatch.fnmatch(p, g) for p in changed for g in cfg.get("pipeline_files", ()))
    return [c for c in cfg.get("tests", ()) if c["test"] not in live and (
        (touched and import_changes and door_inputs(top, c["test"]) & import_changes) or (
            (touched or c.get("any_change")) and any(fnmatch.fnmatch(p, g) for p in ch for g in c.get("inputs", ()))))]


def _any_change_hit(changed, cfg):
    """True when a test marked `any_change` in pipeline_tests.d has an `inputs` glob that the change matches. Such a
    test guards a rule over files that are not all pipeline files (a rule whose fault can land in any rimflow or
    Utils tool), so it runs at the door even when no pipeline_files path changed."""
    return any(c.get("any_change") and fnmatch.fnmatch(p, g) for c in cfg.get("tests", ())
               for p in changed for g in c.get("inputs", ()))


def pipeline_checks(top, changed, gate=None):
    """The Maturation Pipeline's tests at the door (pipeline_tests.d, one file per row; owner by card 2026-11-15,
    nightly is the wrong phase for fluid code): a change touching a pipeline file runs the pipeline tests whose inputs
    it touches and refuses on a red. -> seconds added (0.0 when nothing ran), or raises Refuse."""
    if not os.path.isdir(os.path.join(top, PIPELINE_TESTS)) or changed == []:
        return 0.0
    skip = door_bypass("RM_PUBLISH_SKIP_PIPELINE_CHECKS", top)
    if skip:
        print("pipeline checks SKIPPED by RM_PUBLISH_SKIP_PIPELINE_CHECKS: %s" % skip)
        return 0.0
    cfg = pipeline_cfg(top)
    if changed is None:     # no origin/main to diff against: what the change touches is unknown, so nothing is skipped
        print("pipeline checks: the change set is unknown (no origin/main here), so every pipeline test runs")
    elif legacy_pipeline_selection() and not pipeline_scope(changed, cfg):
        return 0.0
    if gate is not None:
        gate.take("pipeline checks")                     # a no-op when this publish's tree checks hold a slot already
    base = door_base(top)
    if is_clone_top(top):
        with full_head_tree(top) as full:
            cfg = pipeline_cfg(full)
            return _run_pipeline_checks(full, changed, cfg, base, committed=True) if cfg else 0.0
    return _run_pipeline_checks(top, changed, cfg, base)


DOOR_READS = "door-reads"     # under RM_ROOT: each pipeline test's records of its last green runs, one per tree (door_reads.py)
DOOR_REFRESH_STATE = os.path.join("door-reads-refresh", "state.json")
DOOR_BYPASS_FILE = os.path.expanduser("~/.local/state/rimmandrake/publish_bypass")
# its reason: one publish runs its checks past the bypass, to measure the door (the Conductor's act ct_000610 of
# 2026-12-04: "Measure your three real publishes with RM_PUBLISH_SKIP unset and with a tree outside the bypass"). It
# only ever runs more checks than the bypass, never fewer.
MEASURE_PAST_BYPASS = "RM_PUBLISH_MEASURE_PAST_BYPASS"


def door_bypass(env_name, top):
    """-> the reason the door's tests are skipped, or "". The variable `env_name` names one, as before. So does the host
    file DOOR_BYPASS_FILE (its first line is the reason): the owner's order of 2026-12-04 8:13 AM PST, "Bypass all publish
    tests until the budget code passes and a smaller set of tests are selected and in place." Delete the file to end the
    bypass. The file is not read for a tree under the temp folder, so the door's own selftests still see their checks."""
    if os.environ.get(MEASURE_PAST_BYPASS, "").strip():    # one measured publish runs its checks (never fewer)
        return ""
    skip = os.environ.get(env_name, "").strip()
    if skip:
        return skip
    tmp = os.path.realpath(tempfile.gettempdir()) + os.sep
    if os.path.realpath(top or ".").startswith(tmp):
        return ""
    try:
        with open(DOOR_BYPASS_FILE) as f:
            line = f.readline().strip()
        return "host bypass file: %s" % (line or "no reason written")
    except (OSError, UnicodeError) as exc:
        if not isinstance(exc, FileNotFoundError):
            print(f"WARNING: could not read publish bypass file {DOOR_BYPASS_FILE}: {exc}. Running checks.", file=sys.stderr)
        return ""


LEGACY_PIPELINE_SELECTION = "PUBLISH_LEGACY_PIPELINE_SELECTION"


def legacy_pipeline_selection():
    return os.environ.get(LEGACY_PIPELINE_SELECTION) == "1"


def _door_timing():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import door_timing
    return door_timing


def _door_reads():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import door_reads
    return door_reads


def narrow_by_reads(top, sel, changed, base, cfg):
    """-> the tests of `sel` whose last green run read a path the change touches, or that no record can decide (they keep
    the import closure's answer). A test a record shows untouched is left out, unless an `inputs` glob of its own names
    a changed path. Page: design/specs/2026-11-26-door-reads/boundary.md. Prints one line saying how many it left out."""
    sha, why = base
    DT = _door_timing()

    def all_kept(reason):
        for c in sel:
            DT.selected(c["test"], reason)
        return sel
    if changed is None:
        return all_kept("the change set is unknown: every pipeline test runs")
    if not sel:
        return sel
    if not sha:
        print("pipeline checks: the read records were not used (%s): every test the imports name runs" % why)
        return all_kept("the imports name it; the read records were not used (%s)" % why)
    DR = _door_reads()
    try:
        blobs = DR.tree_blobs(lambda *a: run(top, *a, check=False), sha)
    except (OSError, subprocess.SubprocessError) as e:
        print("pipeline checks: the read records were not used (the base %s could not be read: %s)" % (sha[:10], e))
        return all_kept("the imports name it; the base %s could not be read" % sha[:10])
    listed = _gained_or_lost(top, sha)
    store, ch, keep, out = os.path.join(RM_ROOT, DOOR_READS), set(changed), [], []
    for c in sel:
        ans, why_rel = DR.relation(store, c["test"], ch, blobs, listed)
        by_glob = any(fnmatch.fnmatch(p, g) for p in ch for g in c.get("inputs", ()))
        if ans == "not touched" and not by_glob:
            out.append(c)
        else:
            keep.append(c)
            DT.selected(c["test"], "%s: %s" % (ans, why_rel) if ans != "not touched" else
                        "an inputs glob of its row names a changed path")
    print("pipeline checks: %d of the %d tests the imports name read a changed path or have no record that decides; "
          "%d left out (their last green run read none of it)" % (len(keep), len(sel), len(out)))
    return keep


def _gained_or_lost(top, base, rev="HEAD"):
    """-> the paths that HEAD adds or deletes against `base` (a rename is both: --no-renames), which a `git ls-files`
    listing sees, and the old path of a rename, which `changed` (git's rename detection) lacks; None when git cannot
    say, and then door_reads.relation counts every changed path as added."""
    r = run(top, "diff", "--no-renames", "--name-status", "-z", base, rev, check=False)
    if r.returncode:
        return None
    f = (r.stdout or "").split("\0")
    return {f[i + 1] for i in range(0, len(f) - 1, 2) if f[i] in ("A", "D", "T")}


def pipeline_scope(changed, cfg):
    return bool(cfg and (changed is None or any(fnmatch.fnmatchcase(p, g)
                for p in changed for g in cfg.get("pipeline_files", ())) or _any_change_hit(changed, cfg)))


# A row with "background": "<the harm it guards; why a red found at the tip is cheap>" leaves the door: only an edit of
# the test or its row, or a refresh red on a path the change touches, selects it. door_reads_refresh runs it at the tip
# like every row and rings on a red (item RIMMANDRAKE_CUT_PUBLISH_GATE_TESTS_REDUNDANT_SLOW_UNSCOPED).
BACKGROUND = "background"


def pipeline_delta(store, tests, changed, listed, reds=None, top=""):
    """Yield (check, reason) for each test with evidence that the candidate delta touches an input."""
    from shared_lists import row_name

    DR = _door_reads()
    paths = set(changed) | set(listed or ())
    names = paths if listed is None else set(listed)
    reds = reds or {}
    for c in tests:
        test = c["test"]
        row = os.path.join(PIPELINE_TESTS, "tests", row_name(test))
        if test in paths or row in paths:
            yield c, "the change edits the test or its registration"
        elif test in reds and reported_red_input(top, reds[test], paths):
            yield c, "the change touches a path reported by the refresh red"
        elif c.get(BACKGROUND):
            continue        # the refresh at the tip runs it and rings on a red; the row names the harm (BACKGROUND)
        elif any(fnmatch.fnmatchcase(p, g) for g in c.get("inputs", ()) for p in paths):
            yield c, "an inputs glob of its row names a changed path"
        else:
            why = DR.observed_input(store, test, paths, names)
            if why:
                yield c, why


def refresh_reds():
    """The most recent confirmed refresh reds, retained until a green refresh or removal of the test."""
    path = os.path.join(RM_ROOT, DOOR_REFRESH_STATE)
    try:
        with open(path, encoding="utf-8") as f:
            reds = json.load(f).get("reds", {})
        if not isinstance(reds, dict) or not all(isinstance(output, str) for output in reds.values()):
            raise ValueError("the red readings must map test paths to their output")
        return reds
    except FileNotFoundError:
        pass  # no refresh has recorded reds on this machine yet
    except (OSError, ValueError, AttributeError) as e:
        raise Refuse("could not read the refresh reds at %s: %s. Restore access or refresh the record, then rerun "
                     "./publish." % (path, e)) from e
    return {}


# A row with "platform": "linux" names the one platform its test runs on (it reads /proc or drives systemd). A publish
# on another platform (the Work Desktop's darwin) leaves it to the tip check and the refresh on Archmagi.
PLATFORM = "platform"


def on_this_platform(selected, platform=None):
    """-> the selected rows that this machine can run: a row whose `platform` is not this machine's is left out, with
    one printed line that names it (boundary a_platform_row_waits_for_the_tip_on_another_machine)."""
    here = "linux" if (platform or sys.platform).startswith("linux") else (platform or sys.platform)
    kept, left = [], []
    for c in selected:
        (left if c.get(PLATFORM) and c[PLATFORM] != here else kept).append(c)
    if left:
        print("pipeline checks: %d check(s) run only on another platform and wait for the tip check on Archmagi "
              "(this machine: %s): %s" % (len(left), here, ", ".join(c["test"] for c in left)))
    return kept


def selected_pipeline(top, changed, cfg, base, rev="HEAD"):
    sel = style_judged_out(on_this_platform(_selected_pipeline(top, changed, cfg, base, rev)))
    off = (cfg or {}).get("switched_off")
    if off:      # what this change would have selected among the switched-off rows: the skip line's count
        would = pipeline_selection(top, changed, dict(cfg, tests=off))
        _maturation_off().say(len(would), "pipeline checks")
    return sel


def style_judged_out(checks):
    """the_door_does_not_run_a_lint_row_twice: the door's selection less the whole-tree lint rows that its style door read
    green on the change (_STYLE["judged"]; empty outside a door, so a tip check or a nightly keeps every row)."""
    if not _STYLE["judged"]:
        return checks
    kept = [c for c in checks if c["test"] not in _STYLE["judged"]]
    if len(kept) != len(checks):
        print("style door: %d whole-tree lint row(s) not run again at the door (judged on the change): %s" % (
            len(checks) - len(kept), ", ".join(sorted({c["test"] for c in checks} - {c["test"] for c in kept}))))
    return kept


def _selected_pipeline(top, changed, cfg, base, rev="HEAD"):
    if legacy_pipeline_selection() or changed is None or not base[0]:
        return narrow_by_reads(top, pipeline_selection(top, changed, cfg), changed, base, cfg)
    listed = _gained_or_lost(top, base[0], rev)
    store = os.path.join(RM_ROOT, DOOR_READS)
    tests = pipeline_selection(top, None, cfg)
    DT, selected = _door_timing(), []
    for c, why in pipeline_delta(store, tests, changed, listed, refresh_reds(), top):
        DT.selected(c["test"], "touched: " + why)
        selected.append(c)
    print("pipeline checks: the publish's delta selects %d of %d tests" % (len(selected), len(tests)))
    return selected


def run_selected_pipeline(top, selected, cfg, base, *, committed, forms=None, changed=None, deadline=None,
                          estimate=None, allow_mechanical=True, recovery=False):
    return _run_tree_checks(top, {"checks": selected, "timeout_s": cfg.get("timeout_s", CHECK_CAP_S)},
                            what="pipeline check", base=base, committed=committed, forms=forms, changed=changed,
                            deadline=deadline, estimate=estimate, allow_mechanical=allow_mechanical, recovery=recovery)


def _run_pipeline_checks(top, changed, cfg, base=(None, "not asked"), committed=False):
    sel = selected_pipeline(top, changed, cfg, base)
    if not sel:
        print("pipeline checks: no pipeline test read a changed path")
        return 0.0
    return run_selected_pipeline(top, sel, cfg, base, committed=committed, changed=changed)


def door_base(top, rev="HEAD"):
    """-> (sha, None): the commit this change sits on (HEAD's merge base with origin/main), which a red pipeline test is
    re-run on; or (None, why) when there is none to read."""
    _, track, _label = target_ref(top)
    if not ref_exists(top, track):
        return None, "no %s in this clone" % track
    r = run(top, "merge-base", rev, track, check=False)
    sha = (r.stdout or "").strip()
    if r.returncode or not sha:
        return None, "git merge-base HEAD %s: %s" % (track, (r.stderr or "").strip() or "no common commit")
    return sha, None


# REFUSED: a guard's red line (tests_name_their_part.py); without it a red already on origin/main read "no FAIL line"
# and the door refused every publish (RIMMANDRAKE_REPAIR_WRECKEDMACHINES_FORM_REFUSAL_AT_THE_RUN_EIGHT, 2026-12-12).
FAIL_RX = re.compile(
    r"\s*(FAIL|RED|BROKEN|STALE|NEW(?=\s)|UNREADABLE(?=:|\s)|COULD NOT LOOK(?=:|\s)|REFUSED(?=\s)"
    r"|RETIRED (?:NAME|THING)(?=\s)|REMNANT(?=\s)|ROLE(?=\s)|PROBLEM(?=\s)|ERA TEXT(?=\s))"
)
# Selftests put inline reasons after a separator or in a diagnostic parenthesis. A colon can be part of a prose name.
CASE_DETAIL_RX = re.compile(
    r"\t| {2,}| (?:\||--|—|->) | \((?=['\"]?HELD: the load on |(?:rc|run|load) -?\d|\{['\"])")
CASE_SUMMARY_RX = re.compile(r"(?:FAIL(?:ED|URES)?|RED): \d+ (?:failure\(s\)|check\(s\)(?: failed)?|failed|red)")
REASON_LINES, REASON_CHARS = 2, 300


def red_reading(output, n=3):
    """-> the first n FAIL lines of a check's output, each followed by the lines under it that are indented deeper (its
    reason: selftest_lease.py prints "FAIL <case>" and the assertion's text on the next line), at most REASON_LINES of
    them, REASON_CHARS characters each, joined with " | ". red_signature uses the case names for comparison."""
    lines, out = output.splitlines(), []
    for i, ln in enumerate(lines):
        if not FAIL_RX.match(ln):
            continue
        depth, why = len(ln) - len(ln.lstrip()), []
        for nx in lines[i + 1:i + 1 + REASON_LINES]:
            if not nx.strip() or FAIL_RX.match(nx) or len(nx) - len(nx.lstrip()) <= depth:
                break
            why.append(nx.strip()[:REASON_CHARS])
        out.append(" | ".join([ln.strip()] + why))
        if len(out) == n:
            break
    return out


TMP_RX = re.compile(r"(?:/private)?(?:/tmp|/var/folders|%s)/\S*" % re.escape(tempfile.gettempdir()))


# A measured reading moves between two runs of the same code: a quoted number in a list (['581', '742']) or a number
# with a unit of time, size or share (629 ms, 1.5 s, 38 MB, 12%), or the machine's load average ("load 14.5"). A bare
# count ("unit 2", "3 of 9") is kept.
READING_RX = re.compile(r"'\d+(?:\.\d+)?'|\b\d+(?:\.\d+)?\s?(?:ms|s|MB|GB|KB|%)(?![A-Za-z])|\bload \d+(?:\.\d+)?")


# 2026-11-24 on SteveDesktop: a Windows python's traceback spells the check tree \\wsl.localhost\Ubuntu\...\rm-treecheck-<random>,
# which the tree's own path does not match. HEAD's re-run can also sit inside the door's tree.
TREE_NAME_RX = re.compile(r"rm-treecheck-[A-Za-z0-9_]+(?:[\\/]+\.git[\\/]+rm-treecheck-[A-Za-z0-9_]+)*")
SHA_RX = re.compile(r"\b(?=[0-9a-f]*\d)(?=[0-9a-f]*[a-f])[0-9a-f]{7,40}\b")
# Older tests include an ACCEPT verdict and its commit in their undelimited output, including digit-only shas.
ACCEPT_SHA_RX = re.compile(r"(\bACCEPT \S+ at )[0-9a-f]{7,40}\b")


def _norm(ln, tree):
    """Blank paths and measured readings that can move between runs."""
    ln = ln.strip().replace(os.path.realpath(tree), "<TOP>").replace(tree, "<TOP>")
    ln = READING_RX.sub("R", ln)
    ln = TREE_NAME_RX.sub(CHECKTREE_PREFIX + "X", ln)     # the check tree's random name, in any spelling of its path
    return TMP_RX.sub("<TMP>", ln)


CLOCK_RX = re.compile(r"\b\d{1,2}:\d{2}(?::\d{2})?(?:\.\d+)?\b")


def red_signature(o, tree, rc, *, strict_details=False):
    """Count failed case names, any traceback, and the exit code, retaining raw lines for the refusal.

    Undelimited legacy lines keep their text after normalizing known readings and paths. An aggregate alone gives
    no case to compare. A traceback is compared separately from the preceding test output.
    """
    keys, raw = collections.Counter(), {}
    lines = [ln.strip() for ln in o.splitlines() if ln.strip()]
    crash_at = next((i for i, ln in enumerate(lines) if ln.startswith("Traceback (most recent call last):")), len(lines))
    for ln in red_reading(o, n=len(lines)) if strict_details else lines:
        status = FAIL_RX.match(ln)
        if not status or CASE_SUMMARY_RX.fullmatch(ln):
            continue
        body = ln[status.end():].removeprefix(":").lstrip()
        if not body:
            continue
        name, *detail = CASE_DETAIL_RX.split(body, maxsplit=1) if not strict_details else [body]
        if not detail:
            name = ACCEPT_SHA_RX.sub(r"\g<1>N", _norm(name, tree))
        key = (status[1], name)
        keys[key] += 1
        raw[key] = ln
    if crash_at < len(lines):
        tail = lines[max(crash_at, len(lines) - 20):]
        # A clock time (12:27:25) is a reading of when it ran, like a long number: two runs of one crash differ in it.
        k = "CRASH: " + " / ".join(re.sub(r"\d{4,}", "N", CLOCK_RX.sub("T", SHA_RX.sub("N", _norm(ln, tree))))
                                   for ln in tail)
        keys[k] += 1
        raw[k] = "crash: " + tail[-1]
    if not keys:
        return None, "it prints no FAIL line and no traceback to compare by"
    keys["exit %s" % rc] += 1
    raw["exit %s" % rc] = "exit %s" % rc
    return keys, raw


def _short_head(tree):
    r = subprocess.run(["git", "-C", tree, "rev-parse", "--short=10", "HEAD"], capture_output=True, text=True,
                       timeout=GIT_TIMEOUT_S)
    return r.stdout.strip() or "unknown"


@contextlib.contextmanager
def _head_rerun_tree(top, committed, *, lands=None):
    """The tree of split_pre_existing's re-run of HEAD's commit. committed (the door ran on a check tree of HEAD's
    commit): that tree itself, made exact again by _reuse_kept, so no second checkout of the commit it holds
    (RIMMANDRAKE_FIT_PUBLISH_PROOF_TREES_STEVEDESKTOP_POOL_DISK: while both of the machine's kept trees were held, a red
    re-run made two fresh 4.8 GB trees on SteveDesktop's 79 GB disk). It must be made exact before the base's tree is
    made, since a reuse removes the check trees inside its .git. Else, or when it names no clone or cannot be made
    exact, a tree of its own (full_head_tree)."""
    if committed:
        src = _kept_top_of(top)
        head = out(top, "rev-parse", "HEAD")
        why = _reuse_kept(src, top, head) if src else "it names no clone"
        if why is None:
            if lands:
                run(top, "update-ref", "refs/remotes/origin/main", head)
            print("tree checks: a red test re-run of HEAD's commit runs in the checks' own tree, made exact again "
                  "(no second checkout)", flush=True)
            yield top
            return
        print("tree checks: the checks' own tree cannot be made exact again for a red test re-run (%s): HEAD's commit "
              "gets a tree of its own" % why, flush=True)
    with full_head_tree(top, rev="HEAD", what="HEAD's commit", lands=lands) as t:
        yield t


def split_pre_existing(top, base, red, run_one, committed=False, flaky=None, *, whole_tree=False):
    """RIMMANDRAKE_REPAIR_TWO_GAMES_DOOR_TEST_BLOCKS_EVERY_PUBLISH (A3, A4): re-run each red test on the base commit, in a
    throwaway shared clone, beside a run on HEAD's commit (_head_rerun_tree: the checks' own tree when the door ran on
    HEAD's commit, else another; the door's own run may have read the working tree; the comparison is commit to commit). red: [(c, output, rc)]. -> (still_red [(c, o, note)], pre_existing [(c, o, note)]).
    Pre-existing only when red at both, with every failed case occurrence, crash and exit code of HEAD's run also
    in the base's (red_signature). Anything new, or no comparable red on the base, stays red with a note saying why.
    committed: the door's run was on a full checkout of HEAD's commit (is_clone_top), so a red there that is green on the
    re-run of HEAD's commit is a flaky reading of the commit that lands: it goes into `flaky` (a list the caller
    passes) for pipeline checks. Whole-tree checks keep the first red unless a comparison proves it pre-existing.
    A plain folder's run read the working tree, and the same reading stays red.
    RIMMANDRAKE_FIX_VISIT_WAIT_MISSES_FAILURE_CITED_ON_OLD_ITEM: selftest_game_lock's timing rows, red at load 14-18 on
    14 cores and green on the re-run, were refused three times as "uncommitted edits make it red"."""
    flaky = [] if flaky is None else flaky
    sha, why = base
    if not sha:
        return [(c, o, "origin/main's reading UNMEASURED (%s): not proved pre-existing" % why) for c, o, _rc in red], []
    still, pre = [], []
    try:
        with _head_rerun_tree(top, committed, lands=True if whole_tree else None) as htree, \
                full_head_tree(top, rev=sha, what="the base", lands=True if whole_tree else None) as tree:
            here = [x for x in red if os.path.isfile(os.path.join(tree, x[0]["test"]))]
            hsha = _short_head(htree)
            with concurrent.futures.ThreadPoolExecutor(max_workers=6) as ex:
                got = list(ex.map(lambda x: (run_one(x[0], htree), run_one(x[0], tree)), here))
    except (Refuse, OSError, subprocess.SubprocessError) as e:
        return [(c, o, "origin/main's reading UNMEASURED (%s: %s): not proved pre-existing" % (
            type(e).__name__, e)) for c, o, _rc in red], []
    for c, o, _rc in red:
        if not any(c is x[0] for x in here):
            still.append((c, o, "absent on origin/main %s: a test this change adds" % sha[:10]))
    for (c, o, first_rc), ((_h, hrc, ho, _ht), (_b, rc, bo, _t)) in zip(here, got):
        if hrc is None or rc is None:
            still.append((c, o, "%s reading UNMEASURED (ran past its time there): not proved pre-existing" % (
                "HEAD's commit" if hrc is None else "origin/main %s" % sha[:10])))
            continue
        if hrc == 0:
            if whole_tree and committed:
                still.append((c, o, "red at the door and green on a re-run of HEAD %s. The first failure could not "
                              "be proved pre-existing" % hsha))
            elif committed:   # the door's run was on HEAD's commit too: the same commit read red, then green
                flaky.append((c, o, "red at the door, green on a re-run of the same commit (HEAD %s): a flaky "
                                    "reading; the commit that lands read green" % hsha))
            else:
                still.append((c, o, "red in this working tree but green at HEAD's commit: uncommitted edits make it "
                                    "red, so the commit cannot be compared; not proved pre-existing"))
            continue
        if rc == 0:
            still.append((c, o, "green on origin/main %s: this change turned it red" % sha[:10]))
            continue
        now, raw = red_signature(ho, htree, hrc, strict_details=whole_tree)
        was, wraw = red_signature(bo, tree, rc, strict_details=whole_tree)
        if now is None or was is None:
            still.append((c, o, "red on origin/main %s too, but %s %s: not proved pre-existing" % (
                sha[:10], "at HEAD's commit" if now is None else "there", raw if now is None else wraw)))
            continue
        readings = [(now, raw)]
        if whole_tree:
            first, first_raw = red_signature(o, top, first_rc, strict_details=True)
            if first is None:
                still.append((c, o, "the first reading %s: not proved pre-existing" % first_raw))
                continue
            readings.append((first, first_raw))
        new = list(dict.fromkeys(lines[k] for reading, lines in readings for k in reading
                                if reading[k] > was.get(k, 0)))
        if new:
            still.append((c, o, "red on origin/main %s too, but these failures are new in this change: %s"
                          % (sha[:10], " | ".join(new[:3]))))
        else:
            pre.append((c, o, "red the same way on origin/main %s before this change" % sha[:10]))
    return still, pre


def _committed(full, rel):
    """The check list as HEAD's commit holds it, or None when the commit has none (an uncommitted list names tests the
    checkout does not hold)."""
    p = os.path.join(full, rel)
    return json.load(open(p, encoding="utf-8")) if os.path.isfile(p) else None


def is_clone_top(top):
    """True when `top` is the top of a git work tree with a commit at HEAD: the door then judges that commit, on a full
    checkout of it (full_head_tree), never the working tree, where a file edited but not named in this publish (or a
    peer's half-done edit) turned a red commit green (RIMMANDRAKE_CHECK_COMMITTED_TREE_NOT_DIRTY_WORKTREE_AT_DOOR).
    A plain folder (a test fixture) is judged where it stands."""
    r = run(top, "rev-parse", "--show-toplevel", check=False)
    return (not r.returncode and os.path.realpath(r.stdout.strip()) == os.path.realpath(top)
            and ref_exists(top, "HEAD"))


def is_sparse(top):
    """True when some tracked file is not checked out (skip-worktree: a sparse clone, scratch_clone.py's default)."""
    r = run(top, "ls-files", "-t", check=False)
    return any(ln.startswith("S ") for ln in (r.stdout or "").splitlines())


CHECKTREE_PREFIX = "rm-treecheck-"
# RIMMANDRAKE_REUSE_TREECHECK_TREE_EACH_PUBLISH_WRITES_THREE_GIG: kept check trees are reused; a reuse rewrites only the
# files that differ. RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG: the kept trees belong to the machine,
# one per tree-check slot, under kept_root(); one per clone (4.7 GB in each pool clone) filled SteveDesktop's 80 GB disk.
# Page: design/specs/2026-11-25-treecheck-kept-tree/boundary.md.
CHECKTREE_KEPT = CHECKTREE_PREFIX + "kept"   # a clone's own kept tree, the old layout: removed when found
CHECKTREE_KEPT_LOCK = CHECKTREE_KEPT + ".lock"
# The independent kept tree for small publishes, beside the slot trees under kept_root().
# Small publishes take turns here without holding a wide slot.
TEXT_LANE = CHECKTREE_PREFIX + "text"
RECOVERY_LANE = CHECKTREE_PREFIX + "recovery"
# The read-record refresh's one tree (door_reads_refresh.py; page design/specs/2026-12-01-publish-door-delta/boundary.md)
REFRESH_LANE = CHECKTREE_PREFIX + "refresh"
# Set on a machine that keeps ONE check tree (SteveDesktop's testcentre_env.sh, with RM_TREECHECK_SLOTS=1; his card of
# 2026-11-29 "One check tree, and repack": its 80 GB disk held three trees, 15 GB). Text with pipeline tests uses
# the wide slot on this machine. A publish with no pipeline tests still gets the independent lane.
TEXT_IN_SLOT_ENV = "PUBLISH_TEXT_IN_SLOT"
# RIMMANDRAKE_CUT_PUBLISH_WAIT_SMALL_PUBLISHES_SKIP_SLOT_RECORDS_FRESH: the independent lane keeps text_n() trees, so small
# publishes do not wait for one another. Page: design/specs/2026-12-01-publish-door-delta/boundary.md, Limits.
TEXT_TREES_ENV = "PUBLISH_TEXT_TREES"
# budget: danger=each tree is a full checkout (5.4 GB on Archmagi, 2026-12-02) kept for good: more fill / under the disk
# budget: floor; need=up to 3 small publishes started within 6 minutes of one another on 2026-12-02 (measurement 1)
TEXT_TREES = 4
# budget: danger=a publish with many tests outside the slots fills the per-check line with one publish's checks and the
# budget: wide queue returns there; evidence=2026-12-02: publishes of 1-11 tests held a slot 1.5-4.6 min, the next size
# budget: up held 190+ tests and 18-49 min; none selected 12-189 (measurement 1). A publish with fewer is small.
SMALL_LANE_MAX = 20
SMALL_LANE_ENV = "PUBLISH_SMALL_LANE_MAX"
KEPT_ROOT_ENV = "PUBLISH_KEPT_ROOT"          # the kept trees of every repo of this process (tests set it for a fixture)
# The machine's kept trees, for its clones under RM_ROOT only (default <RM_ROOT>/treecheck-kept). SteveDesktop's
# testcentre_env.sh sets it to its 1 TB disk (item RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT). It is a
# name of its own because a machine setting is carried into every door check: through PUBLISH_KEPT_ROOT a check's
# fixture repo made its trees in the machine's kept root (SteveDesktop, 2026-12-03 6:50 PM PST).
MACHINE_KEPT_ROOT_ENV = "RM_TREECHECK_KEPT_ROOT"
KEPT_N_ENV = "PUBLISH_KEPT_TREES"            # how many (default treecheck_slots.slots_n(): one per slot)
KEPT_TOP = "rm-kept-top"                     # in a kept tree's .git: the clone it was last made exact for
PRISTINE_CONFIG = "rm-pristine-config"       # in the kept tree's .git: its config as a fresh clone made it
# budget: danger=the sweep deletes the check tree of a live landing; longest=584s (the longest door-check wall of 636 publishes,
# budget: 14 days to 2026-11-24; one check may now take 6000 s)
CHECKTREE_STALE_S = 21600


def _io_written():
    """-> bytes this process and its reaped children have written so far (/proc/self/io write_bytes), or None."""
    try:
        with open("/proc/self/io") as f:
            for ln in f:
                if ln.startswith("write_bytes:"):
                    return int(ln.split()[1])
    except (OSError, ValueError):
        pass
    return None


def _treegit(tree, *a):
    """One git call on a check tree, its git dir named outright: a tree with no .git of its own must never reach the
    clone around it (the kept tree lives inside the clone's git dir, where git would find that repo instead)."""
    return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "core.trustctime=true",
                           "-c", "core.checkStat=default", "--git-dir", os.path.join(tree, ".git"),
                           "--work-tree", tree, *a], capture_output=True, text=True, timeout=CHECKTREE_GIT_TIMEOUT_S)


def _sync_kept_refs(top, tree):
    """Give the tree the refs a fresh `git clone --shared` of `top` has: refs/remotes/origin/<b> for each of top's
    branches, top's tags, top's current branch, origin/HEAD naming it; every other ref (a stale origin/main, a branch or
    stash a check run made) is deleted. -> None, or why it could not."""
    r = run(top, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads", "refs/tags", check=False)
    if r.returncode:
        return "git for-each-ref in the clone: %s" % r.stderr.strip()
    want, heads = {}, {}
    for ln in r.stdout.splitlines():
        sha, ref = ln.split(" ", 1)
        if ref.startswith("refs/heads/"):
            heads[ref] = sha
            want["refs/remotes/origin/" + ref[len("refs/heads/"):]] = sha
        else:
            want[ref] = sha
    cur = run(top, "symbolic-ref", "-q", "HEAD", check=False).stdout.strip()
    if cur in heads:
        want[cur] = heads[cur]
    r = _treegit(tree, "for-each-ref", "--format=%(objectname) %(refname) %(symref)")
    if r.returncode:
        return "git for-each-ref in the kept tree: %s" % r.stderr.strip()
    have = {}
    for ln in r.stdout.splitlines():
        sha, ref, sym = (ln.split(" ") + [""])[:3]
        if not sym:
            have[ref] = sha
    todo = ["delete %s\n" % ref for ref in sorted(have) if ref not in want]
    todo += ["update %s %s\n" % (ref, sha) for ref, sha in sorted(want.items()) if have.get(ref) != sha]
    if todo:
        r = subprocess.run(["git", "--git-dir", os.path.join(tree, ".git"), "update-ref", "--no-deref", "--stdin"],
                           input="".join(todo), capture_output=True, text=True, timeout=CHECKTREE_GIT_TIMEOUT_S)
        if r.returncode:
            return "git update-ref: %s" % r.stderr.strip()
    oh = ["symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/" + cur[len("refs/heads/"):]] \
        if cur in heads else ["symbolic-ref", "-q", "--delete", "refs/remotes/origin/HEAD"]
    r = _treegit(tree, *oh)
    if r.returncode and cur in heads:
        return "git symbolic-ref origin/HEAD: %s" % r.stderr.strip()
    return None


def _under_root(top, root):
    return os.path.realpath(top).startswith(os.path.realpath(root).rstrip(os.sep) + os.sep)


def _on_machine_big_volume(top):
    """True for a clone under the machine's large volume (RM_BIG_ROOT, work_disk.py): the machine's clone too. Never
    while a fixture names the root (PUBLISH_RM_ROOT, or the module's RM_ROOT patched). Before, such a clone made a
    private 6 GB check tree in its git dir (SteveDesktop's hard disk, 22 trees, 133 GB, 2026-12-12)."""
    big = os.environ.get("RM_BIG_ROOT", "").strip()
    if not big or os.environ.get("PUBLISH_RM_ROOT") or \
            os.path.realpath(RM_ROOT) != os.path.realpath(MACHINE_RM_ROOT):
        return False
    return _under_root(top, big)


def kept_root(top):
    """-> the folder of the machine's kept trees that serve `top`, or None for a repo outside RM_ROOT (a selftest's temp
    repo), which keeps its one tree in its own git dir, the layout before, and takes it away with it. KEPT_ROOT_ENV names
    the folder for any repo; MACHINE_KEPT_ROOT_ENV names it for a clone under the machine's own RM_ROOT only (MACHINE_RM_ROOT; not
    while PUBLISH_RM_ROOT or a patched RM_ROOT names a fixture root)."""
    if os.environ.get(KEPT_ROOT_ENV):
        return os.environ[KEPT_ROOT_ENV]
    if _under_root(top, RM_ROOT) or _on_machine_big_volume(top):
        machine = os.environ.get(MACHINE_KEPT_ROOT_ENV, "").strip()
        # a fixture moves RM_ROOT (PUBLISH_RM_ROOT, or the module's RM_ROOT patched): it is not the machine
        if machine and not os.environ.get("PUBLISH_RM_ROOT") and \
                os.path.realpath(RM_ROOT) == os.path.realpath(MACHINE_RM_ROOT):
            return machine
        return os.path.join(RM_ROOT, "treecheck-kept")
    return None


def _machine_fresh_dir(top):
    """-> the folder for a fresh tree of `top` when the machine keeps its trees on another disk (MACHINE_KEPT_ROOT_ENV
    serves `top`): <that root>/fresh, made here; else None (the fresh tree goes in the clone's git dir, as before).
    A fresh tree is a full checkout (5.7 GB, 2026-12-03); in the git dir it lands on the small volume the setting moved
    the trees off."""
    machine = os.environ.get(MACHINE_KEPT_ROOT_ENV, "").strip()
    if not machine or os.path.basename(os.path.realpath(top)).startswith(CHECKTREE_PREFIX) or kept_root(top) != machine:
        return None
    d = os.path.join(machine, "fresh")
    os.makedirs(d, exist_ok=True)
    return d


def text_in_slot():
    """True on a machine that keeps one check tree (TEXT_IN_SLOT_ENV): a publish with any pipeline test takes the wide
    slot there."""
    return bool(os.environ.get(TEXT_IN_SLOT_ENV, "").strip())


def text_n():
    """-> how many independent-lane trees this machine keeps: TEXT_TREES_ENV, else 1 with TEXT_IN_SLOT_ENV, else
    TEXT_TREES."""
    v = os.environ.get(TEXT_TREES_ENV, "").strip()
    if v.isdigit() and int(v) >= 1:
        return int(v)
    return 1 if text_in_slot() else TEXT_TREES


def text_lane_name(i, lane=None):
    """-> the name of the i-th tree of the independent lane: the first keeps the old one-tree name."""
    lane = lane or TEXT_LANE
    return lane if i == 0 else "%s-%d" % (lane, i)


def is_text_lane_name(n):
    """True for a tree of the independent lane or its lock file."""
    n = n[:-len(".lock")] if n.endswith(".lock") else n
    return n == TEXT_LANE or (n.startswith(TEXT_LANE + "-") and n[len(TEXT_LANE) + 1:].isdigit())


def kept_n():
    v = os.environ.get(KEPT_N_ENV, "").strip()
    if v.isdigit() and int(v) >= 1:
        return int(v)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import treecheck_slots
    return treecheck_slots.slots_n(RM_ROOT)


def _objects_of(top):
    """The object store a fresh `git clone --shared` of top borrows: top's own objects folder, absolute."""
    return os.path.join(out(top, "rev-parse", "--absolute-git-dir"), "objects")


def _reuse_kept(top, tree, head):
    """Make the kept tree exactly `head`: no file a check run left, no edit, the refs of a fresh clone of `top`. The
    tree may last have served another clone: it borrows `top`'s objects from now on (`checkout -f` needs none of the last
    clone's commits, measured 2026-11-25). git rewrites only the paths that differ from what the tree
    holds. -> None when it is exact now, else why it is not."""
    gd = os.path.join(tree, ".git")
    if not os.path.isdir(gd):
        return "it has no .git"
    try:
        with open(os.path.join(gd, "objects", "info", "alternates"), "w") as f:
            f.write(_objects_of(top) + "\n")
    except (OSError, Refuse) as e:
        return "its alternates: %s" % e
    for n in os.listdir(gd):            # a red re-run's tree inside it, left by a killed run: the lock says nobody is in it
        if n.startswith(CHECKTREE_PREFIX):
            _rmtree_hard(os.path.join(gd, n))
    r = _treegit(tree, "rev-parse", "--absolute-git-dir")
    if r.returncode or os.path.realpath(r.stdout.strip()) != os.path.realpath(gd):
        return "git cannot read it: %s" % (r.stderr.strip() or r.stdout.strip())
    try:
        shutil.copyfile(os.path.join(gd, PRISTINE_CONFIG), os.path.join(gd, "config"))   # a check may have set config
    except OSError as e:
        return "its pristine config: %s" % e
    r = _treegit(tree, "config", "remote.origin.url", top)          # a fresh clone of top names top as its origin
    if r.returncode:
        return "git config remote.origin.url: %s" % r.stderr.strip()
    for a in (["clean", "-q", "-ffdx"], ["checkout", "-q", "-f", "--detach", head]):
        r = _treegit(tree, *a)
        if r.returncode:
            return "git %s: %s" % (a[0], (r.stderr.strip().splitlines() or [""])[-1])
    why = _sync_kept_refs(top, tree)
    if why:
        return why
    r = _treegit(tree, "rev-parse", "HEAD")
    if r.returncode or r.stdout.strip() != head:
        return "its HEAD reads %r, not %s" % (r.stdout.strip() or r.stderr.strip(), head[:12])
    r = _treegit(tree, "status", "--porcelain=v1", "--ignored", "-uall", "--no-renames")
    if r.returncode or r.stdout.strip():
        return "git status after the reset: %s" % ((r.stderr or r.stdout).strip().splitlines() or [""])[0]
    r = _treegit(tree, "ls-files", "-v")
    odd = [ln for ln in r.stdout.splitlines() if not ln.startswith("H ")]
    if r.returncode or odd:
        return "a path marked assume-unchanged or skip-worktree: %s" % (odd[:1] or [r.stderr.strip()])[0]
    return None


def _fresh_tree(top, tree, head, what):
    """A `git clone --shared` (no objects copied) of `top` at `tree`, checked out at `head`; raises Refuse."""
    for a in (["clone", "-q", "--shared", "--no-checkout", top, tree],
              ["-C", tree, "checkout", "-q", "--detach", head]):
        r = subprocess.run(["git", "-c", "core.hooksPath=/dev/null", *a], capture_output=True, text=True,
                           timeout=CHECKTREE_GIT_TIMEOUT_S)
        if r.returncode:
            raise Refuse("the full checkout of %s for the checks failed: git %s: %s"
                         % (what, a[0] if a[0] != "-C" else a[2], r.stderr.strip()))
    shutil.copyfile(os.path.join(tree, ".git", "config"), os.path.join(tree, ".git", PRISTINE_CONFIG))
    _mark_kept_top(top, tree)


def _kept_top_of(tree):
    """-> the clone a check tree was last made exact for (its .git/rm-kept-top), or "" when it names none."""
    try:
        with open(os.path.join(tree, ".git", KEPT_TOP)) as f:
            return f.read().strip()
    except OSError:
        return ""


def _mark_kept_top(top, tree):
    try:
        with open(os.path.join(tree, ".git", KEPT_TOP), "w") as f:
            f.write(os.path.realpath(top) + "\n")
    except OSError:
        pass                        # only an order hint (_take_kept): a tree with no mark is still exact


def _rmtree_hard(p):
    """shutil.rmtree that first gives back the write bit a check run took off a folder (git clean cannot remove what is
    in a read-only folder, and neither can a plain rmtree, so the kept tree would never be made fresh again)."""
    def fix(func, path, _exc):
        try:
            os.chmod(os.path.dirname(path), 0o700)
            if os.path.isdir(path) and not os.path.islink(path):
                os.chmod(path, 0o700)
            func(path)
        except OSError:
            pass
    shutil.rmtree(p, **({"onexc": fix} if sys.version_info >= (3, 12) else {"onerror": fix}))


def _take_kept_lock(lock):
    """-> (fd, None) holding the flock on the file `lock`, or (None, why) when another user holds it or it cannot be
    opened."""
    try:
        fd = os.open(lock, os.O_CREAT | os.O_RDWR, 0o644)
    except OSError as e:
        return None, "its lock could not be opened: %s" % e
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        os.close(fd)
        return None, "another check holds the kept tree"
    return fd, None


def _take_kept(top, gitdir):
    """-> (tree, fd, None): one of the machine's kept_n() kept trees under kept_root(top), its flock held (the tree this
    clone used last is tried first: the fewest files differ), or (None, None, why) when every one is in use. A repo
    outside RM_ROOT gets the one tree in its own git dir."""
    root = kept_root(top)
    if root is None:
        fd, why = _take_kept_lock(os.path.join(gitdir, CHECKTREE_KEPT_LOCK))
        return (os.path.join(gitdir, CHECKTREE_KEPT) if fd is not None else None), fd, why
    try:
        os.makedirs(root, exist_ok=True)
    except OSError as e:
        return None, None, "the machine's kept-tree folder %s cannot be made: %s" % (root, e)
    me = os.path.realpath(top)
    _drop_extra_kept(root)
    _drop_default_root_kept(root)
    names = sorted((CHECKTREE_PREFIX + "kept-%d" % i for i in range(kept_n())),
                   key=lambda n: _kept_top_of(os.path.join(root, n)) != me)
    for n in names:
        fd, _why = _take_kept_lock(os.path.join(root, n + ".lock"))
        if fd is not None:
            return os.path.join(root, n), fd, None
    return None, None, "all %d of the machine's kept trees are in use" % len(names)


def _drop_default_root_kept(root):
    """When the machine keeps its trees in MACHINE_KEPT_ROOT_ENV's folder (`root`), each check tree in the default
    <RM_ROOT>/treecheck-kept is a stray: a publish that ran without the machine's settings made it, and no publish with
    them reads it again, so it stays for good. Remove each one no publish holds. SteveDesktop 2026-12-10: a resumed run
    whose unit lacked the settings left two 5.7 GB trees there on the 80 GB work disk, and the pool read SHORT
    (LIVE_RESTORE_RM_POOL_ROOM)."""
    old = os.path.join(RM_ROOT, "treecheck-kept")
    if root != os.environ.get(MACHINE_KEPT_ROOT_ENV, "").strip() or os.path.realpath(old) == os.path.realpath(root):
        return
    _drop_extra_kept(old, keep_none=True)


# budget: danger=a lane that a machine no longer runs leaves its tree for good: Guardian's tip check ended 2026-12-15 and its
# budget: 7.1 GB stood until ~/rmbig read 0 MB free, 2026-12-27; ends no work: a tree in use is held, and a lane that comes back
# budget: makes its tree again (53.8 s, the same day)
KEPT_IDLE_S = 7 * 86400


def _kept_idle(tree):
    """True when no check has used the kept tree for KEPT_IDLE_S: each use moves its index, which marks its .git folder. A
    tree with no .git is one being made: not idle."""
    try:
        return time.time() - os.stat(os.path.join(tree, ".git")).st_mtime > KEPT_IDLE_S
    except OSError:
        return False


def _drop_extra_kept(root, keep_none=False, idle_only=False):
    """Remove each kept tree under `root` that this machine's settings do not keep: a slot tree past kept_n(), the
    independent tree when this machine keeps only one tree (TEXT_IN_SLOT_ENV), and a tree that nothing used for a week (_kept_idle; idle_only: these alone); keep_none: every check tree there. A held tree stays (its flock is tried, never waited
    for). A publish that ran without the machine's settings makes such a tree, and a kept tree stays for good, so on
    SteveDesktop's 80 GB disk the owner's one check tree (card of 2026-11-29) became two again on 2026-11-30."""
    keep = {CHECKTREE_PREFIX + "kept-%d" % i for i in range(kept_n())}
    keep_text = {text_lane_name(i) for i in range(text_n())}
    try:
        names = os.listdir(root)
    except OSError:
        return
    for n in names:
        extra = (keep_none and n.startswith(CHECKTREE_PREFIX)) or \
            (n.startswith(CHECKTREE_PREFIX + "kept-") and n not in keep) or \
            (n == TEXT_LANE and text_in_slot()) or (is_text_lane_name(n) and n not in keep_text)
        p = os.path.join(root, n)
        extra = (extra and not idle_only) or (n.startswith(CHECKTREE_PREFIX) and _kept_idle(p))
        if not extra or n.endswith(".lock") or not os.path.isdir(p):
            continue
        try:
            fd = os.open(p + ".lock", os.O_CREAT | os.O_RDWR, 0o644)
        except OSError:
            continue
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(fd)
            continue
        try:
            _rmtree_hard(p)
            # the lock file stays: a waiter holds its inode open, and a new file would let a newcomer lock another one
            print("tree checks: removed the kept tree %s, which this machine's settings do not keep or nothing used for a week (%s)"
                  % (n, "FAILED" if os.path.lexists(p) else "gone"), flush=True)
        finally:
            os.close(fd)


def _drop_clone_kept(gitdir):
    """Remove the clone's own kept tree, the layout before the machine's kept trees, when no publish holds it. -> what
    it did, or None."""
    old = os.path.join(gitdir, CHECKTREE_KEPT)
    if not os.path.lexists(old):
        return None
    fd, why = _take_kept_lock(os.path.join(gitdir, CHECKTREE_KEPT_LOCK))
    if fd is None:
        return "this clone's own kept tree stays for now: %s" % why
    try:
        _rmtree_hard(old)
    finally:
        os.close(fd)
    return "removed this clone's own kept tree (%s): the machine's kept trees serve it now" % (
        "FAILED" if os.path.lexists(old) else "gone")


def _take_lane(top, gitdir, lane):
    """-> (tree, fd, None): one of the machine's kept trees of `lane` (text_n() of TEXT_LANE, one of any other lane; under
    kept_root(top), else the clone's git dir), its flock held; the tree this clone used last is tried first. While every one is held, waits for the first
    that frees, and says so at once and every PUSH_LOCK_SAY_S (a small publish holds one for its checks, a few minutes).
    Two publishes never hold one tree (independent_trees_never_shared). (None, None, why) when no lock can be opened."""
    root = kept_root(top) or gitdir
    try:
        os.makedirs(root, exist_ok=True)
    except OSError as e:
        return None, None, "the %s trees' folder could not be made: %s" % (lane, e)
    if root != gitdir:
        _drop_extra_kept(root, idle_only=True)       # a lane tree that the settings call extra may be in use between two lanes
    me = os.path.realpath(top)
    names = sorted((text_lane_name(i, lane) for i in range(text_n() if lane == TEXT_LANE else 1)),
                   key=lambda n: _kept_top_of(os.path.join(root, n)) != me)
    t0, said, opened = time.monotonic(), None, 0
    while True:
        why = None
        for n in names:
            fd, why = _take_kept_lock(os.path.join(root, n + ".lock"))
            if fd is not None:
                _door_timing().add("tree_wait_s", time.monotonic() - t0)
                return os.path.join(root, n), fd, None
            opened += why.startswith("another")
        if not opened:
            return None, None, "the %s trees' locks could not be opened: %s" % (lane, why)
        if _LANE_DEADLINE[0] is not None and time.monotonic() >= _LANE_DEADLINE[0]:
            _door_timing().add("tree_wait_s", time.monotonic() - t0)
            raise NoTreeInBudget("no %s tree freed within the budget (waited %d s)" % (lane, time.monotonic() - t0))
        if said is None or time.monotonic() - said >= PUSH_LOCK_SAY_S:
            said = time.monotonic()
            print("publish: waiting %d s for one of the %d %s trees (other small publishes hold them)"
                  % (said - t0, len(names), lane), file=sys.stderr, flush=True)
        time.sleep(0.2)     # budget: ends no work: how often a waiter looks; the holders' own checks are bounded


@contextlib.contextmanager
def full_head_tree(top, rev="HEAD", what="HEAD", lands=None, lane=None):
    """The checks judge the commit, not the working tree: a sparse clone lacks the files they read (they went red or
    green blind, lessons 2026-11-15 194926Z/195130Z) and a full one holds edits the commit does not (is_clone_top).
    Yield a full checkout of `rev`: one of the machine's kept check trees (_take_kept: kept_n() of them under
    kept_root(), each a `git clone --shared` of the clone it last served, no objects copied), made exactly that commit
    of this clone by _reuse_kept, which rewrites only the files that differ; one checkout wrote 3.36 GB on SteveDesktop
    when every publish made a new tree (2026-11-25), and one kept tree per clone filled its 80 GB disk the same day. A
    kept tree that cannot be made exact is made fresh. While every kept tree is held (a nested call, split_pre_existing,
    more callers than slots), the call makes a fresh tree of its own in the clone's git dir and removes it after. A
    random-named leftover of a killed run (older than CHECKTREE_STALE_S) and the clone's own kept tree of the old layout
    are removed first. Page: design/specs/2026-11-25-treecheck-kept-tree/boundary.md. lane: the machine's one kept tree
    of that lane (_take_lane, TEXT_LANE), waited for, in place of a slot's tree."""
    gitdir = out(top, "rev-parse", "--absolute-git-dir")
    fresh_dir = _machine_fresh_dir(top) or gitdir
    for d in sorted({gitdir, fresh_dir}):
        for n in os.listdir(d):
            p = os.path.join(d, n)
            if n.startswith(CHECKTREE_PREFIX) and n not in (CHECKTREE_KEPT, CHECKTREE_KEPT_LOCK,
                                                            RECOVERY_LANE, RECOVERY_LANE + ".lock") \
                    and not is_text_lane_name(n) \
                    and time.time() - os.path.getmtime(p) > CHECKTREE_STALE_S:
                shutil.rmtree(p, ignore_errors=True)
    dropped = _drop_clone_kept(gitdir) if kept_root(top) is not None else None
    if dropped:
        print("tree checks: " + dropped, flush=True)
    head = out(top, "rev-parse", rev)
    t0, w0 = time.monotonic(), _io_written()
    # a check tree's own red re-runs (split_pre_existing is handed the kept tree as top) keep nothing inside it: they take
    # the machine's other kept tree while it is free, else a fresh tree removed after. Two fresh trees for every red
    # re-run held 15.2 GB in one kept tree on SteveDesktop's 80 GB disk (2026-11-26 12:33 PM PST)
    if os.path.basename(os.path.realpath(top)).startswith(CHECKTREE_PREFIX) and kept_root(top) is None:
        kept, fd, busy = None, None, "a check tree keeps no tree of its own"
    elif lane:
        kept, fd, busy = _take_lane(top, gitdir, lane)
    else:
        kept, fd, busy = _take_kept(top, gitdir)
    tree = None
    try:
        if fd is not None:
            why = _reuse_kept(top, kept, head) if os.path.lexists(kept) else "none kept yet"
            if why is None:
                how = "the kept tree %s, reused" % os.path.basename(kept)
                _mark_kept_top(top, kept)
                tree = kept
            else:
                if os.path.lexists(kept):
                    print("tree checks: the kept check tree cannot be made exact (%s): making it fresh" % why, flush=True)
                    _rmtree_hard(kept)
                if os.path.lexists(kept):
                    busy = "the kept tree could not be removed"
                else:
                    tree = kept
                    try:
                        _fresh_tree(top, kept, head, what)
                    except BaseException:
                        shutil.rmtree(kept, ignore_errors=True)
                        raise
                    how = "the kept tree %s, made fresh (%s)" % (os.path.basename(kept), why)
        if tree is None:
            tree = tempfile.mkdtemp(prefix=CHECKTREE_PREFIX, dir=fresh_dir)
            _fresh_tree(top, tree, head, what)
            how = "a fresh tree of its own (%s)" % busy
        # lands: the checkout is the tree as it lands, so its origin/main is that commit. The clone's own origin/main
        # there is this clone's local main, and a landing replayed onto a newer origin read every sha origin gained
        # since as "not on origin/main" (selftest_modledger_tree SHA_NOT_ON_BASE, 2026-11-22)
        if lands:
            r = _treegit(tree, "update-ref", "refs/remotes/origin/main", head)
            if r.returncode:
                raise Refuse("the full checkout of %s for the checks failed: git update-ref: %s"
                             % (what, r.stderr.strip()))
        w1 = _io_written()
        print("tree checks: %s, running them on a full checkout of %s %s: %s (%.1f s, wrote %s)"
              % ("the commit is what lands" if (rev == "HEAD" if lands is None else lands) else "a red test re-run",
                 what, head[:12], how, time.monotonic() - t0,
                 "%.0f MB" % ((w1 - w0) / 1e6) if w0 is not None and w1 is not None else "UNMEASURED bytes"),
              flush=True)
        yield tree
    finally:
        if tree is not None and tree != kept:
            shutil.rmtree(tree, ignore_errors=True)
        if fd is not None:
            os.close(fd)                                 # closing releases the flock


def _kill_own_sessions():
    """SIGKILL every process group this process started as its own session (progress_guard runs each check so), so a
    check does not live on, writing into the kept tree, after its publish ended."""
    me = os.getpid()
    if sys.platform == "darwin":
        try:
            r = subprocess.run(["ps", "-axo", "pid=,ppid=,pgid="], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL, timeout=GIT_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired):
            return  # Let the caller unwind the checkout even if the process table is unreadable.
        if r.returncode:
            return
        for ln in r.stdout.splitlines():
            parts = ln.split()
            if len(parts) == 3 and parts[0].isdigit() and parts[1].isdigit() and parts[2].isdigit():
                pid, ppid, pgid = int(parts[0]), int(parts[1]), int(parts[2])
                if ppid == me and pgid == pid:
                    try:
                        os.killpg(pid, 9)
                    except OSError:
                        pass
        return
    for d in os.listdir("/proc"):
        if not d.isdigit():
            continue
        try:
            with open("/proc/%s/stat" % d) as f:
                st = f.read().rsplit(")", 1)[1].split()
            if int(st[1]) == me and int(st[3]) == int(d):        # ppid is this process, and it leads its own session
                os.killpg(int(d), 9)
        except (OSError, ValueError, IndexError):
            pass


def _on_term(signum, _frame):
    """SIGTERM (`timeout N ./publish`, a unit stop) and SIGHUP (a closed terminal) end publish through its clean-up: the
    check children die and every `finally` runs, so no random-named check tree is left (bench's rm-treecheck-rqp5014m,
    4.6 GB, was left by `timeout 530 ./publish` on 2026-11-24 7:45 PM PST, when the default action skipped them)."""
    _kill_own_sessions()
    raise SystemExit(128 + signum)


def install_term_handlers():
    """The signals a process can catch that end publish: each goes through _on_term (check-tree-owner boundary)."""
    for s in (signal.SIGTERM, signal.SIGHUP):
        signal.signal(s, _on_term)


# RIMMANDRAKE_STRIP_HOLDER_WRITER_FROM_DOOR_TESTS: a pilot holder's unit writes the mod ledger as HOLDER.<lease>; a door
# test is about the tree, not the publisher, and one that writes a DISPATCH or BACKFILL shard was refused under it.
LEDGER_IDENTITY = ("RM_MODLEDGER_WRITER", "RM_MODLEDGER_TOKEN")
# RIMMANDRAKE_MEASURE_FLOWWORKS_DIG_CALL_QUARTER_SECOND_ON_SITTING_MAP: the same for the publisher's GAME. A game-b run's
# unit carries `game_instance.py env b`, and door tests that read the caller's game (selftest_game_lock,
# selftest_conductor_acts and three more) read red under it, red on the base too, so every game-b publish showed them
# as PRE-EXISTING reds that hid real ones (measured 2026-11-21).
GAME_CHOICE = ("RM_GAME_INSTANCE", "RM_GAME_USERDATA", "RM_GAME_LOGDIR", "GABP_SERVER_PORT", "GABP_TOKEN",
               "RIMFLOW_DRIVER_LOCK")
# RIMMANDRAKE_AUTOBUILD_WRECKEDMACHINES_ONE_BARS_LEFT: the same for the publisher's control store. A judge-look unit carries
# RM_CONTROL_DB=<the live store> (maturation_dispatch.launch_card_look), control.db_path() takes it before a test's own
# store, and four door tests then opened the live store under the guard: the WreckedMachines blind look of 2026-12-06 could
# not publish its verdict.
LIVE_STORE = ("RM_CONTROL_DB",)


# RIMMANDRAKE_RERUN_DOOR_CHECK_DEAD_ON_ENOMEM_NOT_RED: a check killed by the machine's memory measured nothing, and one
# refused a sound landing (2026-11-23). Only a traceback's last line counts: a check's own FAIL text is a red.
ENOMEM_RX = re.compile(r"^OSError: \[Errno 12\]|^MemoryError\b")


# The backstop of one door check that spins; a check that does nothing ends sooner (progress_guard.SILENCE_S).
# budget: danger=a test in an endless loop holds a landing with no end; evidence=none measured, the loop of any new test;
# budget: longest=599s (selftest_maturation_autonomy.py PASS at load 45, 2026-11-24; 36 s alone)
CHECK_CAP_S = 6000


# The temp folder of every check the door runs, on a machine whose seat temp (~/.seat-tmp, claude_bounded.sh) is on a slow
# disk. SteveDesktop: its seat temp is on the 14 TB hard disk; selftest_pipeline_pause took 129-198 s with TMPDIR there
# and 30-33 s with TMPDIR on ~/rm (design/specs/2026-12-11-stevedesktop-two-disks/measurements.md).
CHECK_TMPDIR_ENV = "RM_CHECK_TMPDIR"


def door_env(scratch_dir=None):
    """The environment of each check the door runs: inherited RM_* (outside selftest_env.KEEP_RM_VARS) and live state
    variables dropped (including ledger identity, game choice, control store, picked account), optional per-test scratch
    store redirection when scratch_dir is given, plus the door's flag (rimflow/test_process.DOOR_MARK): a check that
    reads the live load, account or game is red at its first run, never only when the machine is busy
    (RIMMANDRAKE_GUARD_LIVE_READS_IN_TESTS_FAIL_AT_AUTHOR)."""
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import selftest_env
    tmp = os.environ.get(CHECK_TMPDIR_ENV, "").strip()
    env = selftest_env.clean_env(os.environ, scratch_dir, extra={"RM_DOOR_NO_LIVE_READS": "1"})
    if not scratch_dir and tmp:     # a-check-writes-its-temp-files-on-the-fast-disk
        try:
            os.makedirs(tmp, exist_ok=True)
            env["TMPDIR"] = tmp
        except OSError as e:     # the check still runs, in the seat's temp; the line says why
            print("publish: %s=%s cannot be made (%s); the checks write their temp files in TMPDIR=%s"
                  % (CHECK_TMPDIR_ENV, tmp, e, env.get("TMPDIR")), file=sys.stderr, flush=True)
    return env


def died_on_enomem(rc, output):
    last = (output.strip().splitlines() or [""])[-1]
    return rc not in (0, None) and bool(ENOMEM_RX.match(last))


def holds_the_door(top):
    """-> True when `top` holds the door's own code, as every clone of this repo does and a fixture repo does not."""
    return os.path.isfile(os.path.join(top, "src/RimMandrake/Utils/publish.py"))


def tree_red_alarm(top, test, reason):
    """Use the existing publish incident route for a confirmed red on the real tree.
    -> why the incident could not be recorded; None otherwise."""
    # kept_root alone passes a fixture repo that sets PUBLISH_RM_ROOT or PUBLISH_KEPT_ROOT (incidents 2026-12-02, 12-03)
    if kept_root(top) is None or os.environ.get("RM_UNDER_SELFTEST") or not holds_the_door(top):
        return
    sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "rimflow"))
    import incident
    try:
        incident.signal({"incident": {"enabled": True}}, "publish:tree_red:" + test, reason, time.time())
    except (OSError, RuntimeError, ValueError) as exc:
        why = f"could not record the publish incident for {test}: {exc}"
        print("WARNING: " + why)
        return why


def changed_red_input(top, c, output, changed):
    """A changed check or a changed path cited by its failure still owns the red."""
    if changed is None:
        return True
    if c["test"] in changed or set(changed) & door_inputs(top, c["test"]):
        return True
    return reported_red_input(top, output, changed)


def reported_red_input(top, output, changed):
    diagnostic = "\n".join(red_reading(output, n=len(output.splitlines())))
    if top:
        diagnostic = diagnostic.replace(top.rstrip("/") + "/", "")
    return any(re.search(r"(?<![\w.-])" + re.escape(path) + r"(?![\w./-])", diagnostic)
               for p in changed for path in (p, p.removeprefix("src/"), os.path.basename(p)))


def form_diagnostics(check, output):
    """Return the form reading and whether a substantive diagnostic remains."""
    if output.startswith("FAIL live settings read:"):
        return "", True
    if check.get("form") is True:
        return output or "(no output)", False
    pattern = check.get("form_diagnostic")
    if not pattern:
        return "", True
    failures = [line for line in red_reading(output, n=len(output.splitlines()))
                if not CASE_SUMMARY_RX.fullmatch(line) and not re.fullmatch(r"FAIL(?:S:)?\s+\d+", line)]
    advisory = [line for line in failures if re.match(pattern, line)]
    substantive = not advisory or len(advisory) != len(failures) or "Traceback (most recent call last):" in output
    return "\n".join(advisory), substantive


def substantive_output(check, output):
    pattern = check.get("form_diagnostic")
    if not pattern:
        return output
    return "\n".join(line for line in output.splitlines() if not re.match(pattern, line.lstrip()))


def form_line(check, output):
    detail = red_reading(output, n=1) or output.strip().splitlines()[:1] or ["(no output)"]
    print("FORM: %s: %s. Fix: %s" % (
        check["test"], " ".join(detail), check.get("fix", "run the check for the full diagnostic")))


def nightly_red_alarm(top, sha, red, env, left=None):
    """File one alarm for the checked main commit on the existing offline queue. left: {test: {"base", "tip"}} of the
    reds that the day's landings left to the nightly (EVER RED OR CHEAP): each also files the tip check's alarm (the
    incident and the check's one fix ticket), with the day's range and the revert it offers."""
    if env.get("RM_UNDER_SELFTEST"):
        return
    landing_left_alarms(top, left or {})
    item = "RIMMANDRAKE_FIX_NIGHTLY_DOOR_C" + sha[:12].upper()
    cli = os.path.join(top, "src", "RimMandrake", "rimflow", "cli.py")
    title = "Nightly publish door red on main %s (%d checks)" % (sha, len(red))
    detail = "Red checks: %s. Full readings: Transient/selftests_nightly.last." % ", ".join(red)
    env = dict(env, RIMFLOW_SEAT="RUNNER", RM_FILING_PROGRAM="nightly_scope")
    try:
        # RUNNER may not `file` (model.RUNNER_VERBS): like an ops_watch alarm it spawns from the ops alarm parent
        with open(os.path.join(top, "src", "RimMandrake", "Utils", "ops_watch_rules.json")) as fh:
            parent = json.load(fh)["alarm"]["parent"]
        result = subprocess.run([sys.executable, cli, "spawn", "--from", parent, "--name", item, "--for", "BENCH",
                                 "--kind", "alarm", "--needs", "offline", "--title", title, "--why", detail,
                                 "--publish"],
                                cwd=top, env=env, capture_output=True, text=True, timeout=GIT_TIMEOUT_S)
        print(result.stdout + result.stderr, end="", flush=True)
        if result.returncode:
            print("Nightly door alarm %s filing returned %d on main %s" % (item, result.returncode, sha), flush=True)
    except (OSError, subprocess.SubprocessError, ValueError, KeyError) as exc:
        print("Nightly door could not file its alarm on main %s: %s" % (sha, exc), flush=True)


def landing_left_alarms(top, left, alarm=None):
    """tests-earn-their-place part 5: a nightly red of a check that a landing left to the nightly files the same alarm as
    a tip check red (tip_check.alarm), naming the day's range base..tip and offering its revert. -> {test: why it was
    not recorded, or None}."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import tip_check as TC
    alarm = alarm or TC.alarm
    rows = {c["test"]: c for c in nightly_door_list(top).values()} if left else {}
    said = {}
    for test, e in sorted(left.items()):
        base, tip = e.get("base"), e.get("tip")
        d = run(top, "diff", "--name-only", "--no-renames", "-z", base, tip, check=False) if base and tip else None
        changed = sorted(x for x in d.stdout.split("\0") if x) if d is not None and d.returncode == 0 else []
        try:
            revert, _touched = TC.revert_offer(top, base, tip, rows.get(test, {"test": test}), changed) if tip \
                else (None, [])
        except (OSError, ValueError) as exc:
            revert = None
            print("Nightly: no revert offer for %s: %s" % (test, exc), flush=True)
        why = ("nightly red of %s, a check the landings left to the nightly (EVER RED OR CHEAP) since %s; the day's "
               "range %s..%s" % (test, e.get("since"), (base or "?")[:12], (tip or "?")[:12]))
        said[test] = alarm(top, test, why, revert, tip=tip)
        print("Nightly: %s%s" % (why, "" if not said[test] else " (not recorded: %s)" % said[test]), flush=True)
    return said


def nightly_door_list(top):
    """-> every door check the nightly runs, keyed by (test, args): the pipeline tests but the live-excluded, and the
    whole-tree checks."""
    tree = _committed(top, TREE_CHECKS) or {}
    pipeline = pipeline_cfg(top) or {}
    checks = {(c["test"], tuple(c.get("args") or ())): dict(c, nightly_pipeline=True)
              for c in pipeline.get("tests", ()) if c["test"] not in pipeline.get("live_excluded", ())}
    tree_rows, tree_off = _maturation_off().split(tree.get("checks", ()), top)
    checks.update(((c["test"], tuple(c.get("args") or ())), c) for c in tree_rows)
    # the nightly's pipeline rows run only when pipeline_tests.d says nightly: true; the skip line counts what the switch
    # removed from the rows, so nobody reads the nightly's silence on them as a pass
    _maturation_off().say(len(tree_off) + len(pipeline.get("switched_off", ())), "the nightly door")
    return checks


def nightly_door_checks(top, only=None, deadline=None, results=None, estimate=None):
    """Run all configured door checks once on the clean main checkout. Return the alarm to file after the mod sweep.
    only: None, or the set of check names the nightly's budget keeps (nightly_fits_one_hour); deadline: the
    time.monotonic() at which the nightly's hour ends; estimate: None, or test -> its recorded seconds (a check that
    cannot finish by the deadline does not start). results: a dict that gets {test: (state, seconds)}."""
    sha = out(top, "rev-parse", "HEAD")
    if not ref_exists(top, "refs/remotes/origin/main") or sha != out(top, "rev-parse", "refs/remotes/origin/main"):
        print("Nightly door needs a checkout of origin/main.", flush=True)
        return 1, None
    if run(top, "diff", "--quiet", "HEAD", "--", check=False).returncode:
        print("Nightly door needs a clean checkout of origin/main.", flush=True)
        return 1, None
    checks = nightly_door_list(top)
    if only is not None:
        checks = {k: c for k, c in checks.items() if c["test"] in only}
    print("Nightly door on main %s: %d checks" % (sha, len(checks)), flush=True)
    DT = _door_timing()
    rec = DT.begin(top)
    unmeasured = set()
    try:
        _run_tree_checks(top, {"checks": list(checks.values())}, what="nightly door check", nightly=True,
                         deadline=deadline, unmeasured=unmeasured, estimate=estimate)
    except Refuse as error:
        reds = [t for t in (error.reds or ()) if t not in unmeasured]
        if reds:
            print(str(error), flush=True)
            return 1, (sha, reds)
    finally:
        if rec in DT._STACK:
            DT._STACK.remove(rec)
        if results is not None:
            for c in rec["checks"]:
                results[c["test"]] = ("PASS" if c["rc"] == 0 else "UNMEASURED" if c["test"] in unmeasured and
                                      c["rc"] is not None else "FAIL", c["s"])
    return 0, None


def _run_tree_checks(top, cfg, what="tree check", base=None, committed=False, changed=None, *, forms=None,
                     nightly=False, unmeasured=None, deadline=None, estimate=None, max_workers=None,
                     allow_mechanical=True, recovery=False):
    """Run a set of checks and distinguish comparable reds on the origin commit. deadline: None, or the time.monotonic()
    at which a test time budget ends (design/specs/2026-12-04-test-time-budgets/boundary.md): a check that has not
    started by then, or waits for a check slot past it, is deferred; one still running then is ended (UNMEASURED). The
    comparison of a red on the base commit runs past it (a_red_at_the_door_still_refuses). estimate: None, or test ->
    its recorded seconds: with a deadline, a check whose recorded seconds no longer fit the time left is deferred at
    its start, not started and then cut (a_budgeted_check_starts_only_if_it_can_finish)."""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import door_cgroup          # OS cgroup slice (rm-door-checks.slice) in place of the load-average cap on check slots
    import progress_guard       # a hung check ends on no progress; a slow one on a loaded machine does not
    import treecheck_slots      # each check holds one of the machine's check slots while it runs, across all publishes
    from selftest_own_dirs import own_dir   # a check tree that names its owner (its name is historical: not only tests)
    limit = cfg.get("timeout_s", CHECK_CAP_S)
    env = door_env()
    if door_cgroup.in_verifier_slice() and not os.environ.get(door_cgroup.SLICE_ENV, "").strip():
        cgroup_info, cgroup_why = None, "already in rm-verifier.slice"
    else:
        cgroup_info, cgroup_why = door_cgroup.bounded_info()
        if cgroup_info is None and not door_cgroup._disabled():
            print("publish: door checks could not enter %s (%s); running on the load-average cap"
                  % (door_cgroup.target_slice(), cgroup_why), file=sys.stderr, flush=True)
    result_cache = None
    reused = set()
    if what == "tree check" and not nightly and not recovery:
        import door_result_cache
        cmode = door_result_cache.cache_mode(os.environ)
        if cmode != "off":
            result_cache = door_result_cache.DoorResultCache(door_result_cache.cache_dir(RM_ROOT, os.environ), mode=cmode)

    recorded = {}                       # a tree -> its tree_blobs, read once, for the pipeline tests' read records

    def keep_reads(c, tree, rec):
        DR = _door_reads()
        if tree not in recorded:
            try:
                recorded[tree] = DR.tree_blobs(lambda *a: subprocess.run(
                    ["git", "-C", tree, *a], capture_output=True, text=True, timeout=GIT_TIMEOUT_S), "HEAD")
            except (OSError, subprocess.SubprocessError):
                recorded[tree] = None   # could not look: this run keeps no record, so the next door keeps the closure
        if recorded[tree] is not None:
            DR.keep(os.path.join(RM_ROOT, DOOR_READS), c["test"], rec, recorded[tree])

    check_gate, say_once = os.path.join(RM_ROOT, CHECK_GATE), treecheck_slots.Throttle()

    deferred = set()                    # the checks a deadline left for the tip check (never run late)

    def cannot_finish(c, end):
        if end is None or estimate is None:
            return False
        s = estimate(c["test"])
        return s is not None and time.monotonic() + s > end

    room = None
    if nightly:                         # nightly_yields_to_the_machine_line: one check always, more under the line
        import nightly_room
        room = nightly_room.shared()

    def one(c, tree=top, budgeted=True, bypass_cache=False):
        if room is None:
            return _one_slotted(c, tree, budgeted, bypass_cache)
        if not room.enter(deadline if budgeted and not c.get(NEVER_DEFERRED) else None):
            deferred.add(c["test"])
            return c, None, "deferred: the machine stayed at its line until the budget ended", 0.0
        try:
            return _one_slotted(c, tree, budgeted, bypass_cache)
        finally:
            room.leave()

    def _one_slotted(c, tree=top, budgeted=True, bypass_cache=False):
        # RIMMANDRAKE_BOUND_PUBLISH_CHECKS_ACROSS_RUNS_LOAD_NEAR_FIFTY: the six at a time of each publish wait here for a
        # machine-wide check slot (treecheck_slots.checks_n()), so three publishes no longer run 18 checks at once
        end = deadline if budgeted and not c.get(NEVER_DEFERRED) else None    # door_never_defers_an_edited_check
        t_wait = time.monotonic()
        if end is not None and t_wait >= end:
            deferred.add(c["test"])
            return c, None, "deferred: the budget ended before it started", 0.0
        if cannot_finish(c, end):
            deferred.add(c["test"])
            return c, None, "deferred: its recorded seconds do not fit the time left", 0.0

        def run_slotted(extra_env=None, tmp_box=None):
            with treecheck_slots.check_slot(check_gate, c["test"], say_once, deadline=end, recovery=recovery):
                waited = time.monotonic() - t_wait
                if cannot_finish(c, end):
                    deferred.add(c["test"])
                    return (c, None, "deferred: its recorded seconds do not fit the time left", 0.0), waited
                return _one(c, tree, end, extra_env=extra_env, tmp_box=tmp_box), waited

        try:
            if result_cache is not None and tree == top and not bypass_cache and not c.get("shadow"):
                args_list = [str(x) for x in c.get("args") or []]
                check_env = dict(env)
                if os.path.basename(c["test"]).startswith("selftest"):
                    check_env["RM_UNDER_SELFTEST"] = "1"
                waited_box = [0.0]

                def cached_runner(_trace_dir, armed_env):
                    tmp_box = [None]
                    got_inner, w_inner = run_slotted(extra_env=armed_env, tmp_box=tmp_box)
                    waited_box[0] = w_inner
                    return got_inner[1], got_inner[2], got_inner[3], tmp_box[0]

                try:
                    outcome = result_cache.run_with_cache(
                        c["test"], args_list, tree, check_env, cached_runner, check_cfg=c, deadline=end
                    )
                except OSError as exc:
                    print("WARNING: door result cache unavailable for %s (%s); running check without cache"
                          % (c["test"], exc))
                    got, waited = run_slotted()
                else:
                    if outcome.status in ("hit", "shared_hit"):
                        reused.add(c["test"])
                    elif outcome.status == "shadow_disagree":
                        print("WARNING: door result cache shadow disagreement on %s (%s); stored record evicted"
                              % (c["test"], outcome.reason))
                    got = (c, outcome.rc, outcome.output, outcome.elapsed_s)
                    waited = waited_box[0]
            else:
                got, waited = run_slotted()
        except treecheck_slots.PastDeadline:
            deferred.add(c["test"])
            return c, None, "deferred: no check slot within the budget", 0.0
        _door_timing().check(what, c["test"], got[3], waited, got[1])
        return got

    def _one(c, tree, end=None, extra_env=None, tmp_box=None):
        t0 = time.monotonic()
        # a TMPDIR of the check's own, gone after: every publish ran selftest_alpha_biomes_census.py in ours, and its
        # five git repos a run were 2,236 of the scratch cleaner's 3,836 waiting clones (2026-11-18). It carries this
        # process as its owner, so a publish killed past its clean-up (SIGKILL) has its trees removed by the next
        # publish (design/specs/2026-11-27-check-tree-owner/boundary.md); signals=False keeps _on_term
        with own_dir("publish_check", prefix="publish_check_", signals=False) as tdir:
            if tmp_box is not None:
                tmp_box[0] = tdir
            try:
                argv = [sys.executable, os.path.join(tree, c["test"])] + [str(x) for x in c.get("args") or []]
                rec = os.path.join(tdir, "door_reads.rec") if what == "pipeline check" else None
                base_env = extra_env if extra_env is not None else env
                extra = {treecheck_slots.CHECK_HELD_ENV: str(os.getpid()), "RM_DOOR_NO_LIVE_READS": "1"}
                settings_report = None
                if tree == top and (c.get("nightly_pipeline") or what == "pipeline check"
                                    or os.path.basename(c["test"]).startswith("selftest")):
                    settings_report = os.path.join(tdir, "live_settings_reads")
                    extra["RM_UNDER_SELFTEST"] = "1"
                import selftest_env
                e = selftest_env.clean_env(base_env, tdir, extra=extra)
                cap = limit if end is None else max(1.0, min(limit, end - time.monotonic()))
                check_env = _door_reads().hook_env(e, tree, rec, settings_report)
                if cgroup_info is not None:
                    r, _rep, oom_why = door_cgroup.run(argv, cgroup_info, cap_s=cap, cwd=tree, env=check_env)
                    if oom_why is not None:
                        return c, None, oom_why, time.monotonic() - t0
                else:
                    r = progress_guard.run(argv, cwd=tree, cap_s=cap, env=check_env)
                if settings_report and os.path.isfile(settings_report):
                    with open(settings_report, encoding="utf-8") as report:
                        return c, 1, report.read(), time.monotonic() - t0
                if rec and r.returncode == 0:
                    keep_reads(c, tree, rec)
                return c, r.returncode, (r.stdout or "") + (r.stderr or ""), time.monotonic() - t0
            except subprocess.TimeoutExpired as e:      # a Hung of the guard: it names which bound ended the check
                return c, None, str(e), time.monotonic() - t0
    t0 = time.monotonic()
    pool_n = max(1, int(max_workers if max_workers is not None else treecheck_slots.checks_n()))
    with concurrent.futures.ThreadPoolExecutor(max_workers=pool_n) as ex:
        res = list(ex.map(one, cfg["checks"]))
    for i, (c, rc, o, _t) in enumerate(res):   # again once, alone (the six at a time are over); its second reading stands
        if not nightly and died_on_enomem(rc, o):
            print("%s %s died on out of memory (it measured nothing): ran again, alone" % (what, c["test"]))
            res[i] = one(c, bypass_cache=True)
    wall = time.monotonic() - t0
    if deferred:
        print("%ss DEFERRED to the tip check (the budget ended): %s" % (what, ", ".join(sorted(deferred))))
        rec = _door_timing().current()      # None: no publish record is open (a nightly, a tip check): nothing to note
        if rec is not None:
            _door_timing().note(deferred=sorted(set(rec.get("deferred", ())) | deferred))
    slow = [(c["test"], o) for c, rc, o, _t in res if rc is None and c["test"] not in deferred]
    # a check that said it could not look (unmeasured_exit.py) is UNMEASURED: no red, and the tip check holds its
    # pointer on it (tip_check_holds_the_pointer_on_a_check_that_could_not_look)
    from unmeasured_exit import could_not_look
    blind = {c["test"]: o for c, rc, o, _t in res if could_not_look(rc, o)}
    if unmeasured is not None:
        unmeasured.update(t for t, _ in slow)
        unmeasured.update(deferred)
        unmeasured.update(blind)
    for t, o in sorted(blind.items()):
        said = [ln.strip() for ln in o.splitlines() if "COULD NOT LOOK" in ln or "UNMEASURED" in ln][:2]
        shown = "; ".join(said)[:300]   # cut-ok: a one-line display of the check's own words, never stored
        print("WARNING: %s %s could not look: UNMEASURED, not refused (%s)" % (what, t, shown))
    for c, _rc, o, _t in res:   # a shadow check is shown, never refused
        if c.get("shadow") and not nightly:
            print("shadow %s %s: %s" % (what, c["test"], (o.strip().splitlines() or ["(no output)"])[-1]))
    red, form_cand, form_count = [], [], 0
    for c, rc, output, _ in res:
        if c["test"] in blind:
            continue
        if nightly:
            if rc != 0:
                red.append((c, output, rc))
            continue
        if rc in (0, None) or c.get("shadow"):
            continue
        form, substantive = form_diagnostics(c, output)
        if form:
            if base is not None and not (allow_mechanical and forms is not None
                                         and os.path.basename(c["test"]) in MECHANICAL):
                form_cand.append((c, form, rc, substantive))
            else:
                form_count += not substantive
                if forms is None:
                    form_line(c, form)
                else:
                    forms[c["test"]] = c, form
        if substantive:
            red.append((c, substantive_output(c, output), rc))
    for t, why in slow if not nightly else ():
        print("WARNING: %s %s was ended (%s): UNMEASURED, not refused" % (what, t, why))
    notes, pre, flaky = {}, [], []
    if red and base is not None:
        settings_red = [row for row in red if row[1].startswith("FAIL live settings read:")]
        other_red = [row for row in red if not row[1].startswith("FAIL live settings read:")]
        red = []
        if other_red:
            def compare_one(c, tree):
                row, rc, output, elapsed = one(c, tree, budgeted=False)
                if rc not in (0, None) and not form_diagnostics(c, output)[1]:
                    return row, 0, "", elapsed
                return row, rc, substantive_output(c, output), elapsed

            red, pre = split_pre_existing(top, base, other_red, compare_one, committed=committed, flaky=flaky,
                                         whole_tree=what == "tree check")
        red.extend((c, o, "the test must name a fixture") for c, o, _rc in settings_red)
        known_reds = refresh_reds() if pre and what == "pipeline check" and not legacy_pipeline_selection() else {}
        if what == "tree check" or known_reds:
            unrelated = []
            for c, o, note in pre:
                prior = known_reds.get(c["test"])
                if (what == "tree check" or prior is not None) and (
                    changed_red_input(top, c, o, changed) or (prior and reported_red_input(top, prior, changed))
                ):
                    red.append((c, o, note + "; the change touches its check or reported input"))
                else:
                    unrelated.append((c, o, note))
            pre = unrelated
        for c, o, note in flaky:
            fails = red_reading(o)
            print("WARNING: FLAKY, not refused: %s %s is %s (%s). A defect of its own to fix and file. rerun: python3 %s"
                  % (what, c["test"], note, "; ".join(fails) or "no FAIL line", c["test"]))
        for c, o, note in pre:
            fails = red_reading(o)
            if what == "tree check":
                tree_red_alarm(top, c["test"], " | ".join(fails) or note)
            print("WARNING: PRE-EXISTING RED, not refused: %s %s is %s (%s). Your change did not make it; it is a defect "
                  "of its own to fix and file. rerun: python3 %s" % (what, c["test"], note,
                                                                   "; ".join(fails) or "no FAIL line", c["test"]))
        notes = {c["test"]: note for c, _o, note in red}
        red = [(c, o) for c, o, _note in red]
    else:
        red = [(c, o) for c, o, _rc in red]
    form_red, form_notes = [], {}
    if form_cand:
        form_sub = {c["test"]: sub for c, _f, _rc, sub in form_cand}

        def compare_form(c, tree):
            row, rc, output, elapsed = one(c, tree, budgeted=False)
            if rc in (0, None):
                return row, rc, output, elapsed
            form_out, _ = form_diagnostics(c, output)
            return row, (rc if form_out else 0), form_out, elapsed

        form_flaky = []
        still_form, pre_form = split_pre_existing(
            top, base, [(c, f, rc) for c, f, rc, _sub in form_cand],
            compare_form, committed=committed, flaky=form_flaky, whole_tree=what == "tree check",
        )
        for c, o, note in form_flaky:
            fails = red_reading(o)
            print("WARNING: FLAKY, not refused: %s %s is %s (%s). A defect of its own to fix and file. rerun: python3 %s"
                  % (what, c["test"], note, "; ".join(fails) or "no FAIL line", c["test"]))
        for c, o, _note in pre_form:
            form_count += not form_sub[c["test"]]
            if forms is None:
                form_line(c, o)
            else:
                forms[c["test"]] = c, o
        form_notes = {c["test"]: note for c, _o, note in still_form}
        form_red = [(c, o) for c, o, _note in still_form]
    if red:
        for c, o in form_red:
            if forms is None:
                form_line(c, o)
            else:
                forms[c["test"]] = c, o
        lines = []
        for c, o in red:
            fails = red_reading(o)
            lines.append("  %s\n    %s\n%s    fix: %s\n    rerun: python3 %s"
                         % (c["test"], "\n    ".join(fails) or (o.strip().splitlines() or ["(no output)"])[-1],
                            "    %s\n" % notes[c["test"]] if c["test"] in notes else "",
                            c.get("fix", "see the test's FAIL line"), c["test"]))
        raise Refuse("%d %s(s) red%s:\n%s"
                     % (len(red), "whole-tree check" if what == "tree check" else what,
                        "" if nightly else " after your commit", "\n".join(lines)),
                     reds=[c["test"] for c, _o in red], outputs={c["test"]: o for c, o in red})
    if form_red:
        lines = []
        for c, o in form_red:
            fails = red_reading(o)
            lines.append("  %s\n    %s\n%s    fix: %s\n    rerun: python3 %s"
                         % (c["test"], "\n    ".join(fails) or (o.strip().splitlines() or ["(no output)"])[-1],
                            "    %s\n" % form_notes[c["test"]] if c["test"] in form_notes else "",
                            c.get("fix", "see the test's FAIL line"), c["test"]))
        raise Refuse("%d %s(s) red (form)%s:\n%s"
                     % (len(form_red), "whole-tree check" if what == "tree check" else what,
                        "" if nightly else " after your commit", "\n".join(lines)),
                     reds=[c["test"] for c, _o in form_red], outputs={c["test"]: o for c, o in form_red},
                     form_only=True)
    print("%ss: %d green%s%s%s%s in %.1f s" % (what, len(res) - len(slow) - len(deferred) - len(pre) - len(flaky) - form_count,
                                           ", %d reused" % len(reused) if reused else "",
                                           ", %d form" % form_count if form_count else "",
                                           ", %d PRE-EXISTING red (not refused)" % len(pre) if pre else "",
                                           ", %d FLAKY (not refused)" % len(flaky) if flaky else "", wall))
    return wall


def _changed_since_origin(top, rev="HEAD"):
    """-> the paths `rev`'s local commits touch, or None when there is no origin/main to diff against (unknown, which the
    checks treat as 'run everything', never as 'nothing changed')."""
    _, track, _label = target_ref(top)
    if not ref_exists(top, track):
        return None
    r = run(top, "diff", "--name-only", "--no-renames", "-z", "%s...%s" % (track, rev), check=False)
    return [p for p in (r.stdout or "").split("\0") if p] if r.returncode == 0 else None


SKIP_VARS = ("RM_PUBLISH_SKIP_TREE_CHECKS", "RM_PUBLISH_SKIP_PIPELINE_CHECKS")
SKIP_TRAILER = "Door-skipped"


def door_skips():
    """-> [(variable, reason)] for each door skip set in the environment, the reason on one line."""
    return [(v, " ".join(os.environ[v].split())) for v in SKIP_VARS if os.environ.get(v, "").strip()]


def with_skip_trailers(top, msg, skips):
    """The message with one `Door-skipped: <VAR>: <why>` trailer per skip, merged into any trailer block it has
    (RIMMANDRAKE_RECORD_DOOR_SKIP_FOUR_LANDINGS_LEFT_NO_TRACE: a skip only printed a line, so an audit could not
    tell which landings skipped the door)."""
    if not skips:
        return msg
    args = [a for v, why in skips for a in ("--trailer", "%s: %s: %s" % (SKIP_TRAILER, v, why))]
    # explicit policy: a trailer.ifexists=replace in config kept only the last skip's reason
    r = subprocess.run(["git", "interpret-trailers", "--where", "end", "--if-exists", "add", "--if-missing", "add", *args],
                       cwd=top, input=msg, capture_output=True, text=True, timeout=60)
    if r.returncode:
        raise Refuse("cannot write the door-skip trailer: %s" % (r.stderr or r.stdout).strip())
    return r.stdout


def with_maker_trailers(top, msg):
    """The message with `Made-in-session:` and `Made-in-unit:` trailers naming the landing run, merged into any trailer
    block it has, so code_review_status.py mark-clean can refuse the maker's own clean mark
    (CODE_REVIEW_ENFORCE_REVIEWER_NOT_AUTHOR). A stamp that cannot be written warns and lands the commit unstamped: a
    missing stamp is a fault of form, and an unstamped commit reads as a commit of unknown maker."""
    try:
        import review_identity as RI
        mine = RI.maker_marks()
        pairs = [(RI.MAKER_SESSION, mine["session"]), (RI.MAKER_UNIT, mine["unit"])]
    except Exception as e:  # noqa: BLE001 - a stamp never stops a landing
        print("WARN: no maker stamp on this commit (%s: %s)" % (type(e).__name__, e), file=sys.stderr)
        return msg
    args = [a for k, v in pairs if v for a in ("--trailer", "%s: %s" % (k, " ".join(v.split())))]
    if not args:
        return msg
    try:
        r = subprocess.run(["git", "interpret-trailers", "--where", "end", "--if-exists", "addIfDifferent",
                            "--if-missing", "add", *args], cwd=top, input=msg, capture_output=True, text=True,
                           timeout=60)  # budget: danger=a hung git holds the landing; longest=1s (one interpret-trailers, measured 2026-11-29)
    except (OSError, subprocess.SubprocessError) as e:
        print("WARN: no maker stamp on this commit (%s)" % e, file=sys.stderr)
        return msg
    if r.returncode:
        print("WARN: no maker stamp on this commit (%s)" % (r.stderr or r.stdout).strip(), file=sys.stderr)
        return msg
    return r.stdout


def _undo(top, made, named):
    """Take this run's refused commit back off HEAD, only if HEAD is still that commit: the publish lock does not cover
    a peer's plain `git commit`, and a bare `reset --soft <made>~1` took one made on top of ours during the checks off
    the branch too (RIMMANDRAKE_GUARD_PUBLISH_ROLLBACK_AGAINST_PEER_COMMIT). -> what was done, for the refusal."""
    # A sparse deletion has no working file to recover its intent from. Leave
    # its index absence intact when restoring the parent HEAD. Reset only the
    # non-deleted changed leaves, not a named directory's unrelated staged peers.
    reset_paths = [p for p in out(top, "diff", "--name-only", "-z", "--no-renames", "--diff-filter=d",
                                 made + "~1", made, "--", *named).split("\0") if p]
    if run(top, "update-ref", "-m", "publish: undo a refused commit", "HEAD", made + "~1", made, check=False).returncode:
        return ("HEAD moved past this run's commit %s during the checks (a commit made meanwhile), so HEAD was left as "
                "it is: both commits are still on the branch, unpublished" % made[:12])
    if reset_paths:
        run(top, "reset", "-q", "--", *reset_paths)
    return "this run's commit was undone: your files are as you left them"


LEDGER_SHARDS = "infrastructure/state/ledger/events/"
ITEMS_DIR = "infrastructure/state/items/"


def carried_prose_moves(top, named):
    """-> the prose-move paths `rimflow close` left on disk, carried with a ledger shard. close renames
    items/<ID>.md to items/closed/<ID>.md and leaves the commit to the caller; a helper publishes only its shard, so
    the move never landed (six items drifted by 2026-11-20, RIMMANDRAKE_LAND_CLOSED_PROSE_MOVE_HELPERS_PUBLISH_SHARD_ONLY).
    Only the exact pair counts: a tracked items/<ID>.md deleted from the tree whose items/closed/<ID>.md exists. A
    publish that names no ledger shard carries nothing."""
    if not any(p.startswith(LEDGER_SHARDS) for p in named):
        return []
    r = run(top, "ls-files", "--deleted", "-z", "--", ITEMS_DIR)     # unreadable: a Refuse, never "none"
    out_ = []
    for p in (r.stdout or "").split("\0"):
        rest = p[len(ITEMS_DIR):] if p.startswith(ITEMS_DIR) else ""
        if not rest.endswith(".md") or "/" in rest:
            continue
        closed = ITEMS_DIR + "closed/" + rest
        if os.path.isfile(os.path.join(top, closed)):
            out_ += [x for x in (p, closed) if x not in named]
    return out_


PROSE_RANGE = []        # [base, local head, landed sha] of this run's landing, for the prose check that main() runs after it


def prose_after(top):
    """The faults of the guiding prose that this run landed, for the same writer (guiding_prose.py; page
    design/specs/2026-11-23-guiding-prose-check/boundary.md). Run by main() after the landing, outside the clone lock: it
    refuses nothing and never changes the exit code."""
    if not PROSE_RANGE:
        return
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import guiding_prose
        text = guiding_prose.after_publish(top, *PROSE_RANGE)
    except Exception as e:  # noqa: BLE001  the landing is done
        text = "GUIDING PROSE: UNMEASURED, the check did not load (%s: %s). The landing is complete." % (type(e).__name__, e)
    if text:
        print(text)


def direct_after(top):
    """What each landed direct commit still owes: the commits of this run's landing whose message carries a `Direct:`
    trailer, read by direct_record.check (page design/specs/2026-12-05-direct-record/boundary.md). Run by main() after
    the landing, like prose_after: it prints, refuses nothing and never changes the exit code."""
    if not PROSE_RANGE:
        return
    base, head, sha = PROSE_RANGE
    try:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
        import direct_record as DR
        shas = DR.landed_direct(top, base, sha)
        if shas and head != sha:        # replayed on others' landings: base..sha holds their direct commits too
            own = {_carrier(top, c, base, sha) for c in out(top, "rev-list", "%s..%s" % (base, head)).split()}
            shas = [s for s in shas if s in own]
        if not shas:
            return
        _rc, lines = DR.check(top, shas)
        text = "\n".join(lines)
    except Exception as e:  # noqa: BLE001  the landing is done
        text = ("DIRECT RECORD: COULD NOT LOOK, the check did not run (%s: %s). The landing is complete; run "
                "`python3 src/RimMandrake/rimflow/direct_record.py check %s..%s`." % (type(e).__name__, e,
                                                                                      base[:12], sha[:12]))
    print(text)


def truestore_after(top):
    """The Truestore pages (design/truestore/) that this run's landing left red, because it changed a line that they cite
    (truestore.after_publish; page design/specs/2026-12-23-truestore-in-use/boundary.md). Run by main() after the
    landing, like prose_after: it prints, refuses nothing and never changes the exit code."""
    if not PROSE_RANGE:
        return
    base, head, sha = PROSE_RANGE
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import truestore
        text = truestore.after_publish(top, base, head, str(sha))
    except Exception as e:  # noqa: BLE001  the landing is done
        text = "TRUESTORE PAGES: COULD NOT LOOK, the check did not run (%s: %s). The landing is complete." % (type(e).__name__, e)
    if text:
        print(text)


def plant_door(top):
    """A planted fault that a killed `maturation.py red-seen` left in this clone is reversed from its record before
    anything is committed, and named in one line; one that cannot be reversed, an unreadable record or a red-seen
    running now refuses: the named paths may hold a fault that is not the mod (plant_record.py;
    RIMMANDRAKE_RESTORE_TREE_WHEN_RED_SEEN_IS_KILLED_PLANT_STAYED_APPLIED)."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rimflow"))
    import plant_record
    pl = plant_record.check(top)
    if pl["state"] in plant_record.STOPS:
        raise Refuse(pl["line"])
    if pl["line"]:
        print(pl["line"])


def _repair_forms(top, changed, candidate, forms):
    fixable = [(c, output, MECHANICAL[os.path.basename(path)]) for path, (c, output) in forms.items()
               if os.path.basename(path) in MECHANICAL]
    repaired, fixed, paths, err = {}, None, [], None
    try:
        with full_head_tree(top, rev=candidate, what="repair candidate", lands=True) as tree:
            for c, output, repair in fixable:
                got = repair(tree, output)
                if got:
                    repaired[c["test"]] = got
            paths = sorted({p for ps in repaired.values() for p in ps})
            if paths:
                fixed = commit(tree, paths, "form repair: regenerate " + ", ".join(sorted(repaired)))
                if fixed:
                    run(top, "fetch", "-q", tree, fixed)
    except (Refuse, OSError, ValueError, subprocess.SubprocessError) as exc:
        err = exc
    if fixed and err is None:
        remaining = {}
        delta = None if changed is None else sorted(set(changed) | set(paths))
        try:
            door_checks(top, delta, landing=(fixed, "form repair"), forms=remaining, allow_mechanical=False)
        except Refuse as exc:
            if exc.form_only:
                for t in exc.reds or ():
                    forms.pop(t, None)
                raise
            err = exc
        else:
            if not (repaired.keys() & remaining.keys()):
                forms.update(remaining)
                return fixed, repaired
            return candidate, {}
    if err is not None:
        for c, output, _ in fixable:
            forms[c["test"]] = dict(c, fix="%s (automatic repair: %s)" % (
                c.get("fix", "run the check"), " ".join(str(err).split()))), output
    remaining = {}
    try:
        door_checks(top, changed, landing=(candidate, "unrepaired form"), forms=remaining, allow_mechanical=False)
    except Refuse as exc:
        for t in exc.reds or ():
            forms.pop(t, None)
        if err is not None and exc.form_only:
            raise Refuse("%s\n    (automatic repair: %s)" % (exc, " ".join(str(err).split())),
                         reds=exc.reds, outputs=exc.outputs, form_only=True) from exc
        raise
    return candidate, {}


def _say_forms(forms, repaired, sha):
    for test, (check, output) in forms.items():
        if test in repaired:
            print("FORM REPAIRED: %s rebuilt %s (commit %s)" % (test, ", ".join(repaired[test]), sha[:12]))
        else:
            form_line(check, output)


def _recheck_on_origin_move(top, check_state, forms):
    """Return a recheck(candidate, up_now) hook for land() that re-runs only the checks whose inputs origin/main's
    move touched since the door checks finished, against the commit that lands."""
    def recheck(candidate, up_now):
        prev_up = check_state.get("up")
        if not prev_up or up_now == prev_up:
            return
        moved_paths = _diff_paths(top, prev_up, up_now)
        moved_modes = changed_modes(top, prev_up, up_now)
        moved_listed = _gained_or_lost(top, prev_up, up_now)
        base = door_base(top, candidate)
        prev_tree = list(check_state.get("tree_checks") or ())
        prev_pipe = list(check_state.get("pipeline_checks") or ())
        skip_mech = {t for t in (forms or ()) if os.path.basename(t) in MECHANICAL}
        allow_mech = check_state.get("allow_mechanical", True)
        is_recovery = bool(check_state.get("recovery"))
        cfg_changed = moved_paths is None or any(
            p == TREE_CHECKS or p.startswith(PIPELINE_TESTS) for p in moved_paths)
        if not cfg_changed and not prev_tree and not prev_pipe:
            check_state["up"] = up_now
            check_state["rev"] = candidate
            return
        lane = RECOVERY_LANE if is_recovery else TEXT_LANE
        with full_head_tree(top, rev=candidate, what="new replay", lands=True, lane=lane) as tree:
            tcfg = _committed(tree, TREE_CHECKS)
            pcfg = pipeline_cfg(tree)
            moved_missing = {p for p in (moved_listed or ()) if p.endswith(".py")
                             and not os.path.exists(os.path.join(tree, p))}
            if cfg_changed:
                delta = _diff_paths(top, base[0], candidate) if base[0] else None
                to_run_tree = _tree_selected(tree, delta, tcfg, base, committed=True) if tcfg else []
                in_pipe = bool(pcfg and delta != [])
                skip_pipe = door_bypass("RM_PUBLISH_SKIP_PIPELINE_CHECKS", top)
                to_run_pipe = selected_pipeline(tree, delta, pcfg, base, "HEAD") if in_pipe and not skip_pipe else []
                changed_now = delta
            else:
                to_run_tree = tree_selection(tree, moved_paths, {"checks": prev_tree},
                                             missing=moved_missing, modes=moved_modes) if prev_tree else []
                store = os.path.join(RM_ROOT, DOOR_READS)
                to_run_pipe = _touched_pipeline_checks(tree, prev_pipe, moved_paths, moved_listed, store)
                changed_now = _diff_paths(top, base[0], candidate) if base[0] else check_state.get("changed")
            to_run_tree = [c for c in to_run_tree if c["test"] not in skip_mech]
            if to_run_tree and tcfg:
                if forms is not None:
                    for c in to_run_tree:
                        forms.pop(c["test"], None)
                _run_selected_tree(tree, changed_now, tcfg, base, committed=True, forms=forms,
                                   selected=to_run_tree, allow_mechanical=allow_mech, recovery=is_recovery)
            if to_run_pipe and pcfg:
                run_selected_pipeline(tree, to_run_pipe, pcfg, base, committed=True, forms=forms,
                                      changed=changed_now, allow_mechanical=allow_mech, recovery=is_recovery)
        check_state["up"] = up_now
        check_state["rev"] = candidate
        if cfg_changed:
            check_state["tree_checks"] = to_run_tree
            check_state["pipeline_checks"] = to_run_pipe
    recheck.needed = lambda up_now: check_state.get("up") not in (None, "", up_now)
    return recheck


def _publish(top, paths, msg, cwd=None, *, push_fence=None, recovery=None, _recovery_verified=False, pinned=None):
    plant_door(top)
    if recovery is not None and not _recovery_verified:
        recovery = _verify_recovery(recovery)["id"]
        _recovery_verified = True
    PJ = _publish_job()
    active = PJ.active_job()
    job_id = active["id"] if active else None
    job_dir = active["dir"] if active else None
    pinned_mode = pinned is not None or active is not None
    with contextlib.nullcontext() if pinned_mode else clone_lock(top):
        return _publish_body(top, paths, msg, cwd, push_fence=push_fence, recovery=recovery,
                             _recovery_verified=_recovery_verified, pinned=pinned,
                             PJ=PJ, active=active, job_id=job_id, job_dir=job_dir, pinned_mode=pinned_mode)


def _publish_body(top, paths, msg, cwd, *, push_fence, recovery, _recovery_verified, pinned,
                  PJ, active, job_id, job_dir, pinned_mode):
    skips = door_skips()
    pin_id = None
    with clone_lock(top) if pinned_mode else contextlib.nullcontext():
        if paths:
            if not msg or not msg.strip():
                raise Refuse("a message is required (-m or -F)")
            named = rel_paths(top, paths, cwd or top)
            carried = carried_prose_moves(top, named)
            if carried:
                print("carried with the ledger shard (rimflow close moved the prose): %s" % ", ".join(carried))
                named = sorted(set(named) | set(carried))
            with judge_file_publication(named):
                made = commit(top, named, with_maker_trailers(top, with_skip_trailers(
                    top, msg if msg.endswith("\n") else msg + "\n", skips)))
            if not made:
                print("no change in the named paths; pushing any local commits")
            warn_owner_shard(top, named)
        else:
            named, made = [], None
        if skips and not made:
            raise Refuse("%s is set, but this landing makes no commit of its own to carry the reason (no paths named, or "
                         "nothing changed in them): name the paths, so the skip is recorded on the landed commit"
                         % ", ".join(v for v, _ in skips))
        if skips:
            # only this run's commit carries the reason: an earlier local commit would pass the door unrecorded. Read a
            # fresh origin (a stale tracking ref called an already-pushed commit unpublished); unreadable is a refusal.
            # (If the replay drops ours as already upstream, nothing lands under the skip, so no record is owed.)
            _, track, _label = target_ref(top)
            fetched = _fetch(top, check=False).returncode == 0 and ref_exists(top, track)
            if not fetched or not is_ancestor(top, made + "~1", track):
                raise Refuse("%s is set, but %s (%s)"
                             % (", ".join(v for v, _ in skips),
                                "earlier local commits sit under this run's commit and would land past the door with no "
                                "record: publish them first, without the skip" if fetched else
                                "%s could not be fetched, so whether earlier local commits would land past the door with no "
                                "record cannot be told" % track, _undo(top, made, named)))
        asked_commit = (pinned if pinned is not None else
                        made if made else
                        (active.get("asked_commit") if active and active.get("asked_commit")
                         else out(top, "rev-parse", "HEAD")))
        if pinned_mode:
            pin_id = job_id or ("inline-%d-%d" % (time.time_ns(), os.getpid()))
            _pin_ref(top, pin_id, asked_commit)
            if active:
                PJ.record_asked_commit(asked_commit)
    try:
        # A landing conflict leaves the local commit intact, as it does in land(). Check before entering the
        # door's rollback scope or asking for a check slot, including when no whole-tree check is selected.
        checked_head = asked_commit
        landing = landing_rev(top, require_fetch=True, head_rev=asked_commit)
        changed = _changed_since_origin(top, rev=asked_commit)
        forms = {}
        check_state = {}
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import treecheck_slots
        try:
            polish_door_check(top, rev=asked_commit)
            door_checks(top, changed, landing=landing, forms=forms,
                        look=work_on_main_look(top, checked_head, pinned=pinned_mode),
                        recovery=recovery, _recovery_verified=_recovery_verified,
                        head_rev=asked_commit, job_id=job_id, job_dir=job_dir, check_state=check_state)
            open_rec = _door_timing().current()     # the landing's tail, measured from here (door_counts_from_the_publish_start)
            if open_rec is not None and "_t0" in open_rec:
                _door_timing().note(checks_end_s=round(time.monotonic() - open_rec["_t0"], 2))
        except treecheck_slots.LeftTheLine as e:
            return _end_on_main(top, checked_head, e.args[0])
        except Refuse as e:
            _say_forms(forms, {}, None)
            if e.form_only:
                where = "this run's commit %s stays on HEAD" % made[:12] if made else "HEAD stays as it is"
                raise Refuse("%s\n    (a fault of form: %s. Repair what each fix line names, "
                             "then ./publish again with the repaired paths)" % (e, where),
                             reds=e.reds, outputs=e.outputs, form_only=True) from e
            if not made:
                raise
            # RIMMANDRAKE_UNDO_REFUSED_PUBLISH_COMMIT_NEXT_RUN_LANDED_IT: a refused commit left on HEAD was pushed by the next
            # publish ("no change in the named paths; pushing any local commits"), the refused file in it (2026-11-17): undo it,
            # so HEAD, the index and the working tree are as they were before this run
            with clone_lock(top) if pinned_mode else contextlib.nullcontext():
                undone = _undo(top, made, named)
            raise Refuse("%s\n    (%s; fix, then publish again)" % (e, undone),
                         reds=e.reds, outputs=e.outputs) from e
        # No fetch here: land()'s rebase() fetches under the push lock at once (tail_profile REPORT.md 2026-12-16: the
        # fetch just before land() repeated it, 0.9-3.0 s). The check below reads the door's fetch; a commit that reached
        # origin since then is read by land() as "nothing local left to push" and refused the same way after it.
        _, track, label = target_ref(top)
        if pinned_mode:
            head = asked_commit
        else:
            head = out(top, "rev-parse", "HEAD")
            if head != checked_head:
                raise Refuse("HEAD moved from %s to %s while the door checks ran (another writer in this clone?). "
                             "Not landing %s: it did not pass the door. Re-run ./publish."
                             % (checked_head[:12], head[:12], head[:12]))
        if label == BRANCH and is_ancestor(top, head, track) and not made:
            raise Refuse("nothing to publish: HEAD is already on origin/main")
        base = run(top, "merge-base", head, track, check=False).stdout.strip() if ref_exists(top, track) else ""
        repair_results = {}
        options = {"push_fence": push_fence} if push_fence else {}
        if recovery:
            options["priority"] = True
        land_params = inspect.signature(land).parameters
        if pinned_mode and "pinned" in land_params:
            options["pinned"] = asked_commit
        if check_state.get("up") and "recheck" in land_params:
            options["recheck"] = _recheck_on_origin_move(top, check_state, forms)
        if any(os.path.basename(test) in MECHANICAL for test in forms):
            checked_tree = out(top, "rev-parse", (check_state.get("rev") or landing[0]) + "^{tree}")

            def prepare(candidate):
                if out(top, "rev-parse", candidate + "^{tree}") != checked_tree:
                    forms.clear()
                    door_checks(top, changed, landing=(candidate, "new replay"), forms=forms,
                                recovery=recovery, _recovery_verified=_recovery_verified, head_rev=asked_commit)
                if not any(os.path.basename(test) in MECHANICAL for test in forms):
                    return candidate
                fixed, repaired = _repair_forms(top, changed, candidate, forms)
                repair_results[fixed] = repaired
                return fixed

            options["prepare"] = prepare
        sha = None
        try:
            sha = land(top, **options)
        except Refuse as e:
            if e.form_only and "a fault of form:" not in str(e):
                head_now = out(top, "rev-parse", "HEAD")
                raise Refuse("%s\n    (a fault of form: this run's commit %s stays on HEAD. Repair what each fix line names, "
                             "then ./publish again with the repaired paths)" % (e, head_now[:12]),
                             reds=e.reds, outputs=e.outputs, form_only=True) from e
            raise
        finally:
            _say_forms(forms, repair_results.get(sha, {}), sha)
        if label == BRANCH and not made and not getattr(sha, "pushed", True):
            raise Refuse("nothing to publish: HEAD is already on origin/main")
        carrier = _carrier(top, made, base, sha, named) if made and base else ""
        if carrier is None:
            # 2026-12-02: another writer switched this clone's branch while the checks waited; land() pushed nothing of
            # this run and the line said PUBLISHED with origin's sha
            raise Refuse("this run's commit %s is not in what landed (%s..%s): HEAD moved during this publish (another "
                         "writer in this clone?). Nothing of it reached origin. It is still in this clone: check out your "
                         "branch, `git cherry-pick %s` if it is gone from it, and run ./publish again."
                         % (made[:12], base[:12], str(sha)[:12], made[:12]))
        PROSE_RANGE[:] = [base, head, sha] if base else []
        if not getattr(sha, "pushed", True):           # a stand-in land() of a selftest returns a plain sha
            # origin held the run's commit already, so `sha` is origin's tip, maybe another writer's later commit: the line
            # names the run's own landed commit (RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP)
            sha = carrier or sha
        sha = str(sha)
        print("PUBLISHED %s%s" % (sha, "" if label == BRANCH else "  (on %s)" % label))
        return sha
    finally:
        if pin_id:
            _unpin_ref(top, pin_id)


class OnMain(collections.namedtuple("OnMain", "sha label why")):
    """The answer of work_on_main_look: this publish's work is on origin/main at `sha`."""
    def __str__(self):
        return "this publish's work is already on %s at %s (%s)" % (self.label, self.sha[:12], self.why)


def work_on_main_look(top, head, *, pinned=False):
    """-> a callable that fetches origin and answers OnMain when every path that `head`'s own commits change holds the
    same content at origin/main (landed_content.on_main: content, not `git cherry`), else None. A fetch or a read that
    fails answers None: could not look keeps the publish in the line. Only on the branch (a submit ref is not main)."""
    def look():
        if not pinned and out(top, "rev-parse", "HEAD") != head:
            return None                                   # HEAD moved: _publish refuses that after the door
        _, track, label = target_ref(top)
        if label != BRANCH or _fetch(top, check=False).returncode or not ref_exists(top, track):
            return None
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import landed_content
        verdict, sha, why = landed_content.on_main(top, head, track)
        return OnMain(sha, "%s/%s" % (REMOTE, BRANCH), why) if verdict is True else None
    return look


def _end_on_main(top, head, found):
    """The clean end of a publish whose work is already on origin/main (found: OnMain): no check ran, its place in the
    line is free. The branch moves to origin's tip as a landing moves it (seat_sync.reset_merging; the dirty files are
    carried); a branch that cannot move is said, and loses nothing: its paths already hold origin's content."""
    print("door: %s; no further door check runs, and this publish's place in the line is free" % str(found))
    DT = _door_timing()
    DT.note(on_main=found.sha)
    _, track, _label = target_ref(top)
    up = out(top, "rev-parse", track)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    try:
        note = _move_branch(top, head, up,
                            moved_msg="HEAD moved from %s while this publish waited" % head[:12])
        if note:
            print("moved the branch: %s" % note)
    except (Refuse, seat_sync.Refused, seat_sync.DirtyConflict) as e:
        print("the branch was not moved to %s (%s); nothing is lost: the work is on %s, and ./sync levels this clone"
              % (up[:12], e, found.label))
    # found.sha is the newest commit to its paths, which may be a later writer's: name the commit that carried the work
    base = run(top, "merge-base", head, up, check=False).stdout.strip()
    sha = (_carrier(top, head, base, up) if base else None) or found.sha
    print("PUBLISHED %s  (work already on %s)" % (sha, found.label))
    return sha


def _carrier(top, made, base, sha, named=()):
    """-> the landed commit that carries `made`, "" when `made` is proven landed and no one commit can be named, or None
    when it is not in base..sha. The commit is the one in base..sha with `made`'s whole message and author (land() and a
    batch landing in another clone replay a commit with both, so its sha may change and they do not), the newest when
    several match; a DLL-only replay's rebuild commit; or the upstream twin that replay() dropped it for. "" covers
    `made` dropped for the same blobs or for union-shard lines all present at `sha`. A later writer's commit is never
    named (RIMMANDRAKE_PRINT_PUBLISHED_SHA_OF_RUN_NOT_LATER_TIP: ./publish printed origin's later ledger close)."""
    if not sha:
        return None
    if made == sha or is_ancestor(top, made, sha):
        return made
    who = "%an%x00%ae%x00%ad%x00"
    want = out(top, "log", "-1", "--format=" + who + "%B", made).strip()
    have = [c.strip("\n").split("\0", 1) for c in run(
        top, "log", "--format=%H%x00" + who + "%B%x1e", "%s..%s" % (base, sha), check=False).stdout.split("\x1e")]
    have = [(h, m.strip()) for h, m in (c for c in have if len(c) == 2)]
    body = want.split("\0")[-1]
    for exact in (True, False):                      # a replay that kept no author still carries the message
        hit = next((h for h, m in have if (m == want if exact else m.split("\0")[-1] == body)), None)
        if hit:
            return hit
    if named and all(is_dll_pair_path(p) for p in named):
        hit = next((h for h, m in have if m.split("\0")[-1].lstrip().startswith("Rebuild ")
                    and "from committed source at landing" in m), None)
        if hit:
            return hit
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import seat_sync
    sg = seat_sync.Git(top)
    try:
        twin = seat_sync.landed_twin(sg, sha, made, base)
        if twin is not None:
            return twin
    except seat_sync.Refused:
        pass
    unions = set(seat_sync.union_paths(sg, named)) if named else set()

    def blob_id(rev, path):
        return run(top, "rev-parse", "-q", "--verify", "%s:%s" % (rev, path), check=False).stdout.strip()

    def path_landed(p):
        if blob_id(sha, p) == blob_id(made, p):
            return True
        if p in unions:
            ours, was, theirs = _blob(top, made, p), _blob(top, made + "^", p) or b"", _blob(top, sha, p)
            if ours is not None and theirs is not None and _owed_lines(ours, was, theirs) == b"":
                return True
        return False
    return "" if named and all(path_landed(p) for p in named) else None


def build_parser():
    """The parser of main(), apart so that brief_commands.py fills a run's command lines from it."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0],
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*")
    ap.add_argument("-m", "--message", action="append",
                    help="the commit message; each further -m is one more paragraph, as in git commit")
    ap.add_argument("--resolve-replay", metavar="MANIFEST",
                    help="use exact observed origin/committed HEAD blobs for declared replay conflicts")
    ap.add_argument("--restore-ejected", metavar="REVERT_SHA",
                    help="restore one recorded owned automatic ejection with a repair and rerun its ejecting checks")
    ap.add_argument("--ledger", action="store_true", help="land only the named ledger shards' new lines")
    ap.add_argument("-F", "--file", help="read the message from a file ('-' = stdin)")
    ap.add_argument("--recovery", metavar="INCIDENT",
                    help="use the reserved recovery slot, tree, check slots and push priority for an open publish incident")
    return ap


def main(argv=None):
    global _RESTORE_EJECTED, _REPLAY_RESOLUTION
    a = build_parser().parse_args(argv)
    _RESTORE_EJECTED = a.restore_ejected
    _REPLAY_RESOLUTION = a.resolve_replay
    # Progress goes to stdout and REFUSED to stderr. Under a pipe stdout is block-buffered, so `2>&1 | tail` printed the
    # progress AFTER the refusal and hid it (RIMMANDRAKE_FLUSH_PUBLISH_OUTPUT_SO_TAIL_SHOWS_REFUSAL): line-buffer it.
    sys.stdout.reconfigure(line_buffering=True)
    install_term_handlers()
    msg = "\n\n".join(a.message) if a.message else None
    if a.file:
        msg = sys.stdin.read() if a.file == "-" else open(a.file).read()
    try:
        judge_room(os.getcwd())
        sha = publish(toplevel(), a.paths, msg, os.getcwd(), ledger=a.ledger, recovery=a.recovery)
        if sha:
            print("close with: rimflow close <ID> --sha %s" % sha[:12])
            prose_after(toplevel())
            direct_after(toplevel())
            truestore_after(toplevel())
        return 0
    except _publish_job().JobReplaced as e:
        print(str(e), flush=True)
        return _publish_job().REPLACED_EXIT
    except IndexLockHeld as e:
        print("REFUSED (index lock held): %s" % e, file=sys.stderr)
        return LOCK_HELD_EXIT
    except Refuse as e:
        print("REFUSED: %s" % e, file=sys.stderr)
        return 2


if __name__ == "__main__":
    # the work runs in a worker that outlives this command (publish_job.py; page
    # design/specs/2026-11-29-publish-outlives-its-caller/boundary.md); PUBLISH_INLINE=1 runs it here
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import publish_job
    sys.exit(publish_job.entry(sys.argv[1:], main))
