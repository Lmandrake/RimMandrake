#!/usr/bin/env python3
"""upkeep.py: the live acts that sat inside the old pipeline's ticks (Maturation, the Guardian test lane and the ticket lane),
run by the metronome's `chores` phase.

Page: design/specs/2026-12-27-stop-idle-machinery/boundary.md (upkeep_* promises).

    upkeep.py run [--root CLONE]     one pass: sync, sweeps, reading; exit 0, or 1 when an act could not be done
    upkeep.py status                 the last reading, in lines

The acts, each guarded by itself so that one fault never costs the others:
  clone sync        the clone that every timer runs from, level with origin/main (clone_level.sync_clone: the
                    repair of a stale or deleted file, then seat_sync)
  temporary stops   a stop of the user's at its age-out is lifted (temporary_stop.safe_sweep)
  pipe off          an off whose end condition reads true is lifted (pipe_off_end.safe_sweep)
  Guardian's games  each GAMES_EVERY_S, a Guardian game that nobody holds is stopped when it is swollen or was free for
                    IDLE_MIN (game_instance.py sizes, run there); <folder>/guardian_games.json feeds the alarm
                    steve.game_private_max_gb for a swollen game that a run still holds
  queued launches   while the hand queue holds a launch, each LAUNCHES_EVERY_S its drain starts in a unit of its own
                    (hand_queue.py drain --apply): a launch that waited for room starts when a host has room
  finished tickets  each TICKETS_EVERY_S, ticket_close.py starts in a unit of its own: it closes a ticket whose outcome
                    check holds, or whose alarm read clear
  Archmagi's memory  one Conductor log line when the free memory of Windows stays short, with the largest holders
                    (../Utils/host_memory.py)
  review pages      each PAGES_EVERY_S, review_pages.py starts in a unit of its own: it closes the pages that the user settled
                    and the older window of a page that stands open twice
The reading (<RM_DISPATCHER_STATE>/upkeep/reading.json; RM_UPKEEP_DIR overrides the folder) holds the clone's distance
from origin/main, which ops_watch.py's alarm maturation.clone_behind_min reads.
"""
import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
sys.path.append(os.path.join(HERE, "..", "Utils"))  # appended: shadows nothing
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
GAMES_EVERY_S = 5 * 60      # the swollen session of 2026-12-14 grew about 0.4 GB a minute: 2 GB between two looks
# budget: danger=idle games hold the memory that a run needs (his order of 2026-11-25); a shorter time makes the next run pay
# budget: one cold start of about 4 min; ends no work: only a game nobody holds is stopped
IDLE_MIN = 30
# budget: danger=one swollen game takes the memory of the others (Steve1 at 23.9 GB private, 2026-12-14); evidence=a normal
# budget: game holds 3.3 to 4 GB (2026-12-13, 2026-12-27); ends no work: only a game nobody holds is stopped
SWOLLEN_GB = 16.0
GAMES_CMD = ("cd ~/rm/dispatch && python3 src/RimMandrake/Utils/game_instance.py sizes --over %g --idle-min %g --stop-free "
             "--seat RUNNER" % (SWOLLEN_GB, IDLE_MIN))
# budget: danger=a lost connection holds the metronome's one beat; evidence=3.4 s wall (2026-12-27); the next look asks again
GAMES_CALL_S = 60

LAUNCHES_EVERY_S = 2 * 60   # a queued launch waits at most this long after room comes; one try costs about 5 s of processor
TICKETS_EVERY_S = 60 * 60   # one pass costs up to 1 min of processor; nothing waits on a closed ticket within the hour
PAGES_EVERY_S = 4 * 60      # with a pass of upkeep each 136 s (median) that is about each 5 min; one is 2 s of PowerShell
# budget: danger=a hung drain or check keeps its unit name, and no later one starts; evidence=longest 895.7 s (the list tick
# budget: that did both, 14 days to 2026-11-24)
UNIT_MAX_S = 10800


def udir():
    if os.environ.get("RM_UPKEEP_DIR"):
        return os.environ["RM_UPKEEP_DIR"]
    import doorbell
    return os.path.join(doorbell.state_dir(), "upkeep")


