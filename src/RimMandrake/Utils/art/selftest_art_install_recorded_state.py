"""Real install/retire/guard against isolated ledgers and tracked temporary slots."""
import hashlib
import io
import os
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parent))
import artledger as L
import art_guard as G
REASON='script:src/RimMandrake/Utils/art/artledger.py native byte-identical move'


def png(seed):
    from PIL import Image
    r=random.Random(seed);im=Image.new('RGBA',(32,32))
    im.putdata([(r.randrange(256),r.randrange(256),r.randrange(256),255) for _ in range(1024)])
    out=io.BytesIO();im.save(out,'PNG');return out.getvalue()


class RecordedState(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='art-recorded-state-');self.addCleanup(self.tmp.cleanup);self.root=Path(self.tmp.name)
        self.env=patch.dict(os.environ,ARTSTORE=str(self.root/'store'),ART_LEDGER_DIR=str(self.root/'ledger'),ART_SRC_ROOT=str(self.root/'src'),ART_SEAT='BUILD')
        self.env.start();self.addCleanup(self.env.stop)
        self.mod='src/FixtureMod';self.rel='Things/Native_east.png';self.dest=self.root/self.mod/'Textures'/self.rel;self.dest.parent.mkdir(parents=True)
        about=self.root/self.mod/'About/About.xml';about.parent.mkdir(parents=True);about.write_text('<ModMetaData><name>Fixture</name></ModMetaData>')
        self.a=L.store_put_bytes(png(1));self.b=L.store_put_bytes(png(2))
        self.git('init','-q')
    def git(self,*args):
        return subprocess.run(['git','-C',str(self.root),'-c','user.name=fixture','-c','user.email=fixture@example.invalid','-c','commit.gpgsign=false',*args],capture_output=True,text=True,check=True).stdout
    def track(self):self.git('add','--',str(self.dest));self.git('commit','-q','-m','original fixture')
    def events(self):return L.read_events()
    def digest(self):
        return {str(p.relative_to(self.root)):hashlib.sha256(p.read_bytes()).hexdigest() for tree in ('ledger','src') for p in (self.root/tree).rglob('*') if p.is_file()}
    def install(self,sha=None,**kw):return L.install(self.mod,self.rel,sha or self.a,reason=REASON,**kw)
    def unchanged_refusal(self,fn):
        before=self.digest()
        with self.assertRaises(L.Refused):fn()
        self.assertEqual(self.digest(),before)
    def test_first_install_records_identical_bytes(self):
        for tracked in (False,True):
            with self.subTest(tracked=tracked):
                self.dest.write_bytes(L.store_get(self.a))
                if tracked:self.track()
                # Different rel ensures each branch is a real first live slot.
                result=self.install();self.assertEqual(result['status'],'installed')
                live=L.Index().live[(self.mod,self.rel)]
                self.assertIsNone(live['prev']);self.assertEqual(live['sha'],self.a)
                self.assertEqual(self.dest.read_bytes(),L.store_get(self.a))
                self.rel='Things/Tracked_east.png';self.dest=self.dest.with_name('Tracked_east.png')
    def test_recorded_match_idempotent_and_first_dry_run_writes_nothing(self):
        self.dest.write_bytes(L.store_get(self.a));before=self.digest()
        plan=self.install(dry_run=True);self.assertEqual(plan['status'],'planned');self.assertIsNone(plan['old']);self.assertEqual(self.digest(),before)
        self.install();before=self.digest()
        self.install(dry_run=True,owner_said='keep the recorded picture')
        self.assertEqual(self.digest(),before)
        result=self.install()
        self.assertEqual(result['status'],'already-live');self.assertEqual(self.digest(),before)
    def test_recorded_physical_drift_refuses_even_matching_incoming(self):
        self.install();self.dest.write_bytes(L.store_get(self.b))
        for sha in (self.a,self.b):
            for dry in (False,True):
                with self.subTest(sha=sha,dry=dry):self.unchanged_refusal(lambda:self.install(sha,dry_run=dry))
    def test_mechanical_retirement_restores_exact_picture_and_valid_chain(self):
        self.install();self.track();L.retire(self.dest,reason=REASON)
        before=self.digest();plan=self.install(dry_run=True);self.assertEqual(plan['status'],'planned');self.assertIsNone(plan['old']);self.assertEqual(self.digest(),before)
        result=self.install();self.assertEqual(result['status'],'installed');self.assertEqual(L.sha256_file(self.dest),self.a)
        events=self.events();live=[e for e in events if e.get('type')=='live']
        self.assertEqual([(e['prev'],e['sha']) for e in live],[(None,self.a),(self.a,None),(None,self.a)])
        self.assertEqual(G.check([(self.mod+'/Textures/'+self.rel,None,self.a)],events),[])
        before=self.digest();self.assertEqual(self.install()['status'],'already-live');self.assertEqual(self.digest(),before)
    def test_exact_recorded_live_rehydrates_untracked_absence(self):
        self.install();self.track();self.git('rm','-q','--',str(self.dest));self.git('commit','-q','-m','pending mechanical rehome')
        self.assertIsNotNone(L.Index().live.get((self.mod,self.rel)))
        before=self.digest();plan=self.install(dry_run=True)
        self.assertEqual(plan['status'],'planned');self.assertEqual(plan['old'],self.a);self.assertEqual(self.digest(),before)
        events=self.events();result=self.install()
        self.assertEqual(result['status'],'restored-live');self.assertEqual(self.events(),events);self.assertEqual(L.sha256_file(self.dest),self.a)
        L.retire(self.dest,reason=REASON)
        live=[e for e in self.events() if e.get('type')=='live']
        self.assertEqual([(e['prev'],e['sha']) for e in live],[(None,self.a),(self.a,None)])
        self.assertEqual(G.check([(self.mod+'/Textures/'+self.rel,None,None)],self.events()),[])
    def test_missing_recorded_picture_never_changes_selection_or_bypasses_sparse_guard(self):
        self.install();self.track();self.dest.unlink()
        for sha in (self.a,self.b):self.unchanged_refusal(lambda:self.install(sha))
        self.git('rm','-q','--cached','--',str(self.dest))
        self.unchanged_refusal(lambda:self.install(self.b))
    def test_exact_rehydration_preserves_owner_keep_and_existing_refusals(self):
        self.install();L.append(L.owner_keep_ruling(self.a,owner_said='keep original'))
        self.dest.unlink();events=self.events();result=self.install()
        self.assertEqual(result['status'],'restored-live');self.assertEqual(self.events(),events);self.assertTrue(L.Index().protected(self.a))
        self.dest.unlink();idx=L.cached_index()
        with patch.object(idx,'is_purged',return_value=True):self.unchanged_refusal(lambda:self.install())
        with patch.object(L,'rejection_refusal',return_value='owner rejected picture'):self.unchanged_refusal(lambda:self.install())
        with patch.object(L,'ban_match',return_value={'ban':{'sha':self.a,'id':'ban','by':'owner'},'how':'exact'}):self.unchanged_refusal(lambda:self.install())
    def test_unknown_sparse_absence_stays_refused(self):
        self.dest.write_bytes(L.store_get(self.a));self.track();self.dest.unlink()
        for sha in (self.a,self.b):self.unchanged_refusal(lambda:self.install(sha))
    def test_different_restore_and_owner_retirement_stay_refused(self):
        self.install();self.track();L.retire(self.dest,reason=REASON)
        self.unchanged_refusal(lambda:self.install(self.b))
        # A later owner retirement is the folded state; an older mechanical
        # retire must not override it.
        self.install();L.retire(self.dest,owner_said='archive this picture')
        self.unchanged_refusal(lambda:self.install())
    def test_invalid_mechanical_retirement_stays_refused(self):
        self.dest.write_bytes(L.store_get(self.a));self.track();self.dest.unlink()
        for reason in ('retire','script:missing-writer.py','backfill-observed'):
            L.append(dict(type='live',mod=self.mod,rel=self.rel,sha=None,prev=self.a,reason=reason))
            self.unchanged_refusal(lambda:self.install())
    def test_existing_guards_apply_to_identical_first_install(self):
        self.dest.write_bytes(L.store_get(self.a));self.unchanged_refusal(lambda:L.install(self.mod,self.rel,self.a))
        # Real writer path, isolated index policy channels. No real ban/ruling.
        index=L.cached_index()
        with patch.object(L,'ban_match',return_value={'ban':{'sha':self.a,'id':'ban','by':'owner'},'how':'exact'}):self.unchanged_refusal(lambda:self.install())
        with patch.object(index,'is_purged',return_value=True):self.unchanged_refusal(lambda:self.install())
        with patch.object(L,'rejection_refusal',return_value='owner rejected incoming'):self.unchanged_refusal(lambda:self.install())
    def test_keep_cannot_be_displaced_and_first_event_passes_guard(self):
        self.dest.write_bytes(L.store_get(self.a));self.install()
        events=self.events();self.assertEqual(G.check([(self.mod+'/Textures/'+self.rel,None,self.a)],events),[])
        L.append(L.owner_keep_ruling(self.a,owner_said='keep this original'))
        self.unchanged_refusal(lambda:self.install(self.b))

