"""Adversarial records for native growth observations; no simulated game verdict."""
import copy
import importlib
import unittest


def frame(tick=10):
    return dict(schema=1,source='native_home_routes',map=7,tile=3,tick=tick,size=[250,250],biome='RM_LeaningScrub',
        wind=[1.,0.],weather='RM_Gale',plants=[dict(id='tail',**{'def':'RM_WalkingVenomvine'},at=[1,0],growth=1.),
        dict(id='front',**{'def':'RM_WalkingVenomvine'},at=[2,0],growth=1.)],originals=[],settings=dict(walking_cap=120),items=[])


def walking():
    before=frame();after=frame(11);after['plants']=[after['plants'][1],dict(id='new',**{'def':'RM_WalkingVenomvine'},at=[3,0],growth=.05)]
    after['items']=[dict(id='cane',**{'def':'RM_DeadVenomvine'},at=[1,0],count=10)]
    return dict(sequence=1,tick=11,kind='walking',data=dict(natural=True,was_gale=False,cane=[dict(source='tail',item='cane',at=[1,0],count=10,placed=True)],before=before,after=after,ids=['tail','front'],
        x=[1,2],z=[0,0],growth=[1.,1.],smothered=[False,False],cap=120,wind=[1.,0.],
        chances=[dict(index=0,stand=[0,1],probability=.5,result=True,draws=[.2])],destinations=[dict(**{'from':1},at=[3,0],allowed=True)],
        ranges=[dict(lo=1,hi=2,value=1)],spawn_from=[1],spawn_x=[3],spawn_z=[0],spawn_k=[1],kills=[0]))


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.P=importlib.import_module('home_growth_observation')
    def test_native_snapshot_requires_original_channels(self):
        self.P.snapshot(frame())
        for key in ('source','map','tick','wind','plants','settings'):
            bad=frame();bad.pop(key)
            with self.subTest(key=key),self.assertRaises(self.P.Unmeasured):self.P.snapshot(bad)
    def test_walking_retains_actual_source_and_draw(self):
        event=walking();out=self.P.walking_step(event,['tail','front'])
        self.assertEqual(out['spawns'][0]['source'],'front');self.assertEqual(out['spawns'][0]['id'],'new')
        self.assertEqual(out['tail_trials'][0]['draw'],.2);self.assertEqual(out['tail_trials'][0]['cane'],10)
    def test_no_inferred_draw_or_runner_identity(self):
        changes=[lambda e:e['data']['chances'][0].update(draws=[]),lambda e:e['data']['chances'][0].update(draws=[.2,.3]),
                 lambda e:e['data']['chances'][0].update(index=100),lambda e:e['data'].update(natural=False),
                 lambda e:e['data'].update(was_gale=True),
                 lambda e:(e['data'].update(cap=2),e['data']['before']['settings'].update(walking_cap=2)),
                 lambda e:e['data']['after']['plants'].append(dict(id='extra',**{'def':'RM_WalkingVenomvine'},at=[9,9],growth=1.)),
                 lambda e:e['data'].update(cane=[]),
                 lambda e:e['data']['after']['plants'][-1].update(id='front'),lambda e:e['data']['after'].update(map=8),
                 lambda e:e['data']['chances'][0].update(result=False),lambda e:e['data'].update(spawn_from=[100])]
        for change in changes:
            e=walking();change(e)
            with self.subTest(change=change),self.assertRaises(self.P.Unmeasured):self.P.walking_step(e,['tail','front'])
    def test_capture_needs_complete_bounded_sequence(self):
        packet=dict(schema=1,source='native_home_routes',capture='A',active=False,complete=True,failure=None,install_errors=[],frame=frame(11),events=[walking()])
        self.P.packet(packet)
        for key,value in [('active',True),('complete',False),('install_errors',['changed native signature']),('failure','overflow')]:
            e=copy.deepcopy(packet);e[key]=value
            with self.assertRaises(self.P.Unmeasured):self.P.packet(e)

if __name__=='__main__':
    r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(Native))
    print('home growth observation worst=%d accepted corruptions; limit=0; cases=%d'%(len(r.failures)+len(r.errors),r.testsRun),flush=True)
    raise SystemExit(not r.wasSuccessful())
