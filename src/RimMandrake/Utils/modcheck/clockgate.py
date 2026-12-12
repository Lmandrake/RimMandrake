#!/usr/bin/env python3
"""ClockGate -- the single owner of "how much game time has been spent".

Design: design/RimMandrake/northstar_helpers_plan.md section 5, as revised by
section 10 items 2 (one clock gate, overhead ledger, epochs), 3 (dedup only,
not built here) and 8 (watchdog is a separate supervisor).

Pure and bridge-agnostic. A "session" is any object with
`call(tool, **params) -> dict`. Stdlib only; no signal.alarm, no fcntl, so it
runs under Windows python.exe as well as WSL python3.

Rules this module enforces
- ONE `last_seen_tick` and an `epoch` counter. `observe(tick)` re-bases and
  charges the delta since the last seen tick, so ticks that passed BETWEEN
  calls are charged. The first observation only sets the base.
- A negative delta, or an observation flagged `epoch_change=True`, starts a
  NEW epoch: new base, nothing charged, epoch + 1, recorded in the ledger.
  Time is never freed silently and never charged negative.
- Two ledgers under ONE hard `session_cap`: `component` (frames stacked as
  suite/chain/component, each with its own cap, every open frame is charged)
  and `overhead` (helper / evidence-refresh ticks, via `with gate.overhead()`).
  Overhead is charged to the session total but to no frame.
- `step()` charges the MEASURED ticksGame delta, never the requested n, and
  refuses (BudgetExceeded) BEFORE moving the clock when the request exceeds
  `remaining()`.
- Tick-moving verbs run inside `gate.lease(reason)`; `assert_leased()` lets the
  suite refuse a raw step/unpause that bypassed the gate.

Supervisor honesty: it is a sibling thread. It CANNOT interrupt a blocked
bridge call in the worker; it can only act beside it (open its own connection
and request pause, optionally kill the worker process). A worker stuck inside
a call stays stuck until the supervisor's action unblocks it.
"""
import sys as _rm_sys, pathlib as _rm_pl  # noqa: E401
_rm_sys.path.insert(0, str(_rm_pl.Path(__file__).resolve().parents[4] / "src" / "RimMandrake" / "Utils"))
from rmpaths import rm_path, rm_str, rm_win  # noqa: E402,F401  (data root: rmpaths.py)
import contextlib
import json
import threading
import time


# --------------------------------------------------------------- exceptions
class BudgetExceeded(Exception):
    def __init__(self, scope, spent, cap, detail=""):
        self.scope, self.spent, self.cap = scope, spent, cap
        msg = "tick budget exceeded in scope %r: spent %s of cap %s" % (
            scope, spent, cap)
        super().__init__(msg + (" (%s)" % detail if detail else ""))


class ClockLost(Exception):
    """No authoritative clock reading is available."""


class ClockStall(Exception):
    """step_game_ticks reported success K times in a row but moved nothing."""


class UnleasedTickMove(Exception):
    """A tick-moving verb ran outside gate.lease()."""


class PauseUnverified(Exception):
    """The game could not be proven paused."""


class GovernorStop(Exception):
    """jawa/safe_advance did not finish the chunk: the vitals latch STOPPED it (a death, a downed actor, a new hostile,
    a stuck modal, an undeclared clock jump...), it was refused (over budget on a populated map) or aborted.
    Duck-types as a watch.SurpriseAbort (`is_surprise_abort`, `kind`, `summary()`), so a suite component records
    UNMEASURED -- a disturbance, never a verdict about the mod (owner, 2026-10-13: damage restarts the row)."""
    is_surprise_abort = True
    kind = "surprise"

    def __init__(self, result):
        self.result = result if isinstance(result, dict) else {"raw": result}
        r = self.result
        sb = r.get("stopBy") or {}
        # `refused` is a reason string from safe_advance itself but a bare True from the companion's profile gate,
        # whose reason is in `error` (night 2026-10-16: an expired test profile printed "...: True" on every chain)
        refused = r.get("refused") if isinstance(r.get("refused"), str) else None
        why = sb.get("detail") or refused or r.get("abortWhy") or r.get("message") or r.get("error") or ""
        Exception.__init__(self, "safe_advance %s after %s of %s tick(s): %s%s" % (
            r.get("state"), r.get("executed"), r.get("requested"),
            ("%s: " % sb.get("kind")) if sb.get("kind") else "", why))
        self.hits, self.captures = [], []
        _record_stop(self)

    def summary(self):
        return {"kind": self.kind, "message": str(self), "hits": [], "evidence": [], "screenshots": [],
                "stopBy": self.result.get("stopBy"), "triggers": (self.result.get("triggers") or [])[:10]}


