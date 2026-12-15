"""Saved weather plain. stage creates fixtures; read observes original saved IDs.

The range driver owns recovery/null runs and the scene session. Every simulation
phase uses that session. No legacy validation scene is run from this reader.
"""
import contextlib
import json
import math
import os
from pathlib import Path
import re
import sys
import xml.etree.ElementTree as ET

HERE=Path(__file__).resolve().parent
for _path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(_path) not in sys.path:sys.path.insert(0,str(_path))
import loaded_map_flights as FLIGHTS
SETTINGS='RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
OBSERVER='RimMandrake.LeaningScrub.RM_WeatherObservation'
SIZE=(160,180)
DISTURBS=['weather','wind']
INTERFERERS=['fire','hostile','downed','error']
BARS=tuple('weather_calendar wind_sound lean_heading plant_lean gale_dust gale_exposure gale_raid_weight upwind_scent wind_vaporator wind_plain gale_drawing wind_audio raid_weight scent'.split())
SNAPSHOT_FIELDS=tuple('schema map tile tick ticks_abs biome lat lon substellar heading wind weather weather_age transition speed raw factor offset range condition_min source_max pawns'.split())
LIMIT=6000  # plan.md: per declared predicate/job phase; never a whole-scene silent timeout


class Unmeasured(FLIGHTS.Unmeasured):pass


def need(ok,why):
    if not ok:raise Unmeasured(why)


def number(v):return type(v) in (int,float) and math.isfinite(v)


def decoded(reply):
    need(isinstance(reply,dict) and reply.get('success') is True,'native read refused: '+str(reply))
    value=reply.get('result',reply.get('value'))
    try:return json.loads(value) if isinstance(value,str) else value
    except (ValueError,TypeError) as ex:raise Unmeasured('unreadable native JSON: '+str(ex)) from ex


def snapshot(value,map_id=None):
    need(isinstance(value,dict) and not value.get('error'),'native weather observer failed: '+str(value))
    need(all(k in value for k in SNAPSHOT_FIELDS),'native weather observer omitted a required channel')
    need(value['schema']==1,'native weather schema changed')
    for field in ('map','tile','tick','ticks_abs','weather_age'):
        need(type(value[field]) is int and value[field]>=0,'invalid native '+field)
    for field in ('lat','lon','heading','transition','speed','raw','factor','offset','condition_min','source_max'):
        need(number(value[field]),'nonfinite native '+field)
    for field in ('substellar','wind','range'):
        need(isinstance(value[field],list) and len(value[field])==2 and all(map(number,value[field])),'invalid native '+field)
    need(math.isclose(math.hypot(*value['wind']),1,abs_tol=1e-5),'native wind is not a measured unit vector')
    need(value['range'][1]>value['range'][0]>=0 and value['speed']>=0,'native wind range/speed invalid')
    need(isinstance(value['pawns'],list) and isinstance(value['weather'],str) and value['biome']=='RM_LeaningScrub','unreadable current map roster/weather/biome')
    for pawn in value['pawns']:
        need(isinstance(pawn,dict) and all(k in pawn for k in ('id','x','z','roofed','dead','downed','mechanoid','hearing','talking','hediffs')),'native pawn observation omitted a channel')
        need(isinstance(pawn['id'],str) and pawn['id'] and type(pawn['x']) is int and type(pawn['z']) is int,'native pawn identity or position unread')
        need(all(type(pawn[k]) is bool for k in ('roofed','dead','downed','mechanoid')) and number(pawn['hearing']) and number(pawn['talking']) and isinstance(pawn['hediffs'],list),'native pawn observation malformed')
        need(not pawn['dead'] and not pawn['downed'],'living exposure sentinel failed')
    need(len({p['id'] for p in value['pawns']})==len(value['pawns']),'duplicate original pawn observation')
    need(map_id is None or value['map']==map_id,'saved map identity changed')
    return value


