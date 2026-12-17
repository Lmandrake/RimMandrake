"""dn_after_the_raid.py -- Graffiti 0.1.0 scenario dn_after_the_raid: after the raid, with no raid: the exit tag on a held pawn, the hostile thought, going over, retaken and weathered raid marks, raider pressure and visitors.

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
    _hold_free_painters,
    _no_free_painting,
    _CHARGE_LINE,
    _charge_of,
    _moved_of,
    ExpectationFailed,
    FORM_OF,
    INSULT_DEF,
    INSULT_GOODWILL,
    PLAIN,
    PRESSURE_PROOF,
    PROOF,
    SCRUB_JOB,
    STAGE,
    SUITE_TOGGLES,
    VISIT_LOSS_CAP,
    re,
    v1_clause,
    _age_by,
    _all_marks,
    _claim_stage,
    _colony_rects,
    _craft_at,
    _factions,
    _held_exit,
    _kernel_const,
    _load,
    _mark_rows,
    _near,
    _need_pressure,
    _no_cleaning,
    _order_mark,
    _order_run,
    _ppoints,
    _pread,
    _prefresh,
    _prep_site,
    _probe_fields,
    _probe_line,
    _pset,
    _recruit,
    _scrub_one,
    _site_start,
    _static,
    _story,
    _territory_stage,
    _visit,
    _wall_run,
    _weather_days,
    _whole_map,
    _trace_lines,
    SETTINGS,
    _mark_line,
    _word,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

ONE_MARK_WAIT_TICKS = 15000   # the one-mark control's wait: past the claim's recompute cadence, under any open mark's life


def _stage_fell(steps):
    """Whether the EnemyClaim stage fell with the mark count in [(marks left, stage)]. No thought held (None) is the
    kernel's -1: rehearsal r1 (ArchBig 2026-12-16) had one scrub take two of four tags, the stage read None, and the
    comparison raised TypeError instead of reading the fall."""
    stages = [-1 if s is None else s for _, s in steps]
    return any(b < a for a, b in zip(stages, stages[1:]))


@suite.chain("scene_raid_retaken")
def scene_raid_retaken(t):
    """sc_raid_retaken (raid_mark_troubles): scrubbing a raid's exit tags one by one walks RM_Graffiti_EnemyClaim's stage down with the
    count, WorkGiver_ScrubGraffitiDesignated does each scrub, and the thought ends with the last mark. Control: one mark left standing for a
    day keeps the thought (it does not time out). Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save; nothing persistent changed.
    The raider-pressure settings of the start are PRESSURE_ITEM's; until it lands they are not part of this site."""
    order, steps, seen = [], [], set()
    with t.component("site_ready_raid_retaken"):
        faction, tags, _ = _held_exit(t, "site_ready_raid_retaken", n=4)
        if t._guard():
            if len(tags) < 3:
                raise ExpectationFailed("only %d exit tag(s): a stage fall needs >= 3 (TerritoryStage, RM_GraffitiKernel.cs:1257)" % len(tags))
            order = sorted(tags.items(), key=lambda kv: (kv[1]["x"], kv[1]["z"]))
            s0 = _claim_stage(t)
            if s0 != _territory_stage(len(order)):
                raise ExpectationFailed("EnemyClaim stage %r at %d enemy marks, kernel says %d" % (s0, len(order), _territory_stage(len(order))))
            steps.append((len(order), s0))

    with t.component("enemy_claim_falls_with_scrubs"):
        if t._guard():
            ids = set(mid for mid, _ in order)
            for i, (mid, m) in enumerate(order[:-1]):
                standing = set(_all_marks(t, _whole_map(t)))
                if mid not in standing or len(ids & standing) <= 1:
                    continue                 # gone with a neighbour's scrub, or the last one: enemy_claim_ends_with_last_mark takes it
                _scrub_one(t, mid, m, seen, step=100)     # a scrub job is short: 500-tick polls saw nobody on it (visit 1, 2026-12-06)
                # the marks left are read off the map: a scrub can take an overlapping neighbour too (visit 1 on ArchBig, 2026-12-06: the
                # stage read 0 "at 3 marks left" when one scrub had taken two of four side-by-side tags)
                left = len(ids & set(_all_marks(t, _whole_map(t))))
                st = _claim_stage(t)
                steps.append((left, st))
                if (-1 if st is None else st) != _territory_stage(left):       # no thought held is the kernel's -1
                    now = _all_marks(t, _whole_map(t))
                    lines = [_mark_line(t, (now[k]["x"], now[k]["z"])) for k in sorted(ids & set(now))]
                    raise ExpectationFailed("EnemyClaim stage %r at %d marks left, kernel says %d (steps %s); left: %s"
                                            % (st, left, _territory_stage(left), steps, lines))
            if not seen:
                raise ExpectationFailed("the marks went, but no colonist was seen on %s (WorkGiver_ScrubGraffitiDesignated): steps %s" % (SCRUB_JOB, steps))
            if not _stage_fell(steps):
                raise ExpectationFailed("the stage never fell with the count: %s" % steps)
            t._current.detail = "(marks, stage): %s; scrubbers %s" % (steps, sorted(seen))

    with t.component("control_one_mark_keeps_claim"):
        if t._guard():
            # a while with one mark left, under any exit mark's open life (from 0.3 d, RM_GraffitiKernel WeatherDays): a day let the last
            # unroofed mark weather away and the claim end for that reason (visit 1 on ArchBig, 2026-12-06). EnemyClaim is situational
            # (ThoughtWorker_EnemyClaim), so a thought that timed out on its own would be gone after the recompute cadence already.
            with _no_free_painting(t):          # nobody answers the last mark (a colonist's own Scrub answer took it: visit 1, 2026-12-06)
                t.wait_ticks(ONE_MARK_WAIT_TICKS)
            last = [k for k in ids if k in _all_marks(t, _whole_map(t))]
            if not last:
                raise ExpectationFailed("SITE: the last enemy mark is gone %d ticks on: nothing left to keep the claim" % ONE_MARK_WAIT_TICKS)
            st = _claim_stage(t)
            if st != 0:
                raise ExpectationFailed("one enemy mark standing a day on: EnemyClaim stage %r, expected 0 (it must stay)" % st)

    with t.component("enemy_claim_ends_with_last_mark"):
        if t._guard():
            standing = set(_all_marks(t, _whole_map(t)))
            for mid, m in [(mid, m) for mid, m in order if mid in standing]:
                _scrub_one(t, mid, m, seen)
            st = _claim_stage(t)
            if st is not None:
                raise ExpectationFailed("every enemy mark scrubbed, EnemyClaim still held at stage %r" % st)


