#!/usr/bin/env python3
"""The last-verified pointer: the last commit of origin/main that the tip check passed, and the runner clone that runs
its code.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md (runner_clone_runs_verified_code, runner_sync_is_one_command,
budget_waits_for_the_pointer). Item RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR.

The owner's card of 2026-12-04, "How should pipeline code land?": Land first, pointer guards. A runner clone (the clone
that the timers and the launchers run from) keeps the newest data (ledger, state, design) and the pointer's code: after
each sync, each code path that differs between the pointer and HEAD takes the pointer's bytes in the working tree (the
overlay). Before each sync the overlay is given back, so the sync sees a clean tree.

    verified_pointer.py show                  the pointer, the tip check's last reading, the runners, and whether it guards
    verified_pointer.py mark <clone>          make <clone> a runner clone (git config rm.runsVerified true), then sync it
    verified_pointer.py unmark <clone>        give the overlay back and stop
    verified_pointer.py sync <clone>          give back, seat_sync.py, lay again (what the units run)
    verified_pointer.py lay|give-back <clone> one half, by hand

Exit: 0 done; 1 refused (the line says why); 3 could not look.
"""
import argparse
import datetime
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

POINTER_REL = os.path.join("tip-check", "pointer.json")
READING_REL = os.path.join("tip-check", "reading.json")
RUNNERS_REL = os.path.join("tip-check", "runners.json")
OVERLAY_FILE = "rm-verified-overlay.json"           # in the runner clone's git dir
MARK_KEY = "rm.runsVerified"
CODE_DIRS = ("src/", ".claude/", "infrastructure/githooks/")
CODE_SUFFIXES = (".py", ".sh")
# A rules file that its code cannot run without, by name: held with that code, never alone. No pause or hold file goes here.
RULES_OF = {"src/RimMandrake/Utils/ops_watch_rules.json": "src/RimMandrake/Utils/ops_watch.py"}
# budget: danger=a hung git call holds a tick's sync; ends no work: the call fails and the sync says so; longest=2.5 s
# budget: (seat_sync in the dispatch clone, fetch included, 2026-11-26)
GIT_S = 300


def rm_root():
    return os.environ.get("PUBLISH_RM_ROOT", "/home/mandrake/rm")


def _now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


def _age_s(iso, now=None):
    try:
        return (now or time.time()) - datetime.datetime.fromisoformat(iso).timestamp()
    except (TypeError, ValueError):
        return None


def _read_json(path):
    try:
        with open(path, encoding="utf-8") as f:
            doc = json.load(f)
        return (doc, None) if isinstance(doc, dict) else ({}, "unreadable: not an object")
    except FileNotFoundError:
        return {}, "none yet"
    except (OSError, ValueError) as e:
        return {}, "unreadable: %s" % e


def _write_json(path, doc):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=os.path.dirname(path))
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


# ---- the pointer ----------------------------------------------------------------------------------------------------

def read(root=None):
    """-> (pointer doc {sha, at, tip}, None) or ({}, why)."""
    doc, why = _read_json(os.path.join(root or rm_root(), POINTER_REL))
    if doc and not isinstance(doc.get("sha"), str):
        return {}, "unreadable: no sha"
    return doc, why


def sha(root=None):
    return read(root)[0].get("sha")


def write(sha_, root=None, why=""):
    _write_json(os.path.join(root or rm_root(), POINTER_REL), {"sha": sha_, "at": _now_iso(), "why": why})


def guarding(root=None, now=None):
    """-> (True, why) while the pointer guards: a pointer exists, the tip check wrote a reading within POINTER_FRESH_S,
    and a runner clone synced to the pointer within POINTER_FRESH_S. Else (False, why)."""
    import test_budget as TB
    root = root or rm_root()
    p, why = read(root)
    if not p:
        return False, "no last-verified pointer (%s): today's full door" % why
    reading, rwhy = _read_json(os.path.join(root, READING_REL))
    if reading.get("could_not_look"):
        return False, "the tip check could not look (%s): today's full door" % reading["could_not_look"]
    age = _age_s(reading.get("at"), now)
    if age is None or age > TB.POINTER_FRESH_S:
        return False, "the tip check's last reading is %s: today's full door" % (
            "missing (%s)" % rwhy if age is None else "%d s old (over %d s)" % (age, TB.POINTER_FRESH_S))
    runners, _ = _read_json(os.path.join(root, RUNNERS_REL))
    fresh = []
    for runner, sync in runners.items():
        if isinstance(sync, dict) and sync.get("ok") and sync.get("pointer") == p["sha"]:
            sync_age = _age_s(sync.get("synced_at"), now)
            if sync_age is not None and sync_age <= TB.POINTER_FRESH_S:
                fresh.append(runner)
    if not fresh:
        return False, "no runner clone synced to the pointer within %d s: today's full door" % TB.POINTER_FRESH_S
    return True, "the pointer %s guards (tip check read %d s ago; runner %s)" % (p["sha"][:12], age, fresh[0])


