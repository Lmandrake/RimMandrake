#!/usr/bin/env python3
"""selftest_bundle_hold.py - the lane bundles by home: reader homes, the hold, urgent tickets, folded reads.

Item RIMMANDRAKE_FILL_BUNDLES_BY_HOME_HOLD_MEDIAN_ONE_TODAY; page design/specs/2026-11-24-work-bundles/boundary.md,
section "Large bundles by home" (each t_ function is one promise of it, by name). Offline: the replay of the real
arrivals (bundle_replay.py) through the real work_bundle code, a fake clock, nothing launched or written. Seen failing on
the parent (hold_systems, reader_home and read_fold absent); each rule's planted fault turns its test red (the faults
are run inside the tests: the hold at 0, the urgent rule off, the reader home off).
"""
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
for _p in (HERE, os.path.join(HERE, "..", "Utils")):
    if _p not in sys.path:
        sys.path.insert(0, _p)
sys.dont_write_bytecode = True
os.environ["RM_UNDER_SELFTEST"] = "1"
os.environ.setdefault("RM_WORK_BUNDLE_DIR", tempfile.mkdtemp(prefix="selftest_bundle_hold_"))
FAILS = []
DAY = "2026-11-27"


def chk(cond, what):
    print(("ok   " if cond else "FAIL ") + what)
    if not cond:
        FAILS.append(what)


def _reader(iid, paths, sha="abc1234"):
    import fresh_reader as FR
    return {"id": iid, "title": FR.title(sha, paths, "a run"), "home": None, "caused_by": None}


def _cfg_hold():
    import list_dispatch as LD
    c = LD.load_cfg()
    return float(c["bundle_hold_h"]) * 3600, int(c["bundle_full_n"])


def _busy_load():
    """A load under Archmagi's machine line (so the machine_load gate does not decide) at which one launch's
    load_per_run reaches load_line (so no spare room past the lane's own slots): every slot is busy. Read from the
    shipped lane, so the fixture follows the lines and does not pin their numbers."""
    import list_dispatch as LD
    c = LD.load_cfg()
    machine = float(c["machine_load_per_core"]) * 14
    load = min(float(c["load_line"]), machine) - 1.0
    assert load + float(c["load_per_run"]) >= float(c["load_line"]) and load < machine, c
    return load


def _machine_line():
    """Archmagi's machine line on its 14 cores (machine_load_per_core times the cores), from the shipped lane."""
    import list_dispatch as LD
    return float(LD.load_cfg()["machine_load_per_core"]) * 14


def t_every_lane_ticket_has_a_real_home():
    import list_home as LH
    import work_bundle as WB
    r = lambda it: {"mod": None}    # noqa: E731
    chk(LH.reader_home(_reader("A", ["src/RimMandrake/Utils/x.py"])) == "pipeline:read-utils", "a Utils reader reads read-utils")
    chk(LH.reader_home(_reader("B", ["src/RimMandrake/rimflow/y.py", "src/RimMandrake/Utils/x.py"]))
        == "pipeline:read-rimflow", "a mixed reader takes the area of its first file")
    chk(LH.reader_home(_reader("C", ["src/RimMandrake/FlowWorks/a.cs"])) == "pipeline:read-other", "a mod file reads read-other")
    chk(LH.reader_home({"id": "D", "title": "Fix the thing"}) is None, "a ticket that is no reader gets no reader home")
    chk(WB.system_of(_reader("E", ["src/RimMandrake/Utils/x.py"]), r, {}) == "pipeline:read-utils",
        "system_of keys a reader ticket on its home, not item:<ID>")
    chk(WB.system_of({"id": "F", "title": "x", "home": {"home": "pipeline:ledger"}}, r, {}) == "pipeline:ledger",
        "a ticket's own home still comes first")


