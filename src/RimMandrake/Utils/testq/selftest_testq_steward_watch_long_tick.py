#!/usr/bin/env python3
"""selftest_testq_steward_watch_long_tick.py - the heartbeat watcher does not call a tick that is still running stale
(STEWARD_FIX_ENDS_ON_GREEN_NOT_RUNNING's guard; work bundle WB-pipeline-test-lane-20261125-192031).

The failure: testq-tick.service writes steward.json once, after its fill loop. On Archmagi a tick ran 23 min on
2026-11-12 (the promise's reading went stale, the item's outage) and runs 6 to 10 min on 2026-11-25. The watcher allowed
STALE_S (5 min) whatever the tick was doing, so it raised STALE_HEARTBEAT, restarted the timer and escalated on almost
every tick (734 STALE_HEARTBEAT lines in steward.jsonl; item STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ).

Promises checked (temp queue, the clock passed in, systemd and the restart stubbed):
  running   steward.json older than STALE_S while the tick service runs, started under TICK_HUNG_S (4 h) ago: no incident, no restart
  stopped   the same age with no tick running: STALE_HEARTBEAT and one restart (the old promise still holds)
  hung      a tick running for over TICK_HUNG_S: stale, as if stopped
  unread    systemd cannot be asked (None): stale, as if stopped (an unread answer excuses nothing)
  crashing  a tick running, but steward.json older than its start by over STALE_S + 65 s: the last tick did not write
            it, so the running tick excuses nothing: stale
  reboot    the machine was off, or steward.json was torn by the crash: the clock starts at the boot, at the last write
            the watcher itself read (t_a_reboot_is_no_stopped_steward), and never at the lane's first day
  durable   schema.dump puts the record's bytes on the disk before the rename (t_dump_syncs_before_the_rename)
Instance replay (`rimflow guard --instance`): `--instance` runs only the `running` case.
"""
import os
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.dirname(HERE))
import time_budget  # noqa: E402
FAILS = []


def check(ok, msg):
    print(("PASS " if ok else "FAIL ") + msg)
    if not ok:
        FAILS.append(msg)


def t_an_already_imported_testq_stops_the_run_before_it_writes():
    """A harness that imports steward (so testq) first leaves QHOME on ITS environment's queue, not the temp one:
    main() then overwrites steward.json and steward_watch.json in that queue."""
    if os.environ.get("RM_STWATCH_SELFTEST_CHILD"):
        return
    with tempfile.TemporaryDirectory(prefix="rf_stwatch_decoy_") as decoy:
        kept = os.path.join(decoy, "steward.json")
        sentinel = '{"sentinel": true}\n'
        with open(kept, "w", encoding="utf-8") as f:
            f.write(sentinel)
        code = ("import sys; sys.path.insert(0, %r); import testq, selftest_testq_steward_watch_long_tick as ST; "
                "sys.exit(ST.main([]))" % HERE)
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=time_budget.CALL_S,
                           env=dict(os.environ, TESTQ_QUEUE=decoy, RM_STWATCH_SELFTEST_CHILD="1"))
        unchanged = os.path.exists(kept) and open(kept, encoding="utf-8").read() == sentinel
        check(unchanged and r.returncode != 0 and "not the temp one" in r.stderr,
              "testq imported first: the run stops and the other queue keeps steward.json (rc %s, unchanged %s)"
              % (r.returncode, unchanged))


