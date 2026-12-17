#!/usr/bin/env python3
"""Selftest of the per-machine tree-check line (treecheck_slots.py, publish.py door_checks).
Page: design/specs/2026-11-24-treecheck-slots/boundary.md. One test per promise, named as the promise.

    python3 selftest_treecheck_slots.py              the promises (exit 0 all green, 1 a red)
    python3 selftest_treecheck_slots.py --mutants    plant each fault in a copy of treecheck_slots.py and require a red
                                                     (exit 0 every plant caught, 1 a plant got past, 2 the harness broke)
TREECHECK_SLOTS_UNDER_TEST=<file> runs the promises against that copy of the module (the --mutants harness sets it).
"""
import contextlib
import importlib.util
import io
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
# Use each fixture's machine root to find its settings file.
os.environ.pop("RM_MACHINE_SETTINGS_FILE", None)
UNDER = os.environ.get("TREECHECK_SLOTS_UNDER_TEST") or os.path.join(HERE, "treecheck_slots.py")


def load_slots():
    spec = importlib.util.spec_from_file_location("treecheck_slots", UNDER)
    m = importlib.util.module_from_spec(spec)
    sys.modules["treecheck_slots"] = m
    spec.loader.exec_module(m)
    return m


TS = load_slots()
assert os.path.realpath(TS.__file__) == os.path.realpath(UNDER), "imported %s, not %s" % (TS.__file__, UNDER)
CACHE_DIR = os.path.expanduser("~/.cache")
os.makedirs(CACHE_DIR, exist_ok=True)
BASE = tempfile.mkdtemp(prefix="tcslots-", dir=CACHE_DIR)
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ["PUBLISH_RM_ROOT"] = BASE
os.environ.pop(TS.HELD_ENV, None)
CHECK_HELD = "RM_PUBLISH_CHECK_SLOT_HELD"   # set in a door check's env: this selftest may itself run as one
os.environ.pop(CHECK_HELD, None)
# a machine's own settings (detached_helper.MACHINE_ENV, carried into every run since f7983efec6) are no input of these
# cases: each case that needs one sets it. On SteveDesktop the inherited PUBLISH_TEXT_IN_SLOT=1 made the cases of a
# text publish past held slots red there, and only there (2026-11-30, RIMMANDRAKE_FILE_TICKET_WITH_ITS_BLOCK_LANE_TOOK_THREE_EARLY)
for _k in ("PUBLISH_TEXT_IN_SLOT", "RM_TREECHECK_SLOTS", "RM_PUBLISH_CHECK_SLOTS",
           "RM_PUBLISH_SKIP_PIPELINE_CHECKS", "RM_PUBLISH_SKIP_TREE_CHECKS", "PUBLISH_KEPT_ROOT", "RM_TREECHECK_KEPT_ROOT"):
    os.environ.pop(_k, None)
# these cases stand one pipeline test for a wide publish: since the small lane (SMALL_LANE_MAX, page
# design/specs/2026-12-01-publish-door-delta/boundary.md) one test alone passes the slots, so the line sits at 1 here
os.environ["PUBLISH_SMALL_LANE_MAX"] = "1"
os.environ.pop("PUBLISH_TEXT_TREES", None)
# the machine's real load is not the load under test: the door subprocesses here run with the load gate off, and the
# check runners (RUNNER) read the fake load that TCSLOTS_FAKE_LOAD names (default: under the line)
os.environ["RM_PUBLISH_LOAD_GATE"] = "0"
# these slot tests run N copies of identical probe.py checks to measure slot concurrency, not the result cache's
# per-key execution lease (door_result_cache.py, landed 2026-12-09)
os.environ["RM_DOOR_CACHE_MODE"] = "off"
import publish as P  # noqa: E402  (after treecheck_slots is in sys.modules: publish uses the module under test)
import time_budget  # noqa: E402
P.RM_ROOT = BASE
__import__("atexit").register(shutil.rmtree, BASE, True)
FAILS = []

# one waiter or holder in its own process: take a slot, log in/out with times, hold it for HOLD seconds
DRIVER = r'''
import importlib.util, os, sys, time
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
root, n, name, hold, log = sys.argv[2], int(sys.argv[3]), sys.argv[4], float(sys.argv[5]), sys.argv[6]
def w(s):
    with open(log, "a") as f:
        f.write("%s %s %.6f\n" % (s, name, time.time()))
w("asked")
with m.Gate(root, n=n, say_s=0.5, poll_s=0.05) as g:
    g.take("tree checks")
    w("in"); time.sleep(hold); w("out")
'''


def check(ok, what):
    print(("ok   " if ok else "FAIL ") + what, flush=True)
    if not ok:
        FAILS.append(what)


def drive(root, n, name, hold, log, out=subprocess.PIPE, **kw):
    return subprocess.Popen([sys.executable, "-c", DRIVER, UNDER, root, str(n), name, str(hold), log],
                            stdout=out, stderr=subprocess.STDOUT, text=True, **kw)


def events(log):
    out = []
    if os.path.isfile(log):
        for ln in open(log):
            k, name, t = ln.split()
            out.append((float(t), k, name))
    # an end and the next start in one clock tick: the end sorts first (the next start came after the drop)
    return sorted(out, key=lambda e: (e[0], e[1] not in ("out", "end")))


def max_overlap(evs):
    cur = top = 0
    for _t, k, _n in evs:
        if k in ("in", "start"):
            cur += 1
            top = max(top, cur)
        elif k in ("out", "end"):
            cur -= 1
    return top


def g(*a, cwd):
    subprocess.run(["git", *a], cwd=cwd, check=True, capture_output=True)


PROBE = r'''
import os, sys, time
log = os.environ["TCSLOTS_PROBE_LOG"]
def w(k):
    with open(log, "a") as f:
        f.write("%s %s %.6f\n" % (k, "%d:%s" % (os.getpid(), os.environ.get("RM_TREECHECK_SLOT_HELD", "-")), time.time()))
w("start"); time.sleep(float(sys.argv[1]) if len(sys.argv) > 1 else 1.5); w("end")
print("probe green")
'''


def door_repo(tmp, pipeline=False):
    """A git work tree whose door runs one probe check (and, with pipeline=True, one pipeline test, also the probe)."""
    repo = os.path.join(tmp, "repo")
    os.makedirs(os.path.join(repo, os.path.dirname(P.TREE_CHECKS)))
    open(os.path.join(repo, "probe.py"), "w").write(PROBE)
    json.dump({"timeout_s": 120, "skip_when_only": ["ledger/*.jsonl"], "checks": [{"test": "probe.py", "fix": "f"}]},
              open(os.path.join(repo, P.TREE_CHECKS), "w"))
    if pipeline:
        import shared_lists
        shared_lists.write_pipeline_tests(repo, {"timeout_s": 120, "pipeline_files": ["pipe/*.py"],
                                                 "tests": [{"test": "probe.py", "inputs": ["pipe/*.py"]}]})
    os.makedirs(os.path.join(repo, "pipe"))
    open(os.path.join(repo, "pipe", "a.py"), "w").write("x = 1\n")
    g("init", "-q", "-b", "main", repo, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=repo)
    g("add", "-A", cwd=repo)
    g("commit", "-q", "-m", "base", cwd=repo)
    return repo


# ---- the promises ----------------------------------------------------------------------------------------------

DOOR = r'''
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
sys.modules["treecheck_slots"] = m; spec.loader.exec_module(m)
sys.path.insert(0, sys.argv[2])
import publish as P
try:
    (getattr(P, "door_checks", None) or (lambda t, c: (P.tree_checks(t, c), P.pipeline_checks(t, c))))(sys.argv[3], ["pipe/a.py"])
    print("DOOR GREEN")
except P.Refuse as e:
    print("DOOR RED %s" % e)
'''


def t_at_most_the_limit_run_at_once(tmp):
    """Four publishes reach the door at once with the limit at 2: at most 2 probes overlap, and all four go green."""
    repo = door_repo(tmp, pipeline=True)
    cfg = json.load(open(os.path.join(repo, P.TREE_CHECKS)))
    cfg["checks"] = []
    json.dump(cfg, open(os.path.join(repo, P.TREE_CHECKS), "w"))
    g("commit", "-qam", "only pipeline probes", cwd=repo)
    log = os.path.join(tmp, "probe.log")
    env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=BASE, RM_TREECHECK_SLOTS="2")
    env.pop(TS.HELD_ENV, None)
    ps = [subprocess.Popen([sys.executable, "-c", DOOR, UNDER, HERE, repo], env=env, stdout=subprocess.PIPE,
                           stderr=subprocess.STDOUT, text=True) for _ in range(4)]
    outs = [p.communicate(timeout=time_budget.CALL_S)[0] for p in ps]
    evs = events(log)
    starts = sum(1 for e in evs if e[1] == "start")
    check(starts == 4, "at-most-the-limit-run-at-once: the probe ran once per publish (%d of 4)" % starts)
    # a publish that ends with no DOOR line says how it ended: its exit code (a negative one is the signal that killed it)
    # and its last lines (RIMMANDRAKE_FIX_NIGHTLY_DOOR_C00D1C47F2165: the nightly read one publish that stopped after
    # "tree checks: no check reads a changed path", and the case kept neither)
    check(sum("DOOR GREEN" in o for o in outs) == 4, "at-most-the-limit-run-at-once: all four publishes went green (%s)"
          % [o.strip().splitlines()[-1:] if "DOOR GREEN" in o else
             {"rc": p.returncode, "last": o.strip().splitlines()[-6:]} for p, o in zip(ps, outs)])
    top = max_overlap(evs)
    check(top <= 2 and starts == 4, "at-most-the-limit-run-at-once: at most 2 probes ran at once (%d)" % top)


def t_waiters_go_first_come_first_served(tmp):
    root, log = os.path.join(tmp, "gate"), os.path.join(tmp, "fifo.log")
    holder = drive(root, 1, "H", 1.5, log)
    time.sleep(0.5)
    ws = []
    for name in ("W1", "W2", "W3", "W4"):
        ws.append(drive(root, 1, name, 0.2, log))
        time.sleep(0.25)
    for p in [holder] + ws:
        p.communicate(timeout=time_budget.CALL_S)
    order = [n for _t, k, n in events(log) if k == "in"]
    check(order == ["H", "W1", "W2", "W3", "W4"], "waiters-go-first-come-first-served: order %s" % order)
    check(max_overlap(events(log)) == 1, "waiters-go-first-come-first-served: one at a time with the limit at 1")


# an old waiter's ticket: an empty file under the line, flocked by a process whose environment holds its slot count (the
# layout of every ticket before reach_of; such a waiter tries slot.0 .. slot.<n-1> only)
OLD_TICKET = r"""
import fcntl, os, sys, time
qdir, hold = sys.argv[1], float(sys.argv[2])
os.makedirs(qdir, exist_ok=True)
p = os.path.join(qdir, "%020d-%d-%d" % (time.time_ns(), os.getpid(), 1))
fd = os.open(p, os.O_CREAT | os.O_RDWR, 0o644)
fcntl.flock(fd, fcntl.LOCK_EX)
print("queued", flush=True)
time.sleep(hold)
"""


def t_a_wider_waiter_takes_a_slot_no_earlier_waiter_can_take(tmp):
    """The slot count went from 1 to 2 while publishes started under 1 still wait (their environment says 1): a publish
    started under 2 takes slot.1 at once, which none of them can take, and slot.0 stays theirs in their order. A waiter
    ahead whose environment says 2 keeps its turn: the wider waiter waits behind it."""
    for old_n, want_early in (("1", True), ("2", False)):
        root, log = os.path.join(tmp, "gate-" + old_n), os.path.join(tmp, "wide-%s.log" % old_n)
        holder = drive(root, 1, "H", 3.0, log)
        old = None
        try:
            # budget: danger=a holder that never starts leaves setup waiting forever; evidence=the holder of
            # budget: a-dead-holder-frees-its-slot took its slot in 4.5 s at most (2026-12-02); longest=4.5s
            deadline = time.monotonic() + 50
            while not any(k == "in" for _t, k, _n in events(log)):
                if time.monotonic() >= deadline:
                    raise AssertionError("the holder took no slot")
                time.sleep(0.05)
            old = subprocess.Popen([sys.executable, "-c", OLD_TICKET, os.path.join(root, "queue"), "6.0"],
                                   env=dict(os.environ, RM_TREECHECK_SLOTS=old_n), stdout=subprocess.PIPE, text=True)
            old.stdout.readline()
            w = drive(root, 2, "W", 0.1, log)
            w.communicate(timeout=time_budget.CALL_S)
            holder.communicate(timeout=time_budget.CALL_S)
        finally:
            for proc in (holder, old):
                if proc is not None and proc.poll() is None:
                    proc.kill()
                    proc.communicate()
        evs = events(log)
        w_in = [t for t, k, n in evs if k == "in" and n == "W"]
        h_out = [t for t, k, n in evs if k == "out" and n == "H"]
        early = bool(w_in and h_out and w_in[0] < h_out[0])
        check(early == want_early,
              "a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take: a 2-slot waiter behind a waiter whose environment "
              "says %s took a slot %s the holder of slot.0 left (want %s)"
              % (old_n, "before" if early else "after", "before" if want_early else "after"))


