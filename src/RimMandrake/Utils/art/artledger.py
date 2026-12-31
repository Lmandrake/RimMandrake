#!/usr/bin/env python3
"""artledger.py — the ONE reader/writer of the art ledger (ART_VERSION_WRANGLING_1).

Design: design/RimMandrake/art_ledger_design_2026-10-04.md. This module is the library;
`art.py` is the CLI over it. Nothing else parses the shards.

Three stores, kept apart on purpose:
  * events  — infrastructure/state/art/events/<SEAT>.jsonl, git-tracked, append-only,
              merge=union (like the rimflow ledger). Facts about art; no pixels. Older events
              may sit in write-once events/archive/<SEAT>.<NNNN>.<from>_<to>.jsonl (`art.py
              rotate`); read them only through shard_files()/read_events(), never a glob.
  * bytes   — the content-addressed art store, D:\\ClaudeWork\\rimmandrake\\artstore\\<sha[:2]>\\<sha>.png,
              outside git. Every displaced or shown picture lands here BEFORE anything
              overwrites it. Writes are copy -> fsync -> re-hash -> rename.
  * index   — infrastructure/state/art/index.json, a gitignored projection, rebuilt on read.

Identity: a VARIANT is one image, keyed by sha256 of its PNG bytes. A RESOURCE is the
texPath stem a file serves (`swanimals/Nuna/Nuna_f`) plus a facing. Roles come from the
def field the texPath sits in (`dessicatedBodyGraphicData` -> dessicated), never from the
filename — except the `m` mask suffix, which IS a filename convention of the engine.

Owner rulings 2026-10-04 that this code enforces (item notes):
  * replaced art goes to the store by fingerprint before any overwrite (install archives first);
  * the owner can simply DELETE an erroneous render: `purge` removes its bytes from the store
    and every later sheet filters it out (a `purge` event; registration skips purged shas);
  * his newer, explicit words can bring a purged picture back (2026-10-15): an `unpurge` event
    reverses the latest purge of that sha — append-only, owner words required, never usable by a
    mechanical install;
  * only an owner `keep` with plumbing/typed provenance PROTECTS; flawed-sheet, prefill and
    legacy-unresolved rulings are shown but protect nothing.
"""
from __future__ import annotations

import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[4] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import conductor_authority  # noqa: E402
import hashlib
import json
import os
import re
import shutil
import tempfile
import time
import uuid
import xml.etree.ElementTree as ET
from collections import defaultdict
from contextlib import contextmanager
from contextvars import ContextVar
from copy import deepcopy
from datetime import datetime as _datetime
from functools import cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]


def ledger_dir() -> Path:
    return Path(os.environ.get("ART_LEDGER_DIR") or REPO_ROOT / "infrastructure" / "state" / "art")


def store_dir() -> Path:
    # resolved at call time: a ledger-only reader (art guard in a clean export, no data root) never needs the store
    return Path(os.environ.get("ARTSTORE") or rm_str("artstore"))


def src_root() -> Path:
    return Path(os.environ.get("ART_SRC_ROOT") or REPO_ROOT / "src")


class NoSeat(SystemExit):
    """Raised at WRITE time when nothing names the running seat. Reads never need one."""


def seat() -> str:
    """-> the shard this process appends to: RIMFLOW_SEAT, ART_SEAT, AGENT_SEAT, then this
    session's .claude/session_roles/$CLAUDE_SESSION_ID — rimflow's order. Refuses rather
    than guesses (ART_LEDGER_SEAT_DEFAULT_1): the old silent "BENCH" fallback ignored
    AGENT_SEAT, so FOUNDRY's salvage wave-2 events landed in BENCH.jsonl, permanently."""
    for val in (os.environ.get("RIMFLOW_SEAT"), os.environ.get("ART_SEAT"),
                os.environ.get("AGENT_SEAT")):
        if val and val.strip():
            v = val.strip().upper()
            if not re.fullmatch(r"[A-Z0-9_]+", v):
                raise NoSeat(f"art ledger: seat {val!r} is not a shard name")
            return v
    sid = os.environ.get("CLAUDE_SESSION_ID")
    if sid:
        try:
            words = (REPO_ROOT / ".claude" / "session_roles" / sid).read_text(
                encoding="utf-8").replace("-", " ").split()
        except OSError:
            words = []
        for w in words:
            if w.upper() in ("BENCH", "FOUNDRY", "OWNER", "DECIDE", "BUILD", "CHECK", "REP"):
                return w.upper()
    raise NoSeat("REFUSED: art ledger cannot tell which seat is writing, and will not guess.\n"
                 "  Set RIMFLOW_SEAT=<SEAT> (or ART_SEAT / AGENT_SEAT) and re-run.")


# ───────────────────────────────────────────────────────────────── hashing ──

def sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def sha256_file(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def dhash(png_bytes: bytes, size: int = 16) -> tuple[str, int, int]:
    """16x16 difference hash over alpha-composited luminance -> (hex, w, h).
    A comparison aid for the sheet and the ✕ ban's near-duplicate REFUSAL; never authorises anything (GPT #3)."""
    from io import BytesIO
    from PIL import Image
    im = Image.open(BytesIO(png_bytes))
    w, h = im.size
    im = im.convert("RGBA")
    bg = Image.new("RGBA", im.size, (128, 128, 128, 255))
    bg.alpha_composite(im)
    g = bg.convert("L").resize((size + 1, size), Image.LANCZOS)
    px = list(g.getdata())
    bits = 0
    for y in range(size):
        row = px[y * (size + 1):(y + 1) * (size + 1)]
        for x in range(size):
            bits = (bits << 1) | (1 if row[x] > row[x + 1] else 0)
    return f"{bits:0{size * size // 4}x}", w, h


def hamming(a: str, b: str) -> int:
    return bin(int(a, 16) ^ int(b, 16)).count("1")


# ─────────────────────────────────────────────────────────────── the store ──

def store_path(sha: str) -> Path:
    return store_dir() / sha[:2] / f"{sha}.png"


def store_has(sha: str) -> bool:
    return store_path(sha).is_file()


def store_put_bytes(b: bytes, sha: str | None = None) -> str:
    """Copy bytes into the store, verified. Idempotent. Returns the sha."""
    sha = sha or sha256_bytes(b)
    dst = store_path(sha)
    if dst.is_file():
        return sha
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=dst.parent, prefix=".put-")
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(b)
            fh.flush()
            os.fsync(fh.fileno())
        if sha256_file(Path(tmp)) != sha:
            raise IOError(f"store write of {sha} re-hashed differently — refusing to record it")
        os.replace(tmp, dst)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return sha


def store_put_file(p: Path) -> str:
    return store_put_bytes(Path(p).read_bytes())


PNG_MAGIC = b"\x89PNG\r\n\x1a\n"


def read_file_checked(p) -> bytes:
    """The bytes `put_file_checked` would store, under the same refusals, WITHOUT touching the store (what
    `install --file X --dry-run` reads: a dry run writes nothing, the store included)."""
    raw = Path(p)
    root = src_root().resolve().parent        # this clone (a fixture's root under ART_SRC_ROOT)
    if raw.is_symlink():
        raise Refused(f"{p} is a symlink — put the real file")
    rp = raw.resolve()
    try:
        rp.relative_to(root)
    except ValueError:
        raise Refused(f"{p} resolves to {rp}, outside this clone ({root}) — copy it into the clone first "
                      f"(Transient/ is fine)") from None
    if not rp.is_file():
        raise Refused(f"{p} is not a file")
    b = rp.read_bytes()
    if not b.startswith(PNG_MAGIC):
        raise Refused(f"{p} is not a PNG")
    return b


def put_file_checked(p) -> str:
    """`art.py put` / `install --file`: a supported way to get bytes into the store. The file must be a regular
    file (not a symlink), resolve inside this clone, and be a PNG. Returns the sha."""
    return store_put_bytes(read_file_checked(p))


def store_get(sha: str) -> bytes:
    return store_path(sha).read_bytes()


def _live_slots_of(idx: "Index", sha: str) -> list:
    """[(mod, rel)] of the live slots that hold sha. The reverse map is cached on the Index and rebuilt when it does not
    name sha (a cached Index absorbs this process's later installs, which the map would not see)."""
    rev = getattr(idx, "_live_by_sha", None)
    if rev is None or sha not in rev:
        rev = {}
        for k, ev in idx.live.items():
            if ev.get("sha"):
                rev.setdefault(ev["sha"], []).append(k)
        idx._live_by_sha = rev
    return rev.get(sha, [])


def _heal_one(idx: "Index", sha: str, apply: bool) -> tuple[str, str | None]:
    """(status, slot path) of putting a live picture's bytes back from its Textures file."""
    if idx.is_purged(sha):
        return "purged", None
    if is_banned(idx, sha):
        return "banned", None
    root = src_root().resolve().parent
    seen = None
    for mod, rel in _live_slots_of(idx, sha):
        f = root / mod / "Textures" / rel
        seen = str(f)
        try:
            b = read_file_checked(f)
        except Refused:
            continue
        if sha256_bytes(b) != sha:
            continue
        if apply:
            store_put_bytes(b, sha)
            print(f"[artledger] store had no bytes for live {sha[:12]}; put them back from {mod}/Textures/{rel}",
                  file=_rm_sys.stderr)
            return "healed", str(f)
        return "would heal", str(f)
    return ("disk differs" if seen else "not live"), seen


def ensure_stored(sha: str, idx: "Index | None" = None) -> bool:
    """True when the store holds sha's bytes. When it does not, a live slot of the ledger names sha, and that slot's
    Textures file hashes to sha, the file's bytes go into this machine's store first. Each machine has its own store,
    and a picture installed on another machine (SteveDesktop) arrives here only as its Textures file in git: on
    2026-12-03 Archmagi's store lacked 217 such live pictures (RIMMANDRAKE_SHOW_MURRINCATCH_SWAP_SHEET_ON_ARCHMAGI). A
    purged or banned sha is never put in, and no other bytes are ever stored under the sha."""
    if store_has(sha):
        return True
    return _heal_one(idx or cached_index(), sha, True)[0] == "healed"


def heal_live_store(apply: bool = False, idx: "Index | None" = None) -> list[dict]:
    """Every live slot whose sha the store lacks: [{mod, rel, sha, status}], status one of healed / would heal /
    disk differs / purged / banned. A dry run (apply False) writes nothing."""
    idx = idx or cached_index()
    out = []
    for (mod, rel), ev in sorted(idx.live.items()):
        sha = ev.get("sha")
        if not sha or store_has(sha):
            continue
        st, _f = _heal_one(idx, sha, apply)
        out.append({"mod": mod, "rel": rel, "sha": sha, "status": st})
    return out


# ──────────────────────────────────────────────────────────────── events ──

def shard_path(s: str | None = None) -> Path:
    return ledger_dir() / "events" / f"{s or seat()}.jsonl"


def det_id(*parts) -> str:
    """Deterministic event id: a re-run or a union-merge duplicate is idempotent."""
    return hashlib.sha1(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:20]


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


# ── rotation (LOG_ROTATION, owner 2026-10-11: "we will need to rotate logs as needed") ──
# A seat's live shard events/<SEAT>.jsonl stays append-only. `rotate` MOVES a byte-exact prefix
# of it into events/archive/<SEAT>.<NNNN>.<YYYYMMDD>_<YYYYMMDD>.jsonl — written ONCE, never
# rewritten — so that concat(archives in seq order, live tail) == the old live file, byte for
# byte. Every reader therefore reads, per seat, archives (by seq) THEN the live tail, seats in the
# order the old `sorted(glob("*.jsonl"))` gave. Nothing else may glob the events dir.
ARCHIVE = "archive"
_ARCH_RE = re.compile(r"^(?P<seat>[^./]+)\.(?P<seq>\d{4})\.(?P<lo>\d{8})_(?P<hi>\d{8})\.jsonl$")
ROTATE_MIN_TAIL_LINES = 50          # union-merge context for a clone still holding the old file
ROTATE_MAX_CHUNK = 30 * 1024 * 1024  # each archive stays well under the 50 MB per-file rule


def order_shard_names(names) -> list[str]:
    """Order shard paths (relative or absolute; '/'-separated) for folding. Live `<SEAT>.jsonl`
    and `archive/<SEAT>.<seq>.<lo>_<hi>.jsonl`; anything else under events/ is an ERROR, never
    silently skipped (a skipped file is lost events)."""
    keyed = []
    for n in names:
        parts = str(n).replace("\\", "/").split("/")
        base, parent = parts[-1], (parts[-2] if len(parts) > 1 else "")
        if parent == ARCHIVE:
            m = _ARCH_RE.match(base)
            if not m:
                raise ValueError(f"{n}: not an art-ledger archive name (<SEAT>.<NNNN>.<from>_<to>.jsonl)")
            keyed.append(((m["seat"] + ".jsonl", 0, int(m["seq"])), n))
        elif base.endswith(".jsonl"):
            keyed.append(((base, 1, 0), n))
    return [n for _, n in sorted(keyed)]


def shard_files(d: Path | None = None) -> list[Path]:
    """Every event file under events/ (archives included), in fold order."""
    d = d or ledger_dir() / "events"
    if not d.is_dir():
        return []
    files = list(d.glob("*.jsonl"))
    if (d / ARCHIVE).is_dir():
        files += [p for p in (d / ARCHIVE).iterdir() if p.is_file()]
    return order_shard_names(files)


def read_events() -> list[dict]:
    out, seen = [], set()
    d = ledger_dir() / "events"
    if not d.is_dir():
        return out
    for f in shard_files(d):
        with open(f, encoding="utf-8") as fh:
            for n, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except ValueError as exc:
                    raise ValueError(f"{f}:{n}: unparseable ledger line ({exc})") from None
                if ev.get("id") in seen:
                    continue
                seen.add(ev.get("id"))
                out.append(ev)
    return out


class Writer:
    """Buffered appender that skips ids already present (idempotent backfill)."""

    def __init__(self, known_ids: set | None = None):
        self.known = known_ids if known_ids is not None else {e["id"] for e in read_events()}
        self.buf: list[dict] = []

    def add(self, ev: dict) -> bool:
        ev.setdefault("id", uuid.uuid4().hex[:20])
        if ev["id"] in self.known:
            return False
        ev.setdefault("ts", now())
        ev.setdefault("seat", seat())
        self.known.add(ev["id"])
        self.buf.append(ev)
        if len(self.buf) >= 500:
            self.flush()
        return True

    def flush(self):
        if not self.buf:
            return
        p = shard_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        body = "".join(json.dumps(ev, sort_keys=True, separators=(",", ":")) + "\n" for ev in self.buf)
        dlock = _dir_lock(os.path.dirname(p))
        try:
            with os.fdopen(_open_shard_locked(p), "w", encoding="utf-8") as fh:   # closing drops the flock
                before = os.fstat(fh.fileno()).st_size
                fh.write(body)
                fh.flush()
                st = os.fstat(fh.fileno())
            # what this append did to the shard, measured under its lock: _absorb folds our own lines into the cached
            # Index only if nothing else touched the shards since that Index was read
            _FLUSHED.append((str(p), before, len(body.encode("utf-8")), st.st_size, st.st_mtime_ns))
        finally:
            if dlock is not None:
                os.close(dlock)
        self.buf.clear()


def _dir_lock(d):
    """A SHARED flock on the shard's directory for the whole append: relentless level_books holds it EXCLUSIVE while git
    replaces the shards, so no line lands on a file mid-checkout. -> the fd, or None where the filesystem has no
    directory flock (the per-file lock still serialises writers)."""
    import fcntl
    try:
        fd = os.open(d, os.O_RDONLY)
    except OSError:
        return None
    try:
        fcntl.flock(fd, fcntl.LOCK_SH)
    except OSError:
        os.close(fd)
        return None
    return fd


def _open_shard_locked(p):
    """-> an O_APPEND fd on `p` holding its flock, on the inode now at `p`. relentless level_books takes this flock
    while it compares a reordered shard and puts HEAD's order back, and while git replaces it: an append waits instead
    of landing in between and being cut away; if the file was replaced meanwhile, this reopens the new one."""
    import fcntl
    for _ in range(5):
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        fcntl.flock(fd, fcntl.LOCK_EX)
        try:
            here = os.stat(p)
        except FileNotFoundError:
            here = None
        st = os.fstat(fd)
        if here is not None and (here.st_dev, here.st_ino) == (st.st_dev, st.st_ino):
            return fd
        os.close(fd)
    raise OSError("%s kept moving under its lock: events not written" % p)


def append(ev: dict) -> dict:
    w = Writer()
    w.add(ev)
    w.flush()
    return ev


def _day(line: bytes) -> str:
    try:
        return (json.loads(line).get("ts") or "")[:10].replace("-", "")
    except ValueError:
        return ""


