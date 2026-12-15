#!/usr/bin/env python3
"""Explicit saved-map range contracts, with no bridge or game."""
import copy
import os
import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import scene_range as R


def specification():
    return dict(mod='Example',null_ticks=120,maps=[
        dict(name='weather',size=[250,250],biome='RM_LeaningScrub',tile_env='RM_TEST_WEATHER_TILE'),
        dict(name='colony',size=[250,250],biome='RM_LeaningScrub',tile_env='RM_TEST_COLONY_TILE')],scenes=[
        dict(name='weather',map='weather',size=[160,180],disturbs=['weather'],interferers=['fire'],bars=['wind']),
        dict(name='colony',map='colony',size=[96,96],disturbs=['none'],interferers=['fire'],bars=['craft'])])


ENV={'RM_TEST_WEATHER_TILE':'123','RM_TEST_COLONY_TILE':'456'}  # fake measured configuration, never sent to a game


class MapContracts(unittest.TestCase):
    def test_single_owned_firebreak_fits_actual_map(self):
        import range_maps as M
        total=0
        for disturbance in ('fire','smoke','explosion'):
            for width in range(3,251):
                for height in range(3,251):
                    spec=specification();spec['maps']=spec['maps'][:1];scene=spec['scenes'][0]
                    spec['scenes']=[dict(scene,size=[width,height],disturbs=[disturbance])]
                    ordinary=R.layout(spec['scenes'])[0];x,z,w,h=ordinary['rect']
                    old_fit=x+w+ordinary['firebreak']<250 and z+h+ordinary['firebreak']<250
                    fits=width+2*R.FIREBREAK<=250 and height+2*R.FIREBREAK<=250
                    if fits:
                        actual=M.layout(spec)[0];ax,az,aw,ah=actual['rect']
                        self.assertEqual(actual['firebreak'],R.FIREBREAK)
                        self.assertGreaterEqual(ax,R.FIREBREAK);self.assertGreaterEqual(az,R.FIREBREAK)
                        self.assertLessEqual(ax+aw+R.FIREBREAK,250);self.assertLessEqual(az+ah+R.FIREBREAK,250)
                        self.assertEqual(actual['rect'],ordinary['rect'] if old_fit else [R.FIREBREAK,R.FIREBREAK,width,height])
                    else:
                        with self.assertRaises(ValueError):M.layout(spec)
                    total+=1
        single=specification();single['maps']=single['maps'][:1];single['scenes']=[dict(single['scenes'][0],size=[224,224],disturbs=['fire'])]
        self.assertEqual(M.layout(single)[0]['rect'],[8,8,224,224])
        two=copy.deepcopy(single);two['scenes'].append(dict(two['scenes'][0],name='another'))
        with self.assertRaises(ValueError):M.layout(two)
        smaller=copy.deepcopy(single);smaller['maps'][0]['size']=[239,250]
        with self.assertRaises(ValueError):M.layout(smaller)
        smaller['maps'][0]['size']=[240,240];self.assertEqual(M.layout(smaller)[0]['rect'],[8,8,224,224])
        print('isolated firebreak worst=0 wrong placements/refusals; limit=0; cases='+str(total+4))
    def test_explicit_slots_preserve_single_map(self):
        import range_maps as M
        spec=specification()
        bays=M.layout(spec)
        self.assertEqual({b['map'] for b in bays},{'weather','colony'})
        for bay in bays:
            self.assertLess(bay['rect'][0]+bay['rect'][2]+bay['firebreak'],250)
            self.assertLess(bay['rect'][1]+bay['rect'][3]+bay['firebreak'],250)
        legacy=copy.deepcopy(spec);legacy.pop('maps')
        for row in legacy['scenes']:row.pop('map')
        self.assertEqual(M.layout(legacy),R.layout(legacy['scenes']))
        for mutate in ('missing_slot','duplicate_name','unassigned','oversize','oversize_map_x','oversize_map_z','duplicate_tile','missing_tile'):
            bad=copy.deepcopy(spec);env=dict(ENV)
            if mutate=='missing_slot':bad['scenes'][0]['map']='absent'
            elif mutate=='duplicate_name':bad['maps'][1]['name']='weather'
            elif mutate=='unassigned':bad['scenes'][0].pop('map')
            elif mutate=='oversize':bad['scenes'][0]['size']=[249,249]
            elif mutate=='oversize_map_x':bad['maps'][0]['size']=[251,250]
            elif mutate=='oversize_map_z':bad['maps'][0]['size']=[250,251]
            elif mutate=='duplicate_tile':env['RM_TEST_COLONY_TILE']=env['RM_TEST_WEATHER_TILE']
            else:env.pop('RM_TEST_COLONY_TILE')
            with self.subTest(mutation=mutate),self.assertRaises((ValueError,R.RangeFault)):
                M.inputs(bad,env);M.layout(bad)

    def test_non_string_scene_slot_refuses(self):
        import range_maps as M
        spec=specification()
        spec['scenes'][0]['map']=['weather']
        with self.assertRaisesRegex(ValueError,'existing explicit map slot'):
            M.declarations(spec)

    def test_map_inputs_change_fingerprint(self):
        import range_maps as M
        base=M.inputs(specification(),ENV)
        changed=dict(ENV,RM_TEST_WEATHER_TILE='124')
        self.assertNotEqual(R.fingerprint([],base),R.fingerprint([],M.inputs(specification(),changed)))
        for field,value in (('biome','TemperateForest'),('size',[240,250]),('tile_env','RM_DIFFERENT_TILE')):
            bad=specification();bad['maps'][0][field]=value
            env=dict(ENV,RM_DIFFERENT_TILE='123')
            self.assertNotEqual(R.fingerprint([],base),R.fingerprint([],M.inputs(bad,env)))
        extra_spec=dict(specification(),tile_inputs=['RM_TEST_HEADING_TILE'])
        extra_env=dict(ENV,RM_TEST_HEADING_TILE='789')
        self.assertNotEqual(R.fingerprint([],M.configuration(extra_spec,extra_env)),
                            R.fingerprint([],M.configuration(extra_spec,dict(extra_env,RM_TEST_HEADING_TILE='790'))))
        with self.assertRaises(ValueError):M.configuration(extra_spec,ENV)
        import range_live,json
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);version=root/'design/concepts/Example/version';version.mkdir(parents=True)
            spec=specification()
            spec['tile_inputs']=['RM_TEST_HEADING_TILE']
            for row in spec['scenes']:row['module']='adapter.py'
            (root/'adapter.py').write_text('')
            for name in ('locked_bars.json','small_list.json','live_plan.md'):(version/name).write_text('{}')
            (version/'range.json').write_text(json.dumps(spec))
            source=root/'src/RimMandrake';source.mkdir(parents=True)
            (source/'Utils').symlink_to(range_live.HERE,target_is_directory=True)
            (source/'bridgetools').symlink_to(range_live.HERE.parent/'bridgetools',target_is_directory=True)
            with patch.object(range_live,'HERE',source/'Utils'),patch.dict(os.environ,extra_env):
                before=range_live.input_hash(root,'Example',spec)
                with patch.dict(os.environ,RM_TEST_WEATHER_TILE='124'):
                    after=range_live.input_hash(root,'Example',spec)
                with patch.dict(os.environ,RM_TEST_HEADING_TILE='790'):
                    after_heading=range_live.input_hash(root,'Example',spec)
                reassigned=copy.deepcopy(spec);reassigned['scenes'][1]['map']='weather'
                (version/'range.json').write_text(json.dumps(reassigned))
                after_slot=range_live.input_hash(root,'Example',reassigned)
            with patch.object(range_live,'HERE',source/'Utils'),patch.dict(os.environ,ENV):
                os.environ.pop('RM_TEST_HEADING_TILE',None)
                with self.assertRaises(R.RangeFault):range_live.input_hash(root,'Example',spec)
            self.assertNotEqual(before,after,'actual configured tile must change the production fingerprint')
            self.assertNotEqual(before,after_heading,'declared tile_inputs value must change the production fingerprint')
            self.assertNotEqual(before,after_slot,'scene map slot assignment must change the production fingerprint')

    def test_saved_map_identity_precedes_read(self):
        import range_maps as M
        expected=dict(name='weather',mapId=17,tile=123,size=[250,250],biome='RM_LeaningScrub')
        info=dict(success=True,mapId=17,tile=123,sizeX=250,sizeZ=250,mapBiome='RM_LeaningScrub',tileValid=True)
        self.assertEqual(M.identity('weather',info),expected)
        M.verify(expected,info)
        M.verify(dict(expected,owner_scene='weather'),info)
        for key,value in (('mapId',18),('tile',124),('sizeX',251),('mapBiome','TemperateForest'),('tileValid',False)):
            with self.subTest(field=key),self.assertRaises(ValueError):M.verify(expected,dict(info,**{key:value}))

    def test_inactive_maps_keep_needs(self):
        import range_maps as M
        scene=specification()['scenes'][1];scene['reads_needs']=True
        bays={b['name']:b for b in M.layout(specification())}
        x,z,_,_=bays['colony']['rect']
        populations=dict(weather=[dict(id='Human1',x=x+2,z=z+2)],
                         colony=[dict(id='Human2',x=x+2,z=z+2),dict(id='Human3',x=0,z=0)])
        self.assertEqual(M.held_needs(populations,scene,bays),['Human1','Human3'])
        self.assertEqual(M.held_needs(populations,None,bays),['Human1','Human2','Human3'])
        populations['weather'].append(dict(id='Human2',x=1,z=1))
        with self.assertRaises(ValueError):M.held_needs(populations,scene,bays)
        scene['allow_map_edge']=True;claims={}
        records={s['name']:dict(name=s['name'],mapId=i+1,tile=i+100,size=s['size'],biome=s['biome']) for i,s in enumerate(specification()['maps'])}
        edge=[239,125,11,9]
        M.claim_aux(scene,[edge],records,bays,claims)
        M.claim_aux(scene,[[230,0,9,11]],records,bays,claims)
        self.assertEqual(len(claims[scene['name']]),2,'a later auxiliary claim dropped an earlier owned footprint')
        edge_pawn=dict(id='Human4',x=249,z=126)
        populations={'weather':[dict(id='Human1',x=249,z=126)],'colony':[edge_pawn]}
        self.assertEqual(M.held_needs(populations,scene,bays,claims),['Human1'])
        for rect in ([-1,0,2,2],[249,0,2,2],bays['weather']['rect']):
            # A different map's rectangle is not an overlap; use a same-slot
            # second bay to exercise actual ownership collisions.
            other=dict(bays['weather'],map='colony');other_bays=dict(bays,weather=other)
            with self.assertRaises(ValueError):M.claim_aux(scene,[rect],records,other_bays,{})