def t_a_dead_holder_frees_its_slot(tmp):
    root, log = os.path.join(tmp, "gate"), os.path.join(tmp, "dead.log")
    holder = drive(root, 1, "H", 60, log)
    dead_waiter = w = None
    try:
        # budget: danger=an unstarted fixture process could leave setup waiting forever;
        # budget: evidence=delayed waiter startup plant; longest=4.5s (held startup, 2026-12-02)
        deadline = time.monotonic() + 50

        def wait_until(ready, what):
            while not ready():
                if time.monotonic() >= deadline:
                    raise AssertionError("fixture did not " + what)
                time.sleep(0.05)

        wait_until(lambda: any(k == "in" for _t, k, _n in events(log)), "acquire the holder's slot")
        queue = Path(root, "queue")
        dead_waiter = drive(root, 1, "D", 0.2, log)
        wait_until(lambda: any(queue.glob(f"[0-9]*-{dead_waiter.pid}-*")), "queue the waiter that will be killed")
        w = drive(root, 1, "W", 0.2, log)
        wait_until(lambda: any(queue.glob(f"[0-9]*-{w.pid}-*")), "queue the surviving waiter")
        dead_waiter.send_signal(signal.SIGKILL)
        dead_waiter.communicate()
        killed_at = time.time()
        holder.send_signal(signal.SIGKILL)
        holder.communicate()
        try:
            # budget: danger=a waiter that never gets the slot (the dead-holder-never-freed plant) holds the test with no end;
            # budget: evidence=the plant; longest=0.01s (the waiter took the slot 0.01 s after the kill, 2026-11-24), 1000x
            w.communicate(timeout=10)
            done = True
        except subprocess.TimeoutExpired:
            w.kill()
            w.communicate()
            done = False
    finally:
        for proc in (holder, dead_waiter, w):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate()
    ins = [(t, n) for t, k, n in events(log) if k == "in" and n == "W"]
    check(done and ins and ins[0][0] - killed_at < 3.0,
          "a-dead-holder-frees-its-slot: the waiter behind a killed holder and a killed waiter took the slot (%s)"
          % ("%.2f s after the kill" % (ins[0][0] - killed_at) if ins else "never"))
    left = [n for n in os.listdir(os.path.join(root, "queue"))] if os.path.isdir(os.path.join(root, "queue")) else []
    check(left == [], "a-dead-holder-frees-its-slot: the dead waiter's ticket left the line (%s)" % left)


def t_a_waiter_shows_progress(tmp):
    root, log = os.path.join(tmp, "gate"), os.path.join(tmp, "say.log")
    holder = drive(root, 1, "H", 2.0, log)
    time.sleep(0.4)
    w = drive(root, 1, "W", 0.1, log)
    holder.communicate(timeout=time_budget.CALL_S)
    out = w.communicate(timeout=time_budget.CALL_S)[0]
    lines = [ln for ln in out.splitlines() if "waiting" in ln and "for a tree-check slot" in ln]
    check(len(lines) >= 2 and "0 ahead, 1 running (pid %d)" % holder.pid in lines[0],
          "a-waiter-shows-progress: %d waiting lines, the first %r" % (len(lines), lines[:1]))


def t_one_publish_holds_one_slot_across_both_checks(tmp):
    repo = door_repo(tmp, pipeline=True)
    log = os.path.join(tmp, "both.log")
    os.environ["TCSLOTS_PROBE_LOG"] = log
    takes = []
    real = TS.Gate.take

    def counted(self, what="tree checks"):
        had = self.fd
        real(self, what)
        if had is None and self.fd is not None and getattr(self, "noun", "tree-check slot") == "tree-check slot":
            takes.append(what)          # a tree-check slot; each check's own check slot is not counted here
    TS.Gate.take = counted
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            err = None
            try:
                P.door_checks(repo, ["pipe/a.py"]) if hasattr(P, "door_checks") else (
                    P.tree_checks(repo, ["pipe/a.py"]), P.pipeline_checks(repo, ["pipe/a.py"]))
            except P.Refuse as e:
                err = str(e)
    finally:
        TS.Gate.take = real
        os.environ.pop("TCSLOTS_PROBE_LOG", None)
    held = [n.split(":")[1] for _t, k, n in events(log) if k == "start"]
    check(err is None and len(held) == 2, "one-publish-holds-one-slot-across-both-checks: both checks ran (%s, %s)"
          % (held, err))
    check(len(takes) == 1 and held and len(set(held)) == 1 and held[0] == str(os.getpid()),
          "one-publish-holds-one-slot-across-both-checks: one slot taken (%s), held by this publish in both (%s)"
          % (takes, held))
    check(not os.environ.get(TS.HELD_ENV), "one-publish-holds-one-slot-across-both-checks: the slot is dropped after")


def t_a_check_under_a_held_slot_never_waits_again(tmp):
    """Read from the slot events, never from elapsed time: a child's interpreter start under load took 4.16 s on a
    correct gate while a child that waited read 2.63 s (RIMMANDRAKE_REPAIR_TREECHECK_SLOT_TIMING_FALSE_RED_UNDER_LOAD).
    A gate that queues says "waiting" on its first try, so a child that never said it and entered while the holder
    still held never waited."""
    root, log, out = (os.path.join(tmp, n) for n in ("gate", "nest.log", "child.out"))
    holder = drive(root, 1, "H", float(time_budget.CALL_S), log)   # held until the child decides; ended below
    child = None
    try:
        end = time.monotonic() + time_budget.CALL_S                # a hang guard only: each wait ends on an event
        while not any(k == "in" and n == "H" for _t, k, n in events(log)) and holder.poll() is None \
                and time.monotonic() < end:
            time.sleep(0.05)
        check(any(k == "in" and n == "H" for _t, k, n in events(log)),
              "a-check-under-a-held-slot-never-waits-again: sanity: the holder took the slot (%r)" % events(log))
        env = dict(os.environ, **{TS.HELD_ENV: str(holder.pid)})
        with open(out, "w") as f:
            child = drive(root, 1, "C", 0.0, log, out=f, env=env)
        while child.poll() is None and "waiting" not in open(out).read() and time.monotonic() < end:
            time.sleep(0.05)
        holding = holder.poll() is None
    finally:
        for p in (child, holder):
            if p is not None and p.poll() is None:
                p.kill()
            if p is not None:
                p.communicate(timeout=time_budget.CALL_S)
    said = open(out).read()
    evs = events(log)
    c_in = [t for t, k, n in evs if k == "in" and n == "C"]
    h_out = [t for t, k, n in evs if k == "out" and n == "H"]
    check(holding, "a-check-under-a-held-slot-never-waits-again: sanity: the holder held until the child ended")
    check("waiting" not in said and c_in and (not h_out or c_in[0] < h_out[0]),
          "a-check-under-a-held-slot-never-waits-again: a child of a holder entered while the slot was held, and never "
          "waited (entered: %s; said: %r)" % (bool(c_in), said.strip()[:200]))


def t_a_publish_with_no_door_checks_takes_no_slot(tmp):
    repo = door_repo(tmp, pipeline=True)
    takes = []
    real = TS.Gate.take
    TS.Gate.take = lambda self, what="tree checks": takes.append(what)
    try:
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            P.door_checks(repo, ["ledger/BENCH.jsonl"]) if hasattr(P, "door_checks") else None
    finally:
        TS.Gate.take = real
    check(hasattr(P, "door_checks") and takes == [],
          "a-publish-with-no-door-checks-takes-no-slot: a ledger-only change asked for %s" % takes)


def landing_clone(tmp):
    """-> a work clone of a bare origin whose door runs one probe check under the repo's real skip_when_only list, and
    whose origin holds one live item's prose (items/X.md), as a seat clone does."""
    bare, seed, work = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work"))
    g("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
    g("clone", "-q", bare, seed, cwd=tmp)
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    os.makedirs(os.path.join(seed, os.path.dirname(P.TREE_CHECKS)))
    json.dump({"timeout_s": 120, "skip_when_only": real["skip_when_only"], "checks": [{"test": "probe.py", "fix": "f"}]},
              open(os.path.join(seed, P.TREE_CHECKS), "w"))
    open(os.path.join(seed, "probe.py"), "w").write("print('probe green')\n")
    for d in (P.LEDGER_SHARDS, P.ITEMS_DIR + "closed/"):
        os.makedirs(os.path.join(seed, d))
    open(os.path.join(seed, P.LEDGER_SHARDS, "BENCH.jsonl"), "w").write('{"n": 1}\n')
    open(os.path.join(seed, P.ITEMS_DIR, "X.md"), "w").write("# X\n")
    open(os.path.join(seed, P.ITEMS_DIR, "closed", ".keep"), "w").close()
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=seed)
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "base", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("clone", "-q", bare, work, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=work)
    return work


