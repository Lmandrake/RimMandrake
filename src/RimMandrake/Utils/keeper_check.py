#!/usr/bin/env python3
"""keeper_check.py - does a keeper or standing save hold its scene? One line per save: HOLDS, EMPTY, DIRTY, UNDECLARED
or COULD NOT LOOK.

  keeper_check.py check <Mod> [--save NAME]... [--remote] [--json] [--out FILE]   every keeper of the mod (this
                     machine's games; --remote adds the other machine's, read over ssh, no copy kept)
  keeper_check.py check <Mod> --live --game <Game>|--any [--save NAME]...           load each save on a free game and read
                     it there (game_lock claim; the game must run the mod's small list)
  keeper_check.py file <rws> [--mod <Mod>] [--scene <key>]                         one save file
  keeper_check.py contracts <Mod>                                                  the scenes' keeper contracts

What a save must hold (the scene's keeper contract, design/concepts/<Mod>/version/keeper_contracts.json):
  * the declared cast on the CURRENT map (`cast`: def, faction player|hostile|none|any, count);
  * each thing the scene stages (`stages`), on the current map;
  * the camera cell the save keeps for the current map, on that map and inside the scene's `rect` ([x, z, w, h], or
    "around_cast": the box of the cast and staged things, padded by `pad` cells);
  * no undeclared interferer in the quiet reading (site_watch.judge, the one decider; `declared` excuses one).
The answers:
  HOLDS          the contract is declared and every part reads true.
  EMPTY          something the scene stages is missing, or the camera is off the map or outside the rect (each named).
                 With no contract, a current map with nothing of the player's (no player pawn, no player building) is
                 EMPTY too: no scene places nothing.
  DIRTY          the quiet reading names an undeclared interferer (each named with its map and cell).
  UNDECLARED     the scene declares no contract, or no cast or no rect: a finding against the scene's contract, never
                 a pass. A save that is EMPTY or DIRTY by what can be read without a contract answers that instead.
  COULD NOT LOOK the save could not be read; never zero, never EMPTY.
EMPTY outranks DIRTY in the answer; the line names both.

The offline reading reads the saved bytes, which are what a load gives the game (RimWorld writes the current map's
camera into its rememberedCameraPos every frame: CameraDriver.Update). The live reading loads the save and reads the
same parts through the bridge, adding what only a load shows (a refused load). It never runs the clock.

Exit: 0 every save HOLDS; 1 a save is EMPTY, DIRTY or UNDECLARED; 2 a save could not be looked at; 3 refused.
Page: design/specs/2026-12-14-keeper-check/boundary.md. Tests: selftest_keeper_check.py.
"""
import argparse
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
for _p in (str(HERE), str(HERE.parent / 'rimflow')):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import site_watch  # noqa: E402

SCHEMA = 1
HOLDS, EMPTY, DIRTY, UNDECLARED, COULD_NOT_LOOK = 'HOLDS', 'EMPTY', 'DIRTY', 'UNDECLARED', 'COULD NOT LOOK'
ANSWERS = (HOLDS, EMPTY, DIRTY, UNDECLARED, COULD_NOT_LOOK)
EXIT = {HOLDS: 0, EMPTY: 1, DIRTY: 1, UNDECLARED: 1, COULD_NOT_LOOK: 2}
ROLES = ('player', 'hostile', 'none', 'any')
REFUSED_PREFIX = 'REFUSED_'        # a refused save keeps its bytes under a name no keeper prefix matches
PAD = 6                            # "around_cast": the cells round the cast box a framed camera may stand in


class ContractFault(ValueError):
    pass


class CallError(Exception):
    pass


# ------------------------------------------------------------------------------------------------ the contract
def contracts_path(root, mod):
    return Path(root) / 'design' / 'concepts' / mod / 'version' / 'keeper_contracts.json'


def read_contracts(root, mod):
    """-> the mod's contract document; an empty one when the mod has none. A malformed file raises ContractFault."""
    p = contracts_path(root, mod)
    if not p.is_file():
        return {'schema': SCHEMA, 'mod': mod, 'scenes': {}}
    try:
        doc = json.loads(p.read_text(encoding='utf-8'))
    except ValueError as e:
        raise ContractFault('%s unreadable: %s' % (p, e))
    if not isinstance(doc, dict) or doc.get('schema') != SCHEMA or not isinstance(doc.get('scenes'), dict):
        raise ContractFault('%s is not a schema %d keeper contract file' % (p, SCHEMA))
    for key, c in doc['scenes'].items():
        try:
            check_contract(c)
        except ContractFault as e:
            raise ContractFault('%s scene %s: %s' % (p, key, e))
    return doc


