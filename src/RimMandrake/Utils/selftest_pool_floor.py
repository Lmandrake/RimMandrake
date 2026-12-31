#!/usr/bin/env python3
"""selftest_pool_floor.py -- the clone pool's disk floor, count line and shed step
(design/specs/2026-11-22-clone-pool-disk-floor/boundary.md). Hermetic: a temp pool root, fake clones, the free space
and the clone sizes stubbed; the shed test uses a real git repo in a temp dir."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import scratch_clone as sc  # noqa: E402

GB = 10**9
FAILS: list[str] = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def pool_of(n: int, size_gb: float) -> Path:
    root = Path(tempfile.mkdtemp(prefix="pool_floor_")) / "clones"
    for i in range(n):
        (root / f"c{i}" / ".git").mkdir(parents=True)
    os.environ["RM_POOL_ROOT"] = str(root)
    sc.clone_bytes = lambda c, _b=int(size_gb * GB): _b
    return root


def free_is(gb: float):
    sc.root_free_bytes = lambda path=None, _b=int(gb * GB): _b


for k in ("RM_POOL_MAX_CLONES", "RM_POOL_MAX_BYTES", "RM_POOL_FLOOR_GB"):
    os.environ.pop(k, None)
SLOT_RULES_FIXTURE = FIXTURE_ROOT / "Utils/slot_rules.json"
sc.SLOT_RULES = SLOT_RULES_FIXTURE


def t_a_pool_of_normal_clones_with_free_disk_is_admitted():
    root = pool_of(12, 10)
    free_is(451)
    why = sc.pool_admit(root / "new")
    check(why is None, f"a-pool-of-normal-clones-with-free-disk-is-admitted: 12 x 10 GB, 451 GB free -> {why!r}")


def t_a_near_full_disk_refuses_a_new_clone():
    root = pool_of(12, 10)
    free_is(215)
    why = sc.pool_admit(root / "new") or ""
    check("215" in why and "210" in why and "disk_brake_free_gb" in why,
          f"a-near-full-disk-refuses-a-new-clone: 215 GB free, largest clone 10 GB -> {why!r}")
    free_is(219.999)
    check(bool(sc.pool_admit(root / "new")),
          "a-near-full-disk-refuses-a-new-clone: 1 MB below the floor is refused")
    free_is(220)
    check(sc.pool_admit(root / "new") is None,
          "a-near-full-disk-refuses-a-new-clone: exactly at the floor is admitted")
    free_is(221)
    check(sc.pool_admit(root / "new") is None, "a-near-full-disk-refuses-a-new-clone: 221 GB free less 10 is admitted")


def t_the_floor_subtracts_the_largest_clone():
    root = pool_of(3, 1)
    sc.clone_bytes = lambda c: {"c1": 16 * GB}.get(c.name, GB)     # the largest is neither the first nor the last
    free_is(220)
    why = sc.pool_admit(root / "new") or ""
    r = sc.pool_reading(risk=False)
    check("(16.0 GB)" in why and r["margin_gb"] == -6 and r["breach"] == 1,
          f"a-near-full-disk-refuses-a-new-clone: clones of 1, 16 and 1 GB, 220 GB free -> {r['margin_gb']}, {why!r}")
    free_is(226)
    check(sc.pool_admit(root / "new") is None,
          "a-near-full-disk-refuses-a-new-clone: 226 GB free less the 16 GB clone is admitted")


def t_the_clone_count_limit_still_refuses():
    root = pool_of(16, 1)
    free_is(900)
    why = sc.pool_admit(root / "new") or ""
    check("16 clones" in why, f"the-clone-count-limit-still-refuses: 16 clones, 900 GB free -> {why!r}")


def t_the_floor_is_the_disk_low_line():
    sc.SLOT_RULES = SLOT_RULES_FIXTURE
    floor = sc.pool_floor_bytes()
    slot = json.loads(SLOT_RULES_FIXTURE.read_text())["ops"]["disk_brake_free_gb"]
    rules = json.loads((FIXTURE_ROOT / "Utils/ops_watch_rules.json").read_text())

    def walk(x):
        if isinstance(x, dict):
            yield x
            for v in x.values():
                yield from walk(v)
        elif isinstance(x, list):
            for v in x:
                yield from walk(v)
    low = [d.get("value") for d in walk(rules) if d.get("key") == "disk.root_free_gb" and d.get("tag") == "DISK_LOW"]
    check(floor == slot * GB and low == [slot], f"the-floor-is-the-disk-low-line: floor {floor / GB} GB, slot {slot}, DISK_LOW {low}")


    import control
    import control_settings

    with tempfile.TemporaryDirectory(prefix="pool_floor_store_") as tmp:
        db = str(Path(tmp) / "control.db")
        key = "slot_allocator.ops.disk_brake_free_gb"
        control.init(db, seed_settings=True)
        control_settings.set_values({key: 230}, "pool floor test", p=db)
        root = pool_of(12, 10)
        free_is(225)
        with patch.object(sc, "SLOT_RULES", sc._DEFAULT_SLOT_RULES), \
                patch.dict(os.environ, {"RM_CONTROL_DB": db, "RM_UNDER_SELFTEST": "1"}):
            os.environ.pop("RM_CONTROL_SNAPSHOT", None)
            why = sc.pool_admit(root / "new") or ""
        check("230 GB floor" in why and key in why,
              f"the-floor-is-the-disk-low-line: admission refuses at the configured control-store floor -> {why!r}")

def t_an_unreadable_floor_refuses_by_name():
    root = pool_of(1, 5)
    free_is(900)
    bad = Path(tempfile.mkdtemp(prefix="pool_floor_rules_")) / "slot_rules.json"
    bad.write_text('{"ops": {"other": 1}}')
    sc.SLOT_RULES = bad
    try:
        why = sc.pool_admit(root / "new") or ""
        check("disk_brake_free_gb" in why and str(bad) in why, f"an-unreadable-floor-refuses-by-name: key missing -> {why!r}")
        bad.unlink()
        why = sc.pool_admit(root / "new") or ""
        check(str(bad) in why, f"an-unreadable-floor-refuses-by-name: file missing -> {why!r}")
    finally:
        sc.SLOT_RULES = SLOT_RULES_FIXTURE


def t_an_invalid_floor_override_refuses_by_name():
    root = pool_of(1, 5)
    free_is(900)
    with patch.dict(os.environ, {"RM_POOL_FLOOR_GB": "bad"}):
        why = sc.pool_admit(root / "new") or ""
    check("RM_POOL_FLOOR_GB" in why and "bad" in why,
          f"an-unreadable-floor-refuses-by-name: invalid override -> {why!r}")


def t_a_reading_under_the_floor_is_a_breach():
    pool_of(3, 10)
    free_is(215)
    r = sc.pool_reading(risk=False)
    check(r["breach"] == 1 and r["root_free_gb"] == 215 and r["floor_gb"] == 210 and r["margin_gb"] == -5,
          f"a-reading-under-the-floor-is-a-breach: {({k: r.get(k) for k in ('breach', 'root_free_gb', 'floor_gb', 'margin_gb')})}")
    free_is(219.999)
    r = sc.pool_reading(risk=False)
    check(r["breach"] == 1, "a-reading-under-the-floor-is-a-breach: 1 MB below the floor counts as a breach")
    free_is(451)
    r = sc.pool_reading(risk=False)
    check(r["breach"] == 0 and r["margin_gb"] == 231, f"a-reading-under-the-floor-is-a-breach: none at 451 GB -> {r['breach']}")


def t_the_sense_reading_walks_few_clones_a_pass():
    """pool_reading(cached_sizes=True), ops_watch's call: a clone with no size on record is walked, at most
    SIZE_WALKS_PER_PASS known sizes are walked again (the oldest first), and no size older than SIZE_MAX_AGE_S is used.
    The plain call (admission, the reaper) walks every clone, every time. The walk of 13 clones took 37.9 s in series
    at load 29 on 2026-11-22, past the disk sense's 15 s kill."""
    os.environ["RM_OBJSTORE_STATE"] = tempfile.mkdtemp(prefix="pool_sizes_")
    pool_of(10, 5)
    free_is(451)
    walked = []

    def count(c, _b=5 * GB):
        walked.append(c.name)
        return _b
    sc.clone_bytes = count
    k = getattr(sc, "SIZE_WALKS_PER_PASS", None)
    try:
        r1 = sc.pool_reading(risk=False, cached_sizes=True)
    except TypeError as e:
        check(False, f"the-sense-reading-walks-few-clones-a-pass: pool_reading takes no cached_sizes ({e})")
        return
    n1, walked[:] = len(walked), []
    free_is(214)
    r2 = sc.pool_reading(risk=False, cached_sizes=True)
    check(r2["root_free_gb"] == 214 and r2["margin_gb"] == -1 and r2["breach"] == 1,
          "the-sense-reading-walks-few-clones-a-pass: free space and the floor margin stay live on a warm pass")
    n2, first2, walked[:] = len(walked), list(walked), []
    check(n1 == 10 and n2 == k and r2["gb"] == r1["gb"] == 50.0 and r2["count"] == 10,
          f"the-sense-reading-walks-few-clones-a-pass: first pass walks all 10 ({n1}), the next {k} ({n2}), same bytes")
    r3 = sc.pool_reading(risk=False, cached_sizes=True)
    check(not set(walked) & set(first2) and len(walked) == k,
          f"the-sense-reading-walks-few-clones-a-pass: the next pass walks the oldest, not the same ones ({walked})")
    walked[:] = []
    import time as _t
    real_time = sc.time.time
    sc.time.time = lambda: real_time() + sc.SIZE_MAX_AGE_S + 60
    try:
        sc.pool_reading(risk=False, cached_sizes=True)
    finally:
        sc.time.time = real_time
    check(len(walked) == 10, f"the-sense-reading-walks-few-clones-a-pass: a size past its age is walked ({len(walked)} of 10)")
    walked[:] = []
    sc.pool_reading(risk=False)
    check(len(walked) == 10, f"the-sense-reading-walks-few-clones-a-pass: the plain call walks every clone ({len(walked)})")
    os.environ.pop("RM_OBJSTORE_STATE", None)