def t_a_close_publish_passes_held_slots(tmp):
    """Both slots held by planted holders: the publish of a `rimflow close` (a ledger line and the prose move to
    items/closed/, the shape that waited 30 min on 2026-11-26) and a ledger-only publish land while they still hold;
    a publish of new live item prose is still checked (it is text, so text_door runs its checks: a-text-publish-passes-
    held-slots; selftest_retired_era_gone judges item file names)."""
    work = landing_clone(tmp)
    # a gate of this test's own: a holder that a plant leaves behind never reaches the next test (2026-11-30: under
    # dead-holder-never-freed the close test's killed holders held BASE's slots, and the one-tree publish waited 30 min)
    root, log = os.path.join(tmp, P.TREECHECK_GATE), os.path.join(tmp, "held.log")
    holders = [drive(root, 2, "H%d" % i, 600, log) for i in (1, 2)]
    # PUBLISH_INLINE: these promises are about the door; a killed call here must end its publish (publish_job.py)
    env = dict(os.environ, PUBLISH_RM_ROOT=tmp, RM_TREECHECK_SLOTS="2", PUBLISH_INLINE="1")
    env.pop(TS.HELD_ENV, None)

    def pub(args, wait_s):
        """-> (output, seconds) of one real ./publish; a publish still running after wait_s is ended (the reading
        is 'still waiting')."""
        t0 = time.time()
        p = subprocess.Popen([sys.executable, os.path.join(HERE, "publish.py")] + args, cwd=work, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            # budget: danger=a publish that waits for the planted holders (the code before this promise) holds the test
            # budget: as long as they hold (600 s); evidence=that code; longest=0.3s (a close publish here, 2026-11-26), 200x
            return p.communicate(timeout=wait_s)[0], time.time() - t0
        except subprocess.TimeoutExpired:
            p.kill()
            return p.communicate()[0] + "\n(STILL WAITING after %d s)" % wait_s, time.time() - t0
    try:
        deadline = time.time() + 20
        while sum(1 for _t, k, _n in events(log) if k == "in") < 2 and time.time() < deadline:
            time.sleep(0.05)
        check(sum(1 for _t, k, _n in events(log) if k == "in") == 2, "a-close-publish-passes-held-slots: sanity: both "
              "planted holders hold a slot")
        shard = os.path.join(work, P.LEDGER_SHARDS, "BENCH.jsonl")
        open(shard, "a").write('{"n": 2, "verb": "close"}\n')
        os.rename(os.path.join(work, P.ITEMS_DIR, "X.md"), os.path.join(work, P.ITEMS_DIR, "closed", "X.md"))
        out, s = pub(["--ledger", "-m", "ledger: X close", shard], 60)
        check("PUBLISHED" in out and "waiting" not in out and "running them" not in out,
              "a-close-publish-passes-held-slots: a close's ledger line and prose move landed in %.1f s past two held "
              "slots, no check run (%r)" % (s, out.strip()[-300:]))
        open(shard, "a").write('{"n": 3, "verb": "note"}\n')
        out, s = pub(["-m", "ledger: X note", shard], 60)
        check("PUBLISHED" in out and "waiting" not in out,
              "a-close-publish-passes-held-slots: a ledger-only publish landed in %.1f s past two held slots (%r)"
              % (s, out.strip()[-300:]))
        open(os.path.join(work, P.ITEMS_DIR, "Y.md"), "w").write("# Y\n")
        out, s = pub(["-m", "item Y prose", os.path.join(work, P.ITEMS_DIR, "Y.md")], 30)
        check("tree checks: 1 green" in out and "PUBLISHED" in out,
              "a-close-publish-passes-held-slots: new live item prose is still checked (it is text: the text door runs "
              "its checks) (%r)" % out.strip()[-300:])
        check(sum(1 for _t, k, _n in events(log) if k == "out") == 0,
              "a-close-publish-passes-held-slots: the planted holders still held throughout")
    finally:
        for h in holders:
            h.kill()
            h.communicate()


TEXT_CHECK = r'''
import subprocess, sys
r = subprocess.run(["git", "grep", "-l", "FORBIDDEN", "--", "*.md"], capture_output=True, text=True)
if r.stdout.strip():
    print("FAIL a rule text says FORBIDDEN: " + r.stdout.strip()); sys.exit(1)
print("text check green")
'''


def t_a_text_publish_passes_held_slots(tmp):
    """Both slots held by planted holders. A publish of only rule or design text (Markdown outside src/, .claude/ and
    the git hooks) lands while they still hold: it runs the whole-tree checks that read text, in the machine's text
    tree, and the code-only check stays out. A red text check still refuses it. A publish selecting a pipeline test
    still waits for a slot (RIMMANDRAKE_BUILD_RULING_FAST_PATH_SENTENCE_TOOK_NINETY_MINUTES: his
    one-sentence ruling into standing_rulings.md waited over 50 min in the line on 2026-11-26)."""
    work = landing_clone(tmp)
    seed = os.path.join(tmp, "seed")
    kept = os.path.join(tmp, "kept")
    probe_log = os.path.join(tmp, "text-check-cwd")
    with open(os.path.join(seed, "probe.py"), "w") as f:
        f.write("import os\nfrom pathlib import Path\n"
                "Path(os.environ['TCSLOTS_TEXT_CHECK_CWD']).write_text(os.getcwd())\n")
    cfg = json.load(open(os.path.join(seed, P.TREE_CHECKS)))
    cfg["checks"] = [{"test": "probe.py", "fix": "f"}, {"test": "textcheck.py", "fix": "drop the word"},
                     {"test": "codeonly.py", "fix": "f", "inputs": ["src/*.py"]}]
    json.dump(cfg, open(os.path.join(seed, P.TREE_CHECKS), "w"))
    import shared_lists
    shared_lists.write_pipeline_tests(seed, {"pipeline_files": ["src/*.py"], "tests": [
        {"test": "probe.py", "inputs": ["src/*.py"]}
    ]})
    open(os.path.join(seed, "textcheck.py"), "w").write(TEXT_CHECK)
    open(os.path.join(seed, "codeonly.py"), "w").write("import sys\nprint('FAIL the code-only check ran')\nsys.exit(1)\n")
    for d in ("design", "src"):
        os.makedirs(os.path.join(seed, d), exist_ok=True)
    open(os.path.join(seed, "design", "rules.md"), "w").write("# Rules\n")
    open(os.path.join(seed, "src", "x.py"), "w").write("x = 1\n")
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "text and code checks", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("pull", "-q", "--ff-only", cwd=work)
    # a gate of this test's own: a holder that a plant leaves behind never reaches the next test (2026-11-30: under
    # dead-holder-never-freed the close test's killed holders held BASE's slots, and the one-tree publish waited 30 min)
    root, log = os.path.join(tmp, P.TREECHECK_GATE), os.path.join(tmp, "held.log")
    holders = [drive(root, 2, "H%d" % i, 600, log) for i in (1, 2)]
    # PUBLISH_INLINE: these promises are about the door; a killed call here must end its publish (publish_job.py)
    env = dict(os.environ, PUBLISH_RM_ROOT=tmp, RM_TREECHECK_SLOTS="2", PUBLISH_INLINE="1",
               PUBLISH_KEPT_ROOT=kept, TCSLOTS_TEXT_CHECK_CWD=probe_log)
    env.pop(TS.HELD_ENV, None)

    def pub(args, wait_s):
        t0 = time.time()
        p = subprocess.Popen([sys.executable, os.path.join(HERE, "publish.py")] + args, cwd=work, env=env,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            # budget: danger=a text publish that waits for the planted holders (the code before this promise) holds the
            # budget: test as long as they hold (600 s); evidence=that code; longest=0.9s (a text publish here, 2026-11-26), 33x
            return p.communicate(timeout=wait_s)[0], time.time() - t0
        except subprocess.TimeoutExpired:
            p.kill()
            return p.communicate()[0] + "\n(STILL WAITING after %d s)" % wait_s, time.time() - t0
    def queued(args, stays_s=3):
        """A publish that must wait: read its output until it says it waits, then see it stay in the line. A slow start
        is not a red (3 s to the line was too short in the niced verifier slice, 2026-12-04)."""
        path = os.path.join(tmp, "queued.out")

        def said():
            with open(path) as f:
                return f.read()
        with open(path, "w") as f:
            p = subprocess.Popen([sys.executable, os.path.join(HERE, "publish.py")] + args, cwd=work, env=env,
                                 stdout=f, stderr=subprocess.STDOUT, text=True)
        # budget: danger=a publish that never says it waits and never ends holds the test as long as the planted holders
        # budget: hold (600 s); evidence=the code before this promise; longest=over 3s (the verifier slice, 2026-12-04), 40x
        deadline = time.time() + 120
        while p.poll() is None and "for a tree-check slot" not in said() and time.time() < deadline:
            time.sleep(0.05)
        try:
            p.wait(timeout=stays_s)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        return said()
    rules, code = os.path.join(work, "design", "rules.md"), os.path.join(work, "src", "x.py")
    try:
        deadline = time.time() + 20
        while sum(1 for _t, k, _n in events(log) if k == "in") < 2 and time.time() < deadline:
            time.sleep(0.05)
        check(sum(1 for _t, k, _n in events(log) if k == "in") == 2, "a-text-publish-passes-held-slots: sanity: both "
              "planted holders hold a slot")
        open(rules, "a").write("- A new rule, in his words.\n")
        out, s = pub(["-m", "rule text", rules], 30)
        check("PUBLISHED" in out and "for a tree-check slot" not in out and "tree checks: 2 green" in out,
              "a-text-publish-passes-held-slots: a Markdown-only publish landed in %.1f s past two held slots, its two "
              "text checks green and the code-only check left out (%r)" % (s, out.strip()[-400:]))
        with open(probe_log) as f:
            check(f.read() == os.path.realpath(os.path.join(kept, P.TEXT_LANE)),
                  "a-text-publish-passes-held-slots: the check ran in the kept text tree")
        open(rules, "a").write("- FORBIDDEN\n")
        out, s = pub(["-m", "bad rule text", rules], 30)
        check("PUBLISHED" not in out and "textcheck.py" in out and "REFUSED" in out
              and "FORBIDDEN" in open(rules).read(),
              "a-text-publish-passes-held-slots: a red text check refuses a text publish, and the edit stays in the work "
              "tree (%r)" % out.strip()[-400:])
        g("checkout", "--", "design/rules.md", cwd=work)
        open(code, "a").write("y = 2\n")
        out = queued(["-m", "code", code])
        check("waiting 0 s for a tree-check slot" in out and "PUBLISHED" not in out,
              "a-text-publish-passes-held-slots: a code publish still waits for a slot (%r)" % out.strip()[-300:])
        open(rules, "a").write("- Another rule.\n")
        out = queued(["-m", "code and text", code, rules])
        check("waiting 0 s for a tree-check slot" in out and "PUBLISHED" not in out,
              "a-text-publish-passes-held-slots: a publish of code and text together still waits for a slot (%r)"
              % out.strip()[-300:])
        check(sum(1 for _t, k, _n in events(log) if k == "out") == 0,
              "a-text-publish-passes-held-slots: the planted holders still held throughout")
    finally:
        for h in holders:
            h.kill()
            h.communicate()


def t_a_one_tree_machine_checks_text_in_its_slot(tmp):
    """A machine set to keep one check tree (RM_TREECHECK_SLOTS=1, PUBLISH_TEXT_IN_SLOT=1: SteveDesktop, his card of
    2026-11-29 'One check tree, and repack'). While a planted holder holds the one slot, a text-only publish waits for
    it and says so; when the slot frees, the publish lands with its text checks green, on the machine's one kept tree,
    and the machine holds no text tree."""
    work = landing_clone(tmp)
    seed = os.path.join(tmp, "seed")
    cfg = json.load(open(os.path.join(seed, P.TREE_CHECKS)))
    cfg["checks"] = [{"test": "textcheck.py", "fix": "drop the word"}]
    json.dump(cfg, open(os.path.join(seed, P.TREE_CHECKS), "w"))
    import shared_lists
    shared_lists.write_pipeline_tests(seed, {"pipeline_files": [], "tests": [
        {"test": "textcheck.py", "inputs": ["design/rules.md"], "any_change": True}
    ]})
    open(os.path.join(seed, "textcheck.py"), "w").write(TEXT_CHECK)
    os.makedirs(os.path.join(seed, "design"), exist_ok=True)
    open(os.path.join(seed, "design", "rules.md"), "w").write("# Rules\n")
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "a text check", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("pull", "-q", "--ff-only", cwd=work)
    kept = os.path.join(tmp, "kept")
    # trees a publish without the machine's settings made (2026-11-30 on SteveDesktop: a run launched before its
    # launcher carried them made the text tree again): the free one goes, a held one stays
    for n in (P.CHECKTREE_PREFIX + "kept-1", P.TEXT_LANE):
        os.makedirs(os.path.join(kept, n, "sub"))
        open(os.path.join(kept, n + ".lock"), "w").close()
    import fcntl
    held_fd = os.open(os.path.join(kept, P.TEXT_LANE + ".lock"), os.O_RDWR)
    fcntl.flock(held_fd, fcntl.LOCK_EX)
    # a gate of this test's own: a holder that a plant leaves behind never reaches the next test (2026-11-30: under
    # dead-holder-never-freed the close test's killed holders held BASE's slots, and the one-tree publish waited 30 min)
    root, log = os.path.join(tmp, P.TREECHECK_GATE), os.path.join(tmp, "held.log")
    holder = drive(root, 1, "H1", 600, log)   # held until the publish says it waits, then killed
    env = dict(os.environ, PUBLISH_RM_ROOT=tmp, RM_TREECHECK_SLOTS="1", PUBLISH_TEXT_IN_SLOT="1", PUBLISH_INLINE="1",
               PUBLISH_KEPT_ROOT=kept)
    env.pop(TS.HELD_ENV, None)
    rules = os.path.join(work, "design", "rules.md")
    try:
        deadline = time.time() + 20
        while not any(k == "in" for _t, k, _n in events(log)) and time.time() < deadline:
            time.sleep(0.05)
        check(any(k == "in" for _t, k, _n in events(log)),
              "a-one-tree-machine-checks-text-in-its-slot: sanity: the planted holder holds the one slot")
        open(rules, "a").write("- A new rule.\n")
        t0, path = time.time(), os.path.join(tmp, "one-tree.out")

        def said():
            with open(path) as f:
                return f.read()
        with open(path, "w") as f:
            p = subprocess.Popen([sys.executable, os.path.join(HERE, "publish.py"), "-m", "rule text", rules], cwd=work,
                                 env=env, stdout=f, stderr=subprocess.STDOUT, text=True)
        # the slot stays held until the publish says it waits: a slow start is not a red (a 6 s hold was too short in
        # the niced verifier slice, 2026-12-04)
        deadline = time.time() + time_budget.CALL_S
        while p.poll() is None and "for a tree-check slot" not in said() and time.time() < deadline:
            time.sleep(0.05)
        waited = p.poll() is None and "for a tree-check slot" in said() and "PUBLISHED" not in said()
        holder.kill()
        holder.wait()
        try:
            p.wait(timeout=time_budget.CALL_S)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
        out, s = said(), time.time() - t0
        check(waited and "PUBLISHED" in out and "tree checks: 1 green" in out,
              "a-one-tree-machine-checks-text-in-its-slot: a text publish waited for the one slot, then landed in %.1f s "
              "with its text check green (%r)" % (s, out.strip()[-400:]))
        trees = sorted(os.listdir(kept)) if os.path.isdir(kept) else []
        check(P.CHECKTREE_PREFIX + "kept-0" in trees and "the kept tree %skept-0" % P.CHECKTREE_PREFIX in out
              and "the kept tree " + P.TEXT_LANE not in out,
              "a-one-tree-machine-checks-text-in-its-slot: the text checks ran on the one kept tree, and no text tree "
              "was made (%r)" % trees)
        check(P.CHECKTREE_PREFIX + "kept-1" not in trees and P.TEXT_LANE in trees,
              "a-one-tree-machine-checks-text-in-its-slot: a free tree beyond the machine's one is removed, a held one "
              "stays (%r)" % trees)
    finally:
        os.close(held_fd)
        holder.kill()
        holder.communicate()


# a publish's check runner in its own process: _run_tree_checks of `n` probes in a plain folder, green or red
RUNNER = r'''
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
sys.modules["treecheck_slots"] = m; spec.loader.exec_module(m)
fake = os.environ.get("TCSLOTS_FAKE_LOAD", "under")      # over | under | blind | readings: what the checks see
if fake == "readings":      # the door's own rule on fake readings "load1,load5,idle fraction,GiB available" (14 cores)
    l1, l5, idle, mem = (float(x) for x in os.environ["TCSLOTS_FAKE_READINGS"].split(","))
    os.environ.pop("RM_PUBLISH_LOAD_GATE", None)
    sys.path.insert(0, os.path.join(os.path.dirname(sys.argv[2]), "rimflow"))
    import machine_line
    machine_line.read_local = lambda: {"load1": l1, "load5": l5, "load15": l5, "cores": 14}
    m._LANE_CFG[:] = [{"machine_load_per_core": 1.0, "alarm_load_per_core": 2.0}]
    m.read_cpu_idle = lambda: (idle, None)
    m.read_mem_available = lambda: (mem, None)
else:
    m.load_over = m.load_cap = lambda: {"over": (True, "fake: 1 min 40.0 on 14 cores, at or over the line of 14"),
                                        "under": (False, None),
                                        "blind": (None, "fake: the load average could not be read")}[fake]
sys.path.insert(0, sys.argv[2])
import publish as P
n, hold = int(sys.argv[4]), sys.argv[5]
try:
    P._run_tree_checks(sys.argv[3], {"timeout_s": 120, "checks": [{"test": "probe.py", "args": [hold], "fix": "f"}
                                                                  for _ in range(n)]})
    print("RUNNER GREEN")
except P.Refuse as e:
    print("RUNNER RED %s" % e)
'''


def probe_dir(tmp):
    d = os.path.join(tmp, "plain")
    os.makedirs(d)
    open(os.path.join(d, "probe.py"), "w").write(PROBE)
    return d


def runner(d, n, hold, env):
    return subprocess.Popen([sys.executable, "-c", RUNNER, UNDER, HERE, d, str(n), str(hold)], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def t_live_checks_never_exceed_the_machine_bound(tmp):
    """Three publishes' check runners start at once, six checks each, with the machine's check bound at 3: at most 3
    checks are live at any moment, and all 18 run and go green."""
    d = probe_dir(tmp)
    log = os.path.join(tmp, "bound.log")
    env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_CHECK_SLOTS="3")
    env.pop(TS.HELD_ENV, None)
    env.pop(CHECK_HELD, None)
    ps = [runner(d, 6, 0.6, env) for _ in range(3)]
    outs = [p.communicate(timeout=time_budget.CALL_S)[0] for p in ps]
    evs = events(log)
    starts, ends = sum(1 for e in evs if e[1] == "start"), sum(1 for e in evs if e[1] == "end")
    check(starts == 18 and ends == 18 and sum("RUNNER GREEN" in o for o in outs) == 3,
          "live-checks-never-exceed-the-machine-bound: all 18 checks ran and all three runners went green "
          "(%d started, %d ended; %s)" % (starts, ends, [o.strip().splitlines()[-1:] for o in outs]))
    top = max_overlap(evs)
    check(top <= 3 and starts == 18, "live-checks-never-exceed-the-machine-bound: at most 3 checks live at once (%d)"
          % top)


def hold_check_slots(tmp, root, n, log):
    """n planted holders of the check line at `root` (each a live process holding one slot for 60 s); -> their Popens
    once every one is in."""
    hs = [drive(root, n, "H%d" % i, 60, log) for i in range(n)]
    deadline = time.time() + 20
    while sum(1 for _t, k, _n in events(log) if k == "in") < n and time.time() < deadline:
        time.sleep(0.05)
    return hs


def _kill_all(procs):
    for h in procs:
        if h.poll() is None:
            h.kill()
            h.communicate()


def t_a_check_inside_a_held_check_slot_never_waits(tmp):
    """While every check slot is held, a check runner started inside a held check slot (a fixture publish run by a door
    check) runs its checks at once: no set of checks can wait on each other."""
    d = probe_dir(tmp)
    hlog, log = os.path.join(tmp, "holders.log"), os.path.join(tmp, "nested.log")
    root = os.path.join(tmp, getattr(P, "CHECK_GATE", ".check-slots"))
    hs = hold_check_slots(tmp, root, 2, hlog)
    try:
        env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_CHECK_SLOTS="2",
                   **{CHECK_HELD: str(hs[0].pid)})
        env.pop(TS.HELD_ENV, None)
        t0 = time.time()
        p = runner(d, 2, 0.1, env)
        try:
            # budget: danger=a nested runner that waits on its own parent's slot (the plant) holds the test with no end;
            # budget: evidence=the plant; longest=0.4s (two 0.1 s probes, 2026-11-29), 50x
            o = p.communicate(timeout=20)[0]
        except subprocess.TimeoutExpired:
            p.kill()
            o = p.communicate()[0] + " (still waiting after 20 s)"
        took = time.time() - t0
    finally:
        _kill_all(hs)
    check("RUNNER GREEN" in o and took < 10, "a-check-inside-a-held-check-slot-never-waits: the nested runner ended "
          "in %.1f s past held slots, reading %s" % (took, o.strip().splitlines()[-1:]))


def t_a_waiting_check_says_so_once_per_interval(tmp):
    """While every check slot is held, a runner of six checks says that it waits at once, on one line for the whole
    publish (not one per check), and goes green when the holders leave."""
    d = probe_dir(tmp)
    hlog, log = os.path.join(tmp, "holders.log"), os.path.join(tmp, "say.log")
    root = os.path.join(tmp, getattr(P, "CHECK_GATE", ".check-slots"))
    hs = hold_check_slots(tmp, root, 2, hlog)
    try:
        env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_CHECK_SLOTS="2")
        env.pop(TS.HELD_ENV, None)
        env.pop(CHECK_HELD, None)
        p = runner(d, 6, 0.1, env)
        time.sleep(1.5)
        started = sum(1 for _t, k, _n in events(log) if k == "start")
    finally:
        _kill_all(hs)
    try:
        # budget: danger=a runner whose slots never free after the holders die (the dead-holder-never-freed plant) holds
        # budget: the test with no end; evidence=that plant, 2026-11-29; longest=0.5s (six 0.1 s probes after the kill), 60x
        o = p.communicate(timeout=30)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        o = p.communicate()[0] + "\n(still waiting 30 s after the holders died)"
    lines = [ln for ln in o.splitlines() if "waiting" in ln and "for a check slot" in ln]
    check(started == 0, "a-waiting-check-says-so-once-per-interval: no check ran while every slot was held (%d ran)"
          % started)
    check(len(lines) == 1 and "RUNNER GREEN" in o, "a-waiting-check-says-so-once-per-interval: %d waiting line(s) in "
          "1.5 s for six waiting checks, then %s" % (len(lines), o.strip().splitlines()[-1:]))


