"""The longest time between two recorded acts of a work or driver run, in the three measured versions. An act is what
measure_pairs.py calls an act: an Edit or a Write, or a Bash call that publishes, commits, writes a ledger note, close,
file, wait or verify, deploys, or starts a long wait. Read-only; run from the repo root. It answers: how long can a
run that works go with no recorded act? (the progress reading of design.md section 8)."""
import json, re, os, datetime as dt, statistics as st
src = open('design/specs/2026-11-25-sleep-and-resume/measure_pairs.py').read().split("recs = {}")[0]
exec(src.replace('os.path.dirname(__file__)', '"design/specs/2026-11-25-sleep-and-resume"'))
ACT2 = re.compile(ACT.pattern + r"|maturation\.py (live-row|red-seen)|lessons\.py add")
def acts(path, t0):
    """-> the times of the acts of a transcript at or after t0, and the first and last request times."""
    out, first, last = [], None, None
    for line in open(path, errors='replace'):
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if e.get('type') != 'assistant' or e.get('isSidechain') or not e.get('timestamp'):
            continue
        t = ts(e['timestamp'])
        if t0 and t < t0 - 5:
            continue
        first = first or t
        last = t
        for b in (e.get('message') or {}).get('content') or []:
            if b.get('type') == 'tool_use':
                n, i = b.get('name'), b.get('input') or {}
                if n in ('Edit', 'Write', 'NotebookEdit') or (n == 'Bash' and ACT2.search(i.get('command', ''))):
                    out.append(t)
    return out, first, last
def Pp(s): return dt.datetime.fromisoformat(s)
VERS = [('GimmeSomeSlack', '2026-11-23T02:24:00-08:00', '2026-11-24T15:02:00-08:00'),
        ('Pyrelands', '2026-11-26T13:25:00-08:00', '2026-11-29T18:06:00-08:00'),
        ('FlowWorks', '2026-11-14T23:49:00-08:00', '2026-11-29T15:16:00-08:00')]
BOUND = re.compile(r'-(steward|confirm|route|advance|seal-steward)-')
allg = []
for mod, a, b in VERS:
    A, B = Pp(a), Pp(b); gaps = []; n = 0
    for l in open('design/concepts/%s/version/run_spend.jsonl' % mod):
        if not l.strip():
            continue
        r = json.loads(l); end = Pp(r['at'])
        if end < A or end > B + dt.timedelta(hours=12) or BOUND.search(r['unit']) or ('-judge-' in r['unit'] and 'blind' in r['unit']):
            continue
        try:
            rec = json.load(open(os.path.join(D, r['unit'] + '.json')))
        except Exception:
            continue
        tp = tpath(rec.get('session')) if rec.get('session') else None
        if not tp:
            continue
        ac, first, last = acts(tp, rec.get('at'))
        if first is None:
            continue
        n += 1
        pts = [first] + ac + [last]
        gaps.extend((pts[i + 1] - pts[i]) / 60 for i in range(len(pts) - 1))
    gaps.sort(); allg += gaps
    if gaps:
        print('%-15s work and driver runs read %3d | gaps between acts %5d | median %5.1f min | 99th %6.1f | longest %6.1f; over 60 min: %d' % (
            mod, n, len(gaps), st.median(gaps), gaps[int(len(gaps) * 0.99)], gaps[-1], sum(1 for g in gaps if g > 60)))
allg.sort()
print('all: gaps %d | over 30 min %d | over 60 min %d | over 120 min %d | longest %.1f min' % (
    len(allg), sum(1 for g in allg if g > 30), sum(1 for g in allg if g > 60), sum(1 for g in allg if g > 120), allg[-1]))
