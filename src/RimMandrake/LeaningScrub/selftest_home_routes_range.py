"""Offline protocol challenge, never an AI or pathfinding simulation."""
import copy
import importlib
import json
from pathlib import Path
import unittest
from unittest.mock import patch


class Protocol(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.P=importlib.import_module('home_routes_protocol')

    def test_complete_native_stream_expands_unchanged_interior(self):
        for count in (3,4,19,96):
            for shift in (0,200):
                rows=native_fixture(count,shift)
                frames=self.P.expand_native(rows,{'pawn.Position.x','pawn.Position.z'},shift,shift+count)
                self.assertEqual([r['tick'] for r in frames],list(range(shift+1,shift+count+1)))
                self.assertTrue(all(r['values']['pawn.Position.z']==7 for r in frames))

    def test_corrupt_native_stream_never_fills_a_gap(self):
        base=native_fixture(8,20)
        changes=[lambda r:r.pop(1),lambda r:r[-1].update(dropped=1),lambda r:r[-1].update(drained=False),
                 lambda r:r[-1].update(rows=0),lambda r:r[1].update(st='error'),
                 lambda r:r[1].update(name='foreign.Position.x'),lambda r:r.insert(2,dict(rec='link',n=2)),
                 lambda r:r[-2].update(tick=27),lambda r:r[-1].update(paused=False),lambda r:r[-1].update(tickAfter=29)]
        for change in changes:
            rows=copy.deepcopy(base);change(rows)
            with self.subTest(change=change),self.assertRaises(self.P.Unmeasured):
                self.P.expand_native(rows,{'pawn.Position.x','pawn.Position.z'},20,28)

    def test_routing_checks_use_independent_native_cells(self):
        for origin in ('ordered','automatic'):
            for translated in (0,27):
                raw,native,meta,before,after=route_fixture(origin,translated)
                self.assertEqual(self.P.reconcile(raw,native,meta,before,after)['outcome'],'PASS')
                # Corrupt only one producer; expected cells must remain native.
                raw['frames'][2]['cell'][0]+=1
                try:self.assertNotEqual(self.P.reconcile(raw,native,meta,before,after)['outcome'],'PASS')
                except self.P.Unmeasured:pass

    def test_scope_sparse_and_lifecycle_adversaries(self):
        changes=[lambda r,n,m,b,a:r['frames'][2]['token'].update(pawn='999'),
                 lambda r,n,m,b,a:r['frames'][2]['token'].update(map='999'),
                 lambda r,n,m,b,a:r['frames'].pop(2),
                 lambda r,n,m,b,a:n.pop(2),
                 lambda r,n,m,b,a:r['events'].pop(),
                 lambda r,n,m,b,a:a.update(job='999'),
                 lambda r,n,m,b,a:m['cells'][2].update(hazard=False),
                 lambda r,n,m,b,a:r.update(overflow=True)]
        for change in changes:
            args=route_fixture('ordered',0);change(*args)
            with self.subTest(change=change):
                try:self.assertNotEqual(self.P.reconcile(*args)['outcome'],'PASS')
                except self.P.Unmeasured:pass

    def test_controls_need_actual_work_and_free_movement(self):
        good=control_fixture()
        self.assertEqual(self.P.control_faults(good),[])
        for key,value in [('detour_delivered',0),('blocked_source_left',0),('reopened_delivered',0),
                          ('travel_out',False),('travel_return',False),('haul_delivered',0),
                          ('cancel_observed',False),('reload_equal',False),('body_free_move',False),
                          ('body_above',False),('replanned',False)]:
            row=copy.deepcopy(good);row[key]=value
            self.assertTrue(self.P.control_faults(row),key)
        for key in ('unauthorized','after_complete','after_cancel','after_reload','blocked_body','foreign_token','forced_token'):
            row=copy.deepcopy(good);row[key]=['observed flaw']
            self.assertTrue(self.P.control_faults(row),key)

    def test_paused_cancel_keeps_boundary_evidence_separate(self):
        raw,native,meta,before,after=route_fixture('ordered',0)
        for f in raw['frames']:f['armed_contact']=False
        for f in meta['cells']:f['hazard']=False
        raw['events'][-1].update(tick=14,kind='cancel')
        next(r for r in native if r.get('rec')=='job_end').update(tick=14,cond='InterruptForced')
        window=self.P.cancel_chain_window(raw,native,meta,14)
        self.assertEqual(raw['frames'][-1]['tick'],14)
        self.assertEqual(window[0]['frames'][-1]['tick'],13)
        self.assertEqual(self.P.reconcile(*window,before,after)['outcome'],'PASS')
        with self.assertRaises(self.P.Unmeasured):self.P.cancel_chain_window(raw,native,meta,99)

    def test_stage_read_boundary(self):
        source=Path(__file__).with_name('home_routes_range.py').read_text()
        import ast
        tree=ast.parse(source)
        read=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        text=ast.get_source_segment(source,read)
        self.assertNotIn('.stage(',text)
        for forbidden in ('spawn_batch','set_plants','set_pawn_skill','pawn_need','damage','comp_set'):
            self.assertNotIn(forbidden,text)
        self.assertIn('stage(',source)
        self.assertIn('home_routes_protocol',source)
        proto=Path(__file__).with_name('home_routes_protocol.py').read_text()
        for forbidden in ('.stage(','spawn_batch','set_plants','set_pawn_skill','pawn_need','jawa/damage','comp_set'):
            self.assertNotIn(forbidden,proto)

    def test_branch_post_scope_play_handles_completion_at_limit(self):
        from unittest.mock import patch
        P=self.P
        manifest=dict(actors={'worker':'Colonist100'},alias={'worker':'w'},hazards=[],rect=[0,0,64,56],
            source='Steel1',source_cell=[20,14],home=[8,14],gate=[28,40],stockpile=[4,12,3,3],
            destination=[20,14],threshold=1.5,baseline='base')
        class BranchPort:
            def __init__(self):
                self.tick=0;self.play_ticks=[];self.cap_frames=[]
            def reload(self,name):self.tick=0
            def save(self,name):pass
            def _state(self,t):
                if t==0:return 8,14,'Wait (Job_0)'
                if t<=8:return 20,14,'Goto (Job_1)'
                return 8,14,'Wait (Job_2)'
            def _vals(self,t):
                x,z,job=self._state(t)
                return {'Position.x':x,'Position.z':z,'thingIDNumber':100,'pather.nextCell.x':x,'pather.nextCell.z':z,
                        'pather.curPathJobIsStale':False,'pather.lastPathedTargetPosition.x':x,'pather.lastPathedTargetPosition.z':z,
                        'health.summaryHealth.SummaryHealthPercent':1.0,'CurJob':job}
            def call(self,tool,**kw):
                v=self._vals(self.tick)
                if tool=='jawa/set_forbidden':return dict(success=True,changed=1,failedVerify=0)
                if tool=='jawa/list_pawns':return dict(success=True,pawns=[dict(id='Colonist100',health={})])
                if tool=='jawa/list_things':return dict(success=True,isCompleteList=True,things=[])
                if tool=='jawa/thing_read':
                    if kw['members']=='BodySize':return dict(success=True,truncated=False,rows=[dict(id='Colonist100',values=dict(BodySize='1.0'))])
                    return dict(success=True,truncated=False,rows=[dict(id='Colonist100',values=dict(CurJob=v['CurJob']))])
                if tool=='jawa/read_paths':
                    if 'reads' in kw:
                        reads=json.loads(kw['reads'])
                        return dict(success=True,tick=self.tick,paused=True,values=[dict(of=r['of'],path=r['path'],state='ok',v=v[r['path']]) for r in reads])
                    return dict(success=True,tick=self.tick,paused=True,values=[dict(state='ok',v=self.tick)])
                if tool=='jawa/ordered_job':return dict(success=True,accepted=True)
                if tool=='jawa/pen_release':return dict(success=True)
                raise AssertionError(tool)
            def play(self,ticks,names):
                self.play_ticks.append(ticks);start=self.tick;end=start+ticks
                rows=[dict(rec='open',n=0,tick=start)]
                n=1
                for t in range(start,end+1):
                    v=self._vals(t);job=P.native_job_text(v['CurJob'])
                    for name,pair in names.items():
                        val=job if pair is None else v[pair[1]]
                        rows.append(dict(rec='track',n=n,tick=t,name=name,st='ok',v=val));n+=1
                    if t>start:
                        self.cap_frames.append(dict(tick=t,pawn='100',cell=[v['Position.x'],v['Position.z']],job=job.rsplit('#',1)[1],armed_contact=False,token=None))
                rows.append(dict(rec='end',n=n,tick=end));n+=1
                rows.append(dict(rec='close',n=n,rows=n,drained=True,dropped=0,paused=True,tickAfter=end))
                self.tick=end
                return dict(tick_from=start,tick=end,rows=rows)
        port=BranchPort()
        journey=P.Journey(port,manifest)
        with self.assertRaises(P.Unmeasured):journey.play('worker',0)
        with patch.object(P,'LIMIT',10),patch.object(P,'POLL',4),patch.object(P,'capture_start',return_value='cap'),patch.object(P,'capture_stop',side_effect=lambda c,a:dict(raw=dict(overflow=False,frames=list(port.cap_frames),events=[]))),patch.object(P,'static',return_value=dict(pawn='100',token=None)):
            row=journey.branch('limit_return','worker','Goto',[20,14])
        self.assertTrue(row['returned'])
        self.assertTrue(all(t>0 for t in port.play_ticks),port.play_ticks)
        self.assertEqual(port.play_ticks,[4,4,2,4])
        self.assertEqual(row['elapsed'],14)

    def test_capture_and_scope_name_the_pawn_by_an_integer_the_export_parses(self):
        # Steve1 rehearsal 50 (2026-12-13): jawa/read_paths sends every number as a double (JawaBenchPathCore Leaf), so
        # str() gave StartRoute '100.0,6096' and int.TryParse refused it: "FAIL use pawnThingId,positiveDeclaredFrameCount".
        from unittest.mock import patch
        P=self.P
        manifest=dict(actors={'worker':'Colonist100'},alias={'worker':'w'},hazards=[],rect=[0,0,64,56],source='Steel1',
            home=[8,14],gate=[28,40],threshold=1.5)
        class Port:
            def call(self,tool,**kw):
                if tool=='jawa/read_paths':
                    reads=json.loads(kw['reads'])
                    vals={'thingIDNumber':100.0,'Position.x':8.0,'Position.z':14.0}
                    return dict(success=True,tick=1,paused=True,values=[dict(of=r['of'],path=r['path'],state='ok',v=vals.get(r['path'],0.0)) for r in reads])
                if tool=='jawa/thing_read':return dict(success=True,truncated=False,rows=[dict(id='Colonist100',values=dict(CurJob='Wait (Job_0)'))])
                raise AssertionError(tool)
        journey=P.Journey(Port(),manifest);seen=[]
        with patch.object(P,'capture_start',side_effect=lambda call,kind,subjects,frames:seen.append(subjects) or 'cap'):journey.capture('worker')
        with patch.object(P,'static',side_effect=lambda call,method,arg:seen.append(arg) or {}):journey.scope('worker')
        self.assertEqual(seen,['100','100'])
        bad=P.Journey(Port(),manifest)
        with patch.object(bad,'field',return_value=100.5),self.assertRaises(P.Unmeasured):bad.capture('worker')

    def test_reload_rebinds_original_cast_aliases(self):
        import home_routes_range as R
        from types import SimpleNamespace
        from unittest.mock import patch
        calls=[]
        session=SimpleNamespace(id='route_session',_aliases={'pawn':'Colonist100'},_insession=True,
            hand=SimpleNamespace(aliases=set()),_receipt=lambda name:SimpleNamespace(could_not_look=[]),
            _call=lambda tool,**kw:calls.append((tool,kw)) or dict(success=True))
        with patch.object(R.ReloadPort,'reload',return_value=None):R.Port(session,[0,0,64,56]).reload('original')
        self.assertEqual(session.hand.aliases,{'pawn'})
        self.assertEqual(json.loads(calls[0][1]['bindings']),{'pawn':'Colonist100'})

    def test_reload_compares_saved_identity_not_unsaved_path_cache(self):
        before=dict(tick=40,values={'pawn.Position.x':8,'pawn.job':'RM_ExpeditionRoute#3',
            'pawn.pather.lastPathedTargetPosition.x':44})
        after=copy.deepcopy(before);after['values']['pawn.pather.lastPathedTargetPosition.x']=0
        self.assertEqual(self.P.saved_identity(before),self.P.saved_identity(after))
        after['values']['pawn.Position.x']=9
        self.assertNotEqual(self.P.saved_identity(before),self.P.saved_identity(after))
        after=copy.deepcopy(before);after['tick']=41
        self.assertNotEqual(self.P.saved_identity(before),self.P.saved_identity(after))

    def test_native_job_text_matches_engine_serializer(self):
        for text,want in [('null',None),('RM_ExpeditionHaul (Job_31) A = Steel80 B = (8, 0, 14)','RM_ExpeditionHaul#31'),('Wait (Job_1)','Wait#1')]:
            self.assertEqual(self.P.native_job_text(text),want)
        for text in ('ERR NullReferenceException','RM_ExpeditionHaul#31','Haul (bad id)'):
            with self.assertRaises(self.P.Unmeasured):self.P.native_job_text(text)

    def test_stage_reads_original_ids_without_clock(self):
        import home_routes_range as R
        fake=StageSession()
        staged=R.stage(fake,dict(name='home_routes_expedition',rect=[50,50,*R.SIZE]))
        self.assertEqual(staged['manifest']['actors']['worker'],'Colonist100')
        self.assertEqual(staged['manifest']['source'],'Steel103')
        self.assertEqual(len(staged['manifest']['hazards']),2)
        self.assertEqual(fake.stages,1)
        self.assertNotIn('jawa/ordered_job',[t for t,a in fake.calls])
        self.assertNotIn('jawa/static_call',[t for t,a in fake.calls])
        for kind in ('short_map','missing_stack','failed_storage','wrong_loaded_threshold','unarmed_loaded_thicket'):
            with self.subTest(kind=kind),self.assertRaises(self.P.Unmeasured):
                R.stage(StageSession(kind),dict(name='home_routes_expedition',rect=[50,50,*R.SIZE]))

    def test_switches_are_read_when_the_scene_reads_not_under_the_range_hold(self):
        # The range holds contactVenomEnabled off while it stages (range.json hold_settings) and lifts the hold before the
        # reads; a staging check refused every diagnostic home_routes run (LeaningScrub walk, Steve3, 2026-12-15).
        import home_routes_range as R
        held=StageSession('disabled_gate')
        staged=R.stage(held,dict(name='home_routes_expedition',rect=[50,50,*R.SIZE]))
        self.assertNotIn('jawa/mod_settings_field',[t for t,a in held.calls if a.get('action')=='get' and a.get('field')=='contactVenomEnabled'])
        out=R.read(held,staged)
        self.assertTrue(out and all(v['value']=='UNMEASURED' for v in out.values()),out)
        self.assertIn('requires enabled',next(iter(out.values()))['evidence']['why'])

        held.fault=None
        result=dict(outcome='PASS',worst=0,cases=1)
        with patch.object(R.P.Journey,'run',autospec=True,return_value=result) as run:
            out=R.read(held,staged)
        run.assert_called_once()
        self.assertIs(run.call_args.args[0].m,staged['manifest'])
        self.assertEqual(set(out),set(R.P.BARS))
        for bar in R.P.BARS:
            self.assertEqual(out[bar]['value'],'PASS')
            self.assertIs(out[bar]['evidence'],result)

    def test_stage_gives_a_hauling_disabled_actor_a_neutral_backstory(self):
        import home_routes_range as R
        fake=StageSession('dumb_labor')
        staged=R.stage(fake,dict(name='home_routes_expedition',rect=[50,50,*R.SIZE]))
        stories=[a for t,a in fake.calls if t=='jawa/set_pawn_backstory']
        self.assertEqual([(a['pawn'],a['childhood'],a['adulthood']) for a in stories],[('Colonist101','UrbworldUrchin61','Colonist97')])
        self.assertEqual(staged['manifest']['capability_fixes'][0]['pawn'],'Colonist101')
        clean=StageSession();clean_staged=R.stage(clean,dict(name='home_routes_expedition',rect=[50,50,*R.SIZE]))
        self.assertEqual([],[a for t,a in clean.calls if t=='jawa/set_pawn_backstory'])
        self.assertEqual([],clean_staged['manifest']['capability_fixes'])

    def test_native_port_reads_the_actual_returned_trace(self):
        import home_routes_range as R
        import tempfile
        from types import SimpleNamespace
        with tempfile.TemporaryDirectory() as tmp:
            file=Path(tmp)/'trace.jsonl'
            rows=native_fixture(3)
            for row in rows:
                if row.get('name'):row['name']=row['name'].replace('pawn.','thing:Colonist100.')
            file.write_text(''.join(json.dumps(row)+'\n' for row in rows))
            class Session:
                def _look(self,tool,**args):
                    assert tool=='jawa/static_call' and args['method']=='Read'
                    return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=0,current_map=1,maps=[dict(mapId=1,pawns=[dict(id='Colonist100',flying=False,flight_capable=False)])])))
                def run(self,**args):
                    self.args=args
                    return SimpleNamespace(why='hit',tick_from=0,tick=3,trace=str(file))
            session=Session()
            result=R.Port(session,[0,0,64,56]).play(3,{
                'pawn.Position.x':('thing:Colonist100','Position.x'),
                'pawn.Position.z':('thing:Colonist100','Position.z')})
            frames=self.P.expand_native(result['rows'],{'pawn.Position.x','pawn.Position.z'},0,3)
            self.assertEqual(len(frames),3)
            self.assertEqual(session.args['speed'],'Normal')
            self.assertEqual(len(session.args['record']),2)

    def test_native_port_refuses_a_foreign_map_flyer_before_running(self):
        import home_routes_range as R
        class Session:
            def _look(self,tool,**args):return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=0,current_map=1,maps=[dict(mapId=1,pawns=[]),dict(mapId=0,pawns=[dict(id='foreign',flying=False,flight_capable=True)])])))
            def run(self,**args):raise AssertionError('clock advanced with an unsafe loaded map')
        with self.assertRaises(self.P.Unmeasured):R.Port(Session(),[0,0,64,56]).play(3,{})