def t_a_home_holds_until_five_or_the_hold_time():
    import work_bundle as WB
    now, h = 1_000_000.0, 4 * 3600

    def rows(n, s="pipeline:x"):
        return [{"item": "T0", "decision": "launch", "bundle": {"system": s, "members": ["T%d" % i for i in range(n)]}}]
    chk("pipeline:x" in WB.hold_systems(rows(1), {"T0": now - 60}, {}, now, h, 5), "one young ticket holds")
    chk(WB.hold_systems(rows(5), {"T0": now - 60}, {}, now, h, 5) == {}, "five ready tickets start at once")
    chk(WB.hold_systems(rows(1), {"T0": now - h}, {}, now, h, 5) == {}, "the oldest at the hold time starts")
    chk(WB.hold_systems(rows(1), {"T0": now - 60}, {}, now, 0, 5) == {}, "a hold of 0 holds nothing")
    w = WB.hold_systems(rows(2), {"T0": now - 60}, {}, now, h, 5).get("pipeline:x", "")
    chk("2 of 5 ready" in w and "at the latest" in w, "the hold's why says the size and the latest start: %s" % w[:120])


def t_the_replay_of_nov_27_reads_a_median_of_five():
    import bundle_replay as R
    fx = R.load()
    hold_s, n = _cfg_hold()
    parent = R.day_figures(R.replay(fx, 0, reader_home=False, urgent_rule=False), DAY)
    fixed = R.day_figures(R.replay(fx, hold_s, n), DAY)
    no_hold = R.day_figures(R.replay(fx, 0, n), DAY)                     # planted fault: the hold removed
    no_home = R.day_figures(R.replay(fx, hold_s, n, reader_home=False), DAY)     # planted fault: the reader home removed
    chk(parent["median"] < 5, "the parent's form reads a median under 5 on Nov 27: %s" % parent)
    chk(fixed["median"] >= 5, "the fix reads a median of 5 or more on Nov 27: %s" % fixed)
    chk(no_hold["median"] < 5, "planted fault, the hold removed: the median falls under 5: %s" % no_hold)
    chk(no_home["median"] < 5, "planted fault, the reader home removed: the median falls under 5: %s" % no_home)


def t_no_ticket_waits_past_the_hold_time():
    import bundle_replay as R
    hold_s, n = _cfg_hold()
    res = R.replay(R.load(), hold_s, n)
    worst = max(res["held_s"].values() or [0])
    chk(0 < worst <= hold_s, "the longest wait for the hold is %.2f h, at most the hold %.2f h" % (worst / 3600, hold_s / 3600))


def t_an_urgent_ticket_never_waits():
    import bundle_replay as R
    import work_bundle as WB
    fx = R.load()
    hold_s, n = _cfg_hold()
    t = min(a["filed"] for a in fx["arrivals"] if R._day(a["filed"]) == DAY) + 3600
    plant = [{"id": "RIMMANDRAKE_PLANTED_URGENT_TICKET_OF_A_SMALL_HOME", "filed": t, "title": "planted",
              "home": "pipeline:planted-home", "urgent": "planted urgent"}]
    got = dict(R.replay(fx, hold_s, n, extra=plant)["urgent"])
    chk(got.get(plant[0]["id"], 1e9) < R.TICK_S, "the planted urgent ticket starts in the tick that first sees it: %s" % got)
    off = dict(R.replay(fx, hold_s, n, extra=plant, urgent_rule=False)["urgent"])
    gone = R.replay(fx, hold_s, n, extra=plant, urgent_rule=False)
    waited = max(gone["held_s"].get(plant[0]["id"], 0), 0)
    chk(not off and waited >= R.TICK_S, "planted fault, the urgent rule removed: it waits for the hold (%.1f h)" % (waited / 3600))
    chk(WB.urgent_why("OPS_LIST_GATE_HOLDS_READY_WORK", None, {}) == "an Ops alarm item", "an Ops alarm id is urgent")
    chk("broken" in (WB.urgent_why("RIMMANDRAKE_X_Y_Z_W", "unit dead", {}) or ""), "a broken live promise is urgent")
    blocks = WB.readiness_blocks({"FlowWorks": "| RIMMANDRAKE_FIX_THE_PUMP_ON_ITS_PATH | BLOCKS | x |\n"
                                               "READY. No BLOCKS ticket is open on this path, RIMMANDRAKE_A_B_C_D."})
    chk(blocks == {"RIMMANDRAKE_FIX_THE_PUMP_ON_ITS_PATH": "FlowWorks"}, "a BLOCKS row marks its ticket, a No BLOCKS line none: %s" % blocks)
    chk("BLOCKS" in (WB.urgent_why("RIMMANDRAKE_FIX_THE_PUMP_ON_ITS_PATH", None, blocks) or ""), "a BLOCKS ticket is urgent")
    chk(WB.urgent_why("RIMMANDRAKE_A_B_C_D", None, blocks) is None, "a ticket that is none of these is not urgent")


