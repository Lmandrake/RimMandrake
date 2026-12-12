#!/usr/bin/env python3
"""Offline observation-checker challenges; no live game is read."""
import unittest
import check_rollbug as C


def clean(dx=0, suffix=''):
    corpse, gear, bug = 'Corpse_Human1'+suffix, 'Apparel_Parka2'+suffix, 'RM_Rollbug3'+suffix
    rows=[]
    for tick, phase, carried, spawned, at, bites, food in [
        (0,'baseline',None,True,(dx+8,0),0,.4),
        (1,'carrying',corpse,False,None,0,.4),
        (2,'interrupted',None,True,(dx+5,0),0,.4),
        (3,'carrying',corpse,False,None,0,.4),
        (4,'reload_carrying',corpse,False,None,0,.4),
        (5,'delivered',None,True,(dx,0),0,.4),
        (6,'reload_delivered',None,True,(dx,0),0,.4),
        (5005,'biting',None,True,(dx,0),1,.5),
        (10005,'biting',None,True,(dx,0),2,.6),
        (15005,'finished',None,False,None,2,.7)]:
        rows.append(dict(tick=tick,phase=phase,bug=bug,corpse=corpse,carried=carried,
            corpse_spawned=spawned,corpse_at=at,larder=(dx,0),bites=bites,food=food,
            gear_ground=[] if phase in ('baseline','carrying','reload_carrying','interrupted') else [gear],
            job='RM_RollCarrion' if carried else 'Wait_Wander',target=corpse if carried else None))
    return dict(bug=bug,corpse=corpse,gear=[gear],rows=rows,
        controls={name:[dict(job='Wait_Wander',carried=None,corpse_spawned=True,corpse_at=(dx+8,0))]
                  for name in C.CONTROLS})


class RollbugCheck(unittest.TestCase):
    def test_clean_identity_translation_and_observations(self):
        for dx in (-100,0,250):
            for suffix in ('','_another'):
                self.assertEqual(C.offences(clean(dx,suffix)),[])

    def test_every_promised_corruption_is_rejected(self):
        mutations={
            'forced unrelated job':lambda d:d['rows'][1].update(job='Goto'),
            'wrong target':lambda d:d['rows'][1].update(target='Corpse_Replacement'),
            'lost interruption corpse':lambda d:d['rows'][2].update(corpse_spawned=False),
            'retained interruption carry':lambda d:d['rows'][2].update(carried=d['corpse']),
            'reload replaces carried corpse':lambda d:d['rows'][4].update(carried='Corpse_Copy'),
            'wrong larder':lambda d:d['rows'][5].update(corpse_at=(99,99)),
            'gear lost':lambda d:d['rows'][5].update(gear_ground=[]),
            'gear duplicate':lambda d:d['rows'][5].update(gear_ground=d['gear']*2),
            'single forced bite':lambda d:[r.update(bites=1) for r in d['rows'] if r['phase']=='biting'],
            'no feeding':lambda d:[r.update(food=.4) for r in d['rows']],
            'premature destruction':lambda d:d['rows'][5].update(corpse_spawned=False),
            'corpse survives finish':lambda d:d['rows'][-1].update(corpse_spawned=True),
            'corpse still held at finish':lambda d:d['rows'][-1].update(carried=d['corpse']),
            'control collected':lambda d:d['controls']['carrion_off'][0].update(carried=d['corpse']),
            'unreachable collected':lambda d:d['controls']['unreachable'][0].update(job='RM_RollCarrion'),
            'colony exclusion collected':lambda d:d['controls']['colony_off'][0].update(corpse_spawned=False),
            'missing control':lambda d:d['controls'].pop('colony_off'),
            'missing reload':lambda d:d['rows'].__delitem__(4),
            'swapped bug':lambda d:d['rows'][5].update(bug='RM_RollbugCopy'),
            'clock backwards':lambda d:d['rows'][5].update(tick=-1),
        }
        missed=[]
        for name, mutate in mutations.items():
            d=clean(); mutate(d)
            if not C.offences(d):missed.append(name)
        print('rollbug checker worst_missed=%d limit=0 cases=%d'%(len(missed),len(mutations)))
        self.assertEqual(missed,[])

    def test_absent_observations_are_unmeasured(self):
        self.assertTrue(C.missing(clean()|{'rows':[]}))
        self.assertFalse(C.missing(clean()))


