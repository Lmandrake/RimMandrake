#!/usr/bin/env python3
"""Challenge the shipped capture buffer and production-packet adapter; no game evidence."""
import copy
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import economy_capture as C
from compiled_static_api import check_static_api

HERE=Path(__file__).resolve().parent

def fixture():
    def row(identity,family,fraction=None,**meta):
        return dict(id=identity,**{'def':'OwnedDef'},family=family,count=1,owner=None,due=900 if family=='claims' else None,
                    fraction=fraction,fields=sorted(C.FIELDS.get(family,{'stackCount'})),meta=meta)
    rows=[row('Plant1:claim','claims',duration=7200000,start=10,scheduled_duration=890,proof_clock_scale=1,valid=True),row('Animal1:coat','coat',.9),
          row('Tree1:bank','bank',2),row('Arm1','arms'),
          row('Burner1:fuel','fuel',9,valid=True,segments=[dict(material='WoodLog',remaining=4,units=1,premium=False),dict(material='RM_DeadVenomvine',remaining=5,units=2,premium=True)])]
    rows[3]['count']=2;rows[3]['def']='RM_VisslerArm'
    before=dict(tick=10,map=2,objects=rows);after=copy.deepcopy(before);after['tick']=11
    after['objects'][1]['fraction']=0;after['objects'][2]['fraction']=3;after['objects'][3]['count']=1
    after['objects'][4]['fraction']=8;after['objects'][4]['meta']['segments'][0]['remaining']=3
    raw=[('accrue','Animal1:coat',-.9),('accrue','Tree1:bank',1),('consume','Arm1',1),('accrue','Burner1:fuel',-1),
         ('produce','TemporarySplit',1),('consume','TemporarySplit',1)]
    events=[dict(sequence=i+1,tick=11,kind=k,id=identity,amount=amount,owner=None,reason='actual native seam') for i,(k,identity,amount) in enumerate(raw)]
    return dict(schema=1,source='production',capture='test-capture',active=False,complete=True,failure=None,reloads=0,
                scope=dict(items='all_noncompressible_map_and_held_items',excluded_compressible_defs=['ChunkGranite']),
                required=['claims','coat','bank','arms','fuel'],before=before,after=after,events=events)

