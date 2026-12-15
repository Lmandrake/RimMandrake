"""Acquire untouched genuine base-composition saves; never strips save history.

Offline scan and preparation plans contact no game. The transport functions are
called only after the landed live gate, under the named game's actual lease.
"""
from pathlib import Path
import argparse,hashlib,json,os,re,xml.etree.ElementTree as ET
from loaded_payload_protocol import need

OFFICIAL=frozenset(('ludeon.rimworld','ludeon.rimworld.royalty','ludeon.rimworld.ideology','ludeon.rimworld.biotech','ludeon.rimworld.anomaly','ludeon.rimworld.odyssey'))
INSTRUMENTATION=frozenset(('brrainz.harmony','brrainz.rimbridgeserver','ray1203.simplecamerasetting','void.charactereditor','owlchemist.cherrypicker'))
BASE=OFFICIAL|INSTRUMENTATION
# A bridge load reads the saved ticksGame plus one engine load tick (saved 1 -> 2, 4503 -> 4504; Steve1, 2026-12-13).
# Any other post-load clock means game time ran during the addition, or no load happened.
LOAD_TICKS=1


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda:stream.read(1024*1024),b''):h.update(chunk)
    return h.hexdigest()


def metadata(path):
    with Path(path).open('rb') as stream:
        for _,element in ET.iterparse(stream,events=('end',)):
            if element.tag=='meta':
                ids=[(e.text or '').lower().strip() for e in element.findall('modIds/li')]
                need(ids and len(ids)==len(set(ids)),'actual source modIds absent/duplicated')
                return dict(packageIds=ids,gameVersion=element.findtext('gameVersion'))
    raise ValueError('actual source metadata absent')


def canonical(path):
    import canonical_saves
    names,starts=canonical_saves.read()
    name=Path(path).stem.lower()
    return name in {n.lower() for n in names} or any(name.startswith(p.lower()) for p in starts)


def original_snapshot(path):
    root=ET.parse(path).getroot();game=root.find('game');need(game is not None,'actual source game absent')
    maps=[]
    for node in game.findall('maps/li'):
        rows=[]
        for thing in node.findall('things/thing'):
            identity=thing.findtext('id');definition=thing.findtext('def');position=thing.findtext('pos')
            if identity and definition and position:
                parts=re.findall(r'-?\d+',position);need(len(parts)==3,'actual source IntVec3 position unread')
                rows.append(dict(id=identity,def_=definition,x=int(parts[0]),z=int(parts[2]),stackCount=int(thing.findtext('stackCount') or '1')))
        dims=re.findall(r'\d+',node.findtext('mapInfo/size') or '')
        need(len(dims)==3,'actual source map size unread')
        maps.append(dict(mapId=int(node.findtext('uniqueID')),size=[int(dims[0]),int(dims[2])],parent=node.findtext('mapInfo/parent'),things=rows))
    need(maps,'actual source has no native maps')
    return dict(tick=int(game.findtext('tickManager/ticksGame')),current_map_index=int(game.findtext('currentMapIndex') or '0'),maps=maps,identity_scope='explicit native serialized map things; compressed recreatable native objects have no promised prior ThingID')


def inspect_source(path):
    path=Path(path).resolve();need(path.is_file() and path.suffix.lower()=='.rws','actual source save missing')
    protected=canonical(path)
    before=digest(path);meta=metadata(path);mods=set(meta['packageIds'])
    faults=[]
    if not OFFICIAL<=mods:faults.append('source lacks one of the five actual DLCs or Core')
    if mods-BASE:faults.append('source contains gameplay mods: '+','.join(sorted(mods-BASE)))
    classes=[];custom=[];map_ids=[]
    # Scan full genuine candidates; do not read 1GB of rejected gameplay saves.
    if not faults:
        for _,element in ET.iterparse(path,events=('end',)):
            cls=element.attrib.get('Class','')
            if cls and (cls.startswith(('RimMandrake.','RM_')) or ('.' in cls and not cls.startswith(('Verse.','RimWorld.','System.')))):classes.append(cls)
            if element.tag.startswith(('rm','RM_')) or (element.text or '').strip().startswith('RM_'):custom.append(element.tag)
            if element.tag=='uniqueID' and element.text and element.text.lstrip('-').isdigit():map_ids.append(int(element.text))
            element.clear()
        if classes:faults.append('source contains non-base serialized classes')
        if custom:faults.append('source contains custom mod fields/def references')
        if not map_ids:faults.append('source has no original native map identity')
    original=original_snapshot(path) if not faults else None
    if original:map_ids=[m['mapId'] for m in original['maps']]
    need(digest(path)==before,'source save changed during acquisition')
    return dict(path=str(path),saveName=path.stem,bytes=path.stat().st_size,sha256=before,metadata=meta,custom_classes=sorted(set(classes)),custom_fields=sorted(set(custom)),native_unique_ids=map_ids,eligible=not faults,canonical=protected,loadable=not protected and not faults,original=original,faults=faults,
                provenance='actual untouched source XML, original metadata/hash; instrumentation mods disclosed, no gameplay mods')