def t_the_bound_is_sized_from_the_cores(tmp):
    """With no setting, the machine's check bound is half its cores, at least 2; RM_PUBLISH_CHECK_SLOTS sets another."""
    f = getattr(TS, "checks_n", None)
    if f is None:
        check(False, "the-bound-is-sized-from-the-cores: treecheck_slots has no checks_n")
        return
    saved = os.environ.pop("RM_PUBLISH_CHECK_SLOTS", None)
    try:
        want = max(2, (os.cpu_count() or 4) // 2)
        check(f() == want, "the-bound-is-sized-from-the-cores: %s with %s cores (want %d)" % (f(), os.cpu_count(), want))
        os.environ["RM_PUBLISH_CHECK_SLOTS"] = "5"
        check(f() == 5, "the-bound-is-sized-from-the-cores: the setting 5 reads %s" % f())
    finally:
        os.environ.pop("RM_PUBLISH_CHECK_SLOTS", None)
        if saved is not None:
            os.environ["RM_PUBLISH_CHECK_SLOTS"] = saved


def load_run(tmp, fake, n=3, hold=0.8, holders=0):
    """n checks of one publish's runner under the fake load `fake`, with `holders` planted check-slot holders (each a
    live process holding one of the machine's 4 check slots). -> (runner output, probe events, the holders' Popens,
    the runner's Popen) once the runner has started; the caller ends the holders."""
    d = probe_dir(tmp)
    hlog, log = os.path.join(tmp, "holders.log"), os.path.join(tmp, "load.log")
    root = os.path.join(tmp, getattr(P, "CHECK_GATE", ".check-slots"))
    hs = [drive(root, 4, "H%d" % i, 60, hlog) for i in range(holders)]
    deadline = time.time() + 20
    while sum(1 for _t, k, _n in events(hlog) if k == "in") < holders and time.time() < deadline:
        time.sleep(0.05)
    env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_CHECK_SLOTS="4",
               TCSLOTS_FAKE_LOAD=fake, RM_DOOR_CHECK_NO_CGROUP="1")
    env.pop(TS.HELD_ENV, None)
    env.pop(CHECK_HELD, None)
    return d, log, hs, runner(d, n, hold, env)


# budget: danger=a runner that never takes a slot once the holders are gone (the load-holds-alone plant) holds the test
# budget: with no end; evidence=that plant, 2026-11-30; longest=3.2s (three 0.8 s probes one at a time), 18x
FINISH_S = 60


def finish(p, what, timeout=FINISH_S):
    try:
        return p.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        p.kill()
        return p.communicate()[0] + "\n(%s: still running after %d s)" % (what, timeout)


def t_checks_wait_while_the_machine_is_over_its_line(tmp):
    """While the machine's load is at or over its line and a check of another publish runs, a publish starts no new
    check, though check slots are free (3 of 4 here). When that check ends, its checks run one at a time."""
    _d, log, hs, p = load_run(tmp, "over", holders=1)
    try:
        time.sleep(1.5)
        started = sum(1 for _t, k, _n in events(log) if k == "start")
    finally:
        _kill_all(hs)
    o = finish(p, "checks-wait-while-the-machine-is-over-its-line")
    evs = events(log)
    check(started == 0, "checks-wait-while-the-machine-is-over-its-line: no check started in 1.5 s while another ran "
          "and the load was over the line, 3 of 4 slots free (%d started)" % started)
    check("RUNNER GREEN" in o and max_overlap(evs) == 1 and sum(1 for e in evs if e[1] == "end") == 3,
          "checks-wait-while-the-machine-is-over-its-line: after the other check ended, its 3 checks ran one at a time "
          "(%d at most at once; %s)" % (max_overlap(evs), o.strip().splitlines()[-1:]))
    lines = [ln for ln in o.splitlines() if "waiting" in ln and "line" in ln]
    check(bool(lines) and "fake: 1 min 40.0" in lines[0], "checks-wait-while-the-machine-is-over-its-line: the waiting "
          "line names the load and its line (%s)" % (lines[:1] or o.strip().splitlines()[:2]))


def t_alarm_cap_survives_a_delayed_ticket(tmp):
    """A ticket delayed in rename cannot race a later ticket's admission under a cap of one."""
    root = os.path.join(tmp, "gate")
    first = TS.Gate(root, n=2, held_env=None, load=lambda: (1, "fake alarm line"), poll_s=0.01, out=io.StringIO())
    second = TS.Gate(root, n=2, held_env=None, load=first.load, poll_s=0.01, out=io.StringIO())
    at_rename, counted_empty, first_in, second_in, release_first = (threading.Event() for _ in range(5))
    rename = os.rename
    holders = second._holders

    # budget: danger=blocked fixture handshakes hang the selftest; evidence=the delayed-ticket schedule below
    def delayed_rename(src, dst):
        if not at_rename.is_set():
            at_rename.set()
            counted_empty.wait(1)
        rename(src, dst)

    def stale_count():
        held = holders()
        if not held and not first_in.is_set():
            counted_empty.set()
            if not first_in.wait(10):
                raise AssertionError("first waiter did not acquire its slot")
        return held

    def take_first():
        with first:
            first.take()
            assert first.fd is not None
            first_in.set()
            if not release_first.wait(10):
                raise AssertionError("first waiter was not released")

    def take_second():
        with second:
            second.take()
            assert second.fd is not None
            second_in.set()

    errors = []

    def daemon(fn):
        # a daemon thread, joined with a bound: a gate that never admits (a plant) is a red here, not a hung selftest
        def body():
            try:
                fn()
            except Exception as e:  # noqa: BLE001 - reported below as the red of this case
                errors.append("%s: %r" % (fn.__name__, e))
        t = threading.Thread(target=body, daemon=True)
        t.start()
        return t

    overlapped = None
    with patch.object(TS.os, "rename", delayed_rename), patch.object(second, "_holders", stale_count):
        try:
            a = daemon(take_first)
            if not at_rename.wait(10):
                errors.append("first waiter did not reach ticket publication")
            b = daemon(take_second)
            if not first_in.wait(10):
                errors.append("first waiter did not acquire its slot")
            overlapped = second_in.wait(1)
        finally:
            release_first.set()
        a.join(10)
        b.join(10)
    stuck = [n for n, t in (("first", a), ("second", b)) if t.is_alive()]
    check(not overlapped and second_in.is_set() and not errors and not stuck,
          "checks-wait-while-the-machine-is-over-its-line: a delayed ticket and a later ticket did not share the alarm "
          "slot, and both took it in turn (overlapped %s, errors %s, still waiting %s)" % (overlapped, errors, stuck))


def t_a_publish_always_moves_over_the_line(tmp):
    """While the machine's load is over its line and no check of any publish runs, a publish starts its first check at
    once, so the door always moves; its other checks wait for it (one at a time)."""
    _d, log, _hs, p = load_run(tmp, "over")
    o = finish(p, "a-publish-always-moves-over-the-line")
    evs = events(log)
    check("RUNNER GREEN" in o and sum(1 for e in evs if e[1] == "end") == 3 and max_overlap(evs) == 1,
          "a-publish-always-moves-over-the-line: with no check running, its 3 checks ran, one at a time, over the line "
          "(%d at most at once; %s)" % (max_overlap(evs), o.strip().splitlines()[-1:]))


def t_under_the_line_the_count_bound_alone_holds(tmp):
    """Under the line, a check waits only for the count bound: beside one running check of another publish, the 3
    checks of a publish run at once in the 3 free slots of 4."""
    _d, log, hs, p = load_run(tmp, "under", holders=1)
    try:
        o = finish(p, "under-the-line-the-count-bound-alone-holds")
    finally:
        _kill_all(hs)
    evs = events(log)
    check("RUNNER GREEN" in o and max_overlap(evs) == 3, "under-the-line-the-count-bound-alone-holds: 3 checks at once "
          "under the line beside one held slot (%d; %s)" % (max_overlap(evs), o.strip().splitlines()[-1:]))


