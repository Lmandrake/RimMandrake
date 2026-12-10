"""Writes design/concepts/FlowWorks/version/live_plan.md from the test table (run from the clone root)."""
import json, collections
T = json.load(open('design/concepts/FlowWorks/version/test_table.json'))
tests = T['tests']; live = {k for k, v in tests.items() if str(v.get('kind', '')).startswith('live')}
locked = json.load(open('design/concepts/FlowWorks/version/locked_bars.json'))['ids']
bars = {b['id']: b for b in T['bars']}
S = collections.OrderedDict([
 ('pits_and_digs', ("the dug ground: a depth ladder of pits, a covered pit, a pit crowd, ladders, hidden bodies and a lidded trench on the calm site",
   ['sc_dig_and_read','sc_dig_finds','sc_dig_controls','sc_pit_reads','sc_covered_pit','sc_ways_out','sc_pit_crowd','sc_pawn_height','sc_pit_depth_look','sc_ladder_weight','sc_hidden_body_sign','sc_trench_cover_pawns','PIT_LOOK_1114_LIVE','OL_OWNER_LOOK_READS'])),
 ('one_water_surface', ("standing and moving water: canals filling, fill tiers, one still surface, sluices and their wet face, spills, film, swale, rain, ice and slime",
   ['sc_fill_front','sc_fill_tiers','sc_one_surface','sc_sluice','LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE','sc_wet_sluice_face','WATER_ONE_SURFACE_LIVE','sc_pour_spreads','sc_canal_film_crops','sc_swale_soaks','sc_rain_fills_moat','sc_ice','sc_slime'])),
 ('sources_and_rivers', ("where water comes from: a drawn source that pays and refills, an endless lake, a river",
   ['sc_source_draws','sc_source_refills','sc_lake_endless','sc_river'])),
 ('liquid_network', ("the plumbing: one network of pipes, hoses, tanks, pumps, intakes, reels, faucets, sprinklers, fountains and rebuilt works",
   ['sc_one_network','sc_two_liquids_one_network','sc_network_panel','sc_tank_gauges','sc_pump_station_gain','sc_pool_intake_lift','sc_pipe_down_pit_wall','sc_hose_look','sc_tank_port_first_hose','sc_reel_deployed','sc_sprinkler_pump','sc_faucet_drink','sc_geyser_tub','sc_coating_wash','sc_works_rebuild_turn','sc_fountain_loop','sc_fountain_liquids'])),
 ('moat_defence', ("the moat as a defence: walkers swim and tire, a drained hole holds prisoners, fuel burns from the rim, bridges hang, lift and trap",
   ['sc_moat_walkers','sc_hole_prison','sc_toss_flame','sc_canal_fire','sc_tar_sheet_fire','LCB_LIT_CHEMFUEL_BLAST_THROWS','sc_islands_walker','sc_hung_bridge','sc_steel_span_pawn','sc_drawbridge_shores'])),
 ('walk_and_switches', ("the walk moat across a save reload, a second order and every feature switch turned off and on",
   ['sc_walk_reload','sc_walk_switch','sc_walk_second_order','sc_every_switch_off'])),
 ('storyteller_raid', ("storyteller raids against the walk map's moat, pit, trench and island (stages_raid: paused while the raid pause is on)",
   ['sc_raid_finds_its_way'])),
])
allrun = [c for _, (_, rs) in S.items() for c in rs]
assert len(allrun) == len(set(allrun)), 'a check in two scenarios'
missing = sorted(live - set(allrun)); assert not missing, missing
bad = [c for c in allrun if c not in live]; assert not bad, bad
dec = collections.defaultdict(list)
for n, (_, rs) in S.items():
    for c in rs:
        for b in locked:
            if c in bars[b]['decides'] and n not in dec[b]:
                dec[b].append(n)
scen_bars = {n: [b for b in locked if n in dec[b]] for n in S}
for b in locked:
    if not dec[b]:
        od = bars[b]['offline_decides']; assert od, b
        dec[b] = ['offline: ' + od[0]]
own = {n: [b for b in scen_bars[n] if dec[b] == [n]] for n in S}
for n in S: assert own[n], ('not needed', n)
out = ["# Live plan: FlowWorks 0.2.0", "",
 "The smallest set of dense scenarios that decides every locked bar, written after the build and the offline tests are complete and before any live test (`CLAUDE.md` §The test is built with the item; the live tests come last). One scenario stages one place where many bars act at the same time. Write each PASS and FAIL reading before the run.", "",
 "version: 0.2.0", "",
 "How this page was made (2026-12-09, run RIMMANDRAKE_AUTOBUILD_FLOWWORKS_ONE_BARS_LEFT_RUN_TWO): FlowWorks 0.2.0 already ran one in-game visit (visit 1, 2026-12-07) on these 63 stage-6 checks. The scenarios group them by the place they stage and the tier they load, so one load serves a scenario. Each check keeps its own command in `version/test_table.json`; a scenario runs each of its checks once. A bar no stage-6 check decides is decided offline (its first offline decider). Of the 63 checks, the road back from visit 1 changed only the five proofs rebuilt in 4f448bc657 (sc_pit_depth_look, sc_fountain_liquids, sc_works_rebuild_turn, sc_steel_span_pawn, sc_every_switch_off); build_match names what a later pass runs again.", "",
 "Common readings for every scenario: a check's row reads PASS when its own verdict line reads PASS (scene.py checks: `Verdict: SUCCESS`) on the deployed build, and its planted twin (scene_plants, `--plant`) reads FAIL; a row reads FAIL when the check's verdict line reads FAIL or an error from FlowWorks appears in the session log. A run with no reading is COULD NOT LOOK, never PASS.", "",
 "## Scenarios", "", "| scenario | runs | bars | PASS reads | FAIL reads |", "|---|---|---|---|---|"]
for n, (place, rs) in S.items():
    obs = '; '.join('%s: %s' % (c, (tests[c].get('observes') or '').replace('|', '/').strip()) for c in rs)
    out.append('| %s | %s | %s | %s. Each check reads PASS: %s | any check of %s reads FAIL on the build, or its planted twin reads PASS (the check is blind), or FlowWorks logs an error in the session |' % (
        n, ', '.join(rs), ', '.join(scen_bars[n]), place.replace('|', '/'), obs, n))
out += ["", "## Matrix", "", "| bar | decided by |", "|---|---|"]
for b in locked:
    out.append('| %s | %s |' % (b, ', '.join(dec[b])))
open('design/concepts/FlowWorks/version/live_plan.md', 'w').write('\n'.join(out) + '\n')
print({n: len(own[n]) for n in S})