class StageSession:
    """Authored setup readbacks only: no job, movement or AI simulation."""
    id='offline_protocol'
    def __init__(self,fault=None):self.calls=[];self.stages=0;self.fault=fault;self.plants={};self.backstory=None
    def stage(self,**args):
        from types import SimpleNamespace
        self.stages+=1
        prefix=next(k[:-6] for k in args['cast'] if k.endswith('worker'))
        return {prefix+k:SimpleNamespace(id=v,state='ok') for k,v in
                dict(worker='Colonist100',other='Colonist101',large='Muffalo102',source='Steel103',divider='Wall104',gate='Door105').items()}
    def run(self,**args):raise AssertionError('setup advanced the clock')
    def _look(self,tool,**args):
        self.calls.append((tool,args))
        reply=dict(success=True)
        if tool=='jawa/map_info':reply.update(sizeX=100 if self.fault=='short_map' else 250,sizeZ=250)
        elif tool=='jawa/list_things':
            if args.get('defName')=='Steel':reply.update(things=[] if self.fault=='missing_stack' else [dict(id='Steel103',stackCount=1)])
            else:reply.update(things=[dict(id='Thicket'+args['rect'],stackCount=1)])
        elif tool=='jawa/map_zones':reply.update(created='Stockpile1',refusedCount=0)
        elif tool=='jawa/storage_settings':reply.update(allowedCountAfter=0 if self.fault=='failed_storage' else 1,refused=[])
        elif tool=='jawa/set_work_priority':
            # A child-star childhood disables dumb labor: the live bridge refuses Hauling (Steve1, 2026-12-13).
            if self.fault=='dumb_labor' and args['pawnId']=='Colonist101' and not self.backstory:
                return dict(success=False,message="SetPriority silently refuses: 'Hauling' is DISABLED for this pawn",details=dict(disabledWorkTypes=['Hauling','Cleaning']))
            reply['readBack']=1
        elif tool=='jawa/set_pawn_backstory':
            self.backstory=args;reply.update(disabledWorkTypes=[])
        elif tool=='jawa/read_paths':
            value=(False if self.fault=='unarmed_loaded_thicket' else True) if args.get('path','').endswith('avoidRoutine') else .5 if args.get('path','').endswith('minGrowth') else 99 if self.fault=='wrong_loaded_threshold' else 1.5
            reply['values']=[dict(state='ok',v=value)]
        elif tool=='jawa/mod_settings_field':reply['value']=1 if args['field'].endswith('Multiplier') else False if self.fault=='disabled_gate' and args['field']=='contactVenomEnabled' else True
        return reply


