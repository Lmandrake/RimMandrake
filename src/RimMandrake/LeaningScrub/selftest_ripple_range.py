"""Recorded native Ripple packets test the instrument, never simulate the mod."""
import copy,unittest


def roster():
    return dict(schema=1,source='native_ripple_roster',max_body=.35,check_interval=60,wake_length=4,kinds=[
        dict(kind='small',race='Small',animal=True,predator=False,body=.2,flight=0,speed=4,swimmer=False,save_compressible=False),
        dict(kind='medium',race='Medium',animal=True,predator=False,body=.5,flight=0,speed=4,swimmer=False,save_compressible=False),
        dict(kind='flyer',race='Flyer',animal=True,predator=False,body=.5,flight=1,speed=4,swimmer=False,save_compressible=False)])


def fixture():
    roles={'small':'Small1','medium':'Medium2','bare':'Small3','tame':'Small4','swimmer':'Swim5','mental':'Small6','designated':'Small7','lee':'Small8','reverse':'Small9','furniture':'Small10'}
    manifest=dict(map=2,tile=345,size=[250,250],ids=dict(observer='Human0',**roles),max_body=.35,roster=dict(check_interval=60),original_defs={id:'Small' for id in roles.values()})
    snaps=[]
    for tick in (180,240,300):
        pawns=[]
        for role,id in roles.items():
            hidden=role in ('small','designated','lee','reverse','furniture')
            pawns.append(dict(id=id,def_=manifest['original_defs'][id],cell=[20,20],body=.5 if role=='medium' else .2,wild=role!='tame',animal=True,dead=False,downed=False,mental=role=='mental',mental_def='PanicFlee' if role=='mental' else None,job='Wait',moving=False,flight_capable=False,flying=False,cover=role!='bare',lee=role=='lee',ripple=hidden,hidden=hidden,hidden_player=False,alpha=1,shot=not hidden,target=not hidden,designate=False if role=='designated' else not hidden,hunt_designated=role=='designated',hunt_policy_keep=not hidden,hunt_snapshot_called=False,draw_requests=2,swimmer=role=='swimmer'))
            pawns[-1]['def']=pawns[-1].pop('def_')
        snaps.append(dict(schema=1,source='native_ripple_snapshot',map=2,tile=345,size=[250,250],tick=tick,weather='Clear',observer='Human0',weapon='Gun1',mod_on=True,ripple_on=True,wakes_on=True,max_body=.35,pawns=pawns,install_errors=[],bindings=dict.fromkeys(('shot','target','designate','hunt'),True)))
    return manifest,dict(name='normal_still',mode='still',weather='Clear',snapshots=snaps,from_tick=120,to_tick=300)


