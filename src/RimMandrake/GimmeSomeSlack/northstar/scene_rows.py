#!/usr/bin/env python3
"""The controls design/concepts/GimmeSomeSlack/scenes.json asks for that the proof's other blocks did not run: each row here is a real
case in a real site, where the mod has to behave differently from the case the older row measured. A control that needs a debug flag
in the mod only to prove the instrument is left out on purpose; see ralph/DONE.md for the per-scene call.

proof_all.py runs this as the "scenes" block. One site, west of everything else, reset per scene.
"""
import time

import standing

SC0 = (14, 165)                    # its own plot: the matrix REGION ends at z=112, style at x=98, aerial starts at x=88
SITE = (SC0[0] - 2, SC0[1] - 2, 66, 40)
SC_ALIKE_MIN_CELLS = 3             # SC_no_two_cords_alike judges length classes of 3 cells and up (owner, by card 2026-11-13)
ROWS = ["SC_doorway_run_is_one_cord", "SC_cut_never_powered_both_dead", "SC_cut_battery_each_side_both_live", "SC_bend_draws_no_joint_tee_draws_one", "SC_sparse_room_no_tangle",
        "SC_cords_all_slack", "SC_no_two_cords_alike", "SC_restring_drafted_no_job", "SC_restring_work_scheduler_takes_it",
        "SC_splicer_spared_bystander_shocked", "SC_dead_wire_shocks_nobody", "SC_dead_wire_lights_no_fuel",
        # sc_floor_end_shock and sc_shock_reach (RIMMANDRAKE_BUILD_GSS_FLOOR_END_SHOCK_ANSWERED_WEEK_AGO, Stage 3 2026-11-14)
        "SC_floor_end_live_shocks", "SC_floor_end_dead_spares", "SC_floor_end_cord_behind_spares", "SC_floor_end_unfinished_run_bites",
        "SC_floor_end_bites_aerial_master_off", "SC_floor_end_every_end_over_spark_budget", "SC_floor_end_fixer_spared_other_builder_shocked",
        "SC_shock_reach_default_all", "SC_shock_reach_three_values", "SC_shock_reach_deck_cord_per_value",
        # 0.3.0 (bar shock_switch_plain): the plain "Live wires can shock" switch, on by default; off and on again keeps the reach
        "SC_shock_switch_default_on", "SC_shock_switch_off_keeps_reach",
        # sc_cords_under_items (bar cords_draw_under_things, owner by card 2026-11-14)
        "SC_under_battery_dry", "SC_under_item_stack_dry", "SC_under_furniture_dry", "SC_under_junction_piece_dry", "SC_under_liquid_pit",
        # end_kind_and_slope (RIMMANDRAKE_FIX_SLACK_CORD_ENDS_OWNER_CAUGHT_TWO, owner look 2026-11-16)
        "SC_cord_end_one_kind", "SC_box_stub_slope"]


def _site(B, V):
    r = "%d,%d,%d,%d" % SITE
    B.call("jawa/destroy_batch", rects=r, categories="All")
    B.call("jawa/set_terrain_batch", ops="Soil:" + r, clearOverlays=True)
    B.call("jawa/set_fog", action="unfog", rect=r)
    B.call("jawa/set_roof_batch", ops="None:" + r)
    B.call("jawa/map_commit")


def _line(x0, z0, x1, z1):
    if x0 == x1:
        return [(x0, z) for z in range(min(z0, z1), max(z0, z1) + 1)]
    return [(x, z0) for x in range(min(x0, x1), max(x0, x1) + 1)]


def _rect(B, x, z, w, h):
    B.probe("rebuild")
    return B.probe("rect:%d,%d,%d,%d" % (x, z, w, h))


def _ends(c):
    return {tuple(e["cell"]): e for e in c.get("ends") or []}


def _fill(B, rect):
    for t in B.call("jawa/list_things", defName="Battery", rect="%d,%d,%d,%d" % rect, limit=20).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=1.0)


def doorway(B, V, rows):
    """Owner 2026-11-07, three cables out of a doorway to one conduit end: at the shipped settings one connection is one cord."""
    x, z = SC0
    _site(B, V)
    room = [c for c in _line(x + 8, z, x + 8, z + 10) + _line(x + 8, z, x + 18, z) + _line(x + 8, z + 10, x + 18, z + 10) + _line(x + 18, z, x + 18, z + 10) if c != (x + 8, z + 5)]
    B.call("jawa/build_batch", ops=V.ops("Wall", room), stuff="Steel", faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Door:%d,%d,1" % (x + 8, z + 5), stuff="Steel", faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x, z + 5, x + 14, z + 5)), faction="player", wipeExisting=False)
    B.ticks(3)
    c = _rect(B, x - 2, z - 2, 24, 16)
    n, e = c.get("strands"), c.get("cordEdges")
    V.row(rows, "SC_doorway_run_is_one_cord", "PASS" if e and n == e else "FAIL", "MOD", {"strands": n, "cordEdges": e})


def cut_ends(B, V, rows):
    """sc_cut_ends: the row M8 only reads a line with one battery. Never powered: both dead. A battery each side: both live."""
    x, z = SC0
    _site(B, V)
    # never powered, cut in the middle
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x, z, x + 12, z)), faction="player", wipeExisting=False)
    B.ticks(3)
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (x + 6, z), categories="Building")
    B.ticks(2)
    B.probe("poll")
    ends = _ends(_rect(B, x - 1, z - 3, 15, 7))
    w, e = ends.get((x + 5, z)), ends.get((x + 7, z))
    ok = bool(w and e) and w.get("registryLive") is False and e.get("registryLive") is False
    V.row(rows, "SC_cut_never_powered_both_dead", "PASS" if ok else "FAIL", "MOD", {"west": w, "east": e})
    # a battery on each side, cut in the middle
    z2 = z + 12
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x, z2, x + 12, z2)), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0;Battery:%d,%d,0" % (x - 0, z2 + 1, x + 11, z2 + 1), faction="player", wipeExisting=False)
    B.ticks(3)
    _fill(B, (x - 2, z2 - 2, 18, 6))
    B.ticks(3)
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (x + 6, z2), categories="Building")
    B.ticks(2)
    B.probe("poll")
    ends = _ends(_rect(B, x - 1, z2 - 3, 15, 7))
    w, e = ends.get((x + 5, z2)), ends.get((x + 7, z2))
    ok = bool(w and e) and w.get("registryLive") is True and e.get("registryLive") is True
    V.row(rows, "SC_cut_battery_each_side_both_live", "PASS" if ok else "FAIL", "MOD", {"west": w, "east": e})


def joints(B, V, rows):
    """sc_junction_strips and sc_dense_tangle's control, in the Modern look: a bend draws no joining piece, a tee one long strip; a
    sparse room no tangle, a block one."""
    x, z = SC0
    _site(B, V)
    B.ap("cclearpicks")

    def lay(cells):
        for c in cells:
            B.ap("cplace:PowerConduit:Modern_Multi:%d,%d:god" % c)
            B.ap("cprocess")
        B.ticks(3)

    def strips(c):
        d = c.get("decals") or {}
        return sum(v for k, v in d.items() if k.startswith("PowerStrip"))
    lay(_line(x, z, x + 8, z) + _line(x + 8, z, x + 8, z + 8))             # an L
    bend = _rect(B, x - 1, z - 2, 12, 12)
    z2, x2 = z + 14, x + 20
    lay(_line(x2, z2, x2 + 12, z2) + _line(x2 + 6, z2, x2 + 6, z2 + 7))     # a T
    tee = _rect(B, x2 - 1, z2 - 2, 15, 12)
    bend_n = [n["t"] for n in bend.get("nodes") or []]
    tee_n = [n["t"] for n in tee.get("nodes") or []]
    ok = strips(bend) == 0 and strips(tee) == 1 and not any("junction" in t.lower() for t in bend_n) and any("junction" in t.lower() for t in tee_n)
    V.row(rows, "SC_bend_draws_no_joint_tee_draws_one", "PASS" if ok else "FAIL", "MOD",
          {"bend": {"decals": bend.get("decals"), "nodes": bend_n}, "tee": {"decals": tee.get("decals"), "nodes": tee_n}})
    # the sparse room: three separated lines side by side; the block: 5 x 5
    tangles = lambda: B.probe("motion").get("tangles", 0)   # noqa: E731
    t0 = tangles()
    x3, z3 = x + 40, z
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x3, z3, x3 + 10, z3) + _line(x3, z3 + 4, x3 + 10, z3 + 4) + _line(x3, z3 + 8, x3 + 10, z3 + 8)),
           faction="player", wipeExisting=False)
    B.ticks(3)
    B.probe("rebuild")
    t1 = tangles()
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", [(x3 + i, z3 + 14 + j) for i in range(5) for j in range(5)]), faction="player", wipeExisting=False)
    B.ticks(3)
    B.probe("rebuild")
    t2 = tangles()
    V.row(rows, "SC_sparse_room_no_tangle", "PASS" if t1 == t0 and t2 == t1 + 1 else "FAIL", "MOD", {"before": t0, "afterSparse": t1, "afterBlock": t2})


def slack_and_shapes(B, V, rows):
    """never_taut_straight_cord and sc_no_repeat on everything now laid on the map, which by now is the matrix, core, style and aerial sites."""
    s = B.probe("slack")
    bad = s.get("under115")
    n = s.get("strands") or 0
    if not n:
        V.row(rows, "SC_cords_all_slack", "UNMEASURED", "HARNESS", s)
    else:
        V.row(rows, "SC_cords_all_slack", "PASS" if bad == 0 else "FAIL", "MOD", s)
    t = B.probe("shapetable")
    cl = t.get("classes") or []
    if not cl:
        V.row(rows, "SC_no_two_cords_alike", "UNMEASURED", "HARNESS", t)
    else:
        # owner, by card 2026-11-13: cords shorter than 3 cells are exempt (little room for two short cords to differ);
        # `length` is the C# length class (CordShape.Table), so a class below 3 is skipped. selftest_gss_no_two_alike_short.py
        judged = [c for c in cl if (c.get("length") or 0) >= SC_ALIKE_MIN_CELLS]
        alike = sum(c.get("tooAlike") or 0 for c in judged)
        pairs = sum(c.get("pairs") or 0 for c in judged)
        V.row(rows, "SC_no_two_cords_alike", "UNMEASURED" if not pairs else ("PASS" if alike == 0 else "FAIL"), "MOD",
              {"tooAlike": alike, "pairs": pairs, "classes": judged, "exemptShorterThan": SC_ALIKE_MIN_CELLS,
               "exempt": [c for c in cl if c not in judged]})


