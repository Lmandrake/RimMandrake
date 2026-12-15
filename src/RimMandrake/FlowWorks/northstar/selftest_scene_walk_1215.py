"""selftest_scene_walk_1215.py - offline checks of the FlowWorks live-test repairs of the scene walk of 2026-12-15
(design/RimMandrake/scene_walk_FlowWorks_2026-12-15.md). Each case names the planted fault it turns red on.

    python3 src/RimMandrake/FlowWorks/northstar/selftest_scene_walk_1215.py

Cases:
  works_approved_one_source  sc_works_rebuild_turn reads the approved footprints from RM_WorksFootprintMath.ApprovedSpecs,
                             and they equal the <size> of every grade's def. Planted: the scene's old copy (tar refinery
                             2x4) disagrees with the defs. Even a current copy misses a change injected into ApprovedSpecs.
  raid_scene_stops_on_pause  sc_raid_finds_its_way loads nothing while raid tests are paused: raid_paused_why gives the
                             pause's words for the raid scene, None for a scene with no raid and None when the pause is
                             lifted. A site load before the CLI returns UNMEASURED turns the case red.
  film_canal_inside_reach    sc_canal_film_crops fills its 4-notch canal so that, after a day's draw (930 dL a square
                             measured, 0.1 notch; taken as 0.2), the water still stands within one notch of the ground,
                             the film's reach line (RM_FilmMath.MaxDryWallDl, read from the C# source). Red on the old
                             fill of 1.5 m, which started exactly on the line.
  b4_access_alone            live_session --b4 access runs only B4's access generator (sc_ways_out); no flag runs all seven
                             with the dehydration ride; an unknown name refuses. Red if the scheduler gets extra generators.
  site_loaded_once           B7 resumes on the map staged by B4. Reloading the original site erases the staged pits.
  v2_phases_alone            validation_v2 --phases X runs the preflight, the site paint and phase X only (sc_canal_fire's
                             claim X10), in suite order; no flag runs every phase; an unknown phase refuses. Red on the
                             CLI dispatching the full suite despite --phases X.
  table_commands_run         every stage-6 command of the test table normalises to an argv (sitting_step), carries no
                             shell $(...) (the runners pass argv, so the text reached argparse whole: rc 2 on nine checks),
                             and sc_river names its verb and scene. Red on the table of before 2026-12-15.
  checks_load_their_map      every stage-6 check run by a script that stages on fixed squares or a site names the saved
                             map it loads (--site-save / --site / --save): the current map held earlier runs' pawns (sc_hung_bridge
                             UNMEASURED 4 in 4) or a walk save (the sluice trench was dug among its stations). Red on the
                             table of before 2026-12-15.
  walk_save_closes_dialogs   walk_save.load loads with the mod header ignored, closes each stacked new-faction dialog and
                             stops; a failed load and a close that never empties are problems. Planted: a close that
                             always reports one closed must end as a problem, not loop.
  hung_bridge_b_drafted      sc_hung_bridge drafts pawn b before a's 900-tick order (b wandered off undrafted: UNMEASURED 3 in
                             3 on the calm site). Red on the suspension_bridge_proof.py of before 2026-12-15.
"""
import importlib.util
import json
import re
import sys
from contextlib import ExitStack, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import concept_scenes as C  # noqa: E402

DEFS = HERE.parent / 'Defs/Machinery'
OLD_TABLE = {'RM_PumpingStation': (3, 3), 'RM_DetoxWorks': (3, 3), 'RM_DesalPlant': (4, 3), 'RM_TarRefinery': (2, 4)}


def def_sizes(folder=DEFS):
    """{defName: (w, h)} of every ThingDef under FOLDER, a <size> inherited through Name/ParentName when not its own."""
    import xml.etree.ElementTree as ET
    by_name, defs = {}, []
    for f in sorted(Path(folder).glob('*.xml')):
        for el in ET.parse(f).getroot().iter('ThingDef'):
            sz = el.findtext('size')
            rec = {'parent': el.get('ParentName'), 'size': sz.strip() if sz else None, 'defName': el.findtext('defName')}
            if el.get('Name'):
                by_name[el.get('Name')] = rec
            if rec['defName']:
                defs.append(rec)
    out = {}
    for rec in defs:
        r, seen = rec, 0
        while r and not r['size'] and seen < 10:
            r, seen = by_name.get(r['parent']), seen + 1
        if r and r['size']:
            w, h = re.findall(r'\d+', r['size'])[:2]
            out[rec['defName']] = (int(w), int(h))
    return out


