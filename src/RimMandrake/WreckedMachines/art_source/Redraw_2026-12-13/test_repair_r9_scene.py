import copy
import json
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import repair_r9_scene


class RepairGuards(unittest.TestCase):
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

    def test_clear_r9_requires_exact_owned_objects_and_complete_census(self):
        good = {'success': True, 'things': [{'id': 'machine'}, {'id': 'book'}],
                'countMatched': 2, 'countReturned': 2, 'truncated': 0}
        repair_r9_scene.require_owned_r9(good, {'machine', 'book'})
        for bad in (dict(good, things=good['things']+[{'id':'VoidMonolith18489'}]),
                    dict(good, countMatched=3), dict(good, truncated=1),
                    dict(good, things=[{'id':'book'}])):
            with self.assertRaises(RuntimeError):
                repair_r9_scene.require_owned_r9(bad, {'machine', 'book'})

    def test_reloaded_graphic_read_rejects_changed_texture_or_location(self):
        row = dict(id='machine', defName='M', cell={'x': 96, 'z': 56},
                   textureName='M_east', textureSize={'w':768,'h':768}, badTex=False)
        good = {'success':True, 'isCompleteList':True, 'things':[row]}
        repair_r9_scene.require_same_graphics([row], good)
        for changed in (dict(row, cell={'x':95,'z':56}),dict(row,textureName='wrong')):
            with self.assertRaises(RuntimeError):
                repair_r9_scene.require_same_graphics([row],dict(good,things=[changed]))

if __name__ == '__main__': unittest.main()
