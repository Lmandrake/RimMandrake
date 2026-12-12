#!/usr/bin/env python3
"""Selftest for clockgate.py. Offline: a scripted FakeClockSession stands in
for the bridge. Run: python3 selftest_clockgate.py  (prints N/N passed)."""
# selftest temp containment (wave 7, DIRTY_CODE_REVIEW_STANDING_LOOP_1): every mkdtemp/mkstemp below,
# and every child process via TMPDIR, lands in one private dir removed at exit — this
# test used to leave its temp dirs behind in the seat TMPDIR on every run.
import atexit as _st_atexit, os as _st_os, shutil as _st_shutil, tempfile as _st_tempfile  # noqa: E401
_st_tempfile.tempdir = _st_os.environ["TMPDIR"] = _st_tempfile.mkdtemp(prefix="st_selftest_clockgate_")
_st_atexit.register(_st_shutil.rmtree, _st_tempfile.tempdir, True)
import json
import os
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import clockgate as cg  # noqa: E402

RESULTS = []


def ok(cond, label):
    print("%-4s %s" % ("ok" if cond else "FAIL", label))
    RESULTS.append((bool(cond), label))


def raises(exc, fn):
    try:
        fn()
    except exc:
        return True
    except Exception:
        return False
    return False


class FakeClockSession:
    """Scripted bridge. mode: 'normal' | 'truncate' | 'overshoot' | 'stall'
    | 'jump_back'. `running_drift` ticks are added on every time_clock read
    while not paused (simulates a game that is really running)."""

    def __init__(self, tick=1000, mode="normal", paused=True,
                 running_drift=0):
        self.tick, self.mode, self.paused = tick, mode, paused
        self.running_drift = running_drift
        self.calls = []

    def call(self, tool, **p):
        self.calls.append((tool, p))
        if tool == "jawa/time_clock":
            if not self.paused:
                self.tick += self.running_drift
            return {"success": True, "ticksGame": self.tick,
                    "paused": self.paused,
                    "curTimeSpeed": "Normal"}  # real bridge: paused flag, speed stays Normal
        if tool == "rimworld/step_game_ticks":
            n = p["ticks"]
            if self.mode == "truncate":
                n = max(1, n // 2)
            elif self.mode == "overshoot":
                n = n + 7
            elif self.mode == "stall":
                n = 0
            elif self.mode == "jump_back":
                self.tick = 50
                return {"success": True}
            self.tick += n
            return {"success": True}
        if tool == "rimworld/pause_game":
            self.paused = bool(p.get("pause"))
            return {"success": True}
        return {"success": False}

    def steps(self):
        return [c for c in self.calls if c[0] == "rimworld/step_game_ticks"]


def test_between_call_ticks_charged():
    s = FakeClockSession(1000)
    g = cg.ClockGate(10000)
    ok(g.observe(1000) == 0, "first observation sets base, charges nothing")
    s.tick = 1250  # time passed while nobody was looking
    ok(g.observe(1250) == 250 and g.component_spent == 250,
       "ticks between calls are charged")
    # sanity probe: a gate that ignored between-call drift would read 0
    ok(g.observe(1250) == 0, "probe: re-observing the same tick charges 0")


def test_step_charges_measured_and_records_overshoot():
    s = FakeClockSession(0, mode="overshoot")
    g = cg.ClockGate(10000)
    with g.frame("component", 5000):
        adv = cg.step(s, g, 100, chunk=50)
    ch = [e for e in g.entries if e["reason"] == "step"]
    ok(g.component_spent == adv == s.tick, "step charges measured delta "
       "(%d), not requested 100" % adv)
    ok(adv > 100 and all(e.get("overshoot") == 7 for e in ch),
       "overshoot recorded on every charge")
    s2 = FakeClockSession(0)
    g2 = cg.ClockGate(10000)
    cg.step(s2, g2, 100, chunk=50)
    ok(all("overshoot" not in e for e in g2.entries),
       "probe: exact stepping records no overshoot")


def test_truncation_is_looped():
    s = FakeClockSession(0, mode="truncate")
    g = cg.ClockGate(10000)
    adv = cg.step(s, g, 200, chunk=100)
    ok(adv >= 200 and len(s.steps()) > 2,
       "truncated steps are re-issued until the real clock moved n")


def test_negative_delta_new_epoch():
    g = cg.ClockGate(10000)
    g.observe(5000)
    g.observe(5100)
    before = g.component_spent
    d = g.observe(40)
    ok(d == 0 and g.epoch == 1 and g.component_spent == before,
       "negative delta => epoch+1, zero charge, nothing negative")
    ok(any(e["kind"] == "epoch" and e["tick_to"] == 40 for e in g.entries),
       "epoch change recorded in ledger")
    g.observe(9000, epoch_change=True)
    ok(g.epoch == 2 and g.component_spent == before,
       "flagged forward jump also starts an epoch, charges nothing")
    ok(g.observe(9060) == 60 and g.component_spent == before + 60,
       "charging resumes from the new base")
    s = FakeClockSession(1000, mode="jump_back")
    g2 = cg.ClockGate(10000)
    ok(raises(cg.ClockLost, lambda: cg.step(s, g2, 100)),
       "a save/load mid-step aborts the step instead of freeing time")


def test_overhead_counts_against_session_cap():
    g = cg.ClockGate(1000)
    g.observe(0)
    with g.frame("component", 900):
        with g.overhead():
            g.observe(700, reason="helper")
        ok(g.overhead_spent == 700 and g.component_spent == 0,
           "overhead tick lands in the overhead ledger only")
        ok(g.remaining() == 300, "remaining() = min(frame 900, session 300)")
        g.observe(1100, reason="work")
        ok(raises(cg.BudgetExceeded, g.check),
           "overhead + component beyond the hard session cap raises")
    g2 = cg.ClockGate(1000)
    g2.observe(0)
    g2.observe(700)
    ok(not raises(cg.BudgetExceeded, g2.check),
       "probe: 700 of 1000 with no overhead does not raise")
    g3 = cg.ClockGate(10000)
    g3.observe(0)
    with g3.frame("chain", 100):
        g3.observe(150)
        try:
            g3.check()
            e = None
        except cg.BudgetExceeded as ex:
            e = ex
    ok(e is not None and e.scope == "chain" and e.spent == 150
       and e.cap == 100, "BudgetExceeded carries scope, spent, cap")


def test_refuses_before_spending():
    s = FakeClockSession(0)
    g = cg.ClockGate(10000)
    with g.frame("component", 300):
        r = raises(cg.BudgetExceeded, lambda: cg.step(s, g, 301, chunk=100))
        ok(r and not s.steps(),
           "over-cap request refused with ZERO step calls made")
        cg.step(s, g, 300, chunk=100)
        ok(s.tick == 300 and g.remaining() == 0,
           "probe: a request exactly at remaining() runs")
    # chunk is capped by remaining()
    s = FakeClockSession(0)
    g = cg.ClockGate(10000)
    with g.frame("component", 250):
        cg.step(s, g, 250, chunk=1000)
    ok(max(c[1]["ticks"] for c in s.steps()) <= 250,
       "chunk never exceeds remaining()")


def test_stall():
    s = FakeClockSession(0, mode="stall")
    g = cg.ClockGate(10000)
    ok(raises(cg.ClockStall, lambda: cg.step(s, g, 100)),
       "ClockStall raised on zero movement")
    ok(len(s.steps()) == 3, "after exactly K=3 attempts (got %d)"
       % len(s.steps()))


def test_lease():
    g = cg.ClockGate(100)
    ok(raises(cg.UnleasedTickMove, g.assert_leased),
       "unleased tick move refused")
    with g.lease("x"):
        ok(not raises(cg.UnleasedTickMove, g.assert_leased),
           "leased tick move allowed")
    ok(raises(cg.UnleasedTickMove, g.assert_leased),
       "lease ends with its context")
    seen = []
    cg.step(FakeClockSession(0), g, 10,
            on_chunk=lambda now: seen.append(g._lease_depth))
    ok(seen and seen[0] > 0, "step() holds a lease while it moves ticks")


def test_on_chunk_hook_and_abort():
    s = FakeClockSession(0)
    g = cg.ClockGate(10000)
    nows = []
    cg.step(s, g, 300, chunk=100, on_chunk=nows.append)
    ok(nows == [100, 200, 300], "on_chunk called after each chunk")

    class Stop(Exception):
        pass

    def boom(now):
        raise Stop()
    s = FakeClockSession(0)
    g = cg.ClockGate(10000)
    ok(raises(Stop, lambda: cg.step(s, g, 300, chunk=100, on_chunk=boom))
       and len(s.steps()) == 1, "hook may raise to abort the step")


def test_verify_pause():
    frozen = FakeClockSession(500, paused=True)
    ok(cg.verify_pause(frozen, sleep=lambda s: None),
       "frozen ticks + paused flag => verified")
    moving = FakeClockSession(500, paused=True, running_drift=3)
    # flag says paused but ticks creep: simulate by drifting while 'paused'
    orig = moving.call

    def creeping(tool, **p):
        r = orig(tool, **p)
        if tool == "jawa/time_clock":
            moving.tick += 3
        return r
    moving.call = creeping
    ok(not cg.verify_pause(moving, sleep=lambda s: None),
       "ticks moving between samples => NOT paused despite the flag")
    flag_off = FakeClockSession(500, paused=False)
    ok(not cg.verify_pause(flag_off, sleep=lambda s: None),
       "paused flag false => not verified")
    # equal first two reads, third differs -> two equal reads are not proof
    seq = iter([500, 500, 509])
    s = FakeClockSession(500, paused=True)

    def scripted(tool, **p):
        if tool == "jawa/time_clock":
            return {"ticksGame": next(seq), "paused": True,
                    "curTimeSpeed": "Paused"}
        return {}
    s.call = scripted
    ok(not cg.verify_pause(s, samples=3, sleep=lambda x: None),
       "two equal reads then a move is caught by the third sample")
    # ensure_paused retries via pause_game
    s = FakeClockSession(500, paused=False)
    ok(cg.ensure_paused(s, sleep=lambda x: None)
       and any(c[0] == "rimworld/pause_game" and c[1] == {"pause": True}
               for c in s.calls), "ensure_paused issues pause_game(pause=True)")
    s = FakeClockSession(500, paused=False)
    s.call = lambda tool, **p: {"ticksGame": 1, "paused": False}
    ok(raises(cg.PauseUnverified,
              lambda: cg.ensure_paused(s, tries=2, sleep=lambda x: None)),
       "ensure_paused raises PauseUnverified when pause never takes")
    # HARNESS_REPAIR_CAUSE_E0B6DA41: a dead game's PauseUnverified names the bridge timeout behind it
    dead = FakeClockSession(500, paused=True)

    def timing_out(tool, **p):
        raise RuntimeError("RimBridgeError: timed out after 30.0s waiting for the bridge; RimWorld may be in a long "
                           "event or the call may be frame-bound")
    dead.call = timing_out
    try:
        cg.ensure_paused(dead, tries=2, sleep=lambda x: None)
        msg = None
    except cg.PauseUnverified as e:
        msg = str(e)
    ok(msg is not None and "timed out after 30.0s waiting for the bridge" in msg,
       "PauseUnverified on a game that stopped answering names the bridge timeout (got %r)" % (msg,))
    try:
        cg.ensure_paused(s, tries=2, sleep=lambda x: None)
        msg = None
    except cg.PauseUnverified as e:
        msg = str(e)
    ok(msg is not None and "paused flag is False" in msg and "timed out" not in msg,
       "PauseUnverified on a live game that will not pause says so, no timeout text (got %r)" % (msg,))


def test_supervisor():
    main = threading.current_thread()
    got = {}

    def expire():
        got["thread"] = threading.current_thread()
    killed = []
    with cg.Supervisor(0.05, expire, kill_worker=lambda: killed.append(1)) \
            as sv:
        sv.done.wait(2)
    ok(sv.expired and got.get("thread") is not main
       and got["thread"] is not None and killed == [1],
       "supervisor fires on_expire (and kill_worker) from another thread")
    ok(sv.reason and "expired" in sv.reason, "expiry reason recorded")

    fired = []
    with cg.Supervisor(0.3, lambda: fired.append(1)) as sv2:
        pass  # stopped immediately
    time.sleep(0.45)
    ok(not fired and not sv2.expired, "a stopped supervisor never fires")

    def bad():
        raise RuntimeError("x")
    with cg.Supervisor(0.02, bad, kill_worker=lambda: killed.append(2)) as sv3:
        sv3.done.wait(2)
    ok(sv3.expired and isinstance(sv3.error, RuntimeError) and killed == [1, 2],
       "a failing pause is recorded and the worker is still terminated")


def test_advance_boundary():
    class Session:
        def __init__(self):
            self.calls = []

        def call(self, tool, **params):
            self.calls.append((tool, params))
            if params.get("action") == "status":
                if len(self.calls) == 1:
                    raise TimeoutError("busy frame")
                return {"success": True, "ticksGame": 0}
            return {"success": True, "state": "done", "executed": params["ticks"]}

    session = Session()
    ok(not cg.has_safe_advance(session) and cg.has_safe_advance(session),
       "a transient status failure is probed again")
    session = Session()
    cg.advance_chunk(session, 80, pause_first=False)
    ok(session.calls == [("rimworld/step_game_ticks", {"ticks": 80, "pauseFirst": False})],
       "an unpaused step goes straight to the legacy tool")


def test_ledger_roundtrip():
    s = FakeClockSession(0, mode="overshoot")
    g = cg.ClockGate(10000)
    with g.frame("suite", 9000):
        with g.frame("component", 500):
            cg.step(s, g, 100, chunk=50)
            with g.overhead():
                g.observe(s.tick + 40, reason="helper")
            g.observe(5, reason="reload")
            d = g.as_dict()
    back = json.loads(json.dumps(d))
    ok(back == d, "as_dict round-trips through json unchanged")
    kinds = {e["kind"] for e in d["entries"]}
    ok(kinds == {"charge", "epoch"} and d["epoch"] == 1
       and d["overhead_spent"] == 40
       and all("reason" in e and "tick_from" in e and "tick_to" in e
               for e in d["entries"]),
       "ledger lists charges+epochs with reason, epoch, tick range")
    ok(any(e["scope"] == ["suite", "component"] for e in d["entries"]
           if e["kind"] == "charge" and e["ledger"] == "component"),
       "component charges name every open frame")


def test_safe_advance_chunks():
    """WATCH_WAIT_WIRE_SMALL_STEPS: game time goes through jawa/safe_advance when the companion has it."""
    class S(object):
        def __init__(self, tools, state="done", status=None):
            self.tools, self.state, self.status, self.calls, self.tick = tools, state, status, [], 100

        def call(self, tool, **p):
            self.calls.append((tool, p))
            if tool == "jawa/time_clock":
                return {"ticksGame": self.tick}
            if tool == "jawa/safe_advance" and p.get("action") == "status":
                return self.status or {"success": True}
            if tool == "jawa/safe_advance":
                ex = p["ticks"] if self.state == "done" else 7
                self.tick += ex
                return {"success": self.state == "done", "state": self.state, "requested": p["ticks"], "executed": ex,
                        "stopBy": {"kind": "death", "detail": "Hernan died"} if self.state == "stopped" else None}
            if tool == "rimworld/step_game_ticks":
                self.tick += p["ticks"]
                return {"success": True}
            raise RuntimeError(tool)

    s = S({"jawa/safe_advance", "jawa/time_clock"})
    g = cg.ClockGate(100000)
    adv = cg.step(s, g, 1500, chunk=600)
    ok(adv == 1500 and [c[1]["ticks"] for c in s.calls if c[0] == "jawa/safe_advance"] == [600, 600, 300],
       "step() moves time in safe_advance chunks when the tool is listed")
    ok(not any(c[0] == "rimworld/step_game_ticks" for c in s.calls), "no step_game_ticks call on the governed path")
    s = S({"jawa/safe_advance", "jawa/time_clock"}, state="stopped")
    import tempfile
    _gl = os.path.join(tempfile.mkdtemp(), "governor_stops.jsonl")
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = _gl
    try:
        cg.step(s, cg.ClockGate(100000), 1500, chunk=600)
        ok(False, "a stopped safe_advance raises GovernorStop")
    except cg.GovernorStop as e:
        ok(e.is_surprise_abort and e.kind == "surprise" and "Hernan died" in str(e) and e.summary()["stopBy"]["kind"] == "death",
           "a stopped safe_advance raises GovernorStop (a surprise abort, never a FAIL)")
    _rows = [json.loads(x) for x in open(_gl, encoding="utf-8")] if os.path.exists(_gl) else []
    ok(len(_rows) == 1 and (_rows[0].get("stopBy") or {}).get("kind") == "death" and "Hernan died" in _rows[0]["message"],
       "every GovernorStop leaves a governor_stops.jsonl row naming its trigger (even if nobody catches it)")
    _g = cg.GovernorStop({"success": False, "refused": True, "error": "REFUSED in the CAMPAIGN profile: expired",
                          "state": {"tick": 1}})
    ok("CAMPAIGN profile" in str(_g) and not str(_g).endswith("True"),
       "a profile-gate refusal (refused: true) names the companion's reason, never a bare 'True'")
    # TESTENV_WILD_DOWNED_REPAIR_STOPS_CLOCK: advance_chunk resumes past a wild animal's downed stop, never past a colonist's
    class W(S):
        def __init__(self, sev):
            S.__init__(self, {"jawa/safe_advance", "jawa/time_clock"})
            self.sev, self.n = sev, 0

        def call(self, tool, **p):
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                if self.n == 1:
                    self.calls.append((tool, p))
                    self.tick += 700
                    return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": 700,
                            "stopBy": {"kind": "downed", "severity": self.sev, "detail": "dalgo mare downed"},
                            "triggers": [{"kind": "downed", "severity": self.sev}]}
            return S.call(self, tool, **p)
    w = W("threat")
    got = cg.advance_chunk(w, 2000)
    ok(got == 2000 and [c[1]["ticks"] for c in w.calls if c[0] == "jawa/safe_advance"] == [2000, 1300]
       and cg.BENIGN_STOPS and cg.BENIGN_STOPS[-1]["executedBeforeStop"] == 700,
       "advance_chunk resumes past a downed WILD animal and reports the full executed ticks, leaving a note")
    try:
        cg.advance_chunk(W("damage"), 2000)
        ok(False, "a downed colonist (damage) still stops the clock")
    except cg.GovernorStop:
        ok(True, "a downed colonist (damage) still stops the clock")
    # R4 live: the downed wild animal arrives after a run of 'hurt' info triggers (a predator fight); still benign
    fight = {"state": "stopped", "stopBy": {"kind": "downed", "severity": "threat"},
             "triggers": [{"kind": "hurt", "severity": "info", "critical": False, "declared": False},
                          {"kind": "downed", "severity": "threat", "critical": False, "declared": False}]}
    ok(cg.is_benign_stop(fight), "a wild fight (hurt info triggers, then downed) is a benign stop")
    crit = dict(fight, triggers=[{"kind": "hurt", "severity": "info", "critical": True}] + fight["triggers"][1:])
    ok(not cg.is_benign_stop(crit), "a critical actor's hurt trigger keeps the stop real")
    died = dict(fight, triggers=fight["triggers"] + [{"kind": "died", "severity": "info"}])
    ok(not cg.is_benign_stop(died), "any other trigger kind keeps the stop real")
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    s = S({"jawa/time_clock", "rimworld/step_game_ticks"})
    cg.step(s, cg.ClockGate(100000), 600, chunk=600)
    ok([c[0] for c in s.calls].count("rimworld/step_game_ticks") == 1, "no safe_advance tool -> legacy step_game_ticks")
    s = S(set())                                    # no tool census: a bare {"success": true} status is not proof
    cg.step(s, cg.ClockGate(100000), 600, chunk=600)
    ok(any(c[0] == "rimworld/step_game_ticks" for c in s.calls), "a bare success status does not count as the tool")
    s = S(set(), status={"success": True, "advance": None, "ticksGame": 100})
    cg.step(s, cg.ClockGate(100000), 600, chunk=600)
    ok(any(c[0] == "jawa/safe_advance" and c[1].get("ticks") == 600 for c in s.calls), "the real status shape enables it")
    s = S(set(), status={"success": True, "ticksGame": 100})   # the WIRE shape before any advance: null `advance` dropped
    cg.step(s, cg.ClockGate(100000), 600, chunk=600)
    ok(any(c[0] == "jawa/safe_advance" and c[1].get("ticks") == 600 for c in s.calls),
       "a status with no `advance` key (first call of a game session; the bridge drops nulls) still enables it")


