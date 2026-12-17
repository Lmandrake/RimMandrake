#!/usr/bin/env python3
"""selftest_walk_v020.py - the Ignition 0.2.0 walk members (walk_v020.py, wk_*.py) on the offline FakeSession.

Danger guarded: the walk save is kept at +600 (walk_turn_north.EARLY_LOOK); an act a member places after that tick never
reaches the save, and a walk station then shows nothing of its bar (the 0.1.0 walk of 2026-12-11 showed nothing of 0.2.0).
A member's own wind fixture would take the map's one wind from the whole-fire station's turn north (Source/Game/Wind.cs:
the latest forcing wins). Cases:
  every walk member runs with no error and stages inside its station;
  every place or job act of a wk_ member comes before the save tick;
  no wk_ member places a wind fixture, except wk_incoming_fire's TurnNorth (the walk's own schedule);
  wk_incoming_fire keeps sc_incoming_fire_upwind's size and place in the member order (every 0.1.0 station stays put);
  every fixture a wk_ member places is a generated fixture def (make_fixture_defs.F);
  a planted member that places a batched trigger after the save is caught;
  wk_blast holds each of its pawns facing south (the camera), so the user sees the soot on a face;
  wk_foam_path saves no roof over its station, and reports a refused or ineffective build-roof clear.
Exit 0 all PASS, 1 a FAIL.
"""
from contextlib import contextmanager
import importlib
import os
import sys
import types

HERE = os.path.dirname(os.path.abspath(__file__))
IGN = os.path.dirname(HERE)
for d in (HERE, os.path.join(IGN, "scenes"), IGN):
    if d not in sys.path:
        sys.path.insert(0, d)

import dense  # noqa: E402
import selftest_ignition_scenes as T  # noqa: E402
import walk_turn_north as W  # noqa: E402
import walk_v020 as V  # noqa: E402

RESULTS = []


def case(name, ok, detail=""):
    RESULTS.append((name, ok))
    print("%-4s %-70s %s" % ("PASS" if ok else "FAIL", name, "" if ok else str(detail)[:600]))


class TimedSession(T.FakeSession):
    """FakeSession that stamps each act with the walk clock (the ticks the clock has played)."""

    def __init__(self):
        super().__init__()
        self.now, self.timed = 0, []
        sess = self

        class Acts(object):
            def __init__(self, under):
                self.under = under

            def __getattr__(self, verb):
                fn = getattr(self.under, verb)

                def do(*a, **k):
                    sess.timed.append((sess.now, verb, a, k))
                    return fn(*a, **k)
                return do

            @contextmanager
            def batch(self):
                with self.under.batch() as batch:
                    yield Acts(batch)

        self.act = Acts(self.act)

    def play(self, gap):
        self.now += int(gap)


def run(members):
    fs = TimedSession()
    got, _clock = dense.collect_all(fs, members, real_run=fs.play, margin=W.MARGIN)
    return fs, got


def wk_acts(fs):
    """-> [(tick, verb, what)] of the acts whose alias or target belongs to a wk_ member."""
    out = []
    for tick, verb, a, k in fs.timed:
        names = [str(x) for x in list(a) + list(k.values()) if isinstance(x, str)]
        if verb == "place":
            out.append((tick, verb, a[0] if a else k.get("thing")))
        elif any(n.startswith("wk_") for n in names):
            out.append((tick, verb, names[0] if names else ""))
    return out


class RawSession(TimedSession):
    """TimedSession with a raw bridge hand: records (tick, tool, args) and gives each staged pawn an id, as the live stage
    does (scene_names.Made.id)."""

    def __init__(self):
        super().__init__()
        self.raws = []

    def stage(self, station=None, cast=None, things=None, terrain=None):
        got = super().stage(station=station, cast=cast, things=things, terrain=terrain)
        for alias in (cast or {}):
            if alias in got:
                got[alias].id = "Human_" + alias
        return got

    def raw(self, tool, **k):
        self.raws.append((self.now, tool, k))
        return {"success": True}