def t_the_lane_holds_before_its_room_gates():
    import list_dispatch as LD
    now = 2_000_000_000.0
    it = {"state": "proposed", "effect": "cmd:true", "verdict": "fails", "out": "fails", "events": 1, "title": "t",
          "mod_work": {"mod": None}}
    facts = {"items": {"A1": dict(it), "B1": dict(it)}, "runs": {}, "systems": {"A1": "pipeline:a", "B1": "pipeline:b"},
             "bundles_live": {}, "join": {}, "load": _busy_load(), "cores": 14, "hosts": {}}
    cfg = dict(LD.load_cfg(), max_live=1, hosts={})     # one slot and no spare load past it: every slot is busy
    st = {"items": {"B1": {"ready_at": now - 5 * 3600}}}
    rows, launches = LD.decide(cfg, st, facts, now)
    by = {r["item"]: r["decision"] for r in rows}
    chk(by.get("A1") == "bundle_hold" and launches == ["B1"], "a held home takes no slot: the one slot goes to the home "
                                                             "past its hold: %s %s" % (by, launches))
    chk(st["items"]["A1"].get("ready_at") == now and st["items"]["B1"]["ready_at"] == now - 5 * 3600,
        "each ready row keeps its first ready tick")
    facts["items"]["A1"]["urgent"] = "an Ops alarm item"
    rows, launches = LD.decide(cfg, {"items": {}}, facts, now)
    chk(launches[:1] == ["A1"], "an urgent ticket's row goes first and starts at once: %s" % launches)


def _two_homes(n_a, n_c=0, load=1.0, hosts=None):
    it = {"state": "proposed", "effect": "cmd:true", "verdict": "fails", "out": "fails", "events": 1, "title": "t",
          "mod_work": {"mod": None}}
    ids = ["A%d" % i for i in range(n_a)] + ["C%d" % i for i in range(n_c)]
    return {"items": {i: dict(it) for i in ids}, "runs": {}, "systems": {i: "pipeline:" + i[0].lower() for i in ids},
            "bundles_live": {}, "join": {}, "load": load, "cores": 14, "hosts": hosts or {}}


def t_the_hold_yields_to_idle_room():
    """Item RIMMANDRAKE_LOAD_IDLE_MACHINES_FORTY_TICKETS_WAIT_STEVEDESKTOP_RUNS_NOTHING: on 2026-11-28 7:45 PM PST seven
    ready tickets sat in bundle_hold for up to 4 h while both machines had free lane slots. A held home starts at once,
    as a bundle of what is ready, when a slot is free and no fuller bundle is ready for it."""
    import list_dispatch as LD
    now = 2_000_000_000.0
    hour = {"items": {"A0": {"ready_at": now - 3600}, "A1": {"ready_at": now - 3600}}}
    cfg = dict(LD.load_cfg(), max_live=2, hosts={})
    rows, launches = LD.decide(cfg, {"items": dict(hour["items"])}, _two_homes(2), now)
    lead = next((r for r in rows if r["item"] == "A0"), {})
    chk(launches == ["A0"] and (lead.get("bundle") or {}).get("members") == ["A0", "A1"],
        "two ready tickets of one home, 1 h old, a free slot, nothing else ready: they start now as one bundle: %s %s"
        % ([(r["item"], r["decision"]) for r in rows], launches))
    chk("yield" in lead.get("why", ""), "the lead's row says the hold yielded to free room: %s" % lead.get("why", "")[-160:])
    # the hold stays while every slot is busy: no slot of its own and Archmagi at its machine line
    rows, launches = LD.decide(cfg, {"items": dict(hour["items"])}, _two_homes(2, load=_machine_line()), now)
    chk(launches == [] and {r["decision"] for r in rows} <= {"bundle_hold", "machine_load"},
        "every slot busy (the machine at its line): the hold stays: %s" % [(r["item"], r["decision"]) for r in rows])
    # a host with room takes it: SteveDesktop idle while Archmagi is at its line
    hcfg = dict(LD.load_cfg(), max_live=2, hosts={"SteveDesktop": {"max_live": 6, "min_left_pct": 5}})
    hf = {"SteveDesktop": {"live": 0, "left": 50.0, "gate": True, "pool_more": 9}}
    rows, launches = LD.decide(hcfg, {"items": dict(hour["items"])}, _two_homes(2, load=_machine_line(), hosts=hf), now)
    lead = next((r for r in rows if r["item"] == "A0"), {})
    chk(launches == ["A0"] and lead.get("host") == "SteveDesktop",
        "Archmagi at its line, SteveDesktop idle: the held bundle starts on SteveDesktop: %s %s"
        % ([(r["item"], r["decision"], r.get("host")) for r in rows], launches))
    # one free slot, two held homes: the fuller bundle takes it, the smaller one holds
    st = {"items": {i: {"ready_at": now - 3600} for i in ("A0", "A1", "C0", "C1", "C2")}}
    rows, launches = LD.decide(dict(cfg, max_live=1), st, _two_homes(2, 3, load=_busy_load()), now)
    by = {r["item"]: r["decision"] for r in rows}
    chk(launches == ["C0"] and by.get("A0") == "bundle_hold",
        "one free slot: the fuller bundle (3) takes it and the smaller (2) holds: %s %s" % (by, launches))


