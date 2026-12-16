#!/usr/bin/env python3
"""Behaviour checks for the who-starts-next boundary; all clocks, loads, stores and effects are offline."""
import json
import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
import copy
from datetime import datetime,timezone
import os
import waiting_starts as W
import work_router as R

P=dict(enabled=True,c_share=.8,d_share=.6,e_share=.4,freeze_wait_s=300)  # budget: fixture


def offer(item='review', cls='E', kind=None, **kw):
    impacts={'A':{'live_holders':['builder']},'B':{'blocked_mods':['FlowWorks','GimmeSomeSlack']},
             'C':{'mod_stage':'FlowWorks'},'D':{'design_only':True},'E':{'independent':True}}
    return dict(item=item,kind=kind or {'A':'judge','B':'repair','C':'build','D':'design','E':'review'}[cls],
                impact=impacts[cls],needs='offline',provider_order='claude',pins={'machine':'Archmagi'},**kw)


def snap(at=1000,load=1,offers=()):
    d=Replay.snapshot(at,dict(machine='Archmagi',load=load,line=17.5),list(offers),P)
    d.update(readiness_blocks={},stages_left={})
    return d


def route(o,s): return R._route_offer(o,s,marks=[],reservations=[])
import waiting_replay as Replay


check=unittest.TestCase()

def t_a_unit_that_is_gone_holds_no_freeze_record():
    """a_unit_that_is_gone_holds_no_freeze_record: systemd answers a thaw of a unit that ended with "Unit ... not
    found". Nothing is frozen then, so the record is dropped and no thaw is sent again. Danger: most frozen runs
    that end are dead (a hang guard kills them); their records would stay for ever and each admission would send
    one more thaw and add one more event (growth with no bound)."""
    gone=lambda verb,unit,machine: (False,'Failed to add reference to unit rm-review.service: Unit rm-review.service not found.')
    with TemporaryDirectory() as t:
        p=Path(t)/'waiting.json';s=W.empty();s['frozen']['rm-review']={'at':1000,'machine':'Archmagi'};W.save(s,p)
        W.ended('rm-review',path=p,effect=gone)
        check.assertFalse(W.read(p)['frozen'])
    s=W.empty();s['frozen']['rm-review']={'at':1000,'machine':'Archmagi','end_thaw_pending':True}
    W.maintain(s,dict(at=2000,machines={}),P,effect=gone)
    check.assertFalse(s['frozen'])
    # A failure that does not say the unit is gone (an unreachable machine) keeps the record for the next try.
    s=W.empty();s['frozen']['rm-review']={'at':1000,'machine':'Archmagi','end_thaw_pending':True}
    W.maintain(s,dict(at=2000,machines={}),P,effect=lambda *a:(False,'ssh: connect to host timed out'))
    check.assertIn('rm-review',s['frozen'])


def t_end_of_a_frozen_run_thaws_its_unit():
    """end_of_a_frozen_run_thaws_its_unit: a record of a frozen unit is never dropped while the unit stays frozen.
    Danger: rm-fw-mutation-census stayed frozen 25 h (2026-12-10 21:14 to 2026-12-11 22:43) with no record that
    anything could thaw it by; a stop order could not reach it."""
    for end in (lambda p,fx: W.ended('rm-review',path=p,effect=fx),
                lambda p,fx: W.journal_end('rm-review.service',False,ended_at=1050,path=p,effect=fx)):
        with TemporaryDirectory() as t:
            p=Path(t)/'waiting.json';s=W.empty()
            s['frozen']['rm-review']={'at':1000,'machine':'Archmagi'};s['running']['rm-review']={'machine':'Archmagi'};W.save(s,p)
            calls=[]
            def fail_thaw(verb, unit, machine):
                calls.append((verb, unit, machine))
                return False, 'temporarily unavailable'

            end(p, fail_thaw)
            check.assertEqual(calls, [('thaw', 'rm-review', 'Archmagi')])
            pending = W.read(p)
            check.assertIn('rm-review', pending['frozen'])

            calls.clear()
            def thaw(verb, unit, machine):
                calls.append((verb, unit, machine))
                return True, 'ok'

            W.maintain(pending, snap(at=1100, load=25), P, thaw)
            check.assertEqual(calls, [('thaw', 'rm-review', 'Archmagi')])
            check.assertFalse(pending['frozen'])

            calls.clear()
            end(p,lambda verb,unit,machine: (calls.append((verb,unit,machine)),(True,''))[1])
            check.assertEqual(calls,[('thaw','rm-review','Archmagi')])
            check.assertFalse(W.read(p)['frozen'])
            calls.clear();end(p,lambda *a: (calls.append(a),(True,''))[1])
            check.assertEqual(calls,[])  # no frozen record: no thaw is sent



def t_dec10_judge_precedes_later_reviews():
    """dec10_judge_precedes_later_reviews: a staged game's judge wins before each later independent review."""
    fixture=json.loads(Replay.FIXTURE.read_text())
    result=Replay.replay(fixture,fixture['proposal'])
    check.assertTrue(result['acceptance'],result)

