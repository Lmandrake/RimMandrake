#!/usr/bin/env python3
"""Selftest of control.py, the one control store and `pipe` (item RIMMANDRAKE_BUILD_PIPELINE_CONTROL_ONE_LINERS_NO_BUILD_PROCESS;
spec design/specs/2026-11-18-pipeline-control-surface/03-merged.md; acceptance tests from 02-gpt.md findings 2, 3, 4, 7,
8, 14, 15, 16, 17, 23). Temp stores, fixtures and harmless `rm-probe-` units only: never the live store, never a live mod.

  verbs      every write prints at most 3 lines; every verb's p95 is under 1 s (measured, printed); stable exit codes for
             refused (2), could not look (3) and failed (4)
  race       both pause orderings (pause lands between admit and start: REFUSED, released, never "running"; pause after
             start: the run is reported live), in the store and with a real systemd-run unit
  look       two callers racing for one look: exactly one reserves; duplicate settle and duplicate void change nothing;
             a grant adds one; a dead holder's reservation is released as a system fault; the fault alarm counts runs
  unread     missing, corrupt, locked and permission-denied stores: nothing launches (the runner is never called) and
             `pipe show` prints CONTROL UNREADABLE: <cause>, exit 3, never "nothing is off"
  crash      a launcher dying after admit and before systemd-run leaves no run and no charge (reconcile); one dying after
             the unit starts leaves exactly one run, no charge, and a retry of the same unit is refused as DUPLICATE
  clones     `pipe show` from two different code trees over one store prints the same bytes
  void       a void never moves a stage, and `pipe show` flags "stage advanced on a voided run"
  scope      `on all` does not lift a per-mod owner hold; the owner hold's import, his words kept; a lift binds at once
  stop       --kill: a unit that ignores SIGTERM and its child that does the same are dead within 1 s, the run killed and
             its trials released; --write-now: the stop order reaches a running stub agent through its hook within one
             tool call, it writes its handoff note and ends, its trial released; the hook is silent with no order and
             its lookup is under 50 ms; the deadline escalates to --kill
  sites      every systemd-run call site in src/RimMandrake goes through launch_unit, and a mutant launcher turns it red
"""
import contextlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FAILS = []
UNRUN = []
TMP = tempfile.mkdtemp(prefix="selftest-control-")
DB = os.path.join(TMP, "c.db")
os.environ["RM_CONTROL_DB"] = DB
os.environ["RM_CONTROL_UNSEEDED"] = "1"
os.environ["RM_CONTROL_MODS"] = "Graffiti,Cauldron,Pyrelands"
os.environ["RM_CONTROL_TICK_UNIT"] = ""
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "md")
os.environ["RM_CONTROL_CONCEPTS"] = os.path.join(TMP, "concepts")
os.environ["RM_PIPE_ROOT"] = TMP
os.makedirs(os.environ["RM_MATURATION_DISPATCH_DIR"])
os.makedirs(os.environ["RM_CONTROL_CONCEPTS"])
import control as C  # noqa: E402
import probe_result as P  # noqa: E402

PY = sys.executable
TOOL = os.path.join(HERE, "control.py")


def check(ok, msg, got=None):
    print("%s %s%s" % ("ok  " if ok else "FAIL", msg, "" if ok or got is None else "  (got %r)" % (got,)))
    if not ok:
        FAILS.append(msg)


def pipe(*args, env=None):
    t0 = time.monotonic()
    r = subprocess.run([PY, TOOL] + list(args), capture_output=True, text=True, timeout=60,
                       env=dict(os.environ, **(env or {})))
    return r.returncode, (r.stdout or "") + (r.stderr or ""), time.monotonic() - t0


# A pipe call run through this launcher reports, on its last stderr line, the time its process spent waiting for a
# CPU (the kernel's run_delay, /proc/self/schedstat field 2). `planted` seconds of sleep first stand in for a slow verb.
_WRAP = ("import atexit, os, runpy, sys, time\n"
         "tool, planted = sys.argv[1], float(sys.argv[2])\n"
         "sys.argv = sys.argv[:1] + sys.argv[3:]; sys.argv[0] = tool; sys.path.insert(0, os.path.dirname(tool))\n"
         "def _rep():\n"
         "    try:\n"
         "        d = int(open('/proc/self/schedstat').read().split()[1])\n"
         "    except (OSError, ValueError, IndexError):\n"
         "        d = -1\n"
         "    sys.stderr.write('\\n%s%d\\n' % ('RUN_DELAY_NS=', d)); sys.stderr.flush()\n"
         "atexit.register(_rep)\n"
         "time.sleep(planted)\n"
         "runpy.run_path(tool, run_name='__main__')\n")
_RD = re.compile(r"\nRUN_DELAY_NS=(-?\d+)\n\Z")


def pipe_own(*args, planted=0.0, env=None):
    """-> (rc, output, seconds). The seconds are the call's own time: wall time less the time its process waited for a
    CPU (run_delay). LIMIT: none here; the caller's 1 s and 2 s bars are over this number. Danger it guards: machine
    load (measured 2026-12-06: load 16 to 20 read a 0.2 s verb at 3.2 to 3.7 s on wall time and held two publishes
    for an hour each) must not turn a promise about `./pipe` red. A verb that sleeps, waits on git or a test door, or
    burns CPU still reads slow: that time is not run_delay. When the kernel does not give run_delay, the seconds are the
    wall time."""
    t0 = time.monotonic()
    r = subprocess.run([PY, "-c", _WRAP, TOOL, repr(float(planted))] + list(args), capture_output=True, text=True,
                       # budget: danger=a hung pipe call holds the selftest and the one control-selftest lock of every
                       # budget: sibling clone; evidence=wall 17.4 s for one `pipe why` at machine load 46 (2026-12-06);
                       # budget: longest=17.4s (one measured run under 28 CPU burners)
                       timeout=180, env=dict(os.environ, **(env or {})))
    wall = time.monotonic() - t0
    err = r.stderr or ""
    m = _RD.search(err)
    delay = 0.0
    if m:
        err = err[:m.start()]
        if int(m.group(1)) >= 0:
            delay = int(m.group(1)) / 1e9
    return r.returncode, (r.stdout or "") + err, max(0.0, wall - delay)


def fresh():
    for x in os.listdir(TMP):
        if x.startswith("c.db"):
            os.unlink(os.path.join(TMP, x))
    C.init(DB)


def spec(unit, **kw):
    return dict({"family": "probe", "unit": unit}, **kw)


def systemd_ok():
    try:
        r = subprocess.run(["systemctl", "--user", "is-system-running"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip() in ("running", "degraded")
    except (OSError, subprocess.SubprocessError):
        return False


def unit_state(u):
    r = subprocess.run(["systemctl", "--user", "show", "-p", "ActiveState", "--value", u], capture_output=True,
                       text=True, timeout=5)
    return r.stdout.strip()


def wait_for(pred, t=10.0, step=0.05):
    end = time.monotonic() + t
    while time.monotonic() < end:
        if pred():
            return True
        time.sleep(step)
    return pred()


# ---------------------------------------------------------------- verbs, lines, times, exit codes

def p95_of(ts):
    ts = sorted(ts)
    return ts[int(0.95 * (len(ts) - 1))]


def slow_verbs(times, limit):
    """-> the verbs whose OWN p95 is at or over `limit` seconds.

    LIMIT: 1 s. Danger it guards: a verb that reaches git, a clone, a test door or a sleep takes seconds on EVERY
    call, and then the Conductor and every tick wait on it (boundary.md, promise verbs-answer-in-a-second;
    planted fault: `main()` sleeps 1.1 s, RED). Evidence it can happen: that planted fault, and one publish refused
    at 1.134 s on a busy machine (2026-11-19), which passed on rerun. So a verb whose call is over the limit is timed
    again, up to 4 more times (`t_verbs`), and its fastest call counts: a broken verb is slow every time, a busy
    machine stalls only some calls. (Load average 40 on 2026-11-19 stalled two calls in a row, 2.5 s.)"""
    return sorted(v for v, ts in times.items() if p95_of(ts) >= limit)


def t_verbs():
    fresh()
    times = {}
    for v, args, want in (
            ("off", ["off", "Graffiti", "--why", "test off"], 0),
            ("show", ["show"], 0),
            ("show-mod", ["show", "Graffiti"], 0),
            ("why", ["why", "ProbeMod"], 0),
            ("log", ["log", "-n", "5"], 0),
            ("on", ["on", "Graffiti", "--why", "test on"], 0),
            ("off-all", ["off", "all", "--why", "test all"], 0),
            ("on-all", ["on", "all", "--why", "test all on"], 0),
            ("off-item", ["off", "item:RIMMANDRAKE_X_Y_Z_W", "--why", "t"], 0),
            ("off-family", ["off", "family:job_watch", "--why", "t"], 0),
            ("void", ["void", "rm-probe-v1", "--why", "test void"], 0)):
        ts = []
        for _ in range(5 if v in ("show", "why", "log") else 1):
            # `why` of a REAL mod reads that mod's in-game state from the real repo (a mod mid-visit costs ~70 git
            # reads, 1 to 4 s): an input the test does not control. The timed `why` names a mod only the fixture knows.
            kw = {"env": {"RM_CONTROL_MODS": os.environ["RM_CONTROL_MODS"] + ",ProbeMod"}} if v == "why" else {}
            rc, out, el = pipe_own(*args, **kw)
            for _ in range(4):  # a stall that run_delay does not show (disk, a lock): time it again, keep the fastest
                if el < 1.0:
                    break
                el = min(el, pipe_own(*args, **kw)[2])
            ts.append(el)
        times[v] = ts
        lines = [x for x in out.splitlines() if x.strip()]
        check(rc == want, "pipe %s exits %d" % (" ".join(args[:2]), want), (rc, out[-300:]))
        if v in ("off", "on", "off-all", "on-all", "off-item", "off-family", "void"):
            check(len(lines) <= 3, "pipe %s prints at most 3 lines" % v, lines)
    allt = sorted(x for ts in times.values() for x in ts)
    worst = max(times, key=lambda v: p95_of(times[v]))
    print("     measured: %d pipe calls (fresh python each), worst verb p95 %.0f ms (%s), max %.0f ms" % (
        len(allt), p95_of(times[worst]) * 1000, worst, allt[-1] * 1000))
    check(not slow_verbs(times, 1.0), "every pipe verb's p95 is under 1 s",
          {v: round(p95_of(times[v]), 3) for v in slow_verbs(times, 1.0)})
    # round-two claim 9: the check is per verb (a pooled p95 passed one verb at 1.5 s among fast ones)
    check(slow_verbs(dict({"slow": [1.5]}, **{"v%d" % i: [0.2] * 5 for i in range(8)}), 1.0) == ["slow"],
          "claim r2-9: one slow verb among fast ones fails the p95 check")
    check(allt[-1] < 2.0, "every pipe verb is under 2 s", allt[-1])
    # machine load is not a slow verb, a slow verb is: a planted sleep of 1.1 s reads over 1 s on the same measure
    _, _, own_slow = pipe_own("show", planted=1.1)
    check(own_slow >= 1.0 and slow_verbs({"planted": [own_slow] * 5}, 1.0) == ["planted"],
          "a planted verb that sleeps 1.1 s reads slow (RED) on the own-time measure", own_slow)
    rc, out, _ = pipe("off", "Grafiti", "--why", "typo")
    check(rc == 2 and "Graffiti" in out, "a wrong mod is refused (2) with the nearest name", (rc, out))
    rc, out, _ = pipe("off", "Graffiti")
    check(rc == 2, "a write without --why is refused (2)", (rc, out))
    rc, out, _ = pipe("stop", "Graffiti", "--write-now", "--kill", "--why", "two modes")
    check(rc == 2, "two stop modes are refused (2)", (rc, out))
    rc, out, _ = pipe("show", env={"RM_CONTROL_DB": os.path.join(TMP, "absent.db")})
    check(rc == 3 and out.startswith("CONTROL UNREADABLE:"), "an absent store: show says CONTROL UNREADABLE, exit 3",
          (rc, out))
    # in-process: the verbs themselves, without python start
    t0 = time.monotonic()
    for _ in range(20):
        C.show()
        C.why("Graffiti")
    per = (time.monotonic() - t0) / 40
    print("     measured: show/why in-process %.1f ms each" % (per * 1000))
    # budget: danger=a show or why that hangs (a lock wait, a loop over a store that never ends); a hang guard, never a
    # budget: speed bar: 3 s is over 10 times the slowest reading, 240 ms at the publish door under load 44 (2026-11-29)
    check(per < 3.0, "show and why do not hang in-process (each under 3 s)", per)


# ---------------------------------------------------------------- switches and scope precedence

def t_a_stop_outlives_its_target_and_still_lifts():
    """Promise a-stop-lifts-after-its-target-is-gone: on 2026-12-28 the retired launch families left main while 10 stops
    named them, and `pipe on family:card_look` was refused with "no launch family": no command could lift those stops."""
    fresh()
    C.switch("family:gone_family", True, "its code left main")
    C.switch("mod:GoneMod", True, "its folder left main")
    for name in ("family:gone_family", "mod:GoneMod", "GoneMod"):
        if name == "GoneMod":
            C.switch("mod:GoneMod", True, "once more")
        rc, out, _ = pipe("on", name, "--why", "nothing is left to stop")
        check(rc == 0 and "TEMPORARY STOP" not in out and "-> ON" in out, "`pipe on %s` lifts a stop on a gone target" % name, out)
    check(not C.switches(), "no switch row is left", C.switches())
    rc, out, _ = pipe("on", "family:gone_family", "--why", "again")
    check(rc != 0 and "no launch family" in out, "a gone name with no stop on it is still refused", out)
    rc, out, _ = pipe("off", "family:gone_family", "--why", "x")
    check(rc != 0 and "no launch family" in out, "`pipe off` on a gone name is still refused", out)


def t_scope():
    fresh()
    C.switch("mod:Graffiti", True, "his hold", layer="owner", said="stop Graffiti")
    r = C.switch("all", False, "lift all")
    check(not r["had"], "on all with no all-switch lifts nothing")
    C.switch("all", True, "pause all")
    C.switch("all", False, "resume all")
    check(C.blocked(spec("u1", mod="Graffiti")) and "HELD BY OWNER" in C.blocked(spec("u1", mod="Graffiti")),
          "`on all` does not lift a per-mod owner hold", C.blocked(spec("u1", mod="Graffiti")))
    rc, out, _ = pipe("on", "Graffiti", "--why", "try")
    check(rc == 0 and "HELD BY OWNER" in out, "`pipe on <Mod>` under his hold says it is still held", out)
    check(C.blocked(spec("u2", mod="Cauldron")) is None, "another mod is not blocked")
    C.switch("item:RIMMANDRAKE_A_B_C_D", True, "item off")
    check(C.blocked(spec("u5", item="RIMMANDRAKE_A_B_C_D")), "an item switch blocks that item")
    C.switch("family:job_watch", True, "family off")
    check(C.blocked({"family": "job_watch", "unit": "u6"}), "a family switch blocks that family")
    for fam in ("follow_through", "game_watch", "job_watch"):
        rc, out, _ = pipe("off", "family:" + fam, "--why", fam + " off")
        check(rc == 0 and C.blocked({"family": fam}) and ("family:" + fam) in C.blocked({"family": fam}),
              "pipe off family:%s blocks that timed unit's gate" % fam, (rc, out))
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import follow_through as FT
    fg = FT._gates("RIMMANDRAKE_PROBE_FT", time.time())
    check(bool(fg and fg.startswith("pipe off: OFF (family:follow_through,")),
          "follow_through._gates honours pipe off family:follow_through", fg)
    r1 = C.switch("mod:Cauldron", True, "x", idem="k1")
    r2 = C.switch("mod:Cauldron", True, "x", idem="k1")
    check(r2["replayed"] and r2["act"]["id"] == r1["act"]["id"], "a retried act with its idempotency key changes "
                                                                   "nothing")
    try:
        C.switch("mod:Cauldron", True, "x", layer="owner")
        check(False, "an owner hold without his words is refused")
    except C.Refused:
        check(True, "an owner hold without his words is refused")
    until = time.time() + 2
    C.switch("mod:Pyrelands", True, "until", until=until)
    check(C.blocked(spec("u7", mod="Pyrelands")), "an --until switch blocks before its time")
    check(C.blocked(spec("u7", mod="Pyrelands"), now=until + 1) is None, "and not after it")


# ---------------------------------------------------------------- the pause race, both orderings


# ---------------------------------------------------------------- one look, two callers; settle and void once


# ---------------------------------------------------------------- unreadable stores fail closed

def t_unreadable():
    called = []

    def runner(argv, **kw):
        called.append(argv)
        return subprocess.CompletedProcess(argv, 0, "", "")
    cases = []
    absent = os.path.join(TMP, "absent2.db")
    cases.append(("missing", absent, None))
    bad = os.path.join(TMP, "corrupt.db")
    with open(bad, "wb") as f:
        f.write(b"this is not a database" * 100)
    cases.append(("corrupt", bad, None))
    perm = os.path.join(TMP, "perm.db")
    C.init(perm)
    os.chmod(perm, 0)
    cases.append(("permission", perm, None))
    locked = os.path.join(TMP, "locked.db")
    C.init(locked)
    holder = sqlite3.connect(locked, isolation_level=None)
    holder.execute("BEGIN EXCLUSIVE")
    cases.append(("locked", locked, holder))
    schema = os.path.join(TMP, "schema.db")
    C.init(schema)
    s = sqlite3.connect(schema, isolation_level=None)
    s.execute("UPDATE meta SET v='99' WHERE k='schema'")
    s.close()
    cases.append(("wrong schema", schema, None))
    for name, p, _h in cases:
        called.clear()
        res = C.launch_unit(["--user", "--", "true"],
                            spec("rm-probe-u-" + name.replace(" ", "")), runner=runner, p=p)
        check(res.refused and res.unreadable and not called, "%s store: nothing launches (the runner is never called)"
              % name, (res.returncode, res.stderr, called))
        rc, out, el = pipe("show", env={"RM_CONTROL_DB": p})
        if name == "locked":    # WAL: the last committed state is still read, and the lock is said first
            check(rc == 0 and out.startswith("STORE LOCKED:"), "locked store: pipe show says STORE LOCKED first and "
                                                                "shows the last committed state", (rc, out[:200]))
        else:
            check(rc == 3 and out.startswith("CONTROL UNREADABLE:") and "nothing is off" not in out,
                  "%s store: pipe show prints CONTROL UNREADABLE: <cause>, exit 3" % name, (rc, out[:200]))
        code, line = C.condition("run_x", p=p)
        check(code == 2, "%s store: a unit's condition skips it" % name, (code, line))
    holder.execute("ROLLBACK")
    holder.close()
    os.chmod(perm, 0o600)


# ---------------------------------------------------------------- crash before and after the unit starts


def t_a_unit_a_test_launches_carries_the_test_mark():
    """A unit a test launches is a test too: its start check and end receipt run under systemd, outside the test's
    process tree, so they carry RM_UNDER_SELFTEST. Without it, on SteveDesktop the start check read Archmagi's live
    copy of the switches for the test's store and refused the probes on the live mod:Graffiti OFF (act ct_000781):
    t_stop and the trap fixture failed there and passed on Archmagi (2026-12-09)."""
    fresh()
    seen = []

    def runner(argv, **kw):
        seen.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, "", "")
    C.launch_unit(["--user", "--", "/bin/true"], spec("rm-probe-mark-test"), runner=runner)
    check(bool(seen) and "RM_UNDER_SELFTEST=1" in seen[-1] and seen[-1][seen[-1].index("RM_UNDER_SELFTEST=1") - 1]
          == "--setenv" and seen[-1].index("RM_UNDER_SELFTEST=1") < seen[-1].index("--"),
          "a unit launched from a test process is marked a test (--setenv RM_UNDER_SELFTEST=1 before --)", seen[-1:])
    seen.clear()
    with patch.object(C, "test_process", return_value=False):
        C.launch_unit(["--user", "--", "/bin/true"], spec("rm-probe-mark-live"), runner=runner)
    check(bool(seen) and not any("RM_UNDER_SELFTEST" in w for w in seen[-1]),
          "a live launcher's unit carries no test mark", seen[-1:])


# ---------------------------------------------------------------- two clones read one status

def t_clones():
    fresh()
    C.switch("mod:Graffiti", True, "his hold", layer="owner", said="stop Graffiti")
    outs = []
    for n in ("a", "b"):
        d = os.path.join(TMP, "clone-" + n, "src", "RimMandrake", "rimflow")
        os.makedirs(d)
        shutil.copy(TOOL, d)
        for sib in ("probe_result.py", "pinned_py.py", "settings_source.py", "test_process.py", "temporary_stop.py"):     # a clone holds control.py's siblings
            shutil.copy(os.path.join(os.path.dirname(TOOL), sib), d)
        r = subprocess.run([PY, os.path.join(d, "control.py"), "show"], capture_output=True, text=True, timeout=30)
        outs.append((r.returncode, r.stdout))
    check(outs[0] == outs[1] and outs[0][0] == 0 and "HELD BY OWNER" in outs[0][1],
          "pipe show from two clones over one store prints the same bytes", outs)


# ---------------------------------------------------------------- the owner hold: import, lift, mirror


# ---------------------------------------------------------------- stopping: kill, write-now, the hook

# The trap ignores SIGTERM, so only `pipe stop --kill` ends it. Danger guarded by its 300 s end: a run of this test killed
# before that step left rm-probe-kill1 running for 80 min (2026-11-21), and every later run of this test, on any clone,
# failed to start its fixture under the same unit name. 300 s outlasts the kill step (under 3 s) by far.
TRAP = """#!/bin/bash
trap '' TERM
( trap '' TERM; exec -a rm-probe-child sleep 300 ) &
echo $! > "$1"
for _ in $(seq 1500); do sleep 0.2; done
"""

STUB = r"""
import os, subprocess, sys, time
tool, db, note, calls = sys.argv[1:5]
n = 0
while n < 600:
    n += 1
    time.sleep(0.1)          # one simulated tool call
    t = time.time()          # when this call's hook began (one appended line per call: "<start> <rc>")
    r = subprocess.run([sys.executable, tool, "hook", "--db", db], capture_output=True, text=True)
    fd = os.open(calls, os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    os.write(fd, ("%.6f %d\n" % (t, r.returncode)).encode())
    os.close(fd)
    if r.returncode == 2:
        with open(note, "w") as f:
            f.write("HANDOFF after %d tool calls: %s" % (n, r.stderr))
        sys.exit(0)
"""


def hook_calls(path):
    """-> [(start, rc)] of the stub's complete call lines (a line still being written is skipped)."""
    try:
        with open(path, encoding="ascii") as f:
            return [(float(a), int(b)) for a, b in (ln.split() for ln in f.read().split("\n")[:-1] if ln.strip())]
    except (OSError, ValueError):
        return []


def t_stop():
    # the hook alone: silent with no order, quick
    fresh()
    os.environ["RM_ROLE_UNIT"] = "rm-probe-nobody"
    t0 = time.perf_counter()
    for _ in range(50):
        code, text = C.hook(DB)
    per = (time.perf_counter() - t0) / 50
    os.environ.pop("RM_ROLE_UNIT")
    print("     measured: hook lookup %.2f ms (in-process)" % (per * 1000))
    check(code == 0 and text == "", "the hook is silent when there is no stop order")
    check(per < 0.05, "the hook's lookup is under 50 ms", per)
    t0 = time.monotonic()
    r = subprocess.run([PY, TOOL, "hook", "--db", DB], capture_output=True, text=True,
                       env=dict(os.environ, RM_ROLE_UNIT="rm-probe-nobody"))
    print("     measured: hook as a process %.0f ms" % ((time.monotonic() - t0) * 1000))
    check(r.returncode == 0 and not r.stdout and not r.stderr, "the hook process is silent with no order")
    s = json.loads(C.claude_settings(DB))
    check(s["hooks"]["PostToolUse"][0]["hooks"][0]["command"].endswith("hook --db " + DB),
          "the run's --settings carries the PostToolUse hook")
    if not systemd_ok():
        UNRUN.append("stop --kill / --write-now with real units: no user systemd here")
        return
    trap = os.path.join(TMP, "trap.sh")
    with open(trap, "w") as f:
        f.write(TRAP)
    os.chmod(trap, 0o755)
    pidf = os.path.join(TMP, "child.pid")
    res = C.launch_unit(["--user", "--quiet", "--collect", "--", trap, pidf],
                        spec("rm-probe-kill1", mod="Graffiti"),
                        capture_output=True, text=True, timeout=30)
    check(res.returncode == 0, "the trap fixture starts", res.stderr)
    wait_for(lambda: os.path.exists(pidf) and open(pidf).read().strip(), 5)
    child = int(open(pidf).read().strip())
    main = int(subprocess.run(["systemctl", "--user", "show", "-p", "MainPID", "--value", "rm-probe-kill1"],
                              capture_output=True, text=True).stdout.strip() or 0)
    subprocess.run(["systemctl", "--user", "kill", "--signal=SIGTERM", "--kill-whom=all", "rm-probe-kill1"])
    time.sleep(0.3)
    check(C._alive(child) and C._alive(main), "the fixture and its child ignore SIGTERM")
    t0 = time.monotonic()
    rc, out, el = pipe("stop", "Graffiti", "--kill", "--why", "force kill test")
    lines = [x for x in out.splitlines() if x.strip()]
    print("     measured: pipe stop --kill %.0f ms; %s" % (el * 1000, lines[0][:160] if lines else "-"))
    check(rc == 0 and "dead in" in out and len(lines) <= 3, "pipe stop --kill says dead with its ms (3 lines)", out)
    check(not C._alive(child) and not C._alive(main), "the unit and its child are dead")
    check(el < 3.0 and time.monotonic() - t0 < 3.0, "within the command (well under 3 s with python start)", el)
    check(C.run_state("rm-probe-kill1")["state"] == "killed", "the run reads killed")
    check(C.blocked(spec("rm-probe-next", mod="Graffiti")) is not None, "new launches on the scope are blocked")
    # --write-now through the hook into a running stub agent
    C.switch("mod:Graffiti", False, "on again")
    stub = os.path.join(TMP, "stub.py")
    with open(stub, "w") as f:
        f.write(STUB)
    note, calls = os.path.join(TMP, "note.txt"), os.path.join(TMP, "calls.txt")
    res = C.launch_unit(["--user", "--quiet", "--collect",
                         "--setenv", "RM_ROLE_UNIT=rm-probe-stub1", "--", PY, stub, TOOL, DB, note, calls],
                        spec("rm-probe-stub1", mod="Graffiti", item="RIMMANDRAKE_PROBE_STOP_CHANNEL_STUB"),
                        capture_output=True, text=True, timeout=30)
    check(res.returncode == 0, "the stub agent starts", res.stderr)
    wait_for(lambda: hook_calls(calls), 5)
    r = C.stop("Graffiti", "write_now", "write-now test", deadline_s=60, escalator=lambda *a: "no timer in test")
    t_order = time.time()   # the order is committed by now: every hook call that starts later must receive it
    check(r["units"] and r["units"][0]["unit"] == "rm-probe-stub1", "the stop order names the live unit", r["units"])
    wait_for(lambda: os.path.exists(note), 10)
    txt = open(note).read() if os.path.exists(note) else ""
    check("STOP ORDER, write now" in txt and "RIMMANDRAKE_PROBE_STOP_CHANNEL_STUB" in txt,
          "the running agent receives the write-now order through its hook, with its item", txt[:200])
    # counted from the order's commit, not from when the test last read a count (the test's own time is not the
    # channel's: RIMMANDRAKE_FIX_STOP_TEST_RACE_EMPTY_READ_COUNTED_ZERO)
    hc = hook_calls(calls)
    missed = [x for x in hc if x[0] >= t_order and x[1] != 2]
    check(hc and hc[-1][1] == 2 and not missed, "the first tool call after the order receives it (%d later call(s) "
          "missed it)" % len(missed), hc[-4:])
    wait_for(lambda: C.run_state("rm-probe-stub1")["state"] == "ended", 10)
    check(C.run_state("rm-probe-stub1")["state"] == "ended", "the unit ended after writing")
    srow = C._q("SELECT * FROM stops WHERE unit='rm-probe-stub1'", one=True)
    check(srow["state"] == "done" and srow["seen_at"], "the stop order reads seen, then done", srow)
    # the deadline: an agent that ignores the order is killed
    C.switch("mod:Graffiti", False, "on again")
    res = C.launch_unit(["--user", "--quiet", "--collect", "--", "/bin/sleep",
                         "300"], spec("rm-probe-deaf1", mod="Graffiti"), capture_output=True, text=True, timeout=30)
    r = C.stop("Graffiti", "write_now", "deadline test", deadline_s=1)
    check("escalates to --kill" in r["units"][0]["said"] and "timer" in r["units"][0]["said"],
          "--write-now schedules its escalation", r["units"][0]["said"])
    wait_for(lambda: C.run_state("rm-probe-deaf1")["state"] == "killed", 15)
    check(C.run_state("rm-probe-deaf1")["state"] == "killed" and unit_state("rm-probe-deaf1") in ("inactive", "failed",
                                                                                                   ""),
          "past its deadline the order escalates to --kill", C.run_state("rm-probe-deaf1"))
    esc = C._q("SELECT * FROM acts WHERE kind='escalate'", one=True)
    check(esc and "escalated to --kill" in esc["why"], "and says so in an act")
    # emergency: kill by unit name while the store is unreadable
    res = subprocess.run(["systemd-run", "--user", "--quiet", "--collect", "--unit", "rm-probe-emerg1", "/bin/sleep",
                          "300"], capture_output=True, text=True)
    rc, out, _ = pipe("stop", "rm-probe-emerg1", "--kill", "--why", "store down", env={"RM_CONTROL_DB": os.path.join(
        TMP, "nostore.db")})
    check(rc == 0 and "dead in" in out and "STORE UNREADABLE" in out, "pipe stop <unit> --kill works with the store "
                                                                       "unreadable, and says so", out)


def t_an_account_end_kill_is_carried_on():
    """Harm guarded (2026-12-12 3:16 AM PST, SteveDesktop): the account end's own write-now stop escalated to a kill,
    the two runs' records read 'killed by pipe stop --kill', and stop_resume never brought them back (two walk-fault
    runs of his, one 5 h old). An account end's kill is the account's kill, not his or the Conductor's stop."""
    import detached_helper as DH
    acct = C.kill_words("ct_1", "escalated", "account end on stevedesktop: system is at its end (1% left, line 1%)")
    hand = C.kill_words("ct_2", "escalated", "deadline test")
    check(DH.stop_resume_may_carry("killed: " + acct), "an account end's escalated kill may be carried on", acct)
    check(not DH.stop_resume_may_carry("killed: " + hand) and not DH.stop_resume_may_carry(
        "killed: " + C.kill_words("ct_3", "his stop", None)), "a pipe stop's kill is never carried on", hand)
    src = open(os.path.join(os.path.dirname(os.path.abspath(C.__file__)), "..", "Utils", "account_plan.py")).read()
    check('why_stop = ("' + C.ACCOUNT_END_WHY in src, "the account plan's stop order starts with the words the kill reads")
    fresh()
    a = C.admit(spec("rm-detached-probe-acctend-1", mod="Graffiti"))
    C.condition(a["run"])
    t0 = time.time()
    C.stop("rm-detached-probe-acctend-1", "write_now", C.ACCOUNT_END_WHY + "stevedesktop: system is at its end",
           deadline_s=60, now=t0, escalator=lambda *x: "-")   # budget: fixture
    got = []
    C.escalate("rm-detached-probe-acctend-1", now=t0 + 61, reaper=lambda *x: got.append(x) or "-",
               killer=lambda us: [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "killed"} for u in us])
    check(got and str(got[0][-1]).startswith(C.ACCOUNT_END_WHY), "the escalation hands the order's reason to the reaper",
          got and got[0][2:])


