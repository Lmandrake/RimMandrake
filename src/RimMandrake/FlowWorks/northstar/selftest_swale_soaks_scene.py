#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_swale_soaks (FlowWorks 0.2.0 bar swale_soaks_and_enriches)."""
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
        self.seq = 80
        self.settings = {'sheetOverflowEnabled': 'False'}     # the shipped default: the sheet takes no spill

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in RM_MapComponent_Swale'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/mod_settings_field':
            if kw.get('action') == 'set':
                self.settings[kw.get('field')] = kw.get('value')
            return {'success': True, 'value': self.settings.get(kw.get('field'))}
        if tool == 'jawa/static_call' and kw.get('method') == 'ProofSheetSpill':
            # RM_SheetSettings.SpillsFrom: no source spills while sheetOverflowEnabled is off (visit 1 2026-12-07: accepted=0)
            dl = int(kw.get('args', '').split(';')[1])
            got = dl if str(self.settings.get('sheetOverflowEnabled')) == 'True' else 0
            return {'success': True, 'result': 'SPILL offered=%d accepted=%d' % (dl, got)}
        if tool == 'jawa/static_call' and kw.get('type') == C.SWS_RULES and kw.get('method') == 'ProofSwaleSoak':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            if self.fault == 'STILL_BUILDING':
                return {'success': True, 'result': 'SWALE hasTerr=1 hasThing=1 plainSoak=2.0 swaleSoak=6.0 swaleCells=4 stepped=1'}
            if self.fault == 'SLOW_SOAK':
                return {'success': True, 'result': 'SWALE hasTerr=1 hasThing=0 plainSoak=2.0 swaleSoak=2.0 swaleCells=4 stepped=1'}
            if self.fault == 'NO_ENRICH':
                return {'success': True, 'result': 'SWALE hasTerr=1 hasThing=0 plainSoak=2.0 swaleSoak=6.0 swaleCells=4 stepped=0'}
            return {'success': True, 'result': 'SWALE hasTerr=1 hasThing=0 plainSoak=2.0 swaleSoak=6.0 swaleCells=4 stepped=1'}
        return {'success': True}


def run(fault=None):
    F = Fake(fault)
    out = C.scene_swale_soaks(F, lambda: None, lambda: None, {'calls': []})
    assert F.settings.get('sheetOverflowEnabled') == 'False', ('the overflow switch is not handed back', F.settings)
    return out


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('STILL_BUILDING', 'SWS_is_floor_not_building'),
                     ('SLOW_SOAK', 'SWS_soaks_faster_than_soil'),
                     ('NO_ENRICH', 'SWS_enriches_neighbours'),
                     ('ERROR_LINE', 'SWS_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['SWS_is_floor_not_building'] == 'UNMEASURED', rows
    print('selftest_swale_soaks_scene: PASS (6/6 cases: clean + 4 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
