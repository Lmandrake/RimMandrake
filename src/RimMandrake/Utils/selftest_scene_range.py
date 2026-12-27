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
        self.control_renewals = 0   # as range_live._SingleMapDriver: a rehearse or visit reports it (9da9d1dfa4)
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
    def test_rehearsal_continues_after_unread_scene(self):
        for fault in ('missing','unmeasured','malformed','bad_bar','exception','both'):
            class UnreadGame(Game):
                def read(self,scene,staged):
                    values=super().read(scene,staged)
                    if scene['name']=='quiet' or fault=='both':
                        if fault=='missing':return {'a':values['a']}
                        if fault=='malformed':return None
                        if fault=='bad_bar':return dict(values,a=123)
                        if fault=='exception':raise RuntimeError('native capture unread')
                        return {bar:dict(value='UNMEASURED',evidence='original channel absent') for bar in scene['bars']}
                    return values
            with self.subTest(fault=fault):
                game=UnreadGame();out=R.rehearse(game,spec(),'same')
                self.assertEqual(out['state'],'INCOMPLETE');self.assertEqual(set(out['scenes']),{'quiet','burn'})
                self.assertEqual([c[1] for c in game.calls if c[0]=='read'],['quiet','burn'])
                expected_scenes = ['quiet', 'burn'] if fault == 'both' else ['quiet']
                self.assertEqual([entry.split(':', 1)[0] for entry in out['faults']], expected_scenes)
                if fault == 'exception':
                    self.assertIn('native capture unread', out['faults'][0])
                for name,row in out['scenes'].items():
                    self.assertGreaterEqual(row['wall_seconds'],0)
                    self.assertEqual(row['null_after_load']['state'],'PASS')
                self.assertTrue(out['saved']['confirmed']);self.assertEqual(out['null_after_final_load']['state'],'PASS')
                self.assertEqual(R.record_reading(out,spec(),'same')['state'],'REFUSED')
        self.assertEqual(R.rehearse(Game(),spec(),'same')['state'],'COMPLETE','measured FAIL remains a valid instrument run')

    def test_unconfirmed_baseline_save_stops_before_load_or_read(self):
        class UnconfirmedSave(Game):
            def save(self, save):
                receipt = super().save(save)
                return dict(receipt, confirmed=False)

        game = UnconfirmedSave()
        specification = spec()
        out = R.rehearse(game, specification, 'same')
        self.assertEqual([action for action, _ in game.calls if action in ('save', 'load', 'read')],
                         ['save'])
        self.assertEqual(out['state'], 'SITE')
        self.assertEqual(out['stopped']['phase'], 'save')
        self.assertTrue(out['stopped']['poisoned'])
        self.assertIn('save was not confirmed', out['stopped']['why'])
        self.assertEqual(R.record_reading(out, specification, 'same')['state'], 'REFUSED')

    def test_unconfirmed_final_save_stops_before_reload(self):
        class UnconfirmedFinalSave(Game):
            def save(self, save):
                receipt = super().save(save)
                if sum(action == 'save' for action, _ in self.calls) == 2:
                    receipt['confirmed'] = False
                return receipt

        game = UnconfirmedFinalSave()
        specification = spec()
        out = R.rehearse(game, specification, 'same')
        actions = [action for action, _ in game.calls if action in ('save', 'load')]
        self.assertEqual(actions.count('save'), 2)
        self.assertEqual(actions[-1], 'save')
        self.assertEqual(out['state'], 'SITE')
        self.assertEqual(out['stopped']['phase'], 'final save')
        self.assertTrue(out['stopped']['poisoned'])
        self.assertIn('save was not confirmed', out['stopped']['why'])
        self.assertEqual(R.record_reading(out, specification, 'same')['state'], 'REFUSED')

    def test_rehearsal_stops_only_on_a_fault_that_poisons(self):
        """A restore whose load fails poisons every later read: the rehearsal stops and says so. A read that raises SITE
        is recorded and the next scene is read from a fresh load of the saved range."""
        for fault in ('load','site','cancel'):
            class FailedRestore(Game):
                def load(self,save):
                    super().load(save)
                    if fault=='load' and sum(c[0]=='load' for c in self.calls)==2:raise RuntimeError('original restore failed')
                def read(self,scene,staged):
                    values=super().read(scene,staged)
                    if fault=='site':raise R.RangeFault('SITE: original scene interfered')
                    if fault=='cancel':raise KeyboardInterrupt('original cancellation')
                    return {}
            with self.subTest(fault=fault):
                game=FailedRestore()
                if fault=='cancel':
                    with self.assertRaises(KeyboardInterrupt):R.rehearse(game,spec(),'same')
                    self.assertEqual(sum(c[0]=='load' for c in game.calls),2)
                    self.assertEqual([c[1] for c in game.calls if c[0]=='read'],['quiet'])
                elif fault=='load':
                    out=R.rehearse(game,spec(),'same');self.assertEqual(out['state'],'SITE')
                    self.assertIn('restore',out['why']);self.assertTrue(out['stopped']['poisoned'])
                    self.assertEqual([c[1] for c in game.calls if c[0]=='read'],['quiet'])
                else:
                    out=R.rehearse(game,spec(),'same');self.assertEqual(out['state'],'INCOMPLETE')
                    self.assertIsNone(out['stopped'])
                    self.assertEqual([c[1] for c in game.calls if c[0]=='read'],['quiet','burn'])
                    rows=[r for r in out['fault_list'] if r['phase']=='read']
                    self.assertEqual([(r['scene'],r['class'],r['class_basis'],r['independent']) for r in rows],
                                     [('quiet','SITE','named',True),('burn','SITE','named',True)])
                    self.assertEqual(R.record_reading(out,spec(),'same')['state'],'REFUSED')

    def test_one_rehearsal_records_every_staging_fault_and_goes_on(self):
        """Every scene stages though an earlier one faulted; each fault carries its class; nothing faulted is read; the
        record is never COMPLETE and never a fixture."""
        class FaultyStages(Game):
            def stage(self, scene, bay):
                super().stage(scene, bay)
                if scene['name'] == 'quiet':raise R.RangeFault('SITE: RM_Grellspine needs polluted ground')
                raise ValueError('alias ls_cage_-1 is not letters, digits and _')
        game = FaultyStages()
        out = R.rehearse(game, spec(), 'same')
        self.assertEqual([c[1] for c in game.calls if c[0] == 'stage'], ['quiet', 'burn'])
        self.assertEqual([(r['scene'], r['phase'], r['class'], r['class_basis'], r['independent'], r['after'])
                          for r in out['fault_list']],
                         [('quiet', 'stage', 'SITE', 'named', True, []), ('burn', 'stage', 'HARNESS', 'default', True, [])])
        self.assertEqual(out['state'], 'INCOMPLETE');self.assertIsNone(out['stopped'])
        self.assertFalse(any(c[0] == 'read' for c in game.calls))
        self.assertEqual(set(out['staged']), set())
        self.assertIn('null_before_save', out);self.assertTrue(out['saved']['confirmed'])
        self.assertEqual(R.record_reading(out, spec(), 'same')['state'], 'REFUSED')
        self.assertEqual(R.record_reading(out, spec(), 'same', purpose='visit')['state'], 'REFUSED')
        import json
        import range_live

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            range_live.write_record(root, 'Example', root / 'rehearsal.json', out)
            summary = json.loads(range_live.summary_path(root, 'Example').read_text(encoding='utf-8'))
        self.assertEqual(summary['fault_list'], out['fault_list'])
        lines = range_live.fault_lines(out).splitlines()
        self.assertEqual(len(lines), 1 + len(out['fault_list']))
        for line, fault in zip(lines[1:], out['fault_list']):
            self.assertTrue(line.lstrip().startswith(f"#{fault['id']} "), line)
            self.assertIn(fault['why'], line)

        # One scene faults, the other stages and is read in the same pass.
        class OneFaulty(Game):
            def stage(self, scene, bay):
                super().stage(scene, bay)
                if scene['name'] == 'burn':raise R.RangeFault('MOD: the scorch plant refused its own soil')
                return scene
        game = OneFaulty();out = R.rehearse(game, spec(), 'same')
        self.assertEqual([c[1] for c in game.calls if c[0] == 'read'], ['quiet'])
        self.assertEqual([(r['scene'], r['class']) for r in out['fault_list']], [('burn', 'MOD')])
        self.assertEqual(out['scenes']['burn']['faults'], ['not read: its staging faulted (fault_list)'])

    def test_a_staging_fault_that_poisons_stops_and_says_so(self):
        """A staging fault after which the game no longer answers (a dead game, a lost map) ends the rehearsal; the
        record names the fault and the stop."""
        class DeadAfterStage(Game):
            dead = False
            def stage(self, scene, bay):
                super().stage(scene, bay);self.dead = True
                raise RuntimeError('bridge connection reset')
            def snapshot(self):
                if self.dead:raise ConnectionError('the game does not answer')
                return super().snapshot()
        game = DeadAfterStage();out = R.rehearse(game, spec(), 'same')
        self.assertEqual(out['state'], 'SITE');self.assertTrue(out['stopped']['poisoned'])
        self.assertIn('could not be read after the staging fault of quiet', out['stopped']['why'])
        self.assertEqual([c[1] for c in game.calls if c[0] == 'stage'], ['quiet'])
        self.assertEqual([r['scene'] for r in out['fault_list']], ['quiet'])

    def test_a_fault_that_leaves_an_interferer_makes_the_next_fault_dependent(self):
        """A fault that leaves fire behind: the next scene's census shows it, so the next scene's faults are recorded
        after the first, never as independent."""
        class Burning(Game):
            def stage(self, scene, bay):
                super().stage(scene, bay)
                if scene['name'] == 'quiet':self.state['fires'] = ['Fire1'];raise ValueError('torch spawned on the cast')
                raise ValueError('second fault')
            def load(self, save):
                super().load(save);self.state = census()
        out = R.rehearse(Burning(), spec(), 'same')
        rows = [(r['scene'], r['phase'], r['independent'], r['after']) for r in out['fault_list']]
        self.assertEqual(rows[:3], [('quiet', 'stage', True, []), ('burn', 'clear', False, [1]), ('burn', 'stage', False, [1])])

    def test_null_names_interferers(self):
        self.assertEqual(R.null_reading(census(), census())['state'], 'PASS')
        for key, name, value in [('fires', 'fire', ['Fire1']), ('hostiles', 'hostile', ['Raider1']),
                                 ('downed', 'downed', ['Pawn1']), ('errors', 'error', ['exception']),
                                 ('weather', 'weather', 'Rain'), ('things', 'new thing', ['wall1', 'sapling']),
                                 ('things', 'thing removed', [])]:
            after = dict(census(), **{key: value})
            with self.subTest(interferer=name):
                reading = R.null_reading(census(), after)
                self.assertIn(name, ' '.join(reading['interferers']))
                self.assertNotEqual(reading['state'], 'PASS')
        planted = dict(census(), fires=['opening_front'])
        reading = R.null_reading(planted, planted)
        self.assertIn('fire', ' '.join(reading['interferers']))
        self.assertNotEqual(reading['state'], 'PASS')
        # A fire can burn out before the ending census.
        reading = R.null_reading(planted, census())
        self.assertEqual(reading['state'], 'SITE')
        self.assertTrue(any('fire' in reason and 'opening_front' in reason
                            for reason in reading['interferers']), reading)
        self.assertNotEqual(R.null_reading({}, {})['state'], 'PASS')

    def test_dormant_threat_structures_are_cleared_with_the_hidden_hostiles(self):
        """Steve3, 2026-12-15: a home_routes expedition map generated an insect hive cave (Hive, GlowPod of Insect,
        dormant); the read was refused SITE. clear_hidden asks the hidden clear on a map with a dormant threat
        structure, and refuses a save while one stands."""
        import range_live as RL
        from types import SimpleNamespace
        census=[[dict(id=5,hostiles=[],threats=[dict(id='Hive1',dormant=True,spawner=True)])],[dict(id=5,hostiles=[],threats=[])]]
        calls=[]
        def call(tool,**a):
            calls.append((tool,a))
            if tool=='jawa/site_census':return dict(success=True,maps=census.pop(0) if census else [])
            return dict(success=True,killedPawns=[],structuresRemoved=[dict(id='Hive1')])
        out=RL.LibraryDriver.clear_hidden(SimpleNamespace(call=call))
        self.assertIn(('jawa/kill_hostiles',dict(mapId=5,hiddenOnly=True)),calls)
        self.assertIn('Hive1',out)
        census[:]=[[dict(id=5,hostiles=[],threats=[dict(id='Hive1',dormant=True)])]]*2
        with self.assertRaises(Exception):RL.LibraryDriver.clear_hidden(SimpleNamespace(call=call))

    def test_hidden_hostiles_are_cleared_before_the_range_save(self):
        """Steve3, 2026-12-15 03:19: every read of LeaningScrub's first standing range was refused SITE: map generation
        had sealed fleshbeast lords and casket soldiers on the green room and three auxiliary maps. A range clears them on
        every map before its save, so the save holds none."""
        class Clearing(Game):
            def clear_hidden(self):
                self.calls.append(('clear_hidden', None)); return ['Fingerspike2916']
        game = Clearing()
        out = R.rehearse(game, spec(), 'same')
        names = [c[0] for c in game.calls]
        self.assertIn('clear_hidden', names)
        self.assertLess(names.index('clear_hidden'), names.index('save'))
        self.assertEqual(out['hidden_cleared'], ['Fingerspike2916'])

    def test_null_keeps_its_verdict_not_whole_map_snapshots(self):
        """Steve3, 2026-12-15 01:09: a LeaningScrub rehearsal was killed by the memory limit (6.2 GB resident, 6964 s
        lost): each of its 11 nulls kept both whole snapshots (things, positions, churn ids of all 25 maps; 42 MB of
        JSON per null). A null keeps its verdict, its named interferers and churn, and a count and digest of each long
        list, never the lists."""
        import json
        ids = ['Thing%d' % i for i in range(20000)]
        snap = dict(census(), things=ids, churn_ids=ids[:5000], positions={i: [1, 2] for i in ids},
                    maps={'m1': dict(census(), things=ids[:3000], positions={i: [1, 2] for i in ids[:3000]}, churn_ids=[])})
        after = dict(snap, things=ids + ['corpse1'])
        reading = R.null_reading(snap, after)
        self.assertEqual(reading['state'], 'SITE')
        self.assertIn('new thing: corpse1', reading['interferers'])
        self.assertLess(len(json.dumps(reading)), 4000)
        self.assertEqual(reading['after']['things']['count'], 20001)
        self.assertEqual(reading['before']['maps']['m1']['things']['count'], 3000)
        self.assertNotEqual(reading['before']['things']['sha256'], reading['after']['things']['sha256'])
        self.assertEqual(reading['before']['weather'], 'Clear')
        self.assertEqual(R.null_reading(census(), census())['state'], 'PASS')

    def test_declared_churn_is_recorded_never_an_interferer(self):
        before = dict(census(), things=['wall1', 'blood1'], churn_ids=['blood1'])
        after = dict(census(), things=['wall1', 'blood2', 'sapling'], churn_ids=['blood2', 'sapling'])
        reading = R.null_reading(before, after)
        self.assertEqual(reading['state'], 'PASS')
        self.assertEqual(reading['churn'], dict(new=['blood2', 'sapling'], removed=['blood1']))
        # Churn ids from the snapshots alone are tolerated: a staged thing that left is still named.
        staged_gone = dict(after, things=['blood2', 'sapling'])
        reading = R.null_reading(before, staged_gone)
        self.assertEqual(reading['state'], 'SITE')
        self.assertIn('thing removed: wall1', reading['interferers'])
        undeclared = dict(after, things=after['things'] + ['corpse1'])
        self.assertIn('new thing: corpse1', R.null_reading(before, undeclared)['interferers'])
        for bad in ([dict(group='Pawn', maps='all', why='x')], [dict(group='Filth', maps='some', why='x')],
                    [dict(group='Filth', maps='all')], [dict(type='T', field='f', value='False')],
                    [dict(type='T', field='', value='False', why='x')]):
            key = 'churn' if 'group' in bad[0] else 'hold_settings'
            with self.subTest(bad=bad), self.assertRaises(R.RangeFault):
                R.validate(dict(spec(), **{key: bad}))

    def test_held_settings_are_on_through_every_null_and_off_for_every_read(self):
        class HoldGame(Game):
            def hold_settings(self, rows): self.calls.append(('hold', tuple(r['field'] for r in rows)))
            def lift_settings(self): self.calls.append(('lift',))
        held = dict(spec(), hold_settings=[dict(type='T', field='contact', value='False', why='a staged cast stands on its vines')])

        def check(calls):
            state = None
            for call in calls:
                if call[0] == 'hold': state = 'held'
                elif call[0] == 'lift': state = 'lifted'
                elif call[0] in ('advance', 'stage', 'save'): self.assertEqual(state, 'held', (call, calls))
                elif call[0] == 'read': self.assertEqual(state, 'lifted', (call, calls))
            self.assertIn(('read', 'quiet'), calls)
        game = HoldGame()
        record = R.rehearse(game, held, 'h')
        self.assertEqual(record['state'], 'COMPLETE', record.get('why'))
        check(game.calls)
        game = HoldGame()
        self.assertEqual(R.visit(game, held, 'h', record)['state'], 'COMPLETE')
        check(game.calls)
        plain = Game()  # a range that holds nothing never asks the driver to hold
        self.assertEqual(R.rehearse(plain, spec(), 'p')['state'], 'COMPLETE')

    def test_a_stage_that_reloads_gets_the_hold_back_before_the_next_tick(self):
        # The bridge puts a driver's settings back when its session closes, and a load closes the session: a scene whose
        # staging reloads leaves the held settings off (Steve1 2026-12-13, rehearsal 47 attempt 8: lure fruit and sleeper
        # wakes in null_before_save with lure and sleeper held off).
        class ReloadingStage(Game):
            def hold_settings(self, rows): self.calls.append(('hold',))
            def lift_settings(self): self.calls.append(('lift',))
            def stage(self, scene, bay):
                out = Game.stage(self, scene, bay)
                self.calls.append(('lift',))
                return out
        held = dict(spec(), hold_settings=[dict(type='T', field='contact', value='False', why='a staged cast stands on its vines')])
        game = ReloadingStage()
        record = R.rehearse(game, held, 'h')
        self.assertEqual(record['state'], 'COMPLETE', record.get('why'))
        state = None
        for call in game.calls:
            if call[0] == 'hold': state = 'held'
            elif call[0] == 'lift': state = 'lifted'
            elif call[0] in ('advance', 'stage', 'save'): self.assertEqual(state, 'held', (call, game.calls))

    def test_driver_hold_reads_back_and_lift_gives_the_first_value_back(self):
        import range_live as L
        settings = {('T', 'contact'): 'True'}
        writes = []

        class Fake(L._SingleMapDriver):
            ignore_restore = False

            def call(self, tool, **a):
                if tool == 'jawa/range_environment' and a['action'] == 'release':
                    return dict(success=True)
                if tool == 'jawa/calm_profile' and a['action'] == 'read':
                    return dict(success=True, armed=False)
                if tool != "jawa/mod_settings_field":
                    raise AssertionError(tool)
                key = (a['typeName'], a['field'])
                if a['action'] == 'set':
                    if a.get('driver') != 'drv':
                        raise R.RangeFault('NOT_THE_DRIVER: a settings write without the session driver')
                    writes.append((key, a['value']))
                    # A successful reply can leave the hold active when a scene is about to read.
                    if not (self.ignore_restore and key == ('T', 'contact') and a['value'] == 'True'):
                        settings[key] = a['value'] if a['field'] != 'stuck' else 'True'
                    return dict(success=True)
                return dict(success=True, value=settings.get(key, 'True'))
        from types import SimpleNamespace
        d = Fake(SimpleNamespace(id='drv'), dict(scenes=[]))
        rows = [dict(type='T', field='contact', value='False', why='x')]
        d.hold_settings(rows); d.hold_settings(rows)
        self.assertEqual(settings[('T', 'contact')], 'False')
        self.assertEqual(d.shipped_settings, {('T', 'contact'): 'True'})
        d.lift_settings()
        self.assertEqual(settings[('T', 'contact')], 'True')
        d.hold_settings(rows)
        self.assertEqual(settings[('T', 'contact')], 'False')
        d.ignore_restore = True
        with self.assertRaisesRegex(R.RangeFault, r'SITE: setting T\.contact read back'):
            d.lift_settings()
        d.ignore_restore = False
        d.close()
        self.assertEqual(settings[('T', 'contact')], 'True')

        with self.assertRaisesRegex(R.RangeFault, 'read back'):
            d.hold_settings([dict(type='T', field='stuck', value='False', why='x')])

    def test_the_hold_is_written_again_before_every_null_advance(self):
        # The multi-map driver closes and reopens the bridge session on each map switch (range_map_driver._select), and
        # a session close puts the driver's settings back: the hold was off in every null of rehearsal 47 attempt 8 and
        # rehearsal 48 (Steve1 2026-12-13; contact venom and a sleeper wake inside null_before_save).
        import range_live as L
        from types import SimpleNamespace
        settings = {('T', 'contact'): 'True'}
        seen = []

        class Fake(L._SingleMapDriver):
            def call(self, tool, **a):
                if tool == 'jawa/range_environment' and a['action'] == 'release':
                    return dict(success=True)
                if tool == 'jawa/calm_profile' and a['action'] == 'read':
                    return dict(success=True, armed=False)
                key = (a['typeName'], a['field'])
                if a['action'] == 'set':
                    settings[key] = a['value']
                    return dict(success=True)
                return dict(success=True, value=settings[key])

        def run(**a):
            seen.append(settings[('T', 'contact')])
            return SimpleNamespace(why='hit', tick=a['until'], tick_from=0)
        d = Fake(SimpleNamespace(id='drv', run=run), dict(scenes=[]))
        d.hold_settings([dict(type='T', field='contact', value='False', why='x')])
        settings[('T', 'contact')] = 'True'      # a map switch closed the session: the bridge put the setting back
        d.advance(250)
        d.lift_settings()
        d.advance(250)                           # nothing held: the shipped value ticks
        self.assertEqual(seen, ['False', 'True'])

    def test_fire_bays_are_separated(self):
        for disturbance in ('fire', 'smoke', 'explosion'):
            with self.subTest(disturbance=disturbance):
                scenes = spec()['scenes']
                scenes[1]['disturbs'] = [disturbance]
                quiet, hazard = R.layout(scenes)
                qx, qz, qw, qh = quiet['rect']
                hx, hz, _, _ = hazard['rect']
                self.assertTrue(hx - (qx + qw) >= 2 * R.FIREBREAK or hz - (qz + qh) >= 2 * R.FIREBREAK)
                self.assertEqual(hazard['firebreak'], R.FIREBREAK)
                self.assertEqual(hazard['terrain'], 'Granite_Rough')
                self.assertEqual(hazard['wall'], 'BlocksGranite')

    def test_the_save_stands_through_code_def_and_plan_changes(self):
        """The fingerprint still moves with a def or list edit (readings are taken again), but a standing save is loaded,
        never rebuilt, for it; only a range with no standing save builds."""
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'def.xml'; p.write_text('<Def value="1"/>')
            before = R.fingerprint([p], {'mods': ['core'], 'defs': {'Wall': 'one'}})
            p.write_text('<Def value="2"/>')
            after_def_edit = R.fingerprint([p], {'mods': ['core'], 'defs': {'Wall': 'one'}})
            self.assertNotEqual(before, after_def_edit)
            self.assertNotEqual(after_def_edit, R.fingerprint([p], {'mods': ['core', 'dlc'], 'defs': {'Wall': 'one'}}))
            game = Game()
            R.prepare(game, spec(), {'fingerprint': 'old', 'save': 'unconfirmed'}, 'new')
            self.assertEqual(game.calls[0][0], 'build')
            held = R.rehearse(Game(), spec(), 'old')
            game = Game()
            R.prepare(game, spec(), held, 'new')
            self.assertNotIn('build', [c[0] for c in game.calls])
            self.assertIn(('load', held['save']), game.calls)

    def test_live_plan_edit_invalidates_range_fingerprint(self):
        from unittest.mock import patch
        import range_live

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            for name in ('range.json', 'locked_bars.json', 'small_list.json'):
                (version / name).write_text('{}', encoding='utf-8')

            module = root / 'example_scene.py'
            module.write_text('', encoding='utf-8')
            specification = spec()
            for row in specification['scenes']:
                row['module'] = module.name

            source = root / 'src' / 'RimMandrake'
            source.mkdir(parents=True)
            utils = source / 'Utils'
            utils.symlink_to(range_live.HERE, target_is_directory=True)
            (source / 'bridgetools').symlink_to(range_live.HERE.parent / 'bridgetools', target_is_directory=True)

            plan = version / 'live_plan.md'
            plan.write_text('# Live plan\n- Bar a: wall remains intact.\n', encoding='utf-8')
            with patch.object(range_live, 'HERE', utils):
                before = range_live.input_hash(root, 'Example', specification)
                plan.write_text('# Live plan\n- Bar a: wall loses no hit points.\n', encoding='utf-8')
                after_plan_edit = range_live.input_hash(root, 'Example', specification)
                self.assertNotEqual(before, after_plan_edit)
                module.write_text('SCENE_REVISION = 2\n', encoding='utf-8')
                self.assertNotEqual(after_plan_edit, range_live.input_hash(root, 'Example', specification))

    def test_rehearsal_records_each_bar(self):
        game = Game()
        out = R.rehearse(game, spec(), 'hash')
        self.assertEqual(out['state'], 'COMPLETE')
        self.assertEqual(set(out['scenes']['quiet']['readings']), {'a', 'b'})
        self.assertGreaterEqual(out['scenes']['quiet']['wall_seconds'], 0)
        self.assertTrue(out['saved']['confirmed'])
        self.assertNotIn('verdict', out)
        first_read = next(i for i, call in enumerate(game.calls) if call[0] == 'read')
        self.assertIn(('load', out['save']), game.calls[:first_read])
        self.assertEqual(out['null_before_first_scene']['state'], 'PASS')
        last_read = max(i for i, call in enumerate(game.calls) if call[0] == 'read')
        self.assertGreater(max(i for i, call in enumerate(game.calls) if call[0] == 'save'), last_read)
        self.assertEqual(out['null_after_final_load']['state'], 'PASS')
        self.assertLess(next(i for i, c in enumerate(game.calls) if c[0] == 'save'),
                        next(i for i, c in enumerate(game.calls) if c[0] == 'read'))
        for unread in ({}, {'a': {'value': 'INVALID', 'evidence': 'bad stage'},
                            'b': {'value': 'PASS', 'evidence': 'observed'}}):
            game.read = lambda scene, staged: unread
            self.assertEqual(R.rehearse(game, spec(), 'hash')['state'], 'INCOMPLETE')

    def test_rehearsal_checks_the_null_interval_between_scenes(self):
        class BetweenSceneFireGame(Game):
            def read(self, scene, staged):
                readings = super().read(scene, staged)
                if scene['name'] == 'burn':
                    raise R.RangeFault('SITE: fire interfered with burn')
                return readings

            def advance(self, ticks):
                super().advance(ticks)
                if self.calls[-3:-1] == [('load', 'RM_Range_Example'), ('quiet', None)] and [
                    call for call in self.calls if call[0] == 'read'
                ] == [('read', 'quiet')]:
                    self.state['fires'] = ['between_scene_fire']

        game = BetweenSceneFireGame()
        record = R.rehearse(game, spec(), 'hash')
        self.assertEqual(record['state'], 'INCOMPLETE')
        self.assertIn('between_scene_fire', record['why'])
        restore = [r for r in record['fault_list'] if r['phase'] == 'restore']
        self.assertEqual((restore[0]['scene'], restore[0]['class']), ('quiet', 'SITE'))
        read_faults = [r for r in record['fault_list'] if r['phase'] == 'read']
        self.assertEqual([(r['scene'], r['independent'], r['after']) for r in read_faults],
                         [('burn', False, [restore[0]['id']])])
        self.assertEqual([call for call in game.calls if call[0] == 'read'], [('read', 'quiet'), ('read', 'burn')])
        self.assertEqual(R.record_reading(record, spec(), 'hash')['state'], 'REFUSED')

    def test_rehearsal_checks_the_null_interval_after_its_final_save(self):
        class FinalReloadFireGame(Game):
            def advance(self, ticks):
                super().advance(ticks)
                last_load = max((i for i, call in enumerate(self.calls) if call[0] == 'load'), default=-1)
                if last_load >= 0 and sum(call[0] == 'save' for call in self.calls[:last_load]) == 2:
                    self.state['fires'] = ['final_reload_fire']

        game = FinalReloadFireGame()
        record = R.rehearse(game, spec(), 'hash')
        self.assertEqual(record['state'], 'INCOMPLETE')
        self.assertEqual(record['null_after_final_load']['state'], 'SITE')
        self.assertIn('final_reload_fire', record['why'])
        self.assertEqual(R.record_reading(record, spec(), 'hash')['state'], 'REFUSED')

    def test_failed_null_never_runs_scene(self):
        game = Game(); game.state['fires'] = ['opening_front']
        out = R.rehearse(game, spec(), 'hash')
        self.assertEqual(out['state'], 'SITE')
        self.assertFalse(any(c[0] == 'stage' for c in game.calls))
        game = Game()
        R.prepare(game, spec(), {'fingerprint': 'same', 'save': 'range', 'saved': {'confirmed': True}}, 'same')
        self.assertIn(('advance', 120), game.calls)

    def test_fire_started_during_null_prevents_staging(self):
        class FireDuringNullGame(Game):
            def advance(self, ticks):
                super().advance(ticks)
                self.state['fires'] = ['interval_fire']

        specification = spec()
        # The range-wide null check must catch fire even for a scene that only checks hostiles.
        specification['scenes'][0]['interferers'] = ['hostile']
        game = FireDuringNullGame()
        out = R.rehearse(game, specification, 'hash')
        self.assertEqual(out['state'], 'SITE')
        self.assertFalse(any(c[0] == 'stage' for c in game.calls))

    def test_gate_requires_current_saved_rehearsals(self):
        out = R.rehearse(Game(), spec(), 'hash')
        self.assertEqual(R.record_reading(out, spec(), 'hash')['state'], 'OK')
        for bad in [None, dict(out, state='UNRUN'), dict(out, fingerprint='stale'), dict(out, saved={}),
                    dict(out, scenes={'quiet': out['scenes']['quiet']})]:
            self.assertNotEqual(R.record_reading(bad, spec(), 'hash')['state'], 'OK')
        for scene, bar in (('quiet', 'b'), ('burn', 'c')):
            with self.subTest(scene=scene, bar=bar):
                incomplete = copy.deepcopy(out)
                incomplete['scenes'][scene]['readings'].pop(bar)
                self.assertEqual(R.record_reading(incomplete, spec(), 'hash')['state'], 'REFUSED')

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
        self.assertEqual(R.visit(Game(), spec(), 'changed', record)['state'], 'COMPLETE')

    def test_rehearsal_restores_after_unmeasured_act(self):
        class BurningGame(Game):
            def read(self, scene, staged):
                self.state['fires'] = ['scene_fire']
                return {}

            def load(self, save):
                super().load(save)
                self.state = census()

        game = BurningGame()
        record = R.rehearse(game, spec(), 'same')
        self.assertEqual(record['state'], 'INCOMPLETE')
        self.assertEqual(game.state['fires'], [])
        self.assertEqual(record['scenes']['quiet']['null_after_load']['state'], 'PASS')

    def test_visit_checks_the_null_interval_between_scenes(self):
        class BetweenSceneFireGame(Game):
            def load(self, save):
                super().load(save)
                self.state = census()

            def advance(self, ticks):
                super().advance(ticks)
                if sum(call[0] == 'load' for call in self.calls) == 2:
                    self.state['fires'] = ['between_visit_fire']

        record = R.rehearse(Game(), spec(), 'same')
        game = BetweenSceneFireGame()
        with self.assertRaisesRegex(R.RangeFault, 'SITE:.*between_visit_fire'):
            R.visit(game, spec(), 'same', record)
        self.assertEqual([c for c in game.calls if c[0] == 'read'], [('read', 'quiet')])

    def test_visit_checks_its_final_restore(self):
        class OpeningFireGame(Game):
            def load(self, save):
                super().load(save)
                if sum(call[0] == 'load' for call in self.calls) == 2:
                    self.state['fires'] = ['opening_front']

        record = R.rehearse(Game(), spec(), 'same')
        with self.assertRaisesRegex(R.RangeFault, 'SITE:.*opening_front'):
            R.visit(OpeningFireGame(), spec(), 'same', record, 'quiet')

    def test_bay_aliases_survive_save_compression_without_importing_other_bays(self):
        from types import SimpleNamespace
        from unittest.mock import Mock, patch
        import range_live
        import scene_names

        session = SimpleNamespace(_aliases={'earlier_wall': 'no-longer-present'}, _receipt=Mock(), run=Mock())
        driver = range_live.LibraryDriver(session, spec())
        granite = dict(id='Granite42', defName='Granite', x=4, z=5, spawned=True)
        granite['def'] = granite.pop('defName')
        reloaded = dict(granite, id='Granite65')
        by_tool = {
            'jawa/list_things': {'isCompleteList': True, 'things': [granite]},
            'jawa/get_defs': {'defs': [{'defName': 'Granite', 'found': True, 'fields': {'saveCompressible': True}}]},
        }
        driver.call = lambda tool, **args: by_tool[tool]

        def stage(_session, _bay):
            session._aliases.update(rock='Granite42', pawn='Human17')
            return {'stage': 'data'}

        driver.module = Mock(return_value=SimpleNamespace(stage=stage, read=Mock(return_value={})))
        bay = driver.bays['quiet']
        staged = driver.stage(spec()['scenes'][0], bay)
        self.assertEqual(staged['aliases'], {'rock': 'Granite42', 'pawn': 'Human17'})
        by_tool['jawa/list_things']['things'] = [reloaded]
        with patch.object(scene_names, '_bind') as bind:
            driver.read(spec()['scenes'][0], staged)
            self.assertEqual(session._aliases, {'rock': 'Granite65', 'pawn': 'Human17'})
            self.assertEqual(set(bind.call_args.args[2]), {'rock', 'pawn'})
            by_tool['jawa/list_things']['things'].append(dict(reloaded, id='Granite66'))
            with self.assertRaisesRegex(R.RangeFault, 'rock.*2'):
                driver.read(spec()['scenes'][0], staged)
            self.assertEqual(bind.call_count, 1)

    def test_selected_rehearsal_stages_one_bay_and_isolates_the_production_record(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import json
        import range_live
        import scene

        game = Game()
        game.control_renewals = 0
        game.close = lambda: None
        with tempfile.TemporaryDirectory() as tmp:
            production = Path(tmp) / 'rehearsal.json'
            production.write_text('{"production": true}', encoding='utf-8')
            with patch('report_cards.live_gate',return_value={'state':'OPEN','why':[]}), \
                 patch.object(range_live, 'config', return_value=spec()), \
                 patch.object(range_live, 'input_hash', return_value='current'), \
                 patch.object(range_live, 'record_path', return_value=production), \
                 patch.object(range_live, 'runtime_mod_list', return_value={'hash': 'list'}) as loaded, \
                 patch.object(range_live, 'put_back_standalone_settings'), \
                 patch.object(range_live, 'empty_stage_reusable', return_value=True), \
                 patch.object(scene, 'open') as opened, \
                 patch.object(range_live, 'LibraryDriver', return_value=game), \
                 redirect_stdout(StringIO()):
                cmd = ['rehearse', 'Example', '--game', 'Steve1', '--scene']
                self.assertNotEqual(range_live.main(cmd + ['absent']), 0)
                loaded.assert_not_called()
                opened.assert_not_called()
                self.assertEqual(range_live.main(cmd + ['burn']), 0)
            self.assertEqual(json.loads(production.read_text()), {'production': True})
            diagnostic = json.loads(production.with_name('diagnostic.json').read_text())
        self.assertEqual(diagnostic['state'], 'PARTIAL')
        self.assertEqual(diagnostic['selected_scene'], 'burn')
        self.assertEqual(diagnostic['fingerprint'], 'current')
        self.assertEqual(diagnostic['loaded_mods'], {'hash': 'list'})
        self.assertEqual(diagnostic['saved']['save'], 'RM_Range_Example_DIAGNOSTIC')
        self.assertEqual(set(diagnostic['staged']), {'burn'})
        self.assertEqual([call for call in game.calls if call[0] == 'read'], [('read', 'burn')])
        self.assertEqual(diagnostic['scenes']['burn']['readings']['c']['value'], 'FAIL')
        self.assertGreaterEqual(diagnostic['scenes']['burn']['wall_seconds'], 0)
        self.assertEqual(diagnostic['scenes']['burn']['null_after_load']['state'], 'PASS')
        self.assertEqual(diagnostic['null_before_save']['state'], 'PASS')
        self.assertEqual(diagnostic['null_after_final_load']['state'], 'PASS')
        self.assertEqual(R.record_reading(diagnostic, spec(), 'current')['state'], 'REFUSED')
        self.assertEqual({name for action, name in game.calls if action in ('save', 'load')},
                         {'RM_Range_Example_DIAGNOSTIC'})

    def test_selected_rehearsal_generates_only_its_explicit_slot(self):
        from contextlib import nullcontext, redirect_stdout
        from io import StringIO
        from unittest.mock import patch
        import json
        import os
        import range_live
        from selftest_range_maps import ENV, LiveMapProtocol

        session, configuration, prototype = LiveMapProtocol().driver()
        driver_class = range_live.LibraryDriver

        def driver_for(session, selected, **kwargs):
            driver = driver_class(session, selected, **kwargs)
            driver.module = prototype.module
            driver.daylight = prototype.daylight
            driver.defs = prototype.defs
            return driver

        with tempfile.TemporaryDirectory() as tmp:
            record = Path(tmp) / 'rehearsal.json'
            with (patch.dict(os.environ, ENV),
                  patch('report_cards.live_gate', return_value={'state': 'OPEN'}),
                  patch.object(range_live, 'config', return_value=configuration),
                  patch.object(range_live, 'input_hash', return_value='current'),
                  patch.object(range_live, 'record_path', return_value=record),
                  patch.object(range_live, 'runtime_mod_list', return_value={'hash': 'list'}),
                  patch.object(range_live, 'put_back_standalone_settings'),
                  patch.object(range_live, 'empty_stage_reusable', return_value=True),
                  patch.object(range_live, 'range_mods', return_value=[]),
                  patch('scene.open', return_value=nullcontext(session)),
                  patch('stage_map.empty_map'),
                  patch.object(range_live, 'LibraryDriver', side_effect=driver_for),
                  redirect_stdout(StringIO()) as output):
                rc = range_live.main(['rehearse', 'Example', '--game', 'Steve1', '--scene', 'colony'])
            self.assertEqual(rc, 0, output.getvalue())
            diagnostic = json.loads(record.with_name('diagnostic.json').read_text())

        self.assertEqual([call[1]['tile'] for call in session.calls
                          if call[0] == 'jawa/world_tile_map_generate'], [456])
        self.assertEqual(set(diagnostic['saved']['maps']), {'colony'})
        self.assertEqual(set(diagnostic['staged']), {'colony'})
        self.assertEqual([call[1] for call in session.calls if call[0] == 'read'], ['colony'])

    def test_site_proof_save_is_isolated_and_checks_fire_result(self):
        self.check_site_proof('PASS', False, 'PASS')
        self.check_site_proof('FAIL', False, 'FAIL')

    def test_site_proof_checks_the_unarmed_reload(self):
        self.check_site_proof('PASS', False, 'PASS')
        self.check_site_proof('PASS', True, 'FAIL')

    def check_site_proof(self, result, retain_pins, expected):
        from unittest.mock import patch
        import prove_quiet_range as proof

        class ProofGame(Game):
            pinned = False

            def quiet(self, scene=None):
                self.pinned = scene is None or scene['disturbs'] == ['fire']

            def call(self, tool, **args):
                if tool == 'jawa/map_fire':
                    self.state['fires'] = ['opening_front']
                    return {'firesStarted': 1 if result == 'PASS' or args['rect'] == '20,20,1,1' else 0}
                if tool == 'jawa/time_clock':
                    ticks = sum(c[1] for c in self.calls if c[0] == 'advance')
                    return {'ticksAbs': 1 if self.pinned else ticks, 'ticksGame': ticks}
                if tool == 'jawa/cell_temperature':
                    return {'outdoorTemp': 21}
                if tool == 'jawa/range_environment':
                    return {'timePinned': self.pinned, 'temperaturePinned': self.pinned}
                return {}

            stage = proof.ProofDriver.stage
            read = proof.ProofDriver.read

            def load(self, save):
                super().load(save)
                self.state = census()
                if not retain_pins:
                    self.pinned = False

            def close(self):
                pass

        game = ProofGame()
        with patch.object(proof.scene, 'open'), patch.object(proof, 'ProofDriver', return_value=game):
            report = proof.prove('free', 'Example', make=False)
        self.assertEqual(report['checks']['fire_scene_rehearsed_and_saved'], result == 'PASS')
        self.assertIs(report['checks']['pins_do_not_cross_game_reload'], not retain_pins)
        self.assertEqual(report['state'], expected)
        self.assertEqual({c[1] for c in game.calls if c[0] in ('load', 'save')},
                         {'RM_Range_Example_SITE_PROOF', 'RM_Range_Example_SITE_PROOF_PINS'})
        self.assertEqual(sum(c == ('save', 'RM_Range_Example_SITE_PROOF') for c in game.calls), 2)
        self.assertNotEqual(report['rehearsal']['saved']['save'], report['saved']['save'])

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

    def test_null_clock_uses_the_open_sessions_runner(self):
        import range_live
        from types import SimpleNamespace
        class Session:
            def run(self, **kwargs):
                self.ran = kwargs
                return SimpleNamespace(why='hit', tick_from=100, tick=220)
            def _look(self, tool, **args):
                raise AssertionError('raw advance bypassed the open session: ' + tool)
        session = Session()
        range_live.LibraryDriver(session, {}).advance(120)
        self.assertEqual(session.ran['until'], 120)

    def test_wsl_reads_the_games_trace_folder(self):
        from unittest.mock import patch
        import json
        import scene_world
        with tempfile.TemporaryDirectory() as tmp:
            trace = Path(tmp) / 'tps_day_writer_part.jsonl'
            trace.write_text(json.dumps({'kind': 'scene', 'run': 'run1', 'seq': 2}, separators=(',', ':')) + '\n')
            with patch('game_paths.win_to_wsl', return_value=tmp):
                rows = scene_world.RealWorld().read_trace(r'C:\Game\JawaBench\tps', 'writer', 'run1')
            self.assertEqual([row['seq'] for row in rows], [2])

    def test_wsl_hashes_the_saved_range_file(self):
        from unittest.mock import patch
        import hashlib
        import scene
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, 'range.rws').write_bytes(b'<save/>')
            session = object.__new__(scene.Session)
            session._saves = r'C:\Game\Saves'
            with patch('game_paths.win_to_wsl', return_value=tmp):
                digest, why = session._fixture_sha('range')
            self.assertEqual(digest, hashlib.sha256(b'<save/>').hexdigest(), why)

    def test_null_log_excludes_startup_but_names_new_errors(self):
        import range_live
        class Session:
            messages = [{'type': 'Error', 'text': 'startup config', 'repeats': 1},
                        {'type': 'Warning', 'text': 'harmless warning', 'repeats': 1}]
            def _look(self, tool, **args):
                return {
                    'jawa/list_things': {'success': True, 'isCompleteList': True, 'things': []},
                    'jawa/list_pawns': {'success': True, 'pawns': []},
                    'jawa/weather_get': {'success': True, 'readErrors': [], 'weather': {'current': 'Clear'}},
                    'jawa/drain_log': {'success': True, 'messages': self.messages},
                }[tool]
        session = Session()
        driver = range_live.LibraryDriver(session, {})
        driver._baseline_errors()
        before = driver.snapshot()
        self.assertEqual(before['errors'], [])
        session.messages.append({'type': 'Exception', 'text': 'new scene exception', 'repeats': 1})
        after = driver.snapshot()
        self.assertIn('new scene exception', ' '.join(after['errors']))

    def test_null_log_names_an_error_that_recurs(self):
        """The game's log window repeats-counts only a message that follows itself; the same error logged again later is
        a new row with repeats 1. The census keyed rows by text and kept the highest count, so a load error that the
        long-lived game had logged before read as old at every later load (rehearsal 11, 2026-12-12: AdvancedPsychicRituals)."""
        import range_live
        class Session:
            messages = [{'type': 'Error', 'text': 'Could not load reference', 'repeats': 1},
                        {'type': 'Warning', 'text': 'harmless warning', 'repeats': 1}]
            def _look(self, tool, **args):
                return {
                    'jawa/list_things': {'success': True, 'isCompleteList': True, 'things': []},
                    'jawa/list_pawns': {'success': True, 'pawns': []},
                    'jawa/weather_get': {'success': True, 'readErrors': [], 'weather': {'current': 'Clear'}},
                    'jawa/drain_log': {'success': True, 'messages': [dict(m) for m in self.messages]},
                }[tool]
        session = Session()
        driver = range_live.LibraryDriver(session, {})
        driver._baseline_errors()
        self.assertEqual(driver.snapshot()['errors'], [])
        session.messages.append({'type': 'Error', 'text': 'Could not load reference', 'repeats': 1})
        self.assertIn('Could not load reference', ' '.join(driver.snapshot()['errors']))
        self.assertEqual(driver.snapshot()['errors'], [], 'a row read once is not new again')
        session.messages[-1]['repeats'] = 3
        self.assertIn('Could not load reference', ' '.join(driver.snapshot()['errors']), 'a repeat that rises is new')
        # The window keeps only its last rows: the oldest falls out while a new error comes in.
        session.messages.pop(0)
        session.messages.append({'type': 'Exception', 'text': 'late exception', 'repeats': 1})
        self.assertEqual([e.split(':', 1)[1] for e in driver.snapshot()['errors']], ['late exception'])

    def test_save_drops_research_entries_of_missing_defs(self):
        """A project that a mod removes from the database (Cherry Picker cut AdvancedPsychicRituals) stays a
        prerequisite of others; every CanStartNow (the research alerts, each frame) adds it back to the knowledge table,
        and a saved range that holds it logs 'Could not load reference' at every load. The save drops those entries
        first, and a drop that fails stops the save."""
        import range_live
        from types import SimpleNamespace
        events = []
        answer = {'success': True, 'dropped': ['AdvancedPsychicRituals'], 'armedAtSave': True}
        class Session:
            _saves = '/test/saves'
            id = 'driver'
            W = SimpleNamespace(stage_made=lambda *args: None)
            def _look(self, tool, **args):
                events.append(tool + ':' + args.get('mode', args.get('action', '')))
                if tool == 'jawa/research_bulk':
                    return answer
                return {'success': True, 'sizeX': 100, 'sizeZ': 100, 'factionName': 'Quiet Range', 'settlements': [{'namedByPlayer': True}]}
            def _fixture_sha(self, save): return 'hash', None
        driver = range_live.LibraryDriver(Session(), {})
        driver.quiet = lambda *args: None
        driver.daylight = lambda: None
        driver.save('range')
        self.assertLess(events.index('jawa/research_bulk:drop_missing'), events.index('rimworld/save_game:'))
        answer.clear(); answer.update({'success': False, 'message': "mode must be 'finish_all' or 'reset_all'"})
        events.clear()
        with self.assertRaises(R.RangeFault):
            driver.save('range')
        self.assertNotIn('rimworld/save_game:', events)

    def test_save_names_the_colony(self):
        """At 4.3 game days with no name on the player faction, Faction.FactionTick opens
        Dialog_NamePlayerFactionAndSettlement: the camera jumps to the green room's map and the game pauses. Every read
        after it lists things on the wrong map (WreckedMachines rehearsal 2026-12-12: tick 258200, current map Map_1 ->
        Map_0, three staged smelters read gone, the clock stood still 60 s). The save names the faction and every player
        settlement first, and a naming that fails stops the save."""
        import range_live
        from types import SimpleNamespace
        events = []
        answer = {'success': True, 'factionName': 'Quiet Range',
                  'settlements': [{'tile': 1, 'name': 'Quiet Range', 'namedByPlayer': True}]}
        class Session:
            _saves = '/test/saves'
            id = 'driver'
            W = SimpleNamespace(stage_made=lambda *args: None)
            def _look(self, tool, **args):
                events.append(tool)
                if tool == 'jawa/name_colony':
                    return answer
                return {'success': True, 'sizeX': 100, 'sizeZ': 100, 'armedAtSave': True}
            def _fixture_sha(self, save): return 'hash', None
        driver = range_live.LibraryDriver(Session(), {})
        driver.quiet = lambda *args: None
        driver.daylight = lambda: None
        driver.save('range')
        self.assertLess(events.index('jawa/name_colony'), events.index('rimworld/save_game'))
        for bad in ({'success': False, 'message': 'No game is loaded.'},
                    {'success': True, 'factionName': 'Quiet Range',
                     'settlements': [{'tile': 1, 'name': 'x', 'namedByPlayer': False}]},
                    {'success': True, 'factionName': 'Quiet Range', 'settlements': []}):
            answer.clear(); answer.update(bad)
            events.clear()
            with self.assertRaises(R.RangeFault):
                driver.save('range')
            self.assertNotIn('rimworld/save_game', events)

    def test_wall_plan_closes_every_bay_cell(self):
        bay = R.layout(spec()['scenes'])[0]
        x, z, w, h = bay['rect']
        cells = R.wall_cells(bay)
        self.assertEqual(len(cells), 2 * w + 2 * h - 4)
        self.assertEqual(set(cells), {(cx, cz) for cx in range(x, x+w) for cz in range(z, z+h)
                                     if cx in (x, x+w-1) or cz in (z, z+h-1)})

    def test_save_excludes_the_forced_weather_control(self):
        import range_live
        from types import SimpleNamespace
        events = []
        class Session:
            _saves = '/test/saves'
            id = 'driver'
            W = SimpleNamespace(stage_made=lambda *args: None)
            def _look(self, tool, **args):
                events.append(tool + ':' + args.get('action', ''))
                return {'success': True, 'sizeX': 100, 'sizeZ': 100, 'factionName': 'Quiet Range', 'settlements': [{'namedByPlayer': True}], 'armedAtSave': True}
            def _fixture_sha(self, save): return 'hash', None
        driver = range_live.LibraryDriver(Session(), {})
        driver.quiet = lambda *args: events.append('quiet')
        driver.daylight = lambda: None      # the hour is test_saved_range_loads_in_daylight's
        driver.save('range')
        self.assertLess(events.index('jawa/calm_profile:leave'), events.index('rimworld/save_game:'))
        self.assertGreater(events.index('quiet'), events.index('rimworld/save_game:'))

    def test_saved_range_loads_in_daylight(self):
        """The time pin holds the absolute tick of its arm, and the save keeps the real clock: staging ran 30000 ticks
        past the build's noon and the range loaded at 00:12, its cast asleep (rehearsal 4, 2026-12-11). The save puts
        the real clock at noon first, with the time pin off so the real hour is read."""
        import range_live
        from types import SimpleNamespace
        events = []
        class Session:
            _saves = '/test/saves'
            id = 'driver'
            W = SimpleNamespace(stage_made=lambda *args: None)
            def _look(self, tool, **args):
                events.append(tool + ':' + args.get('action', ''))
                return {'success': True, 'sizeX': 100, 'sizeZ': 100, 'armedAtSave': True, 'factionName': 'Quiet Range', 'settlements': [{'namedByPlayer': True}]}
            def _fixture_sha(self, save): return 'hash', None
        driver = range_live.LibraryDriver(Session(), {})
        driver.quiet = lambda *args: events.append('quiet')
        driver.daylight = lambda: events.append('daylight')
        driver.save('range')
        self.assertLess(events.index('jawa/range_environment:release'), events.index('daylight'))
        self.assertLess(events.index('daylight'), events.index('rimworld/save_game:'))
        self.assertGreater(events.index('quiet'), events.index('rimworld/save_game:'))

    def test_each_stage_holds_its_new_cast(self):
        """The quiet profile holds the needs of the pawns it saw at its arm: a cast staged after the arm starved
        through the later bays' staging (Food 0.12 at load, 2026-12-11). Each stage is followed by a re-arm."""
        game = Game()
        R.rehearse(game, spec(), 'hash')
        for i, call in enumerate(game.calls):
            if call[0] == 'stage':
                self.assertEqual(game.calls[i + 1], ('quiet', None), game.calls)

    def test_a_module_loaded_by_path_is_a_range_input(self):
        """WreckedMachines' adapter loads its chains with spec_from_file_location('wm_validation', HERE / 'validation.py'):
        the import walk read only the name, and an edited validation.py reused the old saved range (2026-12-11)."""
        import os, scene
        with tempfile.TemporaryDirectory() as root:
            mod = Path(root, 'src', 'Mod')
            mod.mkdir(parents=True)
            (mod / 'chains.py').write_text('X = 1\n')
            (mod / 'adapter.py').write_text('import importlib.util\nfrom pathlib import Path\nHERE = Path(__file__).parent\n'
                                            'S = importlib.util.spec_from_file_location("my_chains", HERE / "chains.py")\n')
            read = scene.scene_imports(str(mod / 'adapter.py'), root)[0]
            self.assertIn(os.path.abspath(str(mod / 'chains.py')), [os.path.abspath(p) for p in read])

    def test_each_source_file_is_parsed_once_in_a_process(self):
        """`range_live.py check Ignition` walked the imports of 13 scenes twice and parsed the same 120 files 3,018 times:
        27 s a check, at every beat of two timers (2026-12-27). An edited file is parsed again."""
        import ast, os, scene
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as root:
            mod = Path(root, 'src', 'Mod')
            mod.mkdir(parents=True)
            for name, text in (('shared', 'X = 1\n'), ('one', 'import shared\n'), ('two', 'import shared\n'), ('late', ''), ('next', '')):
                (mod / (name + '.py')).write_text(text)
            names = lambda got: sorted(Path(p).stem for p in got[0])
            with patch.object(scene.ast, 'parse', wraps=ast.parse) as parse:
                self.assertEqual(names(scene.scene_imports(str(mod / 'one.py'), root)), ['one', 'shared'])
                self.assertEqual(names(scene.scene_imports(str(mod / 'two.py'), root)), ['shared', 'two'])
                self.assertEqual(parse.call_count, 3)
                (mod / 'shared.py').write_text('import late\n')
                self.assertEqual(names(scene.scene_imports(str(mod / 'one.py'), root)), ['late', 'one', 'shared'])
                shared = mod / 'shared.py'
                before = shared.stat()
                shared.write_text('import next\n')
                os.utime(shared, ns=(before.st_atime_ns, before.st_mtime_ns + 2_000_000_000))
                self.assertEqual(names(scene.scene_imports(str(mod / 'one.py'), root)), ['next', 'one', 'shared'])
                shared.write_text('import (\n')
                self.assertEqual(len(scene.scene_imports(str(mod / 'one.py'), root)[2]), 1)

    def test_need_reader_releases_only_its_own_bay(self):
        import range_live, json
        from datetime import datetime, timedelta, timezone
        class Session:
            id = 'driver'
            armed = None
            def _look(self, tool, **args):
                if tool == 'jawa/range_environment':
                    return {'success': True, 'timePinned': True, 'temperaturePinned': True, 'mapIds': [1],
                            'temperaturePinnedMapIds': [1],
                            'expiresUtc': (datetime.now(timezone.utc)+timedelta(minutes=10)).isoformat()}
                if tool == 'jawa/list_pawns':
                    return {'success': True, 'pawns': [{'id': 'Active', 'x': 12, 'z': 12}, {'id': 'Other', 'x': 99, 'z': 99}]}
                self.armed = json.loads(args['spec'])
                return {'success': True, 'armed': True, 'controls': [
                    {'name':'needs_hold','status':'HELD' if self.armed.get('holdNeeds') else 'OFF'},
                    {'name':'weather','status':'EXCEPTED' if self.armed.get('except')=='weather' else 'HELD'}]}
        session = Session()
        specification = spec()
        scene = dict(specification['scenes'][0], reads_needs=True)
        range_live.LibraryDriver(session, specification).quiet(scene)
        self.assertEqual(session.armed.get('holdNeeds'), 'Other')

    def test_many_bays_do_not_require_a_square_of_their_total_width(self):
        scenes = [dict(name='fire' + str(i), bars=['b'], disturbs=['fire'], size=[80, 60], interferers=['fire']) for i in range(9)]
        bays = R.layout(scenes)
        extent = max(max(b['rect'][0] + b['rect'][2] + b['firebreak'],
                         b['rect'][1] + b['rect'][3] + b['firebreak']) for b in bays)
        self.assertLess(extent, sum(s['size'][0] for s in scenes))
        obvious_grid_side = 3 * (80 + 4*R.FIREBREAK) + 2*R.FIREBREAK
        self.assertLessEqual(extent, obvious_grid_side)
        for i, left in enumerate(bays):
            for right in bays[i+1:]:
                ax, az, aw, ah = left['rect']; bx, bz, bw, bh = right['rect']
                gap = left['firebreak'] + right['firebreak']
                self.assertTrue(ax + aw + gap <= bx or bx + bw + gap <= ax or az + ah + gap <= bz or bz + bh + gap <= az)

    def test_daylight_setup_reads_the_actual_map_hour(self):
        import range_live
        driver = range_live.LibraryDriver(None, {})
        hours = iter([2.5, 12.0])
        calls = []
        def call(tool, **args):
            calls.append((tool, args))
            if tool == 'jawa/cond_eval':
                return dict(status='ok', values=[dict(pv=next(hours), status='ok')])
            if tool == 'jawa/time_clock':
                return dict(ticksGame=100)
            return dict(ticksGameAfter=args['ticks'])
        driver.call = call
        driver.daylight()
        jump = next(args for tool, args in calls if tool == 'jawa/time_set_ticks')
        self.assertEqual(jump['ticks'], 100 + int(9.5*2500))
        self.assertTrue(jump['timeException'])
        driver.call = lambda *a, **k: dict(status='error', values=[])
        with self.assertRaisesRegex(R.RangeFault, 'hour'):
            driver.daylight()

    def test_large_build_roof_calls_fit_and_unarmed_cleanup_preserves_errors(self):
        from unittest.mock import patch
        import range_live
        import stage_map
        calls=[]
        driver=range_live.LibraryDriver(None,{})
        def call(tool,**args):
            calls.append((tool,args))
            if tool=='jawa/map_info':return dict(sizeX=464,sizeZ=464)
            if tool=='jawa/drain_log':return dict(messages=[])
            if tool=='jawa/calm_profile':return dict(armed=False)
            if tool=='jawa/set_roof_batch':
                x,z,w,h=map(int,args['ops'].split(':')[1].split(','))
                if w*h>70000:raise R.RangeFault('Too many cells')
            return dict(success=True)
        driver.call=call;driver.daylight=lambda:None;driver.defs=lambda:'defs'
        with patch.object(stage_map,'empty_map'):
            driver.build([])
        roofs=[args['ops'] for tool,args in calls if tool=='jawa/set_roof_batch']
        self.assertGreater(len(roofs),1)
        driver.close()
        self.assertFalse(any(tool=='jawa/calm_profile' and args.get('action')=='leave' for tool,args in calls))

    def test_empty_fixture_reuse_requires_a_real_save_and_room(self):
        import json
        import range_live
        import stage_map
        with tempfile.TemporaryDirectory() as tmp:
            meta, save = Path(tmp)/'stage.json', Path(tmp)/'stage.rws'
            import scene_stations
            meta.write_text(json.dumps(dict(schema=scene_stations.SCHEMA, kind='settlement', size=[464,464],
                                            **stage_map.stage_proof())))
            self.assertFalse(range_live.stage_has_room(meta, save, 464))
            save.write_text('save exists')
            self.assertTrue(range_live.stage_has_room(meta, save, 464))
            self.assertFalse(range_live.stage_has_room(meta, save, 465))
            meta.write_text('broken')
            self.assertFalse(range_live.stage_has_room(meta, save, 100))

    def test_empty_stage_with_no_proof_of_a_storm_free_tile_is_not_reused(self):
        # Measured 2026-12-13 on ArchSmall: RM_Range_DirectSun_EMPTY stood on tile 90022 under the Weather Suite's standing
        # lightning front (class GameCondition_Flashstorm); the null run read SITE (nine Filth_Ash) and the next rehearsal
        # would have loaded the same stage again. A record written before the make checked its tile carries no proof.
        import json
        import range_live
        import scene_stations
        import stage_map
        with tempfile.TemporaryDirectory() as tmp:
            meta, save = Path(tmp)/'stage.json', Path(tmp)/'stage.rws'
            save.write_text('save exists')
            rec = dict(schema=scene_stations.SCHEMA, kind='settlement', size=[43,43])
            meta.write_text(json.dumps(rec))
            self.assertFalse(range_live.stage_has_room(meta, save, 43))
            meta.write_text(json.dumps(dict(rec, settled_clear_sky=True)))
            self.assertFalse(range_live.stage_has_room(meta, save, 43))
            meta.write_text(json.dumps(dict(rec, settled_clear_sky=True, no_standing_storm=[])))
            self.assertFalse(range_live.stage_has_room(meta, save, 43))
            # the proof of the storm-free tile alone is not the whole proof: a stage saved under rain was reused and the
            # null run read SITE 'new thing: RM_Filth_RainPuddle' a second time (ArchSmall, 2026-12-13, tile 24694)
            meta.write_text(json.dumps(dict(rec, no_standing_storm=list(stage_map.STORM_CLASSES))))
            self.assertFalse(range_live.stage_has_room(meta, save, 43))
            meta.write_text(json.dumps(dict(rec, **stage_map.stage_proof())))
            self.assertTrue(range_live.stage_has_room(meta, save, 43))
            self.assertEqual(sorted(stage_map.stage_proof()), ['no_standing_storm', 'settled_clear_sky'])

    def test_empty_fixture_made_on_another_mod_list_is_not_reused(self):
        # Measured 2026-12-12 on ArchSmall: RM_Range_DirectSun_EMPTY.rws was made under another mod list, the machine-wide
        # stage record said it had room, and the load refused ('10 mod(s) recorded by the save are not currently active').
        import json
        import range_live
        import scene_stations
        import stage_map
        head = '<?xml version="1.0"?>\n<savegame>\n<meta>\n<modIds>\n%s</modIds>\n</meta>\n</savegame>'
        with tempfile.TemporaryDirectory() as tmp:
            meta, save = Path(tmp)/'stage.json', Path(tmp)/'stage.rws'
            meta.write_text(json.dumps(dict(schema=scene_stations.SCHEMA, kind='settlement', size=[43,43],
                                            **stage_map.stage_proof())))
            save.write_text(head % '<li>Ludeon.RimWorld</li>\n<li>mandrake.rm.wreckedmachines</li>\n')
            active = ['ludeon.rimworld', 'mandrake.rm.biomes']
            self.assertFalse(range_live.stage_has_room(meta, save, 43, active=active))
            self.assertTrue(range_live.stage_has_room(meta, save, 43, active=active + ['mandrake.rm.wreckedmachines']))
            self.assertTrue(range_live.stage_has_room(meta, save, 43))
            save.write_text('a save with no mod list')
            self.assertFalse(range_live.stage_has_room(meta, save, 43, active=active))

    def test_runtime_list_bootstraps_the_real_world_and_closes_the_read(self):
        from unittest.mock import Mock, patch
        import range_live, scene, scene_world
        client=Mock()
        client.call.return_value=dict(success=True,loadedSessionMatchesActive=True,restartRequired=False,
            loadedSessionHash='loaded',activeModCount=1,
            activeMods=[dict(packageId='core',loadedInSession=True,activeLoadOrder=0)])
        with patch.object(scene,'WORLD',None), patch.object(scene,'_game_key',return_value=('Steve1','steve.a','a')), \
             patch.object(scene_world,'RealWorld') as world:
            world.return_value.connect.return_value=client
            self.assertEqual(range_live.runtime_mod_list('Steve1')['packages'],['core'])
        client.close.assert_called_once()

    def test_standalone_settings_record_is_put_back_before_the_range_opens(self):
        # Measured 2026-12-12 on ArchSmall: chains run outside a session left entries in the game's deviation record,
        # and each settings write of the range's session was then refused ('NOT_THE_DRIVER: the deviation record belongs
        # to standalone settings'): five foils of a 17-minute diagnostic rehearsal read UNMEASURED.
        from unittest.mock import Mock, patch
        import range_live, scene, scene_world
        def world_of(replies):
            client = Mock()
            client.call.side_effect = lambda tool, args: replies.pop(0)
            world = Mock()
            world.connect.return_value = client
            return world, client
        entry = dict(kind='overlay', target='X.y', before=True, after=False)
        clean = dict(success=True, deviation=dict(entries=[]))
        for replies, calls, raises in (
                ([clean], ['deviations'], False),
                ([dict(success=True, deviation=dict(entries=[entry])), clean], ['deviations', 'revert'], False),
                ([dict(success=True, deviation=dict(entries=[entry])), dict(success=True, deviation=dict(entries=[entry]))],
                 ['deviations', 'revert'], True),
                ([dict(success=False, message='no game')], ['deviations'], False)):
            world, client = world_of(list(replies))
            with patch.object(scene, 'WORLD', world), patch.object(scene, '_game_key', return_value=('Steve1', 'steve.a', 'a')):
                if raises:
                    with self.assertRaises(R.RangeFault):
                        range_live.put_back_standalone_settings('Steve1')
                else:
                    range_live.put_back_standalone_settings('Steve1')
            self.assertEqual([c.args[1].get('action') for c in client.call.call_args_list], calls)
            self.assertTrue(all(c.args[0] == 'jawa/mod_settings_field' for c in client.call.call_args_list))
            client.close.assert_called_once()

    def test_loaded_mod_list_is_measured_and_invalidates_reuse(self):
        import hashlib
        from unittest.mock import patch
        import range_live
        status = dict(success=True, loadedSessionMatchesActive=True, restartRequired=False,
                      loadedSessionHash='loaded', activeModCount=1,
                      activeMods=[dict(packageId='core', loadedInSession=True, activeLoadOrder=0)])
        one = range_live.mod_list_stamp(status)
        changed = copy.deepcopy(status)
        changed['activeMods'].append(dict(packageId='extra', loadedInSession=True, activeLoadOrder=1))
        changed['activeModCount'] = 2
        changed['loadedSessionHash'] = 'different'
        two = range_live.mod_list_stamp(changed)
        reordered = copy.deepcopy(changed)
        reordered['activeMods'][0]['activeLoadOrder'] = 1
        reordered['activeMods'][1]['activeLoadOrder'] = 0
        three = range_live.mod_list_stamp(reordered)
        self.assertNotEqual(one, two)
        self.assertNotEqual(two['hash'], three['hash'])
        old = dict(fingerprint='source', saved={'confirmed': True}, loaded_mods=one)
        self.assertFalse(range_live.needs_rebuild(old, 'source', one))
        self.assertTrue(range_live.needs_rebuild(old, 'source', two))
        for bad in [dict(status, restartRequired=True), dict(status, loadedSessionMatchesActive=False),
                    dict(status, activeMods=[]), dict(status, loadedSessionHash=None)]:
            with self.assertRaises(R.RangeFault): range_live.mod_list_stamp(bad)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            (version / 'live_plan.md').write_text('', encoding='utf-8')
            save = root / 'range.rws'
            save.write_bytes(b'<save/>')
            rec = R.rehearse(Game(), spec(), 'same')
            rec['saved'].update(path=str(save), sha256=hashlib.sha256(b'<save/>').hexdigest())
            rec_path = root / 'rehearsal.json'
            with patch.object(range_live, 'config', return_value=spec()), \
                 patch('live_plan.parse', return_value={'scenarios': spec()['scenes']}), \
                 patch.object(range_live, 'input_hash', return_value='same'), \
                 patch.object(range_live, 'record_path', return_value=rec_path):
                R.atomic_record(rec_path, rec)
                refused = range_live.read_gate(root, 'Example')
                self.assertEqual(refused['state'], 'REFUSED')
                self.assertIn('loaded mod list', ' '.join(refused['why']))
                R.atomic_record(rec_path, dict(rec, loaded_mods=one))
                self.assertEqual(range_live.read_gate(root, 'Example')['state'], 'OK')

    def test_long_scene_renews_pins_and_expired_pins_never_pass(self):
        import range_live
        from types import SimpleNamespace
        from unittest.mock import patch
        from datetime import datetime, timezone
        now=[0.0]
        class Session:
            _aliases={}
            id='driver'
            expiry=600.0
            arms=0
            calm_renewals=0
            calm_active=True
            def _call(self,tool,**args):
                if tool=='jawa/range_environment':
                    active=now[0]<self.expiry
                    if args['action']=='renew':self.expiry=now[0]+600;self.arms+=1
                    return dict(success=True,timePinned=active,temperaturePinned=active,mapIds=[1],temperaturePinnedMapIds=[1] if active else [],absoluteTick=100,
                        expiresUtc=datetime.fromtimestamp(self.expiry,timezone.utc).isoformat())
                if tool=='jawa/calm_profile':
                    if args['action']=='renew':self.calm_renewals+=1
                    if args['action']=='arm':raise AssertionError('renewal reset the quiet profile')
                    return dict(success=True,armed=self.calm_active)
                return dict(success=True)
            def _look(self,tool,**args):return self._call(tool,**args)
            def run(self,**args):return 'hit'
        for expired in ('none','pins','calm'):
            now[0]=0.0;session=Session();session.calm_active=expired!='calm'
            driver=range_live.LibraryDriver(session,{})
            driver.expected_pins=(True,True);driver.pinned_maps=[1];driver._renew_before=300
            original=session._call
            def read(s,staged):
                for t in ([700] if expired=='pins' else [100,350,650,1000]):
                    now[0]=t;s._call('read')
                return {}
            driver.module=lambda row:SimpleNamespace(read=read)
            with patch.object(range_live.time,'monotonic',side_effect=lambda:now[0]), \
                 patch.object(range_live.time,'time',side_effect=lambda:now[0]):
                if expired!='none':
                    with self.assertRaisesRegex(R.RangeFault,'expired'):driver.read({},dict(aliases={},data={}))
                else:
                    driver.read({},dict(aliases={},data={}))
                    self.assertGreaterEqual(session.arms,2)
                    self.assertEqual(session.calm_renewals,session.arms)
            self.assertEqual(session._call,original)

    def test_quiet_arm_waits_for_the_game_to_be_entered_after_a_load(self):
        # Steve1 2026-12-12: right after a scene's reload the bridge refused the calm arm ('the TPS lifecycle has not
        # entered this game') and the whole diagnostic was lost; minutes later the same game read profile standard/1
        import range_live
        from unittest.mock import patch
        now=[0.0]
        refusal=dict(success=False,refused=True,error='REFUSED in the CAMPAIGN profile: jawa/calm_profile is quiet-world; '
                     'profile: loaded save unknown (the TPS lifecycle has not entered this game (still loading, or the sampler faulted))')
        for refusals,other in ((3,None),(10**6,None),(0,dict(success=False,error='bad spec'))):
            class Session:
                id='driver';arms=0
                def _look(self,tool,**args):
                    self.arms+=1
                    if self.arms<=refusals:return dict(refusal)
                    return other or dict(success=True,armed=True)
            session=Session();driver=range_live.LibraryDriver(session,{})
            renewer=Session();renewer.arms=0;rdriver=range_live.LibraryDriver(renewer,{})
            with patch.object(range_live.time,'monotonic',side_effect=lambda:now[0]), \
                 patch.object(range_live.time,'sleep',side_effect=lambda d:now.__setitem__(0,now[0]+d)):
                now[0]=0.0
                if refusals==3:
                    self.assertEqual(driver.arm_calm('{}').get('armed'),True);self.assertEqual(session.arms,4)
                    # every call waits on the same refusal: the scene's renewal was refused so after a reload too
                    now[0]=0.0
                    self.assertEqual(rdriver.call('jawa/calm_profile',action='renew',driver='driver').get('armed'),True)
                    self.assertEqual(renewer.arms,4)
                elif other:
                    with self.assertRaisesRegex(R.RangeFault,'bad spec'):driver.arm_calm('{}')
                    self.assertEqual(session.arms,1)
                else:
                    with self.assertRaisesRegex(R.RangeFault,'has not entered'):driver.arm_calm('{}')
                    self.assertLess(session.arms,1000)

    def test_long_stage_renews_pins(self):
        # A range of many bays stages for longer than the pin lease (WreckedMachines, 2026-12-11: the pins expired
        # during staging and the next bay's interferer census read SITE). The stage renews as the read does.
        import range_live
        from types import SimpleNamespace
        from unittest.mock import patch
        from datetime import datetime, timezone
        now=[0.0]
        class Session:
            _aliases={}
            id='driver'
            expiry=600.0
            arms=0
            def _call(self,tool,**args):
                if tool=='jawa/range_environment':
                    active=now[0]<self.expiry
                    if args['action']=='renew':self.expiry=now[0]+600;self.arms+=1
                    return dict(success=True,timePinned=active,temperaturePinned=active,mapIds=[1],temperaturePinnedMapIds=[1] if active else [],absoluteTick=100,
                        expiresUtc=datetime.fromtimestamp(self.expiry,timezone.utc).isoformat())
                if tool=='jawa/calm_profile':
                    return dict(success=True,armed=True)
                if tool=='jawa/list_things':
                    return dict(success=True,isCompleteList=True,things=[])
                return dict(success=True)
            def _look(self,tool,**args):return self._call(tool,**args)
        for expired in (False,True):
            now[0]=0.0;session=Session()
            driver=range_live.LibraryDriver(session,{})
            driver.expected_pins=(True,True);driver.pinned_maps=[1];driver._renew_before=300
            original=session._call
            def stage(s,bay):
                for t in ([700] if expired else [100,350,650,1000]):
                    now[0]=t;s._look('jawa/build_batch')
                return {}
            driver.module=lambda row:SimpleNamespace(stage=stage)
            with patch.object(range_live.time,'monotonic',side_effect=lambda:now[0]), \
                 patch.object(range_live.time,'time',side_effect=lambda:now[0]):
                if expired:
                    with self.assertRaisesRegex(R.RangeFault,'expired'):driver.stage({'name':'yard'},dict(name='yard',rect=[0,0,5,5]))
                else:
                    driver.stage({'name':'yard'},dict(name='yard',rect=[0,0,5,5]))
                    self.assertGreaterEqual(session.arms,2)
            self.assertEqual(session._call,original)

    def test_one_long_game_run_renews_during_the_hand_status_polls(self):
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from unittest.mock import patch
        import range_live

        now = [0.0]
        events = []

        class Session:
            id = 'driver'
            _aliases = {}
            expiry = 600

            def __init__(self):
                self.hand = SimpleNamespace(call=self._call)  # RunUntil captures a bound transport.

            def _call(self, tool, **args):
                if tool == 'jawa/run_until':
                    return dict(stage='running')
                events.append((tool, args['action']))
                if tool == 'jawa/calm_profile':
                    return dict(success=True, armed=True)
                if args['action'] == 'renew':
                    self.assert_owner(args['driver'])
                    self.expiry = now[0] + 600
                active = now[0] < self.expiry
                return dict(success=True, timePinned=active, temperaturePinned=active, mapIds=[1],
                            temperaturePinnedMapIds=[1] if active else [], absoluteTick=100,
                            outdoorTemperature=21, expiresUtc=datetime.fromtimestamp(self.expiry, timezone.utc).isoformat())

            def assert_owner(self, driver):
                if driver != self.id:
                    raise AssertionError('renewal lost its owner')

            def _look(self, tool, **args):
                return self._call(tool, **args)

            def run(self, **args):
                for time in (250, 301, 601, 602, 903, 1200):
                    now[0] = time
                    self.hand.call('jawa/run_until', action='status')
                return 'hit'

        session = Session()
        driver = range_live.LibraryDriver(session, {}, rehearsal_speed='Ultrafast')
        driver.expected_pins, driver.pinned_maps = (True, True), [1]
        driver._renew_before = 300
        driver.module = lambda _: SimpleNamespace(read=lambda s, _: s.run(until=5400))
        call = session.hand.call
        with patch.object(range_live.time, 'monotonic', side_effect=lambda: now[0]),              patch.object(range_live.time, 'time', side_effect=lambda: now[0]):
            self.assertEqual(driver.read({}, dict(aliases={}, data={})), 'hit')
        self.assertEqual(driver.control_renewals, 3)
        self.assertEqual(events.count(('jawa/range_environment', 'renew')), 3)
        self.assertEqual(events.count(('jawa/calm_profile', 'renew')), 3)
        self.assertEqual(session.hand.call, call)

    def test_a_scenes_own_save_and_reload_is_not_an_expired_quiet_profile(self):
        """DirectSun's camp scene (rehearsal 7, ArchSmall, 2026-12-13): the adapter leaves the quiet profile before the
        scene's own save, and its reload arms the profile again. A renewal that fell due between the two read the
        adapter's own leave as 'SITE: quiet profile expired during the scene' and threw the rehearsal away."""
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from unittest.mock import patch
        from contextlib import redirect_stderr
        from io import StringIO
        import range_live, scene_modcheck

        now = [0.0]
        due = ['leave']

        class Session:
            id = 'driver'
            _aliases = {}
            _insession = True
            contract = None

            def __init__(self):
                self.expiry = 600.0
                self.armed = True
                self.pinned = True
                self.renewed_at = []

            def _call(self, tool, **args):
                if tool == 'jawa/range_environment':
                    if args['action'] == 'arm':
                        self.pinned = True
                    if args['action'] in ('arm', 'renew'):
                        self.expiry = now[0] + 600
                    return dict(success=True, timePinned=self.pinned, temperaturePinned=self.pinned, mapIds=[1],
                                temperaturePinnedMapIds=[1] if self.pinned else [], absoluteTick=100,
                                outdoorTemperature=21,
                                expiresUtc=datetime.fromtimestamp(self.expiry, timezone.utc).isoformat())
                if tool == 'jawa/calm_profile':
                    if args['action'] == 'leave':
                        self.armed = False
                        if due[0] == 'leave':
                            now[0] = 301.0  # the renewal falls due between the leave and the save
                    if args['action'] == 'arm':
                        self.armed = True
                    if args['action'] == 'renew':
                        self.renewed_at.append(now[0])
                    return dict(success=True, armed=self.armed, lastLeave=['put back: left by driver'])
                if tool == 'jawa/list_pawns':
                    return dict(pawns=[dict(id='Human1')])
                return dict(success=True)

            def _look(self, tool, **args):
                return self._call(tool, **args)

            def _end_hand(self, how, driver):
                self._insession = False

            def _receipt(self, name):
                return {}

            def _load(self, p, save, rec):
                self.armed = False  # a load drops the pins and the profile until the reload arms them again
                self.pinned = False
                if due[0] == 'load':
                    now[0] = 301.0  # the renewal falls due between the load and the re-arm

            def _settle(self, p, save):
                pass

            def _arm(self, p, contract, rec):
                self._insession = True

            def run(self, **args):
                return 'hit'

        def drive(read):
            now[0] = 0.0
            session = Session()
            driver = range_live.LibraryDriver(session, {})
            driver.expected_pins, driver.pinned_maps = (True, True), [1]
            driver._renew_before = 300
            driver.module = lambda _: SimpleNamespace(read=read)
            with patch.object(range_live.time, 'monotonic', side_effect=lambda: now[0]), \
                 patch.object(range_live.time, 'time', side_effect=lambda: now[0]), \
                 redirect_stderr(StringIO()):  # the adapter's RELOAD line
                return driver, session, driver.read({}, dict(aliases={}, data={}))

        def camp(s, _):
            bridge = scene_modcheck.RangeBridge(s, 'live')
            bridge.call('rimworld/save_game', saveName='ds_camp_cold')
            bridge.call('rimworld/load_game_ready', saveName='ds_camp_cold')
            self.assertEqual(s.renewed_at, [], 'no renewal while the adapter holds the profile down')
            now[0] = 310.0
            bridge.call('jawa/build_batch', ops='')
            return 'read'

        for due[0] in ('leave', 'load'):
            with self.subTest(due=due[0]):
                driver, session, result = drive(camp)
                self.assertEqual(result, 'read')
                self.assertEqual((driver.control_renewals, session.renewed_at), (1, [310.0]),
                                 'the due renewal follows the reload')
        def save_only(s, _):
            scene_modcheck.RangeBridge(s, 'live').call('rimworld/save_game', saveName='ds_never_loaded')
            return 'read'

        for due[0] in ('none', 'leave'):
            with self.subTest(save_only_due=due[0]):
                with self.assertRaisesRegex(R.RangeFault, 'SITE: .*ds_never_loaded.*never loaded back'):
                    drive(save_only)

        def lost(s, _):
            s.armed = False  # the profile went down and no adapter says why: a lost driver
            now[0] = 301.0
            s._look('jawa/build_batch')
            return 'read'

        with self.assertRaisesRegex(R.RangeFault, 'quiet profile expired during the scene'):
            drive(lost)

    def test_a_scene_that_loads_a_foreign_save_reads_the_pins_on_its_maps(self):
        """WreckedMachines' from_saves_of_play (ArchSmall rehearsal, 2026-12-13 21:24 PST): sc_whole_journey loads a save of
        play (wm_whole_journey_start), whose maps carry other ids than the range's. The adapter's reload re-arms the pins on
        that save's map, and the driver, which read the pins on the range's armed map ids, read 'SITE: range environment pins
        expired during the scene' at its next renewal. A re-arm after a load hands the driver the maps it armed."""
        from datetime import datetime, timezone
        from types import SimpleNamespace
        from unittest.mock import patch
        from contextlib import redirect_stderr
        from io import StringIO
        import range_live, scene_modcheck

        now = [0.0]

        class Session:
            id = 'driver'
            _aliases = {}
            _insession = True
            contract = None

            def __init__(self):
                self.current, self.pinned, self.expiry, self.renewed = 1, [1], 600.0, 0

            def _call(self, tool, **args):
                if tool == 'jawa/range_environment':
                    if args['action'] == 'arm':
                        self.pinned = [self.current]
                    if args['action'] in ('arm', 'renew'):
                        self.expiry = now[0] + 600
                        self.renewed += args['action'] == 'renew'
                    return dict(success=True, timePinned=bool(self.pinned), temperaturePinned=self.current in self.pinned,
                                mapIds=list(self.pinned), temperaturePinnedMapIds=list(self.pinned), absoluteTick=100,
                                outdoorTemperature=21, expiresUtc=datetime.fromtimestamp(self.expiry, timezone.utc).isoformat())
                if tool == 'jawa/calm_profile':
                    return dict(success=True, armed=True)
                if tool == 'jawa/list_pawns':
                    return dict(pawns=[dict(id='Human1')])
                return dict(success=True)

            def _look(self, tool, **args):
                return self._call(tool, **args)

            def _end_hand(self, how, driver):
                self._insession = False

            def _receipt(self, name):
                return {}

            def _load(self, p, save, rec):
                self.current, self.pinned = 7, []   # another game: its map has its own id, and no pin stands

            def _settle(self, p, save):
                pass

            def _arm(self, p, contract, rec):
                self._insession = True

            def run(self, **args):
                return 'hit'

        def journey(s, _):
            bridge = scene_modcheck.RangeBridge(s, 'live')
            bridge.call('rimworld/load_game_ready', saveName='wm_whole_journey_start')
            now[0] = 310.0
            bridge.call('jawa/build_batch', ops='')
            return 'read'

        session = Session()
        driver = range_live.LibraryDriver(session, {})
        driver.module = lambda _: SimpleNamespace(read=journey)
        with patch.object(range_live.time, 'monotonic', side_effect=lambda: now[0]), \
             patch.object(range_live.time, 'time', side_effect=lambda: now[0]), redirect_stderr(StringIO()):
            driver._arm_pins(session._look('jawa/range_environment', action='arm'), (True, True))
            self.assertEqual((driver.pinned_maps, driver._renew_before), ([1], 300))
            self.assertEqual(driver.read({}, dict(aliases={}, data={})), 'read')
        self.assertEqual((driver.pinned_maps, session.renewed), ([7], 1))

    def test_fast_rehearsal_clock_is_explicit_and_cannot_drive_a_visit(self):
        import json
        from unittest.mock import patch
        from contextlib import redirect_stdout, redirect_stderr
        from io import StringIO
        from types import SimpleNamespace
        import range_live, scene
        with tempfile.TemporaryDirectory() as tmp, \
             patch('report_cards.live_gate',return_value={'state':'OPEN','why':[]}), \
             patch.object(range_live,'config',return_value=spec()), \
             patch.object(range_live,'input_hash',return_value='source'), \
             patch.object(range_live,'record_path',return_value=Path(tmp)/'record.json'), \
             patch.object(range_live,'summary_path',return_value=Path(tmp)/'summary.json'), \
             patch.object(range_live,'runtime_mod_list',return_value={'hash':'list'}), \
             patch.object(range_live, 'put_back_standalone_settings'), \
             patch.object(range_live,'empty_stage_reusable',return_value=True), \
             patch.object(scene,'open') as opened, \
             patch.object(range_live,'LibraryDriver') as driver, \
             patch.object(R,'rehearse',return_value={'state':'COMPLETE'}), \
             redirect_stdout(StringIO()), redirect_stderr(StringIO()):
            self.assertEqual(range_live.main(['rehearse','Example','--game','free','--speed','Ultrafast']),0)
            self.assertEqual(driver.call_args.kwargs['rehearsal_speed'],'Ultrafast')
            record = json.loads((Path(tmp)/'record.json').read_text(encoding='utf-8'))
            self.assertEqual(record.get('rehearsal_speed'), 'Ultrafast')
            with self.assertRaises(SystemExit) as exc:
                range_live.main(['plant-fire','Example','--game','free','--speed','Ultrafast'])
            self.assertEqual(exc.exception.code,2)      # --speed is for rehearse and visit only (a visit takes it since scene_speed.py)
            self.assertEqual(opened.call_count, 1)
        speeds = []
        class NullSession:
            def run(self, **args):
                speeds.append(args.get('speed'))
                return SimpleNamespace(why='hit', tick_from=0, tick=args['until'])
        range_live.LibraryDriver(NullSession(), {}, rehearsal_speed='Ultrafast').advance(120)
        self.assertEqual(speeds, ['Normal'])

    def test_rehearsal_step_clock_does_not_leak_into_visits(self):
        import range_live
        from types import SimpleNamespace
        class Session:
            _aliases = {}
            def run(self, **args): return args.get('speed', 'Normal')
        session = Session()
        driver = range_live.LibraryDriver(session, {}, rehearsal_speed='Step')
        driver.module = lambda row: SimpleNamespace(read=lambda s, state: s.run(until=1, limit=2))
        self.assertEqual(driver.read({}, {'aliases': {}, 'data': {}}), 'Step')
        self.assertEqual(session.run(), 'Normal')

    def test_report_cards_reads_rehearsal(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'rimflow'))
        import report_cards as RC
        states = {card: (RC.COMPLETE, 'done') for card in RC.CARDS}
        plan = dict(state='OK', runs={'check': 'quiet'})
        with patch.object(RC, 'rehearsal_read', return_value=dict(state='REFUSED', why=['UNRUN quiet'], path='rehearse')):
            red = RC.acceptance_gate('.', 'Example', fast_add=True, fx_plan=lambda m: plan, fx_stage=lambda m: {'state': 'GREEN', 'why': 'planted: the offline stage check reads GREEN', 'path': ''})
        with patch.object(RC, 'rehearsal_read', return_value=dict(state='OK', why=[])):
            green = RC.acceptance_gate('.', 'Example', fast_add=True, fx_plan=lambda m: plan, fx_stage=lambda m: {'state': 'GREEN', 'why': 'planted: the offline stage check reads GREEN', 'path': ''})
        self.assertEqual(red['state'], RC.GATE_REFUSED)
        self.assertIn('UNRUN quiet', ' '.join(red['why']))
        self.assertEqual(green['state'], RC.GATE_OPEN)

    def test_gate_names_the_command_for_a_missing_rehearsal(self):
        import sys
        from unittest.mock import patch
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'rimflow'))
        import range_live
        import report_cards as RC

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            (version / 'live_plan.md').write_text('', encoding='utf-8')
            plan = dict(state='OK', runs={'a': 'quiet', 'b': 'quiet', 'c': 'burn'})
            with patch.object(range_live, 'config', return_value=spec()), \
                 patch('live_plan.parse', return_value={'scenarios': spec()['scenes']}), \
                 patch.object(range_live, 'input_hash', return_value='same'), \
                 patch.object(range_live, 'record_path', return_value=root / 'rehearsal.json'):
                result = RC.acceptance_gate(root, 'Example', fast_add=True, fx_plan=lambda mod: plan, fx_stage=lambda m: {'state': 'GREEN', 'why': 'planted: the offline stage check reads GREEN', 'path': ''})
        self.assertEqual(result['state'], RC.GATE_REFUSED)
        self.assertEqual(result['path'],
                         'python3 src/RimMandrake/Utils/range_live.py rehearse Example --game <free-game>')

    def test_unrelated_mod_xml_keeps_the_range_current(self):
        # A def edit in a mod the range never loads leaves the fingerprint; the mod's own and its listed dependency's do not.
        import json
        from unittest.mock import patch
        import range_live
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            utils = root / 'src' / 'RimMandrake' / 'Utils'
            utils.mkdir(parents=True)
            for name in ('scene_range.py', 'range_live.py', 'range_maps.py', 'range_map_driver.py', 'scene.py', 'scene_names.py', 'scene_world.py',
                         'stage_map.py', 'scene_stations.py'):
                (utils / name).write_text('#', encoding='utf-8')
            tools = root / 'src' / 'RimMandrake' / 'bridgetools' / 'JawaBench.BridgeTools'
            tools.mkdir(parents=True)
            for name in ('JawaBenchRangeTools.cs', 'JawaBenchSocietyTools.cs', 'JawaBenchMapTools.cs',
                         'JawaBenchMapInfoTools.cs','JawaBenchCalmProfile.cs','JawaBenchRangeMapCore.cs'):
                (tools / name).write_text('//', encoding='utf-8')
            defs = {}
            for folder, pid in (('Example', 'mandrake.rm.example'), ('Needed', 'mandrake.rm.needed'),
                                ('Other', 'mandrake.rm.other')):
                about = root / 'src' / 'RimMandrake' / folder / 'About'
                about.mkdir(parents=True)
                (about / 'About.xml').write_text('<ModMetaData><packageId>%s</packageId></ModMetaData>' % pid, encoding='utf-8')
                defs[folder] = root / 'src' / 'RimMandrake' / folder / 'Defs' / 'D.xml'
                defs[folder].parent.mkdir()
                defs[folder].write_text('<Defs/>', encoding='utf-8')
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            for name in ('range.json', 'live_plan.md', 'locked_bars.json'):
                (version / name).write_text('{}', encoding='utf-8')
            (version / 'small_list.json').write_text(json.dumps(
                dict(mod='Example', tier='no_such_tier', also={'mandrake.rm.needed': 'a dependency'})), encoding='utf-8')
            module = root / 'src' / 'RimMandrake' / 'Example' / 'range_scenes.py'
            module.write_text('#', encoding='utf-8')
            spec_ = dict(scenes=[dict(module='src/RimMandrake/Example/range_scenes.py')])
            with patch.object(range_live, 'HERE', utils), patch('scene.scene_imports', return_value=([], [], [])):
                first = range_live.input_hash(root, 'Example', spec_)
                for path in (utils / 'range_maps.py', utils / 'range_map_driver.py',
                             tools / 'JawaBenchRangeMapCore.cs'):
                    with self.subTest(range_input=path.name):
                        original = path.read_text(encoding='utf-8')
                        path.write_text(original + '\n', encoding='utf-8')
                        self.assertNotEqual(range_live.input_hash(root, 'Example', spec_), first)
                        path.write_text(original, encoding='utf-8')
                defs['Other'].write_text('<Defs><ThingDef/></Defs>', encoding='utf-8')
                self.assertEqual(range_live.input_hash(root, 'Example', spec_), first)
                defs['Needed'].write_text('<Defs><ThingDef/></Defs>', encoding='utf-8')
                second = range_live.input_hash(root, 'Example', spec_)
                self.assertNotEqual(second, first)
                defs['Example'].write_text('<Defs><ThingDef/></Defs>', encoding='utf-8')
                self.assertNotEqual(range_live.input_hash(root, 'Example', spec_), second)

    def test_gate_reads_a_rehearsal_made_on_the_other_machine(self):
        # A rehearsal record lives on the game's machine; the repo summary lets the other machine's gate read it.
        import json
        from unittest.mock import patch
        import range_live
        out = R.rehearse(Game(), spec(), 'same')
        out.update(loaded_mods={'hash': 'mods', 'packages': ['x'] * 500}, game='ArchBig',
                   saved=dict(out['saved'], path=r'D:\\Other\\Saves/RM_Range_Example.rws', sha256='abc', defs='d'))
        out['scenes']['quiet']['readings']['a']['evidence'] = 'e' * 100000
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            (version / 'live_plan.md').write_text('', encoding='utf-8')
            there = root / 'other_machine' / 'rehearsal.json'
            here = root / 'this_machine' / 'rehearsal.json'
            with patch.object(range_live, 'config', return_value=spec()), \
                 patch('live_plan.parse', return_value={'scenarios': spec()['scenes']}), \
                 patch.object(range_live, 'input_hash', return_value='same'), \
                 patch('game_paths.win_to_wsl', return_value=str(root / 'absent.rws')):
                range_live.write_record(root, 'Example', there, out)
                summary = version / 'range_rehearsal.json'
                self.assertLess(len(summary.read_text(encoding='utf-8')), 20000)
                with patch.object(range_live, 'record_path', return_value=here):
                    gate = range_live.read_gate(root, 'Example')
                    self.assertEqual(gate['state'], 'OK', gate)
                    # A newer local record (a rehearsal that failed here) wins over the older summary.
                    range_live.R.atomic_record(here, dict(state='INCOMPLETE', fingerprint='same', written=1e12))
                    self.assertEqual(range_live.read_gate(root, 'Example')['state'], 'REFUSED')
                # A summary whose record is stale or incomplete never opens the gate.
                range_live.write_record(root, 'Example', there, dict(out, fingerprint='old'))
                with patch.object(range_live, 'record_path', return_value=here.with_name('none.json')):
                    self.assertEqual(range_live.read_gate(root, 'Example')['state'], 'REFUSED')

    def test_a_homed_mod_loads_its_homes(self):
        # A mod built inside other mods' folders (code_home.json) has no package of its own: the range loads the folder
        # of each home, never the mod's name (DirectSun, 2026-12-12: MOD_NOT_LOADED: not in the loaded list: DirectSun).
        import json
        import range_live
        import rerun_relation
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'src' / 'RimMandrake' / 'Own').mkdir(parents=True)
            self.assertEqual(range_live.range_mods(root, 'Own', {'scenes': [{'needs_mods': ['Other', 'Own']}]}),
                             ['Own', 'Other'])
            real = rerun_relation.code_homes
            rerun_relation.code_homes = lambda mod, root=None: ([{'folder': 'src/RimMandrake/CreatureBehaviors'},
                                                                 {'folder': 'src/RimMandrake/SolarMirrors/'}]
                                                                if mod == 'Homed' else None)
            try:
                self.assertEqual(range_live.range_mods(root, 'Homed', {'scenes': [{}]}),
                                 ['CreatureBehaviors', 'SolarMirrors'])
            finally:
                rerun_relation.code_homes = real

    def test_absent_range_names_the_port(self):
        # A mod with a live plan and no range.json cannot pass by `rehearse`: the path names the port.
        import json
        import range_live
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            version = root / 'design' / 'concepts' / 'Example' / 'version'
            version.mkdir(parents=True)
            (version / 'live_plan.md').write_text('', encoding='utf-8')
            result = range_live.read_gate(root, 'Example')
            self.assertEqual(result['state'], 'REFUSED')
            self.assertIn('no range.json', ' '.join(result['why']))
            self.assertTrue(result['path'].startswith('port the live plan'), result['path'])
            self.assertIn('design/concepts/Example/version/range.json', result['path'])
            self.assertIn('roles/builder.md', result['path'])
            # The adapter module that range.json names is absent: the same port path, never rehearse.
            spec_ = spec()
            spec_['scenes'][0]['module'] = 'src/RimMandrake/Example/range_scenes.py'
            (version / 'range.json').write_text(json.dumps(spec_), encoding='utf-8')
            result = range_live.read_gate(root, 'Example')
            self.assertEqual(result['state'], 'REFUSED')
            self.assertIn('src/RimMandrake/Example/range_scenes.py', ' '.join(result['why']))
            self.assertTrue(result['path'].startswith('port the live plan'), result['path'])

    def test_wsl_capture_metadata_is_written_beside_the_image(self):
        from unittest.mock import patch
        from contextlib import chdir
        import scene_world, game_paths
        with tempfile.TemporaryDirectory() as tmp, chdir(tmp):
            destination=Path(tmp)/'capture.png.json'
            with patch.object(game_paths,'win_to_wsl',return_value=str(destination)) as convert:
                scene_world.RealWorld().save(r'D:\proof\capture.png.json','{}')
            self.assertTrue(destination.exists())
            self.assertEqual(destination.read_text(),'{}')
            convert.assert_called_once_with(r'D:\proof\capture.png.json')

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

    def test_a_scene_on_its_own_generated_map_keeps_the_range_pins(self):
        """WreckedMachines' wrecks_in_the_world (rehearsal on ArchBig, 2026-12-13 12:27 PST): its runs settle a map of their
        own (Map_54) and stand on it for minutes. jawa/range_environment reads temperaturePinned for the CURRENT map, so a
        renewal that fell due there read False and threw 'SITE: range environment pins expired during the scene' though
        the range map's pin stood (temperaturePinnedMapIds). The pins are read on the maps they were armed on."""
        from datetime import datetime, timezone
        import range_live

        class Session:
            id = 'driver'
            _aliases = {}

            def __init__(self, held):
                self.held = held            # the range map ids whose temperature pin stands now
                self.current = 1            # the map the camera stands on
                self.renewed = 0

            def _look(self, tool, **args):
                if tool == 'jawa/range_environment':
                    if args['action'] == 'renew':
                        self.renewed += 1
                    return dict(success=True, timePinned=True, temperaturePinned=self.current in self.held,
                                mapIds=[1], temperaturePinnedMapIds=list(self.held), absoluteTick=100,
                                outdoorTemperature=21, expiresUtc=datetime.fromtimestamp(
                                    range_live.time.time() + 600, timezone.utc).isoformat())
                if tool == 'jawa/calm_profile':
                    return dict(success=True, armed=True)
                return dict(success=True)

        def driver_on(session):
            d = range_live.LibraryDriver(session, {})
            d._arm_pins(session._look('jawa/range_environment', action='arm'), (True, True))
            d._renew_before = 0.0
            return d

        moved = Session(held=[1])
        d = driver_on(moved)
        moved.current = 54                  # the scene's run settles a map of its own and stands there
        d.refresh_environment()
        self.assertEqual((moved.renewed, d.control_renewals), (1, 1))
        gone = Session(held=[1])
        d = driver_on(gone)
        gone.current, gone.held = 54, []    # the range map's own pin is gone: still a SITE fault
        with self.assertRaisesRegex(R.RangeFault, r'pins expired during the scene \(\d+ s since the previous driver call, \d+ s since the last renewal'):
            d.refresh_environment()
        unarmed = Session(held=[1])
        d = range_live.LibraryDriver(unarmed, {})
        with self.assertRaisesRegex(R.RangeFault, 'armed map'):
            d._arm_pins(dict(timePinned=True, temperaturePinned=True, mapIds=[],
                             expiresUtc=datetime.now(timezone.utc).isoformat()), (True, True))