def git(c, *a):
    return subprocess.run(["git", "-C", str(c), *a], capture_output=True, text=True, check=True).stdout.strip()


def shed_fixture() -> Path:
    c = Path(tempfile.mkdtemp(prefix="pool_shed_")) / "c"
    c.mkdir()
    git(c, "init", "-q", "-b", "main")
    git(c, "config", "user.email", "t@example.invalid")
    git(c, "config", "user.name", "t")
    (c / "Transient").mkdir()
    (c / "Transient" / ".gitignore").write_text("*\n!.gitignore\n!pin.txt\n")
    (c / "Transient" / "pin.txt").write_text("pinned\n")
    (c / "ledger.jsonl").write_text("one\n")
    git(c, "add", "-A")
    git(c, "commit", "-q", "-m", "one")
    (c / "ledger.jsonl").write_text("one\ntwo\n")
    git(c, "commit", "-q", "-am", "two")
    git(c, "repack", "-a", "-q")          # packed, and the loose copies stay: what a clone's ledger blobs look like
    (c / "Transient" / "modcheck").mkdir()
    (c / "Transient" / "modcheck" / "saves_backup_1.rws").write_bytes(b"x" * 4096)
    (c / "stray.txt").write_text("untracked\n")
    (c / ".git" / "rm-treecheck-abc123" / "src").mkdir(parents=True)
    (c / ".git" / "rm-treecheck-abc123" / "src" / "f").write_text("a full checkout\n")
    (c / ".git" / "rm-treecheck-kept" / "src").mkdir(parents=True)
    (c / ".git" / "rm-treecheck-kept" / "src" / "f").write_text("an old-layout kept checkout\n")
    (c / ".git" / "rm-treecheck-kept.lock").write_text("")
    return c