class SlotSession:
    """Scripted native responses. It models transport identities, never mod decisions."""
    id='map.slot.protocol';contract=None
    def __init__(self):
        from types import SimpleNamespace
        self.current=0;self.hand_map=0;self.hand=None;self._insession=True;self._aliases={};self.tick=0;self.calls=[]
        self.maps={0:dict(success=True,mapId=0,tile=0,sizeX=250,sizeZ=250,mapBiome='TemperateForest',tileValid=True)}
        self.pawns={0:[]};self.things={0:[]};self.weather={0:'Clear'};self.saved=None;self.pin_ids=[]
        self.held=[];self.calm=False;self.controls=[];self.calm_scope=None;self.weather_except=-1;self._saves='/tmp';self.saved_meta=[]
        self.W=SimpleNamespace(stage_made=lambda name,data:self.saved_meta.append((name,data)))
    def _receipt(self,*args):return None
    def _end_hand(self,*args):self.calls.append(('close_hand',self.current));self._insession=False
    def _arm(self,*args):
        from types import SimpleNamespace
        self.calls.append(('open_hand',self.current));self.hand_map=self.current;self._insession=True
        self.hand=SimpleNamespace(call=self._call,aliases=set())
    def _settle(self,*args):pass
    def _fixture_sha(self,*args):return 'native_fake_save_sha',None
    def _load(self,*args):
        self.calls.append(('load',self.current));self.current=0
    def _look(self,tool,**args):return self._call(tool,**args)
    def _call(self,tool,**args):
        import datetime,json
        self.calls.append((tool,copy.deepcopy(args),self.current))
        if tool=='jawa/map_info':return copy.deepcopy(self.maps[self.current])
        if tool=='jawa/site_census':return dict(success=True,maps=[dict(id=k,hostiles=[]) for k in self.maps])  # every map quiet: clear_hidden removes nothing
        if tool=='jawa/world_tile_map_generate':
            map_id=max(self.maps)+1
            self.maps[map_id]=dict(success=True,mapId=map_id,tile=args['tile'],sizeX=args['sizeX'],sizeZ=args['sizeZ'],mapBiome=args['biome'],tileValid=True)
            self.pawns[map_id]=[];self.things[map_id]=[];self.weather[map_id]='Clear'
            return dict(success=True,mapId=map_id,wasAlreadyGenerated=False)
        if tool=='jawa/set_current_map':
            if args['mapId'] not in self.maps:return dict(success=False,error='original map absent')
            self.current=args['mapId'];return dict(success=True,mapId=self.current)
        if tool=='jawa/range_environment':
            action=args['action']
            if action=='arm':
                self.pin_ids=[int(i) for i in args.get('mapIds',str(self.current)).split(',')]
                self.free_temperature=self.current if not args.get('temperature',True) else None
                self.time_on=args.get('time',True)
            if action=='release':self.pin_ids=[]
            return dict(success=True,timePinned=getattr(self,'time_on',True),
                        temperaturePinned=self.current in self.pin_ids and self.current!=getattr(self,'free_temperature',None),
                        mapIds=self.pin_ids,temperaturePinnedMapIds=[i for i in self.pin_ids if i!=getattr(self,'free_temperature',None)],
                        absoluteTick=10,outdoorTemperature=21,timeScope="global",
                        expiresUtc=(datetime.datetime.now(datetime.timezone.utc)+datetime.timedelta(minutes=10)).isoformat())
        if tool=='jawa/calm_profile':
            if args['action']=='arm':
                profile=json.loads(args['spec']);self.held=[x for x in profile['holdNeeds'].split(',') if x];self.calm=True
                self.calm_scope=args.get('mapIds',str(self.current));self.weather_except=args.get('weatherExceptMapId',-1)
                self.controls=[dict(name='needs_hold',status='HELD' if self.held else 'OFF'),dict(name='weather',status='HELD' if profile.get('except')!='weather' else 'EXCEPTED')]
            if args['action']=='leave':self.calm=False
            return dict(success=True,armed=self.calm,controls=copy.deepcopy(self.controls),mapIds=[int(i) for i in (self.calm_scope or '').split(',') if i],weatherExceptMapId=self.weather_except)
        if tool=='jawa/destroy_bulk':return dict(success=True,dryRun=True,matchedCount=0,destroyed=[])
        if tool=='jawa/lock_apparel':return dict(success=True,items=[])
        if tool=='jawa/list_pawns':return dict(success=True,pawns=[] if args.get('faction')=='hostile' else copy.deepcopy(self.pawns[self.current]))
        if tool=='jawa/list_things':return dict(success=True,isCompleteList=True,things=[copy.deepcopy(t) for t in self.things[self.current] if 'group' not in args or t.get('group')==args['group']])
        if tool=='jawa/weather_get':return dict(success=True,currentWeather=self.weather[self.current])
        if tool=='jawa/drain_log':return dict(success=True,messages=[])
        if tool=='jawa/build_batch':
            cells=[list(map(int,part.split(':')[1].split(','))) for part in args['ops'].split(';')]
            return dict(success=True,readBack=dict(ok=True,rows=len(cells),made=[dict(x=x,z=z) for x,z in cells]))
        if tool=='jawa/get_defs':return dict(success=True,defs=[dict(found=True,defName=n.split('/')[1],fields=dict(saveCompressible=False)) for n in args['defs'].split(';')])
        if tool=='jawa/research_bulk':return dict(success=True,armedAtSave=True)
        if tool=='jawa/name_colony':return dict(success=True,factionName='Quiet Range',settlements=[dict(namedByPlayer=True)])
        if tool in ('jawa/set_roof_batch','jawa/map_commit','rimworld/pause_game','rimworld/save_game','jawa/session'):return dict(success=True)
        if tool=='jawa/static_call' and args.get('method')=='get_TickManager':return dict(success=True)  # scene_modcheck._await_entered: the game is entered
        raise AssertionError('unknown map protocol tool '+tool)
    def run(self,**args):
        from types import SimpleNamespace
        assert self.hand_map==self.current,'native clock hand still targets previous map'
        before=self.tick;self.tick+=args['until']
        return SimpleNamespace(why='hit',tick_from=before,tick=self.tick)


