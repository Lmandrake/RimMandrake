"""Committed, explicitly nonaccepting observations of one original native phase."""
import ast
import copy
import hashlib
import json
import re


def need(ok, why):
    if not ok:
        raise ValueError(why)


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    ).hexdigest()


def normalized(text):
    return ' '.join(str(text).split())


def contract(root, mod, commit, scene, live_contract):
    import judge_beside as J
    runtime = live_contract.get('phase_observation')
    need(isinstance(runtime, dict) and runtime.get('schema') == 1, 'phase observation descriptor absent')
    frame = J._commit_json(root, commit, 'design/concepts/' + mod + '/version/judge_look_scenes.json')['scenes'][scene]
    saved = frame.get('saved_family', {})
    groups = saved.get('phase_groups')
    need(isinstance(groups, dict) and groups, 'committed phase coverage matrix missing')
    key = runtime.get('group')
    need(key in groups and runtime.get('matrix_sha256') == digest(groups), 'phase group or committed coverage matrix differs')
    group = groups[key]
    bars = group.get('bars')
    checks = group.get('checks')
    states = group.get('states')
    clauses = group.get('clauses')
    producer = group.get('producer')
    support_only = bool(group.get('support_only', False))
    need(
        isinstance(bars, list) and bars and len(set(bars)) == len(bars)
        and set(live_contract.get('bars', [])) == set(bars),
        'phase scope claims an undeclared/full-family bar',
    )
    if not support_only:
        need(set(bars) <= set(frame['bars']), 'phase scope claims an undeclared/full-family bar')
        need(isinstance(checks, list) and checks and set(checks) <= set(saved.get('checks', [])), 'phase actual check IDs missing')
    else:
        need(isinstance(checks, list) and checks, 'phase actual check IDs missing')
    need(
        states == ['before', 'after'] and runtime.get('current_state') == 'after'
        and set(live_contract.get('states', {})) == {'before'},
        'phase original before/after states incomplete',
    )
    table = J._commit_json(root, commit, 'design/concepts/' + mod + '/version/test_table.json')
    tests = table.get('tests', {})
    if isinstance(tests, list):
        tests = {r['id']: r for r in tests}
    bar_rows = table.get('bars', [])
    if isinstance(bar_rows, dict):
        bar_rows = [dict(r, id=k) for k, r in bar_rows.items()]
    by = {b['id']: b for b in bar_rows}
    for check in checks:
        row = tests.get(check, {})
        need(
            row.get('file') == 'src/RimMandrake/' + mod + '/saved_range.py'
            and row.get('entry') == 'read'
            and (support_only or row.get('range_scene') == saved.get('range_scene')),
            'phase check has no actual saved reader binding',
        )
    need(all(bar in by and set(by[bar].get('decides', [])) & set(checks) for bar in bars), 'phase checks do not decide these locked bars')
    words = J._bar_words(root, mod, commit, table, bars)
    need(isinstance(clauses, dict) and set(clauses) == set(bars), 'phase literal clause map differs')
    for bar, quotes in clauses.items():
        need(
            isinstance(quotes, list) and quotes
            and all(isinstance(q, str) and normalized(q) and normalized(q) in normalized(words[bar]) for q in quotes),
            'phase clause is absent from exact locked wording: ' + bar,
        )
    need(
        isinstance(producer, dict)
        and isinstance(producer.get('file'), str)
        and producer['file'].startswith('src/RimMandrake/' + mod + '/')
        and '..' not in producer['file'].split('/')
        and re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*', producer.get('target', '')),
        'phase producer binding absent',
    )
    source = J.git_show_bytes(root, commit, producer['file'])
    need(isinstance(source, bytes) and hashlib.sha256(source).hexdigest() == producer.get('sha256'), 'committed phase producer source changed')
    body = ast.parse(source).body
    for name in producer['target'].split('.'):
        found = [n for n in body if isinstance(n, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name]
        need(len(found) == 1, 'committed producer target absent')
        body = found[0].body
    need(isinstance(found[0], (ast.FunctionDef, ast.AsyncFunctionDef)), 'phase producer target is not a function')
    m = runtime.get('original_map')
    need(
        isinstance(m, dict)
        and all(type(m.get(k)) is int and m[k] >= 0 for k in ('mapId', 'tile'))
        and isinstance(m.get('size'), list) and len(m['size']) == 2
        and all(type(v) is int and v > 0 for v in m['size'])
        and isinstance(m.get('biome'), str) and m['biome'],
        'phase original native map identity incomplete',
    )
    need(isinstance(group.get('observation'), str) and group['observation'].strip(), 'phase observation promise absent')
    return dict(
        schema=1,
        group=key,
        matrix_sha256=runtime['matrix_sha256'],
        checks=copy.deepcopy(checks),
        bars=copy.deepcopy(bars),
        clauses=copy.deepcopy(clauses),
        states=states,
        original_map=copy.deepcopy(m),
        producer=copy.deepcopy(producer),
        regimes=copy.deepcopy(group.get('regimes', [])),
        observation=group['observation'],
        support_only=support_only,
        bar_acceptance=False,
    )


def criteria(phase):
    return {
        bar: (
            'PHASE ONLY — this is an observation of the declared original phase, never acceptance of the complete locked bar. '
            'Inspect only the supplied before/after states: ' + phase['observation']
            + ' Literal locked clause(s), retained as context without claiming unseen regimes: '
            + ' '.join(phase['clauses'][bar])
        )
        for bar in phase['bars']
    }


def matches(record, phase, scene, stamp, build, mod_list):
    import judge_beside as J
    return (
        isinstance(record, dict)
        and J.valid_seal(record)
        and not record.get('void')
        and record.get('kind') == 'phase_observation'
        and record.get('phase_only') is True
        and record.get('bar_acceptance') is False
        and record.get('phase_observation') == phase
        and record.get('scene') == scene
        and record.get('scene_input') == stamp
        and record.get('loaded_build') == build
        and record.get('mod_list_hash') == mod_list
        and set(record.get('scope', [])) == set(phase['bars'])
    )


def reuse(root, mod, phase, scene, stamp, build, mod_list):
    import judge_beside as J
    need(build and mod_list and stamp, 'phase reuse requires native build/list/context')
    for record in reversed(J.read_sealed_verdicts(root, mod)):
        if matches(record, phase, scene, stamp, build, mod_list):
            passed = {r.get('clause') if isinstance(r, dict) else r for r in record.get('passed', record.get('scope', []))}
            return record if record.get('verdict') == 'PASS' and not record.get('refusals') and set(phase['bars']) <= passed else None
    return None
