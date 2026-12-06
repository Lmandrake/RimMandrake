#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_pour_spreads (FlowWorks 0.2.0 bar pour_spreads_inspect_tells)."""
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
        self.settings = {(C.PS_SHEET_SET, k): 'True' for k in ('pourSpreadEnabled', 'canalFilmEnabled', 'otherLiquidsSpillEnabled')}
        self.ticks_ran = 0
        self.seq = 20

    def ticks(self, n):
        self.ticks_ran += n
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch',
                    'jawa/weather_set', 'jawa/spawn_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings.get(key, 'True')}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in RM_PourSpreadMath'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.PS_SHEET_PROOFS:
            m, a = kw.get('method'), kw.get('args', '')
            if m == 'ProofSheetPour':
                if self.fault == 'BLIND_POUR':
                    return {'success': True, 'result': 'REFUSED: no map'}
                return {'success': True, 'result': 'SHEETPOUR put=1600 dl=1600 wet=1'}
            if m == 'ProofSheetRect':
                if self.fault == 'BLIND_RECT':
                    return {'success': True, 'result': 'REFUSED: no sheet'}
                ox, _ = C.O[0] + 4, C.O[1] + 4
                x0 = int(a.split(';')[0])
                is_water = x0 < ox + 8
                if self.ticks_ran == 0:
                    if self.fault == 'ALL_AT_ONCE':
                        return {'success': True, 'result': 'SHEETRECT dl=1600 wet=9 maxDl=200 edgeMaxDl=100 ice=0 film=0 sheet=9 pool=0'}
                    return {'success': True, 'result': 'SHEETRECT dl=1600 wet=1 maxDl=1600 edgeMaxDl=1600 ice=0 film=0 sheet=0 pool=1'}
                if self.fault == 'SAME_PACE':
                    return {'success': True, 'result': 'SHEETRECT dl=1600 wet=5 maxDl=500 edgeMaxDl=200 ice=0 film=0 sheet=5 pool=0'}
                if is_water:
                    return {'success': True, 'result': 'SHEETRECT dl=1600 wet=9 maxDl=280 edgeMaxDl=120 ice=0 film=4 sheet=5 pool=0'}
                return {'success': True, 'result': 'SHEETRECT dl=1600 wet=5 maxDl=720 edgeMaxDl=220 ice=0 film=0 sheet=4 pool=1'}
            if m == 'ProofSheetInspect':
                if self.fault == 'BLIND_INSPECT':
                    return {'success': True, 'result': 'REFUSED: no map'}
                if self.fault == 'NO_PLANT_DRAW':
                    return {'success': True, 'result': 'SHEETINSPECT dl=120 text=Wet ground: 0.6 cm water spilled (12 L)'}
                return {'success': True, 'result': 'SHEETINSPECT dl=120 text=Wet ground: 0.6 cm water spilled; plants drink 0.5 cm/day (12 L)'}
        return {'success': True}


def run(fault=None):
    return C.scene_pour_spreads(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('ALL_AT_ONCE', 'PS_bulges_then_spreads'),
                     ('SAME_PACE', 'PS_water_faster_than_tar'),
                     ('NO_PLANT_DRAW', 'PS_inspect_tells_wetness_source_and_plant_draw'),
                     ('ERROR_LINE', 'PS_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    for flt, rid in (('BLIND_POUR', 'PS_bulges_then_spreads'),
                     ('BLIND_RECT', 'PS_water_faster_than_tar'),
                     ('BLIND_INSPECT', 'PS_inspect_tells_wetness_source_and_plant_draw')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert rows[rid] == 'UNMEASURED', (flt, rows)
    print('selftest_pour_spreads_scene: PASS (8/8 cases: clean + 4 faults + 3 vacuous)')


if __name__ == '__main__':
    main()
