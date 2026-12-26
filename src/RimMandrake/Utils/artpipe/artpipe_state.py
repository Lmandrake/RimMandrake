#!/usr/bin/env python3
"""artpipe_state.py — operate on the artpipe state dir (outside git since 2026-10-02).

    python3 artpipe_state.py where                      # resolved state dir + per-dir counts
    python3 artpipe_state.py find korrum Brindeth       # prior art/rulings for a subject, before queuing
    python3 artpipe_state.py collect <job_id> --to src/<Mod>/Textures/.../X_east.png [--dry-run]
    python3 artpipe_state.py collect --from-jobs        # every done job carrying "install_to" not yet collected
    python3 artpipe_state.py migrate --from /mnt/d/Luke/dev/RimMandrake/infrastructure/artpipe [--dry-run]
    python3 artpipe_state.py owner-accepted <job_id> [...] --note "<his words / where he accepted it>"
    python3 artpipe_state.py twins [--decisions REC.json] [--apply --why "<reason>"] [--backup-root DIR]   # done+failed twins

`owner-accepted` moves a failed/ job the owner accepted anyway (an old `failed_canon` the grader got wrong) to
done/: status ok, worker_status owner_accepted, the failed record kept under `failed_record`. Nothing else moves.

`twins [--apply --why "…"]` handles a job filed in BOTH done/ and failed/ (a manual copy instead of a move; old
migrate). Dry run by default: each twin, its failed status, its newest registry `validated` event and the decision.
The rule: done wins over failed when the done copy's artifacts exist (done/<id>.json, done manifest status ok,
_artsrc/<id>/<id>.png no newer than that manifest). Then the failed/ files (and a stray `<id>.manifest.manifest.json`
from a misclaimed manifest) are backed up to <agent storage root>/backups/artpipe_twins_<stamp>/ and MOVED to
<state>/_pruned_twins/<stamp>/failed/ with a provenance line each in PRUNED.jsonl. Anything else is AMBIGUOUS and
left in place; a job with a file in pending/ or active/ is REFUSED. Exit 2 when anything was ambiguous or refused.
`--decisions REC.json` (repeatable) names a committed per-job decision record (`{"jobs": {id: {"decision": …}}}`, e.g.
infrastructure/state/evidence/ARTPIPE_DONE_RECORDS_AUDIT_LOST_PNG.json): a job it rules `purged` or `superseded`
excuses its missing _artsrc PNG (the picture is gone and unwanted, so no copy describes art anyone uses) and its
failed/ copy is pruned the same way; the record path and ruling go into the plan's evidence. Nothing else is excused.

`collect` is how finished art reaches `src/`: the daemon never writes into a
clone (it leaves `<state>/_artsrc/<id>/<id>.png` + `done/<id>.manifest.json`);
a seat runs collect IN ITS OWN CLONE, which installs the PNG at the repo-relative
destination through the art ledger (`artledger.install_file`, reason `artpipe-collect`:
the displaced picture is archived first, and an owner-kept one is never replaced), appends a line to `<state>/collected.jsonl`, and prints the paths
to commit. A job JSON may name its destination in an optional `install_to`
field (repo-relative); otherwise pass `--to`.

`migrate` COPIES an old queue (never deletes from the source) and is safe to
re-run: a job already further along in the destination is left alone, a job
further along in the source replaces the destination's earlier-stage copy
(done/failed > active > pending), and append-only jsonl logs are unioned by
line. Plan: `design/RimMandrake/git_migration_phase5_artpipe_2026-10-02.md`.
Every `_artsrc` file is AUDITED by sha before it is copied (ARTSRC_LEGACY_UNMIGRATED_AUDIT_PURGED): a picture the
art ledger holds purged (owner delete), banned (his ✕) or rejected (an owner redo/reject named those bytes), a job a
`--decisions` record rules purged/superseded, or a job the destination files in `_withdrawn/` only, is NOT copied
(a blind copy resurrects it; the same two job rules hold for the done/failed/pending/active records); a destination file with other bytes is never overwritten (`conflict`); non-render
clutter (hidden paths such as a job's stray .uv-cache/, *.lock) is skipped. `--audit-out FILE.json` writes the per-file verdicts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import state_dir  # noqa: E402
sys.path.append(str(Path(__file__).resolve().parents[1]))
import shared_append  # noqa: E402

STAGE_RANK = {"pending": 0, "active": 1, "done": 2, "failed": 2}
UNION_JSONL = ("registry.jsonl", "throughput.jsonl")
PLAIN_DIRS = ("_artsrc", "_withdrawn", "logs")
SEARCH_DIRS = ("pending", "active", "done", "failed", "_withdrawn")
# art_status.json is a pure render of registry.jsonl (+throughput), so searching it only double-counts.
SEARCH_FILES = ("registry.jsonl",)
# The PRE-MIGRATION artpipe tree (the old Rimworld repo). Its _artsrc holds ~2241
# renders that never moved to the state dir; r31 found wireable art there that
# `find` could not see. Searched by `find` unless --no-legacy.
LEGACY_ROOTS = (Path("/mnt/d/Luke/dev/RimMandrake/infrastructure/artpipe"),)


# ---------------------------------------------------------------- where

def cmd_where(args) -> int:
    root = args.state
    print(f"state dir: {root}  (${state_dir.ENV_VAR}={os.environ.get(state_dir.ENV_VAR, '') or 'unset'})")
    if not root.is_dir():
        print("  MISSING — nothing here to count (an absent dir is not an empty queue)")
        return 1
    for d in (*state_dir.QUEUE_DIRS, *PLAIN_DIRS):
        p = root / d
        if not p.is_dir():
            print(f"  {d:<11} MISSING")
            continue
        jobs = sum(1 for f in p.iterdir() if f.suffix == ".json" and not f.name.endswith(".manifest.json"))
        print(f"  {d:<11} {jobs:>6} job json   {sum(1 for _ in p.iterdir()):>6} entries")
    for f in (*UNION_JSONL, "art_status.json", "collected.jsonl"):
        p = root / f
        print(f"  {f:<17} " + (f"{p.stat().st_size} bytes" if p.is_file() else "absent"))
    return 0


# ---------------------------------------------------------------- find

def _resolver(root: Path):
    """(subject module, World over THIS state dir), or None when the resolver cannot load (said, not silent)."""
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "art"))
        import subject as S
        return S, S.World(artpipe_root=root)
    except Exception as e:                       # noqa: BLE001 — a find must still print its raw hits
        print(f"resolver unavailable ({e.__class__.__name__}: {e}) — raw text hits only")
        return None


def _print_resolved(resolver, term: str, limit: int) -> None:
    """ART_SUBJECT_RESOLVER_1: what subject.py says the term IS and which finished art/canon belongs to it,
    each hit with its confidence. The raw substring scan below it is the older, noisier view."""
    S, w = resolver
    a, c = S.resolve_art(term, w), S.resolve_canon(term, w)
    nb = sum(1 for x in a["columns"] if x["confidence"] == "bound")
    print(f"{term}: resolves to {a['subject']}"
          + (f" (originals {', '.join(a['originals'])})" if a["originals"] else "")
          + f" — {nb} bound, {len(a['columns']) - nb} name-matched; canon "
          + (f"{c['slug']} [{c['match']}, {c['confidence']}]" if c["slug"] else "none"))
    for x in a["columns"][:limit]:
        print(f"  {x['confidence']:12} {x['kind']:6} {x['ref'][:44]:44} {x['evidence']}")
    if len(a["columns"]) > limit:
        print(f"  … {len(a['columns']) - limit} more resolved")
    if not a["columns"]:
        print(f"  none — {S.describe_none(a['searched'])}")


def cmd_find(args) -> int:
    root = state_dir.require(args.state)
    terms = [t.lower() for t in args.terms]
    hits: dict[str, list[str]] = {t: [] for t in terms}
    scanned = 0

    def job_hits(f):
        name = f.name.lower()
        body = ""
        if not args.names_only and f.suffix == ".json" and any(t not in name for t in terms):
            try:
                body = f.read_text(errors="replace").lower()
            except OSError:
                pass
        return [(t, f.name if t in name else f"{f.name} (content)") for t in terms if t in name or t in body]

    # Serial opens of 4,942 job/manifest files at 15 ms per read reproduce the 60 s swale timeout.
    # Match subject.World.job_targets' worker count to overlap opens without opening the whole queue at once.
    with ThreadPoolExecutor(16) as pool:
        for d in SEARCH_DIRS:
            p = root / d
            if not p.is_dir():
                continue
            entries = p.iterdir()
            matches = map(job_hits, entries) if args.names_only else pool.map(job_hits, entries)
            for found in matches:
                scanned += 1
                for t, label in found:
                    hits[t].append(f"{d}/{label}")
    artsrc = root / "_artsrc"
    if artsrc.is_dir():
        for sub in artsrc.iterdir():
            scanned += 1
            for t in terms:
                if t in sub.name.lower():
                    hits[t].append(f"_artsrc/{sub.name}/")
    for fn in SEARCH_FILES:
        p = root / fn
        if not p.is_file():
            continue
        n = {t: 0 for t in terms}
        with p.open(errors="replace") as fh:
            for line in fh:
                low = line.lower()
                for t in terms:
                    if t in low:
                        n[t] += 1
        for t in terms:
            if n[t]:
                hits[t].append(f"{fn}: {n[t]} line(s)")
    legacy_scanned = []
    for lroot in ([] if args.no_legacy else (args.legacy or list(LEGACY_ROOTS))):
        lroot = Path(lroot)
        if not lroot.is_dir():
            print(f"legacy root {lroot}: MISSING (not searched)")
            continue
        legacy_scanned.append(lroot)
        for d in ("_artsrc", *SEARCH_DIRS):
            p = lroot / d
            if not p.is_dir():
                continue
            for f in p.iterdir():
                scanned += 1
                for t in terms:
                    if t in f.name.lower():
                        hits[t].append(f"LEGACY {lroot}/{d}/{f.name}" + ("/" if f.is_dir() else ""))
    print(f"searched {scanned} entries under {root}"
          + "".join(f" + legacy {r}" for r in legacy_scanned))
    resolver = None if args.no_resolve else _resolver(root)
    for t in args.terms:
        if resolver is not None:
            _print_resolved(resolver, t, args.limit)
    for t in terms:
        print(f"{t}: {len(hits[t])} raw text hit(s) (substring of names/bodies; may include false hits)")
        for h in hits[t][: args.limit]:
            print(f"  {h}")
        if len(hits[t]) > args.limit:
            print(f"  … {len(hits[t]) - args.limit} more")
    print("also check Transient/*.decisions.json in the repo for owner rulings on that art")
    return 0


# ---------------------------------------------------------------- collect

def _sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _collected(root: Path) -> set[tuple[str, str]]:
    p = root / "collected.jsonl"
    out = set()
    if p.is_file():
        for line in p.read_text().splitlines():
            try:
                r = json.loads(line)
                out.add((r["job_id"], r["dest"]))
            except (ValueError, KeyError):
                continue
    return out


def _artledger(repo: Path):
    """artledger bound to `repo`'s src/ and ledger (another clone, or a selftest fixture)."""
    os.environ.setdefault("ART_SRC_ROOT", str(repo / "src"))
    os.environ.setdefault("ART_LEDGER_DIR", str(repo / "infrastructure" / "state" / "art"))
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "art"))
    import artledger
    return artledger


