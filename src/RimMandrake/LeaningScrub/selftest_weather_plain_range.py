"""Offline protocol and corrupt-observation generator; no game evidence is claimed."""
import copy
import json
from pathlib import Path
import random
import unittest
import weather_plain_range as W

HERE=Path(__file__).resolve().parent


def observer_source():
    shipped=HERE/'Source/RM_WeatherObservation.cs'
    return shipped if shipped.is_file() else HERE/'weather_observer/WeatherObservation.cs'


def native(weather='RM_Stall',speed=0):
    return dict(schema=1,map=7,tile=18,tick=100,ticks_abs=200,biome='RM_LeaningScrub',
                lat=10.,lon=40.,substellar=[0.,0.],heading=200.,wind=[-1.,0.],
                weather=weather,weather_age=4200,transition=1.,speed=speed,raw=.5,
                factor=0.,offset=0.,range=[.04,2.],condition_min=0.,source_max=0.,pawns=[])

class Fake:
    id='weather.protocol';_aliases={}
    def __init__(self):self.calls=[];self.tick=100;self.fields={'modEnabled':'True','leanEnabled':'True','galeRaidWeightingEnabled':'True'}
    def _look(self,tool,**args):
        self.calls.append((tool,args))
        if tool=='jawa/mod_settings_field':
            key=args['field']
            if args['action']=='get':return dict(success=True,value=self.fields[key])
            self.fields[key]=args['value'];return dict(success=True,value=self.fields[key])
        if tool=='jawa/static_call':
            from selftest_loaded_map_flights import grounded_packet
            from loaded_map_flights import EDGE
            return dict(success=True,result=json.dumps(grounded_packet() if args.get('type')==EDGE else native()))
        raise AssertionError('unexpected tool '+tool)
    def run(self,**args):
        from types import SimpleNamespace
        self.tick+=args['until'];return SimpleNamespace(why='hit',tick=self.tick,tick_from=self.tick-args['until'])

class WeatherRangeTests(unittest.TestCase):
    def test_snapshot_range_generated_missing_channel_never_passes(self):
        good=native();self.assertEqual(W.snapshot(good),good)
        for key in W.SNAPSHOT_FIELDS:
            bad=copy.deepcopy(good);bad.pop(key)
            with self.subTest(field=key),self.assertRaises(W.Unmeasured):W.snapshot(bad)
    def test_native_refusal_nonfinite_or_wrong_identity_never_defaults(self):
        for bad in ({'error':'no native API'},dict(native(),speed=float('nan')),dict(native(),schema=2),dict(native(),wind=[0,0])):
            with self.assertRaises(W.Unmeasured):W.snapshot(bad)
        with self.assertRaises(W.Unmeasured):W.snapshot(native(),map_id=9)
    def test_native_actual_wind_is_checked_independently(self):
        self.assertEqual(W.wind_offences([native()]),[])
        for speed in (.1,1.,100.):self.assertTrue(W.wind_offences([native(speed=speed)]))
    def test_wind_generator_covers_native_factor_offset_transform(self):
        rng=random.Random(53103);rows=[]
        for _ in range(400):
            raw=rng.uniform(.04,2);factor=rng.uniform(.1,2);offset=rng.uniform(0,.8)
            value=raw*factor
            if offset>0:
                lo,hi=.04*factor,2*factor
                value=offset+(value-lo)/(hi-lo)*(hi-offset)
            rows.append(dict(native('RM_Gale',value),raw=raw,factor=factor,offset=offset))
        self.assertEqual(W.wind_offences(rows),[])
        for row in rows:
            row['speed']+=1
            self.assertTrue(W.wind_offences([row]))
    def test_phase_clock_never_uses_legacy_advance(self):
        f=Fake();p=W.Port(f);p.advance(6000)
        for ticks in (0,6001,-1):
            with self.assertRaises(W.Unmeasured):p.advance(ticks)
        self.assertEqual([tool for tool,args in f.calls],['jawa/static_call'])
        self.assertEqual(f.calls[0][1]['type'],'RimMandrake.LeaningScrub.RM_LoadedMapFlights')
    def test_settings_restored_even_keyboard_interrupt(self):
        f=Fake();p=W.Port(f);before=dict(f.fields)
        with self.assertRaises(KeyboardInterrupt):
            with p.settings(galeRaidWeightingEnabled=False):raise KeyboardInterrupt()
        self.assertEqual(f.fields,before)
    def test_settings_attempts_every_restore_and_preserves_original_interruption(self):
        f=Fake();f.fields.update(leanEnabled='True');p=W.Port(f);original=f._look;restored=[]
        def call(tool,**args):
            if tool=='jawa/mod_settings_field' and args.get('action')=='set' and args.get('value')=='True':
                restored.append(args['field'])
                if args['field']=='modEnabled':return dict(success=False,error='restore refused')
            return original(tool,**args)
        f._look=call
        with self.assertRaises(KeyboardInterrupt):
            with p.settings(modEnabled=False,leanEnabled=False):raise KeyboardInterrupt('original cancellation')
        self.assertEqual(['modEnabled','leanEnabled'],restored)
        self.assertEqual('True',f.fields['leanEnabled'])

    def test_read_has_no_fixture_writers(self):
        import ast
        tree=ast.parse((HERE/'weather_plain_range.py').read_text())
        fns=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('read','_geometry_read','_gale','_exposure','_raid','_scent','_walk')]
        self.assertEqual(7,len(fns))
        for fn in fns:self.assertNotIn('stage(',ast.get_source_segment((HERE/'weather_plain_range.py').read_text(),fn))
        forbidden={'jawa/spawn_batch','jawa/spawn_pawn','jawa/set_plants','jawa/pawn_health','jawa/time_set_ticks'}
        for fn in fns:
            for n in ast.walk(fn):
                if isinstance(n,ast.Constant):self.assertNotIn(n.value,forbidden)
    def test_audio_cannot_pass_without_original_packet(self):
        r=W.audio(None);self.assertEqual(r['value'],'UNMEASURED');self.assertIn('record',r['evidence']['why'])
    def test_contract_emits_individual_bars(self):
        self.assertEqual(set(W.BARS),set('weather_calendar wind_sound lean_heading plant_lean gale_dust gale_exposure gale_raid_weight upwind_scent wind_vaporator wind_plain gale_drawing wind_audio raid_weight scent'.split()))


