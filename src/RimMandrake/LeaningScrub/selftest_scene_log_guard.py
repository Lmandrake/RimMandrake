#!/usr/bin/env python3
"""The source log guard sees owned faults, baseline noise and a missing living tap."""
import unittest
from types import SimpleNamespace
import scene_log_guard as L

class Session:
    def __init__(self):self.rows=[{'type':'Error','text':'OtherMod known noise','repeats':1}];self.lost=False
    def call(self,tool,**kw):
        if tool=='jawa/static_call':
            if not self.lost:self.rows.append({'type':'Warning','text':kw['args'],'repeats':1})
            return {'success':True}
        if tool=='jawa/drain_log':return {'success':True,'totalInBuffer':len(self.rows),'messages':self.rows[-kw['limit']:]}
        raise AssertionError(tool)

class Tests(unittest.TestCase):
    def make(self):
        s=Session();records=[];return s,SimpleNamespace(session=s,_record=lambda *a:records.append(a)),records
    def test_unrelated_baseline_and_window_noise_are_recorded(self):
        s,t,r=self.make();g=L.Guard(t,'test');s.rows.append({'type':'Error','text':'OtherMod current noise'});g.finish()
        self.assertEqual(r[-1][1]['owned_errors'],[]);self.assertEqual(r[-1][1]['control_errors'],['OtherMod known noise'])
    def test_owned_new_error_fails(self):
        s,t,r=self.make();g=L.Guard(t,'test');s.rows.append({'type':'Error','text':'[RM LeaningScrub] bad state'})
        with self.assertRaises(L.LogError):g.finish()
    def test_owned_baseline_does_not_hide_repeated_owned_error(self):
        s,t,r=self.make();s.rows.append({'type':'Error','text':'RimMandrake.LeaningScrub.BadException'});g=L.Guard(t,'test');s.rows.append(dict(s.rows[1]))
        with self.assertRaises(L.LogError):g.finish()
    def test_missing_start_sentinel_fails(self):
        s,t,r=self.make();g=L.Guard(t,'test');s.rows=[]
        with self.assertRaises(L.LogError):g.finish()
    def test_missing_end_sentinel_fails(self):
        s,t,r=self.make();g=L.Guard(t,'test');s.lost=True
        with self.assertRaises(L.LogError):g.finish()
    def test_guard_is_one_use(self):
        s,t,r=self.make();g=L.Guard(t,'test');g.finish();n=len(s.rows);g.finish();self.assertEqual(n,len(s.rows))

if __name__=='__main__':
    run=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    print('scene log worst=%d uncaught attribution/tap faults; limit=0; cases=%d'%(len(run.errors)+len(run.failures),run.testsRun))
    raise SystemExit(not run.wasSuccessful())