def t_kill_bookkeeping():
    """A killed detached run: its record is finished/killed at once and its clone is not held, so a relaunch needs no
    hand step (the Conductor measured 2026-11-18 11:30 AM PST that a bare SIGKILL left both)."""
    import detached_helper as DH
    st = os.path.join(TMP, "dstate")
    os.makedirs(os.path.join(st, "detached"), exist_ok=True)
    os.environ["RM_DISPATCHER_STATE"] = st
    try:
        _kill_bookkeeping(DH, st)
    finally:
        os.environ.pop("RM_DISPATCHER_STATE", None)


def _kill_bookkeeping(DH, st):
    clone = os.path.join(TMP, "pool", "clones", "RIMMANDRAKE_PROBE_KILL_BOOKKEEPING.det")
    os.makedirs(clone, exist_ok=True)
    unit = "rm-detached-bench-probe-kill-bookkeeping-1"
    rec = {"unit": unit, "seat": "BENCH", "item": "RIMMANDRAKE_PROBE_KILL_BOOKKEEPING", "clone": clone,
           "model": "opus", "at": time.time() - 60, "state": st, "status": "running", "clone_how": "given " + clone,
           "out": os.path.join(st, "detached", unit + ".out.json"), "err": os.path.join(st, "detached", unit + ".err")}
    DH.write_record(rec, st)
    held = DH.clone_holders(clone, now=time.time(), root=st)
    check(held and not held[0][1], "base: a killed run's record left running holds its clone hard (the measured "
                                   "defect)", held)
    msg = DH.mark_killed(unit, "killed by pipe stop --kill (test)")
    r2 = DH.read_record(unit, st)
    check(r2["status"] == "finished" and str(r2["result"]).startswith("killed") and r2.get("finish_owed"),
          "mark_killed records it finished/killed with its finish owed", (msg, r2.get("status"), r2.get("result")))
    held = DH.clone_holders(clone, now=time.time(), root=st)
    check(not [h for h in held if not h[1]], "the clone is no longer held hard: a relaunch waits for the return at most",
          held)


# ---------------------------------------------------------------- every launch site is routed; a mutant is caught

def t_sites():
    sites = C.call_sites()
    bad = [s for s in sites if not s["routed"]]
    check({"rimflow/control.py", "rimflow/detached_helper.py"} <= {s["file"] for s in sites},
          "the census sees the systemd-run literals left (control.py's own, a run's return step)", sites)
    check(not bad, "every systemd-run call site goes through control.launch_unit",
          ["%s:%s:%d %s" % (s["file"], s["func"], s["line"], s["why"]) for s in bad])
    root = os.path.join(TMP, "mutant", "rimflow")
    os.makedirs(root)
    with open(os.path.join(root, "sneaky.py"), "w") as f:
        f.write("import subprocess\n\ndef go():\n    subprocess.run(['systemd-run', '--user', '--unit', 'x', 'true'])\n")
    m = C.call_sites(os.path.dirname(root))
    check([s for s in m if not s["routed"] and s["func"] == "go"], "a mutant launcher that bypasses launch_unit "
                                                                    "turns the census red", m)
    # round-two claim 8: only launch_unit writes `systemd-run`, so a literal is unrouted even beside or inside a call
    with open(os.path.join(root, "mixed.py"), "w") as f:
        f.write("import subprocess\nimport control as C\n\ndef go2():\n"
                "    C.launch_unit(['systemd-run', '--user', '--unit', 'rm-probe-a', 'true'], {'family': 'probe'})\n"
                "    argv = ['systemd-run', '--user', '--unit', 'rm-probe-b', 'true']\n"
                "    subprocess.run(argv)\n"
                "    subprocess.Popen(['systemd-run', '--user', '--unit', 'rm-probe-c', 'true'])\n\n"
                "def go3():\n    C.launch_unit(['true'], {'family': 'probe'})\n"
                "    return ['systemd-run', '--user', 'x']\n")
    m = {(s["func"], s["line"]): s for s in C.call_sites(os.path.dirname(root)) if s["file"] == "rimflow/mixed.py"}
    check(len(m) == 4 and not any(v["routed"] for v in m.values()),
          "claim r2-8: every systemd-run literal outside control.py is unrouted, the one handed to launch_unit too",
          {k: (v["routed"], v["why"]) for k, v in m.items()})
    os.unlink(os.path.join(root, "mixed.py"))
    # the census reads only files whose text holds "systemd": a literal split by implicit concatenation is still seen
    with open(os.path.join(root, "split.py"), "w") as f:
        f.write("import subprocess\n\ndef go4():\n    subprocess.run(['systemd-' 'run', '--user', 'x'])\n")
    m = [s for s in C.call_sites(os.path.dirname(root)) if s["file"] == "rimflow/split.py"]
    check(len(m) == 1 and not m[0]["routed"], "a systemd-run literal split as 'systemd-' 'run' is unrouted", m)
    os.unlink(os.path.join(root, "split.py"))
    with open(os.path.join(root, "detached_helper.py"), "w") as f:
        f.write("def launch_argv(rec):\n    return ['systemd-run', '--user', 'x']\n\n"
                "def bad(runner):\n    runner(launch_argv({}))\n")
    m = C.call_sites(os.path.dirname(root))
    check([s for s in m if not s["routed"] and s["func"] == "launch_argv"], "a builder called outside launch_unit "
                                                                            "turns it red", m)


def t_hooks_in_run_clone():
    """RIMMANDRAKE_POINT_CONTROL_HOOKS_AT_RUN_CLONE_LAUNCHER_DELETED: a continuation is launched from the PREVIOUS run's
    clone, which its return then deletes, so a hook path taken from the launcher's own control.py is dead for the whole
    new run (stop channel, start check and end receipt; measured 2026-11-18 on a live unit). The hooks name the RUN's
    clone's control.py when it has one, and the launcher's only when it has none."""
    fresh()
    import types
    rc = os.path.join(TMP, "runclone")     # its rimflow is this one, by a link: the hook really runs from it
    mine = os.path.join(rc, "src", "RimMandrake", "rimflow", "control.py")
    os.makedirs(os.path.dirname(os.path.dirname(mine)))
    os.symlink(HERE, os.path.dirname(mine))
    cmd = json.loads(C.claude_settings(DB, clone=rc))["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    check(mine in cmd and cmd.endswith("hook --db " + DB), "the PostToolUse hook runs the run clone's control.py", cmd)
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30,
                       env=dict(os.environ, RM_ROLE_UNIT="rm-probe-nobody"))
    check(r.returncode == 0 and not r.stdout and not r.stderr, "that hook command runs, silent with no stop order",
          (r.returncode, r.stdout[-200:], r.stderr[-200:]))
    bare = json.loads(C.claude_settings(DB, clone=os.path.join(TMP, "noclone")))["hooks"]["PostToolUse"][0]
    check(os.path.abspath(C.__file__) in bare["hooks"][0]["command"],
          "a clone without control.py falls back to the launcher's own", bare)
    got = []

    def runner(argv, **k):
        got.append(list(argv))
        return types.SimpleNamespace(returncode=0, stdout="", stderr="", args=argv)
    C.launch_unit(["--user", "--", "true"], spec("rm-probe-hookclone"),
                  runner=runner, p=DB, clone=rc)
    props = [a for a in (got[0] if got else []) if a.startswith(("ExecCondition=", "ExecStopPost="))]
    check(len(props) == 2 and all(mine in a for a in props), "the unit's start check and end receipt name the run "
          "clone's control.py (the start check after the launcher's: t_start_check_runs_the_admitting_code)", props)
    import detached_helper as DH
    import role_launch as RL
    for name, f, arg in (("detached_helper", DH._control_settings, {"clone": rc}),
                         ("role_launch", RL._control_settings, {"clone": rc})):
        try:
            s = f(arg)
        except TypeError as e:
            s = "TypeError: %s" % e
        check(mine in s, "%s's run carries its own clone's hook" % name, s[:160])
    for name, mod in (("detached_helper", DH), ("role_launch", RL)):
        src = open(mod.__file__, encoding="utf-8").read()
        # the call, not its first argument: detached_helper builds its argv first (dd91847180, stop hold canary)
        call = src[src.index("C.launch_unit("):][:400]
        want = 'clone=%s.get("clone")' % ("rec" if name == "detached_helper" else "role")
        check(want in call, "%s passes its run's clone to launch_unit (%s)" % (name, want), call[:200])
    # the stop order's escalation timer: written by whoever ran `pipe stop` (a helper in a pool clone, often), fired
    # at the deadline: it falls through to a seat clone's control.py when the writer's clone is gone
    got = []
    os.environ["RM_WRAPUP_SEAT_CLONES"] = rc        # the seat clone of this test: the link above
    try:
        C.schedule_escalation("rm-probe-esc", 60, DB,
                              runner=lambda argv, **k: got.append(list(argv)) or types.SimpleNamespace(returncode=0))
    finally:
        os.environ.pop("RM_WRAPUP_SEAT_CLONES")
    argv = got[0] if got else []
    i = argv.index("--timer-property=AccuracySec=1s") + 1 if "--timer-property=AccuracySec=1s" in argv else len(argv)
    own = os.path.abspath(C.__file__)
    tail = argv[i:]
    seat = os.path.join(os.path.realpath(rc), "src", "RimMandrake", "rimflow", "control.py")
    check(own in tail and seat in tail[tail.index(own) + 1:] if own in tail else False,
          "the escalation timer names a seat clone's control.py after the writer's own", tail[:6])
    gone = os.path.join(TMP, "gone", "control.py")
    if own in tail:
        # a hook prints nothing (its line goes to the journal): exit 0 against this store is escalate having run;
        # the resolver with no script left exits 1 and names the candidates
        r = subprocess.run([gone if x == own else x for x in tail], capture_output=True, text=True, timeout=30)
        check(r.returncode == 0 and not r.stderr, "with the writer's clone gone the timer still runs escalate",
              (r.returncode, r.stderr[-200:]))
        r = subprocess.run([x for x in tail if x not in (own, seat)][:3] + [gone] +
                           tail[tail.index("--"):], capture_output=True, text=True, timeout=30)
        check(r.returncode != 0 and "no stop-step script" in r.stderr, "control: with no control.py left it fails "
              "loudly, naming the candidates", (r.returncode, r.stderr[-200:]))


def t_review_claims_round_three():
    """Codex's round-three claims on the round-two fix (RIMMANDRAKE_SPLIT_CONTROL_REVIEW_ROUND_THREE_ELEVEN_UNTRIED),
    each red on origin/main 0117263ccf (D:\\ClaudeWork\\scratch\\control_claims_round2_20261118\\probe3_base.log).
    Children: RIMMANDRAKE_KEEP_FIRST_ADMISSION_ON_REFUSED_REPLACEMENT_ID_REUSE (1, 6),
    RIMMANDRAKE_BOOK_LOCKED_KILLS_BY_RUN_TIMERS_REAP_TWICE (2, 3, 4, 5, 8, 9),
    RIMMANDRAKE_TRACE_CENSUS_ALIASES_HALF_SECOND_READ_AS_ZERO (7, 10, 11)."""
    dead = lambda us: [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "1 process(es) killed"} for u in us]
    noreap = lambda *x: "-"

    def started(unit, **kw):
        a = C.admit(spec(unit, **kw))
        C.condition(a["run"])
        return a

    def lock_for(sec):
        ev = threading.Event()

        def holder():
            h = C.connect(DB)
            h.execute("BEGIN IMMEDIATE")
            ev.set()
            time.sleep(sec)
            h.execute("ROLLBACK")
            h.close()
        th = threading.Thread(target=holder)
        th.start()
        ev.wait(5)
        return th
    # 1. a replacement of an admission fences the first
    fresh()
    a = C.admit(spec("rm-probe-r3c1"))
    c = C.admit(spec("rm-probe-r3c1"))
    check(c["ok"] and c["run"] != a["run"] and C.condition(a["run"])[0] == 1,
          "claim r3-1: a replacement gets its own id and fences the first", (a["run"], c))
    # 2. a locked emergency kill whose run ended first books that run (void, killed), not a stand-in
    fresh()
    a = started("rm-probe-r3c2", mod="Graffiti")
    th = lock_for(1.0)
    try:
        C.stop("rm-probe-r3c2", "kill", "claim r3-2", killer=lambda us: C.ended(a["run"], "signal/KILL/9") and dead(us),
               reaper=noreap)
    finally:
        th.join()
    v = C._q("SELECT COUNT(*) n FROM voids WHERE run=?", (a["run"],), one=True)["n"]
    check(v == 1 and C.run_state(a["run"])["state"] == "killed",
          "claim r3-2: a locked kill whose end receipt landed first still voids and records that run killed",
          (v, C.run_state(a["run"])["state"]))
    # 3. an --idem replay on a locked store changes nothing and kills nothing
    fresh()
    started("rm-probe-r3c3")
    calls = []
    k = lambda us: calls.append(us) or dead(us)
    C.stop("rm-probe-r3c3", "kill", "first", killer=k, reaper=noreap, idem="k3")
    th = lock_for(1.0)
    try:
        r = C.stop("rm-probe-r3c3", "kill", "replay", killer=k, reaper=noreap, idem="k3")
    finally:
        th.join()
    check(len(calls) == 1 and r["replayed"], "claim r3-3: a locked --idem replay kills nothing and says replayed",
          (len(calls), r))
    # 4. an unreadable final reread (or a kill that used the whole budget) is UNVERIFIED, never dead
    gone = subprocess.Popen(["true"])
    gone.wait()
    real = (C._cgroup_pids, C._systemctl, C._procs)

    def slow_fail(args, timeout=10):
        if args[0] == "kill":
            time.sleep(0.3)
            return 1, "Failed to kill unit: timeout"
        return 0, ""
    C._cgroup_pids = lambda u: (P.value([gone.pid]), "probe.slice/rm-probe-r3c4.service")
    C._procs = lambda cg: P.could_not_look("stand-in: cgroup.procs unreadable")
    C._systemctl = slow_fail
    try:
        res = C.kill_units(["rm-probe-r3c4"], wait_s=0.1)
        live = subprocess.Popen(["sleep", "300"])
        C._procs = lambda cg: P.value([live.pid])    # a member that survives SIGKILL is named, not just "not dead"
        C._systemctl = lambda args, timeout=10: (1, "Failed") if args[0] == "kill" else (0, "")
        real_kill = os.kill
        os.kill = lambda pid, sig: None if pid == live.pid else real_kill(pid, sig)
        try:
            res2 = C.kill_units(["rm-probe-r3c4b"], wait_s=0.2)
        finally:
            os.kill = real_kill
            live.kill()
            live.wait(5)
    finally:
        C._cgroup_pids, C._systemctl, C._procs = real
    check(res[0]["dead"] is None and "UNVERIFIED" in res[0]["said"],
          "claim r3-4: an unreadable final cgroup reread is death UNVERIFIED", res)
    check(res2[0]["dead"] is False and live.pid in res2[0]["survivors"],
          "claim r3-4: a late member that does not die is named a survivor", res2)
    # 8. the fallback read covers descendant cgroups; an unreadable descendant is UNVERIFIED
    root = os.path.join(TMP, "cgfs")
    os.makedirs(os.path.join(root, "u.service", "child"))
    with open(os.path.join(root, "u.service", "cgroup.procs"), "w") as f:
        f.write("")
    with open(os.path.join(root, "u.service", "child", "cgroup.procs"), "w") as f:
        f.write("4242\n")
    real_root = C.CGROUP_ROOT
    C.CGROUP_ROOT = root
    try:
        got = C._procs("/u.service")
        os.makedirs(os.path.join(root, "u.service", "child2"))     # a cgroup with no readable cgroup.procs
        got2 = C._procs("/u.service")
    finally:
        C.CGROUP_ROOT = real_root
    check(list(got) == [4242] and got2.kind == "could_not_look", "claim r3-8: the cgroup read walks descendants; an "
          "unreadable one is could-not-look",
          (got, got2))
    # 5. two due escalation timers, or two concurrent kills, reap one detached run once
    for how in ("escalate", "stop"):
        fresh()
        u = "rm-detached-probe-r3c5-%s" % how
        started(u)
        t0 = time.time()
        reaps = []
        slow = lambda us: time.sleep(0.3) or dead(us)
        rp = lambda *x: reaps.append(1) or "-"
        if how == "escalate":
            C.stop(u, "write_now", "one", deadline_s=5, now=t0, escalator=noreap)
            C.stop(u, "write_now", "two", deadline_s=5, now=t0, escalator=noreap)
            ths = [threading.Thread(target=C.escalate, args=(u,), kwargs={"now": t0 + 10, "killer": slow, "reaper": rp})
                   for _ in range(2)]
        else:
            ths = [threading.Thread(target=C.stop, args=(u, "kill", "x%d" % i), kwargs={"killer": slow, "reaper": rp})
                   for i in range(2)]
        [x.start() for x in ths]
        [x.join() for x in ths]
        check(len(reaps) == 1, "claim r3-5: two concurrent %s kills of one detached run reap it once" % how, len(reaps))
    # 9. a failed escalation keeps the order deliverable and the escalate verb fails
    fresh()
    started("rm-probe-r3c9")
    t0 = time.time()
    C.stop("rm-probe-r3c9", "write_now", "order", deadline_s=5, now=t0, escalator=noreap)
    bad = lambda us: [{"unit": u, "dead": False, "ms": 1, "survivors": [1], "said": "SURVIVED: pids [1]"} for u in us]
    line = C.escalate("rm-probe-r3c9", now=t0 + 10, killer=bad, reaper=noreap)
    code, text = C.hook(unit="rm-probe-r3c9")
    check(line.startswith("ESCALATION FAILED") and code == 2 and "STOP ORDER" in text,
          "claim r3-9: after a failed escalation the hook still delivers the stop order", (line, code, text[:60]))
    # 10. hook commands survive a path with a space
    import shlex
    d = os.path.join(TMP, "with space")
    os.makedirs(d, exist_ok=True)
    p = os.path.join(d, "c.db")
    parts = shlex.split(C.hook_cmd("condition", "run_x", p))
    hk = json.loads(C.claude_settings(p))["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    check(parts[-1] == p and shlex.split(hk)[-1] == p, "claim r3-10: a db path with a space stays one argument",
          (parts, hk))
    # 11. a deadline under 1 s is refused, never silently none
    for v in ("0.5s", "0", "-3m"):
        try:
            C.parse_dur(v)
            got = "accepted"
        except C.Refused:
            got = "refused"
        check(got == "refused", "claim r3-11: --deadline %s is refused" % v, got)
    check(C.parse_dur("90s") == 90 and C.parse_dur("5m") == 300, "a whole deadline still parses")
    # 7. the census: a builder called beside launch_unit, an alias run directly, two literals on one line
    root = os.path.join(TMP, "mutant3", "rimflow")
    os.makedirs(root)
    with open(os.path.join(root, "detached_helper.py"), "w") as f:
        f.write("import control as C\n\ndef launch_argv(rec):\n    return ['systemd-run', '--user', 'x']\n\n"
                "def mixed(runner):\n    C.launch_unit(['true'], {'family': 'probe'})\n    runner(launch_argv({}))\n\n"
                "def good(spec):\n    C.launch_unit(launch_argv({}), spec)\n")
    with open(os.path.join(root, "alias.py"), "w") as f:
        f.write("import subprocess\nimport control as C\n\ndef go(spec):\n"
                "    argv = ['systemd-run', '--user', 'true']\n    C.launch_unit(argv, spec)\n    alias = argv\n"
                "    subprocess.run(alias)\n\n"
                "def only_alias(spec):\n    argv = ['systemd-run', '--user', 'true']\n    alias = argv\n"
                "    C.launch_unit(alias, spec)\n\n"
                "def same_line(spec):\n    C.launch_unit(['systemd-run', 'a'], spec); subprocess.run(['systemd-run', 'b'])\n")
    m = C.call_sites(os.path.dirname(root))
    check(len(m) == 5 and not any(s_["routed"] for s_ in m), "claim r3-7: a builder's literal, an alias and two "
          "literals on one line are each unrouted", [(s_["func"], s_["line"], s_["routed"]) for s_ in m])


