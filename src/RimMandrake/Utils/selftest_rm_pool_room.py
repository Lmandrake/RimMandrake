#!/usr/bin/env python3
"""Selftest of infrastructure/stevedesktop/rm_ssd/rm_pool_room.py (RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_
EIGHTY_GIG): the hourly count of helper runs SteveDesktop's ~/rm disk still holds. A fake pool in a temp dir; the floor
is set relative to the real free space of that dir (a tmpfs), so ROOM and SHORT are both reached. Exit 0 green, 1 a red.
    python3 selftest_rm_pool_room.py --rev <sha>   the checks against rm_pool_room.py as commit <sha> holds it
                                                   (the class guard's instance: --rev 87c697b3a3^ is red)"""
import importlib.util
import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REL = "infrastructure/stevedesktop/rm_ssd/rm_pool_room.py"
SCRIPT = os.environ.get("RM_POOL_ROOM_UNDER_TEST") or os.path.join(HERE, "..", "..", "..", REL)
SERVICE = os.path.join(HERE, "..", "..", "..", os.path.dirname(REL), "rm-pool-room.service")
FAILS = []


def check(ok, what):
    print("%s %s" % ("PASS" if ok else "FAIL", what))
    if not ok:
        FAILS.append(what)


NO_CLONES_OVERRIDE = object()     # run(clones=...): leave RM_POOL_ROOM_CLONES unset, as the machine's unit does


def run(base, floor, clones=None, slot_rules=None, slots=2, kept_root=None, default_kept=False):
    # the machine's own settings never reach the fake pool: SteveDesktop's testcentre_env.sh sets RM_TREECHECK_SLOTS=1
    # (one check tree since 2026-11-30), and with it inherited 4 checks written for 2 slots read red there
    env = dict(os.environ, RM_TREECHECK_SLOTS=str(slots), RM_POOL_ROOM_DISK=base, RM_POOL_ROOM_CLONES=(clones if isinstance(clones, str) else None) or os.path.join(base, "clones"),
               RM_POOL_ROOM_KEPT=os.path.join(base, "kept"), RM_POOL_ROOM_STATE=os.path.join(base, "state"),
               RM_POOL_ROOM_STORE=os.path.join(base, "store.git"),
               RM_POOL_ROOM_SLOT_RULES=slot_rules or os.path.join(base, "no-slot-rules.json"))
    if clones is NO_CLONES_OVERRIDE:
        env.pop("RM_POOL_ROOM_CLONES")
    else:       # the machine's own large volume never reaches a fake pool that names its clones
        for k in ("RM_BIG_ROOT", "RM_BIG_KINDS", "RM_FAST_ROOT"):
            env.pop(k, None)
    env.pop("RM_POOL_FLOOR_GB", None)
    env.pop("RM_TREECHECK_KEPT_ROOT", None)
    if kept_root is not None:       # the machine's own setting, as testcentre_env.sh exports it: no test override
        env.pop("RM_POOL_ROOM_KEPT")
        env["RM_TREECHECK_KEPT_ROOT"] = kept_root
    if default_kept:
        env.pop("RM_POOL_ROOM_KEPT")
    if floor is not None:
        env["RM_POOL_FLOOR_GB"] = str(floor)
    state_file = os.path.join(base, "state", "pool_room.json")
    if os.path.exists(state_file):
        os.remove(state_file)
    r = subprocess.run([sys.executable, SCRIPT], env=env, capture_output=True, text=True, timeout=600)
    try:
        rec = json.load(open(state_file))
    except (OSError, ValueError):
        rec = {}
    ok_file = os.path.join(base, "state", "pool_room_ok.json")
    return r.returncode, rec, ok_file


def sparse(clone, patterns, on=True):
    """Give a fake clone the slim pattern file and core.sparseCheckout `on`, as `git sparse-checkout set` (on) or a later
    `git sparse-checkout disable` (off: git leaves the pattern file in place) leaves them."""
    with open(os.path.join(clone, ".git", "info", "sparse-checkout"), "w") as f:
        f.write(patterns)
    with open(os.path.join(clone, ".git", "config"), "w") as f:
        f.write("[core]\n\tsparseCheckout = %s\n" % ("true" if on else "false"))


