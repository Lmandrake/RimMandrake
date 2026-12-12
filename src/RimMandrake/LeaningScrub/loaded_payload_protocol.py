"""Saved loaded-payload deciders. Native facts are inputs, never verdict labels."""
import math
from pathlib import Path
import sys
_HERE=Path(__file__).resolve().parent
for _path in (_HERE,_HERE.parent/"Utils",_HERE.parent/"Utils/modcheck"):
    if str(_path) not in sys.path:sys.path.insert(0,str(_path))


def need(value,why):
    if not value:raise ValueError(why)


def timing_faults(window,map_id):
    bad=[]
    try:
        need(window['schema']==1 and window['source']=='native_mapcomponent_timing' and window['map']==map_id,'native timing source/original map changed')
        need(window['active'] is False and window['coverage']=='ok' and window['failure'] is None and window['overflow'] is False,'native timing incomplete/degraded')
        need(type(window['ticksElapsed']) is int and 0<window['ticksElapsed']==window['tick']-window['tickFrom']<=window['declaredTicks'],'native timing clock/window missing or reversed')
        need(window['patchedMethods']==window['candidateMethods']>0 and not window['patchFailures'] and not window['foreignThreadCalls'] and not window['orphanExits'],'native timing hook coverage incomplete')
        ours=[]
        for row in window['components']:
            samples=row['samplesMs'];need(len(samples)==row['calls']>0,'native timing samples/call count disagree')
            need(all(type(x) in (int,float) and math.isfinite(x) and x>=0 for x in samples),'native timing has negative/nonfinite durations')
            need(not row['exceptions'],'production component threw during timing')
            need(math.isclose(sum(samples),row['totalMs'],rel_tol=1e-9,abs_tol=1e-9) and math.isclose(max(samples),row['maxMs'],rel_tol=1e-9,abs_tol=1e-9),'native timing sums/max differ from complete raw samples')
            if row['packageId'] in ('mandrake.rm.leaningscrub','mandrake.rm.biomes'):ours.append(row)
        need(ours and sum(r['calls'] for r in ours)>0,'actual loaded mod component work was not timed')
    except (KeyError,TypeError,ValueError,IndexError) as error:bad.append(str(error))
    return bad


def acoustic_faults(data,manifest):
    bad=[]
    try:
        need(data['map']==manifest['map'] and data['sounder']==manifest['sounder'],'actual acoustic map/sounder substituted')
        need(data['target_before']==data['target_after']==manifest['target'],'original acoustic target changed')
        need(data['before_tick']<=data['pulse_after']<=data['after_tick'] and data['pulse_after']!=data['pulse_before'],'actual native sounder never pulsed in the observed interval')
        need(data['gizmo']['label'].startswith('Sound the ground') and data['gizmo'].get('disabled') is not True and data['execute']['success'] is True,'actual player pulse command was unavailable/refused')
        fresh=[l for l in data['letters_after'] if l['id'] not in data['letters_before'] and l['label'].startswith('Sounding reading')]
        need(len(fresh)==1,'pulse did not produce exactly one new native reading letter')
        from validation import _reading_offences
        bad.extend(_reading_offences(manifest['label'],fresh[0]['text'],manifest['quiet'],manifest['targets']))
    except (KeyError,TypeError,ValueError,IndexError) as error:bad.append(str(error))
    return bad