def wind_offences(rows):
    """Independent reading of native WindManager transform, not a copy of mod policy.

    WindSpeedRange and raw noise are read from that live native instance. The
    engine rescales the interval for weather offset; it does NOT simply add it.
    1e-5 is float readback tolerance, generated over 400 raw/factor/offset cases.
    """
    bad=[]
    for row in rows:
        s=snapshot(row);need(s['transition']==1,'wind read before weather transition settled')
        value=s['raw']*s['factor'];minimum=max(s['offset'],s['condition_min'])
        if minimum>0:
            lo,hi=(v*s['factor'] for v in s['range'])
            need(hi>lo,'native wind offset transform is degenerate')
            value=minimum+(value-lo)/(hi-lo)*(hi-minimum)
        value=max(value,s['source_max'])
        if not math.isclose(s['speed'],value,rel_tol=1e-5,abs_tol=1e-5):bad.append(s['weather']+': actual wind disagrees with native raw/transform')
        if s['weather']=='RM_Stall' and s['speed']>.05:bad.append('settled Stall is not calm')
        if s['weather']!='RM_Stall' and s['speed']<=0:bad.append(s['weather']+': settled windy weather is calm')
    return bad


def reading(value,evidence):return dict(value=value,evidence=evidence)


def judge(bad,evidence,cases):
    evidence=dict(evidence,worst=len(bad),limit=0,cases=cases,faults=bad)
    return reading('FAIL' if bad else 'PASS',evidence)


def audio(path):
    from check_wind_audio import evaluate
    r=evaluate(path)
    return reading(r['outcome'],r)


import cast_capability as CAP
class Port:
    def __init__(self,session):self.s=session;self.phases=[]
    def call(self,tool,**args):
        if tool=='jawa/mod_settings_field' and args.get('action') in ('set','revert'):args['driver']=self.s.id
        r=CAP.look(self,self.s,tool,args) # a backstory-disabled skill or work type is repaired once, with evidence
        need(isinstance(r,dict) and r.get('success') is True,tool+' refused: '+str(r))
        return r
    def native(self,ids=(),map_id=None):
        return snapshot(decoded(self.call('jawa/static_call',type=OBSERVER,method='Snapshot',args=','.join(ids))),map_id)
    def advance(self,ticks,record=None):
        need(type(ticks) is int and 0<ticks<=LIMIT,'phase exceeds declared 6000-tick ceiling')
        import loaded_map_flights
        result=loaded_map_flights.run(self,self.s,until=ticks,limit=ticks,speed='Normal',record=record)
        need(result.why=='hit' and result.tick-result.tick_from==ticks,'scene clock stopped, overran or skipped actual ticks')
        self.phases.append(dict(ticks=ticks,limit=LIMIT,from_tick=result.tick_from,to_tick=result.tick))
        return result
    def get(self,field):
        r=self.call('jawa/mod_settings_field',typeName=SETTINGS,action='get',field=field)
        need('value' in r,'setting unread '+field);return r['value']
    @contextlib.contextmanager
    def settings(self,**values):
        before={k:self.get(k) for k in values};original=None
        try:
            for field,value in values.items():self.call('jawa/mod_settings_field',typeName=SETTINGS,action='set',field=field,value=str(value))
            yield
        except BaseException as ex:
            original=ex;raise
        finally:
            faults=[]
            for field,value in before.items():
                try:self.call('jawa/mod_settings_field',typeName=SETTINGS,action='set',field=field,value=str(value))
                except BaseException as ex:faults.append(field+': '+str(ex))
            if faults:
                why='weather setting restoration failed: '+'; '.join(faults)
                if original is not None:original.add_note(why)
                else:raise Unmeasured(why)
    def weather(self,name):
        self.call('jawa/weather_set',weather=name,lockWeather=True)
        # WeatherManager.TransitionTicks=4000, existing scene's settle=4200.
        self.advance(4200)
        r=self.native();need(r['weather']==name and r['transition']==1,'requested weather did not settle')
        return r
    def shot(self,rect,label):
        r=self.call('rimworld/screenshot_cell_rect',x=rect[0],z=rect[1],width=rect[2],height=rect[3],paddingCells=0,fileName='lscrub_weather_'+label+'_'+str(self.native()['tick']))
        need(isinstance(r.get('path'),str) and r['path'],'actual temporal capture missing')
        return r['path']


