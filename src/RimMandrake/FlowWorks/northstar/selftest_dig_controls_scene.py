#!/usr/bin/env python3
"""Offline half of sc_dig_controls (FlowWorks 0.2.0 bar dig_fill_repair_in_one_place):
scene_dig_controls against a fake map that models ProofControl (orders, preview, order), terrain, pawn digging and logs.
Planted faults:
  SEPARATE_BUTTONS (Orders exposes legacy buttons instead of the one unified button)
  LABEL_DRIFT      (Orders button label drifts away from "Dig / Fill" in one mode)
  PREVIEW_DRIFT    (preview work differs from ordered work)
  SAND_ACCEPTED    (sand accepts a dig instead of refusing with its reason)
  SAND_NO_REASON   (sand is refused silently with no refusal reason)
  DIG_STALLS       (colonist never completes the timed cut)
  LIQUID_MADE      (spurious water appears on the dry plot)
  ERROR_LINE       (new error in Player.log)
Vacuous worlds (must read UNMEASURED, never PASS):
  BLIND_ORDERS, BLIND_LABELS, BLIND_PREVIEW, BLIND_EXCAVATION, BLIND_LOG.
"""
import importlib.util
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / 'concept_scenes.py'
spec = importlib.util.spec_from_file_location('concept_scenes_under_test', SRC)
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


class Fake:
    def __init__(self, fault=None):
        self.fault = fault
        self.settings = {(C.DC_FW_SET, k): 'True' for k in
                         ('unifiedDigControlsEnabled', 'digToDepthEnabled', 'fillInEnabled', 'sandMudSlidesBackEnabled')}
        self.sand = set()
        self.dug = {}
        self.dig_cell = None
        self.dig_ticks = 0
        self.mining = 0
        self.shots = []
        self.seq = 50
        self.contract = []

    def bad(self, why):
        self.contract.append(why)
        return {'success': False, 'message': why}

    def ticks(self, n):
        if self.dig_cell is not None:
            self.dig_ticks += n
            cut_ticks = 7500 if self.mining >= 8 else 75000
            if self.fault != 'DIG_STALLS' and self.dig_ticks >= cut_ticks:
                self.dug[self.dig_cell] = 1
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_roof_batch', 'jawa/weather_set', 'jawa/clear_ui',
                    'jawa/spawn_batch', 'jawa/set_work_priority',
                    'jawa/list_pawns', 'jawa/pawn_need'):
            return {'success': True}
        if tool == 'jawa/set_terrain_batch':
            for op in kw['ops'].split(';'):
                terr, coords = op.split(':')
                x0, z0, w, h = map(int, coords.split(','))
                if terr == 'Sand':
                    for x in range(x0, x0 + w):
                        for z in range(z0, z0 + h):
                            self.sand.add((x, z))
            return {'success': True}
        if tool == 'jawa/set_pawn_skill':
            if kw.get('pawn') != 'Colonist1' or kw.get('skill') != 'Mining':
                return self.bad('unexpected skill setup %r' % kw)
            self.mining = kw['level']
            return {'success': True}
        if tool == 'jawa/spawn_pawn':
            return {'success': True, 'pawns': [{'id': 'Colonist1'}]}
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if key not in self.settings:
                return self.bad('no setting %s' % (key,))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings[key]}
        if tool == 'rimworld/screenshot_cell_rect':
            self.shots.append(kw)
            return {'success': True, 'path': kw.get('outputPath')}
        if tool == 'jawa/flowworks_excavation_rect':
            if self.fault == 'BLIND_EXCAVATION':
                return {'success': True, 'rows': []}
            x0, z0, w, h = int(kw['x']), int(kw['z']), int(kw['w']), int(kw['h'])
            rows = [{'x': x, 'z': z, 'dEff': self.dug.get((x, z), 0),
                     'dl': 500 if (self.fault == 'LIQUID_MADE' and x == x0 and z == z0) else 0}
                    for x in range(x0, x0 + w) for z in range(z0, z0 + h)]
            return {'success': True, 'rows': rows}
        if tool == 'rimbridge/list_logs':
            if self.fault == 'BLIND_LOG':
                return {'success': False, 'error': 'journal unavailable'}
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and self.dig_cell is not None and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in Designator_RM_DigControls'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.DC_CTRL and kw.get('method') == 'ProofControl':
            arg = kw.get('args', '')
            if arg == 'orders':
                if self.fault == 'BLIND_ORDERS':
                    return {'success': True, 'result': 'REFUSED: no Orders category'}
                vis = 'Designator_DigCanal,Designator_FillInCanal' if self.fault == 'SEPARATE_BUTTONS' else 'Designator_RM_DigControls'
                if self.fault == 'BLIND_LABELS':
                    return {'success': True, 'result': 'ORDERS visible=%s modes=5 depths=40 min=1 max=40' % vis}
                stable = 0 if self.fault == 'SEPARATE_BUTTONS' else (4 if self.fault == 'LABEL_DRIFT' else 5)
                return {'success': True, 'result': 'ORDERS visible=%s modes=5 stableLabels=%d depths=40 min=1 max=40' % (vis, stable)}
            parts = arg.split(';')
            verb, mode, target, rect = parts[0], parts[1], int(parts[2]), parts[3]
            if self.fault == 'BLIND_PREVIEW' and verb == 'preview':
                return {'success': True, 'result': 'REFUSED: no map'}
            x0, z0, w, h = map(int, rect.split(','))
            cells = [(x, z) for x in range(x0, x0 + w) for z in range(z0, z0 + h)]
            acc = [c for c in cells if (c not in self.sand or self.fault == 'SAND_ACCEPTED')]
            ref = [c for c in cells if c not in acc]
            notches = len(acc) * (target if mode == 'DigToDepth' else 1)
            work = notches * 12800
            if self.fault == 'PREVIEW_DRIFT' and verb == 'preview':
                work = notches * 3200
            des = len(acc) if verb == 'order' else 0
            if verb == 'order' and w == 1 and h == 1 and acc:
                self.dig_cell = acc[0]
            ref_txt = '-' if (not ref or self.fault == 'SAND_NO_REASON') else 'Sand_and_mud_slide_back_in:_they_cannot_be_dug.'
            des_ref = ref_txt if (verb == 'order' and ref) else '-'
            head = 'ORDER' if verb == 'order' else 'PREVIEW'
            return {'success': True, 'result': '%s accepted=%d refused=%d designated=%d notches=%d work=%d hours=1.0 firstRefusal=%s desRefusal=%s' % (
                head, len(acc), len(ref), des, notches, work, ref_txt, des_ref)}
        if tool == 'rimworld/jump_camera_to_cell':     # concept_scenes._Stage puts the camera on the site (test_camera.py)
            return {'success': True}
        return self.bad('unmodelled tool %s %r' % (tool, kw))


