#!/usr/bin/env python3
"""Offline half of sc_pipe_down_pit_wall (FlowWorks 0.2.0 bars pipe_follows_pit_floor_and_wall + buried_pipe_shows_and_exposes):
scene_pipe_down_pit_wall against a fake map that holds each staging call to its bridge tool's contract and models the
surface pipe run across a deepened pit + the buried pipe run that stays hidden at dug 0, exposes at dug >= 2, and keeps
carrying liquid after cuts.
Planted faults, each must turn its row FAIL (never PASS, never UNMEASURED):
  SURFACE_BREAKS  (deepening under the laid pipe splits Run A's net or stops tankA2 gaining)
  BURIED_STAYS_HIDDEN (cutting past the buried pipe leaves seen=False)
  BURIED_BREAKS   (cutting past the buried pipe breaks it or splits Run B's net)
  NEIGHBOUR_EXPOSES (cutting one square also exposes its un-dug buried neighbour)
  LIQUID_MADE     (tank gain exceeds pool drop)
  ERROR_LINE      (a new error line in Player.log)
Vacuous worlds must read UNMEASURED, never PASS:
  BLIND_NET (ProofNet returns REFUSED after cut), BLIND_BURIED (ProofBuried returns REFUSED after cut),
  BLIND_LOG (journal read fails).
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

SIZE = {'RM_LiquidTank': (2, 2), 'RM_UniversalPipe': (1, 1), 'RM_BuriedPipe': (1, 1), 'RM_LiquidPump': (1, 1), 'Battery': (1, 2)}
OP = re.compile(r'^(\w+):(-?\d+),(-?\d+)(?:,(\d+))?$')


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        self.pipes = set()
        self.dug = {}
        self.dl = {}
        self.tanks = {}
        self.pumps = {}
        self.batteries = {}
        self.buried = set()
        self.cut_done = {'A': False, 'B': False}
        self.settings = {(C.PWP_MACH_SET, 'buriedPipeEnabled'): 'True',
                         (C.PWP_MACH_SET, 'lineCrossingRulesEnabled'): 'True'}
        self.seq = 100
        self.shots = []
        self.contract = []

    def bad(self, why):
        self.contract.append(why)
        return {'success': False, 'message': why}

    def probe_of(self, typ, cmd, *_a):
        if cmd.startswith('tank:'):
            x, z = map(int, cmd[5:].split(','))
            t = self.tanks[(x, z)]
            return {'success': True, 'capacity': t['capacity'], 'units': t['units']}
        if cmd.startswith('pump:'):
            x, z = map(int, cmd[5:].split(','))
            p = next(v for v in self.pumps.values() if v['pos'] == (x, z))
            return {'success': True, 'powered': p['powered'], 'pourMode': p['pour']}
        if cmd.startswith('net:'):
            return {'success': True, 'lostUnits': 0, 'spilledUnits': 0}
        self.bad('unmodelled probe_of %s %s' % (typ, cmd))
        return {}

    def connected(self, start, end):
        # Both staged runs are straight, with pipe between the tank footprints.
        x, z = start
        return end[1] == z and all((px, z) in self.pipes for px in range(x + 2, end[0]))

    def ticks(self, n):
        if n >= C.PSG_CYCLE:
            cycles = n // C.PSG_CYCLE
            for key, p in self.pumps.items():
                if not p['powered'] or p['pour'] or not self.connected(p['tank1'], p['tank2']):
                    continue
                if self.fault == 'SURFACE_BREAKS' and key == 'A' and self.cut_done['A']:
                    continue
                if self.fault == 'BURIED_BREAKS' and key == 'B' and self.cut_done['B']:
                    continue
                take = cycles * C.PSG_LEVEL_DL
                t2 = self.tanks[p['tank2']]
                gain = take + (5000 if self.fault == 'LIQUID_MADE' and key == 'A' else 0)
                t2['units'] += gain
                # debit pool cells
                rem = take
                for c in p['pool']:
                    d = min(rem, self.dl.get(c, 0))
                    self.dl[c] = self.dl.get(c, 0) - d
                    rem -= d
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if key not in self.settings:
                return self.bad('no setting %s' % (key,))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings[key]}
        if tool == 'jawa/flowworks_excavation_drive':
            c = (int(kw['x']), int(kw['z']))
            dlv = int(kw.get('deepenLevels') or 0)
            if dlv:
                self.dug[c] = self.dug.get(c, 0) + dlv
                if c[1] == C.O[1] + 8 and self.dug[c] >= 4:
                    self.cut_done['A'] = True
                if c in self.buried and self.dug[c] >= 2:
                    self.cut_done['B'] = True
            if kw.get('setBodyWaterM') is not None and float(kw['setBodyWaterM']) >= 0:
                wm = float(kw['setBodyWaterM'])
                self.dl[c] = int(round(wm / 0.5 * C.PSG_LEVEL_DL))
            return {'success': True, 'depth': self.dug.get(c, 0)}
        if tool == 'jawa/flowworks_excavation_rect':
            x0, z0, w, h = int(kw['x']), int(kw['z']), int(kw['w']), int(kw['h'])
            rows = [{'x': x, 'z': z, 'dEff': self.dug.get((x, z), 0), 'dl': self.dl.get((x, z), 0),
                     'waterM': self.dl.get((x, z), 0) * 0.5 / C.PSG_LEVEL_DL}
                    for x in range(x0, x0 + w) for z in range(z0, z0 + h)]
            return {'success': True, 'rows': rows}
        if tool == 'jawa/build_batch':
            out = 0
            for op in kw['ops'].split(';'):
                m = OP.match(op)
                if not m or m.group(1) not in SIZE:
                    return self.bad('build_batch op %r' % op)
                d, x, z = m.group(1), int(m.group(2)), int(m.group(3))
                if d in ('RM_UniversalPipe', 'RM_BuriedPipe'):
                    self.pipes.add((x, z))
                if d == 'RM_BuriedPipe':
                    self.buried.add((x, z))
                if d == 'RM_LiquidTank':
                    self.tanks[(x, z)] = {'capacity': 200000, 'units': 0, 'mode': 'Store'}
                if d == 'Battery':
                    self.batteries[(x, z)] = {'id': 'Battery_%d_%d' % (x, z), 'pct': 0.0}
                if d == 'RM_LiquidPump':
                    key = 'A' if z == C.O[1] + 8 else 'B'
                    pool = [(px, pz) for px in range(x - 1, x + 2) for pz in range(z - 3, z)]
                    self.pumps[key] = {'pos': (x, z), 'powered': True, 'pour': True,
                                       'tank1': (x + 1, z), 'tank2': (x + 12, z), 'pool': pool}
                out += 1
            return {'success': True, 'placed': out, 'survived': out}
        if tool == 'jawa/list_things':
            defn = kw.get('defName')
            x, z = map(int, kw['rect'].split(',')[:2])
            if defn == 'Battery' and (x, z) in self.batteries:
                return {'success': True, 'things': [{'id': self.batteries[(x, z)]['id']}]}
            return {'success': True, 'things': []}
        if tool == 'jawa/battery_set':
            return {'success': True, 'storedEnergyPctAfter': 1.0}
        if tool == 'rimworld/screenshot_cell_rect':
            self.shots.append(kw)
            return {'success': True, 'path': kw.get('outputPath')}
        if tool == 'rimbridge/list_logs':
            if self.fault == 'BLIND_LOG':
                return {'success': False, 'error': 'journal unavailable'}
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'base'}]
            if self.fault == 'ERROR_LINE' and self.cut_done['B'] and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'NullReferenceException in RM_BuriedPipe'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call':
            typ, meth, args = kw['type'], kw['method'], kw.get('args', '')
            if typ == C.NSP and meth == 'ProofTank':
                parts = args.split(';')
                x, z = map(int, parts[0].split(','))
                t = self.tanks[(x, z)]
                t['mode'] = parts[1]
                if len(parts) >= 4:
                    t['units'] = int(parts[3])
                return {'success': True, 'result': 'TANK mode=%s effective=%s liquid=%s units=%d' % (t['mode'], t['mode'], C.FRESH, t['units'])}
            if typ == C.NSP and meth == 'ProofPump':
                parts = args.split(';')
                x, z = map(int, parts[0].split(','))
                p = next(v for v in self.pumps.values() if v['pos'] == (x, z))
                p['pour'] = (parts[1] != 'draw')
                return {'success': True, 'result': 'PUMP pour=%s' % p['pour']}
            if typ == C.PWP_LINE_PROOF and meth == 'ProofNet':
                a, b = args.split(';')
                x1, z1 = map(int, a.split(','))
                key = 'A' if z1 == C.O[1] + 8 else 'B'
                if self.fault == 'BLIND_NET' and self.cut_done[key]:
                    return {'success': True, 'result': 'REFUSED: no map'}
                same = self.connected((x1, z1), tuple(map(int, b.split(','))))
                if self.fault == 'SURFACE_BREAKS' and key == 'A' and self.cut_done['A']:
                    same = False
                if self.fault == 'BURIED_BREAKS' and key == 'B' and self.cut_done['B']:
                    same = False
                return {'success': True, 'result': 'NET same=%s a=1 b=1 spans=0 aerial=0 fitting=0' % same}
            if typ == C.PWP_BURIED_PROOF and meth == 'ProofBuried':
                x, z = map(int, args.split(','))
                if self.fault == 'BLIND_BURIED' and self.cut_done['B']:
                    return {'success': True, 'result': 'REFUSED: no map'}
                present = (x, z) in self.buried
                if self.fault == 'BURIED_BREAKS' and self.cut_done['B'] and self.dug.get((x, z), 0) >= 2:
                    present = False
                d = self.dug.get((x, z), 0)
                seen = (d >= 2)
                if self.fault == 'BURIED_STAYS_HIDDEN' and d >= 2:
                    seen = False
                if self.fault == 'NEIGHBOUR_EXPOSES' and self.cut_done['B'] and d == 0:
                    seen = True
                return {'success': True, 'result': 'BURIED present=%s dug=%d bury=2 seen=%s on=True' % (present, d, seen)}
            return self.bad('unmodelled static_call %s.%s(%s)' % (typ, meth, args))
        if tool == 'rimworld/jump_camera_to_cell':     # concept_scenes._Stage puts the camera on the site (test_camera.py)
            return {'success': True}
        return self.bad('unmodelled tool %s' % tool)


def run(fault=None):
    f = Fake(fault)
    res = {'calls': [], 'rows': [], 'scene': 'scene_pipe_down_pit_wall'}
    out = C.scene_pipe_down_pit_wall(f, lambda: None, lambda: None, res)
    by = {r['id']: r['status'] for r in out['rows']}
    return out['status'], by, f.contract, len(f.shots)


def main():
    fails = []

    def check(name, cond, detail=''):
        print('%s  %s %s' % ('ok  ' if cond else 'FAIL', name, '' if cond else detail))
        if not cond:
            fails.append(name)

    st, by, con, shots = run(None)
    check('clean fake PASSes every row with no contract fault and takes capture',
          st == 'PASS' and not con and shots >= 1 and all(v == 'PASS' for v in by.values()),
          (st, by, con, shots))

    planted = [
        ('SURFACE_BREAKS', 'PWP_surface_pipe_carries_after_cut', 'FAIL'),
        ('BURIED_STAYS_HIDDEN', 'PWP_buried_pipe_exposes_and_carries', 'FAIL'),
        ('BURIED_BREAKS', 'PWP_buried_pipe_exposes_and_carries', 'FAIL'),
        ('NEIGHBOUR_EXPOSES', 'PWP_buried_pipe_exposes_and_carries', 'FAIL'),
        ('LIQUID_MADE', 'PWP_no_liquid_made', 'FAIL'),
        ('ERROR_LINE', 'PWP_no_new_error_line', 'FAIL'),
        ('BLIND_NET', 'PWP_surface_pipe_carries_after_cut', 'UNMEASURED'),
        ('BLIND_BURIED', 'PWP_buried_pipe_exposes_and_carries', 'UNMEASURED'),
        ('BLIND_LOG', 'PWP_no_new_error_line', 'UNMEASURED'),
    ]
    for fault, rid, want in planted:
        st, by, con, _ = run(fault)
        check('fault %s -> %s=%s (overall FAIL)' % (fault, rid, want),
              st == 'FAIL' and not con and by.get(rid) == want, (st, by, con))

    print('selftest_pipe_down_pit_wall_scene: %s (%d/%d)' % ('PASS' if not fails else 'FAIL', 10 - len(fails), 10))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
