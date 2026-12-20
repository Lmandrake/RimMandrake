#!/usr/bin/env python3
"""selftest_testq.py - the queue and dispatch tick (testq.py) against the REAL worker (worker.py) behind a fake ssh.

The fake ssh runs the remote command locally (or exits 255 while a 'down' flag file exists); the worker runs on a
temp TESTQ_HOME with mock phases, as in infrastructure/stevedesktop/selftest_steve_worker.py. Proves: submit and
duplicate submit, priority order, owner_gate / not_before / archmagi held back, one job at a time across ticks,
result fetched and acked, ssh down -> no sends and a timed probe, cancel, supersede, a dead attempt finalized then
retried once (attempt id asked first), a red canary pausing the lane until resume --reason, a game dead
mid-run -> GAME_DIED retried once without a pause, orphan results kept, show within 20 lines, a concurrent tick refused.
"""
import contextlib
import fcntl
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
TESTQ = os.path.join(HERE, "testq.py")
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "bridgetools"))
sys.path.append(os.path.dirname(HERE))
import schema as S  # noqa: E402
import companion_identity as CI  # noqa: E402
import time_budget  # noqa: E402

FAILS = []
FAKE_SSH = r'''
import os, subprocess, sys
if os.path.exists(os.environ["FAKE_SSH_DOWN"]):
    sys.stderr.write("ssh: connect to host: No route to host\n"); sys.exit(255)
with open(os.environ["FAKE_SSH_LOG"], "a") as f:
    f.write(sys.argv[-1] + "\n")
sys.exit(subprocess.run(["bash", "-c", sys.argv[-1]]).returncode)
'''
MOCK = r'''
import json, os, sys, time
_hold, _t0 = os.environ.get("MOCK_HOLD", ""), time.time()
if os.path.exists(_hold):     # held mid-run by the test, which waits for this marker before its second tick
    open(_hold + ".parked", "w").close()
while os.path.exists(_hold) and time.time() - _t0 < 300:     # past two tq timeouts; a dead test's rmtree ends it
    time.sleep(0.05)
name = "Mock_%d" % int(time.time() * 1000000)
summary = {"chains": [{"name": "c1", "components": [{"name": "r1", "verdict": "PASS", "detail": "ok"},
                                                    {"name": "r2", "verdict": "FAIL", "detail": "bad"}]}]}
if os.environ.get("MOCK_MODE") == "canary":
    print("vanilla canary RED")
    summary = {"chains": [{"name": "c1", "components": [{"name": "r1", "verdict": "UNMEASURED",
                                                         "detail": "vanilla canary red"}]}]}
json.dump({"mod": "Mock", "summary": summary}, open(os.path.join(os.environ["TESTQ_SHEET_DIR"], name + ".json"), "w"))
print("sheet Transient/modcheck/%s.html" % name)
'''


def check(ok, msg):
    print(("ok    " if ok else "FAIL  ") + msg)
    if not ok:
        FAILS.append(msg)


def t_bad_selection():
    """submit refuses a row/chain the mod does not declare BEFORE queueing (a bad row id burned a runner slot)."""
    import testq as T
    bad = T.bad_selection("FlowWorks", {"rows": ["T12"]})
    check(bad and "unknown row 'T12'" in bad, "a row id no chain declares is refused: %s" % bad)
    bad = T.bad_selection("FlowWorks", {"chains": ["no_such_chain_zz"]})
    check(bad and "unknown chain" in bad, "a chain name the mod lacks is refused: %s" % bad)
    check(T.bad_selection("FlowWorks", {"rows": ["T12_no_routine_salt"]}) is None, "a real row id passes")
    check(T.bad_selection("Mock", {"rows": ["zz"]}) is None, "a mod modcheck cannot find is not judged here")
    # TESTQ_JOB_PLAN_WIRE_PREVIEW: every selection modcheck would refuse on the worker is refused at submit, and the
    # plan (the rows it will really run, prerequisites included) comes back from the same preview
    bad = T.bad_selection("FlowWorks", {"chains": ["core_offline"]})
    check(bad and "offline" in bad, "an offline-only chain selection is refused before queueing: %s" % bad)
    check(T.unknown_chains(bad) == {"core_offline"}, "the filler reads the offline chain out of that refusal")
    bad, rows = T.preview_plan("FlowWorks", {"rows": ["T12_no_routine_salt"]})
    check(bad is None and rows and rows[-1] == "T12_no_routine_salt" and len(rows) > 1,
          "the plan is modcheck's: the row plus the prerequisites it runs first: %s" % (rows and len(rows)))
    check(T.preview_plan("Mock", {"rows": ["zz"]}) == (None, None), "no mod folder: no refusal and no plan")

    def rec(mod, start, fin, n, outcome="DONE"):
        return {"job": {"mod": mod}, "result": {"outcome": outcome, "started": start, "finished": fin,
                                                 "rows": [{"verdict": "PASS"}] * n + [{"verdict": "NOT_RUN"}] * 5}}
    recs = [rec("FlowWorks", "2026-10-01T00:00:00Z", "2026-10-01T00:10:00Z", 10),     # 60 s/row
            rec("FlowWorks", "2026-10-02T00:00:00Z", "2026-10-02T00:20:00Z", 10),     # 120 s/row
            rec("FlowWorks", "2026-10-03T00:00:00Z", "2026-10-03T00:15:00Z", 10),     # 90 s/row
            rec("FlowWorks", "2026-10-04T00:00:00Z", "2026-10-04T09:00:00Z", 1, "INVALID"),
            rec("Else", "2026-10-04T00:00:00Z", "2026-10-04T09:00:00Z", 1)]
    check(T.row_seconds("FlowWorks", recs) == 90, "estimate: median s per executed row over DONE jobs of the mod "
          "(NOT_RUN rows, other outcomes and mods ignored): %s" % T.row_seconds("FlowWorks", recs))
    check(T.row_seconds("Nothing", recs) is None, "no history: no estimate")
    tmp = tempfile.mkdtemp(prefix="rf_testq_plan_")
    try:
        os.makedirs(os.path.join(tmp, "done"))
        json.dump(dict(recs[0], job={"mod": "FlowWorks", "id": "Jx"}), open(os.path.join(tmp, "done", "Jx.json"), "w"))
        r = subprocess.run([sys.executable, TESTQ, "submit", "FlowWorks", "--rows", "T12_no_routine_salt", "--purpose",
                            "fix", "--by", "BENCH", "--sha", "abc1234", "--no-sha-check"],
                           env=dict(os.environ, TESTQ_QUEUE=tmp), capture_output=True, text=True, timeout=120)
        try:
            out = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            out = {"raw": r.stdout + r.stderr}
        n = len(rows or [])
        check(out.get("state") == "pending" and out.get("planned_rows") == n and out.get("est_s") == 60 * n,
              "submit reports modcheck's plan and an estimate (%d rows x 60 s): %s" % (n, out))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_driver_sizing():
    """TESTQ_SIZING_FIX_DRIVER_BUDGET_FROM_PLAN: a default targeted thirst job must give its drivers room. The worker
    hands the drivers half the job timeout and modcheck never starts a driver whose timeout_s exceeds the budget left
    (06c8d1e10d), so a 2700 s job SKIPPED_BUDGET thirst_live on every targeted thirst fix job. End to end: submit, the
    REAL worker's budget for the job's timeout, the REAL drivers.run over the FlowWorks table on a clock where every
    driver runs its full timeout and the map recovery between them takes 100 s: nothing may be skipped."""
    import importlib.util
    tmp = tempfile.mkdtemp(prefix="rf_testq_size_")
    try:
        r = subprocess.run([sys.executable, TESTQ, "submit", "FlowWorks", "--rows", "T15_slime_effects", "--purpose",
                            "fix", "--by", "BENCH", "--sha", "abc1234", "--no-sha-check"],
                           env=dict(os.environ, TESTQ_QUEUE=tmp), capture_output=True, text=True, timeout=120)
        try:
            out = json.loads(r.stdout.strip().splitlines()[-1])
        except (ValueError, IndexError):
            out = {"raw": (r.stdout + r.stderr)[-400:]}
        jobs = glob.glob(os.path.join(tmp, "pending", "*.json"))
        job = json.load(open(jobs[0])) if jobs else {}
        check(out.get("drivers") == ["thirst_live", "sprinkler_live"] and out.get("driver_need_s"),
              "submit reports the drivers the plan starts and what they need: %s" % out)
        wp = os.path.join(REPO, "infrastructure", "stevedesktop", "worker.py")
        spec = importlib.util.spec_from_file_location("steve_worker_sizing_probe", wp)
        w = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(w)
        exp = w.driver_budget_export(job.get("timeout_s", 2700))
        budget = int(exp.split("MODCHECK_DRIVERS_BUDGET_S=")[1].split()[0])
        for d in (os.path.join(HERE, ".."), os.path.join(HERE, "..", "modcheck")):   # validation.py: `from modcheck`
            if d not in sys.path:
                sys.path.insert(0, d)
        import drivers as D
        fws = importlib.util.spec_from_file_location("testq_sizing_fw", os.path.join(REPO, "src", "RimMandrake",
                                                                                     "FlowWorks", "validation.py"))
        fw = importlib.util.module_from_spec(fws)
        fws.loader.exec_module(fw)
        clock = [0.0]

        class _T(object):
            @staticmethod
            def monotonic():
                return clock[0]

        def full_timeout(argv, cwd, timeout_s):
            clock[0] += timeout_s
            return None, "killed"

        def after(rec):
            clock[0] += 100

        saved_t, saved_env = D.time, os.environ.get(D.ENV)
        D.time, os.environ[D.ENV] = _T, "1"
        try:
            recs = D.run(fw.suite, "/m", ["thirst"], budget_s=budget, _call_fn=full_timeout, after=after,
                         log=open(os.devnull, "w"))
        finally:
            D.time = saved_t
            if saved_env is None:
                os.environ.pop(D.ENV, None)
            else:
                os.environ[D.ENV] = saved_env
        check(recs and all(x["status"] != "SKIPPED_BUDGET" for x in recs),
              "a default targeted thirst job (timeout %s, driver budget %d s) starts every driver even when each runs "
              "its whole timeout: %s" % (job.get("timeout_s"), budget, [(x["driver"], x["status"]) for x in recs]))
        T = __import__("testq")
        t, need, warn = T.sized_timeout(2700, [])
        check((t, need, warn) == (2700, 0, None), "no drivers planned: the asked timeout stands: %s" % ((t, need, warn),))
        t, need, warn = T.sized_timeout(14400, [{"name": "x", "timeout_s": 9000}])
        check(t == 14400 and warn and "SKIPPED_BUDGET" in warn, "drivers past the worker's cap: warned, not hidden")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_hang_guard_timeout():
    """RIMMANDRAKE_RAISE_LANE_JOB_TIMEOUT_THAT_KILLED_A_LIVE_RUN_TWICE: J20261124T190317Z-6b7bd8 (est_s 2305) was
    submitted with --timeout 2700 and killed twice as a HANG while its rows still landed. The run timeout is a hang
    guard: at least HANG_GUARD_X times the submit estimate (capped at the schema's 12 h)."""
    import testq as T
    check(T.hang_guard_timeout(2700, 2305) >= 10 * 2305, "est_s 2305 gets a timeout of at least 10x: %s"
          % T.hang_guard_timeout(2700, 2305))
    check(T.hang_guard_timeout(2700, None) == 2700, "no estimate: the asked timeout stands")
    check(T.hang_guard_timeout(30000, 100) == 30000, "an asked timeout above the floor stands")
    check(T.hang_guard_timeout(2700, 9000) == 12 * 3600, "capped at the schema's 12 h")


