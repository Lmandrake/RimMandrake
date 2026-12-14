"""Scene-library adapter for the joined colony bay; read never stages a scene.

All fixture IDs come from stage readbacks or independent cell censuses. Setup
uses the same scene session's paused bridge hands; no second transport or game.
"""
import json
import colony_walk as W

SIZE=(96,96)
DISTURBS=['wind']
INTERFERERS=['fire','hostile','downed','error','weather']
READS_NEEDS=True

import cast_capability as CAP


class Port:
    def __init__(self,session,rect=None):self.session=session;self.rect=rect
    ABLE=CAP.ABLE
    def call(self,tool,**args):
        if tool=='jawa/mod_settings_field' and args.get('action')=='set':args['driver']=self.session.id
        return CAP.look(self,self.session,tool,args)
    _disabled=staticmethod(CAP.disabled)
    def advance(self,ticks):
        W.require(0<ticks<=W.LIMIT,'invalid declared phase step')
        import loaded_map_flights
        result=loaded_map_flights.run(self,self.session,until=ticks,limit=ticks+60,speed='Normal')
        W.require(result.why=='hit' and result.tick-result.tick_from==ticks,'scene clock stopped or overran: '+str(result))
    def save(self,name):
        W.checked(self,'rimworld/save_game',saveName=name)
        digest,why=self.session._fixture_sha(name)
        W.require(digest,'actual colony save unreadable: '+str(why))
        self._copy_branch_stage(name)
        return digest
    def _copy_branch_stage(self,name,map_id=None):
        # A branch of a registered range retains its real map kind. An
        # unregistered source is never promoted to a stage by this adapter.
        import scene_stations
        world=self.session.W;state=world.stage_state(self.session.key)
        if state is None:return False
        original=scene_stations.Stage.from_json(state)
        native=W.checked(self,'jawa/map_info')
        W.require(map_id is None or native.get('mapId')==map_id,'sealed branch is not on its original current map')
        W.require(original.size==(native.get('sizeX'),native.get('sizeZ')),'actual branch map size differs from registered stage')
        branch=scene_stations.Stage(name,original.kind,original.size,original.stations)
        world.stage_made(name,branch.to_json());return True
    def mark_saved_branch(self,name,sha,map_id):
        digest,why=self.session._fixture_sha(name)
        W.require(digest==sha and digest,'sealed branch bytes changed: '+str(why))
        return self._copy_branch_stage(name,map_id)
    def reload(self,name):
        s=self.session
        # The load drops the range pins: the mark holds the driver's renewal until the restore arms them again, as
        # scene_modcheck's reload does (sweetline_economy and runway_ecology, Steve1 rehearsal 49, 2026-12-13).
        s.range_quiet_down=name
        W.checked(self,'jawa/calm_profile',action='leave',driver=s.id)
        if s._insession:s._end_hand('close',s.id);s._insession=False
        s._load({'did':[]},name,s._receipt('range.colony.reload'))
        s._settle({'did':[]},name)
        restore=getattr(s,'range_restore_scene',None)
        if callable(restore):
            restore();s.range_quiet_down=None
            return
        s._arm({'did':[]},s.contract,s._receipt('range.colony.rearm'))
        pins=W.checked(self,'jawa/range_environment',action='arm',driver=s.id,time=True,temperature=True)
        W.require(pins.get('timePinned') is True and pins.get('temperaturePinned') is True,'range environmental pins did not re-arm')
        rows=W.checked(self,'jawa/list_pawns',limit=10000).get('pawns')
        W.require(isinstance(rows,list) and self.rect,'range cast/active bay unread after load')
        x,z,w,h=self.rect
        W.require(all(type(p.get('x')) is int and type(p.get('z')) is int for p in rows),'range cast positions unread')
        held=[p['id'] for p in rows if not(x<p['x']<x+w-1 and z<p['z']<z+h-1)]
        from range_maps import verify_calm
        calm=W.checked(self,'jawa/calm_profile',action='arm',driver=s.id,
                       spec=json.dumps(dict(profile='standard',version=1,clear=False,weather='Clear',holdNeeds=','.join(held))))
        try:
            verify_calm(calm,bool(held),weather=True)
        except ValueError as error:
            raise W.Unmeasured(str(error)) from error
        s.range_quiet_down=None


class ContextPort:
    """Existing validation context transport; the outer scene owns recovery."""
    def __init__(self,context):self.context=context
    def call(self,tool,**args):return self.context.bridge_call(tool,**args)
    def advance(self,ticks):
        import loaded_map_flights
        loaded_map_flights.require_clear(self)
        self.context.wait_ticks(ticks)
    def save(self,name):return W.checked(self,'rimworld/save_game',saveName=name)
    def reload(self,name):return W.checked(self,'rimworld/load_game_ready',saveName=name,timeoutMs=240000,readiness='mapData',pauseIfNeeded=True)


