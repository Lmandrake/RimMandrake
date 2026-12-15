#!/usr/bin/env python3
"""keeper_check: does a keeper or standing save hold its scene? Offline, against planted save files and a fake game.
Page: design/specs/2026-12-14-keeper-check/boundary.md."""
import io
import json
import os
import runpy
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'rimflow'))
import keeper_check as K           # noqa: E402

PLAYER, INSECT, TRIBE = 'Faction_1', 'Faction_2', 'Faction_3'


def pawn(d, fac, x, z, ident, downed=False, mental=None):
    return ('<thing Class="Pawn"><def>%s</def><id>%s</id><pos>(%d, 0, %d)</pos><faction>%s</faction>'
            '<healthTracker><healthState>%s</healthState></healthTracker>%s</thing>'
            % (d, ident, x, z, fac or 'null', 'Down' if downed else 'Mobile',
               '<mindState><mentalStateHandler><curState Class="%s"/></mentalStateHandler></mindState>' % mental
               if mental else ''))


def thing(d, x, z, fac=None, ident='t'):
    return '<thing Class="Building"><def>%s</def><id>%s</id><pos>(%d, 0, %d)</pos>%s</thing>' % (
        d, ident, x, z, '<faction>%s</faction>' % fac if fac else '')


def a_map(uid, size, cam, things='', lords='', conditions=''):
    return ('<li><uniqueID>%d</uniqueID><mapInfo><size>(%d, 1, %d)</size><parent>WorldObject_%d</parent></mapInfo>'
            '<lordManager><lords>%s</lords></lordManager><gameConditionManager><activeConditions>%s</activeConditions>'
            '</gameConditionManager><rememberedCameraPos><rootPos>(%s, 26.8, %s)</rootPos><rootSize>18</rootSize>'
            '</rememberedCameraPos><things>%s</things></li>' % (uid, size, size, uid, lords, conditions, cam[0], cam[1],
                                                                things))


def save(maps, current=1, queued=0, world_conditions=''):
    facs = ''.join('<li><def>%s</def><loadID>%s</loadID><relations>%s</relations></li>' % (
        d, fid.split('_')[1], rel) for d, fid, rel in (
        ('PlayerColony', PLAYER, ''),
        ('Insect', INSECT, '<li><other>%s</other><kind>Hostile</kind></li>' % PLAYER),
        ('TribeRough', TRIBE, '<li><other>%s</other><kind>Hostile</kind></li>' % PLAYER)))
    inc = ''.join('<li><firingInc><def>RaidEnemy</def></firingInc><fireTick>9</fireTick></li>' for _ in range(queued))
    wcond = '<gameConditionManager><activeConditions>%s</activeConditions></gameConditionManager>' % world_conditions if world_conditions else ''
    return ('<?xml version="1.0"?><savegame><meta><modIds><li>ludeon.rimworld</li></modIds></meta><game>'
            '<currentMapIndex>%d</currentMapIndex><storyteller><def>Cassandra</def><incidentQueue><queuedIncidents>%s'
            '</queuedIncidents></incidentQueue></storyteller><world><factionManager><allFactions>%s</allFactions>'
            '</factionManager>%s</world><maps>%s</maps></game></savegame>' % (current, inc, facs, wcond, ''.join(maps)))


GREEN_ROOM = a_map(0, 250, (120.5, 139.5), pawn('Human', PLAYER, 125, 125, 'Human1'))
CONTRACT = {'cast': [{'def': 'Human', 'faction': 'player', 'count': 2}],
            'stages': [{'def': 'SolarGenerator', 'count': 1}], 'rect': [40, 40, 20, 20]}
SCENE_MAP = pawn('Human', PLAYER, 45, 45, 'Human2') + pawn('Human', PLAYER, 50, 50, 'Human3') + thing(
    'SolarGenerator', 55, 55, PLAYER, 'Sol1')


KEEPER = 'SITTING_Fake_1_yard_lamp'
FORCED = '<li Class="GameCondition_ForceWeather"><def>WeatherController</def><permanent>True</permanent></li>'


class ForcedWeatherGame(object):
    """A paused game with the scene's cast in place, a calm profile armed by 'drv' that forces Clear weather ('calm'),
    and a forced weather that an earlier save carried in and nobody owns ('orphan', as RM_TestSite_calm_v3 holds from
    tick 1). Its save writes each forced weather in force onto the scene map, as RimWorld 1.7 does."""

    def __init__(self, folder, save_breaks=False, set_aside=True):
        self.folder, self.save_breaks, self.has_set_aside = folder, save_breaks, set_aside
        self.calls, self.calm, self.conds, self.aside = [], 'drv', ['orphan', 'calm'], []
        self.saved_conditions, self.mark_at_save, self.session = None, None, None

    def rearm(self):
        return self.call('jawa/calm_profile', action='arm', driver='drv')

    def call(self, tool, **kw):
        self.calls.append((tool, kw.get('action')))
        if tool == 'jawa/calm_profile':
            if kw['action'] == 'read':
                return {'armed': self.calm is not None, 'driver': self.calm}
            if kw['action'] == 'leave':
                if kw.get('driver') != self.calm:
                    return {'success': False, 'armed': True, 'error': 'another driver'}
                self.calm = None
                self.conds.remove('calm')
                return {'success': True, 'armed': False}
            if kw['action'] == 'arm':
                self.calm = kw['driver']
                self.conds.append('calm')
                return {'success': True, 'armed': True}
        if tool == 'jawa/game_condition':
            if not self.has_set_aside:
                return {'success': False, 'error': "action must be start|end."}
            if kw['action'] == 'set_aside':
                self.aside, self.conds = self.conds, []
                return {'success': True, 'setAside': len(self.aside)}
            if kw['action'] == 'put_back':
                back, self.aside = self.aside, []
                self.conds += back
                return {'success': True, 'putBack': len(back), 'notPutBack': []}
        if tool == 'jawa/list_pawns':
            return {'pawns': [{'def': 'Human', 'isPlayer': True}, {'def': 'Human', 'isPlayer': True}]}
        if tool == 'rimworld/save_game':
            if self.save_breaks:
                raise RuntimeError('the save call broke')
            self.saved_conditions = list(self.conds)
            self.mark_at_save = getattr(self.session, 'range_quiet_down', None)
            with open(os.path.join(self.folder, kw['saveName'] + '.rws'), 'w', encoding='utf-8') as f:
                f.write(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP,
                                                conditions=FORCED * len(self.conds))]))
            return {'success': True}
        return {'success': True}


