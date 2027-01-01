#!/usr/bin/env python3
"""rm_pool_room.py - how many helper runs can SteveDesktop's run-clone pool still hold?
(RIMMANDRAKE_SHRINK_STEVEDESKTOP_CLONES_FOUR_FILL_ITS_EIGHTY_GIG, RIMMANDRAKE_WIDEN_STEVEDESKTOP_WORK_DISK_EIGHTY_GIG_CAPS_RUNS)

Run by rm-pool-room.timer (systemd --user, hourly), beside rm-ssd-check.timer. Reads the disk that holds the pool's
clones folder (~/rm/runs/clones, on the NVMe ~/rm disk: RUNBOOK "Rule: the clones stay on this disk"): its free
space, the pool's disk floor (RM_POOL_FLOOR_GB, 12 by testcentre_env.sh, when it is set, else slot_rules.json ops.disk_brake_free_gb, as
scratch_clone.pool_floor_bytes reads it), the size of every pool clone and of the machine's kept check trees
(publish.py kept_root). A kept check tree still owed takes room only when the kept trees' folder is on the pool's disk. The pool admits a new clone while
free - largest clone - floor >= 0 (scratch_clone.pool_admit), and each one it admits takes a new clone's size, so the
disk still holds
    more = floor(margin / new) + 1   (0 when margin < 0),   margin = free - floor - full - owed
more clones (an empty pool: max(1, floor(margin / new)), as its first clone becomes the largest). `full` is the
largest clone, or a kept check tree when that is larger: any run may ask for a full clone, and it is then the largest. `new` is the smallest slim clone in the pool (a helper's clone is slim: detached_helper.clone_full), else
the slim checkout of the store's HEAD, counted from `git ls-tree` (each file and folder rounded up to a 4 KiB block;
1.479 GB where a real slim clone's tree read 1.469 GB by du, 2026-11-26). The pool's other clones never size a new one:
a parked warm spare is full, and a helper that takes it makes it slim (detached_helper.take_clone). `owed` is the machine's kept check trees not made yet (KEPT_TREES of them, each the size of the largest
one there, else of a full checkout of the store's HEAD): the first publishes make them, and they stay.
Writes ~/.local/state/rm-ssd/pool_room.json on every run, with one verdict:
    ROOM            the clones there now plus `more` reach TARGET_RUNS
    SHORT           they do not
    COULD_NOT_LOOK  a reading could not be taken (the cause is in `why`): never a count
and writes pool_room_ok.json ONLY on ROOM, so the live promise
`unit=rm-pool-room.timer reading=/home/mandrake/.local/state/rm-ssd/pool_room_ok.json max_age=3h`
goes stale, and breaks, as soon as the disk cannot hold TARGET_RUNS. Exit 0 ROOM, 1 SHORT, 5 could not look.
With no RM_POOL_ROOM_CLONES the pool is where work_disk.py puts a helper clone (RM_BIG_ROOT, RM_BIG_KINDS).
Env overrides (the selftest): RM_POOL_ROOM_DISK, RM_POOL_ROOM_CLONES, RM_POOL_ROOM_KEPT, RM_POOL_ROOM_STATE,
RM_POOL_ROOM_STORE, RM_POOL_ROOM_SLOT_RULES.
"""
import json
import os
import subprocess
import sys
import time

DISK = os.environ.get("RM_POOL_ROOM_DISK", "/home/mandrake/rm")


def pool_clones():
    """-> the folder where this machine makes a helper run's clone: <big root>/runs/clones when the machine puts the
    kind `helper` on a usable large volume (work_disk.py, the one decider of a kind's disk), else <DISK>/runs/clones.
    Before this read work_disk, SteveDesktop's runs moved to the 295 GB volume (2026-12-12) and the reading went on
    counting the 79 GB disk: SHORT at 9 runs with 252 GB free where the runs were."""
    here = os.path.dirname(os.path.abspath(__file__))
    sys.path.insert(0, os.path.join(here, "..", "..", "..", "src", "RimMandrake", "Utils"))
    import work_disk
    return os.path.join(str(work_disk.root_for("helper", fast=DISK)), "runs", "clones")