def _span(B, V, a, b, batt):
    """Two masts (and a charged battery on conduit from the first, if asked), linked and then cut. -> (id a, id b, live half of a's fallen, its tip cell)"""
    from validation_aerial import anchors_by_pos
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", [a, b]), faction="player", wipeExisting=False)
    if batt:
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(a[0], a[1] + 1, a[0], batt[1] - 1)), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % batt, faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    if batt:
        _fill(B, (batt[0] - 2, batt[1] - 2, 5, 5))
        B.ticks(3)
    ap = anchors_by_pos(B.ap("census"))
    ia, ib = ap[a]["id"], ap[b]["id"]
    if not any(l.get("state") == "Up" for l in ap[a].get("links") or []):
        B.ap("link:%d,%d" % (ia, ib))
        B.ticks(2)
    B.ap("cut:%d,%d" % (ia, ib))
    B.ticks(3)
    B.ap("poll")
    f = anchors_by_pos(B.ap("census")).get(a) or {}
    half = next((q for q in f.get("fallen") or [] if q.get("cutPartner", -1) != -1), None)
    tip = (int(half["tip"][0] // 1), int(half["tip"][1] // 1)) if half else None
    return ia, ib, f.get("fallenLive"), tip


def drafted_control_observed(roster, replies):
    pawns = roster.get("pawns")
    return (roster.get("success") is True and isinstance(pawns, list) and bool(pawns)
            and all(isinstance(p, dict) and p.get("id") is not None
                    and replies.get(p["id"], {}).get("success") is True
                    and replies[p["id"]].get("pawn", {}).get("id") == p["id"]
                    and replies[p["id"]].get("pawn", {}).get("drafted") is True for p in pawns))


def restring(B, V, rows):
    """sc_restring's control, then the road M15e skips: the work scheduler itself gives a free colonist the job."""
    x, z = SC0
    _site(B, V)
    from validation_aerial import _wire_trial
    roster = B.probe("colonists")
    home = {p["id"]: p.get("pos") for p in roster.get("pawns") or [] if isinstance(p, dict) and p.get("id") is not None}
    ia, ib, live, tip = _span(B, V, (x + 2, z + 4), (x + 16, z + 4), None)
    drafts = {pid: B.probe("pawn:%d=draft" % pid) for pid in home}
    o = B.ap("restringorder:%d" % ia)
    B.ticks(600)
    st = B.ap("restringstate:%d" % ia)
    al = B.ap("alert")
    ok = o.get("designated") and st.get("cut", 0) >= 1 and al.get("down", 0) >= 1
    measured = drafted_control_observed(roster, drafts)
    V.row(rows, "SC_restring_drafted_no_job", ("PASS" if ok else "FAIL") if measured else "UNMEASURED", "MOD" if measured else "HARNESS",
          {"order": o, "after600": st, "alert": al.get("down"), "roster": roster, "drafts": drafts,
                                                                              "meaning": "PASS = every colonist drafted, the order stands and nobody splices"})
    # the builders free to work, standing by: which of them has Construction switched on is the quicktest's roll. The wire is dead for this, so a
    # free pawn who wanders across it is safe; the live wire comes next.
    def builds(i):
        sk = (B.call("jawa/pawn_get", pawn=i).get("pawns") or [{}])[0].get("skills") or []
        return any(q.get("skill") == "Construction" and not q.get("disabled") for q in sk)
    free = [i for i in home if builds(i)]
    previous_hold_off = B.hold_off
    try:
        B.hold_off = True
        for i in free:
            B.probe("pawn:%d=tp:%d,%d" % (i, x + 8, z + 12))
            B.probe("pawn:%d=undraft" % i)
            B.call("jawa/pawn_need", pawn=i, action="need", need="Rest", level=1.0)
            B.call("jawa/pawn_need", pawn=i, action="need", need="Food", level=1.0)
        played, st1 = 0, st
        while free and played < 3000 and st1.get("cut", 0) >= 1:
            B.ticks(250)
            played += 250
            st1 = B.ap("restringstate:%d" % ia)
        ok = st1.get("cut") == 0 and st1.get("jobsDone", 0) > st.get("jobsDone", 0)
        why = None if ok else B.ap("restringwhy:%d" % ia)
        V.row(rows, "SC_restring_work_scheduler_takes_it", "UNMEASURED" if not free else ("PASS" if ok else "FAIL"), "MOD",
              {"freed": free, "played": played, "before": st, "after": st1, "why": why})
    finally:
        B.hold_off = previous_hold_off
        for p, pos in home.items():
            if pos:
                B.probe("pawn:%d=tp:%d,%d" % (p, pos[0], pos[1]))
            B.probe("pawn:%d=draft" % p)

    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x + 2, z + 5, x + 2, z + 7)), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x + 2, z + 8), faction="player", wipeExisting=False)
    B.ticks(3)
    _fill(B, (x, z + 6, 5, 5))
    B.ticks(3)

    # sc_shock_restring: the splicer on the job stands on the live wire of that cut, unharmed; an animal on the same cell is down
    B.ap("cut:%d,%d" % (ia, ib))
    B.ticks(3)
    B.ap("poll")
    from validation_aerial import anchors_by_pos
    f = anchors_by_pos(B.ap("census")).get((x + 2, z + 4)) or {}
    half = next((q for q in f.get("fallen") or [] if q.get("cutPartner", -1) != -1), None)
    if not half or not f.get("fallenLive"):
        V.row(rows, "SC_splicer_spared_bystander_shocked", "UNMEASURED", "SITE", f)
    else:
        tp = (int(half["tip"][0] // 1), int(half["tip"][1] // 1))
        # stood on the wire FIRST: the tp verb stops all jobs. The job goes to whoever is nearest the anchor, now that colonist.
        moved = bool(free) and B.probe("pawn:%d=tp:%d,%d" % (free[0], tp[0], tp[1])).get("success")
        j = B.ap("restringjob:%d" % ia)
        by = "".join(ch for ch in str(j.get("by")) if ch.isdigit())
        moved = moved and by == str(free[0])
        a = _wire_trial(B, tp, settle=8)
        pg = B.call("jawa/pawn_get", pawn=int(by)) if by else {}
        pawns = pg.get("pawns") or []
        seen = bool(pawns) and isinstance(pawns[0].get("hediffs"), list)   # a failed read is no health observed, not "spared"
        hed = pawns[0].get("hediffs") if seen else []
        spared = not any(h.get("def") == "RM_FallenWireShock" for h in hed)
        crossed = bool(moved)
        status = "UNMEASURED" if not (crossed and by and seen) or a.get("error") else ("PASS" if spared and a.get("shocked") else "FAIL")
        V.row(rows, "SC_splicer_spared_bystander_shocked", status, "MOD", {"job": j, "stoodOnWire": moved, "tip": tp, "bystander": a, "splicerHediffs": [h.get("def") for h in hed]})
        for _ in range(8):
            B.ticks(100)
            if B.ap("restringstate:%d" % ia).get("cut", 1) == 0:
                break
        for p, pos in home.items():
            if pos:
                B.probe("pawn:%d=tp:%d,%d" % (p, pos[0], pos[1]))
            B.probe("pawn:%d=draft" % p)


def ignition_control(B, tip, sweeps=12, stop_on_fire=False):
    """A missing fuel placement or fire observation measures no ignition control."""
    fires, observations = 0, []
    for _ in range(sweeps):
        fuel = B.call("rimworld/spawn_thing", defName="Filth_Fuel", stackCount=1, x=tip[0], z=tip[1])
        B.ticks(250)
        query = B.call("jawa/list_things", defName="Fire", rect="%d,%d,3,3" % (tip[0] - 1, tip[1] - 1), limit=5)
        seen = query.get("success") is True and isinstance(query.get("things"), list)
        count = len(query["things"]) if seen else None
        observations.append({"fuel": fuel.get("success") is True, "fires": count})
        if seen:
            fires = max(fires, count)
            if fires and stop_on_fire:
                break
    measured = bool(observations) and all(o["fuel"] and o["fires"] is not None for o in observations)
    return ("PASS" if fires == 0 else "FAIL") if measured else "UNMEASURED", {"fires": fires, "sweeps": len(observations), "observations": observations}


def dead_wire(B, V, rows):
    """sc_shock and sc_fuel_ignition's control: the same wire, its source empty. The switches stay on: only the power differs."""
    x, z = SC0
    _site(B, V)
    from validation_aerial import _wire_trial
    for k, v in (("shockReach", "All"), ("fallenWireIgnites", "True"), ("fallenWireKnockback", "0")):
        B.ap("set:%s=%s" % (k, v))
    batt = (x + 2, z + 8)
    _, _, live, tip = _span(B, V, (x + 2, z + 4), (x + 16, z + 4), batt)
    if not live or not tip:
        V.row(rows, "SC_dead_wire_shocks_nobody", "UNMEASURED", "SITE", {"live": live, "tip": tip})
        V.row(rows, "SC_dead_wire_lights_no_fuel", "UNMEASURED", "SITE", {"live": live, "tip": tip})
        B.ap("set:fallenWireKnockback=2")
        return
    B.ticks(250)
    hot = _wire_trial(B, tip)
    r = "%d,%d,%d,%d" % (batt[0] - 2, batt[1] - 2, 5, 5)
    for t in B.call("jawa/list_things", defName="Battery", rect=r, limit=5).get("things") or []:
        B.call("jawa/battery_set", thing=t.get("id") or t.get("thingId"), mode="setPct", value=0.0)
    B.ticks(260)
    B.ap("poll")
    cold = _wire_trial(B, tip)
    status = "UNMEASURED" if hot.get("error") or cold.get("error") else ("PASS" if hot.get("shocked") and cold.get("shocked") is False else "FAIL")
    V.row(rows, "SC_dead_wire_shocks_nobody", status, "MOD", {"live": hot, "dead": cold})
    B.call("jawa/destroy_batch", rects="%d,%d,1,1" % tip, categories="All")
    status, observed = ignition_control(B, tip)
    V.row(rows, "SC_dead_wire_lights_no_fuel", status, "HARNESS" if status == "UNMEASURED" else "MOD",
          dict(observed, note="live, M20c lights it; P(miss in 12) = 0.6%"))
    B.ap("set:fallenWireKnockback=2")


def _trial(B, cell):
    """A downed animal on `cell` (validation_aerial._wire_trial): {"shocked": bool, ...}, or {"error": ...} when it never ran."""
    from validation_aerial import _wire_trial
    return _wire_trial(B, cell)


def _verdict(trials, want):
    """PASS when every trial ran and read `want` shocked-ness; UNMEASURED HARNESS when one never ran."""
    if any("error" in t for t in trials):
        return "UNMEASURED", "HARNESS"
    return ("PASS" if all(t.get("shocked") is want for t in trials) else "FAIL"), "MOD"


def _cut_run(B, V, z, cut=True):
    """A battery-fed floor run on row z, west to east, x..x+12: cut at x+6 (live end x+5, dead end x+7, a lamp past the cut keeps
    the east half a real run) or, with cut=False, simply stopped at x+8 (its loose end live). -> the probe's ends by cell."""
    x = SC0[0]
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x, z, x + (12 if cut else 8), z)), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x, z + 1), faction="player", wipeExisting=False)
    if cut:
        B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x + 12, z + 1), faction="player", wipeExisting=False)
    B.ticks(3)
    _fill(B, (x - 2, z - 2, 18, 6))
    B.ticks(3)
    if cut:
        B.call("jawa/destroy_batch", rects="%d,%d,1,1" % (x + 6, z), categories="Building")
        B.ticks(2)
    B.probe("poll")
    B.ticks(8)                     # FloorEndShock rebuilds its contacts after the poll, on its next 4-tick check
    return _ends(_rect(B, x - 1, z - 3, 15, 7))


def fixer_verdict(fixer, other):
    """SC_floor_end_fixer_spared_other_builder_shocked from the two trials -> status. Each trial: {"onEnd": the colonist stood on the
    live end's cell, "job": his job's def, "target": the cell of the blueprint the job delivers to, "shocked": bool}. PASS when the one
    whose job targets the blueprint on the cut cell stood on the live end unharmed and the one whose job targets a blueprint elsewhere
    was shocked there. A trial that did not put the man on the cell with the job, or did not read his health, measures nothing."""
    def ran(t):
        return isinstance(t, dict) and t.get("onEnd") is True and bool(t.get("job")) and isinstance(t.get("shocked"), bool) and t.get("target")
    if not (ran(fixer) and ran(other)):
        return "UNMEASURED"
    return "PASS" if fixer["shocked"] is False and other["shocked"] is True else "FAIL"


def fixer_and_other_builder(B, V, end, cut, far):
    """The live floor end at `end` faces the destroyed cell `cut`. A conduit blueprint goes on `cut` and another on `far` (six cells
    off), steel beside each. A colonist is put on the end's cell and ordered to deliver steel to the blueprint on the cut cell (the
    job the game gives a constructor: HaulToContainer, the blueprint its target B): he is the fixer of THIS end and must not be shocked
    (FloorEndShock.FixingThisEnd). A second is put on the same cell with the same job to the far blueprint: a builder like him, of
    something else, and is shocked. Both are read over the ticks their order waits, before they have walked off the cell."""
    roster = B.probe("colonists")
    ids = [p["id"] for p in roster.get("pawns") or [] if isinstance(p, dict) and p.get("id") is not None]

    def hauls(i):
        sk = (B.call("jawa/pawn_get", pawn=i).get("pawns") or [{}])[0].get("skills") or []
        return any(q.get("skill") == "Construction" and not q.get("disabled") for q in sk)
    free = [i for i in ids if hauls(i)]
    if len(free) < 2:
        return "UNMEASURED", "SITE", {"why": "fewer than two colonists who can do Construction on this map", "roster": roster}
    home = {p["id"]: p.get("pos") for p in roster.get("pawns") or [] if isinstance(p, dict) and p.get("id") in free[:2]}
    placed = {}
    for name, c in (("cut", cut), ("far", far)):
        r = B.call("jawa/blueprint_place", **{"def": "PowerConduit", "x": c[0], "z": c[1], "faction": "Player"}) or {}
        placed[name] = {"cell": list(c), "id": (r.get("blueprint") or {}).get("id") or r.get("thingId") or r.get("id"),
                        "raw": {k: r.get(k) for k in ("success", "error", "message", "placementCheck")}}
    steel = {}
    for name, c in (("cut", (end[0], end[1] + 1)), ("far", (end[0], end[1] - 1))):
        r = B.call("rimworld/spawn_thing", defName="Steel", stackCount=5, x=c[0], z=c[1]) or {}
        # rimworld/spawn_thing names the stack "Thing_Steel123"; the job tool takes the game's own ThingID, "Steel123"
        steel[name] = str(r.get("thingId") or r.get("id") or (r.get("thing") or {}).get("id") or "").replace("Thing_", "", 1) or None
    B.probe("poll")
    B.ticks(8)
    if not (placed["cut"]["id"] and placed["far"]["id"] and steel["cut"] and steel["far"]):
        return "UNMEASURED", "HARNESS", {"why": "a blueprint or its steel was not placed (or its id not returned)", "placed": placed, "steel": steel}
    trials = {}
    previous_hold_off = getattr(B, "hold_off", False)
    try:
        B.hold_off = True
        for who, pid, name in (("fixer", free[0], "cut"), ("other", free[1], "far")):
            B.probe("pawn:%d=undraft" % pid)
            moved = B.probe("pawn:%d=tp:%d,%d" % (pid, end[0], end[1]))
            # the order is given with the game paused (the bridge holds it), then six ticks are played: one of the shock's 4-tick
            # checks falls inside them, the man one step at most off the cell he was put on
            j = B.call("jawa/ordered_job", pawnId=str(pid), jobDef="HaulToContainer", targetAId=str(steel[name]), targetBId=str(placed[name]["id"]),
                       count=1, waitTicks=0) or {}
            running = j.get("success") is True and j.get("nowRunningRequested") is True
            stop = None
            try:
                B.ticks(6)
            except Exception as ex:      # the tick governor stops the clock when a colonist goes down: here that is the shock itself
                stop = repr(ex)[:200]
            pg = (B.call("jawa/pawn_get", pawn=pid).get("pawns") or [{}])[0]
            hed = pg.get("hediffs")
            # stood up again before anything else ticks (the governor refuses to run a clock over a downed colonist)
            healed = B.call("jawa/pawn_health", pawn=str(pid), action="healAll", confirmDestructive=True) or {}
            trials[who] = {"pawn": pid, "onEnd": bool(moved.get("success")), "job": j.get("afterJobDef") if running else None,
                           "target": placed[name]["cell"], "accepted": j.get("success"),
                           "order": {k: j.get(k) for k in ("success", "accepted", "message", "afterJobDef", "nowRunningRequested")},
                           "shocked": ("RM_FallenWireShock" in [h.get("def") for h in hed]) if isinstance(hed, list) else None, "posAfter": pg.get("pos"),
                           "clockStopped": stop, "healed": healed.get("success")}
            B.probe("pawn:%d=tp:%d,%d" % (pid, end[0] - 3, end[1] + 4))      # off the end before the next man stands on it
    finally:
        B.hold_off = previous_hold_off
        for pid, pos in home.items():
            if pos:
                B.probe("pawn:%d=tp:%d,%d" % (pid, pos[0], pos[1]))
            B.probe("pawn:%d=draft" % pid)
    st = fixer_verdict(trials.get("fixer"), trials.get("other"))
    return st, ("MOD" if st != "UNMEASURED" else "HARNESS"), {"end": list(end), "blueprints": placed, "steel": steel, "trials": trials,
                                                                "meaning": "PASS = the man fixing this end stood on it unharmed; the man building elsewhere was shocked on it"}