# The boundary reader follows these named entry points; unittest discovery remains available.
def _utility_case(name):
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'UtilityCreatures'))
    from selftest_utilitycreatures_range import UtilityRangeTests
    UtilityRangeTests(name).debug()


def t_test_declared_churn_is_recorded_never_an_interferer():
    RangeTests('test_declared_churn_is_recorded_never_an_interferer').test_declared_churn_is_recorded_never_an_interferer()


def t_test_held_settings_are_on_through_every_null_and_off_for_every_read():
    RangeTests('test_held_settings_are_on_through_every_null_and_off_for_every_read').test_held_settings_are_on_through_every_null_and_off_for_every_read()


def t_test_a_stage_that_reloads_gets_the_hold_back_before_the_next_tick():
    RangeTests('test_a_stage_that_reloads_gets_the_hold_back_before_the_next_tick').test_a_stage_that_reloads_gets_the_hold_back_before_the_next_tick()


def t_test_the_hold_is_written_again_before_every_null_advance():
    RangeTests('test_the_hold_is_written_again_before_every_null_advance').test_the_hold_is_written_again_before_every_null_advance()


def t_test_driver_hold_reads_back_and_lift_gives_the_first_value_back():
    RangeTests('test_driver_hold_reads_back_and_lift_gives_the_first_value_back').test_driver_hold_reads_back_and_lift_gives_the_first_value_back()


