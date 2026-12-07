#!/usr/bin/env python3
"""selftest_detached_reap: the return step ends what a finished run left running, and only that
(RIMMANDRAKE_REAP_SELFTEST_CHILD_ENDED_RUN_LEFT_HOLDING_CLONE; design/specs/2026-11-19-run-return-reap/boundary.md).

Real processes (`sleep`) in a temp pool clone; a fake git/publish runner and a fake evictor. Nothing outside the temp
dirs is touched, and every child it starts is killed at the end.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_detached_reap_")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_DETACHED_POOL"] = os.path.join(TMP, "pool")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ["RM_HANDOFF_JOURNAL"] = os.path.join(TMP, "handoffs.jsonl")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402

FAILS = []
KIDS = []
# --at REV: the clock files as that commit held them (the class guard of OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL: red at
# da3538472e^, where no clock swept a return that never ran)
AT = sys.argv[sys.argv.index("--at") + 1] if "--at" in sys.argv[:-1] else None
N = [0]
# the pid in each item name: the marker scan reads every process of this uid, so two copies of this test at one time (two
# publishes, or a publish and `code_review_status.py check`) that built the same unit names reaped each other's children
# (seen 2026-11-28: 11 FAILs in 8 copies at once)
ITEM = "RIMMANDRAKE_REAP_TEST_ITEM_%d_%%d" % os.getpid()


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:400] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


class R(object):
    returncode, stdout, stderr = 0, "", ""


def runner(argv, **kw):
    return R()


def evictor(item, clone, before=None):
    shutil.rmtree(clone, ignore_errors=True)
    return None, None


def run_with_child(marker_of=lambda unit: unit, env_clear=False):
    """-> (unit, clone, child): a finished run record and a sleeping child with its cwd in the run's clone."""
    N[0] += 1
    item = ITEM % N[0]
    clone = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det")
    os.makedirs(clone)
    now = time.time()
    unit = DH.unit_name("BENCH", item, now)
    rec = {"unit": unit, "seat": "BENCH", "item": item, "clone": clone, "clone_how": "made " + clone, "model": "opus",
           "at": now - 30, "state": os.environ["RM_DISPATCHER_STATE"], "status": "finished",
           "result": "success (exited 0)", "ended": now, "out": os.path.join(TMP, unit + ".out.json"),
           "err": os.path.join(TMP, unit + ".err")}
    DH.write_record(rec)
    env = {} if env_clear else dict(os.environ)
    env.pop("RM_ROLE_UNIT", None)
    m = marker_of(unit)
    if m:
        env["RM_ROLE_UNIT"] = m
    child = subprocess.Popen(["sleep", "300"], cwd=clone, env=env)
    KIDS.append(child)
    time.sleep(0.2)
    return unit, clone, child


def gone(child, wait=3.0):
    t = time.time() + wait
    while time.time() < t:
        if child.poll() is not None:
            return True
        time.sleep(0.05)
    return child.poll() is not None


def t_a_leftover_child_is_ended_and_the_clone_returned():
    unit, clone, child = run_with_child()
    rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False)
    rec = DH.read_record(unit) or {}
    check("a-leftover-child-is-ended-and-the-clone-returned: the child is ended", gone(child), text)
    check("a-leftover-child-is-ended-and-the-clone-returned: the clone is returned",
          rc == 0 and rec.get("returned") and not os.path.isdir(clone), text)
    check("a-leftover-child-is-ended-and-the-clone-returned: the steps name the pid",
          str(child.pid) in " ".join(rec.get("return_steps") or []), str(rec.get("return_steps")))