def floor_end_shock(B, V, rows):
    """sc_floor_end_shock (leaves floor_end_shocks_crossers, inventory floor_end_shock): only the live end cell bites, every live end
    bites whatever the spark budget, the overhead-lines master does not gate it, and the constructor joining THIS end is spared.
    The crossers are downed animals put on the cell (no path to assert: the pawn is on the cell or the trial errs)."""
    x, z = SC0
    _site(B, V)
    B.ap("set:shockReach=All")
    B.ap("set:fallenWireKnockback=0")             # a thrown pawn would leave the cell the next trial reads
    ends = _cut_run(B, V, z)
    w, e = ends.get((x + 5, z)), ends.get((x + 7, z))
    if not (w and e and w.get("registryLive") is True and e.get("registryLive") is False):
        for r in ("SC_floor_end_live_shocks", "SC_floor_end_dead_spares", "SC_floor_end_cord_behind_spares", "SC_floor_end_bites_aerial_master_off"):
            V.row(rows, r, "UNMEASURED", "SITE", {"west": w, "east": e, "why": "the cut did not leave a live west end and a dead east end"})
    else:
        t = _trial(B, (x + 5, z))
        V.row(rows, "SC_floor_end_live_shocks", *_verdict([t], True), {"trial": t})
        t = _trial(B, (x + 7, z))
        V.row(rows, "SC_floor_end_dead_spares", *_verdict([t], False), {"trial": t})
        t = _trial(B, (x + 3, z))
        V.row(rows, "SC_floor_end_cord_behind_spares", *_verdict([t], False), {"trial": t, "cell": "two back from the live end"})
        B.ap("set:enabled=False")
        B.ticks(8)
        t = _trial(B, (x + 5, z))
        B.ap("set:enabled=True")
        V.row(rows, "SC_floor_end_bites_aerial_master_off", *_verdict([t], True), {"trial": t})
    # a run the player stopped laying: its loose end is live and bites the same way
    ends = _cut_run(B, V, z + 8, cut=False)
    loose = ends.get((x + 8, z + 8))
    if not (loose and loose.get("registryLive") is True):
        V.row(rows, "SC_floor_end_unfinished_run_bites", "UNMEASURED", "SITE", {"end": loose})
        V.row(rows, "SC_floor_end_every_end_over_spark_budget", "UNMEASURED", "SITE", {"end": loose})
    else:
        t = _trial(B, (x + 8, z + 8))
        V.row(rows, "SC_floor_end_unfinished_run_bites", *_verdict([t], True), {"trial": t})
        # two live ends, the spark budget at 1: both still bite (the shock reads every end, not the spark set)
        B.probe("set:maxSparkingEnds=1")
        B.ticks(8)
        ts = [_trial(B, (x + 5, z)), _trial(B, (x + 8, z + 8))]
        B.probe("set:maxSparkingEnds=24")
        V.row(rows, "SC_floor_end_every_end_over_spark_budget", *_verdict(ts, True), {"trials": ts})
    # the fixer: a colonist whose job delivers to the conduit blueprint on the destroyed cell, and one delivering to a blueprint elsewhere
    st, cause, detail = fixer_and_other_builder(B, V, (x + 5, z), (x + 6, z), (x + 6, z - 6))
    V.row(rows, "SC_floor_end_fixer_spared_other_builder_shocked", st, cause, detail)
    B.ap("set:fallenWireKnockback=2")


DECK_WANT = {"All": True, "OnlyDownedLines": True, "Off": False}   # "Off": the 0.3.0 switch off (it was the reach None)


def _set_shock(B, v):
    """One shock setting by its scene name: "Off" turns the plain switch off and leaves the reach as it is; a reach name
    ("All", "OnlyDownedLines") turns the switch on with that reach (0.3.0, bars shock_switch_plain and shock_reach_setting).
    Planted controls (the can-fail), from the environment: GSS_PLANT_SHOCK=ignored puts the switch straight back on (a switch that
    does nothing: the Off rows read FAIL); GSS_PLANT_SHOCK=dropreach resets the reach to All as the switch goes off (a switch that
    forgets the reach: SC_shock_switch_off_keeps_reach reads FAIL)."""
    import os
    plant = os.environ.get("GSS_PLANT_SHOCK") or ""
    if v == "Off":
        r = B.ap("set:shockOn=False")
        if plant == "ignored":
            r = B.ap("set:shockOn=True")
        elif plant == "dropreach":
            B.ap("set:shockReach=All")
        return r
    B.ap("set:shockOn=True")
    return B.ap("set:shockReach=%s" % v)


def _colonists(B):
    """id -> position of every colonist on the map (the probe's roster); {} when the roster cannot be read."""
    ro = B.probe("colonists") if hasattr(B, "probe") else {}
    return {p["id"]: p.get("pos") for p in (ro or {}).get("pawns") or [] if isinstance(p, dict) and p.get("id") is not None}


def _rescue(B, before):
    """The colonist a collapse trial spawned on the fallen deck is healed, walked off the wire and drafted beside the colony's own:
    left lying on a live cord he goes down again, and the tick governor then stops every later clock (first run of this row,
    2026-11-17: three trial colonists down, the next scene's 8 ticks refused)."""
    if not before:
        return
    hx, hz = next((p for p in before.values() if p), (5, 5))
    for k, pid in enumerate(sorted(set(_colonists(B)) - set(before))):
        B.call("jawa/pawn_health", pawn=str(pid), action="healAll", confirmDestructive=True)
        B.probe("pawn:%d=tp:%d,%d" % (pid, hx + 2 + k, hz + 2))
        B.probe("pawn:%d=draft" % pid)


def deck_verdict(seen):
    """SC_shock_reach_deck_cord_per_value from one collapse per value -> status. seen[value] = {"fell": the deck's live cord really
    fell (FlowWorks dropped its cords and the net split once), "shocked": the colonist standing on a fallen square carries the shock}.
    The cord a collapsed deck drops is a downed line: it bites under All and Only downed lines, never with the switch off. A value whose
    collapse did not drop a live cord measures nothing."""
    if set(seen) != set(DECK_WANT) or any(not isinstance(v, dict) or v.get("fell") is not True or not isinstance(v.get("shocked"), bool) for v in seen.values()):
        return "UNMEASURED"
    return "PASS" if all(seen[v]["shocked"] is w for v, w in DECK_WANT.items()) else "FAIL"


def deck_cord_per_value(B, V, run_collapse=None):
    """The FlowWorks half of sc_shock_reach, on tier gimmesomeslack_flowworks: FlowWorks' own lines_proof row COLLAPSE_CORD_SHOCKS_ONCE
    (a powered cord across a timber deck, the span collapsed by the production CollapseSpan, a colonist on a fallen square) run once
    per shock setting (each reach, and the switch off) on its own plot, read by its counters and the colonist's health, not by that row's own verdict (which
    expects a shock, the default). Without FlowWorks the row is UNMEASURED SITE with this driver named."""
    probe = B.call("jawa/flowworks_excavation_drive", x=2, z=2, deepenLevels=0, setBodyWaterM=-1) or {}
    if probe.get("success") is False or "error" in probe:
        return "UNMEASURED", "SITE", {"why": "FlowWorks is not loaded (jawa/flowworks_excavation_drive refused): run on tier gimmesomeslack_flowworks, "
                                             "`proof_all.py --live --skip-offline --only scenes`", "read": probe}
    if run_collapse is None:
        def run_collapse(origin):
            import json
            import os
            import sys
            import tempfile
            fw = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "FlowWorks", "northstar")
            if fw not in sys.path:
                sys.path.insert(0, fw)
            import lines_proof as LP
            out = os.path.join(tempfile.gettempdir(), "gss_deck_cord_%d_%d.json" % origin)
            LP.main([out, "--only", "COLLAPSE_CORD_SHOCKS_ONCE", "--origin", "%d,%d" % origin])
            with open(out, encoding="utf-8") as f:
                rws = json.load(f).get("rows") or []
            return next((r for r in rws if r.get("id") == "COLLAPSE_CORD_SHOCKS_ONCE"), None)
    seen, raw = {}, {}
    before = _colonists(B)
    try:
        for i, v in enumerate(DECK_WANT):
            _set_shock(B, v)
            B.ticks(8)
            r = run_collapse((150 + 25 * i, 120)) or {}
            _rescue(B, before)
            d = r.get("detail") if isinstance(r.get("detail"), dict) else {}
            raw[v] = {"status": r.get("status"), "class": r.get("class"), "detail": d}
            fell = (d.get("cordsDropped") or 0) >= 4 and d.get("liveFalls60") == 1 and (d.get("liveHalves") or 0) >= 1
            hed = d.get("hediffs")
            seen[v] = {"fell": bool(fell), "shocked": ("RM_FallenWireShock" in hed) if isinstance(hed, list) else None, "shocks": d.get("shocks")}
    finally:
        _set_shock(B, "All")
    st = deck_verdict(seen)
    return st, ("MOD" if st != "UNMEASURED" else "SITE"), {"seen": seen, "want": DECK_WANT, "collapseRows": raw}


def _shock_defaults(B, V, rows):
    tn = "RimMandrake.GimmeSomeSlack.Aerial.AerialSettings"
    got = B.call("jawa/mod_settings_field", typeName=tn, action="get", field="shockReach") or {}
    on0 = B.call("jawa/mod_settings_field", typeName=tn, action="get", field="shockOn") or {}
    V.row(rows, "SC_shock_reach_default_all", "PASS" if str(got.get("value")) == "All" else "FAIL" if got.get("value") else "UNMEASURED",
          "MOD" if got.get("value") else "HARNESS", {"read": got, "note": "read before any poke; a fresh settings file is a SITE fact"})
    V.row(rows, "SC_shock_switch_default_on", "PASS" if str(on0.get("value")) == "True" else "FAIL" if on0.get("value") is not None else "UNMEASURED",
          "MOD" if on0.get("value") is not None else "HARNESS", {"read": on0, "note": "read before any poke; a fresh settings file is a SITE fact"})