def rotate_plan(seat_name: str, *, before: str | None = None, keep_bytes: int | None = None,
                d: Path | None = None) -> dict:
    """Plan moving a PREFIX of events/<seat>.jsonl into new archive files. Pure: writes nothing.
    `before`: move the longest prefix whose every event has ts < before (ISO, compared as text).
    `keep_bytes`: move the shortest prefix leaving a tail of at most keep_bytes.
    Always keeps ROTATE_MIN_TAIL_LINES lines live. The plan carries the exact bytes and proves
    concat(chunks) + tail == the original, so applying it can only ever be a pure move."""
    d = d or ledger_dir() / "events"
    live = d / f"{seat_name}.jsonl"
    raw = live.read_bytes()
    lines = raw.splitlines(keepends=True)
    if lines and not lines[-1].endswith(b"\n"):
        raise SystemExit(f"{live}: last line has no newline — a writer may be mid-append; retry")
    cap = max(0, len(lines) - ROTATE_MIN_TAIL_LINES)
    k = 0
    if before is not None:
        while k < cap:
            ln = lines[k]
            if ln.strip():
                try:
                    ts = json.loads(ln).get("ts") or ""
                except ValueError:
                    raise SystemExit(f"{live}:{k+1}: unparseable line; refusing to rotate") from None
                if not ts or ts >= before:
                    break
            k += 1
    elif keep_bytes is not None:
        tail = len(raw)
        while k < cap and tail > keep_bytes:
            tail -= len(lines[k])
            k += 1
    else:
        raise SystemExit("rotate: give --before or --keep-mb")
    seqs = [int(m["seq"]) for p in ((d / ARCHIVE).iterdir() if (d / ARCHIVE).is_dir() else [])
            if (m := _ARCH_RE.match(p.name)) and m["seat"] == seat_name]
    seq = max(seqs, default=0)
    chunks, cur, size = [], [], 0
    for ln in lines[:k]:
        if cur and size + len(ln) > ROTATE_MAX_CHUNK:
            chunks.append(cur); cur, size = [], 0
        cur.append(ln); size += len(ln)
    if cur:
        chunks.append(cur)
    archives = []
    for c in chunks:
        seq += 1
        days = sorted(x for x in (_day(ln) for ln in c if ln.strip()) if x) or ["00000000"]
        name = f"{seat_name}.{seq:04d}.{days[0]}_{days[-1]}.jsonl"
        archives.append({"name": name, "bytes": b"".join(c), "lines": len(c)})
    tail = b"".join(lines[k:])
    pure = b"".join(a["bytes"] for a in archives) + tail == raw
    return {"seat": seat_name, "live": live, "orig_sha": hashlib.sha256(raw).hexdigest(),
            "orig_bytes": len(raw), "orig_lines": len(lines), "moved_lines": k,
            "archives": archives, "tail": tail, "tail_lines": len(lines) - k, "pure_move": pure}


def rotate_apply(plan: dict) -> list[Path]:
    """Write the plan's archives (create-exclusive, fsync'd) then swap in the tail — only if the
    live file is still byte-identical to what was planned (a concurrent append refuses).
    The final check and the swap run under the flock Writer.flush takes (`_open_shard_locked`), plus
    the shared directory lock: an append either lands before the check (refused, re-plan) or waits on
    the old inode, sees it replaced and reopens the new one; it can never land on the old inode in between."""
    if not plan["pure_move"]:
        raise SystemExit("rotate: plan is not a pure move — refusing")
    if not plan["archives"]:
        return []
    live: Path = plan["live"]
    adir = live.parent / ARCHIVE
    adir.mkdir(parents=True, exist_ok=True)
    if hashlib.sha256(live.read_bytes()).hexdigest() != plan["orig_sha"]:
        raise SystemExit(f"rotate: {live} changed since the plan (a writer appended) — re-plan")
    written = []
    for a in plan["archives"]:
        p = adir / a["name"]
        with open(p, "xb") as fh:          # never overwrite an archive
            fh.write(a["bytes"]); fh.flush(); os.fsync(fh.fileno())
        written.append(p)
    tmp = live.with_suffix(".jsonl.rotating")
    with open(tmp, "wb") as fh:
        fh.write(plan["tail"]); fh.flush(); os.fsync(fh.fileno())
    dlock = _dir_lock(os.path.dirname(live))
    try:
        lock = _open_shard_locked(live)    # the writers' lock, on the inode now at `live`
        try:
            if hashlib.sha256(live.read_bytes()).hexdigest() != plan["orig_sha"]:
                tmp.unlink()
                for p in written:
                    p.unlink()
                raise SystemExit(f"rotate: {live} changed during the rotation — rolled back, re-plan")
            os.replace(tmp, live)
        finally:
            os.close(lock)                 # a waiting writer wakes on the old inode, sees it moved, reopens
    finally:
        if dlock is not None:
            os.close(dlock)
    return written + [live]


# ─────────────────────────────────────────────────────── resource naming ──

FACING_RE = re.compile(r"^(?P<stem>.+?)_(?P<facing>north|east|south|west)(?P<mask>m?)$")


def parse_texfile(rel: str) -> dict:
    """'swanimals/Nuna/Nuna_f_eastm.png' -> {res, facing, mask}. rel is under Textures/."""
    rel = rel.replace("\\", "/")
    base = rel[:-4] if rel.lower().endswith(".png") else rel
    m = FACING_RE.match(base)
    if m:
        return {"res": m["stem"], "facing": m["facing"], "mask": bool(m["mask"])}
    # Graphic_Single's mask is <path>_m (Verse.Graphic_Single.MaskSuffix; Graphic_Collection skips "_m" files too)
    if base.endswith("_m"):
        return {"res": base[:-2], "facing": "single", "mask": True}
    return {"res": base, "facing": "single", "mask": False}


# ── mod / rel spelling (ART_LEDGER_REVIEW 2026-10-15 fix B) ──
# 58 `live` events were keyed under 17 non-canonical mod spellings ('SWBestiary', 'RimMandrake/FlowWorks', an
# absolute BENCH path …): the guard could not find them, `status` printed false SHADOWED flags. History is never
# rewritten: every READER folds keys through mod_key()/rel_key() (string rules + the explicit alias file), and every
# WRITER goes through canonical_mod(), which resolves on disk and refuses anything outside this clone's src/.
MOD_ALIASES_FILE = "mod_aliases.json"
_MOD_ALIASES: dict = {"sig": None, "map": {}}
TIERS = ("RimMandrake", "RimStarWars", "RimUtinni", "Jawa")


def mod_aliases() -> dict:
    p = ledger_dir() / MOD_ALIASES_FILE
    try:
        sig = (str(p), p.stat().st_mtime_ns)
    except OSError:
        return {}
    if _MOD_ALIASES["sig"] != sig:
        _MOD_ALIASES.update(sig=sig, map=dict(json.loads(p.read_text()).get("aliases", {})))
    return _MOD_ALIASES["map"]


def mod_key(mod) -> str:
    """READ-side canonical key of a mod as written in any event: pure string rules plus the alias file.
    'SWBestiary' -> 'src/RimStarWars/SWBestiary' (alias), 'RimMandrake/FlowWorks' -> 'src/RimMandrake/FlowWorks',
    '/home/mandrake/rm/bench/src/RimMandrake/Abyss' -> 'src/RimMandrake/Abyss'."""
    m = str(mod or "").replace("\\", "/").rstrip("/")
    while m.startswith("./"):
        m = m[2:]
    if m.endswith("/Textures"):
        m = m[: -len("/Textures")]
    al = mod_aliases()
    if m in al:
        return al[m]
    if m.startswith("/"):
        i = m.rfind("/src/")
        if i >= 0:
            m = m[i + 1:]
    if m.split("/", 1)[0] in TIERS:
        m = "src/" + m
    return al.get(m, m)


def rel_key(rel) -> str:
    """READ-side canonical rel: forward slashes, no './', no leading 'Textures/'."""
    r = str(rel or "").replace("\\", "/")
    while r.startswith("./"):
        r = r[2:]
    if r.startswith("Textures/"):
        r = r[len("Textures/"):]
    return r


def canonical_mod(mod) -> str:
    """WRITE-side: any accepted spelling of a mod -> 'src/<Tier>/<Mod>' as the ledger keys it, resolved on disk.
    Accepts 'SWBestiary', 'RimStarWars/SWBestiary', 'src/RimStarWars/SWBestiary', a known alias, or an absolute
    path INSIDE this clone's src/. Refuses traversal, symlink escapes, other clones' paths and unknown mods."""
    raw = str(mod or "").strip()
    if not raw:
        raise Refused("no mod given")
    sroot = src_root().resolve()
    p = Path(raw.replace("\\", "/"))
    if p.is_absolute():
        cand = p.resolve()
    else:
        key = mod_key(raw)
        if key.startswith("src/"):
            cand = (sroot.parent / key).resolve()
        else:                                     # a bare mod name: exactly one src/<Tier>/<name> (or src/<name>)
            hits = [d for d in list(sroot.glob(f"*/{key}")) + [sroot / key] if d.is_dir()]
            if len(hits) != 1:
                raise Refused(f"mod {raw!r}: {len(hits)} folders under {sroot} match "
                              f"({', '.join(str(h) for h in hits[:4]) or 'none'}) — give src/<Tier>/<Mod>")
            cand = hits[0].resolve()
    if cand.name == "Textures":
        cand = cand.parent
    try:
        relp = cand.relative_to(sroot)
    except ValueError:
        raise Refused(f"mod {raw!r} resolves to {cand}, outside this clone's {sroot}") from None
    if not relp.parts or (cand.exists() and not cand.is_dir()):
        raise Refused(f"mod {raw!r} is not a mod folder under {sroot}")
    # an existing MOD folder only: it ships Textures/ or has About/About.xml. A typo'd 'src/RimMandrake/FlowWork', a
    # bare tier 'RimStarWars' or a subfolder 'src/X/Mod/Defs' used to pass and get a new <it>/Textures/ tree that no
    # deploy reads — art and its owner keep recorded at a dead slot (review 2026-10-24)
    if not ((cand / "Textures").is_dir() or (cand / "About" / "About.xml").is_file()):
        raise Refused(f"mod {raw!r} resolves to {cand}, which is not a mod folder (no Textures/ and no "
                      f"About/About.xml) — give an existing src/<Tier>/<Mod>")
    return f"{sroot.name}/{relp.as_posix()}"


IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".tga", ".psd", ".dds", ".bmp")


def canonical_rel(rel) -> str:
    """WRITE-side rel: accepts 'a/b.png' or 'Textures/a/b.png'; refuses absolute paths and '..', and a name with
    no image extension (a rel without `.png` wrote 44 extension-less twins beside the PNGs, 2026-10-18)."""
    r = rel_key(rel)
    if r and not r.lower().endswith(IMAGE_EXTS):
        raise Refused(f"rel {rel!r} has no image extension ({'/'.join(IMAGE_EXTS)}) — install the file as its .png")
    if not r or r.startswith("/") or "/Textures/" in "/" + r or ".." in r.split("/"):
        raise Refused(f"rel must be the path UNDER Textures/, got {rel}")
    return r


def split_texture_path(path: str) -> tuple[str, str] | None:
    """'src/RimStarWars/SWBestiary/Textures/x/y.png' -> ('src/RimStarWars/SWBestiary', 'x/y.png')."""
    p = path.replace("\\", "/")
    i = p.find("/Textures/")
    if i < 0:
        return None
    return p[:i], p[i + len("/Textures/"):]


# ────────────────────────────────────────────────── slots from our defs ──

GRAPHIC_ROLE = {
    "bodyGraphicData": "body", "femaleGraphicData": "body",
    "dessicatedBodyGraphicData": "dessicated", "rottingGraphicData": "dessicated",
    "swimmingGraphicData": "swimming", "graphicData": "body",
    "leaflessGraphicData": "plant_leafless", "immatureGraphicData": "plant_immature",
    "wornGraphicPath": "apparel_worn",
}

_GRAPHIC_REPLACE = re.compile(r"""Defs/ThingDef\[defName\s*=\s*(['"])[^'"]+\1\]/graphicData/(texPath|graphicClass)""")


def _apply_graphic_replaces(defs: ET.Element, patch: ET.Element) -> None:
    for op in patch.findall("Operation"):
        guard = None
        if op.get("Class") == "PatchOperationConditional":
            guard = op.findtext("xpath", "").strip().removeprefix("/")
            op = op.find("match")
        if op is None or op.get("Class") != "PatchOperationReplace":
            continue
        xpath = op.findtext("xpath", "").strip().removeprefix("/")
        match = _GRAPHIC_REPLACE.fullmatch(xpath)
        value = op.find("value")
        if match is None or value is None:
            continue
        if guard is not None and guard != "Defs":
            try:
                if not guard.startswith("Defs/") or defs.find("." + guard[4:]) is None:
                    continue
            except (SyntaxError, TypeError):  # malformed guard or outside ElementTree's XPath subset
                continue
        for graphic in defs.findall("." + xpath[4:].rsplit("/", 1)[0]):
            for i in reversed(range(len(graphic))):
                if graphic[i].tag == match[2]:
                    graphic[i:i + 1] = deepcopy(list(value))


def scan_def_slots(root: Path | None = None) -> dict:
    """texPath -> list of {subject, role, field, file}, after local graphicData field replacements."""
    root = root or src_root()
    # Share the def elements with their source trees so slots retain file provenance.
    defs, files, patches = ET.Element("Defs"), [], {}
    for f in root.rglob("*.xml"):
        if "Defs" not in f.parts and "Patches" not in f.parts:
            continue
        try:
            xml = ET.parse(f).getroot()
        except (ET.ParseError, OSError):
            continue
        files.append((f, xml))
        if "Patches" in f.parts:
            patches[f] = xml
        elif xml.tag == "Defs":
            defs.extend(xml)
    for f in sorted(patches):
        _apply_graphic_replaces(defs, patches[f])

    out = defaultdict(list)
    for f, xml in files:
        for d in xml.iter():
            dn = d.find("defName")
            if dn is None or not (dn.text or "").strip():
                continue
            name = dn.text.strip()
            for parent in d.iter():
                for ch in list(parent):
                    tag = ch.tag if isinstance(ch.tag, str) else ""
                    if tag in GRAPHIC_ROLE:
                        tp = ch.find("texPath") if tag != "wornGraphicPath" else ch
                        if tp is not None and (tp.text or "").strip():
                            role = GRAPHIC_ROLE[tag]
                            sub = name + ("#f" if tag == "femaleGraphicData" else "")
                            out[tp.text.strip()].append({"subject": sub, "role": role,
                                                         "field": tag, "file": str(f.relative_to(root))})
                    elif tag == "alternateGraphics":
                        # PawnKindDef alternateGraphics/li: drawn at alternateGraphicChance (engine default 0.5).
                        # Without this role the Gizka frog (GizkaW, 80% of spawns) had "(none in our defs)" slots
                        # and no ruling could bind to it (ALT_GRAPHICS_FIX_SIX_SECOND_FACES).
                        for li in ch.findall("li"):
                            t = (li.findtext("texPath") or "").strip()
                            if t:
                                out[t].append({"subject": name, "role": "alternate",
                                               "field": "alternateGraphics", "file": str(f.relative_to(root))})
                    elif tag in ("flyingAnimationFramePathPrefix", "flyingAnimationFramePathPrefixFemale"):
                        if (ch.text or "").strip():
                            out[ch.text.strip()].append({"subject": name, "role": "flying",
                                                         "field": tag, "file": str(f.relative_to(root))})
    return dict(out)


def role_of(res: str, mask: bool, slots: dict) -> str:
    if mask:
        return "mask"
    for s in slots.get(res, []):
        if s["role"] != "body":
            return s["role"]
    if slots.get(res):
        return "body"
    low = res.lower()
    if "dessicated" in low or "desiccated" in low or low.endswith("_corpse"):
        return "dessicated"
    return "body"


# ─────────────────────────────────────────────────────────── projection ──

TRUST_PROTECTS = {"ruled"}
KEEP_VERBS = {"keep", "approve", "right", "ok", "current", "yes", "better", "good", "works"}
REDO_VERBS = {"redo", "redraw", "regen", "revise", "improve", "rerender", "resize"}
REJECT_VERBS = {"cut", "reject", "drop", "no", "mud"}


def normalise_verdict(raw: str) -> str:
    r = (raw or "").strip().lower()
    if r in KEEP_VERBS:
        return "keep"
    if r in REDO_VERBS:
        return "redo"
    if r == "replace":
        return "replace-donor"      # NOT reject: means "replace the donor with our own"
    if r in REJECT_VERBS:
        return "reject"
    if r in ("hold", "defer", "pending"):
        return "hold"
    if r.startswith("col:"):
        return "keep"
    if r == "purge":
        return "purge"
    return r or ""


FOLD_SKEW_S = 3600      # the seats' clocks may disagree by this much; `follows` beats ts only inside it