def approved_mismatches(table, sizes):
    """Every (defName, approved, def size) where a graded def of a work disagrees with TABLE."""
    bad = []
    for base, want in table.items():
        for grade in C.WRT_GRADES:
            got = sizes.get('%s_%s' % (base, grade))
            if got != want:
                bad.append(('%s_%s' % (base, grade), want, got))
    return bad


def works_verdict(scenes, sizes):
    import validation_core as V
    stage = Mock()
    readings = ['WORKS']
    for base, turns in C.WRT_TURNS:
        for rot in turns:
            w, h = sizes[base]
            if rot % 2:
                w, h = h, w
            readings.append(f'WORKT base={base} rot={rot} minX=0 minZ=0 w={w} h={h} label=Refurbished')
    stage.sc.return_value = '|'.join(readings)
    with patch.object(scenes, '_Stage', return_value=stage), patch.object(V, 'tap_start') as tap:
        tap.return_value.lost = 0
        scenes.scene_works_rebuild_turn(Mock(), Mock(), Mock(), {})
    return [(call.args[1], call.kwargs['unmeasured']) for call in stage.row.call_args_list
            if call.args[0] == 'WRT_footprints_approved']


def case_works_approved_one_source():
    sizes = def_sizes()
    real = approved_mismatches(C.WRT_APPROVED, sizes)
    planted = approved_mismatches(OLD_TABLE, sizes)
    # Import a separate scene with a different ApprovedSpecs input so a matching local copy goes red.
    changed = dict(C.WRT_APPROVED)
    width, height = changed['RM_TarRefinery']
    changed['RM_TarRefinery'] = (width + 1, height)
    specs = '\n'.join(f'new WorksSpec {{ BaseName = "{base}", Width = {w}, Height = {h} }},'
                      for base, (w, h) in changed.items())
    source = HERE.parent / 'Source/Machinery/RM_WorksFootprintMath.cs'
    read = Path.read_text

    def read_specs(path, *args, **kwargs):
        return specs if path == source else read(path, *args, **kwargs)

    scenes = importlib.util.module_from_spec(C.__spec__)
    with patch.object(sys, 'path', sys.path.copy()), patch.object(Path, 'read_text', read_specs):
        C.__spec__.loader.exec_module(scenes)
    match = works_verdict(scenes, changed)
    stale = works_verdict(scenes, C.WRT_APPROVED)
    ok = (not real and len(C.WRT_APPROVED) == 4 and bool(planted)
          and match == [(True, False)] and stale == [(False, False)])
    return ok, f'def mismatches {real[:2]}, old table {len(planted)}, changed spec {match}, stale size {stale}'


def case_raid_scene_stops_on_pause():
    reason = 'PAUSED: raid tests wait for the tools'
    paused = Mock(return_value=reason)
    lifted = Mock(return_value=None)
    a = C.raid_paused_why('scene_raid_finds_its_way', refusal=paused)
    b = C.raid_paused_why('scene_fill_front', refusal=paused)
    c = C.raid_paused_why('scene_raid_finds_its_way', refusal=lifted)
    rows = C.RAID_SCENES.get('scene_raid_finds_its_way') or ()
    import rimbridge_client as RC
    import test_site_saves as sites
    import validation_core as V
    with TemporaryDirectory() as folder, redirect_stdout(StringIO()), ExitStack() as stack:
        out = Path(folder) / 'raid.json'
        stack.enter_context(patch.object(sys, 'argv', [C.__file__, '--scene', 'scene_raid_finds_its_way', '--out', str(out)]))
        stack.enter_context(patch.object(RC, '_raid_refusal', paused))
        bridge = stack.enter_context(patch.object(V, 'Bridge'))
        load = stack.enter_context(patch.object(sites, 'load_site', return_value={'verified': False}))
        rc = C.main()
        result = json.loads(out.read_text(encoding='utf-8'))
    expected = [{'id': rid, 'status': 'UNMEASURED', 'kind': 'HARNESS', 'detail': reason} for rid in rows]
    ok = (a == reason and b is None and c is None and len(rows) == 3
          and rc == 2 and result['status'] == 'UNMEASURED' and result['rows'] == expected
          and not load.called and not bridge.return_value.call.called)
    return ok, f'paused {a!r}, no raid {b!r}, lifted {c!r}, loads {load.call_count}, CLI {rc}, rows match {result.get("rows") == expected}'


