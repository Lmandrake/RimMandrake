"""sc_scent: observe autonomous jobs through the generic bridge cast taps.

No direct call to AnimalFlee_Postfix, FleeUtility or ProofScent decides this scene.
Range: design/concepts/LeaningScrub/version/evidence/scent_range.md.
"""
import contextlib
import hashlib
import json
import math
import re
import time
import uuid

PHASE_TICKS = 6000  # scenes.json: maximum observed ticks of a declared job phase
READ_ALL = (1 << 31) - 1  # bridge limit is a signed .NET Int32; no experiment-specific census cap
RANGES = (4, 16, 30)  # shipped slider endpoints and default, RM_LeaningScrubMod.cs
ARM_NAMES = tuple('upwind_%d' % r for r in RANGES) + (
    'no_person', 'off', 'downwind', 'beyond', 'beyond_4', 'predator', 'tame')
SETTINGS = ('modEnabled', 'leanEnabled', 'leanScentEnabled', 'leanScentRange',
            'stallFreezeEnabled', 'runwayBloomEnabled')


def _pos(value):
    if not isinstance(value, str) or not re.fullmatch(r'-?\d+,-?\d+', value):
        return None
    return tuple(map(int, value.split(',')))


def offences(arms):
    """Reject incomplete traces, forced jobs and unrelated flee; zero tolerated errors.

    `rows` uses the shipped scene_trace_v1 schema of JawaBenchCastCore.cs.
    """
    out = []
    if not isinstance(arms, list) or any(not isinstance(a, dict) for a in arms):
        return ['malformed scent arms']
    names = [a.get('name') for a in arms]
    if any(not isinstance(n, str) for n in names):
        return ['malformed scent arm name']
    if set(names) != set(ARM_NAMES) or len(names) != len(ARM_NAMES):
        out.append('missing or duplicate scent arm: %s' % names)
    for arm in arms:
        name, rows = arm.get('name'), arm.get('rows', [])
        if not isinstance(rows, list) or not rows or any(not isinstance(r, dict) for r in rows):
            out.append('%s: no readable trace' % name)
            continue
        for rec in ('open', 'end', 'close'):
            if sum(r.get('rec') == rec for r in rows) != 1:
                out.append('%s: no unique %s record' % (name, rec))
        ns = [r.get('n') for r in rows]
        if any(type(n) is not int for n in ns) or ns != list(range(ns[0], ns[0] + len(ns))):
            out.append('%s: gap in trace' % name)
        close = rows[-1]
        cast = close.get('cast') or {}
        if close.get('rec') != 'close' or close.get('dropped') != 0 or close.get('drained') is not True:
            out.append('%s: trace lost records or did not drain' % name)
        if close.get('rows') != len(rows) - 1 or cast.get('members') != 2 - int(name == 'no_person'):
            out.append('%s: trace or cast census mismatch' % name)
        taps = cast.get('taps') or {}
        hooks = taps.get('hooks') or []
        if (cast.get('reconcile') != [] or taps.get('dropped') != 0
                or not any(h.get('hook') == 'cast.job_start' for h in hooks)
                or any(h.get('coverage') != 'ok' for h in hooks)):
            out.append('%s: cast taps unreadable' % name)
        if any(r.get('rec') in ('fire', 'explosion', 'mental_start') for r in rows):
            out.append('UNMEASURED %s: fire, explosion or mental-state interference' % name)
        if any(r.get('rec') in ('fault', 'reconcile', 'link') for r in rows):
            out.append('%s: trace fault, death or identity replacement' % name)
        positions = [(_pos(r.get('v')), r.get('tick')) for r in rows
                     if r.get('rec') == 'track' and r.get('name') == 'animal.pos' and r.get('st') == 'ok']
        if not positions or any(p is None for p, _tick in positions):
            out.append('%s: animal positions unreadable' % name)
        if arm.get('expected') is not (isinstance(name, str) and name.startswith('upwind_')):
            out.append('%s: wrong expected regime' % name)
        if any(not isinstance(tick, int) for _p, tick in positions):
            out.append('%s: position tick unreadable' % name)
        starts = [r for r in rows if r.get('rec') == 'job_start' and r.get('alias') == 'animal'
                  and r.get('def') in ('Flee', 'FleeAndCower')]
        if any(type(r.get('tick')) is not int for r in starts):
            out.append('%s: job-start tick unreadable' % name)
        attributed = [r for r in starts if r.get('giver') == 'JobGiver_AnimalFlee'
                      and r.get('thing') == arm.get('animal') and r.get('current') is True]
        if len(attributed) != len(starts):
            out.append('%s: unrelated, forced or wrong-identity flee' % name)
        # A reset lane that wanders into the opposite regime is a SITE reading, not a mod fault.
        # Kernel fact: RM_LeanKernel.ScentAlignment is 0.7; test original boundaries in the shipped kernel suite.
        region_lost = False
        if name.startswith('upwind_') or name in ('downwind', 'beyond', 'beyond_4'):
            person, wind, range_ = arm.get('person'), arm.get('wind'), arm.get('range')
            if (not isinstance(person, (list, tuple)) or not isinstance(wind, (list, tuple))
                    or not isinstance(range_, (int, float)) or not math.isfinite(range_) or range_ <= 0
                    or len(person) != 2 or len(wind) != 2):
                out.append('%s: no measured scent geometry' % name)
                continue
            person_positions = [_pos(r.get('v')) for r in rows
                                if r.get('rec') == 'track' and r.get('name') == 'person.pos' and r.get('st') == 'ok']
            if not person_positions or any(p != tuple(person) for p in person_positions):
                out.append('UNMEASURED %s: drafted person did not keep the reset lane' % name)
                region_lost = True
            first_start = min((r.get('tick', -1) for r in starts), default=arm.get('tick', 0))
            for p, tick in positions:
                if p is None or not isinstance(tick, int):
                    continue
                if arm.get('expected') and tick > first_start:
                    continue
                dx, dz = p[0] - person[0], p[1] - person[1]
                distance = math.hypot(dx, dz)
                eligible = 0 < distance <= range_ and (dx * wind[0] + dz * wind[1]) / distance >= 0.7
                if eligible != bool(arm.get('expected')):
                    out.append('UNMEASURED %s: animal left the asserted scent region at tick %s' % (name, tick))
                    region_lost = True
                    break
        if region_lost:
            continue
        if arm.get('expected'):
            if not attributed:
                out.append('%s: no autonomous scent flee' % name)
            person = arm.get('person')
            if positions and person:
                d0 = sum((arm['start'][i] - person[i]) ** 2 for i in (0, 1))
                moved = [p for p, _tick in positions if p and sum((p[i] - person[i]) ** 2 for i in (0, 1)) > d0]
                if not moved:
                    out.append('%s: flee did not carry the animal away from the person' % name)
        else:
            if starts:
                out.append('%s: excluded scent arm started a flee' % name)
            if arm.get('tick', -1) - arm.get('tick_from', 0) != PHASE_TICKS:
                out.append('%s: absence was not observed for the declared phase' % name)
    return out