def test_expected_disturbance():
    """TESTENV_SWEPT_BRUISE_HARDEN_OWN_HAZARD: inside expected_disturbance a stop the row declared (a Bruise on its own staged
    swept pawn) resumes and is noted; outside it, or for any other harm, the same stop still raises GovernorStop."""
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import testenv_guards as TG
    bruise = {"kind": "hurt", "severity": "damage", "subjectId": 460415, "subject": "Fitz", "critical": False,
              "declared": False, "detail": "health 1 -> 0.95; newest hediff Bruise/Torso age 30"}
    gone = {"kind": "departed", "severity": "info", "subjectId": 460381, "detail": "left the spawned set"}

    class S(object):
        def __init__(self, stop_by, triggers):
            self.calls, self.n, self.stop_by, self.triggers = [], 0, stop_by, triggers

        def call(self, tool, **p):
            self.calls.append((tool, p))
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                if self.n == 1:
                    return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": 120,
                            "stopBy": self.stop_by, "triggers": self.triggers}
                return {"success": True, "state": "done", "requested": p["ticks"], "executed": p["ticks"]}
            if tool == "jawa/safe_advance":
                return {"success": True, "ticksGame": 1}
            return {"success": True}

    staged = ["Human460415", "Human460381"]
    pred = TG.expected_hurt(staged, "Bruise")
    n0 = len(cg.BENIGN_STOPS)
    with cg.expected_disturbance("swept bruise", pred):
        got = cg.advance_chunk(S(bruise, [gone, bruise]), 250)
    ok(got == 250 and len(cg.BENIGN_STOPS) == n0 + 1 and cg.BENIGN_STOPS[-1]["why"] == "expected: swept bruise"
       and cg.BENIGN_STOPS[-1]["subjectId"] == 460415,
       "a declared bruise on a staged swept pawn resumes the chunk (full ticks) and is noted with its subject")
    ok(not cg.EXPECTED, "the expectation is withdrawn when the block ends")
    try:
        cg.advance_chunk(S(bruise, [gone, bruise]), 250)
        ok(False, "can-fail: the same bruise OUTSIDE the declared block still stops the clock")
    except cg.GovernorStop:
        ok(True, "can-fail: the same bruise OUTSIDE the declared block still stops the clock")
    other = dict(bruise, subjectId=999, subject="Hernan")
    burn = dict(bruise, detail="health 1 -> 0.8; newest hediff Burn/Torso age 3")
    died = {"kind": "death", "severity": "damage", "subjectId": 460381, "detail": "died: Drowned"}
    for label, sb, trig in (("another colonist's bruise", other, [other]), ("a different hediff on the staged pawn", burn, [burn]),
                            ("a death riding along with the bruise", bruise, [bruise, died])):
        with cg.expected_disturbance("swept bruise", pred):
            try:
                cg.advance_chunk(S(sb, trig), 250)
                ok(False, "can-fail: %s still stops the clock" % label)
            except cg.GovernorStop:
                ok(True, "can-fail: %s still stops the clock" % label)
    # TESTENV_SWEPT_BRUISE_REPAIR_SLIPS_ITS_PASS (L1 2026-10-15 "stopped after 10 of 10"): a declared stop on the chunk's
    # LAST tick -- after a first resume (240 + 10) or on a single call (250 of 250) -- completes the chunk, never raises
    class L(object):
        def __init__(self, first):
            self.n, self.first = 0, first

        def call(self, tool, **p):
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                ex = self.first if self.n == 1 else p["ticks"]
                return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": ex,
                        "stopBy": bruise, "triggers": [bruise]}
            return {"success": True, "ticksGame": 1}
    for first, label in ((240, "a second declared bruise on the resumed chunk's last tick"), (250, "a declared bruise on the last tick of one call")):
        n0 = len(cg.BENIGN_STOPS)
        with cg.expected_disturbance("swept bruise", pred):
            try:
                got = cg.advance_chunk(L(first), 250)
            except cg.GovernorStop as e:
                got = "GovernorStop %s" % e
        ok(got == 250 and len(cg.BENIGN_STOPS) == n0 + (2 if first < 250 else 1), "%s completes the chunk: %s" % (label, got))
    try:
        cg.advance_chunk(L(250), 250)
        ok(False, "can-fail: an undeclared stop on the last tick still stops the clock")
    except cg.GovernorStop:
        ok(True, "can-fail: an undeclared stop on the last tick still stops the clock")
    with cg.expected_disturbance("broken", lambda t: 1 / 0):
        ok(cg.expected_stop_label({"state": "stopped", "stopBy": bruise, "triggers": [bruise]}) is None,
           "a predicate that raises never resumes a stop")


