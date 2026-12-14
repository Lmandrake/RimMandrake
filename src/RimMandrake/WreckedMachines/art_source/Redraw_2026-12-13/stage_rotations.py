"""Rebuild walk stations 1-8, then add labelled four-grade by four-facing peripheral grids.

Offline: python3 stage_rotations.py --plan rotation_plan.json
Live on an authorized held game with the mod's small list:
  python.exe stage_rotations.py --out <folder> --save WRECKEDMACHINES_REDRAW_20261213
  python.exe stage_rotations.py --capture-auto
--capture-auto chooses unique evidence/save names and writes a portable ZIP containing
actual screenshots, runtime readbacks and a verified review keeper save. Submit
the ticket's A1 proof through testq; this script never acquires a user's held game.
The offline command drives no game. This tool never launches, focuses or fullscreen-switches a game.
"""
import argparse
import json
import hashlib
import re
import shutil
import sys
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1]
REPO = MOD.parents[2]
GRADES = ('wrecked', 'kludged', 'refurbished', 'original')
FACINGS = ('south', 'east', 'north', 'west')
WALK_LAST = ('A repair in the middle', 'A study under way',
             'The last repair needs the Ancient Component', 'Settings and where wrecks are found')


def capture_plan(stations, grids, singles=()):
    """Overview every original station/grid; photograph each grade/facing at 128 px/cell."""
    shots = []
    names = [n for n in stations if n.startswith('Machine levels: ')] + [n for n in WALK_LAST if n in stations]
    names += [n for n in stations if n not in names]
    for i, name in enumerate(names, 1):
        rect = stations[name]
        shots.append(dict(key='W%d' % i, kind='station', name=name, rect=rect, ppc=32))
        x, z, w, h = rect
        for zz in range(z, z + h, 9):
            for xx in range(x, x + w, 12):
                shots.append(dict(key='W%d_x%d_z%d' % (i, xx, zz), kind='station_detail', name=name,
                                  rect=[xx, zz, min(12, x + w - xx), min(9, z + h - zz)], ppc=128))
    for grid in grids:
        shots.append(dict(key=grid['key'], kind='grid', line=grid['line'], rect=grid['rect'], ppc=32))
        for c in grid['cells']:
            shots.append(dict(key='%s_%s_%s' % (grid['key'], c['rotation'], c['grade']), kind='machine',
                              line=grid['line'], grade=c['grade'], rotation=c['rotation'], cell=c,
                              rect=[c['x'] - 3, c['z'] - 3, 7, 7], ppc=128))
    for c in singles:
        shots.append(dict(key='S_%s_%s' % (c['line'], c['grade']), kind='single_machine',
                          line=c['line'], grade=c['grade'], rotation=c['rotation'], cell=c,
                          rect=[c['x'] - 3, c['z'] - 3, 7, 7], ppc=128))
    return shots


def match_cell(cell, rows):
    found = [r for r in rows if r.get('id') == cell['thingId'] and r.get('def') == cell['def']
             and (r.get('x'), r.get('z')) == (cell['x'], cell['z'])]
    if len(found) != 1:
        raise RuntimeError('machine did not stand at its requested cell: ' + str(cell))
    rot = found[0].get('rotation', found[0].get('rot'))
    facing = {0: 'north', 1: 'east', 2: 'south', 3: 'west'}.get(rot, str(rot).lower())
    if facing != cell['rotation']:
        raise RuntimeError('machine facing differs: %s read %s' % (cell, rot))
    return found[0]


def texture_bindings(reply, wanted):
    bindings = {r.get('defName'): (r.get('fields') or {}).get('graphicData') for r in reply.get('defs') or []}
    if reply.get('success') is False or any(not isinstance(bindings.get(d), dict)
            or not bindings[d].get('texPath') for d in wanted):
        raise RuntimeError('runtime graphic binding unreadable: ' + str(reply)[:500])
    return {d: bindings[d] for d in wanted}


def resolved_graphics(reply, wanted):
    rows = reply.get('things') or []
    by_id = {r.get('id'): r for r in rows}
    if reply.get('success') is not True or reply.get('isCompleteList') is not True or any(
            d not in by_id or by_id[d].get('badTex') is not False or by_id[d].get('error')
            or not by_id[d].get('textureName') or not by_id[d].get('textureSize') for d in wanted):
        raise RuntimeError('runtime resolved graphic unreadable/bad: ' + str(reply)[:500])
    return [by_id[d] for d in wanted]


