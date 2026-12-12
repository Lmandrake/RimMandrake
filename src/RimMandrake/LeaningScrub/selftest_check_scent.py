"""sc_scent's observation instrument: healthy evidence and hostile streams, offline."""
import copy
import unittest
import check_scent as C


def arm(name):
    positive = name.startswith('upwind_')
    range_ = int(name.split('_')[-1]) if positive or name == 'beyond_4' else 16
    distance = {4: 2, 16: 8, 30: 23}.get(range_, 8)
    person = ((20 - distance,20) if positive else
              (12,20) if name == 'beyond_4' else
              (24,20) if name == 'downwind' else (0,20) if name == 'beyond' else (16,20))
    rows = [dict(rec='open'), dict(rec='track', name='animal.pos', st='ok', v='20,20', tick=0)]
    if name != 'no_person':
        rows.append(dict(rec='track',name='person.pos',st='ok',v='%d,%d' % person,tick=0))
    if positive:
        rows += [dict(rec='job_start', alias='animal', thing=17, tick=1,
                      job='Flee#42', **{'def':'Flee'}, giver='JobGiver_AnimalFlee', current=True),
                 dict(rec='track', name='animal.pos', st='ok', v='24,20', tick=4)]
    rows += [dict(rec='end'), dict(rec='close', dropped=0, drained=True,
                 cast={'members':2 - int(name == 'no_person'), 'reconcile':[],
                       'taps':{'dropped':0,'hooks':[{'hook':'cast.job_start','coverage':'ok'}]}})]
    for n,row in enumerate(rows):
        row['n'] = n
    rows[-1]['rows'] = len(rows)-1
    return dict(name=name, start=(20,20), person=person, animal=17, wind=(1,0), range=range_,
                rows=rows, tick_from=0, tick=4 if positive else C.PHASE_TICKS, expected=positive)


class ScentInstrument(unittest.TestCase):
    def healthy(self):
        return [arm(name) for name in C.ARM_NAMES]

    def test_clean_controls_and_autonomous_flee(self):
        self.assertEqual(C.offences(self.healthy()), [])

    def test_rejects_each_corruption(self):
        edits = [lambda a: a[0]['rows'].pop(1),
                 lambda a: a[0]['rows'][3].update(giver='player'),
                 lambda a: a[0]['rows'][3].update(thing=99),
                 lambda a: a[0]['rows'][3].update(current=False),
                 lambda a: a[0]['rows'][4].update(v='20,20'),
                 lambda a: a[-1]['rows'].insert(2, dict(a[0]['rows'][3])),
                 lambda a: a[-1].update(tick=1),
                 lambda a: a[0]['rows'][-1].update(dropped=1),
                 lambda a: a[0]['rows'][-1].update(cast=None),
                 lambda a: a.append(copy.deepcopy(a[0])),
                 lambda a: a.pop()]
        for edit in edits:
            data = self.healthy()
            edit(data)
            self.assertTrue(C.offences(data), edit)
        print('sc_scent instrument worst missed corruptions=0 limit=0 cases=%d' % len(edits))

    def test_interfering_fire_is_site_evidence(self):
        data = self.healthy()
        data[0]['rows'][2] = dict(data[0]['rows'][2], rec='fire')
        self.assertTrue(any(s.startswith('UNMEASURED') for s in C.offences(data)))

    def test_malformed_trace_cannot_pass(self):
        for value in (None, [], [None], [dict(name='broken', rows=[None])]):
            self.assertTrue(C.offences(value))
        data = self.healthy()
        del data[0]['rows'][3]['tick']
        self.assertTrue(C.offences(data))

    def test_disabled_job_tap_never_proves_absence(self):
        data = self.healthy()
        data[-1]['rows'][-1]['cast']['taps']['hooks'][0]['coverage'] = 'disabled'
        self.assertTrue(C.offences(data))

    def test_direction_control_that_wandered_into_range_is_unmeasured(self):
        data = self.healthy()
        sample = next(a for a in data if a['name'] == 'beyond')
        sample.update(range=16, wind=(1,0), person=(0,20), start=(20,20))
        sample['rows'][1]['v'] = '10,20'
        self.assertTrue(any(s.startswith('UNMEASURED') for s in C.offences(data)))

    def test_trace_cannot_attribute_an_unrelated_giver(self):
        data = self.healthy()
        data[0]['rows'][3]['giver'] = 'JobGiver_AnimalFlee'
        data[0]['rows'][3]['def'] = 'Wander'
        self.assertTrue(C.offences(data))