def case_v2_phases_alone():
    import validation_v2 as V2
    one = V2.phases_to_run('X')
    every = V2.phases_to_run(None)
    try:
        V2.phases_to_run('Q')
        refused = False
    except SystemExit:
        refused = True
    import test_site_saves as sites
    calls = []
    with TemporaryDirectory() as folder, redirect_stdout(StringIO()), ExitStack() as stack:
        stack.enter_context(patch.object(V2, 'RealBridge', V2.MockBridge))
        stack.enter_context(patch.object(V2, 'run_identity_module', return_value=None))
        stack.enter_context(patch.object(sites, 'load_site', return_value={'verified': True}))
        stack.enter_context(patch.dict(sys.modules, status=Mock(mod_hash=lambda mod: None, run_manifest=lambda *args: {})))
        for phase in V2.PHASES:
            stack.enter_context(patch.object(V2, 'phase_' + phase, lambda live, args, name=phase: calls.append(name)))
        rc = V2.main(['--live', '--phases', 'X', '--out', str(Path(folder) / 'validation.json')])
    ok = one == ('L', 'site', 'X') and every == V2.PHASES and refused and rc == 0 and tuple(calls) == one
    return ok, f'X calls {calls}, none {len(every)} phases, unknown refused={refused}'


def film_fill_ok(fill_m, notches=4, draw_notches=0.2):
    src = (HERE.parent / 'Source/RM_FilmMath.cs').read_text(encoding='utf-8')
    rule = re.search(r'MaxDryWallDl\s*=\s*RM_Volume\.UnitsPerLevel', src)
    if not rule:
        raise AssertionError('MaxDryWallDl is no longer one notch: re-read RM_FilmMath.ReachFor')
    below = notches - fill_m / 0.5 + draw_notches          # notches of dry wall at the day's end
    return below <= 1.0 and fill_m <= notches * 0.5


def case_film_canal_inside_reach():
    ok = film_fill_ok(C.FILM_CANAL_FILL_M) and not film_fill_ok(1.5)
    return ok, 'fill %.2f m: inside reach %s; old 1.5 m: %s' % (C.FILM_CANAL_FILL_M, film_fill_ok(C.FILM_CANAL_FILL_M),
                                                                 film_fill_ok(1.5))


def case_b4_access_alone():
    import live_session as LS
    def scheduled(selection):
        session = Mock(mock=True, timing={}, env={}, site_bad={})
        session.args.b4 = selection
        with patch.object(LS, 'clear_zone'), patch.object(LS, 'run_shared_with_stop', return_value=({}, 0)) as run:
            LS.b4_shared(session)
        return set(run.call_args.args[1])

    one, every = scheduled('access'), scheduled('')
    try:
        scheduled('acess')
        refused = False
    except SystemExit:
        refused = True
    ok = one == {'access'} and every == {'covers', 'access', 'digdepth', 'reservoir', 'grenade', 'raillip', 'ride'} and refused
    return ok, f'access scheduled {sorted(one)}, default {sorted(every)}, unknown refused={refused}'


def case_site_loaded_once():
    import live_session as LS
    game = {}
    sites = Mock()

    def load_site(call, name):
        game.clear()
        return dict(save=name, verified=True)

    def stage(session):
        game['pit'] = True
        session.pawns['rescue'] = 42

    sites.load_site.side_effect = load_site
    with TemporaryDirectory() as folder, redirect_stdout(StringIO()), ExitStack() as stack:
        args = ['--site', 'calm', '--state', str(Path(folder) / 'state.json'), '--chunk-s', '1', '--only', 'B4,B7']
        walk = Mock()
        walk.make_walk.return_value.call.return_value = {'ticksGame': 100}
        stack.enter_context(patch.dict(sys.modules, runner=Mock(), fw_walk_common=walk, test_site_saves=sites))
        stack.enter_context(patch.object(LS, 'b4_shared', stage))
        reload_map = stack.enter_context(patch.object(LS, 'b7_reload'))
        stack.enter_context(patch.object(LS, 'write_driver_result'))
        first = LS.main(args)
        second = LS.main(args)
        resumed = reload_map.call_args.args[0]
    loads = sites.load_site.call_count
    ok = ((first, second) == (3, 0) and loads == 1 and game.get('pit') is True
          and resumed.pawns.get('rescue') == 42 and resumed.env['site']['save'] == 'calm')
    return ok, f'chunk exits {first}, {second}, site loads {loads}, pit preserved {bool(game)}'


