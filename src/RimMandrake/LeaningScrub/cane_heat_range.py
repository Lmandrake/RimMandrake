"""Cane heat arm of the loaded colony: does a dead-cane fire heat its room harder than a matched wood fire?

Bars: cane_fuel and premium_dead_cane (with the joined colony walk, which reads fuel credit and burn but no heat).
Plant it catches: PF_GS_FUEL_CANE_HEAT_ALWAYS (design/concepts/LeaningScrub/version/in_game/planted_game_side/README.md),
where every wood fire gets the premium heat factor, so cane heats no harder than wood.

Scene contract. Claim: a campfire burning dead venomvine pushes more heat than one burning wood logs. Entry point: three
real colonists each carry one fuel item into a matched sealed campfire room through the vanilla Refuel job (the mod's
intake records the material); the mod's heat factor decides the heat. Valid opportunity: all three fires hold fuel, the
haulers are out, the three rooms start the window within a narrow band. Success: the cane room's temperature rise over
the window exceeds the wood rooms' by the shipped factor's margin. Forbidden: a fire without fuel, a hauler left inside.
End: WINDOW ticks after the doors close. Minimum Force: step 2 (an ordered job per hauler, no teleport of fuel), because
the intake patch reads only real fuel items; thing_refuel adds fuel with no item and records no material.

Two readings (src/RimMandrake/Utils/two_readings.py rule): works = cane/wood rise ratio near the shipped
premiumCaneHeatFactor (1.25 shipped); fails = ratio near 1.0. PASS at or above the factor's half-way mark, FAIL at or
below one fifth of the way, UNMEASURED (undecided, a look decides) between. Campfire: 21 heat/s, capped at 28 C, so the
rooms are 8x8 and the window short; the range pins the outdoors at 21 C.
"""
import colony_walk as W

ROOM = 10                       # outer side; 8x8 inside
GAP = 1
WINDOW = 300                    # ticks: five heat pushes (21 each); the 8x8 wood room rises about 1.6 C and stays under the 28 C cap
START_SPREAD = 0.5              # C: maximum starting difference across the three rooms
POLL = 30
LIMIT = 3000                    # a refuel trip of a few cells is about 300 ticks; ten times that ends the wait
ARMS = ('cane', 'wood', 'wood2')
FUEL = dict(cane=W.CANE, wood='WoodLog', wood2='WoodLog')
SETTINGS = 'RimMandrake.LeaningScrub.RM_LeaningScrubSettings'
FOOTPRINT = (len(ARMS) * ROOM + (len(ARMS) - 1) * GAP, ROOM + 4)   # rooms plus the haulers' row south of the doors


class Unmeasured(RuntimeError):
    pass