def check_contract(c):
    """Raise ContractFault for a malformed contract. Absent parts (no cast, no rect) are findings, not faults."""
    if not isinstance(c, dict):
        raise ContractFault('a contract is an object')
    for part in ('cast', 'stages'):
        rows = c.get(part)
        if rows is None:
            continue
        if not isinstance(rows, list):
            raise ContractFault('%s is a list' % part)
        for r in rows:
            if not isinstance(r, dict) or not r.get('def'):
                raise ContractFault('each %s row names a def: %r' % (part, r))
            if r.get('faction', 'player' if part == 'cast' else 'any') not in ROLES:
                raise ContractFault('%s faction %r is none of %s' % (part, r.get('faction'), ', '.join(ROLES)))
            if not isinstance(r.get('count', 1), int) or r.get('count', 1) < 1:
                raise ContractFault('%s count is a whole number of 1 or more: %r' % (part, r))
    rect = c.get('rect')
    if rect is not None and rect != 'around_cast' and not (
            isinstance(rect, list) and len(rect) == 4 and all(isinstance(v, int) for v in rect) and rect[2] > 0
            and rect[3] > 0):
        raise ContractFault('rect is [x, z, w, h] (w, h > 0) or "around_cast": %r' % (rect,))
    pad = c.get('pad', PAD)
    if type(pad) is not int or pad < 0:
        raise ContractFault('pad must be a nonnegative whole number of cells: %r' % (pad,))
    bad = site_watch.check_declared(c.get('declared') or [])
    if bad:
        raise ContractFault('; '.join(bad))


def contract_of(doc, save):
    """-> (key, contract) of the longest scene key that the save's name is or ends with ('_' + key), else (None, None)."""
    best = None
    for key in (doc or {}).get('scenes') or {}:
        if save == key or save.endswith('_' + key):
            if best is None or len(key) > len(best):
                best = key
    return (best, doc['scenes'][best]) if best else (None, None)


# ------------------------------------------------------------------------------------------------ the offline reading
def _pos(text):
    nums = re.findall(r'-?\d+(?:\.\d+)?', text or '')
    return (int(float(nums[0])), int(float(nums[2]))) if len(nums) >= 3 else None


def _blind(src, why):
    return {'state': COULD_NOT_LOOK, 'why': why, 'file': str(src)}


# The factions whose buildings act with no humanlike hand (FactionDef.humanlikeFaction false in 1.7's Core, Biotech and
# Anomaly defs): any building of theirs is a threat, as the live census reads it.
NON_HUMANLIKE = ('Mechanoid', 'Insect', 'Entities')


def threat_flags(th, faction_def):
    """-> the threat flags of a hostile building as the live census's JawaBenchVitals.IsThreatStructure reads them (a
    turret, a pawn spawner, a dormancy comp, a condition causer, or a building of a non-humanlike faction), read from
    the saved fields of those comps (CompSpawnerPawn nextPawnSpawnTick, CompCanBeDormant wakeUpOnTick,
    CompCauseGameCondition causedConditions); None when it is none of them (a hostile tribe's battery cannot act)."""
    flags = {'turret': 'Turret' in (th.get('Class') or ''), 'spawner': th.find('nextPawnSpawnTick') is not None,
             'dormant': th.find('wakeUpOnTick') is not None, 'causer': th.find('causedConditions') is not None}
    return flags if any(flags.values()) or faction_def in NON_HUMANLIKE else None


