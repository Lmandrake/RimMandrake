"""Synthetic instruments for sc_wind_audio/sc_vaporator/sc_witness_observer, never live evidence."""
import copy
import hashlib
import json
import os
import runpy
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import wave
HERE=Path(__file__).resolve().parent
try:
    import check_wind_audio as A
    import check_vaporator as V
    import validation_wind_witness as E
    import selftest_witness_observer as W
except ImportError as exc:
    print('FAIL missing assigned instrument:',exc)
    print('worst=3; limit=0; cases=3')
    sys.exit(1)


def packet(folder,rate=8000,channels=1):
    p=dict(scene='sc_wind_audio',build='build1',mod_list_hash='list1',look_id='look1',scene_fp='scene1',clips=[])
    for i,name in enumerate(A.ARMS):
        path=folder/(name+'.wav')
        with wave.open(str(path),'wb') as w:
            w.setnchannels(channels);w.setsampwidth(2);w.setframerate(rate)
            # Unique synthetic PCM bytes. Their sound is NOT a bar oracle.
            w.writeframes(struct.pack('<h',i+1)*rate*channels)
        p['clips'].append(dict(arm=name,file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(), recording='session1',start_frame=i*rate,end_frame=(i+1)*rate))
    dest=folder/'packet.json';dest.write_text(json.dumps(p))
    return dest,p


class Bridge:
    def __init__(self,things=None,broken=None):
        self.things=things or [];self.broken=broken;self.calls=[]
    def __call__(self,name,**args):
        self.calls.append((name,args))
        if name==self.broken:return dict(success=False)
        if name=='jawa/running_mods':return dict(success=True,packageIds=['composed','DLC'],loaded={'build':'real-read'})
        if name=='jawa/list_things':return dict(success=True,isCompleteList=True,things=copy.deepcopy(self.things))
        if name=='jawa/inspect_string':return dict(success=True,things=[dict(id=t['id'],inspect=['Observed actual current state'],error=None) for t in self.things])
        raise AssertionError('write or invented API: '+name)


