#!/usr/bin/env python3
"""selftest for timers_guard.py (TIMERS_DIAGNOSE_SILENT_MASS_STOP). Fixtures plus ONE throwaway user timer; no live rm-* timer touched.

    python3 src/RimMandrake/Utils/selftest_timers_guard.py
"""
import atexit
import json
import os
import shutil
import subprocess as SP
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
TMP = Path(tempfile.mkdtemp(prefix="selftest_timers_guard_"))
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_OPS_WATCH_DIR"] = str(TMP / "ops")
os.environ["TESTQ_QUEUE"] = str(TMP / "q")
os.environ["RM_TIMER_GUARD_READING"] = str(TMP / "reading")
import timers_guard as TG  # noqa: E402

FAILS = []


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


NOW = 1_800_000_000.0


def main():
    # judge: pure
    units = {"rm-a.timer": "active", "rm-b.timer": "inactive", "testq-c.timer": "inactive", "rm-d.timer": "failed"}
    bad = TG.judge(units, covered=False)
    check(sorted(bad) == ["rm-b.timer", "testq-c.timer"], "inactive enabled timers are the fault (failed is ops_watch's)")
    check(TG.judge({"rm-a.timer": "active"}, False) == {}, "all active: nothing")
    check(TG.judge(units, {"rm-b.timer", "testq-c.timer"}) == {}, "timers covered by a pending restart are tolerated")
    check(sorted(TG.judge(units, {"rm-b.timer"})) == ["testq-c.timer"],
          "a pause of A does NOT hide an unrelated stopped B (the mass-stop hole)")
    mass = TG.judge({"rm-%d.timer" % i: "inactive" for i in range(5)}, False)
    check(len(mass) == 5, "a mass stop (every rm timer inactive, deadman included) is seen")

    # listing parse
    out = "rm-a.timer enabled enabled\nrm-b.timer disabled enabled\ntestq-c.timer enabled enabled\nfoo.timer enabled enabled\n"
    check(TG.enabled_from_listing(out) == ["rm-a.timer", "testq-c.timer"], "only enabled rm-/testq- timers are watched")

    check(TG.enabled_from_listing("rm-r.timer enabled-runtime enabled\n") == ["rm-r.timer"], "enabled-runtime timers are watched too")

    # read_states with a fake systemctl
    def fake(listing, active, pending):
        def run(argv, **kw):
            sub = argv[2]
            if sub == "list-unit-files":
                return SP.CompletedProcess(argv, 0, listing, "")
            if sub == "is-active":
                return SP.CompletedProcess(argv, 3, active.get(argv[3], ""), "")
            return SP.CompletedProcess(argv, 0, pending, "")
        return run
    lst = "rm-a.timer enabled enabled\nrm-b.timer enabled enabled\n"
    TG.pauses_file().parent.mkdir(parents=True, exist_ok=True)
    TG.pauses_file().write_text('{"timer-resume-1.timer": ["rm-a.timer"]}')
    sts, cov = TG.read_states(fake(lst, {"rm-a.timer": "inactive\n", "rm-b.timer": "inactive\n"},
                                   "Wed 2026 1h timer-resume-1.timer timer-resume-1.service\n"))
    check(cov == {"rm-a.timer"} and sorted(TG.judge(sts, cov)) == ["rm-b.timer"], "pending resume covers only its recorded timers")
    sts, cov = TG.read_states(fake(lst, {"rm-a.timer": "inactive", "rm-b.timer": "active"}, ""))
    check(cov == set(), "no pending resume: nothing covered")
    try:
        TG.read_states(fake(lst, {"rm-a.timer": "active"}, ""))
        check(False, "an unanswered is-active must not read as healthy")
    except RuntimeError:
        check(True, "an unanswered is-active raises instead of reading as healthy")

    # guard unit is outside the glob it watches
    check(not TG.WATCH_RE.match(TG.GUARD_NAME + ".timer"), "the guard's own name is outside rm-*/testq-*")
    check(not TG.WATCH_RE.match(TG.RESUME_PREFIX + "x.timer"), "resume timers are outside the watched glob")

    # edge-triggered alarm
    filed = []

    def filer(todo, conf):
        filed.extend(a["name"] for a in todo)
        return {a["name"]: None for a in todo}
    ids = set()
    st = TG.check(NOW, filer, ids, {"rm-b.timer": "inactive", "rm-a.timer": "active"}, False)
    check(len(filed) == 1 and st.get("state") == "OPEN", "stopped timer files exactly one alarm")
    TG.check(NOW + 600, filer, ids, {"rm-b.timer": "inactive"}, False)
    check(len(filed) == 1, "edge-triggered: no second alarm while open")
    TG.check(NOW + 1200, filer, ids, {"rm-b.timer": "active"}, False)
    check(not TG.check(NOW + 1300, None, ids, {"rm-b.timer": "active"}, False), "cleared when timers are active again")

    # a tolerated pause is neither recovery nor a new alarm: the open episode survives it
    f2 = []
    ids2 = set()
    TG.check(NOW + 2000, lambda t, c: (f2.extend(x["name"] for x in t), {x["name"]: None for x in t})[1], ids2, {"rm-b.timer": "inactive"}, set())
    st = TG.check(NOW + 2100, lambda t, c: (f2.append("N"), {})[1], ids2, {"rm-b.timer": "inactive"}, {"rm-b.timer"})
    check(st.get("state") == "OPEN" and f2.count("N") == 0, "pause covering the fault keeps the episode (no 'active again' note)")
    TG.check(NOW + 2200, None, ids2, {"rm-b.timer": "active"}, set())

    # an unrelated held/paused timer staying inactive must NOT prevent a recovered episode from clearing
    f3 = []
    ids3 = set()
    TG.check(NOW + 2300, lambda t, c: (f3.extend(x["name"] for x in t), {x["name"]: None for x in t})[1], ids3,
             {"rm-b.timer": "inactive", "rm-held.timer": "inactive"}, {"rm-held.timer"})
    st = TG.check(NOW + 2400, lambda t, c: (f3.append("N"), {x["name"]: None for x in t})[1], ids3,
                  {"rm-b.timer": "active", "rm-held.timer": "inactive"}, {"rm-held.timer"})
    check(st == {} and f3.count("N") == 1, "recovered episode clears even while another covered timer stays inactive (%s, %s)" % (st, f3))

    # the real id reader, as the unit runs it: every other case hands check() its ids, so a missing reader crashed only live
    TG.state_file().unlink(missing_ok=True)
    st = TG.check(NOW + 3000, None, None, {"rm-b.timer": "inactive"}, False)
    check(st.get("name") and st.get("state") == "PENDING", "ids=None reads the real ledger and mints a name (%s)" % st)
    TG.state_file().unlink(missing_ok=True)
    real_read_states = TG.read_states
    TG.read_states = lambda runner=SP.run: ({"rm-a.timer": "active"}, set())
    try:
        rc = TG.main(["run"])
        rd = json.loads(TG.reading_file().read_text()) if TG.reading_file().exists() else {}
        check(rc == 0 and rd.get("at") and rd.get("state") == "clear",
              "a completed pass leaves its reading (fixture read_states, no live systemctl)")
        TG.reading_file().unlink(missing_ok=True)
        TG.state_file().write_text("{not json", encoding="utf-8")
        rc_bad = TG.main(["run"])
        check(rc_bad == 1 and not TG.reading_file().exists(),
              "an unreadable state file fails main(['run']) (rc=%s) and writes no reading" % rc_bad)
    finally:
        TG.read_states = real_read_states
        TG.state_file().unlink(missing_ok=True)

    # pause helper: arms restart BEFORE stopping, against a throwaway timer
    cmds = []
    TG.pause(["rm-x.timer", "testq-y.timer"], 2, runner=lambda argv, **kw: (cmds.append(argv), SP.CompletedProcess(argv, 0, "", ""))[1])
    kinds = ["run" if a[0] == "systemd-run" else a[2] for a in cmds]
    check(kinds[0] == "run" and "stop" in kinds and kinds.index("stop") > 0, "restart armed before the stop")
    run = cmds[0]
    check(any(x.startswith("--on-calendar=") for x in run) and "start" in run and "rm-x.timer" in run, "restart covers the list")
    for bad_h in (0, -1, float("nan"), float("inf")):
        try:
            TG.pause(["rm-x.timer"], bad_h, runner=lambda *a, **k: SP.CompletedProcess(a, 0, "", ""))
            check(False, "hours %r refused" % bad_h)
        except ValueError:
            check(True, "hours %r refused" % bad_h)
    check(any("rm-x.timer" in v for v in TG.load_pauses().values()), "pause records which timers its restart covers")
    # the art feeder stood paused for three days in December 2026 and no record said why (job_watch.py reads it now)
    cmds.clear()
    TG.pause(["rm-x.timer"], 2, why="Codex is kept for the biome art",
             runner=lambda argv, **kw: (cmds.append(argv), SP.CompletedProcess(argv, 0, "", ""))[1])
    check("--description=paused: Codex is kept for the biome art" in cmds[0], "a pause keeps its reason on the unit that ends it")
    try:
        TG.pause(["foo.service"], 1, runner=lambda *a, **k: SP.CompletedProcess(a, 0, "", ""))
        check(False, "non-timer name refused")
    except ValueError:
        check(True, "non-timer name refused")

    stop_condition()
    concurrent_hold()
    keeps_held_timers_off()
    try:
        available = (shutil.which("systemctl") and shutil.which("systemd-run")
                     and SP.run(["systemctl", "--user", "show", "-p", "Version"],
                                capture_output=True, timeout=10).returncode == 0)
    except (OSError, SP.TimeoutExpired):
        available = False
    if not available:
        print("UNMEASURED: user systemd manager or tools unavailable (live throwaway timer skipped)")
        print("%d failure(s)" % len(FAILS))
        return 1 if FAILS else 0

    name = "testq-selftestthrow-%d" % os.getpid()
    d = Path.home() / ".config/systemd/user"
    d.mkdir(parents=True, exist_ok=True)
    (d / (name + ".service")).write_text("[Service]\nType=oneshot\nExecStart=/bin/true\n")
    (d / (name + ".timer")).write_text("[Timer]\nOnActiveSec=1d\n")
    try:
        SP.run(["systemctl", "--user", "daemon-reload"], timeout=60)
        SP.run(["systemctl", "--user", "start", name + ".timer"], timeout=60)
        t0 = time.time()
        r = TG.pause([name + ".timer"], 0.01)   # 36 s
        st1 = SP.run(["systemctl", "--user", "is-active", name + ".timer"], capture_output=True, text=True).stdout.strip()
        armed = SP.run(["systemctl", "--user", "list-timers", "--all", "--no-legend", TG.RESUME_PREFIX + "*"],
                       capture_output=True, text=True).stdout
        check(st1 == "inactive", "throwaway timer stopped (is %s)" % st1)
        check(r["unit"] in armed, "restart timer %s is pending" % r["unit"])
        # A daemon-reload at +25 s moves an OnActiveSec due time to +61 s; a wall-clock due time stays at +36 s.
        time.sleep(max(0, t0 + 25 - time.time()))
        SP.run(["systemctl", "--user", "daemon-reload"], timeout=60)
        st2 = "inactive"
        while time.time() - t0 < 90 and st2 != "active":
            time.sleep(2)
            st2 = SP.run(["systemctl", "--user", "is-active", name + ".timer"], capture_output=True, text=True).stdout.strip()
        took = time.time() - t0
        check(st2 == "active", "throwaway timer restarted by its own armed resume")
        check(took < 54, "a daemon-reload does not delay the restart (came back at +%.0f s, due +36 s)" % took)
    finally:
        SP.run(["systemctl", "--user", "stop", name + ".timer"], timeout=60)
        for s in (".timer", ".service"):
            (d / (name + s)).unlink(missing_ok=True)
        SP.run(["systemctl", "--user", "daemon-reload"], timeout=60)
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


