#!/usr/bin/env python3
"""publish_watchdog.py - an observer outside every run reads the publish door's line each minute and acts.

    publish_watchdog.py tick [--rm-root R] [--main-repo D] [--log PATH] [--no-relay]
    publish_watchdog.py show [--rm-root R]          the last reading (reading.json) and the last outcome lines

Run by rm-publish-watchdog.timer on each machine (Archmagi and SteveDesktop, src/RimMandrake/Utils/systemd/). Each tick
reads the machine's two gates under RM_ROOT (.treecheck-slots: the wide slots; .check-slots: the per-check line) and acts:

  - a slot whose lock is free but whose record names a holder (the holder died without dropping it: a dropped slot's
    record is emptied, treecheck_slots.Gate.drop): the record is cleared;
  - a slot whose lock is held while the holder its record names is dead: said (an inherited lock; nothing is killed);
  - a ticket in the line with no lock on it (its waiter died): removed;
  - a waiter in the wide line for over STUCK_S while a slot under the machine's count (treecheck_slots.slots_n, the
    machine's settings file) stood free at two ticks in a row: said once, with its cause when it can be read (a waiter
    whose ticket count is under the free slot began under an older count);
  - a waiter or a holder of the wide line whose work is already on origin/main (landed_content.on_main: the content of
    the paths its clone's HEAD changes, not `git cherry`) at two ticks in a row: SIGTERM to that publish process (its
    own handler kills its checks, and every `finally` runs). The fixed ./publish leaves by itself at its next wait report
    (30 s); this ends a publish of the code before, and a holder in the middle of a long check batch.

Each act is one outcome line: in outcomes.jsonl beside the gates (RM_ROOT/.publish-watchdog/) and, on a machine with a
Conductor log, in that log (head PUBLISH WATCHDOG). Archmagi's tick also relays each new outcome line of SteveDesktop
(which has no Conductor log) by ssh. A gate or a host that cannot be read reads "unknown", said once when it turns
unknown and once when it can be read again; never "free".

Page: design/specs/2026-12-03-publish-watchdog/boundary.md. Item RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN
(the owner, 2026-12-03: "this must never happen again. It's not even CPU bound").
Exit: 0 looked (acts named on stdout); 5 could not look at this machine's gates (said).
"""
import argparse
import calendar
import datetime
import fcntl
import json
import os
import shlex
import signal
import socket
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
sys.path.insert(0, UTILS)
sys.path.insert(0, HERE)
import game_names  # noqa: E402

MACHINE_RM_ROOT = "/home/mandrake/rm"
GATES = (".treecheck-slots", ".check-slots")     # publish.TREECHECK_GATE, publish.CHECK_GATE
DROPS_MARK = "[drops]"                           # treecheck_slots.DROPS_MARK: the holder's drop empties its record
WIDE = ".treecheck-slots"
CHECK = ".check-slots"
HOME = ".publish-watchdog"                       # under RM_ROOT: state.json, outcomes.jsonl, reading.json
VERIFIER_DIR = "door-reads-refresh"              # under RM_ROOT: reading.json (door_reads_refresh.py)
KEPT_DIR = "treecheck-kept"                      # under RM_ROOT: rm-treecheck-kept-<i> + .lock + .fence
STALE_GIT_LOCKS = ("index.lock", "HEAD.lock", "shallow.lock", "packed-refs.lock")
HEAD = "PUBLISH WATCHDOG"
# budget: danger=a waiter beside a free slot waited unseen for 105 min on SteveDesktop (2026-12-03); evidence=a waiter
# budget: takes a free slot within POLL_S (0.2 s) when its reach allows: ten minutes is the brief's line, far past any take
STUCK_S = 600
# budget: danger=a stalled slot holder blocks the publish line silently (SteveDesktop 2026-12-03, holders sat 60+ min);
# budget: evidence=plan 03-merged.md A5 two-minute threshold; ends no work: reconciles and raises one outcome line
NO_PROGRESS_S = 120
# budget: danger=a lagging tip verifier leaves B1 coverage blind; evidence=plan 02a-gpt-blind.md 15 min uncovered
# budget: threshold; ends no work: kicks rm-door-reads-refresh.service and raises one outcome line
VERIFIER_MAX_UNCOVERED_S = 900
# budget: danger=a stopped or stale tip verifier leaves B1 coverage blind; evidence=RIMMANDRAKE_OPEN_GATE_CAPACITY_AND_TIP_VERIFIER_TONIGHT
# budget: max_age=1h; ends no work: marks verifier UNKNOWN, kicks rm-door-reads-refresh.service and raises one line
VERIFIER_MAX_AGE_S = 3600
# budget: danger=a hung systemctl call holds the watchdog tick; evidence=none measured of a hang; longest=1s (one
# budget: non-blocking start call, 0.05 s)
VERIFIER_KICK_S = 30
# budget: ends no work: two looks at least this far apart before an act on a publish that is on main or stuck: a fixed
# budget: ./publish leaves by itself at its next wait report (SAY_S, 30 s), so the watchdog acts only where it does not
CONFIRM_S = 50
# budget: danger=a hung ssh holds the tick, and systemd starts no other, so neither machine's line is read; evidence=none
# budget: measured of a hang (ConnectTimeout 10 s bounds only the connect); longest=1s (one measured run, 0.35 s, 2026-12-03)
SSH_S = 60
# budget: danger=a hung fetch holds the tick, and no line is read; evidence=none measured of a hang; longest=3.7s
# budget: (time_budget's call record: a fetch 3.7 s at load 20 to 52)
FETCH_S = 120
TAIL = 400                                       # the other machine's outcome lines read per tick (a few days' acts)
RELAY_HOSTS = {"SteveDesktop": "mandrake@stevedesktop-wsl"}   # run_host.HOSTS: the WSL door of each other machine


def iso(t):
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))


def rm_root_of(arg=None):
    return arg or os.environ.get("PUBLISH_RM_ROOT") or MACHINE_RM_ROOT


