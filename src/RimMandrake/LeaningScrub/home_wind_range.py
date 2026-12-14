"""Saved wind-work station: native power, natural breakdown and an actual repair."""
import json
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import home_growth_observation as G
from home_workload_range import Port,validation
from home_routes_range import _ids

SIZE=(48,48)
DISTURBS=['weather','wind']
INTERFERERS=['fire','hostile','downed','error']
READS_NEEDS=True
BARS=('gale_turbines','working_wind')
REQUIRED=('clear_ratio','gale_ratio','factor','battery_delta','broken_power','mtb0_broken','seeded_broken','unowned_broken','repaired')


def wind_faults(value):
    G.need(all(k in value for k in REQUIRED),'a native wind control is unmeasured')
    G.need(all(type(value[k]) is bool for k in ('mtb0_broken','seeded_broken','unowned_broken','repaired')),'native wind Boolean control unread')
    G.need(all(type(value[k]) in (int,float) and math.isfinite(value[k]) for k in REQUIRED[:5]),'native wind numeric control unread')
    return validation()._wind_offences(value)


def power_rows(reply,identities):
    rows=reply.get('rows');G.need(isinstance(rows,list) and len(rows)==len(identities),'native power census incomplete')
    for row,identity in zip(rows,identities):
        G.need(row.get('ok') is True and row.get('connected') is True and row.get('thing',{}).get('id')==identity,'native power identity/network unread')
        G.need(isinstance(row.get('net'),dict) and type(row.get('isPowerTrader')) is bool,'native power net/trader channel absent')
        # Only a power trader (the turbine) carries energyOutputPerTick; a battery row has none (measured, Steve1 2026-12-13).
        G.need(not row['isPowerTrader'] or 'energyOutputPerTick' in row,'native power output channel absent')
    return rows


def stage(session,bay):
    x,z,w,h=bay['rect'];G.need(w>=SIZE[0] and h>=SIZE[1],'wind station bay below declared footprint')
    p=Port(session,bay['rect']);prefix=f'ls_home_wind_{x}_{z}_';at=lambda dx,dz:(x+dx,z+dz)
    made=session.stage(cast={prefix+'repairer':dict(kind='Colonist',faction='player',at=at(10,15))},things={
        prefix+'turbine':dict(thing='WindTurbine',at=at(12,24)),prefix+'unowned':dict(thing='WindTurbine',at=at(34,24)),
        prefix+'battery':dict(thing='Battery',at=at(18,24)),prefix+'component':dict(thing='ComponentIndustrial',at=at(10,18)),
        prefix+'wire':dict(thing='PowerConduit',at=[at(dx,24) for dx in (16,17)])},  # turbine covers dx 9..15; a conduit under it or the battery is wiped on load
        terrain=dict(clearance=dict(terrain='Concrete',rect=(x+5,z+8,w-10,h-16))))
    ids={key:_ids(made[prefix+key])[0] for key in ('turbine','unowned','battery','component','repairer')}
    for key,faction in [('turbine','PlayerColony'),('battery','PlayerColony'),('unowned','none')]:
        result=p.call('jawa/set_thing_props',thing=ids[key],faction=faction)
        G.need('faction' in result.get('changed',[]),'wind fixture ownership did not read back')
        G.need((result.get('factionAfter') is None)==(faction=='none'),'wind fixture native ownership differs')
    for need in ('Food','Rest'):p.call('jawa/pawn_need',pawn=ids['repairer'],action='need',need=need,level=1.)
    p.call('jawa/pen_pin',pawns=ids['repairer'],includeHumanlike=True,restore=False,ticks=600000)
    p.call('jawa/set_roof_batch',ops=f'none:{x+5},{z+8},{w-10},{h-16}')
    p.call('jawa/set_forbidden',rect=','.join(map(str,bay['rect'])),forbidden=False)
    p.call('jawa/map_commit')
    rows=power_rows(p.call('jawa/get_power_nets_batch',things=ids['turbine']+','+ids['battery']),[ids['turbine'],ids['battery']])
    G.need(rows[0]['netIndex']==rows[1]['netIndex'],'turbine/battery are not on the same real network')
    return dict(name=bay['name'],rect=list(bay['rect']),map=p.native()['map'],ids=ids,bay_pawns=[ids['repairer']])


