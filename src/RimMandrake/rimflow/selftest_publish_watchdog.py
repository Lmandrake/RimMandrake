#!/usr/bin/env python3
"""Selftest of publish_watchdog.py. Page: design/specs/2026-12-03-publish-watchdog/boundary.md; one test per promise,
named as the promise. Every gate, clone, log and state is under a temp folder: no real line, log or process is touched.

    python3 selftest_publish_watchdog.py              the promises (exit 0 all green, 1 a red)
    python3 selftest_publish_watchdog.py --mutants    plant each fault in a copy of publish_watchdog.py; each must go red
PUBLISH_WATCHDOG_UNDER_TEST=<file> runs the promises against that copy (the --mutants harness sets it).
"""
import importlib.util
import json
import os
import shutil
import shlex
import signal
import subprocess
import sys
import tempfile
import time
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.join(HERE, "..", "Utils")
sys.path.insert(0, UTILS)
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
UNDER = os.environ.get("PUBLISH_WATCHDOG_UNDER_TEST") or os.path.join(HERE, "publish_watchdog.py")
for _k in ("RM_TREECHECK_SLOTS", "RM_MACHINE_SETTINGS_FILE", "RM_CONDUCTOR_LOG"):
    os.environ.pop(_k, None)


def load():
    spec = importlib.util.spec_from_file_location("publish_watchdog", UNDER)
    m = importlib.util.module_from_spec(spec)
    sys.modules["publish_watchdog"] = m
    spec.loader.exec_module(m)
    return m


W = load()
BASE = tempfile.mkdtemp(prefix="pubwatch-", dir=os.path.expanduser("~/.cache"))
__import__("atexit").register(shutil.rmtree, BASE, True)
FAILS = []
T0 = 1796400000.0           # a fixed clock: ticks are called with now=T0, T0+60, ...

HOLD = r"""
import fcntl, os, sys, time
p, text = sys.argv[1], sys.argv[2]
os.makedirs(os.path.dirname(p), exist_ok=True)
fd = os.open(p, os.O_CREAT | os.O_RDWR, 0o644)
fcntl.flock(fd, fcntl.LOCK_EX)
if text:
    os.ftruncate(fd, 0); os.write(fd, text.encode())
print("held", flush=True)
time.sleep(600)
"""


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def hold(path, text="", cwd=None, argv0="publish-probe"):
    """A child that holds `path`'s flock (writing `text` into it) and names itself `argv0` (a publish, to the watchdog)."""
    code = os.path.join(BASE, "hold-%s" % os.path.basename(argv0))
    os.makedirs(code, exist_ok=True)
    script = os.path.join(code, os.path.basename(argv0))
    if not os.path.exists(script):
        open(script, "w").write(HOLD)
    p = subprocess.Popen([sys.executable, script, path, text], cwd=cwd, stdout=subprocess.PIPE, text=True)
    p.stdout.readline()
    return p


def dead_pid():
    p = subprocess.Popen([sys.executable, "-c", "pass"])
    p.wait()
    return p.pid


def ticker(tmp, now, **kw):
    log = os.path.join(tmp, "conductor", "log.md")
    os.makedirs(os.path.dirname(log), exist_ok=True)
    kw.setdefault("relay", False)
    kw.setdefault("killer", lambda pid, sig: None)    # never a real signal from a test (a plant could aim one anywhere)
    kw.setdefault("host", "Testhost")
    return W.Ticker(os.path.join(tmp, "rm"), kw.pop("main_repo", tmp), log, now=now, **kw), log


def log_lines(log):
    return [ln for ln in open(log).read().splitlines() if W.HEAD in ln] if os.path.exists(log) else []


