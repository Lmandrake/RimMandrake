"""Quiet range records and rehearsal protocol. See design/specs/2026-12-10-quiet-range/boundary.md."""
import hashlib
import json
import math
import os
import sys
import time
import traceback
from pathlib import Path
import range_maps as M
import split_read as SR

FIREBREAK = 8  # bare stone wider than vanilla's short fire-spread reach; destructive bays get two rings between them
DISTURBS = {'fire', 'smoke', 'wind', 'weather', 'time', 'temperature', 'explosion', 'liquid', 'none'}
DANGEROUS = {'fire', 'smoke', 'explosion'}
CENSUS = {'fire': 'fires', 'hostile': 'hostiles', 'downed': 'downed', 'error': 'errors'}
CHURN_GROUPS = {'Filth', 'Plant'}
CHURN_MAPS = {'all', 'auxiliary'}


class RangeFault(RuntimeError):
    pass


def validate(spec):
    scenes = spec.get('scenes')
    if not scenes or not isinstance(spec.get('null_ticks'), int) or spec['null_ticks'] <= 0:
        raise RangeFault('a range names scenes and a positive null_ticks interval')
    names = set()
    for scene in scenes:
        if not scene.get('name') or scene['name'] in names or not scene.get('bars'):
            raise RangeFault('each scene names its own name and bars')
        names.add(scene['name'])
        if not scene.get('disturbs') or set(scene['disturbs']) - DISTURBS:
            raise RangeFault('unknown or absent scene disturbance')
        if 'none' in scene['disturbs'] and len(scene['disturbs']) != 1:
            raise RangeFault('none cannot accompany another disturbance')
        if len(scene.get('size', [])) != 2 or any(type(n) is not int or n < 3 for n in scene['size']):
            raise RangeFault('a bay size has two integer dimensions of at least three cells')
        if 'interferers' not in scene:
            raise RangeFault('each scene declares its interferers')
        interferers(scene['interferers'], dict(fires=[], hostiles=[], downed=[], errors=[], weather='Clear'))
    for row in spec.get('hold_settings', []):
        if (not isinstance(row, dict) or set(row) != {'type', 'field', 'value', 'why'}
                or any(not isinstance(row[k], str) or not row[k].strip() for k in row)):
            raise RangeFault('each held setting names its type, field, value and why')
    for row in spec.get('churn', []):
        if (not isinstance(row, dict) or set(row) != {'group', 'maps', 'why'} or row['group'] not in CHURN_GROUPS
                or row['maps'] not in CHURN_MAPS or not isinstance(row['why'], str) or not row['why'].strip()):
            raise RangeFault('each churn entry names a group of %s, maps of %s and why' % (sorted(CHURN_GROUPS), sorted(CHURN_MAPS)))
    try:
        M.declarations(spec)
        if spec.get('maps'):M.layout(spec)
    except ValueError as ex:raise RangeFault(str(ex)) from ex
    return spec


def layout(scenes):
    """Pack fixed-orientation bays, with quiet bays together and complete hazard margins."""
    import math
    spans = []
    for index, scene in enumerate(scenes):
        dangerous = bool(set(scene['disturbs']) & DANGEROUS)
        ring = FIREBREAK if dangerous else 2
        padding = ring * 2 if dangerous else ring
        w, h = scene['size']
        spans.append((dangerous, -(w+2*padding)*(h+2*padding), index,
                      scene, ring, padding, w+2*padding, h+2*padding))
    spans.sort(key=lambda row: row[:3])

    def pack(side):
        placed, out = [], []
        for _, _, _, scene, ring, padding, width, height in spans:
            xs = {0} | {x+w for x, z, w, h in placed}
            zs = {0} | {z+h for x, z, w, h in placed}
            candidates = sorted(((x, z) for x in xs for z in zs), key=lambda at: (at[1], at[0]))
            at = next(((x, z) for x, z in candidates if x+width <= side and z+height <= side and all(
                x+width <= px or px+pw <= x or z+height <= pz or pz+ph <= z for px, pz, pw, ph in placed)), None)
            if at is None:
                return None
            x, z = at
            placed.append((x, z, width, height))
            w, h = scene['size']
            out.append(dict(name=scene['name'], rect=[FIREBREAK+x+padding, FIREBREAK+z+padding, w, h],
                            firebreak=ring, terrain='Granite_Rough', wall='BlocksGranite'))
        return out

    low = max(max(row[6], row[7]) for row in spans)
    low = max(low, math.ceil(math.sqrt(sum(row[6]*row[7] for row in spans))))
    high = sum(max(row[6], row[7]) for row in spans)
    while low < high:
        middle = (low+high)//2
        if pack(middle) is None:
            low = middle+1
        else:
            high = middle
    return pack(high)


def wall_cells(bay):
    """Closed stone perimeter, with corner cells listed once."""
    x, z, w, h = bay['rect']
    return sorted({(cx, edge) for cx in range(x, x+w) for edge in (z, z+h-1)} |
                  {(edge, cz) for cz in range(z, z+h) for edge in (x, x+w-1)})


def interferers(declared, snapshot):
    found = []
    for name in declared:
        if name not in CENSUS and name != 'weather':
            raise RangeFault('unknown interferer: ' + str(name))
        key = CENSUS.get(name, name)
        if key not in snapshot:
            raise RangeFault('unread interferer: ' + name)
        if (name == 'weather' and snapshot[key] != 'Clear') or (name != 'weather' and snapshot[key]):
            found.append('%s: %s' % (name, snapshot[key]))
    return found