def host_name():
    h = socket.gethostname().lower()
    return "SteveDesktop" if "steve" in h else "Archmagi" if "arch" in h else socket.gethostname()


# ---- reading a gate ----------------------------------------------------------------------------------------------

def _probe(path):
    """-> ("free", fd) holding the lock, ("held", None), raising OSError when it cannot be opened."""
    fd = os.open(path, os.O_RDWR)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return "held", None
    return "free", fd


def pid_alive(pid, proc_root="/proc"):
    if proc_root != "/proc":
        stat_p = os.path.join(proc_root, str(pid), "stat")
        if not os.path.isfile(stat_p):
            return False
        with open(stat_p) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    try:                                          # a zombie is dead for this purpose
        with open(os.path.join(proc_root, str(pid), "stat")) as f:
            return f.read().rsplit(")", 1)[1].split()[0] != "Z"
    except (OSError, IndexError):
        return True


def start_ticks(pid, proc_root="/proc"):
    try:
        with open(os.path.join(proc_root, str(pid), "stat")) as f:
            return f.read().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return None


def cmdline(pid, proc_root="/proc"):
    try:
        with open(os.path.join(proc_root, str(pid), "cmdline"), "rb") as f:
            return [x.decode("utf-8", "replace") for x in f.read().split(b"\0") if x]
    except OSError:
        return []


def is_publish(argv):
    """True when the process runs ./publish: an argument whose base name is `publish` or `publish.py` (publish_job's
    worker runs `python3 .../publish.py ...`), not a word that merely holds it (selftest_publish_watchdog.py)."""
    return any(os.path.basename(a) in ("publish", "publish.py") for a in argv[:3])


def _record_pid(text):
    w = text.strip().split(" ", 1)[0] if text.strip() else ""
    return int(w) if w.isdigit() else None


def read_gate(gdir, act=True, proc_root="/proc"):
    """-> {"slots": [{i, state, pid, alive, record, mtime_ns}], "waiters": [{name, pid, since, n}],
    "acts": [outcome dicts]}. act: clear a dead holder's record and remove a dead waiter's ticket (each an outcome).
    Raises OSError: could not look at the gate."""
    out = {"slots": [], "waiters": [], "acts": [], "quiet_cleared": 0, "dead_slots": []}
    names = sorted(os.listdir(gdir))
    for name in names:
        if not (name.startswith("slot.") and name[5:].isdigit()):
            continue
        p = os.path.join(gdir, name)
        state, fd = _probe(p)
        try:
            st = os.stat(p)
            with open(p, encoding="utf-8", errors="replace") as f:
                rec = f.read().strip()
            pid = _record_pid(rec)
            s = {"i": int(name[5:]), "state": state, "pid": pid, "record": rec[:200],  # cut-ok: a lock-holder line
                 "alive": pid_alive(pid, proc_root=proc_root) if pid else None, "mtime_ns": st.st_mtime_ns}
            if state == "free" and rec and act and not rec.endswith(DROPS_MARK):
                # a holder of the code before left its record at an ordinary drop: no death, so no line
                os.ftruncate(fd, 0)
                out["quiet_cleared"] += 1
                s["record"] = ""
            elif state == "free" and rec and act:
                os.ftruncate(fd, 0)               # under the slot's own lock: no holder can be writing it
                out["dead_slots"].append(s["i"])
                out["acts"].append({"kind": "dead-holder-record", "key": "%s:%s:%s" % (gdir, name, rec[:60]),  # cut-ok: a key
                                    "slot_i": s["i"],
                                    "text": "%s %s: the record names holder pid %s, which no longer holds it (it died "
                                            "without dropping it); record cleared, the slot is free" % (
                                                os.path.basename(gdir), name, pid if pid else "?")})
                s["record"] = ""
            elif state == "held" and pid and not s["alive"]:
                out["acts"].append({"kind": "held-by-dead-holder", "key": "%s:%s:%s" % (gdir, name, pid),
                                    "slot_i": s["i"],
                                    "text": "%s %s is locked, but the holder its record names (pid %s) is dead: an "
                                            "inherited lock; read /proc/locks for its owner. Nothing was killed"
                                            % (os.path.basename(gdir), name, pid)})
            out["slots"].append(s)
        finally:
            if fd is not None:
                os.close(fd)
    qdir = os.path.join(gdir, "queue")
    if os.path.isdir(qdir):
        for name in sorted(os.listdir(qdir)):
            if name.startswith("."):
                continue
            parts = name.split("-")
            p = os.path.join(qdir, name)
            try:
                state, fd = _probe(p)
            except FileNotFoundError:
                continue                          # it left the line between the listing and the look
            if fd is not None:                    # no lock: its waiter is dead
                try:
                    if act:
                        os.unlink(p)
                finally:
                    os.close(fd)
                if act:
                    out["acts"].append({"kind": "dead-waiter-ticket", "key": "%s:%s" % (gdir, name),
                                        "text": "%s: removed the ticket of a dead waiter (pid %s)" % (
                                            os.path.basename(gdir), parts[1] if len(parts) > 1 else "?")})
                continue
            try:
                with open(p) as f:
                    t = f.read().strip()
            except OSError:
                t = ""
            n = int(t[2:].split()[0]) if t.startswith("n=") and t[2:].split() and t[2:].split()[0].isdigit() else None
            out["waiters"].append({"name": name, "pid": int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else None,
                                   "since": int(parts[0]) / 1e9 if parts[0].isdigit() else None, "n": n})
    return out


# ---- fenced tree lease and reclamation ---------------------------------------------------------------------------

class FenceViolation(RuntimeError):
    """A writer tried to mutate a kept check tree with a stale fencing epoch (reclaimed or superseded)."""


