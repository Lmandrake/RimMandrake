"""Thirty actual production cycles: native receipts and independent resources."""
import math
import economy_capture as E
from home_growth_observation import Unmeasured
from loaded_payload_protocol import need


def cycle_faults(row,manifest):
    bad=[]
    try:
        original=manifest['cycles'][row['index']];worker=manifest['worker'];tree=original['tree'];stand=original['stand']
        native=row['native'];need(native['schema']==1 and native['source']=='native_stall_forms' and native['complete'] is True and native['active'] is False and not native['install_errors'],'native production recorder incomplete')
        frames=row['frames'];need(len(frames)>=4 and all(f['map']==manifest['map'] for f in frames),'original native cycle map/frames changed')
        ticks=[f['tick'] for f in frames];need(ticks==sorted(ticks) and ticks[-1]>ticks[0],'cycle clock unread/backward')
        objects=lambda f:{o['id']:o for o in f['objects']}
        before=objects(frames[0]);after=objects(frames[-1]);claim_frames=[objects(f).get(stand) for f in frames]
        need(before[tree]['present'] is True and before[tree]['growth']>=1 and before[tree]['harvestable'] is True,'original genuinely mature harvest tree absent')
        need(after[tree]['present'] is True and after[tree]['growth']<1,'original harvested tree replaced/regrown')
        need(before[stand]['present'] is True and not before[stand]['claim']['smothered'] and after[stand]['present'] is False,'original stand did not complete one real lifecycle')
        events=native['events'];need([e['sequence'] for e in events]==list(range(1,len(events)+1)),'production receipts dropped/reordered')
        need(all(ticks[0]<=e['tick']<=ticks[-1] for e in events),'native receipt outside actual cycle window')
        harvest=[e for e in events if e['kind']=='plant_collected' and e.get('plant')==tree]
        craft=[e for e in events if e['kind']=='recipe_product' and e.get('actor')==worker and e.get('recipe')=='RM_Make_SmotherBlanket']
        claim=[e for e in events if e['kind']=='claim_start' and e.get('stand')==stand]
        payout=[e for e in events if e['kind']=='claim_payout' and e.get('stand')==stand]
        need(len(harvest)==len(craft)==len(claim)==len(payout)==1,'missing/repeated native harvest/craft/claim/payout')
        h,c,q,p=harvest[0],craft[0],claim[0],payout[0]
        from sweetline_range import harvest_base
        need(harvest_base(events,worker,tree,ticks[0],True)>0,'actual original tree provided no native positive harvested base yield')
        need(h['actor']==worker and h['job']=='Harvest' and h['mode']=='Harvest' and h['job_id'],'native harvest is not the original worker job')
        need(c['job']=='DoBill' and c['job_id'] and c['def']=='RM_SmotherBlanket' and c['count']==1 and c['product'],'native fresh blanket recipe receipt absent')
        need(h['tick']<=c['tick']<=q['tick']<p['tick'] and q['valid'] is True and q['production_job'] is True and p['natural'] is True,'production order/caller provenance differs')
        claims=[o['claim'] for o in claim_frames if o and o.get('present') and o.get('claim',{}).get('smothered')]
        need(claims and all(v['valid'] is True and v['duration']==manifest['duration'] and v['scheduled_duration']==manifest['pass_interval'] and v['due']==v['start']+v['scheduled_duration'] for v in claims),'frozen full duration or explicit native schedule changed')
        need(q['duration']==manifest['duration'] and q['due']==claims[0]['due'] and p['tick']>=q['due'],'maturation was premature or claim receipt disagreed')
        need(p['tick']-q['due']<manifest['pass_interval'],'due claim missed its first actual native pass')
        need(len(row['phases'])==4 and all(p['state']=='PASS' and 0<=p['ticks']<=6000 and p['limit']==6000 for p in row['phases']),'one of four bounded actual production phases incomplete')
        economy=row['economy'];verdict=E.evaluate(economy)
        need(verdict['outcome']=='PASS','independent native economy does not conserve: '+str(verdict))
        need(economy['before']['tick']==ticks[0] and economy['after']['tick']==ticks[-1] and economy['before']['map']==manifest['map'],'independent economy clock/map differs from native cycle')
        need(any(e['kind']=='produce' and e['id']==stand+':claim' and e['amount']==1 and e['tick']==q['tick'] for e in economy['events']),'native claim receipt has no same-tick independent production flow')
        before_ids={o['id'] for o in economy['before']['objects']};after_ids={o['id'] for o in economy['after']['objects']}
        need(c['product'] not in before_ids and any(e['kind']=='produce' and e['id']==c['product'] and e['amount']==1 and e['tick']==c['tick'] for e in economy['events']),'crafted blanket was already staged or no independent production flow exists')
        need(c['product'] not in after_ids and any(e['kind']=='consume' and e['id']==c['product'] for e in economy['events']),'fresh native blanket was not really consumed')
        need(any(o['def']=='RM_DeadVenomvine' and o['id'] not in before_ids and o['count']>0 for o in economy['after']['objects']),'native maturation produced no new physical wood')
        retention=row['retention'];need(retention['source']=='native_production_retention' and retention['map']==manifest['map'] and retention['tick']>=p['tick'],'native retention channel missing/map changed')
        retired={r['stand'] for r in manifest['cycles'][:row['index']+1]}
        need(not any(r.get('id') in retired for r in retention['claim_refs']+retention['pending_refs']),'destroyed matured stand remains retained by real claim registry')
        need(row['save']['bytes']>0 and row['save']['sha'],'actual native serialized bytes absent')
        texture=row['textures'];need(texture['success'] is True and not texture.get('measureErrors') and not texture.get('errors') and not texture.get('missing'),'native profiler/texture attribution incomplete')
        profiler=texture['totals']['profilerBytes'];need(type(profiler) is int and profiler>0,'native profiler unavailable; GC delta is no substitute')
    except (KeyError,TypeError,ValueError,IndexError,Unmeasured) as error:bad.append(str(error))
    return bad