def t_test_null_names_interferers():
    RangeTests('test_null_names_interferers').debug()


def t_test_fire_bays_are_separated():
    RangeTests('test_fire_bays_are_separated').debug()


def t_test_the_save_stands_through_code_def_and_plan_changes():
    RangeTests('test_the_save_stands_through_code_def_and_plan_changes').debug()


def t_test_rehearsal_records_each_bar():
    RangeTests('test_rehearsal_records_each_bar').debug()


def t_test_failed_null_never_runs_scene():
    RangeTests('test_failed_null_never_runs_scene').debug()


def t_test_gate_requires_current_saved_rehearsals():
    RangeTests('test_gate_requires_current_saved_rehearsals').debug()


def t_test_interferer_refuses_before_stage():
    RangeTests('test_interferer_refuses_before_stage').debug()


def t_test_absent_range_names_the_port():
    RangeTests('test_absent_range_names_the_port').debug()


def t_test_gate_reads_a_rehearsal_made_on_the_other_machine():
    RangeTests('test_gate_reads_a_rehearsal_made_on_the_other_machine').debug()


def t_test_unrelated_mod_xml_keeps_the_range_current():
    RangeTests('test_unrelated_mod_xml_keeps_the_range_current').debug()


def t_test_manifest_and_independent_observations_match_live_plan():
    _utility_case('test_manifest_and_independent_observations_match_live_plan')