def run(fault=None):
    f = Fake(fault)
    res = {'calls': [], 'rows': [], 'scene': 'scene_dig_controls'}
    out = C.scene_dig_controls(f, lambda: None, lambda: None, res)
    by = {r['id']: r['status'] for r in out['rows']}
    return out['status'], by, f.contract, len(f.shots)


def main():
    fails = []

    def check(name, cond, detail=''):
        print('%s  %s %s' % ('ok  ' if cond else 'FAIL', name, '' if cond else detail))
        if not cond:
            fails.append(name)

    planted = [
        ('SEPARATE_BUTTONS', 'DC_orders_in_one_place', 'FAIL'),
        ('LABEL_DRIFT', 'DC_orders_label_stays_dig_fill', 'FAIL'),
        ('PREVIEW_DRIFT', 'DC_preview_matches_jobs', 'FAIL'),
        ('SAND_ACCEPTED', 'DC_sand_refused_with_reason', 'FAIL'),
        ('SAND_NO_REASON', 'DC_sand_refused_with_reason', 'FAIL'),
        ('DIG_STALLS', 'DC_real_dig_timed', 'FAIL'),
        ('LIQUID_MADE', 'DC_no_liquid_made', 'FAIL'),
        ('ERROR_LINE', 'DC_no_new_error_line', 'FAIL'),
        ('BLIND_ORDERS', 'DC_orders_in_one_place', 'UNMEASURED'),
        ('BLIND_LABELS', 'DC_orders_label_stays_dig_fill', 'UNMEASURED'),
        ('BLIND_PREVIEW', 'DC_preview_matches_jobs', 'UNMEASURED'),
        ('BLIND_EXCAVATION', 'DC_real_dig_timed', 'UNMEASURED'),
        ('BLIND_EXCAVATION', 'DC_no_liquid_made', 'UNMEASURED'),
        ('BLIND_LOG', 'DC_no_new_error_line', 'UNMEASURED'),
    ]

    st, by, con, shots = run(None)
    missing = sorted({rid for _, rid, _ in planted} - by.keys())
    check('clean fake PASSes every row with no contract fault and takes capture',
          st == 'PASS' and not con and shots >= 1 and not missing
          and all(v == 'PASS' for v in by.values()),
          (st, by, con, shots, {'missing_rows': missing}))

    for fault, rid, want in planted:
        st, by, con, _ = run(fault)
        check('fault %s -> %s=%s (overall FAIL)' % (fault, rid, want),
              st == 'FAIL' and not con and by.get(rid) == want, (st, by, con))

    total = 1 + len(planted)
    print('selftest_dig_controls_scene: %s (%d/%d)' % ('PASS' if not fails else 'FAIL', total - len(fails), total))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