def loose(c: Path) -> int:
    return int(dict(ln.split(": ") for ln in git(c, "count-objects", "-v").splitlines())["count"])


def t_a_reused_clone_sheds_what_the_last_run_left():
    c = shed_fixture()
    head, before = git(c, "rev-parse", "HEAD"), loose(c)
    said = sc.shed(c)
    check(not (c / "Transient" / "modcheck").exists() and not (c / "stray.txt").exists(),
          "a-reused-clone-sheds-what-the-last-run-left: ignored and untracked files are gone")
    check(not list((c / ".git").glob("rm-treecheck-*")), "a-reused-clone-sheds-what-the-last-run-left: the treecheck is gone")
    check(before > 0 and loose(c) == 0, f"a-reused-clone-sheds-what-the-last-run-left: loose objects {before} -> {loose(c)}")
    check((c / "Transient" / "pin.txt").read_text() == "pinned\n" and git(c, "rev-parse", "HEAD") == head
          and git(c, "show", "HEAD:ledger.jsonl") == "one\ntwo", f"a-reused-clone-sheds-what-the-last-run-left: tracked work stays ({said})")


def t_a_reused_clone_keeps_no_pack_of_the_stores_objects():
    """A clone that borrows the store fetches packs of its own while the store is behind; `repack -d -l` never drops
    them, so a clone renamed from run to run held 7.4 GB of the store's own objects (Archmagi, 2026-12-23)."""
    c = shed_fixture()
    store = c.parent / "store.git"
    subprocess.run(["git", "clone", "-q", "--bare", "--no-hardlinks", str(c), str(store)], check=True)
    (c / "mine.txt").write_text("only here\n")
    git(c, "add", "mine.txt")
    git(c, "commit", "-q", "-m", "mine")
    git(c, "repack", "-a", "-d", "-q")  # both the store's objects and c's own commit sit in c's pack, no loose copies
    (c / ".git" / "objects" / "info" / "alternates").write_text(str(store / "objects") + "\n")
    head = git(c, "rev-parse", "HEAD")

    def packed():
        return int(dict(ln.split(": ", 1) for ln in git(c, "count-objects", "-v").splitlines())["in-pack"])
    before = packed()
    with patch.object(sc, "store_path", return_value=store):
        sc.shed(c)
    check(before > 3 and packed() == 3, "a-reused-clone-sheds-what-the-last-run-left: of its own packs only the commit, "
          f"tree and file the store lacks stay ({before} -> {packed()} objects)")
    git(c, "fsck", "--full")
    check(git(c, "rev-parse", "HEAD") == head and git(c, "show", "HEAD:mine.txt") == "only here"
          and git(c, "show", "HEAD~1:ledger.jsonl") == "one\ntwo",
          "a-reused-clone-sheds-what-the-last-run-left: its own commit and the store's both still read")