def acquire_disposable(source,destination):
    """Unchanged byte copy; protected canonical originals are read-only inputs."""
    import shutil
    record=inspect_source(source);need(record['eligible'],'source is not a genuine base composition')
    destination=Path(destination).resolve();need(not canonical(destination),'a disposable destination cannot be canonical')
    need(not destination.exists(),'never overwrite a prior-save acquisition')
    destination.parent.mkdir(parents=True,exist_ok=True)
    with Path(source).open('rb') as src,destination.open('xb') as dst:shutil.copyfileobj(src,dst)
    need(digest(destination)==record['sha256'] and digest(source)==record['sha256'],'source/copy bytes changed during acquisition')
    copied=inspect_source(destination);copied['origin']=dict(path=str(Path(source).resolve()),sha256=record['sha256'],canonical=record['canonical'],operation='unchanged disposable byte copy; original never loaded or written')
    return copied


def _def_fields(session,names):
    names=sorted(set(names));out={}
    for start in range(0,len(names),200):
        batch=names[start:start+200]
        reply=_call(session,'jawa/get_defs',defs=';'.join('ThingDef/'+n for n in batch),fields='category,passability',limit=200)
        rows=reply.get('defs') or [];need(not reply.get('malformed') and len(rows)==len(batch) and all(r.get('found') for r in rows),'native def fields unread: '+','.join(batch))
        out.update({r['defName']:r['fields'] for r in rows})
    return out


def load_wiped_filth(session,original,rows):
    """-> {ThingID: covering defs} of serialized filth the engine itself wiped on load.

    Map.FinalizeLoading spawns compressed chunks and buildings after full-saved filth with WipeMode.FullRefund, and
    GenSpawn.SpawningWipes wipes filth under any thing whose passability is not Standable. Only a filth whose live cell
    now holds such a thing is excused; any other missing object stays a fault in source_identity_faults."""
    present={r['id'] for r in rows};missing=[t for t in original['things'] if t['id'] not in present]
    if not missing:return {}
    fields=_def_fields(session,[t['def_'] for t in missing]);out={}
    for thing in missing:
        if fields[thing['def_']].get('category')!='Filth':continue
        cell=_call(session,'rimworld/get_cell_info',x=thing['x'],z=thing['z']).get('cell') or {}
        here=[t.get('defName') for t in cell.get('things') or [] if t.get('defName')]
        need(cell.get('x')==thing['x'] and cell.get('z')==thing['z'],'native cell unread for missing filth '+thing['id'])
        cover=_def_fields(session,here) if here else {}
        blocking=sorted(n for n,f in cover.items() if f.get('category')!='Filth' and f.get('passability')!='Standable')
        if blocking:out[thing['id']]=blocking
    return out


def source_identity_faults(original,current,rows,engine_wiped=()):
    bad=[]
    try:
        need(current['mapId']==original['mapId'] and [current['sizeX'],current['sizeZ']]==original['size'],'actual original source map identity/size changed')
        actual={r['id']:r for r in rows};need(len(actual)==len(rows),'duplicate actual native ThingID')
        for expected in original['things']:
            if expected['id'] in engine_wiped and expected['id'] not in actual:continue
            row=actual.get(expected['id']);need(row is not None,'original serialized native ThingID missing: '+expected['id'])
            need(row.get('def')==expected['def_'] and row.get('x')==expected['x'] and row.get('z')==expected['z'] and row.get('stackCount',1)==expected['stackCount'],'original native object changed: '+expected['id'])
    except (KeyError,ValueError,TypeError) as error:bad.append(str(error))
    return bad


