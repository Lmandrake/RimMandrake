"""Read raw native facts for original saved Ripple subjects.

These expectations come from the locked weather/cover/lee/visibility bars.
No helper verdict, requested setting, or hediff presence supplies a pass.
"""
import math
class Unmeasured(RuntimeError):pass

def need(ok,why):
    if not ok:raise Unmeasured(why)

def finite(x):return type(x) in (int,float) and math.isfinite(x)

def select_roster(packet):
    need(packet.get('schema')==1 and packet.get('source')=='native_ripple_roster','actual loaded PawnKind roster absent')
    maximum=packet.get('max_body');need(finite(maximum) and maximum>0,'actual body limit must be finite and positive')
    rows=packet.get('kinds');need(isinstance(rows,list),'actual loaded PawnKind roster unread')
    valid=[r for r in rows if r.get('animal') is True and r.get('predator') is False and finite(r.get('body')) and r['body']>0 and finite(r.get('flight')) and r['flight']==0 and finite(r.get('speed')) and r['speed']>0 and r.get('save_compressible') is False]
    def one(predicate,label):
        candidates=[r for r in valid if predicate(r)];need(candidates,'no actual grounded loaded '+label+' candidate; no guessed kind substitute')
        return sorted(candidates,key=lambda r:(r['speed'],r['body'],r['kind']))[0]
    return dict(small=one(lambda r:r['body']<=maximum and not r.get('swimmer'),'small'),medium=one(lambda r:maximum<r['body']<=2*maximum and not r.get('swimmer'),'Gale-only body-band'))