def t_cancel_acts_on_the_state_seen():
    """2026-11-24 J20261125T002549Z-4f27ce: cancel of a PENDING job waited for the tick lock, the tick sent the job
    meanwhile, and cancel then stopped it running. Cancel acts on the state the caller saw: a pending job sent
    meanwhile is refused, naming the new state, unless --running."""
    import argparse
    import testq as T
    tmp = tempfile.mkdtemp(prefix="rf_cancel_")
    saved = (T.QHOME, T.under_tick_lock, T.worker_for)
    stops = []
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        jid = "J20990101T000000Z-cafe01"
        T.S.dump({"id": jid}, T.q("pending", jid + ".json"))

        def tick_sends_it(fn):          # the tick wins the lock and moves the job to running/ first
            if os.path.exists(T.q("pending", jid + ".json")):
                os.remove(T.q("pending", jid + ".json"))
            T.S.dump({"job": {"id": jid}, "attempt": jid + ".a1", "host": T.STEVE}, T.q("running", jid + ".json"))
            return fn()
        T.under_tick_lock = tick_sends_it
        T.worker_for = lambda host: (lambda argv: stops.append(argv))
        rc = T.cmd_cancel(argparse.Namespace(job=jid, reason="selftest", running=False))
        rec = T.read_json(T.q("running", jid + ".json")) or {}
        check(rc == 2 and not stops and not rec.get("cancel"),
              "a pending job sent meanwhile is not stopped by a plain cancel: rc=%s stops=%s" % (rc, stops))
        rc = T.cmd_cancel(argparse.Namespace(job=jid, reason="selftest", running=True))
        check(rc == 0 and stops, "--running stops it: rc=%s stops=%s" % (rc, stops))
    finally:
        T.QHOME, T.under_tick_lock, T.worker_for = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_sweep_split():
    """TESTQ_SWEEP_FIX_DRIVERS_OVER_CAP: a full sweep whose drivers need more than the worker's driver cap is queued as
    chain-group jobs that each fit, and together start every driver (none is SKIPPED_BUDGET)."""
    import testq as T
    d = [{"name": n, "timeout_s": t} for n, t in (("a", 3000), ("b", 3000), ("c", 3000), ("d", 3000))]
    dc = {"a": ["c1"], "b": ["c2", "c3"], "c": ["c3"], "d": ["c4"]}
    g = T.split_sweep(d, dc, ["c1", "c2", "c3", "c4", "c5"], cap_s=7200)
    check(len(g) == 2 and sorted(sum(g, [])) == ["c1", "c2", "c3", "c4", "c5"], "split covers every chain once: %s" % g)
    check(any({"c2", "c3"} <= set(x) for x in g), "drivers sharing a chain stay in one job: %s" % g)
    check(T.split_sweep(d[:2], dc, ["c1", "c2"], cap_s=7200) == [["c1", "c2"]], "when it all fits, one job")
    # TESTQ_SWEEP_FIX_EMPTY_BOX_SHIPPED: a driver whose only chains already hold a verdict (not in todo) makes no job.
    g = T.split_sweep(d, dc, ["c1", "c2", "c3"], cap_s=3200)
    check(all(g) and sorted(sum(g, [])) == ["c1", "c2", "c3"], "a stopped driver's bin yields no empty group: %s" % g)
    g = T.split_sweep(d, {"a": ["c1"], "b": ["c2"], "c": ["c3"], "d": ["c4"]}, ["c1", "c2"], cap_s=7200)
    check(g == [["c1", "c2"]], "drivers serving only settled chains cost nothing: %s" % g)
    tmp = tempfile.mkdtemp(prefix="rf_testq_split_")
    try:
        r = subprocess.run([sys.executable, TESTQ, "sweep", "FlowWorks", "--by", "BENCH"],
                           env=dict(os.environ, TESTQ_QUEUE=tmp, RIMFLOW_LEDGER=os.path.join(tmp, "none.jsonl")),
                           capture_output=True, text=True, timeout=240)     # no ledger: nothing routed to a Test Pilot
        jobs = [json.load(open(p)) for p in glob.glob(os.path.join(tmp, "pending", "*.json"))]
        check(len(jobs) >= 2 and all(j["purpose"] == "sweep" and j["selector"].get("chains") for j in jobs),
              "the FlowWorks sweep is queued as chain-group jobs: %s %s" % (len(jobs), (r.stdout + r.stderr)[-300:]))
        names = []
        for j in jobs:
            pv = T.preview("FlowWorks", {"chains": j["selector"]["chains"]})
            need = sum(x["timeout_s"] + T.DRIVER_SLACK_S for x in pv["drivers"])
            check(need <= T.WORKER_DRIVER_CAP_S and j["timeout_s"] >= need * T.WORKER_DRIVER_SHARE,
                  "each sweep job's drivers fit the worker cap: need %d s, timeout %s" % (need, j["timeout_s"]))
            names += [x["name"] for x in pv["drivers"]]
        full = T.preview("FlowWorks", {"full": True})
        check(sorted(names) == sorted(x["name"] for x in full["drivers"]),
              "together the jobs start every driver of the full sweep: %s" % sorted(names))
        n0 = len(glob.glob(os.path.join(tmp, "pending", "*.json")))
        subprocess.run([sys.executable, TESTQ, "sweep", "FlowWorks", "--by", "BENCH"],
                       env=dict(os.environ, TESTQ_QUEUE=tmp, RIMFLOW_LEDGER=os.path.join(tmp, "none.jsonl")),
                       capture_output=True, text=True, timeout=240)
        check(len(glob.glob(os.path.join(tmp, "pending", "*.json"))) == n0, "a second sweep the same day queues nothing")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def t_fill_policy():
    """The filler's pick and day budget (TESTQ_FILL_CAP_SCALE_AND_SKIP_DRY), offline over hand-made done records."""
    import testq as T

    def rec(fin, rows, start=None, by="BENCH.filler", mod="Mock"):
        return {"finished": fin, "job": {"mod": mod, "requested_by": by, "submitted": fin, "id": "J" + fin},
                "result": {"started": start or fin, "finished": fin,
                           "rows": [dict(chain=c, row=r, verdict=v) for c, r, v in rows]}}
    hold = "<site hold, before any component>"
    recs = [rec("2026-10-20T00:00:00Z", [("dry", "a", "UNMEASURED"), ("good", "g", "PASS"), ("void", hold, "UNMEASURED")]),
            rec("2026-10-21T00:00:00Z", [("dry", "a", "UNMEASURED"), ("dry", "b", "NOT_RUN"), ("void", hold, "UNMEASURED"),
                                         ("once", "o", "UNMEASURED")]),
            rec("2026-10-10T00:00:00Z", [("old_dry", "x", "UNMEASURED")]),
            rec("2026-10-09T00:00:00Z", [("old_dry", "x", "UNMEASURED")]),
            rec("2026-10-22T00:00:00Z", [("other", "z", "PASS")], mod="Else")]
    h = T.chain_history("Mock", recs)
    check(set(h) == {"dry", "good", "void", "once", "old_dry"}, "chain_history: only MOD's chains: %s" % sorted(h))
    check([k for _, k in h["void"]] == ["void", "void"], "a run whose only row is the site hold is VOID for that chain")
    ages = T.ages_of(h)
    check(ages["void"] == 0, "a VOID run does not make a chain fresh (site never held): %s" % ages["void"])
    now = T.S.parse_ts("2026-10-22T00:00:00Z")
    check(T.is_dry(h["dry"], now), "a chain whose last 2 runs were all UNMEASURED is DRY")
    check(not T.is_dry(h["once"], now), "one UNMEASURED run is not yet dry")
    check(not T.is_dry(h["old_dry"], now), "a dry chain is re-tried once its last run is older than the retry window")
    check(not T.is_dry(h["void"], now), "VOID runs (site hold only) never make a chain DRY")
    # a-dry-chain-is-read-from-done-runs-only: a run that was killed read nothing, whatever rows it left behind
    killed = [rec("2026-10-20T00:00:00Z", [("kd", "a", "UNMEASURED")]), rec("2026-10-21T00:00:00Z", [("kd", "a", "UNMEASURED")])]
    for d, (o, c) in zip(killed, (("INTERRUPTED", "CRASH"), ("INVALID", "GAME_DIED"))):
        d["result"].update(outcome=o, cause=c)
    kh = T.chain_history("Mock", killed)["kd"]
    check([k for _, k in kh] == ["void", "void"] and not T.is_dry(kh, now),
          "a-dry-chain-is-read-from-done-runs-only: killed runs never make a chain DRY: %s" % kh)
    for d in killed:
        d["result"].update(outcome="DONE", cause=None)
    check(T.is_dry(T.chain_history("Mock", killed)["kd"], now),
          "a-dry-chain-is-read-from-done-runs-only: the same rows from DONE runs still do")
    today = [rec("2026-10-22T01:00:00Z", [], start="2026-10-22T00:56:00Z"),
             rec("2026-10-22T02:00:00Z", [], start="2026-10-22T01:50:00Z")]
    check(T.fill_spent_s(today) == 840, "lane time spent = sum of today's filler walls: %s" % T.fill_spent_s(today))
    check(not hasattr(T, "FILL_DAY_S") and T.fill_cap() >= 100,
          "no lane-time day budget (FILL_NO_DANGERLESS_DAY_BUDGET); the job count ceiling only a backstop (>= 100): %s"
          % T.fill_cap())


