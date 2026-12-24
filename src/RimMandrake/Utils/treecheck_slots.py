#!/usr/bin/env python3
"""A per-machine line for ./publish's door checks: at most SLOTS run their full checkout and checks at once, the rest
wait first come first served, and a dead holder frees its slot at once (a slot is a flock held by a live process).

    with Gate(root) as g:      # one publish
        g.take("tree checks")  # waits for a slot (no-op when held already, or inside a held slot); prints while it waits
        ...                    # the slot is dropped when the with block ends

The same line, per check: check_slot(root, what) holds one of checks_n() machine-wide slots for the life of one door
check, so the checks of every publish on the machine (the slot holders', the text door's, a red test's re-runs) are
live at most checks_n() at a time. One publish's checks share one Throttle, so its waiting line is said once per SAY_S.

The same line reads the machine's load (load_cap: machine_line.py, list_dispatch.json machine_load_per_core times the
cores, the lane's own line). Under the line only the count bound holds. At or over it, the door keeps check slots of its
own, sized from measured processor idle and available memory (the load average counts short ticks and waits on D: as
processor work): the idle share over IDLE_FLOOR times the cores, and the GiB available over MEM_RESERVE_GIB per
MEM_PER_CHECK_GIB, the smaller, at least 1. At or over the alarm line (alarm_load_per_core), or with idle or memory
unreadable, that is one check at a time. With no check running a publish always starts one. RM_PUBLISH_LOAD_GATE=0
turns the load reading off for one machine.

Page: design/specs/2026-11-24-treecheck-slots/boundary.md (LIMITS names the danger and the measurement of SLOTS and of
checks_n).
Layout of `root`: slot.<i> (flocked by its holder; holds "pid argv"), queue/<time_ns>-<pid>-<thread> (a waiter's ticket,
flocked by the waiter, holding "n=<its slot count>"; one with no lock is a dead waiter's and is removed).

A waiter takes slot.<i> only while no live waiter ahead of it can take slot.<i>: a waiter tries slot.0 .. slot.<n-1>, its
own count. So when a machine's count rises (RM_TREECHECK_SLOTS 1 to 2), the publishes that began under the old count keep
slot.0 in their order, and a publish that began under the new count takes slot.1 past them (reach_of; page promise
a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take). An empty ticket (a waiter of the code before) reads its count from
its process's environment; a count that cannot be read keeps every slot behind that waiter.

The count has one source: the machine's settings file (machine_file: SteveDesktop's testcentre_env.sh in its runner
clone, the file .bashrc and the units source), read at each call of slots_n and again at each wait report of a waiter,
whose ticket then says the new count. A process's environment holds the count of its start, so a waiter that read it kept
one slot after the setting went to two (SteveDesktop, 2026-12-03 8:25 PM PST: three waiters, slot 1 free). Only a machine
with no such file (Archmagi) reads RM_TREECHECK_SLOTS from the environment, else SLOTS.

Gate(look=...): a callable read at each wait report; a true answer ends the wait (LeftTheLine, the waiter's ticket
removed): ./publish passes the look "is this publish's work already on origin/main" (landed_content.py).

Reserved recovery route (RIMMANDRAKE_RESERVE_RECOVERY_SLOT_IN_GATE_CODE_REPAIR_ALWAYS_RUNS, plan 03-merged.md A2):
ordinary slots and the reserved recovery slot are counted apart under `<root>/recovery`. A recovery publish naming an
open publish incident (verify_recovery_incident: cause `publish` or `tip_red` in told.jsonl) takes the reserved
recovery tree-check slot (recovery_gate, RECOVERY_SLOTS=1) and reserved recovery check slots (check_slot with
recovery=True, recovery_checks_n(), bypassing the load cap) at once while ordinary slots stay full; at most one
recovery publish runs at a time, and ordinary waiters still move on the ordinary gates.
"""
import re
import contextlib
import fcntl
import os
import sys
import threading
import time

