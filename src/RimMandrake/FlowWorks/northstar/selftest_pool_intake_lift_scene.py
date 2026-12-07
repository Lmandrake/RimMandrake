#!/usr/bin/env python3
"""Offline fake-bridge selftest for sc_pool_intake_lift (FlowWorks 0.2.0 bar pool_intake_feeds_pump)."""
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
        self.settings = {
            (C.PIL_MACH_SET, 'poolIntakeEnabled'): 'True',
            (C.SETTINGS, 'pumpRateEnabled'): 'True',
            (C.SETTINGS, 'liquidPumpEnabled'): 'True',
        }
        self.pool = {}
        self.tank = {}
        self.ticks_ran = 0
        self.seq = 10
        self.stopped = False      # the intake stops drawing once it reads drawing=False (the lift reached)

    def ticks(self, n):
        self.ticks_ran += n
        if self.ticks_ran >= 500:
            ox, oz = C.O[0] + 4, C.O[1] + 4
            if self.fault != 'NO_DRAW' and not self.stopped:
                for c in [(ox + x, oz + z) for x in range(2, 5) for z in range(2, 5)]:
                    self.pool[c] = max(0, self.pool.get(c, 0) - 500)
                self.tank[(ox + 9, oz + 3)] = self.tank.get((ox + 9, oz + 3), 0) + 4500
            if self.fault == 'CONTROL_DRAWS':
                self.tank[(ox + 9, oz + 13)] = self.tank.get((ox + 9, oz + 13), 0) + 1000
        return {'success': True}

    def call(self, tool, **kw):
        if tool in ('jawa/destroy_batch', 'jawa/set_terrain_batch', 'jawa/set_roof_batch',
                    'jawa/weather_set', 'jawa/battery_set', 'jawa/clear_ui'):
            return {'success': True}
        if tool == 'jawa/flowworks_excavation_drive':
            xy = (int(kw['x']), int(kw['z']))
            wm = float(kw.get('setBodyWaterM') or -1)
            if wm > 0:
                self.pool[xy] = int(wm * 20000)
            return {'success': True}
        if tool == 'jawa/build_batch':
            n = len((kw.get('ops') or '').split(';'))
            return {'success': True, 'survived': n}
        if tool == 'jawa/list_things':
            return {'success': True, 'things': [{'id': 'Battery1'}]}
        if tool == 'jawa/mod_settings_field':
            key = (kw.get('typeName'), kw.get('field'))
            if kw.get('action') == 'set':
                self.settings[key] = kw.get('value')
            return {'success': True, 'value': self.settings.get(key, 'True')}
        if tool == 'jawa/flowworks_excavation_rect':
            x0, z0, w, h = int(kw['x']), int(kw['z']), int(kw['w']), int(kw['h'])
            if self.fault == 'BLIND_POOL':
                return {'success': True, 'rows': []}
            return {'success': True, 'rows': [{'x': x, 'z': z, 'dEff': 20, 'dl': self.pool.get((x, z), 0)}
                                              for x in range(x0, x0 + w) for z in range(z0, z0 + h)]}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.fault == 'ERROR_LINE' and kw.get('afterSequence') is not None:
                logs.append({'Sequence': self.seq + 1, 'Level': 'Error', 'Message': 'Exception in RM_PoolIntake'})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        if tool == 'jawa/static_call':
            t, m, a = kw.get('type'), kw.get('method'), kw.get('args', '')
            if m == 'ProofTank':      # as RM_NorthstarProofs.ProofTank: x,z;Mode sets the mode and reads; x,z;Mode;Def;units writes
                parts = a.split(';')
                xy = tuple(map(int, parts[0].split(',')))
                if parts[1] not in ('Store', 'Fill', 'Empty', 'Dump'):
                    return {'success': True, 'result': 'REFUSED: unknown mode ' + parts[1]}
                if len(parts) == 4:
                    self.tank[xy] = int(parts[3])
                return {'success': True, 'result': 'TANK mode=%s effective=%s liquid=none units=%d' % (parts[1], parts[1], self.tank.get(xy, 0))}
            if t == C.PIL_INTAKE_T and m == 'ProofPoolIntake':
                if self.fault == 'BLIND_INTAKE':
                    return {'success': True, 'result': 'REFUSED: no map'}
                ox, oz = C.O[0] + 4, C.O[1] + 4
                xy = tuple(map(int, a.split(',')))
                if xy == (ox + 4, oz + 3):
                    if self.fault == 'IDLE_NOT_LIFT':      # stopped, but for no pump: no lift reason in the inspect text
                        self.stopped = True
                        return {'success': True, 'result': 'INTAKE present=True pump=False liquid=True lift=0.0 surf=-7.5 drawing=False inspect=Idle: no working pump on this network.'}
                    if self.fault == 'NO_STOP_REASON':
                        return {'success': True, 'result': 'INTAKE present=True pump=True liquid=True lift=8.0 surf=-8.5 drawing=True inspect=Active'}
                    self.stopped = True
                    return {'success': True, 'result': 'INTAKE present=True pump=True liquid=True lift=8.0 surf=-8.5 drawing=False inspect=Stopped: pool surface (-8.5 m) below pump lift (8.0 m).'}
                return {'success': True, 'result': 'INTAKE present=True pump=False liquid=True lift=0.0 surf=-7.0 drawing=False inspect=Idle: no working pump on this network.'}
        return {'success': True}


def run(fault=None):
    B = Fake(fault)
    rec = {'calls': []}
    return C.scene_pool_intake_lift(B, lambda: None, lambda: None, rec)


def main():
    ok = run()
    assert ok['status'] == 'PASS', ok
    for flt, row_id in (('NO_DRAW', 'PIL_pool_falls_and_tank_fills'),
                        ('CONTROL_DRAWS', 'PIL_control_without_pump_draws_nothing'),
                        ('NO_STOP_REASON', 'PIL_stops_past_lift_or_exposed_with_reason'),
                        ('IDLE_NOT_LIFT', 'PIL_stops_past_lift_or_exposed_with_reason'),
                        ('ERROR_LINE', 'PIL_no_new_error_line')):
        r = run(flt)
        row = {x['id']: x['status'] for x in r['rows']}
        assert r['status'] == 'FAIL' and row[row_id] == 'FAIL', (flt, row)
    for flt, row_id in (('BLIND_POOL', 'PIL_pool_falls_and_tank_fills'),
                        ('BLIND_INTAKE', 'PIL_stops_past_lift_or_exposed_with_reason')):
        r = run(flt)
        row = {x['id']: x['status'] for x in r['rows']}
        assert row[row_id] == 'UNMEASURED', (flt, row)
    print('selftest_pool_intake_lift_scene: PASS (8/8 cases: clean + 5 faults + 2 vacuous)')


if __name__ == '__main__':
    main()