def test_expected_disturbance_repair():
    """RIMMANDRAKE_SHIELD_PYRE_WALK_FROM_FULL_LIST_EVENTS: an expectation may carry a repair (the Pyrelands walk vanishes a
    foreign hostile that arrived from his full list, 2026-11-21 'arrived: Human VRESaurids_TownGuard_Saurid'). The repair runs
    on the stop BEFORE the resume and its evidence is noted; a repair that fails or raises leaves the stop standing."""
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    saurid = {"kind": "hostile_arrival", "severity": "threat", "subjectId": 77001, "subject": "Saurid", "critical": False,
              "declared": False, "detail": "arrived: Human VRESaurids_TownGuard_Saurid (humanlike)"}

    class S(object):
        def __init__(self):
            self.calls, self.n = [], 0

        def call(self, tool, **p):
            self.calls.append((tool, p))
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                if self.n == 1:
                    return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": 300,
                            "stopBy": saurid, "triggers": [saurid]}
                return {"success": True, "state": "done", "requested": p["ticks"], "executed": p["ticks"]}
            return {"success": True, "ticksGame": 1}

    pred = lambda t: t.get("kind") == "hostile_arrival" and t.get("subjectId") == 77001   # noqa: E731
    seen = []

    def fix(session, r):
        seen.append(((r.get("stopBy") or {}).get("subjectId"), session.n))
        return {"ok": True, "removed": [77001]}
    n0 = len(cg.BENIGN_STOPS)
    s = S()
    with cg.expected_disturbance("walk: foreign arrival", pred, repair=fix):
        got = cg.advance_chunk(s, 1000)
    ok(got == 1000 and seen == [(77001, 1)] and len(cg.BENIGN_STOPS) == n0 + 1
       and cg.BENIGN_STOPS[-1].get("repair") == {"ok": True, "removed": [77001]},
       "a repairing expectation runs its repair once, before the resume, and notes its evidence: %r %r" % (got, seen))
    for label, bad in (("a repair that reports failure", lambda session, r: {"ok": False, "why": "still there"}),
                       ("a repair that raises", lambda session, r: 1 / 0)):
        s = S()
        with cg.expected_disturbance("walk: foreign arrival", pred, repair=bad):
            try:
                cg.advance_chunk(s, 1000)
                ok(False, "can-fail: %s leaves the stop standing" % label)
            except cg.GovernorStop as e:
                ok(s.n == 1 and "repair" in str(e.result.get("abortWhy") or ""),
                   "can-fail: %s leaves the stop standing, named: %r" % (label, e.result.get("abortWhy")))
    s = S()
    with cg.expected_disturbance("walk: foreign arrival", pred):
        ok(cg.advance_chunk(s, 1000) == 1000, "an expectation without a repair still resumes as before")


