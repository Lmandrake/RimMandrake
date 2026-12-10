#!/usr/bin/env python3
"""Reproduce the read-only ten-fix study. Run from this checkout; writes study.json beside this script."""
import collections
import glob
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / 'src/RimMandrake/rimflow'))
import maturation as M
import rerun_relation as R


def command_groups(tests):
    """A complete executable command is one batch; a bare script/entry is not a measured batch."""
    return {t: (' '.join(s.get('command', '').split()) if re.match(r'^(?:python(?:3|\.exe)?|\w+=)',
                  s.get('command', '')) else 'unresolved-command:' + t) for t, s in tests.items()}


def greedy_cover(coverage, universe, mandatory, groups=None):
    """Deterministic greedy cover, after mandatory red checks. Group cost is one invocation, not one row."""
    groups = groups or {t: t for t in coverage}
    batches = collections.defaultdict(set)
    for t in coverage:
        batches[groups[t]].add(t)
    selected_groups = {groups[t] for t in mandatory}
    chosen = set().union(*(batches[g] for g in selected_groups)) if selected_groups else set()
    remaining = set(universe) - set().union(*(coverage[t] for t in chosen)) if chosen else set(universe)
    while remaining:
        options = []
        for g, ts in batches.items():
            if g in selected_groups:
                continue
            gain = remaining & set().union(*(coverage[t] for t in ts))
            options.append((-len(gain), len(ts), g, gain))
        if not options:
            break
        _, _, g, gain = min(options, key=lambda x: x[:3])
        if not gain:
            break
        selected_groups.add(g)
        chosen |= batches[g]
        remaining -= gain
    return chosen, remaining


def git(*args):
    return subprocess.check_output(['git', *args], cwd=ROOT, text=True).strip()


def fixes():
    out = {}
    for path in sorted(glob.glob(str(ROOT / 'design/concepts/*/version/in_game/visit_*/rows.jsonl'))):
        for line in open(path):
            row = json.loads(line)
            fs = row.get('mod_fix')
            for fix in fs if isinstance(fs, list) else [fs]:
                if not isinstance(fix, dict) or not fix.get('commit'):
                    continue
                sha = git('rev-parse', fix['commit'])
                key = (Path(path).relative_to(ROOT).parts[2], sha)
                out.setdefault(key, []).append(dict(row, _file=str(Path(path).relative_to(ROOT))))
    return sorted(out.items(), key=lambda x: (int(git('show', '-s', '--format=%ct', x[0][1])), x[0]), reverse=True)[:10]


def changed_units(rel, old):
    """Production C# members and Def/Patch XML files. Offline selftests and mixed-in harness repairs are listed apart."""
    units, excluded = {}, []
    for f in rel.change(old) or []:
        if f.endswith('.cs') and '/Source/' in f and '/SelfTest/' not in f:
            a, b = rel._cs(old, f), rel._cs(rel.new, f)
            units[f] = set(R.cs_changed(a, b)) if a is not None and b is not None else {'<file>'}
        elif f.endswith('.xml') and ('/Defs/' in f or '/Patches/' in f):
            units[f] = {'<file>'}
        else:
            excluded.append(f)
    return units, excluded


def measure(mod, sha, fix_rows):
    old = git('rev-parse', sha + '^')
    tt, err = M.read_json(str(ROOT), mod, 'version/test_table.json')
    if tt is None:
        raise ValueError(err)
    tests = dict(M.ingame_tests(tt))
    rel = R.Relation(str(ROOT), mod, tests, new=sha)
    got = {t: rel.touches(t, old) for t in tests}
    a = {t for t, reading in got.items() if reading[0] != 'untouched'}
    mandatory = {r['test'] for r in fix_rows if r.get('test') in tests}
    units, excluded = changed_units(rel, old)
    universe = {f + '::' + u for f, us in units.items() for u in us}
    cover = {}
    for t, spec in tests.items():
        state, why, files = got[t]
        reached = set()
        if state != 'untouched':
            paths, whole = rel._paths(t, spec)
            parts = rel._parts(t, spec)
            for f, us in units.items():
                if f not in files:
                    continue
                if f in parts and '<file>' not in us:
                    _, _, _, hit = rel.part_hits(t, f, old)
                    use = us & hit
                else:
                    use = us
                reached |= {f + '::' + u for u in use}
        cover[t] = reached
    b, b_missing = greedy_cover(cover, universe, mandatory)
    groups = command_groups(tests)
    c, c_missing = greedy_cover(cover, universe, mandatory, groups)
    # Preserve witnesses by member, since several retained checks may jointly cover one omitted check.
    witnesses = {t: {u: sorted(s for s in b if u in cover[s]) for u in sorted(cover[t])}
                 for t in sorted(a - b)}
    all_rows = [json.loads(line) for p in sorted(glob.glob(str(ROOT / f'design/concepts/{mod}/version/in_game/visit_*/rows.jsonl')))
                for line in open(p)]
    timed = {}
    for r in all_rows:
        if isinstance(r.get('wall_s'), (int, float)) and r.get('test') in tests:
            timed[r['test']] = r['wall_s']
    def timing(selected):
        known = selected & timed.keys()
        return dict(seconds=round(sum(timed[t] for t in known), 1), recorded=len(known), checks=len(selected))
    return dict(mod=mod, fix=sha, parent=old, commit_time=git('show', '-s', '--format=%ci', sha),
                checks=len(tests), mandatory=sorted(mandatory), mod_fix_record_checks=sorted({r.get('test') for r in fix_rows}),
                units=sorted(universe), excluded=excluded, a=sorted(a), b=sorted(b), c=sorted(c),
                c_commands=len({groups[t] for t in c}), b_uncovered=sorted(b_missing), c_uncovered=sorted(c_missing),
                witnesses=witnesses, coverage={t: sorted(v) for t, v in cover.items() if v},
                relation={t: dict(state=x[0], why=x[1], files=x[2]) for t, x in got.items()},
                groups=groups, wall_s={name: timing(s) for name, s in [('a', a), ('b', b), ('c', c)]},
                declarations={t: len(rel._paths(t, s)[0]) for t, s in tests.items()})


def main():
    result = []
    for (mod, sha), rows in fixes():
        print('Measuring ' + mod + ' ' + sha[:12], flush=True)
        item = measure(mod, sha, rows)
        result.append(item)
        print('  a=%d b=%d c=%d/%d batches; uncovered=%d/%d' %
              (len(item['a']), len(item['b']), len(item['c']), item['c_commands'],
               len(item['b_uncovered']), len(item['c_uncovered'])), flush=True)
        Path(__file__).with_name('study.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
