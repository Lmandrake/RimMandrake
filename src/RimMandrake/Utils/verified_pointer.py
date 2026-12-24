#!/usr/bin/env python3
"""The last-verified pointer: the last commit of origin/main that the tip check passed, and the runner clone that runs
its code.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md (runner_clone_runs_verified_code, runner_sync_is_one_command,
door_keeps_its_budget_when_the_pointer_is_stale: guarding() is reported; it no longer turns the door's budget off).
Item RIMMANDRAKE_BUILD_TEST_TIME_BUDGETS_DOOR_120_SECONDS_NIGHTLY_ONE_HOUR.

The owner's card of 2026-12-04, "How should pipeline code land?": Land first, pointer guards. A runner clone (the clone
that the timers and the launchers run from) keeps the newest data (ledger, state, design) and the pointer's code.
Sync leaves held files in place while Git moves the branch and data. Afterwards it replaces files whose verified
bytes or mode changed.

    verified_pointer.py show [clone]          the pointer, the tip check's last reading, the runners, overlaid paths by name, whether it guards, and how long each runner runs old code
    verified_pointer.py mark <clone>          make <clone> a runner clone (git config rm.runsVerified true), then sync it
    verified_pointer.py unmark <clone>        give the overlay back and stop
    verified_pointer.py sync <clone>          run seat_sync.py with the overlay (what the units run)
    verified_pointer.py lay|give-back <clone> one half, by hand

Exit: 0 done; 1 refused (the line says why); 3 could not look.
"""
import argparse
import ast
import datetime
import hashlib
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

POINTER_REL = os.path.join("tip-check", "pointer.json")
READING_REL = os.path.join("tip-check", "reading.json")
RUNNERS_REL = os.path.join("tip-check", "runners.json")
OVERLAY_FILE = "rm-verified-overlay.json"           # in the runner clone's git dir
MARK_KEY = "rm.runsVerified"
HAND_PARK = "rm-dirty-parked-hand"                  # in the runner clone's git dir: a hand's bytes, kept (park_hand_paths)
OVERLAY_ALARM_KIND = "verified_pointer:overlay_incompatible"
CODE_DIRS = ("src/", ".claude/", "infrastructure/githooks/")
CODE_SUFFIXES = (".py", ".sh")
_DUNDER_ATTRS = frozenset({
    "__file__", "__name__", "__doc__", "__package__", "__spec__", "__loader__",
    "__path__", "__all__", "__dict__", "__cached__", "__annotations__", "__builtins__",
})


class OverlayRefused(RuntimeError):
    """Raised when verified_pointer refuses to lay an overlay whose Python files do not import together."""
# A rules file that its code cannot run without, by name: held with that code, never alone. No pause or hold file goes here.
# 2026-12-08: testing_policy.json moved its values to the control store (store_setting) at 88faedc870 while the runner
# clone's testing_policy.py was held at the older verified bytes; the old code read the new file as "missing value" and
# rm-selftests-nightly-catchup failed every hour. list_dispatch.json carries the same store_setting form.
# 2026-12-08 (blind read of 88faedc870): modledger.json (held modledger.py raised KeyError on lease_idle_minutes) and
# dispatcher_schedule.json (held seat_restart.py took backstop_quiet_tokens=0, the quiet restart silently off) had no pair.
# A file with several readers names them all: a change to any one holds the file.
RULES_OF = {"src/RimMandrake/Utils/ops_watch_rules.json": ("src/RimMandrake/Utils/ops_watch.py",),
            "src/RimMandrake/rimflow/testing_policy.json": ("src/RimMandrake/rimflow/testing_policy.py",),
            "src/RimMandrake/rimflow/list_dispatch.json": ("src/RimMandrake/rimflow/list_dispatch.py",),
            "src/RimMandrake/rimflow/modledger.json": ("src/RimMandrake/rimflow/modledger.py",),
            "src/RimMandrake/Utils/mod_roadmap.json": ("src/RimMandrake/Utils/mod_roadmap.py",),
            "src/RimMandrake/Utils/mod_roadmap.html": ("src/RimMandrake/Utils/mod_roadmap.py",),
            "src/RimMandrake/rimflow/dispatcher_schedule.json": ("src/RimMandrake/rimflow/dispatcher.py",
                                                                 "src/RimMandrake/rimflow/seat_restart.py")}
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
        f.write("\n")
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
        return False, "no last-verified pointer (%s)" % why
    reading, rwhy = _read_json(os.path.join(root, READING_REL))
    if reading.get("could_not_look"):
        return False, "the tip check could not look (%s)" % reading["could_not_look"]
    age = _age_s(reading.get("at"), now)
    if age is None or age > TB.POINTER_FRESH_S:
        return False, "the tip check's last reading is %s" % (
            "missing (%s)" % rwhy if age is None else "%d s old (over %d s)" % (age, TB.POINTER_FRESH_S))
    runners, _ = _read_json(os.path.join(root, RUNNERS_REL))
    fresh = []
    for runner, sync in runners.items():
        if isinstance(sync, dict) and sync.get("ok") and sync.get("pointer") == p["sha"]:
            sync_age = _age_s(sync.get("synced_at"), now)
            if sync_age is not None and sync_age <= TB.POINTER_FRESH_S:
                fresh.append(runner)
    if not fresh:
        return False, "no runner clone synced to the pointer within %d s" % TB.POINTER_FRESH_S
    return True, "the pointer %s guards (tip check read %d s ago; runner %s)" % (p["sha"][:12], age, fresh[0])


# ---- the runner clone -----------------------------------------------------------------------------------------------

