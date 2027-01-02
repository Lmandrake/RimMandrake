#!/usr/bin/env python3
"""Isolated automatic-ejection restoration and admission controls; no real remote."""
import json
import os
import shutil
import sys
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import selftest_publish as S
import publish as P
import tip_eject as E

CHECK = 'gate.py'
# The ejecting check is green only on the repaired unit, in a clean environment with a scratch store of its own.
GATE = r'''import os, sys
from pathlib import Path
tmp = os.environ.get('TMPDIR', '')
log = os.environ.get('RM_CONDUCTOR_LOG', '')
ok = (os.environ.get('RM_DOOR_NO_LIVE_READS') == '1' and sys.argv[1:] == ['3']
      and 'RM_ACCOUNT_ROUTE' not in os.environ
      and bool(tmp) and os.path.normpath(log).startswith(os.path.normpath(tmp) + os.sep)
      and Path('feature.py').read_text() == 'fixed\n')
sys.exit(0 if ok else 1)
'''


def fixture(twin=False, check_code=GATE):
    d, a, b = S.world()
    S.write(a, CHECK, check_code)
    S.write(a, P.TREE_CHECKS, json.dumps({'checks': [{'test': CHECK, 'args': [3]}]}))
    S.sh(a, 'add', CHECK, P.TREE_CHECKS)
    S.sh(a, 'commit', '-qm', 'check')
    S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
    S.write(a, 'feature.py', 'broken\n')
    S.sh(a, 'add', 'feature.py')
    S.sh(a, 'commit', '-qm', 'owned feature ' + os.path.basename(d))
    own = S.sh(a, 'rev-parse', 'HEAD')
    original = own
    if twin:
        original = P.subprocess.run(['git', 'commit-tree', S.sh(a, 'rev-parse', 'HEAD^{tree}'), '-p',
                                     S.sh(a, 'rev-parse', 'HEAD^')], cwd=a, input='published equivalent\n',
                                    capture_output=True, text=True, check=True).stdout.strip()
    S.sh(a, 'push', '-q', 'origin', original + ':main')
    S.sh(b, 'fetch', '-q')
    revert, why = E.build(b, original, original, E.message(b, original, CHECK, 'red', None))
    assert not why, why
    S.sh(b, 'push', '-q', 'origin', revert + ':main')
    E.record(P.RM_ROOT, {'commit': original, 'revert': revert, 'tip': original,
                         'patch_id': E.patch_id(a, own), 'check': CHECK, 'checks': [CHECK]})
    S.sh(a, 'fetch', '-q')
    return d, a, b, original, revert


def refuse(fn):
    try:
        fn()
    except P.Refuse:
        return
    raise AssertionError('unsafe restoration was accepted')


def commit(a, path, text):
    S.write(a, path, text)
    S.sh(a, 'add', path)
    S.sh(a, 'commit', '-qm', 'follow-up ' + path)