def t_a_load_that_cannot_be_read_is_said_and_the_checks_go_on(tmp):
    """A load that cannot be read is no verdict: the publish says so once and its checks run on the count bound alone."""
    _d, log, hs, p = load_run(tmp, "blind", holders=1)
    try:
        o = finish(p, "a-load-that-cannot-be-read-is-said-and-the-checks-go-on")
    finally:
        _kill_all(hs)
    evs = events(log)
    said = [ln for ln in o.splitlines() if "did not look" in ln]
    check("RUNNER GREEN" in o and max_overlap(evs) == 3 and len(said) == 1,
          "a-load-that-cannot-be-read-is-said-and-the-checks-go-on: 3 checks at once, %d 'did not look' line(s) "
          "(want 1; %s)" % (len(said), o.strip().splitlines()[-2:]))


def readings_run(tmp, readings, publishes=3, n=2, hold=1.0):
    """`publishes` check runners of `n` checks each start at once, with the machine's check bound at 4, on the fake
    readings "load1,load5,idle fraction,GiB available" (14 cores; launch line 14, alarm line 28). -> (outputs, events)"""
    d = probe_dir(tmp)
    log = os.path.join(tmp, "readings.log")
    env = dict(os.environ, TCSLOTS_PROBE_LOG=log, PUBLISH_RM_ROOT=tmp, RM_PUBLISH_CHECK_SLOTS="4",
               TCSLOTS_FAKE_LOAD="readings", TCSLOTS_FAKE_READINGS=readings, RM_DOOR_CHECK_NO_CGROUP="1")
    env.pop(TS.HELD_ENV, None)
    env.pop(CHECK_HELD, None)
    ps = [runner(d, n, hold, env) for _ in range(publishes)]
    outs = [finish(p, "readings %s" % readings) for p in ps]
    return outs, events(log)


def t_the_door_keeps_slots_of_its_own_while_the_processors_idle(tmp):
    """Over the launch line and under the alarm line, with the processors mostly idle and memory to spare, the door
    runs more than one check at once: three publishes waiting, load 20 on 14 cores, 70% idle, 16 GiB available. The
    idle share over IDLE_FLOOR sizes it: (0.70 - 0.45) x 14 cores = 3.5, so at most 3."""
    outs, evs = readings_run(tmp, "20,20,0.70,16")
    top, ends = max_overlap(evs), sum(1 for e in evs if e[1] == "end")
    check(all("RUNNER GREEN" in o for o in outs) and ends == 6 and 1 < top <= 3,
          "the-door-keeps-slots-of-its-own-while-the-processors-idle: over the launch line, 70%% idle: %d checks at "
          "once (want 2 or 3), %d of 6 ended (%s)" % (top, ends, [o.strip().splitlines()[-1:] for o in outs]))


def t_at_the_alarm_line_the_door_takes_one_slot(tmp):
    """At the alarm line (alarm_load_per_core times the cores) the door runs one check at a time, however idle the
    processors read: load 28 on 14 cores, 70% idle, 16 GiB available."""
    outs, evs = readings_run(tmp, "28,20,0.70,16", n=1, hold=0.6)
    top, ends = max_overlap(evs), sum(1 for e in evs if e[1] == "end")
    check(all("RUNNER GREEN" in o for o in outs) and ends == 3 and top == 1,
          "at-the-alarm-line-the-door-takes-one-slot: at the alarm line: %d checks at once (want 1), %d of 3 ended"
          % (top, ends))


def t_busy_processors_leave_the_door_one_slot(tmp):
    """Over the launch line with the processors busy (30% idle, under IDLE_FLOOR) the door runs one check at a time."""
    outs, evs = readings_run(tmp, "20,20,0.30,16", n=1, hold=0.6)
    top, ends = max_overlap(evs), sum(1 for e in evs if e[1] == "end")
    check(all("RUNNER GREEN" in o for o in outs) and ends == 3 and top == 1,
          "busy-processors-leave-the-door-one-slot: over the launch line, 30%% idle: %d checks at once (want 1), "
          "%d of 3 ended" % (top, ends))


def t_the_door_slots_read_idle_and_memory(tmp):
    """load_cap's rule on fake readings: under the launch line no load bound; over it, the idle share over IDLE_FLOOR
    times the cores and the GiB available over MEM_RESERVE_GIB per MEM_PER_CHECK_GIB, the smaller, at least 1; one at
    the alarm line, and one when processor idle or memory cannot be read (said in why)."""
    f = getattr(TS, "load_cap", None)
    if f is None:
        check(False, "the-door-slots-read-idle-and-memory: treecheck_slots has no load_cap")
        return
    saved = os.environ.pop("RM_PUBLISH_LOAD_GATE", None)
    saved_cfg = list(TS._LANE_CFG)
    TS._LANE_CFG[:] = [{"machine_load_per_core": 1.0, "alarm_load_per_core": 2.0}]
    try:
        def cap(l1, idle, mem):
            return f(read=lambda: {"load1": l1, "load5": l1, "load15": l1, "cores": 14},
                     idle=lambda: (idle, None) if idle is not None else (None, "fake: /proc/stat unreadable"),
                     mem=lambda: (mem, None) if mem is not None else (None, "fake: /proc/meminfo unreadable"))
        got = {k: cap(*a) for k, a in {"under": (10, 0.9, 16), "idle": (20, 0.70, 16), "very idle": (20, 0.95, 16),
                                       "mem short": (20, 0.70, 5.5), "mem gone": (20, 0.70, 2),
                                       "alarm": (28, 0.95, 16), "busy": (20, 0.30, 16),
                                       "idle blind": (20, None, 16), "mem blind": (20, 0.70, None)}.items()}
        want = {"under": False, "idle": 3, "very idle": 7, "mem short": 1, "mem gone": 1, "alarm": 1, "busy": 1,
                "idle blind": 1, "mem blind": 1}
        bad = {k: (got[k][0], want[k]) for k in want if got[k][0] != want[k] or type(got[k][0]) is not type(want[k])}
        check(not bad, "the-door-slots-read-idle-and-memory: (got, want) where they differ: %r" % bad)
        check("unreadable" in (got["idle blind"][1] or "") and "unreadable" in (got["mem blind"][1] or "")
              and "alarm" in (got["alarm"][1] or ""),
              "the-door-slots-read-idle-and-memory: why names the cause of a one (%r)"
              % [got[k][1] for k in ("idle blind", "mem blind", "alarm")])
        TS._LANE_CFG[:] = [{"machine_load_per_core": 1.0}]
        check(cap(20, 0.95, 16)[0] == 1 and cap(10, 0.95, 16)[0] is False,
              "the-door-slots-read-idle-and-memory: with no alarm key the alarm line is the launch line (alarm_line_of), "
              "so over the launch line the door runs one check at a time")
    finally:
        TS._LANE_CFG[:] = saved_cfg
        os.environ["RM_PUBLISH_LOAD_GATE"] = saved if saved is not None else "0"


def t_load_cap_reads_the_load_once(tmp):
    """One load_cap call takes one machine load reading: the launch line and the alarm line are judged on the same
    reading (waste read 43: the code before read it twice per call, on every 0.2 s poll of every waiting check)."""
    saved = os.environ.pop("RM_PUBLISH_LOAD_GATE", None)
    saved_cfg = list(TS._LANE_CFG)
    TS._LANE_CFG[:] = [{"machine_load_per_core": 1.0, "alarm_load_per_core": 2.0}]
    try:
        for l1, want in ((20.0, 6), (10.0, False), (28.0, 1)):
            n = [0]

            def rd(l1=l1):
                n[0] += 1
                return {"load1": l1, "load5": l1, "load15": l1, "cores": 14}
            got = TS.load_cap(read=rd, idle=lambda: (0.9, None), mem=lambda: (20.0, None))[0]
            check(n[0] == 1 and got == want and type(got) is type(want),
                  "load-cap-reads-the-load-once: load %g took %d readings (want 1), cap %r (want %r)"
                  % (l1, n[0], got, want))
    finally:
        TS._LANE_CFG[:] = saved_cfg
        os.environ["RM_PUBLISH_LOAD_GATE"] = saved if saved is not None else "0"


def t_live_idle_and_memory_reads_are_refused(tmp):
    """A publish-door check raises before touching either live /proc input."""
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
    import test_process as TP

    with patch.dict(os.environ, {TP.DOOR_MARK: "1"}):
        for read in (TS.read_cpu_idle, TS.read_mem_available):
            with patch.object(TS, "open", side_effect=OSError("fixture opener"), create=True) as opener:
                try:
                    read()
                except TP.TestReadLiveState as exc:
                    refused = "TEST READ LIVE STATE" in str(exc)
                else:
                    refused = False
            check(refused and not opener.called, "the-door-slots-read-idle-and-memory: %s refuses before opening "
                  "a live input" % read.__name__)


def t_the_checks_read_the_machine_line(tmp):
    """The gate's reading is the lane's: the larger of the 1 and 5 minute loads against list_dispatch.json
    machine_load_per_core times the cores (machine_line.py). RM_PUBLISH_LOAD_GATE=0 turns it off for one machine."""
    f = getattr(TS, "load_over", None)
    if f is None:
        check(False, "the-checks-read-the-machine-line: treecheck_slots has no load_over")
        return
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "rimflow"))
    import machine_line as ML
    line = ML.line_of(14)[0]
    saved = os.environ.pop("RM_PUBLISH_LOAD_GATE", None)
    try:
        def r(l1, l5):
            return lambda: {"load1": l1, "load5": l5, "load15": 0.0, "cores": 14}
        check(f(read=r(line, 1.0))[0] is True and f(read=r(1.0, line))[0] is True and f(read=r(line - 0.1, 1.0))[0] is False,
              "the-checks-read-the-machine-line: over at the line on the 1 or the 5 minute load, under below it (line %s)"
              % line)
        blind = f(read=lambda: {"could_not_look": "no loadavg"})
        check(blind[0] is None and "no loadavg" in (blind[1] or ""), "the-checks-read-the-machine-line: a load that "
              "cannot be read is no verdict, with its cause (%r)" % (blind,))
        os.environ["RM_PUBLISH_LOAD_GATE"] = "0"
        check(f(read=r(99.0, 99.0))[0] is False, "the-checks-read-the-machine-line: RM_PUBLISH_LOAD_GATE=0 turns it off")
    finally:
        os.environ["RM_PUBLISH_LOAD_GATE"] = saved if saved is not None else "0"

# ---- the machine's count and work already on main (RIMMANDRAKE_END_PUBLISH_WAIT_WHEN_WORK_ALREADY_ON_MAIN) -----------

MACHINE_FILE_PARTS = ("runner", "infrastructure", "stevedesktop", "testcentre_env.sh")


# budget: danger=a fixture that never reaches its state holds the test with no end; evidence=the fixtures of this
# budget: file reach theirs in under 5 s (a publish queues after its fetch and replay, 1 to 3 s here); longest=5s
def _wait_for(ready, what, budget_s=50.0):
    deadline = time.monotonic() + budget_s
    while not ready():
        if time.monotonic() >= deadline:
            raise AssertionError("fixture did not " + what)
        time.sleep(0.05)


def t_a_waiter_reads_the_machine_count_at_each_report(tmp):
    """The machine's settings file and the waiter's environment say 1, and slot.0 is held. The file goes to 2 (the
    owner's setting of 2026-12-03 8:25 PM PST on SteveDesktop): the waiter takes slot.1 at its next wait report, while
    slot.0 is still held. A commented line in the file is not read."""
    rm_root = os.path.join(tmp, "rm")
    root, log = os.path.join(rm_root, P.TREECHECK_GATE), os.path.join(tmp, "count.log")
    settings = os.path.join(rm_root, *MACHINE_FILE_PARTS)
    os.makedirs(os.path.dirname(settings))

    def set_n(n, tail=""):
        with open(settings, "w") as f:
            f.write("export OTHER=1\nexport RM_TREECHECK_SLOTS=%d\n%s" % (n, tail))
    set_n(1)
    holder = drive(root, 1, "H", 10.0, log)
    got, old = {}, os.environ.get(TS.SLOTS_ENV)
    os.environ[TS.SLOTS_ENV] = "1"
    th = None
    try:
        _wait_for(lambda: any(k == "in" for _t, k, _n in events(log)), "start the holder")

        def wait():
            gt = TS.Gate(root, say_s=0.2, poll_s=0.05, out=io.StringIO())
            try:
                gt.take("tree checks")
                # the slot file this fd holds, by inode (no /proc on macOS: a /proc read raised here before the drop,
                # and the slot-held flag it left in this process let later cases' holders pass their gates)
                st = os.fstat(gt.fd)
                got["t"] = time.time()
                got["slot"] = next((n for n in sorted(os.listdir(root)) if n.startswith("slot.")
                                    and os.stat(os.path.join(root, n)).st_ino == st.st_ino), "an unknown slot")
            finally:
                gt.drop()
        th = threading.Thread(target=wait, daemon=True)
        th.start()
        time.sleep(0.6)
        set_n(2)
        # budget: danger=a waiter that never reads the new count (the code before) holds the test while the holder lives;
        # budget: evidence=that code; longest=0.3s (one measured run: the take at the next report, say_s 0.2 s), 20x
        th.join(timeout=6)
        h_out = [t for t, k, n in events(log) if k == "out" and n == "H"]
        check(got.get("slot") == "slot.1" and not h_out,
              "a-waiter-reads-the-machine-count-at-each-report: the file went from 1 to 2 and the waiter took %s %s"
              % (got.get("slot", "no slot"), "while slot.0 was still held" if not h_out else "only after slot.0 freed"))
        set_n(1, "# Undo (the setting before):  export RM_TREECHECK_SLOTS=3\n")
        n_now = TS.slots_n(rm_root)
        check(n_now == 1, "a-waiter-reads-the-machine-count-at-each-report: a commented line is not read (%s)" % n_now)
    finally:
        os.environ.pop(TS.SLOTS_ENV) if old is None else os.environ.update({TS.SLOTS_ENV: old})
        holder.kill()
        holder.communicate()
        if th is not None:
            # budget: danger=a waiter thread left behind holds the next test's gate; evidence=the code before, whose
            # budget: waiter takes slot.0 once the holder dies; longest=0.2s (one measured run: one poll after the kill)
            th.join(timeout=5)


