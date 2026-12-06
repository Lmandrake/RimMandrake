#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_works_rebuild_turn (FlowWorks 0.2.0 bar works_on_approved_footprints)."""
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
        self.seq = 60

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'jawa/build_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in GenStep_RM_LiquidWorksScatter'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.WRT_SCATTER and kw.get('method') == 'ProofWorksFootprint':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            if self.fault == 'OLD_SIZE':
                return {'success': True, 'result': 'WORKS defsOk=11 defsTotal=12 labelsOk=12 portsOk=64 portsTotal=64'}
            if self.fault == 'REPAIRED_LABEL':
                return {'success': True, 'result': 'WORKS defsOk=12 defsTotal=12 labelsOk=11 portsOk=64 portsTotal=64'}
            if self.fault == 'BAD_PORT':
                return {'success': True, 'result': 'WORKS defsOk=12 defsTotal=12 labelsOk=12 portsOk=60 portsTotal=64'}
            return {'success': True, 'result': 'WORKS defsOk=12 defsTotal=12 labelsOk=12 portsOk=64 portsTotal=64'}
        return {'success': True}


def run(fault=None):
    return C.scene_works_rebuild_turn(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('OLD_SIZE', 'WRT_footprints_approved'),
                     ('REPAIRED_LABEL', 'WRT_labels_refurbished'),
                     ('BAD_PORT', 'WRT_ports_per_rotation'),
                     ('ERROR_LINE', 'WRT_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['WRT_footprints_approved'] == 'UNMEASURED', rows
    print('selftest_works_rebuild_turn_scene: PASS (6/6 cases: clean + 4 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
