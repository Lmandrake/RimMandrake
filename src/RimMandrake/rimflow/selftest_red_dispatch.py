#!/usr/bin/env python3
"""selftest_red_dispatch.py: red_dispatch.py's decisions over fake facts, in a temp state dir; fake start, launch and
Conductor line, so nothing is spawned, published or written outside the temp tree. Offline, no model.

Item RIMMANDRAKE_ROUTE_NIGHTLY_REDS_RAISED_INTO_A_RETIRED_POOL: one capped fixer per red item, at most max_live, one attempt
a night, a failed attempt stops with one Needs Conductor line and is never retried by the program, and the dead
Relentless pool route is gone from ops_watch, its rules and known_reds."""
import os
import re
import sys
import tempfile
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
TMP = tempfile.mkdtemp(prefix="selftest_red_dispatch_")
os.environ["RM_RED_DISPATCH_DIR"] = TMP
os.environ["RM_MATURATION_DISPATCH_DIR"] = os.path.join(TMP, "maturation_dispatch")
sys.path.insert(0, HERE)
import red_dispatch as RD  # noqa: E402

FIXTURE_ROOT = Path(HERE) / "fixtures/settings"
FAILS = []


def check(name, ok, got=None):
    print("%s %s" % ("PASS" if ok else "FAIL", name))
    if not ok:
        FAILS.append(name)
        if got is not None:
            print("    got: %r" % (got,))


SHIPPED = RD.load_cfg(FIXTURE_ROOT / "rimflow/red_dispatch.json")
# The shipped file is the owner's to tune: one sanity check reads it (ranges), and every case below runs on pinned
# fixture numbers, so a changed knob never turns a case red (RIMMANDRAKE_PIN_TUNABLES_OUT_OF_SELFTESTS).
check("shipped red_dispatch.json is sane: caps and limits positive, opus cap >= sonnet cap, min_tests >= 2",
      SHIPPED["max_live"] >= 1 and SHIPPED["max_launches_per_night"] >= 1 and SHIPPED["sonnet_cap_usd"] > 0
      and SHIPPED["opus_cap_usd"] >= SHIPPED["sonnet_cap_usd"] and SHIPPED["opus_if"]["min_tests"] >= 2,
      {k: SHIPPED[k] for k in ("max_live", "max_launches_per_night", "sonnet_cap_usd", "opus_cap_usd")})
CFG = dict(SHIPPED, enabled=True, max_live=2, max_launches_per_night=3, sonnet_cap_usd=5, opus_cap_usd=12,
           detail_lines=60, opus_if=dict(SHIPPED["opus_if"], min_tests=2))
NOW = 1794740000.0      # 2026-11-15 ~01:33 PST: night 2026-11-14


def alarm(item, tests, title="Ops alarm NIGHTLY_RED: 1 red: FAIL x", state="OPEN", due="2026-11-17T11:00:00Z"):
    return {"state": state, "item": item, "name": item, "title": title, "filed": "2026-11-14T12:00:00Z",
            "noted": ["%s (due %s)" % (t, due) for t in tests]}


ALARMS = {
    "NIGHTLY_RED:testing.red_aaaaaa": alarm("SELFTEST_FIX_ALPHA_AAAA", ["src/RimMandrake/rimflow/selftest_alpha.py"]),
    "NIGHTLY_RED:testing.red_bbbbbb": alarm("SELFTEST_FIX_BETA_BBBB", ["src/RimMandrake/Utils/selftest_beta.py",
                                                                       "src/RimMandrake/Utils/selftest_gamma.py"]),
    "NIGHTLY_RED:testing.red_cccccc": alarm("SELFTEST_FIX_GAMMA_CCCC", ["src/RimMandrake/Utils/selftest_c.py"]),
    "NIGHTLY_RED:testing.red_dddddd": alarm("SELFTEST_FIX_DONE_DDDD", ["src/RimMandrake/Utils/selftest_d.py"], state="CLEAR"),
    "OPS_OTHER:x": alarm("OPS_OTHER_THING_XXXX", ["a.py"]),
}