def t_review_round_four_p1():
    """Codex's review of the round-three fix (RIMMANDRAKE_SPLIT_CONTROL_REVIEW_ROUND_FOUR_FIFTEEN_UNTRIED): its three P1s
    and two could-not-look-read-as-none findings, each red on 16ded1e1fb; the other ten are on that item."""
    dead = lambda us: [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "1 process(es) killed"} for u in us]
    none_running = lambda us: [{"unit": u, "dead": None, "ms": 1, "survivors": [], "said": "nothing was running in it"}
                               for u in us]
    # P1 #1: a second, later kill of a run already killed does not reap it again
    fresh()
    a = C.admit(spec("rm-detached-probe-r4c1"))
    C.condition(a["run"])
    reaps = []
    rp = lambda *x: reaps.append(1) or "-"
    C.stop("rm-detached-probe-r4c1", "kill", "first", killer=dead, reaper=rp)
    C.stop("rm-detached-probe-r4c1", "kill", "second", killer=none_running, reaper=rp)
    check(len(reaps) == 1, "claim r4-1: a later kill of a run already killed does not reap it again", len(reaps))
    # P1 #2: `<unit>.service` names the same run (its claude scope included)
    fresh()
    a = C.admit(spec("rm-role-probe-r4c2", extra_units=["claude-seat-BENCH-rm-role-probe-r4c2.scope"]))
    C.condition(a["run"])
    killed = []
    C.stop("rm-role-probe-r4c2.service", "kill", "suffixed", killer=lambda us: killed.append(list(us)) or dead(us),
           reaper=lambda *x: "-")
    check(killed and killed[0][0] == "rm-role-probe-r4c2" and "claude-seat-BENCH-rm-role-probe-r4c2.scope" in killed[0]
          and C.run_state(a["run"])["state"] == "killed",
          "claim r4-2: stop <unit>.service finds the run and its claude scope", (killed, C.run_state(a["run"])["state"]))
    # #12: pipe off cannot read the live runs: says UNVERIFIED, never "no run is live"
    fresh()
    real_q = C._q

    def q(sql, args=(), p=None, one=False):
        if "state='started'" in sql:
            raise C.Unreadable("probe: locked")
        return real_q(sql, args, p, one)
    C._q = q
    try:
        rc, buf = None, io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = C.main(["off", "Graffiti", "--why", "claim r4-12"])
    finally:
        C._q = real_q
    out = buf.getvalue()
    check(rc == 0 and "UNVERIFIED" in out and "no run is live" not in out,
          "claim r4-12: an off that cannot read the live runs says so", out)
    # #11: doctor with a failed integrity check is not OK
    real_read = C.read

    class Fake:
        def __init__(self, c):
            self.c = c

        def execute(self, sql, *a):
            if "quick_check" in sql:
                return types_ns(fetchone=lambda: ("*** in database main ***\nPage 3: btreeInitPage() returns error",))
            return self.c.execute(sql, *a)

        def close(self):
            self.c.close()
    import types
    types_ns = lambda **k: types.SimpleNamespace(**k)
    C.read = lambda p=None, timeout=1.5: Fake(real_read(p, timeout))
    try:
        code, lines = C.doctor()
    finally:
        C.read = real_read
    check(code == C.UNREADABLE and "fix:" in " ".join(lines), "claim r4-11: doctor fails on a quick_check that is not ok",
          (code, lines))


def types_ns(**k):
    import types
    return types.SimpleNamespace(**k)


# ---------------------------------------------------------------- promises of the boundary page, by name
# design/specs/2026-11-18-pipeline-control-surface/boundary.md: a test here carries its promise's name.


def t_reused_name_runs_again():
    """Promise reused-name-runs-again: a launcher that reuses one unit name for every run (the stop-resume sweep, the
    testq wake) says so (`reuse_name`) and is admitted again once the earlier run is over. Any other name that ran is
    refused as DUPLICATE (a left-open run is continued once), and a live one is refused either way."""
    fresh()
    fake = lambda a, **k: subprocess.CompletedProcess(a, 0, "", "")
    argv = ["--user", "--quiet", "--collect", "--", "true"]
    r = C.launch_unit(argv, spec("rm-probe-again", reuse_name=True), runner=fake)
    C.condition(r.run)
    live = C.launch_unit(argv, spec("rm-probe-again", reuse_name=True), runner=fake)
    check(live.refused and "DUPLICATE" in live.stderr, "a reused name whose run is live is refused", live.stderr)
    C.ended(r.run, "success/exited/0")
    r2 = C.launch_unit(argv, spec("rm-probe-again", reuse_name=True), runner=fake)
    check(not getattr(r2, "refused", False) and r2.returncode == 0, "a reused name whose run ended is admitted again",
          getattr(r2, "why", None))
    C.condition(r2.run)
    C.ended(r2.run, "success/exited/0")
    once = ["--user", "--", "true"]
    r3 = C.launch_unit(once, spec("rm-probe-once"), runner=fake)
    C.condition(r3.run)
    C.ended(r3.run, "success/exited/0")
    r4 = C.launch_unit(once, spec("rm-probe-once"), runner=fake)
    check(r4.refused and "DUPLICATE" in r4.stderr, "a name that ran, not marked reused, is still refused", r4.stderr)
    with open(os.path.join(HERE, "stop_resume.py"), encoding="utf-8") as fh:
        check('"unit": SWEEP_UNIT, "reuse_name": True' in fh.read(), "stop_resume.py launches its sweep with reuse_name")


def t_end_receipt_outlives_its_clone():
    """Promise ended-run-is-recorded-ended (RIMMANDRAKE_END_GHOST_RUNS_STORE_SAYS_STARTED_SYSTEMD_GONE): a unit's end
    receipt named one control.py, in a clone that was gone by the time it ran (the run's own, returned before the
    receipt; or the launcher's, when the run's clone did not exist yet at launch), so 4 runs stayed `started` for good
    (measured 2026-11-19). The start check and end receipt fall through to a seat clone's control.py."""
    import shlex
    import types
    seat = os.path.join(TMP, "seatclone")
    os.makedirs(os.path.join(seat, "src", "RimMandrake"))
    os.symlink(HERE, os.path.join(seat, "src", "RimMandrake", "rimflow"))
    real = C.__file__
    for case in ("its own clone, returned before the receipt", "a clone that did not exist at launch"):
        fresh()
        rc = os.path.join(TMP, "goneclone")
        shutil.rmtree(rc, ignore_errors=True)
        if case.startswith("its own"):
            os.makedirs(os.path.join(rc, "src", "RimMandrake"))
            os.symlink(HERE, os.path.join(rc, "src", "RimMandrake", "rimflow"))
        got = []
        os.environ["RM_WRAPUP_SEAT_CLONES"] = seat
        C.__file__ = os.path.join(TMP, "deadlauncher", "control.py")    # the launcher's clone, returned too
        try:
            C.launch_unit(["--user", "--", "true"], spec("rm-probe-ghost"), p=DB, clone=rc,
                          runner=lambda a, **k: got.append(list(a)) or types.SimpleNamespace(returncode=0, stdout="",
                                                                                             stderr="", args=a))
        finally:
            C.__file__ = real
            os.environ.pop("RM_WRAPUP_SEAT_CLONES")
        shutil.rmtree(rc, ignore_errors=True)
        props = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in (got[0] if got else []) if a.startswith("Exec")}
        rid = "run_rm-probe-ghost"
        for prop, want in (("ExecCondition", "started"), ("ExecStopPost", "ended")):
            r = subprocess.run(shlex.split(props.get(prop, "false").lstrip("-")), capture_output=True, text=True,
                               timeout=30)
            st = (C.run_state(rid, DB) or {}).get("state")
            check(st == want, "%s: with %s gone, the unit's %s still records it %s" % (case, rc, prop, want),
                  (st, r.returncode, r.stderr[-200:]))
    # a ghost left from before the fix: reconcile (`pipe doctor`) ends a started run whose unit systemd reads gone,
    # its pending stop order done; a run whose unit cannot be read is left started and named unreadable
    fresh()
    fake = lambda a, **k: subprocess.CompletedProcess(a, 0, "", "")
    runs = {}
    for u in ("rm-probe-ghost-gone", "rm-probe-ghost-blind", "rm-probe-ghost-live"):
        runs[u] = C.launch_unit(["--user", "--", "true"], spec(u), runner=fake, p=DB).run
        C.condition(runs[u], p=DB)
    C.stop("rm-probe-ghost-gone", "at_easy_spot", "order", p=DB)
    seen = {"rm-probe-ghost-gone": False, "rm-probe-ghost-blind": None, "rm-probe-ghost-live": True}
    later = time.time() + 3600
    try:
        g = C.ghosts(DB, later, unit_loaded=seen.get)
    except AttributeError as e:
        g = {"gone": [], "unreadable": [], "err": str(e)}
    check([r["unit"] for r in g["gone"]] == ["rm-probe-ghost-gone"] and
          [r["unit"] for r in g["unreadable"]] == ["rm-probe-ghost-blind"],
          "ghosts: gone and unreadable are told apart, a live unit is neither", g)
    out = C.reconcile(DB, later, unit_loaded=seen.get)
    st = {u: C.run_state(r, DB)["state"] for u, r in runs.items()}
    stops = [x["state"] for x in C._q("SELECT state FROM stops", (), DB)]
    check(out == ["rm-probe-ghost-gone"] and st == {"rm-probe-ghost-gone": "ended", "rm-probe-ghost-blind": "started",
                                                   "rm-probe-ghost-live": "started"} and stops == ["done"],
          "reconcile ends only the gone run, and its stop order is done", (out, st, stops))


# The seven promises whose renamed test let a deliberate break pass (RIMMANDRAKE_HARDEN_PROMISE_TESTS_SEVEN_BREAKS_SLIPPED_PAST;
# acceptance/control_promise_breaks_accept.py): each now has a test of its own that checks the promise itself.

def _dead(us):
    return [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "1 process(es) killed"} for u in us]


def t_stop_reaches_the_agent():
    """A writing stop order is shown to the running agent after its next tool call, from the run's own clone: the
    PostToolUse hook exits 2 (the only exit whose text Claude Code shows the agent) with the order and its item."""
    fresh()
    u = "rm-probe-reach1"
    a = C.admit(spec(u, mod="Graffiti", item="RIMMANDRAKE_PROBE_STOP_REACHES_AGENT"))
    C.condition(a["run"])
    C.stop(u, "write_now", "reach test", deadline_s=60, escalator=lambda *x: "-")
    code, text = C.hook(DB, unit=u)
    check(code == 2 and "STOP ORDER, write now" in text and "RIMMANDRAKE_PROBE_STOP_REACHES_AGENT" in text,
          "the hook hands a write-now order to the agent: exit 2, the order and its item", (code, text[:120]))
    check(C._q("SELECT state FROM stops WHERE unit=?", (u,), one=True)["state"] == "seen", "the order reads seen")
    rc = os.path.join(TMP, "reachclone")    # the run's own clone: its rimflow is this one, by a link
    os.makedirs(os.path.join(rc, "src", "RimMandrake"), exist_ok=True)
    if not os.path.exists(os.path.join(rc, "src", "RimMandrake", "rimflow")):
        os.symlink(HERE, os.path.join(rc, "src", "RimMandrake", "rimflow"))
    cmd = json.loads(C.claude_settings(DB, clone=rc))["hooks"]["PostToolUse"][0]["hooks"][0]["command"]
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30, env=dict(os.environ, RM_ROLE_UNIT=u))
    check(os.path.join(rc, "src", "RimMandrake", "rimflow", "control.py") in cmd and r.returncode == 2 and
          "STOP ORDER, write now" in r.stderr, "the run clone's hook command exits 2 with the order on stderr",
          (cmd[-80:], r.returncode, r.stderr[:120]))
    u2 = "rm-probe-reach2"
    b = C.admit(spec(u2, mod="Graffiti"))
    C.condition(b["run"])
    stopped = C.stop(u2, "at_easy_spot", "reach test easy", escalator=lambda *x: "-")
    code, text = C.hook(DB, unit=u2)
    check(code == 2 and "STOP ORDER, at the next easy spot" in text, "an at-easy-spot order reaches it too: exit 2",
          (code, text[:120]))
    undone = C.undo(stopped["act"]["id"], "withdraw the order")
    code, text = C.hook(DB, unit=u2)
    check(undone["ok"] and "remains VOID" in undone["line"],
          "undo names the run whose trials were voided at the stop", undone["line"])
    check(code == 2 and "STOP ORDER WITHDRAWN" in text and "remains VOID" in text and "fresh run" in text,
          "the withdrawn-order message says a counted result needs a new run", (code, text))
    check(C._q("SELECT act FROM voids WHERE run=?", (b["run"],), one=True)["act"] == stopped["act"]["id"],
          "undo of the order preserves the recorded void")


def t_kill_verified_dead():
    """--kill reports "killed" only after every process is seen gone; a survivor is reported and nothing is recorded
    killed. The survivor is made by the real kill_units over a stand-in cgroup whose process is read as alive."""
    fresh()
    child = subprocess.Popen(["/bin/sleep", "30"])
    real = (C._cgroup_pids, C._systemctl, C._alive)
    C._cgroup_pids = lambda unit: (P.value([child.pid]), "/probe-kill-verified")
    C._systemctl = lambda args, timeout=10: (0, "")
    try:
        for alive, want in ((lambda pid: True, "survivor"), (real[2], "dead")):
            fresh()
            u = "rm-detached-probe-killverified-%s" % want
            a = C.admit(spec(u, mod="Graffiti"))
            C.condition(a["run"])
            reaped = []
            C._alive = alive
            r = C.stop(u, "kill", "kill verified test", killer=lambda us: C.kill_units(us, wait_s=0.05),
                       reaper=lambda *x: reaped.append(x) or "reaped")
            row = r["units"][0]
            state = C.run_state(a["run"])["state"]
            if want == "survivor":
                check(not row["ok"] and "SURVIVED" in row["said"] and state == "started" and not reaped,
                      "a survivor is reported, its run is not recorded killed and nothing is reaped",
                      (row, state, reaped))
            else:
                check(row["ok"] and row["dead"] and state == "killed" and reaped,
                      "with every process gone the run reads killed", (row, state))
    finally:
        C._cgroup_pids, C._systemctl, C._alive = real
        child.kill()
        child.wait()


def t_killed_run_needs_no_hand_step():
    """A killed detached run's record is closed and its clone returned by `pipe stop --kill` itself: control.py's own
    kill path (no reaper passed) marks the record finished/killed and starts the `<unit>-return` unit that runs
    finish and the clone's return. That unit's systemd-run is caught here, never started."""
    import detached_helper as DH
    fresh()
    st = os.path.join(TMP, "dstate-nohand")
    os.makedirs(os.path.join(st, "detached"), exist_ok=True)
    unit = "rm-detached-bench-probe-no-hand-step-1"
    clone = os.path.join(TMP, "pool", "clones", "RIMMANDRAKE_PROBE_NO_HAND_STEP.det")
    os.makedirs(clone, exist_ok=True)
    DH.write_record({"unit": unit, "seat": "BENCH", "item": "RIMMANDRAKE_PROBE_NO_HAND_STEP", "clone": clone,
                     "model": "opus", "at": time.time() - 60, "state": st, "status": "running",
                     "clone_how": "given " + clone, "out": os.path.join(st, "detached", unit + ".out.json"),
                     "err": os.path.join(st, "detached", unit + ".err")}, st)
    a = C.admit(spec(unit, family="detached", mod="Graffiti"))
    C.condition(a["run"])
    started, real_run = [], subprocess.run

    def run(argv, *k, **kw):
        if argv and argv[0] in ("systemd-run", "systemctl"):
            started.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *k, **kw)
    os.environ["RM_DISPATCHER_STATE"] = st
    subprocess.run = run
    try:
        r = C.stop(unit, "kill", "no hand step test", killer=_dead)
    finally:
        subprocess.run = real_run
        os.environ.pop("RM_DISPATCHER_STATE", None)
    rec = DH.read_record(unit, st) or {}
    check(C.run_state(a["run"])["state"] == "killed" and rec.get("status") == "finished" and
          str(rec.get("result")).startswith("killed"), "the kill itself closes the detached record (finished, killed)",
          (C.run_state(a["run"])["state"], rec.get("status"), r["units"][0].get("bookkeeping")))
    ret = [x for x in started if x[0] == "systemd-run" and unit + "-return" in x]
    check(ret and ret[0][-2:] == ["reap", unit], "and starts the unit that returns its clone (control.py reap)",
          started)


def t_killed_run_return_unit_finds_a_big_root_clone():
    """The `<unit>-return` unit of an escalated kill gives back a clone on the machine's large volume. The escalating
    process (a timer unit) does not carry RM_BIG_ROOT, so the return unit read the fast root alone and left the clone
    alone as "not a pool clone this helper made" (SteveDesktop 2026-12-12 3:16 AM PST, two runs). The run's record names
    the clone; the return unit gets RM_BIG_ROOT from it. Harm guarded: a killed run's clone held for good."""
    import detached_helper as DH
    fresh()
    st = os.path.join(TMP, "dstate-bigroot")
    os.makedirs(os.path.join(st, "detached"), exist_ok=True)
    unit = "rm-detached-bench-probe-big-root-return-1"
    big = os.path.join(TMP, "bigvol")
    clone = os.path.join(big, "runs", "clones", "RIMMANDRAKE_PROBE_BIG_ROOT_RETURN.det")
    os.makedirs(clone, exist_ok=True)
    DH.write_record({"unit": unit, "seat": "BENCH", "item": "RIMMANDRAKE_PROBE_BIG_ROOT_RETURN", "clone": clone,
                     "model": "opus", "at": time.time() - 60, "state": st, "status": "running",
                     "clone_how": "made " + clone, "out": os.path.join(st, "detached", unit + ".out.json"),
                     "err": os.path.join(st, "detached", unit + ".err")}, st)
    started, real_run = [], subprocess.run

    def run(argv, *k, **kw):
        if argv and argv[0] in ("systemd-run", "systemctl"):
            started.append(list(argv))
            return subprocess.CompletedProcess(argv, 0, "", "")
        return real_run(argv, *k, **kw)
    saved = {k: os.environ.pop(k, None) for k in ("RM_BIG_ROOT", "RM_DETACHED_POOL")}
    os.environ["RM_DISPATCHER_STATE"] = st
    subprocess.run = run
    try:
        C.reap_detached({"unit": unit}, {"id": "ct_probe"}, "escalated")
    finally:
        subprocess.run = real_run
        os.environ.pop("RM_DISPATCHER_STATE", None)
        for k, v in saved.items():
            if v is not None:
                os.environ[k] = v
    ret = [x for x in started if x[0] == "systemd-run" and unit + "-return" in x]
    sets = [x[i + 1] for x in ret[:1] for i, w in enumerate(x) if w == "--setenv"]
    check(ret and "RM_BIG_ROOT=" + big in sets,
          "the return unit of a killed run gets RM_BIG_ROOT from the clone its record names", sets)


def t_probe_never_lies():
    """A failed `systemctl` call and an unreadable cgroup.procs read as "could not look", never as "nothing there"."""
    real_sc, real_root = C._systemctl, C.CGROUP_ROOT
    detail = "Failed to connect to bus: " + "x" * 150 + " No such file or directory"
    C._systemctl = lambda args, timeout=10: (1, detail)
    try:
        pids, why = C._cgroup_pids("rm-probe-blind1")
        res = C.kill_units(["rm-probe-blind1"], wait_s=0)
    finally:
        C._systemctl = real_sc
    check(pids.kind == "could_not_look" and "systemctl show failed" in pids.cause and why == "",
          "a failed systemctl show reads could not look, not empty", (pids, why))
    check(pids.cause == "systemctl show failed (rc 1): " + detail, "the failed probe keeps the whole cause", pids)
    check(res[0]["dead"] is None and "UNVERIFIED" in res[0]["said"] and "nothing was running" not in res[0]["said"],
          "and the kill says death UNVERIFIED, never nothing was running", res)
    root = os.path.join(TMP, "cgroot")
    os.makedirs(os.path.join(root, "probe.slice", "rm-probe-blind2.service"), exist_ok=True)
    os.makedirs(os.path.join(root, "probe.slice", "empty.service"), exist_ok=True)
    with open(os.path.join(root, "probe.slice", "empty.service", "cgroup.procs"), "w") as f:
        f.write("")
    C.CGROUP_ROOT = root
    try:
        blind = C._procs("/probe.slice/rm-probe-blind2.service")
        empty = C._procs("/probe.slice/empty.service")
        gone = C._procs("/probe.slice/gone.service")
    finally:
        C.CGROUP_ROOT = real_root
    check((blind.kind, empty.kind, gone.kind) == ("could_not_look", "empty", "empty"), "a cgroup without a readable"
          " cgroup.procs reads could not look;"
          " an empty one and a gone one read empty", (blind, empty, gone))
    fresh()     # slice review 17: a store whose write lock is held is not reported healthy by `pipe doctor`
    h = sqlite3.connect(DB, isolation_level=None)
    h.execute("BEGIN IMMEDIATE")
    try:
        code, lines = C.doctor()
    finally:
        h.execute("ROLLBACK")
        h.close()
    check(code == C.UNREADABLE and "locked" in lines[0], "slice review 17: pipe doctor on a write-locked store says "
          "locked, never ok", (code, lines[:1]))


