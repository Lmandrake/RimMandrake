"""Capture and seal a fresh look before an original saved scene is handed away.

Only published selector frames bind geometry. judge_beside owns identity,
blind launch, verdict validation and sealing. This module makes no verdict.
"""
import contextlib,copy,hashlib,json,re,shlex,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
for p in (HERE.parent/'rimflow',HERE.parent/'Utils'):
    if str(p) not in sys.path:sys.path.insert(0,str(p))
import judge_beside as J
import report_cards as RC


class LookFault(RuntimeError):pass

def need(ok,why):
    if not ok:raise LookFault(why)

def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()

def moved_parts(before,after):
    """-> which fingerprint parts differ ('settings, stations:<name>'), so a moved capture names what moved."""
    if not isinstance(before,dict) or not isinstance(after,dict):return 'parts unread'
    out=[]
    for key in sorted(set(before)|set(after)):
        if key=='stations' and isinstance(before.get(key),dict) and isinstance(after.get(key),dict):
            out+=['stations:'+n for n in sorted(set(before[key])|set(after[key])) if before[key].get(n)!=after[key].get(n)]
        elif before.get(key)!=after.get(key):out.append(key)
    return ', '.join(out) or 'nothing'

def at(value,path):
    need(isinstance(path,list) and path,'published selector path absent')
    try:
        for key in path:
            need((isinstance(value,dict) and isinstance(key,str)) or (isinstance(value,list) and type(key) is int and key>=0),'selector type mismatch')
            value=value[key]
    except (KeyError,IndexError,TypeError) as error:raise LookFault('original staged selector absent: '+str(path)) from error
    return copy.deepcopy(value)


def raw_only(value):
    if isinstance(value,dict):
        need(not(set(value)&set(('verdict','outcome','faults','expected','diagnosis','leaning','would_pass','criterion_verdict','refusals','passed'))),'builder verdict/expectation/diagnosis is not native evidence')
        for v in value.values():raw_only(v)
    elif isinstance(value,list):
        for v in value:raw_only(v)
    elif isinstance(value,str):need(not re.match(r'^(PASS|FAIL|REFUSE|UNMEASURED|CAPTURED)(?:\s|$)',value.strip()),'positive/negative proof words are not native observations')


def observation_clock(value,tick):
    if isinstance(value,dict):
        for key,v in value.items():
            if key in ('tick','tick_from','tick_to'):
                need(type(v) is int and 0<=v<=tick,'attached native observation has invalid/future game clock')
            observation_clock(v,tick)
    elif isinstance(value,list):
        for v in value:observation_clock(v,tick)


def check_rows(binding,entry,table,mod):
    checks=binding['checks'];tests=table.get('tests',{})
    if isinstance(tests,list):tests={r['id']:r for r in tests}
    for check in checks:
        row=tests.get(check);need(isinstance(row,dict),'actual published test ID absent: '+check)
        need(row.get('range_scene')==binding['range_scene'] and row.get('file')=='src/RimMandrake/'+mod+'/saved_range.py' and row.get('entry')=='read','published test still names a legacy/destructive callback: '+check)
        try:words=shlex.split(row.get('command',''))
        except ValueError as error:raise LookFault('published check command malformed: '+check) from error
        need(len(words[4:])%2==0,'published check command has an option without a value: '+check)
        options={words[i]:words[i+1] for i in range(4,len(words),2)}
        need(words[:4]==['python3','src/RimMandrake/Utils/range_live.py','visit',mod] and options.get('--scene')==binding['range_scene'] and bool(options.get('--game')),'published check command does not visit its actual retained range: '+check)
    bars=table.get('bars',[])
    if isinstance(bars,dict):bars=[dict(r,id=k) for k,r in bars.items()]
    by={r['id']:r for r in bars}
    need(all(bar in by and set(by[bar].get('decides',[]))&set(checks) for bar in entry['bars']),'published check IDs do not decide the selected locked bars')


