"""Read real economy capture evidence. No staging, game clock or gameplay write."""
import json
import os
from pathlib import Path
import sys
HERE=Path(__file__).resolve().parent
for p in (HERE,HERE.parent/'Utils',HERE.parent/'Utils/modcheck'):
    if str(p) not in sys.path:sys.path.insert(0,str(p))
from modcheck import Suite,ExpectationFailed
from economy_capture import evaluate
suite=Suite('LeaningScrub')
SUPPORTS = ('economy_observer',)
@suite.chain('scene_economy_production_observer')
def scene_economy_production_observer(t):
    path=getattr(t,'economy_capture',None) or os.environ.get('LSCRUB_ECONOMY_CAPTURE')
    packet=json.loads(Path(path).read_text()) if isinstance(path,(str,Path)) else path
    r=evaluate(packet)
    print(json.dumps(r,sort_keys=True),flush=True)
    with t.component('economy_production_snapshots_and_events'):
        if r['outcome']=='UNMEASURED':
            t._record('UNMEASURED',r['why']);t.upstream_failed=True;raise RuntimeError(r['why'])
        if r['outcome']!='PASS':raise ExpectationFailed(r['why'])
if __name__=='__main__':
    p=os.environ.get('LSCRUB_ECONOMY_CAPTURE');r=evaluate(json.loads(Path(p).read_text()) if p else None)
    print(json.dumps(r,sort_keys=True));sys.exit(0 if r['outcome']=='PASS' else 1)
