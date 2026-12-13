"""Owner replacement orders displace kept art without selecting the incoming picture.

All art, ledgers, stores and slots are disposable fixtures. No live art is installed.
"""
import contextlib
import io
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art
import artledger as L
import art_guard as G
from selftest_art_install_recorded_state import RecordedState, png

ORDER = 'Redraw these winches; these are not pictures I kept.'
WHY = 'delegated: art ' + str(Path(__file__).resolve().relative_to(L.REPO_ROOT)) + ' fresh art read'


class OwnerRedraw(RecordedState):
    def kept_slot(self):
        self.install(owner_said='keep the original picture')
        return L.Index().live[(self.mod, self.rel)]

    def redraw(self, **kw):
        return L.install(self.mod, self.rel, self.b, replace_owner_said=ORDER, why=WHY, **kw)

    def test_replacement_order_mints_no_keep(self):
        self.kept_slot()
        before = self.events()
        result = self.redraw()
        self.assertEqual(result['status'], 'installed')
        idx = L.Index()
        ev = idx.live[(self.mod, self.rel)]
        self.assertEqual((ev['prev'], ev['sha']), (self.a, self.b))
        self.assertEqual(ev['replacement_said'], ORDER)
        self.assertEqual(ev['reason'], 'owner-redraw')
        self.assertEqual(ev['selection_reason'], 'agent-why')
        self.assertEqual(ev['why'], WHY)
        self.assertNotIn('ruling_id', ev)
        self.assertNotIn('said', ev)
        self.assertFalse(idx.protected(self.b))
        self.assertTrue(idx.protected(self.a))
        self.assertEqual(self.events()[:len(before)], before)
        self.assertFalse(any(e.get('type') == 'ruling' for e in self.events()[len(before):]))
        self.assertEqual(self.dest.read_bytes(), L.store_get(self.b))
        self.assertEqual(G.check([(self.mod+'/Textures/'+self.rel, self.a, self.b)], self.events()), [])
        # The replacement order also grants no keep when the same picture is already live.
        events = self.events()
        self.assertEqual(self.redraw()['status'], 'already-live')
        self.assertEqual(self.events(), events)
        # A later ordinary agent selection can replace this unkept incoming art.
        newer = L.store_put_bytes(png(3))
        L.install(self.mod, self.rel, newer, why=WHY)
        # A verified mechanical selection also pairs with a replacement order without minting a keep.
        L.install(self.mod, self.rel, newer, owner_said='keep newer before mechanical redraw')
        mech = 'script:src/RimMandrake/Utils/art/art.py'
        final = L.store_put_bytes(png(4))
        self.assertEqual(L.install(self.mod, self.rel, final, replace_owner_said=ORDER, reason=mech)['status'], 'installed')
        live = L.Index().live[(self.mod, self.rel)]
        self.assertEqual((live['reason'], live['replacement_said'], live['selection_reason']), ('owner-redraw', ORDER, mech))
        self.assertFalse(L.Index().protected(final))
        self.assertEqual(G.check([(self.mod+'/Textures/'+self.rel, newer, final)], self.events()), [])

    def test_kept_picture_still_needs_owner_authority(self):
        self.kept_slot()
        self.unchanged_refusal(lambda: L.install(self.mod, self.rel, self.b, why=WHY))
        for words in ('', ' \n\t'):
            self.unchanged_refusal(lambda: L.install(self.mod, self.rel, self.b, replace_owner_said=words, why=WHY))
        # Replacement authority never doubles as a keep for the incoming picture.
        self.unchanged_refusal(lambda: self.redraw(owner_said='keep this incoming picture'))
        self.unchanged_refusal(lambda: self.redraw(by_card='pick the new picture'))
        self.unchanged_refusal(lambda: self.redraw(per_ruling='SOME_OWNER_KEEP'))
        keep_b = L.owner_keep_ruling(self.b, owner_said='keep incoming b')
        L.append(keep_b)
        self.unchanged_refusal(lambda: self.redraw(ruling_id=keep_b['id']))
        # An agent must still name the source of its picture selection.
        self.unchanged_refusal(lambda: L.install(self.mod, self.rel, self.b, replace_owner_said=ORDER))
        self.unchanged_refusal(lambda: L.install(self.mod, self.rel, self.b, replace_owner_said=ORDER, why='looks good'))
        self.unchanged_refusal(lambda: L.install(self.mod, self.rel, self.b, replace_owner_said=ORDER,
                                                 reason='script:src/RimMandrake/Utils/art/no_such_writer.py'))

    def test_guard_checks_recorded_replacement_authority(self):
        self.kept_slot()
        ev = dict(type='live', id='fixture-owner-redraw', ts='2026-12-13T10:00:00-0800', mod=self.mod,
                  rel=self.rel, sha=self.b, prev=self.a, reason='owner-redraw', replacement_said=ORDER,
                  selection_reason='agent-why', why=WHY)
        idx = L.Index()
        self.assertIsNone(G._authorized(ev, idx))
        for fields in ({'replacement_said': ''}, {'replacement_said': ' \t'}, {'replacement_said': None},
                       {'selection_reason': ''}, {'selection_reason': 'script:src/RimMandrake/Utils/art/no_such_writer.py'},
                       {'why': 'looks good'}, {'sha': None}, {'said': 'keep incoming'},
                       {'ruling_id': 'incoming-owner-keep'}):
            with self.subTest(fields=fields):
                self.assertIsNotNone(G._authorized(dict(ev, **fields), idx))
        mechanical = dict(ev, selection_reason='script:src/RimMandrake/Utils/art/art.py', why='mechanical transform')
        self.assertIsNone(G._authorized(mechanical, idx))

    def test_incoming_picture_guards_remain(self):
        self.kept_slot()
        idx = L.cached_index()
        with patch.object(idx, 'is_purged', return_value=True):
            self.unchanged_refusal(self.redraw)
        with patch.object(L, 'rejection_refusal', return_value='owner rejected incoming'):
            self.unchanged_refusal(self.redraw)
        with patch.object(L, 'ban_match', return_value={'ban': {'sha': self.b, 'id': 'ban', 'by': 'owner'}, 'how': 'exact'}):
            self.unchanged_refusal(self.redraw)

    def test_cli_replacement_order_is_distinct_from_selection(self):
        self.kept_slot()
        source = self.root / 'incoming.png'
        source.write_bytes(L.store_get(self.b))
        before = self.digest()
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = art.main(['install', self.mod, self.rel, '--file', str(source), '--dry-run',
                           '--replace-owner-said', ORDER, '--why', WHY])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertEqual(json.loads(out.getvalue().splitlines()[-1])['old'], self.a)
        self.assertEqual(self.digest(), before)
        # Reject empty authority before --file can put a new picture into the store.
        source.write_bytes(png(8))
        incoming = L.sha256_file(source)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = art.main(['install', self.mod, self.rel, '--file', str(source), '--replace-owner-said', ' ', '--why', WHY])
        self.assertEqual(rc, 2, out.getvalue())
        self.assertFalse(L.store_has(incoming))
        self.assertEqual(self.digest(), before)

        source.write_bytes(L.store_get(self.b))
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = art.main(['install', self.mod, self.rel, '--file', str(source),
                           '--replace-owner-said', ORDER, '--why', WHY])
        self.assertEqual(rc, 0, out.getvalue())
        self.assertEqual(self.dest.read_bytes(), source.read_bytes())
        live = L.Index().live[(self.mod, self.rel)]
        self.assertEqual((live['prev'], live['sha']), (self.a, self.b))
        self.assertEqual(live['reason'], 'owner-redraw')
        self.assertEqual(live['replacement_said'], ORDER)
        self.assertEqual(live['selection_reason'], 'agent-why')
        self.assertEqual(live['why'], WHY)