def t_pool_reuse_sheds_the_clone():
    c = shed_fixture()
    root = c.parent
    warm = root / "warm-spare"
    c.rename(warm)
    dest = root / "next"
    real_run = subprocess.run
    failed_clean = []

    def fail_clean(argv, *args, **kwargs):
        if argv[:2] == ["git", "clean"] and kwargs.get("cwd") == dest:
            failed_clean.append(dest)
            return subprocess.CompletedProcess(argv, 1, "", "fixture cleanup failure")
        return real_run(argv, *args, **kwargs)

    with patch.object(sc, "pool_root", return_value=root), patch.object(sc, "pool_state_files", return_value=[]), \
            patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "clone_unpushed", return_value=[]), \
            patch.object(sc, "clone_of_this_repo", return_value=True), patch.object(sc, "refresh"), \
            patch.object(sc, "git"), patch.object(sc, "set_identity"), patch.object(sc.subprocess, "run", fail_clean):
        reused = sc.pool_reuse(dest)
    check(failed_clean == [dest] and reused is None and warm.is_dir() and not dest.exists(),
          "pool-reuse-sheds-the-clone: a cleanup failure restores the warm clone and refuses reuse")


def t_pool_reuse_respects_an_item_named_by_the_old_path():
    with tempfile.TemporaryDirectory(prefix="pool_old_path_") as tmp:
        base = Path(tmp)
        root = base / "runs" / "clones"
        clone = root / "ITEM.det"
        (clone / ".git").mkdir(parents=True)
        old = base / "old"
        old.symlink_to(base / "runs", target_is_directory=True)
        state = base / "state.json"
        recorded = str(old / "clones" / clone.name)
        dest = root / "next"
        with patch.object(sc, "pool_root", return_value=root), patch.object(sc, "pool_state_files", return_value=[state]), \
                patch.object(sc, "clone_idle_s", return_value=sc.POOL_IDLE_S), \
                patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "clone_unpushed", return_value=[]), \
                patch.object(sc, "refresh"), patch.object(sc, "git"), patch.object(sc, "shed"), \
                patch.object(sc, "clone_of_this_repo", return_value=True), patch.object(sc, "set_identity"):
            state.write_text(json.dumps({"status": "running", "check": {"clone": recorded}}))
            check(sc.owned_by_item(clone), "an idle clone is owned by the live item naming it through the old path")
            state.write_text(json.dumps({"status": "held", "check": {"clone": recorded}}))
            reused = sc.pool_reuse(dest)
            check(reused is None and clone.is_dir() and not dest.exists(),
                  "pool reuse leaves a clone named through the old path even when the item is held")