# ---- parsing ---------------------------------------------------------------------------------------------------------
reds = RD.red_alarms(ALARMS)
check("red_alarms keeps only OPEN build-cop groups that name a red-fix item",
      [r["item"] for r in reds] == ["SELFTEST_FIX_ALPHA_AAAA", "SELFTEST_FIX_BETA_BBBB", "SELFTEST_FIX_GAMMA_CCCC"],
      [r["item"] for r in reds])
check("red_alarms strips the due suffix off each test and keeps the earliest due",
      reds[1]["tests"] == ["src/RimMandrake/Utils/selftest_beta.py", "src/RimMandrake/Utils/selftest_gamma.py"]
      and reds[0]["due"] == "2026-11-17T11:00:00Z", reds[1])
check("red_alarms of an empty or odd store is empty", RD.red_alarms({}) == [] and RD.red_alarms({"NIGHTLY_RED:testing.red_x": "?"}) == [])
# the build cop files a red with its tests in the spec's must-fail line and nothing noted (the live alarm
# NIGHTLY_RED:testing.red_aihsmk of 2026-12-03): the red is still its mod's, so the game work pause holds its fixer
SPEC_ONLY = {"state": "OPEN", "item": "SELFTEST_FIX_EXPLOSIVEKNOCKBACK_GAS_CENSUS_YHOY", "noted": [],
             "title": "Ops alarm NIGHTLY_RED: 1 red since 2026-12-03, due 2026-12-06T11:00: FAIL gas source",
             "spec": "## launch-checks\nmust-fail: python3 src/RimMandrake/Utils/run_selftests.py --only "
                     "src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_gas_census.py\n"}
spec_red = RD.red_alarms({"NIGHTLY_RED:testing.red_aihsmk": SPEC_ONLY})
check("red_alarms reads the tests of a red that names them only in its spec's must-fail line",
      [r["tests"] for r in spec_red] == [["src/RimMandrake/ExplosiveKnockback/selftest_explosiveknockback_gas_census.py"]],
      spec_red)
check("so the game work pause holds the fixer of that mod's red (the one-mod rule: only Ignition advances)",
      bool(spec_red) and bool(RD.game_paused(spec_red[0]["item"], spec_red[0]["tests"], ["ExplosiveKnockback", "Ignition"],
                                             {"on": True, "advancing_mods": ["Ignition"], "reason": "one mod"})),
      spec_red)

# ---- model choice ----------------------------------------------------------------------------------------------------
check("one plain test: sonnet", RD.pick_model(CFG, ["src/RimMandrake/rimflow/selftest_a.py"], "FAIL x")[0] == "sonnet")
check("two tests sharing a cause: opus", RD.pick_model(CFG, ["a.py", "b.py"], "FAIL x")[0] == "opus")
check("a C# / build cause: opus", RD.pick_model(CFG, ["src/RimMandrake/Utils/selftest_a.py"], "error CS0103 in Foo.cs")[0] == "opus")
check("a timeout: opus", RD.pick_model(CFG, ["src/RimMandrake/Utils/selftest_a.py"], "timeout: exceeded #s")[0] == "opus")
check("a test in a mod's own tree: opus",
      RD.pick_model(CFG, ["src/RimMandrake/FlowWorks/northstar/selftest_x.py"], "FAIL x")[0] == "opus")

# ---- the night -------------------------------------------------------------------------------------------------------
check("night_of: 01:33 PST belongs to the night before; 03:30 PST to its own date",
      RD.night_of(NOW) == "2026-11-14" and RD.night_of(NOW + 2 * 3600) == "2026-11-15", (RD.night_of(NOW), RD.night_of(NOW + 7200)))


# ---- a tick through fakes --------------------------------------------------------------------------------------------
def open_items(**over):
    d = {r["item"]: {"state": "proposed", "blocked": False, "owner": "BENCH"} for r in reds}
    d.update(over)
    return d


WORLD = {"items": open_items(), "runs": {}, "night": {}}
CALLS = {"launch": [], "need": []}
LAUNCH_RC = {"rc": 0}


