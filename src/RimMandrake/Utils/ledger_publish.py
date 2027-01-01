#!/usr/bin/env python3
"""ledger_publish.py - a program writes ledger lines as seat RUNNER and publishes the shard from the dispatch clone.

    rimflow(*args)                    one `rimflow` command as RUNNER; the filing gate records the calling program's name
    publish(n, shard_rel, message)    commit the shard alone, replay it onto origin/main, lint it, push it
    unpublished(shard_rel)            True when an earlier pass left lines uncommitted or commits not pushed

Callers: ops_watch.real_filer (alarms), deadman_check.live_filer (the live sweep), account_plan.flush_ledger,
account_end.ledger_events and rimflow/dispatcher.py (its DISPATCHER shard). A caller first takes <testq queue>/ingest.lock
(two programs that append and publish in one clone at once refuse each other's replay). A publish that stops keeps its
commit in the clone; the next publish sends it. The code came out of the retired Guardian test lane (testq/ingest.py, tag
`old-pipeline`)."""
import contextlib
import fcntl
import hashlib
import os
import re
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "rimflow"))
import own_cgroup  # noqa: E402  a ledger write outside a timed caller's memory limit

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
CLI = os.path.join(REPO, "src", "RimMandrake", "rimflow", "cli.py")
SHARD_REL = os.path.join("infrastructure", "state", "ledger", "events", "RUNNER.jsonl")


def filing_program(depth=2):
    """-> "<module>.<function>" of the program that called rimflow (past any wrapper named rimflow): its name for
    filing_gate.py, which lets a named program file work and records the name."""
    f = sys._getframe(depth)
    while f is not None and f.f_code.co_name == "rimflow":
        f = f.f_back
    return "ledger_publish.rimflow" if f is None else \
        "%s.%s" % (os.path.splitext(os.path.basename(f.f_code.co_filename))[0], f.f_code.co_name)


def rimflow(*args):
    # every caller is a program (the seat is RUNNER): it names itself in the env of its own cli call, never in a shell's
    env = dict(os.environ, RIMFLOW_SEAT="RUNNER", CLAUDE_PROJECT_DIR=REPO, RM_FILING_PROGRAM=filing_program())
    clean = [str(a).replace("\x00", "") for a in args]
    r = own_cgroup.run([sys.executable, CLI] + clean, env=env, capture_output=True, text=True, timeout=300)  # budget: class=rimflow
    return r.returncode, (r.stdout + r.stderr).strip()


_HELD = []      # non-empty while this process holds the clone lock


def repo_lock_path():
    # /tmp, not TMPDIR: each run has a TMPDIR of its own, and a lock there would hold no other caller out
    return os.path.join("/tmp" if os.path.isdir("/tmp") else tempfile.gettempdir(), "testq-repo-%s.lock" % hashlib.sha1(
        os.path.realpath(REPO).encode("utf-8")).hexdigest()[:12])


@contextlib.contextmanager
def repo_lock(wait_s=0):
    """One lock per clone, across every caller: the ingest.lock of one queue folder does not stop a caller with another
    or the Dispatcher's publisher from rebasing/aborting while this one has appended uncommitted RUNNER lines
    (review r8). Yields True when held (re-entrant within the process), False when still busy after wait_s."""
    if _HELD:
        yield True
        return
    with open(repo_lock_path(), "w") as fh:
        end = time.time() + wait_s
        while True:
            try:
                fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.time() >= end:
                    yield False
                    return
                time.sleep(1)
        _HELD.append(1)
        try:
            yield True
        finally:
            _HELD.pop()


def publish(n, shard_rel=SHARD_REL, message=None):
    """_publish under the clone lock (waits up to 120 s), after clearing a leftover rebase / stale index.lock
    (clear_leftovers); what it did leads the result."""
    with repo_lock(120) as got:
        if not got:
            return "publish stopped: another publish holds this clone (retried next time)"
        return _publish_locked(n, shard_rel, message)


def _publish_locked(n, shard_rel=SHARD_REL, message=None):
    def git(*a):
        return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True, timeout=300)
    pre = clear_leftovers(git)
    if pre and pre.startswith("publish stopped"):
        return pre
    out = _publish(n, shard_rel, message)
    return "%s; %s" % (pre, out) if pre else out


