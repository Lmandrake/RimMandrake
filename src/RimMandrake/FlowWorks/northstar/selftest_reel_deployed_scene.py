#!/usr/bin/env python3
"""Offline half of sc_reel_deployed (FlowWorks 0.2.0 bar deployed_reel_hides_feed): scene_reel_deployed against a fake map
that holds each staging call to its bridge tool's contract (build_batch ops, HoseProbe place:/lay:/census/joints/tank:,
the camera framed before "joints" reads a drawn pose) and answers the way the shipped HoseProbe / HoseJointProbe do.
Planted faults, each must turn its row FAIL (never PASS, never UNMEASURED):
  MODERN_FEED_SHOWS (walk 5: the Modern reel's feed_under_reel row not ok), NOZZLE_OFF (the Industrial reel_end row not ok),
  STORED (the Scrapper reel draws its stored picture), TANK_FILLS (liquid made), ERROR_LINE (a new error in the journal).
Vacuous worlds must read UNMEASURED, never PASS: NO_JOINTS (the probe lists no rows), NOT_FRAMED (no drawn pose: reel_end
and pose rows ok null), BLIND_LOG (the journal read fails), NO_CENSUS (no hose listed).
The fake proves the scene's logic, never the game; the live half is
`python.exe src/RimMandrake/FlowWorks/northstar/concept_scenes.py --scene scene_reel_deployed --out <json>`.
    python3 selftest_reel_deployed_scene.py [path/to/concept_scenes.py]
"""
import importlib.util
from pathlib import Path
import re
import sys
import time as _time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'concept_scenes.py'
spec = importlib.util.spec_from_file_location('concept_scenes_under_test', SRC)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
import validation_core as V  # noqa: E402


class _NoSleep:                      # the scene waits 2 s wall-clock for a draw frame; the fake draws at once
    def __getattr__(self, k):
        return getattr(_time, k)

    @staticmethod
    def sleep(_s):
        return None


C.time = _NoSleep()

HPROBE = 'RimMandrake.FlowWorks.Hose.HoseProbe'
HS = 'RimMandrake.FlowWorks.Hose.RM_HoseSettings'
SIZE = {'RM_LiquidTank': (2, 2), 'RM_UniversalPipe': (1, 1)}
OP = re.compile(r'^(\w+):(-?\d+),(-?\d+)$')
OP_RECT = re.compile(r'^(\w+):(-?\d+),(-?\d+),(\d+),(\d+)$')
RECT = re.compile(r'^(-?\d+),(-?\d+),(\d+),(\d+)$')
PLACE = re.compile(r'^place:RM_HoseReel:(\w+):(-?\d+),(-?\d+):([0-3]):god$')
LAY = re.compile(r'^lay:(-?\d+),(-?\d+),(-?\d+),(-?\d+)$')
LOOKS = ('Scrapper', 'Industrial', 'Modern', 'Futuristic')