class Tests(unittest.TestCase):
    def test_witness_observer(self):
        self.assertGreater(W.run(),900)

    def test_audio_valid_pcm_variations(self):
        for rate,channels in ((8000,1),(44100,2)):
            with tempfile.TemporaryDirectory() as tmp:
                path,p=packet(Path(tmp),rate,channels)
                with patch.object(A,'sealed',return_value=True):
                    r=A.evaluate(path)
                self.assertEqual(r['outcome'],'PASS',r)
                self.assertEqual((r['worst'],r['limit'],r['cases']),(0,0,16))

    def test_audio_missing_or_silent_is_not_pass(self):
        self.assertEqual(A.evaluate(None)['outcome'],'UNMEASURED')
        for arm in ('clear_day','fog_night','gale','return_clear','clear_day_restored'):
            with tempfile.TemporaryDirectory() as tmp:
                path,p=packet(Path(tmp));c=next(c for c in p['clips'] if c['arm']==arm)
                clip=Path(tmp)/c['file']
                with wave.open(str(clip),'wb') as w:
                    w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*16000)
                c['sha256']=hashlib.sha256(clip.read_bytes()).hexdigest();path.write_text(json.dumps(p))
                with patch.object(A,'sealed',return_value=True):r=A.evaluate(path)
                self.assertEqual(r['outcome'],'FAIL',r)
                self.assertIn('digital silence',r['why'])

    def test_audio_rejects_tamper_missing_regime_and_reused_recording(self):
        for damage in ('tamper','missing','duplicate','reuse','escape','empty'):
            with tempfile.TemporaryDirectory() as tmp:
                path,p=packet(Path(tmp))
                if damage=='tamper':(Path(tmp)/p['clips'][0]['file']).write_bytes(b'changed')
                if damage=='missing':p['clips'].pop()
                if damage=='duplicate':p['clips'][-1]=p['clips'][0]
                if damage=='reuse':p['clips'][1]=dict(p['clips'][0],arm=p['clips'][1]['arm'])
                if damage=='escape':p['clips'][0]['file']='../outside.wav'
                if damage=='empty':p['clips'][0]['sha256']=''
                path.write_text(json.dumps(p))
                with patch.object(A,'sealed',return_value=True):r=A.evaluate(path)
                self.assertNotEqual(r['outcome'],'PASS',(damage,r))

    def test_audio_rejects_one_file_claimed_for_two_intervals(self):
        with tempfile.TemporaryDirectory() as tmp:
            path,p=packet(Path(tmp))
            clear,gale=(next(c for c in p['clips'] if c['arm']==arm) for arm in ('clear_day','gale'))
            gale.update(file=clear['file'],sha256=clear['sha256'])
            path.write_text(json.dumps(p))
            with patch.object(A,'sealed',return_value=True):
                r=A.evaluate(path)
            self.assertEqual(r['outcome'],'UNMEASURED',r)

    def test_distinct_clips_cannot_overlap_in_one_recording(self):
        with tempfile.TemporaryDirectory() as tmp:
            path, p = packet(Path(tmp))
            first, second = p['clips'][:2]
            second.update(start_frame=first['end_frame'] - 1, end_frame=second['end_frame'] - 1)
            path.write_text(json.dumps(p))
            with patch.object(A, 'sealed', return_value=True):
                reading = A.evaluate(path)
            self.assertEqual(reading['outcome'], 'UNMEASURED', reading)
            self.assertIn('same recording interval reused', reading['why'])

    def test_audio_identical_quiet_controls_are_valid(self):
        with tempfile.TemporaryDirectory() as tmp:
            path,p=packet(Path(tmp))
            for c in p['clips']:
                if c['arm'].endswith('_muted') or c['arm']=='stall':
                    dest=Path(tmp)/c['file']
                    with wave.open(str(dest),'wb') as w:
                        w.setnchannels(1);w.setsampwidth(2);w.setframerate(8000);w.writeframes(b'\0'*16000)
                    c['sha256']=hashlib.sha256(dest.read_bytes()).hexdigest()
            path.write_text(json.dumps(p))
            with patch.object(A,'sealed',return_value=True):r=A.evaluate(path)
            self.assertEqual(r['outcome'],'PASS',r)

    def test_audio_requires_real_listening_seal(self):
        sys.path.insert(0,str(HERE.parent/'rimflow'))
        import sealed_looks as J
        with tempfile.TemporaryDirectory() as tmp:
            path,p=packet(Path(tmp))
            good=dict(kind='live_game',scene='sc_wind_audio',look_id='look1',scene_fp='scene1',
                      scope=['wind_audio','wind_sound'],passed=['wind_audio','wind_sound'],audio_manifest_sha256=A.manifest_sha256(p))
            mutations=[{},dict(void=True),dict(kind='art'),dict(scene='other'),dict(look_id='other'),
                       dict(scene_fp='other'),dict(scope=['wind_audio']),dict(passed=[]),dict(passed=['wind_audio']),dict(audio_manifest_sha256='other')]
            for i,change in enumerate(mutations):
                with patch.object(J,'read_sealed_verdicts',return_value=[dict(good,**change)]), \
                     patch.object(J,'valid_seal',return_value=True), \
                     patch.object(J,'picture_look_valid',return_value=True) as match:
                    r=A.evaluate(path)
                self.assertEqual(r['outcome'],'PASS' if i==0 else 'UNMEASURED',(change,r))
                if i==0:match.assert_called_once_with(good,'build1','list1')
            for seal,identity in ((False,True),(True,False)):
                with patch.object(J,'read_sealed_verdicts',return_value=[good]),patch.object(J,'valid_seal',return_value=seal),patch.object(J,'picture_look_valid',return_value=identity):
                    self.assertEqual(A.evaluate(path)['outcome'],'UNMEASURED')

    def test_listening_seal_binds_original_audio_manifest(self):
        sys.path.insert(0,str(HERE.parent/'rimflow'))
        import sealed_looks as J
        with tempfile.TemporaryDirectory() as tmp:
            path,p=packet(Path(tmp))
            row=dict(kind='live_game',scene='sc_wind_audio',look_id='look1',scene_fp='scene1',
                     scope=['wind_audio','wind_sound'],passed=['wind_audio','wind_sound'])
            with patch.object(J,'read_sealed_verdicts',return_value=[row]),patch.object(J,'valid_seal',return_value=True),patch.object(J,'picture_look_valid',return_value=True):
                self.assertEqual(A.evaluate(path)['outcome'],'UNMEASURED','picture-only seal accepted as listening evidence')

    def test_vaporator_present_absent_and_wreck_are_characterization(self):
        for things in ([],[dict(id='Wreck1',def_='unused',**{'def':'RM_WindVaporatorWreck'})],[{'id':'Vaporator1','def':'RM_WindVaporator'}]):
            b=Bridge(things);r=V.characterize(b)
            self.assertEqual(r['outcome'],'CHARACTERIZED',r)
            self.assertIs(r['acceptance'],False)
            self.assertEqual(r['vaporators'],things)
            self.assertTrue(all(n in ('jawa/running_mods','jawa/list_things','jawa/inspect_string') for n,a in b.calls))
            self.assertEqual(sum(n=='jawa/inspect_string' for n,a in b.calls),bool(things))

    def test_vaporator_unreadable_or_truncated_is_not_characterized(self):
        for broken in ('jawa/running_mods','jawa/list_things','jawa/inspect_string'):
            self.assertEqual(V.characterize(Bridge([{'id':'V1','def':'RM_WindVaporator'}],broken))['outcome'],'UNMEASURED')
        class Incomplete(Bridge):
            def __call__(self,name,**kw):
                r=super().__call__(name,**kw)
                if name=='jawa/list_things':r['isCompleteList']=False
                return r
        self.assertEqual(V.characterize(Incomplete())['outcome'],'UNMEASURED')

    def test_vaporator_unreadable_inspect_row_is_unmeasured(self):
        class BrokenInspect(Bridge):
            def __call__(self,name,**kw):
                if name=='jawa/inspect_string':
                    return dict(success=True,things=[None])
                return super().__call__(name,**kw)

        r=V.characterize(BrokenInspect([{'id':'V1','def':'RM_WindVaporator'}]))
        self.assertEqual(r['outcome'],'UNMEASURED',r)

    def test_registered_scenes_reach_their_checks(self):
        from suite import TestContext

        root=HERE.parents[2]
        # The table maker gets scene entry points from this registry.
        scenes=json.loads((root/'design/concepts/LeaningScrub/scenes.json').read_text())['scenes']
        entries={s['id']:s['entry_point'].split('::') for s in scenes}
        for scene in ('sc_witness_observer','sc_wind_audio','sc_vaporator'):
            with self.subTest(scene=scene):
                file,name=entries[scene]
                module=runpy.run_path(str(root/file))
                chain=dict(module['suite'].chains)[name]
                t=TestContext(None,anchor=(0,0))
                if scene=='sc_witness_observer':
                    with patch.object(W,'run',wraps=W.run) as run:
                        chain(t)
                    run.assert_called_once_with()
                    self.assertEqual([c.verdict for c in t.components],['PASS'])
                elif scene=='sc_wind_audio':
                    t.wind_audio_evidence='fixture-packet'
                    with patch.object(A,'evaluate',return_value=dict(outcome='PASS')) as evaluate:
                        chain(t)
                    evaluate.assert_called_once_with('fixture-packet')
                    self.assertEqual([c.verdict for c in t.components],['PASS'])
                else:
                    bridge=Bridge([{'id':'V1','def':'RM_WindVaporator'}])
                    t.bridge_call=bridge
                    with patch.dict(os.environ,LSCRUB_VAPORATOR_SITTING='authorized'):
                        chain(t)
                    self.assertEqual([c.verdict for c in t.components],['UNMEASURED'])
                    self.assertEqual([name for name,args in bridge.calls],
                                     ['jawa/running_mods','jawa/list_things','jawa/inspect_string'])

    def test_entries_and_no_packet_cli(self):
        self.assertEqual(set(dict(E.suite.chains)),{'scene_wind_audio','scene_vaporator','scene_witness_observer'})
        self.assertIn('scene_witness_observer',E.suite.offline_chains)
        r=subprocess.run([sys.executable,'-B',str(HERE/'validation_wind_witness.py'),'scene_wind_audio'],capture_output=True,text=True,env={'PATH':'/usr/bin:/bin'})
        self.assertEqual(r.returncode,1,r.stderr)
        self.assertEqual(json.loads(r.stdout)['outcome'],'UNMEASURED')


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    print(f'wind_witness worst={len(result.failures)+len(result.errors)} failed instrument promises; limit=0; cases={result.testsRun}',flush=True)
    sys.exit(0 if result.wasSuccessful() else 1)
