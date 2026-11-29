#!/usr/bin/env python3
"""Offline half of sc_one_network (RIMMANDRAKE_MEASURE_FLOWWORKS_ONE_NETWORK_LITRES_LIVE): concept_scenes.scene_one_network
against a fake game that conserves litres the way the mod promises:
  - a pump that is on and powered (120 ticks after its battery is charged) moves one level (10,000 dL, or what the channel
    holds) from its channel into tank A every 250 ticks, through the pipe; `moved` counts each move, lastMovedUnits is its size;
  - a tank on Job Empty sends 20,000 dL every 200 ticks through a LAID hose to tank B; the hose first fills itself
    (heldUnits, up to 1,500 dL) from what left tank A; a dropped hose carries nothing.
Planted faults, each must turn its row FAIL (never PASS, never UNMEASURED): PIPE_LEAK (tank A gains less than the pump
moved), HOSE_LEAK (tank B gains less than tank A lost, less the hose's fill), the scene_plants plant one_network_hose_laid
(the hose stays laid; ONE_dropped_hose_moves_nothing). A vacuous world must read UNMEASURED: a pump that never powers.
The fake proves the scene's logic, never the game; the live half is
`python.exe src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene scene_one_network --out <json>`.
    python3 selftest_one_network_scene.py
"""
import importlib.util
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
spec = importlib.util.spec_from_file_location('concept_scenes_under_test', HERE / 'concept_scenes.py')
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
import scene_plants as SP  # noqa: E402

OP = re.compile(r'^(\w+):(-?\d+),(-?\d+)(?:,([0-3]))?$')
WATER = 'RM_Liquid_FreshWater'


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        self.t = 1000
        self.b = {}                      # (def, pos) -> built tick
        self.tanks = {}                  # pos -> units
        self.channel = 0                 # dL in the dug channel
        self.charged_t = None
        self.pump_on = True
        self.moved = self.last = 0
        self.hose = None                 # {'reel': pos, 'carry': 'Laid'|'Dropped', 'held': int, 'id': 7}
        self.job = 'Store'
        self.clicked = None

    def powered(self):
        return self.fault != 'no_power' and self.charged_t is not None and self.t - self.charged_t >= 120

    def pos(self, d):
        return next((p for (dd, p) in self.b if dd == d), None)

    def ticks(self, n):
        for _ in range(n):
            self.t += 1
            a, bt = self.pos('RM_LiquidTank_A'), self.pos('RM_LiquidTank_B')
            if self.t % 250 == 0 and self.pump_on and self.powered() and self.channel > 0 and a in self.tanks:
                amt = min(10000, self.channel)
                self.channel -= amt
                self.tanks[a] += amt - (100 if self.fault == 'PIPE_LEAK' else 0)
                self.moved += 1
                self.last = amt
            h = self.hose
            if self.t % 200 == 0 and self.job == 'Empty' and h and h['carry'] == 'Laid' and bt in self.tanks and self.tanks[a] > 0:
                amt = min(20000, self.tanks[a])
                fill = min(1500 - h['held'], amt)
                self.tanks[a] -= amt
                h['held'] += fill
                self.tanks[bt] += amt - fill - (50 if self.fault == 'HOSE_LEAK' else 0)
        return {'success': True}

    def probe_of(self, typ, cmd, *a):
        verb, _, rest = cmd.partition(':')
        arg, _, val = rest.partition('=')
        cell = tuple(int(v) for v in arg.split(',')[:2]) if arg else None
        if verb == 'pump':
            return {'success': True, 'powered': self.powered() and self.pump_on, 'moved': self.moved,
                    'lastMovedUnits': self.last, 'tick': self.t}
        if verb == 'tank':
            return {'success': True, 'units': self.tanks[cell], 'liquid': WATER if self.tanks[cell] else None} \
                if cell in self.tanks else {'success': False}
        if verb == 'flick':
            self.pump_on = val == 'on'
            return {'success': True, 'on': self.pump_on}
        if verb == 'filltank':
            liq, units = val.split(',')
            self.tanks[cell] = int(units)
            return {'success': True, 'units': int(units), 'liquid': liq}
        if verb == 'lay':
            xs = [int(v) for v in arg.split(',')]
            reel = self.pos('RM_HoseReel')
            if reel is None:
                return {'success': False}
            self.hose = {'reel': reel, 'carry': 'Laid', 'held': 0, 'id': 7, 'end': (xs[2], xs[3])}
            return {'success': True, 'layOk': True}
        if verb == 'settrail':
            if self.hose:
                self.hose['carry'] = 'Dropped' if val.startswith('dropped') else 'Laid'
            return {'success': True, 'carry': self.hose and self.hose['carry']}
        if verb == 'census':
            h = self.hose
            return {'success': True, 'tick': self.t, 'hoses': [] if not h else [
                {'id': h['id'], 'reel': list(h['reel']), 'carry': h['carry'],
                 'netLink': h['carry'] == 'Laid' and self.job == 'Empty'}]}
        return {'success': False, 'error': 'fake: unknown verb ' + verb}

    def call(self, tool, _answer=False, **kw):
        if tool == 'jawa/build_batch':
            n = 0
            for op in kw['ops'].split(';'):
                m = OP.match(op)
                d, p = m.group(1), (int(m.group(2)), int(m.group(3)))
                if d == 'RM_LiquidTank':
                    d = 'RM_LiquidTank_B' if self.pos('RM_LiquidTank_A') else 'RM_LiquidTank_A'
                    self.tanks[p] = 0
                self.b[(d, p)] = self.t
                n += 1
            return {'success': True, 'survived': n}
        if tool == 'jawa/flowworks_excavation_drive':
            if kw.get('setBodyWaterM', -1) > 0:
                self.channel += int(10000 * kw['setBodyWaterM'])
            return {'success': True}
        if tool == 'jawa/flowworks_excavation_rect':
            return {'success': True, 'rows': []}
        if tool == 'jawa/list_things':
            return {'success': True, 'things': [{'id': 42}] if self.pos('Battery') else []}
        if tool == 'jawa/battery_set':
            self.charged_t = self.t
            return {'success': True}
        if tool == 'jawa/comp_read':
            return {'success': True, 'values': {'heldUnits': self.hose['held']}} if self.hose else {'success': False}
        if tool == 'rimworld/click_cell':
            self.clicked = (kw['x'], kw['z'])
            return {'success': True}
        if tool == 'rimworld/list_selected_gizmos':
            return {'gizmos': [{'label': 'Job: ' + self.job, 'gizmoId': 3}] if self.clicked else []}
        if tool == 'rimworld/execute_gizmo':
            self.job = {'Store': 'Fill', 'Fill': 'Empty', 'Empty': 'Store'}[self.job]
            return {'success': True}
        return {'success': True}


