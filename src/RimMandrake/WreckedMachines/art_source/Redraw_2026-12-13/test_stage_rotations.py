"""Offline staging checks; the mod's gameplay bars and checks are unchanged."""
import unittest
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import stage_rotations as S
import resume_captures as R


class RotationPlan(unittest.TestCase):
    def test_dump_tooling_tier_preserves_entire_small_list(self):
        sys.path.insert(0, str(S.REPO / 'src/RimMandrake/Utils'))
        import modset_builder as M
        self.assertEqual(set(M.TIERS['wreckedmachines_art_review']['want']),
                         set(M.TIERS['wreckedmachines_solo']['want']) | {'mandrake.rm.rimdefdump'})
        self.assertTrue(M.TIERS['wreckedmachines_art_review']['dlc'])

    def test_explicit_review_facing_is_built_and_read_back_even_for_static_base(self):
        cell = {'def': 'StaticBase', 'grade': 'original', 'rotation': 'west', 'x': 20, 'z': 30}
        class Fake:
            def call(self, tool, **kw):
                if tool == 'jawa/build_batch':
                    self.ops = kw['ops']
                    return {'success': True, 'placed': 1, 'survived': 1}
                return {'things': [{'id': 'StaticBase1', 'def': 'StaticBase', 'x': 20, 'z': 30, 'rot': 3}]}
        b = Fake()
        S.place_grid(b, {'rect': [16, 26, 32, 32], 'cells': [cell]})
        self.assertEqual(b.ops, 'StaticBase:20,30,west')
        self.assertEqual(cell['thingId'], 'StaticBase1')

    def test_dump_requires_published_full_capture_and_copies_actual_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / 'capture'
            (src / 'defs').mkdir(parents=True)
            (src / 'manifest.json').write_text('{"mode":"all"}')
            (src / 'defs/ThingDef.json').write_text('{"defs":[]}')
            class Fake:
                def call(self, tool, **kw):
                    self.tool, self.kw = tool, kw
                    return {'success': True, 'capture': 'fresh', 'capturePath': str(src), 'manifestPresent': True}
            b = Fake()
            out = root / 'out'
            out.mkdir()
            r = S.fresh_dump(b, out)
            self.assertEqual((b.tool, b.kw), ('jawa/rimdefdump_run', {'mode': 'all'}))
            self.assertEqual((out / r['relative'] / 'defs/ThingDef.json').read_bytes(),
                             (src / 'defs/ThingDef.json').read_bytes())
            (src / 'defs/ThingDef.json').unlink()
            with self.assertRaisesRegex(RuntimeError, 'full capture'):
                S.fresh_dump(b, out)

    def test_dump_timeout_waits_for_new_complete_capture_without_reissuing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            caps = root / 'captures'
            stale = caps / 'old'
            (stale / 'defs').mkdir(parents=True)
            (stale / 'manifest.json').write_text('{}')
            (stale / 'defs/ThingDef.json').write_text('old')
            fresh = caps / 'new'
            out = root / 'out'
            out.mkdir()
            calls, reopened = [], []
            class Fake:
                def call(self, tool, **kw):
                    calls.append(tool)
                    (fresh / 'defs').mkdir(parents=True)
                    raise RuntimeError('capability.timed_out: operation did not finish within 60000 ms')
            def publish(_):
                (fresh / 'defs/ThingDef.json').write_text('actual complete defs')
                (fresh / 'manifest.json').write_text('{}')
            got = S.fresh_dump(Fake(), out, captures=caps, sleep=publish, reopen=lambda: reopened.append(True))
            self.assertEqual(calls, ['jawa/rimdefdump_run'])
            self.assertEqual(reopened, [True])
            self.assertTrue(got['recovered_timeout'])
            self.assertEqual((out / got['relative'] / 'defs/ThingDef.json').read_text(), 'actual complete defs')

    def test_dump_timeout_cannot_adopt_stale_or_unpublished_capture(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            caps = root / 'captures'
            old = caps / 'old'
            (old / 'defs').mkdir(parents=True)
            (old / 'manifest.json').write_text('{}')
            (old / 'defs/ThingDef.json').write_text('old')
            clock = iter([0, 1000])
            class Fake:
                def call(self, *a, **kw):
                    raise RuntimeError('capability.timed_out')
            with self.assertRaisesRegex(RuntimeError, 'new full capture'):
                S.fresh_dump(Fake(), root / 'out', captures=caps, sleep=lambda _: None, now=lambda: next(clock))

    def test_static_autofarmer_graphics_are_actual_public_field_reads(self):
        class Fake:
            def __init__(self): self.calls = []
            def call(self, tool, **kw):
                self.calls.append((tool, kw))
                return {'success': True, 'value': 'Graphic_Multi(Things/AutofarmerBase)'}
        b = Fake()
        r = S.static_autofarmer_graphics(b)
        self.assertEqual(set(r), {'AutofarmerBaseGraphic', 'AutofarmerMachineGraphic'})
        self.assertTrue(all(tool == 'jawa/mod_settings_field' and kw['action'] == 'get' for tool, kw in b.calls))

    def test_keeper_and_runtime_receipt_survive_dump_failure(self):
        class Fake:
            def call(self, tool, **kw):
                if tool == 'jawa/map_info': return {'mapId': 1, 'sizeX': 250, 'sizeZ': 250}
                if tool == 'jawa/thing_graphic': return {'success': True, 'isCompleteList': True, 'things': []}
                return {'success': True, 'defs': []}
        modules = {
            'walk_build': SimpleNamespace(main=lambda _: 0, _Stage=lambda *_: None),
            'reviewmap': SimpleNamespace(LiveBridge=Fake, saves_stat=lambda: {}, judge_save=lambda *_: {'ok': True}),
            'validation': SimpleNamespace(_machines=lambda _: {}, _proof=lambda *_: []),
        }
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, modules), \
                patch.object(S, 'plan', return_value=[]), patch.object(S, 'require_review_mods', return_value={}), \
                patch.object(S, 'prepare_view', return_value={}), patch.object(S, 'static_autofarmer_graphics', return_value={}), \
                patch.object(S, 'keeper', return_value={'ok': True}) as kept, \
                patch.object(S, 'fresh_dump', side_effect=RuntimeError('producer failed')):
            with self.assertRaisesRegex(RuntimeError, 'producer failed'):
                S.stage(Path(tmp), 'review')
            kept.assert_called_once()
            import json
            receipt = json.loads((Path(tmp) / 'rotation_walk.json').read_text())
            self.assertEqual(receipt['save'], {'ok': True})
            self.assertEqual(receipt['map']['mapId'], 1)

    def test_base_walk_missing_grade_is_refused_before_grid_staging(self):
        grades = {grade: 'Smelter_' + grade for grade in S.GRADES}

        class Fake:
            def call(self, tool, **kw):
                if tool == 'jawa/running_mods':
                    return {}
                if tool == 'jawa/map_info':
                    return {'mapId': 1, 'sizeX': 250, 'sizeZ': 250}
                if tool == 'jawa/thing_graphic':
                    rows = [{'id': d + '1', 'defName': d, 'badTex': False,
                             'textureName': d, 'textureSize': {'w': 512, 'h': 512}}
                            for grade, d in grades.items() if grade != 'refurbished']
                    return {'success': True, 'isCompleteList': True, 'things': rows}
                raise AssertionError('incomplete walk reached staging call ' + tool)

        modules = {
            'walk_build': SimpleNamespace(main=lambda _: 0, _Stage=lambda *_: None),
            'reviewmap': SimpleNamespace(LiveBridge=Fake, saves_stat=lambda: {},
                                         judge_save=lambda *_: {'ok': True}),
            'validation': SimpleNamespace(_machines=lambda _: {'smelter': grades}),
        }
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, modules), \
                patch.object(S, 'require_review_mods'), patch.object(S, 'prepare_view'), \
                patch.object(S, 'lines', return_value={'smelter': grades}):
            with self.assertRaisesRegex(RuntimeError, 'original walk lacks.*Smelter_refurbished'):
                S.stage(Path(tmp), 'review')

    def test_runtime_graphic_refuses_bad_texture_or_incomplete_read(self):
        row = {'id': 'M1', 'badTex': False, 'textureName': 'Machine_west', 'textureSize': {'w': 512, 'h': 512}}
        self.assertEqual(S.resolved_graphics({'success': True, 'isCompleteList': True, 'things': [row]}, ['M1']), [row])
        with self.assertRaisesRegex(RuntimeError, 'resolved graphic'):
            S.resolved_graphics({'success': True, 'isCompleteList': True, 'things': [dict(row, badTex=True)]}, ['M1'])
        with self.assertRaisesRegex(RuntimeError, 'resolved graphic'):
            S.resolved_graphics({'success': True, 'isCompleteList': False, 'things': [row]}, ['M1'])

    def test_return_bundle_retains_raw_full_frame_and_probe_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            full = root / 'full.png'
            full.write_bytes(b'original raw bytes')
            rows = S.copy_raw_images({'path': str(full), 'nested': [{'fullFrame': str(full)}]}, root / 'raw')
            self.assertEqual(len(rows), 1)
            self.assertEqual((root / 'raw' / rows[0]['file']).read_bytes(), full.read_bytes())

    def test_review_mod_guard_rejects_missing_dlc_zoom_editor_or_dumper(self):
        ids = ['ludeon.rimworld.' + d for d in ('royalty', 'ideology', 'biotech', 'anomaly', 'odyssey')]
        ids += ['void.charactereditor', 'owlchemist.cherrypicker', 'mandrake.rm.wreckedmachines',
                'mandrake.rm.rimdefdump', 'ray1203.simplecamerasetting']
        self.assertEqual(S.require_review_mods({'packageIds': ids})['packageIds'], ids)
        for pid in ids:
            with self.assertRaisesRegex(RuntimeError, 'mandatory'):
                S.require_review_mods({'packageIds': [p for p in ids if p != pid]})
        self.assertEqual(S.portable_path(r'D:\RimTest\art.zip'), '/mnt/d/RimTest/art.zip')
        self.assertEqual(S.portable_path(r'\\wsl.localhost\Ubuntu\home\art.zip'), '/home/art.zip')

    def test_proof_route_is_a_parseable_dump_enabled_exact_tier(self):
        sys.path.insert(0, str(S.REPO / 'src/RimMandrake/rimflow'))
        import proof_lines as P
        text = (S.REPO / 'infrastructure/state/live_proofs' /
                'RIMMANDRAKE_REDRAW_WRECKEDMACHINES_LEVELS_SMELTER_IS_PROTOTYPE.txt').read_text()
        self.assertEqual(P.clause_tier(text, 'A1'), 'wreckedmachines_art_review')
        self.assertIn('stage_rotations.py --capture-auto', P.proof_lines(text)['A1'])
        self.assertEqual(P.live_deploy(text), ['WreckedMachines', 'FlowWorks', 'RimDefDump'])
        self.assertIsNone(P.site_for(text, 'A1'))

    def test_every_facing_of_every_multifacing_machine(self):
        grids = S.plan(250, 250)
        self.assertEqual({g['line'] for g in grids}, {
            'alloyforge', 'ammopress', 'assembler', 'autofarmer', 'autoloom',
            'biofuelrefinery', 'cannery', 'conveyoroven', 'crematorium', 'distillery',
            'drill', 'fishfarm', 'granulator', 'machiningbay', 'masonrysaw',
            'mincer', 'neutroamine', 'powercell', 'smelter'})
        for grid in grids:
            pairs = {(c['grade'], c['rotation']) for c in grid['cells']}
            self.assertEqual(pairs, {(g, r) for g in S.GRADES for r in S.FACINGS})
            self.assertEqual(len(grid['cells']), 16)
            self.assertTrue(all(c['def'] for c in grid['cells']))
            by_pair = {(c['grade'], c['rotation']): c for c in grid['cells']}
            defs = [by_pair[(g, S.FACINGS[0])]['def'] for g in S.GRADES]
            self.assertEqual(len(set(defs)), len(S.GRADES), grid['line'])
            for r in S.FACINGS:
                row = [by_pair[(g, r)] for g in S.GRADES]
                self.assertEqual([c['def'] for c in row], defs, (grid['line'], r))
                self.assertEqual(len({c['z'] for c in row}), 1, (grid['line'], r))
                self.assertTrue(all(a['x'] < b['x'] for a, b in zip(row, row[1:])), (grid['line'], r))
            for g in S.GRADES:
                col = [by_pair[(g, r)] for r in S.FACINGS]
                self.assertEqual(len({c['x'] for c in col}), 1, (grid['line'], g))
                self.assertTrue(all(a['z'] < b['z'] for a, b in zip(col, col[1:])), (grid['line'], g))

    def test_smelter_facings_use_the_onboarded_def_for_each_grade(self):
        table = ET.parse(S.MOD / 'Defs/MachineLines/MachineLines_WreckedMachines.xml')
        row = table.find("./RimMandrake.WreckedMachines.RM_MachineLineDef[key='smelter']")
        self.assertIsNotNone(row)
        grid = next(grid for grid in S.plan(250, 250) if grid['line'] == 'smelter')
        for cell in grid['cells']:
            with self.subTest(grade=cell['grade'], facing=cell['rotation']):
                self.assertEqual(cell['def'], row.findtext(cell['grade']))

    def test_grid_rects_disjoint_and_clear_of_sign_and_colonist(self):
        grids = S.plan(250, 250)
        for i, a in enumerate(grids):
            ax, az, aw, ah = a['rect']
            for b in grids[i + 1:]:
                bx, bz, bw, bh = b['rect']
                self.assertTrue(
                    ax + aw <= bx or bx + bw <= ax or az + ah <= bz or bz + bh <= az,
                    (a['key'], a['rect'], b['key'], b['rect']),
                )
            markers = ((ax, az), (ax, az + ah - 1))
            for cell in a['cells']:
                self.assertGreaterEqual(cell['x'] - 3, ax, (a['key'], cell))
                self.assertLessEqual(cell['x'] + 3, ax + aw - 1, (a['key'], cell))
                self.assertGreaterEqual(cell['z'] - 3, az, (a['key'], cell))
                self.assertLessEqual(cell['z'] + 3, az + ah - 1, (a['key'], cell))
                for mx, mz in markers:
                    self.assertTrue(abs(cell['x'] - mx) > 3 or abs(cell['z'] - mz) > 3,
                                    (a['key'], (mx, mz), cell))

    def test_original_walk_stations_stay_clear(self):
        for grid in S.plan(250, 250):
            x, z, w, h = grid['rect']
            self.assertTrue(z + h <= 85 or z >= 175, grid)
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(z, 0)
            self.assertLessEqual(x + w, 250)
            self.assertLessEqual(z + h, 250)

    def test_machine_art_footprints_do_not_overlap(self):
        cells = [c for g in S.plan(250, 250) for c in g['cells']]
        for i, a in enumerate(cells):
            for b in cells[i + 1:]:
                self.assertTrue(abs(a['x'] - b['x']) >= 7 or abs(a['z'] - b['z']) >= 7,
                                (a, b))

    def test_map_that_cannot_fit_grids_is_refused(self):
        with self.assertRaises(ValueError):
            S.plan(100, 100)

    def test_capture_plan_covers_original_walk_and_every_individual_machine(self):
        originals = {'station%d' % i: [50, 90 + i, 12, 9] for i in range(8)}
        shots = S.capture_plan(originals, S.plan(250, 250))
        self.assertEqual(sum(s['kind'] == 'station' for s in shots), 8)
        self.assertEqual(sum(s['kind'] == 'grid' for s in shots), 19)
        close = [s for s in shots if s['kind'] == 'machine']
        self.assertEqual(len(close), 19 * 16)
        self.assertEqual(len({s['key'] for s in shots}), len(shots))
        for s in close:
            self.assertEqual(s['rect'], [s['cell']['x'] - 3, s['cell']['z'] - 3, 7, 7])
            self.assertGreaterEqual(s['ppc'], 96)
        self.assertEqual({(s['line'], s['grade'], s['rotation']) for s in close},
                         {(g['line'], c['grade'], c['rotation']) for g in S.plan(250, 250) for c in g['cells']})

    def test_single_facing_emanator_also_gets_four_close_grade_captures(self):
        cells = [dict(line='emanator', grade=g, rotation='north', x=20 + i * 8, z=110)
                 for i, g in enumerate(S.GRADES)]
        shots = S.capture_plan({}, [], cells)
        self.assertEqual({s['grade'] for s in shots}, set(S.GRADES))
        self.assertTrue(all(s['kind'] == 'single_machine' and s['ppc'] >= 128 for s in shots))

    def test_runtime_read_rejects_wrong_facing_or_missing_texture_binding(self):
        cell = dict(defName='Machine', def_='Machine', rotation='east', x=10, z=20, thingId='Machine1')
        cell['def'] = cell.pop('def_')
        row = {'id': 'Machine1', 'def': 'Machine', 'x': 10, 'z': 20, 'rotation': 'East'}
        self.assertEqual(S.match_cell(cell, [row])['id'], 'Machine1')
        with self.assertRaisesRegex(RuntimeError, 'facing'):
            S.match_cell(cell, [dict(row, rotation='North')])
        with self.assertRaisesRegex(RuntimeError, 'did not stand'):
            S.match_cell(cell, [])
        self.assertEqual(S.texture_bindings({'defs': [{'defName': 'Machine', 'fields': {
            'graphicData': {'texPath': 'New/Machine', 'graphicClass': 'Graphic_Multi'}}}]}, ['Machine'])['Machine']['texPath'],
            'New/Machine')
        with self.assertRaisesRegex(RuntimeError, 'binding'):
            S.texture_bindings({'defs': [{'defName': 'Machine', 'fields': {}}]}, ['Machine'])

    def test_capture_proves_pause_and_keeps_raw_camera_replies_and_image_bytes(self):
        class Fake:
            def __init__(self, drift=False, map_id=1):
                self.map_id = map_id
                self.drift, self.tick, self.calls = drift, 42, []
            def call(self, tool, **kw):
                self.calls.append((tool, kw))
                if tool == 'rimworld/get_game_info':
                    self.tick += int(self.drift)
                    return {'ticksGame': self.tick}
                if tool == 'rimworld/get_camera_state':
                    return {'mapId': self.map_id, 'rootSize': 6}
                return {'success': True}
        def shoot(b, cal, rect, padding, ppc, name, fail):
            b.call('jawa/clear_ui')
            b.call('rimworld/screenshot_cell_rect', x=rect[0], z=rect[1])
            return str(source)
        with TemporaryDirectory() as tmp:
            source = Path(tmp) / 'actual.png'
            from PIL import Image
            Image.new('RGB', (672, 672), 'tan').save(source)
            shot = {'key': 'R1_south_original', 'kind': 'machine', 'rect': [1, 2, 7, 7], 'ppc': 96}
            b = Fake()
            got = S.capture(b, Path(tmp) / 'out', [shot], shoot=shoot, calibration=object(),
                            sleep=lambda _: None, map_id=1)
            self.assertEqual(Path(got[0]['file']).read_bytes(), source.read_bytes())
            self.assertEqual(got[0]['tick_before'], got[0]['tick_after'])
            self.assertEqual(got[0]['camera']['mapId'], 1)
            self.assertTrue(any(r['tool'] == 'rimworld/screenshot_cell_rect' for r in got[0]['calls']))
            self.assertFalse(any('focus' in tool or 'fullscreen' in tool for tool, _ in b.calls))
            wrong_map = Path(tmp) / 'wrong_map'
            with self.assertRaisesRegex(RuntimeError, 'camera is on another map'):
                S.capture(Fake(map_id=2), wrong_map, [shot], shoot=shoot, calibration=object(),
                          sleep=lambda _: None, map_id=1)
            self.assertFalse((wrong_map / (shot['key'] + '.png')).exists())
            S.capture(Fake(map_id='Map_0'), Path(tmp) / 'load_id', [shot], shoot=shoot,
                      calibration=object(), sleep=lambda _: None, map_id=0)
            for unknown in ('Map_2', None, 'unknown'):
                with self.assertRaisesRegex(RuntimeError, 'camera is on another map'):
                    S.capture(Fake(map_id=unknown), Path(tmp) / 'invalid', [shot], shoot=shoot,
                              calibration=object(), sleep=lambda _: None, map_id=1)
            with self.assertRaisesRegex(RuntimeError, 'paused'):
                S.capture(Fake(True), Path(tmp) / 'drift', [shot], shoot=shoot, calibration=object(), sleep=lambda _: None, map_id=1)

    def test_resume_requires_exact_keeper_tick_config_and_standing_machine(self):
        import json,hashlib
        with TemporaryDirectory() as tmp:
            out=Path(tmp); (out/'keepers').mkdir(); (out/'saves').mkdir()
            for d in ('keepers','saves'): (out/d/'review.rws').write_bytes(b'actual keeper bytes')
            config=out/'ModsConfig.xml'; config.write_text('<ModsConfigData><activeMods><li>mod.a</li></activeMods></ModsConfigData>')
            sha=hashlib.sha256(b'actual keeper bytes').hexdigest()
            cell={'def':'M','thingId':'M1','x':2,'z':3,'rotation':'east'}
            rec={'save':{'ok':True,'name':'review'},'map':{'mapId':0},'running':{'packageIds':['mod.a']},
                 'runtime_graphics_all_lines':{'ticksGame':42},'grids':[{'rect':[0,0,8,8],'cells':[cell]}],
                 'single_facing_cells':[],'fresh_dump':{'relative':'DefDump/captures/new'}}
            dump=out/'DefDump/captures/new';(dump/'defs').mkdir(parents=True)
            (dump/'manifest.json').write_text('{}');(dump/'defs/ThingDef.json').write_text('{}')
            class Fake:
                def __init__(self, tick=42, rot=1, map_id=0):
                    self.tick, self.rot, self.map_id = tick, rot, map_id
                    self.calls = []
                def call(self,tool,**kw):
                    self.calls.append(tool)
                    if tool=='jawa/map_info':return {'mapId': self.map_id}
                    if tool=='rimworld/get_game_info':return {'ticksGame':self.tick}
                    if tool=='jawa/running_mods':return {'packageIds':['mod.a']}
                    if tool=='jawa/list_things':return {'things':[{'def':'M','id':'M1','x':2,'z':3,'rot':self.rot}]}
                    return {'success':True}
            with patch.object(R,'require_review_mods',side_effect=lambda r:r):
                b=Fake();R.verify_resume(b,out,rec,sha,out/'saves',config)
                from repair_r9_scene import post_load_record
                post = post_load_record(rec)
                R.verify_resume(Fake(tick=43),out,post,sha,out/'saves',config)
                for wrong in (42, 44):
                    with self.assertRaisesRegex(RuntimeError, 'tick'):
                        R.verify_resume(Fake(tick=wrong),out,post,sha,out/'saves',config)
                self.assertFalse(any(t in b.calls for t in ('jawa/build_batch','jawa/rimdefdump_run','rimworld/load_game')))
                with self.assertRaisesRegex(RuntimeError, 'resume is on another map'):
                    R.verify_resume(Fake(map_id=1), out, rec, sha, out/'saves', config)
                with self.assertRaisesRegex(RuntimeError,'tick'):R.verify_resume(Fake(tick=43),out,rec,sha,out/'saves',config)
                with self.assertRaisesRegex(RuntimeError,'facing'):R.verify_resume(Fake(rot=2),out,rec,sha,out/'saves',config)
                config.write_text('<ModsConfigData><activeMods><li>mod.b</li></activeMods></ModsConfigData>')
                with self.assertRaisesRegex(RuntimeError,'config'):R.verify_resume(Fake(),out,rec,sha,out/'saves',config)
                (out/'keepers/review.rws').write_bytes(b'wrong keeper')
                with self.assertRaisesRegex(RuntimeError,'keeper'):R.verify_resume(Fake(),out,rec,sha,out/'saves',config)


if __name__ == '__main__':
    unittest.main()
