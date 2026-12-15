#!/usr/bin/env python3
"""scene_sitting_sum.py <Mod>: read the sitting report (sitting.jsonl), each scene's result file and log, and write one
summary JSON per mod (the page's table is built from it). Reads only; touches no game.  Python 3 (WSL)."""
import glob
import json
import os
import re
import subprocess
import sys

mod = sys.argv[1]
SH = '/mnt/d/ClaudeWork/rimmandrake/showings/scene_sitting_%s_20261214' % mod
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import scene_sitting_run as R

rows = [json.loads(l) for l in open(SH + '/sitting.jsonl', encoding='utf-8')]
manifest = {r[1]: r for r in R.MANIFEST[mod]}
order = []
for r in R.MANIFEST[mod]:
    if r[0] not in order:
        order.append(r[0])


def claims_of(filename):
    if not filename:
        return []
    out = []
    p = os.path.join(SH, filename)
    if os.path.exists(p):
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:                                   # noqa: BLE001
            d = None
        if isinstance(d, dict):
            if isinstance(d.get('rows'), list):             # a concept scene or a proof with rows
                for x in d['rows']:
                    out.append((x.get('id') or x.get('name'), x.get('status') or x.get('verdict'), x.get('kind') or x.get('class') or '', str(x.get('detail', ''))[:200]))  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            for c in d.get('components') or []:               # the northstar driver (Pyrelands): its chains; a chain not run is skipped#n
                if c.get('chain') and not str(c.get('name', '')).startswith('skipped'):
                    out.append((c['chain'] + '.' + c['name'], c.get('verdict'), '', str(c.get('evidenceFull') or '')[:240]))  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
            for ch in d.get('chains') or []:                # a modcheck chain
                for c in ch.get('components') or []:
                    out.append((ch['name'] + '.' + c['name'], c.get('verdict'), c.get('execution') or '', str(c.get('detail') or '')[:200]))  # cut-ok: diagnostic text in a run record; the full text is in the scene's own log
    return out


reloads = {}
if os.path.exists(SH + '/reloads.jsonl'):
    for l in open(SH + '/reloads.jsonl'):
        r = json.loads(l)
        reloads.setdefault(r['scene'], []).append(r)
res = []
for sc, sid, script, args in R.MANIFEST[mod]:
    mine = [r for r in rows if r['label'].split(' try')[0] == sid]
    ok = [r for r in mine if R.has_keeper(r)]
    last = (ok or mine or [None])[-1]
    d = {'scenario': sc, 'n': order.index(sc) + 1, 'scene': sid, 'tries': len(mine), 'staged': bool(ok), 'script': script, 'args': args}
    if last:
        h = last['hold']
        d.update({'label': last['label'], 'save': (h.get('save') or '').split('\\')[-1] if ok else None, 'save_bytes': h.get('save_bytes'),
                  'capture': h.get('capture'), 'started': last['started'], 'ended': last['ended'], 'wall_s': last['wall_s'],
                  'hold_cost_s': last.get('hold_cost_s'), 'split_s': last['split_s'], 'calls': last['calls'], 'exit': last['exit'],
                  'error': last['error'], 'hold_at_s': h.get('at_s'), 'hold_tool': h.get('trigger_tool'), 'camera': h.get('camera'),
                  'hostiles': h.get('hostiles_alive'), 'clock': (h.get('clock') or {}).get('ticksGame') if isinstance(h.get('clock'), dict) else None,
                  'all_walls': [(r['label'], r['wall_s'], r['triggered']) for r in mine]})
    # Legacy runs shared sid.json. Only the last legacy attempt can own it.
    result_file = last.get('result_file') if last else None
    legacy = [r for r in mine if 'result_file' not in r]
    if legacy and last is legacy[-1]:
        result_file = sid + '.json'
    d['claims'] = claims_of(result_file)
    d['reloads'] = reloads.get(sid, [])
    res.append(d)
json.dump(res, open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', '..', 'Transient', 'sit', 'sum_%s.json' % mod), 'w'), indent=1)
for d in res:
    c = {}
    for x in d['claims']:
        c[x[1]] = c.get(x[1], 0) + 1
    print('%-44s staged=%-5s wall=%-6s claims=%s' % (d['scene'], d['staged'], d.get('wall_s'), c))
