#!/usr/bin/env python3
"""Exact committed resolutions for investigator-observed replay conflicts; no check waiver."""
import hashlib
import json
import re

MARKER = 'Publish-resolves-replay'


def entry(P, top, rev, path):
    text = P.out(top, 'ls-tree', rev, '--', path)
    if not text:
        return {'blob': None, 'mode': None}
    mode, kind, blob = text.split('\t', 1)[0].split()
    if kind != 'blob':
        raise P.Refuse('replay resolution needs a file: ' + path)
    return {'blob': blob, 'mode': mode}


def snapshot(P, top, up, head, paths, reason):
    return {'origin_revision': P.out(top, 'rev-parse', up), 'head_revision': P.out(top, 'rev-parse', head),
            'paths': {p: {'origin': entry(P, top, up, p), 'head': entry(P, top, head, p), 'reason': reason}
                      for p in paths}}


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('duplicate key: ' + key)
        result[key] = value
    return result


def load(P, path):
    try:
        with open(path, encoding='utf-8') as file:
            doc = json.load(file, object_pairs_hook=_unique)
    except (OSError, ValueError) as exc:
        raise P.Refuse('cannot read replay resolution manifest: ' + str(exc)) from exc
    if not isinstance(doc, dict) or set(doc) != {'origin_revision', 'head_revision', 'paths'}:
        raise P.Refuse('replay resolution needs origin_revision, head_revision and paths')
    for key in ('origin_revision', 'head_revision'):
        if not re.fullmatch(r'[0-9a-f]{40}', str(doc[key])):
            raise P.Refuse('replay resolution revision must be a full commit SHA')
    if not isinstance(doc['paths'], dict) or not doc['paths']:
        raise P.Refuse('replay resolution needs named paths')
    for name, row in doc['paths'].items():
        if not isinstance(name, str) or name.startswith('/') or '\\' in name or any(
                part in ('', '.', '..', '.git') for part in name.split('/')):
            raise P.Refuse('replay resolution path must be repository-relative')
        if not isinstance(row, dict) or set(row) != {'origin', 'head', 'reason'} or not isinstance(
                row['reason'], str) or not row['reason'].strip():
            raise P.Refuse('replay resolution needs both snapshots and a reason: ' + name)
        for side in ('origin', 'head'):
            value = row[side]
            if not isinstance(value, dict) or set(value) != {'blob', 'mode'} or not (
                    value == {'blob': None, 'mode': None} or
                    re.fullmatch(r'[0-9a-f]{40}', str(value.get('blob'))) and value.get('mode') in
                    ('100644', '100755', '120000')):
                raise P.Refuse('invalid replay resolution blob/mode: ' + name)
    digest = hashlib.sha256(json.dumps(doc, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return doc, digest


def compare(P, top, doc, up, head):
    if not P.is_ancestor(top, doc['origin_revision'], up):
        raise P.Refuse('the observed replay origin is not an ancestor of current origin')
    for path, row in doc['paths'].items():
        for side, observed, current in (('origin', doc['origin_revision'], up), ('head', doc['head_revision'], head)):
            if entry(P, top, observed, path) != row[side] or entry(P, top, current, path) != row[side]:
                raise P.Refuse('the observed %s replay blob/mode changed: %s; reconcile again' % (side, path))


def resolve(P, top, up, head, local, tree, paths, manifest):
    if not manifest:
        raise P.ReplayConflict(local, paths)
    doc, digest = load(P, manifest)
    compare(P, top, doc, up, head)
    owned = set(P.out(top, 'diff-tree', '--no-commit-id', '--name-only', '-r', local + '^', local).splitlines())
    if not set(paths) <= set(doc['paths']) or not set(paths) <= owned:
        raise P.Refuse('replay resolution does not cover exactly the encountered local conflict paths: ' + ', '.join(paths))
    return P.take_side(top, tree, head, head, paths), digest


def validate(P, top, head, up, manifest):
    found = [line.split(': ', 1)[1] for line in P.out(top, 'log', '--format=%B', up + '..' + head).splitlines()
             if line.startswith(MARKER + ': ')]
    if not found:
        return
    if not manifest:
        raise P.Refuse('a resolved replay candidate needs its original --resolve-replay manifest')
    doc, digest = load(P, manifest)
    if any(value != digest for value in found):
        raise P.Refuse('the replay resolution manifest changed after candidate construction')
    compare(P, top, doc, up, head)