def load(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_store(base):
    """A bare store whose HEAD holds 12 MB of text and 30 MB of media: a slim checkout of it is about 12 MB."""
    work = os.path.join(base, "storework")
    os.makedirs(os.path.join(work, "Textures"))
    with open(os.path.join(work, "code.txt"), "wb") as f:
        f.write(os.urandom(12 * 10**6))
    for name in ("Textures/a.png", "b.wav"):
        with open(os.path.join(work, name), "wb") as f:
            f.write(os.urandom(15 * 10**6))
    g = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-C", work]
    for cmd in (["init", "-q", "-b", "main"], ["add", "-A"], ["commit", "-q", "-m", "s"]):
        subprocess.run(g + cmd, check=True, capture_output=True)
    subprocess.run(["git", "clone", "-q", "--bare", work, os.path.join(base, "store.git")], check=True, capture_output=True)
    shutil.rmtree(work)


def at_rev(rev):
    """Run the checks against rm_pool_room.py as commit `rev` holds it. -> the run's exit code."""
    r = subprocess.run(["git", "-C", HERE, "show", "%s:%s" % (rev, REL)], capture_output=True, text=True)
    if r.returncode:
        print("HARNESS BROKEN: git show %s:%s: %s" % (rev, REL, r.stderr.strip()))
        return 2
    fd, path = tempfile.mkstemp(prefix="poolroom-rev-", suffix=".py", dir=os.path.expanduser("~/.cache"))
    try:
        with os.fdopen(fd, "w") as f:
            f.write(r.stdout)
        return subprocess.run([sys.executable, os.path.abspath(__file__)],
                              env=dict(os.environ, RM_POOL_ROOM_UNDER_TEST=path)).returncode
    finally:
        os.remove(path)


S = {}


def t_the_media_a_slim_clone_leaves_out_are_scratch_clones():
    """The media a slim clone leaves out are scratch_clone's (SLIM_MEDIA, SLIM_PATTERNS)."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    mine = load(SCRIPT, "rm_pool_room")
    sc = load(os.path.join(HERE, "scratch_clone.py"), "scratch_clone")
    check(tuple(getattr(mine, "SLIM_MEDIA", ())) == tuple(sc.SLIM_MEDIA) and mine.SLIM_HEAD == list(sc.SLIM_PATTERNS[:2]),
          "the media a slim clone leaves out are scratch_clone's (SLIM_MEDIA, SLIM_PATTERNS)")


def setup_pool():
    """The fake pool: one 40 MB full clone, 10 MB and 25 MB slim clones, a lock, one 30 MB kept tree."""
    base = S["base"]
    for i, mb in enumerate((40, 10, 25)):
        c = os.path.join(base, "clones", "c%d.det" % i)
        os.makedirs(os.path.join(c, ".git", "info"))
        with open(os.path.join(c, "blob"), "wb") as f:
            f.write(os.urandom(mb * 10**6))
        if i:                                   # c1 (10 MB), c2 (25 MB): slim clones; a new clone counts at the smallest (c1)
            sparse(c, "/*\n!*.png\n!*.jpg\n")
    os.makedirs(os.path.join(base, "clones", "c0.det.lock"))           # a lock, not a clone
    os.makedirs(os.path.join(base, "kept", "rm-treecheck-kept-0"))
    with open(os.path.join(base, "kept", "rm-treecheck-kept-0", "blob"), "wb") as f:
        f.write(os.urandom(30 * 10**6))                                 # one of the 2 machine trees, 30 MB
    free = shutil.disk_usage(base).free / 1e9
    S["free"] = free


def t_the_floor_is_the_pools_floor():
    """RM_POOL_FLOOR_GB, else slot_rules.json's floor; none, or no number: COULD NOT LOOK."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    rc, rec, okf = run(base, None)
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK" and "more_clones" not in rec and not os.path.exists(okf),
          "no floor in the environment and no slot_rules.json: COULD NOT LOOK, no count, no ok reading (%s)"
          % rec.get("why"))
    rules = os.path.join(base, "slot_rules.json")
    with open(rules, "w") as f:
        json.dump({"ops": {"disk_brake_free_gb": round(free - 1.0, 3)}}, f)
    rc, rec, okf = run(base, None, slot_rules=rules)
    # with no RM_POOL_FLOOR_GB in the environment the pool admits by slot_rules.json ops.disk_brake_free_gb, as
    # scratch_clone.pool_floor_bytes does (SteveDesktop's testcentre_env.sh sets RM_POOL_FLOOR_GB, Archmagi sets none)
    check(rc == 0 and rec.get("floor_gb") == round(free - 1.0, 3) and rec.get("verdict") == "ROOM",
          "no floor in the environment: the floor is slot_rules.json's ops.disk_brake_free_gb, as the pool's (%s)"
          % rec.get("why"))
    if os.path.exists(okf):
        os.remove(okf)
    env_floor = round(free + 1.0, 3)
    rc, rec, okf = run(base, env_floor, slot_rules=rules)
    check(rc == 1 and rec.get("floor_gb") == env_floor and rec.get("verdict") == "SHORT" and not os.path.exists(okf),
          "RM_POOL_FLOOR_GB overrides slot_rules.json when both are set (%s)" % rec.get("why"))
    rc, rec, okf = run(base, "abc", slot_rules=rules)
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK" and "more_clones" not in rec and not os.path.exists(okf),
          "non-numeric RM_POOL_FLOOR_GB: COULD NOT LOOK, no fallback to slot_rules.json, no count, no ok reading (%s)"
          % rec.get("why"))
    with open(rules, "w") as f:
        json.dump({"ops": {"disk_brake_free_gb": True}}, f)
    rc, rec, okf = run(base, None, slot_rules=rules)
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK" and "more_clones" not in rec and not os.path.exists(okf),
          "a slot_rules.json floor that is no number: COULD NOT LOOK (%s)" % rec.get("why"))


