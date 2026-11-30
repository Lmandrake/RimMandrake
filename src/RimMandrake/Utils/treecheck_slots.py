#!/usr/bin/env python3
"""A per-machine line for ./publish's door checks: at most SLOTS run their full checkout and checks at once, the rest
wait first come first served, and a dead holder frees its slot at once (a slot is a flock held by a live process).

    with Gate(root) as g:      # one publish
        g.take("tree checks")  # waits for a slot (no-op when held already, or inside a held slot); prints while it waits
        ...                    # the slot is dropped when the with block ends

The same line, per check: check_slot(root, what) holds one of checks_n() machine-wide slots for the life of one door
check, so the checks of every publish on the machine (the slot holders', the text door's, a red test's re-runs) are
live at most checks_n() at a time. One publish's checks share one Throttle, so its waiting line is said once per SAY_S.

The same line reads the machine's load (load_over: machine_line.py, list_dispatch.json machine_load_per_core times the
cores, the lane's own line): while the load is at or over the line, a check takes no free slot while another check of any
publish holds one. So over the line the machine's door runs one check at a time, and with no check running a publish
always starts one. RM_PUBLISH_LOAD_GATE=0 turns the load reading off for one machine.

Page: design/specs/2026-11-24-treecheck-slots/boundary.md (LIMITS names the danger and the measurement of SLOTS and of
checks_n).
Layout of `root`: slot.<i> (flocked by its holder; holds "pid argv"), queue/<time_ns>-<pid> (a waiter's ticket,
flocked by the waiter; one with no lock is a dead waiter's and is removed).
"""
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
        try:
            _LANE_CFG.append(ML.lane_cfg())
        except (OSError, ValueError) as e:
            return None, "list_dispatch.json could not be read: %s" % e
    return ML.over_line((read or ML.read_local)(), _LANE_CFG[0])


def slots_n():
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


class Gate:
    def __init__(self, root, n=None, say_s=SAY_S, poll_s=POLL_S, out=None, held_env=HELD_ENV, noun="tree-check slot",
                 throttle=None, load=None):
        """held_env: the variable a holder sets in its process (so its children pass at once), or None for a gate one
        thread of many holds (check_slot: the holder passes its children the variable itself). throttle: a Throttle
        shared by the gates of one publish, so they say one line between them. load: None, or a callable -> (over,
        why) (load_over): while over, the gate takes no free slot while another slot is held."""
        self.root, self.n = root, n if n is not None else slots_n()
        self.say_s, self.poll_s, self.out = say_s, poll_s, out or sys.stderr
        self.held_env, self.noun, self.throttle, self.load = held_env, noun, throttle, load
        self.fd, self.ours, self.blind_said = None, False, False

    def say(self, text):
        if self.throttle is None or self.throttle.ok():
            print("publish: " + text, file=self.out, flush=True)
            return True
        return False

    def _slot_paths(self):
        return [os.path.join(self.root, "slot.%d" % i) for i in range(self.n)]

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
        """-> the load's why while it is at or over the line, else None. A reading that cannot be had is said once
        (once per publish when the gates share a Throttle) and holds nothing."""
        if self.load is None:
            return None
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
            return None
        return (why or "at or over the line") if over else None

    def take(self, what="tree checks"):
        if self.fd is not None or (self.held_env and os.environ.get(self.held_env)):
            return
        qdir = os.path.join(self.root, "queue")
        try:
            os.makedirs(qdir, exist_ok=True)
            tmp = os.path.join(qdir, ".new-%d-%d-%d" % (os.getpid(), threading.get_ident(), time.time_ns()))
            tfd = os.open(tmp, os.O_CREAT | os.O_RDWR, 0o644)
            fcntl.flock(tfd, fcntl.LOCK_EX)              # locked before it is visible, so no live ticket reads as dead
            mine = "%020d-%d-%d" % (time.time_ns(), os.getpid(), threading.get_ident())
            os.rename(tmp, os.path.join(qdir, mine))
        except OSError as e:
            self.say("could not open the %s line %s (%s); running the %s without it" % (self.noun, self.root, e, what))
            return
        began, said = time.monotonic(), None
        try:
            while self.fd is None:
                live = self._live_tickets(qdir, mine)
                ahead = live.index(mine) if mine in live else 0
                over = self._read_load()
                # over the machine's load line, a free slot is taken only when no slot is held: one check at a time
                if ahead == 0 and not (over and self._holders()):
                    for p in self._slot_paths():
                        fd = _try_lock(p, keep=True)
                        if fd != HELD:
                            self.fd = fd
                            try:
                                os.ftruncate(fd, 0)
                                os.write(fd, ("%d %s\n" % (os.getpid(), (what + " " + " ".join(sys.argv))[:200])).encode())   # cut-ok: the lock-holder line (pid and command), not stored text
                            except OSError:
                                pass
                            break
                if self.fd is not None:
                    break
                now = time.monotonic() - began
                if said is None or now >= said + self.say_s:
                    h = self._holders()
                    tail = ("; the machine's load is at or over its line (%s), so no %s is taken while one is "
                            "held" % (over, self.noun)) if over else ""
                    if self.say("waiting %d s for a %s, %d ahead, %d running (%s); the %s start when one frees%s"
                                % (now, self.noun, ahead, len(h), ", ".join("pid " + x for x in h) or "none", what,
                                   tail)):
                        said = now if said is None else said + self.say_s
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


@contextlib.contextmanager
def check_slot(root, what, throttle=None, load=None):
    """Hold one of the machine's checks_n() check slots under `root` for the with block (one door check). Waits first
    come first served, with no time limit; passes at once inside a held check slot (CHECK_HELD_ENV set: a check's own
    fixture publish). While the machine's load is at or over its line (load, default load_over), it takes a free slot
    only when no check slot is held. The holder puts CHECK_HELD_ENV in its check's env itself. Thread-safe: each call is its own gate."""
    if os.environ.get(CHECK_HELD_ENV):
        yield
        return
    g = Gate(root, n=checks_n(), held_env=None, noun="check slot", throttle=throttle,
             load=load if load is not None else load_over)
    try:
        g.take("checks of this publish (next: %s)" % what)
        yield
    finally:
        g.drop()
