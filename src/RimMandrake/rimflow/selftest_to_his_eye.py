#!/usr/bin/env python3
"""TO HIS EYE acceptance: offline records, real exit reader and walk labels; no game or service writes."""
import copy
import contextlib
import io
import json
import os
import sys
import unittest
from unittest.mock import patch
from types import SimpleNamespace
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent / 'Utils')]
os.environ.setdefault('RM_UNDER_SELFTEST', '1')
import selftest_wrong_check_fixed_in_sitting as S
import judge_beside as JB
import live_kinds as LK
import walk_stage as WS


def details():
    return dict(category='taste', question='Do the wall lamps look right?', measured='all four facings point out',
                leaning='yes, the bases sit on the wall', reason='Only the visual balance remains to decide',
                runs=2, hours=0.5, look_seconds=30, pictures=['evidence/lamps.png'])


def source():
    return S.row('c1', 'UNMEASURED', unit='scene-maker', built_by=['scene-maker', 'check-maker'],
                 program_readings=[dict(id='facing', verdict='PASS', evidence='evidence/facing.json')],
                 open_errors=[], cause_known=True)


def grant():
    return dict(details(), check='c1', mod_sha=S.SHA, built_by=['scene-maker', 'check-maker'], granted_by='judge-session', role='judge',
                program_readings=source()['program_readings'], open_errors=[], cause_known=True)


def eye_row():
    return dict(source(), verdict='TO HIS EYE', outcome='TO HIS EYE', to_his_eye=grant())


CASE = unittest.TestCase()


def t_stage_six_keeps_build_checks():
    r = eye_row()
    root = S.visit('eye_exit', [r, S.row('c2'), S.row('c3')], claims={'c1': 'to_his_eye'})
    ex = S.M.read_ingame_exit(root, S.MOD, 1)
    CASE.assertEqual(ex['state'], 'met', ex['why'])
    CASE.assertEqual(ex['lines']['c1']['count'], 'to_his_eye')
    CASE.assertEqual(ex['rows']['c1'], 'TO HIS EYE')
    S.M.BM.RR.relate = lambda root, mod, tests, last, **kw: {'rows': {t: {'state': 'untouched'} for t in tests}}
    run, counted = S.M.ingame_to_run(root, S.MOD, 2, S.TT6)
    CASE.assertNotIn('c1', run)
    CASE.assertIn('c1', counted)
    # A driver that stopped only for the look must not hold the program's complete reading.
    summary = Path(root) / 'design/concepts' / S.MOD / 'version/in_game/visit_1/SUMMARY.md'
    summary.write_text(summary.read_text().replace('exit_met: true', 'exit_met: false'))
    CASE.assertEqual(S.M.read_ingame_exit(root, S.MOD, 1)['state'], 'met')
    with patch.object(S.M.SV, 'exit_veto', side_effect=lambda root, mod, checks, counts, **kw:
                      ({'c1': ('unresolved', 'scene ledger has an unresolved run')}, []) if counts['c1'] == 'pass' else ({}, [])):
        CASE.assertEqual(S.M.read_ingame_exit(root, S.MOD, 1)['state'], 'not_met')
    old = S.M.BM.check_visit
    try:
        S.M.BM.check_visit = lambda *a, **k: dict(read=True, rerun=['c1'], rows={'c1': {'why': 'changed renderer'}}, walk_why=[])
        CASE.assertEqual(S.M.read_ingame_exit(root, S.MOD, 1)['state'], 'not_met')
    finally:
        S.M.BM.check_visit = old

def t_independent_grant():
    import to_his_eye as E
    CASE.assertEqual(E.validate(grant()), [])
    for maker in ['scene-maker', 'check-maker']:
        CASE.assertTrue(any('built' in x for x in E.validate(dict(grant(), granted_by=maker))))
    CASE.assertTrue(E.validate(dict(grant(), built_by=[])))
    CASE.assertTrue(E.validate(dict(grant(), role='builder')))
    root = S.visit('eye_grant', [source(), S.row('c2'), S.row('c3')])
    p = Path(root) / 'details.json'; p.write_text(json.dumps(details()))
    env = {'AGENT_SEAT': 'BENCH', 'RM_ROLE_UNIT': 'scene-maker'}
    with patch.object(E, 'stop_check'), contextlib.redirect_stdout(io.StringIO()) as out:
        rc = E.main(['grant', S.MOD, 'c1', '--details', str(p)], root=root, env=env)
    CASE.assertNotEqual(rc, 0)
    CASE.assertIn('Conductor', out.getvalue())

