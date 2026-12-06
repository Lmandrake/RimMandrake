"""dn_spree_corridor.py -- Graffiti 0.1.0 scenario dn_spree_corridor: the spree corridor: marks on walls, the spree, variety, the close-up, own fun and player orders.

One scene module of the five in design/concepts/Graffiti/version/live_plan.md (bundle step 2, read_keys_plan.md). The shared
harness (staging helpers, the bridge reads, the constants) stays in ../validation.py; this module names the harness parts
it calls. Its module-level modcheck `suite` holds the chains that are this scenario's test-table entries; validation.py
gathers it into the mod's suite, so `modcheck run Graffiti --chains <entry>` runs it too.
"""
import os
import sys

_GRAFFITI = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _GRAFFITI not in sys.path:
    sys.path.insert(0, _GRAFFITI)

from modcheck import Suite  # noqa: E402
from validation import (  # noqa: E402
    v1_clause,
    ART_DEF,
    ExpectationFailed,
    FORM_OF,
    LANE_DX,
    LANE_DZ,
    LANE_LEN,
    MAKER_THOUGHT,
    MARK_DEFS,
    PAINT_JOB,
    PLAIN,
    PLAY_PPC,
    POOL_PICK_ITEM,
    PROOF,
    SETTINGS,
    SOCIAL_PROOF,
    STAGE,
    SUITE_TOGGLES,
    VARIANT_ITEM,
    _all_marks,
    _cast,
    _compat_foreign,
    _graffiti_thoughts,
    _joy,
    _lanes,
    _marks_by,
    _marks_in,
    _no_cleaning,
    _order_mark,
    _own_spree,
    _prep_site,
    _probe_fields,
    _recruit,
    _remove_pawns_in,
    _settle_painter,
    _side_at,
    _site_start,
    _spree_lanes,
    _static,
    _temper,
    _trace_lines,
    _wall_run,
    _walls,
    _who,
    re,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("forced_paint_job")
def forced_paint_job(t):
    """Order a plain colonist onto `RM_PaintGraffitiJob` at a cell beside a wall (bypassing
    `JoyGiver_PaintGraffiti`'s own cell search) and prove the periodic toil leaves a mark from
    the whole pool, on schedule with the shipped `paintIntervalTicks`=250. Also the terrain
    calibration: if nothing paints on Concrete the floor rejects the placementMask."""
    x, z = t.anchor
    mark_x, mark_z = x, z
    rect = "%d,%d,8,6" % (mark_x - 4, mark_z - 3)
    with t.component("site_ready_forced_paint"):
        _prep_site(t, 40)
        _wall_run(t, x - 5, z + 1, 11)
        walker = t.spawn_pawn("Colonist", hostile=False)
        _no_cleaning(t)

    with t.component("paints_mark_at_interval", toggle="paintIntervalTicks"):
        _settle_painter(t, walker)
        before = len(_marks_in(t, rect))
        r = t.bridge_call("jawa/ordered_job", pawnId=walker,
                          jobDef="RM_PaintGraffitiJob",
                          targetAX=mark_x, targetAZ=mark_z,
                          waitTicks=3200, timeoutSeconds=25)
        if t._guard():
            if not (bool((r or {}).get("accepted")) and bool((r or {}).get("nowRunningRequested"))):
                raise ExpectationFailed(
                    "jawa/ordered_job RM_PaintGraffitiJob was not accepted and running: %r" % r)
            # the paused site makes the tool's own waitTicks a no-op (ticksElapsed 0, MEASURED live
            # 2026-10-01), so advance the clock ourselves
            t.wait_ticks(3200)      # one finished mark: a piece, the slowest form, takes 2800
            after = len(_marks_in(t, rect))
            if after <= before:
                raise ExpectationFailed(
                    "no new mark (any of %d defs) near (%d,%d) after the paint job "
                    "(before=%d after=%d) -- if the floor rejects Unnatural filth this is an "
                    "environment fault, not a mod fail" % (len(MARK_DEFS), mark_x, mark_z, before, after))
        t.screenshot(rect=(mark_x - 5, mark_z - 2, 11, 5))


@suite.chain("mental_break_spree")
def mental_break_spree(t):
    """The ONE reachable path to `JobGiver_GraffitiPaintingSpree.TryGiveJob`, hence the only proof of
    `paintingEnabled`: force the break, prove the state and a mark near the wall."""
    x, z = t.anchor
    rect = "%d,%d,12,8" % (x - 6, z - 2)
    with t.component("site_ready_mental_break"):
        _prep_site(t, 40)
        _wall_run(t, x - 5, z + 3, 11)
        walker = t.spawn_pawn("Colonist", hostile=False)
        _no_cleaning(t)

    with t.component("mental_break_assigns_paint_job", toggle="paintingEnabled"):
        _settle_painter(t, walker)
        before = len(_marks_in(t, rect))
        r = t.bridge_call("jawa/pawn_force_mental_break", pawn=walker,
                          breakDef="RM_GraffitiPaintingSpreeBreak")
        if t._guard():
            if not (bool((r or {}).get("started"))
                    and (r or {}).get("mentalStateAfter") == "RM_GraffitiPaintingSpreeState"):
                raise ExpectationFailed(
                    "jawa/pawn_force_mental_break did not start RM_GraffitiPaintingSpreeState: %r" % r)
        with _own_spree([walker]):
            t.wait_ticks(1600)      # the walk and one finished mark; a throw-up, the spree's slowest, takes 1200
        if t._guard():
            job = t.bridge_call("jawa/pawn_get", pawn=walker)
            after = len(_marks_in(t, rect))
            if after <= before:
                raise ExpectationFailed(
                    "no new mark near the wall during the forced spree (before=%d after=%d; "
                    "pawn_get=%s)" % (before, after, str(job)[:200]))


@suite.chain("spree_wall")
def spree_wall(t):
    """Bars 1, 2, 7: six painters, each with its own wall lane, a real spree, natural rendering.
    No `map_commit` after painting (plan: a forced commit would hide a mesh bug)."""
    lanes = _lanes(t)
    painters, started = [], []
    with t.component("site_ready_spree_wall"):
        _prep_site(t, 70)
        for ln in lanes:
            _wall_run(t, ln["x0"], ln["wall_z"], LANE_LEN)
        t.bridge_call("jawa/map_commit")                # FIXTURE write (walls/terrain), never marks
        for ln in lanes:
            r = t.bridge_call("jawa/spawn_pawn", kindDef="Colonist", x=ln["x0"] + LANE_LEN // 2,
                              z=ln["wall_z"] + 2, faction="player", count=1)
            row = ((r or {}).get("pawns") or [{}])[0]
            painters.append(row.get("id"))
        _no_cleaning(t)
        for pid in painters:
            if pid:
                _settle_painter(t, pid)
                r = t.bridge_call("jawa/pawn_force_mental_break", pawn=pid,
                                  breakDef="RM_GraffitiPaintingSpreeBreak")
                started.append(bool((r or {}).get("started")))
    per_lane = []
    with t.component("spree_runs"):
        with _own_spree(painters):
            t.wait_ticks(3000)
        # painters out of frame before any shutter: a body must not occlude a mark
        for ln in lanes:
            _remove_pawns_in(t.bridge_call, ln["rect"])
        if t._guard():
            per_lane = [_marks_in(t, ln["rect"]) for ln in lanes]

    with t.component("spree_paints_marks", shows=["mark_actually_appears"]):
        if t._guard():
            if not (started and all(started)):
                raise ExpectationFailed("not every painter entered the spree: %r" % started)
            empty = [i for i, m in enumerate(per_lane) if not m]
            if empty:
                raise ExpectationFailed("lane(s) %s have no mark from the whole pool after 3000 ticks "
                                        "(counts per lane: %s)" % (empty, [len(m) for m in per_lane]))
        l0 = lanes[0]
        t.screenshot(rect=(l0["x0"], l0["wall_z"] - 3, LANE_LEN, 7), ppc=PLAY_PPC)

    with t.component("spree_variety", shows=["marks_visibly_various"]):
        if t._guard():
            allm = [m for lane in per_lane for m in lane]
            defs = sorted({m["def"] for m in allm})
            forms = sorted({FORM_OF.get(d, "?") for d in defs})
            hist = {d: sum(1 for m in allm if m["def"] == d) for d in defs}
            if len(defs) < 3 or len(forms) < 2:
                raise ExpectationFailed("variety too low: %d def(s) %s, %d form(s) %s -- histogram %s"
                                        % (len(defs), defs, len(forms), forms, hist))
        t.screenshot(rect=(lanes[0]["x0"], lanes[0]["wall_z"] - 3, LANE_DX + LANE_LEN, 7 + 2 * LANE_DZ))

    with t.component("wall_closeup", shows=["mark_sits_on_the_wall"]):
        if t._guard():
            ln = lanes[0]
            # cardinal to the run: either long face, or either end cap of it
            bad = [m for m in per_lane[0]
                   if not ((abs(m["z"] - ln["wall_z"]) == 1 and ln["x0"] <= m["x"] < ln["x0"] + LANE_LEN)
                           or (m["z"] == ln["wall_z"] and m["x"] in (ln["x0"] - 1, ln["x0"] + LANE_LEN)))]
            if not per_lane[0] or bad:
                raise ExpectationFailed("lane 0 marks not on cells cardinal to the wall run: %s" % bad[:5])
            m0 = per_lane[0][0]
            t.screenshot(rect=(m0["x"] - 5, ln["wall_z"] - 3, 11, 7), padding=0, ppc=PLAY_PPC)

    _compat_foreign(t, lanes)        # LAST in the chain, and chain state restored: compat never gates a Graffiti row


@suite.chain("spree_variety")
def spree_variety(t):
    """sc_spree_variety (marks_various, inv_mark_art_set): after sc_spree_wall's six lanes, read the def and variant of every mark; at least 3
    defs and 5 def-variant pairs. The variant (Filth_Mark.variant, Filth_Mark.cs:44) is saved but no probe prints it (VARIANT_ITEM). Control:
    the pool gated to one def gives one def only (rules out variety from tint alone); no setting or probe gates the pool (RM_GraffitiMod.cs:41-48
    are the eight settings), so it waits on POOL_PICK_ITEM. Restore: the runner destroys the quicktest map."""
    lanes, per, started = [], [], []
    with t.component("site_ready_spree_variety"):
        _site_start(t)
        lanes, per, started = _spree_lanes(t)
        if t._guard():
            if not (started and all(started)):
                raise ExpectationFailed("not every painter entered the spree: %r" % started)
            empty = [i for i, m in enumerate(per) if not m]
            if empty:
                raise ExpectationFailed("SITE: lane(s) %s hold no mark after 3000 ticks (counts %s)" % (empty, [len(m) for m in per]))

    with t.component("variety_three_defs", shows=["marks_visibly_various"]):
        if t._guard():
            allm = [m for lane in per for m in lane]
            hist = {}
            for m in allm:
                hist[m["def"]] = hist.get(m["def"], 0) + 1
            if len(hist) < 3:
                raise ExpectationFailed("%d mark(s) of %d def(s) over six lanes, want >= 3 defs: %s" % (len(allm), len(hist), hist))
            t._current.detail = "%d marks, %d defs: %s" % (len(allm), len(hist), hist)
        for ln in lanes:                                  # lane by lane at play zoom: one lane fits a 64 px/cell screen, all six do not
            t.screenshot(rect=(ln["x0"], ln["wall_z"] - 3, LANE_LEN, 7), ppc=PLAY_PPC)

    with t.component("variety_five_def_variant_pairs"):
        if t._guard():
            raise ExpectationFailed("MISSING TOOL: no probe prints a mark's variant (RM_GraffitiSocialProof.Marks prints def, craft, side; "
                                    "Filth_Mark.variant is unread), so def-variant pairs cannot be counted; filed as %s" % VARIANT_ITEM)

    with t.component("control_pool_gated_to_one_def"):
        if t._guard():
            raise ExpectationFailed("MISSING TOOL: nothing gates GraffitiPool to one def (no setting, no probe), so 'one def only' cannot be "
                                    "staged; filed as %s" % POOL_PICK_ITEM)


@suite.chain("wall_closeup")
def wall_closeup(t):
    """sc_wall_closeup (sits_on_wall, inv_mark_on_wall): an ordered lane of marks on a wall's front face (each wall north of its cell, side 0)
    is shot close up at play zoom, so a judge can see each mark lie on the face and climb over the crease onto the top (option D), the face
    bolder than the top. Controls: a mark with no wall recorded (spawned on open floor, wallSide NoWall) draws on the floor and is counted
    by RM_GraffitiStage.Count's noWall; an ordered paint on a cell whose only wall is east of it (seen edge-on, a stub) leaves no mark and the
    brush traces "found no wall to paint" (Filth_Mark.cs:349); the south-only cell is RM_GraffitiProof.FarSideSetup/FarSideRead (A9 of
    graffiti_v1_live_proof.py, RM_GraffitiProof.cs:433): a painter's-pick order whose north wall came down leaves no Filth_Mark and
    ProbeWallFaces reads s=0. The pool's own answer at a cell has no reader (POOL_PICK_ITEM). FarSideSetup clears its own site at the map's
    centre, so it runs last. Restore: the runner destroys the quicktest map."""
    x, z = t.anchor
    painter = "GrfFace"
    lane = [(x - 6 + 4 * i, z) for i in range(4)]       # floor cells south of the wall row z + 1: the wall is north of each (side 0)
    edge, stub = (x + 12, z - 8), (x + 13, z - 8)       # one lone wall cell east of `edge`, nothing else within reach
    loose = (x - 12, z - 8)                             # open floor, no wall anywhere beside it
    with t.component("site_ready_wall_closeup"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 9, z + 1, 17)
        _walls(t, [stub])
        t.bridge_call("jawa/map_commit")                # FIXTURE write (walls/terrain), never marks
        _recruit(t, painter, PLAIN, 10)
        _no_cleaning(t)
        rows = []
        for cell in lane:
            _order_mark(t, painter, ART_DEF, "", *cell)
            side, line = _side_at(t, cell)
            rows.append((cell, side))
            if t._guard() and side != 0:
                raise ExpectationFailed("SITE: the lane mark at %s records wallSide %r, not 0 (its wall north of it): %r" % (cell, side, line))
        t.bridge_call("jawa/set_draft", pawnId=painter, drafted=True)
        t.bridge_call("jawa/order_pawn", pawnId=painter, x=x, z=z - 14, waitTicks=0)
        t.wait_ticks(600)                                 # the painter out of frame before any shutter
        if t._guard():
            t._current.detail = "lane (cell, side): %s" % rows

    with t.component("lane_marks_on_their_front_face", shows=["mark_sits_on_the_wall"]):
        if t._guard():
            faces, _ = _static(t, "RimMandrake.Graffiti.Filth_Mark", "ProbeWallFaces")
            mm = re.search(r"mismatch=(\d+)", faces)
            if not mm or int(mm.group(1)) != 0:
                raise ExpectationFailed("Filth_Mark.ProbeWallFaces: %r (a mark records a side with no wall behind it)" % faces)
            t._current.detail = faces
        for cell in lane:
            t.screenshot(rect=(cell[0] - 2, cell[1] - 1, 5, 4), padding=0, ppc=PLAY_PPC)

    with t.component("control_no_wall_mark_on_floor_flagged"):
        before, _ = _static(t, STAGE, "Count")
        t.bridge_call("jawa/spawn_batch", ops="%s:%d,%d" % (ART_DEF, loose[0], loose[1]))
        if t._guard():
            side, line = _side_at(t, loose)
            after, _ = _static(t, STAGE, "Count")
            nb = re.search(r"noWall (\d+)", before)
            na = re.search(r"noWall (\d+)", after)
            if side != -1 or not (nb and na) or int(na.group(1)) != int(nb.group(1)) + 1:
                raise ExpectationFailed("a mark spawned on open floor at %s reads side %r (want -1, NoWall); Count before %r after %r"
                                        % (loose, side, before, after))
            t._current.detail = "%s; %s" % (line, after)
        t.screenshot(rect=(loose[0] - 2, loose[1] - 2, 5, 5), padding=0, ppc=PLAY_PPC)

    with t.component("control_edge_on_cell_gets_no_mark"):
        if t._guard():
            _trace_lines(t)                               # empty the ring: only this order's lines below
            _recruit(t, "GrfEdge", PLAIN, 10)
            _no_cleaning(t)
            _static(t, SOCIAL_PROOF, "Order", "GrfEdge/%s//%d,%d" % (ART_DEF, edge[0], edge[1]))
            waited, said = 0, []
            while waited < 3000 and t._guard():
                t.wait_ticks(500)
                waited += 500
                said += [ln for ln in _trace_lines(t) if "found no wall to paint at (%d, 0, %d)" % edge in ln]
                if _all_marks(t, "%d,%d,1,1" % edge):
                    raise ExpectationFailed("an ordered %s stands at %s, whose only wall (east) is seen edge-on" % (ART_DEF, edge))
                if said:
                    break
            if not said:
                raise ExpectationFailed("no mark at %s, but the brush never traced refusing it in %d ticks: the order may simply not have run"
                                        % (edge, waited))
            t._current.detail = said[0]
            raise ExpectationFailed("MISSING TOOL: no probe asks GraffitiPool.WeightedPick (private) for a pick at %s, so 'the pool returns none' "
                                    "is unread; filed as %s" % (edge, POOL_PICK_ITEM))

    with t.component("control_south_only_cell_holds_no_mark"):
        if t._guard():
            _trace_lines(t)
            setup, _ = _static(t, PROOF, "FarSideSetup")
            f = _probe_fields(setup)
            if f.get("accepted") != "True" or f.get("sideBefore") != "0" or f.get("sideAfter") != "2" or f.get("ordered") != "True":
                raise ExpectationFailed("SITE: FarSideSetup %r (want accepted True, sideBefore 0, sideAfter 2, ordered True)" % setup)
            read, waited, said = "", 0, []
            while waited < 3000 and t._guard():
                t.wait_ticks(250)
                waited += 250
                said += [ln for ln in _trace_lines(t) if "no face in view" in ln and "side 2" in ln]
                read, _ = _static(t, PROOF, "FarSideRead")
                if _probe_fields(read).get("pending") == "False":
                    break
            r = _probe_fields(read)
            sides = re.search(r"sides=\d+,\d+,(\d+),\d+", read)
            if r.get("mark") != "none" or not sides or sides.group(1) != "0":
                raise ExpectationFailed("the south-only cell after its order: %r (want mark none and s=0; a build without the fix reads a mark, s=1)" % read)
            if r.get("pending") != "False" or not said:
                raise ExpectationFailed("the south-only order was not spent with the brush's trace line in %d ticks: %r; trace %s" % (waited, read, said))
            t._current.detail = "%s; %s; %s" % (setup, read, said[0])
            raise ExpectationFailed("MISSING TOOL: the pool pick at the south-only cell (GraffitiPool.WeightedPick) has no reader; filed as %s" % POOL_PICK_ITEM)


@suite.chain("scene_own_fun")
def scene_own_fun(t):
    """sc_own_fun (own_fun, inv_joy_and_idle_tag): a colonist low on joy picks the paint joy job, its joy rises and it gets the maker's
    thought; a second colonist, joy not low, idles into JobGiver_IdleTag and tags the wall. Control: painting switched off, neither paints.
    Restore: the runner destroys the quicktest map; the setting is put back here. Which giver handed a job out is not readable (Who says what
    the joy giver WOULD give now, not who gave the running job): the joy colonist's job is read as recreation by its low joy at the start,
    the idle colonist's as the idle tag by its joy being not low when it is seen painting."""
    x, z = t.anchor
    fun, idle = "GrfFun", "GrfIdle"
    rect = "%d,%d,15,6" % (x - 7, z - 3)

    def joys(lvl_fun, lvl_idle):
        for nick, lvl in ((fun, lvl_fun), (idle, lvl_idle)):
            t.bridge_call("jawa/pawn_need", pawn=nick, action="need", need="Joy", level=lvl)
        return _who(t) if t._guard() else {}

    with t.component("site_ready_own_fun"):
        _site_start(t)
        _prep_site(t, 40)
        _wall_run(t, x - 6, z + 1, 13)
        t.bridge_call("jawa/map_commit")                 # fixture write (walls/terrain), never marks
        for nick in (fun, idle):
            _cast(t, "Recruit", "%s//8" % nick)
            _settle_painter(t, nick)
        _no_cleaning(t)
        who = joys(0.2, 0.9)
        if t._guard():
            jf, ji = _joy(who, fun), _joy(who, idle)
            if not (jf < 0.3 and ji >= 0.5):
                raise ExpectationFailed("joy set 0.2/0.9 reads %s=%.2f %s=%.2f (needs < 0.3 and not low)" % (fun, jf, idle, ji))
            urge = [_temper(t, n).get("urge") for n in (fun, idle)]
            if any(u in (None, "0.00") for u in urge):
                raise ExpectationFailed("a colonist has no paint urge (Temper urge %s): GraffitiTemperament.Urge is 0, it can never paint" % urge)
            t._current.detail = "joy %s=%.2f %s=%.2f, urge %s" % (fun, jf, idle, ji, urge)

    seen, joy0 = {}, {}
    with t.component("own_fun_runs"):
        waited = 0
        while waited < 30000 and t._guard() and not (fun in seen and idle in seen and _marks_by(t, fun) and _marks_by(t, idle)):
            t.wait_ticks(500)
            waited += 500
            who = _who(t)
            for nick in (fun, idle):
                if nick not in seen and (who.get(nick) or {}).get("job") == PAINT_JOB:
                    seen[nick] = (waited, _joy(who, nick))
            if idle not in seen and _joy(who, idle) < 0.5:          # keep the idle hand's joy not low: its tag must not be recreation
                t.bridge_call("jawa/pawn_need", pawn=idle, action="need", need="Joy", level=0.9)
        t.wait_ticks(1500)                                           # let the last job finish and the maker thought land
        if t._guard():
            t._current.detail = "seen on %s (ticks, joy): %s after %d ticks" % (PAINT_JOB, seen, waited)

    with t.component("joy_paint_job_runs_and_joy_rises"):
        if t._guard():
            if fun not in seen:
                raise ExpectationFailed("%s (joy < 0.3) never seen on %s in 30000 ticks: the joy giver was not chosen" % (fun, PAINT_JOB))
            after = _joy(_who(t), fun)
            mine = _marks_by(t, fun)
            if after <= seen[fun][1] or not mine:
                raise ExpectationFailed("%s on the paint job at joy %.2f: joy now %.2f, marks by it %d" % (fun, seen[fun][1], after, len(mine)))
            t._current.detail = "joy %.2f -> %.2f; %s" % (seen[fun][1], after, mine[0])

    with t.component("maker_thought_appears"):
        if t._guard():
            th = [x for x in _graffiti_thoughts(t, fun) if x.get("def") == MAKER_THOUGHT]
            if not th:
                raise ExpectationFailed("%s painted but holds no %s: its thoughts %s" % (fun, MAKER_THOUGHT, _graffiti_thoughts(t, fun)))
            t._current.detail = "%s %+.1f" % (MAKER_THOUGHT, float(th[0].get("moodOffset") or 0))

    with t.component("idle_hand_tags_the_wall"):
        if t._guard():
            mine = _marks_by(t, idle)
            if idle not in seen or not mine:
                raise ExpectationFailed("%s (joy kept >= 0.5) seen painting %s, marks by it %d: JobGiver_IdleTag gave no tag" % (idle, seen.get(idle), len(mine)))
            if seen[idle][1] < 0.3:
                raise ExpectationFailed("%s was seen painting at joy %.2f: that is recreation, not an idle tag" % (idle, seen[idle][1]))
            t._current.detail = "%s at joy %.2f: %s" % (idle, seen[idle][1], mine[0])

    with t.component("control_painting_off_no_paint", toggle="paintingEnabled"):
        try:
            t.set_setting(SETTINGS, {"paintingEnabled": False})
            before = {n: len(_marks_by(t, n)) for n in (fun, idle)}
            joys(0.2, 0.9)
            jobs, gives, waited = set(), set(), 0
            while waited < 15000 and t._guard():
                t.wait_ticks(500)
                waited += 500
                who = _who(t)
                for nick in (fun, idle):
                    jobs.add((nick, (who.get(nick) or {}).get("job")))
                gives.add((who.get(fun) or {}).get("give"))
            if t._guard():
                after = {n: len(_marks_by(t, n)) for n in (fun, idle)}
                painted = [j for j in jobs if j[1] == PAINT_JOB]
                if painted or after != before or gives - {"null"}:
                    raise ExpectationFailed("painting off: on %s %s, marks %s -> %s, joy giver offers %s" % (PAINT_JOB, painted, before, after, gives))
                t._current.detail = "15000 ticks off: jobs seen %s" % sorted({j[1] for j in jobs}, key=str)
        finally:
            t.set_setting(SETTINGS, {"paintingEnabled": True})


@suite.chain("sc_player_orders")
def sc_player_orders(t):
    """sc_player_orders (player_orders, inv_player_orders): graffiti_v1_live_proof.py clause A7 through this session's bridge: three paint orders give painted 3, matched 3, pending 0."""
    with t.component("three_orders_painted_and_matched"):
        if t._guard():
            v1_clause(t, "A7")

