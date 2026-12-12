"""Thirty finite saved production cycles using the existing forty-colonist cast."""
import contextlib,json,math
from pathlib import Path
import colony_walk as W
import loaded_payload_range as L
import economy_capture as E
import stall_forms_producer as N
from loaded_payload_protocol import need
from persistence_protocol import cycle_faults,series_faults

COUNT=30                    # floor_persistence's actual required lifecycle count.
PHASES=4                    # harvest, recipe, wrap, natural mature boundary.
RETENTION='RimMandrake.LeaningScrub.RM_ProductionRetentionObservation'
CLOCK='RimMandrake.LeaningScrub.RM_CompSmotherable'


def _single(port,definition,cell):
    rows=port.things(definition,[*cell,1,1]);need(len(rows)==1 and rows[0].get('id'),'staged original identity absent/ambiguous: '+definition);return rows[0]


def stage_extension(session,colony):
    """Call during the original colony stage, before the main range baseline."""
    need(len(set(colony.get('colonists',[])))==40,'reuse forty existing original colonists')
    rect=colony['rect'];x,z,w,h=rect;need(w>=96 and h>=96,'production extension needs existing96x96 colony bay')
    port=L.Port(session,rect);native=N.edge(port,'Read')['frame'];policy=native['claim_policy'];recipe=native['blanket_recipe']
    need(recipe['def']==W.BLANKET_RECIPE,'actual native blanket recipe absent')
    ingredients={r['defs'][0]:r['count'] for r in recipe['ingredients'] if len(r['defs'])==1}
    need(set(ingredients)=={'RM_FuzzFiber','RM_SweetlineWool'} and all(type(v) in (int,float) and v>0 and v==int(v) for v in ingredients.values()),'native ingredient alternatives/counts need a different finite station')
    defs=port.defs(['ThingDef/RM_FuzzFiber','ThingDef/MealSurvivalPack','ThingDef/RM_SweetlineTree'],'stackLimit,plant',deep=True)
    by={r['defName']:r['fields'] for r in defs if r.get('found')};need(set(by)=={'RM_FuzzFiber','MealSurvivalPack','RM_SweetlineTree'},'loaded finite input definitions unread')
    need(float(by['RM_SweetlineTree']['plant']['harvestYield'])>=ingredients[W.FELT],'one original native tree cannot supply its one cycle recipe')
    cycles=[]
    for i in range(COUNT):
        tx,tz=x+40+(i%5)*10,z+32+(i//5)*9;sx,sz=tx+4,tz
        row={}
        for key,definition,cell in [('tree','RM_SweetlineTree',[tx,tz]),('stand','RM_VenomvineThicket',[sx,sz])]:
            port.call('jawa/set_plants',ops=f'{definition}:{cell[0]},{cell[1]},1,1',growth=1.,density=1.,clearFirst=False)
            original=_single(port,definition,cell);row[key]=original['id'];row[key+'_cell']=cell
        cycles.append(row)
    inputs=[]
    def stacks(definition,total,limit,cells):
        need(type(limit) is int and limit>0,'actual legal native stack limit unread')
        need(math.ceil(total/limit)<=len(cells),'actual finite reserve exceeds declared stage footprint')
        for cell in cells:
            if total<=0:break
            count=min(total,limit);port.call('jawa/spawn_batch',ops=f'{definition}:{cell[0]},{cell[1]},{count}')
            actual=_single(port,definition,cell);need(actual['stackCount']==count,'staged finite input count differs')
            inputs.append(dict(id=actual['id'],def_=definition,count=count,cell=cell,provenance='finite initial INPUT staged before baseline, not a harvested product'));total-=count
    stacks('RM_FuzzFiber',int(COUNT*ingredients['RM_FuzzFiber']),by['RM_FuzzFiber']['stackLimit'],[[x+32,z+30+i] for i in range(50)])
    # Actual Need_Food properties include the current fed maximum multiplier;
    # native HungerLevelUtility lowers it when hungry. No hardcoded hunger rate.
    fields='needs.food.FoodFallPerTick,needs.food.NutritionBetweenHungryAndFed'
    rows=port.call('jawa/thing_read',thingIds=','.join(colony['colonists']),members=fields,limit=40)['rows']
    need({r.get('id') for r in rows}==set(colony['colonists']) and all(not r.get('missing') for r in rows),'actual forty food budgets unread')
    meals=port.things('MealSurvivalPack',rect);need(meals,'original native meal needed for real nutrition stat')
    stats=port.call('jawa/thing_stats',thing=meals[0]['id'],stats='Nutrition')['things'];need(len(stats)==1 and len(stats[0]['stats'])==1,'native food nutrition stat unread')
    nutrition=float(stats[0]['stats'][0]['value']);budget=COUNT*PHASES*W.LIMIT;food=[]
    for row in rows:
        v=row['values'];rate=float(v['needs.food.FoodFallPerTick']);usable=min(nutrition,float(v['needs.food.NutritionBetweenHungryAndFed']))
        need(math.isfinite(rate) and rate>=0 and math.isfinite(usable) and usable>0,'actual fed food/nutrition budget invalid')
        food.append(dict(id=row['id'],native_fall_per_tick=rate,native_usable_nutrition=usable,meals=math.ceil(budget*rate/usable)+1))
    stacks('MealSurvivalPack',sum(r['meals'] for r in food),by['MealSurvivalPack']['stackLimit'],[[x+34+col,z+85+row] for row in range(9) for col in range(60)])
    label='LS_persistence_'+str(x)+'_'+str(z);port.call('jawa/new_allowed_area',label=label)
    port.call('jawa/paint_area',area=label,ops=f'{x+2},{z+2},30,82;{x+32},{z+26},62,68',value=True,clearAreaFirst=True)
    for pid in colony['colonists']:
        actual=port.call('jawa/set_player_settings',pawnId=pid,area=label);need(actual.get('area')==label,'extended ordinary safe work area did not read back')
    bill=port.call('jawa/bill_add',giverId=colony['hand_bench'],recipe=W.BLANKET_RECIPE,repeatMode='repeatcount',repeatCount=1,storeMode='dropfloor',suspended=True)
    need(type(bill.get('billIndex')) is int and bill.get('suspended') is True and bill.get('repeatCount')==1,'one original suspended lifecycle bill did not read back')
    port.call('jawa/map_commit')
    return dict(billIndex=bill['billIndex'],original_bill=bill,map=port.map()['mapId'],worker=colony['worker'],colonists=list(colony['colonists']),rect=list(rect),cycles=cycles,inputs=inputs,recipe=recipe,claim_policy=policy,food_budget=food,max_ticks=budget,
                allowed_area=label,pass_interval=policy['pass_interval'],stage_provenance='original plants/stands and finite INPUTS; same original forty-colonist colony, no replacement cast')


def release_waiting(port,ids):
    census=W.checked(port,'jawa/pawn_census',ids=','.join(ids),includeDead=True,limit=len(ids))
    rows=census.get('pawns',[])
    need(not census.get('truncated') and not census.get('readErrors') and {r.get('id') for r in rows}==set(ids),'original ordinary-work cast census incomplete')
    waiting=[r['id'] for r in rows if (r.get('job') or {}).get('def')=='Wait']
    if waiting:W.checked(port,'jawa/pen_release',pawns=','.join(waiting),includeHumanlike=True)
    return dict(census=census,released_waiting=waiting)


@contextlib.contextmanager
def clock_scale(port,scale):
    old=port.get(CLOCK,'ProofClockScale');error=None
    try:
        port.call('jawa/mod_settings_field',typeName=CLOCK,field='ProofClockScale',action='set',value=str(scale))
        need(W.same_setting(port.get(CLOCK,'ProofClockScale'),scale),'actual proof schedule scale did not read back')
        yield
    except BaseException as ex:error=ex;raise
    finally:
        try:
            port.call('jawa/mod_settings_field',typeName=CLOCK,field='ProofClockScale',action='set',value=str(old))
            need(W.same_setting(port.get(CLOCK,'ProofClockScale'),old),'original proof schedule scale did not restore')
        except BaseException as ex:
            if error is not None:error.add_note('proof schedule recovery failed: '+str(ex))
            else:raise


class Runner:
    def __init__(self,session,colony,manifest):
        need(len(manifest['cycles'])==COUNT and len(set(manifest['colonists']))==40,'complete original finite lifecycle manifest required')
        need(manifest['worker']==colony['worker'] and manifest['colonists']==colony['colonists'],'production worker/cast substituted')
        self.port=L.Port(session,manifest['rect']);self.colony=colony;self.m=manifest;self.rows=[];self.partial=[];self.active_economy=None;self.active_native=False
        need(self.port.map()['mapId']==manifest['map'],'original lifecycle map changed')
    def native(self):return N.edge(self.port,'Read')
    def events(self,kind):return [e for e in self.native()['events'] if e['kind']==kind]
    def phase(self,walk,name,predicate):
        phase=walk.phase(name,predicate);return phase,self.native()['frame']
    def cycle(self,index):
        fixture=self.m['cycles'][index];worker=self.m['worker'];tree=fixture['tree'];stand=fixture['stand']
        identity=self.port.s.id+'_production_'+str(index)
        roles=dict(actor=worker,tree=tree,stand=stand)
        event_bound=int(self.colony['capture_events']);object_bound=int(self.colony['capture_objects'])
        begin=N.edge(self.port,'Begin',identity+','+str(event_bound)+','+str(object_bound)+';'+','.join(k+'='+v for k,v in roles.items()))
        need(begin['active'] is True,'native lifecycle recorder did not start');self.active_native=True
        E.begin(self.port.call,identity,event_bound,object_bound,[tree,stand],['bank']);self.active_economy=identity
        manifest=dict(self.colony,craft_tree=tree,claim_a=stand);walk=W.Walk(self.port,manifest);self.partial=walk.record
        frames=[begin['frame']];phases=[]
        walk.order(worker,'Harvest',targetAId=tree)
        phase,frame=self.phase(walk,'cycle original harvest',lambda:any(e.get('plant')==tree and e.get('actor')==worker and e.get('job')=='Harvest' for e in self.events('plant_collected')));phases.append(phase);frames.append(frame)
        configured=self.port.call('jawa/configure_bill',giverId=self.colony['hand_bench'],billIndex=self.m['billIndex'],repeatMode='repeatcount',repeatCount=1,storeMode='dropfloor',suspended=False)
        need(configured.get('repeatCount')==1 and configured.get('suspended') is False,'original bill did not accept one actual native iteration')
        W.checked(self.port,'jawa/do_bill_now',pawnId=worker,billGiverId=self.colony['hand_bench'],workGiverDef='DoBillsWorktable',waitTicks=0)
        phase,frame=self.phase(walk,'cycle actual blanket recipe',lambda:any(e.get('actor')==worker and e.get('recipe')==W.BLANKET_RECIPE for e in self.events('recipe_product')));phases.append(phase);frames.append(frame)
        suspended=self.port.call('jawa/configure_bill',giverId=self.colony['hand_bench'],billIndex=self.m['billIndex'],suspended=True)
        need(suspended.get('suspended') is True,'original lifecycle bill did not suspend between iterations')
        produced=[e for e in self.events('recipe_product') if e.get('actor')==worker and e.get('recipe')==W.BLANKET_RECIPE];need(len(produced)==1,'native cycle produced zero/multiple blanket receipts')
        blanket=produced[0]['product']
        walk.order(worker,'RM_SmotherVenomvine',targetAId=stand,targetBId=blanket,count=1)
        phase,frame=self.phase(walk,'cycle actual blanket wrapping',lambda:any(e.get('stand')==stand for e in self.events('claim_start')));phases.append(phase);frames.append(frame)
        phase,frame=self.phase(walk,'cycle native claim maturation',lambda:any(e.get('stand')==stand for e in self.events('claim_payout')));phases.append(phase);frames.append(frame)
        native=N.edge(self.port,'Stop');self.active_native=False;economy=E.collect(self.port.call,identity);self.active_economy=None
        # Native stop leaves complete raw receipts available in this row; the
        # next Begin clears owned recorder state rather than accumulating30runs.
        retention=self.port.static(RETENTION,'ReadRetention')
        textures=self.port.call('jawa/texture_memory',packageIds='mandrake.rm.biomes,mandrake.rm.leaningscrub',limit=500)
        saved=self.port.save(identity)
        row=dict(index=index,native=native,frames=frames,economy=economy,retention=retention,textures=textures,save=saved,phases=phases,original=fixture)
        row['faults']=cycle_faults(row,self.m);self.rows.append(row)
        need(not row['faults'],'actual production cycle refuses: '+'; '.join(row['faults']))
        return row
    def run(self):
        need(self.native()['active'] is False,'another current-map native observer is active')
        need(E.read(self.port.call,'Read')['active'] is False,'another current-map economy recorder is active')
        release_waiting(self.port,self.m['colonists'])
        duration=float(self.port.get(L.SETTINGS,'smotherDays'));need(120<=duration<=600,'actual supported full claim duration unread')
        self.m=dict(self.m,duration=int(self.port.static(CLOCK,'get_ClaimTicks')));scale=self.m['pass_interval']/self.m['duration'];original=None
        before_bills=self.port.call('jawa/bill_list',thingId=self.colony['hand_bench'])
        selected=[b for b in before_bills['bills'] if b['index']==self.m['billIndex']]
        need(len(selected)==1 and selected[0]['recipeDefName']==W.BLANKET_RECIPE and selected[0]['suspended'] is True,'original one staged bill changed or is already active')
        print('persistence phase preview '+json.dumps(dict(cycles=COUNT,phases_per_cycle=PHASES,phase_tick_limit=W.LIMIT,max_ticks=self.m['max_ticks'],originals=[r['stand'] for r in self.m['cycles']],proof_clock_scale=scale)))
        try:
            with clock_scale(self.port,scale):
                for index in range(COUNT):self.cycle(index)
            bad=series_faults(self.rows,self.m)
            after_bills=self.port.call('jawa/bill_list',thingId=self.colony['hand_bench'])
            if after_bills['billCount']!=before_bills['billCount']:bad.append('actual native bill records grew across completed lifecycle iterations')
            print('actual production persistence worst=%d native lifecycle/retention faults limit=0 cases=%d'%(len(bad),len(self.rows)))
            return dict(outcome='FAIL' if bad else 'PASS',worst=len(bad),limit=0,cases=len(self.rows),faults=bad,manifest=self.m,cycles=self.rows,flight_preflights=getattr(self.port,'flight_checks',[]),compression='native claim schedule only; full frozen duration retained; no30day elapsed-growth claim')
        except (W.Unmeasured,W.Failed,ValueError,KeyError,TypeError) as error:
            original=error
            outcome='UNMEASURED' if isinstance(error,W.Unmeasured) or 'profiler unavailable' in str(error) else 'FAIL'
            print('actual production persistence worst=%s native lifecycle/retention faults limit=0 cases=%d'%('unmeasured' if outcome=='UNMEASURED' else '1',len(self.rows)))
            return dict(outcome=outcome,worst=None if outcome=='UNMEASURED' else 1,limit=0,cases=len(self.rows),why=str(error),manifest=self.m,cycles=self.rows,partial=self.partial,flight_preflights=getattr(self.port,'flight_checks',[]))
        except BaseException as error:original=error;raise
        finally:
            failures=[]
            try:self.port.call('jawa/configure_bill',giverId=self.colony['hand_bench'],billIndex=self.m['billIndex'],suspended=True)
            except BaseException as error:failures.append('original production bill cleanup failed: '+str(error))
            for active,stop in ((self.active_native,lambda:N.edge(self.port,'Stop')),(self.active_economy,lambda:E.collect(self.port.call,self.active_economy))):
                if active:
                    try:stop()
                    except BaseException as error:failures.append('production capture cleanup failed: '+str(error))
            if failures:
                if original is not None:
                    for note in failures:original.add_note(note)
                    raise original
                raise RuntimeError('; '.join(failures))



def run(session,colony,manifest):return Runner(session,colony,manifest).run()