def require_clear(declared, snapshot):
    found = interferers(declared, snapshot)
    if found:
        raise RangeFault('SITE: ' + '; '.join(found))


def null_reading(before, after):
    found = []
    for label, snap in [('before', before), ('after', after)]:
        missing = (set(CENSUS.values()) | {'things', 'weather'}) - set(snap)
        if missing:
            found.append('%s unread: %s' % (label, ', '.join(sorted(missing))))
        for name, key in CENSUS.items():
            if snap.get(key):
                found.append('%s %s: %s' % (label, name, snap[key]))
    if before.get('weather') != after.get('weather'):
        found.append('weather: %s -> %s' % (before.get('weather'), after.get('weather')))
    # A declared churn group (the range's `churn`) is natural life of the maps: its comings and goings are recorded in
    # `churn`, never dropped, and never decide the null. Every other new or removed thing is an interferer.
    tolerated = set(before.get('churn_ids', [])) | set(after.get('churn_ids', []))
    new = set(after.get('things', [])) - set(before.get('things', []))
    removed = set(before.get('things', [])) - set(after.get('things', []))
    if new - tolerated:
        found.append('new thing: ' + ', '.join(sorted(new - tolerated)))
    if removed - tolerated:
        found.append('thing removed: ' + ', '.join(sorted(removed - tolerated)))
    churn = dict(new=sorted(new & tolerated), removed=sorted(removed & tolerated))
    identities = (new | removed | {i for snap in (before, after) for key in ('fires','hostiles','downed') for i in snap.get(key, [])})
    positions = {i: pos for snap in (before, after) for i, pos in snap.get('positions', {}).items() if i in identities}
    return dict(state='SITE' if found else 'PASS', interferers=found, before=_kept(before), after=_kept(after), churn=churn,
                positions=positions)


# The long lists of a snapshot: a null keeps a count and a digest of each, never the list (danger: memory; measured
# Steve3 2026-12-15, a LeaningScrub rehearsal of 25 maps killed at 6.2 GB resident: 11 nulls kept 42 MB of JSON each).
LONG = ('things', 'positions', 'churn_ids')


def _kept(snap):
    """-> the snapshot as a null keeps it: every field, with each long list (also per map) as {count, sha256}."""
    if not isinstance(snap, dict):
        return snap
    out = {}
    for key, value in snap.items():
        if key in LONG and isinstance(value, (list, dict)):
            body = json.dumps(sorted(map(str, value)) if isinstance(value, list) else value, sort_keys=True, default=str)
            out[key] = dict(count=len(value), sha256=hashlib.sha256(body.encode()).hexdigest())
        elif key == 'maps' and isinstance(value, dict):
            out[key] = {name: _kept(row) for name, row in value.items()}
        else:
            out[key] = value
    return out


def hold(driver, spec):
    """Put the range's held settings on (the mod's own hazards that act on a staged cast while nobody reads it)."""
    if spec.get('hold_settings'):
        driver.hold_settings(spec['hold_settings'])


def lift(driver, spec):
    """Give the held settings their values from before the hold: a scene reads under the settings it ships with."""
    if spec.get('hold_settings'):
        driver.lift_settings()


def fingerprint(paths, facts):
    digest = hashlib.sha256(json.dumps(facts, sort_keys=True, separators=(',', ':')).encode())
    for p in sorted({Path(p) for p in paths}):
        digest.update(str(p).encode())
        digest.update(p.read_bytes())  # an unread input is never an unchanged input
    return digest.hexdigest()


def null_run(driver, ticks):
    before = driver.snapshot()
    driver.advance(ticks)
    after=driver.snapshot();reading=dict(null_reading(before,after),ticks=ticks)
    if 'maps' in before:
        ids=lambda snap:{name:row['identity']['mapId'] for name,row in snap.get('maps',{}).items()}
        reading['map_ids']=ids(before)
        if ids(before)!=ids(after):reading.update(state='SITE',interferers=reading['interferers']+['original map scope changed during null'])
    return reading


def standing(previous):
    """A previous record whose save was confirmed: its save stands (design/specs/2026-12-10-quiet-range/boundary.md,
    Standing saves). A change of fingerprint never takes it away; the caller passes no previous record when a reason of
    the closed list (range_saves.REASONS) takes it."""
    return bool(previous and previous.get('saved', {}).get('confirmed') and isinstance(previous.get('staged'), dict))


def saved_bays(spec, previous):
    """-> the bays a standing save holds: its record's rects, or for a record made before bays were recorded, today's
    packing of the scenes that record staged or read."""
    if previous.get('bays'):
        return previous['bays']
    names = set(previous.get('staged') or {}) | set(previous.get('scenes') or {})
    return [b for b in M.layout(spec) if b['name'] in names]


def _padded(bay):
    """-> the bay's rect grown by the room it keeps from its neighbours (layout's padding)."""
    x, z, w, h = bay['rect']
    pad = bay['firebreak'] * 2 if bay['firebreak'] == FIREBREAK else bay['firebreak']
    return (x - pad, z - pad, w + 2 * pad, h + 2 * pad)