def t_a_reboot_is_no_stopped_steward(W, S, T, restarts, now):
    """Two reboots of Archmagi rang as a stopped steward (STEVE_LANE_UNSTICK_STALLED_UNOWNED_STALEHEARTBEAT_CDHWKZ_R3).
    2026-12-15 23:48:59 PST: the last write 442 s old, the boot 181 s ago, its first tick running for 60 s: a 382 s gap that
    the machine was mostly off for. 2026-12-25 18:56:37 PST: the crash tore steward.json, so the watcher aged it from the
    lane's first day: 5210395 s (60 days), and rungs 1 to 3 fired at once."""
    day0 = now - 5210395
    old_inc = {"state": "STALE_HEARTBEAT", "since": W.iso(now - 900),
               "unowned_s": 500, "level": 0, "item": None, "told": None, "restarted": "already"}

    def run(name, want_stale, boot, tick=None, write=None, last_write=None, inc=None):
        """WRITE: seconds since the readable steward.json's write, None = the file is torn (NUL bytes)."""
        restarts.clear()
        wst = {"first_seen": day0, "epoch": now - boot - 60, "incident": inc}
        if last_write is not None:
            wst["last_write"] = now - last_write
        S.dump(wst, T.q("steward_watch.json"))
        if write is None:
            with open(T.q("steward.json"), "wb") as f:
                f.write(b"\0" * 900)
        else:
            S.dump({"epoch": now - write, "written": now - write, "state": "READY", "fault": False}, T.q("steward.json"))
        W.boot_epoch = lambda: now - boot
        W.tick_run_start = lambda: W.NOT_RUNNING if tick is None else now - tick
        n0 = len(open(T.q("steward.jsonl")).readlines()) if os.path.exists(T.q("steward.jsonl")) else 0
        try:
            got, died = W.watch_pass(now=now), None
        except Exception as e:  # noqa: BLE001  the defect under test may be a crash
            got, died = {}, e
        new = open(T.q("steward.jsonl")).read().splitlines()[n0:] if os.path.exists(T.q("steward.jsonl")) else []
        check(died is None and bool(got.get("incident")) == want_stale,
              "reboot, %s -> %s (got %s, died %s)" % (name, "stale" if want_stale else "not stale", got.get("incident"), died))
        return got, "\n".join(new)

    run("2026-12-15: write 442 s old, boot 181 s ago, first tick running", False, 181, tick=60, write=442)
    run("2026-12-25: steward.json torn, boot 228 s ago, first tick running", False, 228, tick=60, last_write=271)
    run("the machine off for a day, the first tick not started yet", False, 100, write=86400)
    run("a long first tick after a day off", False, 1000, tick=880, write=86400)
    run("no tick since a boot 400 s ago", True, 400, write=600)
    run("a tick that dies each time: boot 900 s ago, this tick started 60 s ago", True, 900, tick=60, write=2000)
    got, _ = run("torn with no boot near: the clock runs from the last write the watcher read", True, 900000, last_write=432)
    inc = got.get("incident") or {}
    check(inc.get("unowned_s") == 432, "a torn steward.json is 432 s unowned, not the lane's age: %s" % inc.get("unowned_s"))
    got, log = run("torn, no write on record", True, 400)
    inc = got.get("incident") or {}
    check(inc.get("unowned_s") == 400 and "5210395" not in log and "unknown" in log and got.get("age_s", 0) is None,
          "an unread write time is said to be unknown, never a number: %s %s" % (inc, log[-300:]))
    got, log = run("an open incident is not over because the machine booted", True, 100, write=900, inc=dict(old_inc))
    check("recovered" not in log and (got.get("incident") or {}).get("unowned_s") == 500 and not restarts,
          "no write since the boot: the incident is kept as it is, not recovered: %s %s" % (got.get("incident"), log))
    got, log = run("an open incident ends on a real write", False, 100, write=20, inc=dict(old_inc))
    check('"recovered"' in log, "a write after the boot recovers it: %s" % log)
    run("a boot stamp ahead of the clock is no boot", True, -5000, write=900)