def collect_one(root: Path, repo: Path, job_id: str, dest_rel: str, dry_run: bool,
                allow_failed: bool = False) -> Path:
    dest_rel = dest_rel.lstrip("/")
    dest = (repo / dest_rel).resolve()
    if not str(dest).startswith(str((repo / "src").resolve()) + os.sep):
        raise SystemExit(f"collect: {dest_rel} is not under this clone's src/ — refusing")
    png = root / "_artsrc" / job_id / f"{job_id}.png"
    if not png.is_file():
        raise SystemExit(f"collect: no output PNG for {job_id} at {png}")
    if not (root / "done" / f"{job_id}.manifest.json").is_file() and not allow_failed:
        raise SystemExit(f"collect: {job_id} has no done/ manifest (failed or unfinished) — "
                         f"pass --allow-failed to take it anyway")
    if dry_run:
        return dest
    L = _artledger(repo)
    try:                     # the art ledger is the only writer into Textures (ART_VERSION_WRANGLING_1)
        L.install_file(dest, png, reason="artpipe-collect", provenance={"kind": "artpipe", "job": job_id})
    except L.Refused as e:
        raise SystemExit(f"collect: {job_id} -> {dest_rel} REFUSED by the art ledger: {e}")
    rec = {"job_id": job_id, "dest": dest_rel, "sha256": _sha256(dest),
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "clone": str(repo),
           "host": socket.gethostname()}
    shared_append.append(root / "collected.jsonl", json.dumps(rec) + "\n")
    return dest