def rooms(origin):
    """-> {arm: dict(rect, fire, door, interior, roof, start, stack)} for rooms whose south-west corner row starts at origin."""
    x, z = origin
    out = {}
    for i, arm in enumerate(ARMS):
        rx, rz = x + i * (ROOM + GAP), z + 4
        mid = rx + ROOM // 2
        out[arm] = dict(rect=[rx, rz, ROOM, ROOM], fire=[mid, rz + ROOM // 2], door=[mid, rz], roof=[rx + 1, rz + 1, ROOM - 2, ROOM - 2],
                        probe=[mid, rz + 2], start=[mid, z + 1], stack=[mid - 2, z + 2])
    return out


def walls(room):
    rx, rz, w, h = room['rect']
    ring = {(a, b) for a in range(rx, rx + w) for b in (rz, rz + h - 1)} | {(a, b) for a in (rx, rx + w - 1) for b in range(rz, rz + h)}
    return sorted(ring - {tuple(room['door'])})


def stage(session, port, origin, prefix):
    layout = rooms(origin)
    things = {}
    for arm, r in layout.items():
        things[prefix + 'heat_walls_' + arm] = dict(thing='Wall', stuff='BlocksGranite', at=walls(r))
        things[prefix + 'heat_door_' + arm] = dict(thing='Door', stuff='Steel', at=tuple(r['door']), faction='player')
        things[prefix + 'heat_fire_' + arm] = dict(thing='Campfire', at=tuple(r['fire']), faction='player')
    cast = {prefix + 'heat_hauler_' + arm: dict(kind='Colonist', at=tuple(r['start']), faction='player') for arm, r in layout.items()}
    made = session.stage(things=things, cast=cast)
    m = dict(origin=list(origin), rooms=layout, fires={}, haulers={}, stacks={})
    for arm, r in layout.items():
        m['fires'][arm] = _one(made[prefix + 'heat_fire_' + arm])
        m['haulers'][arm] = _one(made[prefix + 'heat_hauler_' + arm])
        W.checked(port, 'jawa/set_roof_batch', ops='RoofConstructed:%d,%d,%d,%d' % tuple(r['roof']))
        # A spawned campfire starts full of fuel of no material: no premium could be read from it.
        W.checked(port, 'jawa/comp_set', thing=m['fires'][arm], comp='CompRefuelable', member='fuel', value='0')
        W.checked(port, 'jawa/comp_set', thing=m['fires'][arm], comp='CompRefuelable', member='allowAutoRefuel', value='false')
        W.require(_fuel(port, m['fires'][arm]) == 0, 'heat arm campfire did not read back empty: ' + arm)
        sx, sz = r['stack']
        W.checked(port, 'jawa/spawn_batch', ops='%s:%d,%d,1' % (FUEL[arm], sx, sz))
        rows = W.checked(port, 'jawa/list_things', defName=FUEL[arm], rect='%d,%d,1,1' % (sx, sz)).get('things', [])
        W.require(len(rows) == 1 and rows[0].get('stackCount') == 1, 'heat arm fuel stack identity/count unread: ' + arm)
        m['stacks'][arm] = rows[0]['id']
        for need in ('Food', 'Rest'):
            W.checked(port, 'jawa/pawn_need', pawn=m['haulers'][arm], action='need', need=need, level=1.)
    pawns = list(m['haulers'].values())
    pinned = W.checked(port, 'jawa/pen_pin', pawns=','.join(pawns), includeHumanlike=True, restore=False, ticks=600000)
    W.require({p.get('pawn') for p in pinned.get('pawns', []) if p.get('job') == 'Wait'} == set(pawns), 'heat haulers did not take native waiting jobs')
    return m


def _one(made):
    rows = made if isinstance(made, list) else [made]
    W.require(len(rows) == 1 and getattr(rows[0], 'id', None) and getattr(rows[0], 'state', 'ok') == 'ok',
              'heat arm staged identity unread')
    return rows[0].id


def _fuel(port, fire):
    out = W.checked(port, 'jawa/thing_refuel', thingId=fire)
    W.require(isinstance(out.get('fuelAfter'), (int, float)), 'heat arm fuel unread: ' + fire)
    return out['fuelAfter']


def _temp(port, cell):
    out = W.checked(port, 'jawa/cell_temperature', cell='%d,%d' % tuple(cell))
    value = out.get('temperature', out.get('celsius'))
    W.require(isinstance(value, (int, float)), 'heat arm temperature unread at %s' % (cell,))
    return float(value)


def _cells(port, pawns):
    rows = W.checked(port, 'jawa/list_pawns', limit=10000).get('pawns', [])
    found = {r.get('id'): [r.get('x'), r.get('z')] for r in rows if r.get('id') in pawns}
    W.require(set(found) == set(pawns), 'heat haulers absent from the pawn census')
    return found


def _until(port, label, done):
    waited = 0
    while not done():
        if waited >= LIMIT:
            raise Unmeasured(label + ' did not happen within %d ticks' % LIMIT)
        port.advance(POLL)
        waited += POLL
    return waited


def verdict(rises, factor):
    """-> (value, why). rises: {arm: C over the window}; factor: the shipped premium heat factor."""
    wood = (rises['wood'] + rises['wood2']) / 2
    if factor <= 1.05:
        return 'UNMEASURED', 'premium heat factor %.3f leaves no difference to read' % factor
    if wood < 0.5:
        return 'UNMEASURED', 'the wood rooms rose %.2f C: no heat signal' % wood
    spread = abs(rises['wood'] - rises['wood2']) / wood
    if spread > 0.08:
        return 'UNMEASURED', 'the matched wood rooms disagree by %.0f%%' % (spread * 100)
    ratio = rises['cane'] / wood
    works, fails = 1 + (factor - 1) / 2, 1 + (factor - 1) / 5
    if ratio >= works:
        return 'PASS', 'cane/wood rise %.3f, at or above %.3f (factor %.3f)' % (ratio, works, factor)
    if ratio <= fails:
        return 'FAIL', 'cane heats like wood: cane/wood rise %.3f, at or below %.3f (factor %.3f)' % (ratio, fails, factor)
    return 'UNMEASURED', 'cane/wood rise %.3f between %.3f and %.3f: undecided, a look decides' % (ratio, fails, works)


def read(port, m):
    layout, fires, haulers = m['rooms'], m['fires'], m['haulers']
    factor = float(W.checked(port, 'jawa/mod_settings_field', typeName=SETTINGS, action='get', field='premiumCaneHeatFactor').get('value'))
    evidence = dict(factor=factor, window=WINDOW, rooms=layout)
    try:
        for arm in ARMS:
            W.require(_fuel(port, fires[arm]) == 0, 'heat arm fire held fuel before its refuel: ' + arm)
            W.checked(port, 'jawa/stop_job', pawnId=haulers[arm], mode='stopall')
        for arm in ARMS:   # one tick: the three trips start together
            order = W.checked(port, 'jawa/ordered_job', pawnId=haulers[arm], jobDef='Refuel', targetAId=fires[arm],
                              targetBId=m['stacks'][arm], count=1, waitTicks=0)
            W.require(order.get('accepted') is True, 'native Refuel order refused: ' + arm)
        evidence['refuel_ticks'] = _until(port, 'all three refuels', lambda: all(_fuel(port, fires[a]) > 0 for a in ARMS))
        evidence['fuel'] = {a: _fuel(port, fires[a]) for a in ARMS}
        for arm in ARMS:
            sx, sz = layout[arm]['start']
            W.checked(port, 'jawa/ordered_job', pawnId=haulers[arm], jobDef='Goto', targetAX=sx, targetAZ=sz, waitTicks=0)
        home = {a: layout[a]['start'] for a in ARMS}
        evidence['exit_ticks'] = _until(port, 'the haulers leave the rooms',
                                        lambda: all(c == home[a] for a, c in ((a, _cells(port, [haulers[a]])[haulers[a]]) for a in ARMS)))
        port.advance(POLL * 2)     # the doors close behind the haulers
        t0 = {a: _temp(port, layout[a]['probe']) for a in ARMS}
        evidence['start'] = t0
        spread = max(t0.values()) - min(t0.values())
        if spread > START_SPREAD:
            raise Unmeasured('starting room temperatures differ by %.2f C (limit %.2f C)' % (spread, START_SPREAD))
        port.advance(WINDOW)
        t1 = {a: _temp(port, layout[a]['probe']) for a in ARMS}
        W.require(all(_fuel(port, fires[a]) > 0 for a in ARMS), 'a heat arm fire burned out inside the window')
        rises = {a: t1[a] - t0[a] for a in ARMS}
        evidence.update(end=t1, rises=rises)
        value, why = verdict(rises, factor)
    except Unmeasured as ex:
        value, why = 'UNMEASURED', str(ex)
    evidence['why'] = why
    return dict(value=value, evidence=evidence)