def read_save(src):
    """-> the reading of a save: its path, or its bytes. Never raises: what cannot be read is COULD NOT LOOK."""
    name = src if isinstance(src, (str, Path)) else '<bytes>'
    try:
        data = Path(src).read_bytes() if isinstance(src, (str, Path)) else bytes(src)
        game = ET.fromstring(data).find('game')
        if game is None:
            raise ValueError('no <game> element')
    except (OSError, ET.ParseError, ValueError) as e:
        return _blind(name, '%s: %s' % (type(e).__name__, e))
    maps = game.findall('maps/li')
    try:
        cur_i = int(game.findtext('currentMapIndex') or 0)
    except ValueError:
        cur_i = -1
    if not 0 <= cur_i < len(maps):
        return _blind(name, 'the current map index %s is not one of the %d saved maps'
                      % (game.findtext('currentMapIndex'), len(maps)))
    factions = {}
    for fac in game.findall('world/factionManager/allFactions/li'):
        fid = 'Faction_' + (fac.findtext('loadID') or '0')
        factions[fid] = (fac.findtext('def') or '', {r.findtext('other'): r.findtext('kind') or 'Neutral'
                                                       for r in fac.findall('relations/li')})
    player = next((f for f, (d, _r) in factions.items() if d.startswith(('PlayerColony', 'PlayerTribe'))), None)
    hostile = {f for f, (_d, rel) in factions.items() if player and rel.get(player) == 'Hostile'}

    def role(fac):
        fac = None if fac in (None, '', 'null') else fac
        return 'none' if fac is None else 'player' if fac == player else 'hostile' if fac in hostile else 'other'

    st = game.find('storyteller')
    queued = len(st.findall('incidentQueue/queuedIncidents/li')) if st is not None else None
    world_conds = [c.findtext('def') or c.get('Class')     # RimWorld 1.7 writes activeConditions
                   for c in game.findall('world/gameConditionManager/activeConditions/li')]
    quiet = {'at': None, 'trigger': 'saved bytes', 'tick': None, 'maps': [], 'unread': [], 'queued': queued,
             # DebugSettings (the storyteller switch) is not saved: the quiet profile holds it at each load
             'storyteller': False, 'held_not_saved': ['the storyteller switch']}
    out = {'state': 'READ', 'source': 'save', 'file': str(name), 'sha256': hashlib.sha256(data).hexdigest(),
           'maps': len(maps)}
    for i, m in enumerate(maps):
        uid = m.findtext('uniqueID') or str(i)
        size = _pos(m.findtext('mapInfo/size'))
        row = {'id': uid, 'index': i, 'hostiles': [], 'lords': [], 'threats': [], 'fires': 0, 'fireCells': [],
               'colonists': [], 'conditions': [{'def': d} for d in world_conds] if i == cur_i else []}
        row['conditions'] += [{'def': c.findtext('def') or c.get('Class')}
                              for c in m.findall('gameConditionManager/activeConditions/li')]
        for lord in m.findall('lordManager/lords/li'):
            if lord.findtext('faction') in hostile:
                job = lord.find('lordJob')
                row['lords'].append({'faction': factions[lord.findtext('faction')][0],
                                     'job': job.get('Class') if job is not None else None, 'pawns': None})
        pawns, things = [], []
        for th in m.findall('things/thing'):
            d, pos = th.findtext('def'), _pos(th.findtext('pos'))
            x, z = pos if pos else (None, None)
            if d == 'Fire':
                row['fires'] += 1
                if pos:
                    row['fireCells'].append('%d,%d' % pos)
                continue
            fac = th.findtext('faction')
            r = role(fac)
            is_pawn = th.get('Class') == 'Pawn' or th.find('healthTracker') is not None
            if not is_pawn:
                things.append({'def': d, 'role': r, 'x': x, 'z': z})
                flags = threat_flags(th, factions[fac][0]) if r == 'hostile' else None
                if flags:
                    row['threats'].append(dict({'id': th.findtext('id'), 'def': d, 'faction': factions[fac][0], 'x': x,
                                                'z': z}, **flags))
                continue
            state = th.find('mindState/mentalStateHandler/curState')
            mental = state.get('Class') if state is not None else None
            downed = th.findtext('healthTracker/healthState') == 'Down'
            prisoner = th.findtext('guest/guestStatus') == 'Prisoner'
            p = {'id': th.findtext('id'), 'def': d, 'role': r, 'x': x, 'z': z, 'downed': downed, 'mental': mental}
            pawns.append(p)
            if (r == 'hostile' and not prisoner) or (mental and 'Manhunter' in mental):
                row['hostiles'].append({'id': p['id'], 'def': d, 'faction': factions[fac][0] if r == 'hostile' else None,
                                        'x': x, 'z': z, 'downed': downed,
                                        'mental': 'Manhunter' if mental and 'Manhunter' in mental else mental})
            elif r == 'player' and (downed or mental):
                row['colonists'].append({'id': p['id'], 'x': x, 'z': z, 'downed': downed, 'mental': mental})
        quiet['maps'].append(row)
        if i == cur_i:
            cam = m.find('rememberedCameraPos')
            cpos = _pos(cam.findtext('rootPos')) if cam is not None else None
            try:
                csize = float(cam.findtext('rootSize')) if cam is not None else None
            except (TypeError, ValueError):
                csize = None
            out.update(current={'index': i, 'id': uid, 'size': list(size) if size else None},
                       camera=[cpos[0], cpos[1], csize] if cpos else None, pawns=pawns, things=things)
    out['quiet'] = quiet
    return out


def save_camera(src):
    """-> (x, z, rootSize) of the camera that the save keeps for its CURRENT map, or None. The first map's camera is
    another map's (the green room's (120, 139) stood for a 120-cell scene map: DirectSun keepers, 2026-12-14)."""
    r = read_save(src)
    cam = r.get('camera') if r['state'] == 'READ' else None
    return (cam[0], cam[1], cam[2]) if cam else None


# ------------------------------------------------------------------------------------------------ the live reading
def _num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _live_camera(cs):
    """-> (x, z, rootSize) from rimworld/get_camera_state, or None when it names no position."""
    for key in ('rootPos', 'position', 'rootPosition', 'center'):
        v = cs.get(key)
        if isinstance(v, dict) and _num(v.get('x')) is not None and _num(v.get('z')) is not None:
            return [int(_num(v['x'])), int(_num(v['z'])), _num(cs.get('rootSize'))]
        if isinstance(v, str) and _pos(v):
            return list(_pos(v)) + [_num(cs.get('rootSize'))]
    vr = cs.get('viewRect') or {}
    lo = [_num(vr.get(k)) for k in ('minX', 'minZ', 'maxX', 'maxZ')]
    if all(v is not None for v in lo):
        return [int((lo[0] + lo[2]) / 2), int((lo[1] + lo[3]) / 2), _num(cs.get('rootSize'))]
    return None