def t_faults_never_defer():
    import to_his_eye as E
    for status in ['FAIL', 'UNRESOLVED']:
        r = eye_row(); r['to_his_eye']['program_readings'][0]['verdict'] = status
        path = Path(S.TMP) / ('bad_' + status + '.json'); path.write_text(json.dumps(r))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = E.main(['check', str(path)])
        CASE.assertNotEqual(rc, 0)
        CASE.assertIn(status, out.getvalue())
        CASE.assertEqual(S.M.read_ingame_exit(S.visit('eye_bad_' + status, [r, S.row('c2'), S.row('c3')]), S.MOD, 1)['state'], 'not_met')
    for change in [dict(program_readings=[]), dict(open_errors=['exception']), dict(cause_known=False),
                   dict(look_seconds=60), dict(question=''), dict(pictures=[])]:
        CASE.assertTrue(E.validate(dict(grant(), **change)), change)
    for sha in [None, '   ']:
        r = eye_row()
        for record in [r, r['to_his_eye']]:
            if sha is None:
                del record['mod_sha']
            else:
                record['mod_sha'] = sha
        path = Path(S.TMP) / 'bad_mod_sha.json'
        path.write_text(json.dumps(r))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = E.main(['check', str(path)])
        CASE.assertNotEqual(rc, 0, out.getvalue())
        CASE.assertIn('mod_sha', out.getvalue())
    earlier = S.row('c1', 'UNMEASURED', outcome='UNRESOLVED')
    ex = S.M.read_ingame_exit(S.visit('eye_history', [earlier, eye_row(), S.row('c2'), S.row('c3')]), S.MOD, 1)
    CASE.assertEqual(ex['state'], 'not_met')
    bad = eye_row(); bad['forbidden'] = ['wire sparks when disabled']
    CASE.assertEqual(LK.outcome(bad)[0], LK.MOD_FAILURE)

def t_walk_keeps_question():
    r = eye_row()
    station = dict(name='Lamps', rect=[1, 1, 10, 10], bars=['b_one'], look='Lamp wall', test_now='Look at lamps')
    labels, _ = WS.walk_labels([(S.MOD, dict(stations=[station]))], read=lambda mod: (S.TT6, {'c1': r, 'c2': S.row('c2'), 'c3': S.row('c3')}, None))
    text = labels[0]['sub']
    for part in ['TO HIS EYE', details()['question'], 'all four facings', 'bases sit']:
        CASE.assertIn(part, text.replace(WS.SIGN_BREAK, ' '))
    root = S.visit('eye_brief', [r, S.row('c2'), S.row('c3')])
    S.put(root, 'design/concepts/' + S.MOD + '/walk_stage.json', dict(save='w', stations=[station]))
    brief = S.M.render_walk_brief(root, S.MOD)
    for part in ['TO HIS EYE: 1', details()['question'], '0.5', 'all four facings']:
        CASE.assertIn(part, brief)

def t_now_counts_version():
    import to_his_eye as E
    root = S.visit('eye_counts', [eye_row(), eye_row(), S.row('c2'), S.row('c3')])
    CASE.assertEqual(E.counts(root), [S.MOD + ' 0.1.0: TO HIS EYE 1'])
    S.put(root, 'design/concepts/' + S.MOD + '/version/in_game/visit_1/rows.jsonl', S.lines([eye_row(), S.row('c1')]))
    CASE.assertEqual(E.counts(root), [S.MOD + ' 0.1.0: TO HIS EYE 0'])

def t_judge_seals_eye():
    g = grant()
    given = dict(criteria={'b_one': 'lamps'}, eye_checks={'c1': source()}, judge_run='judge-session', maker_runs=['scene-maker'])
    v = dict(verdict='TO HIS EYE', to_his_eye=[dict(details(), check='c1', clause='b_one')])
    CASE.assertEqual(JB.validate_verdict(v, given), [])
    CASE.assertTrue(JB.validate_verdict(v, dict(given, judge_run='scene-maker')))
    failed = source(); failed['program_readings'][0]['verdict'] = 'FAIL'
    CASE.assertTrue(JB.validate_verdict(v, dict(given, eye_checks={'c1': failed})))
    CASE.assertTrue(JB.validate_verdict(v, {}))
    CASE.assertRaises(JB.Refused, JB.assert_only_judge_writes_pass, 'builder', 'TO HIS EYE', writer='BUILDER')
    result = JB.run_judge_loop(str(S.TMP), S.MOD, 'live_game', S.SHA, ['b_one'], str(S.TMP),
                               'judge.md', {'b_one': 'lamps'}, lambda **kw: dict(v, writer='JUDGE.test'))
    CASE.assertFalse(result['stopped'], result)
    CASE.assertNotIn('b_one', result['passed'])
    CASE.assertEqual(result['later_stage'][0]['stage'], 'his_walk')