def cmd_collect(args) -> int:
    root = state_dir.require(args.state)
    repo = args.repo.resolve()
    pairs: list[tuple[str, str]] = []
    if args.from_jobs:
        done = _collected(root)
        for f in sorted((root / "done").glob("*.json")):
            if f.name.endswith(".manifest.json"):
                continue
            try:
                job = json.loads(f.read_text())
            except (OSError, ValueError):
                continue
            # collect_one records the dest with its leading '/' stripped: compare the same form, or an
            # install_to of "/src/..." is never seen as collected and is re-collected on every run (review w94)
            dest = (job.get("install_to") or "").lstrip("/")
            if dest and (job["id"], dest) not in done:
                pairs.append((job["id"], dest))
    else:
        if not args.job_id or not args.to:
            raise SystemExit("collect: give <job_id> --to <repo-relative path>, or --from-jobs")
        pairs.append((args.job_id, args.to))
    written, refused = [], []
    for j, d in pairs:
        try:
            written.append(collect_one(root, repo, j, d, args.dry_run, args.allow_failed))
        except SystemExit as e:
            if not args.from_jobs:
                raise
            # one refused job (owner-kept dest, bad install_to) is never recorded as collected, so
            # aborting here blocked every later job on every run and hid the paths already installed
            refused.append(str(e))
    verb = "would copy" if args.dry_run else "collected"
    print(f"{verb} {len(written)} file(s); commit with explicit paths (the art-ledger shard too):")
    for p in written:
        print(f"  {p.relative_to(repo)}")
    if written and not args.dry_run:
        print(f"  infrastructure/state/art/events/{_artledger(repo).seat()}.jsonl")
    for r in refused:
        print(f"NOT COLLECTED: {r}")
    return 1 if refused else 0


# ---------------------------------------------------------------- migrate

def _same(a: Path, b: Path) -> bool:
    sa, sb = a.stat(), b.stat()
    return sa.st_size == sb.st_size and int(sa.st_mtime) == int(sb.st_mtime)


def _copy(src: Path, dst: Path, dry: bool, stats: dict, key: str) -> bool:
    """True when dst holds (or, dry, would hold) src's bytes; False when src vanished before it was copied."""
    try:
        if dst.exists() and _same(src, dst):
            return True
    except FileNotFoundError:
        if not src.exists():
            stats["vanished_mid_copy"] = stats.get("vanished_mid_copy", 0) + 1
            return False
    if not dry:
        dst.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.copy2(src, dst)
        except FileNotFoundError:  # a live daemon moved it mid-walk; the next run picks it up
            stats["vanished_mid_copy"] = stats.get("vanished_mid_copy", 0) + 1
            return False
    stats[key] = stats.get(key, 0) + 1
    return True


