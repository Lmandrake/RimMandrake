#!/usr/bin/env python3
"""Quiet-range behaviour against a fake game; no live state is written."""
import copy
import tempfile
import unittest
from pathlib import Path
import scene_range as R


def census():
    return dict(fires=[], hostiles=[], downed=[], things=['wall1'], errors=[], weather='Clear')


def spec():
    return dict(mod='Example', null_ticks=120, scenes=[
        dict(name='quiet', bars=['a', 'b'], disturbs=['none'], size=[20, 20], interferers=['fire', 'hostile']),
        dict(name='burn', bars=['c'], disturbs=['fire'], size=[20, 20], interferers=['fire'])])


class Game:
    def __init__(self):
        self.calls = []
        self.state = census()
    def build(self, bays): self.calls.append(('build', bays))
    def load(self, save): self.calls.append(('load', save))
    def quiet(self, scene=None): self.calls.append(('quiet', scene))
    def snapshot(self): return copy.deepcopy(self.state)
    def advance(self, ticks): self.calls.append(('advance', ticks))
    def save(self, save): self.calls.append(('save', save)); return {'save': save, 'confirmed': True}
    def stage(self, scene, bay): self.calls.append(('stage', scene['name'])); return scene
    def read(self, scene, staged):
        self.calls.append(('read', scene['name']))
        return {bar: dict(value='FAIL', evidence='planted mod fault') for bar in scene['bars']}