def t_the_runs_own_stop_step_is_waited_for_never_killed():
    """Instance (SteveDesktop, 2026-11-25..28): the run's last ExecStopPost, `control.py ended`, carries the unit's
    RM_ROLE_UNIT marker and runs in the unit's own cgroup while the return unit (started --no-block one step before)
    scans. The return TERMed it, its end receipt never landed, and the control store kept the run `started` for good:
    20 of the 26 ghosts there had a return that "ended 1 leftover process". A process in the unit's own service cgroup
    is a stop step systemd bounds (it killed every other process there before ExecStopPost ran): wait for it, never
    signal it. One that outlives the wait is still ended."""
    unit, clone, child = run_with_child()
    child.kill()
    child.wait()
    step = subprocess.Popen(["sleep", "1.5"], cwd=clone, env=dict(os.environ, RM_ROLE_UNIT=unit))
    KIDS.append(step)
    time.sleep(0.2)
    own = lambda pid: "0::/user.slice/user@1001.service/app.slice/%s.service" % unit if pid == step.pid else ""
    rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False, cgroup_of=own)
    rec = DH.read_record(unit) or {}
    check("the-runs-own-stop-step-is-waited-for-never-killed: the stop step ends by itself (exit 0)",
          step.wait(5) == 0, "rc %s | %s" % (step.returncode, text))
    check("the-runs-own-stop-step-is-waited-for-never-killed: the clone is returned",
          rc == 0 and rec.get("returned") and not os.path.isdir(clone), text)
    unit, clone, child = run_with_child()
    own = lambda pid: "0::/user.slice/user@1001.service/app.slice/%s.service" % unit if pid == child.pid else ""
    old = DH.OWN_STOP_STEP_WAIT_S
    DH.OWN_STOP_STEP_WAIT_S = 1
    try:
        rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False, cgroup_of=own)
    finally:
        DH.OWN_STOP_STEP_WAIT_S = old
    check("the-runs-own-stop-step-is-waited-for-never-killed: one that outlives the wait is ended",
          gone(child) and not os.path.isdir(clone), text)


def t_an_unmarked_process_in_the_clone_keeps_it():
    unit, clone, child = run_with_child(marker_of=lambda unit: None)
    rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False)
    check("an-unmarked-process-in-the-clone-keeps-it", child.poll() is None and os.path.isdir(clone)
          and "a process is working in it" in text, text)


def t_another_units_marker_is_not_this_runs():
    for what, mk in (("a longer name", lambda u: u + "-2"), ("a prefix", lambda u: u[:-2])):
        unit, clone, child = run_with_child(marker_of=mk)
        rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False)
        check("another-units-marker-is-not-this-runs: %s" % what, child.poll() is None and os.path.isdir(clone), text)


def t_a_blind_scan_kills_nothing():
    unit, clone, child = run_with_child()
    rc, text = DH.return_clone(unit, runner=runner, evictor=evictor, publish_ledger=False,
                               scan=lambda marker, since=None: ([child.pid], "pid 1 (uid 0) environ unreadable"))
    check("a-blind-scan-kills-nothing", child.poll() is None and os.path.isdir(clone) and "blind" in text
          and "a process is working in it" in text, text)


def t_a_child_of_another_users_process_does_not_blind_the_scan():
    """A fake /proc: a live same-uid pid (a real sleeping child, so the real /proc says it is alive), started now, with an
    unreadable environ. Its parent runs as root (tailscaled's SSH session child `tailscaled be-child ssh`, measured
    2026-11-27: errno 13 on its environ, parent tailscaled uid 0; it blinded 11 of 90 scans and 7 publishes): ruled out.
    The same with a same-uid parent, a parent that cannot be read, or a root parent that is pid 1: still blind."""
    kid = subprocess.Popen(["sleep", "60"])
    KIDS.append(kid)
    tick = os.sysconf("SC_CLK_TCK")
    def fake(parent_uid, ppid="7777"):
        """parent_uid None: the parent's status cannot be read (a directory there)."""
        root = tempfile.mkdtemp(prefix="proc_", dir=TMP)
        with open(os.path.join(root, "stat"), "w") as f:
            f.write("cpu 0 0 0 0\nbtime %d\n" % (int(time.time()) - 10))
        n = str(kid.pid)
        os.makedirs(os.path.join(root, n, "environ"))       # open() on it raises IsADirectoryError (an OSError)
        with open(os.path.join(root, n, "stat"), "w") as f:
            f.write("%s (tailscaled) S %s 1 1 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 %d 0 0\n" % (n, ppid, 10 * tick))
        os.makedirs(os.path.join(root, ppid), exist_ok=True)
        if parent_uid is None:
            os.makedirs(os.path.join(root, ppid, "status"))
        else:
            with open(os.path.join(root, ppid, "status"), "w") as f:
                f.write("Name:\ttailscaled\nUid:\t{0}\t{0}\t{0}\t{0}\n".format(parent_uid))
        return root
    pids, blind = DH.scan_marked_live("rm-x", since=time.time() - 30, proc=fake(0))
    check("a-child-of-another-users-process-does-not-blind-the-scan (a root parent)", blind is None and pids == [], blind)
    pids, blind = DH.scan_marked_live("rm-x", since=time.time() - 30, proc=fake(os.getuid()))
    check("a-child-of-another-users-process-does-not-blind-the-scan (a same-uid parent is still blind)",
          blind and str(kid.pid) in blind, blind)
    pids, blind = DH.scan_marked_live("rm-x", since=time.time() - 30, proc=fake(None))
    check("a-child-of-another-users-process-does-not-blind-the-scan (a parent that cannot be read is still blind)",
          blind and str(kid.pid) in blind, blind)
    pids, blind = DH.scan_marked_live("rm-x", since=time.time() - 30, proc=fake(0, ppid="1"))
    check("a-child-of-another-users-process-does-not-blind-the-scan (a root pid-1 parent is not above pid 1: still "
          "blind)", blind and str(kid.pid) in blind, blind)