def _publish(n, shard_rel=SHARD_REL, message=None):
    """Commit `shard_rel` alone, replay onto origin/main (dirty files carried), lint, push. Also the RimFlow v3
    Dispatcher's publisher for its DISPATCHER shard (rimflow/dispatcher.py passes its own shard and message)."""
    def git(*a):
        return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True, timeout=300)

    def git_index(*a):
        # repo_lock serializes publishers only: a `git status` index refresh or a pull in this
        # clone holds index.lock for a second, and an add then failed (RIMMANDRAKE_RETRY_STEWARD_LAUNCH_GIT_LOCK_
        # COUNTED_AS_SPENT, 2026-11-15 08:00 PST). Wait it out, a bounded number of times.
        for i in range(INDEX_LOCK_TRIES):
            r = git(*a)
            if r.returncode == 0 or "index.lock" not in (r.stderr or "") or i == INDEX_LOCK_TRIES - 1:
                return r
            time.sleep(INDEX_LOCK_WAIT_S)
    paths = [shard_rel]
    a = git_index("add", "--", *paths)
    if a.returncode != 0:
        return "add failed (the lines stay in the working tree; the next publish retries): " + a.stderr.strip()
    if git("diff", "--cached", "--quiet", "--", *paths).returncode != 0:
        c = git_index("commit", "-q", "-m", message or "ledger: RUNNER, %d line(s)" % n, "--", *paths)
        if c.returncode != 0:
            return "commit failed: " + c.stderr.strip()
    p, note = None, ""
    for _ in range(3):
        # Never `pull --rebase`: it reads FETCH_HEAD, where a peer's fetch in this clone leaves a second line, and then
        # refuses with "Cannot rebase onto multiple branches" (8 stopped publishes by 2026-11-01). origin/main is one ref.
        r = git("fetch", "-q", "origin", "main")
        if r.returncode != 0:
            return "publish stopped: fetch failed, the commit stays local (the next publish retries): " + \
                (r.stderr or r.stdout).strip()
        # Never `git rebase` either: it refuses on ANY unstaged file, and this clone has several writers, each with a
        # live append in its own shard, so they blocked each other's publish and the clone sat ahead 7 / behind 49 for
        # 40 min (RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE, 2026-11-15). publish.py's replay is
        # the seats' own landing path: plumbing (no worktree), then a reset that carries dirty files and unions shards.
        head, why, stranded = replay_onto_origin()
        if why:
            return "publish stopped: the replay onto origin/main refused, the commit stays local (the next publish " \
                "retries): " + why
        if stranded:
            note = "this clone's branch did not move (a dirty file overlaps origin's change): %s; " % stranded
        if git("merge-base", "--is-ancestor", head, "origin/main").returncode == 0:
            # nothing of this clone's left to push: linting it against origin would only read origin's newer lines as
            # removed (RIMMANDRAKE_UNSTICK_DISPATCH_CLONE_PUBLISH_LINT_REFUSES_HEAD: refused forever over d9d006f762)
            # ("; pushed": every caller reads that suffix as success, and all of this clone's work is on origin)
            return note + "nothing left to push, all of it is on origin/main; pushed"
        # the lint's base is the commit the head was replayed onto, never the moving origin/main ref: another writer
        # of this clone fetches between the replay and the lint, and a peer's newer line then reads as removed
        # (NOT_APPEND; Archmagi 2026-12-10 12:18-12:49 PM PST, every Maturation sync refused). A moved origin only
        # makes the push below fail non-fast-forward, and the loop replays again.
        mb = git("merge-base", head, "origin/main")
        bad = lint_refusal(head, base=mb.stdout.strip() if mb.returncode == 0 and mb.stdout.strip() else "origin/main")
        if bad:
            return "publish stopped: ledger_lint refuses HEAD, the commit stays local (the next publish retries): " + bad
        p = git("push", "-q", "origin", "%s:refs/heads/main" % head)
        if p.returncode == 0:
            git("fetch", "-q", "origin", "main")
            return note + "pushed"
    return "push failed (the commit stays local; the next publish retries): " + p.stderr.strip()


def load_publish_tool():
    """publish.py loaded by path (this package has its own `publish`), registered in sys.modules under its name:
    publish.replay() passes sys.modules[__name__] to its helpers, and an unregistered load raised KeyError there."""
    import importlib.util
    spec = importlib.util.spec_from_file_location("rm_publish_tool", os.path.join(HERE, "publish.py"))
    pub = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = pub
    spec.loader.exec_module(pub)
    return pub