# The driver test feeds the same bridge replies that the live driver reads. The
# cast observation boundary is independently tested by selftest_check_scent.py.
import contextlib
import pathlib
import sys
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'Utils'))


class ScriptedGame:
    def __init__(self, corrupt=None):
        self.corrupt=corrupt;self.stage='empty';self.tick=0;self.bites=0;self.blocked=False
        self.settings={'rollbugCarrionEnabled':True,'rollbugTakesColonyCorpses':True}
        self.saves={};self.verbs=[];self.notes=[];self.calls=[];self.session=self;self.anchor=(100,100)
        self._rollbug_carried=None
    def call(self,tool,**kw):
        self.calls.append((tool,kw))
        if tool=='jawa/read_paths':
            rows=[]
            for r in __import__('json').loads(kw['reads']):
                p=r['path']
                if p=='listerThings.AllThings':v=[] if self.stage=='empty' else ['RM_Rollbug3','Corpse_Human1']
                elif p=='equipment.Primary':v='Gun_Revolver2'
                elif p=='def.race.body.corePart.parts.Count':v=2
                elif p in ('def.race.body.corePart.parts[0].parts.Count','def.race.body.corePart.parts[1].parts.Count'):v=0
                elif p=='CurJobDef':v='RM_RollCarrion' if self.stage=='carrying' else 'Wait_Wander'
                elif p=='CurJob.targetA.Thing':v='Corpse_Human1' if self.stage=='carrying' else None
                else:raise AssertionError(p)
                rows.append(dict(r,state='ok',v=v))
            return dict(success=True,tick=self.tick,values=rows)
        if tool=='jawa/site_state':return dict(success=True,storyteller={'enabledAfter':False},autoHome={'after':False})
        if tool in ('jawa/weather_get','jawa/map_info'):return dict(success=True,value='same')
        if tool=='jawa/list_pawns':
            rows=[] if self.stage=='empty' else [dict(id='Human1',health={'hediffs':[
                {'def':'MissingBodyPart','lastInjury':'Bite'} for _ in range(self.bites)]})]
            return dict(success=True,pawns=rows,truncated=0)
        if tool=='rimworld/save_game':
            self.saves[kw['saveName']]=(self.stage,self.tick,self.bites,self.blocked);return dict(success=True)
        if tool=='jawa/list_things':
            things=[]
            if kw['defName']=='Corpse_Human' and self.stage not in ('empty','finished'):
                delivered=self.stage in ('delivered','biting')
                if self.stage!='carrying':things=[dict(id='Corpse_Human1',x=100 if delivered else 110,z=100)]
            if kw['defName']=='Gun_Revolver' and self.stage in ('delivered','biting','finished'):
                things=[dict(id='Gun_Revolver2',x=100,z=100)]
                if self.corrupt in ('gear_lost','slow_gear_lost'):things=[]
            return dict(success=True,things=things)
        if tool=='jawa/pawn_gear':return dict(success=True)
        if tool=='jawa/pawn_force_incapacitate':self.stage='baseline';return dict(success=True,deadAfter=True)
        if tool=='jawa/thing_read':return dict(success=True,rows=[dict(id='Corpse_Human1',defName='Corpse_Human',values={'InnerPawn':'Human1'})])
        if tool=='jawa/comp_read':return dict(success=True,values={'fallbackLarder':'(100, 0, 100)'})
        if tool=='jawa/make_empty_room':self.blocked=True;return dict(success=True)
        if tool=='jawa/stop_job':self.stage='interrupted';return dict(success=True)
        raise AssertionError(tool)
    bridge_call=call
    def load(self,name):
        self.stage,self.tick,self.bites,self.blocked=self.saves[name]
        return dict(success=True)
    def observe(self,call,animal,person,driver,reader,**kw):
        limit=kw.get('limit',6000);until=kw.get('until')
        can=self.settings['rollbugCarrionEnabled'] and self.settings['rollbugTakesColonyCorpses'] and not self.blocked
        starts=[]
        if until:
            path=until['cmp'][0]['path']
            if path=='CurJobDef':self.stage='carrying';starts=[dict(rec='job_start',def_='RM_RollCarrion',giver='RM_JobGiver_RollCarrion',current=True)];starts[0]['def']=starts[0].pop('def_')
            elif 'CurToilIndex' in path:self.stage='carrying'
            elif '.ball' in path:self.stage='delivered'
            else:raise AssertionError(path)
        elif limit>1 and can:
            if self.stage in ('delivered','biting'):
                if self.bites<2 or self.corrupt in ('slow_consumption','slow_gear_lost'):self.bites+=1;self.stage='biting'
                else:self.stage='finished'
        self.tick+=1 if until else limit
        carried='Corpse_Human1' if self.stage=='carrying' else None
        if self.corrupt=='control_collect' and not can:carried='Corpse_Human1'
        rows=[dict(rec='open'),dict(rec='track',name='animal.carried',st='ok',v=carried)]+starts+[dict(rec='end'),dict(rec='close',dropped=0,drained=True,cast={'members':1,'reconcile':[],'taps':{'dropped':0}})]
        for n,r in enumerate(rows):r['n']=n
        rows[-1]['rows']=len(rows)-1
        return rows,self.tick-limit,self.tick