def _read(path):
    """-> the object in the file, {} when the file is not there yet, or raises: a torn state is said, never an empty one."""
    try:
        with open(path, encoding="utf-8") as f:
            got = json.load(f)
    except FileNotFoundError:
        return {}
    if not isinstance(got, dict):
        raise ValueError("%s is not an object" % path)
    return got


def _write(path, obj):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
    os.replace(tmp, path)


def _ssh(cmd):
    import host_guard
    r = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", host_guard.SSH_TARGETS["stevedesktop"], cmd],
                       capture_output=True, text=True, timeout=GAMES_CALL_S, stdin=subprocess.DEVNULL)
    return r.returncode, (r.stdout + r.stderr).strip()


def guardian_games(now, d=None, ssh=_ssh):
    """One look at Guardian's games, or None between two looks. -> ([what was stopped], cause of a failed look or None).
    A failed look is written with its cause, never as "no game"."""
    path = os.path.join(d or udir(), "guardian_games.json")
    try:
        last = _read(path).get("epoch") or 0
    except (OSError, ValueError):
        last = 0
    if 0 <= now - last < GAMES_EVERY_S:
        return None, None
    rec = {"epoch": now, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)), "limit_gb": SWOLLEN_GB}
    text = ""
    try:
        rc, text = ssh(GAMES_CMD)
        if rc:
            raise OSError("Guardian game look exited %d" % rc)
        rec["games"] = json.loads(text.splitlines()[-1])["games"]
    except Exception as e:      # noqa: BLE001  the look failed: said in the record, and the alarm reads UNMEASURED
        rec["error"] = "%s: %s; %s" % (type(e).__name__, e, text or "no answer")
    _write(path, rec)
    return ["%s: %s (%.1f GB, free %s min)" % (g["game"], g["act"], g["private_gb"], g.get("free_min"))
            for g in rec.get("games") or [] if g.get("act") in ("stopped", "stop failed")], rec.get("error")


def start_unit(name, script, *args, runner=subprocess.run):
    """Start one program of this clone in a unit of its own, so that a long one never holds the metronome's beat. -> True
    when it started, False while the last one still runs, or raises."""
    env = "PATH=%s/.local/bin:/usr/local/bin:/usr/bin:/bin" % os.path.expanduser("~")
    r = runner(["systemd-run", "--user", "--collect", "--quiet", "--unit", name, "--working-directory", REPO, "--nice", "10",
                "-p", "MemoryMax=2G", "-p", "RuntimeMaxSec=%d" % UNIT_MAX_S, "-E", env, "-E", "PYTHONUNBUFFERED=1",
                "-E", "RM_ROLE_UNIT=%s.service" % name, "--", sys.executable, os.path.join(HERE, script)] + list(args),
               capture_output=True, text=True, timeout=GAMES_CALL_S, stdin=subprocess.DEVNULL)
    if r.returncode and "already" in r.stderr:
        return False
    if r.returncode:
        raise OSError("systemd-run %s: exit %d: %s" % (name, r.returncode, r.stderr.strip()))
    return True


def _due(name, every_s, now, d):
    """True when the act's last start is at least every_s old; writes this start."""
    path = os.path.join(d or udir(), name + ".json")
    try:
        last = _read(path).get("epoch")
    except (OSError, ValueError):
        last = None
    if last is not None and 0 <= now - last < every_s:
        return False
    _write(path, {"epoch": now})
    return True


def queued_launches(now, d=None, waiting=None, start=start_unit):
    """Start the hand queue's drain while a launch waits in it. -> ([what], None)."""
    if waiting is None:
        import hand_queue
        waiting = hand_queue.entries()
    if not waiting or not _due("queued_launches", LAUNCHES_EVERY_S, now, d):
        return None, None
    return ["%d waiting; drain %s" % (len(waiting), "started" if start("rm-hand-launch", "hand_queue.py", "drain", "--apply")
                                      else "still runs")], None


def finished_tickets(now, d=None, start=start_unit):
    """Start one pass of ticket_close.py each TICKETS_EVERY_S. -> ([what], None)."""
    if not _due("finished_tickets", TICKETS_EVERY_S, now, d):
        return None, None
    return ["pass %s" % ("started" if start("rm-ticket-close", "ticket_close.py", "run", "--apply") else "still runs")], None


