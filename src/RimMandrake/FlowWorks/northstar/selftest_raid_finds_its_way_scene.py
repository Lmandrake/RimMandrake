#!/usr/bin/env python3
"""Offline selftest for scene_raid_finds_its_way (FlowWorks 0.2.0 raiders_find_their_own_way)."""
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
        self.seq = 200

    def ticks(self, n):
        return {'success': True}

    def call(self, tool, **kw):
        if tool == 'jawa/static_call' and kw.get('method') == 'ProofRaidChoices':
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
    out = CS.scene_raid_finds_its_way(B, lambda: {'verified': True}, lambda: None, rec)
    return {r['id']: r['status'] for r in out['rows']}, out['status']


def main():
    assert 'scene_raid_finds_its_way' in CS.STAGE3_SCENES, 'scene_raid_finds_its_way registered'

    rows, st = run_case('RAIDCHOICES raiders=6 swim=2 ladder=1 chop=1 jump=1 winch=1 coverSafe=2 coverCage=0')
    assert st == 'PASS' and rows == {
        'RAID_own_jobs_traced': 'PASS',
        'RAID_no_cage_cover': 'PASS',
        'RAID_no_new_error_line': 'PASS',
    }, f'green case failed: {st} {rows}'

    rows, st = run_case('RAIDCHOICES raiders=4 swim=0 ladder=0 chop=0 jump=0 winch=0 coverSafe=0 coverCage=0')
    assert st == 'FAIL' and rows['RAID_own_jobs_traced'] == 'FAIL', f'no traced choice must fail: {rows}'

    rows, st = run_case('RAIDCHOICES raiders=4 swim=1 ladder=0 chop=0 jump=0 winch=0 coverSafe=1 coverCage=1')
    assert st == 'FAIL' and rows['RAID_no_cage_cover'] == 'FAIL', f'cage cover chosen must fail: {rows}'

    rows, st = run_case('RAIDCHOICES raiders=4 swim=1 ladder=0 chop=0 jump=0 winch=0 coverSafe=1 coverCage=0',
                        errs=[{'Level': 'Error', 'Message': 'raider NRE'}])
    assert st == 'FAIL' and rows['RAID_no_new_error_line'] == 'FAIL', f'error line must fail: {rows}'

    rows, st = run_case('RAIDCHOICES raiders=0 swim=0 ladder=0 chop=0 jump=0 winch=0 coverSafe=0 coverCage=0')
    assert rows['RAID_own_jobs_traced'] == 'UNMEASURED' and rows['RAID_no_cage_cover'] == 'UNMEASURED', \
        f'zero raiders (spoiled run) must be UNMEASURED: {rows}'

    print('PASS: selftest_raid_finds_its_way_scene (5/5)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
