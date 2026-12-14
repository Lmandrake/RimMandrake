#!/usr/bin/env python3
"""selftest_account_kill_carry_on: a detached run that an account switch kills (exit 143, no result JSON) is carried on
by itself, at once, and every line about its end says so; a kill by `pipe stop --kill` is never carried on
(RIMMANDRAKE_FIX_ACCOUNT_SWITCH_KILLED_RUNS_GET_NO_CONTINUATION; page design/specs/2026-12-05-account-kill-carry-on/
boundary.md).

Instance, 2026-12-04 6:33 PM PST: the switch off the system account killed two BENCH runs (exit 143, empty result).
Their return steps bundled the unpublished work at 6:35 and 6:36 PM. stop_resume.py, kicked only by the account plan's
pass every 5 minutes, first saw them before the return was done, and the Conductor, whose lines said only "killed: no
result JSON", relaunched both by hand at 6:37 and 6:38 PM; the sweep of 6:40 PM marked them "already relaunched".

Hermetic: a temp run-record dir, conductor log, plan log and claude-account log; fake runner, evictor, kicker, waker and
launch. Each promise has a check of its name.
"""
import atexit
import json
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TMP = tempfile.mkdtemp(prefix="selftest_account_kill_carry_on_")
atexit.register(shutil.rmtree, TMP, True)
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "state")
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.md")
os.environ.setdefault("RM_UNDER_SELFTEST", "1")
os.environ["RM_RUN_VOIDS_FILE"] = os.path.join(TMP, "voids.jsonl")
os.environ["RM_DETACHED_POOL"] = os.path.join(TMP, "pool")
sys.path.insert(0, HERE)
import detached_helper as DH  # noqa: E402
import stop_resume as SR  # noqa: E402

STATE = os.environ["RM_DISPATCHER_STATE"]
T_SWITCH = 1_800_000_000.0
PLAN_DIR = os.path.join(TMP, "plan")
ACCT_LOG = os.path.join(TMP, "accounts_log.jsonl")
REPO = os.path.join(TMP, "repo")
PROJECTS = os.path.join(TMP, "projects")
FAILS = []
PIPE = []
KILL_ENV = {"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited", "EXIT_STATUS": "143"}


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (": " + str(detail)[:600] if detail and not ok else ""))
    if not ok:
        FAILS.append(name)


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class R(object):
    def __init__(self, rc=0, out="PUBLISHED abcdef1234567"):
        self.returncode, self.stdout, self.stderr = rc, out, ""


def record(name, item, **kw):
    at = T_SWITCH - 1200
    unit = "rm-detached-bench-%s-%d" % (name, int(at))
    clone = os.path.join(os.environ["RM_DETACHED_POOL"], "clones", item + ".det")
    os.makedirs(clone, exist_ok=True)
    out, err = os.path.join(DH.runs_dir(STATE), unit + ".out.json"), os.path.join(DH.runs_dir(STATE), unit + ".err")
    write(out, "")      # the kill leaves both files empty (measured on both runs of 2026-12-04)
    write(err, "")
    brief = os.path.join(DH.runs_dir(STATE), unit + ".brief.src.md")
    write(brief, "Do the work of %s.\n" % item)     # the brief as given (detached_helper saves it at launch)
    r = {"unit": unit, "seat": "BENCH", "item": item, "clone": clone, "clone_how": "made " + clone, "model": "opus",
         "max_s": None, "budget_usd": 20.0, "effort": "high", "at": at, "state": STATE, "status": "running",
         "out": out, "err": err, "brief_src": brief, "env": {"RM_TEST_ENV": "kept", "RM_PICKED_ACCOUNT": "lukas"}}   # the pick of the account that ends
    r.update(kw)
    DH.write_record(r, STATE)
    return unit


def not_a_restart():
    return {"boot": T_SWITCH - 86400, "prev_end": None, "why": ""}