def run(fault=None, plants=()):
    B = Fake(fault)
    SP.PLANTS = frozenset(plants)
    try:
        out = C.scene_one_network(B, lambda: None, lambda: None, {'calls': []})
    finally:
        SP.PLANTS = frozenset()
    return {r['id']: r['status'] for r in out['rows']}, out


ROWS = ('ONE_pipe_pump_moved_equals_tank_gain', 'ONE_hose_tank_loss_equals_gain_plus_held', 'ONE_dropped_hose_moves_nothing')


def main():
    bad = []
    cases = [
        ('build', None, (), dict.fromkeys(ROWS, 'PASS')),
        ('PIPE_LEAK', 'PIPE_LEAK', (), {ROWS[0]: 'FAIL', ROWS[1]: 'PASS', ROWS[2]: 'PASS'}),
        ('HOSE_LEAK', 'HOSE_LEAK', (), {ROWS[0]: 'PASS', ROWS[1]: 'FAIL', ROWS[2]: 'PASS'}),
        ('plant one_network_hose_laid', None, ('one_network_hose_laid',), {ROWS[0]: 'PASS', ROWS[1]: 'PASS', ROWS[2]: 'FAIL'}),
        ('no_power', 'no_power', (), {ROWS[0]: 'UNMEASURED'}),
    ]
    for name, fault, plants, want in cases:
        got, out = run(fault, plants)
        sub = {k: got.get(k) for k in want}
        if sub != want:
            bad.append('%s: %s, want %s (rows %s)' % (name, sub, want, [(r['id'], r['status'], r['detail'][:160]) for r in out['rows']]))
        print('%-30s %s' % (name, 'ok' if sub == want else 'WRONG ' + str(sub)))
    if 'scene_one_network' not in C.STAGE3_SCENES:
        bad.append('scene_one_network is not in STAGE3_SCENES: --scene cannot run it')
    for b in bad:
        print('FAIL', b)
    print('selftest_one_network_scene: %s' % ('PASS' if not bad else 'FAIL (%d)' % len(bad)))
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