def t_role_launch_scan_rules_out_zombies():
    """A fake /proc: an unreadable environ (a directory there) on a zombie is ruled out; on a live or unknown-state
    process of this uid it is blind. Then the real /proc with a real zombie child (`true`, never waited on)."""
    import role_launch as RL
    def fake(states):
        root = tempfile.mkdtemp(prefix="proc_", dir=TMP)
        for n, state in states.items():
            os.makedirs(os.path.join(root, n, "environ"))       # open() on it raises IsADirectoryError (an OSError)
            if state is None:                                   # a stat that cannot be read (not "gone")
                os.makedirs(os.path.join(root, n, "stat"))
            else:
                with open(os.path.join(root, n, "stat"), "w") as f:
                    f.write("%s (python3) %s 1 1 1 0 -1 0 0 0 0 0 0 0 0 0 20 0 1 0 100 0 0\n" % (n, state))
        return root
    pids, blind = RL.scan_marked("rm-x", proc=fake({"4242": "Z"}))
    check("role-launch-scan-rules-out-zombies (a zombie is not blind)", blind is None and pids == [], blind)
    pids, blind = RL.scan_marked("rm-x", proc=fake({"4242": "S"}))
    check("role-launch-scan-rules-out-zombies (a live unreadable one is blind)", blind and "4242" in blind, blind)
    pids, blind = RL.scan_marked("rm-x", proc=fake({"4242": None}))
    check("role-launch-scan-rules-out-zombies (an unreadable state is blind)", blind and "4242" in blind, blind)
    z = subprocess.Popen(["true"])
    KIDS.append(z)
    time.sleep(0.5)
    with open("/proc/%d/stat" % z.pid, "rb") as f:
        st = f.read().rsplit(b")", 1)[1].split()[0]
    # The real kernel's entry of that child only: a scan of all of /proc also met any other non-dumpable process of
    # this uid started in the last 30 s, and read blind for it (door flake 2026-12-03, pid 1071072, not the zombie).
    view = tempfile.mkdtemp(prefix="procview_", dir=TMP)
    os.symlink("/proc/%d" % z.pid, os.path.join(view, str(z.pid)))
    pids, blind = RL.scan_marked("no-such-unit-x", proc=view)
    check("role-launch-scan-rules-out-zombies (a real zombie child, state %s)" % st.decode(), st == b"Z" and
          blind is None, blind)


