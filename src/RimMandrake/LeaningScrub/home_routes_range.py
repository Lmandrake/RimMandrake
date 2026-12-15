"""Quiet-range route station; setup runs once and read uses saved original IDs."""
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
import home_routes_protocol as P
import loaded_map_flights as FLIGHTS
from colony_walk_range import Port as ReloadPort

SIZE=(64,56)
DISTURBS=['none']
INTERFERERS=['fire','hostile','downed','error','weather']
READS_NEEDS=True


class Port(ReloadPort):
    def reload(self,name):
        super().reload(name)
        # Opening the new native session clears its bindings. Preserve the
        # original saved identities; otherwise its standard job taps vanish.
        import scene_names
        scene_names._bind(self.session,self.session._receipt('range.route.rebind'),list(self.session._aliases))

    def play(self,ticks,names):
        try:flight=FLIGHTS.require_clear(self)
        except FLIGHTS.Unmeasured as error:raise P.Unmeasured(str(error)) from error
        self.flight_checks=getattr(self,'flight_checks',[])+[flight]
        from scene import cond
        tracks=[cond.track(pair[0],pair[1]) for pair in names.values() if pair is not None]
        result=self.session.run(until=ticks,limit=ticks+60,speed='Normal',record=tracks)
        P.require(result.why=='hit','route clock did not finish its declared interval: '+str(result))
        rows=[json.loads(s) for s in Path(result.trace).read_text().splitlines() if s]
        # Explicit value-track names use the actual thing target; translate only
        # their names into this fixture's saved aliases. Values remain native.
        rename={pair[0]+'.'+pair[1]:name for name,pair in names.items() if pair is not None}
        for row in rows:
            if row.get('rec')=='track' and row.get('name') in rename:row['name']=rename[row['name']]
        return dict(tick_from=result.tick_from,tick=result.tick,rows=rows,trace=result.trace,flight_preflight=flight)


SWITCHES=[('RimMandrake.EnvironmentalHazards.RM_RouteSettings','enabled'),('RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings','bodySizeBarrierEnabled'),('RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings','contactVenomEnabled'),('RimMandrake.LeaningScrub.RM_LeaningScrubSettings','modEnabled'),('RimMandrake.LeaningScrub.RM_LeaningScrubSettings','venomvinePassabilityEnabled')]


def _ids(value):
    rows=value if isinstance(value,list) else [value]
    P.require(rows and all(getattr(r,'id',None) and getattr(r,'state','ok')=='ok' for r in rows),'stage omitted actual original fixture identity')
    return [r.id for r in rows]


