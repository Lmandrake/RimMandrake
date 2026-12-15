"""Offline protocol challenges; these records establish no live outcome."""
import copy
import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace
import stall_forms_producer as P
import stall_forms_range as R


def pawn(identity,x=0,**values):
    row=dict(id=identity,present=True,pawn=True,x=x,z=0,count=1,dead=False,downed=False,wild=True,animal=True,
        grounded=True,body_size=.2,awake=True,mental=False,food=1.,rest=1.,moving=False,hidden=False,cover=False,lee=False,
        open_neighbors=8,reachable_neighbors=8,job='Wait',job_id='1',forced=False,toil_index=0,toil_left=1000)
    row.update(values);return row


def frame(tick=0,**values):
    row=dict(tick=tick,map=1,objects=[pawn('a'),pawn('p',x=5)],pairs=[dict(actor='a',prey='p',reachable=True,acceptable=True)],
        weather='RM_Stall',settings=dict(modEnabled=True,stallFreezeEnabled=True,stallFreezeMaxBodySize=.5,
        stallHuntEnabled=True,rippleEnabled=True,sleeperEnabled=True,smotherCraftEnabled=True,smotherDays=120,
        contactVenomEnabled=True,hazardDamageMultiplier=1.,contactVenomScratchMultiplier=1.))
    row.update(values);return row


def record():
    frames=[frame(),frame(6000)]
    return dict(roles=dict(actor='a',prey='p'),frames=frames,
        phases=[dict(name='observed',tick_from=0,tick_to=6000,limit=6000)],
        edge=dict(schema=1,source='native_stall_forms',capture='test',active=False,complete=True,failure=None,
            install_errors=[],roles=dict(actor='a',prey='p'),frame=copy.deepcopy(frames[-1]),events=[dict(kind='native_job_tick',actor='a',tick=1,sequence=1)]))


def grounded_frame():
    f=frame();f.update(game_version='1.7.5028 rev893',game_assembly_mvid='6f7d697f-4f6a-4a0f-8b3d-f49f2df13554',hunt_pass_interval=500,hunt_search_radius=45.,ticks_per_year=3600000)
    h=f['objects'][0];h.update(**{'def':'RM_Zellik'},stall_hunter=True,hunt_max_body_size=.65,predator=True,flight_capable=True,body_size=.9,health=[],mood_need_present=False,
        food_category='Fed',rest_category='Rested',job='Wait_Wander',job_start=0,job_expiry=-1,job_tag='Misc',mind_idle=False,
        job_try_start_flying=False,job_keep_flying=False,job_flying=False,occupied=[65,23,1,1],x=65,z=23,queued=[],biological_ticks=1000000,biological_rate=1.)
    f['objects'][1].update(**{'def':'Hare'},flight_capable=False,health=[],occupied=[65,58,1,1],x=65,z=58)
    safe=('Wait','Wait_Wander','PredatorHunt','Ingest','Flee','FleeAndCower','LayDown')
    f['job_defs']=[dict(def_=name,try_start_flying=False,keep_flying=False,idle=name=='Wait',never_flee=name=='PredatorHunt') for name in safe]+[
        dict(def_=name,try_start_flying=True,keep_flying=False,idle=False,never_flee=False) for name in ('AttackMelee','GotoWander')]
    for row in f['job_defs']:row['def']=row.pop('def_')
    return f


class Bridge:
    def __init__(self,packet):self.packet=packet;self.calls=[]
    def call(self,tool,**args):
        self.calls.append((tool,args));return dict(success=True,result=json.dumps(self.packet))


class MaterialPort:
    """Bridge protocol world, not a model that decides any mod behavior."""
    def __init__(self,fault=None):
        self.fault=fault;self.tick=0;self.calls=[];self.steps=[];self.settings={};self.roles={};self.active=False;self.events=[];self.pending=None;self.products=[]
        self.m={k:k for k in ('worker','bench','tree_a','tree_b','coat_a','coat_b','claim_stand')}
        self.m.update(fuzz=['fuzz'],event_limit=100000,object_limit=100000,blanket_cells=[[8,8],[9,9]])
        self.objects={k:pawn(k,flight_capable=False,job='Wait') for k in ('worker','coat_a','coat_b')}
        for k in ('bench','tree_a','tree_b','claim_stand','fuzz'):self.objects[k]=dict(id=k,present=True,x=0,z=0,count=1,harvestable=True)
        self.bank={'tree_a':0,'tree_b':0};self.counts={};self.ecap=None;self.ecap_before=None

    def event(self,kind,**values):self.events.append(dict(sequence=len(self.events)+1,tick=self.tick,kind=kind,**values))

    def native_frame(self):
        value=frame(self.tick);value['objects']=[copy.deepcopy(self.objects.get(i,dict(id=i,present=False))) for i in dict.fromkeys(list(self.roles.values())+self.products)]
        value['claim_policy']=dict(default_days=120,min_days=120,max_days=600,pass_interval=2500)
        value['blanket_recipe']=dict(def_='RM_Make_SmotherBlanket',ingredients=[dict(defs=['RM_FuzzFiber'],count=40.),dict(defs=['RM_SweetlineWool'],count=15.)])
        value['blanket_recipe']['def']=value['blanket_recipe'].pop('def_');return value

    def snapshot(self):
        rows=[dict(id=kind,def_=kind,family='items',count=count) for kind,count in self.counts.items() if count]
        for row in rows:row['def']=row.pop('def_')
        rows += [dict(id=tree+':bank',def_='RM_SweetlineTree',family='bank',fraction=number,count=1) for tree,number in self.bank.items()]
        return dict(map=1,tick=self.tick,objects=rows)

    def call(self,tool,**args):
        self.calls.append((tool,copy.deepcopy(args)))
        if tool=='jawa/mod_settings_field':
            if args['action']=='set':self.settings[args['field']]=args['value'].lower()=='true'
            return dict(success=True,value=self.settings.get(args['field'],False))
        if tool=='jawa/static_call':
            if args['type']==P.EDGE:
                if args['method']=='Begin':
                    header,roles=args['args'].split(';');self.capture=header.split(',')[0];self.roles=dict(p.split('=') for p in roles.split(','));self.active=True;self.events=[]
                if args['method']=='Stop':self.active=False
                return dict(success=True,result=json.dumps(dict(schema=1,source='native_stall_forms',capture=self.capture,roles=self.roles,active=self.active,
                    complete=True,failure=None,install_errors=[],frame=self.native_frame(),events=self.events)))
            if args['type']==P.ECONOMY.EXPORT:
                if args['method']=='Begin':self.ecap=args['args'].split(',')[0];self.ecap_before=self.snapshot()
                return dict(success=True,result=json.dumps(dict(schema=1,source='production',capture=self.ecap,active=args['method']!='Stop',complete=True,failure=None,before=self.ecap_before,after=self.snapshot(),events=[])))
            raise AssertionError('unexpected helper call '+str(args))
        if tool=='jawa/bill_add':return dict(success=True)
        if tool=='jawa/do_bill_now':
            args=dict(pawnId=args['pawnId'],jobDef='DoBill',targetAId=args['billGiverId']);tool='jawa/ordered_job'
        if tool=='jawa/ordered_job':
            actor=args['pawnId'];self.objects[actor]['job']=args['jobDef'];self.pending=(self.tick+30,copy.deepcopy(args))
            self.event('job_start',actor=actor,job=args['jobDef'],job_id=str(self.tick),target=args.get('targetAId'))
            return dict(success=True)
        raise AssertionError('unimplemented bridge tool '+tool)

    def advance(self,ticks):
        self.steps.append(ticks);self.tick+=ticks
        if self.pending is None or self.pending[0]>self.tick:return
        _,request=self.pending;self.pending=None;job=request['jobDef'];actor=request['pawnId'];target=request.get('targetAId')
        if job=='Harvest':
            resource,number=('RM_FuzzFiber',80) if target=='fuzz' else ('RM_SweetlineWool',25)
            self.counts[resource]=self.counts.get(resource,0)+number
            if target in self.bank:self.bank[target]=0
            self.objects[target]['present']=False if target=='fuzz' else True
            if self.fault!='missing_harvest':self.event('plant_collected',actor=actor,plant=target,mode='Harvest',job='Harvest')
        elif job=='RM_ScratchOnSweetline':
            if self.fault!='missing_bank':self.bank[target]+=5
        elif job=='DoBill':
            self.counts['RM_FuzzFiber']-=40;self.counts['RM_SweetlineWool']-=15;self.counts['RM_SmotherBlanket']=self.counts.get('RM_SmotherBlanket',0)+1
            identity='blanket'+str(len(self.products)+1);self.products.append(identity);self.objects[identity]=dict(id=identity,present=True,x=0,z=0,count=1)
            if self.fault!='missing_product':self.event('recipe_product',actor=actor,product=identity,**{'def':'RM_SmotherBlanket'},count=1,recipe='RM_Make_SmotherBlanket',job='DoBill')
        elif job=='HaulToCell':self.objects[target].update(x=request['targetBX'],z=request['targetBZ'])
        else:raise AssertionError(job)
        self.objects[actor]['job']='Wait'