def stable_layout(spec, saved=None, sizes=None):
    """-> (bays, placement). Each bay the save holds keeps its saved rect; a new bay is put in the first free room beside
    them (its firebreak kept) on its map. placement lists the reasons of the closed list it meets: a saved bay whose size,
    map or firebreak changed, or a new bay with no room on the saved map. sizes: {map name or None: (width, height)};
    without a size a new bay is placed but its room is not checked against the map's edge."""
    packed = M.layout(spec)
    if not saved:
        return packed, []
    held = {b['name']: b for b in saved}
    out, why = [], []
    for bay in packed:
        old = held.get(bay['name'])
        if old is None:
            continue
        if (list(old['rect'][2:]) != list(bay['rect'][2:]) or old.get('map') != bay.get('map')
                or old.get('firebreak') != bay['firebreak']):
            why.append('placement: bay %s changed size, map or firebreak (saved %s, now %s)'
                       % (bay['name'], old['rect'], bay['rect']))
        out.append(dict(bay, rect=list(old['rect'])))
    for bay in packed:
        if bay['name'] in held:
            continue
        others = [_padded(b) for b in list(out) + [b for b in saved if b['name'] not in {o['name'] for o in out}]
                  if b.get('map') == bay.get('map')]
        x, z, w, h = bay['rect']
        pad = _padded(bay)
        pw, ph = pad[2], pad[3]
        size = (sizes or {}).get(bay.get('map'))
        xs = sorted({FIREBREAK} | {o[0] + o[2] for o in others})
        zs = sorted({FIREBREAK} | {o[1] + o[3] for o in others})
        spot = None
        for cz in zs:
            for cx in xs:
                if size and (cx + pw > size[0] - FIREBREAK or cz + ph > size[1] - FIREBREAK):
                    continue
                if all(cx + pw <= ox or ox + ow <= cx or cz + ph <= oz or oz + oh <= cz for ox, oz, ow, oh in others):
                    spot = (cx, cz)
                    break
            if spot:
                break
        if spot is None:
            why.append('placement: new bay %s has no room on the saved map' % bay['name'])
            continue
        off = (x - pad[0], z - pad[1])
        out.append(dict(bay, rect=[spot[0] + off[0], spot[1] + off[1], w, h]))
    order = {b['name']: i for i, b in enumerate(packed)}
    return sorted(out, key=lambda b: order[b['name']]), why


def prepare(driver, spec, previous, current):
    validate(spec)
    if not standing(previous):
        driver.build(M.layout(spec))
    else:
        if hasattr(driver, 'loaded_defs'):
            driver.loaded_defs = previous['saved'].get('defs')
        if spec.get('maps'):driver.restore_maps(previous['saved'].get('maps'),previous.get('staged'))
        try:
            driver.load(previous['save'])
        except Exception as exc:
            # a reason of the closed list: the run's record names it, and the next run rebuilds (range_saves)
            raise Poisoned('SITE: load_failed: the standing save %s did not load: %s: %s'
                           % (previous['save'], type(exc).__name__, exc)) from exc
    # No clear=true after a load: a reload-triggered front must remain visible to the null run.
    driver.quiet()
    hold(driver, spec)
    reading = null_run(driver, spec['null_ticks'])
    if reading['state'] != 'PASS':
        raise RangeFault('SITE: %s' % ('interferer: ' if standing(previous) else '') + '; '.join(reading['interferers']))
    return reading


FAULT_CLASSES = ('HARNESS', 'SITE', 'MOD')
# The census that tells whether a phase started from a range the rehearsal measured quiet. A fault that leaves fire, a
# hostile, a downed pawn or a new error behind can act on the bays that come after it; the next phase that starts on such
# a census is recorded as after that fault, never as independent.
INDEPENDENCE_CENSUS = ['fire', 'hostile', 'downed', 'error']


class Poisoned(RangeFault):
    """A fault that poisons what follows: the game stopped answering, a range map was lost, or the saved range cannot be
    made or loaded back. It is the one fault that ends a rehearsal."""


def fault_class(exc):
    """-> (class, basis). A fault names its class by its first word (SITE:, MOD:, HARNESS:); a fault raised by staging
    or reading code that names none is the harness's until a repair shows otherwise (basis 'default')."""
    text = str(exc).lstrip()
    for name in FAULT_CLASSES:
        if text.startswith(name + ':'):
            return name, 'named'
    return 'HARNESS', 'default'


_T0 = [None]


def say(line):
    """Rule 1 of fast diagnosis (design/specs/2026-12-15-scene-telemetry/boundary.md): each step and each fault of a
    rehearsal is printed when it happens, on stderr, with the clock and the time since the rehearsal began."""
    now = time.time()
    since = now - _T0[0] if _T0[0] else 0.0
    try:
        print('[range %s +%.0fs] %s' % (time.strftime('%H:%M:%S', time.localtime(now)), since, line), file=sys.stderr, flush=True)
    except Exception:  # noqa: BLE001 - a print is never a crash
        pass


def cause_reading(driver, exc=None):
    """Rule 2: the reading that names a fault's cause, taken at the fault: the census of the range (interferers,
    downed pawns, new errors) and the scene's own failure text with the frames that raised it. Never raises: a census
    that cannot be read is UNREAD with its reason. The census's log mark is put back, so the error lines it saw are
    still seen by the next census (a fault's reading never changes which later faults are independent)."""
    out = {}
    if exc is not None:
        frames = traceback.format_exception(type(exc), exc, exc.__traceback__, limit=-3)
        out['failure_text'] = ''.join(frames)       # whole: the last three frames and the exception's own text
    seen = getattr(driver, 'log_seen', None)
    try:
        snap = driver.snapshot()
        out['census'] = {k: snap.get(k) for k in ('fires', 'hostiles', 'downed', 'errors', 'weather') if k in snap}
        out['interferers'] = interferers([k for k in ('fire', 'hostile', 'downed', 'error', 'weather')
                                          if CENSUS.get(k, k) in snap], snap)
    except Exception as e:  # noqa: BLE001 - an unread cause is said, never guessed
        out['census'] = {'state': 'UNREAD', 'why': '%s: %s' % (type(e).__name__, e)}
    finally:
        if seen is not None:
            driver.log_seen = seen
    return out


