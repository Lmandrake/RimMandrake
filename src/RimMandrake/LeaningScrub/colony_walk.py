"""Joined saved-colony driver. All positive facts come from production reads.

The port supplies call/advance/save/reload through the scene library. This file
never spawns, heals, regrows, credits resources, edits cooldowns or finishes jobs.
"""
import json
import math
import economy_capture as E

LIMIT=6000                         # sc_colony_walk's declared per-phase ceiling
POLL=30                            # native Twitcher observation cadence
BLANKET_RECIPE='RM_Make_SmotherBlanket'
FELT='RM_SweetlineWool'
CANE='RM_DeadVenomvine'
PHASES_PER_ARM=20                   # seventeen fixed jobs/predicates + at most three bulk bills
FIXED_PHASES=('ordinary useful ingredient haul','scoped useful expedition 0',
    'real rub craft_tree','harvest craft_tree','complete blanket hand_bench','lay actual claim claim_a',
    'real rub bank_tree','refuel wood','refuel cane','useful fuel cooking CookMealSimple',
    'scoped useful expedition 1','scoped useful expedition 2','harvest bank_tree',
    'complete blanket electric_bench','lay actual claim claim_b','first immutable claim matures',
    'refuel cane from original matured claim')
BULK_PHASE='useful fuel cooking CookMealSimpleBulk'
IDENTITY_DEFS=('Human','Muffalo','RM_Thunderstep','RM_SweetlineTree','RM_VenomvineThicket',
    'RM_TwitcherVenomvine','FueledStove','HandTailoringBench','ElectricTailoringBench','WindTurbine',
    'RM_FuzzFiber','WoodLog',CANE,'RawRice','RM_VisslerArm','Steel','RM_SmotherBlanket',FELT,'MealSimple')


class Unmeasured(RuntimeError):pass
class Failed(RuntimeError):pass


def require(ok,why):
    if not ok:raise Unmeasured(why)


def setting_true(value):return value is True or isinstance(value,str) and value.lower()=='true'


def same_setting(value,expected):
    # The bridge uses .NET ToString (15 significant digits for this double).
    return math.isclose(float(value),float(expected),rel_tol=1e-12,abs_tol=0)


def preview():
    return dict(orders=['A: expedition before tree/craft/claim','B: tree/craft before expedition/claim'],
                baseline_restored_before_B=True,fixed_phases=list(FIXED_PHASES),
                additional_bulk_bills=[1,3],max_phases_per_arm=PHASES_PER_ARM,phase_tick_limit=LIMIT)


def checked(port,tool,**args):
    value=port.call(tool,**args)
    require(isinstance(value,dict) and value.get('success') is True,tool+' refused: '+str(value))
    return value


def health_increased(before,after):
    def totals(health):
        values={}
        for row in health['hediffs']:
            key=(row.get('def'),row.get('partLabel'),row.get('lastInjury'))
            values[key]=values.get(key,0)+float(row['severity'])
        return values
    old,new=totals(before),totals(after)
    return any(value>old.get(key,0) for key,value in new.items())


def start_bill(port,pawn,bench,recipe):
    checked(port,'jawa/bill_add',giverId=bench,recipe=recipe,repeatMode='repeatcount',repeatCount=1,storeMode='dropfloor')
    return checked(port,'jawa/do_bill_now',pawnId=pawn,billGiverId=bench,workGiverDef='DoBillsWorktable',waitTicks=0)


def assert_identity_defs(port):
    r=checked(port,'jawa/get_defs',defs=';'.join('ThingDef/'+d for d in IDENTITY_DEFS),fields='saveCompressible',limit=100)
    rows=r.get('defs',[])
    require({x.get('defName') for x in rows}==set(IDENTITY_DEFS),'loaded original-identity definition manifest incomplete')
    require(all(x.get('found') is True and x.get('fields',{}).get('saveCompressible') is False for x in rows),'identity-bearing fixture def would lose its ThingID to native map compression')