def read_live(drv, save, contract=None):
    """Load `save` on the game behind drv (call(tool, **kw) -> reply) and read the same parts as read_save. Never runs
    the clock. -> the reading; COULD NOT LOOK when the load or a read could not be done."""
    def call(tool, **kw):
        r = drv.call(tool, **kw)
        return r if isinstance(r, dict) else {}
    try:
        r = call('rimworld/load_game_ready', saveName=save)
        if r.get('success') is False:
            return _blind(save, 'load_game_ready refused: %s' % (r.get('message') or r.get('error')))
        try:
            call('rimworld/pause_game', pause=True)
        except CallError:
            pass
        mi = call('jawa/map_info')
        size = [mi.get('sizeX'), mi.get('sizeZ')]
        if mi.get('mapId') is None or None in size:
            return _blind(save, 'jawa/map_info named no current map: %s' % json.dumps(mi)[:200])  # cut-ok: a line that a person reads; the reply is not stored
        ps = call('jawa/list_pawns', limit=5000).get('pawns')
        if not isinstance(ps, list):
            return _blind(save, 'jawa/list_pawns gave no pawn list')
        defs = sorted({s['def'] for s in (contract or {}).get('stages') or []})
        things = []
        for kw in ([dict(defName=','.join(defs))] if defs else []) + [dict(group='BuildingArtificial')]:
            t = call('jawa/list_things', limit=5000, **kw)
            if not isinstance(t.get('things'), list) or t.get('isCompleteList') is False:
                return _blind(save, 'jawa/list_things %s gave no complete list' % kw)
            things += t['things']
        cam = _live_camera(call('rimworld/get_camera_state'))
    except CallError as e:
        return _blind(save, str(e))
    quiet = site_watch.census(lambda tool, params: drv.call(tool, **params), trigger='keeper_check')

    def role(row):
        if row.get('isPlayer') or row.get('faction') in ('PlayerColony', 'PlayerTribe'):
            return 'player'
        if row.get('factionHostile') or row.get('hostile'):
            return 'hostile'
        return 'none' if not row.get('faction') else 'other'
    seen, rows = set(), []
    for t in things:
        if t.get('id') not in seen or t.get('id') is None:
            seen.add(t.get('id'))
            rows.append({'def': t.get('def'), 'role': role(t), 'x': t.get('x'), 'z': t.get('z')})
    return {'state': 'READ', 'source': 'live', 'file': save, 'current': {'index': None, 'id': str(mi['mapId']),
                                                                         'size': size},
            'camera': cam, 'quiet': quiet,
            'pawns': [{'id': p.get('id'), 'def': p.get('def'), 'role': role(p), 'x': p.get('x'), 'z': p.get('z'),
                       'downed': p.get('downed'), 'mental': p.get('mentalState')}
                      for p in ps if not p.get('dead') and p.get('spawned', True)],
            'things': rows}


# ------------------------------------------------------------------------------------------------ the decider
def _count(rows, want):
    role = want.get('faction', 'player')
    return sum(1 for r in rows if r.get('def') == want['def'] and (role == 'any' or r.get('role') == role))


def _cast_box(reading, contract):
    cells = []
    for part, rows in (('cast', reading.get('pawns') or []), ('stages', reading.get('things') or [])):
        for want in contract.get(part) or []:
            role = want.get('faction', 'player' if part == 'cast' else 'any')
            cells += [(r['x'], r['z']) for r in rows if r.get('def') == want['def'] and r.get('x') is not None
                      and (role == 'any' or r.get('role') == role)]
    if not cells:
        return None
    pad = int(contract.get('pad', PAD))
    xs, zs = [c[0] for c in cells], [c[1] for c in cells]
    return [min(xs) - pad, min(zs) - pad, max(xs) - min(xs) + 1 + 2 * pad, max(zs) - min(zs) + 1 + 2 * pad]