def replay_onto_origin():
    """publish.py's rebase() on REPO -> (sha to push, None, None) once the branch sits on origin/main with the dirty
    files carried; (replayed tip, None, why) when the replay is good but a dirty file overlaps origin's change, so
    only the branch waits (publish.Stranded: the work still lands); (None, why, None) when it refuses. Loaded by
    path: this module has its own `publish`. Its prints are kept out of the caller's log line."""
    import contextlib as _cl
    import io
    pub = load_publish_tool()
    said = io.StringIO()
    try:
        with _cl.redirect_stdout(said):
            rebuilt = pub.rebase(REPO)
    except pub.Stranded as s:
        return s.tip, None, str(s).splitlines()[0]
    except pub.Refuse as e:
        return None, str(e), None
    except (subprocess.SubprocessError, OSError) as e:          # commit-tree's check=True, a git timeout
        return None, ("replay failed: %s %s" % (e, (getattr(e, "stderr", "") or "").strip())), None
    if rebuilt:                                       # a committed DLL conflicted: only ./publish rebuilds those
        return None, "a committed DLL conflicted (%s); land it with ./publish" % ", ".join(sorted(rebuilt)), None
    return subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True,
                          timeout=60).stdout.strip(), None, None


# budget: danger=a live git's index.lock is removed, or a dead one stops every publish; ends no work: a lock this old with no
# budget: live git process is removed
STALE_LOCK_S = 300
INDEX_LOCK_TRIES, INDEX_LOCK_WAIT_S = 6, 2     # an add/commit waits up to ~10 s on another git's index.lock
# budget: danger=a fresh index.lock of a live git stops the publish; ends no work: a short wait for the lock; then the publish
# budget: says why it stopped
FRESH_LOCK_WAIT_S = 10      # clear_leftovers waits as long for a fresh index.lock to go before it stops the publish


def git_targets_repo(argv, env, cwd, root):
    """True when a git command line (argv list of str, env dict, its cwd or None) works on the clone at `root`: its cwd,
    a -C, --git-dir/--work-tree (either spelling) or GIT_DIR/GIT_WORK_TREE resolve to root or inside it. A git run from
    elsewhere with --git-dir still holds this clone's index.lock, so the cwd alone cannot tell."""
    def inside(path, base):
        path = os.path.realpath(os.path.join(base or "/", path))
        return path == root or path.startswith(root + os.sep)
    cands, here = [], cwd
    if cwd:
        cands.append(cwd)
    args, k = argv[1:], 0
    while k < len(args):
        a = args[k]
        if a == "-C" and k + 1 < len(args):
            here = os.path.join(here or "/", args[k + 1])
            cands.append(here)
            k += 1
        elif a in ("--git-dir", "--work-tree") and k + 1 < len(args):
            cands.append(os.path.join(here or "/", args[k + 1]))   # relative to the -C in force at this point
            k += 1
        elif a.startswith(("--git-dir=", "--work-tree=")):
            cands.append(os.path.join(here or "/", a.split("=", 1)[1]))
        elif a in ("-c", "--namespace", "--super-prefix", "--config-env") and k + 1 < len(args):
            k += 1                                 # a global option taking a separate value: not the subcommand
        elif not a.startswith("-"):
            break                                  # the subcommand: global options end here
        k += 1
    for key in ("GIT_DIR", "GIT_WORK_TREE"):
        if env.get(key):
            cands.append(os.path.join(cwd or "/", env[key]))   # env paths are relative to the cwd, not to -C
    return any(inside(c, None) for c in cands)


def git_procs_in_repo():
    """pids of live git processes working on REPO (a /proc scan: cwd, -C, --git-dir/--work-tree, GIT_DIR; the lock
    holder is one of these)."""
    found = []
    try:
        pids = [p for p in os.listdir("/proc") if p.isdigit()]
    except OSError:
        return found
    root = os.path.realpath(REPO)
    for pid in pids:
        try:
            with open("/proc/%s/cmdline" % pid, "rb") as f:
                argv = [x.decode("utf-8", "replace") for x in f.read().split(b"\0") if x]
            if not argv or os.path.basename(argv[0]) != "git" or int(pid) == os.getpid():
                continue
        except (OSError, ValueError):
            continue
        try:
            cwd = os.path.realpath(os.readlink("/proc/%s/cwd" % pid))
        except OSError:
            cwd = None
        try:
            with open("/proc/%s/environ" % pid, "rb") as f:
                env = dict(x.decode("utf-8", "replace").split("=", 1) for x in f.read().split(b"\0") if b"=" in x)
        except OSError:
            env = {}
        if git_targets_repo(argv, env, cwd, root):
            found.append(int(pid))
    return found


