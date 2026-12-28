"""clone_level.py: keep a clone that timers run from level with origin/main, and measure how far behind it is.

Page: design/specs/2026-12-27-stop-idle-machinery/boundary.md (upkeep_* promises). The caller is upkeep.py. The repairs
came from the Maturation tick, each from an incident that its docstring names; the tag `old-pipeline` holds that tick.
"""
import os
import re
import subprocess
import sys
import time
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(os.path.dirname(HERE), "Utils")
for _p in (UTILS, HERE):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import own_cgroup  # noqa: E402

SEAT_SYNC = os.path.join(UTILS, "seat_sync.py")
# budget: danger=a hung git fetch or reset holds the tick's state lock; evidence=seat_sync --dry-run in the dispatch
# budget: clone took 2.5 s, fetch included (2026-11-26 10:30 AM PST); ends no work: the next tick tries again
SEAT_SYNC_S = 600
CLONE_FETCH_S = 30          # the tick's fetch of its own clone
# budget: danger=a refused fetch read as level with origin; ends no work: the reading says: could not look
CLONE_BLIND_S = 900         # a refused fetch with origin/main's ref unmoved this long is no reading, not "level"


def pac(t):
    return dt.datetime.fromtimestamp(t, MN.PAC).strftime("%Y-%m-%d %I:%M %p %Z").replace(" 0", " ")


def seat_sync(root):
    """Bring the root level with origin/main by seat_sync.py (a fetch, then `git reset --keep` that carries a dirty
    append-only shard on top of upstream's lines). `git pull --ff-only` refuses any dirty file that an incoming commit
    also changes, so it never moved the tick's clone past an unlanded DISPATCH line. It runs in a cgroup of its own
    (own_cgroup): its child held 240-314 MB private and up to 133 MB of file pages inside the tick's 1G limit (Archmagi,
    2026-11-29). -> seat_sync's last line."""
    try:
        p = own_cgroup.run([sys.executable, SEAT_SYNC, "--repo", root], capture_output=True, text=True,
                           timeout=SEAT_SYNC_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.SubprocessError) as e:
        return "seat_sync failed: %s: %s" % (type(e).__name__, e)
    lines = (p.stdout.strip() or p.stderr.strip()).splitlines()
    return lines[-1] if lines else "seat_sync exited %d and said nothing" % p.returncode


def restore_deleted(root):
    """-> probe_result: value(the tracked files put back from HEAD: each one missing from the root's working tree,
    with nothing staged, that origin/main changes or deletes), or could_not_look(why) when git cannot say or put them
    back. seat_sync refuses such a path ("no merge is defined"), and the tick's clone then sat 77 behind for over
    30 min (2026-12-02 1:59 PM PST, selftest_gemini_worker_slots.py went missing, by a hand not found). A deletion
    holds no bytes, so putting HEAD's file back loses nothing, and the move then gives it origin's bytes. A file with
    any bytes of its own is never touched."""
    import probe_result as PR
    import time_budget as TB

    def git(*a):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=TB.CALL_S,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (a[0], r.stderr.strip()))
        return [p for p in r.stdout.split("\0") if p]
    try:
        gone = set(git("ls-files", "-d", "-z"))
        if not gone:
            return PR.value([])
        gone &= set(git("diff", "--name-only", "-z", "--no-renames", "HEAD", "origin/main"))
        gone -= set(git("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD"))
        if gone:
            import verified_pointer as VP
            gone -= VP.laid_paths(root)
            if gone:
                gone -= VP.pointer_code_paths(root, gone)
        back = sorted(p for p in gone if not os.path.lexists(os.path.join(root, p)))
        if back:
            git("checkout", "--", *back)
        return PR.value(back)
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def restore_stale(root, depth=200):
    """-> probe_result: value(the dirty tracked files put back to HEAD's bytes because their bytes are an older committed
    version of the same path, one of its last `depth` versions reachable from HEAD), or could_not_look(why). Such a
    file holds no bytes of its own, but seat_sync carries it as an edit, merging the old bytes onto each new origin
    commit, so every timer of this clone runs the old code: 2026-12-04 from about 6:35 PM PST, 19 files, among them
    outside_review_lander.py at 910d66d63d and detached_helper.py at 986c987a55 under a HEAD that held both later fixes
    (RIMMANDRAKE_BUILD_CONDUCTOR_REBUILD_STEPS_FOUR_A_SIX_AND_SEVEN). A union-merged shard (only appended to), a path
    that holds the verified overlay's bytes (verified_pointer.laid_paths) and a file staged or holding bytes that no
    commit holds are never touched."""
    import probe_result as PR
    import time_budget as TB

    def git(*a, z=True):
        r = subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=TB.CALL_S,
                           stdin=subprocess.DEVNULL)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (a[0], r.stderr.strip()))
        return [p for p in r.stdout.split("\0" if z else "\n") if p]
    try:
        dirty = set(git("diff", "--name-only", "-z", "--no-renames", "--diff-filter=M"))
        dirty -= set(git("diff", "--cached", "--name-only", "-z", "--no-renames", "HEAD"))
        # a runner clone's overlay (verified_pointer.py: the last-verified pointer's code, laid after each sync) is the
        # pointer's committed bytes by design, not a stale file: putting HEAD's back ran unverified code until the next
        # sync laid it again, and cost a history read per overlaid path each tick (13 on Archmagi, 2026-12-05). Even if
        # rm-verified-overlay.json missed a newly-protected file (e.g. displaced commit or kill before overlay.apply(),
        # Archmagi 2026-12-09), pointer_code_paths still recognizes the pointer's bytes and leaves them untouched.
        import verified_pointer as VP
        dirty -= VP.laid_paths(root)
        if dirty:
            dirty -= VP.pointer_code_paths(root, dirty)
        back = []
        for path in sorted(dirty):
            full = os.path.join(root, path)
            if os.path.islink(full) or not os.path.isfile(full):
                continue
            attr = git("check-attr", "merge", "--", path, z=False)
            if attr and attr[0].rstrip().endswith(": union"):
                continue
            here = git("hash-object", "--", path, z=False)[0].strip()
            head = (git("rev-parse", "-q", "--verify", "HEAD:" + path, z=False) or [""])[0].strip()
            if here == head:
                continue
            if here in history_blobs(root, path, depth):
                back.append(path)
        if back:
            git("checkout", "--", *back)
        return PR.value(back)
    except (OSError, subprocess.SubprocessError, RuntimeError) as e:
        return PR.could_not_look("%s: %s" % (type(e).__name__, e))