TPROBE = r"""
import os, subprocess, sys
log = os.environ.get("TCSLOTS_PROBE_LOG")
if log:
    open(log, "a").write("tree %d 0\n" % os.getpid())
land = os.environ.get("TCSLOTS_LAND_FROM")
if land:        # another clone lands the same work while this publish holds its slot
    subprocess.run([sys.executable, land], check=True, capture_output=True)
print("tprobe green")
"""
PPROBE = r"""
import os
log = os.environ.get("TCSLOTS_PROBE_LOG")
if log:
    open(log, "a").write("pipe %d 0\n" % os.getpid())
print("pprobe green")
"""
# the same content of pipe/a.py lands on origin through another clone, in one commit with an unrelated file, so `git
# cherry` reads this publish's commit as not landed (2026-12-03, SteveDesktop: one context line of another file differed)
LAND = r"""
import subprocess, sys
seed, text = %r, %r
def g(*a):
    subprocess.run(["git", *a], cwd=seed, check=True, capture_output=True)
g("pull", "-q", "--rebase", "origin", "main")
open(seed + "/pipe/a.py", "w").write(text)
open(seed + "/other.txt", "a").write("another writer\n")
g("add", "-A")
g("commit", "-q", "-m", "landed through another machine")
g("push", "-q", "origin", "HEAD:main")
"""
PUB = r"""
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
sys.modules["treecheck_slots"] = m; spec.loader.exec_module(m)
m.SAY_S = 0.3
sys.path.insert(0, sys.argv[2])
import publish as P
os.chdir(sys.argv[3])
sys.exit(P.main(sys.argv[4:]))
"""


def wide_clone(tmp):
    """-> (work, seed, bare): a work clone whose door runs one tree probe and one pipeline probe for pipe/a.py (so a
    change of it takes the wide slot), and a seed clone of the same origin (another machine's landing)."""
    import shared_lists
    bare, seed, work = (os.path.join(tmp, n) for n in ("origin.git", "seed", "work"))
    g("init", "-q", "--bare", "-b", "main", bare, cwd=tmp)
    g("clone", "-q", bare, seed, cwd=tmp)
    real = json.load(open(os.path.join(HERE, "publish_tree_checks.json"), encoding="utf-8"))
    os.makedirs(os.path.join(seed, os.path.dirname(P.TREE_CHECKS)))
    json.dump({"timeout_s": 120, "skip_when_only": real["skip_when_only"], "checks": [{"test": "tprobe.py", "fix": "f"}]},
              open(os.path.join(seed, P.TREE_CHECKS), "w"))
    shared_lists.write_pipeline_tests(seed, {"timeout_s": 120, "pipeline_files": ["pipe/*.py"],
                                             "tests": [{"test": "pprobe.py", "inputs": ["pipe/*.py"]}]})
    open(os.path.join(seed, "tprobe.py"), "w").write(TPROBE)
    open(os.path.join(seed, "pprobe.py"), "w").write(PPROBE)
    os.makedirs(os.path.join(seed, "pipe"))
    open(os.path.join(seed, "pipe", "a.py"), "w").write("x = 1\n")
    open(os.path.join(seed, "other.txt"), "w").write("base\n")
    for d in (os.path.join(tmp, "seed"),):
        for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
            g("config", k, v, cwd=d)
    g("add", "-A", cwd=seed)
    g("commit", "-q", "-m", "base", cwd=seed)
    g("push", "-q", "origin", "HEAD:main", cwd=seed)
    g("clone", "-q", bare, work, cwd=tmp)
    for k, v in (("user.name", "t"), ("user.email", "t@example.invalid"), ("core.hooksPath", "/dev/null")):
        g("config", k, v, cwd=work)
    return work, seed, bare


def _land_script(tmp, seed, text):
    p = os.path.join(tmp, "land-%d.py" % abs(hash(text)))
    open(p, "w").write(LAND % (seed, text))
    return p


def _pub(work, env, *args):
    return subprocess.Popen([sys.executable, "-c", PUB, UNDER, HERE, work, *args], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)


def _rev(cwd, ref):
    return subprocess.run(["git", "rev-parse", ref], cwd=cwd, capture_output=True, text=True).stdout.strip()


def t_a_waiting_publish_whose_work_is_on_main_ends_clean(tmp):
    """A publish waits behind a held slot. Its change lands on origin through another clone, in a commit that `git
    cherry` does not match: the publish leaves the line at its next wait report, runs no check, prints PUBLISHED and
    moves its branch to origin. A publish whose change origin does not hold keeps its place in the line."""
    work, seed, bare = wide_clone(tmp)
    rm_root = os.path.join(tmp, "rm")
    root, hlog, plog = os.path.join(rm_root, P.TREECHECK_GATE), os.path.join(tmp, "held.log"), os.path.join(tmp, "p.log")
    env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="1", TCSLOTS_PROBE_LOG=plog)
    for k in (TS.HELD_ENV, "TCSLOTS_LAND_FROM"):
        env.pop(k, None)
    holder = drive(root, 1, "H", 600, hlog)
    p = p2 = None
    queue = Path(root, "queue")
    try:
        _wait_for(lambda: any(k == "in" for _t, k, _n in events(hlog)), "start the holder")
        open(os.path.join(work, "pipe", "a.py"), "w").write("x = 2\n")
        p = _pub(work, env, "-m", "a to 2", "pipe/a.py")
        _wait_for(lambda: any(queue.glob("[0-9]*-%d-*" % p.pid)), "queue the publish")
        subprocess.run([sys.executable, _land_script(tmp, seed, "x = 2\n")], check=True, capture_output=True)
        try:
            # budget: danger=a publish that never leaves the line (the code before) holds the test while the holder
            # budget: lives (600 s); evidence=that code; longest=1s (it leaves at its next report, 0.3 s here), 15x
            out, rc = p.communicate(timeout=15)[0], p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            out, rc = p.communicate()[0] + "\n(STILL WAITING after 15 s)", None
        ran = open(plog).read() if os.path.exists(plog) else ""
        check(rc == 0 and "PUBLISHED" in out and "work is already on" in out and not ran and holder.poll() is None,
              "a-waiting-publish-whose-work-is-on-main-ends-clean: rc %s, checks run %r, holder %s (%r)"
              % (rc, ran.split(), "alive" if holder.poll() is None else "gone", out.strip()[-400:]))
        check(_rev(work, "HEAD") == _rev(bare, "main") and not list(queue.glob("[0-9]*")),
              "a-waiting-publish-whose-work-is-on-main-ends-clean: the branch is at origin's tip and the line is empty")
        # a change that origin does not hold: the publish keeps its place until the slot frees, then lands checked
        open(os.path.join(work, "pipe", "a.py"), "w").write("x = 3\n")
        p2 = _pub(work, env, "-m", "a to 3", "pipe/a.py")
        _wait_for(lambda: any(queue.glob("[0-9]*-%d-*" % p2.pid)), "queue the second publish")
        time.sleep(2.0)
        check(p2.poll() is None, "a-waiting-publish-whose-work-is-on-main-ends-clean: a publish whose change is not on "
              "origin keeps its place (it ended: %r)" % (p2.stdout.read()[-300:] if p2.poll() is not None else ""))
        holder.kill()
        holder.communicate()
        out2 = p2.communicate(timeout=time_budget.CALL_S)[0]
        ran = open(plog).read().split() if os.path.exists(plog) else []
        check("PUBLISHED" in out2 and "work is already on" not in out2 and "tree" in ran and "pipe" in ran,
              "a-waiting-publish-whose-work-is-on-main-ends-clean: once the slot freed, the other change landed checked "
              "(%r, %r)" % (ran, out2.strip()[-300:]))
    finally:
        for proc in (holder, p, p2):
            if proc is not None and proc.poll() is None:
                proc.kill()
                proc.communicate()


def t_a_slot_holder_looks_before_each_check_batch(tmp):
    """A publish holds the slot. During its tree checks its change lands on origin through another clone: it runs no
    pipeline check, prints PUBLISHED and frees the slot."""
    work, seed, bare = wide_clone(tmp)
    rm_root = os.path.join(tmp, "rm")
    plog = os.path.join(tmp, "p.log")
    env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="1", TCSLOTS_PROBE_LOG=plog,
               TCSLOTS_LAND_FROM=_land_script(tmp, seed, "x = 2\n"))
    env.pop(TS.HELD_ENV, None)
    open(os.path.join(work, "pipe", "a.py"), "w").write("x = 2\n")
    p = _pub(work, env, "-m", "a to 2", "pipe/a.py")
    try:
        out = p.communicate(timeout=time_budget.CALL_S)[0]
    finally:
        if p.poll() is None:
            p.kill()
            out = p.communicate()[0]
    ran = open(plog).read().split() if os.path.exists(plog) else []
    check(p.returncode == 0 and "PUBLISHED" in out and "work is already on" in out and "tree" in ran and "pipe" not in ran,
          "a-slot-holder-looks-before-each-check-batch: rc %s, checks run %r (%r)" % (p.returncode, ran, out.strip()[-400:]))
    free = TS._try_lock(os.path.join(rm_root, P.TREECHECK_GATE, "slot.0"), keep=False) == TS.FREE
    check(free and _rev(work, "HEAD") == _rev(bare, "main"),
          "a-slot-holder-looks-before-each-check-batch: the slot is free and the branch is at origin's tip")


# ---- reserved recovery slot (RIMMANDRAKE_RESERVE_RECOVERY_SLOT_IN_GATE_CODE_REPAIR_ALWAYS_RUNS) ---------------------

def _write_told(ops_dir, rows):
    """Write a fixture told.jsonl under ops_dir (never touching live /mnt/d/.../ops_watch)."""
    os.makedirs(ops_dir, exist_ok=True)
    p = os.path.join(ops_dir, "told.jsonl")
    with open(p, "w", encoding="utf-8") as f:
        for r in rows:
            f.write((r if isinstance(r, str) else json.dumps(r, sort_keys=True)) + "\n")
    return p


def _open_incident(iid, cause="publish"):
    return {"ev": "opened", "id": iid, "state": "open", "cause": cause, "class": "distressed",
            "told_t": 1700000000, "told_at": "2026-12-03T21:00:00Z", "rung": 0, "reader": "Operations",
            "metrics": {"publish:stuck": {"class": "distressed", "event": True}}, "items": []}


RECOVERY_RUNNER = r'''
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
sys.modules["treecheck_slots"] = m; spec.loader.exec_module(m)
m.load_over = m.load_cap = lambda: (1, "fake: 1 min 40.0 on 14 cores, at or over the alarm line")
sys.path.insert(0, sys.argv[2])
import publish as P
n, hold = int(sys.argv[4]), sys.argv[5]
try:
    P._run_tree_checks(sys.argv[3], {"timeout_s": 120, "checks": [{"test": "probe.py", "args": [hold, str(i)], "fix": "f"}
                                                                  for i in range(n)]}, recovery=True)
    print("RUNNER GREEN")
except (P.Refuse, TypeError) as e:
    print("RUNNER RED %s" % e)
'''

RECOVERY_DOOR = r'''
import importlib.util, os, sys
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
sys.modules["treecheck_slots"] = m; spec.loader.exec_module(m)
sys.path.insert(0, sys.argv[2])
import publish as P
try:
    P.door_checks(sys.argv[3], ["pipe/a.py"], recovery=sys.argv[4])
    print("DOOR GREEN")
except (P.Refuse, TypeError) as e:
    print("DOOR RED %s" % e)
'''