def _one(made):
    need(getattr(made,'state','ok')=='ok' and getattr(made,'id',None),'saved fixture identity not read back')
    return made.id


def _lean_defs():
    root=ET.parse(HERE/'Defs/BiomeDefs/RM_LeaningScrub_Biome.xml').getroot()
    ext=next(x for x in root.iter('li') if x.get('Class')=='RimMandrake.LeaningScrub.RM_LeanExtension')
    return [x.text for x in ext.find('leanPlants')]


def _polluted_only(name):
    """True when the mod's plant def `name` grows only on polluted ground (<pollution>PollutedOnly</pollution>)."""
    for path in sorted((HERE/'Defs').rglob('*.xml')):
        for node in ET.parse(path).getroot().iter('ThingDef'):
            if node.findtext('defName')==name:return (node.findtext('plant/pollution') or '').strip()=='PollutedOnly'
    return False


def _plant_lean(port,x,z):
    """One 3x3 plot per lean plant along +x from (x,z). A generated map can put a plot on Sand (fertility 0.1;
    RM_Grellbush needs 0.7), so every plot is Soil first; a polluted-only plant (RM_Grellspine) refuses clean soil, so
    its own plot is polluted too (both refusals seen on Steve1, 2026-12-13)."""
    for i,name in enumerate(_lean_defs()):
        rect=f'{x+i*4},{z},3,3'
        port.call('jawa/set_terrain_batch',ops='Soil:'+rect,layer='top')
        if _polluted_only(name):port.call('jawa/set_pollution',rect=rect,polluted=True)
        port.call('jawa/set_plants',ops=f'{name}:{rect}',growth=1.,density=1.,clearFirst=False)


def _geometry_stage(port):
    """Create geometry maps before the range save, never during a reader.

    Explicit actual tile IDs retain the existing scene's input convention. A
    missing pair refuses before any bay mutations; a stage cannot guess a tile.
    """
    raw=os.environ.get('LSCRUB_WIND_TILES','')
    try:tiles=[int(v) for v in raw.split(',') if v.strip()]
    except ValueError as ex:raise Unmeasured('LSCRUB_WIND_TILES requires two actual integer world-tile IDs') from ex
    need(len(tiles)==2 and len(set(tiles))==2,'stage requires LSCRUB_WIND_TILES=<map-free east tile>,<map-free west tile>')
    home=port.call('jawa/map_info')['mapId'];port.native(map_id=home);records=[]
    try:
        for tile,label in ((tiles[0],'first'),(tiles[1],'first'),(tiles[0],'second')):
            r=port.call('jawa/world_tile_map_generate',tile=tile,biome='RM_LeaningScrub',sizeX=100,sizeZ=100,_rimBridgeTimeoutMs=600000)
            need(r.get('wasAlreadyGenerated') is False and type(r.get('mapId')) is int,'geometry tile already has a map or identity unread')
            port.call('jawa/set_current_map',mapId=r['mapId'])
            # A generated Scrub map brings native flight-capable wildlife (RM_Shirrel, RSW_Strill on Steve1, 2026-12-13);
            # no range clock may run beside a flyer, so the stage removes them from its own new map, as Sweetline's does.
            cleanup=FLIGHTS.prune_current(port,r['mapId'])
            _plant_lean(port,20,50)
            actual=port.native();need(actual['tile']==tile,'generated geometry map tile differs')
            import range_maps
            try:map_record=range_maps.identity('wind_'+str(tile)+'_'+label,port.call('jawa/map_info'))
            except ValueError as ex:raise Unmeasured(str(ex)) from ex
            need(map_record['mapId']==actual['map'] and map_record['tile']==tile,'native geometry map identity channels disagree')
            rec=dict(actual,map_label=label,range_map=map_record,flight_cleanup=cleanup)
            # The first map of tile A is read before being dropped; its independent
            # second generation survives inside the single subsequently saved world.
            if tile==tiles[0] and label=='first':
                rec['lean_proof']=port.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_PlantLeanProof',method='ProofLean',args='on').get('result')
                port.call('jawa/set_current_map',mapId=home)
                port.call('jawa/map_drop',mapIndex=r['mapIndex'],notifyPlayer=False)
                rec['dropped_before_save']=True
            records.append(rec)
    finally:port.call('jawa/set_current_map',mapId=home)
    return records