class TreeLease:
    """Exclusive fenced lease on a kept check tree: holds flock on <tree>.lock and records its monotonic epoch."""
    def __init__(self, tree, lock_path, fence_path, fd, epoch, owner):
        self.tree, self.lock_path, self.fence_path = tree, lock_path, fence_path
        self.fd, self.epoch, self.owner = fd, epoch, owner

    def is_current(self):
        """True only while this lease holds its lock fd and matches the current epoch in <tree>.fence."""
        if self.fd is None:
            return False
        cur, _why = _read_fence_epoch(self.fence_path)
        return cur == self.epoch

    def release(self):
        if self.fd is not None:
            os.close(self.fd)
            self.fd = None

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.release()
        return False


def _read_fence_epoch(fence_path):
    """-> (epoch_int, None) from fence_path, (0, None) when absent, or (None, why) when unreadable."""
    if not os.path.exists(fence_path):
        return 0, None
    try:
        with open(fence_path, encoding="utf-8") as f:
            data = json.load(f)
        ep = data.get("epoch")
        if isinstance(ep, int) and not isinstance(ep, bool) and ep >= 0:
            return ep, None
        return None, "invalid fence epoch in %s" % fence_path
    except (OSError, ValueError) as e:
        return None, "cannot read fence %s: %s" % (fence_path, e)


def _bump_fence_epoch(fence_path, owner):
    """Advance the monotonic fencing epoch in fence_path (caller holds LOCK_EX on <tree>.lock). -> new epoch."""
    cur, why = _read_fence_epoch(fence_path)
    if cur is None:
        raise OSError(why)
    nxt = cur + 1
    _save(fence_path, {"epoch": nxt, "owner": owner, "pid": os.getpid()})
    return nxt


def _lock_tree_nb(tree):
    """Acquire non-blocking exclusive flock on <tree>.lock without ever unlinking the lock file, verifying inode match.
    -> (fd, lock_path, None) or (None, lock_path, why)."""
    lock_path = tree + ".lock"
    os.makedirs(os.path.dirname(os.path.abspath(lock_path)), exist_ok=True)
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return None, lock_path, "held by a live writer"
    try:
        if os.fstat(fd).st_ino != os.stat(lock_path).st_ino:
            os.close(fd)
            return None, lock_path, "lock inode changed"
    except OSError as e:
        os.close(fd)
        return None, lock_path, "lock stat failed: %s" % e
    return fd, lock_path, None


def acquire_tree_lease(tree, owner="worker"):
    """Acquire a fenced exclusive lease on `tree`, or return None when another writer or reclaim holds <tree>.lock."""
    fd, lock_path, _why = _lock_tree_nb(tree)
    if fd is None:
        return None
    fence_path = tree + ".fence"
    try:
        epoch = _bump_fence_epoch(fence_path, owner)
    except BaseException:
        os.close(fd)
        raise
    return TreeLease(tree, lock_path, fence_path, fd, epoch, owner)


def write_fenced(lease, rel_path, content):
    """Write `content` to `rel_path` inside `lease.tree` ONLY if `lease` holds the current fence epoch; else raise
    FenceViolation without mutating the target file."""
    if not lease.is_current():
        raise FenceViolation("stale lease epoch %s for %s" % (lease.epoch, lease.tree))
    dst = os.path.join(lease.tree, rel_path)
    os.makedirs(os.path.dirname(dst) or lease.tree, exist_ok=True)
    tmp = "%s.fence-%d.tmp" % (dst, lease.epoch)
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(content)
    if not lease.is_current():
        os.unlink(tmp)
        raise FenceViolation("lease epoch %s superseded during write to %s" % (lease.epoch, lease.tree))
    os.replace(tmp, dst)
    return dst


def reclaim_tree(tree, owner="publish-watchdog", on_locked=None):
    """Fenced reclamation of a kept check tree: acquires <tree>.lock (never unlinking it), advances <tree>.fence so any
    stale pre-reclaim worker lease is invalidated, and removes stale .git/*.lock files.
    -> (status, epoch_or_None, detail): status is 'absent', 'skipped-held', or 'reclaimed'."""
    if not os.path.isdir(tree):
        return "absent", None, "tree %s absent" % os.path.basename(tree)
    fd, _lock_path, why = _lock_tree_nb(tree)
    if fd is None:
        return "skipped-held", None, "tree %s skipped-held (%s)" % (os.path.basename(tree), why)
    fence_path = tree + ".fence"
    try:
        epoch = _bump_fence_epoch(fence_path, owner)
        if on_locked is not None:
            on_locked(tree, epoch)
        cleaned = []
        git_dir = os.path.join(tree, ".git")
        if os.path.isdir(git_dir):
            for lock_name in STALE_GIT_LOCKS:
                lp = os.path.join(git_dir, lock_name)
                if os.path.lexists(lp):
                    os.unlink(lp)
                    cleaned.append(lock_name)
        detail = "tree %s reclaimed at epoch %d (%s)" % (
            os.path.basename(tree), epoch,
            "removed " + ", ".join(cleaned) if cleaned else "no stale git locks")
        return "reclaimed", epoch, detail
    finally:
        os.close(fd)


# ---- verifier and holder progress readings -----------------------------------------------------------------------