def _telemetry_fault(why, klass):
    try:
        import scene_telemetry as ST
        if ST.current() is not None:
            ST.current().fault(why, {'SITE': 'SITE', 'MOD': 'MOD'}.get(klass, 'HARNESS'), say=False)
    except Exception:  # noqa: BLE001 - telemetry never breaks a rehearsal
        pass


def _telemetry(scene=None, mod=None):
    """End the open telemetry run and, with a scene, begin the next one (one record per staged or read scene)."""
    try:
        import scene_telemetry as ST
        if scene is None:
            ST.end()
        else:
            ST.begin(scene, mod=mod)
    except Exception:  # noqa: BLE001
        pass


def _record_fault(record, phase, scene, why, klass, basis, after, summary=True, reading=None):
    """Add one fault to the rehearsal's list and print it at once. after: the ids of the earlier faults whose leavings
    this phase started on (empty: the phase started from a range the rehearsal measured quiet, so the fault is
    independent). reading: the cause reading taken at the fault (cause_reading)."""
    row = dict(id=len(record['fault_list']) + 1, phase=phase, scene=scene, why=why, **{'class': klass},
               class_basis=basis, independent=not after, after=list(after))
    if reading is not None:
        row['reading'] = reading
    row['at_s'] = round(time.time() - _T0[0], 1) if _T0[0] else None
    record['fault_list'].append(row)
    if summary:     # a read fault is summarised once, with the rest of its scene's row
        record['faults'].append('%s: %s %s fault: %s' % (scene or phase, phase, klass, why))
    say('FAULT #%d %s %s %s%s: %s%s' % (row['id'], klass, phase, scene or '-',
                                       '' if not after else ' (after #%s)' % ',#'.join(map(str, after)), why,
                                       ' | cause: ' + '; '.join(reading.get('interferers') or [])
                                       if reading and reading.get('interferers') else ''))
    _telemetry_fault(why, klass)
    return row


def _census(driver, record, phase, scene=None):
    """-> the driver's snapshot. A census that cannot be read means the game or a range map is gone: Poisoned."""
    try:
        return driver.snapshot()
    except Exception as exc:
        raise Poisoned('SITE: the range could not be read after %s%s, so nothing after it can be staged or read: %s: %s'
                       % (phase, ' of ' + scene if scene else '', type(exc).__name__, exc)) from exc


def _leftover(record, snap, declared=()):
    """-> the ids of the recorded faults whose leavings this census shows (every fault so far when it shows any)."""
    found = interferers(sorted(set(INDEPENDENCE_CENSUS) | set(declared)), snap)
    return [row['id'] for row in record['fault_list']] if found else []


def _restore(driver, save, ticks, spec):
    """Load the saved range and run a null on it. -> the null reading (a dirty reading is returned, never raised); a load
    or null run that fails is Poisoned."""
    try:
        driver.load(save)
        driver.quiet()
        hold(driver, spec or {})
        return null_run(driver, ticks)
    except Exception as exc:
        raise Poisoned('SITE: original range restore failed: ' + type(exc).__name__ + ': ' + str(exc)) from exc


def restaged_bays(spec, current, previous, bay_fingerprints=None):
    """-> the names of the scenes whose bays a run stages into the standing save: a scene the save does not hold, and a
    scene whose own inputs (its bay fingerprint) changed. With no bay fingerprints on either side, a changed range
    fingerprint restages every bay in place, and an equal one restages none: the map itself is never rebuilt for it."""
    names = [row['name'] for row in spec['scenes']]
    if not standing(previous):
        return set(names)
    held = set(previous['staged'])
    old = previous.get('bay_fingerprints')
    if bay_fingerprints is not None and isinstance(old, dict):
        return {n for n in names if n not in held or old.get(n) != bay_fingerprints.get(n)}
    if previous.get('fingerprint') == current:
        return {n for n in names if n not in held}
    return set(names)


