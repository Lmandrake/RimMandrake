#!/usr/bin/env python3
"""Offline selftest for scene_every_switch_off (FlowWorks 0.2.0 feature_switches_plain_by_conditions)."""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
for p in (HERE, ROOT / 'src/RimMandrake/Utils', ROOT / 'src/RimMandrake/Utils/modcheck'):
    sys.path.insert(0, str(p))
import concept_scenes as CS


class FakeBridge:
    def __init__(self, reply, errs=None):
        self.reply = reply
        self.errs = errs or []
        self.seq = 100

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool == 'jawa/static_call' and kw.get('method') == 'ProofEverySwitchOff':
            return {'success': True, 'result': self.reply}
        if tool == 'rimbridge/list_logs':
            logs = [{'Sequence': self.seq, 'Level': 'Info', 'Message': 'ok'}]
            if self.errs and kw.get('afterSequence') is not None:
                for i, e in enumerate(self.errs, 1):
                    logs.append({'Sequence': self.seq + i, **e})
            return {'success': True, 'logs': [e for e in logs if e['Sequence'] > (kw.get('afterSequence') or -1)]}
        return {'success': True}


def run_case(reply, errs=None):
    B = FakeBridge(reply, errs=errs)
    rec = {'calls': []}
    out = CS.scene_every_switch_off(B, lambda: {'verified': True}, lambda: None, rec)
    return {r['id']: r['status'] for r in out['rows']}, out['status']


def main():
    assert 'scene_every_switch_off' in CS.STAGE3_SCENES, 'scene_every_switch_off registered'

    rows, st = run_case('SWITCHOFF types=15 flippedOff=281 vfeOffOk=1 workOffOk=1 restored=300 restoredOk=1')
    assert st == 'PASS' and rows == {
        'SWO_all_off_no_work': 'PASS',
        'SWO_defaults_restored': 'PASS',
        'SWO_no_new_error_line': 'PASS',
    }, f'green case failed: {st} {rows}'

    rows, st = run_case('SWITCHOFF types=15 flippedOff=281 vfeOffOk=0 workOffOk=1 restored=300 restoredOk=1')
    assert st == 'FAIL' and rows['SWO_all_off_no_work'] == 'FAIL', f'vfe still on must fail: {rows}'

    rows, st = run_case('SWITCHOFF types=15 flippedOff=281 vfeOffOk=1 workOffOk=1 restored=300 restoredOk=0')
    assert st == 'FAIL' and rows['SWO_defaults_restored'] == 'FAIL', f'defaults not restored must fail: {rows}'

    rows, st = run_case('SWITCHOFF types=15 flippedOff=281 vfeOffOk=1 workOffOk=1 restored=300 restoredOk=1',
                        errs=[{'Level': 'Error', 'Message': 'boom'}])
    assert st == 'FAIL' and rows['SWO_no_new_error_line'] == 'FAIL', f'error line must fail: {rows}'

    rows, st = run_case('')
    assert rows['SWO_all_off_no_work'] == 'UNMEASURED' and rows['SWO_defaults_restored'] == 'UNMEASURED', \
        f'blind read must be UNMEASURED: {rows}'

    print('PASS: selftest_every_switch_off_scene (5/5)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