# budget: danger=six door checks at once saturated SteveDesktop's disk (2026-11-24 5:49-9:41 PM PST: 100% busy, load 47, a
# budget: publish starved 148 min, hang guards fired on healthy git); evidence=Archmagi 2026-11-24: one run 50 s alone, 44 s
# budget: each at 2, 82 at 4, 133 at 6, 179 at 8: throughput flat from 2 up, so more only adds wait and load
SLOTS = 2
SLOTS_ENV = "RM_TREECHECK_SLOTS"
MACHINE_FILE_ENV = "RM_MACHINE_SETTINGS_FILE"   # names the machine's settings file elsewhere (a test, another layout)
MACHINE_FILE_REL = os.path.join("runner", "infrastructure", "stevedesktop", "testcentre_env.sh")   # under RM_ROOT
MACHINE_RM_ROOT = "/home/mandrake/rm"
_ASSIGN = re.compile(r"^\s*(?:export\s+)?%s=(.*)$" % SLOTS_ENV)
HELD_ENV = "RM_TREECHECK_SLOT_HELD"     # set while a slot is held: a child of a holder passes the gate at once
SAY_S = 30.0        # budget: ends no work: the waiting line repeats this often; the wait goes on
POLL_S = 0.2        # budget: ends no work: how often a waiter looks at the line

# budget: danger=past the load line (28 on Archmagi's 14 cores then, 14 since 2026-11-29, list_dispatch.json) timing tests read false
# budget: reds; evidence=Archmagi 2026-11-29 4:18-4:40 AM PST: load over 28, 47.1 at 4:33, 39 selftest processes under 3
# budget: publishes (2 slot holders at 6 checks each, the text door's 6 beside them): nothing bounded the checks across them
CHECKS_ENV = "RM_PUBLISH_CHECK_SLOTS"
CHECK_HELD_ENV = "RM_PUBLISH_CHECK_SLOT_HELD"   # in a check's env: its own door checks (a fixture publish) pass at once
LOAD_GATE_ENV = "RM_PUBLISH_LOAD_GATE"          # "0": this machine's check line does not read the load
_LANE_CFG = []                                  # list_dispatch.json, read once per process

RECOVERY_DIR = "recovery"                       # subfolder under each gate root: counted apart from ordinary slots
# budget: danger=unbounded concurrent recovery publishes recreate six-at-once disk saturation (2026-11-24, load 47,
# budget: 148 min starvation) while ordinary slots are also full; evidence=design/specs/2026-12-03-publish-gate-cost/
# budget: trial_two_slots.md (three trees on SteveDesktop raised load to 30.6 and did not shorten a publish): 1 at a time
RECOVERY_SLOTS = 1
# budget: danger=unbounded recovery checks beside full ordinary check slots could push the machine into ENOMEM
# budget: (Archmagi 2026-11-29, load 37-50); evidence=trial_two_slots.md (2026-12-03 9:04 PM PST: a route-1 publish
# budget: waited 0 s for its tree slot but 1954 s in sum for check slots under the load cap) and 2026-12-02 memory
# budget: reading (275 MiB max per check, 4 GiB reserve): 2 reserved check slots run a gate repair past the load cap
RECOVERY_CHECK_SLOTS = 2
RECOVERY_CHECKS_ENV = "RM_PUBLISH_RECOVERY_CHECK_SLOTS"
RECOVERY_INCIDENT_CAUSES = ("publish", "tip_red")
RECOVERY_ROUTE_DOC = "design/specs/2026-12-03-publish-gate-cost/recovery_route.md"

# budget: danger=over the launch line the door ran one check at a time while the processors were two-thirds idle, and
# budget: ten landings waited (RIMMANDRAKE_FIX_DOOR_STARVED_BY_LOAD_LINE_PROCESSORS_IDLE, Archmagi 3:21 PM PST 2026-12-02:
# budget: load 12-17 on 14 cores, vmstat 64-71% idle, slot held 46 and 50 min); evidence of the floor=at 1.5 per core the
# budget: 1 min load reached 26.8 and idle fell to about 45% (the Conductor stepped back to 1.25): the door takes no slot
# budget: of its own that its reading says would drive idle under that state
IDLE_FLOOR = 0.45
IDLE_SAMPLE_S = 1.0     # budget: ends no work: the window over which /proc/stat's idle share is measured
IDLE_KEEP_S = 5.0       # budget: ends no work: a reading is reused this long; takes in that time are bounded by the cap
# budget: danger=2026-11-29, load 37-50 for hours, rm on D: returned ENOMEM; evidence=Archmagi 5:48 PM PST 2026-12-02:
# budget: 33 selftest processes under about 12 publishes held 1726 MiB, the largest 275 MiB; MemAvailable 16.3 of 27.4
# budget: GiB, 7.0 GiB of swap in use. A check is given 1 GiB (about 3.6x the largest process), and 4 GiB (about 15% of
# budget: the memory) stays free for the games and the runs
MEM_PER_CHECK_GIB = 1.0
MEM_RESERVE_GIB = 4.0
_IDLE = {"at": None, "val": (None, "not read yet")}
_IDLE_LOCK = threading.Lock()