def _where_is(root: Path, name: str) -> tuple[str, int] | None:
    best = None
    for d, r in STAGE_RANK.items():
        if (root / d / name).exists() and (best is None or r > best[1]):
            best = (d, r)
    return best


def _other_terminal(root: Path, job_name: str, d: str) -> bool:
    """True when ROOT already files JOB_NAME in the OTHER terminal stage (done vs failed share a rank). Copying the
    source's record in beside it made a done/failed twin of one job (review w94: 4 of the live queue's 32 twins);
    the destination's own terminal record is the newer truth and is kept."""
    if STAGE_RANK.get(d) != STAGE_RANK["done"]:
        return False
    return any((root / o / job_name).exists() for o in ("done", "failed") if o != d)


ARTSRC_COPY = "migrate"
# verdicts that keep a legacy _artsrc file OUT of the destination; the rest are copied or already there
ARTSRC_EXCLUDED = ("purged", "banned", "rejected", "retired", "withdrawn", "conflict", "clutter")
ARTSRC_CLUTTER = ("CACHEDIR.TAG",)   # plus any hidden path part (.uv-cache/, .uv-python/, .gitkeep) and *.lock


class Screen:
    """What the art ledger says about a sha: purged (latest purge/unpurge is a purge), banned (his ✕, exact or
    near-duplicate), rejected (an owner redo/reject named it). Built from an artledger Index; selftests pass sets."""

    def __init__(self, purged=(), rejected=(), banned=(), banned_fn=None):
        self.purged, self.rejected, self._banned, self._fn = set(purged), set(rejected), set(banned), banned_fn

    def banned(self, sha: str, path: Path | None = None) -> bool:
        return sha in self._banned or bool(self._fn and self._fn(sha, path))

    @classmethod
    def from_ledger(cls, repo: Path) -> "Screen":
        L = _artledger(repo)
        idx = L.Index()

        def banned(h, path):
            # a picture the ledger has never seen has no stored dHash: hand ban_match its bytes, or only an exact-sha
            # ban could match and a re-encode of a ✕'d picture would slip through as a near-duplicate
            if not idx.bans:
                return False
            data = None
            if path is not None and not idx.variants.get(h) and not L.store_has(h):
                data = path.read_bytes()
            return L.ban_match(idx, sha=h, data=data) is not None
        return cls(idx.purged, idx.rejected, banned_fn=banned)


def _withdrawn_only(root: Path, job: str) -> bool:
    """ROOT files JOB in _withdrawn/ and in no queue stage."""
    return (root / "_withdrawn" / f"{job}.json").exists() and _where_is(root, f"{job}.json") is None


def _job_of(rel: Path) -> str:
    return rel.parts[0] if len(rel.parts) > 1 else rel.stem


def artsrc_audit(src: Path, dst: Path, screen: Screen, retired=None) -> list[dict]:
    """One row per file under SRC/_artsrc: {rel, job, sha, verdict, why}. Reads only. Order of precedence: clutter,
    already (identical bytes in DST), conflict (DST holds other bytes), banned, purged, rejected, retired (a
    decision record), withdrawn (DST files the job in _withdrawn/ and in no live stage), else migrate."""
    retired = retired or {}
    rows: list[dict] = []
    base = src / "_artsrc"
    if not base.is_dir():
        return rows
    for dirpath, _dirs, files in os.walk(base):
        for fn in sorted(files):
            s = Path(dirpath) / fn
            rel = s.relative_to(base)
            job = _job_of(rel)
            row = {"rel": rel.as_posix(), "job": job, "sha": "", "verdict": ARTSRC_COPY, "why": ""}
            rows.append(row)
            if fn in ARTSRC_CLUTTER or fn.endswith(".lock") or any(part.startswith(".") for part in rel.parts):
                row.update(verdict="clutter", why="not a render")
                continue
            try:
                row["sha"] = h = _sha256(s)
            except FileNotFoundError:
                row.update(verdict="clutter", why="vanished while audited")
                continue
            d = dst / "_artsrc" / rel
            if d.is_file():
                same = _sha256(d) == h
                row.update(verdict="already" if same else "conflict",
                           why="identical bytes already in the destination" if same
                           else "the destination holds other bytes at this path; never overwritten")
            elif screen.banned(h, s):
                row.update(verdict="banned", why="the art ledger bans this picture (his ✕)")
            elif h in screen.purged:
                row.update(verdict="purged", why="the art ledger's latest purge/unpurge of this sha is a purge")
            elif h in screen.rejected:
                row.update(verdict="rejected", why="an owner redo/reject named these bytes")
            elif job in retired:
                row.update(verdict="retired", why=f"{retired[job]['decision']} in {retired[job]['record']}")
            elif _withdrawn_only(dst, job):
                row.update(verdict="withdrawn", why="the destination files this job only in _withdrawn/")
    return rows