def rehearse(driver, spec, current, previous=None, *, save=None, scene_name=None, bay_fingerprints=None, sizes=None):
    """Driver protocol is also implemented by range_live.LibraryDriver. Never judge the mod here.

    One pass finds every fault (design/specs/2026-12-10-quiet-range/boundary.md, One pass): a scene whose staging, clear
    census, read or restore fails is recorded in fault_list with its class and the rehearsal goes on to the next scene.
    Only a Poisoned fault (the game or a map is gone, the save cannot be made or loaded) and a range that is not quiet
    before any staging end it; `stopped` then names the cause.

    A standing save (a previous record with a confirmed save) is loaded, never rebuilt: only the bays of new or changed
    scenes are staged into it (Standing saves on the page). The caller passes no previous record when a reason of the
    closed list takes the save."""
    validate(spec)
    _T0[0] = time.time()
    say('REHEARSAL %s begins%s' % (spec['mod'], ' (scene %s alone)' % scene_name if scene_name else ''))
    record = dict(schema=1, mod=spec['mod'], fingerprint=current, state='INCOMPLETE', scenes={}, faults=[],
                  fault_list=[], stopped=None, save=save or 'RM_Range_' + spec['mod'], saved={}, at=time.time(),
                  cast_fixture=dict(generated=False, settled=None))
    if spec.get('maps'):record['time_scope']='global'
    if scene_name is not None:
        if scene_name not in {row['name'] for row in spec['scenes']}:
            raise RangeFault('unknown range scene: ' + scene_name)
        record['selected_scene'] = scene_name
        if save is None:
            record['save'] += '_DIAGNOSTIC'
    if scene_name is not None:
        spec = selected_spec(spec, scene_name)
    phase = 'prepare'
    try:
        # A range that is not quiet before any staging stops here: each bay staged on it would stand in the interferer.
        held = standing(previous)
        if held:
            # placement is decided before the load: a save that cannot hold the bays is never loaded to stage over it
            stable_layout(spec, saved_bays(spec, previous), sizes)
        record['null'] = prepare(driver, spec, previous, current)
        laid, placement = stable_layout(spec, saved_bays(spec, previous) if held else None, sizes)
        if placement:
            # the caller decides a rebuild before the session opens; a placement met here is never staged over
            raise RangeFault('SITE: ' + '; '.join(placement))
        bays = {b['name']: b for b in laid}
        record['bays'] = laid
        if hasattr(driver, 'bays'):
            driver.bays = dict(bays)     # a bay added beside the saved ones stands where stable_layout put it
        restage = restaged_bays(spec, current, previous, bay_fingerprints) if held else {s['name'] for s in spec['scenes']}
        revision = int((previous or {}).get('revision') or (1 if held else 0)) + (1 if restage else 0)
        record['revision'] = revision
        old_revs = (previous or {}).get('bay_revisions') or {}
        record['bay_revisions'] = {}
        record['bay_changes'] = dict(kept=[], restaged=[], added=[])
        if bay_fingerprints is not None:
            record['bay_fingerprints'] = dict(bay_fingerprints)
        staged, stage_times = {}, {}
        reusable = held and not restage
        record['cast_fixture']['generated'] = bool(restage)
        for scene in spec['scenes']:
            name = scene['name']
            phase = 'stage'
            started = time.monotonic()
            say('STAGE %s begins' % name)
            _telemetry('range %s stage %s' % (spec['mod'], name), spec['mod'])
            if spec.get('maps'):driver.quiet(scene)
            snap = _census(driver, record, 'the census before staging', name)
            after = _leftover(record, snap, scene['interferers'])
            found = interferers(scene['interferers'], snap)
            if found:
                _record_fault(record, 'clear', name, 'SITE: ' + '; '.join(found), 'SITE', 'named', after)
            try:
                if held and name in previous['staged'] and name not in restage:
                    staged[name] = previous['staged'][name]
                    record['bay_revisions'][name] = int(old_revs.get(name) or 1)
                    record['bay_changes']['kept'].append(name)
                else:
                    if held and name in previous['staged']:
                        if (previous['staged'][name].get('data') or {}).get('range_maps'):
                            staged[name] = previous['staged'][name]
                            record['bay_revisions'][name] = int(old_revs.get(name) or 1)
                            raise RangeFault('HARNESS: bay %s owns auxiliary maps, and restaging such a bay in place is '
                                             'not built; its saved cast is kept' % name)
                        driver.clear_bay(scene, bays[name])
                        record['bay_changes']['restaged'].append(name)
                    elif held:
                        driver.add_bay(scene, bays[name])
                        record['bay_changes']['added'].append(name)
                    staged[name] = driver.stage(scene, bays[name])
                    record['bay_revisions'][name] = revision
            except RangeFault as exc:
                if isinstance(exc, Poisoned):raise
                _record_fault(record, 'stage', name, str(exc), *fault_class(exc), after, reading=cause_reading(driver, exc))
            except Exception as exc:
                _record_fault(record, 'stage', name, type(exc).__name__ + ': ' + str(exc), *fault_class(exc), after,
                              reading=cause_reading(driver, exc))
            if any(row['phase'] == 'stage' and row['scene'] == name for row in record['fault_list']):
                # The game must still answer and hold every range map for the next scene to stage.
                _census(driver, record, 'the staging fault', name)
            # The quiet profile holds the needs of the pawns its arm saw: hold this bay's new cast through the later stages.
            driver.quiet()
            # A load closes the bridge session, and the bridge puts the driver's settings back: a stage that reloads lifts the hold.
            hold(driver, spec)
            stage_times[name] = time.monotonic() - started
            say('STAGE %s %s in %.1fs' % (name, 'FAULTED' if name not in staged else 'done', stage_times[name]))
            _telemetry()
        record['staged'] = staged
        if not reusable and hasattr(driver, 'settle_cast') and staged:
            cast = driver.settle_cast(staged)
        else:
            cast = (previous or {}).get('cast_fixture', {}).get('settled')
        record['cast_fixture'] = dict(generated=bool(restage), settled=cast)
        phase = 'save'
        if hasattr(driver, 'clear_hidden'):
            # What map generation sealed away on any map of the range (a casket's soldiers, a dormant lord) never stands
            # in the save: the quiet reading refuses every read of a range that holds one (Steve3, 2026-12-15).
            record['hidden_cleared'] = driver.clear_hidden()
        driver.quiet()
        prior = [row['id'] for row in record['fault_list']]
        say('NULL before the save (%d ticks)' % spec['null_ticks'])
        record['null_before_save'] = null_run(driver, spec['null_ticks'])
        if record['null_before_save']['state'] != 'PASS':
            _record_fault(record, 'null_before_save', None, 'SITE: ' + '; '.join(record['null_before_save']['interferers']),
                          'SITE', 'named', prior)
        say('SAVE %s' % record['save'])
        try:
            record['saved'] = confirmed_save(driver, record['save'])
        except Exception as exc:
            raise Poisoned('SITE: the staged range could not be saved: %s: %s' % (type(exc).__name__, exc)) from exc
        dirty = []      # ids of the faults whose dirty null after a load the next read starts on

        def restored(row=None):
            """Load the saved range and run its null. -> (the null reading, [the id of the fault it recorded when dirty])."""
            say('LOAD %s and NULL (%d ticks)%s' % (record['save'], spec['null_ticks'], ' after %s' % row.get('scene') if row else ''))
            reading = _restore(driver, record['save'], spec['null_ticks'], spec)
            if row is not None:
                row['null_after_load'] = reading
            if reading['state'] != 'PASS':
                return reading, [_record_fault(record, 'restore', row and row.get('scene'),
                                               'SITE: ' + '; '.join(reading['interferers']), 'SITE', 'named', list(dirty))['id']]
            return reading, []
        phase = 'read'
        record['null_before_first_scene'], dirty = restored()
        for scene in spec['scenes']:
            if scene_name is not None and scene['name'] != scene_name:
                continue
            name = scene['name']
            started = time.monotonic()
            row = record['scenes'][name] = dict(readings={},faults=[],scene=name)
            say('READ %s begins' % name)
            if name not in staged:
                row['faults'].append('not read: its staging faulted (fault_list)')
                record['faults'].append(name + ': not read: its staging faulted')
                row['wall_seconds'] = stage_times.get(name, 0.0)
                continue
            _telemetry('range %s read %s' % (spec['mod'], name), spec['mod'])
            try:
                driver.quiet(scene)
                lift(driver, spec)
                readings = driver.read(scene, staged[name])
                if isinstance(readings,dict):
                    row['readings']=readings
                    # a module that reads in steps (split_read.py) kept a step's error on its own bars: still a fault
                    for error in SR.read_errors(readings):
                        reading = cause_reading(driver)
                        if error.get('failure_text'):
                            reading['failure_text'] = error['failure_text']
                        _record_fault(record, 'read', name, 'step %s: %s' % (error.get('step'), error.get('why')),
                                      *fault_class(error.get('text', error.get('why'))), list(dirty), summary=False, reading=reading)
                else:row['faults'].append('scene reader returned '+type(readings).__name__+' instead of bar readings')
            except Poisoned:
                raise
            except BaseException as exc:
                if not isinstance(exc, Exception):     # a cancelled run still puts the saved range back
                    row['wall_seconds'] = time.monotonic()-started+stage_times[name]
                    restored(row)
                    raise
                why = type(exc).__name__+': '+str(exc)
                row['faults'].append(why)
                _record_fault(record, 'read', name, str(exc) if isinstance(exc, RangeFault) else why,
                              *fault_class(exc), list(dirty), summary=False, reading=cause_reading(driver, exc))
            finally:
                row['wall_seconds']=time.monotonic()-started+stage_times[name]
                _telemetry()
            dirty = restored(row)[1]
            readings=row['readings']
            missing = set(scene['bars']) - set(readings)
            unread = [bar for bar, reading in readings.items() if not isinstance(reading, dict)
                      or reading.get('value') in (None, 'UNMEASURED', 'UNRUN', 'INVALID', 'COULD NOT LOOK') or not reading.get('evidence')]
            if missing or unread:
                row['faults'].append('missing readings %s; unread %s' % (sorted(missing), unread))
                say('FAULT %s: missing readings %s; unread %s' % (name, sorted(missing), unread))
            if row['faults']:record['faults'].append(name+': '+'; '.join(row['faults']))
            say('READ %s %s in %.1fs' % (name, 'FAULTED' if row['faults'] else 'done', row['wall_seconds']))
        # The last restore ran a null on the staged bays, after all scene acts.
        phase = 'final save'
        record['rehearsal_fixture'] = record['saved']
        try:
            record['saved'] = confirmed_save(driver, record['save'])
        except Exception as exc:
            raise Poisoned('SITE: the final range save failed: %s: %s' % (type(exc).__name__, exc)) from exc
        final = _restore(driver, record['save'], spec['null_ticks'], spec)
        record['null_after_final_load'] = final
        if final['state'] != 'PASS':
            _record_fault(record, 'restore', None, 'SITE: ' + '; '.join(final['interferers']), 'SITE', 'named', list(dirty))
        if record['faults']:
            record['why']='; '.join(record['faults'])
        elif scene_name is None:
            record['state'] = 'COMPLETE'
        else:
            record.update(state='PARTIAL', why='single-scene instrument diagnostic')
    except RangeFault as exc:
        _telemetry()
        say('STOPPED in %s: %s' % (phase, exc))
        record['stopped'] = dict(phase=phase, why=str(exc), poisoned=isinstance(exc, Poisoned))
        record['why'] = '; '.join([str(exc)] + record['faults'])
        if str(exc).startswith('SITE:'):
            record['state'] = 'SITE'
    say('REHEARSAL %s ends %s with %d fault(s)' % (spec['mod'], record['state'], len(record['fault_list'])))
    return record