def t_fill_drops_unknown_chains():
    """A chain the history holds but modcheck no longer declares (renamed/removed) is forever the stalest; submit
    refuses it, so the filler must drop it and fill with real chains, or Steve idles every tick for good."""
    import testq as T
    check(T.unknown_chains("unknown chain(s) for FlowWorks: a_zz, b_zz; chains are: c, d") == {"a_zz", "b_zz"},
          "unknown_chains reads modcheck's refusal")
    check(T.unknown_chains("unknown row 'T12'") == set(), "a row refusal names no chain")
    import gaps
    tmp = tempfile.mkdtemp(prefix="rf_testq_fill_")
    saved = (T.QHOME, T.cmd_submit, gaps.probe, gaps.owed_items)
    sent = []
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        for i, (fin, chain) in enumerate((("2026-01-01T00:00:00Z", "renamed_away_zz"),
                                          ("2026-05-01T00:00:00Z", "core_offline"),
                                          ("2026-10-01T00:00:00Z", "thirst"))):
            jid = "JFILL%d" % i
            with open(os.path.join(tmp, "done", jid + ".json"), "w") as fh:
                json.dump({"finished": fin, "job": {"id": jid, "mod": "FlowWorks", "submitted": fin,
                                                    "requested_by": "someone"},
                           "result": {"outcome": "DONE", "started": fin, "finished": fin,
                                      "rows": [{"chain": chain, "row": "r", "verdict": "PASS"}]}}, fh)
        # modcheck's catalogue as gaps sees it: thirst live, core_offline offline; renamed_away_zz is history only
        gaps.probe = lambda mod, items, since: {"chains": ["thirst", "core_offline"], "offline": ["core_offline"],
                                                "item_chains": {"X_THIRST_OWES_L1": ["thirst"]}, "changed": {}}
        gaps.owed_items = lambda world=None: {}
        T.cmd_submit = lambda sub: sent.append((sub.chains, sub.purpose)) or 0
        import argparse
        rc = T.cmd_fill(argparse.Namespace(mod="FlowWorks", n=1, cap=T.fill_cap()))
        check(rc == 0 and sent == [("thirst", "guard")],
              "fill ranks a history-only chain, drops it when modcheck refuses it, never picks an offline one, and "
              "submits the live chain an item owes (gaps.FILL_RANKS): rc=%s sent=%s" % (rc, sent))
    finally:
        T.QHOME, T.cmd_submit, gaps.probe, gaps.owed_items = saved
        shutil.rmtree(tmp, ignore_errors=True)


def _undeclared_fixture(T, gaps, tmp, hist, item_chains, offline_chains=()):
    """A temp queue for FlowWorks: one PASS done record per chain in HIST (history modcheck may no longer declare), gaps
    faked to the catalogue {thirst live} with ITEM_CHAINS owing live levels, and a modcheck faked to refuse a chain
    that is not live: `unknown chain(s) for FlowWorks: ...` for an undeclared one, `every selected chain of FlowWorks is
    offline (...)` when every selected chain is in OFFLINE_CHAINS. -> the temp restores nothing: the caller restores."""
    T.QHOME = tmp
    T.ensure_dirs()
    for i, chain in enumerate(hist):
        fin, jid = "2026-0%d-01T00:00:00Z" % (i + 1), "JUND%d" % i
        with open(os.path.join(tmp, "done", jid + ".json"), "w") as fh:
            json.dump({"finished": fin, "job": {"id": jid, "mod": "FlowWorks", "submitted": fin,
                                                "requested_by": "someone"},
                       "result": {"outcome": "DONE", "started": fin, "finished": fin,
                                  "rows": [{"chain": chain, "row": "r", "verdict": "PASS"}]}}, fh)
    gaps.probe = lambda mod, items, since: {"chains": ["thirst"], "offline": [], "item_chains": item_chains,
                                            "changed": {}}
    gaps.owed_items = lambda world=None: {}

    def refuse(mod, sel):
        chains = sel.get("chains") or []
        if chains and all(c in offline_chains for c in chains):
            return "every selected chain of %s is offline (%s)" % (mod, ", ".join(chains))
        bad = [c for c in chains if c not in ("thirst",) and c not in offline_chains]
        return "unknown chain(s) for %s: %s; chains are: thirst" % (mod, ", ".join(bad)) if bad else None
    T.bad_selection = refuse


def t_fill_plan_drops_undeclared_chain_like_the_filler():
    """fill_plan is what `fill MOD` would do now (the steward reads it): a chain modcheck no longer declares, or
    declares offline-only, is dropped from the plan before the verdict, as the filler drops it (2026-11-26: the steward
    read pick [proofs] and raised a false IDLE_EMPTY while the filler had said `no longer declares proofs`)."""
    import testq as T
    import gaps
    import argparse
    saved = (T.QHOME, T.cmd_submit, T.bad_selection, T.log, gaps.probe, gaps.owed_items)
    cases = (   # name, history chains, item_chains, offline chains, want verdict is pick, want pick, want gone
        ("only-undeclared", ["renamed_away_zz"], {"X_OWES": ["renamed_away_zz"]}, (), False, [], ["renamed_away_zz"]),
        ("undeclared-and-declared", ["renamed_away_zz"], {"X_OWES_A": ["renamed_away_zz"], "X_OWES_B": ["thirst"]}, (),
         True, ["thirst"], ["renamed_away_zz"]),
        ("all-declared", [], {"X_OWES_B": ["thirst"]}, (), True, ["thirst"], []),
        ("offline-only", ["off_zz"], {"X_OWES": ["off_zz"]}, ("off_zz",), False, [], ["off_zz"]),
        # the brake canary's n=1 drops one chain a ranking: past the bound the last ranking was returned unchecked, a
        # pick modcheck refuses (fresh reader, 2026-11-26); now the last pick is checked and reads exhausted
        ("four-undeclared-n1", ["gone_a", "gone_b", "gone_c", "gone_d"],
         {"X_OWES_%s" % c: [c] for c in ("gone_a", "gone_b", "gone_c", "gone_d")}, (), False, [],
         ["gone_a", "gone_b", "gone_c"], 1),
    )
    n = 0
    try:
        for name, hist, items, offline, want_pick, want, want_gone, *rest in cases:
            nchains = rest[0] if rest else 4
            tmp = tempfile.mkdtemp(prefix="rf_testq_undecl_")
            try:
                logs = []
                T.log = lambda msg, *a, **k: logs.append(msg)
                _undeclared_fixture(T, gaps, tmp, hist, items, offline)
                p = T.fill_plan("FlowWorks", nchains, T.fill_cap(), now=time.time())
                n += 1
                check((p["verdict"] == "pick") == want_pick and sorted(p.get("pick") or []) == want
                      and p.get("gone") == want_gone,
                      "fill_plan drops an undeclared chain like the filler (%s): verdict=%s pick=%s gone=%s (want pick=%s "
                      "gone=%s)" % (name, p["verdict"], p.get("pick"), p.get("gone"), want, want_gone))
                check(not [m for m in logs if "no longer declares" in m],
                      "fill_plan itself never logs the drop (the steward reads it every heartbeat; %s): %s" % (name, logs))
                logs[:] = []
                sent = []
                T.cmd_submit = lambda sub: sent.append(sub.chains) or 0
                T.cmd_fill(argparse.Namespace(mod="FlowWorks", n=nchains, cap=T.fill_cap()))
                said = [m for m in logs if "no longer declares" in m]
                check(len(said) == (1 if want_gone else 0) and
                      (sorted(sent[0].split(",")) if sent else []) == want,
                      "the filler logs the drop once and queues the plan's pick (%s): logs=%s sent=%s" % (name, said, sent))
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        print("  fill_plan undeclared-chain cases read: %d (limit: plan == filler's action in every case)" % n)
    finally:
        T.QHOME, T.cmd_submit, T.bad_selection, T.log, gaps.probe, gaps.owed_items = saved


