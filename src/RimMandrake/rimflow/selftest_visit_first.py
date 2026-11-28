#!/usr/bin/env python3
"""selftest_visit_first.py: the promises of design/specs/2026-11-28-visit-first/boundary.md, one test each.

Item RIMMANDRAKE_RUN_OWED_VISIT_BEFORE_OLD_TICKETS_WAITED_DAY. Offline: a fake mod folder, a fake ledger, fake run
records and a fake clock; the real visit_first, work_bundle.loc_plan, list_dispatch.decide,
maturation_dispatch.decide_ingame/visit_writers and maturation_now.conductor_needs.
"""
import json
import os
import re
import shutil
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "..", "Utils"))

import visit_first as VF  # noqa: E402

FAILS = []
MOD = "FakeMod"
NOW = 1795894632.0     # 2026-11-28 about 11:37 AM PST
OPENED = "2026-11-27T16:48:23-08:00"


def check(name, ok, detail=""):
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, "" if ok else ": %s" % detail))
    if not ok:
        FAILS.append(name)


class It(object):
    def __init__(self, iid, state="proposed", caused_by=None, title=""):
        self.id, self.state, self.caused_by, self.title = iid, state, caused_by, title


def fake_root(stage="in_game", exit_written=False, walk_end="2026-11-25T20:16:31-08:00", version_state="locked",
              rows=None):
    root = tempfile.mkdtemp(prefix="vf_")
    v = os.path.join(root, "design", "concepts", MOD, "version")
    os.makedirs(os.path.join(v, "in_game", "visit_2"))
    os.makedirs(os.path.join(v, "walk_brief"))
    os.makedirs(os.path.join(v, "next_version"))
    os.makedirs(os.path.join(root, "infrastructure", "state", "fast_adds"))
    json.dump({"mod": MOD, "version": "0.1.0", "state": version_state, "locked_on": "2026-11-13"},
              open(os.path.join(v, "VERSION.json"), "w"))
    moves = [{"from": "blind_challenge", "to": "in_game", "at": "2026-11-20T10:00:00-08:00"},
             {"from": "in_game", "to": "pre_human", "at": "2026-11-21T10:00:00-08:00"},
             {"from": "pre_human", "to": "his_walk", "at": "2026-11-21T11:00:00-08:00"},
             {"from": "his_walk", "to": "offline_build", "at": walk_end, "item": "FAKE_ROUTE_WALK_TWO"},
             {"from": "blind_challenge", "to": "in_game", "at": OPENED, "item": "RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE"}]
    if stage != "in_game":
        moves.append({"from": "in_game", "to": stage, "at": "2026-11-28T12:00:00-08:00"})
    json.dump({"mod": MOD, "version": "0.1.0", "stage": stage, "since": OPENED, "moves": moves},
              open(os.path.join(v, "stage_record.json"), "w"))
    if exit_written:
        open(os.path.join(v, "in_game", "visit_2", "SUMMARY.md"), "w").write("# v\n## Exit\nexit_met: true\n")
    json.dump({"tests": {"sc_red": {"kind": "live", "stage": "6"}, "sc_green": {"kind": "live", "stage": "6"},
                         "T_OFF": {"kind": "offline", "runs_today": {"result": "PASS"}}},
               "bars": [{"id": "bar_a", "decides": ["sc_red", "sc_green", "T_OFF"]}]},
              open(os.path.join(v, "test_table.json"), "w"))
    json.dump({"ids": ["bar_a"]}, open(os.path.join(v, "locked_bars.json"), "w"))
    with open(os.path.join(v, "in_game", "visit_2", "rows.jsonl"), "w") as f:
        for r in rows or [{"test": "sc_red", "outcome": "MOD FAILURE"}, {"test": "sc_green", "outcome": "SUCCESS"}]:
            f.write(json.dumps(r) + "\n")
    open(os.path.join(v, "walk_brief", "walk_2_result.md"), "w").write("faults: FAKE_WALK_FAULT_ONE_FILED\n")
    open(os.path.join(v, "next_version", "README.md"), "w").write("- FAKE_NEXT_VERSION_IDEA_WAITS\n")
    json.dump({"id": "FAKE_FAST_ADD_HIS_IDEA", "mod": MOD},
              open(os.path.join(root, "infrastructure", "state", "fast_adds", "FAKE_FAST_ADD_HIS_IDEA.json"), "w"))
    return root


