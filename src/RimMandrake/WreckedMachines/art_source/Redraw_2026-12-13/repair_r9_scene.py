"""One-off A3: move the obstructed R9 comparison, preserving the old keeper/photos and monolith."""
import copy
import hashlib
import json
import re
import shutil
import sys
from pathlib import Path
from stage_rotations import (REPO, MOD, AuditBridge, capture, capture_plan, keeper,
                             match_cell, place_grid, portable_path, resolved_graphics)
from resume_captures import verify_resume

OLD_SHA = '4f37be6107a0a4bc7788a85a6c7e67015a10dd21c48fef2e7820878569945308'


def relocated_grid(old, rect):
    new = copy.deepcopy(old)
    dx, dz = rect[0] - old['rect'][0], rect[1] - old['rect'][1]
    new['rect'] = rect
    for cell in new['cells']:
        cell['x'] += dx
        cell['z'] += dz
        cell.pop('thingId', None)
    return new


def post_load_record(record):
    # Verse.Game.LoadGame, 1.7.5028 Game.cs:637-644, executes one tick before PauseOnLoad.
    # This is a new explicit post-load scene baseline, never a tolerance on the old held scene.
    post = copy.deepcopy(record)
    tick = post.get('runtime_graphics_all_lines', {}).get('ticksGame')
    if type(tick) is not int:
        raise RuntimeError('saved scene tick is unreadable')
    post['runtime_graphics_all_lines']['ticksGame'] = tick + 1
    return post


def require_clear(things, pawns, categories=None):
    categories = categories or {}
    if (things.get('success') is not True or not isinstance(things.get('things'), list)
            or things.get('truncated') or things.get('countMatched', 0) != things.get('countReturned', 0)
            or any(categories.get(t.get('def')) not in ('Plant', 'Filth') for t in things.get('things', []))
            or pawns.get('success') is not True or not isinstance(pawns.get('pawns'), list) or pawns['pawns']):
        raise RuntimeError('spare site is occupied or its census is unreadable')