def t_dump_syncs_before_the_rename(S, tmp):
    """The crash of 2026-12-25 came seconds after steward.json's rename: the name was on the disk, the bytes were not."""
    calls, real = [], (os.fsync, os.replace)
    p = os.path.join(tmp, "durable.json")

    def fsync(fd):
        calls.append(("fsync", os.fstat(fd).st_size))
        return real[0](fd)

    def replace(a, b):
        calls.append(("replace", os.path.getsize(a)))
        return real[1](a, b)
    try:
        os.fsync, os.replace = fsync, replace
        S.dump({"a": "x" * 500}, p)
    finally:
        os.fsync, os.replace = real
    size = os.path.getsize(p)
    check(calls == [("fsync", size), ("replace", size)], "schema.dump: every byte synced, then renamed: %s" % calls)


def main(argv):
    only_instance = "--instance" in argv
    tmp = tempfile.mkdtemp(prefix="rf_stwatch_")
    try:
        queue = os.path.join(tmp, "queue")
        os.environ.update(TESTQ_QUEUE=queue, RIMFLOW_LEDGER=os.path.join(tmp, "ledger.jsonl"),
                          RIMFLOW_ITEMS=os.path.join(tmp, "items"), TESTQ_INGEST_PUSH="0",
                          RM_PULSE_STATE=os.path.join(tmp, "pulse"), RM_OPS_WATCH_DIR=os.path.join(tmp, "ops"))
        for d in ("queue", "items", "pulse", "ops"):
            os.makedirs(os.path.join(tmp, d))
        sys.path.insert(0, HERE)
        import schema as S
        import testq as T
        if os.path.realpath(T.QHOME) != os.path.realpath(queue):        # everything below writes to T.QHOME: stop before touching it
            raise SystemExit("selftest stopped: testq was imported first and its queue %s is not the temp one" % T.QHOME)
        import steward as W
        if not only_instance:
            t_an_already_imported_testq_stops_the_run_before_it_writes()
        restarts = []
        W.restart_tick = lambda: restarts.append(1) or "exit 0"
        W.flush_bench = lambda: None
        now = 1795634943.0
        real_boot = getattr(W, "boot_epoch", lambda: None)
        W.boot_epoch = lambda: None         # the real one reads this machine's boot: a fresh boot would excuse a stale case

        def case(name, tick_start, want_stale, age=W.STALE_S + 132):
            restarts.clear()
            S.dump({"first_seen": now - 9000, "epoch": now - 120, "incident": None}, T.q("steward_watch.json"))
            S.dump({"epoch": now - age, "state": "READY", "fault": False}, T.q("steward.json"))
            W.tick_run_start = lambda: tick_start
            try:
                wst, died = W.watch_pass(now=now), None
            except Exception as e:  # noqa: BLE001  the defect under test may be a crash
                wst, died = None, e
            inc = (wst or {}).get("incident")
            stale = bool(inc and inc.get("state") == "STALE_HEARTBEAT")
            incident_ok = stale if want_stale else inc is None
            check(died is None and incident_ok and len(restarts) == int(want_stale),
                  "%s: steward.json %d s old, tick started %s -> %s (incident %s, restarts %d, died %s)" % (
                      name, age, "never" if tick_start is None else "%d s ago" % (now - tick_start),
                      "stale" if want_stale else "not stale", bool(inc), len(restarts), died))

        case("running", now - 400, False)
        if not only_instance:
            case("stopped", W.NOT_RUNNING, True)
            case("hung", now - W.TICK_HUNG_S - 60, True)
            case("unread", None, True)
            # steward.json written long before this tick started: the last tick's steward pass did not write (a step
            # that crashes each tick), so the running tick excuses nothing (polish of the 2026-11-25 read of c87107226a)
            case("crashing", now - 400, True, age=400 + W.STALE_S + 65 + 600)
            with open("/proc/uptime", encoding="ascii") as f:
                up = float(f.read().split()[0])
            got = real_boot()
            check(got is not None and abs(time.time() - up - got) < 30, "boot_epoch reads this machine's boot: %s" % got)
            t_a_reboot_is_no_stopped_steward(W, S, T, restarts, now)
            t_dump_syncs_before_the_rename(S, tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("ALL PASS" if not FAILS else "%d FAILED" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