def shock_reach(B, V, rows, *, read_defaults=True):
    """sc_shock_reach (leaves shock_reach_setting, shock_switch_plain): the defaults are switch on, reach All; per setting, the floor
    end bites only under All, a live fallen wire under All and Only downed lines, nothing with the switch off; switched on again,
    the reach chosen before holds (read back and bitten); no restart between settings. The FlowWorks deck cord half runs on the
    gimmesomeslack_flowworks tier (FlowWorks' lines_proof collapse row, under each setting)."""
    x, z = SC0
    tn = "RimMandrake.GimmeSomeSlack.Aerial.AerialSettings"
    if read_defaults:
        _shock_defaults(B, V, rows)
    _site(B, V)
    B.ap("set:fallenWireKnockback=0")
    ends = _cut_run(B, V, z)
    _, _, live, tip = _span(B, V, (x + 2, z + 14), (x + 16, z + 14), (x + 2, z + 20))
    if not ((ends.get((x + 5, z)) or {}).get("registryLive") is True and live and tip):
        for rid in ("SC_shock_reach_three_values", "SC_shock_switch_off_keeps_reach"):
            V.row(rows, rid, "UNMEASURED", "SITE", {"floorEnd": ends.get((x + 5, z)), "wireLive": live, "tip": tip})
    else:
        def trials():
            tf, tw = _trial(B, (x + 5, z)), _trial(B, tip)
            return {"floorEnd": tf.get("shocked"), "fallenWire": tw.get("shocked")}, "error" not in tf and "error" not in tw
        want = {"All": (True, True), "OnlyDownedLines": (False, True), "Off": (False, False)}
        seen, ran = {}, True
        for v, (floor, wire) in want.items():   # Off follows OnlyDownedLines: the switch leaves that reach in place
            _set_shock(B, v)
            B.ticks(8)
            seen[v], r = trials()
            ran = ran and r
        ok = all(seen[v] == {"floorEnd": f, "fallenWire": w} for v, (f, w) in want.items())
        V.row(rows, "SC_shock_reach_three_values", ("PASS" if ok else "FAIL") if ran else "UNMEASURED", "MOD" if ran else "HARNESS",
              {"seen": seen, "want": {v: {"floorEnd": f, "fallenWire": w} for v, (f, w) in want.items()}})
        # on again with no reach poked: the reach chosen before the switch went off (Only downed lines) must hold
        B.ap("set:shockOn=True")
        B.ticks(8)
        back = B.call("jawa/mod_settings_field", typeName=tn, action="get", field="shockReach") or {}
        after, r = trials()
        held = str(back.get("value")) == "OnlyDownedLines" and after == {"floorEnd": False, "fallenWire": True}
        V.row(rows, "SC_shock_switch_off_keeps_reach", ("PASS" if held else "FAIL") if r and back.get("value") is not None else "UNMEASURED",
              "MOD" if r and back.get("value") is not None else "HARNESS",
              {"reachRead": back, "seen": after, "want": {"reach": "OnlyDownedLines", "floorEnd": False, "fallenWire": True}})
    _set_shock(B, "All")
    B.ap("set:fallenWireKnockback=2")
    st, cause, detail = deck_cord_per_value(B, V)
    V.row(rows, "SC_shock_reach_deck_cord_per_value", st, cause, detail)


UNDER_ROWS = ["SC_under_battery_dry", "SC_under_item_stack_dry", "SC_under_furniture_dry", "SC_under_junction_piece_dry", "SC_under_liquid_pit"]


def under_verdict(read, want_piece=False):
    """One cell of the probe's `under:x,z` read -> (status, cause, detail). PASS when a cord lies there (a junction piece, if
    `want_piece`) and every thing standing on the cell draws above it: the cord's altitude below the thing's, and, for a thing
    that writes no depth, its queue (the piece's for a junction) no later than the thing's. UNMEASURED SITE when the cell holds no cord or no thing; FAIL otherwise."""
    if not read or not read.get("success"):
        return "UNMEASURED", "HARNESS", {"read": read, "why": "the probe's under: verb gave no reading"}
    cord, things = read.get("cord") or {}, [t for t in read.get("things") or [] if t.get("def") != "PowerConduit"]
    have = cord.get("pieces", 0) > 0 if want_piece else cord.get("strands", 0) + cord.get("pieces", 0) > 0
    if not have or not things:
        return "UNMEASURED", "SITE", {"read": read, "why": "no %s on the cell, or nothing standing on it" % ("junction piece" if want_piece else "cord")}
    q = cord.get("pieceQueue") if want_piece else max(cord.get("strandQueue", -1), cord.get("pieceQueue", -1) if cord.get("pieces") else -1)
    # a thing that writes depth (a Cutout thing: a stack of steel, a table, a battery) hides the cord under it whichever is queued
    # first, the cord lying at the lower altitude: the queue clause is for things that write none (Transparent). In-game visit 1 failed
    # a junction piece queued 2901 under steel queued 2900 on the queues alone, while its own pictures (stackz, tablez, junctionz)
    # show the cord passing under the steel and the table: RIMMANDRAKE_RULE_SLACK_UNDER_CHECK_IGNORES_DEPTH_WRITE.
    over = [t for t in things if not (cord.get("altitude", 99) < t.get("altitude", -99)
                                      and (t.get("queue", -1) < 0 or q <= t["queue"] or t.get("depth") is True))]
    return ("FAIL" if over else "PASS"), "MOD", {"cord": cord, "things": things, "drawnUnderCord": [t["def"] for t in over]}


def pit_verdict(dry, wet, deep, under_battery, water_stubs):
    """SC_under_liquid_pit from its readings -> (status, detail). A cord on dry ground shows whole (seen 1). The same run on the floor
    of a pit under wadeable liquid (1 m) still lies there and shows through it, less than whole (seen < 1), and the battery standing
    on that floor draws above it (under_verdict). Under 2 m or more (FlowWorks' "deep water") no cord lies on the water at all: the
    run dives at the banks (two water stubs) as it does under vanilla deep water (a cord drawn across deep pit water was
    RIMMANDRAKE_BURY_GSS_CORDS_IN_FW_SUPERDEEP_PIT_WATER)."""
    def seen(r):
        return ((r or {}).get("cord") or {}).get("seen")

    def strands(r):
        return ((r or {}).get("cord") or {}).get("strands")
    d = {"seen": {"dry": seen(dry), "underLiquid": seen(wet)}, "strands": {"dry": strands(dry), "underLiquid": strands(wet), "underDeep": strands(deep)},
         "battery": under_battery, "waterStubs": water_stubs}
    if None in d["seen"].values() or None in d["strands"].values() or not isinstance(water_stubs, int) or not d["strands"]["dry"]:
        return "UNMEASURED", dict(d, why="a reading is missing, or no cord lies on the dry cell")
    if not d["strands"]["underLiquid"]:
        return "UNMEASURED", dict(d, why="no cord lies on the floor of the wadeable pit: the site did not stage the case (the pit read as deep, or the run went round)")
    ok = d["seen"]["dry"] == 1 and d["seen"]["underLiquid"] < 1 and under_battery == "PASS" and d["strands"]["underDeep"] == 0 and water_stubs >= 2
    return ("PASS" if ok else "FAIL"), d


def under_liquid_pit(B, V, at):
    """The pit half of sc_cords_under_items, on a tier with FlowWorks (gimmesomeslack_flowworks): a battery-fed run crosses two pits
    dug five levels down, the first filled 1 m (wadeable) with a battery standing on its floor on the run, the second 2 m (FlowWorks'
    "deep water (2 m or more)"); the probe's under: read at a dry cell, a cell of each pit and the pit battery's, and the census's
    water stubs. Two pits, three cells of ground between them: one body of liquid has one level. Without FlowWorks the row is
    UNMEASURED SITE with this driver named."""
    x, z = at
    probe = B.call("jawa/flowworks_excavation_drive", x=x + 3, z=z, deepenLevels=0, setBodyWaterM=-1) or {}
    if probe.get("success") is False or "error" in probe:
        return "UNMEASURED", "SITE", {"why": "FlowWorks is not loaded (jawa/flowworks_excavation_drive refused): run on tier gimmesomeslack_flowworks, "
                                             "`proof_all.py --live --skip-offline --only scenes`", "read": probe}
    stubs0 = ((B.probe("census") or {}).get("nodeTypes") or {}).get("stub_water", 0)
    shallow = [(x + i, z + j) for i in range(3, 6) for j in (-1, 0, 1)]
    deep = [(x + i, z + j) for i in range(9, 12) for j in (-1, 0, 1)]
    built = {"dug": 0}
    for c in shallow + deep:
        r = B.call("jawa/flowworks_excavation_drive", x=c[0], z=c[1], deepenLevels=5, setBodyWaterM=-1) or {}
        built["dug"] += 1 if r.get("success") is not False else 0
    built["pitBattery"] = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x + 4, z), faction="player", wipeExisting=False).get("placed")
    built["battery"] = B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x, z), faction="player", wipeExisting=False).get("placed")
    built["conduit"] = B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x, z, x + 14, z)), faction="player", wipeExisting=False).get("placed")
    B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x + 14, z + 1), faction="player", wipeExisting=False)
    fill = {"shallow": B.call("jawa/flowworks_excavation_drive", x=shallow[0][0], z=shallow[0][1], setBodyWaterM=1.0),
            "deep": B.call("jawa/flowworks_excavation_drive", x=deep[0][0], z=deep[0][1], setBodyWaterM=2.0)}
    B.ticks(3)
    _fill(B, (x - 1, z - 2, 17, 5))
    B.probe("rebuild")
    B.ticks(8)
    dry, wet, dp = (B.probe("under:%d,%d" % c) for c in ((x + 1, z), (x + 3, z), (x + 10, z)))
    bat = under_verdict(B.probe("under:%d,%d" % (x + 4, z)))
    stubs = ((B.probe("census") or {}).get("nodeTypes") or {}).get("stub_water", 0) - stubs0
    st, detail = pit_verdict(dry, wet, dp, bat[0], stubs)
    detail.update(built=built, cells={"dry": [x + 1, z], "underLiquid": [x + 3, z], "underDeep": [x + 10, z], "battery": [x + 4, z]},
                  fill={k: {q: (v or {}).get(q) for q in ("success", "error", "bodyWaterM", "waterM")} for k, v in fill.items()},
                  reads={"dry": dry, "underLiquid": wet, "underDeep": dp, "battery": bat[2]})
    return st, ("MOD" if st != "UNMEASURED" else "SITE"), detail


def cords_under_items(B, V, rows):
    """sc_cords_under_items (bar cords_draw_under_things): a battery-fed floor run with a battery standing on it, a stack of steel and a
    bed lying across it and a three-way junction with steel on the joint; at each such cell the probe's under: read must show the
    thing drawn above the cord (under_verdict). The pit half needs FlowWorks: on any other tier it is UNMEASURED with its driver."""
    # Stage 6 visit 1 (2026-11-16, SITE): a cord routes AROUND a table or a stack lying on a straight run (measured: no strand
    # under a 3x3 table on the run, and the stack on the run was missed in one of two lays), and build_batch refuses a battery
    # on a conduit cell (wipeExisting=false). So the battery goes down first, and the stack and the table each sit on a
    # conduit dead end, a cell the cord's end must reach: branch (x+3, z-1..z-3) ends under the stack, (x+8, z+1..z+3) under
    # the table centred one cell past its tip.
    x, z = SC0
    _site(B, V)
    run = _line(x, z, x + 12, z)
    built = {"battery": B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x, z), faction="player", wipeExisting=False).get("placed")}
    built["conduit"] = B.call("jawa/build_batch", ops=V.ops("PowerConduit", run + _line(x + 8, z + 1, x + 8, z + 3) + _line(x + 3, z - 3, x + 3, z - 1)),
                              faction="player", wipeExisting=False).get("placed")
    B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % (x + 12, z + 1), faction="player", wipeExisting=False)
    built["table"] = B.call("jawa/build_batch", ops="Table3x3c:%d,%d,0" % (x + 8, z + 4), stuff="WoodLog", faction="player",
                            wipeExisting=False).get("placed")
    B.call("rimworld/spawn_thing", defName="Steel", stackCount=75, x=x + 3, z=z - 3)
    B.call("rimworld/spawn_thing", defName="Steel", stackCount=40, x=x + 8, z=z)
    B.ticks(3)
    _fill(B, (x - 2, z - 5, 18, 12))
    B.probe("rebuild")
    B.ticks(8)
    for rid, cell, piece in (("SC_under_battery_dry", (x, z), False), ("SC_under_item_stack_dry", (x + 3, z - 3), False),
                             ("SC_under_furniture_dry", (x + 8, z + 3), False), ("SC_under_junction_piece_dry", (x + 8, z), True)):
        st, cause, detail = under_verdict(B.probe("under:%d,%d" % cell), want_piece=piece)
        detail["cell"] = list(cell)
        detail["built"] = built
        V.row(rows, rid, st, cause, detail)
    st, cause, detail = under_liquid_pit(B, V, (x + 16, z - 3))
    V.row(rows, "SC_under_liquid_pit", st, cause, detail)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")


