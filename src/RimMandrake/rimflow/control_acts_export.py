#!/usr/bin/env python3
"""control_acts_export.py — copy the control store's acts to git, so the record outlives this machine.

Item RIMMANDRAKE_EXPORT_CONTROL_ACTS_BELT_SPLIT_FROM_SLICE_FOUR; page design/specs/2026-11-19-control-acts-export/boundary.md
(every promise named there has a test of its name in selftest_control_acts_export.py). Run by
rm-control-acts-export.timer from the dispatch clone.

    control_acts_export.py              export every act and push it to origin/main as infrastructure/state/control/acts.jsonl,
                                        with the whole copy of the store at the same revision beside it
                                        (infrastructure/state/control/snapshot.json, read by control_copy.py)
    control_acts_export.py --dry        say what a run would do; push nothing, write no reading

The commit is built by plumbing in a temporary index seeded from origin/main: this clone's working tree, index and
HEAD are never touched. A run that pushed or found nothing to push rewrites the reading; any other run leaves it to
age, which is how rm-deadman sees a dead belt.

Exit: 0 PUBLISHED <sha> or unchanged · 2 REFUSED (the export lacks a line the published file holds) · 3 COULD NOT
LOOK (the store is missing or corrupt) · 4 FAILED (git or the push; cause named).
"""
import argparse
import json
import os
import sqlite3
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, HERE) if HERE not in sys.path else None
import control as C  # noqa: E402

PATH = "infrastructure/state/control/acts.jsonl"
SNAPSHOT = "infrastructure/state/control/snapshot.json"
TRIES = 5
# budget: danger=an act lands between the copy's read and the acts' read on every try, so no pair is at one revision;
# budget: ends no work: the run exits 3 and the next timer run reads again (acts come seconds apart at most)
READ_TRIES = 5
OK, REFUSED, BLIND, FAILED = 0, 2, 3, 4
REJECT_WORDS = ("rejected", "non-fast-forward", "fetch first")
# a peer's fetch in the same clone won the ref update (rm-control-acts-export exit 4, three times on 2026-11-26)
FETCH_RACE_WORDS = ("incorrect old value provided", "cannot lock ref")
FETCH_TRIES = 3     # as land.sh: three losses in a row are a real fetch fault


class GitFailed(Exception):
    pass


def default_reading():
    sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "Utils"))
    import rmpaths
    return rmpaths.rm_str("control", "acts_export.json")


def _git(repo, *args, env=None, inp=None):
    try:
        r = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, input=inp, timeout=120,
                           env=dict(os.environ, **(env or {})))
    except subprocess.TimeoutExpired as e:
        raise GitFailed("git %s timed out after %s seconds" % (args[0], e.timeout)) from e
    if r.returncode:
        raise GitFailed("git %s exited %d: %s" % (args[0], r.returncode, (r.stderr or r.stdout).strip()[-300:]))  # cut-ok: exception message
    return r.stdout


def _fetch(repo, remote, branch, pause=1.0):
    """git fetch, tried again when a peer's fetch in the same clone won the ref update (fetch-race-retries). Any other
    fetch error raises at once."""
    for n in range(1, FETCH_TRIES + 1):
        try:
            return _git(repo, "fetch", "-q", remote, branch)
        except GitFailed as e:
            if n == FETCH_TRIES or not any(w in str(e) for w in FETCH_RACE_WORDS):
                raise
            time.sleep(pause * n)


def _published(repo, up, path=PATH):
    """-> origin's file at `up` as text, or None where it has none."""
    r = subprocess.run(["git", "-C", repo, "cat-file", "-e", "%s:%s" % (up, path)], capture_output=True, timeout=60)
    return _git(repo, "show", "%s:%s" % (up, path)) if r.returncode == 0 else None


def _copy_rev(text):
    """-> the revision of a published copy, or None for no copy or one that does not parse."""
    try:
        rev = json.loads(text).get("rev") if text else None
    except (ValueError, AttributeError):
        return None
    return rev if type(rev) is int else None


def _read_store(store, now):
    """-> (n, acts text, top revision, copy text): the acts and the whole copy of the store at ONE revision
    (snapshot-rides-with-acts). An act that lands between the two reads moves the revision: read both again."""
    import control_snapshot as SNAP
    import control_settings as S
    for _ in range(READ_TRIES):
        try:
            copy = SNAP.build(p=store, now=now)
        except (S.SettingUnreadable, S.SettingMissing) as e:
            raise C.Unreadable("the whole copy: %s" % e)
        d = tempfile.mkdtemp(prefix="acts-export-")
        try:
            out = os.path.join(d, "acts.jsonl")
            n = C.export_acts(out, p=store)
            with open(out, encoding="utf-8") as f:
                text = f.read()
        finally:
            for x in os.listdir(d):
                os.unlink(os.path.join(d, x))
            os.rmdir(d)
        top = json.loads(text.rstrip("\n").rsplit("\n", 1)[-1])["rev"] if text else 0
        if copy["rev"] == top:
            return n, text, top, json.dumps(copy, sort_keys=True, indent=1, ensure_ascii=False) + "\n"
    raise C.Unreadable("the store moved between the copy and the acts on %d reads in a row" % READ_TRIES)


def _lost(old, new):
    """-> the first line of `old` that `new` does not hold, else None (never-loses-a-published-act)."""
    # A JSONL line ends only at LF: str.splitlines() would also split at a U+2028 inside an act's text.
    have = set(new.split("\n"))
    return next((ln for ln in old.split("\n") if ln and ln not in have), None)


