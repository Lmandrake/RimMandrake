#!/usr/bin/env python3
"""The quiet scan of a saved test map: what in the save can act on a test that loads it.

  save_scan.py <file.rws> [--horizon TICKS] [--json]

It reads the saved bytes, with no game: the classes of the null census (fire, hostile, downed) and what can come after a
load (raids, pending incidents, predators, manhunters, wild animals, decaying needs, weather, game conditions, the
storyteller). Each finding names its place and the mitigation our skills name; nothing is applied to the save
(range_saves.REASONS decides a change). Page: design/specs/2026-12-10-quiet-range/boundary.md, Standing saves.

A class marked `held` is one that the quiet profile the range arms on every load holds off (jawa/calm_profile: the
storyteller switch, the incident queue held aside, a forced Clear weather, the needs hold): it is counted, and it is no
interferer. A permanent map condition of a map that holds no bay (class `offstage_condition`) is counted the same way: a
map condition acts only on its own map. A bay may declare its own cast, a list of {klass, why}
(`range_saves.py cast`): a finding of a declared class inside that bay's rect is the scene's own, counted and held, the
declaration named beside it (a sitting keeper holds the fire its blast lit, the enemy it stages). Every other finding is
an interferer (range_saves reason `interferer`).
"""
import argparse
import glob
import hashlib
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]

# RimWorld 1.7 source (Need_Food.BaseFoodFallPerTick, Need_Rest.BaseRestFallPerTick and ThreshTired,
# JoyTunings.BaseFallPerInterval per 150 ticks); read through rimsage 2026-12-14.
FOOD_FALL, REST_FALL, JOY_FALL = 2.6666667e-05, 1.5833333e-05, 0.0015 / 150
HUNGRY, TIRED = 0.3 * 0.8, 0.28      # FoodLevelPercentageWantEat (0.3 for an omnivore human) * 0.8; Need_Rest.ThreshTired
MOOD_BREAK = 0.35                     # the default minor break threshold
# Danger guarded by the horizon: a need that crosses its line during the test's clock advance sends the cast to eat or
# sleep in the middle of a reading. One game day is the reading window; the caller names a longer one for a longer test.
HORIZON = 60000

MITIGATION = {
    'hostile': 'kill hostiles (skills/rimworld-live-review §1: jawa/damage Bomb on each hostile id, swept to 0)',
    'raid': 'kill hostiles (skills/rimworld-live-review §1); the raid lord leaves with its pawns',
    'manhunter': 'jawa/destroy_bulk filter=nonColonists (skills/live-debugging-proof-harness, sites-and-timing)',
    'predator': 'jawa/destroy_bulk filter=factionlessAnimals (skills/rimworld-live-review traps §1; no death, no fire)',
    'wild_animal': 'jawa/destroy_bulk filter=factionlessAnimals (skills/rimworld-live-review traps §1)',
    'fire': 'jawa/map_fire or the bay clear (stage_map._clear_band) before the save',
    'downed': 'jawa/pawn_health action=healAll (the range heals a new cast)',
    'needs': 'the quiet profile\'s needs hold (jawa/calm_profile holdNeeds), armed on every load',
    'mood': 'the quiet profile\'s random mental state switch and mental gate (jawa/calm_profile)',
    'weather': 'the quiet profile\'s forced Clear weather (jawa/calm_profile weather=Clear)',
    'condition': 'end the condition before the save (a standing lightning storm drops the tile: stage_map)',
    'incident_pending': 'the quiet profile holds the incident queue aside (jawa/calm_profile)',
    'storyteller': 'the quiet profile\'s storyteller switch (jawa/calm_profile)',
    'pinned_cast': 'none: the range\'s pen pin (jawa/pen_pin) holds the staged pawn in a long Wait',
    'offstage_condition': 'none: a permanent condition (its biome re-applies it on load) of a map that holds no bay; a map '
                          'condition acts on its own map only, and the null run ticks every map',
}
HELD = {'needs', 'mood', 'weather', 'incident_pending', 'storyteller', 'pinned_cast'}
# Counted, and no interferer, though no quiet profile holds it: it cannot reach a bay (RM_Range_Ignition, 2026-12-15: TheRot's
# RM_SheenExposureLock on the home map stage_map keeps for the colonists; ended, saved and scanned, it was back).
OFFSTAGE = {'offstage_condition'}
CLASSES = ['hostile', 'raid', 'manhunter', 'predator', 'wild_animal', 'fire', 'downed', 'needs', 'mood', 'weather',
           'condition', 'offstage_condition', 'incident_pending', 'storyteller', 'pinned_cast']
# A staged pawn the range pins waits under a Wait job of 600000 ticks (jawa/pen_pin; RM_Range_LeaningScrub, 2026-12-14);
# a Wait of at least a game day is a pin, never a pawn of the map's own life.
PIN_TICKS = 60000