def _git(repo, *a, check=True, binary=False):
    r = subprocess.run(["git", "-C", repo, "--literal-pathspecs", *a], capture_output=True, text=not binary,
                       errors=None if binary else "surrogateescape", timeout=GIT_S,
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


# A mod's own folder (src/RimMandrake/<Mod>/, and every tree under src/ beside src/RimMandrake/) is the mod's build, not
# the pipeline's code: the tip check does not verify it, nothing the runner's timers run imports it, and the certificate
# hashes it as the mod's build. Held at the pointer's bytes, the runner clone's certificate refused bars that every other
# clone certified, and the zero-token rerun could never clear them (RIMMANDRAKE_REPAIR_FLOWWORKS_FORM_REFUSAL_AT_THE_RUN_EIGHT:
# FlowWorks, 43 of 78 bars, 2026-12-06). The pipeline's folders under src/RimMandrake/ are Utils and the lowercase ones
# (rimflow, bridgetools, contracts, mapsynth).
def is_mod_path(path):
    parts = path.split("/")
    if parts[0] != "src" or len(parts) < 3:
        return False
    if parts[1] != "RimMandrake":
        return True
    return len(parts) > 3 and parts[2][:1].isupper() and parts[2] != "Utils"


def is_code(path):
    return path.startswith(CODE_DIRS) and path.endswith(CODE_SUFFIXES) and not is_mod_path(path)


def _blob_hash(data):
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()


def _file_blob(repo, path):
    """-> the git blob id of the working file's bytes, or None when the file is absent."""
    full = os.path.join(repo, path)
    if not os.path.isfile(full) or os.path.islink(full):
        return None
    with open(full, "rb") as f:
        return _blob_hash(f.read())


def _file_entry(repo, path):
    """The working file's mode and blob, None if absent, or an entry Git must not overwrite as an overlay."""
    full = os.path.join(repo, path)
    try:
        mode = os.lstat(full).st_mode
    except FileNotFoundError:
        return None
    if not stat.S_ISREG(mode):
        return "other"
    return f"{'100755' if mode & stat.S_IXUSR else '100644'} {_file_blob(repo, path)}"


def _tree_entry(repo, rev, path):
    """-> (mode, blob) of `path` at `rev`, or (None, None)."""
    r = _git(repo, "ls-tree", "-z", rev, "--", path, check=False)
    if r.returncode or not r.stdout:
        return None, None
    meta = r.stdout.split("\t", 1)[0].split()
    return (meta[0], meta[2]) if len(meta) == 3 and meta[1] == "blob" else (None, None)


def _tree_entries(repo, rev, paths):
    """Read literal paths at one revision in one process; absent/non-blob paths have no entry."""
    if not paths:
        return {}
    r = _git(repo, "ls-tree", "-z", rev, "--", *sorted(paths), check=False)
    if r.returncode:
        return {}
    entries = {}
    for record in r.stdout.split("\0"):
        if not record:
            continue
        meta, path = record.split("\t", 1)
        mode, kind, blob = meta.split()
        if kind == "blob":
            entries[path] = (mode, blob)
    return entries


def _write_blob(repo, path, blob, mode):
    data = _git(repo, "cat-file", "blob", blob, binary=True).stdout
    full = os.path.join(repo, path)
    os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".rm-overlay-", dir=os.path.dirname(full))
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
            os.fchmod(f.fileno(), 0o755 if mode == "100755" else 0o644)
        os.replace(tmp, full)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)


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
    return {p for p, entries in _owned_entries(doc).items() if _matches(_file_entry(repo, p), entries)}


def held_absent(repo, paths):
    """-> (the paths of `paths` that a runner clone holds absent because they are absent at the pointer, the pointer's
    sha), or (set(), None) when no overlay is laid or its record cannot be read. A check that names such a path cannot
    run on this clone until the tip check passes a commit that has it: list_dispatch reads that as a wait for the
    pointer, not as a fault of the check (OPS_LIST_GATE_HOLDS_READY_WORK_ON_COULD_NOT_LOOK_WTHJ, 2026-12-10)."""
    try:
        doc, why = _read_json(_overlay_path(repo))
    except (OSError, RuntimeError, subprocess.SubprocessError):
        return set(), None
    if why or not doc:
        return set(), None
    owned = _owned_entries(doc)
    held = {p for p in paths if p in owned and _file_entry(repo, p) is None and _matches(None, owned[p])}
    return held, doc.get("pointer")


def code_lag(repo, pointer, tip="origin/main", now=None):
    """-> {"min", "first", "commits", "tip"}: how long a runner clone has run old code. `min` is the minutes since the
    first commit after `pointer` on `tip` that changed a code path (is_code: what the overlay holds) landed (its
    committer time: ./publish replays each commit onto origin/main, so that is its landing), 0 when none; `first` that
    commit, `commits` how many such commits wait. A data-only commit and a mod's build are not old code: the runner
    clone takes them at once. Raises RuntimeError when git cannot read the range (an unknown pointer is never 0)
    (RIMMANDRAKE_FIX_DISPATCHER_CLONES_RUN_OLD_CODE_FILES_REWRITTEN)."""
    if not pointer:
        raise RuntimeError("no pointer sha")
    shas = []
    for name, rev in (("tip", tip), ("pointer", pointer)):
        r = _git(repo, "rev-parse", "--verify", "--quiet", rev + "^{commit}", check=False)
        if r.returncode:
            raise RuntimeError("the %s %s is not a commit in %s" % (name, rev[:12], repo))
        shas.append(r.stdout.strip())
    tip_sha = shas[0]
    out = _git(repo, "log", "--reverse", "--no-renames", "--format=@%H %ct", "--name-only",
               "%s..%s" % (pointer, tip_sha), "--", *[d.rstrip("/") for d in CODE_DIRS]).stdout
    first, at, n, cur = None, None, 0, None
    for line in out.splitlines():
        if line.startswith("@"):
            cur = line[1:].split()
            continue
        if cur and line and is_code(line):
            n += 1
            if first is None:
                first, at = cur[0], int(cur[1])
            cur = None      # count each commit once
    minutes = 0.0 if at is None else max(0.0, ((now or time.time()) - at) / 60.0)
    return {"min": round(minutes, 1), "first": first, "commits": n, "tip": tip_sha}


def describe_overlay(repo):
    """-> (info, None) or (None, cause) for `verified_pointer.py show`.
    info = {"pointer": str | None, "head": str | None, "paths": [(rel_path, status_tag), ...]}.
    Never collapses an unreadable overlay record or missing git repo into an empty list."""
    try:
        ov_path = _overlay_path(repo)
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        return None, str(e)
    doc, why = _read_json(ov_path)
    if why == "none yet":
        return {"pointer": None, "head": None, "paths": []}, None
    if why:
        return None, why
    owned = _owned_entries(doc)
    paths = []
    for rel in sorted(owned):
        entries = owned[rel]
        now = _file_entry(repo, rel)
        if _matches(now, entries):
            tag = "(held absent)" if now is None else ""
        else:
            tag = "(working tree differs)"
        paths.append((rel, tag))
    return {"pointer": doc.get("pointer"), "head": doc.get("head"), "paths": paths}, None


def running_code_ref(repo):
    """-> probe_result.Answer: value('HEAD' or overlay pointer sha) for the git ref whose pipeline code runs in
    `repo`, or could_not_look(cause) when a runner clone's overlay or git state cannot be read.

    In a runner clone (`rm.runsVerified=true`), `HEAD` moves ahead with data while pipeline code stays overlaid at
    `rm-verified-overlay.json`'s `pointer`. Callers that ask whether a landed commit runs on disk
    (`deadman_check.deployed_fix`, `ops_watch.code_holds`) compare against this ref rather than `HEAD`."""
    rimflow_dir = os.path.join(HERE, "..", "rimflow")
    if rimflow_dir not in sys.path:
        sys.path.insert(0, rimflow_dir)
    import probe_result as PR

    try:
        if not is_runner(repo):
            return PR.value("HEAD")
        doc, failure = _read_json(_overlay_path(repo))
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        return PR.could_not_look(f"cannot read runner overlay state for {repo}: {e}")
    if failure == "none yet":
        return PR.value("HEAD")
    if failure:
        return PR.could_not_look(f"runner overlay unreadable for {repo}: {failure}")
    ptr = doc.get("pointer")
    if not isinstance(ptr, str) or not ptr:
        return PR.could_not_look(f"runner overlay for {repo} lacks a pointer commit")
    try:
        head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        return PR.could_not_look(f"cannot read HEAD of {repo}: {e}")
    if not head or not _has_commit(repo, ptr):
        return PR.could_not_look(f"runner overlay pointer {ptr[:12]} is not a commit in {repo}")
    if head == ptr or _git(repo, "merge-base", "--is-ancestor", head, ptr, check=False).returncode == 0:
        return PR.value("HEAD")
    if _git(repo, "merge-base", "--is-ancestor", ptr, head, check=False).returncode != 0:
        return PR.could_not_look(f"runner overlay pointer {ptr[:12]} is not an ancestor of HEAD {head[:12]}")
    if doc.get("paths") or doc.get("pending") or doc.get("head") != head:
        return PR.value(ptr)
    return PR.value("HEAD")