def _broken(p,identity):
    value=p.call('jawa/comp_read',thing=identity,comp='CompBreakdownable',members='BrokenDown')
    G.need(not value.get('missing') and 'BrokenDown' in value.get('values',{}),'native breakdown comp unread')
    text=str(value['values']['BrokenDown']).lower();G.need(text in ('true','false'),'native breakdown value unread');return text=='true'


def _power(p,m,evidence):
    ids=m['ids'];rows=power_rows(p.call('jawa/get_power_nets_batch',things=ids['turbine']+','+ids['battery']),[ids['turbine'],ids['battery']])
    G.need(type(rows[0].get('netIndex')) is int and rows[0]['netIndex']==rows[1].get('netIndex'),
           'turbine/battery are not on the same real network')
    value=rows[0]['energyOutputPerTick'];G.need(type(value) in (int,float) and math.isfinite(value),'actual turbine power unread')
    raw=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_WeatherObservation',method='Snapshot',args='')
    try:weather=json.loads(raw['result'])
    except (KeyError,TypeError,ValueError) as ex:raise G.Unmeasured('native wind input unread: '+str(ex)) from ex
    G.need(all(k in weather for k in ('tick','raw','factor','speed','weather')),'native wind inputs omitted')
    evidence.setdefault('power',[]).append(dict(rows=rows,weather=weather));return value,rows


def _ratio(p,m,evidence):
    first,_=_power(p,m,evidence)
    with p.settings(galeTurbineSurgeEnabled=False):p.advance(600);off,_=_power(p,m,evidence)
    p.advance(600);last,_=_power(p,m,evidence)
    G.need(off>0,'actual turbine off baseline has no positive output');return (first+last)/2/off


def read(session,staged):
    p=Port(session,staged['rect']);m=staged;ids=m['ids'];evidence=dict(phases=p.phases);got={}
    try:
        with p.settings(modEnabled=True,galeTurbineSurgeEnabled=True,galeTurbineBreakdownMtbDays=0):
            got['factor']=float(p.get('galeTurbineSurgeFactor'))
            p.call('jawa/weather_set',weather='Clear',lockWeather=True);p.advance(4200)
            got['clear_ratio']=_ratio(p,m,evidence)
            _,before=_power(p,m,evidence);p.advance(600);_,after=_power(p,m,evidence)
            G.need('currentStoredEnergy' in before[1]['net'] and 'currentStoredEnergy' in after[1]['net'],'actual battery storage unread')
            got['battery_delta']=after[1]['net']['currentStoredEnergy']-before[1]['net']['currentStoredEnergy']
            p.call('jawa/weather_set',weather='RM_Gale',lockWeather=True);p.advance(4200)
            got['gale_ratio']=_ratio(p,m,evidence);got['mtb0_broken']=_broken(p,ids['turbine'])
            with p.settings(galeTurbineBreakdownMtbDays=.01):p.advance(5200)
            # The native trace retains the starting random state. A miss stays
            # a non-pass with that evidence, never a manufactured breakdown.
            got['seeded_broken']=_broken(p,ids['turbine']);got['unowned_broken']=_broken(p,ids['unowned'])
            G.need(got['seeded_broken'],'natural small-MTB breakdown was not observed; retain actual random-state evidence')
            got['broken_power'],_=_power(p,m,evidence)
            reply=p.call('jawa/ordered_job',pawnId=ids['repairer'],jobDef='FixBrokenDownBuilding',targetAId=ids['turbine'],targetBId=ids['component'],waitTicks=0)
            G.need(reply.get('accepted') is True,'actual repair order was not accepted')
            got['repaired']=False
            for _ in range(20):
                p.advance(300)
                if not _broken(p,ids['turbine']):got['repaired']=True;break
        bad=wind_faults(got);evidence.update(readings=got,worst=len(bad),limit=0,cases=len(evidence.get('power',[]))+len(p.phases),faults=bad)
        value='FAIL' if bad else 'PASS'
    except (G.Unmeasured,KeyError,ValueError) as exc:value='UNMEASURED';evidence.update(readings=got,why=str(exc),worst=None,limit=0,cases=len(evidence.get('power',[]))+len(p.phases))
    print('home wind worst=%s; limit=0; cases=%s'%(evidence.get('worst'),evidence.get('cases')),flush=True)
    return {bar:dict(value=value,evidence=evidence) for bar in BARS}