def finish(unit, calls, env=KILL_ENV):
    def runner(argv, **kw):
        calls.append(list(argv))
        return R()
    return DH.finish(unit, now=T_SWITCH - 10, env=env, runner=runner, item_reader=lambda c, i: {"state": "claimed",
                     "notes": []}, waker=lambda *a: None, continuer=lambda r, p: "continue kicked",
                     plan_gates={"boot": not_a_restart})


def notes_of(calls):
    return [a[a.index("--text") + 1] for a in calls if "note" in a and "--text" in a]


def return_with_kicker(unit, kicked, bundle, calls):
    def runner(argv, **kw):
        calls.append(list(argv))
        return R(0, "")

    def evictor(item, clone, before):
        before(bundle)
        shutil.rmtree(clone, True)
        return bundle, None

    def kicker(u, root=None):
        rec = DH.read_record(u, root) or {}
        kicked.append((u, rec.get("returned"), rec.get("bundle")))
        return "stop_resume: 1 owed (resume %s); sweep unit started" % u
    try:
        return DH.return_clone(unit, now=T_SWITCH + 110, runner=runner, evictor=evictor, busy=lambda c: False,
                               publish_ledger=True, root=STATE, kicker=kicker, scan=lambda *a, **k: [])
    except TypeError as e:      # the base has no kicker: the return starts no carry-on
        return 9, "return_clone takes no kicker (%s)" % e


def t_finish_says_an_account_kill_is_carried_on():
    calls = []
    unit = record("acctkill", "ITEM_ACCOUNT_KILL")
    finish(unit, calls)
    notes = notes_of(calls)
    rec = DH.read_record(unit, STATE) or {}
    ok = bool(notes) and "stop_resume" in notes[0] and "Do not relaunch it by hand" in notes[0]
    check("finish-says-an-account-kill-is-carried-on: the item note names stop_resume and no hand relaunch", ok, notes)
    check("finish-says-an-account-kill-is-carried-on: the Conductor's line says the same",
          "stop_resume" in str(rec.get("conductor_text")) and "Do not relaunch it by hand" in str(rec.get("conductor_text")),
          rec.get("conductor_text"))
    check("finish-says-an-account-kill-is-carried-on: the run is recorded killed", str(rec.get("result")).startswith("killed"),
          rec.get("result"))
    return unit


def t_finish_promises_nothing_for_a_pipe_stop_kill():
    calls = []
    unit = record("pipekill", "ITEM_PIPE_KILL")
    DH.mark_killed(unit, "killed by pipe stop --kill (act 7): his stop", now=T_SWITCH - 30, root=STATE)
    finish(unit, calls)
    notes = notes_of(calls)
    check("finish-promises-nothing-for-a-pipe-stop-kill: no note promises a carry-on",
          bool(notes) and "stop_resume" not in notes[0], notes)
    calls = []
    ok_unit = record("success", "ITEM_SUCCESS")
    write((DH.read_record(ok_unit, STATE) or {})["out"], json.dumps({"type": "result", "subtype": "success",
                                                                      "result": "done", "is_error": False}))
    finish(ok_unit, calls, env={"SERVICE_RESULT": "success", "EXIT_CODE": "exited", "EXIT_STATUS": "0"})
    notes = notes_of(calls)
    check("finish-promises-nothing-for-a-pipe-stop-kill: a run that wrote its result gets no carry-on line",
          bool(notes) and "stop_resume" not in notes[0], notes)
    return unit, ok_unit


