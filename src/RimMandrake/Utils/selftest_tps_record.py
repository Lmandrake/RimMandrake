#!/usr/bin/env python3
"""Offline selftest of the TPS record (BRIDGE_TPS_CAPTURE_FIXES_1 criteria C1 and C2).

    python3 src/RimMandrake/Utils/selftest_tps_record.py            Python checks + C# parity
    python3 src/RimMandrake/Utils/selftest_tps_record.py --no-cs    Python checks only

1. C1 - the window accumulator replayed over synthetic FRAME TRACES that mimic the engine
   (TickManagerUpdate credits the frame's real time only when unpaused, ticks at the multiplier
   it reads that frame, caps at 2 x mult per frame): healthy play, a partial pause, a Superfast
   12x/6x flip, a forced-normal change inside the tick loop, an autosave long event, a recovered
   90 s stall, a stall while paused, and genuinely slow ticking. Hand-worked expectations.
2. C2 - the reader: --at/--tz, --since/--until, concurrent segment rotation, future timestamps,
   malformed rows, stale vs performance verdicts, contiguous sustained warnings.
3. The PRODUCTION C# (JawaBenchTpsMath.cs) built on Windows via winbuild staging into
   bridgetools/TpsMathSelfTest and fed the same traces and vectors: every answer must match the
   Python port line for line, constants included. Without dotnet.exe this half FAILS loudly
   (exit 1) rather than passing on half the evidence; --no-cs accepts Python-only explicitly.
4. The sampler's WIRING (TPS_VERDICT_FIX_SIX_SECONDS_NOT_THIRTY): JawaBenchTpsSampler.cs needs Verse, so it cannot join
   the harness whole. sampler_seam() cuts Emit's ring/streak block, the Report read and the sustained expression out of
   its TEXT, verbatim, into a generated unit (SamplerWiring) built with the harness and driven by real frames through the
   production accumulator: reword the sampler and the extraction goes red; rewire it and the unit does. Never a copy.
   --mutants proves that: each SAMPLER_MUTANTS entry rebuilds the unit from broken TEXT (no tree file moves) and must go red.
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, HERE)
import tps_record as T  # noqa: E402

FAILS = []


def check(cond, msg):
    if not cond:
        FAILS.append(msg)


# ---- frame traces (C1) ------------------------------------------------------------------------

def num(x):
    """A number as the trace line carries it; both sides parse the same string."""
    return ("%.6f" % x).rstrip("0").rstrip(".") if isinstance(x, float) else str(x)


class Sim:
    """A crude engine: frames of `fps`, ticks = 60 x mult x credited time x factor, capped at 2 x mult."""
    def __init__(self, fps=60.0):
        self.t, self.ticks, self.fps, self.rows = 0.0, 0, fps, []
        self.debt = 0.0

    def frame(self, dt, paused, mult, factor=1.0, explained=0.0, mult_after=None, sim=0.002):
        self.t += dt
        before = self.ticks
        if not paused:
            self.debt += 60.0 * mult * min(dt, 1.0 / 3.0) * factor  # Unity clamps deltaTime
            n = min(int(self.debt + 1e-9), int(2 * mult))
            self.debt = 0.0 if n == int(2 * mult) else self.debt - n
            self.ticks += n
        self.rows.append((round(self.t, 6), 1 if paused else 0, mult, before, explained,
                          mult if mult_after is None else mult_after, self.ticks, sim))

    def run(self, seconds, paused=False, mult=1, factor=1.0):
        for _ in range(int(round(seconds * self.fps))):
            self.frame(1.0 / self.fps, paused, mult, factor)


def traces():
    out = {}
    s = Sim(); s.run(12.05); out["healthy1"] = s.rows
    s = Sim(); s.run(1.5); s.run(2.0, paused=True); s.run(2.0); s.run(0.2); out["partialpause"] = s.rows
    s = Sim(fps=30); s.run(3.0, mult=12); s.run(2.5, mult=6); s.run(0.2, mult=6); out["superflip"] = s.rows
    s = Sim(); s.run(2.0, mult=6); s.frame(1 / 60, False, 6, mult_after=1); s.run(3.2, mult=1); out["forcednormal"] = s.rows
    s = Sim()
    for _ in range(160):   # forced normal flips inside the tick loop every frame: ambiguous -> mixed
        s.frame(1 / 60, False, 6, mult_after=1); s.frame(1 / 60, False, 1, mult_after=6)
    s.run(0.2, mult=6); out["flipflop"] = s.rows
    s = Sim(); s.run(1.0); s.frame(12.0, False, 1, explained=12.0); s.run(5.2); out["autosave"] = s.rows
    s = Sim(); s.run(1.0, mult=3); s.frame(90.0, False, 3); s.run(5.2, mult=3); out["stall90"] = s.rows
    s = Sim(); s.run(1.0, paused=True); s.frame(15.0, True, 1); s.run(1.0, paused=True); out["pausedstall"] = s.rows
    s = Sim(); s.run(10.1, mult=3, factor=0.5); out["slow"] = s.rows
    # MUST 5: a 90 s unexplained gap ACROSS a speed change (1x before, 3x after) must stay in expected ticks
    s = Sim(); s.run(1.0, mult=1); s.frame(90.0, False, 3); s.run(5.2, mult=3); out["stallflip"] = s.rows
    # ... and across a pause -> run change
    s = Sim(); s.run(1.0, paused=True); s.frame(90.0, False, 1); s.run(5.2); out["stallunpause"] = s.rows
    # MUST 3: a 40 s CURRENT invocation (DoSingleTick) at the cadence boundary: the next prefix is 40 s later
    s = Sim(); s.run(5.0); s.frame(1 / 60, False, 1, sim=40.0); s.frame(40.0 + 1 / 60, False, 1); s.run(5.2)
    out["longtick"] = s.rows
    # MUST 3/34: the tick counter goes BACKWARDS (a new game under the same accumulator)
    s = Sim(); s.run(3.0); s.ticks = 10; s.run(3.0); s.run(0.2); out["tickreset"] = s.rows
    return out


def replay_py(rows):
    acc, lines = T.FrameAccumulator(), []
    for r in rows:
        f = [float(num(x)) if i in (0, 2, 4, 5, 7) else int(x) for i, x in enumerate(r)]
        g = acc.pre(f[0], bool(f[1]), f[2], f[3], f[4])
        if g is not None:
            lines.append('G "type":"%s",' % T.gap_kind(g) + T.gap_fields(g))
        w = acc.take_closed()
        if w is not None:
            lines.append("W " + T.window_fields(w))
        acc.post(f[5], f[6], f[7])
    return lines


def parse(line):
    return json.loads("{" + line[2:] + "}")


def trace_checks(tr):
    res = {k: replay_py(v) for k, v in tr.items()}
    W = lambda k: [parse(x) for x in res[k] if x.startswith("W ")]  # noqa: E731
    G = lambda k: [parse(x) for x in res[k] if x.startswith("G ")]  # noqa: E731

    w = W("healthy1")
    check(len(w) == 2 and all(x["state"] == "run" and abs(x["ratio"] - 1) < 0.02 for x in w), "healthy speed 1: %r" % w)
    w = W("partialpause")[0]
    check(w["state"] == "run" and abs(w["ratio"] - 1) < 0.03 and 0.3 < w["pausedFrac"] < 0.45,
          "a 40%% partial pause must not read slow (old model: ratio ~0.6): %r" % w)
    w = W("superflip")[0]
    check(w["state"] == "run" and abs(w["ratio"] - 1) < 0.03 and w["multMin"] == 6 and w["multMax"] == 12,
          "Superfast 12x->6x integrated per frame, ratio ~1: %r" % w)
    w = W("forcednormal")[0]
    check(w["ambigS"] > 0 and w["state"] == "run", "one mid-loop multiplier change is flagged, not judged mixed: %r" % w)
    w = W("flipflop")[0]
    check(w["state"] == "mixed", "repeated mid-loop flips -> mixed, never judged: %r" % w)
    g, w = G("autosave"), W("autosave")
    check(len(g) == 1 and g[0]["type"] == "longevent" and g[0]["gapS"] == 12, "autosave gap is a longevent incident: %r" % g)
    check(w and w[0]["state"] == "longevent" and w[0]["explainedS"] == 12, "autosave window is longevent: %r" % w)
    check(len(w) > 1 and w[1]["state"] == "run" and abs(w[1]["ratio"] - 1) < 0.03, "after the save, healthy again: %r" % w)
    g, w = G("stall90"), W("stall90")
    check(len(g) == 1 and g[0]["type"] == "stall" and g[0]["unexplainedS"] == 90, "90 s stall is an incident: %r" % g)
    check(w and w[0]["state"] == "stall" and w[0]["dReal"] > 90 and w[0]["ratio"] < 0.05,
          "90 s stall window is KEPT (no 60 s discard) and never subtracted from expected: %r" % w)
    g, w = G("pausedstall"), W("pausedstall")
    check(len(g) == 1 and g[0]["type"] == "stall" and g[0]["pausedAfter"] is True and w and w[0]["state"] == "stall",
          "a freeze while paused is still a stall incident: %r %r" % (g, w))
    w = W("slow")
    check(w and all(x["state"] == "run" and abs(x["ratio"] - 0.5) < 0.05 for x in w), "half-speed ticking -> 0.5: %r" % w)
    w = W("longtick")
    check(w and all(x["simShare"] <= 1.0 for x in w),
          "MUST 3: tick work is placed in the window whose real time contains it (simShare <= 1): %r"
          % [(x["state"], x["dReal"], x["simMs"], x["simShare"]) for x in w])
    check(any(x["dReal"] > 40 and x["simMs"] >= 40000 for x in w),
          "MUST 3: the 40 s tick and the 40 s gap it caused are in the SAME window: %r"
          % [(x["state"], x["dReal"], x["simMs"]) for x in w])
    for k in ("healthy1", "longtick", "autosave"):
        ws = W(k)
        check(all("monoStart" in x and "monoEnd" in x and abs(x["monoEnd"] - x["monoStart"] - x["dReal"]) < 0.002
                  for x in ws), "MUST 3: every window carries its explicit [monoStart, monoEnd] (%s): %r" % (k, ws[:1]))
        check(all(abs(b.get("monoStart", -9) - a.get("monoEnd", 9)) < 1e-6 for a, b in zip(ws, ws[1:])),
              "MUST 3: consecutive windows abut exactly (%s)" % k)
    ws, fr = W("healthy1"), tr["healthy1"]
    end = [f for f in fr if ws and abs(f[0] - ws[-1].get("monoEnd", -1)) < 0.0006]
    check(ws and abs(ws[0].get("monoStart", -1) - fr[0][0]) < 0.0006 and end
          and sum(x["dTicks"] for x in ws) == end[0][3] - fr[0][3],
          "MUST 3/6: windows start at the first observed prefix and count every tick from there to the last "
          "boundary, first frame included: %r" % [(x.get("monoStart"), x["dTicks"]) for x in ws])
    w = W("tickreset")
    check(any(x.get("tickReset") for x in w) and all(x["dTicks"] >= 0 for x in w),
          "MUST 3: a tick counter that goes backwards is flagged tickReset, never a silent clamp: %r"
          % [(x["dTicks"], x.get("tickReset")) for x in w])
    w = W("stallflip")
    check(w and w[0]["state"] == "stall" and w[0]["runS"] > 90 and w[0]["ratio"] is not None and w[0]["ratio"] < 0.05
          and w[0].get("expectedLo") is not None and w[0]["expectedLo"] <= w[0]["expected"],
          "MUST 5: a 90 s gap across a speed change stays in expected ticks (ratio < 0.05, range lo..hi): %r" % w[:1])
    w = W("stallunpause")
    check(w and w[0]["state"] == "stall" and w[0]["ratio"] is not None and w[0]["ratio"] < 0.05
          and w[0].get("ratioHi") is None,
          "MUST 5: a 90 s gap across pause->run keeps the gap (expected hi), lo = 0 so ratioHi is null: %r" % w[:1])
    return res


# ---- scalar vectors ---------------------------------------------------------------------------
M_VECTORS = [[], [5], [3, 1, 2], [4, 1, 3, 2], [60, 59.5, 12, 61]]
def W5(*ratios):
    return [(r, 5.0) for r in ratios]
def W1(*ratios):
    return [(r, 1.0) for r in ratios]
S_VECTORS = [W5(*[0.5] * 5), W5(*[0.5] * 6), W5(1.0, *[0.4] * 6), W5(*[0.4] * 5, 0.9), W5(*[1.3] * 6), W5(*[1.0] * 8), W5(*[0.6] * 6),
             # the bug: six 1 s windows are 6 s, not 30
             W1(*[0.5] * 6), W1(*[1.3] * 6), W1(*[0.5] * 29), W1(*[0.5] * 30), W1(*[1.3] * 30), W1(*[0.5] * 29, 0.9),
             W5(1.0) + W1(*[0.5] * 30),     # the older ok window is outside the 30 s tail
             W5(*[0.5] * 3) + W1(*[0.5] * 15),      # the tier armed mid-streak
             [(0.5, 4.92)] * 6, [(0.5, 4.91)] * 6]  # the 0.5 s slack: 29.52 counts, 29.46 does not
S_EXPECT = ["unknown", "low", "low", "ok", "high", "ok", "ok",
            "unknown", "unknown", "unknown", "low", "high", "ok",
            "low", "low", "low", "unknown"]
# MUST 7: the sampler's streak is judged on the value the disk carries (3 decimals), so C# and the reader agree
Q_VECTORS = [W5(*[0.5996] * 6), W5(*[1.1504] * 6), W5(*[0.5994] * 6), [(0.5, 4.9166)] * 6]
R_VECTORS = [(0, 3_000_000), (2_097_000, 100), (2_097_100, 100), (2_097_152, 1), (10, 10)]
N_VECTORS = [(1_791_640_000, "0123456789abcdef0123456789abcdef", 4242, 0), (0, "ab", 1, 17)]
X_VECTORS = [  # (bytes, ageDays, session, pinned, active) ..., cap   (MUST 11)
    ([(100, 8.0, "a", 0, 0), (100, 1.0, "b", 0, 0), (100, 0.1, "c", 1, 1)], 10_000),
    ([(100, 9.0, "c", 1, 1), (100, 3.0, "b", 0, 0)], 10_000),
    ([(400, 3.0, "a", 0, 0), (400, 2.0, "b", 0, 0), (400, 1.0, "c", 0, 1), (400, 0.0, "c", 1, 1)], 1000),
    ([], 5),
    # two processes + an old bundle: C current (live + 2 closed), O another ACTIVE process, X inactive bundle
    ([(100, 0.0, "C", 1, 1), (100, 1.0, "C", 0, 1), (100, 2.0, "C", 0, 1), (100, 0.01, "O", 1, 1),
      (100, 3.0, "O", 1, 1), (100, 9.0, "X", 0, 0), (10, 8.5, "X", 0, 0), (10, 8.5, "X", 0, 0)], 250),
]


def const_line():
    return "K " + " ".join([
        T.F(T.CADENCE_SECONDS, 4), T.F(T.GAP_SECONDS, 4), T.F(T.EXPLAINED_SHARE, 4), T.F(T.TICKS_PER_SECOND_AT_SPEED1, 4),
        T.F(T.PAUSED_SHARE, 4), T.F(T.STALL_SHARE, 4), T.F(T.LONG_EVENT_SHARE, 4), T.F(T.MIXED_SHARE, 4),
        T.F(T.FRAME_BUDGET_SECONDS, 4), str(T.MAX_GAPS_PER_WINDOW), str(T.SEGMENT_BYTES), T.F(T.RETENTION_DAYS, 4),
        str(T.RETENTION_BYTES), str(T.LOG_RETENTION_BYTES), str(T.QUEUE_CAPACITY), T.F(T.SILENCE_SECONDS, 4),
        T.F(T.SILENCE_REPEAT_SECONDS, 4), T.F(T.RING_SECONDS, 4), str(T.RING_MAX_WINDOWS), T.F(T.SUSTAINED_SECONDS, 4), T.F(T.SUSTAINED_SLACK_SECONDS, 4), T.F(T.LOW_RATIO, 4),
        T.F(T.HIGH_RATIO, 4)])


def py_lines(tr, res):
    out = [const_line()]
    for k in tr:
        out.append("A " + k)
        out += res[k]
    out += ["M " + T.F(T.median(xs), 3) for xs in M_VECTORS]
    out += ["S " + T.sustained(xs) for xs in S_VECTORS]
    out += ["Q " + T.sustained([(float(T.F(r, 3)), float(T.F(d, 3))) for r, d in xs]) for xs in Q_VECTORS]
    out += ["R %d" % (1 if T.should_rotate(c, n) else 0) for c, n in R_VECTORS]
    out += ["N " + T.segment_name(*v) for v in N_VECTORS]
    for items, cap in X_VECTORS:
        d = T.plan_retention([i[0] for i in items], [i[1] for i in items], [i[2] for i in items],
                             [bool(i[3]) for i in items], [bool(i[4]) for i in items], cap)
        out.append("X " + ",".join(str(i) for i in d))
    return out


def cs_input(tr):
    rows = ["K"]
    for k, frames in tr.items():
        rows.append("A " + k)
        rows += ["F " + " ".join(num(x) for x in f) for f in frames]
    rows += ["M " + " ".join(str(x) for x in xs) for xs in M_VECTORS]
    rows += ["S " + " ".join("%s %s" % x for x in xs) for xs in S_VECTORS]
    rows += ["Q " + " ".join("%s %s" % x for x in xs) for xs in Q_VECTORS]
    rows += ["R %d %d" % v for v in R_VECTORS]
    rows += ["N %d %s %d %d" % v for v in N_VECTORS]
    rows += ["X " + " ".join("%d:%s:%s:%d:%d" % i for i in items) + " %d" % cap for items, cap in X_VECTORS]
    rows += ["U", "L"]   # L: the real watchdog Loop writes the stall dump (BRIDGE_STALL_DIAGNOSTIC_1); never ends, so last
    return "\n".join(rows) + "\n"


def scalar_checks():
    check(T.median([4, 1, 3, 2]) == 2.5 and T.median([]) is None, "median")
    check([T.sustained(x) for x in S_VECTORS] == S_EXPECT, "sustained: %r" % [T.sustained(x) for x in S_VECTORS])
    check(T.should_rotate(2_097_100, 100) and not T.should_rotate(0, 3_000_000), "rotation (never an empty segment)")
    try:
        P = T.plan_retention
        check(P([100, 100, 100], [8, 1, 0.1], ["a", "b", "c"], [0, 0, 1], [0, 0, 1], 10_000) == [0],
              "retention: an inactive session > 7 days goes")
        check(P([100], [9], ["c"], [1], [1], 10) == [], "retention never deletes a pinned (live) file")
        x = X_VECTORS[4][0]
        d = P([i[0] for i in x], [i[1] for i in x], [i[2] for i in x], [i[3] for i in x], [i[4] for i in x], 250)
        check(not any(x[i][2] == "O" for i in d),
              "MUST 11: another ACTIVE process's files are never deleted (deleted %r)" % [x[i][:3] for i in d])
        check({5, 6, 7} <= set(d), "MUST 11: an old inactive session goes as a BUNDLE (segment + hb + manifest): %r" % d)
        check(2 in d and 0 not in d,
              "MUST 11: a session over the cap loses its oldest CLOSED segment, never its live one: %r" % d)
    except TypeError as e:
        check(False, "MUST 11: plan_retention has no session/lease model: %r" % e)
    check(T.F(0.0005, 3) == "0.001" and T.F(-0.0, 2) == "0" and T.F(None, 2) == "null", "F rounding")


# ---- the reader (C2) --------------------------------------------------------------------------

def reader_checks():
    import zoneinfo
    tz = zoneinfo.ZoneInfo("America/Los_Angeles")
    # 2026-10-09 15:00 Pacific = 22:00Z
    t15 = 1791583200.0
    check(T.parse_when("2026-10-09 15:00", "America/Los_Angeles") == t15, "--at local time + --tz -> epoch: %r" %
          T.parse_when("2026-10-09 15:00", "America/Los_Angeles"))
    check(T.parse_when("2026-10-09T22:00:00Z", "America/Los_Angeles") == t15, "an explicit Z ignores --tz")
    _ = tz

    def iso(ep):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ep))

    def sample(ep, seq, ratio=1.0, state="run", session="aaaa", dreal=5.0, speed="Normal", target=60):
        return {"kind": "sample", "utc": iso(ep), "session": session, "seq": seq, "state": state, "ratio": ratio,
                "tps": ratio * target, "tpsWall": ratio * target, "target": target, "dReal": dreal, "speed": speed,
                "simShare": 0.2, "fps": 60, "gapMaxMs": 20}

    with tempfile.TemporaryDirectory() as d:
        a = os.path.join(d, T.segment_name(t15 - 600, "aaaa", 10, 0))
        b = os.path.join(d, T.segment_name(t15 - 600, "aaaa", 10, 1))
        rows = [sample(t15 - 300 + 5 * i, i + 1, ratio=0.4 if i >= 40 else 1.0) for i in range(80)]
        with open(a, "w") as fh:
            fh.write(json.dumps({"kind": "session", "utc": iso(t15 - 600), "session": "aaaa", "seq": 0, "pid": 10}) + "\n")
            for r in rows[:50]:
                fh.write(json.dumps(r) + "\n")
        with open(b, "w") as fh:
            for r in rows[50:]:
                fh.write(json.dumps(r) + "\n")
            fh.write(json.dumps({"kind": "incident", "utc": iso(t15 + 30), "session": "aaaa", "seq": 81, "type": "stall",
                                 "gapS": 90.0, "phase": "tick:Normal"}) + "\n")
            fh.write(json.dumps(sample(t15 + 99999, 82)) + "\n")       # a future timestamp
            fh.write("not json\n")
            fh.write('{"kind":"sample","utc":"2026-10-09T22:00:00Z","session":"aaaa"')  # torn last line, no newline
        rec = T.read_record(d, now=t15 + 120)
        check(rec["future"] == 1 and rec["malformed"] == 2, "future + malformed rows counted, not used: %r" %
              {k: rec[k] for k in ("future", "malformed", "invalid")})
        check([r["seq"] for r in rec["rows"] if r.get("kind") == "sample"] == list(range(1, 81)),
              "rows ordered by session/seq across segments")
        tl = T.timeline(rec["rows"], t15 - 60, t15 + 60)
        check(len([r for r in tl["rows"] if r.get("kind") == "sample"]) == 26 and tl["incidents"] == 1,
              "--at 15:00 --span 2m bounds the timeline: %d rows, %d incidents" % (len(tl["rows"]), tl["incidents"]))
        check(tl["sustained"] == "low", "contiguous low run windows -> sustained low: %r" % tl["sustained"])
        out = T.render_timeline(tl, "America/Los_Angeles")
        check("15:00:00" in out and "stall" in out, "timeline prints local times and incidents")

        # concurrent rotation: a segment vanishes between listing and opening
        real_open = open
        victims = {a}

        def flaky_open(p, *aa, **kw):
            if p in victims:
                victims.discard(p)
                raise FileNotFoundError(p)
            return real_open(p, *aa, **kw)
        T._open = flaky_open
        try:
            rec2 = T.read_record(d, now=t15 + 120)
        finally:
            T._open = real_open
        check(rec2["vanished"] == 1 and len([r for r in rec2["rows"] if r.get("kind") == "sample"]) == 30,
              "a segment deleted mid-read is counted, the rest still read: %r" % rec2["vanished"])

    # the external observer (item 2): heartbeat age + process exit, seen from outside the game
    with tempfile.TemporaryDirectory() as d:
        def hb(name, sess, pid, silent, age):
            p = os.path.join(d, name)
            with open(p, "w") as fh:
                json.dump({"pid": pid, "session": sess, "utc": "x", "silentS": silent, "phase": "tl:Normal"}, fh)
            os.utime(p, (time.time() - age, time.time() - age))
        hb("hb_aaa.json", "aaa", 11, 42.0, 2)       # fresh heartbeat, main thread silent 42 s
        hb("hb_bbb.json", "bbb", 22, 0.0, 120)      # stale heartbeat, pid 22 still running
        hb("hb_ccc.json", "ccc", 33, 0.0, 600)      # stale, pid gone, no shutdown line
        hb("hb_ddd.json", "ddd", 44, 0.0, 600)      # stale, pid gone, shut down cleanly
        rows = [{"kind": "shutdown", "session": "ddd", "utc": "2026-10-09T22:00:00Z", "_t": 0}]
        f = {x["session"]: x for x in T.observe(rows, T.read_heartbeats(d), [{"pid": 22, "startUtc": None}])}
        check(f.get("aaa", {}).get("finding") == "silent" and f["aaa"]["level"] == "WARN", "fresh hb + silence -> silent WARN: %r" % f.get("aaa"))
        check(f.get("bbb", {}).get("finding") == "hb-stale-alive", "running pid with a dead heartbeat -> hb-stale-alive: %r" % f.get("bbb"))
        check(f.get("ccc", {}).get("finding") == "exited-without-shutdown" and f["ccc"].get("persist"),
              "pid gone without shutdown -> exited-without-shutdown: %r" % f.get("ccc"))
        check("ddd" not in f, "a clean shutdown yields no finding")
        T.record_observation(f["ccc"], d)
        rec = T.read_record(d)
        again = {x["session"]: x for x in T.observe(rec["rows"], T.read_heartbeats(d), [{"pid": 22, "startUtc": None}])}
        check(not again.get("ccc", {}).get("persist", True) and any(r.get("kind") == "observer" for r in rec["rows"]),
              "an observer finding is written once and read back into the record")

    # MUST 3: placement uses the window's explicit boundaries, not the enqueue time
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, T.segment_name(t15 - 600, "cccc", 12, 0))
        late = dict(sample(t15, 5, ratio=0.2), mono=1000.0, monoStart=990.0, monoEnd=995.0)   # enqueued 5 s late
        inc = {"kind": "incident", "utc": iso(t15 + 200), "session": "cccc", "seq": 6, "type": "stall", "gapS": 300.0}
        with open(p, "w") as fh:
            fh.write(json.dumps(late) + "\n" + json.dumps(inc) + "\n")
        rec = T.read_record(d, now=t15 + 400)
        r0 = [r for r in rec["rows"] if r.get("kind") == "sample"]
        check(r0 and abs(r0[0]["_t"] - (t15 - 5)) < 0.01 and abs(r0[0].get("_t0", 0) - (t15 - 10)) < 0.01,
              "MUST 3: a window is placed at [utc-(mono-monoStart), utc-(mono-monoEnd)]: %r"
              % [(r.get("_t0"), r["_t"]) for r in r0])
        tl = T.timeline(rec["rows"], t15 + 20, t15 + 40)    # inside the 300 s stall, away from its endpoint
        check(tl["incidents"] == 1, "MUST 3/A30: an incident is selected by OVERLAP with its gap interval: %r" % tl["incidents"])

    # MUST 10: the observer reports main-thread progress and watchdog progress separately
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "hb_abc.json"), "w") as fh:
            json.dump({"pid": 5, "session": "abc", "utc": "2026-10-10T15:00:30.000Z", "silentS": 30.0,
                       "mainBeatUtc": "2026-10-10T15:00:00.000Z", "watchdogUtc": "2026-10-10T15:00:30.000Z"}, fh)
        os.utime(os.path.join(d, "hb_abc.json"), (time.time() - 600, time.time() - 600))
        f = T.observe([], T.read_heartbeats(d), [])
        check(f and f[0].get("lastMainProgressUtc") == "2026-10-10T15:00:00.000Z"
              and f[0].get("lastWatchdogUtc") == "2026-10-10T15:00:30.000Z",
              "MUST 10: observer separates last main-thread progress from the last watchdog write: %r" % f)

    # MUST 9: every finding type persists (open / update / ended), and process IDENTITY (pid + start) decides
    with tempfile.TemporaryDirectory() as d:
        def hb9(name, sess, pid, silent, age, start):
            p = os.path.join(d, name)
            with open(p, "w") as fh:
                json.dump({"pid": pid, "session": sess, "utc": "2026-10-10T15:00:00.000Z", "silentS": silent,
                           "phase": "tl:Normal", "procStartUtc": start}, fh)
            os.utime(p, (time.time() - age, time.time() - age))
        hb9("hb_a1.json", "a1", 11, 42.0, 2, "2026-10-10T14:00:00.000Z")     # live, main thread silent
        hb9("hb_b2.json", "b2", 22, 0.0, 120, "2026-10-10T14:00:00.000Z")    # pid 22 alive, same start: stale hb
        hb9("hb_c3.json", "c3", 33, 0.0, 600, "2026-10-09T10:00:00.000Z")    # pid 33 REUSED by a newer process
        procs = [{"pid": 11, "startUtc": "2026-10-10T14:00:00.000Z"}, {"pid": 22, "startUtc": "2026-10-10T14:00:00.000Z"},
                 {"pid": 33, "startUtc": "2026-10-10T16:00:00.000Z"}]
        f = {x["session"]: x for x in T.observe([], T.read_heartbeats(d), procs)}
        check(f.get("a1", {}).get("finding") == "silent" and f["a1"].get("persist"),
              "MUST 9: a `silent` finding is PERSISTED, not only displayed: %r" % f.get("a1"))
        check(f.get("b2", {}).get("finding") == "hb-stale-alive" and f["b2"].get("persist")
              and "frozen" not in f["b2"]["detail"],
              "MUST 9/A22: a stale heartbeat on a live process is persisted and labelled as what it is, not "
              "'whole process frozen': %r" % f.get("b2"))
        check(f.get("c3", {}).get("finding") == "exited-without-shutdown",
              "MUST 9: a pid reused by a NEWER process is not the old session still running: %r" % f.get("c3"))
        for x in f.values():
            if x.get("persist"):
                T.record_observation(x, d)
        rec = T.read_record(d)
        again = {x["session"]: x for x in T.observe(rec["rows"], T.read_heartbeats(d), procs)}
        check(not again["a1"].get("persist") and not again["c3"].get("persist"),
              "MUST 9: an open finding is not re-written every run (a1 %r, c3 %r)"
              % (again["a1"].get("persist"), again["c3"].get("persist")))
        hb9("hb_a1.json", "a1", 11, 0.0, 2, "2026-10-10T14:00:00.000Z")      # a1 recovered
        ended = [x for x in T.observe(rec["rows"], T.read_heartbeats(d), procs) if x["session"] == "a1"]
        check(ended and ended[0].get("state") == "ended" and ended[0].get("persist"),
              "MUST 9: recovery of a persisted finding is persisted too: %r" % ended)
        unk = {x["session"]: x for x in T.observe([], T.read_heartbeats(d), None)}
        check(unk.get("c3", {}).get("finding") != "exited-without-shutdown",
              "MUST 9: with the process probe unavailable, no session is declared exited: %r" % unk.get("c3"))

    # MUST 16: a shutdown INTENT without its completion row is not a clean end
    with tempfile.TemporaryDirectory() as d:
        with open(os.path.join(d, "hb_e1.json"), "w") as fh:
            json.dump({"pid": 77, "session": "e1", "utc": "2026-10-10T15:00:00.000Z", "silentS": 0.0}, fh)
        os.utime(os.path.join(d, "hb_e1.json"), (time.time() - 600, time.time() - 600))
        intent = [{"kind": "shutdown", "phase": "intent", "session": "e1", "utc": "2026-10-10T15:00:00Z", "_t": 0}]
        f = T.observe(intent, T.read_heartbeats(d), [])
        check(f and f[0]["finding"] == "shutdown-incomplete",
              "MUST 16: a shutdown intent with no shutdown-complete row is reported, not taken as clean: %r" % f)
        done = intent + [{"kind": "shutdown-complete", "session": "e1", "utc": "2026-10-10T15:00:01Z", "_t": 1,
                          "drained": True, "archived": True}]
        check(not T.observe(done, T.read_heartbeats(d), []), "MUST 16: intent + completion = a clean end")

    # sustained needs CONTIGUOUS fresh windows
    gap_rows = [sample(t15 + 5 * i, i, ratio=0.3) for i in range(3)] + \
               [sample(t15 + 600 + 5 * i, 10 + i, ratio=0.3) for i in range(3)]
    check(T.sustained_from_rows(gap_rows) == "unknown", "6 low windows split by a 10-minute hole are not sustained")
    paused_mid = [sample(t15 + 5 * i, i, ratio=0.3, state="paused" if i == 3 else "run") for i in range(7)]
    check(T.sustained_from_rows(paused_mid) == "unknown", "a paused window breaks the streak")
    two_sess = [sample(t15 + 5 * i, i, ratio=0.3, session="s1" if i < 3 else "s2") for i in range(6)]
    check(T.sustained_from_rows(two_sess) == "unknown", "a new session breaks the streak")

    # MUST 7: continuity is the window boundaries, a game/menu/error/silence row or a dropped seq breaks it
    def mono_run(n, start_seq=1, t_start=t15, mono0=100.0, ratio=0.3, game=1, skip=None):
        out, m = [], mono0
        for i in range(n):
            if skip is not None and i == skip:
                m += 5.0                       # one whole window missing
                continue
            r = dict(sample(t_start + (m - mono0) + 5, start_seq + i, ratio=ratio), mono=m + 5, monoStart=m,
                     monoEnd=m + 5, game=game)
            out.append(r)
            m += 5.0
        return out
    check(T.sustained_from_rows(mono_run(7, skip=3)) == "unknown",
          "MUST 7: ONE missing window (10 s apart) breaks the streak: %r" % T.sustained_from_rows(mono_run(7, skip=3)))
    g1 = mono_run(3, start_seq=1, game=1)
    ev = [{"kind": "game", "utc": iso(t15 + 16), "session": "aaaa", "seq": 4, "game": 2}]
    g2 = mono_run(3, start_seq=5, t_start=t15 + 15, mono0=115.0, game=2)
    for r in ev:
        T.place(r)
    check(T.sustained_from_rows(g1 + ev + g2) == "unknown",
          "MUST 7: three low windows before a game replacement and three after are NOT one streak")
    er = [{"kind": "error", "utc": iso(t15 + 16), "session": "aaaa", "seq": 4}]
    T.place(er[0])
    g2b = mono_run(3, start_seq=5, t_start=t15 + 15, mono0=115.0, game=1)
    check(T.sustained_from_rows(g1 + er + g2b) == "unknown", "MUST 7: an error row breaks the streak")
    dropped = mono_run(3, start_seq=1) + mono_run(3, start_seq=6, t_start=t15 + 15, mono0=115.0)  # seq 4,5 lost
    check(T.sustained_from_rows(dropped) == "unknown", "MUST 7: a seq gap (dropped rows) breaks the streak")
    check(T.sustained_from_rows(mono_run(6)) == "low", "MUST 7: six abutting low windows ARE sustained low")

    # the verdict is TIME: the test tier's 1 s windows owe 30 s, read from dReal
    def sec_run(n, ratio=0.3):
        return [dict(sample(t15 + i + 1, i + 1, ratio=ratio, dreal=1.0), mono=101.0 + i, monoStart=100.0 + i, monoEnd=101.0 + i)
                for i in range(n)]
    check(T.sustained_from_rows(sec_run(6)) == "unknown", "six 1 s low windows are 6 s, not sustained")
    check(T.sustained_from_rows(sec_run(29)) == "unknown", "29 s of low 1 s windows are not sustained")
    check(T.sustained_from_rows(sec_run(30)) == "low", "30 s of low 1 s windows ARE sustained low")
    check(T.sustained_from_rows(sec_run(30, ratio=1.3)) == "high", "30 s of high 1 s windows ARE sustained high")
    legacy = mono_run(6)
    for r in legacy:
        r.pop("dReal", None)
    check(T.sustained_from_rows(legacy) == "low", "rows with no dReal count one 5 s cadence each")

    # MUST 13: strict row validation - every bad row counted, none crashes or slips through
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, T.segment_name(t15 - 600, "dddd", 13, 0))
        good = sample(t15, 1)
        bad = ['{"kind":"sample","kind":"incident","utc":"%s","session":"dddd","seq":2,"state":"run"}' % iso(t15),
               json.dumps(dict(sample(t15, 3), ratio=float("nan")), allow_nan=True),
               json.dumps(dict(sample(t15, 4), ratio=True)),
               json.dumps(dict(sample(t15, 5), state="bogus")),
               json.dumps(dict(sample(t15, 6), dReal=-5)),
               json.dumps(dict(sample(t15, 7), session=["x"])),
               json.dumps({"kind": "zzz-unknown", "utc": iso(t15), "session": "dddd", "seq": 8}),
               json.dumps(dict(sample(t15, 9), seq="9"))]
        with open(p, "wb") as fh:
            fh.write((json.dumps(good) + "\n").encode())
            for b in bad:
                fh.write((b + "\n").encode())
            fh.write(b'{"kind":"sample","utc":"' + iso(t15).encode() + b'","session":"dd\xffdd","seq":10,"state":"run"}\n')
        try:
            rec = T.read_record(d, now=t15 + 60)
            n_bad = rec["malformed"] + rec["invalid"]
            check(len(rec["rows"]) == 1 and n_bad == len(bad) + 1,
                  "MUST 13: 1 good row kept, %d bad rows counted; got %d rows, %d malformed, %d invalid"
                  % (len(bad) + 1, len(rec["rows"]), rec["malformed"], rec["invalid"]))
        except Exception as e:                                   # noqa: BLE001
            check(False, "MUST 13: read_record crashed on a malformed row: %r" % e)
    # MUST 4: a replayed row (same session+seq) is read ONCE; a conflicting duplicate is counted
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, T.segment_name(t15 - 600, "ffff", 14, 0))
        rows4 = [sample(t15 + 5 * i, i + 1, ratio=0.3, session="ffff") for i in range(4)]
        with open(p, "w") as fh:
            for r in rows4 + rows4[:2]:                       # rows 1,2 replayed after a retry
                fh.write(json.dumps(r) + "\n")
            fh.write(json.dumps(dict(rows4[3], ratio=0.9)) + "\n")   # seq 4 again, different content
        rec = T.read_record(d, now=t15 + 60)
        seqs = [r["seq"] for r in rec["rows"] if r.get("kind") == "sample"]
        check(seqs == [1, 2, 3, 4] and rec.get("replayed") == 2 and rec.get("conflicts") == 1,
              "MUST 4: replay is idempotent at the reader (seqs %r, replayed %r, conflicts %r)"
              % (seqs, rec.get("replayed"), rec.get("conflicts")))

    # segment numbers >= 1000 are still segments, ordered numerically
    names = [T.segment_name(t15, "eeee", 1, n) for n in (999, 1000, 2)]
    with tempfile.TemporaryDirectory() as d:
        for n in names:
            open(os.path.join(d, n), "w").close()
        got = [os.path.basename(x) for x in T.list_files(d)]
        check(got == [names[2], names[0], names[1]], "MUST 13: segment 1000 is listed and sorted after 999: %r" % got)
    # heartbeat files that are not objects, or carry junk, never crash the observer
    with tempfile.TemporaryDirectory() as d:
        for n, body in (("hb_a.json", "[1,2]"), ("hb_b.json", '"x"'),
                        ("hb_c.json", json.dumps({"pid": 1, "session": "c", "silentS": "abc", "utc": "x"}))):
            with open(os.path.join(d, n), "w") as fh:
                fh.write(body)
        try:
            hbs = T.read_heartbeats(d)
            T.observe([], hbs, None)
            check(all(isinstance(h, dict) for h in hbs) and len(hbs) == 1,
                  "MUST 13: non-object heartbeats are skipped, junk fields tolerated: %r" % hbs)
        except Exception as e:                                   # noqa: BLE001
            check(False, "MUST 13: a malformed heartbeat crashed the observer: %r" % e)

    # MUST 12: the external observer preserves Player-prev.log by content, before the next launch can rotate it
    with tempfile.TemporaryDirectory() as d:
        logs = os.path.join(d, "logs")
        prev = os.path.join(d, "Player-prev.log")
        with open(prev, "w") as fh:
            fh.write("crashed session log\n" * 50)
        try:
            a1 = T.preserve_prev_log(prev, logs)
            a2 = T.preserve_prev_log(prev, logs)
            with open(prev, "w") as fh:
                fh.write("another session log\n" * 50)
            a3 = T.preserve_prev_log(prev, logs)
            names = sorted(os.listdir(logs))
            check(a1 and not a2 and a3 and len(names) == 2 and all(re.match(r"^Player-prev_\d{8}T\d{6}Z_[0-9a-f]{12}\.log$", n)
                                                                   for n in names),
                  "MUST 12: preserve_prev_log archives each distinct content once, named by sha: %r" % names)
            # it runs every 2 min (tps_observer) and every watchdog pass: a log ALREADY kept must cost a read,
            # never a full copy written to the archive and deleted again (review 2026-10-26)
            if os.name != "nt" and os.geteuid() != 0:
                os.chmod(logs, 0o555)
                try:
                    a4 = T.preserve_prev_log(prev, logs)
                    check(a4 is None, "an already-archived Player-prev.log writes nothing (got %r)" % a4)
                except OSError as e:
                    check(False, "an already-archived Player-prev.log writes nothing, yet it wrote: %r" % e)
                finally:
                    os.chmod(logs, 0o755)
        except AttributeError as e:
            check(False, "MUST 12: no external Player-prev.log preservation: %r" % e)

    # SHOULD 5: DST-ambiguous/nonexistent local times are refused; printed times carry their offset; the blocked
    # phase and recovered stalls are shown
    for bad, why in (("2026-11-01 01:30", "ambiguous"), ("2027-03-14 02:30", "nonexistent")):
        try:
            T.parse_when(bad, "America/Los_Angeles")
            check(False, "SHOULD 5: %s local time %r must be refused, not silently resolved" % (why, bad))
        except ValueError as e:
            check(why in str(e), "SHOULD 5: the refusal says %s: %s" % (why, e))
    loc = T._local(t15, "America/Los_Angeles")
    check(loc.endswith("-07:00 PDT"), "SHOULD 5: printed local times carry offset and zone: %r" % loc)
    row = T.place({"kind": "incident", "utc": iso(t15), "type": "stall", "gapS": 40, "unexplainedS": 40,
                   "phase": "frame-rest", "quietPhase": "tl:Normal@39.0s", "mult": 1, "multAfter": 1})
    out = T.render_row(row, "America/Los_Angeles")
    check("blocked in tl:Normal" in out, "SHOULD 5: an incident shows where the main thread was BLOCKED: %r" % out)
    now5 = t15 + 400
    ok_rows = [dict(sample(now5 - 5 * (8 - i), i + 1, ratio=1.0), session="abab") for i in range(8)] + [
        {"kind": "incident", "utc": iso(now5 - 100), "session": "abab", "seq": 50, "type": "stall", "gapS": 75.0,
         "unexplainedS": 75.0}]
    v = T.verdict(T.summarise(ok_rows, now=now5))
    check("1 stall" in v[1] and "75" in v[1], "SHOULD 5: a healthy verdict still names the recovered stall: %r" % (v,))

    # MUST 8: two game processes are analysed SEPARATELY
    now8 = t15 + 5000
    b_fresh = [dict(sample(now8 - 5 * (12 - i), 100 + i, ratio=1.0, session="bbbb"), monoStart=50.0 + 5 * i,
                    monoEnd=55.0 + 5 * i, mono=55.0 + 5 * i, game=1) for i in range(12)]
    a_stale = [dict(sample(now8 - 200 - 5 * (8 - i), 10 + i, ratio=0.3, session="aaaa"), monoStart=900.0 + 5 * i,
                    monoEnd=905.0 + 5 * i, mono=905.0 + 5 * i, game=1) for i in range(8)]
    for r in b_fresh + a_stale:
        T.place(r)
    mixed_rows = b_fresh + a_stale       # session order: the reader groups by session start, B first
    sm = T.summarise(mixed_rows, now=now8)
    v = T.verdict(sm)
    check(v[0] == "OK" and sm.get("session", "").startswith("bbbb"),
          "MUST 8: a fresh healthy session is judged on its OWN windows, not the stale session listed after it: %r %r"
          % (v, sm.get("session")))
    check(len(sm.get("sessions") or []) == 2 and any(x["session"] == "aaaa" and x["coverage"] == "STALE"
                                                    for x in sm.get("sessions") or []),
          "MUST 8: every session in the window is summarised on its own: %r" % sm.get("sessions"))
    tl8 = T.timeline(sorted(mixed_rows, key=lambda r: r["_o"] if "_o" in r else 0), now8 - 300, now8)
    check(all(h["to"] >= h["from"] for h in tl8["holes"]),
          "MUST 8: overlapping sessions never produce backwards coverage holes: %r" % tl8["holes"])
    check([r["_t"] for r in tl8["rows"]] == sorted(r["_t"] for r in tl8["rows"]),
          "MUST 8: the merged timeline is chronological")

    # summarise() tie: two sessions whose newest window is the same instant -> the later-started one is primary
    tie = [dict(sample(now8 - 10, 1, session="aaaa")), dict(sample(now8 - 10, 1, session="bbbb"))]
    for r in tie:
        T.place(r)
    check(T.summarise(tie, now=now8).get("session") == "bbbb",
          "summarise: a tie on newest age picks the latest session, as its docstring says")

    # verdicts: coverage separate from performance
    now = t15 + 1000
    fresh_low = [sample(now - 5 * (8 - i), i, ratio=0.3) for i in range(8)]
    v = T.verdict(T.summarise(fresh_low, now=now))
    check(v[0] == "WARN" and "SUSTAINED LOW" in v[1], "fresh contiguous low -> WARN: %r" % (v,))
    stale_low = [sample(now - 3000 - 5 * (8 - i), i, ratio=0.3) for i in range(8)]
    v = T.verdict(T.summarise(stale_low, now=now))
    check(v[0] == "INFO" and "STALE" in v[1], "stale low record is a COVERAGE line, never a performance WARN: %r" % (v,))
    v = T.verdict(T.summarise([], now=now))
    check(v[0] == "UNKNOWN" and "MISSING" in v[1], "empty record -> MISSING coverage: %r" % (v,))
    v = T.verdict(T.summarise([sample(now - 10, 1)], now=now, writer={"werr": 3, "lastError": "IOException"}))
    check("ERROR" in v[1], "writer errors are reported as coverage ERROR: %r" % (v,))
    mixed = [sample(now - 5 * (8 - i), i, ratio=1.0, speed="Normal" if i % 2 else "Fast",
                    target=60 if i % 2 else 180) for i in range(8)]
    s = T.summarise(mixed, now=now)
    check(set(s["byTarget"]) == {"60", "180"}, "TPS reported per target, never one mixed median: %r" % s["byTarget"])
    # TPS_VERDICT_FIX_WINDOW_LABEL: the 'none judged' line names the window --window asked for, not a fixed 5m
    paused = [sample(now - 5 * (8 - i), i, state="paused") for i in range(8)]
    v = T.verdict(T.summarise(paused, now=now, window_s=600))
    check("in 10m," in v[1] and "5m" not in v[1], "window label follows window_s=600: %r" % (v,))
    v = T.verdict(T.summarise(paused, now=now, window_s=90))
    check("in 90s," in v[1], "a window not a whole minute is labelled in seconds: %r" % (v,))
    v = T.verdict(T.summarise(paused, now=now))
    check("in 5m," in v[1], "default window still reads 5m: %r" % (v,))

    # RIMMANDRAKE_MAKE_A_GAME_S_SPEED_INDEPENDENT_OF_THE_WINDOWS: verdict refuses OK at a ratio far under 1
    at_060 = [sample(now - 5 * (8 - i), i, ratio=0.60) for i in range(8)]
    v = T.verdict(T.summarise(at_060, now=now))
    check(v[0] == "WARN" and v[0] != "OK", "ratio 0.60 must not answer OK (even when sustained == ok): %r" % (v,))
    at_070 = [sample(now - 5 * (8 - i), i, ratio=0.70) for i in range(8)]
    v = T.verdict(T.summarise(at_070, now=now))
    check(v[0] == "WARN" and v[0] != "OK", "ratio 0.70 (30%% below target) must not answer OK: %r" % (v,))
    broken_38 = [dict(sample(now - 5 * (7 - i), i, ratio=0.25, state="paused" if i == 3 else "run"), fps=3.8)
                 for i in range(7)]
    sm_38 = T.summarise(broken_38, now=now)
    v = T.verdict(sm_38)
    check(v[0] == "WARN" and sm_38.get("fpsMedian") == 3.8,
          "ratio 0.25 at 3.8 fps with broken streak must not answer OK and reports fpsMedian: %r %r" % (v, sm_38.get("fpsMedian")))
    healthy_95 = [dict(sample(now - 5 * (8 - i), i, ratio=0.95), fps=60.0) for i in range(8)]
    sm_95 = T.summarise(healthy_95, now=now)
    v = T.verdict(sm_95)
    check(v[0] == "OK" and sm_95.get("fpsMedian") == 60.0,
          "healthy ratio 0.95 at 60 fps stays OK: %r %r" % (v, sm_95.get("fpsMedian")))


# names of C# unit tests (Units*.cs, T_<name>) that MUST exist and pass: a test that silently disappears
# from the harness is a failure, not a pass.
CS_UNITS = ["IncidentRowComposition", "StagesSkipSafe", "StagesWorstTick", "StagesInvalidNesting", "LifecycleScopes", "SustainedStale", "RingKeepsAnHour", "SamplerWiring", "SettingsStrict", "WriterReplayAfterPartialBatch", "WriterTornTail", "WriterBoundCountsInFlight", "WriterDeferredStartDrainsOnCaller", "HeartbeatSeparatesMainAndWatchdog", "RetentionLeasesAndBundles", "ArchiveNoCollisions", "ExplainedDirectSave", "ExplainedNestedOnce", "ExplainedScopeSpansFrames", "ExplainedSplitAcrossIntervals", "InstallRollback", "ShutdownBounded",
            "TierHistBuckets", "TierRingWrap", "TierExclusiveAndCounters", "TierSpikeTrigger", "TierSignature", "TierExcWindow",
            "TierGate", "TierPlanCap", "TierFlightFile", "TierCadence", "TierSettings", "TierWriterSideJobs",
            "HeadlessIdleFrameIsPacedAndBusyFrameIsNot", "GuardForeignThreadRejectedBeforeState", "GuardNestedRejectedKeepsOuterState", "GuardNestingAllowedIsBalanced",
            "GuardOrphanFinalizerIsCountedNotApplied", "GuardInnerLeftOpenClosedByOuter", "GuardFaultDisablesAndIsVisible",
            "GuardOriginalSkippedAndThrewCounted", "RecorderForeignThreadRejectedBeforeState", "RecorderReentrantCallsStandAlone", "RecorderSkippedOriginalRecordsNothing", "RecorderSkippedPrefixIsOrphanNotZero", "RecorderGameExceptionCountedNotSwallowed", "RecorderOwnFaultCountedRecorderStaysOn", "WriterFaultNeverBlocksEnqueue", "StallDumpDecision", "StallDumpAt60s", "StallDumpRetriesFailedWrite", "StallDumpWarmLeavesNothing", "StallDumpWatchdogLoop",
            "CompTimingOneOffSpikeIsNamedNotDrowned", "CompTimingStallAfterLoadCarriesSinceLoad", "CompTimingArmedAtMenuFirstGameIsALoad",
            "CompTimingSpikeCapKeepsLargest", "CompTimingRollsUpByOwner", "CompTimingStageMaxNamesItsOwnComponent",
            "QuietPhaseSampledEveryGap", "QuietPhaseTwoGapsOneFrame"]


def writer_kind_checks():
    """Every kind the mod's writer puts on the record is a kind the reader places (MUST 13 rejects unknown kinds as
    invalid, and a rejected row leaves a hole in the writer's seq). Live: J20261126T010137Z-149a46's 90 s block wrote a
    `stall_dump` row that read back as 1 invalid + 1 seq missing; a vitals-armed test record (Steve, 2026-11-23) read
    3619 invalid, 3619 seq missing, 377 sample rows with a seq gap, each one a broken sustained streak."""
    src = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools")
    found = {}
    for fn in sorted(os.listdir(src)):
        if not fn.endswith(".cs"):
            continue
        with open(os.path.join(src, fn), encoding="utf-8") as fh:
            text = fh.read()
        # the writer's names in this file: its aliases (using W = ...JawaBenchTpsWriter), its class name, and inside
        # the writer itself a bare Enqueue( / Envelope(
        names = set(re.findall(r"using\s+(\w+)\s*=\s*JawaBench\.BridgeTools\.JawaBenchTpsWriter\s*;", text)) | {"JawaBenchTpsWriter"}
        pre = r"(?:\b(?:%s)\.%s)" % ("|".join(sorted(names)), r"|(?<![\w.])" if fn == "JawaBenchTpsWriter.cs" else "")
        for m in re.finditer(pre + r'Enqueue\(\s*"([^"]+)"|' + pre + r'Envelope\([^;]*?,\s*"([^"]+)"\s*,', text):
            found.setdefault(m.group(1) or m.group(2), fn)
    # the instrument must see: the sampler's and the writer's own kinds are among the matches
    check({"sample", "incident", "silence", "dropped"} <= set(found) and len(found) >= 15,
          "writer kinds: the source scan sees only %d kinds %s" % (len(found), sorted(found)))
    missing = sorted(k for k in found if k not in T.KINDS)
    check(not missing, "writer kinds the reader rejects as invalid: %s" % ", ".join("%s (%s)" % (k, found[k]) for k in missing))
    side = sorted(k for k in found if k not in ("sample", "incident", "silence", "dropped", "session", "marker", "game",
                                                "menu", "context", "save", "resumed", "shutdown", "shutdown-complete",
                                                "error", "log"))

    def iso(ep):
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ep))

    def read(kinds_on):
        t0 = 1791583200.0
        rows, seq = [{"kind": "session", "utc": iso(t0), "session": "abab", "seq": 1, "pid": 9}], 1
        for i in range(24):                                        # 120 s of run windows at ratio 0.4: sustained low
            seq += 1
            rows.append({"kind": "sample", "utc": iso(t0 + 5 + 5 * i), "session": "abab", "seq": seq, "state": "run",
                         "ratio": 0.4, "tps": 24, "tpsWall": 24, "target": 60, "dReal": 5.0, "speed": "Normal",
                         "simShare": 0.2, "fps": 60, "gapMaxMs": 20})
            seq += 1
            rows.append({"kind": side[i % len(side)] if side else "log", "utc": iso(t0 + 6 + 5 * i), "session": "abab",
                         "seq": seq})
        saved = set(T.KINDS)
        T.KINDS.clear()
        T.KINDS.update(kinds_on)
        try:
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, T.segment_name(t0, "abab", 9, 0)), "w") as fh:
                    for r in rows:
                        fh.write(json.dumps(r) + "\n")
                rec = T.read_record(d, now=t0 + 600)
                return rec["invalid"], rec["seqMissing"], T.sustained_from_rows(rec["rows"])
        finally:
            T.KINDS.clear()
            T.KINDS.update(saved)
    inv, miss, sus = read(set(T.KINDS))
    check(inv == 0 and miss == 0 and sus == "low",
          "a record with the writer's side kinds %s between run windows: %d invalid, %d seq missing (limit 0, 0), "
          "sustained %s (want low)" % (side, inv, miss, sus))
    # the planted fault: the reader without its side kinds must go red, or this check cannot see the defect
    p_inv, p_miss, p_sus = read(set(T.KINDS) - set(side))
    check(p_inv > 0 and p_sus != "low", "planted: a reader without %s still reads %d invalid, sustained %s" % (side, p_inv, p_sus))
    print("writer kinds: %d kinds in the C# source, %d the reader rejects (limit 0); side kinds %s; 48-row record: "
          "%d invalid, %d seq missing, sustained %s; planted reader without them: %d invalid, %d seq missing, sustained %s"
          % (len(found), len(missing), side, inv, miss, sus, p_inv, p_miss, p_sus))


def unit_checks(lines):
    """The C# unit group: every `U name ok`, and the production-composed `J name <json>` lines, which must
    parse STRICTLY (no duplicate keys, no NaN/Infinity) - the way the reader parses the record."""
    units = {}
    for ln in lines:
        if ln.startswith("U-count "):
            continue
        if ln.startswith("U "):
            parts = ln.split(" ", 3)
            units[parts[1]] = parts[2] if len(parts) > 2 else "?"
            if len(parts) < 3 or parts[2] != "ok":   # a status-less line (output cut mid-write) is not a pass
                FAILS.append("C# unit %s: %s" % (parts[1], ln[len("U " + parts[1]) + 1:][:400]))
            elif len(parts) > 3:                      # the unit's measurement: worst value, limit, cases
                print("C# unit %s ok %s" % (parts[1], parts[3][:400]))
    for name in CS_UNITS:
        if name not in units:
            FAILS.append("C# unit %s did not run" % name)
    for name in sorted(set(units) - set(CS_UNITS)):   # a unit missing from the list could vanish unnoticed later
        FAILS.append("C# unit %s ran but is not in CS_UNITS - list it so its disappearance fails" % name)
    js = [ln.split(" ", 2) for ln in lines if ln.startswith("J ")]
    JLINES.clear()
    for _, name, body in js:
        try:
            JLINES.setdefault(name, []).append(T.loads_strict(body))
        except ValueError as e:
            FAILS.append("C# composed line %s does not parse strictly: %s :: %s" % (name, e, body[:300]))
    for name, fn in J_CHECKS:
        fn(JLINES.get(name, []))
    print("C# units: %d run, %d failed" % (len(units), sum(1 for v in units.values() if v != "ok")))


JLINES = {}


def _j_incident(rows):
    check(len(rows) == 1, "MUST 1: one production-composed incident row: %r" % rows)
    for r in rows:
        check(r.get("v") == 2, "SHOULD 7: every row carries the schema version v=2: %r" % r.get("v"))
        check(r.get("speed") == "Normal" and r.get("ticksGame") == 1234,
              "SHOULD 6: speed/ticks cached as numbers per frame still render: %r" % {k: r.get(k) for k in ("speed", "ticksGame")})
        check(r.get("kind") == "incident" and r.get("type") == "stall",
              "MUST 1: a recovered incident stays kind=incident (type=stall): %r" % r)
        check(r.get("multAfter") == 6 and r.get("mult") == 1,
              "MUST 1: multiplier after the gap (multAfter 6) and the cached one before it (mult 1) are distinct: %r"
              % {k: r.get(k) for k in ("mult", "multAfter")})


def _j_silence(rows):
    check(len(rows) == 1 and rows[0].get("kind") == "silence", "MUST 1: silence row composes: %r" % rows)


def _j_worst(rows):
    w = (rows[0].get("worst") or [{}])[0] if rows else {}
    check(rows and w.get("tg") == 777 and w.get("ms") == 50 and rows[0]["attr"]["tick"][1] == 50,
          "SHOULD 1: the worst tick names its own tick id and the SAME duration as the tick total: %r" % rows)
    st = w.get("stages") if isinstance(w, dict) else None
    check(isinstance(st, dict) and st.get("tl:Normal") == 40 and st.get("tickOther") == 10,
          "SHOULD 1: the worst tick keeps its numeric per-stage breakdown (ms), not only a `top` string: %r" % w)
    check(rows and rows[0].get("attrValid") is True, "valid nesting reads attrValid true: %r" % rows)


def _j_invalid(rows):
    check(rows and rows[0].get("attrValid") is False and isinstance(rows[0].get("attrOverMs"), (int, float))
          and rows[0]["attrOverMs"] > 0,
          "MUST 2/A12: children exceeding their parent flag attrValid false with the excess (never a silent clamp): %r"
          % rows)


def _j_stall(rows):
    """BRIDGE_STALL_DIAGNOSTIC_1: the production stall dump names what the main thread was doing."""
    check(len(rows) == 1, "one composed stall dump expected, got %d" % len(rows))
    for r in rows:
        for k in ("phaseStack", "phase", "phaseS", "ticksGame", "silentS", "probe", "mainStack", "threads",
                  "mainCpuDeltaS", "session", "pid", "utc"):
            check(k in r, "stall dump lacks %s: %s" % (k, sorted(r)))


def _j_heartbeat(rows):
    from datetime import datetime as _dt
    h = rows[0] if rows else {}

    def ep(x):
        try:
            return _dt.strptime(x, "%Y-%m-%dT%H:%M:%S.%fZ").timestamp()
        except (TypeError, ValueError):
            return None
    m, w = ep(h.get("mainBeatUtc")), ep(h.get("watchdogUtc"))
    check(m is not None and w is not None and 29 <= w - m <= 31,
          "MUST 10: the heartbeat carries the main thread's last progress (mainBeatUtc) ~30 s before the watchdog's "
          "write (watchdogUtc): %r" % {k: h.get(k) for k in ("utc", "mainBeatUtc", "watchdogUtc")})
    check(isinstance(h.get("hbSeq"), int) and isinstance(h.get("mainBeatMono"), (int, float))
          and isinstance(h.get("watchdogMono"), (int, float)) and h.get("ticksGame") == 4242
          and "hbErrors" in h and "procStartUtc" in h,
          "MUST 10: hbSeq, mainBeatMono, watchdogMono, ticksGame, hbErrors, procStartUtc present: %r" % sorted(h))


def _j_tier_hist(rows):
    check(len(rows) == 1 and rows[0].get("histV") == 1 and rows[0].get("hist") == [[3, 5], [27, 1]]
          and len(rows[0].get("histEdgesMs") or []) == 27 and rows[0]["histEdgesMs"][0] == 0.25
          and rows[0]["histEdgesMs"][-1] == 4000,
          "P2 hist: sparse [[bucket,count]], histV 1, 27 edges 0.25..4000 ms: %r" % rows)


def _j_tier_exc(rows):
    e = rows[0].get("exc") if rows else None
    check(isinstance(e, dict) and set(e) == {"n", "sup", "e", "w", "m", "rep", "over", "top", "repTop"} and e["n"] == 75 and e["rep"] == 1
          and e["repTop"] == []   # the unit's repeat is keyless; keyed repeats are the C# unit's own check
          and e["top"][0] == ["E:a", 2] and len(e["top"]) == 5,
          "P2 exc: {n,sup,e,w,m,rep,over,top[[sig,count]..5],repTop[[key,count]..5]}: %r" % e)


def _j_tier_exc_first(rows):
    r = rows[0] if rows else {}
    check(r.get("excV") == 1 and r.get("level") == "errorOnce" and r.get("key") == 1 and r.get("sup") is True
          and len(r.get("msg", "")) + len(r.get("stack", "")) <= 4096,
          "P2 exc first-sight line shape and 4 KB cap: %r" % {k: r.get(k) for k in ("excV", "level", "key", "sup")})


def _j_tier_flight(rows):
    h = rows[0] if rows else {}
    check(h.get("flightV") == 1 and h.get("trigger") == "tick" and h.get("ticks") == 16 and len(h.get("fields", [])) == 14
          and h["fields"][:3] == ["tg", "durUs", "tickOther"] and h["fields"][-2:] == ["gc0", "logEW"],
          "P2 flight header: %r" % h)


J_CHECKS = [("tier-hist", _j_tier_hist), ("tier-exc", _j_tier_exc), ("tier-exc-first", _j_tier_exc_first),
            ("tier-flight-header", _j_tier_flight),
            ("heartbeat", _j_heartbeat), ("stall", _j_stall), ("incident", _j_incident), ("silence", _j_silence), ("stages-worst", _j_worst),
            ("stages-invalid", _j_invalid)]   # assertions on production-composed lines


SAMPLER = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "JawaBench.BridgeTools", "JawaBenchTpsSampler.cs")

SEAM_TEMPLATE = r"""// GENERATED by selftest_tps_record.py from JawaBenchTpsSampler.cs; every @@ slot is that file's own text.
using System;
using System.Collections.Generic;
using System.Linq;
using M = JawaBench.BridgeTools.JawaBenchTpsMath;