def bind_frame(entry,staged):
    """Expand published selectors; never fall back to a legacy fixed rectangle."""
    spec=entry.get('saved_family');need(isinstance(spec,dict) and spec.get('schema')==1,'land a saved_family selector frame; legacy fixed capture rectangle is not a station')
    need(isinstance(entry.get('bars'),list) and entry['bars'] and all(isinstance(b,str) and b for b in entry['bars']),'published locked bar scope absent')
    checks=spec.get('checks');scene=spec.get('range_scene')
    need(isinstance(checks,list) and checks and len(set(checks))==len(checks) and all(isinstance(c,str) and c for c in checks) and isinstance(scene,str) and scene,'published actual test IDs/range_scene absent')
    definitions=spec.get('stations');states=spec.get('states')
    need(isinstance(definitions,dict) and definitions and isinstance(states,dict) and states,'published original stations/temporal states absent')
    stations={}
    for name,row in definitions.items():
        need(re.fullmatch(r'[A-Za-z0-9_-]+',name) and isinstance(row,dict),'bad station name/frame')
        m=at(staged,row.get('map_path'));r=at(staged,row.get('rect_path'));need(isinstance(m,dict),'native original map record absent')
        need(type(m.get('mapId')) is int and m['mapId']>=0 and type(m.get('tile')) is int and m['tile']>=0 and isinstance(m.get('size'),list) and len(m['size'])==2 and all(type(v) is int and v>0 for v in m['size']) and isinstance(m.get('biome'),str) and m['biome'],'native original map identity incomplete')
        need(isinstance(r,list) and len(r)==4 and all(type(v) is int for v in r) and min(r[:2])>=0 and min(r[2:])>0 and r[0]+r[2]<=m['size'][0] and r[1]+r[3]<=m['size'][1],'actual station rectangle lies outside original map')
        selectors=row.get('subjects');need(isinstance(selectors,dict) and selectors,'original station subject selectors absent')
        subjects={role:at(staged,path) for role,path in selectors.items()}
        need(all(re.fullmatch(r'[A-Za-z0-9_-]+',role) and isinstance(identity,str) and identity for role,identity in subjects.items()) and len(set(subjects.values()))==len(subjects),'original subject identity absent/duplicated')
        stations[name]=dict(map=m,rect=r,subjects=subjects)
    roles={name+':'+role for name,s in stations.items() for role in s['subjects']}
    for name,row in states.items():
        need(re.fullmatch(r'[A-Za-z0-9_-]+',name) and isinstance(row,dict) and isinstance(row.get('stations'),list) and row['stations'] and len(set(row['stations']))==len(row['stations']) and set(row['stations'])==set(stations),'bad published temporal station selection')
        absent=row.get('allow_absent',[]);need(isinstance(absent,list) and len(set(absent))==len(absent) and set(absent)<=roles,'bad original absence declaration')
    types=spec.get('settings_types');need(isinstance(types,list) and types and len(set(types))==len(types) and all(isinstance(t,str) and t for t in types),'bad declared settings types')
    contract=dict(bars=list(entry['bars']),capture_with=entry.get('capture_with','screen'),captures={name:s['rect'] for name,s in stations.items()},state_reads=['map']+list(stations))
    if 'ppc' in entry:
        need(type(entry['ppc']) is int and entry['ppc']>0,'committed measured pixels/cell absent');contract['ppc']=entry['ppc']
    if entry.get('declared'):
        # what the scene itself puts on the site (its own forced weather): the quiet reading excuses only these
        import site_watch as SW
        faults=SW.check_declared(entry['declared']);need(not faults,'bad declared breach: '+'; '.join(faults))
        contract['declared']=copy.deepcopy(entry['declared'])
    need(contract['capture_with']=='screen','saved-family capture uses actual native screen renderer')
    return dict(stations=stations,states=copy.deepcopy(states),contract=contract,settings_types=types,checks=checks,range_scene=scene)


class SessionBridge:
    def __init__(self,session):self.session=session
    def call(self,tool,args):return self.session._look(tool,**args)


