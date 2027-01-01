#!/usr/bin/env python3
"""scratch_reap.py — expire stale scratch clones and agent session dirs so nobody has to tidy them. Dry run by
default; --apply deletes. Anything that exists nowhere else is BUNDLED first, loudly, or the path is skipped.

Owner, 2026-10-18, by card (BUILDUP_BUILD_CLONES_STOP_BREEDING, Q2): "Reaper may delete stale scratch clones?
-> Yes, after 24h, if fully pushed". Owner, 2026-10-31 (SCRATCH_CLONES_BUILD_EXPIRY_NO_ONE_TIDIES): build it fully,
folded into the operating design. Authority for bundle-then-delete: design/RimMandrake/delegation_policy.md §2,
class `leftovers`; the archive root and acts.jsonl are leftovers.py's, so the digest lists every act.
Lesson behind the ledger check: a session scratchpad held the ONLY copy of CRACKEDLANDS_FULL_RENAME_1's three
commits and a hand cleanup deleted it (2026-10-18). Lesson behind inner clones: one bad clone kept a whole session
dir, and 150 GB stood REFUSED behind 15 session dirs.

    scratch_reap.py                 report every candidate: DELETE / ARCHIVE / REFUSE / YOUNG
    scratch_reap.py --apply         act on DELETE and ARCHIVE rows (each re-judged immediately before rmtree)
    scratch_reap.py --json          machine-readable rows
    scratch_reap.py --max-seconds N stop starting deletions N seconds after the run began; the next run takes the rest
                                   this also bounds the per-run TMPDIR sweep and its crash pin removals
    scratch_reap.py --pressure-check  if the root disk is low and no run is recent, start the reaper's unit now

Candidates (never anything else — loose files and other dirs are left alone):
  * a git clone anywhere under /home/mandrake/rm/scratch/** or ~/.seat-tmp/** (a dir holding `.git`), or named in SCRATCH_REAP_CLONES;
  * an agent session dir  ~/.seat-tmp/<SEAT>/claude-*/<project>/<session-uuid>/ . Its inner clones are judged one by
    one, so one bad clone no longer keeps the rest; the session shell goes only when none of its clones is kept.

Verdicts:
  YOUNG    newest mtime or ctime anywhere inside (a session: anywhere in the session) is within the TTL. The TTL is 24 h and
           disk pressure never shortens it. A clone's .git, .git/index, .git/objects/** and .git/info/** do not count:
           a read or a repack is not work in the clone.
  DELETE   old, and nothing in it is missing elsewhere.
  ARCHIVE  old, and it holds a commit the mirror and its own GitHub origin lack (any readable ref, reflog or stash; a local tracking ref proves
           nothing, and a dead one holds nothing; a clone whose bundle is over the cap keeps only the objects GitHub's main
           and tags do not reach, make_residual),
           a dirty or untracked file, ignored files that are not build output, or loose session files: preserve the
           applicable bundle, tar and patches. A tar-only archive must extract with matching bytes before deletion.
           The acts.jsonl receipt records the checks that ran. A commit
           whose author, dates and subject match main but whose content does not is kept as a patch: main's history was
           rewritten once, so old clones hold every commit under another hash, and a whole-history bundle is huge.
  REFUSE   skipped and reported. FAILS CLOSED: anything we cannot read or prove lands here.
           * protected: a seat, dispatch or anchor clone, arena, arena-vet, the replay root, store.git, mirror.git,
             retired-trees, the D: mirror; or a path inside or holding one of those;
           * a live session or process: running cwd, open file, mapping, exe, argv or environment inside it; session
             uuid in a process environment; transcript touched within the TTL. A process of ours we cannot inspect
             holds EVERYTHING;
           * borrowed: objects/info/alternates or a worktree `.git` file elsewhere points into it. An alternates
             file we cannot read holds EVERYTHING;
           * unreadable: any error walking it; git cannot read it; rebase/merge in progress; linked worktree;
             submodule; a nested repo; an assume-unchanged file; over the preserve caps (except a /tmp copy's dirty files,
             tmp_overcap); bundle or restore test failed;
           * a canonical save inside whose exact bytes the mirror does not hold;
           * named by an open item or, within 7 days, by a ledger event, closed item, handoff; or by a systemd unit. A
             clone named only by a done item (is_live.item_state) is not held: its work is proved landed or bundled.

Deletion is pinned: after the re-judgment and preservation the path is renamed aside, a fresh /proc scan and a fresh
walk prove nothing arrived, and only then is it removed; any doubt renames it back. The rename is what closes the gap
a check cannot: nothing new can reach the path once it is gone from under that name.

Stated limits, each a choice: hostile local processes are out of scope (a same-uid process calling itself ssh-agent
and going undumpable is not looked into, and root-owned processes cannot be inspected: they are counted in the record,
and nothing root-owned works in these roots). A borrower that is not running, beneath a dir of ours we cannot list under
/tmp or a reap root, beneath another user's dir outside our trees, or beneath a mounted volume's root-owned lost+found,
is not seen (a running one is, through its cwd; a dir unreadable anywhere else holds everything). Tool caches named in
DISPOSABLE_NAMES are never preserved, whatever they
hold. Hard links are a clone's own: a pinned tree's signature does not follow one out of the tree.
A borrower created in the two minutes between the borrower scan and a removal is not seen. A process whose cwd was
deleted has no repo left to name. An unreadable dir of ours can hide a borrower that is not running. A session of empty
directories and nothing else is not preserved: it holds no bytes and no file names, only directory names; a clone that
is such a husk is not preserved either. Line endings
git normalises (a CRLF under text=auto) read as no change: comparing every worktree file to its blob is too much IO for
an hourly job over hundreds of clones. A process that holds a workspace only through an inotify watch
(no cwd, no open file, no path in argv or environ) is not seen: /proc shows a watch by inode, and a watcher loses nothing
it cannot rebuild. Also stated limits, from the full-file review: a C-quoted line in an alternates file ("\\303...") is read
as written; staging alone (`git rm --cached`) changes only .git/index, which the age of a clone does not count; a ref
that points straight at a blob or tree (`git replace` of a blob) is not a commit and is not preserved. Fixtures named selftest_*, and any dir that holds its own own_dir marker, are disposable by design: a test's own scratch is removed
without a bundle, and a reader that starts inside one within the 20 s of a snapshot is not seen (a bind-mount alias of
a scratch dir likewise). A tmpXXXXXXXX dir with no repo or save in it is Python tempfile residue and goes unpreserved.
An exited thread leader's own cmdline/environ read empty; its workers' copies are not consulted. A clone whose
.git/config points core.worktree elsewhere is judged by git's view of that worktree (nothing here sets one). A ledger
reservation filed in the CORPUS_REFRESH_S before the last look is not seen.

Every run: runs.jsonl (rows), alarms.log (each new refusal once), last_run.json (apply runs: the record ops_watch
alarms on), last_ok_run.json (successful apply runs with no global hold). An unexpected failure exits non-zero,
which fails the unit, which reaches the Conductor (signal_watch).

Env (the selftest uses them): SCRATCH_REAP_ROOTS, _CORPUS, _SCAN, _MIRRORS, _PROTECTED (os.pathsep lists);
SCRATCH_REAP_TTL_HOURS, _STATE, _TRANSCRIPTS, _PRESSURE_GB, _COOLDOWN_MIN, _UNIT; LEFTOVERS_ARCHIVE_ROOT.
SCRATCH_REAP_CLONES names single clones outside the roots (named_clones). SCRATCH_REAP_DISK_PATH selects the filesystem to read. SCRATCH_REAP_KEEP_UNLANDED=1 refuses clones with work
rather than archiving them. SteveDesktop sets both for its work disk and scratch clones.
"""
from __future__ import annotations

import argparse
import bisect
import concurrent.futures as futures
import contextlib
import datetime as dt
import errno
import fcntl
import fnmatch
import glob
import hashlib
import json
import ctypes
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
from contextvars import ContextVar
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402
import is_live  # noqa: E402  (the one "is this thing live?" test: design/specs/2026-12-11-one-live-test)

sys.path.insert(0, str(Path(__file__).resolve().parent))
import progress_guard  # noqa: E402
import leftovers  # noqa: E402  (archive root, canonical marks: one definition, leftovers.py's)

HOME = Path.home()
RM = Path("/home/mandrake/rm")
# The replay root is deliberately NOT a root: it sits under arena, which the brief protects.
# /tmp is a root so a clone or a save there gets the full clone judgment (24 h, bundle unique first); its loose files and
# dirs are sweep_tmp's (TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP).
SEAT_TMP_NAMES = (".seat-tmp", "seat-tmp")      # the second: Guardian's, on its fast disk (SEAT_TMP_ROOT, testcentre_env.sh)
DEFAULT_ROOTS = [RM / "scratch", HOME / ".seat-tmp", Path("/tmp")]
DEFAULT_CORPUS = [RM / "bench"]  # foundry is the retired seat (owner card 2026-11-02); its clone was emptied 2026-11-05
DEFAULT_SCAN = [HOME, Path("/tmp"), Path("/home/mandrake/rm/pulse-deploy")]
PROTECTED = [RM / n for n in ("bench", "pulse-deploy", "dispatch", "anchor", "arena", "arena-vet", "store.git", "mirror.git",
                              "new.git", "retired-trees", "scratch_wallreach_slice")] + [Path("/mnt/d/Luke/dev/RimMandrake")]