def end_kind_and_slope(B, V, rows):
    """RIMMANDRAKE_FIX_SLACK_CORD_ENDS_OWNER_CAUGHT_TWO (owner, live look 2026-11-16 ~5:46 AM PST): "both a hanging out sparking end as well
    as the wire plugging into the same point on the wall. That's not ok" and "wires coming out of a junction box not honoring the "preserve
    the right slope" rule". One powered network: a run through a wall, a live run and a dead run each ENDING inside a wall, a power switch
    with three cords coming at it from bends, a + box and a T box; the probe's "endkind:" runs the offline instrument (Core/CordEndAudit,
    SelfTest/CordEndKindChecks) on the live pieces. Rows: SC_cord_end_one_kind, SC_box_stub_slope."""
    x, z = SC0
    _site(B, V)
    walls = (_line(x + 20, z + 4, x + 20, z + 10) + _line(x + 6, z, x + 14, z) + _line(x + 37, z + 1, x + 37, z + 5))
    B.call("jawa/build_batch", ops=V.ops("Wall", walls), stuff="Steel", faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="Battery:%d,%d,0;Battery:%d,%d,0" % (x + 2, z + 7, x + 43, z + 2), faction="player", wipeExisting=False)
    B.call("jawa/build_batch", ops="PowerSwitch:%d,%d,0" % (x + 44, z + 10), faction="player", wipeExisting=False)
    runs = (_line(x + 3, z + 7, x + 22, z + 7)                                   # east through the wall at x+20 (a through entry)
            + _line(x + 10, z + 1, x + 10, z + 6) + [(x + 10, z)]                 # south, ENDING inside the wall at z (live)
            + _line(x + 30, z + 3, x + 37, z + 3)                                 # no battery, ENDING inside the wall at x+37 (dead)
            + _line(x + 43, z + 4, x + 43, z + 10)                                # the switch's west stub, from the battery (1x2 at z+2)
            + _line(x + 45, z + 10, x + 47, z + 10) + _line(x + 47, z + 11, x + 47, z + 14)   # its east stub, then a bend
            + _line(x + 44, z + 11, x + 44, z + 13) + _line(x + 41, z + 13, x + 43, z + 13)   # its north stub, then a bend
            + _line(x + 50, z + 20, x + 58, z + 20) + _line(x + 54, z + 16, x + 54, z + 24)   # a + box at (x+54, z+20)
            + _line(x + 50, z + 30, x + 58, z + 30) + _line(x + 54, z + 26, x + 54, z + 29)   # a T box at (x+54, z+30)
            + [(x + 22, z + 8), (x + 22, z + 9), (x + 23, z + 9), (x + 24, z + 9)]   # on inside the wall, round a bend
            + _line(x + 48, z + 14, x + 50, z + 14) + _line(x + 50, z + 15, x + 50, z + 20)   # the switch's east run feeds the + box
            + _line(x + 58, z + 21, x + 58, z + 30))                              # and the + box feeds the T box
    B.call("jawa/build_batch", ops=V.ops("PowerConduit", sorted(set(runs))), faction="player", wipeExisting=False)
    B.ticks(3)
    _fill(B, (x, z, 50, 12))
    B.ticks(3)
    B.probe("poll")
    B.probe("rebuild")
    r = B.probe("endkind:%d,%d,%d,%d" % (x - 1, z - 2, 62, 36))
    ends_ok = bool(r.get("success")) and (r.get("ends") or 0) >= 6 and r.get("both") == 0 and r.get("fitSparks") == 0 and r.get("none") == 0 \
        and r.get("wallTerminalsLoose") == 0 and r.get("terminalsFitted") == 0 and r.get("stubsLoose") == 0
    V.row(rows, "SC_cord_end_one_kind", "PASS" if ends_ok else "FAIL", "MOD",
          {k: r.get(k) for k in ("ends", "both", "fitSparks", "none", "terminalsFitted", "wallTerminalsLoose", "stubsLoose", "bad", "error")})
    slope_ok = bool(r.get("success")) and (r.get("taken") or 0) >= 10 and r.get("offLine") == 0 and r.get("offSlope") == 0 \
        and r.get("short") == 0 and r.get("empty") == 0
    V.row(rows, "SC_box_stub_slope", "PASS" if slope_ok else "FAIL", "MOD",
          {k: r.get(k) for k in ("arms", "taken", "offLine", "offSlope", "short", "empty", "emptyAllowed", "worstDeg", "worstPos", "bad", "error")})


def run(B, V, rows):
    _shock_defaults(B, V, rows)
    slack_and_shapes(B, V, rows)
    doorway(B, V, rows)
    cut_ends(B, V, rows)
    joints(B, V, rows)
    restring(B, V, rows)
    dead_wire(B, V, rows)
    floor_end_shock(B, V, rows)
    shock_reach(B, V, rows, read_defaults=False)
    cords_under_items(B, V, rows)
    end_kind_and_slope(B, V, rows)
    B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
    time.sleep(0.2)


def statics_new_game(B, V, rows):
    """sc_statics_new_game, the last thing a run does because it ends the map: the session tables hold a pick, a second game starts, and they
    are empty. The filled read before it is the control: an empty table before the second game measures nothing."""
    x, z = SC0
    B.ap("cplace:PowerConduit:Industrial:%d,%d:god" % (x, z))
    before = B.probe("statics")
    B.call("rimworld/go_to_main_menu")
    B.call("rimworld/start_debug_game_ready", readiness="mapData", pauseIfNeeded=True, timeoutMs=280000)
    from await_lifecycle import await_lifecycle
    lc = await_lifecycle(B.call, "map_ready", 240, poll_s=0.5)
    if not lc.ok:
        V.row(rows, "SC_statics_clear_between_games", "UNMEASURED", "HARNESS", lc.reason)
        return
    after = B.probe("statics")
    if not before.get("conduitPick"):
        V.row(rows, "SC_statics_clear_between_games", "UNMEASURED", "HARNESS", {"before": before, "meaning": "the pick never filled"})
    else:
        ok = after.get("resets", 0) > before.get("resets", 0) and not after.get("conduitPick") and after.get("taps") == 0 and after.get("skipReseed") is False
        V.row(rows, "SC_statics_clear_between_games", "PASS" if ok else "FAIL", "MOD", {"before": before, "after": after})


# ---------------------------------------------------------------- 0.1.1 PATCH live halves (his walk of 2026-11-20; UNRUN until Stage 6)
SWITCH_OFF_ROWS = ["SC_switch_off_cords_connected", "SC_switch_off_on_differs_only_in_power"]
POLE_ICON_ROWS = ["SC_pole_icons_main_thread_log", "SC_pole_icons_loaded"]
POLE_SOUTH_ROWS = ["SC_pole_prints_on_common_layer", "SC_pole_south_of_tree_shot"]
SWEEP_TICKS = 260   # the aerial map component's sweep (roof, owner, watchdog) runs once every 250 ticks; 10 spare
NO_ROOF_ROWS = ["SC_roof_designator_refuses_pole_cell", "SC_auto_roof_skips_pole_cell", "SC_forced_roof_still_cuts_spans"]


def switch_off_ends(B, V, rows):
    """sc_switch_off_ends (bar switch_off_cords_stay_connected; row 1): battery, conduit, an in-line power switch, conduit, a lamp. With the switch
    flicked off, no strand end within 1.5 cells of the switch (GSS probe ends:), and endkind: over the site finds no cut end there; the strands
    at the switch are the same pieces on and off. Rows: SWITCH_OFF_ROWS."""
    x, z = SC0
    sw = (x + 10, z + 5)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % (x + 2, z + 4), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="PowerSwitch:%d,%d,0" % sw, faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="StandingLamp:%d,%d" % (x + 18, z + 6), faction="player", wipeExisting=False)
        run = _line(x + 3, z + 5, x + 9, z + 5) + _line(x + 11, z + 5, x + 18, z + 5)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", run), faction="player", wipeExisting=False)
        B.ticks(3)
        _fill(B, (x, z, 20, 10))
    if not standing.stand(B, V, rows, "switch_off_ends", stage):
        return
    near = "%d.5,%d.5,1.5" % sw

    def read():
        B.ticks(3)
        B.probe("poll")
        B.probe("rebuild")
        e = B.probe("ends:" + near)
        k = B.probe("endkind:%d,%d,%d,%d" % (x - 1, z - 1, 22, 12))
        return e, k
    on_e, on_k = read()
    fl = B.probe("flick:%d,%d=off" % sw)
    off_e, off_k = read()
    B.probe("flick:%d,%d=on" % sw)
    if not fl.get("success") or fl.get("on") is not False:
        V.row(rows, "SC_switch_off_cords_connected", "UNMEASURED", "HARNESS", {"flick": fl})
        V.row(rows, "SC_switch_off_on_differs_only_in_power", "UNMEASURED", "HARNESS", {"flick": fl})
        return
    at_switch = [r for r in off_e.get("rows") or []]
    cut = [r for r in at_switch if r.get("a") and r.get("b")]   # every strand end near the switch, both tips listed
    ok = bool(off_e.get("success")) and bool(off_k.get("success")) and off_k.get("both") == 0 and off_k.get("none") == 0 \
        and len(cut) >= 2 and (off_k.get("ends") or 0) == (on_k.get("ends") or 0)
    V.row(rows, "SC_switch_off_cords_connected", "PASS" if ok else "FAIL", "MOD",
          {"near": near, "stranded_tips_near": len(cut), "endsOn": on_k.get("ends"), "endsOff": off_k.get("ends"),
           "both": off_k.get("both"), "none": off_k.get("none"), "bad": off_k.get("bad")})
    same = sorted(r.get("piece") for r in on_e.get("rows") or []) == sorted(r.get("piece") for r in at_switch)
    V.row(rows, "SC_switch_off_on_differs_only_in_power", "PASS" if same else "FAIL", "MOD",
          {"on": sorted(r.get("piece") for r in on_e.get("rows") or []), "off": sorted(r.get("piece") for r in at_switch)})


SWITCH_LIGHT_ROWS = ["SC_switch_light_dark_unpowered", "SC_switch_light_green_closed_powered", "SC_switch_light_red_open_powered",
                     "SC_switch_light_dark_after_power_lost", "SC_switch_light_red_far_side", "SC_switch_light_setting_off_dark"]


def switch_light(B, V, rows):
    """sc_switch_light (bar switch_light_reads_state; RIMMANDRAKE_LIGHT_SLACK_SWITCH_GREEN_RED_DARK_WHEN_UNPOWERED): battery W, conduit, an in-line
    power switch, conduit, battery E; both batteries start empty. The GSS probe switchlights reads the switch's lamp as the mod's rule reads it
    from the live map (SwitchLightDraw.LampOf); battery:x,z=full|empty brings power and takes it away. Steps: empty -> dark; W full, closed ->
    green; flick open -> red (power on the W side); W empty while open -> dark; E full, W empty, open -> red (the far side); setting
    switchLight off -> dark, then restored. Rows: SWITCH_LIGHT_ROWS."""
    x, z = SC0
    sw = (x + 10, z + 5)
    bw, be = (x + 2, z + 4), (x + 19, z + 4)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % bw, faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % be, faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="PowerSwitch:%d,%d,0" % sw, faction="player", wipeExisting=False)
        run = _line(x + 3, z + 5, x + 9, z + 5) + _line(x + 11, z + 5, x + 18, z + 5)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", run), faction="player", wipeExisting=False)
        B.ticks(3)
    if not standing.stand(B, V, rows, "switch_light", stage):
        return

    def bat(at, how):
        return B.probe("battery:%d,%d=%s" % (at[0], at[1], how))

    def lamp():
        B.ticks(3)       # a flick or a battery change rebuilds the nets on the next tick (PowerNetManager)
        r = B.probe("switchlights")
        mine = [s for s in r.get("switches") or [] if s.get("pos") == [sw[0], sw[1]]]
        return (mine[0] if mine else {}), r

    def step(row, want, detail):
        got, r = lamp()
        if not r.get("success") or not got:
            V.row(rows, row, "UNMEASURED", "HARNESS", {"read": r, "switch": sw, **detail})
        else:
            V.row(rows, row, "PASS" if got.get("lamp") == want else "FAIL", "MOD", {"lamp": got, "want": want, "setting": r.get("setting"), **detail})
        return got

    b0 = [bat(bw, "empty"), bat(be, "empty")]
    B.probe("flick:%d,%d=on" % sw)
    step("SC_switch_light_dark_unpowered", "Dark", {"batteries": b0})
    step("SC_switch_light_green_closed_powered", "Green", {"west": bat(bw, "full")})
    fl = B.probe("flick:%d,%d=off" % sw)
    step("SC_switch_light_red_open_powered", "Red", {"flick": fl})
    step("SC_switch_light_dark_after_power_lost", "Dark", {"west": bat(bw, "empty")})
    step("SC_switch_light_red_far_side", "Red", {"east": bat(be, "full")})
    B.probe("flick:%d,%d=on" % sw)
    s_off = B.probe("set:switchLight=false")
    try:
        step("SC_switch_light_setting_off_dark", "Dark", {"set": s_off})
    finally:
        B.probe("set:switchLight=true")