def t_a_recovery_publish_takes_reserved_slots_past_full_ordinary_gates(tmp):
    """Ordinary publishes hold every ordinary tree-check slot AND every ordinary check slot; a publish naming an open
    publish incident arrives and gets its reserved tree slot, its reserved tree, and its reserved check slots at once
    (also past the load cap, bounded by recovery_checks_n)."""
    work, _seed, _bare = wide_clone(tmp)
    rm_root = os.path.join(tmp, "rm")
    kept = os.path.join(tmp, "kept")
    ops_dir = os.path.join(tmp, "ops_watch")
    _write_told(ops_dir, [_open_incident("publish-20261203210400", cause="publish")])
    tgate = os.path.join(rm_root, P.TREECHECK_GATE)
    cgate = os.path.join(rm_root, getattr(P, "CHECK_GATE", ".check-slots"))
    thlog, chlog = os.path.join(tmp, "th.log"), os.path.join(tmp, "ch.log")
    plog = os.path.join(tmp, "p.log")
    tholders = [drive(tgate, 2, "TH%d" % i, 600, thlog) for i in range(2)]
    cholders = hold_check_slots(tmp, cgate, 2, chlog)
    p = rp = None
    try:
        _wait_for(lambda: sum(1 for _t, k, _n in events(thlog) if k == "in") == 2, "fill ordinary tree slots")
        check(sum(1 for _t, k, _n in events(chlog) if k == "in") == 2,
              "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates: sanity: both ordinary check slots held")
        env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="2", RM_PUBLISH_CHECK_SLOTS="2",
                   PUBLISH_KEPT_ROOT=kept, RM_OPS_WATCH_DIR=ops_dir, TCSLOTS_PROBE_LOG=plog)
        for k in (TS.HELD_ENV, CHECK_HELD, "TCSLOTS_LAND_FROM", "RM_PUBLISH_RECOVERY_CHECK_SLOTS"):
            env.pop(k, None)
        open(os.path.join(work, "pipe", "a.py"), "w").write("x = 99\n")
        p = _pub(work, env, "--recovery", "publish-20261203210400", "-m", "gate repair", "pipe/a.py")
        try:
            # budget: danger=a recovery publish that waits on ordinary slots holds the test for 600 s; evidence=ordinary
            # budget: publish takes 0.5 s in this fixture; longest=1s, 30x
            out, rc = p.communicate(timeout=30)[0], p.returncode
        except subprocess.TimeoutExpired:
            p.kill()
            out, rc = p.communicate()[0] + "\n(STILL WAITING after 30 s)", None
        ran = open(plog).read().split() if os.path.exists(plog) else []
        check(rc == 0 and "PUBLISHED" in out and "waiting" not in out and "tree" in ran and "pipe" in ran,
              "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates: recovery publish landed with all checks "
              "while ordinary tree and check slots were full (rc %s, ran %r, out %r)" % (rc, ran, out.strip()[-400:]))
        rec_lane = getattr(P, "RECOVERY_LANE", "rm-treecheck-recovery")
        check(os.path.isdir(os.path.join(kept, rec_lane)) and ("the kept tree " + rec_lane) in out,
              "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates: ran on its reserved recovery tree (%r)"
              % (sorted(os.listdir(kept)) if os.path.isdir(kept) else []))
        # Also verify reserved check slots bypass the load cap while bounding recovery checks to recovery_checks_n() (2)
        d = probe_dir(tmp)
        rlog = os.path.join(tmp, "rchecks.log")
        renv = dict(env, TCSLOTS_PROBE_LOG=rlog)
        rp = subprocess.Popen([sys.executable, "-c", RECOVERY_RUNNER, UNDER, HERE, d, "4", "0.5"],
                              env=renv, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:
            # budget: danger=a recovery runner blocked by full ordinary check slots or load cap hangs for 600 s;
            # budget: evidence=four 0.5 s probes on 2 reserved slots take ~1.1 s; longest=1.5s, 20x
            rout = rp.communicate(timeout=30)[0]
        except subprocess.TimeoutExpired:
            rp.kill()
            rout = rp.communicate()[0] + "\n(STILL WAITING after 30 s)"
        revs = events(rlog)
        rtop, rends = max_overlap(revs), sum(1 for e in revs if e[1] == "end")
        check("RUNNER GREEN" in rout and rends == 4 and rtop == 2,
              "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates: recovery checks ran 2 at once past "
              "full ordinary check slots and over-the-line load (top %d, ends %d, out %r)"
              % (rtop, rends, rout.strip()[-300:]))
        check(sum(1 for _t, k, _n in events(thlog) if k == "out") == 0
              and sum(1 for _t, k, _n in events(chlog) if k == "out") == 0,
              "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates: ordinary holders stayed held throughout")
    finally:
        _kill_all(tholders + cholders + [x for x in (p, rp) if x is not None])


RECOVERY_GATE_DRIVER = r'''
import importlib.util, sys, time
spec = importlib.util.spec_from_file_location("treecheck_slots", sys.argv[1]); m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
root, name, hold, log = sys.argv[2], sys.argv[3], float(sys.argv[4]), sys.argv[5]
def w(s):
    with open(log, "a") as f:
        f.write("%s %s %.6f\n" % (s, name, time.time()))
w("asked")
with m.recovery_gate(root, say_s=0.5, poll_s=0.05) as g:
    g.take("tree checks")
    w("in"); time.sleep(hold); w("out")
'''


def t_at_most_one_recovery_publish_runs(tmp):
    """Two recovery publishes arrive at once (with ordinary slots full): at most one recovery publish runs at a time
    (both on the recovery tree-check gate itself and end-to-end through door_checks), and both finish green."""
    repo = door_repo(tmp, pipeline=True)
    cfg = json.load(open(os.path.join(repo, P.TREE_CHECKS)))
    cfg["checks"] = []
    json.dump(cfg, open(os.path.join(repo, P.TREE_CHECKS), "w"))
    g("commit", "-qam", "only pipeline probes", cwd=repo)
    rm_root = os.path.join(tmp, "rm")
    ops_dir = os.path.join(tmp, "ops_watch")
    _write_told(ops_dir, [_open_incident("publish-20261203210401", cause="publish")])
    tgate, thlog = os.path.join(rm_root, P.TREECHECK_GATE), os.path.join(tmp, "th.log")
    glog = os.path.join(tmp, "rec_gate.log")
    tholders = [drive(tgate, 2, "TH%d" % i, 600, thlog) for i in range(2)]
    log = os.path.join(tmp, "rec_serial.log")
    gps, ps = [], []
    try:
        _wait_for(lambda: sum(1 for _t, k, _n in events(thlog) if k == "in") == 2, "fill ordinary tree slots")
        # Direct gate check: two processes racing recovery_gate must never overlap
        gps = [subprocess.Popen([sys.executable, "-c", RECOVERY_GATE_DRIVER, UNDER, tgate, "R%d" % i, "0.6", glog],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for i in range(2)]
        for gp in gps:
            finish(gp, "recovery-gate-serial")
        gevs = events(glog)
        gtop = max_overlap(gevs)
        gins = sum(1 for e in gevs if e[1] == "in")
        check(gins == 2 and gtop == 1,
              "at-most-one-recovery-publish-runs: recovery_gate admits at most 1 holder at once (ins %d, top %d)"
              % (gins, gtop))
        env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="2", RM_OPS_WATCH_DIR=ops_dir,
                   TCSLOTS_PROBE_LOG=log)
        for k in (TS.HELD_ENV, CHECK_HELD):
            env.pop(k, None)
        ps = [subprocess.Popen([sys.executable, "-c", RECOVERY_DOOR, UNDER, HERE, repo, "publish-20261203210401"],
                               env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True) for _ in range(2)]
        outs = [finish(p, "at-most-one-recovery-publish-runs") for p in ps]
    finally:
        _kill_all(tholders + gps + ps)
    evs = events(log)
    starts = sum(1 for e in evs if e[1] == "start")
    top = max_overlap(evs)
    check(starts == 2 and sum("DOOR GREEN" in o for o in outs) == 2,
          "at-most-one-recovery-publish-runs: both recovery publishes ran and went green (starts %d, outs %r)"
          % (starts, [o.strip().splitlines()[-1:] for o in outs]))
    check(top == 1, "at-most-one-recovery-publish-runs: at most 1 recovery publish ran at once (%d)" % top)


def t_a_recovery_claim_without_open_incident_is_refused(tmp):
    """A recovery claim with no open publish incident (unknown id, closed publish incident, open non-publish incident,
    empty id, unreadable told.jsonl) is refused before committing, with its path to pass; an open tip_red incident is
    also accepted."""
    work, _seed, _bare = wide_clone(tmp)
    rm_root = os.path.join(tmp, "rm")
    ops_dir = os.path.join(tmp, "ops_watch")
    _write_told(ops_dir, [
        _open_incident("publish-closed-1", cause="publish"),
        {"ev": "closed", "id": "publish-closed-1", "state": "closed", "closed_t": 1700001000},
        _open_incident("accounts-open-1", cause="accounts"),
        _open_incident("tip_red-open-1", cause="tip_red"),
    ])
    env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="1", RM_OPS_WATCH_DIR=ops_dir)
    for k in (TS.HELD_ENV, CHECK_HELD):
        env.pop(k, None)
    head_before = _rev(work, "HEAD")
    open(os.path.join(work, "pipe", "a.py"), "w").write("x = 77\n")
    cases = [
        ("unknown", "publish-does-not-exist", "not a recorded incident"),
        ("closed", "publish-closed-1", "closed"),
        ("non-publish", "accounts-open-1", "accounts"),
        ("empty", "", "empty"),
    ]
    for label, iid, want_word in cases:
        p = _pub(work, env, "--recovery", iid, "-m", "bad claim " + label, "pipe/a.py")
        out = finish(p, "refuse-" + label)
        rc = p.returncode
        has_path = "without --recovery" in out and "rimflow incidents" in out
        check(rc != 0 and "REFUSED" in out and want_word in out.lower() and has_path
              and _rev(work, "HEAD") == head_before,
              "a-recovery-claim-without-open-incident-is-refused: %s claim refused before commit with path to pass "
              "(rc %s, head unchanged %s, out %r)" % (label, rc, _rev(work, "HEAD") == head_before, out.strip()[-300:]))
    # Torn / unreadable told.jsonl
    torn_dir = os.path.join(tmp, "ops_torn")
    _write_told(torn_dir, ["{not valid json"])
    p = _pub(work, dict(env, RM_OPS_WATCH_DIR=torn_dir), "--recovery", "publish-any", "-m", "torn", "pipe/a.py")
    out = finish(p, "refuse-torn")
    check(p.returncode != 0 and "REFUSED" in out and "could not be read" in out and "without --recovery" in out
          and _rev(work, "HEAD") == head_before,
          "a-recovery-claim-without-open-incident-is-refused: unreadable incident ledger refused with path to pass (%r)"
          % out.strip()[-300:])
    # Open tip_red incident is accepted as a publish incident
    p = _pub(work, env, "--recovery", "tip_red-open-1", "-m", "tip red repair", "pipe/a.py")
    out = finish(p, "accept-tip-red")
    check(p.returncode == 0 and "PUBLISHED" in out,
          "a-recovery-claim-without-open-incident-is-refused: open tip_red incident accepted (%r)" % out.strip()[-300:])


def t_ordinary_waiters_still_move_beside_recovery(tmp):
    """While a recovery publish holds its reserved recovery tree slot and recovery check slots, ordinary waiters in both
    the ordinary tree-check line and ordinary check line still move as ordinary slots free; recovery also gets push-lock
    priority without stranding ordinary publishers."""
    work, _seed, _bare = wide_clone(tmp)
    rm_root = os.path.join(tmp, "rm")
    ops_dir = os.path.join(tmp, "ops_watch")
    _write_told(ops_dir, [_open_incident("publish-20261203210402", cause="publish")])
    tgate = os.path.join(rm_root, P.TREECHECK_GATE)
    cgate = os.path.join(rm_root, getattr(P, "CHECK_GATE", ".check-slots"))
    rgate = os.path.join(tgate, getattr(TS, "RECOVERY_DIR", "recovery"))
    rcgate = os.path.join(cgate, getattr(TS, "RECOVERY_DIR", "recovery"))
    thlog, rhlog, chlog, rchlog = (os.path.join(tmp, n) for n in ("th.log", "rh.log", "ch.log", "rch.log"))
    plog = os.path.join(tmp, "ord_checks.log")
    # Hold the reserved recovery tree slot and reserved recovery check slots throughout the test
    rholder = drive(rgate, 1, "RH", 600, rhlog)
    rcholders = hold_check_slots(tmp, rcgate, 2, rchlog)
    tholder = drive(tgate, 1, "TH", 600, thlog)
    cholder = drive(cgate, 1, "CH", 600, chlog)
    ord_pub = ord_run = None
    try:
        _wait_for(lambda: any(k == "in" for _t, k, _n in events(rhlog)), "hold recovery tree slot")
        _wait_for(lambda: any(k == "in" for _t, k, _n in events(thlog)), "hold ordinary tree slot")
        _wait_for(lambda: any(k == "in" for _t, k, _n in events(chlog)), "hold ordinary check slot")
        env = dict(os.environ, PUBLISH_RM_ROOT=rm_root, RM_TREECHECK_SLOTS="1", RM_PUBLISH_CHECK_SLOTS="1")
        for k in (TS.HELD_ENV, CHECK_HELD):
            env.pop(k, None)
        open(os.path.join(work, "pipe", "a.py"), "w").write("x = 55\n")
        ord_pub = _pub(work, env, "-m", "ordinary change", "pipe/a.py")
        queue = Path(tgate, "queue")
        _wait_for(lambda: any(queue.glob("[0-9]*-%d-*" % ord_pub.pid)), "queue ordinary publish")
        # Release the ordinary tree and check holders while recovery holders STAY held
        _kill_all([tholder, cholder])
        out = finish(ord_pub, "ordinary-publish-moves")
        check(ord_pub.returncode == 0 and "PUBLISHED" in out
              and sum(1 for _t, k, _n in events(rhlog) if k == "out") == 0
              and sum(1 for _t, k, _n in events(rchlog) if k == "out") == 0,
              "ordinary-waiters-still-move-beside-recovery: ordinary publish moved and landed while recovery slots "
              "stayed held (rc %s, out %r)" % (ord_pub.returncode, out.strip()[-300:]))
        # Ordinary check runner also runs while recovery check slots stay held
        d = probe_dir(tmp)
        ord_run = runner(d, 2, 0.1, dict(env, TCSLOTS_PROBE_LOG=plog))
        rout = finish(ord_run, "ordinary-checks-move")
        check("RUNNER GREEN" in rout and sum(1 for e in events(plog) if e[1] == "end") == 2,
              "ordinary-waiters-still-move-beside-recovery: ordinary check runner moved while recovery check slots "
              "stayed held (%r)" % rout.strip()[-200:])
        # PushLock priority: recovery acquires before an ordinary waiter, and ordinary still moves after
        saved_root = P.RM_ROOT
        P.RM_ROOT = rm_root
        order, err = [], []
        try:
            holder_lk = P.PushLock()
            holder_lk.take()
            ord_ready, rec_ready = threading.Event(), threading.Event()

            def take_ord():
                try:
                    ord_ready.set()
                    with P.push_lock():
                        order.append("ordinary")
                except Exception as e:  # noqa: BLE001
                    err.append("ord: %r" % e)

            def take_rec():
                try:
                    rec_ready.set()
                    with P.push_lock(priority=True):
                        order.append("recovery")
                except Exception as e:  # noqa: BLE001
                    err.append("rec: %r" % e)

            t_o = threading.Thread(target=take_ord, daemon=True)
            t_r = threading.Thread(target=take_rec, daemon=True)
            t_o.start()
            ord_ready.wait(5)
            time.sleep(0.15)
            t_r.start()
            rec_ready.wait(5)
            time.sleep(0.15)
            holder_lk.drop()
            t_r.join(timeout=time_budget.CALL_S)
            t_o.join(timeout=time_budget.CALL_S)
        finally:
            P.RM_ROOT = saved_root
        check(order == ["recovery", "ordinary"] and not err,
              "ordinary-waiters-still-move-beside-recovery: push lock gave priority to recovery then moved ordinary "
              "(order %r, err %r)" % (order, err))
    finally:
        _kill_all([rholder, tholder, cholder] + rcholders + [x for x in (ord_pub, ord_run) if x is not None])