def _parse_iso(ts):
    """-> (epoch_seconds, None) from an ISO-8601 UTC timestamp (Z or +00:00), or (None, why)."""
    if not isinstance(ts, str) or not ts.strip():
        return None, "missing timestamp"
    try:
        dt = datetime.datetime.fromisoformat(ts.strip().replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.timestamp(), None
    except ValueError as e:
        return None, "unparseable timestamp %r (%s)" % (ts, e)


def read_verifier(rm_root, now):
    """Read <rm_root>/door-reads-refresh/reading.json (on real hosts /home/mandrake/rm/door-reads-refresh/reading.json).
    -> dict {state: 'absent'|'ok'|'raised'|'unknown', oldest_uncovered_s, age_s, detail, raw}."""
    vdir = os.path.join(rm_root, VERIFIER_DIR)
    if not os.path.isdir(vdir):
        return {"state": "absent", "oldest_uncovered_s": None, "age_s": None,
                "detail": "%s absent" % vdir, "raw": None}
    vpath = os.path.join(vdir, "reading.json")
    try:
        with open(vpath, encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, ValueError) as e:
        return {"state": "unknown", "oldest_uncovered_s": None, "age_s": None,
                "detail": "%s cannot be read (%s)" % (vpath, e), "raw": None}
    if not isinstance(data, dict):
        return {"state": "unknown", "oldest_uncovered_s": None, "age_s": None,
                "detail": "%s is not a JSON object" % vpath, "raw": None}
    at_ts, at_why = _parse_iso(data.get("at"))
    if at_ts is None:
        return {"state": "unknown", "oldest_uncovered_s": None, "age_s": None,
                "detail": "%s has %s" % (vpath, at_why), "raw": data}
    age_s = max(0, int(now - at_ts))
    if age_s > VERIFIER_MAX_AGE_S:
        return {"state": "unknown", "oldest_uncovered_s": data.get("oldest_uncovered_s"), "age_s": age_s,
                "detail": "%s is stale (%d s > %d s)" % (vpath, age_s, VERIFIER_MAX_AGE_S), "raw": data}
    unc = data.get("oldest_uncovered_s")
    if not isinstance(unc, (int, float)) or isinstance(unc, bool) or unc < 0:
        return {"state": "unknown", "oldest_uncovered_s": None, "age_s": age_s,
                "detail": "%s has unreadable oldest_uncovered_s=%r" % (vpath, unc), "raw": data}
    unc_i = int(unc)
    if unc_i > VERIFIER_MAX_UNCOVERED_S:
        return {"state": "raised", "oldest_uncovered_s": unc_i, "age_s": age_s,
                "detail": "verifier oldest_uncovered_s=%d s (> %d s; %s)" % (
                    unc_i, VERIFIER_MAX_UNCOVERED_S, data.get("oldest_uncovered") or "?"), "raw": data}
    return {"state": "ok", "oldest_uncovered_s": unc_i, "age_s": age_s,
            "detail": "verifier oldest_uncovered_s=%d s (<= %d s)" % (unc_i, VERIFIER_MAX_UNCOVERED_S), "raw": data}


def _kick_verifier(_info):
    """One automatic act for a lagging or unknown tip verifier: request one non-blocking systemd start."""
    try:
        r = subprocess.run(["systemctl", "--user", "start", "--no-block", "rm-door-reads-refresh.service"],
                           capture_output=True, text=True, timeout=VERIFIER_KICK_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return "kick failed (%s)" % e
    if r.returncode:
        return "kick exited %d (%s)" % (r.returncode, (r.stderr or "").strip()[:120])  # cut-ok: a reason line
    return "started rm-door-reads-refresh.service"


def _file_progress(path):
    """-> (size_bytes, line_count) for a regular file, or (-1, -1) when absent or unreadable."""
    if not path or not os.path.isfile(path):
        return -1, -1
    try:
        st = os.stat(path)
        with open(path, "rb") as f:
            lines = f.read().count(b"\n")
        return st.st_size, lines
    except OSError:
        return -1, -1


def _fd_targets(pid, proc_root="/proc"):
    """-> regular-file paths open on fd 1 or fd 2 of `pid` under `proc_root`."""
    found = []
    for n in ("1", "2"):
        p = os.path.join(proc_root, str(pid), "fd", n)
        if os.path.islink(p):
            try:
                target = os.readlink(p)
            except OSError:
                continue
            if os.path.isfile(target) and target not in found:
                found.append(target)
    return found


def _holder_progress_sig(pid, proc_root, timing_log, check_log, check_gate_data, *, timing=None):
    """Snapshot of a slot holder's observable progress: door-timing log, check output logs, and .check-slots."""
    if timing is None:
        timing = _file_progress(timing_log) if timing_log else (-1, -1)
    log_paths = ([check_log] if check_log else []) + _fd_targets(pid, proc_root)
    check_logs = [_file_progress(p) for p in log_paths]
    cslots = []
    if isinstance(check_gate_data, dict):
        for s in check_gate_data.get("slots", ()):
            if s.get("pid") == pid and s.get("record"):
                cslots.append([s["i"], s["record"], s.get("mtime_ns", 0)])
        cslots.sort()
    return {"timing": list(timing), "check_logs": [list(x) for x in check_logs], "check_slots": cslots}


def _progress_advanced(prev, cur):
    """True when `cur` shows a new door-timing line, a new check output line, or changing .check-slots activity."""
    pt, ct = prev.get("timing", [-1, -1]), cur.get("timing", [-1, -1])
    if ct[0] > pt[0] or ct[1] > pt[1]:
        return True
    p_sz = sum(max(0, x[0]) for x in prev.get("check_logs", ()))
    c_sz = sum(max(0, x[0]) for x in cur.get("check_logs", ()))
    p_ln = sum(max(0, x[1]) for x in prev.get("check_logs", ()))
    c_ln = sum(max(0, x[1]) for x in cur.get("check_logs", ()))
    if c_sz > p_sz or c_ln > p_ln:
        return True
    ps, cs = prev.get("check_slots", []), cur.get("check_slots", [])
    return cs != ps and (bool(cs) or bool(ps))


# ---- the work of a publish process, on main? ---------------------------------------------------------------------

def clone_of(pid, proc_root="/proc"):
    """-> the git top of the publish process's working folder, or None when it cannot be read."""
    try:
        cwd = os.readlink(os.path.join(proc_root, str(pid), "cwd"))
    except OSError:
        return None
    try:
        r = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=cwd, capture_output=True, text=True,
                           timeout=FETCH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 and r.stdout.strip() else None


def fetch_main(main_repo):
    """-> (True, None) after a fetch of origin in main_repo, or (False, why)."""
    try:
        r = subprocess.run(["git", "fetch", "-q", "origin"], cwd=main_repo, capture_output=True, text=True,
                           timeout=FETCH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return False, "git fetch in %s: %s" % (main_repo, e)
    return (True, None) if r.returncode == 0 else (False, "git fetch in %s exited %d: %s" % (
        main_repo, r.returncode, (r.stderr or "").strip()[:200]))  # cut-ok: a reason line


def work_on_main(pid, main_repo, proc_root="/proc"):
    """-> (verdict, sha, why, clone): landed_content.on_main of the clone of publish process `pid` against main_repo's
    origin/main. verdict None: could not look."""
    import landed_content
    clone = clone_of(pid, proc_root=proc_root)
    if clone is None:
        return None, None, "the working folder of pid %d cannot be read" % pid, None
    v, sha, why = landed_content.on_main(clone, "HEAD", "origin/main", main_repo=main_repo)
    return v, sha, why, clone


# ---- state and lines ---------------------------------------------------------------------------------------------

def _load(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def _save(path, data):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, sort_keys=True)
    os.replace(tmp, path)


def conductor_log_path():
    p = os.environ.get("RM_CONDUCTOR_LOG")
    if p:
        return p
    import re
    import detached_helper as D
    return D.conductor_log_path()


def write_line(text, now, log_path):
    """One line in the Conductor log, when this machine has one (its folder exists). -> the path, or None."""
    if not log_path or not os.path.isdir(os.path.dirname(log_path)):
        return None
    import re
    import detached_helper as D
    import handoff_record as HR
    rec = None
    if not re.search(r"died without|dead waiter|no longer holds|can be read again|reads again", text):
        if "cannot be read" in text:
            kind, outcome, reason = "origin/main cannot be read", "failed", "no-tool"
        else:
            kind, outcome, reason = "other watchdog line", "info", "-"
        rec, _ = HR.shadow_write({"writer": "publish_watchdog", "ticket": "none", "about": "run:publish_watchdog",
                                  "kind": kind, "outcome": outcome, "reason": reason,
                                  "evidence": "publish_watchdog", "text": "%s: %s" % (HEAD, text)}, now=now)
    return D.conductor_line(text, now, log_path, head=HEAD, owed=HR.old_line_owed(rec))


class Ticker:
    def __init__(self, rm_root, main_repo, log_path, now=None, host=None, killer=os.kill, ssh=None, relay=True,
                 fetch=None, proc_root="/proc", timing_log=None, check_log=None, kept_root=None, verifier_act=None):
        self.rm_root, self.main_repo, self.log_path = rm_root, main_repo, log_path
        self.now = time.time() if now is None else now
        self.host, self.killer, self.ssh, self.relay = host or host_name(), killer, ssh or _ssh_read, relay
        self.fetch = fetch or fetch_main
        self.proc_root = proc_root
        self.timing_log, self.check_log = timing_log, check_log
        if kept_root is not None:
            self.kept_root = kept_root
        elif rm_root == MACHINE_RM_ROOT and os.environ.get("RM_TREECHECK_KEPT_ROOT", "").strip():
            self.kept_root = os.environ.get("RM_TREECHECK_KEPT_ROOT", "").strip()
        else:
            self.kept_root = os.path.join(rm_root, KEPT_DIR)
        self.verifier_act = verifier_act
        self.home = os.path.join(rm_root, HOME)
        os.makedirs(self.home, exist_ok=True)
        self.state_path = os.path.join(self.home, "state.json")
        self.state = _load(self.state_path, {})
        for k in ("seen", "said", "relayed", "progress"):
            self.state.setdefault(k, {})
        self.lines = []

    def outcome(self, kind, key, text, once=True):
        """Record one act: outcomes.jsonl, the Conductor log (when here), stdout. once: a key said before is not said
        again while it stays in the state (an unknown is said once until it reads again)."""
        if once and key in self.state["said"]:
            self.state["said"][key]["last"] = self.now
            return
        rec = {"at": iso(self.now), "host": self.host, "kind": kind, "key": key, "text": text}
        with open(os.path.join(self.home, "outcomes.jsonl"), "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
        try:
            write_line("%s: %s" % (game_names.show_machine(self.host), text), self.now, self.log_path)
        except OSError as e:
            print("the Conductor log could not be written: %s" % e, file=sys.stderr)
        self.state["said"][key] = {"at": self.now, "last": self.now}
        self.lines.append("%s %s: %s" % (kind, game_names.show_machine(self.host), text))
        print("%s: %s" % (kind, text))

    def known_again(self, key, text):
        """A key that read unknown reads again: one line, and the key leaves the state."""
        if key in self.state["said"]:
            del self.state["said"][key]
            self.outcome("readable-again", key + ":again", text, once=False)

    def confirmed(self, key):
        """True when `key` was also seen at an earlier tick at least CONFIRM_S ago; records this sighting."""
        first = self.state["seen"].get(key)
        self.state["seen"][key] = first if first is not None else self.now
        self._seen_now.add(key)
        return first is not None and self.now - first >= CONFIRM_S

    def _oldest_wait_s(self, waiters):
        if not waiters:
            return 0, None
        dated = [w for w in waiters if w.get("since") is not None]
        if not dated:
            return None, waiters[0]
        oldest = min(dated, key=lambda w: w["since"])
        return max(0, int(self.now - oldest["since"])), oldest

    def _check_verifier(self, reading, readings):
        v = read_verifier(self.rm_root, self.now)
        if v["state"] == "absent":
            reading["verifier"] = "absent"
            readings["verifier"] = {"status": "absent", "oldest_uncovered_s": None,
                                    "act": "none", "outcome": v["detail"]}
            return
        if v["state"] == "ok":
            reading["verifier"] = {"state": "ok", "oldest_uncovered_s": v["oldest_uncovered_s"], "age_s": v["age_s"]}
            readings["verifier"] = {"status": "ok", "oldest_uncovered_s": v["oldest_uncovered_s"],
                                    "act": "none", "outcome": v["detail"]}
            self.known_again("unknown:verifier", "the tip verifier reading reads again (%s)" % v["detail"])
            self.known_again("verifier:uncovered", "the tip verifier coverage reads again (%s)" % v["detail"])
            return
        if v["state"] == "raised":
            key = "verifier:uncovered"
            act_res = "already kicked" if key in self.state["said"] else (
                self.verifier_act(v) if self.verifier_act else "recorded escalation")
            text = "%s; act: %s" % (v["detail"], act_res)
            self.outcome("verifier-uncovered-aged", key, text)
            self.known_again("unknown:verifier", "the tip verifier reading reads again")
            reading["verifier"] = {"state": "raised", "oldest_uncovered_s": v["oldest_uncovered_s"],
                                   "age_s": v["age_s"]}
            readings["verifier"] = {"status": "raised", "oldest_uncovered_s": v["oldest_uncovered_s"],
                                    "act": "kicked-verifier", "outcome": text}
            return
        # state == "unknown": missing, unreadable, corrupt, or stale reading -> UNKNOWN, never ok/free
        key = "unknown:verifier"
        act_res = "already kicked" if key in self.state["said"] else (
            self.verifier_act(v) if self.verifier_act else "recorded escalation")
        text = "%s: its reading reads unknown, not free; act: %s" % (v["detail"], act_res)
        self.outcome("verifier-unknown", key, text)
        reading["verifier"] = "unknown"
        readings["verifier"] = {"status": "UNKNOWN", "oldest_uncovered_s": v["oldest_uncovered_s"],
                                "act": "kicked-verifier-and-marked-unknown", "outcome": text}

    def tick(self):
        import treecheck_slots
        self._seen_now = set()
        readings = {
            "oldest_wait": {"status": "absent", "oldest_wait_s": None, "waiters": 0,
                            "act": "none", "outcome": "wide gate absent"},
            "holder_progress": {"status": "ok", "no_progress_s": NO_PROGRESS_S, "stalled": [],
                                "act": "none", "outcome": "no active wide-slot holders"},
            "dead_holder": {"status": "ok", "cleared": 0, "inherited": 0, "reclaims": [],
                            "act": "none", "outcome": "no dead holders"},
            "verifier": {"status": "absent", "oldest_uncovered_s": None,
                         "act": "none", "outcome": "verifier folder absent"},
        }
        reading = {"at": iso(self.now), "host": self.host, "gates": {}, "records_cleared": 0, "readings": readings}
        looked_any = False
        main_ok = None
        gate_data = {}
        dead_cleared, dead_inherited, dead_reclaims, dead_outcomes = 0, 0, [], []
        for gate in GATES:
            gdir = os.path.join(self.rm_root, gate)
            if not os.path.isdir(gdir):
                reading["gates"][gate] = "absent"
                continue
            try:
                g = read_gate(gdir, proc_root=self.proc_root)
            except OSError as e:
                reading["gates"][gate] = "unknown"
                self.outcome("unknown", "unknown:%s" % gate, "%s cannot be read (%s): its line reads unknown, not free"
                             % (gdir, e))
                if gate == WIDE:
                    readings["oldest_wait"] = {"status": "UNKNOWN", "oldest_wait_s": None, "waiters": None,
                                               "act": "marked-unknown",
                                               "outcome": "%s cannot be read; reads UNKNOWN, never free" % gdir}
                    readings["holder_progress"] = {"status": "UNKNOWN", "no_progress_s": NO_PROGRESS_S, "stalled": [],
                                                   "act": "marked-unknown",
                                                   "outcome": "%s cannot be read; holder progress UNKNOWN" % gdir}
                    readings["dead_holder"] = {"status": "UNKNOWN", "cleared": 0, "inherited": 0, "reclaims": [],
                                               "act": "marked-unknown",
                                               "outcome": "%s cannot be read; dead-holder state UNKNOWN" % gdir}
                continue
            gate_data[gate] = g
            looked_any = True
            self.known_again("unknown:%s" % gate, "%s can be read again" % gdir)
            reading["records_cleared"] += g["quiet_cleared"]
            for a in g["acts"]:
                text = a["text"]
                if a["kind"] == "dead-holder-record":
                    dead_cleared += 1
                    if gate == WIDE and a.get("slot_i") is not None:
                        tree = os.path.join(self.kept_root, "rm-treecheck-kept-%d" % a["slot_i"])
                        rstatus, repoch, rdetail = reclaim_tree(tree)
                        if rstatus != "absent":
                            dead_reclaims.append({"slot": a["slot_i"], "tree": tree, "status": rstatus,
                                                  "epoch": repoch, "detail": rdetail})
                            text = "%s; %s" % (text, rdetail)
                    dead_outcomes.append(text)
                elif a["kind"] == "held-by-dead-holder":
                    dead_inherited += 1
                    dead_outcomes.append(text)
                self.outcome(a["kind"], a["key"], text, once=False)
            ow_s, _oldest_w = self._oldest_wait_s(g["waiters"])
            reading["gates"][gate] = {"held": [s["i"] for s in g["slots"] if s["state"] == "held"],
                                      "waiters": len(g["waiters"]), "oldest_wait_s": ow_s}
        if dead_cleared or dead_inherited:
            act_name = ("cleared-and-reclaimed" if dead_reclaims else
                        "cleared-record" if dead_cleared else "reported-inherited")
            readings["dead_holder"] = {"status": "acted", "cleared": dead_cleared, "inherited": dead_inherited,
                                       "reclaims": dead_reclaims, "act": act_name,
                                       "outcome": "; ".join(dead_outcomes)}
        if WIDE in gate_data:
            g = gate_data[WIDE]
            n = treecheck_slots.slots_n(self.rm_root)
            reading["gates"][WIDE]["count"] = n
            held = {s["i"] for s in g["slots"] if s["state"] == "held"}
            free = [i for i in range(n) if i not in held]
            stuck_outcomes = []
            for w in g["waiters"]:
                if not w["since"] or self.now - w["since"] < STUCK_S or not free:
                    continue
                key = "stuck:%s:%s" % (w["name"], free[0])
                if not self.confirmed(key):
                    continue
                cause = ("its ticket says n=%d, under the free slot.%d: it began under an older count and runs code that "
                         "does not read the count again" % (w["n"], free[0]) if w["n"] is not None and w["n"] <= free[0]
                         else "its ticket says n=%s; the cause cannot be read from the line" % w["n"])
                msg = ("the publish pid %s has waited %d min for a tree-check slot while "
                       "slot.%d stood free at two looks (the machine's count is %d): %s"
                       % (w["pid"], (self.now - w["since"]) // 60, free[0], n, cause))
                self.outcome("stuck-waiter", key, msg)
                stuck_outcomes.append(msg)
            ow_s, oldest_w = self._oldest_wait_s(g["waiters"])
            if stuck_outcomes:
                readings["oldest_wait"] = {"status": "raised", "oldest_wait_s": ow_s, "waiters": len(g["waiters"]),
                                           "act": "reported-stuck-beside-free-slot", "outcome": "; ".join(stuck_outcomes)}
            elif ow_s is not None and ow_s >= STUCK_S and not free and oldest_w is not None:
                holders_desc = ", ".join("slot.%d pid %s" % (s["i"], s["pid"]) for s in g["slots"]
                                         if s["state"] == "held") or "none"
                msg = ("oldest waiting ticket pid %s has waited %d s (%d min; %d waiting, all %d slot(s) held by %s)"
                       % (oldest_w["pid"], ow_s, ow_s // 60, len(g["waiters"]), n, holders_desc))
                self.outcome("wait-line-aged", "wait-aged:%s" % oldest_w["name"], msg)
                readings["oldest_wait"] = {"status": "raised", "oldest_wait_s": ow_s, "waiters": len(g["waiters"]),
                                           "act": "reported-wait-line-aged", "outcome": msg}
            elif not g["waiters"]:
                readings["oldest_wait"] = {"status": "ok", "oldest_wait_s": 0, "waiters": 0,
                                           "act": "none", "outcome": "no waiting tickets"}
            elif ow_s is None:
                readings["oldest_wait"] = {"status": "UNKNOWN", "oldest_wait_s": None, "waiters": len(g["waiters"]),
                                           "act": "marked-unknown", "outcome": "waiter ticket timestamp unreadable"}
            else:
                readings["oldest_wait"] = {"status": "ok", "oldest_wait_s": ow_s, "waiters": len(g["waiters"]),
                                           "act": "none", "outcome": "oldest waiter %d s (< %d s)" % (ow_s, STUCK_S)}
            # Track slot holders' progress (no new door-timing or check line for NO_PROGRESS_S = 120 s raises)
            live_holders = [s for s in g["slots"] if s["state"] == "held" and s["pid"] and s["alive"]]
            active_prog_keys = set()
            stalled = []
            stalled_texts = []
            cgate = gate_data.get(CHECK)
            timing = _file_progress(self.timing_log) if live_holders and self.timing_log else (-1, -1)
            for s in live_holders:
                pid = s["pid"]
                st = start_ticks(pid, proc_root=self.proc_root)
                hkey = "slot.%d:%d:%s" % (s["i"], pid, st)
                active_prog_keys.add(hkey)
                cur_sig = _holder_progress_sig(pid, self.proc_root, self.timing_log, self.check_log, cgate, timing=timing)
                prev = self.state["progress"].get(hkey)
                if prev is None:
                    self.state["progress"][hkey] = {"since": self.now, "last_progress": self.now, "sig": cur_sig}
                    idle_s = 0
                elif _progress_advanced(prev["sig"], cur_sig):
                    prev["last_progress"] = self.now
                    prev["sig"] = cur_sig
                    idle_s = 0
                    self.known_again("no-progress:%s" % hkey,
                                     "%s slot.%d holder pid %d progress reads again" % (WIDE, s["i"], pid))
                else:
                    idle_s = max(0, int(self.now - prev["last_progress"]))
                if idle_s >= NO_PROGRESS_S:
                    msg = ("%s slot.%d: holder pid %d has no new door-timing or check line for %d s (>= %d s); "
                           "reconciled (holder alive, active check slots=%d)" % (
                               WIDE, s["i"], pid, idle_s, NO_PROGRESS_S, len(cur_sig["check_slots"])))
                    self.outcome("holder-no-progress", "no-progress:%s" % hkey, msg)
                    stalled.append({"slot": "slot.%d" % s["i"], "pid": pid, "idle_s": idle_s})
                    stalled_texts.append(msg)
            self.state["progress"] = {k: v for k, v in self.state["progress"].items() if k in active_prog_keys}
            if stalled:
                readings["holder_progress"] = {"status": "raised", "no_progress_s": NO_PROGRESS_S, "stalled": stalled,
                                               "act": "reconciled-and-raised", "outcome": "; ".join(stalled_texts)}
            elif live_holders:
                readings["holder_progress"] = {"status": "ok", "no_progress_s": NO_PROGRESS_S, "stalled": [],
                                               "act": "none",
                                               "outcome": "%d live holder(s) making progress" % len(live_holders)}
            # who holds or waits in the wide line, and is their work already on main?
            procs = [("holder of slot.%d" % s["i"], s["pid"]) for s in live_holders]
            procs += [("waiter", w["pid"]) for w in g["waiters"] if w["pid"]]
            if procs and main_ok is None:
                main_ok, why = self.fetch(self.main_repo)
                if not main_ok:
                    self.outcome("unknown", "unknown:main", "origin/main cannot be read (%s): no publish is judged on "
                                 "main this tick" % why)
                else:
                    self.known_again("unknown:main", "origin/main can be read again")
            if main_ok:
                for role, pid in procs:
                    v, sha, why, clone = work_on_main(pid, self.main_repo, proc_root=self.proc_root)
                    if v is not True:
                        continue
                    st = start_ticks(pid, proc_root=self.proc_root)
                    key = "onmain:%d:%s" % (pid, st)
                    if not self.confirmed(key):
                        continue
                    if not is_publish(cmdline(pid, proc_root=self.proc_root)) or start_ticks(pid, proc_root=self.proc_root) != st:
                        continue                      # not a publish, or the pid was reused: nothing to end
                    try:
                        self.killer(pid, signal.SIGTERM)
                        did = "sent SIGTERM; its place in the line is free"
                    except OSError as e:
                        did = "SIGTERM failed (%s)" % e
                    self.outcome("ended-on-main", key, "the publish pid %d (%s, clone %s) holds work already on "
                                 "origin/main at %s (%s): %s" % (pid, role, clone, (sha or "?")[:12], why, did))
        self._check_verifier(reading, readings)
        # a key not seen this tick is no longer pending
        self.state["seen"] = {k: v for k, v in self.state["seen"].items() if k in self._seen_now}
        if self.relay:
            readings["remote"] = {}
            for name, target in ((n, t) for n, t in RELAY_HOSTS.items() if n != self.host):
                res = self.relay_host(name, target)
                reading.setdefault("relayed", {})[name] = res
                if res == "unknown":
                    readings["remote"][name] = {"status": "UNKNOWN", "act": "marked-unknown",
                                                "outcome": "%s cannot be read or is stale; reads UNKNOWN, never free" % game_names.show_machine(name)}
                elif res == "no Conductor log here":
                    readings["remote"][name] = {"status": "ok", "act": "none", "outcome": res}
                else:
                    readings["remote"][name] = {"status": "ok", "act": "relayed-lines", "outcome": res}
        # a said key that is not an unknown is forgotten after a day: the state stays small
        self.state["said"] = {k: v for k, v in self.state["said"].items()
                              if k.startswith("unknown:") or self.now - v.get("last", v.get("at", 0)) < 86400}
        _save(self.state_path, self.state)
        reading["acts"] = self.lines
        _save(os.path.join(self.home, "reading.json"), reading)
        return 0 if looked_any or all(v == "absent" for v in reading["gates"].values()) else 5

    def relay_host(self, name, target):
        """Each outcome line of `name` that this machine has not relayed goes into this machine's Conductor log once.
        A host that cannot be read reads unknown (said once until it reads again). -> a short reading."""
        if not self.log_path or not os.path.isdir(os.path.dirname(self.log_path)):
            return "no Conductor log here"
        text, why = self.ssh(target, "tail -n %d ~/rm/%s/outcomes.jsonl 2>/dev/null; echo; echo READING; "
                                     "cat ~/rm/%s/reading.json 2>/dev/null; exit 0" % (TAIL, HOME, HOME))
        key, shown = "unknown:host:%s" % name, game_names.show_machine(name)
        if text is None:
            self.outcome("unknown", key, "%s cannot be read (%s): its publish line reads unknown, not free" % (shown, why))
            return "unknown"
        lines, _, rtext = text.partition("\nREADING\n")
        try:
            r = json.loads(rtext) if rtext.strip() else None
        except ValueError:
            r = None
        at = r.get("at") if isinstance(r, dict) else None
        try:
            age = self.now - calendar.timegm(time.strptime(at, "%Y-%m-%dT%H:%M:%SZ")) if at else None
        except (TypeError, ValueError):
            age = None
        stale = "stale:host:%s" % name
        reading_unknown = age is None or age > 10 * 60
        if reading_unknown:
            self.outcome("unknown", stale, "%s's publish watchdog has no reading %s: its line reads unknown, not free"
                         % (shown, "since %s" % at if at else "at all"))
        else:
            self.known_again(stale, "%s's publish watchdog reads again" % shown)
        self.known_again(key, "%s can be read again" % shown)
        last = self.state["relayed"].get(name, "")
        newest = last
        n = 0
        for ln in lines.splitlines():
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            stamp = "%s %s" % (rec.get("at", ""), rec.get("key", ""))
            if stamp <= last:
                continue
            write_line("%s (relayed): %s" % (name, rec.get("text", "")), self.now, self.log_path)
            newest, n = max(newest, stamp), n + 1
        self.state["relayed"][name] = newest
        return "unknown" if reading_unknown else "%d new line(s)" % n


def _ssh_read(target, cmd):
    """-> (stdout, None) or (None, why)."""
    try:
        r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=10", target, cmd], capture_output=True,
                           text=True, timeout=SSH_S, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired) as e:
        return None, "ssh %s: %s" % (target, e)
    if r.returncode:
        return None, "ssh %s exited %d: %s" % (target, r.returncode, (r.stderr or "").strip()[:200])  # cut-ok: a reason
    return r.stdout, None


def _default_timing_log(main_repo):
    """-> (path, None) of the machine's publish_door.jsonl via door_timing.log_path, or (None, why)."""
    try:
        import door_timing
        return door_timing.log_path(main_repo), None
    except (ImportError, OSError, subprocess.SubprocessError) as e:
        return None, str(e)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("verb", choices=("tick", "show"))
    ap.add_argument("--rm-root")
    ap.add_argument("--main-repo", help="the clone whose origin/main the on-main looks read (default: this repo)")
    ap.add_argument("--log", help="the Conductor log (default: detached_helper.conductor_log_path)")
    ap.add_argument("--timing-log", help="publish_door.jsonl path (default: door_timing.log_path)")
    ap.add_argument("--no-relay", action="store_true")
    a = ap.parse_args(argv)
    root = rm_root_of(a.rm_root)
    if a.verb == "show":
        home = os.path.join(root, HOME)
        print(json.dumps(_load(os.path.join(home, "reading.json"), {"reading": "none yet"}), indent=1))
        try:
            with open(os.path.join(home, "outcomes.jsonl"), encoding="utf-8") as f:
                for ln in f.readlines()[-10:]:  # cut-ok: the last lines shown, the file keeps all
                    print(ln.rstrip())
        except OSError:
            print("no outcome lines yet")
        return 0
    main_repo = a.main_repo or os.path.abspath(os.path.join(HERE, "..", "..", ".."))
    timing_log = a.timing_log
    if timing_log is None:
        timing_log, _why = _default_timing_log(main_repo)
    return Ticker(root, main_repo, a.log or conductor_log_path(), relay=not a.no_relay,
                  timing_log=timing_log, verifier_act=_kick_verifier).tick()


if __name__ == "__main__":
    sys.exit(main())
