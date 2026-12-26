#!/usr/bin/env python3
r"""tps_record.py - read the JawaBench TPS record (BRIDGE_TPS_REGULAR_REPORT_1, BRIDGE_TPS_CAPTURE_FIXES_1).

    python3 src/RimMandrake/Utils/tps_record.py                                   verdict over the last 5 minutes
    python3 src/RimMandrake/Utils/tps_record.py --at "yesterday 15:00"            timeline 10 min either side
    python3 src/RimMandrake/Utils/tps_record.py --at "2026-10-09 21:30" --span 30m --tz America/Los_Angeles
    python3 src/RimMandrake/Utils/tps_record.py --since "today 09:00" --until "today 12:00"
    python3 src/RimMandrake/Utils/tps_record.py --sessions                         list game sessions on disk
    python3 src/RimMandrake/Utils/tps_record.py --session 3f2a --since ...         one session only
    python3 src/RimMandrake/Utils/tps_record.py --json

The JawaBench companion starts the sampler when RimBridgeServer registers it (game load, no
bridge call needed) and writes ordered JSON lines - windows, incidents, lifecycle events,
attribution - through one bounded writer thread into session-named segments

    <game_paths.LOCALLOW>\JawaBench\tps\tps_<start>_<session>_<pid>_<seg>.jsonl   (the game's SaveData folder)

(>= 7 days kept, byte-capped; outside git). Times given without a zone are read in --tz (default
America/Los_Angeles, the owner's zone); the record itself is UTC. The window maths is a PORT of
src/RimMandrake/bridgetools/JawaBench.BridgeTools/JawaBenchTpsMath.cs; selftest_tps_record.py holds
the two to the same answers. Doc: design/RimMandrake/tps_record.md.

🔑 Judge `ratio` (ticks / expected ticks, expected integrated frame by frame at the effective
multiplier over UNPAUSED time), never tps against 60. Only `state: run` windows are judged;
`paused`, `mixed`, `stall` and `longevent` windows are recorded, and stalls are incidents.
🔑 A hole in the record is COVERAGE (no sampler, game down, writer failing), never "TPS was fine";
the verdict says STALE/MISSING/ERROR separately from any performance WARN.
"""
import argparse
import json
import math
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)

# ---- constants: MUST equal JawaBenchTpsMath.cs (selftest_tps_record.py parses and compares) ----
CADENCE_SECONDS = 5.0
GAP_SECONDS = 2.0
EXPLAINED_SHARE = 0.8
TICKS_PER_SECOND_AT_SPEED1 = 60.0
PAUSED_SHARE = 0.5
STALL_SHARE = 0.5
LONG_EVENT_SHARE = 0.5
MIXED_SHARE = 0.25
FRAME_BUDGET_SECONDS = 0.045454544
MAX_GAPS_PER_WINDOW = 8
SEGMENT_BYTES = 2 * 1024 * 1024
RETENTION_DAYS = 7.0
RETENTION_BYTES = 256 * 1024 * 1024
LOG_RETENTION_BYTES = 1024 * 1024 * 1024
QUEUE_CAPACITY = 4096
SILENCE_SECONDS = 10.0
SILENCE_REPEAT_SECONDS = 30.0
RING_SECONDS = 3600.0
RING_MAX_WINDOWS = 3600
SUSTAINED_SECONDS = 30.0
SUSTAINED_SLACK_SECONDS = 0.5
LOW_RATIO = 0.6
HIGH_RATIO = 1.15

STATE_RUN, STATE_PAUSED, STATE_MIXED, STATE_STALL, STATE_LONGEVENT = "run", "paused", "mixed", "stall", "longevent"

STALE_SECONDS = 60      # newest sample older than this = coverage is STALE (not a performance verdict)
# Verdict floor for a session's median tick ratio (RIMMANDRAKE_MAKE_A_GAME_S_SPEED_INDEPENDENT_OF_THE_WINDOWS).
# Danger: a driven game running far below requested speed (e.g. 0.60, or 0.13 at 3.8 fps with a broken streak)
# answered OK when sustained was "ok" (>= 0.60) or "unknown". 0.80 refuses speeds >20% below target while leaving
# healthy play (~0.97..1.02) green.
VERDICT_LOW_RATIO = 0.8


def round_away(v, places):
    """Mirror of .NET Math.Round(double, places, MidpointRounding.AwayFromZero)."""
    p = 10.0 ** places
    x = v * p
    x = math.trunc(x + math.copysign(0.49999999999999994, x))
    return x / p


def F(v, places):
    """Mirror of JawaBenchTpsMath.F: round away from zero, then up to 4 decimals, trailing zeros trimmed."""
    if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
        return "null"
    s = "%.4f" % round_away(float(v), places)
    s = s.rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


class Window:
    """Port of JawaBenchTpsMath.Window."""
    def __init__(self):
        self.dReal = self.runS = self.pausedS = self.explainedS = self.stallS = self.ambigS = 0.0
        self.expected = self.expectedLo = self.gapMaxS = self.simS = self.simMaxS = 0.0
        self.dTicks = self.frames = self.pausedFrames = self.transitions = 0
        self.capFrames = self.budgetFrames = self.gapsDropped = 0
        self.multMin, self.multMax, self.multEnd = float("inf"), float("-inf"), 0.0
        self.pausedEnd = self.tickReset = False
        self.monoStart = self.monoEnd = 0.0
        self.gaps = []

    tps = property(lambda s: s.dTicks / s.runS if s.runS > 0 else 0.0)
    tpsWall = property(lambda s: s.dTicks / s.dReal if s.dReal > 0 else 0.0)
    target = property(lambda s: s.expected / s.runS if s.runS > 0 else 0.0)
    ratio = property(lambda s: s.dTicks / s.expected if s.expected > 0 else None)
    ratioHi = property(lambda s: s.dTicks / s.expectedLo if s.expectedLo > 0 else None)
    pausedFrac = property(lambda s: s.pausedS / s.dReal if s.dReal > 0 else 0.0)
    simShare = property(lambda s: s.simS / s.dReal if s.dReal > 0 else 0.0)

    @property
    def state(self):
        if self.dReal <= 0:
            return STATE_PAUSED
        if self.explainedS >= LONG_EVENT_SHARE * self.dReal:
            return STATE_LONGEVENT
        if self.stallS >= STALL_SHARE * self.dReal:
            return STATE_STALL
        if self.pausedS >= PAUSED_SHARE * self.dReal or self.expected <= 0:
            return STATE_PAUSED
        if self.ambigS >= MIXED_SHARE * self.runS:
            return STATE_MIXED
        return STATE_RUN


def gap_kind(g):
    return STATE_LONGEVENT if g["explained"] >= EXPLAINED_SHARE * g["seconds"] else STATE_STALL