class StageSession:
    """Scripted bridge protocol, not simulated RimWorld decisions."""
    id='weather.stage.protocol'
    def __init__(self):
        self.map=7;self.next_map=8;self.calls=[];self._aliases={};self.next_id=100;self.positions={};self.flyers={}
        self.map_infos={7:dict(success=True,mapId=7,tile=18,tileValid=True,sizeX=250,sizeZ=250,mapBiome='RM_LeaningScrub')}
    def _look(self,tool,**args):
        self.calls.append((tool,copy.deepcopy(args)))
        if tool=='jawa/map_info':return dict(self.map_infos[self.map])
        if tool=='jawa/world_tile_map_generate':
            self.map=self.next_map;self.next_map+=1
            self.map_infos[self.map]=dict(success=True,mapId=self.map,tile=args['tile'],tileValid=True,sizeX=args['sizeX'],sizeZ=args['sizeZ'],mapBiome=args['biome'])
            self.flyers['Shirrel'+str(self.map)]=self.map
            return dict(success=True,wasAlreadyGenerated=False,mapId=self.map,mapIndex=self.map,tile=args['tile'])
        if tool=='jawa/set_current_map':self.map=args['mapId'];return dict(success=True)
        if tool=='jawa/static_call':
            if args['method']=='ProofLean':return dict(success=True,result='PASS east=0 west=20')
            if args['type']=='RimMandrake.LeaningScrub.RM_LoadedMapFlights':
                # A generated Scrub map brings native flight-capable wildlife (RM_Shirrel, RSW_Strill on Steve1, 2026-12-13).
                maps=[dict(mapId=m,pawns=[dict(id=pid,flying=False,flight_capable=True) for pid,at in self.flyers.items() if at==m]) for m in self.map_infos]
                return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=100,current_map=self.map,maps=maps)))
            r=native();r['map']=self.map;r['tile']=18 if self.map in (7,8,10) else 19
            r['lon']=40 if r['tile']==18 else -40
            r['pawns']=[dict(id=pid,x=self.positions[pid][0],z=self.positions[pid][1],roofed=pid==self._aliases.get('weather_inside'),dead=False,downed=False,mechanoid=pid==self._aliases.get('weather_mech'),hearing=1.,talking=1.,hediffs=[]) for pid in args['args'].split(',') if pid]
            return dict(success=True,result=json.dumps(r))
        if tool=='jawa/get_defs':
            return dict(success=True,defs=[dict(defName=d.split('/')[1],found=True,fields=dict(saveCompressible=False)) for d in args['defs'].split(';')])
        if tool=='jawa/pawn_force_incapacitate' and args.get('action')=='vanish':
            if self.flyers.pop(args['pawn'],None) is None:return dict(success=False,message='no such pawn')
            return dict(success=True)
        if tool=='jawa/map_drop':
            self.flyers={pid:m for pid,m in self.flyers.items() if m!=args.get('mapIndex')};return dict(success=True)
        if tool=='jawa/make_empty_room':
            # Native make_empty_room calls GenDebug.ClearArea: every original
            # destroyable pawn already in this rectangle is actually destroyed.
            x,z,w,h=map(int,args['rect'].split(','))
            self.positions={pid:cell for pid,cell in self.positions.items() if not(x<=cell[0]<x+w and z<=cell[1]<z+h)}
            return dict(success=True)
        if tool=='jawa/pawn_need' and args['pawn']==self._aliases.get('weather_mech') and args['need']!='MechEnergy':
            # The live bridge refuses: "This pawn has no 'Food' need. It has: MechEnergy" (Steve1, 2026-12-13).
            return dict(success=False,message="This pawn has no '%s' need. It has: MechEnergy"%args['need'])
        if tool in {'jawa/set_plants','jawa/set_pollution','jawa/set_terrain_batch','jawa/map_drop','jawa/make_empty_room','jawa/set_roof_batch','jawa/pawn_need','jawa/set_draft','jawa/pen_pin','jawa/map_commit'}:return dict(success=True)
        raise AssertionError('unknown or undocumented stage tool: '+tool)
    def stage(self,**args):
        from types import SimpleNamespace
        self.calls.append(('session.stage',copy.deepcopy(args)));made={}
        for alias,row in args['cast'].items():
            self.next_id+=1;pid='Human'+str(self.next_id)
            self._aliases[alias]=pid;self.positions[pid]=row['at'];made[alias]=SimpleNamespace(id=pid,state='ok')
        return made
    def run(self,**args):raise AssertionError('stage advanced simulation before saved range')