UUID = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$")
UUID_ANY = re.compile(rb"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
TOKEN = re.compile(r"[A-Za-z0-9_-]+")
TRANSIENT_FIND = re.compile(r"find: .(.+?).: Cannot allocate memory$")
FIXTURE_RECHECK_S = 20      # a fixture is deleted on a /proc reading no older than this
CTIME_COUNTS = True         # the selftest ages its fixtures with utime, which cannot set a ctime
SYSTEM_PATHS = ("/proc/", "/sys/", "/dev/", "/usr/", "/lib/", "/lib64/", "/bin/", "/sbin/", "/etc/", "/opt/", "/init")
GONE_LENDER = re.compile(r"error: (unable to normalize alternate object path: |object directory .* does not exist; check )")
MOUNTINFO = "/proc/self/mountinfo"
UNIX_SOCKETS = "/proc/net/unix"
# A clone's config may tell git to look less hard than this job must: it answers for the bytes on disk, on this filesystem.
HONEST_STATUS = [w for k in ("core.ignorecase=false", "core.trustctime=true", "core.checkStat=default", "core.fileMode=true",
                                    "core.symlinks=true", "core.ignoreStat=false", "core.fsmonitor=false", "core.untrackedCache=false") for w in ("-c", k)]
GIT_PACK_LIMITS = ["-c", "core.deltaBaseCacheLimit=16m"]
# budget: danger=test fixtures fill /tmp (owner-authority brief, 2026-11-01); ends no work: a fixture this old may go; an open
# budget: one is held by its process
FIXTURE_TTL_S = 24 * 3600   # owner-authority brief 2026-11-01: disposable selftest_* a day old may go
WALK_CAP = 3_000_000        # entries; a tree bigger than this is not aged (REFUSE: too big to age)
DIRTY_CAP = 2 * 1024 ** 3   # dirty/untracked bytes we will tar; more is skipped and reported
BROKEN_CAP = DIRTY_CAP      # a .git no bundle can read is tarred whole, up to this
RESIDUE_CAP = 512 * 1024 ** 2   # a session's loose files
BUNDLE_CAP = 5 * 1024 ** 3
MENTION_DAYS = 7
SELF_ITEMS = ("REAPER_", "SCRATCH_", "OPS_SCRATCH_", "TMP_SCRATCH_", "TMPREAP_")     # the cleaner's own ledger items: their mentions never pin
BLIND_RETRIES = 5
PRESSURE_GB = 340.0         # ops_watch_rules' DISK_TWO_DAYS line, used only when that file cannot be read (pressure_line_gb)
TMP_IDLE_H = 6.0            # owner-authority brief 2026-11-03: a /tmp entry nothing inside was touched in 6 h may go
# The seat TMPDIR backstop (design/specs/2026-12-17-reap-seat-tmp-backstop/boundary.md): a loose entry of
# ~/.seat-tmp/<SEAT> that nothing inside was touched in 72 h may go, as the 3-day age of claude-seat-tmp.conf meant.
# That tmpfiles rule never fired: it counts atime, which every walk of the tree keeps fresh; 58,704 such dirs held
# 16.4 GB on 2026-12-17. The line guards a paused run's TMPDIR that no process holds; 72 h is that rule's own age.
SEAT_TMP_IDLE_H = 72.0
TMP_PRESSURE_GB = 4.0       # the TMP_FULL alarm's lines when ops_watch_rules.json cannot be read; the run starts
TMP_PRESSURE_PCT = 80.0     # TMP_PRESSURE_MARGIN_PCT / _GB before them (tmp_pressure_lines)
TMP_PRESSURE_MARGIN_PCT = 10.0  # OPS_TMP_DRAIN_RESTORE_JVCO: a trigger ON the alarm line drained only after the alarm fired
TMP_PRESSURE_MARGIN_GB = 2.0
TMP_PRESSURE_IDLE_H = 1.0   # under that pressure the idle line drops to this (OPS_TMP_DRAIN_RESTORE_JVCO: 6 h kept 4 GB of
                            # 1-2 h idle mutation copies while /tmp hit 97.5 %); every hold (process, mount, clone) stands
# Never ours to judge, by name: sockets and session dirs of the desktop, ssh, tmux, editors, snaps, the WSL plumbing,
# credential caches, and the CLIs' own per-user trees (claude-<uid> holds live task output). Other users' entries are
# skipped by uid before any name is read.
TMP_PROTECTED = re.compile(r"^(systemd-private-.*|\.X11-unix|\.ICE-unix|\.XIM-unix|\.font-unix|\.Test-unix|tmux-.*|ssh-.*"
                           r"|\.?vscode.*|snap.*|pulse-.*|dbus-.*|\.?wsl.*|claude-.*|codex.*|pyright.*|krb5cc.*|gpg-.*"
                           r"|keyring-.*|runtime-.*|\.lock|.*\.sock|.*\.pid)$")
COOLDOWN_MIN = 30
# budget: danger=the borrower list is stale while the run deletes; ends no work: the list is read again
BORROW_REFRESH_S = 120
BORROW_WALK_SHARE = 0.2     # the borrower find may take at most this share of the time: 40-124 s a walk, every 120 s,
                            # was half of every apply (2026-11-18: 19 rows in 1157 s, 358 deferred)
CHANGED_CAP = 2000          # commits kept as patches; more is refused
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
PIN = re.compile(r"^\.reaping-\d+-")      # a path renamed aside for deletion; a crash leaves one to be judged again
DISPOSABLE_NAMES = {"__pycache__", ".pytest_cache", ".mypy_cache", "node_modules"}     # tool caches by definition
DISPOSABLE_EXACT = {"Transient/codebase_health.html", "Transient/codebase_health.json", "Transient/codebase_health_artifact.html",
                    "Transient/codebase_health_hook.log", "infrastructure/state/codebase_health_last.json",
                    "infrastructure/state/codebase_health_last.json.lock",
                    "infrastructure/state/art/sheets/flyer_gate_selftest.snapshot.json"}     # selftest_flyer_gate writes it
DISPOSABLE_DIRS = ("infrastructure/state/queue/",)     # rendered from the ledger


def env_paths(name: str, default: list[Path]) -> list[Path]:
    v = os.environ.get(name)
    return [Path(x) for x in v.split(os.pathsep) if x] if v is not None else default


def roots() -> list[Path]:
    return env_paths("SCRATCH_REAP_ROOTS", DEFAULT_ROOTS)


def named_clones() -> list[Path]:
    """SCRATCH_REAP_CLONES: clones judged by name, each alone in a folder that is no root (live work stands beside it), with
    what a killed run renamed aside there. Every other hold stands. Guardian 2026-12-27: ~/rmbig/cdr_old, 7.6 GB idle for 5 days."""
    out: list[Path] = []
    for c in env_paths("SCRATCH_REAP_CLONES", []):
        # A last part with * ? or [ names a family (`lander-?`): each clone it matches now, and the next one made.
        family = glob.has_magic(c.name)
        name, parent = c.name if family else glob.escape(c.name), glob.escape(str(c.parent))
        aside = (Path(x) for x in sorted(glob.glob(f"{parent}/.reaping-*-{name}")))
        out += [Path(x) for x in sorted(glob.glob(f"{parent}/{name}"))] if family else [c]
        out += [a for a in aside if fnmatch.fnmatchcase(PIN.sub("", a.name), name)]
    return out


def scan_roots() -> list[Path]:
    dflt = roots() + corpus_roots() if os.environ.get("SCRATCH_REAP_ROOTS") else DEFAULT_SCAN
    return env_paths("SCRATCH_REAP_SCAN", dflt)


def protected() -> list[Path]:
    return PROTECTED + env_paths("SCRATCH_REAP_PROTECTED", [])


def tmp_root() -> Path | None:
    """The /tmp backstop's root: SCRATCH_REAP_TMP, else /tmp on a real run; a test that sets its own roots gets none."""
    v = os.environ.get("SCRATCH_REAP_TMP")
    if v is not None:
        return Path(v) if v else None
    return None if os.environ.get("SCRATCH_REAP_ROOTS") is not None else Path("/tmp")


def seat_tmp_roots() -> list[Path]:
    """Each ~/.seat-tmp/<SEAT> dir under a reap root named .seat-tmp: the seat TMPDIR backstop's roots."""
    out = []
    for r in roots():
        if r.name not in SEAT_TMP_NAMES:
            continue
        try:
            out += sorted(Path(e.path) for e in os.scandir(r) if e.is_dir(follow_symlinks=False))
        except OSError:
            continue
    return out


def seat_tmp_idle_s() -> float:
    return float(os.environ.get("SCRATCH_REAP_SEAT_TMP_IDLE_HOURS", SEAT_TMP_IDLE_H)) * 3600


def corpus_roots() -> list[Path]:
    return env_paths("SCRATCH_REAP_CORPUS", DEFAULT_CORPUS)


def ttl_s() -> float:
    return float(os.environ.get("SCRATCH_REAP_TTL_HOURS", "24")) * 3600


def state_dir() -> Path:
    return Path(os.environ.get("SCRATCH_REAP_STATE",
                               Path(os.environ.get("XDG_STATE_HOME", HOME / ".local" / "state")) / "rm-scratch-reap"))


def origin_mirrors() -> list[Path]:
    return env_paths("SCRATCH_REAP_MIRRORS", [RM / "mirror.git", RM / "store.git"])


def read_objects() -> list[str]:
    """Object dirs every read may use: a --shared clone whose lender lost objects still reads through these, and a
    commit found only here is on the mirror or store by definition."""
    out = []
    for m in origin_mirrors():
        for o in (m / "objects", m / ".git" / "objects"):
            if o.is_dir():
                out.append(str(o))
    return out


_FORMATS: dict[str, str] = {}
_CHILD_TIMES: ContextVar[dict[str, list[float]] | None] = ContextVar("_CHILD_TIMES", default=None)


@contextlib.contextmanager
def child_time(command: str):
    """Measure elapsed time in a synchronous child call, including launch and cleanup on failure."""
    times = _CHILD_TIMES.get()
    if times is None:
        yield
        return
    start = time.perf_counter()
    try:
        yield
    finally:
        times.setdefault(command, []).append(time.perf_counter() - start)


def object_format(repo: Path) -> str:
    """sha1 or sha256, asked of git with no borrowed objects (cached per path). Unreadable reads as sha1, git's default."""
    k = os.path.abspath(repo)
    if k not in _FORMATS:
        env = {k2: v for k2, v in os.environ.items() if not k2.startswith("GIT_") or k2 in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
        try:
            with child_time("git rev-parse"):
                r = subprocess.run(["git", "-C", k, "rev-parse", "--show-object-format"], capture_output=True, text=True,
                                   env=env, timeout=60)
            _FORMATS[k] = r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else "sha1"
        except (subprocess.TimeoutExpired, OSError):
            _FORMATS[k] = "sha1"
    return _FORMATS[k]


# budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of its
# budget: run
def git(repo: Path, *a, stdin: str | None = None, timeout: int = 600) -> subprocess.CompletedProcess:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    # A mirror's objects lend only to a repo of the same object format: sha1 packs read from a sha256 repo log
    # "wrong index v2 file size" / "commit-graph hash version" (MIRROR_PACK_REPAIR_STILL_GRUMBLING, 2026-11-04).
    fmt = object_format(repo)
    ro = [o for o in read_objects() if object_format(Path(o).parent) == fmt]
    if ro:
        env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.pathsep.join(ro)
    try:
        # The --git-dir=.git probe passes a global option before its subcommand.
        command = next((arg for arg in a if not arg.startswith("-")), "")
        with child_time(f"git {command}" if command else "git"):
            r = subprocess.run(["git", "-C", str(repo), *GIT_PACK_LIMITS, *HONEST_STATUS, *a], capture_output=True, env=env, timeout=timeout,
                               input=None if stdin is None else stdin.encode("utf-8", "surrogateescape"))
        return subprocess.CompletedProcess(a, r.returncode, r.stdout.decode("utf-8", "surrogateescape"),
                                           r.stderr.decode("utf-8", "surrogateescape"))     # bytes: text mode eats a \r
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(a, 124, "", "git timed out")


# ---------------------------------------------------------------- cross-pass walk cache
WALK_CACHE_VERSION = 1
_WALK_CACHE: dict | None = None
_WALK_CACHE_DIR: str | None = None
_WALK_CACHE_SEEN_YOUNG: set[str] = set()
_WALK_CACHE_SEEN_EMPTY: set[str] = set()
_WALK_CACHE_SEEN_TMP_EMPTY: set[str] = set()
_WALK_CACHE_SEEN_TMP_WORK: set[str] = set()
_WALK_CACHE_DIRTY = False
_FIXTURE_DIRS_CACHE: tuple[tuple, list[Path]] | None = None
_GUARD_CACHE: tuple[tuple, list[str], list[str]] | None = None


def _reset_walk_cache():
    global _WALK_CACHE, _WALK_CACHE_DIR, _WALK_CACHE_DIRTY, _FIXTURE_DIRS_CACHE, _GUARD_CACHE
    _WALK_CACHE = None
    _WALK_CACHE_DIR = None
    _WALK_CACHE_SEEN_YOUNG.clear()
    _WALK_CACHE_SEEN_EMPTY.clear()
    _WALK_CACHE_SEEN_TMP_EMPTY.clear()
    _WALK_CACHE_SEEN_TMP_WORK.clear()
    _WALK_CACHE_DIRTY = False
    _FIXTURE_DIRS_CACHE = None
    _GUARD_CACHE = None


def _stat_fp(st: os.stat_result) -> list[int]:
    return [st.st_ino, st.st_mtime_ns, st.st_ctime_ns]


def _walk_cache() -> dict:
    """Persistent per-state_dir cache of YOUNG trees, old empty .seat-tmp/<SEAT>/<entry> and /tmp/<entry> dirs,
    and /tmp work witnesses."""
    global _WALK_CACHE, _WALK_CACHE_DIR, _WALK_CACHE_DIRTY
    sd = str(state_dir())
    if _WALK_CACHE is not None and _WALK_CACHE_DIR == sd:
        return _WALK_CACHE
    _WALK_CACHE_DIR = sd
    _WALK_CACHE_SEEN_YOUNG.clear()
    _WALK_CACHE_SEEN_EMPTY.clear()
    _WALK_CACHE_SEEN_TMP_EMPTY.clear()
    _WALK_CACHE_SEEN_TMP_WORK.clear()
    _WALK_CACHE_DIRTY = False
    p = Path(sd) / "walk_cache.json"
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if (isinstance(d, dict) and d.get("version") == WALK_CACHE_VERSION
                and isinstance(d.get("young"), dict) and isinstance(d.get("seat_tmp_empty"), dict)):
            if not isinstance(d.get("tmp_empty"), dict):
                d["tmp_empty"] = {}
            if not isinstance(d.get("tmp_work"), dict):
                d["tmp_work"] = {}
            _WALK_CACHE = d
            return _WALK_CACHE
    except (OSError, ValueError):
        pass
    _WALK_CACHE = {"version": WALK_CACHE_VERSION, "young": {}, "seat_tmp_empty": {}, "tmp_empty": {}, "tmp_work": {}}
    return _WALK_CACHE


def _write_compact_json(p: Path, obj):
    tmp = p.with_name(f".{p.name}.{os.getpid()}.tmp")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, separators=(",", ":"))
    os.replace(tmp, p)


def _save_walk_cache(sd: Path, prune: bool = False):
    global _WALK_CACHE_DIRTY
    if _WALK_CACHE is None or _WALK_CACHE_DIR != str(sd):
        return
    if prune:
        if _WALK_CACHE_SEEN_YOUNG:
            _WALK_CACHE["young"] = {k: v for k, v in _WALK_CACHE["young"].items() if k in _WALK_CACHE_SEEN_YOUNG}
        if _WALK_CACHE_SEEN_EMPTY:
            _WALK_CACHE["seat_tmp_empty"] = {k: v for k, v in _WALK_CACHE["seat_tmp_empty"].items() if k in _WALK_CACHE_SEEN_EMPTY}
        if _WALK_CACHE_SEEN_TMP_EMPTY:
            _WALK_CACHE["tmp_empty"] = {k: v for k, v in _WALK_CACHE["tmp_empty"].items() if k in _WALK_CACHE_SEEN_TMP_EMPTY}
        if _WALK_CACHE_SEEN_TMP_WORK:
            _WALK_CACHE["tmp_work"] = {k: v for k, v in _WALK_CACHE["tmp_work"].items() if k in _WALK_CACHE_SEEN_TMP_WORK}
    try:
        sd.mkdir(parents=True, exist_ok=True)
        _write_compact_json(sd / "walk_cache.json", _WALK_CACHE)
        _WALK_CACHE_DIRTY = False
    except OSError:
        pass


def _young_cached_full(p: Path, now: float, ttl: float) -> tuple[float, int, bool | None] | None:
    """-> (newest, size, keeps_work_or_None) if `p` was judged YOUNG earlier, top stat unchanged, and within `ttl`."""
    try:
        st = os.lstat(p)
    except OSError:
        return None
    if not stat.S_ISDIR(st.st_mode):
        return None
    key = str(p)
    ent = _walk_cache()["young"].get(key)
    if not isinstance(ent, list) or len(ent) not in (5, 6):
        return None
    if ent[0] == st.st_ino and ent[1] == st.st_mtime_ns and ent[2] == st.st_ctime_ns and now - ent[3] < ttl:
        _WALK_CACHE_SEEN_YOUNG.add(key)
        kw = None if len(ent) < 6 or ent[5] is None else bool(ent[5])
        return float(ent[3]), int(ent[4]), kw
    return None


def _young_cached(p: Path, now: float, ttl: float) -> tuple[float, int] | None:
    """-> (newest, size) if `p` was judged YOUNG earlier, its top stat is unchanged, and `newest` is still inside `ttl`."""
    hit = _young_cached_full(p, now, ttl)
    return (hit[0], hit[1]) if hit is not None else None


def _record_young(p: Path, tree: "Tree", keeps: bool | None = None):
    global _WALK_CACHE_DIRTY
    if tree.capped or tree.errors or tree.vanished or tree.newest <= 0:
        return
    try:
        st = os.lstat(p)
    except OSError:
        return
    key = str(p)
    kw = None if keeps is None else (1 if keeps else 0)
    _walk_cache()["young"][key] = [st.st_ino, st.st_mtime_ns, st.st_ctime_ns, tree.newest, tree.size, kw]
    _WALK_CACHE_SEEN_YOUNG.add(key)
    _WALK_CACHE_DIRTY = True


def _seat_tmp_empty_hit(path_str: str, st: os.stat_result) -> list | None:
    """-> cached [ino, mtime_ns, ctime_ns, has_mark] if path_str is an unchanged old empty .seat-tmp/<SEAT>/<entry>."""
    ent = _walk_cache()["seat_tmp_empty"].get(path_str)
    if isinstance(ent, list) and len(ent) == 4 and ent[0] == st.st_ino and ent[1] == st.st_mtime_ns and ent[2] == st.st_ctime_ns:
        _WALK_CACHE_SEEN_EMPTY.add(path_str)
        return ent
    return None


def _record_seat_tmp_empty(path_str: str, st: os.stat_result, has_mark: bool):
    global _WALK_CACHE_DIRTY
    _walk_cache()["seat_tmp_empty"][path_str] = [st.st_ino, st.st_mtime_ns, st.st_ctime_ns, 1 if has_mark else 0]
    _WALK_CACHE_SEEN_EMPTY.add(path_str)
    _WALK_CACHE_DIRTY = True


def _tmp_empty_hit(path_str: str, st: os.stat_result) -> bool:
    """True if path_str is an unchanged >24h empty /tmp/<entry> subtree (no .git, no alternates, no errors)."""
    ent = _walk_cache()["tmp_empty"].get(path_str)
    if isinstance(ent, list) and len(ent) == 3 and ent[0] == st.st_ino and ent[1] == st.st_mtime_ns and ent[2] == st.st_ctime_ns:
        _WALK_CACHE_SEEN_TMP_EMPTY.add(path_str)
        return True
    return False


def _record_tmp_empty(path_str: str, st: os.stat_result):
    global _WALK_CACHE_DIRTY
    _walk_cache()["tmp_empty"][path_str] = [st.st_ino, st.st_mtime_ns, st.st_ctime_ns]
    _WALK_CACHE_SEEN_TMP_EMPTY.add(path_str)
    _WALK_CACHE_DIRTY = True


def _tmp_work_witness_hit(p: Path) -> bool:
    """Verify the cached work witness (a .git entry, bare repo, or uncommitted .rws) inside `/tmp/<entry>` in O(1)."""
    key = str(p)
    tw = _walk_cache()["tmp_work"]
    ent = tw.get(key)
    if not isinstance(ent, list) or len(ent) != 2:
        return False
    kind, witness = ent
    if not isinstance(witness, str):
        return False
    ok = False
    if kind == "git":
        ok = os.path.lexists(witness)
    elif kind == "bare":
        ok = (os.path.isfile(os.path.join(witness, "HEAD"))
              and os.path.isdir(os.path.join(witness, "objects"))
              and os.path.isdir(os.path.join(witness, "refs")))
    elif kind == "save":
        ok = os.path.isfile(witness) and not os.path.islink(witness) and not is_committed_save(Path(witness))
    if ok:
        _WALK_CACHE_SEEN_TMP_WORK.add(key)
        return True
    tw.pop(key, None)
    return False


def _record_tmp_work_witness(p: Path, tree: "Tree"):
    global _WALK_CACHE_DIRTY
    key = str(p)
    ent = None
    if tree.git_witness:
        ent = ["git", tree.git_witness]
    elif tree.bare_witness:
        ent = ["bare", tree.bare_witness]
    else:
        for s in tree.saves:
            if not is_committed_save(Path(s)):
                ent = ["save", s]
                break
    if ent is not None:
        _walk_cache()["tmp_work"][key] = ent
        _WALK_CACHE_SEEN_TMP_WORK.add(key)
        _WALK_CACHE_DIRTY = True


# ---------------------------------------------------------------- discovery
def _is_git_entry(g_path: str, is_dir: bool | None = None) -> bool:
    """Check whether `<dir>/.git` makes `<dir>` a clone, given `.git` is known to exist."""
    if is_dir is None:
        if not os.path.lexists(g_path):
            return False
        if os.path.islink(g_path) or not os.path.isdir(g_path):
            return True
    elif not is_dir:
        return True
    try:
        with os.scandir(g_path) as it:
            return any(e.name in ("HEAD", "objects", "refs") for e in it)
    except OSError:
        return True                 # unreadable stays a candidate, and is refused for it


def is_clone(d: Path) -> bool:
    """A `.git` dir with no repo in it is a selftest's sandbox marker: 1,640 read as refused clones on 2026-11-01."""
    return _is_git_entry(os.path.join(str(d), ".git"))


def find_clones(top: Path, depth: int = 8, prune=None) -> list[Path]:
    """Every git work tree under `top` (top itself included), not descending into a found clone. A dir we cannot
    list is not a hole: walk() reports it and the containing candidate is REFUSED there."""
    out: list[Path] = []

    def walk(d: str, k: int):
        try:
            with os.scandir(d) as it:
                subs: list[str] = []
                for e in it:
                    name = e.name
                    if name == ".git":
                        if _is_git_entry(e.path, e.is_dir(follow_symlinks=False)):
                            out.append(Path(d))
                            return
                    elif k > 0 and e.is_dir(follow_symlinks=False):
                        subs.append(e.path)
        except OSError:
            return
        for s in subs:
            if prune is not None and prune(s):
                continue
            walk(s, k - 1)
    walk(str(top), depth)
    return out


def _is_litter_dir(d: Path) -> bool:
    """True when `d` itself is a selftest fixture selftest_own_dirs.legacy_litter owns."""
    import selftest_own_dirs as O                                      # noqa: PLC0415
    with contextlib.suppress(OSError):
        if O.TMP_NAME.fullmatch(d.name) and O.shaped(d):
            return True
        if O.GIT_NAME.fullmatch(d.name) and O.git_fixture(d, time_child=child_time) is None:
            return True
    return False


def inside_selftest_litter(root: Path, c: Path) -> bool:
    """A clone that is, or sits inside, a selftest fixture selftest_own_dirs.legacy_litter owns (a reaper selftest's
    tmpXXXXXXXX tree, a wallsha256/seedrepo git fixture): not a candidate. Judging its fake clones DELETEd some, which
    restamped the fixture young, so legacy_litter never aged it out and every run re-reported it
    (SEAT_TMP_PRUNE_TESTS_LEFT_LUGGAGE). Only dirs below `root` count: a selftest's own roots sit inside its fixture."""
    for d in [c, *c.parents]:
        if d == root or root not in d.parents:
            break
        if _is_litter_dir(d):
            return True
    return False


def candidates() -> list[tuple[str, Path]]:
    """[(kind, path)]: session dirs, then clones outside any session."""
    cands: list[tuple[str, Path]] = []
    seen: set[Path] = set()
    seen_str: set[str] = set()
    tr = tmp_root()
    tr_str = str(tr) if tr is not None else None
    now = time.time()
    mark_name = own_dirs().MARK
    for r in roots():
        if not r.is_dir():
            continue
        r_str = str(r)
        is_seat_tmp = r.name in SEAT_TMP_NAMES
        sess = glob.glob(str(r / "*" / "claude-*" / "*" / "*")) + glob.glob(str(r / "*" / "claude-*" / "*" / ".reaping-*"))
        for s in sess:                                                 # ~/.seat-tmp/<SEAT>/claude-*/<project>/<uuid>
            p = Path(s)
            if UUID.match(PIN.sub("", p.name)) and p.is_dir() and not p.is_symlink():
                cands.append(("session", p))
                seen.add(p)
                seen_str.add(s)

        # Prune seen sessions, runner-named fixture dirs, selftest litter dirs, and unchanged old empty
        # .seat-tmp/<SEAT>/<entry> dirs BEFORE descending into their subtrees.
        r_depth = r_str.rstrip(os.sep).count(os.sep)

        def _prune(s: str, _r=r, _r_str=r_str, _r_depth=r_depth, _is_st=is_seat_tmp) -> bool:
            if s in seen_str:
                return True
            d_rel = s.count(os.sep) - _r_depth
            base = os.path.basename(s)
            if _is_st and d_rel == 2 and not base.startswith("claude-"):
                try:
                    st = os.lstat(s)
                except OSError:
                    return False
                if _seat_tmp_empty_hit(s, st) is not None:
                    return True
                p = Path(s)
                if runner_named(p) or _is_litter_dir(p):
                    return True
                return False
            if tr_str is not None and _r_str == tr_str and d_rel == 1:
                try:
                    if _tmp_empty_hit(s, os.lstat(s)):
                        return True
                except OSError:
                    pass
                p = Path(s)
                if owner_marked(p) or _is_litter_dir(p):
                    return True
                return False
            if d_rel >= 1 and (base.startswith("tmp") or base.startswith(("wallsha256", "seedrepo"))):
                if _is_litter_dir(Path(s)):
                    return True
            return False

        # For .seat-tmp, inspect each <SEAT>/<entry> individually so newly-scanned >24h non-clone/non-borrower
        # entries can be recorded in seat_tmp_empty for subsequent passes.
        if is_seat_tmp:
            try:
                seat_dirs = [e.path for e in os.scandir(r_str) if e.is_dir(follow_symlinks=False)]
            except OSError:
                seat_dirs = []
            for sd_path in seat_dirs:
                if _is_git_entry(os.path.join(sd_path, ".git")):
                    c = Path(sd_path)
                    if c not in seen and not inside_selftest_litter(r, c) and not in_runner_dir(r, c):
                        cands.append(("clone", c))
                    continue
                try:
                    entries = list(os.scandir(sd_path))
                except OSError:
                    continue
                for e in entries:
                    if not e.is_dir(follow_symlinks=False):
                        continue
                    sp = e.path
                    if sp in seen_str:
                        continue
                    if e.name.startswith("claude-"):
                        for c in find_clones(Path(sp), depth=6, prune=_prune):
                            if not any(s == c or s in c.parents for s in c.parents if s in seen) and c not in seen \
                                    and not inside_selftest_litter(r, c) and not in_runner_dir(r, c):
                                cands.append(("clone", c))
                        continue
                    try:
                        st = e.stat(follow_symlinks=False)
                    except OSError:
                        continue
                    if _seat_tmp_empty_hit(sp, st) is not None:
                        continue
                    p = Path(sp)
                    if runner_named(p) or _is_litter_dir(p):
                        continue
                    found_here = find_clones(p, depth=6, prune=_prune)
                    if found_here:
                        for c in found_here:
                            if not any(s == c or s in c.parents for s in c.parents if s in seen) and c not in seen \
                                    and not inside_selftest_litter(r, c) and not in_runner_dir(r, c):
                                cands.append(("clone", c))
                    elif now - max(touched(st)) >= FIXTURE_TTL_S:
                        # Only cache as empty if it has no clones AND no alternates/git-file borrowers inside.
                        if not _dir_has_git_or_borrower(sp):
                            _record_seat_tmp_empty(sp, st, os.path.isfile(os.path.join(sp, mark_name)))
        else:
            for c in find_clones(r, prune=_prune):
                if not any(s == c or s in c.parents for s in c.parents if s in seen) and c not in seen \
                        and not inside_selftest_litter(r, c) and not in_runner_dir(r, c):
                    cands.append(("clone", c))
        for f in glob.glob(str(r / "*" / "enact_*")):                  # rm/scratch/<SEAT>/enact_*: art.py enact test fixtures
            fp = Path(f)
            if fp.is_dir() and not fp.is_symlink() and not (fp / ".git").exists() and not find_clones(fp):
                cands.append(("fixture", fp))
    have = {p for _, p in cands}
    cands += [("clone", c) for c in dict.fromkeys(named_clones()) if c not in have and is_clone(c)]
    return cands


def _dir_has_git_or_borrower(top: str) -> bool:
    """True if `top` contains any .git entry, alternates file, or unreadable dir (fail closed: do not cache empty)."""
    stack = [top]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    n = e.name
                    if n == ".git" or (n == "alternates" and d.endswith("/objects/info")):
                        return True
                    if e.is_dir(follow_symlinks=False):
                        stack.append(e.path)
        except OSError:
            return True
    return False


# ---------------------------------------------------------------- measurements
def touched(st: os.stat_result) -> tuple:
    """`cp -a` and a tar extract keep old mtimes on a dir made a minute ago; the ctime says when it arrived."""
    return (st.st_mtime, st.st_ctime) if CTIME_COUNTS else (st.st_mtime,)


def own_check_tree(cur: str, top: str) -> bool:
    """`cur` is `<top>/.git/rm-treecheck-<name>`, or one of those inside the `.git` of another: the throwaway checkouts
    ./publish keeps in the clone's own git dir, a second one made inside a kept one included
    (design/specs/2026-11-25-treecheck-kept-tree/boundary.md). Its `.git` is no foreign repo; such trees held 25 GB of
    two clones refused as "a repo nested inside" (incident disk-20261115210535, 2026-11-25 to 2026-11-26)."""
    parts = os.path.relpath(cur, top).split(os.sep)
    if len(parts) % 2 or parts[0] != ".git":
        return False
    return all(a == ".git" and b.startswith("rm-treecheck-") for a, b in zip(parts[::2], parts[1::2]))


class Tree:
    """One walk of a candidate: newest mtime, bytes, unreadable spots, saves, git/bare-repo presence. Never follows symlinks."""

    def __init__(self, d: Path, need_sig: bool = True):
        self.newest, self.size, self.capped, self.errors, self.saves = 0.0, 0, False, [], []
        # An entry gone between its listing and its stat was removed DURING the walk: someone is working in the tree
        # (a selftest's rmtree, 2026-11-05 11:03Z: 106 rows). That is activity, not an unreadable spot.
        self.vanished: list[str] = []
        self.nested: list[str] = []                     # a `.git` below the top: another repo, ignored or not
        self.has_git = False                            # any `.git` entry at top or below (for keeps_work without rewalk)
        self.has_bare = False                           # any dir with HEAD file + objects dir + refs dir
        self.git_witness: str | None = None             # first `.git` path seen (witness for /tmp work cache)
        self.bare_witness: str | None = None            # first bare repo dir seen (witness for /tmp work cache)
        self.top_ctime = 0                              # the pin must see this unmoved: see act
        self.sig = 0                                    # order-free sum over every entry below the top; see signature()
        n = 0
        d_str = str(d)
        top = len(d_str)
        stack: list[tuple[str, os.stat_result | None]] = [(d_str, None)]
        # Reading a clone and upkeep of its object store are not work in it (is_live.upkeep says which paths).
        # One look at sixteen clones on 2026-11-01 made 94 GB a day younger (`git status` rewrites .git/index); the hourly
        # `scratch_clone.py dedupe` repack on SteveDesktop kept six finished job clones of 9 GB at 0.5 h for a day
        # (2026-12-02).
        reads, reads_under = is_live.upkeep(d)
        while stack:
            cur, cur_st = stack.pop()
            try:
                if cur_st is None:
                    cur_st = os.lstat(cur)
                    if cur not in reads and not cur.startswith(reads_under):
                        self.newest = max(self.newest, *touched(cur_st))
                    if cur == d_str:                    # a rename leaves the top's mtime and mode alone, not its ctime
                        self.top_ctime = cur_st.st_ctime_ns
                        if need_sig:
                            self.sig += int.from_bytes(hashlib.sha256(b"top %d %d" % (cur_st.st_mtime_ns, cur_st.st_mode)).digest(), "big")
                it = os.scandir(cur)
            except FileNotFoundError:
                self.vanished.append(cur)
                continue
            except OSError as e:
                self.errors.append(f"{cur}: {e.strerror}")
                continue
            bare_flags = 0                              # bit 1=HEAD file, 2=objects dir, 4=refs dir
            with it:
                for e in it:
                    n += 1
                    if n > WALK_CAP:
                        self.capped = True
                        return
                    try:
                        st = e.stat(follow_symlinks=False)
                        isdir = e.is_dir(follow_symlinks=False)
                    except FileNotFoundError:
                        self.vanished.append(e.path)
                        continue
                    except OSError as x:
                        self.errors.append(f"{e.path}: {x.strerror}")
                        continue
                    if e.path not in reads and not e.path.startswith(reads_under):
                        self.newest = max(self.newest, *touched(st))
                    if need_sig:
                        self.sig += int.from_bytes(hashlib.sha256(os.fsencode(f"{e.path[top:]}\0{st.st_ino}\0{st.st_mode}\0{st.st_size}\0"
                                                   f"{st.st_mtime_ns}\0{st.st_ctime_ns}")).digest(), "big")
                    ename = e.name
                    if ename == ".git":
                        self.has_git = True
                        if self.git_witness is None:
                            self.git_witness = e.path
                        if cur != d_str and not own_check_tree(cur, d_str):
                            self.nested.append(e.path)
                    elif isdir:
                        if ename == "objects":
                            bare_flags |= 2
                        elif ename == "refs":
                            bare_flags |= 4
                    else:
                        if ename == "HEAD":
                            bare_flags |= 1
                    if isdir:
                        stack.append((e.path, st))
                    else:
                        self.size += st.st_size
                        if ename.endswith(".rws"):
                            self.saves.append(e.path)
            if bare_flags == 7:
                self.has_bare = True
                if self.bare_witness is None:
                    self.bare_witness = cur

    def signature(self) -> str:
        """Names, inodes, modes, sizes, mtimes and ctimes of everything below the top; the top's mtime and mode."""
        return f"{self.sig % 2 ** 256:064x}"


def tree_keeps_work(tree: Tree) -> bool:
    """Equivalent to keeps_work(p) using data already collected by Tree(p) (zero second walk)."""
    if tree.has_git or tree.has_bare or tree.errors or tree.capped:
        return True
    return any(not is_committed_save(Path(s)) for s in tree.saves)


_CANON: set[str] | None = None


def canon_save_names() -> set[str]:
    global _CANON
    if _CANON is None:
        _CANON = set()
        for r in corpus_roots():
            _CANON |= set(leftovers.Ctx.canon_save_names(type("C", (), {"repo": str(r), "_canon_saves": None})()))
    return _CANON


def canonical_saves(saves: list[str]) -> list[str]:
    names = canon_save_names()
    base = [(s, os.path.basename(s)) for s in saves]
    return [s for s, b in base if b in names or any(m in b for m in leftovers.CANONICAL_MARKS)]


def mirror_holds(f: Path) -> bool:
    """These exact bytes are a blob the mirror holds. Read from the worktree, so no index flag can hide a change."""
    try:
        st = os.lstat(f)
        if not os.path.isfile(f) or os.path.islink(f):
            return False
        h = hashlib.sha1(f"blob {st.st_size}\0".encode())
        with open(f, "rb") as fh:
            for chunk in iter(lambda: fh.read(1 << 20), b""):
                h.update(chunk)
    except OSError:
        return False
    return any(git(m, "cat-file", "-e", h.hexdigest()).returncode == 0 for m in origin_mirrors())


def unpreserved_canon(c: Path, saves: list[str]) -> list[str]:
    """Canonical saves in clone `c` that exist only here. A checkout of the repo always carries the tracked ones."""
    return [os.path.relpath(s, c) for s in canonical_saves(saves) if not mirror_holds(Path(s))]


NONDUMPABLE = {"systemd", "(sd-pam)", "ssh-agent", "tailscaled"}     # ours by uid, unreadable by design, never an agent session
# tailscaled: the be-child of a Tailscale ssh login runs as us undumpable; the shell under it is its own readable pid


def undumpable_system(base: str) -> bool:
    try:
        return open(f"{base}/comm").read().strip() in NONDUMPABLE
    except OSError:
        return False


_SYSTEM_PIDS: set[str] = set()


def dead(base: str) -> bool:
    """A zombie has let go of its cwd and files yet reads as denied, and a busy machine always has one exiting. A leader
    that exited while its threads run also shows Z and they hold everything, so every thread must be Z."""
    try:
        states = [open(f"{base}/task/{t}/stat", errors="replace").read().rsplit(")", 1)[1].split()[0]
                  for t in os.listdir(f"{base}/task")]
    except (OSError, IndexError):
        return False
    return bool(states) and all(st in ("Z", "X") for st in states)


def _who(base: str) -> str:
    """Name a blind process in the record: comm, state and parent are world-readable."""
    try:
        comm, _, rest = open(f"{base}/stat").read().rpartition(") ")
        return f"{comm.partition('(')[2]!r} {rest.split()[0]} ppid {rest.split()[1]}"
    except (OSError, IndexError):
        return "gone"


def under(keys: list[str], name: str) -> list[int]:
    """Indexes of a sorted key list that are `name` or inside it. Not one run: "/a/b-x" and "/a/b.c" sort between "/a/b"
    and "/a/b/c", so the dir itself and its children are two searches."""
    out = []
    i = bisect.bisect_left(keys, name)
    while i < len(keys) and keys[i] == name:
        out.append(i)
        i += 1
    i = bisect.bisect_left(keys, name + "/")
    while i < len(keys) and keys[i].startswith(name + "/"):
        out.append(i)
        i += 1
    return out


def path_forms(token: str, cwd: str, bare_must_exist: bool = False) -> list[str]:
    """Every absolute path a command-line word or environment value could name, as written (not normalised).

    One function owns the shapes, so a new one is a row in its test table and not another branch in the scan:
    a plain path; relative to the process's cwd; `--repo=/p`, `K=v`; `-I../x` and `-isystem/x`; PATH-like lists split on
    ':' and blanks; a value with a path from its first slash. A bare word (`worker`) names cwd/worker: from argv always,
    from an environment value only if it is there."""
    out: list[str] = []
    for part in [token] + re.split(r"[:\s,;()&|\"'`]+", token):      # a whole value too: a path may hold a blank or a colon
        if not part.strip(":,;()&|\"'` \t\n"):
            continue
        cands = [part]
        if part[:1] in ("@", "+", "<", ">", "!", "%"):       # @response-file, redirections
            cands.append(part[1:])
        option, sep, value = part.partition("=")
        if sep:
            cands.append(value)
        if part[:1] == "-":
            # -isystemscratch/c: the flag's length is unknown, but an explicit value is already covered.
            cands += [part[k:] for k in range(1, len(option) + bool(sep)) if part[k - 1] not in "/-" and part[k] != "/"]
        for pre in ("$HOME", "${HOME}", "~"):                # a shell expands these only after the process was started
            if pre + "/" in part:                         # never bare HOME: naming it would make every home dir a lender walk
                cands += [x.replace(pre + "/", str(HOME) + "/", 1) for x in list(cands) if pre + "/" in x]
        if "/" in part:
            cands.append(part[part.index("/"):])
            m = re.search(r"\.\.?/", part)                 # `-isystem../x`: a relative path glued to a long flag
            if m:
                cands.append(part[m.start():])
        for c in cands:
            if not c:
                continue
            raw = c if c[:1] == "/" else os.path.join(cwd, c)
            if "/" not in c and bare_must_exist and not os.path.lexists(raw):
                continue
            if raw not in out:
                out.append(raw)
    return out


def proc_entries() -> list[str]:
    """The scan's whole world. A selftest narrows it to its own process tree; the reaper never does."""
    return os.listdir("/proc")


class Live:
    """One /proc + transcript snapshot: what is in use right now. Re-taken before each deletion batch."""

    def __init__(self, now: float):
        self.taken = time.time()
        self.paths: list[tuple[str, str]] = []
        self.sessions: set[str] = set()
        self.resolved: dict[str, str] = {}                  # the same few paths recur across hundreds of environments
        self.blind: list[str] = []
        self.other_uid = 0
        self.cwds: set[str] = set()
        self.named: set[str] = set()                    # every place a process names, for the same question
        self._repo_cache: dict[tuple[str, bool], str | None] = {}
        self._lender_seen: set[str] = set()
        cmds = []
        me, uid = os.getpid(), os.getuid()
        for pid in proc_entries():
            if not pid.isdigit() or int(pid) == me:
                continue
            base = f"/proc/{pid}"
            try:
                real_uid = next(int(ln.split()[1]) for ln in open(f"{base}/status") if ln.startswith("Uid:"))
            except (FileNotFoundError, ProcessLookupError, StopIteration, ValueError):
                continue                                        # the process just ended
            except OSError as e:
                self.blind.append(f"pid {pid}: status: {e.strerror}")
                continue
            if real_uid != uid:
                self.other_uid += 1                             # root daemons: unreadable by design, counted
                continue
            try:
                self._read(pid, base, cmds)
            except FileNotFoundError:
                continue
            except ProcessLookupError:
                continue
            except OSError as e:
                # Exempt only what stays unreadable: a forked child still called systemd must get to its exec.
                if pid in _SYSTEM_PIDS and undumpable_system(base):
                    continue
                if self._settles(pid, base, cmds) or dead(base):
                    continue
                if undumpable_system(base):
                    _SYSTEM_PIDS.add(pid)
                else:
                    self.blind.append(f"pid {pid} {_who(base)}: {e.strerror}")
        self.paths.append((os.getcwd(), str(me)))               # this job is a process too, and may stand in a candidate
        self._listeners()
        for cwd in sorted(self.cwds):
            self._lenders(cwd)
        for d in sorted(self.named - self.cwds):        # a path merely named may be anyone's: not seeing into it is not blind
            self._lenders(d, quiet=True)
        self.paths.sort()
        self.keys = [p for p, _ in self.paths]
        self.cmdblob = "\0".join(cmds)
        self.fresh = transcripts_fresh(now)
        if self.fresh is None:
            self.blind.append("transcript tree unreadable")
            self.fresh = {}

    def _listeners(self):
        """A listening socket's owner holds only `socket:[n]`, which names no path, and tar drops the socket. A dead one
        is in no table, so it holds nothing."""
        try:
            with open(UNIX_SOCKETS, errors="surrogateescape") as f:
                for ln in list(f)[1:]:
                    w = ln.rstrip("\n").split(None, 7)
                    if len(w) == 8 and w[7].startswith("/"):
                        self.paths.append((w[7], "a socket"))
        except OSError as e:
            self.blind.append(f"unix sockets: {e.strerror}")

    def _lenders(self, cwd: str, quiet: bool = False):
        """A running clone anywhere keeps what it borrows, even outside the scan roots.

        quiet: cwd is only a directory some process named, so a denial on the way up to a repo says nothing. Once a
        .git is found the rest counts: an unreadable one, or unreadable alternates, stay blind."""
        repo = self._repo_of(cwd.removesuffix(" (deleted)"), quiet)
        if repo is None:
            return
        lender_seen = getattr(self, "_lender_seen", None)
        todo = [os.path.join(repo, "objects")]
        seen: set[str] = set()
        while todo:
            o = todo.pop()
            if o in seen or (lender_seen is not None and o in lender_seen):
                continue
            seen.add(o)
            if lender_seen is not None:
                lender_seen.add(o)
            try:
                text = open(os.path.join(o, "info", "alternates"), errors="surrogateescape").read()
            except FileNotFoundError:
                continue
            except OSError as e:
                self.blind.append(f"alternates of {o}: {e.strerror}")
                continue
            for ln in text.splitlines():
                if ln.strip() and not ln.startswith("#"):
                    if "\0" in ln:                      # torn by an unclean shutdown: realpath raises and the run died
                        self.blind.append(f"alternates of {o}: a line holds a NUL byte")
                        continue
                    t = os.path.realpath(os.path.join(o, ln.strip()))
                    self.paths.append((t, "a live clone borrows it"))
                    todo.append(t)

    def _repo_of(self, cwd: str, quiet: bool = False) -> str | None:
        """The git dir holding objects for a cwd, through a linked worktree's `.git` file. Not knowing is blind."""
        rcache = getattr(self, "_repo_cache", None)
        ck = (cwd, quiet)
        if rcache is not None and ck in rcache:
            return rcache[ck]
        d = cwd
        visited: list[str] = []
        while True:
            if rcache is not None and (d, quiet) in rcache:
                res = rcache[(d, quiet)]
                for v in visited:
                    rcache[(v, quiet)] = res
                return res
            visited.append(d)
            g = os.path.join(d, ".git")
            try:
                if os.path.lexists(g):
                    os.stat(g)
                    break
                os.stat(os.path.join(d, "."))           # lexists swallows a denial; this does not
                if os.path.isfile(os.path.join(d, "HEAD")) and os.path.isdir(os.path.join(d, "objects")):
                    if rcache is not None:
                        for v in visited:
                            rcache[(v, quiet)] = d
                    return d                            # inside a bare repo
            except (FileNotFoundError, NotADirectoryError):
                pass
            except OSError as e:
                if not quiet:
                    self.blind.append(f"cannot see the repo of {cwd}: {e.strerror}")
                if rcache is not None:
                    rcache[ck] = None
                return None
            if os.path.dirname(d) == d:                 # and "//x" never reaches "/"
                if rcache is not None:
                    for v in visited:
                        rcache[(v, quiet)] = None
                return None
            d = os.path.dirname(d)
        if os.path.isdir(g):
            if rcache is not None:
                for v in visited:
                    rcache[(v, quiet)] = g
            return g
        try:
            m = re.match(r"gitdir:\s*(.+)", open(g, errors="surrogateescape").read())
            if not m:
                raise OSError(0, "no gitdir line")
            gd = os.path.join(d, m.group(1).strip())
            try:
                os.stat(gd)
            except FileNotFoundError:
                # The gitdir is not there (a pruned worktree; /home/mandrake/wt_p3 names one in a repo that is gone
                # too), so git reads no objects through it: nothing is borrowed. A process standing there made the scan
                # blind and refused all 69 candidates (2026-11-05 15:01Z). Not blind: the named gitdir itself is held,
                # so any candidate that holds that path (or comes to, in a race with its creation) is kept.
                self.paths.append((os.path.realpath(gd), "the missing gitdir a live worktree names"))
                if rcache is not None:
                    for v in visited:
                        rcache[(v, quiet)] = None
                return None
            try:
                common = os.path.realpath(os.path.join(gd, open(os.path.join(gd, "commondir")).read().strip()))
            except FileNotFoundError:
                common = os.path.realpath(gd)
        except OSError as e:
            self.blind.append(f"{g}: {e.strerror}")
            if rcache is not None:
                rcache[ck] = None
            return None
        self.paths.append((common, "a live worktree's repo"))
        if rcache is not None:
            for v in visited:
                rcache[(v, quiet)] = common
        return common

    def _settles(self, pid: str, base: str, cmds: list[str]) -> bool:
        """A child systemd has forked is undumpable until its exec, so every unit start would otherwise read as a
        blind spot and hold the whole run. Blind means it stays unreadable; retrying costs only when one is found."""
        for _ in range(BLIND_RETRIES):
            time.sleep(0.1)
            try:
                self._read(pid, base, cmds)
                return True
            except (FileNotFoundError, ProcessLookupError):
                return True
            except OSError:
                continue
        return False

    @staticmethod
    def _fds_and_maps(base: str, add):
        for e in os.scandir(f"{base}/fd"):
            try:
                add(os.readlink(e.path))
            except FileNotFoundError:
                pass
        with open(f"{base}/maps", errors="surrogateescape") as f:
            for ln in f:
                i = ln.find("/")
                if i > 0:
                    path = ln[i:].rstrip("\n")
                    add(path)
                    if "\\012" in path:
                        add(path.replace("\\012", "\n"))        # maps writes a newline in a name so

    @staticmethod
    def _tasks(base: str) -> list[str]:
        try:
            return os.listdir(f"{base}/task")
        except OSError:
            return []

    def _add(self, p: str, pid: str):
        if p.startswith("/"):
            self.paths.append((p.removesuffix(" (deleted)"), pid))
            if not p.startswith(SYSTEM_PATHS):
                self.named.add(os.path.dirname(p))
                self.named.add(p.removesuffix(" (deleted)"))    # a directory fd or a variable names the repo itself
                plain = p.removesuffix(" (deleted)")
                real = self.resolved.get(plain) or self.resolved.setdefault(plain, os.path.realpath(plain))
                if real != p:                                   # a shortcut in argv names what it points at
                    self.paths.append((real, pid))
                    self.named.update((real, os.path.dirname(real)))

    def _read(self, pid: str, base: str, cmds: list[str]):
        def add(p: str):
            self._add(p, pid)
        for link in ("cwd", "exe", "root"):
            try:
                t = os.readlink(f"{base}/{link}")
            except FileNotFoundError:
                # a zombie has none; a leader whose main thread exited has none, and its workers still hold theirs
                for tid in self._tasks(base):
                    try:
                        t = os.readlink(f"{base}/task/{tid}/{link}")
                    except OSError:
                        continue
                    if link != "root":
                        add(t)
                    if link == "cwd":
                        self.cwds.add(t)
                continue
            if link != "root":
                add(t)
            if link == "cwd":
                self.cwds.add(t)
        try:
            self._fds_and_maps(base, add)
        except FileNotFoundError:
            for tid in self._tasks(base):                       # an exited leader: its workers' tables are under task/
                try:
                    self._fds_and_maps(f"{base}/task/{tid}", add)
                except OSError:
                    continue
        with open(f"{base}/cmdline", "rb") as f:
            argv = f.read()
        cmds.append(argv.replace(b"\0", b" ").decode("utf-8", "surrogateescape"))
        try:
            cwd = os.readlink(f"{base}/cwd")
        except FileNotFoundError:
            cwd = next((os.readlink(f"{base}/task/{t}/cwd") for t in self._tasks(base)
                        if os.path.lexists(f"{base}/task/{t}/cwd")), "/")      # an exited leader: a worker's cwd, else the root
        for a in argv.split(b"\0"):
            self._name_token(a.decode("utf-8", "surrogateescape"), cwd, pid, False)
        with open(f"{base}/environ", "rb") as f:
            env = f.read()
        self.sessions.update(m.decode() for m in UUID_ANY.findall(env))
        for kv in env.split(b"\0"):
            self._name_token(kv.partition(b"=")[2].decode("utf-8", "surrogateescape"), cwd, pid, True)

    def _name_token(self, token: str, cwd: str, pid: str, bare_must_exist: bool):
        """Record every place one argv word or environment value could name. The only reader of path shapes."""
        for raw in path_forms(token, cwd, bare_must_exist):
            norm = os.path.normpath(raw)
            self._add(norm, pid)
            real = self.resolved.get(raw) or self.resolved.setdefault(raw, os.path.realpath(raw))   # once a snapshot:
            if real != norm:
                self._add(real, pid)    # a link before the `..` means normpath named the wrong dir; 25k uncached calls were 5 s

    def users(self, p: Path) -> list[str]:
        t = str(p)
        out = []
        unpinned = str(p.with_name(PIN.sub("", p.name)))  # a crash's pin must not hide who the path belongs to
        for name in sorted({t, os.path.realpath(t), unpinned}):     # /proc reports resolved paths; argv and env may not
            for i in under(self.keys, name):
                out.append(f"pid {self.paths[i][1]} uses {self.keys[i]}")
                if len(out) >= 3:
                    break
            if name in self.cmdblob:
                out.append("a running command line names it")
        for part in (PIN.sub("", q) for q in p.parts):
            if UUID.match(part):
                if part in self.sessions:
                    out.append(f"live session {part}: a running process carries it")
                if part in self.cmdblob:
                    out.append(f"live session {part}: a running command line names it")
                if part in self.fresh:
                    out.append(f"live session {part}: transcript touched within the TTL")
        return out


def transcript_roots() -> list[Path]:
    cfg = Path(os.environ.get("CLAUDE_CONFIG_DIR", HOME / ".claude"))
    return env_paths("SCRATCH_REAP_TRANSCRIPTS", [cfg / "projects"])


def _raise(e: OSError):
    if not isinstance(e, FileNotFoundError):         # gone mid-walk is an ended process's tidying; the rest is blindness
        raise e


def newest_jsonl(top: str) -> float:
    t = 0.0
    for dp, _, fns in os.walk(top, onerror=_raise):
        for n in fns:
            if n.endswith(".jsonl"):
                t = max(t, os.lstat(os.path.join(dp, n)).st_mtime)
    return t


def transcripts_fresh(now: float) -> dict[str, float] | None:
    """{session uuid: newest transcript mtime} for transcripts inside the TTL (a subagent's counts); None = blind."""
    out: dict[str, float] = {}
    ttl = ttl_s()
    try:
        for r in transcript_roots():
            for proj in os.scandir(r):
                if not proj.is_dir(follow_symlinks=False):
                    continue
                for e in os.scandir(proj.path):
                    name = e.name.removesuffix(".jsonl")
                    if not UUID.match(name):
                        continue
                    t = e.stat(follow_symlinks=False).st_mtime
                    if e.is_dir(follow_symlinks=False):
                        t = max(t, newest_jsonl(e.path))
                    if now - t < ttl:
                        out[name] = t
    except OSError:
        return None
    return out


_ORIG_PROGRESS_RUN = progress_guard.run
_BORROWS_PRUNE_HOME = frozenset({
    ".cache", ".gemini", ".claude", ".claude-accounts", ".codex", ".codex_workers", ".local",
    ".npm", ".nuget", ".dotnet", ".venvs", ".platformio", ".bun", ".fiftyone",
    ".nv", ".rembg", ".templateengine", ".hestia-browser", "ComfyUI", "walled",
})
_BORROWS_PRUNE_GIT_SUB = frozenset({"logs", "refs", "hooks", "rr-cache"})
_HEX_CHARS = frozenset("0123456789abcdef")
# The borrower walk reads on its own thread while the disk answers at once, and hands directories to WALK_THREADS readers
# while reads wait for the disk. One reader was 3,366 s of a 3,381 s run on Guardian's hard disk (34 s of processor), and
# 16 read a tree there 5 times as fast; on Archmagi's NVMe 16 readers took 85 s and 163 s of processor against 20 s and
# 18 s for one (both 2026-12-31). The disk is timed again after every WALK_BURST directories.
WALK_THREADS = 16
WALK_PROBE = 16             # reads timed on the walk's own thread
WALK_SLOW_S = 0.002         # their mean from which the disk is slow
WALK_CLIP_S = 0.02          # one read counts at most this much, so one stall does not make a fast disk slow
WALK_BURST = 2000           # directories the readers take before the disk is timed again


def _read_dir(d: str, tracked: bool) -> tuple:
    """One directory of the borrower walk -> (its lstat when tracked, the entries), each an
    OSError instead when it could not be read."""
    dst = None
    if tracked:
        try:
            dst = os.lstat(d)
        except OSError as e:
            dst = e
    try:
        with os.scandir(d) as it:
            return dst, list(it)
    except OSError as e:
        return dst, e


def _warm_stat(entry) -> None:
    """DirEntry keeps its stat: read it on a worker thread, so the walk does not wait for each one in turn."""
    try:
        entry.stat(follow_symlinks=False)
    except OSError:
        pass


class Borrows:
    """Who points into whom: every objects/info/alternates and every `.git` FILE in the scan roots. An unreadable
    one means we no longer know what must stay, so `hold` stops every deletion."""

    @staticmethod
    def _walk(tops: list[str]) -> tuple[int, bytes, list[str]]:
        """Fast os.scandir borrower walk: skips git working trees without .gitmodules, git internal subdirs,
        tool caches under HOME, and unchanged >24h empty .seat-tmp/<SEAT>/<entry> subtrees. On a slow disk WALK_THREADS
        directories are read at once; what is found in one does not depend on the order they are read in."""
        with child_time("find"):
            if progress_guard.run is not _ORIG_PROGRESS_RUN:
                p = progress_guard.run(["find", *tops, "(", "-path", "*.git/objects/[0-9a-f][0-9a-f]", "-o", "-path", "*.git/objects/pack",
                                        ")", "-prune", "-o", "(", "-path", "*/objects/info/alternates", "-o", "(", "-name", ".git",
                                        "-type", "f", ")", ")", "-print0"], text=False)
                return p.returncode, p.stdout, [ln for ln in p.stderr.decode("utf-8", "replace").splitlines() if ln.strip()]
            home_real = os.path.realpath(str(HOME))
            tr = tmp_root()
            tr_str = str(tr) if tr is not None else None
            my_uid = os.getuid()
            hits: list[bytes] = []
            errs: list[str] = []
            now = time.time()
            mark_name = own_dirs().MARK
            # Track active .seat-tmp/<SEAT>/<entry> and /tmp/<entry> subtrees so untouched >24h empty ones are cached.
            # Each stack item is (dir_path, tracker_or_None). A tracker is [has_hit_or_err] or [has_hit_or_err, max_ts].
            stack: list[tuple[str, list | None]] = []
            trackers: list[tuple[str, os.stat_result, list]] = []
            tmp_trackers: list[tuple[str, os.stat_result, list]] = []
            for t in tops:
                stack.append((t, None))

            pool: list = []         # the readers, made at the first slow reading
            slow = [False]

            def listings():
                while stack:
                    spent, read = 0.0, 0
                    while stack and read < WALK_PROBE:
                        d, trk = stack.pop()
                        began = time.perf_counter()
                        got = _read_dir(d, trk is not None and len(trk) == 2)
                        spent += min(time.perf_counter() - began, WALK_CLIP_S)
                        read += 1
                        yield (d, trk, *got)
                    slow[0] = read == WALK_PROBE and spent / read >= WALK_SLOW_S
                    if not slow[0]:
                        continue
                    if not pool:
                        pool.append(futures.ThreadPoolExecutor(WALK_THREADS))
                    pending: dict = {}
                    sent = 0
                    while pending or (stack and sent < WALK_BURST):
                        while stack and sent < WALK_BURST and len(pending) < WALK_THREADS * 2:
                            d, trk = stack.pop()
                            pending[pool[0].submit(_read_dir, d, trk is not None and len(trk) == 2)] = (d, trk)
                            sent += 1
                        ready, _ = futures.wait(pending, return_when=futures.FIRST_COMPLETED)
                        for f in ready:
                            d, trk = pending.pop(f)
                            yield (d, trk, *f.result())

            for d, trk, dst, entries in listings():
                if trk is not None and len(trk) == 2:
                    if isinstance(dst, OSError):
                        trk[0] = True
                    else:
                        trk[1] = max(trk[1], *touched(dst))
                if isinstance(entries, FileNotFoundError):
                    continue
                if isinstance(entries, OSError):
                    if trk is not None:
                        trk[0] = True
                    errs.append(f"find: '{d}': {entries.strerror}")
                    continue
                has_git_dir = False
                has_gitmodules = False
                is_info = d.endswith("/objects/info")
                for e in entries:
                    n = e.name
                    if n == ".git":
                        if trk is not None:
                            trk[0] = True
                        try:
                            if e.is_dir(follow_symlinks=False):
                                has_git_dir = True
                            elif not os.path.islink(e.path) and os.path.isfile(e.path):
                                hits.append(os.fsencode(e.path))
                        except OSError:
                            hits.append(os.fsencode(e.path))
                    elif n == ".gitmodules":
                        has_gitmodules = True
                    elif n == "alternates" and is_info:
                        if trk is not None:
                            trk[0] = True
                        hits.append(os.fsencode(e.path))
                if has_git_dir and not has_gitmodules:
                    # Inside a git clone without submodules, only .git/ holds alternates, worktrees, modules, treechecks.
                    stack.append((os.path.join(d, ".git"), trk))
                    continue
                base_d = os.path.basename(d)
                parent_d = os.path.dirname(d)
                is_home = os.path.realpath(d) == home_real if d == str(HOME) else False
                is_seat_dir = os.path.basename(parent_d) in SEAT_TMP_NAMES
                is_tmp_dir = tr_str is not None and d == tr_str
                is_git = base_d == ".git" or base_d.endswith(".git")
                is_objs = base_d == "objects"
                if slow[0] and trk is None and (is_seat_dir or is_tmp_dir):
                    list(pool[0].map(_warm_stat, entries))
                for e in entries:
                    try:
                        if not e.is_dir(follow_symlinks=False):
                            continue
                    except OSError:
                        continue
                    n = e.name
                    if n in DISPOSABLE_NAMES:
                        continue
                    if is_home and n in _BORROWS_PRUNE_HOME:
                        continue
                    if is_git and n in _BORROWS_PRUNE_GIT_SUB:
                        continue
                    if is_objs and (n == "pack" or (len(n) == 2 and n[0] in _HEX_CHARS and n[1] in _HEX_CHARS)):
                        continue
                    if is_seat_dir and trk is None and not n.startswith("claude-"):
                        try:
                            st = e.stat(follow_symlinks=False)
                        except OSError:
                            stack.append((e.path, None))
                            continue
                        if _seat_tmp_empty_hit(e.path, st) is not None:
                            continue
                        if now - max(touched(st)) >= FIXTURE_TTL_S:
                            sub_trk = [False]               # becomes True if any .git, alternates, or OSError is met
                            trackers.append((e.path, st, sub_trk))
                            stack.append((e.path, sub_trk))
                            continue
                    if is_tmp_dir and trk is None:
                        try:
                            st = e.stat(follow_symlinks=False)
                        except OSError:
                            stack.append((e.path, None))
                            continue
                        if st.st_uid == my_uid:
                            if _tmp_empty_hit(e.path, st):
                                continue
                            top_ts = max(touched(st))
                            if now - top_ts >= FIXTURE_TTL_S:
                                sub_trk = [False, top_ts]   # tracks [has_git_or_alt_or_err, max_subtree_dir_ts]
                                tmp_trackers.append((e.path, st, sub_trk))
                                stack.append((e.path, sub_trk))
                                continue
                    stack.append((e.path, trk))
            for readers in pool:
                readers.shutdown()
            for sp, st, sub_trk in trackers:
                if not sub_trk[0]:
                    _record_seat_tmp_empty(sp, st, os.path.isfile(os.path.join(sp, mark_name)))
            for tp, st, sub_trk in tmp_trackers:
                if not sub_trk[0] and now - sub_trk[1] >= FIXTURE_TTL_S:
                    _record_tmp_empty(tp, st)
            out = b"\0".join(hits) + (b"\0" if hits else b"")
            return (1 if errs else 0), out, errs

    def __init__(self):
        self.taken = time.time()
        self.hold: list[str] = []
        self.blind: list[str] = []
        self.pairs: list[tuple[str, str]] = []
        self.keys: list[str] = []
        pairs: list[tuple[str, str]] = []
        tops = [str(r) for r in scan_roots() if r.exists()]
        # Git's own loose objects and packs hold no borrower: skipping them turns a walk that outran 300 s at idle IO
        # into two minutes. Only inside a *.git directory, so a tree that merely has an objects/ab directory is walked.
        if not tops:
            raise RuntimeError("no scan root exists: the borrower map would be empty")
        try:
            rc, out, lines = self._walk(tops)
            # A drvfs directory answers ENOMEM under load and reads clean a moment later; one such line held every deletion.
            for wait in (0.5, 5, 30):
                again = [m.group(1) for m in (TRANSIENT_FIND.match(ln) for ln in lines) if m]
                if not again:
                    break
                time.sleep(wait)
                lines = [ln for ln in lines if not TRANSIENT_FIND.match(ln)]
                last, more, tail = self._walk(again)
                rc = rc if rc < 0 else last
                out += more
                lines += tail
        except subprocess.TimeoutExpired:
            # A hold, not a crash: the run refuses from here on and still writes its record of what it freed. Only a find
            # that shows no sign of life is ended: the 900 s deadline before it ended a live one at load 30 to 40, and
            # that run (2026-11-24 9:00 AM PST) freed nothing.
            self.hold.append("find hung (%d s with no output and no CPU time): the borrower map is partial"
                             % progress_guard.SILENCE_S)
            return
        for ln in lines:
            if "No such file" in ln:
                continue                        # gone mid-walk is fine
            (self.blind if "Permission denied" in ln and self._harmless(ln) else self.hold).append(ln)
        if rc < 0 or (rc and not lines):
            self.hold.append(f"find ended {rc} with no reason given: the borrower map is partial")
        for raw in out.split(b"\0"):
            if not raw:
                continue
            f = os.fsdecode(raw)
            try:
                text = open(f, errors="surrogateescape").read()
            except FileNotFoundError:
                continue                        # gone since find met it: its repo borrows nothing now
            except OSError as e:
                self.hold.append(f"{f}: {e.strerror}")
                continue
            if f.endswith("/.git"):
                holder = os.path.dirname(f)
                m = re.match(r"gitdir:\s*(.+)", text)
                t = m.group(1).strip() if m else ""
                lines = [t if os.path.isabs(t) else os.path.join(holder, t)] if t else []
            else:
                holder = os.path.dirname(os.path.dirname(os.path.dirname(f)))    # <repo>/objects or <repo>/.git/objects
                base = os.path.dirname(os.path.dirname(f))
                lines = [ln.strip() for ln in text.splitlines() if ln.strip() and not ln.startswith("#")]
                lines = [ln if os.path.isabs(ln) else os.path.join(base, ln) for ln in lines]
                holder = holder.removesuffix("/.git")
            for ln in lines:
                if "\0" in ln:                          # torn by an unclean shutdown: realpath raises and the run died
                    self.hold.append(f"{f}: a line holds a NUL byte")
                    continue
                pairs.append((os.path.realpath(ln), holder))
        pairs.sort()
        self.pairs, self.keys = pairs, [k for k, _ in pairs]

    @staticmethod
    def _harmless(ln: str) -> bool:
        """Another user's dir outside our trees cannot hold our borrower, and one on an ancestor of a live cwd goes
        blind through _lenders. A mounted volume's root-owned lost+found inside our scan roots likewise cannot hold
        our borrower. Ours under a reap root is refused with its candidate, as is /tmp's selftest residue.
        Unreadable anywhere else holds."""
        m = re.search(r"(/.*?)['’]?: Permission denied", ln)
        if not m:
            return False
        rp = Path(m.group(1))
        try:
            st = os.lstat(rp)
        except FileNotFoundError:
            return True                                 # gone since find met it: it holds nothing now
        except OSError:
            return False
        foreign = st.st_uid != os.getuid()
        if foreign:
            if st.st_uid == 0 and stat.S_ISDIR(st.st_mode) and rp.name == "lost+found" and os.path.ismount(rp.parent):
                return True
            return not any(r == rp or r in rp.parents for r in scan_roots() if r != Path("/tmp"))
        return any(r in rp.parents for r in [Path("/tmp"), *roots()])

    def of(self, target: Path) -> list[str]:
        t = os.path.realpath(target)
        out = []
        for i in under(self.keys, t):
            holder = self.pairs[i][1]
            if holder != t and not holder.startswith(t + "/"):
                out.append(f"{holder} borrows objects from it")
        return sorted(set(out))


# ---------------------------------------------------------------- what exists only here
def mirror_tips() -> list[str]:
    """origin/main per each mirror we can read, the first mirror's first (main_keys reads it), then each mirror's tags:
    the proof a commit is pushed even when a clone's refs are stale. mirror.py fetches GitHub's tags; only what GitHub has."""
    global _MIRROR_TIPS
    if _MIRROR_TIPS is None:
        _MIRROR_TIPS = []
        for m in origin_mirrors():
            for ref in ("refs/remotes/origin/main", "refs/heads/main"):
                r = git(m, "rev-parse", "-q", "--verify", ref + "^{commit}")
                if r.returncode == 0:
                    _MIRROR_TIPS.append(r.stdout.strip())
                    break
        for m in origin_mirrors():
            _MIRROR_TIPS.extend(git(m, "for-each-ref", "--format=%(objectname)", "refs/tags/").stdout.split())
    return _MIRROR_TIPS


_MIRROR_TIPS: list[str] | None = None


def true_tip() -> str | None:
    """GitHub's main now, its objects fetched into the first mirror, or None (could not look). Asked once a process, and
    only of the MIRROR's own origin: a clone's origin can be another local clone, so a clone's ref proves no push.
    The fetch names no destination, maps none (--refmap=) and writes no FETCH_HEAD, so no ref of the mirror moves (mirror.py
    owns its sync); the
    objects are read through read_objects(). RIMMANDRAKE_TRUST_LANDED_TIP_MIRROR_LAG_CRIES_UNLANDED: the mirror lagged
    origin by 25 min, and a seat clone at a landed commit rang "14 commit(s) on no remote" (seats incident 2026-12-03)."""
    with _TRUE_TIP_LOCK:
        if "tip" not in _TRUE_TIP:
            _TRUE_TIP["tip"] = _ask_true_tip()
        return _TRUE_TIP["tip"]


def _ask_true_tip() -> str | None:
    ms = origin_mirrors()
    m = ms[0] if ms else None
    if m is None or not m.is_dir():
        return None
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
    env["GIT_TERMINAL_PROMPT"] = "0"     # the mirror's own core.sshCommand (its deploy key) stays: no GIT_SSH_COMMAND here

    def run(*a: str) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run(["git", "-C", str(m), *a], capture_output=True, text=True, env=env,
                                  stdin=subprocess.DEVNULL, timeout=TRUE_TIP_S)
        except (OSError, subprocess.SubprocessError):
            return None
    r = run("ls-remote", "origin", "refs/heads/main")
    line = r.stdout.split() if r is not None and r.returncode == 0 else []
    if len(line) != 2 or line[1] != "refs/heads/main":
        return None
    tip = line[0]
    have = run("cat-file", "-e", tip + "^{commit}")
    if have is None or have.returncode:
        f = run("fetch", "-q", "--no-tags", "--no-write-fetch-head", "--refmap=", "origin", "refs/heads/main")
        have = run("cat-file", "-e", tip + "^{commit}") if f is not None and f.returncode == 0 else None
    return tip if have is not None and have.returncode == 0 else None


# budget: danger=a hung network call holds the restart tidy and the pool watch; evidence=none seen, a hang guard; longest=16s (one measured run, 2026-12-03: ls-remote plus the fetch of a 25-min lag)
TRUE_TIP_S = 300
_TRUE_TIP: dict[str, str | None] = {}
_TRUE_TIP_LOCK = threading.Lock()
_MAIN_KEYS: dict[str, set[str]] | None = None


def _parse_commit_digest_rec(rec: str, b: str) -> tuple[str, str, str] | None:
    head, _, raw = rec.partition(b)
    sha, _, key = head.partition(" ")
    f = raw.lstrip("\0\n").split("\0")
    if not all(f[i].startswith(":") for i in range(0, len(f) - 1, 2)):
        return None                                     # a record not understood must not read as a commit with no changes
    ents = sorted("\0".join((f[i].split()[1], f[i].split()[3], f[i + 1], "")) for i in range(0, len(f) - 1, 2))
    return sha, key, hashlib.sha1("".join(ents).encode("utf-8", "surrogateescape")).hexdigest()


def commit_digests(repo: Path, *args, stdin: str | None = None) -> dict[str, tuple[str, str]] | None:
    """{sha: (author, dates and subject; digest of each changed path's mode, blob and name)}. Reads trees, never blobs.
    NUL ends every field: a path can hold a newline, never a NUL. None = unreadable."""
    a, b = f"<{os.urandom(16).hex()}>", f"<{os.urandom(16).hex()}>"    # a subject or a path may hold any fixed mark
    if stdin is not None:
        r = git(repo, "log", *args, "--no-renames", "--no-abbrev", "--raw", "-z", "--diff-merges=first-parent",
                # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no
                # budget: record of its run
                f"--format={a}%H %at %ct %ae %s{b}", stdin=stdin, timeout=300)
        if r.returncode:
            return None
        out = {}
        for rec in r.stdout.split(a)[1:]:
            parsed = _parse_commit_digest_rec(rec, b)
            if parsed is None:
                return None
            out[parsed[0]] = (parsed[1], parsed[2])
        return out
    # Stream stdout so an 80k-commit mirror walk never buffers hundreds of MB in Python RAM.
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
    env.update(GIT_OPTIONAL_LOCKS="0", GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    fmt = object_format(repo)
    ro = [o for o in read_objects() if object_format(Path(o).parent) == fmt]
    if ro:
        env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.pathsep.join(ro)
    cmd = ["git", "-C", str(repo), *GIT_PACK_LIMITS, *HONEST_STATUS, "log", *args,
           "--no-renames", "--no-abbrev", "--raw", "-z", "--diff-merges=first-parent", f"--format={a}%H %at %ct %ae %s{b}"]
    a_b = a.encode("ascii")
    out: dict[str, tuple[str, str]] = {}
    deadline = time.monotonic() + 300
    with child_time("git log"):
        try:
            proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        except OSError:
            return None
        assert proc.stdout is not None
        buf = b""
        seen_first = False
        try:
            while True:
                if time.monotonic() > deadline:
                    proc.kill()
                    proc.wait()
                    return None
                chunk = proc.stdout.read(65536)
                if not chunk:
                    break
                buf += chunk
                parts = buf.split(a_b)
                if len(parts) > 1:
                    start_i = 0 if seen_first else 1
                    seen_first = True
                    for raw_rec in parts[start_i:-1]:
                        parsed = _parse_commit_digest_rec(raw_rec.decode("utf-8", "surrogateescape"), b)
                        if parsed is None:
                            proc.kill()
                            proc.wait()
                            return None
                        out[parsed[0]] = (parsed[1], parsed[2])
                    buf = parts[-1]
            if seen_first and buf:
                parsed = _parse_commit_digest_rec(buf.decode("utf-8", "surrogateescape"), b)
                if parsed is None:
                    proc.kill()
                    proc.wait()
                    return None
                out[parsed[0]] = (parsed[1], parsed[2])
            rc = proc.wait(timeout=max(1.0, deadline - time.monotonic()))
        except (OSError, subprocess.TimeoutExpired):
            proc.kill()
            proc.wait()
            return None
    return out if rc == 0 else None


MAIN_KEYS_CACHE_VERSION = 1


def _add_main_key(keys: dict[str, tuple[str, ...]], key: str, dig: str):
    cur = keys.get(key)
    if cur is None:
        keys[key] = (dig,)
    elif dig not in cur:
        keys[key] = (*cur, dig)


def _load_main_keys_cache(cache_path: Path, mirror_abs: str) -> tuple[str | None, dict[str, tuple[str, ...]]]:
    try:
        d = json.loads(cache_path.read_text(encoding="utf-8"))
        if (isinstance(d, dict) and d.get("version") == MAIN_KEYS_CACHE_VERSION
                and d.get("mirror") == mirror_abs and isinstance(d.get("tip"), str) and isinstance(d.get("keys"), dict)):
            out: dict[str, tuple[str, ...]] = {}
            for k, v in d["keys"].items():
                if isinstance(v, str):
                    out[k] = (v,)
                elif isinstance(v, list):
                    out[k] = tuple(v)
            return d["tip"], out
    except (OSError, ValueError):
        pass
    return None, {}


def _save_main_keys_cache(cache_path: Path, mirror_abs: str, tip: str, keys: dict[str, tuple[str, ...]]):
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        ser = {k: (v[0] if len(v) == 1 else sorted(v)) for k, v in keys.items()}
        _write_compact_json(cache_path, {"version": MAIN_KEYS_CACHE_VERSION, "mirror": mirror_abs, "tip": tip, "keys": ser})
    except OSError:
        pass


def main_keys() -> dict[str, tuple[str, ...]]:
    """A rewrite of main left old clones holding every commit under another hash. {key: digests on main}: a commit
    with main's key and digest is that commit, on main. An unreadable mirror yields nothing, so nothing is excused.
    A rewrite that also changed author email misses this key; a big clone from one is settled by make_residual."""
    global _MAIN_KEYS
    if _MAIN_KEYS is None:
        _MAIN_KEYS = {}
        tips = mirror_tips()
        if not tips:
            return _MAIN_KEYS
        mirror, tip = origin_mirrors()[0], tips[0]
        mirror_abs = os.path.abspath(mirror)
        cache_path = state_dir() / "main_keys_cache.json"
        cached_tip, cached_keys = _load_main_keys_cache(cache_path, mirror_abs)
        if cached_tip == tip:
            _MAIN_KEYS = cached_keys
            return _MAIN_KEYS
        if cached_tip and git(mirror, "merge-base", "--is-ancestor", cached_tip, tip).returncode == 0:
            delta = commit_digests(mirror, f"{cached_tip}..{tip}")
            if delta is not None:
                for key, dig in delta.values():
                    _add_main_key(cached_keys, key, dig)
                _MAIN_KEYS = cached_keys
                _save_main_keys_cache(cache_path, mirror_abs, tip, _MAIN_KEYS)
                return _MAIN_KEYS
        d = commit_digests(mirror, tip)
        if d is not None:
            for key, dig in d.values():
                _add_main_key(_MAIN_KEYS, key, dig)
            _save_main_keys_cache(cache_path, mirror_abs, tip, _MAIN_KEYS)
    return _MAIN_KEYS


def dead_ref_harmless(ref: str) -> bool:
    """Its object is gone, so walking it can find nothing; what it alone reached may survive, so a clone with one keeps its
    own object store and the names (clone_state, preserve). A tracking ref's name is the remote's. A tag GitHub has by that
    name is a tag that moved: a clone borrowing from a lender that dropped the old object after a history rewrite. Any
    other dead ref is local work we cannot read: a refusal."""
    if ref.startswith("refs/remotes/"):
        return True
    return ref.startswith("refs/tags/") and any(git(m, "show-ref", "-q", "--verify", ref).returncode == 0 for m in origin_mirrors())


def reflog_tips(c: Path) -> tuple[set[str], str | None]:
    tips: set[str] = set()
    logs = c / ".git" / "logs"
    for dp, _, fns in os.walk(logs, onerror=None):
        for n in fns:
            try:
                with open(os.path.join(dp, n), errors="surrogateescape") as f:
                    for ln in f:
                        w = ln.split(None, 2)
                        if len(w) >= 2 and len(w[1]) == 40:     # git keeps an entry's old value alive as well as its new
                            tips.update(x for x in w[:2] if x.strip("0"))
            except OSError as e:
                return tips, f"reflog unreadable: {e.strerror}"
    return tips, None


GITHUB_URL = re.compile(r"(?:git@github\.com:|ssh://git@github\.com/|https://github\.com/)[\w.-]+/[\w.-]+")
# budget: danger=a hung network call holds the cleaner, and the disk fills; evidence=none seen, a hang guard; longest=28s (measured 2026-12-31: every commit of RimMandrake, 103,159 of them, into an empty repo)
GITHUB_PROOF_S = 600
_GITHUB_COMMITS: dict[str, Path | None] = {}


def github_commits(url: str) -> Path | None:
    """A bare repo of our own whose refs/gh/* are every branch and tag of GitHub's `url` now, commits only (43 MB for
    RimMandrake), or None (could not look). Asked once a process. Nothing is borrowed while it fetches, so each commit in
    it came from GitHub. Maintenance is off: with the mirror borrowed, it packed 14 GB of borrowed objects into the
    43 MB repo (2026-12-31). A repo that a fetch fails in is dropped, and the next process makes it again."""
    if url not in _GITHUB_COMMITS:
        repo = state_dir() / "github_proof" / f"{hashlib.sha1(url.encode()).hexdigest()[:12]}.git"
        ok = True
        if not repo.is_dir():
            repo.parent.mkdir(parents=True, exist_ok=True)
            ok = _github_git(repo.parent, "init", "-q", "--bare", str(repo)).returncode == 0
        for k, v in (("gc.auto", "0"), ("maintenance.auto", "false")):
            ok = ok and _github_git(repo, "config", k, v).returncode == 0
        ok = ok and _github_git(repo, "fetch", "-q", "--prune", "--no-tags", "--no-write-fetch-head", "--filter=tree:0", url,
                                "+refs/heads/*:refs/gh/heads/*", "+refs/tags/*:refs/gh/tags/*").returncode == 0
        if not ok:
            shutil.rmtree(repo, ignore_errors=True)
        _GITHUB_COMMITS[url] = repo if ok else None
    return _GITHUB_COMMITS[url]


def _github_git(repo: Path, *a: str, stdin: str = "", lend: Path | None = None, lazy: bool = False) -> subprocess.CompletedProcess:
    """git in the proof repo; `lend` lets one call read a clone's objects, `lazy` lets it fetch a missing tree from GitHub."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_") or k in ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_NO_REPLACE_OBJECTS="1")
    if not lazy:
        env["GIT_NO_LAZY_FETCH"] = "1"
    if lend is not None:
        env["GIT_ALTERNATE_OBJECT_DIRECTORIES"] = os.pathsep.join([str(lend / ".git" / "objects"), *read_objects()])
    try:
        r = subprocess.run(["git", "-C", str(repo), *a], capture_output=True, env=env, timeout=GITHUB_PROOF_S,
                           input=stdin.encode("utf-8", "surrogateescape"))
    except (OSError, subprocess.SubprocessError) as e:
        return subprocess.CompletedProcess(a, 124, "", str(e))
    return subprocess.CompletedProcess(a, r.returncode, r.stdout.decode("utf-8", "surrogateescape"),
                                       r.stderr.decode("utf-8", "surrogateescape"))


def landed_on_github(c: Path, tips: set[str], tags: set[str]) -> bool:
    """True when the clone's own GitHub origin holds everything `tips` reach: each annotated tag in `tags` is a ref there,
    and each commit is reached by a branch or tag there, or has a twin there (author, author time and subject the same, and
    each changed path left with the same mode and bytes: a rebase or `git am` leaves such a pair). The clone is only read,
    and its refs prove nothing. An origin that is no GitHub URL, or anything that cannot be read, is False."""
    got = git(c, "config", "--local", "--get-all", "remote.origin.url").stdout.split("\n")
    url = got[0]
    if got[1:] != [""] or not GITHUB_URL.fullmatch(url) or object_format(c) != "sha1":
        return False
    repo = github_commits(url)
    if repo is None:
        return False
    fe = _github_git(repo, "for-each-ref", "--format=%(objectname)", "refs/gh/")
    held = set(fe.stdout.split())
    if fe.returncode or not held or not tags <= held:
        return False
    nots = "".join(f"^{x}\n" for x in sorted(held))
    r = _github_git(repo, "rev-list", "--stdin", stdin="".join(x + "\n" for x in sorted(tips)) + nots, lend=c)
    if r.returncode:
        return False
    left = set(r.stdout.split())
    if not left:
        return True
    mark = f"<{os.urandom(16).hex()}>"                          # a subject may hold any fixed mark

    def told(*a: str, stdin: str) -> dict[str, str] | None:
        x = _github_git(repo, "log", *a, "--stdin", "-z", f"--format=%H{mark}%at %ae %s", stdin=stdin, lend=c)
        rows = [rec.split(mark, 1) for rec in x.stdout.split("\0") if rec]
        return None if x.returncode or any(len(w) != 2 for w in rows) else {w[0]: w[1] for w in rows}
    mine = told("--no-walk=unsorted", stdin="".join(x + "\n" for x in sorted(left)))
    theirs = told(stdin="".join(x + "\n" for x in sorted(held)))
    if mine is None or theirs is None or set(mine) != left:
        return False
    by_key: dict[str, set[str]] = {}
    for sha, key in theirs.items():
        by_key.setdefault(key, set()).add(sha)
    if any(key not in by_key for key in mine.values()):
        return False
    twins = set().union(*(by_key[key] for key in mine.values()))
    a, b = f"<{os.urandom(16).hex()}>", f"<{os.urandom(16).hex()}>"
    x = _github_git(repo, "log", "--no-walk=unsorted", "--stdin", "--no-renames", "--no-abbrev", "--raw", "-z",
                    "--diff-merges=first-parent", f"--format={a}%H %at{b}", stdin="".join(s + "\n" for s in sorted(left | twins)),
                    lend=c, lazy=True)
    recs = [_parse_commit_digest_rec(rec, b) for rec in x.stdout.split(a)[1:]]
    if x.returncode or any(rec is None for rec in recs):
        return False
    digest = {rec[0]: rec[2] for rec in recs if rec}
    if set(digest) != left | twins:
        return False
    return all(any(digest[t] == digest[sha] for t in by_key[key]) for sha, key in mine.items())


def unique_commits(c: Path, dead: list[str] | None = None) -> tuple[list[str], int, list[str], str | None]:
    """(heads to bundle, commits the mirror lacks, commits like main's with other content, error). Every readable ref,
    HEAD, stash and reflog entry counts. Only the mirror proves a push, and for what the mirror lacks, the clone's own
    GitHub origin (landed_on_github): a local tracking ref is local. A dead ref
    refuses unless dead_ref_harmless, which names it in `dead`; a dangling origin/HEAD is not listed at all."""
    fe = git(c, "for-each-ref", "--format=%(objectname) %(refname)")     # no %(objecttype): one dead ref would kill the list
    said = [x for x in fe.stderr.splitlines() if x.strip() and not GONE_LENDER.match(x)]    # judged elsewhere
    if fe.returncode or said:                           # git warns past a ref it cannot read, and succeeds
        return [], 0, [], f"cannot list refs ({' '.join(said) or fe.stderr.strip()})"
    tips, nots = set(), set(mirror_tips())
    refs = [ln.split(None, 1) for ln in fe.stdout.splitlines()]
    chk = git(c, "cat-file", "--batch-check", stdin="".join(sha + "\n" for sha, _ in refs))
    if chk.returncode:
        return [], 0, [], f"cannot list refs ({chk.stderr.strip()})"
    typ = {w[0]: w[1] for w in (ln.split() for ln in chk.stdout.splitlines()) if len(w) >= 2}
    for sha, ref in refs:
        if typ.get(sha) in ("commit", "tag"):
            tips.add(sha)
        elif typ.get(sha, "missing") == "missing":
            if not dead_ref_harmless(ref):
                return [], 0, [], f"cannot list refs (missing object {sha} for {ref})"
            if dead is not None:
                dead.append(f"{sha} {ref}")
    h = git(c, "rev-parse", "-q", "--verify", "HEAD^{commit}")
    if h.returncode == 0:
        tips.add(h.stdout.strip())
    elif git(c, "symbolic-ref", "-q", "HEAD").returncode:
        return [], 0, [], "HEAD is unreadable"
    logged, err = reflog_tips(c)
    if err:
        return [], 0, [], err
    logged -= tips
    if logged:                               # a reflog line may name a commit gc already took: only live ones count
        chk = git(c, "cat-file", "--batch-check", stdin="\n".join(sorted(logged)) + "\n")
        if chk.returncode:
            return [], 0, [], f"cannot read reflog commits ({chk.stderr.strip()})"
        tips |= {w[0] for w in (ln.split() for ln in chk.stdout.splitlines()) if len(w) >= 2 and w[1] == "commit"}
    if not tips:
        return [], 0, [], None
    r = git(c, "rev-list", "--stdin", stdin="\n".join(sorted(tips) + ["^" + n for n in sorted(nots)]) + "\n")
    if r.returncode:
        return [], 0, [], f"cannot list commits ({r.stderr.strip()})"
    unique = r.stdout.split()
    own_tags = {sha for sha, _ in refs if typ.get(sha) == "tag" and sha not in nots}    # its commit may be pushed; its text is not
    if (unique or own_tags) and landed_on_github(c, tips, own_tags):
        return [], 0, [], None
    if not unique:
        return sorted(own_tags), len(own_tags), [], None
    d = commit_digests(c, "--no-walk=unsorted", "--stdin", stdin="\n".join(sorted(unique)) + "\n")
    if d is None or set(d) != set(unique):
        return [], 0, [], "cannot read the commits the mirror lacks"
    keys = main_keys()
    changed = sorted(x for x, (k, dig) in d.items() if k in keys and dig not in keys[k])
    alone = {x for x, (k, _) in d.items() if k not in keys}
    if not alone:
        return sorted(own_tags), len(own_tags), changed, None
    par = git(c, "rev-list", "--parents", "--no-walk=unsorted", "--stdin", stdin="\n".join(sorted(alone)) + "\n")
    if par.returncode:
        return [], 0, [], f"cannot read parents ({par.stderr.strip()})"
    parents = {w for ln in par.stdout.splitlines() for w in ln.split()[1:]}
    return sorted((alone - parents) | own_tags), len(alone) + len(own_tags), changed, None


def disposable(path: str) -> bool:
    """Ignored is not disposable: only what a build or a hook writes again may go unpreserved."""
    p = path.rstrip("/")
    return (bool(DISPOSABLE_NAMES & set(p.split("/"))) or p.endswith(".pyc") or p in DISPOSABLE_EXACT
            or (path + "/").startswith(DISPOSABLE_DIRS))


def dirty_files(c: Path) -> tuple[list[str], int, int, int, str | None]:
    """(paths that exist, tracked changed, untracked, bytes, error)."""
    st = git(c, "status", "--porcelain=v1", "-z", "--untracked-files=normal", "--ignored=matching")
    if st.returncode:
        return [], 0, 0, 0, f"git status failed ({st.stderr.strip()})"
    recs = st.stdout.split("\0")
    paths, tracked, untracked, size = [], 0, 0, 0
    i = 0
    while i < len(recs):
        x = recs[i]
        i += 1
        if len(x) < 4:
            continue
        code, path = x[:2], x[3:]
        if code[0] in "RC":
            i += 1                           # -z: the old name is the next field
        if code == "!!" and disposable(path):
            continue
        untracked += code in ("??", "!!")
        tracked += code not in ("??", "!!")
        full = c / path
        if os.path.lexists(full):
            paths.append(path)
            t = Tree(full, need_sig=False) if full.is_dir() and not full.is_symlink() else None
            size += t.size if t else os.lstat(full).st_size
    return paths, tracked, untracked, size, None


def lender_gone(dotgit: Path) -> bool:
    """An alternates line naming a dir no longer there, here or in a lender's own alternates (git follows the chain):
    the lender was deleted, and what only it held went with it."""
    todo, seen = [str(dotgit / "objects")], set()
    while todo:
        objs = os.path.realpath(todo.pop())
        if objs in seen:
            continue
        seen.add(objs)
        if not os.path.isdir(objs):
            return True
        try:
            lines = Path(objs, "info", "alternates").read_text(errors="surrogateescape").splitlines()
        except OSError:
            continue
        todo += [os.path.join(objs, x.strip()) for x in lines if x.strip() and not x.startswith("#")]
    return False


def orphan_files(c: Path) -> tuple[list[str], int, int, int, str | None]:
    """dirty_files for a clone whose lender is gone, read without HEAD: its .git whole (refs, index, reflog, its own
    objects), every index entry whose blob no store holds, every file the index does not match, every untracked file
    not disposable. Those bytes are all the clone has that the mirror lacks. Counted as neither tracked nor untracked:
    the index is inside the .git."""
    ls, mod, oth = (git(c, *a) for a in (("ls-files", "-s", "-z"), ("diff-files", "--name-only", "-z"),
                                          ("ls-files", "-z", "--others")))
    if ls.returncode or mod.returncode or oth.returncode:
        return [], 0, 0, 0, "cannot read the index of a clone whose lender is gone"
    ents = [(m.split()[1], p) for m, p in (e.split("\t", 1) for e in ls.stdout.split("\0") if e) if not m.startswith("160000")]
    chk = git(c, "cat-file", "--batch-check", stdin="".join(s + "\n" for s in sorted({s for s, _ in ents})))
    if chk.returncode:
        return [], 0, 0, 0, f"cannot check the index blobs ({chk.stderr.strip()})"
    lost = {ln.split()[0] for ln in chk.stdout.splitlines() if ln.endswith(" missing")}
    idx = {p: s for s, p in ents}
    stat = [p for p in mod.stdout.split("\0") if p in idx and os.path.isfile(c / p) and not os.path.islink(c / p)]
    hashed = git(c, "hash-object", "--no-filters", "--stdin-paths", stdin="".join(p + "\n" for p in stat)) if stat else None
    if hashed is not None and hashed.returncode:
        return [], 0, 0, 0, f"cannot hash the worktree ({hashed.stderr.strip()})"
    same = {p for p, h in zip(stat, hashed.stdout.split() if hashed else []) if idx[p] == h}   # stat-dirty only (touched)
    keep = {p for s, p in ents if s in lost} | (set(mod.stdout.split("\0")) - same) | {
        p for p in oth.stdout.split("\0") if p and not disposable(p)}
    paths = [".git"] + sorted(p for p in keep if p and os.path.lexists(c / p))
    size = Tree(c / ".git", need_sig=False).size + sum(os.lstat(c / p).st_size for p in paths[1:])
    return paths, 0, 0, size, None


def filtered_paths(c: Path, paths_nul: str | None = None) -> list[str]:
    """Tracked paths a content filter stands between: git's status answers for the filtered bytes, not the file. A filter
    is named by an attribute and defined in any config, so the attribute is what is asked. Unreadable counts as filtered."""
    if paths_nul is None:
        listed = git(c, "ls-files", "-z")
        if listed.returncode:
            return ["?"]
        paths_nul = listed.stdout
    attrs = git(c, "check-attr", "-z", "--stdin", "filter", stdin=paths_nul)
    if attrs.returncode:
        return ["?"]
    f = attrs.stdout.split("\0")
    return [f[i] for i in range(0, len(f) - 2, 3) if f[i + 2] not in ("unspecified", "unset")]


def gitlink_files(c: Path, staged_lines: list[str] | None = None) -> list[str]:
    """git steps over the directory of an uninitialised submodule, so a file put there is in nobody's status."""
    out = []
    lines = staged_lines if staged_lines is not None else git(c, "ls-files", "-s", "-z").stdout.split("\0")
    for ln in lines:
        if ln.startswith("160000 "):
            path = ln.split("\t", 1)[1]
            try:
                with os.scandir(c / path) as it:
                    if any(it):
                        out.append(f"the submodule dir {path} holds files git does not look at")
            except (FileNotFoundError, NotADirectoryError):
                pass
            except OSError as e:
                out.append(f"the submodule dir {path}: {e.strerror}")
    return out


_PROVED: set[str] | None = None


def tmp_overcap(c: Path, paths: list[str]) -> dict | None:
    """What a /tmp clone over DIRTY_CAP still owes the archive (TMPREAP_PRUNE_OVERCAP_COPY_STUCK_40_HOURS). /tmp is a tmpfs
    lost at every reboot, so refusing such a copy for its size protected nothing and held the space for good (/tmp/jpre:
    2.2 GB, 40 h of hourly refusals). A file whose exact bytes main or a tag holds is not work and is not kept; of the rest
    the smallest go in first, up to the cap, and what does not fit goes, named in the row. Reaching here already means a
    day idle and no holds (judge_clone). None keeps the refusal: no mirror to vouch for anything, or tracked changes that
    alone pass the cap (a patch of those is not this function's to cut)."""
    global _PROVED
    tr = tmp_root()
    if tr is None or tr not in c.parents:
        return None
    if _PROVED is None:
        _PROVED = proved_objects()      # 10.8 s for 416,687 objects (2026-11-06); a stale set only vouches for less
    if not _PROVED:
        return None
    r = git(c, "ls-files", "-z")
    if r.returncode:
        return None
    index, kept, spare, loose = set(r.stdout.split("\0")), [], DIRTY_CAP, []
    on_main = on_main_bytes = 0

    def judge(path: str):
        nonlocal on_main, on_main_bytes
        full, st = c / path, os.lstat(c / path)
        h = None
        if stat.S_ISREG(st.st_mode):
            try:
                h = hashlib.sha1(b"blob %d\0" % st.st_size)
                with open(full, "rb") as f:
                    while chunk := f.read(1 << 20):
                        h.update(chunk)
            except OSError:
                h = None                # unread is unproved: it is kept, and a tar that cannot read it refuses
        if h is not None and h.hexdigest() in _PROVED:
            on_main += 1
            on_main_bytes += st.st_size
        else:
            loose.append((st.st_size, path))

    try:
        for x in paths:
            if x in index:
                kept.append(x)
                spare -= os.lstat(c / x).st_size
            elif os.path.isdir(c / x) and not os.path.islink(c / x):
                for dp, dns, fns in os.walk(c / x, onerror=_raise):
                    for n in fns + [d for d in dns if os.path.islink(os.path.join(dp, d))]:
                        judge(os.path.relpath(os.path.join(dp, n), c))
            else:
                judge(x)
    except OSError:
        return None
    if spare < 0:
        return None
    dropped, untracked = [], 0
    for size, path in sorted(loose):
        if size <= spare:
            spare -= size
            kept.append(path)
            untracked += 1
        else:
            dropped.append((size, path))
    notes = [f"{c}: /tmp copy over the {human(DIRTY_CAP)} preserve cap: {on_main} file(s), {human(on_main_bytes)}, are blobs main holds"]
    if dropped:
        big = ", ".join(f"{p} ({human(n)})" for n, p in dropped[-5:])
        notes.append(f"{c}: {len(dropped)} file(s) on no mirror did not fit the cap and go unkept: {big}")
    return {"dirty": kept, "untracked": untracked, "notes": notes, "dropped": [p for _, p in dropped]}


def only_directories(top: Path) -> bool:
    """No file, link or anything else but directories inside: no byte and no name that could be lost. Any doubt is False."""
    stack = [str(top)]
    while stack:
        try:
            with os.scandir(stack.pop()) as it:
                for e in it:
                    if not e.is_dir(follow_symlinks=False):
                        return False
                    stack.append(e.path)
        except OSError:
            return False
    return True


def clone_state(c: Path) -> dict:
    """{hard: reasons to skip, soft: reasons to bundle, tips, unique, dirty}."""
    out = {"hard": [], "soft": [], "tips": [], "unique": 0, "dirty": [], "changed": [], "tracked": 0, "corrupt": [],
           "notes": [], "dropped": []}
    hard, soft = out["hard"], out["soft"]
    dotgit = c / ".git"
    if dotgit.is_file() or dotgit.is_symlink():
        hard.append(f"{c}: .git is a file/link (linked worktree or submodule) — its real repo is elsewhere")
        return out
    if git(c, "--git-dir=.git", "rev-parse", "--git-dir").returncode:  # never fall back to an enclosing repo
        if only_directories(c):         # a husk: 918 such stood refused on Guardian (2026-12-31), walked by every run
            out["notes"].append(f"{c}: directories only, no file and no link: nothing to preserve")
            return out
        hard.append(f"{c}: git cannot read it (corrupt or not a repo) — inspect by hand")
        out["corrupt"].append(hard[-1])
        return out
    for m in ("rebase-merge", "rebase-apply", "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG"):
        if (dotgit / m).exists():
            hard.append(f"{c}: a {m} is in progress")
    for sub, what in (("worktrees", "linked worktrees"), ("modules", "submodules")):
        d = dotgit / sub
        try:
            if d.exists() and any(d.iterdir()):
                hard.append(f"{c}: has {what}; a bundle would not carry them")
        except OSError as e:
            hard.append(f"{c}: .git/{sub}: {e.strerror}")
    # Single git ls-files -s -v -z feeds filtered_paths, gitlink_files, and the assume-unchanged/skip-worktree check.
    idx_res = git(c, "ls-files", "-s", "-v", "-z")
    idx_entries = [e for e in idx_res.stdout.split("\0") if e] if idx_res.returncode == 0 else None
    if idx_entries is not None:
        # Each entry is "<tag> <mode> <oid> <stage>\t<path>".
        staged_lines = [e[2:] for e in idx_entries if len(e) > 2]
        paths_nul = "".join(e.split("\t", 1)[1] + "\0" for e in idx_entries if "\t" in e)
    else:
        staged_lines = None
        paths_nul = None
    try:
        lfs = any(fns for _, _, fns in os.walk(dotgit / "lfs", onerror=_raise))
    except OSError as e:
        lfs = True
        hard.append(f"{c}: .git/lfs: {e.strerror}")
    if lfs or (True if idx_entries is None else bool(filtered_paths(c, paths_nul))):
        hard.append(f"{c}: git-lfs or a content filter: a bundle holds the pointers, not the bytes")
    if staged_lines is not None:
        hard.extend(f"{c}: {x}" for x in gitlink_files(c, staged_lines))
    else:
        hard.extend(f"{c}: {x}" for x in gitlink_files(c))
    dead: list[str] = []
    tips, n, changed, err = unique_commits(c, dead)
    orphan = bool(err) and lender_gone(dotgit)
    if orphan:                  # its commits went with the lender; what it holds of its own is kept instead of refused
        out["broken"] = f"lender gone, history unreadable: {err}"
        soft.append(f"{c}: its lender is gone, so its history cannot be read ({err}); kept instead: its .git and "
                    "every file whose bytes the mirror lacks")
    elif err:
        hard.append(f"{c}: {err}")
        out["corrupt"].append(hard[-1])
    elif n:
        out["tips"], out["unique"] = tips, n
        no_remote = "" if git(c, "remote").stdout.strip() else ", no remote at all"
        soft.append(f"{c}: {n} commit(s) on no remote{no_remote}")
    if dead:
        size = Tree(dotgit / "objects", need_sig=False).size
        if size > DIRTY_CAP:
            hard.append(f"{c}: {len(dead)} dead ref(s), and {human(size)} of own objects, over the {human(DIRTY_CAP)} preserve cap")
        else:
            out["dead_refs"] = dead
            soft.append(f"{c}: {len(dead)} dead ref(s): what they alone reached stays in its object store, so that is kept")
    if len(changed) > CHANGED_CAP:
        hard.append(f"{c}: {len(changed)} commits differ from main's under the same author and dates")
    elif changed:
        out["changed"] = changed
        soft.append(f"{c}: {len(changed)} commit(s) with main's author and dates but other content")
    if idx_entries is None:
        hard.append(f"{c}: cannot read the index flags")
        out["corrupt"].append(hard[-1])
    elif any((e[0].islower() or (e[0] == "S" and "\t" in e and os.path.lexists(c / e.split("\t", 1)[1]))) for e in idx_entries):
        hard.append(f"{c}: a file is marked assume-unchanged or skip-worktree, so git status cannot vouch for it")
    paths, tracked, untracked, size, err = orphan_files(c) if orphan else dirty_files(c)
    if err:
        hard.append(f"{c}: {err}")
        out["corrupt"].append(hard[-1])
    else:
        cut = tmp_overcap(c, paths) if size > DIRTY_CAP and not orphan else None
        if cut:
            paths, untracked = cut["dirty"], cut["untracked"]
            out["notes"], out["dropped"] = cut["notes"], cut["dropped"]
        out["dirty"], out["tracked"] = paths, tracked
        if tracked:
            soft.append(f"{c}: {tracked} tracked file(s) changed")
        if untracked:
            soft.append(f"{c}: {untracked} untracked file(s)")
        if size > DIRTY_CAP and not cut:
            hard.append(f"{c}: {human(size)} of dirty files, over the {human(DIRTY_CAP)} preserve cap")
    return out


_CORPUS: list[tuple[str, str]] | None = None
_VOCAB: set[str] | None = None
_CORPUS_AT = 0.0
# budget: danger=an item filed in mid run does not reserve its clone; ends no work: the ledger text is read again
CORPUS_REFRESH_S = 60   # Ctx.refresh rereads changed corpus files older than this: an item filed mid-run reserves its clone

# Incremental streaming corpus cache (used whenever _CORPUS is not manually injected by a test):
# per-file (st_ino, st_mtime_ns, st_size, cut_epoch, lifecycle_dict, retained_lines, tokens_in_lines)
_TS_FAST = re.compile(r'"ts"\s*:\s*"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.\d+)?Z"')
_CORPUS_FILES: dict[str, dict] = {}
_CORPUS_SYNC_STALE = True
_CORPUS_CUT_EPOCH = 0.0
_CORPUS_ROOTS_KEY: tuple | None = None
_CORPUS_TOKEN_INDEX: dict[str, list[tuple[str, str]]] | None = None
_CORPUS_LIFECYCLE: dict | None = None
_CORPUS_ENDED_CACHE: set[str] | None = None
_CORPUS_GEN = 0


def _reset_corpus_cache():
    global _CORPUS_SYNC_STALE, _CORPUS_CUT_EPOCH, _CORPUS_ROOTS_KEY
    global _CORPUS_TOKEN_INDEX, _CORPUS_LIFECYCLE, _CORPUS_ENDED_CACHE, _CORPUS_GEN
    _CORPUS_FILES.clear()
    _CORPUS_SYNC_STALE = True
    _CORPUS_CUT_EPOCH = 0.0
    _CORPUS_ROOTS_KEY = None
    _CORPUS_TOKEN_INDEX = None
    _CORPUS_LIFECYCLE = None
    _CORPUS_ENDED_CACHE = None
    _CORPUS_GEN += 1


def _list_corpus_entries(now: float) -> list[tuple[str, os.stat_result | None, bool]]:
    """List corpus files as [(path, stat_or_None, is_jsonl)], skipping expired items/closed/*.md and handoffs/*.md."""
    entries: list[tuple[str, os.stat_result | None, bool]] = []
    cut_mtime = now - (MENTION_DAYS + 1) * 86400

    def add_dir(d: Path, suffix: str, required: bool = False, skip_old: bool = False):
        try:
            with os.scandir(d) as it:
                for e in it:
                    if not e.name.endswith(suffix):
                        continue
                    try:
                        st = e.stat(follow_symlinks=False)
                    except FileNotFoundError:
                        raise
                    except OSError as exc:
                        raise RuntimeError(f"ledger corpus unreadable: {e.path}: {exc.strerror}") from exc
                    if skip_old and st.st_mtime < cut_mtime:
                        continue
                    entries.append((e.path, st, suffix == ".jsonl"))
        except FileNotFoundError:
            if required:
                raise RuntimeError(f"ledger corpus missing: {d}")
        except OSError as e:
            raise RuntimeError(f"ledger corpus unreadable: {d}: {e.strerror}")

    for cr in corpus_roots():
        st_dir = cr / "infrastructure" / "state"
        ev_single = st_dir / "ledger" / "events.jsonl"
        if ev_single.exists():
            try:
                entries.append((str(ev_single), os.stat(ev_single), True))
            except FileNotFoundError:
                raise
            except OSError as e:
                raise RuntimeError(f"ledger corpus unreadable: {ev_single}: {e.strerror}")
        add_dir(st_dir / "ledger" / "events", ".jsonl", True, skip_old=False)
        add_dir(st_dir / "items", ".md", True, skip_old=False)
        add_dir(st_dir / "items" / "closed", ".md", False, skip_old=True)
        add_dir(st_dir / "handoffs", ".md", False, skip_old=True)
    if not os.environ.get("SCRATCH_REAP_CORPUS"):
        units = HOME / ".config" / "systemd" / "user"
        add_dir(units, ".service", True, skip_old=False)
        for dropin in sorted(glob.glob(str(units / "*.service.d"))):      # WorkingDirectory= may live in a drop-in
            add_dir(Path(dropin), ".conf", False, skip_old=False)
    return entries


def _stream_corpus_file(f: str, is_jsonl: bool, cut_epoch: float, cut_iso: str) -> dict:
    """Stream one corpus file line-by-line: extracts lifecycle events via is_live.lifecycle and retains only recent lines."""
    lc_lines: list[str] = []
    lines: list[str] = []
    try:
        with open(f, encoding="utf-8", errors="replace") as fh:
            if is_jsonl:
                for raw in fh:
                    line = raw.rstrip("\r\n")
                    if not line:
                        continue
                    if is_live.LIFECYCLE.search(line):
                        lc_lines.append(line)
                    # Fast filter: skip retaining lines cleanly dated before cut_iso (fail closed on anything unusual).
                    m_ts = _TS_FAST.search(line)
                    if m_ts and m_ts.group(1) < cut_iso:
                        continue
                    lines.append(line)
            else:
                for raw in fh:
                    line = raw.rstrip("\r\n")
                    if line:
                        lines.append(line)
    except FileNotFoundError:
        raise
    except OSError as e:
        raise RuntimeError(f"ledger corpus unreadable: {f}: {e.strerror}")
    lifecycle = is_live.lifecycle(lc_lines) if lc_lines else {}
    return {"lifecycle": lifecycle, "lines": lines}


def _sync_corpus_cache(now: float):
    """Synchronize incremental corpus cache from disk: reads each unchanged file at most once."""
    global _CORPUS_AT, _CORPUS_SYNC_STALE, _CORPUS_CUT_EPOCH, _CORPUS_ROOTS_KEY, _VOCAB, _ENDED, _LAST
    global _CORPUS_TOKEN_INDEX, _CORPUS_LIFECYCLE, _CORPUS_ENDED_CACHE, _CORPUS_GEN
    roots_key = (tuple(str(r) for r in corpus_roots()), os.environ.get("SCRATCH_REAP_CORPUS"))
    need_cut = now - (MENTION_DAYS + 1) * 86400
    # If a test reset _VOCAB = None, or corpus roots changed, or caller asks about an older `now`, rebuild fresh.
    if _VOCAB is None and _CORPUS_FILES:
        _CORPUS_FILES.clear()
        _CORPUS_SYNC_STALE = True
    if roots_key != _CORPUS_ROOTS_KEY or (_CORPUS_FILES and need_cut < _CORPUS_CUT_EPOCH):
        _CORPUS_FILES.clear()
        _CORPUS_ROOTS_KEY = roots_key
        _CORPUS_CUT_EPOCH = need_cut
        _CORPUS_SYNC_STALE = True
    if not _CORPUS_SYNC_STALE and _CORPUS_TOKEN_INDEX is not None:
        return
    cut_epoch = _CORPUS_CUT_EPOCH or need_cut
    _CORPUS_CUT_EPOCH = cut_epoch
    cut_iso = dt.datetime.fromtimestamp(cut_epoch, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")

    changed = False
    for attempt in (1, 2):
        try:
            entries = _list_corpus_entries(now)
            current_paths: set[str] = set()
            for f, st, is_jsonl in entries:
                current_paths.add(f)
                key = (st.st_ino, st.st_mtime_ns, st.st_size) if st is not None else None
                prev = _CORPUS_FILES.get(f)
                if prev is not None and prev["key"] == key and prev["cut_epoch"] <= cut_epoch:
                    continue
                parsed = _stream_corpus_file(f, is_jsonl, cut_epoch, cut_iso)
                _CORPUS_FILES[f] = {
                    "key": key,
                    "is_jsonl": is_jsonl,
                    "cut_epoch": cut_epoch,
                    "lifecycle": parsed["lifecycle"],
                    "lines": parsed["lines"],
                }
                changed = True
            removed = [f for f in _CORPUS_FILES if f not in current_paths]
            for f in removed:
                del _CORPUS_FILES[f]
                changed = True
            break
        except FileNotFoundError as e:
            if attempt == 2:
                raise RuntimeError(f"ledger corpus unreadable: {e.filename}: {e.strerror}") from e

    if changed or _CORPUS_TOKEN_INDEX is None:
        tok_idx: dict[str, list[tuple[str, str]]] = {}
        lc_merged: dict = {}
        for f, info in _CORPUS_FILES.items():
            for item, pair in info["lifecycle"].items():
                if item not in lc_merged or pair[0] >= lc_merged[item][0]:
                    lc_merged[item] = pair
            for line in info["lines"]:
                seen_toks: set[str] = set()
                for m in TOKEN.finditer(line):
                    t = m.group(0)
                    if t not in seen_toks:
                        seen_toks.add(t)
                        tok_idx.setdefault(t, []).append((f, line))
        _CORPUS_TOKEN_INDEX = tok_idx
        _CORPUS_LIFECYCLE = lc_merged
        _CORPUS_ENDED_CACHE = None
        _ENDED = _LAST = None
        _CORPUS_GEN += 1
    _VOCAB = set(_CORPUS_TOKEN_INDEX)
    _CORPUS_AT = time.time()
    _CORPUS_SYNC_STALE = False


def listed(d: Path, suffix: str, required: bool = False) -> list[str]:
    """The safety evidence in a dir. A required dir that is missing, or any dir we cannot list, stops the run."""
    try:
        with os.scandir(d) as it:
            return [e.path for e in it if e.name.endswith(suffix)]
    except FileNotFoundError:
        if required:
            raise RuntimeError(f"ledger corpus missing: {d}")
        return []
    except OSError as e:
        raise RuntimeError(f"ledger corpus unreadable: {d}: {e.strerror}")


def corpus() -> list[tuple[str, str]]:
    """[(file, text)] of every ledger file, item (live + closed), handoff in each seat clone, and our systemd units."""
    global _CORPUS, _CORPUS_AT, _ENDED, _LAST
    if _CORPUS is None:
        _ENDED = _LAST = None           # built from the corpus: a new read drops them (an id() of a freed list is reused)
        # A file can go between its listing and its read: a probe unit's drop-in removed by its owner (2026-11-25T20:51Z
        # killed the run), an item moved to items/closed/ by its close. Its text may live on under a new name, so the
        # whole corpus is listed and read again, once; a second vanishing, or any other OSError, stops the run.
        for attempt in (1, 2):
            try:
                _CORPUS = _read_corpus()
                break
            except FileNotFoundError as e:
                if attempt == 2:
                    raise RuntimeError(f"ledger corpus unreadable: {e.filename}: {e.strerror}") from e
        _CORPUS_AT = time.time()
    return _CORPUS


def _read_corpus() -> list[tuple[str, str]]:
    """One listing and read of the corpus. A file gone before its read raises FileNotFoundError (corpus() reads again)."""
    out: list[tuple[str, str]] = []
    files: list[str] = []
    for cr in corpus_roots():
        st = cr / "infrastructure" / "state"
        if (st / "ledger" / "events.jsonl").exists():
            files.append(str(st / "ledger" / "events.jsonl"))
        files += listed(st / "ledger" / "events", ".jsonl", True) + listed(st / "items", ".md", True)
        files += listed(st / "items" / "closed", ".md") + listed(st / "handoffs", ".md")
    if not os.environ.get("SCRATCH_REAP_CORPUS"):
        units = HOME / ".config" / "systemd" / "user"
        files += listed(units, ".service", True)
        for dropin in sorted(glob.glob(str(units / "*.service.d"))):      # WorkingDirectory= may live in a drop-in
            files += listed(Path(dropin), ".conf")
    for f in files:
        try:
            out.append((f, open(f, encoding="utf-8", errors="replace").read()))
        except FileNotFoundError:
            raise
        except OSError as e:
            raise RuntimeError(f"ledger corpus unreadable: {f}: {e.strerror}")
    return out


def vocab() -> set[str]:
    global _VOCAB
    if _VOCAB is None:
        _VOCAB = set()
        for _, text in corpus():
            for m in TOKEN.finditer(text):
                _VOCAB.add(m.group(0))
    return _VOCAB


def needles(p: Path, kind: str) -> list[str]:
    p = p.with_name(PIN.sub("", p.name))                # a crash's pin is still the path the ledger names
    n = {str(p), str(p).replace(str(HOME), "~", 1)}
    # A bare clone name is a word: 'linked', 'closeout' and 'stream-metrics' in any ledger line held 66 GB (2026-11-01).
    # Only a path, or `SEAT/name`, says which clone.
    n.add(p.name if kind == "session" else f"{p.parent.name}/{p.name}")   # session: its uuid
    return sorted(n)


def _items_dir(f: str) -> Path | None:
    """The items/ dir of the repo whose ledger shard `f` is; None when `f` is not a shard's path."""
    parts = Path(f).parts
    if parts[-5:-1] != ("infrastructure", "state", "ledger", "events"):
        return None
    return Path(*parts[:-5]) / "infrastructure" / "state" / "items"


def item_of(f: str, ev: dict) -> str:
    """is_live.item_state of the item that wrote ledger event `ev` (read from shard `f`): its prose beside the shard first,
    then its last lifecycle event in the corpus. COULD_NOT_LOOK pins."""
    item = str(ev.get("id") or "")
    items = _items_dir(f)
    if not item or "/" in item or items is None:
        return is_live.COULD_NOT_LOOK
    got = is_live.item_state(item, {}, items)
    if got != is_live.COULD_NOT_LOOK:
        return got
    return is_live.NOT_LIVE if item in ended_items() else is_live.item_state(item, _last_events())


def stamp_of_closed_item(f: str, ev: dict, needle: str | None) -> bool:
    """The event names `needle` only in its own `session` stamp, and its item is done: the stamp says which session ran
    the item, not that anyone uses the dir. Every detached helper's claim/start carried one, and each pinned its session
    for MENTION_DAYS (session_stale 203, 2026-11-16). Unknown either way: False (pins)."""
    if not needle or ev.get("session") != needle or needle in json.dumps({k: v for k, v in ev.items() if k != "session"}):
        return False
    return item_of(f, ev) == is_live.NOT_LIVE


LIFECYCLE = is_live.LIFECYCLE
ENDS = is_live.ENDS
_ENDED: tuple[int, set[str]] | None = None
_LAST: tuple[int, dict] | None = None


def _last_events() -> dict:
    """is_live.lifecycle of every ledger shard in the corpus: each item's last lifecycle event. Built once per corpus
    load."""
    global _LAST
    if _CORPUS is None:
        _sync_corpus_cache(time.time())
        return _CORPUS_LIFECYCLE or {}
    c = corpus()
    if _LAST is None or _LAST[0] != id(c):
        _LAST = (id(c), is_live.lifecycle(line for f, text in c if f.endswith(".jsonl") for line in text.splitlines()))
    return _LAST[1]


def ended_items() -> set[str]:
    """Items whose last lifecycle event in the ledger corpus is a close, drop or supersede: an item with no prose file
    lives only there (125 of 145 still-pinned session stamps, 2026-11-18). A later live, claim or file reads open.
    Built once per corpus load, by is_live."""
    global _ENDED
    if _CORPUS is None:
        _sync_corpus_cache(time.time())
        if _ENDED is not None and _ENDED[0] == _CORPUS_GEN:
            return _ENDED[1]
        _ENDED = (_CORPUS_GEN, is_live.ended(_last_events()))
        return _ENDED[1]
    c = corpus()
    if _ENDED is not None and _ENDED[0] == id(c):
        return _ENDED[1]
    _ENDED = (id(c), is_live.ended(_last_events()))
    return _ENDED[1]


# The reaper's own list of clones that may go, in its unit's text: no use of them. One assignment alone on the line.
OWN_LIST = re.compile(r'Environment="?SCRATCH_REAP_CLONES=[^\s"]*"?')


def mention_pattern(needle: str) -> re.Pattern:
    return re.compile(r"(?<![A-Za-z0-9_.-])" + re.escape(needle) + r"(?![A-Za-z0-9_-])")


def dispatcher_report_mentions(ev: dict, needle: str | None) -> bool:
    """Ignore the reported paths and session IDs in Dispatcher notes about completed actions."""
    if not needle or ev.get("seat") != "DISPATCHER" or ev.get("event") != "note":
        return False
    text = ev.get("text")
    if not isinstance(text, str):
        return False
    rx = mention_pattern(needle)
    if rx.search(json.dumps({k: v for k, v in ev.items() if k != "text"})):
        return False
    alarm = re.fullmatch(r"dispatcher alarm : scratch cleaner, (?:start|end) of run: (.+)", text)
    if alarm:
        return bool(rx.search(alarm[1]))
    verified = re.fullmatch(
        r"dispatcher restart_verified (\S+): fresh \1 window ([0-9a-f-]+) \(pid \d+\)"
        r"(?:, doorbell armed at [0-9.]+| ended its first turn at [0-9T:Z+.-]+)", text)
    if verified:
        return needle == verified[2] and UUID.fullmatch(needle) is not None
    restart = re.fullmatch(
        r"dispatcher alarm (\S+): \1 restarts with unlanded work in its scratch clone\(s\), kept, not deleted: (.+)", text)
    if restart:
        entries = [re.fullmatch(r"(/.+?) \(.+\)", entry) for entry in restart[2].split("; ")]
        return all(entries) and any(needle in needles(Path(entry[1]), "clone") for entry in entries)
    return False


def mention_blocks(f: str, line: str, now: float, needle: str | None = None, kind: str | None = None) -> bool:
    """An old mention is history and a bundle keeps the work; an open item, a unit, or anything recent still holds.
    A mention we cannot date holds. A clone named by a done item (is_live.item_state NOT_LIVE: its ledger line, or its
    closed prose) is not held: the item no longer uses it, and the clone's work is proved landed or bundled before any
    delete (a done item's note kept a 1.4 GB clone three days, 2026-12-04). A session keeps the 7 days: the reaper reads
    a session's loose files, not its commits."""
    limit = MENTION_DAYS * 86400
    if kind == "clone" and ("/items/closed/" in f or OWN_LIST.fullmatch(line.strip())):
        return False
    if f.endswith(".jsonl"):
        try:
            ev = json.loads(line)
            if stamp_of_closed_item(f, ev, needle):
                return False
            if kind == "clone" and isinstance(ev, dict) and item_of(f, ev) == is_live.NOT_LIVE:
                return False
            # a note on the cleaner's own items that lists what it refused is a report of the refusal, not a use of the
            # directory: letting it pin made every refusal write the note that renewed the next week's refusal
            if str(ev.get("id") or "").startswith(SELF_ITEMS) or dispatcher_report_mentions(ev, needle):
                return False
            # an Operations run's note reports readings; it never uses a clone. Its report of a stranded clone pinned that
            # clone 7 days while disk.pool_breach rang for it (2026-12-16T06:50Z, OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL)
            if str(ev.get("role_unit") or "").startswith("rm-role-operations-"):
                return False
            ts = ev["ts"]
            return now - dt.datetime.fromisoformat(str(ts).replace("Z", "+00:00")).timestamp() < limit
        except (ValueError, KeyError, TypeError, AttributeError):
            return True
    if "/items/closed/" in f or "/handoffs/" in f:
        try:
            return now - os.stat(f).st_mtime < limit
        except OSError:
            return True
    return True


def ledger_mentions(p: Path, kind: str, now: float | None = None) -> list[str]:
    now = time.time() if now is None else now
    hits = []
    if _CORPUS is not None:
        # Manually injected corpus (used by unit tests): preserve exact scan behavior.
        v = vocab()
        for nd in needles(p, kind):
            keys = TOKEN.findall(nd)
            if keys and keys[-1] not in v:
                continue
            rx = mention_pattern(nd)
            for f, text in corpus():
                if nd not in text:
                    continue
                found = None
                for m in rx.finditer(text):
                    line = text[text.rfind("\n", 0, m.start()) + 1: (text.find("\n", m.end()) + 1 or len(text) + 1) - 1]
                    if mention_blocks(f, line, now, nd, kind):
                        found = line
                        break
                if found is not None:
                    hits.append(f"{os.path.basename(f)} names '{nd}': …{found.strip()}…")
                    break
        return hits

    # Streaming incremental disk corpus + token inverted index: O(1) per folder, unchanged shards read once.
    _sync_corpus_cache(now)
    tok_idx = _CORPUS_TOKEN_INDEX or {}
    for nd in needles(p, kind):
        keys = TOKEN.findall(nd)
        if keys:
            postings = tok_idx.get(keys[-1])
            if not postings:
                continue
        else:
            postings = [(f, ln) for f, info in _CORPUS_FILES.items() for ln in info["lines"]]
        rx = mention_pattern(nd)
        found_hit = None
        for f, line in postings:
            if nd in line and rx.search(line) and mention_blocks(f, line, now, nd, kind):
                found_hit = f"{os.path.basename(f)} names '{nd}': …{line.strip()}…"
                break
        if found_hit is not None:
            hits.append(found_hit)
    return hits


# ---------------------------------------------------------------- verdicts
def mount_points() -> list[str]:
    """A bind mount has no mark a walk can see, and rmtree would go through it. Unreadable raises, which holds."""
    with open(MOUNTINFO, encoding="utf-8", errors="surrogateescape") as f:
        return [re.sub(r"\\([0-7]{3})", lambda m: chr(int(m[1], 8)), ln.split()[4]) for ln in f if ln.strip()]


class Ctx:
    def __init__(self, now: float):
        self.now = now
        self.live = Live(now)
        self.borrow_walks: list[float] = []         # seconds per borrower walk, for the run record
        self.borrows = self._walk_borrows()

    def _walk_borrows(self) -> "Borrows":
        t = time.time()
        b = Borrows()
        self.borrow_walks.append(round(time.time() - t, 1))
        return b

    def borrow_refresh_s(self) -> float:
        """BORROW_REFRESH_S, or longer when the last walk was slow: a walk of W s is redone W / BORROW_WALK_SHARE s after
        it began. Every deletion still takes a fresh /proc snapshot and tree signature, and the ledger within CORPUS_REFRESH_S."""
        walks = getattr(self, "borrow_walks", [])     # a Ctx built bare by a test has none
        last = walks[-1] if walks else 0.0
        return max(BORROW_REFRESH_S, last / BORROW_WALK_SHARE)

    def mounted(self, p: Path) -> list[str]:
        try:
            rp = os.path.realpath(p)
            ours = [os.path.realpath(r) for r in roots()]       # a bind above the candidate makes its name an alias
            tr = tmp_root()
            fs = os.path.realpath(tr) if tr else None        # /tmp is its own tmpfs: that mount is the filesystem, no alias
            return [f"a mount inside or above: {m}" for m in mount_points() if m == rp or m.startswith(rp + "/")
                    or (rp.startswith(m + "/") and m != fs and any(m == r or m.startswith(r + "/") for r in ours))]
        except OSError as e:
            return [f"cannot read the mount table: {e.strerror}"]

    def refresh(self):
        global _CORPUS, _VOCAB, _CORPUS_SYNC_STALE
        sanity_beat()       # the loops that take a run's hours all pass here
        self.now = time.time()
        self.live = Live(self.now)
        if self.now - self.borrows.taken > self.borrow_refresh_s():
            self.borrows = self._walk_borrows()
        if time.time() - _CORPUS_AT > CORPUS_REFRESH_S:     # after the scans: they take minutes
            if _CORPUS is not None:
                _CORPUS = _VOCAB = None
            else:
                # Incremental refresh: stat corpus files at next ledger_mentions and re-read only changed ones.
                _CORPUS_SYNC_STALE = True

    def global_holds(self) -> list[str]:
        return [f"cannot see a process: {x}" for x in list(dict.fromkeys(self.live.blind))[:3]] \
            + [f"cannot read a borrower file: {x}" for x in self.borrows.hold[:3]]


def _guard_tables() -> tuple[list[str], list[str]]:
    global _GUARD_CACHE
    key = (os.environ.get("SCRATCH_REAP_ROOTS"), os.environ.get("SCRATCH_REAP_PROTECTED"))      # named clones are read each time
    if _GUARD_CACHE is None or _GUARD_CACHE[0] != key:
        rs = [str(r.resolve()).rstrip("/") or "/" for r in roots()]
        ps = [str(q.resolve()).rstrip("/") or "/" for q in protected()]
        _GUARD_CACHE = (key, rs, ps)
    return _GUARD_CACHE[1], _GUARD_CACHE[2]


def guard(p: Path) -> str | None:
    if p.is_symlink():
        return "a symlink"
    rp = os.path.realpath(str(p)).rstrip("/") or "/"
    rs, ps = _guard_tables()
    if not any(rp != r and (r == "/" or rp.startswith(r + "/")) for r in rs) and p not in named_clones():
        return "outside the reap roots, or a root itself"
    for q in ps:
        if rp == q or (q != "/" and rp.startswith(q + "/")) or (rp != "/" and q.startswith(rp + "/")):
            return f"protected: {q}"
    return None


def base_row(kind: str, p: Path, tree: Tree | None, now: float) -> dict:
    row = {"kind": kind, "path": str(p), "verdict": "DELETE", "why": [], "age_h": None, "bytes": None}
    if tree:
        # newest 0.0 is no stamp read at all (the top vanished), never an epoch age (OPS_SCRATCH_DIRT_MEASURE_AT_END_HPCK)
        row["age_h"] = round((now - tree.newest) / 3600, 1) if tree.newest > 0 else None
        row["bytes"], row["sig"] = tree.size, tree.signature()
        row["top_ctime"] = tree.top_ctime
    return row


def walked(p: Path, need_sig: bool = False) -> Tree:
    """Tree(p), walked again once if something vanished under it: a single delete mid-walk is not a changing tree."""
    tree = Tree(p, need_sig=need_sig)
    if not tree.vanished:
        return tree
    tree = Tree(p, need_sig=need_sig)
    for v in list(tree.vanished):                       # still listed but never stat-able (a name WSL cannot map) is
        try:                                            # no delete in progress: it is unreadable, and refused for it
            listed = os.path.basename(v) in os.listdir(os.path.dirname(v))
        except OSError:
            listed = False
        if listed:
            tree.vanished.remove(v)
            tree.errors.append(f"{v}: listed but cannot be read (No such file or directory)")
    return tree


def changing(row: dict, tree: Tree) -> dict | None:
    """A tree still losing entries while we walk it is in use right now: never REFUSE (it is not unreadable, and a
    refusal of what is mid-delete refused nothing, 2026-11-05 11:03Z), never DELETE (age is unprovable). YOUNG, marked
    so judge_all drops it once it is gone."""
    if not tree.vanished:
        return None
    row.update(verdict="YOUNG", changing=True, why=[f"changing during the scan: {tree.vanished[0]} vanished"
                                                    + (f" (+{len(tree.vanished) - 1})" if len(tree.vanished) > 1 else "")])
    return row


def refuse(row: dict, why: list[str]) -> dict:
    row.update(verdict="REFUSE", why=row["why"] + why)
    return row


def holds(p: Path, kind: str, ctx: Ctx, tree: Tree) -> list[str]:
    """Reasons that hold a whole candidate; common to clones and sessions."""
    why = list(ctx.global_holds()) + ctx.mounted(p)
    why += [f"unreadable: {e}" for e in tree.errors[:3]]
    why += ctx.live.users(p)
    why += ledger_mentions(p, kind, ctx.now)
    return why


_JUDGE_NEED_SIG: ContextVar[bool] = ContextVar("_JUDGE_NEED_SIG", default=True)


def judge_clone(p: Path, ctx: Ctx, need_sig: bool | None = None) -> dict:
    if need_sig is None:
        need_sig = _JUDGE_NEED_SIG.get()
    tree = None
    bad = guard(p)
    ttl = ttl_s()
    if not bad and not need_sig:
        hit = _young_cached(p, ctx.now, ttl)
        if hit is not None:
            newest, size = hit
            return {"kind": "clone", "path": str(p), "verdict": "YOUNG", "why": [],
                    "age_h": round((ctx.now - newest) / 3600, 1), "bytes": size}
    if not bad:
        tree = walked(p, need_sig=need_sig)
    row = base_row("clone", p, tree, ctx.now)
    if bad:
        return refuse(row, [bad])
    if tree.capped:
        return refuse(row, [f"more than {WALK_CAP} entries: too big to age safely; inspect by hand"])
    if changing(row, tree):
        return row
    # Unreadable beats young: age cannot be proven over a tree we cannot read.
    if tree.errors:
        return refuse(row, [f"unreadable: {e}" for e in tree.errors[:3]])
    if ctx.now - tree.newest < ttl:
        _record_young(p, tree)
        row["verdict"] = "YOUNG"
        return row
    why = holds(p, "clone", ctx, tree) + ctx.borrows.of(p)
    if why:
        return refuse(row, why)
    st = clone_state(p)
    why += st["hard"]
    why += [f"canonical save inside: {s}" for s in unpreserved_canon(p, tree.saves)[:3]]
    why += [f"a repo nested inside: {n}" for n in tree.nested[:3]]
    if why and st["corrupt"] and set(why) <= set(st["corrupt"]):
        row["corrupt"] = True                           # refused for git's reading alone: its session may say it once
    if why:
        return refuse(row, why)
    if st["soft"]:
        if os.environ.get("SCRATCH_REAP_KEEP_UNLANDED") == "1":
            return refuse(row, st["soft"])
        row.update(verdict="ARCHIVE", why=st["soft"], tips=st["tips"], unique=st["unique"], dirty=st["dirty"],
                   changed=st["changed"], tracked=st["tracked"], dead_refs=st.get("dead_refs", []), broken=st.get("broken"))
    row["why"] = row["why"] + st["notes"]
    if st["dropped"]:
        row["dropped"] = st["dropped"]
    return row


def has_loose_file(p: Path, clones: list[str]) -> bool:
    """An empty file still has a name someone chose. Only asked when a session's loose bytes come to nothing."""
    for dp, dns, fns in os.walk(p, onerror=_raise):
        if fns:
            return True
        dns[:] = [d for d in dns if os.path.join(dp, d) not in clones]
    return False


def judge_session(p: Path, ctx: Ctx, need_sig: bool | None = None) -> tuple[dict, list[dict]]:
    """(the session's row, one row per inner clone). A session's `bytes` is its loose residue, so no byte counts twice."""
    if need_sig is None:
        need_sig = _JUDGE_NEED_SIG.get()
    tree = None
    bad = guard(p)
    ttl = ttl_s()
    if not bad and not need_sig:
        hit = _young_cached(p, ctx.now, ttl)
        if hit is not None:
            newest, size = hit
            return {"kind": "session", "path": str(p), "verdict": "YOUNG", "why": [],
                    "age_h": round((ctx.now - newest) / 3600, 1), "bytes": size}, []
    if not bad:
        tree = walked(p, need_sig=need_sig)
    row = base_row("session", p, tree, ctx.now)
    if bad:
        return refuse(row, [bad]), []
    if tree.capped:
        return refuse(row, [f"more than {WALK_CAP} entries — too big to age safely; inspect by hand"]), []
    if changing(row, tree):
        return row, []
    if ctx.now - tree.newest < ttl:
        if not tree.errors:
            _record_young(p, tree)
        row["verdict"] = "YOUNG"
        return row, []
    whole = [f"unreadable: {e}" for e in tree.errors[:3]] + ctx.global_holds() + ctx.mounted(p) + ctx.live.users(p) \
        + ledger_mentions(p, "session", ctx.now)        # what cannot be read may be what makes the session young
    if whole:
        return refuse(row, whole), []
    rows = [judge_clone(c, ctx) for c in find_clones(p, depth=8)]
    row["clones"] = [r["path"] for r in rows]
    row["bytes"] = max(0, tree.size - sum(r["bytes"] or 0 for r in rows))
    kept = [r for r in rows if r["verdict"] not in ("DELETE", "ARCHIVE")]
    why = ctx.borrows.of(p)                             # a bare repo is no clone: this is its only check
    # Corrupt inner repos are ONE refusal, the session's: 94 of them in one FOUNDRY scratchpad (lender gone) were 94
    # rows and ran the day proof red (2026-11-05 12:02Z). They stay kept; the session row names them all.
    bad = [r for r in kept if r["verdict"] == "REFUSE" and r.get("corrupt")]
    if bad:
        why.append(f"{len(bad)} inner repo(s) git cannot read, kept: {bad[0]['path']}: {(bad[0]['why'] or ['?'])[0]}")
        row["corrupt_inner"] = [r["path"] for r in bad]
        kept = [r for r in kept if not r.get("corrupt")]
    loose = [s for s in tree.saves if not any(s.startswith(r["path"] + "/") for r in rows)]    # a clone answers for its own
    why += [f"canonical save inside: {s}" for s in canonical_saves(loose)[:3]]
    if kept:
        why.append(f"{len(kept)} inner clone(s) kept: {kept[0]['path']}: {(kept[0]['why'] or ['?'])[0]}")
    if row["bytes"] > RESIDUE_CAP:
        why.append(f"{human(row['bytes'])} of loose files, over the {human(RESIDUE_CAP)} preserve cap")
    if why:
        return refuse(row, why), [r for r in rows if not (r["verdict"] == "REFUSE" and r.get("corrupt"))]
    if row["bytes"] or has_loose_file(p, row["clones"]):
        row.update(verdict="ARCHIVE", why=[f"{p}: {human(row['bytes'])} of loose session files"])
    return row, rows


def judge_fixture(p: Path, ctx: Ctx, need_sig: bool | None = None) -> dict:
    """An `enact_*` selftest fixture dir (RM_SCRATCH_FIX_ENACT_DIRS_UNREAPED): regenerable, no repo, so no archive."""
    if need_sig is None:
        need_sig = _JUDGE_NEED_SIG.get()
    bad = guard(p)
    ttl = ttl_s()
    if not bad and not need_sig:
        hit = _young_cached(p, ctx.now, ttl)
        if hit is not None:
            newest, size = hit
            return {"kind": "fixture", "path": str(p), "verdict": "YOUNG", "why": [],
                    "age_h": round((ctx.now - newest) / 3600, 1), "bytes": size}
    tree = None if bad else walked(p, need_sig=need_sig)
    row = base_row("fixture", p, tree, ctx.now)
    if bad:
        return refuse(row, [bad])
    if not tree.capped and changing(row, tree):
        return row
    if tree.capped or tree.errors:
        return refuse(row, ["too big to age safely" if tree.capped else f"unreadable: {tree.errors[0]}"])
    if ctx.now - tree.newest < ttl:
        _record_young(p, tree)
        row["verdict"] = "YOUNG"
        return row
    why = holds(p, "session", ctx, tree) + ctx.borrows.of(p) + [f"a repo nested inside: {n}" for n in tree.nested[:3]]
    return refuse(row, why) if why else row


def judge_all(ctx: Ctx) -> list[dict]:
    rows = []
    tok = _JUDGE_NEED_SIG.set(False)
    try:
        for kind, p in candidates():
            if not os.path.lexists(p):      # a selftest removed it between the listing and the walk: gone is not refused
                continue
            if kind == "fixture":
                rows.append(judge_fixture(p, ctx))
            elif kind == "clone":
                rows.append(judge_clone(p, ctx))
            else:
                s, inner = judge_session(p, ctx)
                rows += inner + [s]
    finally:
        _JUDGE_NEED_SIG.reset(tok)
    # It can also vanish DURING its walk (106 /tmp selftest clones, 2026-11-05 11:03Z, OPS_SCRATCH_DIRT_MEASURE_AT_END_QLKI):
    # a refusal of a path no longer there refuses nothing, and its epoch age is not an age.
    return [r for r in rows if (r["verdict"] != "REFUSE" and not r.get("changing")) or os.path.lexists(r["path"])]


def human(n: int | None) -> str:
    if n is None:
        return "?"
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024 or u == "TB":
            return f"{n:.1f} {u}" if u != "B" else f"{n} B"
        n /= 1024
    return "?"


# ---------------------------------------------------------------- bundle, restore-test, log
class PreserveFailed(Exception):
    pass


class Refused(PreserveFailed):
    """The clone cannot be preserved through no fault of the tool: a refusal, reported, not a failed run."""


class OverCap(Refused):
    """Too big to keep."""


class Unreadable(Refused):
    """Git cannot read the clone's own objects, so there is nothing whole to bundle. It stays, and stays reported."""


BROKEN_OBJECTS = re.compile(r"Could not read|bad object|missing (blob|tree|commit|object)|nonexistent object|"
                            r"revision walk setup failed|unable to read")


def must_read(r: subprocess.CompletedProcess, what: str) -> subprocess.CompletedProcess:
    """must(), for a step that reads the clone: its broken objects are a refusal, any other error is ours."""
    if r.returncode and BROKEN_OBJECTS.search(r.stderr or ""):
        raise Unreadable(f"{what}: {r.stderr.strip()}")
    return must(r, what)


def must(r: subprocess.CompletedProcess, what: str) -> subprocess.CompletedProcess:
    if r.returncode:
        raise PreserveFailed(f"{what}: {(r.stderr or r.stdout).strip()}")
    return r


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class RootUnknown(Refused):
    """The archive root could not be read this pass: each row that needs it stays, refused with the cause; the unit
    does not fail on it (RIMMANDRAKE_SLIM_SCRATCH_REAP_MEMORY_EIGHT_GIG_EVERY_HOUR)."""


# budget: danger=agent_storage.py lives on drvfs, which answered ENOMEM to its import for a moment (2026-12-01 1:17 AM
# budget: PST, the unit failed); ends no work: after the waits the pass goes on and the archive rows wait a pass
ROOT_READ_WAITS_S = (5, 30)
_ARCHIVE_ROOT: tuple[str | None, str | None] | None = None     # (root, why unknown): read once a pass, at its start


def read_archive_root() -> tuple[str | None, str | None]:
    """-> (root, None) or (None, the cause). leftovers.py is a CLI: it exits when agent storage cannot be read. Tried
    again after each of ROOT_READ_WAITS_S, whatever the cause: only a failed read waits."""
    why = None
    for wait in ROOT_READ_WAITS_S + (None,):
        try:
            return str(leftovers.default_archive_root()), None
        except SystemExit as e:
            why = str(e)
        if wait is not None:
            time.sleep(wait)
    return None, why


def archive_root() -> Path:
    """The pass's archive root, read once (run() reads it at the start of an apply pass). Never created here: a missing
    root means the D: drive is not mounted, and writing there would fill /."""
    global _ARCHIVE_ROOT
    if _ARCHIVE_ROOT is None:
        _ARCHIVE_ROOT = read_archive_root()
    a, why = _ARCHIVE_ROOT
    if a is None:
        raise RootUnknown(f"archive root unknown: {why}")
    a = Path(a)
    if not a.is_dir():
        raise PreserveFailed(f"archive root {a} is missing")
    return a


def make_bundle(c: Path, tips: list[str], work: Path) -> Path:
    """A bundle built in a throwaway repo that borrows the clone: the clone is not written (a pin ref there would
    reset its age), and a restore into an empty repo that sees only the store proves nothing is left behind."""
    src, dst, out = work / "src.git", work / "dst.git", work / "clone.bundle"
    for r in (src, dst):
        must(subprocess.run(["git", "init", "-q", "--bare", str(r)], capture_output=True, text=True), "git init")
    (src / "objects" / "info" / "alternates").write_text(str(c / ".git" / "objects") + "\n")
    for i, t in enumerate(tips):
        must_read(git(src, "update-ref", f"refs/rm/{i}", t), "pin tip")
    must_read(git(src, "bundle", "create", "-q", str(out), *[f"refs/rm/{i}" for i in range(len(tips))],
                  # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24;
                  # budget: no record of its run
                  *["^" + b for b in sorted(set(mirror_tips()))], timeout=1800), "git bundle create")
    if out.stat().st_size > BUNDLE_CAP:
        raise OverCap(f"bundle is {human(out.stat().st_size)}, over the {human(BUNDLE_CAP)} cap")
    must(git(dst, "bundle", "verify", str(out)), "git bundle verify")
    # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    must(git(dst, "fetch", "-q", str(out), "refs/rm/*:refs/rm/*", timeout=1800), "restore test")
    got = git(dst, "for-each-ref", "--format=%(objectname)", "refs/rm/").stdout.split()
    if sorted(got) != sorted(tips):
        raise PreserveFailed(f"restore test: {len(got)} of {len(tips)} tips came back")
    return out


def proved_objects() -> set[str]:
    """Every object the mirrors reach from origin/main and refs/tags: what GitHub holds, by id. A seat clone's refs are not
    in this. A mirror that cannot be walked adds nothing, so an unreadable one excuses nothing."""
    out: set[str] = set()
    for m in origin_mirrors():
        tags = git(m, "for-each-ref", "--format=%(objectname)", "refs/tags/")
        tips = [r.stdout.strip() for r in (git(m, "rev-parse", "-q", "--verify", x + "^{commit}")
                                           for x in ("refs/remotes/origin/main", "refs/heads/main")) if r.returncode == 0]
        if tags.returncode or not tips:
            continue
        # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record
        # budget: of its run
        r = git(m, "rev-list", "--objects", "--stdin", stdin="\n".join(tips + tags.stdout.split()) + "\n", timeout=1800)
        if r.returncode == 0:
            out.update(ln[:40] for ln in r.stdout.splitlines())
    return out


def make_residual(c: Path, tips: list[str], work: Path, why: str) -> tuple[list[Path], dict]:
    """A clone from before a history rewrite differs from GitHub in every commit hash and tag, and the bundle of that is
    the whole history. What can be lost is objects, so the proof is by object: a self-contained pack of every object the
    tips reach and the mirrors do not (commits and trees too: they hold names, modes and history), plus the ref list. The
    pack over RESIDUE_CAP is OverCap, a refusal, and so is an unreadable proving repo, since then all of it is residual."""
    src = work / "residual_src.git"
    must(subprocess.run(["git", "init", "-q", "--bare", str(src)], capture_output=True, text=True), "git init")
    (src / "objects" / "info" / "alternates").write_text(str(c / ".git" / "objects") + "\n")
    # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    listed = must(git(src, "rev-list", "--objects", "--stdin", stdin="\n".join(tips) + "\n", timeout=1800), "git rev-list --objects")
    # No ^mirror tips here: they would drop objects before proved_objects() has shown any mirror can actually be walked.
    paths = {ln[:40]: ln[41:] for ln in listed.stdout.split("\n") if ln}
    left = sorted(set(paths) - proved_objects())
    chk = must(git(src, "cat-file", "--batch-check", stdin="".join(x + "\n" for x in left)), "git cat-file")
    rows = [ln.split() for ln in chk.stdout.splitlines()]
    if len(rows) != len(left) or any(len(w) != 3 for w in rows):
        raise PreserveFailed("an object the tips reach cannot be read")
    if sum(int(w[2]) for w in rows if w[1] == "blob") > RESIDUE_CAP * 8:     # do not pack what cannot fit, even compressed
        raise OverCap(f"{why}, and the blobs on no mirror cannot fit the {human(RESIDUE_CAP)} cap")
    made = [write_text_out(work / "residual.txt", subprocess.CompletedProcess([], 0, "".join(
                f"{w[0]} {w[1]} {w[2]} {paths[w[0]]}\n" for w in rows), ""), "residual list"),
            write_text_out(work / "refs.txt", git(c, "for-each-ref", "--format=%(objectname) %(refname)"), "git for-each-ref")]
    if not left:
        return made, {"objects": 0, "pack_bytes": 0, "instead_of": why}
    # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    h = must(git(src, "pack-objects", "-q", str(work / "residual"), stdin="".join(x + "\n" for x in left), timeout=1800),
             "git pack-objects")
    pack = work / "residual.pack"
    (work / f"residual-{h.stdout.strip()}.pack").rename(pack)
    if pack.stat().st_size > RESIDUE_CAP:
        raise OverCap(f"{why}, and the objects on no mirror pack to {human(pack.stat().st_size)}, over the {human(RESIDUE_CAP)} cap")
    idx = work / "restored.idx"
    # budget: danger=a hung git holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    must(git(src, "index-pack", "-o", str(idx), str(pack), timeout=1800), "restore test")
    with open(idx, "rb") as f:
        shown = subprocess.run(["git", "show-index"], stdin=f, capture_output=True, text=True)
    if shown.returncode or {ln.split()[1] for ln in shown.stdout.splitlines()} != set(left):
        raise PreserveFailed("restore test: the residual pack does not hold every object it was given")
    return made + [pack], {"objects": len(left), "pack_bytes": pack.stat().st_size, "instead_of": why}


def write_text_out(out: Path, r: subprocess.CompletedProcess, what: str) -> Path:
    must(r, what)
    out.write_bytes(r.stdout.encode("utf-8", "surrogateescape"))
    return out


def make_index_state(c: Path, work: Path) -> list[Path]:
    """What a tar of the worktree cannot hold: every index entry with its mode, and the staged blobs, by id. Applying a
    patch here, even to a private index, refreshes the clone's object files, and that is a write, so nothing is applied
    in the clone. The clone's config chooses a diff's drivers, so those are switched off; the patches are for reading."""
    plain = ("-c", "diff.autoRefreshIndex=false", "diff", "--binary", "--no-ext-diff", "--no-textconv", "--no-color")
    made = [write_text_out(work / "status.txt", git(c, "status", "--porcelain=v2", "--branch"), "git status"),
            write_text_out(work / "unstaged.patch", git(c, *plain), "git diff"),
            write_text_out(work / "staged.patch", git(c, *plain, "--cached"), "git diff --cached"),
            write_text_out(work / "index.txt", git(c, "ls-files", "-s", "-z"), "git ls-files")]
    base = "HEAD" if git(c, "rev-parse", "-q", "--verify", "HEAD").returncode == 0 else EMPTY_TREE
    f = must(git(c, "diff-index", "--cached", "--no-renames", "--no-abbrev", "-z", base), "git diff-index").stdout.split("\0")
    top = work / "staged"
    for meta, path in zip(f[0::2], f[1::2]):
        w = meta.split()
        if w[4] == "D" or w[1] == "160000" or w[0] == ":160000":
            continue                                    # index.txt carries a deletion and a gitlink's commit
        if w[4] == "U":
            raise PreserveFailed(f"{path} is unmerged")
        blob = must(git(c, "cat-file", "blob", w[3]), f"staged {path}").stdout.encode("utf-8", "surrogateescape")
        if hashlib.sha1(b"blob %d\0" % len(blob) + blob).hexdigest() != w[3]:
            raise PreserveFailed(f"staged {path}: the bytes read are not the blob")
        top.mkdir(exist_ok=True)
        (top / w[3]).write_bytes(blob)
    if top.exists():
        make_tar(top, None, work / "staged.tar.gz")
        made.append(work / "staged.tar.gz")
    return made


def make_changed(c: Path, shas: list[str], out: Path) -> Path:
    """Commits that main rewrote with other content: their own diffs, not the old history under them."""
    with open(out, "wb") as f:
        for sha in shas:
            r = git(c, "show", "--binary", "--no-ext-diff", "--no-textconv", "--no-color", "--diff-merges=first-parent", "--format=fuller", sha)
            must(r, f"git show {sha[:10]}")
            f.write(r.stdout.encode("utf-8", "surrogateescape"))
    if out.stat().st_size > BUNDLE_CAP:
        raise OverCap(f"rewritten commits are {human(out.stat().st_size)}, over the {human(BUNDLE_CAP)} cap")
    return out


def make_tar(top: Path, paths: list[str] | None, out: Path):
    cmd = ["tar", "-C", str(top), "-czf", str(out)]
    if paths is None:
        cmd.append(".")
        inp = None
    else:
        cmd += ["--null", "--verbatim-files-from", "-T", "-"]
        inp = b"\0".join(os.fsencode(x) for x in paths) + b"\0"
    env = {k: v for k, v in os.environ.items() if k not in ("TAR_OPTIONS", "GZIP")}    # the options here are all of them
    # budget: danger=a hung tar holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    r = subprocess.run(cmd, input=inp, capture_output=True, timeout=1800, env=env)
    if r.returncode:
        raise PreserveFailed(f"tar: {r.stderr.decode('utf-8', 'replace').strip()}")
    # budget: danger=a hung tar holds the cleaner, and the disk fills; never reached in the 14 days to 2026-11-24; no record of
    # budget: its run
    t = subprocess.run(["tar", "-tzf", str(out)], capture_output=True, timeout=600, env=env)
    if t.returncode or not t.stdout.strip():
        raise PreserveFailed("tar: the archive does not list back")


def verify_tar_restore(top: Path, paths: list[str] | None, archive: Path):
    """Extract privately and compare the expected tree, without following symlinks."""
    env = {k: v for k, v in os.environ.items() if k not in ("TAR_OPTIONS", "GZIP")}
    with tempfile.TemporaryDirectory(dir=archive.parent) as td:
        restored = Path(td)
        # budget: danger=a hung tar holds the cleaner, and the disk fills; evidence=the same bound as make_tar's create;
        # budget: longest=25s (one measured run: the largest dirty.tar.gz in the archive root, 1.2 GB, 2026-11-24)
        r = subprocess.run(["tar", "-xzf", str(archive), "-C", td], capture_output=True, timeout=1800, env=env)
        if r.returncode:
            raise PreserveFailed(f"tar restore: {r.stderr.decode('utf-8', 'replace').strip()}")
        todo = [Path(p) for p in (paths if paths is not None else ["."])]
        while todo:
            p = todo.pop()
            src, dst = top / p, restored / p
            mode = stat.S_IFMT(src.lstat().st_mode)
            if mode != stat.S_IFMT(dst.lstat().st_mode):
                raise PreserveFailed(f"tar restore: {p} changed type")
            if stat.S_ISDIR(mode):
                names = set(os.listdir(src))
                same = names == set(os.listdir(dst))
                todo.extend(p / n for n in names)
            elif stat.S_ISREG(mode):
                same = sha256(src) == sha256(dst)
            elif stat.S_ISLNK(mode):
                same = os.readlink(src) == os.readlink(dst)
            else:
                raise Refused(f"tar restore: unsupported file type at {p}")
            if not same:
                raise PreserveFailed(f"tar restore: {p} does not match the source")


def acts_append(root: Path, rec: dict):
    with open(root / "acts.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")


def local_ts() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def durable(p: Path, must_sync: bool = True) -> None:
    """On disk, not in a cache: the source is about to go. Some filesystems do not implement a directory fsync, and only
    that refusal is forgiven: a failed one raises, and the source stays."""
    fd = os.open(p, os.O_RDONLY)
    try:
        os.fsync(fd)
    except OSError as e:
        if must_sync or e.errno not in (errno.EINVAL, errno.ENOTSUP):
            raise
    finally:
        os.close(fd)


def rename_new(src: Path, dst: Path):
    """rename(2) would swallow an empty dir someone has just made and entered; RENAME_NOREPLACE cannot."""
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.renameat2(-100, os.fsencode(src), -100, os.fsencode(dst), 1):   # AT_FDCWD, RENAME_NOREPLACE
        n = ctypes.get_errno()
        raise OSError(n, os.strerror(n), str(dst))


# A directory rename on drvfs (/mnt/d) is refused (EACCES) for a moment after files are written into it: a Windows scanner
# or indexer holds a handle. Measured: 2026-11-19, 2026-11-25 05:47Z and 18:39Z each ended a reap with that refusal
# (OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ). The waits sum to about 60 s, a hang guard for a reap that runs about 40 min.
RENAME_WAITS_S = (1, 2, 4, 8, 15, 30)
RENAME_REFUSALS = (errno.EACCES, errno.EPERM, errno.EBUSY)


def rename_retrying(tmp: Path, dest: Path):
    """os.rename(tmp, dest), retried through a short Windows refusal. When it still refuses, tmp is removed (it holds only
    copies; the source stays) and the refusal raises."""
    for wait in RENAME_WAITS_S + (None,):
        try:
            os.rename(tmp, dest)
            return
        except OSError as e:
            if e.errno not in RENAME_REFUSALS or wait is None:
                shutil.rmtree(tmp, ignore_errors=True)
                raise
            time.sleep(wait)


def preserve(row: dict) -> str:
    """Preserve one ARCHIVE row and record the checks performed, including a restore for a tar-only archive."""
    p = Path(row["path"])
    root = archive_root()
    slug = re.sub(r"[^A-Za-z0-9._-]+", "_", p.name)[:60] + "-" + hashlib.sha1(str(p).encode()).hexdigest()[:8]
    day = root / time.strftime("%Y-%m-%d") / "scratch_expiry"
    sd = state_dir() / "work"
    sd.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=sd) as td:
        work = Path(td)
        made = []
        if row["kind"] == "clone":
            if row.get("unique") and not row.get("tips"):
                raise PreserveFailed("commits are unique here, yet there is no tip to bundle")
            if row.get("tips"):
                try:
                    made.append(make_bundle(p, row["tips"], work))
                except OverCap as e:
                    (work / "clone.bundle").unlink(missing_ok=True)
                    files, row["residual"] = make_residual(p, row["tips"], work, str(e))
                    made += files
                except Unreadable as e:       # no bundle can read it: the store and the worktree are all there is
                    size = Tree(p, need_sig=False).size         # the whole clone: a worktree file may hold the only copy of a lost blob
                    if size > BROKEN_CAP:
                        raise Unreadable(f"{e}; {human(size)} of clone, over the {human(BROKEN_CAP)} preserve cap") from e
                    (work / "clone.bundle").unlink(missing_ok=True)
                    make_tar(p, None, work / "broken_git.tar.gz")
                    made.append(work / "broken_git.tar.gz")
                    row["broken"] = str(e)
            if row.get("dead_refs"):
                (work / "dead_refs.txt").write_text("\n".join(row["dead_refs"]) + "\n", errors="surrogateescape")
                make_tar(p, [".git/objects"], work / "objects.tar.gz")
                made += [work / "dead_refs.txt", work / "objects.tar.gz"]
            if row.get("changed"):
                made.append(make_changed(p, row["changed"], work / "rewritten.patch"))
            if row.get("tracked"):
                made += make_index_state(p, work)
            if row.get("dirty"):
                make_tar(p, row["dirty"], work / "dirty.tar.gz")
                made.append(work / "dirty.tar.gz")
        else:
            make_tar(p, None, work / "residue.tar.gz")
            made.append(work / "residue.tar.gz")
        if not made:
            raise PreserveFailed("nothing to preserve, yet the row says ARCHIVE")
        tar_only = len(made) == 1 and made[0].name.endswith(".tar.gz")
        if tar_only:
            verify_tar_restore(p, row.get("dirty") if made[0].name == "dirty.tar.gz" else None, made[0])
        day.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(dir=day, prefix=".incoming-"))      # a new dir per attempt: nothing is overwritten
        try:
            files = {}
            for f in made:
                h = sha256(f)
                shutil.copyfile(f, tmp / f.name)
                if sha256(tmp / f.name) != h:
                    raise PreserveFailed(f"copy of {f.name} to the archive does not match")
                files[f.name] = h
            (tmp / "manifest.json").write_text(json.dumps({
                "path": row["path"], "kind": row["kind"], "bytes": row["bytes"], "age_h": row["age_h"], "why": row["why"],
                "tips": row.get("tips", []), "unique_commits": row.get("unique", 0), "dirty_paths": row.get("dirty", []),
                "rewritten_commits": row.get("changed", []), "files": files, "residual": row.get("residual"),
                "dropped_paths": row.get("dropped", []),
                "broken": row.get("broken"),
                "restore": "git clone --shared /home/mandrake/rm/store.git r && git -C r fetch clone.bundle "
                           "'refs/rm/*:refs/heads/rescued/*'; check out status.txt's base; tar -xzf staged.tar.gz -C blobs; "
                           "git -C r hash-object -w --no-filters blobs/*; git -C r read-tree --empty; "
                           "git -C r update-index -z --index-info < index.txt; tar -xzf dirty.tar.gz -C r; "
                           "the patches are for reading; a residual.pack instead of a bundle: copy it to "
                           "r/.git/objects/pack, git index-pack it there, then git cat-file -p the ids in residual.txt"}, indent=1))
            for f in tmp.iterdir():
                durable(f)
            durable(tmp, False)
            dest = day / f"{slug}-{int(time.time())}-{os.path.basename(tmp)[-8:]}"
            rename_retrying(tmp, dest)
        except BaseException:          # each copy is in tmp, and the source stays: a failed attempt leaves nothing
            shutil.rmtree(tmp, ignore_errors=True)    # (.incoming-6_xh5zj6 was left by the ENOMEM of 2026-11-28 04:00Z)
            raise
        for q in (day, day.parent, root):               # each new link, up to the root that outlives them
            durable(q, False)
    manifest = dest / "manifest.json"
    verified = []
    if "clone.bundle" in files:
        verified.append("bundle restored into an empty repo")
    if row.get("residual"):
        if "residual.pack" in files:
            verified.append("residual pack indexed, every residual object listed")
        verified.append("the other objects are reachable on the mirrors")
    if tar_only:
        verified.append("tar restored and matched to the source")
    elif any(name.endswith(".tar.gz") for name in files):
        verified.append("tar listed")
    verified.append("sha256 matched on the archive")
    acts_append(root, {"ts": local_ts(), "kind": "scratch-" + row["kind"], "path": row["path"], "size": row["bytes"],
                       "archive": str(dest), "manifest": str(manifest),
                       "verify": "; ".join(verified),
                       "evidence": "; ".join(row["why"])})
    return str(dest)


# Under load drvfs (/mnt/d, the archive root) answers ENOMEM and works a moment later: the borrower find on 2026-11-01,
# and preserve() on 2026-11-02 and 2026-11-28 04:00Z. The 04:00Z ENOMEM was a run-end failure that rang SCRATCH_DIRTY_END;
# the next run archived the same dir clean. Each attempt starts from nothing, so a retry is safe. The waits sum to 35 s,
# a hang guard against a lasting ENOMEM in a reap that runs about 3 h.
PRESERVE_ENOMEM_WAITS_S = (5, 30)


def preserve_retrying(row: dict) -> str:
    """preserve(row), tried again through a short ENOMEM. Any other error, or an ENOMEM that outlasts the waits, raises."""
    for wait in PRESERVE_ENOMEM_WAITS_S + (None,):
        try:
            return preserve(row)
        except OSError as e:
            if e.errno != errno.ENOMEM or wait is None:
                raise
            time.sleep(wait)


def act(row: dict, ctx: Ctx, failures: list[str]) -> int:
    """Re-judge one row, preserve it if asked, delete it. -> bytes freed."""
    ctx.refresh()
    p = Path(row["path"])
    if row["kind"] == "fixture":
        again = judge_fixture(p, ctx, need_sig=True)
    elif row["kind"] == "clone":
        again = judge_clone(p, ctx, need_sig=True)
    else:
        again, inner = judge_session(p, ctx, need_sig=True)
        if inner:
            again = refuse(again, [f"{len(inner)} inner clone(s) still present"])
    if again["verdict"] not in ("DELETE", "ARCHIVE"):
        row.update(verdict=again["verdict"], why=["changed since the scan:"] + again["why"])
        return 0
    row.update({k: v for k, v in again.items() if k not in ("verdict",)})
    row["verdict"] = again["verdict"]
    if row["verdict"] == "ARCHIVE":
        try:
            row["archive"] = preserve_retrying(row)
        except (PreserveFailed, OSError, subprocess.SubprocessError) as e:
            row.update(verdict="REFUSE", why=[f"could not preserve it, so it stays: {e}"] + row["why"])
            if not isinstance(e, Refused):
                failures.append(f"{row['path']}: {e}")
            return 0
    try:
        moved = os.lstat(p).st_ctime_ns != row.get("top_ctime")
    except OSError:
        moved = True
    if moved:                                           # the last moment the top's ctime means anything
        row.update(verdict="REFUSE", why=["its top changed while it was being preserved"])
        return 0
    pin = p.with_name(f".reaping-{os.getpid()}-{PIN.sub('', p.name)}")
    try:
        os.rename(p, pin)
    except OSError as e:
        failures.append(f"pin {p}: {e}")
        row.update(verdict="REFUSE", why=[f"could not pin it: {e}"])
        return 0
    late = pinned_holds(p, pin, row, ctx)
    if late:
        try:
            rename_new(pin, p)
        except FileExistsError:
            failures.append(f"unpin {p}: a new {p.name} stands there; the old tree waits at {pin}")
            row.update(verdict="REFUSE", why=[f"left pinned at {pin}: a new dir took its name"] + late)
            return 0
        except OSError as e:
            failures.append(f"unpin {p}: {e}")
        row.update(verdict="REFUSE", why=["arrived while it was being reaped:"] + late)
        return 0
    try:
        size = row["bytes"] or 0
        shutil.rmtree(pin)
    except OSError as e:
        failures.append(f"rmtree {pin}: {e}")
        row.update(verdict="REFUSE", why=[f"rmtree failed part way: {e}"])
        return 0
    row["verdict"] = "DELETED"
    return size


def pinned_holds(p: Path, pin: Path, row: dict, ctx: Ctx) -> list[str]:
    """The last look, with the path out of reach: anything using it now, or written to it since it was judged."""
    ctx.refresh()                   # rereads a corpus older than CORPUS_REFRESH_S: a reservation filed while it was preserved
    why = ctx.global_holds() + ctx.mounted(pin) + ctx.live.users(pin) + ctx.live.users(p) + ctx.borrows.of(pin) + ctx.borrows.of(p)
    why += ledger_mentions(p, row["kind"], ctx.now) if row["kind"] in ("clone", "session") else []
    tree = Tree(pin, need_sig=True)
    if tree.errors:
        why.append(f"unreadable: {tree.errors[0]}")
    if tree.capped:
        why.append("grew past the walk's cap: not read whole")
    if tree.signature() != row.get("sig"):
        why.append("not the tree that was judged and preserved")     # every entry: an old mtime proves nothing
    return why


def apply_pressed() -> bool:
    """The root disk under the pressure line, or /tmp past its lines: bytes matter more than the count."""
    return free_gb() < pressure_line_gb() or tmp_low(tmp_reading())


def apply_rows(rows: list[dict], ctx: Ctx, max_s: float, failures: list[str], started: float) -> tuple[int, int]:
    """Clones smallest first (biggest first under disk pressure), then session shells, so a shell is judged with its
    clones already gone. Biggest first deferred every ~29 KB ARCHIVE clone behind multi-GB deletes that took minutes
    each (2026-11-18: 1178 s on two clones, 333 deferred). The budget runs from the start of the run: a long scan
    spends it too, or systemd's limit kills the run before it writes its record."""
    freed, deferred = 0, 0
    todo = [r for r in rows if r["verdict"] in ("DELETE", "ARCHIVE")]
    sign = -1 if apply_pressed() else 1
    todo.sort(key=lambda r: (r["kind"] != "clone", sign * (r["bytes"] or 0)))
    for r in todo:
        if max_s and time.time() - started > max_s:
            r["deferred"] = True
            deferred += 1
            continue
        t = time.time()
        freed += act(r, ctx, failures)
        r["act_s"] = round(time.time() - t, 1)      # one 28 KB row once ran 525 s past the budget, unexplained
    return freed, deferred


# Their mkdtemp prefixes. The own_dir trees made today match too: owner_alive holds a marked tree before any age rule.
CHECK_TREE = re.compile(r"(publish_check|wrong_check)_[a-z0-9_]{8}")
# A test runner's TMPDIR for one test: run_selftests.py's selftest_run_*, store_write_census.py's census_tmp_* (a killed
# census strands them: 321 of a selftest's 28 KB repos stood under ~/.seat-tmp/BENCH/census_tmp_* on 2026-11-28).
RUNNER_TMP = re.compile(r"census_tmp_[a-z0-9_]{8}")


def runner_named(p: Path) -> bool:
    """A fixture dir whose name is a runner's or a selftest's own prefix (selftest_*, census_tmp_*, a check tree), or
    that holds the owner marker of selftest_own_dirs.own_dir for itself (owner_marked), whatever its name."""
    return p.name.startswith("selftest_") or bool(CHECK_TREE.fullmatch(p.name)) or bool(RUNNER_TMP.fullmatch(p.name)) \
        or owner_marked(p)


def owner_marked(p: Path) -> bool:
    """`p` holds an own_dir marker that names `p` itself: own_dir made it as a test's or a check's scratch, and the
    marker's process (is_live.process_state) says whether it is still somebody's. A cut self-test's gscensus_* folder,
    named by no rule, held an unmerged repo that failed the reaper's run (2026-12-04). A marker of another path (a copy)
    or one that cannot be read proves nothing."""
    try:
        if not (p / own_dirs().MARK).is_file():
            return False
    except OSError:
        return False
    return own_dirs().owner_alive(p) is not None


def in_runner_dir(root: Path, c: Path) -> bool:
    """A clone inside a runner-named dir at ~/.seat-tmp/<SEAT>/<name>: the fixture sweep removes that dir whole, a day
    untouched and unused, so its repos are not clone rows too. As clone rows each took a full re-judgment, a bundle and
    two /proc scans: 135 such rows made the 10:02 AM PST 2026-11-28 run 5,534 s long (LIVE_RESTORE_RM_SCRATCH_REAP).
    In the /tmp backstop root only a dir with its own owner marker counts: there anyone can pick a name."""
    tr = tmp_root()
    if tr is not None and root == tr:
        return any(d.parent == root and owner_marked(d) for d in c.parents if root in d.parents)
    if root.name not in SEAT_TMP_NAMES:
        return False
    return any(d.parent.parent == root and runner_named(d) for d in c.parents if root in d.parents)


def own_dirs():
    import selftest_own_dirs as O                                      # noqa: PLC0415  (the owner marker's reader)
    return O


_TMP_MKDTEMP = re.compile(r"tmp[a-z0-9_]{8}")


def fixture_dirs() -> list[Path]:
    """~/.seat-tmp/<SEAT>/selftest_*: a selftest's tempfile prefix, so no agent's work lives there."""
    global _FIXTURE_DIRS_CACHE
    env_key = (os.environ.get("SCRATCH_REAP_ROOTS"), os.environ.get("SCRATCH_REAP_TMP"))
    if _FIXTURE_DIRS_CACHE is not None and _FIXTURE_DIRS_CACHE[0] == env_key:
        return list(_FIXTURE_DIRS_CACHE[1])
    mark_name = own_dirs().MARK
    found: list[Path] = []
    seen: set[Path] = set()

    def add(p: Path):
        if p not in seen:
            seen.add(p)
            found.append(p)

    for r in roots():
        if r.name not in SEAT_TMP_NAMES:
            continue
        try:
            seat_entries = list(os.scandir(r))
        except OSError:
            continue
        for se in seat_entries:
            try:
                if not se.is_dir(follow_symlinks=False):
                    continue
            except OSError:
                continue
            try:
                with os.scandir(se.path) as it:
                    for e in it:
                        try:
                            if not e.is_dir(follow_symlinks=False):
                                continue
                        except OSError:
                            continue
                        n = e.name
                        if (n.startswith("selftest_") or _TMP_MKDTEMP.fullmatch(n)
                                or CHECK_TREE.fullmatch(n) or RUNNER_TMP.fullmatch(n)):
                            add(Path(e.path))
                            continue
                        # Skip checking .selftest_own_dir on cached unchanged empty dirs known to have no marker.
                        try:
                            st = e.stat(follow_symlinks=False)
                        except OSError:
                            continue
                        hit = _seat_tmp_empty_hit(e.path, st)
                        if hit is not None and not hit[3]:
                            continue
                        if os.path.isfile(os.path.join(e.path, mark_name)):
                            p = Path(e.path)
                            if owner_marked(p):
                                add(p)
            except OSError:
                continue
    tr = tmp_root()
    if tr is not None:                  # a selftest run without the runner's TMPDIR makes them straight in /tmp
        try:
            with os.scandir(tr) as it:
                for e in it:
                    try:
                        if not e.is_dir(follow_symlinks=False):
                            continue
                    except OSError:
                        continue
                    n = e.name
                    if n.startswith("selftest_") or _TMP_MKDTEMP.fullmatch(n):
                        add(Path(e.path))
                    elif os.path.isfile(os.path.join(e.path, mark_name)):
                        p = Path(e.path)
                        if owner_marked(p):
                            add(p)
        except OSError:
            pass
    _FIXTURE_DIRS_CACHE = (env_key, list(found))
    return found


_COMMITTED_SAVES: dict[int, set[str]] | None = None       # size -> blob shas of the .rws origin/main tracks


def committed_saves() -> dict[int, set[str]]:
    """The .rws blobs origin/main tracks in this repo (SCRATCH_REAP_SAVE_REPO overrides), by size. Unreadable -> {}:
    every save is then work, as before."""
    global _COMMITTED_SAVES, _WALK_CACHE_DIRTY
    if _COMMITTED_SAVES is None:
        repo = os.environ.get("SCRATCH_REAP_SAVE_REPO") or str(Path(__file__).resolve().parents[3])
        repo_abs = os.path.abspath(repo)
        _COMMITTED_SAVES = {}
        try:
            with child_time("git rev-parse"):
                rt = subprocess.run(["git", "-C", repo, "rev-parse", "-q", "--verify", "origin/main^{commit}"],
                                    # budget: danger=a hung git holds the hourly reaper; evidence=rev-parse origin/main; longest=0.05s (measured 2026-12-13)
                                    capture_output=True, text=True, timeout=60)
            tip = rt.stdout.strip() if rt.returncode == 0 else ""
        except (OSError, subprocess.SubprocessError):
            tip = ""
        wc = _walk_cache()
        cs_cache = wc.get("committed_saves")
        if tip and isinstance(cs_cache, dict) and cs_cache.get("repo") == repo_abs and isinstance(cs_cache.get("saves"), dict):
            old_tip = cs_cache.get("tip") or ""
            reuse = old_tip == tip
            if not reuse and old_tip:
                try:
                    anc = subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", old_tip, tip],
                                         # budget: danger=a hung git holds the hourly reaper; evidence=merge-base on hourly delta; longest=0.2s (measured 2026-12-13)
                                         capture_output=True, text=True, timeout=60)
                    if anc.returncode == 0:
                        df = subprocess.run(["git", "-C", repo, *GIT_PACK_LIMITS, "diff", "--name-only", f"{old_tip}..{tip}"],
                                            # budget: danger=a hung git holds the hourly reaper; evidence=diff --name-only on hourly delta; longest=0.2s (measured 2026-12-13)
                                            capture_output=True, text=True, timeout=60)
                        if df.returncode == 0 and not any(ln.endswith(".rws") for ln in df.stdout.splitlines()):
                            reuse = True
                            cs_cache["tip"] = tip
                            _WALK_CACHE_DIRTY = True
                except (OSError, subprocess.SubprocessError):
                    pass
            if reuse:
                for sz_s, shas in cs_cache["saves"].items():
                    if sz_s.isdigit() and isinstance(shas, list):
                        _COMMITTED_SAVES[int(sz_s)] = set(shas)
                return _COMMITTED_SAVES
        try:
            # Never pass -l to ls-tree: reading every blob header maps the multi-GB packfile into cgroup page cache.
            # Walk only tree objects, then look up cached .rws blob sizes (content-addressed, immutable).
            with child_time("git ls-tree"):
                r = subprocess.run(["git", "-C", repo, *GIT_PACK_LIMITS, "ls-tree", "-r", "origin/main"], capture_output=True,
                                   text=True, timeout=60)
        except (OSError, subprocess.SubprocessError):
            return _COMMITTED_SAVES
        if r.returncode != 0:
            return _COMMITTED_SAVES
        blobs: list[str] = []
        for line in r.stdout.splitlines():
            meta, _, path = line.partition("\t")
            f = meta.split()
            if path.endswith(".rws") and len(f) == 3 and f[1] == "blob":
                blobs.append(f[2])
        if blobs:
            size_cache = wc.get("save_sizes")
            if not isinstance(size_cache, dict):
                size_cache = {}
                wc["save_sizes"] = size_cache
            missing = []
            for sha in dict.fromkeys(blobs):
                sz = size_cache.get(sha)
                if isinstance(sz, int):
                    _COMMITTED_SAVES.setdefault(sz, set()).add(sha)
                else:
                    missing.append(sha)
            if missing:
                try:
                    with child_time("git cat-file"):
                        r2 = subprocess.run(["git", "-C", repo, *GIT_PACK_LIMITS, "cat-file", "--batch-check=%(objectname) %(objectsize)"],
                                            # budget: danger=a hung git holds the hourly reaper; evidence=cat-file batch-check on 8 .rws blobs; longest=0.2s (measured 2026-12-13)
                                            input="\n".join(missing) + "\n", capture_output=True, text=True, timeout=60)
                except (OSError, subprocess.SubprocessError):
                    return _COMMITTED_SAVES
                if r2.returncode != 0:
                    return _COMMITTED_SAVES
                for line in r2.stdout.splitlines():
                    parts = line.split()
                    if len(parts) == 2 and parts[1].isdigit():
                        sz = int(parts[1])
                        _COMMITTED_SAVES.setdefault(sz, set()).add(parts[0])
                        size_cache[parts[0]] = sz
                        _WALK_CACHE_DIRTY = True
        if tip:
            wc["committed_saves"] = {
                "repo": repo_abs, "tip": tip,
                "saves": {str(sz): sorted(shas) for sz, shas in _COMMITTED_SAVES.items()},
            }
            _WALK_CACHE_DIRTY = True
    return _COMMITTED_SAVES