def fire_sense_cases():
    """The Fire sense station showed nothing of its bar on the walk save of 2026-12-11 18:17 (fresh judge look
    LOOK-Ignition-live_game-1-54c45e: COULD NOT LOOK). Live reads on that save (ArchSmall, 2026-12-11 19:50 PST): the stepper
    was on BeatFire from tick 587 at a fire at (16,70), another station's fire in the dense map's home area (vanilla
    WorkGiver_FightFires takes any home-area fire on the map); the walled colonist and the starving colonist took BuildRoof
    jobs at tick 587 on the walled room's build-roof area, which the room took while the dense map's home area covered it,
    before the starving colonist was made hungry at +590. With fire duty off for the stepper and the walled colonist, the
    station's build-roof area cleared and the three jobs ended, the stepper stepped away and the starving colonist ate
    (same save, live)."""
    import wk_fire_sense as WF
    fs = RawSession()
    got, _clock = dense.collect_all(fs, [WF], real_run=fs.play, margin=W.MARGIN)
    case("wk_fire_sense runs with no error on a session with a raw hand", not got[WF.SCENE][2], got[WF.SCENE][2])
    tag = WF.SCENE + "_"
    duty = sorted(k.get("pawnId") for _t, tool, k in fs.raws
                  if tool == "jawa/set_work_priority" and k.get("workType") == "Firefighter" and k.get("priority") == 0)
    case("wk_fire_sense turns fire duty off for the stepper and the walled colonist, and only for them",
         duty == ["Human_%sstepper" % tag, "Human_%swalled" % tag], duty)
    releases = [t for t, verb, a, k in fs.timed if verb == "job" and len(a) > 1 and a[1] == "Goto"]
    hungry_at = [t for t, verb, a, k in fs.timed if verb == "place" and a and a[0] == "RM_IgnitionFixture_HungryColonist"]
    duty_at = [t for t, tool, k in fs.raws if tool == "jawa/set_work_priority"]
    case("wk_fire_sense lets its three colonists go only after the fires are lit, the hungry colonist starves and fire "
         "duty is off", len(releases) == 3 and hungry_at and duty_at
         and min(releases) > max([V.LIGHT_AT] + hungry_at + duty_at) and max(releases) < V.SAVE_AT,
         (releases, hungry_at, duty_at))
    o = fs.rect[:2]
    jobs = {tag + alias: [] for alias, _ in WF.CAST}
    for tick, verb, args, kwargs in fs.timed:
        if verb == "job" and args[0] in jobs:
            jobs[args[0]].append((tick, args[1], kwargs.get("cell")))
    held = bool(hungry_at)
    for alias, (x, z) in WF.CAST:
        cell = (o[0] + x, o[1] + z)
        orders = jobs[tag + alias]
        held = (held and len(orders) == 2 and orders[0] == (0, "Wait", cell)
                and orders[1][1:] == ("Goto", cell)
                and max(hungry_at) < orders[1][0] < V.SAVE_AT)
    case("wk_fire_sense holds each colonist in place from staging until release", held, jobs)
    # the walk rebuild of 2026-12-11 20:18 PST (ArchSmall) saved the stepper's one fire already out (diag.save.fire
    # [false, true, true]); its death did not reproduce in three live experiments on that save. Two lit grass cells beside
    # the stepper keep the station showing its bar when one flame is lost.
    sx, sz = WF.SRC.STEPPER
    near = [f for f in WF.FIRES if abs(f[0] - sx) <= 1 and abs(f[1] - sz) <= 1]
    igniters = {a[1] for t, verb, a, k in fs.timed if verb == "place" and a and a[0] == "RM_IgnitionFixture_DeclaredIgniter"}
    lit = [f for f in near if (o[0] + f[0] - 1, o[1] + f[1]) in igniters]
    grass = WF.FIRES
    case("wk_fire_sense lights two grass cells beside the stepper, each with its own igniter",
         len(near) >= 2 and len(lit) == len(near) and len(set(grass)) == len(grass), (near, sorted(igniters)))
    whole = (o[0], o[1], WF.STATION["size"][0], WF.STATION["size"][1])
    roof = [t for t, tool, k in fs.raws if tool == "jawa/paint_area" and k.get("area") == "roof" and k.get("value") is False
            and k.get("ops") == "%d,%d,%d,%d" % whole]
    case("wk_fire_sense clears the build-roof area over its whole station at staging and again before the release",
         len(roof) >= 2 and min(roof) < V.LIGHT_AT and releases and max(roof) <= min(releases), (roof, releases))