# Full entry tests exercise the real observe/session/recovery implementation with a scripted bridge.
# This is an instrument test, never an assertion that the production C# behaves like the fake.
import contextlib
import json
import types
from unittest.mock import patch
import pathlib
import sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'Utils'))


class Bridge:
    def __init__(self, corruption=None):
        self.tick = 0
        self.pawns = []
        self.settings = {k: 16 if k == 'leanScentRange' else True for k in C.SETTINGS}
        self.saved = None
        self.bindings = {}
        self.trace = []
        self.corruption = corruption
        self.scene_records = []
        self.runs = 0

    def call(self, tool, **args):
        if tool == 'jawa/site_state':
            return dict(success=True, mapId=1, pawns=copy.deepcopy(self.pawns), storyteller={'def':'test'},
                        conditions=[], weather={'cur':'Clear'}, incidentQueue={'countBefore':0,'countAfter':0})
        if tool == 'jawa/list_pawns':
            return dict(success=True, pawns=copy.deepcopy(self.pawns), truncated=0)
        if tool == 'jawa/list_things':
            return dict(success=True, things=[])
        if tool == 'rimworld/save_game':
            self.saved = copy.deepcopy((self.tick, self.pawns))
        elif tool == 'rimworld/load_game_ready':
            self.tick, self.pawns = copy.deepcopy(self.saved)
            if self.corruption == 'recovery' and self.runs:
                self.tick += 1
        elif tool == 'jawa/set_draft':
            next(p for p in self.pawns if p['id'] == args['pawnId'])['drafted'] = args['drafted']
        elif tool == 'jawa/session':
            if args['action'] == 'open':
                self.previous = dict(self.settings)
                overlay = json.loads(args['overlay'])
                for e in overlay['entries']:
                    self.settings[e['field']] = {'True':True, 'False':False}.get(e['value'], e['value'])
                return dict(success=True, recordDir='fake', writerSession='fake', stage='open')
            if args['action'] == 'bind':
                self.bindings = json.loads(args['bindings'])
            if args['action'] == 'close':
                self.settings = self.previous
                return dict(success=True, stage='closed')
        elif tool == 'jawa/run_until':
            if args['action'] == 'start':
                self.runs += 1
                assert json.loads(args['until']) == {'cmp':[{'p':'game.tick'},'==',-1]}
                assert args['limit'] == C.PHASE_TICKS
                animal = next(p for p in self.pawns if p['id'] == self.bindings['animal'])
                person = next((p for p in self.pawns if p['id'] == self.bindings.get('person')), None)
                scent = (person and self.settings['leanScentEnabled'] and animal['kind'] != 'RM_Fuzzviper'
                         and animal['faction'] == 'none' and person['x'] < animal['x']
                         and animal['x'] - person['x'] <= (16 if self.corruption == 'fixed_range'
                                                       else float(self.settings['leanScentRange'])))
                self.trace = [dict(rec='open'), dict(rec='track', name='animal.pos', st='ok',v='100,100',tick=0)]
                if person:
                    self.trace.append(dict(rec='track',name='person.pos',st='ok',v='%d,%d' % (person['x'],person['z']),tick=0))
                if scent:
                    self.trace += [dict(rec='job_start', alias='animal', thing=1, tick=1, job='Flee#42',
                                        **{'def':'Flee'}, giver='JobGiver_AnimalFlee', current=True),
                                   dict(rec='track', name='animal.pos',st='ok',v='104,100',tick=4)]
                self.trace += [dict(rec='end', n=len(self.trace)),dict(rec='close',n=len(self.trace)+1,
                    dropped=0,drained=True,cast={'members':len(self.pawns),'reconcile':[],'taps':{'dropped':0,'hooks':[{'hook':'cast.job_start','coverage':'ok'}]}})]
                for n,row in enumerate(self.trace):
                    row['n'] = n
                self.trace[-1]['rows'] = len(self.trace)-1
                if self.corruption == 'forced' and scent:
                    self.trace[3]['giver'] = 'direct'
                self.tick += C.PHASE_TICKS
            return dict(success=True,stage='closed',why='limit',run='fake',tickFrom=0,tick=self.tick)
        return dict(success=True)

    def spawn(self, t, kind, x, z, faction='none'):
        pid = 'Pawn%d' % (len(self.pawns)+1)
        self.pawns.append(dict(id=pid,kind=kind,x=x,z=z,faction=faction))
        return pid

    def V(self):
        @contextlib.contextmanager
        def comp(*_a, **_kw):
            yield
        def fail(msg):
            raise AssertionError(msg)
        def unread(_t, msg):
            raise RuntimeError('UNMEASURED: '+msg)
        return types.SimpleNamespace(_comp=comp, _live=lambda t:t.session is not None,
            _ok=lambda r,w:C._ok(r,w), _get_setting=lambda t,k:self.settings[k],
            _game_tick=lambda t:self.tick, _set=lambda t,k,v:self.settings.update({k:v}),
            _scene_load=lambda t,n:self.call('rimworld/load_game_ready'),
            SCENE_RECORD=lambda *a:self.scene_records.append(a[0]), CONCEPT='concept',
            _lean_wind=lambda t:(1,0), _spawn=self.spawn, SETTINGS='Settings.Type',
            _note=lambda *a:None, _fail=fail, _unmeasured=unread)