def pole_icons_loaded(B, V, rows, player_log):
    """sc_pole_icons_loaded (bar pole_buttons_show_icons; row 9): after a cold load Player.log holds no 'Tried to get a resource ... from a different
    thread' line for UI/Commands/TryReconnect, UI/Designators/Cancel or a Gimme Some Slack path, and AerialProbe icons reads both button icons
    non-null. Run it on the first map after a cold load (the log line is written at load). Rows: POLE_ICON_ROWS."""
    try:
        txt = open(player_log, "r", encoding="utf-8", errors="replace").read()
    except OSError as ex:
        V.row(rows, "SC_pole_icons_main_thread_log", "UNMEASURED", "HARNESS", {"log": player_log, "error": repr(ex)})
        txt = None
    if txt is not None:
        bad = [l for l in txt.splitlines() if "from a different thread" in l and
               ("UI/Commands/TryReconnect" in l or "UI/Designators/Cancel" in l or "GimmeSomeSlack" in l)]
        loaded = "GimmeSomeSlack" in txt
        V.row(rows, "SC_pole_icons_main_thread_log", "UNMEASURED" if not loaded else ("PASS" if not bad else "FAIL"),
              "HARNESS" if not loaded else "MOD", {"log": player_log, "lines": bad[:4], "modInLog": loaded})
    x, z = SC0

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops="RM_AerialMast:%d,%d" % (x + 4, z + 4), faction="player", wipeExisting=False)
        B.ticks(2)
    if not standing.stand(B, V, rows, "pole_icons", stage):
        return
    r = B.ap("icons")
    ok = bool(r.get("success")) and r.get("link") is True and r.get("unlink") is True
    V.row(rows, "SC_pole_icons_loaded", "PASS" if ok else "FAIL", "MOD", r)


def pole_south_of_tree(B, V, rows, log):
    """sc_pole_south_of_tree (bar poles_draw_in_front_when_south; row 13): a mast with a grown tree one cell north and another mast with one
    a cell south. The mast prints on the common layer (AerialProbe drawlayer: BuildingOnTop), and a capture at play zoom is kept for the judge:
    the first mast drawn over the northern tree's trunk, the second behind the southern tree's canopy. Rows: POLE_SOUTH_ROWS."""
    x, z = SC0
    m1, m2 = (x + 6, z + 4), (x + 14, z + 6)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops="RM_AerialMast:%d,%d;RM_AerialMast:%d,%d" % (m1 + m2), faction="player", wipeExisting=False)
        B.call("jawa/set_plants", ops="Plant_TreeOak:%d,%d,1,1;Plant_TreeOak:%d,%d,1,1" % (m1[0], m1[1] + 1, m2[0], m2[1] - 1), growth=1.0, density=1.0)
        B.ticks(2)
    if not standing.stand(B, V, rows, "pole_south_of_tree", stage):
        return
    lay = [B.ap("drawlayer:%d,%d" % m) for m in (m1, m2)]
    ok = all(r.get("success") and r.get("layer") == "BuildingOnTop" for r in lay)
    V.row(rows, "SC_pole_prints_on_common_layer", "PASS" if ok else "FAIL", "MOD", {"reads": lay})
    V.frame_fit(B, (x, z, 20, 12))
    dst = V.shot(B, "sc_pole_south_of_tree", (x + 3, z + 2, 15, 10), log)
    V.row(rows, "SC_pole_south_of_tree_shot", "UNMEASURED", "LOOK",
          {"shot": dst, "judge": "mast at %s in front of the tree north of it; mast at %s behind the tree south of it" % (m1, m2)})


def no_roof_over_pole(B, V, rows):
    """sc_no_roof_over_pole (bar no_roof_over_pole; row 14): a mast inside a closed steel room. The build-roof designator refuses the mast's cell
    with a reason naming the pole (AerialProbe roofgate:), the build-roof area write auto-roof makes is refused there (roofpaint:), every other
    room cell takes the area, and a roof forced over the cell (jawa/set_roof_batch, as a debug action) still cuts the mast's span (Roofed).
    Rows: NO_ROOF_ROWS."""
    x, z = SC0
    room = (x + 4, z + 2, x + 12, z + 9)
    mast, out = (x + 8, z + 5), (x + 20, z + 5)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops=V.ops("Wall", V.perimeter(*room)), stuff="Steel", faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="RM_AerialMast:%d,%d;RM_AerialMast:%d,%d" % (mast + out), faction="player", wipeExisting=False)
        B.ticks(3)
    if not standing.stand(B, V, rows, "no_roof_over_pole", stage):
        return
    g = B.ap("roofgate:%d,%d" % mast)
    named = bool(g.get("mast")) and g.get("mast", "").lower() in (g.get("reason") or "").lower()
    V.row(rows, "SC_roof_designator_refuses_pole_cell", "PASS" if g.get("success") and g.get("accepted") is False and named else "FAIL", "MOD", g)
    p = B.ap("roofpaint:%d,%d" % mast)
    q = B.ap("roofpaint:%d,%d" % (mast[0] + 1, mast[1]))
    ok = p.get("success") and p.get("buildRoof") is False and q.get("success") and q.get("buildRoof") is True
    V.row(rows, "SC_auto_roof_skips_pole_cell", "PASS" if ok else "FAIL", "MOD", {"poleCell": p, "neighbour": q})
    c0 = B.ap("census")
    B.call("jawa/set_roof_batch", ops="RoofConstructed:%d,%d,1,1" % mast)
    B.ticks(2)
    roofed = B.ap("roofgate:%d,%d" % mast).get("roofed")     # the forced roof is read back, never assumed
    # the cut is the mod's roof sweep (RM_MapComponent_Aerial.RoofSweep), once every 250 ticks: the read waits one whole
    # cycle. Visit 1 of 0.1.1 (2026-11-20): read 3 ticks after the roof, the span still stood Up and the row read FAIL
    # (class HARNESS: the sweep had not come round yet).
    B.ticks(SWEEP_TICKS)
    c1 = B.ap("census")
    def links(c):
        return [l for a in c.get("anchors") or [] for l in a.get("links") or []]
    up0 = sum(l.get("state") == "Up" for l in links(c0))
    cut1 = [l for l in links(c1) if l.get("state") != "Up"]
    V.row(rows, "SC_forced_roof_still_cuts_spans",
          "UNMEASURED" if up0 == 0 or roofed is not True else ("PASS" if cut1 else "FAIL"),
          "SITE" if up0 == 0 or roofed is not True else "MOD",
          {"upBefore": up0, "roofedAfterForce": roofed, "ticksWaited": SWEEP_TICKS + 2, "afterForcedRoof": cut1[:4]})
    B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % SITE)


# ---- 0.2.0 MINOR live halves (opened 2026-11-23). Each builds its own site on the gimmesomeslack tier and reads it with the
# cstyles / clookicons probes; UNRUN until Stage 6:
#   python.exe src\RimMandrake\GimmeSomeSlack\validation.py --scene scene_restyle_whole_line   (and the two others)
RESTYLE_LINE_ROWS = ["SC_restyle_line_staged", "SC_restyle_whole_line_from_pole", "SC_restyle_whole_line_from_switch",
                     "SC_restyle_whole_line_from_bracket", "SC_restyle_whole_line_from_cord", "SC_restyle_cut_span_ends_line"]
LOOK_ICON_ROWS = ["SC_look_icons_build_menu", "SC_look_icons_restyle_menus", "SC_look_icons_same_picture", "SC_look_icons_shot"]
WALL_LAMP_STAGE_ROWS = ["SC_wall_lamp_draws_each_look", "SC_wall_lamp_every_facing", "SC_wall_lamp_points_out",
                        "SC_wall_lamp_each_look_each_facing"]
WALL_LAMP_FINISH_ROWS = ["SC_wall_lamp_follows_line_restyle", "SC_wall_lamp_master_off_vanilla", "SC_wall_lamp_shot"]
WALL_LAMP_ROWS = WALL_LAMP_STAGE_ROWS + WALL_LAMP_FINISH_ROWS
LOOK_NAMES = ("Scrapper", "Industrial", "Modern", "Futuristic")


def _styles(B, rect):
    r = B.ap("cstyles:%d,%d,%d,%d" % rect)
    return r, {(m["x"], m["z"]): m for m in r.get("members") or []}, {(l["x"], l["z"]): l for l in r.get("lamps") or []}


def line_look_verdict(members, lamps, want, cells):
    """-> the members at `cells` (and every lamp in `lamps`, cells or None = all) not wearing `want`; [] = all do."""
    bad = [("member", c, (members.get(c) or {}).get("look")) for c in cells if (members.get(c) or {}).get("look") != want]
    bad += [("lamp", c, l.get("look")) for c, l in lamps.items() if l.get("look") != want]
    return bad


def restyle_whole_line(B, V, rows):
    """sc_restyle_whole_line (bar restyle_whole_line): leg A = floor cord, a power switch in it, cord, a pole; an overhead span to a far
    pole; leg B = cord to a wall bracket on a wall; a standing lamp hooked to leg A. Every piece is set Industrial one by one
    (crestyleone, "This item"). Then All connected (crestyle, RestyleRun: the gizmo's own call) from the far pole, the switch, the
    bracket and a cord must each repaint every piece and the lamp; the span cut, All connected on leg B leaves leg A as it was.
    The FlowWorks half ("a FlowWorks item keeps its own look") is decided offline (T_LINE_RESTYLE_OFFLINE). Rows: RESTYLE_LINE_ROWS."""
    x, z = SC0
    leg_a = _line(x + 2, z + 4, x + 8, z + 4) + _line(x + 10, z + 4, x + 12, z + 4)
    sw, ma, mb, br = (x + 9, z + 4), (x + 13, z + 4), (x + 22, z + 4), (x + 27, z + 4)
    leg_b = _line(x + 23, z + 4, x + 26, z + 4)
    lamp = (x + 5, z + 5)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops=V.ops("Wall", [(br[0], br[1] + 1)]), stuff="Steel", faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", leg_a + leg_b), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="PowerSwitch:%d,%d,0;RM_AerialMast:%d,%d;RM_AerialMast:%d,%d;RM_AerialWallBracket:%d,%d,0" % (sw + ma + mb + br),
               faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        B.ap("cplace:StandingLamp:Industrial:%d,%d:god" % lamp)
        B.ticks(3)
    if not standing.stand(B, V, rows, "restyle_whole_line", stage):
        return
    rect = (x, z, 32, 10)
    r0, mem, _ = _styles(B, rect)
    ids = {c: m.get("id") for c, m in mem.items()}
    link = B.ap("link:%d,%d" % (ids[ma], ids[mb])) if ids.get(ma) and ids.get(mb) else {"success": False, "error": "a mast is missing"}
    # the new anchors link themselves to whatever is in range (the mod's auto-link): the first pole's own wire to the bracket is taken down, so
    # the poles' span is the one thing joining the legs (in-game visit 1 of 0.2.0: the cut left that second wire, and the line was still one)
    B.ap("unlink:%d,%d" % (ids.get(ma) or -1, ids.get(br) or -1))
    B.ap("cprocess")
    cells_a, cells_b = leg_a + [sw, ma], leg_b + [mb, br]
    for c in cells_a + cells_b:
        B.ap("crestyleone:%d,%d:Industrial" % c)
    B.ap("cprocess")
    B.ticks(2)
    _, mem, lamps = _styles(B, rect)
    staged = line_look_verdict(mem, lamps, "Industrial", cells_a + cells_b)
    # the site is staged when every piece stands in Industrial with the span linked; whether the mod makes ONE run of it is the
    # verdict below, never a site check (a flood that stops at the pole must read FAIL, not UNMEASURED: selftest_gss_look_scenes.py)
    one_run = len({(mem.get(c) or {}).get("run") for c in cells_a + cells_b}) == 1
    ok_stage = not staged and bool(link.get("success")) and len(lamps) == 1
    V.row(rows, "SC_restyle_line_staged", "PASS" if ok_stage else "UNMEASURED", "SITE",
          {"notIndustrial": staged[:6], "link": link, "oneRunByTheMod": one_run, "lamps": len(lamps), "first": r0.get("error")})
    for row, at, look in (("SC_restyle_whole_line_from_pole", mb, "Futuristic"), ("SC_restyle_whole_line_from_switch", sw, "Modern"),
                          ("SC_restyle_whole_line_from_bracket", br, "Scrapper"), ("SC_restyle_whole_line_from_cord", leg_a[0], "Industrial")):
        rr = B.ap("crestyle:%d,%d:%s" % (at[0], at[1], look))
        B.ap("cprocess")
        B.ticks(2)
        _, mem, lamps = _styles(B, rect)
        bad = line_look_verdict(mem, lamps, look, cells_a + cells_b)
        V.row(rows, row, "UNMEASURED" if not ok_stage or not rr.get("success") else ("PASS" if not bad else "FAIL"),
              "SITE" if not ok_stage else "HARNESS" if not rr.get("success") else "MOD",
              {"from": at, "look": look, "restyle": rr, "wrong": bad[:8]})
    # the cut: leg B restyled alone, leg A (and its lamp) keep Industrial
    cut = B.ap("cut:%d,%d" % (ids.get(ma) or -1, ids.get(mb) or -1))
    B.ticks(3)
    rr = B.ap("crestyle:%d,%d:Modern" % leg_b[1])
    B.ap("cprocess")
    B.ticks(2)
    _, mem, lamps = _styles(B, rect)
    bad = line_look_verdict(mem, {}, "Modern", cells_b) + line_look_verdict(mem, lamps, "Industrial", cells_a)
    # the site: the first pole holds no wire still up (read back, never assumed)
    up_left = [l for a in B.ap("census").get("anchors") or [] if a.get("id") == ids.get(ma) for l in a.get("links") or [] if l.get("state") == "Up"]
    cut_ok = bool(cut.get("done")) and not up_left
    V.row(rows, "SC_restyle_cut_span_ends_line", "UNMEASURED" if not (ok_stage and cut_ok and rr.get("success")) else ("PASS" if not bad else "FAIL"),
          "SITE" if not (ok_stage and cut_ok) else "HARNESS" if not rr.get("success") else "MOD", {"cut": cut, "stillUp": up_left, "restyle": rr, "wrong": bad[:8]})