def pointer_code_paths(repo, paths, root=None):
    """-> the subset of `paths` in a runner clone that are code paths (or held rules files) whose working-tree bytes
    match the last-verified pointer's commit or the overlay record's pointer.
    Danger it guards: if a sync or publish moved HEAD under protected paths and then aborted before overlay.apply()
    wrote rm-verified-overlay.json (for example seat_sync._check_displaced or SIGKILL), the newly-protected files still
    hold verified-pointer bytes on disk but are absent from laid_paths(repo); restore_stale then mistook them for stale
    old versions and overwrote them with unverified HEAD bytes (Archmagi 2026-12-09 06:53 AM PST: 4 files overwritten
    with unverified bf924e4eda, refusing every sync for 60+ minutes).
    Returns an empty set for non-runner clones; raises RuntimeError if a runner clone's pointer or overlay record is
    unreadable (could not look is never an empty set)."""
    if not paths or not is_runner(repo):
        return set()
    candidates = [p for p in paths if is_code(p) or p in RULES_OF]
    if not candidates:
        return set()
    pdoc, pwhy = read(root)
    if pwhy and pwhy != "none yet":
        raise RuntimeError(f"cannot read verified pointer: {pwhy}")
    odoc, owhy = _read_json(_overlay_path(repo))
    if owhy and owhy != "none yet":
        raise RuntimeError(f"cannot read runner overlay: {owhy}")
    revs = []
    for rev in (pdoc.get("sha"), odoc.get("pointer")):
        if isinstance(rev, str) and rev and rev not in revs and _has_commit(repo, rev):
            revs.append(rev)
    if not revs:
        return set()
    trees = [_tree_entries(repo, rev, candidates) for rev in revs]
    held = set()
    for path in candidates:
        full = os.path.join(repo, path)
        if os.path.lexists(full) and (os.path.islink(full) or not os.path.isfile(full)):
            continue
        here = _file_blob(repo, path)
        if any(tree.get(path, (None, None))[1] == here for tree in trees):
            held.add(path)
    return held


def _entry_spec(entry):
    """-> 'mode blob' for a file present at the pointer, or None for a path absent at the pointer."""
    return f"{entry['mode']} {entry['p']}" if entry.get("p") else None


def _owned_entries(doc):
    owned = {}
    for entries in (doc.get("paths") or {}, doc.get("pending") or {}):
        for path, entry in entries.items():
            if isinstance(entry, dict) and "p" in entry:
                owned.setdefault(path, []).append(entry)
    return owned


def _matches(current, entries):
    if current == "other":
        return False
    if current is None:
        return any(entry.get("p") is None for entry in entries)
    mode, blob = current.split()
    # Older records stored only blobs.
    return any(entry.get("p") is not None and blob == entry["p"] and mode == entry.get("mode", mode)
               for entry in entries)


def give_back(repo, say=print):
    """Give each overlaid path back to HEAD's bytes, where its bytes are still the pointer's. -> list of paths a hand
    edited (left as they are)."""
    path = _overlay_path(repo)
    doc, why = _read_json(path)
    if not doc:
        return []
    kept = []
    for p, entries in sorted(_owned_entries(doc).items()):
        now = _file_entry(repo, p)
        mode, head_blob = _tree_entry(repo, "HEAD", p)
        if not _matches(now, entries):
            if now != (f"{mode} {head_blob}" if head_blob else None):
                kept.append(p)
            continue
        if not any(e.get("h") == head_blob for e in entries):
            kept.append(p)                     # HEAD moved outside seat_sync
            continue
        _set_file(repo, p, f"{mode} {head_blob}" if head_blob else None, now)
    os.remove(path)
    if kept:
        say("verified_pointer: %d overlaid path(s) changed by a hand, left as they are: %s"
            % (len(kept), ", ".join(kept[:5])))
    return kept


def _has_commit(repo, rev):
    return bool(rev) and _git(repo, "cat-file", "-e", rev + "^{commit}", check=False).returncode == 0


def park_hand_paths(repo, head, target, root=None, say=print):
    """A runner clone has no hands (runner_clone_parks_a_hand_path). Each tracked code path (or held rules file) whose
    working bytes are no commit's (not HEAD's, the target's or the pointer's, nor the overlay's own) is copied to
    .git/rm-dirty-parked-hand-*/<path> and takes HEAD's bytes, before the overlay is planned. So the clone runs one
    commit's code: a hand's form_fault.py lacking a name that the pointer's maturation_dispatch.py called crashed every
    dispatch tick for 75 min (2026-12-05). -> the parked paths."""
    dirty = [p for p in _git(repo, "diff", "--name-only", "-z", "--no-renames", "HEAD").stdout.split("\0")
             if p and (is_code(p) or p in RULES_OF)]
    if not dirty:
        return []
    doc, failure = _read_json(_overlay_path(repo))
    if failure and failure != "none yet":
        raise RuntimeError(f"could not read the runner overlay: {failure}")
    previous = _owned_entries(doc)
    currents = {p: _file_entry(repo, p) for p in dirty}
    remaining = {p for p, current in currents.items()
                 if current != "other" and not _matches(current, previous.get(p, ()))}
    if not remaining:
        return []
    revs = [r for r in dict.fromkeys((head, target, sha(root or rm_root()))) if _has_commit(repo, r)]
    trees = {r: _tree_entries(repo, r, remaining) for r in revs}
    head_tree = trees.get(head, {})
    hand = []
    for p in sorted(remaining):
        if p not in head_tree:
            continue        # plan_overlay leaves paths HEAD lacks alone
        known = set()
        for tree in trees.values():
            mode, blob = tree.get(p, (None, None))
            known.add(f"{mode} {blob}" if blob else None)
        if currents[p] not in known:
            hand.append(p)
    if not hand:
        return []
    gd = _gitdir(repo)
    for _ in range(64):
        park = os.path.join(gd, "%s-%s-%d-%s" % (HAND_PARK, time.strftime("%Y%m%d_%H%M%S"), os.getpid(),
                                                 os.urandom(3).hex()))
        try:
            os.mkdir(park)
            break
        except FileExistsError:
            continue
    else:
        raise RuntimeError(f"64 park names under {gd} were all taken; nothing was parked")
    for p in hand:
        if os.path.lexists(os.path.join(repo, p)):
            os.makedirs(os.path.dirname(os.path.join(park, p)) or park, exist_ok=True)
            shutil.copy2(os.path.join(repo, p), os.path.join(park, p))
    with open(os.path.join(park, "PARKED.txt"), "w", encoding="utf-8") as f:
        f.write("%s: bytes of no commit in the runner clone %s (HEAD %s), parked by verified_pointer.park_hand_paths; "
                "the clone took HEAD's bytes. A path absent here was deleted by the hand.\n%s\n"
                % (_now_iso(), repo, head[:12], "\n".join(hand)))
    _git(repo, "checkout", "-q", head, "--", *hand)
    _record_runner(repo, root, parked=hand[:20], parked_at=_now_iso(), park=park)
    say("verified_pointer: %d code path(s) held bytes of no commit (a hand): parked in %s, HEAD's bytes laid: %s"
        % (len(hand), park, ", ".join(hand[:5])))
    return hand