class StageSession:
    game='ArchSmall'
    def __init__(self):self._aliases={};self.objects={};self.calls=[];self.stages=[]
    def stage(self,**spec):
        import scene_names as native_scene
        with patch.object(native_scene,'_refuse_cut'):
            native_scene._plan_stage(self,spec.get('cast'),spec.get('things'),spec.get('terrain'),None)
        self.stages.append(spec);made={}
        for group in ('cast','things'):
            for key,value in spec.get(group,{}).items():
                identity='native_'+key;x,z=value['at'];kind=value.get('kind') or value['thing']
                self.objects[identity]=dict(id=identity,def_=kind,x=x,z=z,present=True,pawn=group=='cast',grounded=True,flight_capable=False,dead=False)
                self._aliases[key]=identity;made[key]=SimpleNamespace(id=identity,state='ok')
        return made
    def _look(self,tool,**args):
        self.calls.append((tool,args))
        if tool=='jawa/set_plants':
            for op in args['ops'].split(';'):
                name,cell=op.split(':');x,z,_,_=map(int,cell.split(','));identity='plant_'+str(len(self.objects))
                self.objects[identity]=dict(id=identity,def_=name,x=x,z=z,present=True,pawn=False,growth=args['growth'])
        elif tool=='jawa/list_things':
            x,z,_,_=map(int,args['rect'].split(','));return dict(success=True,isCompleteList=True,things=[dict(row,stackCount=row.get('count',1)) for row in self.objects.values() if row['def_']==args['defName'] and row['x']==x and row['z']==z])
        elif tool=='jawa/get_pawns_batch':return dict(success=True,rows=[dict(ok=True,pawn={'skills':[dict(skill=s,disabled=False) for s in ('Plants','Crafting')]})])
        elif tool=='jawa/set_work_priority':return dict(success=True,readBack=args['priority'])
        elif tool=='jawa/pen_pin':return dict(success=True,pawns=[dict(pawn=i,job='Wait') for i in args['pawns'].split(',')])
        elif tool not in ('jawa/pawn_need','jawa/pawn_health','jawa/comp_set','jawa/set_pawn_skill','jawa/map_commit'):raise AssertionError(tool)
        return dict(success=True)


class StageProbe:
    def __init__(self,port,manifest):self.port=port;self.manifest=manifest
    def begin(self,label,roles):
        rows=[copy.deepcopy(self.port.session.objects[i]) for i in roles.values()]
        for row in rows:
            if row['def_']=='RM_SleeperVenomvine':row['sleeper_properties']=dict(min_body_size=.5,wake_radius=1.5,wake_damage=6.)
        return dict(objects=rows)


class VariantSession(StageSession):
    id='owned_driver'
    def __init__(self):
        super().__init__();self.roles={};self.active=False;self.queued={};self.saved=[]
        self.key='b';self.live_stage=None;self.stage_records={}
        self.W=SimpleNamespace(stage_state=lambda key:self.live_stage,stage_made=lambda name,text:self.stage_records.__setitem__(name,text))
    def _fixture_sha(self,name):return ('a'*64,None)
    def _look(self,tool,**args):
        if tool=='jawa/map_info':return dict(success=True,mapId=1,sizeX=250,sizeZ=250)
        import loaded_map_flights as F
        if tool=='jawa/mod_settings_field':
            if not hasattr(self,'settings'):self.settings={}
            if args['action']=='set':self.settings[args['field']]=args['value'].lower()=='true'
            return dict(success=True,value=self.settings.get(args['field'],False))
        if tool=='jawa/static_call':
            if args['type']==F.EDGE:
                pawns=[dict(id=i,flying=False,flight_capable=r['def_']=='RM_Zellik') for i,r in self.objects.items() if r['pawn']]
                return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=0,current_map=1,maps=[dict(mapId=1,pawns=pawns)])))
            if args['method']=='Begin':
                self.capture=args['args'].split(';')[0].split(',')[0];self.roles=dict(p.split('=') for p in args['args'].split(';')[1].split(','));self.active=True
            if args['method']=='Stop':self.active=False
            f=grounded_frame();f.update(lean_applies=True,wind_x=1.,wind_z=0.)
            h,p=f['objects'];h.update(id=self.roles['actor'],x=self.objects[self.roles['actor']]['x'],z=self.objects[self.roles['actor']]['z'],occupied=[82,28,1,1],meat_def='NativeMeat',queued=self.queued.get(self.roles['actor'],[]))
            p.update(id=self.roles['prey'],x=82,z=57,occupied=[82,57,1,1]);f['tick']=0
            return dict(success=True,result=json.dumps(dict(schema=1,source='native_stall_forms',complete=True,install_errors=[],active=self.active,frame=f)))
        if tool=='jawa/ordered_job':
            if args.get('queue'):
                jobs=self.queued.setdefault(args['pawnId'],[]);jobs.append(dict(job='Wait',job_id=str(len(jobs)+2),forced=True,try_start_flying=False,keep_flying=False))
                return dict(success=False,accepted=True)
            return dict(success=True,accepted=True)
        if tool=='jawa/get_defs':return dict(success=True,defs=[dict(found=True,fields={'saveCompressible':True})])
        if tool=='rimworld/save_game':self.saved.append(args['saveName']);return dict(success=True)
        if tool=='jawa/pawn_force_incapacitate':
            del self.objects[args['pawn']];self.calls.append((tool,args));return dict(success=True)
        return super()._look(tool,**args)