def t_answers_kept():
    import to_his_eye as E
    root = S.visit('eye_answer', [eye_row(), S.row('c2'), S.row('c3')])
    pair = E.keep_answer(root, S.MOD, 'c1', 'yes', ['evidence/look.png'],
                         {'tsn': 123, 'ownerSaid': 'Yes, the wall lamps look right.'})
    CASE.assertEqual(pair['question'], details()['question'])
    CASE.assertEqual(pair['pictures'], ['evidence/lamps.png', 'evidence/look.png'])
    CASE.assertEqual(E.reference_pairs(root, S.MOD), [pair])
    CASE.assertNotIn('c1', E.current(root, S.MOD)[1])
    CASE.assertRaises(ValueError, E.keep_answer, root, S.MOD, 'c1', 'yes', [], {'tsn': 124})
    CASE.assertRaises(ValueError, E.keep_answer, root, S.MOD, 'c1', 'no', ['evidence/look.png'],
                      {'tsn': 125, 'ownerSaid': 'No, the wall lamps need fixing.'})
    room = str(Path(root) / 'reference-room')
    with patch.object(JB, '_mod_source_entries', return_value=[]), \
         patch.object(JB, 'git_ls_tree', side_effect=lambda root, commit, rel: [('100644', rel)]), \
         patch.object(JB, '_copy_from_commit'), \
         patch.object(JB, 'git_show_bytes', return_value=(json.dumps(pair) + '\n').encode()):
        manifest = JB.build_room(root, S.SHA, S.MOD, 'art', room, [], bars={})
    CASE.assertIn('design/concepts/' + S.MOD + '/' + E.REFERENCE_FILE, manifest['files'])
    CASE.assertTrue(set(pair['pictures']) <= set(manifest['files']))

def t_sealed_grant_command():
    import to_his_eye as E
    root = S.visit('eye_sealed_command', [source(), S.row('c2'), S.row('c3')])
    given = dict(criteria={'b_one': 'lamps'}, eye_checks={'c1': source()}, judge_run='judge-session')
    verdict = dict(verdict='TO HIS EYE', to_his_eye=[dict(details(), check='c1', clause='b_one')])
    CASE.assertEqual(JB.validate_verdict(verdict, given), [])
    verdict.update(look_id='judge-1', kind='live_game', commit='abcd1234', judge_session={'session_id': 'judge-session'})
    JB.seal_verdict(root, S.MOD, verdict)
    p = Path(root) / 'details.json'; p.write_text('{}')
    args = ['grant', S.MOD, 'c1', '--details', str(p), '--judge', 'judge-1']
    with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='', stderr='')):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = E.main(args, root=root)
    CASE.assertEqual(rc, 0, out.getvalue())
    tt, rows = E.current(root, S.MOD)
    CASE.assertEqual(rows['c1']['granted_by'], 'judge-session')

    rows_path = Path(root) / 'design/concepts' / S.MOD / 'version/in_game/visit_1/rows.jsonl'
    changed_build = dict(source(), mod_sha='b' * 40)
    changed_readings = source()
    changed_readings['program_readings'][0]['evidence'] = 'evidence/facing-rerun.json'
    for field, updated in [('mod_sha', changed_build), ('program_readings', changed_readings)]:
        with rows_path.open('a') as f:
            f.write(S.lines([updated]))
        before = rows_path.read_bytes()
        with patch('subprocess.run', return_value=SimpleNamespace(returncode=0, stdout='', stderr='')):
            with contextlib.redirect_stdout(io.StringIO()) as out:
                rc = E.main(args, root=root)
        CASE.assertNotEqual(rc, 0, out.getvalue())
        CASE.assertIn('judge seal does not match the current ' + field, out.getvalue())
        CASE.assertEqual(rows_path.read_bytes(), before)