def _stop_log_path():
    """governor_stops.jsonl beside the bridge evidence log (RIMBRIDGE_EVIDENCE_LOG / the Windows default); override with
    RIMBRIDGE_GOVERNOR_LOG. Empty = no file (stderr only)."""
    import os
    p = os.environ.get("RIMBRIDGE_GOVERNOR_LOG")
    if p is not None:
        return p
    ev = os.environ.get("RIMBRIDGE_EVIDENCE_LOG", rm_win("scratch", "bridge_calls.jsonl") if os.name == "nt" else "")
    return os.path.join(os.path.dirname(ev), "governor_stops.jsonl") if ev else ""


def _record_stop(g):
    """TESTENV_GOVERNOR_STOP_DIAGNOSE_NO_NOTE_LEFT (2026-10-13): a GovernorStop that a probe did not catch left no
    trace of its trigger (bridge_calls.jsonl keeps only start rows). Every stop now names its trigger on stderr AND
    in governor_stops.jsonl at construction, so an uncaught one still leaves a note. Never raises."""
    import json
    import sys
    r = g.result
    row = {"utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), "message": str(g), "state": r.get("state"),
           "executed": r.get("executed"), "requested": r.get("requested"), "stopBy": r.get("stopBy"),
           "refused": r.get("refused"), "abortWhy": r.get("abortWhy"),
           "triggers": (r.get("triggers") or [])[:10], "argv": list(sys.argv)}
    try:
        sys.stderr.write("GOVERNOR_STOP %s\n" % json.dumps(row, default=str)[:2000])
    except Exception:                                        # noqa: BLE001
        pass
    path = _stop_log_path()
    if path:
        try:
            with open(path, "a", encoding="utf-8") as fh:
                fh.write(json.dumps(row, default=str) + "\n")
        except Exception:                                    # noqa: BLE001 - a note that cannot be written is not a crash
            pass


SAFE_ADVANCE = "jawa/safe_advance"
SAFE_CHUNK_MAX = 2500      # one safe_advance call per chunk: short enough that a refusal/latch is local


def _unwrap(r):
    if isinstance(r, dict) and r.get("content"):
        try:
            import json
            r = json.loads(r["content"][0]["text"])
        except Exception:                                    # noqa: BLE001
            pass
    if isinstance(r, dict) and isinstance(r.get("result"), dict) and "state" not in r:
        r = r["result"]
    return r if isinstance(r, dict) else {"raw": r}


def has_safe_advance(session):
    """True when the live companion has jawa/safe_advance. A session that lists its tools (rimdrive.Session.tools) is
    read; otherwise one status call is made and cached on the session."""
    tools = getattr(session, "tools", None)
    if isinstance(tools, (set, frozenset, list, tuple, dict)) and tools:
        return SAFE_ADVANCE in tools
    cached = getattr(session, "_safe_advance_ok", None)
    if cached is not None:
        return cached
    try:
        r = _unwrap(session.call(SAFE_ADVANCE, action="status"))
        # the real tool's status reply carries `ticksGame`; a bare {"success": true} (a generic fake or a proxy that
        # answers anything) is NOT proof the tool exists. NOT `advance`: it is null until the first advance of the game
        # session and the bridge DROPS null fields, so requiring it sent every first-in-session run down the legacy
        # step_game_ticks path (GSS aerial 50 -> 137 s at 695812d5ec, MEASURED from bridge_calls.jsonl)
        ok = bool(r.get("success")) and "ticksGame" in r
    except Exception:                                        # noqa: BLE001 - a blind probe says nothing about the next one
        return False
    if not ok:
        return False
    try:
        session._safe_advance_ok = True
    except Exception:                                        # noqa: BLE001
        pass
    return ok


BENIGN_RESUME_MAX = 25      # resumes of ONE chunk after benign stops; a site that keeps downing animals is a site problem
BENIGN_STOPS = []           # every benign stop that was resumed past (evidence; receipts read it, nothing is silent)