def _wanted(repo, pointer, head):
    if not pointer:
        return {}, "no last-verified pointer"
    if _git(repo, "cat-file", "-e", pointer + "^{commit}", check=False).returncode:
        return {}, f"the pointer {pointer[:12]} is not in this clone (fetch it)"
    if head == pointer or _git(repo, "merge-base", "--is-ancestor", head, pointer, check=False).returncode == 0:
        return {}, None
    if _git(repo, "merge-base", "--is-ancestor", pointer, head, check=False).returncode:
        return {}, f"the pointer {pointer[:12]} is not an ancestor of HEAD {head[:12]}"
    parts = _git(repo, "diff", "--raw", "--no-abbrev", "--no-renames", "-z", pointer, head).stdout.split("\0")
    changed = {}
    for meta, path in zip(parts[0::2], parts[1::2]):
        pmode, hmode, pblob, hblob, _status = meta[1:].split()
        if pmode in ("100644", "100755"):
            changed[path] = {"p": pblob, "h": hblob if hblob.strip("0") else None, "mode": pmode}
        elif pmode == "000000" and hmode in ("100644", "100755"):
            changed[path] = {"p": None, "h": hblob if hblob.strip("0") else None, "mode": None}
    return {path: entry for path, entry in changed.items()
            if is_code(path) or any(c in changed and is_code(c) for c in RULES_OF.get(path, ()))}, None


def _set_file(repo, path, wanted, current):
    if wanted == current:
        return
    if wanted is None:
        os.remove(os.path.join(repo, path))
    else:
        mode, blob = wanted.split()
        _write_blob(repo, path, blob, mode)


# ---- overlay import compatibility -----------------------------------------------------------------------------------

def _module_exports(src):
    """Parse `src` and return (exported_names, dynamic). Raises SyntaxError if `src` is not valid Python."""
    tree = ast.parse(src)
    names = set(_DUNDER_ATTRS)
    dynamic = False

    def scan(stmts):
        nonlocal dynamic
        for n in stmts:
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(n.name)
                if n.name == "__getattr__":
                    dynamic = True
            elif isinstance(n, ast.Assign):
                for t in n.targets:
                    if (isinstance(t, ast.Subscript) and isinstance(t.value, ast.Call)
                            and isinstance(t.value.func, ast.Name) and t.value.func.id == "globals"):
                        dynamic = True
                    for sub in ast.walk(t):
                        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                            names.add(sub.id)
                for sub in ast.walk(n.value):
                    if isinstance(sub, ast.NamedExpr):
                        names.add(sub.target.id)
            elif isinstance(n, (ast.AnnAssign, ast.AugAssign)):
                if isinstance(n.target, ast.Name):
                    names.add(n.target.id)
            elif isinstance(n, ast.Import):
                for a in n.names:
                    names.add(a.asname or a.name.split(".")[0])
            elif isinstance(n, ast.ImportFrom):
                for a in n.names:
                    if a.name == "*":
                        dynamic = True
                    else:
                        names.add(a.asname or a.name)
            elif isinstance(n, (ast.If, ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith, ast.Try)):
                for attr in ("body", "orelse", "finalbody"):
                    scan(getattr(n, attr, ()))
                for h in getattr(n, "handlers", ()):
                    if h.name:
                        names.add(h.name)
                    scan(h.body)
                if isinstance(n, (ast.For, ast.AsyncFor)):
                    for sub in ast.walk(n.target):
                        if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                            names.add(sub.id)
                if isinstance(n, (ast.With, ast.AsyncWith)):
                    for item in n.items:
                        if item.optional_vars:
                            for sub in ast.walk(item.optional_vars):
                                if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                                    names.add(sub.id)
            elif hasattr(ast, "Match") and isinstance(n, ast.Match):
                for case in n.cases:
                    scan(case.body)
            elif isinstance(n, ast.Expr) and isinstance(n.value, ast.Call):
                fn = n.value.func
                if isinstance(fn, ast.Name) and fn.id in ("setattr", "exec"):
                    dynamic = True
                elif (isinstance(fn, ast.Attribute) and fn.attr == "update"
                        and isinstance(fn.value, ast.Call) and isinstance(fn.value.func, ast.Name)
                        and fn.value.func.id == "globals"):
                    dynamic = True

    scan(tree.body)
    return names, dynamic


def _resolve_module(caller_path, mod_name, level, all_py_set, by_stem):
    """Resolve an import target from `caller_path` to a repo-relative `.py` path in `all_py_set`, or None."""
    caller_dir = os.path.dirname(caller_path)
    if level > 0:
        parts = caller_dir.split("/") if caller_dir else []
        up = level - 1
        if up > len(parts):
            return None
        base = "/".join(parts[:len(parts) - up]) if up else caller_dir
        if not mod_name:
            cand = (base + "/__init__.py") if base else "__init__.py"
            return cand if cand in all_py_set else None
        rel = mod_name.replace(".", "/")
        for suffix in (".py", "/__init__.py"):
            cand = f"{base}/{rel}{suffix}" if base else f"{rel}{suffix}"
            if cand in all_py_set:
                return cand
        return None
    if not mod_name:
        return None
    if "." in mod_name:
        rel = mod_name.replace(".", "/")
        for suffix in (".py", "/__init__.py"):
            cand = f"{caller_dir}/{rel}{suffix}" if caller_dir else f"{rel}{suffix}"
            if cand in all_py_set:
                return cand
        matches = [p for p in all_py_set
                   if p.endswith("/" + rel + ".py") or p == rel + ".py"
                   or p.endswith("/" + rel + "/__init__.py") or p == rel + "/__init__.py"]
        return matches[0] if len(matches) == 1 else None
    for suffix in (".py", "/__init__.py"):
        cand = f"{caller_dir}/{mod_name}{suffix}" if caller_dir else f"{mod_name}{suffix}"
        if cand in all_py_set:
            return cand
    if mod_name in sys.stdlib_module_names:
        return None
    cands = by_stem.get(mod_name, ())
    return cands[0] if len(cands) == 1 else None


def _handler_catches(handlers, names):
    for h in handlers:
        if h.type is None:
            return True
        for sub in ast.walk(h.type):
            if isinstance(sub, ast.Name) and sub.id in names:
                return True
    return False