def load_over(read=None):
    """-> (over, why) for the check line: over is True while the machine's load is at or over its line
    (machine_line.over_line: the larger of the 1 and 5 minute loads against machine_load_per_core times the cores),
    False under it or with the reading off (LOAD_GATE_ENV=0), None when the load or the line could not be read (why
    says which). read: a stand-in for machine_line.read_local."""
    if os.environ.get(LOAD_GATE_ENV, "").strip() == "0":
        return False, None
    try:
        import machine_line as ML
    except ImportError:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
        try:
            import machine_line as ML
        except ImportError as e:
            return None, "machine_line.py could not be imported: %s" % e
    if not _LANE_CFG:
        import control as C                 # machine_line put rimflow on the path; SettingUnreadable/Missing subclass these
        try:
            _LANE_CFG.append(ML.lane_cfg())
        except (OSError, ValueError, C.Unreadable, C.Refused) as e:
            return None, "the machine line's settings could not be read: %s" % e
    return ML.over_line((read or ML.read_local)(), _LANE_CFG[0])


def _refuse_live(what):
    try:
        import test_process
    except ImportError:
        sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "rimflow"))
        import test_process
    test_process.refuse_live_read(what)


def _cpu_times():
    with open("/proc/stat", encoding="ascii") as fh:
        f = fh.readline().split()
    if not f or f[0] != "cpu":
        raise ValueError("the first line of /proc/stat is not the cpu line")
    v = [int(x) for x in f[1:9]]            # user nice system idle iowait irq softirq steal
    return v[3], sum(v)


def read_cpu_idle(sample_s=None):
    """-> (idle fraction, None), or (None, why) when it cannot be read: the share of processor time that was idle
    (iowait not counted as idle) over IDLE_SAMPLE_S, from /proc/stat. One reading serves every thread for IDLE_KEEP_S.
    Under the door's flag (test_process.DOOR_MARK) a live read raises TEST READ LIVE STATE."""
    _refuse_live("the processor idle share (/proc/stat)")
    with _IDLE_LOCK:
        now = time.monotonic()
        if _IDLE["at"] is not None and now - _IDLE["at"] < IDLE_KEEP_S:
            return _IDLE["val"]
        try:
            i0, t0 = _cpu_times()
            time.sleep(IDLE_SAMPLE_S if sample_s is None else sample_s)
            i1, t1 = _cpu_times()
            val = ((i1 - i0) / float(t1 - t0), None) if t1 > t0 else (None, "no processor time passed in /proc/stat")
        except (OSError, ValueError, IndexError) as e:
            val = (None, "/proc/stat could not be read: %s" % e)
        _IDLE["at"], _IDLE["val"] = time.monotonic(), val
        return val


def read_mem_available():
    """-> (GiB available, None) from /proc/meminfo MemAvailable, or (None, why). Under the door's flag a live read
    raises TEST READ LIVE STATE."""
    _refuse_live("the available memory (/proc/meminfo)")
    try:
        with open("/proc/meminfo", encoding="ascii") as fh:
            for ln in fh:
                if ln.startswith("MemAvailable:"):
                    return int(ln.split()[1]) / 1048576.0, None
    except (OSError, ValueError, IndexError) as e:
        return None, "/proc/meminfo could not be read: %s" % e
    return None, "/proc/meminfo has no MemAvailable line"