def ledger(*items):
    its = {i.id: i for i in items}
    return its, {i.id: [] for i in items}


def prose(texts=None):
    texts = texts or {}
    return lambda iid: texts.get(iid, "")


# ---- the promises ---------------------------------------------------------------------------------------------------

def t_an_off_path_ticket_waits_while_a_visit_is_owed():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        check("1 the window is open and the visit owed", st["window"] and st["owed"] and st["visit"] == 2, st)
        items, by = ledger(It("OLD_TICKET_ONE_HARNESS"), It("OLD_TICKET_TWO_ROWS"))
        g = VF.gate(list(items), st, items, by, prose())
        check("1 both off-path tickets are held", g["hold"] and sorted(g["held"]) == sorted(items), g)
        why = g["held"].get("OLD_TICKET_ONE_HARNESS", "")
        check("1 the reason names the walk, the version and the visit",
              "waits for the walk of FakeMod 0.1.0" in why and "decides no bar of the locked version" in why
              and "in-game visit 2 owed since" in why and "visit_first.py on-path OLD_TICKET_ONE_HARNESS" in why, why)
        import maturation_dispatch as MD
        row = {"mod": MOD}
        f = {"mod": MOD, "visit": 2, "version": "0.1.0", "exit": {"state": "absent"}, "owed": "run", "live_units": [],
             "last_end": None, "killed": {}}
        MD.decide_ingame({"ingame_enabled": True, "ingame_cap_tokens": 1000, "game_instances": ["a", "b"]}, {}, f, row,
                         lambda d, why, need=None: row.update(decision=d, why=why), NOW, (True, "ok"), 0, [], None)
        check("1 with no run on the mod the tick's decision is the visit", row.get("decision") in (
            "launch", "bridge_held", "driver_busy"), row)
    finally:
        shutil.rmtree(root)
    # a red decider is read in the order the rows were made (build_match._visit_rows: the early rows of visit k, then
    # visit k's own rows), and a spoiled row never replaces a real one (live_kinds.later). Measured 2026-11-28: an early
    # FAIL of ExplosiveKnockback's visit 1 read as newer than its visit 2 and 3 PASS rows of sc_save_in_air.
    root = fake_root(rows=[{"test": "sc_red", "outcome": "MOD FAILURE"}, {"test": "sc_green", "outcome": "SUCCESS"},
                           {"test": "sc_late", "outcome": "COULD NOT LOOK", "verdict": "COULD NOT LOOK"}])
    try:
        v = os.path.join(root, "design", "concepts", MOD, "version")
        tt = json.load(open(os.path.join(v, "test_table.json")))
        tt["tests"]["sc_late"] = {"kind": "live", "stage": "6"}
        tt["bars"][0]["decides"].append("sc_late")
        json.dump(tt, open(os.path.join(v, "test_table.json"), "w"))
        with open(os.path.join(v, "in_game", "early_rows.jsonl"), "w") as f:
            for r in ({"test": "sc_green", "outcome": "MOD FAILURE", "verdict": "FAIL", "before_visit": 1},
                      {"test": "sc_late", "outcome": "SUCCESS", "verdict": "PASS", "before_visit": 2}):
                f.write(json.dumps(r) + "\n")
        st = VF.mod_state(root, MOD)
        check("1 a decider's newest row decides, in the order made: sc_red is red, sc_green and sc_late are not",
              sorted(st["red"]) == ["sc_red"], st["red"])
        items, by = ledger(It("OLD_TICKET_NAMES_GREEN", title="re-run sc_green"),
                           It("OLD_TICKET_NAMES_LATE", title="sc_late flaked"))
        g = VF.gate(list(items), st, items, by, prose())
        check("1 a ticket naming a decider that passed since its old early FAIL is off the path and waits",
              g["hold"] and sorted(g["held"]) == sorted(items), g)
    finally:
        shutil.rmtree(root)