@suite.chain("scene_weathered_raid_mark")
def scene_weathered_raid_mark(t):
    """sc_weathered_raid_mark (weathering_bounds_marks, raid_mark_troubles): a raid's unroofed exit mark weathers away while its same-age
    roofed twin stands, so EnemyClaim stays; aged past its own life the roofed one goes too and EnemyClaim ends (and A's raider pressure
    lifts, once PRESSURE_ITEM lands). Control: the roofed twin at the first age still stands. Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save. The scene asks the twin to read faded at the first age; the kernel does not promise it (open/roofed life is 0.3..0.83 for one form
    and craft, RM_GraffitiKernel.cs:1208, and fading starts at 0.6), so its weather step is recorded, not judged."""
    tags, twin = {}, None
    with t.component("site_ready_weathered_raid_mark"):
        faction, tags, tw = _held_exit(t, "site_ready_weathered_raid_mark", n=1, twin=True)
        if t._guard():
            if not tags:
                raise ExpectationFailed("the held exit left no unroofed exit mark to weather")
            twin = next(((k, v) for k, v in _all_marks(t, _whole_map(t)).items() if (v["x"], v["z"]) == (tw.get("x"), tw.get("z"))), None)
            if twin is None or _word(tw.get("line"), "roofed") != "True" or _word(tw.get("line"), "sameFaction") != "True":
                raise ExpectationFailed("the roofed twin is not a standing, roofed mark of the raid's faction: %s" % tw.get("line"))
            tags = dict(sorted(tags.items())[:1])
            t._current.detail += "; %s" % tw["line"]
            # nobody answers the marks while they age: a colonist's Deface or Scrub of the twin would end the claim for its own reason
            _hold_free_painters(t)

    open_life = roof_life = None
    with t.component("unroofed_mark_weathers_away_first"):
        if t._guard():
            (oid, om), (tid, tm) = sorted(tags.items())[0], twin
            oc, _ = _craft_at(t, om["x"], om["z"])
            tc, _ = _craft_at(t, tm["x"], tm["z"])
            num = lambda i: int(re.search(r"(\d+)$", i).group(1))
            open_life = _weather_days(FORM_OF.get(om["def"], "Scrawl"), oc, True, num(oid))
            roof_life = _weather_days(FORM_OF.get(tm["def"], "Scrawl"), tc, False, num(tid))
            if roof_life <= open_life * 1.02:
                raise ExpectationFailed("SITE: the twin's life %.1f d is not past the open mark's %.1f d; re-stage" % (roof_life, open_life))
            _age_by(t, open_life * 1.02, "sc_weathered_raid_mark: past the unroofed exit mark's WeatherDays")
            left = _all_marks(t, _whole_map(t))
            if oid in left:
                raise ExpectationFailed("unroofed mark %s still stands %.1f d past placing (its life %.1f d)" % (oid, open_life * 1.02, open_life))
            if tid not in left:
                cell = "(%d, 0, %d)" % (tm["x"], tm["z"])
                raise ExpectationFailed("the roofed twin %s is gone at %.1f d of its %.1f d life (with the unroofed mark): weathering "
                                        "ignores the roof, or something else took it; trace about its cell %s"
                                        % (tid, open_life * 1.02, roof_life, [l for l in _trace_lines(t) if cell in l][-6:]))
            st = _claim_stage(t)
            if st is None:
                raise ExpectationFailed("the roofed twin stands but EnemyClaim ended with the unroofed mark: twin %s"
                                        % _mark_line(t, (twin[1]["x"], twin[1]["z"])))

    with t.component("control_roofed_twin_stands"):
        if t._guard():
            tid, tm = twin
            if tid not in _all_marks(t, _whole_map(t)):
                raise ExpectationFailed("the roofed twin %s is gone at %.1f d of its %.1f d life: weathering ignores the roof" % (tid, open_life * 1.02, roof_life))
            _, line = _craft_at(t, tm["x"], tm["z"])
            t._current.detail = "twin at the first age: %s" % line

    with t.component("roofed_twin_weathers_and_claim_ends"):
        if t._guard():
            tid, tm = twin
            _age_by(t, roof_life * 1.02 - open_life * 1.02, "sc_weathered_raid_mark: past the roofed twin's WeatherDays")
            if tid in _all_marks(t, _whole_map(t)):
                raise ExpectationFailed("roofed twin %s still stands past its %.1f d life" % (tid, roof_life))
            st = _claim_stage(t)
            if st is not None:
                raise ExpectationFailed("both raid marks weathered away, EnemyClaim still held at stage %r" % st)

    with t.component("raider_pressure_lifts_with_the_marks"):
        _need_pressure("faction A's raider pressure before and after its marks weather away")
        if t._guard():
            _prefresh(t)
            ra = _pread(t, faction)
            if ra.get("pressured") != "False" or ra.get("standing") != "0" or float(ra.get("factor", 0)) != 1.0:
                raise ExpectationFailed("both of A's marks weathered away, its pressure stands: %r" % ra)
            t._current.detail = "A after weathering: %r" % ra