def is_committed_save(p: Path) -> bool:
    """A .rws whose bytes are a blob origin/main already tracks: a copy of a committed save, not work
    (OPS_TMP_DRAIN_RESTORE_DEVU: git-less repo copies in /tmp held world/*.rws and were never reaped)."""
    try:
        size = os.lstat(p).st_size
        shas = committed_saves().get(size)
        if not shas or not stat.S_ISREG(os.lstat(p).st_mode):
            return False
        h = hashlib.sha1(b"blob %d\0" % size)
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest() in shas
    except OSError:
        return False


def keeps_work(p: Path) -> bool:
    """A directory with a git repo (a .git, or a bare repo's HEAD+objects+refs) or a savegame anywhere inside is work,
    not a fixture; a save that is a byte copy of one origin/main tracks is not. A walk error says yes."""
    bad = []
    for dp, dns, fns in os.walk(p, onerror=bad.append):
        if ".git" in dns or ".git" in fns or ("HEAD" in fns and "objects" in dns and "refs" in dns) \
                or any(f.endswith(".rws") and not is_committed_save(Path(dp) / f) for f in fns):
            return True
    return bool(bad)


def handed_over(p: Path, tree: Tree | None = None, keeps: bool | None = None) -> bool:
    """A fixture dir sweep_fixtures leaves to the clone judgment: a git repo or a save inside a name that proves nothing.
    A selftest_ or census_tmp_ name under ~/.seat-tmp is a runner's own prefix, and a check tree's name is publish's or a
    selftest's own (CHECK_TREE); in /tmp anyone can pick it."""
    if owner_marked(p):
        return False                    # its own marker names its owner: no name of anyone else's
    tr = tmp_root()
    named = p.name.startswith("selftest_") or bool(CHECK_TREE.fullmatch(p.name)) or bool(RUNNER_TMP.fullmatch(p.name))
    if not (not named or (tr is not None and p.parent == tr)):
        return False
    if keeps is not None:
        return keeps
    return tree_keeps_work(tree) if tree is not None else keeps_work(p)