class RangeTests(unittest.TestCase):
    def test_null_names_interferers(self):
        self.assertEqual(R.null_reading(census(), census())['state'], 'PASS')
        for key, name, value in [('fires', 'fire', ['Fire1']), ('hostiles', 'hostile', ['Raider1']),
                                 ('downed', 'downed', ['Pawn1']), ('errors', 'error', ['exception']),
                                 ('weather', 'weather', 'Rain'), ('things', 'new thing', ['wall1', 'sapling'])]:
            after = dict(census(), **{key: value})
            self.assertIn(name, ' '.join(R.null_reading(census(), after)['interferers']))
        planted = dict(census(), fires=['opening_front'])
        self.assertIn('fire', ' '.join(R.null_reading(planted, planted)['interferers']))
        self.assertNotEqual(R.null_reading({}, {})['state'], 'PASS')

    def test_fire_bays_are_separated(self):
        bays = R.layout(spec()['scenes'])
        quiet, fire = bays
        self.assertGreaterEqual(fire['rect'][0] - (quiet['rect'][0] + quiet['rect'][2]), 2 * R.FIREBREAK)
        self.assertEqual(fire['firebreak'], R.FIREBREAK)
        self.assertEqual(fire['terrain'], 'Granite_Rough')
        self.assertEqual(fire['wall'], 'BlocksGranite')

    def test_fingerprint_changes(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'def.xml'; p.write_text('<Def value="1"/>')
            before = R.fingerprint([p], {'mods': ['core'], 'defs': {'Wall': 'one'}})
            p.write_text('<Def value="2"/>')
            self.assertNotEqual(before, R.fingerprint([p], {'mods': ['core'], 'defs': {'Wall': 'one'}}))
            self.assertNotEqual(before, R.fingerprint([p], {'mods': ['core', 'dlc'], 'defs': {'Wall': 'one'}}))
            game = Game()
            R.prepare(game, spec(), {'fingerprint': 'old', 'save': 'stale'}, 'new')
            self.assertEqual(game.calls[0][0], 'build')
            self.assertNotIn(('load', 'stale'), game.calls)

    def test_rehearsal_records_each_bar(self):
        game = Game()
        out = R.rehearse(game, spec(), 'hash')
        self.assertEqual(out['state'], 'COMPLETE')
        self.assertEqual(set(out['scenes']['quiet']['readings']), {'a', 'b'})
        self.assertGreaterEqual(out['scenes']['quiet']['wall_seconds'], 0)
        self.assertTrue(out['saved']['confirmed'])
        self.assertNotIn('verdict', out)
        self.assertLess(next(i for i, c in enumerate(game.calls) if c[0] == 'save'),
                        next(i for i, c in enumerate(game.calls) if c[0] == 'read'))
        game.read = lambda scene, staged: {}
        self.assertEqual(R.rehearse(game, spec(), 'hash')['state'], 'INCOMPLETE')

    def test_failed_null_never_runs_scene(self):
        game = Game(); game.state['fires'] = ['opening_front']
        out = R.rehearse(game, spec(), 'hash')
        self.assertEqual(out['state'], 'SITE')
        self.assertFalse(any(c[0] == 'stage' for c in game.calls))
        game = Game()
        R.prepare(game, spec(), {'fingerprint': 'same', 'save': 'range', 'saved': {'confirmed': True}}, 'same')
        self.assertIn(('advance', 120), game.calls)

    def test_gate_requires_current_saved_rehearsals(self):
        out = R.rehearse(Game(), spec(), 'hash')
        self.assertEqual(R.record_reading(out, spec(), 'hash')['state'], 'OK')
        for bad in [None, dict(out, state='UNRUN'), dict(out, fingerprint='stale'), dict(out, saved={}),
                    dict(out, scenes={'quiet': out['scenes']['quiet']})]:
            self.assertNotEqual(R.record_reading(bad, spec(), 'hash')['state'], 'OK')
        out['scenes']['quiet']['readings'].pop('b')
        self.assertNotEqual(R.record_reading(out, spec(), 'hash')['state'], 'OK')

    def test_saved_range_is_not_staged_again(self):
        previous = R.rehearse(Game(), spec(), 'same')
        game = Game()
        self.assertEqual(R.rehearse(game, spec(), 'same', previous)['state'], 'COMPLETE')
        self.assertFalse(any(call[0] in ('build', 'stage') for call in game.calls))

    def test_open_checks_interferers_before_calm(self):
        from unittest.mock import patch
        import scene
        import scene_fake
        import range_live
        old_world = scene.WORLD
        scene.WORLD = scene_fake.FakeWorld(scene_fake.FakeGame())
        with patch.object(scene, '_game_key', return_value=('ArchSmall', 'archmagi.b', 'b')):
            try:
                with patch.object(range_live.LibraryDriver, 'snapshot', return_value=dict(census(), fires=['planted'])):
                    with self.assertRaisesRegex(scene.Fault, 'fire'):
                        scene.open('ArchSmall', needs={'interferers': ['fire'], 'calm': 'standard'})
                self.assertFalse(any(tool == 'jawa/quiet_site' and args.get('action') == 'calm'
                                     for tool, args in scene.WORLD.game.log))
            finally:
                scene.WORLD = old_world

    def test_visit_uses_saved_stages_only(self):
        record = R.rehearse(Game(), spec(), 'same')
        game = Game()
        out = R.visit(game, spec(), 'same', record)
        self.assertEqual(out['state'], 'COMPLETE')
        self.assertFalse(any(call[0] in ('build', 'stage', 'save') for call in game.calls))
        self.assertEqual(set(out['scenes']), {'quiet', 'burn'})
        with self.assertRaisesRegex(R.RangeFault, 'stale'):
            R.visit(Game(), spec(), 'changed', record)

    def test_snapshot_reads_recorded_weather_shape(self):
        import range_live
        class Session:
            def _look(self, tool, **args):
                return {
                    'jawa/list_things': {'success': True, 'isCompleteList': True, 'things': []},
                    'jawa/list_pawns': {'success': True, 'pawns': []},
                    'jawa/weather_get': {'success': True, 'readErrors': [], 'weather': {'current': 'Clear', 'last': 'Clear'}},
                    'jawa/drain_log': {'success': True, 'messages': []},
                }[tool]
        self.assertEqual(range_live.LibraryDriver(Session(), {}).snapshot()['weather'], 'Clear')

    def test_report_cards_reads_rehearsal(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'rimflow'))
        import report_cards as RC
        states = {card: (RC.COMPLETE, 'done') for card in RC.CARDS}
        plan = dict(state='OK', runs={'check': 'quiet'})
        with patch.object(RC, 'rehearsal_read', return_value=dict(state='REFUSED', why=['UNRUN quiet'], path='rehearse')):
            red = RC.live_gate('.', 'Example', fast_add=True, fx_plan=lambda m: plan)
        with patch.object(RC, 'rehearsal_read', return_value=dict(state='OK', why=[])):
            green = RC.live_gate('.', 'Example', fast_add=True, fx_plan=lambda m: plan)
        self.assertEqual(red['state'], RC.GATE_REFUSED)
        self.assertIn('UNRUN quiet', ' '.join(red['why']))
        self.assertEqual(green['state'], RC.GATE_OPEN)

    def test_wsl_scene_connect_uses_relay(self):
        from unittest.mock import patch
        import scene_world
        with patch.object(scene_world, 'bridge', return_value='relay') as connect:
            self.assertEqual(scene_world.RealWorld().connect('b'), 'relay')
            connect.assert_called_once_with('b')

    def test_interferer_refuses_before_stage(self):
        self.assertEqual(R.interferers(['fire'], census()), [])
        with self.assertRaisesRegex(R.RangeFault, 'fire'):
            R.require_clear(['fire'], dict(census(), fires=['Fire1']))
        with self.assertRaisesRegex(R.RangeFault, 'unknown'):
            R.require_clear(['typo'], census())


