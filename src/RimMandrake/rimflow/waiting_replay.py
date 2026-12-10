#!/usr/bin/env python3
"""Replay waiting-start ordering against the recorded Dec 9/10 machine readings, with no live effects."""
from datetime import datetime
import json
from pathlib import Path
import work_router as R

FIXTURE = Path(__file__).resolve().parents[3] / 'design/specs/2026-12-10-who-starts-next/dec9-dec10.json'


def snapshot(at, reading, offers, policy):
    host = dict(live_account='fixture',free_slots=100,gate=True,load=reading['load'],
                load_line=reading['line'],load_open=reading['load'] < reading['line'],
                load_why='recorded machine load',gemini_account='agy')
    return dict(at=at, machines={reading['machine']:host},accounts={
        'fixture':dict(left=100,line=0,stale=False,session={},state="MEASURED"),
        'agy':dict(left=100,line=0,stale=False,session={},state="MEASURED"),
        'codex':dict(left=100,line=0,stale=False,session={},state="MEASURED")},
        lanes={'Codex':{'slots':{'build':100,'review':100}}},offers=offers,runs=[],
        reservations=[],gemini_first=False,route_marks=[],waiting_policy=policy,waiting=[])


def replay(fixture, policy=None):
    """One machine admission per observed reading; lane-timer order puts reviews before synchronous look retries.

    This is the old independent-offer race when the rule is off. The enabled production planner must change it.
    Fixed account room isolates the rank rule: the fixture cannot prove past account admission or simulated throughput.
    """
    requests=fixture['requests']; pending={}; started={}; arrivals=iter(requests); nxt=next(arrivals,None)
    for reading in fixture['loads']:
        at=reading['at']
        while nxt and nxt['at'] <= at:
            pending[nxt['item']]=nxt; nxt=next(arrivals,None)
        machine=reading['machine']
        offers=[]
        for req in pending.values():
            if req['machine'] != machine: continue
            offers.append(dict(req,first_at=req['at'],pins={'machine':machine},
                               provider_order=req['provider'],model=None,needs='offline'))
        # Existing timer order is deliberately adversarial: a review's timer ticks before the judge retries.
        offers.sort(key=lambda o:(o['kind']!='review',o['at'],o['item']))
        for row in R.plan(snapshot(at,reading,offers,policy or {'enabled':False})):
            if row.get('provider'):
                started[row['item']]=dict(at=at,rank=row.get('rank'),machine=machine,why=row['why'])
                pending.pop(row['item'],None)
                break
    judge=fixture['judge']; jt=started.get(judge,{}).get('at'); reqs={r['item']:r for r in requests}
    later=[r for r in requests if r['kind']=='review' and r['at']>reqs[judge]['at']]
    overtook=[r['item'] for r in later if r['item'] in started and (jt is None or started[r['item']]['at']<=jt)]
    observed = [r for r in later if r.get('observed_start') is not None]
    return dict(schema='waiting-starts/1',window=fixture['window'],judge=judge,judge_start=jt,
                judge_wait_s=None if jt is None else jt-reqs[judge]['at'],acceptance=jt is not None and not overtook,
                reviews_overtaking=overtook,reviews_postponed=sum(r['item'] not in started or started[r['item']]['at']>r['observed_start'] for r in observed),
                started=started,waiting=list(pending),gaps=fixture['gaps'],policy=policy,
                freeze_diagnostic=freeze_replay(fixture,policy) if policy and policy.get('enabled') else None)


def freeze_replay(fixture, policy):
    """Historical running reviews and exact judge refusals, through the real cgroup decision function.

    Diagnostic only: these are the units the rule could freeze on the observed schedule, not load relief or a
    prediction of counterfactual provider behaviour. The ordering replay has its own changed start times.
    """
    import waiting_starts as W
    events=[]
    missing_observed_starts=[]
    for r in fixture['requests']:
        if r['kind']=='review' and W.rank(r,{})['rank']=='E':
            observed_start = r.get('observed_start')
            if observed_start is None:
                missing_observed_starts.append(r['item'])
                continue
            events.append((observed_start,'start',r))
            if r.get('ended_at'): events.append((r['ended_at'],'end',r))
    for r in fixture.get('judge_refusals') or []:
        events.append((datetime.fromisoformat(r['at'].replace('Z','+00:00')).timestamp(),'wait',r))
    for r in fixture['loads']:
        if r['machine']=='Archmagi': events.append((r['at'],'load',r))
    s=W.empty(); reading=None; judge=fixture['judge']
    for at,kind,r in sorted(events,key=lambda e:(e[0],e[1])):
        if kind=='start': s['running'][r['item']]=dict(rank='E',rank_kind='review',machine='Archmagi')
        elif kind=='end': s['running'].pop(r['item'],None);s['frozen'].pop(r['item'],None)
        elif kind=='wait':
            w=s['waiting'].setdefault(judge,dict(item=judge,rank='A',pins={'machine':'Archmagi'}))
            if 'load average' in r['why']:
                w.setdefault('load_since',at);w['load_wait_machines']=['Archmagi']
            else:
                w.pop('load_since',None);w['load_wait_machines']=[]
        elif kind=='load': reading=r
        if reading:
            W.maintain(s,snapshot(at,reading,[],policy),policy,effect=lambda *a:(True,'offline recorded-schedule diagnostic'))
    return dict(label='historical schedule, no predicted load relief or provider survival',events=s['events'],
                missing_observed_starts=missing_observed_starts)


if __name__=='__main__':
    fixture=json.loads(FIXTURE.read_text())
    print(json.dumps(replay(fixture,fixture['proposal']),indent=2))