def t_a_reused_det_clone_takes_the_seat_identity():
    src = os.path.join(TMP, "seatclone")
    subprocess.run(["git", "init", "-q", src], check=True)
    subprocess.run(["git", "-C", src, "config", "user.email", "seat+noreply@users.example"], check=True)
    item = "RIMMANDRAKE_REAP_TEST_IDENTITY_ITEM"
    dest = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det")
    subprocess.run(["git", "init", "-q", dest], check=True)
    open(os.path.join(dest, "sync"), "w").close()   # a whole clone has its ./sync (a half-made one is replaced)
    os.environ["RM_IDENTITY_FROM"] = src
    try:
        got, line = DH.take_clone(item, runner=runner)
    finally:
        del os.environ["RM_IDENTITY_FROM"]
    email = subprocess.run(["git", "-C", dest, "config", "--local", "--get", "user.email"], capture_output=True,
                           text=True).stdout.strip()
    check("a-reused-det-clone-takes-the-seat-identity", got == dest and email == "seat+noreply@users.example",
          "%s | %s" % (email, line))


def t_a_return_that_never_ran_is_swept():
    """A finished run whose own return step never ran (systemd skipped it: an earlier stop step passed TimeoutStopSec,
    2026-11-28) gets its clone back from the hourly clock rm-clone-return, which runs `detached_helper.py return --all`."""
    N[0] += 1
    item = ITEM % N[0]
    clone = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det")
    os.makedirs(clone)
    now = time.time()
    unit = DH.unit_name("BENCH", item, now - 7200)
    DH.write_record({"unit": unit, "seat": "BENCH", "item": item, "clone": clone, "clone_how": "made " + clone,
                     "model": "opus", "at": now - 9000, "state": os.environ["RM_DISPATCHER_STATE"], "status": "finished",
                     "result": "success (exited 0)", "ended": now - 7200, "out": os.path.join(TMP, unit + ".out.json"),
                     "err": os.path.join(TMP, unit + ".err")})
    N[0] += 1      # and one that ended ten minutes ago: its own return step may still run, its launcher still read it
    item_r = ITEM % N[0]
    clone_r = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item_r + ".det")
    os.makedirs(clone_r)
    unit_r = DH.unit_name("BENCH", item_r, now - 600)
    DH.write_record({"unit": unit_r, "seat": "BENCH", "item": item_r, "clone": clone_r, "clone_how": "made " + clone_r,
                     "model": "opus", "at": now - 1200, "state": os.environ["RM_DISPATCHER_STATE"], "status": "finished",
                     "result": "success (exited 0)", "ended": now - 600, "out": os.path.join(TMP, unit_r + ".out.json"),
                     "err": os.path.join(TMP, unit_r + ".err")})
    rc, text = DH.return_all(runner=runner, evictor=evictor, busy=lambda c: False, now=now)
    check("a-return-that-never-ran-is-swept: return --all gives back the clone of a run that ended two hours ago",
          not os.path.exists(clone) and (DH.read_record(unit) or {}).get("returned"), text)
    check("a-return-that-never-ran-is-swept: return --all leaves the clone of a run that ended ten minutes ago",
          os.path.isdir(clone_r) and not (DH.read_record(unit_r) or {}).get("returned"), text)
    sd = os.path.join(os.path.dirname(HERE), "Utils", "systemd")

    import time_budget as TB

    def text(name):     # the folder file, or with --at REV the file as that commit held it (the class guard's replay)
        if not AT:
            return open(os.path.join(sd, name)).read()
        r = subprocess.run(["git", "-C", HERE, "show", "%s:src/RimMandrake/Utils/systemd/%s" % (AT, name)],
                           capture_output=True, text=True, timeout=TB.CALL_S)
        if r.returncode:
            raise OSError("%s has no %s" % (AT, name))
        return r.stdout
    try:
        svc = text("rm-clone-return.service")
        tmr = text("rm-clone-return.timer")
        import json
        clocks = json.loads(text("ops_clocks.json"))["clocks"]
    except (OSError, ValueError, KeyError) as e:
        svc, tmr, clocks = "", "", {"error": str(e)}
    ex = [ln for ln in svc.splitlines() if ln.startswith("ExecStart=")]
    check("a-return-that-never-ran-is-swept: the clock rm-clone-return runs return --all from the dispatch deploy, hourly",
          len(ex) == 1 and ex[0].endswith("/home/mandrake/rm/dispatch/src/RimMandrake/rimflow/detached_helper.py return --all")
          and "OnUnitInactiveSec=1h" in tmr and clocks.get("rm-clone-return") == "rm-clone-return.timer",
          "%s | %s | %s" % (ex, tmr.strip()[-60:], clocks.get("rm-clone-return", clocks.get("error"))))


