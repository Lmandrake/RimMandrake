#!/usr/bin/env python3
"""scratch_clone.py — the shared object store and the ONE way to make a throwaway clone.

SEAT_MEMORY_CLONES_DRIVES_1, design/RimMandrake/memory_clones_drives_2026-10-08.md §4 items 1-2,
§7 phase 2; what was built and how to judge it: design/RimMandrake/objstore_trial_2026-10-08.md.
Owner, 2026-10-08: "try it out, but let's wire it to keep data on its operation so we can judge
if it was a good idea later."

    scratch_clone.py clone <purpose> [--name N] [--sparse P ... | --checkout | --no-checkout] [--fetch] [--dissociate]
    scratch_clone.py init        create the store (hard-links the mirror's packs: ~0 bytes, instant)
    scratch_clone.py refresh     fetch the mirror's origin/main into the store
    scratch_clone.py sample      periodic record (rm-objstore.timer): store size, borrowers, fsck, df
    scratch_clone.py baseline    time one real full copy of the store, for the time-saved column
    scratch_clone.py report      the verdict table — what the owner reads
    scratch_clone.py dedupe      drop from every borrower the copies of objects the store holds (rm-pool-room.service)
    scratch_clone.py share CLONE...  make a durable clone (a seat's, a role's) borrow the store and drop its copy of the history
    scratch_clone.py repack-store  roll the store's small packs and loose objects into geometric packs (sample does it hourly)

The store is /home/mandrake/rm/store.git: a bare repo owned by NO working tree, fed only by
`git fetch` from /home/mandrake/rm/mirror.git. A scratch clone is `git clone --shared` of it, so
its objects/info/alternates names the STORE — never bench or foundry, whose `git gc --prune` is
what could silently corrupt the six borrowers found on 10-08 (headline finding #8).

Why a seat gc cannot hurt a borrower any more, and why the store's own gc cannot either:
  - borrowers point at the store, never at a seat clone;
  - the store sets gc.auto=0, gc.pruneExpire=never, reflogs kept forever with
    core.logAllRefUpdates=always — every tip it ever held stays reachable, so even a manual
    `git gc` there drops nothing a borrower could need;
  - every object of the store is reached by one of its refs: `anchor_store` gives a ref (refs/keep/) to each one that is
    not, before any borrower drops its own copy. So a hand's `git gc --prune=now`, `git prune` or `git repack -a -d` in
    the store drops nothing either;
  - init hard-links the mirror's packs; when the mirror repacks and deletes its names, the
    store's links keep the data.

Telemetry lives outside git in ~/.local/state/rm-objstore/ (XDG_STATE_HOME honoured):
  uses.jsonl       one record per `clone` call, success or failure
  samples.jsonl    one record per `sample` run
  incidents.jsonl  a borrower whose objects stopped resolving (the corruption the store exists to stop)
  baseline.jsonl   measured full-copy times, used to compute time saved

Env overrides (the selftest uses them): RM_OBJSTORE, RM_OBJSTORE_SEED, RM_SCRATCH_ROOT,
RM_OBJSTORE_STATE, RM_OBJSTORE_SCAN (os.pathsep-separated glob patterns), RM_SEAT.

What a clone checks out (SCRATCH_CLONES_SHRINK_SPARSE_NOT_FULL; measured 2026-10-26: 65 BENCH scratch clones held
240 GB, because history is shared but every helper checked out the whole ~3.9 GB tree):
  default        cone-sparse: the root files plus BASE_CONE (the tooling every helper needs to run selftests, rimflow
                 and ./publish, ~200 MB), plus any --sparse PATH the task needs. `git sparse-checkout add <dir>` widens
                 it later; a commit outside the cone is fine, git keeps the rest of the tree as it is on HEAD.
  --checkout     the whole tree. For a mod run (a build, a deploy, art) and work that truly reads everything; say why
                 in the purpose.
  --slim         every file but media (SLIM_MEDIA: png, jpg, audio ...; 3.6 of the 4.8 GB tree on 2026-11-25), a non-cone
                 sparse checkout. A detached helper's pool clone that is no mod run (RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_
                 FOUR_FILL_ITS_EIGHTY_GIG: ten full clones did not fit SteveDesktop's 80 GB disk). `shape --full` or
                 `git sparse-checkout disable` brings the media back; ./publish judges a full checkout either way.
  --no-checkout  no working tree at all (read-only git inspection).
"""
from __future__ import annotations

import argparse
import fnmatch
import fcntl
import glob
import hashlib
import json
import os
import random
import re
import shutil
import stat
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
import sys
import time
from contextlib import contextmanager
from pathlib import Path

_SETTINGS_MODULE = str(Path(__file__).resolve().parents[1] / "rimflow")
if _SETTINGS_MODULE not in sys.path:
    sys.path.insert(0, _SETTINGS_MODULE)
from settings_source import settings_path  # noqa: E402

RM = Path("/home/mandrake/rm")
ORIGIN_URL = "git@github.com:Lmandrake/RimMandrake.git"
SEED_REF = "refs/remotes/origin/main"   # mirror.git's layout (mirror.py)
STORE_REF = "refs/heads/main"
STORE_CONFIG = {
    "gc.auto": "0",
    "gc.autoPackLimit": "0",
    "gc.pruneExpire": "never",
    "gc.worktreePruneExpire": "never",
    "gc.reflogExpire": "never",
    "gc.reflogExpireUnreachable": "never",
    "core.logAllRefUpdates": "always",
    # each refresh (a fetch) extends the commit graph that every borrower reads through its alternates: without it an
    # ancestor query in a helper clone walks the whole history (measured 2026-12-06: 3.2 s, 0.02 s with the graph)
    "fetch.writeCommitGraph": "true",
    "objstore.role": "shared object store; borrowers via alternates; never prune (scratch_clone.py)",
}
SEATS = ("bench",)
# The default cone (see the module docstring). Root files are always in a cone checkout.
# src/RimMandrake/contracts: rimflow and Utils import it (selftest_scratch_clone's cone_imports_check)
BASE_CONE = (".claude", "infrastructure", "skills", "src/RimMandrake/Utils", "src/RimMandrake/contracts",
             "src/RimMandrake/rimflow")


def identity_sources() -> list[Path]:
    """Where a clone's commit identity is copied from: RM_IDENTITY_FROM (a test's fixture), else the seat clones."""
    if os.environ.get("RM_IDENTITY_FROM"):
        return [Path(os.environ["RM_IDENTITY_FROM"])]
    return [RM / s for s in SEATS]


def set_identity(dest: Path) -> str:
    """Give `dest` the seat clone's repo-local user.name and user.email (RIMMANDRAKE_SET_HELPER_CLONE_NOREPLY_GMAIL_
    SLIPS_ONTO_PUBLIC: RimMandrake is public, and a clone with no repo-local identity commits as ~/.gitconfig's Gmail
    address; the seat clone holds the noreply one). -> what it did, for the uses record; never raises. A source it cannot
    read is said, and dest is left as it was."""
    for src in identity_sources():
        got = {}
        for k in ("user.name", "user.email"):
            r = subprocess.run(["git", "-C", str(src), "config", "--local", "--get", k], capture_output=True, text=True,
                               timeout=30)
            if r.returncode == 0 and r.stdout.strip():
                got[k] = r.stdout.strip()
        if "user.email" in got:
            for k, v in got.items():
                git("config", k, v, cwd=dest)
            return "identity %s from %s" % (got["user.email"], src)
    return "UNMEASURED identity: no repo-local user.email in %s; the clone commits as the global identity" % (
        ", ".join(str(p) for p in identity_sources()))


def store_path() -> Path:
    return Path(os.environ.get("RM_OBJSTORE", RM / "store.git"))


def seed_path() -> Path:
    return Path(os.environ.get("RM_OBJSTORE_SEED", RM / "mirror.git"))


def scratch_root() -> Path:
    """RM_SCRATCH_ROOT, else <root>/scratch on the disk work_disk names for the kind `scratch` (RM on a one-disk machine)."""
    if os.environ.get("RM_SCRATCH_ROOT"):
        return Path(os.environ["RM_SCRATCH_ROOT"])
    import work_disk
    return Path(work_disk.root_for("scratch", RM)) / "scratch"


def state_dir() -> Path:
    if os.environ.get("RM_OBJSTORE_STATE"):
        d = Path(os.environ["RM_OBJSTORE_STATE"])
    else:
        d = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "rm-objstore"
    d.mkdir(parents=True, exist_ok=True)
    return d


def scan_patterns() -> list[str]:
    env = os.environ.get("RM_OBJSTORE_SCAN")
    if env:
        return [p for p in env.split(os.pathsep) if p]
    h = str(Path.home())
    return [f"{RM}/*", f"{RM}/roles/*", f"{RM}/scratch/*/*", f"{RM}/_quarantine/*/*", f"{h}/wt/*", f"{h}/.cache/*"]


def seat() -> str:
    if os.environ.get("RM_SEAT"):
        return os.environ["RM_SEAT"]
    try:
        s = cgroup_seat(Path("/proc/self/cgroup").read_text())
        if s:
            return s
    except OSError:
        pass
    return "UNKNOWN"


def cgroup_seat(text: str) -> str | None:
    """The seat a /proc/<pid>/cgroup names: claude-seat-<seat>-<n>[.scope] -> <seat>, the name of its rm/scratch dir."""
    for line in text.splitlines():
        for part in line.split("/"):
            if part.startswith("claude-seat-"):
                return part[len("claude-seat-"):].rsplit("-", 1)[0]
    return None


def live_seats() -> set[str]:
    """Every seat a live process runs in (its claude-seat scope)."""
    out = set()
    for f in glob.glob("/proc/[0-9]*/cgroup"):
        try:
            s = cgroup_seat(Path(f).read_text())
        except OSError:
            continue
        if s:
            out.add(s)
    return out


def live_runs() -> dict[str, tuple[float, set[str]]]:
    """{seat: (launch epoch, its processes' cwds)} of every live detached or role run ("-rm-" in its seat). The epoch is the
    number that ends its scope's name; a scope with no such number is left out."""
    out: dict[str, tuple[float, set[str]]] = {}
    for f in glob.glob("/proc/[0-9]*/cgroup"):
        try:
            text = Path(f).read_text()
            seat = cgroup_seat(text)
            m = re.search(r"claude-seat-%s-(\d{10})(?!\d)" % re.escape(seat), text) if seat and "-rm-" in seat else None
            if m:
                out.setdefault(seat, (float(m[1]), set()))[1].add(os.readlink(os.path.dirname(f) + "/cwd"))
        except OSError:
            continue
    return out


def live_run_made(c: Path, runs: dict[str, tuple[float, set[str]]]) -> str | None:
    """The live run that made clone `c` outside its own seat dir, or None. Both must hold: `c` was born after the run was
    launched, and a tool call in the run's own transcript names it. A run launched later that only reads the clone is not
    its maker. An unreadable birth or transcript: None, so the clone stays stranded (work_belt-20261229005325)."""
    try:
        born = float(subprocess.run(["stat", "-c", "%W", str(c / ".git")], capture_output=True, text=True, timeout=10).stdout)
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    names = [str(c)]
    try:
        rel = str(c.relative_to(Path.home()))
        names += ["~/" + rel, "$HOME/" + rel]
    except ValueError:
        pass
    rx = re.compile("(?:%s)(?![\\w-]|\\.\\w)" % "|".join(map(re.escape, names)))
    projects = Path(os.environ.get("RM_SLOT_PROJECTS", str(Path.home() / ".claude" / "projects")))
    for seat, (start, cwds) in runs.items():
        if not 0 < start <= born:
            continue
        for cwd in cwds:
            for t in glob.glob(glob.escape(str(projects / re.sub(r"[^A-Za-z0-9]", "-", cwd))) + "/*.jsonl"):
                try:
                    with open(t, encoding="utf-8", errors="replace") as fh:
                        if any(c.name in ln and tool_call_names(ln, rx) for ln in fh):
                            return seat
                except OSError:
                    continue
    return None


def tool_call_names(line: str, rx: re.Pattern) -> bool:
    """One transcript line holds a tool call whose input matches rx. Tool output does not count: a listing names every clone."""
    try:
        blocks = (json.loads(line).get("message") or {}).get("content")
    except (ValueError, AttributeError):
        return False
    return isinstance(blocks, list) and any(
        isinstance(b, dict) and b.get("type") == "tool_use" and isinstance(b.get("input"), dict)
        and any(isinstance(v, str) and rx.search(v) for v in b["input"].values()) for b in blocks)


def now_iso() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def append(name: str, rec: dict) -> None:
    with open(state_dir() / name, "a") as f:
        f.write(json.dumps(rec, sort_keys=True) + "\n")