namespace JawaBench.BridgeTools
{
    // generic so each scenario gets its own static Ring/Streak/Acc, as a fresh process would
    internal static class SamplerSeam<TScenario>
    {
        internal static class WD { public static double Now; }
        internal static class W { public static string Utc() { return "t"; } }
        private static readonly object Gate = new object();
        @@MEMBERS@@
        private static int _ticks, _emitted;
        private static double _owed, _now = 100.0;

        private static void Emit(M.Window w, string fields)
        {
            _emitted++;
            @@EMIT@@
        }

        internal static void Report(out List<string> lines, out string sustained)
        {
            List<M.StreakWindow> streak;
            double streakMono;
            @@READ@@
            sustained = @@SUSTAINED@@;
        }

        internal static void Cadence(double seconds) { SetCadence(seconds); }
        internal static void Age(double seconds) { WD.Now += seconds; }

        // one frame on a binary-exact clock, so a window is exactly its cadence long
        private static void Frame(bool paused, double ratio)
        {
            _now += 0.03125;
            WD.Now = _now;
            Acc.Pre(_now, paused, 1.0, _ticks, 0.0);
            var closed = Acc.TakeClosed();
            if (closed != null) Emit(closed, "\"f\":1");
            if (!paused) { _owed += 60.0 * ratio * 0.03125; int t = (int)_owed; _owed -= t; _ticks += t; }
            Acc.Post(1.0, _ticks, 0.0005);
        }