def _def_roots():
    roots = []
    try:
        sys.path.insert(0, str(HERE))
        import game_instance
        for name in [g[0] for g in reversed(game_instance.game_names.GAMES) if g[3] != 'a']:
            try:
                game = game_instance.game_dir(name)
            except Exception:       # noqa: BLE001  a game of the other machine
                continue
            native = game if os.name == 'nt' or str(game).startswith('/') else __import__('game_paths').win_to_wsl(game)
            if os.path.isdir(os.path.join(native, 'Data')):
                roots += [os.path.join(native, 'Data'), os.path.join(native, 'Mods')]
                break
    except Exception:       # noqa: BLE001
        pass
    return roots + [str(ROOT / 'src')]


def race_index(roots=None):
    """-> {defName: {'predator': bool, 'intelligence': str, 'flesh': str}} for every ThingDef with a race, inheritance
    resolved. Cached under the agent storage root, keyed by the files' names, sizes and times."""
    roots = roots or _def_roots()
    # The key reads no def file: each mod folder's name and time under the game's roots (a deploy or a new mod moves it)
    # and git's blob ids of our own XML (an edit moves it). A full walk of the D: mount took 5 minutes (2026-12-14).
    stamp = []
    for r in roots:
        if Path(r) == ROOT / 'src':
            import subprocess
            stamp.append(subprocess.run(['git', '-C', str(ROOT), 'ls-files', '-s', '--', 'src/*.xml'], capture_output=True,
                                        text=True, timeout=600).stdout)
            stamp.append(subprocess.run(['git', '-C', str(ROOT), 'diff', '--stat', '--', 'src/*.xml'], capture_output=True,
                                        text=True, timeout=600).stdout)
        else:
            stamp += sorted((e.name, int(e.stat().st_mtime)) for e in os.scandir(r) if e.is_dir()) if os.path.isdir(r) else []
    key = hashlib.sha256(json.dumps([roots, stamp]).encode()).hexdigest()
    cache = None
    try:
        import rmpaths
        cache = Path(rmpaths.rm_str('scratch', 'save_scan', 'race_index.json'))
        doc = json.loads(cache.read_text())
        if doc.get('key') == key:
            return doc['races']
    except (OSError, ValueError, ImportError):
        pass        # no cache yet, or none can be read: the index is built below
    files = sorted(p for r in roots for p in glob.glob(os.path.join(r, '**', '*.xml'), recursive=True)
                   if os.sep + 'Defs' + os.sep in p or '/Defs/' in p)
    nodes, named = [], {}
    for f in files:
        try:
            with open(f, 'rb') as fh:
                if b'ThingDef' not in fh.read():
                    continue
            tree = ET.parse(f)
        except (ET.ParseError, OSError):
            continue
        for node in tree.getroot().iter('ThingDef'):
            row = dict(defName=node.findtext('defName'), name=node.get('Name'), parent=node.get('ParentName'),
                       predator=node.findtext('race/predator'), intelligence=node.findtext('race/intelligence'),
                       flesh=node.findtext('race/fleshType'), race=node.find('race') is not None)
            nodes.append(row)
            if row['name']:
                named[row['name']] = row

    def get(row, field, seen=()):
        if row.get(field) not in (None, False) and (field != 'race' or row[field]):
            return row[field]
        parent = named.get(row.get('parent'))
        if parent is None or row.get('parent') in seen:
            return None
        return get(parent, field, seen + (row.get('parent'),))
    races = {}
    for row in nodes:
        if row['defName'] and get(row, 'race'):
            races[row['defName']] = dict(predator=str(get(row, 'predator')).lower() == 'true',
                                         intelligence=get(row, 'intelligence') or 'Animal', flesh=get(row, 'flesh') or 'Normal')
    if cache is not None:
        try:
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_text(json.dumps(dict(key=key, races=races)))
        except OSError:
            pass
    return races


def _pos(text):
    nums = re.findall(r'-?\d+', text or '')
    return (int(nums[0]), int(nums[2])) if len(nums) >= 3 else None


def place(map_i, map_name, pos, bays, size):
    if pos is None:
        return 'map %d (%s), cell unread' % (map_i, map_name)
    x, z = pos
    for bay in bays or []:
        r = bay.get('rect')
        if r and r[0] <= x < r[0] + r[2] and r[1] <= z < r[1] + r[3]:
            return 'in bay %s (map %d, cell %d,%d)' % (bay['name'], map_i, x, z)
    near = ''
    if bays and any(b.get('rect') for b in bays):
        d, name = min((max(abs(x - (b['rect'][0] + b['rect'][2] / 2)) - b['rect'][2] / 2,
                           abs(z - (b['rect'][1] + b['rect'][3] / 2)) - b['rect'][3] / 2), b['name'])
                      for b in bays if b.get('rect'))
        near = ', %d cells from bay %s' % (max(d, 0), name)
    import range_saves
    return 'map %d (%s), cell %d,%d, %s part%s' % (map_i, map_name, x, z, range_saves.compass(x, z, size), near)


