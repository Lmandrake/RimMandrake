"""The cold deploy and game load, from the deploy units' own records: dispatcher/maturation/game_deploy/<Mod>.log holds one
JSON record for each deploy unit that ended (at = its start, end, state). Read-only. Run from the repo root."""
import glob, json, statistics as st
recs, bad = [], 0
for p in sorted(glob.glob('/mnt/d/ClaudeWork/rimmandrake/dispatcher/maturation/game_deploy/*.log')):
    txt = open(p, encoding='utf-8', errors='replace').read()
    dec, i = json.JSONDecoder(), 0
    while i < len(txt):
        j = txt.find('{', i)
        if j < 0:
            break
        try:
            o, k = dec.raw_decode(txt, j)
        except ValueError:
            bad += 1
            i = j + 1
            continue
        i = k
        if isinstance(o, dict) and 'end' in o:
            recs.append((p.split('/')[-1], o))
print('records with an end:', len(recs), '| text that did not parse:', bad)
keys = sorted({k for _, o in recs for k in o})
print('fields:', keys)
import collections
print('states:', dict(collections.Counter(str(o.get('state')) for _, o in recs)), '| kinds:', dict(collections.Counter(str(o.get('kind')) for _, o in recs)))
ok = [(n, o) for n, o in recs if str(o.get('state')).lower() in ('ok', 'done', 'deployed')]
print('ok records:', len(ok), 'of', len(recs))
dur = sorted((o['end'] - o['at']) / 60 for _, o in ok if isinstance(o.get('at'), (int, float)) and isinstance(o.get('end'), (int, float)))
if dur:
    print('minutes from start to end: n=%d min %.1f median %.1f max %.1f' % (len(dur), dur[0], st.median(dur), dur[-1]))
    print('each:', ' '.join('%.1f' % d for d in dur))
else:
    print('UNMEASURED: no ok record carries a start and an end')