def main():
    cases=check_static_api(HERE/'Assemblies/RimMandrake.LeaningScrub.dll',
        'RimMandrake.LeaningScrub.RM_EconomyCapture',dict(Begin=1,Read=0,Stop=0))
    def check(ok,why):
        nonlocal cases
        cases+=1
        if not ok:raise AssertionError(why)
    base=fixture();check(C.evaluate(base)['outcome']=='PASS','legitimate actual stream including transient produce/consume')
    # Native generic item capture already records actual spawn/split/merge/
    # consumption. An items-only observer must not invent a coat/bank/claim.
    item=dict(id='NativeFruit1',**{'def':'RM_LureFruit'},family='items',count=3,owner=None,due=None,fraction=None,fields=['stackCount'],meta={})
    items=copy.deepcopy(base);items.update(required=['items'],before=dict(tick=10,map=2,objects=[item]),after=dict(tick=11,map=2,objects=[dict(item,count=2)]),events=[dict(sequence=1,tick=11,kind='consume',id='NativeFruit1',amount=1,owner=None,reason='native ingest')])
    check(C.evaluate(items)['outcome']=='PASS','actual items-only stock/consumption needs no unrelated family')
    for label,change in [('item count minted',lambda p:p['after']['objects'][0].update(count=3)),('item identity lost',lambda p:p['after']['objects'][0].update(id='Replacement')),('item saved-field missing',lambda p:p['after']['objects'][0].update(fields=[])),('items observation missing',lambda p:([p[n].update(objects=[]) for n in ('before','after')]))]:
        mutant=copy.deepcopy(items);change(mutant);check(C.evaluate(mutant)['outcome']!='PASS',label)
    mutations={
      'scope omitted':lambda p:p.pop('scope'),
      'scope broadened silently':lambda p:p['scope'].update(items='all_items'),
      'excluded actual resource':lambda p:p['scope'].update(excluded_compressible_defs=['RM_VisslerArm']),
      'missing channel':lambda p:p.pop('events'),
      'overflow':lambda p:p.update(complete=False,failure='event overflow'),
      'still active':lambda p:p.update(active=True),
      'wrong provenance':lambda p:p.update(source='fixture'),
      'duplicate event':lambda p:p['events'].append(copy.deepcopy(p['events'][0])),
      'dropped event':lambda p:p['events'].pop(0),
      'future event':lambda p:p['events'][0].update(tick=99),
      'missing identity':lambda p:p['after']['objects'][0].update(id=None),
      'duplicate object':lambda p:p['after']['objects'].append(copy.deepcopy(p['after']['objects'][0])),
      'clock reset':lambda p:p['after'].update(tick=9),
      'map swapped':lambda p:p['after'].update(map=9),
      'due reset':lambda p:p['after']['objects'][0].update(due=999),
      'duration reset':lambda p:p['after']['objects'][0]['meta'].update(duration=1),
      'saved field lost':lambda p:p['after']['objects'][0].update(fields=[]),
      'coat reset':lambda p:p['after']['objects'][1].update(fraction=.5),
      'bank payout doubled':lambda p:p['after']['objects'][2].update(fraction=4),
      'arm original replaced':lambda p:p['after']['objects'][3].update(id='ReplacementArm'),
      'unsourced ownership':lambda p:p['after']['objects'][3].update(owner='other'),
      'fuel credit minted':lambda p:p['after']['objects'][4]['meta']['segments'][0].update(remaining=999),
      'lost material':lambda p:p['after']['objects'][4]['meta']['segments'][0].update(material=None),
      'consume before birth':lambda p:p['events'][4].update(kind='consume'),
      'unsupported family':lambda p:p.update(required=['unknown']),
      'missing family':lambda p:p['before']['objects'].pop(0) or None,
    }
    # Missing family needs both independent snapshots removed.
    mutations['missing family']=lambda p:([p[name]['objects'].pop(0) for name in ('before','after')])
    for label,mutate in mutations.items():
        p=copy.deepcopy(base);mutate(p);check(C.evaluate(p)['outcome']!='PASS',label)
    destroyed=copy.deepcopy(base)
    claim=destroyed['after']['objects'].pop(0)
    destroyed['events'].append(dict(sequence=7,tick=11,kind='resource_destroy',id='Plant1',amount=1,owner=None,reason=json.dumps(claim)))
    check(C.evaluate(destroyed)['outcome']=='PASS','actual destroyed claim is consumed once')
    q=copy.deepcopy(destroyed);q['events'][-1]['reason']=json.dumps(dict(claim,id='OtherPlant:claim'))
    check(C.evaluate(q)['outcome']!='PASS','destroy event cannot consume another holder resource')
    transfer=copy.deepcopy(base);transfer['after']['objects'][0]['owner']='faction:new'
    transfer['events'].append(dict(sequence=7,tick=11,kind='resource_owner',id='Plant1',amount=0,owner='faction:new',reason='native faction'))
    check(C.evaluate(transfer)['outcome']=='PASS','actual resource owner transfer')
    created=copy.deepcopy(base);created['before']['objects'].pop(0)
    created['events'].append(dict(sequence=7,tick=11,kind='produce',id='Plant1:claim',amount=1,owner=None,reason='completed smother claim'))
    check(C.evaluate(created)['outcome']=='PASS','actual new saved claim')
    q=copy.deepcopy(base);q['after']['objects'][0]['meta']['scheduled_duration']+=1
    check(C.evaluate(q)['outcome']!='PASS','actual scheduled duration frozen')
    q=copy.deepcopy(base);q['after']['objects'][0]['meta'].pop('proof_clock_scale')
    check(C.evaluate(q)['outcome']!='PASS','actual proof scale read omitted')
    reload=copy.deepcopy(base);reload['after']=copy.deepcopy(reload['before']);reload['events']=[];reload['reloads']=1
    check(C.evaluate(reload,reload=True)['outcome']=='PASS','same original objects and material order survive reload')
    p=copy.deepcopy(reload);p['after']['objects'][4]['meta']['segments'].reverse();check(C.evaluate(p,reload=True)['outcome']!='PASS','mixed residual order lost')
    p=copy.deepcopy(reload);p['reloads']=0;check(C.evaluate(p,reload=True)['outcome']!='PASS','no actual reload')
    p=copy.deepcopy(reload);p['after']['tick']+=1;check(C.evaluate(p,reload=True)['outcome']!='PASS','clock moved across reload')
    arm=dict(id='Vissler1:arm:Hediff_7',**{'def':'RM_Vissler'},family='arms',count=1,owner=None,due=900010,fraction=None,
             fields=['rmShedParts','rmShedAt','rmShedWounds'],meta=dict(part=4,shed_at=10,wound='Hediff_7',missing=True))
    p=copy.deepcopy(reload)
    for name in ('before','after'):p[name]['objects'].append(copy.deepcopy(arm))
    check(C.evaluate(p,reload=True)['outcome']=='PASS','original anatomical wound ID and independent due')
    for field,value in [('wound','Replacement'),('part',5),('missing',False),('shed_at',0)]:
        q=copy.deepcopy(p);q['after']['objects'][-1]['meta'][field]=value;check(C.evaluate(q,reload=True)['outcome']!='PASS','anatomical '+field)
    calls=[]
    def call(tool,**kw):
        calls.append((tool,kw));packet=copy.deepcopy(base)
        if kw['method']=='Begin':packet['active']=True
        return dict(success=True,result=json.dumps(packet))
    C.begin(call,'test-capture',200,200,['Animal1','Tree1'],['coat','bank'])
    check(calls[-1][1]['args']=='test-capture,200,200;Animal1,Tree1;coat,bank','verified one-string bridge argument grammar')
    check(C.collect(call,'test-capture')['capture']=='test-capture','actual bridge stop packet')
    C.begin(call,'test-capture',200,200,['Animal1'],['items'])
    check(calls[-1][1]['args']=='test-capture,200,200;Animal1;items','native generic items selector is passed without a fabricated family')
    source=(HERE/'Source/RM_EconomyCapture.cs').read_text()
    for token in ['ThingOwnerUtility.GetAllThingsRecursively','claim.FrozenDueTick','claim.FrozenDurationTicks','coat.Fullness','bank.FeltStore','ledger.Credits','wounds[i].GetUniqueLoadID()',
                  'nameof(Spawned)','nameof(Split)','nameof(Absorbed)','nameof(Destroyed)','nameof(HolderAdded)','nameof(CoatAfter)','nameof(BankAfter)','nameof(ArmsAfter)','nameof(FuelAfter)',
                  'Scribe_Collections.Look(ref Core.Events','Scribe_Values.Look(ref Before','if(respawningAfterLoad','if(ingestDepth==0)',
                  'RM_EconomyCaptureKernel.ObserveItem','ValidateScope(things)','RequireIdentity(coat.Props.woolDef)',
                  'RequireIdentity(bank.Props.woolThing)','fuel.Props.fuelFilter.AllowedThingDefs','all_noncompressible_map_and_held_items']:
        check(token in source,'shipped observer seam '+token)
    print('PASS economy collection worst=0 false accepts/missing seams; limit=0; cases='+str(cases),flush=True)
    env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1',DOTNET_ROLL_FORWARD='Major')
    dotnet=shutil.which('dotnet') or str(Path.home()/'.dotnet/dotnet')
    return subprocess.call([dotnet,'run','--project',str(HERE/'Source/EconomyCaptureCheck/EconomyCaptureCheck.csproj'),'--configuration','Release'],env=env)
if __name__=='__main__':
    try:sys.exit(main())
    except AssertionError as error:print('FAIL economy collection worst=1 false accept/missing seam; limit=0; '+str(error));sys.exit(1)
