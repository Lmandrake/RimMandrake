#!/usr/bin/env python3
"""Fold a p9_sampler.py result into callers: by program, and by the caller groups that measurement.md names.

    python3 p9_aggregate.py <sampler.json> [N]        top N programs (default 25), then the groups
    python3 p9_aggregate.py <sampler.json> N --dll-cores C   also turn each group's share into cores of dllhost.exe

Instrument of item RIMMANDRAKE_MEASURE_WINDOWS_FILE_BRIDGE_ONE_CORE_FIFTEEN_CPU_DAYS. Reads a file; changes nothing.
"""
import argparse
import collections
import json
import re


def program(cmd):
    """One name per program: the first .py/.sh argument, else the binary (git takes its first argument)."""
    c = cmd.replace('"""', '')
    toks = c.split()
    if not toks:
        return '?'
    if 'Runs ON the machine whose games are read' in c:
        return 'pull_games.py remote reader (python3 -c)'
    for t in toks:
        if t.endswith('.py') or t.endswith('.sh'):
            return re.sub(r'^.*?/(src/|bin/|dev/)', r'\1', t)
    b = toks[0].split('/')[-1]
    if b == 'git':
        return 'git ' + (toks[1] if len(toks) > 1 else '')
    return b


def group(p):
    c, w = p['cmd'], p['cwd']
    if 'mirror.git' in c and '/mnt/d/Luke/dev/RimMandrake' in c:
        return 'A mirror refresh (rm-mirror.timer)'
    if ('Lodestar/bin/sync.py' in c or w.startswith('/mnt/d/ClaudeWork/retired-trees')
            or c.startswith('git -C /home/mandrake/dev/')):
        return 'B Lodestar sweep (sync.py and its git)'
    first = c.split()[0] if c.split() else ''
    if first.endswith('/claude') or first == 'claude' or '/claude/versions/' in first:
        return 'D Claude Code CLIs'
    if 'src/RimMandrake' in c and ('/treecheck' in c or 'selftest' in c):
        return 'E RimMandrake selftests (tree checks)'
    if 'src/RimMandrake' in c or 'design/specs' in c or w.startswith('/home/mandrake/rm/'):
        return 'C RimMandrake pipeline ticks and tools'
    return 'F other'


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('sampler_json')
    ap.add_argument('n', nargs='?', type=int, default=25)
    ap.add_argument('--dll-cores', type=float)
    a = ap.parse_args()
    d = json.load(open(a.sampler_json))
    S = d['total_p9_samples']
    print('sweeps', d['sweeps'], 'samples', S, 'mean tasks in 9P', round(S / max(d['sweeps'], 1), 2),
          'unreadable task-reads', d['unreadable_task_reads'], 'readable', d['readable_task_reads'])
    if not S:
        print('no task was seen in a 9P call: measured zero')
        return
    agg, n = collections.Counter(), collections.Counter()
    cwd = collections.defaultdict(collections.Counter)
    fds = collections.defaultdict(collections.Counter)
    grp, gn = collections.Counter(), collections.Counter()
    for p in d['procs']:
        k = program(p['cmd'])
        agg[k] += p['samples']
        n[k] += 1
        cwd[k][p['cwd']] += p['samples']
        for f in list(p.get('mnt_fds', {})) + list(p.get('mnt_fds_end', {})):
            fds[k][re.sub(r'/[^/]*$', '/', f)] += 1
        g = group(p)
        grp[g] += p['samples']
        gn[g] += 1
    for k, v in agg.most_common(a.n):
        print('%5.1f%% %6d procs=%-4d %s | cwd %s | fds %s' % (
            100 * v / S, v, n[k], k, cwd[k].most_common(1)[0][0][:60], [x for x, _ in fds[k].most_common(2)]))
    print('groups:')
    for k, v in sorted(grp.items()):
        cores = '' if a.dll_cores is None else '  ~%.2f cores' % (a.dll_cores * v / S)
        print('%-42s %5.1f%% procs=%d%s' % (k, 100 * v / S, gn[k], cores))


if __name__ == '__main__':
    main()
