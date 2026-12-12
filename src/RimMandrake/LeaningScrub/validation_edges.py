"""Stage 6 captured-observation checks; no staging, bridge call or clock advance.

Run with LSCRUB_EDGE_EVIDENCE=/absolute/packet.json or --evidence PATH.
The live driver collects the original readings during the landed live pass.
"""
import argparse
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:
        sys.path.insert(0,str(path))
from modcheck import Suite, ExpectationFailed
from check_edge_evidence import evaluate

suite=Suite('LeaningScrub')


def run(t, kind):
    reading=evaluate(kind,getattr(t,'edge_evidence',None) or os.environ.get('LSCRUB_EDGE_EVIDENCE'))
    with t.component(kind+'_captured_observations'):
        detail=json.dumps(reading,sort_keys=True)
        print(detail,flush=True)
        if reading['outcome']=='UNMEASURED':
            t._record('UNMEASURED',detail)
            t.upstream_failed=True
            raise RuntimeError(reading['why'])
        if reading['outcome']!='PASS':
            raise ExpectationFailed(detail)


@suite.chain('scene_shedding')
def scene_shedding(t):
    run(t,'shedding')


@suite.chain('scene_shokka')
def scene_shokka(t):
    run(t,'shokka')


@suite.chain('scene_shirrel_flight')
def scene_shirrel_flight(t):
    run(t,'shirrel_flight')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=[name for name,fn in suite.chains])
    parser.add_argument('--evidence')
    args=parser.parse_args(argv)
    reading=evaluate(args.scene.removeprefix('scene_'),args.evidence or os.environ.get('LSCRUB_EDGE_EVIDENCE'))
    print(json.dumps(reading,sort_keys=True))
    return 0 if reading['outcome']=='PASS' else 1


if __name__=='__main__':
    sys.exit(main())