class FrameAccumulator:
    """Port of JawaBenchTpsMath.FrameAccumulator (see the C# for the semantics; windows close in pre())."""
    def __init__(self):
        self.open = False
        self._w = Window()
        self._closed = None

    def take_closed(self):
        w, self._closed = self._closed, None
        return w

    @staticmethod
    def _new(start):
        w = Window()
        w.monoStart = start
        return w

    def pre(self, now, paused, mult, ticks_before, explained):
        self._ticks_pre, self._paused_pre, self._mult_pre, self._last_run_dt = ticks_before, paused, mult, 0.0
        if not self.open:
            self.open = True
            self._t_prev = self._t0 = now
            self._tick0 = self._last_after = ticks_before
            self._tick_carry = 0
            self._paused_prev, self._mult_prev = paused, mult
            self._w = self._new(now)
            return None
        dt = max(0.0, now - self._t_prev)
        ex = 0.0 if explained < 0 else min(explained, dt)
        r = dt - ex
        transition = paused != self._paused_prev or (not paused and not self._paused_prev and mult != self._mult_prev)
        gap = dt > GAP_SECONDS
        w = self._w
        if ticks_before < self._last_after:
            w.tickReset = True
            self._tick_carry += self._last_after - self._tick0
            self._tick0 = ticks_before
        self._last_after = ticks_before
        w.frames += 1
        w.dReal += dt
        w.explainedS += ex
        w.gapMaxS = max(w.gapMaxS, dt)
        if transition:
            w.transitions += 1
        if gap:
            w.stallS += r
        if gap and transition:
            w.ambigS += r
            before, after = (0.0 if self._paused_prev else self._mult_prev), (0.0 if paused else mult)
            hi, lo = max(before, after), min(before, after)
            if hi > 0:
                w.runS += r
                w.expected += TICKS_PER_SECOND_AT_SPEED1 * hi * r
                w.expectedLo += TICKS_PER_SECOND_AT_SPEED1 * lo * r
                self._last_run_dt = r
                w.multMin, w.multMax = min(w.multMin, hi), max(w.multMax, hi)
            else:
                w.pausedS += r
                w.pausedFrames += 1
        elif paused:
            w.pausedS += r
            w.pausedFrames += 1
        else:
            w.runS += r
            w.expected += TICKS_PER_SECOND_AT_SPEED1 * mult * r
            w.expectedLo += TICKS_PER_SECOND_AT_SPEED1 * mult * r
            self._last_run_dt = r
            w.multMin, w.multMax = min(w.multMin, mult), max(w.multMax, mult)
        g = None
        if gap:
            g = {"start": self._t_prev, "seconds": dt, "explained": ex, "paused": paused, "mult": mult,
                 "ambiguous": transition}
            if len(w.gaps) < MAX_GAPS_PER_WINDOW:
                w.gaps.append(g)
            else:
                w.gapsDropped += 1
        self._t_prev, self._paused_prev, self._mult_prev = now, paused, mult
        if now - self._t0 >= CADENCE_SECONDS:
            d = self._tick_carry + ticks_before - self._tick0
            self._tick_carry = 0
            if d < 0:
                w.tickReset, d = True, 0
            w.dTicks = min(d, 2 ** 31 - 1)
            w.multEnd, w.pausedEnd, w.monoEnd = mult, paused, now
            if w.multMin == float("inf"):
                w.multMin = w.multMax = 0.0
            self._closed = w
            self._t0, self._tick0 = now, ticks_before
            self._w = self._new(now)
        return g

    def post(self, mult_after, ticks_after, sim_seconds):
        if not self.open:
            return
        w = self._w
        self._last_after = ticks_after
        w.simS += sim_seconds
        w.simMaxS = max(w.simMaxS, sim_seconds)
        if not self._paused_pre:
            done = ticks_after - self._ticks_pre
            if self._mult_pre > 0 and done >= 2 * self._mult_pre:
                w.capFrames += 1
            if sim_seconds > FRAME_BUDGET_SECONDS:
                w.budgetFrames += 1
            if mult_after != self._mult_pre:
                w.ambigS += self._last_run_dt
                w.transitions += 1
        self._mult_prev = mult_after


def window_fields(w):
    """Port of JawaBenchTpsMath.WindowFields (the JSON fields, no braces)."""
    fps = w.frames / w.dReal if w.dReal > 0 else 0.0
    parts = [('"state":"%s"' % w.state), '"monoStart":' + F(w.monoStart, 3), '"monoEnd":' + F(w.monoEnd, 3),
             '"dReal":' + F(w.dReal, 3), '"dTicks":%d' % w.dTicks,
             '"ratio":' + F(w.ratio, 3), '"tps":' + F(w.tps, 2), '"tpsWall":' + F(w.tpsWall, 2),
             '"target":' + F(w.target, 2), '"expected":' + F(w.expected, 1), '"expectedLo":' + F(w.expectedLo, 1),
             '"ratioHi":' + F(w.ratioHi, 3), '"runS":' + F(w.runS, 3),
             '"pausedS":' + F(w.pausedS, 3), '"explainedS":' + F(w.explainedS, 3), '"stallS":' + F(w.stallS, 3),
             '"ambigS":' + F(w.ambigS, 3), '"pausedFrac":' + F(w.pausedFrac, 3), '"multMin":' + F(w.multMin, 2),
             '"multMax":' + F(w.multMax, 2), '"mult":' + F(w.multEnd, 2), '"transitions":%d' % w.transitions,
             '"frames":%d' % w.frames, '"fps":' + F(fps, 1), '"gapMaxMs":' + F(w.gapMaxS * 1000.0, 1),
             '"gaps":%d' % (len(w.gaps) + w.gapsDropped), '"simMs":' + F(w.simS * 1000.0, 1),
             '"simMaxMs":' + F(w.simMaxS * 1000.0, 1), '"simShare":' + F(w.simShare, 3),
             '"capFrames":%d' % w.capFrames, '"budgetFrames":%d' % w.budgetFrames,
             '"tickReset":%s' % ("true" if w.tickReset else "false")]
    return ",".join(parts)


def gap_fields(g):
    """Port of JawaBenchTpsMath.GapFields."""
    return ('"gapS":%s,"explainedS":%s,"unexplainedS":%s,"pausedAfter":%s,"multAfter":%s,"ambiguous":%s' % (
        F(g["seconds"], 3), F(g["explained"], 3), F(g["seconds"] - g["explained"], 3),
        "true" if g["paused"] else "false", F(g["mult"], 2), "true" if g["ambiguous"] else "false"))


def should_rotate(current_bytes, line_bytes):
    return current_bytes > 0 and current_bytes + line_bytes > SEGMENT_BYTES


def segment_name(start_epoch, session, pid, segment):
    return "tps_%s_%s_%d_%03d.jsonl" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(start_epoch)), session, pid, segment)


def plan_retention(sizes, age_days, sessions, pinned, active, cap_bytes, days=RETENTION_DAYS):
    """Port of JawaBenchTpsMath.PlanRetention (MUST 11): indices to delete, in deletion order.
    Inactive sessions are deleted as whole BUNDLES (segments + heartbeat + manifest together): first every
    bundle whose NEWEST file is older than `days`, then - while over the cap - the oldest bundles. A pinned
    file (a live segment, an active session's heartbeat/manifest, or anything of ANOTHER active process) is
    never deleted; an active session's unpinned files (the current process's closed segments) go oldest first
    only if the cap is still exceeded."""
    n = len(sizes)
    total = sum(sizes)
    out, gone = [], set()
    bundles = {}
    for i in range(n):
        if not active[i]:
            bundles.setdefault(sessions[i], []).append(i)
    order = sorted(bundles.items(), key=lambda kv: (-min(age_days[i] for i in kv[1]), min(kv[1])))

    def drop(idx):
        nonlocal total
        for i in sorted(idx, key=lambda i: (-age_days[i], i)):
            if i in gone or pinned[i]:
                continue
            out.append(i)
            gone.add(i)
            total -= sizes[i]
    for _, idx in order:
        if min(age_days[i] for i in idx) > days:
            drop(idx)
    for _, idx in order:
        if total > cap_bytes and any(i not in gone for i in idx):
            drop(idx)
    for i in sorted((i for i in range(n) if active[i] and not pinned[i] and i not in gone),
                    key=lambda i: (-age_days[i], i)):
        if total <= cap_bytes:
            break
        out.append(i)
        gone.add(i)
        total -= sizes[i]
    return out