class FamilyLive(J.LiveEvidence):
    def __init__(self,*args,binding,**kwargs):
        super().__init__(*args,**kwargs);self.binding=binding;self.states={};self.state_files={};self.state=None;self.observations={};self.commands=[]
        self.census_dir=None;self.census_files={}   # path -> sha256 of each full station census given to the judge as a file
    def call(self,tool,**args):
        answer=super().call(tool,**args)
        record=dict(tool=tool,args=copy.deepcopy(args),success=answer.get('success'))
        if tool=='rimworld/screenshot_cell_rect':record['native_capture']={k:answer[k] for k in ('path','croppedPath','clipRect','requestedRect','paddedRect','appliedRootSize','fullyVisible') if k in answer}
        self.commands.append(record)
        return answer
    @contextlib.contextmanager
    def station(self,name):
        prior=self.call('jawa/map_info').get('mapId');need(type(prior) is int,'current native map unread')
        station=self.binding['stations'][name];m=station['map'];original=None
        try:
            if prior!=m['mapId']:self.call('jawa/set_current_map',mapId=m['mapId'])
            info=self.call('jawa/map_info')
            need((info.get('mapId'),info.get('tile'),[info.get('sizeX'),info.get('sizeZ')],info.get('mapBiome'))==(m['mapId'],m['tile'],m['size'],m['biome']),'original station map/tile/size/biome changed')
            yield station,info
        except BaseException as error:original=error;raise
        finally:
            try:
                if self.call('jawa/map_info').get('mapId')!=prior:self.call('jawa/set_current_map',mapId=prior)
                need(self.call('jawa/map_info').get('mapId')==prior,'original current map did not restore')
            except BaseException as error:
                if original is not None:original.add_note('fresh-look map restoration: '+str(error))
                else:raise
    def census(self,name):
        with self.station(name) as (station,info):
            reply=self.call('jawa/list_things',rect=','.join(map(str,station['rect'])),includePawns=True,limit=J.EVERY_THING)
            rows=reply.get('things');need(reply.get('isCompleteList') is True and isinstance(rows,list),'original station census truncated/unread')
            ids=[r.get('id') for r in rows];need(all(isinstance(i,str) and i for i in ids) and len(set(ids))==len(ids),'native station identities absent/duplicated')
            absent=set(self.binding['states'][self.state].get('allow_absent',[]));missing=[]
            for role,identity in station['subjects'].items():
                if identity not in ids:
                    need(name+':'+role in absent,'original subject absent/outside its actual station: '+identity);missing.append(dict(role=role,id=identity))
            fields=('id','def','x','z','spawned','rot','stackCount','hitPoints','faction','stuff','quality')
            x,z,w,h=station['rect']
            for row in rows:
                need(all(k in row for k in fields if k not in ('faction','stuff','quality')) and isinstance(row['def'],str) and row['def'] and all(type(row[k]) is int for k in ('x','z','rot','stackCount','hitPoints')) and row['stackCount']>0 and row['spawned'] is True and x<=row['x']<x+w and z<=row['z']<z+h,'native station pose/identity fields incomplete or outside exact measured rectangle')
            stable=[{k:row.get(k) for k in fields} for row in rows]   # the companion omits a null faction, stuff or quality
            return dict(map={k:info[k] for k in ('mapId','tile','sizeX','sizeZ','mapBiome')},rect=station['rect'],subjects=station['subjects'],missing=missing,things=sorted(stable,key=lambda r:r['id']))
    def settings(self):
        out={}
        for type_ in self.binding['settings_types']:
            reply=self.call('jawa/mod_settings_field',typeName=type_,action='list');rows=reply.get('fields')
            need(isinstance(rows,list) and rows and all(isinstance(r,dict) and r.get('name') and 'value' in r and r.get('type') for r in rows),'actual complete settings census unread')
            need(len({r['name'] for r in rows})==len(rows),'actual settings identities duplicate')
            out[type_]=sorted((dict(name=r['name'],type=r['type'],value=r['value']) for r in rows),key=lambda r:r['name'])
        return out
    def _read_state(self,name):
        if name=='map':return {n:self.census(n)['map'] for n in self.binding['states'][self.state]['stations']}
        if name=='observations':return copy.deepcopy(self.observations)
        if name=='settings':return self.settings()
        if name in self.binding['stations']:return self.census_summary(name)
        raise LookFault('undeclared native state read: '+str(name))
    def identity_key(self):
        """What identifies the loaded game: its process and the receipt's `loaded` part and running list, WITHOUT `loaded.utc`.
        `loaded.utc` is the moment of the reading, and `ticksGame`, `state` and `operation` are the live clock and the call's own
        timing, so a key that held them differed between two readings of one unchanged game and refused every read (five Leaning
        Scrub reads, 2026-12-14). The key holds only what a reload, another build or another process would change: the
        game, the process and its start, the mod list and each loaded assembly's id and file state."""
        import loaded_build as LB
        reply=self.call('jawa/running_mods',**LB.CALL);loaded=reply.get('loaded');need(isinstance(loaded,dict),'the running-mods receipt has no loaded part')
        return digest(dict(process=self.process(),loaded={k:v for k,v in loaded.items() if k!='utc'},packageIds=reply.get('packageIds')))
    def identity(self):
        """The loaded published identity, read once per game process (pid and start). The full read rebuilds the committed
        carrier and compares it with the deployed folder (about 3 minutes on Steve1), and one capture and seal asked it 11
        times: weather_plain's read took 4,303 s in rehearsal 54 (2026-12-14). What a process loaded cannot change while
        it runs, so a new process, a changed running-mods receipt (a live reload), or a process that changed during the
        read, reads it again."""
        key=self.identity_key;now=key();cached=getattr(self,'_identity_of',None)
        if cached is not None and cached[0]==now:return copy.deepcopy(cached[1])
        # A key that two readings a moment apart do not agree on changes by itself, and the check after the slow read would
        # refuse anyway: refuse now, before the slow read (loaded_colony refused after 1,104 s of clock, 2026-12-14).
        need(key()==now,'the identity key changes by itself between two readings of an idle game, so every read would be refused after its slow identity read: repair identity_key')
        value=super().identity();need(key()==now,'game process or loaded mods changed while its identity was read')
        self._identity_of=(now,copy.deepcopy(value));return value
    def census_summary(self,name):
        """The judge's read of one station: a bounded summary, and the full census as an evidence file named by its sha256.
        A whole-bay station inlined twice (before and now) made a 280,573-character look packet against the 120,000 size
        guard (weather_plain, 780 things; rehearsal 54, Steve1, 2026-12-14); one home_routes read alone was 407,834."""
        full=self.census(name);need(self.census_dir,'station census folder unset')
        data=(json.dumps(full,sort_keys=True,allow_nan=False)+'\n').encode('utf-8');sha=hashlib.sha256(data).hexdigest()
        folder=Path(self.census_dir);folder.mkdir(parents=True,exist_ok=True);path=folder/('census_%s_%s.json'%(re.sub(r'[^A-Za-z0-9_-]','_',name),sha[:16]))
        if not path.exists():path.write_bytes(data)
        need(J.sha256_file(str(path))==sha,'station census file changed: '+str(path));self.census_files[str(path)]=sha
        counts={}
        for row in full['things']:counts[row['def']]=counts.get(row['def'],0)+1
        return dict(map=full['map'],rect=full['rect'],subjects=full['subjects'],missing=full['missing'],thing_count=len(full['things']),def_counts=dict(sorted(counts.items())),things_file='evidence/'+path.name,things_sha256=sha)
    def scene_fingerprint(self):
        parts=dict(tick=self.read_tick(),process=self.process(),build=self.identity(),settings=self.settings(),stations={n:self.census(n) for n in self.binding['states'][self.state]['stations']})
        value=digest(parts);seen=getattr(self,'fingerprint_parts',{});seen[value]=parts
        self.fingerprint_parts=dict(list(seen.items())[-4:])   # the last few, so a moved capture can name the part
        return value
    def look_input_context(self):
        """Validated semantic native inputs, excluding outer worker/transport data."""
        from look_input_identity import pixel_identity
        need(self.states and self.state in self.states,'no captured original native context')
        need(self.scene_fingerprint()==self.states[self.state]['scene_fp'],'original live scene changed before semantic look input')
        semantic={}
        for state in sorted(self.states):
            self.earlier_state(state);record=self.states[state]
            captures=[dict(name=c['name'],pixels=pixel_identity(c['path'])) for c in record['captures']]
            observations={k:v for k,v in record['observations'].items() if k!='commands'}
            semantic[state]=dict(contract=record['contract'],tick=record['tick'],observations=copy.deepcopy(observations),settings=record['settings'],state_reads=[dict(name=r['name'],data=r['data']) for r in record['state_reads']],captures=captures,native_files=sorted([dict(sha256=f['sha256'],bytes=Path(f['path']).stat().st_size) for f in record['files']],key=lambda f:(f['sha256'],f['bytes'])))
        origin=next(iter(self.states.values()))['origin']
        return dict(schema=1,source='saved_family_native',scene=self.scene,origin=dict(path=origin['path'],binding_sha256=digest(self.binding)),checks=self.binding['checks'],range_scene=self.binding['range_scene'],stations=self.binding['stations'],states=semantic)

    def take_capture(self,name):
        with self.station(name):return super().take_capture(name)
    def earlier_state(self,state):
        record=self.states.get(state)
        need(record is not None,'required temporal state was not captured: '+state)
        need(record['process']==self.process() and record['build']==self.identity()[0],'earlier native process/build changed')
        artifact=self.state_files[state];need(Path(artifact['path']).is_file() and J.sha256_file(artifact['path'])==artifact['sha256'],'earlier native state artifact changed/missing')
        need(digest(json.loads(Path(artifact['path']).read_text()))==digest(record),'retained native state changed in memory after capture')
        for file in record['files']:need(Path(file['path']).is_file() and J.sha256_file(file['path'])==file['sha256'],'earlier native trace/audio/raw file changed/missing')
        for file in record.get('census',()):need(Path(file['path']).is_file() and J.sha256_file(file['path'])==file['sha256'],'earlier station census file changed/missing')
        for cap in record['captures']:need(Path(cap['path']).is_file() and J.sha256_file(cap['path'])==cap['sha256'],'earlier native capture changed/missing')
        return copy.deepcopy(record)