def blast_cases():
    """The Ignition 0.2.0 walk of 2026-12-11: "Grief character has no face! He has one on the headshots on top selection per
    colonist, but standing in the map he does not." The walk save (IGNITION_0.2.0_WALK_REBUILT_20261211_205419) held Grief
    and the muffalo with no `rot` field: RimWorld's default is North (Verse/Thing.cs ExposeData), so both showed their backs.
    A Wait job turns its pawn to its target A cell (JobDriver.rotateToFace is A; Pawn_RotationTracker.FaceTarget faces an
    adjacent cell), and the pawn stays where it stands: each held pawn's Wait targets the cell south of it."""
    import wk_blast as WB
    fs = TimedSession()
    got, _clock = dense.collect_all(fs, [WB], real_run=fs.play, margin=W.MARGIN)
    case("wk_blast runs with no error", not got[WB.SCENE][2], got[WB.SCENE][2])
    o = fs.rect[:2]
    blast = [(tick, args[1]) for tick, verb, args, _ in fs.timed
             if verb == "place" and args[0] == "RM_IgnitionFixture_HotBlastRadiusSix"]
    blast_cell = (o[0] + WB.SRC.B[0], o[1] + WB.SRC.B[1])
    case("wk_blast places one hot blast at its blast cell 30 ticks before the save",
         blast == [(W.EARLY_LOOK["tick"] - 30, blast_cell)], blast)
    tag = WB.SCENE + "_"
    cells = {"sooted": WB.SRC.SOOTED, "far": WB.SRC.FAR, "animal": WB.SRC.ANIMAL}
    jobs = {a[0][len(tag):]: (a[1], k.get("cell")) for t, verb, a, k in fs.timed
            if t < V.SAVE_AT and verb == "job" and len(a) > 1 and str(a[0]).startswith(tag)}
    want = {n: ("Wait", (o[0] + c[0], o[1] + c[1] - 1)) for n, c in cells.items()}
    case("wk_blast leaves each pawn waiting and facing south before the save", jobs == want, (jobs, want))
    floor = fs.specs.get("wk_blast_floor")
    case("wk_blast stages a 4x4 PavedTile floor patch running charred -> smudged -> clean concrete (z 16..19)",
         floor is not None and floor[0] == "terrain"
         and floor[1].get("terrain") == "PavedTile"
         and floor[1].get("rect") == (10, 16, 4, 4),
         floor)


