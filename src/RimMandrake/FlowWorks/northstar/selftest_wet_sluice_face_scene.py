#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_wet_sluice_face (FlowWorks 0.2.0 bar water_reaches_shut_sluice_face)."""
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
        self.seq = 30

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch',
                    'jawa/weather_set', 'jawa/flowworks_excavation_drive', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'jawa/build_batch':
            return {'success': True, 'survived': 2}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in SectionLayer_RMExcavationWalls'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.WSF_WALLS and kw.get('method') == 'ProofSluiceWetFace':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no shut sluice'}
            ox, oz = C.O[0] + 4, C.O[1] + 4
            xy = tuple(map(int, kw.get('args', '').split(',')))
            if xy == (ox + 4, oz + 5):
                if self.fault == 'NS_GAP':
                    return {'success': True, 'result': 'SLUICEFACE rot=0 self=0 lo=0 hi=6 draws=False drawNote=0 wetHalf=False window=0.0,1.0,0.0,1.0'}
                return {'success': True, 'result': 'SLUICEFACE rot=0 self=0 lo=0 hi=6 draws=True drawNote=6 wetHalf=True window=0.0,1.0,0.5,1.0'}
            if self.fault == 'EW_GAP':
                return {'success': True, 'result': 'SLUICEFACE rot=1 self=0 lo=6 hi=0 draws=False drawNote=0 wetHalf=False window=0.0,1.0,0.0,1.0'}
            return {'success': True, 'result': 'SLUICEFACE rot=1 self=0 lo=6 hi=0 draws=True drawNote=6 wetHalf=True window=0.0,0.5,0.0,1.0'}
        return {'success': True}


def run(fault=None):
    return C.scene_wet_sluice_face(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('NS_GAP', 'WSF_face_on_sluice_reaches_panel'),
                     ('EW_GAP', 'WSF_side_view_sluice_reaches_panel'),
                     ('ERROR_LINE', 'WSF_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['WSF_face_on_sluice_reaches_panel'] == 'UNMEASURED' and rows['WSF_side_view_sluice_reaches_panel'] == 'UNMEASURED', rows
    print('selftest_wet_sluice_face_scene: PASS (5/5 cases: clean + 3 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
