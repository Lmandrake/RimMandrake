"""Read-only Stage 6 ecology evidence; no staging or bridge/clock call."""
import argparse
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
from modcheck import Suite, ExpectationFailed
from check_ecology import evaluate

suite=Suite('LeaningScrub')


def run(t,kind):
    r=evaluate(kind,getattr(t,'ecology_evidence',None) or os.environ.get('LSCRUB_ECOLOGY_EVIDENCE'))
    print(json.dumps(r,sort_keys=True),flush=True)
    with t.component(kind+'_captured_observations'):
        if r['outcome']=='UNMEASURED':
            t._record('UNMEASURED',r['why']);t.upstream_failed=True
            raise RuntimeError(r['why'])
        if r['outcome']!='PASS':raise ExpectationFailed(r['why'])


@suite.chain('scene_strangler')
def scene_strangler(t):run(t,'strangler')


@suite.chain('scene_tree_landmark')
def scene_tree_landmark(t):run(t,'tree_landmark')


@suite.chain('scene_tree_bank')
def scene_tree_bank(t):run(t,'tree_bank')


@suite.chain('scene_surrik')
def scene_surrik(t):run(t,'surrik')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=[n for n,_ in suite.chains]);parser.add_argument('--evidence')
    args=parser.parse_args(argv)
    reading=evaluate(args.scene.removeprefix('scene_'),args.evidence or os.environ.get('LSCRUB_ECOLOGY_EVIDENCE'))
    print(json.dumps(reading,sort_keys=True))
    return 0 if reading['outcome']=='PASS' else 1

if __name__=='__main__':sys.exit(main())
