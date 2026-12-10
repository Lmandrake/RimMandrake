#!/usr/bin/env python3
"""TO HIS EYE grants and readings. Page: design/specs/2026-12-10-to-his-eye/boundary.md.
Tests: selftest_to_his_eye.py. Counts are observations, never limits.

  to_his_eye.py check ROW.json
  to_his_eye.py grant MOD CHECK --details DETAILS.json [--judge LOOK_ID]
  to_his_eye.py show [MOD]
"""
import argparse
import copy
import datetime as dt
import json
import math
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
WORD = 'TO HIS EYE'
SOURCE_FIELDS = ('mod_sha', 'built_by', 'program_readings', 'open_errors', 'cause_known')
DETAIL_FIELDS = ('category', 'question', 'measured', 'leaning', 'reason', 'runs', 'hours', 'look_seconds', 'pictures')


def text(value):
    return isinstance(value, str) and bool(value.strip())


def validate(g):
    """Named faults of a recorded independent grant; no I/O or role inferred from a friendly name."""
    if not isinstance(g, dict):
        return ['to_his_eye is missing or is not an object']
    errors = []
    for key in ('check', 'mod_sha', 'granted_by', 'question', 'measured', 'leaning', 'reason'):
        if not text(g.get(key)):
            errors.append('%s is missing' % key)
    makers = g.get('built_by')
    if not isinstance(makers, list) or not makers or not all(text(x) for x in makers):
        errors.append('built_by must name the check and scene makers')
    elif g.get('granted_by') in makers:
        errors.append('granting run built the check or scene (built_by)')
    if g.get('role') not in ('judge', 'conductor'):
        errors.append('only a judge or the Conductor may grant TO HIS EYE')
    readings = g.get('program_readings')
    if not isinstance(readings, list) or not readings:
        errors.append('program_readings must name every program reading; none recorded')
    else:
        for r in readings:
            if not isinstance(r, dict) or not text(r.get('id')) or not r.get('evidence'):
                errors.append('program reading needs id and evidence')
            elif r.get('verdict') != 'PASS':
                errors.append('program reading %s is %s, expected PASS' % (r['id'], r.get('verdict', 'missing')))
    if g.get('open_errors') != []:
        errors.append('open_errors must be an explicit empty list')
    if g.get('cause_known') is not True:
        errors.append('cause is unknown (cause_known must be true)')
    if g.get('category') not in ('taste', 'tuning', 'art', 'behaviour'):
        errors.append('category must be taste, tuning, art or behaviour; never debugging')
    if text(g.get('question')) and (g['question'].count('?') != 1 or not g['question'].rstrip().endswith('?')):
        errors.append('question must be one yes-or-no question')
    for key in ('runs', 'hours', 'look_seconds'):
        n = g.get(key)
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) or n < 0:
            errors.append('%s must record a nonnegative number' % key)
        elif key == 'runs' and (not isinstance(n, int) or n < 1):
            errors.append('runs must record a positive whole number')
        elif key == 'look_seconds' and not 0 < n < 60:
            errors.append('look_seconds must be positive and less than 60')
    pics = g.get('pictures')
    if not isinstance(pics, list) or not pics or not all(text(x) for x in pics):
        errors.append('pictures must retain the captures for his walk and the next version')
    return errors


def row_errors(row):
    g = row.get('to_his_eye')
    errors = validate(g)
    if not isinstance(g, dict):
        return errors
    if g.get('check') != (row.get('test') or row.get('id')):
        errors.append('grant check does not match the row')
    for key in SOURCE_FIELDS:
        if row.get(key) != g.get(key):
            errors.append('%s differs from the source readings' % key)
    if row.get('forbidden'):
        errors.append('forbidden effects are open')
    if row.get('verdict') != WORD:
        errors.append('TO HIS EYE outcome needs verdict TO HIS EYE')
    return errors


def make_grant(check, source, details, role, run, maker_runs=()):
    """Authority is supplied by the launcher/Conductor gate, never by the details JSON."""
    g = {key: copy.deepcopy(details.get(key)) for key in DETAIL_FIELDS}
    g.update({key: copy.deepcopy(source.get(key)) for key in SOURCE_FIELDS})
    g.update(check=check, role=role, granted_by=run)
    errors = validate(g)
    if run in maker_runs:
        errors.append('granting run built the check or scene (launcher maker identity)')
    if source.get('forbidden') or source.get('outcome') in ('MOD FAILURE', 'UNRESOLVED') or source.get('verdict') == 'FAIL':
        errors.append('source has a FAIL, UNRESOLVED or forbidden reading')
    if errors:
        raise ValueError('; '.join(errors))
    return g