def t_race():
    fresh()
    a = C.admit(spec("rm-probe-r1", mod="Graffiti"))
    check(a["ok"], "admit reserves")
    r = C.switch("all", True, "pause between admit and start")
    check(r["cancelled"] == ["rm-probe-r1"], "pipe off cancels the unstarted run in the same transaction", r)
    code, line = C.condition(a["run"])
    check(code == 1 and "REFUSED" in line, "its unit's condition then refuses it", (code, line))
    check(C.run_state(a["run"])["state"] == "cancelled", "the run reads cancelled, never running")
    C.switch("all", False, "resume")
    b = C.admit(spec("rm-probe-r2", mod="Graffiti"))
    code, _ = C.condition(b["run"])
    check(code == 0, "a run whose condition passed before the pause starts")
    C.switch("all", True, "pause after start")
    check(C.run_state(b["run"])["state"] == "started", "a pause after start leaves the started run reported live")
    rc, out, _ = pipe("off", "all", "--why", "again")
    check("1 run(s) live" in out and "pipe stop" in out, "pipe off names the live run and the three stop commands", out)
    if not systemd_ok():
        UNRUN.append("race with a real unit: no user systemd here")
        return
    fresh()
    mark = os.path.join(TMP, "race-mark")

    def runner_pausing(argv, **kw):     # the pause lands after admit, before systemd-run starts the unit
        C.switch("all", True, "pause inside the launch")
        return subprocess.run(argv, **kw)
    res = C.launch_unit(["--user", "--quiet", "--collect",
                         "--", "/bin/sh", "-c", "touch " + mark], spec("rm-probe-race-a"), runner=runner_pausing,
                        capture_output=True, text=True, timeout=30)
    time.sleep(0.3)
    check(res.refused and res.returncode == C.LAUNCH_REFUSED_RC, "real unit, pause before start: the launcher gets "
                                                                   "REFUSED, never rc 0", (res.returncode, res.stderr))
    check(not os.path.exists(mark), "real unit, pause before start: its payload never ran")
    C.switch("all", False, "resume")
    res = C.launch_unit(["--user", "--quiet", "--collect",
                         "--", "/bin/sh", "-c", "touch %s; sleep 2" % mark], spec("rm-probe-race-b"), capture_output=True,
                        text=True, timeout=30)
    check(res.returncode == 0 and not res.refused, "real unit, no pause: it starts", (res.returncode, res.stderr))
    wait_for(lambda: os.path.exists(mark), 5)
    C.switch("all", True, "pause after start")
    check(os.path.exists(mark) and C.run_state("rm-probe-race-b")["state"] == "started",
          "real unit, pause after start: its payload ran and it reads started (live)")
    wait_for(lambda: C.run_state("rm-probe-race-b")["state"] == "ended", 10)
    check(C.run_state("rm-probe-race-b")["state"] == "ended", "its ExecStopPost records it ended")


# ---------------------------------------------------------------- one look, two callers; settle and void once

def t_stop_review_fixes():
    """Codex review, 2026-11-18: a kill with a survivor is never recorded killed (its clone kept); `pipe
    init` in a test process never creates the live store."""
    fresh()
    a = C.admit(spec("rm-detached-probe-survivor-1", mod="Graffiti"))
    C.condition(a["run"])
    reaped = []
    r = C.stop("Graffiti", "kill", "survivor test", killer=lambda us: [
        {"unit": u, "dead": False, "ms": 1000, "survivors": [4242], "said": "SURVIVED: pids [4242]"} for u in us],
        reaper=lambda *x: reaped.append(x) or "reaped")
    check(not r["units"][0]["ok"] and C.run_state(a["run"])["state"] == "started" and not reaped,
          "a kill that leaves a survivor is not recorded killed and its clone is not returned", r["units"])
    init_tmp = os.path.join(TMP, "init_tmp")
    os.makedirs(init_tmp, exist_ok=True)
    env = {k: v for k, v in os.environ.items() if k != "RM_CONTROL_DB"}
    env["RM_UNDER_SELFTEST"] = "1"
    env["TMPDIR"] = init_tmp
    r2 = subprocess.run([PY, TOOL, "init"], capture_output=True, text=True, env=env, timeout=30)
    check(r2.returncode == 0 and C.DEFAULT_DB not in r2.stdout and "rm-control-selftest" in r2.stdout,
          "pipe init in a test process makes a test store, never the live one", r2.stdout)
    check(os.listdir(init_tmp) == [],
          "a test process's auto-created control store leaves its TMPDIR empty on exit", os.listdir(init_tmp))


def t_crash():
    fresh()
    child = ("import sys, os; sys.path.insert(0, %r); import control as C; "
             "a = C.admit({'family': 'probe', 'unit': 'rm-probe-crash1', 'mod': 'Graffiti'}); os._exit(0)" % HERE)
    subprocess.run([PY, "-c", child], timeout=30)
    gone = C.reconcile(min_age_s=0, unit_loaded=lambda u: False)
    check(gone == ["rm-probe-crash1"], "a launcher that died after admit: reconcile abandons its run", gone)
    code, _ = C.condition("run_rm-probe-crash1")
    check(code == 1, "an abandoned run's unit, if it ever starts, is refused (fenced)")
    check(C.reconcile(min_age_s=0, unit_loaded=lambda u: None) == [], "a blind systemd read abandons nothing")
    if not systemd_ok():
        UNRUN.append("crash after start with a real unit: no user systemd here")
        return
    child2 = ("import sys, os, subprocess; sys.path.insert(0, %r); import control as C\n"
              "def run(argv, **kw):\n    r = subprocess.run(argv, **kw); os._exit(0)\n"
              "C.launch_unit(['--user', '--quiet', '--collect', '--', '/bin/sleep',"
              " '1'], {'family': 'probe', 'unit': 'rm-probe-crash2', 'mod': 'Graffiti'}, "
              "runner=run, capture_output=True, text=True, timeout=30)" % HERE)
    subprocess.run([PY, "-c", child2], timeout=60)
    wait_for(lambda: (C.run_state("rm-probe-crash2") or {}).get("state") == "ended", 10)
    rows = C._q("SELECT * FROM runs WHERE unit='rm-probe-crash2'")
    check(len(rows) == 1 and rows[0]["state"] == "ended", "a launcher that died after the unit started: exactly one "
                                                          "run, recorded ended by its unit", rows)
    res = C.launch_unit(["--user", "--", "true"], spec("rm-probe-crash2"),
                        runner=lambda *x, **k: (_ for _ in ()).throw(AssertionError("ran")))
    check(res.refused and "DUPLICATE" in res.stderr, "a retry under the same unit is refused as DUPLICATE, never run",
          res.stderr)


def t_his_hold_refuses_launch():
    """Promise his-hold-refuses-launch: a new hold after a lift holds again, even on the same day with other words
    (round-four claim 10: the import's key had no words, so the new hold was read as already imported)."""
    fresh()
    hf = os.path.join(TMP, "holds_again.json")

    def OH_import(path):
        with open(path, encoding="utf-8") as f:
            C.import_owner({h["mod"]: h for h in json.load(f)["holds"]}, p=DB)

    def write(said):
        with open(hf, "w", encoding="utf-8") as f:
            json.dump({"holds": [{"mod": "Graffiti", "date": "2026-11-18", "said": said}]}, f)
    write("stop Graffiti")
    OH_import(hf)
    check("HELD BY OWNER" in (C.blocked(spec("h1", mod="Graffiti")) or ""), "his hold refuses the launch")
    rev1 = C._q("SELECT v FROM meta WHERE k='rev'", one=True)["v"]
    OH_import(hf)
    check(C._q("SELECT v FROM meta WHERE k='rev'", one=True)["v"] == rev1, "the same hold imported twice writes nothing")
    C.lift_owner("Graffiti", "go on", date="2026-11-18", held_said="stop Graffiti")
    check(C.blocked(spec("h2", mod="Graffiti")) is None, "his lift opens it at once")
    OH_import(hf)
    check(C.blocked(spec("h3", mod="Graffiti")) is None, "a stale file row of the lifted hold does not hold again")
    write("no, stop it again")
    OH_import(hf)
    b = C.blocked(spec("h4", mod="Graffiti")) or ""
    check("no, stop it again" in b, "a new hold the same day, with other words, holds again with his new words", b)
    # the same words again, the same day, after a lift: still a new hold (the hold's own replay key once matched it)
    C.hold_owner("Graffiti", "pause Graffiti", date="2026-11-28")
    C.hold_owner("Graffiti", "pause Graffiti", date="2026-11-28")
    n1 = C._q("SELECT COUNT(*) AS n FROM acts WHERE kind='hold' AND scope='mod:Graffiti'", one=True)["n"]
    C.lift_owner("Graffiti", "go on again", date="2026-11-28")
    r = C.hold_owner("Graffiti", "pause Graffiti", date="2026-11-28")
    b = C.blocked(spec("h5", mod="Graffiti")) or ""
    check(not r.get("replayed") and "pause Graffiti" in b and C.mod_holds().get("Graffiti", {}).get("store"),
          "a new hold after a lift, the same day with the same words, holds again", (r, b))
    C.hold_owner("Graffiti", "pause Graffiti", date="2026-11-28")
    n2 = C._q("SELECT COUNT(*) AS n FROM acts WHERE kind='hold' AND scope='mod:Graffiti'", one=True)["n"]
    check(n2 == n1 + 1, "the same hold sent twice while it holds is written once (before and after a lift)", (n1, n2))


def t_every_change_is_an_act():
    """Each change is one record: who, when (Pacific), why, before, after. A write prints at most 3 lines; `pipe undo`
    reverses an act or refuses naming the later acts in its way. `before` is the OFF row a second off
    overwrote (its why and act)."""
    fresh()
    act = lambda aid: C._q("SELECT * FROM acts WHERE id=?", (aid,), one=True)
    o1 = C.switch("mod:Graffiti", True, "first off")["act"]
    o2 = C.switch("mod:Graffiti", True, "second off")["act"]
    on = C.switch("mod:Graffiti", False, "on again")["act"]
    rows = [act(x["id"]) for x in (o1, o2, on)]
    check(len(C._q("SELECT id FROM acts")) == 3, "three changes are three acts", len(C._q("SELECT id FROM acts")))
    check(all(r["who"] == C.who() and r["at_pacific"] == C.pac(r["ts"]) and r["why"] for r in rows),
          "every act records who, when in Pacific, and why", [(r["who"], r["at_pacific"], r["why"]) for r in rows])
    b = [json.loads(r["before"]) for r in rows]
    check(b[0] is None and (b[1] or {}).get("why") == "first off" and (b[1] or {}).get("act") == o1["id"] and
          (b[2] or {}).get("why") == "second off", "an off's and an on's before is the switch row they replaced", b[:3])
    af = [json.loads(r["after"]) for r in rows]
    check(af[1].get("why") == "second off", "and their after is what they wrote", af)
    rc, out, _ = pipe("off", "Cauldron", "--why", "three lines")
    lines = [x for x in out.splitlines() if x.strip()]
    last = C._q("SELECT * FROM acts ORDER BY rev DESC LIMIT 1", one=True)
    check(rc == 0 and len(lines) <= 3 and last["id"] in out and last["why"] == "three lines",
          "a write prints at most 3 lines, naming its act", lines)
    a1 = C.switch("mod:Pyrelands", True, "one")["act"]
    a2 = C.switch("mod:Pyrelands", True, "two")["act"]
    u = C.undo(a1["id"], "undo the first")
    check(not u["ok"] and a2["id"] in u["why"], "undo refuses an act with a later act in its way, naming it", u)


def t_before_is_read():
    """`pipe log` prints each act's before beside its after; `pipe undo` of an OFF laid over an earlier OFF puts that
    earlier OFF back (its why and act), not ON; a lone OFF undoes to ON."""
    fresh()
    o1 = C.switch("mod:Graffiti", True, "first off: the earlier reason")["act"]
    o2 = C.switch("mod:Graffiti", True, "second off laid over it")["act"]
    lines = C.log(5)
    mine = [x for x in lines if x.startswith(o2["id"])]
    check(len(mine) == 1 and o1["id"] in mine[0] and "first off" in mine[0] and "second off" in mine[0],
          "pipe log prints an act's before (the OFF it replaced) beside its after", lines)
    u = C.undo(o2["id"], "undo the second off")
    sw = C._q("SELECT * FROM switches WHERE scope='mod:Graffiti' AND layer='control'", one=True)
    check(u["ok"] and sw is not None and sw["act"] == o1["id"] and sw["why"].startswith("first off"),
          "undo of an off over an earlier off restores that earlier off from its before", (u, sw and dict(sw)))
    check("first off" in (u["line"] or "") and o1["id"] in (u["line"] or ""), "and its line names what it put back",
          u["line"])
    u1 = C.undo(o1["id"], "undo the restored first off")
    check(u1["ok"] and C._q("SELECT * FROM switches WHERE scope='mod:Graffiti' AND layer='control'", one=True) is None,
          "undo of the restored lone off leaves the scope ON", u1)


def t_same_command_twice():
    """A void or a keyed command sent twice has the effect of once: the keyed ones by their --idem key, from Python and from the `pipe` command line."""
    fresh()
    n = lambda kind: len(C._q("SELECT id FROM acts WHERE kind=?", (kind,)))
    r1 = C.switch("mod:Cauldron", True, "twice off", idem="k-off")
    r2 = C.switch("mod:Cauldron", True, "twice off", idem="k-off")
    check(n("off") == 1 and r2["replayed"] and r2["act"]["id"] == r1["act"]["id"], "an off sent twice is one act",
          (n("off"), r2.get("replayed")))
    a = C.admit(spec("rm-probe-twice1", mod="Graffiti"))
    C.condition(a["run"])
    C.stop("rm-probe-twice1", "at_easy_spot", "twice stop", escalator=lambda *x: "-", idem="k-stop")
    r = C.stop("rm-probe-twice1", "at_easy_spot", "twice stop", escalator=lambda *x: "-", idem="k-stop")
    check(r["replayed"] and len(C._q("SELECT id FROM stops WHERE unit='rm-probe-twice1'")) == 1,
          "a stop sent twice writes one order", r)
    outs = [pipe("off", "Pyrelands", "--why", "twice cli", "--idem", "k-cli") for _ in range(2)]
    check([o[0] for o in outs] == [0, 0] and len(C._q("SELECT id FROM acts WHERE idem='k-cli'")) == 1,
          "pipe off --idem sent twice from the command line is one act", [o[1][-120:] for o in outs])
    C.void("run_twice", "void")
    C.void("run_twice", "void again")
    check(C._q("SELECT COUNT(*) n FROM voids WHERE run='run_twice'", one=True)["n"] == 1, "a void sent twice is one void")


def t_permit_never_ghosts():
    """Promise permit-never-ghosts (RIMMANDRAKE_FORECAST_ON_SHARED_PLANNER_DROPIN_MIRROR_DEADMAN): the permit follows
    every `all` switch, the CLI's or a caller's, and a timed all-off that expires by itself is caught at the next
    admitted launch, so a drop-in-gated unit is never skipped while its run sits `admitted` (a ghost)."""
    fresh()
    permit = C.permit_path(DB)
    open(permit, "w").close()
    now = time.time()
    C.switch("all", True, "permit probe: timed", until=now + 60, now=now)
    check(not os.path.exists(permit), "a Python-level switch on all removes the permit (no CLI needed)")
    C.switch("all", False, "permit probe: on")
    check(os.path.exists(permit), "a Python-level switch back on writes the permit")
    C.switch("all", True, "permit probe: timed again", until=time.time() + 1)
    time.sleep(1.2)
    ran = []
    C.launch_unit(["--", "true"], spec("rm-probe-permit-a"),
                  runner=lambda a, **k: ran.append(a) or subprocess.CompletedProcess(a, 0, "", ""))
    check(ran and os.path.exists(permit), "after a timed all-off expires, the next admitted launch re-writes the permit",
          (ran, os.path.exists(permit)))
    fresh()     # slice review 13: `pipe stop all` and an undone `off all` move the permit too
    C.permit_sync(p=DB)
    C.stop("all", "at_easy_spot", "permit probe: stop all")
    check(not os.path.exists(permit), "slice review 13: pipe stop all removes the permit")
    fresh()
    C.permit_sync(p=DB)
    r = C.switch("all", True, "permit probe: off all")
    C.undo(r["act"]["id"], "permit probe: undo the off")
    check(os.path.exists(permit), "slice review 13: undoing off all writes the permit back")
    fresh()     # 2026-12-21: `pipe off all --provider codex --except-kind art` removed the permit; every Claude launch skipped
    C.permit_sync(p=DB)
    C.switch("all", True, "permit probe: codex art only", extra={"provider": "codex", "except_kind": ["art"]})
    C.permit_sync(p=DB)
    check(os.path.exists(permit), "a provider-scoped off all keeps the permit (only that provider's door closes)")


