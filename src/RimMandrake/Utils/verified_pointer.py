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

    verified_pointer.py show                  the pointer, the tip check's last reading, the runners, and whether it guards
    verified_pointer.py mark <clone>          make <clone> a runner clone (git config rm.runsVerified true), then sync it
    verified_pointer.py unmark <clone>        give the overlay back and stop
    verified_pointer.py sync <clone>          run seat_sync.py with the overlay (what the units run)
    verified_pointer.py lay|give-back <clone> one half, by hand

Exit: 0 done; 1 refused (the line says why); 3 could not look.
"""
import argparse
import datetime
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

POINTER_REL = os.path.join("tip-check", "pointer.json")
READING_REL = os.path.join("tip-check", "reading.json")
RUNNERS_REL = os.path.join("tip-check", "runners.json")
OVERLAY_FILE = "rm-verified-overlay.json"           # in the runner clone's git dir
MARK_KEY = "rm.runsVerified"
HAND_PARK = "rm-dirty-parked-hand"                  # in the runner clone's git dir: a hand's bytes, kept (park_hand_paths)
CODE_DIRS = ("src/", ".claude/", "infrastructure/githooks/")
CODE_SUFFIXES = (".py", ".sh")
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


def _owned_entries(doc):
    owned = {}
    for entries in (doc.get("paths") or {}, doc.get("pending") or {}):
        for path, entry in entries.items():
            if isinstance(entry, dict) and entry.get("p"):
                owned.setdefault(path, []).append(entry)
    return owned


def _matches(current, entries):
    if current is None or current == "other":
        return False
    mode, blob = current.split()
    # Older records stored only blobs.
    return any(blob == entry["p"] and mode == entry.get("mode", mode) for entry in entries)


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
    revs = [r for r in dict.fromkeys((head, target, sha(root or rm_root()))) if _has_commit(repo, r)]
    hand = []
    for p in dirty:
        current = _file_entry(repo, p)
        if current == "other" or _tree_entry(repo, head, p)[1] is None:
            continue        # a non-file, or a path HEAD lacks: plan_overlay names it a hand path and leaves it
        known = set()
        for rev in revs:
            mode, blob = _tree_entry(repo, rev, p)
            known.add(f"{mode} {blob}" if blob else None)
        if current not in known and not _matches(current, previous.get(p, ())):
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
        pmode, _hmode, pblob, hblob, _status = meta[1:].split()
        if pmode in ("100644", "100755"):
            changed[path] = {"p": pblob, "h": hblob if hblob.strip("0") else None, "mode": pmode}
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

    @property
    def protected(self):
        return self.snapshots.keys()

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
            desired = f"{entry['mode']} {entry['p']}" if entry else self.target.get(rel)
            if _file_entry(self.repo, rel) != snapshot:
                self.hand.append(rel)
                continue
            if entry:
                laid[rel] = entry
            if desired != snapshot:
                transitions[rel] = (desired, snapshot)
                if entry:
                    pending[rel] = entry
                if snapshot:
                    mode, blob = snapshot.split()
                    head_blob = self.target[rel].split()[1] if rel in self.target else None
                    before[rel] = {"p": blob, "h": head_blob, "mode": mode}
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
        intended = f"{entry['mode']} {entry['p']}" if entry else incoming.get(path)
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