def look_icon_verdict(menus):
    """menus: {piece: clookicons reply}. -> (build faults, restyle faults, looks drawn with more than one picture, entries read)."""
    build, restyle, pics, n = [], [], {}, 0
    for piece, r in menus.items():
        for e in r.get("entries") or []:
            n += 1
            if e.get("label") == "Match its cable run":
                continue
            bad = (piece, e.get("menu"), e.get("label"), e.get("icon"))
            if not e.get("look") or not e.get("lookIcon"):
                (build if e.get("menu") == "build" else restyle).append(bad)
            if e.get("look"):
                pics.setdefault(e["look"], set()).add(e.get("icon"))
    return build, restyle, {k: sorted(v, key=str) for k, v in pics.items() if len(v) != 1}, n


def look_menu_icons(B, V, rows, log):
    """sc_look_menu_icons (bar look_menu_icons): a cord with a switch in it, a pole beside it, a standing lamp and a wall lamp on it. The
    clookicons probe reads every entry of each piece's build menu and Restyle menus, the icon texture each option carries and whether it
    is the look icon (UI/Looks/<Look>) of the look its label names. The All connected menu is opened on screen and captured for the judge.
    Rows: LOOK_ICON_ROWS."""
    x, z = SC0
    cord = _line(x + 2, z + 4, x + 6, z + 4) + _line(x + 8, z + 4, x + 12, z + 4)
    sw, mast, lamp, wl = (x + 7, z + 4), (x + 13, z + 4), (x + 4, z + 5), (x + 10, z + 5)

    def stage():
        _site(B, V)
        B.call("jawa/build_batch", ops=V.ops("Wall", [(wl[0], wl[1] + 1)]), stuff="Steel", faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", cord) + ";PowerSwitch:%d,%d,0;RM_AerialMast:%d,%d" % (sw + mast),
               faction="player", wipeExisting=False)
        B.call("jawa/map_commit")
        B.ap("cplace:StandingLamp:Modern:%d,%d:god" % lamp)
        B.ap("cplace:WallLamp:Industrial:%d,%d:god" % wl)
        B.ticks(3)
    if not standing.stand(B, V, rows, "look_menu_icons", stage):
        return
    menus = {name: B.ap("clookicons:%d,%d" % at) for name, at in (("cord", cord[0]), ("switch", sw), ("pole", mast),
                                                                    ("standing lamp", lamp), ("wall lamp", wl))}
    blind = [k for k, r in menus.items() if not r.get("success")]
    build, restyle, multi, n = look_icon_verdict(menus)
    st = "UNMEASURED" if blind or n == 0 else None
    V.row(rows, "SC_look_icons_build_menu", st or ("PASS" if not build else "FAIL"), "HARNESS" if st else "MOD",
          {"entries": n, "wrong": build[:8], "blind": blind})
    V.row(rows, "SC_look_icons_restyle_menus", st or ("PASS" if not restyle else "FAIL"), "HARNESS" if st else "MOD",
          {"wrong": restyle[:8], "blind": blind})
    V.row(rows, "SC_look_icons_same_picture", st or ("PASS" if not multi else "FAIL"), "HARNESS" if st else "MOD", {"lookWithManyPictures": multi})
    # the pictures on screen: the Restyle button draws its piece's look icon (the picture a menu entry of that look carries, read above), so
    # the cord is given each look in turn and the whole screen is captured with it selected. A look menu itself cannot be held open here: one
    # opened from the bridge closes in the same frame while the game window is not under the mouse, and a cell-rect render leaves the
    # interface out (in-game visit 1 of 0.2.0: the first capture showed no menu at all).
    dst, ids = [], [t.get("id") for t in B.call("jawa/list_things", defName="PowerConduit", rect="%d,%d,1,1" % cord[0], limit=1).get("things") or []]
    V.frame_fit(B, (x, z, 20, 10))
    for look in LOOK_NAMES:
        B.ap("crestyleone:%d,%d:%s" % (cord[0] + (look,)))
        B.ap("cprocess")
        B.ticks(2)
        B.call("jawa/select_things", ids=ids[0] if ids else "")
        labels = [g.get("label") for g in B.call("rimworld/list_selected_gizmos").get("gizmos") or []]
        if any((g or "").startswith("Restyle") for g in labels):
            dst.append(B.call("rimworld/take_screenshot", fileName="sc_look_icon_" + look).get("path"))
    B.ap("cclosemenus")
    V.row(rows, "SC_look_icons_shot", "UNMEASURED", "LOOK",
          {"shot": dst, "judge": "the Restyle button in each capture wears its look's own icon, the four tell apart before the label is read"})


def wall_lamp_verdict(lamps, want):
    """lamps: cstyles lamp rows by cell; want: {cell: look or None (vanilla)}. -> [(cell, look, drawnPath)] wrong."""
    bad = []
    for c, look in want.items():
        l = lamps.get(c) or {}
        path = l.get("drawnPath") or ""
        ok = (l.get("look") == look and path == "RimMandrake/GimmeSomeSlack/Styles/%s/WallLamp" % look) if look else \
            path == "Things/Building/Furniture/WallLamp/WallLamp"
        if not ok:
            bad.append((c, l.get("look"), path or None))
    return bad


# facing (the side the wall is on: 0 N, 1 E, 2 S, 3 W) -> the picture the lamp must draw (named for the way it points), mirrored or not, and the offset that
# sets its base on the wall's face; read from the pixels over every look and facing by T_WALL_LAMP_LOOKS_OFFLINE
LAMP_DRAWS = {0: ("WallLamp_south", False, (0.0, 0.2)), 1: ("WallLamp_east", True, (0.04, 0.0)),
              2: ("WallLamp_north", False, (0.0, -0.196)), 3: ("WallLamp_east", False, (-0.04, 0.0))}


def wall_lamp_points_verdict(lamps):
    """lamps: cstyles lamp rows by cell. -> [(cell, rot, drawn, want)] of the styled wall lamps that do not draw the picture that points away from their wall;
    None when a lamp's drawn picture was not read."""
    bad = []
    for c, l in lamps.items():
        if l.get("def") != "WallLamp" or not l.get("look"):
            continue
        if l.get("drawnTex") is None or not l.get("off"):
            return None
        pic, flip, off = LAMP_DRAWS[l.get("rot")]
        if l["drawnTex"].rsplit("/", 1)[-1] != pic or bool(l.get("flipped")) != flip or max(abs(a - b) for a, b in zip(l["off"], off)) > 0.005:
            bad.append((c, l.get("rot"), [l["drawnTex"], l.get("flipped"), l["off"]], [pic, flip, off]))
    return bad


def wall_lamp_layout():
    """-> the cells of sc_wall_lamp_looks, from SC0: the one place that both phases of the scene read them."""
    x, z = SC0
    lay = {"wall": _line(x + 2, z + 8, x + 24, z + 8) + _line(x + 26, z + 2, x + 26, z + 7),
           "cord": _line(x + 2, z + 6, x + 24, z + 6),
           "each": {(x + 3 + 4 * i, z + 7): look for i, look in enumerate(LOOK_NAMES)},
           "follow": (x + 21, z + 7), "stand": (x + 17, z + 5),
           # built in the line's look from the build menu, then given its own look by its Restyle button (clamp)
           "button": ((x + 19, z + 7), "Scrapper"),
           "facing": {(x + 25, z + 4): "Futuristic", (x + 27, z + 4): "Industrial", (x + 6, z + 9): "Modern"},
           "rect": (x, z, 30, 12)}
    # the facings matrix: each look on one wall cell with a lamp on each side, rotation = the side its wall is on. It stands
    # 10 cells from the cord's end, past the 6 cells a lamp's power reaches, so it hooks to no run and no restyle moves it.
    matrix = {}
    for i, look in enumerate(LOOK_NAMES):
        cx, cz = x + 35 + 5 * i, z + 4
        lay["wall"].append((cx, cz))
        for rot, cell in ((0, (cx, cz - 1)), (1, (cx - 1, cz)), (2, (cx, cz + 1)), (3, (cx + 1, cz))):
            matrix[cell] = (look, rot)
    lay["matrix"], lay["matrix_rect"] = matrix, (x + 33, z + 2, 20, 5)
    return lay


def wall_lamp_looks(B, V, rows, log, phase="all"):
    """sc_wall_lamp_looks (bar wall_lamp_takes_looks): a steel wall with a floor cord along it, laid Industrial; four wall lamps on it, one per
    look (the build menu's pick, cplace), a fifth in Industrial, a sixth built Industrial and given Scrapper by its Restyle (clamp), and a
    standing lamp in Industrial on the same cord; wall lamps facing east, west and south on their own walls, each given a look by its
    Restyle; and a matrix of the four looks at the four facings on its own walls, hooked to no run. Reads (cstyles lamps): each draws its
    look's wall lamp, the picture that points away from its wall, base on the face; the cord restyled All connected Industrial -> Modern
    takes the Industrial lamps along and leaves the Scrapper and Futuristic ones; the master switch off draws every wall lamp vanilla (then
    restored). Captures are kept for the judge.
    phase "stage" builds and reads up to the line's restyle: the earlier state line_industrial of the live look
    (version/judge_look_scenes.json) is sealed then; phase "finish" restyles the line and reads the rest; "all" runs both.
    Rows: WALL_LAMP_STAGE_ROWS, then WALL_LAMP_FINISH_ROWS."""
    if phase in ("all", "stage"):
        _wall_lamp_stage(B, V, rows)
    if phase in ("all", "finish"):
        _wall_lamp_finish(B, V, rows, log)