class FullEntry(unittest.TestCase):
    def test_declaration_calls_no_bridge(self):
        b = Bridge()
        C.run(types.SimpleNamespace(session=None), b.V())
        self.assertFalse(b.scene_records)

    def test_healthy_entry_restores_identity_and_settings(self):
        b = Bridge()
        before = dict(b.settings)
        t = types.SimpleNamespace(session=b, anchor=(100,100), bridge_call=b.call)
        with patch('scene_world.RealWorld', return_value=types.SimpleNamespace(read_trace=lambda *_a:b.trace)):
            C.run(t, b.V())
        self.assertEqual(b.pawns, [])
        self.assertEqual(b.tick, 0)
        self.assertEqual(b.settings, before)
        self.assertEqual(b.scene_records, ['scene-begin','scene-end'])
        self.assertEqual(b.runs, len(C.ARM_NAMES))

    def test_forced_job_never_passes_the_entry(self):
        b = Bridge('forced')
        t = types.SimpleNamespace(session=b,anchor=(100,100),bridge_call=b.call)
        with patch('scene_world.RealWorld', return_value=types.SimpleNamespace(read_trace=lambda *_a:b.trace)):
            with self.assertRaisesRegex(AssertionError, 'forced'):
                C.run(t,b.V())
        self.assertEqual(b.scene_records, ['scene-begin','scene-end'])

    def test_fixed_default_range_never_passes_the_entry(self):
        b = Bridge('fixed_range')
        t = types.SimpleNamespace(session=b, anchor=(100, 100), bridge_call=b.call)
        with patch('scene_world.RealWorld', return_value=types.SimpleNamespace(read_trace=lambda *_a: b.trace)):
            with self.assertRaises(AssertionError) as failure:
                C.run(t, b.V())
        self.assertIn('upwind_30: no autonomous scent flee', str(failure.exception))
        self.assertIn('beyond_4: excluded scent arm started a flee', str(failure.exception))
        self.assertEqual(b.scene_records, ['scene-begin', 'scene-end'])

    def test_failed_restore_keeps_recovery_open(self):
        b = Bridge('recovery')
        t = types.SimpleNamespace(session=b,anchor=(100,100),bridge_call=b.call)
        with patch('scene_world.RealWorld', return_value=types.SimpleNamespace(read_trace=lambda *_a:b.trace)):
            with self.assertRaisesRegex(RuntimeError,'recovery'):
                C.run(t,b.V())
        self.assertEqual(b.scene_records, ['scene-begin'])


if __name__ == '__main__':
    unittest.main()