class KeeperCheck(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def put(self, name, text):
        p = os.path.join(self.dir, name + '.rws')
        with open(p, 'w', encoding='utf-8') as f:
            f.write(text)
        return p

    def check(self, text, contract=CONTRACT, name='SITTING_Fake_1_yard_lamp'):
        return K.decide(K.read_save(self.put(name, text)), contract, 'lamp')

    # ------------------------------------------------------------------------------------- the four answers
    def test_holds_when_cast_things_camera_and_quiet_all_read(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        self.assertEqual(v['answer'], K.HOLDS, v)
        self.assertFalse(v['missing'])

    def test_empty_names_each_missing_cast_thing_and_the_camera_off_the_map(self):
        # the DirectSun case of 2026-12-14: the cast stood on the green room, the camera of the green room was off the
        # 120-cell scene map, and the scene map held only the generated map's own life
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (130.5, 139.5), pawn('Dromedary', None, 10, 10, 'D1'))]))
        self.assertEqual(v['answer'], K.EMPTY, v)
        text = ' '.join(v['missing'])
        self.assertIn('Human', text)
        self.assertIn('SolarGenerator', text)
        self.assertIn('off the 120x120 map', text)

    def test_camera_on_the_map_but_outside_the_rect_is_missing(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (100.5, 100.5), SCENE_MAP)]))
        self.assertEqual(v['answer'], K.EMPTY, v)
        self.assertIn('outside the scene rect', ' '.join(v['missing']))

    def test_the_camera_is_read_from_the_current_map_never_the_first(self):
        # the green room's camera (120, 139) is on map 0; the current map's own camera decides
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        self.assertEqual(v['camera'][:2], [50, 50])

    def test_dirty_names_an_undeclared_hostile_with_its_place(self):
        bugs = pawn('Megascarab', INSECT, 90, 90, 'Megascarab7')
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + bugs)]))
        self.assertEqual(v['answer'], K.DIRTY, v)
        self.assertIn('Megascarab', ' '.join(v['interferers']))
        self.assertRegex(K.line(KEEPER, v), r'Megascarab[^;|]*\(map 1, cell 90,90\)')

    def test_a_hostile_on_any_map_and_a_hostile_lord_are_dirty(self):
        lord = '<li><faction>%s</faction><lordJob Class="LordJob_SleepThenAssaultColony"/></li>' % INSECT
        v = self.check(save([a_map(0, 250, (1, 1), pawn('Mech_Lancer', INSECT, 3, 3, 'L1'), lords=lord),
                             a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        self.assertEqual(v['answer'], K.DIRTY, v)
        self.assertEqual(sorted({r['kind'] for r in v['quiet']['breaches']}), ['hostile', 'lord'])

    def test_a_hostile_building_is_a_threat_only_when_it_can_act(self):
        # the live census's rule (JawaBenchVitals.IsThreatStructure): a turret, a pawn spawner, a dormancy comp, a
        # condition causer, or any building of a non-humanlike faction; a hostile tribe's battery cannot act
        inert = thing('Battery', 60, 60, TRIBE, 'Bat1') + thing('PowerConduit', 61, 60, TRIBE, 'Con1')
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + inert)]))
        self.assertEqual(v['answer'], K.HOLDS, v)
        turret = '<thing Class="Building_TurretGun"><def>Turret_MiniTurret</def><id>T1</id><pos>(9, 0, 9)</pos>' \
                 '<faction>%s</faction></thing>' % TRIBE
        spawner = '<thing Class="Building"><def>MechAssembler</def><id>SP1</id><pos>(9, 0, 10)</pos>' \
                  '<faction>%s</faction><nextPawnSpawnTick>50</nextPawnSpawnTick></thing>' % TRIBE
        dormant = '<thing Class="Building"><def>MechNode</def><id>D1</id><pos>(9, 0, 11)</pos>' \
                  '<faction>%s</faction><wakeUpOnTick>100</wakeUpOnTick></thing>' % TRIBE
        causer = '<thing Class="Building"><def>SunBlocker</def><id>C1</id><pos>(9, 0, 12)</pos>' \
                 '<faction>%s</faction><causedConditions/></thing>' % TRIBE
        hive = thing('Hive', 8, 8, INSECT, 'Hive1')
        for extra in (turret, spawner, dormant, causer, hive):
            v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + extra)]))
            self.assertEqual(v['answer'], K.DIRTY, (extra, v))

    def test_a_declared_hostile_is_no_interferer(self):
        c = dict(CONTRACT, declared=[{'kind': 'hostile', 'def': 'Megascarab', 'why': 'the scene shoves it with a blast'}])
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + pawn('Megascarab', INSECT, 51, 51,
                                                                                        'M1'))]), contract=c)
        self.assertEqual(v['answer'], K.HOLDS, v)

    def test_a_fire_a_downed_colonist_and_a_queued_incident_are_dirty(self):
        for extra, queued, kind in (('<thing Class="Fire"><def>Fire</def><pos>(44, 0, 44)</pos></thing>', 0, 'fire'),
                                    (pawn('Human', PLAYER, 46, 46, 'H9', downed=True), 0, 'downed'),
                                    ('', 2, 'incident')):
            v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + extra)], queued=queued))
            self.assertEqual(v['answer'], K.DIRTY, (kind, v))
            self.assertIn(kind, {r['kind'] for r in v['quiet']['breaches']})

    def test_a_saved_game_condition_is_dirty(self):
        # RimWorld 1.7 writes gameConditionManager/activeConditions (a keeper of 2026-12-14 kept a permanent
        # WeatherController forced Clear that no load owns)
        cond = '<li Class="GameCondition_ForceWeather"><def>WeatherController</def><permanent>True</permanent></li>'
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP, conditions=cond)]))
        self.assertEqual(v['answer'], K.DIRTY, v)
        self.assertIn('WeatherController', ' '.join(v['interferers']))
        wcond = '<li Class="GameCondition_ToxicFallout"><def>ToxicFallout</def></li>'
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)], world_conditions=wcond))
        self.assertEqual(v['answer'], K.DIRTY, v)
        self.assertIn('ToxicFallout', ' '.join(v['interferers']))

    def test_the_storyteller_switch_is_the_sessions_not_the_saves(self):
        reading = K.read_save(self.put('S', save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)])))
        reading['quiet']['storyteller'] = True        # a plain load runs the storyteller; no save can hold it off
        v = K.decide(reading, CONTRACT, 'lamp')
        self.assertEqual(v['answer'], K.HOLDS, v)
        self.assertIn('storyteller', ' '.join(v['notes']))

    def test_empty_and_dirty_together_answer_empty_and_name_both(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), pawn('Megaspider', INSECT, 9, 9, 'S1'))]))
        self.assertEqual(v['answer'], K.EMPTY)
        self.assertTrue(v['interferers'])

    def test_a_file_that_cannot_be_read_could_not_look_never_empty(self):
        for text in ('<savegame><game>', '<savegame/>'):
            v = self.check(text)
            self.assertEqual(v['answer'], K.COULD_NOT_LOOK, v)
        v = K.decide(K.read_save(os.path.join(self.dir, 'absent.rws')), CONTRACT, 'lamp')
        self.assertEqual(v['answer'], K.COULD_NOT_LOOK)

    def test_a_current_map_index_off_the_map_list_could_not_look(self):
        v = self.check(save([GREEN_ROOM], current=3))
        self.assertEqual(v['answer'], K.COULD_NOT_LOOK, v)

    # ------------------------------------------------------------------------------------- the contract
    def test_no_contract_is_a_finding_against_the_scene_and_never_holds(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]), contract=None)
        self.assertEqual(v['answer'], K.UNDECLARED, v)
        self.assertIn('declares no', ' '.join(v['contract']))

    def test_a_contract_without_rect_or_cast_is_a_finding(self):
        for c in ({'cast': CONTRACT['cast']}, {'rect': [40, 40, 20, 20]}):
            v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]), contract=c)
            self.assertEqual(v['answer'], K.UNDECLARED, (c, v))

    def test_with_no_contract_nothing_of_the_players_on_the_current_map_is_empty(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), pawn('Dromedary', None, 10, 10, 'D1'))]),
                       contract=None)
        self.assertEqual(v['answer'], K.EMPTY, v)
        self.assertIn('nothing of the player', ' '.join(v['missing']))

    def test_with_no_contract_a_hostile_is_still_dirty(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP + pawn('Megascarab', INSECT, 9, 9, 'M'))]),
                       contract=None)
        self.assertEqual(v['answer'], K.DIRTY, v)

    def test_rect_around_cast_puts_the_camera_inside_the_cast_box(self):
        c = dict(CONTRACT, rect='around_cast')
        self.assertEqual(self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]), contract=c)['answer'],
                         K.HOLDS)
        self.assertEqual(self.check(save([GREEN_ROOM, a_map(1, 120, (100.5, 10.5), SCENE_MAP)]), contract=c)['answer'],
                         K.EMPTY)

    def test_a_malformed_contract_refuses(self):
        for bad in ({'cast': [{'faction': 'player'}], 'rect': [1, 1, 2, 2]}, {'cast': [], 'rect': [1, 2]},
                    {'cast': [{'def': 'Human', 'faction': 'enemy'}], 'rect': [1, 1, 2, 2]}):
            with self.assertRaises(K.ContractFault):
                K.check_contract(bad)

    def test_around_cast_pad_must_be_whole_nonnegative_cells(self):
        K.check_contract(dict(CONTRACT, rect='around_cast', pad=0))
        for pad in ('wide', -1, 1.5, True):
            with self.subTest(pad=pad), self.assertRaises(K.ContractFault):
                K.check_contract(dict(CONTRACT, rect='around_cast', pad=pad))

    def test_unread_folder_sets_exit_even_when_a_keeper_holds(self):
        import game_lock
        import sitting_step
        name = 'SITTING_Fake_1_yard_lamp'
        path = self.put(name, save([GREEN_ROOM, a_map(1, 120, (50, 50), SCENE_MAP)]))
        driver = Mock()
        driver.claim.return_value = (True, '')
        driver.saves_dir.return_value = self.dir
        driver.call.return_value = {'packageIds': ['ludeon.rimworld']}
        for mode in (['--remote'], ['--live', '--game', 'Fake1']):
            with self.subTest(mode=mode), patch.object(K, 'keepers', return_value=(
                    [(name, 'Fake1', path)], ['remote listing failed'])), patch.object(
                    K, 'read_contracts', return_value={'scenes': {'lamp': CONTRACT}}), patch.object(
                    sitting_step, 'RealDriver', return_value=driver), patch.object(game_lock, 'release'), patch.object(
                    K, 'read_live', return_value=K.read_save(path)), patch('sys.stdout', new_callable=io.StringIO) as out:
                status = K.main(['check', 'Fake'] + mode)
                self.assertIn('HOLDS 1', out.getvalue())
                self.assertEqual(status, 2)
                self.assertIn('remote listing failed', out.getvalue())

    def test_contract_of_a_save_takes_the_longest_scene_key_it_ends_with(self):
        doc = {'schema': 1, 'scenes': {'lamp': {'rect': [1, 1, 1, 1]}, 'yard_lamp': {'rect': [2, 2, 2, 2]}}}
        self.assertEqual(K.contract_of(doc, 'SITTING_Fake_1_yard_lamp')[0], 'yard_lamp')
        self.assertEqual(K.contract_of(doc, 'SITTING_Fake_1_shed'), (None, None))

    # ------------------------------------------------------------------------------------- the staging guard
    def test_name_or_refuse_keeps_a_save_that_holds_and_renames_empty_or_dirty_aside(self):
        good = self.put('SITTING_Fake_1_yard_lamp', save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        v = K.name_or_refuse(good, CONTRACT, 'lamp')
        self.assertEqual((v['answer'], v['path']), (K.HOLDS, good))
        self.assertTrue(os.path.exists(good))
        bad = self.put('SITTING_Fake_2_yard_lamp', save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), '')]))
        v = K.name_or_refuse(bad, CONTRACT, 'lamp')
        self.assertEqual(v['answer'], K.EMPTY)
        self.assertFalse(os.path.exists(bad))
        self.assertTrue(os.path.basename(v['path']).startswith('REFUSED_EMPTY_SITTING_Fake_2'), v['path'])
        self.assertTrue(os.path.exists(v['path']))
        bugs = pawn('Megascarab', INSECT, 90, 90, 'M1')
        dirty = Path(self.put('SITTING_Fake_3_yard_lamp', save([GREEN_ROOM, a_map(1, 120, (50, 50), SCENE_MAP + bugs)])))
        refused = dirty.with_name('REFUSED_DIRTY_' + dirty.name)
        v = K.name_or_refuse(dirty, CONTRACT, 'lamp')
        self.assertEqual((v['answer'], v['path']), (K.DIRTY, str(refused)))
        self.assertFalse(dirty.exists())
        self.assertTrue(refused.is_file())

    def test_name_or_refuse_names_an_undeclared_scene_and_says_so(self):
        p = self.put('SITTING_Fake_3_yard_lamp', save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        v = K.name_or_refuse(p, None, 'lamp')
        self.assertEqual((v['answer'], v['path']), (K.UNDECLARED, p))

    def test_a_refused_name_is_no_keeper_of_any_mod(self):
        import sitting_step
        for mod in ('Fake', 'GimmeSomeSlack'):
            self.assertFalse(any(('REFUSED_EMPTY_SITTING_%s_1_x' % mod).startswith(p)
                                 for p in sitting_step.save_prefixes(mod)))

    def test_precheck_says_when_the_cast_is_on_the_current_map(self):
        pawns = [{'def': 'Human', 'faction': 'PlayerColony', 'isPlayer': True, 'x': 45, 'z': 45},
                 {'def': 'Human', 'faction': 'PlayerColony', 'isPlayer': True, 'x': 46, 'z': 45}]
        self.assertEqual(K.cast_missing_live(pawns, CONTRACT), [])
        self.assertTrue(K.cast_missing_live(pawns[:1], CONTRACT))
        self.assertTrue(K.cast_missing_live([], None))           # no contract: no player pawn is not yet placed
        self.assertEqual(K.cast_missing_live(pawns[:1], None), [])

    def test_mod_of_and_contract_for_read_the_mods_contract_file(self):
        self.assertEqual(K.mod_of('GSS_SITTING_3_shock_yard_zap'), 'GimmeSomeSlack')
        self.assertEqual(K.mod_of('SITTING_DirectSun_2_ds_x_sun_by_height'), 'DirectSun')
        self.assertIsNone(K.mod_of('RM_Range_DirectSun'))
        root = Path(self.dir)
        p = K.contracts_path(root, 'Fake')
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({'schema': 1, 'mod': 'Fake', 'scenes': {'lamp': CONTRACT}}))
        self.assertEqual(K.contract_for('SITTING_Fake_1_yard_lamp', root), ('lamp', CONTRACT))
        self.assertEqual(K.contract_for('SITTING_Fake_1_yard_shed', root), ('SITTING_Fake_1_yard_shed', None))

    def test_not_placed_reads_the_pawns_once_and_an_unread_list_is_not_placed(self):
        calls = []

        def call(tool, **kw):
            calls.append(tool)
            return {'pawns': [{'def': 'Human', 'isPlayer': True}]}
        self.assertEqual(K.not_placed(call, None), [])
        self.assertEqual(calls, ['jawa/list_pawns'])
        self.assertTrue(K.not_placed(call, CONTRACT))
        self.assertTrue(K.not_placed(lambda tool, **kw: {}, None))

        def broken(tool, **kw):
            raise RuntimeError('bridge down')
        self.assertIn('could not be read', K.not_placed(broken, None)[0])

    def test_guard_waits_for_the_file_then_refuses_an_empty_keeper(self):
        import time
        p = self.put('SITTING_Fake_4_yard_lamp', save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), '')]))
        v = K.guard(p, 'SITTING_Fake_4_yard_lamp', since=time.time(), root=Path(self.dir), sleep=lambda s: None)
        self.assertEqual(v['answer'], K.EMPTY)
        self.assertIn('REFUSED_EMPTY_', v['path'])
        v = K.guard(os.path.join(self.dir, 'never.rws'), 'SITTING_Fake_5_x', since=time.time(), root=Path(self.dir),
                    sleep=lambda s: None, budget_s=0.05)
        self.assertEqual(v['answer'], K.COULD_NOT_LOOK)

    # ------------------------------------------------------------------------------------- the live reading
    def test_observer_guards_successful_save_even_if_post_save_clock_fails(self):
        observer = K.ROOT / 'design/RimMandrake/scene_sitting_tools/ls_observer.py'
        live = Mock()
        live._SingleMapDriver = Mock()
        modules = {'range_live': live, 'range_saves': Mock(), 'shotsettle': Mock(), 'rimbridge_client': Mock()}
        modules['range_saves'].game_saves_dir.return_value = self.dir
        modules['shotsettle'].settled_shot.return_value = {}
        saved = []

        def look(tool, **kw):
            if tool == 'rimworld/save_game':
                bugs = pawn('Megascarab', INSECT, 90, 90, 'M1')
                saved.append(Path(self.put(kw['saveName'], save([GREEN_ROOM, a_map(1, 120, (50, 50), SCENE_MAP + bugs)]))))
                return {'success': True}
            if tool == 'jawa/time_clock' and saved:
                raise RuntimeError('clock failed after save')
            return {}

        driver = Mock(bays={})
        driver.s._look = look
        with patch.dict(sys.modules, modules), patch.object(sys, 'argv', [str(observer), self.dir]), \
                patch.object(sys, 'path', sys.path[:]), patch.object(sys, 'exit'), patch('sys.stdout', io.StringIO()), \
                patch.object(K, 'contract_for', return_value=('lamp', CONTRACT)):
            runpy.run_path(str(observer))['snapshot'](driver, {'name': 'lamp'}, 1)
        record = json.loads((Path(self.dir) / 'observer_leaningscrub.jsonl').read_text().splitlines()[-1])
        self.assertIn('clock failed after save', record['fault'])
        self.assertFalse(saved[0].exists())
        self.assertTrue(saved[0].with_name('REFUSED_DIRTY_' + saved[0].name).is_file())

    def live_driver(self):
        class Drv(object):
            def __init__(self):
                self.calls = []

            def call(self, tool, **kw):
                self.calls.append(tool)
                return {
                    'rimworld/load_game_ready': {'success': True},
                    'jawa/map_info': {'mapId': 1, 'sizeX': 120, 'sizeZ': 120},
                    'rimworld/get_camera_state': {'mapId': 1, 'rootPos': {'x': 50.5, 'y': 26.8, 'z': 50.5}, 'rootSize': 18},
                    'jawa/list_pawns': {'pawns': [
                        {'def': 'Human', 'faction': 'PlayerColony', 'isPlayer': True, 'x': 45, 'z': 45},
                        {'def': 'Human', 'faction': 'PlayerColony', 'isPlayer': True, 'x': 50, 'z': 50}]},
                    'jawa/list_things': {'things': [{'def': 'SolarGenerator', 'faction': 'PlayerColony',
                                                     'x': 55, 'z': 55}], 'isCompleteList': True},
                    'jawa/site_census': {'success': True, 'ticksGame': 5, 'storyteller': False, 'queued': 0,
                                         'maps': [{'id': 1, 'hostiles': []}]},
                }.get(tool, {'success': True})
        return Drv()

    def test_live_reading_is_judged_by_the_same_decider(self):
        drv = self.live_driver()
        v = K.decide(K.read_live(drv, 'SITTING_Fake_1_yard_lamp', CONTRACT), CONTRACT, 'lamp')
        self.assertEqual(v['answer'], K.HOLDS, v)
        self.assertNotIn('rimworld/step_game_ticks', drv.calls)        # a check never runs the clock
        self.assertNotIn('jawa/safe_advance', drv.calls)

    def test_live_reading_with_an_unread_census_could_not_look(self):
        drv = self.live_driver()
        call = drv.call

        def unread(tool, **kw):
            if tool in ('jawa/site_census', 'jawa/quiet_site'):
                drv.calls.append(tool)
                raise K.CallError('no such tool')
            return call(tool, **kw)

        drv.call = unread
        v = K.decide(K.read_live(drv, 'S', CONTRACT), CONTRACT, 'lamp')
        self.assertIn('jawa/site_census', drv.calls)
        self.assertEqual(v['answer'], K.COULD_NOT_LOOK, v)
        self.assertTrue(v['quiet']['unread'])
        self.assertIn('quiet reading', v['why'])

    def test_lacking_mods_lists_missing_and_raises_when_unread(self):
        p = self.put('SITTING_Fake_mods', save([GREEN_ROOM]).replace(
            '<li>ludeon.rimworld</li>', '<li>ludeon.rimworld</li><li>mandrake.rm.fake_steam</li>'))

        class Drv(object):
            def __init__(self, pkgs):
                self.pkgs = pkgs

            def call(self, tool, **kw):
                return {'packageIds': self.pkgs}
        self.assertEqual(K.lacking_mods(Drv(['ludeon.rimworld']), p), ['mandrake.rm.fake'])
        self.assertEqual(K.lacking_mods(Drv(['ludeon.rimworld', 'mandrake.rm.fake_steam']), p), [])
        with self.assertRaises(K.CallError):
            K.lacking_mods(Drv([]), p)
        with self.assertRaises(K.CallError):
            K.lacking_mods(Drv(['ludeon.rimworld']), os.path.join(self.dir, 'missing.rws'))

    def test_live_check_refuses_a_missing_mod_before_loading(self):
        import game_lock
        import sitting_step
        path = self.put(KEEPER, save([GREEN_ROOM, a_map(1, 120, (50, 50), SCENE_MAP)]).replace(
            '</modIds>', '<li>mandrake.rm.fake</li></modIds>'))
        driver = Mock()
        driver.claim.return_value = (True, '')
        driver.saves_dir.return_value = self.dir
        driver.call.return_value = {'packageIds': ['ludeon.rimworld']}
        with patch.object(K, 'keepers', return_value=([(KEEPER, 'Fake1', path)], [])), \
                patch.object(K, 'read_contracts', return_value={'scenes': {'lamp': CONTRACT}}), \
                patch.object(sitting_step, 'RealDriver', return_value=driver), patch.object(game_lock, 'release'), \
                patch('sys.stdout', new_callable=io.StringIO) as out:
            status = K.main(['check', 'Fake', '--live', '--game', 'Fake1'])
        self.assertNotIn('rimworld/load_game_ready', [call.args[0] for call in driver.call.call_args_list])
        self.assertEqual(status, 2)
        self.assertRegex(out.getvalue(), r'COULD NOT LOOK\s+' + KEEPER + r'.*mandrake\.rm\.fake')

    def test_line_has_one_line_per_save(self):
        v = self.check(save([GREEN_ROOM, a_map(1, 120, (50.5, 50.5), SCENE_MAP)]))
        self.assertNotIn('\n', K.line('SITTING_Fake_1_yard_lamp', v))

    # ------------------------------------------------------------------------------------- the save without forced weather
    def test_a_keeper_is_saved_with_no_forced_weather_and_the_calm_armed_again(self):
        game, session = ForcedWeatherGame(self.dir), Mock(range_quiet_down=None)
        game.session = session
        path = os.path.join(self.dir, KEEPER + '.rws')
        with patch.object(K, 'contract_for', return_value=('lamp', CONTRACT)):
            out = K.save_keeper(game.call, KEEPER, path, rearm=game.rearm, session=session, sleep=lambda s: None)
        self.assertEqual(out['verdict']['answer'], K.HOLDS, out)
        self.assertEqual(game.saved_conditions, [])
        self.assertEqual(game.mark_at_save, KEEPER)               # the range's renewal reads the gap as ours
        self.assertIsNone(session.range_quiet_down)
        self.assertEqual(sorted(game.conds), ['calm', 'orphan'])  # the running game is given back as it was
        self.assertEqual(game.calm, 'drv')
        order = [t for t in game.calls if t[0] != 'jawa/list_pawns']
        self.assertLess(order.index(('jawa/calm_profile', 'leave')), order.index(('jawa/game_condition', 'set_aside')))
        self.assertLess(order.index(('jawa/game_condition', 'set_aside')), order.index(('rimworld/save_game', None)))
        self.assertLess(order.index(('rimworld/save_game', None)), order.index(('jawa/game_condition', 'put_back')))
        self.assertLess(order.index(('jawa/game_condition', 'put_back')), order.index(('jawa/calm_profile', 'arm')))

    def test_put_back_and_the_calm_arm_run_when_the_save_breaks(self):
        game, session = ForcedWeatherGame(self.dir, save_breaks=True), Mock(range_quiet_down=None)
        with self.assertRaises(RuntimeError):
            K.save_keeper(game.call, KEEPER, os.path.join(self.dir, KEEPER + '.rws'), rearm=game.rearm,
                          session=session, sleep=lambda s: None)
        self.assertEqual(sorted(game.conds), ['calm', 'orphan'])
        self.assertEqual(game.calm, 'drv')
        self.assertIsNone(session.range_quiet_down)

    def test_a_calm_the_tool_cannot_arm_again_stays_armed_and_its_weather_is_still_set_aside(self):
        game = ForcedWeatherGame(self.dir)
        with patch.object(K, 'contract_for', return_value=('lamp', CONTRACT)):
            out = K.save_keeper(game.call, KEEPER, os.path.join(self.dir, KEEPER + '.rws'), sleep=lambda s: None)
        self.assertNotIn(('jawa/calm_profile', 'leave'), game.calls)
        self.assertEqual(out['verdict']['answer'], K.HOLDS, out)
        self.assertIn('stays armed', out['calm'])
        self.assertEqual(sorted(game.conds), ['calm', 'orphan'])

    def test_a_companion_without_set_aside_is_said_and_the_keeper_is_refused_dirty(self):
        game = ForcedWeatherGame(self.dir, set_aside=False)
        with patch.object(K, 'contract_for', return_value=('lamp', CONTRACT)):
            out = K.save_keeper(game.call, KEEPER, os.path.join(self.dir, KEEPER + '.rws'), sleep=lambda s: None)
        self.assertIn('COULD NOT', str(out['aside']))
        self.assertEqual(out['verdict']['answer'], K.DIRTY)
        self.assertNotIn(('jawa/game_condition', 'put_back'), game.calls)

    def test_each_sitting_tool_saves_its_keeper_without_forced_weather(self):
        """ls_observer, ds_observer and stage_keeper: the keeper each one writes holds no saved condition, and the
        running game keeps its forced weather and its calm (red before save_keeper: 108 keepers of 2026-12-14)."""
        for tool in ('ls_observer', 'ds_observer', 'stage_keeper'):
            with self.subTest(tool=tool):
                d = tempfile.mkdtemp(dir=self.dir)
                game = ForcedWeatherGame(d)
                with patch.object(K, 'contract_for', return_value=('lamp', CONTRACT)), \
                        patch.object(K, 'wait_written', return_value=True):
                    saved = getattr(self, '_keeper_by_' + tool)(game, d)
                self.assertTrue(saved.is_file(), (tool, sorted(os.listdir(d))))
                self.assertEqual(game.saved_conditions, [], tool)
                self.assertEqual(sorted(game.conds), ['calm', 'orphan'], tool)
                self.assertEqual(game.calm, 'drv', tool)

    def _keeper_by_ls_observer(self, game, d):
        observer = K.ROOT / 'design/RimMandrake/scene_sitting_tools/ls_observer.py'
        modules = {'range_live': Mock(), 'range_saves': Mock(), 'shotsettle': Mock(), 'rimbridge_client': Mock()}
        modules['range_saves'].game_saves_dir.return_value = d
        modules['shotsettle'].settled_shot.return_value = {}
        driver = Mock(bays={})
        driver.s = game.session = Mock(range_quiet_down=None, _look=game.call)
        driver.quiet = lambda scene: game.rearm()
        with patch.dict(sys.modules, modules), patch.object(sys, 'argv', [str(observer), d]), \
                patch.object(sys, 'path', sys.path[:]), patch.object(sys, 'exit'), patch('sys.stdout', io.StringIO()):
            runpy.run_path(str(observer))['snapshot'](driver, {'name': 'lamp'}, 1)
        return Path(d, 'SITTING_LeaningScrub_1_lamp.rws')

    def _keeper_by_ds_observer(self, game, d):
        observer = K.ROOT / 'design/RimMandrake/scene_sitting_tools/ds_observer.py'
        modules = {'range_live': Mock(), 'range_saves': Mock(), 'shotsettle': Mock(), 'rimbridge_client': Mock(),
                   'scene_modcheck': Mock()}
        modules['range_live'].main.return_value = 0
        modules['range_saves'].game_saves_dir.return_value = d
        modules['shotsettle'].settled_shot.return_value = {}
        game.session = Mock(range_quiet_down=None, _look=game.call)
        bridge = Mock(s=game.session, rearm_quiet=game.rearm)
        with patch.dict(sys.modules, modules), patch.object(sys, 'argv', [str(observer), 'ds_x', '1', d]), \
                patch.object(sys, 'path', sys.path[:]), patch.object(sys, 'exit'), patch('sys.stdout', io.StringIO()):
            g = runpy.run_path(str(observer))
            g['H'].run = 'scene_lamp'
            g['snapshot'](bridge, 10)
        return Path(d, 'SITTING_DirectSun_1_ds_x_lamp.rws')

    def _keeper_by_stage_keeper(self, game, d):
        import types
        core = types.SimpleNamespace(_BridgeBase=object, SuiteBridge=object, Bridge=object, SAVES=d,
                                     _wait_saved=lambda name: True)
        sys.path.insert(0, str(K.ROOT / 'design/RimMandrake/gss_scene_sitting_2026-12-14'))
        try:
            with patch.dict(sys.modules, validation_core=core):
                sys.modules.pop('stage_keeper', None)
                import stage_keeper
            stage_keeper.VC = core
            with patch.object(stage_keeper, '_shot', return_value='shot'), patch('sys.stdout', io.StringIO()):
                stage_keeper.keep(Mock(call=game.call), 'START', 'GSS_SITTING_9_lamp', None)
        finally:
            sys.path.remove(str(K.ROOT / 'design/RimMandrake/gss_scene_sitting_2026-12-14'))
            sys.modules.pop('stage_keeper', None)
        return Path(d, 'GSS_SITTING_9_lamp.rws')

    def test_committed_contracts_are_well_formed(self):
        root = HERE.parents[2]
        for p in sorted(root.glob('design/concepts/*/version/keeper_contracts.json')):
            doc = json.loads(p.read_text(encoding='utf-8'))
            self.assertEqual(doc.get('schema'), K.SCHEMA, p)
            for key, c in doc['scenes'].items():
                K.check_contract(c)