def whole_fire_and_red_sun_cases():
    """Walk look arrival 1 run 2 (2026-12-14): sc_whole_fire left two lone corner anchor walls and a gravel break
    that stopped 5 cells short of BANK's north end; sc_red_sun left a lone 1x1 granite stub wall in open ground."""
    case("walk_turn_north replaces sc_whole_fire and sc_red_sun with wk_whole_fire and wk_red_sun",
         "wk_whole_fire" in W.MEMBERS and "sc_whole_fire" not in W.MEMBERS
         and "wk_red_sun" in W.MEMBERS and "sc_red_sun" not in W.MEMBERS,
         W.MEMBERS)
    if "wk_whole_fire" in W.MEMBERS:
        import wk_whole_fire as WF
        import sc_whole_fire as SW
        fs = TimedSession()
        got, _ = dense.collect_all(fs, [WF], real_run=fs.play, margin=W.MARGIN)
        case("wk_whole_fire runs with no error", not got[WF.SCENE][2], got[WF.SCENE][2])
        case("wk_whole_fire keeps sc_whole_fire STATION size", WF.STATION == SW.STATION, (WF.STATION, SW.STATION))
        walls = [spec["at"] for grp, spec in fs.specs.values()
                 if grp == "things" and spec.get("thing") == "Wall"]
        wall_cells = {c for at in walls for c in ([at] if isinstance(at, tuple) else at)}
        o = fs.rect[:2]
        stray = [c for c in ((0, 29), (39, 29)) if (o[0] + c[0], o[1] + c[1]) in wall_cells]
        case("wk_whole_fire omits stray north-corner anchor walls", not stray, stray)
        brk = fs.specs.get("wk_whole_fire_break")
        case("wk_whole_fire stages full-length TileGranite break (z 4..23, no Road soil bleed)",
             brk is not None and brk[0] == "terrain"
             and brk[1].get("terrain") == "TileGranite"
             and brk[1].get("rect") == (19, 4, 2, 20),
             brk)
        grass_spec = fs.specs.get("wk_whole_fire_grass")
        grass_cells = set(grass_spec[1].get("at") or ()) if grass_spec else set()
        want_far = {(x, z) for z in range(4, 24) for x in range(21, 24)}
        case("wk_whole_fire stages control far grass strip over the full bank length (z 4..23)",
             want_far <= grass_cells,
             "missing=%s" % sorted(want_far - grass_cells)[:8])
        tag_wf = WF.SCENE + "_"
        lighter_jobs = [(t, a[1], k.get("cell")) for t, verb, a, k in fs.timed
                        if t < V.SAVE_AT and verb == "job" and len(a) > 1 and a[0] == tag_wf + "lighter"]
        rest = (o[0] + SW.LIGHTER_REST[0], o[1] + SW.LIGHTER_REST[1])
        rest_face = (rest[0], rest[1] - 1)
        has_early_goto = any(t <= 200 and j == "Goto" and cell == rest for t, j, cell in lighter_jobs)
        # On FakeSession lighter stays at its staged cell (5, 11) != LIGHTER_REST (1, 11): wk_whole_fire must NEVER
        # prematurely freeze lighter with Wait while off LIGHTER_REST (Run 11 froze Wonder at (116, 12)).
        no_premature_wait = not any(j == "Wait" for _t, j, _cell in lighter_jobs)
        case("wk_whole_fire keeps sending Goto instead of Wait while lighter has not reached LIGHTER_REST",
             has_early_goto and no_premature_wait and lighter_jobs[-1][1] == "Goto" and lighter_jobs[-1][2] == rest,
             (lighter_jobs, rest))

        # When lighter arrives at LIGHTER_REST after Goto, wk_whole_fire switches to Wait facing rest_face.
        class ArrivingSession(TimedSession):
            def read(self, target, path):
                if target == tag_wf + "lighter" and path == "positionInt" and self.now >= 250:
                    return types.SimpleNamespace(state="ok", v=list(rest))
                return super().read(target, path)

        fs_arr = ArrivingSession()
        dense.collect_all(fs_arr, [WF], real_run=fs_arr.play, margin=W.MARGIN)
        arr_jobs = [(t, a[1], k.get("cell")) for t, verb, a, k in fs_arr.timed
                    if t < V.SAVE_AT and verb == "job" and len(a) > 1 and a[0] == tag_wf + "lighter"]
        ends_waiting = bool(arr_jobs) and arr_jobs[-1][1] == "Wait" and arr_jobs[-1][2] == rest_face
        case("wk_whole_fire sends lighter to LIGHTER_REST early and holds Wait once arrived before the save",
             any(t <= 200 and j == "Goto" and cell == rest for t, j, cell in arr_jobs) and ends_waiting,
             (arr_jobs, rest, rest_face))
    case("walk_turn_north replaces sc_ash with wk_ash_lane in its exact slot",
         "wk_ash_lane" in W.MEMBERS and "sc_ash" not in W.MEMBERS,
         W.MEMBERS)
    if "wk_ash_lane" in W.MEMBERS:
        import wk_ash_lane as WASH
        import sc_ash as SASH
        import dn_turn_north as DN
        fs_a = TimedSession()
        got_a, _ = dense.collect_all(fs_a, [WASH], real_run=fs_a.play, margin=W.MARGIN)
        case("wk_ash_lane runs with no error", not got_a[WASH.SCENE][2], got_a[WASH.SCENE][2])
        case("wk_ash_lane keeps sc_ash STATION size and member index",
             WASH.STATION == SASH.STATION and W.MEMBERS.index("wk_ash_lane") == DN.MEMBERS.index("sc_ash"),
             (WASH.STATION, SASH.STATION))
        plume_cells = []
        for grp, spec in fs_a.specs.values():
            if grp == "things" and spec.get("thing") == "RM_IgnitionFixture_AshPlumeWhole":
                at = spec.get("at")
                plume_cells.extend(at if isinstance(at, list) else [at])
        case("wk_ash_lane stages two adjacent AshPlumeWhole emitters on (6,12) and (6,13) for clear exposed-lane dusting",
             sorted(plume_cells) == [(6, 12), (6, 13)],
             plume_cells)
        o_a = fs_a.rect[:2]
        tag_a = WASH.SCENE + "_"
        a_jobs = [(t, a[0][len(tag_a):], a[1], k.get("cell")) for t, verb, a, k in fs_a.timed
                  if t < V.SAVE_AT and verb == "job" and len(a) > 1 and str(a[0]).startswith(tag_a)]
        want_sw = (o_a[0] + SASH.SWEEPER[0], o_a[1] + SASH.SWEEPER[1] - 1)
        case("wk_ash_lane holds its sweeper waiting and facing south before the save",
             any(who == "sweeper" and j == "Wait" and cell == want_sw for _t, who, j, cell in a_jobs),
             (a_jobs, want_sw))
        # Run 12 Station 3 defect: all three exposed loose supply stacks (A Steel, B WoodLog, C ComponentIndustrial)
        # must stand inside the active eastward ash dusting lane (local x in 7..9, z in 12..13 -> world 72..74, 13..14)
        # while R (Steel) stays under the roofed lane at (11, 10).
        exposed_stacks = {}
        for key in ("pA", "pB", "pC", "pR"):
            sp = fs_a.specs.get(tag_a + key)
            if sp and sp[0] == "things":
                exposed_stacks[key] = sp[1].get("at")
        in_lane = all(
            isinstance(exposed_stacks.get(k), tuple)
            and 7 <= exposed_stacks[k][0] <= 9 and exposed_stacks[k][1] in (12, 13)
            for k in ("pA", "pB", "pC")
        )
        distinct = len({exposed_stacks.get(k) for k in ("pA", "pB", "pC")}) == 3
        case("wk_ash_lane places all three exposed stacks inside the active eastward ash lane (x 7..9, z 12..13)",
             in_lane and distinct and exposed_stacks.get("pR") == SASH.PAY["R"][1],
             exposed_stacks)
    if "wk_red_sun" in W.MEMBERS:
        import wk_red_sun as WR
        import sc_red_sun as SR
        fs = TimedSession()
        got, _ = dense.collect_all(fs, [WR], real_run=fs.play, margin=W.MARGIN)
        case("wk_red_sun runs with no error", not got[WR.SCENE][2], got[WR.SCENE][2])
        case("wk_red_sun keeps sc_red_sun STATION size", WR.STATION == SR.STATION, (WR.STATION, SR.STATION))
        walls = [spec for grp, spec in fs.specs.values()
                 if grp == "things" and spec.get("thing") == "Wall"]
        case("wk_red_sun omits stray 1x1 granite stub wall", not walls, walls)

    # Run 13 Station 2 Plumes (3 of 3 passes): sc_plumes sent lighter (Stomp) on Goto (2, 2) at +450, walking
    # straight across Campfire (5, 5) at the +600 save so Stomp hid the campfire logs and half its flame.
    case("walk_turn_north replaces sc_plumes with wk_plumes in its exact slot",
         "wk_plumes" in W.MEMBERS and "sc_plumes" not in W.MEMBERS,
         W.MEMBERS)
    if "wk_plumes" in W.MEMBERS:
        import wk_plumes as WP
        import sc_plumes as SP
        import dn_turn_north as DN
        fs_p = TimedSession()
        got_p, _ = dense.collect_all(fs_p, [WP], real_run=fs_p.play, margin=W.MARGIN)
        case("wk_plumes runs with no error", not got_p[WP.SCENE][2], got_p[WP.SCENE][2])
        case("wk_plumes keeps sc_plumes STATION size and member index",
             WP.STATION == SP.STATION and W.MEMBERS.index("wk_plumes") == DN.MEMBERS.index("sc_plumes"),
             (WP.STATION, SP.STATION))
        o_p = fs_p.rect[:2]
        tag_p = WP.SCENE + "_"
        hold_abs = (o_p[0] + WP.LIGHTER_HOLD[0], o_p[1] + WP.LIGHTER_HOLD[1])
        hold_face = (hold_abs[0], hold_abs[1] - 1)
        camp_dist = ((WP.LIGHTER_HOLD[0] - SP.FIRE[0]) ** 2 + (WP.LIGHTER_HOLD[1] - SP.FIRE[1]) ** 2) ** 0.5
        p_jobs = [(t, a[1], k.get("cell")) for t, verb, a, k in fs_p.timed
                  if t < V.SAVE_AT and verb == "job" and len(a) > 1 and a[0] == tag_p + "lighter"]
        old_hold_abs = (o_p[0] + SP.HOLD[0], o_p[1] + SP.HOLD[1])
        no_camp_crossing = not any(cell == old_hold_abs for _t, _j, cell in p_jobs)
        case("wk_plumes holds lighter far from campfire (5,5) and never walks across it to (2,2)",
             camp_dist >= 8.0 and no_camp_crossing
             and any(j == "Goto" and cell == hold_abs for _t, j, cell in p_jobs)
             and not any(j == "Wait" for _t, j, _cell in p_jobs),
             (WP.LIGHTER_HOLD, camp_dist, p_jobs))

        class PlumesArrivingSession(TimedSession):
            def read(self, target, path):
                if target == tag_p + "lighter" and path == "positionInt" and self.now >= 420:
                    return types.SimpleNamespace(state="ok", v=list(hold_abs))
                return super().read(target, path)

        fs_pa = PlumesArrivingSession()
        dense.collect_all(fs_pa, [WP], real_run=fs_pa.play, margin=W.MARGIN)
        pa_jobs = [(t, a[1], k.get("cell")) for t, verb, a, k in fs_pa.timed
                   if t < V.SAVE_AT and verb == "job" and len(a) > 1 and a[0] == tag_p + "lighter"]
        case("wk_plumes switches lighter to Wait facing south once arrived on LIGHTER_HOLD before save",
             bool(pa_jobs) and pa_jobs[-1][1] == "Wait" and pa_jobs[-1][2] == hold_face,
             (pa_jobs, hold_abs, hold_face))