def place_grid(bridge, grid):
    """Explicit dev-scene facings include nonrotatable base defs; never alter their defs."""
    cells = grid['cells']
    built = bridge.call('jawa/build_batch', ops=';'.join('%s:%d,%d,%s' % (
        c['def'], c['x'], c['z'], c['rotation']) for c in cells),
        faction='player', readBack=len(cells), refuseIfDisplaces=True)
    if built.get('success') is not True or built.get('survived') != len(cells):
        raise RuntimeError('rotation batch did not survive: ' + str(built))
    stood = bridge.call('jawa/list_things', rect=','.join(map(str, grid['rect'])), limit=1000)
    for c in cells:
        found = [r for r in stood.get('things') or [] if r.get('def') == c['def']
                 and (r.get('x'), r.get('z')) == (c['x'], c['z'])]
        if len(found) != 1:
            raise RuntimeError('no unique machine at requested cell: ' + str(c))
        c['thingId'] = found[0]['id']
        match_cell(c, found)
    return {'build': built, 'things': stood}


def fresh_dump(bridge, out, captures=None, sleep=time.sleep, now=time.monotonic, reopen=None):
    """Request once; a capability timeout ends the waiter, not the producer's atomic publication."""
    if captures is None:
        import game_paths
        captures = Path(game_paths.DUMP_ROOT) / 'captures'
    before = {p.name for p in captures.iterdir()} if captures.exists() else set()
    recovered = False
    def complete(p):
        return ((p / 'manifest.json').is_file() and (p / 'defs/ThingDef.json').is_file()
                and (p / 'defs/ThingDef.json').stat().st_size > 0)
    try:
        r = bridge.call('jawa/rimdefdump_run', mode='all')
    except RuntimeError as error:
        if 'capability.timed_out' not in str(error):
            raise
        r = {'success': False, 'transport_error': str(error)}
        # A failed producer must not hold the game indefinitely. The observed 8.5 GB full capture
        # completed after its 60 s bridge waiter; allow 900 s for publication without reissuing it.
        end = now() + 900
        while True:
            candidates = [p for p in captures.iterdir() if p.name not in before and not p.name.startswith('.')
                          and complete(p)] if captures.exists() else []
            if len(candidates) > 1:
                raise RuntimeError('ambiguous new full captures: ' + str(candidates))
            if candidates:
                src = candidates[0]
                break
            if now() >= end:
                raise RuntimeError('dump timed out without a new full capture: ' + str(r))
            sleep(1)
        recovered = True
        if reopen:
            reopen()
    else:
        src = Path(r.get('capturePath') or '')
        if not src.exists():
            src = Path(portable_path(src))
        if r.get('success') is not True or not r.get('capture') or r.get('manifestPresent') is not True or not (
                complete(src) and src.name not in before):
            raise RuntimeError('no published full capture: ' + str(r))
    relative = Path('DefDump') / 'captures' / src.name
    shutil.copytree(src, out / relative)
    return {'readback': r, 'relative': relative.as_posix(), 'capturePath': str(src), 'recovered_timeout': recovered}


def static_autofarmer_graphics(bridge):
    reads = {}
    for field in ('AutofarmerBaseGraphic', 'AutofarmerMachineGraphic'):
        r = bridge.call('jawa/mod_settings_field', typeName='VanillaFurnitureExpandedFactory.Building_Autofarmer',
                        action='get', field=field)
        if r.get('success') is not True or not r.get('value'):
            raise RuntimeError('static autofarmer graphic unreadable: ' + str(r))
        reads[field] = r
    return reads


def require_review_mods(reply):
    ids = {p.lower() for p in reply.get('packageIds') or []}
    required = {'ludeon.rimworld.royalty', 'ludeon.rimworld.ideology', 'ludeon.rimworld.biotech',
                'ludeon.rimworld.anomaly', 'ludeon.rimworld.odyssey', 'void.charactereditor',
                'owlchemist.cherrypicker', 'mandrake.rm.wreckedmachines', 'mandrake.rm.rimdefdump'}
    if reply.get('success') is False or required - ids or not ids.intersection(
            {'ray1203.simplecamerasetting', 'brrainz.cameraplus'}):
        raise RuntimeError('review tier lacks mandatory DLC/editor/zoom/mods: ' + str(reply))
    return reply


