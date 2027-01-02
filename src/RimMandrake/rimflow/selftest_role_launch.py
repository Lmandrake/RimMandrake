#!/usr/bin/env python3
"""Selftest of role_launch.py's own behaviour (ROLE_LAUNCH_HARDEN_MUTATION_SURVIVORS): each check below kills named
surviving mutants of the mutmut run 20261028f (stop path, unit/scope queries, launch result, schedule validation,
the ops reading). Pure: fake runners, no systemd, no clock."""
import os
import subprocess
import sys
from pathlib import Path

FIXTURE_ROOT = Path(__file__).resolve().parents[1] / "rimflow/fixtures/settings"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import role_launch as RL  # noqa: E402
import form_fault as FF  # noqa: E402  every launched brief carries FF.BRIEF_LINE (standing_rulings.md §A fault of form)

FAILS = []


def check(ok, msg):
    if not ok:
        FAILS.append(msg)
        print("FAIL:", msg)


def cp(rc=0, out="", err=""):
    return subprocess.CompletedProcess([], rc, out, err)


def raises(fn, text=None):
    try:
        fn()
    except ValueError as e:
        return text is None or text in str(e)
    return False


# ---------------------------------------------------------------- _stop_call / stop: a failed stop is not a success
def test_stop_call_failed_is_not_ok():
    seen = {}

    def run(argv, **kw):
        seen.update(kw)
        return cp(5, "boom-out", "boom-err")
    line = RL._stop_call(run, ["systemctl", "--user", "stop", "--no-block", "U"], 30)
    check("exit 5" in line and "ok" not in line.split("U", 1)[1].split(":")[0], "failed stop reads as failure: %r" % line)
    check(line.startswith("stop U exit 5: ") and "boom-outboom-err" in line, "stdout+stderr tail kept: %r" % line)
    check(seen.get("capture_output") is True and seen.get("text") is True and seen.get("timeout") == 30,
          "stop call captures text output with its timeout: %r" % seen)
    for rc in (1, 2, 255):      # every non-zero code is a failure, not only 1
        check("exit %d" % rc in RL._stop_call(lambda a, **k: cp(rc), ["systemctl", "--user", "stop", "--no-block", "U"], 30),
              "exit %d is a failure" % rc)
    ok = RL._stop_call(lambda a, **k: cp(0), ["systemctl", "--user", "kill", "--signal=SIGKILL", "S.scope"], 30)
    check(ok == "kill S.scope ok", "success line: %r" % ok)
    long = RL._stop_call(lambda a, **k: cp(1, "x" * 200, "y" * 200), ["systemctl", "--user", "stop", "U"], 30)
    check(long.split(": ", 1)[1] == "x" * 200 + "y" * 200, "the whole output, no cut: %r" % long[-130:])
    check(RL._stop_call(lambda a, **k: cp(1, None, None), ["systemctl", "--user", "stop", "U"], 30) == "stop U exit 1: ",
          "None output tolerated")

    def boom(argv, **kw):
        raise RuntimeError("z" * 200)
    r = RL._stop_call(boom, ["systemctl", "--user", "stop", "--no-block", "U"], 30)
    check(r == "stop U raised RuntimeError: " + "z" * 80, "raise line names verb, unit, type, 80 chars: %r" % r)


def test_stop_reports_each_failure():
    calls = []

    def run(argv, **kw):
        calls.append(argv)
        return cp(1 if argv[-1] == "S.scope" else 0, "", "nope")
    out = RL.stop("U", "S.scope", runner=run)
    check("stop S.scope exit 1" in out and "stop U ok" in out, "scope failure and unit success both reported: %r" % out)
    check(RL.stop("U", None, unit_gone=True) == "nothing to stop (no scope, unit gone, no marker)", "nothing-to-stop line")