CLONES = os.environ.get("RM_POOL_ROOM_CLONES") or pool_clones()
# publish.py kept_root(): RM_TREECHECK_KEPT_ROOT (testcentre_env.sh), else <disk>/treecheck-kept. Read from the setting, not
# the old folder: after the trees moved to ~/rm-trees (2026-12-03) this read the stale tree left in ~/rm/treecheck-kept and
# owed a 5.8 GB tree on the pool's disk that lives on the other one
# (RIMMANDRAKE_RESTORE_STEVEDESKTOP_CLONE_ROOM_POOL_REFUSES_NEW_RUNS).
KEPT = (os.environ.get("RM_POOL_ROOM_KEPT") or os.environ.get("RM_TREECHECK_KEPT_ROOT")
        or os.path.join(DISK, "treecheck-kept"))
STORE = os.environ.get("RM_POOL_ROOM_STORE", os.path.join(DISK, "store.git"))
STATE = os.environ.get("RM_POOL_ROOM_STATE", os.path.expanduser("~/.local/state/rm-ssd"))
_DEFAULT_SLOT_RULES = os.path.join(DISK, "runner", "src", "RimMandrake", "Utils", "slot_rules.json")
SLOT_RULES = os.environ.get("RM_POOL_ROOM_SLOT_RULES", _DEFAULT_SLOT_RULES)
FLOOR_KEY = "disk_brake_free_gb"    # scratch_clone.FLOOR_KEY
TARGET_RUNS = 10    # the owner's goal (2026-11-25): SteveDesktop's allocator allows 10 runs; the disk must hold them
KEPT_TREES = int(os.environ.get("RM_TREECHECK_SLOTS") or 2)     # publish.py kept_n(): one per tree-check slot
SLIM_HEAD = ["/*", "!*.png"]    # the first lines of scratch_clone.SLIM_PATTERNS, as a slim clone's sparse-checkout holds them
SLIM_MEDIA = ("png", "jpg", "jpeg", "webp", "gif", "bmp", "tga", "dds", "psd", "wav", "ogg", "mp3", "mp4")  # scratch_clone's
GB = 10**9
BLOCK = 4096
LS_TREE_TIMEOUT_S = 600  # budget: danger=a git that never returns holds the oneshot unit active, so no later run fires; evidence=none seen for git here, the same class as DU_TIMEOUT_S; longest=1.4s (ls-tree of store.git HEAD on SteveDesktop, 2026-11-26), so 600 s is far over 10 times it
DU_TIMEOUT_S = 1800  # budget: danger=a du that never returns holds the timer's oneshot unit active, so no later run fires; evidence=Windows-side calls from SteveDesktop have hung (RUNBOOK); longest=1.2s (one measured run, du of a 1.45 GB slim clone on Archmagi, 2026-11-25); one du per clone, so 1800 s is far over 10 times any one


def is_slim(clone):
    """True when the clone's sparse checkout is on and holds the slim patterns. `git sparse-checkout disable` (a full
    clone: scratch_clone.shape) leaves the pattern file in place, so the file alone is no sign: on 2026-11-30 three full
    warm spares (5.5 GB) on SteveDesktop read slim, and a new clone was sized at 5.53 GB where a slim one is 1.5 GB."""
    try:
        with open(os.path.join(clone, ".git", "info", "sparse-checkout")) as f:
            if f.read().split()[:2] != SLIM_HEAD:
                return False
    except OSError:
        return False
    r = subprocess.run(["git", "config", "--file", os.path.join(clone, ".git", "config"), "--type=bool", "--get",
                        "core.sparseCheckout"], capture_output=True, text=True, timeout=DU_TIMEOUT_S)
    return r.returncode == 0 and r.stdout.strip() == "true"


def du_bytes(path):
    """-> allocated bytes of path (du -s, hard links counted once), or raises."""
    r = subprocess.run(["du", "-s", "--block-size=1", path], capture_output=True, text=True, timeout=DU_TIMEOUT_S)
    if r.returncode != 0 or not r.stdout.split():
        raise RuntimeError("du %s rc=%d: %s" % (path, r.returncode, r.stderr.strip()[-200:]))
    return int(r.stdout.split()[0])