def _older_by_more_than_skew(ev, cur) -> bool:
    """Is `ev` plainly older than `cur`? Then a matching `prev` is a re-install of an old picture
    (A->B long ago, B->A now), not a chain: FOUNDRY's 10-23 bbaf->3a06 undid BENCH's 10-31
    3a06->bbaf in the fold, which the pre-push guard then refused. Unreadable ts: not older."""
    try:
        gap = _datetime.fromisoformat(cur["ts"]) - _datetime.fromisoformat(ev["ts"])
    except (KeyError, TypeError, ValueError):
        return False
    return gap.total_seconds() > FOLD_SKEW_S


class Index:
    """Folded view of every shard. Cheap enough to rebuild on each CLI call."""

    def __init__(self, events: list[dict] | None = None):
        self.events = read_events() if events is None else events
        self.variants = defaultdict(list)      # sha -> [variant events]
        self.by_res = defaultdict(set)         # res -> {sha}
        self.rulings = []                      # ruling events
        self.rulings_by_sha = defaultdict(list)
        self.live = {}                         # (mod, rel) -> live event (latest by causal prev)
        self._retired = {}                     # (mod, rel) -> the retire that emptied it (ordering tombstone)
        self.purged = {}                       # sha -> purge event, while a purge is its latest purge/unpurge
        self.unpurged = {}                     # sha -> unpurge event, while an unpurge is its latest (owner words)
        self.purge_history = defaultdict(list) # sha -> every purge/unpurge event, fold order (history kept whole)
        self.rejected = defaultdict(list)      # sha -> [rejected events: bytes an owner redo/reject named]
        self.snapshots = []
        self.bindings = defaultdict(list)      # sha -> [binding events: a job's target_def tied a render to a subject]
        self.bindings_by_subject = defaultdict(list)
        self.provenance_fixes = {}             # ruling id -> the latest provenance_fix correcting its authority fields
        self.bans = {}                         # sha -> its active ban event (his ✕ = delete forever + ban, 19:54 card)
        self.lifted = {}                       # ban id -> the unban (his typed words) that lifted it
        self._ban_ints = None                  # cached [(ban, ph int, mirror int)] for near-duplicate matching
        self._ban_memo = {}                    # sha -> is_banned answer, cleared with _ban_ints
        self._ban_all = defaultdict(dict)      # sha -> {ban id: ban event} not lifted (bans = newest of these)
        for ev in self.events:
            self._take(ev)

    def add(self, ev: dict):
        """Fold one more event in (an install's own appends, without re-reading the shards)."""
        self.events.append(ev)
        self._take(ev)

    def _take(self, ev: dict):
        t = ev.get("type")
        if t == "variant":
            self.variants[ev["sha"]].append(ev)
            if ev.get("res"):
                self.by_res[ev["res"]].add(ev["sha"])
        elif t == "ruling":
            self.rulings.append(ev)
            tgt = ev.get("target") or {}
            for s in tgt.get("shas", []) + ([tgt["sha"]] if tgt.get("sha") else []):
                self.rulings_by_sha[s].append(ev)
        elif t == "live":
            self._fold_live(ev)
        elif t in ("purge", "unpurge"):
            self._fold_purge(ev)
        elif t == "rejected":
            self.rejected[ev["sha"]].append(ev)
        elif t == "snapshot":
            self.snapshots.append(ev)
        elif t == "binding":
            self.bindings[ev["sha"]].append(ev)
            self.bindings_by_subject[ev["subject"]].append(ev)
        elif t == "ban":
            # shards fold seat after seat, not in time order: every unlifted ban of a sha is held, so an unban lifts
            # only the ban it names and a newer ✕ folded before an older lifted one stays in force
            if ev.get("id") not in self.lifted:
                self._ban_all[ev["sha"]][ev.get("id")] = ev
                self._ban_settle(ev["sha"])
        elif t == "unban":
            self.lifted[ev.get("follows")] = ev
            if ev.get("sha") in self._ban_all:
                self._ban_all[ev["sha"]].pop(ev.get("follows"), None)
                self._ban_settle(ev["sha"])
        elif t == "provenance_fix":
            cur = self.provenance_fixes.get(ev.get("corrects"))
            if cur is None or ev.get("ts", "") >= cur.get("ts", ""):
                self.provenance_fixes[ev.get("corrects")] = ev

    def authority(self, ruling: dict) -> dict:
        """A ruling's (or purge/unpurge/ban's) owner-authority fields (said / by_card / per_ruling) as corrected by the latest
        provenance_fix naming it. Past events are never edited; the correction is an appended event. It changes
        WHICH field records his authority, never whether the keep protects (verdict, by, trust stay)."""
        out = {k: ruling.get(k) for k in AUTHORITY_FIELDS if ruling.get(k)}
        fx = self.provenance_fixes.get(ruling.get("id"))
        if fx:
            out = {k: fx.get(k) for k in AUTHORITY_FIELDS if fx.get(k)}
        return out

    def _fold_live(self, ev):
        key = (mod_key(ev["mod"]), rel_key(ev["rel"]))      # history keeps its spelling; the fold does not
        # a retired slot keeps its retire as a tombstone: shards fold one seat after another, so an older install
        # read from a later shard must not resurrect a slot a newer retire emptied (BENCH retired Brightbell_p3a,
        # FOUNDRY's 01:00 install of it folded afterwards and read it live again, 2026-10-10)
        cur = self.live.get(key) or self._retired.get(key)
        follows = (cur is not None and cur.get("sha") is not None and ev.get("prev") == cur.get("sha")
                   and not _older_by_more_than_skew(ev, cur))
        if cur is None or follows or ev.get("ts", "") >= cur.get("ts", ""):
            if ev.get("sha") is None:           # retire: the file was archived and removed
                self.live.pop(key, None)
                self._retired[key] = ev
            else:
                self.live[key] = ev
                self._retired.pop(key, None)

    def _fold_purge(self, ev):
        """The latest of purge/unpurge is the state. Shards fold one seat after another, so 'latest' is causal first
        (an event whose `follows` names the current one comes after it; one the current names came before it), then
        by ts; a tie goes to the purge (fail safe: a picture stays deleted unless his later words clearly win)."""
        sha = ev["sha"]
        self.purge_history[sha].append(ev)
        cur = self.purged.get(sha) or self.unpurged.get(sha)
        if cur is not None:
            if cur.get("follows") == ev.get("id"):
                return                          # an older event folded late: the current one already follows it
            ts, cts = ev.get("ts", ""), cur.get("ts", "")
            if not (ev.get("follows") == cur.get("id") or ts > cts or (ts == cts and ev["type"] == "purge")):
                return
        if ev["type"] == "purge":
            self.purged[sha] = ev
            self.unpurged.pop(sha, None)
        else:
            self.unpurged[sha] = ev
            self.purged.pop(sha, None)

    def was_purged(self, sha: str) -> bool:
        """Ever purged, including a purge his later words reversed: a mechanical install may not bring it back."""
        return any(e.get("type") == "purge" for e in self.purge_history.get(sha, ()))

    def _ban_settle(self, sha: str):
        live = self._ban_all.get(sha) or {}
        if live:
            self.bans[sha] = max(live.values(), key=lambda b: ((b.get("mark") or {}).get("at") or "", b.get("ts") or ""))
        else:
            self.bans.pop(sha, None)
        self._ban_ints, self._ban_memo = None, {}

    def protected(self, sha: str) -> list[dict]:
        """Owner keeps with real provenance that name this sha and are not released."""
        keeps = [r for r in self.rulings_by_sha.get(sha, [])
                 if r.get("verdict") == "keep" and r.get("by") == "owner"
                 and r.get("trust") in TRUST_PROTECTS]
        if not keeps:      # nearly every picture: do not read all rulings for it (a sheet asks for every stored picture)
            return []
        # a release is per PICTURE: purging one facing of a kept column must not unprotect its siblings (it did:
        # 20 kept pictures, 7 of them live, lost their keep that way before 2026-10-09)
        released = {r.get("releases") for r in self.rulings if r.get("releases")
                    and (r.get("target") or {}).get("sha") in (None, sha)}
        return [k for k in keeps if k["id"] not in released]

    def kinds(self, sha: str) -> set:
        """What the ledger knows these bytes as. gametex.py records every picture of the game folder as `donor`, our own
        deployed mods included: a copy that only our packages ship is ours, and is no `donor` here."""
        return {v.get("kind") for v in self.variants.get(sha, ())
                if not (v.get("kind") == "donor" and (v.get("donor_pkg") or "").lower().startswith("mandrake."))}

    def is_purged(self, sha: str) -> bool:
        return sha in self.purged

    def subject_rulings(self, keys: set[str]) -> list[dict]:
        """Rulings on these subjects, following renames: an alias and its canonical key share history."""
        keys = {canonical_subject(k) for k in keys}
        return [r for r in self.rulings if canonical_subject(r.get("subject_key") or "") in keys]

    def rejection(self, sha: str) -> list[dict]:
        """The owner redo/reject verdicts that named these very bytes, unless he has since kept them."""
        if self.protected(sha):
            return []
        return self.rejected.get(sha, [])

    def kept_but_purged(self) -> list[dict]:
        """Pictures whose bytes the owner purged while an owner keep on them is still active: the projection claims a
        protection that cannot be installed. REPORTED (art.py kept-purged), never auto-released or deleted."""
        out = []
        for sha, pev in sorted(self.purged.items()):
            keeps = self.protected(sha)
            if keeps:
                out.append({"sha": sha, "purge": pev, "keeps": keeps, "bytes_in_store": store_has(sha),
                            "live_at": self.live_anywhere(sha)})
        return out

    def live_anywhere(self, sha: str) -> list[str]:
        return [f"{m}/Textures/{r}" for (m, r), ev in self.live.items() if ev.get("sha") == sha]


_IDX: dict = {"sig": None, "idx": None}
_FLUSHED: list = []    # (shard, size before, bytes written, size after, mtime after) per Writer.flush since the last _absorb


def _shard_sig() -> tuple:
    d = ledger_dir() / "events"
    if not d.is_dir():
        return (str(d),)
    return (str(d),) + tuple((str(f), f.stat().st_size, f.stat().st_mtime_ns) for f in shard_files(d))


def cached_index() -> "Index":
    """An Index reused across installs in one process (a port script installs hundreds of
    files); rebuilt whenever a shard changed under it (another writer, another ledger dir)."""
    s = _shard_sig()
    if _IDX["sig"] != s or _IDX["idx"] is None:
        _FLUSHED.clear()          # flushes before this read are in the new signature already
        _IDX.update(sig=s, idx=Index())
    return _IDX["idx"]