@suite.chain("scene_visitors")
def scene_visitors(t):
    """sc_visitors (visitors): an insult to the trader faction on a wall its caravan passes: the caravan walks past it many times and the
    faction's goodwill moves once for the visit, by the insult's -12, never past VisitLossCap. Control: an insult to another faction on the
    same wall moves that faction nothing and the trader's read of it is 'none of theirs, goodwill 0' (GraffitiSocial.cs:639). Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save. The caravan's pawns are declared to the stranger detector (they are the scene's visitors)."""
    x, z = t.anchor
    painter = "GrfInsult"
    ours_at, other_at = (x - 3, z), (x + 3, z)
    acc, trader, other = [], None, None
    with t.component("site_ready_visitors"):
        _site_start(t)
        # the quicktest's colonists held: a mark of their own on the caravan's wall took part of the visit's cap first, and the insult
        # was charged -11 (visit 1 on ArchBig, 2026-12-06)
        _hold_free_painters(t)
        _prep_site(t, 40)
        _wall_run(t, x - 10, z + 1, 21)
        t.bridge_call("jawa/map_commit")
        _recruit(t, painter, PLAIN, 10)
        _no_cleaning(t)
        fs = _factions(t)
        calm = [f for f in fs.values() if not f.get("isPlayer") and not f.get("hostile") and not f.get("hidden") and f.get("goodwill") is not None]
        # list_pawns names a pawn's faction by its def (JawaBenchTerrainTools.cs:1243) and storyteller_fire takes a FactionDef: the trader
        # must be the only faction of its def, and the other of another def, or a caravan or a read could not be told apart.
        defs = [f.get("defName") for f in fs.values()]
        alone = [f for f in calm if defs.count(f.get("defName")) == 1]
        trader = next((f for f in alone if f["goodwill"] > -100), None)
        other = next((f for f in calm if trader and f.get("defName") != trader.get("defName")), None)
        if t._guard() and not (trader and other):
            raise ExpectationFailed("SITE: no non-hostile faction above minimum goodwill alone of its def plus another of a different def among %s"
                                    % sorted((f.get("name"), f.get("defName")) for f in calm))
        if t._guard():
            _order_mark(t, painter, INSULT_DEF, trader["name"], *ours_at)
            _order_mark(t, painter, INSULT_DEF, other["name"], *other_at)
            _story(t, acc)
            said = [l for l in acc if " painted FactionInsult@" in l]
            if len([l for l in said if ("insulting %s" % trader["name"]) in l]) != 1 or len([l for l in said if ("insulting %s" % other["name"]) in l]) != 1:
                raise ExpectationFailed("SITE: the two insults read %s (one each to %s and %s wanted)" % (said, trader["name"], other["name"]))
            t._current.detail = "trader %s (%s), other %s; %s" % (trader["name"], trader.get("defName"), other["name"], said)

    g0, caravan = {}, []
    with t.component("caravan_arrives"):
        if t._guard():
            names = (trader["name"], trader.get("defName"))
            t.expect("pawn", lambda p: p.get("faction") in names)
            g0 = {n: (_factions(t).get(n) or {}).get("goodwill") for n in (trader["name"], other["name"])}
            r = t.bridge_call("jawa/storyteller_fire", incidentDef="TraderCaravanArrival", faction=trader.get("defName"), dryRun=False) or {}
            if not r.get("fired"):
                raise ExpectationFailed("SITE: TraderCaravanArrival for %s did not fire: %s" % (trader.get("defName"), str(r)[:300]))
            waited = 0
            while waited < 6000 and t._guard() and not caravan:
                t.wait_ticks(500)
                waited += 500
                rr = t.bridge_call("jawa/list_pawns", limit=500) or {}
                caravan = [p["id"] for p in rr.get("pawns") or [] if p.get("faction") in names and not p.get("dead") and p.get("id")]
            if not caravan:
                raise ExpectationFailed("SITE: no pawn of %s on the map %d ticks after the caravan fired: %s" % (trader["name"], waited, str(r)[:200]))
            t._current.detail = "goodwill before %s; caravan %s" % (g0, caravan)

    with t.component("caravan_passes_the_wall"):
        if t._guard():
            for leg in range(10):
                if not t._guard():
                    break
                t.bridge_call("jawa/order_pawn", pawnId=",".join(caravan), x=x + (8 if leg % 2 else -8), z=z - 2, waitTicks=0)
                t.wait_ticks(1500)
                _story(t, acc)
            t._current.detail = "visitor lines %s" % [l for l in acc if (" of %s reads " % trader["name"]) in l]

    charged = [l for l in acc if (" of %s reads " % trader["name"]) in l and re.search(_CHARGE_LINE, l) and "none of theirs" not in l]
    with t.component("one_goodwill_change_per_visit_within_cap"):
        if t._guard():
            on_ours = [l for l in charged if ("FactionInsult@(%d, 0, %d)" % ours_at) in l]
            total = sum(_charge_of(l) for l in charged)
            moved = sum(_moved_of(l) for l in charged)       # what the game applied: it scales a charge (_CHARGE_LINE)
            g1 = (_factions(t).get(trader["name"]) or {}).get("goodwill")
            if len(on_ours) != 1 or _charge_of(on_ours[0]) != INSULT_GOODWILL:
                raise ExpectationFailed("the insult to %s charged %s over the visit (one charge of %d wanted)" % (trader["name"], on_ours, INSULT_GOODWILL))
            if (-total > VISIT_LOSS_CAP or g0.get(trader["name"]) is None or g1 is None
                    or moved >= 0 or g1 - g0[trader["name"]] != moved):
                raise ExpectationFailed("the visit charged %d (cap %d), the game applied %d; goodwill %s -> %s; lines %s"
                                        % (total, VISIT_LOSS_CAP, moved, g0.get(trader["name"]), g1, charged))
            t._current.detail = "%s; goodwill %s -> %s" % (on_ours[0], g0[trader["name"]], g1)

    with t.component("control_other_factions_insult_moves_nothing"):
        if t._guard():
            read = [l for l in acc if (" of %s reads FactionInsult@(%d, 0, %d)" % ((trader["name"],) + other_at)) in l]
            g1 = (_factions(t).get(other["name"]) or {}).get("goodwill")
            if not read:
                raise ExpectationFailed("SITE: the caravan never read the insult to %s: the control rules nothing out" % other["name"])
            if not all("none of theirs, goodwill 0" in l for l in read) or g1 != g0.get(other["name"]):
                raise ExpectationFailed("the insult to %s, read by %s: %s; %s goodwill %s -> %s" % (other["name"], trader["name"], read, other["name"], g0.get(other["name"]), g1))
            t._current.detail = "%s; %s goodwill %s unchanged" % (read[0], other["name"], g1)