def t_the_return_of_an_account_kill_starts_its_carry_on(unit):
    kicked = []
    bundle = "/bundles/20261205T023530Z-ITEM_ACCOUNT_KILL.det"
    calls = []
    rc, text = return_with_kicker(unit, kicked, bundle, calls)
    rec = DH.read_record(unit, STATE) or {}
    check("the-return-of-an-account-kill-starts-its-carry-on: the return kicks stop_resume once for the run",
          [u for u, _, _ in kicked] == [unit], "%s %s" % (kicked, text))
    check("the-return-of-an-account-kill-starts-its-carry-on: returned and bundle are persisted before the kick",
          kicked == [(unit, T_SWITCH + 110, bundle)], kicked)
    check("the-return-of-an-account-kill-starts-its-carry-on: the kick's answer is a return step",
          any("stop_resume" in s for s in rec.get("return_steps") or []), rec.get("return_steps"))
    check("the-return-of-an-account-kill-starts-its-carry-on: the record keeps returned and the bundle",
          rec.get("returned") and rec.get("bundle") == bundle, rec)
    hold_dir, was = os.path.join(TMP, "held_plan"), SR.PLAN_DIR
    write(os.path.join(hold_dir, "HOLD"), "")
    SR.PLAN_DIR = hold_dir
    try:
        said = DH.kick_stop_resume(unit, STATE) if hasattr(DH, "kick_stop_resume") else "no kick_stop_resume"
    finally:
        SR.PLAN_DIR = was
    check("the-return-of-an-account-kill-starts-its-carry-on: under the plan's HOLD the kick starts nothing and says so",
          "HOLD" in said and "not kicked" in said, said)
    notes = notes_of(calls)
    check("the-return-of-an-account-kill-starts-its-carry-on: the bundle note says stop_resume names the bundle",
          any(unit in n and bundle in n and "stop_resume.py carries it on" in n
              and "its brief names this bundle" in n and "NEXT: restore it" not in n for n in notes), notes)
    kept_unit = record("acctkillkept", "ITEM_ACCOUNT_KILL_KEPT")
    finish(kept_unit, [])
    kept_kicked = []
    rc_kept, text_kept = DH.return_clone(
        kept_unit, now=T_SWITCH + 110, runner=lambda argv, **kw: R(0, ""),
        evictor=lambda i, c, b: (None, "eviction refused"), busy=lambda c: False,
        publish_ledger=False, root=STATE, kicker=lambda u, root=None: kept_kicked.append(u) or "kicked",
        scan=lambda *a, **k: [])
    check("the-return-of-an-account-kill-starts-its-carry-on: a kept clone kicks nothing",
          rc_kept == 1 and kept_kicked == [], (rc_kept, kept_kicked, text_kept))


def t_no_return_kick_for_a_pipe_stop_kill_or_a_success(pipe_unit, ok_unit):
    for u, what in ((pipe_unit, "a pipe stop kill"), (ok_unit, "a run that wrote its result")):
        kicked = []
        rc, text = return_with_kicker(u, kicked, "/bundles/x-%s.det" % u, [])
        check("no-return-kick-for-a-pipe-stop-kill-or-a-success: %s" % what, kicked == [] and rc != 9, "%s %s" % (kicked, text))


def plan(lines):
    write(os.path.join(PLAN_DIR, "log.jsonl"), "".join(json.dumps(x) + "\n" for x in lines))
    write(os.path.join(PLAN_DIR, "notice.json"), json.dumps({"state": "none", "at": DH.iso(T_SWITCH)}))


class Launcher(object):
    def __init__(self):
        self.calls = []

    def __call__(self, seat, item, brief, model, max_s, budget, **kw):
        self.calls.append(dict(seat=seat, item=item, brief=brief, model=model, max_s=max_s, budget=budget, **kw))
        new = record("relaunch%d" % len(self.calls), item, at=kw.get("now"), status="running")
        return 0, "DETACHED %s\nclone x" % new