def load_cap(read=None, idle=None, mem=None):
    """-> (cap, why) for the check line. cap: False under the line (or the reading off, LOAD_GATE_ENV=0): the count bound
    alone; None when the load or the line could not be read (why says which); else an int >= 1, the most door checks
    that may run at once: 1 at or over the alarm line (machine_line.alarm_line_of, the larger of the 1 and 5 minute
    loads) or when idle or memory cannot be read, else the smaller of int((idle - IDLE_FLOOR) x cores) and
    int((GiB available - MEM_RESERVE_GIB) / MEM_PER_CHECK_GIB), at least 1. read, idle, mem: stand-ins for
    machine_line.read_local, read_cpu_idle and read_mem_available."""
    got = []

    def once():                             # one load reading serves the launch line and the alarm line
        if not got:
            import machine_line as ML       # load_over put it on the path before it reads
            got.append((read or ML.read_local)())
        return got[0]
    over, why = load_over(read=once)
    if over is not True:
        return over, why
    import machine_line as ML
    r = once()
    if "could_not_look" in r:
        return None, r["could_not_look"]
    alarm, _per, why_a = ML.alarm_line_of(r["cores"], _LANE_CFG[0])
    if alarm is None:
        return 1, "%s; the alarm line could not be read (%s), so one check at a time" % (why, why_a)
    if max(r["load1"], r["load5"]) >= alarm:
        return 1, "%s; at or over the alarm line of %g, so one check at a time" % (why, alarm)
    i, why_i = (idle or read_cpu_idle)()
    if i is None:
        return 1, "%s; the processor idle share could not be read (%s), so one check at a time" % (why, why_i)
    g, why_m = (mem or read_mem_available)()
    if g is None:
        return 1, "%s; the available memory could not be read (%s), so one check at a time" % (why, why_m)
    # round(.., 6): (0.95 - 0.45) x 14 is 6.9999... in floating point, and is 7 slots
    k = max(1, min(int(round((i - IDLE_FLOOR) * r["cores"], 6)), int(round((g - MEM_RESERVE_GIB) / MEM_PER_CHECK_GIB, 6))))
    return k, "%s; the processors are %d%% idle and %.1f GiB is available, so at most %d check%s at once" % (
        why, round(i * 100), g, k, "" if k == 1 else "s")


def machine_file(rm_root=None):
    """-> the path of the machine's settings file: MACHINE_FILE_ENV, else <RM_ROOT>/MACHINE_FILE_REL (RM_ROOT: rm_root,
    else PUBLISH_RM_ROOT, else MACHINE_RM_ROOT). The file may not exist (Archmagi has none)."""
    named = os.environ.get(MACHINE_FILE_ENV, "").strip()
    if named:
        return named
    return os.path.join(rm_root or os.environ.get("PUBLISH_RM_ROOT") or MACHINE_RM_ROOT, MACHINE_FILE_REL)


def read_machine_slots(rm_root=None):
    """-> (n, None) the count the machine's settings file sets (its last uncommented assignment of SLOTS_ENV, as the
    shell reads it; SLOTS when the file sets none); (None, None) when the machine has no such file; (None, why) when the
    file or its value cannot be read."""
    path = machine_file(rm_root)
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            text = f.read()
    except FileNotFoundError:
        return None, None
    except OSError as e:
        return None, "%s cannot be read: %s" % (path, e)
    val = None
    for ln in text.splitlines():
        m = _ASSIGN.match(ln)
        if m:
            val = m.group(1).split("#", 1)[0].strip().strip("'\"")
    if val is None:
        return SLOTS, None
    if not val.isdigit() or int(val) < 1:
        return None, "%s sets %s=%r, not a count" % (path, SLOTS_ENV, val)
    return int(val), None


def slots_n(rm_root=None):
    """The machine's tree-check slot count, read now: the settings file's (read_machine_slots); with no file, or one
    that cannot be read, this process's RM_TREECHECK_SLOTS, else SLOTS."""
    n, _why = read_machine_slots(rm_root)
    if n is not None:
        return n
    v = os.environ.get(SLOTS_ENV, "").strip()
    try:
        return max(1, int(v)) if v else SLOTS
    except ValueError:
        print("treecheck_slots: %s=%r is not a number; using %d" % (SLOTS_ENV, v, SLOTS), file=sys.stderr, flush=True)
        return SLOTS


