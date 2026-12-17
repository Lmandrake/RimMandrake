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
import scene_cast  # noqa: E402  Utils, on sys.path with modcheck: the fixed cast
from validation import (  # noqa: E402
    _hold_free_painters,
    _id_of,
    _mark_line,
    _order_walk,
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
    PROOF,
    SETTINGS,
    SOCIAL_PROOF,
    SPREE_BREAK,
    STAGE,
    SUITE_TOGGLES,
    re,
    start_mark,
    v1_clause,
    _all_marks,
    _box,
    _cast,
    _compat_foreign,
    _graffiti_thoughts,
    _hold_at,
    _joy,
    _lanes,
    _mark_rows,
    _marks_by,
    _marks_in,
    _no_cleaning,
    _order_mark,
    _own_spree,
    _prep_site,
    _probe_fields,
    _probe_line,
    _recruit,
    _remove_pawns_in,
    _room_beauty,
    _settle_painter,
    _side_at,
    _site_start,
    _spree_lanes,
    _staged,
    _static,
    _temper,
    _trace_lines,
    _wall_run,
    _wall_run_count,
    _walls,
    _who,
    _word,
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
        _staged(t, "colonist or wall run", walker and _wall_run_count(t, x - 5, z + 1, 11) >= 11)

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
        _staged(t, "colonist or wall run", walker and _wall_run_count(t, x - 5, z + 3, 11) >= 11)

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
            if row.get("id") and t._guard():
                # the fixed cast: a random backstory, trait or age can disable Art (offline stage check rule cast_random)
                try:
                    scene_cast.fix(lambda tool, **a: t.bridge_call(tool, **a), row["id"])
                except scene_cast.CastFault as exc:
                    raise ExpectationFailed("SITE: painter %s did not take the fixed cast: %s" % (row["id"], exc))
        _no_cleaning(t)
        _staged(t, "painter or lane wall", painters and all(painters)
                and all(_wall_run_count(t, ln["x0"], ln["wall_z"], LANE_LEN) >= LANE_LEN for ln in lanes))
        # The quiet range stages up to here: walls, painters and their cast; the spree is the read's (range_scenes.py).
        start_mark(t, "sc_spree_wall")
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


RECOLOUR_DEF = "RM_Graffiti_Stencil_Gear"     # pigmented, not a Tag (a Tag's texture follows its maker: Filth_Mark.cs:478)


@suite.chain("spree_variety")
def spree_variety(t):
    """sc_spree_variety (marks_various, inv_mark_art_set): after sc_spree_wall's six lanes, every lane's marks are captured at play zoom,
    unlabelled, for a judge that did not make the art (judge_beside.py), who names the kinds of mark it sees; the script reads def and variant
    of every mark into the row's detail and pins no count (a bar never pins a count of asset variants). Control, for the same judge shown
    the same way: a recolour set, one def's first texture painted in six pigments (RM_GraffitiSocialProof.RecolourSet), which the judge must
    call recolours of one: it rules out variety from tint alone and a judge who calls any tinted set varied. The scene's second recolour set
    (six defs sharing one texture) and the pool gated to one def are not staged: no two Graffiti defs share a texture and the pool has no
    gate, so neither exists to show (design/concepts/Graffiti/version/polish.md record line). Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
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

    with t.component("variety_judge_names_kinds", shows=["marks_visibly_various"]):
        if t._guard():
            rows = _mark_rows(t)
            pairs = {}
            for lane in per:
                for m in lane:
                    r = rows.get((m["x"], m["z"])) or {}
                    k = "%s/%s" % (m["def"], r.get("variant"))
                    pairs[k] = pairs.get(k, 0) + 1
            t._current.detail = "%d marks; def/variant read by the script (no bar reads a count): %s" % (sum(pairs.values()), pairs)
        for ln in lanes:                                  # lane by lane at play zoom: one lane fits a 64 px/cell screen, all six do not
            t.screenshot(rect=(ln["x0"], ln["wall_z"] - 3, LANE_LEN, 7), ppc=PLAY_PPC)

    with t.component("control_recolour_set_judged_one", shows=["marks_visibly_various"]):
        x0 = lanes[0]["x0"] if lanes else t.anchor[0]
        wz = (lanes[-1]["wall_z"] + LANE_DZ) if lanes else t.anchor[1]
        _wall_run(t, x0, wz, LANE_LEN)
        t.bridge_call("jawa/map_commit")
        _recruit(t, "GrfTint", PLAIN, 10)
        line = _probe_line(t, SOCIAL_PROOF, "RecolourSet", "GrfTint/%s/%d,%d/6" % (RECOLOUR_DEF, x0 + 1, wz - 1), "RECOLOUR")
        if t._guard():
            pig = (_word(line, "pigments") or "").split(",")
            if len(set(pig)) < 2:
                raise ExpectationFailed("SITE: the recolour set holds one pigment, so it shows no tint to calibrate on: %s" % line)
            t._current.detail = line
        _remove_pawns_in(t.bridge_call, "%d,%d,%d,%d" % (x0 - 1, wz - 3, LANE_LEN + 2, 7))
        t.screenshot(rect=(x0, wz - 3, LANE_LEN, 7), ppc=PLAY_PPC)


@suite.chain("wall_closeup")
def wall_closeup(t):
    """sc_wall_closeup (sits_on_wall, inv_mark_on_wall): an ordered lane of marks on a wall's front face (each wall north of its cell, side 0)
    is shot close up at play zoom, so a judge can see each mark lie on the face and climb over the crease onto the top (option D), the face
    bolder than the top. Controls: a mark with no wall recorded (spawned on open floor, wallSide NoWall) draws on the floor and is counted
    by RM_GraffitiStage.Count's noWall; an ordered paint on a cell whose only wall is east of it (seen edge-on, a stub) leaves no mark and the
    brush traces "found no wall to paint" (Filth_Mark.cs:349); the south-only cell is RM_GraffitiProof.FarSideSetup/FarSideRead (A9 of
    graffiti_v1_live_proof.py, RM_GraffitiProof.cs:433): a painter's-pick order whose north wall came down leaves no Filth_Mark and
    ProbeWallFaces reads s=0. The pool's own answer at the edge-on and south-only cells is RM_GraffitiSocialProof.PoolPick (none), with a lane cell's pick as its control. FarSideSetup clears its own site at the map's
    centre, so it runs last. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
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
        _order_walk(t, painter, x, z - 14)
        t.wait_ticks(600)                                 # the painter out of frame before any shutter
        if t._guard():
            t._current.detail = "lane (cell, side): %s" % rows

    with t.component("lane_marks_on_their_front_face", shows=["mark_sits_on_the_wall"]):
        if t._guard():
            # ProbeWallFaces() takes no argument: _static's one-space argument binds a one-string probe and finds no such overload here
            # (visit 1, 2026-12-06: 'No public static ProbeWallFaces with 1 params'); the bridge reads '' as zero arguments
            r = t.bridge_call("jawa/static_call", type="RimMandrake.Graffiti.Filth_Mark", method="ProbeWallFaces", args="")
            faces = str((r or {}).get("result") or "")
            if t._guard() and not (r or {}).get("success"):
                raise ExpectationFailed("Filth_Mark.ProbeWallFaces() answered %r" % (r,))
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
            # the pool's own answer: none at the edge-on cell; its control, a real pick at a lane cell with its wall north of it
            none_at = _probe_line(t, SOCIAL_PROOF, "PoolPick", "GrfEdge/%d,%d" % edge, "POOL")
            some_at = _probe_line(t, SOCIAL_PROOF, "PoolPick", "GrfEdge/%d,%d" % lane[0], "POOL")
            if t._guard():
                if _word(none_at, "pick") != "none":
                    raise ExpectationFailed("GraffitiPool.WeightedPick at the edge-on cell %s picked a mark: %s" % (edge, none_at))
                if _word(some_at, "pick") in (None, "none"):
                    raise ExpectationFailed("control: the pool picked nothing at the lane cell %s, so its 'none' tells nothing: %s" % (lane[0], some_at))
            t._current.detail = "%s; %s; %s" % (said[0], none_at, some_at)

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
            fc = re.search(r"cell \((-?\d+), 0, (-?\d+)\)", setup)
            pick = _probe_line(t, SOCIAL_PROOF, "PoolPick", "GrfEdge/%s,%s" % (fc.group(1), fc.group(2)), "POOL") if fc else ""
            if t._guard():
                if not fc:
                    raise ExpectationFailed("UNMEASURED: FarSideSetup named no cell: %r" % setup)
                if _word(pick, "pick") != "none":
                    raise ExpectationFailed("GraffitiPool.WeightedPick at the south-only cell picked a mark: %s" % pick)
            t._current.detail = "%s; %s; %s; %s" % (setup, read, said[0], pick)


URGE_TRIES = 5            # casts of a hand with a paint urge (a rolled temperament; one with none is no opportunity)


@suite.chain("scene_own_fun")
def scene_own_fun(t):
    """sc_own_fun (own_fun, inv_joy_and_idle_tag): a colonist low on joy picks the paint joy job, its joy rises and it gets the maker's
    thought; a second colonist, joy not low, idles into JobGiver_IdleTag and tags the wall. Control: painting switched off, neither paints.
    Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save; the setting is put back here. Which giver handed a job out is not readable (Who says what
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
        # Two bare runs, 7 cells apart (beyond RM_GraffitiKernel.StretchRadius, inside the 12 cells a painter looks): outdoors a stretch of
        # wall holds two marks (StretchHoldsEnough), so one 13-cell run filled with the joy hand's marks before the idle hand tagged, on a
        # map with no other wall in reach (diagnostic rehearsal on Steve1's green room, 2026-12-16: 'GrfIdle ... marks by it 0'; a fresh
        # quicktest had its colony's walls in reach).
        _wall_run(t, x - 6, z + 1, 13)
        _wall_run(t, x - 6, z - 6, 13)
        t.bridge_call("jawa/map_commit")                 # fixture write (walls/terrain), never marks
        for nick in (fun, idle):
            # a recruit's temperament is rolled, and one with no paint urge can never paint (visit 1 on ArchBig, 2026-12-06: urge 0.00):
            # that hand is no opportunity, so it is cast again, up to URGE_TRIES times
            for _ in range(URGE_TRIES):
                _cast(t, "Recruit", "%s//8" % nick)
                _settle_painter(t, nick)
                if not t._guard() or _temper(t, nick).get("urge") not in (None, "0.00"):
                    break
                t.bridge_call("jawa/pawn_force_incapacitate", pawn=_id_of(t, nick), action="vanish")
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
            # A job begun before the switch may still finish its mark (the switch gates who is GIVEN a paint job): end each painter's
            # running job by drafting it and letting it go, then count (visit 1 on ArchBig, 2026-12-06: 3 -> 4 marks with no paint job
            # seen on the 500-tick polls; which mark it was is read below, so a path that ignores the switch still shows)
            for nick in (fun, idle):
                t.bridge_call("jawa/set_draft", pawnId=nick, drafted=True)
            t.wait_ticks(60)
            for nick in (fun, idle):
                t.bridge_call("jawa/set_draft", pawnId=nick, drafted=False)
            lines0 = {n: _marks_by(t, n) for n in (fun, idle)}
            before = {n: len(v) for n, v in lines0.items()}
            # The control's own bare wall run, 7 cells north of the first: by now the site's runs hold their share of marks
            # (StretchHoldsEnough), and on a map with no other wall in reach the joy giver had nothing to offer (diagnostic rehearsal on
            # Steve1's green room, 2026-12-16: gives_on ['null']; a fresh quicktest had its colony's walls in reach).
            _wall_run(t, x - 6, z + 8, 13)
            t.bridge_call("jawa/map_commit")                 # fixture write (walls), never marks
            joys(0.2, 0.9)
            jobs, gives, gives_on, waited = set(), set(), set(), 0
            while waited < 15000 and t._guard():
                t.wait_ticks(500)
                waited += 500
                who = _who(t)
                for nick in (fun, idle):
                    jobs.add((nick, (who.get(nick) or {}).get("job")))
                gives.add((who.get(fun) or {}).get("give"))
                # the opportunity, read at the same instant with painting on (no tick passes): the joy giver would hand this hand the paint
                # job. Without it the control passed on a planted build whose joy giver ignored the switch, the hand bored of the joy kind
                # (visit 1 on ArchBig, 2026-12-06: the control ruled nothing out)
                t.set_setting(SETTINGS, {"paintingEnabled": True})
                gives_on.add((_who(t).get(fun) or {}).get("give"))
                t.set_setting(SETTINGS, {"paintingEnabled": False})
            if t._guard():
                if PAINT_JOB not in gives_on:
                    raise ExpectationFailed("SITE: with painting on, the joy giver never offered %s the paint job at any poll (%s): the control had "
                                            "no opportunity" % (fun, sorted(gives_on, key=str)))
                after = {n: len(_marks_by(t, n)) for n in (fun, idle)}
                painted = [j for j in jobs if j[1] == PAINT_JOB]
                if painted or after != before or gives - {"null"}:
                    new_marks = {n: [ln for ln in _marks_by(t, n) if ln not in lines0[n]] for n in (fun, idle)}
                    raise ExpectationFailed("painting off: on %s %s, marks %s -> %s (new %s), joy giver offers %s, jobs seen %s"
                                            % (PAINT_JOB, painted, before, after, new_marks, gives, sorted(jobs, key=str)))
                t._current.detail = "15000 ticks off: jobs seen %s" % sorted({j[1] for j in jobs}, key=str)
        finally:
            t.set_setting(SETTINGS, {"paintingEnabled": True})


@suite.chain("sc_player_orders")
def sc_player_orders(t):
    """sc_player_orders (player_orders, inv_player_orders): graffiti_v1_live_proof.py clause A7 through this session's bridge: three paint orders give painted 3, matched 3, pending 0."""
    with t.component("three_orders_painted_and_matched"):
        if t._guard():
            v1_clause(t, "A7")



CORRIDOR_LEN = 20


def _corridor(t, x0, z):
    """A closed, roofed 1 x CORRIDOR_LEN corridor of fresh steel walls along row z (cells x0 .. x0 + 19), its door at the west end.
    -> the corridor's rect 'x,z,w,h' (floor row only)."""
    _walls(t, _box(x0 - 1, z - 1, x0 + CORRIDOR_LEN, z + 1), door=(x0 - 1, z))
    t.bridge_call("jawa/set_roof_batch", ops="%d,%d,%d,3" % (x0 - 1, z - 1, CORRIDOR_LEN + 2), roofDef="RoofConstructed")
    return "%d,%d,%d,1" % (x0, z, CORRIDOR_LEN)


def _skilled_piece(t, nick, cell):
    """The skilled colonist's script-forced RM_PaintGraffitiJob at `cell` (no designator, no designation), run to its mark.
    -> the new mark at that cell, or None."""
    before = _all_marks(t, "%d,%d,1,1" % cell)
    r = t.bridge_call("jawa/ordered_job", pawnId=nick, jobDef=PAINT_JOB, targetAX=cell[0], targetAZ=cell[1], waitTicks=0, timeoutSeconds=25)
    if t._guard() and not (r or {}).get("accepted"):
        raise ExpectationFailed("SITE: jawa/ordered_job %s for %s at %s was not accepted: %r" % (PAINT_JOB, nick, cell, r))
    waited = 0
    while waited < 6000 and t._guard():
        t.wait_ticks(500)
        waited += 500
        got = {k: v for k, v in _all_marks(t, "%d,%d,1,1" % cell).items() if k not in before}
        if got:
            return sorted(got.items())[0]
    return None


@suite.chain("scene_spree_corridor")
def scene_spree_corridor(t):
    """sc_spree_corridor (mark_appears, marks_various, ugliness_visible, art_skill): his flagship. One colonist (art 3) on a forced painting
    spree down a fresh, closed 1x20 corridor marks it with several kinds of mark, and the corridor's beauty falls; a skilled colonist (art 16)
    then paints, on a script-forced RM_PaintGraffitiJob at a free mid-corridor cell (no designator, no designation), the pool's pick for that
    hand, and the beauty rises; a 64 px capture shows both. A third colonist, no traits that change mark thoughts, walks the corridor end to
    end and holds a negative viewed-mark thought and a positive one. Control: a second corridor, the spree not forced, the skilled job still
    run: only the skilled piece, beauty up by that piece alone, and the walker there holds only positive mark thoughts; it rules out marks
    placed by anything but the spree job. Hold: owner_review (the capture). Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    x, z = t.anchor
    x0, zc, zk = x - 10, z + 6, z - 6                     # the corridor and the control corridor
    rect = ctl = ""
    beauty = {}
    with t.component("site_ready_spree_corridor"):
        _site_start(t)
        _hold_free_painters(t)
        _prep_site(t, 40)
        rect, ctl = _corridor(t, x0, zc), _corridor(t, x0, zk)
        t.bridge_call("jawa/map_commit")
        _recruit(t, "GrfRun", PLAIN, 3)
        _recruit(t, "GrfAce", PLAIN, 16)
        _recruit(t, "GrfWalkC", PLAIN)
        _recruit(t, "GrfWalkK", PLAIN)
        _no_cleaning(t)
        _hold_at(t, "GrfRun", x0, zc, ticks=0)
        for nick in ("GrfAce", "GrfWalkC", "GrfWalkK"):
            _hold_at(t, nick, x0 - 4, z, ticks=0)
        # every other colonist too (again: the cast is recruited free): the quicktest's own colonists joy-painted the control corridor
        # (visit 1 on ArchBig, 2026-12-06: three marks there where only the piece was ordered); the spree painter is let go for its spree
        _hold_free_painters(t)
        t.wait_ticks(900)
        if t._guard():
            n_des = int(_word(_probe_line(t, SOCIAL_PROOF, "Designations", "", "DESIG"), "paint") or 0)
            if _marks_in(t, rect) or _marks_in(t, ctl) or n_des:
                raise ExpectationFailed("SITE: the corridors are not bare or a paint designation stands (%d)" % n_des)
            beauty["bare"] = _room_beauty(t, (x0 + 10, zc))
            beauty["ctl_bare"] = _room_beauty(t, (x0 + 10, zk))
            t._current.detail = "bare beauty %s / control %s" % (beauty["bare"], beauty["ctl_bare"])

    with t.component("spree_marks_the_corridor", shows=["mark_actually_appears"]):
        if t._guard():
            t.bridge_call("jawa/set_draft", pawnId="GrfRun", drafted=False)
            r = t.bridge_call("jawa/pawn_force_mental_break", pawn="GrfRun", breakDef=SPREE_BREAK)
            if not (r or {}).get("started"):
                raise ExpectationFailed("SITE: the spree break did not start: %r" % r)
            # read as the spree goes, to 12000 ticks: a flat 4000 caught one painter's spree at 2 marks of 2 kinds (visit 1 on ArchBig,
            # 2026-12-06); a spree that ends short of 3 kinds still fails below
            with _own_spree([_id_of(t, "GrfRun")]):
                for _ in range(24):
                    t.wait_ticks(500)
                    if not t._guard() or len({m["def"] for m in _marks_in(t, rect)}) >= 3:
                        break
            t.bridge_call("jawa/set_draft", pawnId="GrfRun", drafted=True)
            _order_walk(t, "GrfRun", x0 - 6, z - 14)
            marks = _marks_in(t, rect)
            kinds = sorted({m["def"] for m in marks})
            beauty["spree"] = _room_beauty(t, (x0 + 10, zc))
            if len(kinds) < 3:
                raise ExpectationFailed("the spree left %d mark(s) of %d kind(s) in the corridor, want at least 3 kinds: %s" % (len(marks), len(kinds), kinds))
            if not beauty["spree"] < beauty["bare"]:
                raise ExpectationFailed("the spree's marks did not lower the corridor's beauty: %s -> %s" % (beauty["bare"], beauty["spree"]))
            t._current.detail = "%d marks, kinds %s; beauty %s -> %s" % (len(marks), kinds, beauty["bare"], beauty["spree"])

    with t.component("skilled_piece_raises_beauty", shows=["art_skill_goes_into_the_art", "mark_ugliness_is_visible"]):
        if t._guard():
            taken = {(m["x"], m["z"]) for m in _marks_in(t, rect)}
            # clear of every spree mark by more than 2 cells: the job measures its bare room first (JobDriver_PaintGraffiti, BareRoom) and
            # paints nothing where a neighbour leaves no room (visit 1 on ArchBig, 2026-12-06: no mark at a cell beside a spree mark)
            free = sorted(((cx, zc) for cx in range(x0 + 2, x0 + CORRIDOR_LEN - 2) if all(abs(cx - tx) > 2 for tx, _ in taken)),
                          key=lambda c: abs(c[0] - (x0 + 10)))
            if not free:
                raise ExpectationFailed("SITE: no free mid-corridor cell for the skilled piece")
            got = _skilled_piece(t, "GrfAce", free[0])
            beauty["piece"] = _room_beauty(t, (x0 + 10, zc))
            if not got:
                raise ExpectationFailed("the skilled colonist's forced job left no mark at %s" % (free[0],))
            if not beauty["piece"] > beauty["spree"]:
                raise ExpectationFailed("the skilled piece did not raise the corridor's beauty: %s -> %s" % (beauty["spree"], beauty["piece"]))
            t._current.detail = "%s at %s; beauty %s -> %s" % (got[1]["def"], free[0], beauty["spree"], beauty["piece"])
        t.screenshot(rect=(x0 - 1, zc - 2, CORRIDOR_LEN + 2, 5), ppc=PLAY_PPC)

    def walk(nick, zz):
        t.bridge_call("jawa/set_draft", pawnId=nick, drafted=True)
        for ex in (x0, x0 + CORRIDOR_LEN - 1, x0):
            _order_walk(t, nick, ex, zz)
            t.wait_ticks(900)
        return {th["def"]: float(th.get("moodOffset") or 0) for th in _graffiti_thoughts(t, nick)}

    with t.component("walker_holds_ugly_and_fine_thoughts"):
        if t._guard():
            th = walk("GrfWalkC", zc)
            if not any(v < 0 for v in th.values()) or not any(v > 0 for v in th.values()):
                raise ExpectationFailed("the corridor's walker holds %s: want a negative mark thought and a positive one" % th)
            t._current.detail = "walker thoughts %s" % th

    with t.component("control_no_spree_only_the_piece"):
        if t._guard():
            got = _skilled_piece(t, "GrfAce", (x0 + 10, zk))
            beauty["ctl_piece"] = _room_beauty(t, (x0 + 10, zk))
            marks = _marks_in(t, ctl)
            th = walk("GrfWalkK", zk)
            if not got or len(marks) != 1 or not beauty["ctl_piece"] > beauty["ctl_bare"]:
                # read once more after the walk (the room's stats are recomputed when marked dirty, not on the piece's tick), with the
                # piece's own line, before the control fails (visit 1 on ArchBig, 2026-12-06: beauty -0.67 -> -0.67 with the piece standing)
                again = _room_beauty(t, (x0 + 10, zk))
                raise ExpectationFailed("control corridor: piece %s, %d mark(s), beauty %s -> %s (after the walk %s); piece line %s"
                                        % (got, len(marks), beauty["ctl_bare"], beauty["ctl_piece"], again,
                                           _mark_line(t, (got[1]["x"], got[1]["z"])) if got else None))
            if any(v < 0 for v in th.values()) or not th:
                raise ExpectationFailed("control corridor's walker holds %s: want only positive mark thoughts" % th)
            t._current.detail = "1 mark %s; beauty %s -> %s; walker %s" % (marks[0]["def"], beauty["ctl_bare"], beauty["ctl_piece"], th)