def host_memory(now, d=None):
    """Archmagi's memory: one line on the Conductor log when it stays short. -> ([what it says], cause or None)."""
    import host_memory as HM
    return HM.watch(now, d)


def review_pages(now, d=None, start=start_unit):
    """Start one pass of review_pages.py each PAGES_EVERY_S. -> ([what], cause of the last pass's failure or None)."""
    if not _due("review_pages", PAGES_EVERY_S, now, d):
        return None, None
    return ["pass %s" % ("started" if start("rm-review-pages", os.path.join("..", "Utils", "review_pages.py"), "run", "--apply")
                         else "still runs")], None


def live_acts(root):
    """-> [(name, call(now) -> (what it did or None, cause of a failure or None))], the real ones."""
    import clone_level as CL
    import pipe_off_end as POE
    import temporary_stop as TS

    def sync(now):
        said = CL.sync_clone(root)
        return said, said if "REFUSED" in said or "failed" in said or "could not look" in said else None

    def stops(now):
        rows, cause = TS.safe_sweep(True, now)
        return ["%s (act %s)" % (r["scope"], r["act"]) for r in rows or []], cause

    def offs(now):
        rows, cause = POE.safe_sweep(True, now)
        return ["%s: %s; %s" % (r["scope"], r["reading"], r["undo"]) for r in rows or [] if r.get("lifted")], cause
    return [("clone_sync", sync), ("temporary_stops_lifted", stops), ("pipe_offs_lifted", offs),
            ("guardian_games", guardian_games),
            ("queued_launches", queued_launches), ("finished_tickets", finished_tickets),
            ("host_memory", host_memory), ("review_pages", review_pages)]


def run(root, acts=None, clone=None, now=None, d=None):
    """One pass. `acts` and `clone` stand in for the live ones in a selftest. -> the reading."""
    now = now or time.time()
    d = d or udir()
    rd = {"at": now, "root": root, "faults": {}}
    for name, call in acts if acts is not None else live_acts(root):
        try:
            rd[name], cause = call(now)
        except Exception as e:      # noqa: BLE001  one act's fault never costs the others; the next pass tries again
            rd[name], cause = None, "%s: %s" % (type(e).__name__, e)
        if cause:
            rd["faults"][name] = str(cause)
    sp = os.path.join(d, "state.json")
    try:
        st = _read(sp)
    except (OSError, ValueError) as e:
        st = {}
        rd["faults"]["state"] = "started again from nothing: %s" % e
    try:
        rd["clone"] = clone(st, now) if clone else _clone(st, now, root)
    except Exception as e:          # noqa: BLE001  a clone that cannot be read is UNMEASURED, said
        rd["clone"] = {"at": now, "measured": False, "why": "%s: %s" % (type(e).__name__, e)}
    if not rd["clone"].get("measured"):
        rd["faults"]["clone"] = str(rd["clone"].get("why"))
    _write(sp, st)
    _write(os.path.join(d, "reading.json"), rd)
    return rd


def _clone(st, now, root):
    import clone_level as CL
    return CL.clone_reading(st, now, CL.clone_counts(root), head=CL.head_sha(CL.clone_head(root)))


def lines(rd):
    import clone_level as CL
    out = [CL.clone_line(rd.get("clone") or {}), "sync: %s" % rd.get("clone_sync")]
    for k in ("temporary_stops_lifted", "pipe_offs_lifted", "guardian_games", "queued_launches",
              "finished_tickets", "host_memory", "review_pages"):
        if rd.get(k):
            out.append("%s: %s" % (k, "; ".join(str(x) for x in rd[k])))
    return out + ["FAULT %s: %s" % kv for kv in sorted((rd.get("faults") or {}).items())]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--root", default=REPO)
    sub.add_parser("status")
    a = ap.parse_args(argv)
    if a.cmd == "status":
        p = os.path.join(udir(), "reading.json")
        rd = _read(p)
        if not rd:
            print("no reading yet: %s" % p)
            return 1
        print("read %d s ago" % (time.time() - rd["at"]))
    else:
        rd = run(os.path.abspath(a.root))
    print("\n".join(lines(rd)))
    return 1 if rd.get("faults") else 0


if __name__ == "__main__":
    sys.exit(main())