def _absorb(evs: list[dict]):
    """Fold this process's own appends into the cached Index and re-sign it — only when the shards now read exactly
    as the cached signature plus this process's own flushes. Anything else (another process appended between
    cached_index() and our flush, a rotation, a level_books rewrite) drops the cache, so the next cached_index()
    rebuilds from disk instead of signing over lines it never read."""
    flushed, _FLUSHED[:] = list(_FLUSHED), []
    if _IDX["idx"] is None:
        return
    sig = _IDX["sig"]
    expect = {e[0]: list(e[1:]) for e in (sig or ())[1:]}
    ok = sig is not None
    for path, before, n, after, mtime in flushed:
        if not ok:
            break
        size = expect.get(path, [0, None])[0]
        ok = size == before and after == before + n
        expect[path] = [after, mtime]
    # every flushed byte must be one of `evs` (a bare append() elsewhere in the process wrote lines the Index lacks)
    ok = ok and sum(f[2] for f in flushed) == sum(
        len((json.dumps(ev, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")) for ev in evs)
    now_sig = _shard_sig()
    if ok and now_sig[0] == sig[0]:
        ok = {e[0]: list(e[1:]) for e in now_sig[1:]} == expect
    else:
        ok = False
    if not ok:
        _IDX.update(sig=None, idx=None)
        return
    for ev in evs:
        _IDX["idx"].add(ev)
    _IDX["sig"] = now_sig


def subject_key(raw: str) -> str:
    """Normalise a sheet row key to a creature key: 'A_Nuna'/'RSW_Nuna'/'nuna_f' -> 'nuna'."""
    k = raw.strip()
    k = re.sub(r"^(A_|RSW_|RM_|RUT_|BMT_|AA_|ZB_)", "", k, flags=re.I)
    k = re.sub(r"(_[fm]|_v\d+|#.*)$", "", k, flags=re.I)
    return k.lower()


# A def rename or a new def for the same creature gets a new subject key ('ikee' -> 'contagionikee'). The
# alias file maps the new key to the creature's canonical one, so its rulings and rejections follow it.
ALIASES_FILE = "subject_aliases.json"
_ALIASES = None
_SUBJECT_RESOLVER = ContextVar("subject_resolver", default=None)


def subject_aliases() -> dict:
    global _ALIASES
    p = ledger_dir() / ALIASES_FILE
    try:
        st = p.stat()
    except OSError:
        return {}
    sig = (p, st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns)
    cached = _ALIASES
    if cached is None or cached[0] != sig:
        raw = json.loads(p.read_text()).get("aliases", {})
        _ALIASES = cached = (sig, {k.lower(): v.lower() for k, v in raw.items()})
    return cached[1]


def _follow_subject_aliases(k: str, aliases: dict) -> str:
    seen = set()
    while k in aliases and k not in seen:
        seen.add(k)
        k = aliases[k]
    return k


@contextmanager
def memoize_subject_aliases():
    """Resolve each key once against the alias map read at the first lookup in this scan."""
    aliases = None

    @cache
    def resolve(key: str) -> str:
        nonlocal aliases
        if aliases is None:
            aliases = subject_aliases()
        return _follow_subject_aliases(key, aliases)

    token = _SUBJECT_RESOLVER.set(resolve)
    try:
        yield
    finally:
        _SUBJECT_RESOLVER.reset(token)


def canonical_subject(key: str) -> str:
    k = (key or "").lower()
    resolve = _SUBJECT_RESOLVER.get()
    if resolve is not None:
        return resolve(k)
    return _follow_subject_aliases(k, subject_aliases())


def subject_of_rel(rel: str) -> str:
    """The creature a Textures path belongs to, by its folder: '.../RM_Ikee/RM_Ikee_east.png' -> 'ikee'."""
    parent = Path(rel).parent.name or Path(rel).stem
    return canonical_subject(subject_key(parent))


def rejection_refusal(idx: "Index", rel: str, sha: str) -> str | None:
    """Why a MECHANICAL install of `sha` at `rel` would bring back a picture he rejected, else None.
    reject: never, anywhere. redo: only as the same creature's current picture being moved — a redo'd
    picture that is live nowhere is being resurrected, and one copied to another creature is spreading."""
    rej = idx.rejection(sha)
    if not rej:
        return None
    r = rej[-1]
    said = f" (he said: {r.get('said')!r})" if r.get("said") else ""
    if any(normalise_verdict(x.get("verdict")) == "reject" for x in rej):
        return f"{sha[:12]} was REJECTED by the owner on {Path(r.get('via') or '').name}{said}"
    subjects = {canonical_subject(x.get("subject_key") or "") for x in rej}
    if not idx.live_anywhere(sha):
        return (f"{sha[:12]} is a picture the owner sent back for redo on {Path(r.get('via') or '').name}{said}, "
                f"and it is live nowhere — installing it resurrects it")
    tgt = subject_of_rel(rel)
    if tgt not in subjects:
        return (f"{sha[:12]} was sent back for redo as {'/'.join(sorted(subjects))}{said}; copying it onto "
                f"{tgt} spreads a rejected picture (if {tgt} is a rename, add it to {ALIASES_FILE})")
    return None


# ─────────────────────────────────────────────────────────── installing ──

class Refused(Exception):
    pass


MECHANICAL_REASONS = ("artpipe-collect", "script:")   # a --reason must start with one of these


def is_mechanical_reason(reason: str | None) -> bool:
    if not reason:
        return False
    for p in MECHANICAL_REASONS:
        if reason == p and not p.endswith(":"):
            return True
        if p.endswith(":") and reason.startswith(p) and len(reason) > len(p):
            return True
    return False


def script_writer(reason: str | None) -> Path | None:
    """The repo file a `script:<path> [note]` reason names, when it exists inside this clone; else None."""
    if not reason or not reason.startswith("script:"):
        return None
    tok = reason[len("script:"):].strip().split()
    if not tok:
        return None
    root = REPO_ROOT.resolve()
    p = (root / tok[0]).resolve()
    try:
        p.relative_to(root)
    except ValueError:
        return None
    return p if p.is_file() else None


def mechanical_refusal(reason: str | None) -> str | None:
    """None when `reason` is a VERIFIABLE mechanical tag (2026-10-15 review fix C): `artpipe-collect`, or
    `script:<repo path> [note]` whose path is a file in this clone. Free text after `script:` ('decision taken by
    question card …', 'retire-duplicate') hid owner authority inside a mechanical tag, where protection does not
    apply — owner authority goes through --ruling / --owner-said instead."""
    if not is_mechanical_reason(reason):
        return (f"reason {reason!r} is not a mechanical tag (allowed: artpipe-collect | script:<repo path of the "
                f"writer>); an owner decision goes through --ruling <keep id> or --owner-said")
    if reason.startswith("script:") and script_writer(reason) is None:
        return (f"reason {reason!r} does not name a writer file in this clone (script:<repo-relative path> [note]); "
                f"an owner decision goes through --ruling <keep id> or --owner-said")
    return None


PLACEHOLDER_RULE = ('owner, 2026-10-07 22:33 PDT: "make sure that at no time can geometric placeholder art ever '
                    'remain a viable Variant or selection, ok?"')


# Layers of a painted head (Living Faces), never seen alone: the round lens and glow of a lamp that is an eye, and the pale oval
# of the teeth behind the lips. They are plain shapes because the thing is one, as a mask is flat because it is a mask.
PLAIN_BY_DESIGN = re.compile(r"RM_Faces/(Lamp/|(.+/)?teeth_)")


def placeholder_refusal(rel: str, data: bytes) -> str:
    """'' when `data` may be installed at `rel`; else why not. A geometric placeholder (placeholder_detect) is never
    installed by ANY authorisation — not his keep, not his words, not a mechanical tag. Masks, UI chrome and
    layers of a painted head (PLAIN_BY_DESIGN) are flat by design and are not judged."""
    r = rel.replace("\\", "/")
    if r.startswith("UI/") or PLAIN_BY_DESIGN.match(r) or parse_texfile(r).get("mask"):
        return ""
    try:
        import placeholder_detect as PD
        why = PD.placeholder_reason(data)
    except Exception:                                  # noqa: BLE001  not a readable image: not this gate's call
        return ""
    return f"{rel}: {why} — a placeholder is never installed ({PLACEHOLDER_RULE})" if why else ""


def case_twin_refusal(target: Path, stop: Path) -> str | None:
    """A path component of `target` (below `stop`) whose folder already holds a DIFFERENT entry with the
    same name ignoring case. Windows and the Mac are case-insensitive: git there cannot hold both, so a
    case-twin breaks every non-Linux clone (PaleTree_B beside the kept PaleTree_b, re-added by
    bulk_accept_renders.py 2026-10-19 after its retirement). Refused here, the lowest writer, so no caller can."""
    try:
        parts = target.relative_to(stop).parts
    except ValueError:
        return None
    cur = stop
    for name in parts:
        if cur.is_dir():
            low = name.casefold()
            for e in os.listdir(cur):
                if e != name and e.casefold() == low:
                    return (f"CASE-TWIN REFUSED: {cur / name} would sit beside existing {cur / e} — the same path "
                            f"on Windows and macOS, so git cannot hold both there. Install into the existing "
                            f"spelling ({e}) or retire it first; never write both.")
        cur = cur / name
    return None


def slim_slot_refusal(target: Path) -> str | None:
    """`target` is absent on disk but git tracks it: possible media omission in a slim helper clone.
    `install` separately recognizes an exact, explicit mechanical retirement. Unknown absence reads
    the slot as empty, records `old: null`, skips the owner-keep guard on the picture it displaces, and the push guard
    refuses the broken chain only at ./publish (BACTA_TANK_ART_1, 2026-12-05). None when the file exists, when git does
    not track it (a new texture), or when the folder is in no git work tree (nothing to compare with)."""
    if target.exists():
        return None
    here = next((p for p in target.parents if p.is_dir()), None)
    if here is None:
        return None
    import subprocess
    r = subprocess.run(["git", "-C", str(here), "ls-files", "--error-unmatch", "--", str(target)],
                       capture_output=True, text=True, timeout=600)   # hang guard; a real ls-files takes well under 1 s
    if r.returncode != 0:
        return None
    return (f"{target} is tracked by git but absent on disk: this clone is slim (no media), so the picture this "
            f"install would displace cannot be read. Run `python3 src/RimMandrake/Utils/scratch_clone.py shape . "
            f"--full` in the clone, then install again.")


AUTHORITY_FIELDS = ("said", "by_card", "per_ruling")
CORRECTABLE_TYPES = ("ruling", "purge", "unpurge", "ban")    # owner acts whose authority fields a provenance_fix restates


def card_text_in_said(said: str | None) -> bool:
    """`said` holds a question-card pick (our "question → option" text), not his typed words."""
    s = (said or "").strip()
    return "→" in s or bool(_CARD_TEXT_RE.search(s))


# The forms agents filed card picks under `said` in (measured over the art ledger, 2026-11-05): the card arrow, its
# ASCII spelling, a "question card"/"by card" mention anywhere ("decision taken by question card 2026-10-08 ..."),
# and a parenthesised "(card <date>" tag. His typed words carry none of these (PURGE_CARDS_FIX_WRONG_POCKET).
_CARD_TEXT_RE = re.compile(r"\s->\s|\bquestion[ -]card\b|\bby[ -]card\b|\(card\s+\d{4}-\d\d-\d\d", re.I)


def card_said_events(idx=None) -> list:
    """Owner rulings/purges/unpurges/bans whose EFFECTIVE `said` (after provenance fixes) is card text: a marker
    (card_text_in_said) or, with no marker at all, the bare option label of a recorded card pick (card_option_labels)."""
    idx = idx or Index()
    labels = card_option_labels()
    return [e for e in idx.events if e.get("type") in CORRECTABLE_TYPES and e.get("by") == "owner"
            and (card_text_in_said(s := idx.authority(e).get("said")) or _norm_said(s) in labels)]


# The tags agents filed review-sheet picks under `said` with (measured over the art ledger 2026-11-26, 750 owner
# events; SHEETSAID_DECIDE_769_TAGS_HE_NEVER_TYPED): ingest's old purge fallback "reject+purge on sheet <stem>", and
# hand-filed summaries ("… (sheet decisions)", "✕ on the facings needs-eyes sheet …", "Gorg sheet row <date>: …",
# "<stem> row <Def>: drop"). His sheet pick is recorded in the sheet's .decisions.json (tracked), so the field that
# carries it is `per_ruling` = that file's repo path, cited by reference; his own typed row note stays in `said`.
_SHEET_TAG_RE = re.compile(r"^reject\+purge on sheet\b|\bsheet decisions\b|^✕ on the .*\bsheet\b"
                           r"|^facings needs-eyes sheet\b|^\w+ sheet row \d{4}-\d\d-\d\d\b|^\(row dropped from sheet\b"
                           r"|^\S+_sheet_\d{4}-\d\d-\d\d row \S+:", re.I)
_DECISIONS_PATH_RE = re.compile(r"(Transient/\S+?\.decisions\.json)")
_SHEET_STEM_RE = re.compile(r"\b(\w+_sheet_\d{4}-\d\d-\d\d)\b")


def sheet_tag_in_said(said: str | None) -> bool:
    """`said` holds our tag for a review-sheet pick, not his typed words (card text is card_text_in_said's)."""
    s = (said or "").strip()
    return bool(s) and not card_text_in_said(s) and bool(_SHEET_TAG_RE.search(s))


def sheet_said_events(idx=None) -> list:
    """Owner rulings/purges/unpurges/bans whose EFFECTIVE `said` (after provenance fixes) is a sheet-pick tag."""
    idx = idx or Index()
    return [e for e in idx.events if e.get("type") in CORRECTABLE_TYPES and e.get("by") == "owner"
            and sheet_tag_in_said(idx.authority(e).get("said"))]


def sheet_decisions_ref(ev: dict, root: Path | None = None) -> str | None:
    """The repo path (from `Transient/`) of the .decisions.json that records the sheet pick behind `ev`: named in its
    `via`, else the sheet stem its `said` names, found under Transient/ (a snapshot copy loses to the live file).
    None when neither names a file that exists: the caller must not guess."""
    root = root or REPO_ROOT
    for text in (ev.get("via") or "", ev.get("said") or ""):
        m = _DECISIONS_PATH_RE.search(text)
        if m and (root / m.group(1)).is_file():
            return m.group(1)
    m = _SHEET_STEM_RE.search(ev.get("said") or "")
    if m:
        hits = sorted((root / "Transient").rglob(m.group(1) + ".decisions.json"),
                      key=lambda p: ("art_sheet_design" in str(p), len(str(p))))
        if hits:
            return hits[0].relative_to(root).as_posix()
    return None


def _norm_said(s: str | None) -> str:
    return " ".join((s or "").split()).strip("'\"").casefold()


CARD_LABEL_MIN = 12      # a shorter option ("Yes", "Delete", "Accept all") is too generic to tell from his own words


def card_option_labels(dirs=None) -> dict:
    """{normalised option label: the card text it came from} for every card pick recorded with its question
    (`… → <option>`) in the art ledger (`by_card`) and the rimflow ledger (`byCard`/`by_card`). An agent who filed
    the pick under `said` often kept only the option ("Release the keep, purge F", "Peaks lit toward the sun"):
    no marker, so card_text_in_said cannot see it (CARD_PARAPHRASE_AUDIT_SAID_IN_DISGUISE, 20 events). A label the
    rimflow ledger also records as his words (`ownerSaid`) is dropped: he may have typed it. ART_CARD_LEDGERS
    (os.pathsep-separated dirs of *.jsonl) overrides the two default dirs."""
    if dirs is None:
        env = os.environ.get("ART_CARD_LEDGERS")
        dirs = env.split(os.pathsep) if env else [ledger_dir(), REPO_ROOT / "infrastructure" / "state" / "ledger"]
    labels, words = {}, set()
    for d in dirs:
        for f in sorted(Path(d).rglob("*.jsonl")):
            try:
                lines = f.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                continue
            for line in lines:
                if "card" not in line.casefold() and "said" not in line.casefold():
                    continue
                try:
                    e = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(e, dict):
                    continue
                for k in ("ownerSaid", "owner_said"):
                    if isinstance(e.get(k), str):
                        words.add(_norm_said(e[k]))
                for k in ("by_card", "byCard"):
                    bc = e.get(k)
                    if not isinstance(bc, str):
                        continue
                    for sep in ("→", " -> "):
                        if sep in bc:
                            opt = _norm_said(bc.rsplit(sep, 1)[1])
                            if len(opt) >= CARD_LABEL_MIN:
                                labels.setdefault(opt, bc)
                            break
    return {k: v for k, v in labels.items() if k not in words}


def correct_provenance(ruling_id: str, *, why: str, owner_said: str | None = None, by_card: str | None = None,
                       per_ruling: str | None = None, dry_run: bool = False) -> dict:
    """ART_INSTALL_WIRE_BY_CARD_FLAG_MISSING: append a `provenance_fix` re-stating which field carries the owner's
    authority on an existing owner ruling, purge, unpurge or ban (a card pick recorded under `said`, before install
    and purge had --by-card; PURGE_CARDS_FIX_WRONG_POCKET). The fix states the WHOLE corrected set (a field it omits
    is no longer claimed); the original event is untouched."""
    idx = cached_index()
    r = next((x for x in idx.events if x.get("id") == ruling_id and x.get("type") in CORRECTABLE_TYPES), None)
    if r is None:
        raise Refused(f"no ruling, purge, unpurge or ban {ruling_id} in the ledger")
    if r.get("by") != "owner":
        raise Refused(f"{r.get('type')} {ruling_id} is by {r.get('by')!r}, not the owner — nothing to re-attribute")
    if not (owner_said or by_card or per_ruling):
        raise Refused("a provenance fix must name the corrected authority (--owner-said / --by-card / --per-ruling)")
    if not why or not why.strip():
        raise Refused("a provenance fix needs --why: what was wrong")
    ev = {"type": "provenance_fix", "corrects": ruling_id, "was": {k: r.get(k) for k in AUTHORITY_FIELDS if r.get(k)},
          "why": why}
    for k, v in (("said", owner_said), ("by_card", by_card), ("per_ruling", per_ruling)):
        if v:
            ev[k] = v
    ev["id"] = det_id("provenance_fix", ruling_id, {k: ev.get(k) for k in AUTHORITY_FIELDS})
    if dry_run or ev["id"] in {e.get("id") for e in idx.events}:
        return {"status": "planned" if dry_run else "already-recorded", "event": ev}
    w = Writer({e["id"] for e in idx.events})
    w.add(ev)
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"status": "recorded", "event": ev}


def owner_keep_ruling(sha: str, *, owner_said: str | None = None, by_card: str | None = None,
                      per_ruling: str | None = None) -> dict:
    """The owner keep an install records, one field per kind of his authority (CLAUDE.md "Owner authority on the
    ledger"): `said` = his words only, `by_card` = a card decision (our option label), `per_ruling` = a standing
    ruling cited by reference. The id is unchanged for a words-only keep (`ruling-cli`, sha, words) so a re-run
    stays idempotent against every keep recorded before these fields existed."""
    if owner_said and not by_card and not per_ruling:
        rid, via = det_id("ruling-cli", sha, owner_said), "art install (owner words)"
    else:
        rid = det_id("ruling-cli", sha, owner_said or "", "card", by_card or "", "per", per_ruling or "")
        via = "art install (by card)" if by_card else "art install (per ruling)"
    r = {"id": rid, "type": "ruling", "target": {"sha": sha}, "verdict": "keep", "by": "owner", "via": via,
         "trust": "ruled", "subject_key": ""}
    if owner_said:
        r["said"] = owner_said
    if by_card:
        r["by_card"] = by_card
    if per_ruling:
        r["per_ruling"] = per_ruling
    return r


def _with_gap(plan: dict, mod: str, rel: str) -> dict:
    gap = manifest_rule_gap(mod, rel)
    if gap:
        plan["manifest_gap"] = gap
        print("WARNING: " + gap, file=_rm_sys.stderr)
    return plan


def manifest_rule_gap(mod: str, rel: str) -> str | None:
    """SELFTEST_FIX_GSS_ART_MANIFEST_SIZES_SLAT class guard: a Gimme Some Slack texture (or a FlowWorks Hose one) that
    gss_art_manifest.py has no size rule for makes its main() exit 2 and the nightly selftest go red (2026-11-21, again
    2026-11-24). Say so at install time. Returns the message, or None (ruled, or not a manifest-read texture)."""
    mod, rel = str(mod).replace("\\", "/"), str(rel).replace("\\", "/")
    gss = mod.endswith("/GimmeSomeSlack") and rel.startswith("RimMandrake/GimmeSomeSlack/")
    hose = mod.endswith("/FlowWorks") and rel.startswith("RimMandrake/FlowWorks/Hose/")
    if not (gss or hose) or not rel.lower().endswith(".png"):
        return None
    import importlib.util
    mp = REPO_ROOT / "src/RimMandrake/GimmeSomeSlack/review/gss_art_manifest.py"
    if not mp.is_file():
        return None
    spec = importlib.util.spec_from_file_location("_gss_art_manifest_guard", mp)
    M = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(M)
    try:
        c = M.classify_gss(rel) if gss else M.classify_hose(rel)
        if c is None:
            return None
        part = c[0]
        ruled = part in (M.PARTS if gss else M.HOSE)
    except (IndexError, KeyError):
        part, ruled = "?", False
    if ruled:
        return None
    table = "PARTS" if gss else "HOSE"
    return (f"NO MANIFEST RULE for {rel} (part {part!r}): src/RimMandrake/GimmeSomeSlack/review/gss_art_manifest.py main() "
            f"will exit 2 and selftest_gss_art_manifest_sizes.py goes red tonight. Add a {table} entry for {part!r} "
            f"(label, [width, height] cells, source note) in that file, or a classify rule if the name should fold into a part.")


def owner_redraw_refusal(ev: dict) -> str | None:
    """Validate replacement authority separately from the incoming picture's selection.

    The installer and publication guard read the same fields. The owner's order
    permits displacement; a delegated verdict or verified writer selects the new art.
    """
    if ev.get("reason") != "owner-redraw":
        return "replacement authority requires reason=owner-redraw"
    words = ev.get("replacement_said")
    if not isinstance(words, str) or not words.strip():
        return "--replace-owner-said needs the owner's typed replacement order"
    if not ev.get("sha"):
        return "an owner replacement order authorizes an incoming picture, not retirement"
    if any(ev.get(k) for k in ("ruling_id", "said", "by_card", "per_ruling")):
        return "replacement authority cannot be combined with an incoming owner keep; use either replacement or selection"
    selection = ev.get("selection_reason")
    if selection == "agent-why":
        if delegated_verdict_file(ev.get("why") or "") is None:
            return "owner replacement still needs --why 'delegated: art <verdict file>' or a verified mechanical --reason"
    else:
        bad = mechanical_refusal(selection)
        if bad:
            return "owner replacement has no verified picture selection: " + bad
    return None


def owner_redraw_fields(sha, words, *, reason=None, why=None, ruling_id=None,
                       owner_said=None, by_card=None, per_ruling=None) -> dict:
    """Fields for a replacement install, validated before any CLI --file store write."""
    fields = {"reason": "owner-redraw", "replacement_said": words, "selection_reason": reason or "agent-why"}
    bad = owner_redraw_refusal(dict(fields, sha=sha, why=why, ruling_id=ruling_id,
                                   said=owner_said, by_card=by_card, per_ruling=per_ruling))
    if bad:
        raise Refused(bad)
    return fields


def install(mod: str, rel: str, sha: str, *, ruling_id: str | None = None,
            owner_said: str | None = None, reason: str | None = None,
            provenance: dict | None = None, dry_run: bool = False,
            by_card: str | None = None, per_ruling: str | None = None, why: str | None = None,
            data: bytes | None = None, replace_owner_said: str | None = None) -> dict:
    """The only sanctioned writer into src/**/Textures. Ledger-checked; saves the old
    picture into the store FIRST; atomic write; appends a `live` event.

    Authorization, one of:
      * ruling_id: an owner keep (trust=ruled) naming the incoming sha;
      * owner_said: his typed words, recorded as an owner keep ruling;
      * replace_owner_said: his typed replacement order permits displacing kept art,
        without recording a keep of the incoming art. A delegated why or verified
        mechanical reason still selects the incoming picture; owner keep fields cannot be combined;
      * by_card: a decision he took by question card ("question → picked option"; the label is OUR text, so
        it never goes in owner_said), recorded as an owner keep ruling carrying `by_card`;
      * per_ruling: a standing ruling of his cited by item id or ledger event, recorded as an owner keep ruling
        carrying `per_ruling` (ART_INSTALL_WIRE_BY_CARD_FLAG_MISSING; rimflow's four provenance fields). A ruling of
        the Conductor (CONDUCTOR_RULINGS) alone is NOT his: no keep is recorded, the live event carries the ruling and
        --why, and the picture stays unprotected;
      * why: the acting agent's own reason (a delegated call: "delegated: art <verdict file>"). It grants NO
        owner authority: alone it installs under the mechanical guards (never over a kept, purged or
        rejected picture); beside an owner field it is recorded on the live event;
      * reason: a mechanical tag (`artpipe-collect`, `script:<repo path>`) for a writer
        installing without an owner decision. REFUSED when the displaced picture is
        protected by an owner keep — only his selection or replacement order may replace a kept picture.
    """
    if owner_said is not None and not owner_said.strip():
        raise Refused("--owner-said needs the owner's typed words")
    replacement = None
    if replace_owner_said is not None:
        replacement = owner_redraw_fields(sha, replace_owner_said, reason=reason, why=why, ruling_id=ruling_id,
                                          owner_said=owner_said, by_card=by_card, per_ruling=per_ruling)
    if data is not None:
        # the picture's bytes, not yet in the store (a dry run of `install --file`); they stand in for the store copy
        if not dry_run:
            raise Refused("install(data=...) is the dry-run path only — put the bytes in the store first")
        if sha256_bytes(data) != sha:
            raise Refused(f"the bytes given do not hash to {sha[:12]}")
    idx = cached_index()
    hit = ban_match(idx, sha=sha, data=data)   # ph_of reads the store copy when no bytes are given
    if hit:
        raise Refused(ban_refusal(hit, sha))
    if idx.is_purged(sha):
        raise Refused(f"{sha[:12]} was purged by the owner — it cannot be installed")
    if data is None and not store_has(sha):
        raise Refused(f"{sha[:12]} is not in the art store ({store_dir()}) — put it there first "
                      f"(art.py put <png>, or art.py install ... --file <png>)")
    mod, rel = canonical_mod(mod), canonical_rel(rel)
    why_ph = placeholder_refusal(rel, data if data is not None else store_get(sha))
    if why_ph:
        raise Refused(why_ph)
    if str(Path(__file__).resolve().parent) not in _rm_sys.path:   # a caller from another folder imports artledger too
        _rm_sys.path.insert(0, str(Path(__file__).resolve().parent))
    import terrain_wrap   # the seam guard: a framed or non-wrapping repeating ground draws a grid line at every repeat
    why_seam = terrain_wrap.install_refusal(rel, data if data is not None else store_get(sha))
    if why_seam:
        raise Refused(why_seam)
    target = src_root().resolve().parent / mod / "Textures" / rel
    try:
        target.parent.resolve().relative_to((src_root().resolve().parent / mod).resolve())
    except ValueError:
        raise Refused(f"{target} resolves outside {mod} (a symlinked folder?) — refusing to write through it") from None
    why_twin = case_twin_refusal(target, src_root().resolve().parent)
    if why_twin:
        raise Refused(why_twin)
    key = (mod_key(mod), rel_key(rel))
    recorded = idx.live.get(key)
    retired = idx._retired.get(key)
    # An explicit mechanical retire is known empty state, unlike media omitted
    # by a sparse checkout. Restore only its exact archived bytes; owner acts
    # and unverified retirement tags never open this exception.
    restore_retired = bool(retired and retired.get("prev") == sha
                           and not any(retired.get(f) for f in ("said", "by_card", "per_ruling", "ruling_id", "mark"))
                           and mechanical_refusal(retired.get("reason")) is None)
    why_slim = slim_slot_refusal(target)
    if why_slim and not restore_retired:
        raise Refused(why_slim)
    ruling = None
    if ruling_id:
        ruling = next((r for r in idx.rulings if r["id"] == ruling_id), None)
        if not ruling:
            raise Refused(f"no ruling {ruling_id} in the ledger")
        tg = ruling.get("target") or {}
        if sha not in (tg.get("shas") or []) + ([tg["sha"]] if tg.get("sha") else []):
            raise Refused(f"ruling {ruling_id} does not name {sha[:12]}")
        if ruling.get("by") != "owner" or ruling.get("trust") not in TRUST_PROTECTS \
                or normalise_verdict(ruling.get("verdict")) != "keep":
            raise Refused(f"ruling {ruling_id} is {ruling.get('by')}/{ruling.get('trust')}/"
                          f"{ruling.get('verdict')} — only an owner keep with real provenance authorises")
    elif owner_said or by_card or per_ruling:
        if by_card is not None and not by_card.strip():
            raise Refused("--by-card needs the card's text: \"question → picked option\"")
        if per_ruling is not None and not per_ruling.strip():
            raise Refused("--per-ruling needs the ruling's item id or ledger event")
    elif reason or why:
        if reason:
            bad = mechanical_refusal(reason)
            if bad:
                raise Refused(bad + " (or --by-card / --per-ruling; an agent's own reason goes in --why)")
        else:
            validate_standalone_install_why(why)
        tag = reason or "agent --why"
        if idx.was_purged(sha):
            raise Refused(f"{sha[:12]} was purged by the owner (since unpurged by his words) — a mechanical install "
                          f"({tag}) may not bring it back; it needs his ruling (--ruling <keep id>, --owner-said or --per-ruling)")
        bad = rejection_refusal(idx, rel, sha)
        if bad:
            raise Refused(bad + " — only his ruling can bring it back (--ruling <keep id>, --owner-said or --per-ruling)")
    else:
        raise Refused("install needs an owner keep ruling id, the owner's typed words (--owner-said), his card pick "
                      "(--by-card), a standing ruling of his (--per-ruling), a mechanical reason "
                      "(artpipe-collect | script:<path>) or the agent's own reason (--why)")
    owner_kw = dict(owner_said=owner_said, by_card=by_card, per_ruling=per_ruling)
    # a Conductor ruling alone is the Conductor's act, never his: it mints no owner keep (the tool once recorded 16
    # installs by runs as his keeps, which then locked the pictures against the pipeline)
    conductor_only = conductor_only_authority(owner_said, by_card, per_ruling)
    owner_auth = bool(owner_said or by_card or per_ruling) and not conductor_only
    old_sha = sha256_file(target) if target.is_file() else None
    restore_live = bool(old_sha is None and recorded and recorded.get("sha") == sha)
    if recorded and recorded.get("sha") != old_sha and not restore_live:
        raise Refused(f"{target} holds {old_sha or 'no physical picture'}, but the art ledger records "
                      f"{recorded.get('sha')} — repair the physical/ledger disagreement before installing; "
                      "an install never adopts unrecorded drift")
    if restore_live:
        # The sparse-slot guard above still binds. An untracked missing copy
        # can regain exactly its recorded bytes without inventing a transition
        # or claiming that an owner-kept picture was displaced.
        if dry_run:
            return _with_gap({"status": "planned", "path": str(target), "old": sha, "new": sha,
                              "old_protected": bool(idx.protected(sha))}, mod, rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".art-install-")
        with os.fdopen(fd, "wb") as fh:
            fh.write(store_get(sha))
        os.replace(tmp, target)
        old_sha = sha
    if old_sha == sha and recorded:
        if owner_auth and not ruling_id and not dry_run and not idx.protected(sha):
            # his words / card / standing ruling about the picture already in place: record the ruling, write nothing
            w = Writer({e["id"] for e in idx.events})
            rl = owner_keep_ruling(sha, **owner_kw)
            w.add(rl)
            added = list(w.buf)
            w.flush()
            _absorb(added)
            return {"status": "already-live-ruled", "path": str(target), "new": sha, "ruling": rl["id"]}
        return {"status": "restored-live" if restore_live else "already-live", "path": str(target), "new": sha}
    if old_sha == sha:
        # Matching bytes alone are not a live record. The authorized first
        # install starts from the ledger's empty slot, without claiming that
        # these same bytes displaced themselves.
        old_sha = None
    old_protected = bool(old_sha and idx.protected(old_sha))
    mark = mark_of_ruling(ruling) if ruling else None
    if mark and old_protected:
        newer = newer_keeps(idx, old_sha, mark["at"], ignore=keeps_of_same_click(ruling))
        if newer:
            raise Refused(f"{target} holds {old_sha[:12]}, kept by a NEWER mark of his ({newer[0]['id']}, "
                          f"{newer[0].get('at') or newer[0].get('ts')}) than the pick ({mark['at']}) — the newest "
                          f"mark wins; an older pick never replaces it")
    if old_protected and not ruling and kept_art_refusal(owner_said, by_card, per_ruling):
        raise Refused(f"{target} holds {old_sha[:12]}, an owner-KEPT picture: "
                      + kept_art_refusal(owner_said, by_card, per_ruling))
    if old_protected and not (ruling or owner_auth or replacement):
        raise Refused(f"{target} holds {old_sha[:12]}, an owner-KEPT picture — a mechanical "
                      f"install ({reason or 'agent --why'}) may not displace it; it needs his selection "
                      f"(--ruling <keep id>) or his replacement order (--replace-owner-said <his words>)")
    plan = {"status": "planned", "path": str(target), "old": old_sha, "new": sha,
            "old_protected": old_protected}
    if dry_run:
        return _with_gap(plan, mod, rel)
    w = Writer({e["id"] for e in idx.events})
    if sha not in idx.variants:
        pt = parse_texfile(rel)
        try:
            ph, wd, ht = dhash(store_get(sha))
        except Exception:
            ph, wd, ht = "", 0, 0
        w.add({"type": "variant", "id": det_id("variant", "install", sha, f"{mod}/Textures/{rel}"),
               "sha": sha, "ph": ph, "w": wd, "h": ht, "kind": (provenance or {}).get("kind", "install"),
               "loc": f"{mod}/Textures/{rel}", "date": time.strftime("%Y-%m-%d"), "mod": str(mod),
               "res": pt["res"], "facing": pt["facing"], "mask": pt["mask"],
               "provenance": provenance or {}, "subjects": []})
    if owner_auth:
        ruling = owner_keep_ruling(sha, **owner_kw)
        w.add(ruling)
    if old_sha:
        store_put_file(target)                       # archive BEFORE writing
        if not store_has(old_sha):
            raise Refused("archive of the displaced picture did not verify — nothing written")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".art-install-")
    with os.fdopen(fd, "wb") as fh:
        fh.write(store_get(sha))
    os.replace(tmp, target)
    live = {"type": "live", "mod": mod, "rel": rel, "sha": sha, "prev": old_sha}
    if ruling:
        live.update(ruling_id=ruling["id"], reason="install")
    else:
        live.update(reason=reason or "agent-why")
    if replacement:
        live.update(replacement)
    if conductor_only:                               # beside his keep id the install is his keep's: only record the ruling
        live.update(per_ruling=per_ruling.strip(), **({} if ruling else {"reason": "conductor-ruling"}))
    if why:
        live["why"] = why
    if mark and old_protected:                       # newest mark over an older keep: the act is digest-listed
        live["mark"] = mark
        live["why"] = MARKS_WHY
    w.add(live)
    added = list(w.buf)
    w.flush()
    _absorb(added)
    plan["status"] = "installed"
    return _with_gap(plan, mod, rel)


def locate(dest) -> tuple[str, str]:
    """A path (absolute, or relative to the clone root) to a file under some mod's
    Textures/ -> (mod, rel) as the ledger keys them ('src/X/Mod', 'a/b.png')."""
    root = src_root().parent.resolve()
    p = Path(dest)
    p = (p if p.is_absolute() else root / p).resolve()
    try:
        relp = p.relative_to(root).as_posix()
    except ValueError:
        raise Refused(f"{dest} is not inside this clone ({root})") from None
    sp = split_texture_path(relp)
    if not sp or not relp.startswith("src/"):
        raise Refused(f"{dest} is not under src/**/Textures/")
    return sp


def install_bytes(dest, data: bytes, *, reason: str, provenance: dict | None = None,
                  dry_run: bool = False) -> dict:
    """The writer-side entry every art script calls INSTEAD of Image.save / shutil.copy
    into Textures: put `data` in the store, then `install` it at `dest` on a mechanical
    reason (refused over an owner-kept picture)."""
    mod, rel = locate(dest)
    hit = ban_match(sha=sha256_bytes(data), data=data)
    if hit:                      # before the store: banned bytes never re-enter it (his ✕ deleted them for ever)
        raise Refused(ban_refusal(hit, sha256_bytes(data)))
    if dry_run:
        sha = sha256_bytes(data)
        if not store_has(sha):
            return {"status": "planned", "path": str(dest), "new": sha}
    else:
        sha = store_put_bytes(data)
    return install(mod, rel, sha, reason=reason, provenance=provenance, dry_run=dry_run)


def install_file(dest, src_png, **kw) -> dict:
    return install_bytes(dest, Path(src_png).read_bytes(), **kw)


def install_image(dest, img, **kw) -> dict:
    """PIL Image -> PNG bytes -> install_bytes."""
    import io
    b = io.BytesIO()
    img.save(b, "PNG")
    return install_bytes(dest, b.getvalue(), **kw)


# Replacing art he KEPT is one of the user's acts that stay his (owner 2026-11-19: "I only want to preserve Flyer
# flights, replacing art I kept, ..."): a Conductor ruling alone (his authority relayed, or the Conductor's own act)
# never displaces, retires or releases a kept picture. His words or card do; the open exceptions use --by-card.
CONDUCTOR_RULINGS = ("CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM", "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_DO_ALL_BUT_FIVE_ACTS")
DELEGATED_ART = "delegated: art "   # a --why alone: `delegated: art <verdict file> ...` (art_guard.delegated_verdict)


def delegated_verdict_file(why: str) -> Path | None:
    """The verdict file that a `delegated: art <verdict file> ...` --why names: its first word after the prefix, a file
    inside this clone. None when the --why is not in that form or the file is absent. One source for the install door
    (validate_standalone_install_why) and the push guard (art_guard.delegated_verdict)."""
    text = (why or "").strip()
    if not text.startswith(DELEGATED_ART):
        return None
    tok = text[len(DELEGATED_ART):].strip().split()
    if not tok:
        return None
    root = REPO_ROOT.resolve()
    p = (root / tok[0]).resolve()
    try:
        p.relative_to(root)
    except ValueError:
        return None
    return p if p.is_file() else None


def validate_standalone_install_why(why: str) -> None:
    """Check the delegated form that the push guard accepts for a standalone install reason: the same test
    (delegated_verdict_file), so an install the guard would refuse at push is refused here, before anything is written."""
    text = why.strip()
    if not text:
        raise Refused("--why needs the agent's reason in its own words")
    if delegated_verdict_file(text) is None:
        raise Refused(f"a --why alone passes the push guard only as '{DELEGATED_ART}<verdict file>' (the committed "
                      f"verdict file's repo path as the first word, then your words; the file must exist in this "
                      f"clone: write it first), got {text[:60]!r}. A mechanical copy takes --reason script:<repo path "
                      f"of the writer> beside the --why")


def conductor_only_authority(owner_said=None, by_card=None, per_ruling=None) -> bool:
    """True when the only authority given is one of the Conductor's two rulings (no words of his, no card)."""
    return (not (owner_said or "").strip() and not (by_card or "").strip()
            and (per_ruling or "").strip() in CONDUCTOR_RULINGS)


def _keep_authority_kind(auth: dict) -> str:
    """'conductor' (per_ruling is a Conductor ruling, nothing else), 'said' (his words, nothing else), else 'other'."""
    if set(auth) == {"per_ruling"} and auth["per_ruling"].strip() in CONDUCTOR_RULINGS:
        return "conductor"
    if set(auth) == {"said"}:
        return "said"
    return "other"


def correct_keep(ref: str, *, why: str, per_ruling: str, dry_run: bool = False) -> dict:
    """Release an owner keep that a run recorded by mistake (an install passed a Conductor ruling, or the owner's order
    to fix a thing as --owner-said, and `install` wrote it down as his keep). Appends one `ruling` event (verdict
    release, `releases` = the keep, by the Conductor); the keep itself stays in the ledger.

    `ref` is a picture (sha or a prefix of 8 or more hex digits) or a ledger event id.
      * a picture: every keep that protects it must carry a Conductor ruling alone (no `said`, no `by_card`, no other
        `per_ruling`); one keep of another kind refuses the whole picture;
      * an event id: the event must be an owner keep written by `art install`; its authority is a Conductor ruling
        alone, or `said` alone, and for `said` the --why must name the install (its event id or the picture's sha).
    `per_ruling` must be one of the Conductor's two rulings and `why` the Conductor's text: the correction is his act."""
    if (per_ruling or "").strip() not in CONDUCTOR_RULINGS:
        raise Refused("a correction is the Conductor's act: --per-ruling must be one of %s" % ", ".join(CONDUCTOR_RULINGS))
    if not (why or "").strip():
        raise Refused("a correction needs --why: the Conductor's text, naming what was wrong")
    idx = cached_index()
    ev = next((e for e in idx.events if e.get("id") == ref), None)
    if ev is not None:                                             # event mode
        if not (ev.get("type") == "ruling" and ev.get("verdict") == "keep" and ev.get("by") == "owner"
                and str(ev.get("via") or "").startswith("art install")):
            raise Refused(f"{ref} is not an owner keep written by `art install` (type {ev.get('type')!r}, "
                          f"via {ev.get('via')!r}) — only an install's keep is corrected here")
        keeps = [ev]
        sha_text = ((ev.get("target") or {}).get("sha") or "")
        kind = _keep_authority_kind(idx.authority(ev))
        if kind == "other":
            raise Refused(f"{ref} carries {', '.join(idx.authority(ev)) or 'no authority'} — a card pick or another "
                          f"ruling's id is his; only a Conductor ruling alone or `said` of an install is corrected")
        if kind == "said" and ref not in why and not (sha_text and sha_text[:12] in why):
            raise Refused(f"{ref} carries `said`: --why must name that install as the act of a run "
                          f"(write its event id {ref} or the picture {sha_text[:12]} in --why)")
        shas = [sha_text]
    else:                                                          # picture mode
        ref = (ref or "").strip().lower()
        if not re.fullmatch(r"[0-9a-f]{8,64}", ref):
            raise Refused(f"{ref!r} is neither a ledger event id nor a picture sha (8 or more hex digits)")
        shas = sorted({s for s in idx.rulings_by_sha if s.startswith(ref)})
        if len(shas) != 1:
            raise Refused(f"{ref} names {len(shas)} pictures with a ruling — give more of the sha" if shas
                          else f"no ruling in the ledger names a picture starting {ref}")
        keeps = [k for k in idx.rulings_by_sha[shas[0]] if k.get("verdict") == "keep" and k.get("by") == "owner"
                 and k.get("trust") in TRUST_PROTECTS]
        live_keeps = idx.protected(shas[0])
        bad = [k for k in live_keeps if _keep_authority_kind(idx.authority(k)) != "conductor"
               or not str(k.get("via") or "").startswith("art install")]
        if bad:
            raise Refused(f"{shas[0][:12]} has a keep that is his or not an install's ({bad[0]['id']}: "
                          f"{', '.join(idx.authority(bad[0])) or 'no authority field'}; via {bad[0].get('via')!r})"
                          f" — not corrected here")
        if not keeps:
            raise Refused(f"{shas[0][:12]} has no owner keep to correct")
        keeps = live_keeps
    released = {r.get("releases") for r in idx.rulings if r.get("releases")}
    todo = [k for k in keeps if k["id"] not in released]
    if not todo:
        return {"status": "already-corrected", "sha": shas[0], "keeps": [k["id"] for k in keeps]}
    events = []
    for k in todo:
        events.append({"type": "ruling", "id": det_id("keep-correction", k["id"]), "target": deepcopy(k.get("target") or {}),
                       "verdict": "release", "releases": k["id"], "by": "conductor", "trust": "ruled",
                       "via": "art correct-keep", "per_ruling": per_ruling.strip(), "why": why,
                       "was": {f: k.get(f) for f in AUTHORITY_FIELDS if k.get(f)}, "subject_key": ""})
    if dry_run:
        return {"status": "planned", "sha": shas[0], "events": events}
    w = Writer({e["id"] for e in idx.events})
    for e in events:
        w.add(e)
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"status": "recorded", "sha": shas[0], "events": events}


def kept_art_refusal(owner_said=None, by_card=None, per_ruling=None):
    """-> the refusal when the only authority is a Conductor ruling, else None."""
    if not (owner_said or "").strip() and not (by_card or "").strip() and (per_ruling or "").strip() in CONDUCTOR_RULINGS:
        return ("replacing art he KEPT stays his (owner 2026-11-19, only the user's acts stay his): --per-ruling %s does not "
                "displace, retire or release a kept picture; his words (--owner-said) or his card (--by-card) do"
                % per_ruling.strip())
    return None


def held_elsewhere(idx, sha: str, key) -> bool:
    """True when another LIVE slot (not `key`) holds exactly this picture: retiring the duplicate slot
    loses no kept picture, so it needs no owner words (the 44 extension-less twins, 2026-10-18)."""
    return any(k != tuple(key) and ev.get("sha") == sha for k, ev in idx.live.items())


def retire(dest, *, reason: str | None = None, owner_said: str | None = None, per_ruling: str | None = None,
           why: str | None = None) -> dict:
    """Remove a Textures file through the ledger: archive, delete, `live` with sha None."""
    kept_no = kept_art_refusal(owner_said, None, per_ruling)
    owner_said = conductor_authority.words(owner_said, per_ruling, why)
    mod, rel = locate(dest)
    target = src_root().parent / mod / "Textures" / rel
    if not target.is_file():
        return {"status": "absent", "path": str(target)}
    idx = cached_index()
    old = sha256_file(target)
    if idx.protected(old) and kept_no and not held_elsewhere(idx, old, (mod, rel)):
        raise Refused(f"{target} is owner-kept ({old[:12]}): " + kept_no)
    if idx.protected(old) and not owner_said and not held_elsewhere(idx, old, (mod, rel)):
        raise Refused(f"{target} is owner-kept ({old[:12]}) — retiring it needs his words or "
                      + conductor_authority.ROUTE)
    if not owner_said:
        if not reason:
            raise Refused("retire needs the owner's words or a mechanical reason")
        why = mechanical_refusal(reason)
        if why:
            raise Refused(why)
    store_put_file(target)
    if not store_has(old):
        raise Refused("archive did not verify — nothing removed")
    target.unlink()
    ev = {"type": "live", "mod": mod, "rel": rel, "sha": None, "prev": old, "reason": reason or "retire"}
    if owner_said:
        ev["said"] = owner_said
    append(ev)
    _absorb([ev])
    return {"status": "retired", "path": str(target), "old": old}


# ──────────────────────────────── newest mark wins; X = delete forever + ban ──
# Owner card 2026-10-26 19:06 ("Newest mark wins, X archives"): his sheet marks are carried out without asking
# again. A mark is the stamp of HIS click on a decisions row: {sheet, row, at, via, kind, ruling_id?}. A live event
# carrying one is authorised by it when no keep of his on the displaced picture is NEWER than the mark. Card
# 2026-10-26 19:54 ("X = delete forever + ban") replaced "X archives": an ✕ is `x_delete` - game files and store
# bytes removed, a `ban` recorded (sha + perceptual hash) that sheets, install, artpipe and art-eval enforce; only
# `art.py unban --owner-said` lifts it. `archive` events from before 19:54 stay readable (restore still works).

MARKS_WHY = "delegated: art marks"
MARK_ROOT: Path | None = None        # where a mark's decisions file is looked up; selftests only (default: the clone)


def _when(s) -> float | None:
    from datetime import datetime
    try:
        return datetime.fromisoformat(str(s).replace("Z", "+00:00")).timestamp() if s else None
    except ValueError:
        return None


def mark_of_ruling(r: dict | None) -> dict | None:
    """The mark a sheet-born owner ruling carries (its click time `at`, its decisions file); None for a ruling
    without a click stamp (his typed words, a card) - those are not sheet marks."""
    if not r or r.get("by") != "owner" or _when(r.get("at")) is None or not r.get("via"):
        return None
    tg = r.get("target") or {}
    return {"sheet": Path(r["via"]).stem, "row": tg.get("row"), "at": r["at"], "via": r["via"],
            "kind": "pick", "ruling_id": r["id"]}


def keeps_of_same_click(ruling: dict | None) -> set:
    """Keeps minted by the very row of the very file the mark comes from: they are the mark itself, not older."""
    return keeps_same_click_in(cached_index(), ruling) if ruling else set()


def keeps_same_click_in(idx: "Index", ruling: dict) -> set:
    return {k["id"] for k in idx.rulings if k.get("via") == ruling.get("via")
            and (k.get("target") or {}).get("row") == (ruling.get("target") or {}).get("row")}


def newer_keeps(idx: "Index", sha: str, mark_at: str, *, ignore=(), before_ts: str | None = None) -> list[dict]:
    """Owner keeps on `sha` made STRICTLY after the mark (by click time `at`, else ledger `ts`); with `before_ts` only
    keeps the ledger had by then (a guard judging history must not count a later pick against an earlier act)."""
    m = _when(mark_at)
    out = []
    for k in idx.protected(sha):
        if k["id"] in ignore:
            continue
        if before_ts and (k.get("ts") or "") > before_ts:
            continue
        kt = _when(k.get("at"))
        kt = kt if kt is not None else _when(k.get("ts"))
        # a keep whose time cannot be read is counted as newer: an unreadable stamp never lets a mark beat a keep
        if m is None or kt is None or kt > m:
            out.append(k)
    return out


def mark_in_sheet(mark: dict, sha: str | None = None) -> str | None:
    """None when the decisions file the mark names is in this clone and its row carries the owner's click stamp the
    mark claims (and, for an ✕, lists `sha` under purge); else the reason it is not his mark. An agent's guess has
    no click stamp, so it never qualifies."""
    for f in ("sheet", "row", "at", "via"):
        if not mark.get(f):
            return f"mark lacks {f}"
    if _when(mark["at"]) is None:
        return f"mark time {mark['at']!r} is not an ISO stamp"
    root = (MARK_ROOT or REPO_ROOT).resolve()
    p = (root / mark["via"]).resolve()
    try:
        p.relative_to(root)
    except ValueError:
        return f"mark names {mark['via']}, outside this clone"
    if not p.is_file():
        return f"mark names {mark['via']}, which is not in this clone"
    try:
        doc = json.loads(p.read_text())
    except (OSError, ValueError):
        return f"{mark['via']} is not readable JSON"
    v = (doc.get("decisions") or {}).get(mark["row"])
    if not isinstance(v, dict):
        return f"{mark['via']} has no row {mark['row']}"
    want = _when(mark["at"])
    stamps = [v.get(k) for k in ("decidedAt", "at", "variantsAt")]
    stamps += [st.get("at") for st in (v.get("slots") or {}).values() if isinstance(st, dict)]
    if not any(_when(x) == want for x in stamps if x):
        return f"row {mark['row']} of {mark['via']} carries no owner click stamped {mark['at']}"
    if mark.get("kind") == "x" and sha and sha not in (v.get("purge") or []):
        return f"row {mark['row']} of {mark['via']} has no ✕ on {sha[:12]}"
    return None


def archive(dest, *, mark: dict, why: str = MARKS_WHY, release_older: bool = True) -> dict:
    """Retire-to-archive: the owner's ✕ (a newest mark) on a picture that is in the game. Stores the bytes, removes
    the file through the ledger with a `live` event (sha None, reason `archive`) carrying the mark, releases the
    keeps older than the mark, and is undone by `restore`. Refused when a keep of his is newer than the mark, or the
    mark is not a stamped owner click on a real decisions row. Never a purge."""
    mod, rel = locate(dest)
    target = src_root().parent / mod / "Textures" / rel
    if not target.is_file():
        return {"status": "absent", "path": str(target)}
    old = sha256_file(target)
    bad = mark_in_sheet({**mark, "kind": "x"}, old)
    if bad:
        raise Refused(f"archive refused - {bad}")
    idx = cached_index()
    newer = newer_keeps(idx, old, mark["at"])
    if newer:
        raise Refused(f"{target} holds {old[:12]}, kept by a NEWER mark of his ({newer[0]['id']}) than this ✕ "
                      f"({mark['at']}) - the newest mark wins; an older ✕ never archives it")
    store_put_file(target)
    if not store_has(old):
        raise Refused("archive did not verify - nothing removed")
    target.unlink()
    ev = {"type": "live", "mod": mod, "rel": rel, "sha": None, "prev": old, "reason": "archive",
          "mark": {**mark, "kind": "x"}, "why": why}
    w = Writer({e["id"] for e in idx.events})
    w.add(ev)
    ev = w.buf[-1]
    rel_ids = []
    if release_older:
        for k in idx.protected(old):
            rl = {"type": "ruling", "id": det_id("release", k["id"], old, "mark", mark["at"]), "target": {"sha": old},
                  "verdict": "release", "releases": k["id"], "by": "owner", "trust": "ruled", "via": mark["via"],
                  "at": mark["at"], "mark": {**mark, "kind": "x"}, "why": why}
            w.add(rl)
            rel_ids.append(rl["id"])
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"status": "archived", "path": str(target), "old": old, "event": ev.get("id"), "released": rel_ids}