def _ids(made):
    rows=made if isinstance(made,list) else [made]
    W.require(all(getattr(x,'id',None) and getattr(x,'state','ok')=='ok' for x in rows),'scene staging did not read actual fixture IDs')
    return [x.id for x in rows]


def stage(session,bay):
    x,z,w,h=bay['rect'];W.require(w>=SIZE[0] and h>=SIZE[1],'joined colony requires its declared 96x96 bay')
    at=lambda dx,dz:(x+dx,z+dz)
    port=Port(session,bay['rect'])
    info=W.checked(port,'jawa/map_info')
    W.require(info.get('sizeX')==250 and info.get('sizeZ')==250,'saved-colony contract requires the actual 250x250 map')
    W.assert_identity_defs(port)
    things={
        'hand_bench':dict(thing='HandTailoringBench',stuff='Steel',at=at(20,25)),
        'electric_bench':dict(thing='ElectricTailoringBench',stuff='Steel',at=at(23,48)),
        'stove':dict(thing='FueledStove',stuff='Steel',at=at(20,31)),
        'turbine':dict(thing='WindTurbine',at=at(28,55)),
        'beds':dict(thing='Bed',stuff='WoodLog',at=[at(4+(i%8)*3,4+(i//8)*3) for i in range(40)]),
        'conduits':dict(thing='PowerConduit',at=[at(25,dz) for dz in range(48,55)]),  # ends below the turbine (dx 25..31, dz 55..56); a conduit under it is wiped on load
        'lane_walls':dict(thing='Wall',stuff='BlocksGranite',at=[at(dx,dz) for dx in range(35,64) for dz in (14,18)])}
    cast=dict(
        colonists=dict(kind='Colonist',at=[at(6+i%8,21+i//8) for i in range(40)],faction='player'),
        coat_a=dict(kind='Muffalo',at=at(10,38),faction='player'),
        coat_b=dict(kind='Muffalo',at=at(16,38),faction='player'),
        stamper=dict(kind='RM_Thunderstep',at=at(26,77),faction='player'))
    prefix='ls_colony_'+str(x)+'_'+str(z)+'_'
    all_made=session.stage(cast={prefix+k:v for k,v in cast.items()},
        things={prefix+k:v for k,v in things.items()},terrain=dict(soil=dict(terrain='Soil',rect=(x+1,z+1,w-2,h-2)),
            supply_route=dict(terrain='Concrete',rect=(x+2,z+26,28,2)),
            claim_route=dict(terrain='Concrete',rect=(x+12,z+54,14,2))))
    made={key:all_made[prefix+key] for key in list(cast)+list(things)}
    m={k:_ids(made[k])[0] for k in ('hand_bench','electric_bench','stove','turbine','coat_a','coat_b','stamper')}
    m['colonists']=_ids(made['colonists']);m['rect']=list(bay['rect'])
    # Read skills on actual generated colonists; never manufacture a capable job.
    batch=W.checked(port,'jawa/get_pawns_batch',pawns=','.join(m['colonists']))
    eligible=[]
    for row in batch.get('rows',[]):
        pawn=row.get('pawn') or {};skills={s.get('skill'):s for s in pawn.get('skills',[])}
        if row.get('ok') and all(k in skills and not skills[k].get('disabled') for k in ('Crafting','Plants','Cooking')):eligible.append(pawn.get('thingId'))
    W.require(eligible,'fixture generated no colonist capable of real plants/craft/cook work')
    m['worker']=eligible[0];m['hauler']=next(pid for pid in m['colonists'] if pid!=m['worker'])
    for skill in ('Plants','Crafting','Cooking'):
        W.checked(port,'jawa/set_pawn_skill',pawn=m['worker'],skill=skill,level=20)
    # Ordinary player work-tab policy: reserve the two declared ready coats
    # for their rubbing jobs rather than a concurrent colonist shearing job.
    for pid in m['colonists']:
        priority=W.checked(port,'jawa/set_work_priority',pawnId=pid,workType='Handling',priority=0)
        W.require(priority.get('readBack')==0,'Handling work-tab policy did not read back off')
    for pid in m['colonists']+[m['coat_a'],m['coat_b'],m['stamper']]:
        for need in ('Food','Rest'):
            W.checked(port,'jawa/pawn_need',pawn=pid,action='need',need=need,level=1.)
    for key in ('coat_a','coat_b'):
        W.checked(port,'jawa/comp_set',thing=m[key],comp='CompShearable',member='fullness',value='1')
    # The walk measures explicitly ordered inputs, not competing automatic
    # refuelers taking the saved mixed stack or the first claim's output.
    W.checked(port,'jawa/comp_set',thing=m['stove'],comp='CompRefuelable',member='allowAutoRefuel',value='false')
    plants={'craft_tree':('RM_SweetlineTree',at(12,38)),
            'bank_tree':('RM_SweetlineTree',at(18,38)),
            'claim_a':('RM_VenomvineThicket',at(16,56)),
            'claim_b':('RM_VenomvineThicket',at(19,56)),
            'twitcher':('RM_TwitcherVenomvine',at(45,16))}
    for key,(kind,(px,pz)) in plants.items():
        W.checked(port,'jawa/set_plants',ops=f'{kind}:{px},{pz},1,1',growth=1.,density=1.,clearFirst=False)
        rows=W.checked(port,'jawa/list_things',defName=kind,rect=f'{px},{pz},1,1').get('things',[])
        W.require(len(rows)==1 and rows[0].get('id'),'planted fixture identity unread: '+key)
        m[key]=rows[0]['id']
    W.checked(port,'jawa/set_plants',ops=';'.join(f'RM_VenomvineThicket:{x+dx},{z+dz},1,1'
        for dx in range(14,21) for dz in (57,58)),growth=1.,density=1.,clearFirst=False)
    # Stage one legal stack per source cell; each positive count is read back.
    sources={'fiber':('RM_FuzzFiber',80,at(8,30)), 'wood':('WoodLog',1,at(18,32)),
             'cane':(W.CANE,1,at(17,32)), 'rice':('RawRice',75,at(22,32)),
             'rice_b':('RawRice',75,at(23,32)),
             'arm_item':('RM_VisslerArm',1,at(8,33)),
             'expedition_0':('Steel',2,at(57,16)),
             'expedition_1':('Steel',3,at(60,16)),
             'expedition_2':('Steel',4,at(62,16))}
    for key,(kind,count,(px,pz)) in sources.items():
        W.checked(port,'jawa/spawn_batch',ops=f'{kind}:{px},{pz},{count}')
        rows=W.checked(port,'jawa/list_things',defName=kind,rect=f'{px},{pz},1,1').get('things',[])
        W.require(len(rows)==1 and rows[0].get('stackCount')==count,'initial stack count/identity unread: '+key)
        m[key]=rows[0]['id']
    W.checked(port,'jawa/spawn_batch',ops=';'.join(f'MealSurvivalPack:{x+5+i%8},{z+65+i//8},10' for i in range(40)))
    # Restrict ordinary work to the safe settlement. A forced scoped expedition
    # may leave the area; autonomous wandering must not stroll into the lane.
    label='LS_colony_'+str(x)+'_'+str(z)
    W.checked(port,'jawa/new_allowed_area',label=label)
    W.checked(port,'jawa/paint_area',area=label,ops=f'{x+2},{z+2},30,82',value=True,clearAreaFirst=True)
    for pid in m['colonists']:
        restriction=W.checked(port,'jawa/set_player_settings',pawnId=pid,area=label)
        W.require(restriction.get('area')==label,'ordinary allowed-area setter did not read back its actual label')
    all_pawns=m['colonists']+[m['coat_a'],m['coat_b'],m['stamper']]
    pinned=W.checked(port,'jawa/pen_pin',pawns=','.join(all_pawns),includeHumanlike=True,restore=False,ticks=600000)
    W.require({p.get('pawn') for p in pinned.get('pawns',[]) if p.get('job')=='Wait'}==set(all_pawns),'fixture cast did not take native waiting jobs')
    commit=W.checked(port,'jawa/map_commit')
    size=commit.get('mapSize',{});W.require(size.get('x')==250 and size.get('z')==250,'saved-colony contract map size changed during staging')
    days=W.checked(port,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_LeaningScrubSettings',action='get',field='smotherDays').get('value')
    days=float(days)
    W.require(120<=days<=600,'actual smother duration setting outside its supported range')
    m.update(expeditions=[m['expedition_'+str(i)] for i in range(3)],home=list(at(12,24)),
             ingredient_cell=list(at(18,26)),proof_scale=.1/days,
             capture_events=100000,capture_objects=100000)
    return dict(name=bay['name'],manifest=m,rect=list(bay['rect']),bay_pawns=all_pawns)


def read(session,staged,port=None):
    # Existing original identities only. No call to stage, spawn, set_plants,
    # coat setters, needs setters, job completion helpers or resource writers.
    m=staged['manifest'];port=Port(session,m.get('rect')) if port is None else port
    for pid in m.get('colonists',[]):
        if pid:W.checked(port,'jawa/stop_job',pawnId=pid,mode='stopall')
    result=W.run(port,m)
    return {'colony_walk':dict(value=result['outcome'],evidence=result)}


def from_context(context,staged):
    m=staged.get('manifest',staged)
    port=getattr(context,'colony_walk_port',None) or ContextPort(context)
    for pid in m.get('colonists',[]):
        if pid:W.checked(port,'jawa/stop_job',pawnId=pid,mode='stopall')
    return W.run(port,m)