def test_fixture_arrival_resumes():
    """MODCHECK_SITE_FIX_RAIDS_KILL_THE_RUN (FlowWorks run 2026-10-24T19:13Z): the row's OWN spawned Pirate fixture
    (spawn_pawn id Human16744) latched 'hostile_arrival' on the next safe_advance and killed the row; a declared fixture's
    arrival resumes, while a real raider, a hurt colonist or a death still stops the clock."""
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    pirate = {"seq": 2, "kind": "hostile_arrival", "severity": "threat", "subjectId": 16744, "subject": "Worm",
              "critical": False, "declared": False, "detail": "arrived: Human Pirate (humanlike)"}
    gone = {"kind": "departed", "severity": "info", "subjectId": 16726, "critical": False, "declared": False}

    class S(object):
        def __init__(self, stop_by, triggers):
            self.n, self.stop_by, self.triggers = 0, stop_by, triggers

        def call(self, tool, **p):
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                if self.n == 1:
                    return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": 60,
                            "stopBy": self.stop_by, "triggers": self.triggers}
                return {"success": True, "state": "done", "requested": p["ticks"], "executed": p["ticks"]}
            return {"success": True, "ticksGame": 1}

    ok(cg._thing_number("Human16744") == 16744 and cg._thing_number(16744) == 16744 and cg._thing_number("x") is None,
       "a spawn_pawn id and a companion subjectId name the same pawn")
    try:
        cg.advance_chunk(S(pirate, [pirate, gone]), 180)
        ok(False, "can-fail: an undeclared hostile arrival (a real raid) stops the clock")
    except cg.GovernorStop:
        ok(True, "can-fail: an undeclared hostile arrival (a real raid) stops the clock")
    cg.declare_fixture("Human16744")
    try:
        try:
            got = cg.advance_chunk(S(pirate, [pirate, gone]), 180)
        except cg.GovernorStop as e:
            got = "GovernorStop %s" % e
        ok(got == 180 and cg.BENIGN_STOPS[-1]["why"] == "fixture arrival",
           "the test's own spawned pirate arriving resumes the chunk: %s" % (got,))
        raider = dict(pirate, subjectId=99001, subject="Raider")
        hurt = {"kind": "hurt", "severity": "damage", "subjectId": 432, "critical": False, "declared": False}
        died = {"kind": "death", "severity": "damage", "subjectId": 432, "critical": False, "declared": False}
        for label, sb, trig in (("a raider arriving with the fixture", pirate, [pirate, raider]),
                                ("a raider alone", raider, [raider]),
                                ("a colonist hurt as the fixture arrives", pirate, [pirate, hurt]),
                                ("a death riding along", pirate, [pirate, died])):
            try:
                cg.advance_chunk(S(sb, trig), 180)
                ok(False, "can-fail: %s still stops the clock" % label)
            except cg.GovernorStop:
                ok(True, "can-fail: %s still stops the clock" % label)
    finally:
        cg.withdraw_fixture("Human16744")
    ok(not cg.FIXTURE_IDS, "a withdrawn fixture leaves no declaration behind")