def history_blobs(root, path, depth):
    """-> the blob ids that `path` held before and after each of its last `depth` commits reachable from HEAD, read by
    one `git log --raw` through own_cgroup.run. That log walks the clone's whole pack (237 MB peak RSS against the 11 GB
    pack of ~/rm/dispatch, 2026-12-05), and the pack pages it reads stay as page cache in the cgroup that read them;
    before, it ran in the tick's 1G cgroup, followed by one `rev-parse <commit>^:<path>` per commit
    (RIMMANDRAKE_SLIM_TICK_MEMORY_AGAIN_EVERY_TICK_AT_ONE_GIG). Raises RuntimeError when git fails."""
    import time_budget as TB
    r = own_cgroup.run(["git", "-C", root, "log", "--raw", "--no-abbrev", "--no-renames", "--format=", "-n", str(depth),
                        "HEAD", "--", ":(literal)" + path], capture_output=True, text=True, timeout=TB.CALL_S,
                       stdin=subprocess.DEVNULL)
    if r.returncode:
        raise RuntimeError("git log: %s" % r.stderr.strip())
    blobs = set()
    for ln in r.stdout.splitlines():
        meta = ln.split("\t", 1)[0].split()       # :<old mode> <new mode> <old blob> <new blob> <status>
        if ln.startswith(":") and len(meta) >= 4:
            blobs.update(b for b in meta[2:4] if b.strip("0"))
    return blobs


