#!/usr/bin/env python3
"""The form of a TO HIS EYE grant: a check that only the user can judge. live_kinds.py refuses a row with a bad one.
Tests: selftest_to_his_eye.py."""
import math

WORD = 'TO HIS EYE'
SOURCE_FIELDS = ('mod_sha', 'built_by', 'program_readings', 'open_errors', 'cause_known')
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