def native_fixture(count,shift=0):
    rows=[dict(rec='open',n=0,tick=shift),dict(rec='track',n=1,tick=shift,name='pawn.Position.x',st='ok',v=4),
          dict(rec='track',n=2,tick=shift,name='pawn.Position.z',st='ok',v=7),dict(rec='end',n=3,tick=shift+count)]
    rows.append(dict(rec='close',n=4,rows=4,drained=True,dropped=0,paused=True,tickAfter=shift+count));return rows


def route_fixture(origin,translated):
    from selftest_runtime_observer_collection import route_fixture as fixture
    raw,native,meta,before,after=fixture()
    raw=copy.deepcopy(raw);meta=copy.deepcopy(meta)
    for frame in raw['frames']:
        frame['cell'][0]+=translated
        if frame['token']:
            frame['token']['origin'][0]+=translated;frame['token']['destination'][0]+=translated
    for saved in (before,after):
        if saved['token']:
            saved['token']['origin'][0]+=translated;saved['token']['destination'][0]+=translated
    for fact in meta['cells']:fact['cell'][0]+=translated
    for row in native:
        if row.get('name')=='pawn.pos':
            x,z=map(int,row['v'].split(','));row['v']=f'{x+translated},{z}'
    if origin=='automatic':
        meta['origin']='automatic';before['token']=None;after['token']=None
        for f in raw['frames']:f.update(token=None,armed_contact=False)
        for f in meta['cells']:f['hazard']=False
    return raw,native,meta,before,after


def control_fixture():
    r={k:[] for k in ('unauthorized','after_complete','after_cancel','after_reload','blocked_body','foreign_token','forced_token')}
    r.update({k:True for k in ('travel_out','travel_return','cancel_observed','reload_equal','body_free_move','body_above','replanned')})
    r.update({k:1 for k in ('detour_delivered','blocked_source_left','reopened_delivered','haul_delivered')});return r


if __name__=='__main__':
    run=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Protocol))
    print('home route protocol worst=%d failed promises; limit=0; cases=%d'%(len(run.failures)+len(run.errors),run.testsRun),flush=True)
    raise SystemExit(not run.wasSuccessful())