def g(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


# ---- the promises ------------------------------------------------------------------------------------------------

def t_a_dead_holders_record_is_cleared_and_said(tmp):
    """slot.0's lock is free while its record, written by a holder that empties it at its drop ([drops]), names a pid
    that died: the record is cleared and one line says so. slot.1's record has no mark (a holder of the code before,
    whose drop left it): cleared, counted in the reading, and no line (it is no death)."""
    gate = os.path.join(tmp, "rm", ".treecheck-slots")
    os.makedirs(gate)
    pid, old = dead_pid(), dead_pid()
    open(os.path.join(gate, "slot.0"), "w").write("%d tree checks ./publish -m x [drops]\n" % pid)
    open(os.path.join(gate, "slot.1"), "w").write("%d tree checks ./publish -m y\n" % old)
    t, log = ticker(tmp, T0)
    t.tick()
    lines = log_lines(log)
    recs = [open(os.path.join(gate, "slot.%d" % i)).read() for i in (0, 1)]
    cleared = json.load(open(os.path.join(tmp, "rm", W.HOME, "reading.json"))).get("records_cleared")
    check(recs == ["", ""] and len(lines) == 1 and "slot.0" in lines[0] and str(pid) in lines[0] and cleared == 1,
          "a-dead-holders-record-is-cleared-and-said: records %r, lines %r, quiet clears %r" % (recs, lines, cleared))
    t2, _ = ticker(tmp, T0 + 60)
    t2.tick()
    check(len(log_lines(log)) == 1, "a-dead-holders-record-is-cleared-and-said: a cleared record is not said again")


def t_a_held_slot_whose_holder_is_dead_is_said(tmp):
    """slot.0 is locked by a live process while its record names a dead pid (an inherited lock): said, nothing killed."""
    gate = os.path.join(tmp, "rm", ".treecheck-slots")
    pid = dead_pid()
    h = hold(os.path.join(gate, "slot.0"), "%d tree checks [drops]\n" % pid)
    kills = []
    try:
        t, log = ticker(tmp, T0, killer=lambda p, s: kills.append(p))
        t.tick()
        lines = log_lines(log)
        check(len(lines) == 1 and "inherited lock" in lines[0] and not kills and h.poll() is None,
              "a-held-slot-whose-holder-is-dead-is-said: lines %r, kills %r" % (lines, kills))
    finally:
        h.kill()
        h.communicate()


def t_a_dead_waiters_ticket_is_removed_and_said(tmp):
    q = os.path.join(tmp, "rm", ".treecheck-slots", "queue")
    os.makedirs(q)
    name = "%020d-%d-1" % (int(T0 * 1e9), dead_pid())
    open(os.path.join(q, name), "w").write("n=1\n")
    t, log = ticker(tmp, T0)
    t.tick()
    lines = log_lines(log)
    check(not os.path.exists(os.path.join(q, name)) and len(lines) == 1 and "dead waiter" in lines[0],
          "a-dead-waiters-ticket-is-removed-and-said: ticket %s, lines %r"
          % ("gone" if not os.path.exists(os.path.join(q, name)) else "left", lines))


def t_a_waiter_stuck_beside_a_free_slot_is_said_once(tmp):
    """A waiter of 11 min whose ticket says n=1 while the machine's count is 2, slot.0 held and slot.1 free: nothing at
    the first or an early look, one line at confirmation (naming its old count), no repeat. A waiter of 5 min: nothing."""
    rm = os.path.join(tmp, "rm")
    gate = os.path.join(rm, ".treecheck-slots")
    settings = os.path.join(rm, "runner", "infrastructure", "stevedesktop", "testcentre_env.sh")
    os.makedirs(os.path.dirname(settings))
    open(settings, "w").write("export RM_TREECHECK_SLOTS=2\n")
    procs = []
    try:
        procs.append(hold(os.path.join(gate, "slot.0"), "%d tree checks\n" % os.getpid()))
        old = hold(os.path.join(gate, "queue", "%020d-%d-1" % (int((T0 - 660) * 1e9), 1)), "n=1\n", argv0="sleeper")
        young = hold(os.path.join(gate, "queue", "%020d-%d-2" % (int((T0 - 300) * 1e9), 1)), "n=1\n", argv0="sleeper")
        procs += [old, young]
        said = []
        for offset in (0, 1, 49, 50, 110):
            t, log = ticker(tmp, T0 + offset, main_repo=os.path.join(tmp, "no-repo"), fetch=lambda r: (True, None))
            t.tick()
            said.append(len(log_lines(log)))
        lines = log_lines(log)
        check(said == [0, 0, 0, 1, 1] and "slot.1" in lines[0] and "n=1" in lines[0] and "older count" in lines[0],
              "a-waiter-stuck-beside-a-free-slot-is-said-once: lines after each look %s (%r)" % (said, lines))
    finally:
        for p in procs:
            p.kill()
            p.communicate()


def origin_and_clones(tmp):
    bare, seed, work, mainc = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work", "main"))
    g("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
    g("clone", "-q", bare, seed, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
        g("config", k, v, cwd=seed)
    open(os.path.join(seed, "a.py"), "w").write("x = 1\n")
    open(os.path.join(seed, "other.txt"), "w").write("base\n")
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "base", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    for c in (work, mainc):
        g("clone", "-q", bare, c, cwd=tmp)
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
            g("config", k, v, cwd=c)
    return bare, seed, work, mainc


def t_a_publish_whose_work_is_on_main_is_ended_after_two_looks(tmp):
    """A holder and waiter whose work landed beside an unrelated change get SIGTERM after confirmed fresh looks."""
    bare, seed, work, mainc = origin_and_clones(tmp)
    other = os.path.join(tmp, "other")
    g("clone", "-q", bare, other, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid")):
        g("config", k, v, cwd=other)
    open(os.path.join(work, "a.py"), "w").write("x = 2\n")
    g("commit", "-qam", "a to 2", cwd=work)
    open(os.path.join(other, "a.py"), "w").write("x = 9\n")
    g("commit", "-qam", "a to 9", cwd=other)
    open(os.path.join(seed, "a.py"), "w").write("x = 2\n")
    open(os.path.join(seed, "other.txt"), "a").write("more\n")
    g("commit", "-qam", "landed elsewhere", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    q = os.path.join(tmp, "rm", ".treecheck-slots", "queue")
    landed = hold(os.path.join(q, "%020d-%d-1" % (int(T0 * 1e9), 0)), "n=1\n", cwd=work, argv0="./publish")
    stays = hold(os.path.join(q, "%020d-%d-2" % (int(T0 * 1e9), 0)), "n=1\n", cwd=other, argv0="./publish")
    # the ticket names its waiter's pid: rename each to its holder's
    for p, i in ((landed, 1), (stays, 2)):
        os.rename(os.path.join(q, "%020d-%d-%d" % (int(T0 * 1e9), 0, i)), os.path.join(q, "%020d-%d-%d" % (int(T0 * 1e9), p.pid, i)))
    kills = []
    procs = [landed, stays]
    try:
        slot = os.path.join(os.path.dirname(q), "slot.0")
        holder = hold(slot, cwd=work, argv0="./publish")
        procs.append(holder)
        with open(slot, "w") as record:
            record.write("%d tree checks ./publish [drops]\n" % holder.pid)
        main_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=seed, text=True).strip()[:12]
        got = []
        # Fetch recovers at +60. The next two looks bracket the 50-second confirmation threshold.
        for offset in (0, 1, 50, 51, 60, 109, 110):
            fetch = (lambda repo: (False, "fetch failed")) if offset in (50, 51) else None
            t, log = ticker(tmp, T0 + offset, main_repo=mainc,
                            killer=lambda pid, sig: kills.append((pid, sig)), fetch=fetch)
            t.tick()
            got.append(list(kills))
        lines = log_lines(log)
        expected = sorted([(landed.pid, signal.SIGTERM), (holder.pid, signal.SIGTERM)])
        promise = "a-publish-whose-work-is-on-main-is-ended-after-two-looks"
        check(not any(got[:-1]) and sorted(got[-1]) == expected,
              "%s: signals after each look %r" % (promise, got))
        ended = [line for line in lines if "already on" in line]
        check(len(ended) == 2 and all(
            any(all(part in line for part in ("pid %d (" % pid, role, work, main_sha, "sent SIGTERM")) for line in ended)
            for pid, role in ((landed.pid, "waiter"), (holder.pid, "holder of slot.0"))
        ), "%s: termination lines %r" % (promise, ended))
        fetch_lines = [line for line in lines if "origin/main cannot be read" in line or "origin/main can be read again" in line]
        check(len(fetch_lines) == 2 and "cannot be read" in fetch_lines[0] and "can be read again" in fetch_lines[1]
              and not got[2] and not got[3],
              "a-gate-that-cannot-be-read-reads-unknown: failed fetch signals %r, lines %r" % (got[2:4], fetch_lines))
    finally:
        for p in procs:
            p.kill()
            p.communicate()


def t_on_main_uses_the_fetched_merge_base(tmp):
    import landed_content

    _bare, seed, work, mainc = origin_and_clones(tmp)
    config = "other.txt"
    with open(os.path.join(seed, config), "w") as f:
        f.write("inherited config\n")
    g("commit", "-qam", "change config", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("fetch", "-q", "origin", "main:refs/heads/publish-base", cwd=work)
    g("switch", "-q", "publish-base", cwd=work)
    g("update-ref", "refs/remotes/origin/main", "HEAD^", cwd=work)
    for clone in (work, seed):
        with open(os.path.join(clone, "a.py"), "w") as f:
            f.write("x = 2\n")
        if clone == seed:
            with open(os.path.join(clone, config), "w") as f:
                f.write("new config on main\n")
        g("commit", "-qam", "change task", cwd=clone)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("fetch", "-q", "origin", cwd=mainc)
    verdict, _, why = landed_content.on_main(work, main_repo=mainc)
    check(verdict is True, "on-main-uses-the-fetched-merge-base: %s" % why)


def t_a_gate_that_cannot_be_read_reads_unknown(tmp):
    gate = os.path.join(tmp, "rm", ".treecheck-slots")
    os.makedirs(gate)
    os.chmod(gate, 0)
    try:
        if os.access(gate, os.R_OK):            # root reads it anyway: this case cannot be staged here
            check(True, "a-gate-that-cannot-be-read-reads-unknown: SKIPPED (this user reads a mode-0 folder)")
            return
        readings = []
        for i in range(2):
            t, log = ticker(tmp, T0 + 60 * i)
            t.tick()
            readings.append(json.load(open(os.path.join(tmp, "rm", W.HOME, "reading.json")))["gates"][W.WIDE])
        lines = log_lines(log)
        check(readings == ["unknown", "unknown"] and len(lines) == 1 and "unknown, not free" in lines[0],
              "a-gate-that-cannot-be-read-reads-unknown: readings %s, lines %r" % (readings, lines))
    finally:
        os.chmod(gate, 0o755)
    t, log = ticker(tmp, T0 + 120)
    t.tick()
    lines = log_lines(log)
    check(len(lines) == 2 and "read again" in lines[1], "a-gate-that-cannot-be-read-reads-unknown: one line when it reads "
          "again (%r)" % lines[1:])


def t_the_relay_carries_each_host_line_once(tmp):
    """Archmagi relays each new outcome line of the other machine once; a host that cannot be read reads unknown, said
    once until it reads again."""
    rec = {"at": W.iso(T0), "host": "SteveDesktop", "kind": "ended-on-main", "key": "k1", "text": "the publish pid 7 X"}
    reading = {"at": W.iso(T0), "host": "SteveDesktop", "gates": {}}
    answers = [(None, "ssh timed out"), (None, "ssh timed out"),
               (json.dumps(rec) + "\n\nREADING\n" + json.dumps(reading), None),
               (json.dumps(rec) + "\n\nREADING\n" + json.dumps(reading), None)]
    counts = []
    for i, ans in enumerate(answers):
        t, log = ticker(tmp, T0 + 30 * i, relay=True, ssh=lambda target, cmd, a=ans: a)
        t.tick()
        counts.append(len(log_lines(log)))
    lines = log_lines(log)
    check(counts == [1, 1, 3, 3] and "unknown, not free" in lines[0] and "read again" in lines[1]
          and "SteveDesktop (relayed): the publish pid 7 X" in lines[2],
          "the-relay-carries-each-host-line-once: lines after each tick %s (%r)" % (counts, lines))


def t_a_stale_relay_reading_is_unknown(tmp):
    name = "SteveDesktop"
    rec = {"at": W.iso(T0), "key": "k1", "text": "a remote act"}
    stale = {"at": W.iso(T0 - 601)}
    fresh = {"at": W.iso(T0 + 120)}
    readings = []
    for i, reading in enumerate((stale, stale, fresh)):
        reply = json.dumps(rec) + "\n\nREADING\n" + json.dumps(reading)
        t, log = ticker(tmp, T0 + 60 * i, relay=True, ssh=lambda target, cmd: (reply, None))
        t.tick()
        with open(os.path.join(t.home, "reading.json")) as f:
            readings.append(json.load(f)["relayed"][name])
    lines = log_lines(log)
    check(readings == ["unknown", "unknown", "0 new line(s)"] and len(lines) == 3
          and "reads unknown" in lines[0] and "a remote act" in lines[1] and "reads again" in lines[2],
          "a-stale-relay-reading-is-unknown: readings %r, lines %r" % (readings, lines))


SERVICE = os.path.join(UTILS, "systemd", "rm-publish-watchdog.service")


def check_service_command(unit):
    commands = [shlex.split(line.split("=", 1)[1]) for line in unit.splitlines()
                if line.startswith("ExecStart=")]
    dispatch = "/home/mandrake/rm/dispatch"
    check(len(commands) == 1 and commands[0][1:] == [
        dispatch + "/src/RimMandrake/rimflow/publish_watchdog.py", "tick", "--main-repo", dispatch,
    ], "the-service-runs-a-watchdog-tick: ExecStart is %r" % commands)


def t_the_service_runs_a_watchdog_tick(tmp):
    with open(SERVICE) as f:
        check_service_command(f.read())


def fake_proc_pid(proc_root, pid, state="S", start_ticks="12345", argv=("python3", "publish.py"),
                  cwd=None, fd1=None, fd2=None):
    """Populate a fake /proc/<pid> directory for offline tests without touching live /proc."""
    pdir = os.path.join(proc_root, str(pid))
    os.makedirs(os.path.join(pdir, "fd"), exist_ok=True)
    # /proc/<pid>/stat: pid (comm) state ppid pgrp ... field 22 (index 19 after ') ') is starttime
    fields = [state] + ["0"] * 18 + [str(start_ticks)] + ["0"] * 5
    with open(os.path.join(pdir, "stat"), "w") as f:
        f.write("%d (python3) %s\n" % (pid, " ".join(fields)))
    with open(os.path.join(pdir, "cmdline"), "wb") as f:
        f.write(b"\0".join(a.encode() for a in argv) + b"\0")
    if cwd is not None:
        os.symlink(cwd, os.path.join(pdir, "cwd"))
    if fd1 is not None:
        os.symlink(fd1, os.path.join(pdir, "fd", "1"))
    if fd2 is not None:
        os.symlink(fd2, os.path.join(pdir, "fd", "2"))


def t_oldest_waiting_ticket_age_is_read_and_acted_on(tmp):
    """Offline (fake clock + fake /proc): oldest_wait_s is recorded for each gate; when all wide slots are held and the
    oldest waiter reaches STUCK_S, the watchdog inspects the blocking holders and emits one wait-line-aged outcome."""
    rm = os.path.join(tmp, "rm")
    gate = os.path.join(rm, ".treecheck-slots")
    proc = os.path.join(tmp, "proc")
    settings = os.path.join(rm, "runner", "infrastructure", "stevedesktop", "testcentre_env.sh")
    os.makedirs(os.path.dirname(settings))
    with open(settings, "w") as f:
        f.write("export RM_TREECHECK_SLOTS=1\n")
    fake_proc_pid(proc, 41001, start_ticks="1001")
    fake_proc_pid(proc, 41002, start_ticks="1002")
    fake_proc_pid(proc, 41003, start_ticks="1003")
    procs = []
    try:
        procs.append(hold(os.path.join(gate, "slot.0"), "41001 tree checks ./publish [drops]\n"))
        procs.append(hold(os.path.join(gate, "queue", "%020d-41002-1" % int((T0 - 660) * 1e9)), "n=1\n"))
        procs.append(hold(os.path.join(gate, "queue", "%020d-41003-2" % int((T0 - 120) * 1e9)), "n=1\n"))
        t1, log = ticker(tmp, T0, proc_root=proc, fetch=lambda r: (True, None))
        t1.tick()
        r1 = json.load(open(os.path.join(t1.home, "reading.json")))
        lines1 = log_lines(log)
        t2, _ = ticker(tmp, T0 + 30, proc_root=proc, fetch=lambda r: (True, None))
        t2.tick()
        lines2 = log_lines(log)
        ow = r1.get("readings", {}).get("oldest_wait", {})
        check(r1["gates"][W.WIDE].get("oldest_wait_s") == 660
              and ow.get("oldest_wait_s") == 660
              and ow.get("status") == "raised"
              and ow.get("act") == "reported-wait-line-aged"
              and "41002" in ow.get("outcome", "") and "41001" in ow.get("outcome", "")
              and len(lines1) == 1 and len(lines2) == 1 and "41002" in lines1[0] and "41001" in lines1[0],
              "oldest-waiting-ticket-age-is-read-and-acted-on: reading=%r lines1=%r lines2=%r" % (r1, lines1, lines2))
    finally:
        for p in procs:
            p.kill()
            p.communicate()
    # A young waiter under STUCK_S stays ok with no alarm line.
    sub = os.path.join(tmp, "young")
    gate2 = os.path.join(sub, "rm", ".treecheck-slots")
    procs2 = []
    try:
        procs2.append(hold(os.path.join(gate2, "slot.0"), "41001 tree checks ./publish [drops]\n"))
        procs2.append(hold(os.path.join(gate2, "queue", "%020d-41003-2" % int((T0 - 120) * 1e9)), "n=1\n"))
        ty, logy = ticker(sub, T0, proc_root=proc, fetch=lambda r: (True, None))
        ty.tick()
        ry = json.load(open(os.path.join(ty.home, "reading.json")))
        owy = ry.get("readings", {}).get("oldest_wait", {})
        check(ry["gates"][W.WIDE].get("oldest_wait_s") == 120 and owy.get("status") == "ok"
              and owy.get("act") == "none" and not log_lines(logy),
              "oldest-waiting-ticket-age-is-read-and-acted-on (young): reading=%r lines=%r" % (ry, log_lines(logy)))
    finally:
        for p in procs2:
            p.kill()
            p.communicate()


def t_slot_holder_without_progress_for_two_minutes_raises(tmp):
    """Offline (fake clock + fake /proc): a live holder making progress via check lines, door-timing lines, or
    .check-slots changes stays ok; 2 minutes (120 s) without any new door-timing or check line raises once, and
    resuming progress emits one recovery line."""
    rm = os.path.join(tmp, "rm")
    gate = os.path.join(rm, ".treecheck-slots")
    cgate = os.path.join(rm, ".check-slots")
    proc = os.path.join(tmp, "proc")
    check_log = os.path.join(tmp, "holder_check.log")
    timing_log = os.path.join(tmp, "publish_door.jsonl")
    open(check_log, "w").write("tree checks: starting\n")
    open(timing_log, "w").write("")
    fake_proc_pid(proc, 42001, start_ticks="77777", fd1=check_log)
    procs = []
    try:
        procs.append(hold(os.path.join(gate, "slot.0"), "42001 tree checks ./publish [drops]\n"))
        os.makedirs(cgate, exist_ok=True)
        cslot = os.path.join(cgate, "slot.0")
        procs.append(hold(cslot, "42001 checks of this publish (next: test_a.py) [drops]\n"))

        def tick_at(dt):
            t, log = ticker(tmp, T0 + dt, proc_root=proc, timing_log=timing_log, fetch=lambda r: (True, None))
            t.tick()
            return json.load(open(os.path.join(t.home, "reading.json"))), log_lines(log)

        r0, l0 = tick_at(0)
        # New check line at +60 resets progress clock
        with open(check_log, "a") as f:
            f.write("pipeline checks: 1 green\n")
        r60, l60 = tick_at(60)
        r150, l150 = tick_at(150)  # 90 s since +60 (< 120 s) -> still ok
        # New door-timing line at +160 resets progress clock
        with open(timing_log, "a") as f:
            f.write(json.dumps({"result": "PUBLISHED abc123", "total_s": 42.0}) + "\n")
        r160, l160 = tick_at(160)
        r200, l200 = tick_at(200)  # 40 s since +160 timing line (140 s since +60 check line) -> stays ok only if timing counted
        # Check-slot progress at +240 resets progress clock
        with open(cslot, "w") as f:
            f.write("42001 checks of this publish (next: test_b.py) [drops]\n")
        r240, l240 = tick_at(240)
        r359, l359 = tick_at(359)  # 119 s since +240 -> still ok
        r360, l360 = tick_at(360)  # 120 s since +240 -> RAISES!
        r420, l420 = tick_at(420)  # 180 s -> no duplicate line
        # Progress resumes at +450 -> recovery line
        with open(check_log, "a") as f:
            f.write("pipeline checks: 2 green\n")
        r450, l450 = tick_at(450)

        hp359 = r359.get("readings", {}).get("holder_progress", {})
        hp360 = r360.get("readings", {}).get("holder_progress", {})
        hp450 = r450.get("readings", {}).get("holder_progress", {})
        check(not l0 and not l60 and not l150 and not l160 and not l200 and not l240 and not l359
              and hp359.get("status") == "ok"
              and hp360.get("status") == "raised" and hp360.get("act") == "reconciled-and-raised"
              and len(l360) == 1 and "42001" in l360[0] and "slot.0" in l360[0] and "120 s" in l360[0]
              and len(l420) == 1
              and hp450.get("status") == "ok" and len(l450) == 2 and "reads again" in l450[1],
              "slot-holder-without-progress-for-two-minutes-raises: hp359=%r hp360=%r hp450=%r lines=%r"
              % (hp359, hp360, hp450, l450))
    finally:
        for p in procs:
            p.kill()
            p.communicate()


def t_holders_share_one_timing_observation_per_tick(tmp):
    """Two holders receive the same timing fact; a later tick observes appended timing bytes."""
    gate = os.path.join(tmp, "rm", W.WIDE)
    os.makedirs(gate)
    timing = os.path.join(tmp, "publish_door.jsonl")
    body = b'{"result":"PUBLISHED 33eeffcd1d24c4634078d43c8cd9f137f42be567"}\n'
    with open(timing, "wb") as f:
        f.write(body)
    slots = [{"i": i, "state": "held", "pid": 45001 + i, "alive": True, "record": "held", "mtime_ns": 1}
             for i in range(2)]
    data = {"slots": slots, "waiters": [], "acts": [], "quiet_cleared": 0, "dead_slots": []}
    actual = W._file_progress
    with patch.object(W, "read_gate", return_value=data), \
            patch.object(W, "work_on_main", return_value=(False, None, "not landed", None)), \
            patch.object(W, "_file_progress", wraps=actual) as reads:
        for dt, expected in ((0, body), (60, body + b'new timing line\n')):
            with open(timing, "wb") as f:
                f.write(expected)
            reads.reset_mock()
            t, _ = ticker(tmp, T0 + dt, timing_log=timing, proc_root=os.path.join(tmp, "proc"),
                          fetch=lambda root: (True, None))
            t.tick()
            signatures = [v["sig"]["timing"] for v in t.state["progress"].values()]
            check(signatures == [[len(expected), expected.count(b"\n")]] * 2,
                  "holders-share-one-timing-observation-per-tick: both exact signatures %r" % signatures)
            check(reads.call_count == 1,
                  "holders-share-one-timing-observation-per-tick: timing reads %d, expected 1" % reads.call_count)
        data["slots"] = []
        reads.reset_mock()
        t, _ = ticker(tmp, T0 + 120, timing_log=timing)
        t.tick()
        check(reads.call_count == 0 and not t.state["progress"],
              "holders-share-one-timing-observation-per-tick: no holders, no timing read")


def t_verifier_oldest_uncovered_age_is_read_and_acted_on(tmp):
    """Reads <rm_root>/door-reads-refresh/reading.json oldest_uncovered_s: healthy stays ok; > 900 s invokes the
    automatic verifier act and emits one outcome; corrupt/stale/missing reading reads UNKNOWN (never ok/free) and acts."""
    vdir = os.path.join(tmp, "rm", "door-reads-refresh")
    os.makedirs(vdir)
    vpath = os.path.join(vdir, "reading.json")
    kicks = []

    def act(info):
        kicks.append(info)
        return "started rm-door-reads-refresh.service"

    def tick_with(payload, dt):
        if payload is None:
            if os.path.exists(vpath):
                os.unlink(vpath)
        elif isinstance(payload, str):
            open(vpath, "w").write(payload)
        else:
            open(vpath, "w").write(json.dumps(payload))
        t, log = ticker(tmp, T0 + dt, verifier_act=act)
        t.tick()
        return json.load(open(os.path.join(t.home, "reading.json"))), log_lines(log)

    # 1. Healthy reading (+00:00 ISO format as door_reads_refresh.py writes)
    r_ok, l_ok = tick_with({"at": "2026-12-04T15:59:00+00:00", "oldest_uncovered_s": 120,
                            "oldest_uncovered": "abc123"}, 0)
    # 2. Over threshold (1200 s > 900 s) -> raises and acts once
    r_hi, l_hi = tick_with({"at": W.iso(T0 + 60), "oldest_uncovered_s": 1200,
                            "oldest_uncovered": "def456"}, 60)
    r_hi2, l_hi2 = tick_with({"at": W.iso(T0 + 120), "oldest_uncovered_s": 1260,
                              "oldest_uncovered": "def456"}, 120)
    # 3. Recovers to 0 -> recovery line
    r_rec, l_rec = tick_with({"at": W.iso(T0 + 180), "oldest_uncovered_s": 0,
                              "oldest_uncovered": "none"}, 180)
    # 4. Corrupt JSON -> UNKNOWN (never ok/free) and acts
    r_bad, l_bad = tick_with("{not json", 240)
    # 5. Stale reading (> 3600 s old) -> UNKNOWN
    r_stale, l_stale = tick_with({"at": W.iso(T0 - 4000), "oldest_uncovered_s": 0}, 300)

    v_ok = r_ok.get("readings", {}).get("verifier", {})
    v_hi = r_hi.get("readings", {}).get("verifier", {})
    v_bad = r_bad.get("readings", {}).get("verifier", {})
    v_stale = r_stale.get("readings", {}).get("verifier", {})
    check(v_ok.get("status") == "ok" and v_ok.get("oldest_uncovered_s") == 120 and v_ok.get("act") == "none"
          and not l_ok
          and v_hi.get("status") == "raised" and v_hi.get("oldest_uncovered_s") == 1200
          and v_hi.get("act") == "kicked-verifier" and len(l_hi) == 1 and "1200" in l_hi[0]
          and "started rm-door-reads-refresh.service" in l_hi[0]
          and len(l_hi2) == 1
          and len(l_rec) == 2 and "reads again" in l_rec[1]
          and v_bad.get("status") == "UNKNOWN" and r_bad.get("verifier") == "unknown"
          and v_stale.get("status") == "UNKNOWN" and r_stale.get("verifier") == "unknown"
          and len(l_bad) == 3 and len(l_stale) == 3 and len(kicks) >= 2,
          "verifier-oldest-uncovered-age-is-read-and-acted-on: ok=%r hi=%r bad=%r stale=%r kicks=%d lines=%r"
          % (v_ok, v_hi, v_bad, v_stale, len(kicks), l_stale))


def t_each_reading_has_explicit_outcome_and_unreachable_reads_unknown(tmp):
    """Every reading in reading.json carries explicit status, act, and outcome; an unreachable remote host and an
    unreadable local gate each read UNKNOWN, never free."""
    gate = os.path.join(tmp, "rm", ".treecheck-slots")
    vdir = os.path.join(tmp, "rm", "door-reads-refresh")
    os.makedirs(gate)
    os.makedirs(vdir)
    open(os.path.join(gate, "slot.0"), "w").write("999991 tree checks ./publish [drops]\n")
    open(os.path.join(vdir, "reading.json"), "w").write(json.dumps({"at": W.iso(T0), "oldest_uncovered_s": 0}))
    t, _ = ticker(tmp, T0, relay=True, ssh=lambda target, cmd: (None, "connection refused"))
    t.tick()
    r = json.load(open(os.path.join(t.home, "reading.json")))
    readings = r.get("readings", {})
    required = ("oldest_wait", "holder_progress", "dead_holder", "verifier")
    all_explicit = all(
        isinstance(readings.get(k), dict)
        and all(readings[k].get(f) for f in ("status", "act", "outcome"))
        for k in required
    )
    rem = readings.get("remote", {}).get("SteveDesktop", {})
    check(all_explicit and readings["dead_holder"]["status"] == "acted"
          and rem.get("status") == "UNKNOWN" and rem.get("act") == "marked-unknown"
          and r.get("relayed", {}).get("SteveDesktop") == "unknown"
          and rem.get("status") != "free",
          "each-reading-has-explicit-outcome-and-unreachable-reads-unknown: readings=%r relayed=%r"
          % (readings, r.get("relayed")))


def t_fenced_tree_reclaim_never_yields_two_writers(tmp):
    """Fencing: a worker that dies and restarts while the watchdog reclaims its tree never yields two writers of one
    tree; a stale pre-reclaim lease is rejected with FenceViolation; an already-restarted worker holding the tree lock
    causes reclaim_tree (and dead-holder tick reclamation) to skip cleanly without touching the tree."""
    kept_root = os.path.join(tmp, "rm", "treecheck-kept")
    tree = os.path.join(kept_root, "rm-treecheck-kept-0")
    os.makedirs(os.path.join(tree, ".git"))
    lock_path = tree + ".lock"

    # Case 1: Worker 1 acquires lease, crashes (closes fd), watchdog reclaims while Worker 2 attempts concurrent lease.
    l1 = W.acquire_tree_lease(tree, "worker-1")
    check(l1 is not None and l1.epoch == 1, "fenced-tree-reclaim: worker-1 initial lease %r" % (l1,))
    W.write_fenced(l1, "marker.txt", "worker-1")
    ino_before = os.stat(lock_path).st_ino
    open(os.path.join(tree, ".git", "index.lock"), "w").write("stale")
    # Simulate worker-1 crash: kernel releases flock when process dies, leaving stale lease object l1 (epoch 1).
    os.close(l1.fd)
    l1.fd = None

    concurrent_attempt = []

    def try_restart_during_reclaim(_tree, _epoch):
        # Restarting worker attempts to acquire the tree while the watchdog is inside its fenced reclaim.
        concurrent_attempt.append(W.acquire_tree_lease(tree, "worker-2-race"))

    outcome1, ep_reclaim, why1 = W.reclaim_tree(tree, on_locked=try_restart_during_reclaim)
    ino_after = os.stat(lock_path).st_ino
    stale_blocked = False
    try:
        W.write_fenced(l1, "marker.txt", "stale-worker-1")
    except W.FenceViolation:
        stale_blocked = True
    # Also verify epoch-only fence check when a stale lease still holds a non-None fd handle (split-brain epoch check)
    stale_epoch_lease = W.TreeLease(tree, lock_path, tree + ".fence", 0, l1.epoch, "worker-1-stale-epoch")
    stale_epoch_blocked = False
    try:
        W.write_fenced(stale_epoch_lease, "marker.txt", "stale-epoch")
    except W.FenceViolation:
        stale_epoch_blocked = True

    l2 = W.acquire_tree_lease(tree, "worker-2")
    W.write_fenced(l2, "marker.txt", "worker-2")
    marker_after_l2 = open(os.path.join(tree, "marker.txt")).read()

    # Case 2: Worker 2 is alive holding the tree lock AND has an active .git/index.lock.
    # Watchdog runs a tick for a dead slot.0 holder: must clear slot.0 but SKIP reclaiming tree (no concurrent writer!).
    open(os.path.join(tree, ".git", "index.lock"), "w").write("live-worker-2")
    gate = os.path.join(tmp, "rm", ".treecheck-slots")
    os.makedirs(gate)
    open(os.path.join(gate, "slot.0"), "w").write("43001 tree checks ./publish [drops]\n")
    t_held, _ = ticker(tmp, T0, kept_root=kept_root)
    t_held.tick()
    r_held = json.load(open(os.path.join(t_held.home, "reading.json")))
    live_lock_untouched = os.path.exists(os.path.join(tree, ".git", "index.lock"))
    l2.release()

    # Case 3: Now Worker 2 is gone (lock free) and another dead holder leaves slot.0 + stale .git/index.lock.
    open(os.path.join(gate, "slot.0"), "w").write("43002 tree checks ./publish [drops]\n")
    t_free, _ = ticker(tmp, T0 + 60, kept_root=kept_root)
    t_free.tick()
    r_free = json.load(open(os.path.join(t_free.home, "reading.json")))
    stale_lock_cleaned = not os.path.exists(os.path.join(tree, ".git", "index.lock"))

    check(concurrent_attempt == [None]
          and outcome1 == "reclaimed" and ep_reclaim == 2 and ino_before == ino_after
          and stale_blocked and stale_epoch_blocked and l2 is not None and l2.epoch == 3 and marker_after_l2 == "worker-2"
          and live_lock_untouched and "skipped-held" in r_held.get("readings", {}).get("dead_holder", {}).get("outcome", "")
          and stale_lock_cleaned and "reclaimed" in r_free.get("readings", {}).get("dead_holder", {}).get("outcome", ""),
          "fenced-tree-reclaim-never-yields-two-writers: race=%r out1=%r ep=%r stale=%r live_untouched=%r "
          "r_held=%r cleaned=%r r_free=%r" % (concurrent_attempt, outcome1, ep_reclaim, stale_blocked,
                                              live_lock_untouched, r_held.get("readings", {}).get("dead_holder"),
                                              stale_lock_cleaned, r_free.get("readings", {}).get("dead_holder")))


def main():
    for t in (t_a_dead_holders_record_is_cleared_and_said, t_a_held_slot_whose_holder_is_dead_is_said,
              t_a_dead_waiters_ticket_is_removed_and_said, t_a_waiter_stuck_beside_a_free_slot_is_said_once,
              t_a_publish_whose_work_is_on_main_is_ended_after_two_looks, t_a_gate_that_cannot_be_read_reads_unknown,
              t_the_relay_carries_each_host_line_once, t_on_main_uses_the_fetched_merge_base,
              t_a_stale_relay_reading_is_unknown, t_the_service_runs_a_watchdog_tick,
              t_oldest_waiting_ticket_age_is_read_and_acted_on,
              t_slot_holder_without_progress_for_two_minutes_raises,
              t_holders_share_one_timing_observation_per_tick,
              t_verifier_oldest_uncovered_age_is_read_and_acted_on,
              t_each_reading_has_explicit_outcome_and_unreachable_reads_unknown,
              t_fenced_tree_reclaim_never_yields_two_writers):
        tmp = tempfile.mkdtemp(prefix=t.__name__[2:20] + "-", dir=BASE)
        try:
            t(tmp)
        except Exception as e:  # noqa: BLE001 - a crash of one test is a red of that promise, named
            check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
    print("%s: %d red" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


PLANTS = [
    ("unmarked-record-said", "a-dead-holders-record-is-cleared-and-said",
     "            if state == \"free\" and rec and act and not rec.endswith(DROPS_MARK):",
     "            if False:"),
    ("record-not-cleared", "a-dead-holders-record-is-cleared-and-said",
     "                os.ftruncate(fd, 0)               # under", "                pass  # os.ftruncate(fd, 0)  # under"),
    ("inherited-lock-unsaid", "a-held-slot-whose-holder-is-dead-is-said",
     '            elif state == "held" and pid and not s["alive"]:', '            elif False:'),
    ("dead-ticket-kept", "a-dead-waiters-ticket-is-removed-and-said",
     "                    if act:\n                        os.unlink(p)", "                    if False:\n                        os.unlink(p)"),
    ("stuck-said-every-tick", "a-waiter-stuck-beside-a-free-slot-is-said-once",
     "                if not self.confirmed(key):\n                    continue\n                cause",
     "                self.confirmed(key)\n                cause"),
    ("killed-at-first-look", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "        return first is not None and self.now - first >= CONFIRM_S", "        return True"),
    ("one-second-confirms-publish", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "self.now - first >= CONFIRM_S", "self.now - first >= 1"),
    ("one-second-confirms-stuck", "a-waiter-stuck-beside-a-free-slot-is-said-once",
     "self.now - first >= CONFIRM_S", "self.now - first >= 1"),
    ("landed-holder-ignored", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     'if s["state"] == "held" and s["pid"] and s["alive"]]', "if False]"),
    ("termination-role-missing", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "(pid, role, clone, (sha", '(pid, "?", clone, (sha'),
    ("termination-clone-missing", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "(pid, role, clone, (sha", '(pid, role, "?", (sha'),
    ("termination-commit-missing", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     '(sha or "?")[:12]', '"?"'),
    ("termination-act-missing", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "[:12], why, did)", '[:12], why, "?")'),
    ("failed-fetch-uses-stale-main", "a-gate-that-cannot-be-read-reads-unknown",
     "            if main_ok:\n                for role, pid in procs:",
     "            if main_ok is not None:\n                for role, pid in procs:"),
    ("stale-relay-reads-healthy", "a-stale-relay-reading-is-unknown",
     "reading_unknown = age is None or age > 10 * 60", "reading_unknown = age is None"),
    ("cherry-decides", "a-publish-whose-work-is-on-main-is-ended-after-two-looks",
     "    v, sha, why = landed_content.on_main(clone, \"HEAD\", \"origin/main\", main_repo=main_repo)",
     "    r = subprocess.run(['git', 'cherry', 'origin/main', 'HEAD'], cwd=clone, capture_output=True, text=True)\n"
     "    v, sha, why = (not any(l.startswith('+') for l in r.stdout.splitlines())), 'x' * 12, 'cherry'"),
    ("unknown-reads-free", "a-gate-that-cannot-be-read-reads-unknown",
     '                reading["gates"][gate] = "unknown"\n', '                reading["gates"][gate] = "absent"\n                continue\n'),
    ("relay-repeats", "the-relay-carries-each-host-line-once",
     "            if stamp <= last:\n                continue\n", ""),
    ("wait-age-never-raises", "oldest-waiting-ticket-age-is-read-and-acted-on",
     "            elif ow_s is not None and ow_s >= STUCK_S and not free and oldest_w is not None:",
     "            elif False:"),
    ("no-progress-never-raises", "slot-holder-without-progress-for-two-minutes-raises",
     "                if idle_s >= NO_PROGRESS_S:", "                if False:"),
    ("progress-not-reset-on-timing", "slot-holder-without-progress-for-two-minutes-raises",
     "    if ct[0] > pt[0] or ct[1] > pt[1]:\n        return True",
     "    if False:\n        return True"),
    ("verifier-over-threshold-ignored", "verifier-oldest-uncovered-age-is-read-and-acted-on",
     "    if unc_i > VERIFIER_MAX_UNCOVERED_S:", "    if False:"),
    ("verifier-stale-reads-ok", "verifier-oldest-uncovered-age-is-read-and-acted-on",
     "    if age_s > VERIFIER_MAX_AGE_S:", "    if False:"),
    ("reclaim-ignores-held-lock", "fenced-tree-reclaim-never-yields-two-writers",
     "    if fd is None:\n        return \"skipped-held\", None",
     "    if False:\n        return \"skipped-held\", None"),
    ("stale-fence-write-allowed", "fenced-tree-reclaim-never-yields-two-writers",
     "        return cur == self.epoch",
     "        return True"),
]


# budget: danger=a plant that hangs a case holds the harness with no end; evidence=the cherry-decides plant once aimed a
# budget: real SIGTERM and hung its copy (2026-12-03); longest=2s (one measured run: the whole selftest, 1.6 s)
MUTANT_S = 300


def mutants():
    src = open(os.path.join(HERE, "publish_watchdog.py")).read()
    tmp = tempfile.mkdtemp(prefix="pwmut-", dir=BASE)

    def run_copy(text, label):
        p = os.path.join(tmp, label, "publish_watchdog.py")
        os.makedirs(os.path.dirname(p))
        open(p, "w").write(text)
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__)],
                               env=dict(os.environ, PUBLISH_WATCHDOG_UNDER_TEST=p), capture_output=True, text=True,
                               timeout=MUTANT_S)
        except subprocess.TimeoutExpired as e:      # a plant that hangs a case names no red: a MISS, said
            o = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return None, o + "\n(the copy %s ran past %d s and was ended)" % (label, MUTANT_S)
        return r.returncode, r.stdout + r.stderr
    rc, o = run_copy(src, "control")
    if rc != 0:
        print("HARNESS BROKEN: the unmutated copy is red:\n" + o)
        return 2
    print("ok   control: the unmutated copy is green")
    missed = []
    for name, promise, old, new in PLANTS:
        if old not in src:
            print("HARNESS BROKEN: plant %s no longer applies" % name)
            return 2
        rc, o = run_copy(src.replace(old, new, 1), name)
        red = [ln for ln in o.splitlines() if ln.startswith("FAIL ") and promise in ln]
        print(("ok   " if red else "MISS ") + "plant %s: %s" % (name, red[0] if red else "no red on " + promise))
        if not red:
            missed.append(name)
    print("%s: %d of %d plants caught" % ("GREEN" if not missed else "RED", len(PLANTS) - len(missed), len(PLANTS)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(mutants() if "--mutants" in sys.argv else main())