def t_a_bundle_takes_one_slot():
    """A bundle is one run, so its members take one slot between them: on the parent each member's launch row took a
    slot (live_total, placed) before work_bundle.group made them one run, and the next home read slots_full."""
    import list_dispatch as LD
    now = 2_000_000_000.0
    st = {"items": {i: {"ready_at": now - 5 * 3600} for i in ("A0", "A1", "A2", "C0")}}
    rows, launches = LD.decide(dict(LD.load_cfg(), max_live=2, hosts={}), st, _two_homes(3, 1, load=_busy_load()), now)
    chk(sorted(launches) == ["A0", "C0"], "two slots, a bundle of 3 and a bundle of 1: both start: %s %s"
        % ([(r["item"], r["decision"]) for r in rows], launches))
    hcfg = dict(LD.load_cfg(), max_live=0, hosts={"SteveDesktop": {"max_live": 2, "min_left_pct": 5}})
    hf = {"SteveDesktop": {"live": 0, "left": 50.0, "gate": True, "pool_more": 9}}
    rows, launches = LD.decide(hcfg, dict(st), _two_homes(3, 1, load=_machine_line(), hosts=hf), now)
    chk(sorted(launches) == ["A0", "C0"] and all(r.get("host") == "SteveDesktop" for r in rows if r["item"] in launches),
        "a host of 2 slots takes a bundle of 3 and a bundle of 1: %s %s"
        % ([(r["item"], r["decision"], r.get("host")) for r in rows], launches))


def t_fresh_reader_tickets_fold():
    import work_bundle as WB
    items = {"R1": _reader("R1", ["src/RimMandrake/Utils/a.py", "src/RimMandrake/Utils/b.py"], "1111111"),
             "R2": _reader("R2", ["src/RimMandrake/Utils/a.py"], "2222222"),
             "W1": {"id": "W1", "title": "a work ticket"}}
    f = WB.read_fold(["R1", "R2", "W1"], items)
    chk(f == {"src/RimMandrake/Utils/a.py": ["R1", "R2"], "src/RimMandrake/Utils/b.py": ["R1"]},
        "two reader tickets of one file become one read: %s" % f)
    txt = WB.read_fold_text(["R1", "R2", "W1"], items)
    chk(txt.count("`src/RimMandrake/Utils/a.py`") == 1 and "2 file(s) for 2 reader ticket(s)" in txt,
        "the brief lists the file once, with the tickets it covers")
    chk("Do NOT read the diff" in txt and "the findings, notes or tickets that led to" in txt,
        "the folded block keeps the reader blind")
    chk(WB.read_fold_text(["W1"], items) == "", "a bundle with no reader ticket has no read block")
    rec = {"id": "WB-x", "system": "pipeline:read-utils", "state_file": "s.md", "lead": "R1", "members": ["R1", "R2"],
           "why": "w"}
    chk("covers R1, R2" in WB.brief(rec, items, {}), "the bundle's brief carries the folded reads")