def t_a_run_whose_finish_never_ran_is_swept():
    """A run recorded running whose unit is gone (its finish step never ran: SteveDesktop clone
    RIMMANDRAKE_STEADY_FIRST_PASS_CALIBRATION_SELFTEST_READS_REAL_PICTURES.det stood 31 h, 2026-11-28) is finished, then
    returned, by `return --all`. A young one, a live one and one whose unit systemd cannot read are left; SteveDesktop,
    which launches its own runs and has no dispatch deploy, runs the clock too."""
    now = time.time()
    made = {}
    for key, age in (("dead", 7200), ("young", 600), ("live", 7200), ("blind", 7200), ("unfinishable", 7200),
                     ("silent", 7200), ("remote", 7200)):
        N[0] += 1
        item = ITEM % N[0]
        clone = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det")
        os.makedirs(clone)
        unit = DH.unit_name("BENCH", item, now - age)
        rec = {"unit": unit, "seat": "BENCH", "item": item, "clone": clone, "clone_how": "made " + clone,
               "model": "opus", "at": now - age, "state": os.environ["RM_DISPATCHER_STATE"],
               "status": "running", "out": os.path.join(TMP, unit + ".out.json"), "err": os.path.join(TMP, unit + ".err")}
        if key == "remote":     # a run on another host (run_host.py): this machine's systemd never judges its unit
            rec["host"] = "SteveDesktop"
        DH.write_record(rec)
        made[key] = (unit, clone)
    state_of = {made["live"][0]: "active", made["blind"][0]: None}

    def sysd(argv, **kw):       # systemctl --user show: a dead unit reads inactive, a blind one answers nothing
        r = R()
        if argv[:3] == ["systemctl", "--user", "show"]:
            s = state_of.get(argv[-1], "inactive")
            r.returncode, r.stdout = (0, s + "\n") if s else (1, "")
        return r
    finished = []

    def finisher(unit):         # the finish step, as `detached_helper.py finish --unit` writes the record
        finished.append(unit)
        if unit == made["unfinishable"][0]:
            return 1, "finish exit 1: it broke"
        if unit == made["silent"][0]:     # exits 0 but records nothing: the record, not the exit code, decides
            return 0, "finish exit 0"
        rec = DH.read_record(unit)
        rec.update(status="finished", ended=now, result="killed: its unit died with no result JSON")
        DH.write_record(rec)
        return 0, "finish exit 0"
    rc, text = DH.return_all(runner=sysd, evictor=evictor, busy=lambda c: False, now=now, finisher=finisher)
    u, c = made["dead"]
    check("a-run-whose-finish-never-ran-is-swept: return --all finishes the dead run, then gives its clone back",
          u in finished and not os.path.exists(c) and (DH.read_record(u) or {}).get("returned")
          and (DH.read_record(u) or {}).get("status") == "finished", text)
    left = [k for k in ("young", "live", "blind", "remote") if not os.path.isdir(made[k][1]) or made[k][0] in finished]
    check("a-run-whose-finish-never-ran-is-swept: a young, a live, an unreadable unit and a run on another host are "
          "neither finished nor returned", not left, "%s | %s" % (left, text))
    check("a-run-whose-finish-never-ran-is-swept: an unreadable unit is said as could not look",
          "could not look" in text and made["blind"][0] in text, text)
    u, c = made["unfinishable"]
    check("a-run-whose-finish-never-ran-is-swept: a finish that fails keeps the clone, is said, and the sweep exits 1",
          os.path.isdir(c) and rc == 1 and u in text and "it broke" in text, "rc=%s %s" % (rc, text))
    u, c = made["silent"]
    check("a-run-whose-finish-never-ran-is-swept: a finish that exits 0 but does not record the run finished keeps the "
          "clone, is said, and the sweep exits 1", os.path.isdir(c) and rc == 1 and ("KEPT " + u) in text,
          "rc=%s %s" % (rc, text))
    argv = DH.finish_argv("rm-detached-x")
    check("a-run-whose-finish-never-ran-is-swept: the sweep's own finish is detached_helper.py finish --unit",
          argv[1:] == [os.path.join(HERE, "detached_helper.py"), "finish", "--unit", "rm-detached-x"], argv)
    sd = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "infrastructure", "stevedesktop",
                      "clone_return")
    try:
        svc = open(os.path.join(sd, "rm-clone-return.service")).read()
        tmr = open(os.path.join(sd, "rm-clone-return.timer")).read()
        ins = open(os.path.join(sd, "install.sh")).read()
    except OSError as e:
        svc, tmr, ins = "", "", str(e)
    ex = [ln for ln in svc.splitlines() if ln.startswith("ExecStart=")]
    check("a-run-whose-finish-never-ran-is-swept: SteveDesktop runs the clock hourly from its runner clone",
          len(ex) == 1 and "%h/rm/runner/src/RimMandrake/rimflow/detached_helper.py return --all" in ex[0]
          and "OnUnitInactiveSec=1h" in tmr and "rm-clone-return.timer" in ins, "%s | %s | %s" % (ex, tmr[-60:], ins[-80:]))