def t_reuse_ignores_archive_tags():
    with tempfile.TemporaryDirectory(prefix="pool_tags_") as tmp:
        base = Path(tmp)
        origin = base / "origin.git"
        git(base, "init", "-q", "--bare", "-b", "main", str(origin))
        root = base / "pool"
        c = root / "idle"
        root.mkdir()
        git(base, "clone", "-q", str(origin), str(c))
        git(c, "config", "user.email", "t@example.invalid")
        git(c, "config", "user.name", "t")
        (c / "a.txt").write_text("a\n")
        git(c, "add", "a.txt")
        git(c, "commit", "-q", "-m", "a")
        git(c, "push", "-q", "origin", "HEAD:main")
        git(c, "fetch", "-q")
        for i in range(3):          # archive tags whose commits no remote holds, the branch level with origin
            git(c, "checkout", "-q", "-B", "side", "origin/main")
            (c / f"arch{i}.txt").write_text(f"{i}\n")
            git(c, "add", f"arch{i}.txt")
            git(c, "commit", "-q", "-m", f"archived {i}")
            git(c, "tag", f"archive/dirty/agent-{i}", "HEAD")
        git(c, "checkout", "-q", "-B", "main", "origin/main")
        git(c, "branch", "-q", "-D", "side")
        cherries = []
        real_run = subprocess.run

        def counting(argv, *a, **k):
            if argv[0] == "git" and "cherry" in argv:
                cherries.append(argv[-1])
            return real_run(argv, *a, **k)
        with patch.object(sc.subprocess, "run", counting):
            strict = sc.clone_unpushed(c, strict=True)
        check(strict == [] and cherries == [],
              f"reuse-ignores-archive-tags: tag-only commits block no reuse and cost no git cherry: {strict}, {cherries}")
        check(sc.clone_unpushed(c) == ["commits"], "reuse-ignores-archive-tags: the pool alarm still counts a tag-only commit")
        leftover = "leftover.tmp"
        (c / ".git" / "info" / "exclude").write_text(f"/{leftover}\n")
        (c / leftover).write_text("ignored output from the previous run\n")
        dest = root / "next"
        with patch.dict(os.environ, {"RM_OBJSTORE": str(origin)}), patch.object(sc, "pool_root", return_value=root), \
                patch.object(sc, "ORIGIN_URL", str(origin)), \
                patch.object(sc, "pool_state_files", return_value=[]), \
                patch.object(sc, "clone_idle_s", return_value=sc.POOL_IDLE_S), \
                patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "refresh"), \
                patch.object(sc, "set_identity"):
            reused = sc.pool_reuse(dest)
        check(reused == dest and not (dest / leftover).exists(),
              "pool-reuse-sheds-the-clone: successful reuse removes the previous run's ignored output")
        kept = git(dest, "tag", "-l", "archive/*").split() if reused else []
        check(reused == dest and len(kept) == 3 and git(dest, "cat-file", "-t", "archive/dirty/agent-2") == "commit",
              f"reuse-ignores-archive-tags: the reuse keeps every tag, so no tag-only commit is lost: {reused}, {kept}")
        git(dest, "checkout", "-q", "-B", "main", "origin/main")
        (dest / "b.txt").write_text("b\n")
        git(dest, "add", "b.txt")
        git(dest, "commit", "-q", "-m", "on the branch")
        with patch.object(sc.subprocess, "run", counting):
            held = sc.clone_unpushed(dest, strict=True)
        check(held == ["commits"],
              "reuse-ignores-archive-tags: a branch commit no remote holds still blocks a reuse")
        check(cherries != [], "reuse-ignores-archive-tags: the git cherry counter records the cherry of a branch commit")
        git(dest, "checkout", "-q", "--detach", "HEAD")
        git(dest, "branch", "-q", "-f", "main", "origin/main")
        check(sc.clone_unpushed(dest, strict=True) == ["commits"],
              "reuse-ignores-archive-tags: a detached HEAD's commit no remote holds still blocks a reuse")