def cast_of(bays, pos, klass):
    """-> 'bay <name>: <why>' when a bay whose rect holds pos declares klass in its cast with a why; else None."""
    if pos is None:
        return None
    x, z = pos
    for bay in bays or []:
        r = bay.get('rect')
        if not (r and r[0] <= x < r[0] + r[2] and r[1] <= z < r[1] + r[3]):
            continue
        for c in bay.get('cast') or []:
            if isinstance(c, dict) and c.get('klass') == klass and str(c.get('why') or '').strip():
                return 'bay %s: %s' % (bay.get('name'), c['why'])
    return None


def scan(path, bays=None, horizon=HORIZON, races=None):
    """-> {state: READ | COULD NOT LOOK, counts, findings, interferers, total, ...}. A file that cannot be read is
    COULD NOT LOOK, never a count of zero."""
    out = dict(file=str(path), horizon=horizon, counts={c: 0 for c in CLASSES}, findings=[], state='COULD NOT LOOK')
    try:
        h = hashlib.sha256()
        with open(path, 'rb') as f:
            for block in iter(lambda: f.read(1 << 20), b''):
                h.update(block)
        out['sha256'] = h.hexdigest()
        game = ET.parse(path).getroot().find('game')
        if game is None:
            raise ValueError('no <game> element')
    except (OSError, ET.ParseError, ValueError) as exc:
        out['why'] = '%s: %s' % (type(exc).__name__, exc)
        return out
    races = races if races is not None else race_index()
    out['races_known'] = len(races)
    maps = game.findall('maps/li')
    current = game.findtext('currentMapIndex') or '0'

    def add(klass, what, where, declared=None):
        out['counts'][klass] += 1
        f = dict(klass=klass, what=what, place=where, held=klass in HELD or klass in OFFSTAGE or declared is not None,
                 mitigation=MITIGATION[klass])
        if declared is not None:
            f['declared'] = declared
        out['findings'].append(f)

    factions = {}
    for fac in game.findall('world/factionManager/allFactions/li'):
        fid = 'Faction_' + (fac.findtext('loadID') or '0')
        factions[fid] = dict(def_=fac.findtext('def'), rel={r.findtext('other'): r.findtext('kind') or 'Neutral'
                                                            for r in fac.findall('relations/li')})
    player = next((fid for fid, f in factions.items() if (f['def_'] or '').startswith('PlayerColony')
                   or (f['def_'] or '').startswith('PlayerTribe')), None)
    hostile = {fid for fid, f in factions.items() if player and f['rel'].get(player) == 'Hostile'}
    st = game.find('storyteller')
    if st is not None:
        story, diff = st.findtext('def'), st.findtext('difficulty')
        if story and diff != 'Peaceful':
            add('storyteller', 'storyteller %s on %s can fire threats and events' % (story, diff), 'the whole game')
        for inc in st.findall('incidentQueue/queuedIncidents/li'):
            add('incident_pending', 'queued incident %s at tick %s' % (inc.findtext('firingInc/def') or inc.findtext('def'),
                                                                       inc.findtext('fireTick')), 'the whole game')
    for cond in game.findall('world/gameConditionManager/activeConditions/li'):     # RimWorld 1.7's element
        add('condition', 'world condition %s' % (cond.findtext('def') or cond.get('Class')), 'every map')
    for i, m in enumerate(maps):
        # Slot IDs survive map removal and reordering. An unslotted range saves with its map current.
        uid = m.findtext('uniqueID') or '0'
        map_bays = []
        for bay in bays or []:
            if bay.get('map_id') is not None:
                if str(bay['map_id']) == uid:
                    map_bays.append(bay)
            elif len(maps) == 1 or (not bay.get('map') and str(i) == current):
                map_bays.append(bay)
        walled = any(b.get('rect') for b in map_bays)
        name = m.findtext('mapInfo/parent') or 'map'
        size = _pos(m.findtext('mapInfo/size'))
        weather = m.findtext('weatherManager/curWeather')
        if weather and weather != 'Clear':
            add('weather', 'weather %s' % weather, 'map %d (%s)' % (i, name))
        for cond in m.findall('gameConditionManager/activeConditions/li'):
            what = 'map condition %s' % (cond.findtext('def') or cond.get('Class'))
            if bays and not map_bays and (cond.findtext('permanent') or '').strip() == 'True':
                add('offstage_condition', what + ' (permanent; this map holds no bay)', 'map %d (%s)' % (i, name))
            else:
                add('condition', what, 'map %d (%s)' % (i, name))
        for lord in m.findall('lordManager/lords/li'):
            if lord.findtext('faction') in hostile:
                add('raid', 'a lord of hostile %s (%s)' % (factions[lord.findtext('faction')]['def_'],
                                                         lord.find('lordJob').get('Class') if lord.find('lordJob') is not None else '?'),
                    'map %d (%s)' % (i, name))
        for th in m.findall('things/thing'):
            d = th.findtext('def')
            where = lambda: place(i, name, _pos(th.findtext('pos')), map_bays, size)
            own = lambda klass: cast_of(map_bays, _pos(th.findtext('pos')), klass)
            if d == 'Fire':
                add('fire', 'a fire', where(), own('fire'))
                continue
            if th.get('Class') != 'Pawn' and th.find('healthTracker') is None:
                continue
            ident = '%s %s' % (d, th.findtext('id'))
            fac = th.findtext('faction')
            fac = None if fac in (None, 'null', '') else fac
            race = races.get(d) or {}
            prisoner = th.findtext('guest/guestStatus') == 'Prisoner'
            state = th.find('mindState/mentalStateHandler/curState')
            mental = state.get('Class') if state is not None else None
            try:
                pinned = (th.findtext('jobs/curJob/def') == 'Wait'
                          and int(th.findtext('jobs/curJob/expiryInterval') or 0) >= PIN_TICKS)
            except ValueError:
                pinned = False
            if th.findtext('healthTracker/healthState') == 'Down':
                add('downed', '%s is downed' % ident, where(), own('downed'))
            if mental and 'Manhunter' in mental:
                add('manhunter', '%s is manhunter' % ident, where(), own('manhunter'))
            elif pinned:
                add('pinned_cast', '%s waits under a pin%s' % (ident, ' (hostile)' if fac in hostile else ''), where())
            elif fac in hostile and not prisoner:
                add('hostile', '%s of hostile %s' % (ident, factions[fac]['def_']), where(), own('hostile'))
            elif fac is None and race.get('intelligence', 'Animal') == 'Animal' and race.get('flesh') != 'Mechanoid':
                spot = where()
                reach = '' if not walled or spot.startswith('in bay') else ' (outside the walled bays)'
                if race.get('predator'):
                    add('predator', '%s is a wild predator%s' % (ident, reach), spot, own('predator'))
                else:
                    add('wild_animal', '%s is wild%s%s' % (ident, reach, '' if race else ' (race not in the def index)'), spot,
                        own('wild_animal'))
            if fac == player:
                for need in th.findall('needs/needs/li'):
                    cls, lvl = need.get('Class') or '', need.findtext('curLevel')
                    try:
                        lvl = float(lvl)
                    except (TypeError, ValueError):
                        continue
                    for tag, line, fall in (('Need_Food', HUNGRY, FOOD_FALL), ('Need_Rest', TIRED, REST_FALL),
                                            ('Need_Joy', 0.0, JOY_FALL)):
                        if cls == tag and (lvl - line) / fall <= horizon:
                            add('needs', '%s %s at %.2f crosses %.2f in %d ticks' % (ident, tag[5:], lvl, line,
                                                                                    max(0, (lvl - line) / fall)), where())
                    if cls == 'Need_Mood' and lvl < MOOD_BREAK:
                        add('mood', '%s mood %.2f is under the break line %.2f' % (ident, lvl, MOOD_BREAK), where())
    out['state'] = 'READ'
    out['total'] = len(out['findings'])
    out['interferers'] = sum(1 for f in out['findings'] if not f['held'])
    return out


def lines(rep):
    if rep['state'] != 'READ':
        return 'COULD NOT LOOK %s: %s' % (rep['file'], rep.get('why'))
    head = ['%s: %d finding(s), %d interferer(s), horizon %d ticks, %d races known' % (
        Path(rep['file']).name, rep['total'], rep['interferers'], rep['horizon'], rep.get('races_known', 0))]
    head.append('  counts: ' + ', '.join('%s %d%s' % (k, v, ' (held)' if k in HELD else '') for k, v in rep['counts'].items()))
    for f in rep['findings']:
        head.append('  %-16s %s | %s | %s' % (f['klass'] + (' (held)' if f['held'] else ''), f['what'], f['place'],
                                              f['mitigation']))
    return '\n'.join(head)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('file')
    ap.add_argument('--horizon', type=int, default=HORIZON)
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args(argv)
    rep = scan(a.file, horizon=a.horizon)
    print(json.dumps(rep, indent=2) if a.json else lines(rep))
    return 0 if rep['state'] == 'READ' else 2


if __name__ == '__main__':
    sys.exit(main())