def sync_clone(root):
    """Bring `root` level with origin/main: clone_pack.hold, restore_stale, seat_sync, and on a refusal restore_deleted and
    seat_sync again. -> one line for the reading. A root that is not a clone's top (a selftest) is left as it is."""
    import time_budget as TB
    try:
        r = subprocess.run(["git", "-C", root, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           timeout=TB.CALL_S)
    except (OSError, subprocess.SubprocessError) as e:
        return "could not look: git rev-parse: %s" % e
    if r.returncode != 0 or os.path.realpath(r.stdout.strip()) != os.path.realpath(root):
        return "skipped: %s is not a clone's top" % root
    out = []
    try:        # before the fetch: git's automatic packing never runs inside the metronome's unit (clone_pack.py's page)
        import clone_pack
        wrote = clone_pack.hold(root)
        if wrote:
            out.append("hold wrote %s" % ",".join(wrote))
    except (ImportError, RuntimeError, OSError, subprocess.SubprocessError) as e:
        out.append("hold failed: %s: %s" % (type(e).__name__, e))
    stale = restore_stale(root)     # before the move: an older committed version is never carried as an edit
    if not stale.ok:
        out.append("restore_stale: %s" % stale)
    elif stale.value:
        out.append("put back HEAD's bytes in %d file(s) that held an older committed version of themselves: %s"
                   % (len(stale.value), ", ".join(stale.value[:4])))
    synced = seat_sync(root)
    if "REFUSED" in synced:
        back = restore_deleted(root)
        if not back.ok:
            out.append("restore_deleted: %s" % back)
        elif back.value:
            out.append("put back %d file(s) missing from the clone that origin changes (a deletion holds no bytes): "
                       "%s" % (len(back.value), ", ".join(back.value[:4])))
            synced = seat_sync(root)
    out.append("sync: %s" % synced)
    return "; ".join(out)


def clone_counts(root):
    """-> (behind, ahead) of this clone's HEAD against origin/main after a fetch, or (None, why). The timers run from
    this clone (/home/mandrake/rm/dispatch), so behind origin they run stale code with every other reading sane: it sat
    ahead 7 / behind 49 for 40 min on 2026-11-15 (RIMMANDRAKE_UNJAM_DISPATCH_CLONE_TWO_WRITERS_BLOCK_EACH_REBASE). A
    refused fetch leaves the old ref, which reads 0 behind however far origin went: past CLONE_BLIND_S that is blind."""
    def git(*a, t=60):
        return subprocess.run(["git", "-C", root, *a], capture_output=True, text=True, timeout=t)
    try:
        got = git("fetch", "-q", "origin", "main", t=CLONE_FETCH_S)
        if got.returncode:
            gd = git("rev-parse", "--absolute-git-dir").stdout.strip()
            try:
                age = time.time() - os.stat(os.path.join(gd, "logs", "refs", "remotes", "origin", "main")).st_mtime
            except OSError:
                age = None
            if age is None or age > CLONE_BLIND_S:
                return None, "fetch refused and origin/main %s: %s" % (
                    "has no reflog" if age is None else "unmoved for %d min" % (age // 60), got.stderr.strip())
        r = git("rev-list", "--left-right", "--count", "HEAD...origin/main")
    except (OSError, subprocess.SubprocessError) as e:
        return None, "clone unreadable: %s" % e
    n = r.stdout.split()
    if r.returncode or len(n) != 2:
        return None, "clone unreadable: %s" % (r.stderr.strip() or r.stdout.strip())
    return int(n[1]), int(n[0])


def clone_head(root):
    """-> probe_result value(sha of the newest origin/main commit HEAD holds: their merge-base), or
    could_not_look(why) when git cannot say. The tick passes a blind answer to clone_reading as head=None, which never
    restarts the clock."""
    import probe_result as PR
    try:
        r = subprocess.run(["git", "-C", root, "merge-base", "HEAD", "origin/main"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.SubprocessError) as e:
        return PR.could_not_look("git merge-base HEAD origin/main: %s" % e)
    sha = r.stdout.strip()
    if r.returncode or not sha:
        return PR.could_not_look("git merge-base HEAD origin/main: rc %s %s" % (r.returncode, r.stderr.strip()))
    return PR.value(sha)


def head_sha(answer):
    """clone_head's answer as clone_reading's head: the sha, or None for a blind read (unknown never resets)."""
    return answer.value if getattr(answer, "ok", False) else (answer if isinstance(answer, str) else None)


def clone_reading(st, now, got, head=None):
    """The clone's distance from origin/main and how long it has been behind, carried in state.json between ticks:
    behind_since is the first tick that saw THIS HEAD behind, level_at the last tick that saw it level (its last good
    sync). The danger is old code, and the code is as old as the clone's last pull: under steady origin churn the clone
    fast-forwards every ~90 s and still reads behind on every tick, which crossed CLONE_STALE_MIN on a healthy clone
    (RIMMANDRAKE_MEASURE_CLONE_LAG_FROM_LAST_PULL_CHURN_TRIPS, 2026-11-19). `head` is the newest origin/main commit
    the clone holds (clone_head), so a known one that moved since the last tick restarts the clock, whatever the clone
    holds unpushed: a ledger commit waiting for its push read as a 17.8 min stick on a clone that pulled 25 times in
    25 min, and held every launch (OPS_DISPATCH_CLONE_BEHIND_UNSTICK_YUYW, 2026-12-10). An unknown one (None) never
    restarts it, and local commits do not move it, so a clone that pulls nothing keeps counting. Minutes count from behind_since, not from
    commit dates: a commit pushed hours after it was made is new here."""
    c = st.setdefault("clone", {})
    behind, ahead = got
    out = {"at": now, "level_at": c.get("level_at"), "level_pac": pac(c["level_at"]) if c.get("level_at") else None}
    if behind is None:
        return dict(out, measured=False, why=ahead)
    moved = bool(head and c.get("head") and head != c["head"])
    if head:
        c["head"] = head
    if behind:
        if moved:
            c["behind_since"] = now
        c.setdefault("behind_since", now)
    else:
        c.pop("behind_since", None)
        c["level_at"] = now
    since = c.get("behind_since")
    return dict(out, measured=True, behind=behind, ahead=ahead, behind_since=since,
                behind_min=round((now - since) / 60.0, 1) if since else 0.0,
                level_at=c.get("level_at"), level_pac=pac(c["level_at"]) if c.get("level_at") else None)


def clone_line(c):
    if not c.get("measured"):
        return "clone: UNMEASURED (%s); last level %s" % (c.get("why"), c.get("level_pac") or "never seen")
    if c.get("behind"):
        return "clone: BEHIND origin/main by %d (ahead %d) for %s min; last level %s: its timers run old code" % (
            c["behind"], c.get("ahead") or 0, c.get("behind_min"), c.get("level_pac") or "never seen")
    return "clone: level with origin/main%s" % (" (ahead %d, not yet pushed)" % c["ahead"] if c.get("ahead") else "")