def decide(reading, contract, scene=None):
    """The one decider of a keeper save. -> {answer, missing, interferers, contract, camera, quiet, file, source}."""
    v = {'file': reading.get('file'), 'source': reading.get('source'), 'scene': scene, 'missing': [], 'notes': [],
         'interferers': [], 'contract': [], 'camera': reading.get('camera'), 'why': reading.get('why')}
    if reading.get('state') != 'READ':
        v['answer'] = COULD_NOT_LOOK
        return v
    declared = (contract or {}).get('declared') or []
    quiet = site_watch.judge([reading['quiet']], declared)
    # The storyteller switch is the running game's (DebugSettings, never saved): a plain load runs it, and the quiet
    # profile holds it at each range load. It is a note on the session, never a fault of the save.
    session = [b for b in quiet['breaches'] if b['kind'] == 'storyteller']
    quiet['breaches'] = [b for b in quiet['breaches'] if b['kind'] != 'storyteller']
    if session and not quiet['breaches'] and quiet['state'] == site_watch.BREACH:
        quiet['state'] = site_watch.UNREAD if quiet['unread'] else site_watch.QUIET
    v['notes'] = ['the storyteller was on in the loaded game: the session\'s switch, held by the quiet profile at a '
                  'range load'] if session else []
    v['quiet'] = {'state': quiet['state'], 'breaches': quiet['breaches'], 'excused': quiet['excused'],
                  'unread': quiet['unread']}
    v['interferers'] = ['%s (map %s, cell %s,%s)' % (b['what'], b.get('map'), b.get('x'), b.get('z'))
                        for b in quiet['breaches']]
    cur = reading.get('current') or {}
    size = cur.get('size')
    if contract is None:
        v['contract'].append('scene %s declares no keeper contract (cast, stages, rect)' % scene)
    else:
        if not contract.get('cast'):
            v['contract'].append('scene %s declares no cast' % scene)
        if not contract.get('rect'):
            v['contract'].append('scene %s declares no rect' % scene)
    for part, rows in (('cast', reading.get('pawns') or []), ('stages', reading.get('things') or [])):
        for want in (contract or {}).get(part) or []:
            want = dict(want, faction=want.get('faction', 'player' if part == 'cast' else 'any'))
            got = _count(rows, want)
            if got < want.get('count', 1):
                v['missing'].append('%s %s x%d (%s): %d on the current map' % (
                    part, want['def'], want.get('count', 1), want['faction'], got))
    if not (contract or {}).get('cast'):
        mine = [r for r in (reading.get('pawns') or []) + (reading.get('things') or []) if r.get('role') == 'player']
        if not mine:
            v['missing'].append('nothing of the player\'s on the current map (no player pawn, no player building): '
                                'the scene placed nothing there')
    cam = reading.get('camera')
    if cam is None:
        v['missing'].append('the camera cell of the current map (none in the save)')
    elif size and not (0 <= cam[0] < size[0] and 0 <= cam[1] < size[1]):
        v['missing'].append('the camera cell (%d, %d) is off the %dx%d map' % (cam[0], cam[1], size[0], size[1]))
    else:
        rect = (contract or {}).get('rect')
        if rect == 'around_cast':
            rect = _cast_box(reading, contract)
        if isinstance(rect, list) and not (rect[0] <= cam[0] < rect[0] + rect[2] and rect[1] <= cam[1] < rect[1] + rect[3]):
            v['missing'].append('the camera cell (%d, %d) is outside the scene rect %s' % (cam[0], cam[1], rect))
    if quiet['state'] == site_watch.UNREAD and not quiet['breaches']:
        v['answer'] = COULD_NOT_LOOK
        v['why'] = 'the quiet reading is not complete: ' + '; '.join(quiet['unread'][:3])
    elif v['missing']:
        v['answer'] = EMPTY
    elif quiet['breaches']:
        v['answer'] = DIRTY
    elif v['contract']:
        v['answer'] = UNDECLARED
    else:
        v['answer'] = HOLDS
    return v


def line(save, v):
    parts = ['%-14s %s' % (v['answer'], save)]
    if v['answer'] == COULD_NOT_LOOK:
        parts.append('why: %s' % v.get('why'))
    if v['missing']:
        parts.append('missing: ' + '; '.join(v['missing']))
    if v['interferers']:
        more = len(v['interferers']) - 3
        parts.append('interferers: ' + '; '.join(v['interferers'][:3]) + (' and %d more' % more if more > 0 else ''))
    if v['contract']:
        parts.append('CONTRACT: ' + '; '.join(v['contract']))
    return ' | '.join(parts).replace('\n', ' ')


# ------------------------------------------------------------------------------------------------ the staging guard
def cast_missing_live(pawns, contract):
    """Before a keeper is saved: -> what of the declared cast is not yet on the current map ([] when all is), from a
    jawa/list_pawns row list. With no declared cast, a map with no player pawn is not yet placed."""
    rows = [{'def': p.get('def'), 'role': 'player' if p.get('isPlayer') else
             'hostile' if p.get('factionHostile') or p.get('hostile') else 'none' if not p.get('faction') else 'other'}
            for p in pawns or [] if not p.get('dead')]
    if not (contract or {}).get('cast'):
        return [] if any(r['role'] == 'player' for r in rows) else ['no player pawn on the current map']
    out = []
    for want in contract['cast']:
        want = dict(want, faction=want.get('faction', 'player'))
        if _count(rows, want) < want.get('count', 1):
            out.append('%s x%d (%s)' % (want['def'], want.get('count', 1), want['faction']))
    return out