def t_stop_resume_carries_an_account_kill_on_with_its_bundle(unit):
    write(os.path.join(REPO, "infrastructure/state/items/ITEM_ACCOUNT_KILL.md"), "## spec\nA\n")
    write(os.path.join(REPO, "infrastructure/state/items/ITEM_PIPE_KILL.md"), "## spec\nB\n")
    plan([{"acted": True, "at": DH.iso(T_SWITCH), "do": "switch", "live": "system", "to": "lukas",
           "result": {"use": [0, "archmagi now on lukas; stopped 8 Claude process(es)"]}},
          {"acted": False, "at": DH.iso(T_SWITCH + 100), "do": "normal", "live": "lukas"}])
    write(ACCT_LOG, "")
    for u, item in ((unit, "ITEM_ACCOUNT_KILL"), (PIPE[0], "ITEM_PIPE_KILL")):     # as each return step wrote them
        r = DH.read_record(u, STATE)
        if not r.get("returned"):
            r.update(returned=T_SWITCH + 110, bundle="/bundles/20261205T023530Z-%s.det" % item)
            DH.write_record(r, STATE)
    L = Launcher()
    out = SR.sweep(now=T_SWITCH + 120, root=STATE, plan_dir=PLAN_DIR, acct_log=ACCT_LOG, repo=REPO, projects=PROJECTS,
                   launch_fn=L, runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400)
    mine = [c for c in L.calls if c["item"] == "ITEM_ACCOUNT_KILL"]
    check("stop-resume-carries-an-account-kill-on-with-its-bundle: one relaunch", len(mine) == 1, out)
    if mine:
        c = mine[0]
        # the pick of the ended account is not carried: 2026-12-12 each resume on SteveDesktop was refused for it
        check("stop-resume-carries-an-account-kill-on-with-its-bundle: same model, budget, time and env, no account pick",
              (c["model"], c["budget"], c["max_s"], c.get("env")) == ("opus", 20.0, "none", {"RM_TEST_ENV": "kept"}), c)
        check("stop-resume-carries-an-account-kill-on-with-its-bundle: the brief names the bundle",
              "/bundles/20261205T023530Z-ITEM_ACCOUNT_KILL.det" in c["brief"], c["brief"][:600])
    return L


def t_stop_resume_never_carries_a_pipe_stop_kill(L, pipe_unit):
    check("stop-resume-never-carries-a-pipe-stop-kill: the sweep launches nothing for it",
          not [c for c in L.calls if c["item"] == "ITEM_PIPE_KILL"], [c["item"] for c in L.calls])
    found = SR.scan(now=T_SWITCH + 400, root=STATE, plan_dir=PLAN_DIR, acct_log=ACCT_LOG, repo=REPO, projects=PROJECTS,
                    runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400, only=pipe_unit)
    check("stop-resume-never-carries-a-pipe-stop-kill: the scan owes it nothing", found == [], found)


# ---- 2026-12-14: the account end's stop, by an obedient end or a kill (RIMMANDRAKE_AFTER_AN_ACCOUNT_SWITCH_THE_OTHER_
# MACHINE_AND_AN). The fields below are copied from the records of that day.
DS_RESULT = {"type": "result", "subtype": "success", "is_error": False, "stop_reason": "end_turn",
             "terminal_reason": "completed", "num_turns": 216, "session_id": "ea2c15c5-9d2a-4c3a-86a0-4caa3a4b3b88",
             "total_cost_usd": 9.9399439, "result": "The account-end stop order arrived while I was waiting on rehearsal "
             "13, and I've stopped. The `LEFT OPEN: STOPPED` note is published (`6c8348e9a60e`)."}
DS_ITEM = "RIMMANDRAKE_DRIVE_DIRECTSUN_IN_GAME_VISIT_TWO_RUN_TWO"


