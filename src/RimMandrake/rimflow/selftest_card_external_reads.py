#!/usr/bin/env python3
"""Actual Git/card fixtures for external declared reads; no game or SDK mutation."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import report_cards as R
import probe_result as P

READS = 0

class Cases(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='card-external-')
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)
        self.root = self.home/'repo'
        self.root.mkdir()
        self.git('init', '-q')
        self.core = self.root/'src/core.cs'
        self.core.parent.mkdir()
        self.core.write_text('native version one')
        self.git('add', '-A'); self.git('commit', '-qm', 'source one')
        self.a = self.git('rev-parse', 'HEAD').strip()
        (self.root/'unrelated.txt').write_text('unrelated')
        self.git('add', '-A'); self.git('commit', '-qm', 'unrelated change')
        self.b = self.git('rev-parse', 'HEAD').strip()
        self.core.write_text('native version two')
        self.git('add', '-A'); self.git('commit', '-qm', 'source two')
        self.c = self.git('rev-parse', 'HEAD').strip()
        self.native = self.home/'Native/CompHatcher.cs'
        self.native.parent.mkdir(); self.native.write_text('actual external source fixture')
    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.root), '-c', 'user.name=fixture', '-c', 'user.email=fixture@example.invalid', '-c', 'commit.gpgsign=false', *args], check=True, capture_output=True, text=True).stdout
    def delta(self, paths):
        read = R.git_touched(str(self.root), paths)
        def counted(a, b):
            global READS
            READS += 1
            return read(a, b)
        return counted
    def test_external_source_is_conservatively_touched(self):
        peer = self.home/'repo-native/CompHatcher.cs'
        peer.parent.mkdir(); peer.write_text('shared prefix is still outside')
        for path in (str(self.native), str(peer), str(self.home/'missing.cs'), '../Native/CompHatcher.cs', r'D:\RimWorld\SDK\CompHatcher.cs', r'\\native\SDK\CompHatcher.cs'):
            with self.subTest(path=path):
                self.assertIs(self.delta([path])(self.a, self.b), True)
        self.assertIs(self.delta([str(self.native), 'src/core.cs'])(self.a, self.b), True)
    def test_absolute_internal_paths_follow_the_actual_diff(self):
        for path in ('src/core.cs', str(self.core), str(self.root/'src/../src/core.cs')):
            with self.subTest(path=path):
                self.assertIs(self.delta([path])(self.a, self.b), False)
                self.assertIs(self.delta([path])(self.b, self.c), True)
        self.assertIs(self.delta(['src'])(self.b, self.c), True)
        self.core.unlink(); self.git('add', '-A'); self.git('commit', '-qm', 'remove source')
        deleted = self.git('rev-parse', 'HEAD').strip()
        self.assertIs(self.delta([str(self.core)])(self.c, deleted), True)
    def test_present_untracked_and_ignored_inputs_are_not_carried(self):
        untracked = self.root/'generated.cs'; untracked.write_text('unversioned source')
        ignored = self.root/'engine.sdk'; ignored.write_text('ignored source')
        (self.root/'.gitignore').write_text('*.sdk\n')
        for path in (str(untracked), 'generated.cs', str(ignored), 'engine.sdk'):
            self.assertIs(self.delta([path])(self.a, self.b), True)
    def test_python_bytecode_cache_under_a_declared_folder_is_not_an_input(self):
        # 2026-12-12: the dispatcher clone held ignored __pycache__ folders under declared read folders
        # (src/RimMandrake/WreckedMachines/__pycache__/). Each one read as an unversioned input, so a completed card
        # read open on every later commit, the program completed it again, and that commit opened the other mod's
        # card: 216 completion commits in 3 hours (WreckedMachines Blind challenge, ExplosiveKnockback Offline build).
        (self.root/'.gitignore').write_text('__pycache__/\n*.pyc\n*.sdk\n')
        self.git('add', '-A'); self.git('commit', '-qm', 'ignore bytecode')
        base = self.git('rev-parse', 'HEAD').strip()
        (self.root/'unrelated2.txt').write_text('unrelated')
        self.git('add', '-A'); self.git('commit', '-qm', 'unrelated change two')
        head = self.git('rev-parse', 'HEAD').strip()
        cache = self.root/'src/__pycache__'; cache.mkdir(); (cache/'tool.cpython-314.pyc').write_bytes(b'x')
        (self.root/'src/loose.pyc').write_bytes(b'x')
        self.assertIs(self.delta(['src'])(base, head), False)
        self.assertIs(self.delta(['src/core.cs', 'src'])(base, head), False)
        ignored = self.root/'src/engine.sdk'
        ignored.write_text('ignored source beside the cache')
        self.assertIs(self.delta(['src'])(base, head), True)
        ignored.unlink()
        (self.root/'src/generated.cs').write_text('unversioned source beside the cache')
        self.assertIs(self.delta(['src'])(base, head), True)
    def test_linked_input_is_not_mistaken_for_versioned_content(self):
        link = self.root/'linked.cs'; link.symlink_to(self.native)
        self.git('add', 'linked.cs'); self.git('commit', '-qm', 'tracked link')
        head = self.git('rev-parse', 'HEAD').strip()
        self.assertIs(self.delta(['linked.cs'])(head, head), True)
    def test_empty_and_missing_managed_folders_are_not_the_whole_tree(self):
        for paths in ([], ['design/concepts/Example/version/in_game']):
            self.assertIs(self.delta(paths)(self.a, self.c), False)
    def test_unknown_refs_stay_could_not_look_for_every_read_class(self):
        bad = 'f'*40
        for paths in ([], ['src/core.cs'], [str(self.native)], [str(self.native), 'src/core.cs']):
            for a, b in ((bad, self.b), (self.a, bad)):
                result = self.delta(paths)(a, b)
                self.assertIsInstance(result, P.Answer)
                self.assertEqual(result.kind, 'could_not_look')
    def test_different_native_drives_are_external_not_a_crash(self):
        with patch.object(R.os.path, 'commonpath', side_effect=ValueError('different native drives')):
            self.assertIs(self.delta([str(self.native)])(self.a, self.b), True)

    def test_git_failure_is_not_converted_to_a_reread(self):
        with patch.object(R.subprocess, 'run', side_effect=OSError('fixture Git unavailable')):
            result = self.delta([str(self.native)])(self.a, self.b)
        self.assertEqual(result.kind, 'could_not_look')
        result = R.git_touched(str(self.home), [str(self.native)])(self.a, self.b)
        self.assertEqual(result.kind, 'could_not_look')
    def test_card_reopens_across_commits_but_current_completion_stands(self):
        rec = {'version':'0.1.0'}
        R.complete_card(rec, 'offline_build', {'met':True}, self.a, 1)
        self.assertEqual(R.card_state(rec, 'offline_build', self.b, self.delta([str(self.native)]))[0], R.OPEN)
        self.assertEqual(R.card_state(rec, 'offline_build', self.b, self.delta([str(self.core)]))[0], R.COMPLETE)
        self.assertEqual(R.card_state(rec, 'offline_build', self.a, self.delta([str(self.native)]))[0], R.COMPLETE)
        self.assertEqual(R.card_state(rec, 'offline_build', 'f'*40, self.delta([str(self.native)]))[0], R.CNL)


def t_external_reads_stay_open():
    return unittest.TestSuite(Cases(name) for name in ('test_external_source_is_conservatively_touched', 'test_present_untracked_and_ignored_inputs_are_not_carried', 'test_python_bytecode_cache_under_a_declared_folder_is_not_an_input', 'test_linked_input_is_not_mistaken_for_versioned_content'))
def t_versioned_reads_use_the_real_delta():
    return unittest.TestSuite(Cases(name) for name in ('test_absolute_internal_paths_follow_the_actual_diff', 'test_empty_and_missing_managed_folders_are_not_the_whole_tree', 'test_unknown_refs_stay_could_not_look_for_every_read_class', 'test_git_failure_is_not_converted_to_a_reread', 'test_different_native_drives_are_external_not_a_crash'))
def t_current_completion_and_unknowns_keep_their_contract():
    return unittest.TestSuite([Cases('test_card_reopens_across_commits_but_current_completion_stands')])
def main():
    result = unittest.TextTestRunner(verbosity=2).run(unittest.TestSuite([t_external_reads_stay_open(), t_versioned_reads_use_the_real_delta(), t_current_completion_and_unknowns_keep_their_contract()]))
    print('card external reads worst=%d limit=0 cases=%d methods=%d' % (len(result.failures)+len(result.errors), READS, result.testsRun))
    return int(not result.wasSuccessful())
if __name__ == '__main__':
    raise SystemExit(main())