def ash_storm_and_incoming_cases():
    """Walk look arrival 1 (2026-12-13): wk_ash_storm's unheld sweeper wandered into Station 6 Blast (leaving Station 10
    with no colonist and Blast with an extra colonist), and wk_incoming_fire's young Plant_Grass was barely visible at
    station scale."""
    import wk_ash_storm as WA
    fs = TimedSession()
    got, _clock = dense.collect_all(fs, [WA], real_run=fs.play, margin=W.MARGIN)
    case("wk_ash_storm runs with no error", not got[WA.SCENE][2], got[WA.SCENE][2])
    o = fs.rect[:2]
    tag = WA.SCENE + "_"
    jobs = [(t, a[0][len(tag):], a[1], k.get("cell")) for t, verb, a, k in fs.timed
            if t < V.SAVE_AT and verb == "job" and len(a) > 1 and str(a[0]).startswith(tag)]
    want_cell = (o[0] + WA.SRC.SWEEPER[0], o[1] + WA.SRC.SWEEPER[1] - 1)
    case("wk_ash_storm holds its sweeper waiting and facing south before the save",
         any(who == "sweeper" and job == "Wait" and cell == want_cell for _t, who, job, cell in jobs),
         (jobs, want_cell))

    import wk_foam_path as WFP
    fs_fp = RoofingSession()
    got_fp, _clock = dense.collect_all(fs_fp, [WFP], real_run=fs_fp.play, margin=W.MARGIN)
    case("wk_foam_path runs with no error", not got_fp[WFP.SCENE][2], got_fp[WFP.SCENE][2])
    o_fp = fs_fp.rect[:2]
    tag_fp = WFP.SCENE + "_"
    fp_jobs = [(t, a[0][len(tag_fp):], a[1], k.get("cell")) for t, verb, a, k in fs_fp.timed
               if t < V.SAVE_AT and verb == "job" and len(a) > 1 and str(a[0]).startswith(tag_fp)]
    want_fp = (o_fp[0] + WFP.SRC.START[0], o_fp[1] + WFP.SRC.START[1] - 1)
    case("wk_foam_path leaves carrier waiting and facing south before the save",
         bool(fp_jobs) and fp_jobs[-1][1:] == ("carrier", "Wait", want_fp),
         (fp_jobs[-2:], want_fp))
    foam_roof_cases()

    import wk_incoming_fire as WI
    fs_in = TimedSession()
    got_in, _clock = dense.collect_all(fs_in, [WI], real_run=fs_in.play, margin=W.MARGIN)
    case("wk_incoming_fire runs with no error", not got_in[WI.SCENE][2], got_in[WI.SCENE][2])
    plants = [(spec["thing"], spec["at"]) for group, spec in fs_in.specs.values()
              if group == "things" and str(spec.get("thing", "")).startswith("Plant_")]
    grass_cells = sorted(cell for _, at in plants for cell in ([at] if isinstance(at, tuple) else at))
    want_grass = sorted((x, z) for xs, zs in ((range(6, 15), range(6, 15)),
                                             (range(25, 29), range(6, 15)),
                                             (range(6, 15), range(20, 29)))
                        for x in xs for z in zs)
    case("wk_incoming_fire stages tall grass in all three patches",
         all(plant == "Plant_TallGrass" for plant, _ in plants) and grass_cells == want_grass,
         (sorted({plant for plant, _ in plants}), len(grass_cells), len(want_grass)))