def _ok(reply, what):
    if not isinstance(reply, dict) or reply.get('success') is not True:
        raise RuntimeError('%s unreadable: %r' % (what, reply))
    return reply


def observe(call, animal, person, driver, read_trace, settings=None, settings_type=None, *,
            limit=PHASE_TICKS, until=None, expected_end='limit', aliases=None):
    """One real bounded autonomous phase. read_trace is the generic scene log reader."""
    import scene
    overlay = (dict(name='sc_scent', entries=[dict(typeName=settings_type, field=k, value=str(v))
                   for k, v in settings.items()]) if settings else 'none')
    opened = _ok(call('jawa/session', action='open', driver=driver, overlay=json.dumps(overlay) if isinstance(overlay, dict) else overlay), 'session open')
    request = uuid.uuid4().hex
    try:
        bindings = dict(aliases) if aliases is not None else {'animal': animal}
        if person and aliases is None:
            bindings['person'] = person
        _ok(call('jawa/session', action='bind', driver=driver, bindings=json.dumps(bindings)), 'session bind')
        # Stop only at the full phase boundary: the cast retains starts that begin and end between bridge polls.
        until = until if until is not None else {'cmp': [{'p': 'game.tick'}, '==', -1]}
        reply = _ok(call('jawa/run_until', action='start', driver=driver, request=request,
                         until=json.dumps(until), limit=limit, speed='Ultrafast'), 'run_until')
        last_tick, changed = reply.get('tick'), time.monotonic()
        while reply.get('stage') != 'closed':
            time.sleep(scene.POLL_S)
            reply = _ok(call('jawa/run_until', action='status', driver=driver, request=request), 'run_until status')
            if reply.get('tick') != last_tick:
                last_tick, changed = reply.get('tick'), time.monotonic()
            elif time.monotonic() - changed > scene.STALL_S:
                raise RuntimeError('scene clock/writer stopped progressing')
        if reply.get('why') != expected_end:
            raise RuntimeError('autonomous phase ended %r' % reply)
        trace_at = time.monotonic()
        while True:
            rows = read_trace(opened.get('recordDir'), opened.get('writerSession'), reply['run'])
            if rows and rows[-1].get('rec') == 'close':
                break
            if time.monotonic() - trace_at > scene.CLOSE_RECORD_S:
                raise RuntimeError('closing scene trace record is unreadable')
            time.sleep(scene.POLL_S)
        return rows, reply.get('tickFrom'), reply.get('tick')
    finally:
        state = call('jawa/run_until', action='status', driver=driver, request=request)
        if isinstance(state, dict) and state.get('stage') not in (None, 'closed'):
            call('jawa/run_until', action='cancel', driver=driver, request=request)
        closed = _ok(call('jawa/session', action='close', driver=driver), 'session close')
        closing_at = time.monotonic()
        while closed.get('stage') == 'closing':
            if time.monotonic() - closing_at > scene.CLOSE_SESSION_S:
                raise RuntimeError('scene session writer did not close')
            time.sleep(scene.POLL_S)
            closed = _ok(call('jawa/session', action='state', driver=driver), 'session close state')
        if closed.get('stage') != 'closed':
            raise RuntimeError('scene session did not close: %r' % closed)