def portable_path(path):
    path = str(path).replace('\\', '/')
    path = re.sub(r'^//wsl(?:\.localhost|\$)/[^/]+(/.*)$', r'\1', path, flags=re.I)
    return re.sub(r'^([A-Za-z]):', lambda m: '/mnt/' + m[1].lower(), path)


def prepare_view(bridge):
    import stage_review
    import walk_stage
    class Params:
        def call(self, tool, params):
            return bridge.call(tool, **params)
    bridge.call('rimworld/pause_game', pause=True)
    bridge.call('jawa/world_view', show=False)
    bridge.call('jawa/kill_hostiles', destroyCorpses=True)
    pawns = bridge.call('jawa/list_pawns', limit=2000)
    if not isinstance(pawns.get('pawns'), list) or any(p.get('hostile') and not p.get('dead') for p in pawns['pawns']):
        raise RuntimeError('hostile census unreadable or still hostile')
    bridge.call('jawa/weather_set', weather='Clear', lockWeather=True)
    stage_review.daylight(Params())
    light = bridge.call('jawa/glow_at', cells='0,0')
    weather = bridge.call('jawa/weather_get')
    if not light.get('success') or not 10 <= float(light.get('hour', -1)) % 24 <= 14 or (
            weather.get('weather') or {}).get('current') != 'Clear':
        raise RuntimeError('not a clear daylight review: %s %s' % (light, weather))
    answered, left = walk_stage.answer_load_windows(bridge.call)
    if left:
        raise RuntimeError('a modal covers the review: ' + str(left))
    bridge.call('jawa/clear_ui')
    return dict(light=light, weather=weather, load_windows=answered, hostiles=pawns)


class AuditBridge:
    def __init__(self, bridge):
        self.bridge, self.calls = bridge, []

    def call(self, tool, **kw):
        r = self.bridge.call(tool, **kw)
        self.calls.append(dict(tool=tool, params=kw, result=r))
        if isinstance(r, dict) and r.get('success') is False:
            raise RuntimeError('%s refused: %s' % (tool, r))
        return r


def map_identity(value):
    """map_info uses the numeric unique ID; camera_state uses Map.GetUniqueLoadID(), e.g. Map_0."""
    if isinstance(value, bool):
        return None
    m = re.fullmatch(r'(?:Map_)?([0-9]+)', str(value))
    return int(m[1]) if m else None


def copy_raw_images(value, out):
    """Retain actual probe/crop/full-frame bytes as well as the final stitched image."""
    paths = set()
    def visit(v):
        if isinstance(v, dict):
            for item in v.values():
                visit(item)
        elif isinstance(v, list):
            for item in v:
                visit(item)
        elif isinstance(v, str) and v.lower().endswith(('.png', '.bmp')):
            p = Path(v)
            if not p.is_file():
                p = Path(portable_path(v))
            if p.is_file():
                paths.add(p)
    visit(value)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for p in sorted(paths):
        digest = hashlib.sha256(p.read_bytes()).hexdigest()
        name = digest[:16] + '_' + p.name
        dst = out / name
        if not dst.exists():
            shutil.copyfile(p, dst)
        rows.append({'source': str(p), 'file': name, 'sha256': digest})
    return rows