def release_keeps(sha: str, mark: dict) -> list[str]:
    """His ✕ on a kept picture that is in no game file: release the keeps older than the mark (the store is the archive)."""
    mark = {**mark, "kind": "x"}
    bad = mark_in_sheet(mark, sha)
    if bad:
        raise Refused(f"release refused - {bad}")
    idx = cached_index()
    newer = newer_keeps(idx, sha, mark["at"])
    if newer:
        raise Refused(f"a keep of his ({newer[0]['id']}) is newer than this ✕")
    w = Writer({e["id"] for e in idx.events})
    ids = []
    for k in idx.protected(sha):
        rl = {"type": "ruling", "id": det_id("release", k["id"], sha, "mark", mark["at"]), "target": {"sha": sha},
              "verdict": "release", "releases": k["id"], "by": "owner", "trust": "ruled", "via": mark["via"],
              "at": mark["at"], "mark": mark, "why": MARKS_WHY}
        w.add(rl)
        ids.append(rl["id"])
    # the archive record itself: a ✕ on a picture in no game file and kept by no one still ends in the archive, never a purge
    ar = {"type": "ruling", "id": det_id("archive-store", sha, mark["at"]), "target": {"sha": sha}, "verdict": "archive",
          "by": "owner", "trust": "ruled", "via": mark["via"], "at": mark["at"], "mark": mark, "why": MARKS_WHY}
    w.add(ar)
    ids.append(ar["id"])
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return ids