def t_fill_no_day_budget():
    """FILL_NO_DANGERLESS_DAY_BUDGET (2026-11-22): the filler runs only when nothing is ready or running (fill_plan's
    `busy`), so it cannot take lane time from fix/sweep work; a lane-time day budget on it guarded no danger and left
    SteveDesktop BRAKED (idle) from 21:14Z on 2026-11-22 at 29,260 s >= 28,800 s. The tick's default `fill`, with a
    10 h filler wall already spent today, still submits."""
    import testq as T
    import gaps
    import argparse
    tmp = tempfile.mkdtemp(prefix="rf_testq_nobudget_")
    saved = (T.QHOME, T.cmd_submit, gaps.probe, gaps.owed_items)
    sent = []
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        now = time.time()
        iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        with open(os.path.join(tmp, "done", "JPASS.json"), "w") as fh:
            json.dump({"finished": "2026-10-01T00:00:00Z", "job": {"id": "JPASS", "mod": "FlowWorks",
                       "submitted": "2026-10-01T00:00:00Z", "requested_by": "someone"},
                       "result": {"outcome": "DONE", "started": "2026-10-01T00:00:00Z",
                                  "finished": "2026-10-01T00:00:00Z",
                                  "rows": [{"chain": "thirst", "row": "r", "verdict": "PASS"}]}}, fh)
        with open(os.path.join(tmp, "done", "JLONG.json"), "w") as fh:   # submitted today, a 10 h filler wall
            json.dump({"finished": iso(now - 30), "job": {"id": "JLONG", "mod": "FlowWorks", "submitted": iso(now - 60),
                       "requested_by": T.FILLER, "purpose": "guard", "canary": True, "lane": "stevedesktop"},
                       "result": {"outcome": "DONE", "started": iso(now - 36000), "finished": iso(now - 30),
                                  "rows": []}}, fh)
        gaps.probe = lambda mod, items, since: {"chains": ["thirst"], "offline": [], "item_chains": {"X_THIRST_OWES_L1": ["thirst"]}, "changed": {}}
        gaps.owed_items = lambda world=None: {}
        T.cmd_submit = lambda sub: sent.append((sub.chains, sub.purpose)) or 0
        ns = argparse.Namespace(mod="FlowWorks", n=1, cap=T.fill_cap())
        spent = T.fill_spent_s([json.load(open(os.path.join(tmp, "done", "JLONG.json")))])
        rc = T.cmd_fill(ns)
        print("  fill after %d s of filler wall today: rc=%s sent=%s (limit: none; cases 1)" % (spent, rc, sent))
        check(spent >= 36000 - 60 and rc == 0 and sent == [("thirst", "guard")],
              "an idle lane takes a filler job whatever lane time filler has spent today: spent=%s rc=%s sent=%s"
              % (spent, rc, sent))
    finally:
        T.QHOME, T.cmd_submit, gaps.probe, gaps.owed_items = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_fill_brake_released_by_proof():
    """Two filler jobs in a row not DONE brake the filler, until ANY job on Steve's lane (a hand submission) comes back
    DONE with its canary on after them: then the lane is proven and the brake is stale (2026-10-26: braked all
    afternoon on two failures from before the fix, though a hand job came back DONE + green canary at 11:45 PDT)."""
    import testq as T
    import gaps
    tmp = tempfile.mkdtemp(prefix="rf_testq_brake_")
    saved = (T.QHOME, gaps.probe, gaps.owed_items)
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        gaps.probe = lambda mod, items, since: {"chains": ["thirst"], "offline": [], "item_chains": {"X_THIRST_OWES_L1": ["thirst"]}, "changed": {}}
        gaps.owed_items = lambda world=None: {}

        def put(jid, fin, by, outcome, canary=True, lane="stevedesktop"):
            with open(os.path.join(tmp, "done", jid + ".json"), "w") as fh:
                json.dump({"finished": fin, "job": {"id": jid, "mod": "FlowWorks", "submitted": fin, "requested_by": by,
                                                    "purpose": "guard", "canary": canary, "lane": lane},
                           "result": {"outcome": outcome, "started": fin, "finished": fin, "rows": []}}, fh)
        put("J1", "2026-10-26T15:21:16Z", T.FILLER, "INVALID")
        put("J2", "2026-10-26T15:33:14Z", T.FILLER, "FAILED")
        now = T.S.parse_ts("2026-10-26T20:00:00Z")
        args = ("FlowWorks", 1, T.fill_cap())
        check(T.fill_plan(*args, now=now)["verdict"] == "brake", "two filler jobs not DONE: brake")
        put("J0", "2026-10-26T15:00:00Z", "BENCH", "DONE")
        check(T.fill_plan(*args, now=now)["verdict"] == "brake", "a DONE job from BEFORE the braking jobs does not release it")
        put("J3", "2026-10-26T18:54:19Z", "BENCH", "DONE", canary=False)
        check(T.fill_plan(*args, now=now)["verdict"] == "brake", "a later DONE job run without its canary does not release it")
        put("J4", "2026-10-26T18:55:00Z", "BENCH", "DONE", lane="archmagi")
        check(T.fill_plan(*args, now=now)["verdict"] == "brake", "a later DONE job on another lane does not release it")
        put("J5", "2026-10-26T18:56:00Z", "BENCH", "DONE")
        p = T.fill_plan(*args, now=now)
        check(p["verdict"] == "pick" and p["pick"] == ["thirst"],
              "a hand-submitted job DONE with its canary after the braking jobs releases the brake: %s" % p["text"])
    finally:
        T.QHOME, gaps.probe, gaps.owed_items = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_fill_brake_stale_companion_out_of_the_window():
    """COMPANION_STAGE_FIX_JOBS_ARRIVE_STALE: 3b04b3 (refused at deploy, stale companion) and aa0482 (one harness crash
    past deploy) braked the lane on one real fault. A stale job leaves the window beside a real fault; two stale in a row
    still brake, or a stager that cannot keep up would let the filler spin."""
    import testq as T
    tmp = tempfile.mkdtemp(prefix="rf_testq_brake_stale_")
    saved = T.QHOME
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        stale = "companion STALE JawaBench.BridgeTools.dll not built from this job's sources"

        def put(jid, fin, outcome, cause="HARNESS", note="", by=T.FILLER):
            with open(os.path.join(tmp, "done", jid + ".json"), "w") as fh:
                json.dump({"finished": fin, "job": {"id": jid, "mod": "FlowWorks", "submitted": fin, "requested_by": by,
                                                    "purpose": "guard", "canary": True, "lane": "stevedesktop"},
                           "result": {"outcome": outcome, "cause": cause, "note": note, "started": fin, "finished": fin,
                                      "rows": []}}, fh)

        def tail():
            t = T.brake_tail(T.filler_jobs())
            return [T.job_of(r)["id"] for r in t] if t else None
        put("Ja", "2026-11-03T01:00:00Z", "INVALID", "DEPLOY", stale)
        put("Jb", "2026-11-03T02:00:00Z", "INVALID", "HARNESS", "modcheck exit 5")
        check(tail() is None, "one stale job and one real fault: no brake: %s" % tail())
        put("Jc", "2026-11-03T03:00:00Z", "INVALID", "HARNESS", "modcheck exit 5")
        check(tail() == ["Jb", "Jc"], "two real faults brake: %s" % tail())
        put("Jd", "2026-11-03T04:00:00Z", "INVALID", "DEPLOY", stale)
        check(tail() == ["Jb", "Jc"], "a stale job after them neither hides nor joins them: %s" % tail())
        put("Je", "2026-11-03T05:00:00Z", "INVALID", "DEPLOY", stale)
        check(tail() == ["Jd", "Je"], "two stale in a row brake by themselves: %s" % tail())
        put("Jf", "2026-11-03T06:00:00Z", "DONE", by="Operations.canary")
        check(tail() is None, "a proof after all of them ends it")
        put("Jg", "2026-11-03T07:00:00Z", "INVALID", "HARNESS", "modcheck exit 5")
        check(tail() is None, "one fault since the proof, with older faults before it, is not two in a row: %s" % tail())
        put("Jh", "2026-11-03T08:00:00Z", "INVALID", "DEPLOY", "sync refused")
        check(tail() == ["Jg", "Jh"], "any other deploy failure counts: %s" % tail())
    finally:
        T.QHOME = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_result_hardening():
    """A tagged-but-malformed result and a non-object worker line are recorded INVALID / skipped, never a crash."""
    import testq as T
    o = T.last_json_object(["[1, 2]"], 0, "[1, 2]")
    check(isinstance(o, dict) and "not an object" in o.get("error", ""), "a JSON list line becomes an error object: %s" % o)
    for line in ("null", '"s"', "7", "oops"):
        check(isinstance(T.last_json_object([line], 0, line), dict), "line %r becomes an object" % line)
    check(T.last_json_object([], 1, "")["error"].startswith("no JSON"), "no line at all is an error object")
    jid = "J20261027T120000Z-abcdef"
    att = jid + ".a1"
    tmp = tempfile.mkdtemp(prefix="rf_testq_hard_")
    saved = (T.QHOME, T.remote)
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        for name, res in (("no outcome", {"schema": S.RESULT_SCHEMA, "job": jid, "attempt": att, "cause": None, "rows": []}),
                          ("no job", {"schema": S.RESULT_SCHEMA}),
                          ("rows not list", {"schema": S.RESULT_SCHEMA, "job": jid, "attempt": att, "outcome": "DONE",
                                             "cause": None, "rows": 3})):
            job = S.make_job("FlowWorks", {"chains": ["core_offline"]}, "fix", "BENCH", "5403169aab")
            job["id"] = jid
            rec = {"job": job, "attempt": att, "attempts": [att]}
            T.move(jid, "running", "running", rec)
            T.remote = lambda args, stdin=None, timeout=180, _r=res: (0, {"state": "done", "attempt": att}
                                                                      if args[0] == "status" else _r)
            try:
                T.reconcile(rec)
                done = T.read_json(T.q("done", jid + ".json")) or {}
                r = done.get("result") or {}
                check(r.get("outcome") == "INVALID" and r.get("cause") == "HARNESS" and "testq.result/1" in r.get("note", ""),
                      "tagged result with %s is recorded INVALID/HARNESS with its reason: %s" % (name, r.get("note")))
            except Exception as ex:     # noqa: BLE001
                check(False, "tagged result with %s crashed collect: %s: %s" % (name, type(ex).__name__, ex))
            for st in ("running", "done"):
                try:
                    os.remove(T.q(st, jid + ".json"))
                except FileNotFoundError:
                    pass
        T.remote = lambda args, stdin=None, timeout=180: (0, T.last_json_object(["[1]"], 0, "[1]"))
        try:
            T.drain_outbox([jid + ".a9"])
            check(not os.listdir(T.q("orphans")), "a non-object worker line is skipped by drain_outbox, not dumped")
        except Exception as ex:     # noqa: BLE001
            check(False, "drain_outbox crashed on a non-object line: %s: %s" % (type(ex).__name__, ex))
    finally:
        T.QHOME, T.remote = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_running_heartbeat():
    """OPS_TESTQ_UNSTICK_ECPK: a job the worker confirms running has its running/ record's mtime bumped each tick,
    so ops_watch's queues.testq.stalled_min does not read a long healthy run (pending behind it) as a stall."""
    import testq as T
    jid = "J20261104T100736Z-d73263"
    att = jid + ".a1"
    tmp = tempfile.mkdtemp(prefix="rf_testq_hb_")
    saved = (T.QHOME, T.remote)
    try:
        T.QHOME = tmp
        T.ensure_dirs()
        job = S.make_job("FlowWorks", {"chains": ["core_offline"]}, "fix", "BENCH", "5403169aab")
        job["id"] = jid
        rec = {"job": job, "attempt": att, "attempts": [att]}
        T.move(jid, "running", "running", rec)
        path = T.q("running", jid + ".json")
        old = time.time() - 3600
        os.utime(path, (old, old))
        T.remote = lambda args, stdin=None, timeout=180: (0, {"state": "running", "attempt": att})
        T.reconcile(rec)
        age = time.time() - os.path.getmtime(path)
        check(age < 60, "a confirmed-running job's record is heartbeated (age after tick %.0f s, was 3600)" % age)
    finally:
        T.QHOME, T.remote = saved
        shutil.rmtree(tmp, ignore_errors=True)