def concurrent_hold():
    """A new hold must survive a guard pass starting an older timer."""
    from concurrent.futures import ThreadPoolExecutor, TimeoutError

    def ok(argv, **kw):
        return SP.CompletedProcess(argv, 0, "", "")

    conds = {"old": lambda: True, "new": lambda: True}
    TG.hold(["rm-a.timer"], "old", "R", "why", runner=ok, conds=conds)
    conds["old"] = lambda: False
    with ThreadPoolExecutor(max_workers=1) as pool:
        def start(argv, **kw):
            future = pool.submit(TG.hold, ["rm-b.timer"], "new", "R", "why", runner=ok, conds=conds)
            try:
                future.result(timeout=0.5)
            except TimeoutError:
                pass  # the writer waits until resume_due releases the lock
            return ok(argv)

        TG.resume_due(runner=start, conds=conds)
    check(set(TG.load_held()) == {"rm-b.timer"}, "a concurrent hold survives the previous timer's restart")
    conds["new"] = lambda: False
    check(TG.resume_due(runner=ok, conds=conds) == ["rm-b.timer"], "the new timer resumes when its own hold lifts")


def keeps_held_timers_off():
    """keep_held: a timer of the held list stays off while its condition waits, whatever started it (a reboot on
    2026-12-25 started four timers that a plain `systemctl stop` had held since 2026-12-20)."""
    states, waits, calls = {}, {"w": True}, []

    def runner(argv, **kw):
        a = argv[2:]
        if a[0] == "show":
            load, enabled, active = states.get(a[1], ("not-found", "", "inactive"))
            return SP.CompletedProcess(argv, 0, "LoadState=%s\nUnitFileState=%s\nActiveState=%s\n" % (load, enabled, active), "")
        calls.append(a)
        for t in a[2:]:
            states[t] = ("loaded", "disabled", "inactive") if a[0] == "disable" else ("loaded", "enabled", "active")
        return SP.CompletedProcess(argv, 0, "", "")
    conds = {"w": lambda: waits["w"]}
    row = {"until": "w", "per_ruling": "R", "why": "why"}
    TG.held_file().parent.mkdir(parents=True, exist_ok=True)
    TG.held_file().write_text(json.dumps({"rm-k.timer": row, "rm-gone.timer": row}), encoding="utf-8")
    states["rm-k.timer"] = ("loaded", "enabled", "active")
    keep = lambda: TG.keep_held(runner=runner, conds=conds)
    check(keep() == ["rm-k.timer"] and calls[-1] == ["disable", "--now", "rm-k.timer"]
          and "rm-k.timer" in TG.held_covered(conds), "keep_held: a held timer that runs is put off; one this machine lacks is left out")
    n = len(calls)
    check(keep() == [] and len(calls) == n, "keep_held: a timer that is off already costs no act")
    states["rm-k.timer"] = ("loaded", "disabled", "active")
    check(keep() == ["rm-k.timer"], "keep_held: a held timer that something started is put off again")
    waits["w"] = False
    check("rm-k.timer" in TG.resume_due(runner=runner, conds=conds) and keep() == []
          and states["rm-k.timer"][1:] == ("enabled", "active"), "keep_held: the condition ended, so the timer runs and stays on")