@suite.chain("sc_hostile_thought")
def sc_hostile_thought(t):
    """sc_hostile_thought (raid_mark_troubles): graffiti_v1_live_proof.py clause A5 through this session's bridge: an enemy's tag near a colonist gives the hostile-maker thought.
    Control: the colonist's own tag on the same face gives none, which rules out a thought for any mark."""
    with t.component("hostile_tag_thought"):
        if t._guard():
            v1_clause(t, "A5")

    # independent: a fresh HostileThought call rebuilds the probe's own site (BuildSite) and places its own tags
    with t.component("control_own_tag_no_hostile_thought", independent=True):
        line = _probe_line(t, PROOF, "HostileThought", "x", "THOUGHT")
        if t._guard():
            f = _probe_fields(line)
            if f.get("ownPlaced") != "True" or f.get("ownWorker") != "False":
                raise ExpectationFailed("the colonist's own tag on the same face: %s (want ownPlaced True, ownWorker False)" % line)
            t._current.detail = line


@suite.chain("sc_going_over")
def sc_going_over(t):
    """sc_going_over (going_over): graffiti_v1_live_proof.py clause A4 through this session's bridge: an enemy's throw-up over a colony tag leaves one mark at the cell, the first gone.
    Control: the same tag on a second cell with no enemy painter at it stays, which rules out the tag fading on its own."""
    with t.component("going_over_one_mark"):
        if t._guard():
            v1_clause(t, "A4")

    # independent: a fresh GoingOver call rebuilds the probe's own site (BuildSite) and places its own tags
    with t.component("control_second_cell_tag_stays", independent=True):
        line = _probe_line(t, PROOF, "GoingOver", "x", "OVER")
        if t._guard():
            if _probe_fields(line).get("controlStays") != "True":
                raise ExpectationFailed("the same tag on a second cell, no enemy painter at it, did not stay: %s" % line)
            t._current.detail = line