def offences(manifest,record):
    bad=[];rows=record.get('snapshots',[]);name=record.get('name','');mode=record.get('mode');roles=record.get('subjects') or list(k for k in manifest['ids'] if k!='observer')
    if len(rows)<2:return ['UNMEASURED: fewer than two independent native snapshots']
    if mode not in ('still','moving'):bad.append('native motion regime absent')
    previous=record.get('from_tick',-1)
    for snap in rows:
        if snap.get('schema')!=1 or snap.get('source')!='native_ripple_snapshot' or snap.get('install_errors'):bad.append('native snapshot/hook provenance absent');continue
        if any(snap.get('bindings',{}).get(k) is not True for k in ('shot','target','designate','hunt')):bad.append('actual targetability patch binding missing')
        for field in ('map','tile','size'):
            if snap.get(field)!=manifest.get(field):bad.append('saved original '+field+' changed')
        if snap.get('observer')!=manifest['ids']['observer']:bad.append('saved observer substituted')
        tick=snap.get('tick')
        if type(tick) is not int or tick<=previous or tick>record.get('to_tick',-1):bad.append('native clock missing/repeated/outside actual phase')
        previous=tick if type(tick) is int else previous
        if snap.get('weather')!=record.get('weather'):bad.append('actual native weather differs from phase')
        if not finite(snap.get('max_body')) or snap['max_body']!=manifest['max_body']:bad.append('actual body limit changed')
        pawns=snap.get('pawns',[]);by={p.get('id'):p for p in pawns}
        if len(by)!=len(pawns) or set(by)!=set(v for k,v in manifest['ids'].items() if k!='observer'):bad.append('original full pawn census changed')
        for role in roles:
            if role not in manifest['ids']:bad.append('unknown subject role');continue
            pid=manifest['ids'][role];p=by.get(pid)
            if p is None:bad.append('original subject missing: '+pid);continue
            if p.get('def')!=manifest['original_defs'][pid]:bad.append('original race changed: '+pid)
            if p.get('dead') is not False or p.get('flying') is not False or p.get('flight_capable') is not False:bad.append('original subject is dead/flying/flight-capable: '+pid)
            keys=('wild','animal','downed','mental','moving','cover','lee','ripple','hidden','hidden_player','shot','target','designate','hunt_designated','hunt_policy_keep','hunt_snapshot_called')
            if any(type(p.get(k)) is not bool for k in keys):bad.append('native boolean fact missing: '+pid);continue
            if p['hunt_snapshot_called']:bad.append('readonly snapshot invoked native Hunt scanner')
            if not finite(p.get('body')) or p['body']<=0 or not finite(p.get('alpha')):bad.append('native size/alpha unread')
            if role!='medium' and not 0<p['body']<=manifest['max_body']:bad.append('small original outside actual band')
            if role=='medium' and not manifest['max_body']<p['body']<=2*manifest['max_body']:bad.append('medium original outside actual Gale band')
            if role=='bare' and p['cover']:bad.append('bare positive control gained cover')
            if role!='bare' and not p['cover']:bad.append('original cover control absent: '+role)
            if role=='tame' and p['wild']:bad.append('tame original is not actually tame')
            if role=='mental' and (not p['mental'] or p.get('mental_def')!='PanicFlee'):bad.append('nonaggressive native PanicFlee control absent')
            if role=='swimmer' and p.get('swimmer') is name.startswith('swimmer_off'):bad.append('actual swimmer-kit control state differs')
            if name.startswith('downed') and role=='downed' and not p['downed']:bad.append('actual downed negative input absent')
            if role in ('lee','reverse','furniture'):
                genuine=role=='lee' and snap.get('wakes_on') is True and not name.endswith('_beyond')
                if p['lee']!=genuine:bad.append('physical native lee control differs: '+role)
            expected=role not in ('bare','tame','mental','swimmer')
            if role=='medium':expected=record['weather']=='RM_Gale'
            if role=='swimmer':expected=name.startswith('swimmer_off')
            if p['downed']:expected=False
            if name.startswith('off'):
                expected=False
                if snap.get('ripple_on') is not False:bad.append('off control did not read actual disabled feature')
            elif snap.get('mod_on') is not True or snap.get('ripple_on') is not True:bad.append('active control did not read actual enabled feature')
            if mode=='moving':
                if not p['moving']:bad.append('moving class contains a stopped native subject: '+role)
                if record['weather']=='RM_Stall' or p['lee']:expected=False
            elif p['moving']:bad.append('still class contains a moving native subject: '+role)
            elif not p['downed'] and p.get('job')!='Wait':bad.append('still class lacks actual pinned Wait: '+role)
            if p['hidden']!=expected:bad.append(role+': native psychological visibility disagrees with locked regime')
            if p['ripple']!=expected:bad.append(role+': actual Ripple hediff disagrees with settled regime')
            if p['hidden_player']:bad.append(role+': original became invisible to player')
            if not p['downed']:
                if p['shot']==expected or p['target']==expected:bad.append(role+': actual ranged targeting does not agree with visibility')
                if role!='tame' and not p['hunt_designated'] and p['designate']==expected:bad.append(role+': actual Hunt designation does not agree with visibility')
                if p['hunt_policy_keep']==expected:bad.append(role+': live existing-Hunt policy does not agree with visibility')
    if mode=='moving':
        for role in roles:
            cells=[tuple(p.get('cell',[])) for s in rows for p in s.get('pawns',[]) if p.get('id')==manifest['ids'].get(role)]
            if len(set(cells))<2:bad.append('moving class has no changed original native cells: '+role)
    return sorted(set(bad))


def hunt_offences(manifest,rows):
    good=[];bad=[]
    for row in rows:
        if row.get('actor')!=manifest['ids']['observer'] or row.get('target')!=manifest['ids']['designated'] or row.get('map')!=manifest['map'] or row.get('designated') is not True:bad.append('natural Hunt callback changed original actor/target/map/designation');continue
        if any(type(row.get(k)) is not bool for k in ('result','body_ran','policy_keep','hidden')) or type(row.get('tick')) is not int:bad.append('natural Hunt callback facts absent');continue
        if row['hidden'] and not row['result'] and not row['body_ran'] and not row['policy_keep']:good.append('hidden')
        elif not row['hidden'] and row['result'] and row['body_ran'] and row['policy_keep']:good.append('visible')
    if set(good)!={'hidden','visible'}:bad.append('UNMEASURED: actual natural Hunt scanner needs hidden refusal and revealed positive result')
    return bad