def main():
    for t in (t_at_most_the_limit_run_at_once, t_waiters_go_first_come_first_served,
              t_a_wider_waiter_takes_a_slot_no_earlier_waiter_can_take, t_a_dead_holder_frees_its_slot,
              t_a_waiter_shows_progress, t_one_publish_holds_one_slot_across_both_checks,
              t_a_check_under_a_held_slot_never_waits_again, t_a_publish_with_no_door_checks_takes_no_slot,
              t_a_close_publish_passes_held_slots, t_a_text_publish_passes_held_slots,
              t_a_one_tree_machine_checks_text_in_its_slot, t_live_checks_never_exceed_the_machine_bound, t_a_check_inside_a_held_check_slot_never_waits,
              t_a_waiting_check_says_so_once_per_interval, t_the_bound_is_sized_from_the_cores,
              t_checks_wait_while_the_machine_is_over_its_line, t_alarm_cap_survives_a_delayed_ticket,
              t_a_publish_always_moves_over_the_line,
              t_under_the_line_the_count_bound_alone_holds, t_a_load_that_cannot_be_read_is_said_and_the_checks_go_on,
              t_the_checks_read_the_machine_line, t_the_door_keeps_slots_of_its_own_while_the_processors_idle,
              t_at_the_alarm_line_the_door_takes_one_slot, t_busy_processors_leave_the_door_one_slot,
              t_the_door_slots_read_idle_and_memory, t_load_cap_reads_the_load_once, t_live_idle_and_memory_reads_are_refused,
              t_a_waiter_reads_the_machine_count_at_each_report, t_a_waiting_publish_whose_work_is_on_main_ends_clean,
              t_a_slot_holder_looks_before_each_check_batch,
              t_a_recovery_publish_takes_reserved_slots_past_full_ordinary_gates,
              t_at_most_one_recovery_publish_runs,
              t_a_recovery_claim_without_open_incident_is_refused,
              t_ordinary_waiters_still_move_beside_recovery):
        tmp = tempfile.mkdtemp(prefix=t.__name__[2:20] + "-", dir=BASE)
        try:
            t(tmp)
        except Exception as e:                       # a crash of one test is a red of that promise, named
            check(False, "%s crashed: %r" % (t.__name__[2:].replace("_", "-"), e))
        os.environ["PUBLISH_RM_ROOT"] = BASE
        # a case that ends holding a slot flag must not pass it to the next case's holders (waste read 191: one leaked
        # flag turned three later cases red on macOS, two of them after a 50 s fixture wait each)
        for k in (TS.HELD_ENV, CHECK_HELD):
            os.environ.pop(k, None)
    print("%s: %d red" % ("RED" if FAILS else "GREEN", len(FAILS)))
    return 1 if FAILS else 0


# ---- the plants (--mutants) --------------------------------------------------------------------------------------

PLANTS = [
    ("reach-ignored", "a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take",
     '                    first_open = 0 if not reach else (self.n if None in reach else max(reach))\n',
     '                    first_open = 0 if not reach else self.n\n'),
    ("reach-unread-opens-all", "a-wider-waiter-takes-a-slot-no-earlier-waiter-can-take",
     '        return default\n    try:\n        return max(1, int(v))', '        return 1\n    try:\n        return 1'),
    ("line-order-ignored", "waiters-go-first-come-first-served",
     '                    first_open = 0 if not reach else (self.n if None in reach else max(reach))\n',
     '                    first_open = 0\n'),
    ("gate-ignored", "at-most-the-limit-run-at-once",
     '        if self.fd is not None or (self.held_env and os.environ.get(self.held_env)):\n            return\n',
     '        return\n'),
    ("dead-holder-never-freed", "a-dead-holder-frees-its-slot",     # a slot is a file that exists, not a held lock
     '                            fd = _try_lock(p, keep=True)\n',
     '                            fd = HELD if os.path.exists(p + ".held") else _try_lock(p, keep=True)\n'
     '                            if fd != HELD:\n                                open(p + ".held", "w").close()\n'
     '                                self.mpath = p + ".held"\n'),
    ("no-waiting-line", "a-waiter-shows-progress",
     '                    if self.say("waiting %d s', '                    if 0 and self.say("waiting %d s'),
    ("held-env-ignored", "a-check-under-a-held-slot-never-waits-again",
     'if self.fd is not None or (self.held_env and os.environ.get(self.held_env)):', 'if self.fd is not None:'),
    ("check-line-ignored", "live-checks-never-exceed-the-machine-bound",
     '    g = Gate(root, n=checks_n(), held_env=None,', '    yield\n    return\n    g = Gate(root, n=checks_n(), held_env=None,'),
    ("check-held-env-ignored", "a-check-inside-a-held-check-slot-never-waits",
     '    if os.environ.get(CHECK_HELD_ENV):\n        yield\n        return\n', ''),
    ("check-waiters-say-per-check", "a-waiting-check-says-so-once-per-interval",
     '        if self.throttle is None or self.throttle.ok():', '        if True:'),
    ("bound-not-from-cores", "the-bound-is-sized-from-the-cores",
     '    dflt = max(2, (os.cpu_count() or 4) // 2)', '    dflt = 32'),
    ("load-ignored", "checks-wait-while-the-machine-is-over-its-line",
     '                    if first_open < self.n and (cap is None or len(self._holders()) < cap):', '                    if first_open < self.n:'),
    ("load-holds-alone", "a-publish-always-moves-over-the-line",
     '                    if first_open < self.n and (cap is None or len(self._holders()) < cap):', '                    if first_open < self.n and cap is None:'),
    ("load-holds-under-the-line", "under-the-line-the-count-bound-alone-holds",
     '                    if first_open < self.n and (cap is None or len(self._holders()) < cap):',
     '                    if first_open < self.n and not self._holders():'),
    ("blind-said-per-check", "a-load-that-cannot-be-read-is-said-and-the-checks-go-on",
     '            first = self.throttle.first_blind() if self.throttle is not None else not self.blind_said',
     '            first = True'),
    ("load-switch-inverted", "the-checks-read-the-machine-line",
     '    if os.environ.get(LOAD_GATE_ENV, "").strip() == "0":', '    if os.environ.get(LOAD_GATE_ENV, "").strip() != "0":'),
    ("door-cap-always-one", "the-door-keeps-slots-of-its-own-while-the-processors-idle",
     '    k = max(1, min(int(round(', '    k = 1 or max(1, min(int(round('),
    ("alarm-line-ignored", "at-the-alarm-line-the-door-takes-one-slot",
     '    if max(r["load1"], r["load5"]) >= alarm:', '    if False:'),
    ("idle-ignored", "busy-processors-leave-the-door-one-slot",
     'int(round((i - IDLE_FLOOR) * r["cores"], 6))', 'int(r["cores"])'),
    ("memory-ignored", "the-door-slots-read-idle-and-memory",
     'int(round((g - MEM_RESERVE_GIB) / MEM_PER_CHECK_GIB, 6))', '99'),
    ("blind-idle-unbounded", "the-door-slots-read-idle-and-memory",
     '        return 1, "%s; the processor idle share could not be read', '        return 9, "%s; the processor idle share could not be read'),
]
PLANTS += [
    ("count-not-reread", "a-waiter-reads-the-machine-count-at-each-report",
     '                    self._reread_n(tfd)\n', '                    pass\n'),
    ("count-from-environment", "a-waiter-reads-the-machine-count-at-each-report",
     '    n, _why = read_machine_slots(rm_root)\n', '    n = None\n'),
    ("commented-count-read", "a-waiter-reads-the-machine-count-at-each-report",
     '_ASSIGN = re.compile(r"^\\s*(?:export', '_ASSIGN = re.compile(r"^.*?(?:export'),
    ("on-main-look-ignored", "a-waiting-publish-whose-work-is-on-main-ends-clean",
     '                    if answer:\n                        raise LeftTheLine(answer)\n',
     '                    if False:\n                        raise LeftTheLine(answer)\n'),
    ("recovery-tree-slot-uses-ordinary", "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates",
     '    return Gate(os.path.join(root, RECOVERY_DIR), n=RECOVERY_SLOTS,',
     '    return Gate(root, n=RECOVERY_SLOTS,'),
    ("recovery-allows-two", "at-most-one-recovery-publish-runs",
     'RECOVERY_SLOTS = 1', 'RECOVERY_SLOTS = 2'),
    ("recovery-check-slot-uses-ordinary", "a-recovery-publish-takes-reserved-slots-past-full-ordinary-gates",
     '    if recovery:\n        g = Gate(os.path.join(root, RECOVERY_DIR),',
     '    if False and recovery:\n        g = Gate(os.path.join(root, RECOVERY_DIR),'),
    ("recovery-incident-unverified", "a-recovery-claim-without-open-incident-is-refused",
     '    if not iid:\n        return None,',
     '    return {"id": iid or "fake", "state": "open", "cause": "publish"}, None\n    if not iid:\n        return None,'),
]
UNPLANT_DROP = ('            os.close(self.fd)                            # closing releases the flock\n',
                '            os.close(self.fd)\n            os.unlink(self.mpath)\n')


def mutants():
    src = open(os.path.join(HERE, "treecheck_slots.py")).read()
    tmp = tempfile.mkdtemp(prefix="tcmut-", dir=BASE)
    env = dict(os.environ)
    env.pop(TS.HELD_ENV, None)

    def run_copy(text, label):
        p = os.path.join(tmp, label, "treecheck_slots.py")
        os.makedirs(os.path.dirname(p))
        open(p, "w").write(text)
        try:
            r = subprocess.run([sys.executable, os.path.abspath(__file__)], env=dict(env, TREECHECK_SLOTS_UNDER_TEST=p),
                               capture_output=True, text=True, timeout=time_budget.CALL_S)
        except subprocess.TimeoutExpired as e:   # a plant that hangs a case names no red: a MISS, said, not a crash
            o = e.stdout.decode(errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
            return None, o + "\n(the copy %s ran past %d s and was ended)" % (label, time_budget.CALL_S)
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
        text = src.replace(old, new, 1)
        if name == "dead-holder-never-freed":
            text = text.replace(*UNPLANT_DROP)
        rc, o = run_copy(text, name)
        red = [ln for ln in o.splitlines() if ln.startswith("FAIL ") and promise in ln]
        print(("ok   " if red else "MISS ") + "plant %s: %s" % (name, red[0] if red else "no red on " + promise))
        if not red:
            missed.append(name)
    print("%s: %d of %d plants caught" % ("GREEN" if not missed else "RED", len(PLANTS) - len(missed), len(PLANTS)))
    return 1 if missed else 0


if __name__ == "__main__":
    sys.exit(mutants() if "--mutants" in sys.argv else main())