def capture(bridge, out, shots, shoot=None, calibration=None, sleep=time.sleep, map_id=None):
    expected_map = map_identity(map_id)
    if expected_map is None:
        raise RuntimeError('capture expected map identity unreadable')
    if shoot is None:
        import play_zoom
        shoot, calibration = play_zoom.shoot, play_zoom.Calibration()
    out.mkdir(parents=True, exist_ok=True)
    bridge.call('rimworld/pause_game', pause=True)
    tick = bridge.call('rimworld/get_game_info').get('ticksGame')
    sleep(1)
    if tick is None or bridge.call('rimworld/get_game_info').get('ticksGame') != tick:
        raise RuntimeError('capture game is not paused')
    records = []
    for shot in shots:
        b = AuditBridge(bridge)
        before = b.call('rimworld/get_game_info').get('ticksGame')
        x, z, w, h = shot['rect']
        b.call('rimworld/jump_camera_to_cell', x=x + w // 2, z=z + h // 2)
        src = Path(shoot(b, calibration, shot['rect'], 0, shot['ppc'],
                         out.parent.name + '_' + shot['key'], RuntimeError))
        if not src.is_file() or not src.stat().st_size:
            raise RuntimeError('no actual screenshot: ' + str(src))
        from PIL import Image
        with Image.open(src) as im:
            im.verify()
        camera = b.call('rimworld/get_camera_state')
        after = b.call('rimworld/get_game_info').get('ticksGame')
        if before != tick or after != tick:
            raise RuntimeError('capture game did not remain paused')
        if map_identity(camera.get('mapId')) != expected_map:
            raise RuntimeError('capture camera is on another map: ' + str(camera))
        dst = out / (shot['key'] + '.png')
        shutil.copyfile(src, dst)
        records.append(dict(shot, file=str(dst), relative=dst.relative_to(out.parent).as_posix(),
                            source=str(src), sha256=hashlib.sha256(dst.read_bytes()).hexdigest(),
                            tick_before=before, tick_after=after, camera=camera, calls=b.calls,
                            raw_images=copy_raw_images(b.calls, out.parent / 'raw_screenshots')))
        (out.parent / 'captures.json').write_text(json.dumps(records, indent=2) + '\n')
        print('CAPTURED', shot['key'], flush=True)
    return records


def keeper(bridge, save, out, reviewmap):
    r = reviewmap.save_keeper(bridge, save)
    if not r.get('ok'):
        raise RuntimeError('keeper was not verified: ' + str(r))
    folder = out / 'keepers'
    folder.mkdir(exist_ok=True)
    src = Path(reviewmap.SAVES) / (save + '.rws')
    shutil.copyfile(src, folder / src.name)
    sidecar = Path(reviewmap.signs_path(save))
    if sidecar.is_file():
        shutil.copyfile(sidecar, folder / (save + '.signs.txt'))
    return r


def lines():
    rows, graphics = {}, {}
    for path in sorted((MOD / 'Defs').rglob('*.xml')):
        root = ET.parse(path).getroot()
        for d in root.iter('ThingDef'):
            if d.findtext('defName'):
                graphics[d.findtext('defName')] = d.findtext('graphicData/graphicClass')
        for row in root.iter('RimMandrake.WreckedMachines.RM_MachineLineDef'):
            rows[row.findtext('key')] = {g: row.findtext(g) for g in GRADES}
    return {k: v for k, v in rows.items() if graphics.get(v['wrecked']) == 'Graphic_Multi'}


def plan(width, height):
    """Reserve seven-cell art envelopes, eight cells apart, outside the original walk."""
    grids = []
    strips = (12, 48, height - 66, height - 30)
    for i, (key, row) in enumerate(sorted(lines().items())):
        if i // 6 >= len(strips):
            raise ValueError('the perimeter cannot hold every machine grid')
        x, z = 16 + (i % 6) * 36, strips[i // 6]
        rect = [x - 4, z - 4, 32, 32]
        if min(rect[:2]) < 0 or rect[0] + 32 > width or rect[1] + 32 > height:
            raise ValueError('rotation grid outside map: ' + key)
        if not (rect[1] + 32 <= height // 2 - 40 or rect[1] >= height // 2 + 50):
            raise ValueError('rotation grid overlaps original stations: ' + key)
        cells = [{'def': row[g], 'grade': g, 'rotation': f, 'x': x + c * 8, 'z': z + r * 8}
                 for r, f in enumerate(FACINGS) for c, g in enumerate(GRADES)]
        grids.append({'line': key, 'key': 'R%d' % (i + 1), 'rect': rect, 'cells': cells})
    return grids


def stage(out, save):
    for path in (MOD, REPO / 'src/RimMandrake/Utils', REPO / 'src/RimMandrake/Utils/modcheck'):
        sys.path.insert(0, str(path))
    import walk_build as W
    import reviewmap
    import validation as V
    out.mkdir(parents=True, exist_ok=True)
    base = save + '_BASE'
    before_saves = reviewmap.saves_stat()
    if any(n + '.rws' in before_saves for n in (base, save)):
        raise RuntimeError('review save name already exists; choose a new --save prefix')
    bridge = AuditBridge(reviewmap.LiveBridge())
    running = require_review_mods(bridge.call('jawa/running_mods', assembly='RimMandrakeWreckedMachines'))
    rc = W.main([str(out / 'main_walk'), '--save', base, '--record-as', base])
    if rc:
        return rc
    base_saved = reviewmap.judge_save(before_saves, reviewmap.saves_stat(), base)
    if not base_saved['ok']:
        raise RuntimeError('base walk save was not verified: ' + str(base_saved))
    view = prepare_view(bridge)
    info = bridge.call('jawa/map_info')
    width, height = int(info['sizeX']), int(info['sizeZ'])
    grids = plan(width, height)
    t = W._Stage(bridge, (width // 2, height // 2))
    machines = V._machines(t)
    wanted = sorted({m[g] for m in machines.values() for g in GRADES})
    graphic_query = dict(rect='0,0,%d,%d' % (width, height), defs=','.join(wanted),
                         mapId=info['mapId'], limit=2000)
    base_graphics = bridge.call('jawa/thing_graphic', **graphic_query)
    base_rows = resolved_graphics(base_graphics, [r['id'] for r in base_graphics.get('things') or []])
    missing = set(wanted) - {r['defName'] for r in base_rows}
    if missing:
        raise RuntimeError('the original walk lacks a machine grade: ' + str(sorted(missing)))
    signs, reads = [], []
    for grid in grids:
        key = grid['line']
        if key not in machines or any(machines[key].get(g) != grid['cells'][c]['def']
                                      for c, g in enumerate(GRADES)):
            raise RuntimeError('runtime line differs from rotation plan: ' + key)
        x, z, w, h = grid['rect']
        rect = '%d,%d,%d,%d' % (x, z, w, h)
        bridge.call('jawa/destroy_batch', rects=rect, categories='Plant,Item,Filth,Building')
        bridge.call('jawa/set_roof_batch', ops='None:' + rect)
        V._floor(t, V.FACTORY_FLOOR, x, z, w, h)
        placed = place_grid(bridge, grid)
        # BuildBatch clears natural rock and its underlying terrain. Restore the intended review floor.
        V._floor(t, V.FACTORY_FLOOR, x, z, w, h)
        signs.append(reviewmap.sign_book(x, z, grid['key'], key + ' rotations',
                     look='Columns west to east: Wrecked, Kludged, Refurbished, Original. '
                          'Rows south to north: south, east, north, west facing.',
                     do='Compare each facing and grade; original stations remain in the middle.',
                     decide='Broken wreck; barely working kludge; competent wrong-technology repair; new Original.'))
        human = bridge.call('jawa/spawn_pawn', kindDef='Colonist', x=x, z=z + h - 1, count=1,
                            faction='player', xenotype='Baseliner')
        if not human.get('success'):
            raise RuntimeError('no human scale reference at ' + key + ': ' + str(human))
        # read the real spawned ids, positions and rotations; a build success alone proves nothing.
        graphics = bridge.call('jawa/thing_graphic', thing=','.join(c['thingId'] for c in grid['cells']),
                               mapId=info['mapId'])
        resolved_graphics(graphics, [c['thingId'] for c in grid['cells']])
        if len(human.get('pawns') or []) != 1:
            raise RuntimeError('no unique scale human: ' + str(human))
        for pawn in human['pawns']:
            pid = pawn.get('id')
            drafted = bridge.call('jawa/set_draft', pawnId=pid, drafted=True)
            if drafted.get('drafted') is not True:
                raise RuntimeError('scale human could not be drafted: ' + str(drafted))
        reads.append({'line': key, 'placement': placed, 'graphics': graphics, 'human': human})
        print('STAGED', grid['key'], key, flush=True)
    # Add directly: reviewmap.place_signs would erase the original eight station books.
    sign_result = bridge.call('jawa/review_sign', action='place', ops='\n'.join(signs))
    if sign_result.get('refused') or sign_result.get('success') is False:
        raise RuntimeError('rotation labels refused: ' + str(sign_result))
    bridge.call('jawa/set_fog', action='unfog', rect='0,0,%d,%d' % (width, height))
    bridge.call('jawa/map_commit')
    # Include the single-facing psychic emanator and every Original/static-base route too.
    bound = bridge.call('jawa/get_defs', defs=';'.join('ThingDef/' + d for d in wanted),
                        fields='graphicData,rotatable,size', deep=True, limit=len(wanted))
    bindings = texture_bindings(bound, wanted)
    world_graphics = bridge.call('jawa/thing_graphic', **graphic_query)
    resolved_graphics(world_graphics, [r['id'] for r in world_graphics.get('things') or []])
    if {r['defName'] for r in world_graphics['things']} != set(wanted):
        raise RuntimeError('the finished review map lacks a machine grade: ' + str(
            sorted(set(wanted) - {r['defName'] for r in world_graphics['things']})))
    singles = []
    for key in sorted(set(machines) - {g['line'] for g in grids}):
        for grade in GRADES:
            d = machines[key][grade]
            actual = next(r for r in world_graphics['things'] if r['defName'] == d)
            x, z = actual['cell']['x'], actual['cell']['z']
            read = bridge.call('jawa/list_things', defName=d, rect='%d,%d,7,7' % (x - 3, z - 3), limit=100)
            row = next((r for r in read.get('things') or [] if r['id'] == actual['id']), None)
            if row is None or row.get('rot') not in range(4):
                raise RuntimeError('single-facing machine position/rotation unreadable: ' + str(read))
            singles.append(dict(line=key, grade=grade, **{'def': d}, thingId=actual['id'], x=x, z=z,
                                rotation=('north', 'east', 'south', 'west')[row['rot']]))
            match_cell(singles[-1], [row])
    static_graphics = static_autofarmer_graphics(bridge)
    bridge.call('rimworld/pause_game', pause=True)
    saved = keeper(bridge, save, out, reviewmap)
    record = {'save': saved, 'twins_required': False,
              'twins_reason': 'Static comparison grids; no station holds an event aftermath.',
              'base_verified': base_saved, 'map': info, 'grids': grids,
              'reads': reads, 'signs': sign_result, 'view': view, 'running': running,
              'runtime_defs': bound, 'bindings': bindings, 'runtime_graphics_all_lines': world_graphics,
              'static_autofarmer_graphics': static_graphics, 'single_facing_cells': singles,
              'texture_ids_south_only': V._proof(t, 'TextureIds'),
              'calls_before_capture': list(bridge.calls),
              'original_walk': str(out / 'main_walk/walk_build.json')}
    (out / 'rotation_walk.json').write_text(json.dumps(record, indent=2) + '\n')
    # Keep the complete staged scene and its readbacks even if the dump or later capture fails.
    record['fresh_dump'] = fresh_dump(bridge, out, reopen=lambda: setattr(bridge, 'bridge', reviewmap.LiveBridge()))
    record['calls_before_capture'] = list(bridge.calls)
    (out / 'rotation_walk.json').write_text(json.dumps(record, indent=2) + '\n')
    return finish_capture(bridge, out, record)


def finish_capture(bridge, out, record):
    stations = json.loads((out / 'main_walk/walk_build.json').read_text())['stations']
    bridge.call('jawa/screenshot_mode', enabled=True)
    try:
        capture(bridge, out / 'screenshots', capture_plan(stations, record['grids'], record['single_facing_cells']),
                map_id=record['map']['mapId'])
    finally:
        bridge.call('jawa/screenshot_mode', enabled=False)
    manifest = {p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                for p in sorted(out.rglob('*')) if p.is_file()}
    (out / 'artifact_manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
    bundle = shutil.make_archive(str(out), 'zip', root_dir=out)
    print('ARTIFACT_BUNDLE_WINDOWS', bundle, flush=True)
    # Windows drive paths can be copied from the worker's WSL over SSH/SCP.
    print('ARTIFACT_BUNDLE_WSL', portable_path(bundle), flush=True)
    print('BUILT', record['save']['name'], 'with', len(record['grids']), 'rotation grids and original stations 1-8')
    return 0


def verify_resume(bridge, out, record, keeper_sha, saves, config):
    """Only the unchanged, still-paused scene backed by this exact keeper may resume."""
    name = record['save'].get('name')
    paths = [out / 'keepers' / (str(name) + '.rws'), Path(saves) / (str(name) + '.rws')]
    if record['save'].get('ok') is not True or any(not p.is_file() or
            hashlib.sha256(p.read_bytes()).hexdigest() != keeper_sha for p in paths):
        raise RuntimeError('resume keeper identity differs')
    dump = out / record['fresh_dump']['relative']
    if not (dump / 'manifest.json').is_file() or not (dump / 'defs/ThingDef.json').is_file():
        raise RuntimeError('resume completed dump is missing')
    bridge.call('rimworld/pause_game', pause=True)
    info = bridge.call('jawa/map_info')
    wanted = map_identity(record['map'].get('mapId'))
    if wanted is None or map_identity(info.get('mapId')) != wanted:
        raise RuntimeError('resume is on another map')
    tick = bridge.call('rimworld/get_game_info').get('ticksGame')
    if tick is None or tick != record['runtime_graphics_all_lines'].get('ticksGame'):
        raise RuntimeError('resume tick differs from the saved scene')
    running = require_review_mods(bridge.call('jawa/running_mods'))
    ids = [p.lower() for p in running['packageIds']]
    configured = [(p.text or '').strip().lower() for p in ET.parse(config).findall('activeMods/li')]
    if ids != [p.lower() for p in record['running']['packageIds']] or ids != configured:
        raise RuntimeError('resume runtime/config load order differs')
    for grid in record['grids']:
        rows = bridge.call('jawa/list_things', rect=','.join(map(str, grid['rect'])), limit=1000)
        for cell in grid['cells']:
            match_cell(cell, rows.get('things') or [])
    for cell in record['single_facing_cells']:
        rows = bridge.call('jawa/list_things', defName=cell['def'],
                           rect='%d,%d,7,7' % (cell['x'] - 3, cell['z'] - 3), limit=100)
        match_cell(cell, rows.get('things') or [])
    return {'keeper_sha256': keeper_sha, 'tick': tick, 'map': info, 'running': running, 'calls': list(bridge.calls)}


def capture_existing(keeper_sha):
    for path in (MOD, REPO / 'src/RimMandrake/Utils', REPO / 'src/RimMandrake/Utils/modcheck'):
        sys.path.insert(0, str(path))
    import reviewmap
    import game_paths
    candidates = []
    for p in (REPO / 'Transient/wreckedmachines_redraw').glob('*/rotation_walk.json'):
        record = json.loads(p.read_text())
        for saved in (p.parent / 'keepers').glob('*.rws'):
            if hashlib.sha256(saved.read_bytes()).hexdigest() == keeper_sha:
                candidates.append((p.parent, record))
    if len(candidates) != 1:
        raise RuntimeError('resume needs exactly one matching staged keeper, found %d' % len(candidates))
    out, record = candidates[0]
    bridge = AuditBridge(reviewmap.LiveBridge())
    receipt = verify_resume(bridge, out, record, keeper_sha, reviewmap.SAVES, game_paths.MODS_CONFIG)
    (out / 'resume_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    return finish_capture(bridge, out, record)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--plan', type=Path, help='write the offline 250x250 plan; drive no game')
    p.add_argument('--out', type=Path, help='live evidence folder; requires authorized game control')
    p.add_argument('--save', default='WRECKEDMACHINES_REDRAW_20261213')
    p.add_argument('--capture-auto', action='store_true', help='unique keeper/evidence names and portable capture ZIP')
    p.add_argument('--capture-existing', metavar='KEEPER_SHA256',
                   help='capture an unchanged held review scene matching this keeper hash; no staging, load or dump')
    a = p.parse_args()
    if a.capture_existing:
        return capture_existing(a.capture_existing)
    if a.capture_auto:
        stamp = time.strftime('%Y%m%d_%H%M%S') + '_' + uuid.uuid4().hex[:8]
        a.save = 'WRECKEDMACHINES_REDRAW_' + stamp
        a.out = REPO / 'Transient' / 'wreckedmachines_redraw' / stamp
    if a.plan:
        a.plan.parent.mkdir(parents=True, exist_ok=True)
        a.plan.write_text(json.dumps(plan(250, 250), indent=2) + '\n')
        print('PLANNED 19 rotation grids; no game driven')
        return 0
    if not a.out:
        p.error('give --plan or --out')
    return stage(a.out, a.save)


if __name__ == '__main__':
    raise SystemExit(main())