# The boundary reader follows these named entry points; unittest discovery remains available.
def _utility_case(name):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'UtilityCreatures'))
    from selftest_utilitycreatures_range import UtilityRangeTests
    UtilityRangeTests(name).debug()


def t_test_null_names_interferers():
    RangeTests('test_null_names_interferers').debug()


def t_test_fire_bays_are_separated():
    RangeTests('test_fire_bays_are_separated').debug()


def t_test_fingerprint_changes():
    RangeTests('test_fingerprint_changes').debug()


def t_test_rehearsal_records_each_bar():
    RangeTests('test_rehearsal_records_each_bar').debug()


def t_test_failed_null_never_runs_scene():
    RangeTests('test_failed_null_never_runs_scene').debug()


def t_test_gate_requires_current_saved_rehearsals():
    RangeTests('test_gate_requires_current_saved_rehearsals').debug()


def t_test_interferer_refuses_before_stage():
    RangeTests('test_interferer_refuses_before_stage').debug()


def t_test_manifest_and_independent_observations_match_live_plan():
    _utility_case('test_manifest_and_independent_observations_match_live_plan')


def t_test_real_stages_place_their_cast_without_running_the_simulation():
    _utility_case('test_real_stages_place_their_cast_without_running_the_simulation')


def t_test_stage_state_survives_json_and_read_never_calls_stage():
    _utility_case('test_stage_state_survives_json_and_read_never_calls_stage')


def t_test_settings_read_uses_saved_state_and_localizes_all_off_error():
    _utility_case('test_settings_read_uses_saved_state_and_localizes_all_off_error')


def main():
    t_test_null_names_interferers()
    t_test_fire_bays_are_separated()
    t_test_fingerprint_changes()
    t_test_rehearsal_records_each_bar()
    t_test_failed_null_never_runs_scene()
    t_test_gate_requires_current_saved_rehearsals()
    t_test_interferer_refuses_before_stage()
    t_test_manifest_and_independent_observations_match_live_plan()
    t_test_real_stages_place_their_cast_without_running_the_simulation()
    t_test_stage_state_survives_json_and_read_never_calls_stage()
    t_test_settings_read_uses_saved_state_and_localizes_all_off_error()
    RangeTests('test_saved_range_is_not_staged_again').debug()
    RangeTests('test_open_checks_interferers_before_calm').debug()
    RangeTests('test_visit_uses_saved_stages_only').debug()
    RangeTests('test_snapshot_reads_recorded_weather_shape').debug()
    RangeTests('test_report_cards_reads_rehearsal').debug()
    RangeTests('test_wsl_scene_connect_uses_relay').debug()
    print('PASS quiet range boundary and adapter checks')


if __name__ == '__main__':
    main()