def draw_offences(manifest,packet,ids,captures):
    bad=[]
    if packet.get('schema')!=1 or packet.get('source')!='native_ripple_observation' or packet.get('failure') or packet.get('install_errors') or packet.get('active') is not False:bad.append('native bounded draw capture incomplete')
    if set(packet.get('originals',[]))!=set(ids) or set(packet.get('drawn',[]))!=set(ids):bad.append('actual world draw did not cover original hidden/control subjects')
    rows=packet.get('draws',[])
    if not rows or set(r.get('id') for r in rows)!=set(ids):bad.append('actual final mesh dispatch rows absent')
    for i,r in enumerate(rows):
        if r.get('sequence')!=i+1 or r.get('map')!=manifest['map'] or type(r.get('tick')) is not int or type(r.get('frame')) is not int or not r.get('mesh') or not r.get('material') or not r.get('shader') or not r.get('texture') or not finite(r.get('alpha')) or not finite(r.get('camera_size')) or r['camera_size']<=0 or not isinstance(r.get('camera_zoom'),str) or not r['camera_zoom']:bad.append('native final mesh/material/clock/camera facts incomplete')
    if not captures or not all(isinstance(p,str) and p for p in captures):bad.append('actual ordinary-zoom native capture absent')
    return bad


def pass_offences(manifest,record,edge):
    bad=[]
    if edge.get('schema')!=1 or edge.get('source')!='native_stall_forms' or edge.get('complete') is not True or edge.get('install_errors'):return ['actual native Ripple pass recorder incomplete']
    interval=manifest.get('roster',{}).get('check_interval')
    if type(interval) is not int or interval<=0:return ['actual native Ripple pass interval unread']
    events=[r for r in edge.get('events',[]) if r.get('kind')=='native_ripple_tick']
    expected=list(range(record['from_tick']+1,record['to_tick']+1));expected=[t for t in expected if t%interval==0]
    if [e.get('tick') for e in events]!=expected:bad.append('native Ripple pass clock has missing/duplicate/foreign ticks')
    role=record['subjects'][0];pid=manifest['ids'][role]
    for e in events:
        if e.get('actor')!=manifest['ids']['observer'] or e.get('prey')!=pid or e.get('weather')!=record['weather']:bad.append('native Ripple pass changed original actor/prey/weather')
    for snap in record['snapshots']:
        rows=[e for e in events if type(e.get('tick')) is int and snap['tick']-interval<e['tick']<=snap['tick']]
        pawns=[p for p in snap['pawns'] if p['id']==pid]
        if len(rows)!=1 or len(pawns)!=1:bad.append('snapshot lacks corresponding actual original Ripple callback');continue
        e,p=rows[0],pawns[0]
        for key in ('cover','lee','hidden'):
            if e.get(key)!=p.get(key):bad.append('independent native Ripple callback disagrees with settled snapshot: '+key)
    return sorted(set(bad))


def lee_samples(manifest,records,role,regime):
    """Physical near/beyond lane membership, independently of native lee bool.

    The old pure checker uses 'lee' for the would-be geometric strip even
    when a reversed wall, furniture, or off setting creates no actual lee.
    """
    lane=manifest['lanes'][role];axis=lane['axis'];cross=1-axis;out=[]
    for record in records:
        if record.get('subjects')!=[role] or not record.get('name','').startswith(regime+'_'):continue
        for snap in record['snapshots']:
            p=next(p for p in snap['pawns'] if p['id']==manifest['ids'][role]);cell=p['cell']
            near=cell[axis]==lane['near'][axis] and abs(cell[cross]-lane['near'][cross])<=manifest['half']
            beyond=cell[axis]==lane['beyond'][axis] and abs(cell[cross]-lane['beyond'][cross])<=manifest['half']
            need(near or beyond,'actual original subject left declared physical lee/beyond strip')
            out.append(dict(lee=near,still=not p['moving'],moving=p['moving'],hidden=p['hidden'],actual_lee=p['lee'],cell=cell,tick=snap['tick']))
    return out