class RoofingSession(RawSession):
    """RawSession with the game's auto build-roof: AutoBuildRoofAreaSetter puts the walled lane in the BuildRoof area on
    the first tick after staging (Verse/Map.cs MapPreTick), not at staging, and the idle carrier roofs what stays in the
    area while later ticks play. `plant`: None, or "refused" (paint_area answers success false), "raises" (the bridge
    raises), "ineffective" (paint_area reads back clean, the area stays), "unread" (no roof can be read)."""

    def __init__(self, plant=None):
        super().__init__()
        self.plant_fault, self.area, self.roofs, self.generated = plant, set(), set(), False
        self.origin_xz = None

    def play(self, gap):
        before = self.now
        super().play(gap)
        if not self.generated and self.now >= 1:
            self.generated = True
            ox, oz, w, h = self.rect[0], self.rect[1], 12, 6
            self.area = {(ox + x, oz + z) for x in range(w) for z in range(h)}
            before = 1
        if self.generated and self.now > max(before, 1):
            self.roofs |= self.area

    def raw(self, tool, **k):
        self.raws.append((self.now, tool, k))
        if tool == "jawa/paint_area":
            x, z, w, h = (int(v) for v in k["ops"].split(","))
            if self.plant_fault == "raises":
                raise RuntimeError("RAW_FAILED: jawa/paint_area failed: no current map")
            if self.plant_fault == "refused":
                return {"success": False, "message": "REFUSED: RUN_ACTIVE", "requested": w * h, "setCount": 0}
            if self.plant_fault != "ineffective" and k.get("value") is False:
                self.area -= {(x + i, z + j) for i in range(w) for j in range(h)}
            return {"success": True, "requested": w * h, "setCount": w * h, "failedVerify": 0, "outOfBounds": 0}
        if tool == "jawa/get_roof_batch":
            x, z, w, h = (int(v) for v in k["rects"].split(","))
            if self.plant_fault == "unread":
                return {"success": False, "message": "Map has no roofGrid."}
            cells = {(x + i, z + j) for i in range(w) for j in range(h)}
            roofed = cells & self.roofs
            roofs = (["RoofConstructed"] if roofed else []) + (["None"] if cells - roofed else [])
            return {"success": True, "cellsRead": w * h, "roofs": roofs}
        return {"success": True}