def hatch_faults(data,manifest):
    bad=[]
    try:
        days=manifest['days'];radius=manifest['radius'];kind=manifest['pawn'];trigger=manifest['trigger']
        need(math.isfinite(days) and days>0 and math.isfinite(radius) and radius>0,'actual loaded incubation/radius unread')
        def egg(state,name):
            expected=manifest['eggs'][name];found=[e for e in state['eggs'] if e['id']==expected['id']]
            need(len(found)<=1,'duplicate original egg ID')
            if found:need(found[0]['cell']==expected['cell'] and found[0]['count']==1,'original egg moved/stacked/replaced')
            return found[0] if found else None
        def actor(state):
            matches=[p for p in state['pawns'] if p['id']==trigger and not p['dead']];need(len(matches)==1,'original native trigger pawn absent');return matches[0]
        def outputs(before,after,name):
            prior={p['id'] for p in before['pawns']};new=[p for p in after['pawns'] if p['id'] not in prior and p['kind']==kind and not p['dead']]
            need(len(new)==1,'native egg yielded zero/multiple fresh offspring IDs')
            need(max(abs(new[0]['cell'][k]-manifest['eggs'][name]['cell'][k]) for k in (0,1))<=1,'fresh offspring appeared away from original egg')
            return new[0]['id']
        for name in ('near','far','infertile','timer'):
            r=data[name];before=r['before'];after=r['after']
            need(before['map']==after['map']==manifest['map'] and 0<after['tick']-before['tick']<=7500,'native hatch map/clock changed or exceeds declared phases')
            need(egg(before,name) is not None,'original egg absent before its actual hatch/control window')
            dist=math.dist(actor(after if name=='near' else before)['cell'],manifest['eggs'][name]['cell'])
            if name in ('near','infertile','timer'):need(dist<=radius,'declared near trigger never physically stood in range')
            else:need(dist>radius,'far control trigger stood inside native radius')
            if name=='near':need(math.dist(actor(before)['cell'],manifest['eggs'][name]['cell'])>radius,'near trigger started already inside native radius')
            need(r['enabled'] is (name!='timer'),'actual proximity engine setting differs from branch')
            if name in ('far','infertile'):
                need(egg(after,name) is not None,'negative control consumed/replaced its original egg')
                prior={p['id'] for p in before['pawns']}
                spurious=[p for p in after['pawns'] if p['id'] not in prior and p['kind']==kind and not p['dead'] and max(abs(p['cell'][k]-manifest['eggs'][name]['cell'][k]) for k in (0,1))<=1]
                need(not spurious,'negative control spawned offspring near original egg')
            else:
                need(egg(after,name) is None,'actual egg did not hatch')
                child=outputs(before,after,name)
                if name=='near':
                    approach=r['approach'];need(r['goto_receipt']['success'] is True,'ordinary native approach order refused')
                    need([f['tick'] for f in approach]==list(range(before['tick']+1,after['tick']+1)),'native approach lost/duplicated actor frames')
                    cells=[actor(before)['cell']]+[f['cell'] for f in approach]
                    need(cells[-1]==actor(after)['cell'] and all(max(abs(a[k]-b[k]) for k in (0,1))<=1 for a,b in zip(cells,cells[1:])),'native trigger teleported/substituted during ordinary approach')
                    later=r['later'];need(later['map']==manifest['map'] and later['tick']-after['tick']>=300,'exactly-once hatch lacks later native interval')
                    new=[p['id'] for p in later['pawns'] if p['kind']==kind and p['id'] not in {p['id'] for p in before['pawns']} and not p['dead']]
                    need(new==[child] and egg(later,name) is None,'native hatch duplicated/lost its original newborn or restored an egg')
                else:
                    early=r['early'];e=egg(early,name);start=egg(before,name)
                    need(e is not None and not start['damaged'] and not e['damaged'],'disabled engine hatched early or egg temperature damaged')
                    ticks=early['tick']-before['tick'];need(ticks==1500,'native incubation early control interval unread')
                    expected=ticks/(days*60000);actual=e['progress']-start['progress']
                    # IEEE754 Single has24 significant binary digits; the
                    # conservative per-addition quantum is an arithmetic fact.
                    need(0<actual and abs(actual-expected)<=ticks*2**-24,'normal native incubation did not advance at the loaded duration')
                    remaining=(1-start['progress'])*days*60000;elapsed=after['tick']-before['tick']
                    allowance=elapsed*2**-24*days*60000+1
                    need(0<start['progress']<1 and abs(elapsed-remaining)<=allowance,'boundary hatch timing disagrees with measured native remaining progress')
    except (KeyError,TypeError,ValueError,IndexError) as error:bad.append(str(error))
    return bad