@suite.chain("scene_exit_tag_held_pawn")
def scene_exit_tag_held_pawn(t):
    """sc_exit_tag_held_pawn (inv_raid_marks, raid_mark_troubles; split from sc_raid_exit): three hostile pawns of one enemy faction, held
    outside the site's closed, roofed room, are given their lord's leaving toil (RM_GraffitiProof.HeldExit; no raid is sent, nobody fights);
    the mod's exit tagger leaves raid-eligible tags on the room's exterior wall faces, none inside, each made by a pawn of that faction, and
    the colonists then hold RM_Graffiti_EnemyClaim. Control: before the leaving toil the held pawns have painted nothing (marksIn 0), which
    rules out tags painted on the way in or by colonists. Restore: none here; the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save."""
    lines = {}
    with t.component("site_ready_exit_tag_held_pawn"):
        faction, tags, tw = _held_exit(t, "site_ready_exit_tag_held_pawn", n=3)
        lines = tw.get("lines") or {}
        if t._guard():
            held = _probe_fields(lines.get("HELD", ""))
            if held.get("spawned") != "3":
                raise ExpectationFailed("SITE: HeldExit held %r pawn(s), want 3: %s" % (held.get("spawned"), lines.get("HELD")))

    with t.component("control_no_tag_before_leaving"):
        if t._guard():
            held = _probe_fields(lines.get("HELD", ""))
            if held.get("marksIn") != "0":
                raise ExpectationFailed("the held pawns had painted %r mark(s) before their leaving toil: %s" % (held.get("marksIn"), lines.get("HELD")))
            t._current.detail = lines.get("HELD")

    with t.component("leaving_tags_exterior_walls_only"):
        if t._guard():
            f = _probe_fields(lines.get("EXIT", ""))
            after = f.get("after")
            if (after in (None, "0") or f.get("exterior") != after or f.get("eligible") != after or f.get("onWall") != after
                    or f.get("interiorClosed") != "True" or f.get("outsideOpen") != "True"):
                raise ExpectationFailed("the leaving pawns' tags are not all raid-eligible tags on exterior walls of a closed room: %s" % lines.get("EXIT"))
            t._current.detail = lines.get("EXIT")

    with t.component("colonists_hold_enemy_claim"):
        if t._guard():
            st = _claim_stage(t)
            if st is None:
                raise ExpectationFailed("%s's exit tags stand, but no colonist holds %s" % (faction, "RM_Graffiti_EnemyClaim"))
            t._current.detail = "EnemyClaim stage %r over %d tag(s)" % (st, len(tags))



