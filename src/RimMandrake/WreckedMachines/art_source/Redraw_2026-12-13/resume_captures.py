"""Photograph the retained WreckedMachines scene after verifying its keeper and runtime identity.

This A2 route never builds, loads or exports a scene. The original stager owns map-ID
canonicalization and screenshot/capture rules; this helper owns same-scene resumption.
"""
import hashlib
import json
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

from stage_rotations import (AuditBridge, MOD, REPO, finish_capture, map_identity,
                             match_cell, require_review_mods)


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


