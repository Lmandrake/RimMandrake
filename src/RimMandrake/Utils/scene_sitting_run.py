#!/usr/bin/env python3
"""scene_sitting_run.py: run a manifest of live scenes one after another under scene_sitting.py (the hold point, a keeper
save, one capture, the time split), from WSL, against the game named by the environment (`game_instance.py env <Game>`).

    python3 src/RimMandrake/Utils/scene_sitting_run.py <Mod> [--only id,id] [--shots DIR]

Danger it guards: a person asks "show me what the test sees"; the scene scripts differ in shape (the FlowWorks concept
scenes, modcheck chains, one-off proofs), so each scene's own command is written down here once, as the test table names it.
A scene whose hold point is never reached gets ONE second try, then is recorded not staged with its error and the run goes on.
The manifest rows are (scenario, scene id, script, args); `{out}` in an arg is the scene's result file in --shots.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import uuid

# Danger guarded: a hung game or bridge would block the whole manifest for ever. Each limit is over 10 times the longest measured run:
# a scene 1263 s (Pyrelands, 2026-12-14), a fixture reload 20 s, a game launch 79 s.
SCENE_LIMIT_S = 14400
SHORT_LIMIT_S = 900

CS = 'src/RimMandrake/FlowWorks/northstar/concept_scenes.py'
EP = 'src/RimMandrake/FlowWorks/northstar/extension_proof.py'
NS = 'src/RimMandrake/FlowWorks/northstar/'


def cs(name):
    return (CS, ['--scene', 'scene_' + name[3:], '--out', '{out}'])


def ep(chain):
    return (EP, ['--live', '--chains', chain, '--out', '{out}'])


MANIFEST = {
    'FlowWorks': [
        ('pits_and_digs', 'sc_dig_and_read', *ep('plot_H_depth_ladder')),
        ('pits_and_digs', 'sc_dig_finds', *ep('dig_finds')),
        ('pits_and_digs', 'sc_dig_controls', *cs('sc_dig_controls')),
        ('pits_and_digs', 'sc_pit_reads', *ep('plot_G_pit')),
        ('pits_and_digs', 'sc_covered_pit', *ep('pit_cover_fall')),
        ('pits_and_digs', 'sc_ways_out', NS + 'live_session.py', ['--only', 'access', '--out-dir', '{outdir}']),
        ('pits_and_digs', 'sc_pit_crowd', NS + 'pit_crowd_live.py', ['--out', '{out}']),
        ('pits_and_digs', 'sc_pawn_height', *cs('sc_pawn_height')),
        ('pits_and_digs', 'sc_pit_depth_look', *cs('sc_pit_depth_look')),
        ('pits_and_digs', 'sc_ladder_weight', 'src/RimMandrake/Utils/scene.py', ['accept', NS + 'scene_ladder_weight.py']),
        ('pits_and_digs', 'sc_hidden_body_sign', *cs('sc_hidden_body_sign')),
        ('pits_and_digs', 'sc_trench_cover_pawns', *cs('sc_trench_cover_pawns')),
        ('pits_and_digs', 'PIT_LOOK_1114_LIVE', NS + 'pit_look_1114_live.py', []),
        ('pits_and_digs', 'OL_OWNER_LOOK_READS', NS + 'owner_look_regressions.py', ['{outdir}']),
        ('one_water_surface', 'sc_fill_front', *cs('sc_fill_front')),
        ('one_water_surface', 'sc_fill_tiers', *ep('plot_B_fill_tiers')),
        ('one_water_surface', 'sc_one_surface', *cs('sc_one_surface')),
        ('one_water_surface', 'sc_sluice', *ep('flow_doors')),
        ('one_water_surface', 'LIVE_SLUICE_LIFT_DRAINS_THE_FULL_SIDE', NS + 'live_sluice_panel_seal.py', ['{out}']),
        ('one_water_surface', 'sc_wet_sluice_face', *cs('sc_wet_sluice_face')),
        ('one_water_surface', 'WATER_ONE_SURFACE_LIVE', NS + 'water_one_surface_live.py', ['{out}', '--drain']),
        ('one_water_surface', 'sc_pour_spreads', *cs('sc_pour_spreads')),
        ('one_water_surface', 'sc_canal_film_crops', *cs('sc_canal_film_crops')),
        ('one_water_surface', 'sc_swale_soaks', *cs('sc_swale_soaks')),
        ('one_water_surface', 'sc_rain_fills_moat', *cs('sc_rain_fills_moat')),
        ('one_water_surface', 'sc_ice', *cs('sc_ice')),
        ('one_water_surface', 'sc_slime', *ep('slime_slip')),
        ('one_water_surface', 'sc_water_based_damp', 'src/RimMandrake/Utils/scene.py', ['accept', NS + 'scene_water_based_damp.py']),
        ('sources_and_rivers', 'sc_source_draws', *cs('sc_source_draws')),
        ('sources_and_rivers', 'sc_source_refills', *cs('sc_source_refills')),
        ('sources_and_rivers', 'sc_lake_endless', *cs('sc_lake_endless')),
        ('sources_and_rivers', 'sc_river', NS + 'river_scenes_walk.py', ['go', 'R1']),
        ('liquid_network', 'sc_one_network', *cs('sc_one_network')),
        ('liquid_network', 'sc_two_liquids_one_network', *cs('sc_two_liquids_one_network')),
        ('liquid_network', 'sc_network_panel', *cs('sc_network_panel')),
        ('liquid_network', 'sc_tank_gauges', *cs('sc_tank_gauges')),
        ('liquid_network', 'sc_pump_station_gain', *cs('sc_pump_station_gain')),
        ('liquid_network', 'sc_pool_intake_lift', *cs('sc_pool_intake_lift')),
        ('liquid_network', 'sc_pipe_down_pit_wall', *cs('sc_pipe_down_pit_wall')),
        ('liquid_network', 'sc_hose_look', *cs('sc_hose_look')),
        ('liquid_network', 'sc_tank_port_first_hose', 'src/RimMandrake/Utils/scene.py', ['accept', NS + 'scene_tank_port_first_hose.py']),
        ('liquid_network', 'sc_reel_deployed', *cs('sc_reel_deployed')),
        ('liquid_network', 'sc_sprinkler_pump', *cs('sc_sprinkler_pump')),
        ('liquid_network', 'sc_faucet_drink', *cs('sc_faucet_drink')),
        ('liquid_network', 'sc_geyser_tub', *cs('sc_geyser_tub')),
        ('liquid_network', 'sc_coating_wash', *cs('sc_coating_wash')),
        ('liquid_network', 'sc_works_rebuild_turn', *cs('sc_works_rebuild_turn')),
        ('liquid_network', 'sc_fountain_loop', *cs('sc_fountain_loop')),
        ('liquid_network', 'sc_fountain_liquids', *cs('sc_fountain_liquids')),
        ('moat_defence', 'sc_moat_walkers', *cs('sc_moat_walkers')),
        ('moat_defence', 'sc_hole_prison', CS, ['--scene', 'scene_hole_prison', '--out', '{out}']),
        ('moat_defence', 'sc_toss_flame', *cs('sc_toss_flame')),
        ('moat_defence', 'sc_canal_fire', NS + 'validation_v2.py', ['--live', '--out', '{out}']),
        ('moat_defence', 'sc_tar_sheet_fire', NS + 'tar_sheet_fire_live.py', ['--out', '{out}']),
        ('moat_defence', 'LCB_LIT_CHEMFUEL_BLAST_THROWS', NS + 'live_chemfuel_blast.py', ['--out-dir', '{outdir}']),
        ('moat_defence', 'sc_islands_walker', *cs('sc_islands_walker')),
        ('moat_defence', 'sc_hung_bridge', NS + 'suspension_bridge_proof.py', ['{out}', '--only', 'posts,under']),
        ('moat_defence', 'sc_steel_span_pawn', *cs('sc_steel_span_pawn')),
        ('moat_defence', 'sc_drawbridge_shores', *cs('sc_drawbridge_shores')),
        ('walk_and_switches', 'sc_walk_reload', *cs('sc_walk_reload')),
        ('walk_and_switches', 'sc_walk_switch', *cs('sc_walk_switch')),
        ('walk_and_switches', 'sc_walk_second_order', *cs('sc_walk_second_order')),
        ('walk_and_switches', 'sc_every_switch_off', *cs('sc_every_switch_off')),
        ('storyteller_raid', 'sc_raid_finds_its_way', *cs('sc_raid_finds_its_way')),
    ],
}

CLI = 'src/RimMandrake/Utils/northstar_driver/cli.py'


def py(chains):
    return (CLI, ['run', '--mod', 'Pyrelands', '--plan', 'src/RimMandrake/Pyrelands/northstar_plan.py', '--no-record', '--chains', chains, '--out', '{out}'])


MANIFEST['Pyrelands'] = [
    ('upwind_burn_and_front', 'sc_burn_comes_from_upwind', *py('burn_comes_from_upwind')),
    ('upwind_burn_and_front', 'sc_burn_line_walks', *py('burn_line,burn_rain_ends')),
    ('upwind_burn_and_front', 'sc_fire_catches_and_runs', *py('fire_catches_and_runs')),
    ('upwind_burn_and_front', 'sc_scorchfruit', *py('plant_census,scorchfruit_fire_born')),
    ('upwind_burn_and_front', 'sc_grass_regrows', *py('grass_cover,embergrass_regrow')),
    ('upwind_burn_and_front', 'sc_roofed_grass_declines', *py('roofed_grass_declines')),
    ('upwind_burn_and_front', 'sc_rite_hook_alone', *py('rite_hook_alone')),
    ('ash_skies_and_smoke', 'sc_one_ash_one_smoke_harm', *py('one_ash_one_smoke_harm')),
    ('ash_skies_and_smoke', 'sc_fire_dusts_ash', *py('fire_tick_effects')),
    ('ash_skies_and_smoke', 'sc_ash_watered', *py('ash_fertility_watered')),
    ('ash_skies_and_smoke', 'sc_burn_compounds', *py('fresh_burn_bonus')),
    ('ash_skies_and_smoke', 'sc_grass_seen_under_ash', *py('grass_seen_under_ash')),
    ('ash_skies_and_smoke', 'sc_three_skies', *py('cinderfall')),
    ('ash_skies_and_smoke', 'sc_no_rain', *py('no_ordinary_rain')),
    ('ash_skies_and_smoke', 'sc_smoke_weather_chokes', *py('smoke_weather_chokes')),
    ('fauna_and_fire_cast', 'sc_firehawk', *py('firehawk')),
    ('fauna_and_fire_cast', 'firehawk_first_sighting_letter', *py('firehawk_first_sighting_letter')),
    ('fauna_and_fire_cast', 'firehawk_crestfeather_yield', *py('firehawk_crestfeather_yield')),
    ('fauna_and_fire_cast', 'sc_furnace', *py('furnace_warmth')),
    ('fauna_and_fire_cast', 'sc_ashwallow', *py('burrowers')),
    ('fauna_and_fire_cast', 'sc_heat_dome', *py('heat_dome')),
    ('fauna_and_fire_cast', 'sc_ullai', *py('ullai_and_giant')),
    ('fauna_and_fire_cast', 'sc_flamefang_venom', *py('flamefang_venom')),
    ('site_roster_ruins_and_sand', 'sc_populations', *py('plant_census')),
    ('site_roster_ruins_and_sand', 'sc_foreign_arrivals', *py('foreign_arrivals')),
    ('site_roster_ruins_and_sand', 'sc_ruins', *py('ruins')),
    ('site_roster_ruins_and_sand', 'sc_sand_shovel', *py('sand_shovel')),
    ('reload_and_fire_sense', 'sc_reload_keeps_the_burn', *py('reload_keeps_the_burn')),
    ('reload_and_fire_sense', 'sc_fire_sense', *py('fire_sense')),
]


PRE = {'Pyrelands': ['python.exe', 'src/RimMandrake/Pyrelands/northstar_site.py', '--site', '1', '--fingerprint', '417df172fdb5e402', '--tag', 'v030',
                     '--reload-only', '--tile', '4326', '--map-id', '1', '--out', 'Transient/pv1_030_site_reload.json']}


def site_prefix(mod):
    """-> the name every site save of mod's PRE command starts with: NS_<Mod>_site_<k>_<fp12>_ (northstar_site.py)."""
    c = PRE[mod]
    return 'NS_%s_site_%s_%s_' % (mod, c[c.index('--site') + 1], c[c.index('--fingerprint') + 1][:12])