def read_floor():
    """-> (floor GB, where it came from) or (None, why not): RM_POOL_FLOOR_GB when set, else
    slot_allocator.ops.disk_brake_free_gb from the control store (or pushed snapshot on SteveDesktop),
    as scratch_clone.pool_floor_bytes reads it. No fallback number."""
    env = os.environ.get("RM_POOL_FLOOR_GB", "").strip()
    if env:
        try:
            return float(env), "RM_POOL_FLOOR_GB"
        except ValueError:
            return None, "RM_POOL_FLOOR_GB is %r, not a number" % env
    custom_file = os.path.realpath(SLOT_RULES) != os.path.realpath(_DEFAULT_SLOT_RULES)
    try:
        if custom_file:
            utils = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "RimMandrake", "Utils"))
            if utils not in sys.path:
                sys.path.insert(0, utils)
            import slot_allocator as SA
            v = SA.load_rules(SLOT_RULES)["ops"][FLOOR_KEY]
            src = "slot_rules.json ops.%s" % FLOOR_KEY
        else:
            rimflow = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "src", "RimMandrake", "rimflow"))
            if rimflow not in sys.path:
                sys.path.insert(0, rimflow)
            import control_settings as CS
            v = CS.setting("slot_allocator.ops.disk_brake_free_gb")
            src = "control store slot_allocator.ops.%s" % FLOOR_KEY
    except Exception as e:
        return None, "no RM_POOL_FLOOR_GB and %s ops.%s cannot be read: %s: %s" % (SLOT_RULES, FLOOR_KEY,
                                                                                 type(e).__name__, e)
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        return None, "no RM_POOL_FLOOR_GB and %s ops.%s is %r, not a number" % (SLOT_RULES, FLOOR_KEY, v)
    return float(v), src


def same_disk(a, b):
    """True when `a` (or its nearest existing parent) is on the filesystem that holds `b`."""
    while not os.path.exists(a) and os.path.dirname(a) != a:
        a = os.path.dirname(a)
    return os.stat(a).st_dev == os.stat(b).st_dev