def name_or_refuse(path, contract, scene):
    """A keeper just written at `path`: check it. EMPTY or DIRTY -> the file is renamed REFUSED_<ANSWER>_<name>.rws (no
    keeper prefix matches it, so no tool loads it as the scene); any other answer keeps the name.
    -> the verdict, with `path` the file's path now."""
    v = decide(read_save(path), contract, scene)
    v['path'] = str(path)
    if v['answer'] in (EMPTY, DIRTY):
        p = Path(path)
        dst = p.with_name('%s%s_%s' % (REFUSED_PREFIX, v['answer'], p.name))
        os.replace(p, dst)
        v['path'] = str(dst)
    return v


def mod_of(save):
    """-> the mod of a keeper save name (SITTING_<Mod>_..., GSS_SITTING_... for GimmeSomeSlack), or None."""
    if save.startswith('GSS_SITTING_'):
        return 'GimmeSomeSlack'
    m = re.match(r'SITTING_([A-Za-z0-9]+)_\d', save)
    return m.group(1) if m else None


def contract_for(save, root=ROOT):
    """-> (scene key, contract or None) of a keeper save, from its mod's contract file."""
    mod = mod_of(save)
    key, c = contract_of(read_contracts(root, mod), save) if mod else (None, None)
    return key or save, c


def not_placed(call, contract):
    """Before a keeper save: one read of the current map's pawns (jawa/list_pawns). -> [what of the scene is not on
    the current map yet]; [] when it is there. call(tool, **kw) -> reply."""
    try:
        ps = (call('jawa/list_pawns', limit=5000) or {}).get('pawns')
    except Exception as e:  # noqa: BLE001 - an unread map is never a placed scene
        return ['the current map\'s pawns could not be read: %s' % e]
    if not isinstance(ps, list):
        return ['the current map\'s pawns could not be read']
    return cast_missing_live(ps, contract)


def wait_written(path, since, budget_s=60, sleep=None):
    """-> True when the save at path was written at or after `since` (5 s of clock slack) and its size held across two
    reads 1 s apart. Danger guarded by the budget: a save the game never writes holds the staging run; 60 s is
    validation_core._wait_saved's, and a 7 MB keeper was written in under 5 s (2026-12-14)."""
    import time
    sleep = sleep or time.sleep
    t0, last = time.time(), -1
    while time.time() - t0 < budget_s:
        sleep(1.0)
        size = os.path.getsize(path) if os.path.exists(path) else -1
        if size > 0 and os.path.getmtime(path) >= since - 5 and size == last:
            return True
        last = size
    return False


def guard(path, save, since, root=ROOT, sleep=None, budget_s=60):
    """A keeper `save` that the game was asked to write at `path` at time `since`: wait for it, then name or refuse it.
    -> the verdict (answer, path, line)."""
    scene, contract = contract_for(save, root)
    if not wait_written(path, since, budget_s=budget_s, sleep=sleep):
        v = decide(_blind(path, 'the save was not written within %s s' % budget_s), contract, scene)
        v['path'] = str(path)
    else:
        v = name_or_refuse(path, contract, scene)
    v['line'] = line(save, v)
    return v


FORCED_WEATHER = 'WeatherController'