class Ripple(unittest.TestCase):
    def test_original_grounded_roster_and_native_passes(self):
        import ripple_protocol as P
        m,r=fixture();self.assertEqual(P.offences(m,r),[])
        bad=copy.deepcopy(r);bad['snapshots'][0]['bindings']['hunt']=False;self.assertTrue(P.offences(m,bad))
        for key,value in [('map',9),('tile',346),('size',[251,250]),('observer','HumanSubstitute')]:
            bad=copy.deepcopy(r);bad['snapshots'][1][key]=value;self.assertTrue(P.offences(m,bad),key)
        for key,value in [('id','Substitute'),('flight_capable',True),('flying',True),('hidden',False),('shot',True),('target',True),('def','Changed'),('hunt_snapshot_called',True)]:
            bad=copy.deepcopy(r)
            for s in bad['snapshots']:s['pawns'][0][key]=value
            self.assertTrue(P.offences(m,bad),key)
        for bad in [dict(r,snapshots=[]),dict(r,snapshots=r['snapshots'][:1]),dict(r,to_tick=200)]:self.assertTrue(P.offences(m,bad))
    def test_loaded_dynamic_band_never_selects_flyer_or_guesses_kind(self):
        import ripple_protocol as P
        selected=P.select_roster(roster());self.assertEqual(selected['medium']['kind'],'medium')
        for kind in ('medium','small'):
            bad=roster();bad['kinds']=[k for k in bad['kinds'] if k['kind']!=kind]
            with self.assertRaises(P.Unmeasured):P.select_roster(bad)
        bad=roster();bad['kinds'][1]['flight']=float('nan')
        with self.assertRaises(P.Unmeasured):P.select_roster(bad)
    def test_configuration_or_positive_words_do_not_supply_observation(self):
        import ripple_protocol as P
        m,r=fixture();r.update(value='PASS',expected_hidden=True)
        r['snapshots']=[];self.assertTrue(P.offences(m,r))
    def test_feature_off_and_gale_read_original_behavior(self):
        import ripple_protocol as P
        m,r=fixture();r['name']='gale_still';r['weather']='RM_Gale'
        for s in r['snapshots']:
            s['weather']='RM_Gale';p=s['pawns'][1];p.update(hidden=True,ripple=True,shot=False,target=False,designate=False,hunt_policy_keep=False)
        self.assertEqual(P.offences(m,r),[])
        for s in r['snapshots']:s['pawns'][1]['hidden']=False
        self.assertTrue(P.offences(m,r))
        m,r=fixture();r['name']='off_still'
        for s in r['snapshots']:
            s['ripple_on']=False
            for p in s['pawns']:p.update(hidden=False,ripple=False,shot=True,target=True,designate=not p['hunt_designated'],hunt_policy_keep=True)
        self.assertEqual(P.offences(m,r),[])
    def test_native_pass_receipts_are_complete_original_and_not_configured(self):
        import ripple_protocol as P
        m,r=fixture();r['subjects']=['small']
        edge=dict(schema=1,source='native_stall_forms',complete=True,install_errors=[],events=[dict(kind='native_ripple_tick',tick=t,actor='Human0',prey='Small1',weather='Clear',moving=False,cover=True,lee=False,hidden=True,ripple=True,lean=True,windbreak=True,body_size=.2) for t in (180,240,300)])
        self.assertEqual(P.pass_offences(m,r,edge),[])
        for change in [dict(events=[]),dict(complete=False),dict(install_errors=['notbound'])]:self.assertTrue(P.pass_offences(m,r,dict(edge,**change)))
        for key,value in [('prey','Other'),('hidden',False),('tick',181)]:
            bad=copy.deepcopy(edge);bad['events'][0][key]=value;self.assertTrue(P.pass_offences(m,r,bad))

    def test_beyond_wake_and_wakes_off_moving_native_controls(self):
        import ripple_protocol as P
        m,r=fixture();r.update(name='normal_moving_beyond',mode='moving',subjects=['lee'])
        for index,s in enumerate(r['snapshots']):
            p=next(p for p in s['pawns'] if p['id']==m['ids']['lee']);p['cell']=[20,20+index];p.update(lee=False,moving=True,hidden=True,ripple=True,shot=False,target=False,designate=False,hunt_policy_keep=False)
        self.assertEqual(P.offences(m,r),[])
        r['name']='wakes_off_moving'
        for s in r['snapshots']:s['wakes_on']=False
        self.assertEqual(P.offences(m,r),[])

    def test_motion_flags_without_changed_native_cells_cannot_accept(self):
        import ripple_protocol as P
        m,r=fixture();r.update(name='normal_moving',mode='moving',subjects=['small'])
        for s in r['snapshots']:s['pawns'][0]['moving']=True
        self.assertTrue(P.offences(m,r))
        for i,s in enumerate(r['snapshots']):s['pawns'][0]['cell']=[20,20+i]
        self.assertEqual(P.offences(m,r),[])

    def test_geometry_staging_preserves_actual_unit_heading_and_separated_lanes(self):
        import ripple_range as R
        import math
        for i in range(720):
            wind=(math.cos(i*math.pi/360),math.sin(i*math.pi/360))
            g=R.geometry([45,145],wind,12,4)
            self.assertEqual(len(g['wall']),29)
            self.assertEqual(len(set(map(tuple,g['wall']))),29)
            self.assertTrue(all(0<=c<250 for p in g['wall']+[g['near'],g['beyond']]+g['pace'] for c in p))
            self.assertNotEqual(g['near'],g['beyond'])
        for direction in (1,-1):
            with self.subTest(eastward=direction==1):
                g=R.geometry([45,145],(direction,0),12,4)
                self.assertTrue(all(direction*(g['near'][0]-cell[0])>0 for cell in g['wall']))
                self.assertGreater(direction*(g['beyond'][0]-g['near'][0]),0)
        with self.assertRaises(R.Unmeasured):R.geometry([45,145],(0,0),12,4)
    def test_read_has_no_destructive_staging_or_snapshot_job_scanner(self):
        import ripple_range as R
        import ast,inspect
        tree=ast.parse(inspect.getsource(R));read=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='read')
        text=ast.get_source_segment(inspect.getsource(R),read)
        for forbidden in ('.stage(',"'jawa/spawn_batch'","'jawa/set_plants'","'jawa/world_tile_map_generate'","'jawa/pawn_need'"):self.assertNotIn(forbidden,text)
        self.assertIn('ripple_protocol',inspect.getsource(R))

    def test_natural_hunt_does_not_release_an_already_assigned_native_job(self):
        import ripple_range as R
        m,_=fixture()
        class Port:
            calls=[]
            def call(self,tool,**args):
                self.calls.append(tool)
                if tool=='jawa/pawn_census':return dict(pawns=[dict(id='Human0',job={'def':'Hunt'})],truncated=False,readErrors=[])
                if tool=='jawa/pen_release':raise AssertionError('actual draft release already acquired a native job')
                return dict(success=True)
            def capture(self,method):return dict(hunts=[dict(hidden=True)],failure=None)
            def pin(self,pawn):pass
            def advance(self,ticks):raise AssertionError('existing real callback already available')
        self.assertEqual(R._natural_hunt(Port(),m,True),[dict(hidden=True)])

    def test_pass_capture_cancel_preserves_original_and_attempts_stop(self):
        import ripple_range as R
        from unittest.mock import patch
        from types import SimpleNamespace
        m,_=fixture();port=SimpleNamespace(s=SimpleNamespace(id='original'))
        calls=[]
        def edge(port,method,args=''):
            calls.append(method)
            if method=='Stop':raise ValueError('native stop refused')
            return {'active':False}
        with patch.object(R.SF,'edge',edge),patch.object(R,'_samples',side_effect=KeyboardInterrupt('original cancellation')):
            with self.assertRaises(KeyboardInterrupt) as cm:R._snapshots(port,m,'normal','Clear','still',['small'])
        self.assertEqual(calls,['Read','Begin','Stop'])
        self.assertIn('native stop refused',' '.join(cm.exception.__notes__))

    def test_physical_strip_membership_remains_independent_of_native_lee_flag(self):
        import ripple_range as R
        import ripple_protocol as P
        m,r=fixture();lane=R.geometry([45,145],(1,0),12,4);m.update(lanes={'reverse':lane},half=12)
        r.update(name='normal_moving',mode='moving',subjects=['reverse'])
        for i,s in enumerate(r['snapshots']):
            p=next(p for p in s['pawns'] if p['id']==m['ids']['reverse']);p.update(cell=[45,145+i],moving=True,lee=False)
        samples=P.lee_samples(m,[r],'reverse','normal')
        self.assertTrue(all(s['lee'] and not s['actual_lee'] for s in samples))
        r['snapshots'][0]['pawns'][-2]['cell']=[99,99]
        with self.assertRaises(P.Unmeasured):P.lee_samples(m,[r],'reverse','normal')

    def test_natural_hunt_cancel_attempts_both_restorations_and_preserves_error(self):
        import ripple_range as R
        m,_=fixture();calls=[]
        class Port:
            def call(self,tool,**args):
                calls.append((tool,args))
                if tool=='jawa/pawn_census':return dict(pawns=[dict(id='Human0',job={'def':'Hunt'})],truncated=False,readErrors=[])
                return dict(success=True)
            def capture(self,method):raise KeyboardInterrupt('original cancel')
            def pin(self,pawn):raise ValueError('actual pin failed')
        with self.assertRaises(KeyboardInterrupt) as cm:R._natural_hunt(Port(),m,True)
        self.assertEqual(calls[-1],('jawa/set_draft',dict(pawnId='Human0',drafted=True)))
        self.assertIn('actual pin failed',' '.join(cm.exception.__notes__))

    def test_read_draw_capture_cancel_preserves_original_and_stops_once(self):
        import contextlib
        import ripple_range as R
        from types import SimpleNamespace
        from unittest.mock import patch
        m,rec=fixture()
        m.update(home=1,centers={k:[20,20] for k in m['ids'] if k!='observer'},lanes={k:dict(observer=[24,20]) for k in ('small','medium','designated','lee','reverse','furniture')})
        snap=rec['snapshots'][0];calls=[];reloads=[]
        class Port:
            def __init__(self,session,staged):self.s=session;self.m=staged;self.phases=[];self.flight_checks=[]
            def call(self,tool,**args):calls.append((tool,args));return dict(success=True)
            def native(self):return snap
            def save(self,name):calls.append(('save',name))
            def reload(self,name):reloads.append(name)
            @contextlib.contextmanager
            def settings(self,**values):yield
            @contextlib.contextmanager
            def setting(self,*args):yield
            def weather(self,name):pass
            def pin(self,pawn):pass
            def walk(self,pawn,cell):pass
            def shot(self,pawn,label):return 'shot:'+label
            def capture(self,method,args=''):
                calls.append(('capture',method))
                if method=='BeginDraws':return dict(active=True)
                if method=='StopDraws':raise ValueError('draw stop refused')
                return dict(success=True)
        with patch.object(R,'Port',Port),patch.object(R.FLIGHTS,'require_clear'),patch.object(R,'_snapshots',return_value=dict(snapshots=[],faults=[])),patch.object(R,'_natural_hunt',side_effect=KeyboardInterrupt('original draw cancel')):
            with self.assertRaises(KeyboardInterrupt) as cm:R.read(SimpleNamespace(id='original'),m)
        self.assertEqual([m_ for t,m_ in calls if t=='capture'],['BeginDraws','StopDraws'])
        self.assertIn('draw stop refused',' '.join(cm.exception.__notes__))
        self.assertEqual(reloads[-1],'original_ripple_saved_original')
        self.assertEqual(calls[-1],('jawa/set_current_map',dict(mapId=1)))

    def test_natural_hunt_receipt_needs_real_original_callback_and_both_outcomes(self):
        import ripple_protocol as P
        rows=[dict(actor='Human0',target='Small7',map=2,tick=100,result=False,body_ran=False,policy_keep=False,hidden=True,designated=True),dict(actor='Human0',target='Small7',map=2,tick=200,result=True,body_ran=True,policy_keep=True,hidden=False,designated=True)]
        m,_=fixture();self.assertEqual(P.hunt_offences(m,rows),[])
        for field,value in [('target','Other'),('body_ran',False),('designated',False)]:
            bad=copy.deepcopy(rows);bad[-1][field]=value;self.assertTrue(P.hunt_offences(m,bad))
        self.assertTrue(P.hunt_offences(m,rows[:1]))
    def test_renderer_needs_native_dispatch_all_originals_and_real_capture(self):
        import ripple_protocol as P
        m,_=fixture();ids=[m['ids']['small'],m['ids']['bare']]
        packet=dict(schema=1,source='native_ripple_observation',active=False,failure=None,install_errors=[],originals=ids,drawn=ids,draws=[dict(sequence=i+1,id=id,map=2,tick=300,frame=1,cell=[20,20],camera_size=24,camera_zoom='Middle',mesh='actualmesh',material='actualmat',shader='actualshader',texture='actualtexture',alpha=1,hidden=i==0) for i,id in enumerate(ids)])
        self.assertEqual(P.draw_offences(m,packet,ids,['native.png']),[])
        for change in [dict(failure='overflow'),dict(draws=[]),dict(drawn=ids[:1]),dict(install_errors=['patchfailed'])]:self.assertTrue(P.draw_offences(m,dict(packet,**change),ids,['native.png']))
        self.assertTrue(P.draw_offences(m,packet,ids,[]))
        bad=copy.deepcopy(packet);bad['draws'][0]['camera_size']=None;self.assertTrue(P.draw_offences(m,bad,ids,['native.png']))