class StageProtocolTests(unittest.TestCase):
    def test_destructive_room_preparation_precedes_original_cast(self):
        session,data=self.staged()
        order=[tool for tool,args in session.calls]
        self.assertLess(order.index('jawa/make_empty_room'),order.index('session.stage'))
        self.assertIn(data['ids']['weather_inside'],session.positions)
    def staged(self):
        from unittest.mock import patch
        session=StageSession()
        with patch.dict('os.environ',LSCRUB_WIND_TILES='18,19'):
            data=W.stage(session,dict(name='weather_plain',rect=[10,10,*W.SIZE]))
        return session,json.loads(json.dumps(data))
    def test_stage_creates_once_and_staged_manifest_survives_json(self):
        session,data=self.staged()
        self.assertEqual(10,len(data['arms']))
        self.assertEqual(7,len(data['ids']))
        self.assertLessEqual(max(W.SIZE),200)
        self.assertEqual(3,len(data['geometry']))
        self.assertEqual(2,len(data['range_maps']))
        self.assertEqual([100,100],data['range_maps'][0]['size'])
        self.assertEqual({row['mapId'] for row in data['range_maps']},{9,10})
        self.assertTrue(data['geometry'][0]['dropped_before_save'])
        self.assertEqual(1,sum(tool=='session.stage' for tool,args in session.calls))
        self.assertEqual([18,19,18],[args['tile'] for tool,args in session.calls if tool=='jawa/world_tile_map_generate'])
        self.assertEqual(7,session.map)
    def test_main_bay_fills_only_needs_a_pawn_has_and_prepares_every_lean_plot(self):
        session,data=self.staged()
        needs=[(a['pawn'],a['need']) for t,a in session.calls if t=='jawa/pawn_need']
        mech=data['ids']['weather_mech'];self.assertEqual([n for pid,n in needs if pid==mech],['MechEnergy'])
        spine=W._lean_defs().index('RM_Grellspine');x=10+90+spine*4
        rect='%d,%d,3,3'%(x,10+130)
        self.assertIn(('jawa/set_pollution',rect),[(t,a.get('rect')) for t,a in session.calls])
        self.assertIn(('jawa/set_terrain_batch','Soil:'+rect),[(t,a.get('ops')) for t,a in session.calls])
    def test_geometry_maps_keep_no_flight_capable_wildlife(self):
        session,data=self.staged()
        self.assertEqual({},{pid:m for pid,m in session.flyers.items() if m in (9,10)})
        vanished=[a['pawn'] for t,a in session.calls if t=='jawa/pawn_force_incapacitate']
        self.assertEqual(sorted(vanished),['Shirrel10','Shirrel8','Shirrel9'])
    def test_scent_cases_reuse_originals_and_preserve_requested_geometry(self):
        session,data=self.staged()
        self.assertEqual(3,len({a['animal_alias'] for a in data['arms']}))
        self.assertEqual({'weather_person',None},{a['person_alias'] for a in data['arms']})
        for arm in data['arms']:
            self.assertIn(arm['animal_alias'],data['ids'])
            if arm['person'] is not None:
                import math
                distance=math.dist(arm['start'],arm['person'])
                self.assertGreater(distance,0)
                if arm['name'].startswith('upwind_'):self.assertLessEqual(distance,arm['range'])
                if arm['name'] in ('beyond','beyond_4'):self.assertGreater(distance,arm['range'])
    def test_geometry_pollutes_a_polluted_only_lean_plant_plot_before_planting(self):
        # RM_Grellspine is PollutedOnly: jawa/set_plants refused all 9 clean-soil cells on Steve1 (2026-12-13).
        self.assertTrue(W._polluted_only('RM_Grellspine'));self.assertFalse(W._polluted_only('RM_Fuzz'))
        calls=[]
        class Port:
            def call(self,tool,**a):
                calls.append((tool,a))
                if tool=='jawa/map_info':return dict(success=True,mapId=1 if len(calls)<3 else 9,tile=5,sizeX=100,sizeZ=100,mapBiome='RM_LeaningScrub',tileValid=True)
                if tool=='jawa/world_tile_map_generate':return dict(success=True,wasAlreadyGenerated=False,mapId=9,mapIndex=1)
                if tool=='jawa/static_call' and a.get('type')=='RimMandrake.LeaningScrub.RM_LoadedMapFlights':
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=1,current_map=9,maps=[dict(mapId=9,pawns=[])])))
                if tool=='jawa/static_call':return dict(success=True,result='{}')
                return dict(success=True)
            def native(self,map_id=None):return dict(tile=5,map=9)
        import os
        from unittest.mock import patch
        with patch.dict(os.environ,{'LSCRUB_WIND_TILES':'5,6'}),patch.object(W,'_lean_defs',return_value=['RM_Fuzz','RM_Grellspine']):
            try:W._geometry_stage(Port())
            except Exception:pass
        # Each plot is painted Soil first: a generated map put RM_Grellbush (fertilityMin 0.7) on Sand (0.1) on Steve1.
        tools=[(t,a.get('ops','')) for t,a in calls if t in ('jawa/set_pollution','jawa/set_plants','jawa/set_terrain_batch')]
        first=tools[:5]
        self.assertEqual([t for t,_ in first],['jawa/set_terrain_batch','jawa/set_plants','jawa/set_terrain_batch','jawa/set_pollution','jawa/set_plants'],tools)
        self.assertEqual(first[0][1],'Soil:20,50,3,3');self.assertTrue(first[4][1].startswith('RM_Grellspine:24,50'),first)
        pol=[a for t,a in calls if t=='jawa/set_pollution'][0];self.assertEqual((pol['rect'],pol['polluted']),('24,50,3,3',True))

    def test_missing_tile_pair_refuses_before_map_or_bay_mutation(self):
        from unittest.mock import patch
        for tiles in ('','18','18,18','not-a-tile,19'):
            session=StageSession()
            with patch.dict('os.environ',LSCRUB_WIND_TILES=tiles),self.assertRaises(W.Unmeasured):
                W.stage(session,dict(name='weather_plain',rect=[10,10,*W.SIZE]))
            self.assertEqual([],session.calls)
    def test_reader_returns_individual_channels_without_staging(self):
        from unittest.mock import patch
        session,data=self.staged();before=len(session.calls)
        # These are routing contracts, not acceptance or product evidence.
        session.fields={k:'True' for k in ('modEnabled','leanEnabled','leanPlantsEnabled','galeDeafenEnabled')}
        original=session._look
        def call(tool,**args):
            if tool=='jawa/mod_settings_field':
                session.calls.append((tool,args))
                if args['action']=='get':return dict(success=True,value=session.fields[args['field']])
                session.fields[args['field']]=args['value'];return dict(success=True)
            if tool=='jawa/weather_set':session.calls.append((tool,args));return dict(success=True)
            return original(tool,**args)
        session._look=call
        captured=W.reading('CAPTURED',dict(actual='captured real channel in a live run'))
        # Calendar exercises its actual def reader, which refuses this fixture's
        # intentionally absent weather defs; other groups isolate dispatch only.
        with patch.object(W,'_geometry_read',return_value=copy.deepcopy(captured)),patch.object(W,'_exposure',return_value=copy.deepcopy(captured)),patch.object(W,'_raid',return_value=copy.deepcopy(captured)),patch.object(W,'_gale',return_value=copy.deepcopy(captured)),patch.object(W,'_scent',return_value=copy.deepcopy(captured)),patch('check_vaporator.characterize',return_value=dict(outcome='CHARACTERIZED',acceptance=False)):
            result=W.read(session,data)
        self.assertEqual(set(W.BARS),set(result))
        self.assertEqual('UNMEASURED',result['weather_calendar']['value'])
        self.assertEqual('UNMEASURED',result['wind_audio']['value'])
        self.assertEqual('CHARACTERIZED',result['wind_vaporator']['value'])
        self.assertEqual('True',session.fields['galeDeafenEnabled'])
        for tool,args in session.calls[before:]:self.assertNotIn(tool,{'session.stage','jawa/set_plants','jawa/spawn_pawn','jawa/spawn_batch','jawa/world_tile_map_generate','jawa/map_drop'})

    def test_a_group_that_raises_loses_only_its_own_bars(self):
        """split_read: a raise in one weather group (gale) leaves the other groups read; a later group names the error."""
        from unittest.mock import patch
        session,data=self.staged()
        session.fields={k:'True' for k in ('modEnabled','leanEnabled','leanPlantsEnabled','galeDeafenEnabled')}
        original=session._look
        def call(tool,**args):
            if tool=='jawa/mod_settings_field':
                if args['action']=='get':return dict(success=True,value=session.fields[args['field']])
                session.fields[args['field']]=args['value'];return dict(success=True)
            if tool=='jawa/weather_set':return dict(success=True)
            return original(tool,**args)
        session._look=call
        captured=W.reading('CAPTURED',dict(actual='captured real channel in a live run'))
        with patch.object(W,'_geometry_read',return_value=copy.deepcopy(captured)),patch.object(W,'_exposure',return_value=copy.deepcopy(captured)),patch.object(W,'_raid',return_value=copy.deepcopy(captured)),patch.object(W,'_gale',return_value=copy.deepcopy(captured)) as gale,patch.object(W,'_scent',return_value=copy.deepcopy(captured)),patch('check_vaporator.characterize',return_value=dict(outcome='CHARACTERIZED',acceptance=False)):
            healthy=copy.deepcopy(W.read(session,data))
            gale.side_effect=RuntimeError('planted bridge error')
            result=W.read(session,data)
        self.assertEqual(set(W.BARS),set(result))
        affected={'gale_dust','gale_drawing'}
        self.assertEqual({bar for bar,r in result.items()
                          if r['evidence'].get('read_error',{}).get('step')=='weather.gale'},affected)
        for bar in set(W.BARS)-affected:
            self.assertEqual(result[bar]['value'],healthy[bar]['value'],bar)
        for bar in affected:
            self.assertEqual('UNMEASURED',result[bar]['value']);self.assertEqual('weather.gale',result[bar]['evidence']['read_error']['step'])
        self.assertEqual('CAPTURED',result['gale_exposure']['value']);self.assertNotIn('read_after_error',result['gale_exposure']['evidence'])
        self.assertEqual('CAPTURED',result['upwind_scent']['value']);self.assertEqual(['weather.gale'],result['upwind_scent']['evidence']['read_after_error'])
        self.assertEqual('CHARACTERIZED',result['wind_vaporator']['value'])


