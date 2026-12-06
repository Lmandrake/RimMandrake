#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_fountain_liquids (FlowWorks 0.2.0 bar fountain_liquid_reads_by_motion)."""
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
        self.seq = 140

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'jawa/build_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in RM_FountainLookMath'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.FNT_CLS and kw.get('method') == 'ProofFountainLiquids':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            if self.fault == 'SAME_MOTION':
                return {'success': True, 'result': 'FOUNTAINLIQUIDS distinct=0 frozenOk=1 fallbackOk=1'}
            if self.fault == 'NO_FALLBACK':
                return {'success': True, 'result': 'FOUNTAINLIQUIDS distinct=1 frozenOk=1 fallbackOk=0'}
            return {'success': True, 'result': 'FOUNTAINLIQUIDS distinct=1 frozenOk=1 fallbackOk=1'}
        return {'success': True}


def run(fault=None):
    return C.scene_fountain_liquids(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('SAME_MOTION', 'FLQ_distinct_liquid_motion'),
                     ('NO_FALLBACK', 'FLQ_freeze_and_painted_fallback'),
                     ('ERROR_LINE', 'FLQ_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['FLQ_distinct_liquid_motion'] == 'UNMEASURED', rows
    print('selftest_fountain_liquids_scene: PASS (5/5 cases: clean + 3 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
