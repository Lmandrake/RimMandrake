#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_rain_fills_moat (FlowWorks 0.2.0 bar rain_fills_open_moat_and_tank)."""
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
        self.seq = 70

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'jawa/flowworks_excavation_drive', 'jawa/build_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in StepRainCollection'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.RFM_PROOFS and kw.get('method') == 'ProofRainCollect':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            is_black = 'BlackRain' in str(kw.get('args') or kw.get('arg') or '')
            if self.fault == 'NO_BLACK_RISE' and is_black:
                return {'success': True, 'result': 'RAINCOLLECT added=0 openTank=8000 roofedTank=0 fuelTank=1000 moatDl=5000'}
            if self.fault == 'ROOF_LEAKS' and is_black:
                return {'success': True, 'result': 'RAINCOLLECT added=8000 openTank=16000 roofedTank=8000 fuelTank=1000 moatDl=5000'}
            if self.fault == 'FUEL_TAKES_RAIN' and is_black:
                return {'success': True, 'result': 'RAINCOLLECT added=8000 openTank=16000 roofedTank=0 fuelTank=9000 moatDl=5000'}
            if is_black:
                return {'success': True, 'result': 'RAINCOLLECT added=8000 openTank=16000 roofedTank=0 fuelTank=1000 moatDl=5000'}
            return {'success': True, 'result': 'RAINCOLLECT added=8000 openTank=8000 roofedTank=0 fuelTank=1000 moatDl=2500'}
        if tool == 'jawa/static_call' and kw.get('method') == 'ProofTank':   # the real tank writer (_set_tank)
            cell, _, liquid, units = (kw.get('args') or '').split(';')
            return {'success': True, 'result': 'TANK mode=Store effective=Store liquid=%s units=%s' % (liquid, units)}
        if tool == 'jawa/spawn_pawn':                                         # the real answer carries the pawn ids
            self.pids = getattr(self, 'pids', 0) + 1                        # its own count: seq numbers the log lines
            return {'success': True, 'pawns': [{'id': 'Pawn_%d' % self.pids}]}
        if tool == 'jawa/list_pawns':
            return {'success': True, 'pawns': []}
        return {'success': True}


def run(fault=None):
    return C.scene_rain_fills_moat(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('NO_BLACK_RISE', 'RFM_open_rises_heavy_and_black'),
                     ('ROOF_LEAKS', 'RFM_roofed_and_fuel_stay_dry'),
                     ('FUEL_TAKES_RAIN', 'RFM_roofed_and_fuel_stay_dry'),
                     ('ERROR_LINE', 'RFM_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['RFM_open_rises_heavy_and_black'] == 'UNMEASURED', rows
    print('selftest_rain_fills_moat_scene: PASS (6/6 cases: clean + 4 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