class LiveMapProtocol(unittest.TestCase):
    def auxiliary_driver(self, *, declare):
        import range_maps as M
        from types import SimpleNamespace
        session,spec,driver=self.driver();original_module=driver.module
        def module(scene):
            original=original_module(scene)
            def stage(s,bay):
                home=s.current;data=original.stage(s,bay)
                if scene['name']=='weather':
                    out=s._look('jawa/world_tile_map_generate',tile=789,biome='RM_LeaningScrub',sizeX=100,sizeZ=100)
                    s._look('jawa/set_current_map',mapId=out['mapId'])
                    if declare:
                        data['range_maps']=[M.identity('heading',s._look('jawa/map_info'))]
                    s._look('jawa/set_current_map',mapId=home)
                return data
            return SimpleNamespace(stage=stage,read=original.read)
        driver.module=module
        return session,spec,driver,original_module

    def test_undeclared_auxiliary_map_refuses_before_save(self):
        import stage_map
        session,spec,driver,_=self.auxiliary_driver(declare=False)
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
            out=R.rehearse(driver,spec,'same')
        self.assertFalse(any(c[0]=='rimworld/save_game' for c in session.calls),out)
        self.assertNotEqual(out['state'],'COMPLETE',out)   # a Poisoned stop: the class it names (SITE)
        self.assertIn('staged auxiliary maps were not all declared',out.get('why',''))

    def test_auxiliary_originals_are_saved_and_read_cannot_generate(self):
        import stage_map,range_live
        from types import SimpleNamespace
        session,spec,driver,original_module=self.auxiliary_driver(declare=True)
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):out=R.rehearse(driver,spec,'same')
        self.assertEqual(out['state'],'COMPLETE',out)
        self.assertEqual(set(out['saved']['maps']),{'weather','colony','weather__heading'})
        self.assertEqual(out['saved']['maps']['weather__heading']['size'],[100,100])
        self.assertEqual(set(out['null_before_first_scene']['map_ids']),set(out['saved']['maps']))
        with patch.dict(os.environ,ENV):self.assertEqual(R.record_reading(range_live.gate_summary(out),spec,'same')['state'],'OK')
        # A newly opened driver uses the saved records before any first map read.
        fresh=range_live.LibraryDriver(session,spec);fresh.defs=lambda:'native_defs';fresh.daylight=lambda:None;fresh.module=original_module
        with patch.dict(os.environ,ENV):self.assertEqual(R.visit(fresh,spec,'same',out)['state'],'COMPLETE')
        scene=spec['scenes'][0]
        def switched(s,data):
            s._look('jawa/set_current_map',mapId=out['saved']['maps']['weather__heading']['mapId'])
            self.assertIn('weather',s.hand.aliases,'map re-arm dropped the saved scene cast binding')
            s._look('jawa/set_current_map',mapId=out['saved']['maps']['weather']['mapId'])
            return {'wind':dict(value='PASS',evidence='scripted map switch only')}
        fresh.module=lambda row:SimpleNamespace(read=switched)
        fresh.quiet(scene);fresh.read(scene,out['staged']['weather'])
        self.assertEqual(session.hand.call,session._call,'new native hand retained a closed read wrapper')
        session.calls=[]
        def forbidden(s,data):return s._look('jawa/world_tile_map_generate',tile=999,biome='RM_LeaningScrub',sizeX=250,sizeZ=250)
        fresh.module=lambda scene:SimpleNamespace(read=forbidden)
        with patch.dict(os.environ,ENV),self.assertRaises(R.RangeFault):R.visit(fresh,spec,'same',out)
        self.assertFalse(any(c[0]=='jawa/world_tile_map_generate' for c in session.calls))
        session.calls=[]
        def forbidden_drop(s,data):return s._look('jawa/map_drop',mapId=out['saved']['maps']['weather__heading']['mapId'])
        fresh.module=lambda scene:SimpleNamespace(read=forbidden_drop)
        with patch.dict(os.environ,ENV),self.assertRaises(R.RangeFault):R.visit(fresh,spec,'same',out)
        self.assertFalse(any(c[0]=='jawa/map_drop' for c in session.calls))
        session.calls=[]
        def forbidden_unowned(s,data):return s._look('jawa/set_current_map',mapId=0)
        fresh.module=lambda scene:SimpleNamespace(read=forbidden_unowned)
        with patch.dict(os.environ,ENV),self.assertRaises(R.RangeFault):R.visit(fresh,spec,'same',out)
        self.assertFalse(any(c[0]=='jawa/set_current_map' and c[1].get('mapId')==0 for c in session.calls))
        # The native ID can still resolve after substitution. Check that even
        # an inactive original is verified before the game arms its controls.
        fresh.module=original_module
        auxiliary_id=out['saved']['maps']['weather__heading']['mapId']
        original_tile=session.maps[auxiliary_id]['tile']
        session.maps[auxiliary_id]['tile']=original_tile+1
        session.calls=[]
        with patch.dict(os.environ,ENV),self.assertRaisesRegex(R.RangeFault,'identity changed'):
            R.visit(fresh,spec,'same',out)
        load_index=next(i for i,c in enumerate(session.calls) if c[0]=='load')
        self.assertFalse(any(c[0]=='read' or
                             (c[0] in ('jawa/calm_profile','jawa/range_environment') and c[1].get('action')=='arm')
                             for c in session.calls[load_index+1:]),session.calls)
        session.maps[auxiliary_id]['tile']=original_tile

        # Losing an inactive auxiliary original refuses before a scene reads.
        fresh.module=original_module
        session.calls=[];session.maps.pop(out['saved']['maps']['weather__heading']['mapId'])
        with patch.dict(os.environ,ENV),self.assertRaises(R.RangeFault):R.visit(fresh,spec,'same',out)
        self.assertFalse(any(c[0]=='read' for c in session.calls))

    def test_primary_footprint_does_not_release_auxiliary_map_needs(self):
        import range_maps as M
        import stage_map
        session,spec,driver=self.driver()
        scene=spec['scenes'][1]
        scene.update(reads_needs=True,allow_map_edge=True)
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
            driver.build(M.layout(spec))
        driver._claim_aux(scene,[[0,10,3,3]])
        auxiliary=session._call('jawa/world_tile_map_generate',tile=789,biome='RM_LeaningScrub',sizeX=100,sizeZ=100)
        map_id=auxiliary['mapId']
        name='colony__branch'
        driver.slot_maps[name]=dict(M.identity(name,session.maps[map_id]),owner_scene='colony')
        session.pawns[2]=[dict(id='PrimaryEdge',x=0,z=11)]
        session.pawns[map_id]=[dict(id='BranchEdge',x=0,z=11),dict(id='BranchInterior',x=1,z=11)]
        driver.quiet(scene)
        self.assertCountEqual(session.held,['BranchEdge','BranchInterior'])
        driver._select(driver.slot_maps[name])
        driver._active_map=name
        driver._arm_map_controls(scene)
        self.assertCountEqual(session.held,['PrimaryEdge','BranchEdge'])

    def test_auxiliary_churn_counts_only_on_generated_maps(self):
        import stage_map
        session,spec,driver,_=self.auxiliary_driver(declare=True)
        spec['churn']=[dict(group='Plant',maps='auxiliary',why='natural plant spread on a generated map')]
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):out=R.rehearse(driver,spec,'same')
        self.assertEqual(out['state'],'COMPLETE',out)
        aux=next(r['mapId'] for r in driver.slot_maps.values() if r.get('owner_scene'))
        primary=next(r['mapId'] for r in driver.slot_maps.values() if not r.get('owner_scene'))
        before=driver.snapshot()
        session.things[aux].append({'id':'Grass_new','def':'Grass','group':'Plant'})
        reading=R.null_reading(before,driver.snapshot())
        self.assertEqual(reading['state'],'PASS',reading['interferers'])
        self.assertEqual(reading['churn']['new'],['%d:Grass_new'%aux])
        session.things[primary].append({'id':'Grass_staged','def':'Grass','group':'Plant'})
        reading=R.null_reading(before,driver.snapshot())
        self.assertEqual(reading['state'],'SITE')
        self.assertIn('%d:Grass_staged'%primary,' '.join(reading['interferers']))
    def test_inactive_map_interferer_is_not_hidden_by_active_map(self):
        import stage_map
        session,spec,driver=self.driver()
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):driver.build(__import__('range_maps').layout(spec))
        driver.quiet(spec['scenes'][0])
        session.things[2]=[dict(id='Fire_bad',def_='Fire',**{'def':'Fire'})]
        reading=R.null_run(driver,120)
        self.assertEqual(reading['state'],'SITE')
        self.assertIn('Fire_bad',str(reading['interferers']))
    def test_partial_calm_arm_is_not_protection(self):
        import range_live
        session=SlotSession();original=session._call
        def call(tool,**args):
            reply=original(tool,**args)
            if tool=='jawa/calm_profile' and args['action']=='arm':
                reply['controls']=[dict(name='weather',status='COULD NOT ARM'),dict(name='needs_hold',status='OFF')]
            return reply
        session._call=call
        driver=range_live.LibraryDriver(session,{})
        with self.assertRaises(R.RangeFault):driver.quiet()

    def test_calm_readback_missing_inactive_map_refuses(self):
        import range_maps
        import stage_map

        session, spec, driver = self.driver()
        with patch.dict(os.environ, ENV), patch.object(stage_map, 'empty_map', return_value=None):
            driver.build(range_maps.layout(spec))
        for map_id in (1, 2):
            session.pawns[map_id] = [dict(id='Human' + str(map_id), x=20, z=20)]
        original = session._call

        def call(tool, **args):
            reply = original(tool, **args)
            if tool == 'jawa/calm_profile' and args['action'] == 'arm':
                self.assertEqual(set(args['mapIds'].split(',')), {'1', '2'})
                if wrong_field == 'mapIds':
                    reply['mapIds'] = [session.current]
                else:
                    self.assertEqual(args['weatherExceptMapId'], 2)
                    reply['weatherExceptMapId'] = 1
            return reply

        scene = dict(spec['scenes'][1], disturbs=['weather'])
        for wrong_field in ('mapIds', 'weatherExceptMapId'):
            with self.subTest(wrong_field=wrong_field), patch.object(session, '_call', side_effect=call):
                with self.assertRaisesRegex(R.RangeFault, 'actual calm map/weather scope differs'):
                    driver.quiet(scene)

    def driver(self):
        import range_live
        session=SlotSession();spec=specification();driver=range_live.LibraryDriver(session,spec)
        driver.daylight=lambda:None;driver.defs=lambda:'native_defs'
        def module(scene):
            from types import SimpleNamespace
            def stage(s,bay):
                pid='Human'+str(s.current);s._aliases[scene['name']]=pid
                x,z,_,_=bay['rect'];s.pawns[s.current]=[dict(id=pid,x=x+2,z=z+2,downed=False)]
                return dict(original_map=s.current,original=pid)
            def read(s,staged):
                self.assertEqual(s.current,staged['original_map']);self.assertEqual(s.hand_map,s.current)
                s.calls.append(('read',scene['name'],s.current))
                return {bar:dict(value='PASS',evidence='scripted protocol only') for bar in scene['bars']}
            return SimpleNamespace(stage=stage,read=read)
        driver.module=module
        return session,spec,driver
    def test_adapter_reload_keeps_original_scene_and_all_map_controls(self):
        import stage_map,sys
        from types import SimpleNamespace
        mod=Path(__file__).resolve().parents[1]/'LeaningScrub'
        with patch.object(sys,'path',[str(mod)]+sys.path):
            import colony_walk_range,scene_modcheck
        for active_id in (1,2):
            for transport in ('colony','chain'):
                for disturbance in ('weather','temperature','time'):
                    session,spec,driver=self.driver()
                    scene=spec['scenes'][active_id-1];scene.update(reads_needs=True,disturbs=[disturbance])
                    with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
                        out=R.rehearse(driver,spec,'same')
                    def read(s,data):
                        if transport=='colony':colony_walk_range.Port(s,driver.bays[scene['name']]['rect']).reload('branch')
                        else:scene_modcheck.RangeBridge(s,'live').reload('branch')
                        self.assertEqual(s.current,active_id,'internal reload selected a replacement map')
                        self.assertEqual(s.hand_map,active_id,'internal reload kept a hand on another map')
                        self.assertEqual(set(s.pin_ids),{1,2},'internal reload dropped inactive map pins')
                        self.assertEqual(s.calm_scope,'1,2','internal reload dropped inactive calm scope')
                        self.assertIn('Human'+str(3-active_id),s.held,'internal reload released inactive original needs')
                        self.assertNotIn('Human'+str(active_id),s.held,'internal reload held the active needs reading')
                        self.assertEqual(s.time_on,disturbance!='time')
                        self.assertEqual(s.free_temperature,active_id if disturbance=='temperature' else None)
                        self.assertEqual(s.weather_except,active_id if disturbance=='weather' else -1)
                        binding=next(c for c in reversed(s.calls) if c[0]=='jawa/session' and c[1].get('action')=='bind')
                        import json
                        self.assertIn(scene['name'],s.hand.aliases)
                        self.assertEqual((json.loads(binding[1]['bindings']),binding[2]),
                                         ({scene['name']:'Human'+str(active_id)},active_id))
                        return {scene['bars'][0]:dict(value='PASS',evidence='scripted internal reload only')}
                    driver.module=lambda row:SimpleNamespace(read=read)
                    driver.quiet(scene);driver.read(scene,out['staged'][scene['name']])
                    self.assertIsNone(getattr(session,'range_restore_scene',None),'internal reload callback leaked outside read')

    def test_preexisting_or_unread_maps_never_become_owned_range_slots(self):
        import stage_map,range_maps as M
        for value in (True,None):
            session,spec,driver=self.driver();original=session._call
            def call(tool,**args):
                out=original(tool,**args)
                if tool=='jawa/world_tile_map_generate':
                    if value is None:out.pop('wasAlreadyGenerated')
                    else:out['wasAlreadyGenerated']=value
                return out
            session._call=call
            with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map') as empty:
                with self.assertRaisesRegex(R.RangeFault,'fresh|already|existing'):
                    driver.build(M.layout(spec))
                empty.assert_not_called()
            self.assertEqual(driver.slot_maps,{})
            self.assertFalse(any(c[0]=='jawa/set_current_map' for c in session.calls))
        # Auxiliary generation is intercepted before adapter code can select or mutate an existing map.
        for value in (True,None):
            session,spec,driver=self.driver();original=session._call
            def call(tool,**args):
                out=original(tool,**args)
                if tool=='jawa/world_tile_map_generate':
                    if value is None:out.pop('wasAlreadyGenerated')
                    else:out['wasAlreadyGenerated']=value
                return out
            session._call=call
            with driver._map_calls(staging=True):
                with self.assertRaisesRegex(R.RangeFault,'fresh|already|existing'):
                    session._look('jawa/world_tile_map_generate',tile=789,biome='RM_LeaningScrub',sizeX=100,sizeZ=100)
            self.assertFalse(driver._pending_maps)

    def test_generation_save_null_and_reads_use_original_slots(self):
        import stage_map
        session,spec,driver=self.driver()
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
            out=R.rehearse(driver,spec,'fingerprint')
        self.assertEqual(out['state'],'COMPLETE',out)
        self.assertEqual(set(out['saved']['maps']),{'weather','colony'})
        self.assertEqual([out['saved']['maps'][n]['size'] for n in ('weather','colony')],[[250,250],[250,250]])
        first_read=next(i for i,c in enumerate(session.calls) if c[0]=='read')
        generations=[i for i,c in enumerate(session.calls) if c[0]=='jawa/world_tile_map_generate']
        self.assertEqual(len(generations),2);self.assertLess(max(generations),first_read)
        self.assertEqual({c[2] for c in session.calls if c[0]=='read'},{1,2})
        self.assertEqual(out['staged']['weather']['map'],out['saved']['maps']['weather'])
        self.assertEqual(out['null_before_first_scene']['state'],'PASS')
        self.assertEqual(set(out['null_before_first_scene']['before']['maps']),{'weather','colony'})
        session.calls=[]
        with patch.dict(os.environ,ENV):visited=R.visit(driver,spec,'fingerprint',out)
        self.assertEqual(visited['state'],'COMPLETE')
        self.assertFalse(any(c[0]=='jawa/world_tile_map_generate' for c in session.calls))
    def test_renewal_reads_the_pins_of_the_range_maps_not_the_current_map(self):
        """A scene run that settles a map of its own and stands on it (WreckedMachines' wrecks_in_the_world, ArchBig
        2026-12-13) must not read the range's pins as expired: the pin is read on the armed slot maps."""
        import stage_map
        session,spec,driver=self.driver()
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
            driver.build(__import__('range_maps').layout(spec))
            for disturbs in ([],['temperature']):
                driver.quiet(dict(spec['scenes'][1],disturbs=disturbs))
                own=session._look('jawa/world_tile_map_generate',tile=900+len(disturbs),biome='Desert',sizeX=50,sizeZ=50)['mapId']
                session._look('jawa/set_current_map',mapId=own)
                renewals=driver.control_renewals;driver._renew_before=0.0
                driver.refresh_environment()
                self.assertEqual(driver.control_renewals,renewals+1,disturbs)
                session.pin_ids=[];session.time_on=False;driver._renew_before=0.0  # the lease lapsed: both pins gone, a fault
                with self.assertRaisesRegex(R.RangeFault,'pins expired'):driver.refresh_environment()
    def test_renewal_refuses_when_only_the_inactive_map_loses_temperature(self):
        import range_maps
        import stage_map

        session, spec, driver = self.driver()
        with patch.dict(os.environ, ENV), patch.object(stage_map, 'empty_map', return_value=None):
            driver.build(range_maps.layout(spec))
            driver.quiet(spec['scenes'][1])

        # The current map and global clock still look pinned despite the lost weather-slot pin.
        session.free_temperature = driver.slot_maps['weather']['mapId']
        driver._renew_before = 0.0
        session.calls.clear()
        with self.assertRaisesRegex(R.RangeFault, 'pins expired'):
            driver.refresh_environment()
        self.assertFalse(any(call[0] in ('jawa/range_environment', 'jawa/calm_profile')
                             and call[1].get('action') == 'renew' for call in session.calls))

    def test_active_bay_releases_only_its_map_needs(self):
        import stage_map
        session,spec,driver=self.driver()
        spec['scenes'][1]['reads_needs']=True
        with patch.dict(os.environ,ENV),patch.object(stage_map,'empty_map',return_value=None):
            driver.build(__import__('range_maps').layout(spec))
            for map_id in (1,2):session.pawns[map_id]=[dict(id='Human'+str(map_id),x=20,z=20,downed=False)]
            driver.quiet(spec['scenes'][1])
        self.assertIn('Human1',session.held);self.assertNotIn('Human2',session.held)
        self.assertEqual(set(session.pin_ids),{1,2})
        self.assertEqual(session.calm_scope,'1,2')
        for disturbance in ('weather','temperature','time'):
            active=dict(spec['scenes'][1],disturbs=[disturbance])
            driver.quiet(active)
            self.assertIn('Human1',session.held)
            self.assertEqual(session.weather_except,2 if disturbance=='weather' else -1)
            self.assertEqual(session.free_temperature,2 if disturbance=='temperature' else None)
            self.assertEqual(session.time_on,disturbance!='time')
            self.assertEqual(set(session.pin_ids),{1,2})
    def test_native_scope_wiring_is_present(self):
        root=Path(__file__).resolve().parents[3]/'src/RimMandrake/bridgetools/JawaBench.BridgeTools'
        calm=(root/'JawaBenchCalmProfile.cs').read_text()
        pins=(root/'JawaBenchRangeTools.cs').read_text()
        self.assertTrue('JawaBenchRangeMapCore.Resolve' in calm,'native calm needs resolver absent')
        self.assertTrue('SelectMany' in calm,'native all-map population absent')
        self.assertTrue('mapIds' in calm,'native calm map scope absent')
        self.assertTrue('weatherExceptMapId' in calm,'native scoped weather exception absent')
        self.assertTrue('JawaBenchRangeMapCore.Resolve' in pins,'native pin map selector absent')
        self.assertTrue('temperaturePinnedMapIds' in pins,'native pinned-map readback absent')
        self.assertTrue('mapIds' in pins,'native pin scope absent')