class HuntPort:
    """Scripted native transport edges; it does not model hunting decisions."""
    def __init__(self,name,fault=None):
        self.name=name;self.fault=fault;self.tick=0;self.events=[];self.active=False;self.roles={};self.calls=[];self.steps=[]
        self.counters=dict(hunt_attempts=0,hunt_attacks=0,hunt_passes=0,ripple_passes=0)
        f=grounded_frame();self.h=copy.deepcopy(f['objects'][0]);self.h.update(id='h',x=82,z=28,occupied=[82,28,1,1],queued=[])
        self.rows={'h':self.h,'p':pawn('p',x=82,z=57,flight_capable=False,health=[],occupied=[82,57,1,1]),'c':pawn('c',x=70,z=28,flight_capable=False,health=[],occupied=[70,28,1,1])}
        self.settings=dict(modEnabled=True,stallHuntEnabled=False,rippleEnabled=True,leanWakesEnabled=True);self.weather='Clear';self.target={}
        self.m=dict(normal_weather='Clear',event_limit=100000,object_limit=100000)
        self.case=dict(roles=dict(actor='h',prey='c' if name=='unreachable' else 'p',free_prey='p',caged_prey='c'),safety_rect=[52,10,61,66],outside_cell=[82,78],bare_cell=[94,57],lee_cell=[82,57],covered_cell=[76,57],no_wall_cell=[76,57],food='food',wind_targets=dict(lee=[82,45],no_wall=[76,45],covered_moving=[76,45]))
    def event(self,kind,**row):self.events.append(dict(sequence=len(self.events)+1,tick=self.tick,kind=kind,**row))
    def native_frame(self):
        f=grounded_frame();f.update(tick=self.tick,weather=self.weather,settings=copy.deepcopy(self.settings))
        rows=copy.deepcopy(self.rows)
        for key,p in rows.items():
            p['occupied']=[p['x'],p['z'],1,1]
            if key!='h':
                p['cover']=p['x'] not in (94,70) and p['z']!=78;p['lee']=p['x']==82 and p['z']>=45;p['hidden']=self.name in ('hidden','covered_still','no_wall') or (self.weather=='Clear' and not p['lee'] and p['cover'])
        f['candidate_prey']=[dict(id=key,stall_prey=not row['hidden'],acceptable=True,reachable=key!='c',distance_squared=(self.h['x']-row['x'])**2+(self.h['z']-row['z'])**2) for key,row in rows.items() if key!='h']
        f['objects']=list(rows.values());f['pairs']=[dict(actor='h',prey=i,reachable=i!='c',acceptable=True) for i in ('p','c')];return f
    def packet(self):return dict(schema=1,source='native_stall_forms',capture=getattr(self,'capture','none'),active=self.active,complete=True,failure=None,install_errors=[],hunt_guard_ok=self.fault!='guard_edge',hunt_guard_fault='actual native guard' if self.fault=='guard_edge' else None,roles=self.roles,frame=self.native_frame(),events=self.events,**self.counters)
    def call(self,tool,**args):
        import loaded_map_flights as F
        self.calls.append((tool,copy.deepcopy(args)))
        if tool=='jawa/static_call':
            if args['type']==F.EDGE:
                return dict(success=True,result=json.dumps(dict(schema=1,source='native_loaded_map_flights',complete=True,tick=self.tick,current_map=1,maps=[dict(mapId=1,pawns=[dict(id=k,flying=False,flight_capable=k=='h' or self.fault=='foreign_flyer' and k=='c') for k in self.rows])])) )
            if args['method']=='Begin':self.active=True;self.capture=args['args'].split(';')[0].split(',')[0];self.roles=dict(v.split('=') for v in args['args'].split(';')[1].split(','));self.events=[]
            if args['method']=='Stop':self.active=False
            return dict(success=True,result=json.dumps(self.packet()))
        if tool=='jawa/mod_settings_field':
            if args['action']=='set':self.settings[args['field']]=args['value'].lower()=='true'
            return dict(success=True,value=self.settings.get(args['field'],False))
        if tool=='jawa/weather_set':self.weather=args['weather'];return dict(success=True)
        if tool=='jawa/list_things':return dict(success=True,isCompleteList=True,things=[])
        if tool=='jawa/pawn_need':return dict(success=True)
        if tool=='jawa/ordered_job':
            row=self.rows[args['pawnId']]
            if args.get('queue'):
                row['queued'].append(dict(job='Wait',job_id='queued'+str(len(row['queued'])),forced=True,try_start_flying=False,keep_flying=False));return dict(success=False,accepted=True)
            row.update(job=args['jobDef'],job_id='ordered'+str(len(self.calls)),moving=args['jobDef']=='Goto')
            if row['moving']:self.target[row['id']]=[args['targetAX'],args['targetAZ']]
            return dict(success=True,accepted=True)
        raise AssertionError('unverified transport '+tool)
    def hunt_until(self,mode,counters,*,actor,prey,limit,target_tick=None):
        opened=self.tick;self.tick=target_tick if mode=='clock' else self.tick+1 if mode=='arrival' else (self.tick//60+1)*60 if mode=='ripple' else (self.tick//500+1)*500 if mode=='pass' else self.tick+30
        self.steps.append((mode,self.tick-opened))
        if mode=='arrival':self.rows[prey].update(x=self.target[prey][0],z=self.target[prey][1],moving=False)
        if mode=='ripple':
            self.counters['ripple_passes']+=1;p=next(r for r in self.native_frame()['objects'] if r['id']==self.roles['prey'])
            self.event('native_ripple_tick',actor='h',prey=self.roles['prey'],weather=self.weather,moving=p['moving'],cover=p['cover'],lee=p['lee'],hidden=p['hidden'],ripple=True,lean=True,windbreak=True,body_size=.2)
        if mode=='pass':
            self.counters['hunt_passes']+=1;self.event('native_hunt_tick',actor='h')
            if self.name in ('visible','bare','covered_moving','lee') or self.fault=='excluded_attempt':
                self.counters['hunt_attempts']+=1;self.h.update(job='PredatorHunt',job_id='native_hunt',target=self.roles['prey'],forced=False)
                self.event('job_attempt',actor='h',job='PredatorHunt',job_id='native_hunt',natural=True,source='RM_MapComponent_StallHunt')
                self.event('job_start',actor='h',job='PredatorHunt',job_id='native_hunt',target=self.roles['prey'],natural=True,source='wrong' if self.fault=='wrong_source' else 'RM_MapComponent_StallHunt',forced=False)
                p=next(r for r in self.native_frame()['objects'] if r['id']==self.roles['prey'])
                self.event('hunt_selection',actor='h',prey=p['id'],natural=True,cover=p['cover'],moving=p['moving'],lee=p['lee'],hidden=p['hidden'])
        if mode=='attack':
            self.counters['hunt_attacks']+=1;p=self.rows[self.roles['prey']];self.h.update(x=p['x'],z=p['z']-1)
            if self.fault!='missing_attack':self.event('damage',source='h',target=p['id'],amount=1.,source_job='PredatorHunt',source_job_id='native_hunt')
        return dict(why='hit',tick_from=opened,tick=self.tick,trace='actual-native-test-trace',mode=mode)
    def advance(self,ticks):raise AssertionError('unbounded flyer advance')


class ClaimPort(MaterialPort):
    """Native job/save protocol responses; shipped clock logic has its own test."""
    def __init__(self,arm,fault=None):
        super().__init__(fault);self.arm=arm;self.reloads=0;self.saved={};self.paid=False
        self.settings=dict(modEnabled=True,smotherCraftEnabled=True,smotherDays=120,ProofClockScale=1.)
        self.claim=dict(smothered=False,valid=False,duration=0,scheduled_duration=0,start=-1,due=-1,inspect=None)
        for i in (1,2):self.objects['blanket'+str(i)]=dict(id='blanket'+str(i),present=True,x=0,z=0,count=1)
        self.case=dict(roles=dict(actor='worker',stand='claim_stand',blanket_0='blanket1',blanket_1='blanket2'),blankets=['blanket1','blanket2'],days_read=120,
            material_sufficient_read=True,material_provenance=dict(default_days_read=120,min_days_read=120,max_days_read=600,recipe_fiber=40,recipe_felt=15,harvest_origin='harvest',craft_origin='tailoring'))

    def native_frame(self):
        value=super().native_frame();value['settings'].update({k:v for k,v in self.settings.items() if k!='ProofClockScale'});value['settings']['proofClockScale']=self.settings['ProofClockScale'];value['resource_inputs']={'RM_FuzzFiber':0,'RM_SweetlineWool':20}
        for row in value['objects']:
            if row['id']=='claim_stand' and row.get('present'):row['claim']=copy.deepcopy(self.claim)
        return value

    def call(self,tool,**args):
        if tool=='jawa/mod_settings_field' and args['field'] in ('smotherDays','ProofClockScale'):
            self.calls.append((tool,copy.deepcopy(args)))
            if args['action']=='set':self.settings[args['field']]=float(args['value'])
            return dict(success=True,value=self.settings[args['field']])
        if tool=='jawa/stop_job':
            self.calls.append((tool,copy.deepcopy(args)));self.pending=None;self.objects[args['pawnId']]['job']='Wait';return dict(success=True)
        if tool=='jawa/comp_set':
            self.calls.append((tool,copy.deepcopy(args)));key={'smotherStartTick':'start','smotherDurationTicks':'duration','smotherScheduledTicks':'scheduled_duration','smotherDueTick':'due'}[args['member']]
            self.claim[key]=int(args['value']);self.claim.update(smothered=True,valid=False,inspect='Smothered: invalid claim fields; no fuel payout.');return dict(success=True)
        if tool=='jawa/do_bill_now' and self.arm=='insufficient':
            self.calls.append((tool,copy.deepcopy(args)));return dict(success=False,reason='native bill lacks ingredients')
        result=super().call(tool,**args)
        if tool=='jawa/ordered_job' and args['jobDef']=='RM_SmotherVenomvine':
            # Native RM_JobDriver_SmotherVenomvine.ThrowTicks is600; this
            # scripted response must expose a real interruption opportunity.
            self.pending=(self.tick+600,copy.deepcopy(args))
        if tool=='jawa/static_call' and args['type']==P.EDGE:
            packet=json.loads(result['result']);packet['reloads']=self.reloads;result['result']=json.dumps(packet)
        return result

    def advance(self,ticks):
        self.steps.append(ticks);before=self.tick;self.tick+=ticks
        if self.pending is not None and self.pending[0]<=self.tick:
            _,request=self.pending;self.pending=None
            if request['jobDef']!='RM_SmotherVenomvine':raise AssertionError(request)
            if not self.claim['smothered'] and self.settings['modEnabled'] and self.settings['smotherCraftEnabled']:
                self.claim=dict(smothered=True,valid=True,start=self.tick,duration=int(self.settings['smotherDays']*60000),scheduled_duration=2500,due=self.tick+2500,inspect='frozen current claim')
                self.objects[request['targetBId']]['present']=False
                self.event('claim_start',stand=request['targetAId'],duration=self.claim['duration'],due=self.claim['due'],valid=True,production_job=True)
            self.objects[request['pawnId']]['job']='Wait'
        for tick in range((before//2500+1)*2500,self.tick+1,2500):
            self.events.append(dict(sequence=len(self.events)+1,tick=tick,kind='native_smother_tick',actor='worker',stand='claim_stand'))
        # Scripted production pass receipt; it is emitted at the native pass
        # tick, independently of the driver's thirty-tick polling boundary.
        due=self.claim['due'];next_pass=max(((before//2500)+1)*2500,((max(0,due)+2499)//2500)*2500)
        if self.claim['valid'] and not self.paid and self.settings['modEnabled'] and self.settings['smotherCraftEnabled'] and before<next_pass<=self.tick:
            self.events.append(dict(sequence=len(self.events)+1,tick=next_pass,kind='claim_payout',stand='claim_stand',natural=True))
            self.paid=True;self.objects['claim_stand']['present']=False

    def save(self,name):
        self.saved[name]=copy.deepcopy((self.tick,self.objects,self.roles,self.events,self.active,self.capture,self.claim,self.paid))

    def reload(self,name):
        self.tick,self.objects,self.roles,self.events,self.active,self.capture,self.claim,self.paid=copy.deepcopy(self.saved[name])
        if self.fault!='missing_reload':self.reloads+=1


class Protocol(unittest.TestCase):
    cases=0

    def test_native_begin_after_baseline_replaces_active_map(self):
        import os
        from pathlib import Path
        import subprocess
        import tempfile

        # Run both shipped Begin entry points and Live. Only map membership, the
        # inventory, frame output and per-component capture storage are fixtures.
        source=(Path(__file__).parent/'Source/RM_StallFormsObservation.cs').read_text()
        def method(signature):
            start=source.index(signature)
            if source.startswith('=>',start+len(signature)):
                return source[start:source.index(';',start)+1]
            depth=0
            for i in range(source.index('{',start),len(source)):
                depth+=(source[i]=='{')-(source[i]=='}')
                if depth==0:return source[start:i+1]
            self.fail('incomplete native method '+signature)

        fixture="""#:property PublishAot=false
#nullable disable
using System;
using System.Collections.Generic;
class Map {
    public RM_MapComponent_StallFormsObservation Observer;
    public Map() { Observer=new RM_MapComponent_StallFormsObservation(this); }
    public T GetComponent<T>() where T:class => Observer as T;
}
static class Find {
    public static List<Map> Maps=new(){new Map()};
    public static Map CurrentMap=>Maps[0];
}
class Capture {
    public bool Active;
    public string Id,Failure;
    public bool Begin(string id,int events,int objects) { Id=id; return Active=true; }
    public void Watch(string id) {}
}
class RM_MapComponent_StallFormsObservation(Map map) {
    public Map ObservedMap=>map;
    public Capture Core=new();
    public int Reloads,HuntAttacks,HuntAttempts,HuntPasses,RipplePasses;
    Dictionary<string,string> Roles=new();
    Dictionary<string,object> Things()=>new(){{"p",new object()}};
    string Read()=>Core.Failure??Core.Id;
    // COMPONENT
}
static class RM_StallFormsObservation {
    public static RM_MapComponent_StallFormsObservation Active;
    // LIVE
    // ENTRY
    static void Main() {
        if(Begin("first,10,1;actor=p")!="first" || Active!=Find.CurrentMap.Observer)
            throw new Exception("first capture did not open");
        if(Begin("duplicate,10,1;actor=p")!="FAIL observation already active")
            throw new Exception("live capture was displaced");
        // Restore an earlier save without calling Stop on the discarded map.
        Find.Maps[0]=new Map();
        string result=Begin("second,10,1;actor=p");
        if(result!="second" || Active!=Find.CurrentMap.Observer || !Active.Core.Active)
            throw new Exception("replacement map could not begin capture: "+result);
    }
}"""
        for marker,signature in (('COMPONENT','public string Begin(string request)'),
                                 ('LIVE','public static bool Live()'),('ENTRY','public static string Begin(string request)')):
            fixture=fixture.replace('// '+marker,method(signature))
        with tempfile.TemporaryDirectory(prefix='stall-restore-') as directory:
            program=Path(directory)/'Check.cs'
            program.write_text(fixture)
            subprocess.run([str(Path.home()/'.dotnet/dotnet'),'run','--file',str(program)],cwd=directory,
                           env=dict(os.environ,DOTNET_SYSTEM_GLOBALIZATION_INVARIANT='1'),check=True)
        Protocol.cases+=1

    def rejected(self,mutate):
        r=record();mutate(r)
        with self.assertRaises((P.Unmeasured,KeyError,ValueError,TypeError)):P.validate_record(r)
        Protocol.cases+=1

    def test_grounded_native_port_exact_tick_predicates(self):
        import scene_cond as c
        class Session:
            def run(self,**kw):
                self.request=kw
                return SimpleNamespace(why='hit',tick_from=100,tick=101,trace='/actual/native/trace')
        session=Session();port=R.NativePort(session,[0,0,96,96])
        for mode in ('attempt','attack','pass','arrival','ripple','clock'):
            got=port.hunt_until(mode,dict(hunt_attempts=0,hunt_attacks=0,hunt_passes=0,ripple_passes=0),actor='a',prey='p',limit=6000,target_tick=200)
            tree=str(c.to_tree(session.request['until']))
            self.assertIn('HuntGuardOkay',tree);self.assertIn('static:'+P.EDGE,tree)
            self.assertEqual(session.request['limit'],6000);self.assertEqual(got['tick'],101);Protocol.cases+=4
        with self.assertRaises(P.Unmeasured):port.hunt_until('guessed',{},actor='a',prey='p',limit=6000)
        Protocol.cases+=1

    def test_sealed_native_variant_created_once_and_removed_before_main(self):
        session=VariantSession();m=dict(event_limit=100000,object_limit=100000,published_sha='actual_commit')
        variant=R.stage_hunter_variant(session,dict(rect=[0,0,96,96]),m)
        self.assertEqual(len(session.saved),1);self.assertTrue(variant['removed_from_main']);self.assertTrue(variant['capture_stopped'])
        self.assertFalse(any(r['def_']=='RM_Zellik' for r in session.objects.values()))
        self.assertEqual(len(variant['ground_pawns']),2);self.assertEqual(set(variant['cases']),{'stall_predation','ix_conceal_hunt'})
        self.assertEqual(sum(tool=='jawa/pawn_force_incapacitate' for tool,_ in session.calls),1)
        # Rehearsal 52 (Steve1, 2026-12-14): a generated Hare carried an old Gunshot and the preflight refused the stage.
        # Hunter and both prey are healed whole before the preflight reads their health.
        healed=[a['pawn'] for tool,a in session.calls if tool=='jawa/pawn_health' and a.get('action')=='healAll' and a.get('confirmDestructive') is True]
        self.assertEqual(len(healed),3)
        walls={tuple(v['at']) for step in session.stages for v in step.get('things',{}).values() if v['thing']=='Wall'}
        planted=set()
        for tool,request in session.calls:
            if tool=='jawa/set_plants':
                for op in request['ops'].split(';'):
                    _,cell=op.split(':');x,z,w,h=map(int,cell.split(','));planted.update((a,b) for a in range(x,x+w) for b in range(z,z+h))
        self.assertFalse(walls&planted,'ordinary non-wiping stage cannot place walls over the requested cover')
        import scene_stations as ST
        self.assertFalse(session.stage_records,'no unregistered source stage is guessed during construction')
        session.live_stage=ST.Stage('actual_main_range','settlement',(250,250)).to_json()
        R.verify_variant(session,variant)
        inherited=ST.Stage.from_json(session.stage_records[variant['save']])
        self.assertEqual((inherited.name,inherited.kind,inherited.size),(variant['save'],'settlement',(250,250)))
        for key,value in [('sha','changed'),('removed_from_main',False),('capture_stopped',False)]:
            with self.assertRaises(P.Unmeasured):R.verify_variant(session,dict(variant,**{key:value}))
        Protocol.cases+=10

    def test_joined_ground_hunt_driver_actual_protocol(self):
        for kind in ('stall_predation','ix_conceal_hunt'):
            for name in P.CHECK.ARMS[kind]:
                with self.subTest(kind=kind,arm=name):
                    port=HuntPort(name);producer=P.Producer(port,port.m)
                    raw=producer.run_arm(kind,name,port.case);row=P.normalize_hunt(name,raw)
                    P.CHECK.check_arm(kind,row)
                    self.assertTrue(all(0<=span<=6000 for _,span in port.steps));self.assertFalse(producer.grounded_hunt);self.assertIsNone(producer.capture)
                    self.assertFalse(any(tool=='jawa/ordered_job' and req['jobDef']=='PredatorHunt' for tool,req in port.calls))
                    producer.restore_settings();Protocol.cases+=5
        for name,fault in [('hidden','excluded_attempt'),('visible','wrong_source'),('visible','missing_attack')]:
            port=HuntPort(name,fault);producer=P.Producer(port,port.m);raw=producer.run_arm('stall_predation',name,port.case)
            row=P.normalize_hunt(name,raw)
            with self.assertRaises(ValueError):P.CHECK.check_arm('stall_predation',row)
            producer.restore_settings();Protocol.cases+=1

    def test_grounded_foreign_flyer_and_native_guard_stop_before_ticks(self):
        for fault in ('foreign_flyer','guard_edge'):
            port=HuntPort('visible',fault);producer=P.Producer(port,port.m)
            with self.assertRaises(P.Unmeasured):producer.run_arm('stall_predation','visible',port.case)
            self.assertEqual(port.steps,[]);self.assertFalse(port.active);self.assertIsNone(producer.capture)
            producer.restore_settings();Protocol.cases+=4

    def test_variant_rejected_source_cleans_only_new_hunter(self):
        class WrongNative(VariantSession):
            def _look(self,tool,**args):
                value=super()._look(tool,**args)
                if tool=='jawa/static_call' and args['type']==P.EDGE:
                    parsed=json.loads(value['result']);parsed['frame']['game_assembly_mvid']='unverified_source';value['result']=json.dumps(parsed)
                return value
        session=WrongNative()
        with self.assertRaisesRegex(P.Unmeasured,'native source identity'):
            R.stage_hunter_variant(session,dict(rect=[0,0,96,96]),dict(event_limit=100000,object_limit=100000,published_sha='actual_commit'))
        self.assertFalse(any(r['def_']=='RM_Zellik' for r in session.objects.values()));self.assertFalse(session.active)
        self.assertEqual(len([r for r in session.objects.values() if r['def_']=='Hare']),2);Protocol.cases+=4

    def test_competition_uses_shipped_eligibility_without_los_guess(self):
        f=grounded_frame();f['candidate_prey']=[dict(id='p',stall_prey=True,acceptable=True,reachable=True,distance_squared=100,visible=True),dict(id='other',stall_prey=True,acceptable=True,reachable=True,distance_squared=25,visible=False)]
        with self.assertRaisesRegex(P.Unmeasured,'competing actual'):P.uncontested_prey(f,dict(prey='p'))
        f['candidate_prey'][1]['stall_prey']=False;P.uncontested_prey(f,dict(prey='p'))
        del f['candidate_prey'][1]['stall_prey']
        with self.assertRaises(P.Unmeasured):P.uncontested_prey(f,dict(prey='p'))
        Protocol.cases+=3

    def test_current_native_temporal_record(self):
        P.validate_record(record());Protocol.cases+=1

    def test_incomplete_records_refuse(self):
        for key,value in [('active',True),('complete',False),('source','fixture'),('capture',''),('failure','event limit exceeded'),('install_errors',['missing native target'])]:
            with self.subTest(key=key):self.rejected(lambda r:r['edge'].__setitem__(key,value))

    def test_identity_and_clock_faults_refuse(self):
        mutations=[lambda r:r['frames'][1].__setitem__('tick',-1),lambda r:r['frames'][1].__setitem__('map',2),
            lambda r:r['frames'][1].__setitem__('tick',0),lambda r:r['edge'].__setitem__('roles',dict(actor='replacement')),
            lambda r:r['edge']['frame'].__setitem__('tick',6001),lambda r:r['frames'][0]['objects'].append(pawn('a')),
            lambda r:r['frames'][0].__setitem__('objects',[pawn('a')]),
            lambda r:r['edge'].__setitem__('events',[dict(sequence=2,tick=10,kind='damage')]),
            lambda r:r['edge'].__setitem__('events',[dict(sequence=1,tick=6001,kind='damage')])]
        for i,mutation in enumerate(mutations):
            with self.subTest(case=i):self.rejected(mutation)

    def test_acquisition_frame_decides_cover_motion(self):
        r=record();r['frames'][-1]['objects'][1].update(moving=True,cover=True,hidden=True,lee=True)
        r['edge']['events']=[dict(sequence=1,tick=20,kind='job_start',actor='a',job='PredatorHunt',job_id='2',target='p',source='RM_MapComponent_StallHunt',natural=True,forced=False),
            dict(sequence=2,tick=20,kind='hunt_selection',actor='a',prey='p',moving=False,cover=False,hidden=False,lee=False,natural=True)]
        got=P.normalize_hunt('visible',r)
        self.assertFalse(got['moving']);self.assertFalse(got['hidden']);self.assertFalse(got['cover']);self.assertFalse(got['lee']);Protocol.cases+=4

    def test_busy_completion_is_read_as_native_job(self):
        r=record();r['frames'][0]['objects'][0].update(job='Ingest');r['frames'][-1]['objects'][0].update(job='Wait',job_id='2')
        got=P.normalize_hunt('busy',r);self.assertEqual(got['job'],'Wait');self.assertFalse(got['preserved_busy']);Protocol.cases+=2

    def test_native_job_origin_not_declared_name(self):
        for natural,source in [(False,'RM_MapComponent_StallHunt'),(True,'fixture'),(False,None)]:
            r=record();r['edge']['events']=[dict(sequence=1,tick=20,kind='job_start',actor='a',job='PredatorHunt',target='p',source=source,natural=natural,forced=False)]
            got=P.normalize_hunt('visible',r);self.assertIsNone(got['source']);self.assertIsNone(got['target']);Protocol.cases+=1

    def test_edge_exact_native_command_and_refusals(self):
        packet=record()['edge'];bridge=Bridge(packet);P.edge(bridge,'Read')
        self.assertEqual(bridge.calls,[('jawa/static_call',dict(type=P.EDGE,method='Read',args=''))]);Protocol.cases+=1
        for key,value in [('source','fixture'),('schema',2),('complete',False),('install_errors',['uninstalled'])]:
            broken=copy.deepcopy(packet);broken[key]=value
            with self.assertRaises(P.Unmeasured):P.edge(Bridge(broken),'Read')
            Protocol.cases+=1

    def test_rejected_capture_begin_still_stops_native_instrument(self):
        class BrokenBegin(Bridge):
            def call(self,tool,**args):
                self.packet['active']=args['method']!='Stop';self.packet['complete']=False;self.packet['failure']='object bound exceeded'
                return super().call(tool,**args)
        bridge=BrokenBegin(record()['edge']);producer=P.Producer(bridge,dict(event_limit=10,object_limit=1))
        with self.assertRaises(P.Unmeasured):producer.begin('bounded',dict(actor='a',prey='p'))
        self.assertEqual([args['method'] for _,args in bridge.calls],['Begin','Stop']);self.assertIsNone(producer.capture);Protocol.cases+=2

    def test_bound_phase_and_no_flight(self):
        bridge=Bridge(record()['edge']);producer=P.Producer(bridge,{})
        for ticks in (-1,0,6001,1.5):
            with self.assertRaises(P.Unmeasured):producer.observe(ticks)
            Protocol.cases+=1
        packet=record()['edge'];packet.update(active=True,capture='test');packet['frame']['objects'][0]['grounded']=False
        producer=P.Producer(Bridge(packet),{});producer.capture='test'
        with self.assertRaises(P.Unmeasured):producer.sample()
        Protocol.cases+=1
        packet=record()['edge'];packet.update(active=True,capture='test');packet['frame']['objects'][0].update(grounded=True,flight_capable=True)
        producer=P.Producer(Bridge(packet),{});producer.capture='test'
        with self.assertRaises(P.Unmeasured):producer.sample()
        Protocol.cases+=1

    def test_stable_identity_compares_loaded_code_not_receipt_time(self):
        before=dict(build='sha256:payload',mod_list_hash='list',published_sha='commit',game='ArchSmall',receipt={'utc':'first','ticksGame':1})
        after=copy.deepcopy(before);after['receipt'].update(utc='second',ticksGame=6001)
        P.require_same_identity(before,after);Protocol.cases+=1
        for field in ('build','mod_list_hash','published_sha','game'):
            broken=copy.deepcopy(after);broken[field]='changed'
            with self.assertRaises(P.Unmeasured):P.require_same_identity(before,broken)
            Protocol.cases+=1

    def test_sleeper_preservation_reads_the_native_replacement_edge(self):
        r=record();r['roles']=dict(actor='a',stand='old');r['edge']['roles']=r['roles']
        r['frames'][0]['objects']=[pawn('a',body_size=1.),dict(id='old',present=True,growth=.37)]
        r['frames'][1]['objects']=[pawn('a',body_size=1.),dict(id='old',present=False),dict(id='awake',present=True,growth=.42)]
        r['edge']['frame']=copy.deepcopy(r['frames'][-1]);victims=[dict(id='a',grounded=True,in_radius=True,dead=False)]
        r['edge']['events']=[dict(sequence=1,tick=15,kind='native_sleeper_tick'),dict(sequence=2,tick=20,kind='wake',old_stand='old',awake_stands=['awake'],growth_before=.375,growth_after=[.375],victims=victims,natural=True)]
        r.update(reload=dict(actual=True,tick=6000,after=copy.deepcopy(r['frames'][-1]),wake_damage=[]),sleeper_properties={'min_body_size':.5},traffic_observed=True,victims_before=victims)
        got=P.normalize_sleeper('wake',r)
        self.assertEqual(got['growth_before'],.375);self.assertEqual(got['growth_after'],.375)
        self.assertEqual(got['final_growth'],.42);self.assertEqual(got['initial_growth'],.37);Protocol.cases+=4

    def test_capture_and_look_commands_retained(self):
        for kind in P.CHECK.ARMS:
            commands=P.judge_commands(kind,'deadbeef','ArchSmall')
            self.assertEqual(len(commands),5)
            self.assertTrue(all('--scene '+P.CHECK.SCENES[kind] in c and '--sha deadbeef' in c and '--game ArchSmall' in c for c in commands))
            self.assertEqual([c.split('--state ')[1].split()[0] for c in commands[:-1]],list(P.STATES));Protocol.cases+=5

    def test_material_lineage_reads_actual_harvest_and_products(self):
        source=dict(worker='worker',blankets=['blanket1','blanket2'],fuzz=['fuzz1'],trees=['tree1','tree2'],
            economy=dict(schema=1,source='production'),policy=dict(default_days=120,min_days=120,max_days=600),
            recipe=dict(def_='RM_Make_SmotherBlanket',ingredients={'RM_FuzzFiber':40,'RM_SweetlineWool':15}),
            phases=[dict(kind='fuzz_harvest',plant='fuzz1',before={'RM_FuzzFiber':0},after={'RM_FuzzFiber':80}),
                    dict(kind='rub',tree='tree1',bank_before=0,bank_after=5),dict(kind='rub',tree='tree2',bank_before=0,bank_after=5),
                    dict(kind='tree_harvest',plant='tree1',bank_before=5,bank_after=0,before={'RM_SweetlineWool':0},after={'RM_SweetlineWool':25}),
                    dict(kind='tree_harvest',plant='tree2',bank_before=5,bank_after=0,before={'RM_SweetlineWool':25},after={'RM_SweetlineWool':50}),
                    dict(kind='craft',product='blanket1',before={'RM_FuzzFiber':80,'RM_SweetlineWool':50,'RM_SmotherBlanket':0},after={'RM_FuzzFiber':40,'RM_SweetlineWool':35,'RM_SmotherBlanket':1}),
                    dict(kind='craft',product='blanket2',before={'RM_FuzzFiber':40,'RM_SweetlineWool':35,'RM_SmotherBlanket':1},after={'RM_FuzzFiber':0,'RM_SweetlineWool':20,'RM_SmotherBlanket':2})],
            native_events=[dict(kind='plant_collected',actor='worker',plant=plant,mode='Harvest',job='Harvest') for plant in ('fuzz1','tree1','tree2')]+
                [dict(kind='recipe_product',actor='worker',product=product,def_='RM_SmotherBlanket',count=1,recipe='RM_Make_SmotherBlanket',job='DoBill') for product in ('blanket1','blanket2')])
        # Test notation def_ is converted into the exact native JSON key.
        source['recipe']['def']=source['recipe'].pop('def_')
        for e in source['native_events']:
            if 'def_' in e:e['def']=e.pop('def_')
        with patch.object(P.ECONOMY,'evaluate',return_value={'outcome':'PASS'}):
            proved=P.material_provenance(source);self.assertEqual(proved['recipe_fiber'],40);self.assertEqual(proved['recipe_felt'],15);Protocol.cases+=2
            for field in ('native_events','phases','blankets'):
                broken=copy.deepcopy(source);broken[field]=[]
                with self.assertRaises(P.Unmeasured):P.material_provenance(broken)
                Protocol.cases+=1
            for key,value in [('bank_after',0),('bank_before',5)]:
                broken=copy.deepcopy(source);broken['phases'][1][key]=value
                with self.assertRaises(P.Unmeasured):P.material_provenance(broken)
                Protocol.cases+=1
            for field in ('RM_FuzzFiber','RM_SweetlineWool','RM_SmotherBlanket'):
                broken=copy.deepcopy(source);broken['phases'][-1]['after'][field]+=1
                with self.assertRaises(P.Unmeasured):P.material_provenance(broken)
                Protocol.cases+=1
        with patch.object(P.ECONOMY,'evaluate',return_value={'outcome':'FAIL'}):
            with self.assertRaises(P.Unmeasured):P.material_provenance(source)
            Protocol.cases+=1

    def test_actual_material_driver_protocol(self):
        # Resource checker owns its separate exhaustive suite; this transport
        # test isolates orchestration and actual native-origin requirements.
        port=MaterialPort();producer=P.Producer(port,port.m)
        with patch.object(P.ECONOMY,'evaluate',return_value={'outcome':'PASS'}):
            result=producer.prepare_materials()
        self.assertEqual(result['source']['blankets'],['blanket1','blanket2'])
        orders=[args for tool,args in port.calls if tool=='jawa/ordered_job']
        self.assertEqual([a['jobDef'] for a in orders],['Harvest','RM_ScratchOnSweetline','Harvest','RM_ScratchOnSweetline','Harvest','HaulToCell','HaulToCell'])
        bills=[args for tool,args in port.calls if tool=='jawa/do_bill_now'];self.assertEqual(len(bills),2)
        self.assertTrue(all(a['pawnId']=='worker' and a['billGiverId']=='bench' and a['waitTicks']==0 for a in bills))
        self.assertTrue(all(0<step<=30 for step in port.steps));self.assertIsNone(producer.capture)
        producer.restore_settings();self.assertTrue(all(value is False for value in port.settings.values()));Protocol.cases+=8

    def test_material_driver_missing_native_edges_refuse(self):
        for fault in ('missing_harvest','missing_bank','missing_product'):
            port=MaterialPort(fault);producer=P.Producer(port,port.m)
            with patch.object(P.ECONOMY,'evaluate',return_value={'outcome':'PASS'}):
                with self.assertRaisesRegex(P.Unmeasured,'6000 actual ticks'):producer.prepare_materials()
            self.assertIsNone(producer.capture);self.assertTrue(all(step<=30 for step in port.steps));Protocol.cases+=3

    def test_stage_native_ground_cast_without_granted_materials(self):
        session=StageSession()
        with patch.object(P,'Producer',StageProbe),patch.object(P,'edge',return_value={'active':False}),patch.object(R.subprocess,'check_output',return_value='committed\n'),patch.object(R,'stage_hunter_variant',return_value={'ground_pawns':[]}):
            staged=R.stage(session,dict(name='native',rect=[10,10,96,96]))
        self.assertEqual(len(session.stages),1)
        cast=session.stages[0]['cast'];self.assertFalse(any(value['kind']=='RM_Zellik' for value in cast.values()))
        self.assertEqual({value['thing'] for value in session.stages[0]['things'].values()},{'HandTailoringBench'})
        self.assertFalse(any(tool=='jawa/spawn_batch' for tool,_ in session.calls))
        m=staged['manifest'];self.assertEqual(len(m['fuzz']),40);self.assertEqual(len(set(m['fuzz'])),40)
        self.assertEqual(m['game'],'ArchSmall');self.assertEqual(m['published_sha'],'committed')
        self.assertTrue(all(set(m['cases'][kind])==set(P.CHECK.ARMS[kind]) for kind in P.CHECK.ARMS));Protocol.cases+=8

    def test_read_uses_saved_original_manifest_and_never_stages(self):
        calls=[]
        class ReadPort:
            def __init__(self,session,rect):self.session=session
            def save(self,name):calls.append(('save',name))
            def reload(self,name):calls.append(('reload',name))
        class ReadProducer:
            def __init__(self,port,manifest):self.m=manifest;calls.append(('originals',manifest['worker']))
            def prepare_materials(self):raise P.Unmeasured('real missing craft prerequisite')
            def restore_settings(self):calls.append(('restore_settings',))
            def run(self,kind):
                calls.append(('run',kind))
                if kind=='smother_claim':raise P.Unmeasured('real missing craft prerequisite')
                return dict(kind=kind,outcome='UNMEASURED',observations=[],raw=[],why='sealed look owed')
        session=SimpleNamespace(run_dir='/retained/current/session',stage=lambda **args:self.fail('read staged a scene'))
        manifest=dict(worker='original_worker',rect=[10,10,96,96],hunter_variant=dict(save='sealed_variant',sha='sha',hunter='original_hunter',map=1,cases={}),cases={kind:{} for kind in P.CHECK.ARMS})
        import loaded_map_flights as F
        with patch.object(R,'NativePort',ReadPort),patch.object(R,'verify_variant',side_effect=lambda session,v:v),patch.object(P,'edge',return_value={'frame':{'map':1}}),patch.object(F,'require_clear',return_value={}),patch.object(P,'Producer',ReadProducer),patch.object(P,'write_record',return_value={'collection':'/retained/collection.json'}):
            readings=R.read(session,dict(manifest=manifest))
        self.assertEqual(sum(c[0]=='reload' for c in calls),len(P.CHECK.ARMS)+4)
        self.assertTrue(all(c[1]=='original_worker' for c in calls if c[0]=='originals'))
        self.assertEqual([c[1] for c in calls if c[0]=='run'],list(P.CHECK.ARMS))
        self.assertTrue(all(row['value']=='UNMEASURED' for row in readings.values()))
        self.assertEqual(set(readings),set().union(*map(set,P.CHECK.BARS.values())));Protocol.cases+=5

    def test_actual_claim_driver_all_current_regimes(self):
        for name in P.CHECK.ARMS['smother_claim']:
            with self.subTest(arm=name):
                port=ClaimPort(name);producer=P.Producer(port,port.m);raw=producer.run_arm('smother_claim',name,port.case);got=P.normalize_claim(name,raw)
                positive=name not in ('interrupted','off_new','master_off','invalid','overflow','insufficient')
                self.assertEqual(got['consumed'],['blanket1'] if positive else []);self.assertEqual(got['claims'],int(positive))
                self.assertEqual(got['before_due_payouts'],0);self.assertEqual(got['repeat_payouts'],0)
                self.assertEqual(got['due_payouts'],int(positive and name!='held_due'));self.assertEqual(got['reenable_payouts'],int(name=='held_due'))
                self.assertEqual(got['diagnosed'],name in ('invalid','overflow'));self.assertFalse(got['converted'])
                self.assertEqual(got['production_job'],name!='insufficient');self.assertEqual(got['material_sufficient'],name!='insufficient')
                if positive:
                    self.assertEqual(got['duration'],got['days']*60000);self.assertEqual(got['scheduled_duration'],2500)
                    self.assertEqual(got['due'],got['start']+2500);self.assertEqual(got['reloaded_due'],got['due'])
                    self.assertNotEqual(got['due'],got['tick_from']+got['duration'])
                P.CHECK.check_arm('smother_claim',got)
                self.assertIsNone(producer.capture);self.assertTrue(all(step<=30 for step in port.steps));producer.restore_settings();Protocol.cases+=18 if positive else 13

    def test_claim_reload_preserves_frozen_clocks_after_native_load_tick(self):
        class LoadTickPort(ClaimPort):
            def reload(self,name):
                super().reload(name)
                self.tick+=1

        port=LoadTickPort('default');producer=P.Producer(port,port.m)
        raw=producer.run_arm('smother_claim','default',port.case)
        row=P.normalize_claim('default',raw)
        reload=raw['reload']
        self.assertEqual(reload['after']['tick'],reload['before']['tick']+1)
        for field in ('start','duration','scheduled_duration','due'):
            self.assertEqual(row['reloaded_'+field],row[field],field)
        P.CHECK.check_arm('smother_claim',row)
        Protocol.cases+=1

    def test_missing_actual_claim_reload_refuses(self):
        port=ClaimPort('default','missing_reload');producer=P.Producer(port,port.m)
        with self.assertRaisesRegex(P.Unmeasured,'actual saved native capture reload'):producer.run_arm('smother_claim','default',port.case)
        if producer.capture is not None:P.edge(producer,'Stop');producer.capture=None
        producer.restore_settings();Protocol.cases+=1

    def test_claim_acceptance_entry_cannot_trust_manifest_material_labels(self):
        class RequiredPreparation(P.Producer):
            def prepare_materials(self):raise P.Unmeasured('native material production prerequisite absent')
        port=ClaimPort('default');port.capture='none';port.m['cases']={'smother_claim':{'default':port.case}}
        producer=RequiredPreparation(port,port.m)
        with patch.dict(P.CHECK.ARMS,{'smother_claim':('default',)}),patch.object(P,'loaded_identity',return_value=dict(build='native',mod_list_hash='native_list',published_sha='commit',game='ArchSmall')):
            with self.assertRaisesRegex(P.Unmeasured,'native material production prerequisite'):producer.run('smother_claim')
        self.assertFalse(any(tool=='jawa/ordered_job' for tool,_ in port.calls));Protocol.cases+=2

    def test_missing_regime_does_not_hide_a_measured_failure(self):
        r=record()
        for f in r['frames']:
            f['weather']='Clear';f['objects'][0].update(job='GotoWander',moving=True)
        r['edge']['frame']=copy.deepcopy(r['frames'][-1]);row=P.normalize_wait('normal',r)
        bad=P.collection_offences('stall_wait',[row])
        self.assertTrue(any('UNMEASURED' in error for error in bad));self.assertTrue(any(error.startswith('normal:') and 'moving control failed' in error for error in bad));Protocol.cases+=2

    def test_shared_bar_cannot_hide_one_family_failure(self):
        class Port:
            def __init__(self,*args):pass
            def save(self,name):pass
            def reload(self,name):pass
        class Producer:
            def __init__(self,*args):pass
            def restore_settings(self):pass
            def run(self,kind):return dict(kind=kind,outcome='FAIL' if kind=='stall_predation' else 'UNMEASURED',observations=[],raw=[])
        import loaded_map_flights as F
        with patch.object(R,'NativePort',Port),patch.object(R,'verify_variant',return_value=dict(save='variant',map=1,cases={})),patch.object(P,'edge',return_value={'frame':{'map':1}}),patch.object(F,'require_clear',return_value={}),patch.object(P,'Producer',Producer),patch.object(P,'write_record',return_value={}):
            readings=R.read(SimpleNamespace(run_dir='/retained/session'),dict(manifest={'rect':[0,0,96,96],'cases':{}}))
        self.assertEqual(readings['stall_hunter']['value'],'FAIL');Protocol.cases+=1

    def test_grounded_bound_preflight_generated_regions(self):
        for version,mvid in [('1.6.4871','61e41735-6189-4da4-9d21-0260257b5097'),('1.7.5028','6f7d697f-4f6a-4a0f-8b3d-f49f2df13554')]:
            for axis in (0,1):
                for sign in (-1,1):
                    for gap in range(1,9):
                        f=grounded_frame();f.update(game_version=version,game_assembly_mvid=mvid)
                        h,p=f['objects'];h['occupied']=[65,65,1,1];p['occupied']=[65,65,1,1];p['occupied'][axis]+=sign*gap
                        h.update(x=h['occupied'][0],z=h['occupied'][1]);p.update(x=p['occupied'][0],z=p['occupied'][1])
                        if gap<=3:
                            with self.assertRaises(P.Unmeasured):P.grounded_preflight(f,'a','p')
                        else:P.grounded_preflight(f,'a','p')
                        Protocol.cases+=1

    def test_grounded_bound_refuses_unproved_native_states(self):
        faults=[lambda f:f.__setitem__('game_assembly_mvid','unmeasured'),lambda f:f.__setitem__('game_version','1.8'),
            lambda f:f['job_defs'][0].__setitem__('try_start_flying',True),lambda f:f['job_defs'][-1].__setitem__('try_start_flying',False)]
        for key,value in dict(grounded=False,dead=True,downed=True,mental=True,awake=False,health=[{'id':'injury'}],mood_need_present=True,
            food_category='Hungry',rest_category='Tired',job_try_start_flying=True,job_keep_flying=True,job_flying=True,
            job='GotoWander',mind_idle=True,job_tag='Idle',job_expiry=1,stall_hunter=False,predator=False).items():
            faults.append(lambda f,key=key,value=value:f['objects'][0].__setitem__(key,value))
        faults.append(lambda f:f['objects'][0].__setitem__('biological_ticks',3600000-12000))
        for fault in faults:
            f=grounded_frame();fault(f)
            with self.assertRaises(P.Unmeasured):P.grounded_preflight(f,'a','p')
            Protocol.cases+=1

    def test_grounded_queue_requires_distinct_native_jobs_and_no_tick(self):
        before=grounded_frame();after=copy.deepcopy(before);h=after['objects'][0]
        h['queued']=[dict(job='Wait',job_id=str(i),forced=True,try_start_flying=False,keep_flying=False) for i in (2,3)]
        P.verify_grounded_queue(before,after,'a');Protocol.cases+=1
        faults=[lambda f:f.__setitem__('tick',1),lambda f:f['objects'][0].__setitem__('job_id','replacement'),
            lambda f:f['objects'][0].__setitem__('queued',[]),lambda f:f['objects'][0]['queued'][1].__setitem__('job_id','2'),
            lambda f:f['objects'][0]['queued'][0].__setitem__('job','AttackMelee'),lambda f:f['objects'][0]['queued'][0].__setitem__('forced',False),
            lambda f:f['objects'][0]['queued'][0].__setitem__('try_start_flying',True)]
        for fault in faults:
            bad=copy.deepcopy(after);fault(bad)
            with self.assertRaises(P.Unmeasured):P.verify_grounded_queue(before,bad,'a')
            Protocol.cases+=1


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Protocol);result=unittest.TextTestRunner(verbosity=1).run(suite)
    print('stall forms collection worst='+str(len(result.failures)+len(result.errors))+' false accepts/missing seams; limit=0; cases='+str(Protocol.cases),flush=True)
    raise SystemExit(not result.wasSuccessful())