def t_review_claims_eight():
    """The eight Codex claims on control.py (RIMMANDRAKE_SPLIT_CONTROL_STORE_REVIEW_CLAIMS_EIGHT_UNTRIED), each a red
    case on the base it was filed against; claim 4 did not reproduce and is kept as a guard with a real unit."""
    fresh()
    real_sc = C._systemctl
    # 1. a failed `systemctl show` is "could not look", never "nothing was running"
    C._systemctl = lambda args, timeout=10: (1, "Failed to connect to bus: No such file or directory")
    try:
        res = C.kill_units(["rm-probe-claim1"], wait_s=0)
    finally:
        C._systemctl = real_sc
    check(res[0]["dead"] is None and "nothing was running" not in res[0]["said"] and "UNVERIFIED" in res[0]["said"],
          "claim 1: a failed cgroup read is death UNVERIFIED, never nothing was running", res)
    # 2. an emergency kill (store unreadable) still finds the run's claude scope by its name
    calls = []
    C._systemctl = lambda args, timeout=10: (0, "claude-seat-BENCH-rm-role-probe-claim2.scope loaded active running x\n"
                                             if args[0] == "list-units" else "")
    try:
        r = C.stop("rm-role-probe-claim2", "kill", "claim 2", p=os.path.join(TMP, "nostore.db"),
                   killer=lambda us: calls.append(list(us)) or [
                       {"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "1 process(es) killed"} for u in us])
    finally:
        C._systemctl = real_sc
    check(calls and "claude-seat-BENCH-rm-role-probe-claim2.scope" in calls[0] and not r["store"],
          "claim 2: an emergency kill with the store unreadable kills the run's claude scope too", calls)
    C._systemctl = lambda args, timeout=10: (1, "Failed to connect to bus") if args[0] == "list-units" else (0, "")
    try:
        r = C.stop("rm-role-probe-claim2b", "kill", "claim 2b", p=os.path.join(TMP, "nostore.db"),
                   killer=lambda us: [{"unit": u, "dead": None, "ms": 1, "survivors": [],
                                       "said": "nothing was running in it"} for u in us])
    finally:
        C._systemctl = real_sc
    check(not r["units"][0]["ok"] and "UNVERIFIED" in r["units"][0]["said"],
          "claim 2: a claude scope that cannot be listed leaves the kill UNVERIFIED, never ok", r["units"])
    # 3. a unit-targeted stop fences an admitted (unstarted) run: its later start check refuses it
    fresh()
    a = C.admit(spec("rm-probe-claim3", mod="Graffiti"))
    C.stop("rm-probe-claim3", "kill", "claim 3", killer=lambda us: [
        {"unit": u, "dead": None, "ms": 1, "survivors": [], "said": "nothing was running in it"} for u in us],
        reaper=lambda *x: "-")
    code, line = C.condition(a["run"])
    check(code == 1,
          "claim 3: after `pipe stop <unit> --kill` an admitted run's unit is refused at start",
          (code, line))
    # 5. a failed launch can be admitted again under its name
    fresh()
    sp = spec("rm-probe-claim5", mod="Graffiti")
    a = C.admit(sp)
    C._mark(a["run"], "fail_launch", "claim 5")
    try:
        b = C.admit(sp)
        got = b["ok"]
    except C.Unreadable as e:
        got = "Unreadable: %s" % e
    check(got is True,
          "claim 5: a fail_launch run is re-admitted (not an unreadable store)", got)
    # 6. escalate acts only on an order whose deadline has passed, and names that order
    fresh()
    a = C.admit(spec("rm-probe-claim6", mod="Graffiti"))
    C.condition(a["run"])
    t0 = time.time()
    C.stop("rm-probe-claim6", "write_now", "claim 6 first", deadline_s=60, now=t0, escalator=lambda *x: "-")
    C.stop("rm-probe-claim6", "at_easy_spot", "claim 6 second", now=t0 + 1, escalator=lambda *x: "-")
    killed = []
    kill_ok = lambda us: killed.append(us) or [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "killed"}
                                               for u in us]
    early = C.escalate("rm-probe-claim6", now=t0 + 10, killer=kill_ok, reaper=lambda *x: "-")
    check(not killed and "ESCALATED" not in early, "claim 6: an escalation before any order's deadline kills nothing",
          early)
    C.escalate("rm-probe-claim6", now=t0 + 61, killer=kill_ok, reaper=lambda *x: "-")
    rows = {r["why"]: r["state"] for r in C._q("SELECT why, state FROM stops WHERE unit='rm-probe-claim6'")}
    check(killed and rows.get("claim 6 first") == "escalated" and rows.get("claim 6 second") != "escalated",
          "claim 6: the escalation names the order whose deadline passed, not the newest", rows)
    # 8. a unit skipped at its start check (store unreadable) and then ended is not left admitted
    fresh()
    a = C.admit(spec("rm-probe-claim8", mod="Graffiti"))
    code, _ = C.condition(a["run"], p=os.path.join(TMP, "nostore.db"))
    C.ended(a["run"], "success/exited/0")
    C.ended(a["run"], "success/exited/0")
    st = C.run_state(a["run"])["state"]
    check(code == 2 and st == "refused",
          "claim 8: a unit skipped unreadable then ended reads refused", (code, st))
    # a unit-targeted cooperative stop of a run that had not started: cancelled, and no order or timer is left for it
    fresh()
    a = C.admit(spec("rm-probe-claim3b", mod="Graffiti"))
    timers = []
    r = C.stop("rm-probe-claim3b", "write_now", "claim 3b", deadline_s=60, escalator=lambda *x: timers.append(x) or "-")
    left = C._q("SELECT * FROM stops WHERE unit='rm-probe-claim3b' AND state IN ('pending','seen')")
    check(r["cancelled"] == ["rm-probe-claim3b"] and not left and not timers,
          "a write-now stop of an unstarted run cancels it and leaves no order or escalation timer", (r, left, timers))
    # a run recorded killed finishes its earlier stop orders (an escalation timer then finds nothing to do)
    fresh()
    a = C.admit(spec("rm-probe-claim6b", mod="Graffiti"))
    C.condition(a["run"])
    C.stop("rm-probe-claim6b", "write_now", "claim 6b order", deadline_s=60, escalator=lambda *x: "-")
    C.stop("rm-probe-claim6b", "kill", "claim 6b kill", killer=kill_ok, reaper=lambda *x: "-")
    left = C._q("SELECT * FROM stops WHERE unit='rm-probe-claim6b' AND state IN ('pending','seen')")
    check(C.run_state(a["run"])["state"] == "killed" and not left,
          "a run recorded killed leaves no pending stop order behind", left)
    # 4 (not reproduced; kept as a guard): re-admitting an ambiguous admission while its old unit is still queued:
    # systemd refuses the second transient unit under that name, so the new admission is fail_launch and the old unit's
    # start check refuses it; the old payload never runs on the new admission
    if not systemd_ok():
        UNRUN.append("claim 4 guard with a queued real unit: no user systemd here")
        return
    fresh()
    u = "rm-probe-claim4-%d" % os.getpid()
    marker = os.path.join(TMP, "claim4.ran")
    argv = ["--user", "--quiet", "--collect", "--on-active=2",
            "--timer-property=AccuracySec=1s", "--", "/usr/bin/touch", marker]   # the default accuracy is a minute
    r1 = C.launch_unit(argv, spec(u, mod="Graffiti"), capture_output=True, text=True, timeout=30)
    r2 = C.launch_unit(argv, spec(u, mod="Cauldron"), capture_output=True, text=True, timeout=30)
    fired = wait_for(lambda: unit_state(u + ".timer") in ("inactive", "failed", ""), 10)
    done = wait_for(lambda: unit_state(u) in ("inactive", "failed", ""), 10)
    row = C.run_state(u)
    check(r1.returncode == 0 and r2.returncode != 0 and fired and done and not os.path.exists(marker)
          and row["state"] == "fail_launch" and not row["started_at"],
          "claim 4 guard: the old queued unit's payload never runs on the re-admission",
          (r1.returncode, r2.returncode, fired, done, os.path.exists(marker), dict(row)))


def t_review_claims_round_two():
    """Codex's round-two claims on control.py (RIMMANDRAKE_SPLIT_CONTROL_REVIEW_ROUND_TWO_NINE_UNTRIED), each red on base
    19d3e29026 (D:\\ClaudeWork\\scratch\\control_claims_round2_20261118\\probe_base.log). Claims 8 and 9 sit in t_sites and
    t_verbs. Children: RIMMANDRAKE_FENCE_LAUNCH_IDENTITY_ONE_ID_TWO_PAYLOADS (1, 2),
    RIMMANDRAKE_HARDEN_EMERGENCY_KILL_LOCK_FORK_AND_END_RACE (3, 4, 5), RIMMANDRAKE_KEEP_STOP_DEADLINES_TWO_TIMERS_ONE_NAME
    (6, 7)."""
    dead = lambda us: [{"unit": u, "dead": True, "ms": 1, "survivors": [], "said": "1 process(es) killed"} for u in us]
    # 1. two admissions of one unit in one process: the first one's unit never starts on the second's admission
    fresh()
    a = C.admit(spec("rm-probe-r2c1", mod="Graffiti"))
    b = C.admit(spec("rm-probe-r2c1", mod="Cauldron"))
    C.switch("mod:Graffiti", True, "round two claim 1")
    code, line = C.condition(a["run"])
    check(b["ok"] and a["run"] != b["run"] and code == 1,
          "claim r2-1: a re-admission gets its own run id; the replaced admission's unit is refused at start",
          (a["run"], b["run"], code, line))
    check(C.condition(b["run"])[0] == 0, "claim r2-1: the re-admission's own unit starts on its own admission")
    # 2. the unit launched is the unit admitted
    fresh()
    seen = []

    def runner(argv, **kw):
        seen.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, "", "")
    C.launch_unit(["--user", "--", "/bin/true"], spec("rm-probe-r2c2"), runner=runner)
    sent = seen[0] if seen else []
    check(sent[sent.index("--") - 6:sent.index("--") - 4] == ["--unit", "rm-probe-r2c2"] if "--" in sent else False,
          "claim r2-2: the spec's unit is the last --unit among systemd-run's options", sent)
    seen.clear()
    r = C.launch_unit(["systemd-run", "--user", "--unit", "rm-probe-r2c2-other", "/bin/true"], spec("rm-probe-r2c2b"),
                      runner=runner)
    check(not seen and r.refused and r.returncode == C.LAUNCH_REFUSED_RC and "launch-through-one-door" in r.stderr,
          "launch-through-one-door: a systemd-run line of the caller's own is refused by name, never run",
          (seen, r.stderr))
    r = C.launch_unit(["--user", "/bin/true"], spec("rm-probe-r2c2c"), runner=runner)
    check(not seen and r.refused and "--" in r.stderr, "launch-through-one-door: a launch with no `--` before its "
                                                       "payload is refused by name, never run", (seen, r.stderr))
    r = C.launch_unit(["--user", "--", "/bin/true"], spec("rm-probe-dollar"), runner=runner,
                      p=os.path.join(TMP, "${HOME}", "control.db"))
    check(not seen and r.refused and "plain-paths" in r.stderr, "plain-paths: a store path with $ is refused by name "
                                                                "before admission, never run", (seen, r.stderr))
    # 3. an emergency kill on a locked store kills at once and records the kill when the store frees
    fresh()
    a = C.admit(spec("rm-probe-r2c3", mod="Graffiti"))
    C.condition(a["run"])
    locked = threading.Event()

    def holder():   # another writer holds the store for 1.2 s
        hold = C.connect(DB)
        hold.execute("BEGIN IMMEDIATE")
        locked.set()
        time.sleep(1.2)
        hold.execute("ROLLBACK")
        hold.close()
    th = threading.Thread(target=holder)
    killed_at = []
    th.start()
    locked.wait(5)
    t0 = time.monotonic()
    try:
        r = C.stop("rm-probe-r2c3", "kill", "round two claim 3",
                   killer=lambda us: killed_at.append(time.monotonic() - t0) or dead(us), reaper=lambda *x: "-")
    finally:
        th.join()
    st = C.run_state(a["run"])["state"]
    check(killed_at and killed_at[0] < 1.0, "claim r2-3: a unit kill on a locked store kills within 1 s", killed_at)
    check(st == "killed" and r["units"][0]["ok"], "claim r2-3: the kill is recorded once the store frees", (st, r))
    # 4. a process that entered the cgroup after the snapshot, when systemctl's kill failed: killed or a survivor
    p1 = subprocess.Popen(["sleep", "300"])
    p2 = subprocess.Popen(["sleep", "300"])
    real_cg, real_sc, real_procs = C._cgroup_pids, C._systemctl, getattr(C, "_procs", None)
    C._cgroup_pids = lambda u: (P.value([p1.pid]), "probe.slice/rm-probe-r2c4.service")
    C._procs = lambda cg: P.value([x for x in (p1.pid, p2.pid) if C._alive(x)])
    C._systemctl = lambda args, timeout=10: (1, "Failed to kill unit: timeout") if args[0] == "kill" else (0, "")
    try:
        res = C.kill_units(["rm-probe-r2c4"], wait_s=0.5)
    finally:
        C._cgroup_pids, C._systemctl = real_cg, real_sc
        if real_procs is None:
            del C._procs
        else:
            C._procs = real_procs
    time.sleep(0.05)
    alive2 = p2.poll() is None
    for x in (p1, p2):
        x.kill()
        x.wait(5)
    check(not (res[0]["dead"] is True and alive2),
          "claim r2-4: a late cgroup member after a failed systemctl kill is killed or named, never 'dead'",
          (res, alive2))
    # 5. an end receipt landing while the kill verifies: still killed
    fresh()
    a = C.admit(spec("rm-probe-r2c5", mod="Graffiti"))
    C.condition(a["run"])
    C.stop("rm-probe-r2c5", "kill", "round two claim 5", killer=lambda us: C.ended(a["run"], "signal/KILL/9") and dead(us),
           reaper=lambda *x: "-")
    check(C.run_state(a["run"])["state"] == "killed", "claim r2-5: an end receipt during the kill's verify reads killed",
          C.run_state(a["run"])["state"])
    a = C.admit(spec("rm-probe-r2c5b", mod="Graffiti"))
    C.condition(a["run"])
    C.stop("rm-probe-r2c5b", "kill", "nothing running", killer=lambda us: C.ended(a["run"], "success/exited/0") and [
        {"unit": u, "dead": None, "ms": 1, "survivors": [], "said": "nothing was running in it"} for u in us],
        reaper=lambda *x: "-")
    check(C.run_state(a["run"])["state"] == "ended", "claim r2-5: a run that ended on its own (nothing killed) stays ended",
          C.run_state(a["run"])["state"])
    # 6. two deadlines on one unit: two timers; a timer not set reads not ok
    fresh()
    a = C.admit(spec("rm-probe-r2c6", mod="Graffiti"))
    C.condition(a["run"])
    loaded = []

    def trunner(argv, **kw):
        n = argv[argv.index("--unit") + 1]
        if n in loaded:
            return subprocess.CompletedProcess(argv, 1, "", "Unit %s.timer already exists." % n)
        loaded.append(n)
        return subprocess.CompletedProcess(argv, 0, "", "")
    esc = lambda *x: C.schedule_escalation(*x, runner=trunner)
    C.stop("rm-probe-r2c6", "write_now", "one hour", deadline_s=3600, escalator=esc)
    C.stop("rm-probe-r2c6", "write_now", "five s", deadline_s=5, escalator=esc)
    check(len(set(loaded)) == 2, "claim r2-6: two deadlines on one unit set two escalation timers", loaded)
    r = C.stop("rm-probe-r2c6", "write_now", "not set", deadline_s=5,
               escalator=lambda *x: "escalation timer NOT set (exit 1: probe)")
    check(not r["units"][0]["ok"], "claim r2-6: a stop whose escalation timer was not set is not ok", r["units"])
    # 7. pipe stop --idem: a replay writes nothing
    fresh()
    a = C.admit(spec("rm-probe-r2c7", mod="Graffiti"))
    C.condition(a["run"])
    real_esc = C.schedule_escalation
    C.schedule_escalation = lambda *x, **k: "-"
    outs = []
    try:
        for _ in range(2):
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                rc = C.main(["stop", "rm-probe-r2c7", "--write-now", "--why", "round two claim 7", "--idem", "k-r2c7"])
            outs.append((rc, buf.getvalue()))
    finally:
        C.schedule_escalation = real_esc
    n = C._q("SELECT COUNT(*) n FROM stops WHERE unit='rm-probe-r2c7'", one=True)["n"]
    m = C._q("SELECT COUNT(*) n FROM acts WHERE kind='stop'", one=True)["n"]
    check(n == 1 and m == 1 and outs[1][0] == 0 and "already" in outs[1][1],
          "claim r2-7: a second pipe stop with the same --idem writes no order and no act, and says so", (n, m, outs))


# Each remaining promise's name, bound to the test its "Tested by" line names (the most specific one where it names
# several); src/RimMandrake/Utils/boundary_check.py reads these. main() runs each function once, whatever its names.
t_off_blocks_starts = t_race
t_one_admission_point = t_sites
t_three_named_stops = t_stop
t_kill_works_without_the_store = t_review_claims_round_two
t_unreadable_store_launches_nothing = t_unreadable
t_binds_at_once_from_any_clone = t_clones
t_verbs_answer_in_a_second = t_verbs
t_a_test_never_touches_the_live_store = t_stop_review_fixes
t_ended_run_is_recorded_ended = t_end_receipt_outlives_its_clone


# ---------------------------------------------------------------- a test makes no live effect

LEAK_CHILD = r"""
import os, sys
sys.path.insert(0, %(here)r)
import control as C
r = C.launch_unit(["--user", "--", "/bin/true"], {"family": %(family)r, "unit": "rm-probe-leak-%%d" %% os.getpid()})
print("REFUSED" if r.refused else "RAN", r.why if r.refused else "")
"""


def _fake_systemd_run(name):
    """A PATH whose systemd-run is a stand-in that only leaves a mark: the real subprocess.run runs it, nothing starts.
    -> (the PATH, the mark's path)."""
    d = os.path.join(TMP, "fake-bin-" + name)
    os.makedirs(d, exist_ok=True)
    mark = os.path.join(d, "ran")
    if os.path.exists(mark):
        os.unlink(mark)
    exe = os.path.join(d, "systemd-run")
    with open(exe, "w", encoding="utf-8") as f:
        f.write("#!/bin/sh\necho ran > %s\n" % mark)
    os.chmod(exe, 0o755)
    return d + os.pathsep + os.environ.get("PATH", ""), mark


def _leak_child(family):
    """A child of this selftest with NO test mark in its environment and no selftest name: the shape of 2026-11-21's
    leak (a selftest's helper reached the real launcher). -> (what the child said, whether systemd-run was reached)."""
    path, mark = _fake_systemd_run("child-" + family)
    env = {k: v for k, v in os.environ.items()
           if k not in ("RM_UNDER_SELFTEST", "RM_CONTROL_MODS", "RM_OWNER_HOLD_FILE", "RM_DISPATCHER_STATE")}
    r = subprocess.run([PY, "-c", LEAK_CHILD % {"here": HERE, "family": family}], capture_output=True, text=True,
                       timeout=60, env=dict(env, PATH=path))
    return (r.stdout or "").strip() + (r.stderr or "")[-300:], os.path.exists(mark)


def t_a_test_process_starts_no_real_unit():
    """Replays the leak of 2026-11-21 (selftest_maturation_autonomy's fixture mod A got two real runs): a launch with
    no runner of its own, from a test process or any child of one, is refused before systemd-run; a probe-family unit
    (a drill's throwaway), a launch that passes runner=, and a test that replaced subprocess.run still go through."""
    fresh()
    path, mark = _fake_systemd_run("in")
    old = os.environ.get("PATH", "")
    os.environ["PATH"] = path
    try:
        r = C.launch_unit(["--user", "--", "/bin/true"], {"family": "detached", "unit": "rm-probe-leak-in"})
        reached = os.path.exists(mark)
        own = C.launch_unit(["--user", "--", "/bin/true"], {"family": "detached", "unit": "rm-probe-leak-own"},
                            runner=lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", ""))
        real = subprocess.run
        subprocess.run = lambda argv, **kw: subprocess.CompletedProcess(argv, 0, "", "")
        try:
            patched = C.launch_unit(["--user", "--", "/bin/true"], {"family": "detached", "unit": "rm-probe-leak-patched"})
        finally:
            subprocess.run = real
    finally:
        os.environ["PATH"] = old
    check(r.refused and "test process" in (r.why or "") and not reached,
          "in a selftest, a pipeline-family launch with no runner of its own is refused before systemd-run",
          (r.refused, getattr(r, "why", None), reached))
    check(not own.refused and not patched.refused,
          "a launch that passes runner=, or runs under a replaced subprocess.run, is the test's own act and goes through",
          (getattr(own, "why", None), getattr(patched, "why", None)))
    from test_process import _test_program
    check(_test_program([PY, "-W", "ignore", __file__]),
          "a hand-run selftest with a separate warning option is recognized in its child's ancestry")
    out, reached = _leak_child("detached")
    check(out.startswith("REFUSED") and "test process" in out and not reached,
          "a child of a selftest, with no mark in its environment, starts no real pipeline unit", (out, reached))
    out, reached = _leak_child("probe")
    check(out.startswith("RAN") and reached, "a probe-family unit (a drill's throwaway) still launches from a test", (out, reached))


def t_a_test_process_never_writes_the_real_ledger():
    """A test process that appends with the ledger of this checkout in use is refused before any byte is written; a
    ledger of the test's own (a path, RIMFLOW_LEDGER, a rebound model.EVENTS) takes the same event."""
    import model as M
    ev = {"seat": "BENCH", "event": "note", "id": "SELFTEST_LIVE_EFFECT_PROBE", "text": "t", "why": "selftest"}
    wrote, real = [], M._append_locked
    M._append_locked = lambda path, blob, **_kw: wrote.append(path) or 0
    try:
        try:
            M.append(dict(ev))
            raised = None
        except Exception as e:      # noqa: BLE001
            raised = e
        own = os.path.join(TMP, "own-ledger", "events", "BENCH.jsonl")
        try:
            M.append(dict(ev), own)
            own_err = None
        except Exception as e:      # noqa: BLE001
            own_err = e
    finally:
        M._append_locked = real
    check(type(raised).__name__ == "TestLiveEffect" and not [w for w in wrote if w != own],
          "a selftest's append to this checkout's own ledger is refused before the write", (raised, wrote))
    check(own_err is None and own in wrote, "an append to a ledger of the test's own is written", (own_err, wrote))


# ---------------------------------------------------------------- his hold: the store writes, the file mirrors it

OHTOOL = os.path.join(HERE, "mod_owner_hold.py")


def ohcli(*args):
    r = subprocess.run([PY, OHTOOL] + list(args), capture_output=True, text=True, timeout=60, env=dict(os.environ))
    return r.returncode, (r.stdout or "") + (r.stderr or "")


@contextlib.contextmanager
def hold_fixture(rows, name="mirror"):
    """A fresh store, a hold file of `rows` named by RM_OWNER_HOLD_FILE, alarms in a folder of the test's own."""
    fresh()
    d = os.path.join(TMP, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "alarms"))
    hf = os.path.join(d, "mod_owner_hold.json")
    with open(hf, "w", encoding="utf-8") as f:
        json.dump({"_doc": "kept as written", "holds": rows}, f, indent=2)
    saved = {k: os.environ.get(k) for k in ("RM_OWNER_HOLD_FILE", "RM_REFUSAL_DIR")}
    os.environ["RM_OWNER_HOLD_FILE"], os.environ["RM_REFUSAL_DIR"] = hf, os.path.join(d, "alarms")
    try:
        yield hf
    finally:
        os.chmod(d, 0o755)
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def file_holds(hf):
    with open(hf, encoding="utf-8") as f:
        return {h["mod"]: h for h in json.load(f)["holds"]}


def t_hold_file_mirrors_the_store():
    """Promise hold-file-mirrors-the-store: hold and lift write the store first; the file is then
    rewritten from the store's rows; a file row the store lacks is learned into the store, never dropped."""
    import mod_owner_hold as OH
    with hold_fixture([{"mod": "Graffiti", "date": "2026-11-18", "said": "stop Graffiti now"},
                       {"mod": "Cauldron", "date": "2026-11-16", "said": "stop the new biome mods work"}]) as hf:
        rc, out = ohcli("hold", "Pyrelands", "--said", "hold Pyrelands too", "--date", "2026-11-19")
        st = {m: r for m, r in C.mod_holds().items() if r.get("store")}
        check(rc == 0 and st.get("Pyrelands", {}).get("said") == "hold Pyrelands too",
              "mod_owner_hold.py hold writes his hold into the store with his words", (rc, out, sorted(st)))
        check(set(st) == {"Graffiti", "Cauldron", "Pyrelands"}, "the file's rows the store lacked are learned into "
                                                                 "the store, never dropped", sorted(st))
        fh = file_holds(hf)
        check(list(fh) == ["Graffiti", "Cauldron", "Pyrelands"] and fh["Pyrelands"]["said"] == "hold Pyrelands too",
              "the file is rewritten from the store: his rows in their order, the new hold after them", list(fh))
        check(json.load(open(hf))["_doc"] == "kept as written", "the mirror keeps the file's _doc")
        rc, out = ohcli("lift", "Cauldron", "--said", "go on Cauldron")
        doc = json.load(open(hf))
        check(rc == 0 and "Cauldron" not in C.mod_holds() and "Cauldron" not in file_holds(hf)
              and any(x.get("mod") == "Cauldron" and x.get("lifted_said") == "go on Cauldron"
                      for x in doc.get("lifted") or []),
              "a lift leaves the store, then the mirror drops the row and keeps his lifting words", (rc, out))
        before = open(hf, "rb").read()
        OH.mirror()
        OH.mirror()
        check(open(hf, "rb").read() == before, "mirroring again changes no byte (the file is the store's copy)")
        check(OH.drift()[0], "pipe doctor's drift check reads the mirror in step", OH.drift())
        rc, out, _ = pipe("doctor")
        check("owner hold mirror: in step" in out, "pipe doctor says the mirror is in step", out)
        rows = json.load(open(hf))
        rows["holds"].append({"mod": "Stillsand", "date": "2026-11-19", "said": "hand-added"})
        json.dump(rows, open(hf, "w"))
        ok, lines = OH.drift()
        check(not ok and any("Stillsand" in x for x in lines), "a row the store lacks reads as drift, with its mod",
              lines)
        rc, out = ohcli("lift", "Graffiti", "--said", "go on Graffiti")
        check(rc == 0 and "Stillsand" in file_holds(hf) and C.mod_holds().get("Stillsand", {}).get("store"),
              "a lift of another mod keeps the hand-added row: the mirror learns it into the store first", (rc, out))
        rows = json.load(open(hf))
        rows["holds"].append({"mod": "LeaningScrub", "date": "2026-11-19", "said": "hand-added too"})
        json.dump(rows, open(hf, "w"))
        OH.mirror()
        check("LeaningScrub" in file_holds(hf) and C.mod_holds().get("LeaningScrub", {}).get("store")
              and OH.drift()[0], "a bare mirror learns a row the store lacks and keeps it in the file")


    stale = {"holds": [{"mod": "Graffiti", "date": "2026-11-18", "said": "stop Graffiti now"}]}
    lifts = [("Graffiti", "2026-11-19", "stop Graffiti now", "go on Graffiti", None)]
    first = OH.render(stale, {}, lifts)
    check([row["date"] for row in first["lifted"]] == ["2026-11-19"],
          "a lift keeps the store's date when the stale file has the same words on another date", first["lifted"])
    check(json.dumps(OH.render(first, {}, lifts)) == json.dumps(first),
          "rendering the same store lift twice leaves the mirror bytes unchanged")


CLI = os.path.join(HERE, "cli.py")
LIFT_RULING = "RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE"     # the owner's card of 2026-11-19


@contextlib.contextmanager
def conductor_ledger(file_item=True):
    """The Conductor window (AGENT_SEAT BENCH, no RM_ROLE_UNIT) on a throwaway rimflow ledger, with the ruling's item
    filed on it (file_item=False: not filed, so its digest note cannot be written). -> the ledger folder."""
    d = tempfile.mkdtemp(prefix="conductor-ledger-", dir=TMP)
    env = {"RIMFLOW_LEDGER": os.path.join(d, "events.jsonl"), "RIMFLOW_ITEMS": os.path.join(d, "items"),
           "RIMFLOW_PROBE": "no-reading", "AGENT_SEAT": "BENCH", "RIMFLOW_SEAT": "BENCH"}
    saved = {k: os.environ.get(k) for k in list(env) + ["RM_ROLE_UNIT"]}
    os.environ.update(env)
    os.environ.pop("RM_ROLE_UNIT", None)
    try:
        if file_item:
            r = subprocess.run([PY, CLI, "file", LIFT_RULING, "--for", "BENCH", "--seat", "BENCH", "--title",
                                "fixture item. Acceptance test: none, a fixture", "--why", "fixture"],
                               capture_output=True, text=True, timeout=120)
            check(r.returncode == 0, "the fixture ledger files the ruling's item", r.stderr[-300:])
        yield d
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


def ledger_notes(d):
    out = []
    for dp, _, fs in os.walk(d):
        for f in fs:
            if f.endswith(".jsonl"):
                for line in open(os.path.join(dp, f), encoding="utf-8"):
                    try:
                        ev = json.loads(line)
                    except ValueError:
                        continue
                    if ev.get("event") == "note" and ev.get("id") == LIFT_RULING:
                        out.append(ev)
    return out


CONDUCTOR_ARGS = ("--per-ruling", LIFT_RULING, "--why", "Pyrelands needs it now")


def t_conductor_lift_only_from_its_window():
    """Promise conductor-lift-only-from-its-window: the Conductor's lift is refused, and the mod stays held, from a
    launched run (RM_ROLE_UNIT set: a detached helper, a role run), from another seat, and with no seat; from the
    Conductor window (seat BENCH, no RM_ROLE_UNIT) it lifts."""
    import mod_owner_hold as OH
    with hold_fixture([], "lift_window"), conductor_ledger() as d:
        ohcli("hold", "Graffiti", "--said", "stop Graffiti", "--date", "2026-11-19")
        for env, what in (({"RM_ROLE_UNIT": "rm-detached-bench-x-1"}, "a launched helper"),
                          ({"AGENT_SEAT": "OPERATIONS", "RIMFLOW_SEAT": "OPERATIONS"}, "another seat"),
                          ({"AGENT_SEAT": "", "RIMFLOW_SEAT": ""}, "no seat")):
            r = subprocess.run([PY, OHTOOL, "lift", "Graffiti", *CONDUCTOR_ARGS], capture_output=True, text=True,
                               timeout=120, env=dict(os.environ, **env))
            check(r.returncode != 0 and "Conductor window" in r.stderr and "Graffiti" in OH.load(),
                  "the Conductor's lift from %s is refused and Graffiti stays held" % what, (r.returncode, r.stderr))
        check(not ledger_notes(d), "a refused lift writes no digest note", ledger_notes(d))
        rc, out = ohcli("lift", "Graffiti", *CONDUCTOR_ARGS)
        check(rc == 0 and "Graffiti" not in OH.load(), "the Conductor window's lift lifts it", (rc, out))


def t_conductors_lift_is_its_own_act():
    """Promise conductors-lift-is-its-own-act: the Conductor's lift is recorded as the Conductor's act, never as his
    words: the store act carries per_ruling the ruling's item and no owner_said; the mirror's lifted row says
    lifted_by CONDUCTOR with its reason and no lifted_said; a BENCH ledger note whose why starts `delegated: scope:`
    (his daily digest's class scope) is written before it lifts, and a lift whose note cannot be written lifts nothing."""
    import mod_owner_hold as OH
    sys.path.insert(0, os.path.dirname(HERE))
    from contracts import blind as BL
    with hold_fixture([{"mod": "Graffiti", "date": "2026-11-18", "said": "stop Graffiti now"}], "lift_act") as hf:
        with conductor_ledger(file_item=False) as d:
            rc, out = ohcli("lift", "Graffiti", *CONDUCTOR_ARGS)
            check(rc != 0 and "digest note" in out and "Graffiti" in OH.load(),
                  "a Conductor lift whose digest note cannot be written lifts nothing", (rc, out))
        with conductor_ledger() as d:
            rc, out = ohcli("lift", "Graffiti", *CONDUCTOR_ARGS)
            check(rc == 0 and "Graffiti" not in OH.load(), "the Conductor's lift lifts it", (rc, out))
            acts = [a for a in C._q("SELECT * FROM acts WHERE kind='lift'") if a["scope"] == "mod:Graffiti"]
            check(len(acts) == 1 and acts[0]["per_ruling"] == LIFT_RULING and not acts[0]["owner_said"]
                  and acts[0]["why"].startswith("the Conductor lifted his hold"),
                  "the store act is the Conductor's: per_ruling the item, no owner_said", [dict(a) for a in acts])
            rows = [x for x in json.load(open(hf, encoding="utf-8")).get("lifted", []) if x.get("mod") == "Graffiti"]
            check(len(rows) == 1 and rows[0].get("lifted_by") == "CONDUCTOR" and "lifted_said" not in rows[0]
                  and rows[0].get("lifted_why") == "Pyrelands needs it now" and rows[0].get("said") == "stop Graffiti now",
                  "the mirror's lifted row says lifted_by CONDUCTOR, never his lifting words", rows)
            OH.mirror()
            rows2 = [x for x in json.load(open(hf, encoding="utf-8")).get("lifted", []) if x.get("mod") == "Graffiti"]
            check(rows2 == rows, "a second mirror keeps the one Conductor lift row", rows2)
            notes = ledger_notes(d)
            check(len(notes) == 1 and notes[0]["why"].startswith("delegated: scope:") and "Graffiti" in notes[0]["text"]
                  and BL.class_of(notes[0]["why"]) == "scope" and not notes[0].get("ownerSaid"),
                  "a BENCH note `delegated: scope:` reaches his digest as class scope", notes)


def t_mirror_failure_is_an_alarm():
    """Promise mirror-failure-is-an-alarm: a mirror that cannot be written raises the alarm control:owner_hold_mirror,
    exits 5 and lifts nothing: a new hold holds from the store, the file is left whole, and the other holds stay."""
    import mod_owner_hold as OH
    import refusal_contract as RC
    with hold_fixture([{"mod": "Graffiti", "date": "2026-11-18", "said": "stop Graffiti now"},
                       {"mod": "Cauldron", "date": "2026-11-16", "said": "stop the new biome mods work"}],
                      "mirror_fails") as hf:
        OH.mirror()
        before = open(hf, "rb").read()
        os.chmod(os.path.dirname(hf), 0o555)      # the mirror's folder cannot be written
        rc, out = ohcli("hold", "Stillsand", "--said", "hold Stillsand", "--date", "2026-11-19")
        alarms = RC.open_alarms()
        check(rc == 5 and "ALARM" in out, "a hold whose mirror cannot be written exits 5 and says ALARM", (rc, out))
        check(any(a.get("subject") == "control:owner_hold_mirror" for a in alarms),
              "the alarm control:owner_hold_mirror is raised", alarms)
        check("HELD BY OWNER" in (C.blocked(spec("mf1", mod="Stillsand")) or "") and "Stillsand" in OH.load(),
              "the new hold holds from the store though its mirror failed")
        check(open(hf, "rb").read() == before, "the failed mirror leaves the file whole")
        rc, out = ohcli("lift", "Graffiti", "--said", "go on Graffiti")
        check(rc == 5 and set(OH.load()) == {"Cauldron", "Stillsand"},
              "a lift whose mirror fails lifts only the mod he named: the rest stay held", (rc, out, sorted(OH.load())))
        os.chmod(os.path.dirname(hf), 0o755)
        rc, out = ohcli("mirror")
        check(rc == 0 and set(file_holds(hf)) == {"Cauldron", "Stillsand"} and OH.drift()[0],
              "`mod_owner_hold.py mirror` writes the file from the store once it can", (rc, out))
        check(not any(a.get("subject") == "control:owner_hold_mirror" for a in RC.open_alarms()),
              "a mirror written again clears its alarm")
        saved = os.environ["RM_CONTROL_DB"]
        os.environ["RM_CONTROL_DB"] = os.path.join(TMP, "gone-hold.db")
        try:
            rc, out = ohcli("hold", "FlowWorks", "--said", "hold it")
        finally:
            os.environ["RM_CONTROL_DB"] = saved
        check(rc == 3 and "COULD NOT LOOK" in out and "FlowWorks" not in file_holds(hf),
              "a hold on an unreadable store exits 3, could not look, and writes no mirror row", (rc, out))


def t_held_stays_held_across_the_mirror():
    """Promise held-stays-held-across-the-mirror: the shipped hold file, learned into an empty store and mirrored back,
    holds the same mods with the same words, dates and allowances, row for row, so the cutover changes no hold."""
    import mod_owner_hold as OH
    shipped = json.load(open(os.path.join(HERE, "fixtures/settings/rimflow/mod_owner_hold.json"), encoding="utf-8"))
    with hold_fixture(shipped["holds"], "shipped") as hf:
        before = OH.load_file(hf)
        OH.mirror()
        after_store = {m: r for m, r in C.mod_holds().items() if r.get("store")}
        after = OH.load()
        check(sorted(after_store) == sorted(before) == sorted(after), "the store holds the shipped mods after the "
              "mirror, and every reader still reads them held", (sorted(before), sorted(after_store)))
        check(json.load(open(hf))["holds"] == shipped["holds"], "the mirrored rows equal the shipped rows exactly "
                                                                 "(words, dates, allowances, order)")
        check(all(after_store[m]["said"] == before[m]["said"] and after_store[m]["date"] == before[m]["date"]
                  and after_store[m].get("design_allowed") == before[m].get("design_allowed") for m in before),
              "each store row carries his words, date and design allowance")


def t_deadline_is_wall_clock():
    """deadline-is-wall-clock: a write-now order's escalation timer is due at the wall-clock deadline the order states
    (`--on-calendar`, in UTC, rounded up to the second), never after a monotonic count (`--on-active`): on this WSL2 VM
    a 2-minute `--on-active` timer fired 105 s late and a 30 s one 58.8 s late, because the wall clock jumps ahead of
    the monotonic one (the real-agent drill, 2026-11-19)."""
    fresh()
    got = []
    import types
    t0 = time.time()
    C.schedule_escalation("rm-probe-wall", 120, DB,
                          runner=lambda argv, **k: got.append(list(argv)) or types.SimpleNamespace(returncode=0))
    t1 = time.time()
    argv = got[0] if got else []
    cal = [x for x in argv if x.startswith("--on-calendar=")]
    check(not any(x.startswith("--on-active") for x in argv) and len(cal) == 1 and cal[0].endswith(" UTC"),
          "the escalation timer is a wall-clock (--on-calendar ... UTC) timer, not --on-active", argv[:8])
    if cal:
        import calendar
        due = calendar.timegm(time.strptime(cal[0][len("--on-calendar="):-len(" UTC")], "%Y-%m-%d %H:%M:%S"))
        check(t0 + 120 <= due <= t1 + 121, "the timer is due at the stated deadline, rounded up to the second",
              (due - t0, cal))
    a = C.admit(spec("rm-probe-wall2"))
    C.condition(a["run"])
    r = C.stop("rm-probe-wall2", "write_now", "wall clock", deadline_s=120, escalator=lambda *x: "timer probe")
    check(bool(r["units"]) and "escalates to --kill at" in r["units"][0]["said"],
          "pipe stop still states the deadline it set", r)


def t_undo_disarms_escalation():
    """Undo withdraws a write-now order and disarms its timer, including when undo crosses timer creation."""
    from unittest.mock import patch

    def pipe_cli(*args):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = C.main(list(args))
        check(rc == 0, "pipe %s succeeds" % args[0], out.getvalue())

    def undo_latest():
        order = C._q("SELECT * FROM stops ORDER BY id DESC LIMIT 1", one=True)
        pipe_cli("undo", order["act"], "--why", "withdraw the stop")
        return order

    def arm(argv, **kw):
        if during_arm:
            undo_latest()
        armed.add(argv[argv.index("--unit") + 1] + ".timer")
        return subprocess.CompletedProcess(argv, 0, "", "")

    def disarm(args, timeout=10):
        assert args[0] == "stop", args
        armed.difference_update(args[1:])
        return 0, ""

    unit = "rm-probe-stop-undo"
    fresh()
    a = C.admit(spec(unit))
    C.condition(a["run"])
    schedule = C.schedule_escalation
    armed = set()
    during_arm = False
    with patch.object(C, "schedule_escalation", lambda *args: schedule(*args, runner=arm)), \
            patch.object(C, "_systemctl", disarm):
        pipe_cli("stop", unit, "--write-now", "--deadline", "3h", "--why", "keep this order")   # longer than the default
        keep = armed.copy()
        pipe_cli("stop", unit, "--write-now", "--why", "withdraw this order")
        check(len(keep) == 1 and len(armed) == 2, "write-now stops arm separate timers", armed)
        order = undo_latest()
        check(armed == keep, "pipe undo disarms the withdrawn stop's escalation timer", sorted(armed - keep))
        killed = []
        line = C.escalate(unit, now=order["deadline"] + 1, killer=lambda units: killed.extend(units) or [])
        check("nothing to do" in line and not killed, "escalation skips a withdrawn order at its deadline", line)
        during_arm = True
        pipe_cli("stop", unit, "--write-now", "--why", "undo during timer creation")
        check(armed == keep, "a timer armed concurrently with undo is disarmed", sorted(armed - keep))
    # the timer stop fails: undo says so, and the withdrawn order still is not escalated at its deadline
    unit = "rm-probe-stop-undo-fail"
    fresh()
    a = C.admit(spec(unit))
    C.condition(a["run"])
    during_arm = False
    with patch.object(C, "schedule_escalation", lambda *args: schedule(*args, runner=arm)), \
            patch.object(C, "_systemctl", lambda args, timeout=10: (1, "Failed to stop: boom")):
        pipe_cli("stop", unit, "--write-now", "--why", "a stop whose timer will not stop")
        order = C._q("SELECT * FROM stops ORDER BY id DESC LIMIT 1", one=True)
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = C.main(["undo", order["act"], "--why", "withdraw the stop"])
        check(rc == 0 and "NOT disarmed" in out.getvalue(), "pipe undo reports a timer it could not disarm",
              out.getvalue())
        killed = []
        line = C.escalate(unit, now=order["deadline"] + 1, killer=lambda units: killed.extend(units) or [])
        check("nothing to do" in line and not killed,
              "a withdrawn order whose timer could not be disarmed is still not escalated", line)


def t_an_off_over_a_live_switch_names_the_one_it_replaces():
    """2026-11-23 4:02 AM PST: a helper's proof ran `pipe off family:list_dispatch` over the Conductor's live switch
    (ct_000112, machine load) and then `pipe on`; the output said only "OFF -> OFF", and the Conductor's switch was gone."""
    fresh()
    rc, out1, _ = pipe("off", "family:job_watch", "--why", "the first reason")
    rc, out, _ = pipe("off", "family:job_watch", "--why", "a second reason")
    check(rc == 0 and "REPLACES" in out and "the first reason" in out and "pipe on" in out,
          "an off over a live switch names the act and reason it replaces, and that `pipe on` lifts both", out)
    rc, out, _ = pipe("off", "family:stop_resume", "--why", "fresh")
    check(rc == 0 and "REPLACES" not in out, "an off on a scope that was on says nothing about a replacement", out)


def t_an_unseeded_mod_can_be_switched_off():
    """Promise an-unseeded-mod-can-be-switched-off (RIMMANDRAKE_HOLD_NEW_CONCEPT_DISABLED_DESIGNER_CHAINS): WreckedMachines
    was admitted with a shipping folder and no concept, and `pipe off WreckedMachines` read "no mod in the pipeline"."""
    fresh()
    env = {"RM_CONTROL_MOD_FOLDERS": "Wrecked,Other"}
    rc, out, _ = pipe("off", "Wrecked", "--why", "admitted, not seeded: no pass until he says go", env=env)
    check(rc == 0 and "mod:Wrecked ON -> TEMPORARY STOP" in out, "`pipe off` takes a mod with a shipping folder, not seeded", out)
    check("OFF" in (C.blocked(spec("w1", mod="Wrecked")) or ""), "its OFF row refuses a launch naming the mod")
    import mod_owner_hold as OH
    check((OH.held("design/concepts/Wrecked") or {}).get("control") is True,
          "every hold reader sees it: mod_owner_hold.held on its concept path", OH.held("design/concepts/Wrecked"))
    rc, out, _ = pipe("on", "Wrecked", "--why", "readiness READY", env=env)
    check(rc == 0 and C.blocked(spec("w2", mod="Wrecked")) is None, "`pipe on` lifts it", out)
    rc, out, _ = pipe("off", "Nowhere", "--why", "x", env=env)
    check(rc != 0 and "no mod 'Nowhere'" in out, "a name with neither a concept nor a shipping folder is refused", out)


def t_a_write_now_order_says_write_then_end():
    """RIMMANDRAKE_BUILD_STUCK_STOP_REPAIRS_HE_RULED_SIX part 8: 3 of 6 write-now orders in the 7 days to 2026-11-26 ended
    in a kill at 300 s. One run saw the order at +66 s and was still in the "./publish what is finished" step the order
    asked for; a publish in the door's line takes minutes. The order says: write the LEFT OPEN: note now, then end."""
    t = C.STOP_TEXT["write_now"]
    check("LEFT OPEN" in C.STOP_THEN_TEXT["continue"][1] and "{note_head}" in t, "the note it asks for is LEFT OPEN:")
    check("./publish only" not in t and "commit and ./publish" not in t,
          "the write-now order asks for no publish of code before the note", t[:200])
    check("then end your turn" in t and "now" in t.lower(), "the order says write the note now, then end")
    check("--publish" in t, "the order's note command carries --publish, so the note lands", t)
    # the account end keeps its own deadline (the page's 300 s), not pipe stop's: run the account end's stop act
    # (account_plan_machines.REMOTE_STEP, the code each machine runs for it) with control.stop read back
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(C.__file__))), "Utils"))
    import account_plan_machines as AM
    from unittest.mock import patch
    got = []
    with patch.object(C, "stop", lambda u, kind, why, **kw: got.append((kind, kw.get("deadline_s"))) or {"units": []}), \
            patch.object(sys, "argv", ["-", json.dumps({"do": "stop", "units": ["rm-probe-acct"], "why": "w"})]), \
            patch.object(sys, "path", list(sys.path)), contextlib.redirect_stdout(io.StringIO()):
        exec(compile(AM.REMOTE_STEP, "REMOTE_STEP", "exec"), {"__name__": "__main__"})
    check(C.ACCOUNT_STOP_DEADLINE_S == 300 and got == [("write_now", C.ACCOUNT_STOP_DEADLINE_S)],
          "the account end's write-now stop keeps its own 300 s deadline, not pipe stop's", (C.ACCOUNT_STOP_DEADLINE_S, got))
    src = open(os.path.join(os.path.dirname(os.path.abspath(C.__file__)), "control.py")).read()
    m = re.search(r"((?:^# budget: .*\n)+)WRITE_NOW_DEADLINE_S = (.+)", src, re.M)
    check(m and "longest=599s" in m.group(1) and C.WRITE_NOW_DEADLINE_S >= 10 * 599,
          "the deadline is at least 10 times the longest measured order-to-end time (599 s), written beside it",
          C.WRITE_NOW_DEADLINE_S)