def foam_roof_cases():
    """Run 12 Station 8: the idle carrier roofed the enclosed lane. The BuildRoof area does not exist at staging, so a
    clear at tick 0 takes nothing out; and a clear that is refused or does nothing must not pass without a word."""
    import wk_foam_path as WFP

    def foam(plant=None):
        fs = RoofingSession(plant)
        got, _ = dense.collect_all(fs, [WFP], real_run=fs.play, margin=W.MARGIN)
        return fs, got[WFP.SCENE][2]

    def saved(fs):
        return fs.now >= V.SAVE_AT and any(v == "job" and a[1] == "Wait" for _t, v, a, _k in fs.timed)

    fs, err = foam()
    case("wk_foam_path saves no roof when the BuildRoof area appears on the first tick after staging",
         fs.generated and saved(fs) and not fs.roofs and not err, (err, len(fs.roofs), fs.raws[:4]))
    for plant in ("refused", "raises"):
        fs, err = foam(plant)
        case("wk_foam_path reports a %s build-roof clear and still stages to the save" % plant,
             "paint_area" in (err or "") and saved(fs), (err, fs.now))
    fs, err = foam("ineffective")
    case("wk_foam_path reports a roof over its station at the save",
         bool(fs.roofs) and "RoofConstructed" in (err or ""), (err, len(fs.roofs)))
    fs, err = foam("unread")
    case("wk_foam_path reports a roof it could not read at the save",
         "get_roof_batch" in (err or "") and "could not" in (err or "").lower(), err)


def walk_turn_north_dense_run_cases():
    """Walk-look Run 14 (2026-12-16): once walk_turn_north swapped its last sc_* member to wk_plumes, every member's
    decide() returned [] and dense.run(walk_turn_north) called scene.judge(folder, checks=[]), which scene_judge
    refuses with BAD_CHECKS. Running walk_turn_north through dense.run with real scene_judge.checks_check must pass
    checks=None and exit 0."""
    import contextlib
    import io
    import tempfile
    from unittest.mock import patch
    repo = os.path.abspath(os.path.join(IGN, "..", "..", ".."))
    rimflow = os.path.join(repo, "src", "RimMandrake", "rimflow")
    utils = os.path.join(repo, "src", "RimMandrake", "Utils")
    for p in (rimflow, utils):
        if p not in sys.path:
            sys.path.insert(0, p)
    import scene_cond
    import scene_judge
    import scene_names

    seen = {"checks": [], "error": None}
    with tempfile.TemporaryDirectory() as td:
        class WalkRunSession(RoofingSession):
            def __init__(self):
                super().__init__()
                self.run_dir = td

            def run(self, until=None, limit=None, **k):
                self.play(until if isinstance(until, int) else getattr(until, "ticks", 60))
                return super().run(until=until, limit=limit, **k)

        @contextmanager
        def fake_open(game, contract=None, needs=None):
            yield WalkRunSession()

        def fake_judge(folder, rejudge=False, checks=None):
            seen["checks"].append(checks)
            if checks is not None:
                scene_judge.checks_check(checks)
            return types.SimpleNamespace(outcome="SUCCESS")

        fake_scene = types.SimpleNamespace(
            LAUNCH={"game": "ArchBig"},
            plant=lambda: None,
            open=fake_open,
            judge=fake_judge,
            Refused=scene_judge.Refused,
            names=scene_names,
            cond=scene_cond,
            contract=scene_names.contract,
        )
        rc = None
        prev_progress = dense.PROGRESS
        try:
            with contextlib.redirect_stdout(io.StringIO()), \
                 patch.dict(sys.modules, {"scene": fake_scene}):
                dense.run(W)
            rc = 0
        except SystemExit as e:
            rc = e.code
        except Exception as e:
            seen["error"] = "%s: %s" % (type(e).__name__, e)
        finally:
            dense.PROGRESS = prev_progress
    case("walk_turn_north runs end-to-end through dense.run without BAD_CHECKS on empty walk rows",
         rc == 0 and seen["checks"] == [None] and seen["error"] is None,
         (rc, seen))