def t_the_room_is_read_on_the_pools_disk():
    """The pool on another disk than the kept trees: its own disk's free space."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    if shm and os.stat(home_cache).st_dev != os.stat(base).st_dev:
        other = tempfile.mkdtemp(prefix="poolroom-other-", dir=home_cache)
        try:
            c = os.path.join(other, "clones", "s.det")
            os.makedirs(os.path.join(c, ".git", "info"))
            with open(os.path.join(c, "blob"), "wb") as f:
                f.write(os.urandom(5 * 10**6))
            sparse(c, "/*\n!*.png\n")
            ofree = shutil.disk_usage(other).free / 1e9
            rc, rec, okf = run(base, round(ofree - 1.0, 3), clones=os.path.join(other, "clones"))
            # the pool's folder on another filesystem than the kept check trees: the room is read on the pool's
            # disk, and a check tree still owed on the other disk takes none of it; a full clone on the pool's
            # disk is still sized by the kept check tree
            check(abs(rec.get("free_gb", -1) - ofree) < 0.05 and rec.get("kept_trees_owed_gb") == 0
                  and abs(rec.get("full_clone_gb", 0) - 0.03) < 0.005 and rec.get("verdict") == "ROOM",
                  "the pool on another disk than the kept trees: free space read on the pool's disk, no owed check tree taken "
                  "from it, full clone still sized by the kept tree (%s)" % rec.get("why"))
            if os.path.exists(okf):
                os.remove(okf)
            # Tight margin on the quiet tmpfs pool with the kept tree on the other disk: proves the 30 MB kept tree is
            # subtracted as the full-clone reserve across disks (8 more / SHORT, never the 13 / ROOM of a 5 MB reserve)
            other_kept = os.path.join(other, "kept", "rm-treecheck-kept-0")
            os.makedirs(other_kept)
            with open(os.path.join(other_kept, "blob"), "wb") as f:
                f.write(os.urandom(30 * 10**6))
            slim_pool = os.path.join(base, "slim-pool")
            sc = os.path.join(slim_pool, "s.det")
            os.makedirs(os.path.join(sc, ".git", "info"))
            with open(os.path.join(sc, "blob"), "wb") as f:
                f.write(os.urandom(5 * 10**6))
            sparse(sc, "/*\n!*.png\n")
            try:
                bfree = shutil.disk_usage(base).free / 1e9
                rc, rec, okf = run(base, round(bfree - 0.07, 4), clones=slim_pool,
                                   kept_root=os.path.join(other, "kept"))
                check(rc == 1 and rec.get("verdict") == "SHORT" and rec.get("kept_trees_owed_gb") == 0
                      and abs(rec.get("full_clone_gb", 0) - 0.03) < 0.005 and rec.get("more_clones", 99) <= 9
                      and not os.path.exists(okf),
                      "a slim-only pool on another disk than the kept tree: 70 MB over floor reserves the 30 MB kept tree "
                      "(SHORT, <=9 more), never just the 5 MB slim clone (%s)" % rec.get("why"))
                if os.path.exists(okf):
                    os.remove(okf)
            finally:
                shutil.rmtree(slim_pool, True)
        finally:
            shutil.rmtree(other, True)
    else:
        check(False, "HARNESS: no tmpfs (/dev/shm) beside ~/.cache, so no second filesystem to put the pool on")


def t_the_room_is_read_where_the_machine_puts_run_clones():
    """A machine with a large volume (RM_BIG_ROOT, RM_BIG_KINDS with helper: work_disk.py) makes its run clones under
    <big root>/runs/clones. With no RM_POOL_ROOM_CLONES the room is read there, not on <disk>/runs/clones: on
    2026-12-13 SteveDesktop's runs were on the 295 GB volume (252 GB free) and the reading counted the three old spares
    on the 79 GB disk, SHORT at 9 runs, and broke the live promise for a room that was there."""
    base, shm, home_cache = S["base"], S["shm"], S["home_cache"]
    if not (shm and os.stat(home_cache).st_dev != os.stat(base).st_dev):
        check(False, "HARNESS: no tmpfs (/dev/shm) beside ~/.cache, so no second filesystem to be the large volume")
        return
    big = tempfile.mkdtemp(prefix="poolroom-big-", dir=home_cache)
    saved = {k: os.environ.get(k) for k in ("RM_BIG_ROOT", "RM_BIG_KINDS", "RM_FAST_ROOT")}
    try:
        c = os.path.join(big, "runs", "clones", "s.det")
        os.makedirs(os.path.join(c, ".git", "info"))
        with open(os.path.join(c, "blob"), "wb") as f:
            f.write(os.urandom(5 * 10**6))
        sparse(c, "/*\n!*.png\n")
        os.makedirs(os.path.join(base, "runs", "clones"), exist_ok=True)
        bfree = shutil.disk_usage(big).free / 1e9
        os.environ.update(RM_BIG_ROOT=big, RM_BIG_KINDS="scratch,helper,mod", RM_FAST_ROOT=base)
        rc, rec, okf = run(base, round(bfree - 1.0, 3), clones=NO_CLONES_OVERRIDE)
        want = os.path.join(big, "runs", "clones")
        check(rec.get("pool_disk") == want and rec.get("clones_now") == 1 and abs(rec.get("free_gb", -1) - bfree) < 0.05,
              "the-room-is-read-where-the-machine-puts-run-clones: helper on the large volume -> pool %s, %s clones, "
              "%s GB free (want %s, 1 clone, %.2f GB)" % (rec.get("pool_disk"), rec.get("clones_now"), rec.get("free_gb"),
                                                         want, bfree))
        os.environ["RM_BIG_KINDS"] = "scratch"
        rc, rec, okf2 = run(base, 0.001, clones=NO_CLONES_OVERRIDE)
        check(rec.get("pool_disk") == os.path.join(base, "runs", "clones"),
              "the-room-is-read-where-the-machine-puts-run-clones: helper not on the large volume -> the pool stays "
              "<disk>/runs/clones (got %s)" % rec.get("pool_disk"))
        for f in (okf, okf2):
            if os.path.exists(f):
                os.remove(f)
    finally:
        for k, v in saved.items():
            os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        shutil.rmtree(big, True)
        shutil.rmtree(os.path.join(base, "runs"), True)


def t_a_new_clone_counts_at_a_slim_clones_size():
    """ROOM and SHORT, each new clone at a slim clone's size, the owed tree reserved."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    rc, rec, okf = run(base, round(free - 1.0, 3))
    # 1 GB over the floor, less the largest clone (40 MB) and the missing machine tree (30 MB): 0.93 GB of 10 MB slim
    # clones is about 93 more, never the 23 a count by the largest clone gives
    check(rc == 0 and rec.get("verdict") == "ROOM" and rec.get("clones_now") == 3 and 80 <= rec.get("more_clones", 0) <= 100
          and abs(rec.get("largest_clone_gb", 0) - 0.04) < 0.005 and abs(rec.get("full_clone_gb", 0) - 0.04) < 0.005
          and abs(rec.get("new_clone_gb", 0) - 0.01) < 0.003
          and abs(rec.get("kept_trees_owed_gb", 0) - 0.03) < 0.005 and os.path.exists(okf),
          "1 GB over the floor: ROOM, each new clone counted at a slim clone's size, the second machine tree reserved, "
          "the lock not counted, the ok reading written (%s)" % rec.get("why"))
    os.remove(okf)
    rc, rec, okf = run(base, round(free - 1.0, 3), slots=1)
    # one tree-check slot (SteveDesktop since 2026-11-30): the one kept tree is there, so no tree is owed
    check(rc == 0 and rec.get("kept_trees_owed_gb") == 0 and rec.get("verdict") == "ROOM" and os.path.exists(okf),
          "one tree-check slot and its kept tree there: no check tree owed, ROOM (%s)" % rec.get("why"))
    os.remove(okf)
    now = shutil.disk_usage(base).free / 1e9
    rc, rec, okf = run(base, round(now - 0.095, 4))    # 95 MB above floor: less 30 MB owed and 40 MB largest clone -> 3 more (30 MB kept-only gives 4)
    check(rc == 1 and rec.get("verdict") == "SHORT" and rec.get("more_clones") == 3
          and rec.get("runs_it_holds", 99) < 10 and not os.path.exists(okf),
          "95 MB over the floor: largest clone (40 MB) > kept tree (30 MB) leaves 3 more, SHORT and no ok reading (%s)"
          % rec.get("why"))
    rc, rec, okf = run(base, round(free + 1.0, 3))     # under the floor already: no more
    check(rc == 1 and rec.get("more_clones") == 0, "under the floor: 0 more clones (%s)" % rec.get("why"))