def is_benign_stop(r):
    """TESTENV_WILD_DOWNED_REPAIR_STOPS_CLOCK: safe_advance 'stopped' only because a NON-colonist, NON-critical, non-hostile
    pawn (a wild animal) was downed -- the companion rates that downed trigger severity 'threat' (a colonist or critical
    actor is 'damage', a hostile 'info'). Such a stop says nothing about the test; the chunk resumes. Every OTHER trigger in
    the stop (a death, a hurt colonist, a hostile arrival ...) keeps it a real stop. Pure."""
    if not isinstance(r, dict) or r.get("state") != "stopped":
        return False
    sb = r.get("stopBy") or {}
    if sb.get("kind") != "downed" or sb.get("severity") != "threat":
        return False
    # a wild fight downs its victim through a run of 'hurt' triggers (severity info, measured live R4 2026-10-15: a flamefang
    # mauling a nuna, 6 hurt + 1 downed); those are the same benign event, so they may ride along, but never a critical or
    # declared actor's trigger, and never any other kind (death, hostile arrival ...)
    return all(t.get("kind") in ("downed", "hurt") and t.get("severity") in ("threat", "info")
               and not t.get("critical") and not t.get("declared") for t in (r.get("triggers") or []))


EXPECTED = []               # active (label, predicate, repair) items; see expected_disturbance()
RIDE_ALONG_INFO = ("departed", "hurt", "downed")


@contextlib.contextmanager
def expected_disturbance(label, pred, repair=None):
    """TESTENV_SWEPT_BRUISE_HARDEN_OWN_HAZARD: inside this block a safe_advance stop is RESUMED (and noted in BENIGN_STOPS
    with `label`) when the stopping trigger and every other damage/threat trigger match `pred` -- a disturbance the row
    DECLARES because the mod under test causes it by design (FlowWorks' current bruises the pawn it sweeps). It never
    widens to anything else: another pawn hurt, a death, a downed actor, a hostile, a modal all still stop the clock.
    Only advance_chunk (suite.wait_ticks, watch.wait, validation_core) reads it; governor.RowGovernor declares its
    expected transitions in its own RowContract(expected=...), which its verdict also honours.
    repair (RIMMANDRAKE_SHIELD_PYRE_WALK_FROM_FULL_LIST_EVENTS): optional callable(session, stop) -> {"ok": bool, ...}, run
    on a matched stop BEFORE the resume (the Pyrelands walk vanishes a hostile that arrived from his full list). Its result is
    noted beside the stop in BENIGN_STOPS; a repair that is not ok, or that raises, leaves the stop standing (GovernorStop)."""
    item = (label, pred, repair)
    EXPECTED.append(item)
    try:
        yield
    finally:
        EXPECTED.remove(item)


def expected_stop_label(r, expected=None):
    """-> the label of the active expectation that accounts for this stop, or None. Pure over `expected` (default: the
    active list). Rules: state 'stopped'; stopBy matched by one expectation; every other trigger is either matched by
    that same expectation or an info-severity ride-along (departed/hurt/downed of nobody critical or declared)."""
    exp = EXPECTED if expected is None else expected
    if not exp or not isinstance(r, dict) or r.get("state") != "stopped":
        return None
    sb = r.get("stopBy") or {}
    for item in exp:
        label, pred = item[0], item[1]
        try:
            if not pred(sb):
                continue
            if all(pred(t) or (t.get("severity") == "info" and t.get("kind") in RIDE_ALONG_INFO
                               and not t.get("critical") and not t.get("declared"))
                   for t in (r.get("triggers") or [])):
                return label
        except Exception:                                    # noqa: BLE001 - a broken predicate never resumes a stop
            continue
    return None


FIXTURE_IDS = set()        # thingIDNumbers of pawns the running test spawned itself; see declare_fixture()


def _thing_number(pid):
    """'Human16744' / 16744 / '16744' -> 16744 (the companion's subjectId), else None. Pure."""
    s = str(pid or "")
    digits = ""
    for ch in reversed(s):
        if not ch.isdigit():
            break
        digits = ch + digits
    return int(digits) if digits else None