def sweep_fixtures(ctx: Ctx, apply: bool, deadline: float) -> dict:
    """Remove selftest fixtures a day untouched. run_selftests.py cleans its own; this catches a test run by hand or
    killed. Nothing is archived: the commits in a fixture's `c` clone are unpushed by construction. A path anything
    uses, mounts or borrows from, or that cannot be read whole, stays."""
    global _FIXTURE_DIRS_CACHE
    out = {"removed": 0, "bytes": 0, "young": 0, "held": 0, "deferred": 0, "failed": []}
    for p in fixture_dirs():
        if apply and deadline and time.time() > deadline:
            out["deferred"] += 1
            continue
        try:
            st = p.lstat() if not guard(p) else None
        except OSError:
            st = None
        owner = own_dirs().owner_alive(p) if st is not None else None
        if st is None or not stat.S_ISDIR(st.st_mode) or owner or (owner is None and os.path.lexists(p / own_dirs().MARK)):
            out["held"] += 1                    # a marker that names an owner who may live, or that cannot be read
            continue
        if ctx.now - max(touched(st)) < FIXTURE_TTL_S:
            out["young"] += 1
            continue
        if _young_cached(p, ctx.now, FIXTURE_TTL_S) is not None:
            out["young"] += 1
            continue
        if not owner_marked(p) and _tmp_work_witness_hit(p) and handed_over(p, keeps=True):
            out["held"] += 1
            continue
        tree = Tree(p, need_sig=False)
        if tree.capped or tree.errors or tree.vanished or handed_over(p, tree):
            if not (tree.capped or tree.errors or tree.vanished) and tree_keeps_work(tree):
                _record_tmp_work_witness(p, tree)
            out["held"] += 1
        elif ctx.now - tree.newest < FIXTURE_TTL_S:
            _record_young(p, tree)
            out["young"] += 1
        elif ctx.global_holds() or ctx.mounted(p) or ctx.live.users(p) or ctx.borrows.of(p):
            out["held"] += 1
        else:
            try:
                if apply:
                    if time.time() - ctx.live.taken > FIXTURE_RECHECK_S:     # a sweep of hundreds outlives its snapshot
                        ctx.refresh()
                        again = Tree(p, need_sig=False)
                        if ctx.global_holds() or ctx.live.users(p) or ctx.borrows.of(p) or again.errors \
                                or again.capped or again.vanished \
                                or ctx.now - again.newest < FIXTURE_TTL_S:
                            out["held"] += 1
                            continue
                    try:
                        shutil.rmtree(p)
                    except FileNotFoundError:
                        raise                   # its own test removed it first: held, as before
                    except OSError as e:
                        out["failed"].append(f"remove fixture {p}: {e.strerror or e}")    # run() fails the run on these
                        raise
                out["removed"] += 1
                out["bytes"] += tree.size
            except OSError:
                out["held"] += 1
    if apply and out["removed"]:
        _FIXTURE_DIRS_CACHE = None
    return out