def t_test_real_stages_place_their_cast_without_running_the_simulation():
    _utility_case('test_real_stages_place_their_cast_without_running_the_simulation')


def t_test_stage_state_survives_json_and_read_never_calls_stage():
    _utility_case('test_stage_state_survives_json_and_read_never_calls_stage')


def t_test_settings_read_uses_saved_state_and_localizes_all_off_error():
    _utility_case('test_settings_read_uses_saved_state_and_localizes_all_off_error')


def t_test_rehearsal_continues_after_unread_scene():
    RangeTests('test_rehearsal_continues_after_unread_scene').debug()


def t_test_rehearsal_stops_only_on_a_fault_that_poisons():
    RangeTests('test_rehearsal_stops_only_on_a_fault_that_poisons').debug()


def t_test_one_rehearsal_records_every_staging_fault_and_goes_on():
    RangeTests('test_one_rehearsal_records_every_staging_fault_and_goes_on').debug()


def t_test_a_staging_fault_that_poisons_stops_and_says_so():
    RangeTests('test_a_staging_fault_that_poisons_stops_and_says_so').debug()


def t_test_a_fault_that_leaves_an_interferer_makes_the_next_fault_dependent():
    RangeTests('test_a_fault_that_leaves_an_interferer_makes_the_next_fault_dependent').debug()