def stage(session,bay):
    import check_scent as S
    p=Port(session);x,z,w,h=bay['rect'];need(w>=SIZE[0] and h>=SIZE[1],'weather bay smaller than separated scent/control fixture footprint')
    geometry=_geometry_stage(p)
    native=p.native();need(native['biome']=='RM_LeaningScrub','weather range must use actual Leaning Scrub biome')
    # One original wild subject/person crosses all direction/range controls by
    # ordinary walking. Predator/tame controls are original separate subjects.
    cx,cz=x+70,z+50;wind=native['wind'];parking=[x+125,z+75]
    cast=dict(weather_wild=dict(kind='RM_Fuzzrunner',at=(cx,cz),faction='none'),
              weather_predator=dict(kind='RM_Fuzzviper',at=(x+20,z+15),faction='none'),
              weather_tame=dict(kind='RM_Fuzzrunner',at=(x+40,z+15),faction='player'),
              weather_person=dict(kind='Colonist',at=tuple(parking),faction='player'),
              weather_inside=dict(kind='Colonist',at=(x+20,z+130),faction='player'),
              weather_outside=dict(kind='Colonist',at=(x+40,z+130),faction='player'),
              weather_mech=dict(kind='Mech_Lancer',at=(x+60,z+130),faction='player'))
    arms=[]
    for name in S.ARM_NAMES:
        range_=int(name.split('_')[-1]) if name.startswith('upwind_') or name=='beyond_4' else 16
        distance={'upwind_4':2,'upwind_30':23,'beyond':20}.get(name,8)
        sign=1 if name=='downwind' else -1
        at=[cx+round(sign*distance*wind[0]),cz+round(sign*distance*wind[1])]
        arms.append(dict(name=name,animal_alias='weather_predator' if name=='predator' else 'weather_tame' if name=='tame' else 'weather_wild',
                         person_alias=None if name=='no_person' else 'weather_person',start=[cx,cz],person=None if name=='no_person' else at,
                         wind=wind,range=range_,expected=name.startswith('upwind_')))
    # The native room tool clears all destroyable things in its rectangle.
    # Finish that preparation before any original saved exposure actor exists.
    p.call('jawa/make_empty_room',rect=f'{x+16},{z+126},9,9',stuffDef='Steel')
    p.call('jawa/set_roof_batch',ops=f'RoofConstructed:{x+17},{z+127},7,7')
    made=session.stage(cast=cast,terrain=dict(weather_soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2))))
    ids={k:_one(v) for k,v in made.items() if k in cast}
    for k,pid in ids.items():
        # A mechanoid has no Food or Rest need, only MechEnergy (jawa/pawn_need refused Food on Mech_Lancer, Steve1 2026-12-13).
        for need_name in (('MechEnergy',) if cast[k]['kind'].startswith('Mech_') else ('Food','Rest')):
            p.call('jawa/pawn_need',pawn=pid,action='need',need=need_name,level=1.)
    for k,pid in ids.items():
        if k=='weather_person' or k in ('weather_inside','weather_outside'):p.call('jawa/set_draft',pawnId=pid,drafted=True)
    p.call('jawa/pen_pin',pawns=','.join(ids.values()),includeHumanlike=True,restore=False,ticks=600000)
    # Explicit identity persistence preconditions, not an assumed native ThingID promise.
    defs=p.call('jawa/get_defs',defs=';'.join('ThingDef/'+n for n in ('RM_Fuzzrunner','RM_Fuzzviper','Human','Mech_Lancer')),fields='saveCompressible',limit=4)
    need(len(defs.get('defs',[]))==4 and all(r.get('found') is True and r.get('fields',{}).get('saveCompressible') is False for r in defs['defs']),'identity-bearing fixture defs not proven noncompressible')
    _plant_lean(p,x+90,z+130)
    p.call('jawa/map_commit')
    return dict(name=bay['name'],rect=list(bay['rect']),map=native['map'],tile=native['tile'],ids=ids,arms=arms,geometry=geometry,
                range_maps=[row['range_map'] for row in geometry if not row.get('dropped_before_save')],
                initial=p.native([ids[k] for k in ('weather_inside','weather_outside','weather_mech')]),lean_defs=_lean_defs(),parking=parking)


