"""A3: recapture the original R9 after the engine omitted its invalid overlapping monolith on load.

No things are built, removed or moved. Original keeper/photos remain immutable.
"""
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from stage_rotations import (REPO, MOD, AuditBridge, capture, capture_plan, keeper,
                             portable_path, resolved_graphics)
from resume_captures import verify_resume

OLD_SHA = '4f37be6107a0a4bc7788a85a6c7e67015a10dd21c48fef2e7820878569945308'


def post_load_record(record):
    # Verse.Game.LoadGame, 1.7.5028 Game.cs:637-644: DoSingleTick then Paused.
    # A new explicit post-load baseline, never a range tolerated on the old scene.
    post = copy.deepcopy(record)
    tick = post.get('runtime_graphics_all_lines', {}).get('ticksGame')
    if type(tick) is not int:
        raise RuntimeError('saved scene tick is unreadable')
    post['runtime_graphics_all_lines']['ticksGame'] = tick + 1
    return post


def require_owned_r9(reply, wanted):
    rows = reply.get('things')
    if (reply.get('success') is not True or not isinstance(rows, list) or reply.get('truncated')
            or reply.get('countMatched') != len(rows) or reply.get('countReturned') != len(rows)
            or {t.get('id') for t in rows} != wanted or len(rows) != len(wanted)):
        raise RuntimeError('old R9 census is incomplete or contains missing/foreign objects')


def require_same_graphics(saved, actual):
    got = {t['id']: t for t in resolved_graphics(actual, [t['id'] for t in saved])}
    fields = ('defName', 'cell', 'graphicClass', 'graphicPath', 'resolvedPath', 'materialName',
              'textureName', 'textureSize', 'shader', 'printOverridden')
    for prior in saved:
        if any(got[prior['id']].get(k) != prior.get(k) for k in fields):
            raise RuntimeError('post-load machine art/location changed: ' + prior['id'])


