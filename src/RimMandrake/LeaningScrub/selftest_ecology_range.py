"""Protocol challenges use captured-shape fixtures, never synthetic live PASSes."""
import copy
import importlib
import unittest

class Ecology(unittest.TestCase):
    def test_every_range_pin_is_inside_the_native_pen_pin_limit(self):
        """Steve1, 2026-12-13: jawa/pen_pin refuses 'ticks must be 1-600000, got 2000000.' A scene module that pins
        beyond the tool's limit stops the whole range UNRUN."""
        import ast,glob,os
        def eval_int(node):
            if isinstance(node,ast.Constant) and type(node.value) is int:return node.value
            if isinstance(node,ast.UnaryOp) and isinstance(node.op,(ast.UAdd,ast.USub)):
                v=eval_int(node.operand);return None if v is None else (+v if isinstance(node.op,ast.UAdd) else -v)
            if isinstance(node,ast.BinOp) and isinstance(node.op,(ast.Add,ast.Sub,ast.Mult,ast.FloorDiv)):
                a,b=eval_int(node.left),eval_int(node.right)
                if a is None or b is None or (isinstance(node.op,ast.FloorDiv) and b==0):return None
                return a+b if isinstance(node.op,ast.Add) else a-b if isinstance(node.op,ast.Sub) else a*b if isinstance(node.op,ast.Mult) else a//b
            return None
        here=os.path.dirname(os.path.abspath(__file__));seen=set()
        for path in sorted(glob.glob(os.path.join(here,'*_range.py'))):
            if os.path.basename(path).startswith('selftest_'):continue
            for node in ast.walk(ast.parse(open(path).read())):
                if isinstance(node,ast.Call) and any(isinstance(a,ast.Constant) and a.value=='jawa/pen_pin' for a in node.args[:2]):
                    ticks=[k.value for k in node.keywords if k.arg=='ticks']
                    self.assertTrue(ticks,'%s:%d pen_pin missing ticks'%(os.path.basename(path),node.lineno))
                    for t in ticks:
                        seen.add(os.path.basename(path))
                        val=eval_int(t)
                        self.assertIsNotNone(val,'%s:%d pen_pin ticks=%s is not an integer expression'%(os.path.basename(path),node.lineno,ast.unparse(t)))
                        self.assertTrue(1<=val<=600000,'%s:%d pen_pin ticks=%r'%(os.path.basename(path),node.lineno,val))
        self.assertTrue({'colony_walk_range.py','ecology_range.py','home_routes_range.py','stall_forms_range.py'}<=seen,'pen_pin scan missed checked() or direct calls: %r'%sorted(seen))
    def test_every_range_def_name_is_kept_by_the_shipped_cut_list(self):
        """Steve1, 2026-12-13: Cherry Picker's Pawn_ApparelTracker.Wear prefix refused Apparel_PowerArmor (cut on the SHIP
        list) on every pawn with no log line, and the thorn stage stopped UNRUN. The same scan found the cut Cat and
        Gun_BoltActionRifle. A range stages only what the shipped game keeps."""
        import ast,glob,os,re,sys
        here=os.path.dirname(os.path.abspath(__file__));sys.path.insert(0,os.path.join(here,'..','Utils'))
        import cherrypicker;cuts=cherrypicker.load('ship');seen=set();bad=[]
        for path in sorted(glob.glob(os.path.join(here,'*_range.py'))):
            for node in ast.walk(ast.parse(open(path).read())):
                if isinstance(node,ast.Constant) and isinstance(node.value,str) and re.fullmatch(r'[A-Z][A-Za-z0-9_]{2,}',node.value):
                    seen.add(node.value)
                    bad+=['%s:%d %s/%s'%(os.path.basename(path),node.lineno,t,node.value) for t in ('ThingDef','PawnKindDef') if cuts.cut(t,node.value)]
        self.assertTrue({'Apparel_PlateArmor','Muffalo'}<=seen,'scan is blind: known staged defs not seen')
        self.assertEqual(bad,[],'range stages defs the shipped list cuts')
        # "Not cut" is not "in the game" (Steve1, 2026-12-13: Gun_HuntingRifle, a guessed name, was refused as no ThingDef).
        import game_defs;absent=[];gear_seen=0
        for path in sorted(glob.glob(os.path.join(here,'*_range.py'))):
            if os.path.basename(path).startswith('selftest_'):continue
            for node in ast.walk(ast.parse(open(path).read())):
                if not(isinstance(node,ast.Call) and any(isinstance(a,ast.Constant) and a.value=='jawa/pawn_gear' for a in node.args[:2])):continue
                pairs=[(k.arg,k.value) for k in node.keywords if k.arg]
                for k in node.keywords:
                    if k.arg is None and isinstance(k.value,ast.Dict):pairs+=[(a.value,b) for a,b in zip(k.value.keys,k.value.values) if isinstance(a,ast.Constant)]
                for key,value in pairs:
                    if key in('def','stuff') and isinstance(value,ast.Constant):
                        gear_seen+=1
                        answer=game_defs.in_game('ThingDef',value.value)
                        if not answer.yes:absent.append('%s:%d %s=%s %s'%(os.path.basename(path),node.lineno,key,value.value,answer.verdict))
        self.assertGreater(gear_seen,0,'pawn_gear scan is blind: no defs checked')
        self.assertEqual(absent,[],'pawn_gear names defs the game does not have')
    def test_no_range_alias_is_built_from_a_negative_offset(self):
        """Steve1, 2026-12-13: stall_forms_range named its cage walls 'cage_'+str(dx) over dx in (-1,0,1), and the scene
        library refused alias 'ls_hunt_10_10_cage_-1_-1' (aliases are letters, digits and _), stopping the range UNRUN."""
        import ast,glob,os
        here=os.path.dirname(os.path.abspath(__file__));bad=[]
        for path in sorted(glob.glob(os.path.join(here,'*_range.py'))):
            for node in ast.walk(ast.parse(open(path).read())):
                if not isinstance(node,ast.DictComp):continue
                negative=set()
                for gen in node.generators:
                    if isinstance(gen.target,ast.Name) and isinstance(gen.iter,(ast.Tuple,ast.List)):
                        if any(isinstance(e,ast.UnaryOp) and isinstance(e.op,ast.USub) for e in gen.iter.elts):negative.add(gen.target.id)
                for call in ast.walk(node.key):
                    if isinstance(call,ast.Call) and getattr(call.func,'id',None)=='str' and call.args and isinstance(call.args[0],ast.Name) and call.args[0].id in negative:
                        bad.append('%s:%d str(%s)'%(os.path.basename(path),node.lineno,call.args[0].id))
        self.assertEqual(bad,[])
    @classmethod
    def setUpClass(cls):cls.M=importlib.import_module('ecology_range')
    def test_native_station_footprints_fit_one_real_map(self):
        rects=list(self.M.STATIONS.values())
        for i,(x,z,w,h) in enumerate(rects):
            self.assertTrue(0<x<x+w<self.M.SIZE[0] and 0<z<z+h<self.M.SIZE[1])
            for a,b,c,d in rects[i+1:]:self.assertTrue(x+w<=a or a+c<=x or z+h<=b or b+d<=z)
        self.assertLessEqual(max(self.M.SIZE),250)
    def test_loaded_arm_eater_roster_fits_disjoint_cages_inside_the_vissler_station(self):
        """Steve1, 2026-12-13: the 24-mod Scrub list loads 29 arm-eaters (RM_ and RSW_ wildlife); three rows of six held
        18 and the rehearsal stopped UNRUN 'actual arm-eater roster exceeds declared fixture footprint'."""
        w,h=self.M.STATIONS['vissler'][2:];strip=(4,18,36,10);fixed={(22,22),(6,22)}
        cells=self.M._eater_cells(29);self.assertEqual(len(cells),29)
        cages=[{(a,b) for a in range(x-2,x+3) for b in range(z-2,z+3)} for x,z in cells]
        for i,cage in enumerate(cages):
            self.assertTrue(all(0<a<w-1 and 0<b<h-1 for a,b in cage),cells[i])
            self.assertFalse(any(strip[0]<=a<strip[0]+strip[2] and strip[1]<=b<strip[1]+strip[3] for a,b in cage),cells[i])
            self.assertFalse(cage&fixed,cells[i])
            for other in cages[i+1:]:self.assertFalse(cage&other)
        with self.assertRaises(Exception):self.M._eater_cells(len(self.M.EATER_ROWS)*6+1)
    def test_bloom_arms_lie_on_swim_ground_that_fuzz_grows_on(self):
        """Steve1, 2026-12-13: the bloom arms took the first swim terrain, Sand (fertility 0.1), and jawa/set_plants
        refused all 390 RM_Fuzz cells (fertilityMin 0.25). A bloom needs a disturber standing in fuzz."""
        terrains=['Sand','Soil','SoilRich']
        for name in ('bloom_under','bloom_up'):self.assertEqual(self.M._arm_terrain(name,terrains),'Soil')
        self.assertEqual(self.M._arm_terrain('Sand',terrains),'Sand');self.assertEqual(self.M._arm_terrain('invalid',terrains),'Concrete')
        self.assertEqual(self.M._arm_terrain('off',terrains),'Sand')
        with self.assertRaises(Exception):self.M._arm_terrain('bloom_up',['Sand'])
    def test_snapshot_keeps_independent_common_channel(self):
        frame=dict(schema=1,source='native_ecology',tick=10,map=7,size=[250,250],biome='RM_LeaningScrub',install_errors=[],
            base=dict(tick=10,map=7,objects=[dict(id='original',present=True)]),objects=[dict(id='original')],flight_capable=[])
        self.assertEqual(self.M.native_frame(frame,7)['base']['objects'][0]['id'],'original')
        for key,value in [('map',8),('tick',11),('install_errors',['missing hook']),('flight_capable',['flyer'])]:
            bad=copy.deepcopy(frame);bad[key]=value
            with self.assertRaises(self.M.G.Unmeasured):self.M.native_frame(bad,7)
    def test_graze_needs_native_debit_food_and_same_original(self):
        event=dict(kind='ecology_graze',actor='original',plant='lichen',job='RM_GrazeCruststar',forced=False,resource_before=.4,resource_after=.3,amount=.1,food_before=.02)
        after=dict(id='original',food=.3)
        self.assertEqual(self.M.graze_faults(event,after),[])
        for key,value in [('resource_after',.4),('amount',0),('job','Ingest'),('forced',True)]:
            bad=copy.deepcopy(event);bad[key]=value;self.assertTrue(self.M.graze_faults(bad,after))
        with self.assertRaises(self.M.G.Unmeasured):self.M.graze_faults(event,dict(id='replacement',food=.3))
    def test_ambush_requires_native_crossing_and_original_prey(self):
        event=dict(kind='ecology_traffic',native=True,caller='RM_MapComponent_AmbushTraffic.Moved',giver='RM_CompNativeEcology.NotifyTraffic',actor='pred',prey='prey',from_cell=[3,0],to=[2,0],hold=[0,0],
            before_job='Wait_MaintainPosture',after_job='PredatorHunt',target='prey',forced=False,eligible=True,visible=True,reachable=True)
        self.assertEqual(self.M.traffic_faults(event),[])
        for key,value in [('native',False),('caller','manual'),('giver','JobGiver_GetFood'),('target','foreign'),('from_cell',[1,0]),('to',[4,0]),('forced',True),('visible',False)]:
            bad=copy.deepcopy(event);bad[key]=value;self.assertTrue(self.M.traffic_faults(bad))
    def test_arm_wounds_and_items_are_conserved(self):
        before=dict(missing=[],items=[]);after=dict(missing=['wound1'],items=[dict(id='arm1',count=1)])
        self.assertEqual(self.M.arm_delta_faults(before,after),[])
        self.assertTrue(self.M.arm_delta_faults(before,dict(missing=[],items=after['items'])))
        self.assertTrue(self.M.arm_delta_faults(before,dict(missing=['wound1'],items=[dict(id='arm1',count=2)])))
    def test_quill_is_causal_native_damage_not_food_or_contact(self):
        event=dict(tick=12,source='thorn',target='victim',tool=['RM_ThornholdQuillLash'],damage_def='RM_ThornholdQuill',amount=3.,
            injury_before=0.,injury_after=3.,venom_before=.1,venom_after=.4,body_size=1.,armor=[0.],source_job='AttackMelee',source_forced=True)
        row=self.M.quill_reading('combat',event,'thorn','victim',10,6010,[[10,6010]],[])
        self.assertEqual(row['venom_source'],'thorn');self.assertEqual(row['wound_delta'],3.)
        bad=dict(event,source='foreign')
        with self.assertRaises(self.M.G.Unmeasured):self.M.quill_reading('combat',bad,'thorn','victim',10,6010,[[10,6010]],[])
        bad=dict(event)
        del bad['venom_after']
        with self.assertRaises(self.M.G.Unmeasured):self.M.quill_reading('combat',bad,'thorn','victim',10,6010,[[10,6010]],[])
    def test_roll_snapshot_requires_original_corpse_and_actual_carry(self):
        base=dict(schema=1,source='native_ecology',tick=10,map=7,size=[250,250],biome='RM_LeaningScrub',install_errors=[],flight_capable=[],
            base=dict(tick=10,map=7,objects=[dict(id='bug',present=True,food=.1,job='RM_RollCarrion',target='body')]),
            objects=[dict(id='bug',carried='body',larder=dict(cell=[1,2])),dict(id='body',spawned=False,cell=[3,4],bites=1),dict(id='gear',spawned=True)])
        row=self.M.roll_reading(base,dict(bug='bug',corpse='body',gear=['gear']),'carrying')
        self.assertEqual(row['carried'],'body');self.assertEqual(row['gear_ground'],['gear'])
        del base['objects'][0]['carried']
        with self.assertRaises(self.M.G.Unmeasured):self.M.roll_reading(base,dict(bug='bug',corpse='body',gear=['gear']),'carrying')
    def test_case_count_counts_independent_samples(self):
        self.assertEqual(self.M.evidence_cases(dict(records=[dict(tracks=[1,2],frames=[{},{}])],arms=[{}])),5)
        self.assertEqual(self.M.evidence_cases(dict(record=dict(tracks=[1],frames=[{}]))),2)
    def test_family_reader_preserves_unmeasured_and_visual_boundary(self):
        from unittest.mock import patch
        import contextlib
        M=self.M
        class Port:
            def __init__(self,*args):pass
            def save(self,*args):pass
        staged=dict(rect=[0,0,224,224],map=7,parts={name:dict(ids={}) for name in M.STATIONS})
        def capture(*args):return [],dict(records=[dict(frames=[{}],tracks=[])]),True
        def absent(*args):raise M.G.Unmeasured('native opportunity absent')
        names=('_ambush','_ribbon','_pillow','_tangle','_crust','_arms','_arm_food','_surrik','_quill','_den','_roll')
        with contextlib.ExitStack() as stack:
            stack.enter_context(patch.object(M,'Port',Port));stack.enter_context(patch.object(M.COMMON,'edge',return_value={}))
            for name in names:stack.enter_context(patch.object(M,name,side_effect=absent if name=='_ambush' else capture))
            import io
            printed=io.StringIO()
            with contextlib.redirect_stdout(printed):result=M.read(None,staged)
        self.assertIn('ecology shokka worst=None; limit=0; cases=0; why=native opportunity absent',printed.getvalue())
        self.assertEqual(set(result),set(M.BARS))
        self.assertEqual(result['shokka']['value'],'UNMEASURED');self.assertEqual(result['fuzzviper']['value'],'UNMEASURED')
        self.assertEqual(result['rollbug']['value'],'CAPTURED');self.assertNotIn('PASS',{r['value'] for r in result.values()})
    def test_bloom_edge_is_exact_native_answer_not_later_flee_cell(self):
        event=dict(tick=100,actor='original',native=True,prior=dict(before=dict(cell=[3,4],swim=dict(submerged=True)),holes_before=[]),
            after=dict(cell=[3,4],swim=dict(submerged=False,surfaced_ticks=300,surface_until=400)),holes_after=[])
        self.assertEqual(self.M.bloom_edge([event],'original')['cell'],[3,4])
        for events in ([],[event,event],[dict(event,native=False)],[dict(event,actor='replacement')]):
            with self.assertRaises(self.M.G.Unmeasured):self.M.bloom_edge(events,'original')
    def test_saved_reader_has_no_staging_or_mod_proof_calls(self):
        import ast
        tree=ast.parse(self.M.__loader__.get_source(self.M.__name__))
        readers=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name not in ('stage','_shell')]
        self.assertIn('read',{n.name for n in readers})
        self.assertIn('_den',{n.name for n in readers})
        body='\n'.join(ast.unparse(n) for n in readers)
        for forbidden in ('stage(','_shell(','spawn_batch','set_plants','Proof','ShedOne','ForceSurface','StartStand','TryPickDen','TryBite'):
            self.assertNotIn(forbidden,body)
    def test_den_despawn_stops_tracking_vanished_attacker(self):
        from unittest.mock import patch
        import contextlib
        M=self.M
        m=dict(rect=[116,108,52,108],
            ids=dict(actor='Thorn1',attacker='Attacker1',passer='Passer1',den='Vine1',blocked_den='Vine2'),
            aliases=dict(actor='ls_thorn_actor',attacker='ls_thorn_attacker',passer='ls_thorn_passer'))
        class FakePort:
            def __init__(self):
                self.tick=100;self.phases=[];self.vanished=set();self.events=[];self.state=None;self.pos=[134,128];self.hit_sent=False
            @contextlib.contextmanager
            def settings(self,**kw):yield
            def save(self,name):pass
            def reload(self,name):pass
            def call(self,tool,**kw):
                if tool=='jawa/pawn_force_incapacitate' and kw.get('action')=='vanish':
                    self.vanished.add(kw['pawn'])
                    self.state=None;self.pos=[133,128]
                return dict(success=True,accepted=True)
            def advance(self,step,names=None):
                for key,spec in (names or {}).items():
                    if spec is not None and spec[0].startswith('thing:') and spec[0][6:] in self.vanished:
                        raise M.H.Unmeasured('native track unread for vanished actor: '+spec[0])
                    if spec is None and any(key.startswith(m['aliases'][r]+'.') for r,pid in m['ids'].items() if pid in self.vanished and r in m['aliases']):
                        raise M.H.Unmeasured('native alias track unread for vanished actor: '+key)
                start=self.tick;self.tick+=step;self.phases.append(dict(start=start,end=self.tick))
                if self.tick>6100 and not self.hit_sent:
                    self.hit_sent=True;self.state='RM_ThornholdStand';self.pos=[145,128]
                    self.events.append(dict(kind='ecology_damage',tick=self.tick,source='Attacker1',target='Thorn1',external=True,target_cell=[134,128],source_cell=[135,128]))
                return [dict(tick=self.tick,values={})]
            def native(self):
                return dict(schema=1,source='native_ecology',tick=self.tick,map=7,size=[250,250],biome='RM_LeaningScrub',install_errors=[],flight_capable=[],
                    ecology_settings=dict(modEnabled=True,thornholdStandEnabled=True,thornholdDenEnabled=True),
                    base=dict(tick=self.tick,map=7,objects=[dict(id='Thorn1',present=True,wild=True,downed=False)]),
                    objects=[dict(id='Thorn1',cell=list(self.pos),home=[132,128],home_radius=4,mental_state=self.state,mental_target='Attacker1' if self.state else None,
                        hostile_targets=['Attacker1'] if self.state else [],
                        vine_den=dict(cell=[132,128],search_radius=30,stand_radius=6,candidates=[dict(id='Vine1',cell=[132,128],distance_squared=4,reachable=True)])),
                        dict(id='Attacker1',cell=[135,128],absent='Attacker1' in self.vanished)])
        port=FakePort()
        def fake_edge(p,method,arg=''):
            return dict(active=method!='Stop',events=list(port.events))
        with patch.object(M,'_branch',return_value=(port,m)),patch.dict(M.THORNS.ARMS,{'thornhold_den':('despawn',)}),patch.object(M.THORNS,'offences',return_value=[]),patch.object(M.COMMON,'edge',side_effect=fake_edge):
            bad,evidence,look=M._den(None,dict(map=7,parts=dict(thorn=m)),'baseline')
        self.assertEqual(bad,[]);self.assertEqual(len(evidence['arms']),1);self.assertEqual(evidence['arms'][0]['name'],'despawn')
        self.assertIn('Attacker1',port.vanished);self.assertTrue(evidence['arms'][0]['recovered'])
    def test_flight_and_raids_are_absent_from_original_cast(self):
        for kind in self.M.KINDS:
            self.assertNotIn(kind,('RM_Shirrel','RM_Dustflutter','RM_Zellik'))
        self.assertEqual(set(self.M.BARS),{'shokka_ambush','shokka','fuzzviper_ambush','fuzzviper','ribbonwhip_canopy_route','ribbon_route','pillowmoss_wet_spot','pillowmoss','tanglefuzz_den_ecology','tanglefuzz','cruststar_grazing_ecology','cruststar','vissler_finite_arm_regrowth','arm_regrowth','vissler_arm_food','arm_food','surrik_crustswim','surrik','thornhold_quills','thornhold_quill','thornhold_den_stand','thornhold_den','rollbug_carrion','rollbug'})

def main():
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Ecology))
    print('ecology saved range worst=%d broken protocols; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    return 0 if r.wasSuccessful() else 1
if __name__=='__main__':raise SystemExit(main())