def stop_condition():
    """A hold on stop:<kind>:<name> waits while the control store stops it and is started again when the stop lifts;
    an unreadable store covers nothing; a malformed condition is refused (RIMMANDRAKE_RETUNE_CONDUCTOR_AND_MACHINERY_FOR_SOLO_RUNS)."""
    stopped = {"family": "quiet_scan"}

    def blocked(spec):
        if stopped is None:
            raise RuntimeError("store unreadable")
        return "his stop" if spec == stopped else None
    conds = {"finished-mod": lambda: False, "stop:": blocked}
    calls = []

    def runner(args, **kw):
        calls.append(args)
        return SP.CompletedProcess(args, 0, "", "")
    held = TG.held_file()
    held.unlink(missing_ok=True)
    TG.hold(["rm-quiet-scan.timer"], "stop:family:quiet_scan", "R", "why", runner=runner, conds=conds)
    check(calls and calls[-1][-3:] == ["disable", "--now", "rm-quiet-scan.timer"], "stop hold: recorded, then the timer stopped and disabled (a reboot starts an enabled one)")
    check(TG.held_covered(conds) == {"rm-quiet-scan.timer"}, "stop hold: covered while the stop stands")
    check(TG.resume_due(runner=runner, conds=conds) == [], "stop hold: nothing resumes while the stop stands")
    for bad in ("stop:family:", "stop:colour:x", "stop:quiet_scan", "nonsense"):
        try:
            TG.hold(["rm-x.timer"], bad, "R", "why", runner=runner, conds=conds)
            check(False, "stop hold: %r refused" % bad)
        except ValueError:
            check(True, "stop hold: %r refused" % bad)
    try:
        TG.hold(["rm-x.timer"], "stop:family:other", "R", "why", runner=runner, conds=conds)
        check(False, "stop hold: a family with no stop is refused (nothing to hold for)")
    except ValueError:
        check(True, "stop hold: a family with no stop is refused (nothing to hold for)")
    saved, stopped = stopped, None
    check(TG.held_covered(conds) == set(), "stop hold: an unreadable store covers nothing")
    check(TG.resume_due(runner=runner, conds=conds) == [], "stop hold: an unreadable store starts nothing")
    stopped = {}
    got = TG.resume_due(runner=runner, conds=conds)
    check(got == ["rm-quiet-scan.timer"] and calls[-1][-3:] == ["enable", "--now", "rm-quiet-scan.timer"]
          and "rm-quiet-scan.timer" not in TG.load_held(), "stop hold: the stop lifted, the timer starts and the record goes")
    held.unlink(missing_ok=True)
    del saved


if __name__ == "__main__":
    sys.exit(main())