def selected_spec(spec, scene_name):
    """The staging spec of one diagnostic, never the production record's declared scope."""
    selected = dict(spec, scenes=[row for row in spec['scenes'] if row['name'] == scene_name])
    if not selected['scenes']:
        raise RangeFault('unknown range scene: ' + scene_name)
    if spec.get('maps'):
        selected['maps'] = [row for row in spec['maps'] if row['name'] == selected['scenes'][0]['map']]
    return selected


def confirmed_save(driver, save):
    saved = driver.save(save)
    if saved.get('confirmed') is not True:
        raise RangeFault('the range save was not confirmed')
    return saved


def null_affected(reading, spec, saved):
    """Scenes affected by a null; an unread or unlocated fault affects every scene.

    Legacy full records and the compact null cuts carry the same named interferers.
    Errors and weather are game-wide even when a multi-map census prefixed a map ID.
    """
    import ast
    import re
    all_scenes = {scene['name'] for scene in spec['scenes']}
    if reading.get('state') == 'PASS':
        return set()
    faults = reading.get('interferers')
    if not isinstance(faults, list) or not faults:
        return all_scenes
    affected = set()
    maps = saved.get('maps', {})
    for fault in faults:
        match = re.fullmatch(r'(?:before|after) (fire|hostile|downed): (.*)|(?:new thing|thing removed): (.*)', fault)
        if not match:
            return all_scenes
        try:
            ids = ast.literal_eval(match[2]) if match[2] else match[3].split(', ')
        except (ValueError, SyntaxError):
            return all_scenes
        if not isinstance(ids, list) or not ids:
            return all_scenes
        for identity in ids:
            candidates = list(spec['scenes'])
            if spec.get('maps'):
                map_id, sep, _ = str(identity).partition(':')
                if not sep or not map_id.isdigit() or int(map_id) == 0:
                    return all_scenes
                owned = [row for row in maps.values() if row.get('mapId') == int(map_id)]
                if len(owned) != 1:
                    return all_scenes
                owner = owned[0]
                if owner.get('owner_scene') in all_scenes:
                    affected.add(owner['owner_scene'])
                    continue
                candidates = [scene for scene in candidates if scene.get('map') == owner.get('name')]
                if len(candidates) == 1:
                    affected.add(candidates[0]['name'])
                    continue
            position = reading.get('positions', {}).get(identity)
            if position is None:
                return all_scenes
            bays = {bay['name']: bay for bay in M.layout(spec)}
            owners = []
            for scene in candidates:
                x, z, w, h = bays[scene['name']]['rect']
                if x <= position[0] < x+w and z <= position[1] < z+h:
                    owners.append(scene['name'])
            if len(owners) != 1:
                return all_scenes
            affected.add(owners[0])
    return affected