def t_an_end_killed_after_its_result_is_a_success():
    """DirectSun visit 2's driver ...1797232618 (Archmagi, 10:16 AM PST): it obeyed the stop order, wrote LEFT OPEN:
    STOPPED, ended its turn with a complete success result, and the switch then stopped its claude process (exit 143).
    Its finish read `exit-code (exited 143)`, planned nothing, and three programs passed it by."""
    unit = record("dsobedient", DS_ITEM)
    rec = DH.read_record(unit, STATE)
    write(rec["out"], json.dumps(DS_RESULT))
    st = DH.outcome(rec, KILL_ENV)[0]
    check("an-end-killed-after-its-result-is-a-success: outcome reads success, the exit kept (red: exit-code (exited "
          "143))", st.startswith("success (") and "143" in st, st)
    calls, plans = [], []
    note = {"id": DS_ITEM, "event": "note", "ts": DH.iso(T_SWITCH - 60), "role_unit": unit,
            "text": "LEFT OPEN: STOPPED (write-now, account end): rehearsal 13 not complete; resume at it"}

    def runner(argv, **kw):
        calls.append(list(argv))
        return R()
    import left_open_continue as LOC
    was = LOC.at_finish

    def at_finish(r, got, clone, now, *a, **k):
        plans.append(LOC.plan(r, got, {}, now=now, gates=k.get("gates")))
        return plans[-1], "continue: planned %s" % plans[-1].get("act")
    LOC.at_finish = at_finish
    try:
        DH.finish(unit, now=T_SWITCH - 10, env=KILL_ENV, runner=runner,
                  item_reader=lambda c, i: {"state": "claimed", "notes": [note]}, waker=lambda *a: None,
                  continuer=lambda r, p: "continue kicked", plan_gates={"boot": not_a_restart})
    finally:
        LOC.at_finish = was
    fin = DH.read_record(unit, STATE) or {}
    check("an-end-killed-after-its-result-is-a-success: its finish records success and plans its continuation",
          str(fin.get("result")).startswith("success (") and len(plans) == 1
          and plans[0].get("act") == "continue" and plans[0].get("target") == DS_ITEM, (fin.get("result"), plans))
    check("an-end-killed-after-its-result-is-a-success: the finished record retains the signal",
          fin.get("signal_after_result") == "exited 143", fin.get("signal_after_result"))
    check("an-end-killed-after-its-result-is-a-success: stop_resume never carries it (it wrote its result)",
          not DH.stop_resume_may_carry(fin.get("result"), DS_RESULT), fin.get("result"))
    empty = record("dsplainkill", "ITEM_PLAIN_KILL")
    st = DH.outcome(DH.read_record(empty, STATE), KILL_ENV)[0]
    err = DH.outcome(dict(rec, out=rec["out"]), {"SERVICE_RESULT": "exit-code", "EXIT_CODE": "exited",
                                                  "EXIT_STATUS": "1"})[0]
    write(rec["out"], json.dumps(dict(DS_RESULT, is_error=True, subtype="error_during_execution")))
    bad = DH.outcome(rec, KILL_ENV)[0]
    check("an-end-killed-after-its-result-is-a-success: a kill with no result, an exit 1 and an error result are not "
          "success", st.startswith("killed") and not err.startswith("success") and not bad.startswith("success"),
          (st, err, bad))