def release(sha: str, *, owner_said: str | None = None, by_card: str | None = None, per_ruling: str | None = None,
            why: str | None = None, decided_at: str | None = None, dry_run: bool = False) -> dict:
    """His words or card release his keeps on a picture that has left the game (an install by his card replaced
    it: "your two kept icons leave the game"). Appends one `release` ruling per active keep (by the owner, one field
    per kind of his authority, as `purge_authority`) and one `archive` ruling, so the bytes stay in the store as the
    art archive and a bare purge refuses them. Refused: no owner authority; a Conductor ruling alone (replacing kept
    art stays his); a picture still live in a mod; a missing or unreadable `decided_at`; a keep newer than
    `decided_at` (the newest mark wins). A picture with no active keep writes nothing (`not-kept`)."""
    auth = purge_authority(owner_said, by_card, per_ruling, why)
    kept_no = kept_art_refusal(owner_said, by_card, per_ruling)
    if kept_no:
        raise Refused(f"{sha[:12]}: " + kept_no)
    if _when(decided_at) is None:
        raise Refused(f"release needs --at: the time of his decision as an ISO time (got {decided_at!r}) — a keep "
                      f"newer than his decision is never released by it")
    idx = cached_index()
    live = [f"{m}/Textures/{r}" for (m, r), ev in idx.live.items() if ev.get("sha") == sha]
    if live:
        raise Refused(f"{sha[:12]} is still live at {', '.join(live[:4])} — install the picture he chose there first")
    prot = idx.protected(sha)
    if not prot:
        return {"status": "not-kept", "sha": sha}
    newer = newer_keeps(idx, sha, decided_at)
    if newer:
        raise Refused(f"{sha[:12]} is kept by a keep ({newer[0]['id']}, {newer[0].get('at') or newer[0].get('ts')}) "
                      f"newer than his decision ({decided_at}) — the newest mark wins")
    w = Writer({e["id"] for e in idx.events})
    for k in prot:
        w.add({"type": "ruling", "id": det_id("release", k["id"], sha, "authority", decided_at),
               "target": {"sha": sha}, "verdict": "release", "releases": k["id"], "by": "owner", **auth,
               "trust": "ruled", "via": "art release", "at": decided_at})
    w.add({"type": "ruling", "id": det_id("archive-store", sha, "authority", decided_at), "target": {"sha": sha},
           "verdict": "archive", "by": "owner", **auth, "trust": "ruled", "via": "art release", "at": decided_at})
    ids = [e["id"] for e in w.buf]
    if dry_run:
        return {"status": "planned", "sha": sha, "releases": [k["id"] for k in prot], "events": ids}
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"status": "released", "sha": sha, "released": [k["id"] for k in prot], "events": ids}