        internal static void Windows(int n, double ratio, bool paused = false)
        {
            for (int goal = _emitted + n; _emitted < goal;) Frame(paused, ratio);
        }
    }

    internal static partial class Units
    {
        private sealed class S1 { } private sealed class S5 { } private sealed class SDefault { } private sealed class HourAt1 { }
        private sealed class HourAt5 { } private sealed class Mixed { } private sealed class Stale { } private sealed class Broken { }

        private static string V<T>() { SamplerSeam<T>.Report(out _, out var v); return v; }
        private static int Rows<T>() { SamplerSeam<T>.Report(out var l, out _); return l.Count; }

        private static void T_SamplerWiring()
        {
            // the verdict through the sampler's streak, at the test tier's 1 s cadence
            SamplerSeam<S1>.Cadence(1.0);
            SamplerSeam<S1>.Windows(6, 0.3);
            Check(V<S1>() == "unknown", "6 one-second low windows are 6 s, not sustained: " + V<S1>());
            SamplerSeam<S1>.Windows(23, 0.3);
            Check(V<S1>() == "unknown", "29 one-second low windows are under 30 s: " + V<S1>());
            SamplerSeam<S1>.Windows(1, 0.3);
            Check(V<S1>() == "low", "30 one-second low windows are 30 s: " + V<S1>());

            // and at the campaign's 5 s cadence, whether set or left at the default
            SamplerSeam<S5>.Cadence(5.0);
            SamplerSeam<S5>.Windows(5, 0.3);
            Check(V<S5>() == "unknown", "5 five-second low windows are 25 s: " + V<S5>());
            SamplerSeam<S5>.Windows(1, 0.3);
            Check(V<S5>() == "low", "6 five-second low windows are 30 s: " + V<S5>());
            SamplerSeam<SDefault>.Windows(6, 0.3);
            Check(V<SDefault>() == "low", "6 windows at the default cadence are 30 s: " + V<SDefault>());

            // the ring the tool reports keeps an hour of real time at either cadence
            SamplerSeam<HourAt1>.Cadence(1.0);
            SamplerSeam<HourAt1>.Windows(4000, 0.3);
            Check(Rows<HourAt1>() == 3600, "1 s cadence: the sampler's ring holds the hour, 3600 rows: " + Rows<HourAt1>());
            Check(V<HourAt1>() == "low", "an hour-long low streak stays low: " + V<HourAt1>());
            SamplerSeam<HourAt5>.Cadence(5.0);
            SamplerSeam<HourAt5>.Windows(1000, 0.3);
            Check(Rows<HourAt5>() == 721, "5 s cadence: one hour, both ends inclusive, 721 rows: " + Rows<HourAt5>());
            SamplerSeam<Mixed>.Cadence(1.0);
            SamplerSeam<Mixed>.Windows(3600, 0.3);
            SamplerSeam<Mixed>.Cadence(5.0);
            SamplerSeam<Mixed>.Windows(800, 0.3);
            Check(Rows<Mixed>() == 721, "after disarming, the 1 s rows age out by time: " + Rows<Mixed>());

            // a stopped sampler, and a broken run, end the streak
            SamplerSeam<Stale>.Cadence(1.0);
            SamplerSeam<Stale>.Windows(30, 0.3);
            Check(V<Stale>() == "low", "the fresh streak is low: " + V<Stale>());
            SamplerSeam<Stale>.Age(120.0);
            Check(V<Stale>() == "unknown", "a streak last fed 120 s ago is unknown: " + V<Stale>());
            SamplerSeam<Broken>.Cadence(1.0);
            SamplerSeam<Broken>.Windows(20, 0.3);
            SamplerSeam<Broken>.Windows(3, 0.0, paused: true);
            SamplerSeam<Broken>.Windows(15, 0.3);
            Check(V<Broken>() == "unknown", "a pause breaks the streak, 20 + 15 s do not join: " + V<Broken>());
            SamplerSeam<Broken>.Windows(20, 0.3);
            Check(V<Broken>() == "low", "the run after the pause earns its own 30 s: " + V<Broken>());

            // the clock those seams were handed stands for: WD.Now is real seconds
            double t0 = JawaBenchTpsWatchdog.Now;
            System.Threading.Thread.Sleep(400);
            double d = JawaBenchTpsWatchdog.Now - t0;
            Check(d >= 0.35 && d < 1.2, "WD.Now counts real seconds: 400 ms read " + d);
        }
    }
}
"""


def _block_end(src, start):
    """Index just past the brace block opening at or after start; string and char literals skipped."""
    depth, i = 0, src.index("{", start)
    while i < len(src):
        c = src[i]
        if c in "\"'":
            i += 1
            while src[i] != c:
                i += 2 if src[i] == "\\" else 1
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    raise ValueError("unbalanced block")


def sampler_seam(text):
    """The generated unit's source, every slot cut from the sampler's own text. None (and a FAILS row) when the
    sampler no longer has the shape this proof reads: the unit then does not run, and that is red as well."""
    def one(pattern, what):
        hits = re.findall(pattern, text, re.M)
        if len(hits) != 1:
            FAILS.append("sampler seam: %s found %d times, want 1: %s" % (what, len(hits), pattern))
            return None
        return hits[0]
    members = [one(r"^\s*(private static readonly M\.WindowRing Ring = .*)$", "ring field"),
               one(r"^\s*(private static readonly List<M\.StreakWindow> Streak = .*)$", "streak field"),
               one(r"^\s*(private static readonly M\.FrameAccumulator Acc = .*)$", "accumulator field"),
               one(r"^\s*(private static (?:volatile )?double _streakMono\b.*)$", "_streakMono field"),
               one(r"^\s*(internal static void SetCadence\(.*)$", "SetCadence")]
    read = one(r"^\s*(lock \(Gate\) \{ lines = .*)$", "the Report read")
    sustained = one(r"^\s*sustained = (.*),\s*$", "the sustained expression")
    # one road into each of the two stores, and the frame hook feeding Emit: the seam below is the only writer
    for pat, what in [(r"\bRing\.Add\(", "Ring.Add"), (r"\bStreak\.Add\(", "Streak.Add"),
                      (r"^\s*if \(closed != null\) Emit\(closed, __instance\);", "the frame hook's Emit"),
                      # the incident's quietPhase: the watchdog's tag, kept only when its beat belongs to this gap
                      # (T_QuietPhaseSampledEveryGap); the only reader of the tag
                      (r"^\s*string quiet = M\.QuietPhaseFor\(g, Interlocked\.Exchange\(ref WD\.Quiet, null\)\);",
                       "the incident's quietPhase"), (r"\bWD\.Quiet\b", "a WD.Quiet reader")]:
        one(pat, what)
    marker = "string state = w.State;"
    if text.count(marker) != 1 or "lock (Gate)" not in text[text.find(marker):]:
        FAILS.append("sampler seam: Emit's ring/streak block not found after %r" % marker)
        return None
    emit = text[text.index(marker):_block_end(text, text.index("lock (Gate)", text.index(marker)))]
    if None in members or read is None or sustained is None:
        return None
    out = SEAM_TEMPLATE
    for slot, body in [("@@MEMBERS@@", "\n        ".join(members)), ("@@EMIT@@", emit),
                       ("@@READ@@", read), ("@@SUSTAINED@@", sustained)]:
        out = out.replace(slot, body)
    return out


def sampler_text():
    with open(SAMPLER, encoding="utf-8-sig") as f:
        return f.read().replace("\r\n", "\n")


# (name, sampler text, broken text). Each must turn SamplerWiring or the seam's shape checks red. The first two are the
# blind checker's gaps and run on every selftest, as does the last (a live-found quietPhase leak); --mutants runs them all. Only the text handed to the seam changes.
SAMPLER_MUTANTS = [
    ("streak_seconds_constant", "new M.StreakWindow(M.StreakValue(w.Ratio), M.StreakValue(w.DReal))",
     "new M.StreakWindow(M.StreakValue(w.Ratio), 5.0)"),
    ("ring_clock_times_five", "Ring.Add(WD.Now,", "Ring.Add(WD.Now * 5.0,"),
    ("report_truncates_720", "lines = Ring.Lines();", "lines = Ring.Lines().Take(720).ToList();"),
    ("streak_never_cleared", "else Streak.Clear();", "else { }"),
    ("streak_time_not_stamped", "_streakMono = WD.Now;\n", "_streakMono = 1e9;\n"),
    ("sustained_ignores_age", "M.SustainedFresh(streak, streakMono < 0 ? double.MaxValue : WD.Now - streakMono)",
     "M.Sustained(streak)"),
    ("streak_trimmed_to_six", "if (Streak.Count > M.RingMaxWindows) Streak.RemoveAt(0);",
     "if (Streak.Count > 6) Streak.RemoveAt(0);"),
    ("setcadence_ignored", "{ Acc.Cadence = seconds; }", "{ }"),
    ("second_ring_writer", "private static void BreakStreak() { lock (Gate) Streak.Clear(); }",
     "private static void BreakStreak() { lock (Gate) Streak.Clear(); Ring.Add(0, \"\"); }"),
    ("frame_hook_drops_emit", "if (closed != null) Emit(closed, __instance);", "if (closed != null) { }"),
    ("incident_takes_any_tag", "M.QuietPhaseFor(g, Interlocked.Exchange(ref WD.Quiet, null))",
     "Interlocked.Exchange(ref WD.Quiet, null)?.Phase"),
]


def mutant_checks(tr, res, names=None):
    """Red by the wiring only: a mutant that merely fails to compile, or one no longer matching the sampler, is a FAIL
    here, so this list cannot go quietly stale. Runs only on a green base, where a red can only be the mutant's."""
    if FAILS:
        print("sampler mutants: SKIPPED, the base is already red")
        return
    base = sampler_text()
    bad = []
    for name, old, new in SAMPLER_MUTANTS:
        if names is not None and name not in names:
            continue
        if base.count(old) != 1:
            bad.append("sampler mutant %s: its text is in the sampler %d times, want 1" % (name, base.count(old)))
            continue
        FAILS[:] = []
        cs_parity(tr, res, base.replace(old, new))
        got, FAILS[:] = list(FAILS), []
        hit = [f for f in got if f.startswith(("C# unit SamplerWiring", "sampler seam"))]
        print("sampler mutant %s: %s" % (name, "RED" if hit else "SURVIVED"))
        if hit:
            print("   " + hit[0][:200])
        else:
            bad.append("sampler mutant %s SURVIVED: %s" % (name, got[:2]))
    FAILS.extend(bad)