def record_reading(record, spec, current, *, selection=None, purpose='acceptance', scene_name=None, scene_fingerprints=None):
    why = []
    if purpose not in ('acceptance','visit') or (purpose=='visit' and selection is not None):
        return dict(state='REFUSED',why=['unknown or incompatible range reading purpose'])
    if not isinstance(record, dict):
        return dict(state='REFUSED', why=['no rehearsal record'])
    declared={scene['name']:set(scene['bars']) for scene in spec['scenes']}
    scoped = selection is not None or scene_name is not None
    selected = set(selection or ([scene_name] if scene_name else declared))
    if not selected <= set(declared):
        return dict(state='REFUSED', why=['unknown range scene'])
    if selection is not None:
        if (not isinstance(selection,dict) or not selection
                or any(name not in declared or not isinstance(bars,list) or not bars
                       or any(not isinstance(bar,str) or bar not in declared[name] for bar in bars)
                       for name,bars in selection.items())):
            return dict(state='REFUSED',why=['invalid check observation scope'])
        if record.get('state') not in ('COMPLETE','INCOMPLETE'):
            why.append('rehearsal ' + str(record.get('state')))
        if not isinstance(record.get('scenes'),dict) or set(record['scenes'])!=set(declared):
            why.append('check proof requires every original scenario attempt')
    elif purpose=='visit':
        if record.get('state') not in ('COMPLETE','INCOMPLETE'):why.append('rehearsal ' + str(record.get('state')))
        if not isinstance(record.get('scenes'),dict) or set(record['scenes'])!=set(declared):why.append('fixture requires every original scenario attempt')
        if not isinstance(record.get('staged'),dict) or set(record['staged'])!=set(declared):why.append('fixture requires every original staged scenario')
    elif record.get('state') != 'COMPLETE':
        why.append('rehearsal ' + str(record.get('state')))
    if purpose != 'visit' and scoped and scene_fingerprints is not None:
        for name in selected:
            if record.get('scene_fingerprints', {}).get(name) != scene_fingerprints.get(name):
                why.append(name + ': scene fingerprint is stale; rehearse again (the standing save is loaded and its changed bays staged)')
    elif purpose != 'visit' and record.get('fingerprint') != current:
        why.append('range fingerprint is stale; rehearse again (the standing save is loaded and its changed bays staged)')
    if record.get('saved', {}).get('confirmed') is not True:
        why.append('no confirmed range save')
    if spec.get('maps'):
        try:
            maps=M.records(spec,record.get('saved',{}).get('maps'))
            all_ids={name:row['mapId'] for name,row in maps.items()}
            primary={slot['name']:all_ids[slot['name']] for slot in spec['maps']}
            for key in ('null','null_before_save','null_before_first_scene','null_after_final_load'):
                if record.get(key,{}).get('map_ids') not in ((primary, all_ids) if key=='null' else (all_ids,)):
                    why.append(key+': no null over every original map slot')
            for scene in spec['scenes']:
                if record.get('scenes',{}).get(scene['name'],{}).get('null_after_load',{}).get('map_ids')!=all_ids:
                    why.append(scene['name']+': post-load null missed original map slots')
        except (ValueError,TypeError,KeyError) as ex:why.append('saved original map slots unread: '+str(ex))
    def clean(reading):
        return not (null_affected(reading, spec, record.get('saved', {})) & selected) if scoped else reading.get('state') == 'PASS'
    if not clean(record.get('null', {})) or not clean(record.get('null_before_save', {})):
        why.append('no clean null run before staging and saving')
    if not clean(record.get('null_before_first_scene', {})):
        why.append('no clean null after loading the staged range')
    if not clean(record.get('null_after_final_load', {})):
        why.append('no clean null after loading the final range save')
    for scene in spec['scenes']:
        row = record.get('scenes', {}).get(scene['name'], {})
        readings = row.get('readings', {})
        if not clean(row.get('null_after_load', {})):
            why.append(scene['name'] + ': no clean null after loading')
        elapsed=row.get('wall_seconds')
        if type(elapsed) not in (int,float) or not math.isfinite(elapsed) or elapsed < 0:
            why.append(scene['name'] + ': no wall time')
        for bar in ([] if purpose=='visit' else scene['bars'] if selection is None else selection.get(scene['name'],[])):
            reading = readings.get(bar, {})
            if not isinstance(reading,dict) or reading.get('value') in (None, 'UNRUN', 'UNMEASURED', 'INVALID', 'COULD NOT LOOK') or not reading.get('evidence'):
                why.append(scene['name'] + ': no reading for ' + bar)
    return dict(state='REFUSED' if why else 'FIXTURE_READY' if purpose=='visit' else 'OK', why=why)