def t_facts_decide_class():
    """facts_decide_class: dependency evidence outranks provider, lane and the job's title."""
    for cls in 'ABCDE':
        for provider in ('claude','codex','gemini'):
            o=offer(cls,cls);o['provider_order']=provider
            check.assertEqual(W.rank(o,snap())['rank'],cls)
    live=snap();live['runs']=[dict(unit='driver',mod='GimmeSomeSlack',builder=True)]
    j=dict(item='look',kind='judge',mod='GimmeSomeSlack')
    check.assertEqual(W.rank(W.project(j,live),live)['rank'],'A')
    live['readiness_blocks']={'FlowWorks':['repair'],'GimmeSomeSlack':['repair']}
    b=W.project(dict(item='repair',kind='repair'),live)
    check.assertEqual(W.rank(b,live)['rank'],'B')
    check.assertEqual(len(b['impact']['blocked_mods']),2)
    d=W.project(dict(j,work='design',stage='coverage'),live)
    check.assertEqual(W.rank(d,live)['rank'],'D')
    r=W.project(dict(item='scan',kind='review',is_review=True),live)
    check.assertEqual(W.rank(r,live)['rank'],'E')

def t_unread_is_c():
    """unread_is_c: partial facts do not silently grant independent-review priority or freeze eligibility."""
    for cls in 'ABCDE':
        o=offer(cls,cls);o['impact']['unread']=['readiness page refused']
        r=W.rank(o,snap());check.assertEqual(r['rank'],'C');check.assertIn('readiness page refused',r['rank_why'])
    check.assertEqual(W.rank({'item':'read','read_only':True},snap())['rank'],'C')
    s=snap();s['readiness_blocks']=None
    check.assertEqual(W.rank(W.project(dict(item='scan',is_review=True),s),s)['rank'],'C')

def t_fresh_read_inherits_fix():
    """fresh_read_inherits_fix: a close-gating read carries its fix's dependencies, never an independent scan label."""
    for cls in 'ABCDE':
        r=dict(item='close',kind='fresh_reader',fix_kind='repair',fix_impact=offer(cls,cls)['impact'])
        got=W.rank(r,snap());check.assertEqual(got['rank'],cls);check.assertEqual(got['rank_kind'],'repair')
    live=snap();live['runs']=[dict(unit='driver',mod='FlowWorks',builder=True)]
    r=W.project(dict(item='close',kind='fresh_reader',mod='FlowWorks'),live)
    check.assertEqual(W.rank(r,live)['rank'],'A')