def test_fixture_arrival_resumes_past_unasked_kinds():
    """RIMMANDRAKE_RESUME_FIXTURE_ARRIVAL_PAST_UNASKED_BITE (Pyrelands visit 7, 2026-11-23, ArchSmall):
    the venom rows advance with stop_on BITE_STOP_ON, which leaves 'hurt' out on purpose, and declare their biter a
    fixture. The biter arrived and bit in ONE 60-tick sub-step, so the stop was the declared arrival with a 'hurt'
    (severity damage) riding along, and the row read UNMEASURED. A trigger whose kind the caller did not ask to stop on
    rides along; with the default stop_on, and for any asked kind (death), the stop still stands."""
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    biter = {"seq": 100, "kind": "hostile_arrival", "severity": "threat", "subjectId": 78913, "subject": "flamefang",
             "critical": False, "declared": False, "detail": "arrived: RM_Flamefang RM_Flamefang (animal)"}
    hurt = {"seq": 99, "kind": "hurt", "severity": "damage", "subjectId": 78911, "subject": "Badluck",
            "critical": False, "declared": False, "detail": "health 1 -> 0.65"}
    died = {"kind": "death", "severity": "damage", "subjectId": 78911, "critical": False, "declared": False}
    crit = dict(hurt, critical=True)
    asked = "death,colonist_hostile,hostile_arrival,threat_structure,modal_stuck,colony_loss,starving,mental," \
            "clock_discontinuity,specimen_lost,coverage,cancel"

    class S(object):
        def __init__(self, triggers):
            self.n, self.triggers = 0, triggers

        def call(self, tool, **p):
            if tool == "jawa/safe_advance" and not p.get("action"):
                self.n += 1
                if self.n == 1:
                    return {"success": False, "state": "stopped", "requested": p["ticks"], "executed": 60,
                            "stopBy": biter, "triggers": self.triggers}
                return {"success": True, "state": "done", "requested": p["ticks"], "executed": p["ticks"]}
            return {"success": True, "ticksGame": 1}

    cg.declare_fixture("RM_Flamefang78913")
    try:
        try:
            got = cg.advance_chunk(S([biter, hurt]), 90, stop_on=asked)
        except cg.GovernorStop as e:
            got = "GovernorStop %s" % e
        ok(got == 90, "the declared biter arriving as it bites resumes when the caller never asked to stop on hurt: %s"
           % (str(got)[:160],))
        for label, trig, so in (("the same stop under the default stop_on", [biter, hurt], "default"),
                                ("a death riding along (death asked)", [biter, died], asked),
                                ("a critical hurt riding along", [biter, crit], asked)):
            try:
                cg.advance_chunk(S(trig), 90, stop_on=so)
                ok(False, "can-fail: %s still stops the clock" % label)
            except cg.GovernorStop:
                ok(True, "can-fail: %s still stops the clock" % label)
    finally:
        cg.withdraw_fixture("RM_Flamefang78913")
    ok(not cg.FIXTURE_IDS, "a withdrawn fixture leaves no declaration behind")