def _collect_import_refs(caller_path, src, all_py_set, by_stem, deleted_py, deleted_by_stem):
    """Parse `caller_path` and return (imported_modules, attr_refs, deleted_imports).
    imported_modules: set of resolved callee paths (outside try/except ImportError).
    attr_refs: list of (callee_path, attr_name, kind) where kind is 'import' or 'attr'.
    deleted_imports: set of paths in `deleted_py` imported outside try/except ImportError."""
    tree = ast.parse(src)
    imported_modules = set()
    attr_refs = []
    deleted_imports = set()

    def resolve_any(mod_name, level):
        found = _resolve_module(caller_path, mod_name, level, all_py_set, by_stem)
        if found:
            return found, False
        if deleted_py:
            gone = _resolve_module(caller_path, mod_name, level, deleted_py, deleted_by_stem)
            if gone:
                return gone, True
        return None, False

    def guards_when(test, truth):
        if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
            return guards_when(test.operand, not truth)
        if isinstance(test, ast.BoolOp):
            groups = [guards_when(value, truth) for value in test.values]
            if (isinstance(test.op, ast.And) and truth) or (isinstance(test.op, ast.Or) and not truth):
                return set().union(*groups)
            return set.intersection(*groups)
        if (truth and isinstance(test, ast.Call) and isinstance(test.func, ast.Name)
                and test.func.id == "hasattr" and len(test.args) == 2
                and isinstance(test.args[0], ast.Name) and isinstance(test.args[1], ast.Constant)
                and isinstance(test.args[1].value, str)):
            return {(test.args[0].id, test.args[1].value)}
        return set()

    def walk_scope(stmts, outer_aliases, in_import_try=False, in_attr_try=False, guarded_attrs=frozenset()):
        aliases = dict(outer_aliases)
        guarded = set(guarded_attrs)

        def scan_expr(node, cur_aliases, cur_attr_try, cur_guarded=None):
            if cur_guarded is None:
                cur_guarded = guarded
            if node is None or not cur_aliases:
                return
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Load):
                if isinstance(node.value, ast.Name) and node.value.id in cur_aliases:
                    if not cur_attr_try and (node.value.id, node.attr) not in cur_guarded and node.attr not in _DUNDER_ATTRS:
                        attr_refs.append((cur_aliases[node.value.id], node.attr, "attr"))
                scan_expr(node.value, cur_aliases, cur_attr_try, cur_guarded)
                return
            if isinstance(node, ast.BoolOp):
                active = set(cur_guarded)
                for value in node.values:
                    scan_expr(value, cur_aliases, cur_attr_try, active)
                    active.update(guards_when(value, isinstance(node.op, ast.And)))
                return
            if isinstance(node, ast.IfExp):
                scan_expr(node.test, cur_aliases, cur_attr_try, cur_guarded)
                scan_expr(node.body, cur_aliases, cur_attr_try, cur_guarded | guards_when(node.test, True))
                scan_expr(node.orelse, cur_aliases, cur_attr_try, cur_guarded | guards_when(node.test, False))
                return
            if isinstance(node, ast.Lambda):
                params = {a.arg for a in node.args.posonlyargs + node.args.args + node.args.kwonlyargs}
                if node.args.vararg:
                    params.add(node.args.vararg.arg)
                if node.args.kwarg:
                    params.add(node.args.kwarg.arg)
                scan_expr(node.body, {k: v for k, v in cur_aliases.items() if k not in params}, cur_attr_try, cur_guarded)
                return
            for child in ast.iter_child_nodes(node):
                scan_expr(child, cur_aliases, cur_attr_try, cur_guarded)

        for n in stmts:
            if isinstance(n, ast.Import):
                for a in n.names:
                    local = a.asname or a.name.split(".")[0]
                    target, is_del = resolve_any(a.name, 0)
                    if target and not in_import_try:
                        (deleted_imports if is_del else imported_modules).add(target)
                    # `import pkg.mod` imports pkg.mod but binds the local name pkg.
                    bound, bound_del = (resolve_any(a.name.split(".")[0], 0)
                                        if not a.asname and "." in a.name else (target, is_del))
                    if bound and not bound_del:
                        aliases[local] = bound
                        if not in_import_try:
                            imported_modules.add(bound)
                    else:
                        aliases.pop(local, None)
                        if bound_del and not in_import_try:
                            deleted_imports.add(bound)
            elif isinstance(n, ast.ImportFrom):
                if n.module is None and n.level > 0:
                    for a in n.names:
                        if a.name == "*":
                            continue
                        local = a.asname or a.name
                        sub_mod, is_del = resolve_any(a.name, n.level)
                        if is_del:
                            aliases.pop(local, None)
                            if not in_import_try:
                                deleted_imports.add(sub_mod)
                        elif sub_mod:
                            aliases[local] = sub_mod
                            if not in_import_try:
                                imported_modules.add(sub_mod)
                        else:
                            aliases.pop(local, None)
                            pkg, pkg_del = resolve_any(None, n.level)
                            if pkg_del:
                                if not in_import_try:
                                    deleted_imports.add(pkg)
                            elif pkg and not in_import_try:
                                imported_modules.add(pkg)
                                attr_refs.append((pkg, a.name, "import"))
                else:
                    target, is_del = resolve_any(n.module, n.level)
                    if is_del:
                        if not in_import_try:
                            deleted_imports.add(target)
                        for a in n.names:
                            if a.name != "*":
                                aliases.pop(a.asname or a.name, None)
                        continue
                    if target and not in_import_try:
                        imported_modules.add(target)
                    for a in n.names:
                        if a.name == "*":
                            continue
                        local = a.asname or a.name
                        sub_mod, sub_del = resolve_any(f"{n.module}.{a.name}" if n.module else a.name, n.level)
                        if sub_del:
                            aliases.pop(local, None)
                            if not in_import_try:
                                deleted_imports.add(sub_mod)
                        elif sub_mod:
                            aliases[local] = sub_mod
                            if not in_import_try:
                                imported_modules.add(sub_mod)
                        else:
                            aliases.pop(local, None)
                            if target and not in_import_try:
                                attr_refs.append((target, a.name, "import"))
            elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for dec in n.decorator_list:
                    scan_expr(dec, aliases, in_attr_try)
                for d in n.args.defaults + [x for x in n.args.kw_defaults if x is not None]:
                    scan_expr(d, aliases, in_attr_try)
                aliases.pop(n.name, None)
                params = {a.arg for a in n.args.posonlyargs + n.args.args + n.args.kwonlyargs}
                if n.args.vararg:
                    params.add(n.args.vararg.arg)
                if n.args.kwarg:
                    params.add(n.args.kwarg.arg)
                walk_scope(n.body, {k: v for k, v in aliases.items() if k not in params}, False, in_attr_try, guarded)
            elif isinstance(n, ast.ClassDef):
                for dec in n.decorator_list:
                    scan_expr(dec, aliases, in_attr_try)
                for b in n.bases:
                    scan_expr(b, aliases, in_attr_try)
                aliases.pop(n.name, None)
                walk_scope(n.body, dict(aliases), False, in_attr_try, guarded)
            elif isinstance(n, ast.Try):
                catches_imp = _handler_catches(n.handlers, ("ImportError", "ModuleNotFoundError", "Exception", "BaseException"))
                catches_attr = _handler_catches(n.handlers, ("AttributeError", "Exception", "BaseException"))
                walk_scope(n.body, aliases, in_import_try or catches_imp, in_attr_try or catches_attr, guarded)
                for h in n.handlers:
                    walk_scope(h.body, aliases, in_import_try, in_attr_try, guarded)
                walk_scope(n.orelse, aliases, in_import_try, in_attr_try, guarded)
                walk_scope(n.finalbody, aliases, in_import_try, in_attr_try, guarded)
            elif isinstance(n, (ast.If, ast.While)):
                scan_expr(n.test, aliases, in_attr_try)
                walk_scope(n.body, aliases, in_import_try, in_attr_try, guarded | guards_when(n.test, True))
                walk_scope(n.orelse, aliases, in_import_try, in_attr_try, guarded | guards_when(n.test, False))
            elif isinstance(n, (ast.For, ast.AsyncFor)):
                scan_expr(n.iter, aliases, in_attr_try)
                for sub in ast.walk(n.target):
                    if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                        aliases.pop(sub.id, None)
                walk_scope(n.body, aliases, in_import_try, in_attr_try, guarded)
                walk_scope(n.orelse, aliases, in_import_try, in_attr_try, guarded)
            elif isinstance(n, (ast.With, ast.AsyncWith)):
                for item in n.items:
                    scan_expr(item.context_expr, aliases, in_attr_try)
                    if item.optional_vars:
                        for sub in ast.walk(item.optional_vars):
                            if isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Store):
                                aliases.pop(sub.id, None)
                walk_scope(n.body, aliases, in_import_try, in_attr_try, guarded)
            elif hasattr(ast, "Match") and isinstance(n, ast.Match):
                scan_expr(n.subject, aliases, in_attr_try)
                for case in n.cases:
                    walk_scope(case.body, aliases, in_import_try, in_attr_try, guarded)
            elif isinstance(n, ast.Assign):
                scan_expr(n.value, aliases, in_attr_try)
                for t in n.targets:
                    if isinstance(t, ast.Name):
                        aliases.pop(t.id, None)
            else:
                scan_expr(n, aliases, in_attr_try)

    walk_scope(tree.body, {})
    return imported_modules, attr_refs, deleted_imports