def t_pool_reuse_skips_a_clone_that_borrows_another_clone():
    """A pool clone whose alternates name another pool clone's objects, not the store, is never handed out: when that
    lender is returned and removed, the borrower reads "bad object HEAD" (Pyrelands visit 4 on SteveDesktop,
    2026-12-13: a reused clone named RIMMANDRAKE_BRIDGE_REVIEW_COMPANION_PART_FIX_FALSE_SUCCESS_IN.det)."""
    with tempfile.TemporaryDirectory(prefix="pool_lender_") as tmp:
        base = Path(tmp)
        store = base / "store.git"
        git(base, "init", "-q", "--bare", "-b", "main", str(store))
        root = base / "pool"
        root.mkdir()
        lender = root / "LENDER.det"
        git(base, "clone", "-q", "--shared", str(store), str(lender))
        borrower = root / "warm-borrower"
        git(base, "clone", "-q", "--shared", str(store), str(borrower))
        alternates = borrower / ".git" / "objects" / "info" / "alternates"
        store_line = str(store / "objects") + "\n"
        lender_line = str(lender / ".git" / "objects") + "\n"
        alternates.write_text(lender_line)
        dest = root / "next"
        with patch.dict(os.environ, {"RM_OBJSTORE": str(store)}), patch.object(sc, "pool_root", return_value=root), \
                patch.object(sc, "pool_state_files", return_value=[]), \
                patch.object(sc, "clone_idle_s", return_value=0), \
                patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "clone_unpushed", return_value=[]), \
                patch.object(sc, "refresh"), patch.object(sc, "git"), patch.object(sc, "shed"), \
                patch.object(sc, "clone_of_this_repo", return_value=True), patch.object(sc, "set_identity"):
            reused = sc.pool_reuse(dest)
            check(reused is None and borrower.is_dir() and not dest.exists(),
                  f"pool-reuse-skips-a-clone-that-borrows-another-clone: not handed out: {reused}")
            if dest.exists() and not borrower.exists():     # the red case handed it out: put it back for the next case
                dest.rename(borrower)
            alternates.write_text(store_line + lender_line)
            reused = sc.pool_reuse(dest)
            check(reused is None and borrower.is_dir() and not dest.exists(),
                  "pool-reuse-skips-a-clone-that-borrows-another-clone: the store line cannot hide a second lender")
            if dest.exists() and not borrower.exists():
                dest.rename(borrower)
            alternates.unlink()
            alternates.mkdir()  # read_text fails even when run with elevated privileges
            reused = sc.pool_reuse(dest)
            check(reused is None and borrower.is_dir() and not dest.exists(),
                  "pool-reuse-skips-a-clone-that-borrows-another-clone: unreadable alternates refuse reuse")
            if dest.exists() and not borrower.exists():
                dest.rename(borrower)
            alternates.rmdir()
            reused = sc.pool_reuse(dest)
            check(reused == dest,
                  "pool-reuse-skips-a-clone-that-borrows-another-clone: absent alternates allow reuse")
            if dest.exists() and not borrower.exists():
                dest.rename(borrower)
            alternates.write_text(store_line)
            reused = sc.pool_reuse(dest)
            check(reused == dest, f"pool-reuse-skips-a-clone-that-borrows-another-clone: one that borrows the store is: {reused}")


