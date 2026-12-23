#!/usr/bin/env python3
"""Acceptance selftest for RIMMANDRAKE_PROFILE_SCRATCH_REAPER_COST_DOUBLED_IN_A_WEEK.

Boundary page: design/specs/2026-12-12-reaper-work-bounds/boundary.md.
Proves on made trees of N folders (comparing small N vs large N) that:
  1. ledger-shards-read-once-per-pass: unchanged ledger shards are read once regardless of N or
     CORPUS_REFRESH_S refreshes, expired closed/handoff files are not opened, and new mid-run mentions still hold.
  2. unchanged-folders-skipped-on-second-pass: on a second pass when nothing touched N folders,
     whole-tree Tree walks and non-clone .seat-tmp subdir descents do not grow with N; aging a dirty/unpushed clone
     still re-walks, bundles, archives and deletes it.
  3. orphan-bundles-skip-unchanged-between-passes: on a second pass over N UNLANDED + N UNJUDGED orphan bundles
     when origin/main did not touch their unlanded paths, git log and tar content reads do not grow with N;
     landing one file on origin/main re-judges and prunes only that bundle.
  4. already-held-clones-skip-git-state: an old clone held by a ledger mention skips clone_state(), while an
     unheld dirty clone still runs clone_state() and archives.
"""
import contextlib
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import orphan_bundles as OB  # noqa: E402
import scratch_reap as R  # noqa: E402

FAILS: list[str] = []


def check(cond: bool, msg: str):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def git(cwd: Path | str, *args: str) -> str:
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    env.update(GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t",
               GIT_COMMITTER_NAME="t", GIT_COMMITTER_EMAIL="t@t",
               GIT_CONFIG_GLOBAL="/dev/null")
    return subprocess.run(["git", "-C", str(cwd), *args], check=True, capture_output=True, text=True, env=env).stdout


@contextlib.contextmanager
def env_override(**updates):
    saved = {k: os.environ.get(k) for k in updates}
    for k, v in updates.items():
        if v is None:
            os.environ.pop(k, None)
        else:
            os.environ[k] = str(v)
    try:
        yield
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def age_tree(root: Path, age_s: float):
    ts = time.time() - age_s
    for dp, dns, fns in os.walk(root, topdown=False):
        for n in fns + dns:
            with contextlib.suppress(OSError):
                os.utime(os.path.join(dp, n), (ts, ts))
    os.utime(root, (ts, ts))


def make_origin(td: Path) -> tuple[Path, Path]:
    origin = td / "origin.git"
    git(td, "init", "-q", "--bare", "-b", "main", str(origin))
    seed = td / "seed"
    git(td, "clone", "-q", str(origin), str(seed))
    (seed / "base.txt").write_text("base\n")
    (seed / ".gitignore").write_text("*.ignored\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-q", "-m", "base")
    git(seed, "push", "-q", "origin", "HEAD:main")
    return origin, seed