def checks_n():
    """The machine's bound on live door checks: RM_PUBLISH_CHECK_SLOTS, else half the cores, at least 2."""
    dflt = max(2, (os.cpu_count() or 4) // 2)
    v = os.environ.get(CHECKS_ENV, "").strip()
    try:
        return max(1, int(v)) if v else dflt
    except ValueError:
        print("treecheck_slots: %s=%r is not a number; using %d" % (CHECKS_ENV, v, dflt), file=sys.stderr, flush=True)
        return dflt


def recovery_checks_n():
    """The machine's reserved check slots for a recovery publish: RM_PUBLISH_RECOVERY_CHECK_SLOTS, else RECOVERY_CHECK_SLOTS."""
    v = os.environ.get(RECOVERY_CHECKS_ENV, "").strip()
    try:
        return max(1, int(v)) if v else RECOVERY_CHECK_SLOTS
    except ValueError:
        print("treecheck_slots: %s=%r is not a number; using %d" % (RECOVERY_CHECKS_ENV, v, RECOVERY_CHECK_SLOTS),
              file=sys.stderr, flush=True)
        return RECOVERY_CHECK_SLOTS


def verify_recovery_incident(incident_id, ops_dir=None):
    """-> (incident dict, None) when `incident_id` names an open publish incident (cause in RECOVERY_INCIDENT_CAUSES)
    in told.jsonl, else (None, refusal_msg) naming why and the path to pass."""
    iid = (incident_id or "").strip()
    if not iid:
        return None, ("recovery claim refused: --recovery requires an open publish incident id (empty id given). "
                      "Path to pass: run ./publish without --recovery for ordinary work, or run `rimflow incidents` "
                      "to find an open publish incident id (cause %s)." % " or ".join(RECOVERY_INCIDENT_CAUSES))
    try:
        import incident as INC
    except ImportError:
        roots = [os.path.dirname(os.path.abspath(__file__))] + [p for p in list(sys.path) if p]
        for d in roots:
            cand = os.path.join(os.path.dirname(os.path.abspath(d)), "rimflow")
            if os.path.isfile(os.path.join(cand, "incident.py")) and cand not in sys.path:
                sys.path.insert(0, cand)
                break
        try:
            import incident as INC
        except ImportError as e:
            return None, ("recovery claim refused: incident.py could not be imported (%s). Path to pass: run "
                          "./publish without --recovery, or use route 2 in %s." % (e, RECOVERY_ROUTE_DOC))
    path = INC.told_path(ops_dir)
    rows = INC.read_rows(path)
    if rows is None:
        return None, ("recovery claim refused: the incident ledger %s could not be read (could not verify %r). "
                      "Path to pass: repair %s, run ./publish without --recovery, or use route 2 in %s."
                      % (path, iid, path, RECOVERY_ROUTE_DOC))
    incs, _signals = INC.fold(rows)
    open_pub = sorted(x["id"] for x in incs.values()
                      if x.get("state") == "open" and x.get("cause") in RECOVERY_INCIDENT_CAUSES)
    hint = (" Open publish incidents: %s." % ", ".join(open_pub)) if open_pub else " No publish incident is open."
    inc = incs.get(iid)
    if inc is None:
        return None, ("recovery claim refused: %r is not a recorded incident in %s.%s Path to pass: run ./publish "
                      "without --recovery for ordinary work, or pass an open publish incident id from `rimflow incidents` "
                      "(or follow %s when the gate itself cannot record one)." % (iid, path, hint, RECOVERY_ROUTE_DOC))
    if inc.get("state") != "open":
        return None, ("recovery claim refused: incident %s is %s, not open.%s Path to pass: run ./publish without "
                      "--recovery for ordinary work, or pass an open publish incident id from `rimflow incidents`."
                      % (iid, inc.get("state") or "not open", hint))
    if inc.get("cause") not in RECOVERY_INCIDENT_CAUSES:
        return None, ("recovery claim refused: open incident %s has cause %r, not a publish incident (%s).%s "
                      "Path to pass: run ./publish without --recovery for ordinary work, or pass an open publish "
                      "incident id from `rimflow incidents`."
                      % (iid, inc.get("cause"), ", ".join(RECOVERY_INCIDENT_CAUSES), hint))
    return inc, None


class Throttle:
    """Shared by the threads of one publish: ok() is True at most once per say_s, so six waiting checks say one line."""
    def __init__(self, say_s=SAY_S):
        self.say_s, self.last, self.lock = say_s, None, threading.Lock()
        self.blind_said = False     # the could-not-look line of the load reading: said once for the whole publish

    def first_blind(self):
        with self.lock:
            first, self.blind_said = not self.blind_said, True
            return first

    def ok(self):
        with self.lock:
            now = time.monotonic()
            if self.last is None or now - self.last >= self.say_s:
                self.last = now
                return True
            return False


HELD, FREE = -2, -1      # _try_lock's two answers that are not a kept fd
DROPS_MARK = "[drops]"   # ends a slot record written by a holder whose drop empties it: one left on a free slot is a death


class LeftTheLine(Exception):
    """A waiter's look (Gate(look=...)) answered true: the wait ended, the ticket is gone. args[0]: the look's answer."""


class PastDeadline(Exception):
    """A wait for a slot reached its caller's deadline (a test time budget, design/specs/2026-12-04-test-time-budgets/
    boundary.md door_never_waits_for_a_slot): the work that waited is deferred, never run late."""


def _try_lock(path, keep, create=True):
    """-> an fd holding path's flock (keep=True), FREE (keep=False: it was free; probed and released at once), or HELD
    (a live process holds it). An OSError (the file or its folder cannot be opened) is raised: could not look.
    create=False: a path that is gone raises FileNotFoundError (a ticket that left the line), not made again."""
    fd = os.open(path, (os.O_CREAT if create else 0) | os.O_RDWR, 0o644)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        os.close(fd)
        return HELD
    if keep:
        return fd
    os.close(fd)
    return FREE


def reach_of(path, n_env=SLOTS_ENV, default=SLOTS):
    """-> how many slots the waiter of the ticket at `path` tries (it tries slot.0 .. slot.<k-1>), or None when that
    cannot be read (then no slot may be taken past it). A ticket holds "n=<k>". An empty ticket is a waiter of the code
    before: its process's environment names its count (n_env), and an environment without it means the default; n_env
    None (a gate whose count the environment does not set alone) reads None."""
    try:
        with open(path) as f:
            text = f.read().strip()
    except OSError:
        return None
    if text.startswith("n="):
        v = text[2:].split()[0] if text[2:].split() else ""
        return int(v) if v.isdigit() and int(v) >= 1 else None
    if text or n_env is None:
        return None
    parts = os.path.basename(path).split("-")
    if len(parts) < 2 or not parts[1].isdigit():
        return None
    try:
        with open("/proc/%s/environ" % parts[1], "rb") as f:
            env = dict(kv.split(b"=", 1) for kv in f.read().split(b"\0") if b"=" in kv)
    except OSError:
        return None
    v = env.get(n_env.encode(), b"").decode(errors="replace").strip()
    if not v:
        return default
    try:
        return max(1, int(v))
    except ValueError:
        return default          # slots_n() of that process read the same text and took the default


class Gate:
    def __init__(self, root, n=None, say_s=None, poll_s=POLL_S, out=None, held_env=HELD_ENV, noun="tree-check slot",
                 throttle=None, load=None, n_env=SLOTS_ENV, look=None, cancel=None):
        """held_env: the variable a holder sets in its process (so its children pass at once), or None for a gate one
        thread of many holds (check_slot: the holder passes its children the variable itself). throttle: a Throttle
        shared by the gates of one publish, so they say one line between them. load: None, or a callable -> (over,
        why) (load_cap): over is False (no load bound), None (could not look: said once), True (1) or an int k: the
        gate takes no free slot while k slots are held. n_env: the variable that sets the count of a waiter of the code
        before, whose ticket is empty (reach_of), or None (then such a waiter keeps every slot behind it). n None: the
        machine's count (slots_n of the RM_ROOT that holds `root`), read again at each wait report. look: None, or a
        callable read at each wait report; a true answer ends the wait with LeftTheLine(answer). cancel: None, or a
        fast local callable checked on each poll; a true answer ends the wait immediately with LeftTheLine(answer)."""
        self.rm_root = os.path.dirname(os.path.abspath(root))
        self.reread = n is None
        self.root, self.n, self.n_env = root, n if n is not None else slots_n(self.rm_root), n_env
        self.say_s, self.poll_s, self.out = SAY_S if say_s is None else say_s, poll_s, out or sys.stderr
        self.look, self.look_said, self.cancel = look, False, cancel
        self.held_env, self.noun, self.throttle, self.load = held_env, noun, throttle, load
        self.fd, self.ours, self.blind_said = None, False, False
        self.deadline = None            # time.monotonic() past which take() raises PastDeadline (a test time budget)

    def say(self, text):
        if self.throttle is None or self.throttle.ok():
            print("publish: " + text, file=self.out, flush=True)
            return True
        return False

    def _slot_paths(self):
        return [os.path.join(self.root, "slot.%d" % i) for i in range(self.n)]

    @contextlib.contextmanager
    def _admission_lock(self):
        # A ticket cannot become visible ahead of a waiter that is deciding whether to take a slot.
        with open(os.path.join(self.root, ".admission.lock"), "a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            yield

    def _live_tickets(self, qdir, mine):
        """-> the sorted names of live waiters' tickets; a ticket with no lock on it is a dead waiter's: removed."""
        live = []
        for name in sorted(os.listdir(qdir)):
            if name.startswith("."):
                continue
            p = os.path.join(qdir, name)
            if name != mine:
                try:
                    free = _try_lock(p, keep=False, create=False) == FREE
                except FileNotFoundError:                 # it left the line between the listing and the look
                    continue
                if free:                                  # nobody holds it: its waiter died
                    try:
                        os.unlink(p)
                    except FileNotFoundError:
                        pass
                    continue
            live.append(name)
        return live

    def _holders(self):
        out = []
        for p in self._slot_paths():
            try:
                held = _try_lock(p, keep=False) == HELD
            except OSError:
                held = False
            if held:
                try:
                    out.append(open(p).read().strip().split(" ")[0] or "?")
                except OSError:
                    out.append("?")
        return out

    def _read_load(self):
        """-> (cap, why): cap None (no load bound) or the most slots that may be held at once, and the load's why. A
        reading that cannot be had is said once (once per publish when the gates share a Throttle) and holds nothing."""
        if self.load is None:
            return None, None
        try:
            over, why = self.load()
        except Exception as e:  # noqa: BLE001 - a reader that broke could not look; the checks go on
            over, why = None, "%s: %s" % (type(e).__name__, e)
        if over is None:
            first = self.throttle.first_blind() if self.throttle is not None else not self.blind_said
            self.blind_said = True
            if first:
                print("publish: the machine's load line did not look (%s); the checks run on the %s bound alone"
                      % (why, self.noun), file=self.out, flush=True)
            return None, None
        if over is False:
            return None, None
        return max(1, int(over)), why or "at or over the line"

    def _reread_n(self, tfd):
        """The machine's count, read again (a waiter of a gate with no fixed n): a new count is said, and the ticket
        says it, so the waiters behind read this waiter's reach (reach_of). Written in place: never empty to a reader."""
        if not self.reread:
            return
        n = slots_n(self.rm_root)
        if n == self.n:
            return
        self.say("the machine's tree-check slot count is now %d (it was %d when this publish began to wait)" % (n, self.n))
        self.n = n
        try:
            data = ("n=%d\n" % n).encode()
            os.pwrite(tfd, data, 0)
            os.ftruncate(tfd, len(data))
        except OSError:
            pass

    def _looked(self):
        """-> the look's answer, or None. A look that raises could not look: said once, and the wait goes on."""
        if self.look is None:
            return None
        try:
            return self.look()
        except Exception as e:  # noqa: BLE001 - a look that broke leaves the publish in the line, as before the look
            if not self.look_said:
                self.look_said = True
                print("publish: the look at origin/main did not look (%s: %s); this publish keeps its place"
                      % (type(e).__name__, e), file=self.out, flush=True)
            return None

    def take(self, what="tree checks"):
        if self.fd is not None or (self.held_env and os.environ.get(self.held_env)):
            return
        qdir = os.path.join(self.root, "queue")
        tfd = None
        try:
            os.makedirs(qdir, exist_ok=True)
            tmp = os.path.join(qdir, ".new-%d-%d-%d" % (os.getpid(), threading.get_ident(), time.time_ns()))
            tfd = os.open(tmp, os.O_CREAT | os.O_RDWR, 0o644)
            fcntl.flock(tfd, fcntl.LOCK_EX)              # locked before it is visible, so no live ticket reads as dead
            os.write(tfd, ("n=%d\n" % self.n).encode())  # before it is visible: the waiters behind read its reach
            with self._admission_lock():
                mine = "%020d-%d-%d" % (time.time_ns(), os.getpid(), threading.get_ident())
                os.rename(tmp, os.path.join(qdir, mine))
        except OSError as e:
            if tfd is not None:
                os.close(tfd)
                with contextlib.suppress(OSError):
                    os.unlink(tmp)
            self.say("could not open the %s line %s (%s); running the %s without it" % (self.noun, self.root, e, what))
            return
        began, said = time.monotonic(), None
        try:
            while self.fd is None:
                if self.cancel is not None:
                    why = self.cancel()
                    if why:
                        raise LeftTheLine(why)
                cap, over = self._read_load()
                with self._admission_lock():
                    live = self._live_tickets(qdir, mine)
                    ahead = live.index(mine) if mine in live else 0
                    # a slot that a live waiter ahead can take is that waiter's turn: only the slots past the reach of
                    # every waiter ahead are open to this one (all of them when it is first)
                    reach = [reach_of(os.path.join(qdir, t), self.n_env) for t in live[:ahead]]
                    first_open = 0 if not reach else (self.n if None in reach else max(reach))
                    # over the machine's load line, a free slot is taken only while fewer than cap slots are held
                    if first_open < self.n and (cap is None or len(self._holders()) < cap):
                        for p in self._slot_paths()[first_open:]:
                            fd = _try_lock(p, keep=True)
                            if fd != HELD:
                                self.fd = fd
                                try:
                                    os.ftruncate(fd, 0)
                                    os.write(fd, ("%d %s %s\n" % (os.getpid(), (what + " " + " ".join(sys.argv))[:200], DROPS_MARK)).encode())   # cut-ok: the lock-holder line (pid and command), not stored text
                                except OSError:
                                    pass
                                break
                if self.fd is not None:
                    break
                if self.deadline is not None and time.monotonic() >= self.deadline:
                    raise PastDeadline("no %s within the budget (waited %d s)" % (self.noun, time.monotonic() - began))
                now = time.monotonic() - began
                if said is None or now >= said + self.say_s:
                    self._reread_n(tfd)
                    answer = self._looked()
                    if answer:
                        raise LeftTheLine(answer)
                    h = self._holders()
                    tail = ("; the machine's load is at or over its line (%s), so no %s is taken while %d %s "
                            "held" % (over, self.noun, cap, "is" if cap == 1 else "are")) if cap is not None else ""
                    if self.say("waiting %d s for a %s, %d ahead, %d running (%s); the %s start when one frees%s"
                                % (now, self.noun, ahead, len(h), ", ".join("pid " + x for x in h) or "none", what,
                                   tail)):
                        said = now if said is None else said + self.say_s
                if self.cancel is not None:
                    why = self.cancel()
                    if why:
                        raise LeftTheLine(why)
                time.sleep(self.poll_s)
        except OSError as e:                             # the line could not be read: could not look, not a refusal
            self.say("could not read the %s line %s (%s); running the %s without it" % (self.noun, self.root, e, what))
        finally:
            try:
                os.unlink(os.path.join(qdir, mine))
            except FileNotFoundError:
                pass
            os.close(tfd)
        if self.fd is None:
            return
        if self.held_env:
            os.environ[self.held_env] = str(os.getpid())
            self.ours = True
        if said is not None and self.throttle is None:
            self.say("took a %s after %d s" % (self.noun, time.monotonic() - began))

    def drop(self):
        if self.fd is not None:
            with contextlib.suppress(OSError):           # a slot's record names a live holder only: one left behind
                os.ftruncate(self.fd, 0)                 # names a holder that died (publish_watchdog.py reads it)
            os.close(self.fd)                            # closing releases the flock
            self.fd = None
        if self.ours:
            os.environ.pop(self.held_env, None)
            self.ours = False

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.drop()
        return False


def recovery_gate(root, say_s=None, poll_s=POLL_S, out=None, look=None):
    """The reserved tree-check gate under `root` for a recovery publish: RECOVERY_SLOTS (1) slot counted apart from
    ordinary slots, so ordinary holders never block recovery and at most one recovery publish runs at once."""
    return Gate(os.path.join(root, RECOVERY_DIR), n=RECOVERY_SLOTS, say_s=say_s, poll_s=poll_s, out=out,
                held_env=HELD_ENV, noun="recovery tree-check slot", n_env=None, look=look)


@contextlib.contextmanager
def check_slot(root, what, throttle=None, load=None, deadline=None, recovery=False):
    """Hold one of the machine's checks_n() check slots under `root` for the with block (one door check). Waits first
    come first served, with no time limit; passes at once inside a held check slot (CHECK_HELD_ENV set: a check's own
    fixture publish). While the machine's load is at or over its line (load, default load_cap), it takes a free slot
    only while fewer check slots than load_cap's cap are held. With recovery=True, holds one of the machine's reserved
    recovery_checks_n() check slots under <root>/recovery apart from ordinary check slots and bypassing the load cap.
    The holder puts CHECK_HELD_ENV in its check's env itself. Thread-safe: each call is its own gate."""
    if os.environ.get(CHECK_HELD_ENV):
        yield
        return
    if recovery:
        g = Gate(os.path.join(root, RECOVERY_DIR), n=recovery_checks_n(), held_env=None, noun="recovery check slot",
                 throttle=throttle, load=None, n_env=None)
        g.deadline = deadline
        try:
            g.take("checks of this publish (next: %s)" % what)
            yield
        finally:
            g.drop()
        return
    if load is False:
        gate_load = None
    elif load is not None:
        gate_load = load
    else:
        try:
            import door_cgroup
        except ImportError:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import door_cgroup
        gate_load = None if door_cgroup.bounded_info()[0] is not None else load_cap
    g = Gate(root, n=checks_n(), held_env=None, noun="check slot", throttle=throttle,
             load=gate_load, n_env=None)
    g.deadline = deadline          # time.monotonic() past which the wait ends with PastDeadline (None: no end)
    try:
        g.take("checks of this publish (next: %s)" % what)
        yield
    finally:
        g.drop()