class Adapter:
    CONCEPT='LeaningScrub';SETTINGS='settings';DEFAULTS={'rollbugCarrionEnabled':True,'rollbugTakesColonyCorpses':True}
    def __init__(self,g):self.g=g
    def _live(self,t):return t.session is not None
    @contextlib.contextmanager
    def _comp(self,t,*a,**kw):yield
    def _note(self,t,*a):self.g.notes.append(a)
    def SCENE_RECORD(self,*a):self.g.verbs.append(a[0])
    def _get_setting(self,t,k):return self.g.settings[k]
    def _set(self,t,k,v):self.g.settings[k]=v
    def _scene_load(self,t,name):return self.g.load(name)
    def _pad(self,t,name):pass
    def _spawn(self,t,kind,x,z,**kw):return 'RM_Rollbug3' if kind=='RM_Rollbug' else 'Human1'
    def _xz(self,row):return (row['x'],row['z']) if row else None
    def _food(self,t,bug):return .4+self.g.bites*.1
    def _dist(self,a,b):return sum((x-y)**2 for x,y in zip(a,b))**.5
    def _fail(self,message):raise AssertionError(message)
    def _unmeasured(self,t,message):raise C.Unreadable(message)
    @contextlib.contextmanager
    def _setting(self,t,k,v):
        old=self.g.settings[k];self.g.settings[k]=v
        try:yield
        finally:self.g.settings[k]=old


class RollbugDriver(unittest.TestCase):
    def drive(self,corrupt=None):
        g=ScriptedGame(corrupt);v=Adapter(g)
        with patch('check_scent.observe',g.observe):C.run(g,v)
        return g
    def test_actual_driver_on_scripted_healthy_bridge(self):
        g=self.drive()
        self.assertEqual(g.stage,'empty')
        self.assertEqual(g.verbs,['scene-begin','scene-end'])
        self.assertTrue(any('worst/limit/cases' in note[0] for note in g.notes))
    def test_fixture_death_preserves_measured_anatomy_without_combat(self):
        g=self.drive()
        self.assertFalse(any(tool=='jawa/damage' for tool,_ in g.calls))
        self.assertTrue(any(tool=='jawa/pawn_force_incapacitate' and kw.get('action')=='kill' for tool,kw in g.calls))
    def test_actual_driver_rejects_corrupt_bridge_and_restores(self):
        for corrupt in ('gear_lost','control_collect'):
            g=ScriptedGame(corrupt);v=Adapter(g)
            with self.assertRaises(AssertionError):
                with patch('check_scent.observe',g.observe):C.run(g,v)
            self.assertEqual(g.stage,'empty')
            self.assertEqual(g.verbs,['scene-begin','scene-end'])
    def test_exhausted_natural_consumption_budget_is_unmeasured(self):
        g=ScriptedGame('slow_consumption');v=Adapter(g)
        with self.assertRaisesRegex(C.Unreadable,'consumption observation budget exhausted'):
            with patch('check_scent.observe',g.observe):C.run(g,v)
        self.assertEqual(g.stage,'empty')
    def test_exhausted_budget_does_not_hide_lost_gear(self):
        g=ScriptedGame('slow_gear_lost');v=Adapter(g)
        with self.assertRaisesRegex(AssertionError,'gear'):
            with patch('check_scent.observe',g.observe):C.run(g,v)
        self.assertEqual(g.stage,'empty')
    def test_declaration_does_not_call_a_bridge(self):
        g=ScriptedGame();g.session=None
        C.run(g,Adapter(g))
        self.assertEqual(g.verbs,[])

if __name__=='__main__': unittest.main()