def archive_events(idx: "Index | None" = None) -> list[dict]:
    """Every `archive` live event (sha None, reason archive), oldest first."""
    evs = (idx or cached_index()).events
    return [e for e in evs if e.get("type") == "live" and e.get("reason") == "archive" and e.get("sha") is None]


def archived_shas(idx: "Index | None" = None) -> set:
    """Pictures an ✕ moved to the art archive (rule of 19:06-19:54) that are in no game file now (a restore puts one
    back live). A bare `purge` refuses these; a newer ✕ of his deletes + bans them through `x_delete` (card 19:54)."""
    idx = idx or cached_index()
    out = {e["prev"] for e in archive_events(idx) if e.get("prev")}
    out |= {(e.get("target") or {}).get("sha") for e in idx.events
            if e.get("type") == "ruling" and e.get("verdict") == "archive" and (e.get("target") or {}).get("sha")}
    return out - {ev.get("sha") for ev in idx.live.values()}     # a restored picture is live, not archived


def restore(ref: str, *, owner_said: str | None = None, by_card: str | None = None, per_ruling: str | None = None) -> dict:
    """One-command undo of an archive: `ref` is an archive event id (prefix) or the picture's sha (prefix). Writes the
    bytes back to the slot they left (which must be empty), through a `live` event (reason `restore-archive`,
    `restores` = the archive event). His words / card / standing ruling are required - an agent never overturns
    his ✕ alone. Restores no keep: the picture is back, not re-ruled."""
    if not ((owner_said or "").strip() or (by_card or "").strip() or (per_ruling or "").strip()):
        raise Refused("restore undoes his ✕ - it needs his words (--owner-said), his card pick (--by-card) or a "
                      "standing ruling (--per-ruling)")
    idx = cached_index()
    hits = [e for e in archive_events(idx) if e["id"].startswith(ref) or (e.get("prev") or "").startswith(ref)]
    if not hits:
        raise Refused(f"no archive event or archived picture matches {ref!r}")
    ids = {e["id"] for e in hits}
    if len({(e["mod"], e["rel"], e["prev"]) for e in hits}) > 1:
        raise Refused(f"{ref!r} matches {len(ids)} archives - give an event id: " + ", ".join(sorted(i[:12] for i in ids)))
    e = sorted(hits, key=lambda x: x.get("ts", ""))[-1]
    mod, rel, sha = e["mod"], e["rel"], e["prev"]
    if not store_has(sha):
        raise Refused(f"{sha[:12]} is no longer in the art store - cannot restore")
    cur = idx.live.get((mod, rel))
    target = src_root().parent / mod / "Textures" / rel
    if target.is_file() or (cur and cur.get("sha")):
        raise Refused(f"{target} is occupied - restore only refills an archived (empty) slot")
    if idx.is_purged(sha):
        raise Refused(f"{sha[:12]} was purged - it cannot be restored")
    hit = ban_match(idx, sha=sha)      # a near-duplicate of a picture he ✕'d stays out: only unban lifts a ban
    if hit:
        raise Refused(ban_refusal(hit, sha))
    data = store_get(sha)
    if sha256_bytes(data) != sha:
        raise Refused(f"the art store's copy of {sha[:12]} does not hash to its name - not restoring damaged bytes")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=".art-restore-")
    with os.fdopen(fd, "wb") as fh:
        fh.write(data)
    os.replace(tmp, target)
    ev = {"type": "live", "mod": mod, "rel": rel, "sha": sha, "prev": None, "reason": "restore-archive",
          "restores": e["id"], "why": MARKS_WHY + " (restored)"}
    if owner_said and owner_said.strip():
        ev["said"] = owner_said.strip()
    if by_card and by_card.strip():
        ev["by_card"] = by_card.strip()
    if per_ruling and per_ruling.strip():
        ev["per_ruling"] = per_ruling.strip()
    w = Writer({x["id"] for x in idx.events})
    w.add(ev)
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"status": "restored", "path": str(target), "sha": sha, "archive_event": e["id"]}


def marks_digest(since: str | None = None, idx: "Index | None" = None) -> list[str]:
    """One digest line per newest-mark act (install over an older keep, ✕ delete + ban, unban, a pipeline ban hit,
    and the older ✕ archive / restore) since `since` (ISO),
    newest first - the data source of delegation_policy.md section 5, class `art marks`."""
    out = []
    for e in (idx or cached_index()).events:
        if e.get("type") != "live" or not str(e.get("why") or "").startswith(MARKS_WHY) or e.get("reason") == "x-delete":
            continue
        if since and (e.get("ts") or "") < since:
            continue
        m = e.get("mark") or {}
        what = ("archived (✕)" if e.get("reason") == "archive" else
                "restored from archive" if e.get("reason") == "restore-archive" else "installed over an older keep")
        line = (f"art marks | {what} {str(e.get('sha') or e.get('prev') or '')[:12]} at "
                f"{e['mod'].rsplit('/', 1)[-1]}/{e['rel']} | mark: sheet {m.get('sheet')} row {m.get('row')} "
                f"at {m.get('at')} | event {str(e.get('id'))[:12]}")
        if e.get("reason") == "archive":
            line += f" | undo: art.py restore {str(e.get('id'))[:12]} --owner-said \"...\""
        out.append((e.get("ts") or "", line))
    out += ban_digest(since, idx)
    return [l for _t, l in sorted(out, reverse=True)]


# ─────────────────────────────────────────────────────────────── purging ──

def purge_authority(owner_said: str | None = None, by_card: str | None = None, per_ruling: str | None = None,
                    why: str | None = None) -> dict:
    """The owner-authority fields a purge (and each keep release it makes) records — one field per kind, as rimflow
    and `install` (ART_PURGE_WIRE_BY_CARD_FLAG_MISSING): `said` his words only, `by_card` a card pick (our label,
    never in `said`), `per_ruling` a standing ruling cited by reference, `why` the agent's reason (grants nothing).
    Refuses when no owner authority is given."""
    if by_card is not None and not by_card.strip():
        raise Refused("--by-card needs the card's text: \"question → picked option\"")
    if per_ruling is not None and (not per_ruling.strip() or any(c.isspace() for c in per_ruling.strip())):
        raise Refused("--per-ruling needs the ruling's item id or ledger event (a reference, not a quote)")
    if not ((owner_said and owner_said.strip()) or by_card or per_ruling):
        raise Refused("purge is the owner's act — needs his typed words (--owner-said), his card pick (--by-card), "
                      "a standing ruling of his (--per-ruling) or a sheet ruling; --why alone grants nothing")
    out = {}
    if owner_said and owner_said.strip():
        out["said"] = owner_said
    if by_card:
        out["by_card"] = by_card.strip()
    if per_ruling:
        out["per_ruling"] = per_ruling.strip()
    if why and why.strip():
        out["why"] = why.strip()
    return out


def purge(sha: str, *, owner_said: str | None = None, via: str = "art purge", release_keep=False,
          release_from_sheet: tuple[str, str] | None = None, live_paths: list[str] | None = None,
          by_card: str | None = None, per_ruling: str | None = None, why: str | None = None,
          archived_ok: bool = False, ban: bool = False, subject: str | None = None) -> dict:
    """Reject+purge: the owner deletes an erroneous render so it stops polluting option
    space. Removes the bytes from the store and records a `purge` event; every sheet and
    every later registration skips the sha. Refuses a picture that is live in a mod
    (install something else first) or one he kept — never a silent release (2026-10-15 review: 79 purged pictures
    still carried an active keep). A keep is released only when NAMED:
      * release_keep=True — the owner's explicit `art purge --release-keep` (his words recorded on the release);
      * release_keep={keep ids} — exactly those keeps (enact: the keeps this same sheet row minted);
      * release_from_sheet=(via, row) — the keeps that same sheet row minted (ingest).
    Any other keep on the picture refuses the purge. Authority: `purge_authority` (words, card, standing ruling).
    ban=True also bans it (exact + near-duplicate), as his sheet ✕ does but on his words or card instead of a mark:
    2026-10-31, "purge all the terran-like yellow-black wasp images" named pictures no sheet row had marked. The ban
    is on disk before the bytes go, as in x_delete; no mark means no game file is removed here (a live picture refuses)."""
    auth = purge_authority(owner_said, by_card, per_ruling, why)
    idx = Index()
    if live_paths is None:
        live_paths = [f"{m}/Textures/{r}" for (m, r), ev in idx.live.items() if ev.get("sha") == sha]
    if live_paths:
        kept = [k for k in idx.protected(sha) if k.get("subject_key")]
        under = f"; he KEPT these bytes as {kept[0]['subject_key']} ({Path(kept[0].get('via') or '').name})" if kept else ""
        raise Refused(f"{sha[:12]} is live at {len(live_paths)} slot(s): {', '.join(live_paths[:4])}"
                      f"{' …' if len(live_paths) > 4 else ''}{under} — install a replacement first")
    if not archived_ok and sha in archived_shas(idx):
        # archived under the 19:06 rule; a bare purge must not finish it - his newer ✕ goes through x_delete (card
        # 19:54, delete forever + ban), anything else needs his words
        raise Refused(f"{sha[:12]} is in the art archive (his ✕ moved it out of the game) — a bare purge does not "
                      f"delete it; a newer ✕ of his deletes + bans it, or `art.py purge {sha[:12]} --owner-said \"…\"` (or --per-ruling)")
    prot = idx.protected(sha)
    if prot and release_keep is True and kept_art_refusal(owner_said, by_card, per_ruling):
        raise Refused(f"{sha[:12]}: " + kept_art_refusal(owner_said, by_card, per_ruling))
    w = Writer({e["id"] for e in idx.events})
    if release_keep is True:
        others = []
    else:
        named = set(release_keep or ())
        if release_from_sheet:
            sv, srow = release_from_sheet
            named |= {k["id"] for k in prot if k.get("via") == sv and (k.get("target") or {}).get("row") == srow}
        others = [k for k in prot if k["id"] not in named]
    if others:
        k = others[0]
        raise Refused(f"{sha[:12]} carries an owner keep ({k['id']}, {Path(k.get('via') or '').name or 'his words'}"
                      f"{': ' + repr(k.get('said'))[:80] if k.get('said') else ''}) — a purge never silently releases "
                      f"a keep; `art.py purge {sha[:12]} --owner-said \"…\" | --by-card \"q → option\" | --per-ruling <ruling> --release-keep`")
    for k in prot:
        w.add({"type": "ruling", "id": det_id("release", k["id"], sha), "target": {"sha": sha},
               "verdict": "release", "releases": k["id"], "by": "owner", **auth,
               "trust": "ruled", "via": via})
    bid = None
    if ban:
        data = store_get(sha) if store_has(sha) else None
        ph = ph_of(idx, sha, data)
        if not ph:
            raise Refused(f"{sha[:12]}: no bytes and no stored hash, so a ban could only match this exact file - "
                          f"`art.py put` the picture first")
        bid = det_id("ban", sha, "words")
        while bid in idx.lifted:      # his words lifted an earlier words-ban: a new ban, after that unban (the old id
            bid = det_id("ban", sha, "words", idx.lifted[bid].get("id"))   # would dedup to nothing yet be named below)
        bev = {"type": "ban", "id": bid, "sha": sha, "ph": ph, "subject": subject, "by": "owner", **auth, "via": via}
        if data is not None:
            try:
                bev["ph_mirror"] = mirror_dhash(data)
            except Exception:
                pass
        w.add(bev)
        added = list(w.buf)           # the keep releases above and the ban, on disk before the bytes go
        w.flush()
        _absorb(added)
    # the purge event is on disk BEFORE the bytes go (ART_PURGE_FIX_BYTES_GONE_BEFORE_RECEIPT): a crash between the
    # two must leave a recorded purge with its bytes still in the store (a rerun dedups the event by id and finishes
    # the unlink), never a deleted picture with no purge record. bytes_removed says the store held them at purge time.
    p = store_path(sha)
    removed = p.is_file()
    pev = {"type": "purge", "id": det_id("purge", sha), "sha": sha, "by": "owner",
           **auth, "via": via, "bytes_removed": removed}
    if bid:
        pev["ban"] = bid
    un = idx.unpurged.get(sha)
    if un:                                       # a re-purge after his unpurge: a new id (not deduped), ordered after it
        pev.update(id=det_id("purge", sha, un["id"]), follows=un["id"])
    w.add(pev)
    w.flush()
    if removed:
        p.unlink(missing_ok=True)
    return {"sha": sha, "bytes_removed": removed}


def _lift_authority(owner_said: str, per_ruling: str | None, why: str | None) -> dict | None:
    """The owner-authority fields of an unpurge or unban: his words, or a Conductor instruction under his ruling
    (conductor_authority). None when neither is given."""
    if (owner_said or "").strip():
        return {"said": owner_said.strip()}
    if conductor_authority.carried(per_ruling, why):
        return {"per_ruling": per_ruling.strip(), "why": why.strip()}
    return None


def unpurge(sha: str, *, owner_said: str = "", per_ruling: str | None = None, why: str | None = None,
            via: str = "art unpurge") -> dict:
    """Reverse the latest purge of `sha` on the owner's newer, explicit words (2026-10-15: he accepted on a later
    sheet a picture he had purged on an earlier one). Appends an `unpurge` event naming the purge it reverses; the
    purge stays in history. It restores nothing else: no keep (an install with --owner-said / --ruling records one),
    no bytes (put them in the store first if the purge deleted them), and a MECHANICAL install of a once-purged
    picture stays refused (install: was_purged). His words or a Conductor instruction are the only authorisation —
    there is no mechanical or sheet route."""
    auth = _lift_authority(owner_said, per_ruling, why)
    if not auth:
        raise Refused("unpurge is the owner's act — it needs his typed words (--owner-said \"…\") or a Conductor "
                      "instruction (" + conductor_authority.ROUTE + ")")
    idx = Index()
    pev = idx.purged.get(sha)
    if not pev:
        raise Refused(f"{sha[:12]} is not purged — nothing to unpurge"
                      + (" (already unpurged)" if sha in idx.unpurged else ""))
    ev = {"type": "unpurge", "id": det_id("unpurge", sha, pev["id"]), "sha": sha, "by": "owner",
          **auth, "via": via, "follows": pev["id"], "bytes_in_store": store_has(sha)}
    w = Writer({e["id"] for e in idx.events})
    w.add(ev)
    w.flush()
    _absorb([ev])
    return {"sha": sha, "reverses": pev["id"], "bytes_in_store": ev["bytes_in_store"]}


# ─────────────────────────────────── ✕ = delete forever + ban (owner card 2026-10-26 19:54) ──
# "I constantly mark things with x and even explicitly do for them to never return. Yet they do time and time again."
# His ✕, enacted, removes the picture from the game and the art store and appends a `ban` {sha, ph, ph_mirror, subject,
# mark}. A ban refuses the exact bytes and any near-duplicate (dHash within BAN_NEAR bits, either way round) at the
# sheet builders, at install, and in the art pipeline (a matching redraw is discarded and re-rolled). Only his typed
# words or a Conductor instruction lift one (`art.py unban <sha> --owner-said "…"`). Threshold measured on the ledger 2026-10-26
# (D:\ClaudeWork\rimmandrake\art_x_ban\returns.md): d<=10 matched 28 of 399,512 known-distinct pairs, 20 of them
# low-information hashes; with the BAN_MIN_BITS 32 guard, 8 (0.002%).

