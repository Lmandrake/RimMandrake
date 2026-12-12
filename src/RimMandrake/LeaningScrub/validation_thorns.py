"""Stage 6 observation readers; no staging, clock advance or bridge writes.

Use LSCRUB_THORNS_EVIDENCE=/absolute/packet.json or --evidence PATH.
The gated live pass supplies original observations and a matching fresh look.
"""
import argparse
import json
import os
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
for path in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(path) not in sys.path:sys.path.insert(0,str(path))
from modcheck import Suite, ExpectationFailed
from check_thorns import evaluate

suite = Suite('LeaningScrub')


def run(t, kind):
    reading=evaluate(kind,getattr(t,'thorns_evidence',None) or os.environ.get('LSCRUB_THORNS_EVIDENCE'))
    with t.component(kind+'_captured_observations'):
        detail=json.dumps(reading,sort_keys=True)
        print(detail,flush=True)
        if reading['outcome']=='UNMEASURED':
            t._record('UNMEASURED',detail)
            t.upstream_failed=True
            raise RuntimeError(reading['why'])
        if reading['outcome']!='PASS':raise ExpectationFailed(detail)


@suite.chain('scene_twitcher')
def scene_twitcher(t):
    run(t,'twitcher')


@suite.chain('scene_thornhold_quill')
def scene_thornhold_quill(t):
    run(t,'thornhold_quill')


@suite.chain('scene_thornhold_den')
def scene_thornhold_den(t):
    run(t,'thornhold_den')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('scene',choices=[name for name,fn in suite.chains])
    parser.add_argument('--evidence')
    args=parser.parse_args(argv)
    reading=evaluate(args.scene.removeprefix('scene_'),args.evidence or os.environ.get('LSCRUB_THORNS_EVIDENCE'))
    print(json.dumps(reading,sort_keys=True))
    return 0 if reading['outcome']=='PASS' else 1


if __name__=='__main__':sys.exit(main())