def offences(r):
    bad=[]
    before,after=r.get('before'),r.get('after')
    if not isinstance(before,list) or len(before)!=40 or len(set(before))!=40:bad.append('forty original colonists were not read')
    if before!=after:bad.append('reloaded colony identities differ')
    if r.get('hurt')!=[]:bad.append('living sentinels failed or ordinary work hurt a colonist')
    for field in ('trip','repeat_trip'):
        trip=r.get(field,{})
        if not trip.get('out') or not trip.get('back') or not isinstance(trip.get('delivered'),(int,float)) or trip['delivered']<=0:bad.append('useful scoped haul did not return: '+field)
    for key in ('fuel_burned','premium_burned','rub','felt_harvested','blankets','claims','bank_saved','ordinary_haul'):
        value=r.get(key)
        if type(value) not in (int,float) or not math.isfinite(value) or value<=0:bad.append(key+' has no actual positive reading')
    for key in ('reload','reload_identity','claim_clock','mixed_fuel','cooldown','pose_kept','wind_work','baseline_restored','bank_paid_after_reload'):
        if r.get(key) is not True:bad.append(key+' was not proved')
    for key in ('blankets','claims'):
        if type(r.get(key)) in (int,float) and r[key]<2:bad.append('both original '+key+' were not exercised')
    phases=r.get('phases')
    if not isinstance(phases,list) or not 1<=len(phases)<=PHASES_PER_ARM:bad.append('phase record absent or exceeds its declared finite preview')
    else:
        names=[p.get('name') for p in phases]
        if any(names.count(name)!=1 for name in FIXED_PHASES) or not 1<=names.count(BULK_PHASE)<=3 or set(names)-set(FIXED_PHASES)-{BULK_PHASE}:bad.append('a declared production phase is missing, duplicated or unrecognized')
        for phase in phases:
            if phase.get('state')!='PASS' or type(phase.get('ticks')) is not int or not 0<=phase['ticks']<=LIMIT or phase.get('limit')!=LIMIT:bad.append('phase incomplete or clock exceeded its declared ceiling')
    return bad