def _defs(p,names,fields,deep=False):
    r=p.call('jawa/get_defs',defs=';'.join(names),fields=fields,deep=deep,limit=len(names))
    rows=r.get('defs');need(isinstance(rows,list) and len(rows)==len(names) and all(x.get('found') is True for x in rows),'loaded def census absent/incomplete')
    need(all(isinstance(x.get('fields'),dict) and all(field in x['fields'] for field in fields.split(',')) for x in rows),'loaded def reader omitted requested fields')
    return {x['defName']:x['fields'] for x in rows}


def _geometry_read(p,staged,V):
    readings=[];faces=[];shots=[];off_faults=[]
    try:
        for old in staged['geometry']:
            if old.get('dropped_before_save'):
                value=dict(old,map=old['map_label']);readings.append(value)
                faces.append(dict(tile=old['tile'],heading=V._geo_heading(old['lat'],old['lon'],*old['substellar']),proof=old['lean_proof']))
                continue
            p.call('jawa/set_current_map',mapId=old['map'])
            actual=p.native(map_id=old['map']);need(actual['tile']==old['tile'],'saved geometry map tile changed')
            readings.append(dict(actual,map='saved '+old['map_label']))
            proof=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_PlantLeanProof',method='ProofLean',args='on').get('result')
            off=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_PlantLeanProof',method='ProofLean',args='off').get('result')
            need(isinstance(off,str) and off.startswith(('PASS','FAIL')),'plant lean off control did not answer')
            if not off.startswith('PASS'):off_faults.append('plant lean toggle-off control failed: '+str(off))
            faces.append(dict(tile=actual['tile'],heading=V._geo_heading(actual['lat'],actual['lon'],*actual['substellar']),proof=proof))
            shots.append(p.shot((10,35,70,35),'lean_'+str(actual['map'])))
        bad=V._heading_offences(readings,tuple(readings[0]['substellar']))+V._facing_offences(faces)+off_faults
        result=judge(bad,dict(headings=readings,faces=faces,captures=shots,visual_acceptance=False,visual_command='python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published commit> --scene sc_wind_plain --restage "<the command that staged this scene>"'),len(readings))
        if not bad:result['value']='CAPTURED'
        return result
    finally:p.call('jawa/set_current_map',mapId=staged['map'])