def t_saved_native_identity():
    t=Ripple();t.test_original_grounded_roster_and_native_passes();t.test_loaded_dynamic_band_never_selects_flyer_or_guesses_kind();t.test_configuration_or_positive_words_do_not_supply_observation();t.test_native_pass_receipts_are_complete_original_and_not_configured();t.test_motion_flags_without_changed_native_cells_cannot_accept()


def t_declared_controls():
    t=Ripple();t.test_feature_off_and_gale_read_original_behavior();t.test_beyond_wake_and_wakes_off_moving_native_controls();t.test_geometry_staging_preserves_actual_unit_heading_and_separated_lanes();t.test_physical_strip_membership_remains_independent_of_native_lee_flag()


def t_native_visual_and_hunt():
    t=Ripple();t.test_natural_hunt_receipt_needs_real_original_callback_and_both_outcomes();t.test_renderer_needs_native_dispatch_all_originals_and_real_capture();t.test_natural_hunt_does_not_release_an_already_assigned_native_job()


def t_no_restage_cleanup():
    t=Ripple();t.test_read_has_no_destructive_staging_or_snapshot_job_scanner();t.test_pass_capture_cancel_preserves_original_and_attempts_stop();t.test_natural_hunt_cancel_attempts_both_restorations_and_preserves_error();t.test_read_draw_capture_cancel_preserves_original_and_stops_once()


def main():
    try:
        for test in (t_saved_native_identity,t_declared_controls,t_native_visual_and_hunt,t_no_restage_cleanup):test()
    except BaseException:
        import traceback;traceback.print_exc();print('Ripple protocol worst=1 false accepts/refusals limit=0 cases=16');return 1
    print('Ripple protocol worst=0 false accepts/refusals limit=0 cases=16');return 0

if __name__=='__main__':raise SystemExit(main())
