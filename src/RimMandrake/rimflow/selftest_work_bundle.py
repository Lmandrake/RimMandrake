#!/usr/bin/env python3
"""selftest_work_bundle.py - work bundles (work_bundle.py and its hooks in the two pipelines).

Item RIMMANDRAKE_BATCH_ONE_MODS_OPEN_WORK_INTO_ONE_RUN_PIPELINE_SPLITS_PER_TICKET; page
design/specs/2026-11-24-work-bundles/boundary.md (each t_ function is one promise of it, by name). Offline: fake items,
injected runners and a throwaway store; nothing launches, closes or publishes. Written before the code of each part and
seen failing on the base (work_bundle.py absent).
"""
import json
import os
import re
import sys
import tempfile
import time
import types

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
for _p in (HERE, os.path.join(REPO, "src", "RimMandrake", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
TMP = tempfile.mkdtemp(prefix="selftest_work_bundle_")
os.environ["RM_WORK_BUNDLE_DIR"] = os.path.join(TMP, "store")
os.environ["RM_DISPATCHER_STATE"] = os.path.join(TMP, "dispatcher")     # run records and the Conductor log stay here
os.environ["RM_CONDUCTOR_LOG"] = os.path.join(TMP, "conductor.log")
os.makedirs(os.path.join(TMP, "dispatcher", "detached"), exist_ok=True)
FAILS = []


def chk(fn, what):
    try:
        cond = fn()
    except Exception as e:  # noqa: BLE001
        cond, what = False, "%s (raised %s: %s)" % (what, type(e).__name__, str(e)[:300])
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def WB():
    import work_bundle
    return work_bundle


def item(iid, state="proposed", effect=None, home=None, title=None, **kw):
    x = types.SimpleNamespace(id=iid, state=state, effect=effect, title=title or iid.lower(),
                              home={"home": home, "group": "g", "flag": "LOOKS CURRENT"} if home else None,
                              blocked=False, blocked_reason=None, blocked_on=None, blocked_also=(), blocked_kind=None,
                              blocked_until=None, blocked_lift_at=None, wait_until=None,
                              wait_reason=None, lease=None, owner=None, history=[], caused_by=None)
    for k, v in kw.items():
        setattr(x, k, v)
    return x


# ---- part 1: the reality sort ---------------------------------------------------------------------------------------

def t_sort_runs_each_members_test_and_closes_only_green():
    W = WB()
    items = {"A_FIXED": item("A_FIXED", effect="cmd:exit-0-check"),
             "B_REAL": item("B_REAL", effect="cmd:exit-1-check"),
             "C_SCRIPT": item("C_SCRIPT", created_at="2026-11-20T00:00:00Z"),
             "D_NONE": item("D_NONE"),
             "E_BLIND": item("E_BLIND", effect="cmd:exit-2-check"),
             "F_SCRIPT_RED": item("F_SCRIPT_RED")}
    prose = {"C_SCRIPT": "## verify\npython3 src/RimMandrake/rimflow/acceptance/c_accept.py\n",
             "F_SCRIPT_RED": "## criteria\n- python3 src/RimMandrake/rimflow/selftest_f.py passes\n",
             "D_NONE": "## verify\nlook at it in game\n"}
    ran = []

    def run_effect(text, root):
        ran.append(text)
        return {"cmd:exit-0-check": ("holds", "ok"), "cmd:exit-1-check": ("fails", "red"),
                "cmd:exit-2-check": ("unmeasured", "exit 2")}[text]

    def run_script(path, root):
        ran.append(path)
        return ("holds", "") if "c_accept" in path else ("fails", "FAIL 1")
    exists = lambda p: True  # noqa: E731
    rows = W.sort(list(items), items, lambda i: prose.get(i, ""), run_effect, run_script, root=REPO, exists=exists,
                  added_at=lambda p: W._ts("2026-11-20T00:10:00Z"))
    by = {r["id"]: r for r in rows}
    chk(lambda: by["A_FIXED"]["verdict"] == "holds" and by["C_SCRIPT"]["verdict"] == "holds",
        "sort: a green outcome check and a green named script read holds")
    chk(lambda: by["B_REAL"]["verdict"] == "fails" and by["F_SCRIPT_RED"]["verdict"] == "fails",
        "sort: a red check and a red named script read fails")
    chk(lambda: by["D_NONE"]["verdict"] == "no_test" and "D_NONE" not in str(ran),
        "sort: a ticket with no runnable test reads no_test and nothing runs for it")
    chk(lambda: by["E_BLIND"]["verdict"] == "unmeasured" and by["E_BLIND"]["why"],
        "sort: a check that exits 2 reads unmeasured, with why")
    chk(lambda: len(ran) == 5, "sort: each test runs once (%d runs)" % len(ran))
    closed = []
    out = W.sort_apply(rows, "abc1234", lambda iid, sha, ev: (closed.append((iid, sha, ev)), (0, "closed"))[1])
    chk(lambda: sorted(c[0] for c in closed) == ["A_FIXED", "C_SCRIPT"],
        "sort apply: only the green members close (%s)" % [c[0] for c in closed])
    chk(lambda: all(c[1] == "abc1234" and "abc1234" in c[2] for c in closed),
        "sort apply: the close names the commit the test ran on, in --sha and in the evidence")
    import inspect
    src = inspect.getsource(W.close_member)
    chk(lambda: '"--no-code"' in src and '"--sha"' not in src,
        "sort close: --no-code names the build (a ledger-only build is refused as --sha; measured 2026-11-24)")
    refused = W.sort_apply([{"id": "G", "verdict": "holds", "test": "cmd:x", "why": ""}], "abc1234",
                           lambda *a: (2, "close: G has not earned its close: guard this fix died 1 time(s)"))
    chk(lambda: not refused[0]["closed"] and "guard this fix died" in refused[0]["act"],
        "sort apply: a close a ticket's gate refuses is kept and reported with the gate's words")
    chk(lambda: {r["id"]: r["act"] for r in out}["D_NONE"] == "listed no test",
        "sort apply: a no-test member is listed `no test`, never closed")
    # a vacuous check is never green
    rows2 = W.sort(["V"], {"V": item("V", effect="cmd:true")}, lambda i: "", run_effect, run_script, root=REPO)
    chk(lambda: rows2[0]["verdict"] == "unmeasured", "sort: a vacuous check (cmd:true) reads unmeasured, not holds")
    # a test path that does not exist is no test
    rows3 = W.sort(["N"], {"N": item("N")}, lambda i: "## verify\npython3 src/nope/x_accept.py\n", run_effect,
                   run_script, root=REPO, exists=lambda p: False)
    chk(lambda: rows3[0]["verdict"] == "no_test", "sort: a named script that does not exist is no test")
    # measured 2026-11-24 on RIMMANDRAKE_KILL_LIVE_HOLDER_RESUME_AFTER_FIRST_SESSION: its verify reads "Acceptance test:
    # none, a live systemd run (its offline twin is `python3 .../selftest_holder_resume.py`, ALL PASS)"
    none = "## verify\nAcceptance test: none, a live run (its offline twin is `python3 src/x/selftest_y.py`, ALL PASS).\n"
    rows4 = W.sort(["K"], {"K": item("K")}, lambda i: none, run_effect, run_script, root=REPO, exists=exists)
    chk(lambda: rows4[0]["verdict"] == "no_test", "sort: `Acceptance test: none` is no test, whatever script it names")
    # a named script that was there before the ticket was filed, and passes, was never seen failing on it
    old = {"O": item("O", created_at="2026-11-20T00:00:00Z")}
    rows5 = W.sort(["O"], old, lambda i: "## verify\npython3 src/a/c_accept.py\n", run_effect, run_script, root=REPO,
                   exists=exists, added_at=lambda p: W._ts("2026-11-01T00:00:00Z"))
    chk(lambda: rows5[0]["verdict"] == "holds_unproven", "sort: a green script older than the ticket reads holds_unproven")
    out5 = W.sort_apply(rows5, "abc1234", lambda *a: closed.append(a) or (0, ""))
    chk(lambda: not out5[0].get("closed") and "never seen failing" in out5[0]["act"],
        "sort apply: holds_unproven is kept for the worker, never closed (%s)" % out5[0]["act"])
    rows6 = W.sort(["O"], old, lambda i: "## verify\npython3 src/a/c_accept.py\n", run_effect, run_script, root=REPO,
                   exists=exists, added_at=lambda p: W._ts("2026-11-20T00:30:00Z"))
    chk(lambda: rows6[0]["verdict"] == "holds", "sort: a green script added with the ticket reads holds")


def t_sort_dry_closes_nothing():
    W = WB()
    rows = [{"id": "A", "verdict": "holds", "test": "cmd:x", "why": "ok"}]
    closed = []
    out = W.sort_apply(rows, "abc1234", lambda *a: closed.append(a) or (0, ""), dry=True)
    chk(lambda: not closed and out[0]["act"].startswith("would close"), "sort --dry: closes nothing, says would close")


def t_members_are_one_system():
    W = WB()
    items = {"P1_LEDGER": item("P1_LEDGER", home="pipeline:ledger"),
             "P2_LEDGER": item("P2_LEDGER", home="pipeline:ledger"),
             "Q_BRIDGE": item("Q_BRIDGE", home="pipeline:bridge"),
             "M_FLOW": item("M_FLOW", home="mod:FlowWorks"),
             "N_NOHOME": item("N_NOHOME"),
             "Z_DONE": item("Z_DONE", state="done", home="pipeline:ledger")}
    mods = {"FlowWorks", "Pyrelands"}
    reading = lambda it: {"mod": "FlowWorks" if it.id == "M_FLOW" else None, "unreadable": None}  # noqa: E731
    sysname, ids, why = W.resolve("pipeline:ledger", items, mods, reading)
    chk(lambda: sysname == "pipeline:ledger" and ids == ["P1_LEDGER", "P2_LEDGER"],
        "resolve: a home takes its open tickets (%s %s %s)" % (sysname, ids, why))
    sysname, ids, why = W.resolve("FlowWorks", items, mods, reading)
    chk(lambda: sysname == "mod:FlowWorks" and ids == ["M_FLOW"], "resolve: a mod name takes the mod's tickets")
    sysname, ids, why = W.resolve(["P1_LEDGER", "Q_BRIDGE"], items, mods, reading)
    chk(lambda: sysname is None and "pipeline:ledger" in why and "pipeline:bridge" in why,
        "resolve: ids of two systems are refused, naming each system (%s)" % why)
    sysname, ids, why = W.resolve(["N_NOHOME"], items, mods, reading)
    chk(lambda: sysname == "item:N_NOHOME" and ids == ["N_NOHOME"], "resolve: a ticket with no home is item:<ID>")
    # `./pipe bundle <ID>` (cmd_launch, and the lane's launch on another host) passes ONE target as a bare string:
    # 2026-11-25 7:02 PM PST, the first lane bundle on SteveDesktop was refused as "not a home" for that reason
    sysname, ids, why = W.resolve("Q_BRIDGE", items, mods, reading)
    chk(lambda: sysname == "pipeline:bridge" and ids == ["Q_BRIDGE"],
        "resolve: one ticket id given as a bare string is that ticket (%s %s %s)" % (sysname, ids, why))
    chk(lambda: W.system_of(items["M_FLOW"], reading) == "mod:FlowWorks",
        "system_of: a mod ticket's system is mod:<Mod>")


# ---- part 2: the record and the launcher ----------------------------------------------------------------------------

NOW = 1795600000.0


def t_ready_members_only():
    W = WB()
    items = {"OK": item("OK"),
             "LEASED": item("LEASED", state="doing", lease={"expires": "2099-01-01T00:00:00Z"}),
             "WAITS": item("WAITS", wait_until="2099-01-01T00:00:00Z", wait_reason="the owner's look"),
             "BLOCKED": item("BLOCKED", blocked=True, blocked_reason="needs X"),
             "REFUSED": item("REFUSED"), "HELD": item("HELD"),
             "PASSED_WAIT": item("PASSED_WAIT", wait_until="2020-01-01T00:00:00Z")}
    got = W.ready_split(list(items), items, NOW, refused=lambda i: "BUNDLE REFUSED: no way to prove it" if i == "REFUSED"
                        else None, held=lambda i: "HELD BY OWNER: X" if i == "HELD" else None,
                        leased=lambda it: it.id == "LEASED")
    ready, out = got
    chk(lambda: sorted(ready) == ["OK", "PASSED_WAIT"], "ready: only the free members are taken (%s)" % ready)
    chk(lambda: set(out) == {"LEASED", "WAITS", "BLOCKED", "REFUSED", "HELD"} and all(out.values()),
        "ready: each member left out is listed with its reason (%s)" % sorted(out))
    chk(lambda: "the owner's look" in out["WAITS"] and "no way to prove it" in out["REFUSED"],
        "ready: the reason quotes the wait and the refusal")
    evs = [{"id": "R1", "event": "file", "ts": "2026-11-20T00:00:00Z"},
           {"id": "R1", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": "REFUSED BY BUNDLE: not this system"},
           {"id": "R2", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": "BUNDLE REFUSED: cannot prove it"},
           {"id": "R2", "event": "home", "ts": "2026-11-22T00:00:00Z"},
           {"id": "R3", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": "PROGRESS: x"}]
    rf = W.refusals(evs)
    chk(lambda: rf.get("R1") == "REFUSED BY BUNDLE: not this system" and "R2" not in rf and "R3" not in rf,
        "ready: a refusal stands until a later non-note event on the ticket (%s)" % rf)
    # a run's result is evidence, not a change in what the ticket asks: the lane's RUNNER verify of a job the bundle
    # itself submitted landed after its refusal, and the next day's onboarding run took 4 refused members again
    # (WB-pipeline-bridge-20261126-100834)
    ev = [{"id": "V1", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": "REFUSED BY BUNDLE (C4 only): full list"},
          {"id": "V1", "event": "verify", "seat": "RUNNER", "ts": "2026-11-21T00:05:00Z", "result": "pass"},
          {"id": "V2", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": "REFUSED BY BUNDLE: x"},
          {"id": "V2", "event": "reopen", "ts": "2026-11-22T00:00:00Z"}]
    rv = W.refusals(ev)
    chk(lambda: "V1" in rv and "V2" not in rv,
        "ready: a later verify keeps the refusal, a later reopen ends it (%s)" % sorted(rv))
    # a qualifier before the colon is still a refusal (the bundle of 2026-11-25 wrote "(the L4 level only)" four times
    # and was relaunched for members that each held their reason)
    q = "REFUSED BY BUNDLE (the L4 level only): A1 passes at L2; L4 is the owner level"
    rq = W.refusals([{"id": "Q1", "event": "note", "ts": "2026-11-21T00:00:00Z", "text": q}])
    chk(lambda: rq.get("Q1") == q and W.is_refusal(q) and W.is_refusal("bundle refused - x: y")
        and not W.is_refusal("REFUSED BY BUNDLER: x") and not W.is_refusal("PROGRESS: REFUSED BY BUNDLE: x"),
        "ready: a qualified refusal head is read as a refusal (%s)" % rq)
    chk(lambda: "is_refusal(" in W.READ_MEMBERS, "ready: the clone's member read uses the same refusal test")


def fake_launch(log, unit="rm-detached-bench-x-1"):
    def go(rec, brief):
        log.append((rec["id"], rec.get("state"), brief))
        return 0, "DETACHED %s" % unit, unit
    return go


def t_one_live_bundle_per_system():
    W = WB()
    items = {"A1": item("A1", home="pipeline:ledger", effect="cmd:x"), "A2": item("A2", home="pipeline:ledger")}
    log = []
    rc, rec = W.launch_bundle("pipeline:ledger", ["A1", "A2"], items, "a test", "workshop", now=NOW,
                              launcher=fake_launch(log))
    chk(lambda: rc == 0 and rec["state"] == "live" and rec["units"][0]["unit"] == "rm-detached-bench-x-1",
        "launch: a first bundle of a system launches (%s %s)" % (rc, rec.get("state")))
    rc2, why = W.launch_bundle("pipeline:ledger", ["A2"], items, "again", "workshop", now=NOW + 5,
                               launcher=fake_launch(log))
    chk(lambda: rc2 == 2 and rec["id"] in str(why) and len(log) == 1,
        "launch: a second bundle of a live system is refused, naming the live one (%s)" % why)
    W.store_write(dict(rec, state="ended"))
    rc3, rec3 = W.launch_bundle("pipeline:ledger", ["A2"], items, "after", "workshop", now=NOW + 60,
                                launcher=fake_launch(log, "rm-detached-bench-x-2"))
    chk(lambda: rc3 == 0 and rec3["id"] != rec["id"], "launch: after the bundle ended, the next one launches")
    W.store_write(dict(rec3, state="ended"))


def t_the_record_is_written_at_launch():
    W = WB()
    items = {"B1": item("B1", home="pipeline:judges"), "B2": item("B2", home="pipeline:judges")}
    seen = []

    def launcher(rec, brief):
        seen.append(W.store_read(rec["id"]))       # the record is on disk before the run starts
        return 0, "DETACHED u-9", "u-9"
    rc, rec = W.launch_bundle("pipeline:judges", ["B1", "B2"], items, "why", "workshop", now=NOW, launcher=launcher)
    on = W.store_read(rec["id"])
    chk(lambda: seen and seen[0] and seen[0]["members"] == ["B1", "B2"] and seen[0]["state"] == "launching",
        "record: written with its members before the run starts")
    chk(lambda: on["state"] == "live" and on["lead"] == "B1" and on["system"] == "pipeline:judges" and on["why"] == "why"
        and on["state_file"].startswith("infrastructure/bundles/") and on["units"][0]["unit"] == "u-9",
        "record: system, lead, why, state file and unit after the launch")
    W.store_write(dict(on, state="ended"))
    rc, bad = W.launch_bundle("pipeline:judges", ["B1"], items, "why", "workshop", now=NOW + 9,
                              launcher=lambda rec, brief: (1, "refused: pool full", None))
    on = W.store_read(bad["id"])
    chk(lambda: rc == 1 and on["state"] == "launch_failed" and "pool full" in on["launch_out"],
        "record: a launch that started nothing reads launch_failed with its output")
    chk(lambda: "pipeline:judges" not in W.live_bundles(),
        "record: a launch_failed bundle is not live")

    def boom(rec, brief):
        raise TimeoutError("the launch hung past its guard")
    try:
        W.launch_bundle("pipeline:art-pipeline", ["B3"], {"B3": item("B3")}, "why", "workshop", now=NOW + 20, launcher=boom)
    except TimeoutError:
        pass
    chk(lambda: "pipeline:art-pipeline" not in W.live_bundles(),
        "record: a launcher that raises leaves no live bundle behind, so the system is not blocked for good (%s)"
        % W.live_bundles())


def t_the_brief_names_every_member_and_the_role():
    W = WB()
    items = {"C1": item("C1", title="first thing", effect="cmd:python3 x_accept.py"), "C2": item("C2", title="second")}
    rec = W.new_record("pipeline:docs", ["C1", "C2"], "why", "workshop", NOW)
    b = W.brief(rec, items, {"C1": "cmd:python3 x_accept.py", "C2": None})
    chk(lambda: all(s in b for s in ("C1", "C2", "first thing", "second", "cmd:python3 x_accept.py",
                                     "roles/builder.md", rec["state_file"], rec["id"])),
        "brief: names each member, title, test, the role file, the state file and the bundle id")
    chk(lambda: "no test" in b, "brief: a member with no test says so")
    import re
    chk(lambda: not re.search(r"(?i)\b(usd|spend|budget|remainder)\b|\$\d|\bcap\b", b),
        "brief: states no spend, cap or remainder")


def t_the_brief_carries_the_polish_of_its_files():
    W = WB()
    root = tempfile.mkdtemp(prefix="wb-polish-")
    pol = os.path.join(root, "design", "concepts", "FlowWorks", "version", "polish.md")
    os.makedirs(os.path.dirname(pol))
    with open(pol, "w") as f:
        f.write("# Polish\n\n- `pump.py` reads the depth twice.\n- `valve.cs` logs one line too many.\n")
    items = {"C1": item("C1", title="first thing")}
    rec = W.new_record("mod:FlowWorks", ["C1"], "why", "workshop", NOW)
    b = W.brief(rec, items, {"C1": None}, root=root)
    chk(lambda: W.POLISH_RULE in b and "design/concepts/FlowWorks/version/polish.md" in b
        and "`pump.py` reads the depth twice." in b and "`valve.cs` logs one line too many." in b,
        "brief: a mod bundle carries the polish rule and the open lines of the mod's polish.md")
    note = W.holder_note(rec, items, {"C1": None}, root=root)
    chk(lambda: W.POLISH_RULE in note and "`pump.py` reads the depth twice." in note,
        "holder note: the mod's polish lines join the holder's brief too")
    rec2 = W.new_record("pipeline:docs", ["C1"], "why", "workshop", NOW)
    b2 = W.brief(rec2, items, {"C1": None}, root=root)
    chk(lambda: W.POLISH_RULE in b2 and "boundary page" in b2,
        "brief: a pipeline bundle carries the rule and points at the polish.md beside each changed file's page")
    # the polish rule's additions of 2026-11-25 (RIMMANDRAKE_MERGE_BUILDER_ROLES_INTO_ONE_THREE_FILES_DIFFER_BY_SETTINGS):
    # an old line is read now and a stale one deleted, and each polish change is its own `polish:` commit
    chk(lambda: "stale or wrong line is deleted, not done" in W.POLISH_RULE and "`polish:`" in W.POLISH_RULE,
        "brief: the polish rule says an old line is read first and each polish change is a `polish:` commit")


def t_the_lane_launches_one_bundle_per_system():
    W = WB()
    rows = [{"item": "L1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1},
            {"item": "L2", "decision": "launch", "model": "sonnet", "cap": 50, "run_n": 1},
            {"item": "L3", "decision": "slots_full", "why": "full"},
            {"item": "M1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1},
            {"item": "N1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1},
            {"item": "S1", "decision": "launch", "kind": "shape", "model": "opus", "cap": 120},
            {"item": "Q1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1},
            {"item": "H1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1, "host": "SteveDesktop"}]
    launches = ["L1", "L2", "M1", "N1", "S1", "Q1", "H1"]
    systems = {"L1": "pipeline:ledger", "L2": "pipeline:ledger", "L3": "pipeline:ledger", "M1": "pipeline:bridge",
               "N1": "item:N1", "S1": "pipeline:ledger", "Q1": "pipeline:docs", "H1": "pipeline:hooks"}
    live = {"pipeline:docs": "WB-pipeline-docs-1"}
    rows2, launches2 = W.group(rows, launches, systems, live)
    by = {r["item"]: r for r in rows2}
    chk(lambda: by["L1"]["decision"] == "launch" and by["L1"]["bundle"]["members"] == ["L1", "L2", "L3"],
        "group: the first launch row of a system leads, with every ready row of it (%s)" % by["L1"].get("bundle"))
    chk(lambda: by["L2"]["decision"] == "bundled" and by["L3"]["decision"] == "bundled" and "L1" in by["L2"]["why"],
        "group: the other launch rows and a slots_full row of the system read bundled, naming the lead")
    chk(lambda: by["M1"]["decision"] == "launch" and by["M1"]["bundle"]["members"] == ["M1"]
        and by["N1"]["bundle"]["system"] == "item:N1", "group: one bundle per system; a no-home ticket is a bundle of one")
    chk(lambda: by["S1"]["decision"] == "launch" and "bundle" not in by["S1"], "group: a Shape run is not bundled")
    chk(lambda: by["Q1"]["decision"] == "bundle_live" and "WB-pipeline-docs-1" in by["Q1"]["why"],
        "group: a ready row of a system with a live bundle reads bundle_live, naming it")
    chk(lambda: by["H1"]["decision"] == "launch" and by["H1"]["bundle"].get("host") == "SteveDesktop",
        "group: a lead whose only room is another host leads a bundle on that host (%s)" % by["H1"])
    chk(lambda: sorted(launches2) == ["H1", "L1", "M1", "N1", "S1"], "group: the launches are the leads and the Shape run")
    # in the lane tick: a member of a live bundle reads in_bundle and launches nothing
    import list_dispatch as LD
    facts = {"items": {"X": {"state": "proposed", "effect": "cmd:x", "verdict": "fails", "events": 1, "out": "red"}},
             "runs": {"X": {"live": [], "ended": [], "bundle": "WB-pipeline-ledger-1"}}, "recent": None}
    rws, ln = LD.decide({"enabled": True, "max_live": 2}, {}, facts, NOW)
    chk(lambda: rws[0]["decision"] == "in_bundle" and "WB-pipeline-ledger-1" in rws[0]["why"] and not ln,
        "lane: a member of a live bundle reads in_bundle and launches nothing (%s)" % rws[0])
    over = W.overlay({"Y": {"live": [], "ended": []}}, ["Y", "Z"],
                     {"WB-1": {"id": "WB-1", "state": "live", "members": ["Y", "Z"], "units": [{"unit": "u1"}]}},
                     live=lambda u: True)
    chk(lambda: over["Y"]["bundle"] == "WB-1" and over["Z"]["bundle"] == "WB-1",
        "overlay: every member of a live bundle carries its id")
    over2 = W.overlay({}, ["Y"], {"WB-1": {"id": "WB-1", "state": "ended", "members": ["Y"], "units": [{"unit": "u1"}]}},
                      live=lambda u: False)
    chk(lambda: "bundle" not in over2["Y"] and over2["Y"]["ended"] == ["u1"],
        "overlay: an ended bundle's units read ended on each member, so its own run count goes on")


# ---- part 3: the worker's context guard -----------------------------------------------------------------------------

def t_context_reads_the_own_session():
    W = WB()
    d = os.path.join(TMP, "ctx")
    os.makedirs(d, exist_ok=True)
    tr = os.path.join(d, "s.jsonl")
    with open(tr, "w") as f:
        f.write(json.dumps({"message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 10,
                            "cache_read_input_tokens": 600000, "cache_creation_input_tokens": 0, "output_tokens": 5}}}) + "\n")
        f.write(json.dumps({"isSidechain": True, "message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 1}}}) + "\n")
    outs = os.path.join(d, "runs")
    os.makedirs(outs, exist_ok=True)
    with open(os.path.join(outs, "a.out.json"), "w") as f:
        f.write('{"modelUsage":{"claude-opus-5-5":{"contextWindow":1000000,"canonicalModel":"claude-opus-5-5"}}}')
    r = W.context_reading(tr, outs)
    chk(lambda: r["tokens"] == 600015 and r["window"] == 1000000 and r["verdict"] == "SAVE AND RESTART",
        "context: over half of a measured window reads SAVE AND RESTART (%s)" % r)
    with open(tr, "a") as f:
        f.write(json.dumps({"message": {"model": "claude-opus-5-5", "usage": {"input_tokens": 200000}}}) + "\n")
    chk(lambda: W.context_reading(tr, outs)["verdict"] == "GO ON", "context: under half reads GO ON")
    r2 = W.context_reading(tr, os.path.join(d, "empty"))
    chk(lambda: r2["verdict"] == "UNMEASURED" and r2["window"] is None and r2["why"],
        "context: no window on record reads UNMEASURED with its cause, never a guessed window (%s)" % r2)
    r3 = W.context_reading(os.path.join(d, "none.jsonl"), outs)
    chk(lambda: r3["verdict"] == "UNMEASURED" and r3["tokens"] is None, "context: no transcript reads UNMEASURED")


# ---- part 4: restart and keep going ---------------------------------------------------------------------------------

def bundle_rec(W, members, at=NOW, units=None, outcomes=None, state="live"):
    rec = W.new_record("pipeline:ledger", members, "why", "workshop", at)
    rec.update(state=state, units=units or [{"unit": "u-first", "at": at, "kind": "launch", "ended_before": 0}],
               outcomes=outcomes or {})
    return W.store_write(rec)


def facts_of(**kw):
    """member facts as read_members returns them: {id: {state, wait_until, wait_ts, refusal, refusal_ts}}"""
    out = {}
    for i, f in kw.items():
        out[i] = dict({"state": "proposed", "wait_until": None, "wait_ts": None, "refusal": None, "refusal_ts": None}, **f)
    return out


def run_rec(W, rec, unit="u-first", result="success (exit 0)", kind=None):
    r = {"unit": unit, "item": rec["lead"], "seat": "BENCH", "at": NOW + 10, "result": result,
         "env": {W.ENV: rec["id"]}, "next_act_owner": "list_dispatch", "model": "opus"}
    if kind:
        r["continued_from"] = "u-first"
    return r


def t_outcomes_are_read_from_the_ledger():
    W = WB()
    rec = bundle_rec(W, ["O1", "O2", "O3", "O4", "O5", "O6"])
    rec["sort_closed"] = ["O6"]
    f = facts_of(O1={"state": "done"}, O2={"state": "dropped"},
                 O3={"refusal": "REFUSED BY BUNDLE: not this system", "refusal_ts": NOW + 5},
                 O4={"wait_until": "2099-01-01T00:00:00Z", "wait_ts": NOW + 6}, O5={}, O6={"state": "done"})
    o = W.outcomes(rec, f, NOW + 100)
    chk(lambda: [o[i]["outcome"] for i in rec["members"]] == ["fixed", "dropped", "refused", "waits", "open",
                                                             "already_fixed"], "outcomes: %s" % o)
    chk(lambda: "not this system" in o["O3"]["why"], "outcomes: a refusal keeps its reason")
    old = facts_of(O3={"refusal": "REFUSED BY BUNDLE: old", "refusal_ts": NOW - 50},
                   O4={"wait_until": "2099-01-01T00:00:00Z", "wait_ts": NOW - 50})
    o2 = W.outcomes(rec, old, NOW + 100)
    chk(lambda: o2["O3"]["outcome"] == "open" and o2["O4"]["outcome"] == "open",
        "outcomes: a refusal or wait from before the bundle began is no outcome of it")
    o3 = W.outcomes(rec, facts_of(O1={"state": "done", "close_ts": NOW - 50}), NOW + 100)
    chk(lambda: o3["O1"]["outcome"] == "already_fixed" and "before" in o3["O1"]["why"],
        "outcomes: a member closed done before the bundle began is no fix of it (%s)" % o3["O1"])
    chk(lambda: W.outcomes(rec, {"O1": None}, NOW)["O1"]["outcome"] == "unread",
        "outcomes: a member that could not be read is unread, never open or fixed")


def t_restart_until_each_member_has_an_outcome():
    W = WB()
    import left_open_continue as LOC
    rec = bundle_rec(W, ["P1", "P2", "P3"])
    f = facts_of(P1={"state": "done"}, P2={}, P3={})
    for res, what in (("success (exit 0)", "a success"), ("failed (exit 1)", "a death"),
                      ("killed by the spend watchdog at its cap", "a spend stop")):
        r = run_rec(W, rec, result=res)
        p = LOC.plan(r, {"state": "done", "notes": []}, f, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})
        chk(lambda: p["act"] == "continue" and p["target"] == "P2" and p.get("bundle") == rec["id"],
            "restart: after %s with open members the bundle restarts on the first open one (%s)" % (what, p))
    r = run_rec(W, rec, result="killed: stopped by the Conductor (pipe stop --kill)")
    p = LOC.plan(r, {"state": "proposed", "notes": []}, f, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p["act"] == "none" and "hand" in p["why"], "restart: a run stopped by hand is not restarted (%s)" % p)
    r = run_rec(W, rec, result="killed: signal (killed SIGKILL)")
    p = LOC.plan(r, {"state": "proposed", "notes": []}, f, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p["act"] == "continue", "restart: a death by signal restarts (%s)" % p.get("why"))
    held = dict({k: (lambda a: None) for k in LOC.GATES}, held=lambda m: "HELD BY OWNER")
    r = run_rec(W, rec)
    r["env"]["RM_CONTROL_MOD"] = "FlowWorks"
    p = LOC.plan(r, {"state": "proposed", "notes": []}, f, now=NOW + 100, gates=held)
    chk(lambda: p["act"] == "none" and "HELD" in p["why"], "restart: an owner hold stops the restart")
    W.note_end(rec["id"], p["bundle_plan"], "u-first", NOW + 100, say=lambda line: None)
    chk(lambda: W.store_read(rec["id"])["state"] == "gated", "restart: a restart a gate refused leaves the bundle gated")
    over = W.overlay({}, ["P2"], {rec["id"]: W.store_read(rec["id"])}, live=lambda u: False)
    chk(lambda: over["P2"].get("bundle_resume") == rec["id"] and "bundle" not in over["P2"],
        "restart: a gated bundle's open member is the lane's again, with one more run owed")
    import list_dispatch as LD
    st = {"items": {"P2": {"attempts": [{"at": NOW, "unit": "u-first", "model": "opus", "cap": 120, "kind": "work"}]}}}
    facts = {"items": {"P2": {"state": "proposed", "effect": "cmd:x", "verdict": "fails", "events": 1, "out": "red"}},
             "runs": over, "recent": None}
    rws, ln = LD.decide({"enabled": True, "max_live": 2}, st, facts, NOW + 200)
    chk(lambda: rws[0]["decision"] == "launch", "restart: once the gate lifts the lane launches it again (%s)" % rws[0])
    rc, newer = W.launch_bundle(rec["system"], ["P2"], {"P2": item("P2")}, "again", "workshop", now=NOW + 300,
                                launcher=lambda r, b: (0, "DETACHED u-z", "u-z"))
    chk(lambda: rc == 0 and W.store_read(rec["id"])["state"] == "replaced",
        "restart: a new bundle of the system replaces the gated one (%s)" % W.store_read(rec["id"])["state"])
    W.store_write(dict(newer, state="ended"))
    sid, fresh, _ = LOC.resume_choice(run_rec(W, rec), {"target": "P2", "bundle": rec["id"]}, NOW)
    chk(lambda: sid is None and "state file" in str(fresh), "restart: always fresh, never a resume (%s)" % fresh)
    h = LOC.header(run_rec(W, rec), {"n": 2, "target": "P2", "bundle": rec["id"], "open_lane": ["P2", "P3"],
                                     "state_file": rec["state_file"]}, NOW)
    chk(lambda: rec["state_file"] in h and rec["id"] in h and "a day" not in h,
        "restart: the header names the state file and the bundle, and no daily count (%s)" % h[:200])


def t_finish_writes_the_bundles_end():
    """part of restart-until-each-member-has-an-outcome: finish's step plans from the clone's member read and writes the
    record before the kick"""
    W = WB()
    import left_open_continue as LOC
    import detached_helper as DH
    chk(lambda: DH.runs_dir().startswith(TMP), "finish test: the run records are the throwaway ones (%s)" % DH.runs_dir())
    rec = bundle_rec(W, ["F1", "F2"])
    r = run_rec(W, rec)
    DH.write_record(dict(r, status="finished"))
    kicked = []
    p, line = LOC.at_finish(r, {"state": "proposed", "notes": []}, TMP, NOW + 100,
                            continuer=lambda rr, q: kicked.append(q) or "continue kicked",
                            states_reader=lambda clone, ids: facts_of(F1={"state": "done"}, F2={}))
    on = W.store_read(rec["id"])
    chk(lambda: p["act"] == "continue" and kicked and on["state"] == "restarting" and on["outcomes"]["F1"]["outcome"] == "fixed",
        "finish: plans the restart, kicks it and writes the record restarting with outcomes (%s / %s)" % (line, on["state"]))
    chk(lambda: "bundle_plan" not in (DH.read_record(r["unit"]) or {}).get("continue_plan", {}) and
        (DH.read_record(r["unit"]) or {}).get("continue_plan", {}).get("bundle") == rec["id"],
        "finish: the run record's continue_plan names the bundle")
    p2, line2 = LOC.at_finish(r, {"state": "proposed", "notes": []}, TMP, NOW + 100,
                              continuer=lambda rr, q: "x", states_reader=lambda clone, ids: 1 / 0)
    chk(lambda: p2["act"] == "alarm" and "could not be read" in p2["why"],
        "finish: members that cannot be read raise an alarm, never a silent end (%s)" % line2)


def t_a_restart_that_ended_no_member_raises():
    W = WB()
    import left_open_continue as LOC
    units = [{"unit": "u-first", "at": NOW, "kind": "launch", "ended_before": 0},
             {"unit": "u-second", "at": NOW + 50, "kind": "restart", "ended_before": 1}]
    rec = bundle_rec(W, ["Q1", "Q2"], units=units)
    f = facts_of(Q1={"state": "done"}, Q2={})
    r = run_rec(W, rec, unit="u-second", kind="restart")
    p = LOC.plan(r, {"state": "proposed", "notes": []}, f, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p["act"] == "alarm" and "Q2" in p["why"] and "u-second" in p["why"],
        "progress guard: a restart that ended no member raises, naming the open members and the unit (%s)" % p)
    f2 = facts_of(Q1={"state": "done"}, Q2={"refusal": "REFUSED BY BUNDLE: x", "refusal_ts": NOW + 60})
    p2 = LOC.plan(r, {"state": "proposed", "notes": []}, f2, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p2["act"] == "none" and "every member" in p2["why"], "progress guard: a restart that ended one goes on")
    units1 = [{"unit": "u-first", "at": NOW, "kind": "launch", "ended_before": 0}]
    rec1 = bundle_rec(W, ["Q3", "Q4"], units=units1)
    p3 = LOC.plan(run_rec(W, rec1), {"state": "proposed", "notes": []}, facts_of(Q3={}, Q4={}), now=NOW + 100,
                  gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p3["act"] == "continue", "progress guard: the first run that ended none is restarted once (%s)" % p3)
    import inspect
    chk(lambda: "bundle" in inspect.getsource(LOC.recheck), "progress guard: recheck reads the bundle rule")


def _stop_store(name):
    """A control store of this test's own (RM_CONTROL_DB), fresh, for stop orders shaped as the live ones are."""
    import control as C
    p = os.path.join(TMP, "control-%s.db" % name)
    for x in os.listdir(TMP):
        if x.startswith("control-%s.db" % name):
            os.unlink(os.path.join(TMP, x))
    os.environ["RM_CONTROL_DB"] = p
    C.init(p)
    return C


def _ordered_run(C, unit, how):
    """The run `unit` admitted and started; `how` reaches it as the live stops did, and the run ends. how: account
    (control.order_runs, the account end's save order ct_000209), stop / stop_end (`pipe stop --at-easy-spot`, with
    --end for stop_end), unread (an account order the run never read), warn (the account's warning), withdrawn."""
    a = C.admit({"family": "detached", "unit": unit, "mod": "FlowWorks"})
    C.condition(a["run"])
    if how in ("account", "unread", "warn", "withdrawn"):
        o = C.order_runs([unit], "warn" if how == "warn" else "at_easy_spot", "ACCOUNT END, the save order at the line")
        if how == "withdrawn":
            C.withdraw_orders([o["id"]], "taken back")
    elif how in ("stop", "stop_end"):
        C.stop(unit, "at_easy_spot", "the Conductor stops it", escalator=lambda *x: "-",
               then="end" if how == "stop_end" else "continue")
    if how != "unread":
        C.hook(unit=unit)       # the run's PostToolUse hook delivers the order
    C.ended(a["run"], "success")


def _stopped_restart(W, tag, how=None, result="success (exited 0)", status="finished", units_extra=()):
    """A bundle of two members, one done before its restart `rm-wb-<tag>-r1`; that restart ends no member."""
    unit = "rm-wb-%s-r1" % tag
    units = [{"unit": "rm-wb-%s-first" % tag, "at": NOW, "kind": "launch", "ended_before": 0},
             {"unit": unit, "at": NOW + 50, "kind": "restart", "ended_before": 1}] + list(units_extra)
    rec = bundle_rec(W, ["S%s1" % tag, "S%s2" % tag], units=units)
    f = facts_of(**{"S%s1" % tag: {"state": "done"}, "S%s2" % tag: {}})
    C = _stop_store(tag)
    if how:
        _ordered_run(C, unit, how)
    r = dict(run_rec(W, rec, unit=unit, result=result, kind="restart"), status=status)
    return rec, f, r


def _plan(LOC, r, f):
    return LOC.plan(r, {"state": "proposed", "notes": []}, f, now=NOW + 100, gates={k: (lambda a: None) for k in LOC.GATES})


GUARD_TEXT = "ended no member (still open: %s); a restart that ends none is not restarted again"


def t_a_restart_cut_short_from_outside_is_restarted():
    """promise a-restart-cut-short-from-outside-is-restarted: a restart run whose end was not the work's own (an account
    end, a stop by the owner or the Conductor that carries the work on, a kill, a timeout, a run that never started)
    is restarted and does not count for the progress guard (failure_class reads its end). A hand kill keeps act none;
    a stop with --end keeps the guard. Seen live 2026-11-26 3:35 AM PST: bundle WB-mod-FlowWorks-20261126-052154, its
    restart stopped at an easy spot by the account end's order ct_000209, raised DETACHED_CONTINUE_LIMIT_REACHED."""
    W = WB()
    import left_open_continue as LOC
    keep = os.environ.get("RM_CONTROL_DB")
    try:
        for tag, how, result, status in (("acct", "account", "success (exited 0)", "finished"),
                                          ("stop", "stop", "success (exited 0)", "finished"),
                                          ("kill", None, "killed: signal (SIGKILL)", "finished"),
                                          ("tout", None, "timeout (1800 s)", "finished"),
                                          ("never", None, "launch refused: the clone pool is full", "launch_failed")):
            rec, f, r = _stopped_restart(W, tag, how, result, status)
            p = _plan(LOC, r, f)
            q = p.get("bundle_plan") or {}
            chk(lambda: q.get("act") == "restart" and q.get("target") == "S%s2" % tag and p["act"] == "continue",
                "outside end (%s): a restart that ended no member but was cut short from outside is restarted (%s / %s)"
                % (tag, p.get("act"), q.get("why")))
            chk(lambda: "not the work's own" in str(q.get("why")),
                "outside end (%s): the plan says the end was not the work's own (%s)" % (tag, q.get("why")))
        rec, f, r = _stopped_restart(W, "hand", None, "killed: by the Conductor (pipe stop --kill)", "finished")
        p = _plan(LOC, r, f)
        chk(lambda: p["act"] == "none" and p["bundle_plan"]["act"] == "none" and "by hand" in p["why"],
            "outside end: a stop by hand (HAND_KILL_RX) keeps act none (%s)" % p.get("why"))
        rec, f, r = _stopped_restart(W, "end", "stop_end")
        p = _plan(LOC, r, f)
        chk(lambda: p["act"] == "alarm" and GUARD_TEXT % "Send2" in p["why"],
            "outside end: a stop with --end ends the work, so the progress guard still raises (%s)" % p.get("why"))
    finally:
        if keep is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = keep


def t_a_restart_that_ended_by_itself_with_no_member_ended_raises():
    """promise a-restart-that-ended-by-itself-with-no-member-ended-raises: a restart run that ended by itself and ended
    no member raises, with the same alarm text; an order it never read, a warning or a withdrawn order is not its end.
    The guard against a bundle that restarts without end stays: after a restart cut short from outside is restarted,
    the first restart that ends by itself with no member ended raises. A store that cannot be read keeps the guard."""
    W = WB()
    import left_open_continue as LOC
    keep = os.environ.get("RM_CONTROL_DB")
    try:
        for tag, how in (("self", None), ("unread", "unread"), ("warn", "warn"), ("wdrawn", "withdrawn")):
            rec, f, r = _stopped_restart(W, tag, how)
            p = _plan(LOC, r, f)
            chk(lambda: p["act"] == "alarm" and ("restart rm-wb-%s-r1 of bundle %s " % (tag, rec["id"])) in p["why"]
                and GUARD_TEXT % ("S%s2" % tag) in p["why"],
                "ended by itself (%s): a restart that ended no member raises, with the alarm's text (%s)"
                % (tag, p.get("why")))
        # endless: the restart cut short is restarted once; its successor ends by itself, ending none, and raises
        rec, f, r = _stopped_restart(W, "loop", "account")
        p = _plan(LOC, r, f)
        chk(lambda: p["bundle_plan"]["act"] == "restart", "endless: the cut-short restart is restarted (%s)" % p.get("why"))
        W.note_restart(rec["id"], "rm-wb-loop-r2", NOW + 200, ended_before=p["bundle_plan"]["ended_now"])
        r2 = dict(run_rec(W, rec, unit="rm-wb-loop-r2", kind="restart"), status="finished")
        p2 = _plan(LOC, r2, f)
        chk(lambda: p2["act"] == "alarm" and GUARD_TEXT % "Sloop2" in p2["why"],
            "endless: the next restart that ends by itself with no member ended raises at once (%s)" % p2.get("why"))
        rec, f, r = _stopped_restart(W, "blind", "account")
        os.environ["RM_CONTROL_DB"] = TMP       # a folder: the store cannot be read
        p = _plan(LOC, r, f)
        chk(lambda: p["act"] == "alarm" and "could not be read" in p["why"],
            "blind: a store that cannot be read sees no stop, raises, and says so (%s)" % p.get("why"))
    finally:
        if keep is None:
            os.environ.pop("RM_CONTROL_DB", None)
        else:
            os.environ["RM_CONTROL_DB"] = keep


def _step(LOC, unit, now, launch_fn, reader=lambda t: {"state": "proposed"}):
    """LOC.run as the continuation unit runs it, offline: no gate, no account end, the fake launch."""
    keep = LOC.account_end_wait
    LOC.account_end_wait = lambda now, plan_dir=None, **kw: None
    try:
        return LOC.run(unit, now=now, launch_fn=launch_fn, gates={k: (lambda a: None) for k in LOC.GATES},
                       log_path=os.path.join(TMP, "conductor.log"), reader=reader)
    finally:
        LOC.account_end_wait = keep


def t_the_real_restart_path_keeps_the_progress_guard():
    """part of a-restart-that-ended-no-member-raises, through the real path (finish -> the continuation step ->
    note_restart), not hand-built units: the restart's unit must carry the count that ended before it began."""
    W = WB()
    import left_open_continue as LOC
    import detached_helper as DH
    rec = bundle_rec(W, ["G1", "G2", "G3"], units=[{"unit": "u-g-first", "at": NOW, "kind": "launch", "ended_before": 0}])
    f = facts_of(G1={"state": "done"}, G2={}, G3={})
    r = run_rec(W, rec, unit="u-g-first")
    DH.write_record(dict(r, status="finished"))
    p, line = LOC.at_finish(r, {"state": "done", "notes": []}, TMP, NOW + 100, continuer=lambda rr, q: "continue kicked",
                            states_reader=lambda clone, ids: f)
    got = _step(LOC, "u-g-first", NOW + 150, lambda *a, **k: (0, "DETACHED u-g-second"))
    unit = next((u for u in W.store_read(rec["id"])["units"] if u["unit"] == "u-g-second"), {})
    chk(lambda: got["act"] == "continued" and unit.get("ended_before") == 1,
        "progress guard, real path: the restart's unit records the 1 member ended before it (%s / %s)" % (got, unit))
    r2 = run_rec(W, rec, unit="u-g-second", kind="restart")
    p2 = LOC.plan(r2, {"state": "proposed", "notes": []}, f, now=NOW + 300, gates={k: (lambda a: None) for k in LOC.GATES})
    chk(lambda: p2["act"] == "alarm", "progress guard, real path: that restart, ending none, raises (%s)" % p2.get("act"))


def t_a_live_bundle_takes_its_homes_new_tickets_at_restart():
    """promise a-live-bundle-takes-its-homes-new-tickets-at-restart: a ready ticket of a home whose bundle is live reads
    bundle_live, and the lane's applied tick writes it on the bundle's record (waiting). The bundle's next restart takes
    each waiting ticket that is still open into its members, and the restart's brief names it; a waiting ticket that
    closed meanwhile is not taken, and a bundle that ends takes none (the lane's next bundle starts it)."""
    W = WB()
    import left_open_continue as LOC
    import detached_helper as DH
    import list_dispatch as LD
    rec = bundle_rec(W, ["K1", "K2"], units=[{"unit": "u-k-first", "at": NOW, "kind": "launch", "ended_before": 0}])
    live = {"pipeline:ledger": rec["id"], "pipeline:remote": "WB-pipeline-remote-20261127-000000"}
    rows = [{"item": "N1", "decision": "launch"}, {"item": "N2", "decision": "launch"},
            {"item": "R1", "decision": "launch"}, {"item": "O1", "decision": "launch"}]
    systems = {"N1": "pipeline:ledger", "N2": "pipeline:ledger", "R1": "pipeline:remote", "O1": "pipeline:other"}
    rows, launches = W.group(rows, ["N1", "N2", "R1", "O1"], systems, live, join={"J1": "pipeline:ledger"})
    waits = W.waiting_of(rows, {"J1": "pipeline:ledger", "X1": "item:X1"}, live)
    chk(lambda: waits.get(rec["id"]) == ["J1", "N1", "N2"] and "N1" not in launches,
        "takes new tickets: the bundle_live rows and the joining tickets of a live home wait on its bundle (%s)" % waits)
    LD._bundle_waits(rows, {"join": {"J1": "pipeline:ledger"}, "bundles_live": live})
    got = W.store_read(rec["id"])
    chk(lambda: got.get("waiting") == ["J1", "N1", "N2"],
        "takes new tickets: the lane's tick writes them on the local record (%s)" % got.get("waiting"))
    chk(lambda: set(W.members_of_run(run_rec(W, rec, unit="u-k-first"))) == {"K1", "K2", "J1", "N1", "N2"},
        "takes new tickets: finish reads the waiting tickets beside the members (%s)"
        % W.members_of_run(run_rec(W, rec, unit="u-k-first")))
    f = facts_of(K1={"state": "done"}, K2={}, N1={}, N2={"state": "done"}, J1={})
    r = run_rec(W, rec, unit="u-k-first")
    DH.write_record(dict(r, status="finished"))
    p, line = LOC.at_finish(r, {"state": "done", "notes": []}, TMP, NOW + 100, continuer=lambda rr, q: "continue kicked",
                            states_reader=lambda clone, ids: f)
    chk(lambda: p["act"] == "continue" and p.get("bundle_join") == ["J1", "N1"] and "N2" not in p["open_lane"]
        and "J1" in LOC.header(r, p, NOW + 100),
        "takes new tickets: the restart plan takes the open waiting tickets and its brief names them (%s / %s)"
        % (p.get("bundle_join"), p.get("open_lane")))
    got = _step(LOC, "u-k-first", NOW + 150, lambda *a, **k: (0, "DETACHED u-k-second"))
    b = W.store_read(rec["id"])
    chk(lambda: got["act"] == "continued" and b["members"] == ["K1", "K2", "J1", "N1"] and not b.get("waiting"),
        "takes new tickets: at the restart the bundle's members take them (%s / %s)" % (b["members"], b.get("waiting")))
    unit = next((u for u in b["units"] if u["unit"] == "u-k-second"), {})
    chk(lambda: unit.get("ended_before") == 1, "takes new tickets: the progress guard counts the old members only (%s)" % unit)
    # a bundle that ends takes none: its waiting tickets start the lane's next bundle
    rec2 = bundle_rec(W, ["E1"], units=[{"unit": "u-e-first", "at": NOW, "kind": "launch", "ended_before": 0}])
    W.note_waiting(rec2["id"], ["E2"], NOW + 5)
    f2 = facts_of(E1={"state": "done"}, E2={})
    r2 = run_rec(W, rec2, unit="u-e-first")
    DH.write_record(dict(r2, status="finished"))
    p2, _l = LOC.at_finish(r2, {"state": "done", "notes": []}, TMP, NOW + 100, continuer=lambda rr, q: "continue kicked",
                           states_reader=lambda clone, ids: f2)
    chk(lambda: p2["act"] == "none" and W.store_read(rec2["id"])["members"] == ["E1"],
        "takes new tickets: a bundle that ends takes no waiting ticket (%s)" % p2.get("why"))
    chk(lambda: W.note_waiting("WB-pipeline-remote-20261127-000000", ["R1"], NOW) is None,
        "takes new tickets: a bundle whose record is not in this store is not written")
    # the lane's real tick: an applied tick runs the step, a dry tick writes nothing
    os.environ["RM_LIST_DISPATCH_DIR"] = os.path.join(TMP, "list_dispatch")
    seen = []
    facts = {"items": {}, "runs": {}, "other_live": 0, "systems": {}, "join": {"J9": "pipeline:ledger"},
             "bundles_live": {"pipeline:ledger": rec["id"]}}
    fx = {"facts": lambda st: facts, "account": lambda: (True, ""), "need": lambda *a: None,
          "bundle_waits": lambda rows, fa, now: seen.append((now, sorted((fa.get("join") or {}))))}
    cfg = {"enabled": True, "max_live": 2, "max_chain_depth": 2, "max_runs_per_item": 2, "max_never_started": 2,
           "sonnet_cap_usd": 5, "opus_cap_usd": 12, "seat": "BENCH"}
    LD.tick(dict(cfg), apply=False, fx=fx, now=NOW + 400)
    LD.tick(dict(cfg), apply=True, fx=fx, now=NOW + 500)
    chk(lambda: seen == [(NOW + 500, ["J9"])],
        "takes new tickets: the applied tick runs the step and the dry tick does not (%s)" % seen)


def t_a_restart_that_never_starts_leaves_the_bundle_gated():
    """part of restart-until-each-member-has-an-outcome: a restart refused after finish planned it (`pipe off
    family:left_open_continue` on the kick, the step's own recheck, a refused launch) must not leave the bundle
    `restarting`, a live state that holds every member out of the lane with no run."""
    W = WB()
    import left_open_continue as LOC
    import detached_helper as DH
    for tag, how in (("k", "kick"), ("c", "recheck"), ("l", "launch")):
        ids = ["H%s1" % tag, "H%s2" % tag]
        first = "u-h%s-first" % tag
        rec = bundle_rec(W, ids, units=[{"unit": first, "at": NOW, "kind": "launch", "ended_before": 0}])
        f = facts_of(**{ids[0]: {"state": "done"}, ids[1]: {}})
        r = run_rec(W, rec, unit=first)
        DH.write_record(dict(r, status="finished"))
        kick = "continue refused by control: pipe off family:left_open_continue" if how == "kick" else "continue kicked x"
        LOC.at_finish(r, {"state": "done", "notes": []}, TMP, NOW + 100, continuer=lambda rr, q: kick,
                      states_reader=lambda clone, ids_: f)
        if how == "recheck":
            _step(LOC, first, NOW + 150, lambda *a, **k: (0, "DETACHED u-never"), reader=lambda t: {"state": "done"})
        elif how == "launch":
            _step(LOC, first, NOW + 150, lambda *a, **k: (2, "refused: the clone pool is full"))
        st = W.store_read(rec["id"])["state"]
        chk(lambda: st == "gated", "restart never started (%s refused): the bundle reads gated, not %s" % (how, st))


def t_a_bundle_with_every_outcome_ends():
    W = WB()
    rec = bundle_rec(W, ["E1", "E2"])
    lines = []
    f = facts_of(E1={"state": "done"}, E2={"refusal": "REFUSED BY BUNDLE: needs the owner's flight test",
                                          "refusal_ts": NOW + 5})
    p = W.plan_restart(rec, f, run_rec(W, rec), NOW + 100)
    chk(lambda: p["act"] == "end", "end: every member has an outcome (%s)" % p)
    W.note_end(rec["id"], p, "u-first", NOW + 100, say=lines.append)
    on = W.store_read(rec["id"])
    chk(lambda: on["state"] == "ended" and on["outcomes"]["E2"]["outcome"] == "refused",
        "end: the record reads ended, with each outcome")
    chk(lambda: len(lines) == 2 and "E2" in lines[0] and "flight test" in lines[0],
        "end: each refusal goes to the Conductor log with its reason, once (%s)" % lines)
    chk(lambda: "ENDED" in lines[1] and rec["id"] in lines[1], "end: one line says the bundle ended (%s)" % lines[1:])
    W.note_end(rec["id"], p, "u-first", NOW + 200, say=lines.append)
    chk(lambda: len(lines) == 2, "end: a second end says nothing again")
    rec2 = bundle_rec(W, ["E3"])
    W.note_restart(rec2["id"], "u-new", NOW + 300, ended_before=0)
    on2 = W.store_read(rec2["id"])
    chk(lambda: on2["state"] == "live" and on2["restarts"] == 1 and on2["units"][-1]["unit"] == "u-new",
        "restart: the record takes the new unit and counts the restart")
    rec3 = bundle_rec(W, ["E4"], state="gated")
    W.note_restart(rec3["id"], "u-late", NOW + 300, ended_before=0)
    on3 = W.store_read(rec3["id"])
    chk(lambda: on3["state"] == "gated" and on3["units"][-1]["unit"] == "u-late" and on3["units"][-1].get("late"),
        "restart: a step that starts after the bundle was gated records its unit and leaves the state (%s)" % on3["state"])


def t_a_refused_member_is_stopped_with_its_reason():
    import list_dispatch as LD
    st = {"items": {"R9": {"attempts": [{"at": NOW, "unit": "u-b", "model": "opus", "cap": 120, "kind": "work"}]}}}
    facts = {"items": {"R9": {"state": "proposed", "effect": "cmd:x", "verdict": "fails", "events": 1, "out": "red"}},
             "runs": {"R9": {"live": [], "ended": ["u-b"], "bundle_refused": {"id": "WB-x", "why":
                                                                              "REFUSED BY BUNDLE: needs his flight test"}}},
             "recent": None}
    rws, ln = LD.decide({"enabled": True, "max_live": 2}, st, facts, NOW + 100)
    chk(lambda: rws[0]["decision"] == "stopped" and "needs his flight test" in rws[0]["why"]
        and "flight test" in rws[0]["need"]["why_not_recovered"] and not ln,
        "lane: a member its bundle refused reads stopped, and its Needs Conductor line quotes the refusal (%s)" % rws[0])
    st["items"]["R9"]["attempts"] = []      # what `list_dispatch.py clear R9` leaves (its attempts go under `cleared`)
    rws, ln = LD.decide({"enabled": True, "max_live": 2}, st, facts, NOW + 200)
    chk(lambda: rws[0]["decision"] != "stopped" and "R9" in ln,
        "lane: a refused member that the Conductor cleared may run again (%s)" % rws[0])


# ---- part 5: the live pass ------------------------------------------------------------------------------------------

def t_live_pass_takes_a_free_game_or_says_unrun():
    W = WB()
    rec = bundle_rec(W, ["V1"])
    asked, ran = [], []

    def query(g):
        asked.append(g)
        return {"ArchBig": (75, "ArchBig: held by rm-x for a visit"), "ArchSmall": (0, "ArchSmall: FREE")}[g]

    def runner(argv):
        ran.append(argv)
        return 0
    rc = W.live_pass(rec["id"], "the lamp scene", ["python3", "scene.py", "--x"], query=query, runner=runner, now=NOW,
                     mach="archmagi")
    chk(lambda: rc == 0 and asked == ["ArchBig", "ArchSmall"] and ran and "ArchSmall" in ran[0] and "run" in ran[0]
        and ran[0][-3:] == ["python3", "scene.py", "--x"], "live: ArchBig held, so the check runs on ArchSmall under game_lock run (%s)" % ran)
    on = W.store_read(rec["id"])
    chk(lambda: on["live_runs"][-1]["game"] == "ArchSmall" and on["live_runs"][-1]["rc"] == 0,
        "live: the record keeps the game and the check's exit")
    ran.clear()
    rc2 = W.live_pass(rec["id"], "the lamp scene", ["python3", "scene.py"], query=lambda g: (
        {"ArchBig": 3, "ArchSmall": 2}[g], "%s: answer" % g), runner=runner, now=NOW, mach="archmagi")
    on = W.store_read(rec["id"])
    last = on["live_runs"][-1]
    chk(lambda: rc2 == 4 and not ran and last.get("unrun") and last["cmd"] == "python3 scene.py"
        and "ArchBig" in str(last["answers"]) and "ArchSmall" in str(last["answers"]),
        "live: no free game runs nothing and records UNRUN with the exact command and each game's answer (%s)" % last)
    # measured 2026-11-25: argparse.REMAINDER after the bundle id swallowed --for, so the real command line was refused
    o = W.parse(["live", "WB-x", "--for", "the lamp scene", "--", "python3", "-c", "print(1)"])
    chk(lambda: o.what == "the lamp scene" and o.cmd == ["python3", "-c", "print(1)"] and o.bundle == "WB-x",
        "live: the command line parses --for and the command after -- (%s)" % vars(o))



def t_live_pass_asks_the_games_of_this_machine():
    """2026-11-27: on SteveDesktop the live pass asked ArchBig and ArchSmall, both refused there as games on archmagi,
    so every live check of a bundle that the lane placed on SteveDesktop read UNRUN with Steve1 and Steve2 free."""
    W = WB()
    rec = bundle_rec(W, ["V2"])
    asked, ran = [], []

    def query(g):
        asked.append(g)
        return {"Steve1": (75, "Steve1: held by rm-x"), "Steve2": (0, "Steve2: FREE")}.get(g, (2, "%s: refused" % g))

    def runner(argv):
        ran.append(argv)
        return 0
    rc = W.live_pass(rec["id"], "the lamp scene", ["python3", "scene.py"], query=query, runner=runner, now=NOW,
                     mach="stevedesktop")
    chk(lambda: rc == 0 and asked == ["Steve1", "Steve2"] and ran and ran[0][ran[0].index("run") + 1] == "Steve2",
        "live: on SteveDesktop the pass asks Steve1, then Steve2, and runs on the free one (%s, %s)" % (asked, ran))
    saved = os.environ.get("RM_HOST")
    try:
        os.environ["RM_HOST"] = "stevedesktop"
        here = W.games_here()
        os.environ["RM_HOST"] = "archmagi"
        there = W.games_here()
    finally:
        if saved is None:
            os.environ.pop("RM_HOST", None)
        else:
            os.environ["RM_HOST"] = saved
    chk(lambda: here == ("Steve1", "Steve2") and there == ("ArchBig", "ArchSmall"),
        "live: the games are this machine's, from game_names (%s, %s)" % (here, there))

# ---- part 6: the Maturation Pipeline's road back is one bundle ------------------------------------------------------

def t_the_maturation_road_back_is_one_bundle():
    W = WB()
    items = {"MT_RED": item("MT_RED", home="mod:FlowWorks", effect="cmd:python3 x_accept.py"),
             "MT_NOTEST": item("MT_NOTEST", home="mod:FlowWorks"),
             "MT_WAITS": item("MT_WAITS", home="mod:FlowWorks", effect="cmd:y",
                              wait_until="2099-01-01T00:00:00Z"),
             "MT_ROAD": item("MT_ROAD", home="mod:FlowWorks", effect="cmd:z"),
             "OTHER_MOD": item("OTHER_MOD", home="mod:Pyrelands", effect="cmd:q")}
    def reading(it):
        h = (it.home or {}).get("home", "")
        return {"mod": h[4:] if h.startswith("mod:") else None}
    got = W.mod_members("FlowWorks", {"MT_ROAD"}, NOW, items=items, reading=reading, prose_of=lambda i: "",
                        refused={}, leased=lambda it: False, onboard=False)
    chk(lambda: got == ["MT_RED"], "maturation: a ready ticket of the mod with a test joins; no test, a wait, the road "
                                   "back's own and another mod's do not (%s)" % got)
    gated = W.store_write(dict(W.new_record("mod:FlowWorks", ["MT_OLD"], "why", "maturation", NOW - 900), state="gated"))
    rc, rec = W.holder_bundle("FlowWorks", "MT_ROAD", ["MT_ROAD"], ["MT_RED"], NOW)
    chk(lambda: W.store_read(gated["id"])["state"] == "replaced" and W.store_read(gated["id"])["replaced_by"] == rec["id"],
        "maturation: the holder's bundle carries on a gated bundle of its mod, which reads replaced")
    chk(lambda: rc == 0 and rec["system"] == "mod:FlowWorks" and rec["members"] == ["MT_ROAD", "MT_RED"]
        and rec["pipeline"] == "maturation" and W.store_read(rec["id"])["state"] == "launching",
        "maturation: the holder's road back and the joined tickets are one bundle of the mod (%s)" % rec.get("members"))
    rc2, why = W.holder_bundle("FlowWorks", "MT_ROAD", ["MT_ROAD"], [], NOW + 5)
    chk(lambda: rc2 == 2 and rec["id"] in why, "maturation: a mod with a live bundle launches no second (%s)" % why)
    note = W.holder_note(rec, items, {"MT_RED": "cmd:python3 x_accept.py"})
    chk(lambda: rec["id"] in note and rec["state_file"] in note and "roles/builder.md" in note and "MT_RED" in note
        and "write it after each group" in note and "a group is one member" in note and "work_bundle.py context" in note,
        "maturation: the holder's brief names the bundle, its state file, the role and each joined ticket")
    W.holder_launched(rec["id"], "rm-holder-9", NOW)
    chk(lambda: W.store_read(rec["id"])["state"] == "live" and W.store_read(rec["id"])["units"][0]["unit"] == "rm-holder-9",
        "maturation: the started holder is the bundle's run")
    W.holder_launched(rec["id"], None, NOW, "refused: off")
    chk(lambda: W.store_read(rec["id"])["state"] == "launch_failed", "maturation: a holder that never started fails the bundle")


# ---- part 7: the page ------------------------------------------------------------------------------------------------

def t_the_page_shows_each_live_bundle():
    W = WB()
    live = W.new_record("pipeline:docs", ["G1", "G2"], "why", "workshop", NOW)
    live.update(state="live", step="3 fix in order", restarts=2, units=[{"unit": "u-live", "at": NOW, "kind": "restart"}],
                outcomes={"G1": {"outcome": "fixed", "why": "closed done"}})
    dead = W.new_record("pipeline:hooks", ["H1"], "why", "workshop", NOW)
    dead.update(state="live", units=[{"unit": "u-dead", "at": NOW, "kind": "launch"}])
    ended = W.new_record("pipeline:ledger", ["J1"], "why", "workshop", NOW)
    ended.update(state="ended")
    page = W.page_rows(NOW + 60, bundles={b["id"]: b for b in (live, dead, ended)},
                       unit_live=lambda u: u == "u-live")
    ids = [r["id"] for r in page["rows"]]
    chk(lambda: page["state"] == "ok" and live["id"] in ids and dead["id"] in ids and ended["id"] not in ids,
        "page: one block per bundle that is not ended (%s)" % ids)
    r = next(x for x in page["rows"] if x["id"] == live["id"])
    chk(lambda: r["system"] == "pipeline:docs" and r["step"] == "3 fix in order" and r["restarts"] == 2
        and r["members"] == [("G1", "fixed"), ("G2", "no outcome yet")], "page: system, step, restarts, members (%s)" % r)
    d = next(x for x in page["rows"] if x["id"] == dead["id"])
    chk(lambda: "dead, no finish" in d["state"], "page: a live bundle whose unit is gone reads dead, no finish (%s)" % d)
    md, ht = "\n".join(W.page_md(page)), W.page_html(page)
    chk(lambda: all(x in md and x in ht for x in ("docs part of the pipeline", "1 of 2 tickets done", "3 fix in order",
                                                  "restarted 2 times", W.when(NOW))),
        "page: the markdown and the HTML both show the bundle by meaning (%s)" % md)
    # the owner, 2026-11-25: "summarize the meaningful outcome that a human needs to know, not lists of ticket names"
    import re
    mod = W.new_record("mod:ExplosiveKnockback", ["RIMMANDRAKE_BRUISE_KNOCKBACK_LANDING_ON_PAWN",
                                                  "RIMMANDRAKE_FLING_KNOCKBACK_CARRY_ON_OWN_ARC"], "why", "maturation", NOW)
    mod.update(state="live", step="live pass on RIMMANDRAKE_FLING_KNOCKBACK_CARRY_ON_OWN_ARC",
               units=[{"unit": "u-live", "at": NOW, "kind": "launch"}], raised={"why": "RIMMANDRAKE_X_Y_Z is stuck"},
               outcomes={"RIMMANDRAKE_BRUISE_KNOCKBACK_LANDING_ON_PAWN": {"outcome": "dropped"}})
    fails = [dict(W.new_record("mod:ExplosiveKnockback", ["RIMMANDRAKE_A_B_C"], "why", "maturation", NOW + i),
                  id="WB-mod-ExplosiveKnockback-2026112%d-180116" % i, state="launch_failed") for i in range(2)]
    pg = W.page_rows(NOW + 60, bundles={b["id"]: b for b in [live, dead, ended, mod] + fails},
                     unit_live=lambda u: u == "u-live")
    md2, ht2 = "\n".join(W.page_md(pg)), W.page_html(pg)
    tid = re.compile(r"\b[A-Z][A-Z0-9]+(?:_[A-Z0-9]+){2,}\b|\bWB-[A-Za-z0-9-]+|\d{4}-\d\d-\d\dT|\bUTC\b")
    chk(lambda: not tid.search(md2) and not tid.search(ht2), "page: no ticket name, bundle id or UTC stamp (%s)" %
        tid.findall(md2 + ht2)[:3])
    chk(lambda: "Explosive Knockback mod" in md2 and "1 of 2 tickets done" in md2 and "asked the Conductor" in md2,
        "page: a mod bundle reads by the mod's name, its tickets done and its call for help (%s)" % md2)
    live_lines = [x for x in md2.splitlines() if x.startswith("- **")]
    chk(lambda: len(live_lines) == 3, "page: one line per live bundle, none for an ended or failed one (%s)" % live_lines)
    chk(lambda: sum(1 for x in md2.splitlines() if "failed to launch" in x) == 1 and "2 failed to launch" in md2
        and "1 ended" in md2, "page: ended and failed launches are one count line (%s)" % md2)
    chk(lambda: all(len(x.split()) <= 40 for x in live_lines), "page: each bundle line is short (%s)" % live_lines)
    blind = W.page_rows(NOW, bundles=None, reader=lambda: 1 / 0)
    chk(lambda: blind["state"] == "unmeasured" and "UNMEASURED" in "\n".join(W.page_md(blind)) and
        "UNMEASURED" in W.page_html(blind), "page: a store that cannot be read is one UNMEASURED line, never empty")
    none = W.page_rows(NOW, bundles={})
    chk(lambda: "none" in "\n".join(W.page_md(none)), "page: no live bundle says none, looked")


def t_a_test_never_writes_the_real_store():
    """measured 2026-11-25: a holder selftest with no RM_WORK_BUNDLE_DIR wrote WB-mod-WreckedMachines into the real
    store, where it read as a live bundle"""
    W = WB()
    import subprocess as sp
    env = {k: v for k, v in os.environ.items() if k != "RM_WORK_BUNDLE_DIR"}
    env["RM_UNDER_SELFTEST"] = "1"
    r = sp.run([sys.executable, "-c", "import sys; sys.path.insert(0, %r); import work_bundle as W; W.store_dir()" % HERE],
               env=env, capture_output=True, text=True)
    chk(lambda: r.returncode != 0 and "RM_WORK_BUNDLE_DIR" in r.stderr, "store: a test process with no store of its own "
                                                                         "is refused by name (%s)" % r.stderr[-200:])


def t_the_conductor_ends_a_dead_bundle():
    """a-run-whose-finish-never-ran: the page names `work_bundle.py end` as the Conductor's way out"""
    W = WB()
    rec = bundle_rec(W, ["K1"])
    lines = []
    rc = W.end_bundle(rec["id"], "its unit died with finish never run", NOW + 10, say=lines.append)
    on = W.store_read(rec["id"])
    chk(lambda: rc == 0 and on["state"] == "ended" and on["ended_by_hand"]["why"] and lines and rec["id"] in lines[0],
        "end: the Conductor's end marks the bundle ended, with its reason, and says one line (%s)" % on.get("state"))
    chk(lambda: W.end_bundle("WB-none-such", "x", NOW, say=lines.append) == 2, "end: a bundle that does not exist is refused")
    rec2 = bundle_rec(W, ["K2"])
    lines2 = []
    W.end_bundle(rec2["id"], "by hand", NOW + 10, say=lines2.append, unit_live=lambda u: True)
    chk(lambda: W.store_read(rec2["id"]).get("unit_live_at_end") == "u-first" and "u-first" in lines2[0]
        and "still" in lines2[0], "end: a bundle ended while its unit is live says so, and records it (%s)" % lines2)
    o = W.parse(["end", rec["id"], "--why", "dead"])
    chk(lambda: o.verb == "end" and o.why == "dead", "end: the command line parses")


def t_five_tickets_two_fixed_one_run():
    """The item's acceptance (RIMMANDRAKE_BATCH_ONE_MODS_OPEN_WORK_INTO_ONE_RUN_PIPELINE_SPLITS_PER_TICKET): on five open
    tickets of one mod, two already fixed, the batch command closes the two with their commit and launches exactly one
    run whose brief lists the other three."""
    W = WB()
    ids = ["AC_ONE", "AC_TWO", "AC_THREE", "AC_FOUR", "AC_FIVE"]
    green = {"AC_TWO", "AC_FOUR"}
    items = {i: item(i, home="mod:Pyrelands", effect="cmd:check-%s" % i, title="ticket %s" % i) for i in ids}
    closed, launched = [], []

    def launcher(rec, text):
        launched.append(text)
        return 0, "DETACHED u-acc", "u-acc"
    got = W.bundle_command("mod:Pyrelands", ids, items, "acceptance", NOW + 900, prose_of=lambda i: "",
                           run_effect=lambda t, r: ("holds", "ok") if t[10:] in green else ("fails", "red"),
                           run_script_fn=lambda p, r: ("fails", ""), sha="abc1234",
                           closer=lambda i, sha, ev: closed.append((i, sha)) or (0, "closed"),
                           refused={}.get, held=lambda i: None, leased=lambda it: False, launcher=launcher)
    chk(lambda: sorted(closed) == [("AC_FOUR", "abc1234"), ("AC_TWO", "abc1234")],
        "acceptance: the two already fixed close, with the commit named (%s)" % closed)
    chk(lambda: len(launched) == 1 and all(i in launched[0] for i in ("AC_ONE", "AC_THREE", "AC_FIVE"))
        and not any(i in launched[0] for i in green), "acceptance: exactly one run, its brief lists the other three")
    chk(lambda: got["rc"] == 0 and got["rec"]["members"] == ["AC_ONE", "AC_THREE", "AC_FIVE"],
        "acceptance: the bundle's members are the three (%s)" % got.get("rec", {}).get("members"))
    W.store_write(dict(got["rec"], state="ended"))


def t_each_limit_names_its_danger():
    import re
    src = open(os.path.join(HERE, "work_bundle.py"), encoding="utf-8").read().splitlines()
    bad = []
    for n, line in enumerate(src):
        if re.match(r"^[A-Z][A-Z0-9_]*(?:_S|_MAX|_TOKENS|_MOST|_FRACTION)\s*=\s*[0-9]", line):
            near = " ".join(src[max(0, n - 4): n + 1])
            if "danger=" not in near and "class=" not in near:
                bad.append(line.strip())
    chk(lambda: not bad, "each number in work_bundle.py names its danger or its class (%s)" % bad)


def t_the_lane_bundles_a_home_not_a_ticket():
    """RIMMANDRAKE_BUNDLE_LIST_TICKETS_BY_HOME_TEN_OF_TWELVE_HELD_ONE: on 2026-11-25 ten of twelve bundles held one ticket.
    New tickets have no recorded home, and the lane's bundle took only the tick's launch rows."""
    W = WB()
    reading = lambda it: {"mod": None}  # noqa: E731
    items = {"P": item("P", home="pipeline:test-lane"), "C1": item("C1", caused_by="P"), "C2": item("C2", caused_by="P"),
             "G": item("G", caused_by="C1"), "Q": item("Q"), "S1": item("S1", caused_by="Q"),
             "S2": item("S2", caused_by="Q"), "MP": item("MP", home="mod:FlowWorks"), "MC": item("MC", caused_by="MP"),
             "LONE": item("LONE"), "GONE": item("GONE", caused_by="NOT_AN_ITEM")}
    sy = {i: W.system_of(x, reading, items) for i, x in items.items()}
    chk(lambda: sy["C1"] == sy["C2"] == "pipeline:test-lane",
        "system_of: a ticket with no home takes its parent's home (%s %s)" % (sy["C1"], sy["C2"]))
    chk(lambda: sy["G"] == "cause:C1", "system_of: one hop only; a grandchild is the cause of its own parent (%s)" % sy["G"])
    chk(lambda: sy["S1"] == sy["S2"] == "cause:Q",
        "system_of: siblings of a parent with no home share one system, cause:<parent> (%s %s)" % (sy["S1"], sy["S2"]))
    chk(lambda: sy["MC"] == "cause:MP", "system_of: a mod: home is never inherited (it is mod work) (%s)" % sy["MC"])
    chk(lambda: sy["LONE"] == "item:LONE" and sy["GONE"] == "item:GONE",
        "system_of: no home and no parent in the ledger is a bundle of one (%s %s)" % (sy["LONE"], sy["GONE"]))
    chk(lambda: W.system_of(items["C1"], reading) == "item:C1", "system_of: without the items, the old reading")
    s, ids, _w = W.resolve("pipeline:test-lane", items, ["FlowWorks"], reading)
    chk(lambda: s == "pipeline:test-lane" and ids == ["C1", "C2", "P"],
        "resolve: a home's hand bundle takes the children that inherit it (%s)" % ids)
    s, ids, _w = W.resolve("cause:Q", items, ["FlowWorks"], reading)
    chk(lambda: s == "cause:Q" and ids == ["S1", "S2"], "resolve: cause:<parent> is a target (%s %s)" % (s, ids))
    rows = [{"item": "L1", "decision": "launch", "model": "sonnet", "cap": 50, "run_n": 1},
            {"item": "V2", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1}]
    systems = {"L1": "pipeline:test-lane", "V2": "pipeline:bridge"}
    join = {"J1": "pipeline:test-lane", "J0": "pipeline:test-lane", "J3": "item:J3", "K1": "pipeline:docs",
            "V1": "pipeline:bridge", "M1": "mod:FlowWorks"}
    rows2, launches2 = W.group(rows, ["L1", "V2"], systems, {"pipeline:bridge": "WB-pipeline-bridge-1"}, join)
    by = {r["item"]: r for r in rows2}
    chk(lambda: by["L1"].get("bundle", {}).get("members") == ["L1", "J0", "J1"],
        "group: the lead's bundle takes every ready ticket of its home, not only the tick's launch rows (%s)"
        % by["L1"].get("bundle"))
    chk(lambda: by["V2"]["decision"] == "bundle_live" and "bundle" not in by["V2"],
        "group: a home with a live bundle gets no second bundle")
    chk(lambda: launches2 == ["L1"] and set(by) == {"L1", "V2"},
        "group: one launch for the home; a joining ticket neither leads nor gets a row (%s)" % launches2)
    rows3, launches3 = W.group([{"item": "L1", "decision": "launch", "model": "sonnet", "cap": 50, "run_n": 1}], ["L1"],
                               {"L1": "pipeline:test-lane"}, {})
    chk(lambda: rows3[0]["bundle"]["members"] == ["L1"] and launches3 == ["L1"],
        "group: a home with one ready ticket still gets its run")


def t_a_bundle_on_another_machine_is_live_here():
    """A bundle that runs on another machine (SteveDesktop's own store) is live here by its ledger citations."""
    W = WB()
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))  # noqa: E731
    now = 1_800_000_000.0
    evs = [{"ts": iso(now - 3600), "event": "close", "id": "X1", "why": "work bundle WB-pipeline-test-lane-20261125-192031: fixed"},
           {"ts": iso(now - 7 * 3600), "event": "claim", "id": "X2", "why": "work bundle WB-pipeline-docs-20261125-010101"},
           {"ts": iso(now - 600), "event": "note", "id": "X3", "text": "PROGRESS: work bundle WB-pipeline-ledger-20261125-020202 step 3"},
           {"ts": iso(now - 60), "event": "note", "id": "X4", "why": "work bundle WB-cause-Q-20261125-030303"}]
    local = {"WB-pipeline-ledger-20261125-020202": {"id": "WB-pipeline-ledger-20261125-020202", "state": "ended",
                                                    "system": "pipeline:ledger"}}
    got = W.cited_live(evs, now, local, ["pipeline:test-lane", "pipeline:docs", "pipeline:ledger", "cause:Q", "item:Z"])
    chk(lambda: got == {"pipeline:test-lane": "WB-pipeline-test-lane-20261125-192031", "cause:Q": "WB-cause-Q-20261125-030303"},
        "cited_live: a bundle this store does not hold is live while the ledger cites it; a quiet one and a local "
        "ended one are not (%s)" % got)


def t_a_bundle_on_another_host_launches_there():
    """RIMMANDRAKE_SEND_LANE_BUNDLES_TO_STEVEDESKTOP_NONE_SINCE_ONE_AM: from 11:52 PM PST 2026-11-24 every lane Work run
    was a bundle, and group() sent a lead whose only room was SteveDesktop back to slots_full, so no lane run went
    there. A host lead launches the whole bundle ON the host (./sync, then ./pipe bundle, over ssh); this store keeps
    a marker that reads live until the host's own record ends, and then the members' attempts read ended."""
    W = WB()
    import list_dispatch as LD
    # group: the order of the rows does not decide which rows join (a slots_full row before its lead joins it)
    rows = [{"item": "H0", "decision": "slots_full", "why": "full"},
            {"item": "H1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1, "host": "SteveDesktop"},
            {"item": "H2", "decision": "launch", "model": "sonnet", "cap": 50, "run_n": 1}]
    systems = {"H0": "pipeline:hooks", "H1": "pipeline:hooks", "H2": "pipeline:hooks"}
    rows2, launches2 = W.group(rows, ["H1", "H2"], systems, {})
    by = {r["item"]: r for r in rows2}
    chk(lambda: by["H1"].get("bundle") == {"system": "pipeline:hooks", "members": ["H1", "H0", "H2"], "host": "SteveDesktop"}
        and by["H0"]["decision"] == "bundled" and launches2 == ["H1"],
        "group: a host lead leads; a slots_full row before it joins it (%s %s)" % (by["H1"].get("bundle"), by["H0"]))
    # execute: the host lead launches through ssh; the host's sort left H0 out
    bid = "WB-pipeline-hooks-20261125-210000"
    seen, during = [], []

    def runner(argv, **kw):
        import fcntl
        seen.append(argv)
        f = open(os.path.join(os.path.dirname(W.store_dir()), "launch.lock"), "w")
        try:        # the store lock is free while the host works: a local finish is never held by a remote sort
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            during.append(("lock free", W.live_bundles().get("pipeline:hooks")))
        except OSError:
            during.append(("lock held", None))
        finally:
            f.close()
        return types.SimpleNamespace(returncode=0, stderr="", stdout=(
            "SYNCED abc -> def\nleft out: H0  it is under another live lease (BENCH)\n"
            "BUNDLE %s of pipeline:hooks launched: rm-detached-hooks-1; 2 member(s): H1, H2\n" % bid))
    st = {"items": {}}
    items = {i: {"state": "proposed", "effect": "cmd:x", "verdict": "fails", "events": 1, "out": "red"} for i in systems}
    LD.execute({"enabled": True, "seat": "BENCH"}, st, rows2, launches2, {"items": items}, NOW,
               fx={"launch": lambda *a, **k: (9, "a local launch was made", None), "remote": runner})
    cmd = seen[0][-1] if seen else ""
    chk(lambda: len(seen) == 1 and "mandrake@stevedesktop-wsl" in seen[0] and "cd ~/rm/bench && { ./sync || " in cmd
        and cmd.index("./sync") < cmd.index("./pipe bundle H1 H0 H2 --why"), "execute: the host lead's bundle is launched on the host after ./sync (%s)" % seen)
    chk(lambda: during and during[0][0] == "lock free" and during[0][1] and during[0][1] != bid,
        "launch_remote: during the ssh the store lock is free and a placeholder holds the system (%s)" % during)
    ph = [r for r in W.all_bundles().values() if r.get("replaced_by") == bid]
    chk(lambda: len(ph) == 1 and ph[0]["state"] == "replaced", "launch_remote: the placeholder reads replaced (%s)" % ph)
    chk(lambda: by["H0"]["decision"] == "host_left_out" and "lease" in by["H0"]["why"],
        "execute: a bundled row the host left out says so, with the host's reason (%s)" % by["H0"])
    rec = W.store_read(bid)
    chk(lambda: rec and rec["host"] == "SteveDesktop" and rec["state"] == "live" and rec["members"] == ["H1", "H2"]
        and rec["units"][0]["unit"] == "rm-detached-hooks-1",
        "execute: this store keeps a marker of the remote bundle, with the members the host took (%s)" % rec)
    att = {i: (st["items"].get(i) or {}).get("attempts") for i in systems}
    chk(lambda: att["H1"][0]["unit"] == att["H2"][0]["unit"] == "rm-detached-hooks-1" and not att["H0"]
        and by["H1"]["decision"] == "launched",
        "execute: each member the host took gets the bundle's attempt; one it left out gets none (%s)" % att)
    # the minutes before the worker's first ledger act: the marker is live, the members read in_bundle
    runs = W.overlay({}, list(systems), W.all_bundles(), live=lambda u: True)
    chk(lambda: runs["H1"].get("bundle") == bid and "bundle" not in runs.get("H0", {}),
        "overlay: a member of a live remote bundle carries its id (%s)" % runs)
    chk(lambda: W.live_bundles().get("pipeline:hooks") == bid, "live_bundles: the remote marker holds its system")
    # the host cannot be read: live until the quiet bound, then ended
    W.refresh_remote(W.all_bundles(), NOW + 600, read=lambda r: (None, "ssh: no route"), events=lambda: [])
    chk(lambda: W.store_read(bid)["state"] == "live", "refresh_remote: a host that cannot be read keeps the bundle live")
    # the host's record ends: the marker takes its state, outcomes and units; each member's attempt reads ended
    host = dict(rec, state="ended", outcomes={"H1": {"outcome": "fixed"}, "H2": {"outcome": "refused", "why": "x"}},
                units=[{"unit": "rm-detached-hooks-1", "kind": "launch"}, {"unit": "rm-detached-hooks-2", "kind": "restart"}])
    W.refresh_remote(W.all_bundles(), NOW + 3600, read=lambda r: (host, None), events=lambda: [])
    after = W.store_read(bid)
    chk(lambda: after["state"] == "ended" and after["host"] == "SteveDesktop" and len(after["units"]) == 2,
        "refresh_remote: the host's end is copied into the marker (%s)" % after)
    chk(lambda: after.get("ended_at") == NOW + 3600, "refresh_remote: the marker says when it ended (%s)" % after.get("ended_at"))
    runs = W.overlay({}, list(systems), W.all_bundles(), live=lambda u: True)
    chk(lambda: "rm-detached-hooks-1" in runs["H1"]["ended"] and "bundle" not in runs["H1"]
        and runs["H2"].get("bundle_refused", {}).get("id") == bid,
        "overlay: after the remote end each member's attempt reads ended, though no local record exists (%s)" % runs)
    st["items"]["H1"]["attempts"][0]["next"] = "LEFT OPEN: x"
    rws, _ln = LD.decide({"enabled": True, "max_live": 2}, st, {"items": {"H1": items["H1"]}, "runs": runs, "recent": None},
                         NOW + 3700)
    chk(lambda: rws[0]["decision"] != "unseen", "lane: a member of an ended remote bundle never reads unseen (%s)" % rws[0])
    # a marker the host never reports: ended once no ledger event cites it for REMOTE_QUIET_S
    W.store_write(dict(rec, id=bid + "q", state="live", at=NOW))
    W.refresh_remote({bid + "q": W.store_read(bid + "q")}, NOW + W.REMOTE_QUIET_S - 60, read=lambda r: (None, "down"),
                     events=lambda: [{"ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW + 100)),
                                      "why": "work bundle %sq" % bid}])
    chk(lambda: W.store_read(bid + "q")["state"] == "live", "refresh_remote: a cited remote bundle stays live")
    W.refresh_remote({bid + "q": W.store_read(bid + "q")}, NOW + 100 + W.REMOTE_QUIET_S + 60,
                     read=lambda r: (None, "down"), events=lambda: [])
    q = W.store_read(bid + "q")
    chk(lambda: q["state"] == "ended" and "quiet" in q.get("ended_why", "") and q.get("ended_at") == NOW + 160 + W.REMOTE_QUIET_S,
        "refresh_remote: a remote bundle that nobody can read or cite for REMOTE_QUIET_S reads ended (%s)" % q)
    # the page: a live remote bundle is never read "dead, no finish" by a local unit check
    W.store_write(dict(rec, id=bid + "p", state="live"))
    pg = W.page_rows(NOW, bundles={bid + "p": W.store_read(bid + "p")}, unit_live=lambda u: False)
    chk(lambda: "dead" not in pg["rows"][0]["state"] and "SteveDesktop" in pg["rows"][0]["state"],
        "page: a live remote bundle reads live on its host (%s)" % pg["rows"])
    # a host refusal (a live bundle of the system there) leaves no marker and no spent attempt
    st2 = {"items": {}}
    rows3, l3 = W.group([{"item": "H1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1,
                                 "host": "SteveDesktop"}], ["H1"], {"H1": "pipeline:other"}, {})
    LD.execute({"enabled": True}, st2, rows3, l3, {"items": items}, NOW, fx={"remote": lambda a, **k: types.SimpleNamespace(
        returncode=2, stderr="", stdout="REFUSED: pipeline:other already has a live bundle, WB-pipeline-other-1\n")})
    chk(lambda: rows3[0]["decision"] == "bundle_live" and not st2["items"].get("H1", {}).get("attempts")
        and not W.live_bundles().get("pipeline:other"),
        "execute: a host that refuses (its own live bundle) is bundle_live, with no attempt or hold (%s %s)" % (rows3[0], st2))
    rows4, l4 = W.group([{"item": "H1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1,
                          "host": "SteveDesktop"}], ["H1"], {"H1": "pipeline:third"}, {})
    LD.execute({"enabled": True}, st2, rows4, l4, {"items": items}, NOW, fx={"remote": lambda a, **k: types.SimpleNamespace(
        returncode=0, stderr="", stdout="sort: H1  closed\nNO BUNDLE: pipeline:third has no ready member (1 closed by the "
                                        "sort, 0 left out)\n")})
    chk(lambda: rows4[0]["decision"] == "no_bundle" and not st2["items"].get("H1", {}).get("attempts"),
        "execute: a host whose sort closed every member launched nothing, and no attempt is spent (%s)" % rows4[0])
    rows5, l5 = W.group([{"item": "H1", "decision": "launch", "model": "opus", "cap": 120, "run_n": 1,
                          "host": "SteveDesktop"}], ["H1"], {"H1": "pipeline:fifth"}, {})
    LD.execute({"enabled": True}, st2, rows5, l5, {"items": items}, NOW, fx={"remote": lambda a, **k: types.SimpleNamespace(
        returncode=2, stderr="", stdout="left out: H1  its lease is live: BENCH.pid1\nNO BUNDLE: pipeline:fifth has no "
                                        "ready member (0 closed by the sort, 1 left out)\n")})
    chk(lambda: rows5[0]["decision"] == "no_bundle" and "its lease is live" in rows5[0]["why"],
        "execute: a lead that the host's sort left out names the host's reason in its own row (%s)" % rows5[0])

    def boom(a, **k):
        raise OSError("ssh: connect refused")
    rc5, got5 = W.launch_remote("SteveDesktop", "pipeline:fourth", ["H1"], "why", "workshop", now=NOW, runner=boom)
    chk(lambda: rc5 == 1 and "connect refused" in got5["launch_out"] and not W.live_bundles().get("pipeline:fourth"),
        "launch_remote: an ssh that raises leaves no live placeholder (%s)" % got5)


# ---- part 8: onboarding old tickets by home ---------------------------------------------------------------------------
# Item RIMMANDRAKE_ONBOARD_OLD_TICKETS_BY_HOME_SHAPED_SINGLY_TODAY. On 2026-11-25 117 of 119 old pipeline and machine
# tickets were never named for Shape, so the lane launched nothing while SteveDesktop sat idle.

OLD_AT = "2026-11-01T00:00:00Z"
ON = {"pipeline": "on", "machine": "on", "mod": "on", "game": "off"}     # the cases' world: a game class that is off
SHIPPED = {"pipeline": "on", "machine": "on", "mod": "on", "game": "on"}   # every class on: the world the lane tests run in
# list_dispatch.json as shipped: game is off from 2026-11-26 7:35 PM PST by the owner's card answer
# (RIMMANDRAKE_THROTTLE_GAME_WORK_WHEN_REPAIRS_END_ROOM_SHORT); change this line together with the settings file.
SHIPPED_NOW = {"pipeline": "on", "machine": "on", "mod": "on", "game": "off"}


def old(iid, home=None, **kw):
    return item(iid, home=home, created_at=kw.pop("created_at", OLD_AT), shape=None, shape_named=None, **kw)


def onboard_world():
    """Four old tickets of pipeline:bridge (one blocked), two of game:flight, one of machine:SteveDesktop, an owed one
    filed an hour ago (its filer's own act: never old, whatever its age), one with a check, one with no home."""
    items = {"B1": old("B1", "pipeline:bridge"), "B2": old("B2", "pipeline:bridge"), "B3": old("B3", "pipeline:bridge"),
             "B4": old("B4", "pipeline:bridge"),
             "BX": old("BX", "pipeline:bridge", blocked=True, blocked_reason="waits for the bridge v3 port"),
             "BY": old("BY", "pipeline:bridge", kind="owed",
                       created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600))),
             "BC": old("BC", "pipeline:bridge", effect="cmd:false"),
             "G1": old("G1", "game:flight"), "G2": old("G2", "game:flight"),
             "S1": old("S1", "machine:SteveDesktop"), "LONE": old("LONE")}
    return items


def onboard_facts_of(W, items, left_out=None):
    reading = lambda it: {"mod": None}  # noqa: E731
    left_out = left_out or (lambda i: ("it is blocked: %s" % items[i].blocked_reason) if items[i].blocked else None)
    old_ = {i: x for i, x in items.items() if W.is_old(x)}
    got = W.onboard_homes(old_, lambda i: W.system_of(items[i], reading, items), left_out)
    got["items"] = {i: {"title": x.title, "state": x.state} for i, x in old_.items()}
    return got


def lane_decide(ob, rows_items=None, cfg=None, facts_extra=None):
    import list_dispatch as LD
    cfg = dict({"enabled": True, "max_live": 2, "onboard_classes": ON}, **(cfg or {}))
    facts = dict({"items": rows_items or {}, "runs": {}, "recent": None, "systems": {}, "bundles_live": {}, "join": {},
                  "onboard": ob}, **(facts_extra or {}))
    rows, launches = LD.decide(cfg, {}, facts, NOW)
    return rows, launches, {r["item"]: r for r in rows}


def t_old_tickets_are_onboarded_by_home():
    W = WB()
    items = onboard_world()
    young = old("YOUNG", "pipeline:bridge", created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300)))
    chk(lambda: W.is_old(items["B1"]) and W.is_old(young) and not W.is_old(items["BY"]) and not W.is_old(items["BC"]),
        "is_old: no check, of any age (one filed 5 minutes ago too); an owed one and one with a check are not old")
    ob = onboard_facts_of(W, items)
    rows, launches, by = lane_decide(ob)
    leads = [r for r in rows if r.get("bundle")]
    chk(lambda: len(leads) == 2 and [r["bundle"]["system"] for r in leads] == ["pipeline:bridge", "machine:SteveDesktop"],
        "lane: one onboarding run per home of an on class, the home with the most old tickets first (%s)"
        % [(r.get("bundle") or {}).get("system") for r in leads])
    b = leads[0]["bundle"] if leads else {}
    chk(lambda: sorted(b.get("members") or []) == ["B1", "B2", "B3", "B4"] and b.get("onboard") is True
        and leads[0]["decision"] == "launch" and leads[0]["item"] in launches and leads[0].get("kind") == "onboard",
        "lane: the bridge home's onboarding run has the 4 ready old tickets as members, with no hand (%s)" % leads[:1])
    chk(lambda: leads[0]["model"] == "opus" and leads[0].get("cap"), "lane: an onboarding run is Opus, with the lane's cap")
    # SteveDesktop first: with a host that has room, the run goes there
    hosts_cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}}
    hosts = {"SteveDesktop": {"live": 0, "left": 60.0, "left_why": None, "pool_more": 5}}
    rows2, _l2, by2 = lane_decide(ob, cfg=hosts_cfg, facts_extra={"hosts": hosts})
    lead2 = [r for r in rows2 if r.get("bundle")][:1]
    chk(lambda: lead2 and lead2[0].get("host") == "SteveDesktop" and lead2[0]["bundle"].get("host") == "SteveDesktop",
        "lane: an onboarding run goes to the host that the lane gives it, SteveDesktop first (%s)" % lead2)
    # room for one run: the larger home takes it, the smaller reads no room
    rows3, _l3, by3 = lane_decide(ob, cfg={"max_live": 1, "load_line": None})
    chk(lambda: [r["bundle"]["system"] for r in rows3 if r.get("bundle")] == ["pipeline:bridge"]
        and "no room" in by3["-onboard"]["onboard"]["not_started"].get("machine:SteveDesktop", ""),
        "lane: with room for one run, the home with the most old tickets takes it (%s)" % by3.get("-onboard"))
    # no room: nothing starts and the reading says so
    rows4, l4, by4 = lane_decide(ob, cfg={"max_live": 0, "load_line": None})
    chk(lambda: not [r for r in rows4 if r.get("bundle")] and not l4 and "room" in str(by4.get("-onboard", {}).get("why")),
        "lane: with no room no onboarding run starts, and the reading says why (%s)" % by4.get("-onboard"))


def t_an_archmagi_only_home_runs_on_archmagi():
    """2026-11-26: game:art-canon's onboarding run went to SteveDesktop, where the art queue, art_eval and the observed
    inventory are absent, so its art-production tickets could not be worked."""
    W = WB()
    ob = onboard_facts_of(W, onboard_world())
    hosts_cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}}
    hosts = {"SteveDesktop": {"live": 0, "left": 60.0, "left_why": None, "pool_more": 5}}
    only = dict(hosts_cfg, archmagi_only_homes={"pipeline:bridge": "fixture: its tools are on Archmagi"})
    rows5, _l5, _by5 = lane_decide(ob, cfg=only, facts_extra={"hosts": hosts})
    got = {r["bundle"]["system"]: r.get("host") for r in rows5 if r.get("bundle")}
    chk(lambda: "pipeline:bridge" in got and got["pipeline:bridge"] is None and got.get("machine:SteveDesktop") == "SteveDesktop",
        "lane: a home of archmagi_only_homes runs on Archmagi though a host has room; another home still goes to the "
        "host (%s)" % got)


def t_an_onboarding_run_goes_where_its_members_can_be_worked():
    """2026-11-26: WB-game-research-tree-20261126-210323 went to SteveDesktop. Its one member needs the bridge (an L1 def
    read and an L2 trade), which only Archmagi's lane gives, and SteveDesktop's work switch takes pipeline work only."""
    import list_dispatch as LD
    W = WB()
    items = onboard_world()
    items["G1"].needs = "bridge"
    ob = onboard_facts_of(W, items)
    chk(lambda: ob["homes"]["game:flight"].get("needs") == {"G1": "bridge"}
        and not ob["homes"]["pipeline:bridge"].get("needs"),
        "onboard_homes: a home carries what its members need beyond offline (%s)"
        % {s: h.get("needs") for s, h in ob["homes"].items()})
    hosts_cfg = {"hosts": {"SteveDesktop": {"max_live": 6, "min_left_pct": 5}}, "max_live": 6, "onboard_classes": SHIPPED}
    hosts = {"SteveDesktop": {"live": 0, "left": 60.0, "left_why": None, "pool_more": 5}}
    real = LD.switch_refuses
    try:
        LD.switch_refuses = lambda host, it: None       # an unswitched host: only the members' needs decide
        rows, _l, _by = lane_decide(ob, cfg=hosts_cfg, facts_extra={"hosts": hosts})
        got = {r["bundle"]["system"]: r.get("host") for r in rows if r.get("bundle")}
        chk(lambda: "game:flight" in got and got["game:flight"] is None and got.get("pipeline:bridge") == "SteveDesktop",
            "lane: a home with a member that needs the bridge runs on Archmagi; a home of offline members still goes to "
            "the host (%s)" % got)
    finally:
        LD.switch_refuses = real
    # a switched host takes no game home: game work builds or fixes a mod, not the pipeline
    import host_work_switch as HWS
    real_sw = HWS.switched
    try:
        HWS.switched = lambda host, path=None: "fixture: pipeline improvements only"
        chk(lambda: real("SteveDesktop", {"home": "game:research-tree"})
            and real("SteveDesktop", {"home": "pipeline:bridge"}) is None,
            "switch_refuses: a switched host refuses a game home and takes a pipeline home")
    finally:
        HWS.switched = real_sw


def t_an_onboarding_member_is_ready_or_left_out_with_its_reason():
    W = WB()
    items = onboard_world()
    ob = onboard_facts_of(W, items)
    h = ob["homes"]["pipeline:bridge"]
    chk(lambda: "BX" not in h["members"] and "blocked" in h["left_out"].get("BX", "") and "v3 port" in h["left_out"]["BX"],
        "onboard_homes: a blocked ticket is left out with its reason (%s)" % h.get("left_out"))
    _rows, _l, by = lane_decide(ob)
    summ = (by.get("-onboard") or {}).get("onboard") or {}
    chk(lambda: "v3 port" in json.dumps(summ.get("left_out", {}).get("pipeline:bridge", {})),
        "lane: the tick's reading names each left-out ticket with its reason (%s)" % summ.get("left_out"))
    allout = {"Z1": old("Z1", "pipeline:docs", blocked=True, blocked_reason="r")}
    ob2 = onboard_facts_of(W, allout)
    rows2, l2, by2 = lane_decide(ob2)
    chk(lambda: not l2 and "pipeline:docs" in json.dumps((by2.get("-onboard") or {}).get("onboard", {}).get("not_started", {})),
        "lane: a home whose old tickets are all left out starts nothing and says why (%s)" % by2.get("-onboard"))


def t_an_old_ticket_with_a_live_run_leads_no_onboarding_run():
    """2026-11-26 01:10 PST: an old ticket with a live detached run read `live` on its own row and also led a new
    onboarding run under the same id; execute() took the live row as a launch and every tick died on KeyError 'model'."""
    import list_dispatch as LD
    W = WB()
    items = onboard_world()
    ob = onboard_facts_of(W, items)
    live = {"item": "S1", "decision": "live", "why": "rm-detached-bench-s1 is live on it"}
    rows, launches = LD.onboard_step({"onboard_classes": ON}, [dict(live)], [],
                                     dict(ob, systems={}), {}, lambda home=None: ("", None))
    by = {}
    for r in rows:
        by.setdefault(r["item"], []).append(r)
    summ = (by.get("-onboard") or [{}])[0].get("onboard") or {}
    chk(lambda: "S1" not in launches and len(by.get("S1", [])) == 1 and by["S1"][0]["decision"] == "live",
        "onboard_step: an old ticket with a live run leads no onboarding run and keeps its one live row (%s)" % by.get("S1"))
    chk(lambda: "live" in json.dumps(summ.get("left_out", {}).get("machine:SteveDesktop", {}))
        and "machine:SteveDesktop" in summ.get("not_started", {}),
        "onboard_step: the ticket is left out with its reason, and its home with no other member starts nothing (%s)" % summ)
    rows2, l2 = LD.onboard_step({"onboard_classes": ON}, [{"item": "B2", "decision": "live", "why": "u2 is live on it"}],
                                [], dict(onboard_facts_of(W, items), systems={}), {}, lambda home=None: ("", None))
    lead = [r for r in rows2 if r.get("bundle") and r["bundle"]["system"] == "pipeline:bridge"]
    chk(lambda: lead and "B2" not in lead[0]["bundle"]["members"] and lead[0]["item"] != "B2"
        and sorted(lead[0]["bundle"]["members"]) == ["B1", "B3", "B4"],
        "onboard_step: the rest of the home still onboards without the live ticket (%s)" % lead[:1])
    seen = [[r["item"] for r in rs if r["item"] in ls] for rs, ls in ((rows, launches), (rows2, l2))]
    chk(lambda: all(len(x) == len(set(x)) for x in seen), "onboard_step: no launched id has a second row (%s)" % seen)


def t_an_old_ticket_with_any_hold_row_leads_no_onboarding_run():
    """2026-11-26 04:10 PST (after the `live` fix): an old ticket whose own row read `system_wait` (two launches never
    started) led the onboarding run of its home; two rows under one id, and execute() died on KeyError 'model' on every
    tick. Any own row that is not a Shape row holds the ticket out of onboarding."""
    import list_dispatch as LD
    W = WB()
    items = onboard_world()
    for dec in ("system_wait", "chain_stop", "blind", "waiting", "close_refused", "stopped"):
        ob = onboard_facts_of(W, items)
        rows, launches = LD.onboard_step({"onboard_classes": ON}, [{"item": "S1", "decision": dec, "why": "held"}], [],
                                         dict(ob, systems={}), {}, lambda home=None: ("", None))
        dup = [i for i in launches if sum(1 for r in rows if r["item"] == i) > 1]
        chk(lambda: not dup and "S1" not in launches,
            "onboard_step: a ticket whose own row reads %s leads no onboarding run and has no second row (%s)" % (dec, dup))


def t_the_onboard_classes_are_data():
    W = WB()
    chk(lambda: W.onboard_class("pipeline:bridge", ON)[0] and W.onboard_class("machine:SteveDesktop", ON)[0],
        "onboard_class: pipeline and machine homes are on")
    chk(lambda: not W.onboard_class("game:flight", ON)[0] and "off" in W.onboard_class("game:flight", ON)[1],
        "onboard_class: a game home is off while its class is off, and says which setting holds it")
    chk(lambda: W.onboard_class("game:flight", dict(ON, game="on"))[0], "onboard_class: the same path starts a game home "
                                                                         "once the data says on")
    chk(lambda: not W.onboard_class("mod:FlowWorks", ON)[0] and "own bundle" in W.onboard_class("mod:FlowWorks", ON)[1],
        "onboard_class: the lane never starts a mod home; the mod's own bundle takes them")
    chk(lambda: not W.onboard_class("item:LONE", ON)[0] and not W.onboard_class("cause:P", ON)[0]
        and not W.onboard_class("pipeline:x", {})[0], "onboard_class: no home of its own, or no setting, starts nothing")
    items = onboard_world()
    ob = onboard_facts_of(W, items)
    rows, _l, by = lane_decide(ob)
    chk(lambda: "game:flight" not in [r["bundle"]["system"] for r in rows if r.get("bundle")]
        and "off" in by["-onboard"]["onboard"]["not_started"].get("game:flight", "")
        and "item:LONE" not in [r["bundle"]["system"] for r in rows if r.get("bundle")],
        "lane: a game-needs home starts nothing while its class is off, and a ticket with no home is not started (%s)"
        % by["-onboard"]["onboard"].get("not_started"))
    import list_dispatch as LD
    cfg = LD.load_cfg()
    chk(lambda: cfg.get("onboard_classes") == SHIPPED_NOW and cfg.get("_onboard_classes_doc"),
        "list_dispatch.json: onboard_classes is data, with its doc (%s)" % cfg.get("onboard_classes"))


def t_one_onboarding_beside_no_live_bundle():
    W = WB()
    ob = onboard_facts_of(W, onboard_world())
    rows, l, by = lane_decide(ob, facts_extra={"bundles_live": {"pipeline:bridge": "WB-pipeline-bridge-1"}})
    chk(lambda: "pipeline:bridge" not in [r["bundle"]["system"] for r in rows if r.get("bundle")]
        and "WB-pipeline-bridge-1" in by["-onboard"]["onboard"]["not_started"].get("pipeline:bridge", ""),
        "lane: a home with a live bundle starts no onboarding run, naming that bundle (%s)" % by["-onboard"])


def t_an_onboarding_that_could_not_look_starts_nothing():
    rows, l, by = lane_decide({"could_not_look": "the ledger's homes could not be read (OSError: x)"})
    chk(lambda: not l and by.get("-onboard", {}).get("decision") == "blind"
        and "could not look" in by["-onboard"]["why"] and by["-onboard"].get("could_not_look"),
        "lane: an onboarding list that could not be read starts nothing and says could not look (%s)" % by.get("-onboard"))
    import list_dispatch as LD
    got = LD.onboard_facts_safe(lambda: (_ for _ in ()).throw(OSError("disk gone")))
    chk(lambda: "could_not_look" in got and "disk gone" in got["could_not_look"],
        "gather: a raise while reading the old tickets is could not look, never an empty list (%s)" % got)


def t_a_home_lead_takes_its_old_tickets():
    W = WB()
    import list_dispatch as LD
    ob = onboard_facts_of(W, onboard_world())
    # a lead of the bridge home from group() (a ticket with a check), and a named Shape row of the same home
    rows = [{"item": "BC", "decision": "launch", "model": "sonnet", "cap": 50, "run_n": 1,
             "bundle": {"system": "pipeline:bridge", "members": ["BC"]}},
            {"item": "B2", "decision": "shape", "kind": "shape", "model": "opus", "cap": 120, "run_n": 1},
            {"item": "SG", "decision": "shape", "kind": "shape", "model": "opus", "cap": 120, "run_n": 1}]
    systems = {"BC": "pipeline:bridge", "B2": "pipeline:bridge", "SG": "game:flight"}
    cfg = {"enabled": True, "max_live": 2, "onboard_classes": ON}
    rows2, l2 = LD.onboard_step(cfg, rows, ["BC", "B2", "SG"], dict(ob, systems=systems), {}, lambda home=None: (None, "no room"))
    by = {r["item"]: r for r in rows2}
    chk(lambda: by["BC"]["bundle"]["members"][:1] == ["BC"] and sorted(by["BC"]["bundle"]["members"][1:]) == ["B1", "B2", "B3", "B4"]
        and by["BC"]["bundle"].get("onboard") is True, "onboard_step: the home's lead takes its ready old tickets and is "
                                                       "its onboarding run (%s)" % by["BC"].get("bundle"))
    chk(lambda: by["B2"]["decision"] == "bundled" and "B2" not in l2,
        "onboard_step: a named Shape row of that home is a member, not its own Shape run (%s)" % by["B2"])
    chk(lambda: by["SG"]["decision"] == "shape" and "SG" in l2,
        "onboard_step: a Shape row of a home whose class is off is still its own Shape run")
    # no lead: the first Shape row of the home leads the onboarding in the room it had
    rows3 = [{"item": "B2", "decision": "shape", "kind": "shape", "model": "opus", "cap": 120, "run_n": 1,
              "host": "SteveDesktop"}]
    rows4, l4 = LD.onboard_step(cfg, rows3, ["B2"], dict(ob, systems={"B2": "pipeline:bridge"}), {},
                                lambda home=None: (None, "no room"))
    r = rows4[0]
    chk(lambda: r.get("kind") == "onboard" and r["decision"] == "launch" and r["bundle"]["members"][0] == "B2"
        and sorted(r["bundle"]["members"]) == ["B1", "B2", "B3", "B4"] and r["bundle"].get("host") == "SteveDesktop"
        and l4 == ["B2"], "onboard_step: with no lead, the home's Shape row leads its onboarding run in its room (%s)" % r)


def t_the_onboarding_brief_sorts_before_it_checks():
    W = WB()
    items = {"B1": old("B1", "pipeline:bridge", title="bridge reload eats a call"), "B2": old("B2", "pipeline:bridge")}
    rec = W.new_record("pipeline:bridge", ["B1", "B2"], "why: the lane", "workshop", NOW, onboard=True)
    text = W.onboard_brief(rec, items, {})
    import fixer_rule as FR
    chk(lambda: rec.get("onboard") is True and "roles/list_onboard.md" in text and rec["id"] in text
        and rec["state_file"] in text and "bridge reload eats a call" in text and "`B2`" in text,
        "brief: names the role, the bundle, its state file and each member with its title")
    a, b_, c = text.find("Step A"), text.find("Step B"), text.find("Step C")
    chk(lambda: 0 <= a < b_ < c and "before" in text[a:b_].lower() and "fooled_by" in text[b_:c]
        and "roles/builder.md" in text[c:], "brief: step A (the sort) comes before step B (the checks) and step C (the work)")
    chk(lambda: FR.STATEMENT[:60] in text and "Old work is filtered" in text and W.POLISH_RULE[:50] in text,
        "brief: carries the fixer rule, the old-work filter and the polish rule")
    chk(lambda: "$" not in text and "budget" not in text.lower() and not re.search(r"(?i)\bcap\b", text),
        "brief: states no spend, cap or remainder")
    chk(lambda: "list_onboard.md" not in W.brief(dict(rec, onboard=False), items, {}),
        "brief: a bundle that is no onboarding run keeps the Work Bundle brief")
    calls = []
    rc, got = W.launch_bundle("pipeline:onboardbrief", ["B1", "B2"], items, "why", "workshop", now=NOW,
                              launcher=lambda r, t: (calls.append(t), (0, "DETACHED u", "u-onb"))[1], onboard=True)
    chk(lambda: rc == 0 and got.get("onboard") is True and calls and "roles/list_onboard.md" in calls[0],
        "launch_bundle: an onboarding launch writes its record with onboard and launches the onboarding brief")
    role = open(os.path.join(REPO, "src", "RimMandrake", "rimflow", "roles", "list_onboard.md"), encoding="utf-8").read()
    chk(lambda: all(x in role for x in ("done already", "dead or stale", "duplicate", "not worth the touch",
                                         "rimflow shape", "Acceptance test: none", "REFUSED BY BUNDLE")),
        "role: the six classes of step A, the shape write, the no-test line and the refusal")


def t_a_routed_member_has_an_outcome():
    W = WB()
    rec = bundle_rec(W, ["R1", "R2", "R3"])
    f = facts_of(R1={"route_ts": NOW + 5}, R2={"route_ts": NOW - 50}, R3={})
    o = W.outcomes(rec, f, NOW + 100)
    chk(lambda: o["R1"]["outcome"] == "routed" and o["R2"]["outcome"] == "open" and o["R3"]["outcome"] == "open",
        "outcomes: a member routed since the bundle began reads routed; one routed before reads open (%s)" % o)
    p = W.plan_restart(dict(rec, members=["R1"]), facts_of(R1={"route_ts": NOW + 5}), {"result": "success"}, NOW + 100)
    chk(lambda: p["act"] == "end", "plan_restart: a bundle whose members are all routed ends, never restarts (%s)" % p)
    chk(lambda: "route_ts" in W.READ_MEMBERS and "route" in W.READ_MEMBERS, "read_members: reads the shape event's route")


def t_a_rehomed_member_has_an_outcome():
    W = WB()
    rec = bundle_rec(W, ["H1", "H2", "H3", "H4"])
    f = facts_of(H1={"home": "pipeline:bridge", "home_ts": NOW + 5}, H2={"home": "pipeline:bridge", "home_ts": NOW - 50},
                 H3={"home": "pipeline:ledger", "home_ts": NOW + 5}, H4={})
    o = W.outcomes(rec, f, NOW + 100)
    chk(lambda: o["H1"]["outcome"] == "rehomed" and "pipeline:bridge" in o["H1"]["why"]
        and all(o[m]["outcome"] == "open" for m in ("H2", "H3", "H4")),
        "outcomes: a member re-homed away since the bundle began reads rehomed; one re-homed before, one re-homed to the "
        "bundle's own system and one never re-homed read open (%s)" % o)
    p = W.plan_restart(dict(rec, members=["H1", "H4"]), facts_of(H1={"home": "pipeline:bridge", "home_ts": NOW + 5}, H4={}),
                       {"result": "success"}, NOW + 100)
    chk(lambda: p.get("open") == ["H4"], "plan_restart: a re-homed member is not open, so no restart names it (%s)" % p)
    chk(lambda: "home_ts" in W.READ_MEMBERS and "getattr(x, \"home\"" in W.READ_MEMBERS, "read_members: reads the member's home and its time")


def t_an_onboarding_on_a_host_keeps_its_old_tickets():
    W = WB()
    import list_dispatch as LD
    seen = []

    def runner(argv, **kw):
        seen.append(argv)
        return types.SimpleNamespace(returncode=0, stderr="", stdout=(
            "BUNDLE WB-pipeline-onbhost-20261126-080000 of pipeline:onbhost launched: rm-onb-1; 2 member(s): B1, B2\n"))
    rows = [{"item": "B1", "decision": "launch", "kind": "onboard", "model": "opus", "cap": 120, "run_n": 1,
             "host": "SteveDesktop", "bundle": {"system": "pipeline:onbhost", "members": ["B1", "B2"], "onboard": True,
                                                "host": "SteveDesktop"}}]
    st = {"items": {}}
    ob = {"homes": {}, "items": {"B1": {"title": "b1"}, "B2": {"title": "b2"}}}
    LD.execute({"enabled": True, "seat": "BENCH"}, st, rows, ["B1"], {"items": {}, "onboard": ob}, NOW,
               fx={"remote": runner, "launch": lambda *a, **k: (9, "no local launch", None)})
    cmd = seen[0][-1] if seen else ""
    chk(lambda: "./pipe bundle B1 B2 --onboard --why" in cmd and rows[0]["decision"] == "launched",
        "execute: an onboarding run on a host launches `./pipe bundle <ids> --onboard` there (%s %s)" % (cmd, rows[0]))
    rec = W.store_read("WB-pipeline-onbhost-20261126-080000")
    chk(lambda: rec and rec.get("onboard") is True, "launch_remote: the marker of a host onboarding run says onboard (%s)" % rec)
    items = {"O1": old("O1", "pipeline:keep"), "O2": old("O2", "pipeline:keep")}
    common = dict(prose_of=lambda i: "", run_effect=lambda c, r: ("fails", ""), run_script_fn=lambda p, r: ("fails", ""),
                  sha="abc", refused=lambda i: None, held=lambda i: None, leased=lambda it: False, closer=lambda *a: (0, ""))
    got = W.bundle_command("pipeline:keep", ["O1", "O2"], items, "why", NOW,
                           launcher=lambda r, t: (0, "DETACHED", "u-keep"), **common)
    chk(lambda: got["rc"] == 3 and "UNVETTED" in got["out"].get("O1", ""),
        "bundle_command: without --onboard the age filter leaves an old ticket out UNVETTED, as before (%s)" % got["out"])
    texts = []
    got2 = W.bundle_command("pipeline:keep2", ["O1", "O2"], items, "why", NOW, onboard=True,
                            launcher=lambda r, t: (texts.append(t), (0, "DETACHED", "u-keep2"))[1], **common)
    chk(lambda: got2["rc"] == 0 and got2["ready"] == ["O1", "O2"] and got2["rec"].get("onboard") is True
        and texts and "list_onboard.md" in texts[0],
        "bundle_command --onboard: the old tickets stay in, the record says onboard, the brief is the onboarding brief")
    o = W.parse(["launch", "pipeline:keep", "--onboard", "--why", "x"])
    chk(lambda: o.onboard is True, "./pipe bundle takes --onboard")


def t_the_page_shows_each_onboarding_run():
    W = WB()
    live = W.new_record("pipeline:bridge", ["P1", "P2", "P3", "P4"], "why", "workshop", NOW, onboard=True)
    live.update(state="live", units=[{"unit": "u-onb", "at": NOW, "kind": "launch"}],
                outcomes={"P1": {"outcome": "already_fixed"}, "P2": {"outcome": "dropped"}, "P3": {"outcome": "routed"}})
    ended = W.new_record("pipeline:docs", ["Q1"], "why", "workshop", NOW, onboard=True)
    ended.update(state="ended")
    page = W.page_rows(NOW + 60, bundles={b["id"]: b for b in (live, ended)}, unit_live=lambda u: True)
    md = "\n".join(W.page_md(page))
    chk(lambda: "onboarding" in md.lower() and "bridge part of the pipeline" in md and "4 old tickets" in md
        and "1 already fixed" in md and "1 dropped" in md and "1 routed" in md and "1 open" in md,
        "page: an onboarding run's line names its home, its member count and each outcome so far (%s)" % md)
    chk(lambda: "1 onboarding" in md, "page: the count line counts the onboarding runs that ended (%s)" % md)
    # a machine: or a game: home (both are onboard classes) is named too, never "an unnamed system"
    for home, words in (("machine:SteveDesktop", "SteveDesktop"), ("game:research-tree", "research tree")):
        r = W.new_record(home, ["M1"], "why", "workshop", NOW, onboard=True)
        r.update(state="live", units=[{"unit": "u-m", "at": NOW, "kind": "launch"}])
        md2 = "\n".join(W.page_md(W.page_rows(NOW + 60, bundles={r["id"]: r}, unit_live=lambda u: True)))
        chk(lambda md2=md2, words=words: words in md2 and "unnamed system" not in md2,
            "page: an onboarding run of %s names its home (%s)" % (home, md2))


def t_the_mods_own_bundle_onboards_its_old_tickets():
    W = WB()
    items = {"MO_OLD": old("MO_OLD", "mod:FlowWorks"), "MO_RED": old("MO_RED", "mod:FlowWorks", effect="cmd:x"),
             "MO_YOUNG": old("MO_YOUNG", "mod:FlowWorks", created_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 60))),
             "MO_OWED": old("MO_OWED", "mod:FlowWorks", kind="owed")}

    def reading(it):
        h = (it.home or {}).get("home", "")
        return {"mod": h[4:] if h.startswith("mod:") else None}
    kw = dict(items=items, reading=reading, prose_of=lambda i: "", refused={}, leased=lambda it: False)
    on = W.mod_members("FlowWorks", set(), NOW, onboard=True, **kw)
    off = W.mod_members("FlowWorks", set(), NOW, onboard=False, **kw)
    chk(lambda: on == ["MO_OLD", "MO_RED", "MO_YOUNG"] and off == ["MO_RED"],
        "mod_members: with mod on, an old ticket of the mod joins its bundle, one filed a minute ago too (no wait by "
        "time); off, a ticket with no test stays out; an owed one never (%s / %s)" % (on, off))
    rec = W.new_record("mod:FlowWorks", ["ROAD", "MO_OLD", "MO_RED"], "why", "maturation", NOW)
    note = W.holder_note(rec, items, {"MO_OLD": None, "MO_RED": "cmd:x"})
    chk(lambda: "MO_OLD" in note and "roles/list_onboard.md" in note,
        "holder_note: an old member is sent through the onboarding role (%s)" % note[-400:])


def t_an_owed_ticket_joins_no_run():
    """RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY: the kind owed is the state guard that replaced the
    24-hour wait: an owed ticket is never old, never a joiner, never a mod member, with or without a check."""
    import types
    import list_dispatch as LD
    W = WB()
    young = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    ow, task = old("OW_OWED", "pipeline:x", kind="owed", created_at=young), old("OW_TASK", "pipeline:x", kind="task",
                                                                                 created_at=young)
    chk(lambda: not W.is_old(ow) and W.is_old(task), "is_old: an owed ticket filed 5 minutes ago is not old; its twin "
                                                     "of kind task is")
    x = lambda **kw: types.SimpleNamespace(**dict({"wait_until": None, "title": "t", "kind": "bug",  # noqa: E731
                                                   "created_at": "2026-11-24T00:00:00Z"}, **kw))
    got = LD.join_candidates({"J": x(), "JO": x(kind="owed")}, NOW, want={"pipeline:x"},
                             system=lambda i: "pipeline:x", facts=lambda t: ([], False), lease=lambda t: None,
                             off=lambda i: (None, None), held=lambda i: None, refused=lambda i: None)
    chk(lambda: got == {"J": "pipeline:x"}, "join_candidates: an owed ticket never joins a bundle (%s)" % got)
    items = {"MW_OWED_TESTED": old("MW_OWED_TESTED", "mod:FlowWorks", kind="owed", effect="cmd:x"),
             "MW_OWED": old("MW_OWED", "mod:FlowWorks", kind="owed"),
             "MW_TESTED": old("MW_TESTED", "mod:FlowWorks", effect="cmd:x")}

    def reading(it):
        h = (it.home or {}).get("home", "")
        return {"mod": h[4:] if h.startswith("mod:") else None}
    got = W.mod_members("FlowWorks", set(), NOW, onboard=True, items=items, reading=reading, prose_of=lambda i: "",
                        refused={}, leased=lambda it: False)
    chk(lambda: got == ["MW_TESTED"], "mod_members: an owed ticket joins no mod bundle, with or without a test (%s)" % got)


def t_a_hand_launch_and_a_bundle_never_take_one_ticket():
    """RIMMANDRAKE_REMOVE_FILER_GRACE_WINDOW_TICKETS_WAITED_A_DAY: the case is real. The lane's tick read the run records,
    then a hand detached_helper launch on HX wrote its record, then the lane writes a bundle led by HA with HX a member.
    The two runs use two clones, so the clone lock does not see it. Both acts take the ticket under the store's lock."""
    import detached_helper as DH
    W = WB()
    items = {"HA": item("HA", home="pipeline:race", effect="cmd:x"), "HX": item("HX", home="pipeline:race")}
    hand = {"unit": "rm-detached-bench-hx-hand-1", "item": "HX", "seat": "BENCH", "status": "launching",
            "at": time.time(), "clone": "/nowhere/HX.det"}
    DH.write_record(hand)
    log = []
    try:
        rc, rec = W.launch_bundle("pipeline:race", ["HA", "HX"], items, "a test", "workshop", now=NOW,
                                  launcher=fake_launch(log))
        chk(lambda: rc == 0 and rec["members"] == ["HA"] and hand["unit"] in str((rec.get("left_out") or {}).get("HX")),
            "launch_bundle: a member that a live hand run holds is left out, with the run named (%s %s)"
            % (rc, {k: rec.get(k) for k in ("members", "left_out")} if isinstance(rec, dict) else rec))
        if isinstance(rec, dict) and rec.get("id"):
            W.store_write(dict(W.store_read(rec["id"]) or rec, state="ended"))
        rc2, why = W.launch_bundle("pipeline:race", ["HX"], items, "a test", "workshop", now=NOW + 5,
                                   launcher=fake_launch(log))
        chk(lambda: rc2 == 2 and hand["unit"] in str(why) and len(log) == 1,
            "launch_bundle: when a live run holds every member, nothing launches and it says why (%s %s)" % (rc2, why))
        if isinstance(why, dict) and why.get("id"):       # a fault let it launch: end it, so the next part is read alone
            W.store_write(dict(W.store_read(why["id"]) or why, state="ended"))
    finally:
        DH.write_record(dict(hand, status="finished"))
    # the other order: the bundle holds HX first, then a hand launch on HX is refused, naming the bundle and the pass
    rc, rec = W.launch_bundle("pipeline:race", ["HA", "HX"], items, "a test", "workshop", now=NOW + 9,
                              launcher=fake_launch(log, "rm-detached-bench-ha-bundle-1"))
    try:
        chk(lambda: rc == 0 and isinstance(rec, dict), "the bundle of HA and HX launches (%s %s)" % (rc, rec))
        why = W.hand_admit("HX", env={})
        chk(lambda: rc == 0 and why and rec["id"] in why and "--skip-launch-checks" in why,
            "hand_admit: a hand launch on a member of a live bundle is refused, naming the bundle and the pass (%s)" % why)
        chk(lambda: W.hand_admit("HX", env={W.ENV: (rec or {}).get("id")}) is None,
            "hand_admit: the bundle's own launch (its id in the env) is admitted")
        chk(lambda: W.hand_admit("SOME_OTHER_TICKET", env={}) is None, "hand_admit: a ticket in no bundle is admitted")
        chk(lambda: W.admit_lock is W._lock, "both acts take the ticket under one lock: the bundle store's")
        caps = []
        real = DH.launch
        DH.launch = lambda *a, **k: caps.append(k.get("admit")) or (0, "DETACHED stub")
        try:
            import contextlib
            import io
            for extra in ([], ["--by-program", "list_dispatch"], ["--skip-launch-checks", "the Conductor's bypass"]):
                with contextlib.redirect_stdout(io.StringIO()):
                    DH.main(["launch", "--seat", "BENCH", "--item", "HX", "--brief", "b", "--budget-usd", "1",
                             "--model", "sonnet"] + extra)
        finally:
            DH.launch = real
        chk(lambda: len(caps) == 3 and caps[0] is W.hand_admit and caps[1] is None and caps[2] is None,
            "detached_helper main: a hand launch is admitted by hand_admit; a program's launch and the bypass are not "
            "(%s)" % caps)
    finally:
        if isinstance(rec, dict) and rec.get("id"):
            W.store_write(dict(W.store_read(rec["id"]) or rec, state="ended"))


def t_a_mod_bundle_takes_an_old_ticket_past_a_block_with_no_end():
    """With mod on, an old ticket of the mod whose block has no end and is idle block_idle_days joins the mod's bundle;
    any other block still keeps it out; the holder's note asks the run to settle the block first (the Conductor,
    2026-11-26, design/specs/2026-11-26-testless-tickets/conductor_decisions.md question 2)."""
    W = WB()
    items = {"MB_STALE": old("MB_STALE", "mod:FlowWorks", blocked=True, blocked_reason="r"),
             "MB_FRESH": old("MB_FRESH", "mod:FlowWorks", blocked=True, blocked_reason="r"),
             "MB_OWNER": old("MB_OWNER", "mod:FlowWorks", blocked=True, blocked_reason="his word", blocked_kind="owner")}

    def reading(it):
        h = (it.home or {}).get("home", "")
        return {"mod": h[4:] if h.startswith("mod:") else None}
    stale = {"MB_STALE": "its block has no end and is idle 5.0 d"}
    kw = dict(items=items, reading=reading, prose_of=lambda i: "", refused={}, leased=lambda it: False)
    got = W.mod_members("FlowWorks", set(), NOW, onboard=True, stale=lambda it: stale.get(it.id), **kw)
    chk(lambda: got == ["MB_STALE"], "mod_members: a block with no end, idle, does not keep an old ticket out; a fresh one "
        "and a block with an end do (%s)" % got)
    plain = W.mod_members("FlowWorks", set(), NOW, onboard=True, **kw)
    chk(lambda: plain == [], "mod_members: with no stale reader every block keeps its ticket out (%s)" % plain)
    ready, out = W.ready_split(["MB_STALE", "MB_OWNER"], items, NOW, refused=lambda i: None, held=lambda i: None,
                               leased=lambda it: False, stale=lambda it: stale.get(it.id))
    chk(lambda: ready == ["MB_STALE"] and "MB_OWNER" in out, "ready_split: stale lets only the endless block through (%s %s)"
        % (ready, out))
    rec = W.new_record("mod:FlowWorks", ["ROAD", "MB_STALE"], "why", "maturation", NOW)
    note = W.holder_note(rec, items, {"MB_STALE": None})
    chk(lambda: "MB_STALE" in note and "--kind" in note and "unblock" in note and "drop" in note,
        "holder_note: a blocked member is told to drop a stale ticket, or type or lift its block, first (%s)" % note[-500:])


def t_a_code_bundle_gets_one_fresh_read():
    """a-code-bundle-gets-one-fresh-read (item RIMMANDRAKE_LAUNCH_BUNDLE_FRESH_READER_THREE_FIXES_UNREAD): an ended bundle
    whose commits change code plans exactly one reader run over those files; a bundle with no code change, or one already
    read, plans none. The end (at_finish, end_bundle) files that reader once, by fresh_reader.file_argv."""
    W = WB()
    rec = dict(bundle_rec(W, ["R1", "R2"]), state="ended")
    code = {"sha": "aaaaaaa111", "ts": NOW + 30, "msg": "R1: the fix\n", "files": [
        "src/RimMandrake/rimflow/foo.py", "design/specs/x/boundary.md", "infrastructure/state/ledger/events/BENCH.jsonl",
        "infrastructure/bundles/%s.md" % rec["id"]]}
    later = {"sha": "bbbbbbb222", "ts": NOW + 60, "msg": "polish: foo; R2 bar\n", "files": [
        "src/RimMandrake/rimflow/foo.py", "src/RimMandrake/Utils/bar.py"]}
    ledger = {"sha": "ccccccc333", "ts": NOW + 70, "msg": "ledger: R1 close\n",
              "files": ["infrastructure/state/ledger/events/BENCH.jsonl"]}
    other = {"sha": "ddddddd444", "ts": NOW + 80, "msg": "OTHER_ITEM: not ours\n", "files": ["src/RimMandrake/rimflow/zed.py"]}
    before = {"sha": "eeeeeee555", "ts": NOW - 80, "msg": "R1: before the bundle\n", "files": ["src/RimMandrake/rimflow/old.py"]}
    commits = [other, ledger, later, code, before]      # git log order: newest first
    q = W.plan_reader(rec, commits)
    chk(lambda: q and q["sha"] == "bbbbbbb222" and q["paths"] == ["src/RimMandrake/rimflow/foo.py",
                                                                   "src/RimMandrake/Utils/bar.py"],
        "reader: an ended bundle with a code commit plans one reader over its code files, newest sha (%s)" % q)
    chk(lambda: W.plan_reader(rec, [ledger, other, before]) is None,
        "reader: a bundle whose commits change no code (ledger only; others' commits; before it began) plans none")
    chk(lambda: W.plan_reader(dict(rec, reader={"at": NOW, "ticket": "X", "rc": 0}), commits) is None,
        "reader: a bundle already read (a reader record) plans none")
    chk(lambda: W.plan_reader(dict(rec, state="live"), commits) is None, "reader: a live bundle plans none")
    chk(lambda: W.plan_reader(rec, commits, owed=lambda sha, ps: []) is None,
        "reader: files that each carry a review record (READ-CLEAN or FLAGGED) owe none, so none is planned")
    chk(lambda: W.resolve([], {}, [], None)[0] is None and "no ticket" in W.resolve([], {}, [], None)[2],
        "polish: an empty id list is refused by name, never a StopIteration")
    import left_open_continue as LOC0
    chk(lambda: LOC0.kick_started("continue kicked u-x-continue (why)") and not LOC0.kick_started(
        "continue refused by control: the run was kicked already") and not LOC0.kick_started("continue NOT kicked: x"),
        "polish: only kick's success line reads as a started restart")
    chk(lambda: W.reader_owed(["a.py", "b.py"], open_paths={"a.py"}, owed_fn=lambda sha, ps: ps) == ["b.py"],
        "reader: a file that an open reader ticket names already (the worker filed it) owes no second read")
    # the step: files exactly one reader, records it, and a second end files none
    rec2 = W.store_write(dict(bundle_rec(W, ["R3"], at=NOW + 1), state="ended"))
    c3 = dict(code, msg="R3: fix\n")
    filed, lines = [], []
    out = W.reader_step(rec2["id"], TMP, NOW + 100, say=lines.append, commits=lambda r, root: [c3],
                        owed=lambda sha, ps: ps, filer=lambda argv, root: filed.append(argv) or 0)
    on = W.store_read(rec2["id"])
    chk(lambda: len(filed) == 1 and "file" in filed[0] and "--effect" in filed[0]
        and any("fresh_reader.py holds aaaaaaa111 src/RimMandrake/rimflow/foo.py" in a for a in filed[0])
        and (on.get("reader") or {}).get("rc") == 0 and on["reader"]["paths"] == ["src/RimMandrake/rimflow/foo.py"],
        "reader: the end files ONE reader ticket over the code files and records it (%s / %s)" % (out, on.get("reader")))
    W.reader_step(rec2["id"], TMP, NOW + 200, say=lines.append, commits=lambda r, root: [c3],
                  owed=lambda sha, ps: ps, filer=lambda argv, root: filed.append(argv) or 0)
    chk(lambda: len(filed) == 1, "reader: a second end of the same bundle files no second reader (never a third read)")
    rec3 = W.store_write(dict(bundle_rec(W, ["R4"], at=NOW + 2), state="ended"))
    W.reader_step(rec3["id"], TMP, NOW + 100, say=lines.append, commits=lambda r, root: 1 / 0,
                  owed=lambda sha, ps: ps, filer=lambda argv, root: filed.append(argv) or 0)
    chk(lambda: len(filed) == 1 and not W.store_read(rec3["id"]).get("reader") and any("could not look" in x for x in lines),
        "reader: commits that cannot be read file nothing, record nothing and say so (%s)" % lines[-1:])
    # one reader per fix sha, each file under the newest bundle commit that changed it; a reader ticket that the worker
    # filed already counts as filed, with no "by hand" line (item RIMMANDRAKE_ACCEPT_READER_ALREADY_FILED_HAND_ACT_ALSO_
    # REFUSED: seen 2026-11-27, b553269938's reader existed, the bundle re-filed its id for a file of fa9a5f4176: exit 2)
    import fresh_reader as FR0
    f1 = {"sha": "fa9a5f4176", "ts": NOW + 30, "msg": "R8: the first fix\n",
          "files": ["src/x/Tools.cs", "src/x/selftest_icon.py", "src/x/validation.py"]}
    f2 = {"sha": "b553269938", "ts": NOW + 60, "msg": "R8: the second fix\n", "files": ["src/x/validation.py"]}
    rec8 = W.store_write(dict(bundle_rec(W, ["R8"], at=NOW + 6), state="ended"))
    q8 = W.plan_reader(rec8, [f2, f1])
    chk(lambda: q8 and q8["groups"] == [{"sha": "b553269938", "paths": ["src/x/validation.py"]},
                                        {"sha": "fa9a5f4176", "paths": ["src/x/Tools.cs", "src/x/selftest_icon.py"]}],
        "reader: one group per fix sha, each file under the newest bundle commit that changed it (%s)" % q8)
    filed8, lines8 = [], []
    out8 = W.reader_step(rec8["id"], TMP, NOW + 100, say=lines8.append, commits=lambda r, root: [f2, f1],
                         owed=lambda sha, ps: ps, filer=lambda argv, root: filed8.append(argv) or 0,
                         tickets=lambda: {FR0.ticket_id("b553269938"): ["src/x/validation.py", "src/x/selftest_icon.py"]})
    r8 = W.store_read(rec8["id"]).get("reader") or {}
    chk(lambda: len(filed8) == 1 and filed8[0][3] == FR0.ticket_id("fa9a5f4176")
        and FR0.parse_title(filed8[0][filed8[0].index("--title") + 1])[0] == ["src/x/Tools.cs", "src/x/selftest_icon.py"]
        and not any("by hand" in x for x in lines8) and r8.get("rc") == 0
        and [t.get("ticket") for t in r8.get("tickets") or []] == [FR0.ticket_id("b553269938"),
                                                                   FR0.ticket_id("fa9a5f4176")],
        "reader: the worker's own reader ticket is filed already (no refusal, no 'by hand' line); the other fix sha "
        "gets its own reader over the files it changed (%s / %s / %s)" % (out8, lines8, r8))
    # many fix shas land with ONE publish, never one each (OPS_WORKER_CLONE_POOL_RESTORE_HMOQ_PBAL, 2026-11-28: 10 readers
    # filed one by one, each with its own --publish, about 45 s each, held finish past TimeoutStopSec=600; systemd killed
    # it, the return step never ran, and the run's clone stood stranded until the pool alarm rang)
    many = [{"sha": "%07x9" % (0xabc0000 + i), "ts": NOW + 30 + i, "msg": "R9: fix %d\n" % i,
             "files": ["src/y/f%d.py" % i]} for i in range(10)]
    rec9 = W.store_write(dict(bundle_rec(W, ["R9"], at=NOW + 7), state="ended"))
    filed9, landed9, lines9 = [], [], []
    try:
        out9 = W.reader_step(rec9["id"], TMP, NOW + 100, say=lines9.append, commits=lambda r, root: list(reversed(many)),
                             owed=lambda sha, ps: ps, filer=lambda argv, root: filed9.append(argv) or 0,
                             tickets=lambda: {}, lander=lambda root, ids: landed9.append(list(ids)) or (0, "PUBLISHED x"))
    except TypeError as e:      # the step before the fix took no lander: it published once per ticket
        out9 = "TypeError: %s" % e
    r9 = W.store_read(rec9["id"]).get("reader") or {}
    chk(lambda: len(filed9) == 10 and not any("--publish" in a for a in filed9) and len(landed9) == 1
        and len(landed9[0]) == 10 and r9.get("landed") == 0 and r9.get("rc") == 0,
        "reader: ten fix shas file ten readers with no --publish each, then land them with ONE publish (%s / %d filed, "
        "%s with --publish / landings %s / %s)" % (out9, len(filed9), sum("--publish" in a for a in filed9),
                                                  [len(x) for x in landed9], {k: r9.get(k) for k in ("rc", "landed")}))
    rec10 = W.store_write(dict(bundle_rec(W, ["R10"], at=NOW + 8), state="ended"))
    lines10 = []
    try:
        out10 = W.reader_step(rec10["id"], TMP, NOW + 100, say=lines10.append, commits=lambda r, root: [dict(c3, msg="R10: x\n")],
                              owed=lambda sha, ps: ps, filer=lambda argv, root: 0, tickets=lambda: {},
                              lander=lambda root, ids: (4, "publish exited 1: the line is jammed"))
    except TypeError as e:
        out10 = "TypeError: %s" % e
    r10 = W.store_read(rec10["id"]).get("reader") or {}
    chk(lambda: r10.get("landed") == 4 and "NOT landed" in out10
        and any("not landed" in x and "./publish --ledger" in x for x in lines10),
        "reader: a landing that fails is recorded, said to the Conductor with the publish that passes, and the return "
        "step's own shard publish is the second chance (%s / %s / %s)" % (out10, lines10, r10.get("landed")))
    # the wiring: at_finish's end and the Conductor's end both call the step
    import left_open_continue as LOC
    import detached_helper as DH
    rec4 = bundle_rec(W, ["R5"], at=NOW + 3)
    r = run_rec(W, rec4, unit="u-r5")
    DH.write_record(dict(r, status="finished"))
    seen = []
    orig = W.reader_step
    W.reader_step = lambda bid, root, now, **k: seen.append((bid, root)) or "reader: stub"
    try:
        LOC.at_finish(r, {"state": "done", "notes": []}, TMP, NOW + 100, continuer=lambda rr, q: "x",
                      states_reader=lambda clone, ids: facts_of(R5={"state": "done"}))
        rec5 = bundle_rec(W, ["R6"], at=NOW + 4)
        W.end_bundle(rec5["id"], "by hand", NOW + 10, say=lines.append, unit_live=lambda u: False)
    finally:
        W.reader_step = orig
    chk(lambda: (rec4["id"], TMP) in seen and any(b == rec5["id"] for b, _ in seen),
        "reader: a bundle's end at finish (its run's clone) and the Conductor's end both run the reader step (%s)" % seen)
    # the real path: only the filer is injected, so the step reads a real git clone (bundle_commits: fetch, log, parse)
    # and its own owed drops a file that an open reader ticket names (open_reader_paths, the one read of the ledger,
    # is patched). Every case above injects both reads, so a git read that lost the files passed them all.
    got = _real_reader_path(W, lines)
    chk(lambda: got["filed"] == 1 and got["fix"][:12] in got["effect"] and got["effect"].endswith(" src/a/fix.py"),
        "reader, real git: the step files one reader over the code file of the bundle's commit, by its sha; not the "
        "commit before it began, another item's commit, design prose or a file an open reader names (%s)" % got)


def _real_reader_path(W, lines):
    """A throwaway origin and clone: before (R7, before the bundle began), fix (R7: code, design prose, a file an open
    reader names), other (another item). -> {"filed", "effect", "fix"} from W.reader_step with only its filer faked."""
    import subprocess as sp
    import fresh_reader as FRD
    import time_budget as TB
    g = tempfile.mkdtemp(prefix="reader-git-", dir=TMP)
    org, cl = os.path.join(g, "origin.git"), os.path.join(g, "clone")
    who = {"GIT_AUTHOR_NAME": "selftest", "GIT_AUTHOR_EMAIL": "selftest@invalid", "GIT_COMMITTER_NAME": "selftest",
           "GIT_COMMITTER_EMAIL": "selftest@invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}

    def git(*a, cwd=None, when=None):
        env = dict(os.environ, **who)
        if when:
            env.update(GIT_AUTHOR_DATE="@%d +0000" % when, GIT_COMMITTER_DATE="@%d +0000" % when)
        r = sp.run(["git"] + list(a), cwd=cwd or cl, env=env, capture_output=True, text=True, timeout=TB.CALL_S)
        if r.returncode:
            raise RuntimeError("git %s: %s" % (" ".join(a), r.stderr[-200:]))
        return r.stdout.strip()

    def commit(msg, files, when=None):
        for f in files:
            os.makedirs(os.path.dirname(os.path.join(cl, f)), exist_ok=True)
            with open(os.path.join(cl, f), "a") as h:
                h.write("x\n")
        git("add", "--", *files)
        git("commit", "-q", "-m", msg, when=when)
        return git("rev-parse", "HEAD")
    git("init", "-q", "--bare", "-b", "main", org, cwd=g)
    git("clone", "-q", org, cl, cwd=g)
    git("checkout", "-q", "-b", "main")
    commit("R7: before the bundle began\n", ["src/a/old.py"], when=NOW - 3600)
    fix = commit("R7: the fix\n", ["src/a/fix.py", "design/specs/x/boundary.md", "src/a/named.py"])
    commit("OTHER_ITEM: not ours\n", ["src/a/zed.py"])
    git("push", "-q", "origin", "main")
    rec = W.store_write(dict(bundle_rec(W, ["R7"], at=NOW + 5), state="ended"))
    filed = []
    keep = W.open_reader_paths, FRD.owed_paths
    W.open_reader_paths, FRD.owed_paths = (lambda root: {"src/a/named.py"}), (lambda sha, ps: list(ps))
    try:
        W.reader_step(rec["id"], cl, NOW + 100, say=lines.append, filer=lambda argv, root: filed.append(argv) or 0)
    finally:
        W.open_reader_paths, FRD.owed_paths = keep
    eff = [a for x in filed for a in x if str(a).startswith("cmd:")]
    return {"filed": len(filed), "effect": eff[0] if eff else None, "fix": fix, "said": lines[-1:]}


# The promises of the section "Large bundles by home" (item RIMMANDRAKE_FILL_BUNDLES_BY_HOME_HOLD_MEDIAN_ONE_TODAY): their
# tests live in selftest_bundle_hold.py; each runs here by its name, and its failures count here.
def _bh(name):
    import selftest_bundle_hold as BH
    n = len(BH.FAILS)
    getattr(BH, name)()
    FAILS.extend(BH.FAILS[n:])


def t_every_lane_ticket_has_a_real_home():
    _bh("t_every_lane_ticket_has_a_real_home")


def t_a_home_holds_until_five_or_the_hold_time():
    _bh("t_a_home_holds_until_five_or_the_hold_time")


def t_the_replay_of_nov_27_reads_a_median_of_five():
    _bh("t_the_replay_of_nov_27_reads_a_median_of_five")


def t_no_ticket_waits_past_the_hold_time():
    _bh("t_no_ticket_waits_past_the_hold_time")


def t_an_urgent_ticket_never_waits():
    _bh("t_an_urgent_ticket_never_waits")


def t_the_lane_holds_before_its_room_gates():
    _bh("t_the_lane_holds_before_its_room_gates")


def t_the_hold_yields_to_idle_room():
    _bh("t_the_hold_yields_to_idle_room")


def t_a_bundle_takes_one_slot():
    _bh("t_a_bundle_takes_one_slot")


def t_fresh_reader_tickets_fold():
    _bh("t_fresh_reader_tickets_fold")


def t_the_live_replay_models_the_live_routes():
    _bh("t_the_live_replay_models_the_live_routes")


def t_the_live_replay_reads_close_to_the_lane():
    _bh("t_the_live_replay_reads_close_to_the_lane")



def t_a_lapsed_run_lease_holds_its_ticket():
    """2026-11-30: a run on Archmagi took RIMMANDRAKE_OFFER_EARLY_LOOK_ON_VISUAL_MODS_HE_MAY_SKIP as the second item of its
    brief (lease 08:43Z, role_unit set). A launched run never renews, so the lease lapsed at 09:28Z; its record lives on
    Archmagi, so run_holds on SteveDesktop could not see it. At 09:35Z the SteveDesktop onboarding bundle took the item and
    built the same work again. A lapsed lease of a launched run holds until a note says that run ended."""
    import inspect
    import list_dispatch as LD
    W = WB()
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))  # noqa: E731
    unit = "rm-detached-bench-trim-blind-1796028083"

    def leased(taken_ago, role_unit=unit, life=2700, state="doing"):
        t = NOW - taken_ago
        return item("LX", state=state, owner="BENCH", lease={"token": "BENCH.pid1.aa", "seat": "BENCH", "taken": iso(t),
                                                         "expires": iso(t + life), "renewed": iso(t), "released": None,
                                                         "role_unit": role_unit})
    lapsed = leased(52 * 60)
    why = W.lease_hold(lapsed, NOW, set())
    chk(lambda: isinstance(why, str) and unit in why, "a lapsed lease of a launched run with no end note holds (%r)" % why)
    end = [{"event": "note", "id": "OTHER", "text": "DETACHED run %s ended success (exited 0) after 4000 s" % unit}]
    chk(lambda: W.ended_runs(end) == {unit} and W.lease_hold(lapsed, NOW, W.ended_runs(end)) is None,
        "its end note (on any item: the run's own) frees it")
    chk(lambda: W.lease_hold(leased(W.REMOTE_QUIET_S + 60), NOW, set()) is None,
        "past the remote quiet time it holds no more (a run that died with no note)")
    chk(lambda: W.lease_hold(leased(52 * 60, role_unit=""), NOW, set()) is None,
        "a window's lapsed lease holds nothing: a window renews, or it is gone")
    chk(lambda: W.lease_hold(leased(60), NOW, set()) is True, "a live lease holds, as before")
    chk(lambda: W.lease_hold(leased(52 * 60, state="ready"), NOW, set()) is None, "an item not doing is not held")
    ready, out = W.ready_split(["LX"], {"LX": lapsed}, NOW, refused=lambda i: None, held=lambda i: None,
                               leased=lambda it: W.lease_hold(it, NOW, set()))
    chk(lambda: ready == [] and unit in out.get("LX", ""), "ready_split leaves it out, the run named (%s)" % out)
    src = inspect.getsource(LD.onboard_facts) + inspect.getsource(W.cmd_launch) + inspect.getsource(W.mod_members)
    chk(lambda: src.count("lease_hold(") >= 3 and "ended_runs(" in src,
        "the onboarding left_out, the hand launch and the mod's bundle all read lease_hold")


def t_a_bundle_on_a_host_leaves_out_a_member_a_run_here_holds():
    """A bundle sent to a host reads this machine's run records under the store lock first (run_holds), as a bundle
    here does: the host's own sort cannot see a run that lives here (2026-11-30, item
    RIMMANDRAKE_STOP_LANE_SECOND_RUN_ON_ITEM_LIVE_ON_OTHER_HOST: the Conductor's run here, a lane run on SteveDesktop on
    the same item 63 s later). A held member is not sent and is left out with its run named; when every member is held,
    nothing goes over ssh."""
    import detached_helper as DH
    W = WB()
    DH.write_record({"seat": "BENCH", "item": "LV1", "unit": "rm-detached-bench-lv1-here", "status": "launching",
                     "at": NOW - 10, "model": "opus", "budget_usd": 100.0, "state": os.environ["RM_DISPATCHER_STATE"]})
    seen = []

    def runner(argv, **kw):
        seen.append(argv)
        return types.SimpleNamespace(returncode=0, stderr="", stdout=(
            "SYNCED abc -> def\nBUNDLE WB-pipeline-onerun-1 of pipeline:onerun launched: rm-detached-onerun-1; "
            "1 member(s): LV2\n"))
    rc, rec = W.launch_remote("SteveDesktop", "pipeline:onerun", ["LV1", "LV2"], "why", "workshop", now=NOW, runner=runner)
    cmd = seen[0][-1] if seen else ""
    chk(lambda: rc == 0 and "./pipe bundle LV2 --why" in cmd and "LV1" not in cmd,
        "launch_remote: a member a run here holds is not sent to the host (%s %s)" % (rc, cmd[-120:]))
    chk(lambda: "rm-detached-bench-lv1-here" in (rec.get("left_out") or {}).get("LV1", ""),
        "launch_remote: the held member is left out with its run named (%s)" % rec.get("left_out"))
    seen.clear()
    rc2, why2 = W.launch_remote("SteveDesktop", "pipeline:onerun2", ["LV1"], "why", "workshop", now=NOW, runner=runner)
    chk(lambda: rc2 == 2 and "rm-detached-bench-lv1-here" in str(why2) and not seen
        and not W.live_bundles().get("pipeline:onerun2"),
        "launch_remote: every member held: nothing goes over ssh and no placeholder stays (%s %s)" % (rc2, why2))


def main():
    for t in [t_a_bundle_on_a_host_leaves_out_a_member_a_run_here_holds, t_sort_runs_each_members_test_and_closes_only_green, t_sort_dry_closes_nothing, t_members_are_one_system,
              t_ready_members_only, t_one_live_bundle_per_system, t_the_record_is_written_at_launch,
              t_the_brief_names_every_member_and_the_role, t_the_brief_carries_the_polish_of_its_files, t_the_lane_launches_one_bundle_per_system,
              t_the_lane_bundles_a_home_not_a_ticket, t_a_bundle_on_another_machine_is_live_here,
              t_a_bundle_on_another_host_launches_there,
              t_context_reads_the_own_session, t_outcomes_are_read_from_the_ledger,
              t_restart_until_each_member_has_an_outcome, t_finish_writes_the_bundles_end,
              t_a_restart_that_ended_no_member_raises, t_the_real_restart_path_keeps_the_progress_guard,
              t_a_restart_cut_short_from_outside_is_restarted,
              t_a_restart_that_ended_by_itself_with_no_member_ended_raises,
              t_a_restart_that_never_starts_leaves_the_bundle_gated,
              t_a_live_bundle_takes_its_homes_new_tickets_at_restart,
              t_a_bundle_with_every_outcome_ends, t_a_refused_member_is_stopped_with_its_reason,
              t_live_pass_takes_a_free_game_or_says_unrun, t_live_pass_asks_the_games_of_this_machine,
              t_the_page_shows_each_live_bundle,
              t_the_maturation_road_back_is_one_bundle, t_a_test_never_writes_the_real_store,
              t_the_conductor_ends_a_dead_bundle, t_five_tickets_two_fixed_one_run,
              t_each_limit_names_its_danger, t_old_tickets_are_onboarded_by_home, t_an_archmagi_only_home_runs_on_archmagi,
              t_an_onboarding_run_goes_where_its_members_can_be_worked,
              t_an_onboarding_member_is_ready_or_left_out_with_its_reason, t_an_old_ticket_with_a_live_run_leads_no_onboarding_run, t_an_old_ticket_with_any_hold_row_leads_no_onboarding_run,
              t_the_onboard_classes_are_data,
              t_one_onboarding_beside_no_live_bundle, t_an_onboarding_that_could_not_look_starts_nothing,
              t_a_home_lead_takes_its_old_tickets, t_the_onboarding_brief_sorts_before_it_checks,
              t_a_routed_member_has_an_outcome, t_a_rehomed_member_has_an_outcome,
              t_an_onboarding_on_a_host_keeps_its_old_tickets,
              t_the_page_shows_each_onboarding_run, t_the_mods_own_bundle_onboards_its_old_tickets,
              t_an_owed_ticket_joins_no_run, t_a_hand_launch_and_a_bundle_never_take_one_ticket, t_a_lapsed_run_lease_holds_its_ticket,
              t_a_mod_bundle_takes_an_old_ticket_past_a_block_with_no_end,
              t_a_code_bundle_gets_one_fresh_read, t_every_lane_ticket_has_a_real_home,
              t_a_home_holds_until_five_or_the_hold_time, t_the_replay_of_nov_27_reads_a_median_of_five,
              t_no_ticket_waits_past_the_hold_time, t_an_urgent_ticket_never_waits,
              t_the_lane_holds_before_its_room_gates, t_the_hold_yields_to_idle_room, t_a_bundle_takes_one_slot,
              t_fresh_reader_tickets_fold,
              t_the_live_replay_models_the_live_routes, t_the_live_replay_reads_close_to_the_lane]:
        print("-- %s" % t.__name__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            FAILS.append("%s raised %s: %s" % (t.__name__, type(e).__name__, e))
            print("FAIL %s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("selftest_work_bundle: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