BAN_NEAR = 10            # dHash bits; the sheet's own near-duplicate fold (art_sheet.NEAR)
BAN_MIN_BITS = 32        # a hash with fewer set bits (tiny or flat sprite) bans by exact sha only


def _bits(h: str | None) -> int:
    return int(h, 16).bit_count() if h else 0


def mirror_dhash(png_bytes: bytes) -> str:
    """dHash of the horizontally mirrored sprite (a west facing redrawn from an east one hashes ~58 bits away)."""
    from io import BytesIO
    from PIL import Image, ImageOps
    im = Image.open(BytesIO(png_bytes)).convert("RGBA")
    b = BytesIO()
    ImageOps.mirror(im).save(b, "PNG")
    return dhash(b.getvalue())[0]


def ph_of(idx: "Index", sha: str | None, data: bytes | None = None) -> str | None:
    """The picture's stored dHash (every variant event carries `ph`), else computed from its bytes (given, or the
    store's copy)."""
    for v in (idx.variants.get(sha) or ()) if sha else ():
        if v.get("ph"):
            return v["ph"]
    if data is None and sha and store_has(sha):
        data = store_get(sha)
    if data is not None:
        try:
            return dhash(data)[0]
        except Exception:        # not an image: no near-duplicate test, exact sha still applies
            return None
    return None


def _ban_table(idx: "Index") -> list:
    if idx._ban_ints is None:
        tab = []
        for b in idx.bans.values():
            hs = [int(h, 16) for h in (b.get("ph"), b.get("ph_mirror")) if h and _bits(h) >= BAN_MIN_BITS]
            if hs:
                tab.append((b, hs))
        idx._ban_ints = tab
    return idx._ban_ints


def ban_match(idx: "Index | None" = None, *, sha: str | None = None, data: bytes | None = None,
              ph: str | None = None, near: bool = True) -> dict | None:
    """The ban that refuses this picture, or None: {ban, how: exact|near, d}. Exact sha always; a near-duplicate only
    when the picture's hash carries >= BAN_MIN_BITS bits and it is not owner-kept (his keep of a look-alike wins over
    an older ✕ of another copy - 78 of his same-subject keep/✕ pairs sit within d<=10, most at d=0)."""
    idx = idx or cached_index()
    if not idx.bans:
        return None
    if sha is None and data is not None:
        sha = sha256_bytes(data)
    if sha and sha in idx.bans:
        return {"ban": idx.bans[sha], "how": "exact", "d": 0}
    if not near or (sha and idx.protected(sha)):
        return None
    ph = ph or ph_of(idx, sha, data)
    if not ph or _bits(ph) < BAN_MIN_BITS:
        return None
    v = int(ph, 16)
    best = None
    for b, hs in _ban_table(idx):
        d = min((v ^ h).bit_count() for h in hs)
        if d <= BAN_NEAR and (best is None or d < best["d"]):
            best = {"ban": b, "how": "near", "d": d}
    return best


def is_banned(idx: "Index", sha: str) -> bool:
    """ban_match(sha) as a yes/no, memoised on the index (a sheet asks it for every face of every column)."""
    if not getattr(idx, "bans", None):     # no ban yet (or a selftest's stub index)
        return False
    if sha not in idx._ban_memo:
        idx._ban_memo[sha] = ban_match(idx, sha=sha) is not None
    return idx._ban_memo[sha]


def ban_refusal(hit: dict, sha: str | None = None) -> str:
    b = hit["ban"]
    m = b.get("mark") or {}
    what = "is" if hit["how"] == "exact" else f"is a near-duplicate (dHash {hit['d']} bits) of"
    how = (f"he ✕'d for ever ({b.get('subject') or '?'}; sheet {m.get('sheet')} row {m.get('row')} at {m.get('at')})" if m
           else f"he purged and banned on his words ({b.get('subject') or '?'}; {b.get('via') or 'art purge --ban'} "
                f"{(b.get('ts') or '')[:16]})")       # a purge --ban carries no sheet mark
    return (f"{(sha or '')[:12]} {what} picture {b['sha'][:12]} {how} — banned; only his words or a Conductor instruction lift it: "
            f"art.py unban {b['sha'][:12]} --owner-said \"…\" | --per-ruling <ruling> --why \"…\"")


def x_delete_pending_slots(idx: Index, sha: str, bid: str) -> list[tuple[str, str]]:
    """Slots this ✕ recorded as removed that still hold its bytes after an interrupted unlink."""
    root = src_root().resolve().parent
    pending = []
    for (mod, rel), ev in idx._retired.items():
        if ev.get("reason") == "x-delete" and ev.get("ban") == bid and ev.get("prev") == sha:
            target = root / mod / "Textures" / rel
            if target.is_file() and sha256_file(target) == sha:
                pending.append((mod, rel))
    return pending


def x_delete(sha: str, mark: dict, *, subject: str | None = None, why: str = MARKS_WHY) -> dict:
    """His ✕ enacted: every game file holding `sha` is removed through the ledger (`live` sha None, reason
    `x-delete`, carrying the mark the art guard checks), keeps of his OLDER than the mark are released, a `ban` is
    appended FIRST, then the `live`, release and `purge` events are flushed before either copy is deleted. Refused
    when the mark is not a stamped owner click listing this sha under purge, or a keep of his is NEWER than it.
    The caller (enact) guarantees no game file is left drawing nothing (archive_hole); this never checks defs."""
    mark = {**mark, "kind": "x"}
    bad = mark_in_sheet(mark, sha)
    if bad:
        raise Refused(f"✕ delete refused - {bad}")
    idx = cached_index()
    newer = newer_keeps(idx, sha, mark["at"])
    if newer:
        raise Refused(f"a keep of his ({newer[0]['id']}) is newer than this ✕ ({mark['at']}) - the newest mark wins")
    bid = det_id("ban", sha, mark["at"])
    if bid in idx.lifted:
        raise Refused(f"{sha[:12]}: his words lifted the ban this ✕ made ({idx.lifted[bid].get('said')!r}) - "
                      f"this ✕ is spent")
    data = store_get(sha) if store_has(sha) else None
    root = src_root().resolve().parent
    slots = [(root / m / "Textures" / r, ev) for (m, r), ev in list(idx.live.items()) if ev.get("sha") == sha]
    targets = [root / m / "Textures" / r for m, r in x_delete_pending_slots(idx, sha, bid)] if sha in idx.bans else []
    if data is None:         # store lacks the bytes: the game file may hold them - hash that, or the ban loses its ph
        for target, _ev in slots:
            if target.is_file():
                b = target.read_bytes()
                if sha256_bytes(b) == sha:
                    data = b
                    break
    ban = {"type": "ban", "id": bid, "sha": sha, "ph": ph_of(idx, sha, data), "subject": subject,
           "mark": mark, "by": "owner", "via": mark["via"], "why": why}
    if data is not None:
        try:
            ban["ph_mirror"] = mirror_dhash(data)
        except Exception:
            pass
    for target, _ev in slots:
        if target.is_file() and sha256_file(target) != sha:
            raise Refused(f"{target} does not hold {sha[:12]} though the ledger says so - run art.py doctor")
    # the ban is on disk BEFORE any byte is deleted: a crash or a failed append part-way must never leave his picture
    # deleted but unbanned (it would come back). A rerun dedups the ban by its id and finishes the deletion
    wb = Writer({e["id"] for e in idx.events})
    if wb.add(ban):
        wb.flush()
        _absorb([ban])
    w = Writer({e["id"] for e in idx.events} | {bid})
    for target, ev in slots:
        if target.is_file():
            targets.append(target)
        w.add({"type": "live", "mod": ev["mod"], "rel": ev["rel"], "sha": None, "prev": sha, "reason": "x-delete",
               "mark": mark, "ban": bid, "why": why})
    released = []
    for k in idx.protected(sha):
        rl = {"type": "ruling", "id": det_id("release", k["id"], sha, "mark", mark["at"]), "target": {"sha": sha},
              "verdict": "release", "releases": k["id"], "by": "owner", "trust": "ruled", "via": mark["via"],
              "at": mark["at"], "mark": mark, "why": why}
        w.add(rl)
        released.append(rl["id"])
    p = store_path(sha)
    bytes_removed = p.is_file()
    pev = {"type": "purge", "id": det_id("purge", sha), "sha": sha, "by": "owner", "via": mark["via"], "mark": mark,
           "ban": bid, "why": why, "bytes_removed": bytes_removed}
    un = idx.unpurged.get(sha)
    if un:
        pev.update(id=det_id("purge", sha, un["id"]), follows=un["id"])
    if not idx.is_purged(sha):
        w.add(pev)
    added = list(w.buf)
    w.flush()
    _absorb(added)
    removed_files = []
    for target in targets:
        try:
            if sha256_file(target) != sha:
                continue
            target.unlink()
        except FileNotFoundError:
            continue
        removed_files.append(str(target))
    if bytes_removed:
        p.unlink(missing_ok=True)
    return {"status": "deleted", "sha": sha, "ban": bid, "files_removed": removed_files,
            "bytes_removed": bytes_removed, "released": released}


def unban(ref: str, *, owner_said: str = "", per_ruling: str | None = None, why: str | None = None,
          via: str = "art unban") -> dict:
    """Lift his ban on his typed words or a Conductor instruction (no card, no other standing ruling, no agent reason). `ref` is the banned
    sha or a prefix. Appends `unban` naming the ban (the ban stays in history) and, when the ✕'s own purge is still
    the picture's state, an `unpurge` of it on the same words. It returns no bytes (they were deleted): put the PNG in
    the store again before installing it."""
    auth = _lift_authority(owner_said, per_ruling, why)
    if not auth:
        raise Refused("unban lifts his ✕ - it needs his typed words (--owner-said \"…\") or a Conductor instruction ("
                      + conductor_authority.ROUTE + "); nothing else lifts a ban")
    idx = Index()
    hits = [s for s in idx.bans if s.startswith(ref)]
    if len(hits) != 1:
        raise Refused(f"{ref!r} matches {len(hits)} banned pictures")
    b = idx.bans[hits[0]]
    ev = {"type": "unban", "id": det_id("unban", b["id"]), "sha": b["sha"], "follows": b["id"], "by": "owner",
          **auth, "via": via}
    w = Writer({e["id"] for e in idx.events})
    w.add(ev)
    pev = idx.purged.get(b["sha"])
    if pev and pev.get("ban") == b["id"]:
        w.add({"type": "unpurge", "id": det_id("unpurge", b["sha"], pev["id"]), "sha": b["sha"], "by": "owner",
               **auth, "via": via, "follows": pev["id"], "bytes_in_store": store_has(b["sha"])})
    added = list(w.buf)
    w.flush()
    _absorb(added)
    return {"sha": b["sha"], "lifts": b["id"], "unpurged": bool(pev and pev.get("ban") == b["id"])}


def ban_hit(sha: str, hit: dict, *, where: str, detail: str | None = None) -> dict:
    """Record that a ban stopped a picture in the art pipeline (a redraw discarded and re-rolled): the digest shows it."""
    ev = {"type": "ban_hit", "id": det_id("ban_hit", sha, hit["ban"]["id"], where), "sha": sha,
          "ban": hit["ban"]["id"], "banned_sha": hit["ban"]["sha"], "how": hit["how"], "d": hit["d"], "where": where}
    if detail:
        ev["detail"] = detail
    append(ev)
    return ev


def ban_digest(since: str | None = None, idx: "Index | None" = None) -> list[tuple[str, str]]:
    """(ts, line) per ban, unban, ✕ file removal and pipeline ban hit since `since`."""
    out = []
    for e in (idx or cached_index()).events:
        t = e.get("type")
        if t not in ("ban", "unban", "ban_hit") and not (t == "live" and e.get("reason") == "x-delete"):
            continue
        if since and (e.get("ts") or "") < since:
            continue
        m = e.get("mark") or {}
        mk = (f"mark: sheet {m.get('sheet')} row {m.get('row')} at {m.get('at')}" if m else    # purge --ban: no mark
              f"no mark: {e.get('via') or 'art purge'} on {(e.get('said') or e.get('by_card') or e.get('per_ruling') or '')[:60]!r}")
        if t == "ban":
            line = (f"art marks | deleted forever + banned (✕) {e['sha'][:12]} ({e.get('subject') or '?'}) | {mk} | "
                    f"event {str(e.get('id'))[:12]} | undo: art.py unban {e['sha'][:12]} --owner-said \"...\"")
        elif t == "unban":
            line = f"art marks | ban lifted on his words {e['sha'][:12]}: {e.get('said')!r} | event {str(e.get('id'))[:12]}"
        elif t == "ban_hit":
            line = (f"art marks | {e.get('where')} discarded {e['sha'][:12]} - {e.get('how')} match (d={e.get('d')}) "
                    f"of banned {str(e.get('banned_sha'))[:12]}")
        else:
            line = (f"art marks | ✕ removed {str(e.get('prev'))[:12]} from {e['mod'].rsplit('/', 1)[-1]}/{e['rel']} | "
                    f"{mk} | event {str(e.get('id'))[:12]}")
        out.append((e.get("ts") or "", line))
    return out


# ─────────────────────────────────────────── sheet snapshots: stable letters ──
# A sheet's decisions name COLUMN LETTERS; the snapshot maps row -> letter -> {facing: sha}. A rebuild keeps
# every letter on the same set (art_sheet._assign_letters), so what must match between the snapshot the owner
# ruled on and today's is only the letters his decisions actually use.

SHEET_LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz"


def snapshot_by_id(snap_path: Path, snapshot_id: str | None) -> dict | None:
    """The snapshot with this snapshotId: the file on disk, else the newest git revision of it that has it."""
    import subprocess
    snap_path = Path(snap_path)
    if not snapshot_id:
        return None
    if snap_path.is_file():
        cur = json.loads(snap_path.read_text())
        if cur.get("snapshotId") == snapshot_id:
            return cur
    try:
        rel = snap_path.resolve().relative_to(REPO_ROOT).as_posix()
        revs = subprocess.run(["git", "-C", str(REPO_ROOT), "log", "--format=%H", "--", rel],
                              capture_output=True, text=True, check=True).stdout.split()
    except (ValueError, subprocess.CalledProcessError, OSError):
        return None
    for h in revs:
        r = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{h}:{rel}"], capture_output=True, text=True)
        if r.returncode:
            continue
        try:
            s = json.loads(r.stdout)
        except ValueError:
            continue
        if s.get("snapshotId") == snapshot_id:
            return s
    return None


def decision_letters(v: dict) -> set[str]:
    """The column letters one row of a decisions file refers to: its decision, extra-graphic picks, variants."""
    if not isinstance(v, dict):
        return set()
    import decisions_v2 as DV        # schema 2 names letters in slots/pool/reject/retire/assign/asks too
    return {x for x in DV.letters(v) if x in SHEET_LETTERS}


def snapshot_versions(snap_path: Path) -> list[tuple]:
    """[(built datetime, snapshot dict)] for the file on disk and every git revision of it, oldest first."""
    import subprocess
    import datetime as _dt
    snap_path = Path(snap_path)

    def _ts(x):
        try:
            d = _dt.datetime.fromisoformat(str(x).replace("Z", "+00:00"))
        except ValueError:
            return None
        return d if d.tzinfo else d.replace(tzinfo=_dt.timezone.utc)
    docs = []
    if snap_path.is_file():
        docs.append(json.loads(snap_path.read_text()))
    try:
        rel = snap_path.resolve().relative_to(REPO_ROOT).as_posix()
        revs = subprocess.run(["git", "-C", str(REPO_ROOT), "log", "--format=%H", "--", rel],
                              capture_output=True, text=True, check=True).stdout.split()
    except (ValueError, subprocess.CalledProcessError, OSError):
        revs = []
    for h in revs:
        r = subprocess.run(["git", "-C", str(REPO_ROOT), "show", f"{h}:{rel}"], capture_output=True, text=True)
        if r.returncode:
            continue
        try:
            docs.append(json.loads(r.stdout))
        except ValueError:
            continue
    out = [(_ts(d.get("built")), d) for d in docs]
    return sorted((x for x in out if x[0]), key=lambda x: x[0])


def letter_mismatches(decisions: dict, ruled: dict, now: dict) -> list[tuple[str, str]]:
    """(row, letter) pairs whose set differs between the RULED snapshot and NOW, over used letters only.
    A letter the ruled snapshot never had is not checked (nothing was ruled through it)."""
    bad = []
    for row, v in sorted(((decisions or {}).get("decisions") or {}).items()):
        rc = ((ruled.get("rows") or {}).get(row) or {}).get("columns") or {}
        nc = ((now.get("rows") or {}).get(row) or {}).get("columns") or {}
        for l in sorted(decision_letters(v)):
            if l in rc and rc[l] != nc.get(l):
                bad.append((row, l))
    return bad