def t_forward_submit():
    """HARNESS_REPAIR_CAUSE_8135787B: `submit` off the dispatcher (no TESTQ_QUEUE of its own) wrote SteveDesktop's local
    queue, which nothing reads, and printed "pending". It must run in the dispatcher's clone over SSH instead, with the
    sha checked here; an unpublished sha is refused before any SSH; a dead SSH says nothing was queued."""
    tmp = tempfile.mkdtemp(prefix="rf_testq_fwd_")
    try:
        log = os.path.join(tmp, "ssh_argv.json")
        fake = os.path.join(tmp, "ssh.py")
        open(fake, "w").write("import json, sys\njson.dump(sys.argv[1:], open(%r, 'w'))\n"
                              "print(json.dumps({'job': 'J20991231T000000Z-abcdef', 'state': 'pending'}))\n"
                              "sys.exit(int(__import__('os').environ.get('FAKE_SSH_RC', '0')))\n" % log)
        head = subprocess.run(["git", "-C", os.path.dirname(os.path.dirname(os.path.dirname(HERE))), "rev-parse",
                               "origin/main"], capture_output=True, text=True).stdout.strip()
        env = {k: v for k, v in os.environ.items() if k not in ("TESTQ_QUEUE", "TESTQ_QUEUE_SSH")}
        env.update(RM_HOST="stevedesktop", TESTQ_SSH="%s %s" % (sys.executable, fake), TESTQ_DISPATCH_CLONE="~/rm/dispatch")
        argv = [sys.executable, TESTQ, "submit", "FlowWorks", "--full", "--purpose", "sweep", "--by", "BENCH", "--sha", head,
                "--retest-why", "a b's"]
        r = subprocess.run(argv, env=env, capture_output=True, text=True, timeout=120)
        sent = json.load(open(log)) if os.path.exists(log) else []
        cmd = sent[-1] if sent else ""
        check(r.returncode == 0 and sent[:1] == ["mandrake@archmagi-wsl"] and cmd.startswith("cd ~/rm/dispatch && ")
              and "TESTQ_QUEUE_SSH= " in cmd and "--no-sha-check" in cmd and "'a b'\"'\"'s'" in cmd
              and "J20991231T000000Z-abcdef" in r.stdout,
              "submit off the dispatcher runs in its clone over SSH, args quoted, sha checked here: rc=%s %s | %s"
              % (r.returncode, sent, (r.stdout + r.stderr)[-300:]))
        check(head in cmd, "the forwarded --sha is the full commit: %s" % cmd[-200:])
        os.remove(log)
        r = subprocess.run(argv[:-4] + ["--sha", "origin/main", "--retest-why", "x"],
                           env=dict(env, TESTQ_DISPATCH_CLONE="~/rm/dispatch dir"), capture_output=True, text=True,
                           timeout=120)
        cmd = (json.load(open(log)) if os.path.exists(log) else [""])[-1]
        check(r.returncode == 0 and "--sha %s " % head in cmd and "origin/main" not in cmd
              and cmd.startswith("cd ~/'rm/dispatch dir' && "),
              "a symbolic --sha is resolved HERE and a clone path with a space is quoted: %s" % cmd[:200])
        os.remove(log)
        r = subprocess.run(argv[:-4] + ["--sha", "0" * 40], env=env, capture_output=True, text=True, timeout=120)
        check(r.returncode == 2 and "not on origin/main" in r.stdout and not os.path.exists(log),
              "an unpublished sha is refused here, before any SSH: rc=%s %s" % (r.returncode, r.stdout[-200:]))
        r = subprocess.run(argv, env=dict(env, FAKE_SSH_RC="255"), capture_output=True, text=True, timeout=120)
        check(r.returncode == 255 and "nothing was queued here" in r.stdout,
              "a dead SSH says nothing was queued: rc=%s %s" % (r.returncode, r.stdout[-200:]))
        if os.path.exists(log):
            os.remove(log)
        q2 = os.path.join(tmp, "q")
        r = subprocess.run(argv + ["--no-sha-check"], env=dict(env, TESTQ_QUEUE=q2, RM_HOST="archmagi"),
                           capture_output=True, text=True, timeout=120)
        check(glob.glob(os.path.join(q2, "pending", "*.json")) and not os.path.exists(log),
              "on the dispatcher (or with a TESTQ_QUEUE) submit stays local: %s" % (r.stdout + r.stderr)[-200:])
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


WAIT_JOB = "J20261123T000000Z-aaaaaa"


@contextlib.contextmanager
def wait_queue():
    import testq as T
    with tempfile.TemporaryDirectory() as tmp, patch.object(T, "QHOME", tmp):
        T.ensure_dirs()
        yield T


def wait_command(T):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        try:
            rc = T.main(["wait", WAIT_JOB, "--timeout", "0"])
        except SystemExit as ex:
            rc = ex.code
    return rc, out.getvalue()


def t_wait_returns_recorded_rows():
    with wait_queue() as T:
        job = {"id": WAIT_JOB}
        rows = [{"chain": "c", "row": "r", "verdict": "FAIL", "detail": "d"}]
        S.dump(job, T.q("pending", WAIT_JOB + ".json"))
        clock = [0]

        def finish_after_sleep(seconds):
            clock[0] += seconds
            T.move(WAIT_JOB, "pending", "done", {"job": job, "result": {"outcome": "DONE", "rows": rows}})

        check(hasattr(T, "wait_for") and T.wait_for(WAIT_JOB, 1, now=lambda: clock[0], sleep=finish_after_sleep)
              == {"state": "done", "outcome": "DONE", "rows": rows, "why": None} and clock[0] == 1,
              "wait wakes on completion and returns the recorded failing row")


def t_wait_times_out_while_pending():
    with wait_queue() as T:
        S.dump({"id": WAIT_JOB}, T.q("pending", WAIT_JOB + ".json"))
        clock = [0]

        def sleep(seconds):
            clock[0] += seconds
            if not 0 < seconds <= 1 or clock[0] > 1.5:
                raise AssertionError("pending wait slept past its deadline: %r" % clock[0])

        got = T.wait_for(WAIT_JOB, 1.5, now=lambda: clock[0], sleep=sleep)
        check(got["state"] == "timeout" and clock[0] == 1.5,
              "a job that stays pending times out at the deadline: %r at %s" % (got, clock[0]))


def t_wait_detects_a_stale_heartbeat():
    with wait_queue() as T:
        path = T.q("running", WAIT_JOB + ".json")
        S.dump({"job": {"id": WAIT_JOB}}, path)
        check(wait_command(T)[0] == 6, "a fresh heartbeat at the deadline reads timeout")
        os.utime(path, (time.time() - 7200,) * 2)
        rc, out = wait_command(T)
        check(rc == 5 and "hung" in out and "heartbeat" in out, "a stale heartbeat reads hung at the deadline")


def t_wait_keeps_waiting_through_a_late_first_heartbeat():
    """RIMMANDRAKE_DRAW_SCRAPPER_JETTIES_HEAVY_BRIDGE_IN_HIS_PICKED_MANNER: the tick that admits a SteveDesktop job is busy
    about 5 min starting it (14:06:56 to 14:11:43, 2026-11-27), so the job's first heartbeat comes late; `testq.py wait`
    read that healthy job as hung twice in one run, long before its deadline. Hung is judged at the waiter's deadline."""
    with wait_queue() as T:
        job = {"id": WAIT_JOB}
        path = T.q("running", WAIT_JOB + ".json")
        S.dump({"job": job}, path)
        os.utime(path, (time.time() - 600,) * 2)     # 10 min without a heartbeat, the job alive
        clock = [0]
        rows = [{"chain": "c", "row": "r", "verdict": "PASS"}]

        def finish_after_sleep(seconds):
            clock[0] += seconds
            T.move(WAIT_JOB, "running", "done", {"job": job, "result": {"outcome": "DONE", "rows": rows}})

        got = T.wait_for(WAIT_JOB, 60, now=None, sleep=finish_after_sleep)
        check(got.get("state") == "done", "a late first heartbeat before the deadline keeps the wait going (got %r)" % (got,))
        os.remove(T.q("done", WAIT_JOB + ".json"))      # a done record wins the scan: each case starts with none
        S.dump({"job": job}, path)
        os.utime(path, (time.time() - 600,) * 2)
        got = T.wait_for(WAIT_JOB, None, sleep=finish_after_sleep)
        check(got.get("state") == "done", "with no deadline, a 10 min silence does not end the wait (got %r)" % (got,))
        os.remove(T.q("done", WAIT_JOB + ".json"))
        S.dump({"job": job}, path)
        os.utime(path, (time.time() - T.HUNG_S - 60,) * 2)
        got = T.wait_for(WAIT_JOB, None, sleep=lambda s: None)
        check(got.get("state") == "hung" and T.HUNG_S >= 10 * 15 * 60,
              "with no deadline, a silence of HUNG_S (10 x the 15 min tick stall on record) reads hung (got %r)" % (got,))


def t_wait_stops_on_unknown_or_cancelled():
    with wait_queue() as T:
        rc, out = wait_command(T)
        check(rc == 4 and "unknown" in out, "an unknown id returns immediately")
        job = {"id": WAIT_JOB}
        path = T.q("cancelled", WAIT_JOB + ".json")
        S.dump({"job": job, "reason": "no longer needed"}, path)
        rc, out = wait_command(T)
        check(rc == 3 and "no longer needed" in out, "pending cancellation returns its reason")
        os.remove(path)
        with patch.object(T, "worker_for"), contextlib.redirect_stdout(io.StringIO()):
            T.finish({"job": job, "host": T.ARCHMAGI, "cancel": True, "cancel_reason": "stop this attempt"},
                     {"attempt": WAIT_JOB + ".a1", "outcome": "INTERRUPTED", "cause": "HARNESS", "rows": []})
        rc, out = wait_command(T)
        check(rc == 3 and "stop this attempt" in out, "a cancelled running job stored in done stays cancelled")


