"""Optional explicit-map behavior for the existing quiet-range live driver.

No method here creates a world. Only build/stage may generate maps; readers use
the saved original identities. The inherited single-map route is unchanged.
"""
import contextlib
import copy
import json

import range_maps as M
import scene_range as R


class MapSlotsMixin:
    def __init__(self,session,spec,*args,**kwargs):
        super().__init__(session,spec,*args,**kwargs)
        self.slot_maps={};self.auxiliary={};self._switching=False;self._staging_maps=False
        self._map_hand=None;self._active_map=None;self._pending_maps=set()
        self._reading_maps=False
        if spec.get('maps'):self.bays={b['name']:b for b in M.layout(spec)}

    def restore_maps(self,saved,staged=None):
        try:M.records(self.spec,saved)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex
        self.slot_maps=copy.deepcopy(saved)
        self.auxiliary={}
        for scene in self.spec['scenes']:
            rects=(staged or {}).get(scene['name'],{}).get('aux_rects',[])
            if rects:self._claim_aux(scene,rects)

    def _owned(self,map_id):
        return next((row for row in self.slot_maps.values() if row['mapId']==map_id),None)

    def _select(self,record):
        old=self._switching;self._switching=True
        try:
            actual=self.call('jawa/map_info');map_id=record['mapId']
            changed=actual.get('mapId')!=map_id or self._map_hand!=map_id
            if changed and self.s._insession:self.s._end_hand('close',self.s.id);self.s._insession=False
            if actual.get('mapId')!=map_id:self.call('jawa/set_current_map',mapId=map_id)
            info=self.call('jawa/map_info')
            try:
                if set(('tile','size','biome'))<=set(record):M.verify(record,info)
                else:M.identity(record.get('name','staging'),info)
            except ValueError as ex:raise R.RangeFault(str(ex)) from ex
            if changed:
                self.s._arm({'did':[]},self.s.contract,self.s._receipt('range.map.rearm'))
                if self._reading_maps and self.s._aliases:
                    import scene_names
                    scene_names._bind(self.s,self.s._receipt('range.map.bind'),list(self.s._aliases))
            self._map_hand=map_id
            return info
        finally:self._switching=old

    def select_scene(self,scene):
        if not self.spec.get('maps'):return
        record=self.slot_maps.get(scene['map'])
        if record is None:raise R.RangeFault('saved scene map slot absent: '+scene['map'])
        self._select(record);self._active_map=record['name']

    def _populations(self):
        active=self._active_map or next(iter(self.slot_maps));out={}
        try:
            for name,record in self.slot_maps.items():
                self._select(record)
                pawns=self.call('jawa/list_pawns',limit=2147483647).get('pawns')
                if not isinstance(pawns,list):raise R.RangeFault('map-slot pawn census unread: '+name)
                out[name]=pawns
        finally:self._select(self.slot_maps[active])
        return out

    def build(self,bays):
        if not self.spec.get('maps'):return super().build(bays)
        try:slots=M.configuration(self.spec)['maps'];all_bays=M.layout(self.spec)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex
        self.slot_maps={};self.auxiliary={};self.expected_pins=None
        for slot in slots:
            result=self.call('jawa/world_tile_map_generate',tile=slot['tile'],biome=slot['biome'],
                             sizeX=slot['size'][0],sizeZ=slot['size'][1],_rimBridgeTimeoutMs=600000)
            if result.get('wasAlreadyGenerated') is not False:
                raise R.RangeFault('range slot requires a fresh map; existing or unread generation refused: '+slot['name'])
            if type(result.get('mapId')) is not int:raise R.RangeFault('generated map identity unread: '+slot['name'])
            record={k:slot[k] for k in ('name','tile','size','biome')};record['mapId']=result['mapId']
            self._select(record);self.slot_maps[slot['name']]=record;self._active_map=slot['name']
            super().build([b for b in all_bays if b['map']==slot['name']])
        self._active_map=slots[0]['name'];self._select(self.slot_maps[self._active_map])
        for scene in self.spec['scenes']:
            if scene.get('aux_rects'):self._claim_aux(scene,scene['aux_rects'])

    def quiet(self,scene=None):
        if not self.spec.get('maps'):return super().quiet(scene)
        if scene:self.select_scene(scene)
        elif self._active_map not in self.slot_maps:self._active_map=next(iter(self.slot_maps))
        self._arm_map_controls(scene)

    def _arm_map_controls(self,scene):
        self.active_scene=scene;disturbances=set((scene or {}).get('disturbs',[]))
        populations=self._populations();map_ids=','.join(str(r['mapId']) for r in self.slot_maps.values())
        release=scene;bays=self.bays;claims=self.auxiliary
        if scene and self._active_map!=scene['map']:
            record=self.slot_maps[self._active_map]
            if record.get('owner_scene')==scene['name']:
                release=dict(scene,map=self._active_map);bays=dict(bays)
                bays[scene['name']]=dict(bays[scene['name']],rect=[0,0,*record['size']])
                claims=None
        try:held=M.held_needs(populations,release,bays,claims)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex
        pins=self.call('jawa/range_environment',action='arm',driver=self.s.id,mapIds=map_ids,
                       time='time' not in disturbances,temperature='temperature' not in disturbances)
        self.expected_pins=('time' not in disturbances,'temperature' not in disturbances)
        self.pinned_maps=sorted(r['mapId'] for r in self.slot_maps.values())  # _pins reads the pin on these, not the current map
        self._pin_renewal_deadline(pins)
        self._verify_pin_scope(pins)
        profile=dict(profile='standard',version=1,clear=False,weather='Clear',holdNeeds=','.join(held))
        calm=self.call('jawa/calm_profile',action='arm',driver=self.s.id,spec=json.dumps(profile),mapIds=map_ids,
                       weatherExceptMapId=self.slot_maps[self._active_map]['mapId'] if 'weather' in disturbances else -1)
        try:M.verify_calm(calm,bool(held),len(self.slot_maps)>1 or 'weather' not in disturbances)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex
        if (set(calm.get('mapIds',[]))!={r['mapId'] for r in self.slot_maps.values()}
                or calm.get('weatherExceptMapId')!=(self.slot_maps[self._active_map]['mapId'] if 'weather' in disturbances else -1)):
            raise R.RangeFault('actual calm map/weather scope differs from original owned maps')

    def _verify_pin_scope(self,pins):
        ids={r['mapId'] for r in self.slot_maps.values()};temperatures=set(ids)
        if self.active_scene and 'temperature' in self.active_scene.get('disturbs',[]):temperatures.remove(self.slot_maps[self._active_map]['mapId'])
        if (set(pins.get('mapIds',[]))!=ids or set(pins.get('temperaturePinnedMapIds',[]))!=temperatures
                or pins.get('timePinned')!=self.expected_pins[0] or pins.get('timeScope')!='global'):
            raise R.RangeFault('SITE: native map pin scope differs from original owned map slots')

    def refresh_environment(self):
        if self._switching:return
        return super().refresh_environment()

    def snapshot(self):
        if not self.spec.get('maps'):return super().snapshot()
        if not self.slot_maps:raise R.RangeFault('range map slots have no saved native identities')
        active=self._active_map;old_expected=self.expected_pins;maps={}
        try:
            if old_expected is not None:self._verify_pin_scope(self.call('jawa/range_environment',action='read'))
            self.expected_pins=None
            for name,record in self.slot_maps.items():
                self._select(record);maps[name]=dict(super().snapshot(),identity=copy.deepcopy(record))
        finally:
            self._select(self.slot_maps[active]);self.expected_pins=old_expected
        out={key:[str(row['identity']['mapId'])+':'+id_ for row in maps.values() for id_ in row[key]]
             for key in ('fires','things','hostiles','downed','errors')}
        # Churn of a group declared for 'auxiliary' maps counts only on the maps a scene generated (owner_scene).
        out['churn_ids']=sorted(str(row['identity']['mapId'])+':'+id_ for row in maps.values() for c in self.spec.get('churn',[])
                                if c['maps']=='all' or row['identity'].get('owner_scene') for id_ in row.get('churn',{}).get(c['group'],[]))
        weather={name:row['weather'] for name,row in maps.items()}
        out['weather']='Clear' if all(w=='Clear' for w in weather.values()) else weather
        out['positions']={str(row['identity']['mapId'])+':'+identity:position for row in maps.values() for identity,position in row.get('positions',{}).items()}
        out['maps']=maps
        out['time_scope']='global'
        return out

    def load(self,save):
        if not self.spec.get('maps'):return super().load(save)
        if not self.slot_maps:raise R.RangeFault('cannot load a multi-map range without original saved map records')
        self.expected_pins=None;super().load(save);self._map_hand=None
        for record in self.slot_maps.values():self._select(record)
        self._active_map=next(iter(self.slot_maps));self._select(self.slot_maps[self._active_map])

    def save(self,save):
        saved=super().save(save)
        if self.spec.get('maps'):
            try:M.records(self.spec,self.slot_maps)
            except ValueError as ex:raise R.RangeFault(str(ex)) from ex
            saved['maps']=copy.deepcopy(self.slot_maps)
            saved['time_scope']='global'
        return saved

    def _claim_aux(self,scene,rects):
        try:return M.claim_aux(scene,rects,self.slot_maps,self.bays,self.auxiliary)
        except ValueError as ex:raise R.RangeFault(str(ex)) from ex

    @contextlib.contextmanager
    def _map_calls(self,staging=False):
        original=getattr(self.s,'_call',None)
        if original is None:yield;return
        old_hand=getattr(self.s,'hand',None)
        def wrapped(tool,**args):
            if self._switching:return original(tool,**args)
            if tool in ('jawa/world_tile_map_generate','jawa/map_drop'):
                if not staging:raise R.RangeFault('saved range read cannot generate or drop maps')
                out=original(tool,**args)
                if out.get('success') is True:
                    if tool=='jawa/world_tile_map_generate':
                        if out.get('wasAlreadyGenerated') is not False:
                            raise R.RangeFault('auxiliary range map must be fresh; existing or unread generation refused')
                        if type(out.get('mapId')) is not int:raise R.RangeFault('staged auxiliary map identity unread')
                        self._pending_maps.add(out['mapId'])
                    else:self._pending_maps.discard((out.get('removedMap') or {}).get('mapId'))
                return out
            if tool=='jawa/set_current_map':
                map_id=args.get('mapId');record=self._owned(map_id)
                if record is None:
                    if not staging or map_id not in self._pending_maps:raise R.RangeFault('scene selected an unowned original map')
                    record=dict(name='staging',mapId=map_id)
                self._select(record)
                if not staging:
                    self._active_map=record['name'];self._arm_map_controls(self.active_scene)
                return dict(success=True,mapId=map_id)
            return original(tool,**args)
        self.s._call=wrapped
        try:yield
        finally:
            self.s._call=original
            hand=getattr(self.s,'hand',None)
            if hand is not None and (hand is not old_hand or getattr(hand,'call',None) is wrapped):
                hand.call=original

    def stage(self,scene,bay):
        if not self.spec.get('maps'):return super().stage(scene,bay)
        self.select_scene(scene);bay=dict(self.bays[scene['name']],allow_map_edge=scene.get('allow_map_edge',False),
                                         aux_rects=copy.deepcopy(self.auxiliary.get(scene['name'],[])))
        previous=getattr(self.s,'range_claim_aux',None);self.s.range_claim_aux=lambda rects:self._claim_aux(scene,rects)
        self._pending_maps=set()
        try:
            with self._map_calls(staging=True):staged=super().stage(scene,bay)
            declared=staged['data'].get('range_maps',[])
            if {r.get('mapId') for r in declared}!=self._pending_maps:raise R.Poisoned('SITE: staged auxiliary maps were not all declared with original identities, so the saved range would hold a map no restore can check')
            for extra in declared:
                record=dict(extra,name=scene['name']+'__'+extra['name'],owner_scene=scene['name'])
                if record['name'] in self.slot_maps or self._owned(record['mapId']):raise R.RangeFault('auxiliary map duplicates another original slot')
                self._select(record);self.slot_maps[record['name']]=record
            if staged['data'].get('aux_rects'):
                self._claim_aux(scene,staged['data']['aux_rects'])
            staged.update(map=copy.deepcopy(self.slot_maps[scene['map']]),aux_rects=copy.deepcopy(self.auxiliary.get(scene['name'],[])))
            return staged
        finally:
            self.s.range_claim_aux=previous;self.select_scene(scene)

    def read(self,scene,staged):
        if not self.spec.get('maps'):return super().read(scene,staged)
        record=self.slot_maps.get(scene['map'])
        if staged.get('map')!=record:raise R.RangeFault('saved scene original map differs from its owned slot')
        self.select_scene(scene)
        if staged.get('aux_rects'):self._claim_aux(scene,staged['aux_rects'])
        old=self._reading_maps;self._reading_maps=True
        previous=getattr(self.s,'range_restore_scene',None)
        def restore_scene():
            # Internal branch reloads can select the game's original current
            # map. Restore the saved scene before rearming or advancing it.
            self._map_hand=None
            self.select_scene(scene)
            self.quiet(scene)
        self.s.range_restore_scene=restore_scene
        try:
            with self._map_calls():return super().read(scene,staged)
        finally:
            self._reading_maps=old
            self.s.range_restore_scene=previous
