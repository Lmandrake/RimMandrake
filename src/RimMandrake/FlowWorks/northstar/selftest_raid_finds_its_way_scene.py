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
        self.stop_on = 'default'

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
    """The raiders' choices alone: the staging is stubbed here and proven by the staging cases below."""
    B = FakeBridge(reply, errs=errs)
    rec = {'calls': []}
    stage, CS._raid_stage = CS._raid_stage, (lambda S: None)
    try:
        out = CS.scene_raid_finds_its_way(B, lambda: {'verified': True}, lambda: None, rec)
    finally:
        CS._raid_stage = stage
    return {r['id']: r['status'] for r in out['rows']}, out['status']


def stage_case(plant=None):
    """--stage-only on selftest_moat_scene's fake map (it already plays _moat_stage's tools), taught the three pieces the raid
    scene adds: a downed hostile, TRAP_COVER lids and their ProofCover read, the capture. plant: 'nowinch' (winch lost after
    moat setup), 'nodown' (the downing does not
    take), 'nocover' (the lids are not built). -> ({row: status}, the tools called)."""
    import types
    # selftest_moat_scene runs its checks and exits at import: take only its fake map (everything before its run())
    text = (HERE / 'selftest_moat_scene.py').read_text(encoding='utf-8')
    MS = types.ModuleType('moat_fake')
    MS.__file__ = str(HERE / 'selftest_moat_scene.py')
    exec(compile(text[:text.index('\ndef run(')], MS.__file__, 'exec'), MS.__dict__)
    M = MS.C

    class RaidFake(MS.Fake):
        def __init__(self):
            super().__init__()
            self.lids, self.tools = set(), []

        def static(self, typ, method, arg):
            result = super().static(typ, method, arg)
            # Let the moat's placement check succeed, then lose the winch before the cast is read back.
            if plant == 'nowinch' and method == 'ProofLeaf' and self.lids:
                return result.replace('winch=True', 'winch=False')
            return result

        def call(self, tool, _answer=False, **kw):
            self.tools.append(tool)
            g = self.g
            if tool == 'jawa/pawn_force_incapacitate' and kw.get('action') == 'downed':
                if plant != 'nodown' and kw.get('pawn') in g['pawns']:
                    g['pawns'][kw['pawn']]['downed'] = True
                return {'success': True}
            if tool == 'jawa/build_batch' and kw['ops'].startswith(M.TRAP_COVER + ':'):
                if plant != 'nocover':
                    self.lids |= {MS.xz(op.split(':')[1]) for op in kw['ops'].split(';')}
                return {'success': True, 'survived': 0 if plant == 'nocover' else len(kw['ops'].split(';'))}
            if tool == 'jawa/list_pawns':
                hostile = kw.get('faction') == 'hostile'
                return {'success': True, 'pawns': [{'id': k, 'x': p['x'], 'z': p['z'], 'dead': False, 'downed': p.get('downed', False)}
                                                   for k, p in g['pawns'].items() if p['hostile'] == hostile]}
            if tool in ('rimworld/screenshot_cell_rect', 'rimbridge/list_logs'):
                return {'success': True, 'logs': []}
            if tool == 'jawa/static_call' and kw.get('method') == 'ProofCover':
                return {'success': True, 'result': 'COVER covered=%s' % (MS.xz(kw.get('args')) in self.lids)}
            if tool == 'jawa/static_call' and kw.get('method') == 'ProofRaidChoices':
                raise AssertionError('--stage-only asked the raiders their choices')
            return super().call(tool, _answer=_answer, **kw)

    F = RaidFake()
    M.RAID_STAGE_ONLY[0] = True
    try:
        out = M.scene_raid_finds_its_way(F, lambda: F.save('begin'), lambda: F.load('begin'), {'calls': []})
    finally:
        M.RAID_STAGE_ONLY[0] = False
    return {r['id']: r['status'] for r in out['rows']}, F.tools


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

    # the cast, staged with no raid call (set-down judge 2026-12-15); a downing or lids that do not take read FAIL
    rows, tools = stage_case()
    want = {'RAID_STAGE_island_winch': 'PASS', 'RAID_STAGE_fallen_in_pit': 'PASS', 'RAID_STAGE_trench_covered': 'PASS'}
    assert {k: rows.get(k) for k in want} == want, f'staged cast must read PASS: {rows}'
    assert not any(k.startswith('RAID_') and not k.startswith('RAID_STAGE_') for k in rows), f'--stage-only ran the raid: {rows}'
    assert 'jawa/lord_assault_spawn' not in tools and 'jawa/fire_raid' not in tools, 'staging made a raid call'
    rows, _ = stage_case('nowinch')
    assert rows['RAID_STAGE_island_winch'] == 'FAIL', f'a missing island winch must fail: {rows}'
    rows, _ = stage_case('nodown')
    assert rows['RAID_STAGE_fallen_in_pit'] == 'FAIL', f'a raider that is not down must fail: {rows}'
    rows, _ = stage_case('nocover')
    assert rows['RAID_STAGE_trench_covered'] == 'FAIL', f'a trench with no lids must fail: {rows}'

    print('PASS: selftest_raid_finds_its_way_scene (9/9)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