TABLE = HERE.parents[3] / 'design/concepts/FlowWorks/version/test_table.json'
MAP_SCRIPTS = {'extension_proof.py': '--site-save', 'suspension_bridge_proof.py': '--site-save', 'live_session.py': '--site',
               'live_sluice_panel_seal.py': '--site-save', 'river_scenes_walk.py': '--site-save',
               'pit_look_1114_live.py': '--save', 'water_one_surface_live.py': '--save'}


def stage6(table=None):
    t = table if table is not None else json.loads(TABLE.read_text(encoding='utf-8'))
    return {k: v for k, v in t['tests'].items() if str(v.get('stage')) == '6'}


def table_problems(rows):
    sys.path.insert(0, str(HERE.parents[1] / 'Utils'))
    import sitting_step as SS
    bad = []
    for k, v in rows.items():
        cmd = v.get('command') or ''
        if '$(' in cmd:
            bad.append((k, 'shell $( in the command'))
            continue
        argv, note = SS.normalize_command(cmd, 'ArchBig', entry=v.get('entry'), out_dir='D:/x/out', out_base='D:/x/o')
        if not argv:
            bad.append((k, 'no argv: %s' % note))
        elif 'river_scenes_walk.py' in cmd:
            import river_scenes_walk as river
            if 'go' not in argv:
                bad.append((k, 'river walk with no verb'))
            else:
                scene = argv.index('go') + 1
                if scene >= len(argv) or argv[scene].upper() not in river.RUN:
                    bad.append((k, 'river walk with no valid scene after go'))
    return bad


def case_table_commands_run():
    rows = stage6()
    bad = table_problems(rows)
    planted = dict(rows)
    k = next(iter(planted))
    planted[k] = dict(planted[k], command='python.exe x.py --out D:/a/b_$(date +%Y%m%dT%H%M%S).json')
    missing = {'sc_river': dict(rows['sc_river'], command=rows['sc_river']['command'].replace('go R1', 'go'))}
    caught = table_problems(missing)
    ok = not bad and bool(table_problems(planted)) and caught == [('sc_river', 'river walk with no valid scene after go')]
    return ok, f'{len(rows)} commands, problems {bad[:3]}, missing scene {caught}'


def map_problems(rows):
    bad = []
    for k, v in rows.items():
        cmd = v.get('command') or ''
        for script, flag in MAP_SCRIPTS.items():
            if script in cmd and (flag + ' ') not in cmd:
                bad.append((k, script, flag))
    return bad


def case_checks_load_their_map():
    rows = stage6()
    bad = map_problems(rows)
    seen = sorted({s for v in rows.values() for s in MAP_SCRIPTS if s in (v.get('command') or '')})
    planted = {'x': {'command': 'python.exe src/RimMandrake/FlowWorks/northstar/suspension_bridge_proof.py --only posts,under'}}
    return not bad and len(seen) == len(MAP_SCRIPTS) and map_problems(planted), 'scripts %s, problems %s' % (seen, bad[:3])


def case_walk_save_closes_dialogs():
    import walk_save as WS
    def game(load_ok, dialogs):
        left = [dialogs]
        def call(tool, a):
            if tool == 'rimworld/load_game_ready':
                return {'success': load_ok and a.get('ignoreModCompatibility') is True}
            if left[0] is None:
                return {'success': True, 'closedCount': 1}
            n = 1 if left[0] > 0 else 0
            left[0] -= n
            return {'success': True, 'closedCount': n}
        return call
    good = WS.load(game(True, 3), 'S')
    failed = WS.load(game(False, 0), 'S')
    stuck = WS.load(game(True, None), 'S', max_dialogs=5)
    ok = (good['loaded'] and good['dialogsClosed'] == 3 and not good['problem'] and failed['problem']
          and not failed['loaded'] and stuck['problem'] and stuck['dialogsClosed'] == 5)
    return ok, 'good %s, failed %s, stuck %s' % (good['dialogsClosed'], failed['problem'], stuck['problem'])