def t_exact_live_rehydration_keeps_the_record():
    return unittest.TestSuite([
        RecordedState('test_exact_recorded_live_rehydrates_untracked_absence'),
        RecordedState('test_exact_rehydration_preserves_owner_keep_and_existing_refusals')])


def t_first_install_records_identical_bytes():
    return unittest.TestSuite([RecordedState('test_first_install_records_identical_bytes')])


def t_recorded_match_stays_idempotent():
    return unittest.TestSuite([RecordedState('test_recorded_match_idempotent_and_first_dry_run_writes_nothing')])


def t_recorded_physical_drift_refuses():
    return unittest.TestSuite([RecordedState('test_recorded_physical_drift_refuses_even_matching_incoming')])


def t_mechanical_retirement_restores_exact_picture():
    return unittest.TestSuite([RecordedState('test_mechanical_retirement_restores_exact_picture_and_valid_chain')])


# This same case checks the real publication guard over the full transition chain.
t_publication_chain_stays_valid = t_mechanical_retirement_restores_exact_picture


def t_unknown_absence_stays_refused():
    return unittest.TestSuite([
        RecordedState('test_unknown_sparse_absence_stays_refused'),
        RecordedState('test_different_restore_and_owner_retirement_stay_refused'),
        RecordedState('test_invalid_mechanical_retirement_stays_refused'),
        RecordedState('test_missing_recorded_picture_never_changes_selection_or_bypasses_sparse_guard')])


def t_normal_art_guards_remain():
    return unittest.TestSuite([
        RecordedState('test_existing_guards_apply_to_identical_first_install'),
        RecordedState('test_keep_cannot_be_displaced_and_first_event_passes_guard')])


def main():
    suite=unittest.TestSuite([
        t_exact_live_rehydration_keeps_the_record(),
        t_first_install_records_identical_bytes(),
        t_recorded_match_stays_idempotent(),
        t_recorded_physical_drift_refuses(),
        t_mechanical_retirement_restores_exact_picture(),
        t_unknown_absence_stays_refused(),
        t_normal_art_guards_remain()])
    r=unittest.TextTestRunner().run(suite)
    print('art recorded-state worst=%d broken promises; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    return 0 if r.wasSuccessful() else 1


if __name__=='__main__':raise SystemExit(main())
