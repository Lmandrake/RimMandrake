#!/usr/bin/env python3
"""Offline half of sc_drawbridge_shores (FlowWorks 0.2.0 bar drawbridge_clean_shores_and_looks): scene_drawbridge_shores
against a fake map that holds each staging call to its tool's contract (the drag is an east drag of 2 lanes over a dug
trench, walls and colonists stand off the bridge, ProofDevSet / ProofLeaf / ProofArt answer in the shipped grammar of
RM_DrawbridgeProofs) and answers the way the mod does with cleanShores on.
Planted faults, each must turn its row FAIL (never PASS, never UNMEASURED):
  PAD (a shore layer drawn), TIMBER_LOOK (the timber leaf draws a look), MATERIAL (the Industrial frame falls back to the
  material's art), MISSING (the Futuristic peg texture not loaded), CROSS (a colonist crosses a raised leaf), STUCK (no
  colonist crosses a lowered leaf: the control), FLOOR (the shore floor replaced), WET (liquid in the trench), ERROR_LINE.
Vacuous worlds must read UNMEASURED, never PASS: NO_ART (ProofArt reads "DRAWART none"), NO_WINCH (no spawned winch, so a
winch's look is unread), LOST_PAWN (site_state names no colonist), BLIND_LOG (the journal read fails); DRAG_REFUSED (the
drag lays nothing) is one UNMEASURED staging row.
The fake proves the scene's logic, never the game; the live half is
`python.exe src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene scene_drawbridge_shores --out <json>`.
    python3 selftest_drawbridge_shores_scene.py [path/to/concept_scenes.py]
"""
import importlib.util
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'concept_scenes.py'
spec = importlib.util.spec_from_file_location('concept_scenes_under_test', SRC)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)

DP = 'RimMandrake.FlowWorks.Pits.RM_DrawbridgeProofs'
DS = 'RimMandrake.FlowWorks.Pits.RM_DrawbridgeSettings'
LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')
RECT = re.compile(r'^(-?\d+),(-?\d+),(\d+),(\d+)$')
OP_RECT = re.compile(r'^(\w+):(-?\d+),(-?\d+),(\d+),(\d+)$')
OP = re.compile(r'^(\w+):(-?\d+),(-?\d+)$')
XZ = re.compile(r'^(-?\d+),(-?\d+)$')
DEEP, FULL = 8, 300          # the scene's trench (4 m); a raised leaf's progress (any non-zero full answers alike)
DIR = 'Things/Building/FlowWorks/Drawbridge/'
SB = 'RimMandrake/FlowWorks/SuspensionBridge/'


def cells_of(rect):
    x, z, w, h = rect
    return [(x + i, z + j) for i in range(w) for j in range(h)]