def t_a_borrowed_clones_transcripts_land_and_the_clone_stays():
    """RIMMANDRAKE_LAND_TRANSCRIPTS_OF_BORROWED_CLONE_RUNS_AT_END (2026-12-04): the Ignition builder ran in a clone the
    Conductor gave with --clone; return_clone left it alone before conversations_land.py, six transcripts stayed
    untracked, and disk.pool_breach rang for a stranded clone after an idle hour. Real git: a bare origin, a borrowed
    clone outside the pool with one untracked transcript, a tracked edit and an untracked file of another run. The return
    lands the transcript on origin/main and moves nothing in the clone: HEAD, index, status, no stash; the clone is not
    returned, bundled or deleted. A borrowed clone that a process works in gets no step at all."""
    utils = os.path.join(os.path.dirname(HERE), "Utils")
    base = os.path.join(TMP, "borrowed")
    os.makedirs(base)

    def git(c, *a):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=c, check=True,
                              capture_output=True, text=True).stdout
    origin = os.path.join(base, "o.git")
    git(base, "init", "-q", "--bare", "-b", "main", origin)
    seed = os.path.join(base, "seed")
    git(base, "clone", "-q", origin, seed)
    os.makedirs(os.path.join(seed, "src", "RimMandrake", "Utils"))
    for f in ("conversations_land.py", "land.sh", "seat_sync.py"):     # seat_sync: what LAND_SYNC=0 must keep from running
        shutil.copy2(os.path.join(utils, f), os.path.join(seed, "src", "RimMandrake", "Utils", f))
    with open(os.path.join(seed, "work.txt"), "w") as f:
        f.write("base\n")
    git(seed, "add", "-A")
    git(seed, "commit", "-qm", "base")
    git(seed, "push", "-q", "origin", "HEAD:main")
    rel = "conversations/2026-12-04-borrowed-run.md"

    def borrowed(name, busy_too=False):
        N[0] += 1
        item = ITEM % N[0]
        c = os.path.join(base, "scratch", "BENCH", name)
        git(base, "clone", "-q", origin, c)
        git(c, "config", "user.name", "t")
        git(c, "config", "user.email", "t@t")
        os.makedirs(os.path.join(c, "conversations"), exist_ok=True)
        with open(os.path.join(c, rel), "w") as f:
            f.write("# a transcript of %s\n" % name)
        with open(os.path.join(c, "work.txt"), "a") as f:
            f.write("another run's edit, not committed\n")
        with open(os.path.join(c, "other_run.txt"), "w") as f:
            f.write("another run's new file\n")
        now = time.time()
        unit = DH.unit_name("BENCH", item, now)
        DH.write_record({"unit": unit, "seat": "BENCH", "item": item, "clone": c, "clone_how": "given " + c,
                         "model": "opus", "at": now - 30, "state": os.environ["RM_DISPATCHER_STATE"],
                         "status": "finished", "result": "success (exited 0)", "ended": now,
                         "out": os.path.join(TMP, unit + ".out.json"), "err": os.path.join(TMP, unit + ".err")})
        return unit, c

    def shape(c):
        return (git(c, "rev-parse", "HEAD"), git(c, "status", "--porcelain=v1", "--untracked-files=all"),
                git(c, "stash", "list"), git(c, "ls-files", "-s"))     # the index's content: a stat refresh is no move

    def on_origin():
        r = subprocess.run(["git", "--git-dir", origin, "show", "main:" + rel], capture_output=True, text=True)
        return r.stdout if r.returncode == 0 else None

    calls, seen = [], []

    def rec_runner(argv, **kw):
        calls.append(list(argv))
        return subprocess.run(argv, **kw)

    def rec_evictor(item, clone, before=None):
        seen.append(clone)
        return evictor(item, clone, before)

    def quiet_scan(unit, since=None):
        return [], None
    held = os.environ.pop("RM_ROLE_UNIT", None)     # the return unit carries no run marker (return_argv)
    try:
        unit, c = borrowed("busy_clone")
        before = shape(c)
        rc, text = DH.return_clone(unit, runner=rec_runner, evictor=rec_evictor, busy=lambda x: True, scan=quiet_scan)
        check("a-borrowed-clones-transcripts-land-and-the-clone-stays: a borrowed clone a process works in gets no step",
              calls == [] and seen == [] and on_origin() is None and shape(c) == before and os.path.isdir(c),
              "%s | %s" % (text, calls))
        shutil.rmtree(c)

        unit, c = borrowed("free_clone")
        before = shape(c)
        rc, text = DH.return_clone(unit, runner=rec_runner, evictor=rec_evictor, busy=lambda x: False, scan=quiet_scan)
        rec = DH.read_record(unit) or {}
        check("a-borrowed-clones-transcripts-land-and-the-clone-stays: the transcript is on origin/main",
              rc == 0 and on_origin() == "# a transcript of free_clone\n", "%s | %s" % (text, rec.get("return_steps")))
        check("a-borrowed-clones-transcripts-land-and-the-clone-stays: the clone's HEAD, index, status and stash are as they were",
              shape(c) == before, "%s | %s" % (before[1], shape(c)[1]))
        check("a-borrowed-clones-transcripts-land-and-the-clone-stays: the clone is not returned, bundled or deleted",
              os.path.isdir(c) and seen == [] and not rec.get("returned") and not rec.get("bundle"), text)
        check("a-borrowed-clones-transcripts-land-and-the-clone-stays: the conversations step is the only step",
              [os.path.basename(a[1]) if a[0] == "python3" else a[0] for a in calls] == ["conversations_land.py"], calls)
    finally:
        if held is not None:
            os.environ["RM_ROLE_UNIT"] = held


def main():
    try:
        for t in (t_a_leftover_child_is_ended_and_the_clone_returned, t_the_runs_own_stop_step_is_waited_for_never_killed,
                  t_an_unmarked_process_in_the_clone_keeps_it,
                  t_another_units_marker_is_not_this_runs, t_a_blind_scan_kills_nothing,
                  t_a_child_of_another_users_process_does_not_blind_the_scan,
                  t_a_reused_det_clone_takes_the_seat_identity, t_role_launch_scan_rules_out_zombies,
                  t_a_return_that_never_ran_is_swept, t_a_run_whose_finish_never_ran_is_swept,
                  t_a_borrowed_clones_transcripts_land_and_the_clone_stays):
            try:
                t()
            except Exception as e:  # noqa: BLE001
                import traceback
                traceback.print_exc()
                check(t.__name__ + " raised", False, "%s: %s" % (type(e).__name__, e))
    finally:
        for k in KIDS:
            if k.poll() is None:
                k.kill()
                k.wait()
        shutil.rmtree(TMP, ignore_errors=True)      # the temp pool, records and fake /procs: every run made a new one
    print("selftest_detached_reap: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