def test_benign_stops_in_run_json():
    """BENIGN_STOPS_FIX_NOT_IN_RUN_JSON: a resumed benign stop reaches the run JSON write_sheet writes."""
    import tempfile
    import types
    import runner
    import report
    os.environ["RIMBRIDGE_GOVERNOR_LOG"] = ""
    pirate = {"seq": 2, "kind": "hostile_arrival", "severity": "threat", "subjectId": 16744, "subject": "Worm",
              "critical": False, "declared": False, "detail": "arrived: Human Pirate (humanlike)"}
    gone = {"kind": "departed", "severity": "info", "subjectId": 16726, "critical": False, "declared": False}

    class S:
        def __init__(self):
            self.n = 0
            self.tools = {"jawa/safe_advance"}

        def call(self, tool, **kw):
            if tool == "jawa/safe_advance":
                self.n += 1
                if self.n == 1:
                    return {"success": False, "state": "stopped", "requested": kw["ticks"], "executed": 70, "stopBy": pirate, "triggers": [pirate, gone]}
                return {"success": True, "state": "done", "requested": kw["ticks"], "executed": kw["ticks"]}
            return {"success": True}
    tmp = tempfile.mkdtemp()
    old = (runner.SHEET_DIR, report.render, list(cg.BENIGN_STOPS))
    cg.BENIGN_STOPS[:] = []
    cg.declare_fixture("Human16744")
    try:
        got = cg.advance_chunk(S(), 100)
        ok(got == 100, "benign-stop fixture chunk completes: %s" % (got,))
        runner.SHEET_DIR = tmp
        report.render = lambda mod, summary: "<html></html>"
        path = runner.write_sheet("SelftestMod", {"chains": [], "all_green": True})
        with open(path[:-5] + ".json", encoding="utf-8") as f:
            data = json.load(f)
        bs = data.get("benign_stops") or []
        ok(len(bs) == 1 and bs[0]["why"] == "fixture arrival" and bs[0]["utc"] and bs[0]["subjectId"] == 16744
           and bs[0]["executedBeforeStop"] == 70 and "summary" in data and data["mod"] == "SelftestMod",
           "a benign stop is read back from the written run JSON with time and cause: %s" % (bs,))
    finally:
        cg.withdraw_fixture("Human16744")
        runner.SHEET_DIR, report.render = old[0], old[1]
        cg.BENIGN_STOPS[:] = old[2]