def fx():
    def launch(item, model, cap, brief, seat):
        CALLS["launch"].append((item, model, cap, seat, brief))
        if LAUNCH_RC["rc"]:
            return 1, "LAUNCH FAILED fake", None
        return 0, "DETACHED rm-detached-bench-%s-1" % item.lower(), "rm-detached-bench-%s-1" % item.lower()

    def need(text, now):
        CALLS["need"].append(text)
    return {"facts": lambda: {"reds": reds, **WORLD}, "account": lambda: (True, "ok"),
            "launch": launch, "need": need}


rd = RD.tick(CFG, apply=False, fx=fx(), now=NOW)
check("a dry pass launches nothing, writes no state, and says would_launch",
      not CALLS["launch"] and not os.path.exists(os.path.join(TMP, "state.json"))
      and [v["decision"] for v in rd["items"].values()] == ["would_launch", "would_launch", "slots_full"], rd["items"])

rd = RD.tick(CFG, apply=True, fx=fx(), now=NOW)
dec = {k: v["decision"] for k, v in rd["items"].items()}
check("max_live 2: two launch, the third waits", dec == {"SELFTEST_FIX_ALPHA_AAAA": "launched", "SELFTEST_FIX_BETA_BBBB":
                                                         "launched", "SELFTEST_FIX_GAMMA_CCCC": "slots_full"}, dec)
check("each brief's first step starts the item as BENCH and publishes the shard (acceptance B's start)",
      all(c[4].index("cli.py start %s --seat BENCH" % c[0]) < c[4].index("1. Run")
          and "--publish" in c[4][c[4].index("cli.py start %s" % c[0]):].splitlines()[0]
          for c in CALLS["launch"]), [c[0] for c in CALLS["launch"]])
check("sonnet at its cap for one test, opus at its cap for a shared cause, seat BENCH",
      [(c[1], c[2], c[3]) for c in CALLS["launch"]] == [("sonnet", 5, "BENCH"), ("opus", 12, "BENCH")], CALLS["launch"])
b = CALLS["launch"][0][4]
check("the brief names the item, the test, the --only command, the publish/close steps and the no-weakening rule",
      "SELFTEST_FIX_ALPHA_AAAA" in b and "run_selftests.py --only selftest_alpha.py" in b and "./publish" in b
      and "cli.py close SELFTEST_FIX_ALPHA_AAAA" in b and "Never weaken an assertion" in b and "north-star bar" in b, b[:400])
check("the reading lists the two launches", len(rd["launched"]) == 2 and os.path.exists(os.path.join(TMP, "reading.json")))

# the two runs are live: nothing more on them, and still no slot for the third
U1, U2 = "rm-detached-bench-selftest_fix_alpha_aaaa-1", "rm-detached-bench-selftest_fix_beta_bbbb-1"
WORLD["items"] = open_items(SELFTEST_FIX_ALPHA_AAAA={"state": "doing", "blocked": False, "owner": "BENCH"},
                            SELFTEST_FIX_BETA_BBBB={"state": "doing", "blocked": False, "owner": "BENCH"})
WORLD["runs"] = {"SELFTEST_FIX_ALPHA_AAAA": {"live": [U1], "ended": []}, "SELFTEST_FIX_BETA_BBBB": {"live": [U2], "ended": []}}
n0 = len(CALLS["launch"])
rd = RD.tick(CFG, apply=True, fx=fx(), now=NOW + 600)
dec = {k: v["decision"] for k, v in rd["items"].items()}
check("live runs: nothing launches on them, the third still waits for a slot",
      dec["SELFTEST_FIX_ALPHA_AAAA"] == "live" and dec["SELFTEST_FIX_GAMMA_CCCC"] == "slots_full"
      and len(CALLS["launch"]) == n0, dec)

