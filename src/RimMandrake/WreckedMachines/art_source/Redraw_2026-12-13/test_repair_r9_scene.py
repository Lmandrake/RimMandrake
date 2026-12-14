import copy
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import repair_r9_scene
from repair_r9_scene import relocated_grid, require_clear


class RepairGuards(unittest.TestCase):
    def test_translates_owned_grid_without_mutating_historical_record(self):
        old = {'key': 'R9', 'rect': [84,44,32,32], 'cells': [dict(x=96,z=56,thingId='owned',grade='kludged')]}
        frozen = copy.deepcopy(old)
        new = relocated_grid(old, [48,216,32,32])
        self.assertEqual(old, frozen)
        self.assertEqual((new['cells'][0]['x'],new['cells'][0]['z']), (60,228))
        self.assertNotIn('thingId',new['cells'][0])

    def test_clear_site_rejects_protected_building_item_pawn_and_partial_read(self):
        for row in ({'def':'VoidMonolith'}, {'def':'Steel'}, {'def':'Human'}):
            with self.assertRaises(RuntimeError): require_clear({'success':True,'things':[row]}, {'success':True,'pawns':[]})
        for reply in ({}, {'success':False,'things':[]}, {'success':True,'things':[],'truncated':True}):
            with self.assertRaises(RuntimeError): require_clear(reply, {'success':True,'pawns':[]})
        with self.assertRaises(RuntimeError): require_clear({'success':True,'things':[]}, {'success':True,'pawns':[{'id':'Human1'}]})
        require_clear({'success':True,'things':[]}, {'success':True,'pawns':[]})

    def test_post_load_identity_advances_only_the_copied_tick_record(self):
        old = {'runtime_graphics_all_lines': {'ticksGame': 14001}, 'grids': [{'key': 'R9'}]}
        frozen = copy.deepcopy(old)
        post = repair_r9_scene.post_load_record(old)
        self.assertEqual(old, frozen)
        self.assertEqual(post['runtime_graphics_all_lines']['ticksGame'], 14002)
        self.assertEqual(post['grids'], old['grids'])
        with self.assertRaises(RuntimeError):
            repair_r9_scene.post_load_record({'runtime_graphics_all_lines': {'ticksGame': None}})

    def test_old_site_rejects_partial_census_before_map_mutation(self):
        record = {
            'runtime_graphics_all_lines': {'ticksGame': 14001},
            'grids': [{'key': 'R9', 'line': 'machine', 'rect': [84, 44, 32, 32],
                       'cells': [{'thingId': 'owned'}]}],
            'reads': [{'line': 'machine', 'human': {'pawns': [{'id': 'Human1'}]}}],
        }
        modules = dict(
            reviewmap=SimpleNamespace(LiveBridge=Mock(), SAVES=None),
            game_paths=SimpleNamespace(MODS_CONFIG=None),
            validation=SimpleNamespace(),
            walk_build=SimpleNamespace(),
        )
        for census in (
            {'success': True, 'things': [{'id': 'owned'}], 'truncated': 1,
             'countMatched': 2, 'countReturned': 1},
            {'success': True, 'things': [{'id': 'owned'}], 'truncated': 0,
             'countMatched': 2, 'countReturned': 1},
            {'success': True, 'things': {}},
        ):
            with self.subTest(census=census):
                bridge = Mock()
                bridge.call.side_effect = [
                    {'count': 27, 'signs': [{'title': 'SIGN R9 machine', 'id': 'book'}]},
                    census,
                    AssertionError('repair proceeded past an incomplete ownership census'),
                ]
                with patch.dict(sys.modules, modules), patch.object(sys, 'path', sys.path[:]), \
                        patch.object(Path, 'read_text', return_value=json.dumps(record)), \
                        patch.object(Path, 'read_bytes', return_value=json.dumps(record).encode()), \
                        patch.object(Path, 'mkdir'), patch.object(repair_r9_scene, 'verify_resume'), \
                        patch.object(repair_r9_scene, 'AuditBridge', return_value=bridge):
                    with self.assertRaisesRegex(RuntimeError, 'old R9'):
                        repair_r9_scene.main()

    def test_clear_site_rejects_mismatched_counts_without_truncation_flag(self):
        things = {'success': True, 'things': [], 'truncated': False,
                  'countMatched': 1, 'countReturned': 0}
        with self.assertRaises(RuntimeError):
            require_clear(things, {'success': True, 'pawns': []})

    def test_only_live_classified_plant_and_filth_may_be_cleared(self):
        reply = {'success':True,'things':[{'def':'Plant_Grass'}, {'def':'Filth_RubbleRock'}]}
        require_clear(reply, {'success':True,'pawns':[]}, {'Plant_Grass':'Plant', 'Filth_RubbleRock':'Filth'})
        with self.assertRaises(RuntimeError):
            require_clear(reply, {'success':True,'pawns':[]}, {'Plant_Grass':'Plant'})

if __name__ == '__main__': unittest.main()