def series_faults(rows,manifest):
    bad=[]
    try:
        need(len(rows)==len(manifest['cycles'])==30,'thirty actual production cycles required')
        need([r['index'] for r in rows]==list(range(30)),'cycle omitted/replayed/reordered')
        trees=[c['tree'] for c in manifest['cycles']];stands=[c['stand'] for c in manifest['cycles']]
        need(len(set(trees))==len(set(stands))==30 and not set(trees)&set(stands),'original finite input identities repeated')
        for row in rows:bad+=cycle_faults(row,manifest)
        need(all(a['native']['frame']['tick']<=b['frames'][0]['tick'] for a,b in zip(rows,rows[1:])),'actual cycles restarted an earlier baseline')
        products=[e['product'] for row in rows for e in row['native']['events'] if e['kind']=='recipe_product' and e.get('recipe')=='RM_Make_SmotherBlanket']
        need(len(products)==len(set(products))==30,'fresh native recipe product identity reused')
    except (KeyError,TypeError,ValueError,IndexError,Unmeasured) as error:bad.append(str(error))
    return bad


def addition_faults(record):
    """Re-read actual source bytes and independent native addition observations."""
    bad=[]
    try:
        import prior_save_acquisition as A
        source=A.inspect_source(record['source']['path'])
        need(source['loadable'] and source['sha256']==record['source']['sha256'],'actual genuine prior source absent, changed or protected')
        need(record['actual']['game']['ticksGame']==source['original']['tick']+A.LOAD_TICKS,'native original source clock changed during addition')
        expected={m['mapId']:m for m in source['original']['maps']};readings=record['original_identity_readings']
        need({r['original_map'] for r in readings}==set(expected) and len(readings)==len(expected),'one actual original source map was omitted/duplicated')
        for row in readings:
            need(row['things']['isCompleteList'] is True,'original native source census truncated')
            wiped=row.get('engine_load_wiped') or {}
            need(isinstance(wiped,dict) and all(isinstance(v,list) and v for v in wiped.values()),'engine load-wipe evidence unread')
            need(all(t['def_'].startswith('Filth') for t in expected[row['original_map']]['things'] if t['id'] in wiped),'a non-filth object was excused as an engine load wipe')
            bad+=A.source_identity_faults(expected[row['original_map']],row['current'],row['things']['things'],wiped)
        native=record['absent_field_defaults'];need(native['source']=='native_production_retention' and native['map']==record['actual']['map']['mapId'] and native['claim_refs']==[] and native['pending_refs']==[],'absent old LS claim fields did not initialize empty')
        need(native['economy']['active'] is False and native['economy']['events']==native['economy']['watched']==native['economy']['actors']==0 and native['economy']['transient_refs']==[],'new absent economy state did not initialize normally')
        need(native['native']['active'] is False and native['native']['events']==native['native']['watched']==native['native']['roles']==0,'new absent observation state did not initialize normally')
        import small_list
        from pathlib import Path
        root=Path(__file__).resolve().parents[3]
        why=small_list.walk_save_why(str(root),'LeaningScrub',record['loaded']['packageIds'])
        need(why is None,'actual added composition was not the authorized small tier: '+str(why))
        from validation import _payload_offences,_preservation_offences,_save_manifest,_payload_manifest,ALIAS_CONTROL,SHIPPED
        payload=record['loaded_payload'];expected_manifest=_payload_manifest()
        need(all(payload['manifest'][k]==expected_manifest[k] for k in ('deps','folds','worldgen','names','namespaces')),'source payload design changed since captured addition')
        need({r['defName'] for r in payload['shipped']}=={key.rsplit('/',1)[-1] for key in SHIPPED} and len(payload['shipped'])==len(SHIPPED),'native shipped definition probe universe incomplete')
        need(set(payload['loaded']['packageIds'])==set(record['loaded']['packageIds']),'native composition changed between addition and payload reads')
        missing=[r['defType']+'/'+r['defName'] for r in payload['shipped'] if r.get('found') is not True]
        bad+=_payload_offences(payload['manifest'],record['loaded']['packageIds'],missing)
        preservation=_save_manifest();probes=list(dict.fromkeys([ALIAS_CONTROL]+preservation['aliases']+preservation['tombstones']+preservation['products']))
        need({r['defName'] for r in payload['negative_probes']}=={key.rsplit('/',1)[-1] for key in probes} and len(payload['negative_probes'])==len(probes),'native alias/tombstone/product probe universe incomplete')
        found={r['defName'] for r in payload['negative_probes'] if r.get('found') is True}
        need(ALIAS_CONTROL.rsplit('/',1)[-1] in found,'native alias-type positive control absent during addition')
        resolved=lambda keys:[k for k in keys if k.rsplit('/',1)[-1] in found]
        bad+=_preservation_offences(resolved(preservation['aliases']),resolved(preservation['tombstones']),preservation['legacy'],resolved(preservation['products']),preservation['products'])
        logs=[r['data'] for r in record['log_records'] if r['name']=='whole-scene log window and same-list control']
        need(len(logs)==1 and logs[0]['scene']=='prior_unmodded_addition' and logs[0]['tap_loss']==0 and logs[0]['owned_errors']==[],'actual addition load log missing/lost/owned-error')
    except (KeyError,TypeError,ValueError,IndexError,OSError) as error:bad.append(str(error))
    return bad