def _snapshot(t, V):
    state = V._ok(t.session.call('jawa/site_state'), 'site_state recovery')
    pawns = V._ok(t.session.call('jawa/list_pawns', includeHealth=True, includeCorpses=True, limit=READ_ALL),
                  'list_pawns recovery')
    if not isinstance(pawns.get('pawns'), list):
        raise RuntimeError('pawn recovery census unreadable')
    if pawns.get('truncated'):
        raise RuntimeError('pawn recovery census truncated')
    fires = V._ok(t.session.call('jawa/list_things', defName='Fire', limit=READ_ALL), 'scent fire census')
    if not isinstance(fires.get('things'), list):
        raise RuntimeError('fire census unreadable')
    # site_state includes the storyteller, queue, weather transition, conditions, jobs and reservations.
    return {'site': state, 'pawns': pawns.get('pawns'), 'fires': fires['things'],
            'settings': {field: V._get_setting(t, field) for field in SETTINGS}, 'tick': V._game_tick(t)}


def _digest(snapshot):
    # Call success/message are transport text; only the explicit game-state fields enter the recovery identity.
    site = snapshot['site']
    fields = ('mapId', 'autoHome', 'storyteller', 'incidentQueue', 'conditions', 'weather', 'season', 'hour',
              'pawns', 'reservations', 'reservationsInRect')
    return hashlib.sha256(json.dumps(dict(tick=snapshot['tick'], settings=snapshot['settings'],
        pawns=sorted(snapshot['pawns'], key=lambda p:p['id']), fires=snapshot['fires'],
        site={k:site.get(k) for k in fields}), sort_keys=True).encode()).hexdigest()