# ---- the runner clone -----------------------------------------------------------------------------------------------

def _git(repo, *a, check=True, binary=False):
    r = subprocess.run(["git", "-C", repo, *a], capture_output=True, text=not binary, timeout=GIT_S,
                       stdin=subprocess.DEVNULL)
    if check and r.returncode:
        err = r.stderr.decode(errors="replace") if binary else r.stderr
        raise RuntimeError("git %s: %s" % (" ".join(a[:3]), err.strip()))
    return r


def is_runner(repo):
    r = _git(repo, "config", "--get", MARK_KEY, check=False)
    return r.returncode == 0 and r.stdout.strip() == "true"


def _gitdir(repo):
    return _git(repo, "rev-parse", "--absolute-git-dir").stdout.strip()


def _overlay_path(repo):
    return os.path.join(_gitdir(repo), OVERLAY_FILE)


def is_code(path):
    return path.startswith(CODE_DIRS) and path.endswith(CODE_SUFFIXES)


def _blob_hash(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _file_blob(repo, path):
    """-> the git blob id of the working file's bytes, or None when the file is absent."""
    full = os.path.join(repo, path)
    if not os.path.isfile(full) or os.path.islink(full):
        return None
    with open(full, "rb") as f:
        return _blob_hash(f.read())


def _tree_entry(repo, rev, path):
    """-> (mode, blob) of `path` at `rev`, or (None, None)."""
    r = _git(repo, "ls-tree", "-z", rev, "--", path, check=False)
    if r.returncode or not r.stdout:
        return None, None
    meta = r.stdout.split("\t", 1)[0].split()
    return (meta[0], meta[2]) if len(meta) == 3 and meta[1] == "blob" else (None, None)


def _write_blob(repo, path, blob, mode):
    data = _git(repo, "cat-file", "blob", blob, binary=True).stdout
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
    tmp = full + ".rm-overlay-tmp"
    with open(tmp, "wb") as f:
        f.write(data)
    os.chmod(tmp, 0o755 if mode == "100755" else 0o644)
    os.replace(tmp, full)


def _record_runner(repo, root, **kw):
    path = os.path.join(root or rm_root(), RUNNERS_REL)
    doc, _ = _read_json(path)
    key = os.path.realpath(repo)
    doc[key] = dict(doc.get(key) or {}, **kw)
    _write_json(path, doc)


def laid_paths(repo):
    """-> the paths of a runner clone that hold the overlay's bytes now (the pointer's code), from its overlay record; an
    empty set when no overlay is laid. A reader of "local edits" (ops_clocks deploy_dirty) leaves these out: they are the
    pointer's committed bytes, not an edit."""
    try:
        doc, _why = _read_json(_overlay_path(repo))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return set()
    return {p for p, e in (doc.get("paths") or {}).items() if isinstance(e, dict) and _file_blob(repo, p) == e.get("p")}


def give_back(repo, say=print):
    """Give each overlaid path back to HEAD's bytes, where its bytes are still the pointer's. -> list of paths a hand
    edited (left as they are)."""
    path = _overlay_path(repo)
    doc, why = _read_json(path)
    if not doc:
        return []
    kept = []
    for p, e in sorted((doc.get("paths") or {}).items()):
        now = _file_blob(repo, p)
        if now != e.get("p"):
            if now != e.get("h"):
                kept.append(p)
            continue
        mode, head_blob = _tree_entry(repo, "HEAD", p)
        if head_blob is None:
            if e.get("h") is None:              # HEAD deleted it: the overlay wrote it back; take it away again
                os.remove(os.path.join(repo, p))
            else:
                kept.append(p)
            continue
        if head_blob != e.get("h"):             # HEAD moved this path under the overlay (a pull past the sync): leave it
            kept.append(p)
            continue
        _git(repo, "checkout", "-q", "HEAD", "--", p)
    os.remove(path)
    if kept:
        say("verified_pointer: %d overlaid path(s) changed by a hand, left as they are: %s"
            % (len(kept), ", ".join(kept[:5])))
    return kept


def lay(repo, root=None, say=print):
    """Lay the overlay on a runner clone: each code path that differs between the pointer and HEAD takes the pointer's
    bytes. -> (n overlaid, why) ; why is None on success."""
    root = root or rm_root()
    p = sha(root)
    if not p:
        _record_runner(repo, root, synced_at=_now_iso(), ok=False, why="no pointer")
        return 0, "no last-verified pointer: the clone runs HEAD's code"
    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    if _git(repo, "cat-file", "-e", p + "^{commit}", check=False).returncode:
        _record_runner(repo, root, synced_at=_now_iso(), ok=False, why="pointer not in clone")
        return 0, "the pointer %s is not in this clone (fetch it): the clone runs HEAD's code" % p[:12]
    if p == head or _git(repo, "merge-base", "--is-ancestor", head, p, check=False).returncode == 0:
        _record_runner(repo, root, synced_at=_now_iso(), ok=True, pointer=p, head=head, overlaid=0)
        return 0, None                          # HEAD is the pointer or older: its code is verified already
    if _git(repo, "merge-base", "--is-ancestor", p, head, check=False).returncode:
        _record_runner(repo, root, synced_at=_now_iso(), ok=False, why="pointer not under HEAD")
        return 0, "the pointer %s is not an ancestor of HEAD %s: the clone runs HEAD's code" % (p[:12], head[:12])
    r = _git(repo, "diff", "--name-status", "--no-renames", "-z", p, head)
    parts = [x for x in r.stdout.split("\0") if x]
    entries, hand = {}, []
    changed = [path for st, path in zip(parts[0::2], parts[1::2]) if st[0] != "A"]

    def hold(path):
        pmode, pblob = _tree_entry(repo, p, path)
        hmode, hblob = _tree_entry(repo, head, path)
        if pblob is None:
            return
        now = _file_blob(repo, path)
        if now not in (hblob, pblob):
            hand.append(path)
            return
        if now != pblob:
            _write_blob(repo, path, pblob, pmode)
        entries[path] = {"p": pblob, "h": hblob}

    for path in changed:
        if is_code(path):
            hold(path)
    for path in changed:
        if RULES_OF.get(path) in entries:
            hold(path)
    _write_json(_overlay_path(repo), {"pointer": p, "head": head, "at": _now_iso(), "paths": entries})
    _record_runner(repo, root, synced_at=_now_iso(), ok=True, pointer=p, head=head, overlaid=len(entries),
                   hand=hand[:20])
    if hand:
        say("verified_pointer: %d code path(s) changed by a hand are not overlaid: %s" % (len(hand), ", ".join(hand[:5])))
    say("verified_pointer: %s runs the code of %s (%d path(s) overlaid), data of %s"
        % (repo, p[:12], len(entries), head[:12]))
    return len(entries), None


def sync(repo, root=None, say=print, runner=subprocess.run):
    """give_back, seat_sync.py (which lays again on a marked clone), and lay when seat_sync did not run. -> seat_sync's
    exit code and last line."""
    r = runner([sys.executable, os.path.join(HERE, "seat_sync.py"), "--repo", repo], capture_output=True, text=True,
               timeout=GIT_S * 2, stdin=subprocess.DEVNULL)
    lines = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    for ln in lines:
        say(ln)
    return r.returncode, (lines[-1] if lines else "seat_sync said nothing")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("show")
    for name in ("mark", "unmark", "sync", "lay", "give-back"):
        p = sub.add_parser(name)
        p.add_argument("clone")
    a = ap.parse_args(argv)
    root = rm_root()
    if a.cmd == "show":
        p, why = read(root)
        print("pointer: %s" % (json.dumps(p) if p else why))
        print("tip check reading: %s" % json.dumps(_read_json(os.path.join(root, READING_REL))[0]))
        print("runners: %s" % json.dumps(_read_json(os.path.join(root, RUNNERS_REL))[0]))
        g, gwhy = guarding(root)
        print("guards: %s (%s)" % ("YES" if g else "NO", gwhy))
        return 0
    repo = a.clone
    try:
        if a.cmd == "mark":
            _git(repo, "config", MARK_KEY, "true")
            rc, last = sync(repo, root)
            return rc
        if a.cmd == "unmark":
            give_back(repo)
            _git(repo, "config", "--unset", MARK_KEY, check=False)
            _record_runner(repo, root, ok=False, why="unmarked", synced_at=None)
            print("verified_pointer: %s is no longer a runner clone; it runs HEAD's code" % repo)
            return 0
        if a.cmd == "sync":
            rc, last = sync(repo, root)
            return rc
        if a.cmd == "lay":
            n, why = lay(repo, root)
            if why:
                print("verified_pointer: %s" % why)
            return 0
        give_back(repo)
        return 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        print("verified_pointer: COULD NOT LOOK: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