class ExposureFrames:
    """Canned observation channels around real collector calls; no gameplay model."""
    def __init__(self,changed=None):
        from contextlib import nullcontext
        self.settings=lambda **kw:nullcontext();self.weather=lambda name:None;self.advance=lambda ticks:None
        self.frames=[]
        for phase in ('baseline','on','after','off'):
            rows=[]
            for i in range(3):
                rows.append(dict(id='Human'+str(i),roofed=i==1,mechanoid=i==2,hearing=.5 if phase=='on' and i==0 else 1.,talking=.65 if phase=='on' and i==0 else 1.,hediffs=['RM_GaleDeafened'] if phase=='on' and i==0 else []))
            if phase=='on' and changed:changed(rows)
            self.frames.append(dict(pawns=rows))
        self.health=[]
    def native(self,ids,map_id):return self.frames.pop(0)
    def call(self,tool,**args):
        if tool=='jawa/pawn_get':self.health.append((len(self.frames),args.get('pawn')));return dict(success=True,pawns=[])
        assert tool=='jawa/get_defs'
        return dict(success=True,defs=[dict(defName='RM_GaleDeafened',found=True,fields={'stages':[{'capMods':[dict(capacity='Hearing',offset=-.5),dict(capacity='Talking',offset=-.35)]}]})])


