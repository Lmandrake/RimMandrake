"""How often a fresh read of a fix reported a second significant fault. Read-only; run from the repo root.
Fresh-reader tickets: ledger items named RIMMANDRAKE_READ_FIX_<sha>_WITH_FRESH_EYES. A flag: a FLAGGED line of
`code_review_status.py list --flagged` (a file whose one blind reread of a fix also found and fixed a significant
finding). A flag line names the fix by its sha in most cases."""
import collections, glob, json, re, subprocess, sys
ev = collections.defaultdict(list)
for p in glob.glob('infrastructure/state/ledger/events/*.jsonl'):
    for l in open(p, encoding='utf-8'):
        l = l.strip()
        if not l:
            continue
        e = json.loads(l)
        if re.match(r'RIMMANDRAKE_READ_FIX_.*_WITH_FRESH_EYES', e.get('id') or ''):
            ev[e['id']].append(e)
closed = [i for i, v in ev.items() if any(x.get('event') == 'close' for x in v)]
first = min(x['ts'] for v in ev.values() for x in v if x.get('ts'))
print('fresh-reader tickets: %d, closed %d, first event %s' % (len(ev), len(closed), first))
out = subprocess.run([sys.executable, 'src/RimMandrake/Utils/code_review_status.py', 'list', '--flagged'],
                     capture_output=True, text=True).stdout
n, shas, nosha = 0, set(), 0
for l in out.splitlines():
    m = re.search(r'(2026-\d\d-\d\d)T', l)
    if not (l.startswith('FLAGGED') and m and m.group(1) >= first[:10]):
        continue
    n += 1
    s = re.findall(r'\b[0-9a-f]{10}\b', l.split('BENCH:', 1)[-1] if 'BENCH:' in l else l)
    if s:
        shas.add(s[0].lower())
    else:
        nosha += 1
print('flagged files since %s: %d | distinct fixes named by sha: %d | flags that name no sha: %d' % (first[:10], n, len(shas), nosha))
if closed:
    print('share of closed fresh reads that ended in a flag: %.1f%% to %.1f%% (the flags with no sha are 0 to %d more fixes)'
          % (100.0 * len(shas) / len(closed), 100.0 * (len(shas) + nosha) / len(closed), nosha))