def _stem_of(path):
    base = os.path.basename(path)
    return os.path.basename(os.path.dirname(path)) if base == "__init__.py" else base[:-3]


def _is_test_file(path):
    """A selftest is run by a person or a check, never imported by a tick or a command. Danger it guards: a refusal
    for a test caller (2026-12-09 14:54Z: a new selftest beside a held ops_watch.py) blocks the whole Dispatcher
    clone's sync, "guards: NO", for a file whose only harm is one red test that clears when the pointer passes it."""
    base = os.path.basename(path)
    return base.startswith(("selftest_", "test_"))


def _read_source_blobs(repo, specs):
    """Read Git blob specs in one batch, including missing specs, without splitting blob contents on delimiters."""
    if not specs:
        return {}
    specs = sorted(set(specs))
    r = subprocess.run(["git", "-C", repo, "cat-file", "--batch", "-Z"],
                       input=b"".join(os.fsencode(spec) + b"\0" for spec in specs),
                       capture_output=True, timeout=GIT_S)
    if r.returncode:
        raise RuntimeError("git cat-file --batch: " + r.stderr.decode(errors="replace").strip())
    result, offset = {}, 0
    for spec in specs:
        end = r.stdout.index(b"\0", offset)
        header = r.stdout[offset:end].split()
        offset = end + 1
        if header[-1] == b"missing":
            result[spec] = None
            continue
        size = int(header[-1])
        result[spec] = r.stdout[offset:offset + size].decode("utf-8", errors="replace")
        offset += size + 1
    return result


def check_overlay_imports(repo, head_rev, target_rev, overlay_desired, overlaid_py, hand_paths=()):
    """Check that Python files in the post-overlay tree import together and no overlaid/dropped file breaks a caller's
    imports or module attribute accesses. -> sorted list of (caller_path, callee_path, detail)."""
    overlaid_py = {p for p in overlaid_py if is_code(p) and p.endswith(".py")}
    if not overlaid_py:
        return []
    hand_set = {p for p in hand_paths if is_code(p) and p.endswith(".py")}

    # Build the post-overlay set of pipeline .py files from target_rev + overlay_desired + hand_set.
    tree_out = _git(repo, "ls-tree", "-r", "-z", "--name-only", target_rev, check=False).stdout
    all_py = {p for p in tree_out.split("\0") if p and is_code(p) and p.endswith(".py")}
    deleted_py = set()
    for p, desired in overlay_desired.items():
        if not (is_code(p) and p.endswith(".py")):
            continue
        if desired is None:
            if p in all_py:
                all_py.discard(p)
                deleted_py.add(p)
        else:
            all_py.add(p)
    for p in hand_set:
        if os.path.isfile(os.path.join(repo, p)):
            all_py.add(p)
            deleted_py.discard(p)

    by_stem = {}
    for p in sorted(all_py):
        by_stem.setdefault(_stem_of(p), []).append(p)
    deleted_by_stem = {}
    for p in sorted(deleted_py):
        deleted_by_stem.setdefault(_stem_of(p), []).append(p)

    # Files whose bytes differ between head_rev and target_rev (not yet checked out when head_rev != target_rev).
    diff_py = set()
    if head_rev and target_rev and head_rev != target_rev:
        diff_out = _git(repo, "diff", "--name-only", "-z", "--no-renames", head_rev, target_rev, check=False).stdout
        diff_py = {p for p in diff_out.split("\0") if p and is_code(p) and p.endswith(".py")}

    # Candidate callers: overlaid files, hand files, head..target changed files, plus worktree files mentioning any
    # overlaid/deleted module stem.
    watch_py = overlaid_py | deleted_py
    stems = sorted({_stem_of(p) for p in watch_py})
    candidates = (overlaid_py - deleted_py) | (hand_set & all_py) | (diff_py & all_py)
    watched_packages = {os.path.dirname(p) + "/" for p in watch_py if p.endswith("/__init__.py")}
    candidates.update(p for p in all_py if any(p.startswith(pkg) for pkg in watched_packages))
    search_paths = sorted(p for p in all_py - candidates if not _is_test_file(p))
    if stems and search_paths:
        grep_args = ["grep", "-l", "-F"]
        for s in stems:
            grep_args += ["-e", s]
        for i in range(0, len(search_paths), 500):
            r = _git(repo, *grep_args, "--", *search_paths[i:i + 500], check=False)
            if r.returncode == 0:
                candidates.update(ln for ln in r.stdout.splitlines() if ln in all_py)

    src_cache = {}
    blob_specs = {}
    for path in all_py:
        if path in hand_set:
            continue
        if path in overlay_desired:
            desired = overlay_desired[path]
            if desired is not None:
                blob_specs[path] = desired.split()[1]
        elif path in diff_py or not os.path.isfile(os.path.join(repo, path)):
            blob_specs[path] = f"{target_rev}:{path}"
    blobs = None

    def read_source(path):
        nonlocal blobs
        if path in src_cache:
            return src_cache[path]
        if path in blob_specs:
            if blobs is None:
                blobs = _read_source_blobs(repo, blob_specs.values())
            text = blobs[blob_specs[path]]
            if text is None and path in overlay_desired:
                raise RuntimeError(f"overlay blob missing: {blob_specs[path]}")
        elif path not in hand_set and path in overlay_desired and overlay_desired[path] is None:
            text = None
        else:
            full = os.path.join(repo, path)
            if os.path.isfile(full):
                with open(full, encoding="utf-8", errors="replace") as fh:
                    text = fh.read()
            else:
                text = None
        src_cache[path] = text
        return text

    exports_cache = {}

    def get_exports(path):
        if path in exports_cache:
            return exports_cache[path]
        src = read_source(path)
        if src is None:
            res = (None, "module missing")
        else:
            try:
                res = (_module_exports(src), None)
            except SyntaxError as e:
                res = (None, f"cannot parse imported module ({e.msg})")
        exports_cache[path] = res
        return res

    # Fast pre-filter for non-overlaid candidates: only parse files with an import/from statement naming a watched stem.
    stem_alt = "|".join(re.escape(s) for s in stems)
    import_hint = re.compile(
        r"(?:^|\n)[ \t]*(?:import|from)[ \t][^\n]*(?:\([^)]*\))?[^\n]*\b(?:" + stem_alt + r")\b"
        r"|from[ \t]+[^\n]+?[ \t]+import[ \t]*\([^)]*\b(?:" + stem_alt + r")\b"
        r"|(?:^|\n)[ \t]*from[ \t]+\.+[ \t]+import\b",
        re.DOTALL,
    ) if stems else None

    problems = set()
    for caller in sorted(candidates):
        if _is_test_file(caller):
            continue
        src = read_source(caller)
        if not src:
            continue
        if caller not in overlaid_py and import_hint is not None and not import_hint.search(src):
            continue
        try:
            imported_mods, attr_refs, deleted_imps = _collect_import_refs(
                caller, src, all_py, by_stem, deleted_py, deleted_by_stem)
        except SyntaxError:
            continue
        for gone in deleted_imps:
            if caller in overlaid_py or gone in watch_py:
                problems.add((caller, gone, "module removed by overlay"))
        bad_callees = set()
        for callee in imported_mods:
            if caller not in overlaid_py and callee not in watch_py:
                continue
            exp, err = get_exports(callee)
            if err is not None:
                problems.add((caller, callee, err))
                bad_callees.add(callee)
        for callee, attr_name, kind in attr_refs:
            if caller not in overlaid_py and callee not in watch_py:
                continue
            if callee in bad_callees:
                continue
            exp, err = get_exports(callee)
            if err is not None:
                problems.add((caller, callee, err))
                bad_callees.add(callee)
                continue
            names, dynamic = exp
            if dynamic or attr_name in names:
                continue
            if callee.endswith("/__init__.py"):
                pkg_dir = os.path.dirname(callee)
                if f"{pkg_dir}/{attr_name}.py" in all_py or f"{pkg_dir}/{attr_name}/__init__.py" in all_py:
                    continue
            detail = f"cannot import name '{attr_name}'" if kind == "import" else f"missing attribute '{attr_name}'"
            problems.add((caller, callee, detail))
    return sorted(problems)


