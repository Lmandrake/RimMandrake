#!/usr/bin/env python3
"""landed_content.py - is a clone's work already on origin/main, judged by the content of the paths it changes?

    on_main(work, head="HEAD", main="origin/main", main_repo=None) -> (verdict, sha, why)
        verdict True: every path that `head`'s own commits change (merge-base(head, main)..head) holds at `main` the mode
                      and bytes it holds at `head` (a path that both lack counts as held), or, for an append-only union
                      shard (.gitattributes merge=union), every line `head` added is in `main`'s copy. Landing `head`
                      would change nothing: its work is on main. sha: the newest commit on `main` that touches one of
                      those paths (or `main` itself when none can be named).
        verdict False: a named path differs; why names it.
        verdict None: could not look (a git call failed or timed out); why names the cause. Never "on main".

`git cherry` is not the judge: it hashes a patch with its context, so a commit that landed through another clone beside
an unrelated change reads as not landed (2026-12-03, SteveDesktop: three publishes held the only check slot for over 60
min each with their work already on origin/main). main_repo: the repo that holds `main` when it is not `work` (the
publish watchdog reads a waiter's clone and its own fetched clone); blob ids are content hashes, so the two compare.

Page: design/specs/2026-11-24-treecheck-slots/boundary.md (a-waiting-publish-whose-work-is-on-main-ends-clean) and
design/specs/2026-12-03-publish-watchdog/boundary.md. Item RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN.
"""
import collections
import os
import subprocess

# budget: danger=a hung git call holds a waiting publish's look, or the watchdog's tick, with no end; evidence=none measured
# budget: of a hang; longest=3.8s (time_budget's call record: 225 git calls at load 20 to 52, a path log 3.8 s, a fetch 3.7 s)
GIT_TIMEOUT_S = 120
CHUNK = 400         # paths per git call: keeps one argv far under the kernel's limit


class Unseen(Exception):
    """A git call that failed or did not end: could not look."""


def _run(repo, *args):
    """-> the CompletedProcess of one git call; a call that cannot start or does not end raises Unseen."""
    try:
        return subprocess.run(["git", *args], cwd=repo, capture_output=True, timeout=GIT_TIMEOUT_S,
                              stdin=subprocess.DEVNULL, env=dict(os.environ, GIT_LITERAL_PATHSPECS="1"))
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unseen("git %s in %s: %s" % (" ".join(args[:2]), repo, e)) from e


def _git(repo, *args, data=False):
    r = _run(repo, *args)
    if r.returncode:
        raise Unseen("git %s in %s exited %d: %s" % (" ".join(args[:2]), repo, r.returncode,
                                                     r.stderr.decode(errors="replace").strip()[:200]))  # cut-ok: a reason line
    return r.stdout if data else r.stdout.decode(errors="surrogateescape")


def _entries(repo, rev, paths):
    """-> {path: (mode, oid)} for each of `paths` that `rev` holds (a path it lacks is absent)."""
    got = {}
    for i in range(0, len(paths), CHUNK):
        for rec in _git(repo, "ls-tree", "-r", "-z", rev, "--", *paths[i:i + CHUNK]).split("\0"):
            if "\t" in rec:
                meta, path = rec.split("\t", 1)
                mode, _kind, oid = meta.split()
                got[path] = (mode, oid)
    return got


def _blob(repo, oid):
    return _git(repo, "cat-file", "blob", oid, data=True)


def appended_lines_held(ours, base, theirs):
    """True when every line `ours` adds over `base` is in `theirs` (publish._owed_lines read as a yes or no). A torn last
    line (no newline) cannot be told: False."""
    if (ours and not ours.endswith(b"\n")) or (theirs and not theirs.endswith(b"\n")):
        return False
    held = collections.Counter(base.splitlines(True))
    up = set(theirs.splitlines(True))
    for ln in ours.splitlines(True):
        if held[ln]:
            held[ln] -= 1
        elif ln not in up:
            return False
    return True


def on_main(work, head="HEAD", main="origin/main", main_repo=None):
    main_repo = main_repo or work
    try:
        head_sha = _git(work, "rev-parse", "--verify", head + "^{commit}").strip()
        main_sha = _git(main_repo, "rev-parse", "--verify", main + "^{commit}").strip()
        if main_repo == work and _run(work, "merge-base", "--is-ancestor", head_sha, main_sha).returncode == 0:
            return True, head_sha, "%s is an ancestor of %s" % (head_sha[:12], main)
        # the base is read in the work clone, against its own copy of `main` (possibly older): the diff then names more
        # paths, never fewer, so the verdict can only grow stricter
        base = _git(work, "merge-base", head_sha, main if main_repo == work else _work_main(work, main)).strip()
        changed = [p for p in _git(work, "diff", "--name-only", "--no-renames", "-z", base, head_sha).split("\0") if p]
        if not changed:
            return True, main_sha, "%s changes no path over its base %s" % (head_sha[:12], base[:12])
        ours, theirs = _entries(work, head_sha, changed), _entries(main_repo, main_sha, changed)
        union = _union_paths(work, changed)
        for p in changed:
            a, b = ours.get(p), theirs.get(p)
            if a == b:
                continue
            if p in union and a and b and a[0] == b[0]:
                was = _entries(work, base, [p]).get(p)
                if appended_lines_held(_blob(work, a[1]), _blob(work, was[1]) if was else b"",
                                       _blob(main_repo, b[1])):
                    continue
            return False, None, "%s differs at %s (%s here, %s there)" % (
                p, main, "absent" if a is None else a[1][:12], "absent" if b is None else b[1][:12])
        newest = _git(main_repo, "log", "-1", "--format=%H", main_sha, "--", *changed[:CHUNK]).strip() or main_sha
        return True, newest, "each of the %d path(s) that %s changes holds the same content at %s" % (
            len(changed), head_sha[:12], main)
    except Unseen as e:
        return None, None, "could not look: %s" % e


def _work_main(work, main):
    """The work clone's own ref for `main` when it has one, else `main` itself (resolved there or failing as unseen)."""
    for ref in (main, "refs/remotes/" + main):
        r = _run(work, "rev-parse", "--verify", "-q", ref + "^{commit}")
        if r.returncode == 0:
            return r.stdout.decode().strip()
    raise Unseen("%s has no %s to read a base against" % (work, main))


def _union_paths(repo, paths):
    """The paths .gitattributes marks merge=union (the append-only ledger shards)."""
    env = dict(os.environ, GIT_LITERAL_PATHSPECS="1")
    try:
        r = subprocess.run(["git", "check-attr", "-z", "--stdin", "merge"], cwd=repo, input="\0".join(paths) + "\0",
                           capture_output=True, text=True, env=env, timeout=GIT_TIMEOUT_S)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Unseen("git check-attr in %s: %s" % (repo, e)) from e
    f = r.stdout.split("\0")
    return {f[i] for i in range(0, len(f) - 2, 3) if f[i + 2] == "union"}
