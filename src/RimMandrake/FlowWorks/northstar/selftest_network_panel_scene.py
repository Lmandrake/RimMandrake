#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_network_panel (FlowWorks 0.2.0 bar monitor_opens_network_panel)."""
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
        self.seq = 120

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch', 'jawa/weather_set',
                    'jawa/build_batch', 'rimworld/screenshot_cell_rect', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in Dialog_RM_NetworkPanel'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call' and kw.get('type') == C.MON_CLS and kw.get('method') == 'ProofNetworkPanel':
            if self.fault == 'BLIND':
                return {'success': True, 'result': 'REFUSED: no map'}
            is_after = 'after' in str(kw.get('args') or kw.get('arg') or '')
            if not is_after:
                if self.fault == 'OPEN_WITHOUT_MONITOR':
                    return {'success': True, 'result': 'NETPANEL hasMonitor=0 panelOpen=1 endpoints=1 liquids=1 monitorPresent=0'}
                return {'success': True, 'result': 'NETPANEL hasMonitor=0 panelOpen=0 endpoints=0 liquids=0 monitorPresent=0'}
            if self.fault == 'STAYS_CLOSED':
                return {'success': True, 'result': 'NETPANEL hasMonitor=1 panelOpen=0 endpoints=0 liquids=0 monitorPresent=1'}
            return {'success': True, 'result': 'NETPANEL hasMonitor=1 panelOpen=1 endpoints=2 liquids=1 monitorPresent=1'}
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
    return C.scene_network_panel(Fake(fault), lambda: None, lambda: None, {'calls': []})


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, rid in (('OPEN_WITHOUT_MONITOR', 'NP_closed_without_monitor'),
                     ('STAYS_CLOSED', 'NP_opens_with_monitor_and_lists_ends'),
                     ('ERROR_LINE', 'NP_no_new_error_line')):
        r = run(flt)
        rows = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and rows[rid] == 'FAIL', (flt, rows)
    r = run('BLIND')
    rows = {x['id']: x['status'] for x in r['rows']}
    assert rows['NP_closed_without_monitor'] == 'UNMEASURED', rows
    print('selftest_network_panel_scene: PASS (5/5 cases: clean + 3 faults + 1 vacuous)')


if __name__ == '__main__':
    main()