class _WindowBridge(object):
    """The RimBridge SDK as Steve1 showed it (HARNESS_REPAIR_CAUSE_CD195767_2, job J20261212T013227Z-85faf6): a call
    whose tool waits past the SDK's 60000 ms operation window comes back as success:false 'The operation did not finish
    within 60000 ms.', with the bridge's game-state dict in `state`, while the game's advance runs on. The game steps
    `rate` ticks per fake second; `stall_at` freezes the clock there (a wedged game); `stop_at` latches a stop there."""
    WINDOW_MS = 60000

    def __init__(self, rate, stall_at=None, stop_at=None):
        self.tools = {"jawa/safe_advance", "jawa/time_clock"}
        self.rate, self.stall_at, self.stop_at = rate, stall_at, stop_at
        self.now, self.calls, self.run, self.tick0 = 0.0, [], None, 741000

    def _step(self, secs):
        r = self.run
        if r is None or r["state"] != "running":
            self.now += secs
            return
        until = self.now + secs
        while self.now < until:
            elapsed = min(0.1, until - self.now)
            self.now += elapsed
            if self.stall_at is not None and r["executed"] >= self.stall_at:
                continue
            r["executed"] = min(r["requested"], r["executed"] + self.rate * elapsed)
            if self.stop_at is not None and r["executed"] >= self.stop_at:
                r["executed"], r["state"] = self.stop_at, "stopped"
                r["stopBy"] = {"kind": "downed", "severity": "threat", "detail": "a wild boomrat downed"}
                return
            if r["executed"] >= r["requested"]:
                r["state"] = "done"
                return

    def _adv(self):
        r = self.run
        return {"state": r["state"], "requested": r["requested"], "executed": int(r["executed"]), "tickFrom": self.tick0,
                "wallS": round(self.now - r["t0"], 2), "frames": 7, "stepMs": 1234.5,
                "stopBy": r.get("stopBy"), "abortWhy": r.get("abortWhy")}

    def call(self, tool, **p):
        self.calls.append((tool, dict(p)))
        if tool == "jawa/time_clock":
            return {"ticksGame": self.tick0 + (int(self.run["executed"]) if self.run else 0)}
        if tool != "jawa/safe_advance":
            raise RuntimeError(tool)
        if p.get("action") == "status":
            return {"success": True, "advance": self._adv() if self.run else None, "ticksGame": self.tick0}
        if p.get("action") == "cancel":
            if self.run and self.run["state"] == "running":
                self.run["state"], self.run["abortWhy"] = "cancelled", None
            return {"success": True}
        self.run = {"state": "running", "requested": int(p["ticks"]), "executed": 0.0, "t0": self.now}
        wait_ms = int(p.get("timeoutMs") or 0)
        self._step(min(wait_ms, self.WINDOW_MS) / 1000.0)
        if wait_ms > self.WINDOW_MS and self.run["state"] == "running":
            return {"success": False, "message": "The operation did not finish within 60000 ms.",
                    "state": {"programState": "Playing", "hasCurrentGame": True, "paused": True,
                              "tick": self.tick0 + int(self.run["executed"])}}
        return dict(self._adv(), success=self.run["state"] == "done", triggers=[])