def main():
    for p in (MOD, REPO / 'src/RimMandrake/Utils', REPO / 'src/RimMandrake/Utils/modcheck'):
        sys.path.insert(0, str(p))
    import reviewmap
    import game_paths
    import validation as V
    import walk_build as W
    old_out = REPO / 'Transient/wreckedmachines_redraw/20261213_181912_522bc6f3'
    record = json.loads((old_out / 'rotation_walk.json').read_text())
    out = old_out.parent / '20261213_R9_scene_repair'
    out.mkdir(exist_ok=False)
    b = AuditBridge(reviewmap.LiveBridge())
    post = post_load_record(record)
    receipt = {'original_keeper_sha256': OLD_SHA, 'kind': 'static art comparison; scene obstruction repair',
               'load_transition': {'saved_tick': record['runtime_graphics_all_lines']['ticksGame'],
                   'post_load_tick': post['runtime_graphics_all_lines']['ticksGame'],
                   'reason': 'Verse.Game.LoadGame 1.7.5028 Game.cs:637-644: PauseOnLoad executes DoSingleTick then Paused',
                   'original_record_sha256': hashlib.sha256((old_out / 'rotation_walk.json').read_bytes()).hexdigest()},
               'before': verify_resume(b, old_out, post, OLD_SHA, reviewmap.SAVES, game_paths.MODS_CONFIG)}
    old = next(g for g in record['grids'] if g['key'] == 'R9')
    human = next(r for r in record['reads'] if r['line'] == old['line'])['human']['pawns'][0]
    before_signs = b.call('jawa/review_sign', action='list')
    old_signs = [q for q in before_signs['signs'] if q['title'].startswith('SIGN R9 ')]
    if before_signs.get('count') != 27 or len(old_signs) != 1:
        raise RuntimeError('old persisted R9 sign is not unique')
    old_rows = b.call('jawa/list_things', rect=','.join(map(str, old['rect'])), limit=1000)
    owned = {c['thingId'] for c in old['cells']} | {old_signs[0]['id'], human['id'], 'VoidMonolith18489'}
    rows = old_rows.get('things')
    if (old_rows.get('success') is not True or not isinstance(rows, list)
            or old_rows.get('truncated')
            or old_rows.get('countMatched') != len(rows)
            or old_rows.get('countReturned') != len(rows)):
        raise RuntimeError('old R9 census is incomplete or unreadable')
    if any(t['id'] not in owned for t in rows):
        raise RuntimeError('old R9 contains unowned things; no broad item cleanup authorized')
    receipt['old_census'] = old_rows
    monolith = b.call('jawa/list_things', defName='VoidMonolith', limit=100)
    protected = next(r for r in monolith['things'] if r['id'] == 'VoidMonolith18489')
    inspected = []
    new = None
    for xx in (48, 84, 120, 156, 192):
        rect = [xx, 216, 32, 32]
        args = ','.join(map(str, rect))
        things = b.call('jawa/list_things', rect=args, limit=1000)
        pawns = b.call('jawa/list_pawns', rect=args, limit=1000)
        names = sorted({t['def'] for t in things.get('things', [])})
        defs = b.call('jawa/get_defs', defs=';'.join('ThingDef/' + d for d in names), fields='category', limit=len(names)) if names else {'defs': []}
        categories = {d['defName']: d.get('fields', {}).get('category') for d in defs['defs']}
        inspected.append({'rect': rect, 'things': things, 'pawns': pawns, 'categories': defs})
        try:
            require_clear(things, pawns, categories)
        except RuntimeError:
            continue
        new = relocated_grid(old, rect)
        break
    if new is None:
        raise RuntimeError('no inspected empty spare grid; nothing changed')
    # Re-read every original station and rotation-grid machine after the engine load tick.
    all_ids = ','.join(t['id'] for t in record['runtime_graphics_all_lines']['things'])
    baseline_graphics = b.call('jawa/thing_graphic', thing=all_ids, mapId=0, limit=2000)
    got = {t['id']: t for t in resolved_graphics(baseline_graphics, all_ids.split(','))}
    compare = ('defName', 'cell', 'graphicClass', 'graphicPath', 'resolvedPath', 'materialName', 'textureName', 'textureSize', 'shader', 'printOverridden')
    for prior in record['runtime_graphics_all_lines']['things']:
        if any(got[prior['id']].get(k) != prior.get(k) for k in compare):
            raise RuntimeError('post-load machine art/location changed: ' + prior['id'])
    receipt['baseline_graphics'] = baseline_graphics
    receipt['post_load_checkpoint'] = keeper(b, 'WRECKEDMACHINES_REDRAW_20261213_POSTLOAD_14002', out, reviewmap)
    receipt['inspected_sites'] = inspected
    receipt['complete'] = False
    receipt['calls'] = list(b.calls)
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    x, z, w, h = new['rect']
    r = ','.join(map(str, new['rect']))
    b.call('jawa/destroy_batch', rects=r, categories='Plant,Filth')
    require_clear(b.call('jawa/list_things', rect=r, limit=1000), b.call('jawa/list_pawns', rect=r, limit=1000))
    b.call('jawa/set_roof_batch', ops='None:' + r)
    floor_stage = W._Stage(b, (125, 125))
    V._floor(floor_stage, V.FACTORY_FLOOR, x, z, w, h)
    receipt['new_placement'] = place_grid(b, new)
    V._floor(floor_stage, V.FACTORY_FLOOR, x, z, w, h)
    receipt['calls'] = list(b.calls)
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    # Exact owned IDs only. No rectangle Building deletion can touch the protected monolith.
    for cell in old['cells']:
        b.call('jawa/damage', thingId=cell['thingId'], damageDef='Crush', amount=100000, armorPenetration=100)
    left = b.call('jawa/list_things', rect=','.join(map(str, old['rect'])), limit=1000)
    if any(t['id'] in {c['thingId'] for c in old['cells']} for t in left['things']):
        raise RuntimeError('an old owned machine survived; retain partial repair evidence')
    # Explicit old sign prefix: other 26 persisted books remain intact.
    removed = b.call('jawa/review_sign', action='clear', prefix='SIGN R9 ')
    if removed.get('removed') != 1:
        raise RuntimeError('old R9 book was not uniquely removed')
    # Remove only item/filth leavings made by those owned machines, after proving all existing
    # items in the old grid belonged to this comparison (verified before mutation).
    b.call('jawa/destroy_batch', rects=','.join(map(str, old['rect'])), categories='Item,Filth')
    number = re.search(r'(\d+)$', human['id']).group(1)
    moved = b.call('jawa/static_call', type='RimMandrake.FlowWorks.Hose.HoseProbe', method='Now',
                   args='pawn:%s=tp:%d,%d' % (number, x, z + h - 1))
    if json.loads(moved['result']).get('success') is not True:
        raise RuntimeError('owned scale pawn did not relocate')
    new_human = b.call('jawa/list_pawns', rect=r, limit=100)
    if [(p['id'], p['x'], p['z']) for p in new_human['pawns']] != [(human['id'], x, z + h - 1)]:
        raise RuntimeError('scale pawn identity/position differs')
    b.call('jawa/review_sign', action='place', ops=reviewmap.sign_book(x, z, 'R9', old['line'] + ' rotations',
           look='Columns west to east: Wrecked, Kludged, Refurbished, Original. Rows south to north: south, east, north, west.',
           do='Compare each facing and grade; R9 moved to clear ground after an obstructed photograph.',
           decide='Broken wreck; barely working kludge; competent wrong-technology repair; new Original.'))
    signs = b.call('jawa/review_sign', action='list')
    if signs.get('count') != 27:
        raise RuntimeError('review keeper must retain exactly 27 persisted sign books')
    b.call('jawa/map_commit')
    current = b.call('jawa/list_things', defName='VoidMonolith', limit=100)
    if next(t for t in current['things'] if t['id'] == protected['id']) != protected:
        raise RuntimeError('protected monolith changed')
    for grid in record['grids']:
        if grid['key'] == 'R9': continue
        rows = b.call('jawa/list_things', rect=','.join(map(str, grid['rect'])), limit=1000)
        for cell in grid['cells']: match_cell(cell, rows['things'])
    graphics = b.call('jawa/thing_graphic', thing=','.join(c['thingId'] for c in new['cells']), mapId=0)
    resolved_graphics(graphics, [c['thingId'] for c in new['cells']])
    saved = keeper(b, 'WRECKEDMACHINES_REDRAW_20261213_R9_FIXED', out, reviewmap)
    receipt.update(new_grid=new, old_grid=old, old_grid_after_cleanup=b.call('jawa/list_things', rect=','.join(map(str, old['rect'])), limit=1000),
                   monolith_before=protected, monolith_after=current, new_human=new_human, signs=signs,
                   save=saved, graphics=graphics, calls=list(b.calls))
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    b.call('jawa/screenshot_mode', enabled=True)
    try:
        capture(b, out / 'screenshots', capture_plan({}, [new]), map_id=0)
    finally:
        b.call('jawa/screenshot_mode', enabled=False)
    receipt['complete'] = True
    receipt['calls'] = list(b.calls)
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    (out / 'artifact_manifest.json').write_text(json.dumps({p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(out.rglob('*')) if p.is_file()}, indent=2) + '\n')
    bundle = shutil.make_archive(str(out), 'zip', root_dir=out)
    print('ARTIFACT_BUNDLE_WSL', portable_path(bundle), flush=True)
    return 0

if __name__ == '__main__': raise SystemExit(main())