def median(xs):
    a = sorted(xs)
    n = len(a)
    if n == 0:
        return None
    return a[n // 2] if n % 2 else (a[n // 2 - 1] + a[n // 2]) / 2.0


def sustained(run_windows):
    """Port of JawaBenchTpsMath.Sustained: run_windows are (ratio, seconds); low/high/ok/unknown over the shortest
    tail spanning SUSTAINED_SECONDS of real time, at any cadence."""
    span, low, high = 0.0, True, True
    for ratio, seconds in reversed(run_windows):
        span += seconds
        low = low and ratio < LOW_RATIO
        high = high and ratio > HIGH_RATIO
        if span >= SUSTAINED_SECONDS - SUSTAINED_SLACK_SECONDS:
            return "low" if low else "high" if high else "ok"
    return "unknown"


# ---------------------------------------------------------------- the record on disk

DEFAULT_TZ = os.environ.get("TPS_TZ", "America/Los_Angeles")
FUTURE_SLACK_SECONDS = 120
# --recent: a segment last written before the verdict window, less this slack, holds no row of it. The slack guards a
# clock step between Windows (the writer) and WSL (the reader). Without --recent, ops_watch's tps family read all
# 145 segments (152 MB on /mnt/c) to judge 5 minutes: 9 s of the 15 s sense limit (2026-11-22).
TPS_RECENT_SLACK_S = 600
SEGMENT_RE = re.compile(r"^tps_(\d{8}T\d{6}Z)_([0-9a-f]+)_(\d+)_(\d{3,})\.jsonl$")   # SegmentName pads to >= 3
LEGACY = ("tps.1.jsonl", "tps.jsonl", "observer.jsonl")   # observer.jsonl: belt_watchdog's external findings
_open = open   # selftest swaps this to simulate a segment vanishing mid-read


def game_record(text):
    """-> (folder, 0) of a game's record, or (None, rc) with the refusal printed: 2 no such game, 3 could not look at
    it (never read as "no rows"), 4 it has written no record yet. The reading's age goes to stderr, so --json stays."""
    sys.path.append(os.path.join(HERE, "telemetry"))
    import games
    try:
        name, key = games.resolve(text)
    except games.game_names.GameNameError as e:
        print("tps_record: REFUSED: %s" % e, file=sys.stderr)
        return None, games.EX_UNKNOWN
    d = os.path.join(games.record_dir(key), "tps")
    if not games.is_local(key):
        lk = games.look(key, time.time(), daemon=False)
        if lk["error"]:
            print("tps_record: %s: COULD NOT LOOK (%s)" % (name, lk["error"]), file=sys.stderr)
            return None, games.EX_COULD_NOT_LOOK
        print("%s: last look %s ago" % (name, games.age_s(max(0, time.time() - lk["at"]))), file=sys.stderr)
    if not os.path.isdir(d):
        print("tps_record: %s: no data yet (no folder %s)" % (name, d), file=sys.stderr)
        return None, games.EX_NO_DATA
    return d, 0


def record_dir():
    from game_paths import LOCALLOW
    return os.path.join(LOCALLOW, "JawaBench", "tps")


def list_files(d):
    """Segment files sorted by name (= start time, session, segment), legacy files first."""
    try:
        names = os.listdir(d)
    except OSError:
        return []
    def key(n):
        m = SEGMENT_RE.match(n)
        return (m.group(1), m.group(2), int(m.group(3)), int(m.group(4)))
    segs = sorted((n for n in names if SEGMENT_RE.match(n)), key=key)
    return [os.path.join(d, n) for n in LEGACY if n in names] + [os.path.join(d, n) for n in segs]


def _no_dupes(pairs):
    d = {}
    for k, v in pairs:
        if k in d:
            raise ValueError("duplicate key %r" % k)
        d[k] = v
    return d


def _no_nonfinite(c):
    raise ValueError("non-finite number %s" % c)


def loads_strict(text):
    """json.loads that REJECTS duplicate keys and NaN/Infinity (Python's default keeps the last duplicate
    silently and accepts NaN - review 2, A1/A26)."""
    return json.loads(text, object_pairs_hook=_no_dupes, parse_constant=_no_nonfinite)


def _epoch(utc):
    try:
        return datetime.strptime(utc, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc).timestamp()
    except (TypeError, ValueError):
        try:
            return datetime.strptime(utc, "%Y-%m-%dT%H:%M:%S.%fZ").replace(tzinfo=timezone.utc).timestamp()
        except (TypeError, ValueError):
            return None


def _num(x):
    """A finite JSON number (never a bool), else None."""
    if isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    x = float(x)
    return x if math.isfinite(x) else None


def place(r, ep=None):
    """Set r['_t'] (END of what the row describes) and r['_t0'] (its START), in epoch seconds.
    A window carries explicit monotonic boundaries (monoStart/monoEnd) and the envelope's (utc, mono)
    anchor, so it is placed by them - never by its enqueue time (MUST 3). An incident covers its gap
    (gapS before its end) and `resumed` its silence, so both are INTERVALS selected by overlap."""
    if ep is None:
        ep = _epoch(r.get("utc"))
    if ep is None:
        ep = 0.0
    k = r.get("kind")
    mono, end, start = _num(r.get("mono")), _num(r.get("monoEnd")), _num(r.get("monoStart"))
    t = ep
    if k == "sample" and mono is not None and end is not None and end <= mono:
        t = ep - (mono - end)
    t0 = t
    if k == "sample":
        if mono is not None and start is not None and start <= mono and end is not None:
            t0 = ep - (mono - start)
        else:
            d = _num(r.get("dReal"))
            t0 = t - (d if d is not None else CADENCE_SECONDS)    # first-build rows carry no dReal
    elif k == "incident":
        t0 = t - max(0.0, _num(r.get("gapS")) or 0.0)
    elif k == "resumed":
        t0 = t - max(0.0, _num(r.get("silentS")) or 0.0)
    r["_t"], r["_t0"] = t, t0
    return r


KINDS = {"sample", "incident", "session", "marker", "game", "menu", "context", "save", "silence", "resumed",
         "shutdown", "shutdown-complete", "error", "log", "observer", "dropped",
         "flight", "mapcomp",   # test tier (telemetry P2): flight-dump reference rows; persisted jawa/map_comp_timing replies
         # side rows the mod's writer also puts on the record (each consumes a seq: refused, it read as invalid AND as a
         # seq hole that broke the sustained streak; selftest_tps_record writer_kind_checks scans the C# for every kind)
         "stall_dump",  # JawaBenchStallDump: the 60 s silence's stall_<session>_NN.json pointer
         "vitals",      # JawaBenchVitals: the test-state monitor (armed per test)
         "health",      # JawaBenchHealth: health.window rows
         "scene"}       # JawaBenchSceneTick: the scene run stepped in the tick
STATES = {STATE_RUN, STATE_PAUSED, STATE_MIXED, STATE_STALL, STATE_LONGEVENT}
SESSION_RE = re.compile(r"^[0-9a-f]{1,64}$")
NONNEG_SAMPLE = ("dReal", "runS", "pausedS", "explainedS", "stallS", "ambigS", "expected", "simMs", "gapMaxMs", "fps",
                 "tps", "tpsWall", "target")


def _valid(r):
    """MUST 13: a row we can place on the timeline, checked field by field. Legacy rows (no `kind`) are
    samples. Rejected (counted `invalid`, never crashing a later step): a non-object, an unknown kind, a
    session that is not a hex id, a non-integer or negative seq, a sample without a known state or with a
    non-numeric / non-finite / negative duration or rate. Booleans are never numbers."""
    if not isinstance(r, dict) or _epoch(r.get("utc")) is None:
        return False
    k = r.setdefault("kind", "sample")
    if not isinstance(k, str) or k not in KINDS:
        return False
    sess = r.get("session")
    if sess is not None and not (isinstance(sess, str) and SESSION_RE.match(sess)):
        return False
    seq = r.get("seq")
    if seq is not None and (not isinstance(seq, int) or isinstance(seq, bool) or seq < 0):
        return False
    v = r.get("v")
    if v is not None and (not isinstance(v, int) or isinstance(v, bool) or v < 1):
        return False
    for f in ("mono", "monoStart", "monoEnd"):
        if f in r and r[f] is not None and _num(r[f]) is None:
            return False
    if k == "sample":
        if r.get("state") not in STATES:
            return False
        if "ratio" in r and r["ratio"] is not None and _num(r["ratio"]) is None:
            return False
        for f in NONNEG_SAMPLE:
            if f in r and r[f] is not None and (_num(r[f]) is None or r[f] < 0):
                return False
    if k == "incident":
        for f in ("gapS", "unexplainedS"):
            if f in r and (_num(r[f]) is None or r[f] < 0):
                return False
    return True


def recent_files(files, now, recent_s):
    """The files last written at or after now - recent_s; one whose age cannot be read is kept (it opens as vanished)."""
    out = []
    for p in files:
        try:
            if os.path.getmtime(p) < now - recent_s:
                continue
        except OSError:
            pass
        out.append(p)
    return out


def read_record(directory=None, now=None, recent_s=None):
    """Every valid row, ordered by session (in start order) then seq. Bad rows are COUNTED, never silently
    dropped: malformed (not JSON, incl. a torn last line), invalid (JSON but unplaceable), future (utc more
    than FUTURE_SLACK_SECONDS ahead of now), vanished (a segment deleted between listing and opening).
    `recent_s` reads only the segments written in the last recent_s seconds (--recent: the verdict needs no more)."""
    d = directory or record_dir()
    now = time.time() if now is None else now
    out = {"dir": d, "rows": [], "malformed": 0, "invalid": 0, "future": 0, "vanished": 0, "files": 0,
           "replayed": 0, "conflicts": 0}
    seen = {}
    order = 0
    files = list_files(d)
    if recent_s is not None:
        files = recent_files(files, now, recent_s)
        out["recentOnlyS"] = recent_s
    for p in files:
        try:
            fh = _open(p, "rb")
        except FileNotFoundError:
            out["vanished"] += 1
            continue
        except OSError:
            out["vanished"] += 1
            continue
        out["files"] += 1
        with fh:
            for raw in fh:
                if not raw.endswith(b"\n"):        # a line the writer has not finished: never parse half a row
                    out["malformed"] += 1
                    continue
                try:
                    ln = raw.decode("utf-8").strip()   # strict: a corrupted byte is a malformed row, not U+FFFD
                except UnicodeDecodeError:
                    out["malformed"] += 1
                    continue
                if not ln:
                    continue
                try:
                    r = loads_strict(ln)             # duplicate keys and NaN/Infinity refused (MUST 1/13)
                except ValueError:
                    out["malformed"] += 1
                    continue
                if not _valid(r):
                    out["invalid"] += 1
                    continue
                ep = _epoch(r["utc"])
                if ep > now + FUTURE_SLACK_SECONDS:
                    out["future"] += 1
                    continue
                # MUST 4: the writer retries only uncommitted lines, but a torn-tail fallback or an older build can
                # still put a (session, seq) on disk twice: the first copy wins, an identical repeat is counted
                # `replayed`, a DIFFERENT row under the same key is counted `conflicts` (both are dropped).
                if isinstance(r.get("seq"), int) and r.get("session"):
                    key = (r["session"], r["seq"])
                    if key in seen:
                        if seen[key] == ln:
                            out["replayed"] += 1
                        else:
                            out["conflicts"] += 1
                        continue
                    seen[key] = ln
                place(r, ep)
                r["_o"] = order
                order += 1
                out["rows"].append(r)
    first = {}
    for r in out["rows"]:
        s = r.get("session") or "?"
        first[s] = min(first.get(s, r["_t"]), r["_t"])
    # within a session: the writer's seq order; rows without seq (legacy, observer) by time, after them
    out["rows"].sort(key=lambda r: (first[r.get("session") or "?"], r.get("session") or "?",
                                    0 if isinstance(r.get("seq"), int) else 1,
                                    r["seq"] if isinstance(r.get("seq"), int) else r["_t"], r["_o"]))
    out["seqMissing"] = mark_seq_gaps(out["rows"])
    return out


def read_samples(directory=None):
    """Back-compat: (rows, bad) for callers that only want rows."""
    rec = read_record(directory)
    return rec["rows"], rec["malformed"] + rec["invalid"]


def read_heartbeats(directory=None):
    """The watchdog thread's hb_<session>.json files: [{...,'_path','_mtime'}], newest first."""
    d = directory or record_dir()
    out = []
    try:
        names = [n for n in os.listdir(d) if n.startswith("hb_") and n.endswith(".json")]
    except OSError:
        return out
    for n in names:
        p = os.path.join(d, n)
        try:
            with _open(p, encoding="utf-8") as fh:
                hb = loads_strict(fh.read())
            if not isinstance(hb, dict):
                continue                          # MUST 13: a heartbeat must be an object
            hb["_path"], hb["_mtime"] = p, os.path.getmtime(p)
            out.append(hb)
        except (OSError, ValueError, TypeError, UnicodeDecodeError):
            continue
    out.sort(key=lambda h: h["_mtime"], reverse=True)
    return out


# ---------------------------------------------------------------- the external observer (belt_watchdog)

HB_FRESH_SECONDS = 15   # the watchdog thread rewrites hb_<session>.json every 5 s


OBSERVER_UPDATE_SECONDS = 300   # an open finding is re-recorded at most this often while it lasts
PROC_START_TOLERANCE_S = 2.0


def _procs(procs):
    """Normalise the process probe: None = UNAVAILABLE (never 'no process'); an int = one pid (old callers)."""
    if procs is None:
        return None
    if isinstance(procs, int) and not isinstance(procs, bool):
        return [{"pid": procs, "startUtc": None}]
    out = []
    for p in procs:
        if isinstance(p, dict) and isinstance(p.get("pid"), int):
            out.append({"pid": p["pid"], "startUtc": p.get("startUtc")})
    return out


def _same_process(hb, procs):
    """True / False / None (cannot tell). A pid only identifies a process together with its start time: a
    REUSED pid with a different start is a different process (MUST 9)."""
    pid = hb.get("pid")
    cand = [p for p in procs if p["pid"] == pid]
    if not cand:
        return False
    hs = _epoch(hb.get("procStartUtc")) if isinstance(hb.get("procStartUtc"), str) else None
    for p in cand:
        ps = _epoch(p.get("startUtc")) if isinstance(p.get("startUtc"), str) else None
        if hs is None or ps is None:
            return True                       # older heartbeat / probe without start time: pid match only
        if abs(hs - ps) <= PROC_START_TOLERANCE_S:
            return True
    return False


def observe(rows, hbs, procs, now=None):
    """What an observer OUTSIDE the game process can see that the process cannot say about itself.
    rows: read_record rows; hbs: read_heartbeats(); procs: every running RimWorldWin64 as
    [{pid, startUtc}] (None = the probe failed: nothing is then declared exited).
    Findings (one per heartbeat file, newest first):
      silent                  heartbeat fresh, main thread silent > SILENCE_SECONDS (hung or very long frame)
      hb-stale-alive          the SAME process (pid + start time) is running but its heartbeat stopped: a
                              whole-process suspension, a stopped/starved watchdog thread, a blocked disk, a
                              debugger or machine sleep - only visible from outside, cause not established
      hb-stale-unknown        heartbeat stopped and the process probe was unavailable
      exited-without-shutdown heartbeat stopped, that process is gone (or its pid now belongs to a newer
                              process), and the session wrote no `shutdown` row
    MUST 9: every finding carries `persist` (append it to observer.jsonl now) and `state`: open (first
    sighting), update (still open, last written > OBSERVER_UPDATE_SECONDS ago), ended (a persisted
    finding that no longer holds; returned for that session at INFO). exited-without-shutdown is terminal
    and written once. A cleanly shut down session yields nothing."""
    now = time.time() if now is None else now
    procs = _procs(procs)
    # MUST 16: only intent + completion is a clean end; an older build wrote no completion row, so a `shutdown`
    # row WITHOUT phase=intent (build 1/2) still counts as clean.
    complete = {r.get("session") for r in rows if r.get("kind") == "shutdown-complete"}
    intent_only = {r.get("session") for r in rows if r.get("kind") == "shutdown" and r.get("phase") == "intent"} - complete
    legacy = {r.get("session") for r in rows if r.get("kind") == "shutdown" and r.get("phase") is None}
    ended_sessions = complete | (legacy - complete)
    last = {}
    for r in rows:
        if r.get("kind") == "observer":
            last[(r.get("session"), r.get("finding"))] = r
    out = []
    current = set()
    for hb in hbs:
        sess, pid = hb.get("session"), hb.get("pid")
        age = now - hb["_mtime"]
        silent = _num(hb.get("silentS")) or 0.0
        # MUST 10: two different facts. lastMainProgressUtc = the main thread's last beat (older builds: the
        # watchdog write minus silentS, approximate); lastWatchdogUtc = when the watchdog thread last wrote.
        wd_utc = hb.get("watchdogUtc") or hb.get("utc")
        main_utc = hb.get("mainBeatUtc")
        if not main_utc and _epoch(wd_utc) is not None:
            main_utc = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(_epoch(wd_utc) - silent)) + " (approx)"
        base = {"session": sess, "pid": pid, "hbAgeS": round(age, 1), "silentS": silent, "phase": hb.get("phase"),
                "lastMainProgressUtc": main_utc, "lastWatchdogUtc": wd_utc, "hbSeq": hb.get("hbSeq"),
                "hbErrors": hb.get("hbErrors")}
        f = None
        if age <= HB_FRESH_SECONDS:
            if silent > SILENCE_SECONDS:
                f = dict(base, finding="silent", level="WARN",
                         detail="main thread silent %.0fs in phase %s (pid %s); last main progress %s"
                                % (silent, hb.get("phase"), pid, main_utc))
        elif procs is None:
            if sess not in ended_sessions:
                f = dict(base, finding="hb-stale-unknown", level="INFO",
                         detail="heartbeat of session %s (pid %s) stopped %.0fs ago and the process probe was "
                                "unavailable - cannot tell running from exited" % ((sess or "?")[:8], pid, age))
        elif _same_process(hb, procs):
            f = dict(base, finding="hb-stale-alive", level="WARN",
                     detail="pid %s (same process) is running but its heartbeat stopped %.0fs ago (phase %s): "
                            "whole-process suspension, stopped watchdog thread, blocked disk, debugger or sleep "
                            "- cause not established; last main progress %s" % (pid, age, hb.get("phase"), main_utc))
        elif sess in intent_only and sess not in complete:
            f = dict(base, finding="shutdown-incomplete", level="INFO",
                     detail="session %s (pid %s) wrote a shutdown INTENT but no shutdown-complete row: the drain or "
                            "the log archive did not finish before the process ended" % ((sess or "?")[:8], pid))
        elif sess not in ended_sessions:
            f = dict(base, finding="exited-without-shutdown", level="INFO",
                     detail="session %s (pid %s) ended WITHOUT a shutdown row - crash or kill; its record ends at "
                            "the main thread's last progress %s (watchdog last wrote %s), phase %s" % (
                                (sess or "?")[:8], pid, main_utc, wd_utc, hb.get("phase")))
        if f is None:
            continue
        key = (sess, f["finding"])
        current.add(key)
        prev = last.get(key)
        if prev is None or prev.get("state") == "ended":
            f["state"], f["persist"] = "open", True
        elif f["finding"] in ("exited-without-shutdown", "shutdown-incomplete"):
            f["state"], f["persist"] = "final", False
        else:
            prev_t = _epoch(prev.get("utc"))
            f["state"] = "update"
            f["persist"] = prev_t is None or now - prev_t >= OBSERVER_UPDATE_SECONDS
        f["new"] = f["persist"]           # back-compat name
        out.append(f)
    for key, prev in last.items():
        if key in current or prev.get("state") == "ended" or prev.get("finding") in ("exited-without-shutdown",
                                                                                     "shutdown-incomplete"):
            continue
        out.append({"session": key[0], "pid": prev.get("pid"), "finding": key[1], "state": "ended",
                    "persist": True, "new": True, "level": "INFO",
                    "detail": "%s on session %s no longer holds" % (key[1], (key[0] or "?")[:8])})
    return out