def pressure_line_gb() -> float:
    """-> the root disk's pressure line: SCRATCH_REAP_PRESSURE_GB, else the value of ops_watch's DISK_TWO_DAYS target
    on disk.root_free_gb in ops_watch_rules.json beside this file (RM_OPS_WATCH_RULES overrides), else PRESSURE_GB.
    One decider: the warning flag and the reaper's pressure start move together
    (design/specs/2026-12-17-root-two-days-line/boundary.md)."""
    env = os.environ.get("SCRATCH_REAP_PRESSURE_GB")
    if env is not None:
        return float(env)
    try:
        doc = json.loads(settings_path(Path(os.environ.get("RM_OPS_WATCH_RULES", Path(__file__).resolve().parent / "ops_watch_rules.json"))).read_text())
        for t in doc.get("targets") or []:
            if t.get("tag") == "DISK_TWO_DAYS" and t.get("key") == "disk.root_free_gb":
                return float(t["value"])
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        pass
    return PRESSURE_GB


def tmp_alarm_lines() -> tuple[float, float]:
    """-> (used-% line, GB-free line) of ops_watch's TMP_FULL alarm, from ops_watch_rules.json beside this file
    (RM_OPS_WATCH_RULES overrides); TMP_PRESSURE_PCT / TMP_PRESSURE_GB when it cannot be read."""
    found = {}

    def walk(o):
        if isinstance(o, dict):
            if o.get("tag") == "TMP_FULL" and o.get("key") in ("disk.tmp_used_pct", "disk.tmp_free_gb"):
                found[o["key"]] = float(o["value"])
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    try:
        walk(json.loads(settings_path(Path(os.environ.get("RM_OPS_WATCH_RULES", Path(__file__).resolve().parent / "ops_watch_rules.json"))).read_text()))
    except (OSError, ValueError, TypeError, KeyError):
        pass
    return found.get("disk.tmp_used_pct", TMP_PRESSURE_PCT), found.get("disk.tmp_free_gb", TMP_PRESSURE_GB)