# ---- the live routes (item RIMMANDRAKE_BUNDLE_SHAPE_ROWS_BY_HOME_HOLD_HELD_NOTHING) ----------------------------------

T0 = 1_796_000_000 - 1_796_000_000 % 600       # a tick boundary; no real arrival is near it


def _arr(iid, filed=T0, **kw):
    a = {"id": iid, "filed": filed, "title": "t", "home": None, "home_at": 0, "caused_by": None, "parent_home": None,
         "parent_home_at": 0, "check_at": None, "route_at": None, "claim_at": None, "closed_at": None, "mod": None,
         "lane_taken": False, "old": False, "window": True}
    a.update(kw)
    return a


def _live(arrivals, rule="live", hold_s=4 * 3600, **kw):
    import bundle_replay as R
    return R.replay_live({"bundle_s": 2700, "arrivals": arrivals}, hold_s, 5, rule=rule, **kw)


def _bundle_of(res, iid):
    return next((b for b in res["bundles"] if iid in b["members"]), None)


def t_the_live_replay_models_the_live_routes():
    import bundle_replay as R
    g = 0       # no wait by time before a ticket with no check (removed 2026-11-29)
    arr = [_arr("PIPE_ALONE_ONE_TICKET_HOME", home="pipeline:alone"),
           _arr("PIPE_MANY_FIRST_OF_THREE", home="pipeline:many"), _arr("PIPE_MANY_SECOND_OF_THREE", home="pipeline:many"),
           _arr("PIPE_MANY_THIRD_OF_THREE", home="pipeline:many"),
           _arr("OPS_PLANTED_ALARM_OF_A_SMALL_HOME", home="pipeline:ops-home", check_at=T0),
           _arr("OPS_HOME_CHECKED_COMPANION_TICKET", home="pipeline:ops-home", check_at=T0),
           _arr("HELD_HOME_CHECKED_LONE_TICKET", home="pipeline:held", check_at=T0),
           _arr("CAUSE_CHILD_FIRST_OF_TWO", caused_by="CAUSE_PARENT_WITH_NO_HOME"),
           _arr("CAUSE_CHILD_SECOND_OF_TWO", caused_by="CAUSE_PARENT_WITH_NO_HOME"),
           _arr("ITEM_LONE_TICKET_NO_HOME_NO_CAUSE"), _arr("ITEM_CHECKED_TICKET_NO_HOME_NO_CAUSE", check_at=T0),
           _arr("FILER_CLOSED_IT_AT_ONCE", home="pipeline:alone", closed_at=T0 + 300),
           _arr("FILER_CLOSED_IT_WITHIN_THE_HOUR", home="pipeline:later", closed_at=T0 + 3600),
           _arr("OWED_ACT_OF_ITS_FILER", home="pipeline:owed", kind="owed"),
           _arr("OWED_ACT_FILED_LONG_AGO", home="pipeline:owed", kind="owed", filed=T0 - 9 * 86400),
           _arr("FILER_CLAIMED_ITS_UNCHECKED_TICKET", home="pipeline:leased", claim_at=T0 + 120),
           _arr("FILER_CLAIMED_ITS_CHECKED_TICKET", home="pipeline:claimed", check_at=T0, claim_at=T0 + 60),
           _arr("RIMMANDRAKE_READ_FIX_ABCDEF1234_WITH_FRESH_EYES", home="pipeline:read-utils", check_at=T0),
           _arr("OLD_TICKET_OF_A_CAUSE_HOME", old=True, caused_by="CAUSE_PARENT_WITH_NO_HOME")]
    res = _live(arr)
    b = _bundle_of(res, "PIPE_ALONE_ONE_TICKET_HOME")
    chk(b and b["members"] == ["PIPE_ALONE_ONE_TICKET_HOME"] and g <= b["at"] - T0 < g + R.TICK_S and b["route"] == "onboard",
        "one ticket alone in its home, no check: its home's onboarding run at the first tick, not held: %s" % b)
    b = _bundle_of(res, "PIPE_MANY_FIRST_OF_THREE")
    chk(b and len(b["members"]) == 3 and b["at"] - T0 < g + R.TICK_S,
        "several tickets of one home in one tick: one onboarding run, never held (live): %s" % b)
    b = _bundle_of(res, "OPS_PLANTED_ALARM_OF_A_SMALL_HOME")
    chk(b and set(b["members"]) == {"OPS_PLANTED_ALARM_OF_A_SMALL_HOME", "OPS_HOME_CHECKED_COMPANION_TICKET"}
        and b["at"] - T0 < R.TICK_S, "an OPS_ ticket among them starts at once and takes its home's ready ticket: %s" % b)
    b = _bundle_of(res, "HELD_HOME_CHECKED_LONE_TICKET")
    chk(b and 4 * 3600 <= b["at"] - T0 < 4 * 3600 + R.TICK_S, "a lone checked ticket waits the hold, no more: %s" % b)
    c1, c2 = _bundle_of(res, "CAUSE_CHILD_FIRST_OF_TWO"), _bundle_of(res, "CAUSE_CHILD_SECOND_OF_TWO")
    chk(c1 and c2 and c1 is not c2 and len(c1["members"]) == 1 and c1["route"] == "shape"
        and all(g <= b["at"] - T0 < g + R.TICK_S for b in (c1, c2)),
        "a cause: home under the live rule: each Shape row is a run of its own, never held: %s %s" % (c1, c2))
    b = _bundle_of(res, "ITEM_LONE_TICKET_NO_HOME_NO_CAUSE")
    chk(b and b["members"] == ["ITEM_LONE_TICKET_NO_HOME_NO_CAUSE"] and b["at"] - T0 < g + R.TICK_S,
        "an item: home: a Shape run of its own at the first tick: %s" % b)
    b = _bundle_of(res, "ITEM_CHECKED_TICKET_NO_HOME_NO_CAUSE")
    chk(b and 4 * 3600 <= b["at"] - T0 < 4 * 3600 + R.TICK_S, "live: a checked item: ticket waits the hold: %s" % b)
    chk(_bundle_of(res, "FILER_CLOSED_IT_AT_ONCE") is None, "a ticket its filer closed before the first tick never arrives")
    b = _bundle_of(res, "FILER_CLOSED_IT_WITHIN_THE_HOUR")
    chk(b is not None and b["at"] - T0 < R.TICK_S, "a ticket its filer closes an hour later is taken at the first tick: "
        "no wait by time guards it (the cost of the rule, named on the page): %s" % b)
    chk(_bundle_of(res, "OWED_ACT_OF_ITS_FILER") is None and _bundle_of(res, "OWED_ACT_FILED_LONG_AGO") is None,
        "an owed ticket never arrives, young or old (planted fault: an owed ticket taken)")
    chk(_bundle_of(res, "FILER_CLAIMED_ITS_UNCHECKED_TICKET") is None,
        "a ticket with no check that its filer claimed (a live lease) never arrives (planted fault: a leased ticket taken)")
    chk(_bundle_of(res, "FILER_CLAIMED_ITS_CHECKED_TICKET") is None, "a ticket its filer claimed at once never arrives")
    chk(_bundle_of(res, "RIMMANDRAKE_READ_FIX_ABCDEF1234_WITH_FRESH_EYES") is None,
        "the code review switch leaves out a reader ticket")
    chk(_bundle_of(_live(arr, review=True), "RIMMANDRAKE_READ_FIX_ABCDEF1234_WITH_FRESH_EYES") is not None,
        "with the review tickets kept, the reader ticket starts")
    chk(_bundle_of(res, "OLD_TICKET_OF_A_CAUSE_HOME") is None, "an old ticket of a cause: home never starts (live)")
    grp = _live(arr, rule="shape_by_home")
    c1, c2 = _bundle_of(grp, "CAUSE_CHILD_FIRST_OF_TWO"), _bundle_of(grp, "CAUSE_CHILD_SECOND_OF_TWO")
    chk(c1 is not None and c1 is c2 and 4 * 3600 <= c1["at"] - (T0 + g) < 4 * 3600 + R.TICK_S,
        "shape_by_home: the Shape rows of one cause: home are one run, held for the hold: %s" % c1)
    b = _bundle_of(grp, "ITEM_LONE_TICKET_NO_HOME_NO_CAUSE")
    chk(b and b["at"] - T0 < g + R.TICK_S, "shape_by_home: an item: home is never held (it can gain no company): %s" % b)
    b = _bundle_of(grp, "ITEM_CHECKED_TICKET_NO_HOME_NO_CAUSE")
    chk(b and b["at"] - T0 < R.TICK_S, "shape_by_home: a checked item: ticket starts at once: %s" % b)
    b = _bundle_of(grp, "OPS_PLANTED_ALARM_OF_A_SMALL_HOME")
    chk(b and b["at"] - T0 < R.TICK_S, "shape_by_home: the OPS_ ticket still starts at once: %s" % b)
    empty = _live([])
    chk(empty["bundles"] == [] and empty["held_s"] == {}, "an empty tick: no run, no wait")
    # the frozen fixture: live_route reads an arrival's kind, so each arrival must carry it, and the replay over the real
    # arrivals takes no owed ticket (a fixture without kind let 181 owed tickets of Nov 23 to 27 into every replay)
    fx = R.load(R.LIVE_ARRIVALS)
    no_kind = [a["id"] for a in fx["arrivals"] if "kind" not in a]
    owed = {a["id"] for a in fx["arrivals"] if str(a.get("kind") or "").lower() == "owed"}
    taken = sorted(m for rv in (False, True) for b in R.replay_live(fx, 4 * 3600, 5, review=rv, game=True)["bundles"]
                   for m in b["members"] if m in owed)
    chk(not no_kind and owed and not taken,
        "the frozen fixture: every arrival carries its kind (%d lack it, e.g. %s), %d are owed, and the replay over it "
        "takes none of them (%d taken, e.g. %s)" % (len(no_kind), no_kind[:2], len(owed), len(taken), taken[:2]))


