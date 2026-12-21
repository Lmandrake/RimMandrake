#!/usr/bin/env python3
"""Standing saves: a saved test map stands until a reason of a closed list changes it. Offline, against a fake game and
planted files; no game, no live save. Page: design/specs/2026-12-10-quiet-range/boundary.md, Standing saves."""
import copy
import gzip
import hashlib
import json
import os
import sys
import subprocess
import tempfile
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / 'rimflow'))
import scene_range as R            # noqa: E402
import range_saves as S            # noqa: E402
import save_scan                   # noqa: E402
from selftest_scene_range import Game, spec   # noqa: E402


class BayGame(Game):
    def clear_bay(self, scene, bay): self.calls.append(('clear_bay', scene['name']))
    def add_bay(self, scene, bay): self.calls.append(('add_bay', scene['name'], list(bay['rect'])))


def three():
    s = spec()
    s['scenes'].append(dict(name='later', bars=['d'], disturbs=['none'], size=[10, 10], interferers=['fire']))
    return s


def staged_calls(game):
    return [c[1] for c in game.calls if c[0] == 'stage']


class StandingTests(unittest.TestCase):
    def test_rebuild_only_for_a_reason_of_the_closed_list(self):
        self.assertIsNone(S.rebuild_reason(dict(fingerprint='moved', defs='other', stage_check='RED 9 faults',
                                                scene_code='edited', plan='edited')))
        self.assertEqual(S.rebuild_reason(dict(load_error='Could not load reference'))[0], 'load_failed')
        self.assertEqual(S.rebuild_reason(dict(interferers=['fire: x']))[0], 'interferer')
        self.assertEqual(S.rebuild_reason(dict(placement=['placement: bay quiet changed size']))[0], 'placement')
        self.assertEqual(S.rebuild_reason(dict(missing_mods=['a.b']))[0], 'mod_list')
        self.assertEqual(set(S.REASONS), {'load_failed', 'interferer', 'placement', 'mod_list'})
        self.assertEqual(S.reason_of_stop('SITE: load_failed: the standing save did not load'), 'load_failed')
        self.assertEqual(S.reason_of_stop('SITE: interferer: before fire: [1]'), 'interferer')
        self.assertIsNone(S.reason_of_stop('SITE: before fire: [1]'))
        with self.assertRaises(S.SaveFault):
            S.change({}, 'fingerprint_moved', 'x', 'y', 'z')

    def test_a_standing_save_that_fails_to_load_or_reads_dirty_names_its_reason(self):
        held = R.rehearse(Game(), spec(), 'old')

        class NoLoad(Game):
            def load(self, save): raise RuntimeError('Could not load reference to Thing_X')
        out = R.rehearse(NoLoad(), spec(), 'new', held)
        self.assertEqual(S.reason_of_stop(out['stopped']['why']), 'load_failed')

        class Dirty(Game):
            def advance(self, ticks):
                super().advance(ticks)
                self.state['fires'] = ['Fire1']
        out = R.rehearse(Dirty(), spec(), 'new', held)
        self.assertEqual(S.reason_of_stop(out['stopped']['why']), 'interferer')

    def test_a_changed_scene_restages_only_its_own_bay(self):
        fps = dict(quiet='q1', burn='b1')
        held = R.rehearse(BayGame(), spec(), 'old', bay_fingerprints=fps)
        self.assertEqual(held['bay_revisions'], dict(quiet=1, burn=1))
        game = BayGame()
        out = R.rehearse(game, spec(), 'new', held, bay_fingerprints=dict(quiet='q1', burn='b2'))
        self.assertNotIn('build', [c[0] for c in game.calls])
        self.assertEqual(staged_calls(game), ['burn'])
        self.assertIn(('clear_bay', 'burn'), game.calls)
        self.assertEqual(out['bay_revisions'], dict(quiet=1, burn=2))
        self.assertEqual(out['bay_changes'], dict(kept=['quiet'], restaged=['burn'], added=[]))
        self.assertEqual(out['state'], 'COMPLETE')
        game = BayGame()       # a shared-harness change moves the range fingerprint and no bay fingerprint
        again = R.rehearse(game, spec(), 'newer', out, bay_fingerprints=dict(quiet='q1', burn='b2'))
        self.assertEqual(staged_calls(game), [])
        self.assertEqual(again['revision'], out['revision'])
        # a bay that owns auxiliary maps is not restaged in place: its saved cast is kept and a HARNESS fault is recorded
        aux_held = copy.deepcopy(held)
        aux_held['staged']['burn'] = dict(aux_held['staged']['burn'], data=dict(range_maps=['aux_burn']))
        aux_game = BayGame()
        aux_out = R.rehearse(aux_game, spec(), 'aux-new', aux_held, bay_fingerprints=dict(quiet='q1', burn='b2'))
        self.assertNotIn(('clear_bay', 'burn'), aux_game.calls)
        self.assertEqual(staged_calls(aux_game), [])
        self.assertEqual(aux_out['staged']['burn'], aux_held['staged']['burn'])
        self.assertEqual(aux_out['bay_revisions']['burn'], 1)
        self.assertEqual(aux_out['state'], 'INCOMPLETE')
        self.assertTrue(any(f['scene'] == 'burn' and f['class'] == 'HARNESS' and 'auxiliary maps' in f['why']
                            for f in aux_out['fault_list']))

    def test_a_new_scene_is_placed_beside_the_saved_bays(self):
        held = R.rehearse(BayGame(), spec(), 'old', bay_fingerprints=dict(quiet='q', burn='b'))
        game = BayGame()
        out = R.rehearse(game, three(), 'new', held, bay_fingerprints=dict(quiet='q', burn='b', later='l'))
        self.assertEqual(staged_calls(game), ['later'])
        saved = {b['name']: b['rect'] for b in held['bays']}
        now = {b['name']: b['rect'] for b in out['bays']}
        self.assertEqual({k: now[k] for k in saved}, saved)
        added = [c for c in game.calls if c[0] == 'add_bay']
        self.assertEqual([c[1] for c in added], ['later'])
        pads = [R._padded(b) for b in out['bays']]
        for i, a in enumerate(pads):
            for b in pads[i + 1:]:
                self.assertTrue(a[0] + a[2] <= b[0] or b[0] + b[2] <= a[0] or a[1] + a[3] <= b[1] or b[1] + b[3] <= a[1])
        # a saved bay whose size changed, or a new bay with no room, is the reason placement
        grown = spec()
        grown['scenes'][0]['size'] = [24, 20]
        self.assertTrue(any('quiet' in w for w in R.stable_layout(grown, held['bays'])[1]))
        big = three()
        big['scenes'][2]['size'] = [200, 200]
        why = R.stable_layout(big, held['bays'], {None: (120, 120)})[1]
        self.assertTrue(any('later' in w and 'no room' in w for w in why))

    def test_each_change_writes_a_record(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first = dict(R.rehearse(BayGame(), spec(), 'old', bay_fingerprints=dict(quiet='q', burn='b')), game='Steve1')
            row = S.record_rehearsal(root, 'Example', first, who='BENCH', sizes={None: (120, 120)})
            self.assertEqual([c['reason'] for c in row['changes']], ['first_make'])
            later = dict(R.rehearse(BayGame(), three(), 'new', first, bay_fingerprints=dict(quiet='q', burn='b2', later='l')),
                         game='Steve1')
            row = S.record_rehearsal(root, 'Example', later, who='BENCH')
            self.assertEqual([c['reason'] for c in row['changes']], ['first_make', 'bay_restaged', 'bay_added'])
            self.assertTrue(all(c['evidence'] and c['what'] and c['who'] and c['at'] for c in row['changes']))
            self.assertEqual({b['name']: b['revision'] for b in row['bays']}, dict(quiet=1, burn=2, later=2))
            stopped = dict(later, stopped=dict(why='SITE: interferer: before fire: [1]'))
            S.record_rehearsal(root, 'Example', stopped, who='BENCH')
            self.assertEqual(S.read(root, 'Example')['saves'][0]['pending']['reason'], 'interferer')
            rebuilt = dict(R.rehearse(BayGame(), spec(), 'new'), game='Steve1')
            row = S.record_rehearsal(root, 'Example', rebuilt, who='BENCH', rebuild=('interferer', 'fire in bay burn'))
            self.assertNotIn('pending', row)
            self.assertEqual(row['changes'][-1]['reason'], 'interferer')
            dirty = dict(rebuilt, null_before_save=dict(state='SITE'), save='RM_Range_Other')
            self.assertIsNone(S.record_rehearsal(root, 'Example', dirty, who='BENCH'))

    def test_manifest_lists_bays_with_place_and_landmark(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = dict(R.rehearse(BayGame(), spec(), 'old'), game='Steve2')
            row = S.record_rehearsal(Path(tmp), 'Example', out, who='BENCH', sizes={None: (120, 120)})
            for key in ('save', 'path', 'game', 'machine', 'build', 'bays', 'made', 'last_null', 'revision'):
                self.assertIn(key, row)
            self.assertEqual(row['machine'], 'stevedesktop')
            for bay in row['bays']:
                self.assertIn('bay %s' % bay['name'], bay['place'])
                self.assertIn('granite-block wall', bay['landmark'])
            doc = json.loads((Path(tmp) / 'design/concepts/Example/version/range_saves.json').read_text())
            self.assertEqual(doc['saves'][0]['save'], out['save'])

    def test_every_adopt_keeps_the_committed_gzip_in_the_mod_folder_by_default(self):
        # danger: a prepared save that stays only in a game's Saves folder is lost to the mod (His words of
        # 2026-12-21: "keeping all these prepared savegames with the mods themselves"); the copy was opt-in before.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / 'SITTING_Example_1_whoosh.rws'
            f.write_bytes(b'<savegame><game/></savegame>' * 40)
            with patch.object(S, 'ROOT', root), redirect_stdout(StringIO()):
                self.assertEqual(S.main(['adopt', 'Example', '--file', str(f), '--game', 'Steve2', '--why', 'sitting']), 0)
            row = S.entry(S.read(root, 'Example'), f.stem)
            kept = root / 'design/concepts/Example/version/range_saves' / (f.stem + '.rws.gz')
            self.assertEqual(row['durable'], str(kept.relative_to(root)))
            self.assertEqual(gzip.decompress(kept.read_bytes()), f.read_bytes())
            # adopt-sitting goes through the same default
            saves = root / 'saves'
            saves.mkdir()
            (saves / 'SITTING_Other_1__vent.rws').write_bytes(b'<savegame/>' * 30)
            with patch.object(S, 'game_saves_dir', return_value=saves):
                S.adopt_sitting(root, 'Other', 'Steve2', 'sitting', 'BENCH',
                                scan=lambda path, bays: dict(state='READ', interferers=0, findings=[], sha256=None))
            self.assertTrue(S.entry(S.read(root, 'Other'), 'SITTING_Other_1__vent')['durable'])
            # a save adopted before the default (no copy) gets its copy when adopted again with the same bytes
            g = root / 'Old.rws'
            g.write_bytes(b'<savegame>old</savegame>')
            S.adopt(root, 'Old', g, 'Steve2', 'before the default', 'BENCH', durable=False)
            self.assertFalse(S.entry(S.read(root, 'Old'), 'Old').get('durable'))
            self.assertTrue(S.adopt(root, 'Old', g, 'Steve2', 'again', 'BENCH')['durable'])
            old_row = S.entry(S.read(root, 'Old'), 'Old')
            self.assertTrue(old_row['durable'])
            self.assertEqual(gzip.decompress((root / old_row['durable']).read_bytes()), g.read_bytes())
            self.assertTrue(S._committed(root, old_row))
            # a gzip at or over COMMIT_LIMIT is never written: the note says why
            with patch.object(S, 'COMMIT_LIMIT', 1):
                big = S.adopt(root, 'Big', g, 'Steve2', 'big', 'BENCH')
            self.assertIsNone(big['durable'])
            self.assertIn('over the', big['durable_note'])
            self.assertFalse((root / 'design/concepts/Big/version/range_saves/Old.rws.gz').exists())

    def test_copy_writes_the_committed_gzip_of_a_save_that_lacks_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / 'Prepared.rws'
            f.write_bytes(b'<savegame>prepared</savegame>' * 20)
            S.adopt(root, 'Example', f, 'Steve2', 'before the default', 'BENCH', durable=False)
            home, dst = root / 'home', root / 'dst'

            def local_ssh(command, stdin=None, timeout=60):
                out = subprocess.run(['bash', '-c', command], stdin=stdin, capture_output=True, timeout=timeout)
                if out.returncode:
                    raise S.SaveFault(out.stderr.decode())
                return out.stdout.decode()
            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=local_ssh), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(dst), str(home))):
                done = S.copy_to(root, 'Example', 'BENCH')
            row = S.entry(S.read(root, 'Example'), 'Prepared')
            self.assertIn('mod folder: design/concepts/Example/version/range_saves/Prepared.rws.gz', done[0])
            self.assertEqual(gzip.decompress((root / row['durable']).read_bytes()), f.read_bytes())
            self.assertTrue(S._committed(root, row))

    def test_copy_skips_a_save_of_archmagi_whose_file_no_longer_matches_and_places_nothing(self):
        # Seen 2026-12-21: RM_Range_DirectSun on ArchSmall was rewritten after adoption; copy placed the new bytes in
        # the durable home under the standing name before it read the hash back.
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            far = root / 'far' / 'Far.rws'
            far.parent.mkdir()
            far.write_bytes(b'<savegame>as adopted</savegame>')
            S.adopt(root, 'Example', far, 'ArchSmall', 'adopted', 'BENCH', native_path=str(far), durable=False)
            far.write_bytes(b'<savegame>rewritten later</savegame>')
            home, dst = root / 'home', root / 'dst'

            kept = root / 'design/concepts/Example/version/range_saves/Far.rws.gz'
            corrupt_fetch = False

            def local_ssh(command, stdin=None, timeout=60, stdout=None):
                if corrupt_fetch and stdout is not None:
                    stdout.write(b'<savegame>corrupted in transit</savegame>')
                    stdout.flush()
                    return ''
                out = subprocess.run(['bash', '-c', command], stdin=stdin, stdout=stdout or subprocess.PIPE,
                                     stderr=subprocess.PIPE, timeout=timeout)
                if out.returncode:
                    raise S.SaveFault(out.stderr.decode())
                return '' if stdout else out.stdout.decode()
            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=local_ssh), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(dst), str(home))):
                done = S.copy_to(root, 'Example', 'BENCH')
                self.assertIn('SKIPPED', done[0])
                self.assertFalse((home / far.name).exists())
                self.assertFalse((dst / far.name).exists())
                self.assertFalse(kept.exists())
                self.assertFalse(S.entry(S.read(root, 'Example'), 'Far').get('durable'))
                # a corrupted ssh fetch fails its hash check and commits nothing to the mod folder
                far.write_bytes(b'<savegame>as adopted</savegame>')
                corrupt_fetch = True
                done = S.copy_to(root, 'Example', 'BENCH')
                self.assertFalse(kept.exists())
                bad_row = S.entry(S.read(root, 'Example'), 'Far')
                self.assertIsNone(bad_row['durable'])
                self.assertIn('does not match its manifest hash', bad_row['durable_note'])
                self.assertIn('not committed:', done[0])
                # the file as adopted: the committed gzip is fetched over ssh, checked, and kept
                corrupt_fetch = False
                done = S.copy_to(root, 'Example', 'BENCH')
            row = S.entry(S.read(root, 'Example'), 'Far')
            self.assertIn('mod folder: design/concepts/Example/version/range_saves/Far.rws.gz', done[0])
            self.assertEqual(gzip.decompress((root / row['durable']).read_bytes()), far.read_bytes())
            self.assertTrue(S._committed(root, row))

    def test_adopt_records_a_sitting_save_and_keeps_it_for_people(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / 'SITTING_Example_1_scene.rws'
            f.write_bytes(b'<savegame><game/></savegame>' * 50)
            row = S.adopt(root, 'Example', f, 'Steve2', 'staged by the sitting run', 'BENCH', bays=['scene'], durable=True)
            self.assertEqual(row['changes'][0]['reason'], 'adopted')
            self.assertEqual(row['sha256'], hashlib.sha256(f.read_bytes()).hexdigest())
            self.assertEqual(gzip.decompress((root / row['durable']).read_bytes()), f.read_bytes())
            self.assertEqual(S.adopt(root, 'Example', f, 'Steve2', 'again', 'BENCH')['revision'], 1)
            far = S.adopt(root, 'Other', f, 'ArchBig', 'a local copy of an ArchBig save', 'BENCH',
                          native_path='C:\\Saves\\SITTING_Example_1_scene.rws')
            self.assertEqual((far['path'], far['machine']), ('C:\\Saves\\SITTING_Example_1_scene.rws', 'archmagi'))
            # copy <Mod> keeps each standing save in its durable home and ArchBig's saves folder, reads each copy's
            # hash back, and never overwrites ArchBig's own different file of that name (the copy is <save>_STANDING)
            home, dst_dir = root / 'home', root / 'archbig_saves'
            dst_dir.mkdir()
            (dst_dir / f.name).write_bytes(b'ArchBig own save of that name')

            def local_ssh(command, stdin=None, timeout=60):
                out = subprocess.run(['bash', '-c', command], stdin=stdin, capture_output=True, timeout=timeout)
                if out.returncode:
                    raise S.SaveFault(out.stderr.decode())
                return out.stdout.decode()
            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=local_ssh), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(dst_dir), str(home))):
                done = S.copy_to(root, 'Example', 'BENCH')
                self.assertEqual(len(done), 1)
                self.assertEqual((home / f.name).read_bytes(), f.read_bytes())
                self.assertEqual((dst_dir / f.name).read_bytes(), b'ArchBig own save of that name')
                standing = dst_dir / (f.stem + '_STANDING.rws')
                self.assertEqual(standing.read_bytes(), f.read_bytes())
                # A rewrite with identical bytes would pass both the hash and manifest checks.
                os.utime(standing, (1000000000, 1000000000))
                saved_mtime = standing.stat().st_mtime_ns
                S.copy_to(root, 'Example', 'BENCH')
                self.assertEqual(standing.stat().st_mtime_ns, saved_mtime)
                self.assertEqual(len(S.read(root, 'Example')['saves'][0]['copies']), 1)
                f.write_bytes(b'changed after adoption')        # a file that no longer matches its hash is not copied
                self.assertIn('SKIPPED', S.copy_to(root, 'Example', 'BENCH')[0])
            row = S.read(root, 'Example')['saves'][0]
            self.assertEqual(row['home'], 'archmagi:%s/%s' % (home, f.name))
            self.assertEqual(row['copies'][0]['game'], 'ArchBig')
            self.assertEqual(row['copies'][0]['path'], 'archmagi:%s' % standing)
            self.assertEqual(row['copies'][0]['sha256'], hashlib.sha256(standing.read_bytes()).hexdigest())
            # each copy is read back and its sha256 must equal the manifest's, or the copy raises
            bad_home, bad_dst = root / 'bad_home', root / 'bad_dst'
            bad_dst.mkdir()

            def bad_sha_ssh(command, stdin=None, timeout=60):
                out = local_ssh(command, stdin=stdin, timeout=timeout)
                return ('0' * 64 + '  x\n') if command.startswith('mv ') else out

            f_clean = root / 'CleanCopy.rws'
            f_clean.write_bytes(b'<savegame><game><maps><li><things><thing><def>Fire</def>'
                                b'<pos>(2, 0, 2)</pos></thing></things></li></maps></game></savegame>')
            S.adopt(root, 'CopyCheck', f_clean, 'Steve2', 'clean copy test', 'BENCH')
            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=bad_sha_ssh), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(bad_dst), str(bad_home))):
                with self.assertRaises(S.SaveFault):
                    S.copy_to(root, 'CopyCheck', 'BENCH')
            # With a verified home, corrupt only ArchBig's transfer before the destination hash is read.
            transfer = bad_dst / (f_clean.name + '.part')
            corrupted = False

            def corrupt_archbig(command, stdin=None, timeout=60):
                nonlocal corrupted
                result = local_ssh(command, stdin=stdin, timeout=timeout)
                if stdin is not None and transfer.exists():
                    transfer.write_bytes(b'truncated save')
                    corrupted = True
                return result

            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=corrupt_archbig), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(bad_dst), str(bad_home))):
                with self.assertRaises(S.SaveFault):
                    S.copy_to(root, 'CopyCheck', 'BENCH')
            self.assertTrue(corrupted)
            self.assertFalse(S.entry(S.read(root, 'CopyCheck'), 'CleanCopy').get('copies'))
            # a save marked pending is not copied: it waits for its rebuild
            S.note_reason(root, 'CopyCheck', 'CleanCopy', 'interferer', 'fire seen', 'BENCH')
            pend_home, pend_dst = root / 'pend_home', root / 'pend_dst'
            pend_dst.mkdir()
            with patch.object(S, 'machine_of_here', return_value='stevedesktop'), \
                 patch.object(S, '_ssh', side_effect=local_ssh), \
                 patch.object(S, 'archmagi_dirs', return_value=(str(pend_dst), str(pend_home))):
                self.assertEqual(S.copy_to(root, 'CopyCheck', 'BENCH'), [])
                self.assertFalse((pend_home / f_clean.name).exists())
                self.assertFalse((pend_dst / f_clean.name).exists())
            # scan <Mod> --save <S> --file <copy> --record scans that copy and records against the manifest row
            local_copy = root / 'local_copy_of_far.rws'
            local_copy.write_bytes(f_clean.read_bytes())
            S.adopt(root, 'RemoteScan', local_copy, 'ArchBig', 'local copy of ArchBig save', 'BENCH',
                    native_path='C:\\Saves\\local_copy_of_far.rws')
            wrong_copy = root / 'wrong_copy.rws'
            wrong_copy.write_bytes(f_clean.read_bytes() + b' ')
            with patch.object(S, 'ROOT', root), patch.object(save_scan, 'race_index', return_value=RACES), \
                 redirect_stdout(StringIO()):
                self.assertEqual(S.main(['scan', 'RemoteScan', '--save', local_copy.stem,
                                         '--file', str(wrong_copy), '--record']), 0)
                self.assertNotIn('pending', S.entry(S.read(root, 'RemoteScan'), local_copy.stem))
                self.assertEqual(S.main(['scan', 'RemoteScan', '--save', local_copy.stem,
                                         '--file', str(local_copy), '--record']), 0)
            scanned = S.entry(S.read(root, 'RemoteScan'), local_copy.stem)
            self.assertEqual(scanned['last_scan']['counts']['fire'], 1)
            self.assertEqual(scanned['pending']['reason'], 'interferer')

    def test_adopt_sitting_takes_each_start_save_with_its_scene_and_records_its_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / 'saves'
            saves.mkdir()
            for name in ('SITTING_Example_1_yard__door_water', 'SITTING_Example_1_yard__door_water_AFTER',
                         'SITTING_Example_2_pits_sc_covered_pit', 'SITTING_Other_1_yard__x'):
                (saves / (name + '.rws')).write_bytes(name.encode() * 20)

            def fake_scan(path, bays=None):
                dirty = 'covered_pit' in str(path)
                return dict(state='READ', sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), total=1,
                            interferers=int(dirty), counts={},
                            findings=[dict(klass='hostile', what='a raider', place='cell 1,1', held=False)] if dirty else [])
            with patch.object(S, 'game_saves_dir', return_value=saves):
                lines = S.adopt_sitting(root, 'Example', 'Steve1', 'the staging run', 'BENCH', scan=fake_scan)
            self.assertEqual(len(lines), 2)
            rows = {r['save']: r for r in S.read(root, 'Example')['saves']}
            self.assertEqual(sorted(rows), ['SITTING_Example_1_yard__door_water', 'SITTING_Example_2_pits_sc_covered_pit'])
            self.assertEqual(rows['SITTING_Example_1_yard__door_water']['bays'][0]['name'], 'door_water')
            self.assertEqual(rows['SITTING_Example_2_pits_sc_covered_pit']['bays'][0]['name'], 'sc_covered_pit')
            self.assertEqual(rows['SITTING_Example_1_yard__door_water']['last_scan']['interferers'], 0)
            self.assertNotIn('pending', rows['SITTING_Example_1_yard__door_water'])
            self.assertEqual(rows['SITTING_Example_2_pits_sc_covered_pit']['pending']['reason'], 'interferer')
            self.assertIn('a raider at cell 1,1', rows['SITTING_Example_2_pits_sc_covered_pit']['pending']['evidence'])
            with patch.object(S, 'game_saves_dir', return_value=None):
                with self.assertRaises(S.SaveFault):
                    S.adopt_sitting(root, 'Example', 'ArchBig', 'x', 'BENCH', scan=fake_scan)

    def test_restage_rebuilds_a_pending_sitting_save_for_its_reason_and_scans_it_again(self):
        """RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING: a sitting save pending for a reason of the closed
        list is staged again; restage records that reason as the change, lifts the pending mark, and the new scan alone
        decides whether it stands. It refuses a save with no pending reason and a file with the same bytes."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / 'saves'
            saves.mkdir()
            name = 'SITTING_Example_1_yard__door_water'
            (saves / (name + '.rws')).write_bytes(b'old map with a sleeping mech lord' * 20)

            def scan_of(dirty):
                def fake_scan(path, bays=None):
                    return dict(state='READ', sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), total=1,
                                interferers=int(dirty), counts={},
                                findings=[dict(klass='hostile', what='a lord of hostile Mechanoid', place='map 0',
                                               held=False)] if dirty else [])
                return fake_scan
            with patch.object(S, 'game_saves_dir', return_value=saves):
                S.adopt_sitting(root, 'Example', 'Steve1', 'the staging run', 'BENCH', scan=scan_of(True))
            old = S.entry(S.read(root, 'Example'), name)
            self.assertEqual(old['pending']['reason'], 'interferer')
            new = root / 'restaged' / (name + '.rws')
            new.parent.mkdir()
            new.write_bytes(b'the same scene on the stage map' * 20)
            row = S.restage(root, 'Example', new, 'Steve1', 'staged again on RM_Stage_Example', 'BENCH',
                            native_path='C:\\Saves\\%s.rws' % name, scan=scan_of(False))
            self.assertNotIn('pending', row)
            self.assertEqual(row['revision'], old['revision'] + 1)
            self.assertEqual(row['sha256'], hashlib.sha256(new.read_bytes()).hexdigest())
            self.assertEqual(row['path'], 'C:\\Saves\\%s.rws' % name)
            self.assertEqual(row['changes'][-1]['reason'], 'interferer')
            self.assertIn('a lord of hostile Mechanoid', row['changes'][-1]['evidence'])
            self.assertIn('staged again on RM_Stage_Example', row['changes'][-1]['evidence'])
            self.assertEqual(row['last_scan']['interferers'], 0)
            self.assertEqual(row['bays'][0]['revision'], row['revision'])
            self.assertTrue(row['durable'])
            self.assertEqual(gzip.decompress((root / row['durable']).read_bytes()), new.read_bytes())
            self.assertTrue(S._committed(root, row))
            self.assertEqual(S.read(root, 'Example')['saves'][0], row)
            other = new.parent / 'other' / new.name
            other.parent.mkdir()
            other.write_bytes(b'new bytes, but nothing asked for them' * 20)
            with self.assertRaises(S.SaveFault):     # no pending reason now: nothing of the closed list asks for it
                S.restage(root, 'Example', other, 'Steve1', 'again', 'BENCH', scan=scan_of(False))
            S.note_reason(root, 'Example', name, 'interferer', 'a fire', 'BENCH')
            with self.assertRaises(S.SaveFault):     # the same bytes are no restage
                S.restage(root, 'Example', new, 'Steve1', 'again', 'BENCH', scan=scan_of(False))
            new.write_bytes(b'staged a third time, a hostile left on it' * 20)
            row = S.restage(root, 'Example', new, 'Steve1', 'third', 'BENCH', scan=scan_of(True))
            self.assertEqual(row['pending']['reason'], 'interferer')     # a dirty restage stands pending again
            with self.assertRaises(S.SaveFault):
                S.restage(root, 'Example', new.parent / 'absent.rws', 'Steve1', 'x', 'BENCH', scan=scan_of(False))

    def test_saves_lists_every_mod_under_development(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for mod, stage in (('Alpha', 'in_game'), ('Beta', 'his_walk'), ('Done', 'passed'), ('Idea', 'designer')):
                v = root / 'design/concepts' / mod / 'version'
                v.mkdir(parents=True)
                (v / 'stage_record.json').write_text(json.dumps(dict(stage=stage)))
                if mod != 'Idea':
                    (v / 'live_plan.md').write_text('# plan')
            (root / 'design/concepts/Alpha/version/range.json').write_text('{}')
            self.assertEqual(S.under_development(root), ['Alpha', 'Beta'])
            S.record_rehearsal(root, 'Alpha', dict(R.rehearse(Game(), spec(), 'x'), game='Steve1'), who='BENCH')
            lines = S.saves_lines(root)
            self.assertTrue(lines[0].startswith('Alpha') and 'RM_Range_Example' in lines[0])
            self.assertIn('NONE', lines[1])
            self.assertIn('range_saves.py adopt Beta', lines[1])
            self.assertIsNone(S.gate(root, 'Alpha'))
            self.assertIsNone(S.gate(root, 'Done'))
            why, fix = S.gate(root, 'Beta')
            self.assertIn('no standing save', why)
            self.assertIn('adopt Beta', fix)

    def test_gate_refuses_a_mod_under_development_with_no_standing_save(self):
        import report_cards as RC
        open_gate = dict(states={c: (RC.COMPLETE, 'done') for c in RC.CARDS},
                         plan={'state': 'OK', 'runs': {}}, built={'state': 'BUILT'})
        kw = dict(fast_add=False, fx_states=lambda m: dict(open_gate['states'], _met={}),
                  fx_plan=lambda m: open_gate['plan'], fx_built=lambda m: open_gate['built'])
        with patch.object(S, 'gate', return_value=('X is under development and has no standing save', 'REPAIR-CMD')):
            g = RC.live_gate('/nowhere', 'X', **kw)
            self.assertEqual(g['state'], RC.GATE_REFUSED)
            self.assertIn('no standing save', ' '.join(g['why']))
            self.assertIn('REPAIR-CMD', g['path'])
            self.assertEqual(RC.live_gate('/nowhere', 'X', makes_save=True, **kw)['state'], RC.GATE_OPEN)
        with patch.object(S, 'gate', return_value=None):
            self.assertEqual(RC.live_gate('/nowhere', 'X', **kw)['state'], RC.GATE_OPEN)
        # a mod whose every save has a pending reason is refused with the rehearse that rebuilds it
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            v = root / 'design/concepts/PendingMod/version'
            v.mkdir(parents=True)
            (v / 'stage_record.json').write_text(json.dumps(dict(stage='in_game')))
            (v / 'live_plan.md').write_text('# plan')
            out = dict(R.rehearse(Game(), spec(), 'x'), game='Steve1')
            S.record_rehearsal(root, 'PendingMod', out, who='BENCH')
            S.note_reason(root, 'PendingMod', out['save'], 'interferer', 'fire in bay quiet', 'BENCH')
            why, fix = S.gate(root, 'PendingMod')
            self.assertIn('interferer', why)
            self.assertIn('range_live.py rehearse PendingMod', fix)

    def test_main_keeps_the_standing_save(self):
        import range_live
        import report_cards
        import scene
        import stage_map
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = {g: root / g for g in ('Steve1', 'Steve2')}
            for d in saves.values():
                d.mkdir()
            record = root / 'rec' / 'rehearsal.json'
            content = b'<savegame><meta><modIds><li>a.b</li></modIds></meta></savegame>'
            held = R.rehearse(Game(), spec(), 'old', bay_fingerprints=range_live.bay_fingerprints(root, 'Example', spec()))
            held.update(game='Steve1', loaded_mods={'hash': 'list'})
            held['saved'].update(sha256=hashlib.sha256(content).hexdigest(), path=str(saves['Steve1'] / 'x.rws'))

            def run(argv, *, game_file=content, packages=('a.b',), pending=None):
                (saves['Steve1'] / (held['save'] + '.rws')).write_bytes(game_file)
                for f in saves['Steve2'].glob('*'):
                    f.unlink()
                R.atomic_record(record.with_name('standing.json'), held)
                man = root / 'design/concepts/Example/version/range_saves.json'
                if man.exists():
                    man.unlink()
                if pending:
                    S.record_rehearsal(root, 'Example', dict(held), who='T')
                    S.note_reason(root, 'Example', held['save'], pending, 'seen', 'T')
                result = dict(R.rehearse(Game(), spec(), 'new'), game='Steve1')
                with patch.object(range_live, 'ROOT', root), \
                     patch.object(range_live, 'config', return_value=spec()), \
                     patch.object(range_live, 'input_hash', return_value='new'), \
                     patch.object(range_live, 'range_mods', return_value=['Example']), \
                     patch.object(range_live, 'record_path', return_value=record), \
                     patch.object(range_live, 'summary_path', return_value=record.with_name('summary.json')), \
                     patch.object(range_live, 'runtime_mod_list', return_value={'hash': 'other', 'packages': list(packages)}), \
                     patch.object(report_cards, 'live_gate', return_value={'state': report_cards.GATE_OPEN}), \
                     patch.object(S, 'game_saves_dir', side_effect=lambda g: saves[g]), \
                     patch.object(stage_map, 'outer', return_value=0), \
                     patch.object(range_live, 'empty_stage_reusable', return_value=True), \
                     patch.object(range_live, 'put_back_standalone_settings'), \
                     patch.object(scene, 'open') as opened, \
                     patch.object(range_live, 'LibraryDriver'), \
                     patch.object(R, 'rehearse', return_value=result) as rehearse, \
                     redirect_stdout(StringIO()):
                    code = range_live.main(argv)
                return code, opened, rehearse, (S.read(root, 'Example')['saves'] or [{}])[0]

            # a fingerprint, def and list change (an extra mod) loads the standing save
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve1'], packages=('a.b', 'extra'))
            self.assertEqual(code, 0)
            self.assertEqual(opened.call_args.kwargs['needs']['map'], held['save'])
            self.assertEqual(rehearse.call_args.args[3]['save'], held['save'])
            # another game of this machine gets a copy of the save and loads it
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve2'])
            self.assertEqual(opened.call_args.kwargs['needs']['map'], held['save'])
            self.assertTrue((saves['Steve2'] / (held['save'] + '.rws')).is_file())
            # bytes that differ from the record are a change with no record: refused, the game is never opened
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve1'], game_file=b'other bytes')
            self.assertEqual(code, 2)
            opened.assert_not_called()
            # a mod the save records is not loaded: mod_list rebuilds, and the change names it
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve1'], packages=('c.d',))
            self.assertEqual(opened.call_args.kwargs['needs']['map'], 'RM_Range_Example_EMPTY')
            self.assertIsNone(rehearse.call_args.args[3])
            self.assertEqual(row['changes'][-1]['reason'], 'mod_list')
            # a reason a person saw, and a pending reason a run recorded
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve1', '--rebuild', 'interferer',
                                               '--evidence', 'a manhunter boar in bay quiet'])
            self.assertIsNone(rehearse.call_args.args[3])
            self.assertEqual(row['changes'][-1]['evidence'], 'a manhunter boar in bay quiet')
            code, opened, rehearse, row = run(['rehearse', 'Example', '--game', 'Steve1'], pending='load_failed')
            self.assertIsNone(rehearse.call_args.args[3])
            self.assertEqual(row['changes'][-1]['reason'], 'load_failed')


SAVE = '''<?xml version="1.0" encoding="utf-8"?>
<savegame><meta><modIds><li>ludeon.rimworld</li></modIds></meta><game>
<storyteller><def>Cassandra</def><difficulty>Rough</difficulty><incidentQueue><queuedIncidents>
<li><firingInc><def>RaidEnemy</def></firingInc><fireTick>900</fireTick></li></queuedIncidents></incidentQueue></storyteller>
<world><factionManager><allFactions>
<li><def>Pirate</def><relations><li><other>Faction_1</other><kind>Hostile</kind></li></relations></li>
<li><loadID>1</loadID><def>PlayerColony</def><relations><li><other>Faction_0</other><kind>Hostile</kind></li></relations></li>
</allFactions></factionManager><gameConditionManager><activeConditions/></gameConditionManager></world>
<maps><li><mapInfo><size>(100, 1, 100)</size><parent>WorldObject_1</parent></mapInfo>
<weatherManager><curWeather>Rain</curWeather></weatherManager>
<gameConditionManager><activeConditions><li Class="GameCondition_Flashstorm"><def>Flashstorm</def></li></activeConditions></gameConditionManager>
<lordManager><lords><li><faction>Faction_0</faction><lordJob Class="LordJob_AssaultColony"/></li></lords></lordManager>
<things>
<thing Class="Pawn"><def>Human</def><id>Human1</id><pos>(10, 0, 10)</pos><faction>Faction_1</faction>
<needs><needs><li Class="Need_Food"><curLevel>0.5</curLevel></li><li Class="Need_Rest"><curLevel>0.99</curLevel></li>
<li Class="Need_Mood"><curLevel>0.2</curLevel></li></needs></needs><healthTracker><healthState>Down</healthState></healthTracker></thing>
<thing Class="Pawn"><def>Human</def><id>Human2</id><pos>(50, 0, 50)</pos><faction>Faction_0</faction></thing>
<thing Class="Pawn"><def>Boar</def><id>Boar3</id><pos>(60, 0, 60)</pos><faction>null</faction>
<mindState><mentalStateHandler><curState Class="MentalState_Manhunter"/></mentalStateHandler></mindState></thing>
<thing Class="Pawn"><def>Cougar</def><id>Cougar4</id><pos>(70, 0, 70)</pos><faction>null</faction></thing>
<thing Class="Pawn"><def>Hare</def><id>Hare5</id><pos>(12, 0, 12)</pos></thing>
<thing Class="Pawn"><def>Cougar</def><id>Cougar9</id><pos>(14, 0, 14)</pos><faction>null</faction>
<jobs><curJob><def>Wait</def><expiryInterval>600000</expiryInterval></curJob></jobs></thing>
<thing Class="Fire"><def>Fire</def><id>Fire6</id><pos>(11, 0, 11)</pos></thing>
<thing Class="Plant"><def>Plant_Grass</def><id>Plant7</id><pos>(1, 0, 1)</pos></thing>
</things></li></maps></game></savegame>'''
RACES = {'Human': dict(predator=False, intelligence='Humanlike', flesh='Normal'),
         'Boar': dict(predator=False, intelligence='Animal', flesh='Normal'),
         'Cougar': dict(predator=True, intelligence='Animal', flesh='Normal'),
         'Hare': dict(predator=False, intelligence='Animal', flesh='Normal')}


class ScanTests(unittest.TestCase):
    def test_recorded_fire_marks_only_matching_standing_bytes_pending(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(S, 'ROOT', Path(tmp)), \
             patch.object(save_scan, 'race_index', return_value=RACES), redirect_stdout(StringIO()):
            f = Path(tmp) / 'Yard.rws'
            fire = '<thing><def>Fire</def><pos>(10, 0, 10)</pos></thing>'
            xml = '<savegame><game><maps><li><things>%s</things></li></maps></game></savegame>' % fire
            f.write_text(xml)
            S.adopt(S.ROOT, 'Example', f, 'Steve2', 'staged Yard', 'BENCH')

            def recorded():
                self.assertEqual(S.main(['scan', 'Example', '--save', 'Yard', '--record']), 0)
                return S.entry(S.read(S.ROOT, 'Example'), 'Yard')

            f.write_text(xml + ' ')
            self.assertNotIn('pending', recorded())
            f.write_text(xml)
            row = recorded()
            self.assertEqual(row['last_scan']['counts']['fire'], 1)
            self.assertIn('pending', row)
            self.assertEqual(row['pending']['reason'], 'interferer')
            self.assertIn('fire', row['pending']['evidence'])
            self.assertIn('10,10', row['pending']['evidence'])
            self.assertEqual(S.standing(S.ROOT, 'Example'), [])
            existing = S.note_reason(S.ROOT, 'Example', 'Yard', 'load_failed', 'load error', 'BENCH')
            self.assertEqual(recorded()['pending'], existing['pending'])

    def test_a_bay_declares_its_own_cast_inside_its_rect(self):
        """RIMMANDRAKE_RESTAGE_ROUND_2_OF_THE_EXPLOSIVEKNOCKBACK_SITTING (2026-12-15): 13 sitting keepers hold their scene's
        own fire, enemy or creatures, each inside the scene's 15-cell rect; the scan read each one as an interferer. A bay
        that declares a class in its cast, with a why, holds a finding of that class inside its rect (counted, no
        interferer). The same class outside the rect, another class, a declaration with no why, and a bay with no rect
        excuse nothing."""
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'keeper.rws'
            fires = ''.join('<thing><def>Fire</def><pos>(%d, 0, %d)</pos></thing>' % c for c in ((10, 10), (40, 40)))
            f.write_text('<savegame><game><maps><li><things>%s</things></li></maps></game></savegame>' % fires)
            why = "the scene's blast lights the storeroom"
            bay = dict(name='storeroom', rect=[5, 5, 15, 15], cast=[dict(klass='fire', why=why)])
            rep = save_scan.scan(f, bays=[bay], races=RACES)
            inside, outside = rep['findings']
            self.assertTrue(inside['held'])
            self.assertIn(why, inside['declared'])
            self.assertFalse(outside['held'])
            self.assertEqual(rep['interferers'], 1)
            for other in (dict(bay, cast=[dict(klass='hostile', why=why)]), dict(bay, cast=[dict(klass='fire')]),
                          dict(bay, cast=[dict(klass='fire', why='  ')]), dict(name='storeroom', cast=bay['cast'])):
                self.assertEqual(save_scan.scan(f, bays=[other], races=RACES)['interferers'], 2, other)

    def test_cast_declares_a_bays_own_cast_on_the_bytes_on_record_and_scans_again(self):
        """range_saves cast: the bay gets its rect and cast, the change is recorded with the pending reason, and the scan
        of the bytes on record decides: clean lifts the pending mark, dirty keeps it. It refuses other bytes, a class
        the scan does not know or already holds, a cast with no why, and a save of several bays with no bay named."""
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / 'saves'
            saves.mkdir()
            name = 'SITTING_Example_2_goods__storeroom_mortar'
            keeper = saves / (name + '.rws')
            keeper.write_bytes(b'a storeroom and the fire its blast lit' * 20)

            def scan_of(dirty, expected_cast=None):
                def fake_scan(path, bays=None):
                    if expected_cast is not None:
                        self.assertTrue(bays)
                        self.assertEqual(bays[0].get('rect'), [5, 5, 15, 15])
                        self.assertEqual(bays[0].get('cast'), expected_cast)
                    return dict(state='READ', sha256=hashlib.sha256(Path(path).read_bytes()).hexdigest(), total=1,
                                interferers=int(dirty), counts={},
                                findings=[dict(klass='fire', what='a fire', place='map 0', held=not dirty)])
                return fake_scan
            with patch.object(S, 'game_saves_dir', return_value=saves):
                S.adopt_sitting(root, 'Example', 'Steve1', 'the staging run', 'BENCH', scan=scan_of(True))
            old = S.entry(S.read(root, 'Example'), name)
            self.assertEqual(old['pending']['reason'], 'interferer')
            cast = [dict(klass='fire', why="Table B: the storeroom scene's mortar shell lights it")]
            row = S.declare_cast(root, 'Example', name, keeper, [5, 5, 15, 15], cast, 'stays pending', 'BENCH',
                                 scan=scan_of(True, expected_cast=cast))
            self.assertEqual(row['pending']['reason'], 'interferer')     # a dirty scan keeps it pending
            row = S.declare_cast(root, 'Example', name, keeper, [5, 5, 15, 15], cast, 'the live census', 'BENCH',
                                 scan=scan_of(False, expected_cast=cast))
            self.assertNotIn('pending', row)
            self.assertEqual(row['bays'][0]['rect'], [5, 5, 15, 15])
            self.assertEqual(row['bays'][0]['cast'], cast)
            self.assertEqual(row['changes'][-1]['reason'], 'interferer')
            self.assertIn('fire', row['changes'][-1]['what'])
            self.assertEqual(row['revision'], old['revision'])
            for bad in ([dict(klass='fire')], [dict(klass='storyteller', why='x y z')], [dict(klass='lava', why='x y z')]):
                with self.assertRaises(S.SaveFault):
                    S.declare_cast(root, 'Example', name, keeper, [5, 5, 15, 15], bad, 'e', 'BENCH', scan=scan_of(False))
            other = root / 'other.rws'
            other.write_bytes(b'other bytes' * 20)
            with self.assertRaises(S.SaveFault):
                S.declare_cast(root, 'Example', name, other, [5, 5, 15, 15], cast, 'e', 'BENCH', scan=scan_of(False))
            doc = S.read(root, 'Example')
            S.entry(doc, name)['bays'].append(dict(name='second', place='p', landmark='l', revision=1))
            S.write(root, 'Example', doc)
            with self.assertRaises(S.SaveFault):
                S.declare_cast(root, 'Example', name, keeper, [5, 5, 15, 15], cast, 'e', 'BENCH', scan=scan_of(False))

    def test_fire_uses_only_bays_on_its_saved_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'range.rws'
            fire = '<thing><def>Fire</def><pos>(10, 0, 10)</pos></thing>'
            maps = ''.join('<li><uniqueID>%d</uniqueID><things>%s</things></li>' % (uid, fire)
                           for uid in (7, 42, 53))
            f.write_text('<savegame><game><maps>' + maps + '</maps></game></savegame>')
            out = dict(R.rehearse(Game(), spec(), 'old'), game='Steve2')
            out['saved']['maps'] = dict(home=dict(mapId=7), camp=dict(mapId=42))
            out['bays'] = [dict(name='quiet', map='home', rect=[5, 5, 20, 20]),
                           dict(name='burn', map='camp', rect=[30, 30, 20, 20])]
            row = S.record_rehearsal(Path(tmp), 'Example', out, who='BENCH')
            rep = save_scan.scan(f, bays=row['bays'], races=RACES)
            home, camp, other = [finding['place'] for finding in rep['findings']]
            self.assertIn('in bay quiet', home)
            self.assertIn('cells from bay burn', camp)
            self.assertNotIn('bay', other)

    def test_permanent_condition_of_a_map_with_no_bay_is_no_interferer(self):
        """RM_Range_Ignition (ArchSmall, 2026-12-15): TheRot's biome re-applies RM_SheenExposureLock (permanent) on the
        home map that stage_map keeps for the colonists; the bays stand on the stage map. 'End the condition before the
        save' cannot hold (ended, saved, scanned: it was back), and a map condition acts only on its own map; the null
        run ticks every map. The same condition on a bay's map, or a scan with no bays known, stays an interferer."""
        cond = ('<gameConditionManager><activeConditions><li Class="X"><def>RM_SheenExposureLock</def><duration>-1</duration>'
                '<permanent>%s</permanent></li></activeConditions></gameConditionManager>')
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'range.rws'

            def scan(home_permanent, bays):
                maps = ('<li><uniqueID>7</uniqueID>%s</li><li><uniqueID>42</uniqueID>%s</li>'
                        % (cond % home_permanent, cond % 'True'))
                f.write_text('<savegame><game><currentMapIndex>1</currentMapIndex><maps>' + maps
                             + '</maps></game></savegame>')
                return save_scan.scan(f, bays=bays, races=RACES)

            bay = [dict(name='stage', map_id=42, rect=[5, 5, 20, 20])]
            rep = scan('True', bay)
            self.assertEqual(rep['interferers'], 1)       # the bay's own map still counts
            home, stage = rep['findings']  # saved map IDs 7 and 42 in list positions 0 and 1
            self.assertTrue(home['held'])
            self.assertFalse(stage['held'])
            self.assertEqual(scan('False', bay)['interferers'], 2)   # an ending condition can be ended before the save
            self.assertEqual(scan('True', None)['interferers'], 2)  # no bays known: nothing is off-stage

    def test_unslotted_bay_belongs_to_saved_current_map(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'range.rws'
            world = '<li><things><thing><def>Fire</def><pos>(10, 0, 10)</pos></thing></things></li>'
            f.write_text('<savegame><game><currentMapIndex>1</currentMapIndex><maps>' + world * 2
                         + '</maps></game></savegame>')
            rep = save_scan.scan(f, bays=[dict(name='quiet', rect=[5, 5, 20, 20])], races=RACES)
            self.assertNotIn('bay', rep['findings'][0]['place'])
            self.assertIn('in bay quiet', rep['findings'][1]['place'])

    def test_player_wait_counts_as_pinned_and_keeps_needs(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'player.rws'
            wait = '<jobs><curJob><def>Wait</def><expiryInterval>600000</expiryInterval></curJob></jobs>'
            f.write_text(SAVE.replace('<needs><needs>', wait + '<needs><needs>'))
            rep = save_scan.scan(f, races=RACES)
            pins = [finding for finding in rep['findings'] if finding['klass'] == 'pinned_cast']
            self.assertTrue(any('Human1' in pin['what'] and pin['held'] for pin in pins))
            self.assertEqual(rep['counts']['needs'], 2)
            self.assertEqual(rep['counts']['mood'], 1)

    def test_quiet_scan_counts_each_class_with_a_place(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'a.rws'
            f.write_text(SAVE)
            bay = [dict(name='quiet', rect=[5, 5, 20, 20])]
            rep = save_scan.scan(f, bays=bay, races=RACES)
            self.assertEqual(rep['state'], 'READ')
            want = dict(hostile=1, raid=1, manhunter=1, predator=1, wild_animal=1, fire=1, downed=1, needs=2, mood=1,
                        weather=1, condition=1, offstage_condition=0, incident_pending=1, storyteller=1, pinned_cast=1)
            self.assertEqual(rep['counts'], want)
            self.assertEqual(rep['total'], 15)   # rest at 0.99 crosses the tired line in 44,842 ticks, inside one day
            self.assertEqual(rep['interferers'], 8)   # needs, mood, weather, the queue, the storyteller and a pinned cast are held
            places = {x['klass']: x['place'] for x in rep['findings']}
            self.assertTrue(places['fire'].startswith('in bay quiet'))
            self.assertIn('cells from bay quiet', places['predator'])
            self.assertTrue(all(x['mitigation'] for x in rep['findings']))
            self.assertIn('(outside the walled bays)', [x for x in rep['findings'] if x['klass'] == 'predator'][0]['what'])

    def test_a_save_that_cannot_be_read_could_not_look(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / 'broken.rws'
            f.write_text('<savegame><game>')
            rep = save_scan.scan(f, races=RACES)
            self.assertEqual(rep['state'], 'COULD NOT LOOK')
            self.assertNotIn('total', rep)
            self.assertEqual(save_scan.scan(Path(tmp) / 'absent.rws', races=RACES)['state'], 'COULD NOT LOOK')


if __name__ == '__main__':
    suite = unittest.TestSuite()
    for case in (StandingTests, ScanTests):
        suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(case))
    sys.exit(0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1)