def tmp_pressure_lines() -> tuple[float, float]:
    """-> (used-% trigger, GB-free trigger): the alarm's lines moved a margin earlier, so the drain starts before
    TMP_FULL fires. SCRATCH_REAP_TMP_PRESSURE_PCT / _GB set a trigger outright."""
    pct, gb = tmp_alarm_lines()
    return (float(os.environ.get("SCRATCH_REAP_TMP_PRESSURE_PCT", pct - TMP_PRESSURE_MARGIN_PCT)),
            float(os.environ.get("SCRATCH_REAP_TMP_PRESSURE_GB", gb + TMP_PRESSURE_MARGIN_GB)))


def tmp_low(t: dict | None) -> bool:
    """A /tmp reading past the pressure triggers (tmp_pressure_lines): too little free or too much used."""
    tpct, tline = tmp_pressure_lines()
    return bool(t) and (t["free_gb"] < tline or (t["used_pct"] or 0) > tpct)


def tmp_idle_s() -> float:
    """The idle line: TMP_IDLE_H, or TMP_PRESSURE_IDLE_H (whichever is shorter) while /tmp reads low right now."""
    idle = float(os.environ.get("SCRATCH_REAP_TMP_IDLE_HOURS", TMP_IDLE_H)) * 3600
    if tmp_low(tmp_reading()):
        idle = min(idle, float(os.environ.get("SCRATCH_REAP_TMP_PRESSURE_IDLE_HOURS", TMP_PRESSURE_IDLE_H)) * 3600)
    return idle