def _alarm_incompatible(repo, root, msg, pointer=None, head=None, say=print):
    """Raise OVERLAY_ALARM_KIND via incident.signal naming both incompatible files. -> error string or None."""
    root = root or rm_root()
    told_path = None
    if not os.environ.get("RM_OPS_WATCH_DIR"):
        if os.environ.get("RM_UNDER_SELFTEST") or os.path.realpath(root) != os.path.realpath("/home/mandrake/rm"):
            told_path = os.path.join(root, "tip-check", "told.jsonl")
            os.makedirs(os.path.dirname(told_path), exist_ok=True)
    rimflow_dir = os.path.join(HERE, "..", "rimflow")
    if rimflow_dir not in sys.path:
        sys.path.insert(0, rimflow_dir)
    import incident
    alarm_text = (f"runner {repo} (pointer {(pointer or '?')[:12]}, head {(head or '?')[:12]}): {msg}")
    try:
        incident.signal({"incident": {"enabled": True}}, OVERLAY_ALARM_KIND, alarm_text, time.time(), path=told_path)
    except (OSError, RuntimeError, ValueError) as e:
        why = f"could not record overlay incompatibility alarm: {e}"
        say("verified_pointer: WARNING: " + why)
        return why
    return None


@dataclass
class Overlay:
    repo: str
    root: str
    head: str
    pointer: str | None
    wanted: dict
    snapshots: dict
    target: dict
    hand: list
    why: str | None
    _checked_sig: tuple | None = field(default=None, init=False, repr=False)

    @property
    def protected(self):
        return self.snapshots.keys()

    def _effective_state(self, effective_hand=None):
        hand_list = list(self.hand if effective_hand is None else effective_hand)
        hand_set = set(hand_list)
        overlay_desired = {}
        overlaid_py = set()
        for rel in self.snapshots:
            if rel in hand_set:
                continue
            entry = self.wanted.get(rel)
            desired = _entry_spec(entry) if entry is not None else self.target.get(rel)
            overlay_desired[rel] = desired
            if entry is not None and is_code(rel) and rel.endswith(".py"):
                overlaid_py.add(rel)
        return overlay_desired, overlaid_py, hand_list

    def verify(self, head_rev=None, effective_hand=None):
        """Pure compatibility check for the post-overlay tree. -> list of (caller, callee, detail)."""
        if self.why:
            return []
        overlay_desired, overlaid_py, hand_list = self._effective_state(effective_hand)
        if not overlaid_py:
            return []
        return check_overlay_imports(
            self.repo, head_rev or self.head, self.head, overlay_desired, overlaid_py, hand_paths=hand_list)

    def check_or_refuse(self, head_rev=None, say=print, effective_hand=None):
        """Verify overlay import compatibility; refuse (recording ok=False, raising an alarm naming both files, and
        raising OverlayRefused) before laying any files if any caller/callee mismatch is found."""
        if self.why:
            return
        overlay_desired, overlaid_py, hand_list = self._effective_state(effective_hand)
        if not overlaid_py:
            return
        sig = (tuple(sorted(overlaid_py)), tuple(sorted(hand_list)),
               tuple(sorted((k, v) for k, v in overlay_desired.items() if is_code(k) and k.endswith(".py"))))
        if self._checked_sig == sig:
            return
        problems = check_overlay_imports(
            self.repo, head_rev or self.head, self.head, overlay_desired, overlaid_py, hand_paths=hand_list)
        if problems:
            parts = [f"{caller} -> {callee}: {detail}" for caller, callee, detail in problems[:5]]
            extra = f" (+{len(problems) - 5} more)" if len(problems) > 5 else ""
            msg = f"overlay files do not import together ({len(problems)} mismatch(es)): " + "; ".join(parts) + extra
            _record_runner(self.repo, self.root, synced_at=_now_iso(), ok=False, rc=1, why=msg)
            _alarm_incompatible(self.repo, self.root, msg, pointer=self.pointer, head=self.head, say=say)
            say(f"verified_pointer: REFUSED: {msg}")
            raise OverlayRefused(msg)
        self._checked_sig = sig

    def apply(self, say=print):
        if self.why:
            _record_runner(self.repo, self.root, synced_at=_now_iso(), ok=False, rc=None, why=self.why)
            say(f"verified_pointer: {self.why}: the clone runs HEAD's code")
            return 0, self.why
        if _git(self.repo, "rev-parse", "HEAD").stdout.strip() != self.head:
            raise RuntimeError("HEAD moved while applying the runner overlay. Re-run sync.")
        path = _overlay_path(self.repo)
        laid, before, pending = {}, {}, {}
        transitions = {}
        for rel, snapshot in self.snapshots.items():
            entry = self.wanted.get(rel)
            desired = _entry_spec(entry) if entry is not None else self.target.get(rel)
            if _file_entry(self.repo, rel) != snapshot:
                self.hand.append(rel)
                continue
            if entry is not None:
                laid[rel] = entry
            if desired != snapshot:
                transitions[rel] = (desired, snapshot)
                if entry is not None:
                    pending[rel] = entry
                head_blob = self.target[rel].split()[1] if rel in self.target else None
                if snapshot:
                    mode, blob = snapshot.split()
                    before[rel] = {"p": blob, "h": head_blob, "mode": mode}
                else:
                    before[rel] = {"p": None, "h": head_blob, "mode": None}
        self.check_or_refuse(head_rev=self.head, say=say, effective_hand=self.hand)
        record = {"pointer": self.pointer, "head": self.head, "at": _now_iso()}
        if transitions:
            # A retry can recognize both the previous file and a replacement already written before an interruption.
            _write_json(path, dict(record, paths={**laid, **before}, pending=pending))
            for rel, (desired, snapshot) in transitions.items():
                _set_file(self.repo, rel, desired, snapshot)
        _write_json(path, dict(record, paths=laid))
        _record_runner(self.repo, self.root, synced_at=_now_iso(), ok=True, pointer=self.pointer, head=self.head,
                       overlaid=len(laid), hand=self.hand[:20], rc=0, why=None)
        if self.hand:
            say("verified_pointer: %d code path(s) changed by a hand are not overlaid: %s"
                % (len(self.hand), ", ".join(self.hand[:5])))
        say("verified_pointer: %s runs the code of %s (%d path(s) overlaid), data of %s"
            % (self.repo, self.pointer[:12], len(laid), self.head[:12]))
        return len(laid), None