def t_the_live_replay_reads_close_to_the_lane():
    import statistics
    import bundle_replay as R
    fx = R.load(R.LIVE_ARRIVALS)
    lane = fx["lane"][DAY]
    # the lane of Nov 27 ran the 24-hour wait (removed 2026-11-29): the check against its figures replays that wait
    got = R.day_figures(R.replay_live(fx, 4 * 3600, 5, rule="live", game=True, past_wait_s=R.PAST_WAIT_S), DAY)
    share = lambda f: f["singles"] / float(f["bundles"])    # noqa: E731
    chk(got["median"] == lane["median"] == 1 and abs(share(got) - share(lane)) <= 0.10,
        "the live-route replay of Nov 27 reads the lane's median and its share of singles within 10 points: replay %s, "
        "lane %s" % (got, lane))
    for day in ("2026-11-25", "2026-11-26", "2026-11-27"):
        res = R.replay_live(fx, 24 * 3600, 5, rule="live", past_wait_s=R.PAST_WAIT_S)
        per = {}
        for i, s in res["systems"].items():
            if R._day(R.live_route(next(a for a in fx["arrivals"] if a["id"] == i), R.PAST_WAIT_S)[1]) == day:
                per[s] = per.get(s, 0) + 1
        chk(statistics.median(per.values()) == 1, "%s: one bundle per system for the whole day reads median 1 (%d "
            "systems, %d of one ticket): no rule of one system per bundle raises the median" % (
                day, len(per), sum(1 for v in per.values() if v == 1)))


def main():
    for t in [t_every_lane_ticket_has_a_real_home, t_a_home_holds_until_five_or_the_hold_time,
              t_the_replay_of_nov_27_reads_a_median_of_five, t_no_ticket_waits_past_the_hold_time,
              t_an_urgent_ticket_never_waits, t_the_lane_holds_before_its_room_gates, t_the_hold_yields_to_idle_room,
              t_a_bundle_takes_one_slot, t_fresh_reader_tickets_fold,
              t_the_live_replay_models_the_live_routes, t_the_live_replay_reads_close_to_the_lane]:
        print("-- %s" % t.__name__)
        try:
            t()
        except Exception as e:  # noqa: BLE001
            FAILS.append("%s raised %s: %s" % (t.__name__, type(e).__name__, e))
            print("FAIL %s raised %s: %s" % (t.__name__, type(e).__name__, e))
    print("selftest_bundle_hold: %s (%d failed)" % ("FAIL" if FAILS else "PASS", len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