def migrate(src: Path, dst: Path, dry: bool, screen: Screen | None = None, retired=None,
            audit: list | None = None) -> dict:
    """`screen` None = an empty screen (nothing purged): only selftests and a ledger-less fixture pass that.
    `audit`, when a list, receives the _artsrc audit rows."""
    stats: dict = {}
    retired = retired or {}
    rows = artsrc_audit(src, dst, screen or Screen(), retired)
    if audit is not None:
        audit.extend(rows)
    # queue dirs: stage precedence, never regress a job
    for d, rank in STAGE_RANK.items():
        sd = src / d
        if not sd.is_dir():
            continue
        if not dry:
            (dst / d).mkdir(parents=True, exist_ok=True)
        for f in sd.iterdir():
            if not f.is_file():
                continue
            jname = f.name.split(".", 1)[0]
            if jname in retired:                 # every stage: a pending copy would only be rendered again
                stats["skipped_retired_job"] = stats.get("skipped_retired_job", 0) + 1
                continue
            if _withdrawn_only(dst, jname):     # withdrawn there since: copying it back resurrects it
                stats["kept_withdrawn"] = stats.get("kept_withdrawn", 0) + 1
                continue
            if f.name.endswith(".manifest.json") or not f.name.endswith(".json"):
                if f.name.endswith(".manifest.json") and _other_terminal(dst, f.name[:-len(".manifest.json")] + ".json", d):
                    stats["kept_other_terminal"] = stats.get("kept_other_terminal", 0) + 1
                    continue
                _copy(f, dst / d / f.name, dry, stats, f"{d}/other")
                continue
            here = _where_is(dst, f.name)
            if here is not None and here[1] > rank:
                stats["kept_further_along"] = stats.get("kept_further_along", 0) + 1
                continue
            if _other_terminal(dst, f.name, d):
                stats["kept_other_terminal"] = stats.get("kept_other_terminal", 0) + 1
                continue
            if not _copy(f, dst / d / f.name, dry, stats, f"{d}/jobs"):
                continue                # never drop dst's earlier-stage copy for a job that did not arrive
            if here is not None and here[1] < rank:
                stats["advanced"] = stats.get("advanced", 0) + 1
                if not dry:
                    (dst / here[0] / f.name).unlink(missing_ok=True)
    # _artsrc: only what the audit clears, never over other bytes
    for r in rows:
        if r["verdict"] == ARTSRC_COPY:
            _copy(src / "_artsrc" / r["rel"], dst / "_artsrc" / r["rel"], dry, stats, "_artsrc")
        else:
            k = f"_artsrc_{r['verdict']}"
            stats[k] = stats.get(k, 0) + 1
    # other plain trees
    for d in PLAIN_DIRS:
        if d == "_artsrc":
            continue
        sd = src / d
        if not sd.is_dir():
            continue
        for dirpath, _dirs, files in os.walk(sd):
            for fn in files:
                s = Path(dirpath) / fn
                _copy(s, dst / s.relative_to(src), dry, stats, d)
    # top-level files
    for f in src.iterdir():
        if not f.is_file():
            continue
        if f.name in UNION_JSONL:
            t = dst / f.name
            have = set(t.read_text(errors="replace").splitlines()) if t.exists() else set()
            new = [ln for ln in f.read_text(errors="replace").splitlines() if ln and ln not in have]
            if new:
                stats[f.name] = len(new)
                if not dry:
                    shared_append.append(t, "".join(ln + "\n" for ln in new))
        elif f.name.endswith(".lock"):
            continue
        elif f.name.startswith("daemon_run_") or f.name.startswith("art_status."):
            t = dst / f.name
            if not t.exists() or f.stat().st_mtime > t.stat().st_mtime:
                _copy(f, t, dry, stats, "top")
    return stats


def cmd_migrate(args) -> int:
    src = args.src.resolve()
    if not (src / "done").is_dir():
        raise SystemExit(f"migrate: {src} has no done/ — not an artpipe queue")
    dst = args.state
    if dst.resolve() == src:
        raise SystemExit("migrate: source and state dir are the same")
    screen = Screen() if args.no_ledger else Screen.from_ledger(args.repo)
    rows: list = []
    stats = migrate(src, dst, args.dry_run, screen, load_decisions(args.decisions), rows)
    if args.audit_out:
        args.audit_out.parent.mkdir(parents=True, exist_ok=True)
        args.audit_out.write_text(json.dumps({
            "source": str(src), "dest": str(dst), "dry_run": bool(args.dry_run),
            "decisions": [str(p) for p in args.decisions or []],
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "stats": stats,
            "rows": [[r["rel"], r["sha"], r["verdict"]] for r in rows]}, indent=0) + "\n")
    print(("DRY RUN " if args.dry_run else "") + f"migrate {src} -> {dst}")
    for k in sorted(stats):
        print(f"  {k}: {stats[k]}")
    if not stats:
        print("  nothing to do (already in sync)")
    return 0


# ---------------------------------------------------------------- owner-accepted