def t_wall_lamp_record_replay():
    import re
    import to_his_eye as E
    case = json.loads((HERE / 'fixtures/to_his_eye_wall_lamp.json').read_text())
    original = case['source']
    CASE.assertEqual(original['verdict'], 'UNMEASURED')
    log = case['log_path']
    readings = [dict(id=m[1], verdict=m[2], evidence=log) for line in case['log'].splitlines()
                if (m := re.match(r'(SC_wall_lamp_\w+)\s+(PASS|FAIL)\s', line))]
    CASE.assertEqual(len(readings), 5)
    src = dict(original, built_by=[original['unit']], program_readings=readings, open_errors=[], cause_known=True)
    table = copy.deepcopy(S.TT6)
    table['tests']['sc_wall_lamp_looks'] = table['tests'].pop('c1')
    table['bars'][0]['decides'] = ['sc_wall_lamp_looks']
    root = S.visit('eye_wall_lamp', [src, S.row('c2'), S.row('c3')], tt=table)
    S.put(root, log, case['log'])
    CASE.assertEqual(S.M.read_ingame_exit(root, S.MOD, 1)['state'], 'not_met')
    g = E.make_grant('sc_wall_lamp_looks', src, details(), 'judge', 'independent-replay-judge')
    recorded = dict(src, verdict=E.WORD, outcome=E.WORD, to_his_eye=g)
    S.put(root, 'design/concepts/' + S.MOD + '/version/in_game/visit_1/rows.jsonl',
          S.lines([src, recorded, S.row('c2'), S.row('c3')]))
    ex = S.M.read_ingame_exit(root, S.MOD, 1)
    CASE.assertEqual(ex['state'], 'met', ex['why'])
    CASE.assertEqual(ex['rows']['sc_wall_lamp_looks'], E.WORD)

def t_eye_never_adds_random_opportunity():
    spec = dict(test_kind='B', tag_evidence='jobs may interrupt despite frozen needs and locked doors',
                budget=2, x_of_y=[2, 2], x_of_y_mark='needed')
    good = dict(source(), verdict='PASS', outcome='SUCCESS')
    reading = LK.reading(spec, [(1, good), (1, eye_row())])
    CASE.assertFalse(reading['passes'], 'a grant repeats no measured opportunity')
    reading = LK.reading(spec, [(1, good), (1, good), (1, eye_row())])
    CASE.assertTrue(reading['passes'])
    CASE.assertEqual(reading['use']['outcome'], 'TO HIS EYE')
    import to_his_eye as E
    table = copy.deepcopy(S.TT6); table['tests']['c1'].update(spec)
    root = S.visit('eye_random_grant', [good, S.row('c2'), S.row('c3')], tt=table)
    p = Path(root) / 'details.json'; p.write_text(json.dumps(details()))
    with patch.object(E, 'stop_check'), contextlib.redirect_stdout(io.StringIO()) as out:
        rc = E.main(['grant', S.MOD, 'c1', '--details', str(p)], root=root,
                    env={'AGENT_SEAT': 'BENCH', 'CODEX_SESSION_ID': 'independent-conductor'})
    CASE.assertNotEqual(rc, 0, 'an unmet measurable threshold refuses the grant')


def t_stays_green():
    ex = S.ingame(S.ALL_PASS, name='eye_green')
    CASE.assertEqual(ex['state'], 'met', ex['why'])
    CASE.assertEqual(LK.outcome(S.row('c1', outcome='SUCCESS'))[0], 'SUCCESS')
    CASE.assertEqual(JB.validate_verdict(dict(verdict='PASS', passed=[dict(clause='c1', evidence=['a.txt'])]),
                                         dict(criteria=dict(c1='the bar'), inputs=['a.txt'])), [])


def main():
    tests = (t_independent_grant, t_faults_never_defer, t_stage_six_keeps_build_checks,
             t_walk_keeps_question, t_now_counts_version, t_judge_seals_eye, t_answers_kept,
             t_sealed_grant_command, t_wall_lamp_record_replay, t_eye_never_adds_random_opportunity, t_stays_green)
    for test in tests:
        test()
        print('PASS ' + test.__name__)
    print('PASS selftest_to_his_eye: 11 tests')
    return 0


if __name__ == '__main__':
    sys.exit(main())