# alpha's run ends with the item closed; beta's ends with the item still open
WORLD["items"]["SELFTEST_FIX_ALPHA_AAAA"] = {"state": "done", "blocked": False, "owner": "BENCH"}
WORLD["runs"] = {"SELFTEST_FIX_ALPHA_AAAA": {"live": [], "ended": [U1]}, "SELFTEST_FIX_BETA_BBBB": {"live": [], "ended": [U2]}}
rd = RD.tick(CFG, apply=True, fx=fx(), now=NOW + 1200)
dec = {k: v["decision"] for k, v in rd["items"].items()}
check("a fixed item reads closed; a failed attempt reads stopped; the freed slot goes to the third",
      dec == {"SELFTEST_FIX_ALPHA_AAAA": "closed", "SELFTEST_FIX_BETA_BBBB": "stopped",
              "SELFTEST_FIX_GAMMA_CCCC": "launched"}, dec)
check("the stopped item gets exactly one Needs Conductor line naming it and the clear command",
      len(CALLS["need"]) == 1 and "SELFTEST_FIX_BETA_BBBB" in CALLS["need"][0] and "red_dispatch.py clear" in CALLS["need"][0],
      CALLS["need"])

WORLD["runs"]["SELFTEST_FIX_GAMMA_CCCC"] = {"live": [], "ended": ["rm-detached-bench-selftest_fix_gamma_cccc-1"]}
n0 = len(CALLS["launch"])
for k in range(3):     # many ticks, nights later: never a second automatic try, never a second line
    rd = RD.tick(CFG, apply=True, fx=fx(), now=NOW + 86400 * (k + 1))
dec = {k: v["decision"] for k, v in rd["items"].items()}
check("no automatic retry on later ticks or later nights (no reject-and-retry loop)",
      len(CALLS["launch"]) == n0 and dec["SELFTEST_FIX_BETA_BBBB"] == "stopped" and dec["SELFTEST_FIX_GAMMA_CCCC"] == "stopped",
      (len(CALLS["launch"]) - n0, dec))
check("each stopped item is told once, not once per tick", len(CALLS["need"]) == 2, CALLS["need"])