# ---------------------------------------------------------------- a failed stop is re-issued every tick (supervise)
def test_failed_stop_reissued_each_tick():
    acts = []

    def act(**kw):
        acts.append(kw)
    obs = {"unit_state": lambda u: "active", "result": lambda r: {}}
    cfg = {"run_max_s": 100, "seat": "S"}
    rs = {"runs": [{"state": "running", "unit": "U", "at": 0, "scope": "U.scope", "marker": "U", "item": "I"}]}
    busy = set()
    for tick in range(4):
        acts.clear()
        RL._supervise_one("r", rs, cfg, obs, 1000 + tick * 120, act, busy)
        stops = [a for a in acts if a["do"] == "role_stop"]
        check(len(stops) == 1, "tick %d: the stop is issued again" % tick)
        check(stops and stops[0]["force"] is (tick >= 2), "tick %d: KILL from the third stop on" % tick)
        kinds = [a["kind"] for a in acts if a["do"] == "alarm"]
        check(kinds == (["role:r:overtime"] if tick == 0 else ["role:r:stop_failed"]), "tick %d alarm kinds %r" % (tick, kinds))
    run = rs["runs"][0]
    check(run["state"] == "running" and run["stop_tries"] == 4 and "r" in busy, "run stays running and busy while stops fail")
    acts.clear()      # inside run_max_s: no stop
    rs2 = {"runs": [{"state": "running", "unit": "U", "at": 950, "scope": "U.scope"}]}
    RL._supervise_one("r", rs2, cfg, obs, 1000, act, set())
    check(not [a for a in acts if a["do"] == "role_stop"], "no stop before run_max_s")
    acts.clear()      # exactly at run_max_s counts as over
    rs3 = {"runs": [{"state": "running", "unit": "U", "at": 900, "scope": "U.scope"}]}
    RL._supervise_one("r", rs3, cfg, obs, 1000, act, set())
    check([a for a in acts if a["do"] == "role_stop"], "a stop at exactly run_max_s")


# ---------------------------------------------------------------- unit_state / scope_of
def test_unit_state_and_scope_of():
    seen = {}

    def run(argv, **kw):
        seen["argv"], seen["kw"] = argv, kw
        return cp(0, " active \n")
    check(RL.unit_state("U", run) == "active", "state stripped")
    check(seen["kw"].get("capture_output") is True and seen["kw"].get("text") is True and seen["kw"].get("timeout") == 30,
          "unit_state call args %r" % seen["kw"])
    check(RL.unit_state("U", lambda a, **k: cp(0, "")) == "unknown", "empty -> unknown")
    check(RL.unit_state("U", lambda a, **k: cp(0, None)) == "unknown", "None -> unknown")
    check(RL.unit_state("U", lambda a, **k: cp(3, "active")) == "unknown", "non-zero exit -> unknown")

    def boom(a, **k):
        raise OSError("x")
    check(RL.unit_state("U", boom) == "unknown", "raise -> unknown")
    check(RL.scope_of("U", "S", lambda a, **k: cp(0, "1234\n")) == "claude-seat-S-1234.scope", "scope from MainPID")
    check(RL.scope_of("U", "S", lambda a, **k: cp(0, "0\n")) is None, "MainPID 0 -> None")
    check(RL.scope_of("U", "S", lambda a, **k: cp(0, "abc\n")) is None, "non-digit MainPID -> None (digit AND not 0)")
    check(RL.scope_of("U", "S", lambda a, **k: cp(0, "")) is None, "empty MainPID -> None")
    check(RL.scope_of("U", "S", lambda a, **k: cp(1, "1234")) is None, "failed query -> None")
    check(RL.scope_of("U", "S", boom) is None, "raise -> None")
    kw = {}

    def run2(a, **k):
        kw.update(k)
        return cp(0, "7")
    RL.scope_of("U", "S", run2)
    check(kw.get("capture_output") is True and kw.get("text") is True and kw.get("timeout") == 30, "scope_of call args %r" % kw)