def main():
    for p in (MOD, REPO / 'src/RimMandrake/Utils', REPO / 'src/RimMandrake/Utils/modcheck'):
        sys.path.insert(0, str(p))
    import reviewmap
    import game_paths
    old_out = REPO / 'Transient/wreckedmachines_redraw/20261213_181912_522bc6f3'
    record = json.loads((old_out / 'rotation_walk.json').read_text())
    out = old_out.parent / '20261213_R9_scene_repair'
    out.mkdir(exist_ok=False)
    b = AuditBridge(reviewmap.LiveBridge())
    post = post_load_record(record)
    receipt = {'original_keeper_sha256': OLD_SHA, 'kind': 'static art comparison; recapture only',
        'action': 'No building, deletion, relocation, terrain or Anomaly state changes.',
        'load_transition': {'saved_tick': record['runtime_graphics_all_lines']['ticksGame'],
            'post_load_tick': post['runtime_graphics_all_lines']['ticksGame'],
            'reason': 'Verse.Game.LoadGame 1.7.5028 Game.cs:637-644: PauseOnLoad executes DoSingleTick then Paused',
            'original_record_sha256': hashlib.sha256((old_out / 'rotation_walk.json').read_bytes()).hexdigest()},
        'before': verify_resume(b, old_out, post, OLD_SHA, reviewmap.SAVES, game_paths.MODS_CONFIG)}
    grid = next(g for g in record['grids'] if g['key'] == 'R9')
    signs = b.call('jawa/review_sign', action='list')
    r9_sign = [q for q in signs['signs'] if q['title'].startswith('SIGN R9 ')]
    if signs.get('count') != 27 or len(r9_sign) != 1:
        raise RuntimeError('old persisted R9 sign is not unique')
    r9 = b.call('jawa/list_things', rect=','.join(map(str, grid['rect'])), limit=1000)
    require_owned_r9(r9, {c['thingId'] for c in grid['cells']} | {r9_sign[0]['id']})
    all_ids = ','.join(t['id'] for t in record['runtime_graphics_all_lines']['things'])
    graphics = b.call('jawa/thing_graphic', thing=all_ids, mapId=0, limit=2000)
    require_same_graphics(record['runtime_graphics_all_lines']['things'], graphics)
    log = Path(reviewmap.SAVES).parent / 'Logs/Player.log'
    transition = log.read_bytes()
    needle = b'Tried to destroy non-destroyable thing VoidMonolith18489'
    if needle not in transition or b'Verse.GenSpawn.Refund' not in transition:
        raise RuntimeError('actual invalid-overlap load transition is not present in producer log')
    (out / 'original_keeper_load_Player.log').write_bytes(transition)
    saved = keeper(b, 'WRECKEDMACHINES_REDRAW_20261213_R9_FIXED', out, reviewmap)
    receipt.update(complete=False, new_grid=grid, old_grid=grid, new_r9_census=r9,
                   monolith_after_load='absent from complete spawned R9 census; engine Refund during old keeper load',
                   baseline_graphics=graphics, signs=signs, save=saved, calls=list(b.calls))
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    b.call('jawa/screenshot_mode', enabled=True)
    try:
        capture(b, out / 'screenshots', capture_plan({}, [grid]), map_id=0)
    finally:
        b.call('jawa/screenshot_mode', enabled=False)
    # Prove the NEW keeper itself plain-loads cleanly, using the existing supported loader.
    offset = log.stat().st_size
    command = [sys.executable, str(REPO / 'src/RimMandrake/Utils/live_site.py'), '--save', saved['name']]
    with (out / 'plain_load.log').open('wb') as dst:
        loaded = subprocess.run(command, stdout=dst, stderr=subprocess.STDOUT)
    if loaded.returncode:
        raise RuntimeError('new clean keeper did not plain-load: exit %d' % loaded.returncode)
    new_log = log.read_bytes()[offset:]
    (out / 'plain_load_Player.log').write_bytes(new_log)
    if re.search(rb'ERROR|Exception from asynchronous event|Could not resolve cross-reference|relation .* null pawn', new_log):
        raise RuntimeError('new keeper load logged an error or broken cross-reference')
    current = post_load_record(post)
    current['save'] = saved
    current['fresh_dump']['relative'] = os.path.relpath(old_out / record['fresh_dump']['relative'], out)
    saved_path = out / 'keepers' / (saved['name'] + '.rws')
    identity = verify_resume(b, out, current, hashlib.sha256(saved_path.read_bytes()).hexdigest(), reviewmap.SAVES, game_paths.MODS_CONFIG)
    after_graphics = b.call('jawa/thing_graphic', thing=all_ids, mapId=0, limit=2000)
    require_same_graphics(record['runtime_graphics_all_lines']['things'], after_graphics)
    reloaded_signs = b.call('jawa/review_sign', action='list')
    if reloaded_signs.get('count') != 27:
        raise RuntimeError('plain-loaded keeper lost persisted sign books')
    after_r9 = b.call('jawa/list_things', rect=','.join(map(str, grid['rect'])), limit=1000)
    require_owned_r9(after_r9, {c['thingId'] for c in grid['cells']} | {r9_sign[0]['id']})
    receipt.update(complete=True, plain_load={'command':command, 'exit':0, 'identity':identity,
        'expected_tick':current['runtime_graphics_all_lines']['ticksGame'], 'graphics':after_graphics,
        'signs':reloaded_signs, 'r9_census':after_r9, 'new_log_has_errors_or_cross_reference_faults':False}, calls=list(b.calls))
    (out / 'repair_identity.json').write_text(json.dumps(receipt, indent=2) + '\n')
    (out / 'artifact_manifest.json').write_text(json.dumps({p.relative_to(out).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
                        for p in sorted(out.rglob('*')) if p.is_file()}, indent=2) + '\n')
    bundle = shutil.make_archive(str(out), 'zip', root_dir=out)
    print('ARTIFACT_BUNDLE_WSL', portable_path(bundle), flush=True)
    return 0

if __name__ == '__main__': raise SystemExit(main())