def t_wait_distinguishes_unreadable_empty_and_zero():
    with wait_queue() as T:
        path = T.q("done", WAIT_JOB + ".json")
        S.dump({"result": {"outcome": "DONE"}}, path)
        rc, out = wait_command(T)
        check(rc == 2 and "could not look" in out and "empty" not in out and T.wait_for(WAIT_JOB, 0)["rows"] is None,
              "missing rows read could not look")
        for rows, want in (([], "empty rows"), ([{"chain": "c", "row": "r", "verdict": "PASS"}], "0 non-PASS rows")):
            S.dump({"result": {"outcome": "DONE", "rows": rows}}, path)
            rc, out = wait_command(T)
            check(rc == 0 and want in out and T.wait_for(WAIT_JOB, 0)["rows"] == rows,
                  "wait reports %s distinctly" % want)


def t_wait_prints_a_short_result():
    with wait_queue() as T:
        row = {"chain": "c", "row": "r", "verdict": "FAIL", "detail": "bad\nrow"}
        S.dump({"result": {"outcome": "DONE", "rows": [row] * 50}, "private": "whole record"},
               T.q("done", WAIT_JOB + ".json"))
        rc, out = wait_command(T)
        check(rc == 0 and len(out.splitlines()) < 40 and all(x in out for x in ("DONE", "FAIL", "c/r", "omitted"))
              and "whole record" not in out, "wait prints the outcome and failing rows within 39 lines")


def t_worker_schema_refresh():
    """An older runner admits a new selector after one pull; bad jobs finish and the queue goes on."""
    import testq as T
    with tempfile.TemporaryDirectory(prefix="rf_testq_schema_") as tmp:
        origin, clone, home, queue, trace = (Path(tmp, n) for n in ("origin", "runner", "home", "queue", "git.log"))
        env = {k: v for k, v in os.environ.items() if not k.startswith("TESTQ_")}
        env.update(TESTQ_REPO=str(clone), TESTQ_CLONE=str(clone), TESTQ_HOME=str(home), GIT_TRACE=str(trace),
                   TESTQ_CMD_RESETREPAIR="true", TESTQ_WORKER_HOST="stevedesktop")

        def git(*args):
            return subprocess.run(["git", "-c", "core.hooksPath=/dev/null", "-c", "user.name=t", "-c", "user.email=t@t",
                                   *args], env=env, check=True, capture_output=True, text=True, timeout=30).stdout.strip()

        git("init", "-q", "-b", "main", str(origin))
        files = ("src/RimMandrake/Utils/testq/schema.py", "src/RimMandrake/contracts/models.py",
                 "src/RimMandrake/bridgetools/companion_identity.py")
        for rel in files:
            dst = origin / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(REPO, rel), dst)
        git("-C", str(origin), "add", *files)
        git("-C", str(origin), "commit", "-qm", "old schema")
        git("clone", "-q", str(origin), str(clone))
        schema = origin / files[0]
        schema.write_text(schema.read_text().replace('"full", "proofs", "checks"}', '"full", "proofs", "checks", "new_key"}', 1))
        git("-C", str(origin), "commit", "-qm", "new selector", "--", files[0])
        sha = git("-C", str(origin), "rev-parse", "HEAD")
        driver = ("import sys; sys.path.insert(0, sys.argv.pop(1)); import worker as W; "
                  "W.boot_time = lambda: 2000.0; W.guard_held_by_other = lambda: None; "
                  "W.preflight_job = lambda *a: None; W.spawn = lambda *a: None; sys.exit(W.main())")

        def remote(args, stdin=None):
            r = subprocess.run([sys.executable, "-c", driver, os.path.join(REPO, "infrastructure", "stevedesktop"),
                                *args], input=stdin, env=env, capture_output=True, text=True, timeout=30)
            return r.returncode, T.last_json_object(r.stdout.splitlines(), r.returncode, r.stdout + r.stderr)

        def pulls():
            return trace.read_text().count("built-in: git pull -q --ff-only origin main")

        def job(key, priority=50):
            j = S.make_job("Mock", {"rows": ["r1"]}, "commission", "BENCH", sha, priority=priority)
            if key:
                j["selector"][key] = True
            return j

        lock = clone / ".git/index.lock"
        lock.touch()
        os.utime(lock, (1000, 1000))  # ready_for_pull must clear a pre-boot lock before the schema recovery
        rc, started = remote(["start"], json.dumps(job("new_key")))
        check(rc == 0 and started.get("state") == "started" and started.get("runner_sha") == sha and pulls() == 1,
              "worker admits a new selector after exactly one pull: exit %d, %s" % (
                  rc, (started.get("error") or str(started)).strip().splitlines()[-1]))
        env["TESTQ_HOME"] = str(home / "locked")
        lock.touch()
        before = pulls()
        rc, blocked = remote(["start"], json.dumps(job("bad_key")))
        check(rc == 0 and blocked.get("cause") == "SYNC" and lock.exists() and pulls() == before,
              "schema recovery leaves a live index lock in place and makes no pull: %s" % (blocked.get("cause") or rc))
        lock.unlink()
        env["TESTQ_HOME"] = str(home / "second")
        bad = [job("bad_key", 90), job("bad_key", 80)]
        next_job = job(None)
        with patch.object(T, "QHOME", str(queue)), patch.object(T, "worker_for", return_value=remote):
            T.ensure_dirs()
            for j in bad + [next_job]:
                S.dump(j, T.q("pending", j["id"] + ".json"))
            before = pulls()
            for _ in range(3):
                for rec in T.records("running"):
                    T.reconcile(rec)
                T.admit({})
            finished = [r.get("result", {}) for r in T.records("done")]
            outcomes = sorted((r["job"], r["outcome"], r["cause"]) for r in finished)
            check(outcomes == sorted((j["id"], "REFUSED", "SCHEMA") for j in bad)
                  and all(r["rows"] == [] and r["counts"] == {} for r in finished)
                  and not T.records("pending") and [r["job"] for r in T.records("running")] == [next_job]
                  and pulls() - before == 3,
                  "bad selectors finish REFUSED/SCHEMA once each and the next job starts: done=%s, pending=%d, pulls=%d"
                  % (outcomes, len(T.records("pending")), pulls() - before))


def main():
    import pipeline_admit as PA
    ctrl_tmp = tempfile.mkdtemp(prefix="rf_testq_ctrl_")
    saved_env = {k: os.environ.get(k) for k in ("RM_CONTROL_DB", "RM_UNDER_SELFTEST", "RM_CONTROL_SNAPSHOT")}
    ctrl_db = os.path.join(ctrl_tmp, "control.db")
    PA._control().init(ctrl_db)
    os.environ["RM_CONTROL_DB"] = ctrl_db
    os.environ["RM_UNDER_SELFTEST"] = "1"
    os.environ.pop("RM_CONTROL_SNAPSHOT", None)
    try:
        t_worker_schema_refresh()
        for test in (t_wait_returns_recorded_rows, t_wait_times_out_while_pending, t_wait_detects_a_stale_heartbeat,
                     t_wait_keeps_waiting_through_a_late_first_heartbeat, t_wait_stops_on_unknown_or_cancelled,
                     t_wait_distinguishes_unreadable_empty_and_zero, t_wait_prints_a_short_result):
            test()
        return _run_main()
    finally:
        for k, v in saved_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        shutil.rmtree(ctrl_tmp, ignore_errors=True)