# ---------------------------------------------------------------- launch
def test_launch_result():
    import tempfile
    with tempfile.TemporaryDirectory(prefix="selftest_role_launch_") as root:
        # the clone's claude_bounded.sh must exist: control.launch_unit refuses a unit whose executable is absent here
        clone = os.path.join(root, "clone")
        bounded = os.path.join(clone, "src", "RimMandrake", "Utils", "claude_bounded.sh")
        os.makedirs(os.path.dirname(bounded))
        with open(bounded, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(bounded, 0o755)
        role = {"name": "r", "seat": "SEAT", "clone": clone, "model": "sonnet", "run_max_s": 1800}
        kw = {}

        def bad(argv, **k):
            kw.update(k)
            return cp(7, "o" * 300, "e" * 10)
        ok, out, rec = RL.launch(role, "rm-role-r-1", "msg", root, "/usr/bin/claude", runner=bad)
        check(ok is False and rec == {} and out.startswith("systemd-run exit 7: ") and out.endswith("o" * 300 + "e" * 10),
              "failed systemd-run -> (False, its whole output, {}): %r" % out[-30:])
        check(len(out.split(": ", 1)[1]) == 310, "the output is whole (310 chars, no cut)")
        check(kw.get("capture_output") is True and kw.get("text") is True and kw.get("timeout") == 60, "launch call args %r" % kw)
        ok, out, rec = RL.launch(role, "rm-role-r-1", "msg", root, "/usr/bin/claude", runner=lambda a, **k: cp(0))
        check(ok is True and rec["marker"] == "rm-role-r-1" and rec["scope"] == "claude-seat-SEAT-rm-role-r-1.scope"
              and rec["out"].endswith("rm-role-r-1.json") and rec["err"].endswith("rm-role-r-1.err"), "good launch record %r" % rec)


def test_launch_argv_shape():
    role = {"name": "r", "seat": "SEAT", "clone": "/c", "model": "opus", "run_max_s": 1000}
    a = RL.launch_argv(role, "U", "MSG", "/o.json", "/e.err", "/bin/claude")
    check(a[:3] == ["--user", "--quiet", "--collect"] and "--unit" not in a[:a.index("--")], "head %r" % a[:6])
    check("StandardOutput=file:/o.json" in a and "StandardError=file:/e.err" in a, "out/err files")
    check("--working-directory" in a and a[a.index("--working-directory") + 1] == "/c", "working dir is the clone")
    for e in ("AGENT_SEAT=SEAT", "RIMFLOW_SEAT=SEAT", "CLAUDE_SCOPE_UNIT=claude-seat-SEAT-U", "RM_ROLE_UNIT=U",
              "CLAUDE_SCOPE_RUNTIME_MAX=1600", "CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0"):
        check(e in a and a[a.index(e) - 1] == "--setenv", "setenv %s" % e)
    check("RuntimeMaxSec=1600" in a and "TimeoutStopSec=30" in a, "unit bound is run_max_s + grace")
    check(any(x.startswith("PATH=/bin:") for x in a), "claude's dir leads PATH")
    i = a.index("--")
    check(a[i + 1].endswith("claude_bounded.sh") and a[i + 2:i + 4] == ["-p", "MSG\n\n" + FF.BRIEF_LINE]
          and a[a.index("--model") + 1] == "opus" and a[-3:] == ["--output-format", "json", "--dangerously-skip-permissions"],
          "claude_bounded argv %r" % a[i:])
    check(RL.scope_bound_s(role) == 1600, "scope bound")
    try:        # the role's run_max_s has one home, the control store (step role-caps): no code default stands in
        RL.scope_bound_s({})
        check(False, "a role row without run_max_s has no scope bound: it is refused by name")
    except ValueError as e:
        check("run_max_s" in str(e), "a role row without run_max_s is refused by name: %s" % e)
    role["pre_launch"] = [["a", "b c"], ["d"]]
    a = RL.launch_argv(role, "U", "MSG", "/o", "/e", "/bin/claude")
    j = a.index("/bin/sh")
    check(a[j + 2] == "a 'b c' 1>&2 </dev/null && d 1>&2 </dev/null; r=$?; [ \"$r\" -eq 0 ] && exec \"$@\"; [ \"$r\" -eq %d ] && exit 0; "
          "exit \"$r\"" % RL.PRE_DONE_EXIT, "pre-steps quoted and chained (PRE_DONE_EXIT ends the unit 0): %r" % a[j + 2])
    role["pre_launch"] = ["a", ""]
    check(raises(lambda: RL.launch_argv(role, "U", "M", "/o", "/e", "/c/claude"), "pre_launch"), "bad pre_launch refused")


# ---------------------------------------------------------------- model_id
def test_model_id():
    check(RL.model_id("opus", {"ANTHROPIC_DEFAULT_OPUS_MODEL": " claude-x[1m] "}) == "claude-x", "env id, [1m] stripped")
    home = os.environ.get("HOME")
    import tempfile
    home_dir = tempfile.TemporaryDirectory(prefix="selftest_role_launch_home_")
    h = home_dir.name
    os.makedirs(os.path.join(h, ".claude"))
    with open(os.path.join(h, ".claude", "settings.json"), "w") as f:
        f.write('{"env": {"ANTHROPIC_DEFAULT_SONNET_MODEL": " from-settings "}}')
    os.environ["HOME"] = h
    was = RL.SETTINGS
    RL.SETTINGS = os.path.join(h, ".claude", "settings.json")
    try:
        check(RL.model_id("sonnet", {}) == "from-settings", "falls back to ~/.claude/settings.json env")
        check(RL.model_id("haiku", {}) is None, "no var anywhere -> None")
        check(RL.model_id("nosuch", {}) is None, "unknown alias -> None")
        check(RL.model_id("sonnet", {"ANTHROPIC_DEFAULT_SONNET_MODEL": "env-wins"}) == "env-wins", "env beats settings")
    finally:
        RL.SETTINGS = was
        if home is None:
            os.environ.pop("HOME", None)
        else:
            os.environ["HOME"] = home

        home_dir.cleanup()


def test_model_id_without_home():
    from unittest.mock import patch

    settings = RL.SETTINGS
    with patch.dict(os.environ), patch.object(RL, "SETTINGS", settings):
        os.environ.pop("HOME", None)
        test_model_id()
        check("HOME" not in os.environ and RL.SETTINGS == settings,
              "model lookup selftest restores an unset HOME and the original settings path")


# ---------------------------------------------------------------- ops_reading
def test_ops_reading():
    now = RL.utc_epoch("2026-10-27T12:00:00Z")
    pts = {"accounts.A.runway": {"m": "ESTIMATE", "v": 3}, "accounts.A.week_left_pct": {"m": "MEASURED", "v": 40}}

    def st(at, points=pts):
        return {"at": at, "points": points}
    r = RL.ops_reading(st("2026-10-27T12:00:00Z"), "A", now)
    check(r["state"] == "MEASURED" and r["runway"] == 3.0 and r["runway_m"] == "ESTIMATE" and r["week_left"] == 40.0
          and r["week_left_m"] == "MEASURED" and r["account"] == "A", "measured reading %r" % r)
    # future tolerance: exactly 300 s ahead is still fresh, 301 is a clock fault
    check(RL.ops_reading(st("2026-10-27T12:05:00Z"), "A", now)["state"] == "MEASURED", "300 s ahead is tolerated")
    f = RL.ops_reading(st("2026-10-27T12:06:00Z"), "A", now)
    check(f["state"] == "UNMEASURED" and "6 min in the FUTURE" in f["why"], "6 min ahead: %r" % f)
    f = RL.ops_reading(st("2026-10-27T13:00:00Z"), "A", now)
    check("60 min in the FUTURE" in f["why"], "future minutes are at-now over 60: %r" % f["why"])
    # staleness: exactly stale_s old is still fresh
    check(RL.ops_reading(st("2026-10-27T11:15:00Z"), "A", now)["state"] == "MEASURED", "exactly 45 min old is fresh")
    s = RL.ops_reading(st("2026-10-27T11:00:00Z"), "A", now)
    check(s["state"] == "UNMEASURED" and "STALE" in s["why"] and "60 min old (> 45)" in s["why"], "stale text %r" % s)
    s = RL.ops_reading(st("2026-10-27T11:00:00Z"), "A", now, stale_s=7200)
    check(s["state"] == "MEASURED", "stale_s is honoured")
    check(RL.ops_reading(None, "A", now)["state"] == "UNMEASURED", "no status")
    check(RL.ops_reading({"at": "junk"}, "A", now)["state"] == "UNMEASURED", "bad at")
    check(RL.ops_reading(st("2026-10-27T12:00:00Z"), None, now)["state"] == "UNMEASURED", "no account")
    bad = RL.ops_reading(st("2026-10-27T12:00:00Z", {"accounts.A.runway": {"m": "MEASURED", "v": float("nan")}}), "A", now)
    check(bad["state"] == "UNMEASURED" and "not a finite number" in bad["why"] and "accounts.A.runway is MEASURED" in bad["why"],
          "NaN refused with the value named: %r" % bad)
    bad = RL.ops_reading(st("2026-10-27T12:00:00Z", {"accounts.A.runway": {"m": "UNMEASURED", "why": "no data", "v": 2}}), "A", now)
    check("accounts.A.runway is UNMEASURED (no data)" in bad["why"] and "not a finite" not in bad["why"], "unmeasured point: %r" % bad["why"])
    bad = RL.ops_reading(st("2026-10-27T12:00:00Z", {}), "A", now)
    check("accounts.A.runway is absent" in bad["why"], "absent point: %r" % bad["why"])
    bad = RL.ops_reading(st("2026-10-27T12:00:00Z", {"accounts.A.runway": "junk"}), "A", now)
    check("is absent" in bad["why"], "non-dict point treated as absent: %r" % bad["why"])


def test_run_budget_usd_hard_stop():
    # RIMMANDRAKE_RESTORE_PAUSED_WORK_KEEP_EVERY_SPEND_CAP: run_budget_usd is a hard stop, enforced from outside by
    # spend_watchdog --cap-usd (never --max-budget-usd: RIMMANDRAKE_HIDE_SPEND_FROM_BUILDERS_CAP_NAGGED_EVERY_TURN)
    role = {"name": "r", "seat": "SEAT", "clone": "/c", "model": "opus", "run_max_s": 1000}
    a = RL.launch_argv(role, "U", "MSG", "/o", "/e", "/bin/claude")
    check("--max-budget-usd" not in a and "--cap-usd" not in a, "no budget flag when unset")
    a = RL.launch_argv(dict(role, run_budget_usd=6), "U", "MSG", "/o", "/e", "/bin/claude")
    check("--max-budget-usd" not in a and a[a.index("--cap-usd") + 1] == "6", "the watchdog carries the cap %r" % a[:6])
    a = RL.launch_argv(dict(role, run_budget_usd=2.5), "U", "MSG", "/o", "/e", "/bin/claude")
    check(a[a.index("--cap-usd") + 1] == "2.5", "a fractional cap is kept")
    RL.validate_role(dict(good(), run_budget_usd=6))
    for bad in (0, -1, "6", True):
        check(raises(lambda: RL.validate_role(dict(good(), run_budget_usd=bad)), "run_budget_usd"),
              "run_budget_usd %r refused" % (bad,))


# ---------------------------------------------------------------- validate_role
def good():
    return {"run_max_s": 60, "slot_late_s": 60}


def test_validate_role():
    RL.validate_role(good())
    # review night: a slot whose late window crosses local midnight is refused loudly (decide_roles reads only today's
    # slots, so after midnight yesterday's 23:59 slot would be neither launched nor journaled missed)
    check(raises(lambda: RL.validate_role(dict(good(), slot_late_s=3600, runs_local=["23:30"])), "midnight"),
          "a late window past midnight is refused")
    RL.validate_role(dict(good(), slot_late_s=3600, runs_local=["20:00"]))
    check(raises(lambda: RL.validate_role(dict(good(), throttle_bands={})), "throttle_bands"), "a retired throttle band is refused")
    check(raises(lambda: RL.validate_role(dict(good(), slot_when="pending_work")), "retired"), "slot_when retired")
    for k in ("run_token_cap", "quick_token_cap", "economy_token_cap", "daily_token_cap"):
        RL.validate_role(dict(good(), **{k: 0}))
        RL.validate_role(dict(good(), **{k: 0.5}))
        RL.validate_role(dict(good(), **{k: None}))
        check(raises(lambda: RL.validate_role(dict(good(), **{k: -1}), ) , "%s -1 is not a number >= 0" % k), "%s negative" % k)
    for k in ("slot_late_s", "run_max_s"):
        RL.validate_role(dict(good(), **{k: 1}))
        RL.validate_role(dict(good(), **{k: 0.5}))
        for bad in (0, -5, None, True, "9"):
            r = dict(good())
            r[k] = bad
            check(raises(lambda: RL.validate_role(r), "%s %r is not a number > 0" % (k, bad)), "%s=%r refused" % (k, bad))
    r = dict(good())
    del r["run_max_s"]
    check(raises(lambda: RL.validate_role(r), "run_max_s None"), "missing run_max_s refused")


def test_incident_run_cap_and_page():
    """An Operations incident run (covers_slot) runs under incident_token_cap and is told to read memory.md and its
    incidents (OPS_MEMORY_VET_THEN_WIRE_AFTER_WATCH); any other run-now keeps its mode's cap and no such line."""
    cfg = dict(RL.ROLE_DEFAULTS, name="Operations", run_token_cap=450000, incident_token_cap=200000,
               ledger_item="X")
    inc = RL.run_now_job(cfg, {"by": "DISPATCHER", "why": "w", "mode": "run", "covers_slot": True,
                                "ids": ["plan-1", "disk-2"]}, 1793600000.0)
    check(inc["cap"] == 200000, "incident run cap is incident_token_cap: %r" % inc["cap"])
    check("INCIDENT RUN for plan-1, disk-2" in inc["trigger"] and "memory.md" in inc["trigger"],
          "incident trigger names its ids and the memory page: %r" % inc["trigger"])
    plain = RL.run_now_job(cfg, {"by": "BENCH", "why": "w", "mode": "run"}, 1793600000.0)
    check(plain["cap"] == 450000 and "INCIDENT RUN" not in plain["trigger"],
          "a plain run-now keeps run_token_cap: %r" % ((plain["cap"], plain["trigger"]),))
    no = dict(cfg)
    no.pop("incident_token_cap")
    old = RL.run_now_job(no, {"by": "DISPATCHER", "why": "w", "mode": "run", "covers_slot": True}, 1793600000.0)
    check(old["cap"] == 450000, "no incident_token_cap: the run cap stands: %r" % old["cap"])
    check(raises(lambda: RL.validate_role(dict(cfg, incident_token_cap=-1)), "incident_token_cap"),
          "a negative incident_token_cap is refused")
    check(inc["incident"] == {"cap": 450000, "trigger": plain["trigger"].replace("BENCH", "DISPATCHER")},
          "the incident job keeps the full cap and trigger for a covered slot: %r" % (inc["incident"],))


def test_after_ready_covered_slot():
    """A slot an incident run covered ("covered by <run key>") is satisfied by that run finishing done; failed or
    missing, its dependent waits and says why (review g2 of role_launch.py)."""
    T = 1793600000.0
    op = dict(RL.ROLE_DEFAULTS, name="Operations", enabled=True, runs_local=["07:30", "19:30"], run_token_cap=1)
    c = dict(RL.ROLE_DEFAULTS, name="Conductor", after_role="Operations")
    job = {"slot": "08:00", "key": RL.slot_key(T, "08:00")}
    keys = RL.after_slots(op, job, T)
    rk = "2026-11-03 run-now 2026-11-03T15:00:00Z"
    done = {k: "launch" for k in keys[1:]}
    done[keys[0]] = "covered by " + rk
    ok = RL.after_ready(c, {"Operations": {"runs": [{"slot": rk, "state": "done", "mode": "run"}], "done": done}},
                        set(), job, T, op)
    bad = RL.after_ready(c, {"Operations": {"runs": [{"slot": rk, "state": "failed", "mode": "run"}], "done": done}},
                         set(), job, T, op)
    gone = RL.after_ready(c, {"Operations": {"runs": [], "done": done}}, set(), job, T, op)
    check(ok is None, "a covered slot whose covering run is done is ready: %r" % ok)
    check(bad and "ended failed" in bad, "a covering run that failed holds the dependent: %r" % bad)
    check(gone and "not on record" in gone, "a covering run not on record holds the dependent: %r" % gone)


def test_ops_reading_points_not_mapping():
    try:
        r = RL.ops_reading({"at": "2026-11-03T00:00:00Z", "points": [1, 2]}, "lukas",
                           RL.utc_epoch("2026-11-03T00:01:00Z"))
    except (TypeError, AttributeError):
        r = None
    check(r is not None and r.get("state") == "UNMEASURED" and "mapping" in r.get("why", ""),
          "a status.json whose points is a list reads UNMEASURED, not a crash: %r" % (r,))


def test_codex_run_ignores_claude_daily_token_cap():
    """A Codex run clears daily_token_cap on cfg so Claude's daily budget neither refuses it nor raises overspend_day."""
    now = 1793200000
    day = RL.day_of(now)
    orig = RL.codex_reading
    RL.codex_reading = lambda: {"state": "MEASURED", "account": None, "at": RL.iso(now),
                                "runway": 10.0, "week_left": 80.0, "runway_m": "MEASURED", "week_left_m": "MEASURED"}
    try:
        for advisory in (False, True):
            role = {"name": "Designer", "enabled": True, "instructions": "x.md", "seat": "DES", "clone": "/tmp/c",
                    "model": "opus", "ledger_item": "ITEM_1", "run_token_cap": 4000000, "daily_token_cap": 8000000,
                    "caps_advisory": advisory, "run_max_s": 1800}
            st = {"roles": {"Designer": {
                "runs": [{"unit": "u1", "day": day, "at": now - 600, "state": "done", "tokens": 5000000,
                          "token_unit": "weighted_v2", "budget": 4000000}],
                "run_now": {"at": now - 10, "by": "BENCH", "why": "test codex", "mode": "run", "runner": "codex"}
            }}}
            acts = []
            obs = {"ops": lambda: None, "account": lambda: "acc", "unit_state": lambda u: "inactive",
                   "result": lambda r: {}, "off": lambda p: None}
            RL.decide_roles({"roles": [role]}, st, obs, now, lambda **kw: acts.append(kw))
            kinds = [a.get("kind") for a in acts if a.get("do") == "alarm"]
            launched = [a for a in acts if a.get("do") == "role_launch"]
            check(len(launched) == 1 and not kinds,
                  "codex run (caps_advisory=%s) launches without Claude daily_token_cap refusal or overspend_day: "
                  "launched=%d alarms=%r" % (advisory, len(launched), kinds))
    finally:
        RL.codex_reading = orig


def test_decide_roles_codex_observer_and_hold():
    """decide_roles reads obs['codex'] when provided instead of the live Codex meter, holds when obs['codex'] reports
    at_line, and falls back to RL.codex_reading when obs omits 'codex'."""
    now = 1793200000
    role = {"name": "Designer", "enabled": True, "instructions": "x.md", "seat": "DES", "clone": "/tmp/c",
            "model": "opus", "ledger_item": "ITEM_1", "run_token_cap": 4000000, "daily_token_cap": 8000000,
            "run_max_s": 1800}
    ok_codex = {"state": "MEASURED", "account": None, "at": RL.iso(now),
                "runway": 10.0, "week_left": 80.0, "runway_m": "MEASURED", "week_left_m": "MEASURED"}

    def run_once(obs_extra):
        st = {"roles": {"Designer": {
            "runs": [],
            "run_now": {"at": now - 10, "by": "BENCH", "why": "test codex obs", "mode": "run", "runner": "codex"}
        }}}
        acts = []
        obs = {"ops": lambda: None, "account": lambda: "acc", "unit_state": lambda u: "inactive",
               "result": lambda r: {}, "off": lambda p: None}
        obs.update(obs_extra)
        RL.decide_roles({"roles": [role]}, st, obs, now, lambda **kw: acts.append(kw))
        return acts

    orig = RL.codex_reading
    called = []

    def _trap():
        called.append(True)
        raise AssertionError("decide_roles called live RL.codex_reading while obs['codex'] was provided")

    RL.codex_reading = _trap
    try:
        acts = run_once({"codex": lambda: ok_codex})
        check(any(a.get("do") == "role_launch" for a in acts) and not called,
              "obs['codex'] MEASURED launches without touching RL.codex_reading: %r" % acts)
        held_codex = dict(ok_codex, at_line="Codex at its usage limit")
        acts_held = run_once({"codex": lambda: held_codex})
        check(not any(a.get("do") == "role_launch" for a in acts_held)
              and any(a.get("kind") == "role:Designer:codex_stop" for a in acts_held) and not called,
              "obs['codex'] at_line still holds the Codex launch: %r" % acts_held)
        RL.codex_reading = lambda: (called.append("fallback"), ok_codex)[1]
        acts_fb = run_once({})
        check(any(a.get("do") == "role_launch" for a in acts_fb) and called == ["fallback"],
              "missing obs['codex'] falls back to RL.codex_reading: %r" % acts_fb)
    finally:
        RL.codex_reading = orig


def scan_alarm_case(*, covered=False, alarms=None, seen=(), role_extra=None, initial=None):
    import selftest_dispatcher as SD
    now = SD.at_local("13:00")
    role = SD.operations(runs_local=["14:00"], economy_pass_local="14:00", economy_token_cap=100000,
                         **(role_extra or {}))
    rs = {"runs": [], "done": {}, "alarms_seen": list(seen)}
    rs.update(initial or {})
    if covered:
        rs["run_now"] = {"at": now, "by": "Dispatcher", "why": "incident", "mode": "run", "covers_slot": True}
    st, acts = {"roles": {"Operations": rs}}, []
    obs = SD.robs(SD.ops_status(now, alarms=alarms))
    RL.decide_roles({"roles": [role]}, st, obs, now, lambda **kw: acts.append(kw), busy=set())
    return rs, acts


def test_covered_slot_preserves_switch_held_alarms():
    from unittest.mock import patch
    alarms = {"a": {"state": "OPEN", "item": "HELD_ITEM"}, "b": {"state": "OPEN", "item": "FREE_ITEM"}}
    with patch.object(RL, "alarm_switch_holds", side_effect=lambda items: {
            x: "ticket switched off" for x in items if x == "HELD_ITEM"}):
        rs, acts = scan_alarm_case(covered=True, alarms=alarms)
    launches = [a for a in acts if a["do"] == "role_launch"]
    check(len(launches) == 1, "the covering incident still launches")
    check((rs.get("slot_alarms") or {}).get("keys") == ["FREE_ITEM"],
          "a covered slot diagnoses only alarms whose tickets are not switched off")
    if launches:
        RL.finish_slot_alarms(rs, {"unit": launches[0]["unit"], "state": "done"})
    check("HELD_ITEM" not in rs.get("alarms_seen", []) and "FREE_ITEM" in rs.get("alarms_seen", []),
          "finishing a covering run leaves held alarms unseen for their later release")


def test_program_answered_alarm_survives_slot_completion():
    """A scheduled check must leave in-band debris eligible for an alarm run when it crosses its band."""
    from unittest.mock import patch
    import selftest_dispatcher as SD

    now = SD.at_local("13:00")
    metric = "wrapup.debris_standing"
    item = "OPS_DEBRIS_ITEM"
    role = SD.operations(runs_local=["13:00"])
    rs = {}
    st = {"roles": {"Operations": rs}}

    def tick(at, value):
        status = SD.ops_status(at, alarms={"WRAPUP_DEBRIS:" + metric: {"state": "OPEN", "item": item}})
        status["points"][metric] = {"m": "MEASURED", "v": value}
        acts = []
        RL.decide_roles({"roles": [role]}, st, SD.robs(status), at, lambda **kw: acts.append(kw), busy=set())
        return acts, [a for a in acts if a["do"] == "role_launch"]

    with patch.object(RL, "alarm_switch_holds", return_value={}):
        acts, launches = tick(now, 12)
        check(any("program answer" in a.get("why", "") for a in acts),
              "in-band debris gets its program note before the scheduled run")
        check(len(launches) == 1 and launches[0]["mode"] == "run", "the scheduled check launches once")
        if len(launches) != 1:
            return
        RL.finish_slot_alarms(rs, {"unit": launches[0]["unit"], "state": "done"})
        _, launches = tick(now + 120, 13)
        check([a["mode"] for a in launches] == ["alarm"], "leaving the band after the scheduled check launches one alarm run")
        _, launches = tick(now + 240, 13)
        check(not launches, "the same crossing launches no second alarm run")


def test_quiet_alarm_tick_reads_no_routes():
    from unittest.mock import patch
    alarms = {"a": {"state": "OPEN", "item": "ITEM"}}
    with patch.object(RL, "recovering_keys", return_value=set()) as recover, \
            patch.object(RL, "program_answered", return_value={}) as routes, \
            patch.object(RL, "alarm_switch_holds", return_value={}) as switches:
        rs, acts = scan_alarm_case(alarms=alarms, seen=["ITEM"],
                                  initial={"program_noted": ["ITEM", "GONE"], "alarm_recover_hold": ["ITEM"]})
    check((recover.call_count, routes.call_count, switches.call_count) == (0, 0, 0),
          "a quiet tick reads no recovery/routes/switches (observed %r)" %
          ((recover.call_count, routes.call_count, switches.call_count),))
    check(rs.get("program_noted") == ["ITEM"] and "alarm_recover_hold" not in rs,
          "a quiet tick still prunes cleared program notes and clears its recovering hold")
    check(not any(a["do"] == "role_launch" for a in acts), "a quiet tick buys no alarm run")
    with patch.object(RL, "recovering_keys", return_value=set()), \
            patch.object(RL, "program_answered", return_value={}) as routes, \
            patch.object(RL, "alarm_switch_holds", return_value={}):
        rs, acts = scan_alarm_case(alarms=alarms)
    check(routes.call_count == 1 and any(a["do"] == "role_launch" for a in acts),
          "a fresh unhandled alarm still reads its routes and launches")


def test_failed_result_keeps_stderr_excerpt():
    import tempfile
    import json
    with tempfile.TemporaryDirectory() as tmp:
        err, out = Path(tmp) / "run.err", Path(tmp) / "run.json"
        payload = b"\nREFUSED: clone has unpublished work\n" + b"x" * 1048576 + b"\nLAST ERROR\n"
        err.write_bytes(payload)
        run = {"err": str(err), "out": str(out)}
        check(RL.read_result(run) is None, "a failed run with no JSON result stays no-result")
        kept = run.get("err_tail", "")
        check(len(kept.encode()) < 9000, "state keeps an excerpt, not the entire %d-byte stderr (observed %d)" %
              (len(payload), len(kept.encode())))
        check(RL.sync_refusal(run, None) == "REFUSED: clone has unpublished work" and kept.endswith("LAST ERROR\n"),
              "the first refusal line and final diagnostic survive the excerpt")
        check(err.read_bytes() == payload, "the full diagnostic log stays intact on disk")
        err.write_text("small diagnostic\n")
        RL.read_result(run)
        check(run["err_tail"] == "small diagnostic\n", "small stderr remains whole")
        out.write_text(json.dumps({"result": "ok"}))
        err.unlink()
        check(RL.read_result(run) == {"result": "ok"}, "a valid result never needs stderr")


def test_covering_run_reads_covered_mode_model():
    from unittest.mock import patch
    actual, models = RL.ops_reading, []
    def reading(*a, **kw):
        if kw.get("model"):
            models.append(kw["model"])
        return actual(*a, **kw)
    with patch.object(RL, "ops_reading", reading), patch.object(RL, "alarm_switch_holds", return_value={}):
        rs, acts = scan_alarm_case(covered=True,
                                  role_extra={"model_by_mode": {"run": "opus", "economy": "sonnet"}})
    launches = [a for a in acts if a["do"] == "role_launch"]
    check(models == ["sonnet"], "a covering economy run reads its economy model's meter (observed %r)" % models)
    check(len(launches) == 1 and launches[0]["mode"] == "economy" and launches[0]["budget"] == 100000,
          "the covering run still launches with the slot's economy mode and cap")


TESTS = (test_program_answered_alarm_survives_slot_completion, test_covering_run_reads_covered_mode_model, test_failed_result_keeps_stderr_excerpt, test_quiet_alarm_tick_reads_no_routes, test_covered_slot_preserves_switch_held_alarms, test_codex_run_ignores_claude_daily_token_cap,
         test_decide_roles_codex_observer_and_hold, test_incident_run_cap_and_page, test_after_ready_covered_slot, test_ops_reading_points_not_mapping, test_stop_call_failed_is_not_ok, test_stop_reports_each_failure, test_failed_stop_reissued_each_tick,
         test_unit_state_and_scope_of, test_launch_result, test_launch_argv_shape, test_run_budget_usd_hard_stop,
         test_model_id, test_model_id_without_home, test_ops_reading,
         test_validate_role)


def main():
    for t in TESTS:
        try:
            t()
        except Exception as e:  # noqa: BLE001
            import traceback
            traceback.print_exc()
            check(False, "%s crashed: %s" % (t.__name__, e))
    print("%d failure(s)" % len(FAILS))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