def stage(session,bay):
    x,z,w,h=bay['rect'];P.require(w>=SIZE[0] and h>=SIZE[1],'route bay is smaller than its declared fixture')
    port=Port(session,bay['rect']);at=lambda dx,dz:(x+dx,z+dz)
    info=P.checked(port,'jawa/map_info');P.require(info.get('sizeX')==250 and info.get('sizeZ')==250,'route contract requires actual250x250 map')
    prefix=f'ls_route_{x}_{z}_';gate=at(28,40);shortcut=at(28,14)
    cast={prefix+'worker':dict(kind='Colonist',faction='player',at=at(8,14)),
          prefix+'other':dict(kind='Colonist',faction='player',at=at(10,18)),
          prefix+'large':dict(kind='Muffalo',faction='player',at=at(8,24))}
    walls=[at(28,dz) for dz in range(1,h-1) if dz not in (14,15,40)]
    things={prefix+'divider':dict(thing='Wall',stuff='BlocksGranite',at=walls),
            prefix+'gate':dict(thing='Door',stuff='Steel',at=gate),
            prefix+'source':dict(thing='Steel',at=at(48,14))}
    made=session.stage(cast=cast,things=things,terrain=dict(
        soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2)),
        developed=dict(terrain='Concrete',rect=(x+2,z+37,w-4,6))))
    actors={k:_ids(made[prefix+k])[0] for k in ('worker','other','large')}
    source=_ids(made[prefix+'source'])[0]
    # The one original stack is not refilled in a reading. Every branch restores
    # the same saved baseline, preserving actual counts and identity.
    initial=P.checked(port,'jawa/list_things',defName='Steel',rect=f'{x+48},{z+14},1,1')
    stacks=[r for r in initial.get('things',[]) if r.get('id')==source]
    P.require(len(stacks)==1 and stacks[0].get('stackCount',0)>0,'actual source stack unread')
    hazards=[]
    for i,cell in enumerate((shortcut,at(28,15))):
        px,pz=cell
        P.checked(port,'jawa/set_plants',ops=f'RM_VenomvineThicket:{px},{pz},1,1',growth=1.,density=1.,clearFirst=False)
        rows=P.checked(port,'jawa/list_things',defName='RM_VenomvineThicket',rect=f'{px},{pz},1,1').get('things',[])
        P.require(len(rows)==1 and rows[0].get('id'),'original mature route hazard unread')
        hazards.append(dict(id=rows[0]['id'],alias=prefix+'hazard_'+str(i),cell=list(cell)))
    stockpile=(x+4,z+12,3,3)
    zone=P.checked(port,'jawa/map_zones',action='createZone',zoneType='stockpile',rect=','.join(map(str,stockpile)))
    P.require(zone.get('refusedCount')==0 and zone.get('created'),'actual stockpile geometry refused')
    settings=P.checked(port,'jawa/storage_settings',target=zone['created'],priority='Critical',disallowAll=True,allow='Steel')
    P.require(not settings.get('refused') and settings.get('allowedCountAfter')==1,'stockpile Steel filter did not read back')
    for key,pawn in actors.items():
        for need in ('Food','Rest'):P.checked(port,'jawa/pawn_need',pawn=pawn,action='need',need=need,level=1.)
        if key!='large':
            # Port.call gives a backstory-disabled hauler an ordinary backstory (colony_walk_range.Port.ABLE).
            priority=port.call('jawa/set_work_priority',pawnId=pawn,workType='Hauling',priority=1,manualPriorities=True)
            P.require(priority.get('success') is True and priority.get('readBack')==1,'generated colonist cannot do ordinary Hauling')
    capability_fixes=list(getattr(port,'capability_fixes',[]))
    P.checked(port,'jawa/pen_pin',pawns=','.join(actors.values()),includeHumanlike=True,restore=False,ticks=600000)
    P.checked(port,'jawa/set_forbidden',rect=f'{gate[0]},{gate[1]},1,1',forbidden=False)
    P.checked(port,'jawa/set_forbidden',rect=f'{x+48},{z+14},1,1',forbidden=False)
    P.checked(port,'jawa/map_commit')
    # The threshold is read from the shipped authored def, never a guessed
    # engine default. The runtime test separately checks loaded definitions.
    import xml.etree.ElementTree as ET
    candidates=[];contact=[]
    for file in (HERE.parent/'EnvironmentalHazards/Defs').rglob('*.xml'):
        tree=ET.parse(file)
        for node in tree.getroot():
            if node.findtext('defName')=='RM_VenomvineThicket':
                for index,comp in enumerate(node.findall('./comps/li')):
                    if comp.get('Class','').endswith('RM_CompProperties_BodySizeBarrier'):
                        candidates.append((index,float(comp.findtext('blockBodySize'))))
                    if comp.get('Class','').endswith('CompProperties_ContactVenom'):contact.append(index)
    P.require(len(candidates)==1,'authored thicket physical threshold unread')
    P.require(len(contact)==1,'authored thicket contact comp unread')
    index,threshold=candidates[0]
    loaded=P.checked(port,'jawa/read_paths',of='def:ThingDef/RM_VenomvineThicket',path=f'comps[{index}].blockBodySize')
    values=loaded.get('values',[])
    P.require(len(values)==1 and values[0].get('state')=='ok' and float(values[0]['v'])==threshold,'loaded physical threshold differs from authored def')
    for field in ('avoidRoutine','minGrowth'):
        value=P.checked(port,'jawa/read_paths',of='def:ThingDef/RM_VenomvineThicket',path=f'comps[{contact[0]}].{field}').get('values',[])
        P.require(len(value)==1 and value[0].get('state')=='ok','loaded thicket contact property unread: '+field)
        actual=value[0]['v']
        P.require(str(actual).lower()=='true' if field=='avoidRoutine' else 0<=float(actual)<=1,'loaded thicket is not a mature routine hazard')
    for field in ('contactVenomScratchMultiplier','hazardDamageMultiplier'):
        scalar=P.checked(port,'jawa/mod_settings_field',typeName='RimMandrake.EnvironmentalHazards.RM_EnvironmentalHazardsSettings',action='get',field=field)
        P.require(float(scalar.get('value',0))>0,'actual armed-contact multiplier must be positive')
    manifest=dict(capability_fixes=capability_fixes,actors=actors,alias={k:prefix+k for k in actors},hazards=hazards,rect=list(bay['rect']),source=source,
        source_cell=list(at(48,14)),count=stacks[0]['stackCount'],home=list(at(8,14)),gate=list(gate),stockpile=list(stockpile),
        destination=list(at(44,14)),free_large=list(at(12,24)),threshold=threshold)
    return dict(name=bay['name'],manifest=manifest,bay_pawns=list(actors.values()),rect=list(bay['rect']))


def read(session,staged):
    m=staged['manifest'];journey=P.Journey(Port(session,m['rect']),m)
    try:
        # the range holds contactVenomEnabled off while it stages (range.json hold_settings) and lifts the hold before
        # the reads: the switches are read here, under the settings the scene reads with, not at staging
        for type_,field in SWITCHES:
            switch=P.checked(journey.p,'jawa/mod_settings_field',typeName=type_,action='get',field=field)
            P.require(str(switch.get('value')).lower()=='true','route reading requires enabled '+field)
        result=journey.run()
    except (P.Unmeasured,P.Failed) as exc:
        result=dict(outcome='UNMEASURED' if isinstance(exc,P.Unmeasured) else 'FAIL',worst=None,limit=0,
            cases=sum(len(r.get('frames',[])) for r in journey.record),why=str(exc),branches=journey.record)
    result['global_flight_preflights']=getattr(journey.p,'flight_checks',[])
    print('route station worst=%s; limit=0; cases=%s'%(result.get('worst'),result.get('cases')),flush=True)
    return {bar:dict(value=result['outcome'],evidence=result) for bar in P.BARS}