def t_a_full_clone_never_sizes_a_new_clone():
    """A full clone, one with a leftover slim pattern file included, never sizes a new clone."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    shutil.rmtree(os.path.join(base, "clones", "c1.det"))
    shutil.rmtree(os.path.join(base, "clones", "c2.det"))
    rc, rec, okf = run(base, round(free - 1.0, 3))
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK" and "more_clones" not in rec,
          "only a full clone and no store: no slim size to count by, COULD NOT LOOK, never a count by the full "
          "clone (%s)" % rec.get("why"))
    # SteveDesktop 2026-11-30: three parked warm spares, each full (5.5 GB, core.sparseCheckout false) with the slim
    # pattern file still in .git/info (git sparse-checkout disable leaves it), read as slim: a new clone was sized at
    # 5.53 GB 'from a slim clone' where a slim clone is about 1.5 GB, and the pool read SHORT
    sparse(os.path.join(base, "clones", "c0.det"), "/*\n!*.png\n!*.jpg\n", on=False)
    rc, rec, okf = run(base, round(free - 1.0, 3))
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK" and "more_clones" not in rec,
          "a full clone that kept the slim pattern file (sparse checkout off) is not slim: it never sizes a new "
          "clone (%s)" % rec.get("why"))
    make_store(base)
    rc, rec, okf = run(base, round(free - 1.0, 3))
    # SteveDesktop 2026-11-26 18:58-20:58: the pool held one parked full warm spare (5.1 GB) and the check counted
    # every new clone at 5.1 GB (SHORT, 6 runs). A helper takes that spare and makes it slim (detached_helper.take_clone),
    # so a new clone is a slim checkout of the store's HEAD: about 12 MB here, never the 40 MB full clone
    check(rc == 0 and rec.get("verdict") == "ROOM" and abs(rec.get("new_clone_gb", 0) - 0.01) < 0.003
          and rec.get("new_clone_from") == "store" and 60 <= rec.get("more_clones", 0) <= 80,
          "only a full clone in the pool: a new clone counted at the store's slim checkout, ROOM (%s)" % rec.get("why"))


def t_a_pool_of_slim_clones_reserves_for_a_full_one():
    """Guardian 2027-01-01: at 10:20 AM the reading said ROOM for 12 runs, by the largest of five slim clones (2.7 GB). Then one run
    took a full clone (8.9 GB), which pool_admit subtracts at each admission, and at 10:42 a launch was refused with the last reading
    still ROOM. A full clone is as large as a kept check tree."""
    base = S["base"]
    for n in ("c0.det", "c2.det"):          # the 10 MB slim clone stays
        os.rename(os.path.join(base, "clones", n), os.path.join(base, "away-" + n))
    try:
        now = shutil.disk_usage(base).free / 1e9
        rc, rec, okf = run(base, round(now - 0.13, 4), slots=1)
        # 130 MB over the floor: less a full clone (the 30 MB kept tree) 100 MB is about 10 slim clones, less a slim one about 12
        check(rec.get("largest_clone_gb", 1) < 0.02 and abs(rec.get("full_clone_gb", 0) - 0.03) < 0.005 and 9 <= rec.get("more_clones", 0) <= 11,
              "a pool of slim clones: the room that one full clone takes is reserved (%s)" % rec.get("why"))
    finally:
        for n in ("c0.det", "c2.det"):
            os.rename(os.path.join(base, "away-" + n), os.path.join(base, "clones", n))


def t_an_empty_pool_counts_by_the_stores_slim_checkout():
    """An empty pool: the store's slim checkout sizes a new clone."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    shutil.rmtree(os.path.join(base, "clones"))
    os.makedirs(os.path.join(base, "clones"))
    rc, rec, okf = run(base, round(free - 1.0, 3))
    # SteveDesktop 2026-11-26 17:57: an empty pool read COULD_NOT_LOOK, and the live promise aged
    check(rc == 0 and rec.get("verdict") == "ROOM" and rec.get("clones_now") == 0 and rec.get("largest_clone_gb") == 0
          and rec.get("new_clone_from") == "store", "an empty pool: counted by the store's slim checkout, ROOM (%s)"
          % rec.get("why"))
    new = (-(-12 * 10**6 // 4096) + 2) * 4096 / 1e9     # the slim checkout: code.txt and 2 folders, a 4 KiB block each
    free = shutil.disk_usage(base).free / 1e9
    rc, rec, okf = run(base, round(free - 0.03 - 0.03 - 9.5 * new, 4))      # an owed tree, and a full clone's reserve
    # pool_admit subtracts the largest clone from each admission: an empty pool admits its first clone at margin >= 0,
    # then each next one only while margin - its predecessors >= that one, so margin / new of 9.5 admits 9, not 10
    check(rec.get("more_clones") == 9 and rec.get("verdict") == "SHORT",
          "an empty pool with room for 9.5 slim clones: 9 more, SHORT, never the 10 that +1 gives (%s)" % rec.get("why"))
    S["free"] = free


def t_owed_check_trees_are_reserved_at_a_full_checkout():
    """With no kept tree, each owed check tree is a full checkout."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    shutil.rmtree(os.path.join(base, "kept"))
    rc, rec, okf = run(base, round(free - 1.0, 3))
    # with no kept tree to size them by, the 2 machine check trees still owed are full checkouts of the store's HEAD
    # (12 MB of text and 30 MB of media here), never the largest clone of an empty pool (0)
    check(rc == 0 and abs(rec.get("kept_trees_owed_gb", 0) - 0.084) < 0.005,
          "no kept tree and an empty pool: the 2 owed check trees reserved at a full checkout each (%s)" % rec.get("why"))


def t_the_kept_trees_are_read_where_publish_keeps_them():
    """RM_TREECHECK_KEPT_ROOT names the kept trees' folder: its trees are read, and a stale tree left in the old folder
    (<disk>/treecheck-kept) is neither a kept tree nor a reason to owe one."""
    base, free = S["base"], S["free"]
    trees, old = os.path.join(base, "trees"), os.path.join(base, "treecheck-kept")
    try:
        for n in ("rm-treecheck-kept-0", "rm-treecheck-kept-1"):
            os.makedirs(os.path.join(trees, n))
            with open(os.path.join(trees, n, "blob"), "wb") as f:
                f.write(os.urandom(10**6))
        os.makedirs(os.path.join(old, "rm-treecheck-kept-0"))
        with open(os.path.join(old, "rm-treecheck-kept-0", "blob"), "wb") as f:
            f.write(os.urandom(30 * 10**6))
        rc, rec, okf = run(base, round(free - 1.0, 3), slots=2, kept_root=trees)
        check(sorted(rec.get("kept_trees", {})) == ["rm-treecheck-kept-0", "rm-treecheck-kept-1"]
              and max(rec.get("kept_trees", {"x": 1}).values()) < 0.005 and rec.get("kept_trees_owed_gb") == 0
              and rec.get("kept_root") == trees,
              "RM_TREECHECK_KEPT_ROOT: its two trees are read, the stale 30 MB tree in the old folder is not, none owed "
              "(kept_trees %s, owed %s, root %s)" % (rec.get("kept_trees"), rec.get("kept_trees_owed_gb"), rec.get("kept_root")))
        if os.path.exists(okf):
            os.remove(okf)
    finally:
        shutil.rmtree(trees, True)
        shutil.rmtree(old, True)


def t_only_configured_slot_trees_count_toward_the_reserve():
    """After a slot-count change, a leftover tree cannot stand in for a missing slot."""
    base = S["base"]
    stale = os.path.join(base, "kept", "rm-treecheck-kept-2")
    os.makedirs(stale)
    with open(os.path.join(stale, "blob"), "wb") as f:
        f.write(os.urandom(50 * 10**6))
    try:
        rc, rec, okf = run(base, round(S["free"] - 1.0, 3))
        check(rc == 0 and rec.get("kept_trees_owed_gb") == 0.03
              and "rm-treecheck-kept-2" not in rec.get("kept_trees", {}),
              "slot 1 is still owed at 30 MB when a 50 MB stale slot 2 is present (%s)" % rec.get("why"))
        if os.path.exists(okf):
            os.remove(okf)
    finally:
        shutil.rmtree(stale)


def t_admission_uses_unrounded_free_space():
    """Nine existing clones reach the target only if the next admission clears the floor."""
    room = load(SCRIPT, "pool_room_threshold")
    for free, verdict, more in ((12_999_000_000, "SHORT", 0), (13_001_000_000, "ROOM", 1)):
        with patch.object(room, "read_floor", return_value=(12, "fixture")), \
                patch.object(room.os, "statvfs", return_value=SimpleNamespace(f_bavail=free, f_frsize=1, f_blocks=80_000_000_000)), \
                patch.object(room.os, "listdir", return_value=[str(n) for n in range(9)]), \
                patch.object(room.os.path, "isdir", side_effect=lambda path: path.endswith("/.git")), \
                patch.object(room, "du_bytes", return_value=1_000_000_000), \
                patch.object(room, "is_slim", return_value=True), \
                patch.object(room, "same_disk", return_value=False):
            rec = room.measure()
        check(rec.get("verdict") == verdict and rec.get("more_clones") == more,
              "%d bytes free with a 12 GB floor and a 1 GB largest clone: %s, %d more (%s)"
              % (free, verdict, more, rec.get("why")))


def t_kept_root_defaults_to_the_disks_treecheck_kept():
    base = S["base"]
    trees = os.path.join(base, "treecheck-kept")
    os.makedirs(os.path.join(trees, "rm-treecheck-kept-0"))
    try:
        _, rec, _ = run(base, round(S["free"] - 1.0, 3), slots=1, default_kept=True)
        check(rec.get("kept_root") == trees and list(rec.get("kept_trees", {})) == ["rm-treecheck-kept-0"]
              and rec.get("kept_trees_owed_gb") == 0,
              "with both kept-root settings unset, read the slot tree under <disk>/treecheck-kept (%s)"
              % rec.get("kept_root"))
    finally:
        shutil.rmtree(trees)


def t_service_reads_with_the_runner_environment_and_script():
    with open(SERVICE) as f:
        starts = [shlex.split(line.removeprefix("ExecStart=")) for line in f if line.startswith("ExecStart=")]
    runner = "%h/rm/runner/infrastructure/stevedesktop/"
    want = ["/bin/bash", "-c", ". " + runner + "testcentre_env.sh && exec /usr/bin/python3 " + runner + "rm_ssd/rm_pool_room.py"]
    check(starts == [want], "the timer sources the runner environment and executes the runner's room script (%s)" % starts)


def t_no_size_to_count_by_is_could_not_look():
    """No store and no slim clone, or no pool folder: COULD NOT LOOK."""
    base, shm, home_cache, free = S["base"], S["shm"], S["home_cache"], S["free"]
    shutil.rmtree(os.path.join(base, "store.git"))
    rc, rec, okf = run(base, 1)
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK", "an empty pool and no store give no size to count by: "
          "COULD NOT LOOK, never a count (%s)" % rec.get("why"))
    shutil.rmtree(os.path.join(base, "clones"))
    rc, rec, okf = run(base, 1)
    check(rc == 5 and rec.get("verdict") == "COULD_NOT_LOOK", "no pool folder: COULD NOT LOOK (%s)" % rec.get("why"))


def main():
    if "--rev" in sys.argv:
        return at_rev(sys.argv[sys.argv.index("--rev") + 1])
    # The fake pool sits on a tmpfs that only this test writes: on a disk other runs write, free space moved between the
    # reading and the run, and the 100 MB and 9.5-clone margins came out wrong (seen red twice in 4 runs on Archmagi,
    # 2026-11-29). The second filesystem, for the pool-on-another-disk check, is ~/.cache.
    shm = "/dev/shm" if os.path.isdir("/dev/shm") and os.access("/dev/shm", os.W_OK) else None
    home_cache = os.path.expanduser("~/.cache")
    base = tempfile.mkdtemp(prefix="poolroom-", dir=shm or home_cache)
    S.update(base=base, shm=shm, home_cache=home_cache, free=None)
    try:
        for t in (t_the_media_a_slim_clone_leaves_out_are_scratch_clones, setup_pool, t_the_floor_is_the_pools_floor,
                  t_the_room_is_read_on_the_pools_disk, t_the_room_is_read_where_the_machine_puts_run_clones,
                  t_a_new_clone_counts_at_a_slim_clones_size, t_a_pool_of_slim_clones_reserves_for_a_full_one,
                  t_only_configured_slot_trees_count_toward_the_reserve, t_admission_uses_unrounded_free_space,
                  t_kept_root_defaults_to_the_disks_treecheck_kept, t_service_reads_with_the_runner_environment_and_script,
                  t_a_full_clone_never_sizes_a_new_clone, t_an_empty_pool_counts_by_the_stores_slim_checkout,
                  t_owed_check_trees_are_reserved_at_a_full_checkout, t_the_kept_trees_are_read_where_publish_keeps_them,
                  t_no_size_to_count_by_is_could_not_look):
            try:
                t()
            except Exception as e:      # a crash of one step is a red of that promise, named (the later steps build on it)
                check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
    finally:
        shutil.rmtree(base, True)
    print("RESULT: %s" % ("GREEN" if not FAILS else "RED, %d failing" % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