def t_off_path_rides_along_while_an_on_path_fix_is_open():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        fix = It("FAKE_FIX_OF_VISIT_FAULT", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        old = It("OLD_TICKET_ONE_HARNESS")
        items, by = ledger(fix, old)
        g = VF.gate([old.id, fix.id], st, items, by, prose())
        check("2 an open on-path fix lets the off-path ticket ride along", not g["hold"] and not g["held"]
              and g["on"] == [fix.id], g)
        fix.state = "done"
        g = VF.gate([old.id, fix.id], st, items, by, prose())
        check("2 when the fix closes the off-path ticket waits again", g["hold"] and list(g["held"]) == [old.id], g)
    finally:
        shutil.rmtree(root)


def t_off_path_work_returns_after_his_walk():
    for stage, vs, label in (("offline_build", "locked", "the walk ended and the record moved on"),
                             ("passed", "passed", "the version passed")):
        root = fake_root(stage=stage, version_state=vs)
        try:
            st = VF.mod_state(root, MOD)
            items, by = ledger(It("OLD_TICKET_ONE_HARNESS"))
            g = VF.gate(list(items), st, items, by, prose())
            check("3 %s: nothing is held" % label, not st["window"] and not g["hold"] and not g["held"], (st["why"], g))
        finally:
            shutil.rmtree(root)
    root = fake_root(stage="his_walk")
    try:
        st = VF.mod_state(root, MOD)
        items, by = ledger(It("OLD_TICKET_ONE_HARNESS"))
        g = VF.gate(list(items), st, items, by, prose())
        check("3 before his walk ends the ticket still waits", st["window"] and g["hold"], g)
    finally:
        shutil.rmtree(root)


def _bundle(members, system="mod:%s" % MOD):
    return {"id": "WB-mod-FakeMod-1", "system": system, "members": members, "at": NOW - 7200, "state": "live",
            "state_file": "infrastructure/bundles/WB-mod-FakeMod-1.md",
            "units": [{"unit": "u-launch", "at": NOW - 7200, "kind": "launch", "ended_before": 0}]}


def _loc(b, facts, vg):
    import work_bundle as WB
    keep = (WB.store_read, WB.visit_reading)
    WB.store_read = lambda bid: b
    WB.visit_reading = lambda bundle, ids, now=None: vg(ids)
    try:
        return WB.loc_plan({"unit": "u-launch", "env": {WB.ENV: b["id"]}, "result": "success"}, facts, NOW, {},
                           {"unit": "u-launch"}, lambda rec, target, gates: None)
    finally:
        WB.store_read, WB.visit_reading = keep


def t_a_bundle_restart_waits_for_the_visit():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        fix = It("FAKE_FIX_OF_VISIT_FAULT", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        a, b2 = It("OLD_TICKET_ONE_HARNESS"), It("OLD_TICKET_TWO_ROWS")
        items, by = ledger(a, b2, fix)
        open_f = {"state": "proposed", "wait_until": None, "refusal": None, "close_ts": None, "route_ts": None,
                  "home": "mod:FakeMod"}
        facts = {a.id: dict(open_f), b2.id: dict(open_f), fix.id: dict(open_f)}

        def vg(ids):
            return VF.gate(ids, st, items, by, prose())
        p = _loc(_bundle([a.id, b2.id, fix.id]), facts, vg)
        check("4 an open on-path member restarts the bundle, on-path first",
              p["act"] == "continue" and p["target"] == fix.id, p)
        facts[fix.id] = dict(open_f, state="done", close_ts="2026-11-28T19:00:00Z")
        fix.state = "done"
        p = _loc(_bundle([a.id, b2.id, fix.id]), facts, vg)
        q = p.get("bundle_plan") or {}
        check("4 with only off-path members open the bundle is not restarted",
              p["act"] == "none" and q.get("act") == "end" and q.get("walk_wait"), p)
        check("4 its reason says that they wait for the walk", "waits for the walk of FakeMod 0.1.0" in p["why"], p["why"])
        p = _loc(_bundle([a.id, b2.id], system="pipeline:maturation"), {a.id: dict(open_f), b2.id: dict(open_f)},
                 lambda ids: None)
        check("4 a bundle that is no mod's restarts as before", p["act"] == "continue", p)
    finally:
        shutil.rmtree(root)


def t_a_waiting_ticket_says_why():
    import list_dispatch as LD
    import list_pipeline as LP
    import maturation_nonmod as MNM
    cfg = LD.load_cfg()
    cfg["enabled"] = True
    mw = {"mod": MOD, "why": "its home is mod:FakeMod", "unreadable": None}
    why = "waits for the walk of FakeMod 0.1.0: it decides no bar of the locked version (in-game visit 2 owed since x)"
    facts = {"items": {"T_WAITS": {"state": "proposed", "effect": "cmd:true", "mod_work": mw, "events": 1, "title": "x",
                                   "walk_wait": why},
                       "T_PLAIN": {"state": "proposed", "effect": "cmd:true", "mod_work": mw, "events": 1, "title": "x"}},
             "runs": {}, "other_live": 0}
    rows, _ = LD.decide(cfg, {}, facts, NOW)
    by = {r["item"]: r for r in rows}
    check("5 the waiting ticket has a state of its own", by["T_WAITS"]["decision"] == "walk_wait", by["T_WAITS"])
    check("5 its words say why", "waits for the walk of FakeMod 0.1.0" in by["T_WAITS"]["why"]
          and "decides no bar" in by["T_WAITS"]["why"], by["T_WAITS"]["why"])
    check("5 a ticket with no wait keeps mod_work", by["T_PLAIN"]["decision"] == "mod_work", by["T_PLAIN"])
    # the page's one rule (page_class) reads such a ticket as its mod's, so the non-mod block never counts it; a
    # walk_wait row on a ticket of the block is older than its state now and is placed by its stage, never could-not-look
    check("5 the page reads the waiting ticket as its mod's work, not as could-not-look",
          MNM.page_class("T_WAITS", facts["items"]["T_WAITS"], [], set(), (), lambda it: it["mod_work"]) == ("mod", MOD)
          and "walk_wait" in MNM.OLD_MOD_ROWS
          and MNM.group_of({"decision": "walk_wait", "why": why}, {"stage": "waiting", "why": "x"}) == "waiting",
          MNM.group_of({"decision": "walk_wait", "why": why}, {"stage": "waiting", "why": "x"}))
    check("5 the lane's verdict reader counts it as not run", "walk_wait" in LP._NOT_RUN)
    check("5 the row names its mod", LD._mod_fields(facts["items"]["T_WAITS"], by["T_WAITS"]).get("mod") == MOD)
    check("5 a waiting ticket with no outcome check still gets its row",
          LD.listed(False, None, False, None, None, why) and not LD.listed(False, None, False, None, None, None)
          and LD.listed(True, None, False, None, None, None))
    root = fake_root()
    try:
        fix = It("FAKE_FIX_OF_VISIT_FAULT", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        items, by_ = ledger(It("OLD_TICKET_ONE_HARNESS"), fix, It("FAKE_NEXT_VERSION_IDEA_WAITS"))
        w = VF.Waits(items, root=root, ledger_fn=lambda: (items, by_), prose_of=prose(), road_back_fn=lambda m: set())
        ww = w.of(MOD, "OLD_TICKET_ONE_HARNESS")
        check("5 the lane's reader gives an off-path ticket the waiting words", bool(ww) and
              "waits for the walk of FakeMod 0.1.0" in ww and "decides no bar of the locked version" in ww, ww)
        check("5 an on-path ticket does not wait", w.of(MOD, fix.id) is None)
        check("5 a ticket the next-version list names waits", bool(w.of(MOD, "FAKE_NEXT_VERSION_IDEA_WAITS")))
    finally:
        shutil.rmtree(root)
    root = fake_root(stage="offline_build")
    try:
        items, by_ = ledger(It("OLD_TICKET_ONE_HARNESS"))
        w = VF.Waits(items, root=root, ledger_fn=lambda: (items, by_), prose_of=prose(), road_back_fn=lambda m: set())
        check("5 outside the window nothing waits", w.of(MOD, "OLD_TICKET_ONE_HARNESS") is None)
    finally:
        shutil.rmtree(root)


def t_a_ticket_it_cannot_class_waits_and_holds_no_visit():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        items, by = ledger(It("OLD_TICKET_PROSE_GONE"))
        g = VF.gate(list(items), st, items, by, lambda iid: None)
        why = g["held"].get("OLD_TICKET_PROSE_GONE", "")
        check("6 a ticket whose prose cannot be read is unread and waits", g["unread"] == ["OLD_TICKET_PROSE_GONE"]
              and "could not look whether it is on the path" in why and "holds no visit" in why, g)
        check("6 the held row names the cause", "its prose could not be read" in why, why)
        g = VF.gate(list(items), st, items, None, prose())
        check("6 an unread ledger is unread too, never on the path", g["unread"] == ["OLD_TICKET_PROSE_GONE"], g)
        import maturation_dispatch as MD
        vw = MD.visit_writers(MOD, [], [], lambda i: None, set(), probe=lambda u, m: None)
        check("6 a ticket is no run: the visit reading counts nothing for it", vw["writers"] == [], vw)
    finally:
        shutil.rmtree(root)


def _rec(unit, item, env=None, status="running", **kw):
    return dict({"unit": unit, "item": item, "env": env or {}, "status": status}, **kw)


class _Probe(object):
    def __init__(self, ok, value=None, why=""):
        self.ok, self.value, self.why = ok, value, why


def t_a_writer_on_the_mod_holds_the_visit():
    import maturation_dispatch as MD
    recs = [_rec("u-fast", "FAKE_FAST_ADD_HIS_IDEA"), _rec("u-home", "FAKE_HOMED_TICKET"),
            _rec("u-touch", "FAKE_NO_HOME_TICKET"), _rec("u-other", "OTHER_MOD_TICKET", {"RM_CONTROL_MOD": "Other"}),
            _rec("u-idle", "FAKE_PIPELINE_TICKET"), _rec("u-done", "FAKE_HOMED_TICKET", status="finished")]
    touches = {"u-touch": _Probe(True, True), "u-idle": _Probe(True, False)}
    vw = MD.visit_writers(MOD, [], recs, lambda i: MOD if i == "FAKE_HOMED_TICKET" else None,
                          {"FAKE_FAST_ADD_HIS_IDEA"}, probe=lambda u, m: touches[u])
    check("7 a fast add, a homed ticket and a run on the mod's files are writers",
          sorted(vw["writers"]) == ["u-fast", "u-home", "u-touch"], vw)
    check("7 each writer says why", all(vw["why"].get(u) for u in vw["writers"]), vw)
    row = {"mod": MOD}
    f = {"mod": MOD, "visit": 2, "version": "0.1.0", "exit": {"state": "absent"}, "owed": "run", "live_units": [],
         "visit_writers": vw["writers"], "visit_writer_why": vw["why"], "last_end": None, "killed": {}}
    MD.decide_ingame({"ingame_enabled": True, "ingame_cap_tokens": 1000}, {}, f, row,
                     lambda d, why, need=None: row.update(decision=d, why=why), NOW, (True, "ok"), 0, [], None)
    check("7 the tick starts no visit beside a writer", row.get("decision") == "live" and "u-fast" in row["why"], row)
    # OPS_MATURATION_MOD_STALLED_KHOT_RRON (2026-11-28 22:03Z): FlowWorks read maturation.stalled 1 while a fast add,
    # a writer that is not in live_units, held its visit: the live row named no wait, so the classifier read 'waiting
    # on nothing running' and called the mod stalled after 10 min
    import maturation_autonomy as AUT
    ks = {}
    for dt_min in (0, 30):
        r = dict(row, live=f["live_units"])
        AUT._klass({}, ks, r, NOW + dt_min * 60, {})
    check("7 the writer is the named wait: 30 min on is no stall", "u-fast" in str(r.get("waits_on"))
          and not r.get("stalled"), r)


def t_a_read_only_run_holds_no_visit():
    import maturation_dispatch as MD
    recs = [_rec("u-census", "FAKE_EXPLAIN_FAKEMOD_CENSUS", {"RM_CONTROL_MOD": MOD, "RM_READ_ONLY": "1"}),
            _rec("u-report", "FAKE_REPORT_NO_MOD", {"RM_READ_ONLY": "1"})]
    vw = MD.visit_writers(MOD, ["u-census"], recs, lambda i: MOD, set(), probe=lambda u, m: _Probe(True, True))
    check("8 a read-only run is no writer, placed or not", vw["writers"] == [] and vw["read_only"] == ["u-census"], vw)
    row = {"mod": MOD}
    f = {"mod": MOD, "visit": 2, "version": "0.1.0", "exit": {"state": "absent"}, "owed": "run",
         "live_units": ["u-census"], "read_only_units": vw["read_only"], "last_end": None, "killed": {}}
    MD.decide_ingame({"ingame_enabled": True, "ingame_cap_tokens": 1000, "game_instances": ["a", "b"]}, {}, f, row,
                     lambda d, why, need=None: row.update(decision=d, why=why), NOW, (True, "ok"), 0, [], None)
    check("8 the tick starts the visit beside a read-only run", row.get("decision") != "live", row)
    import detached_helper as DH
    import argparse
    env = DH.env_of(argparse.Namespace(env=["RM_CONTROL_MOD=FakeMod"], agent=None, read_only=True))
    check("8 --read-only declares it in the launch record", env.get("RM_READ_ONLY") == "1", env)


def _runs_52():
    """52 stage-6 launches of fixed records: 14 visit drivers, 11 stewards, 10 fixers, 12 ticket sessions, 5 died."""
    out, at = [], NOW - 86400 * 9

    def r(item, died=False, bundle=False, live=False):
        out.append({"unit": "u%d" % len(out), "item": item, "at": at + len(out) * 600, "start": "x", "live": live,
                    "died": died, "bundle": bundle, "stages": ["6"], "placed": "its launch record", "ok": True,
                    "outcome": "finished OK", "wall_s": 60, "wall": "1 min", "read_only": False, "stop": "y",
                    "tokens": 1000, "model": "opus", "last": "done"})
    for k in range(14):
        r("RIMMANDRAKE_DRIVE_FAKEMOD_IN_GAME_ACCEPTANCE_VISIT_%d" % k)
    for k in range(9):
        r("RIMMANDRAKE_ROUTE_FAKEMOD_VISIT_%d_BACK" % k)
    for k in range(2):
        r("RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_%d" % k)
    for k in range(10):
        r("RIMMANDRAKE_TRACE_FAKEMOD_FAULT_%d" % k)
    for k in range(12):
        r("OLD_TICKET_%d" % k, bundle=True)
    for k in range(4):
        r("RIMMANDRAKE_DRIVE_FAKEMOD_IN_GAME_ACCEPTANCE_VISIT_X%d" % k, died=True)
    r("RIMMANDRAKE_TRACE_FAKEMOD_MODEL_ERROR")      # a model error: counted by the page, still no result of the work
    out[-1].update(ok=False, outcome="ended in a model error")
    return out


def _page_mod(runs, vh):
    import maturation_now as MN
    m = {"label": "Fake Mod", "name": MOD, "column": "6", "runs": runs, "ivs": [], "iv_bad": [], "held": False,
         "jquestions": [], "visit_head": vh}
    m["boxes"] = MN.stage_boxes(m, runs, [], "6")
    return m


def t_the_page_names_the_unit():
    import maturation_now as MN
    vh = {"n": 14, "state": "owed", "since_t": NOW - 18 * 3600, "since": "4:48 PM PST Nov 27"}
    m = _page_mod(_runs_52(), vh)
    co = MN.conductor_needs([m], None, NOW)["conductor"]
    line = next((x for x in co if "in-game visit 14" in x), "")
    check("9 the visit is the headline", line.startswith("Fake Mod: Stage 6, in-game visit 14 owed since"), co)
    check("9 the launches are split by job", "52 helper launches" in line and all(
        w in line for w in ("14 visit drivers", "11 stewards", "10 fixers", "12 ticket sessions", "5 died")), line)
    short = MN.conductor_short(co, [m])
    check("9 no line says a stage has run N times", not any(re.search(r"has run \d+ times", x) for x in co + short),
          co + short)
    check("9 the short list keeps the split", any("helper launches" in x and "visit 14" in x for x in short), short)
    lines = [t for _k, t in MN.box_lines(m, "6", m["boxes"]["6"])]
    check("9 the stage box names the unit", any("52 helper launches" in x for x in lines)
          and not any("has run" in x for x in lines), lines)


def t_an_owed_visit_with_nothing_live_is_a_need():
    import maturation_now as MN
    vh = {"n": 14, "state": "owed", "since_t": NOW - 18 * 3600, "since": "4:48 PM PST Nov 27"}
    runs = _runs_52()[:2]       # under the cycle line: the need stands with no threshold
    co = MN.conductor_needs([_page_mod(runs, vh)], None, NOW)["conductor"]
    need = [x for x in co if "nothing that changes" in x]
    check("10 an owed visit with nothing live is a need, with its age", len(need) == 1 and "18 h" in need[0]
          and "owed since 4:48 PM PST Nov 27" in need[0], co)
    runs[-1]["live"] = True
    co = MN.conductor_needs([_page_mod(runs, vh)], None, NOW)["conductor"]
    check("10 a live run on the mod is no such need", not any("nothing that changes" in x for x in co), co)
    runs[-1]["read_only"] = True
    co = MN.conductor_needs([_page_mod(runs, vh)], None, NOW)["conductor"]
    check("10 a live read-only run does not hide the need", any("nothing that changes" in x for x in co), co)


def t_the_replay_reads_each_restart_at_its_time():
    root = fake_root()
    try:
        fix = It("FAKE_FIX_OF_VISIT_FAULT", state="done", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        old = It("OLD_TICKET_ONE_HARNESS")
        items = {fix.id: fix, old.id: old}
        by = {fix.id: [{"id": fix.id, "event": "close", "ts": "2026-11-28T19:30:00Z"}], old.id: []}
        t_r = NOW - 3600        # 18:37Z, before the fix closed
        b = {"id": "WB-mod-FakeMod-1", "system": "mod:%s" % MOD, "members": [old.id, fix.id], "at": NOW - 7200,
             "units": [{"unit": "u1", "at": NOW - 7200, "kind": "launch"}, {"unit": "u2", "at": t_r, "kind": "restart"}]}
        keep = VF.road_back
        VF.road_back = lambda m: set()
        try:
            r = VF.replay(MOD, settle_s=0, records=[], ledger_fn=lambda: (items, by), root=root, bundle=b)
        finally:
            VF.road_back = keep
        s = (r.get("steps") or [{}])[0]
        check("11 a member closed after the restart is open at the restart: the restart goes on",
              s.get("on") == [fix.id] and not s.get("hold") and r.get("cut") is None, r)
    finally:
        shutil.rmtree(root)


# ---- the five tickets of 2:08 PM PST 2026-11-28 (FlowWorks, visit 14 owed; their ledger fields as read then) ----------

OWED_READ = "RIMMANDRAKE_CHECK_FLOWWORKS_VISIT_STAGED_TAR_SHEET_IN_FIRE_SCENE"
STATION = "RIMMANDRAKE_ADD_COVER_FADE_STATION_TO_NEXT_FLOWWORKS_LOOK_HE_JUDGES_IT"
JETTY_ART = "RIMMANDRAKE_DRAW_SCRAPPER_JETTIES_HEAVY_BRIDGE_IN_HIS_PICKED_MANNER"
KEPT_ICON = "RIMMANDRAKE_REPLACE_ROPE_BRIDGE_MENU_ICON_HIS_KEEP_HOLDS_OLD_PLANKS"
WALK_MAP = "RIMMANDRAKE_RESTAGE_WALK_MAP_STEEL_BRIDGES_FIVE_STATIONS_STILL_FUTURISTIC"
CONFIRM5 = "RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE"     # the fixture's move into in_game names it (fake_root)
T208 = 1795903551.0     # 2:05:51 PM PST 2026-11-28, the tick that launched the holder


class Led(object):
    """A ledger item with the fields cannot_start reads."""

    def __init__(self, iid, kind="task", owner="BENCH", needs="offline", state="proposed", wait_until=None,
                 caused_by=None, title=""):
        self.id, self.kind, self.owner, self.needs, self.state = iid, kind, owner, needs, state
        self.wait_until, self.wait_reason, self.caused_by, self.title = wait_until, None, caused_by, title


def five(switched=True):
    """-> (items, switches) of the five tickets: their kinds, waits and needs as the ledger held them at 2:08 PM."""
    its = [Led(OWED_READ, kind="owed", state="doing", caused_by=CONFIRM5,
               title="When FakeMod in-game visit 2 ends: read that its run of sc_canal_fire staged a tar sheet"),
           Led(STATION, kind="owed", state="ready", wait_until="2026-12-01T08:00:00Z", caused_by="FAKE_WALK_FAULT_ONE_FILED",
               title="When FakeMod is next staged for him: add a station for the pit cover that fades"),
           Led(JETTY_ART, state="doing", wait_until="2026-11-28T08:00:00Z",
               title="FakeMod, default look Scrapper: the heavy bridge and both jetties still draw the OLD art"),
           Led(KEPT_ICON, needs="owner", caused_by="FAKE_WALK_FAULT_ONE_FILED",
               title="FakeMod 0.1.0: the rope bridge's menu icon still shows the old plank deck; the picture is KEPT"),
           Led(WALK_MAP, needs="bridge", caused_by="FAKE_WALK_FAULT_ONE_FILED",
               title="FakeMod walk save: stations 52, 53, 70, 78 and 84 still hold steel bridges")]
    sw = {i.id: "act ct_0003%d" % (16 + k) for k, i in enumerate(its)} if switched else {}
    return {i.id: i for i in its}, sw


def t_an_item_that_cannot_start_holds_no_visit():
    import maturation_autonomy as AUT
    import maturation_dispatch as MD
    items, sw = five()
    no = AUT.cannot_start_reader(T208, items=items, switches=sw)
    rb = {"caused_by": CONFIRM5, "at": T208 - 86400, "from": "blind_challenge"}
    open_items = lambda ids, **kw: [{"id": OWED_READ, "title": items[OWED_READ].title, "needs": "offline"}]  # noqa
    base = {"mod": "FlowWorks", "stage": "in_game", "decision": "launch", "why": "the visit (or its certificate rerun)"}
    s, row = {"road_back": dict(rb)}, dict(base)
    got = AUT._road_back(s, row, open_items, T208, moved=True, cannot_start=no)
    check("12 an owed item on the road back gets no fixer: the stage's own decision (the visit) stands",
          got is False and row.get("decision") == "launch" and not row.get("fix_item") and not row.get("aut"), row)
    check("12 the row names it and why", "an owed act of seat BENCH" in str((row.get("cannot_start_items") or {})
                                                                             .get(OWED_READ)), row)
    check("12 the road back stays open", "road_back" in s, s)
    # a dated wait ahead and a pipe-off switch are the same: no fixer, no hold
    for label, it, sws in (("a dated wait ahead", Led("FAKE_FIX_WAITS", wait_until="2026-11-29T08:00:00Z"), {}),
                           ("a pipe-off switch", Led("FAKE_FIX_SWITCHED"), {"FAKE_FIX_SWITCHED": "act ct_1"})):
        s2, row2 = {"road_back": dict(rb)}, dict(base)
        r2 = AUT._road_back(s2, row2, lambda ids, it=it, **kw: [{"id": it.id, "title": "", "needs": "offline"}],
                            T208, moved=True, cannot_start=AUT.cannot_start_reader(T208, {it.id: it}, sws))
        check("12 %s: no fixer, the visit stands" % label, r2 is False and row2.get("decision") == "launch", row2)
    # planted fault: an item that can start still gets its fixer (the rule never blinds the road back)
    s3, row3 = {"road_back": dict(rb)}, dict(base)
    AUT._road_back(s3, row3, lambda ids, **kw: [{"id": "FAKE_FIX_PLAIN", "title": "", "needs": "offline"}], T208,
                   moved=True, cannot_start=AUT.cannot_start_reader(T208, {"FAKE_FIX_PLAIN": Led("FAKE_FIX_PLAIN")}, {}))
    check("12 an item that can start still gets its one fixer", row3.get("aut") == "fixer"
          and row3.get("fix_item") == "FAKE_FIX_PLAIN", row3)
    # the pilot holder: the 2:05 PM launch shape (a per-item fixer row on the owed reading, holder goes first)
    st = {"mods": {"FlowWorks": {"road_back": dict(rb)}}}
    rows = [dict(base, decision="fixer", aut="fixer", fix_item=OWED_READ)]
    fx = {"open_items": open_items, "account": lambda: (True, "ok"), "pilot": lambda root, mod: True,
          "cannot_start": no}
    rs, la = MD.pilot_holders("/nonexistent", {"max_live": 4, "cap_tokens": 1}, st,
                              {"FlowWorks": {"stage": "in_game", "live_units": []}}, rows, [], T208, fx)
    check("12 the pilot holder runs on no item that cannot start", not rs[0].get("holder_items")
          and "FlowWorks" not in la, rs[0])


def main():
    for t in [t_an_off_path_ticket_waits_while_a_visit_is_owed, t_off_path_rides_along_while_an_on_path_fix_is_open,
              t_off_path_work_returns_after_his_walk, t_a_bundle_restart_waits_for_the_visit,
              t_a_waiting_ticket_says_why, t_a_ticket_it_cannot_class_waits_and_holds_no_visit,
              t_a_writer_on_the_mod_holds_the_visit, t_a_read_only_run_holds_no_visit, t_the_page_names_the_unit,
              t_an_owed_visit_with_nothing_live_is_a_need, t_the_replay_reads_each_restart_at_its_time,
              t_an_item_that_cannot_start_holds_no_visit]:
        print("-- %s" % t.__name__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            FAILS.append("%s raised %s: %s" % (t.__name__, type(e).__name__, e))
            print("FAIL %s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("selftest_visit_first: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