@suite.chain("scene_pressure_points_read")
def scene_pressure_points_read(t):
    """The scene below, with the pressure settings put back at their shipped values (on, larger) whatever happens: a run that failed in
    sooner mode left raiderPressureMode 1, and every later chain's site preflight refused (visit 1 on ArchBig, 2026-12-06)."""
    try:
        _pressure_points_read(t)
    finally:
        # through the session itself: t.set_setting and t.bridge_call do nothing once a component has failed (Suite._guard), and the
        # scene sets the mode through its own probe (_pset), which the runner's remembered-settings restore never saw
        if getattr(t, "session", None) is not None:          # None in modcheck's declaration pass (components_declared)
            for field, value in (("raiderPressureEnabled", "True"), ("raiderPressureMode", "0")):
                t.session.call("jawa/mod_settings_field", typeName=SETTINGS, action="set", field=field, value=value)


def _pressure_points_read(t):
    """sc_pressure_points_read (raider_pressure, inv_raider_future_marks; split from sc_raider_pressure): faction A's exit tags (a held exit,
    no raid) start the pressure, and one letter names A; in larger mode A's raid points through IncidentWorker_Raid.AdjustedRaidPoints
    (RM_GraffitiPressureProof.Points) are vanilla x push while B's at the same budget are vanilla; one A mark scrubbed keeps it, both scrubbed
    lift it with one message and A matches B. A claim begun in larger mode and switched to sooner mode mid-claim returns no earlier than the
    switch plus the delay (SoonerBaseDays / factor, the kernel's PressureReturnTicks). In sooner mode A's size stays vanilla and its return
    comes within the delay. Control: the pressure switch off, A's tags give no letter and vanilla points, which rules out raid size varying
    from storyteller noise. No raid is sent. Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save; the three settings are put back."""
    seen, start = set(), {}

    def letters():
        return int(_prefresh(t).get("letters", 0) or 0)

    def lifts():
        return int(_prefresh(t).get("lifts", 0) or 0)

    with t.component("site_ready_pressure_points_read"):
        _need_pressure("the scene's start")
        start = _pset(t, "")
        if t._guard() and (start.get("on") != "True" or start.get("mode") != "Larger"):
            raise ExpectationFailed("pressure settings not at shipped defaults (on, Larger): %r" % start)
    push = float(start.get("push") or 0)

    def stage(mode):
        _pset(t, "true;%s;%s" % (mode, start.get("push", "")))
        l0 = letters()
        a, tg, _ = _held_exit(t, "pressure_%s" % mode, n=3)
        if not t._guard():
            return None, None, {}, 0
        if len(tg) < 2:
            raise ExpectationFailed("faction A (%s) left %d exit mark(s); the scene needs two" % (a, len(tg)))
        b = _probe_fields(_static(t, PRESSURE_PROOF, "Other", a)[0]).get("faction")
        return a, b, tg, letters() - l0

    for mode in ("larger", "sooner"):
        order, faction, other = [], None, None
        with t.component("pressure_%s_names_A_and_beats_B" % mode):
            faction, other, tags, sent = stage(mode)
            if t._guard():
                order = sorted(tags.items(), key=lambda kv: (kv[1]["x"], kv[1]["z"]))
                letter = _prefresh(t).get("letter", "")
                if sent != 1 or faction not in letter:
                    raise ExpectationFailed("%d letter(s) on A's marks, last %r: want one naming %s" % (sent, letter, faction))
                ra, rb = _pread(t, faction), _pread(t, other)
                (ao, av), (bo, bv) = _ppoints(t, faction), _ppoints(t, other)
                if not _near(bo, bv) or rb.get("pressured") != "False":
                    raise ExpectationFailed("B is not vanilla at the same budget: B %s/%s, B read %r" % (bo, bv, rb))
                if mode == "larger":
                    if not _near(ao, av * push):
                        raise ExpectationFailed("larger: A's raid %s points, want %s x %s = %s (B %s)" % (ao, av, push, av * push, bo))
                else:
                    delay = round(_kernel_const("SoonerBaseDays") * 60000 / float(ra.get("factor") or 1))
                    ret = ra.get("returnIn", "-")
                    if not _near(ao, av):
                        raise ExpectationFailed("sooner: A's raid size moved (%s vs vanilla %s); sooner keeps the size" % (ao, av))
                    if ret == "-" or not (0 < int(ret) <= delay) or rb.get("returnIn") != "-":
                        raise ExpectationFailed("sooner: A returns in %r ticks (want 0 < t <= %d), B %r" % (ret, delay, rb.get("returnIn")))
                t._current.detail = "A %s %r; points A %s (vanilla %s) B %s" % (faction, ra, ao, av, bo)

        if mode == "larger":
            with t.component("sooner_flip_mid_claim_returns_after_the_delay"):
                if t._guard():
                    # Advance halfway on the paused clock so the marks cannot weather away. Even a scheduler
                    # counting from claim creation will show a short delay before it can dispatch a raid.
                    # The offline harness covers expired claims with a fake FireReturn.
                    _, before = _static(t, PRESSURE_PROOF, "Read", faction)
                    if before is None:
                        raise ExpectationFailed("no clock reading before aging the pressure claim")
                    claim_age = round(_kernel_const("SoonerBaseDays") * 60000 / float(ra.get("factor") or 1)) // 2

                    def clock(at):
                        r = t.bridge_call("jawa/time_set_ticks", ticks=at, timeException=True,
                                          why="Sooner old-claim regression: paused age setup and restore, no simulated time")
                        if not (r or {}).get("success") or r.get("ticksGameAfter") != at:
                            raise ExpectationFailed("pressure claim clock assignment failed: %r" % (r,))

                    try:
                        clock(int(before) + claim_age)
                        _pset(t, "true;sooner;%s" % start.get("push", ""))
                        _prefresh(t)
                        ra = _pread(t, faction)
                    finally:
                        try:
                            _pset(t, "true;larger;%s" % start.get("push", ""))
                            _prefresh(t)
                        finally:
                            clock(int(before))
                    delay = round(_kernel_const("SoonerBaseDays") * 60000 / float(ra.get("factor") or 1))
                    ret = ra.get("returnIn", "-")
                    # Refresh also runs every 250 ticks on its own, so the return may have been set up to 250 ticks before this read
                    if ret == "-" or not (delay - 300 <= int(ret) <= delay):
                        raise ExpectationFailed("switched to sooner after %d ticks of claim: A returns in %r ticks, want the switch plus the "
                                                "delay (%d, within 300); A's record %r" % (claim_age, ret, delay, ra))
                    t._current.detail = "claimAge >= %d, returnIn %s, delay %d" % (claim_age, ret, delay)

        with t.component("pressure_%s_stays_with_one_scrubbed" % mode):
            if t._guard():
                _scrub_one(t, order[0][0], order[0][1], seen)
                ra = _pread(t, faction)
                ao, av = _ppoints(t, faction)
                want = av * push if mode == "larger" else av
                if ra.get("pressured") != "True" or int(ra.get("standing", 0)) < 1 or not _near(ao, want):
                    left_a = [(k, v) for k, v in order if k in _all_marks(t, _whole_map(t))]
                    raise ExpectationFailed("one A mark scrubbed, the pressure went: read %r, points %s (want %s); A's marks left %s of %s"
                                            % (ra, ao, want, left_a, order))
                t._current.detail = "read %r points %s" % (ra, ao)

        with t.component("pressure_%s_gone_with_both_scrubbed" % mode):
            if t._guard():
                m0 = lifts()
                for mid, m in order[1:]:
                    _scrub_one(t, mid, m, seen)
                ra = _pread(t, faction)
                (ao, av), (bo, bv) = _ppoints(t, faction), _ppoints(t, other)
                lifted = lifts() - m0
                if ra.get("pressured") != "False" or ra.get("returnIn") != "-" or not _near(ao, av) or not _near(ao, bo) or lifted != 1:
                    raise ExpectationFailed("every A mark scrubbed: read %r, points A %s B %s (vanilla %s), lift messages %d (want 1)"
                                            % (ra, ao, bo, av, lifted))
                t._current.detail = "A %s = B %s; one lift message" % (ao, bo)

    with t.component("control_pressure_off_equal_raids"):
        if t._guard():
            try:
                _pset(t, "false;larger;%s" % start.get("push", ""))
                l0 = letters()
                a, tg, _ = _held_exit(t, "control_pressure_off", n=3)
                sent = letters() - l0
                ra = _pread(t, a)
                ao, av = _ppoints(t, a)
            finally:
                _pset(t, "%s;%s;%s" % (start.get("on", "true"), start.get("mode", "larger"), start.get("push", "")))
            if sent or ra.get("pressured") != "False" or not _near(ao, av) or not tg:
                raise ExpectationFailed("switch off with %d A mark(s): %d letter(s), read %r, points %s vs vanilla %s" % (len(tg), sent, ra, ao, av))
            t._current.detail = "switch off: %d A marks, no letter, points %s = vanilla" % (len(tg), ao)