def _as(role_unit):
    """-> a context in which the admitting process is a launched run (role_unit set) or a window (None)."""
    import contextlib

    @contextlib.contextmanager
    def ctx():
        before = os.environ.get("RM_ROLE_UNIT")
        if role_unit:
            os.environ["RM_ROLE_UNIT"] = role_unit
        else:
            os.environ.pop("RM_ROLE_UNIT", None)
        try:
            yield
        finally:
            if before is None:
                os.environ.pop("RM_ROLE_UNIT", None)
            else:
                os.environ["RM_ROLE_UNIT"] = before
    return ctx()


def t_a_conductor_launch_passes_all_off_by_its_own_act():
    """Item RIMMANDRAKE_LET_CONDUCTOR_LAUNCH_PAST_ALL_OFF_LANE_LEAKED_TWO: with `all` off, a launch whose spec carries the
    Conductor's despite_off WHY is admitted and starts, and the pass is one control act; no switch moves, so a tick's
    launch beside it is refused. A launched run's despite_off is refused; his owner hold and a narrow off (a mod, a game)
    still refuse it. Red on the parent (despite_off is not read: the Conductor's launch is refused by `all`)."""
    fresh()
    C.switch("all", True, "his order: the lanes stop")
    why = "the Conductor's hand launch of one ticket while the lanes stay off"
    with _as(None):
        a = C.admit(spec("rm-detached-bench-conductor-probe-1", family="detached", despite_off=why))
    check(a["ok"], "with all off, the Conductor's launch with despite_off is admitted", a)
    check(a["ok"] and C.condition(a["run"])[0] == 0, "and its start check passes",
          a["ok"] and C.condition(a["run"]))
    acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='despite_off'")]
    check(acts and len(acts) == 1 and acts[0]["scope"] == "unit:rm-detached-bench-conductor-probe-1"
          and acts[0]["why"] == why and "all" in acts[0]["before"], "the pass is one control act naming the unit, "
          "its why and the off it passed", acts)
    with _as(None):
        t = C.admit(spec("rm-detached-bench-lane-tick-probe-1", family="detached"))
    check(not t["ok"] and "OFF (all" in (t["why"] or ""), "a tick's launch beside it is still refused by all", t)
    check([r["scope"] for r in C.switches()] == ["all"], "the all switch is still live: no switch moved",
          [dict(r) for r in C.switches()])
    with _as("rm-detached-bench-some-helper-1796035934"):
        h = C.admit(spec("rm-detached-bench-helper-probe-1", family="detached", despite_off="a helper tries it"))
    check(not h["ok"] and "launched run" in (h["why"] or ""), "a launched run's despite_off is refused", h)
    C.switch("mod:Graffiti", True, "his hold", layer="owner", said="hold Graffiti")
    with _as(None):
        o = C.admit(spec("rm-detached-bench-conductor-probe-2", family="detached", mod="Graffiti", despite_off=why))
    check(not o["ok"] and "HELD BY OWNER" in (o["why"] or ""), "his owner hold is never passed", o)
    C.switch("mod:Cauldron", True, "the Conductor's off of one mod")
    with _as(None):
        m = C.admit(spec("rm-detached-bench-conductor-probe-3", family="detached", mod="Cauldron", despite_off=why))
    check(not m["ok"] and "mod:Cauldron" in (m["why"] or ""), "a narrow off (one mod) is not passed", m)
    C.switch("family:detached", True, "the detached family off")
    with _as(None):
        f = C.admit(spec("rm-detached-bench-conductor-probe-4", family="detached", despite_off=why))
    check(f["ok"], "the run's own family off is passed like all", f)
    q = None
    with _as(None):
        q = C.admit(spec("rm-detached-bench-conductor-probe-5", family="detached", despite_off=why))
    C.switch("all", True, "off again")
    check(q["ok"] and C.run_state(q["run"])["state"] == "admitted",
          "an admitted despite_off run is not cancelled by a later all off", q["ok"] and C.run_state(q["run"]))


