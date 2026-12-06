#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_fountain_loop (FlowWorks 0.2.0 bar fountain_runs_and_returns)."""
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
        self.seq = 130

    def ticks(self, n):
        return {'success': True}

    def probe_of(self, *args):
        return {'success': True, 'powered': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'jawa/flowworks_excavation_drive', 'jawa/build_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in Building_RM_Fountain'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/list_things':
            return {'success': True, 'things': [{'id': 'Battery1'}]}
        if tool == 'jawa/battery_set':
            return {'success': True, 'storedEnergyPctAfter': 1.0}
        if tool == 'jawa/static_call' and kw.get('method') == 'ProofFountainHead':
            x, _, phase = kw['args'].split(',')
            i = (int(x) - C.O[0] - 10) // 3
            low = (0.34, 0.20, 0.14)[i]
            high = (0.57, 0.33, 0.26)[i]
            if self.fault == 'FIXED_CAIRN' and i == 2:
                high = low
            height = {'low': low, 'high': high, 'setCap': high, 'capped': min(high, 0.14)}[phase]
            supply = 1 if phase == 'low' else 2
            cap = 0.14 if phase in ('setCap', 'capped') else 1.5
            return {'success': True, 'result': f'FOUNTAINHEAD supply={supply} head={height} cap={cap}'}
        if tool == 'jawa/static_call' and kw.get('method') in ('ProofSetTank', 'ProofTank'):
            return {'success': True, 'result': 'TANK units=60000'}
        if tool == 'jawa/static_call' and kw.get('type') == C.FNT_CLS and kw.get('method') == 'ProofFountainLoop':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            if self.fault == 'NO_CAP':
                return {'success': True, 'result': 'FOUNTAINLOOP spawned=3 rises=1 capped=0 conserved=1 returned=3200'}
            if self.fault == 'LEAK':
                return {'success': True, 'result': 'FOUNTAINLOOP spawned=3 rises=1 capped=1 conserved=0 returned=3200'}
            return {'success': True, 'result': 'FOUNTAINLOOP spawned=3 rises=1 capped=1 conserved=1 returned=3200'}
        return {'success': True}


def run(fault=None):
    return C.scene_fountain_loop(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('NO_CAP', 'FL_three_designs_and_head_cap'),
                     ('LEAK', 'FL_ditch_return_conserved'),
                     ('ERROR_LINE', 'FL_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('FIXED_CAIRN')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['FL_each_live_jet_rises_and_caps'] == 'FAIL', rows
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['FL_three_designs_and_head_cap'] == 'UNMEASURED', rows
    print('selftest_fountain_loop_scene: PASS (6/6 cases: clean + 4 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