def declare_fixture(pid):
    """MODCHECK_SITE_FIX_RAIDS_KILL_THE_RUN: a pawn the TEST spawned (Watch.expect_fixture calls this). Its own arrival on
    the map is not a raid: the FlowWorks run of 2026-10-24 lost 29 rows to 'hostile_arrival: Human Pirate' stops, every
    one the row's own just-spawned Pirate fixture (subjectId == the spawn_pawn id), none a storyteller raid."""
    n = _thing_number(pid)
    if n is not None:
        FIXTURE_IDS.add(n)
    return n


def withdraw_fixture(pid):
    FIXTURE_IDS.discard(_thing_number(pid))


def asked_kinds(stop_on):
    """The trigger kinds a caller's stop_on names -> a frozenset, or None when it is "default", empty or names "default"
    (the latch's own set, which this side cannot read). Pure."""
    if not isinstance(stop_on, str):
        return None
    kinds = frozenset(k.strip() for k in stop_on.split(",") if k.strip())
    return None if not kinds or "default" in kinds else kinds


def is_fixture_arrival(r, fixtures=None, stop_on=None):
    """True when the stop is ONLY the arrival of hostile pawns the test spawned itself: stopBy is a hostile_arrival of a
    declared fixture, and every other trigger is either another declared fixture's arrival or an info ride-along of
    nobody critical. A fixture that HURTS someone, any death, an undeclared hostile (a real raid) still stops. Pure.
    With an explicit stop_on (asked_kinds), a non-critical trigger of a kind the caller did not ask to stop on also rides
    along: the venom rows leave 'hurt' out and their biter arrives and bites in one sub-step
    (RIMMANDRAKE_RESUME_FIXTURE_ARRIVAL_PAST_UNASKED_BITE, Pyrelands visit 7)."""
    ids = FIXTURE_IDS if fixtures is None else fixtures
    asked = asked_kinds(stop_on)
    if not ids or not isinstance(r, dict) or r.get("state") != "stopped":
        return False
    sb = r.get("stopBy") or {}

    def mine(t):
        return t.get("kind") == "hostile_arrival" and _thing_number(t.get("subjectId")) in ids and not t.get("critical")
    if not mine(sb):
        return False
    return all(mine(t) or (t.get("severity") == "info" and t.get("kind") in RIDE_ALONG_INFO and not t.get("critical"))
               or (asked is not None and t.get("kind") not in asked and not t.get("critical"))
               for t in (r.get("triggers") or []))


def resumable_stop(r, stop_on=None):
    """-> a short reason when safe_advance may resume past this stop (a benign wild-animal downing, the arrival of the
    test's own spawned fixture, or a declared expected disturbance), else None. stop_on: the caller's, see
    is_fixture_arrival."""
    if is_benign_stop(r):
        return "benign"
    if is_fixture_arrival(r, stop_on=stop_on):
        return "fixture arrival"
    lab = expected_stop_label(r)
    return ("expected: %s" % lab) if lab else None


def _repair_for(label):
    """The repair of the active expectation `label`, or None."""
    for item in EXPECTED:
        if item[0] == label and len(item) > 2:
            return item[2]
    return None


def _resume(session, r, stop_on=None):
    """-> (why, repair evidence or None): why the stop may resume (resumable_stop), after the matched expectation's repair
    ran. A repair that is not ok, or raises, -> (None, evidence): the stop stands, and abortWhy names the repair."""
    why = resumable_stop(r, stop_on=stop_on)
    if not why or not why.startswith("expected: "):
        return why, None
    fix = _repair_for(why[len("expected: "):])
    if fix is None:
        return why, None
    try:
        ev = fix(session, r)
    except Exception as e:                                   # noqa: BLE001 - a broken repair never resumes a stop
        ev = {"ok": False, "why": "repair raised %s: %s" % (type(e).__name__, e)}
    if not isinstance(ev, dict) or not ev.get("ok"):
        r["abortWhy"] = "%s: its repair failed, so the stop stands: %s" % (why, str(ev)[:300])
        return None, ev
    return why, ev


