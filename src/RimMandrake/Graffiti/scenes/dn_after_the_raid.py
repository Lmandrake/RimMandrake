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
    v1_clause,
    ExpectationFailed,
    FORM_OF,
    INSULT_DEF,
    INSULT_GOODWILL,
    PLAIN,
    SCRUB_JOB,
    SUITE_TOGGLES,
    VISIT_LOSS_CAP,
    _age_by,
    _all_marks,
    _claim_stage,
    _craft_at,
    _factions,
    _need_pressure,
    _no_cleaning,
    _order_mark,
    _pread,
    _prefresh,
    _prep_site,
    _held_exit,
    _recruit,
    _scrub_one,
    _site_start,
    _story,
    _territory_stage,
    _wall_run,
    _weather_days,
    _whole_map,
    _word,
    re,
)

suite = Suite("Graffiti")
suite.toggles = list(SUITE_TOGGLES)

@suite.chain("scene_raid_retaken")
def scene_raid_retaken(t):
    """sc_raid_retaken (raid_mark_troubles): scrubbing a raid's exit tags one by one walks RM_Graffiti_EnemyClaim's stage down with the
    count, WorkGiver_ScrubGraffitiDesignated does each scrub, and the thought ends with the last mark. Control: one mark left standing for a
    day keeps the thought (it does not time out). Restore: the runner destroys the quicktest map; nothing persistent changed.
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
            for i, (mid, m) in enumerate(order[:-1]):
                _scrub_one(t, mid, m, seen)
                left = len(order) - i - 1
                st = _claim_stage(t)
                steps.append((left, st))
                if st != _territory_stage(left):
                    raise ExpectationFailed("EnemyClaim stage %r at %d marks left, kernel says %d (steps %s)" % (st, left, _territory_stage(left), steps))
            if not seen:
                raise ExpectationFailed("the marks went, but no colonist was seen on %s (WorkGiver_ScrubGraffitiDesignated): steps %s" % (SCRUB_JOB, steps))
            if not any(b[1] < a[1] for a, b in zip(steps, steps[1:])):
                raise ExpectationFailed("the stage never fell with the count: %s" % steps)
            t._current.detail = "(marks, stage): %s; scrubbers %s" % (steps, sorted(seen))

    with t.component("control_one_mark_keeps_claim"):
        if t._guard():
            t.wait_ticks(60000)              # a day with one mark left: a thought that timed out on its own would be gone
            st = _claim_stage(t)
            if st != 0:
                raise ExpectationFailed("one enemy mark standing a day on: EnemyClaim stage %r, expected 0 (it must stay)" % st)

    with t.component("enemy_claim_ends_with_last_mark"):
        if t._guard():
            mid, m = order[-1]
            _scrub_one(t, mid, m, seen)
            st = _claim_stage(t)
            if st is not None:
                raise ExpectationFailed("every enemy mark scrubbed, EnemyClaim still held at stage %r" % st)


@suite.chain("scene_weathered_raid_mark")
def scene_weathered_raid_mark(t):
    """sc_weathered_raid_mark (weathering_bounds_marks, raid_mark_troubles): a raid's unroofed exit mark weathers away while its same-age
    roofed twin stands, so EnemyClaim stays; aged past its own life the roofed one goes too and EnemyClaim ends (and A's raider pressure
    lifts, once PRESSURE_ITEM lands). Control: the roofed twin at the first age still stands. Restore: the runner destroys the quicktest
    map. The scene asks the twin to read faded at the first age; the kernel does not promise it (open/roofed life is 0.3..0.83 for one form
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
            st = _claim_stage(t)
            if st is None:
                raise ExpectationFailed("the roofed twin stands but EnemyClaim ended with the unroofed mark")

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
    same wall moves that faction nothing and the trader's read of it is 'none of theirs, goodwill 0' (GraffitiSocial.cs:639). Restore: the
    runner destroys the quicktest map. The caravan's pawns are declared to the stranger detector (they are the scene's visitors)."""
    x, z = t.anchor
    painter = "GrfInsult"
    ours_at, other_at = (x - 3, z), (x + 3, z)
    acc, trader, other = [], None, None
    with t.component("site_ready_visitors"):
        _site_start(t)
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
        trader = alone[0] if alone else None
        other = next((f for f in calm if trader and f.get("defName") != trader.get("defName")), None)
        if t._guard() and not (trader and other):
            raise ExpectationFailed("SITE: no non-hostile faction alone of its def plus another of a different def among %s"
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

    charged = [l for l in acc if (" of %s reads " % trader["name"]) in l and re.search(r": goodwill -?\d+$", l) and "none of theirs" not in l]
    with t.component("one_goodwill_change_per_visit_within_cap"):
        if t._guard():
            on_ours = [l for l in charged if ("FactionInsult@(%d, 0, %d)" % ours_at) in l]
            total = sum(int(re.search(r"goodwill (-?\d+)$", l).group(1)) for l in charged)
            g1 = (_factions(t).get(trader["name"]) or {}).get("goodwill")
            if len(on_ours) != 1 or int(re.search(r"goodwill (-?\d+)$", on_ours[0]).group(1)) != INSULT_GOODWILL:
                raise ExpectationFailed("the insult to %s charged %s over the visit (one charge of %d wanted)" % (trader["name"], on_ours, INSULT_GOODWILL))
            if -total > VISIT_LOSS_CAP or g0.get(trader["name"]) is None or g1 is None or g1 - g0[trader["name"]] != total:
                raise ExpectationFailed("the visit charged %d (cap %d); goodwill %s -> %s; lines %s" % (total, VISIT_LOSS_CAP, g0.get(trader["name"]), g1, charged))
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
    """sc_hostile_thought (raid_mark_troubles): graffiti_v1_live_proof.py clause A5 through this session's bridge: an enemy's tag near a colonist gives the hostile-maker thought."""
    with t.component("hostile_tag_thought"):
        if t._guard():
            v1_clause(t, "A5")


@suite.chain("sc_going_over")
def sc_going_over(t):
    """sc_going_over (going_over): graffiti_v1_live_proof.py clause A4 through this session's bridge: an enemy's throw-up over a colony tag leaves one mark at the cell, the first gone."""
    with t.component("going_over_one_mark"):
        if t._guard():
            v1_clause(t, "A4")

