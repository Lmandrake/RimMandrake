"""Offline regressions for keeper attempts, summaries and recapture."""
import contextlib
import io
import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

import scene_sitting as sitting
import scene_sitting_recapture as recapture
import scene_sitting_run as runner


class SittingTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.report = self.root / 'sitting.jsonl'
        self.rows = runner.MANIFEST['Pyrelands'][:2]
        self.sid = self.rows[0][1]
        self.attempts = []
        self.stage = True
        self.save = True
        self.verdict = 'PASS'
        self.timeout = set()
        self.enterContext(patch.dict(runner.MANIFEST, Pyrelands=self.rows))
        self.enterContext(patch.object(sys, 'path', sys.path.copy()))
        self.enterContext(contextlib.redirect_stdout(io.StringIO()))

    def subprocess(self, cmd, **kwargs):
        if cmd[0] == 'wslpath':
            return subprocess.CompletedProcess(cmd, 0, str(self.root), '')
        tool = Path(cmd[1]).stem
        if tool == 'scene_sitting':
            self.attempts.append(cmd[cmd.index('--label') + 1])
        if tool in self.timeout:
            raise subprocess.TimeoutExpired(cmd, kwargs['timeout'], output=b'partial output')
        if tool != 'scene_sitting':
            return subprocess.CompletedProcess(cmd, 0, '', '')

        def bridge(client, tool, params, check=True):
            if tool == 'rimworld/save_game' and self.save:
                (self.root / (params['saveName'] + '.rws')).write_bytes(b'keeper')
            return {}

        def script(*args, **kwargs):
            out = sys.argv[sys.argv.index('--out') + 1]
            (self.root / out.split('\\')[-1]).write_text(json.dumps({'rows': [{'status': self.verdict}]}))
            if self.stage:
                sitting.rb.RimBridge.call(object(), 'jawa/safe_advance', {'ticks': 1})

        argv = cmd[1:]
        argv[argv.index('--report') + 1] = str(self.report)
        stream = io.StringIO()
        with patch.object(sys, 'argv', argv), patch.object(runpy, 'run_path', script), \
                patch.object(sitting.rb.RimBridge, 'call', bridge), \
                patch.dict(sys.modules, game_paths=Mock(SAVES=self.root)), \
                patch.object(sitting, 'time', Mock(time=Mock(side_effect=range(0, 10000, 10)))), \
                contextlib.redirect_stdout(stream):
            rc = sitting.main()
        return subprocess.CompletedProcess(cmd, rc, stream.getvalue(), '')

    def manifest(self, *args):
        with patch.object(subprocess, 'run', self.subprocess), \
                patch.object(sys, 'argv', ['run', 'Pyrelands', '--shots', str(self.root), *args]):
            runner.main()

    def summary(self):
        def local_open(path, *args, **kwargs):
            return (self.root / Path(path).name).open(*args, **kwargs)

        def exists(path):
            return (self.root / Path(path).name).is_file()

        with patch.object(sys, 'argv', ['sum', 'Pyrelands']), patch('builtins.open', local_open), \
                patch('os.path.exists', exists):
            runpy.run_path(str(Path(runner.__file__).with_name('scene_sitting_sum.py')))
        return json.loads((self.root / 'sum_Pyrelands.json').read_text())[0]

    def test_hold_without_save_retries_and_is_unstaged(self):
        self.save = False
        self.manifest('--only', self.sid)
        self.assertFalse(self.summary()['staged'])
        self.assertEqual(len(self.attempts), 2)
        self.assertTrue(json.loads(self.report.read_text().splitlines()[0])['triggered'])

    def test_timeout_logs_and_continues(self):
        self.timeout = {'scene_sitting', 'rimbridge_client', 'game_instance'}
        self.manifest()
        self.assertEqual(self.attempts, [row[1] + ' try ' + str(t) for row in self.rows for t in (1, 2)])
        log = (self.root / 'logs' / (self.sid + '_try1.log')).read_text()
        self.assertIn('partial output', log)
        self.assertIn('timeout', log.lower())
        self.assertIn('game_instance.py', log)
        self.assertEqual(self.summary()['tries'], 2)

    def test_reload_timeout(self):
        self.timeout = {'northstar_site'}
        self.manifest()
        self.assertEqual(self.attempts, [])
        self.assertEqual(len(self.report.read_text().splitlines()), 4)

    def test_rerun_keeps_claims_with_keeper(self):
        self.manifest('--only', self.sid)
        self.verdict = 'FAIL'
        self.stage = False
        self.manifest('--only', self.sid)
        summary = self.summary()
        self.assertTrue(summary['staged'])
        self.assertEqual(summary['tries'], 3)
        self.assertEqual(summary['claims'][0][1], 'PASS')

    def recapture(self, verified):
        self.report.write_text(json.dumps({'label': self.sid + ' try 2', 'triggered': True,
                                           'hold': {'save': r'D:\Saves\keeper_try2.rws', 'save_bytes': 6}}) + '\n')
        with patch.object(sys, 'argv', ['recapture', 'Pyrelands']), \
                patch.object(recapture, 'pads', return_value={r[3][-3].split(",")[0]: (70, 70) for r in self.rows}), \
                patch.object(recapture.V, 'Bridge') as bridge, \
                patch.object(recapture.T, 'load_site', return_value={'verified': verified}) as load, \
                patch('builtins.open', lambda path, *a, **kw: (self.root / Path(path).name).open(*a, **kw)):
            recapture.main()
        self.assertEqual(load.call_count, 1)
        self.assertEqual(load.call_args.kwargs['name'], 'keeper_try2')
        self.assertEqual(load.call_args.args[1], 'pyrelands')
        return [c.args[0] for c in bridge.return_value.call.call_args_list]

    def test_recapture_retry(self):
        self.assertIn('rimworld/take_screenshot', self.recapture(True))

    def test_failed_load_skips_capture(self):
        self.assertEqual(self.recapture(False), [])


if __name__ == '__main__':
    unittest.main()