def current(root, mod):
    """Latest standing rows, with live_kinds' history rules; no build validity claimed by this display."""
    import build_match as BM
    import live_kinds as LK
    tt = json.loads((Path(root) / 'design/concepts' / mod / 'version/test_table.json').read_text())
    last = BM.carried_rows(str(root), mod)
    runs = BM.check_runs(str(root), mod, max([0] + [int(p.name[6:]) for p in (
        Path(root) / 'design/concepts' / mod / 'version/in_game').glob('visit_*') if p.name[6:].isdigit()]))
    out = {}
    for check, r in last.items():
        if LK.outcome(r)[0] != WORD:
            continue
        reading = LK.reading(tt.get('tests', {}).get(check), runs.get(check))
        if reading and reading.get('count') in LK.HOLDS:
            continue
        out[check] = r['to_his_eye']
    return tt, out


def counts(root=ROOT):
    lines = []
    for p in sorted((Path(root) / 'design/concepts').glob('*/version/test_table.json')):
        mod = p.parents[1].name
        tt, grants = current(root, mod)
        lines.append('%s %s: TO HIS EYE %d' % (mod, tt.get('version', '?'), len(grants)))
    return lines


def walk_lines(check, g):
    return ['%s TO HIS EYE: %s' % (check, g['question']), 'MEASURED: ' + g['measured'],
            'LEANING: ' + g['leaning']]


REFERENCE_FILE = 'eye_reference_pairs.jsonl'


def reference_pairs(root, mod):
    p = Path(root) / 'design/concepts' / mod / REFERENCE_FILE
    if not p.exists():
        return []
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


def keep_answer(root, mod, check, answer, pictures, owner_event, fix_item=None):
    """Keep his recorded words and both pictures across Design Versions; never issue a version pass."""
    if answer not in ('yes', 'no') or not owner_event.get('tsn') or not (
            owner_event.get('ownerSaid') or owner_event.get('byCard')):
        raise ValueError('an answer needs his recorded words (OWNER event)')
    if not pictures or not all(text(p) for p in pictures):
        raise ValueError('an answer needs the pictures from his walk')
    if answer == 'no':
        import maturation as M
        result = M.read_walk_result(str(root), mod)
        if not fix_item or fix_item not in (result.get('data') or {}).get('fix', []):
            raise ValueError('his no needs the live fixer item in the walk result fix list')
    tt, grants = current(root, mod)
    if check not in grants:
        raise ValueError('check has no standing TO HIS EYE question')
    g = grants[check]
    pair = dict(mod=mod, version=tt.get('version'), check=check, question=g['question'], answer=answer,
                owner_event=owner_event['tsn'], owner_words=owner_event.get('ownerSaid') or owner_event.get('byCard'),
                pictures=list(dict.fromkeys(g['pictures'] + pictures)), grant=g, fix_item=fix_item)
    p = Path(root) / 'design/concepts' / mod / REFERENCE_FILE
    with p.open('a') as f:
        f.write(json.dumps(pair, ensure_ascii=False, sort_keys=True) + '\n')
    # The answer resolves this check, while his existing walk result still owns the version verdict.
    import build_match as BM
    source = BM.carried_rows(str(root), mod)[check]
    answered = dict(source, verdict='PASS' if answer == 'yes' else 'FAIL',
                    outcome='SUCCESS' if answer == 'yes' else 'MOD FAILURE',
                    human_answer=pair, at=dt.datetime.now(dt.timezone.utc).isoformat())
    if answer == 'no':
        answered.update({'class': 'MOD', 'owner': fix_item})
    base = Path(root) / 'design/concepts' / mod / 'version/in_game'
    _, directory = max((int(v.name[6:]), v) for v in base.glob('visit_*') if v.name[6:].isdigit())
    with (directory / 'rows.jsonl').open('a') as f:
        f.write(json.dumps(answered, ensure_ascii=False, sort_keys=True) + '\n')
    return pair


def stop_check(env):
    import subprocess
    import time_budget
    stop = subprocess.run([sys.executable, str(HERE / 'control.py'), 'hook'], env=env,
                          capture_output=True, text=True, timeout=time_budget.CALL_S)
    if stop.returncode or stop.stdout.strip():
        raise ValueError('stop order: ' + (stop.stdout or stop.stderr).strip())