def _exposure(p,staged,V):
    keys=('weather_outside','weather_inside','weather_mech');ids=[staged['ids'][k] for k in keys]
    baseline=p.native(ids,staged['map']);need(all('RM_GaleDeafened' not in q['hediffs'] for q in baseline['pawns']),'exposure fixture already deafened')
    need({q['id'] for q in baseline['pawns']}==set(ids),'exposure initial original identity census incomplete')
    need(all(q['hearing']==1 and q['talking']==1 for q in baseline['pawns'] if not q['mechanoid']),'organic capacity baseline is not healthy; unrelated injuries cannot decide exposure')
    with p.settings(modEnabled=True,galeDeafenEnabled=True):
        p.weather('RM_Gale');p.advance(600);on=p.native(ids,staged['map']);rows={x['id']:x for x in on['pawns']}
        for pid in ids:p.call('jawa/pawn_get',pawn=pid)  # each pawn's hediffs into the look's packet: no frame shows a deafening
        need(set(rows)==set(ids),'exposure lost original pawn')
        out,inside,mech=(rows[i] for i in ids)
        got=dict(outdoor=out['hediffs'],indoor=inside['hediffs'],mech=mech['hediffs'],outdoor_roofed=out['roofed'],indoor_roofed=inside['roofed'],
                 levels={'out':{'Hearing':out['hearing'],'Talking':out['talking']},'in':{'Hearing':inside['hearing'],'Talking':inside['talking']}})
        defs=_defs(p,['HediffDef/RM_GaleDeafened'],'stages',True);got['caps']=V._capmods(defs['RM_GaleDeafened'])
        p.weather('Clear');p.advance(3000);after=p.native(ids,staged['map']);got['recovered']=all('RM_GaleDeafened' not in x['hediffs'] for x in after['pawns'])
        with p.settings(modEnabled=True,leanEnabled=True,leanPlantsEnabled=True,galeDeafenEnabled=False):
            p.weather('RM_Gale');p.advance(600);off=p.native(ids,staged['map'])
            got['off_outdoor']=next(x['hediffs'] for x in off['pawns'] if x['id']==ids[0])
    return judge(V._exposure_offences(got),dict(readings=got,baseline=baseline,on=on,off=off,after=after),len(ids)*4)


def _raid(p,V):
    def queue():
        q=p.call('jawa/incident_queue_peek');j=p.call('jawa/incident_journal',sinceSeq=-1,limit=200)
        need(j.get('installed') is not False and isinstance(j.get('rows'),list),'incident journal absent')
        need(type(q.get('count')) is int,'incident queue count unread')
        return q['count'],max((int(r['aseq']) for r in j['rows']),default=-1)
    before=queue();bindings=p.call('jawa/harmony_patches',typeName='IncidentWorker',methodName='ChanceFactorNow')
    armed=any(x.get('owner')==V.HARMONY_OWNER and x.get('patchMethod','').endswith('RM_WindCalendarPatches.ChanceFactorNow_Postfix') for m in bindings.get('methods',[]) for x in m.get('postfixes',[]))
    values={}
    with p.settings(modEnabled=True):
        factor=float(p.get('galeRaidWeightFactor'))
        for weather in ('Clear','RM_Gale'):
            p.weather(weather)
            for enabled in (True,False):
                with p.settings(galeRaidWeightingEnabled=enabled):
                    for name in V.RAID_DEFS:
                        r=decoded(p.call('jawa/static_call',type=OBSERVER,method='Weight',args=name))
                        need(isinstance(r,dict) and not r.get('error') and r.get('def')==name and number(r.get('value')),'actual native incident factor unread')
                        values[name+'|'+('gale' if weather=='RM_Gale' else 'clear')+'|'+('on' if enabled else 'off')]=r['value']
    result=dict(armed=armed,factor=factor,w=values,scheduled=queue()!=before)
    return judge(V._raid_offences(result),result,len(values))