def sweep_tmp(ctx: Ctx, apply: bool, deadline: float, root: Path | None = None,
              idle_s: float | None = None) -> tuple[dict, list[dict]]:
    """The /tmp backstop (TMP_SCRATCH_ENFORCE_MUTANTS_CLEAN_UP): what agents and tools write to literal /tmp paths,
    which no per-run TMPDIR reaches. A top-level entry of OUR uid goes when nothing inside it was touched for
    TMP_IDLE_H (the newest mtime/ctime of anything inside) and nothing holds it: no process uses,
    names or listens under it, no mount, no borrower, and the walk read it whole. Sockets, fifos, devices, protected
    names, selftest fixtures (sweep_fixtures, 24 h) and anything holding a git repo or a save (the clone judgment,
    bundle unique first) are not this sweep's. Nothing is archived: /tmp is a tmpfs, lost whole at every reboot, so
    what sits there was never kept; the work that matters (repos, saves) goes the clone way instead.
    root/idle_s: the seat TMPDIR backstop runs this same sweep on each ~/.seat-tmp/<SEAT> (seat_tmp_roots) at
    SEAT_TMP_IDLE_H; there TMP_PROTECTED keeps the claude-<uid> session tree and the fixture list keeps selftest_ dirs.
    -> (summary, [one row per removal])."""
    out = {"root": None, "removed": 0, "bytes": 0, "young": 0, "held": 0, "work": 0, "skipped": 0, "deferred": 0,
           "errors": [], "failed": []}
    tr = tmp_root() if root is None else root
    if tr is None or not tr.is_dir():
        return out, []
    out["root"] = str(tr)
    if ctx.global_holds():
        out["errors"].append("global holds: every /tmp entry kept: " + "; ".join(ctx.global_holds()[:2]))
        return out, []
    idle, uid, done, pinned, batch = tmp_idle_s() if idle_s is None else idle_s, os.getuid(), [], [], 0.0
    fixtures = set(fixture_dirs())
    try:
        names = sorted(os.listdir(tr))
    except OSError as e:
        out["errors"].append(f"{tr}: {e.strerror}")
        return out, []
    for name in names:
        p = tr / name
        try:
            st = os.lstat(p)
        except FileNotFoundError:
            continue
        except OSError as e:
            out["errors"].append(f"{p}: {e.strerror}")
            continue
        if st.st_uid != uid or TMP_PROTECTED.match(PIN.sub("", name)) or p in fixtures \
                or not (stat.S_ISDIR(st.st_mode) or stat.S_ISREG(st.st_mode) or stat.S_ISLNK(st.st_mode)) \
                or (not stat.S_ISLNK(st.st_mode) and guard(p)):
            out["skipped"] += 1         # not ours, a name we never judge, a fixture, a socket/fifo/device, SCRATCH_REAP_PROTECTED
            continue
        if apply and deadline and time.time() > deadline:
            out["deferred"] += 1
            continue
        isdir = stat.S_ISDIR(st.st_mode)
        if stat.S_ISREG(st.st_mode) and name.endswith(".rws") and not is_committed_save(p):
            out["work"] += 1
            continue
        newest, size = max(touched(st)), st.st_size
        if ctx.now - newest < idle:
            out["young"] += 1
            continue
        orig = tr / PIN.sub("", name)                   # a crash's pin answers to its original name too
        if _tmp_used(ctx, p, orig) or ctx.mounted(p):
            out["held"] += 1
            continue
        # A recent top stamp or an independent hold is enough to keep the tree. An old top stamp
        # says nothing about in-place writes below it. Walk every potential removal.
        tree = None
        if isdir:
            if os.path.lexists(p / ".git") or _tmp_work_witness_hit(p):   # already the clone judgment's, as in keeps_work
                out["work"] += 1
                continue
            hit = _young_cached_full(p, ctx.now, idle)
            if hit is not None and hit[2] is not None:
                out["work" if hit[2] else "young"] += 1
                continue
            tree = Tree(p, need_sig=False)              # single walk collects age, size, work markers; sig only on deletion
            if tree.capped or tree.errors or tree.vanished:
                out["held"] += 1
                continue
            if tree_keeps_work(tree):
                _record_tmp_work_witness(p, tree)
                out["work"] += 1                        # a clone or a save: the clone judgment's, bundle first
                continue
            newest, size = tree.newest, tree.size
            if ctx.now - newest < idle:
                _record_young(p, tree, keeps=False)
                out["young"] += 1
                continue
        row = {"kind": "tmp" if root is None else "seat-tmp", "path": str(p), "bytes": size, "age_h": round((ctx.now - newest) / 3600, 1),
               "verdict": "DELETE", "why": [f"nothing inside touched for {idle / 3600:g} h; no process, mount or borrower"]}
        if not apply:
            done.append(row)
            out["removed"] += 1
            out["bytes"] += size
            continue
        try:
            if time.time() - ctx.live.taken > FIXTURE_RECHECK_S:         # a long sweep outlives its /proc reading
                ctx.refresh()
            again = Tree(p, need_sig=True) if isdir else None
            st2 = os.lstat(p)
            newest2 = again.newest if again else max(touched(st2))
            if ctx.global_holds() or _tmp_used(ctx, p, orig) or (again and (again.errors or again.capped or again.vanished)) \
                    or ctx.now - newest2 < idle or (st2.st_ino, st2.st_dev) != (st.st_ino, st.st_dev):
                out["held"] += 1
                continue
            pin = p if PIN.match(name) else tr / f".reaping-{os.getpid()}-{name}"
            if pin != p:
                os.rename(p, pin)                       # a crash between here and the removal leaves a pin: judged again
            pinned.append((p, pin, orig, isdir, row, size, again.signature() if isdir else touched(os.lstat(pin))))
            batch = batch or time.time()
            if time.time() - batch > TMP_BATCH_S:
                _tmp_flush(ctx, pinned, out, done)
                batch = 0.0
        except OSError as e:
            out["errors"].append(f"{p}: {e.strerror}")
            out["held"] += 1
    _tmp_flush(ctx, pinned, out, done)
    return out, done


def _restore(pin: Path, p: Path) -> bool:
    """run_tmp.restore: an atomic no-replace rename back; False keeps the pin (judged again next sweep)."""
    try:
        here = str(Path(__file__).resolve().parents[1] / "rimflow")
        if here not in sys.path:
            sys.path.insert(0, here)
        import run_tmp
        return run_tmp.restore(str(pin), str(p))
    except Exception:  # noqa: BLE001 - no way to promise no-replace: the pin stays
        return False


def _tmp_used(ctx: Ctx, *paths: Path) -> bool:
    """A process uses, names or listens under any of these names, or a borrower names one."""
    return any(ctx.live.users(x) or ctx.borrows.of(x) for x in dict.fromkeys(paths))


TMP_BATCH_S = 60       # an entry sits renamed aside at most about this long before the look that frees or restores it


def _tmp_flush(ctx: Ctx, pinned: list, out: dict, done: list):
    """Free or restore every entry sweep_tmp pinned since the last flush."""
    if not pinned:
        return
    # one /proc look AFTER every rename (a Live costs seconds, so one per batch, not per entry): a process that
    # entered or opened an entry between the last look and its rename now shows under the pin, and it goes back
    looked = False
    try:
        ctx.refresh()
        looked = True
    except Exception as e:  # noqa: BLE001
        out["errors"].append(f"post-rename look failed, every pinned entry restored: {e}")
    for p, pin, orig, isdir, row, size, sig in pinned:
        try:
            now = Tree(pin, need_sig=True) if isdir else None          # written to while it waited for the batch: back it goes
            changed = (now.errors or now.capped or now.signature() != sig) if isdir else touched(os.lstat(pin)) != sig
            if not looked or changed or ctx.global_holds() or ctx.mounted(pin) or _tmp_used(ctx, pin, p, orig):
                if pin != p and not _restore(pin, p):       # never over a new entry made under the name meanwhile
                    out["errors"].append(f"{p}: name taken again while pinned (or no no-replace rename); {pin.name} stays to be judged again")
                out["held"] += 1
                continue
            try:
                shutil.rmtree(pin) if isdir else os.unlink(pin)
            except OSError as e:
                out["failed"].append(f"remove {pin}: {e.strerror}")    # run() fails the run on these
                raise
            row["verdict"] = "DELETED"
            done.append(row)
            out["removed"] += 1
            out["bytes"] += size
        except OSError as e:
            out["errors"].append(f"{p}: {e.strerror}")
            out["held"] += 1
    pinned.clear()


def run_root_is_ours() -> bool:
    """The per-run TMPDIR root (run_tmp.root) is this run's to sweep: a run with no roots of its own, a named run root, or
    a run root inside this run's roots. Guardian names its roots, and its dead runs' dirs were never swept (936 stood
    there on 2026-12-31)."""
    if os.environ.get("SCRATCH_REAP_ROOTS") is None or os.environ.get("RM_RUN_TMP_ROOT"):
        return True
    here = str(Path(__file__).resolve().parents[1] / "rimflow")
    if here not in sys.path:
        sys.path.insert(0, here)
    import run_tmp
    rt = Path(os.path.realpath(run_tmp.root()))
    return any(Path(os.path.realpath(r)) in rt.parents for r in roots())


def drop_empty_projects() -> int:
    """<SEAT>/claude-<uid>/<project>/ that is empty and older than the TTL. A session's removal leaves its project folder,
    and nothing else took it: 7,563 stood in Archmagi's seat folder (2027-01-01). rmdir takes an empty folder alone."""
    n, now, ttl = 0, time.time(), ttl_s()
    for r in roots():
        if r.name not in SEAT_TMP_NAMES:
            continue
        for s in glob.glob(str(r / "*" / "claude-*" / "*")):
            try:
                st = os.lstat(s)
                if stat.S_ISDIR(st.st_mode) and now - max(touched(st)) >= ttl:
                    os.rmdir(s)
                    n += 1
            except OSError:         # it holds something, or it went by itself
                continue
    return n


def sweep_run_tmp(deadline: float = 0) -> dict:
    """Remove the TMPDIRs of runs that are over (rimflow/run_tmp.py): this hourly run is what removes them."""
    try:
        here = str(Path(__file__).resolve().parents[1] / "rimflow")
        if here not in sys.path:
            sys.path.insert(0, here)
        import run_tmp
        r = run_tmp.sweep(deadline=deadline)
        return {"root": r["root"], "removed": len(r["removed"]), "live": r["live"], "work": len(r["work"]),
                "errors": r["errors"][:3]}
    except Exception as e:  # noqa: BLE001 - a backstop never kills the run it rides on
        return {"errors": [f"{type(e).__name__}: {str(e)}"]}


# ---------------------------------------------------------------- sanity: speak up at both ends of a run
def sanity_limits() -> dict:
    p = os.environ.get("SCRATCH_REAP_SANITY") or str(Path(__file__).with_name("scratch_reap_sanity.json"))
    return json.loads(Path(p).read_text())


def rm_scratch() -> Path:
    return Path(os.environ.get("SCRATCH_REAP_RM_SCRATCH", RM / "scratch"))


def unique_gb(p: Path) -> float | None:
    """One du over the tree counts a hardlink once: clones share their packs. None: no reading. The size is a reading,
    not a sanity line (OP-20261202T1020Z), so None raises nothing; it never reads as 0."""
    if not p.is_dir():
        return 0.0
    try:
        r = progress_guard.run(["du", "-s", "-B1", str(p)])
    except subprocess.TimeoutExpired:
        return None
    if r.returncode != 0:       # du prints the total of what it could read: a partial sum under-reports the limit
        return None
    return round(int(r.stdout.split()[0]) / 1e9, 2) if r.stdout.strip() else None


def pool_measures() -> dict:
    """The worker pool, as its cap sees it. It counts runs/clones alone; rm/scratch has its own lines."""
    try:
        import scratch_clone
        # count and fresh cached bytes: ops_watch refreshes pool_sizes.json every 12 min; max_refresh=0 avoids
        # force-walking 4 multi-GB pool clones twice per reaper pass (~2.4 GB cgroup file+slab).
        d = scratch_clone.pool_reading(risk=False, cached_sizes=True, max_refresh=0)
        return {k: d.get(j) for k, j in (("pool_clones", "count"), ("pool_clones_cap", "max_clones"), ("pool_gb", "gb"),
                                         ("pool_floor_margin_gb", "margin_gb"))}
    except Exception:  # noqa: BLE001 - a sanity reading never kills the run it reports on
        return {"pool_clones": None, "pool_clones_cap": None, "pool_gb": None, "pool_floor_margin_gb": None}


def fixture_age_h(p: Path, now: float, ttl: float | None = None) -> float | None:
    """Hours since anything inside a fixture (or a session dir) was touched: the SAME newest-content reading the sweep
    judges YOUNG by. A directory's own mtime is not it (an epoch-stamped dir holding fresh files read 498211 h old while the reaper
    rightly kept it). A tree the walk cannot read whole falls back to the directory's own stamps. A dir gone before its
    walk has no age: its Tree.newest stays 0.0, which read now/3600 = 498311 h (OPS_SCRATCH_DIRT_MEASURE_AT_END_HPCK)."""
    if ttl is not None:
        hit = _young_cached(p, now, ttl)
        if hit is not None:
            return max(0.0, now - hit[0]) / 3600
    try:
        tree = Tree(p, need_sig=False)
        if str(p) in tree.vanished:
            return None
        if not (tree.capped or tree.errors):
            if ttl is not None and now - tree.newest < ttl:
                _record_young(p, tree)
            return max(0.0, now - tree.newest) / 3600
        st = p.lstat()
        return max(0.0, now - max(touched(st))) / 3600
    except OSError:
        return None


def _dir_is_stale(p: Path, now: float, ttl: float) -> bool:
    """Fast staleness check for session dirs at sanity_start: short-circuits on the first entry within ttl."""
    hit = _young_cached(p, now, ttl)
    if hit is not None:
        return False
    reads, reads_under = is_live.upkeep(p)
    d_str = str(p)
    try:
        st = os.lstat(d_str)
    except OSError:
        return False
    if d_str not in reads and not d_str.startswith(reads_under) and now - max(touched(st)) < ttl:
        return False
    stack = [d_str]
    n = 0
    newest = max(touched(st)) if (d_str not in reads and not d_str.startswith(reads_under)) else 0.0
    while stack:
        cur = stack.pop()
        try:
            it = os.scandir(cur)
        except OSError:
            return now - max(touched(st)) >= ttl
        with it:
            for e in it:
                n += 1
                if n > WALK_CAP:
                    return now - max(touched(st)) >= ttl
                try:
                    est = e.stat(follow_symlinks=False)
                    isdir = e.is_dir(follow_symlinks=False)
                except OSError:
                    continue
                if e.path not in reads and not e.path.startswith(reads_under):
                    t = max(touched(est))
                    if now - t < ttl:
                        return False
                    if t > newest:
                        newest = t
                if isdir:
                    stack.append(e.path)
    return newest > 0 and now - newest >= ttl