# the Conductor clears beta: one more attempt, once
check("clear lifts a stop", RD.main(["clear", "SELFTEST_FIX_BETA_BBBB", "--why", "selftest"]) == 0)
WORLD["items"]["SELFTEST_FIX_BETA_BBBB"] = {"state": "doing", "blocked": False, "owner": "BENCH"}
WORLD["runs"]["SELFTEST_FIX_BETA_BBBB"] = {"live": [], "ended": [U2]}
rd = RD.tick(CFG, apply=True, fx=fx(), now=NOW + 86400 * 4)
check("after clear, exactly one more launch on it", rd["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "launched"
      and len(CALLS["launch"]) == n0 + 1, rd["items"]["SELFTEST_FIX_BETA_BBBB"])

# ---- the other gates, on a fresh state -------------------------------------------------------------------------------
os.remove(os.path.join(TMP, "state.json"))
WORLD.update(items=open_items(SELFTEST_FIX_ALPHA_AAAA={"state": "ready", "blocked": True, "owner": "BENCH"},
                              SELFTEST_FIX_BETA_BBBB={"state": "doing", "blocked": False, "owner": "STEVE"}),
             runs={}, night={"src/RimMandrake/Utils/selftest_c.py": ("PASS", [])})
rd = RD.tick(CFG, apply=False, fx=fx(), now=NOW)
dec = {k: v["decision"] for k, v in rd["items"].items()}
check("blocked, claimed by someone else, and green on the last night: no launch on any",
      dec == {"SELFTEST_FIX_ALPHA_AAAA": "blocked", "SELFTEST_FIX_BETA_BBBB": "claimed", "SELFTEST_FIX_GAMMA_CCCC": "green"}, dec)

WORLD.update(items=open_items(), night={})
rd = RD.tick(dict(CFG, max_launches_per_night=1), apply=False, fx=fx(), now=NOW)
check("max_launches_per_night caps the night", [v["decision"] for v in rd["items"].values()] ==
      ["would_launch", "night_cap", "night_cap"], rd["items"])
rd = RD.tick(dict(CFG, enabled=False), apply=False, fx=fx(), now=NOW)
check("enabled: false launches nothing", all(v["decision"] == "disabled" for v in rd["items"].values()), rd["items"])
f2 = fx()
f2["account"] = lambda: (False, "account pick reads HOLD")
rd = RD.tick(CFG, apply=False, fx=f2, now=NOW)
check("the Dispatcher's account hold holds launches", all(v["decision"] == "account_hold" for v in rd["items"].values()))
rd = RD.tick(dict(CFG, sonnet_cap_usd=0), apply=False, fx=fx(), now=NOW)
check("no positive cap: that model never launches", rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"] == "no_cap", rd["items"])
f3 = fx()
f3["facts"] = lambda: {"reds": None, "items": {}, "runs": {}, "night": None}
rd = RD.tick(CFG, apply=False, fx=f3, now=NOW)
check("an unreadable alarm store is blind: nothing launches", list(rd["items"].values())[0]["decision"] == "blind", rd["items"])
WORLD["items"] = {}
rd = RD.tick(CFG, apply=False, fx=fx(), now=NOW)
check("an item the ledger does not hold yet is blind, not launched", all(v["decision"] == "blind" for v in rd["items"].values()))

# a-red-fixer-that-died-spends-no-attempt: a launch that never started and a run killed from outside spend nothing
WORLD.update(items=open_items(), runs={})
LAUNCH_RC["rc"] = 1
n0 = len(CALLS["launch"])
RD.tick(dict(CFG, max_live=1), apply=True, fx=fx(), now=NOW)
LAUNCH_RC["rc"] = 0
rd = RD.tick(dict(CFG, max_live=1), apply=True, fx=fx(), now=NOW + 600)
check("a-red-fixer-that-died-spends-no-attempt: a failed launch waits, the next item gets the slot",
      rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"] == "system_wait" and
      "NEVER STARTED" in rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["why"] and
      rd["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "launched" and len(CALLS["launch"]) == n0 + 2, rd["items"])
WORLD["runs"] = {"SELFTEST_FIX_BETA_BBBB": {"live": [], "ended": [U2], "system": {U2: "KILLED"}}}
n0 = len(CALLS["launch"])
rd = RD.tick(dict(CFG, max_live=9, max_launches_per_night=9), apply=True, fx=fx(), now=NOW + 1200)
check("a-red-fixer-that-died-spends-no-attempt: a killed run waits, it never reads stopped",
      rd["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "system_wait"
      and "KILLED" in rd["items"]["SELFTEST_FIX_BETA_BBBB"]["why"], rd["items"]["SELFTEST_FIX_BETA_BBBB"])
rd = RD.tick(dict(CFG, max_live=9, max_launches_per_night=9), apply=True, fx=fx(), now=NOW + 1200 + 3700)
check("a-red-fixer-that-died-spends-no-attempt: past the wait it launches again",
      rd["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "launched"
      and rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"] == "launched", rd["items"])
WORLD["runs"] = {"SELFTEST_FIX_BETA_BBBB": {"live": [], "ended": [U2], "system": {}}}
rd = RD.tick(dict(CFG, max_live=9, max_launches_per_night=9), apply=True, fx=fx(), now=NOW + 1200 + 7500)
check("a-red-fixer-that-died-spends-no-attempt: a run that ended on its own merits still stops the item",
      rd["items"]["SELFTEST_FIX_BETA_BBBB"]["decision"] == "stopped", rd["items"]["SELFTEST_FIX_BETA_BBBB"])
import failure_class as _FC
import detached_helper as _DH
_old = (_DH.all_records, _DH.live_status)
_DH.all_records = lambda: [{"item": "X", "unit": "u1", "status": "finished", "result": "killed: signal"},
                           {"item": "X", "unit": "u2", "status": "finished", "result": "success (0)"}]
_DH.live_status = lambda r: "dead"
got = RD.detached_runs({"X"})
_DH.all_records, _DH.live_status = _old
check("a-red-fixer-that-died-spends-no-attempt: the run records name the killed run, and only it",
      set((got["X"].get("system") or {})) == {"u1"} and "KILLED" in got["X"]["system"]["u1"], got)

# ---- acceptance test (B): started_check over fake ledger events ------------------------------------------------------
st = {"items": {"SELFTEST_FIX_ALPHA_AAAA": {"attempts": [{"night": "x"}]}, "SELFTEST_FIX_BETA_BBBB": {"attempts": [{}]},
                "SELFTEST_FIX_GAMMA_CCCC": {}}}
evs = [{"event": "spawn", "name": "SELFTEST_FIX_ALPHA_AAAA", "seat": "RUNNER", "ts": "2026-11-14T12:00:00Z"},
       {"event": "start", "id": "SELFTEST_FIX_ALPHA_AAAA", "seat": "CONDUCTOR", "ts": "2026-11-14T13:00:00Z",
        "role_unit": "rm-detached-bench-selftest-fix-alpha-aaaa-1"},
       {"event": "spawn", "name": "SELFTEST_FIX_BETA_BBBB", "seat": "RUNNER", "ts": "2026-11-14T12:00:00Z"},
       {"event": "start", "id": "SELFTEST_FIX_BETA_BBBB", "seat": "CONDUCTOR", "ts": "2026-11-14T13:00:00Z"},
       {"event": "start", "id": "SELFTEST_FIX_BETA_BBBB", "seat": "BENCH", "ts": "2026-11-16T13:00:00Z"}]
rc, lines = RD.started_check(24, events=evs, st=st)
check("started_check: a detached fixer's start (written CONDUCTOR, role_unit rm-detached-*) within 24 h passes; "
      "the Conductor window's own start or a late one does not",
      rc == 1 and lines[0].startswith("PASS  SELFTEST_FIX_ALPHA") and lines[1].startswith("FAIL  SELFTEST_FIX_BETA")
      and "1 of 2" in lines[-1], lines)
rc, lines = RD.started_check(24, events=evs, st=dict(st, live_since=RD.dt.datetime(2026, 11, 14, 12, 30, tzinfo=RD.dt.timezone.utc).timestamp()))
check("started_check: items filed before the step went live are listed, not counted; none counted is UNMEASURED",
      rc == 2 and lines[0].startswith("BEFORE  SELFTEST_FIX_ALPHA") and "UNMEASURED" in lines[-1], lines)
check("builder_start: OWNER never, a bare CONDUCTOR window never, a detached unit and another seat yes",
      [RD.builder_start(e) for e in ({"seat": "OWNER", "role_unit": "rm-detached-x"}, {"seat": "CONDUCTOR"},
                                     {"seat": "CONDUCTOR", "role_unit": "rm-conductor-window"},
                                     {"seat": "CONDUCTOR", "role_unit": "rm-detached-x"}, {"seat": "STEVE"})]
      == [False, False, False, True, True])
rc, lines = RD.started_check(24, events=evs, st={"items": {}})
check("started_check with no launches is UNMEASURED (rc 2), never a pass", rc == 2, lines)

# ---- the dead Relentless pool route is gone (acceptance test A) ------------------------------------------------------
s = "".join(p.read_text(encoding="utf-8") for p in (
    FIXTURE_ROOT / "Utils/ops_watch_rules.json", Path(REPO) / "src/RimMandrake/Utils/ops_watch.py",
    Path(REPO) / "src/RimMandrake/Utils/known_reds.py"))
n = len(re.findall(r"relentless pool_order|first in relentless|relentless. pool", s))
check("no relentless pool route left in ops_watch, its rules or known_reds (acceptance A)", n == 0, n)

# ---- the unit ------------------------------------------------------------------------------------------------------
sysd = os.path.join(REPO, "src", "RimMandrake", "Utils", "systemd")
svc = open(os.path.join(sysd, "rm-red-dispatch.service"), encoding="utf-8").read()
tmr = open(os.path.join(sysd, "rm-red-dispatch.timer"), encoding="utf-8").read()
check("rm-red-dispatch.service runs red_dispatch.py tick --apply from the dispatch clone",
      "red_dispatch.py tick --apply" in svc and "WorkingDirectory=/home/mandrake/rm/dispatch" in svc)
check("rm-red-dispatch.timer fires every 10 min", "OnUnitActiveSec=10min" in tmr)

# RIMMANDRAKE_STAFF_A_RED_THAT_RETURNS_AFTER_ITS_FIX: 2026-11-24, SELFTEST_FIX_GSS_ART_MANIFEST_SIZES_SLAT: the fixer of
# 2026-11-20 closed the item; the red came back on 11-24 and the step read that old attempt as a failed one (8 h unstaffed)
for p_ in ("state.json", "reading.json"):
    if os.path.exists(os.path.join(TMP, p_)):
        os.remove(os.path.join(TMP, p_))
CALLS["launch"].clear(); CALLS["need"].clear()
WORLD.update(items=open_items(), runs={}, night={})
RD.tick(dict(CFG, max_live=1), apply=True, fx=fx(), now=NOW)
WORLD["items"] = open_items(SELFTEST_FIX_ALPHA_AAAA={"state": "ready", "blocked": False, "owner": "BENCH",
                                                     "closed_t": NOW + 900})
WORLD["runs"] = {"SELFTEST_FIX_ALPHA_AAAA": {"live": [], "ended": [U1]}}
n0 = len(CALLS["launch"])
rd = RD.tick(dict(CFG, max_live=1), apply=True, fx=fx(), now=NOW + 3 * 86400)
check("a-red-that-returns-after-its-fix-gets-a-new-attempt: the attempt that closed the item is not a failed one",
      rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"] == "launched" and len(CALLS["launch"]) == n0 + 1
      and not [x for x in CALLS["need"] if "ALPHA" in x], rd["items"]["SELFTEST_FIX_ALPHA_AAAA"])
WORLD["runs"] = {"SELFTEST_FIX_ALPHA_AAAA": {"live": [], "ended": [U1]}}
rd = RD.tick(dict(CFG, max_live=1), apply=True, fx=fx(), now=NOW + 4 * 86400)
check("a-failed-attempt-is-not-retried: the attempt after the last close ended with the item open, so it stops",
      rd["items"]["SELFTEST_FIX_ALPHA_AAAA"]["decision"] == "stopped", rd["items"]["SELFTEST_FIX_ALPHA_AAAA"])
check("a-red-that-returns-after-its-fix-gets-a-new-attempt: the close time is the ledger's last close of that item",
      RD.close_times([{"event": "close", "id": "A", "ts": "2026-11-21T00:11:47Z"}, {"event": "note", "id": "A", "ts":
                      "2026-11-24T00:00:00Z"}, {"event": "close", "id": "B", "ts": "2026-11-22T00:00:00Z"}], {"A"})
      == {"A": RD.dt.datetime(2026, 11, 21, 0, 11, 47, tzinfo=RD.dt.timezone.utc).timestamp()})

# RIMMANDRAKE_PAUSE_NIGHTLY_SWEEP_WRONG_PHASE_UNTIL_MOD_FINISHED: while the finished-mod hold waits, no fixer at all
WORLD.update(items=open_items(), runs={}, night={})
CALLS["launch"].clear()
for p_ in ("state.json", "reading.json"):
    if os.path.exists(os.path.join(TMP, p_)):
        os.remove(os.path.join(TMP, p_))
rd = RD.tick(CFG, apply=True, fx=dict(fx(), held=lambda: True), now=NOW)
check("held (no mod has a passed version): an --apply pass launches no fixer and says held",
      not CALLS["launch"] and "held" in [v["decision"] for v in rd["items"].values()]
      and "launch" not in [v["decision"] for v in rd["items"].values()], rd["items"])

# boundary.md names the live control store setting ticket_lane.game_work_pause (not the removed list_dispatch.json key)
_bpage = (Path(REPO) / "design/specs/2026-11-28-red-dispatch-rerun-and-live-build/boundary.md").read_text(encoding="utf-8")
check("boundary.md names control store ticket_lane.game_work_pause, not list_dispatch.json",
      "ticket_lane.game_work_pause" in _bpage and "list_dispatch.json` `game_work_pause" not in _bpage)

print("RESULT: %s (%d fail)" % ("GREEN" if not FAILS else "RED", len(FAILS)))
sys.exit(1 if FAILS else 0)
