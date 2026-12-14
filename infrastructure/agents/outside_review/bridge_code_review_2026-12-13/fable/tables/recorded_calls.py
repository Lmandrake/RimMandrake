#!/usr/bin/env python3
"""Count real tool calls from the client's evidence log (bounded, rotating; covers only its window).
Usage: recorded_calls.py <tool_usage.csv> <out.csv> <log> [<log>...]"""
import sys, json, csv, collections
usage, out, logs = sys.argv[1], sys.argv[2], sys.argv[3:]
n = collections.Counter(); scripts = collections.defaultdict(set); clients = collections.Counter(); seats = collections.Counter()
tmin = tmax = None; bad = 0; rows = 0; outcome = collections.Counter()
for p in logs:
    for line in open(p, encoding='utf-8', errors='replace'):
        try: r = json.loads(line)
        except Exception: bad += 1; continue
        rows += 1
        if r.get('ev') == 'end': outcome[r.get('outcome')] += 1
        if r.get('ev') != 'start': continue
        t = r.get('t'); tmin = t if tmin is None or t < tmin else tmin; tmax = t if tmax is None or t > tmax else tmax
        n[r.get('tool')] += 1; scripts[r.get('tool')].add(r.get('script')); clients[r.get('client')] += 1; seats[r.get('seat')] += 1
known = {r['tool']: r for r in csv.DictReader(open(usage))}
print('rows', rows, 'unparsed', bad, 'start rows', sum(n.values()), 'window', tmin, '->', tmax)
print('clients', clients.most_common(8)); print('seats', seats.most_common(8)); print('outcomes', outcome.most_common(8))
comp = {t: c for t, c in n.items() if t in known}; plat = {t: c for t, c in n.items() if t not in known}
print('companion tools called', len(comp), 'of', len(known), 'calls', sum(comp.values()), '| platform tools called', len(plat), 'calls', sum(plat.values()))
print('platform top', sorted(plat.items(), key=lambda x: -x[1])[:25])
top = sorted(comp.items(), key=lambda x: -x[1]); tot = sum(comp.values()); acc = 0
for i, (t, c) in enumerate(top, 1):
    acc += c
    if i in (10, 25, 50, 100, 150): print(f'top {i} companion tools carry {acc/tot:.1%}')
print('top 30', top[:30])
cls = collections.Counter(); 
for t, r in known.items(): cls[(r['cls'], 'called' if t in comp else 'not_called')] += 1
print('static class x recorded', sorted(cls.items()))
print('recorded-called tools with no python mention:', sorted(t for t in comp if known[t]['cls'] != 'live'))
with open(out, 'w', newline='') as f:
    w = csv.writer(f); w.writerow(['tool', 'companion', 'recorded_calls', 'distinct_scripts', 'static_class'])
    for t, c in sorted(n.items(), key=lambda x: -x[1]): w.writerow([t, int(t in known), c, len(scripts[t]), known[t]['cls'] if t in known else 'platform'])