def t_replacement_order_mints_no_keep():
    return unittest.TestSuite([OwnerRedraw('test_replacement_order_mints_no_keep')])


def t_kept_picture_still_needs_owner_authority():
    return unittest.TestSuite([OwnerRedraw('test_kept_picture_still_needs_owner_authority')])


def t_guard_checks_recorded_replacement_authority():
    return unittest.TestSuite([OwnerRedraw('test_guard_checks_recorded_replacement_authority')])


def t_incoming_picture_guards_remain():
    return unittest.TestSuite([OwnerRedraw('test_incoming_picture_guards_remain')])


def t_cli_replacement_order_is_distinct_from_selection():
    return unittest.TestSuite([OwnerRedraw('test_cli_replacement_order_is_distinct_from_selection')])


def main():
    suite = unittest.TestSuite([t_replacement_order_mints_no_keep(), t_kept_picture_still_needs_owner_authority(),
                               t_guard_checks_recorded_replacement_authority(), t_incoming_picture_guards_remain(),
                               t_cli_replacement_order_is_distinct_from_selection()])
    r = unittest.TextTestRunner().run(suite)
    print('owner redraw: cases=%d failures=%d' % (r.testsRun, len(r.failures)+len(r.errors)))
    return 0 if r.wasSuccessful() else 1


if __name__ == '__main__':
    raise SystemExit(main())