def t_pool_reuse_skips_a_clone_of_another_repo():
    """A clone of another repo in the pool folder is never handed out. Guardian, 2026-12-23: two launches each took an
    idle HanSolo clone with no alternates; it shares no commit with the store, so git copied all 979,910 objects (13 GB)
    and the clone step took 7 to 12 minutes against 30 s."""
    with tempfile.TemporaryDirectory(prefix="pool_other_repo_") as tmp:
        base = Path(tmp)
        ours, other, store = base / "ours.git", base / "other.git", base / "store.git"
        for origin in (ours, other):
            work = base / (origin.stem + "_work")
            git(base, "init", "-q", "--bare", "-b", "main", str(origin))
            git(base, "clone", "-q", str(origin), str(work))
            git(work, "config", "user.email", "t@example.invalid")
            git(work, "config", "user.name", "t")
            (work / "who.txt").write_text(origin.stem + "\n")
            git(work, "add", "who.txt")
            git(work, "commit", "-q", "-m", origin.stem)
            git(work, "push", "-q", "origin", "HEAD:main")
        git(base, "clone", "-q", "--bare", str(ours), str(store))
        root = base / "pool"
        root.mkdir()
        stray, dest = root / "hansolo_answers", root / "next"
        git(base, "clone", "-q", str(other), str(stray))
        head = git(stray, "rev-parse", "HEAD")
        asked = []
        with patch.dict(os.environ, {"RM_OBJSTORE": str(store)}), patch.object(sc, "ORIGIN_URL", str(ours)), \
                patch.object(sc, "pool_root", return_value=root), patch.object(sc, "pool_state_files", return_value=[]), \
                patch.object(sc, "clone_idle_s", return_value=sc.POOL_IDLE_S), \
                patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "refresh"), \
                patch.object(sc, "clone_unpushed", side_effect=lambda c, strict=False: asked.append(c.name) or []), \
                patch.object(sc, "set_identity"):
            reused = sc.pool_reuse(dest, fetch=True)
            check(reused is None and stray.is_dir() and not dest.exists() and git(stray, "rev-parse", "HEAD") == head,
                  f"pool-reuse-skips-a-clone-of-another-repo: it stays where it was, as it was: {reused}")
            check(asked == [], f"pool-reuse-skips-a-clone-of-another-repo: its work tree is not read first: {asked}")
            if dest.exists() and not stray.exists():     # the red case handed it out
                dest.rename(stray)
            git(stray, "remote", "remove", "origin")
            check(sc.pool_reuse(dest, fetch=True) is None and stray.is_dir(),
                  "pool-reuse-skips-a-clone-of-another-repo: a clone with no origin is not handed out")
            mine = root / "mine"
            git(base, "clone", "-q", "--shared", str(store), str(mine))
            git(mine, "remote", "set-url", "origin", str(ours))
            check(sc.pool_reuse(dest, fetch=True) == dest and (dest / "who.txt").read_text() == "ours\n" and stray.is_dir(),
                  "pool-reuse-skips-a-clone-of-another-repo: this repo's idle clone beside it is handed out")


def t_pool_reuse_records_the_clone_it_renamed():
    """A reuse names the clone it renamed and that clone's alternates on its uses.jsonl record."""
    with tempfile.TemporaryDirectory(prefix="pool_record_") as tmp:
        base = Path(tmp)
        store = base / "store.git"
        git(base, "init", "-q", "--bare", "-b", "main", str(store))
        root = base / "pool"
        root.mkdir()
        source = root / "warm-source"
        git(base, "clone", "-q", "--shared", str(store), str(source))
        dest = root / "next"
        rec: dict = {}
        with patch.dict(os.environ, {"RM_OBJSTORE": str(store)}), patch.object(sc, "pool_root", return_value=root), \
                patch.object(sc, "pool_state_files", return_value=[]), \
                patch.object(sc, "clone_idle_s", return_value=0), \
                patch.object(sc, "clone_in_use", return_value=False), patch.object(sc, "clone_unpushed", return_value=[]), \
                patch.object(sc, "refresh"), patch.object(sc, "git"), patch.object(sc, "shed"), \
                patch.object(sc, "clone_of_this_repo", return_value=True), patch.object(sc, "set_identity"):
            reused = sc.pool_reuse(dest, rec=rec)
        check(reused == dest and rec.get("reused_from") == str(source)
              and [os.path.realpath(x) for x in rec.get("reused_alternates", [])] == [os.path.realpath(store / "objects")],
              f"pool-reuse-records-the-clone-it-renamed: the use record names the source and its alternates: {rec}")