def case_close_reply():
    import walk_save as WS
    def problem(reply):
        call = Mock(side_effect=[{'success': True}, reply])
        return WS.load(call, 'S')['problem']

    empty = {'success': False, 'message': f"No open window's type name contains '{WS.FACTION_DIALOG}'."}
    errors = [problem(reply) for reply in (None, {'success': False, 'error': 'timed out'},
                                          {'success': False, 'closedCount': 0}, {'success': True})]
    return all(errors) and not problem(empty), f'close errors {errors}'


def case_wet_geyser():
    import validation_core as V
    with patch.object(V, 'Bridge'):
        import pit_look_1114_live as pit

    def readings(target):
        vents = [{'x': 21, 'z': 70}, {'x': 64, 'z': 98}, {'x': 189, 'z': 171}]
        labels = ['line=Pit Water 0.00 m', 'line=Pit Water 1.00 m Hot tub', target]
        with patch.object(pit, 'B') as bridge, patch.object(pit, 'ROWS', []), redirect_stdout(StringIO()):
            bridge.call.side_effect = [{'things': vents}] + [{'result': line} for line in labels]
            pit.hot_tub()
            return [ok for _, ok, _ in pit.ROWS]

    missing = [readings(line) for line in ('line=vanilla', None, 'line=Pit Water 0.00 m')]
    wet = readings('line=Pit Water 1.00 m Hot tub')
    broken = readings('line=Pit Water 1.00 m')
    ok = all(None in result for result in missing) and wet == [True] * 3 and broken == [True, True, False]
    return ok, f'missing {missing}, wet {wet}, missing label {broken}'


def case_river_fast_lane():
    import river_scenes_walk as river
    env = dict(size=(50, 50), terr={(25, 25): 'WaterMovingShallow'})
    results = []
    for fast in (0, 1):
        walk = Mock(rows=[])
        walk.call.side_effect = [{'success': True, 'result': f'GRID current=12 fast={fast} edge=12'}, {}]
        river.scene_R1(walk, env)
        results.append(walk.rows[0]['status'])
    return results == ['DIFFERS', 'MATCHES'], f'edge only, then fast lane {results}'


def case_bridge_origin():
    import suspension_bridge_proof as bridge
    with TemporaryDirectory() as folder, redirect_stdout(StringIO()):
        out = Path(folder) / 'posts.json'
        rc = bridge.main([str(out), '--mock', '--only', 'posts', '--origin', '150,140'])
        rows = json.loads(out.read_text())['rows']
    swing = next(r for r in rows if r['id'] == 'SB_anchor_lost_swings_from_that_end')
    return rc == 0 and swing['detail']['mock'] == 'PASS', f"exit {rc}, lane {swing['detail']['lane']}"


def case_hung_bridge_b_drafted():
    src = (HERE / 'suspension_bridge_proof.py').read_text(encoding='utf-8')
    body = src[src.index('with V.scope("UND_both"):'):]
    d = body.find('"jawa/set_draft", pawnId=b_, drafted=True')
    o = body.find('"jawa/order_pawn", pawnId=a_')
    return 0 <= d < o, 'set_draft b at %d, order a at %d' % (d, o)


CASES = [case_close_reply, case_wet_geyser, case_river_fast_lane, case_bridge_origin,
         case_table_commands_run, case_checks_load_their_map, case_walk_save_closes_dialogs, case_hung_bridge_b_drafted,
         case_works_approved_one_source, case_b4_access_alone, case_site_loaded_once, case_film_canal_inside_reach,
         case_raid_scene_stops_on_pause, case_v2_phases_alone]


def main():
    fails = 0
    for f in CASES:
        try:
            ok, why = f()
        except Exception as e:  # noqa: BLE001
            ok, why = False, 'raised %r' % e
        print('%s %s: %s' % ('PASS' if ok else 'FAIL', f.__name__[5:], why))
        fails += not ok
    print('%d/%d PASS' % (len(CASES) - fails, len(CASES)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