def rects_of(s):
    out = []
    for part in s.split(';'):
        m = RECT.match(part.strip())
        if not m:
            return None
        out.append(tuple(int(v) for v in m.groups()))
    return out


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        self.contract, self.shots = [], []
        self.terrain, self.dug, self.dl, self.walls = {}, {}, {}, set()
        self.bridges, self.pawns, self.seq, self.npawn = {}, {}, 100, 0
        self.settings = {(DS, 'cleanShores'): 'True'}

    def bad(self, why):
        self.contract.append(why)
        return {'success': False, 'message': why}

    def ticks(self, n):
        return {'success': True}

    def probe_of(self, *a, **k):
        return self.bad('the scene asked HoseProbe')

    def bridge_on(self, cell):
        return next((b for b in self.bridges.values() if cell in b['squares']), None)

    # ---- the bridge
    def call(self, tool, _answer=False, **kw):
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if key not in self.settings:
                return self.bad('no setting %s' % (key,))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings[key]}
        if tool == 'jawa/destroy_batch':
            r = rects_of(kw.get('rects', ''))
            return {'success': True, 'destroyed': 0} if r else self.bad('destroy_batch rects %r' % kw.get('rects'))
        if tool in ('jawa/set_terrain_batch', 'jawa/set_roof_batch'):
            for op in kw.get('ops', '').split(';'):
                m = OP_RECT.match(op)
                if not m:
                    return self.bad('%s op %r' % (tool, op))
                if tool == 'jawa/set_terrain_batch':
                    for c in cells_of(tuple(int(v) for v in m.groups()[1:])):
                        self.terrain[c] = m.group(1)
            return {'success': True}
        if tool == 'jawa/get_terrain_batch':
            r = rects_of(kw.get('rects', ''))
            if not r:
                return self.bad('get_terrain_batch rects %r' % kw.get('rects'))
            return {'success': True, 'ops': ';'.join('%s:%d,%d,1,1' % (self.terrain.get(c, 'Soil'), c[0], c[1])
                                                     for q in r for c in cells_of(q))}
        if tool == 'jawa/flowworks_excavation_drive':
            if kw.get('setBodyWaterM') != -1:
                return self.bad('the trench was given water %r' % kw.get('setBodyWaterM'))
            c = (kw['x'], kw['z'])
            self.dug[c] = self.dug.get(c, 0) + kw['deepenLevels']
            self.dl.setdefault(c, 0)
            return {'success': True}
        if tool == 'jawa/flowworks_excavation_rect':
            r = cells_of((kw['x'], kw['z'], kw['w'], kw['h']))
            return {'success': True, 'rows': [{'x': c[0], 'z': c[1], 'dl': self.dl[c]} for c in r if c in self.dug]}
        if tool == 'jawa/spawn_batch':
            if kw.get('stuff') != 'BlocksGranite':
                return self.bad('walls of %r' % kw.get('stuff'))
            for op in kw.get('ops', '').split(';'):
                m = OP.match(op)
                if not m or m.group(1) != 'Wall':
                    return self.bad('spawn_batch op %r' % op)
                c = (int(m.group(2)), int(m.group(3)))
                if c in self.dug:
                    return self.bad('a wall in the trench at %s' % (c,))
                self.walls.add(c)
            return {'success': True}
        if tool == 'jawa/static_call':
            if kw.get('type') != DP:
                return self.bad('static_call type %r' % kw.get('type'))
            return {'success': True, 'result': getattr(self, 'p_' + kw['method'])(kw.get('args', ''))}
        if tool == 'jawa/spawn_pawn':
            c = (kw['x'], kw['z'])
            if kw.get('faction') != 'player' or c in self.walls or c in self.dug or self.bridge_on(c):
                return self.bad('colonist spawned at %s (%s)' % (c, kw.get('faction')))
            self.npawn += 1
            pid = 'Human%d' % self.npawn
            self.pawns[pid] = c
            return {'success': True, 'pawns': [{'id': pid}]}
        if tool == 'jawa/pawn_force_incapacitate':
            pid = kw.get('pawn')
            if kw.get('action') != 'vanish' or pid not in self.pawns:
                return self.bad('unexpected pawn reset %r' % kw)
            del self.pawns[pid]
            return {'success': True}
        if tool == 'jawa/order_pawn':
            pid, to = kw['pawnId'], (kw['x'], kw['z'])
            at = self.pawns.get(pid)
            if at is None or not kw.get('draft'):
                return self.bad('order_pawn %s' % kw)
            b = next((b for b in self.bridges.values() if b['z'] == at[1] == to[1] and at[0] < b['x0'] < to[0]), None)
            if b is None:
                return self.bad('the order to %s crosses no bridge from %s' % (to, at))
            go = self.fault != 'STUCK' and (b['progress'] == 0 or self.fault == 'CROSS')
            if go:
                self.pawns[pid] = to
            return {'success': False, 'pawns': [{'id': pid, 'reachable': go}]}
        if tool == 'jawa/site_state':
            if self.fault == 'LOST_PAWN':
                return {'success': True, 'pawns': []}
            return {'success': True, 'pawns': [{'id': k, 'x': v[0], 'z': v[1]} for k, v in self.pawns.items()]}
        if tool == 'rimworld/screenshot_cell_rect':
            self.shots.append((kw['fileName'], (kw['x'], kw['z'], kw['width'], kw['height'])))
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            if self.fault == 'BLIND_LOG':
                return {'success': False, 'error': 'journal unavailable'}
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'base'}]
            if self.fault == 'ERROR_LINE' and self.bridges and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception drawing drawbridge shore'})
            return {'success': True, 'logs': [x for x in logs if x['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'rimworld/jump_camera_to_cell':     # concept_scenes._Stage puts the camera on the site (test_camera.py)
            return {'success': True}
        return self.bad('unmodelled tool %s' % tool)

    # ---- RM_DrawbridgeProofs, in its own grammar
    def p_ProofOneDrag(self, arg):
        a = arg.split(';')
        s, e = XZ.match(a[0]), XZ.match(a[1])
        if not (s and e and a[2] in ('timber', 'steel')):
            return 'REFUSED: arg must be x1,z1;x2,z2;timber|steel[;other][;<Look>] on the current map'
        look = a[3] if len(a) > 3 else None
        if look is not None and look not in LOOKS:
            return self.bad('drag look %r' % look) and 'REFUSED'
        (x0, z0), (x1, z1) = (int(v) for v in s.groups()), (int(v) for v in e.groups())
        if self.fault == 'DRAG_REFUSED' or x1 - x0 < 2 or z1 != z0 - 1:
            return 'ONEDRAG ok=False leaves=0 hinges=- hingeAt=- winches=0 linked=0 winchAt=- gates=0 reason=refused'
        leaf = [(x, z) for x in range(x0 + 1, x1) for z in (z0, z1)]
        if any(self.dug.get(c, 0) < DEEP for c in leaf):
            return self.bad('a leaf square over undug ground %s' % leaf) and 'REFUSED'
        squares = set(leaf) | {(x0, z0), (x0, z1), (x1, z0), (x1, z1), (x0 - 1, z0), (x0 - 1, z1)}
        if squares & self.walls or any(self.bridge_on(c) for c in squares) or any(c in squares for c in self.pawns.values()):
            return self.bad('the bridge meets a wall, a bridge or a colonist at %s' % (x0, z0)) and 'REFUSED'
        self.bridges[(x0, z0)] = {'mat': a[2], 'look': look if a[2] == 'steel' else None, 'picked': look, 'x0': x0, 'z': z0,
                                  'squares': squares, 'deck': (x0 + 1, z0), 'progress': 0, 'winch': self.fault != 'NO_WINCH'}
        if self.fault == 'FLOOR':
            self.terrain[(x1, z0)] = 'Soil'
        return ('ONEDRAG ok=True leaves=1 hinges=A hingeAt=%d,%d winches=1 linked=1 winchAt=%d,%d gates=2 firstAt=%d,%d '
                'reason=-' % (x0, z0, x0 - 2, z0 + 1, x0, z0))

    def leaf_at(self, arg):
        m = XZ.match(arg)
        c = m and (int(m.group(1)), int(m.group(2)))
        return next((b for b in self.bridges.values() if b['deck'] == c), None)

    def p_ProofDevSet(self, arg):
        a = arg.split(';')
        b = self.leaf_at(a[0])
        if b is None or a[1:] not in (['raise', 'instant'], ['lower', 'instant']):
            return 'REFUSED: not a drawbridge leaf square'
        b['progress'] = FULL if a[1] == 'raise' else 0
        if self.fault == 'WET' and a[1] == 'lower':
            self.dl[sorted(self.dug)[0]] = 3
        return 'DEVSET target=%s progress=%d' % ('raised' if b['progress'] else 'lowered', b['progress'])

    def p_ProofLeaf(self, arg):
        b = self.leaf_at(arg)
        if b is None:
            return 'LEAF none'
        return ('LEAF leaf=1/1 progress=%d full=%d target=%s raised=%d/2 frozen=False winch=%s powered=False hold=False '
                'auto=False pending=none tip=False hinge=A version=2' % (b['progress'], FULL, 'raised' if b['progress'] else
                                                                         'lowered', 4 if b['progress'] else 0, b['winch']))

    def p_ProofArt(self, arg):
        b = self.leaf_at(arg)
        if b is None or self.fault == 'NO_ART':
            return 'DRAWART none'
        mat = 'Steel' if b['mat'] == 'steel' else 'Timber'
        L = b['look']
        if self.fault == 'TIMBER_LOOK' and mat == 'Timber':
            L = 'Modern'
        own = '_' + L if L else ''
        frame = DIR + ('RM_DrawbridgeGate_Open_%s' % L if L else 'RM_DrawbridgeFrame_' + mat)
        if self.fault == 'MATERIAL' and L == 'Industrial':
            frame = DIR + 'RM_DrawbridgeFrame_' + mat
        moor = SB + ('%s/' % L if L else '') + 'RM_SuspensionAnchor_Timber_north'
        if self.fault == 'MISSING' and L == 'Futuristic':
            moor = 'missing:' + moor
        winch = (DIR + 'RM_DrawbridgeWinch_%s%s' % ('Timber' if L == 'Scrapper' else mat, own)) if b['winch'] else '-'
        pad = self.fault == 'PAD'
        return ('DRAWART tier=%s look=%s picked=%s clean=True pad=%s footing=False ink=False gatePanel=False '
                'leaf=%sRM_DrawbridgeLeafUp_%s%s_Face winch=%s frame=%s edge=%s_east moor=%s'
                % (mat, L or '-', b['picked'] or '-', pad, DIR, mat, own, winch, frame, frame, moor))


def run(fault=None):
    f = Fake(fault)
    res = {'calls': [], 'rows': [], 'scene': 'scene_drawbridge_shores'}
    try:
        out = C.scene_drawbridge_shores(f, lambda: None, lambda: None, res)
    except Exception as e:                        # noqa: BLE001
        return {'error': repr(e)[:300], 'rows': {}}, f
    return {'rows': {r['id']: r['status'] for r in out['rows']}, 'detail': {r['id']: r['detail'] for r in out['rows']}}, f


LOOK_ROWS = ('DS_timber_draws_one_look',) + tuple('DS_steel_%s_draws_its_look' % L for L in LOOKS)
ROWS = ('DS_lowered_lets_pawn_cross', 'DS_raised_refuses_pawn', 'DS_shores_clean') + LOOK_ROWS + \
    ('DS_shore_floor_kept', 'DS_no_liquid_made_or_lost', 'DS_no_new_error_line')
PLANTS = {'PAD': 'DS_shores_clean', 'TIMBER_LOOK': 'DS_timber_draws_one_look',
          'MATERIAL': 'DS_steel_Industrial_draws_its_look', 'MISSING': 'DS_steel_Futuristic_draws_its_look',
          'CROSS': 'DS_raised_refuses_pawn', 'STUCK': 'DS_lowered_lets_pawn_cross', 'FLOOR': 'DS_shore_floor_kept',
          'WET': 'DS_no_liquid_made_or_lost', 'ERROR_LINE': 'DS_no_new_error_line'}
# with no colonist crossing a lowered leaf, a refusal while raised says nothing: that row may only read UNMEASURED
DEPENDS = {'STUCK': {'DS_raised_refuses_pawn': 'UNMEASURED'}}
VACUOUS = {'NO_ART': ['DS_shores_clean'] + list(LOOK_ROWS), 'NO_WINCH': list(LOOK_ROWS),
           'LOST_PAWN': ['DS_lowered_lets_pawn_cross', 'DS_raised_refuses_pawn'], 'BLIND_LOG': ['DS_no_new_error_line']}
FAILS = []


def check(ok, what):
    print('%s  %s' % ('ok  ' if ok else 'FAIL', what))
    if not ok:
        FAILS.append(what)


def main():
    healthy, f = run()
    check(not f.contract, 'every staging call keeps its tool contract %s' % f.contract[:3])
    passed = sum(1 for r in ROWS if healthy['rows'].get(r) == 'PASS')
    check(passed == len(ROWS) and set(healthy['rows']) == set(ROWS),
          'healthy plot: %d of %d rows PASS (limit all) %s' % (passed, len(ROWS), healthy.get('error') or
                                                               {k: v for k, v in healthy['rows'].items() if v != 'PASS'}))
    check(len(f.bridges) == 1 + len(LOOKS) and sorted(b['look'] or '-' for b in f.bridges.values()) == sorted(LOOKS + ('-',)),
          'one timber and one steel bridge in each look laid: %d bridges %s' % (len(f.bridges),
                                                                              sorted(b['look'] or '-' for b in f.bridges.values())))
    unshot = []
    for b in f.bridges.values():
        for state in ('lowered', 'raised'):
            name = 'scene_drawbridge_shores_%s_%s' % (state, 'timber' if b['look'] is None else 'steel_' + b['look'].lower())
            rect = next((r for n, r in f.shots if n == name), None)
            if rect is None or not all(c in cells_of(rect) for c in b['squares']):
                unshot.append(name)
    check(not unshot, 'each bridge captured whole lowered and raised: %d shots, uncovered %s' % (len(f.shots), unshot))
    for plant, rid in sorted(PLANTS.items()):
        got, planted = run(plant)
        if plant == "CROSS":
            check(not planted.contract, "CROSS stages both crossings from their banks: %s" % planted.contract)
        others = [k for k, v in got['rows'].items() if k != rid and v != DEPENDS.get(plant, {}).get(k, 'PASS')]
        check(got['rows'].get(rid) == 'FAIL' and not others,
              'planted %s turns %s FAIL (got %s), every other row PASS or its dependent UNMEASURED (not: %s %s)'
              % (plant, rid, got['rows'].get(rid), others, got.get('error') or ''))
    for world, rids in sorted(VACUOUS.items()):
        got, _ = run(world)
        wrong = {r: got['rows'].get(r) for r in rids if got['rows'].get(r) != 'UNMEASURED'}
        check(rids and not wrong, '%s: %d row(s) read UNMEASURED, none PASS (wrong: %s %s)'
              % (world, len(rids), wrong, got.get('error') or ''))
    got, _ = run('DRAG_REFUSED')
    check(got['rows'] == {'scene_drawbridge_shores_staging': 'UNMEASURED'},
          'DRAG_REFUSED: one UNMEASURED staging row and nothing else (got %s)' % got['rows'])
    n = 4 + len(PLANTS) + len(VACUOUS)
    print('selftest_drawbridge_shores_scene: %d checks over %d worlds: %s'
          % (n, 2 + len(PLANTS) + len(VACUOUS), 'ok' if not FAILS else 'FAIL (%d)' % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
