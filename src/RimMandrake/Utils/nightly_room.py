#!/usr/bin/env python3
"""nightly_room: the nightly sweep leaves the machine room under its launch line.

Page: design/specs/2026-12-04-test-time-budgets/boundary.md, promise nightly_yields_to_the_machine_line. Item
RIMMANDRAKE_THE_NIGHTLY_SELFTEST_SWEEP_NO_LONGER_HOLDS_MODS.

The machine's launch line (machine_line.line_of: ticket_lane.machine_load_per_core times the cores) holds every launch of
mod work while the larger of the 1 and 5 minute machine loads is at or over it. Read 2026-12-14 3:30 AM PST on Archmagi:
the nightly's checks ran six at a time in rm-harness.slice and used 7.1 of the 13.3 busy CPUs, and two mods' Gemini fix
runs sat "queued for room" behind the line for about an hour. So the sweep keeps one check running always (it moves),
and starts another only while the machine load plus the room of one launch (ticket_lane.load_per_run) is under the line:
a launch of mod work still fits beside the sweep.

    Yield().may_start(own_live) -> bool    the mod-test pool's question before it starts one more test
    Yield().enter(deadline) -> bool        a door-check thread's wait for its turn (False: the deadline came first)
    Yield().leave()                        that thread's check ended
    room(reading, cfg) -> (True|False|None, why)   pure: None is could not look (said once; the sweep runs on its own bound)
    line_env(setting=None) -> (text, None) | (None, why)   nightly_scope.run's reading of the live line, handed down in ENV

The runner (run_selftests.py) is a test process (test_process.under_test), so every settings read inside it gets the
frozen fixture (1.0 per core, not the store's value): read 2026-12-14 4:01 AM PST, the first hand sweep held at a line
of 14 while the store said 17.5. So nightly_scope.py, which is no test process, reads the store and hands the two
numbers down in ENV; the Yield reads only ENV (or a cfg its caller gives).
"""
import json
import math
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
# budget: danger=a pool that polls every second reads the load each time; ends no work: a reading stands this long, then
# budget: the next question reads again (machine_line keeps its own 30 s cache of the Windows read beneath it)
READ_S = 15
# budget: danger=a waiting door-check thread that spins; ends no work: it looks again after this, the wait goes on
POLL_S = 5
# budget: danger=a held sweep that fills its log; ends no work: it says it is held at most this often
SAY_S = 300
ENV = "RM_NIGHTLY_LINE"         # {"machine_load_per_core": x, "load_per_run": y}, from the control store


def line_env(setting=None):
    """-> (the ENV text, None), or (None, why) when the store cannot be read. setting: a stand-in for
    control_settings.setting. Call it outside a test process (nightly_scope.run): inside one it reads fixtures."""
    try:
        get = setting or _ml()._store_settings().setting
        cfg = {"machine_load_per_core": get("ticket_lane.machine_load_per_core"),
               "load_per_run": get("ticket_lane.load_per_run")}
    except Exception as e:  # noqa: BLE001 - a store that cannot be read is said; the sweep runs on its own bound
        return None, "the control store could not be read: %s: %s" % (type(e).__name__, e)
    return json.dumps(cfg), None


def _env_cfg():
    """-> the line handed down in ENV. Raises ValueError with the cause when it is absent or not an object."""
    text = os.environ.get(ENV, "").strip()
    if not text:
        raise ValueError("no line was handed down in %s (nightly_scope.run sets it)" % ENV)
    cfg = json.loads(text)
    if not isinstance(cfg, dict):
        raise ValueError("%s holds %r, not an object" % (ENV, text))
    return cfg


def room(reading, cfg):
    """-> (room, why). room True: the larger of the 1 and 5 minute loads plus load_per_run is under the line; False: at
    or over it; None: the reading, the line or load_per_run could not be read (why says which). Pure."""
    ML = _ml()
    if "could_not_look" in reading:
        return None, reading["could_not_look"]
    line, per, why = ML.line_of(reading.get("cores"), cfg)
    if line is None:
        return None, why
    run = cfg.get("load_per_run")
    if isinstance(run, bool) or not isinstance(run, (int, float)) or not math.isfinite(run) or run < 0:
        return None, "ticket_lane.load_per_run is %r, not a finite number at or over 0" % (run,)
    load = max(reading["load1"], reading["load5"])
    free = load + float(run) < line
    return free, "machine load %s plus one launch's room of %g is %s the line of %g (%g per core)" % (
        ML.per_cpu_text(load, reading["cores"]), float(run), "under" if free else "at or over", line, per)