def main():
    members = [importlib.import_module(n) for n in W.MEMBERS]
    fs, got = run(members)
    errs = {m.SCENE: got[m.SCENE][2] for m in members if got[m.SCENE][2]}
    case("every walk member runs with no error", not errs, errs)
    wk = [m for m in members if m.SCENE.startswith("wk_")]
    outside = []
    for m in wk:      # the fake knows one station at a time, so each member is run alone
        one, _ = run([m])
        outside += ["%s: %s" % (m.SCENE, f) for f in one.faults]
    case("no wk_ member stages, reads or acts outside its station", not outside, outside[:3])
    late = []
    for m in wk:
        one, _ = run([m])
        late += ["%s %s %s at +%d" % (m.SCENE, v, w, t) for t, v, w in wk_acts(one) if t >= V.SAVE_AT]
    case("every place or job act of a wk_ member comes before the save tick", not late, late)

    winds = []
    for m in wk:
        one, _ = run([m])
        staged = [spec["thing"] for group, spec in one.specs.values()
                  if group == "things" and "WindScript" in str(spec.get("thing"))]
        expected = ["RM_IgnitionFixture_WindScript_TurnNorth"] if m.SCENE == "wk_incoming_fire" else []
        if staged != expected:
            winds.append((m.SCENE, staged, expected))
        winds += [(m.SCENE, w) for _t, v, w in wk_acts(one) if v == "place" and "WindScript" in str(w)]
    case("wk_incoming_fire stages exactly one TurnNorth and no wk_ member adds another wind script", not winds, winds)

    import sc_incoming_fire_upwind as SI
    import dn_turn_north as D
    i_old, i_new = D.MEMBERS.index("sc_incoming_fire_upwind"), W.MEMBERS.index("wk_incoming_fire")
    import wk_incoming_fire as WI
    old_sizes = [importlib.import_module(n).STATION for n in D.MEMBERS[:i_old]]
    new_sizes = [importlib.import_module(n).STATION for n in W.MEMBERS[:i_new]]
    case("wk_incoming_fire keeps sc_incoming_fire_upwind's size and place in the order",
         WI.STATION == SI.STATION and i_old == i_new and new_sizes == old_sizes,
         (WI.STATION, SI.STATION, i_old, i_new, new_sizes, old_sizes))

    import make_fixture_defs as F
    unknown = sorted({w for m in wk for _t, v, w in wk_acts(run([m])[0])
                      if v == "place" and str(w).startswith("RM_IgnitionFixture_") and w not in F.F})
    case("every fixture a wk_ member places is a generated fixture def", not unknown, unknown)

    def late_collect(s, rd):
        import common as K
        K.stage(s, rd, station=dict(size=(6, 6), margin=4), things={"g": dict(thing="Plant_Grass", at=(1, 1))})
        V.Clock(K, s).to(V.SAVE_AT + 10)
        with s.act.batch() as b:
            b.place("RM_IgnitionFixture_DeclaredIgniter", rd.at((0, 1)))
    planted = types.SimpleNamespace(SCENE="wk_planted_late", collect=late_collect, decide=lambda r: [],
                                    contract=lambda: None, STATION=dict(size=(6, 6), margin=4))
    one, _ = run([planted])
    caught = [x for x in wk_acts(one) if x[0] >= V.SAVE_AT]
    case("a planted member that places a batched trigger after the save is caught", bool(caught), wk_acts(one))

    fire_sense_cases()
    blast_cases()
    whole_fire_and_red_sun_cases()
    ash_storm_and_incoming_cases()
    walk_turn_north_dense_run_cases()

    bad = [n for n, ok in RESULTS if not ok]
    print("selftest_walk_v020: %s (%d of %d)" % ("FAIL" if bad else "PASS", len(RESULTS) - len(bad), len(RESULTS)))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