def t_test_recorded_nulls_gate_only_the_owning_scene():
    from selftest_range_live import SceneGateTests
    SceneGateTests("test_recorded_nulls_gate_only_the_owning_scene").debug()


def t_test_scene_fingerprints_follow_imports():
    from selftest_range_live import SceneGateTests
    SceneGateTests("test_scene_fingerprints_follow_imports").debug()


def t_test_scene_rehearsal_stages_only_selected_maps():
    from selftest_range_live import SceneGateTests
    SceneGateTests("test_scene_rehearsal_stages_only_selected_maps").debug()


def t_test_saved_cast_rehearsal_calls_no_generators():
    from selftest_range_live import SceneGateTests
    SceneGateTests("test_saved_cast_rehearsal_calls_no_generators").debug()


def main():
    t_test_recorded_nulls_gate_only_the_owning_scene()
    t_test_scene_fingerprints_follow_imports()
    t_test_scene_rehearsal_stages_only_selected_maps()
    t_test_saved_cast_rehearsal_calls_no_generators()
    # The boundary checker follows explicit named entries; discovery also runs every newer regression.
    t_test_null_names_interferers()
    t_test_declared_churn_is_recorded_never_an_interferer()
    t_test_held_settings_are_on_through_every_null_and_off_for_every_read()
    t_test_driver_hold_reads_back_and_lift_gives_the_first_value_back()
    t_test_fire_bays_are_separated()
    t_test_the_save_stands_through_code_def_and_plan_changes()
    t_test_rehearsal_records_each_bar()
    t_test_rehearsal_continues_after_unread_scene()
    t_test_rehearsal_stops_only_on_a_fault_that_poisons()
    t_test_one_rehearsal_records_every_staging_fault_and_goes_on()
    t_test_a_staging_fault_that_poisons_stops_and_says_so()
    t_test_a_fault_that_leaves_an_interferer_makes_the_next_fault_dependent()
    t_test_failed_null_never_runs_scene()
    t_test_gate_requires_current_saved_rehearsals()
    t_test_interferer_refuses_before_stage()
    t_test_absent_range_names_the_port()
    t_test_gate_reads_a_rehearsal_made_on_the_other_machine()
    t_test_unrelated_mod_xml_keeps_the_range_current()
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(RangeTests)
    result = unittest.TextTestRunner().run(suite)
    if not result.wasSuccessful():
        return 1
    for name in ('test_manifest_and_independent_observations_match_live_plan',
                 'test_real_stages_place_their_cast_without_running_the_simulation',
                 'test_stage_state_survives_json_and_read_never_calls_stage',
                 'test_settings_read_uses_saved_state_and_localizes_all_off_error'):
        _utility_case(name)
    print('PASS quiet range boundary and adapter checks')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