def t_an_account_end_kill_is_its_own_stop():
    """SteveDesktop's drivers ...1797268204 and ...1797186343: the account end's write-now stop escalated and killed them
    at 10:22 AM PST; the switch the pass asked at 10:25 failed, and its retry waits 30 min: a switch logged more than
    BEFORE_S (15 min) after their end no longer covers them. Their own result names the account end's stop."""
    item = "ITEM_ACCOUNT_END_KILL"
    write(os.path.join(REPO, "infrastructure/state/items/%s.md" % item), "## spec\nC\n")
    unit = record("acctend", item, status="finished", ended=T_SWITCH - 1980, returned=T_SWITCH - 1900,
                  bundle="/bundles/20261214T182443Z-%s.det" % item,
                  result="killed: killed by the account end's stop order (ct_000090): escalated")
    plan([{"acted": True, "at": DH.iso(T_SWITCH), "do": "switch", "live": "lukas", "to": "steven",
           "result": {"use": [0, "stevedesktop now on steven"]}},
          {"acted": False, "at": DH.iso(T_SWITCH + 100), "do": "normal", "live": "steven"}])
    found = SR.scan(now=T_SWITCH + 200, root=STATE, plan_dir=PLAN_DIR, acct_log=ACCT_LOG, repo=REPO, projects=PROJECTS,
                    runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400, only=unit)
    check("an-account-end-kill-is-its-own-stop: a run the account end's stop killed 33 min before the switch is "
          "resumed (red: the scan owes it nothing)", [x.get("act") for x in found] == ["resume"], found)
    # No logged switch at all (e.g., SteveDesktop with only notice.json and no recent switch in acct_log):
    # own_stop must still carry the run (resume with headroom, park without headroom).
    no_switch_plan = os.path.join(TMP, "plan_no_switch")
    empty_acct_log = os.path.join(TMP, "empty_acct_log.jsonl")
    write(empty_acct_log, "")
    write(os.path.join(no_switch_plan, "notice.json"), json.dumps({"state": "none", "at": DH.iso(T_SWITCH + 150)}))
    found_none = SR.scan(now=T_SWITCH + 200, root=STATE, plan_dir=no_switch_plan, acct_log=empty_acct_log, repo=REPO,
                         projects=PROJECTS, runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400,
                         only=unit)
    check("an-account-end-kill-is-its-own-stop: with no logged switch and fresh notice none, scan still resumes it",
          [x.get("act") for x in found_none] == ["resume"], found_none)
    write(os.path.join(no_switch_plan, "notice.json"), json.dumps({"state": "soft", "at": DH.iso(T_SWITCH + 150)}))
    found_park = SR.scan(now=T_SWITCH + 200, root=STATE, plan_dir=no_switch_plan, acct_log=empty_acct_log, repo=REPO,
                         projects=PROJECTS, runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400,
                         only=unit)
    check("an-account-end-kill-is-its-own-stop: with no logged switch and notice soft, scan parks it (no empty scan)",
          [x.get("act") for x in found_park] == ["park"], found_park)
    pipe = record("pipe2", "ITEM_PIPE_KILL_TWO", status="finished", ended=T_SWITCH - 1980, returned=T_SWITCH - 1900,
                  result="killed by pipe stop --kill (ct_000091): his stop")
    found = SR.scan(now=T_SWITCH + 200, root=STATE, plan_dir=PLAN_DIR, acct_log=ACCT_LOG, repo=REPO, projects=PROJECTS,
                    runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400, only=pipe)
    check("an-account-end-kill-is-its-own-stop: a pipe stop kill still is not", found == [], found)


def t_each_pass_sweeps_the_other_machine_s_killed_runs():
    """The pass's kick on another machine ran only left_open_continue.kick_waiting there: a run the account end killed
    there was kicked to stop_resume once, at its return, under no headroom (parked), and no later sweep came (SteveDesktop
    2026-12-14: the two drivers parked at 10:24 and 10:25 AM PST waited for a hand)."""
    sys.path.insert(0, os.path.join(HERE, "..", "Utils"))
    import account_plan_machines as MS
    import types
    seen = []
    fake_loc = types.SimpleNamespace(kick_waiting=lambda plan_dir=None: seen.append(("loc", plan_dir)) or "left_open: none waits")
    fake_sr = types.SimpleNamespace(kick=lambda **kw: seen.append(("sr", kw.get("plan_dir"))) or "stop_resume: 1 owed")
    mods = {"left_open_continue": fake_loc, "stop_resume": fake_sr}
    was = {k: sys.modules.get(k) for k in mods}
    sys.modules.update(mods)
    import io
    import contextlib
    buf = io.StringIO()
    argv = sys.argv
    try:
        sys.argv = ["-", json.dumps({"do": "kick", "plan_dir": "/plan/there"})]
        with contextlib.redirect_stdout(buf):
            exec(compile(MS.REMOTE_STEP, "REMOTE_STEP", "exec"), {"__name__": "__main__"})
    finally:
        sys.argv = argv
        for k, v in was.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
    line = [ln for ln in buf.getvalue().splitlines() if ln.startswith("REMOTE_STEP ")]
    ans = json.loads(line[-1][len("REMOTE_STEP "):]) if line else {}
    check("each-pass-sweeps-the-other-machine-s-killed-runs: the kick there runs stop_resume's kick with that "
          "machine's notice folder (red: only left_open_continue)", ("sr", "/plan/there") in seen
          and ("loc", "/plan/there") in seen and "stop_resume" in str(ans.get("said")), (seen, ans))


