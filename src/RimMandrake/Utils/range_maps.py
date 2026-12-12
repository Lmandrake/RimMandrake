"""Explicit map slots for a saved range; no generation or game access here."""
import os
import re


def require(ok,why):
    if not ok:raise ValueError(why)


def declarations(spec):
    if 'maps' not in spec:
        require(all('map' not in row for row in spec['scenes']),'scene map assignment needs an explicit maps declaration')
        return []
    maps=spec['maps'];require(isinstance(maps,list) and maps,'maps must be a nonempty explicit list')
    names=set()
    for slot in maps:
        name=slot.get('name');require(isinstance(name,str) and re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*',name) and name not in names,'unique map slot name required')
        names.add(name)
        size=slot.get('size');require(isinstance(size,list) and len(size)==2 and all(type(n) is int and 3<=n<=250 for n in size),'map slot size must stay within declared250-cell maximum')
        require(isinstance(slot.get('biome'),str) and bool(slot['biome']),'map slot needs its explicit biome defName')
        require(isinstance(slot.get('tile_env'),str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',slot['tile_env']),'map slot needs its measured tile environment input')
    require(all(isinstance(row.get('map'),str) and row['map'] in names for row in spec['scenes']),
            'every scene needs an existing explicit map slot')
    return maps


def inputs(spec,environ=None):
    env=os.environ if environ is None else environ;seen=set();out=[]
    for slot in declarations(spec):
        raw=env.get(slot['tile_env'])
        require(isinstance(raw,str) and re.fullmatch(r'[0-9]+',raw.strip()),'set measured tile input '+slot['tile_env'])
        tile=int(raw.strip());require(tile not in seen,'map slots cannot share one measured world tile')
        seen.add(tile);out.append(dict(slot,tile=tile))
    return out


def layout(spec):
    import scene_range as R
    maps=declarations(spec)
    if not maps:return R.layout(spec['scenes'])
    out=[]
    for slot in maps:
        scenes=[s for s in spec['scenes'] if s['map']==slot['name']]
        if not scenes:continue
        bays=R.layout(scenes)
        width,height=slot['size'];isolated=False
        if len(bays)==1:
            bay=bays[0];x,z,w,h=bay['rect'];ring=bay['firebreak']
            if ring==R.FIREBREAK and not (x+w+ring<width and z+h+ring<height):
                # Neighboring hazardous bays need two separating rings. An
                # exclusively owned map has no neighbor: retain one complete
                # existing outer firebreak, without changing the bay/map size.
                bays=[dict(bay,rect=[R.FIREBREAK,R.FIREBREAK,w,h])];isolated=True
        for bay in bays:
            x,z,w,h=bay['rect'];ring=bay['firebreak']
            fits=(x>=ring and z>=ring and x+w+ring<=width and z+h+ring<=height) if isolated else (x+w+ring<width and z+h+ring<height)
            require(fits,
                    'range bays do not fit declared map slot '+slot['name']+'; assign separate slots, do not enlarge the map')
            out.append(dict(bay,map=slot['name']))
    return out


def identity(name,info):
    require(info.get('success') is True and info.get('tileValid') is True,'map slot native map/tile is unreadable')
    require(all(type(info.get(k)) is int and info[k]>=0 for k in ('mapId','tile','sizeX','sizeZ')),'map slot native identity/size missing')
    require(info['sizeX']>0 and info['sizeZ']>0 and isinstance(info.get('mapBiome'),str) and info['mapBiome'],'map slot native size/biome unreadable')
    return dict(name=name,mapId=info['mapId'],tile=info['tile'],size=[info['sizeX'],info['sizeZ']],biome=info['mapBiome'])


def verify(expected,info):
    actual=identity(expected['name'],info)
    require(actual=={k:expected[k] for k in ('name','mapId','tile','size','biome')},
            'original saved map slot identity changed: expected '+str(expected)+'; observed '+str(actual))
    return actual


def records(spec,saved,environ=None):
    configured=inputs(spec,environ)
    primary={s['name'] for s in configured}
    require(isinstance(saved,dict) and primary<=set(saved),'saved range map slots missing or substituted')
    ids=set()
    for slot in configured:
        record=saved[slot['name']]
        require(record.get('name')==slot['name'] and all(record.get(k)==slot[k] for k in ('tile','size','biome')),'saved map slot differs from configured measured input')
        map_id=record.get('mapId');require(type(map_id) is int and map_id>=0 and map_id not in ids,'saved map IDs absent or duplicated')
        ids.add(map_id)
    scenes={row['name'] for row in spec['scenes']}
    for name,record in saved.items():
        if name in primary:continue
        require(record.get('name')==name and record.get('owner_scene') in scenes,'auxiliary map needs its staged owning scene')
        require(type(record.get('mapId')) is int and record['mapId']>=0 and record['mapId'] not in ids,'auxiliary map ID missing or duplicated')
        require(type(record.get('tile')) is int and record['tile']>=0 and isinstance(record.get('biome'),str) and record['biome'],'auxiliary native tile/biome unreadable')
        require(isinstance(record.get('size'),list) and len(record['size'])==2 and all(type(n) is int and 3<=n<=250 for n in record['size']),'auxiliary native map size invalid')
        ids.add(record['mapId'])
    return saved


def configuration(spec,environ=None):
    env=os.environ if environ is None else environ;extra={}
    for name in spec.get('tile_inputs',[]):
        require(isinstance(name,str) and re.fullmatch(r'[A-Za-z_][A-Za-z0-9_]*',name),'invalid declared auxiliary tile input')
        value=env.get(name);require(isinstance(value,str) and bool(value.strip()),'set measured auxiliary tile input '+name)
        extra[name]=value
    return dict(maps=inputs(spec,env),tile_inputs=extra)


def verify_calm(reply,needs,weather):
    require(reply.get('success') is True and reply.get('armed') is True,'calm profile did not arm')
    rows=reply.get('controls')
    require(isinstance(rows,list) and rows and all(isinstance(c,dict) and c.get('name') and c.get('status') for c in rows),
            'actual calm control statuses unreadable')
    controls={c['name']:c['status'] for c in rows}
    require(len(controls)==len(rows),'actual calm control statuses duplicated')
    failed=[c['name']+': '+str(c.get('why',c['status'])) for c in rows if c['status'] in ('COULD NOT ARM','REFUSED')]
    require(not failed,'calm control refused protection: '+'; '.join(failed))
    for name,on in (('needs_hold',needs),('weather',weather)):
        allowed=('HELD','ARMED UNPROVEN') if on else ('OFF','EXCEPTED')
        require(controls.get(name) in allowed,'actual calm '+name+' status does not match declared protection: '+str(controls.get(name)))
    return reply


def claim_aux(scene,rects,maps,bays,claims):
    require(scene.get('allow_map_edge') is True or rects==scene.get('aux_rects'),
            'scene has no declared auxiliary footprint authority')
    require(isinstance(rects,list) and rects,'auxiliary footprints must be a nonempty rectangle list')
    map_name=scene['map'];width,height=maps[map_name]['size']
    def overlaps(a,b):
        x,z,w,h=a;px,pz,pw,ph=b
        return x<px+pw and px<x+w and z<pz+ph and pz<z+h
    others=[bay['rect'] for name,bay in bays.items() if name!=scene['name'] and bay['map']==map_name]
    for owner,owned in claims.items():
        if owner!=scene['name'] and bays[owner]['map']==map_name:others.extend(owned)
    for rect in rects:
        require(isinstance(rect,list) and len(rect)==4 and all(type(n) is int for n in rect),'auxiliary rectangle is unreadable')
        x,z,w,h=rect
        require(x>=0 and z>=0 and w>0 and h>0 and x+w<=width and z+h<=height,'auxiliary footprint outside original native map bounds')
        require(scene.get('allow_map_edge') is True or (x>0 and z>0 and x+w<width and z+h<height),'map-edge footprint needs explicit allow_map_edge authority')
        require(not any(overlaps(rect,other) for other in others),'auxiliary footprint overlaps another owned bay')
    owned=[list(rect) for rect in claims.get(scene['name'],[])]
    for rect in rects:
        if rect not in owned:owned.append(list(rect))
    claims[scene['name']]=owned
    return claims[scene['name']]


def held_needs(populations,scene,bays,claims=None):
    seen=set();held=[]
    for map_name,pawns in populations.items():
        require(isinstance(pawns,list),'map-slot pawn census absent')
        for pawn in pawns:
            id_=pawn.get('id');require(isinstance(id_,str) and id_ and id_ not in seen,'map-slot pawn identity missing or duplicated')
            seen.add(id_)
            release=False
            if scene and scene.get('reads_needs') and scene['map']==map_name:
                x,z,w,h=bays[scene['name']]['rect']
                require(type(pawn.get('x')) is int and type(pawn.get('z')) is int,'active bay native pawn position unread')
                release=x<pawn['x']<x+w-1 and z<pawn['z']<z+h-1
                for ax,az,aw,ah in (claims or {}).get(scene['name'],[]):
                    release=release or ax<=pawn['x']<ax+aw and az<=pawn['z']<az+ah
            if not release:held.append(id_)
    return held