def scan(folders):
    rows=[];skipped=[];errors=[]
    for folder in folders:
        folder=Path(folder)
        if not folder.is_dir():errors.append(dict(path=str(folder),why='source folder missing'));continue
        for path in sorted(folder.rglob('*.rws')):
            if canonical(path):skipped.append(str(path))
            try:
                meta=metadata(path);mods=set(meta['packageIds'])
                if OFFICIAL<=mods and mods<=BASE:rows.append(inspect_source(path))
                else:rows.append(dict(path=str(path.resolve()),metadata=meta,eligible=False,faults=['not actual complete base composition']))
            except (ValueError,OSError,ET.ParseError) as error:errors.append(dict(path=str(path),why=str(error)))
    return dict(read=len(rows),canonical_read=skipped,rows=rows,errors=errors,candidates=[r for r in rows if r['eligible']])


def preparation_plan(game,output):
    need(game in ('ArchBig','ArchSmall','Steve1','Steve2'),'name the actual free game')
    return dict(schema=1,state='PREPARATION',game=game,gate='python3 src/RimMandrake/rimflow/report_cards.py live-gate LeaningScrub',
                base_composition=sorted(BASE),composition_note='Core+all fiveDLC; harness/UI instrumentation only; no LS/Biomes/gameplay packages',
                steps=['Take the free named game, honor OWNER holds and pipe off, and read the OPEN live gate before preparation.',
                       'FAST PATH for an existing genuine base source: inspect its untouched XML/classes/fields/original identities and SHA offline; copy the exact unchanged bytes under a new disposable name into the actual game Saves folder. No base-tier swap or new base-world creation is needed.',
                       'Use the authorized main small tier and normal deployment/restart rules, then open that installed disposable source. Observe the real native load, source identities/defaults and complete living log before staging the range. The original base source bytes remain unchanged.',
                       'If a scene session already has a disposable map, install_source(session,record,name) additionally proves native/local host agreement. A preparation driver starting at menu can install verified unchanged bytes through the actual registered game_paths Saves path before Scene.open(name); it must preserve the original source SHA and provenance.',
                       'Only if no genuine source exists: an actual base-composition disposable session may be captured by prepare(session,saveName,output) before LS is enabled. No world-generation tool or forged/stripped history is supplied. Missing genuine origin stays an explicit preparation requirement.',
                       'After successful addition observation, stage the original main saved range and its baseline. Never reload the prior source inside a saved-range read.'],
                output=str(Path(output).resolve()),no_history_rewrite=True)


def _call(session,tool,**args):
    reply=session._look(tool,**args)
    # A tool with no payload `success` (rimworld/get_game_info) is judged by its completed envelope alone.
    ok=isinstance(reply,dict) and (reply.get('success') is True or ('success' not in reply and (reply.get('operation') or {}).get('Success') is True))
    need(ok,'native prior-save transport refused '+tool+': '+str(reply));return reply


def _native_file(session,name):
    folder=_call(session,'jawa/static_call',type='Verse.GenFilePaths',method='get_SavedGamesFolderPath',args='')['result']
    need(name and not any(c in name for c in '/\\|;,'),'plain actual save name required')
    native=str(folder).rstrip('/\\')+('\\' if '\\' in str(folder) else '/')+name+'.rws'
    if os.name!='nt' and len(native)>2 and native[1]==':':
        import game_paths
        local=Path(game_paths.win_to_wsl(native))
    else:local=Path(native)
    return native,local


def _identities(session):
    import scene_recovery as R
    # Recovery's digest uses exact native tick/map and all actual gameplay IDs,
    # not labels/render state. Keep raw map and counts beside the independent hash.
    class Bridge:
        def call(self,tool,**kwargs):return _call(session,tool,**kwargs)
    bridge=Bridge();_call(session,'rimworld/pause_game',pause=True)
    return dict(map=_call(session,'jawa/map_info'),game=_call(session,'rimworld/get_game_info'),digest=R._digest(bridge))