def t_an_ordered_fix_passes_its_mod_off_by_its_own_act():
    """Item RIMMANDRAKE_LET_ORDERED_FIX_PASS_GATES_ON_SWITCHED_OFF_MOD: the owner ordered a two-line FlowWorks guard
    landed while `pipe off FlowWorks` (act ct_000395) stood, and the launcher and the fresh reader each refused
    it (2026-12-05). A launch spec that carries the Conductor's ordered_fix passes the control-layer off of its own mods,
    of `all` and of its family, and the one-mod rule, at admission and at the start check, by one act of kind
    ordered_fix that names who ordered it, why and what it passed. Inside that run a gate reads the order from the run's
    admitted spec (gate_order); a principal's hand order passes the same way. A run with no order is still refused; his
    owner hold, a narrow off (an item, a game) and a launched run's own order are refused. Red on the parent
    (ordered_fix is not read: the launch is refused by mod:Pyrelands)."""
    fresh()
    C.switch("mod:Pyrelands", True, "his word: Pyrelands does not start yet")
    order = {"why": "Conductor: the owner ordered the guard landed now", "by": "conductor",
             "per_ruling": "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM"}
    with _as(None):
        n = C.admit(spec("rm-detached-bench-noorder-probe-1", family="detached", mod="Pyrelands"))
    check(not n["ok"] and "mod:Pyrelands" in (n["why"] or ""), "planted: a launch with no order is refused by the off", n)
    with _as(None):
        a = C.admit(spec("rm-detached-bench-ordered-probe-1", family="detached", mod="Pyrelands", ordered_fix=order))
    check(a["ok"], "with Pyrelands off, the ordered launch is admitted", a)
    check(a["ok"] and C.condition(a["run"])[0] == 0, "and its start check passes", a["ok"] and C.condition(a["run"]))
    acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'")]
    check(len(acts) == 1 and acts[0]["scope"] == "unit:rm-detached-bench-ordered-probe-1" and acts[0]["why"] == order["why"]
          and acts[0]["per_ruling"] == order["per_ruling"] and "mod:Pyrelands" in acts[0]["before"]
          and '"by": "conductor"' in acts[0]["after"]
          and '"gate": "launch"' in acts[0]["after"],
          "the pass is one act naming the unit, who ordered it, why, the off and the rule it passed", acts)
    check([r["scope"] for r in C.switches()] == ["mod:Pyrelands"], "no switch moved", [dict(r) for r in C.switches()])
    C.switch("mod:Cauldron", True, "Cauldron off")
    with _as(None):
        r2 = C.admit(spec("rm-detached-bench-ordered-probe-2", family="detached", mod="Cauldron", ordered_fix=order))
    check(r2["ok"], "the order passes the off of its own mod only by name", r2)
    with _as("rm-detached-bench-some-helper-1796035934"):
        h = C.admit(spec("rm-detached-bench-helper-probe-3", family="detached", mod="Pyrelands", ordered_fix=order))
    check(not h["ok"] and "launched run" in (h["why"] or ""), "a launched run's own order is refused at admission", h)
    for k in ({"why": ""}, "a string", {"by": "conductor"}):
        with _as(None):
            e = C.admit(spec("rm-detached-bench-empty-order-probe", family="detached", mod="Pyrelands", ordered_fix=k))
        check(not e["ok"], "an order with no why passes nothing (%r)" % (k,), e)
    C.switch("mod:Graffiti", True, "his hold", layer="owner", said="hold Graffiti")
    with _as(None):
        o = C.admit(spec("rm-detached-bench-ordered-probe-4", family="detached", mod="Graffiti", ordered_fix=order))
    check(not o["ok"] and "HELD BY OWNER" in (o["why"] or ""), "his owner hold is never passed by an order", o)
    C.switch("item:RIMMANDRAKE_PROBE_ORDERED", True, "this one item off")
    with _as(None):
        i = C.admit(spec("rm-detached-bench-ordered-probe-5", family="detached", mod="Pyrelands",
                         item="RIMMANDRAKE_PROBE_ORDERED", ordered_fix=order))
    check(not i["ok"] and "item:RIMMANDRAKE_PROBE_ORDERED" in (i["why"] or ""), "a narrow off (an item) is not passed", i)
    # the gates inside the ordered run: the order comes from the run's admitted spec, never from the run's own word
    c = C.read()
    try:
        g = C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-ordered-probe-1"})
        check(g and g["why"] == order["why"] and g["by"] == "conductor" and g["unit"] == "rm-detached-bench-ordered-probe-1",
              "a gate inside the ordered run reads its order from the store", g)
        check(C.gate_order(c, ["Cauldron"], env={"RM_ROLE_UNIT": "rm-detached-bench-ordered-probe-1"}) is None,
              "the order covers only its run's mods", None)
        check(C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-noorder-probe-1"}) is None,
              "planted: a run with no order gets none", None)
        check(C.gate_order(c, ["Pyrelands"], env={}) is None, "planted: a process in no run and no hand order gets none")
        w = C.gate_order(c, ["Pyrelands"], hand="the owner said land it now", env={"RIMFLOW_SEAT": "BENCH"})
        check(w and w["by"] == "conductor" and w["why"] == "the owner said land it now",
              "the Conductor window's hand order passes", w)
        try:
            C.gate_order(c, ["Pyrelands"], hand="a helper says so", env={"RM_ROLE_UNIT": "rm-detached-bench-x-1"})
            check(False, "a launched run's hand order is refused")
        except C.Refused as e:
            check("detached_helper.py launch --ordered-fix" in str(e), "a launched run's hand order is refused, "
                  "with its path to pass", str(e))
        rows = C.blocking(c, ["all", "family:tweak", "mod:Pyrelands", "item:RIMMANDRAKE_PROBE_ORDERED"])
        kept = [x["scope"] for x in rows if not C.ordered_fix_passes(x, {"family": "tweak", "mods": ["Pyrelands"],
                                                                        "ordered_fix": g})]
        check(kept == ["item:RIMMANDRAKE_PROBE_ORDERED"], "a gate's filter passes the mod off and keeps the narrow one",
              kept)
    finally:
        c.close()
    with C.txn() as w:
        w.execute("UPDATE runs SET spec='{not json' WHERE unit='rm-detached-bench-ordered-probe-2'")
    c = C.read()
    try:
        C.gate_order(c, ["Cauldron"], env={"RM_ROLE_UNIT": "rm-detached-bench-ordered-probe-2"})
        check(False, "a run spec that cannot be read is could not look, never 'no order'")
    except C.Unreadable as e:
        check("cannot be read" in str(e), "a run spec that cannot be read is could not look, never 'no order'", str(e))
    finally:
        c.close()
    C.record_order_pass(g, "tweak", ["mod:Pyrelands"], subject="mod:Pyrelands")
    acts = [dict(x) for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix' ORDER BY rev")]
    check(len(acts) == 3 and '"gate": "tweak"' in acts[-1]["after"] and acts[-1]["why"] == order["why"],
          "a gate's pass is recorded as its own act, with who ordered it and why", acts[-1:])


def t_an_order_covers_the_mods_its_brief_names():
    """Item RIMMANDRAKE_MAKE_DETACHED_HELPER_PY_LAUNCH_FROM_THE_CONDUCTOR: a direct line names no mod in its spec, so
    its --ordered-fix covered no mod and the run's fresh read of a switched-off mod was still refused
    (rm-detached-bench-rimmandrake-repair-shorten-and-check-eve-1797319071, 2026-12-14). The order carries the mods its
    brief names (ordered_fix.mods, written by detached_helper.brief_off_note), and a gate inside the run covers them
    besides the spec's mods; a mod neither names stays uncovered, and `mods` on an order with no WHY covers nothing.
    The launcher's half (the WARNING at launch) is t_a_brief_naming_an_off_mod_is_said_at_launch in
    selftest_detached_helper.py. Red on the parent: gate_order returns None for the brief's mod."""
    fresh()
    C.switch("mod:Pyrelands", True, "pipe off Pyrelands")
    order = {"why": "Conductor: fix it now", "by": "conductor", "mods": ["Pyrelands"]}
    with _as(None):
        a = C.admit(spec("rm-detached-bench-brief-order-probe-1", family="detached", ordered_fix=order))
        b = C.admit(spec("rm-detached-bench-brief-order-probe-2", family="detached",
                         ordered_fix={"why": " ", "mods": ["Pyrelands"]}))
    check(a["ok"] and b["ok"], "both launches name no mod and are admitted", (a, b))
    c = C.read()
    try:
        g = C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-brief-order-probe-1"})
        check(g and g["why"] == order["why"] and "Pyrelands" in g["mods"],
              "a gate inside the run covers the mod its brief names", g)
        check(C.gate_order(c, ["Graffiti"], env={"RM_ROLE_UNIT": "rm-detached-bench-brief-order-probe-1"}) is None,
              "planted: a mod neither the spec nor the brief names stays uncovered")
        check(C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-brief-order-probe-2"}) is None,
              "planted: an order with no WHY covers nothing, whatever mods it lists")
    finally:
        c.close()


def t_a_conductor_launch_is_its_own_order():
    """Item RIMMANDRAKE_A_WORKER_THE_CONDUCTOR_WINDOW_LAUNCHES_ON_A_PIPE: two runs the Conductor window launched on
    2026-12-15 (Pyrelands, LeaningScrub, both `pipe off`) ended FRESH READ: NOT RUN for want of --ordered-fix. A spec
    that carries `launch_order` (detached_helper.launch_order: the Conductor window's hand launch, no flag) gives the
    gates inside the run the same order, marked auto, for its mods; admission never reads it; an auto order never
    passes an off that carries his words, while an explicit order is unchanged. Red on the parent: gate_order returns
    None."""
    fresh()
    C.switch("mod:Pyrelands", True, "pipe off Pyrelands")
    lo = {"why": "Conductor launch: fix the heat sum", "by": "conductor", "mods": ["Pyrelands"]}
    with _as(None):
        a = C.admit(spec("rm-detached-bench-launch-order-1", family="detached", launch_order=lo))
        refused = C.admit(spec("rm-detached-bench-launch-order-2", family="detached", mod="Pyrelands",
                               launch_order=lo))
    check(a["ok"] and not refused["ok"] and "mod:Pyrelands" in (refused["why"] or ""),
          "admission is unchanged: a spec naming no mod is admitted, an item on the off mod is refused", (a, refused))
    check(not [x for x in C._q("SELECT * FROM acts WHERE kind='ordered_fix'")], "admission writes no order act")
    c = C.read()
    try:
        g = C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-launch-order-1"})
        check(g and g["why"] == lo["why"] and g.get("auto") and "Pyrelands" in g["mods"],
              "a gate inside the run gets the launch order, marked auto", g)
        check(C.gate_order(c, ["Graffiti"], env={"RM_ROLE_UNIT": "rm-detached-bench-launch-order-1"}) is None,
              "planted: a mod the launch does not name stays uncovered")
    finally:
        c.close()
    row = {"layer": "control", "scope": "mod:Pyrelands", "said": None}
    his = dict(row, said="stop Pyrelands")
    sp = {"family": "role", "mods": ["Pyrelands"]}
    check(C.ordered_fix_passes(row, dict(sp, ordered_fix=dict(lo, auto=True))),
          "an auto order passes the Conductor's off")
    check(not C.ordered_fix_passes(his, dict(sp, ordered_fix=dict(lo, auto=True))),
          "planted: an auto order never passes an off with his words")
    check(C.ordered_fix_passes(his, dict(sp, ordered_fix=lo)), "an explicit order is unchanged")
    # line RIMMANDRAKE_THE_CONDUCTOR_S_LAUNCH_ORDER_OF_5A1EF942F55E: an order that names no mod (a direct line whose
    # brief names no repo path) covers the mods of the files that the fresh reader reads (own_fix)
    bare = {"why": "Conductor launch: shorten every heat call", "by": "conductor"}
    with _as(None):
        C.admit(spec("rm-detached-bench-pathless-1", family="detached", launch_order=bare))
    c = C.read()
    try:
        env1 = {"RM_ROLE_UNIT": "rm-detached-bench-pathless-1"}
        g = C.gate_order(c, ["Pyrelands"], env=env1, own_fix=True)
        check(g and g.get("auto") and g["mods"] == ["Pyrelands"],
              "the fresh read of its own fix is covered by a launch order that names no mod", g)
        check(C.gate_order(c, ["Pyrelands"], env=env1) is None, "planted: a gate with no own_fix stays uncovered")
        check(C.gate_order(c, ["Graffiti"], env={"RM_ROLE_UNIT": "rm-detached-bench-launch-order-1"}, own_fix=True)
              is None, "planted: an order that names a mod covers only that mod, own fix or not")
        check(C.gate_order(c, ["Pyrelands"], env={"RM_ROLE_UNIT": "rm-detached-bench-none-9"}, own_fix=True) is None,
              "planted: a run with no order gets none")
    finally:
        c.close()


def t_a_refusal_names_the_ordered_fix_path():
    """Item RIMMANDRAKE_REPLAY_THREE_WEEKS_OF_CRISES_AGAINST_CONDUCTOR_NOW_CODEX_SECOND: on 2026-12-05 the launcher
    refused a fix that the owner had ordered, twice (FlowWorks "OFF"), and each refusal named
    only the way to switch the mod on. The order's own path (--ordered-fix, ac5ca8b0c949) stood in no refusal and on no
    Conductor card, so the next window could not find it. A refusal that an ordered fix would pass names that path; a
    refusal that no order passes (his owner hold, a narrow off) does not name it. Red on the parent (no path named)."""
    fresh()
    C.switch("mod:Pyrelands", True, "his word: Pyrelands does not start yet")
    with _as(None):
        off = C.admit(spec("rm-detached-bench-path-probe-1", family="detached", mod="Pyrelands"))
    check(not off["ok"] and "mod:Pyrelands" in (off["why"] or "") and "--ordered-fix" in (off["why"] or ""),
          "a launch refused by its mod's off names the ordered-fix path", off)
    C.switch("item:RIMMANDRAKE_PROBE_PATH", True, "this one item off")
    with _as(None):
        item = C.admit(spec("rm-detached-bench-path-probe-3", family="detached", mod="Graffiti",
                            item="RIMMANDRAKE_PROBE_PATH"))
    check(not item["ok"] and "item:RIMMANDRAKE_PROBE_PATH" in (item["why"] or "")
          and "--ordered-fix" not in (item["why"] or ""),
          "planted: a narrow off, which no order passes, does not name the path", item)
    C.switch("mod:Graffiti", True, "his hold", layer="owner", said="hold Graffiti")
    with _as(None):
        held = C.admit(spec("rm-detached-bench-path-probe-4", family="detached", mod="Graffiti"))
    check(not held["ok"] and "HELD BY OWNER" in (held["why"] or "") and "--ordered-fix" not in (held["why"] or ""),
          "planted: his owner hold, which no order passes, does not name the path", held)
    row = {"layer": "control", "scope": "mod:Pyrelands"}
    check(C.order_path(row, {"family": "detached", "mod": "Pyrelands"}) == C.ORDER_PATH,
          "order_path: a mod's control off, no order -> the path", C.order_path(row, {"mod": "Pyrelands"}))
    check(C.order_path(row, {"family": "detached", "mod": "Pyrelands",
                             "ordered_fix": {"why": "ordered", "by": "conductor"}}) == "",
          "order_path: a run that carries an order is told nothing")
    check(C.order_path({"layer": "control", "scope": "mod:Cauldron"}, {"family": "detached", "mod": "Pyrelands"}) == "",
          "order_path: another mod's off is not passed by this run's order, so no path")


def _stale_clone(name):
    """-> (clone root, its control.py): a role clone whose rimflow is this one, except an older control.py whose start
    check refuses every run."""
    rc = os.path.join(TMP, name)
    shutil.rmtree(rc, ignore_errors=True)
    rim = os.path.join(rc, "src", "RimMandrake", "rimflow")
    os.makedirs(rim)
    for x in os.listdir(HERE):
        if x not in ("control.py", "__pycache__"):
            os.symlink(os.path.join(HERE, x), os.path.join(rim, x))
    src = open(os.path.join(HERE, "control.py"), encoding="utf-8").read()
    head = "def condition(run, p=None, now=None):\n"
    check(head in src, "the stale copy can be made (condition is in control.py)")
    with open(os.path.join(rim, "control.py"), "w", encoding="utf-8") as f:
        f.write(src.replace(head, head + "    return 1, 'REFUSED: stale'\n", 1))
    return rc, os.path.join(rim, "control.py")


def t_start_check_runs_the_admitting_code():
    """Promise start-check-runs-the-admitting-code (RIMMANDRAKE_FIX_ROLE_START_CHECK_RUNS_STALE_CLONE_CODE): a unit's
    start check (ExecCondition) ran the control.py of the run's own clone, before that clone's ./sync. On 2026-11-28 the
    Designer clone stood 153 commits behind, its control.py did not know `--design-ok`, and it refused 22 admitted
    Designer runs on DirectSun at start; a refused unit never reaches ./sync, so the clone stayed stale. The start check
    runs the admitting (launcher's) control.py first. Case 1 red on the parent; case 3 green before and after."""
    import shlex
    import types
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "Utils"))
    import time_budget as TB
    rc, stale = _stale_clone("staleclone")
    role = lambda u, m="Graffiti": {"family": "role", "unit": u, "role": "Operations", "mod": m}  # noqa: E731

    def start(sp):
        """-> (run id, the run's state after its unit's ExecCondition command really ran, the command)."""
        got = []
        r = C.launch_unit(["--user", "--", "true"], sp, p=DB, clone=rc,
                          runner=lambda a, **k: got.append(list(a)) or types.SimpleNamespace(
                              returncode=0, stdout="", stderr="", args=a))
        props = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in (got[0] if got else []) if a.startswith("Exec")}
        cmd = props.get("ExecCondition", "false")
        if r.run:
            subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=TB.CALL_S)
        return r.run, (C.run_state(r.run, DB) or {}).get("state") if r.run else "refused-at-admit", cmd
    # case 1: a stale role clone: the admitted role run starts
    fresh()
    rid, st, cmd = start(role("rm-role-operations-stale-1"))
    check(st == "started", "case 1: a stale role clone's admitted role run starts", (st, cmd))
    check(stale not in shlex.split(cmd)[3:4], "case 1: the start check does not run the clone's control.py first", cmd)
    # case 3: a mod that is off still refuses its role run at the start (green before and after)
    fresh()
    rid, st, cmd = start(role("rm-role-operations-stale-3"))
    check(st == "started", "case 3 control: with no switch the role run starts", (st, cmd))
    fresh()
    got = []
    r = C.launch_unit(["--user", "--", "true"], role("rm-role-operations-stale-3b"), p=DB, clone=rc,
                      runner=lambda a, **k: got.append(list(a)) or types.SimpleNamespace(returncode=0, stdout="",
                                                                                         stderr="", args=a))
    cmd = {a.split("=", 1)[0]: a.split("=", 1)[1] for a in got[0] if a.startswith("Exec")}["ExecCondition"]
    with C.txn(DB) as c:    # a plain off row the run's admission never saw (no cancel): only the start check decides
        c.execute("INSERT INTO switches (scope, layer, why, act, at_pacific) VALUES (?,?,?,?,?)",
                  ("mod:Graffiti", "control", "plain off", "ct_test", "now"))
    x = subprocess.run(shlex.split(cmd), capture_output=True, text=True, timeout=TB.CALL_S)
    st = (C.run_state(r.run, DB) or {}).get("state")
    check(x.returncode != 0 and st == "refused", "case 3: a plain `pipe off` mod refuses its role run at the start",
          (x.returncode, st, x.stderr[-300:]))
    fresh()
    q = C.admit(role("rm-role-operations-stale-3c"), DB)
    C.switch("mod:Graffiti", True, "plain off", p=DB)
    check(C.condition(q["run"], DB)[0] == 1, "case 3: a plain off after admission refuses the role run at start",
          C.run_state(q["run"], DB))


def t_show_on_stevedesktop_reads_archmagis_copy():
    """`pipe show` on SteveDesktop prints the switches of Archmagi's copy, never its own local store's (2026-12-05: it
    printed MachineLooks ON from the local store at rev 39 while `pipe why` read OFF act ct_000259 from the copy)."""
    fresh()
    copy = os.path.join(TMP, "snapshot.json")
    now = time.time()
    doc = {"schema": 1, "rev": 658, "sent_at": now, "sent_at_utc": "x", "source_host": "Archmagi", "settings": {},
           "owner_holds": {}, "all_switches": [], "last_act_at": now,
           "mod_switches": {"Cauldron": {"mod": "Cauldron", "said": "waits for its readiness list", "control": True,
                                         "act": "ct_000259", "at_pacific": "2026-11-26 10:45:18 PM PST"}},
           "switches": [{"scope": "mod:Cauldron", "layer": "control", "why": "waits for its readiness list",
                         "said": None, "date": "2026-11-27", "until": None, "act": "ct_000259",
                         "at_pacific": "2026-11-26 10:45:18 PM PST"}]}
    with open(copy, "w") as f:
        json.dump(doc, f)
    old = os.environ.get("RM_CONTROL_SNAPSHOT")
    os.environ["RM_CONTROL_SNAPSHOT"] = copy
    try:
        out = "\n".join(C.show())
        line = next((x for x in out.splitlines() if x.startswith("Cauldron ")), "")
        check("waits for its readiness list" in line, "show on SteveDesktop prints a mod off in Archmagi's copy",
              out)
        check("rev 658" in out and "Archmagi's copy" in out, "show names the copy and its revision", out)
        js = json.loads(C.show(as_json=True)[0])
        check([s["scope"] for s in js["switches"]] == ["mod:Cauldron"] and js["rev"] == 658,
              "show --json gives the copy's switches and revision", js)
        doc["sent_at"] = now - 86400
        with open(copy, "w") as f:
            json.dump(doc, f)
        def check_unmeasured(state):
            out = "\n".join(C.show())
            check(out.startswith("control switches UNMEASURED") and "Cauldron" not in out,
                  "a %s copy: the switches read UNMEASURED, no mod reads ON" % state, out)

        check_unmeasured("stale")
        os.unlink(copy)
        check_unmeasured("missing")
        with open(copy, "w", encoding="utf-8") as f:
            f.write("{not json")
        check_unmeasured("malformed")
    finally:
        if old is None:
            os.environ.pop("RM_CONTROL_SNAPSHOT", None)
        else:
            os.environ["RM_CONTROL_SNAPSHOT"] = old


def t_archmagis_game_hold_never_binds_on_stevedesktop():
    """Archmagi's `game:a`/`game:b` (ArchBig/ArchSmall) switches in the pushed snapshot never bind on SteveDesktop
    (where `game:a`/`game:b` mean Steve1/Steve2), while SteveDesktop's own local `game:` switches still bind
    (HARNESS_REPAIR_CAUSE_4847DE7F, 2026-12-11)."""
    fresh()
    import game_lock as GL
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    if utils not in sys.path:
        sys.path.insert(0, utils)
    import game_instance as GI
    copy = os.path.join(TMP, "snapshot_game_scope.json")
    now = time.time()
    doc = {"schema": 1, "rev": 944, "sent_at": now, "sent_at_utc": "x", "source_host": "Archmagi",
           "settings": {}, "owner_holds": {},
           "all_switches": [], "last_act_at": now, "mod_switches": {},
           "switches": [
               {"scope": "game:a", "layer": "control", "why": "the user's walk: Ignition 0.2.0",
                "said": None, "date": "2026-12-11", "until": None, "act": "ct_000944",
                "at_pacific": "2026-12-11 02:22:53 PM PST"},
               {"scope": "game:b", "layer": "control", "why": "the user's walk: FlowWorks 0.2.0",
                "said": None, "date": "2026-12-11", "until": None, "act": "ct_000948",
                "at_pacific": "2026-12-11 03:49:56 PM PST"},
               {"scope": "mod:Cauldron", "layer": "owner", "why": "his hold", "said": "stop Cauldron",
                "date": "2026-11-16", "until": None, "act": "ct_000001", "at_pacific": "x"},
           ]}

    def write(d):
        with open(copy, "w", encoding="utf-8") as f:
            json.dump(d, f)
    write(doc)

    env_patch = {"RM_CONTROL_SNAPSHOT": copy, "RM_HOST": "stevedesktop"}
    with patch.dict(os.environ, env_patch):
        check(C.game_held("a") is None, "Archmagi's game:a (ArchBig) does not hold Steve1", C.game_held("a"))
        check(C.game_held("b") is None, "Archmagi's game:b (ArchSmall) does not hold Steve2", C.game_held("b"))
        check(C.game_held("Steve1") is None, "game_held('Steve1') is None under Archmagi's game:a", C.game_held("Steve1"))
        check(GL.pipe_hold("a") == (None, None), "game_lock.pipe_hold('a') on SteveDesktop ignores Archmagi's game:a",
              GL.pipe_hold("a"))
        check(GI.hold_refusal("a") is None, "game_instance.hold_refusal('a') on SteveDesktop ignores Archmagi's game:a",
              GI.hold_refusal("a"))
        b = C.blocked(spec("gs1", family="detached", mod="LeaningScrub", game="a"))
        check(b is None, "an in-game run on Steve1 is not blocked by Archmagi's game:a", b)
        b = C.blocked(spec("gs2", family="detached", mod="Cauldron", game="a")) or ""
        check("HELD BY OWNER" in b and "stop Cauldron" in b,
              "non-game switches from Archmagi's copy still block on SteveDesktop", b)
        js = json.loads(C.show(as_json=True)[0])
        check([s["scope"] for s in js["switches"]] == ["mod:Cauldron"],
              "pipe show on SteveDesktop omits Archmagi's game:a and game:b switches", js["switches"])

        # Local SteveDesktop game:a (Steve1) switch binds locally and does not affect Steve2
        C.switch("game:a", True, "Steve1 is on wrong RimWorld version", p=DB)
        gh_a = C.game_held("a") or ""
        check("Steve1 is on wrong RimWorld version" in gh_a and "game:Steve1" in gh_a,
              "SteveDesktop's own local game:a switch holds Steve1", gh_a)
        check(C.game_held("b") is None, "SteveDesktop's local game:a does not hold Steve2", C.game_held("b"))
        b = C.blocked(spec("gs3", family="detached", mod="LeaningScrub", game="a")) or ""
        check("Steve1 is on wrong RimWorld version" in b,
              "SteveDesktop's own local game:a blocks a Steve1 run", b)
        check(C.blocked(spec("gs4", family="detached", mod="LeaningScrub", game="b")) is None,
              "SteveDesktop's local game:a leaves Steve2 unblocked",
              C.blocked(spec("gs4", family="detached", mod="LeaningScrub", game="b")))
        ref = GI.hold_refusal("a") or ""
        check("Steve1 is on wrong RimWorld version" in ref,
              "game_instance.hold_refusal('a') refuses SteveDesktop's own local game:a", ref)
        js2 = json.loads(C.show(as_json=True)[0])
        game_sw = [s for s in js2["switches"] if s["scope"].startswith("game:")]
        check(len(game_sw) == 1 and game_sw[0]["scope"] == "game:a"
              and "Steve1 is on wrong RimWorld version" in game_sw[0]["why"],
              "pipe show on SteveDesktop shows SteveDesktop's local game:a and not Archmagi's", game_sw)

        # Stale Archmagi copy still stops non-game launches, while local game_held reads local store
        doc["sent_at"] = now - 86400
        write(doc)
        gh_stale = C.game_held("a") or ""
        check("Steve1 is on wrong RimWorld version" in gh_stale and C.game_held("b") is None,
              "local game_held still reads SteveDesktop's local store when Archmagi's copy is stale", gh_stale)
        try:
            got_stale = C.blocked(spec("gs5", family="detached", mod="LeaningScrub", game="a"))
            check(False, "a stale copy still refuses a launch naming non-game scopes", got_stale)
        except C.Unreadable as e:
            check("stale" in str(e), "a stale copy raises Unreadable naming stale for non-game scopes", str(e))

    # On Archmagi (no snapshot copy), the store's own game:a switch still holds ArchBig
    with patch.dict(os.environ, {"RM_HOST": "archmagi"}):
        old_snap = os.environ.pop("RM_CONTROL_SNAPSHOT", None)
        try:
            gh_arch = C.game_held("a") or ""
            check("game:ArchBig" in gh_arch and "Steve1 is on wrong RimWorld version" in gh_arch,
                  "on Archmagi (no copy), local game:a holds ArchBig as before", gh_arch)
        finally:
            if old_snap is not None:
                os.environ["RM_CONTROL_SNAPSHOT"] = old_snap