def n4(c):
    return [(c[0] + 1, c[1]), (c[0] - 1, c[1]), (c[0], c[1] + 1), (c[0], c[1] - 1)]


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        self.b, self.reels, self.contract = {}, {}, []
        self.framed, self.laid_any, self.seq = None, False, 100
        self.settings = {(HS, 'reelFeedHidesUnderArt'): 'True'}

    def bad(self, why):
        self.contract.append(why)
        return {'success': False, 'message': why}

    def at(self, cell):
        return next((k for k, b in self.b.items() if cell in b['cells']), None)

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool == 'jawa/build_batch':
            if kw.get('faction') != 'player':
                return self.bad('build_batch faction %r' % kw.get('faction'))
            out = 0
            for op in kw['ops'].split(';'):
                m = OP.match(op)
                if not m or m.group(1) not in SIZE:
                    return self.bad('build_batch op %r' % op)
                d, x, z = m.group(1), int(m.group(2)), int(m.group(3))
                w, h = SIZE[d]
                cells = [(x + i, z + j) for i in range(w) for j in range(h)]
                if any(self.at(c) for c in cells):
                    continue
                self.b['%s%d' % (d, len(self.b))] = {'def': d, 'cells': cells, 'pos': (x, z)}
                out += 1
            return {'success': True, 'placed': out, 'survived': out}
        if tool in ('jawa/set_terrain_batch', 'jawa/set_roof_batch'):
            return {'success': True} if all(OP_RECT.match(op) for op in kw['ops'].split(';')) else self.bad('%s ops' % tool)
        if tool == 'jawa/destroy_batch':
            return {'success': True} if RECT.match(kw.get('rects', '')) else self.bad('destroy rects %r' % kw.get('rects'))
        if tool == 'jawa/clear_ui':
            return {'success': True}
        if tool == 'rimworld/frame_cell_rect':
            if not all(isinstance(kw.get(k), int) for k in ('x', 'z', 'width', 'height')):
                return self.bad('frame_cell_rect args %r' % kw)
            if self.fault != 'NOT_FRAMED':
                self.framed = (kw['x'], kw['z'], kw['width'], kw['height'])
            return {'success': True}
        if tool == 'rimworld/screenshot_cell_rect':
            self.framed = None if self.fault == 'NOT_FRAMED' else (kw['x'], kw['z'], kw['width'], kw['height'])
            return {'success': True}
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if key not in self.settings:
                return self.bad('no setting %s' % (key,))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings[key]}
        if tool == 'rimbridge/list_logs':
            if self.fault == 'BLIND_LOG':
                return {'success': False, 'error': 'journal unavailable'}
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'base'}]
            if self.fault == 'ERROR_LINE' and self.laid_any and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception drawing reel feed'})
            return {'success': True, 'logs': [x for x in logs if x['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'rimworld/jump_camera_to_cell':     # concept_scenes._Stage puts the camera on the site (test_camera.py)
            return {'success': True}
        return self.bad('unmodelled tool %s' % tool)

    # ---- HoseProbe
    def drawn(self, corner):
        f = self.framed
        return bool(f) and all(f[0] <= corner[0] + i < f[0] + f[2] and f[1] <= corner[1] + j < f[1] + f[3]
                               for i in (0, 1) for j in (0, 1))

    def joints(self):
        rows = []
        if self.fault == 'NO_JOINTS':
            return rows
        for (look, pos, rot, corner), r in self.reels.items():
            base = {'reel': r['id'], 'at': list(pos), 'rot': rot, 'look': look, 'gap': 0.0, 'where': [0, 0], 'note': ''}
            fp = [c for c in n4(corner) + n4((corner[0] + 1, corner[1] + 1)) if self.at(c) and
                  self.b[self.at(c)]['def'] == 'RM_UniversalPipe']
            if not fp:
                continue
            rows.append(dict(base, kind='feed_port_end', ok=True))
            hidden = not (self.fault == 'MODERN_FEED_SHOWS' and look == 'Modern') and \
                self.settings[(HS, 'reelFeedHidesUnderArt')] == 'True'
            rows.append(dict(base, kind='feed_under_reel', ok=hidden, gap=0.0 if hidden else 0.69))
            if self.fault == 'SHARED_NOZZLE' and look == 'Modern':
                rows.append(dict(base, kind='feed_nozzle_shared', ok=False))
            if r['laid']:
                d = self.drawn(corner)
                rows.append(dict(base, kind='pose', ok=True if d else None))
                ok = not (self.fault == 'NOZZLE_OFF' and look == 'Industrial')
                rows.append(dict(base, kind='reel_end', ok=(ok if d else None), gap=0.0 if ok else 0.8))
        return rows

    def probe_of(self, typ, cmd, wait_s=20.0, poll_s=0.3, answer=False):
        if typ != HPROBE:
            return self.bad('probe type %s' % typ)
        m = PLACE.match(cmd)
        if m:
            look, pos, rot = m.group(1), (int(m.group(2)), int(m.group(3))), int(m.group(4))
            if look not in LOOKS:
                return self.bad('place look %r' % look)
            sx, sz = V.REEL_POS_SHIFT[rot]
            corner = (pos[0] - sx, pos[1] - sz)
            cells = [(corner[0] + i, corner[1] + j) for i in (0, 1) for j in (0, 1)]
            if any(self.at(c) for c in cells):
                return {'success': False, 'error': 'occupied'}
            self.b['reel%s' % look] = {'def': 'RM_HoseReel', 'cells': cells, 'pos': pos}
            self.reels[(look, pos, rot, corner)] = {'id': 900 + len(self.reels), 'laid': False}
            return {'success': True, 'godMode': True, 'designatorStyle': look,
                    'made': {'rawStyle': 'RM_HoseReel_' + look, 'look': look, 'kind': 'building'}}
        m = LAY.match(cmd)
        if m:
            c, end = (int(m.group(1)), int(m.group(2))), (int(m.group(3)), int(m.group(4)))
            hit = [k for k in self.reels if k[3] == c]
            if not hit:
                return self.bad('lay with no reel footprint at %s' % (c,))
            if not any(self.at(q) and self.b[self.at(q)]['def'] == 'RM_LiquidTank' for q in n4(end)):
                return self.bad('lay end %s touches no tank' % (end,))
            self.reels[hit[0]]['laid'] = True
            self.laid_any = True
            return {'success': True, 'cmd': cmd, 'layOk': True, 'reason': None}
        if cmd == 'census':
            if self.fault == 'NO_CENSUS':
                return {'success': True, 'hoses': []}
            return {'success': True, 'hoses': [
                {'id': r['id'], 'reel': list(k[1]), 'laid': r['laid'], 'layOk': r['laid'], 'look': k[0],
                 'reelState': 'stored' if (self.fault == 'STORED' and k[0] == 'Scrapper') or not r['laid'] else 'deployed'}
                for k, r in self.reels.items()]}
        if cmd == 'joints':
            rows = self.joints()
            return {'success': True, 'reels': len(self.reels), 'joints': rows, 'tolerance': 0.05}
        m = re.match(r'^tank:(-?\d+),(-?\d+)$', cmd)
        if m:
            k = self.at((int(m.group(1)), int(m.group(2))))
            if not k or self.b[k]['def'] != 'RM_LiquidTank':
                return {'success': False, 'error': 'no tank there'}
            return {'success': True, 'units': 500 if self.fault == 'TANK_FILLS' and self.laid_any else 0}
        return self.bad('probe verb %r' % cmd)


def run(fault=None):
    f = Fake(fault)
    res = {'calls': [], 'rows': [], 'scene': 'scene_reel_deployed'}
    try:
        out = C.scene_reel_deployed(f, lambda: None, lambda: None, res)
    except Exception as e:                        # noqa: BLE001
        return {'error': repr(e)[:300], 'rows': {}}, f
    return {'rows': {r['id']: r['status'] for r in out['rows']}, 'detail': {r['id']: r['detail'] for r in out['rows']}}, f


ROWS = tuple('RD_%s_%s' % (look, w) for look in LOOKS
             for w in ('deployed_to_outlet', 'pipe_is_the_port', 'feed_hidden_under_base', 'hose_leaves_at_nozzle')) + \
    ('RD_no_liquid_made_or_lost', 'RD_no_new_error_line')
PLANTS = {'MODERN_FEED_SHOWS': 'RD_Modern_feed_hidden_under_base', 'NOZZLE_OFF': 'RD_Industrial_hose_leaves_at_nozzle',
          'STORED': 'RD_Scrapper_deployed_to_outlet', 'TANK_FILLS': 'RD_no_liquid_made_or_lost',
          'SHARED_NOZZLE': 'RD_Modern_feed_hidden_under_base', 'ERROR_LINE': 'RD_no_new_error_line'}
VACUOUS = {'NO_JOINTS': [r for r in ROWS if r.startswith('RD_') and not r.endswith('deployed_to_outlet')
                         and 'no_' not in r],
           'NOT_FRAMED': [r for r in ROWS if r.endswith('hose_leaves_at_nozzle')],
           'BLIND_LOG': ['RD_no_new_error_line'],
           'NO_CENSUS': [r for r in ROWS if r.endswith('deployed_to_outlet')]}
# a reel that does not draw deployed has no deployed nozzle to read: its nozzle row may only read UNMEASURED, never PASS
DEPENDS = {'STORED': {'RD_Scrapper_hose_leaves_at_nozzle': 'UNMEASURED'}}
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
    for plant, rid in sorted(PLANTS.items()):
        got, _ = run(plant)
        others = [k for k, v in got['rows'].items() if k != rid and v != DEPENDS.get(plant, {}).get(k, 'PASS')]
        check(got['rows'].get(rid) == 'FAIL' and not others,
              'planted %s turns %s FAIL (got %s), every other row PASS or its dependent UNMEASURED (not: %s)' % (plant, rid, got['rows'].get(rid), others))
    for world, rids in sorted(VACUOUS.items()):
        got, _ = run(world)
        wrong = {r: got['rows'].get(r) for r in rids if got['rows'].get(r) != 'UNMEASURED'}
        check(rids and not wrong, '%s: %d row(s) read UNMEASURED, none PASS (wrong: %s %s)'
              % (world, len(rids), wrong, got.get('error') or ''))
    print('selftest_reel_deployed_scene: %d checks over %d worlds: %s'
          % (1 + 1 + len(PLANTS) + len(VACUOUS), 1 + len(PLANTS) + len(VACUOUS), 'ok' if not FAILS else 'FAIL (%d)' % len(FAILS)))
    return 1 if FAILS else 0


if __name__ == '__main__':
    sys.exit(main())