def checkout_bytes(store, slim):
    """-> the bytes a checkout of `store`'s HEAD allocates: each file (a slim one keeps no SLIM_MEDIA) and each folder,
    rounded up to a block. Raises on a git failure."""
    r = subprocess.run(["git", "--git-dir", store, "ls-tree", "-r", "-t", "-l", "-z", "--full-tree", "HEAD"],
                       capture_output=True, text=True, timeout=LS_TREE_TIMEOUT_S)
    if r.returncode != 0:
        raise RuntimeError("git ls-tree in %s rc=%d: %s" % (store, r.returncode, r.stderr.strip()[-200:]))
    media = tuple("." + e for e in SLIM_MEDIA)
    total = 0
    for line in filter(None, r.stdout.split("\0")):     # -z: a path is never quoted, so its extension reads true
        meta, _, path = line.partition("\t")
        kind, size = meta.split()[1], meta.split()[3]
        if kind == "tree":
            total += BLOCK
        elif kind == "blob" and not (slim and path.rsplit("/", 1)[-1].endswith(media)):
            total += -(-int(size) // BLOCK) * BLOCK
    return total


def measure():
    rec = {"schema": "steve.pool_room/1", "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "disk": DISK,
           "target_runs": TARGET_RUNS}
    floor, why = read_floor()
    if floor is None:
        return dict(rec, verdict="COULD_NOT_LOOK", why=why)
    try:
        floor_bytes = int(floor * GB)
    except (ValueError, OverflowError):
        return dict(rec, verdict="COULD_NOT_LOOK", why="floor from %s is not a finite byte count: %s" % (why, floor))
    rec["floor_gb"], rec["floor_from"] = floor, why
    try:
        st = os.statvfs(CLONES)
    except OSError as e:
        return dict(rec, verdict="COULD_NOT_LOOK", why="statvfs %s: %s" % (CLONES, e))
    rec["pool_disk"] = CLONES
    rec["kept_root"] = KEPT
    free = st.f_bavail * st.f_frsize
    rec["free_gb"] = round(free / GB, 2)
    rec["size_gb"] = round(st.f_blocks * st.f_frsize / GB, 2)
    try:
        names = sorted(n for n in os.listdir(CLONES) if os.path.isdir(os.path.join(CLONES, n, ".git")))
    except OSError as e:
        return dict(rec, verdict="COULD_NOT_LOOK", why="the pool %s cannot be listed: %s" % (CLONES, e))
    try:
        sizes = {n: du_bytes(os.path.join(CLONES, n)) for n in names}
        kept = {}
        for slot in range(KEPT_TREES):
            name = "rm-treecheck-kept-%d" % slot
            path = os.path.join(KEPT, name)
            if os.path.isdir(path):
                kept[name] = du_bytes(path)
        rec["kept_trees"] = {n: round(b / GB, 2) for n, b in kept.items()}
    except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
        return dict(rec, verdict="COULD_NOT_LOOK", why="a size could not be read: %s: %s" % (type(e).__name__, e))
    rec["clones"] = {n: round(b / GB, 2) for n, b in sizes.items()}
    rec["clones_now"] = len(names)
    largest = max(sizes.values(), default=0)
    slim = [b for n, b in sizes.items() if is_slim(os.path.join(CLONES, n))]
    if slim:
        new, rec["new_clone_from"] = min(slim), "a slim clone"
    else:
        try:
            new, rec["new_clone_from"] = checkout_bytes(STORE, slim=True), "store"
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
            return dict(rec, verdict="COULD_NOT_LOOK", why="the pool holds no slim clone and the store's slim checkout "
                        "cannot be sized, so no clone size is known to count by: %s: %s" % (type(e).__name__, e))
    owed_n = max(0, KEPT_TREES - len(kept)) if same_disk(KEPT, CLONES) else 0
    if kept or not owed_n:
        tree = max(kept.values(), default=0)
    else:
        try:
            tree = checkout_bytes(STORE, slim=False)      # a kept check tree is a full checkout (publish.py)
        except (OSError, RuntimeError, subprocess.TimeoutExpired) as e:
            return dict(rec, verdict="COULD_NOT_LOOK", why="no kept check tree is there to size the %d owed ones by, and "
                        "the store's full checkout cannot be sized: %s: %s" % (owed_n, type(e).__name__, e))
    owed = owed_n * tree
    rec.update(largest_clone_gb=round(largest / GB, 2), new_clone_gb=round(new / GB, 2),
               kept_trees_owed_gb=round(owed / GB, 2))
    # one run that asks for a full clone (as large as a kept check tree) becomes the largest, which each admission subtracts:
    # on 2027-01-01 that took the reading from 12 runs to a refused launch in 22 minutes
    full = max(largest, *kept.values()) if kept and same_disk(KEPT, CLONES) else largest
    rec["full_clone_gb"] = round(full / GB, 2)
    margin = free - floor_bytes - full - owed
    if margin < 0:
        more = 0
    elif new <= 0:
        more = None     # a new clone sized at 0 bytes: the count is unknown, never infinite
    elif names:
        more = margin // new + 1
    else:   # the first clone is admitted at margin >= 0 and then is the largest, which each later admission subtracts
        more = max(1, margin // new)
    if more is None:
        return dict(rec, verdict="COULD_NOT_LOOK", why="a new clone sizes at 0 bytes (from %s), so the count is unknown "
                    "(free %.1f GB, floor %.1f GB)" % (rec["new_clone_from"], rec["free_gb"], rec["floor_gb"]))
    rec["more_clones"] = more
    rec["runs_it_holds"] = len(names) + more
    ok = rec["runs_it_holds"] >= TARGET_RUNS
    rec["verdict"] = "ROOM" if ok else "SHORT"
    rec["why"] = ("%d clones now + %d more = %d runs %s %d: %.1f GB free, floor %.1f GB, largest clone %.2f GB (%.2f "
                  "reserved for a full one), a new clone %.2f GB (from %s), machine check trees still owed %.1f GB"
                  % (len(names), more, rec["runs_it_holds"], ">=" if ok else "<", TARGET_RUNS, rec["free_gb"],
                     rec["floor_gb"], largest / GB, full / GB, new / GB, rec["new_clone_from"], owed / GB))
    return rec


def write(name, rec):
    os.makedirs(STATE, exist_ok=True)
    tmp = os.path.join(STATE, name + ".tmp")
    with open(tmp, "w") as f:
        json.dump(rec, f, indent=1)
    os.replace(tmp, os.path.join(STATE, name))


def main():
    rec = measure()
    write("pool_room.json", rec)
    if rec["verdict"] == "ROOM":
        write("pool_room_ok.json", rec)
    print("%s %s" % (rec["verdict"], rec.get("why", "")))
    return {"ROOM": 0, "SHORT": 1}.get(rec["verdict"], 5)


if __name__ == "__main__":
    sys.exit(main())