def _note_resumed(r, done, why, ev):
    row = {"detail": (r.get("stopBy") or {}).get("detail"), "executedBeforeStop": done, "why": why,
           "subjectId": (r.get("stopBy") or {}).get("subjectId"),
           "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if ev is not None:
        row["repair"] = ev
    BENIGN_STOPS.append(row)


# budget: danger=the RimBridge SDK ends any tool call at its 60000 ms operation window (safe_advance declares no
# _rimBridgeTimeoutMs), and the cut reply carries no advance state while the game's advance runs on; evidence=testq
# J20261212T013227Z-85faf6 (Pyrelands on Steve1, 2026-12-12): a 1500-tick chunk was asked to wait 150000 ms and came back
# "did not finish within 60000 ms" after 489 ticks (HARNESS_REPAIR_CAUSE_CD195767_2); longest=that run's 93 chunks took
# 11.7 s each on average (1086.5 s). This wait ends no work: past it, status polls follow the advance to the chunk's own
# deadline, max(60000, ticks*100) ms or timeout_ms.
START_WAIT_MS = 45000
POLL_S = 0.5                # status poll spacing while a chunk runs past START_WAIT_MS: a read, never a limit
_sleep, _monotonic = time.sleep, time.monotonic      # selftest seams


def window_cut(r):
    """True when a reply is the SDK's operation-window cut ('The operation did not finish within N ms.'): the call was
    ended by the bridge, not by safe_advance, so the advance may still be running in the game. Pure."""
    if not isinstance(r, dict) or isinstance(r.get("state"), str):
        return False
    return "did not finish within" in str(r.get("message") or r.get("error") or "")


def _rate_text(r):
    """'489 of 1500 tick(s) in 60.1 s (8.1 ticks/s, stepMs 1234.5, 7 frame(s))' from an advance record. Pure."""
    ex, req, wall = r.get("executed"), r.get("requested"), r.get("wallS")
    rate = (" (%.1f ticks/s, stepMs %s, %s frame(s))" % (float(ex) / float(wall), r.get("stepMs"), r.get("frames"))
            if isinstance(ex, (int, float)) and isinstance(wall, (int, float)) and wall > 0 else "")
    return "%s of %s tick(s) in %s s%s" % (ex, req, wall, rate)


def _advance(session, ticks, stop_on, time_exception, deadline):
    """Start ONE safe_advance of `ticks` and return its end record. The start waits at most START_WAIT_MS (inside the
    SDK window); a run still going (state running, or a window-cut reply) is followed by action=status polls until it
    ends or the chunk deadline arrives (then the record says running and the caller cancels). A record found
    by polling has no triggers (status does not carry them): it is marked triggersUnread, so no stop is resumed on it."""
    wait_ms = max(0, int((deadline - _monotonic()) * 1000))
    r = _unwrap(session.call(SAFE_ADVANCE, ticks=ticks, stopOn=stop_on, timeException=bool(time_exception),
                             timeoutMs=min(wait_ms, START_WAIT_MS)))
    if r.get("state") != "running" and not window_cut(r):
        return r
    tick_from, last = r.get("tickFrom"), (r if r.get("state") == "running" else
                                         {"state": "running", "requested": ticks, "executed": None})
    while (time_left := deadline - _monotonic()) > 0:
        _sleep(min(POLL_S, time_left))
        s = _unwrap(session.call(SAFE_ADVANCE, action="status"))
        adv = s.get("advance") if isinstance(s, dict) else None
        if not isinstance(adv, dict) or (tick_from is not None and adv.get("tickFrom") != tick_from):
            return {"state": "lost", "requested": ticks, "executed": last.get("executed"),
                    "abortWhy": "the advance of this chunk is no longer the companion's current one: status %s"
                                % str(s)[:300]}
        last = adv
        if adv.get("state") != "running":
            return dict(adv, triggersUnread=True)
    return dict(last, state="running")


def advance_chunk(session, ticks, pause_first=True, stop_on="default", time_exception=False, timeout_ms=None):
    """Move the clock by ONE chunk of `ticks` (WATCH_WAIT_WIRE_SMALL_STEPS): through jawa/safe_advance (paused,
    <=60-tick sub-steps inside a frame budget, stopped by the vitals latch) when the companion has it, else the
    legacy rimworld/step_game_ticks. Returns the ticks the tool says it executed (None on the legacy path: callers
    measure ticksGame themselves). Raises GovernorStop when safe_advance did not finish. A chunk slower than the SDK's
    60 s window is waited for by status polls (_advance), up to its own deadline max(60000, ticks*100) ms or
    timeout_ms; the companion ends a run itself after 4 x its start wait (180 s at START_WAIT_MS)."""
    ticks = int(ticks)
    if ticks <= 0:
        return 0
    if not pause_first or not has_safe_advance(session):
        params = {"ticks": ticks, "pauseFirst": bool(pause_first)}
        if timeout_ms is not None:
            params["timeoutMs"] = timeout_ms
        session.call("rimworld/step_game_ticks", **params)
        return None
    want_ms = timeout_ms if timeout_ms is not None else max(60000, ticks * 100)
    deadline = _monotonic() + want_ms / 1000.0
    r = _advance(session, ticks, stop_on, time_exception, deadline)
    done, resumes = 0, 0
    why, ev = (None, None) if r.get("triggersUnread") else _resume(session, r, stop_on)
    while (why and resumes < BENIGN_RESUME_MAX and _monotonic() < deadline
           and ticks - done - int(r.get("executed") or 0) > 0):
        resumes += 1
        done += int(r.get("executed") or 0)
        _note_resumed(r, done, why, ev)
        rest = ticks - done
        r = _advance(session, rest, stop_on, time_exception, deadline)
        why, ev = (None, None) if r.get("triggersUnread") else _resume(session, r, stop_on)
    if why and ticks - done - int(r.get("executed") or 0) <= 0:
        # TESTENV_SWEPT_BRUISE_REPAIR_SLIPS_ITS_PASS (L1 2026-10-15): a resumable stop latched on the chunk's LAST tick
        # ("stopped after 10 of 10") leaves nothing to resume, and used to fall through to GovernorStop although the
        # stop was declared. The chunk is complete: note the stop like any other resumed one and finish.
        done += int(r.get("executed") or 0)
        _note_resumed(r, done, why, ev)
        r = dict(r, state="done", executed=0)
    if done and r.get("state") == "done":
        r = dict(r, executed=done + int(r.get("executed") or 0))
    if r.get("state") == "running":
        try:
            session.call(SAFE_ADVANCE, action="cancel")
        except Exception:                                    # noqa: BLE001
            pass
        r = dict(r, state="cancelled", abortWhy="still running after timeoutMs; cancelled by the harness: %s" % _rate_text(r))
    if r.get("state") != "done":
        raise GovernorStop(r)
    return r.get("executed")


# -------------------------------------------------------------------- gate
class ClockGate:
    def __init__(self, session_cap):
        self.session_cap = int(session_cap)
        self.last_seen_tick = None
        self.epoch = 0
        self.frames = []          # open frames, outermost first
        self.component_spent = 0  # all component-ledger ticks this session
        self.overhead_spent = 0
        self._overhead_depth = 0
        self._lease_depth = 0
        self.entries = []         # every charge / epoch event, in order

    # -- frames
    def open_frame(self, scope, cap):
        f = {"scope": scope, "cap": int(cap), "spent": 0}
        self.frames.append(f)
        return f

    def close_frame(self, frame=None):
        if not self.frames:
            raise RuntimeError("no open frame")
        if frame is not None and self.frames[-1] is not frame:
            raise RuntimeError("frames must close innermost-first")
        return self.frames.pop()

    @contextlib.contextmanager
    def frame(self, scope, cap):
        f = self.open_frame(scope, cap)
        try:
            yield f
        finally:
            if self.frames and self.frames[-1] is f:
                self.frames.pop()

    # -- overhead / lease contexts
    @contextlib.contextmanager
    def overhead(self):
        self._overhead_depth += 1
        try:
            yield
        finally:
            self._overhead_depth -= 1

    @contextlib.contextmanager
    def lease(self, reason="tick-move"):
        self._lease_depth += 1
        try:
            yield
        finally:
            self._lease_depth -= 1

    def assert_leased(self):
        if self._lease_depth <= 0:
            raise UnleasedTickMove(
                "tick-moving verb called outside ClockGate.lease()")

    # -- accounting
    @property
    def total_spent(self):
        return self.component_spent + self.overhead_spent

    def observe(self, tick, epoch_change=False, reason="observe", **extra):
        """Re-base on `tick`; return the ticks charged (0 for first/epoch)."""
        if tick is None:
            raise ClockLost("observe() called with no clock reading")
        tick = int(tick)
        prev = self.last_seen_tick
        if prev is None:
            self.last_seen_tick = tick
            return 0
        delta = tick - prev
        if epoch_change or delta < 0:
            self.epoch += 1
            self.last_seen_tick = tick
            self.entries.append({
                "kind": "epoch", "reason": reason, "epoch": self.epoch,
                "tick_from": prev, "tick_to": tick, "ticks": 0,
                "cause": "flagged" if epoch_change else "negative_delta"})
            return 0
        self.last_seen_tick = tick
        if delta == 0:
            return 0
        in_overhead = self._overhead_depth > 0
        entry = {
            "kind": "charge",
            "ledger": "overhead" if in_overhead else "component",
            "reason": reason,
            "scope": "overhead" if in_overhead else
                     [f["scope"] for f in self.frames],
            "epoch": self.epoch, "tick_from": prev, "tick_to": tick,
            "ticks": delta}
        entry.update(extra)
        self.entries.append(entry)
        if in_overhead:
            self.overhead_spent += delta
        else:
            self.component_spent += delta
            for f in self.frames:
                f["spent"] += delta
        return delta

    def check(self):
        for f in self.frames:
            if f["spent"] > f["cap"]:
                raise BudgetExceeded(f["scope"], f["spent"], f["cap"])
        if self.total_spent > self.session_cap:
            raise BudgetExceeded("session", self.total_spent, self.session_cap)

    def remaining(self):
        r = self.session_cap - self.total_spent
        for f in self.frames:
            r = min(r, f["cap"] - f["spent"])
        return max(0, r)

    def as_dict(self):
        return {
            "session_cap": self.session_cap,
            "component_spent": self.component_spent,
            "overhead_spent": self.overhead_spent,
            "total_spent": self.total_spent,
            "epoch": self.epoch,
            "last_seen_tick": self.last_seen_tick,
            "open_frames": [dict(f) for f in self.frames],
            "entries": [dict(e) for e in self.entries],
        }

    def to_json(self):
        return json.dumps(self.as_dict())


# ------------------------------------------------------------ clock reading
def _field(resp, key):
    """Find `key` at top level or one level down (bridge payload nesting)."""
    if not isinstance(resp, dict):
        return None
    if key in resp:
        return resp[key]
    for k in ("result", "data", "state"):
        sub = resp.get(k)
        if isinstance(sub, dict) and key in sub:
            return sub[key]
    return None


def read_clock(session):
    """Return the full time_clock dict; ClockLost if unreadable."""
    try:
        r = session.call("jawa/time_clock")
    except Exception as e:  # transport failure is "no clock", not a crash
        raise ClockLost("time_clock call failed: %r" % (e,))
    if _field(r, "ticksGame") is None:
        raise ClockLost("time_clock returned no ticksGame: %r" % (r,))
    return r


def read_ticks(session):
    return int(_field(read_clock(session), "ticksGame"))


# --------------------------------------------------------------- tick mover
def step(session, gate, n, chunk=600, pause_first=True, on_chunk=None,
         max_stalls=3):
    """Advance the game by about `n` REAL ticks through the gate.

    Charges the measured ticksGame delta of every chunk. Refuses before
    moving anything if n > gate.remaining(). Returns the ticks advanced.
    `on_chunk(now)` runs after each chunk and may raise to abort."""
    n = int(n)
    if n <= 0:
        return 0
    with gate.lease("step"):
        # ticks that passed since the last observation are charged first
        gate.observe(read_ticks(session), reason="pre-step")
        gate.check()
        if n > gate.remaining():
            raise BudgetExceeded(
                "request", n, gate.remaining(),
                "step(%d) exceeds remaining()" % n)
        advanced, stalls = 0, 0
        while advanced < n:
            rem = gate.remaining()
            req = min(int(chunk), n - advanced, rem)
            if req <= 0:
                raise BudgetExceeded("remaining", gate.total_spent,
                                     gate.session_cap, "no budget left")
            epoch0 = gate.epoch
            advance_chunk(session, req, pause_first=pause_first)
            now = read_ticks(session)
            extra = {"requested": req}
            before = gate.last_seen_tick
            if before is not None and now - before > req:
                extra["overshoot"] = now - before - req
            measured = gate.observe(now, reason="step", **extra)
            if gate.epoch != epoch0:
                raise ClockLost("clock epoch changed mid-step (save/load or "
                                "map change); nothing charged")
            gate.check()
            if measured <= 0:
                stalls += 1
                if stalls >= max_stalls:
                    raise ClockStall(
                        "step_game_ticks moved nothing %d times in a row"
                        % stalls)
                continue
            stalls = 0
            advanced += measured
            if on_chunk is not None:
                on_chunk(now)
        return advanced


# -------------------------------------------------------------------- pause
def verify_pause(session, samples=3, gap_s=0.15, sleep=time.sleep, why=None):
    """True only if paused flag is true AND ticksGame is identical across
    `samples` reads separated by real wall-clock gaps. Two equal reads
    back-to-back are not proof (plan section 10 / GPT review).
    `why` (a list), when given, gets one line saying why a False was False."""
    note = why.append if why is not None else (lambda _m: None)
    try:
        clock = read_clock(session)
    except ClockLost as e:
        note("clock unreadable: %s" % e)
        return False
    if _field(clock, "paused") is not True:
        note("paused flag is %r" % (_field(clock, "paused"),))
        return False
    # MEASURED 2026-10-01: while paused the bridge still reports curTimeSpeed "Normal";
    # the `paused` flag is the truth, so the speed string is never consulted.
    first = int(_field(clock, "ticksGame"))
    for _ in range(max(1, int(samples) - 1)):
        sleep(gap_s)
        try:
            now = read_ticks(session)
        except ClockLost as e:
            note("clock unreadable: %s" % e)
            return False
        if now != first:
            note("ticksGame moved %d -> %d while flagged paused" % (first, now))
            return False
    return True


def ensure_paused(session, tries=3, samples=3, gap_s=0.15, sleep=time.sleep):
    """HARNESS_REPAIR_CAUSE_E0B6DA41 (testq J20261104T053450Z-f699f6.a1): the game stopped answering (the chain before
    timed out on the bridge), the next site hold raised a bare PauseUnverified, and runner.BRIDGE_TIMEOUT could not see
    the timeout behind it, so the canary was never re-asked. The exception now names the last underlying failure."""
    why = []
    for _ in range(max(1, tries)):
        if verify_pause(session, samples, gap_s, sleep, why=why):
            return True
        try:
            session.call("rimworld/pause_game", pause=True)
        except Exception as e:  # noqa: BLE001 - recorded, then re-verified
            why.append("pause_game raised %s: %s" % (type(e).__name__, e))
    if verify_pause(session, samples, gap_s, sleep, why=why):
        return True
    raise PauseUnverified("could not verify the game is paused after %d "
                          "attempts; last: %s" % (tries, (why[-1] if why else "no reason recorded")[:300]))


# --------------------------------------------------------------- supervisor
class Supervisor:
    """Wall-clock watchdog in a sibling thread.

    On expiry, calls `on_expire()` from its own thread (supply a function
    that opens an INDEPENDENT connection and requests pause), then the
    optional `kill_worker()`. Sets `expired` and records `reason`.
    Cannot interrupt a blocked call in the worker -- only act beside it."""

    def __init__(self, wall_limit_s, on_expire, kill_worker=None):
        self.wall_limit_s = wall_limit_s
        self.on_expire = on_expire
        self.kill_worker = kill_worker
        self.expired = False
        self.reason = None
        self.error = None
        self.fired_in_thread = None
        self.done = threading.Event()   # set once the expiry action finished
        self._stop = threading.Event()
        self._thread = None

    def _run(self):
        if self._stop.wait(self.wall_limit_s):
            return
        self.expired = True
        self.reason = "wall-clock limit %.3fs expired" % self.wall_limit_s
        self.fired_in_thread = threading.current_thread()
        try:
            try:
                self.on_expire()
            except Exception as e:
                self.error = e
            if self.kill_worker is not None:
                self.kill_worker()
        except Exception as e:
            self.error = e
        finally:
            self.done.set()

    def start(self):
        self._thread = threading.Thread(target=self._run, daemon=True,
                                        name="clockgate-supervisor")
        self._thread.start()
        return self

    def stop(self):
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def __enter__(self):
        return self.start()

    def __exit__(self, *exc):
        self.stop()
        return False