def main(argv=None, *, root=ROOT, env=None):
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest='verb', required=True)
    check = sub.add_parser('check'); check.add_argument('row')
    show = sub.add_parser('show'); show.add_argument('mod', nargs='?')
    grant = sub.add_parser('grant'); grant.add_argument('mod'); grant.add_argument('check')
    grant.add_argument('--details', required=True); grant.add_argument('--judge')
    answer = sub.add_parser('answer'); answer.add_argument('mod'); answer.add_argument('check')
    answer.add_argument('--answer', choices=('yes', 'no'), required=True)
    answer.add_argument('--owner-event', required=True); answer.add_argument('--pictures', nargs='+', required=True)
    answer.add_argument('--fix-item')
    a = p.parse_args(argv)
    env = os.environ if env is None else env
    try:
        if a.verb == 'check':
            errors = row_errors(json.loads(Path(a.row).read_text()))
            if errors:
                raise ValueError('; '.join(errors))
            print('TO HIS EYE eligible')
            return 0
        if a.verb == 'show':
            if not a.mod:
                print('\n'.join(counts(root)))
            else:
                tt, grants = current(root, a.mod)
                print('%s %s: TO HIS EYE %d' % (a.mod, tt.get('version'), len(grants)))
                for key, g in grants.items():
                    print('\n'.join(walk_lines(key, g)))
            return 0
        stop_check(env)
        if a.verb == 'answer':
            import concept_tree as CT
            event = CT.owner_events(str(root)).get(str(a.owner_event), {})
            pair = keep_answer(root, a.mod, a.check, a.answer, a.pictures, event, a.fix_item)
            print('RECORDED answer %s: %s; publish design/concepts/%s/%s and the latest visit rows.jsonl' % (
                a.answer, pair['question'], a.mod, REFERENCE_FILE))
            return 0
        import build_match as BM
        import live_kinds as LK
        source = BM.carried_rows(str(root), a.mod).get(a.check)
        if not source:
            raise ValueError('check has no recorded row')
        details = json.loads(Path(a.details).read_text())
        if a.judge:
            import judge_beside as JB
            candidates = [v for v in JB.read_sealed_verdicts(str(root), a.mod)
                          if v.get('look_id') == a.judge and JB.valid_seal(v) and not v.get('void')]
            if not candidates:
                raise ValueError('judge verdict has no valid seal')
            verdict = candidates[-1]
            entries = [g for g in verdict.get('to_his_eye', []) if g.get('check') == a.check]
            if not entries:
                raise ValueError('judge did not grant TO HIS EYE to this check')
            details = entries[-1]
            for key in SOURCE_FIELDS:
                if details.get(key) != source.get(key):
                    raise ValueError('judge seal does not match the current ' + key)
            run = (verdict.get('judge_session') or {}).get('session_id')
            g = make_grant(a.check, source, details, 'judge', run)
        else:
            import conductor_acts as CA
            ok, why = CA.conductor_window(env)
            if not ok:
                raise ValueError('only the Conductor window or a sealed judge grants: ' + why)
            run = env.get('CODEX_SESSION_ID') or env.get('CLAUDE_SESSION_ID') or env.get('CLAUDE_CODE_SESSION_ID')
            if not run:
                raise ValueError('Conductor run identity is missing')
            g = make_grant(a.check, source, details, 'conductor', run)
        row = dict(source, verdict=WORD, outcome=WORD, to_his_eye=g,
                   at=dt.datetime.now(dt.timezone.utc).isoformat())
        # A grant cannot erase an unresolved history row or a standing mod failure on this build.
        base = Path(root) / 'design/concepts' / a.mod / 'version/in_game'
        visits = sorted((int(x.name[6:]), x) for x in base.glob('visit_*') if x.name[6:].isdigit())
        if not visits:
            raise ValueError('no visit exists')
        n, directory = visits[-1]
        runs = BM.check_runs(str(root), a.mod, n).get(a.check, [])
        table = json.loads((Path(root) / 'design/concepts' / a.mod / 'version/test_table.json').read_text())
        reading = LK.reading(table.get('tests', {}).get(a.check), runs + [(n, row)])
        if reading and (reading.get('count') in LK.HOLDS or reading.get('mod')):
            raise ValueError('check history has an automated result still owed: ' + '; '.join(reading['why']))
        with (directory / 'rows.jsonl').open('a') as f:
            f.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + '\n')
        print('RECORDED TO HIS EYE %s %s: %s; publish %s' % (a.mod, a.check, g['question'], directory / 'rows.jsonl'))
        return 0
    except (ValueError, OSError) as e:
        print('REFUSED: ' + str(e))
        return 2


if __name__ == '__main__':
    sys.exit(main())