def _gate():
    import sys
    root=Path(__file__).resolve().parents[3];sys.path.insert(0,str(root/'src/RimMandrake/rimflow'))
    import report_cards
    # makes_save: this preparation is a step of the rehearsal that makes the standing save (range_live.py passes the same)
    gate=report_cards.live_gate(str(root),'LeaningScrub',makes_save=True);need(gate['state']=='OPEN','live gate closed before prior-save preparation: '+str(gate.get('why')))
    return gate


def _host(session,native,path):
    import uuid
    marker=path.parent/('prior_source_host_'+uuid.uuid4().hex+'.probe');token=uuid.uuid4().hex
    marker_native=native[:-len(path.name)]+marker.name
    try:
        marker.write_text(token)
        actual=_call(session,'jawa/static_call',type='System.IO.File',method='ReadAllText',args=marker_native)['result']
        need(actual==token,'prior-save native/local host identity differs before mutation')
    finally:marker.unlink(missing_ok=True)


def prepare(session,name,output):
    gate=_gate()
    loaded=_call(session,'jawa/running_mods',details=True,loadedOf='ours');mods={str(x).lower() for x in loaded['packageIds']}
    need(OFFICIAL<=mods and mods<=BASE,'actual loaded composition is not base-only before LS')
    from loaded_payload_range import Port
    import loaded_map_flights as F
    port=Port(session,[0,0,250,250]);F.require_clear(port)
    before=_identities(session);native,path=_native_file(session,name)
    need(not path.exists(),'preparation never overwrites an existing source save');_host(session,native,path)
    _call(session,'rimworld/save_game',saveName=name);record=inspect_source(path)
    need(record['eligible'],'native base save failed actual serialized source census: '+str(record['faults']))
    after=_identities(session);need(before['digest']==after['digest'],'base identity/clock changed while saving')
    record.update(state='CAPTURED_BASE',loaded=loaded,before=before,after=after,native_path=native,base_created_before_LS=True)
    Path(output).parent.mkdir(parents=True,exist_ok=True);Path(output).write_text(json.dumps(record,indent=2)+'\n');return record


def install_source(session,record,name):
    """Gated byte-copy into the actual named game's Saves; no game load."""
    _gate();native,path=_native_file(session,name);_host(session,native,path)
    candidates=[record['path']]
    if record.get('origin',{}).get('path'):candidates.append(record['origin']['path'])
    originals=[Path(p) for p in candidates if Path(p).is_file() and digest(p)==record['sha256']]
    need(originals,'unchanged original source bytes are absent on this actual game host; transfer the recorded exact SHA first')
    copied=acquire_disposable(originals[0],path);copied['recorded_origin']=record.get('origin',dict(path=record['path'],sha256=record['sha256']))
    copied['native_path']=native;return copied


def reload_source(session,name):
    """Actual Scene lifecycle in preparation, before any original range maps."""
    required=('_end_hand','_load','_settle','_arm','_receipt')
    need(all(callable(getattr(session,key,None)) for key in required) and hasattr(session,'contract') and type(getattr(session,'_insession',None)) is bool,'actual Scene reload/rearm transport missing; no guessed authority fallback')
    if session._insession:
        session._end_hand('close',session.id);session._insession=False
    session._load({'did':[]},name,session._receipt('range.prior.source.load'))
    session._settle({'did':[]},name)
    session._arm({'did':[]},session.contract,session._receipt('range.prior.source.rearm'))