# The page's promises (design/specs/2026-12-14-keeper-check/boundary.md, Promises), each the cases its line names.
GROUPS = {
    'holds': ('test_holds_when_cast_things_camera_and_quiet_all_read',
              'test_empty_names_each_missing_cast_thing_and_the_camera_off_the_map',
              'test_camera_on_the_map_but_outside_the_rect_is_missing',
              'test_dirty_names_an_undeclared_hostile_with_its_place',
              'test_a_file_that_cannot_be_read_could_not_look_never_empty',
              'test_a_current_map_index_off_the_map_list_could_not_look'),
    'contract': ('test_no_contract_is_a_finding_against_the_scene_and_never_holds',
                 'test_a_contract_without_rect_or_cast_is_a_finding',
                 'test_with_no_contract_nothing_of_the_players_on_the_current_map_is_empty',
                 'test_with_no_contract_a_hostile_is_still_dirty'),
    'camera': ('test_the_camera_is_read_from_the_current_map_never_the_first',
               'test_rect_around_cast_puts_the_camera_inside_the_cast_box'),
    'quiet': ('test_a_hostile_on_any_map_and_a_hostile_lord_are_dirty',
              'test_a_hostile_building_is_a_threat_only_when_it_can_act',
              'test_a_fire_a_downed_colonist_and_a_queued_incident_are_dirty', 'test_a_saved_game_condition_is_dirty',
              'test_a_declared_hostile_is_no_interferer', 'test_the_storyteller_switch_is_the_sessions_not_the_saves',
              'test_empty_and_dirty_together_answer_empty_and_name_both'),
    'live': ('test_live_reading_is_judged_by_the_same_decider', 'test_live_reading_with_an_unread_census_could_not_look',
             'test_lacking_mods_lists_missing_and_raises_when_unread',
             'test_live_check_refuses_a_missing_mod_before_loading'),
    'weather': ('test_a_keeper_is_saved_with_no_forced_weather_and_the_calm_armed_again',
                'test_put_back_and_the_calm_arm_run_when_the_save_breaks',
                'test_a_calm_the_tool_cannot_arm_again_stays_armed_and_its_weather_is_still_set_aside',
                'test_a_companion_without_set_aside_is_said_and_the_keeper_is_refused_dirty',
                'test_each_sitting_tool_saves_its_keeper_without_forced_weather'),
    'form': ('test_a_malformed_contract_refuses', 'test_committed_contracts_are_well_formed',
             'test_contract_of_a_save_takes_the_longest_scene_key_it_ends_with', 'test_line_has_one_line_per_save'),
}


