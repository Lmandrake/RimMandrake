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
        for offset in (0, 1, 50, 110):
            t, log = ticker(tmp, T0 + offset, main_repo=os.path.join(tmp, "no-repo"), fetch=lambda r: (True, None))
            t.tick()
            said.append(len(log_lines(log)))
        lines = log_lines(log)
        check(said == [0, 0, 1, 1] and "slot.1" in lines[0] and "n=1" in lines[0] and "older count" in lines[0],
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
        for offset in (0, 1, 50, 51, 60, 110):
            fetch = (lambda repo: (False, "fetch failed")) if offset in (50, 51) else None
            t, log = ticker(tmp, T0 + offset, main_repo=mainc,
                            killer=lambda pid, sig: kills.append((pid, sig)), fetch=fetch)
            t.tick()
            got.append(list(kills))
        lines = log_lines(log)
        expected = sorted([(landed.pid, signal.SIGTERM), (holder.pid, signal.SIGTERM)])
        promise = "a-publish-whose-work-is-on-main-is-ended-after-two-looks"
        check(got[:5] == [[], [], [], [], []] and sorted(got[5]) == expected,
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


def main():
    for t in (t_a_dead_holders_record_is_cleared_and_said, t_a_held_slot_whose_holder_is_dead_is_said,
              t_a_dead_waiters_ticket_is_removed_and_said, t_a_waiter_stuck_beside_a_free_slot_is_said_once,
              t_a_publish_whose_work_is_on_main_is_ended_after_two_looks, t_a_gate_that_cannot_be_read_reads_unknown,
              t_the_relay_carries_each_host_line_once, t_on_main_uses_the_fetched_merge_base,
              t_a_stale_relay_reading_is_unknown, t_the_service_runs_a_watchdog_tick):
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
     "            if not main_ok:\n                continue", "            if main_ok is None:\n                continue"),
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