def add_to_loaded_small(session,record,output):
    gate=_gate()
    source=inspect_source(record['path']);need(source['loadable'] and source['sha256']==record['sha256'],'original genuine source bytes changed before LS load')
    loaded=_call(session,'jawa/running_mods',details=True,loadedOf='ours');mods={str(x).lower() for x in loaded['packageIds']}
    need(OFFICIAL<=mods and ('mandrake.rm.biomes' in mods or 'mandrake.rm.leaningscrub' in mods),'actual LS main small tier not loaded')
    import small_list
    root=Path(__file__).resolve().parents[3];why=small_list.walk_save_why(str(root),'LeaningScrub',loaded['packageIds'])
    need(why is None,'prior-save addition requires actual authorized small tier: '+str(why))
    native,path=_native_file(session,source['saveName']);_host(session,native,path)
    need(path.resolve()==Path(source['path']).resolve(),'source is not installed in the actual game Saves folder')
    # This is PREPARATION before range maps exist: no saved-range rearm/rebind.
    from scene_log_guard import Guard
    from types import SimpleNamespace
    log_records=[]
    context=SimpleNamespace(session=type('Bridge',(),{'call':lambda _,tool,**a:_call(session,tool,**a)})(),_record=lambda name,data:log_records.append(dict(name=name,data=data)))
    guard=Guard(context,'prior_unmodded_addition');error=None
    try:
        reload_source(session,source['saveName'])
        actual=_identities(session);source_original=source['original'];need(actual['game']['ticksGame']==source_original['tick']+LOAD_TICKS,'original source clock changed during actual LS addition')
        original_map=actual['map']['mapId'];identity_rows=[]
        map_error=None
        try:
            for original in source_original['maps']:
                _call(session,'jawa/set_current_map',mapId=original['mapId'])
                current=_call(session,'jawa/map_info');things=_call(session,'jawa/list_things',includePawns=True,limit=2147483647)
                need(things.get('isCompleteList') is True,'actual original-map identity census truncated')
                wiped=load_wiped_filth(session,original,things['things'])
                faults=source_identity_faults(original,current,things['things'],wiped);need(not faults,'; '.join(faults))
                identity_rows.append(dict(original_map=original['mapId'],current=current,things=things,engine_load_wiped=wiped))
        except BaseException as ex:map_error=ex;raise
        finally:
            try:_call(session,'jawa/set_current_map',mapId=original_map)
            except BaseException as ex:
                if map_error is not None:map_error.add_note('original source map restore failed: '+str(ex))
                else:raise
        need(inspect_source(record['path'])['sha256']==source['sha256'],'LS load overwrote original prior source bytes')
        from loaded_payload_range import Port,loaded_manifest
        port=Port(session,[0,0,250,250]);manifest=loaded_manifest(port);need(not manifest['faults'],'loaded LS payload missing after actual addition')
        retention=port.static('RimMandrake.LeaningScrub.RM_ProductionRetentionObservation','ReadRetention')
        need(retention['source']=='native_production_retention' and retention['map']==original_map and retention['claim_refs']==[] and retention['pending_refs']==[],'absent prior LS claim fields did not initialize empty')
        need(retention['economy']['active'] is False and retention['economy']['events']==0 and retention['economy']['watched']==0 and retention['economy']['actors']==0 and retention['economy']['transient_refs']==[] and retention['native']['active'] is False and retention['native']['events']==0 and retention['native']['watched']==0 and retention['native']['roles']==0,'new absent LS observation fields did not initialize normally')
        result=dict(state='OBSERVED_ADDITION',source=source,loaded=loaded,actual=actual,original_identity_readings=identity_rows,loaded_payload=manifest,absent_field_defaults=retention,provenance='actual base-created source bytes loaded normally after enabling authorized LS tier; no history conversion or stripped metadata')
        guard.finish();result['log_records']=log_records
        print('prior base addition worst=0 original identity/default/log faults limit=0 cases=%d'%sum(len(m['things']) for m in source_original['maps']))
        Path(output).write_text(json.dumps(result,indent=2)+'\n');return result
    except BaseException as ex:error=ex;raise
    finally:
        try:guard.finish()
        except BaseException as ex:
            if error is not None:error.add_note('base addition living-log observation failed: '+str(ex))
            else:raise


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='verb',required=True)
    p=sub.add_parser('scan');p.add_argument('folders',nargs='+',type=Path);p.add_argument('--output',required=True,type=Path)
    p=sub.add_parser('inspect');p.add_argument('source',type=Path);p.add_argument('--output',required=True,type=Path)
    p=sub.add_parser('acquire');p.add_argument('source',type=Path);p.add_argument('destination',type=Path);p.add_argument('--output',required=True,type=Path)
    p=sub.add_parser('plan');p.add_argument('--game',required=True);p.add_argument('--output',required=True,type=Path)
    args=parser.parse_args();result=scan(args.folders) if args.verb=='scan' else inspect_source(args.source) if args.verb=='inspect' else acquire_disposable(args.source,args.destination) if args.verb=='acquire' else preparation_plan(args.game,args.output)
    args.output.parent.mkdir(parents=True,exist_ok=True);args.output.write_text(json.dumps(result,indent=2)+'\n');print(str(args.output.resolve()))
    return 0

if __name__=='__main__':raise SystemExit(main())