def t_on_copy_host_and_import_probe():
    """on_copy preserves checkouts without control_snapshot, skips importing control_snapshot on non-Steve hosts,
    and surfaces unreadable host probes, broken control_snapshot imports, or an explicit RM_CONTROL_SNAPSHOT when
    control_snapshot is unavailable (RIMMANDRAKE_FIX_CONTROL_SNAPSHOT_HOST_PROBE_LINT)."""
    import builtins
    fresh()
    C.hold_owner("Graffiti", "Stop that Graffiti work.", date="2026-11-18", p=DB)
    real_import = builtins.__import__

    def run_env(**updates):
        env = dict(os.environ)
        env.pop("RM_HOST", None)
        env.pop("RM_CONTROL_SNAPSHOT", None)
        for k, v in updates.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        return patch.dict(os.environ, env, clear=True)

    with contextlib.closing(C.read(DB)) as conn:
        # 1. Blank hostname when RM_HOST and RM_CONTROL_SNAPSHOT are unset -> Unreadable
        for bad_host in ("", "   "):
            with run_env(), patch.object(C.socket, "gethostname", return_value=bad_host):
                try:
                    got = C.on_copy(conn)
                    check(False, "blank hostname %r raises Unreadable" % (bad_host,), got)
                except C.Unreadable as e:
                    check("host" in str(e).lower(), "blank hostname %r names host in Unreadable" % (bad_host,), str(e))

        # 2. OSError from gethostname -> Unreadable keeping cause
        with run_env(), patch.object(C.socket, "gethostname", side_effect=OSError("no hostname")):
            try:
                got = C.on_copy(conn)
                check(False, "OSError from gethostname raises Unreadable", got)
            except C.Unreadable as e:
                check("no hostname" in str(e), "OSError from gethostname keeps its cause in Unreadable", str(e))

        # 3. Non-Steve RM_HOST returns False without calling gethostname or importing control_snapshot
        def fail_import(name, *args, **kwargs):
            if name == "control_snapshot":
                raise AssertionError("control_snapshot should not be imported on archmagi")
            return real_import(name, *args, **kwargs)

        with run_env(RM_HOST="archmagi"), \
                patch.object(C.socket, "gethostname", side_effect=AssertionError("should not probe hostname")), \
                patch.object(builtins, "__import__", side_effect=fail_import):
            check(C.on_copy(conn) is False, "RM_HOST=archmagi skips hostname probe and control_snapshot import")

        # 4. Checkout without control_snapshot (RM_CONTROL_SNAPSHOT unset) reads its own store
        with run_env(RM_HOST="stevedesktop"), patch.dict(sys.modules, {"control_snapshot": None}):
            check(C.on_copy(conn) is False, "checkout without control_snapshot returns False when RM_CONTROL_SNAPSHOT unset")
            b = C.blocked(spec("g-nocopy", family="detached", mod="Graffiti")) or ""
            check("HELD BY OWNER" in b, "checkout without control_snapshot still reads its own store's hold", b)

        # 5. Explicit RM_CONTROL_SNAPSHOT when control_snapshot is absent -> Unreadable
        with run_env(RM_CONTROL_SNAPSHOT=os.path.join(TMP, "snap.json")), \
                patch.dict(sys.modules, {"control_snapshot": None}):
            try:
                got = C.on_copy(conn)
                check(False, "explicit RM_CONTROL_SNAPSHOT without control_snapshot raises Unreadable", got)
            except C.Unreadable as e:
                check("control_snapshot" in str(e),
                      "explicit RM_CONTROL_SNAPSHOT without control_snapshot names control_snapshot", str(e))

        # 6. Transitive ModuleNotFoundError inside control_snapshot import -> Unreadable
        def broken_dep_import(name, *args, **kwargs):
            if name == "control_snapshot":
                raise ModuleNotFoundError("No module named 'control_settings'", name="control_settings")
            return real_import(name, *args, **kwargs)

        with run_env(RM_HOST="stevedesktop"), patch.object(builtins, "__import__", side_effect=broken_dep_import):
            try:
                got = C.on_copy(conn)
                check(False, "transitive ModuleNotFoundError inside control_snapshot raises Unreadable", got)
            except C.Unreadable as e:
                check("control_settings" in str(e),
                      "transitive ModuleNotFoundError keeps missing dependency name in Unreadable", str(e))

        # 7. Non-missing ImportError (e.g. broken symbol) inside control_snapshot -> Unreadable
        def broken_sym_import(name, *args, **kwargs):
            if name == "control_snapshot":
                raise ImportError("cannot import name 'bad' from 'control_snapshot'", name="control_snapshot")
            return real_import(name, *args, **kwargs)

        with run_env(RM_HOST="stevedesktop"), patch.object(builtins, "__import__", side_effect=broken_sym_import):
            try:
                got = C.on_copy(conn)
                check(False, "ImportError inside control_snapshot raises Unreadable", got)
            except C.Unreadable as e:
                check("cannot import name" in str(e), "ImportError keeps its cause in Unreadable", str(e))


def t_pipeline_pause_snapshot_import_fails_closed():
    """pipeline_pause.store_entries preserves checkouts without control_snapshot when RM_CONTROL_SNAPSHOT is unset,
    and fails closed (control.Unreadable -> blocks() reads PIPELINE PAUSED) instead of falling back to the local store
    when RM_CONTROL_SNAPSHOT is explicitly set or importing control_snapshot fails with a transitive ModuleNotFoundError
    or non-missing ImportError."""
    import builtins
    import pipeline_pause as PP
    fresh()
    C.switch("mod:Graffiti", True, "local off")
    real_import = builtins.__import__
    pz = os.path.join(TMP, "no_pause_import_probe.json")

    def run_env(**updates):
        env = dict(os.environ)
        env.pop("RM_HOST", None)
        env.pop("RM_CONTROL_SNAPSHOT", None)
        env["RM_PIPELINE_PAUSE_FILE"] = pz
        for k, v in updates.items():
            if v is None:
                env.pop(k, None)
            else:
                env[k] = v
        return patch.dict(os.environ, env, clear=True)

    # 1. Checkout without control_snapshot (RM_CONTROL_SNAPSHOT unset) reads its own store
    with run_env(RM_HOST="stevedesktop"), patch.dict(sys.modules, {"control_snapshot": None}):
        al, mods = PP.store_entries()
        check(al is None and "Graffiti" in mods,
              "pipeline_pause: checkout without control_snapshot reads its own store when RM_CONTROL_SNAPSHOT unset",
              (al, sorted(mods)))

    # 2. Explicit RM_CONTROL_SNAPSHOT when control_snapshot is absent -> Unreadable / PIPELINE PAUSED
    with run_env(RM_CONTROL_SNAPSHOT=os.path.join(TMP, "snap.json")), \
            patch.dict(sys.modules, {"control_snapshot": None}):
        try:
            got = PP.store_entries()
            check(False, "pipeline_pause: explicit RM_CONTROL_SNAPSHOT without control_snapshot raises Unreadable", got)
        except C.Unreadable as e:
            check("control_snapshot" in str(e),
                  "pipeline_pause: explicit RM_CONTROL_SNAPSHOT without control_snapshot names control_snapshot", str(e))
        b = PP.blocks(None) or ""
        check("PAUSED" in b and "control_snapshot" in b,
              "pipeline_pause.blocks fails closed when RM_CONTROL_SNAPSHOT is set without control_snapshot", b)

    # 3. Transitive ModuleNotFoundError inside control_snapshot import -> Unreadable / PIPELINE PAUSED
    def broken_dep_import(name, *args, **kwargs):
        if name == "control_snapshot":
            raise ModuleNotFoundError("No module named 'control_settings'", name="control_settings")
        return real_import(name, *args, **kwargs)

    with run_env(RM_HOST="stevedesktop"), patch.dict(sys.modules), \
            patch.object(builtins, "__import__", side_effect=broken_dep_import):
        sys.modules.pop("control_snapshot", None)
        try:
            got = PP.store_entries()
            check(False, "pipeline_pause: transitive ModuleNotFoundError inside control_snapshot raises Unreadable", got)
        except C.Unreadable as e:
            check("control_settings" in str(e),
                  "pipeline_pause: transitive ModuleNotFoundError keeps missing dependency name in Unreadable", str(e))
        b = PP.blocks(None) or ""
        check("PAUSED" in b and "control_settings" in b,
              "pipeline_pause.blocks fails closed on transitive ModuleNotFoundError in control_snapshot", b)

    # 4. Non-missing ImportError (e.g. broken symbol) inside control_snapshot -> Unreadable / PIPELINE PAUSED
    def broken_sym_import(name, *args, **kwargs):
        if name == "control_snapshot":
            raise ImportError("cannot import name 'bad' from 'control_snapshot'", name="control_snapshot")
        return real_import(name, *args, **kwargs)

    with run_env(RM_HOST="stevedesktop"), patch.dict(sys.modules), \
            patch.object(builtins, "__import__", side_effect=broken_sym_import):
        sys.modules.pop("control_snapshot", None)
        try:
            got = PP.store_entries()
            check(False, "pipeline_pause: ImportError inside control_snapshot raises Unreadable", got)
        except C.Unreadable as e:
            check("cannot import name" in str(e),
                  "pipeline_pause: ImportError keeps its cause in Unreadable", str(e))
        b = PP.blocks(None) or ""
        check("PAUSED" in b and "cannot import name" in b,
              "pipeline_pause.blocks fails closed on ImportError in control_snapshot", b)


def t_a_provider_stop_is_no_pipeline_pause():
    """`pipe off all --provider codex` stops Codex runs only. The pause reader that the list lane and the tick read as
    one lane-wide gate (pipeline_pause.blocks) must not read it as a full pause, or Gemini and Claude tickets wait too:
    at 6:02 AM PST 2026-12-16 his order "No more codex" (ct_001203) held the whole list lane for 10 min until the
    Conductor lifted it by hand (ct_001204). Admission still refuses the Codex run (control.run_passes)."""
    fresh()
    import pipeline_pause as PP
    pz = os.path.join(TMP, "no_pause_provider.json")
    oldpz = os.environ.get("RM_PIPELINE_PAUSE_FILE")
    os.environ["RM_PIPELINE_PAUSE_FILE"] = pz
    try:
        C.switch("all", True, "codex at its leave line", extra={"provider": "codex"})
        b = PP.blocks(None)
        check(b is None, "a provider stop is no lane-wide pipeline pause", b)
        b = C.blocked(spec("pv1", family="codex_lane", provider="codex")) or ""
        check("codex at its leave line" in b, "admission still refuses a Codex run under the provider stop", b)
        b = C.blocked(spec("pv2", family="gemini_lane", provider="gemini"))
        check(b is None, "admission lets a Gemini run through the Codex stop", b)
        C.switch("all", False, "lift")
        C.switch("all", True, "a full stop")
        b = PP.blocks(None) or ""
        check("a full stop" in b, "a stop with no provider mark is still a pipeline pause", b)
        C.switch("all", False, "lift")
        # on SteveDesktop the gates read Archmagi's copy: the copy keeps the provider mark, so the same holds there
        copy = os.path.join(TMP, "snapshot_provider.json")
        now = time.time()
        with open(copy, "w") as f:
            json.dump({"schema": 1, "rev": 1203, "sent_at": now, "sent_at_utc": "x", "source_host": "Archmagi",
                       "settings": {}, "owner_holds": {}, "all_switches": [], "last_act_at": now,
                       "mod_switches": {},
                       "switches": [{"scope": "all", "layer": "control", "why": "codex at its leave line", "said": None,
                                     "date": "2026-12-16", "until": None, "act": "ct_001203", "at_pacific": "x",
                                     "extra": json.dumps({"provider": "codex"})}]}, f)
        old = os.environ.get("RM_CONTROL_SNAPSHOT")
        os.environ["RM_CONTROL_SNAPSHOT"] = copy
        try:
            b = PP.blocks(None)
            check(b is None, "on SteveDesktop a provider stop in Archmagi's copy is no pipeline pause", b)
            b = C.blocked(spec("pv3", family="codex_lane", provider="codex")) or ""
            check("codex at its leave line" in b, "on SteveDesktop the copy's provider stop refuses a Codex run", b)
            b = C.blocked(spec("pv4", family="gemini_lane", provider="gemini"))
            check(b is None, "on SteveDesktop a Gemini run passes the copy's Codex stop", b)
        finally:
            if old is None:
                os.environ.pop("RM_CONTROL_SNAPSHOT", None)
            else:
                os.environ["RM_CONTROL_SNAPSHOT"] = old
    finally:
        if oldpz is None:
            os.environ.pop("RM_PIPELINE_PAUSE_FILE", None)
        else:
            os.environ["RM_PIPELINE_PAUSE_FILE"] = oldpz


def t_his_hold_lifts_by_him_or_the_conductor():
    """Promise his-hold-lifts-by-him-or-the-conductor: only `mod_owner_hold.py lift <Mod>` lifts his hold, with his
    words (--said) or as the Conductor's lift (--per-ruling RIMMANDRAKE_ENACT_CONDUCTOR_MAY_LIFT_HOLD_NOT_HIM_ALONE
    --why). `pipe on <Mod>`, `pipe on all`, `pipe undo` of the hold, a lift without words, with blank words, citing
    another ruling, with no reason or with both his words and the ruling, and a hand edit deleting the file's row each leave it held."""
    import mod_owner_hold as OH
    with hold_fixture([], "lift_only") as hf, conductor_ledger():
        rc, out = ohcli("hold", "Graffiti", "--said", "stop Graffiti", "--date", "2026-11-19")
        act = C.mod_holds()["Graffiti"]["act"]

        def held(what):
            b = C.blocked(spec("lw-" + what.split()[0], mod="Graffiti")) or ""
            check("HELD BY OWNER" in b and "Graffiti" in OH.load(), "after %s Graffiti is still held by him" % what, b)
        check(rc == 0, "the hold is written", out)
        held("the hold")
        for args in (("on", "Graffiti"), ("on", "mod:Graffiti"), ("on", "all")):
            rc, out, _ = pipe(*args, "--why", "try to lift it")
            if args[1] != "all":
                check("still HELD BY OWNER" in out, "`pipe %s` says his hold stays" % " ".join(args), out)
            held("pipe " + " ".join(args))
        rc, out, _ = pipe("undo", act, "--why", "try to undo his hold")
        check(rc != 0, "`pipe undo` of his hold act is refused", (rc, out))
        held("pipe undo")
        rc, out = ohcli("lift", "Graffiti")
        check(rc != 0, "a lift without --said is refused", rc)
        held("lift-without-words")
        rc, out = ohcli("lift", "Graffiti", "--said", "  ")
        check(rc != 0, "a lift with blank words is refused", (rc, out))
        held("lift-with-blank-words")
        json.dump({"holds": []}, open(hf, "w"))
        held("hand-edit deleting the row")
        OH.mirror()
        check("Graffiti" in file_holds(hf), "the next mirror writes the deleted row back from the store")
        for bad, what in ((("--per-ruling", "CONDUCTOR_AUTHORITY_DECIDE_NO_ASKING_MOM", "--why", "go"), "another ruling"),
                          (("--per-ruling", LIFT_RULING), "the ruling with no reason"),
                          (("--per-ruling", LIFT_RULING, "--why", "  "), "the ruling with a blank reason"),
                          (("--said", "go on", *CONDUCTOR_ARGS), "his words and the ruling both")):
            rc, out = ohcli("lift", "Graffiti", *bad)
            check(rc != 0, "a lift citing %s is refused" % what, (rc, out))
            held("lift-citing-" + what.replace(" ", "-"))
        rc, out = ohcli("lift", "Graffiti", "--said", "go on Graffiti")
        check(rc == 0 and C.blocked(spec("lw-z", mod="Graffiti")) is None and "Graffiti" not in OH.load(),
              "`mod_owner_hold.py lift Graffiti --said` lifts it", (rc, out))
        ohcli("hold", "Cauldron", "--said", "stop Cauldron", "--date", "2026-11-19")
        rc, out = ohcli("lift", "Cauldron", *CONDUCTOR_ARGS)
        check(rc == 0 and C.blocked(spec("lw-c", mod="Cauldron")) is None and "Cauldron" not in OH.load(),
              "the Conductor's lift (`--per-ruling %s --why`) lifts it" % LIFT_RULING, (rc, out))
        check("READY" in out, "the Conductor's lift says the mod still waits for its readiness list", out)


def t_gates_on_stevedesktop_read_archmagis_copy():
    """The switch read of every door (blocked, `pipe why`, admission) and the pause reader read Archmagi's copy on
    SteveDesktop, never the local store's stale holds; the local store's own run stops (item:, unit:)
    still bind. 2026-12-05: SteveDesktop's store kept his Graffiti hold (ct_000030, a 2026-12-02 mirror) after the
    Conductor lifted it on Archmagi (ct_000630), so the fresh reader and a launch were refused there."""
    fresh()
    C.hold_owner("Graffiti", "Stop that Graffiti work.", date="2026-11-18", p=DB)
    C.switch("mod:Graffiti", True, "stopped (kill): force kill test", p=DB)
    C.switch("item:LOCAL_STOPPED_ITEM", True, "stopped (at_easy_spot): local run", p=DB)
    copy = os.path.join(TMP, "snapshot.json")
    now = time.time()
    doc = {"schema": 1, "rev": 671, "sent_at": now, "sent_at_utc": "x", "source_host": "Archmagi",
           "settings": {}, "owner_holds": {},
           "advancing": [], "all_switches": [], "last_act_at": now, "mod_switches": {},
           "switches": [{"scope": "mod:Cauldron", "layer": "owner", "why": "his hold", "said": "stop Cauldron",
                         "date": "2026-11-16", "until": None, "act": "ct_000001", "at_pacific": "x"}]}

    def write(d):
        with open(copy, "w") as f:
            json.dump(d, f)
    write(doc)
    old = os.environ.get("RM_CONTROL_SNAPSHOT")
    os.environ["RM_CONTROL_SNAPSHOT"] = copy
    try:
        b = C.blocked(spec("g1", family="detached", mod="Graffiti"))
        check(b is None, "a hold and an off that only the local store keeps refuse nothing on SteveDesktop", b)
        b = C.blocked(spec("g2", family="detached", mod="Cauldron")) or ""
        check("HELD BY OWNER" in b and "stop Cauldron" in b, "his hold in Archmagi's copy refuses the launch", b)
        admitted = C.admit(spec("rm-probe-copy-graffiti", family="detached", mod="Graffiti"))
        check(admitted["ok"], "admission ignores the local hold and off lifted in Archmagi's copy", admitted)
        if admitted["ok"]:
            code, line = C.condition(admitted["run"])
            check(code == 0, "the start check also ignores the local hold and off", (code, line))
        refused = C.admit(spec("rm-probe-copy-cauldron", family="detached", mod="Cauldron"))
        why = refused["why"] or ""
        check(not refused["ok"] and "HELD BY OWNER" in why and "stop Cauldron" in why,
              "admission refuses with his hold reason from Archmagi's copy", refused)
        b = C.blocked(spec("g3", family="detached", item="LOCAL_STOPPED_ITEM")) or ""
        check("at_easy_spot" in b, "the local store's stop of its own run still binds", b)
        import pipeline_pause as PP
        pz = os.path.join(TMP, "no_pause.json")
        oldpz = os.environ.get("RM_PIPELINE_PAUSE_FILE")
        os.environ["RM_PIPELINE_PAUSE_FILE"] = pz
        try:
            b = PP.blocks("Graffiti")
            check(b is None, "the pause reader on SteveDesktop ignores an off that only the local store keeps", b)
            doc["switches"].append({"scope": "mod:ColdStorage", "layer": "control", "why": "waits for its list",
                                    "said": None, "date": "2026-12-05", "until": None, "act": "ct_000664",
                                    "at_pacific": "x"})
            write(doc)
            b = PP.blocks("ColdStorage") or ""
            check("waits for its list" in b, "the pause reader on SteveDesktop reads an off in Archmagi's copy", b)
        finally:
            if oldpz is None:
                os.environ.pop("RM_PIPELINE_PAUSE_FILE", None)
            else:
                os.environ["RM_PIPELINE_PAUSE_FILE"] = oldpz
        doc["sent_at"] = now - 86400
        write(doc)
        try:
            b = C.blocked(spec("g6", family="detached", mod="Graffiti"))
            check(False, "a stale copy refuses, never reads the local store", b)
        except C.Unreadable as e:
            check("stale" in str(e), "a stale copy: the read says UNMEASURED with its cause", str(e))
        try:
            got_pp = PP.store_entries()
            check(False, "the pause reader raises Unreadable on a stale copy", got_pp)
        except C.Unreadable as e:
            check("stale" in str(e), "the pause reader keeps the stale copy's cause", str(e))
    finally:
        if old is None:
            os.environ.pop("RM_CONTROL_SNAPSHOT", None)
        else:
            os.environ["RM_CONTROL_SNAPSHOT"] = old
    b = C.blocked(spec("g7", family="detached", mod="Graffiti")) or ""
    check("HELD BY OWNER" in b, "on Archmagi (no copy) the store's own hold binds", b)


def t_every_gate_reads_the_run_order_and_says_what_it_covers():
    """Promise every-gate-reads-the-run-order-and-says-what-it-covers: a gate inside a run whose order covers another
    mod names what that order covers; an order that covers the mod, and a run with no order, get no such line."""
    fresh()
    C.switch("mod:GimmeSomeSlack", True, "pipe off GimmeSomeSlack")
    for unit, mods in (("rm-detached-bench-look-order-1", ["GimmeSomeSlack"]),
                       ("rm-detached-bench-look-order-2", ["Ignition"])):
        with _as(None):
            a = C.admit(spec(unit, family="detached",
                             ordered_fix={"why": "his walk fault of 7:25", "by": "conductor", "mods": mods}))
        check(a["ok"], "control admits the ordered run %s" % unit, a)

    def gap(n):
        with contextlib.closing(C.read()) as c:
            return C.order_gap(c, ["GimmeSomeSlack"], env={"RM_ROLE_UNIT": "rm-detached-bench-%s" % n})
    check(gap("look-order-1") == "", "an order that covers the mod leaves no gap", gap("look-order-1"))
    check("covers Ignition, not GimmeSomeSlack" in gap("look-order-2"),
          "planted: an order of another mod says what it covers", gap("look-order-2"))
    check(gap("no-order-1") == "", "planted: a run with no order gets no such line", gap("no-order-1"))


def t_a_void_is_written_once():
    """Promise a-void-is-written-once: a second void of one run writes no second act and gives the first act back."""
    fresh()
    a = C.admit(spec("rm-probe-void-once", mod="Graffiti"))
    one = C.void(a["run"], "a system fault")
    two = C.void("rm-probe-void-once", "again")
    n = len(C._q("SELECT * FROM acts WHERE kind='void'"))
    check(not one["replayed"] and two["replayed"] and two["act"]["id"] == one["act"]["id"] and n == 1,
          "the second void replays the first", (one, two, n))
    check({a["run"], "rm-probe-void-once"} <= set(C.voided()), "both names of the run read void", C.voided())


def main():
    # its probe units have fixed names in the one user systemd: runs on one machine (sibling clones' ./publish) take
    # turns, or one run's unit is "already loaded" for the other (RIMMANDRAKE_SERIALIZE_CONTROL_SELFTEST_SIBLINGS_SHARE_UNIT_NAMES)
    import fcntl
    lock = open("/tmp/rm-selftest-control-%d.lock" % os.getuid(), "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        print("selftest_control: waiting for %s: another clone's run holds it" % lock.name, flush=True)
        fcntl.flock(lock, fcntl.LOCK_EX)
    only = [a for a in sys.argv[1:] if a.startswith("t_")]
    for t in (t_race, t_stop_review_fixes, t_crash, t_his_hold_refuses_launch, t_every_change_is_an_act, t_before_is_read,
              t_same_command_twice, t_permit_never_ghosts, t_review_claims_eight, t_review_claims_round_two,
              t_a_provider_stop_is_no_pipeline_pause, t_verbs, t_scope, t_unreadable, t_a_unit_a_test_launches_carries_the_test_mark, t_clones, t_stop,
              t_an_account_end_kill_is_carried_on, t_kill_bookkeeping, t_sites,
              t_hooks_in_run_clone, t_review_claims_round_three,
              t_review_round_four_p1,
              t_reused_name_runs_again, t_end_receipt_outlives_its_clone, t_start_check_runs_the_admitting_code,
              t_stop_reaches_the_agent, t_kill_verified_dead, t_killed_run_needs_no_hand_step,
              t_killed_run_return_unit_finds_a_big_root_clone,
              t_probe_never_lies, 
              t_hold_file_mirrors_the_store,
              t_conductor_lift_only_from_its_window,
              t_conductors_lift_is_its_own_act, t_mirror_failure_is_an_alarm, t_held_stays_held_across_the_mirror,
              t_deadline_is_wall_clock, t_undo_disarms_escalation, t_an_unseeded_mod_can_be_switched_off,
              t_a_stop_outlives_its_target_and_still_lifts,
              t_an_off_over_a_live_switch_names_the_one_it_replaces,
              t_a_test_process_starts_no_real_unit, t_a_test_process_never_writes_the_real_ledger,
              t_a_write_now_order_says_write_then_end,
              t_a_conductor_launch_passes_all_off_by_its_own_act,
              t_an_ordered_fix_passes_its_mod_off_by_its_own_act, t_an_order_covers_the_mods_its_brief_names,
              t_a_conductor_launch_is_its_own_order,
              t_a_refusal_names_the_ordered_fix_path, t_show_on_stevedesktop_reads_archmagis_copy,
              t_archmagis_game_hold_never_binds_on_stevedesktop,
              t_his_hold_lifts_by_him_or_the_conductor, t_gates_on_stevedesktop_read_archmagis_copy,
              t_every_gate_reads_the_run_order_and_says_what_it_covers, t_a_void_is_written_once,
              t_on_copy_host_and_import_probe, t_pipeline_pause_snapshot_import_fails_closed):
        if only and t.__name__ not in only:
            continue
        print("== %s" % t.__name__)
        try:
            t()
        except Exception as e:      # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s raised %s: %s" % (t.__name__, type(e).__name__, e))
    for u in UNRUN:
        print("UNRUN %s" % u)
    shutil.rmtree(TMP, ignore_errors=True)
    if FAILS:
        print("FAILED %d: %s" % (len(FAILS), "; ".join(FAILS[:8])))
        return 1
    if UNRUN:
        print("FAILED: %d part(s) UNRUN (a test that could not look is not a pass)" % len(UNRUN))
        return 1
    print("PASS selftest_control")
    return 0


if __name__ == "__main__":
    sys.exit(main())