def _gale(p,staged,V):
    rect=(staged['rect'][0]+80,staged['rect'][1]+110,70,45);on=[];off=[];shots=[]
    with p.settings(modEnabled=True,galeDustOverlayEnabled=True):
        wind=p.weather('RM_Gale')['wind']
        for i in range(V.GALE_SAMPLES):
            p.advance(60);r=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_GaleDustProof',method='ProofGale',args='range')
            on.append(V._gale_parse(r.get('result')));shots.append(p.shot(rect,'gale_on_'+str(i)))
        with p.settings(galeDustOverlayEnabled=False):
            for i in range(2):
                p.advance(60);off.append(V._gale_parse(p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_GaleDustProof',method='ProofGale',args='range').get('result')));shots.append(p.shot(rect,'gale_off_'+str(i)))
        p.weather('Clear');a=V._gale_parse(p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_GaleDustProof',method='ProofGale',args='range').get('result'))
        p.advance(300);b=V._gale_parse(p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_GaleDustProof',method='ProofGale',args='range').get('result'))
        clear=dict(weather=p.native()['weather'],age_before=a.get('age'),age_after=b.get('age'),gap=300)
        shots.append(p.shot(rect,'gale_clear'))
    files=V._gale_files();art=on[-1].get('art')
    bad=V._gale_offences(on,off,clear,art,files,wind)
    result=judge(bad,dict(on=on,off=off,clear=clear,art=art,files=sorted(files),wind=wind,captures=shots,visual_acceptance=False,visual_command='python3 src/RimMandrake/rimflow/judge_beside.py look LeaningScrub live_game --sha <published commit> --scene sc_gale_drawing --restage "<the command that staged this scene>"'),len(on)+len(off)+2)
    if not bad:result['value']='CAPTURED'
    return result


def _walk(p,pawn,cell):
    """Actual ordinary Goto, bounded by arrival; a command's OK is not arrival."""
    import scene_cond as c
    old=p.native([pawn]);need(len(old['pawns'])==1,'reset lane lost its original actor')
    if [old['pawns'][0]['x'],old['pawns'][0]['z']]!=list(cell):
        p.call('jawa/ordered_job',pawnId=pawn,jobDef='Goto',targetAX=cell[0],targetAZ=cell[1],waitTicks=0)
        try:result=FLIGHTS.run(p,p.s,until=(c.value('thing:'+pawn,'positionInt.x')==cell[0]) & (c.value('thing:'+pawn,'positionInt.z')==cell[1]),limit=LIMIT,speed='Normal')
        except FLIGHTS.Unmeasured as ex:raise Unmeasured(str(ex)) from ex
        need(result.why=='hit' and 0<=result.tick-result.tick_from<=LIMIT,'original actor did not walk to reset lane within phase')
        p.phases.append(dict(name='reset_lane_walk',ticks=result.tick-result.tick_from,limit=LIMIT,from_tick=result.tick_from,to_tick=result.tick))
    actual=p.native([pawn]);need(len(actual['pawns'])==1 and [actual['pawns'][0]['x'],actual['pawns'][0]['z']]==list(cell),'reset lane arrival was not physically read back')
    p.call('jawa/pen_pin',pawns=pawn,includeHumanlike=True,restore=False,ticks=600000)


def _scent(p,staged):
    import check_scent as S
    s=p.s;old_aliases=dict(s._aliases);arms=[]
    try:
        for original in staged['arms']:
            arm=dict(original);name=arm['name'];animal=staged['ids'][arm['animal_alias']];person=staged['ids'].get(arm['person_alias'])
            with p.settings(modEnabled=True,leanEnabled=True,leanScentEnabled=name!='off',leanScentRange=arm['range'],stallFreezeEnabled=False,runwayBloomEnabled=False):
                p.weather('RM_ScrubWind')
                # Reposition by useful native movement, retaining original IDs.
                # These setup jobs precede the autonomous observation trace.
                person_original=staged['ids']['weather_person']
                _walk(p,person_original,staged['parking'])
                _walk(p,animal,arm['start'])
                if person is not None:_walk(p,person,arm['person'])
                # Replace bindings for this one native cast; null aliases unbind,
                # they never spawn or hide another pawn from the physical world.
                bindings={k:None for k in old_aliases};bindings.update(animal=animal,person=person)
                p.call('jawa/session',action='bind',driver=s.id,bindings=json.dumps(bindings))
                p.call('jawa/stop_job',pawnId=animal,mode='stopall')
                result=p.advance(S.PHASE_TICKS)
                rows=s._trace(s._run)
                need(isinstance(rows,list) and rows,'native scent trace absent')
                arm.update(rows=rows,tick_from=result.tick_from,tick=result.tick,animal=int(re.search(r'(\d+)$',animal).group(1)))
                arms.append(arm)
                p.call('jawa/pen_pin',pawns=animal,includeHumanlike=True,restore=False,ticks=600000)
    finally:
        bindings=dict(old_aliases,animal=None,person=None)
        p.call('jawa/session',action='bind',driver=s.id,bindings=json.dumps(bindings))
    bad=S.offences(arms)
    if any(b.startswith('UNMEASURED') for b in bad):raise Unmeasured('; '.join(bad))
    return judge(bad,dict(arms=arms),len(arms))


def read(session,staged,split=None):
    """split (split_read.Split): each weather group is one step; a group that raises loses only its own bars, and each
    later group's readings name the error (the groups share the map and its weather)."""
    import validation as V
    import split_read as SR
    from check_vaporator import characterize
    split=split or SR.Split()
    p=Port(session);out={};steps={}
    def collect(group,bars,fn,phased=True):
        from saved_phase_runtime import phase
        def step():
            try:
                with phase(session,'weather.'+group) if phased else contextlib.nullcontext():return fn()
            except Unmeasured as ex:return reading('UNMEASURED',dict(why=str(ex),worst=None,limit=0,cases=0))
        r=split.run('weather.'+group,step)
        for bar in bars:
            out[bar]=r if r is not None else split.unread(bar,'weather.'+group);steps[bar]='weather.'+group
    def calendar():
        defs=_defs(p,['BiomeDef/RM_LeaningScrub','BiomeDef/'+V.WIND_CONTROL_BIOME],'baseWeatherCommonalities',True)
        scrub=V._weather_table(defs['RM_LeaningScrub']);control=V._weather_table(defs[V.WIND_CONTROL_BIOME])
        fields=_defs(p,['WeatherDef/'+n for n in V.WIND_WEATHERS],'windSpeedFactor,windSpeedOffset')
        factors={n:(float(fields[n]['windSpeedFactor']),float(fields[n]['windSpeedOffset'])) for n in V.WIND_WEATHERS}
        rows=[];faces=[];captures=[]
        for name in V.WIND_WEATHERS:
            actual=p.weather(name);rows.append(actual)
            proof=p.call('jawa/static_call',type='RimMandrake.LeaningScrub.RM_PlantLeanProof',method='ProofLean',args='on').get('result')
            faces.append(dict(tile=actual['tile'],heading=V._geo_heading(actual['lat'],actual['lon'],*actual['substellar']),proof=proof,weather=name))
            captures.append(p.shot((staged['rect'][0]+80,staged['rect'][1]+110,70,45),'weather_'+name))
        bad=V._wind_table_offences(scrub,control)+V._wind_factor_offences(factors)+wind_offences(rows)
        return judge(bad,dict(scrub=scrub,control=control,factors=factors,actual=rows,weather_faces=faces,weather_face_faults=V._facing_offences(faces),captures=captures),len(rows))
    p.native(map_id=staged['map'])
    try:
      with p.settings(modEnabled=True,leanEnabled=True,leanPlantsEnabled=True,galeDeafenEnabled=False):
        collect('exposure',('gale_exposure',),lambda:_exposure(p,staged,V))
        collect('calendar',('weather_calendar',),calendar)
        collect('geometry',('lean_heading','plant_lean','wind_plain'),lambda:_geometry_read(p,staged,V))
        weather_faces=out['weather_calendar']['evidence'].get('weather_face_faults') or []
        if weather_faces:
            out['wind_plain']=judge(weather_faces,dict(calendar=out['weather_calendar']['evidence'],geometry=out['wind_plain']['evidence']),len(weather_faces))
        collect('gale',('gale_dust','gale_drawing'),lambda:_gale(p,staged,V))
        collect('raid',('gale_raid_weight','raid_weight'),lambda:_raid(p,V))
        collect('scent',('upwind_scent','scent'),lambda:_scent(p,staged))
        packet=getattr(session,'weather_audio_evidence',None) or os.environ.get('LSCRUB_WIND_AUDIO_EVIDENCE')
        collect('audio',('wind_audio','wind_sound'),lambda:audio(packet))
        def vaporator():
            characterization=characterize(p.call)
            return reading(characterization['outcome'],characterization)
        collect('vaporator',('wind_vaporator',),vaporator,phased=False)      # no declared phase group, as before
        for result in out.values():result['evidence']['phase_clock']=list(p.phases)
        return split.mark(out,steps)
    finally:
        p.call('jawa/set_current_map',mapId=staged['map'])
        p.call('jawa/weather_set',weather='Clear',lockWeather=False)