def test_safe_advance_outlives_the_bridge_window():
    """HARNESS_REPAIR_CAUSE_CD195767_2: Pyrelands blackrain_wash_vs_clear_patch on Steve1 stepped 489 of a 1500-tick
    chunk in 60 s (8 ticks/s) and read UNMEASURED 'safe_advance {...} after None of None tick(s): The operation did not
    finish within 60000 ms.': advance_chunk asked safe_advance to wait max(60000, ticks*100) ms, past the SDK's 60000 ms
    window, so the bridge cut the call, the harness raised on the cut reply and left the game's advance running."""
    saved_sleep, saved_mono = getattr(cg, "_sleep", None), getattr(cg, "_monotonic", None)
    try:
        for rate, ticks, label in ((12.0, 1500, "a 1500-tick chunk at 12 ticks/s (125 s, inside the 150 s deadline)"),
                                   (100.0, 2000, "a 2000-tick chunk at 100 ticks/s (20 s)")):
            b = _WindowBridge(rate)
            cg._sleep, cg._monotonic = b._step, (lambda b=b: b.now)
            try:
                got = cg.advance_chunk(b, ticks)
            except cg.GovernorStop as e:
                got = "GovernorStop: %s" % e
            starts = [c[1] for c in b.calls if c[0] == "jawa/safe_advance" and not c[1].get("action")]
            ok(got == ticks and len(starts) == 1 and all(int(s["timeoutMs"]) < _WindowBridge.WINDOW_MS for s in starts),
               "%s finishes in one advance whose own wait stays inside the bridge window (got %r, starts %r)"
               % (label, got, [s.get("timeoutMs") for s in starts]))
        # a game that stops moving: the harness cancels at its deadline and names the measured rate
        b = _WindowBridge(8.0, stall_at=489)
        cg._sleep, cg._monotonic = b._step, (lambda: b.now)
        try:
            cg.advance_chunk(b, 1500)
            ok(False, "a stalled advance raises GovernorStop at the harness deadline")
        except cg.GovernorStop as e:
            cancelled = any(c[1].get("action") == "cancel" for c in b.calls)
            ok(cancelled and "489 of 1500" in str(e) and "ticks/s" in str(e) and b.now <= 150 + 5,
               "a stalled advance is cancelled at the 150 s deadline and the stop names executed/requested and the "
               "rate (%s)" % e)
        # a stop found by polling carries no triggers: never resumed on a guess
        b = _WindowBridge(10.0, stop_at=700)
        cg._sleep, cg._monotonic = b._step, (lambda: b.now)
        try:
            cg.advance_chunk(b, 1500)
            ok(False, "a stop found by status polling (triggers unread) is not resumed")
        except cg.GovernorStop as e:
            ok("boomrat" in str(e), "a stop found by status polling (triggers unread) is not resumed (%s)" % e)
        # the cut reply itself (a wedged main thread past the window): poll the game's advance, never read garbage
        r = cg._unwrap({"success": False, "message": "The operation did not finish within 60000 ms.",
                        "state": {"programState": "Playing", "tick": 1}})
        cut = getattr(cg, "window_cut", lambda _r: False)
        ok(cut(r) and not cut({"state": "running"}),
           "the SDK's window-cut reply is recognised as 'the advance may still run', not as a stop")
    finally:
        cg._sleep, cg._monotonic = saved_sleep, saved_mono


def test_resume_keeps_chunk_deadline():
    class BenignThenSlow(_WindowBridge):
        def call(self, tool, **p):
            r = super().call(tool, **p)
            if r.get("state") == "stopped":
                self.stop_at = None
            return r

    b = BenignThenSlow(10.0, stop_at=400)
    saved_sleep, saved_mono = cg._sleep, cg._monotonic
    cg._sleep, cg._monotonic = b._step, lambda: b.now
    try:
        try:
            cg.advance_chunk(b, 1500, timeout_ms=60000)
            ok(False, "a resumed advance still running at the chunk deadline is cancelled")
        except cg.GovernorStop as e:
            starts = [p for tool, p in b.calls if tool == cg.SAFE_ADVANCE and "ticks" in p]
            ok(e.result["state"] == "cancelled" and b.run["state"] == "cancelled"
               and [p["ticks"] for p in starts] == [1500, 1100]
               and starts[1]["timeoutMs"] <= 20000 and abs(b.now - 60) <= 0.5,
               "a benign stop at 40 s leaves 20 s of the original deadline (cancelled at %.1f s)" % b.now)
    finally:
        cg._sleep, cg._monotonic = saved_sleep, saved_mono


def test_poll_rejects_different_advance():
    class ReplacedAdvance(_WindowBridge):
        def call(self, tool, **p):
            r = super().call(tool, **p)
            if p.get("action") == "status":
                r["advance"] = dict(r["advance"], state="done", tickFrom=self.tick0 + 1, executed=1)
            return r

    b = ReplacedAdvance(10.0)
    saved_sleep, saved_mono = cg._sleep, cg._monotonic
    cg._sleep, cg._monotonic = b._step, lambda: b.now
    try:
        try:
            cg.advance_chunk(b, 1500)
            ok(False, "a completed advance with a different tickFrom is rejected")
        except cg.GovernorStop as e:
            ok(e.result["state"] == "lost", "a completed advance with a different tickFrom is rejected")
    finally:
        cg._sleep, cg._monotonic = saved_sleep, saved_mono


# The promises of design/specs/2026-12-11-clockgate-chunk-advance/boundary.md, each bound to the test that holds it.
t_measured_ticks_charged = test_step_charges_measured_and_records_overshoot
t_refuses_before_spending = test_refuses_before_spending
t_governed_chunks = test_safe_advance_chunks
t_chunk_outlives_bridge_window = test_safe_advance_outlives_the_bridge_window
t_benign_stops_resume = test_safe_advance_chunks


def main():
    for t in (test_resume_keeps_chunk_deadline, test_poll_rejects_different_advance,
              test_safe_advance_outlives_the_bridge_window, test_benign_stops_in_run_json, test_fixture_arrival_resumes, test_fixture_arrival_resumes_past_unasked_kinds, test_expected_disturbance, test_expected_disturbance_repair, test_between_call_ticks_charged,
              test_step_charges_measured_and_records_overshoot,
              test_truncation_is_looped,
              test_negative_delta_new_epoch,
              test_overhead_counts_against_session_cap,
              test_refuses_before_spending,
              test_stall, test_lease, test_on_chunk_hook_and_abort,
              test_verify_pause, test_supervisor, test_advance_boundary, test_ledger_roundtrip, test_safe_advance_chunks):
        try:
            t()
        except Exception as e:  # a crashing test is a failed check
            ok(False, "%s crashed: %r" % (t.__name__, e))
    n = sum(1 for r, _ in RESULTS if r)
    print()
    print("%d/%d passed" % (n, len(RESULTS)))
    if n != len(RESULTS):
        for r, label in RESULTS:
            if not r:
                print("  - FAIL:", label)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