def read_jsonl(name: str) -> list[dict]:
    p = state_dir() / name
    out = []
    if p.exists():
        for line in p.read_text().splitlines():
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def git(*args, cwd=None, check=True, timeout=None) -> str:
    r = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, timeout=timeout)
    if check and r.returncode != 0:
        raise RuntimeError(f"git {' '.join(args)}: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


@contextmanager
def store_lock():
    p = store_path().parent / (store_path().name + ".lock")
    with open(p, "w") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        yield


def own_bytes(root: Path) -> tuple[int, int]:
    """(bytes only this tree holds, bytes hard-linked with something else). Allocated blocks. find does the walk: the same
    lstat of every non-directory as os.walk, in C and outside the GIL, so pool_reading's threads overlap it (a 16-clone pool
    walked in ~3 s of Python, 2026-11-05). A symlink to a directory counts its own blocks here (os.walk listed it as a dir)."""
    try:     # -H: a root that is a symlink is followed, as os.walk(root) does; a timeout raises rather than walking twice
        r = subprocess.run(["find", "-H", str(root), "!", "-type", "d", "-printf", "%n %b\n"], capture_output=True,
                           text=True, timeout=300)
        if r.returncode in (0, 1) and (r.stdout or not r.stderr):     # 1 = some entry unreadable: skipped, as os.walk does
            own = linked = 0
            for line in r.stdout.splitlines():
                n, _, b = line.partition(" ")
                if n.isdigit() and b.isdigit():
                    if int(n) > 1:
                        linked += int(b) * 512
                    else:
                        own += int(b) * 512
            return own, linked
    except OSError:      # no find on this box
        pass
    own = linked = 0
    for dp, _dn, fn in os.walk(root):
        for n in fn:
            try:
                st = os.lstat(os.path.join(dp, n))
            except OSError:
                continue
            b = st.st_blocks * 512
            if st.st_nlink > 1:
                linked += b
            else:
                own += b
    return own, linked


def store_objects() -> dict:
    """count-objects of the store: what a full clone's .git/objects would hold."""
    kv = {}
    for line in git("--git-dir", str(store_path()), "count-objects", "-v").splitlines():
        k, _, v = line.partition(":")
        kv[k.strip()] = int(v.strip()) if v.strip().isdigit() else v.strip()
    return {"objects": kv.get("count", 0) + kv.get("in-pack", 0),
            "bytes": (kv.get("size", 0) + kv.get("size-pack", 0)) * 1024}


# ---------------------------------------------------------------- store

def init() -> dict:
    st, seed = store_path(), seed_path()
    if (st / "HEAD").exists():
        configure()
        return {"created": False}
    git("init", "-q", "--bare", "-b", "main", str(st))
    configure()
    linked = 0
    sp = seed / "objects" / "pack"
    if sp.is_dir():
        for f in sorted(sp.glob("pack-*")):
            if f.suffix in (".pack", ".idx", ".rev"):
                try:
                    os.link(f, st / "objects" / "pack" / f.name)
                    linked += 1
                except OSError:
                    pass
    # Point the ref at the seed's tip BEFORE fetching: a fetch into a ref-less repo negotiates
    # nothing and re-sends every object (measured 10-08: a 6 GB duplicate next to the links).
    try:
        tip = git("--git-dir", str(seed), "rev-parse", "--verify", SEED_REF)
        git("--git-dir", str(st), "cat-file", "-e", tip + "^{commit}")
        git("--git-dir", str(st), "update-ref", STORE_REF, tip)
    except RuntimeError:
        pass
    refresh(lock=False)
    return {"created": True, "packs_linked": linked}


def configure() -> None:
    for k, v in STORE_CONFIG.items():
        git("--git-dir", str(store_path()), "config", k, v)


def refresh(lock: bool = True) -> dict:
    t0 = time.time()

    def _do():
        git("--git-dir", str(store_path()), "fetch", "-q", "--no-tags", str(seed_path()),
            f"+{SEED_REF}:{STORE_REF}", timeout=600)
    if lock:
        with store_lock():
            _do()
    else:
        _do()
    return {"refresh_s": round(time.time() - t0, 2),
            "head": git("--git-dir", str(store_path()), "rev-parse", STORE_REF)}


# ---------------------------------------------------------------- clone

# The files a slim clone leaves out: media, which no pipeline ticket reads as text. Case as the tree holds them (all
# lower case, measured 2026-11-25: git ls-files).
SLIM_MEDIA = ("png", "jpg", "jpeg", "webp", "gif", "bmp", "tga", "dds", "psd", "wav", "ogg", "mp3", "mp4")
SLIM_PATTERNS = ("/*",) + tuple("!*." + e for e in SLIM_MEDIA)


def is_slim(dest) -> bool:
    """True when `dest` is a clone that `shape` made slim (its sparse-checkout file starts with SLIM_PATTERNS; the media that
    `add_media` brought back follow)."""
    try:
        got = (Path(dest) / ".git" / "info" / "sparse-checkout").read_text().split("\n")
    except OSError:
        return False
    return got[:len(SLIM_PATTERNS)] == list(SLIM_PATTERNS) and git("config", "--bool", "core.sparseCheckout", cwd=dest, check=False) == "true"


BLOB_TIMEOUT_S = 120  # budget: danger=a git that never returns holds a deploy open; evidence=none seen for cat-file here; longest=under 1s (one picture's blob)


def mend_cut_media(dest) -> None:
    """Repair what a killed `git sparse-checkout` leaves (a deploy under `timeout 60`, 2027-01-01): media on disk that the
    index has no stat for, which git then never takes away again (6 GB stayed, exit 0), and a half-written file, which a
    deploy would copy into the game. Only a media file that is a shorter start of its own index blob is written again:
    any other changed file is somebody's edit."""
    git("update-index", "-q", "--refresh", cwd=dest, check=False)   # exit 1 only says that some file is changed
    for p in git("diff-files", "--name-only", "-z", "--diff-filter=M", cwd=dest).split("\0"):
        f = Path(dest) / p
        if not p.lower().endswith(tuple("." + e for e in SLIM_MEDIA)) or f.is_symlink() or not f.is_file():
            continue
        blob = subprocess.run(["git", "cat-file", "blob", ":" + p], cwd=dest, capture_output=True, check=True,
                              timeout=BLOB_TIMEOUT_S).stdout
        have = f.read_bytes()
        if len(have) < len(blob) and blob.startswith(have):
            git("--literal-pathspecs", "checkout-index", "-f", "-u", "--", p, cwd=dest)


def shape(dest, slim: bool) -> str:
    """Make the clone `dest` slim (no media files) or full (every file). git leaves out or brings back only what
    differs. -> one line that says what it is now, with the count of the changed media that stay in a slim clone.
    Raises on a git failure."""
    if slim:
        mend_cut_media(dest)
        git("sparse-checkout", "set", "--no-cone", *SLIM_PATTERNS, cwd=dest)
        ends = tuple("." + e for e in SLIM_MEDIA)
        stay = [r[2:] for r in git("ls-files", "-v", "-z", cwd=dest).split("\0")
                if r[:1] != "S" and r.lower().endswith(ends)]
        return "slim (no %s)%s" % (", ".join(SLIM_MEDIA[:4] + ("...",)),
                                   "; %d media file(s) stay, changed here: %s" % (len(stay), ", ".join(stay[:3]))
                                   if stay else "")
    git("sparse-checkout", "disable", cwd=dest)
    mend_cut_media(dest)
    return "full"


def add_media(dest, paths: list[str]) -> str:
    """Bring back into a slim clone the media under `paths` (folders or files, from the clone's root) and nothing else. The
    whole tree's media are 6 GB, and a run needs those of one mod: ten runs a day wrote all of them (2026-12-27).
    -> one line that says what came. Raises when git lists nothing at a path."""
    dest, rows, files = Path(dest), [], 0
    if not is_slim(dest):
        return "not slim: every file it holds is there"
    for p in paths:
        p = os.path.normpath(os.path.join(os.path.abspath(dest), p))
        p = os.path.relpath(p, os.path.abspath(dest))
        listed = git("--literal-pathspecs", "ls-files", "-z", "--", p, cwd=dest).split("\0") if p != "." else []
        if not any(listed):
            raise RuntimeError("git lists no file at %s (name a folder or a file of the repo)" % p)
        files += sum(1 for x in listed if x.lower().endswith(tuple("." + e for e in SLIM_MEDIA)))
        name = "/" + re.sub(r"([\\*?\[\]])", r"\\\1", p)
        rows.append(name if listed == [p, ""] or listed == [p] else name + "/**")
    git("sparse-checkout", "add", *rows, cwd=dest)
    return "slim, with the %d media file(s) of %s" % (files, ", ".join(paths))


def cone_for(checkout: bool, sparse: list[str], no_checkout: bool, slim: bool = False) -> tuple[str, list[str]]:
    """-> (mode, cone dirs). Sparse is the default: BASE_CONE plus whatever --sparse names."""
    if sum((bool(checkout), bool(sparse), bool(no_checkout), bool(slim))) > 1:
        raise ValueError("pick one of --sparse, --checkout, --no-checkout, --slim")
    if slim:
        return "slim", []
    if checkout:
        return "checkout", []
    if no_checkout:
        return "no-checkout", []
    cone = list(BASE_CONE)
    for p in sparse:
        p = p.strip("/")
        if p and p not in cone:
            cone.append(p)
    return "sparse", cone


CREATING_LOCK = "scratch_clone.creating.lock"


def clone_creating(c: Path) -> bool:
    """True while scratch_clone.clone() holds an exclusive flock on c/.git/scratch_clone.creating.lock
    (fetch or initial checkout still in flight). An flock dies with its holder, so a dead creator never
    hides a half-made clone (OPS_SEATS_READING_RESTORE_IMJA_SQKP, 2026-12-09T23:43:49Z)."""
    p = c / ".git" / CREATING_LOCK
    if not p.exists():
        return False
    try:
        with open(p, "rb") as f:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                return True
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            return False
    except OSError:
        return False


def clone(purpose: str, name: str | None, checkout: bool, sparse: list[str], fetch: bool,
          dissociate: bool, no_checkout: bool = False, slim: bool = False) -> int:
    s = seat()
    name = name or f"{purpose.replace(' ', '-')[:40]}-{time.strftime('%Y%m%d-%H%M%S')}"
    dest = scratch_root() / s / name
    mode, cone = cone_for(checkout, sparse, no_checkout, slim)
    rec = {"ts": now_iso(), "seat": s, "purpose": purpose, "path": str(dest), "mode": mode, "cone": cone,
           "dissociate": dissociate, "fetch": fetch, "ok": False, "error": None}
    t0 = time.time()
    made = False
    creating_fd = None
    creating_lock = dest / ".git" / CREATING_LOCK
    try:
        if dest.exists():
            raise RuntimeError(f"{dest} already exists")
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.parent in pool_roots():
            reused = pool_reuse(dest, fetch=fetch, rec=rec)
            if reused:
                if mode in ("slim", "checkout"):    # the last run's shape is not this one's
                    rec["shape"] = shape(dest, mode == "slim")
                rec.update({"ok": True, "reused": True})
                print(dest)
                return 0
            why = pool_admit(dest)
            if why:
                rec["refused"] = why
                raise RuntimeError("POOL REFUSED: " + why)
        if not (store_path() / "HEAD").exists():
            rec["init"] = init()
        try:
            rec.update(refresh())
        except Exception as e:  # a stale store still clones; the clone can --fetch the rest
            rec["refresh_error"] = str(e)
        so = store_objects()
        t1 = time.time()
        made = True     # from here a failure leaves a dest only this call made: it is removed, never left half-made
        if dissociate:   # independent copy: local clone hard-links packs, no alternates
            git("clone", "-q", "--no-checkout", str(store_path()), str(dest))
        else:
            git("clone", "-q", "--shared", "--no-checkout", str(store_path()), str(dest))
        creating_fd = open(creating_lock, "a+")
        fcntl.flock(creating_fd.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        rec["clone_s"] = round(time.time() - t1, 2)
        git("remote", "set-url", "origin", ORIGIN_URL, cwd=dest)
        git("config", "core.hooksPath", "infrastructure/githooks", cwd=dest)
        rec["identity"] = set_identity(dest)
        if fetch:
            t2 = time.time()
            git("fetch", "-q", "origin", cwd=dest, timeout=900)
            git("update-ref", "refs/heads/main", "refs/remotes/origin/main", cwd=dest)
            rec["fetch_s"] = round(time.time() - t2, 2)
        t3 = time.time()
        if mode == "sparse":
            git("sparse-checkout", "set", "--cone", *cone, cwd=dest)
        elif mode == "slim":
            git("sparse-checkout", "set", "--no-cone", *SLIM_PATTERNS, cwd=dest)
        if mode != "no-checkout":
            git("read-tree", "-mu", "HEAD", cwd=dest)
        rec["checkout_s"] = round(time.time() - t3, 2)
        creating_fd.close()
        creating_fd = None
        try:
            creating_lock.unlink()
        except OSError:
            pass
        alt = dest / ".git" / "objects" / "info" / "alternates"
        rec["alternates"] = alt.read_text().strip() if alt.exists() else None
        gown, glinked = own_bytes(dest / ".git")
        wt = sum(own_bytes(dest)) - gown - glinked
        rec.update({
            "head": git("rev-parse", "HEAD", cwd=dest),
            "git_dir_own_bytes": gown, "git_dir_hardlinked_bytes": glinked,
            "worktree_bytes": wt,
            "full_clone_objects_bytes": so["bytes"],
            "full_clone_bytes": so["bytes"] + wt,
            "objects_borrowed": 0 if dissociate else so["objects"],
            "ok": True,
        })
        print(dest)
        return 0
    except Exception as e:
        rec["error"] = str(e)
        # RELENTLESS_BUNDLES_FIX_FOURTEEN_GIG_PATCHES (2026-11-04): a fetch refused by GitHub left a pool clone with a .git,
        # no index and no tree; Relentless read its 44k tracked files as deletions and bundled the tree three times (14 GB).
        if creating_fd is not None:
            creating_fd.close()
            creating_fd = None
        if made and dest.exists():
            shutil.rmtree(dest, ignore_errors=True)
            rec["removed_half_made"] = not dest.exists()
        print(f"scratch_clone: FAILED: {rec['error']}", file=sys.stderr)
        return 1
    finally:
        if creating_fd is not None:
            creating_fd.close()
        rec["wall_s"] = round(time.time() - t0, 2)
        append("uses.jsonl", rec)


# ---------------------------------------------------------------- the bounded clone pool
# WORKER_CLONES_MONITOR_POOL_NOT_RABBITS. Owner, 2026-10-31: bounded pool of about 10 reused clones for writers above 4,
# "I trust you, but please monitor them carefully. They seem to propagate prolifically." Two limits, each with its danger
# (design/specs/2026-11-22-clone-pool-disk-floor/boundary.md). Enforced HERE, at creation, because every pool clone is made by
# this file; the reading below is what Operations shows. `git worktree` stays banned.
# The count line guards clones that multiply unwatched: 16, the owner's card 2026-11-02 18:35 PST ("8 workers, 16 clones / 70 GB").
POOL_MAX_CLONES = 16
# The disk line guards a full root disk: a new clone is refused when / would keep less free than the DISK_LOW line once the
# new clone grows as large as the largest one now in the pool. The number lives in slot_rules.json `disk_brake_free_gb`
# (210 GB, one worst day of scratch growth, 207 GB on 2026-10-26), read by the slot allocator's disk brake too. It replaced a
# fixed 80 GB pool size that refused a launch at 83.55 GB with 433 GB free (2026-11-22).
_DEFAULT_SLOT_RULES = Path(__file__).resolve().with_name("slot_rules.json")
SLOT_RULES = _DEFAULT_SLOT_RULES
FLOOR_KEY = "disk_brake_free_gb"
POOL_IDLE_S = 3600
POOL_WARM = "warm-"     # relentless_disk.WARM
FOREIGN_IDLE_S = 24 * 3600   # a clone of another repo in the pool goes only after a day with no work in it


def pool_root() -> Path:
    return Path(os.environ.get("RM_POOL_ROOT", RM / "runs" / "clones"))


def pool_roots() -> list:
    """Every pool root of the machine, the fast one (pool_root) first, then the large volume's (work_disk.big_pool), when
    the machine names one (design/specs/2026-12-11-stevedesktop-two-disks/boundary.md)."""
    import work_disk
    roots = [pool_root()]
    if os.environ.get("RM_POOL_ROOT"):      # a fixture pool: the machine's large volume is not part of it
        return roots
    big = work_disk.big_pool()
    if big is not None and big / "clones" not in roots:
        roots.append(big / "clones")
    return roots


def pool_root_for(kind: str) -> Path:
    """-> the pool root a new clone of job kind `kind` goes in (work_disk.KINDS: helper, mod): the large volume's when
    work_disk puts the kind there, else pool_root(). A fixture pool (RM_POOL_ROOT) is never left for the machine's disk."""
    import work_disk
    roots = pool_roots()
    if len(roots) < 2 or os.environ.get("RM_POOL_ROOT"):
        return roots[0]
    on_big = Path(work_disk.root_for(kind)).resolve() != Path(work_disk.FAST_ROOT).resolve()
    return roots[1] if on_big else roots[0]


def pool_count_all() -> int:
    """The clones of every pool root: the count cap counts both disks (the-count-cap-counts-both-roots)."""
    n = 0
    for r in pool_roots():
        if r.is_dir():
            n += sum(1 for c in r.iterdir() if (c / ".git").exists())
    return n


class FloorUnreadable(Exception):
    """The disk floor could not be read: a new clone is refused, naming the cause. There is no fallback number."""


def pool_cap() -> int:
    return int(os.environ.get("RM_POOL_MAX_CLONES", POOL_MAX_CLONES))


def pool_floor_bytes() -> int:
    """The pool filesystem's reserve: RM_POOL_FLOOR_GB, else slot_allocator.ops.disk_brake_free_gb (control store). Raises FloorUnreadable."""
    override = os.environ.get("RM_POOL_FLOOR_GB")
    custom_file = Path(SLOT_RULES).resolve() != _DEFAULT_SLOT_RULES.resolve()
    source = ("RM_POOL_FLOOR_GB" if override else
              (f"ops.`{FLOOR_KEY}` in {SLOT_RULES}" if custom_file
               else "slot_allocator.ops.disk_brake_free_gb in control store"))
    try:
        if override:
            return int(float(override) * 10**9)
        if custom_file:
            import slot_allocator as SA
            v = SA.load_rules(SLOT_RULES)["ops"][FLOOR_KEY]
        else:
            import control_settings as S
            v = S.setting("slot_allocator.ops.disk_brake_free_gb")
        if isinstance(v, bool) or not isinstance(v, (int, float)):
            raise ValueError(f"{FLOOR_KEY} is {v!r}, not a number")
        return int(v * 10**9)
    except Exception as e:
        raise FloorUnreadable(f"the pool's disk floor {source} cannot be read: "
                              f"{type(e).__name__}: {e}") from e


def root_free_bytes(path: Path | None = None) -> int:
    """Free bytes on the disk that holds the pool root (its nearest existing parent when it is not made yet)."""
    p = Path(path or pool_root())
    while not p.exists() and p != p.parent:
        p = p.parent
    return shutil.disk_usage(p).free


def floor_reading(largest: int, root: Path | None = None) -> dict:
    """Free, floor and margin in GB for display, plus the exact byte margin for decisions. `root`: the pool root whose
    disk is read (default pool_root()): the floor reads the disk the new clone goes to."""
    free = root_free_bytes(root)
    d = {"root_free_gb": round(free / 1e9, 2), "largest_clone_gb": round(largest / 1e9, 2)}
    try:
        floor = pool_floor_bytes()
    except FloorUnreadable as e:
        return dict(d, floor_gb=None, margin_gb=None, margin_bytes=None, floor_error=str(e))
    margin = free - largest - floor
    return dict(d, floor_gb=round(floor / 1e9, 2), margin_gb=round(margin / 1e9, 2),
                margin_bytes=margin, floor_error=None)


TREECHECK_PREFIX = "rm-treecheck-"      # publish.py CHECKTREE_PREFIX: its full checkout for the door checks


def shed(c: Path) -> list[str]:
    """Make a reused clone as small as a fresh one: remove every untracked and ignored file (a run's Transient output, a
    Saves backup), every publish checkout in .git (a killed run's, and the clone's own kept tree of the layout before
    publish kept its trees per machine: design/specs/2026-11-25-treecheck-kept-tree/boundary.md), every loose object a
    pack already holds and, in a clone that borrows the store, every packed copy of an object the store holds. Only for a clone nobody works in whose work is pushed (pool_reuse's own test). -> what
    it did, one line per step. Raises on a cleanup failure."""
    said = []
    for d in sorted((c / ".git").glob(TREECHECK_PREFIX + "*")):
        if d.is_dir() and not d.is_symlink():
            shutil.rmtree(d)
        else:
            d.unlink(missing_ok=True)
        said.append(f"removed {d.name}")
    # -a rewrites the clone's own packs without the store's objects (see `dedupe`): packs from fetches made while the store
    # was behind otherwise stay for the clone's life (7.4 GB in one clone reused for 8 days, 0.6 GB after, 20 s;
    # Archmagi 2026-12-23). A clone with no store behind it would only rewrite its whole history, so it keeps the short form.
    whole = ["-a"] if reaches_store(c) else []
    for argv, what in ((["clean", "-q", "-ffdx"], "clean"), (["repack", *whole, "-d", "-l", "-q"], "repack"),
                       (["prune-packed", "-q"], "prune-packed")):
        r = subprocess.run(["git", *argv], cwd=c, capture_output=True, text=True, timeout=900)
        if r.returncode:
            raise RuntimeError(f"git {what} exit {r.returncode}: {r.stderr.strip()}")
        said.append(f"{what} exit 0")
    return said


def clone_bytes(c: Path) -> int:
    own, linked = own_bytes(c)
    return own + linked      # allocated, hard links counted once per tree: the cap errs high


# Paths every clone dirties by running (transcripts, ledger shards, review state); relentless.py POOL_NOISE is the same list.
POOL_NOISE = ("conversations/", "infrastructure/state/ledger/events/", "infrastructure/state/code_review/")


def blob_at(c: Path, rev: str, path: str) -> bytes | None:
    """The file's bytes at rev; None when it has none there."""
    r = subprocess.run(["git", "cat-file", "blob", f"{rev}:{path}"], cwd=c, capture_output=True, timeout=60)
    return r.stdout if r.returncode == 0 else None


def content_on_origin(c: Path, path: str, mine: bytes) -> bool:
    """origin/main already holds this content: the same bytes, or (a ledger, appended to) every line of it already a line
    of origin's copy. Any doubt is not covered."""
    return holds_content(path, mine, blob_at(c, "origin/main", path))


def holds_content(path: str, mine: bytes, theirs: bytes | None) -> bool:
    """theirs (origin's copy, None = it has none) already holds mine: the same bytes, or a noise ledger every line of which
    is already one of theirs."""
    return theirs is not None and (mine == theirs or (path.endswith(".jsonl") and path.startswith(POOL_NOISE) and
                                                      set(mine.splitlines()) <= set(theirs.splitlines())))


def noise_on_origin(c: Path, path: str) -> bool:
    """A dirty noise file whose content origin/main already holds. Anything else, or any doubt, is not covered."""
    if not path.startswith(POOL_NOISE):
        return False
    f = c / path
    try:
        return f.is_file() and content_on_origin(c, path, f.read_bytes())
    except (OSError, subprocess.SubprocessError):
        return False


def transcript_kept(c: Path, path: str) -> bool:
    """A conversations/ record is kept off the clone, content-addressed beside the pool, so it no longer holds the clone:
    nothing lands a pool clone's records, and every idle clone read stranded on one (this write is why a reading can do it)."""
    if not (path.startswith("conversations/") and path.endswith(".md")):
        return False
    try:
        data = (c / path).read_bytes()
        dest = pool_root().parent / "transcripts" / f"{Path(path).stem}-{hashlib.sha1(data).hexdigest()[:12]}.md"
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            tmp = dest.with_suffix(f".{os.getpid()}.tmp")
            tmp.write_bytes(data)
            os.replace(tmp, dest)
        return True
    except OSError:
        return False


def derived_view(c: Path, path: str) -> bool:
    """An untracked queue projection `rimflow render` regenerates ("generated by rimflow render" on its first line): derived, never work."""
    if not path.startswith("infrastructure/state/queue/") or not path.endswith(".md"):
        return False
    try:
        with open(c / path, encoding="utf-8", errors="replace") as f:
            return f.readline().startswith("<!-- generated by rimflow render")
    except OSError:
        return False


def dirty_beyond_origin(c: Path) -> bool:
    """Dirty or untracked paths, minus the noise origin/main already has and the records kept. Fails closed: unreadable
    status is dirty."""
    r = subprocess.run(["git", "--no-optional-locks", "status", "--porcelain", "-z", "--untracked-files=all"], cwd=c,
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        raise RuntimeError("git status: " + (r.stderr or r.stdout).strip())
    ents = [e for e in r.stdout.split("\0") if e]
    i = 0
    while i < len(ents):
        e = ents[i]
        i += 1
        if e[:1] in "RC":          # a rename or copy carries its source as the next field
            i += 1
        if noise_on_origin(c, e[3:]) or transcript_kept(c, e[3:]) or (e[:2] == "??" and derived_view(c, e[3:])):
            continue
        if e[:2] in (" M", "M ", "MM") and rebuilt_from_head(c, e[3:]):
            continue
        if e[:2] == " M" and same_bytes_as_head(c, e[3:]):
            continue
        return True
    return False


def same_bytes_as_head(c: Path, path: str) -> bool:
    """A worktree file whose bytes equal HEAD's: git lists it only for a mode change (a tool rewrote it and dropped the
    exec bit), so it holds nothing to lose. IGN_NIGHT_ORDER stranded on that alone on 2026-12-15
    (work_belt-20261215191905). Any doubt is not covered."""
    f = c / path
    try:
        return f.is_file() and not f.is_symlink() and f.read_bytes() == blob_at(c, "HEAD", path)
    except (OSError, subprocess.SubprocessError):
        return False


def rebuilt_from_head(c: Path, path: str) -> bool:
    """A modified `.dll` or `.dll.srchash` that a build wrote again from the committed source: the stamp differs from
    HEAD's only in its "# dll:" line, and that line names the bytes on disk. Any changed source shows dirty on its own, so
    such a clone holds nothing a rebuild cannot make. Two certificate-rerun clones stranded on rebuilt DLLs alone on
    2026-12-15 (work_belt-20261215191905); scratch_stranded excuses DLLs the same way. Any doubt is not covered."""
    stamp = path + ".srchash" if path.endswith(".dll") else path
    if not stamp.endswith(".dll.srchash"):
        return False
    try:
        now = (c / stamp).read_text().splitlines()
        head = git("show", "HEAD:" + stamp, cwd=c, timeout=60).splitlines()
        dll = hashlib.sha256((c / stamp[:-len(".srchash")]).read_bytes()).hexdigest()
    except (OSError, UnicodeDecodeError, subprocess.SubprocessError, RuntimeError):
        return False
    body = lambda ls: [ln for ln in ls if not ln.startswith("# dll:")]
    return bool(body(now)) and body(now) == body(head) and f"# dll: {dll}" in now


POOL_STATE = ("infrastructure/state/lessons/",)     # relentless.py POOL_STATE, the same list


def commit_is_state(c: Path, sha: str) -> bool:
    """True when the commit is a single-parent commit touching only POOL_NOISE / POOL_STATE paths."""
    if len(git("rev-list", "--parents", "-n1", sha, cwd=c, timeout=60).split()) > 2:
        return False
    files = git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha, cwd=c, timeout=60).split("\n")
    files = [f for f in files if f]
    return bool(files) and all(f.startswith(POOL_NOISE + POOL_STATE) for f in files)


ARCHIVE_TAGS = "refs/tags/archive/*"


def cherry_on_origin(c: Path, want: set[str] | None = None) -> set[str]:
    """Local commits whose patch origin/main already holds under another hash (`git cherry` marks them '-'). A merge is
    never listed, so it stays at risk. No readable origin/main: nothing is covered. `want` (the commits the caller asks
    about) skips a ref that reaches none of them beyond the remotes: its cherry could only answer for other commits. One
    `git cherry` against an old tag cost ~3 s and a pool reuse ran one per tag per candidate clone, inside the supervisor
    tick (RELENTLESS_TICK_MEASURE_OUTLASTS_ITS_NAP)."""
    out = set()
    for ref in git("for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags", cwd=c, timeout=60).split():
        if fnmatch.fnmatchcase(ref, ARCHIVE_TAGS):
            # No `git cherry` against an archive tag (refs/tags/archive/*: the belt's kept copy of a dirty tree): it cost ~25 s
            # a tag (~40 min for a clone with 112), and the disk family's sense pass was killed at its 1300 s limit twice on
            # 2026-12-07 (disk, scratch and sense families blind for over an hour). The pool alarm still counts such a
            # commit: commits_at_risk asks commit_content_on_origin of it, which is cheap and stops at the first one at risk.
            # A commit a branch also holds is still asked through that branch.
            continue
        if want is not None and not want & set(git("rev-list", ref, "--not", "--remotes", cwd=c, check=False, timeout=120).split()):
            continue
        r = subprocess.run(["git", "cherry", "refs/remotes/origin/main", ref], cwd=c, capture_output=True, text=True, timeout=300)
        if r.returncode == 0:
            out.update(ln[2:] for ln in r.stdout.splitlines() if ln.startswith("- "))
    return out


def commit_content_on_origin(c: Path, sha: str) -> bool:
    """Every path this single-parent commit changed already reads the same on origin/main: the rebase that re-resolved a
    ledger line changes the patch id, not the content. A deletion or an empty commit proves nothing and is not covered."""
    if len(git("rev-list", "--parents", "-n1", sha, cwd=c, timeout=60).split()) > 2:
        return False
    files = [f for f in git("diff-tree", "--no-commit-id", "--name-only", "-z", "-r", "--root", sha, cwd=c, timeout=60).split("\0") if f]
    for f in files:
        mine = blob_at(c, sha, f)
        if mine is None or not content_on_origin(c, f, mine):
            return False
    return bool(files)


def commits_at_risk(c: Path, shas: list[str], strict: bool) -> bool:
    """Any of these local commits whose content is nowhere else. A commit origin/main holds under another hash loses nothing
    even to a reuse's reset (POOL_STRANDED_FIX_LANDED_COMMITS_STILL_HOWL: breach 3 of 2026-11-03 was all such); a state commit
    origin lacks is only excused from the alarm, since the belt's eviction bundle carries it and a reuse would not."""
    rest = [x for x in shas if strict or not commit_is_state(c, x)]
    if not rest:
        return False
    cherry = cherry_on_origin(c, set(rest))
    return any(x not in cherry and not commit_content_on_origin(c, x) for x in rest)


def clone_unpushed(c: Path, strict: bool = False) -> list[str]:
    """What this clone holds that no remote ref does and origin/main does not hold under another hash: commits, a stash,
    dirty or untracked files. Empty = nothing at risk. Fails closed: a clone git cannot read reports itself unreadable."""
    out = []
    try:
        # A reuse (strict) resets only the branch and keeps every tag, so a tag-only commit is not at risk to it; its
        # per-tag `git cherry` cost ~19 min a launch on a pool clone with 130 archive tags (reuse-ignores-archive-tags).
        refs = ["--branches", "HEAD"] if strict else ["--branches", "--tags"]
        shas = git("rev-list", *refs, "--not", "--remotes", cwd=c, timeout=120).split()
        # a worker's trailing lesson/ledger commit is carried by relentless's eviction bundle (POOL_STATE_COMMITS_PIN_CLONE_FOREVER):
        # it must not read as stranded work, or the alarm fires on a clone the belt can already release
        if commits_at_risk(c, shas, strict):
            out.append("commits")
        if git("stash", "list", cwd=c, timeout=60):
            out.append("stash")
        if dirty_beyond_origin(c):
            out.append("dirty")
    except Exception as e:
        out.append("unreadable: " + str(e)[:80])
    return out


def clone_in_use(c: Path) -> bool:
    """A process other than this one has its cwd in `c`. /proc's cwd is the real path, so `c` is compared by its own
    real path: a pool reached through a symlink still sees its live runs."""
    me = os.getpid()
    c = os.path.realpath(c)
    pre = str(c) + os.sep
    for d in glob.glob("/proc/[0-9]*"):
        if d == f"/proc/{me}":
            continue
        try:
            cwd = os.readlink(d + "/cwd")
        except OSError:
            continue
        if cwd == str(c) or cwd.startswith(pre):
            return True
    return False


def pool_state_files() -> list[str]:
    """Every relentless item's state file: relentless.py Store writes store/items/<item>/state.json."""
    return glob.glob(os.environ.get("RM_POOL_STATE_GLOB", str(RM / "runs" / "store" / "items" / "*" / "state.json")))


def item_clone_paths(st) -> set[str]:
    """Real paths for an item's work, check and help clones."""
    if not isinstance(st, dict):
        return set()
    return {os.path.realpath(h["clone"]) for h in (st, st.get("check"), st.get("help"))
            if isinstance(h, dict) and isinstance(h.get("clone"), str) and h["clone"]}


def owned_by_item(c: Path) -> bool:
    """A live relentless item names this clone as its work, check or help clone and is not put down. The belt owns it then, and a
    live game phase keeps it on purpose, so the idle hour does not make it stranded (POOL_STATE_COMMITS_PIN_CLONE_FOREVER). A held,
    blocked or game-waiting item's clone is released at once with all it holds, so one still standing here idle for the hour is
    work release_parked could not carry, and that is the alarm (POOL_STRANDS_SALVAGE_BLOCKED_HOLD_THE_BAG)."""
    real = os.path.realpath(c)
    for f in pool_state_files():
        try:
            st = json.loads(Path(f).read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(st, dict) or st.get("status") in ("done", "retired", "held", "blocked"):
            continue
        if st.get("status") == "game" and (st.get("game") or {}).get("phase") not in ("staging", "proving"):
            continue
        if real in item_clone_paths(st):
            return True
    return False


def clone_idle_s(c: Path) -> float:
    """Seconds since work last touched the clone's git state. No FETCH_HEAD: a fetch is a read, and a fixer's fetch in a
    stranded clone restarted this clock and closed the breach with no repair (2026-12-16T06:36Z,
    OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL). Work writes the index, HEAD or its reflog, and files (clone_unlanded's newest)."""
    newest = 0.0
    for n in (".git/index", ".git/HEAD", ".git/logs/HEAD"):
        try:
            newest = max(newest, (c / n).stat().st_mtime)
        except OSError:
            pass
    return time.time() - newest if newest else 0.0


_REFRESH_LOCK = threading.Lock()
_PRINTS_LOCK = threading.Lock()
POOL_READ_THREADS = 8


def _per_clone(fn, clones: list) -> list:
    """fn over every clone, in order, POOL_READ_THREADS at a time. Each clone's reading is git subprocesses and a tree walk,
    so threads overlap the waits: the disk family read 16 pool clones in 8.8 s one by one (2026-11-05), past the metronome's
    15 s sense limit beside its pair. Still a live read of every clone each pass; an exception in any clone raises, as before."""
    if len(clones) < 2:
        return [fn(c) for c in clones]
    with ThreadPoolExecutor(max_workers=min(POOL_READ_THREADS, len(clones))) as ex:
        return list(ex.map(fn, clones))


def level_origin_ref(c: Path, refreshed: list) -> bool:
    """Bring an idle clone's origin/main up to the store's, so a verdict is not against a ref a day old; the store is refreshed
    once per reading, from the mirror (rm-mirror.timer, minutes behind GitHub against an hour's idle). The fetch writes
    the ref alone, not FETCH_HEAD: a reading leaves no trace in the clone it reads.
    False = the ref stayed as it was; the verdict then errs toward stranded."""
    with _REFRESH_LOCK:      # pool_reading levels clones from threads: the store is refreshed once, before any fetch from it
        try:
            if not refreshed:
                refreshed.append(True)
                refresh()
        except Exception:
            pass     # a stale store still levels a staler clone
    try:
        git("fetch", "-q", "--no-write-fetch-head", "--no-auto-maintenance", "--no-tags", str(store_path()),
            f"+{STORE_REF}:refs/remotes/origin/main", cwd=c, timeout=120)
        return True
    except Exception:
        return False


# The sizes ops_watch's disk sense reads (pool_reading(cached_sizes=True)). Danger the age guards: a clone that grew since
# its last walk. Free space on / is read live every pass, so a filling disk is never hidden; a stale size moves only the
# floor margin's "largest clone" term. A walk of every clone took 37.9 s in series at load 29 on 2026-11-22, past the
# sense phase's 15 s kill (RIMMANDRAKE_UNBLIND_OPS_DISK_FAMILY_TWENTY_OVERRUNS_STRAIGHT). The disk family runs about every
# 12 min, so SIZE_WALKS_PER_PASS of 16 clones refreshes every size within SIZE_MAX_AGE_S.
SIZE_MAX_AGE_S = 3600
SIZE_WALKS_PER_PASS = 4


def _sizes_path() -> Path:
    return state_dir() / "pool_sizes.json"


def _sizes_to_walk(clones: list, now: float, max_refresh: int | None = None) -> tuple[set, dict]:
    """-> (names to walk this pass, {name: (bytes, epoch)} usable as is). A clone with no size, a size past
    SIZE_MAX_AGE_S, or a size older than the clone's own directory (a clone made again under the same name) is walked;
    then the max_refresh (default SIZE_WALKS_PER_PASS) oldest of the rest."""
    try:
        rec = json.loads(_sizes_path().read_text())
        rec = rec if isinstance(rec, dict) else {}
    except (OSError, ValueError):
        rec = {}
    walk, have = set(), {}
    for c in clones:
        r = rec.get(c.name)
        try:
            born = c.stat().st_ctime
        except OSError:
            born = now
        ok = (isinstance(r, dict) and isinstance(r.get("bytes"), int) and isinstance(r.get("epoch"), (int, float))
              and now - SIZE_MAX_AGE_S < r["epoch"] <= now + 60 and r["epoch"] >= born)
        if ok:
            have[c.name] = (r["bytes"], r["epoch"])
        else:
            walk.add(c.name)
    n_refresh = SIZE_WALKS_PER_PASS if max_refresh is None else max_refresh
    if n_refresh > 0:
        for name in sorted(have, key=lambda n: have[n][1])[:n_refresh]:
            walk.add(name)
    return walk, {n: v for n, v in have.items() if n not in walk}


class PoolUnreadable(OSError):
    """The pool root exists and this process may not look (a walled unit). ops_watch turns it into its 9999 alarm."""


def pool_reading(risk: bool = True, cached_sizes: bool = False, root: Path | None = None,
                 max_refresh: int | None = None) -> dict:
    """Live: count, bytes, oldest clone, and every idle clone with unpushed work. Written to pool.json for RimPulse.
    A clone someone is using (touched within the idle hour, a process's cwd, or named by a live item) can never be stranded,
    so its git reading is skipped and it is listed as busy: reading every clone's unpushed commits cost the ops_watch disk
    family ~1000 git spawns a pass and pushed the metronome's sense phase past its 15 s limit
    (DISK_COLLECTOR_SHRINK_THOUSAND_FORKS_A_BEAT). `risk=False` (count and bytes only: the reaper's sanity) reads no git
    at all and writes no pool.json, as its unpushed and stranded lists are not a reading. `cached_sizes=True` (ops_watch's
    disk sense only) takes a clone's bytes from its last walk when that is under SIZE_MAX_AGE_S old and walks the rest
    (_sizes_to_walk); the count, free space and git readings stay live. Every other caller walks every clone. `root`: one
    of pool_roots() (default pool_root()); its disk and its clones are read, and pool.json is written for the default only."""
    own = root is None or Path(root) == pool_root()
    root, cmax = (pool_root() if root is None else Path(root)), pool_cap()
    try:
        os.listdir(root)     # is_dir() is False on a denied parent too: a blind look is not an empty pool, and writes no reading
    except FileNotFoundError:
        pass
    except OSError as e:
        raise PoolUnreadable(f"{root}: {e.strerror}") from e
    refreshed: list = []
    now = time.time()

    def one(c: Path) -> dict:
        try:
            born = c.stat().st_ctime
        except OSError:
            born = now
        # unpushed work in a clone someone is working in is the job; unpushed work nobody touches for an hour is stranded.
        # The cheap gates first: idle is read before git touches anything in it, and a busy clone's git is never read.
        busy = not risk or clone_idle_s(c) < POOL_IDLE_S or clone_in_use(c) or owned_by_item(c)
        unp = None if busy else clone_unpushed(c)
        stranded = bool(unp)
        if stranded and level_origin_ref(c, refreshed):     # only a clone about to alarm is worth the fetch, and it is idle
            unp = clone_unpushed(c)
            stranded = bool(unp)
        b, at = have[c.name] if c.name in have else (clone_bytes(c), time.time())
        return {"name": c.name, "bytes": b, "size_epoch": at, "age_h": round((now - born) / 3600, 2),
                "unpushed": unp, "busy": busy, "stranded": stranded}

    clones = [c for c in (sorted(root.glob("*")) if root.is_dir() else []) if (c / ".git").exists()]
    if cached_sizes and own:
        walk, have = _sizes_to_walk(clones, now, max_refresh=max_refresh)
    else:
        walk, have = {c.name for c in clones}, {}
    rows = _per_clone(one, clones)
    if cached_sizes and own:
        try:
            sp = _sizes_path()
            tmp = sp.with_name(f".{sp.name}.{os.getpid()}.tmp")
            tmp.write_text(json.dumps({r["name"]: {"bytes": r["bytes"], "epoch": r["size_epoch"]} for r in rows}))
            os.replace(tmp, sp)
        except OSError:
            pass
    tot = sum(r["bytes"] for r in rows)
    held = [r["name"] for r in rows if r["stranded"]]
    d = {"ts": now_iso(), "epoch": now, "root": str(root), "count": len(rows), "max_clones": cmax,
         "bytes": tot, "gb": round(tot / 1e9, 2),
         "oldest_h": max([r["age_h"] for r in rows], default=0.0), "unpushed": [r["name"] for r in rows if r["unpushed"]],
         "busy": [r["name"] for r in rows if r["busy"]], "stranded": held, "clones": rows,
         "sizes_oldest_s": round(max([now - r["size_epoch"] for r in rows], default=0.0), 1)}
    d.update(floor_reading(max((r["bytes"] for r in rows), default=0), root))
    # under the floor, or a floor nobody can read: both refuse every new clone, so both are a breach
    d["breach"] = int(len(rows) > cmax) + int(d["margin_bytes"] is None or d["margin_bytes"] < 0) + len(held)
    if not risk or not own:
        return d
    try:
        (state_dir() / "pool.json").write_text(json.dumps(d))
    except OSError:
        pass
    return d


# Every other helper clone. LIQUIDNET_SURFACEGAP_FIX_UNLANDED_CLONES: two clones under rm/scratch sat four days holding work
# nothing alarmed on, because the pool reading above sees only relentless/clones and the reaper only reports what it may delete.
# Tracking refs prove nothing here (a clone's origin may be a seat clone, and a stale one reads "ahead 8" after a rewrite):
# only the mirror proves a push, as in scratch_reap. A pre-rewrite clone's commits are excused by main carrying the same author
# AND committer second: the rewrite changed subjects, emails and blobs (measured on 56 commits of liquidnet_shrink), never dates.
SCRATCH_SCAN_DEPTH = 5
_MAIN_PRINTS: set | None = None
_MAIN_BY_SUBJECT: dict = {}     # subject -> [main sha]: a landing keeps it (RIMMANDRAKE_EXEMPT_LANDED_PRESYNC_BACKUPS_...)


def scratch_clone_dirs() -> list[Path]:
    """Clones under rm/scratch, and those of this repo in agents' session dirs. Not the rest of ~/.seat-tmp: 1,400 selftest
    fixtures live there, and 499 of the 512 session rows measured on 2026-11-01 were toy repos a test had made."""
    import scratch_reap as sr
    out = set(sr.find_clones(scratch_root(), depth=SCRATCH_SCAN_DEPTH))
    for s in glob.glob(os.environ.get("RM_SESSION_GLOB", str(Path.home() / ".seat-tmp/*/claude-*/*/*"))):
        for c in sr.find_clones(Path(s), depth=SCRATCH_SCAN_DEPTH):
            if any(n in sr.git(c, "remote", "-v").stdout for n in ("RimMandrake", str(RM) + "/")):
                out.add(c)
    return sorted(out)


def main_prints() -> set:
    """{"author-second committer-second"} on main. Asked only when a clone holds commits the mirror's refs do not reach."""
    with _PRINTS_LOCK:       # scratch_stranded's threads: one git log of main, not one each
        return _main_prints()


def _main_prints() -> set:
    global _MAIN_PRINTS, _MAIN_BY_SUBJECT
    if _MAIN_PRINTS is None:
        import scratch_reap as sr
        r = sr.git(sr.origin_mirrors()[0], "log", "-z", sr.mirror_tips()[0], "--format=%at %ct %H%x1f%s")
        if r.returncode:
            raise RuntimeError("cannot read main on the mirror")
        prints, by_subject = set(), {}
        for at, ct, h, subject in split_log(r.stdout):
            prints.add(at + " " + ct)
            by_subject.setdefault(subject, []).append(h)
        _MAIN_PRINTS, _MAIN_BY_SUBJECT = prints, by_subject
    return _MAIN_PRINTS


def split_log(out: str) -> list[tuple[str, str, str, str]]:
    """`git log -z --format=%at %ct %H%x1f%s` -> [(at, ct, sha, subject)]. NUL-framed: a subject holding U+2028 or any other
    splitlines() separator crashed the scan (review, 2026-11-15); the head before the first \x1f never holds one."""
    rows = []
    for rec in out.split("\0"):
        head, _, subject = rec.strip("\n").partition("\x1f")
        parts = head.split()
        if len(parts) == 3:
            rows.append((parts[0], parts[1], parts[2], subject))
    return rows


_PATCH_IDS: dict = {}
MAX_TWINS = 20      # main commits sharing one subject asked per clone commit; past it the commit is work (fails closed)


def patch_id(repo: Path, sha: str) -> str | None:
    """git patch-id --verbatim of one commit, or None (a merge, an empty commit, or anything git cannot read). Verbatim:
    --stable ignores whitespace, so `"a b"` and `"ab"` matched (review, 2026-11-15). Cached per sha."""
    key = (str(repo), sha)
    if key not in _PATCH_IDS:
        _PATCH_IDS[key] = _patch_id(repo, sha)
    return _PATCH_IDS[key]


def _patch_id(repo: Path, sha: str) -> str | None:
    import scratch_reap as sr
    show = sr.git(repo, "show", "--no-color", "--format=commit %H", sha)
    if show.returncode or not show.stdout.strip():
        return None
    r = sr.git(repo, "patch-id", "--verbatim", stdin=show.stdout)
    return (r.stdout.split() or [None])[0] if r.returncode == 0 else None


def rebased_on_main(c: Path, sha: str, subject: str, tip: str | None = None) -> bool:
    """RIMMANDRAKE_EXEMPT_LANDED_PRESYNC_BACKUPS_REBASE_HID_THE_PRINT: seat_sync rebases a clone's commit onto main and keeps
    the original on a backup/*-pre-sync-* branch. The landed twin keeps the subject and the patch, not the author or committer
    second (both moved 19-40 s on two real twins, 2026-11-15). Only main's commits of the same subject are asked, so a reading
    stays a few patch-ids, not a day of main (21 s measured). A subject main has reverted, more than MAX_TWINS twins, no patch,
    or any doubt is work."""
    import scratch_reap as sr
    twins = _MAIN_BY_SUBJECT.get(subject) or []
    if not subject or 'Revert "%s"' % subject in _MAIN_BY_SUBJECT or len(twins) > MAX_TWINS:
        return False
    mine = patch_id(c, sha) if twins else None
    if bool(mine) and any(patch_id(sr.origin_mirrors()[0], h) == mine for h in twins):
        return True
    # RIMMANDRAKE_EXCUSE_PUBLISHED_TWIN_WHOSE_REVIEW_FLAG_CONTEXT_MOVED (seats-20261206003720): ./publish re-made a commit on a
    # newer main; its code patch landed as it was, but a line it appended to a noise .jsonl shard landed in another context,
    # so the whole patch-id differed. The twin is landed when the patch outside those shards matches and main (tip) holds
    # every line of each shard at this commit. No shard, no tip, a deleted shard or any doubt is work.
    if not twins or not tip or not shard_lines_on_main(c, sha, tip):
        return False
    code = code_patch_id(c, sha)
    return bool(code) and any(code_patch_id(sr.origin_mirrors()[0], h) == code for h in twins)


NOISE_SHARD_EXCLUDES = tuple(f":(exclude,glob){p}**/*.jsonl" for p in POOL_NOISE)


def code_patch_id(repo: Path, sha: str) -> str | None:
    """patch_id of one commit with every noise .jsonl shard left out (verbatim, as patch_id), or None (nothing else changed,
    or git cannot read it). Cached per sha."""
    key = (str(repo), sha, "code")
    if key not in _PATCH_IDS:
        import scratch_reap as sr
        show = sr.git(repo, "show", "--no-color", "--format=commit %H", sha, "--", ".", *NOISE_SHARD_EXCLUDES)
        r = sr.git(repo, "patch-id", "--verbatim", stdin=show.stdout) if not show.returncode and show.stdout.strip() else None
        _PATCH_IDS[key] = (r.stdout.split() or [None])[0] if r is not None and r.returncode == 0 else None
    return _PATCH_IDS[key]


def shard_lines_on_main(c: Path, sha: str, tip: str) -> bool:
    """True when the commit changes at least one noise .jsonl shard and main (tip) holds every line of each such shard as it
    stands at the commit. A deleted shard, an unreadable blob or any doubt: False."""
    import scratch_reap as sr
    try:
        r = sr.git(c, "diff-tree", "--no-commit-id", "--name-only", "-r", "-z", sha)
        shards = [f for f in r.stdout.split("\0") if f.startswith(POOL_NOISE) and f.endswith(".jsonl")]
        if r.returncode or not shards:
            return False
        for f in shards:
            mine, theirs = sr.git(c, "cat-file", "blob", f"{sha}:{f}"), sr.git(c, "cat-file", "blob", f"{tip}:{f}")
            if mine.returncode or theirs.returncode or not holds_content(
                    f, mine.stdout.encode("utf-8", "surrogateescape"), theirs.stdout.encode("utf-8", "surrogateescape")):
                return False
        return True
    except (OSError, subprocess.SubprocessError):
        return False


_TIP_LINES: dict[str, frozenset] = {}      # blob id -> the lines of that blob: the mirror's main, read once for every clone
_TIP_LINES_LOCK = threading.Lock()


def forget_tip_lines() -> None:
    """Let go of the lines kept for ledger_commit_on_mirror (a pass's end: one tip shard is 40 MB)."""
    with _TIP_LINES_LOCK:
        _TIP_LINES.clear()


def _blob_ids(sr, c: Path, rev: str, files: list[str]) -> dict[str, str] | None:
    """{path: blob id} of `files` at `rev` from one ls-tree, no blob read; a path `rev` lacks is not in it. None: git could
    not say."""
    r = sr.git(c, "ls-tree", "-z", rev, "--", *files)
    if r.returncode:
        return None
    out = {}
    for rec in r.stdout.split("\0"):
        meta, _, path = rec.partition("\t")
        parts = meta.split()
        if len(parts) == 3 and parts[1] == "blob":
            out[path] = parts[2]
    return out


def _tip_lines(sr, c: Path, blob: str) -> frozenset | None:
    """The lines of one blob of the mirror's main, read once while the others wait (the pass's clones ask in threads)."""
    with _TIP_LINES_LOCK:
        if blob not in _TIP_LINES:
            r = sr.git(c, "cat-file", "blob", blob)
            if r.returncode:
                return None
            _TIP_LINES[blob] = frozenset(r.stdout.encode("utf-8", "surrogateescape").splitlines())
        return _TIP_LINES[blob]


def ledger_commit_on_mirror(c: Path, sha: str, tip: str) -> bool:
    """RIMMANDRAKE_EXCUSE_STRANDED_LEDGER_COMMIT_MAIN_HOLDS_ITS_LINES: a single-parent commit that touches only POOL_NOISE
    .jsonl shards, each of whose lines at that commit the mirror's main (tip) already holds. A helper's ledger close that its
    ./publish re-made on a newer main lands under another hash and another patch (the append's context moved), so neither the
    print nor rebased_on_main sees it (2026-11-23: a false strand took a disk incident to his rung). A deletion, any other
    path, an unreadable blob, or any doubt is work. A shard whose blob id is the tip's holds without a read, and the tip's
    own blob is read once for all the clones a pass judges (forget_tip_lines)."""
    import scratch_reap as sr
    try:
        if len(sr.git(c, "rev-list", "--parents", "-n1", sha).stdout.split()) != 2:
            return False
        r = sr.git(c, "diff-tree", "--no-commit-id", "--name-only", "-r", "-z", sha)
        files = [f for f in r.stdout.split("\0") if f]
        if r.returncode or not files or not all(f.startswith(POOL_NOISE) and f.endswith(".jsonl") for f in files):
            return False
        mine_ids, their_ids = _blob_ids(sr, c, sha, files), _blob_ids(sr, c, tip, files)
        if mine_ids is None or their_ids is None:
            return False
        for f in files:
            m, t = mine_ids.get(f), their_ids.get(f)
            if m is None or t is None:
                return False
            if m == t:
                continue
            mine = sr.git(c, "cat-file", "blob", m)
            theirs = _tip_lines(sr, c, t)
            if mine.returncode or theirs is None or not set(mine.stdout.encode("utf-8", "surrogateescape").splitlines()) <= theirs:
                return False
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def is_foreign_repo(c: Path, tip: str) -> bool:
    """True when the clone is of another repo than the mirror (no root commit in common): the mirror cannot prove a push
    there, so only the clone's own remote refs can (a foreign clone has no stale shared lender). Any doubt: not foreign.
    Seen 2026-11-25: a Codex lane's MandrakeWorkflows-dev clone read 1787 commits on no remote (seats incident)."""
    import scratch_reap as sr
    mine, theirs = (sr.git(x, "rev-list", "--max-parents=0", ref) for x, ref in ((c, "HEAD"), (sr.origin_mirrors()[0], tip)))
    if mine.returncode or theirs.returncode or not mine.stdout.split() or not theirs.stdout.split():
        return False
    return not set(mine.stdout.split()) & set(theirs.stdout.split())


def clone_unlanded(c: Path) -> tuple[list[str], float]:
    """(what this clone alone holds, mtime of its newest dirty file). Branches, HEAD and stash; a tag is an archive, not work.
    Fails closed: what git cannot read reports itself unreadable."""
    if clone_creating(c):
        return [], 0.0
    import scratch_reap as sr
    tips = sr.mirror_tips()
    if not tips:
        raise RuntimeError("no mirror to judge a push against")
    foreign = is_foreign_repo(c, tips[0])
    if foreign:     # the mirror cannot prove a push of another repo: its own remote refs do
        tips = tips + sr.git(c, "for-each-ref", "--format=%(objectname)", "refs/remotes/").stdout.split()
    # An outside reviewer pushes its outside-review/* branch to GitHub; the mirror holds only main, so only the clone's own
    # tracking ref ("update by push") proves that push. No other tracking ref is trusted: a --shared clone's origin/main is stale.
    tips = tips + sr.git(c, "for-each-ref", "--format=%(objectname)", "refs/remotes/origin/outside-review/").stdout.split()
    # refs/heads/backup/*: a kept copy of a line that moved on (a Codex job clone's pre-repair line), not the work line.
    def beyond(tips: list[str]) -> subprocess.CompletedProcess:
        return sr.git(c, "rev-list", "--ignore-missing", "--exclude=refs/remotes/*", "--exclude=refs/tags/*",
                      "--exclude=refs/heads/backup/*", "--all", "--stdin", stdin="".join(f"^{t}\n" for t in tips))
    r = beyond(tips)
    if not r.returncode and r.stdout.split() and not foreign:
        # The mirror lags GitHub by up to a sync: ask GitHub's main itself before a commit reads as on no remote
        # (RIMMANDRAKE_TRUST_LANDED_TIP_MIRROR_LAG_CRIES_UNLANDED). Could not look: the mirror's word stands.
        t = sr.true_tip()
        if t and t not in tips:
            tips = tips + [t]
            r = beyond(tips)
    if r.returncode:
        return ["unreadable: " + r.stderr.strip()[:80]], 0.0
    out = []
    if r.stdout.split():
        d = sr.git(c, "log", "-z", "--no-walk=unsorted", "--stdin", "--format=%at %ct %H%x1f%s", stdin=r.stdout)
        if d.returncode:
            return ["unreadable: the commits the mirror lacks"], 0.0
        prints = main_prints()
        n = sum(at + " " + ct not in prints and not rebased_on_main(c, h, subject, tips[0]) and not ledger_commit_on_mirror(c, h, tips[0])
                for at, ct, h, subject in split_log(d.stdout))
        if n:
            out.append(f"{n} commit(s) on no remote")
    # A --no-checkout clone (no .git/index and nothing outside .git) was never checked out; git status would report every
    # tracked file in HEAD as deleted (2026-12-09T23:43:49Z: 71k files -> 950 s cat-file storm -> SEATS_BLIND).
    # Any file outside .git, or any checked-out clone (.git/index present), still runs git status as before.
    if not (c / ".git" / "index").exists():
        try:
            if not any(p.name != ".git" for p in c.iterdir()):
                return out, 0.0
        except OSError:
            pass
    st = sr.git(c, "status", "--porcelain=v1", "-z", "--untracked-files=normal")
    if st.returncode:
        return out + ["unreadable: " + st.stderr.strip()[:80]], 0.0
    recs, paths, deleted, i = st.stdout.split("\0"), [], set(), 0
    while i < len(recs):
        x = recs[i]
        i += 1
        if len(x) >= 4:
            i += x[0] in "RC"                # -z: the old name is the next field
            p = x[3:]
            if not sr.disposable(p) and not p.endswith((".dll", ".dll.srchash")):      # a build writes those again
                paths.append(p)
                if x[0] == "D" or x[1] == "D":
                    deleted.add(p)
    # SCRATCH_STRANDED_FIX_SHARDS_CRY_WOLF: a helper's ledger/review shard whose every line main already holds is not work.
    # Judged against the mirror's main, never the clone's own origin/main (a --shared clone's ref is days stale).
    # Batched in O(1) cat-file subprocesses (OPS_SEATS_READING_RESTORE_IMJA_SQKP, 2026-12-09T23:43:49Z).
    paths = _filter_noise_on_mirror(c, paths, tips[0], skip=deleted)
    # A conversations/ record is kept beside the pool (transcript_kept), as the pool's own reading does: a Codex fresh-reader
    # clone holding only its transcript rang disk.pool_breach 2026-12-13T11:54Z (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL).
    paths = [p for p in paths if p in deleted or not transcript_kept(c, p)]
    newest = 0.0
    for p in paths:
        try:
            newest = max(newest, os.lstat(c / p).st_mtime)
        except OSError:
            pass
    if paths:
        out.append(f"{len(paths)} dirty file(s)")
    return out, newest


def _filter_noise_on_mirror(c: Path, paths: list[str], tip: str, skip: set[str] = frozenset()) -> list[str]:
    """Filter out paths whose content mirror's main (tip) already holds, using at most one `git cat-file --batch-check`
    and one `git cat-file --batch` (for POOL_NOISE .jsonl shards whose sizes differ) instead of spawning one git process
    per dirty file. Deletions (skip), symlinks, unreadable blobs or any doubt are never excused (fails closed)."""
    if not paths:
        return paths
    import scratch_reap as sr
    excused: set[str] = set()
    cands: list[tuple[str, Path, int]] = []
    for p in paths:
        if p in skip:
            continue
        if "\n" in p or "\r" in p:
            if noise_on_mirror(c, p, tip):
                excused.add(p)
            continue
        f = c / p
        try:
            st = os.lstat(f)
        except OSError:
            continue
        if not stat.S_ISREG(st.st_mode):
            continue
        cands.append((p, f, st.st_size))
    if not cands:
        return [p for p in paths if p not in excused]
    chk = sr.git(c, "cat-file", "--batch-check=%(objecttype) %(objectname) %(objectsize)",
                 stdin="".join(f"{tip}:{p}\n" for p, _, _ in cands))
    lines = chk.stdout[:-1].split("\n") if chk.returncode == 0 and chk.stdout.endswith("\n") else []
    jsonl_cands: list[tuple[str, Path, str]] = []
    if len(lines) == len(cands):
        for (p, f, st_size), line in zip(cands, lines):
            parts = line.split()
            if len(parts) != 3 or parts[0] != "blob":
                continue
            oid = parts[1]
            try:
                obj_size = int(parts[2])
            except ValueError:
                continue
            if st_size == obj_size and len(oid) in (40, 64):
                try:
                    data = f.read_bytes()
                except OSError:
                    continue
                h = hashlib.sha1 if len(oid) == 40 else hashlib.sha256
                if h(f"blob {len(data)}\0".encode() + data).hexdigest() == oid:
                    excused.add(p)
                    continue
            if p.startswith(POOL_NOISE) and p.endswith(".jsonl"):
                jsonl_cands.append((p, f, oid))
    if jsonl_cands:
        batch = sr.git(c, "cat-file", "--batch", stdin="".join(f"{oid}\n" for _, _, oid in jsonl_cands))
        if batch.returncode == 0:
            buf = batch.stdout.encode("utf-8", "surrogateescape")
            pos = 0
            for p, f, _ in jsonl_cands:
                nl = buf.find(b"\n", pos)
                if nl < 0:
                    break
                hdr = buf[pos:nl].split()
                if len(hdr) != 3 or hdr[1] != b"blob":
                    pos = nl + 1
                    continue
                try:
                    size = int(hdr[2])
                except ValueError:
                    break
                end = nl + 1 + size
                if end > len(buf):
                    break
                theirs = buf[nl + 1:end]
                pos = end + 1
                try:
                    if holds_content(p, f.read_bytes(), theirs):
                        excused.add(p)
                except OSError:
                    continue
    return [p for p in paths if p not in excused]


def noise_on_mirror(c: Path, path: str, tip: str) -> bool:
    """A dirty file whose content the mirror's main (tip) already holds: a POOL_NOISE record by holds_content, any other path
    only byte for byte (RIMMANDRAKE_EXCUSE_STRANDED_FILES_MAIN_HOLDS_BYTE_FOR_BYTE: a dead session's copy of edits main landed
    under another hash). A deletion, an unreadable file or blob, or any doubt is not covered."""
    import scratch_reap as sr
    try:
        f = c / path
        if f.is_symlink() or not f.is_file():
            return False
        r = sr.git(c, "cat-file", "blob", f"{tip}:{path}")
        theirs = r.stdout.encode("utf-8", "surrogateescape") if r.returncode == 0 else None
        if not path.startswith(POOL_NOISE):
            return theirs is not None and f.read_bytes() == theirs
        return holds_content(path, f.read_bytes(), theirs)
    except (OSError, subprocess.SubprocessError):
        return False


def never_a_clone(c: Path) -> bool:
    """A directory someone ran `git init` in and nothing more: no commit, no ref, no remote, nothing staged. It was cloned
    from nothing, so it is loose files in scratch, which this scan never reads (a build's `git archive` export rang
    disk.pool_breach, 2026-12-27). Any doubt, a git that cannot answer: False."""
    import scratch_reap as sr
    if sr.git(c, "rev-parse", "-q", "--verify", "HEAD").returncode != 1:     # 1 = an unborn branch
        return False
    return all(not r.returncode and not r.stdout.strip()
               for r in (sr.git(c, *a) for a in (("for-each-ref",), ("remote",), ("ls-files",))))


def left_by_run(unit: str, runs: dict | None = None, cgroup: str | None = None) -> list[tuple[str, list[str]]]:
    """(path, what it holds) for each scratch clone that the live run `unit` made and that holds work nowhere else: the
    Stop hold asks it at the run's end (stop_hold.py), so the run lands or removes them before they read stranded.
    [] when this process is not in that unit's own claude-seat scope."""
    text = Path("/proc/self/cgroup").read_text() if cgroup is None else cgroup
    seat = cgroup_seat(text)
    if not seat or f"-{unit}.scope" not in text:
        return []
    runs = live_runs() if runs is None else runs
    if seat not in runs:
        return []
    out = []
    for c in scratch_clone_dirs():
        if live_run_made(c, {seat: runs[seat]}) and not never_a_clone(c):
            risk, _ = clone_unlanded(c)
            if risk:
                out.append((str(c), risk))
    return out


def scratch_stranded() -> dict:
    """Live: every helper clone holding work nowhere else that nobody has touched for an hour. A clone on the reaper's PROTECTED
    list counts like any other: protected from deletion is not excused from landing. Written for RimPulse; ops_watch alarms."""
    now = time.time()
    import scratch_reap as sr
    sr.mirror_tips()     # its cache fills by appending: fill it before the threads read it
    # A detached or role run's clones sit under rm/scratch/<its seat>/ (seat(): the scope name less its number). While
    # that run lives they are its work, landed in turn, not stranded: 6 Codex clones of a live run read stranded on
    # 2026-11-25 (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL). Only a unit's seat dir ("-rm-" in it) is excused: a bare
    # seat such as BENCH is always live, and would excuse its clones for good. When the run ends, the excuse ends.
    live = {s for s in live_seats() if "-rm-" in s}
    # A run's last landing can come minutes after its process exits (2026-11-25T09:42Z, cxs-deployshard-1795594915 read
    # stranded the pass after its run ended, and was on origin by 09:52Z). A seat dir seen live inside the last idle hour
    # still holds its clones; the record is this function's own state file.
    # A run can also make a clone outside its seat dir. live_run_made names the maker once; "made" keeps it, so the clone
    # is held by the same live_seen clock after the run ends.
    try:
        last = json.loads((state_dir() / "scratch_stranded.json").read_text())
        prev, made = (d if isinstance(d, dict) else {} for d in (last.get("live_seen"), last.get("made")))
    except (OSError, ValueError, AttributeError):
        prev, made = {}, {}
    live_seen = {k: v for k, v in prev.items() if isinstance(v, (int, float)) and now - v < POOL_IDLE_S}
    live_seen.update({s: now for s in live})
    live = set(live_seen)
    runs = live_runs()
    root = scratch_root()

    def owner_live(c: Path) -> bool:
        try:
            rel = c.relative_to(root)
        except ValueError:
            return False
        return len(rel.parts) > 1 and rel.parts[0] in live

    def one(c: Path) -> dict | None:
        idle = clone_idle_s(c)               # read before git touches anything in it
        risk, newest = clone_unlanded(c)
        if not risk:
            return None
        idle = min(idle, now - newest) if newest else idle
        row = {"path": str(c), "holds": risk, "idle_h": round(idle / 3600, 2), "stranded": False}
        if owner_live(c):
            row["owner_live"] = True
        else:
            row["stranded"] = idle >= POOL_IDLE_S and not clone_in_use(c)
            if row["stranded"] and never_a_clone(c):
                row.update(stranded=False, not_a_clone=True)
            if row["stranded"]:
                maker = made.get(str(c)) if made.get(str(c)) in live else live_run_made(c, runs)
                if maker:
                    row.update(stranded=False, made_by=maker)
        return row

    try:
        rows = [r for r in _per_clone(one, scratch_clone_dirs()) if r is not None]
    finally:
        forget_tip_lines()
    d = {"ts": now_iso(), "epoch": now, "stranded": [r["path"] for r in rows if r["stranded"]], "rows": rows,
         "live_seen": live_seen, "made": {r["path"]: r["made_by"] for r in rows if r.get("made_by")}}
    try:
        (state_dir() / "scratch_stranded.json").write_text(json.dumps(d))
    except OSError:
        pass
    return d


def pool_admit(dest: Path, reading: dict | None = None) -> str | None:
    """None = may create; else the refusal. Called before any pool clone is made. The floor reads the disk of the root
    that `dest` goes in (the-floor-reads-the-disk-the-clone-goes-to); the count cap counts every root."""
    if dest.parent not in pool_roots():
        return None
    r = reading or pool_reading(risk=False, root=dest.parent)     # count, sizes and free space are all it asks
    cmax = pool_cap()
    count = max(r["count"], pool_count_all()) if len(pool_roots()) > 1 else r["count"]
    if count >= cmax:
        return f"pool full: {count} clones, cap {cmax} (no idle clone to reuse); finish or push one, then retry"
    if r.get("floor_error"):
        return r["floor_error"]
    if r.get("margin_bytes", r["margin_gb"]) < 0:
        custom_file = Path(SLOT_RULES).resolve() != _DEFAULT_SLOT_RULES.resolve()
        source = ("RM_POOL_FLOOR_GB" if os.environ.get("RM_POOL_FLOOR_GB") else
                  (f"ops.`{FLOOR_KEY}` in slot_rules.json" if custom_file
                   else "slot_allocator.ops.disk_brake_free_gb in control store"))
        return (f"disk floor: {r['root_free_gb']} GB free on the filesystem for {dest.parent}, less the largest clone "
                f"({r['largest_clone_gb']} GB), is under the {r['floor_gb']:.0f} GB floor ({source}); free disk or "
                f"remove a finished clone, then retry")
    return None


def borrows_only_store(c: Path) -> bool:
    """True when every alternates line of the clone names the store's objects (or it has none: its objects are its own).
    A clone that borrows another pool clone loses objects when that lender is returned and removed: a reused SteveDesktop
    clone read "bad object HEAD" (Pyrelands visit 4, 2026-12-13). An unreadable alternates file reads False."""
    alt = Path(c) / ".git" / "objects" / "info" / "alternates"
    try:
        lines = [ln.strip() for ln in alt.read_text().splitlines()]
    except FileNotFoundError:
        return True
    except OSError:
        return False
    st = os.path.realpath(store_path() / "objects")
    return all(os.path.realpath(ln) == st for ln in lines if ln and not ln.startswith("#"))


def clone_of_this_repo(c: Path) -> bool:
    """True when the clone's origin is ORIGIN_URL, which `clone` sets on every clone it makes. A pool folder also holds
    clones of other repos (HanSolo's). Such a clone shares no commit with the store, so the reuse's fetch copied the whole
    history (979,910 objects, 13 GB) and two launches on Guardian took 7 to 12 minutes in it (2026-12-23). A clone with no
    origin, or one git cannot read, reads False: the caller makes a fresh clone, about 30 s."""
    try:
        r = subprocess.run(["git", "config", "--file", str(Path(c) / ".git" / "config"), "--get", "remote.origin.url"],
                           capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        return False
    return r.returncode == 0 and r.stdout.strip() == ORIGIN_URL


def pool_reuse(dest: Path, fetch: bool = False, rec: dict | None = None) -> Path | None:
    """Reuse before create: an idle, fully pushed, unowned pool clone is renamed to dest and brought level with origin.
    `fetch` asks origin itself, as `clone --fetch` does: the store is seeded from the mirror, which lags origin, and a
    reuse that skipped it left a just-published sha absent ("unable to read tree"), opened the belt's breaker and held
    it under target (OPS_RELENTLESS_UNSTICK_XARX, 2026-11-02). `rec`, when given, gets the renamed clone's old path
    (`reused_from`) and its alternates lines (`reused_alternates`), for the uses.jsonl record."""
    root = dest.parent
    if root not in pool_roots():      # a clone is reused only within its own disk: a rename across disks is a copy
        return None
    named = ""
    named_real = set()
    for f in pool_state_files():
        try:
            state = Path(f).read_text()
        except OSError:
            continue
        named += state
        try:
            named_real.update(item_clone_paths(json.loads(state)))
        except ValueError:
            continue
    # a warm clone (relentless_disk.park: WIP bundled, reset level and clean) is ready now; any other waits its idle hour
    for c in sorted(root.glob("*"), key=lambda p: (not p.name.startswith(POOL_WARM), -clone_idle_s(p))):
        if c == dest or not (c / ".git").exists() or str(c) in named or os.path.realpath(c) in named_real:
            continue
        idle_ok = c.name.startswith(POOL_WARM) or clone_idle_s(c) >= POOL_IDLE_S
        if not idle_ok or not clone_of_this_repo(c):
            continue
        if not borrows_only_store(c):   # its objects live in a clone that is removed when its run returns
            continue
        if clone_in_use(c) or clone_unpushed(c, strict=True):   # reuse resets to main: no commit may be dropped
            continue
        try:
            alt = c / ".git" / "objects" / "info" / "alternates"
            lines = [ln.strip() for ln in alt.read_text().splitlines() if ln.strip()] if alt.is_file() else []
            os.rename(c, dest)
            # a help-* consult clone was gagged (pushurl=read-only-consult); a worker must push
            # to origin, or its ./publish dies "read-only-consult does not appear to be a git repository"
            git("config", "--unset-all", "remote.origin.pushurl", cwd=dest, check=False)
            try:
                refresh()
            except Exception:
                pass     # a stale store still serves a level checkout, as `clone` does
            git("fetch", "-q", str(store_path()), f"+{STORE_REF}:refs/remotes/origin/main", cwd=dest, timeout=900)
            if fetch:
                git("fetch", "-q", "origin", cwd=dest, timeout=900)
            git("checkout", "-q", "-B", "main", "refs/remotes/origin/main", cwd=dest)    # on main, as a fresh clone is
            # the last run's ignored output (a 7 GB Saves backup), publish checkouts and loose ledger blobs went with
            # every reuse: reused clones measured 11-16 GB against 4.5 GB fresh (2026-11-22)
            shed(dest)
            set_identity(dest)      # a clone made before the identity rule commits as the noreply one from now on
            if rec is not None:
                rec.update({"reused_from": str(c), "reused_alternates": lines})
            return dest
        except Exception:
            if dest.exists() and not c.exists():
                os.rename(dest, c)
    return None


def foreign_kept(c: Path, borrows) -> str:
    """Why this pool clone of another repo must stay, or "" when it holds nothing that its own remote lacks and nothing
    uses it. Fails closed: what cannot be read is a reason to stay."""
    if clone_idle_s(c) < FOREIGN_IDLE_S:
        return "worked in within a day"
    if clone_in_use(c):
        return "a process works in it"
    if reasons := borrows.hold + borrows.of(c):
        return "; ".join(map(str, reasons[:2]))
    import scratch_reap as sr
    _, n, changed, err = sr.unique_commits(c)   # the reaper's one decider: each ref, stash and reflog entry, asked of GitHub
    if err:
        return f"its commits cannot be read: {err}"
    if n or changed:
        return "it holds a commit or a stash that its GitHub remote lacks, or GitHub cannot be read"
    left = [e for e in git("--no-optional-locks", "status", "--porcelain", "--ignored", "--untracked-files=all",
                           cwd=c, timeout=300).splitlines() if e.strip() and "__pycache__/" not in e]
    return "it holds %d changed, untracked or ignored path(s)" % len(left) if left else ""


def return_foreign(borrows=None) -> list[str]:
    """The hourly return sweep's last part (detached_helper.py return --all): a clone of another repo that a run made by
    hand in the pool folder. No run record names it, and pool_reuse never hands it out, so nothing returned it: a 27 GB
    HanSolo clone, landed and clean, stood 53 h, held the pool's floor margin under zero and rang disk.pool_breach
    (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-12-26). A .det clone is its run's, a warm- clone the belt's.
    -> one line per such clone; never raises."""
    out = []
    try:
        import scratch_reap as sr
        tips = sr.mirror_tips()
        if not tips:
            return ["foreign clones: could not look: no mirror to tell this repo by"]
        for c in sorted(c for r in pool_roots() if r.is_dir() for c in r.iterdir()):
            if c.is_symlink() or not (c / ".git").is_dir() or c.name.endswith(".det") or c.name.startswith(POOL_WARM):
                continue
            try:
                if not is_foreign_repo(c, tips[0]):
                    continue
                borrows = borrows or sr.Borrows()
                why = foreign_kept(c, borrows)
                if not why:
                    shutil.rmtree(c)
            except Exception as e:  # noqa: BLE001 - one unreadable clone is said and stays
                why = "could not look: %s: %s" % (type(e).__name__, e)
            out.append("foreign %s: %s" % (c.name, "kept (%s)" % why if why else "freed (idle, clean, on its remote)"))
    except Exception as e:  # noqa: BLE001 - the sweep before it stands
        out.append("foreign clones: could not look: %s: %s" % (type(e).__name__, e))
    return out


# ---------------------------------------------------------------- periodic sample

def find_borrowers() -> list[dict]:
    seen, out = set(), []
    for pat in scan_patterns():
        for d in glob.glob(pat):
            for alt in (Path(d) / ".git/objects/info/alternates", Path(d) / "objects/info/alternates"):
                if alt.is_file() and str(alt) not in seen:
                    seen.add(str(alt))
                    try:
                        targets = [t.strip() for t in alt.read_text().splitlines() if t.strip()]
                    except OSError:
                        continue
                    out.append({"repo": d, "alternates": targets, "kind": classify(targets)})
    return out


# ---------------------------------------------------------------- dedupe

# budget: danger=a repack that never returns holds rm-pool-room.service active, so no later room reading fires and its live
# budget: promise goes stale; longest=16 s (runner_b, 1.26 GB of its own packs, SteveDesktop 2026-11-26); 900 s is over 10x
DEDUPE_TIMEOUT_S = 900
# A borrower is repacked again when it grew this much since its last repack. Before 2026-12-27 each hour repacked every
# borrower and read the whole store first: 133 to 376 s an hour on Guardian to free 0.1 to 0.5 GB. Danger of a larger
# number: the copies fill the disk; at most this much for each borrower, and an hour's growth, can wait.
DEDUPE_GROWTH_MB = 500
ALT_DEPTH = 5       # git's own limit on chained alternates


def objects_dir(repo: Path) -> Path | None:
    for o in (Path(repo) / ".git" / "objects", Path(repo) / "objects"):
        if o.is_dir():
            return o
    return None


def _alternates(o: Path) -> list[Path]:
    try:
        lines = (o / "info" / "alternates").read_text().splitlines()
    except OSError:
        return []
    return [Path(t) if os.path.isabs(t) else o / t for t in (ln.strip() for ln in lines) if t and not t.startswith("#")]


def reaches_store(repo: Path) -> bool:
    """True when the repo's alternates name the store, directly or through other repos' alternates (as bench borrows
    the mirror, which borrows the store)."""
    st = os.path.realpath(store_path() / "objects")
    o = objects_dir(repo)
    level = _alternates(o) if o else []
    for _ in range(ALT_DEPTH):
        if any(os.path.realpath(t) == st for t in level):
            return True
        level = [a for t in level for a in _alternates(t)]
    return False


def dedupe_targets() -> list[Path]:
    """Every borrower the sample scan finds (the seat clones and the mirror under RM) and every pool clone. The store
    itself borrows nothing, so it is never one."""
    seen, out = set(), []
    cands = [Path(b["repo"]) for b in find_borrowers()]
    for root in pool_roots():
        if root.is_dir():
            cands += sorted(p for p in root.iterdir() if (p / ".git").is_dir())
    for p in cands:
        if os.path.realpath(p) not in seen:
            seen.add(os.path.realpath(p))
            out.append(p)
    return out


def anchor_store() -> int:
    """Give a ref (refs/keep/<sha>) to every object of the store that none of its refs or reflogs reaches: the tips that
    `git fsck` calls dangling, which reach the rest. Danger: STORE_CONFIG stops git's own pruning, but not a hand's `git
    prune` or `git repack -a -d`, and those drop an unreached object that a borrower gave up its copy of. -> the refs
    made. Raises when the store cannot be read, so the caller drops no copy."""
    st = ["--git-dir", str(store_path())]
    r = subprocess.run(["git", *st, "fsck", "--connectivity-only", "--dangling", "--no-progress"], capture_output=True,
                       text=True, timeout=DEDUPE_TIMEOUT_S)
    if r.returncode:
        raise RuntimeError("git fsck of the store exits %d: %s" % (r.returncode, (r.stderr or r.stdout).strip()[-200:]))  # cut-ok: a record line
    tips = [ln.split()[2] for ln in r.stdout.splitlines() if ln.startswith("dangling ")]
    for t in tips:
        git(*st, "update-ref", "refs/keep/" + t, t)
    return len(tips)


# git reads the packs through small windows, so a whole-store roll-up fits rm-objstore.service's MemoryMax=1G: peak RSS
# 809 MB with them, 8.5 GB without (pack-objects --all of the store, Archmagi 2026-12-13)
REPACK_STORE_GIT = ("-c", "pack.threads=2", "-c", "pack.windowMemory=256m", "-c", "core.packedGitLimit=256m",
                    "-c", "core.packedGitWindowSize=32m")

# -a -d -l: one pack of what no alternate holds; -k: an object that no ref reaches stays too (a check tree or another
# clone that borrows this one may read it, and an agent may still want it).
DROP_COPIES = ("repack", "-a", "-d", "-l", "-k", "-q")


def dedupe(repos: list | None = None) -> dict:
    """Drop from each borrower the copies of objects its alternates hold (`git repack -a -d -l -k`: -l packs only the
    objects no alternate holds). The store's own objects get their refs first (anchor_store). A clone that fetched while the store was a day behind origin kept its own copy of
    that day's objects: 1.27, 1.25 and 0.83 GB in SteveDesktop's runner, runner_b and bench (2026-11-26). The store
    never prunes (STORE_CONFIG), so a dropped copy stays readable there. A repo whose alternates do not reach the store
    is skipped. With no `repos` named, a borrower that grew by less than DEDUPE_GROWTH_MB since its last repack waits
    (`waits` in the record), and the store is not read when each one waits. -> the record, also appended to
    dedupe.jsonl."""
    t0 = time.time()
    done, skipped, failed, waits = [], [], [], []
    if repos is None:
        last = {d["repo"]: d["after_mb"] for rec in read_jsonl("dedupe.jsonl") for d in rec.get("done") or []}
        repos = []
        for repo in dedupe_targets():
            o = objects_dir(repo)       # no record: a new pool clone, whose every own byte came since it was made
            grew = sum(own_bytes(o)) / 1e6 - last.get(str(repo), 0) if o else None
            if grew is None or grew >= DEDUPE_GROWTH_MB:
                repos.append(repo)
            else:
                waits.append({"repo": str(repo), "grew_mb": round(grew, 1)})
    else:
        repos = [Path(r) for r in repos]
    try:
        anchored = anchor_store() if any(reaches_store(r) for r in repos) else 0
    except (OSError, RuntimeError, subprocess.SubprocessError) as e:
        failed, repos, anchored = [{"repo": str(store_path()), "why": f"no copy was dropped: {e}"}], [], None
    for repo in repos:
        if not reaches_store(repo):
            skipped.append({"repo": str(repo), "why": "its alternates do not reach the store"})
            continue
        o = objects_dir(repo)
        before = sum(own_bytes(o))
        try:
            r = subprocess.run(["git", *REPACK_STORE_GIT, "-C", str(repo), *DROP_COPIES], capture_output=True,
                               text=True, timeout=DEDUPE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            failed.append({"repo": str(repo), "why": f"repack ran past {DEDUPE_TIMEOUT_S} s"})
            continue
        if r.returncode:
            failed.append({"repo": str(repo), "why": f"repack exit {r.returncode}: {r.stderr.strip()[-200:]}"})  # cut-ok: a record line
            continue
        after = sum(own_bytes(o))
        done.append({"repo": str(repo), "before_mb": round(before / 1e6, 1), "after_mb": round(after / 1e6, 1)})
    rec = {"ts": now_iso(), "dedupe_s": round(time.time() - t0, 1),
           "freed_gb": round(sum(d["before_mb"] - d["after_mb"] for d in done) / 1e3, 2),
           "done": done, "waits": waits, "skipped": skipped, "failed": failed, "anchored": anchored}
    append("dedupe.jsonl", rec)
    return rec


# ---------------------------------------------------------------- share: a durable clone borrows the store

ASIDE = "pack-before-share"     # objects/<this>/: hard links of the clone's packs until the new state is proved


def _object_ids(repo: Path) -> set[bytes]:
    """Every object the repo can read, its alternates' included."""
    r = subprocess.run(["git", "-C", str(repo), "cat-file", "--batch-all-objects", "--unordered",
                        "--batch-check=%(objectname)"], capture_output=True, timeout=DEDUPE_TIMEOUT_S)
    if r.returncode:
        raise RuntimeError("git cat-file: %s" % r.stderr.decode(errors="replace").strip())
    return set(r.stdout.split())


def _put_back(o: Path) -> None:
    """Give the clone its own packs back after a share that was cut or failed. The alternates line stays: what another
    process wrote meanwhile may lean on the store, and a clone that has both loses nothing."""
    aside = o / ASIDE
    for f in sorted(aside.iterdir(), key=lambda f: f.suffix == ".idx"):     # the .idx last: git looks for a pack by it
        if not (o / "pack" / f.name).exists():
            os.link(f, o / "pack" / f.name)
    shutil.rmtree(aside)


def _share(repo: Path, o: Path, rec: dict) -> None:
    if (o / ASIDE).is_dir():
        _put_back(o)
    line = str(store_path() / "objects")
    if any(os.path.realpath(t) != os.path.realpath(line) for t in _alternates(o)):
        raise RuntimeError("it borrows from another place: %s" % ", ".join(map(str, _alternates(o))))
    refresh()
    rec["anchored"] = anchor_store()
    before = _object_ids(repo)
    rec.update(objects=len(before), before_mb=round(sum(own_bytes(o)) / 1e6, 1))
    (o / ASIDE).mkdir()
    for f in (o / "pack").glob("pack-*"):
        try:
            os.link(f, o / ASIDE / f.name)
        except FileNotFoundError:           # git took it away between the listing and the link
            pass
    try:
        (o / "info").mkdir(exist_ok=True)
        (o / "info" / "alternates").write_text(line + "\n")
        git(*REPACK_STORE_GIT, "-C", str(repo), *DROP_COPIES, timeout=DEDUPE_TIMEOUT_S)
        lost = before - _object_ids(repo)
        if lost:
            raise RuntimeError("%d objects would be lost, the first is %s" % (len(lost), min(lost).decode()))
        git("-C", str(repo), "fsck", "--connectivity-only", "--no-dangling", "--no-progress", timeout=DEDUPE_TIMEOUT_S)
    except BaseException:
        _put_back(o)
        raise
    shutil.rmtree(o / ASIDE)
    rec.update(shared=True, after_mb=round(sum(own_bytes(o)) / 1e6, 1))


def share(repo) -> dict:
    """Make a durable clone of this repo borrow the store, and drop its own copy of what the store holds. On 2026-12-26
    eleven seat and role clones on Archmagi each held the same 13 GB of history (OPS_DISK_DRAIN_XPPR_XYMP).

    Order: the store is brought level and every object of it gets a ref (anchor_store); the clone's packs are hard-linked
    aside; the clone borrows and repacks; then every object it read before must still be read, and `git fsck
    --connectivity-only` must be clean. When one is not, the packs come back. It holds git's own maintenance lock
    meanwhile. -> {"repo", "shared", "before_mb", "after_mb", ...}, with `why` when it was not shared."""
    import clone_pack
    repo = Path(repo)
    rec = {"ts": now_iso(), "repo": str(repo), "shared": False}
    t0 = time.time()
    o = repo / ".git" / "objects"
    if not o.is_dir():
        rec["why"] = "it has no .git/objects of its own"
    elif not clone_of_this_repo(repo):
        rec["why"] = "its origin is not %s" % ORIGIN_URL
    elif not clone_pack.take_lock(o):
        rec["why"] = "a git maintenance runs in it (objects/maintenance.lock); try again later"
    else:
        try:
            _share(repo, o, rec)
        except (OSError, RuntimeError, subprocess.SubprocessError) as e:
            rec["why"] = "%s: %s" % (type(e).__name__, e)
        finally:
            (o / "maintenance.lock").unlink(missing_ok=True)
    rec["seconds"] = round(time.time() - t0, 1)
    append("share.jsonl", rec)
    return rec


# ---------------------------------------------------------------- repack the store

# budget: danger=a repack that never returns holds rm-objstore.service (15 min) and its next samples, so the borrower checks
# budget: stop; longest=45 s (a whole-store roll-up of the rolled store, 941k objects, Archmagi 2026-12-13); 600 s is over 10x
REPACK_STORE_TIMEOUT_S = 600


def _store_counts(st: Path) -> dict:
    out = git("--git-dir", str(st), "count-objects", "-v", timeout=300)
    c = dict(ln.split(": ", 1) for ln in out.splitlines() if ": " in ln)
    return {"packs": int(c["packs"]), "loose": int(c["count"]), "kb": int(c["size"]) + int(c["size-pack"])}


def repack_store() -> dict:
    """Roll the store's small packs and its loose objects into geometric packs (`git repack -d --geometric=2`). Every
    object stays, reachable or not: a geometric roll-up packs every object of the packs it rolls and every loose object,
    so nothing a borrower reads goes. Each refresh and each clone's --fetch writes one pack with its delta bases appended,
    and gc.auto=0 packs nothing: 1277 packs in three days; 2357 packs and 65,501 loose objects (54 GB) rolled into 2
    packs (12 GB) on Archmagi, 2026-12-13 (RIMMANDRAKE_WIN_DISK_ROOM_ON_ARCHMAGI_FLOOR_HIT_ALL_DAY). Its own lock, never
    the store lock: git keeps a pack that a fetch writes during the roll-up, so no clone waits. -> repack_* fields."""
    st = store_path()
    with open(st.parent / (st.name + ".repack.lock"), "w") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return {"repack": "skipped: another repack holds the lock"}
        before = _store_counts(st)
        t0 = time.time()
        try:
            r = subprocess.run(["git", *REPACK_STORE_GIT, "--git-dir", str(st), "repack", "-d", "--geometric=2", "-q"],
                               capture_output=True, text=True, timeout=REPACK_STORE_TIMEOUT_S)
        except subprocess.TimeoutExpired:
            return {"repack_error": f"git repack ran past {REPACK_STORE_TIMEOUT_S} s"}
        if r.returncode:
            return {"repack_error": f"git repack exit {r.returncode}: {r.stderr.strip()[-200:]}"}  # cut-ok: a record line
        after = _store_counts(st)
    return {"repack_s": round(time.time() - t0, 1), "repack_packs_before": before["packs"],
            "repack_packs_after": after["packs"], "repack_loose_before": before["loose"],
            "repack_freed_mb": round((before["kb"] - after["kb"]) / 1024, 1)}


def classify(targets: list[str]) -> str:
    st = os.path.realpath(store_path() / "objects")
    real = [os.path.realpath(t) for t in targets]
    if st in real:
        return "store"
    for t in real:
        for s in SEATS:
            if t.startswith(str(RM / s) + "/"):
                return "seat"
    return "other"


def borrower_ok(repo: str, deep: bool) -> tuple[bool, str]:
    try:
        git("-C", repo, "cat-file", "-e", "HEAD^{tree}", timeout=60)
        if deep:
            git("-C", repo, "fsck", "--connectivity-only", "--no-progress", timeout=300)
        return True, ""
    except Exception as e:
        return False, str(e)


def sample() -> dict:
    rec = {"ts": now_iso()}
    st = store_path()
    rec["store_exists"] = (st / "HEAD").exists()
    if rec["store_exists"]:
        try:
            rec.update(refresh())
        except Exception as e:
            rec["refresh_error"] = str(e)
        try:
            rec.update(repack_store())
        except Exception as e:
            rec["repack_error"] = str(e)
        own, linked = own_bytes(st)
        rec.update({"store_own_bytes": own, "store_hardlinked_bytes": linked})
        try:
            rec["store_objects"] = store_objects()["objects"]
        except Exception as e:
            rec["store_objects_error"] = str(e)
    bs = find_borrowers()
    on_store = [b for b in bs if b["kind"] == "store"]
    rec.update({"borrowers_store": len(on_store),
                "borrowers_seat": len([b for b in bs if b["kind"] == "seat"]),
                "borrowers_other": len([b for b in bs if b["kind"] == "other"]),
                "borrowers_seat_paths": [b["repo"] for b in bs if b["kind"] == "seat"]})
    deep = random.choice(on_store)["repo"] if on_store else None
    bad = []
    t0 = time.time()
    for b in on_store:
        ok, err = borrower_ok(b["repo"], deep=(b["repo"] == deep))
        if not ok:
            bad.append(b["repo"])
            append("incidents.jsonl", {"ts": rec["ts"], "repo": b["repo"], "error": err,
                                       "alternates": b["alternates"], "deep": b["repo"] == deep})
    rec.update({"check_s": round(time.time() - t0, 2), "fsck_sampled": deep, "borrowers_broken": bad})
    vs = os.statvfs(str(RM if RM.exists() else Path.home()))
    rec["disk_free_bytes"] = vs.f_bavail * vs.f_frsize
    append("samples.jsonl", rec)
    return rec


def baseline() -> dict:
    """One real full copy of the store (`--no-local`: objects re-packed and written, as a network
    clone would, minus the network) — a LOWER bound on what a non-borrowing clone costs."""
    dest = scratch_root() / seat() / f"_objstore_baseline_{os.getpid()}"
    t0 = time.time()
    try:
        git("clone", "-q", "--no-local", "--no-checkout", str(store_path()), str(dest), timeout=3600)
        rec = {"ts": now_iso(), "full_clone_s": round(time.time() - t0, 2),
               "full_git_dir_bytes": sum(own_bytes(dest / ".git")), "method": "clone --no-local --no-checkout"}
    finally:
        shutil.rmtree(dest, ignore_errors=True)
    append("baseline.jsonl", rec)
    return rec


# ---------------------------------------------------------------- report

def gb(n) -> str:
    return f"{n / 1e9:.1f} GB"


def report() -> str:
    uses, samples = read_jsonl("uses.jsonl"), read_jsonl("samples.jsonl")
    incidents, base = read_jsonl("incidents.jsonl"), read_jsonl("baseline.jsonl")
    ok = [u for u in uses if u.get("ok")]
    failed = [u for u in uses if not u.get("ok")]
    bsec = base[-1]["full_clone_s"] if base else None
    clone_s = sorted(u.get("clone_s", 0) for u in ok)
    med = clone_s[len(clone_s) // 2] if clone_s else None
    t_saved = sum(max(bsec - u.get("clone_s", 0), 0) for u in ok) if bsec is not None else None
    d_saved = sum(max(u.get("full_clone_objects_bytes", 0) - u.get("git_dir_own_bytes", 0), 0) for u in ok)
    last = samples[-1] if samples else {}
    seats = {}
    for u in uses:
        seats[u.get("seat", "?")] = seats.get(u.get("seat", "?"), 0) + 1
    rows = [
        ("clones made (ok / failed)", f"{len(ok)} / {len(failed)}"),
        ("by seat", ", ".join(f"{k} {v}" for k, v in sorted(seats.items())) or "-"),
        ("median clone time", f"{med:.2f} s" if med is not None else "-"),
        ("full-copy baseline", f"{bsec:.0f} s (lower bound)" if bsec is not None else "UNMEASURED (run baseline)"),
        ("time saved, total", f"{t_saved / 60:.1f} min" if t_saved is not None else "UNMEASURED"),
        ("disk saved at creation, total", gb(d_saved)),
        ("corruption incidents", str(len(incidents))),
        ("samples taken", f"{len(samples)} (last {last.get('ts', '-')})"),
        ("store size (own / hard-linked)", f"{gb(last.get('store_own_bytes', 0))} / {gb(last.get('store_hardlinked_bytes', 0))}" if last else "-"),
        ("borrowers now: store / seat clone / other", f"{last.get('borrowers_store', '-')} / {last.get('borrowers_seat', '-')} / {last.get('borrowers_other', '-')}"),
        ("disk free", gb(last["disk_free_bytes"]) if last.get("disk_free_bytes") else "-"),
    ]
    if incidents:
        verdict = "BAD — a borrower lost objects; read incidents.jsonl"
    elif not ok:
        verdict = "NO DATA — nobody has used it yet"
    elif len(failed) > 0.1 * len(uses):
        verdict = "MIXED — more than 10% of clone calls failed; read uses.jsonl errors"
    else:
        verdict = "GOOD so far — no corruption, failures under 10%"
    w = max(len(r[0]) for r in rows)
    lines = [f"objstore trial ({state_dir()})", ""] + [f"  {k.ljust(w)}  {v}" for k, v in rows]
    if last.get("borrowers_seat"):
        ps = last["borrowers_seat_paths"]
        lines.append(f"  !! {len(ps)} repo(s) still borrow from a seat clone (finding #8): "
                     + ", ".join(ps[:3]) + (" ..." if len(ps) > 3 else ""))
    if failed:
        lines.append(f"  last failure: {failed[-1].get('error')}")
    lines += ["", f"  VERDICT: {verdict}"]
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    c = sub.add_parser("clone", help="make a throwaway clone under /home/mandrake/rm/scratch/<SEAT>/")
    c.add_argument("purpose", help="what it is for — recorded")
    c.add_argument("--name")
    g = c.add_mutually_exclusive_group()
    g.add_argument("--sparse", nargs="+", default=[], metavar="PATH",
                   help="dirs the task needs, added to the default cone (%s)" % ", ".join(BASE_CONE))
    g.add_argument("--checkout", action="store_true",
                   help="whole working tree (~4 GB): pool clones and repo-wide work only")
    g.add_argument("--no-checkout", action="store_true", help="no working tree (git inspection only)")
    g.add_argument("--slim", action="store_true", help="every file but media (SLIM_MEDIA): a helper run that is no mod run")
    c.add_argument("--fetch", action="store_true", help="also fetch origin (GitHub) after cloning")
    c.add_argument("--dissociate", action="store_true", help="durable clone: no alternates (hard-linked packs)")
    sh = sub.add_parser("shape", help="make an existing clone slim (no media) or full")
    sh.add_argument("path")
    k = sh.add_mutually_exclusive_group(required=True)
    k.add_argument("--slim", action="store_true")
    k.add_argument("--full", action="store_true", help="every file: writes 6 GB of media; --media brings what one job needs")
    k.add_argument("--media", nargs="+", action="extend", metavar="PATH", help="stay slim, with the media of these folders or files")
    for n in ("init", "refresh", "sample", "baseline", "report", "pool"):
        sub.add_parser(n)
    sub.add_parser("repack-store", help="roll the store's small packs and loose objects into geometric packs (sample does it hourly)")
    v = sub.add_parser("share", help="make a durable clone borrow the store and drop its copy of the history")
    v.add_argument("clones", nargs="+", metavar="CLONE")
    sub.add_parser("dedupe", help="drop from every borrower the objects the store holds (rm-pool-room.service, hourly)")
    a = ap.parse_args(argv)
    if a.cmd == "repack-store":
        rec = repack_store()
        print(json.dumps(rec))
        return 1 if rec.get("repack_error") else 0
    if a.cmd == "share":
        recs = [share(c) for c in a.clones]
        for r in recs:
            print(json.dumps(r))
        return 0 if all(r["shared"] for r in recs) else 1
    if a.cmd == "dedupe":
        rec = dedupe()
        print(json.dumps({k: v for k, v in rec.items() if k != "skipped"}))
        return 1 if rec["failed"] else 0
    if a.cmd == "clone":
        return clone(a.purpose, a.name, a.checkout, a.sparse, a.fetch, a.dissociate, a.no_checkout, a.slim)
    if a.cmd == "shape":
        try:
            print("%s: %s" % (a.path, add_media(a.path, a.media) if a.media else shape(a.path, a.slim)))
        except (subprocess.SubprocessError, RuntimeError, OSError) as e:
            print("scratch_clone shape: FAILED: %s" % e, file=sys.stderr)
            return 1
        return 0
    if a.cmd == "report":
        print(report())
        return 0
    if a.cmd == "pool":
        try:
            r = pool_reading()
        except PoolUnreadable as e:     # say so, and show the last reading made from outside the wall, with its age
            try:
                last = json.loads((state_dir() / "pool.json").read_text())
            except (OSError, ValueError):
                last = None
            print(json.dumps({"unreadable": str(e), "last_reading": last}))
            return 3
        s = scratch_stranded()
        print(json.dumps({**{k: v for k, v in r.items() if k != "clones"}, "scratch_stranded": s["stranded"]}))
        return 1 if r["breach"] or s["stranded"] else 0
    out = {"init": init, "refresh": refresh, "sample": sample, "baseline": baseline}[a.cmd]()
    print(json.dumps(out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