def make_corpus(td: Path, now: float) -> Path:
    corpus = td / "corpus"
    st = corpus / "infrastructure" / "state"
    for d in (st / "ledger" / "events", st / "items" / "closed", st / "handoffs"):
        d.mkdir(parents=True, exist_ok=True)
    (st / "canon.yml").write_text("start_savegame: none.rws\n")
    recent_ts = dt.datetime.fromtimestamp(now - 3600, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    old_ts = dt.datetime.fromtimestamp(now - 30 * 86400, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    shard1 = st / "ledger" / "events" / "BENCH.jsonl"
    shard2 = st / "ledger" / "events" / "OLD.jsonl"
    shard1.write_text(
        json.dumps({"seat": "BENCH", "event": "file", "id": "ITEM_OPEN", "ts": recent_ts}) + "\n"
        + json.dumps({"seat": "BENCH", "event": "note", "id": "ITEM_OPEN", "ts": old_ts, "text": "old noise"}) + "\n"
    )
    shard2.write_text(
        json.dumps({"seat": "OLD", "event": "close", "id": "ITEM_CLOSED_OLD", "ts": old_ts}) + "\n"
    )
    os.utime(shard2, (now - 30 * 86400, now - 30 * 86400))
    # Expired closed items & handoffs (> 7 days old): should not be opened at all
    for i in range(10):
        cf = st / "items" / "closed" / f"EXPIRED_CLOSED_{i}.md"
        cf.write_text(f"closed item {i}\n")
        os.utime(cf, (now - 20 * 86400, now - 20 * 86400))
        hf = st / "handoffs" / f"EXPIRED_HANDOFF_{i}.md"
        hf.write_text(f"old handoff {i}\n")
        os.utime(hf, (now - 20 * 86400, now - 20 * 86400))
    # Fresh closed item & handoff (< 7 days old): positive control that counting_open intercepts .md reads
    fc = st / "items" / "closed" / "FRESH_CLOSED.md"
    fc.write_text("recent closed item\n")
    os.utime(fc, (now - 3600, now - 3600))
    fh = st / "handoffs" / "FRESH_HANDOFF.md"
    fh.write_text("recent handoff\n")
    os.utime(fh, (now - 3600, now - 3600))
    return corpus


def t_ledger_shards_read_once_per_pass():
    now = time.time()
    counts_by_n = {}
    fresh_by_n = {}
    expired_opens = 0
    for n in (4, 20):
        with tempfile.TemporaryDirectory(prefix=f"selftest_wb_ledger_{n}_") as tds:
            td = Path(tds)
            corpus = make_corpus(td, now)
            shard1 = str(corpus / "infrastructure/state/ledger/events/BENCH.jsonl")
            shard2 = str(corpus / "infrastructure/state/ledger/events/OLD.jsonl")
            fresh_closed = str(corpus / "infrastructure/state/items/closed/FRESH_CLOSED.md")
            fresh_handoff = str(corpus / "infrastructure/state/handoffs/FRESH_HANDOFF.md")
            opened_shards: list[str] = []
            opened_fresh: list[str] = []
            opened_expired: list[str] = []
            real_open = open

            def counting_open(f, *a, **kw):
                sf = str(f)
                if sf in (shard1, shard2):
                    opened_shards.append(sf)
                elif sf in (fresh_closed, fresh_handoff):
                    opened_fresh.append(sf)
                elif "EXPIRED_CLOSED_" in sf or "EXPIRED_HANDOFF_" in sf:
                    opened_expired.append(sf)
                return real_open(f, *a, **kw)

            with env_override(SCRATCH_REAP_CORPUS=str(corpus), SCRATCH_REAP_ROOTS=str(td / "roots"),
                              SCRATCH_REAP_SCAN=str(td / "roots"), SCRATCH_REAP_STATE=str(td / "state"),
                              SCRATCH_REAP_TMP="", SCRATCH_REAP_TRANSCRIPTS=str(td / "tr")):
                (td / "roots").mkdir()
                (td / "state").mkdir()
                (td / "tr").mkdir()
                R._CORPUS = R._VOCAB = R._ENDED = R._LAST = None
                if hasattr(R, "_reset_corpus_cache"):
                    R._reset_corpus_cache()
                R.open = counting_open
                real_live = R.Live
                real_borrows = R.Borrows
                R.Live = lambda t: type("L", (), {"taken": t, "blind": [], "other_uid": 0, "users": lambda self, p: []})()
                R.Borrows = lambda: type("B", (), {"taken": now, "hold": [], "blind": [], "of": lambda self, p: []})()
                try:
                    ctx = R.Ctx(now)
                    for i in range(n):
                        # Simulate refresh after CORPUS_REFRESH_S on every folder (as happens during long --apply)
                        R._CORPUS_AT = time.time() - R.CORPUS_REFRESH_S - 10
                        ctx.refresh()
                        R.ledger_mentions(td / "roots" / "S" / f"clone_{i}", "clone", now)
                    counts_by_n[n] = (opened_shards.count(shard1), opened_shards.count(shard2))
                    fresh_by_n[n] = (opened_fresh.count(fresh_closed), opened_fresh.count(fresh_handoff))
                    expired_opens += len(opened_expired)

                    # Safety check: appending a new mention mid-run MUST be seen after refresh
                    new_clone = td / "roots" / "S" / "newly_reserved"
                    recent_ts = dt.datetime.fromtimestamp(now - 60, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
                    with real_open(shard1, "a", encoding="utf-8") as fh:
                        fh.write(json.dumps({
                            "seat": "BENCH", "event": "note", "id": "ITEM_OPEN",
                            "ts": recent_ts, "text": f"holding {new_clone}",
                        }) + "\n")
                    R._CORPUS_AT = time.time() - R.CORPUS_REFRESH_S - 10
                    ctx.refresh()
                    hits = R.ledger_mentions(new_clone, "clone", now)
                    if n == 4:
                        check(bool(hits),
                              "ledger-shards-read-once-per-pass: newly appended mid-run ledger mention still holds")
                finally:
                    del R.open
                    R.Live, R.Borrows = real_live, real_borrows
                    R._CORPUS = R._VOCAB = R._ENDED = R._LAST = None
                    if hasattr(R, "_reset_corpus_cache"):
                        R._reset_corpus_cache()

    check(counts_by_n[4] == (1, 1) and counts_by_n[20] == (1, 1),
          f"ledger-shards-read-once-per-pass: unchanged shard reads stay 1 for N=4 and N=20 (got {counts_by_n})")
    check(fresh_by_n[4] == (1, 1) and fresh_by_n[20] == (1, 1) and expired_opens == 0,
          f"ledger-shards-read-once-per-pass: fresh closed/handoff files are read once while expired ones are never opened "
          f"(fresh={fresh_by_n}, expired={expired_opens})")


def t_unchanged_folders_skipped_on_second_pass():
    now = time.time()
    pass1_walks = {}
    pass1_nonclone_scans = {}
    pass2_walks = {}
    pass2_nonclone_scans = {}
    real_ctime = R.CTIME_COUNTS
    R.CTIME_COUNTS = False
    try:
        for n in (4, 20):
            with tempfile.TemporaryDirectory(prefix=f"selftest_wb_tree_{n}_") as tds:
                td = Path(tds)
                origin, _ = make_origin(td)
                corpus = make_corpus(td, now)
                seat_tmp = td / ".seat-tmp"
                seat = seat_tmp / "S"
                sess_parent = seat / "claude-1000" / "proj"
                sess_parent.mkdir(parents=True)
                state = td / "state"
                state.mkdir()
                archive = td / "archive"
                archive.mkdir()
                (td / "tr").mkdir()

                clones = []
                for i in range(n):
                    c = seat / f"young_clone_{i}"
                    git(td, "clone", "-q", str(origin), str(c))
                    clones.append(c)
                    sdir = sess_parent / str(uuid.uuid4())
                    sdir.mkdir()
                    (sdir / "note.txt").write_text("hi\n")
                    nc = seat / f"old_nonclone_{i}"
                    (nc / "sub").mkdir(parents=True)
                    (nc / "sub" / "f.txt").write_text("junk\n")
                    age_tree(nc, 48 * 3600)

                with env_override(SCRATCH_REAP_ROOTS=str(seat_tmp), SCRATCH_REAP_SCAN=str(seat_tmp),
                                  SCRATCH_REAP_CORPUS=str(corpus), SCRATCH_REAP_STATE=str(state),
                                  SCRATCH_REAP_MIRRORS=str(origin), SCRATCH_REAP_TMP="",
                                  SCRATCH_REAP_RM_SCRATCH=str(td / "rm_scratch"),
                                  SCRATCH_REAP_TRANSCRIPTS=str(td / "tr"),
                                  SCRATCH_REAP_PROTECTED=str(td / "protected"),
                                  LEFTOVERS_ARCHIVE_ROOT=str(archive)):
                    real_live, real_pool = R.Live, R.pool_measures
                    R.Live = lambda t: type("L", (), {"taken": t, "blind": [], "other_uid": 0, "users": lambda self, p: []})()
                    R.pool_measures = lambda: {"pool_clones": 0, "pool_clones_cap": 16, "pool_gb": 0.0, "pool_floor_margin_gb": 100.0}
                    try:
                        orig_tree = R.Tree
                        orig_scandir = R.os.scandir

                        def counted_main():
                            """R.main(['--apply']) -> (rc, Tree walks, scandirs inside old_nonclone_*)."""
                            tree_calls: list[str] = []
                            nonclone_scans: list[str] = []

                            def counting_tree(d, *a, **kw):
                                tree_calls.append(str(d))
                                return orig_tree(d, *a, **kw)

                            def counting_scandir(p, *a, **kw):
                                sp = str(p)
                                if "old_nonclone_" in sp:
                                    nonclone_scans.append(sp)
                                return orig_scandir(p, *a, **kw)

                            R.Tree = counting_tree
                            R.os.scandir = counting_scandir
                            try:
                                rc = R.main(["--apply"])
                            finally:
                                R.Tree = orig_tree
                                R.os.scandir = orig_scandir
                            return rc, len(tree_calls), len(nonclone_scans)

                        survivors = [seat / f"old_nonclone_{i}" for i in range(n)]

                        # Pass 1: cold cache; populates it. Counters here are the positive control: the same
                        # counters must read > 0 (and grow with N) when nothing is cached, or a pass-2 zero proves nothing.
                        if hasattr(R, "_reset_walk_cache"):
                            R._reset_walk_cache()
                        rc1, pass1_walks[n], pass1_nonclone_scans[n] = counted_main()
                        if n == 4:
                            check(rc1 == 0, f"unchanged-folders-skipped-on-second-pass: pass 1 exits 0 (rc={rc1})")
                        check(all(x.is_dir() for x in survivors),
                              f"unchanged-folders-skipped-on-second-pass: N={n} old non-clone dirs survive pass 1 "
                              f"(missing={[x.name for x in survivors if not x.is_dir()]})")

                        # Pass 2: nothing touched; reset in-memory cache so pass 2 proves disk reload works across runs
                        if hasattr(R, "_reset_walk_cache"):
                            R._reset_walk_cache()
                        rc2, pass2_walks[n], pass2_nonclone_scans[n] = counted_main()
                        check(all(x.is_dir() for x in survivors),
                              f"unchanged-folders-skipped-on-second-pass: N={n} old non-clone dirs survive pass 2")
                        if n == 4:
                            check(rc2 == 0, f"unchanged-folders-skipped-on-second-pass: pass 2 exits 0 (rc={rc2})")

                        # Positive control, touched tree: new content in ONE old non-clone dir must be rescanned in pass 3
                        # (and not the other N-1), so the pass-2 zero is the cache's doing, not a blind counter.
                        if n == 4:
                            if hasattr(R, "_reset_walk_cache"):
                                R._reset_walk_cache()
                            (survivors[0] / "fresh.txt").write_text("touched\n")
                            _, _, touched_scans = counted_main()
                            check(touched_scans > 0 and all(x.is_dir() for x in survivors),
                                  "unchanged-folders-skipped-on-second-pass: a touched old non-clone dir is scanned again "
                                  f"(scandirs={touched_scans})")

                        # Safety check (on N=4): modify + age one clone past TTL -> must be re-walked, archived, deleted
                        if n == 4:
                            target = clones[0]
                            (target / "precious.txt").write_text("unique work\n")
                            git(target, "add", "precious.txt")
                            git(target, "commit", "-q", "-m", "unique commit")
                            (target / "dirty.txt").write_text("dirty work\n")
                            age_tree(target, 30 * 3600)
                            if hasattr(R, "_reset_walk_cache"):
                                R._reset_walk_cache()
                            rc3 = R.main(["--apply"])
                            archived_bundles = list(archive.rglob("clone.bundle"))
                            archived_dirty = list(archive.rglob("dirty.tar.gz"))
                            check(rc3 == 0 and not target.exists() and len(archived_bundles) == 1 and len(archived_dirty) == 1,
                                  "unchanged-folders-skipped-on-second-pass: aged dirty+unpushed clone is re-walked, "
                                  f"bundled+archived, and deleted (rc={rc3}, exists={target.exists()}, "
                                  f"bundles={len(archived_bundles)}, dirty={len(archived_dirty)})")
                    finally:
                        R.Live, R.pool_measures = real_live, real_pool
                        if hasattr(R, "_reset_walk_cache"):
                            R._reset_walk_cache()
    finally:
        R.CTIME_COUNTS = real_ctime

    check(0 < pass1_walks[4] < pass1_walks[20],
          f"unchanged-folders-skipped-on-second-pass: cold pass-1 Tree walks are > 0 and grow with N (got {pass1_walks})")
    check(0 < pass1_nonclone_scans[4] < pass1_nonclone_scans[20],
          f"unchanged-folders-skipped-on-second-pass: cold pass-1 old non-clone scans are > 0 and grow with N "
          f"(got {pass1_nonclone_scans})")
    check(pass2_walks[4] == pass2_walks[20] and pass2_walks[20] == 0,
          f"unchanged-folders-skipped-on-second-pass: pass-2 whole-tree walks stay 0 for N=4 and N=20 (got {pass2_walks})")
    check(pass2_nonclone_scans[4] == pass2_nonclone_scans[20] and pass2_nonclone_scans[20] == 0,
          f"unchanged-folders-skipped-on-second-pass: pass-2 old non-clone subdir scans stay 0 for N=4 and N=20 "
          f"(got {pass2_nonclone_scans})")


def t_orphan_bundles_skip_unchanged_between_passes():
    pass1_hist = {}
    pass1_tar = {}
    pass2_git_logs = {}
    pass2_tar_opens = {}
    orig_repo = OB.REPO
    try:
        for n in (3, 12):
            with tempfile.TemporaryDirectory(prefix=f"selftest_wb_orphan_{n}_") as tds:
                td = Path(tds)
                _, seed = make_origin(td)
                store = td / "store"
                store.mkdir()
                cache_file = td / "orphan_cache.json"
                base = git(seed, "rev-parse", "HEAD").strip()

                for i in range(n):
                    # UNLANDED bundle with an untracked file not on origin/main
                    b = store / f"20261210T00000{i:02d}Z-UNLANDED_{i}"
                    b.mkdir()
                    (b / "HEAD").write_text(base + "\n")
                    (b / "real.patch").write_text("")
                    with tarfile.open(b / "real_untracked.tar", "w") as tf:
                        data = f"unique file {i}\n".encode()
                        ti = tarfile.TarInfo(f"untracked_{i}.txt")
                        ti.size = len(data)
                        tf.addfile(ti, io.BytesIO(data))
                    # UNJUDGED legacy bundle (untracked.tar without real_untracked.tar)
                    u = store / f"20261102T00000{i:02d}Z-UNJUDGED_{i}"
                    u.mkdir()
                    (u / "HEAD").write_text(base + "\n")
                    with tarfile.open(u / "untracked.tar", "w") as tf:
                        data = b"legacy\n"
                        ti = tarfile.TarInfo("legacy.txt")
                        ti.size = len(data)
                        tf.addfile(ti, io.BytesIO(data))

                OB.REPO = str(seed)
                with env_override(RM_ORPHAN_CACHE=str(cache_file)):
                    # Any history read through OB.git (log, rev-list, diff, diff-tree; with or without --raw) and any
                    # tar open counts, so a lookup issued in another form cannot hide behind a zero.
                    hist_calls: list[tuple] = []
                    tar_calls: list[str] = []
                    real_ob_git = OB.git
                    real_tar_open = OB.tarfile.open

                    def count_git(*a, **kw):
                        if a and a[0] in ("log", "rev-list", "diff", "diff-tree"):
                            hist_calls.append(a)
                        return real_ob_git(*a, **kw)

                    def count_tar(*a, **kw):
                        tar_calls.append(str(a[0]) if a else "")
                        return real_tar_open(*a, **kw)

                    def counted_judge():
                        hist_calls.clear()
                        tar_calls.clear()
                        OB.git = count_git
                        OB.tarfile.open = count_tar
                        try:
                            with contextlib.redirect_stdout(io.StringIO()):
                                OB.main(["judge", "--store", str(store)])
                        finally:
                            OB.git = real_ob_git
                            OB.tarfile.open = real_tar_open
                        return list(hist_calls), len(tar_calls)

                    # Pass 1: cold cache populates it; the counters here are the positive control.
                    pass1_hist[n], pass1_tar[n] = counted_judge()
                    pass1_hist[n] = len(pass1_hist[n])

                    # Commit an unrelated file to origin/main so tip moves, without touching untracked_*.txt
                    (seed / "unrelated.txt").write_text("unrelated\n")
                    git(seed, "add", "unrelated.txt")
                    git(seed, "commit", "-q", "-m", "unrelated")
                    git(seed, "push", "-q", "origin", "HEAD:main")

                    # Pass 2: nothing about the bundles' paths changed
                    pass2_git_logs[n], pass2_tar_opens[n] = counted_judge()

                    # Safety check (on N=3): land untracked_0.txt on origin/main -> pass 3 prunes ONLY that bundle
                    if n == 3:
                        (seed / "untracked_0.txt").write_text("unique file 0\n")
                        git(seed, "add", "untracked_0.txt")
                        git(seed, "commit", "-q", "-m", "land untracked_0")
                        git(seed, "push", "-q", "origin", "HEAD:main")
                        OB.main(["prune", "--store", str(store), "--apply"])
                        remaining = sorted(os.listdir(store))
                        check("20261210T0000000Z-UNLANDED_0" not in remaining and len(remaining) == 2 * n - 1,
                              "orphan-bundles-skip-unchanged-between-passes: landing file on origin/main prunes only "
                              f"that bundle (remaining={len(remaining)}, want {2 * n - 1})")
    finally:
        OB.REPO = orig_repo

    check(0 < pass1_hist[3] and 0 < pass1_tar[3] < pass1_tar[12],
          f"orphan-bundles-skip-unchanged-between-passes: cold pass-1 history reads are > 0 and tar opens grow with N "
          f"(hist={pass1_hist}, tar={pass1_tar})")
    # The one allowed pass-2 history read is the incremental `log --name-only old_tip..new_tip` that follows the tip
    # moving (a constant, independent of N); a per-bundle `--raw` history walk or any other form would grow with N.
    inc = {n: [c for c in pass2_git_logs[n] if c[0] == "log" and "--name-only" in c and ".." in c[-1]] for n in pass2_git_logs}
    check(len(pass2_git_logs[3]) == len(pass2_git_logs[12]) <= 1 and pass2_git_logs[3] == inc[3] and pass2_git_logs[12] == inc[12],
          f"orphan-bundles-skip-unchanged-between-passes: pass-2 history reads are constant (at most the one incremental "
          f"old..new log) for N=3 and N=12 (got {pass2_git_logs})")
    check(pass2_tar_opens[3] == pass2_tar_opens[12] and pass2_tar_opens[12] == 0,
          f"orphan-bundles-skip-unchanged-between-passes: pass-2 tar opens stay 0 for N=3 and N=12 "
          f"(got {pass2_tar_opens})")


def t_already_held_clones_skip_git_state():
    now = time.time()
    real_ctime = R.CTIME_COUNTS
    R.CTIME_COUNTS = False
    try:
        with tempfile.TemporaryDirectory(prefix="selftest_wb_held_") as tds:
            td = Path(tds)
            origin, _ = make_origin(td)
            corpus = make_corpus(td, now)
            root = td / "scratch"
            seat = root / "S"
            seat.mkdir(parents=True)
            held = seat / "held_clone"
            dirty = seat / "dirty_clone"
            git(td, "clone", "-q", str(origin), str(held))
            git(td, "clone", "-q", str(origin), str(dirty))
            (dirty / "untracked.txt").write_text("keep me\n")
            age_tree(held, 48 * 3600)
            age_tree(dirty, 48 * 3600)
            # Name held_clone in open item's recent ledger note
            shard = corpus / "infrastructure/state/ledger/events/BENCH.jsonl"
            recent_ts = dt.datetime.fromtimestamp(now - 60, dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
            with open(shard, "a", encoding="utf-8") as fh:
                fh.write(json.dumps({
                    "seat": "BENCH", "event": "note", "id": "ITEM_OPEN",
                    "ts": recent_ts, "text": f"using {held}",
                }) + "\n")
            (td / "state").mkdir()
            (td / "tr").mkdir()

            with env_override(SCRATCH_REAP_ROOTS=str(root), SCRATCH_REAP_SCAN=str(root),
                              SCRATCH_REAP_CORPUS=str(corpus), SCRATCH_REAP_STATE=str(td / "state"),
                              SCRATCH_REAP_MIRRORS=str(origin), SCRATCH_REAP_TMP="",
                              SCRATCH_REAP_TRANSCRIPTS=str(td / "tr"), SCRATCH_REAP_PROTECTED=str(td / "protected")):
                R._CORPUS = R._VOCAB = R._ENDED = R._LAST = None
                if hasattr(R, "_reset_corpus_cache"):
                    R._reset_corpus_cache()
                real_live, real_borrows, real_cs = R.Live, R.Borrows, R.clone_state
                R.Live = lambda t: type("L", (), {"taken": t, "blind": [], "other_uid": 0, "users": lambda self, p: []})()
                R.Borrows = lambda: type("B", (), {"taken": now, "hold": [], "blind": [], "of": lambda self, p: []})()
                cs_calls: list[str] = []

                def counting_cs(c):
                    cs_calls.append(str(c))
                    return real_cs(c)

                R.clone_state = counting_cs
                try:
                    ctx = R.Ctx(now)
                    rows = {Path(r["path"]).name: r for r in R.judge_all(ctx)}
                finally:
                    R.Live, R.Borrows, R.clone_state = real_live, real_borrows, real_cs
                    R._CORPUS = R._VOCAB = R._ENDED = R._LAST = None
                    if hasattr(R, "_reset_corpus_cache"):
                        R._reset_corpus_cache()

            check(rows["held_clone"]["verdict"] == "REFUSE" and str(held) not in cs_calls,
                  f"already-held-clones-skip-git-state: ledger-held clone skips clone_state() (calls={cs_calls})")
            check(rows["dirty_clone"]["verdict"] == "ARCHIVE" and str(dirty) in cs_calls,
                  f"already-held-clones-skip-git-state: unheld dirty clone runs clone_state() and archives "
                  f"(verdict={rows['dirty_clone']['verdict']})")
    finally:
        R.CTIME_COUNTS = real_ctime


def check_git_and_tmp_memory_bounds():
    """Verify committed_saves avoids packfile-wide -l, main_keys caches incrementally, and /tmp work/empty skip rewalks."""
    now = time.time()
    real_ctime = R.CTIME_COUNTS
    R.CTIME_COUNTS = False
    try:
        with tempfile.TemporaryDirectory(prefix="selftest_wb_mem_") as tds:
            td = Path(tds)
            origin, seed = make_origin(td)
            (seed / "saves").mkdir()
            rws = seed / "saves" / "base.rws"
            rws.write_bytes(b"RIMWORLD-SAVE-BYTES-0123456789\n")
            git(seed, "add", "-A")
            git(seed, "commit", "-q", "-m", "add save")
            git(seed, "push", "-q", "origin", "HEAD:main")
            rws_sha = git(seed, "rev-parse", "HEAD:saves/base.rws").strip()
            rws_size = rws.stat().st_size

            # 1. committed_saves() must NOT run git ls-tree with -l (which maps the whole packfile)
            state_dir = td / "state"
            state_dir.mkdir()
            ls_tree_cmds: list[list[str]] = []
            real_sub_run = subprocess.run

            def spying_run(cmd, *args, **kwargs):
                if isinstance(cmd, (list, tuple)) and "ls-tree" in cmd:
                    ls_tree_cmds.append(list(cmd))
                return real_sub_run(cmd, *args, **kwargs)

            with env_override(SCRATCH_REAP_SAVE_REPO=str(seed), SCRATCH_REAP_STATE=str(state_dir)):
                R._COMMITTED_SAVES = None
                R._reset_walk_cache()
                subprocess.run = spying_run
                try:
                    cs = R.committed_saves()
                    R._save_walk_cache(state_dir, prune=False)
                    # Pass 2 (same tip) -> 0 ls-tree calls
                    R._COMMITTED_SAVES = None
                    R._reset_walk_cache()
                    n_before_p2 = len(ls_tree_cmds)
                    cs2 = R.committed_saves()
                    ls_p2 = len(ls_tree_cmds) - n_before_p2
                    # Pass 3 (non-.rws commit pushed) -> 0 ls-tree calls
                    (seed / "non_rws.txt").write_text("hi\n")
                    git(seed, "add", "non_rws.txt")
                    git(seed, "commit", "-q", "-m", "non rws")
                    git(seed, "push", "-q", "origin", "HEAD:main")
                    git(seed, "fetch", "-q", "origin")
                    R._COMMITTED_SAVES = None
                    n_before_p3 = len(ls_tree_cmds)
                    cs3 = R.committed_saves()
                    ls_p3 = len(ls_tree_cmds) - n_before_p3
                finally:
                    subprocess.run = real_sub_run
                    R._COMMITTED_SAVES = None
                    R._reset_walk_cache()
            check(rws_sha in cs.get(rws_size, set()) and bool(ls_tree_cmds)
                  and all("-l" not in c and "--long" not in c for c in ls_tree_cmds)
                  and ls_p2 == 0 and ls_p3 == 0 and cs2 == cs and cs3 == cs,
                  f"committed_saves caches .rws blobs across unchanged & non-.rws tips without ls-tree -l "
                  f"(ls_p2={ls_p2}, ls_p3={ls_p3}, cmds={ls_tree_cmds})")

            # 2. main_keys() caches across passes, updates incrementally on fast-forward, and rebuilds on rewrite
            log_args: list[tuple] = []
            real_cd = R.commit_digests

            def spying_cd(repo, *args, **kwargs):
                log_args.append(args)
                return real_cd(repo, *args, **kwargs)

            with env_override(SCRATCH_REAP_MIRRORS=str(origin), SCRATCH_REAP_STATE=str(state_dir)):
                R._MAIN_KEYS = R._MIRROR_TIPS = None
                R.commit_digests = spying_cd
                try:
                    k1 = {k: set(v) for k, v in R.main_keys().items()}
                    calls_p1 = len(log_args)
                    # Pass 2: same tip -> 0 git log calls
                    R._MAIN_KEYS = R._MIRROR_TIPS = None
                    k2 = {k: set(v) for k, v in R.main_keys().items()}
                    calls_p2 = len(log_args) - calls_p1
                    # Pass 3: push 1 new commit -> incremental range old..new
                    old_tip = git(origin, "rev-parse", "refs/heads/main").strip()
                    (seed / "extra.txt").write_text("extra\n")
                    git(seed, "add", "extra.txt")
                    git(seed, "commit", "-q", "-m", "extra commit")
                    git(seed, "push", "-q", "origin", "HEAD:main")
                    new_tip = git(origin, "rev-parse", "refs/heads/main").strip()
                    R._MAIN_KEYS = R._MIRROR_TIPS = None
                    k3 = {k: set(v) for k, v in R.main_keys().items()}
                    args_p3 = log_args[calls_p1 + calls_p2:]
                    # Pass 4: rewrite history (amend) -> non-ancestor rebuilds cleanly without stale amended commit
                    (seed / "extra.txt").write_text("rewritten\n")
                    git(seed, "add", "extra.txt")
                    git(seed, "commit", "-q", "--amend", "-m", "rewritten commit")
                    git(seed, "push", "-q", "--force", "origin", "HEAD:main")
                    R._MAIN_KEYS = R._MIRROR_TIPS = None
                    k4 = {k: set(v) for k, v in R.main_keys().items()}
                finally:
                    R.commit_digests = real_cd
                    R._MAIN_KEYS = R._MIRROR_TIPS = None

            check(calls_p2 == 0 and k1 == k2 and len(k1) >= 2,
                  f"main_keys cache hit on unchanged tip uses 0 git log calls (calls_p2={calls_p2}, n={len(k1)})")
            check(len(args_p3) == 1 and args_p3[0] == (f"{old_tip}..{new_tip}",) and len(k3) == len(k1) + 1,
                  f"main_keys fast-forward reads only old..new range (args_p3={args_p3}, len={len(k1)}->{len(k3)})")
            check(any("rewritten commit" in k for k in k4) and not any("extra commit" in k for k in k4),
                  "main_keys history rewrite drops old commit and rebuilds cleanly")

            # 3. /tmp work witness cache (sweep_tmp) and >24h empty /tmp subdir cache (Borrows._walk)
            tmp_dir = td / "tmp_root"
            tmp_dir.mkdir()
            work_dirs: list[Path] = []
            empty_dirs: list[Path] = []
            for i in range(6):
                wd = tmp_dir / f"work_dir_{i}"
                (wd / "nested").mkdir(parents=True)
                (wd / "nested" / "uncommitted.rws").write_text(f"unique-save-{i}\n")
                age_tree(wd, 48 * 3600)
                work_dirs.append(wd)
                ed = tmp_dir / f"empty_old_{i}"
                (ed / "deep" / "leaf").mkdir(parents=True)
                (ed / "deep" / "leaf" / "f.txt").write_text("plain\n")
                age_tree(ed, 48 * 3600)
                empty_dirs.append(ed)

            # the roots too: the reap's guard skips a fixture outside them, so this test was red under any TMPDIR but ~/.seat-tmp
            with env_override(SCRATCH_REAP_TMP=str(tmp_dir), SCRATCH_REAP_STATE=str(state_dir),
                              SCRATCH_REAP_ROOTS=str(tmp_dir),
                              SCRATCH_REAP_SCAN=str(tmp_dir), SCRATCH_REAP_SAVE_REPO=str(seed),
                              SCRATCH_REAP_PROTECTED=str(td / "protected")):
                if hasattr(R, "_reset_walk_cache"):
                    R._reset_walk_cache()
                R._COMMITTED_SAVES = None
                real_live = R.Live
                R.Live = lambda t: type("L", (), {"taken": t, "blind": [], "other_uid": 0, "users": lambda self, p: []})()
                try:
                    orig_scandir = os.scandir
                    empty_deep_scans = 0
                    empty_prefixes = tuple(str(ed / "deep") for ed in empty_dirs)

                    def counting_scandir(path="."):
                        nonlocal empty_deep_scans
                        ps = os.fspath(path)
                        if isinstance(ps, str) and ps.startswith(empty_prefixes):
                            empty_deep_scans += 1
                        return orig_scandir(path)

                    orig_tree_init = R.Tree.__init__
                    work_tree_walks = 0
                    work_strs = {str(wd) for wd in work_dirs}

                    def counting_tree_init(self, d, need_sig=True):
                        nonlocal work_tree_walks
                        if str(d) in work_strs:
                            work_tree_walks += 1
                        return orig_tree_init(self, d, need_sig=need_sig)

                    # Pass 1 populates walk_cache (positive control: counters must be > 0 on a cold cache)
                    os.scandir = counting_scandir
                    try:
                        ctx1 = R.Ctx(now)
                    finally:
                        os.scandir = orig_scandir
                    empty_deep_scans_p1 = empty_deep_scans
                    R.Tree.__init__ = counting_tree_init
                    try:
                        res1, _ = R.sweep_tmp(ctx1, apply=False, deadline=0)
                    finally:
                        R.Tree.__init__ = orig_tree_init
                    work_tree_walks_p1 = work_tree_walks
                    R._save_walk_cache(state_dir, prune=False)

                    # Pass 2 reloads walk_cache from disk
                    R._reset_walk_cache()
                    empty_deep_scans = 0
                    work_tree_walks = 0
                    os.scandir = counting_scandir
                    try:
                        ctx2 = R.Ctx(now)
                        with env_override(SCRATCH_REAP_ROOTS=str(tmp_dir)):
                            R.candidates()
                    finally:
                        os.scandir = orig_scandir
                    R.Tree.__init__ = counting_tree_init
                    try:
                        res2, _ = R.sweep_tmp(ctx2, apply=False, deadline=0)
                    finally:
                        R.Tree.__init__ = orig_tree_init

                    # Safety: removing the witness .rws in work_dirs[0] makes sweep_tmp re-walk and DELETE it
                    (work_dirs[0] / "nested" / "uncommitted.rws").unlink()
                    age_tree(work_dirs[0], 48 * 3600)
                    res3, rows3 = R.sweep_tmp(ctx2, apply=False, deadline=0)
                finally:
                    R.Live = real_live
                    R._COMMITTED_SAVES = None
                    if hasattr(R, "_reset_walk_cache"):
                        R._reset_walk_cache()

            check(res1["work"] == 6 and res2["work"] == 6 and work_tree_walks_p1 == 6 and work_tree_walks == 0,
                  f"sweep_tmp pass-2 skips re-walking unchanged work dirs via witness (p1={work_tree_walks_p1}, p2={work_tree_walks}, work={res2['work']})")
            check(empty_deep_scans_p1 > 0 and empty_deep_scans == 0,
                  f"Borrows._walk pass-2 skips unchanged >24h empty /tmp subtrees (p1={empty_deep_scans_p1}, p2={empty_deep_scans})")
            check(res3["work"] == 5 and any(r["path"] == str(work_dirs[0]) and r["verdict"] == "DELETE" for r in rows3),
                  f"sweep_tmp detects removed witness .rws and marks dir DELETE (work={res3['work']})")

            # 4. scratch_clone.pool_reading(max_refresh=0) skips fresh clones and root != pool_root() does not clobber cache
            import scratch_clone as SC
            pool = td / "pool"
            other_root = td / "other_pool"
            obj_state = td / "obj_state"
            pool.mkdir()
            other_root.mkdir()
            obj_state.mkdir()
            git(td, "clone", "-q", str(origin), str(pool / "c1"))
            git(td, "clone", "-q", str(origin), str(pool / "c2"))
            git(td, "clone", "-q", str(origin), str(other_root / "other1"))
            with env_override(RM_POOL_ROOT=str(pool), RM_OBJSTORE_STATE=str(obj_state)):
                SC.pool_reading(risk=False, cached_sizes=True)
                # Reading a non-default root must not wipe pool_sizes.json
                SC.pool_reading(risk=False, cached_sizes=True, root=other_root)
                walked_fresh: list[str] = []
                orig_cb = SC.clone_bytes

                def spy_cb(c):
                    walked_fresh.append(c.name)
                    return orig_cb(c)

                SC.clone_bytes = spy_cb
                try:
                    SC.pool_reading(risk=False, cached_sizes=True, max_refresh=0)
                finally:
                    SC.clone_bytes = orig_cb
            check(walked_fresh == [],
                  f"pool_reading(max_refresh=0) skips fresh cached clones and other root does not clobber cache (walked={walked_fresh})")
    finally:
        R.CTIME_COUNTS = real_ctime


def main() -> int:
    t_ledger_shards_read_once_per_pass()
    t_unchanged_folders_skipped_on_second_pass()
    t_orphan_bundles_skip_unchanged_between_passes()
    t_already_held_clones_skip_git_state()
    check_git_and_tmp_memory_bounds()
    print(f"selftest_scratch_reap_work_bounds: {'FAIL ' + str(len(FAILS)) if FAILS else 'PASS'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