def t_explicit_slots_preserve_single_map():
    MapContracts().test_explicit_slots_preserve_single_map()
    MapContracts().test_non_string_scene_slot_refuses()
    import subprocess,sys
    result=subprocess.run([sys.executable,str(Path(__file__).with_name('selftest_scene_range.py'))],timeout=120)
    if result.returncode:raise AssertionError('existing single-map range regressions failed')
def t_map_inputs_change_fingerprint():MapContracts().test_map_inputs_change_fingerprint()
def t_saved_map_identity_precedes_read():
    MapContracts().test_saved_map_identity_precedes_read()
    LiveMapProtocol().test_preexisting_or_unread_maps_never_become_owned_range_slots()
    LiveMapProtocol().test_adapter_reload_keeps_original_scene_and_all_map_controls()
    LiveMapProtocol().test_generation_save_null_and_reads_use_original_slots()
    LiveMapProtocol().test_auxiliary_originals_are_saved_and_read_cannot_generate()
    LiveMapProtocol().test_undeclared_auxiliary_map_refuses_before_save()
    LiveMapProtocol().test_inactive_map_interferer_is_not_hidden_by_active_map()
def t_inactive_maps_keep_needs():
    MapContracts().test_inactive_maps_keep_needs()
    LiveMapProtocol().test_active_bay_releases_only_its_map_needs()
    LiveMapProtocol().test_primary_footprint_does_not_release_auxiliary_map_needs()
    LiveMapProtocol().test_native_scope_wiring_is_present()
    LiveMapProtocol().test_partial_calm_arm_is_not_protection()
    LiveMapProtocol().test_calm_readback_missing_inactive_map_refuses()
    import selftest_static_game_state
    if selftest_static_game_state.main():raise AssertionError('static game-state guard failed')
    import subprocess,sys
    root=Path(__file__).resolve().parents[3]
    result=subprocess.run([sys.executable,str(root/'src/RimMandrake/bridgetools/selftest_range_map_core.py')],timeout=150)
    if result.returncode:raise AssertionError('shipped native map/needs selector failed')

def t_single_owned_firebreak_fits_actual_map():MapContracts().test_single_owned_firebreak_fits_actual_map()


def main():
    failures=0
    for test in (t_explicit_slots_preserve_single_map,t_map_inputs_change_fingerprint,
                 t_saved_map_identity_precedes_read,t_inactive_maps_keep_needs,t_single_owned_firebreak_fits_actual_map):
        try:test();print('PASS '+test.__name__)
        except Exception as error:failures+=1;print('FAIL '+test.__name__+': '+repr(error))
    print('map slots worst=%d failed promises limit=0 cases=5'%failures)
    # the named cases above are the boundary reader's entries; every other case (LiveMapProtocol among them) ran in no
    # selftest run before 2026-12-13, so the runner now runs the whole file as well
    result=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    return bool(failures) or not result.wasSuccessful()


if __name__=='__main__':raise SystemExit(main())