def _run(names):
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=0).run(
        unittest.TestSuite(KeeperCheck(n) for n in names))
    if not result.wasSuccessful():
        raise AssertionError('%d failure(s), %d error(s)' % (len(result.failures), len(result.errors)))


def t_test_holds_when_cast_things_camera_and_quiet_all_read():
    _run(GROUPS['holds'])


def t_test_no_contract_is_a_finding_against_the_scene_and_never_holds():
    _run(GROUPS['contract'])


def t_test_the_camera_is_read_from_the_current_map_never_the_first():
    _run(GROUPS['camera'])


def t_test_a_hostile_on_any_map_and_a_hostile_lord_are_dirty():
    _run(GROUPS['quiet'])


def t_test_live_reading_is_judged_by_the_same_decider():
    _run(GROUPS['live'])


def t_test_a_malformed_contract_refuses():
    _run(GROUPS['form'])


def t_test_a_keeper_is_saved_with_no_forced_weather_and_the_calm_armed_again():
    _run(GROUPS['weather'])


def t_every_other_case():
    """The staging guard's cases and every case no promise line names."""
    grouped = {n for names in GROUPS.values() for n in names}
    _run([n for n in unittest.TestLoader().getTestCaseNames(KeeperCheck) if n not in grouped])


def main():
    tests = [t_test_holds_when_cast_things_camera_and_quiet_all_read,
             t_test_no_contract_is_a_finding_against_the_scene_and_never_holds,
             t_test_the_camera_is_read_from_the_current_map_never_the_first,
             t_test_a_hostile_on_any_map_and_a_hostile_lord_are_dirty,
             t_test_live_reading_is_judged_by_the_same_decider, t_test_a_malformed_contract_refuses,
             t_test_a_keeper_is_saved_with_no_forced_weather_and_the_calm_armed_again, t_every_other_case]
    bad = 0
    for t in tests:
        try:
            t()
            print('PASS %s' % t.__name__)
        except AssertionError as e:
            bad += 1
            print('FAIL %s: %s' % (t.__name__, e))
    print('%s: %d/%d' % ('GREEN' if not bad else 'RED', len(tests) - bad, len(tests)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