def save_keeper(call, save, path, check=True, rearm=None, session=None, root=ROOT, sleep=None, budget_s=60):
    """Save the keeper `save` (the game writes it at `path`) with no forced weather in its bytes, and give the running
    game back as it was. call(tool, **kw) -> reply. Danger guarded: a keeper saved while a forced weather is in force
    keeps a permanent WeatherController that no driver owns after a load, so the keeper reads DIRTY (108 keepers of
    2026-12-14, design/RimMandrake/keeper_check_2026-12-14.md). The route:
      1. the calm profile (jawa/calm_profile) leaves, as the range leaves it before its own save (range_live `save`), when
         the caller can arm it again (`rearm`); a calm that the caller cannot arm again stays armed;
      2. every WeatherController still in force is set aside (jawa/game_condition set_aside): the calm's own when it
         stays armed, and the ones nobody owns, which an earlier save carried in (RM_TestSite_calm_v3 holds one from
         tick 1) or which the calm's re-arm after a load left beside its own (a Direct Sun keeper held 11);
      3. the save, and the wait for the written file: `check` names or refuses it (guard), else wait_written;
      4. always, even when 3 broke: the set-aside conditions are put back and `rearm` arms the calm again.
    session: the range session. Its range_quiet_down mark stands while the calm is down, so the range driver's renewal
    does not read the gap as an expired profile (as scene_modcheck.RangeBridge.reload does).
    -> {'reply', 'verdict' (check) or 'written' (no check), 'calm', 'aside', 'put_back'}: each part says what it did."""
    import time
    out = {'calm': 'not armed', 'aside': None, 'put_back': None, 'reply': None}
    calm, left = {}, False
    try:
        calm = call('jawa/calm_profile', action='read') or {}
    except Exception as e:  # noqa: BLE001 - an unread calm is said; the set-aside still keeps its weather out
        out['calm'] = 'COULD NOT READ the calm profile: %s' % e
    if calm.get('armed') is True:
        if rearm is None:
            out['calm'] = 'armed by %s; this tool cannot arm it again, so it stays armed' % calm.get('driver')
        else:
            if session is not None:
                session.range_quiet_down = save
            try:
                r = call('jawa/calm_profile', action='leave', driver=calm.get('driver')) or {}
                left = r.get('armed') is not True
                out['calm'] = 'left for the save' if left else 'COULD NOT LEAVE: %s' % str(r)[:200]  # cut-ok: a message that a person reads
            except Exception as e:  # noqa: BLE001
                out['calm'] = 'COULD NOT LEAVE: %s' % e
            if not left and session is not None and session.range_quiet_down == save:
                session.range_quiet_down = None
    aside = False
    try:
        r = call('jawa/game_condition', action='set_aside', condition=FORCED_WEATHER) or {}
        aside = r.get('success') is True
        out['aside'] = r.get('setAside') if aside else 'COULD NOT SET ASIDE: %s' % str(r)[:200]  # cut-ok: a message that a person reads
    except Exception as e:  # noqa: BLE001 - a companion without the action: the guard reads the save as it is
        out['aside'] = 'COULD NOT SET ASIDE: %s' % e
    try:
        since = time.time()
        out['reply'] = call('rimworld/save_game', saveName=save)
        if isinstance(out['reply'], dict) and out['reply'].get('success') is True:
            if check:
                out['verdict'] = guard(path, save, since, root=root, sleep=sleep, budget_s=budget_s)
            else:
                out['written'] = wait_written(path, since, budget_s=budget_s, sleep=sleep)
    finally:
        try:
            if aside:
                r = call('jawa/game_condition', action='put_back', condition=FORCED_WEATHER) or {}
                out['put_back'] = r.get('putBack') if r.get('success') is True else 'NOT ALL PUT BACK: %s' % str(r)[:300]  # cut-ok: a message that a person reads
        finally:
            try:
                if left:
                    rearm()
                    out['calm'] = 'left for the save and armed again'
            finally:
                if session is not None and getattr(session, 'range_quiet_down', None) == save:
                    session.range_quiet_down = None
    return out


# ------------------------------------------------------------------------------------------------ finding the saves
def keepers(mod, remote=False):
    """-> ([(save, where, path)], blind lines): the START keepers of the mod on this machine's games (and the other
    machine's, with remote)."""
    import sitting_step
    dirs, blind = sitting_step.local_save_dirs()
    lines = []
    if remote:
        lines, why = sitting_step.remote_listing()
        if why:
            blind.append('the other machine: %s' % why)
    found = sitting_step.find_saves(mod, dirs, lines)
    out = []
    for save in sorted(found):
        if save.endswith('_AFTER'):
            continue
        where, path = found[save][0]
        out.append((save, where, path))
    return out, blind


def fetch_bytes(path):
    """-> the bytes of a save: a local file, or the other machine's over ssh (nothing is written here)."""
    if os.path.exists(path):
        return Path(path).read_bytes()
    import game_names
    import sitting_step
    host = sitting_step.REMOTE.get(game_names.machine())
    # budget: danger=a stalled ssh holds the check; a 7 MB save took under 5 s over Tailscale (2026-12-14)
    r = subprocess.run(['ssh', '-o', 'BatchMode=yes', host, 'cat ' + shlex.quote(path)], capture_output=True,
                       timeout=600)
    if r.returncode != 0:
        raise OSError('ssh cat %s on %s: exit %s: %s' % (path, host, r.returncode,
                                                         r.stderr.decode('utf-8', 'replace').strip()[-300:]))  # cut-ok: ssh's last error lines name the cause
    return r.stdout


def _discover(mod, remote, say, folder_errors):
    """Keep folder failures separate from the per-save rows and counts."""
    found, blind = keepers(mod, remote)
    for b in blind:
        say('COULD NOT LOOK at a folder: %s' % b)
    if folder_errors is not None:
        folder_errors.extend(blind)
    return found


def check_offline(mod, saves, root=ROOT, remote=False, say=print, folder_errors=None):
    doc = read_contracts(root, mod)
    found = _discover(mod, remote, say, folder_errors)
    rows = []
    for save, where, path in found:
        if saves and save not in saves:
            continue
        key, contract = contract_of(doc, save)
        try:
            reading = read_save(fetch_bytes(path))
        except (OSError, subprocess.SubprocessError) as e:
            reading = _blind(path, str(e))
        reading['file'] = path
        v = decide(reading, contract, key or save)
        v.update(save=save, where=where)
        rows.append(v)
        say(line(save, v))
    return rows


def lacking_mods(drv, save_path):
    """-> [the save's mods that the running game lacks]; [] when it runs them all. Raises CallError when either list is
    unread (sitting_step.load's check: a save loaded on another list reads that list's map, not the scene's)."""
    import sitting_step
    want = sitting_step.save_mods(save_path)
    have = (drv.call('jawa/running_mods', details=False) or {}).get('packageIds')
    if want is None or not have:
        raise CallError('the mod list of the save or of the game could not be read')
    have = {sitting_step.norm_pid(m.get('packageId') if isinstance(m, dict) else m) for m in have}
    return [m for m in want if sitting_step.norm_pid(m) not in have]