class ActualCollectors(unittest.TestCase):
    def test_exposure_collector_feeds_unchanged_decider_and_rejects_controls(self):
        import validation as V
        staged=dict(map=7,ids=dict(weather_outside='Human0',weather_inside='Human1',weather_mech='Human2'))
        frames=ExposureFrames();self.assertEqual('PASS',W._exposure(frames,staged,V)['value'])
        # each pawn's health is read once at the Gale reading (two frames left: after, off), so the look's packet holds
        # the hediff no map frame shows (2026-12-15)
        self.assertEqual(frames.health,[(2,'Human0'),(2,'Human1'),(2,'Human2')])
        for corruption in (lambda rows:rows[1]['hediffs'].append('RM_GaleDeafened'),lambda rows:rows[2]['hediffs'].append('RM_GaleDeafened'),lambda rows:rows[0].update(hearing=1),lambda rows:rows[0].update(hediffs=[])):
            self.assertEqual('FAIL',W._exposure(ExposureFrames(corruption),staged,V)['value'])
    def test_exposure_missing_original_pawn_withholds_verdict(self):
        import validation as V
        staged=dict(map=7,ids=dict(weather_outside='Human0',weather_inside='Human1',weather_mech='Human2'))
        with self.assertRaises(W.Unmeasured):W._exposure(ExposureFrames(lambda rows:rows.pop()),staged,V)
    def test_walk_requires_actual_arrival_not_a_command_success(self):
        from types import SimpleNamespace
        from selftest_loaded_map_flights import grounded_packet
        from loaded_map_flights import EDGE
        class Port:
            def __init__(self,end,why='hit',flyer=False):
                self.frames=[[1,2],end];self.calls=[];self.phases=[];self.clocks=0;self.flyer=flyer
                def run(**kw):self.clocks+=1;return SimpleNamespace(why=why,tick=12,tick_from=10)
                self.s=SimpleNamespace(run=run)
            def native(self,ids):
                x,z=self.frames.pop(0);return dict(pawns=[dict(id=ids[0],x=x,z=z)])
            def call(self,tool,**args):
                self.calls.append((tool,args))
                if tool=='jawa/static_call' and args.get('type')==EDGE:
                    packet=grounded_packet()
                    if self.flyer:packet['maps'][0]['pawns']=[dict(id='flyer',flying=False,flight_capable=True)]
                    return dict(success=True,result=json.dumps(packet))
                return dict(success=True)
        p=Port([3,4]);W._walk(p,'original',[3,4])
        self.assertEqual('jawa/ordered_job',p.calls[0][0]);self.assertEqual('Goto',p.calls[0][1]['jobDef'])
        self.assertTrue(any(tool=='jawa/static_call' and args.get('type')==EDGE for tool,args in p.calls))
        self.assertEqual('jawa/pen_pin',p.calls[-1][0]);self.assertFalse(p.calls[-1][1]['restore'])
        self.assertEqual(2,p.phases[0]['ticks'])
        for end,why in (([1,2],'hit'),([3,4],'limit')):
            with self.assertRaises(W.Unmeasured):W._walk(Port(end,why),'original',[3,4])
        blocked=Port([3,4],flyer=True)
        with self.assertRaises(W.Unmeasured):W._walk(blocked,'original',[3,4])
        self.assertEqual(0,blocked.clocks)


    def test_exact_shipped_print_ledger_and_adversarial_generator(self):
        import os,subprocess,tempfile
        source=observer_source().read_text()
        need=source.split('// PURE_PRINT_LEDGER_BEGIN:',1)[1].split('\n',1)[1].split('// PURE_PRINT_LEDGER_END',1)[0]
        program=r"""
using System;
using System.Linq;
using RimMandrake.LeaningScrub;
class Check {
 static int cases;
 static void Need(bool ok,string why){cases++;if(!ok)throw new Exception(why);}
 static RM_PlantPrintVariant V(int i)=>new RM_PlantPrintVariant{Def="plant",Index=i,Path="actual/"+i,Texture="tex"+i};
 static RM_PlantPrintSubject A()=>new RM_PlantPrintSubject{Id="original",Def="plant",X=4,Z=7};
 static RM_PlantPrintRow R(int i)=>new RM_PlantPrintRow{Plant="original",Def="plant",Map=2,Tick=10,X=4,Z=7,Variant=i,Path="actual/"+i,Texture="tex"+i,DrawTexture="real-atlas",DrawAngle=0,OriginalDrawAngle=0,CenterX=4.5,CenterZ=7.5};
 static RM_PlantPrintLedger Begin(int count=2,int bound=4){var l=new RM_PlantPrintLedger();Need(l.Begin(bound,2,10,Enumerable.Range(0,count).Select(V),new[]{A()}),"healthy begin");return l;}
 static int Main(){
  Need(!new RM_PlantPrintLedger().Complete,"never-started capture claimed coverage");
  var zero=new RM_PlantPrintLedger();Need(!zero.Begin(0,2,10,new[]{V(0)},new[]{A()}),"zero bound");
  var full=Begin();Need(full.Append(R(0)),"first real row");Need(full.Append(R(1)),"second real row");Need(!full.Complete,"active capture complete");full.Stop();Need(full.Complete,"healthy complete");Need(full.Records[1].Sequence==2,"native sequence");
  var misses=Begin();misses.Append(R(0));misses.Stop();Need(!misses.Complete&&misses.MissingVariants().Length==1,"missing selected variant passed");
  var overflow=Begin(1,1);Need(overflow.Append(R(0)),"closed capacity endpoint");Need(!overflow.Append(R(0)),"overflow accepted");overflow.Stop();Need(overflow.Overflow&&overflow.Dropped==1&&overflow.Records.Count==1&&!overflow.Complete,"overflow was silently clipped/pass");
  Action<RM_PlantPrintRow>[] faults={r=>r.Map++,r=>r.Tick--,r=>r.Plant="replacement",r=>r.Def="wrong",r=>r.X++,r=>r.Z++,r=>r.Variant++,r=>r.Path="unknown",r=>r.Texture="unknown",r=>r.DrawTexture=null,r=>r.DrawAngle=double.NaN,r=>r.OriginalDrawAngle=double.PositiveInfinity,r=>r.CenterZ=double.NaN};
  foreach(var fault in faults){var l=Begin(1);var row=R(0);fault(row);Need(!l.Append(row)&&l.Failure!=null,"corrupt native row banked");l.Stop();Need(!l.Complete,"corrupt native row passed");}
  var clone=Begin(1);var mutable=R(0);Need(clone.Append(mutable),"clone fixture");mutable.Path="tampered";clone.Stop();Need(clone.Complete&&clone.Records[0].Path=="actual/0","caller rewrote retained record");
  var backward=Begin(1);var later=R(0);later.Tick=11;backward.Append(later);Need(!backward.Append(R(0)),"backward native time");

  // Actual call order: manifest enumeration inside Face must never bank draw coverage.
  var scoped=Begin();var scope=new RM_PlantPrintScope(scoped);var input=R(0);input.Variant=-1;input.Path=null;input.Texture=null;
  scope.BeginFace(input);Need(!scope.Select(0,"actual/0","tex0")&&!scope.Select(1,"actual/1","tex1"),"BuildWest manifest iteration counted as native draw");scope.EndFace(false);
  Need(scope.Select(0,"actual/0","tex0"),"actual post-Face native selection");scope.OriginalDraw(0,false);scope.FinalDraw(0,false,4.5,0,7.5,"real-atlas");scope.Commit(true);scope.Close(false);scoped.Stop();
  Need(scoped.Records.Count==1&&scoped.MissingVariants().Length==1&&!scoped.Complete,"aggregate/manifest replaced missing actual variant");
  for(int missing=0;missing<6;missing++){
   var l=Begin(1);var c=new RM_PlantPrintScope(l);var r=R(0);r.Variant=-1;r.Path=null;r.Texture=null;c.BeginFace(r);
   if(missing!=0)c.EndFace(true);if(missing!=1)c.Select(0,"actual/0","tex0");if(missing!=2)c.OriginalDraw(0,true);if(missing!=3)c.FinalDraw(0,true,4.5,0,7.5,"real-atlas");
   if(missing!=4)c.Commit(missing!=5);c.Close(false);l.Stop();Need(!l.Complete,"lost native tap accepted: "+missing);
  }
  var nativeThrow=Begin(1);var brokenScope=new RM_PlantPrintScope(nativeThrow);brokenScope.Close(true);nativeThrow.Stop();Need(!nativeThrow.Complete,"native print exception banked");
  var correlation=Begin(1);var goodScope=new RM_PlantPrintScope(correlation);var capture=R(0);capture.Variant=-1;capture.Path=null;capture.Texture=null;capture.RolledFlip=true;
  goodScope.BeginFace(capture);goodScope.EndFace(false);goodScope.Select(0,"actual/0","tex0");goodScope.OriginalDraw(17,true);goodScope.FinalDraw(29,false,4.5,.01,7.5,"real-atlas");goodScope.Commit(true);goodScope.Close(false);correlation.Stop();
  Need(correlation.Complete&&correlation.Records[0].RolledFlip&&!correlation.Records[0].ReturnedFlip&&correlation.Records[0].OriginalDrawFlip&&!correlation.Records[0].DrawFlip&&correlation.Records[0].OriginalDrawAngle==17&&correlation.Records[0].DrawAngle==29,"observer recomputed/lost original or returned draw input");

  var regime=Begin(1);var changed=R(0);changed.PlantsEnabled=true;Need(!regime.Append(changed),"a different actual setting regime banked variant coverage");regime.Stop();Need(!regime.Complete,"mixed on/off capture passed");
  var random=new Random(53103);
  for(int n=0;n<1000;n++){int count=random.Next(1,27);var l=Begin(count,count);foreach(int i in Enumerable.Range(0,count).OrderBy(i=>random.Next()))Need(l.Append(R(i)),"permuted native manifest");l.Stop();Need(l.Complete,"complete generated manifest refused");}
  Console.WriteLine("print ledger worst=0 missed invalid/rejected valid; limit=0; cases="+cases+"; generated_manifests=1000");return 0;
 }
}
"""
        with tempfile.TemporaryDirectory(prefix='weather-print-ledger-') as tmp:
            p=Path(tmp)
            (p/'Ledger.cs').write_text('using System;using System.Linq;using System.Collections.Generic;namespace RimMandrake.LeaningScrub{'+need+'}')
            (p/'Program.cs').write_text(program)
            (p/'check.csproj').write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net10.0</TargetFramework></PropertyGroup></Project>')
            result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--project',str(p/'check.csproj'),'--verbosity','quiet'],text=True,capture_output=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_CLI_TELEMETRY_OPTOUT='1'))
            self.assertEqual(0,result.returncode,result.stdout+result.stderr)
            print(result.stdout.strip())


    def test_native_prototype_compiles_and_exports_match_real_bridge_arity(self):
        import os,subprocess,tempfile
        import game_paths as G
        import game_version as GV
        from compiled_static_api import check_static_api
        reference=GV.reference();install=Path(G.GAME_DATA).parent
        self.assertEqual(reference,GV.installed(str(install))[1],'native compile must use the build reference version')
        managed=install/'RimWorldWin64_Data/Managed'
        refs=[managed/n for n in ('mscorlib.dll','System.dll','System.Core.dll','netstandard.dll','Assembly-CSharp.dll','UnityEngine.dll','UnityEngine.CoreModule.dll')]
        harmony=Path(G.WORKSHOP)/'2009463077'/reference/'Assemblies/0Harmony.dll'
        if not harmony.is_file():harmony=Path(G.WORKSHOP)/'2009463077/Current/Assemblies/0Harmony.dll'
        refs += [harmony,HERE/'Assemblies/RimMandrake.LeaningScrub.dll']
        for ref in refs:self.assertTrue(ref.is_file(),str(ref))
        csc=sorted((Path.home()/'.dotnet/sdk').glob('*/Roslyn/bincore/csc.dll'))[-1]
        with tempfile.TemporaryDirectory(prefix='weather-native-compile-') as tmp:
            dll=Path(tmp)/'WeatherObservation.dll'
            result=subprocess.run([str(Path.home()/'.dotnet/dotnet'),str(csc),'/nologo','/target:library','/nostdlib+',f'/out:{dll}']+['/reference:'+str(p) for p in refs]+[str(observer_source())],text=True,capture_output=True,env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'))
            self.assertEqual(0,result.returncode,result.stdout+result.stderr)
            check_static_api(dll,'RimMandrake.LeaningScrub.RM_WeatherObservation',{'Snapshot':1,'Weight':1,'BeginPrints':1,'ReadPrints':0,'StopPrints':0})
            check_static_api(dll,'RimMandrake.LeaningScrub.RM_WeatherObservation',{'Snapshot':0})

    def test_print_tap_exports_and_exact_coverage_guard_exist(self):
        source=observer_source().read_text()
        for declaration in ('public static string BeginPrints(string request)','public static string ReadPrints()','public static string StopPrints()','public sealed class RM_PlantPrintLedger','public static string Snapshot()'):
            self.assertIn(declaration,source)

    def test_read_only_native_seam_has_no_mutation_entry(self):
        source=observer_source().read_text()
        self.assertIn('public static string Snapshot(string ids)',source)
        self.assertIn('public static string Weight(string defName)',source)
        for mutation in ('TryExecute(','.CanFireNow(','.AddHediff(','.RemoveHediff(','.WindManagerTick(','.MapComponentTick(','.TransitionTo(','.DoBreakdown(','.Refuel(','.StartJob('):self.assertNotIn(mutation,source)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromModule(__import__(__name__))
    result=unittest.TextTestRunner().run(suite)
    print('weather range protocol worst=%d failed cases; limit=0; cases=%d; wind_generator=400'%(len(result.failures)+len(result.errors),result.testsRun))
    raise SystemExit(not result.wasSuccessful())
