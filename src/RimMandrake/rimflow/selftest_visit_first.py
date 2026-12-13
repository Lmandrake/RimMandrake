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
        # Each independent route opens the gate; removing one route must be observable.
        def route(ticket, why, events=(), rb=(), text="", state=None):
            its = {old.id: old, ticket.id: ticket}
            evs = {old.id: [], ticket.id: list(events)}
            got = VF.gate([old.id, ticket.id], state or st, its, evs, prose({ticket.id: text}), rb)
            check("2 on-path route: " + why, got["on"] == [ticket.id] and not got["hold"]
                  and not got["held"] and why in got["sides"][ticket.id]["why"], got)

        plain = It("FAKE_CLASSIFY_ONE_TICKET")
        route(plain, "Conductor", [{"event": "note", "text": "ON PATH: acceptance repair"}])
        route(plain, "road back", rb={plain.id})
        route(It("FAKE_FAST_ADD_HIS_IDEA"), "fast add")
        for field in ("ownerSaid", "byCard"):
            route(plain, "after his last walk", [{"event": "note", field: "fixture order",
                                                  "ts": "2026-11-26T12:00:00-08:00"}])
            for ts in ("2026-11-24T12:00:00-08:00", "2026-11-25T20:16:31-08:00", "bad-date"):
                sd = VF.side(plain.id, st, {plain.id: plain},
                             {plain.id: [{"event": "note", field: "old order", "ts": ts}]}, prose())
                check("2 old or undated %s opens no path (%s)" % (field, ts), sd["side"] == "off", sd)
        route(It(plain.id, title="repair sc_red before acceptance"), "sc_red")
        route(plain, "sc_red", text="Acceptance needs sc_red repaired.")
        for title in ("repair sc_green", "repair sc_red_suffix"):
            it = It(plain.id, title=title)
            sd = VF.side(it.id, st, {it.id: it}, {it.id: []}, prose())
            check("2 a green check or a different test ID opens no path", sd["side"] == "off", sd)

        vdir = os.path.join(root, "design", "concepts", MOD, "version")
        with open(os.path.join(vdir, "walk_brief", "walk_2_result.md"), "a") as f:
            f.write("\nFAKE_NEXT_VERSION_IDEA_WAITS\n")
        next_ticket = It("FAKE_NEXT_VERSION_IDEA_WAITS", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        both = VF.mod_state(root, MOD)
        got = VF.gate([next_ticket.id], both, {next_ticket.id: next_ticket}, {next_ticket.id: []}, prose())
        check("2 next-version work named by a walk and caused by a visit stays off the path",
              next_ticket.id in both["walk_named"] and next_ticket.id in both["next_named"]
              and got["off"] == [next_ticket.id] and got["hold"], got)
        route(next_ticket, "Conductor", [{"event": "note", "text": "ON PATH: explicit override"}], state=both)
        # With no completed walk, owner authority is compared with the version lock.
        rec_path = os.path.join(vdir, "stage_record.json")
        with open(rec_path) as f:
            rec = json.load(f)
        rec["moves"] = [m for m in rec["moves"] if m.get("from") != "his_walk"]
        with open(rec_path, "w") as f:
            json.dump(rec, f)
        never_walked = VF.mod_state(root, MOD)
        for field in ("ownerSaid", "byCard"):
            route(plain, "after his last walk", [{"event": "file", field: "new order", "ts": "2026-11-14"}],
                  state=never_walked)
            sd = VF.side(plain.id, never_walked, {plain.id: plain},
                         {plain.id: [{"event": "file", field: "old order", "ts": "2026-11-12"}]}, prose())
            check("2 owner words or card before the lock opens no path", sd["side"] == "off", sd)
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
    check("5 boundary contract: a historical walk_wait row uses the ticket's current stage",
          MNM.group_of({"decision": "walk_wait", "why": why}, {"stage": "waiting", "why": "x"}) == "waiting",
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
        # a live run on the unreadable ticket: its home cannot be read, no fast add, its clone touches no file of the mod
        run = [_rec("u-unread", "OLD_TICKET_PROSE_GONE")]
        vw = MD.visit_writers(MOD, [], run, lambda i: None, set(), probe=lambda u, m: _Probe(True, False))
        check("6 a ticket is no run: the visit reading counts nothing for it", vw["writers"] == [], vw)
        vw = MD.visit_writers(MOD, [], run, lambda i: MOD, set(), probe=lambda u, m: _Probe(True, False))
        check("6 control: the same run with the mod as its home is a writer", vw["writers"] == ["u-unread"], vw)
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
    check("8 the tick starts the visit beside a read-only run",
          row.get("decision") in ("launch", "bridge_held", "driver_busy")
          and row.get("read_only_beside") == ["u-census"], row)
    import detached_helper as DH
    import argparse
    env = DH.env_of(argparse.Namespace(env=["RM_CONTROL_MOD=FakeMod"], agent=None, read_only=True))
    check("8 --read-only declares it in the launch record", env.get("RM_READ_ONLY") == "1", env)


def _stale_cert():
    """A certificate that refuses only stale stamps: cert_rerun_decide starts its one zero-token rerun on it."""
    return {"ok": False, "rows": [{"status": "REFUSED", "clause": "ran_on_this_build", "test": "T_KERNEL", "bar": "B1",
                                   "would_pass": "build 464e69c624", "observed": "last run on dabe3e0b12^",
                                   "smallest_fix": "maturation.py certificate %s --run" % MOD}]}


def t_a_run_that_changes_or_names_the_mods_files_holds_its_rerun_and_visit():
    """RIMMANDRAKE_HOLD_CERTIFICATE_WHILE_READER_CHANGES_MOD_FILES: on 2026-11-28 the certificate rerun
    rm-cert-rerun-flowworks-1795907916 ran 3:18 to 5:12 PM PST while the fresh-reader bundle
    WB-pipeline-read-other-20261128-214105 (home pipeline:read-other, launched by the lane) landed FlowWorks commits
    464e69c624 and dabe3e0b12; 6 tests were stale again at once. The fixture is that bundle's run record."""
    import maturation_dispatch as MD
    import fresh_reader as FR
    unit = "rm-detached-bench-rimmandrake-read-fix-2bf9c06be9-with-fre-1795901000"
    lead = "RIMMANDRAKE_READ_FIX_2BF9C06BE9_WITH_FRESH_EYES"
    bid = "WB-pipeline-read-other-20261128-214105"
    reader = _rec(unit, lead, {"RM_WORK_BUNDLE": bid}, next_act_owner=None, at=NOW - 5400)
    kernel = "src/RimMandrake/%s/Source/RM_FlowKernel.cs" % MOD
    titles = {lead: FR.title("2bf9c06be9", [kernel, "src/RimMandrake/%s/northstar/extensions.py" % MOD], "a run"),
              "RIMMANDRAKE_READ_FIX_7B87855FE7_WITH_FRESH_EYES": FR.title("7b87855fe7", [
                  "src/RimMandrake/Utils/x.py"], "a run")}

    def named(rec, members=(lead,)):
        return [p for i in members for p in MD.title_paths(titles.get(i))]
    # changed: the bundle's clone holds the mod's files, its title names none
    vw = MD.visit_writers(MOD, [], [reader], lambda i: None, set(), probe=lambda u, m: _Probe(True, True))
    check("20 a lane bundle whose clone changes the mod's files is a writer", vw["writers"] == [unit], vw)
    # names: before its first edit (the probe reads False), its reader ticket names the mod's files
    vw = MD.visit_writers(MOD, [], [reader], lambda i: None, set(), probe=lambda u, m: _Probe(True, False),
                          named=named)
    check("20 a lane bundle whose item names the mod's files is a writer before its first edit",
          vw["writers"] == [unit] and kernel in vw["why"].get(unit, ""), vw)
    # a member of the bundle, not its lead, names the files
    vw = MD.visit_writers(MOD, [], [reader], lambda i: None, set(), probe=lambda u, m: _Probe(True, False),
                          named=lambda r: named(r, ("RIMMANDRAKE_READ_FIX_7B87855FE7_WITH_FRESH_EYES", lead)))
    check("20 a bundle member that names the mod's files makes the bundle a writer", vw["writers"] == [unit], vw)
    # neither: a lane run on pipeline code holds no mod (a-lane-run-on-a-mod-takes-no-mod-slot stays)
    vw = MD.visit_writers(MOD, [], [reader], lambda i: None, set(), probe=lambda u, m: _Probe(True, False),
                          named=lambda r: named(r, ("RIMMANDRAKE_READ_FIX_7B87855FE7_WITH_FRESH_EYES",)))
    check("20 a lane bundle that neither changes nor names the mod's files is no writer", vw["writers"] == [], vw)
    # the 2026-11-28 tick: FlowWorks at in-game visit 14, its certificate stale only, the reader bundle live
    cfg = {"ingame_enabled": True, "ingame_cap_tokens": 1000, "game_instances": ["a", "b"]}

    def tick(writers):
        row, s = {"mod": MOD}, {}
        f = {"mod": MOD, "visit": 14, "version": "0.1.0", "exit": {"state": "absent"}, "owed": "run",
             "live_units": [], "visit_writers": writers, "visit_writer_why": {}, "last_end": None, "killed": {},
             "certificate": _stale_cert()}

        def put(d, why, need=None):
            row.update(decision=d, why=why)
        got = MD.decide_ingame(cfg, s, f, row, put, NOW, (True, "ok"), 0, [], None)
        return got, row
    got, row = tick([])
    check("20 control: with nothing live the tick starts the zero-token certificate rerun",
          got and row.get("cert_rerun_key"), row)
    vw = MD.visit_writers(MOD, [], [reader], lambda i: None, set(), probe=lambda u, m: _Probe(True, True))
    got, row = tick(vw["writers"])
    check("20 with the reader bundle live the tick's decision is wait, naming the run, not a certificate rerun",
          not got and row.get("decision") == "live" and unit in str(row.get("waits_on")) and not row.get("cert_rerun_key"),
          row)
    # the same hold at the blind challenge's and the offline build's certificate gates (cert_rerun_decide)
    for stage in ("blind_challenge", "offline_build"):
        row, s = {"mod": MOD}, {}
        f = {"mod": MOD, "stage": stage, "certificate": _stale_cert(), "live_units": [], "visit_writers": [unit],
             "visit_writer_why": {unit: "its clone changes %s's files" % MOD}}
        got = MD.cert_rerun_decide(cfg, s, f, row, lambda d, why, need=None: row.update(decision=d, why=why), NOW)
        check("20 at %s a writer holds the certificate rerun and is named as the wait" % stage,
              got == "decided" and row.get("decision") == "live" and unit in str(row.get("waits_on"))
              and not row.get("cert_rerun_key"), row)
    # gather's reading covers a mod whose certificate is stale at any stage, not only in-game acceptance
    root = fake_root(stage="offline_build")
    try:
        out = {MOD: {"mod": MOD, "stage": "offline_build", "owed": "certificate", "live_units": [],
                     "certificate": _stale_cert()}}

        class _It(object):
            def __init__(self, t):
                self.title = t
        led = lambda: ({i: _It(t) for i, t in titles.items()}, {})    # noqa: E731
        from unittest import mock
        import work_bundle as WB
        with mock.patch.dict(os.environ, {"RM_WORK_BUNDLE_DIR": os.path.join(root, "wb")}):
            # the bundle's lead names only Utils; its second member names the mod's kernel (the real store's record)
            WB.store_write({"id": bid, "members": ["RIMMANDRAKE_READ_FIX_7B87855FE7_WITH_FRESH_EYES", lead]})
            MD.add_visit_writers(root, out, records=[dict(reader, item="RIMMANDRAKE_READ_FIX_7B87855FE7_WITH_FRESH_EYES")],
                                 ledger=led)
        check("20 gather reads the writers of a mod whose certificate is stale at the offline build, by its bundle's "
              "members", out[MOD].get("visit_writers") == [unit], out[MOD])
        out2 = {MOD: dict(out[MOD], certificate={"ok": True, "rows": []}, visit_writers=None)}
        MD.add_visit_writers(root, out2, records=[reader], ledger=led)
        check("20 a mod at the offline build with no stale certificate is not read (no probe cost)",
              out2[MOD].get("visit_writers") is None, out2[MOD])
    finally:
        shutil.rmtree(root)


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
        t_r, t_after, t_later = NOW - 3600, NOW + 600, NOW + 7200
        b = {"id": "WB-mod-FakeMod-1", "system": "mod:%s" % MOD, "members": [old.id, fix.id], "at": NOW - 7200,
             "units": [{"unit": "u1", "at": NOW - 7200, "kind": "launch"},
                       {"unit": "u2", "at": t_r, "kind": "restart"},
                       {"unit": "u3", "at": t_after, "kind": "restart"},
                       {"unit": "u4", "at": t_later, "kind": "restart"}]}
        for event in ({"event": "note", "text": "ON PATH: a later acceptance repair"},
                      {"event": "note", "ownerSaid": "a later owner order"}):
            by = {fix.id: [{"id": fix.id, "event": "close", "ts": "2026-11-28T19:30:00Z"}],
                  old.id: [dict(event, id=old.id, ts="2026-11-28T20:30:00Z")]}
            keep = VF.road_back
            VF.road_back = lambda m: set()
            try:
                r = VF.replay(MOD, settle_s=0, records=[], ledger_fn=lambda: (items, by), root=root, bundle=b)
            finally:
                VF.road_back = keep
            steps = r.get("steps") or []
            first, second, third = (steps + [{}, {}, {}])[:3]
            check("11 a member closed after the restart is open there; future authority is excluded",
                  first.get("on") == [fix.id] and first.get("open") == 2 and not first.get("hold"), r)
            check("11 a member closed before the second restart is excluded; the bundle cuts there",
                  second.get("open") == 1 and second.get("on") == [] and second.get("hold") is True
                  and r.get("cut") == {"at": t_after, "unit": "u3", "open": [old.id]}, r)
            check("11 authority written later counts at a later restart",
                  third.get("on") == [old.id] and third.get("open") == 1 and not third.get("hold"), r)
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
           Led(JETTY_ART, state="doing", wait_until="2026-11-28T08:00:00Z", caused_by="FAKE_WALK_FAULT_ONE_FILED",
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


def _sides(st, items, ids=None, by=None):
    by = by if by is not None else {i: [] for i in items}
    return VF.gate(list(ids or items), st, items, by, prose())


def t_an_owed_item_is_no_path_ticket():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        items, _sw = five(switched=False)
        old = Led("OLD_TICKET_ONE_HARNESS")
        items[old.id] = old
        g = _sides(st, items, [OWED_READ, old.id])
        sd = g["sides"][OWED_READ]
        check("13 an owed item waits: it is not on the path", sd["side"] == "wait" and OWED_READ not in g["on"], sd)
        check("13 its reason says whose act it is", sd["why"].startswith("an owed act of seat BENCH: no run starts on it"),
              sd["why"])
        check("13 it opens no path: the off-path ticket is held, and so is the owed item",
              g["hold"] and old.id in g["held"] and OWED_READ in g["held"], g)
    finally:
        shutil.rmtree(root)


def t_a_ticket_that_reads_the_visit_waits_for_its_end():
    for exit_written in (False, True):
        root = fake_root(exit_written=exit_written)
        try:
            st = VF.mod_state(root, MOD)
            rd = Led("FAKE_READ_VISIT_RESULT", caused_by=CONFIRM5,
                     title="When FakeMod in-game visit 2 ends: read that its run of sc_red staged the sheet")
            g = _sides(st, {rd.id: rd})
            sd = g["sides"][rd.id]
            if not exit_written:
                check("14 a ticket that reads the owed visit's result waits for that visit's end",
                      sd["side"] == "wait" and "reads the result of in-game visit 2" in sd["why"], sd)
            else:
                check("14 after the visit ended it is classed as any other ticket", sd["side"] != "wait", sd)
        finally:
            shutil.rmtree(root)


def t_a_walk_ticket_goes_after_the_visit_starts():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        items, _sw = five(switched=False)
        art = items[JETTY_ART]
        art.caused_by = "FAKE_WALK_FAULT_ONE_FILED"
        g = _sides(st, {art.id: art})
        sd = g["sides"][art.id]
        check("15 a walk ticket waits while the visit is owed and not started",
              sd["side"] == "wait" and "from his walk: before his walk, after the visit starts" in sd["why"], sd)
        drv = Led("RIMMANDRAKE_DRIVE_FAKEMOD_IN_GAME_ACCEPTANCE_VISIT_TWO")
        its = {art.id: art, drv.id: drv}
        by = {art.id: [], drv.id: [{"event": "file", "id": drv.id, "ts": "2026-11-28T23:00:00Z"}]}
        sd = VF.gate([art.id], st, its, by, prose())["sides"][art.id]
        check("15 once the visit's driver started, the walk ticket is on the path (before his walk)",
              sd["side"] == "on" and "from his walk" in sd["why"] and "the visit has started" in sd["why"], sd)
        by = {art.id: [], drv.id: [{"event": "file", "id": drv.id, "ts": "2026-11-20T19:00:00Z"}]}  # an earlier visit's
        sd = VF.gate([art.id], st, its, by, prose())["sides"][art.id]
        check("15 a driver filed before the visit opened does not start it", sd["side"] == "wait", sd)
        # visit_started cache must not collide on freed dict addresses (replay loop) or ignore a different items dict
        by_full = {art.id: [], drv.id: [{"event": "file", "id": drv.id, "ts": "2026-11-28T23:00:00Z"}]}
        t_early, t_late = VF._epoch("2026-11-28T22:00:00Z"), VF._epoch("2026-11-28T23:30:00Z")
        seen_late = None
        for t_step, call_vs in ((t_early, True), (t_early, False), (t_late, True)):
            then = {i: [e for e in by_full.get(i, []) if VF._before(e, t_step)] for i in by_full}
            if call_vs:
                seen_late = VF.visit_started(st, its, then)
        check("15 visit_started does not reuse a stale cached False when a freed dict address is recycled",
              seen_late is True, seen_late)
        r_without = VF.visit_started(st, {art.id: art}, by_full)
        r_with = VF.visit_started(st, its, by_full)
        check("15 visit_started keys on items as well as events_by_id",
              r_without is False and r_with is True, "without=%r with=%r" % (r_without, r_with))
        names = Led("FAKE_WALK_FIX_NAMES_A_CHECK", caused_by="FAKE_WALK_FAULT_ONE_FILED",
                    title="his walk: the cover slides; also run sc_green live")
        sd = _sides(st, {names.id: names})["sides"][names.id]
        check("15 a walk ticket that names a check of the visit goes before it", sd["side"] == "on"
              and "sc_green" in sd["why"], sd)
        visit = Led("FAKE_FIX_OF_VISIT_FAULT", caused_by=CONFIRM5)
        sd = _sides(st, {visit.id: visit})["sides"][visit.id]
        check("15 a ticket a visit or steward filed is still on the path", sd["side"] == "on", sd)
    finally:
        shutil.rmtree(root)
    root = fake_root(stage="pre_human")
    try:
        st = VF.mod_state(root, MOD)
        art = Led(JETTY_ART, caused_by="FAKE_WALK_FAULT_ONE_FILED")
        sd = _sides(st, {art.id: art})["sides"][art.id]
        check("15 after the visit (pre_human) the walk ticket is on the path", sd["side"] == "on", sd)
    finally:
        shutil.rmtree(root)


def t_the_records_of_2_08_pm_pick_the_visit():
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        items, sw = five()
        st["switches"] = sw
        g = _sides(st, items)
        check("16 none of the five is on the path", g["on"] == [], g["sides"])
        want = {OWED_READ: "an owed act of seat BENCH", STATION: "an owed act of seat BENCH",
                KEPT_ICON: "switched off by pipe", WALK_MAP: "switched off by pipe", JETTY_ART: "switched off by pipe"}
        check("16 each has a side and a reason a person can read",
              all(g["sides"][i]["side"] == "wait" and g["sides"][i]["why"].startswith(w) for i, w in want.items()),
              {i: (g["sides"][i]["side"], g["sides"][i]["why"]) for i in items})
        g = _sides(dict(st, switches={}), items)
        check("16 without the switches: the icon is routed to him, the art and the walk map wait for the visit start",
              g["sides"][KEPT_ICON]["why"].startswith("routed to him") and all(
                  "from his walk: before his walk, after the visit starts" in g["sides"][i]["why"]
                  for i in (JETTY_ART, WALK_MAP)) and g["on"] == [],
              {i: g["sides"][i]["why"] for i in items})
        # the bundle of 2:05 PM: none of its members on the path, so no restart; the tick's decision is the visit
        import maturation_dispatch as MD
        row = {"mod": MOD}
        f = {"mod": MOD, "visit": 2, "version": "0.1.0", "exit": {"state": "absent"}, "owed": "run", "live_units": [],
             "last_end": None, "killed": {}}
        MD.decide_ingame({"ingame_enabled": True, "ingame_cap_tokens": 1000, "game_instances": ["a", "b"]}, {}, f,
                         row, lambda d, why, need=None: row.update(decision=d, why=why), NOW, (True, "ok"), 0, [], None)
        check("16 the tick's decision is the visit", row.get("decision") in ("launch", "bridge_held", "driver_busy"),
              row)
    finally:
        shutil.rmtree(root)


def t_the_replay_names_a_holder_start_the_rule_would_not_make():
    root = fake_root()
    try:
        items, _sw = five(switched=False)
        by = {i: [] for i in items}
        b = {"id": "WB-mod-FakeMod-2", "system": "mod:%s" % MOD, "members": list(items), "at": T208,
             "launched_by": "maturation_dispatch holder", "lead": OWED_READ,
             "units": [{"unit": "u-holder", "at": T208, "kind": "launch"}]}
        def run():
            keep = VF.road_back
            VF.road_back = lambda m: set()
            try:
                return VF.replay(MOD, settle_s=0, records=[], ledger_fn=lambda: (items, by), root=root, bundle=b)
            finally:
                VF.road_back = keep
        r = run()
        s0 = (r.get("steps") or [{}])[0]
        check("17 the replay names the holder launch on the owed reading as a start the rule would not make",
              s0.get("kind") == "launch" and s0.get("lead") == OWED_READ and s0.get("hold") is True
              and (r.get("cut") or {}).get("unit") == "u-holder", r)
        items[JETTY_ART].caused_by = CONFIRM5       # planted: one member a visit filed, so on the path
        r = run()
        s0 = (r.get("steps") or [{}])[0]
        check("17 with an on-path member open the holder launch stands", s0.get("hold") is False and not r.get("cut"), r)
    finally:
        shutil.rmtree(root)


def t_a_walk_ticket_is_worked_before_his_walk():
    import maturation_autonomy as AUT

    def route(s, reader):
        row = {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}
        AUT._route("/nonexistent", {"launch_tries": 3}, s, {"arrived": {}}, row, "0.1.0", lambda m: None,
                   lambda m: True, lambda ids, **kw: [], fx_walk_owed=lambda root, mod: {"owed": set(), "why": None},
                   fx_walk_game=lambda: None, fx_walk_prep=reader)
        return row
    root = fake_root(stage="pre_human")
    try:
        st = VF.mod_state(root, MOD)
        items, _sw = five(switched=False)
        art, wmap = items[JETTY_ART], items[WALK_MAP]
        by = {i: [] for i in items}

        def reader(mod):
            g = VF.gate(list(items), st, items, by, prose())
            return [i for i in g["on"] if g["sides"][i]["why"].startswith(VF.WALK_SIDE)]
        check("18 after the visit, the walk tickets that can start are the walk-prep work",
              sorted(reader(MOD)) == sorted([art.id, wmap.id]), reader(MOD))
        s = {}
        row = route(s, reader)
        check("18 at Stage 7 a walk ticket gets one fixer run before the walk brief", row.get("aut") == "fixer"
              and row.get("fix_for") == "walk" and row.get("fix_item") in (art.id, wmap.id), row)
        s = {"fixers": {art.id: {"item": art.id, "unit": "u1"}, wmap.id: {"item": wmap.id, "unit": "u2"}}}
        row = route(s, reader)
        check("18 once each has had its one run, the walk brief runs", row.get("aut") != "fixer"
              and row.get("walk_prep_spent") == reader(MOD), row)
        row = route({}, lambda m: (_ for _ in ()).throw(OSError("ledger gone")))
        check("18 a reading that could not be made is said, and the walk brief runs as before",
              row.get("aut") != "fixer" and "ledger gone" in str(row.get("walk_prep_unread")), row)
        from unittest import mock     # the real walk_prep_tickets, the reader that the tick passes by default

        fix = Led("FAKE_ROAD_BACK_FIX_ON_PATH")    # on the path by the road back, not a walk ticket
        its6, by6 = dict(items, **{fix.id: fix}), dict(by, **{fix.id: []})

        def real(switches):
            with mock.patch.object(VF, "REPO", root), mock.patch.object(VF, "ledger", lambda: (its6, by6)), \
                    mock.patch.object(VF, "item_switches", lambda: switches), \
                    mock.patch.object(VF, "mod_tickets", lambda mod, its: sorted(its)), \
                    mock.patch.object(VF, "prose_reader", prose), \
                    mock.patch.object(VF, "road_back", lambda m: {fix.id}):
                return sorted(AUT.walk_prep_tickets(MOD))
        check("18 walk_prep_tickets gives the walk tickets that can start, and no other ticket of the mod",
              real({}) == sorted([art.id, wmap.id]), real({}))
        check("18 walk_prep_tickets leaves out a walk ticket under `pipe off item:`",
              real({art.id: "act ct_000316"}) == [wmap.id], real({art.id: "act ct_000316"}))
        # the tick's own root reaches the reader: no module global (VF.REPO) is patched here, and the mod's files are
        # read under the root given (polish 2026-11-28: walk_prep_tickets read VF.REPO, not the tick's root)
        with mock.patch.object(VF, "ledger", lambda: (its6, by6)), mock.patch.object(VF, "item_switches", lambda: {}), \
                mock.patch.object(VF, "mod_tickets", lambda mod, its: sorted(its)), \
                mock.patch.object(VF, "prose_reader", prose), mock.patch.object(VF, "road_back", lambda m: {fix.id}):
            try:
                by_root = sorted(AUT.walk_prep_tickets(MOD, root))
            except Exception as e:      # noqa: BLE001
                by_root = "%s: %s" % (type(e).__name__, e)
        check("18 walk_prep_tickets reads the mod's files under the root it is given, not VF.REPO",
              by_root == sorted([art.id, wmap.id]), by_root)
        got_root = []
        with mock.patch.object(AUT, "walk_prep_tickets", lambda mod, r=None: got_root.append(r) or []):
            AUT._route("/the/tick/root", {"launch_tries": 3}, {}, {"arrived": {}},
                       {"mod": MOD, "stage": "pre_human", "decision": "not_offline"}, "0.1.0", lambda m: None,
                       lambda m: True, lambda ids, **kw: [], fx_walk_owed=lambda root, mod: {"owed": set(), "why": None},
                       fx_walk_game=lambda: None)
        check("18 the tick passes its own root to the default walk-prep reader", got_root == ["/the/tick/root"], got_root)
    finally:
        shutil.rmtree(root)



def t_waits_shares_global_reads_within_one_tick():
    """Two mods need the same global snapshot; a new Waits reads a new snapshot."""
    from unittest.mock import patch
    root = fake_root()
    other = "OtherMod"
    try:
        shutil.copytree(os.path.join(root, "design", "concepts", MOD),
                        os.path.join(root, "design", "concepts", other))
        other_add = "OTHER_FAST_ADD_HIS_IDEA"
        fast_path = os.path.join(root, "infrastructure", "state", "fast_adds", "other.json")
        with open(fast_path, "w") as f:
            json.dump({"id": other_add, "mod": other}, f)
        items, by = ledger(It("FAKE_FAST_ADD_HIS_IDEA"), It(other_add), It("OLD_TICKET_ONE_HARNESS"))
        switches = {"OLD_TICKET_ONE_HARNESS": "act fixture"}
        # Reference outputs on the same files before reducing the number of reads.
        expected = {}
        for mod, iid in ((MOD, "FAKE_FAST_ADD_HIS_IDEA"), (other, other_add), (MOD, "OLD_TICKET_ONE_HARNESS")):
            st = VF.mod_state(root, mod)
            st["switches"] = switches
            expected[mod, iid] = VF.side(iid, st, items, by, prose())
        real_json, reads = VF._json, []

        def counted(path):
            if os.path.dirname(path).endswith("/fast_adds"):
                reads.append(path)
            return real_json(path)

        with patch.object(VF, "_json", counted), patch.object(VF, "item_switches", return_value=switches) as sw:
            w = VF.Waits(items, root=root, ledger_fn=lambda: (items, by), prose_of=prose(), road_back_fn=lambda m: set())
            got = {(mod, iid): w.of(mod, iid) for mod, iid in expected}
            check("shared reads preserve fast-add and switched-ticket classifications",
                  all((got[key] is None) == (sd["side"] == "on") for key, sd in expected.items())
                  and "switched off by pipe" in got[MOD, "OLD_TICKET_ONE_HARNESS"], got)
            check("one tick reads switches once across two window mods", sw.call_count == 1, sw.call_count)
            check("one tick parses each global fast-add file once across two window mods",
                  len(reads) == 2 and len(set(reads)) == 2, reads)
            with open(fast_path, "w") as f:
                json.dump({"id": "OTHER_NEW_FAST_ADD", "mod": other}, f)
            switches.clear()
            fresh = VF.Waits(items, root=root, ledger_fn=lambda: (items, by), prose_of=prose(), road_back_fn=lambda m: set())
            check("the next tick rereads changed global stores",
                  fresh.of(other, other_add) is not None and sw.call_count == 2
                  and len(reads) == 4 and not fresh._st[other]["switches"], str((sw.call_count, reads)))
        with patch.object(VF, "item_switches", side_effect=VF.Unreadable("fixture control store unread")) as sw:
            w = VF.Waits(items, root=root, ledger_fn=lambda: (items, by), prose_of=prose(), road_back_fn=lambda m: set())
            for mod in (MOD, other):
                w.of(mod, "OLD_TICKET_ONE_HARNESS")
            check("one unread switch-store read keeps the cause on both mods",
                  sw.call_count == 1 and all("fixture control store unread" in w._st[m]["switches_unread"]
                                             for m in (MOD, other)), sw.call_count)
        # A corrupt shared file makes both readings unread; the next tick can read a repaired file.
        with open(fast_path, "w") as f:
            f.write("{")
        w = VF.Waits(items, root=root, ledger_fn=lambda: (items, by), prose_of=prose(), road_back_fn=lambda m: set())
        check("a corrupt fast-add record holds both mods with the cause",
              all("other.json" in (w.of(mod, "OLD_TICKET_ONE_HARNESS") or "") for mod in (MOD, other)))
    finally:
        shutil.rmtree(root)



SIDE_PLANTS = (
    ("on-path note", 'if e.get("event") == "note" and str(e.get("text") or "").startswith(ON_PATH_MARK):', 'if False:'),
    ("next-version exclusion", 'if iid in st.get("next_named", ()):', 'if False:'),
    ("road back", 'if iid in set(road_back or ()):', 'if False:'),
    ("fast add", 'if iid in st["fast_adds"]:', 'if False:'),
    ("owner words and card", 'if e.get("ownerSaid") or e.get("byCard"):', 'if False:'),
    ("red decider", 'for t, why in sorted(st["red"].items()):', 'for t, why in []:'),
)


def _check_plants(plants, test):
    """Load source copies without bytecode; a meaningful assertion FAIL catches each branch deletion."""
    import contextlib
    import io
    import types
    global VF
    original = VF
    with open(original.__file__, encoding="utf-8") as f:
        source = f.read()
    with tempfile.TemporaryDirectory(prefix="vf_plants_") as root:
        for label, before, after in (("unmodified control", None, None),) + plants:
            changed = source
            if before is not None:
                assert source.count(before) == 1, "plant no longer applies: " + label
                changed = source.replace(before, after)
                assert changed != source
            path = os.path.join(root, label.replace(" ", "_") + ".py")
            with open(path, "w", encoding="utf-8") as f:
                f.write(changed)
            module = types.ModuleType("visit_first_plant")
            module.__file__ = path
            exec(compile(changed, path, "exec"), module.__dict__)
            assert module.__file__ == path
            start, output, error = len(FAILS), io.StringIO(), None
            try:
                VF = module
                with contextlib.redirect_stdout(output):
                    test()
            except Exception as e:  # noqa: BLE001 - a crash is an instrument failure, never a caught plant
                error = "%s: %s" % (type(e).__name__, e)
            finally:
                VF = original
            failed = FAILS[start:]
            del FAILS[start:]
            ok = not error and (bool(failed) if before else not failed)
            check("classification plant %s" % label, ok, error or "survived" if before else output.getvalue())
            if before and failed:
                print("CAUGHT %s: %s" % (label, "; ".join(failed)))


def t_side_classification_rules_detect_planted_faults():
    _check_plants(SIDE_PLANTS, t_off_path_rides_along_while_an_on_path_fix_is_open)



REPLAY_PLANTS = (
    ("future ledger events",
     'then = {i: [e for e, ts in evs if ts is not None and ts <= t] for i, evs in timed.items()}', 'then = by'),
    ("closed members", 'opened = [m for m in bundle["members"] if done[m] is None or done[m] > t]',
     'opened = list(bundle["members"])'),
)


def t_replay_time_filters_detect_planted_faults():
    _check_plants(REPLAY_PLANTS, t_the_replay_reads_each_restart_at_its_time)


def t_replay_avoids_repeated_scans():
    """Replay skips all_bundles when bundle_id is given, caches prose reads, and pre-parses only relevant events."""
    from unittest import mock
    import work_bundle as WB
    root = fake_root()
    try:
        fix = It("FAKE_FIX_OF_VISIT_FAULT", state="done", caused_by="RIMMANDRAKE_CONFIRM_FAKEMOD_CYCLE_FIVE")
        prose_plain = It("OLD_TICKET_PROSE_CACHED")
        prose_missing = It("OLD_TICKET_PROSE_MISSING")
        walk_t = It("FAKE_WALK_UNCHECKED_ITEM", caused_by="FAKE_WALK_FAULT_ONE_FILED")
        old = It("OLD_TICKET_ONE_HARNESS")
        drv = It("RIMMANDRAKE_DRIVE_FAKEMOD_IN_GAME_ACCEPTANCE_VISIT_TWO")
        items = {x.id: x for x in (fix, prose_plain, prose_missing, walk_t, old, drv)}
        t_r, t_after, t_later = NOW - 3600, NOW + 600, NOW + 7200
        b = {"id": "WB-mod-FakeMod-9", "system": "mod:%s" % MOD,
             "members": [prose_plain.id, prose_missing.id, walk_t.id, old.id, fix.id],
             "at": NOW - 7200,
             "units": [{"unit": "u1", "at": NOW - 7200, "kind": "launch"},
                       {"unit": "u2", "at": t_r, "kind": "restart"},
                       {"unit": "u3", "at": t_after, "kind": "restart"},
                       {"unit": "u4", "at": t_later, "kind": "restart"}]}
        unrelated_ts = "2026-11-28T01:02:03Z"
        plain_note_ts = "2026-11-28T18:00:00Z"
        by = {fix.id: [{"id": fix.id, "event": "close", "ts": "2026-11-28T19:30:00Z"}],
              prose_plain.id: [],
              prose_missing.id: [],
              walk_t.id: [],
              old.id: [{"id": old.id, "event": "note", "text": "status check", "ts": plain_note_ts},
                       {"id": old.id, "event": "note", "text": "ON PATH: later repair", "ts": "2026-11-28T20:30:00Z"}],
              drv.id: [{"id": drv.id, "event": "file", "ts": "2026-11-28T20:00:00Z"}]}
        for k in range(200):
            uid = "UNRELATED_LEDGER_ITEM_%03d" % k
            by[uid] = [{"id": uid, "event": "note", "text": "noise", "ts": unrelated_ts}]

        prose_factory_calls, prose_item_calls = [0], {}

        def counting_prose_reader():
            prose_factory_calls[0] += 1

            def read(iid):
                prose_item_calls[iid] = prose_item_calls.get(iid, 0) + 1
                return None if iid == prose_missing.id else "no decider named"
            return read

        real_epoch = VF._epoch
        epoch_counts = {"unrelated": 0, "plain_note": 0}

        def counting_epoch(v):
            if v == unrelated_ts:
                epoch_counts["unrelated"] += 1
            elif v == plain_note_ts:
                epoch_counts["plain_note"] += 1
            return real_epoch(v)

        with mock.patch.object(WB, "all_bundles", return_value={b["id"]: b}) as all_b, \
                mock.patch.object(WB, "store_read", return_value=b) as one_b, \
                mock.patch.object(VF, "road_back", lambda m: set()), \
                mock.patch.object(VF, "prose_reader", counting_prose_reader), \
                mock.patch.object(VF, "_epoch", counting_epoch):
            r = VF.replay(MOD, bundle_id=b["id"], settle_s=0, records=[], ledger_fn=lambda: (items, by), root=root)
        steps = r.get("steps") or []
        check("replay keeps exact classifications across restarts (closed, walk driver, later ON PATH, unread prose)",
              len(steps) == 3 and r.get("bundle") == b["id"]
              and steps[0].get("on") == [fix.id] and not steps[0].get("hold")
              and steps[1].get("on") == [] and steps[1].get("hold") is True
              and (r.get("cut") or {}).get("unit") == "u3"
              and sorted(steps[2].get("on") or []) == sorted([old.id, walk_t.id]) and not steps[2].get("hold"), r)
        check("replay skips WB.all_bundles when bundle_id is supplied",
              all_b.call_count == 0 and one_b.call_count == 1,
              "all_bundles=%d store_read=%d" % (all_b.call_count, one_b.call_count))
        check("replay instantiates prose_reader once and reads each item's prose at most once (including None)",
              prose_factory_calls[0] == 1 and prose_item_calls.get(prose_plain.id) == 1
              and prose_item_calls.get(prose_missing.id) == 1,
              "factory=%d calls=%r" % (prose_factory_calls[0], prose_item_calls))
        check("replay does not parse unrelated ledger items or re-parse member timestamps per restart",
              epoch_counts["unrelated"] == 0 and epoch_counts["plain_note"] <= 2, epoch_counts)

        # Control: when bundle_id is omitted, replay still reads WB.all_bundles once to pick the latest mod bundle.
        with mock.patch.object(WB, "all_bundles", return_value={b["id"]: b}) as all_b2, \
                mock.patch.object(WB, "store_read", return_value=b) as one_b2, \
                mock.patch.object(VF, "road_back", lambda m: set()), \
                mock.patch.object(VF, "prose_reader", prose):
            r2 = VF.replay(MOD, settle_s=0, records=[], ledger_fn=lambda: (items, by), root=root)
        check("replay without bundle_id still selects the latest mod bundle from WB.all_bundles",
              all_b2.call_count == 1 and one_b2.call_count == 0 and r2.get("bundle") == b["id"],
              (all_b2.call_count, one_b2.call_count, r2.get("bundle")))
    finally:
        shutil.rmtree(root)


def t_dead_jsonl_helper_removed():
    """Unused _jsonl helper is absent and red_deciders still reads carried rows without it."""
    check("unused _jsonl helper is removed from visit_first", not hasattr(VF, "_jsonl"),
          getattr(VF, "_jsonl", None))
    root = fake_root()
    try:
        st = VF.mod_state(root, MOD)
        check("red_deciders still reads visit rows without _jsonl", sorted(st["red"]) == ["sc_red"], st["red"])
    finally:
        shutil.rmtree(root)


def main():
    for t in [t_dead_jsonl_helper_removed, t_replay_avoids_repeated_scans, t_replay_time_filters_detect_planted_faults, t_side_classification_rules_detect_planted_faults, t_waits_shares_global_reads_within_one_tick, t_an_off_path_ticket_waits_while_a_visit_is_owed, t_off_path_rides_along_while_an_on_path_fix_is_open,
              t_off_path_work_returns_after_his_walk, t_a_bundle_restart_waits_for_the_visit,
              t_a_waiting_ticket_says_why, t_a_ticket_it_cannot_class_waits_and_holds_no_visit,
              t_a_writer_on_the_mod_holds_the_visit, t_a_read_only_run_holds_no_visit, t_the_page_names_the_unit,
              t_an_owed_visit_with_nothing_live_is_a_need, t_the_replay_reads_each_restart_at_its_time,
              t_an_item_that_cannot_start_holds_no_visit, t_an_owed_item_is_no_path_ticket,
              t_a_ticket_that_reads_the_visit_waits_for_its_end, t_a_walk_ticket_goes_after_the_visit_starts,
              t_the_records_of_2_08_pm_pick_the_visit, t_the_replay_names_a_holder_start_the_rule_would_not_make,
              t_a_walk_ticket_is_worked_before_his_walk,
              t_a_run_that_changes_or_names_the_mods_files_holds_its_rerun_and_visit]:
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
