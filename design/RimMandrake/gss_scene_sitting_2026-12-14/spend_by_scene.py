#!/usr/bin/env python3
"""Per-scene run counts and an ATTRIBUTED (not measured) token split for GimmeSomeSlack 0.4.0.
run_spend.jsonl is per detached run, never per scene. A run's tokens are split equally across the
scene keys that have visit rows stamped inside the run's window (start = at - wall_s, end = at + 5 min).
Read only. Prints JSON."""
import json, datetime as dt, collections, sys
V = 'design/concepts/GimmeSomeSlack/version/'
def t(s): return dt.datetime.fromisoformat(s)
rows = []
for i in (1, 2, 3, 4):
    for l in open(f'{V}in_game/visit_{i}/rows.jsonl'):
        if l.strip():
            d = json.loads(l); d['visit'] = i; rows.append(d)
def key(r):
    k = r['test']
    return k if k.startswith('sc_') else 'P_* proof rows'
runs = [json.loads(l) for l in open(V + 'run_spend.jsonl')]
runs = [r for r in runs if r['at'] >= '2026-12-10' and r.get('stage') == 'in_game']
attr = collections.defaultdict(float); assigned = 0.0; total = 0.0; unassigned = []
for r in runs:
    end = t(r['at']); start = end - dt.timedelta(seconds=r['wall_s']); end += dt.timedelta(minutes=5)
    keys = {key(x) for x in rows if start <= t(x['at']) <= end}
    total += r['tokens']
    if not keys: unassigned.append(r['unit']); continue
    for k in keys: attr[k] += r['tokens'] / len(keys)
    assigned += r['tokens']
groups = collections.defaultdict(set); verdicts = collections.defaultdict(collections.Counter)
for x in rows:
    groups[key(x)].add((x['visit'], x.get('job') or x.get('unit') or x['at'])); verdicts[key(x)][x['verdict']] += 1
out = dict(total_tokens_weighted_v2=int(total), assigned=int(assigned), unassigned_runs=unassigned,
    scenes={k: dict(run_groups=len(groups[k]), rows=sum(verdicts[k].values()), verdicts=dict(verdicts[k]),
                    attributed_tokens=int(attr.get(k, 0))) for k in sorted(groups)})
json.dump(out, sys.stdout, indent=1)