def _wall_lamp_stage(B, V, rows):
    lay = wall_lamp_layout()
    _site(B, V)
    cord, each, follow, stand, facing = lay["cord"], lay["each"], lay["follow"], lay["stand"], lay["facing"]
    (button, button_look), matrix = lay["button"], lay["matrix"]
    B.call("jawa/build_batch", ops=V.ops("Wall", lay["wall"]), stuff="Steel", faction="player", wipeExisting=False)
    B.ap("cline:PowerConduit:Industrial:%d,%d:%d,%d:god" % (cord[0] + cord[-1]))
    placed = [B.ap("cplace:WallLamp:%s:%d,%d:god" % (look, c[0], c[1])) for c, look in each.items()]
    placed.append(B.ap("cplace:WallLamp:Industrial:%d,%d:god" % follow))
    placed.append(B.ap("cplace:WallLamp:Industrial:%d,%d:god" % button))
    placed.append(B.ap("cplace:StandingLamp:Industrial:%d,%d:god" % stand))
    # facings: east (wall to its east), west (wall to its west), south (the long wall to its south); built bare, then given a look;
    # the matrix the same way, one lamp per look and facing
    B.call("jawa/build_batch", ops=";".join("WallLamp:%d,%d,%d" % (c[0], c[1], r) for c, r in
                                            [(c, rot) for c, rot in zip(facing, (1, 3, 2))] + [(c, lr[1]) for c, lr in matrix.items()]),
           faction="player", wipeExisting=False)
    B.ticks(2)
    styled = [B.ap("clamp:%d,%d:%s" % (c[0], c[1], look)) for c, look in facing.items()]
    if placed[-2].get("success"):      # a lamp the mod refused to place has no Restyle button to press
        styled.append(B.ap("clamp:%d,%d:%s" % (button[0], button[1], button_look)))
    styled += [B.ap("clamp:%d,%d:%s" % (c[0], c[1], lr[0])) for c, lr in matrix.items()]
    B.ap("cprocess")
    B.ticks(2)
    r, _, lamps = _styles(B, lay["rect"])
    rm, _, mlamps = _styles(B, lay["matrix_rect"])
    # a wall lamp the mod does not style is refused by name (cplace: "not a stage-2 styled def", clamp: "no styled floor lamp
    # there"): that is the mod's fault and reads FAIL; any other refusal leaves the site unstaged (UNMEASURED)
    mod_refused = [p.get("error") for p in placed + styled if "not a stage-2 styled def" in (p.get("error") or "")
                   or "no styled floor lamp" in (p.get("error") or "")]
    site_err = [p.get("error") for p in placed + styled if not p.get("success") and p.get("error") not in mod_refused]
    site_ok = not site_err and bool(r.get("success")) and bool(rm.get("success"))
    st = (lambda bad, n, want: "UNMEASURED" if not site_ok else "FAIL" if bad or mod_refused or n != want else "PASS")
    bad = wall_lamp_verdict(lamps, {**each, follow: "Industrial", button: button_look})
    V.row(rows, "SC_wall_lamp_draws_each_look", st(bad, len(lamps), 10), "MOD" if site_ok else "SITE",
          {"wrong": bad, "refusedByMod": mod_refused, "siteErrors": site_err, "lamps": len(lamps)})
    badf = wall_lamp_verdict(lamps, facing)
    rots = {c: (lamps.get(c) or {}).get("rot") for c in facing}
    V.row(rows, "SC_wall_lamp_every_facing", st(badf, len(lamps), 10), "MOD" if site_ok else "SITE",
          {"wrong": badf, "rots": {str(k): v for k, v in rots.items()}, "refusedByMod": mod_refused})
    badp = wall_lamp_points_verdict(lamps)
    nrot = len({l.get("rot") for l in lamps.values() if l.get("def") == "WallLamp" and l.get("look")})
    V.row(rows, "SC_wall_lamp_points_out", "UNMEASURED" if badp is None or not site_ok or (nrot < 4 and not mod_refused) else "FAIL" if badp or mod_refused else "PASS",
          "SITE" if not site_ok else "HARNESS" if badp is None else "MOD", {"wrong": badp, "facings": nrot, "refusedByMod": mod_refused})
    # the matrix: every look at every facing draws its look's wall lamp, pointing away from its wall
    badm = wall_lamp_verdict(mlamps, {c: lr[0] for c, lr in matrix.items()})
    badm += [(c, "rot", (mlamps.get(c) or {}).get("rot"), lr[1]) for c, lr in matrix.items() if (mlamps.get(c) or {}).get("rot") != lr[1]]
    badmp = wall_lamp_points_verdict(mlamps)
    V.row(rows, "SC_wall_lamp_each_look_each_facing", "UNMEASURED" if not site_ok or badmp is None else
          "FAIL" if badm or badmp or mod_refused or len(mlamps) != 16 else "PASS",
          "SITE" if not site_ok else "HARNESS" if badmp is None else "MOD",
          {"wrong": badm, "pointsWrong": badmp, "lamps": len(mlamps), "refusedByMod": mod_refused})


def _wall_lamp_finish(B, V, rows, log):
    lay = wall_lamp_layout()
    cord, follow, stand, rect = lay["cord"], lay["follow"], lay["stand"], lay["rect"]
    (button, button_look), (x, z) = lay["button"], SC0
    r, _, lamps = _styles(B, rect)
    rm, _, mlamps = _styles(B, lay["matrix_rect"])
    site_ok = bool(r.get("success")) and bool(rm.get("success")) and len(lamps) == 10 and len(mlamps) == 16
    rr = B.ap("crestyle:%d,%d:Modern" % cord[5])
    B.ap("cprocess")
    B.ticks(2)
    _, _, lamps = _styles(B, rect)
    _, _, mlamps = _styles(B, lay["matrix_rect"])
    # the Industrial lamps on the cord follow it; Scrapper and Futuristic were given looks no piece drew, so they keep them, and so
    # does the lamp whose Restyle gave it its own look; the matrix hooks to no run and keeps every look
    want = {follow: "Modern", (x + 7, z + 7): "Modern", (x + 3, z + 7): "Scrapper", (x + 15, z + 7): "Futuristic", (x + 11, z + 7): "Modern",
            button: button_look}
    badr = wall_lamp_verdict(lamps, want) + wall_lamp_verdict(mlamps, {c: lr[0] for c, lr in lay["matrix"].items()})
    st_ok = (lamps.get(stand) or {}).get("look") == "Modern"
    V.row(rows, "SC_wall_lamp_follows_line_restyle", "UNMEASURED" if not (site_ok and rr.get("success")) else ("PASS" if not badr and st_ok else "FAIL"),
          "SITE" if not site_ok else "HARNESS" if not rr.get("success") else "MOD",
          {"restyle": rr, "wrong": badr, "standingLampLook": (lamps.get(stand) or {}).get("look")})
    V.frame_fit(B, rect)
    dst = [V.shot(B, "sc_wall_lamp_looks", rect, log)]
    V.frame_fit(B, lay["matrix_rect"])
    dst.append(V.shot(B, "sc_wall_lamp_looks_matrix", lay["matrix_rect"], log))
    off = B.probe("set:enabled=False")
    try:
        B.ticks(2)
        _, _, lamps = _styles(B, rect)
        _, _, mlamps = _styles(B, lay["matrix_rect"])
        every = {**lamps, **mlamps}
        wl = {c: None for c, l in every.items() if l.get("def") == "WallLamp"}
        badv = wall_lamp_verdict(every, wl)
        seen = site_ok and off.get("success") and wl
        V.row(rows, "SC_wall_lamp_master_off_vanilla", "UNMEASURED" if not seen else ("PASS" if not badv and len(wl) == 25 else "FAIL"),
              "SITE" if not site_ok else "HARNESS" if not seen else "MOD", {"set": off, "wallLamps": len(wl), "wrong": badv})
    finally:
        B.probe("set:enabled=True")
    V.row(rows, "SC_wall_lamp_shot", "UNMEASURED", "LOOK",
          {"shot": dst, "judge": "each wall lamp reads as its look's wall lamp, hung on its wall, from north, east, west and south"})


EVERY_OFF_ROWS = ["SC_every_off_read_back", "SC_every_off_lamp_powered", "SC_every_off_vanilla_art", "SC_every_off_no_new_errors",
                  "SC_every_off_restored"]
_SETTINGS_TYPES = (("RimMandrake.GimmeSomeSlack.GimmeSomeSlackSettings", "Source/GimmeSomeSlackMod.cs", "probe"),
                   ("RimMandrake.GimmeSomeSlack.Aerial.AerialSettings", "Source/Aerial/AerialSettings.cs", "ap"))


def _switch_fields(src_path):
    """Every feature switch of one settings class, read from its source: each `public static bool` and enum field
    (ShockReach). AerialSettings.fallenWireShock is a mirror that SyncDerived writes from shockReach, so it is read, never set."""
    import re
    text = open(src_path, encoding="utf-8").read()
    bools = re.findall(r"public static bool (\w+)\s*=", text)
    enums = re.findall(r"public static (ShockReach) (\w+)\s*=", text)
    return [(f, "bool") for f in bools if f != "fallenWireShock"] + [(f, t) for t, f in enums]


def every_switch_off(B, V, rows):
    """sc_every_switch_off (bar every_switch_off_vanilla_power, 0.3.0): every feature switch of both settings classes off
    (each bool False, shockReach None), read back off; then a battery, a conduit run and a standing lamp built on a cleared
    site. Rows: the lamp is powered over the conduit (AerialProbe net:), the cord census reads vanilla conduit art and no
    cord layer drawn, Player.log gains no error line, and every switch is put back to its value before the scene.
    Rows: EVERY_OFF_ROWS. Planted control (the can-fail): GSS_PLANT_KEEP_ON=<field> leaves that switch at its value and out of the
    read-back, as a mod whose 'every switch off' left one feature on would; with GSS_PLANT_KEEP_ON=enabled the art row reads FAIL."""
    import os
    keep_on = set(filter(None, (os.environ.get("GSS_PLANT_KEEP_ON") or "").split(",")))
    gss = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
    lg0 = B.call("rimbridge/list_logs", limit=1, minimumLevel="warning").get("logs") or []
    base = max([e.get("Sequence") or 0 for e in lg0] or [0])
    before, fields = {}, []
    for tn, src, door in _SETTINGS_TYPES:
        for f, kind in _switch_fields(os.path.join(gss, src)):
            if door == "probe" and f in keep_on:
                continue
            fields.append((tn, door, f, kind))
            before[(tn, f)] = B.call("jawa/mod_settings_field", typeName=tn, action="get", field=f).get("value")

    def off_value(kind):
        return "None" if kind == "ShockReach" else "False"

    def put(values):
        """values: {(type, field): value}; the cord class in one setmany (one Apply), the aerial class one set each."""
        cord = ["%s=%s" % (f, values[(tn, f)]) for tn, door, f, k in fields if door == "probe" and (tn, f) in values]
        if cord:
            B.probe("setmany:" + ";".join(cord))
        for tn, door, f, k in fields:
            if door == "ap" and (tn, f) in values:
                B.ap("set:%s=%s" % (f, values[(tn, f)]))

    def read():
        return {(tn, f): B.call("jawa/mod_settings_field", typeName=tn, action="get", field=f).get("value") for tn, door, f, k in fields}

    try:
        put({(tn, f): off_value(k) for tn, door, f, k in fields})
        now = read()
        not_off = {"%s.%s" % (tn.rsplit(".", 1)[1], f): now[(tn, f)] for tn, door, f, k in fields
                   if str(now[(tn, f)]) not in ("False", "false", "None")}
        V.row(rows, "SC_every_off_read_back", "PASS" if fields and not not_off else "FAIL", "HARNESS",
              {"switches": len(fields), "notOff": not_off, "plantedKeptOn": sorted(keep_on)})
        x, z = SC0
        _site(B, V)
        bat, lamp = (x, z), (x + 9, z + 1)
        B.call("jawa/build_batch", ops="Battery:%d,%d,0" % bat, faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops=V.ops("PowerConduit", _line(x + 1, z, x + 9, z)), faction="player", wipeExisting=False)
        B.call("jawa/build_batch", ops="StandingLamp:%d,%d,0" % lamp, faction="player", wipeExisting=False)
        B.ticks(3)
        _fill(B, (x - 2, z - 2, 14, 6))
        B.ticks(6)
        from validation_aerial import observed_power
        # a freshly built consumer reads PowerOn false for ~100-170 ticks until vanilla's net switches it on (measured here
        # 2026-11-30: still off at 60 ticks with default settings), so wait on that, up to 600 ticks, and record the wait
        waited, on, net = 0, None, {}
        while waited <= 600:
            net = B.ap("net:%d,%d" % lamp)
            on = observed_power(net, "StandingLamp")
            if on is not False:
                break
            B.ticks(30)
            waited += 30
        valid = not not_off
        V.row(rows, "SC_every_off_lamp_powered", ("PASS" if on is True else "FAIL" if on is False else "UNMEASURED") if valid else "UNMEASURED",
              "MOD" if on is not None and valid else "HARNESS", {"lamp": list(lamp), "powerOn": on, "poweredAfterTicks": waited, "net": net})
        c = B.probe("census")
        tp = c.get("texPaths") or {}
        vanilla = (c.get("success") is not False and not c.get("invisibleApplied") and bool(tp) and all(v != V.TRANSPARENT for v in tp.values())
                   and c.get("spawnedConduitTexture") not in (None, "ConduitTransparent") and not c.get("layerVisible")
                   and not (c.get("layerVerts") or 0))
        V.row(rows, "SC_every_off_vanilla_art", ("PASS" if vanilla else "FAIL") if valid else "UNMEASURED", "MOD" if valid else "HARNESS",
              {k: c.get(k) for k in ("invisibleApplied", "spawnedConduitTexture", "layerVisible", "layerVerts", "texPaths", "decals")})
        lg = B.call("rimbridge/list_logs", limit=500, minimumLevel="warning")
        new = [e for e in lg.get("logs") or [] if (e.get("Sequence") or 0) > base]
        errs = [str(e.get("Message"))[:300] for e in new if str(e.get("Level", "")).lower() in ("error", "exception")]
        V.row(rows, "SC_every_off_no_new_errors", ("PASS" if not errs else "FAIL") if lg.get("success") is not False else "UNMEASURED",
              "MOD", {"errors": errs[:5], "newLines": len(new)})
    finally:
        put(before)
        after = read()
        moved = {"%s.%s" % (tn.rsplit(".", 1)[1], f): [before[(tn, f)], after[(tn, f)]] for tn, door, f, k in fields
                 if str(before[(tn, f)]) != str(after[(tn, f)])}
        V.row(rows, "SC_every_off_restored", "PASS" if not moved else "FAIL", "HARNESS", {"moved": moved, "switches": len(fields)})
        B.call("jawa/destroy_batch", rects="%d,%d,%d,%d" % SITE, categories="All")