def _ml():
    if os.path.join(os.path.dirname(HERE), "rimflow") not in sys.path:
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
    import machine_line as ML
    return ML


class Yield:
    """One sweep's yield to the machine line. read: a stand-in for machine_line.read_local; cfg: the line (default: the
    one handed down in ENV); clock: a stand-in for time.monotonic. Thread-safe."""

    def __init__(self, read=None, cfg=None, clock=time.monotonic, out=None, poll_s=POLL_S):
        self._read, self._cfg, self.clock, self.poll_s = read, cfg, clock, poll_s
        self.out = out
        self._lock = threading.Lock()
        self.live = 0                   # the door checks of this sweep inside enter/leave
        self._at, self._room = None, (None, None)
        self._held_since, self._said_at, self._blind_said, self._hold_said = None, None, False, False
        self.held_s = 0.0               # seconds this sweep ran narrower than its pool because the machine was at its line

    def _say(self, text):
        print("nightly room: " + text, file=self.out or sys.stderr, flush=True)

    def reading(self):
        """-> (True|False|None, why), read again at most every READ_S. A reader that breaks could not look."""
        now = self.clock()
        if self._at is not None and now - self._at < READ_S:
            return self._room
        try:
            ML = _ml()
            cfg = self._cfg if self._cfg is not None else _env_cfg()
            got = room((self._read or ML.read_local)(), cfg)
        except Exception as e:  # noqa: BLE001 - a reader that broke could not look; the sweep goes on on its own bound
            got = None, "%s: %s" % (type(e).__name__, e)
        self._at, self._room = now, got
        return got

    def _free(self, own_live):
        """-> True when one more check may start beside own_live of this sweep's own."""
        if own_live <= 0:
            return True                 # the floor: the sweep always keeps one check running, so it moves
        free, why = self.reading()
        if free is None:
            if not self._blind_said:
                self._blind_said = True
                self._say("the machine's line did not look (%s); the sweep runs on its own bound" % why)
            self._release()
            return True
        if free:
            self._release()
            return True
        now = self.clock()
        if self._held_since is None:
            self._held_since = now
        if self._said_at is None or now - self._said_at >= SAY_S:
            self._said_at, self._hold_said = now, True
            self._say("holds at %d running: %s" % (own_live, why))
        return False

    def _release(self):
        """A reading with room ends a hold; its end is said only when its start was (at most two lines a SAY_S)."""
        if self._held_since is not None:
            held = self.clock() - self._held_since
            self.held_s += held
            self._held_since = None
            if self._hold_said:
                self._hold_said = False
                self._say("starts more again after %d s held" % held)

    def may_start(self, own_live):
        """The mod-test pool's question: may one more test start beside own_live running ones?"""
        with self._lock:
            return self._free(own_live)

    def enter(self, deadline=None):
        """A door-check thread's turn: returns True once it may start (it then counts as live until leave()), False when
        the deadline (time.monotonic()) comes first."""
        while True:
            with self._lock:
                if deadline is not None and self.clock() >= deadline:
                    return False
                if self._free(self.live):
                    if deadline is not None and self.clock() >= deadline:
                        return False
                    self.live += 1
                    return True
            delay = self.poll_s
            if deadline is not None:
                remaining = deadline - self.clock()
                if remaining <= 0:
                    return False
                delay = min(delay, remaining)
            time.sleep(delay)

    def leave(self):
        with self._lock:
            self.live = max(0, self.live - 1)


_SHARED = []


def shared():
    """-> the one Yield of this process (the nightly runner's door phase and mod phase share it)."""
    if not _SHARED:
        _SHARED.append(Yield())
    return _SHARED[0]