def t_stop_resume_leaves_the_tick_s_own_runs_to_the_tick():
    """stop_resume's skip of the tick's runs read design/concepts/*/version/stage_record.json, which has named no driver
    or judge unit since the tick's books moved to <state>/maturation/state.json: a killed driver of the tick's books on
    this machine could be resumed by stop_resume and relaunched by the tick's retry (retriable) both."""
    item = "RIMMANDRAKE_DRIVE_MODX_IN_GAME_VISIT_ONE"
    write(os.path.join(REPO, "infrastructure/state/items/%s.md" % item), "## spec\nD\n")
    unit = record("tickdriver", item, status="finished", ended=T_SWITCH - 30, returned=T_SWITCH + 20,
                  result="killed: exit-code (exited 143)")
    mdir = os.path.join(TMP, "maturation_state")
    write(os.path.join(mdir, "state.json"), json.dumps({"mods": {"ModX": {"ingame_auto": [
        {"visit_id": "0.1.0#1", "visit": 1, "unit": unit, "item": item, "tries": 1}],
        "cleared": [{"why": "a note naming rm-detached-bench-prose-only-1"}]}}}))
    plan([{"acted": True, "at": DH.iso(T_SWITCH), "do": "switch", "live": "lukas", "to": "steven",
           "result": {"use": [0, "archmagi now on steven"]}},
          {"acted": False, "at": DH.iso(T_SWITCH + 100), "do": "normal", "live": "steven"}])
    os.environ["RM_MATURATION_DISPATCH_DIR"] = mdir
    try:
        found = SR.scan(now=T_SWITCH + 200, root=STATE, plan_dir=PLAN_DIR, acct_log=ACCT_LOG, repo=REPO,
                        projects=PROJECTS, runner=lambda *a, **k: R(0, "inactive\n"), cutoff=T_SWITCH - 86400, only=unit)
        books = SR.maturation_units(REPO)
    finally:
        os.environ.pop("RM_MATURATION_DISPATCH_DIR", None)
    check("stop-resume-leaves-the-tick-s-own-runs-to-the-tick: a killed driver in the tick's book is skipped (red: "
          "resume)", [x.get("act") for x in found] == ["skip"], found)
    check("stop-resume-leaves-the-tick-s-own-runs-to-the-tick: a unit named only in the book's prose is not a book "
          "entry", "rm-detached-bench-prose-only-1" not in books, sorted(books) if not isinstance(books, str) else "text")


def main():
    os.makedirs(DH.runs_dir(STATE), exist_ok=True)
    unit = t_finish_says_an_account_kill_is_carried_on()
    pipe_unit, ok_unit = t_finish_promises_nothing_for_a_pipe_stop_kill()
    PIPE.append(pipe_unit)
    t_the_return_of_an_account_kill_starts_its_carry_on(unit)
    t_no_return_kick_for_a_pipe_stop_kill_or_a_success(pipe_unit, ok_unit)
    L = t_stop_resume_carries_an_account_kill_on_with_its_bundle(unit)
    t_stop_resume_never_carries_a_pipe_stop_kill(L, pipe_unit)
    t_an_end_killed_after_its_result_is_a_success()
    t_an_account_end_kill_is_its_own_stop()
    t_each_pass_sweeps_the_other_machine_s_killed_runs()
    t_stop_resume_leaves_the_tick_s_own_runs_to_the_tick()
    print("%s: %d failed" % ("FAIL" if FAILS else "OK", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