def pre_for(mod, sid, root='.'):
    """-> the reload command for scene sid: its standing save (the bay of that name in the mod's
    design/concepts/<Mod>/version/range_saves.json, by range_saves.py adopt), else PRE's registered site.
    Danger guarded: every scene reloaded one save, the natural site with the biome's wild cast, quiet scenes included
    (Steve1 2026-12-15; selftest_pyrelands_standing_saves.py)."""
    cmd = list(PRE[mod])
    try:
        doc = json.load(open(os.path.join(root, 'design', 'concepts', mod, 'version', 'range_saves.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return cmd
    prefix = site_prefix(mod)
    for row in doc.get('saves') or []:
        if row.get('save', '').startswith(prefix) and any(b.get('name') == sid for b in row.get('bays') or []):
            cmd[cmd.index('--tag') + 1] = row['save'][len(prefix):]
            break
    return cmd


def has_keeper(row):
    hold = row.get('hold') or {}
    return bool(row.get('triggered') and hold.get('save') and hold.get('save_bytes') and not hold.get('save_error'))


def run_timed(cmd, limit):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=limit), None
    except subprocess.TimeoutExpired as ex:
        # TimeoutExpired carries bytes even in text mode.
        out = (ex.stdout or b'').decode('utf-8', 'replace')
        err = (ex.stderr or b'').decode('utf-8', 'replace')
        reason = 'timeout after %ds running %s' % (limit, cmd[1])
        return subprocess.CompletedProcess(cmd, 124, out, err + '\n' + reason), reason


def record_timeout(shots_wsl, label, name, start, reason, result_file=None):
    row = {'label': label, 'name': name, 'triggered': False, 'hold': {}, 'error': reason, 'exit': 124,
           'started': time.strftime('%H:%M:%S', time.localtime(start)), 'ended': time.strftime('%H:%M:%S'),
           'wall_s': round(time.time() - start, 1), 'split_s': {}, 'calls': {}, 'result_file': result_file}
    with open(os.path.join(shots_wsl, 'sitting.jsonl'), 'a', encoding='utf-8') as report:
        report.write(json.dumps(row) + '\n')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('mod')
    ap.add_argument('--only', default='')
    ap.add_argument('--shots', default=None)
    ap.add_argument('--tries', type=int, default=2)
    ap.add_argument('--hold-on', default='')
    ap.add_argument('--hold-at-end', action='store_true', help='for a chain that never advances the clock: hold when its script ends')
    a = ap.parse_args()
    # one driver: the reload before a scene and the scene's own chain (which may load a fresh map itself) share a
    # lineage, so the bridge guard does not refuse the chain's load as another client's under 10 s after the reload
    # (Steve1 2026-12-15, sc_smoke_weather_chokes UNMEASURED; selftest_pyrelands_standing_saves.py)
    import bridge_concurrency_guard
    bridge_concurrency_guard.export_lineage()
    rows = MANIFEST[a.mod]
    shots = a.shots or 'D:\\ClaudeWork\\rimmandrake\\showings\\scene_sitting_%s_20261214' % a.mod
    shots_wsl = subprocess.run(['wslpath', '-u', shots], capture_output=True, text=True, timeout=SHORT_LIMIT_S).stdout.strip()
    os.makedirs(shots_wsl + '/logs', exist_ok=True)
    only = [x for x in a.only.split(',') if x]
    order = []
    for r in rows:
        if r[0] not in order:
            order.append(r[0])
    for sc, sid, script, args in rows:
        if only and sid not in only:
            continue
        n = order.index(sc) + 1
        name = 'SITTING_%s_%d_%s_%s' % (a.mod, n, sc, sid)
        for t in range(1, a.tries + 1):
            label = '%s try %d' % (sid, t)
            keeper = name if t == 1 else name + '_try%d' % t
            stem = sid + '_' + uuid.uuid4().hex
            result_file = stem + '.json' if '{out}' in args else None
            out = shots + '\\' + stem
            args2 = [x.replace('{out}', out + '.json').replace('{outdir}', out + '_out') for x in args]
            if a.mod in PRE:                          # the pipeline's own route: reload the scene's standing save before each chain
                t1 = time.time()
                q, timeout = run_timed(pre_for(a.mod, sid), SHORT_LIMIT_S)
                open('%s/logs/%s_reload_try%d.log' % (shots_wsl, sid, t), 'w', encoding='utf-8').write(q.stdout + '\n--- stderr\n' + q.stderr)
                open(shots_wsl + '/reloads.jsonl', 'a').write(json.dumps({'scene': sid, 'try': t, 'rc': q.returncode, 'wall_s': round(time.time() - t1, 1), 'at': time.strftime('%H:%M:%S')}) + '\n')
                print('  reload of the site fixture for %s: rc %s %.0fs' % (sid, q.returncode, time.time() - t1), flush=True)
                if timeout:
                    record_timeout(shots_wsl, label, keeper, t1, timeout)
                    continue
            cmd = ['python.exe', 'src/RimMandrake/Utils/scene_sitting.py', '--name', keeper, '--shots', shots,
                   '--report', shots + '\\sitting.jsonl', '--label', label]
            if result_file:
                cmd += ['--result-file', result_file]
            if a.hold_on:
                cmd += ['--hold-on', a.hold_on]
            if a.hold_at_end:
                cmd += ['--hold-at-end']
            cmd += ['--', script] + args2
            t0 = time.time()
            p, timeout = run_timed(cmd, SCENE_LIMIT_S)
            log = '%s/logs/%s_try%d.log' % (shots_wsl, sid, t)
            open(log, 'w', encoding='utf-8').write('CMD: %s\n--- rc %s, %.1fs\n%s\n--- stderr\n%s' % (' '.join(cmd), p.returncode, time.time() - t0, p.stdout, p.stderr))
            if timeout:
                record_timeout(shots_wsl, label, keeper, t0, timeout, result_file)
            last = [] if timeout else [l for l in p.stdout.splitlines() if l.startswith('{"name"')]
            if not last:
                probe = ['python.exe', 'src/RimMandrake/Utils/rimbridge_client.py', '--call',
                         'rimbridge/get_bridge_status', '--yes-i-know-this-is-live']
                launch = ['python3', 'src/RimMandrake/Utils/game_instance.py', 'launch', '--wait',
                          os.environ.get('RM_SITTING_GAME', 'Steve2')]
                with open(log, 'a', encoding='utf-8') as recovery:
                    for command in (probe, launch):
                        result, _ = run_timed(command, SHORT_LIMIT_S)
                        print(command, result.returncode, result.stdout, result.stderr, file=recovery)
                        if result.returncode == 0:
                            break
            row = json.loads(last[-1]) if last else {}
            print('%-45s try %d rc %s triggered %s wall %s err %s' % (sid, t, p.returncode, row.get('triggered'), row.get('wall_s'), (row.get('error') or '')[:100]), flush=True)  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            if has_keeper(row):
                break


if __name__ == '__main__':
    main()