def check_live(mod, saves, game, root=ROOT, say=print, folder_errors=None):
    """Load each named keeper on `game` (claimed through game_lock; the game must run the mod's small list) and read it."""
    import game_lock
    import sitting_step
    doc = read_contracts(root, mod)
    found = _discover(mod, True, say, folder_errors)
    if game == 'any':
        import game_names
        import game_wait
        r = game_wait.claim_any('keeper_check %s' % mod, machine=game_names.machine())   # a game whose saves are here
        if not r.get('ok'):
            say('REFUSED: no free game on this machine: %s' % r.get('line'))
            return None
        game = r['game']
    drv = sitting_step.RealDriver(game)
    ok, why = drv.claim('keeper_check %s' % mod)
    if not ok:
        say('REFUSED: %s' % why)
        return None
    rows = []

    class D(object):
        def call(self, tool, **kw):
            try:
                return drv.call(tool, **kw)
            except sitting_step.CallError as e:
                raise CallError(str(e))
    try:
        for save, where, path in found:
            if saves and save not in saves:
                continue
            dst = os.path.join(drv.saves_dir(), save + '.rws')
            key, contract = contract_of(doc, save)
            try:
                if not os.path.exists(dst):
                    drv.fetch(where, path, dst)
                missing = lacking_mods(drv, dst)
            except (OSError, CallError, sitting_step.CallError) as e:
                missing = None, str(e)
            if missing:
                reading = _blind(save, 'the game %s cannot load it: %s' % (game, missing[1] if missing[0] is None else
                                                                          'it lacks ' + ', '.join(missing)))
            else:
                reading = read_live(D(), save, contract)
            v = decide(reading, contract, key or save)
            v.update(save=save, where=game)
            rows.append(v)
            say(line(save, v))
    finally:
        drv.close()
        game_lock.release(drv.letter)
    return rows


def table(rows):
    counts = {a: 0 for a in ANSWERS}
    for v in rows:
        counts[v['answer']] += 1
    also = sum(1 for v in rows if v['answer'] == EMPTY and v['interferers'])
    return counts, also


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    sub = ap.add_subparsers(dest='cmd', required=True)
    c = sub.add_parser('check')
    c.add_argument('mod')
    c.add_argument('--save', action='append', default=[])
    c.add_argument('--remote', action='store_true')
    c.add_argument('--live', action='store_true')
    c.add_argument('--game')
    c.add_argument('--any', action='store_true')
    c.add_argument('--json', action='store_true')
    c.add_argument('--out')
    f = sub.add_parser('file')
    f.add_argument('rws')
    f.add_argument('--mod')
    f.add_argument('--scene')
    k = sub.add_parser('contracts')
    k.add_argument('mod')
    a = ap.parse_args(argv)
    try:
        if a.cmd == 'contracts':
            doc = read_contracts(ROOT, a.mod)
            print('%s: %d scene contract(s) in %s' % (a.mod, len(doc['scenes']), contracts_path(ROOT, a.mod)))
            for key, cc in sorted(doc['scenes'].items()):
                print('  %s: cast %s, stages %s, rect %s' % (key, len(cc.get('cast') or []), len(cc.get('stages') or []),
                                                            cc.get('rect')))
            return 0
        if a.cmd == 'file':
            doc = read_contracts(ROOT, a.mod) if a.mod else {'scenes': {}}
            stem = Path(a.rws).stem
            key, contract = (a.scene, doc['scenes'].get(a.scene)) if a.scene else contract_of(doc, stem)
            v = decide(read_save(a.rws), contract, key or stem)
            print(line(stem, v))
            return EXIT[v['answer']]
        folder_errors = []
        if a.live:
            if not (a.game or a.any):
                ap.error('--live names --game <Game> or --any')
            rows = check_live(a.mod, set(a.save), 'any' if a.any else a.game, folder_errors=folder_errors)
            if rows is None:
                return 3
        else:
            rows = check_offline(a.mod, set(a.save), remote=a.remote, folder_errors=folder_errors)
    except ContractFault as e:
        print('REFUSED: %s' % e)
        return 3
    counts, also = table(rows)
    print('%s: %d save(s): %s%s' % (a.mod, len(rows), ', '.join('%s %d' % kv for kv in counts.items()),
                                     '; %d EMPTY save(s) are DIRTY too' % also if also else ''))
    if a.out:
        Path(a.out).write_text(json.dumps(rows, indent=1, default=str) + '\n', encoding='utf-8')
    if a.json:
        print(json.dumps(rows, indent=1, default=str))
    if folder_errors or not rows:
        return 2
    return max(EXIT[v['answer']] for v in rows)


if __name__ == '__main__':
    sys.exit(main())