def _run_main():
    for test in (t_forward_submit, t_running_heartbeat, t_bad_selection, t_driver_sizing, t_hang_guard_timeout,
                 t_cancel_acts_on_the_state_seen, t_sweep_split, t_fill_policy, t_fill_drops_unknown_chains,
                 t_fill_plan_drops_undeclared_chain_like_the_filler, t_fill_no_day_budget,
                 t_fill_brake_released_by_proof, t_fill_brake_stale_companion_out_of_the_window, t_result_hardening):
        try:
            test()
        except Exception as ex:     # noqa: BLE001 - reported, the remaining tests still run
            check(False, "%s raised %s: %s" % (test.__name__, type(ex).__name__, ex))
    tmp = tempfile.mkdtemp(prefix="rf_testq_")
    try:
        queue, home, sheets = (os.path.join(tmp, d) for d in ("queue", "home", "sheets"))
        for d in (queue, home, sheets):
            os.makedirs(d)
        open(os.path.join(tmp, "fake_ssh.py"), "w").write(FAKE_SSH)
        open(os.path.join(tmp, "mock.py"), "w").write(MOCK)
        down, sshlog = os.path.join(tmp, "down"), os.path.join(tmp, "ssh.log")
        open(sshlog, "w").close()
        env = {k: v for k, v in os.environ.items() if k not in ("RM_HOST_GUARD_GEN", "RIMFLOW_SEAT", "TESTQ_UNIT")}
        env.update(TESTQ_QUEUE=queue, TESTQ_SSH="%s %s" % (sys.executable, os.path.join(tmp, "fake_ssh.py")),
                   TESTQ_REMOTE_RUNNER=REPO, FAKE_SSH_DOWN=down, FAKE_SSH_LOG=sshlog,
                   TESTQ_HOME=home, TESTQ_SHEET_DIR=sheets, TESTQ_MODS_DIR=os.path.join(tmp, "mods"),
                   TESTQ_SKIP_PULL="1", TESTQ_NO_SYSTEMD="1", TESTQ_CMD_DEPLOY="true", TESTQ_CMD_LOAD="true",
                   TESTQ_CMD_DOWN="true", TESTQ_CMD_RUN="%s %s" % (sys.executable, os.path.join(tmp, "mock.py")),
                   TESTQ_CMD_STATUS="echo 'running pid=4242 session=1'",  # never the real rw_game.sh status
                   TESTQ_CMD_BRIDGE="true",     # never the real client: one real unknown marker on this machine failed every job here
                   RIMFLOW_DRIVER_LOCK=os.path.join(tmp, "DRIVER_LOCK.json"), RM_HOST="stevedesktop",
                   RM_GAME_USERDATA=tmp, MOCK_HOLD=os.path.join(tmp, "hold"))
        sha = subprocess.run(["git", "-C", REPO, "merge-base", "HEAD", "origin/main"], capture_output=True,
                             text=True).stdout.strip()
        # the worker's deploy phase refuses a companion not built from the job's sources: give it one that is
        env["TESTQ_COMPANION_DIR"] = os.path.join(tmp, "BridgeTools", "JawaBench")
        CI.write_fixture(os.path.join(env["TESTQ_COMPANION_DIR"], CI.DLL_NAME), CI.srchash_at(REPO, sha))

        def tq(*args, **extra):
            r = subprocess.run([sys.executable, TESTQ] + list(args), env=dict(env, **extra), capture_output=True,
                               text=True, timeout=time_budget.CALL_S)
            return r.returncode, r.stdout

        def read_job(jid):
            for st in ("pending", "running", "done", "cancelled"):
                pth = os.path.join(queue, st, jid + ".json")
                if os.path.exists(pth):
                    rec = json.load(open(pth))
                    return rec.get("job", rec) if st != "pending" else rec
            return {}

        def njobs():
            return len(glob.glob(os.path.join(queue, "*", "*.json")))

        def submit(*args):
            rc, o = tq("submit", "Mock", "--purpose", "commission", "--by", "BENCH", "--sha", sha, *args)
            try:
                return json.loads(o.strip().splitlines()[-1])
            except (ValueError, IndexError):
                return {"raw": o}

        def state(jid):
            for st in ("pending", "running", "done", "cancelled"):
                if os.path.exists(os.path.join(queue, st, jid + ".json")):
                    return st

        def wait_worker(aid, limit=40):
            t = time.time()
            while time.time() - t < limit:
                if os.path.exists(os.path.join(home, "attempts", aid, "result.json")):
                    return True
                time.sleep(0.3)
            return False

        def running_attempt(jid):
            return json.load(open(os.path.join(queue, "running", jid + ".json")))["attempt"]

        a = submit("--rows", "r1,r2")["job"]
        b = submit("--rows", "r1", "--priority", "90")["job"]
        g = submit("--rows", "r2", "--owner-gate", "owner must pick the list")["job"]
        nb = submit("--rows", "r2", "--not-before", "2099-01-01T00:00:00Z")["job"]
        arch = submit("--rows", "r2", "--lane", "archmagi")["job"]
        bd = submit("--rows", "r1", "--deploy", "NoSuchModAnywhere")
        check("job" not in bd and "NoSuchModAnywhere" in str(bd.get("raw", "")), "submit refuses an undeployable --deploy name up front: %s" % bd)
        dup = submit("--rows", "r1,r2")
        check(dup.get("job") == a and dup.get("duplicate"), "an identical submit returns the pending job: %s" % dup)
        rc, o = tq("submit", "Mock", "--purpose", "fix", "--by", "BENCH", "--sha", "0123456789abcdef", "--rows", "r1")
        check(rc == 2 and "origin/main" in o, "an unpublished source_sha is refused at submit")
        rc, o = tq("submit", "Mock", "--purpose", "fix", "--by", "BENCH", "--sha", sha)
        check(rc == 2 and "selects nothing" in o, "an empty selection is refused at submit")

        # B must still be running at the second tick. Without the hold a worker quicker than the tick finishes B first:
        # that tick collects B and admits A, the next moves A to done/, and running_attempt(a) dies with
        # FileNotFoundError (every 03:00 sweep, 2026-10-26..31). Wait for the marker so the tick cannot beat the mock.
        hold = os.path.join(tmp, "hold")
        open(hold, "w").close()
        tq("tick")
        check(state(b) == "running" and state(a) == "pending", "tick admits the highest priority job first")
        ab = running_attempt(b)
        t0 = time.time()
        while not os.path.exists(hold + ".parked") and time.time() - t0 < 40:
            time.sleep(0.05)
        check(os.path.exists(hold + ".parked"), "the mock is parked mid-run before the second tick")
        time.sleep(0.5)     # with no hold a mock past its marker has finished by now, and the check below goes red
        tq("tick")
        check(state(b) == "running" and state(a) == "pending", "a second tick while B runs admits nothing")
        os.remove(hold)
        check(wait_worker(ab), "the worker finished B")
        tq("tick")
        done_b = json.load(open(os.path.join(queue, "done", b + ".json")))
        check(done_b["result"]["outcome"] == "DONE" and done_b["result"]["counts"] == {"PASS": 1, "FAIL": 1},
              "B's result is fetched into done/: %s" % done_b["result"]["counts"])
        check(not os.path.exists(os.path.join(home, "outbox", ab + ".json")), "B's result is acked off the outbox")
        check(state(a) == "running", "the same tick admits A")
        check(all(state(j) == "pending" for j in (g, nb, arch)), "owner_gate, not_before and archmagi stay pending")

        # ssh drops while A runs
        aa = running_attempt(a)
        open(down, "w").close()
        tq("tick")
        ss = json.load(open(os.path.join(queue, "ssh_state.json")))
        check(ss.get("down_since") and "No route" in ss.get("last_error", ""), "ssh down is recorded")
        os.remove(down)
        n = len(open(sshlog).read().splitlines())
        tq("tick")
        check(len(open(sshlog).read().splitlines()) == n, "no ssh at all until the probe is due")
        check(wait_worker(aa), "A finished on the worker while ssh was down")
        tq("tick", TESTQ_PROBE_S="0")
        check(state(a) == "done" and not json.load(open(os.path.join(queue, "ssh_state.json"))).get("down_since"),
              "the due probe finds ssh back and collects A")

        # cancel and supersede
        tq("cancel", nb, "--reason", "not needed")
        check(state(nb) == "cancelled", "cancel moves a pending job to cancelled/")
        s = submit("--rows", "r1", "--supersedes", g, "--priority", "10")["job"]
        check(state(g) == "cancelled" and state(s) == "pending", "a superseding submit cancels the pending original")

        # a dead attempt: the worker finalizes it, then the dispatcher retries once
        tq("tick")
        check(state(s) == "running", "the superseding job is admitted")
        a1 = running_attempt(s)
        wait_worker(a1)
        os.remove(os.path.join(home, "attempts", a1, "result.json"))
        os.remove(os.path.join(home, "outbox", a1 + ".json"))
        st_path = os.path.join(home, "attempts", a1, "state.json")
        os.utime(st_path, (time.time() - 600, time.time() - 600))
        tq("tick")
        dead = json.load(open(os.path.join(home, "attempts", a1, "result.json")))
        check(dead["cause"] == "CRASH" and state(s) == "running", "a dead attempt is finalized INTERRUPTED/CRASH")
        tq("tick")
        a2 = running_attempt(s)
        check(a2 == s + ".a2", "one automatic retry after the attempt id was read: %s" % a2)
        wait_worker(a2)
        tq("tick")
        tq("tick")
        rec = json.load(open(os.path.join(queue, "done", s + ".json")))
        check(rec["attempts"] == [a1, a2] and rec["result"]["outcome"] == "DONE", "the retry's result closes the job")

        # an orphan result in the outbox
        orphan = S.make_job("Mock", {"rows": ["r1"]}, "commission", "BENCH", sha)
        r = subprocess.run([sys.executable, os.path.join(REPO, "infrastructure", "stevedesktop", "worker.py"), "start"],
                           input=json.dumps(orphan), env=env, capture_output=True, text=True, timeout=time_budget.CALL_S)
        oa = json.loads(r.stdout.strip().splitlines()[-1])["attempt"]
        wait_worker(oa)
        tq("tick")
        check(os.path.exists(os.path.join(queue, "orphans", oa + ".json")) and
              not os.path.exists(os.path.join(home, "outbox", oa + ".json")), "an unknown job's result is kept and acked")

        rc, o = tq("show", b)
        check(rc == 0 and len(o.splitlines()) <= 20 and "DONE" in o, "show fits in 20 lines")
        rc, o = tq("list")
        check(len(o.splitlines()) == 6, "list shows every job once:\n%s" % o)
        with open(os.path.join(queue, "tick.lock"), "w") as lk:
            fcntl.flock(lk, fcntl.LOCK_EX)
            rc, o = tq("tick")
            lj = submit("--rows", "r7")["job"]
            crc, co = tq("cancel", lj, "--reason", "race", TESTQ_LOCK_WAIT_S="1")
            src, so = tq("submit", "Mock", "--rows", "r8", "--supersedes", lj, "--purpose", "fix", "--by", "BENCH",
                         "--sha", sha, TESTQ_LOCK_WAIT_S="1")
        check("already running" in o, "a tick while another runs exits at once")
        check(crc == 2 and "REFUSED" in co and state(lj) == "pending",
              "a cancel waits for a running tick's lock, then refuses with nothing moved: %s %s %s" % (crc, co, state(lj)))
        check(src == 2 and state(lj) == "pending",
              "a superseding submit refuses too while a tick holds the lock: %s %s" % (src, so))
        tq("cancel", lj, "--reason", "selftest")
        check(state(lj) == "cancelled", "the same cancel goes through once the tick lock is free")
        # a red canary pauses the lane (design section 6): nothing more is admitted until `resume`
        c = submit("--rows", "r1,r9", "--priority", "95")["job"]
        d = submit("--rows", "r2,r9")["job"]
        c2 = submit("--rows", "r1,r2,r9", "--priority", "94")["job"]
        paused = os.path.join(queue, "paused.json")
        tq("tick", MOCK_MODE="canary")
        wait_worker(running_attempt(c))
        tq("tick", MOCK_MODE="canary")      # c finishes red; the FIRST consecutive red auto-resumes, so c2 is admitted
        rc1 = json.load(open(os.path.join(queue, "done", c + ".json")))["result"]
        check(rc1["cause"] == "CANARY" and not os.path.exists(paused)
              and os.path.exists(os.path.join(queue, "canary_autoresume.json")) and state(c2) == "running",
              "the first red canary auto-resumes the lane once (c2 admitted, no pause): %s %s" % (rc1["cause"], state(c2)))
        wait_worker(running_attempt(c2))
        tq("tick")
        c = c2
        rc_ = json.load(open(os.path.join(queue, "done", c + ".json")))["result"]
        check(rc_["cause"] == "CANARY" and os.path.exists(paused) and state(d) == "pending",
              "a SECOND consecutive red canary -> done INVALID/CANARY, lane paused, the next job held: %s %s" % (rc_["cause"], state(d)))
        tq("tick")
        check(state(d) == "pending", "a paused lane admits nothing on later ticks")
        rc, o = tq("list")
        check("PAUSED" in o.splitlines()[0], "list leads with the pause: %s" % o.splitlines()[:1])
        rc, o = tq("resume")
        check(rc == 2 and os.path.exists(paused), "resume needs --reason")
        rc, o = tq("resume", "--reason", "canary fixed")
        check(rc == 0 and not os.path.exists(paused), "resume --reason clears the pause")
        tq("tick")
        check(state(d) == "running", "after resume the held job is admitted")
        wait_worker(running_attempt(d))
        tq("tick")

        # a game killed mid-run: INVALID/GAME_DIED, retried once automatically, no pause
        k = submit("--rows", "r1,r2,r9")["job"]
        dead = dict(TESTQ_CMD_LOAD="echo started pid 4242", TESTQ_CMD_STATUS="echo stopped; exit 3")
        tq("tick", **dead)
        wait_worker(running_attempt(k))
        tq("tick", **dead)
        k2 = running_attempt(k) if state(k) == "running" else None
        check(k2 == k + ".a2", "a game that died mid-run gets one automatic retry: %s" % k2)
        wait_worker(k2 or "x")
        tq("tick")
        rk = json.load(open(os.path.join(queue, "done", k + ".json")))
        check(rk["result"]["cause"] == "GAME_DIED" and len(rk["attempts"]) == 2 and not os.path.exists(paused),
              "the second GAME_DIED closes the job without pausing the lane: %s" % rk["result"]["cause"])

        # a driver takes the game guard AFTER the worker's start check, before the attempt acquires it (the race gap):
        # the attempt ends REFUSED/GUARD_HELD, which measured nothing - the job must stay running and be asked again
        # every tick, then run to DONE once the guard is free (never finished REFUSED).
        grab = os.path.join(tmp, "grab.py")
        open(grab, "w").write("import os, sys\nsys.path.insert(0, %r)\nimport driver_lock as D\n"
                              "m = os.path.join(%r, 'grabbed')\n"
                              "if not os.path.exists(m):\n    open(m, 'w').close()\n"
                              "    D.acquire(os.environ['RIMFLOW_DRIVER_LOCK'], 'BENCH', 'racing driver', "
                              "{'pid': 4242, 'start': 7.0, 'boot_id': None, 'platform': 'wsl', 'host': 'elsewhere'})\n"
                              % (os.path.join(REPO, "src", "RimMandrake", "rimflow"), tmp))
        race = dict(TESTQ_TEST_BEFORE_ACQUIRE="%s %s" % (sys.executable, grab))
        g = submit("--rows", "r1")["job"]
        tq("tick", **race)
        g1 = running_attempt(g)
        wait_worker(g1)
        tq("tick", **race)
        check(state(g) == "running" and running_attempt(g) == g1,
              "a late REFUSED/GUARD_HELD does not finish the job; it waits while the guard is held: %s" % state(g))
        sys.path.insert(0, os.path.join(REPO, "src", "RimMandrake", "rimflow"))
        import driver_lock as _DL
        _DL.release(env["RIMFLOW_DRIVER_LOCK"], "BENCH", {"pid": 4242, "start": 7.0, "boot_id": None,
                                                           "platform": "wsl", "host": "elsewhere"})
        tq("tick", **race)
        g2 = running_attempt(g) if state(g) == "running" else None
        check(g2 == g + ".a2", "once the guard is free the next tick requeues a fresh attempt: %s" % g2)
        wait_worker(g2 or "x")
        tq("tick")
        rg = json.load(open(os.path.join(queue, "done", g + ".json")))
        check(rg["result"]["outcome"] == "DONE", "the requeued job finishes DONE: %s" % rg["result"]["outcome"])

        # the daily sweep (design: at most one --full per mod per day, overnight): idempotent within a day
        rc, o = tq("sweep", "Mock")
        sj = json.loads(o.strip().splitlines()[-1]).get("job") if rc == 0 and o.strip() else None
        sw = read_job(sj) if sj else {}
        check(sw.get("purpose") == "sweep" and sw.get("selector") == {"full": True} and state(sj) == "pending",
              "sweep MOD queues one full sweep job: %s %s" % (rc, o[-200:]))
        n0 = njobs()
        rc, o = tq("sweep", "Mock")
        check(rc == 0 and "already" in o and njobs() == n0,
              "a second sweep the same day queues nothing: %s" % o[-200:])
        # every git-pulling unit runs git's auto gc in the FOREGROUND (2026-10-26: detached repacks were left over in the
        # tick's cgroup every minute, 463 times, and never finished). Can-fail: the env must really reach git's config.
        units_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "systemd")   # one home
        for un in ("testq-tick.service",):
            body = open(os.path.join(units_dir, un), encoding="utf-8").read().splitlines()
            envl = [l for l in body if l.startswith("Environment=GIT_CONFIG_COUNT=")]
            # a runner clone's pull is verified_pointer.py sync (seat_sync with the last-verified overlay; design/specs/
            # 2026-12-04-test-time-budgets/boundary.md runner_sync_is_one_command)
            pre = [i for i, l in enumerate(body) if l.startswith("ExecStartPre=")
                   and (" pull " in l or "verified_pointer.py sync" in l)]
            check(envl and pre and body.index(envl[0]) < pre[0], "%s sets the git env before its pull: %s" % (un, body[:8]))
        genv = dict(os.environ)
        git_env = [l for l in open(os.path.join(units_dir, "testq-tick.service"), encoding="utf-8").read().splitlines()
                   if l.startswith("Environment=GIT_CONFIG_COUNT=")][0]
        genv.update(kv.split("=", 1) for kv in git_env[len("Environment="):].split())
        got = [subprocess.run(["git", "config", "--get", k], env=genv, capture_output=True, text=True).stdout.strip()
               for k in ("gc.autoDetach", "maintenance.autoDetach")]
        check(got == ["false", "false"], "GIT_ENV turns off git's detached auto gc and maintenance: %s" % got)

        # the filler: Steve never idles, no LLM; the stalest chains, with a stop file, a daily cap and a brake
        rc, o = tq("fill", "Mock")
        check(rc == 0 and o.startswith("busy") and njobs() == n0, "fill queues nothing while a runnable job waits: %s" % o)
        tq("cancel", sj, "--reason", "selftest")
        rc, o = tq("fill", "Mock", "--n", "1")
        check(rc == 0 and o.startswith("Mock: exhausted") and "hold a verdict" in o,
              "every Mock chain PASSED or FAILED (no fix) at the current identity: nothing is filler: %s" % o[-200:])
        # a newer run with no deployed block: identity unknown, so every chain is "never run at it" again
        fin = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
        with open(os.path.join(queue, "done", "JZZ-noident.json"), "w") as fh:
            json.dump({"finished": fin, "job": {"id": "JZZ-noident", "mod": "Mock", "submitted": fin,
                                                "requested_by": "selftest", "purpose": "guard"},
                       "result": {"outcome": "DONE", "started": fin, "finished": fin,
                                  "rows": [{"chain": "c_noident", "row": "r", "verdict": "PASS"}]}}, fh)
        n1 = njobs()
        rc, o = tq("fill", "Mock", "--n", "1")
        check(rc == 0 and njobs() == n1 and "could not determine owed work" in o and "never_run" in o
              and "blind: no source for Mock in this checkout" in o,
              "never-run chains are counted without a fill; Mock has no source to determine owed work: %s" % o[-200:])
        # the filler's own job, as the filler would queue it, for the brakes below (an owed pick is gaps' selftest's)
        rc, o = tq("submit", "Mock", "--purpose", "guard", "--by", "BENCH.filler", "--sha", sha, "--chains", "c_noident")
        fj = json.loads(o.strip().splitlines()[-1]).get("job") if rc == 0 and o.strip().endswith("}") else None
        check(bool(fj) and read_job(fj).get("requested_by") == "BENCH.filler", "a filler job is queued for the brakes: %s"
              % o[-200:])
        rc, o = tq("fill", "Mock")
        check(o.startswith("busy"), "the filler's own pending job keeps it from queuing a second: %s" % o)
        tq("cancel", fj, "--reason", "selftest")
        rc, o = tq("fill", "Mock", "--cap", "1")
        check(o.startswith("cap"), "the daily cap stops the filler: %s" % o)
        open(os.path.join(queue, "fill.stop"), "w").close()
        rc, o = tq("fill", "Mock")
        check(o.startswith("stopped"), "the stop file stops the filler: %s" % o)
        os.remove(os.path.join(queue, "fill.stop"))
        donef = sorted(glob.glob(os.path.join(queue, "done", "*.json")))[-1]
        for i in (1, 2):
            rec = json.load(open(donef))
            rec["job"]["id"] = rec["job"]["id"][:-6] + "bad00%d" % i
            rec["job"]["requested_by"], rec["result"]["outcome"] = "BENCH.filler", "INVALID"
            rec["job"]["submitted"] = "2099-01-0%dT00:00:00Z" % i
            json.dump(rec, open(os.path.join(queue, "done", rec["job"]["id"] + ".json"), "w"))
        rc, o = tq("fill", "Mock")
        check(o.startswith("brake"), "two non-DONE filler jobs in a row brake the filler: %s" % o)
        unit = open(os.path.join(units_dir, "testq-tick.service"), encoding="utf-8").read()   # the one home
        check("testq.py fill" in unit and "coverage.py wired" in unit, "the tick unit runs the filler over the wired mods")
        # RIMMANDRAKE_FIX_STEVEDESKTOP_TOP_WASTE_HE_SAID_END_THIS: a filled job waited for the NEXT tick's admit, past
        # steward, ingest and findings_fold (submitted -> sent: median 104-120 s, 12.6 game-hours over 7 days)
        lines = [l for l in unit.splitlines() if l.startswith("ExecStart")]
        fill_at = next((i for i, l in enumerate(lines) if "testq.py fill" in l), -1)
        after = lines[fill_at + 1] if 0 <= fill_at < len(lines) - 1 else ""
        check(after.startswith("ExecStart=-") and after.rstrip().endswith("testq.py tick"),
              "the tick admits what the filler queued at once: a non-fatal `testq.py tick` follows the fill line (%r)"
              % after[-60:])
        check("ExecStart=-/home/mandrake/ClaudeWork/python/py /home/mandrake/rm/dispatch/src/RimMandrake/Utils/testq/ingest.py" in unit,
              "a failing ingest does not skip the fill line after it (ExecStart=-)")

        rc, o = tq("show", "../../x")
        check(rc == 2, "a path as a job id is refused")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print("\n%d failed" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