def measure(now: float, rows: list[dict] | None, prev: dict) -> dict:
    """The readings. Before work, `rows` is None and what only a judged run knows comes from the last run's record."""
    fx_ages = []
    for p in fixture_dirs():
        hit = _young_cached_full(p, now, FIXTURE_TTL_S)
        if hit is not None:
            if handed_over(p, keeps=hit[2]):
                continue
            fx_ages.append(max(0.0, now - hit[0]) / 3600)
            continue
        if not owner_marked(p) and _tmp_work_witness_hit(p) and handed_over(p, keeps=True):
            continue
        tree = Tree(p, need_sig=False)
        kw = tree_keeps_work(tree)
        if handed_over(p, tree, keeps=kw):      # a clone row already: counted here too, 1201 of 1222 'stale' were these (2026-11-16)
            if not (tree.capped or tree.errors or tree.vanished):
                if kw:
                    _record_tmp_work_witness(p, tree)
                if now - tree.newest < FIXTURE_TTL_S:
                    _record_young(p, tree, keeps=kw)
            continue
        if str(p) in tree.vanished:
            continue
        if not (tree.capped or tree.errors):
            if now - tree.newest < FIXTURE_TTL_S:
                _record_young(p, tree, keeps=kw)
            age = max(0.0, now - tree.newest) / 3600
        else:
            try:
                age = max(0.0, now - max(touched(p.lstat()))) / 3600
            except OSError:
                age = None
        if age is not None:
            fx_ages.append(age)
    # Session dirs: the count is a reading only (eight workers keep hundreds young); the line is on the ones past the TTL
    # by the sweep's own newest-content age (OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF). At the end, the run's rows say it.
    sess = [Path(s) for r in roots() for s in glob.glob(str(r / "*" / "claude-*" / "*" / "*")) if UUID.match(os.path.basename(s))]
    sessions = len(sess)
    ttl = ttl_s()
    if rows is None:
        stale_sess = sum(1 for s in sess if _dir_is_stale(s, now, ttl))
    else:
        stale_sess = sum(1 for r in rows if r["kind"] == "session" and r["verdict"] not in ("DELETED", "YOUNG"))
    scratch = rm_scratch()
    m = pool_measures()
    # rm_scratch_gb is a reading, not a sanity line (OP-20261202T1020Z); running du -s over rm/scratch twice a run
    # walked ~2M files and charged 1.8 GB slab each time. Compute from judged rows at end and carry prev at start.
    if rows is None:
        scratch_gb = prev.get("rm_scratch_gb") if scratch.is_dir() else 0.0
        if scratch_gb is None:
            scratch_gb = 0.0
    else:
        top = str(scratch.resolve()) + os.sep
        scratch_gb = round(sum(r["bytes"] or 0 for r in rows if r.get("kind") == "clone" and r.get("verdict") != "DELETED"
                               and r.get("path") and (str(Path(r["path"]).resolve()) + os.sep).startswith(top)) / 1e9, 2)
    m.update(rm_scratch_clones=len(find_clones(scratch)) if scratch.is_dir() else 0, rm_scratch_gb=scratch_gb,
             selftest_dirs=len(fx_ages), selftest_stale=sum(1 for a in fx_ages if a * 3600 >= FIXTURE_TTL_S),
             session_dirs=sessions, session_stale=stale_sess,
             root_disk_pct=round(100 * (lambda u: u.used / u.total)(shutil.disk_usage(disk_path())), 1))
    if rows is None:
        m.update(refused=(prev.get("counts") or {}).get("REFUSE"), refused_gb=round(prev.get("refused_bytes", 0) / 1e9, 2),
                 oldest_h=round(max(fx_ages + [prev.get("oldest_h") or 0.0]), 1))
    else:
        left = [r for r in rows if r["verdict"] not in ("DELETED", "YOUNG")]
        bad = [r for r in rows if r["verdict"] == "REFUSE"]
        # rm/scratch clones the run LEFT: young work is a reading, never dirt at the end (2026-11-06, 17 young clones of
        # a live session read "rm_scratch_clones 17 over 8"; OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ). The count stays a
        # reading for ops_watch's clones-outside-the-pool rule.
        top = str(scratch.resolve()) + os.sep
        m.update(refused=len(bad), refused_gb=round(sum(r["bytes"] or 0 for r in bad) / 1e9, 2),
                 rm_scratch_left=sum(1 for r in left if r.get("kind") == "clone" and r.get("path")
                                     and (str(Path(r["path"]).resolve()) + os.sep).startswith(top)),
                 oldest_h=round(max([r["age_h"] or 0.0 for r in left] + fx_ages, default=0.0), 1))
    return m


def judge_sanity(phase: str, m: dict) -> list[str]:
    """-> every line this reading is over, by the limits of that end of the run. No reading is a problem, never a pass."""
    lim = sanity_limits()[phase]
    out = []
    # The pool's count cap and disk floor are readings here: ops_watch disk.pool_breach decides them live, and judging
    # them again rang three alarms on one dip (2026-12-14 00:40Z; OPS_SCRATCH_DIRT_MEASURE_AT_START_SANF).
    for key, line in lim.items():
        if m.get(key) is None:
            out.append(f"{key}: no reading")
        elif m[key] > line:
            out.append(f"{key} {m[key]} over {line}")
    return out


def refusal_reasons(rows: list[dict], top: int = 4) -> list[str]:
    """The residual, by why: the first reason of each refused row with its paths taken out."""
    n: dict[str, list] = {}
    for r in rows:
        if r["verdict"] == "REFUSE":
            why = re.sub(r"\S*/\S*:? ?", "", (r["why"] or ["?"])[0])[:60]
            n.setdefault(why, [0, 0])
            n[why][0] += 1
            n[why][1] += r["bytes"] or 0
    return [f"{c} refused, {human(b)}: {w}" for w, (c, b) in sorted(n.items(), key=lambda kv: -kv[1][1])[:top]]


def sanity_write(sd: Path, phase: str, m: dict, problems: list[str], residual: list[str] | None = None):
    """On disk before the work starts: the Dispatcher reads this, so a run that dies has already spoken. A new start
    drops the last run's end, whose alarm belongs to that run, but keeps it as `prev_end`: without it the end read a
    clean 0 for the ~50 min a run lasts (RIMMANDRAKE_HOLD_SCRATCH_DIRTY_END_WHILE_CLEANER_RUNS)."""
    p = sd / "sanity.json"
    try:
        old = json.loads(p.read_text())
        old = old if isinstance(old, dict) else {}
    except (OSError, ValueError):
        old = {}
    if phase == "start":
        prev = old.get("end") or old.get("prev_end")
        rec = {"prev_end": prev} if isinstance(prev, dict) else {}
    else:
        rec = old
        rec.pop("prev_end", None)
    rec[phase] = {"at": time.time(), "measures": m, "problems": problems, "residual": residual or []}
    write_json(p, rec)
    durable(p)
    durable(sd, False)


# The run's heartbeat in the sanity record (OPS_SCRATCH_OUTSIDE_READING_RESTORE_WLTC). The phase rows are stamped only
# at a run's start and end, and a run at the idle IO class took 137 min (2026-11-25), so ops_watch read a working run as
# a frozen record past its 150 min line. `beat` says the run still moves; a hung run stops beating and still alarms.
# BEAT_EVERY_S bounds the rewrites (one small fsynced file a minute), far inside the 150 min line it feeds.
BEAT_EVERY_S = 60
_BEAT_DIR: Path | None = None     # set by run() on --apply: a dry run and a bare test Ctx never write the record
_BEAT_AT = 0.0


def sanity_beat(sd: Path | None = None):
    """Stamp `beat` in the sanity record, at most once a BEAT_EVERY_S. Never raises: a missing or torn record is left as
    it is (the run's start owns the record; ops_watch already alarms on a torn one)."""
    global _BEAT_AT
    sd = sd if sd is not None else _BEAT_DIR
    now = time.time()
    if sd is None or now - _BEAT_AT < BEAT_EVERY_S:
        return
    _BEAT_AT = now
    p = sd / "sanity.json"
    try:
        rec = json.loads(p.read_text())
        if not isinstance(rec, dict):
            return
        rec["beat"] = now
        write_json(p, rec)
    except (OSError, ValueError):
        return


def sanity_start(sd: Path, now: float) -> dict:
    """Never raises: a bad reading or limits file is said aloud in the record, and the run still runs."""
    try:
        m = measure(now, None, last_record(sd))
        problems = judge_sanity("start", m)
    except Exception as e:  # noqa: BLE001
        m, problems = {}, [f"sanity start blind: {type(e).__name__}: {str(e)}"]
    sanity_write(sd, "start", m, problems)
    return m


def sanity_end(sd: Path, now: float, rows: list[dict], rec: dict):
    try:
        m = measure(now, rows, rec)
        problems = judge_sanity("end", m)
    except Exception as e:  # noqa: BLE001
        m, problems = {}, [f"sanity end blind: {type(e).__name__}: {str(e)}"]
    if rec.get("failures"):
        problems.append(f"{len(rec['failures'])} failure(s): {rec['failures'][0]}")
    if rec.get("deferred"):
        problems.append(f"{rec['deferred']} row(s) deferred past the time budget")
    # The refusals by reason are context for a problem, not problems: counted as problems, one real line read as five
    # (2026-11-05, OPS_SCRATCH_DIRT_MEASURE_AT_END_YOGQ).
    sanity_write(sd, "end", m, problems, refusal_reasons(rows) if problems else [])
    rec["oldest_h"] = m.get("oldest_h")
    rec["rm_scratch_gb"] = m.get("rm_scratch_gb")


# ---------------------------------------------------------------- records
def disk_path() -> str:
    return os.environ.get("SCRATCH_REAP_DISK_PATH") or "/"


def free_gb(path: str | None = None) -> float:
    return round(shutil.disk_usage(path or disk_path()).free / 1e9, 1)


def write_json(p: Path, obj):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1))
    os.replace(tmp, p)


def record(sd: Path, rec: dict):
    """last_run.json: the record ops_watch alarms on. last_ok_epoch survives failed runs, so failure keeps aging."""
    try:
        prev = json.loads((sd / "last_run.json").read_text()).get("last_ok_epoch")
    except (OSError, ValueError, AttributeError):
        prev = None
    rec["last_ok_epoch"] = rec["end_epoch"] if rec["ok"] else prev
    write_json(sd / "last_run.json", rec)
    if rec["ok"] and not rec.get("global_holds"):
        write_json(sd / "last_ok_run.json", rec)


def last_record(sd: Path) -> dict:
    try:
        rec = json.loads((sd / "last_run.json").read_text())
        return rec if isinstance(rec, dict) else {}
    except (OSError, ValueError):
        return {}


def rotate(p: Path, cap: int = 64 * 1024 ** 2):
    try:
        if p.stat().st_size > cap:
            os.replace(p, p.with_name(p.name + ".1"))
    except FileNotFoundError:
        pass


def new_alarms(rows: list[dict], sd: Path, stamp: str, apply: bool):
    """Each refusal once: a row an hour for 3,000 paths is noise nobody reads. Dry runs do not spend the memory."""
    if not apply:
        return
    seen_f = sd / "alarms_seen.json"
    try:
        seen = set(json.loads(seen_f.read_text()))
    except (OSError, ValueError):
        seen = set()
    cur, fresh = set(), []
    for r in rows:
        if r["verdict"] != "REFUSE":
            continue
        key = r["path"] + "|" + re.sub(r"\d+", "#", (r["why"] or [""])[0])[:120]  # cut-ok: a dedup key, not stored text
        cur.add(key)
        if key not in seen:
            fresh.append(f"{stamp} REFUSE {r['path']} ({human(r['bytes'])}, {r['age_h']} h): {(r['why'] or ['?'])[0]}"
                         + (f" (+{len(r['why']) - 1} more)" if len(r["why"]) > 1 else ""))
    rotate(sd / "alarms.log")
    with open(sd / "alarms.log", "a") as f:
        for ln in fresh:
            f.write(ln + "\n")
    write_json(seen_f, sorted(cur))


def tmp_reading() -> dict | None:
    """The /tmp tmpfs as the alarm reads it: GB free and percent used. None without a tmp root."""
    tr = tmp_root()
    if tr is None:
        return None
    try:
        u = shutil.disk_usage(tr)
    except OSError:
        return None
    return {"free_gb": round(u.free / 1e9, 2), "used_pct": round(100 * u.used / u.total, 1) if u.total else None}


def pressure_check() -> int:
    """Runs on its own short timer. The TTL does not move; the point is not to wait for the next hour."""
    sd = state_dir()
    sd.mkdir(parents=True, exist_ok=True)
    line = pressure_line_gb()
    cool = float(os.environ.get("SCRATCH_REAP_COOLDOWN_MIN", COOLDOWN_MIN)) * 60
    free = free_gb()
    try:        # name the grower while it grows: a fall the reaper cannot answer (ROOT_DISK_FIX_NIGHT_GROWTH_OUTRUNS_REAPER)
        import disk_grower
        g = disk_grower.tick(sd, free, line)
        if g.get("captured"):
            print(f"grower: {json.dumps(g)} -> {sd / 'growth_capture.json'}")
    except Exception as e:      # the pressure check itself must still run; the failure is a row the deadman reads
        print(f"grower: FAILED {type(e).__name__}: {e}")
        try:    # a full disk is exactly when this write fails; the reaper start below matters more
            with open(sd / "growth.jsonl", "a") as f:
                f.write(json.dumps({"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "t": time.time(),
                                    "free_gb": free, "error": f"{type(e).__name__}: {str(e)}"}) + "\n")
        except OSError:
            pass
    t = tmp_reading()
    low = tmp_low(t)
    if free >= line and not low:
        print(f"pressure: {free} GB free, line {line}; /tmp {t}: nothing to do")
        return 0
    try:
        last = json.loads((sd / "last_run.json").read_text()).get("end_epoch", 0)
    except (OSError, ValueError, AttributeError):
        last = 0
    rec = {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "free_gb": free, "line_gb": line, "tmp": t,
           "tmp_low": low}
    if time.time() - last < cool:
        print(f"pressure: {free} GB free, but a run ended within {cool / 60:.0f} min")
        return 0
    unit = os.environ.get("SCRATCH_REAP_UNIT", "rm-scratch-reap.service")
    r = subprocess.run(["systemctl", "--user", "start", "--no-block", unit], capture_output=True, text=True, timeout=30)
    rec.update(started=r.returncode == 0, unit=unit, err=r.stderr.strip())
    with open(sd / "pressure.jsonl", "a") as f:
        f.write(json.dumps(rec) + "\n")
    print(json.dumps(rec))
    return r.returncode


def report(rows: list[dict], a, sd: Path, freed: int):
    order = {"DELETED": 0, "DELETE": 1, "ARCHIVE": 2, "REFUSE": 3, "YOUNG": 4}
    for r in sorted(rows, key=lambda r: (order[r["verdict"]], r["path"])):
        print(f"{r['verdict']:7} {r['kind']:7} {human(r['bytes']):>9} {str(r['age_h']):>7}h  {r['path']}")
        for w in r["why"][:4]:
            print(f"          - {w}")
        if len(r["why"]) > 4:
            print(f"          - … {len(r['why']) - 4} more")
    tot = {v: sum(1 for r in rows if r["verdict"] == v) for v in order}
    take = freed if a.apply else sum(r["bytes"] or 0 for r in rows if r["verdict"] in ("DELETE", "ARCHIVE"))
    print(f"\n{len(rows)} candidate(s): " + ", ".join(f"{v} {n}" for v, n in tot.items() if n)
          + f"; {'freed' if a.apply else 'would free'} {human(take)}"
          + ("" if a.apply else "  (dry run — --apply acts on DELETE and ARCHIVE rows)"))
    print(f"alarms: {sd / 'alarms.log'}")


def prune_orphan_bundles() -> dict:
    """RIMMANDRAKE_PRUNE_ORPHAN_BUNDLES_FULLY_LANDED: delete the orphan store's bundles whose every piece of work is on
    origin/main (orphan_bundles.py; 357 had piled up, 7.7 GB, by 2026-11-16). Never raises: -> {"summary"|"error": ...}."""
    tool = Path(__file__).resolve().parent / "orphan_bundles.py"
    try:
        r = progress_guard.run([sys.executable, str(tool), "prune", "--apply"])
        lines = [ln for ln in r.stdout.splitlines() if ln.startswith(("SUMMARY", "pruned"))]
        return {"rc": r.returncode, "summary": lines} if r.returncode == 0 else {"rc": r.returncode, "error": r.stderr}
    except Exception as e:  # noqa: BLE001 - the reap goes on; the record says why the prune did not
        return {"error": str(e)}


def drop_kept_trees_for_room() -> dict:
    """OPS_WORKER_CLONE_POOL_RESTORE: ./publish's kept check trees stand for a week unused, and on 2027-01-01 nine of them
    (71 GB on Archmagi) stood while the pool's floor margin read -5 GB and new worker clones were refused. While the margin
    is under disk_grower.FALL_GB (the fall that counts as fast growth), publish.drop_idle_kept_for_room drops those idle for
    scratch_clone.POOL_IDLE_S. Never raises: -> {"margin_gb", "dropped"}, {"error"}, or {} (the trees are on another disk,
    or there are none)."""
    try:
        import disk_grower
        import publish
        import scratch_clone
        pool = scratch_clone.pool_root()
        root = publish.kept_root(str(pool))
        if root is None or not os.path.isdir(root) or os.stat(root).st_dev != os.stat(pool).st_dev:
            return {}
        d = scratch_clone.pool_reading(risk=False, cached_sizes=True, max_refresh=0)
        if d["margin_bytes"] is None:
            return {"error": d["floor_error"]}
        largest = max((c["bytes"] for c in d["clones"]), default=0)

        def margin():
            return scratch_clone.floor_reading(largest, pool)["margin_bytes"]
        dropped = publish.drop_idle_kept_for_room(root, lambda: margin() < disk_grower.FALL_GB * 10**9,
                                                  scratch_clone.POOL_IDLE_S)
        return {"dropped": dropped, "margin_gb": round(margin() / 1e9, 2)}
    except Exception as e:  # noqa: BLE001 - the reap goes on; the record says why no tree was judged
        return {"error": f"{type(e).__name__}: {e}"}


def run(a, sd: Path) -> int:
    global _BEAT_DIR, _ARCHIVE_ROOT, _FIXTURE_DIRS_CACHE
    start = time.time()
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(start))
    before = free_gb()
    # where the run's time goes, phase by phase (RIMMANDRAKE_UNCLOG_SCRATCH_ARCHIVE_BACKLOG_29_KB_CLONES_EACH: every
    # run since 2026-11-18 08:00 PST spent its whole --max-seconds before apply_rows, so ARCHIVE rows were all deferred,
    # and nothing said which phase ate the budget). `orphans` includes writing tmp_runs.jsonl.
    phase_s, mark = {}, [start]

    def lap(name):
        now = time.time()
        phase_s[name] = round(now - mark[0], 1)
        mark[0] = now
        sanity_beat()
    _BEAT_DIR = sd if a.apply else None
    if a.apply:
        sanity_start(sd, start)
        _ARCHIVE_ROOT = read_archive_root()     # once a pass: one failed read refuses the rows that need it, not the unit
    lap("sanity")
    ctx = Ctx(start)
    lap("live")
    fixtures = sweep_fixtures(ctx, a.apply, start + a.max_seconds / 2 if a.max_seconds else 0)
    if a.apply and fixtures.get("removed"):
        _FIXTURE_DIRS_CACHE = None              # removed fixtures must not reappear in sweep_tmp or sanity_end
    lap("fixtures")
    tmp_before = tmp_reading()
    tmp, tmp_rows = sweep_tmp(ctx, a.apply, start + a.max_seconds / 2 if a.max_seconds else 0)
    lap("tmp")
    # the record keeps a count of roots, not their names: 2,087 seat dirs made a 180 KB last_run.json on 2026-12-17
    seat_tmp = {"roots": 0, "removed_in": [], "removed": 0, "bytes": 0, "young": 0, "held": 0, "work": 0, "skipped": 0,
                "deferred": 0, "errors": [], "failed": []}
    for sr in seat_tmp_roots():
        o, r = sweep_tmp(ctx, a.apply, start + a.max_seconds / 2 if a.max_seconds else 0, root=sr,
                         idle_s=seat_tmp_idle_s())
        seat_tmp["roots"] += 1
        if o["removed"] and len(seat_tmp["removed_in"]) < 20:
            seat_tmp["removed_in"].append(o["root"])
        for k in ("removed", "bytes", "young", "held", "work", "skipped", "deferred"):
            seat_tmp[k] += o[k]
        seat_tmp["errors"] = list(dict.fromkeys(seat_tmp["errors"] + o["errors"]))[:20]
        seat_tmp["failed"] += o["failed"]
        tmp_rows += r
    lap("seat_tmp")
    # the real run-dir root only when it is this run's (run_root_is_ours)
    deadline = start + a.max_seconds if a.max_seconds else 0
    runs_tmp = {}
    if a.apply and (not deadline or time.time() < deadline) and run_root_is_ours():
        runs_tmp = sweep_run_tmp(deadline)
    lap("run_tmp")
    if tmp_rows or tmp["errors"] or seat_tmp["errors"]:
        rotate(sd / "tmp_runs.jsonl")
        with open(sd / "tmp_runs.jsonl", "a") as f:
            f.write(json.dumps({"ts": stamp, "apply": a.apply, "summary": tmp, "seat_tmp": seat_tmp,
                                "rows": tmp_rows}) + "\n")
    orphans = prune_orphan_bundles() if a.apply and os.environ.get("SCRATCH_REAP_ROOTS") is None else {}
    kept_trees = drop_kept_trees_for_room() if a.apply and os.environ.get("SCRATCH_REAP_ROOTS") is None else {}
    lap("orphans")
    rows = judge_all(ctx)
    lap("judge")
    failures: list[str] = list(fixtures.get("failed", [])) + list(tmp.get("failed", [])) \
        + list(seat_tmp["failed"])                                                            # judged gone, would not go
    freed, deferred = 0, 0
    if a.apply:
        freed, deferred = apply_rows(rows, ctx, a.max_seconds, failures, start)
    empty_projects = drop_empty_projects() if a.apply else 0
    lap("apply")
    rotate(sd / "runs.jsonl")
    with open(sd / "runs.jsonl", "a") as f:
        # end_epoch: the moment the row's verdicts hold. ops_watch ages the row by it; aged by `ts` (the start), a 2 h run
        # read 2 h stale on landing (RIMMANDRAKE_SPEED_SCRATCH_REAP_APPLY_RUNS_PASS_TWO_HOURS)
        f.write(json.dumps({"ts": stamp, "end_epoch": time.time(), "apply": a.apply, "rows": rows}) + "\n")
    new_alarms(rows, sd, stamp, a.apply)
    done = [r for r in rows if r["verdict"] == "DELETED"] + [r for r in tmp_rows if r["verdict"] == "DELETED"]
    if done:
        try:
            root = archive_root()
        except PreserveFailed:
            root = None                         # the manifest still lands, in the state dir; the record names the cause
        dest = root / time.strftime("%Y-%m-%d") / "scratch_expiry" if root else sd / "manifests"
        dest.mkdir(parents=True, exist_ok=True)
        m = dest / f"run-{stamp.replace(':', '')}.manifest.json"
        m.write_text(json.dumps([{k: r.get(k) for k in ("kind", "path", "bytes", "age_h", "archive", "why")}
                                 for r in done], indent=1))
        if root:
            acts_append(root, {"ts": local_ts(), "kind": "scratch-expiry-run", "path": f"{len(done)} scratch path(s)",
                               "size": freed + (tmp["bytes"] + seat_tmp["bytes"] if a.apply else 0), "archive": str(dest), "manifest": str(m),
                               "verify": "every path re-judged immediately before rmtree",
                               "evidence": str(sd / "runs.jsonl")})
    counts = {}
    for r in rows:
        counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
    end = time.time()
    rec = {"ts": stamp, "end_epoch": end, "seconds": round(end - start), "apply": a.apply, "ok": not failures,
           "failures": failures[:10], "counts": counts, "fixtures": fixtures, "freed_bytes": freed, "deferred": deferred,
           "archived": sum(1 for r in done if r.get("archive")), "disk_path": disk_path(), "root_free_gb_before": before,
           "root_free_gb_after": free_gb(), "global_holds": ctx.global_holds(),
           "blind_dirs": len(ctx.borrows.blind), "other_uid_procs": ctx.live.other_uid,
           "refused_bytes": sum(r["bytes"] or 0 for r in rows if r["verdict"] == "REFUSE"),
           "tmp": dict(tmp, errors=tmp["errors"][:5], before=tmp_before, after=tmp_reading()), "run_tmp": runs_tmp,
           "seat_tmp": dict(seat_tmp, errors=seat_tmp["errors"][:5], failed=seat_tmp["failed"][:5]),
           "orphan_bundles": orphans, "kept_trees": kept_trees, "empty_projects": empty_projects, "phase_s": phase_s,
           "archive_root_error": (_ARCHIVE_ROOT or (None, None))[1],
           "borrow_walks": {"n": len(ctx.borrow_walks), "s": round(sum(ctx.borrow_walks), 1),
                            "max_s": max(ctx.borrow_walks, default=0)},
           "apply_slowest": [[r["path"], r["act_s"]] for r in sorted((r for r in rows if "act_s" in r),
                                                                   key=lambda r: -r["act_s"])[:5]]}
    if a.apply:
        sanity_end(sd, end, rows, rec)
        record(sd, rec)
        _save_walk_cache(sd, prune=True)
    else:
        _save_walk_cache(sd, prune=False)
        rec["child_commands"] = {
            command: {"calls": len(times), "seconds": round(sum(times), 6)}
            for command, times in sorted((_CHILD_TIMES.get() or {}).items(), key=lambda item: -sum(item[1]))
        }
        write_json(sd / "last_dry_run.json", rec)
    if a.json:
        print(json.dumps(rows, indent=1))
    else:
        report(rows, a, sd, freed)
        print(f"selftest fixtures: {fixtures}")
        print(f"kept check trees: {kept_trees}")
        print(f"/tmp backstop: {dict(tmp, errors=tmp['errors'][:3])}")
        print(f"seat TMPDIR backstop: {dict(seat_tmp, errors=seat_tmp['errors'][:3])}")
        for command, timing in rec.get("child_commands", {}).items():
            print(f"child {command}: {timing['seconds']:.6f} s over {timing['calls']} call(s)")
        for f in failures:      # the journal keeps these; last_run.json is overwritten by the next run
            print(f"FAILED {f}")
    return 1 if failures else 0


def take_lock(sd: Path, apply: bool):
    """-> run.lock, open and held, with this run's mode and pid written in it; or None when this run stands down.

    An apply run waits for a DRY run that holds the lock, so a dry run started by hand never costs the hourly apply
    run its slot (a dry run writes no last_run.json: on 2026-11-27 one skipped slot aged that reading past the 2 h line
    of three live promises, LIVE_RESTORE_RM_SCRATCH_REAP). An apply run stands down for an apply run; a dry run stands
    down for any run. Of two apply runs that wait out one dry run, the second stands down when it gets the lock: the first
wrote last_run.json while it waited. A holder that names no mode (an older reaper, or the moment before a holder writes its name) is
    read as an apply run. The wait has no bound of its own: a hung dry run is caught by the unit's TimeoutStartSec and by
    the age of last_run.json, as a hung apply run is."""
    fd = os.open(sd / "run.lock", os.O_RDWR | os.O_CREAT, 0o664)     # never "w": that would erase the holder's name
    lock = os.fdopen(fd, "r+")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        lock.seek(0)
        holder = lock.read().split()
        if not (apply and holder[:1] == ["dry"]):
            print("another reaper run holds the lock" + (f" ({' '.join(holder)})" if holder else ""))
            lock.close()
            return None
        print(f"a dry run ({' '.join(holder)}) holds the lock: this apply run waits for it to end", flush=True)
        waited_from = time.time()
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:        # only an apply run writes last_run.json: one that ended while we waited has done this slot's work
            ran = (sd / "last_run.json").stat().st_mtime >= waited_from
        except OSError:
            ran = False
        if ran:
            print("another apply run ran while this one waited: this apply run stands down")
            lock.close()
            return None
    lock.seek(0)
    lock.truncate()
    lock.write(f"{'apply' if apply else 'dry'} {os.getpid()}\n")
    lock.flush()
    return lock


def release_lock(lock) -> None:
    """Erase this run's name from run.lock, then let the lock go."""
    try:
        lock.seek(0)
        lock.truncate()
        lock.flush()
    finally:
        lock.close()


def main(argv=None) -> int:
    global _CORPUS, _VOCAB, _MIRROR_TIPS, _CANON, _ARCHIVE_ROOT, _MAIN_KEYS, _PROVED, _COMMITTED_SAVES, _BEAT_DIR
    _CORPUS = _VOCAB = _MIRROR_TIPS = _CANON = _ARCHIVE_ROOT = _MAIN_KEYS = _PROVED = _COMMITTED_SAVES = _BEAT_DIR = None
    _FORMATS.clear()
    _TRUE_TIP.clear()
    _GITHUB_COMMITS.clear()
    _reset_corpus_cache()
    _reset_walk_cache()
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--apply", action="store_true", help="act on the DELETE and ARCHIVE rows (default: report only)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--sanity", action="store_true", help="print the sanity reading and its problems; touches nothing")
    ap.add_argument("--max-seconds", type=float, default=0, help="stop starting deletions after this long (0 = no limit)")
    ap.add_argument("--pressure-check", action="store_true", help="start the reaper's unit if the root disk is low")
    a = ap.parse_args(argv)
    if a.pressure_check:
        return pressure_check()
    sd = state_dir()
    sd.mkdir(parents=True, exist_ok=True)
    if a.sanity:
        m = measure(time.time(), None, last_record(sd))
        print(json.dumps({"measures": m, "problems": judge_sanity("start", m)}, indent=1))
        return 0
    lock = take_lock(sd, a.apply)
    if lock is None:
        return 0
    try:
        token = _CHILD_TIMES.set(None if a.apply else {})
        try:
            return run(a, sd)
        except Exception as e:      # the record must say so; re-raised, so the unit fails and signal_watch sees it
            if a.apply:
                sanity_write(sd, "end", {}, [f"the run died: {type(e).__name__}: {str(e)}"])
                record(sd, {"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "end_epoch": time.time(),
                            "apply": True, "ok": False, "failures": [f"{type(e).__name__}: {e}"]})
            raise
        finally:
            _CHILD_TIMES.reset(token)
    finally:
        release_lock(lock)


if __name__ == "__main__":
    sys.exit(main())
