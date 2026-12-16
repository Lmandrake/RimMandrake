#!/usr/bin/env python3
"""Scene gate regressions; recorded nulls and scripted games, no live state."""
import copy
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import range_live as L
import scene_range as R
from selftest_scene_range import Game, spec

ROOT=Path(__file__).resolve().parents[3]
EVIDENCE=ROOT/'design/specs/2026-12-10-quiet-range/evidence'

class SceneGateTests(unittest.TestCase):
    def test_recorded_nulls_gate_only_the_owning_scene(self):
        configuration=json.loads((ROOT/'design/concepts/LeaningScrub/version/range.json').read_text())
        cuts=json.loads((EVIDENCE/'leaningscrub_nulls.json').read_text())
        for run,dirty in [('r49',None),('r50','home_routes_expedition'),('r51b','vine_rooms')]:
            record=json.loads((EVIDENCE/(run+'.json')).read_text())
            after=iter(record['scenes'])
            for null in cuts[run]['nulls']:
                key=null['key'];reading={k:v for k,v in null.items() if k!='key'}
                if key=='null_after_load':record['scenes'][next(after)][key]=reading
                else:record[key]=reading
            record['staged']={s['name']:{} for s in configuration['scenes']}
            record['null']['map_ids']={name:row['mapId'] for name,row in record['saved']['maps'].items()}
            env={slot['tile_env']:str(record['saved']['maps'][slot['name']]['tile']) for slot in configuration['maps']}
            env.update({name:'1' for name in configuration.get('tile_inputs',[])})
            with patch.dict(os.environ,env):
                for scene in configuration['scenes']:
                    got=R.record_reading(record,configuration,record['fingerprint'],purpose='visit',scene_name=scene['name'])
                    expected='REFUSED' if dirty is None or scene['name']==dirty else 'FIXTURE_READY'
                    self.assertEqual(got['state'],expected,(run,scene['name'],got))

    def test_shared_bay_and_global_faults(self):
        configuration=spec();record=R.rehearse(Game(),configuration,'same')
        x,z,_,_=R.layout(configuration['scenes'])[1]['rect']
        null=record['null_before_save']
        null.update(state='SITE',interferers=['before downed: '+str(['pawn'])],positions={'pawn':[x+1,z+1]})
        self.assertEqual(R.record_reading(record,configuration,'same',purpose='visit',scene_name='quiet')['state'],'FIXTURE_READY')
        self.assertEqual(R.record_reading(record,configuration,'same',purpose='visit',scene_name='burn')['state'],'REFUSED')
        for fault in ('before error: [\'Exception:load error\']','weather: Clear -> Rain','before downed: [\'unknown\']'):
            null['interferers']=[fault]
            self.assertEqual(R.record_reading(record,configuration,'same',purpose='visit',scene_name='quiet')['state'],'REFUSED')
        null.update(interferers=["before downed: ['pawn']"],positions={'pawn':[0,0]})
        self.assertEqual(R.record_reading(record,configuration,'same',purpose='visit',scene_name='quiet')['state'],'REFUSED')

    def test_scene_rehearsal_stages_only_selected_maps(self):
        game=Game();out=R.rehearse(game,spec(),'same',scene_name='quiet')
        self.assertEqual([c[1] for c in game.calls if c[0]=='stage'],['quiet'])
        self.assertEqual([b['name'] for c,bays in game.calls if c=='build' for b in bays],['quiet'])
        self.assertEqual(set(out['staged']),{'quiet'})
        self.assertEqual(out['state'],'PARTIAL')
        multi=spec()
        multi['maps']=[
            dict(name='slot_quiet',size=[100,100],biome='RM_LeaningScrub',tile_env='LS_QUIET_TILE'),
            dict(name='slot_burn',size=[100,100],biome='RM_LeaningScrub',tile_env='LS_BURN_TILE'),
        ]
        multi['scenes'][0]['map']='slot_quiet'
        multi['scenes'][1]['map']='slot_burn'
        narrowed=R.selected_spec(multi,'quiet')
        self.assertEqual([m['name'] for m in narrowed['maps']],['slot_quiet'])
        self.assertEqual([s['name'] for s in narrowed['scenes']],['quiet'])

    def test_scene_fingerprints_follow_imports(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);version=root/'design/concepts/Example/version';version.mkdir(parents=True)
            for name in ('range.json','live_plan.md','locked_bars.json','small_list.json'):(version/name).write_text('{}')
            (root/'one.py').write_text('import helper\n');(root/'helper.py').write_text('value=1\n');(root/'two.py').write_text('value=2\n')
            configuration=spec()
            for scene,module in zip(configuration['scenes'],('one.py','two.py')):scene['module']=module
            # Shared files are real inputs, with stable logical paths under this test repository.
            for path in L.shared_paths(root):
                path.parent.mkdir(parents=True,exist_ok=True);path.write_text('shared=1\n')
            with patch.object(L,'local_mod_dirs',return_value=[]):
                first=L.scene_fingerprints(root,'Example',configuration)
                (root/'helper.py').write_text('value=3\n')
                second=L.scene_fingerprints(root,'Example',configuration)
                self.assertNotEqual(first['quiet'],second['quiet']);self.assertEqual(first['burn'],second['burn'])
                L.shared_paths(root)[0].write_text('shared=2\n')
                third=L.scene_fingerprints(root,'Example',configuration)
                self.assertTrue(all(second[k]!=third[k] for k in second))

    def test_saved_cast_rehearsal_calls_no_generators(self):
        class CastGame(Game):
            def settle_cast(self,staged):self.calls.append(('settle_cast',sorted(staged)));return {'settled':True}
        game=CastGame();first=R.rehearse(game,spec(),'same')
        self.assertTrue(first['cast_fixture']['generated'])
        game.calls=[];second=R.rehearse(game,spec(),'same',first)
        self.assertFalse(any(c[0] in ('stage','build','settle_cast') for c in game.calls))
        self.assertFalse(second['cast_fixture']['generated'])
        self.assertTrue(any(c[0]=='load' for c in game.calls))

    def test_summary_and_scoped_freshness(self):
        configuration=spec();record=R.rehearse(Game(),configuration,'old-global')
        record['scene_fingerprints']={'quiet':'quiet-current','burn':'burn-old'}
        hashes={'quiet':'quiet-current','burn':'burn-current'}
        summary=L.gate_summary(record)
        self.assertEqual(R.record_reading(summary,configuration,'new-global',purpose='visit',scene_name='quiet',scene_fingerprints=hashes)['state'],'FIXTURE_READY')
        self.assertEqual(R.record_reading(summary,configuration,'new-global',purpose='visit',scene_name='burn',scene_fingerprints=hashes)['state'],'FIXTURE_READY')
        self.assertEqual(R.record_reading(summary,configuration,'new-global')['state'],'REFUSED')
        record['null_before_save'].update(state='SITE',interferers=["before downed: ['0:pawn']"])
        self.assertEqual(R.null_affected(record['null_before_save'],configuration,{'maps':{'base':{'mapId':0}}}),{'quiet','burn'})
        # Unknown positions on a shared map and missing null evidence stay conservative.
        self.assertEqual(R.null_affected({'state':'SITE'},configuration,{}),{'quiet','burn'})

    def test_cast_driver_heals_generation_and_preserves_staged_animals(self):
        from types import SimpleNamespace
        calls=[]
        lock_error=[None]
        def call(tool,**args):
            calls.append((tool,args))
            if tool=='jawa/spawn_pawn':
                return {'readBack':{'made':[{'id':'cast_hare' if args.get('kindDef')=='Hare' else 'cast_colonist'}]}}
            if tool=='jawa/pawn_health':return {'success':True}
            if tool=='jawa/list_pawns':
                return {'pawns':[
                    {'id':'cast_hare','intelligence':'Animal','isMechanoid':False},
                    {'id':'cast_colonist','intelligence':'Humanlike','isMechanoid':False},
                    {'id':'cast_naked','intelligence':'Humanlike','isMechanoid':False},
                    {'id':'cast_mech','intelligence':'ToolUser','isMechanoid':True},
                    {'id':'cast_unknown'},
                    {'id':'wild','intelligence':'Animal','isMechanoid':False},
                ]}
            # Real jawa/destroy_bulk (JawaBenchDebugGems1.cs:323) keys each row by thingId, not id.
            if tool=='jawa/destroy_bulk':
                return {'success':True,'dryRun':True,'matchedCount':2,'destroyed':[
                    {'thingId':'cast_hare','def':'Hare','label':'hare'},
                    {'thingId':'wild','def':'Hare','label':'wild hare'},
                ]}
            # Real jawa/lock_apparel (JawaBenchPawnKitTools.cs:577,588) fails on no tracker or empty apparel.
            if tool=='jawa/lock_apparel':
                if lock_error[0] is not None:
                    raise R.RangeFault('jawa/lock_apparel: ' + lock_error[0])
                if args['pawn']=='cast_colonist':
                    return {'success':True,'items':[{'isLockedNow':True}]}
                if args['pawn']=='cast_naked':
                    raise R.RangeFault("jawa/lock_apparel: {'success': False, 'message': 'Naked wears nothing to lock.'}")
                if args['pawn']=='cast_unknown':
                    raise R.RangeFault("jawa/lock_apparel: {'success': False, 'message': 'Unknown has no Pawn_ApparelTracker.'}")
                raise AssertionError('unexpected lock_apparel on ' + args['pawn'])
            if tool=='jawa/pawn_force_incapacitate':return {'success':True}
            raise AssertionError(tool)
        session=SimpleNamespace(_call=call,_aliases={})
        driver=L.LibraryDriver(session,spec());driver.refresh_environment=lambda:None;driver.call=call
        driver._capture_cast=True
        original=driver._renewing_call()
        session._call('jawa/spawn_pawn',kindDef='Hare')
        session._call('jawa/spawn_pawn',kindDef='Colonist')
        session._call=original
        staged={'quiet':{'aliases':{'original_animal':'cast_hare','naked':'cast_naked','mech':'cast_mech','unknown':'cast_unknown'}}}
        result=driver.settle_cast(staged)
        self.assertEqual([a['pawn'] for t,a in calls if t=='jawa/pawn_health'],['cast_hare','cast_colonist'])
        self.assertEqual([a['pawn'] for t,a in calls if t=='jawa/lock_apparel'],['cast_colonist','cast_naked','cast_unknown'])
        self.assertEqual(result['apparel_locked'],['cast_colonist'])
        self.assertEqual([a['pawn'] for t,a in calls if t=='jawa/pawn_force_incapacitate'],['wild'])
        self.assertEqual(result['wildlife_removed'],['wild'])
        lock_error[0]="{'success': False, 'message': 'No game loaded.'}"
        with self.assertRaisesRegex(R.RangeFault,'No game loaded'):
            driver.settle_cast(staged)

    def test_a_fresh_base_ends_its_weather_conditions_on_the_session_clock(self):
        """The empty base map of a range is made inside the range's own scene session, where the companion refuses
        jawa/safe_advance ('a session is open: its driver runs jawa/run_until', JawaBenchSceneTick.MakeStep). Since
        05e294865f stage_map.empty_map ends a standing weather condition and runs 2 ticks to expire it: through
        safe_advance that stopped every fresh DirectSun rehearsal in prepare (ArchSmall 2026-12-16, three times). The
        driver's stage client runs those ticks on the session clock instead."""
        from types import SimpleNamespace
        calls=[];runs=[];session_open=[True]
        def call(tool,**args):
            calls.append((tool,args))
            if tool=='jawa/safe_advance':
                if session_open[0]:
                    raise R.RangeFault("jawa/safe_advance action=start: {'success': False, 'message': 'a session is open: its driver runs jawa/run_until'}")
                return {'success':True,'executed':args['ticks']}
            if tool=='jawa/map_info':return {'success':True,'sizeX':300,'sizeZ':300}
            if tool=='jawa/list_pawns':return {'success':True,'pawns':[]}
            if tool=='jawa/static_call':return {'success':True,'result':0}
            if tool=='jawa/weather_get':
                ended=any(t=='jawa/game_condition' for t,_ in calls)
                return {'success':True,'conditions':[] if ended else [{'def':'Flashstorm','affectsThisMap':True}]}
            return {'success':True,'readBack':{'ok':True,'rows':1}}
        def run(until,limit=None,speed='Normal',record=None,rand=None):
            runs.append(until);return SimpleNamespace(why='hit',tick=10+until,tick_from=10)
        session=SimpleNamespace(_call=call,_aliases={},run=run)
        driver=L.LibraryDriver(session,spec());driver.refresh_environment=lambda:None;driver.call=call
        driver._baseline_errors=lambda:None;driver.daylight=lambda:None;driver._walls=lambda bay:None
        driver.defs=lambda:{}
        driver.build(R.layout(spec()['scenes']))
        self.assertIn(('jawa/game_condition',{'action':'end','condition':'Flashstorm'}),calls)
        self.assertEqual(runs,[2])
        self.assertFalse([a for t,a in calls if t=='jawa/safe_advance'])
        # a run that stops short is the stage's own stop, never a silent short clock
        runs.clear();calls.clear()
        session.run=lambda until,**kw:SimpleNamespace(why='stopped',tick=11,tick_from=10)
        with self.assertRaises(Exception):
            driver.build(R.layout(spec()['scenes']))

    def test_check_gate_reads_every_deciding_scene(self):
        configuration=spec();record=R.rehearse(Game(),configuration,'same')
        record['null_before_save'].update(state='SITE',interferers=["before downed: ['pawn']"],positions={'pawn':[0,0]})
        # Located in burn, a single-scene check is open and a check of both scenes refuses.
        x,z,_,_=R.layout(configuration['scenes'])[1]['rect'];record['null_before_save']['positions']['pawn']=[x+1,z+1]
        self.assertEqual(R.record_reading(record,configuration,'same',selection={'quiet':['a']})['state'],'OK')
        self.assertEqual(R.record_reading(record,configuration,'same',selection={'quiet':['a'],'burn':['c']})['state'],'REFUSED')


def main():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(SceneGateTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    print('scene range gates worst=%d faults; limit=0; cases=%d'%(len(result.failures)+len(result.errors),result.testsRun))
    return 0 if result.wasSuccessful() else 1

if __name__=='__main__':raise SystemExit(main())