def controls():
    count = 0
    for fault in ('no-record', 'human-tree', 'foreign', 'no-repair', 'unrelated-only-repair', 'still-red', 'changed-check',
                  'unregistered-check', 'changed-check-args', 'overlap', 'unrelated-peer', 'marker-replay', 'land',
                  'prepared-red', 'diff-error', 'human-later-revert', 'foreign-common-base'):
        check_code = 'import sys; sys.exit(0)\n' if fault in ('no-repair', 'unrelated-only-repair') else GATE
        d, a, b, original, revert = fixture(check_code=check_code)
        try:
            if fault == 'no-record':
                with patch.object(P, 'RM_ROOT', d), patch.object(P, '_RESTORE_EJECTED', revert):
                    refuse(lambda: P.replay(a, revert, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None))
                # The request must be present for the provenance guard to act.
                count += 1
                continue
            if fault == 'human-tree':
                # A real tip-check trailer on an edited tree must not pass provenance.
                S.sh(b, 'reset', '--hard', revert)
                commit(b, 'foreign.txt', 'human change\n')
                S.sh(b, 'commit', '--amend', '-qm', 'forged automatic trailer\n\n' + E.TRAILER + ': ' + original)
                bad = S.sh(b, 'rev-parse', 'HEAD')
                S.sh(b, 'push', '-q', 'origin', 'HEAD:main')
                S.sh(a, 'fetch', '-q')
                E.record(P.RM_ROOT, {'commit': original, 'revert': bad, 'tip': original,
                                     'patch_id': E.patch_id(a, original), 'check': CHECK, 'checks': [CHECK]})
                with patch.object(P, '_RESTORE_EJECTED', bad):
                    refuse(lambda: P.replay(a, bad, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None))
                count += 1
                continue
            if fault == 'foreign-common-base':
                foreign = os.path.join(d, 'foreign')
                S.sh(d, 'clone', '-q', os.path.join(d, 'bare.git'), foreign)
                S.sh(foreign, 'checkout', '-qb', 'work', original)
                commit(foreign, 'feature.py', 'fixed\n')
                with patch.object(P, '_RESTORE_EJECTED', revert):
                    def restore_foreign():
                        candidate, _ = P.replay(foreign, revert, S.sh(foreign, 'rev-parse', 'HEAD'), say=lambda _: None)
                        P.validate_ejected_repair(foreign, candidate, revert)
                    refuse(restore_foreign)
                count += 1
                continue
            if fault == 'foreign':
                # This clone never retained the feature commit.
                head = original + '^'
                with patch.object(P, '_RESTORE_EJECTED', revert):
                    refuse(lambda: P.replay(a, revert, head, say=lambda _: None))
                count += 1
                continue
            if fault == 'unrelated-only-repair':
                commit(a, 'evidence.txt', 'unrelated only\n')
            elif fault != 'no-repair':
                commit(a, 'feature.py', 'wrong\n' if fault == 'still-red' else 'fixed\n')
            if fault == 'changed-check':
                commit(a, CHECK, 'raise SystemExit(0)\n')
            if fault == 'unregistered-check':
                commit(a, P.TREE_CHECKS, '{"checks": []}')
            if fault == 'changed-check-args':
                commit(a, P.TREE_CHECKS, json.dumps({'checks': [{'test': CHECK, 'args': [4]}]}))
            up = revert
            if fault in ('overlap', 'unrelated-peer'):
                peer_path = 'feature.py' if fault == 'overlap' else 'peer.txt'
                # b's HEAD remains before the ejection; use a plumbing child of the revert.
                S.sh(b, 'reset', '--hard', revert)
                commit(b, peer_path, 'peer\n')
                up = S.sh(b, 'rev-parse', 'HEAD')
                S.sh(b, 'push', '-q', 'origin', 'HEAD:main')
                S.sh(a, 'fetch', '-q')
            if fault == 'human-later-revert':
                restored, why = E._apply_onto(b, revert, revert, revert + '^', ['feature.py'], 'human restores feature\n')
                assert not why, why
                removed, why = E._apply_onto(b, restored, original, original + '^', ['feature.py'], 'human removes feature\n')
                assert not why, why
                S.sh(b, 'push', '-q', 'origin', removed + ':main')
                S.sh(a, 'fetch', '-q')
                up = removed
            with patch.object(P, '_RESTORE_EJECTED', revert):
                def run():
                    tip, _ = P.replay(a, up, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None)
                    P.validate_ejected_repair(a, tip, up)
                    return tip
                if fault in ('land', 'prepared-red'):
                    if fault == 'land':
                        landed = P.land(a)
                        assert S.sh(a, 'show', str(landed) + ':feature.py') == 'fixed'
                        assert S.show(a, 'feature.py') == 'fixed\n'
                    else:
                        repaired = S.sh(a, 'rev-parse', 'HEAD')
                        def break_prepared(tip):
                            broken, why = E._apply_onto(a, tip, repaired, original, ['feature.py'], 'late red repair\n')
                            assert not why, why
                            return broken
                        refuse(lambda: P.land(a, prepare=break_prepared))
                        assert S.sh(a, 'ls-remote', 'origin', 'refs/heads/main').split()[0] == revert
                elif fault == 'diff-error':
                    tip, _ = P.replay(a, up, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None)
                    real_run = P.run

                    def fail_diff(top, *args, **kwargs):
                        if args[:2] == ('diff', '--quiet'):
                            return P.subprocess.CompletedProcess(args, 128, '', 'comparison failed')
                        return real_run(top, *args, **kwargs)

                    with patch.object(P, 'run', side_effect=fail_diff):
                        refuse(lambda: P.validate_ejected_repair(a, tip, up))
                elif fault in ('unrelated-peer', 'marker-replay'):
                    tip = run()
                    if fault == 'unrelated-peer':
                        assert S.sh(a, 'show', tip + ':peer.txt') == 'peer'
                    else:
                        # A later origin move replays the existing restoration rather than adding it twice.
                        S.sh(b, 'reset', '--hard', revert)
                        commit(b, 'peer.txt', 'later\n')
                        new_up = S.sh(b, 'rev-parse', 'HEAD')
                        S.sh(b, 'push', '-q', 'origin', 'HEAD:main')
                        S.sh(a, 'fetch', '-q')
                        again, _ = P.replay(a, new_up, tip, say=lambda _: None)
                        P.validate_ejected_repair(a, again, new_up)
                else:
                    refuse(run)
            count += 1
        finally:
            shutil.rmtree(d)
    return count