VISIT_SAVE = "RM_GraffitiVisitOrders"            # a disposable scene save (never a canonical world save)


@suite.chain("scene_visit_orders")
def scene_visit_orders(t):
    """sc_visit_orders (walk_lived_in, visitors; split from sc_walk): from one checkpoint save holding an insult to a trader faction on the
    colony corridor, the two visit hooks run in both orders: a held exit (no raid) then the trader's visit, and, the checkpoint reloaded,
    the visit then the held exit. Each order charges the insult once and both move the trader's goodwill by the same amount. Control: from
    the same checkpoint with the insult scrubbed, a visit moves the trader's goodwill by 0, which rules out goodwill moving for another reason
    during the visit. Restore: the range adapter (../range_scenes.py) reads each run in its own sub-bay, or on the green room loaded again from the standing save; the scene save is a disposable file."""
    trader, runs, insult = None, {}, None
    with t.component("site_ready_visit_orders"):
        _site_start(t)
        _static(t, STAGE, "Colony")
        if t._guard():
            fs = _factions(t)
            calm = [f for f in fs.values() if not f.get("isPlayer") and not f.get("hostile") and not f.get("hidden") and f.get("goodwill") is not None]
            defs = [f.get("defName") for f in fs.values()]
            alone = [f for f in calm if defs.count(f.get("defName")) == 1]
            trader = alone[0] if alone else None
            if not trader:
                raise ExpectationFailed("SITE: no non-hostile faction alone of its def among %s" % sorted((f.get("name"), f.get("defName")) for f in calm))
            _rect, cells = _colony_rects(t)
            free = [c for c in cells if c not in _mark_rows(t)]
            if not free:
                raise ExpectationFailed("SITE: no free corridor cell (%s) for the insult" % cells)
            _recruit(t, "GrfVisitP", PLAIN, 10)
            _no_cleaning(t)
            insult = free[0]
            # every colonist but the painter held drafted (saved so, for both orders and the control): no joy-painted taunt of their own
            # on the trader's wall (visit 1 on ArchBig, 2026-12-06: a ThrowUp_B at (122,125) charged the control -1)
            _hold_free_painters(t, keep=("GrfVisitP",))
            _order_mark(t, "GrfVisitP", INSULT_DEF, trader["name"], *insult)
            t.bridge_call("jawa/set_draft", pawnId="GrfVisitP", drafted=True)
            t.bridge_call("rimworld/save_game", saveName=VISIT_SAVE)
            t._current.detail = "insult to %s at %s; checkpoint %s" % (trader["name"], insult, VISIT_SAVE)

    for first in ("raid", "trader"):
        with t.component("order_%s_first" % first):
            if t._guard():
                if first == "trader":
                    _load(t, VISIT_SAVE)
                charged, delta, raid = _order_run(t, trader, first)
                runs[first] = (charged, delta)
                on_ours = [l for l in charged if ("FactionInsult@(%d, 0, %d)" % insult) in l]
                if len(on_ours) != 1 or delta is None:
                    raise ExpectationFailed("%s first: the insult to %s charged %s; goodwill change %r; exit %s" % (first, trader["name"], on_ours, delta, raid))
                t._current.detail = "%s first: %s; goodwill %+d; %s" % (first, on_ours[0], delta, raid)

    with t.component("both_orders_same_insult_goodwill_once"):
        if t._guard():
            if not ("raid" in runs and "trader" in runs):
                raise ExpectationFailed("an order did not run to its end: ran %s" % sorted(runs))
            (ca, da), (cb, db) = runs["raid"], runs["trader"]
            if da != db or da == 0:
                raise ExpectationFailed("exit then visit moved %s's goodwill %+d, visit then exit %+d: %s / %s" % (trader["name"], da, db, ca, cb))
            t._current.detail = "both orders %+d" % da

    with t.component("control_no_insult_no_charge"):
        if t._guard():
            _load(t, VISIT_SAVE)
            # every mark taken off, not the insult's cell alone: a mark the scene did not order (a colonist's Paste_Wanted at (112,125),
            # painted before the hold) was read by the control's trader for the taunt rule's -1 (visit 1 on ArchBig, 2026-12-06)
            t.bridge_call("jawa/destroy_batch", rects=_whole_map(t), categories="Filth")
            if _all_marks(t, _whole_map(t)):
                raise ExpectationFailed("SITE: marks still stand after the scrub: %s" % _all_marks(t, _whole_map(t)))
            acc = []
            # no colonist paints during the visit: a colonist's own joy-painted taunt on the trader's wall was read for -1 (visit 1 on
            # ArchBig, 2026-12-06), the mod working, but not the control's opportunity. A taunt standing at the checkpoint still counts.
            with _no_free_painting(t):
                charged, delta = _visit(t, trader, acc)
            if charged or delta != 0:
                raise ExpectationFailed("no insult on the wall, the visit charged %s and moved goodwill %r" % (charged, delta))
            t._current.detail = "no insult: goodwill %+d" % delta