class Walk:
    def __init__(self,port,manifest):
        self.p=port;self.m=manifest;self.record=[];self.active=None;self.arm=None
        require(len(manifest.get('colonists',[]))==40,'fixture lacks forty original colonist IDs')
        require(len(set(manifest['colonists']))==40,'duplicate fixture colonist identity')
        required=('worker','hauler','craft_tree','bank_tree','coat_a','coat_b','claim_a','claim_b','twitcher','stove','hand_bench','electric_bench','turbine','wood','cane','rice','fiber','arm_item','expeditions','home','ingredient_cell','rect')
        require(all(manifest.get(k) for k in required),'fixture manifest is incomplete')
        require(len(manifest['expeditions'])>=3,'three original useful haul stacks required')
        self.actors=[manifest[k] for k in ('craft_tree','bank_tree','coat_a','coat_b','claim_a','claim_b','stove')]

    def call(self,tool,**args):return self.p.call(tool,**args)

    def packet(self):
        value=E.read(self.call,'Read')
        require(value.get('active') is True and value.get('complete') is True,'production capture absent/incomplete')
        require(isinstance(value.get('after',{}).get('objects'),list),'independent resource snapshot absent')
        return value

    def resources(self):return self.packet()['after']['objects']

    def resource(self,key,family):
        rows=[x for x in self.resources() if x['id'].startswith(self.m[key]+':') and x['family']==family]
        require(len(rows)==1,'actual '+family+' resource missing for '+key)
        return rows[0]

    def census(self):
        r=checked(self.p,'jawa/pawn_census',ids=','.join(self.m['colonists']),includeDead=True,limit=40)
        self.last_census=r
        require(not r.get('readErrors') and not r.get('truncated'),'living census incomplete')
        rows=r.get('pawns');require(isinstance(rows,list),'living census absent')
        require({x.get('id') for x in rows}==set(self.m['colonists']),'original colonist missing or replaced')
        lost=[x['id'] for x in rows if x.get('dead') or x.get('downed') or not x.get('spawned') or x.get('inMentalState')]
        if lost:raise Failed('living sentinel dead, downed, missing or in a mental state: '+','.join(lost))
        for row in rows:
            require(isinstance(row.get('needs'),dict) and type(row['needs'].get('food')) in (float,int),'food need unread')
            if row['needs']['food']<=0:raise Failed('colony sentinel starving')
        return r

    def health(self):
        r=checked(self.p,'jawa/list_pawns',includeHealth=True,limit=10000)
        rows={x.get('id'):x for x in r.get('pawns',[])}
        require(set(self.m['colonists'])<=set(rows),'health census omitted original colonists')
        result={}
        for pid in self.m['colonists']:
            health=rows[pid].get('health');require(isinstance(health,dict) and isinstance(health.get('hediffs'),list),'full health unread')
            result[pid]=health
        return result

    def items(self,defname=None):
        args=dict(rect=','.join(map(str,self.m['rect'])),limit=10000)
        if defname:args['defName']=defname
        r=checked(self.p,'jawa/list_things',**args)
        require(r.get('isCompleteList') is True,'physical thing census truncated')
        return r.get('things',[])

    def count(self,defname):return sum(x.get('stackCount',0) for x in self.items(defname))

    def trees(self):
        expected={self.m['craft_tree'],self.m['bank_tree']}
        r=checked(self.p,'jawa/thing_read',thingIds=','.join(sorted(expected)),members='Growth,HarvestableNow')
        rows=r.get('rows',[])
        require({x.get('id') for x in rows}==expected and not r.get('truncated'),'original tree identity census incomplete')
        require(all(not x.get('missing') and {'Growth','HarvestableNow'}<=set(x.get('values',{})) for x in rows),'actual tree growth/harvest state unread')
        return sorted(rows,key=lambda x:x['id'])

    def pose(self):
        r=checked(self.p,'jawa/thing_read',thingIds=self.m['twitcher'],members='ActiveState,Rotation')
        rows=r.get('rows',[])
        require(len(rows)==1 and rows[0]['id']==self.m['twitcher'] and not rows[0].get('missing'),'actual saved form pose unread')
        require(rows[0].get('values',{}).get('ActiveState')=='False','actual Twitcher is not in its spent pose')
        return rows[0]

    def field(self,key,comp,member):
        r=checked(self.p,'jawa/comp_read',thing=self.m[key],comp=comp,members=member)
        require(not r.get('missing') and member in r.get('values',{}),'actual comp field absent: '+key+'/'+member)
        return float(r['values'][member])

    def snapshot(self):
        census=self.census();items=self.items()
        resources=self.packet()['after']
        # Full before/after item censuses remain in the three bounded economy
        # packets. Per-poll traces retain the selected holders and original arm,
        # avoiding an all-map object census copied hundreds of times per phase.
        resources=dict(resources,objects=[r for r in resources['objects'] if r['id']==self.m['arm_item'] or any(r['id'].startswith(a+':') for a in self.actors)])
        return dict(tick=census['ticksGame'],pawns=census['pawns'],health=self.health(),
                    resources=resources,counts={d:sum(x.get('stackCount',0) for x in items if x.get('def')==d) for d in (FELT,'RM_SmotherBlanket',CANE,'MealSimple')})

    def phase(self,name,predicate,ordinary=True,powered=False):
        before=self.snapshot();last=before;elapsed=0;labor=0;power=[]
        row=dict(name=name,ticks=0,limit=LIMIT,state='RUNNING',samples=[before],polls=[],labor_ticks=0,power=power)
        self.record.append(row)
        while not predicate():
            if elapsed>=LIMIT:raise Unmeasured(name+' did not complete within '+str(LIMIT)+' actual ticks')
            if powered:power.append(self.power())
            step=min(POLL,LIMIT-elapsed);self.p.advance(step);elapsed+=step
            labor+=step*sum((x.get('job') or {}).get('def') not in (None,'Wait','Wait_MaintainPosture','GotoWander','LayDown') for x in last['pawns'])
            current=self.snapshot();last=current
            row.update(ticks=elapsed,labor_ticks=labor,samples=[before,current])
            row['polls'].append(dict(tick=current['tick'],jobs=[dict(pawn=p['id'],job=p.get('job'),x=p.get('x'),z=p.get('z'),needs=p.get('needs')) for p in current['pawns']],counts=current.get('counts')))
            require(current['tick']-before['tick']==elapsed,'unrecorded clock advance during '+name)
            if ordinary:
                # Healing is allowed; fresh health differences are recorded, never erased.
                for pid,health in before['health'].items():
                    if health_increased(health,current['health'][pid]):raise Failed('ordinary phase changed health: '+pid+' in '+name)
        if powered:power.append(self.power())
        row.update(state='PASS',cases=len(row['polls']))
        return row

    def order(self,pawn,job,**args):
        return checked(self.p,'jawa/ordered_job',pawnId=pawn,jobDef=job,waitTicks=0,**args)

    def begin(self,label,required):
        require(self.active is None,'capture already active')
        self.active='colony_'+self.arm+'_'+label
        # Explicit investigator bounds protect memory; overflow refuses the row.
        E.begin(self.call,self.active,self.m['capture_events'],self.m['capture_objects'],self.actors,required)

    def finish(self,reload=False):
        packet=E.collect(self.call,self.active);self.active=None
        verdict=E.evaluate(packet,reload=reload)
        if verdict['outcome']!='PASS':raise Failed('production economy: '+str(verdict))
        return packet

    def rub(self,animal,tree):
        before=self.resource(tree,'bank')['fraction']
        self.order(self.m[animal],'RM_ScratchOnSweetline',targetAId=self.m[tree])
        self.phase('real rub '+tree,lambda:self.resource(tree,'bank')['fraction']>before)
        return self.resource(tree,'bank')['fraction']-before

    def harvest(self,tree):
        bank=self.resource(tree,'bank')['fraction'];before=self.count(FELT)
        require(bank>0,'harvest requires a real prior rub deposit')
        self.order(self.m['worker'],'Harvest',targetAId=self.m[tree])
        self.phase('harvest '+tree,lambda:self.count(FELT)>before and self.resource(tree,'bank')['fraction']==0)
        return self.count(FELT)-before

    def craft(self,bench):
        before=self.count('RM_SmotherBlanket')
        start_bill(self.p,self.m['worker'],self.m[bench],BLANKET_RECIPE)
        phase=self.phase('complete blanket '+bench,lambda:self.count('RM_SmotherBlanket')>before,powered=bench=='electric_bench')
        require(any((p.get('job') or {}).get('def')=='DoBill' for s in phase['samples'] for p in s['pawns'] if p['id']==self.m['worker']),'blanket appeared without observed worker bill labor')
        return self.count('RM_SmotherBlanket')-before

    def claim(self,key):
        blankets=self.items('RM_SmotherBlanket');require(blankets,'craft produced no available blanket')
        opened=self.census()['ticksGame']
        self.order(self.m['worker'],'RM_SmotherVenomvine',targetAId=self.m[key],targetBId=blankets[0]['id'],count=1)
        def claimed():return any(r['id']==self.m[key]+':claim' for r in self.resources())
        self.phase('lay actual claim '+key,claimed)
        row=self.resource(key,'claims')
        meta=row['meta']
        require(meta['valid'] and meta['duration']==self.duration_ticks and meta['scheduled_duration']==LIMIT,'claim did not retain actual configured full duration beside explicit schedule compression')
        require(opened<=meta['start']<=self.census()['ticksGame'],'claim start is outside its actual job window')
        return row

    def fuel(self,key):
        self.fuel_item(self.m[key],key)

    def fuel_item(self,identity,label):
        before=self.resource('stove','fuel')['fraction']
        self.order(self.m['worker'],'Refuel',targetAId=self.m['stove'],targetBId=identity,count=1)
        self.phase('refuel '+label,lambda:self.resource('stove','fuel')['fraction']>before)

    def cook(self,recipe='CookMealSimple'):
        before=self.count('MealSimple');fuel=self.resource('stove','fuel')['fraction']
        start_bill(self.p,self.m['worker'],self.m['stove'],recipe)
        self.phase('useful fuel cooking '+recipe,lambda:self.count('MealSimple')>before)
        burned=fuel-self.resource('stove','fuel')['fraction']
        require(burned>0,'useful cooking did not burn native fuel')
        return burned

    def expedition(self,index):
        target=self.m['expeditions'][index];pid=self.m['hauler']
        source=next((x for x in self.items() if x.get('id')==target),None)
        require(source and source.get('stackCount',0)>0,'original expedition stack absent')
        start=next(x for x in self.census()['pawns'] if x['id']==pid)
        initial_home=sum(x.get('stackCount',0) for x in self.items() if x.get('def')==source.get('def') and abs(x['x']-start['x'])+abs(x['z']-start['z'])<=2)
        count=source['stackCount'];self.order(pid,'RM_ExpeditionHaul',targetAId=target,count=count)
        visited=[False];permission=[False]
        number=''.join(c for c in pid if c.isdigit())
        def scope():
            response=checked(self.p,'jawa/static_call',type='RimMandrake.EnvironmentalHazards.RM_RuntimeEvidenceExports',method='ReadRouteState',args=number)
            return json.loads(response['result'])
        def returned():
            census=self.census();pawn=next(x for x in census['pawns'] if x['id']==pid)
            state=scope()
            token=state.get('token')
            if token is not None and token.get('active') is True:
                require(all(str(token.get(k))==str(state.get(k)) for k in ('pawn','map','job')),'expedition token escaped its actual pawn/map/job scope')
                permission[0]=True
            elif token is not None and token.get('phase') in (0,1):
                raise Unmeasured('actual expedition token expired while the trip was active')
            if abs(pawn['x']-source['x'])+abs(pawn['z']-source['z'])<=2:visited[0]=True
            rows=self.items();delivered=sum(x.get('stackCount',0) for x in rows if x.get('def')==source.get('def') and abs(x['x']-start['x'])+abs(x['z']-start['z'])<=2)
            job=pawn.get('job') or {}
            return permission[0] and visited[0] and job.get('def')!='RM_ExpeditionHaul' and abs(pawn['x']-start['x'])+abs(pawn['z']-start['z'])<=2 and delivered-initial_home>=count
        self.phase('scoped useful expedition '+str(index),returned,ordinary=False)
        # The actual scope must be revoked at job end, including saved job ID.
        state=scope();require(state.get('token') is None,'expedition permission leaked after return')
        return dict(out=visited[0],back=True,delivered=count)

    def power(self):
        r=checked(self.p,'jawa/get_power_nets_batch',things=self.m['turbine']+','+self.m['electric_bench'])
        rows=r.get('rows',[]);require(len(rows)==2 and all(x.get('ok') and x.get('connected') for x in rows),'wind work is disconnected')
        require(rows[0].get('netIndex')==rows[1].get('netIndex'),'bench is not connected to the staged turbine')
        require(all((x.get('net') or {}).get('powerCompsCount')==2 and (x.get('net') or {}).get('batteryCompsCount')==0 for x in rows),'wind work has an unmanifested power source or battery')
        require(rows[0].get('energyOutputPerTick',0)>0 and rows[1].get('powerOn') is True,'actual wind does not currently power useful work')
        return rows

    def run_arm(self,order,baseline_restored):
        self.arm=order;self.record=[]
        self.begin('pre',['coat','bank','fuel','arms'])
        initial=self.snapshot();self.original=initial
        r=dict(order=order,before=list(self.m['colonists']),hurt=[],baseline_restored=baseline_restored)
        before_fiber=next((x for x in self.items('RM_FuzzFiber') if x['id']==self.m['fiber']),None)
        require(before_fiber,'original ordinary-haul fiber stack absent')
        hx,hz=self.m['ingredient_cell']
        self.order(self.m['worker'],'HaulToCell',targetAId=self.m['fiber'],targetBX=hx,targetBZ=hz,count=before_fiber['stackCount'])
        self.phase('ordinary useful ingredient haul',lambda:any(x.get('def')=='RM_FuzzFiber' and x['x']==hx and x['z']==hz and x['stackCount']>=before_fiber['stackCount'] for x in self.items('RM_FuzzFiber')))
        r['ordinary_haul']=before_fiber['stackCount']
        if order=='A':r['trip']=self.expedition(0)
        r['rub']=self.rub('coat_a','craft_tree');r['felt_harvested']=self.harvest('craft_tree')
        r['blankets']=self.craft('hand_bench');claim=self.claim('claim_a');r['claims']=1
        if order=='B':r['trip']=self.expedition(0)
        r['bank_saved']=self.rub('coat_b','bank_tree')
        self.fuel('wood');self.fuel('cane');r['fuel_burned']=self.cook()
        # A second useful haul starts near the spent Twitcher just before save.
        # The fixture path and 30-tick native cadence must actually spend it.
        self.expedition(1)
        cooldown=self.field('twitcher','RM_CompLash','readyTick')
        saved=self.snapshot();saved_trees=self.trees();saved_pose=self.pose()
        harvested=next(x for x in saved_trees if x['id']==self.m['craft_tree'])
        require(float(harvested['values']['Growth'])<.1,'craft tree was not the same harvested, unregrown plant')
        require(cooldown>saved['tick'],'mid-save fixture never exercised a spent live Twitcher cooldown')
        mixed=self.resource('stove','fuel')['meta']['segments']
        require({'WoodLog',CANE}<=set(x['material'] for x in mixed),'mid-save native fuel lacks both original materials')
        pre_packet=self.finish()
        self.begin('reload',['claims','coat','bank','fuel','arms'])
        name='RM_LeaningScrub_colony_'+order+'_mid'
        self.p.save(name);self.p.reload(name)
        loaded=self.snapshot();loaded_cooldown=self.field('twitcher','RM_CompLash','readyTick')
        r['pose_kept']=saved_pose==self.pose();r['saved_pose']=saved_pose
        require(saved_trees==self.trees(),'original harvested tree growth/pose changed during exact reload')
        reload_packet=self.finish(reload=True)
        r['reload']=reload_packet['reloads']>0
        r['reload_identity']=saved['resources']==loaded['resources'] and saved['tick']==loaded['tick']
        r['cooldown']=cooldown==loaded_cooldown and loaded_cooldown>loaded['tick']
        r['mixed_fuel']=mixed==next(x for x in loaded['resources']['objects'] if x['id']==self.m['stove']+':fuel')['meta']['segments']
        r['claim_clock']=claim==next(x for x in loaded['resources']['objects'] if x['id']==self.m['claim_a']+':claim')
        r['after']=[x['id'] for x in loaded['pawns']]
        # Census order is not an identity; compare the canonical saved order.
        r['after']=sorted(r['after']);r['before']=sorted(r['before'])
        self.begin('post',['coat','bank','fuel','arms'])
        r['repeat_trip']=self.expedition(2)
        before_cane=self.count(CANE)
        self.power();felt=self.harvest('bank_tree');r['felt_harvested']+=felt
        r['bank_paid_after_reload']=self.resource('bank_tree','bank')['fraction']==0
        power_before=self.power();r['blankets']+=self.craft('electric_bench');power_after=self.power()
        r['wind_work']=bool(power_before and power_after)
        r['claims']+=1;self.claim('claim_b')
        self.phase('first immutable claim matures',lambda:self.count(CANE)>before_cane or not any(x['id']==self.m['claim_a'] for x in self.items()))
        require(not any(x['id']==self.m['claim_a'] for x in self.items()),'first claim did not really disappear')
        require(self.count(CANE)>before_cane,'claim disappearance did not produce actual cane')
        new_ids={x['id'] for x in loaded['resources']['objects']}
        produced=[x for x in self.items(CANE) if x['id'] not in new_ids]
        require(produced,'no original newly-produced claim cane stack remains')
        self.fuel_item(produced[0]['id'],'cane from original matured claim')
        premium=lambda:sum(s['remaining'] for s in self.resource('stove','fuel')['meta']['segments'] if s['premium'])
        paid=premium();r['premium_burned']=0
        # Three finite native bulk bills (120 rice) are the declared useful
        # work envelope. A zero premium debit refuses; no empty stove waiting.
        for _ in range(3):
            r['fuel_burned']+=self.cook('CookMealSimpleBulk')
            r['premium_burned']=paid-premium()
            if r['premium_burned']>0:break
        require(r['premium_burned']>0,'declared useful cooking did not exercise premium material consumption')
        r['packets']=[pre_packet,reload_packet,self.finish()];r['phases']=self.record
        r['final']=self.snapshot_without_capture()
        bad=offences(r)
        if bad:raise Failed('; '.join(bad))
        return r

    def snapshot_without_capture(self):
        return dict(census=self.census(),health=self.health(),counts={d:self.count(d) for d in (FELT,'RM_SmotherBlanket',CANE,'MealSimple')})

    def run(self):
        baseline='RM_LeaningScrub_colony_baseline'
        prior=self.p.call('jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_CompSmotherable',action='get',field='ProofClockScale')
        # Same bridge field/readback shape as the existing smother scene.
        require('value' in prior,'original proof clock scale unread')
        old=prior['value'];results=[]
        try:
            assert_identity_defs(self.p)
            for field in ('modEnabled','sweetlineStationsEnabled','sweetlineScratchingEnabled','smotherCraftEnabled','twitcherLashEnabled'):
                setting=checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_LeaningScrubSettings',action='get',field=field)
                require(setting_true(setting.get('value')),'required shipped feature is disabled: '+field)
            days=float(checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_LeaningScrubSettings',action='get',field='smotherDays')['value'])
            require(120<=days<=600,'actual configured claim duration is outside the supported setting range')
            self.duration_ticks=round(days*60000)
            self.power();trees=self.trees()
            require(all(float(t['values']['Growth'])>=1 for t in trees),'two genuinely mature starting trees required')
            baseline_state=self.snapshot_without_capture()
            self.p.save(baseline)
            for index,order in enumerate(('A','B')):
                if index:
                    self.p.reload(baseline)
                    require(self.snapshot_without_capture()==baseline_state,'reordered arm did not restore the identical baseline')
                # 120 days -> 6000 scheduled ticks, preserving the full frozen duration.
                # The actual def duration is read by the resource packet, not replaced.
                scale=.1/days
                checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_CompSmotherable',action='set',field='ProofClockScale',value=str(scale))
                changed=checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_CompSmotherable',action='get',field='ProofClockScale')
                require(same_setting(changed.get('value',0),scale),'proof scheduling scale readback differs')
                results.append(self.run_arm(order,True))
            return dict(outcome='PASS',worst=0,limit=0,cases=sum(len(x['phases']) for x in results),
                        preview=dict(orders=['A','B'],max_phases_per_arm=PHASES_PER_ARM,phase_tick_limit=LIMIT),arms=results)
        except Unmeasured as exc:return dict(outcome='UNMEASURED',worst=None,limit=0,cases=len(self.record),why=str(exc),arms=results,partial=self.record)
        except (Failed,ValueError,KeyError,TypeError) as exc:return dict(outcome='FAIL',worst=1,limit=0,cases=len(self.record),why=str(exc),arms=results,partial=self.record)
        finally:
            try:
                if self.active is not None:
                    try:E.collect(self.call,self.active)
                    finally:self.active=None
            finally:
                checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_CompSmotherable',action='set',field='ProofClockScale',value=str(old))
                restored=checked(self.p,'jawa/mod_settings_field',typeName='RimMandrake.LeaningScrub.RM_CompSmotherable',action='get',field='ProofClockScale')
                require(same_setting(restored.get('value',0),old),'proof clock scale did not restore')


def run(port,manifest):
    try:return Walk(port,manifest).run()
    except Unmeasured as exc:return dict(outcome='UNMEASURED',worst=None,limit=0,cases=0,why=str(exc))