def clear_leftovers(git, now=None, procs=git_procs_in_repo):
    """Before publish touches the index: (1) a rebase a killed publish left half done is aborted, or the next commit
    lands on a detached HEAD that `rebase --abort` then drops (review S, F2); (2) a stale .git/index.lock (older than
    STALE_LOCK_S, no live git process in the clone) is removed, one still held by a git process stops the publish
    (review S, F3). -> None, or a message: "publish stopped: ..." stops, anything else is a log of what was done
    (callers prefix it to their result)."""
    gd = git("rev-parse", "--git-dir").stdout.strip()
    gd = gd if os.path.isabs(gd) else os.path.join(REPO, gd)
    notes = []
    lock = os.path.join(gd, "index.lock")
    if os.path.exists(lock) and now is None:       # an injected now is a simulated clock: no real wait
        # an unlocked reader (`git status` refreshing the index, a pull) holds it for under a
        # second: wait it out as the add does, or the publish stops on it (RIMMANDRAKE_RETRY_JUDGE_LAUNCH_GIT_LOCK_SPENT_
        # THE_CYCLE, measured 2026-11-15)
        t0 = time.time()
        while os.path.exists(lock) and time.time() - t0 < FRESH_LOCK_WAIT_S:
            try:
                if time.time() - os.path.getmtime(lock) >= STALE_LOCK_S:
                    break
            except OSError:
                break
            time.sleep(0.25)
        if not os.path.exists(lock):
            notes.append("waited %.1f s for another git's index.lock" % (time.time() - t0))
    if os.path.exists(lock):
        try:
            original = os.stat(lock)
            age = (now if now is not None else time.time()) - original.st_mtime
        except OSError:
            age = 0
        if age >= STALE_LOCK_S:
            live = procs()
            if live:
                return "publish stopped: index.lock is %d s old and git process(es) %s hold the clone" % (age, live)
            try:
                current = os.stat(lock)
                if (not os.path.samestat(original, current)
                        or original.st_mtime_ns != current.st_mtime_ns
                        or original.st_ctime_ns != current.st_ctime_ns):
                    return "publish stopped: index.lock changed while checking it"
                os.remove(lock)
                notes.append("removed stale index.lock (%d s old, no live git process)" % age)
            except OSError as e:
                return "publish stopped: stale index.lock (%d s old) could not be removed: %s" % (age, e)
        else:
            return "publish stopped: index.lock present (%d s old, under %d s: another git may be running)" % (
                age, STALE_LOCK_S)
    if any(os.path.isdir(os.path.join(gd, d)) for d in ("rebase-merge", "rebase-apply")):
        r = git("rebase", "--abort")
        notes.append("aborted a leftover rebase (exit %d)" % r.returncode)
        if r.returncode != 0:
            return "publish stopped: leftover rebase could not be aborted: " + (r.stderr or r.stdout).strip()
    return "; ".join(notes) or None


def lint_refusal(rev="HEAD", base="origin/main"):
    """ledger_lint on `rev` (HEAD, or the replayed tip when the branch could not move) vs `base` (origin/main, or the
    commit _publish replayed onto), as the pre-push hook runs it (the dispatch clone has no hooks:
    TESTQ_DISPATCH_PUSH_ENFORCE_LINT) -> None when clean, else why not to push. A lint that cannot run or crashes
    refuses too: this pusher is unattended, so it never pushes unlinted."""
    script = os.path.join(REPO, "src", "RimMandrake", "Utils", "ledger_lint.py")
    if not os.path.isfile(script):                   # a sparse clone without it: lint with this checkout's copy
        script = os.path.join(HERE, "ledger_lint.py")
    try:
        # own_cgroup.run: the lint reads the ledger at a rev (333-382 MB on Archmagi, 2026-12-05), outside a timed
        # caller's memory limit (the Maturation tick's 1G)
        r = own_cgroup.run([sys.executable, script, "--rev", rev, "--root", REPO, "--base", base],
                           # budget: danger=a hung ledger_lint holds the ingest lock; never reached in the 14 days to
                           # budget: 2026-11-24; no record of its run
                           capture_output=True, text=True, timeout=120)
    except (OSError, subprocess.SubprocessError) as e:
        return "ledger_lint could not run: %s" % e
    out = (r.stdout or "") + (r.stderr or "")
    finished = re.search(r"^ledger_lint: \d+ findings? over ", out, re.M)
    if r.returncode == 0 and finished:
        return None
    lines = [ln.strip() for ln in out.splitlines() if ln.strip() and not ln.startswith("note:")]
    # each of the last lines keeps its HEAD (the code and the path): one long ledger line must not push them all out
    return ("exit %d: " % r.returncode) + " | ".join(ln[:160] for ln in lines[-4:])   # cut-ok: a refusal line


def unpublished(shard_rel=SHARD_REL):
    """True when an earlier pass left work behind: lines not committed (a publish that died or failed before its commit)
    or commits not pushed."""
    def git(*a):
        return subprocess.run(["git", "-C", REPO] + list(a), capture_output=True, text=True, timeout=60).stdout.strip()
    return bool(git("status", "--porcelain", "--", shard_rel)) \
        or git("rev-list", "--count", "origin/main..HEAD") not in ("", "0")