def _commit(repo, up, files, msg):
    """A commit on `up` with each path of `files` set to its text, built in a temporary index
    (touches-no-working-tree). -> sha."""
    blobs = {path: _git(repo, "hash-object", "-w", "--stdin", inp=text).strip() for path, text in files.items()}
    fd, idx = tempfile.mkstemp(prefix="acts-export-", suffix=".idx")
    os.close(fd)
    os.unlink(idx)
    try:
        env = {"GIT_INDEX_FILE": idx}
        _git(repo, "read-tree", up, env=env)
        for path, blob in sorted(blobs.items()):
            _git(repo, "update-index", "--add", "--cacheinfo", "100644,%s,%s" % (blob, path), env=env)
        tree = _git(repo, "write-tree", env=env).strip()
    finally:
        if os.path.exists(idx):
            os.unlink(idx)
    return _git(repo, "commit-tree", tree, "-p", up, "-m", msg).strip()


def _write_reading(reading, verdict, n, top, sha, now):
    os.makedirs(os.path.dirname(os.path.abspath(reading)), exist_ok=True)
    tmp = "%s.tmp.%d" % (reading, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump({"at": C.utc(now), "at_pacific": C.pac(now), "verdict": verdict, "acts": n, "rev": top, "sha": sha,
                   "path": PATH}, f, sort_keys=True)
        f.write("\n")
    os.replace(tmp, reading)


def run(repo=REPO, store=None, reading=None, remote="origin", branch="main", dry=False, before_push=None, now=None):
    """One run. -> (exit code, lines). `before_push` (tests) is called before every push attempt."""
    now = time.time() if now is None else now
    try:
        n, text, top, copy = _read_store(store, now)
    except (C.Unreadable, sqlite3.Error) as e:
        return BLIND, ["COULD NOT LOOK: the control store %s: %s (nothing pushed)" % (store or C.db_path(), e)]
    if reading is None and not dry:
        try:
            reading = default_reading()
        except Exception as e:      # noqa: BLE001  rmpaths fails by name; a run with no reading is not a success
            return FAILED, ["FAILED: no reading path (%s: %s); pass --reading" % (type(e).__name__, e)]
    last = ""
    for attempt in range(1, TRIES + 1):
        try:
            _fetch(repo, remote, branch)
            up = _git(repo, "rev-parse", "--verify", "-q", "%s/%s^{commit}" % (remote, branch)).strip()
            old = _published(repo, up)
            old_rev = _copy_rev(_published(repo, up, SNAPSHOT))
        except GitFailed as e:
            return FAILED, ["FAILED: %s (nothing pushed)" % e]
        if old == text and old_rev == top:
            if not dry:
                _write_reading(reading, "unchanged", n, top, up, now)
            return OK, ["%d act(s) to rev %d: unchanged on %s/%s (%s)" % (n, top, remote, branch, up[:10])]
        lost = _lost(old or "", text)
        if lost:
            aid = json.loads(lost).get("id", "?") if lost.startswith("{") else "?"
            return REFUSED, ["REFUSED: the export lacks act %s that %s:%s holds (a store set up again, replaced or "
                             "rewritten); origin's file kept, nothing pushed" % (aid, branch, PATH)]
        if dry:
            return OK, ["would push %d act(s) to rev %d onto %s/%s (%s)" % (n, top, remote, branch, up[:10])]
        try:
            sha = _commit(repo, up, {PATH: text, SNAPSHOT: copy},
                          "control: acts export, %d act(s) to rev %d, with the whole copy" % (n, top))
        except GitFailed as e:
            return FAILED, ["FAILED: %s (nothing pushed)" % e]
        if before_push:
            before_push()
        r = subprocess.run(["git", "-C", repo, "push", "-q", remote, "%s:refs/heads/%s" % (sha, branch)],
                           # budget: danger=a hung push holds the export tick; never reached in the 14 days to 2026-11-24; no
                           # budget: record of its run
                           capture_output=True, text=True, timeout=120)
        if r.returncode == 0:
            subprocess.run(["git", "-C", repo, "update-ref", "refs/remotes/%s/%s" % (remote, branch), sha],
                           capture_output=True, timeout=30)
            _write_reading(reading, "published", n, top, sha, now)
            return OK, ["%d act(s) to rev %d pushed (try %d)" % (n, top, attempt), "PUBLISHED %s" % sha]
        said = (r.stderr or r.stdout).strip()      # the reject words lead git's message: read it whole
        last = " ".join(ln for ln in said.splitlines() if not ln.startswith("hint:"))[:300]  # cut-ok: terminal display
        if not any(w in said for w in REJECT_WORDS):
            return FAILED, ["FAILED: the push exited %d: %s" % (r.returncode, last)]
    return FAILED, ["FAILED: the push was refused %d times, origin kept moving: %s" % (TRIES, last)]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--repo", default=REPO)
    ap.add_argument("--store", help="the control store (default: control.db_path())")
    ap.add_argument("--reading", help="the reading file (default: <data root>/control/acts_export.json)")
    ap.add_argument("--dry", action="store_true")
    o = ap.parse_args(argv)
    code, lines = run(repo=o.repo, store=o.store, reading=o.reading, dry=o.dry)
    for ln in lines:
        print(ln)
    return code


if __name__ == "__main__":
    sys.exit(main())
