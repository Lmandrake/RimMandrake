#!/usr/bin/env python3
"""Actual merge-tree conflicts resolved from exact committed snapshots; isolated remotes only."""
import json
import os
import shutil
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_publish as S
import publish as P

PATHS = ('a.py', 'b.py', 'table.json', 'red_seen.json')


def fixture():
    d, a, b = S.world()
    for path in PATHS:
        S.write(a, path, 'base\n')
    S.sh(a, 'add', *PATHS)
    S.sh(a, 'commit', '-qm', 'base source and generated records')
    S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
    S.sh(b, 'fetch', '-q')
    S.sh(b, 'reset', '--hard', 'origin/main')
    for path in PATHS:
        S.write(a, path, 'reconciled source and current evidence\n')
        S.write(b, path, 'independent origin fix\n')
    S.sh(a, 'add', *PATHS)
    S.sh(a, 'commit', '-qm', 'our repair includes the independent behavior')
    S.sh(b, 'add', *PATHS)
    S.sh(b, 'commit', '-qm', 'independent prior fix')
    S.sh(b, 'push', '-q', 'origin', 'HEAD:main')
    S.sh(a, 'fetch', '-q')
    return d, a, b


def refuse(fn):
    try:
        fn()
    except P.Refuse:
        return
    raise AssertionError('an unobserved resolution was accepted')


def controls():
    import publish_replay_resolution as R
    import tip_eject as E
    count = 0
    for fault in ('missing', 'changed-origin', 'changed-head', 'uncommitted', 'changed-manifest',
                  'missing-manifest', 'peer', 'deletion', 'mode', 'prepared-change', 'land', 'duplicate', 'escape'):
        d, a, b = fixture()
        try:
            up, head = S.sh(a, 'rev-parse', 'origin/main'), S.sh(a, 'rev-parse', 'HEAD')
            if fault == 'deletion':
                S.sh(a, 'rm', PATHS[0])
                S.sh(a, 'commit', '-qm', 'reconciled deletion')
                head = S.sh(a, 'rev-parse', 'HEAD')
            if fault == 'mode':
                S.sh(a, 'update-index', '--chmod=+x', PATHS[0])
                S.sh(a, 'commit', '-qm', 'reconciled executable mode')
                head = S.sh(a, 'rev-parse', 'HEAD')
            doc = R.snapshot(P, a, up, head, PATHS, 'reviewed committed reconciliation')
            if fault == 'missing':
                del doc['paths'][PATHS[0]]
            if fault in ('changed-origin', 'peer'):
                target = PATHS[0] if fault == 'changed-origin' else 'peer.txt'
                S.peer_push(b, target, 'new upstream bytes\n')
                S.sh(a, 'fetch', '-q')
                up = S.sh(a, 'rev-parse', 'origin/main')
            if fault == 'changed-head':
                S.write(a, PATHS[0], 'later local edit\n')
                S.sh(a, 'add', PATHS[0])
                S.sh(a, 'commit', '-qm', 'later local edit')
                head = S.sh(a, 'rev-parse', 'HEAD')
            if fault == 'uncommitted':
                S.write(a, PATHS[0], 'uncommitted resolution\n')
                doc['paths'][PATHS[0]]['head']['blob'] = S.sh(a, 'hash-object', '-w', PATHS[0])
            if fault == 'escape':
                doc['paths']['../outside.py'] = doc['paths'].pop(PATHS[0])
            path = os.path.join(d, 'resolution.json')
            with open(path, 'w') as file:
                text = json.dumps(doc)
                if fault == 'duplicate':
                    text = text[:-1] + ', "paths": {}}'
                file.write(text)
            with patch.object(P, '_REPLAY_RESOLUTION', path, create=True):
                def replay():
                    tip, _ = P.replay(a, up, head, say=lambda _: None)
                    P.validate_replay_resolution(a, tip, up)
                    return tip
                if fault in ('missing', 'changed-origin', 'changed-head', 'uncommitted', 'duplicate', 'escape'):
                    refuse(replay)
                elif fault == 'land':
                    result = P.land(a)
                    assert S.show(a, PATHS[0]) == 'reconciled source and current evidence\n'
                    assert str(result) == S.sh(a, 'rev-parse', 'origin/main')
                else:
                    tip = replay()
                    if fault == 'changed-manifest':
                        doc['paths'][PATHS[0]]['reason'] = 'a different assertion'
                        with open(path, 'w') as file:
                            json.dump(doc, file)
                        refuse(lambda: P.validate_replay_resolution(a, tip, up))
                    elif fault == 'missing-manifest':
                        with patch.object(P, '_REPLAY_RESOLUTION', None):
                            refuse(lambda: P.validate_replay_resolution(a, tip, up))
                    elif fault == 'prepared-change':
                        changed, why = E._apply_onto(a, tip, head, head + '^', [PATHS[0]], 'late prepared edit\n')
                        assert not why, why
                        refuse(lambda: P.validate_replay_resolution(a, changed, up))
                    elif fault == 'peer':
                        assert S.sh(a, 'show', tip + ':peer.txt') == 'new upstream bytes'
                    elif fault == 'deletion':
                        assert R.entry(P, a, tip, PATHS[0])['blob'] is None
                    elif fault == 'mode':
                        assert R.entry(P, a, tip, PATHS[0])['mode'] == '100755'
            count += 1
        finally:
            shutil.rmtree(d)
    from publish_job import _positional_paths
    assert _positional_paths(['--resolve-replay', 'm.json', '-m', 'repair', 'a.py']) == ['a.py']
    return count + 1


def t_observed_resolution():
    import publish_replay_resolution as R
    d, a, b = fixture()
    try:
        up, head = S.sh(a, 'rev-parse', 'origin/main'), S.sh(a, 'rev-parse', 'HEAD')
        manifest = R.snapshot(P, a, up, head, PATHS, 'the committed repair preserves prior behavior and current evidence')
        path = os.path.join(d, 'resolution.json')
        with open(path, 'w') as f:
            json.dump(manifest, f)
        with patch.object(P, '_REPLAY_RESOLUTION', path, create=True):
            tip, _ = P.replay(a, up, head, say=lambda _: None)
            for file in PATHS:
                assert S.sh(a, 'show', tip + ':' + file) == 'reconciled source and current evidence'
            P.validate_replay_resolution(a, tip, up)
        return 4 + controls()
    finally:
        shutil.rmtree(d)


def main():
    try:
        count = t_observed_resolution()
        print('PASS observed-resolution cases=%d worst_lost_paths=0 limit=0' % count)
        return 0
    except Exception as exc:
        print('FAIL observed-resolution %s: %s' % (type(exc).__name__, exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