def record_dir(mod):
    import rmpaths
    return Path((rmpaths.rm_win if os.name == 'nt' else rmpaths.rm_str)('scratch', 'scene_ranges', mod))


def atomic_record(path, record):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp.' + str(os.getpid()))
    tmp.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    os.replace(tmp, path)


def restore_range(driver, save, ticks, *, row=None, spec=None, scene_name=None, saved=None):
    try:
        driver.load(save)
        driver.quiet()
        hold(driver, spec or {})
        reading = null_run(driver, ticks)
    except Exception as exc:
        raise RangeFault('SITE: original range restore failed: '+type(exc).__name__+': '+str(exc)) from exc
    if row is not None:
        row['null_after_load'] = reading
    affected = null_affected(reading, spec, saved or {}) if scene_name else set()
    dirty = scene_name in affected if scene_name else reading['state'] != 'PASS'
    if dirty:
        raise RangeFault('SITE: ' + '; '.join(reading['interferers']))
    return reading


def visit(driver, spec, current, record, scene_name=None, *, scene_fingerprints=None):
    """Load the rehearsed range and read saved bays. No builder or staging call is reachable."""
    reading = record_reading(record, spec, current, purpose='visit', scene_name=scene_name, scene_fingerprints=scene_fingerprints)
    if reading['state'] != 'FIXTURE_READY':
        raise RangeFault('; '.join(reading['why']))
    if scene_name and scene_name not in {s['name'] for s in spec['scenes']}:
        raise RangeFault('unknown range scene: ' + scene_name)
    out = dict(state='COMPLETE', fingerprint=current, scenes={})
    if record.get('bays') and hasattr(driver, 'bays'):
        driver.bays = {b['name']: b for b in record['bays']}
    if spec.get('maps'):out['time_scope']='global'
    if spec.get('maps'):driver.restore_maps(record['saved']['maps'],record.get('staged'))
    null = restore_range(driver, record['save'], spec['null_ticks'], spec=spec, scene_name=scene_name, saved=record['saved'])
    for scene in spec['scenes']:
        if scene_name and scene['name'] != scene_name:
            continue
        try:
            driver.quiet(scene)
            lift(driver, spec)
            started = time.monotonic()
            values = driver.read(scene, record['staged'][scene['name']])
            runs = [dict(speed=r.get('speed'), ticks=(r['tick_to'] - r['tick_from']) if isinstance(r.get('tick_to'), int) and isinstance(r.get('tick_from'), int) else None,
                         **{k: r[k] for k in ('tick_from', 'trace', 'rand_written', 'rand_start') if k in r})
                    for r in getattr(driver, 'run_log', [])]
            out['scenes'][scene['name']] = dict(readings=values, null=null, wall_seconds=time.monotonic() - started, runs=runs)
            if any(not isinstance(values.get(bar), dict) or values[bar].get('value') in (None, 'UNRUN', 'UNMEASURED', 'INVALID', 'COULD NOT LOOK')
                   or not values[bar].get('evidence') for bar in scene['bars']):
                out['state'] = 'INCOMPLETE'
        finally:
            null = restore_range(driver, record['save'], spec['null_ticks'], spec=spec, scene_name=scene_name, saved=record['saved'])
    return out
