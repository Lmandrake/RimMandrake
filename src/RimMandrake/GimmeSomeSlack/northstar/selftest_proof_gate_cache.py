"""Commit-scoped proof gate: fixtures never call a game or write live scratch."""
import contextlib
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
from unittest.mock import patch

import proof_all as P


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()


@contextlib.contextmanager
def fixture(red=(), unmeasured=()):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'repo'
        root.mkdir()
        git(root, 'init', '-q')
        git(root, 'config', 'user.email', 'fixture@example.invalid')
        git(root, 'config', 'user.name', 'Fixture')
        (root / 'input').write_text('one')
        git(root, 'add', 'input')
        git(root, 'commit', '-qm', 'one')
        scratch = Path(tmp) / 'scratch'
        scratch.mkdir()
        calls = []

        def gate():
            calls.append('gate')
            spec = scratch / 'scenes_design.json'
            spec.write_text('{"scenes": []}')
            return dict(red=list(red), unmeasured=list(unmeasured), steps={'fixture': {'exit': 0}},
                        spec_posix=str(spec), spec_win='Z:\\scratch\\scenes_design.json')

        with patch.object(P.V, 'REPO', str(root)), patch.object(P, 'SCRATCH_POSIX', str(scratch)), \
                patch.object(P, 'SCRATCH_WIN', 'Z:\\scratch'), patch.object(P, 'offline_gate', gate):
            yield root, scratch, calls


def live(*args):
    """Stop exactly at Proof construction; reaching this sentinel proves preflight permitted the run."""
    with patch.object(P, 'Proof', side_effect=RuntimeError('PROOF START')), contextlib.redirect_stdout(io.StringIO()):
        try:
            return P.main(['--live', *args])
        except RuntimeError as e:
            assert str(e) == 'PROOF START', str(e)
            return 'proof'


def t_same_clean_commit_reuses_gate():
    with fixture() as (root, scratch, calls):
        first = P.prepared_offline_gate(prepare=True)
        assert first['red'] == []
        assert Path(first['spec_posix']).read_text() == '{"scenes": []}'
        (scratch / 'scenes_design.json').write_text('later unrelated generation')
        assert P.prepared_offline_gate(prepare=True) == first
        assert live() == 'proof'
        assert calls == ['gate'], calls
        assert git(root, 'rev-parse', 'HEAD') in first['spec_posix']


def t_changed_inputs_cannot_reuse_gate():
    with fixture() as (root, scratch, calls):
        first = P.prepared_offline_gate(prepare=True)
        (root / 'input').write_text('two')
        assert live() == 1
        P.prepared_offline_gate(prepare=True)  # dirty checks run, but do not overwrite the committed result
        assert calls == ['gate', 'gate']
        (root / 'input').write_text('one')
        assert live() == 'proof'
        (root / 'untracked').write_text('uncommitted input')
        assert live() == 1
        (root / 'untracked').unlink()
        (root / 'input').write_text('two')
        git(root, 'add', 'input')
        git(root, 'commit', '-qm', 'two')
        assert live() == 1
        second = P.prepared_offline_gate(prepare=True)
        assert second['spec_posix'] != first['spec_posix']
        assert live() == 'proof'
        Path(second['spec_posix']).write_text('changed spec')
        assert live() == 1
        P.prepared_offline_gate(prepare=True)
        Path(second['spec_posix']).unlink()
        assert live() == 1
    with fixture() as (root, scratch, calls):
        original = P.offline_gate
        def changing_gate():
            result = original()
            (root / 'input').write_text('changed during gate')
            return result
        with patch.object(P, 'offline_gate', changing_gate):
            P.prepared_offline_gate(prepare=True)
        (root / 'input').write_text('one')
        assert live() == 1


def t_live_requires_prepared_gate():
    with fixture() as (root, scratch, calls):
        assert live() == 1
        assert calls == [], calls
        with contextlib.redirect_stdout(io.StringIO()):
            assert P.main(['--offline-gate']) == 0
        assert live() == 'proof'
        assert calls == ['gate']
        replies = type('Reply', (), {'returncode': 1, 'stdout': 'GATE_JSON {"red": ["not prepared"], "steps": {}}\n'})()
        with patch.object(P.subprocess, 'run', return_value=replies) as run:
            assert P.offline_gate_from_windows()['red'] == ['not prepared']
        assert '--cached-gate' in run.call_args.args[0]
        assert '--offline-gate' not in run.call_args.args[0]


def t_cached_red_stays_red():
    with fixture(red=['validation:broken']) as (root, scratch, calls):
        P.prepared_offline_gate(prepare=True)
        assert live() == 1
        assert live('--allow-red', 'broken') == 'proof'
        assert live() == 1
        assert P.prepared_offline_gate()['red'] == ['validation:broken']
        assert calls == ['gate']
    with fixture(unmeasured=['cannot read']) as (root, scratch, calls):
        with contextlib.redirect_stdout(io.StringIO()):
            assert P.main(['--offline-gate']) != 0
        assert live() == 1
        assert calls == ['gate']


def main():
    bad = 0
    for test in (t_same_clean_commit_reuses_gate, t_changed_inputs_cannot_reuse_gate,
                 t_live_requires_prepared_gate, t_cached_red_stays_red):
        try:
            test()
            print('PASS', test.__name__)
        except Exception as exc:
            bad += 1
            print('FAIL', test.__name__, type(exc).__name__, str(exc))
    return bool(bad)


if __name__ == '__main__':
    raise SystemExit(main())