def record_observation(finding, directory=None):
    """Append one observer finding to observer.jsonl in the record dir (read back by read_record)."""
    d = directory or record_dir()
    row = {"kind": "observer", "utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
           **{k: v for k, v in finding.items() if k not in ("level", "new", "persist") and not k.startswith("_")}}
    with open(os.path.join(d, "observer.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")


def preserve_prev_log(prev_path=None, archive_dir=None):
    """MUST 12: copy Player-prev.log into the archive BEFORE another launch can rotate it away, from OUTSIDE
    the game (belt_watchdog runs this every pass; the companion can only do it after registration, which
    follows a long play-data load). Same naming rule as JawaBenchTpsWriter.ArchiveLogNow:
    Player-prev_<mtimeUtc>_<sha256[:12]>.log, and any existing *_<sha12>.log means it is already kept.
    Returns the new archive path, or None (absent, or already archived)."""
    import hashlib
    import shutil
    if prev_path is None:
        try:
            from game_paths import PLAYER_LOG
            prev_path = os.path.join(os.path.dirname(PLAYER_LOG), "Player-prev.log")
        except Exception:                                       # noqa: BLE001
            return None
    archive_dir = archive_dir or os.path.join(record_dir(), "logs")
    if not os.path.isfile(prev_path):
        return None
    os.makedirs(archive_dir, exist_ok=True)

    def kept(tag):
        return any(n.endswith("_%s.log" % tag) for n in os.listdir(archive_dir))

    # hash read-only first: this runs every 2 min and every watchdog pass, and a log already kept must not
    # cost a full copy written and deleted again (review 2026-10-26)
    h = hashlib.sha256()
    with open(prev_path, "rb") as src:
        for chunk in iter(lambda: src.read(1 << 16), b""):
            h.update(chunk)
    if kept(h.hexdigest()[:12]):
        return None
    tmp = os.path.join(archive_dir, ".archiving_%d.tmp" % os.getpid())
    h = hashlib.sha256()                                        # the copy's own hash names it, in case
    mtime = os.path.getmtime(prev_path)                         # the game rotated the log in between
    with open(prev_path, "rb") as src, open(tmp, "wb") as dst:
        for chunk in iter(lambda: src.read(1 << 16), b""):
            h.update(chunk)
            dst.write(chunk)
    tag = h.hexdigest()[:12]
    if kept(tag):
        os.remove(tmp)
        return None
    out = os.path.join(archive_dir, "Player-prev_%s_%s.log" % (time.strftime("%Y%m%dT%H%M%SZ", time.gmtime(mtime)), tag))
    shutil.move(tmp, out)
    return out


# ---------------------------------------------------------------- time arguments

def _tz(name):
    try:
        import zoneinfo
        return zoneinfo.ZoneInfo(name or DEFAULT_TZ)
    except Exception as e:                                      # noqa: BLE001
        raise ValueError("time zone %r unavailable (%s); on Windows python install the tzdata package, or give "
                         "times with an explicit offset (2026-10-09T15:00-07:00)" % (name or DEFAULT_TZ, e))


def _localize(naive, z, text):
    """Attach zone z to a naive wall time, REFUSING a DST-nonexistent or DST-ambiguous one (SHOULD 5)."""
    a, b = naive.replace(tzinfo=z, fold=0), naive.replace(tzinfo=z, fold=1)
    back = datetime.fromtimestamp(a.timestamp(), z).replace(tzinfo=None)
    if back != naive and datetime.fromtimestamp(b.timestamp(), z).replace(tzinfo=None) != naive:
        raise ValueError("%r is a nonexistent local time in %s (skipped by a DST change); give an explicit offset"
                         % (text, z.key))
    if a.utcoffset() != b.utcoffset():
        raise ValueError("%r is ambiguous in %s (it happens twice at a DST change); give an explicit offset, e.g. "
                         "%s or %s" % (text, z.key, a.isoformat(), b.isoformat()))
    return a


def parse_when(s, tz=None, now=None):
    """Epoch seconds for "2026-10-09 15:00[:SS]" / "yesterday 15:00" / "today 9:30" / "15:00" (local in tz),
    an ISO time with Z or an offset, or a bare epoch number."""
    s = s.strip()
    if re.fullmatch(r"\d{9,11}(\.\d+)?", s):
        return float(s)
    z = _tz(tz)
    m = re.fullmatch(r"(?:(today|yesterday)\s+)?(\d{1,2}):(\d{2})(?::(\d{2}))?", s, re.I)
    if m:
        base = datetime.fromtimestamp(time.time() if now is None else now, z).date()
        if (m.group(1) or "").lower() == "yesterday":
            base -= timedelta(days=1)
        dt = datetime(base.year, base.month, base.day, int(m.group(2)), int(m.group(3)), int(m.group(4) or 0))
        return _localize(dt, z, s).timestamp()
    iso = s.replace("Z", "+00:00")
    try:
        dt = datetime.fromisoformat(iso)
    except ValueError:
        raise ValueError("cannot read time %r (try '2026-10-09 15:00', 'yesterday 15:00' or an ISO time)" % s)
    if dt.tzinfo is None:
        dt = _localize(dt, z, s)
    return dt.timestamp()


def parse_span(s):
    m = re.fullmatch(r"(\d+(?:\.\d+)?)\s*([smhd]?)", s.strip())
    if not m:
        raise ValueError("cannot read span %r (e.g. 10m, 90s, 2h)" % s)
    return float(m.group(1)) * {"": 1, "s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2)]


# ---------------------------------------------------------------- judgement

def _samples(rows):
    return [r for r in rows if r.get("kind") == "sample"]


def mark_seq_gaps(rows):
    """r['_seqGap'] = True where the writer's seq does not follow the previous row of the SAME session in this
    list: rows were dropped (wdrop) or are missing. read_record marks the whole on-disk stream, so a later
    time-filtered selection keeps the marks it had; returns the number of missing seq numbers."""
    last, missing = {}, 0
    for r in rows:
        seq = r.get("seq")
        if not isinstance(seq, int) or isinstance(seq, bool):
            r["_seqGap"] = False
            continue
        sess = r.get("session") or "?"
        gap = sess in last and seq != last[sess] + 1
        if gap and seq > last[sess]:
            missing += seq - last[sess] - 1
        r["_seqGap"] = gap
        last[sess] = max(seq, last.get(sess, seq))
    return missing


BREAKS_STREAK = ("game", "menu", "error", "silence", "resumed", "shutdown", "session")
MONO_TOLERANCE_S = 0.5


def contiguous(prev, cur):
    """cur DIRECTLY follows prev (MUST 7): same session, same game, and - when both carry explicit window
    boundaries - cur starts where prev ended (within MONO_TOLERANCE_S); legacy rows without boundaries
    may differ by at most one second of slack. One whole missing window is a break."""
    if prev is None or (prev.get("session") or "?") != (cur.get("session") or "?"):
        return False
    if prev.get("game") != cur.get("game"):
        return False
    pe, cs = _num(prev.get("monoEnd")), _num(cur.get("monoStart"))
    if pe is not None and cs is not None:
        return -MONO_TOLERANCE_S <= cs - pe <= MONO_TOLERANCE_S
    for r in (prev, cur):
        if "_t0" not in r:
            place(r)
    return -1.0 <= cur["_t0"] - prev["_t"] <= 1.0


def sustained_from_rows(rows):
    """Sustained over the trailing UNBROKEN streak of run windows. Breaks: a non-run window, a new session
    or game, a coverage hole, a lifecycle/error/silence row in between, or a gap in the writer's seq
    (rows dropped). Ratios and dReal are judged as stored (3 decimals), the same values the C# streak uses."""
    if rows and not any("_seqGap" in r for r in rows):
        mark_seq_gaps(rows)
    streak, prev = [], None
    for r in rows:
        if "_t" not in r:
            place(r)
        if r.get("_seqGap"):
            streak, prev = [], None
        k = r.get("kind")
        if k in BREAKS_STREAK:
            streak, prev = [], None
            continue
        if k != "sample":
            continue
        if not contiguous(prev, r):
            streak = []
        if r.get("state") == STATE_RUN and _num(r.get("ratio")) is not None:
            d = _num(r.get("dReal"))
            streak.append((float(r["ratio"]), d if d is not None else CADENCE_SECONDS))    # first-build rows carry no dReal
        else:
            streak = []
        prev = r
    return sustained(streak)


def by_target(samples):
    out = {}
    for s in samples:
        if s.get("state") != STATE_RUN or not isinstance(s.get("ratio"), (int, float)):
            continue
        k = "%.0f" % float(s.get("target") or 0)
        out.setdefault(k, {"n": 0, "tps": [], "ratio": []})
        out[k]["n"] += 1
        out[k]["tps"].append(float(s.get("tps") or 0))
        out[k]["ratio"].append(float(s["ratio"]))
    return {k: {"n": v["n"], "tpsMedian": median(v["tps"]), "ratioMedian": median(v["ratio"]),
                "ratioMin": min(v["ratio"])} for k, v in out.items()}


def _by_session(rows):
    out = {}
    for r in rows:
        out.setdefault(r.get("session") or "?", []).append(r)
    return out


def _summarise_one(rows, now, window_s, writer):
    for r in rows:
        if "_t" not in r:
            place(r)
    samples = _samples(rows)
    recent = [s for s in samples if s["_t"] >= now - window_s]
    newest = max((s["_t"] for s in samples), default=None)
    run = [s for s in recent if s.get("state") == STATE_RUN and _num(s.get("ratio")) is not None]
    ratios = [float(s["ratio"]) for s in run]
    fps_vals = [float(s["fps"]) for s in recent if _num(s.get("fps")) is not None]
    last = max(samples, key=lambda r: r["_t"]) if samples else {}
    w = dict(writer or {})
    for k in ("werr", "wdrop"):
        if k not in w and _num(last.get(k)) is not None:
            w[k] = last[k]
    if newest is None:
        coverage = "MISSING"
    elif now - newest > STALE_SECONDS:
        coverage = "STALE"
    else:
        coverage = "FRESH"
    states = {}
    for s in recent:
        states[s.get("state")] = states.get(s.get("state"), 0) + 1
    inc = [r for r in rows if r.get("kind") == "incident" and r["_t"] >= now - window_s]
    in_window = [r for r in rows if r["_t"] >= now - window_s]
    return {
        "session": (rows[0].get("session") or "?") if rows else None,
        "windowS": window_s,
        "coverage": coverage,
        "writer": w,
        "samples": len(recent),
        "run": len(run),
        "states": states,
        "incidents": len(inc),
        "stalls": sum(1 for r in inc if r.get("type") == STATE_STALL),
        "stallMaxS": max((_num(r.get("unexplainedS")) or _num(r.get("gapS")) or 0.0 for r in inc
                          if r.get("type") == STATE_STALL), default=None),
        "newestAgeS": (now - newest) if newest is not None else None,
        "ratioMedian": median(ratios),
        "ratioMin": min(ratios) if ratios else None,
        "fpsMedian": median(fps_vals),
        "fpsMin": min(fps_vals) if fps_vals else None,
        "byTarget": by_target(recent),
        "speed": max(recent, key=lambda r: r["_t"]).get("speed") if recent else None,
        "gapMaxMs": max((float(_num(s.get("gapMaxMs")) or _num(s.get("frameMaxMs")) or 0) for s in recent), default=None),
        "sustained": sustained_from_rows(in_window),
    }


def summarise(rows, now=None, window_s=300, writer=None):
    """Coverage and performance over the last window_s, PER SESSION (MUST 8): each game process is analysed
    on its own rows; the returned summary is the session with the newest window (ties: latest), and
    `sessions` lists every session's own coverage/sustained. Pure: selftested on fixtures."""
    now = time.time() if now is None else now
    for r in rows:
        if "_t" not in r:
            place(r)
    per = [_summarise_one(rs, now, window_s, writer) for rs in _by_session(rows).values()]
    with_samples = [p for p in per if p["newestAgeS"] is not None]
    if not with_samples:
        base = _summarise_one([], now, window_s, writer)
        base["sessions"] = []
        return base
    # ties on newest age: the LATEST-started session (with_samples is in start order; min() keeps the first)
    primary = min(reversed(with_samples), key=lambda p: p["newestAgeS"])
    out = dict(primary)
    out["sessions"] = [{k: p[k] for k in ("session", "coverage", "newestAgeS", "samples", "run", "sustained",
                                           "incidents")} for p in sorted(with_samples, key=lambda p: p["newestAgeS"])]
    out["others"] = [p for p in with_samples if p is not primary]
    return out


def _span_label(seconds):
    """'5m' for 300, '90s' for 90: the window the summary was taken over, as --window set it."""
    seconds = int(seconds)
    return "%dm" % (seconds // 60) if seconds and seconds % 60 == 0 else "%ds" % seconds


def verdict(summary):
    """(level, detail) for belt_watchdog. COVERAGE (MISSING/STALE/ERROR) is reported apart from
    PERFORMANCE (SUSTAINED LOW/HIGH); a stale record never yields a performance WARN, and the line never
    escalates the watchdog's overall verdict. Levels: OK / INFO / WARN / UNKNOWN."""
    s = summary
    werr = (s.get("writer") or {}).get("werr") or 0
    err = ""
    if werr:
        err = "; coverage ERROR: writer reported %d write errors%s" % (
            werr, (" (%s)" % s["writer"]["lastError"]) if s["writer"].get("lastError") else "")
    if s["coverage"] == "MISSING":
        return "UNKNOWN", "coverage MISSING: no TPS record on disk (sampler never started, or the companion " \
                          "is not deployed)" + err
    if s["coverage"] == "STALE":
        return "INFO", "coverage STALE: newest window %ds ago (game down, at the menu, or the sampler stopped) - " \
                       "not a performance verdict%s" % (s["newestAgeS"], err)
    if not s["run"]:
        st = (" ; %d stall%s, worst %.0fs" % (s["stalls"], "" if s["stalls"] == 1 else "s", s.get("stallMaxS") or 0)) \
            if s.get("stalls") else ""
        return "INFO", "%d windows in %s, none judged (%s)%s%s" % (
            s["samples"], _span_label(s.get("windowS", 300)), ", ".join("%s %d" % kv for kv in sorted(s["states"].items(), key=str)), st, err)
    tg = ", ".join("target %s: tps %.0f ratio %.2f (n %d)" % (k, v["tpsMedian"], v["ratioMedian"], v["n"])
                   for k, v in sorted(s["byTarget"].items(), key=lambda kv: float(kv[0])))
    stalls = ""
    if s.get("stalls"):
        stalls = " (%d stall%s, worst %.0fs unexplained)" % (s["stalls"], "" if s["stalls"] == 1 else "s",
                                                             s.get("stallMaxS") or 0)
    fps_s = ("; fps median %.1f" % s["fpsMedian"]) if _num(s.get("fpsMedian")) is not None else ""
    body = "ratio median %.2f (min %.2f) over %d run windows; %s%s; %d incidents%s; gapMax %.0fms%s" % (
        s["ratioMedian"], s["ratioMin"], s["run"], tg, fps_s, s["incidents"], stalls, s["gapMaxMs"] or 0, err)
    others = [o for o in (s.get("others") or []) if o["coverage"] == "FRESH"]
    if others:
        body += "; %d other live session(s): %s" % (len(others), ", ".join(
            "%s sustained %s" % ((o["session"] or "?")[:8], o["sustained"]) for o in others))
        if s["sustained"] not in ("low", "high"):
            for o in others:
                if o["sustained"] in ("low", "high"):
                    return "WARN", "SUSTAINED %s TPS in session %s: %s" % (o["sustained"].upper(), (o["session"] or "?")[:8], body)
    if s["sustained"] == "low":
        return "WARN", "SUSTAINED LOW TPS (<%.0f%% of target for %.0f contiguous seconds): %s" % (
            LOW_RATIO * 100, SUSTAINED_SECONDS, body)
    if s["sustained"] == "high":
        return "WARN", "SUSTAINED HIGH TPS (>%.0f%% of target for %.0f contiguous seconds): %s" % (
            HIGH_RATIO * 100, SUSTAINED_SECONDS, body)
    rm = _num(s.get("ratioMedian"))
    if rm is not None and rm < VERDICT_LOW_RATIO:
        return "WARN", "LOW TPS (ratio median %.2f < %.2f of target): %s" % (rm, VERDICT_LOW_RATIO, body)
    for o in others:
        orm = _num(o.get("ratioMedian"))
        if orm is not None and orm < VERDICT_LOW_RATIO:
            return "WARN", "LOW TPS in session %s (ratio median %.2f < %.2f of target): %s" % (
                (o["session"] or "?")[:8], orm, VERDICT_LOW_RATIO, body)
    return "OK", body


# ---------------------------------------------------------------- timelines

def sessions(rows):
    out = {}
    for r in rows:
        s = r.get("session") or "?"
        e = out.setdefault(s, {"session": s, "first": r["_t"], "last": r["_t"], "samples": 0, "incidents": 0,
                               "pid": None, "events": []})
        e["first"], e["last"] = min(e["first"], r["_t"]), max(e["last"], r["_t"])
        k = r.get("kind")
        if k == "sample":
            e["samples"] += 1
        elif k == "incident":
            e["incidents"] += 1
        elif k in ("session", "shutdown", "game", "menu", "error", "silence"):
            e["events"].append(k)
        if r.get("pid"):
            e["pid"] = r["pid"]
    return sorted(out.values(), key=lambda e: e["first"])


def select_session(rows, prefix):
    if not prefix:
        return rows
    return [r for r in rows if (r.get("session") or "").startswith(prefix)]


def timeline(rows, t0, t1):
    """Rows overlapping [t0, t1], merged CHRONOLOGICALLY for display; coverage holes, streaks and per-target
    ratios are computed per session and only then merged (MUST 8)."""
    sel = []
    for r in rows:
        if "_t0" not in r:
            place(r)
        if r["_t"] >= t0 and r["_t0"] <= t1:
            sel.append(r)
    holes = []
    per = _by_session(sel)
    for sess, rs in per.items():
        prev = None
        for r in _samples(rs):
            if prev is not None and not contiguous(prev, r) and r["_t0"] > prev["_t"]:
                holes.append({"from": prev["_t"], "to": r["_t0"], "sameSession": True, "session": sess})
            prev = r
    # outside every session: where NO session has a window
    ivs = sorted((r["_t0"], r["_t"]) for r in _samples(sel))
    cur = t0
    for a0, a1 in ivs:
        if a0 > cur + CADENCE_SECONDS:
            holes.append({"from": cur, "to": a0, "sameSession": False})
        cur = max(cur, a1)
    if cur < t1 - 2 * CADENCE_SECONDS:
        holes.append({"from": cur, "to": t1, "sameSession": False})
    holes.sort(key=lambda h: h["from"])
    sel.sort(key=lambda r: (r["_t"], r.get("session") or "", r.get("seq") if isinstance(r.get("seq"), int) else 0))
    ss = _samples(sel)
    sus = {sess: sustained_from_rows(rs) for sess, rs in per.items()}
    worst = "low" if "low" in sus.values() else "high" if "high" in sus.values() else \
        "ok" if "ok" in sus.values() else "unknown"
    return {"from": t0, "to": t1, "rows": sel, "holes": holes,
            "incidents": sum(1 for r in sel if r.get("kind") in ("incident", "silence")),
            "byTarget": by_target(ss), "sustained": worst, "sustainedBySession": sus,
            "states": {k: sum(1 for s in ss if s.get("state") == k) for k in sorted({s.get("state") for s in ss})}}


def _local(ep, tz):
    """Local wall time WITH its UTC offset and zone (SHOULD 5): two instants never print alike across DST."""
    d = datetime.fromtimestamp(ep, _tz(tz))
    off = d.strftime("%z")
    return d.strftime("%Y-%m-%d %H:%M:%S") + " %s:%s %s" % (off[:3], off[3:], d.tzname())


def render_row(r, tz):
    t = _local(r["_t"], tz)
    k = r.get("kind")
    if k == "sample":
        return "%s  %-9s %-9s ratio %-6s tps %-7s wall %-7s target %-5s fps %-5s sim %-5s gapMax %sms%s" % (
            t, r.get("state"), r.get("speed"), r.get("ratio"), r.get("tps"), r.get("tpsWall", r.get("tps")),
            r.get("target"), r.get("fps"), r.get("simShare", "-"), r.get("gapMaxMs", r.get("frameMaxMs")),
            ("  top " + r["top"]) if r.get("top") else "")
    if k == "incident":
        blocked = r.get("quietPhase")
        return "%s  INCIDENT %-9s %ss (unexplained %ss) %s(recovered in %s) speed %s mult %s->%s heap %s" % (
            t, r.get("type") or r.get("kindDetail") or r.get("gapKind"), r.get("gapS"), r.get("unexplainedS"),
            ("blocked in %s " % blocked.split("@")[0]) if isinstance(blocked, str) and blocked else "",
            r.get("phase"), r.get("speed"), r.get("mult"), r.get("multAfter", r.get("mult")), r.get("heapMB"))
    if k == "silence":
        return "%s  SILENCE  main thread silent %ss, phase %s (watchdog thread)" % (t, r.get("silentS"), r.get("phase"))
    return "%s  %-8s %s" % (t, (k or "?").upper(), json.dumps({kk: v for kk, v in r.items()
                                                              if not kk.startswith("_") and kk not in ("utc", "kind")}))


def render_timeline(tl, tz):
    out = ["timeline %s .. %s (%s)" % (_local(tl["from"], tz), _local(tl["to"], tz), tz or DEFAULT_TZ)]
    holes = list(tl["holes"])
    for r in tl["rows"]:
        while holes and holes[0]["from"] <= r.get("_t0", r["_t"]) and holes[0]["to"] <= r["_t"]:
            h = holes.pop(0)
            out.append("%s  -- NO COVERAGE for %ds%s --" % (_local(h["from"], tz), h["to"] - h["from"],
                                                            " (same session: sampler gap)" if h["sameSession"] else ""))
        out.append(render_row(r, tz))
    for h in holes:
        out.append("%s  -- NO COVERAGE for %ds --" % (_local(h["from"], tz), h["to"] - h["from"]))
    tg = ", ".join("target %s: ratio median %.2f min %.2f (n %d)" % (k, v["ratioMedian"], v["ratioMin"], v["n"])
                   for k, v in sorted(tl["byTarget"].items(), key=lambda kv: float(kv[0])))
    out.append("windows %s; incidents %d; sustained %s; %s" % (
        ", ".join("%s %d" % kv for kv in tl["states"].items()) or "none", tl["incidents"], tl["sustained"], tg or "no run windows"))
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--at", help="centre time (local in --tz unless it carries a zone)")
    ap.add_argument("--span", default="10m", help="with --at: this much either side (default 10m)")
    ap.add_argument("--since", help="timeline start")
    ap.add_argument("--until", help="timeline end (default now)")
    ap.add_argument("--tz", default=DEFAULT_TZ, help="zone for times you type and times printed (default %(default)s)")
    ap.add_argument("--session", help="only this session (id prefix)")
    ap.add_argument("--sessions", action="store_true", help="list sessions on disk")
    ap.add_argument("--last", type=int, default=0, help="also print the last N rows")
    ap.add_argument("--window", type=int, default=300, help="verdict window in seconds (default 300)")
    ap.add_argument("--dir", default=None, help="record directory (default: the game's SaveData JawaBench/tps)")
    ap.add_argument("--game", default=None, help="ArchBig, ArchSmall, Steve1 or Steve2: that game's record (another "
                    "machine's is the copy the telemetry pull keeps, at most about a minute old)")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--recent", action="store_true", help="verdict only: read just the segments written within the "
                    "window (+%d s); the counts then cover those segments" % TPS_RECENT_SLACK_S)
    a = ap.parse_args(argv)
    if a.game and a.dir:
        print("tps_record: --game and --dir both name a record; give one", file=sys.stderr)
        return 2
    if a.game:
        a.dir, rc = game_record(a.game)
        if rc:
            return rc
    if a.recent and (a.at or a.since or a.sessions):
        print("tps_record: --recent reads only the verdict window; it does not go with --at, --since or --sessions",
              file=sys.stderr)
        return 2
    rec = read_record(a.dir, recent_s=(a.window + TPS_RECENT_SLACK_S) if a.recent else None)
    rows = select_session(rec["rows"], a.session)
    health = ("%d rows on disk in %d files; %d malformed, %d invalid, %d future, %d vanished mid-read, %d replayed, "
              "%d conflicting duplicates, %d seq missing [%s]") % (
        len(rec["rows"]), rec["files"], rec["malformed"], rec["invalid"], rec["future"], rec["vanished"],
        rec["replayed"], rec["conflicts"], rec.get("seqMissing", 0), rec["dir"])
    if a.sessions:
        ss = sessions(rows)
        if a.json:
            print(json.dumps(ss, indent=1))
        else:
            for e in ss:
                print("%s  %s .. %s  pid %s  %d windows  %d incidents  %s" % (
                    e["session"], _local(e["first"], a.tz), _local(e["last"], a.tz), e["pid"], e["samples"],
                    e["incidents"], ",".join(sorted(set(e["events"])))))
            print(health)
        return 0
    if a.at or a.since:
        try:
            if a.at:
                c, h = parse_when(a.at, a.tz), parse_span(a.span)
                t0, t1 = c - h, c + h
            else:
                t0 = parse_when(a.since, a.tz)
                t1 = parse_when(a.until, a.tz) if a.until else time.time()
        except ValueError as e:
            print("tps_record: %s" % e, file=sys.stderr)
            return 2
        tl = timeline(rows, t0, t1)
        if a.json:
            print(json.dumps({k: v for k, v in tl.items() if k != "rows"} | {
                "rows": [{k: v for k, v in r.items() if not k.startswith("_")} for r in tl["rows"]]}, indent=1))
        else:
            print(render_timeline(tl, a.tz))
            print(health)
        return 0
    s = summarise(rows, window_s=a.window)
    level, detail = verdict(s)
    if a.json:
        print(json.dumps({"record": {k: v for k, v in rec.items() if k != "rows"}, "summary": s, "level": level,
                          "detail": detail,
                          "last": [{k: v for k, v in r.items() if not k.startswith("_")} for r in rows[-a.last:]]
                          if a.last else []}, indent=1))
        return 0
    for r in (rows[-a.last:] if a.last else []):
        print(render_row(r, a.tz))
    print("%s tps: %s" % (level, detail))
    print(health)
    return 0


if __name__ == "__main__":
    sys.exit(main())