def owner_accept(root: Path, job_id: str, note: str) -> Path:
    """failed/<id>.json + .manifest.json -> done/, the manifest marked owner_accepted. Refuses rather than overwrite."""
    fj, fm = root / "failed" / f"{job_id}.json", root / "failed" / f"{job_id}.manifest.json"
    dj, dm = root / "done" / f"{job_id}.json", root / "done" / f"{job_id}.manifest.json"
    if not (fj.is_file() and fm.is_file()):
        raise SystemExit(f"owner-accepted: {job_id} has no failed/ job + manifest")
    if dj.exists() or dm.exists():
        raise SystemExit(f"owner-accepted: {job_id} already has a done/ record — refusing to overwrite")
    m = json.loads(fm.read_text())
    m["failed_record"] = {k: m.get(k) for k in ("status", "worker_status", "note")}
    m.update(status="ok", worker_status="owner_accepted", note=f"owner accepted: {note}",
             owner_accepted={"note": note, "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
    dm.parent.mkdir(parents=True, exist_ok=True)
    tmp = dm.with_name(dm.name + ".tmp")
    tmp.write_text(json.dumps(m, indent=1))
    os.replace(tmp, dm)
    shutil.move(str(fj), str(dj))
    fm.unlink()
    return dm


def cmd_owner_accepted(args) -> int:
    for j in args.job_ids:
        print(f"owner-accepted: {j} -> {owner_accept(args.state, j, args.note)}")
    return 0


# ---------------------------------------------------------------- twins

PRUNED_DIR = "_pruned_twins"
PNG_AFTER_DONE_SLACK_S = 300   # the PNG is written before its done manifest; much newer means a later run rewrote it


def _twin_id(name: str) -> tuple[str, str] | None:
    """failed/ file name -> (job id it belongs to, kind). A `<X>.manifest.manifest.json` is the manifest of a bogus job
    `<X>.manifest` (a failed/ manifest that reached pending/ and was claimed as a job: bad_job_file), so it is X's."""
    if not name.endswith(".json"):
        return None
    for suf, kind in ((".manifest.manifest.json", "stray"), (".manifest.json", "manifest"), (".json", "job")):
        if name.endswith(suf):
            return name[:-len(suf)], kind
    return None


def _last_validated(root: Path) -> dict:
    """job id -> (ts, verdict) of its newest registry `validated` event (read only; artreg is the sole writer)."""
    out: dict = {}
    p = root / "registry.jsonl"
    if p.is_file():
        for line in p.read_text(errors="replace").splitlines():
            if '"validated"' not in line:
                continue
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if r.get("event") == "validated" and r.get("job_id"):
                if r.get("ts", 0) >= out.get(r["job_id"], (0, None))[0]:
                    out[r["job_id"]] = (r.get("ts", 0), r.get("verdict"))
    return out


def _manifest(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return None


def _stored_pictures(ids) -> dict:
    """job id -> shas of its `artpipe` variant events in the art ledger, only for jobs whose every ledgered picture
    is in the art store (the store is content-addressed, so the bytes are the job's picture). Reads only."""
    if not ids:
        return {}
    L = _artledger(state_dir.REPO_ROOT)
    want, shas = set(ids), {}
    for ev in L.read_events():
        if ev.get("type") == "variant" and ev.get("kind") == "artpipe" and ev.get("job") in want and ev.get("sha"):
            shas.setdefault(ev["job"], set()).add(ev["sha"])
    return {j: sorted(s) for j, s in shas.items() if all(L.store_has(h) for h in s)}


RETIRED_DECISIONS = ("purged", "superseded")


def load_decisions(paths) -> dict:
    """job id -> {"decision", "why", "record"} for every job a decision record rules purged or superseded."""
    out: dict = {}
    for p in paths or []:
        doc = json.loads(Path(p).read_text())
        jobs = doc.get("jobs") if isinstance(doc, dict) else None
        if not isinstance(jobs, dict):
            raise SystemExit(f"twins: {p} has no \"jobs\" object — not a decision record")
        for jid, d in jobs.items():
            if isinstance(d, dict) and d.get("decision") in RETIRED_DECISIONS:
                out[jid] = {"decision": d["decision"], "why": d.get("why", ""), "record": str(p)}
    return out


def twins_plan(root: Path, stored=None, retired=None) -> list[dict]:
    """Every job filed in BOTH done/ and failed/, with the decision. Reads only.

    KEEP_DONE (its failed/ files are pruned) only when the done copy's artifacts exist: done/<id>.json, a done
    manifest with status ok, and _artsrc/<id>/<id>.png no newer than that manifest (a newer PNG was rewritten by a
    later failed run, so the done record no longer describes the picture on disk). A missing _artsrc PNG is
    excused only when the art ledger records the job's picture and the art store holds every one of its bytes
    (`stored`: job id -> shas; default `_stored_pictures`); the plan names those shas as the evidence. Anything
    else is AMBIGUOUS and left alone; a job with any file in pending/ or active/ is REFUSED, never touched.
    `retired` (job id -> decision, from `load_decisions`) excuses a missing PNG for a job ruled purged/superseded."""
    retired = retired or {}
    done, failed = root / "done", root / "failed"
    by_id: dict = {}
    for f in sorted(failed.iterdir()) if failed.is_dir() else []:
        t = _twin_id(f.name) if f.is_file() else None
        if t:
            by_id.setdefault(t[0], []).append((f, t[1]))
    lv = _last_validated(root)
    if stored is None:
        stored = _stored_pictures([j for j in by_id if not (root / "_artsrc" / j / f"{j}.png").is_file()])
    plan = []
    for jid, files in sorted(by_id.items()):
        dj, dm = done / f"{jid}.json", done / f"{jid}.manifest.json"
        if not (dj.exists() or dm.exists()):
            continue                                   # failed only: not a twin
        busy = [f"{d}/{n}" for d in ("pending", "active")
                for n in (f"{jid}.json", f"{jid}.manifest.json", f"{jid}.manifest.manifest.json")
                if (root / d / n).exists()]
        png = root / "_artsrc" / jid / f"{jid}.png"
        m = _manifest(dm) if dm.is_file() else None
        fm = next((_manifest(f) for f, k in files if k == "manifest"), None)
        why, evidence = [], None
        if busy:
            decision, why = "REFUSED", [f"live in {', '.join(busy)}"]
        else:
            if not dj.is_file():
                why.append("no done/ job json")
            if not m or m.get("status") != "ok":
                why.append(f"done manifest status {m.get('status') if m else 'unreadable/absent'!r}")
            if not png.is_file():
                if stored.get(jid):
                    evidence = {"artstore": list(stored[jid])}
                elif jid in retired:
                    evidence = {"retired": retired[jid]}
                else:
                    why.append("no _artsrc PNG (and the art store holds no ledgered picture of this job)")
            elif dm.is_file() and png.stat().st_mtime > dm.stat().st_mtime + PNG_AFTER_DONE_SLACK_S:
                why.append("PNG newer than the done manifest (rewritten by a later run)")
            if fm and fm.get("status") == "ok":
                why.append("failed/ manifest says ok")
            decision = "AMBIGUOUS" if why else "KEEP_DONE"
        plan.append({"id": jid, "decision": decision, "why": why, "evidence": evidence,
                     "prune": [f"failed/{f.name}" for f, _ in files] if decision == "KEEP_DONE" else [],
                     "failed_files": [f"failed/{f.name}" for f, _ in files],
                     "failed_status": (fm or {}).get("worker_status"),
                     "last_validated": lv.get(jid)})
    return plan


def twins_apply(root: Path, plan: list[dict], backup_root: Path, why: str, stamp: str | None = None) -> dict:
    """Back up every pruned file and its done counterpart under BACKUP_ROOT, then MOVE (never delete) each pruned
    failed/ file to <state>/_pruned_twins/<stamp>/failed/, one provenance line per file in PRUNED.jsonl there."""
    stamp = stamp or time.strftime("%Y%m%dT%H%M%SZ", time.gmtime())
    for bad in (Path.home() / "dev", state_dir.REPO_ROOT, root):
        try:
            backup_root.resolve().relative_to(bad.resolve())
            raise SystemExit(f"twins: backup root {backup_root} is under {bad} — refusing")
        except ValueError:
            pass
    bdir = backup_root / f"artpipe_twins_{stamp}"
    pdir = root / PRUNED_DIR / stamp
    todo = [p for p in plan if p["decision"] == "KEEP_DONE"]
    for p in todo:                                    # backup first, all of it, before anything moves
        for rel in p["prune"] + [f"done/{p['id']}.json", f"done/{p['id']}.manifest.json"]:
            s = root / rel
            if s.is_file():
                (bdir / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(s, bdir / rel)
                if _sha256(s) != _sha256(bdir / rel):
                    raise SystemExit(f"twins: backup of {rel} does not match — nothing moved")
    (pdir / "failed").mkdir(parents=True, exist_ok=True)
    moved = 0
    with (pdir / "PRUNED.jsonl").open("a") as log:
        for p in todo:
            for rel in p["prune"]:
                s, d = root / rel, pdir / rel
                sha = _sha256(s)
                shutil.move(str(s), str(d))
                moved += 1
                log.write(json.dumps({"id": p["id"], "file": rel, "to": str(d.relative_to(root)), "sha256": sha,
                                      "kept": [f"done/{p['id']}.json", f"done/{p['id']}.manifest.json"],
                                      "rule": "done wins over failed when the done copy's artifacts exist",
                                      "evidence": p.get("evidence"),
                                      "failed_status": p["failed_status"], "last_validated": p["last_validated"],
                                      "backup": str(bdir / rel), "why": why, "tool": "artpipe_state.py twins",
                                      "host": socket.gethostname(),
                                      "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}) + "\n")
    return {"ids": len(todo), "moved": moved, "pruned_dir": pdir, "backup": bdir}


def _default_backup_root() -> Path:
    """<agent storage root>/backups, from Lodestar's agent_storage.py (never guessed)."""
    import subprocess
    tool = Path.home() / "dev" / "Lodestar" / "bin" / "lib" / "agent_storage.py"
    if not tool.is_file():
        raise SystemExit(f"twins: {tool} not found — pass --backup-root")
    out = subprocess.run([sys.executable, str(tool)], capture_output=True, text=True, timeout=60).stdout.strip()
    if not out:
        raise SystemExit("twins: agent_storage.py printed no root — pass --backup-root")
    return Path(out.splitlines()[-1]) / "backups"


def cmd_twins(args) -> int:
    root = state_dir.require(args.state)
    retired = load_decisions(args.decisions)
    plan = twins_plan(root, retired=retired)
    from collections import Counter
    for p in plan:
        lv = p["last_validated"]
        lvs = f"{time.strftime('%Y-%m-%d', time.gmtime(lv[0]))} {lv[1]}" if lv else "none"
        print(f"  {p['decision']:<9} {p['id']:<44} failed={p['failed_status'] or '-':<16} last_validated={lvs:<16} "
              f"{', '.join(p['failed_files'])}" + (f"  [{'; '.join(p['why'])}]" if p["why"] else "")
              + (f"  (no _artsrc PNG; art store holds {', '.join(h[:12] for h in p['evidence']['artstore'])})"
                 if (p.get("evidence") or {}).get("artstore") else "")
              + (f"  (no _artsrc PNG; ruled {p['evidence']['retired']['decision']} in {p['evidence']['retired']['record']})"
                 if (p.get("evidence") or {}).get("retired") else ""))
    c = Counter(p["decision"] for p in plan)
    nfiles = sum(len(p["prune"]) for p in plan)
    print(f"twins: {len(plan)} ids ({dict(c)}); {nfiles} failed/ file(s) to prune")
    if not args.apply:
        print("DRY RUN — nothing moved; --apply --why \"…\" moves the KEEP_DONE failed/ files")
        return 0 if c["AMBIGUOUS"] + c["REFUSED"] == 0 else 2
    if not args.why:
        raise SystemExit("twins --apply: give --why (it goes into every provenance line)")
    res = twins_apply(root, plan, args.backup_root or _default_backup_root(), args.why)
    print(f"APPLIED: {res['moved']} file(s) of {res['ids']} ids moved to {res['pruned_dir']} "
          f"(PRUNED.jsonl); backup {res['backup']}")
    left = [p for p in twins_plan(root, retired=retired) if p["decision"] == "KEEP_DONE"]
    print(f"re-scan: {len(left)} prunable twin(s) left")
    return 1 if left else (0 if c["AMBIGUOUS"] + c["REFUSED"] == 0 else 2)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--state", type=Path, default=state_dir.STATE_ROOT,
                    help=f"state dir (default: resolved, now {state_dir.STATE_ROOT})")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("where")
    f = sub.add_parser("find")
    f.add_argument("terms", nargs="+")
    f.add_argument("--names-only", action="store_true", help="skip reading job JSON bodies")
    f.add_argument("--limit", type=int, default=15)
    f.add_argument("--legacy", type=Path, action="append",
                   help="pre-migration artpipe root to also search by name (default: LEGACY_ROOTS)")
    f.add_argument("--no-legacy", action="store_true")
    f.add_argument("--no-resolve", action="store_true", help="skip the subject.py resolution; raw substring hits only")
    c = sub.add_parser("collect")
    c.add_argument("job_id", nargs="?")
    c.add_argument("--to", help="repo-relative destination under src/")
    c.add_argument("--from-jobs", action="store_true")
    c.add_argument("--repo", type=Path, default=state_dir.REPO_ROOT,
                   help="the clone to copy into (default: the clone this script lives in)")
    c.add_argument("--allow-failed", action="store_true")
    c.add_argument("--dry-run", action="store_true")
    m = sub.add_parser("migrate")
    m.add_argument("--from", dest="src", type=Path, required=True)
    m.add_argument("--dry-run", action="store_true")
    m.add_argument("--decisions", type=Path, action="append",
                   help="per-job decision record; purged/superseded jobs are not migrated")
    m.add_argument("--audit-out", type=Path, help="write the per-file _artsrc audit (rel, sha, verdict) here")
    m.add_argument("--repo", type=Path, default=state_dir.REPO_ROOT, help="clone whose art ledger screens _artsrc")
    m.add_argument("--no-ledger", action="store_true",
                   help="screen nothing (a fixture with no art ledger); a real migrate never passes this")
    oa = sub.add_parser("owner-accepted", help="move failed/ jobs the owner accepted anyway to done/")
    oa.add_argument("job_ids", nargs="+")
    oa.add_argument("--note", required=True, help="his words, or where/when he accepted it")
    tw = sub.add_parser("twins", help="report (default) or --apply-prune jobs filed in both done/ and failed/")
    tw.add_argument("--apply", action="store_true")
    tw.add_argument("--decisions", type=Path, action="append",
                    help="per-job decision record; purged/superseded jobs excuse a missing PNG")
    tw.add_argument("--why", help="required with --apply: the reason, written into every provenance line")
    tw.add_argument("--backup-root", type=Path, help="default: <agent storage root>/backups (agent_storage.py)")
    args = ap.parse_args(argv)
    return {"where": cmd_where, "find": cmd_find, "collect": cmd_collect, "migrate": cmd_migrate,
            "owner-accepted": cmd_owner_accepted, "twins": cmd_twins}[args.cmd](args)


if __name__ == "__main__":
    sys.exit(main())