def cases():
    count = 0
    for twin in (False, True):
        d, a, b, original, revert = fixture(twin)
        try:
            S.write(a, 'feature.py', 'fixed\n')
            S.write(a, 'evidence.txt', 'follow-up\n')
            S.sh(a, 'add', 'feature.py', 'evidence.txt')
            S.sh(a, 'commit', '-qm', 'repair and evidence')
            with patch.object(P, '_RESTORE_EJECTED', revert, create=True), \
                    patch.dict(os.environ, {'RM_ACCOUNT_ROUTE': 'sentinel-live-account-route'}):
                tip, _ = P.replay(a, S.sh(a, 'rev-parse', 'origin/main'), S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None)
                assert S.sh(a, 'show', tip + ':feature.py') == 'fixed'
                P.validate_ejected_repair(a, tip, S.sh(a, 'rev-parse', 'origin/main'))
            count += 1
        finally:
            shutil.rmtree(d)
    from publish_job import _positional_paths
    assert _positional_paths(['--restore-ejected', 'a' * 40, '-m', 'repair', 'owned.py']) == ['owned.py']
    # Co-landed multi-commit ejection: record verification and restoration include all ejected paths.
    d, a, b = S.world()
    try:
        S.write(a, CHECK, GATE)
        S.write(a, P.TREE_CHECKS, json.dumps({'checks': [{'test': CHECK, 'args': [3]}]}))
        S.sh(a, 'add', CHECK, P.TREE_CHECKS)
        S.sh(a, 'commit', '-qm', 'check')
        S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
        unit = 'Made-in-unit: rm-detached-coland-repair-1'
        S.write(a, 'feature.py', 'broken_v1\n')
        S.sh(a, 'add', 'feature.py')
        S.sh(a, 'commit', '-qm', 'part 1\n\n' + unit)
        c1 = S.sh(a, 'rev-parse', 'HEAD')
        S.write(a, 'feature.py', 'broken_v2\n')
        S.write(a, 'helper.py', 'from_c2 = 1\n')
        S.sh(a, 'add', 'feature.py', 'helper.py')
        S.sh(a, 'commit', '-qm', 'part 2\n\n' + unit)
        c2 = S.sh(a, 'rev-parse', 'HEAD')
        S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
        S.sh(b, 'fetch', '-q')
        revert, why = E.build(b, c1, c2, E.message(b, c1, CHECK, 'red', None))
        assert not why, why
        S.sh(b, 'push', '-q', 'origin', revert + ':main')
        E.record(P.RM_ROOT, {'commit': c1, 'revert': revert, 'tip': c2,
                             'patch_id': E.patch_id(a, c1), 'check': CHECK, 'checks': [CHECK]})
        S.sh(a, 'fetch', '-q')
        S.write(a, 'feature.py', 'fixed\n')
        S.sh(a, 'add', 'feature.py')
        S.sh(a, 'commit', '-qm', 'repair co-landed feature')
        with patch.object(P, '_RESTORE_EJECTED', revert, create=True):
            up = S.sh(a, 'rev-parse', 'origin/main')
            tip, _ = P.replay(a, up, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None)
            assert S.sh(a, 'show', tip + ':feature.py') == 'fixed'
            assert S.sh(a, 'show', tip + ':helper.py') == 'from_c2 = 1'
            P.validate_ejected_repair(a, tip, up)
        # Post-ejection upstream edit-and-removal of a c2-only path (helper.py) leaves the same final tree as
        # revert (no apply conflict), so refusal proves record() checks all co-landed paths.
        S.sh(b, 'reset', '--hard', revert)
        commit(b, 'helper.py', 'upstream_decision = 2\n')
        S.sh(b, 'rm', '-q', 'helper.py')
        S.sh(b, 'commit', '-qm', 'human removes helper.py')
        S.sh(b, 'push', '-q', 'origin', 'HEAD:main')
        S.sh(a, 'fetch', '-q')
        with patch.object(P, '_RESTORE_EJECTED', revert, create=True):
            up_changed = S.sh(a, 'rev-parse', 'origin/main')
            refuse(lambda: P.replay(a, up_changed, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None))
        count += 2
    finally:
        shutil.rmtree(d)
    # Co-landed [c1, c2] revert built at tip=c2, then replayed onto c3 (same unit, unrelated path) during land().
    d, a, b = S.world()
    try:
        S.write(a, CHECK, GATE)
        S.write(a, P.TREE_CHECKS, json.dumps({'checks': [{'test': CHECK, 'args': [3]}]}))
        S.sh(a, 'add', CHECK, P.TREE_CHECKS)
        S.sh(a, 'commit', '-qm', 'check')
        S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
        unit = 'Made-in-unit: rm-detached-coland-replay-1'
        S.write(a, 'feature.py', 'broken_v1\n')
        S.sh(a, 'add', 'feature.py')
        S.sh(a, 'commit', '-qm', 'part 1\n\n' + unit)
        c1 = S.sh(a, 'rev-parse', 'HEAD')
        S.write(a, 'feature.py', 'broken_v2\n')
        S.write(a, 'helper.py', 'from_c2 = 1\n')
        S.sh(a, 'add', 'feature.py', 'helper.py')
        S.sh(a, 'commit', '-qm', 'part 2\n\n' + unit)
        c2 = S.sh(a, 'rev-parse', 'HEAD')
        S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
        S.sh(b, 'fetch', '-q')
        base_rev, why = E.build(b, c1, c2, E.message(b, c1, CHECK, 'red', None))
        assert not why, why
        # Meanwhile a 3rd commit from the same unit lands on origin/main before TE.land replays base_rev.
        S.write(a, 'unrelated.py', 'from_c3 = 1\n')
        S.sh(a, 'add', 'unrelated.py')
        S.sh(a, 'commit', '-qm', 'part 3\n\n' + unit)
        S.sh(a, 'push', '-q', 'origin', 'HEAD:main')
        landed, lwhy = E.land(b, base_rev, c2, say=lambda _: None)
        assert not lwhy, lwhy
        E.record(P.RM_ROOT, {'commit': c1, 'revert': landed, 'tip': c2,
                             'patch_id': E.patch_id(a, c1), 'check': CHECK, 'checks': [CHECK]})
        S.sh(a, 'fetch', '-q')
        S.write(a, 'feature.py', 'fixed\n')
        S.sh(a, 'add', 'feature.py')
        S.sh(a, 'commit', '-qm', 'repair replayed co-landed ejection')
        with patch.object(P, '_RESTORE_EJECTED', landed, create=True):
            up = S.sh(a, 'rev-parse', 'origin/main')
            tip, _ = P.replay(a, up, S.sh(a, 'rev-parse', 'HEAD'), say=lambda _: None)
            assert S.sh(a, 'show', tip + ':feature.py') == 'fixed'
            assert S.sh(a, 'show', tip + ':helper.py') == 'from_c2 = 1'
            assert S.sh(a, 'show', tip + ':unrelated.py') == 'from_c3 = 1'
            P.validate_ejected_repair(a, tip, up)
        count += 1
    finally:
        shutil.rmtree(d)
    return count + controls() + 1


def t_ejected_repair():
    return cases()


def main():
    try:
        n = t_ejected_repair()
        print('PASS ejected-repair cases=%d worst_refusal_misses=0 limit=0' % n)
        return 0
    except Exception as exc:
        print('FAIL ejected-repair %s: %s' % (type(exc).__name__, exc))
        return 1


if __name__ == '__main__':
    sys.exit(main())
