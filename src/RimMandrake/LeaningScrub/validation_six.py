"""Read-only Stage 6 six evidence; no staging or bridge/clock call."""
import argparse
import json
import os
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
from modcheck import Suite, ExpectationFailed
from check_six import evaluate

suite=Suite('LeaningScrub')


def run(t,kind):
    r=evaluate(kind,getattr(t,'six_evidence',None) or os.environ.get('LSCRUB_SIX_EVIDENCE'))
    print(json.dumps(r,sort_keys=True),flush=True)
    with t.component(kind+'_captured_observations'):
        if r['outcome']=='UNMEASURED':
            t._record('UNMEASURED',r['why']);t.upstream_failed=True
            raise RuntimeError(r['why'])
        if r['outcome']!='PASS':raise ExpectationFailed(r['why'])


@suite.chain('scene_sworn')
def scene_sworn(t):run(t,'sworn')


@suite.chain('scene_tree_shed')
def scene_tree_shed(t):run(t,'tree_shed')


@suite.chain('scene_tree_scratch')
def scene_tree_scratch(t):run(t,'tree_scratch')


@suite.chain('scene_tree_healing')
def scene_tree_healing(t):run(t,'tree_healing')


@suite.chain('scene_tree_traces')
def scene_tree_traces(t):run(t,'tree_traces')


@suite.chain('scene_tanglefuzz')
def scene_tanglefuzz(t):run(t,'tanglefuzz')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=[n for n,_ in suite.chains]);parser.add_argument('--evidence')
    args=parser.parse_args(argv)
    reading=evaluate(args.scene.removeprefix('scene_'),args.evidence or os.environ.get('LSCRUB_SIX_EVIDENCE'))
    print(json.dumps(reading,sort_keys=True))
    return 0 if reading['outcome']=='PASS' else 1

if __name__=='__main__':sys.exit(main())