def plan_overlay(g, head, target, root=None):
    """Read the intended overlay and the files Git must leave in place. No writes until the branch has moved."""
    root = root or rm_root()
    doc, failure = _read_json(_overlay_path(g.repo))
    if failure and failure != "none yet":
        raise RuntimeError(f"could not read the runner overlay: {failure}")
    previous = _owned_entries(doc)
    pointer = sha(root)
    wanted, why = _wanted(g.repo, pointer, target)
    if why and previous:
        raise RuntimeError(f"{why}; the existing runner overlay stays in place")
    paths = sorted(previous.keys() | wanted.keys())
    old = g.entries(head, paths)
    incoming = old if head == target else g.entries(target, paths)
    snapshots, hand = {}, []
    for path in sorted(paths, key=lambda p: p in RULES_OF):
        if any(c in hand for c in RULES_OF.get(path, ())):
            wanted.pop(path, None)
            if path not in previous:
                continue
        current = _file_entry(g.repo, path)
        entry = wanted.get(path)
        intended = _entry_spec(entry) if entry is not None else incoming.get(path)
        if current != "other" and (current in (old.get(path), intended) or _matches(current, previous.get(path, ()))):
            snapshots[path] = current
        else:
            hand.append(path)
    return Overlay(g.repo, root, target, pointer, wanted, snapshots, incoming, hand, why)


def lay(repo, root=None, say=print):
    """Lay the overlay against the clone's current HEAD. Return the number overlaid and any pointer problem."""
    from seat_sync import Git

    head = _git(repo, "rev-parse", "HEAD").stdout.strip()
    park_hand_paths(repo, head, head, root, say)
    return plan_overlay(Git(repo), head, head, root).apply(say)


def sync(repo, root=None, say=print, runner=subprocess.run):
    """Run seat_sync.py. Return its exit code and last line. A non-zero exit records ok=False with rc and why in runners.json."""
    r = runner([sys.executable, os.path.join(HERE, "seat_sync.py"), "--repo", repo], capture_output=True, text=True,
               timeout=GIT_S * 2, stdin=subprocess.DEVNULL)
    lines = ((r.stdout or "") + (r.stderr or "")).strip().splitlines()
    for ln in lines:
        say(ln)
    last = lines[-1] if lines else "seat_sync said nothing"
    if r.returncode != 0:
        _record_runner(repo, root, ok=False, synced_at=_now_iso(), rc=r.returncode, why=last)
    return r.returncode, last


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_show = sub.add_parser("show")
    p_show.add_argument("clone", nargs="?", default=None)
    for name in ("mark", "unmark", "sync", "lay", "give-back"):
        p = sub.add_parser(name)
        p.add_argument("clone")
    a = ap.parse_args(argv)
    root = rm_root()
    if a.cmd == "show":
        p, why = read(root)
        print("pointer: %s" % (json.dumps(p) if p else why))
        print("tip check reading: %s" % json.dumps(_read_json(os.path.join(root, READING_REL))[0]))
        runners, run_why = _read_json(os.path.join(root, RUNNERS_REL))
        print("runners: %s" % (json.dumps(runners) if not run_why or run_why == "none yet"
                               else "COULD NOT LOOK: %s" % run_why))
        targets = [os.path.realpath(a.clone)] if a.clone else sorted(runners)
        for repo in targets:
            info, err = describe_overlay(repo)
            if err:
                print("overlaid (%s): COULD NOT LOOK: %s" % (repo, err))
            elif not info["paths"]:
                print("overlaid (%s): none" % repo)
            else:
                print("overlaid (%s, pointer %s, head %s): %d path(s):" % (
                    repo, (info["pointer"] or "?")[:12], (info["head"] or "?")[:12], len(info["paths"])))
                for rel, tag in info["paths"]:
                    print("  %s%s" % (rel, " " + tag if tag else ""))
        g, gwhy = guarding(root)
        print("guards: %s (%s)" % ("YES" if g else "NO", gwhy))
        for repo in targets:
            try:
                lag = code_lag(repo, (p or {}).get("sha"))
                print("runs old code (%s): %s" % (repo, "no: the pointer holds every code commit of origin/main"
                      if not lag["first"] else "%d code commit(s) of origin/main wait, the first (%s) for %.0f min"
                      % (lag["commits"], lag["first"][:12], lag["min"])))
            except (OSError, RuntimeError, subprocess.SubprocessError) as e:
                print("runs old code (%s): COULD NOT LOOK: %s" % (repo, e))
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
    except OverlayRefused as e:
        print("verified_pointer: REFUSED: %s" % e)
        return 1
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        print("verified_pointer: COULD NOT LOOK: %s" % e)
        return 3


if __name__ == "__main__":
    sys.exit(main())
