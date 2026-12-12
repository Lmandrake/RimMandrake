"""Isolated entries for the last four Stage 3 bars; live readers stage nothing.

Exact commands and later-pass collection: evidence/wind_witness/live.md.
"""
import argparse
import json
import os
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
from modcheck import Suite, ExpectationFailed
suite=Suite('LeaningScrub')


def record(t,reading):
    detail=json.dumps(reading,sort_keys=True)
    print(detail,flush=True)
    if reading['outcome']=='UNMEASURED':
        t._record('UNMEASURED',detail)
        t.upstream_failed=True
        raise RuntimeError(reading['why'])
    if reading['outcome']!='PASS':raise ExpectationFailed(detail)


@suite.chain('scene_witness_observer',offline=True,inputs=[])
def scene_witness_observer(t):
    from selftest_witness_observer import run
    with t.component('witness_observer_reconstructs_and_rejects_corruption'):
        cases=run()
        record(t,dict(outcome='PASS',worst=0,limit=0,cases=cases))


@suite.chain('scene_wind_audio')
def scene_wind_audio(t):
    from check_wind_audio import evaluate
    with t.component('wind_audio_original_recordings_and_listening'):
        record(t,evaluate(getattr(t,'wind_audio_evidence',None) or os.environ.get('LSCRUB_WIND_AUDIO_EVIDENCE')))


@suite.chain('scene_vaporator')
def scene_vaporator(t):
    from check_vaporator import characterize
    with t.component('vaporator_characterization_only'):
        if os.environ.get('LSCRUB_VAPORATOR_SITTING')!='authorized':
            record(t,dict(outcome='UNMEASURED',worst=None,limit=0,cases=0,why='separately authorized vaporator sitting required; acceptance=False'))
        reading=characterize(t.bridge_call)
        print(json.dumps(reading,sort_keys=True),flush=True)
        record(t,dict(reading,outcome='UNMEASURED',why=reading['outcome']+': '+reading['why']+'; acceptance=False'))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=[name for name,fn in suite.chains])
    parser.add_argument('--evidence')
    args=parser.parse_args(argv)
    if args.scene=='scene_wind_audio':
        from check_wind_audio import evaluate
        r=evaluate(args.evidence or os.environ.get('LSCRUB_WIND_AUDIO_EVIDENCE'))
        print(json.dumps(r,sort_keys=True))
        return 0 if r['outcome']=='PASS' else 1
    if args.scene=='scene_vaporator':
        print('UNMEASURED: use modcheck bridge driver at separately authorized sitting; acceptance=False; worst=null; limit=0; cases=0')
        return 1
    from suite import TestContext
    t=TestContext(None,anchor=(0,0))
    scene_witness_observer(t)
    for c in t.components:print(c.name,c.verdict,c.detail or '')
    return 0 if t.components and all(c.verdict=='PASS' for c in t.components) else 1


if __name__=='__main__':sys.exit(main())