def t_one_order_all_lanes():
    """one_order_all_lanes: rank, kind, remaining stages and first wait win across lane timer arrival orders."""
    jobs=[offer('review','E'),offer('design','D'),offer('build','C'),offer('repair','B'),offer('judge','A')]
    s=snap(offers=jobs)
    check.assertEqual([r['item'] for r in R.plan(s)],['judge','repair','build','design','review'])
    jobs=[offer('old','C','build',first_at=0),offer('near','C','build',first_at=9),offer('judge','C','judge',first_at=99)]
    jobs[0]['impact']['stages_left']=5;jobs[1]['impact']['stages_left']=1
    check.assertEqual([r['item'] for r in R.plan(snap(offers=jobs))],['judge','near','old'])
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json';loaded=snap(load=25)
        W.admit([offer('look','A')],loaded,route,P,path=path,effect=lambda *a:(True,''))
        loaded=snap(at=1200,load=25)
        W.admit([offer('look','A')],loaded,route,P,path=path,effect=lambda *a:(True,''))
        row=W.read(path)['waiting']['look'];check.assertEqual(row['first_at'],1000);check.assertEqual(row['load_since'],1000)
        loaded=snap(at=1400,load=10)
        got=W.admit([offer('later','E')],loaded,route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(got['provider']);check.assertIn('look',got['why'])
    # A judge behind an account leave line reserves no room on a different open provider.
    j=offer('j','A');j['provider_order']='codex'
    s=snap(offers=[offer('e','E'),j]);s['accounts']['codex']['left']=0
    check.assertIsNotNone(next(r for r in R.plan(s) if r['item']=='e')['provider'])

def t_lower_lines_are_stored():
    """lower_lines_are_stored: the unset proposed numbers cannot enable the rule; changing a stored share changes admission."""
    import control_settings as CS
    import control as C
    with TemporaryDirectory() as t:
        db=str(Path(t)/'control.db');C.init(db);CS.seed_fixture_store(db,steps=['router-waiting-starts'])
        check.assertFalse(CS.setting('router.waiting_starts',p=db))
        check.assertIsNone(CS.setting('router.start_share_c',p=db))
        with check.assertRaises(C.Refused): CS.set_values({'router.waiting_starts':True},'test unset values',p=db)
        vals=dict(zip(W.KEYS,(True,.8,.6,.4,300)))
        CS.set_values(vals,'offline measured proposal',p=db)
        check.assertEqual(CS.setting('router.start_share_d',p=db),.6)
        with check.assertRaises(C.Refused): CS.set_values({'router.start_share_e':.9},'invalid order',p=db)
    for cls in 'AB':
        o=offer(cls,cls)
        check.assertIsNotNone(R.plan(snap(load=17.4,offers=[o]))[0]['provider'])
        check.assertIsNone(R.plan(snap(load=17.5,offers=[o]))[0]['provider'])
    for cls in 'CDE':
        o=offer(cls,cls); share=P[cls.lower()+'_share']
        check.assertIsNotNone(R.plan(snap(load=17.5*share-.01,offers=[o]))[0]['provider'])
        check.assertIsNone(R.plan(snap(load=17.5*share,offers=[o]))[0]['provider'])
    s=snap(load=12,offers=[offer('b','C')]);check.assertIsNotNone(R.plan(s)[0]['provider'])
    s['waiting_policy']=dict(P,c_share=.65);check.assertIsNone(R.plan(s)[0]['provider'])

def t_all_existing_stops_bind():
    """all_existing_stops_bind: ranking never passes machine/account lines, disk floor, holds, stops, pins or lane caps."""
    for cls in 'ABCDE':
        for provider in ('claude','codex','gemini'):
            req=offer('job',cls);req['provider_order']=provider
            for brake in ('load','unread_load','account','disk','slot','hold','stop','pin'):
                with check.subTest(cls=cls,provider=provider,brake=brake):
                    s=snap();host=s['machines']['Archmagi'];holds={};stops={}
                    if brake=='load': host.update(load=17.5,load_open=False,gemini_why='machine load')
                    if brake=='unread_load': host['load']=None
                    if brake=='account':
                        for a in s['accounts'].values(): a['left']=a['line']
                    if brake=='disk': host.update(disk_open=False,disk_why='disk floor')
                    if brake=='slot':
                        host.update(free_slots=0,gemini_why='Gemini slots full');s['lanes']['Codex']['slots']={'build':0,'review':0}
                    r=dict(req,mod='FlowWorks',**({'work':'design'} if cls=='D' else {}))
                    if brake=='hold': holds={'FlowWorks':'user hold'}
                    if brake=='stop': stops='pipe stop'
                    if brake=='pin': r['pins']={'machine':'absent'}
                    with TemporaryDirectory() as t, patch.dict(os.environ,{'RM_WAITING_STARTS_STATE':str(Path(t)/'wait.json')}):
                        got=R.route_start(r,snapshot=s,binds=True,holds=holds,stops=stops,game_lock={})
                    check.assertIsNone(got.get('provider'),got)

def t_freeze_only_e():
    """freeze_only_e: freeze class E on the loaded machine, including Gemini/Codex cgroups, after the stored wait only."""
    s=W.empty();s['waiting']['judge']=dict(offer('judge','A'),**W.rank(offer('judge','A'),{}),load_wait_machines=['Archmagi'],load_since=1000)
    for cls in 'ABCDE':
        s['running'][cls]=dict(W.rank(offer(cls,cls),{}),machine='Archmagi')
    s['running']['other']=dict(s['running']['E'],machine='SteveDesktop')
    # A close-gating fresh read of an E fix is never frozen as a review.
    s['running']['reader']=dict(s['running']['E'],rank_kind='repair')
    calls=[];effect=lambda *a:(calls.append(a) or True,'ok')
    W.maintain(s,snap(at=1300,load=25),P,effect);check.assertEqual(calls,[])
    W.maintain(s,snap(at=1301,load=25),P,effect)
    check.assertEqual(calls,[('freeze','E','Archmagi')])
    # A real operation is exactly systemctl --user freeze UNIT, including remote routing when needed.
    from types import SimpleNamespace
    with patch('machine_route.this_machine',return_value='Archmagi'),patch.object(W.subprocess,'run',return_value=SimpleNamespace(returncode=0,stdout='',stderr='')) as run:
        W.systemctl('freeze','rm-gemini-review.service','Archmagi');check.assertEqual(run.call_args.args[0],['systemctl','--user','freeze','rm-gemini-review.service'])
        W.systemctl('thaw','rm-codex-review.service','Archmagi');check.assertEqual(run.call_args.args[0],['systemctl','--user','thaw','rm-codex-review.service'])

def t_thaw_when_room_returns():
    """thaw_when_room_returns: only an owned freeze thaws below E's line with no waiting A/B; failed operations retry."""
    s=W.empty();s['running']['review']=dict(machine='Archmagi',rank='E',rank_kind='review');s['frozen']['review']={'at':1000}
    s['waiting']['judge']=dict(offer('judge','A'),rank='A')
    calls=[];effect=lambda *a:(calls.append(a) or True,'ok')
    W.maintain(s,snap(load=1),P,effect);check.assertEqual(calls,[])
    s['waiting'].clear();W.maintain(s,snap(load=7),P,effect);check.assertEqual(calls,[])
    W.maintain(s,snap(load=6),P,lambda *a:(False,'busy'));check.assertIn('review',s['frozen'])
    W.maintain(s,snap(load=6),P,effect);check.assertEqual(calls,[('thaw','review','Archmagi')]);check.assertFalse(s['frozen'])
    check.assertEqual([(e['verb'],e['unit'],e['ok'],e['why']) for e in s['events']],
                      [('thaw','review',False,'busy'),('thaw','review',True,'ok')])

def t_freeze_end_is_system_failure():
    """freeze_end_is_system_failure: a timed-out Gemini/Codex frozen review gets a new attempt without a retry or trial."""
    import route_journal as RJ
    import failure_class as FC
    import run_void as RV
    for provider in ('gemini','codex'):
        with TemporaryDirectory() as t:
            p=Path(t)/'waiting.json';s=W.empty();s['frozen']['rm-review']={'at':1000};W.save(s,p)
            rec=dict(unit='rm-review',state='sent',attempt='old',request={'provider':provider},voids=2,whole=True)
            cst={'items':{'job':rec}};files=[]
            with patch.object(RJ,'safe_record_end') as journal:
                check.assertTrue(W.restart_frozen(cst,'job',rec,dict(outcome='hang guard'),{},1200,path=p,files=lambda *a:files.append(a)))
            new=cst['items']['job'];check.assertNotIn('attempt',new);check.assertEqual(new['voids'],2);check.assertEqual(new['state'],'queued')
            check.assertEqual(journal.call_args.kwargs['outcome'],RJ.OUTCOME_KILLED_SYSTEM)
            with patch.object(W,'freeze_cause',return_value='system failure during review freeze'):
                reading=FC.of_run(dict(unit='rm-review',status='finished',result='exit-code/1'))
                check.assertFalse(reading.counts)
            check.assertFalse(W.read(p)['frozen']);check.assertTrue(files)
            # A provider timeout reported after thaw still belongs to the freeze, not to the job's work.
            state=W.empty();state['exposed']={'rm-review':{'at':1000,'thawed_at':1100}};W.save(state,p)
            check.assertIn('review freeze',W.freeze_cause('rm-review',ended_at=1050,path=p))
            W.journal_end('rm-review',False,ended_at=1050,path=p)
            check.assertIn('review freeze',W.freeze_cause('rm-review',path=p))
    # reconcile_routed must wire waiting_starts.restart_frozen without NameError and honor fx["routed_files"].
    import codex_lane as CL
    with TemporaryDirectory() as t:
        p = Path(t) / 'waiting.json'
        job = Path(t) / 'job'
        job.mkdir()
        (job / 'result.json').write_text(json.dumps({'outcome': 'hang guard'}), encoding='utf-8')
        s = W.empty()
        s['frozen']['rm-review'] = {'at': 1000}
        W.save(s, p)
        rec = dict(unit='rm-review', state='sent', attempt='old', job=str(job),
                   request={'provider': 'gemini', 'paths': ['src/a.py']}, voids=2, whole=True)
        cst = {'items': {'job': rec}}
        files = []
        fx = {'whole_unit_end': lambda _u: {'ended_at': 1150}, 'routed_files': lambda *a: files.append(a)}
        with (patch.dict(os.environ, {'RM_WAITING_STARTS_STATE': str(p)}),
              patch.object(W, 'systemctl', return_value=(True, 'ok')),
              patch.object(RJ, 'safe_record_end') as journal):
            CL.reconcile_routed(cst, 'job', 1200, fx, alive=lambda _u: False)
        new = cst['items']['job']
        check.assertEqual(new['state'], 'queued')
        check.assertTrue(new.get('system_failure'))
        check.assertNotIn('attempt', new)
        check.assertEqual(files, [('job', ['src/a.py'], False)])
        check.assertEqual(journal.call_args.kwargs['outcome'], RJ.OUTCOME_KILLED_SYSTEM)
        check.assertFalse(W.read(p)['frozen'])

def t_failure_after_thaw_counts_normally():
    unit = 'rm-review'
    state = W.empty()
    state['running'][unit] = dict(machine='Archmagi', rank='E', rank_kind='review')
    state['waiting']['judge'] = dict(offer('judge', 'A'), rank='A',
                                    load_since=600, load_wait_machines=['Archmagi'])
    effect = lambda *args: (True, 'ok')
    W.maintain(state, snap(at=1000, load=25), P, effect)
    state['waiting'].clear()
    W.maintain(state, snap(at=1100, load=1), P, effect)
    with TemporaryDirectory() as t:
        path = Path(t) / 'waiting.json'
        W.save(state, path)
        rec = dict(unit=unit, request={})
        result = dict(outcome='failed')
        with patch('route_journal.safe_record_end') as journal:
            check.assertFalse(W.restart_frozen({'items': {}}, 'job', rec, result,
                                               {'ended_at': 1600}, 1700, path=path))
            journal.assert_not_called()
            cst = {'items': {'job': rec}}
            check.assertTrue(W.restart_frozen(cst, 'job', rec, result,
                                              {'ended_at': 1050}, 1700, path=path))
            check.assertIn('review freeze', journal.call_args.kwargs['cause'])


def t_replay_freezes_only_after_observed_start():
    review = dict(offer('rm-late-review'), at=1000, observed_start=1300, machine='Archmagi')
    missing = dict(review, item='rm-unobserved-review', observed_start=None)
    wait = datetime.fromtimestamp(800, timezone.utc)
    load = dict(machine='Archmagi', load=25, line=17.5)
    fixture = dict(judge='judge', requests=[review, missing],
                   judge_refusals=[dict(at=wait.isoformat(), why='load average')],
                   loads=[dict(load, at=wait.timestamp() + n)
                          for n in (0, 400, 600)])
    diagnostic = Replay.freeze_replay(fixture, P)
    check.assertEqual([(e['unit'], e['at']) for e in diagnostic['events']], [('rm-late-review', 1300)])
    check.assertEqual(diagnostic['missing_observed_starts'], ['rm-unobserved-review'])


def t_journal_preserves_success_alias_after_freeze():
    import route_journal as RJ
    with TemporaryDirectory() as t:
        path = Path(t) / 'waiting.json'
        journal_path = str(Path(t) / 'routes.jsonl')
        unit = 'rm-review'
        state = W.empty()
        state['frozen'][unit] = {'at': 1000}
        W.save(state, path)
        with (patch.dict(os.environ, {'RM_WAITING_STARTS_STATE': str(path)}),
              patch.object(W, 'systemctl', return_value=(True, 'ok')),
              patch.object(W, 'policy', return_value=P)):
            RJ.record_start(job='job', unit=unit, now=900, path=journal_path)
            row = RJ.record_end(job='job', unit=unit, outcome='done', now=1050, path=journal_path)
            check.assertEqual(row['outcome'], RJ.OUTCOME_LANDED_FIRST)
            check.assertIsNone(W.freeze_cause(unit, path=path))


def t_detached_own_answer_counts_after_freeze():
    import run_void as RV
    unit = 'rm-review'
    with TemporaryDirectory() as t:
        path = Path(t) / 'waiting.json'
        state = W.empty()
        state['exposed'] = {unit: {'at': 1000, 'thawed_at': 1100}}
        W.save(state, path)
        rec = dict(unit=unit, status='finished', result='unknown (- -)', ended=1050)
        book = dict(launches=[dict(unit=unit, at=900)])
        with patch.dict(os.environ, {'RM_WAITING_STARTS_STATE': str(path)}):
            RV.sync_system({'mods': {'Mod': book}}, lambda _: rec, now=1700)
        check.assertEqual(book['launches'], [dict(unit=unit, at=900)])
        check.assertEqual(book['void_seen'][unit], 'counted')
        check.assertEqual(RV.faults(book), 0)


def t_oldest_design_and_review_shown():
    """oldest_design_and_review_shown: status includes each oldest wait's age and reason with no age promotion."""
    s=W.empty()
    for item,cls,at in [('old-design','D',100),('new-design','D',500),('old-review','E',0)]:
        s['waiting'][item]=dict(offer(item,cls),rank=cls,first_at=at,why='machine load > start line')
    line=W.status_line(now=1000,state=s)
    check.assertIn('old-design, 15.0 min',line);check.assertIn('old-review, 16.7 min',line);check.assertIn('machine load > start line',line)
    import maturation_now as MN
    # Exercise the actual Markdown and HTML page integration using the existing page fixture.
    with TemporaryDirectory() as t:
        data=MN.gather(t,live=False);data['waiting_starts_line']=line
        md,html=MN.build(data,datetime.fromtimestamp(1000,timezone.utc))
        check.assertIn('old-design',md);check.assertIn('old-review',html);check.assertIn('machine load',html)
    with patch.object(W,'read',side_effect=PermissionError('queue refused')):
        check.assertIn('COULD NOT LOOK: queue refused',W.status_line())

def t_switch_off_is_unchanged():
    """switch_off_is_unchanged: the off planner keeps lane order and old load admission; pure plans cause no freezes."""
    jobs=[offer('e','E'),offer('a','A')];s=snap(load=10,offers=jobs);s['waiting_policy']={'enabled':False}
    with patch.object(W,'systemctl',side_effect=AssertionError('effect from pure plan')):
        rows=R.plan(s)
    check.assertEqual([r['item'] for r in rows],['e','a']);check.assertTrue(all(r['provider'] for r in rows))
    check.assertTrue(all('rank' not in r for r in rows))
    with TemporaryDirectory() as t:
        p=Path(t)/'wait.json';state=W.empty();state['running']['review']=dict(machine='Archmagi',rank='E',rank_kind='review');state['frozen']['review']={'at':0};W.save(state,p)
        calls=[];W.admit([],s,route,dict(enabled=False),path=p,effect=lambda *a:(calls.append(a) or True,'ok'))
        check.assertEqual(calls,[('thaw','review','Archmagi')])

def t_keeper_asks_the_router():
    """one_order_all_lanes: the previously independent Gemini keeper now waits at the same router door."""
    import outside_reviewer_keeper as K
    from types import SimpleNamespace
    def runner(args,**kw):
        return SimpleNamespace(returncode=0,stdout='',stderr='')
    with TemporaryDirectory() as t,patch.object(K,'plan',return_value=dict(at=1000,action='start',unit='rm-review',why='idle',healthy=True)):
        launch=[]
        rc,rec=K.tick(apply=True,state_dir=t,fx=dict(waiting_policy=P,items={},runner=runner,route=lambda req:dict(provider=None,why='class A judge waiting'),launch=lambda *a:launch.append(a)),now=1000)
        check.assertEqual(launch,[]);check.assertEqual(rec['status'],'waiting');check.assertEqual(rc,0)

def t_designer_and_coverage_ask():
    import role_launch as RL
    import coverage_judge as CJ
    with patch.object(W,'policy',return_value=P),patch.object(R,'route_start',return_value={'provider':None,'why':'waiting class A'}) as start:
        role=dict(name='Designer',concept='design/concepts/Cauldron',model='opus')
        check.assertIsNone(RL.waiting_route(role)['provider'])
        req=start.call_args.args[0];check.assertEqual((req['kind'],req['work']),('design','design'))
        check.assertIsNone(CJ.waiting_route('design/concepts/Cauldron')['provider'])
        req=start.call_args.args[0];check.assertEqual((req['kind'],req['stage']),('judge','coverage'))
        check.assertEqual(W.rank(W.project(req,snap()),snap())['rank'],'D')
    with patch.object(CJ,'waiting_route',return_value={'provider':None,'why':'class A waits'}),patch.object(CJ,'default_runner',side_effect=AssertionError('started despite wait')):
        reader=CJ.llm_reader('design/concepts/Cauldron','.', 'coverage-unit',charge=False)
        check.assertIsNone(reader([]))
        # a router wait is a system cause, never the reader's silence: refusals-20261210095213 (calibration FAILED on it)
        check.assertIn('class A waits',getattr(reader,'dead','') or '')
    bundle=R.merge_bundle_offer('pipeline',[offer('e','E'),offer('a','A')])
    check.assertEqual(W.rank(W.project(bundle,snap()),snap())['rank'],'A')


def t_review_with_a_close_gate_is_not_e():
    import outside_reviewer_keeper as K
    import fresh_reader as FR
    from types import SimpleNamespace
    captured=[]
    with TemporaryDirectory() as t,patch.object(K,'plan',return_value=dict(at=1000,action='start',unit='rm-review',why='idle',healthy=True)):
        items={'READ_FIX':dict(state='ready',title=FR.title('a'*40,['src/RimMandrake/rimflow/work_router.py'],'maker'))}
        K.tick(apply=True,state_dir=t,fx=dict(waiting_policy=P,items=items,
            route=lambda req:(captured.append(req) or dict(provider=None,why='load'))),now=1000)
    check.assertFalse(captured[0].get('independent_review'),captured[0])
    check.assertEqual(captured[0]['kind'],'fresh_reader')



def t_current_synchronous_offer_survives_ledger_prune():
    """A fresh read is a generated request, not an open ledger ticket; stale waits still disappear."""
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        s=snap(load=25)
        stale=offer('RIMMANDRAKE_STALE_REVIEW_ONE','E')
        W.admit([stale],s,route,P,path=path,effect=lambda *a:(True,''))
        current=offer('RIMMANDRAKE_READ_FIX_1234567890_WITH_FRESH_EYES','A','fresh_reader')
        s=snap(at=1100,load=1);s['open_items']=set()
        with patch.dict(os.environ,{'RM_WAITING_STARTS_STATE':str(path)}):
            got=R.route_start(current,snapshot=s,binds=True,holds={},stops={},game_lock={})
        check.assertEqual(got['item'],current['item'])
        check.assertIsNotNone(got['provider'],got)
        check.assertNotIn(stale['item'],W.read(path)['waiting'])
        s=snap(at=1200,load=25);s['open_items']=set()
        with patch.dict(os.environ,{'RM_WAITING_STARTS_STATE':str(path)}):
            waiting=R.route_start(current,snapshot=s,binds=True,holds={},stops={},game_lock={})
        check.assertIsNone(waiting['provider'])
        check.assertIn('load',waiting['why'].lower())


def t_unread_freeze_state_names_system_failure():
    """An unread freeze record is a system failure, never proof that a failed review spent a trial."""
    with patch.object(W,'read',side_effect=ValueError('corrupt fixture state')):
        cause=W.freeze_cause('review',ended_at=1100,path='unused')
    check.assertIsInstance(cause,str)
    check.assertIn('system failure',cause)
    check.assertIn('could not be read',cause)
    check.assertIn('corrupt fixture state',cause)

def _visit(version='0.1.0',**kw):
    return dict(item='mod:Pyrelands:'+version,kind='mod_stage',mod='Pyrelands',stage='in_game',version=version,
                needs='bridge',provider_order='claude',pins={'machine':'Archmagi'},**kw)

def _live(s,mod='Pyrelands'):
    s['runs']=[dict(unit='visit',mod=mod,builder=True)];return s

def t_mod_stage_with_live_run_holds_no_slot():
    """mod_stage_with_live_run_holds_no_slot: a mod-stage waiter whose mod already has a live run reserves nothing and is dropped."""
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        got=W.admit([_visit()],_live(snap(load=25)),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(got['provider']);check.assertEqual(got['rank'],'A')
        # Its caller never returns: the visit it asked for is now the live run. Room is open again.
        later=W.admit([offer('later','E')],_live(snap(at=1100,load=1)),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNotNone(later['provider'],later)
        check.assertNotIn('mod:Pyrelands:0.1.0',W.read(path)['waiting'])

def t_mod_stage_waiter_carries_current_version():
    """mod_stage_waiter_carries_current_version: a new request for the same mod and stage replaces the old version's waiter."""
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        W.admit([_visit('0.1.0')],snap(load=25),route,P,path=path,effect=lambda *a:(True,''))
        W.admit([_visit('0.3.0')],snap(at=1100,load=25),route,P,path=path,effect=lambda *a:(True,''))
        check.assertEqual(sorted(W.read(path)['waiting']),['mod:Pyrelands:0.3.0'])

def t_true_waiter_still_reserves_room():
    """true_waiter_still_reserves_room: a waiter behind another start stays and keeps the start order; a mod-stage waiter that nobody asked for is dropped after the one reading that saw room."""
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        W.admit([_visit()],snap(load=25),route,P,path=path,effect=lambda *a:(True,''))
        W.admit([offer('look','A')],snap(at=1050,load=25),route,P,path=path,effect=lambda *a:(True,''))
        later=W.admit([offer('later','E')],snap(at=1100,load=1),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(later['provider']);check.assertIn('look',later['why'])
        check.assertIn('look',W.read(path)['waiting'])  # a waiter of another kind is never dropped by this rule
        check.assertIn('mod:Pyrelands:0.1.0',W.read(path)['waiting'])  # it still waits behind class A 'look': a true wait
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        W.admit([_visit()],snap(load=25),route,P,path=path,effect=lambda *a:(True,''))
        later=W.admit([offer('later','E')],snap(at=1100,load=1),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(later['provider']);check.assertIn('mod:Pyrelands:0.1.0',later['why'])
        check.assertNotIn('mod:Pyrelands:0.1.0',W.read(path)['waiting'])
        later=W.admit([offer('later','E')],snap(at=1160,load=1),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNotNone(later['provider'],later)

def _blind(mod='Ignition'):
    return dict(item='judge:%s:blind_round'%mod,kind='judge',mod=mod,stage='blind_challenge',needs='offline',
                blind_judge=True,provider_order='claude',pins={'machine':'Archmagi'})

def t_blind_look_waiter_nobody_asks_holds_no_slot():
    """blind_look_waiter_nobody_asks_holds_no_slot: a blind-round look waiter that no caller asks for in this reading reserves the one reading that sees room, then is dropped; a waiter of another judge kind stays."""
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        asked=snap(load=25);asked['runs']=[]
        got=W.admit([_blind()],asked,route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(got['provider'])
        # The dispatch tick no longer reaches the look (its mod's certificate was stale): nobody asks again. Room is open.
        later=W.admit([offer('later','E')],snap(at=1100,load=1),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNone(later['provider']);check.assertIn('judge:Ignition:blind_round',later['why'])
        check.assertNotIn('judge:Ignition:blind_round',W.read(path)['waiting'])
        later=W.admit([offer('later','E')],snap(at=1160,load=1),route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNotNone(later['provider'],later)
    with TemporaryDirectory() as t:     # the caller that does come back for its look is still routed, and keeps its order
        path=Path(t)/'wait.json'
        asked=snap(load=25);asked['runs']=[]
        W.admit([_blind()],asked,route,P,path=path,effect=lambda *a:(True,''))
        room=snap(at=1100,load=1);room['runs']=[]
        got=W.admit([_blind()],room,route,P,path=path,effect=lambda *a:(True,''))[0]
        check.assertIsNotNone(got['provider'],got)
    with TemporaryDirectory() as t:     # a judge waiter with no stage (a live-game look, a code-fix look) is left alone
        path=Path(t)/'wait.json'
        other=dict(_blind(),item='judge:Ignition:code_fix',stage=None)
        W.admit([other],snap(load=25),route,P,path=path,effect=lambda *a:(True,''))
        W.admit([offer('later','E')],snap(at=1100,load=1),route,P,path=path,effect=lambda *a:(True,''))
        check.assertIn('judge:Ignition:code_fix',W.read(path)['waiting'])

def t_a_refusal_that_no_wait_ends_is_told_once():
    """A refusal no wait ends is written to the Conductor log once per ticket and reason; a log that fails keeps the wait."""
    res=[dict(job='graphics',provider='codex',evidence='Owner ruling 2026-12-07: only Codex makes graphics',date='2026-12-07')]
    rroute=lambda o,s: R._route_offer(o,s,marks=[],reservations=res)
    told=[]
    pic=offer('PIC','C',art=True,picture=False)   # a graphics ticket ordered to Claude: refused against the reservation
    with TemporaryDirectory() as t:
        path=Path(t)/'wait.json'
        for at in (1000,1060,1120):
            out=W.admit([pic],snap(at=at),rroute,P,path=path,effect=lambda *a:(True,''),tell=lambda text,now:told.append((text,now)))[0]
            check.assertIsNone(out['provider']);check.assertIn('refused: ordered to claude',out['why'])
        check.assertEqual(len(told),1,told)                      # three ticks, one line
        check.assertIn('PIC',told[0][0]);check.assertIn('reservation graphics -> codex',told[0][0])
        check.assertIn('PIC',W.read(path)['waiting'])            # still listed: the wait is not dropped
    with TemporaryDirectory() as t:                              # a log that cannot be written: the list goes on, the next tick tries again
        path=Path(t)/'wait.json'
        def broken(text,now): raise OSError('log is read-only')
        out=W.admit([pic],snap(at=1000),rroute,P,path=path,effect=lambda *a:(True,''),tell=broken)[0]
        check.assertIsNone(out['provider'])
        check.assertIn('read-only',W.read(path)['waiting']['PIC']['refusal_tell_error'])
        W.admit([pic],snap(at=1060),rroute,P,path=path,effect=lambda *a:(True,''),tell=lambda text,now:told.append((text,now)))
        check.assertEqual(len(told),2,told)
    with TemporaryDirectory() as t:                              # an ordinary wait is never told
        path=Path(t)/'wait.json'
        W.admit([offer('plain','C')],snap(at=1000),route,P,path=path,effect=lambda *a:(True,''),tell=lambda text,now:told.append((text,now)))
        check.assertEqual(len(told),2,told)

def t_switch_off_writes_nothing_without_a_freeze():
    """switch_off_writes_nothing_without_a_freeze: with the rule off and no frozen unit, an applying admission has
    nothing to thaw, so it takes no lock and writes no state. Measured 2026-12-16 on the live Archmagi copy
    (65,871 bytes, rule off, frozen empty): each call rewrote the whole file once (1.0 write, ~1 ms) for an equal
    content. The plan also projects each offer once (it was twice)."""
    with TemporaryDirectory() as t:
        p=Path(t)/'wait.json';state=W.empty();state['running']['review']=dict(machine='Archmagi',rank='E');W.save(state,p)
        before=p.read_bytes();saves=[]
        with patch.object(W,'save',side_effect=lambda *a,**k: saves.append(a)):
            rows=W.admit([offer('e','E')],snap(),route,dict(enabled=False),path=p,effect=lambda *a:(_ for _ in ()).throw(AssertionError(a)))
        check.assertEqual(saves,[]);check.assertEqual(p.read_bytes(),before);check.assertTrue(rows[0]['provider'])
        check.assertFalse(Path(t,'wait.lock').exists())
    jobs=[offer('e','E'),offer('a','A'),offer('d','D')];calls=[];orig=W.project
    with patch.object(W,'project',side_effect=lambda o,s:(calls.append(o['item']),orig(o,s))[1]):
        rows=W.plan(jobs,snap(offers=jobs),route,P)
    check.assertEqual(sorted(calls),['a','d','e']);check.assertEqual([r['item'] for r in rows],['a','d','e'])


def main():
    t_dec10_judge_precedes_later_reviews()
    t_facts_decide_class()
    t_unread_freeze_state_names_system_failure()
    t_unread_is_c()
    t_fresh_read_inherits_fix()
    t_one_order_all_lanes()
    t_current_synchronous_offer_survives_ledger_prune()
    t_lower_lines_are_stored()
    t_all_existing_stops_bind()
    t_freeze_only_e()
    t_thaw_when_room_returns()
    t_freeze_end_is_system_failure()
    t_failure_after_thaw_counts_normally()
    t_replay_freezes_only_after_observed_start()
    t_journal_preserves_success_alias_after_freeze()
    t_detached_own_answer_counts_after_freeze()
    t_oldest_design_and_review_shown()
    t_switch_off_is_unchanged()
    t_keeper_asks_the_router()
    t_designer_and_coverage_ask()
    t_review_with_a_close_gate_is_not_e()
    t_mod_stage_with_live_run_holds_no_slot()
    t_mod_stage_waiter_carries_current_version()
    t_true_waiter_still_reserves_room()
    t_blind_look_waiter_nobody_asks_holds_no_slot()
    t_a_refusal_that_no_wait_ends_is_told_once()
    t_end_of_a_frozen_run_thaws_its_unit()
    t_a_unit_that_is_gone_holds_no_freeze_record()
    t_switch_off_writes_nothing_without_a_freeze()
    print('PASS: '+str(29))
    return 0


if __name__=='__main__': raise SystemExit(main())