def visual_faults(packet,blind,art):
    bad=[]
    try:
        from validation import _visual_offences,_overhang_offences
        models=packet['manifest'];need(models,'original visual manifest absent')
        ids=[];paths=[]
        for subject in models:
            original=packet['originals'][subject];need(original['id'] and len(original['cell'])==2,'original visual identity/cell absent')
            ids.append(original['id']);captures=packet['captures'][subject]
            need(len(captures)==2,'both actual native capture scales required')
            for shot,zoom in zip(captures,(24.,11.)):
                need(shot['path'] and math.isclose(float(shot['appliedRootSize']),zoom),'native capture path/scale missing')
                paths.append(shot['path'])
        need(len(set(ids))==len(ids) and len(set(paths))==len(paths),'original subjects or native capture paths duplicate')
        bad+=_visual_offences(models,packet['textures'],blind,art)
        bad+=_overhang_offences(packet['overhang'])
    except (KeyError,TypeError,ValueError,IndexError) as error:bad.append(str(error))
    return bad


def main():
    import argparse,json
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    visual=sub.add_parser('visual')
    for field in ('input','blind','art'):visual.add_argument('--'+field,required=True,type=Path)
    args=parser.parse_args()
    packet=json.loads(args.input.read_text());blind=json.loads(args.blind.read_text());art=json.loads(args.art.read_text())
    bad=visual_faults(packet,blind,art)
    print(json.dumps(dict(outcome='FAIL' if bad else 'PASS',worst=len(bad),limit=0,cases=len(packet.get('manifest',{})),faults=bad,inputs=[str(p.resolve()) for p in (args.input,args.blind,args.art)]),sort_keys=True))
    return int(bool(bad))




def perf_faults(value):
    bad=[]
    try:
        need(value['success'] is True,'native time_perf failed')
        need(type(value['meanTickTime']) in (int,float) and math.isfinite(value['meanTickTime']) and value['meanTickTime']>=0,'native MeanTickTime absent/nonfinite')
        need(type(value['ticksThisFrame']) is int and value['ticksThisFrame']>=0 and type(value['tickRateMultiplier']) in (int,float) and math.isfinite(value['tickRateMultiplier']) and value['tickRateMultiplier']>=0,'native frame/rate counters absent/nonfinite')
        need(isinstance(value['curTimeSpeed'],str) and type(value['paused']) is bool,'native speed/pause readings absent')
    except (KeyError,TypeError,ValueError) as error:bad.append(str(error))
    return bad


def busy_work_faults(work,timing):
    bad=[]
    try:
        ids=work['original_colonists'];need(len(ids)==len(set(ids))==40,'busy timing has no forty original colonists')
        before,after=work['before'],work['after']
        need(before['ticksGame']==timing['tickFrom'] and after['ticksGame']==timing['tick'] and timing['ticksElapsed']==work['native_phase_ticks']>0,'busy raw native phase/worker clocks disagree')
        for census in (before,after):
            need(census['success'] is True and not census.get('truncated') and not census.get('readErrors'),'busy native worker census incomplete')
            rows=census['pawns'];need(len(rows)==40 and {r['id'] for r in rows}==set(ids),'busy original worker substituted/omitted/duplicated')
            need(all(r['isColonist'] is True and r['isPlayer'] is True and r['spawned'] is True and not r['dead'] and not r['downed'] and not r['inMentalState'] for r in rows),'busy original forty-colonist living composition changed')
        known={'HaulToCell','DoBill','Harvest','RM_SmotherVenomvine','RM_ExpeditionHaul','Refuel'}
        need(any((r.get('job') or {}).get('def') in known for census in (before,after) for r in census['pawns']),'raw native worker census shows no actual declared production/haul job')
        bad+=perf_faults(work['perf_before']);bad+=perf_faults(work['perf_after'])
    except (KeyError,TypeError,ValueError,IndexError) as error:bad.append(str(error))
    return bad


if __name__=='__main__':raise SystemExit(main())