@contextlib.contextmanager
def recovery(t, V):
    captured = _snapshot(t, V)
    if any(v is None for v in captured['settings'].values()):
        raise RuntimeError('cannot capture every setting changed by scent scene')
    name = 'lscrub_scent_' + uuid.uuid4().hex
    digest = _digest(captured)
    V.SCENE_RECORD('scene-begin', V.CONCEPT, '--scene', 'sc_scent', '--recovery',
                   'load %s; restore captured settings %s; verify digest %s' % (name, captured['settings'], digest))
    V._ok(t.session.call('rimworld/save_game', saveName=name), 'scent recovery save')
    try:
        yield name, captured
    finally:
        V._ok(V._scene_load(t, name), 'scent recovery load')
        for field, value in captured['settings'].items():
            V._set(t, field, value)
        if _digest(_snapshot(t, V)) != digest:
            raise RuntimeError('scent scene recovery digest changed; recovery stays open for %s' % name)
        V.SCENE_RECORD('scene-end', V.CONCEPT, '--scene', 'sc_scent')


def run(t, V):
    """Bridge entry. No mutation without a saved recovery and no direct-giver shortcut."""
    with V._comp(t, 'scent_autonomous_direction_and_controls', poison=True):
        if not V._live(t):
            return
        from scene_world import RealWorld
        reader = RealWorld()
        arms = []
        try:
            with recovery(t, V) as (save, captured):
                wind = V._lean_wind(t)
                if not wind or not math.isfinite(sum(wind)):
                    V._unmeasured(t, 'map wind unreadable')
                x, z = t.anchor
                # A quiet existing lane is required. This check never clears the map's actors or plants.
                if captured['pawns']:
                    V._unmeasured(t, 'scent phases need an empty disposable map; no populated-colony clock warp')
                conditions = captured['site'].get('conditions') or {}
                if captured['fires'] or (isinstance(conditions, dict) and any(conditions.values())):
                    V._unmeasured(t, 'scent fixture has fire or active conditions; unrelated flee cannot decide scent')
                for name in ARM_NAMES:
                    V._ok(V._scene_load(t, save), 'reset scent lane')
                    range_ = int(name.split('_')[-1]) if name.startswith('upwind_') or name == 'beyond_4' else 16
                    distance = {'upwind_4': 2, 'upwind_30': 23, 'beyond': 20}.get(name, 8)
                    sign = 1 if name == 'downwind' else -1
                    px, pz = x + round(sign * distance * wind[0]), z + round(sign * distance * wind[1])
                    staged_distance = math.hypot(px - x, pz - z)
                    if ((name == 'upwind_30' and not 16 < staged_distance <= 30)
                            or (name == 'beyond_4' and not 4 < staged_distance <= 16)):
                        V._unmeasured(t, '%s: rounded lane distance %.2f cannot distinguish this range from 16'
                                      % (name, staged_distance))
                    settings = dict(modEnabled=True, leanEnabled=True, leanScentEnabled=name != 'off',
                                    leanScentRange=range_, stallFreezeEnabled=False, runwayBloomEnabled=False)
                    animal = V._spawn(t, 'RM_Fuzzviper' if name == 'predator' else 'RM_Fuzzrunner', x, z,
                                      faction='player' if name == 'tame' else 'none')
                    person = None
                    if name != 'no_person':
                        person = V._spawn(t, 'Colonist', px, pz, faction='player')
                        V._ok(t.bridge_call('jawa/set_draft', pawnId=person, drafted=True), 'draft scent fixture person')
                    rows, tick0, tick1 = observe(t.session.call, animal, person,
                                                'LeaningScrub.sc_scent.' + uuid.uuid4().hex, reader.read_trace,
                                                settings, V.SETTINGS)
                    arms.append(dict(name=name, rows=rows, tick_from=tick0, tick=tick1,
                                     animal=int(re.search(r'(\d+)$', animal).group(1)), start=(x,z),
                                     wind=wind, range=range_,
                                     person=(px,pz) if person else None, expected=name.startswith('upwind_')))
                bad = offences(arms)
                V._note(t, 'scent worst failed predicates / limit / cases',
                        dict(worst=len(bad), limit=0, cases=len(arms), details=bad))
                if any(b.startswith('UNMEASURED') for b in bad):
                    V._unmeasured(t, '; '.join(bad))
                if bad:
                    V._fail('; '.join(bad))
        except RuntimeError as exc:
            V._unmeasured(t, str(exc))