def cs_parity(tr, res, text=None):
    """text: sampler source to cut the seam from; None reads the real file."""
    import winbuild
    proj = os.path.join(REPO, "src", "RimMandrake", "bridgetools", "TpsMathSelfTest")
    extra, seam_path = (), None
    seam = sampler_seam(sampler_text() if text is None else text)
    if seam:   # generated outside the clone: the build reads it, nothing lands in the tree
        fd, seam_path = tempfile.mkstemp(prefix="TpsSamplerSeam_", suffix=".cs", dir=winbuild.BUILD_ROOT)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(seam)
        extra = ("-p:SamplerSeamFile=" + winbuild.win(seam_path),)
    with winbuild.exclusive("TpsMathSelfTest"):   # the stage is shared with selftest_bridge_hooks' plain build
        try:
            rc, rec = winbuild.stage_build(os.path.join(proj, "TpsMathSelfTest.csproj"), stage_name="TpsMathSelfTest",
                                           extra=extra)
        finally:
            if seam_path:
                os.unlink(seam_path)
        if rc:
            FAILS.append("C# parity harness build FAILED (rc %s)" % rc)
            return
        dll = winbuild.staged_win(rec, proj) + "\\bin\\Release\\net8.0\\TpsMathSelfTest.dll"
        p = winbuild.run_interop_captured([winbuild.dotnet_exe(), dll], input=cs_input(tr), capture_output=True, text=True,
                           cwd="/mnt/d/Luke/dev")
    allout = [ln.strip() for ln in p.stdout.splitlines() if ln.strip()]
    got = [ln for ln in allout if not ln.startswith(("U ", "J ", "U-count "))]
    want = [ln.strip() for ln in py_lines(tr, res)]
    unit_checks(allout)
    if p.returncode != 0:
        FAILS.append("C# harness exit %d: %s" % (p.returncode, p.stderr[-400:]))
    if len(got) != len(want):
        FAILS.append("C# answered %d lines, Python %d" % (len(got), len(want)))
    bad = [(i, g, w) for i, (g, w) in enumerate(zip(got, want)) if g != w]
    for i, g, w in bad[:5]:
        FAILS.append("C#/Python disagree on line %d:\n   C# %s\n   py %s" % (i, g, w))
    print("C# parity: %d/%d lines identical" % (len(want) - len(bad) if len(got) == len(want) else 0, len(want)))


def main(argv):
    tr = traces()
    res = trace_checks(tr)
    scalar_checks()
    reader_checks()
    writer_kind_checks()
    print("python checks: %s" % ("PASS" if not FAILS else "FAIL"))
    if "--no-cs" in argv:
        print("C# parity: SKIPPED by --no-cs")
    elif not (
        (os.environ.get("WINBUILD_DOTNET") and os.path.isfile(os.environ["WINBUILD_DOTNET"]))
        or any(os.path.isfile(c) for c in glob.glob("/mnt/c/Users/*/.dotnet/dotnet.exe")
               + ["/mnt/c/Program Files/dotnet/dotnet.exe"])
        or shutil.which("dotnet.exe")
    ):
        FAILS.append("C# parity UNMEASURED: no dotnet.exe on this machine (pass --no-cs to accept Python-only)")
    else:
        cs_parity(tr, res)
        mutant_checks(tr, res, None if "--mutants" in argv else ("streak_seconds_constant", "ring_clock_times_five",
                                                                      "incident_takes_any_tag"))
    for f in FAILS:
        print("FAIL " + f)
    print("selftest_tps_record: %s (%d failures)" % ("PASS" if not FAILS else "FAIL", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