def t_the_return_sweep_frees_an_idle_landed_clone_of_another_repo():
    """Archmagi, 2026-12-26: a landed, clean 27 GB HanSolo clone stood 53 h in the pool and rang disk.pool_breach."""
    import scratch_reap as sr
    name = "the-return-sweep-frees-an-idle-landed-clone-of-another-repo"
    with tempfile.TemporaryDirectory(prefix="pool_foreign_") as tmp:
        base = Path(tmp)
        ours, other, root = base / "ours.git", base / "gh/Lmandrake/other.git", base / "pool"
        root.mkdir()
        other.parent.mkdir(parents=True)
        url = "git@github.com:Lmandrake/other.git"      # GitHub is a folder here: a global insteadOf names it
        (base / "gitconfig").write_text(f'[url "file://{base}/gh/"]\n\tinsteadOf = git@github.com:\n')

        def commit(work, path, text):
            (work / path).write_text(text)
            git(work, "add", path)
            git(work, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-q", "-m", text.strip())

        for origin in (ours, other):
            work = base / (origin.stem + "_work")
            git(base, "init", "-q", "--bare", "-b", "main", str(origin))
            git(base, "clone", "-q", str(origin), str(work))
            commit(work, "who.txt", origin.stem + "\n")     # first: two equal root commits in one second share a hash
            commit(work, ".gitignore", "out/\n")
            git(work, "push", "-q", "origin", "HEAD:main")
        names = ("landed", "unpushed", "stashed", "untracked", "ignored", "busy", "fresh", "lender", "run.det", "warm-x")
        git(other, "config", "uploadpack.allowFilter", "true")
        for n in names:
            git(base, "clone", "-q", str(other), str(root / n))
            git(root / n, "remote", "set-url", "origin", url)
        git(base, "clone", "-q", str(ours), str(root / "mine"))
        commit(root / "unpushed", "a.txt", "a\n")
        (root / "stashed/who.txt").write_text("changed\n")
        git(root / "stashed", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "stash", "-q")
        (root / "untracked/new.txt").write_text("x\n")
        (root / "ignored/out").mkdir()
        (root / "ignored/out/film.png").write_text("x\n")
        (root / "landed/__pycache__").mkdir()
        (root / "landed/__pycache__/m.pyc").write_text("x\n")

        class Borrows:
            hold: list = []

            def of(self, c):
                return ["another clone borrows objects from it"] if Path(c).name == "lender" else []

        tip = git(ours, "rev-parse", "main")
        with patch.object(sc, "pool_roots", return_value=[root]), patch.object(sr, "mirror_tips", return_value=[tip]), \
                patch.object(sr, "origin_mirrors", return_value=[ours]), \
                patch.object(sr, "state_dir", return_value=base / "state"), \
                patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": str(base / "gitconfig")}), \
                patch.object(sc, "clone_idle_s", side_effect=lambda c: 60 if c.name == "fresh" else sc.FOREIGN_IDLE_S), \
                patch.object(sc, "clone_in_use", side_effect=lambda c: c.name == "busy"):
            blind = Borrows()
            blind.hold = ["an alternates file cannot be read"]
            sc.return_foreign(blind)
            check((root / "landed").is_dir(), f"{name}: a blind borrower walk frees nothing")
            lines = sc.return_foreign(Borrows())
        left = sorted(c.name for c in root.iterdir())
        check(left == sorted([n for n in names if n != "landed"] + ["mine"]), f"{name}: only the landed clone goes: {left}")
        check(len(lines) == 8 and sum("freed" in x for x in lines) == 1, f"{name}: each such clone gets its line: {lines}")
        with patch.object(sr, "mirror_tips", return_value=[]):
            check("could not look" in " ".join(sc.return_foreign(Borrows())), f"{name}: no mirror is said, nothing goes")


def main() -> int:
    for t in (t_a_pool_of_normal_clones_with_free_disk_is_admitted, t_a_near_full_disk_refuses_a_new_clone,
              t_the_floor_subtracts_the_largest_clone,
              t_the_clone_count_limit_still_refuses, t_the_floor_is_the_disk_low_line,
              t_an_unreadable_floor_refuses_by_name, t_an_invalid_floor_override_refuses_by_name,
              t_a_reading_under_the_floor_is_a_breach,
              t_a_reused_clone_sheds_what_the_last_run_left,
              t_a_reused_clone_keeps_no_pack_of_the_stores_objects, t_pool_reuse_sheds_the_clone,
              t_the_sense_reading_walks_few_clones_a_pass, t_pool_reuse_respects_an_item_named_by_the_old_path,
              t_reuse_ignores_archive_tags, t_pool_reuse_skips_a_clone_that_borrows_another_clone,
              t_pool_reuse_skips_a_clone_of_another_repo, t_pool_reuse_records_the_clone_it_renamed,
              t_the_return_sweep_frees_an_idle_landed_clone_of_another_repo):
        try:
            t()
        except Exception as e:  # noqa: BLE001  a test that raises is a red, named
            check(False, f"{t.__name__} raised {type(e).__name__}: {e}")
    print(f"selftest_pool_floor: {'FAIL ' + str(len(FAILS)) if FAILS else 'PASS'}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