class FamilyLook:
    def __init__(self,session,root,mod,commit,game,scene,staged,folder,*,phase_group=None):
        self.root=str(Path(root).resolve());self.mod=mod;self.scene=scene;self.session=session;self.phase_group=phase_group
        # makes_save: a family read is a step of range_live's run, whose door already applied the standing-save reason; a read builds no map
        gate=RC.live_gate(self.root,mod,makes_save=True);need(gate.get('state')==RC.GATE_OPEN,'fresh family look requires OPEN live gate: '+str(gate.get('why')))
        self.commit=J.published_commit(self.root,commit)
        path='design/concepts/'+mod+'/version/judge_look_scenes.json'
        data=J._commit_json(self.root,self.commit,path);entry=(data.get('scenes') or {}).get(scene)
        need(isinstance(entry,dict),'land the named saved-family scene frame')
        self.binding=bind_frame(entry,staged)
        if phase_group is not None:
            groups=entry.get('saved_family',{}).get('phase_groups')
            need(isinstance(groups,dict) and phase_group in groups,'committed phase group absent: '+str(phase_group))
            group=groups[phase_group]
            primary_station=next(iter(self.binding['stations'].values()))
            self.binding['contract']['bars']=list(group['bars'])
            self.binding['contract']['phase_observation']=dict(schema=1,group=phase_group,matrix_sha256=digest(groups),current_state='after',original_map=copy.deepcopy(primary_station['map']))
        table=J._commit_json(self.root,self.commit,'design/concepts/'+mod+'/version/test_table.json');check_rows(self.binding,entry,table,mod)
        self.origin=dict(path=path,commit=self.commit,frame_sha256=digest(entry),staged_sha256=digest(staged))
        self.folder=Path(folder).absolute();need(not self.folder.is_symlink(),'look evidence folder is a symlink')
        need(not self.folder.exists() or not any(self.folder.iterdir()),'new original epoch requires an empty evidence folder')
        self.folder.mkdir(parents=True,exist_ok=True);self.hand=session.hand;self.session_id=session.id
        need(self.hand is not None and getattr(session,'_insession',False) is True,'original native Scene hand is not armed')
        g,_=J._held_game(game)
        self.live=FamilyLive(self.root,mod,g,self.binding['contract'],str(self.folder),SessionBridge(session),self.commit,scene=scene,binding=self.binding)
        self.live.census_dir=str(self.folder/'census')
        self.live.generation=self.live.holder(g);self.process=self.live.process();self.identity=self.live.identity()
        self.current=None;self.sealed=None;self.closed=False
    def epoch(self):
        need(not self.closed and self.session.id==self.session_id and self.session.hand is self.hand and getattr(self.session,'_insession',False) is True,'original hand changed/closed; judge before reload/rearm/restart')
        need(self.live.process()==self.process and self.live.identity()==self.identity,'original process/loaded published identity changed')
        need(self.live.holder(self.live.game)==self.live.generation,'original game lock changed')
    def capture(self,state,observations,files=()):
        self.epoch();need(state in self.binding['states'],'temporal state is not in published frame')
        need(state not in self.live.states,'temporal original state already captured; use an explicit new epoch/frame')
        need(isinstance(observations,dict) and observations and set(observations)<=set(('native','events','traces','settings','commands')),'supply raw native observation channels, never a builder verdict/diagnosis')
        raw_only(observations)
        self.live.state=state;self.live.observations=copy.deepcopy(observations);self.live.pause()
        status=self.live.call('rimbridge/get_bridge_status');need(status.get('state',{}).get('paused') is True,'original game did not pause')
        tick=self.live.read_tick();need(type(tick) is int and tick>=0,'native clock unread')
        observation_clock(observations,tick)
        if isinstance(observations.get('native'),dict) and 'tick' in observations['native']:need(observations['native']['tick']==tick,'current native snapshot belongs to another tick')
        need(not self.live.states or tick>=max(r['tick'] for r in self.live.states.values()),'native clock rewound inside unchanged hand')
        folder=self.folder/state;folder.mkdir();self.live.folder=str(folder)
        stations=self.binding['states'][state]['stations'];contract=dict(self.binding['contract'],captures={n:self.binding['stations'][n]['rect'] for n in stations},state_reads=['map']+stations)
        old=self.live.contract;self.live.contract=contract
        try:
            evidence=J.gather_live_evidence(contract,self.live,self.identity[0]);end_tick=self.live.read_tick();end=self.live.scene_fingerprint()
            parts=getattr(self.live,'fingerprint_parts',{})
            need(end_tick==tick and end==evidence['scene_fp_start'],'original scene moved during capture: tick %s->%s; moved: %s'%(tick,end_tick,moved_parts(parts.get(evidence['scene_fp_start']),parts.get(end))))
            caps=[dict(c,sha256=J.sha256_file(c['path'])) for c in evidence['captures']]
            census=[dict(path=p,sha256=h) for p,h in self.live.census_files.items() if any(isinstance(r.get('data'),dict) and r['data'].get('things_sha256')==h for r in evidence['state_reads'])]
            copied=[]
            for index,file in enumerate(files):
                source=Path(file).absolute()
                rel,=J.copy_evidence_no_links([str(source)],[str(source.parent)],str(folder),subdir='native_files/'+str(index))
                made=folder/rel;sha=J.sha256_file(str(made));name=state+'_'+str(index)+'_'+sha+'_'+re.sub(r'[^A-Za-z0-9._-]','_',source.name)
                kept=folder/'native_files'/name;made.rename(kept);copied.append(str(kept.relative_to(folder)))
            record=dict(build=self.identity[0],process=self.process,tick=tick,contract=contract,captures=caps,state_reads=evidence['state_reads'],files=[dict(path=str(folder/p),sha256=J.sha256_file(str(folder/p))) for p in copied],census=census,observations=copy.deepcopy(observations),settings=self.live.settings(),camera=self.live.call('rimworld/get_camera_state'),origin=self.origin,session=self.session_id,scene_fp=evidence['scene_fp_start'],commands=copy.deepcopy(self.live.commands))
            self.epoch();(folder/'state.json').write_text(json.dumps(record,sort_keys=True,allow_nan=False)+'\n')
            self.live.state_files[state]=dict(path=str(folder/'state.json'),sha256=J.sha256_file(str(folder/'state.json')))
            self.live.states[state]=record;self.current=state;self.sealed=None
            return copy.deepcopy(record)
        finally:self.live.contract=old;self.live.folder=str(self.folder)
    def seal(self,model=None,runner=subprocess.run,provider=None):
        # provider None: the judge router chooses (judge_beside.look_route); a fixed non-Claude pin of a closed Codex run let no look run
        self.epoch();need(self.current is not None,'capture the actual current original state before look')
        missing=set(self.binding['states'])-set(self.live.states);need(not missing,'required temporal original states missing: '+','.join(sorted(missing)))
        self.live.state=self.current;current=self.live.states[self.current]
        need(self.live.scene_fingerprint()==current['scene_fp'],'original scene changed since its native capture')
        for state in self.live.states:self.live.earlier_state(state)
        stations=self.binding['states'][self.current]['stations']
        contract=dict(self.binding['contract'],captures={n:self.binding['stations'][n]['rect'] for n in stations},state_reads=['map']+stations,states={s:dict(captures=self.binding['states'][s]['stations'],state_reads=['map']+self.binding['states'][s]['stations']) for s in self.live.states if s!=self.current})
        J.check_scene_contract(contract);self.live.contract=contract
        payload=self.folder/'observations.json';portable=copy.deepcopy(self.live.states)
        for record in portable.values():
            for artifact in record['captures']+record['files']:artifact['path']='evidence/'+Path(artifact['path']).name
        payload.write_text(json.dumps(dict(origin=self.origin,checks=self.binding['checks'],range_scene=self.binding['range_scene'],states=portable),sort_keys=True,allow_nan=False)+'\n')
        bounded=J.card_launch_runner(self.mod,'live_game',model,None,runner,game=self.live.game)
        result=J.look(self.root,self.mod,'live_game',self.commit,model,bounded,game=self.live.game,scene=self.scene,provider=provider,look_options=dict(bridge=self.live,game_lock=self.live,scene_contract=contract,deployed_build=self.identity[0],mod_list_hash=self.identity[1],applicable=self.binding['contract']['bars'],evidence_files=list(dict.fromkeys([str(payload)]+[f['path'] for r in self.live.states.values() for f in r['files']]+list(self.live.census_files))),evidence_roots=[str(self.folder)]))
        self.epoch();need(self.live.scene_fingerprint()==current['scene_fp'],'original scene moved while the fresh judge decided')
        expected_kind='phase_observation' if self.phase_group is not None else 'live_game'
        need(J.valid_seal(result) and result.get('writer')=='JUDGE.'+str(result.get('look_id')) and result.get('kind')==expected_kind and result.get('commit')==self.commit and result.get('game')==self.live.game and result.get('scene')==self.scene and result.get('loaded_build')==self.identity[0] and result.get('mod_list_hash')==self.identity[1] and result.get('tick_start')==current['tick']==result.get('tick_end') and set(result.get('scope',[]))==set(self.binding['contract']['bars']) and not result.get('void'),'fresh original look has no matching official sealed verdict')
        if self.phase_group is not None:
            po_req=self.binding['contract']['phase_observation'];po_got=result.get('phase_observation')
            need(result.get('phase_only') is True and result.get('bar_acceptance') is False and result.get('starts_fix') is False and result.get('holds_card') is False and isinstance(po_got,dict) and po_got.get('group')==self.phase_group and po_got.get('matrix_sha256')==po_req['matrix_sha256'] and po_got.get('original_map')==po_req['original_map'] and set(po_got.get('bars',[]))==set(self.binding['contract']['bars']),'fresh phase look has no matching canonical phase_observation seal')
        official=J.read_sealed_verdicts(self.root,self.mod);need(any(J.valid_seal(r) and r==result for r in official),'sealed verdict is absent from official ledger')
        self.sealed=result
        ledger=Path(self.root)/'design/concepts'/self.mod/'version/judge_looks/verdicts.jsonl'
        return dict(observed=copy.deepcopy(result),verdict_path=str(ledger),evidence_dir=str(self.folder),bar_acceptance=False)
    def before_handoff(self,reason):
        need(isinstance(reason,str) and reason.strip(),'name the actual reload/restart/teardown boundary')
        self.epoch();need(self.sealed is not None and J.valid_seal(self.sealed),'fresh judge must seal before '+reason)
        need(any(J.valid_seal(r) and r==self.sealed for r in J.read_sealed_verdicts(self.root,self.mod)),'official fresh verdict ledger no longer holds this seal')
        for state in self.live.states:self.live.earlier_state(state)
        need(self.live.scene_fingerprint()==self.live.states[self.current]['scene_fp'],'original scene changed after fresh seal; keep it for a new look')
        return dict(reason=reason,look_id=self.sealed['look_id'],seal_sha256=self.sealed['seal_sha256'],bar_acceptance=False)
    def handoff(self,reason,action,*args,**kwargs):
        self.before_handoff(reason);answer=action(*args,**kwargs);self.closed=True;return answer
