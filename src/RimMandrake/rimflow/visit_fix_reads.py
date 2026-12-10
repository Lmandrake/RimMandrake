#!/usr/bin/env python3
"""Independent visit-fix jobs on the normal work router; no provider reservation.

Boundary: design/specs/2026-12-10-visit-fix-reads/boundary.md.
"""
import argparse
import contextlib
import fcntl
import io
import json
import os
from pathlib import Path
import shlex
import subprocess
import sys

TOOL = 'src/RimMandrake/rimflow/visit_fix_reads.py'
ROOT = Path(__file__).resolve().parents[3]
EFFECT = 'cmd:python3 ' + TOOL + ' holds '


def row_fixes(row):
    """Read both the deciding fix and earlier fixes retained on a visit row."""
    seen = set()
    for fix in [row.get('mod_fix')] + list(row.get('mod_fixes') or []):
        if not isinstance(fix, dict) or not fix.get('commit') or fix['commit'] in seen:
            continue
        seen.add(fix['commit'])
        yield fix, fix.get('unit') or row.get('unit')


def changed_paths(root, sha):
    import work_bundle
    r = subprocess.run(['git', '-C', str(root), 'diff-tree', '--no-commit-id', '--name-only', '-r', sha],
                       text=True, capture_output=True, check=True, timeout=120)  # budget: class=call
    return [p for p in r.stdout.splitlines() if work_bundle.is_code(p)]


def offers(root, mod, visit):
    import maturation as M
    import fresh_reader as FR
    base = Path(M.mod_dir(root, mod)) / M.INGAME_DIR / ('visit_%d' % visit)
    rows = M._jsonl(str(base / 'rows.jsonl'))
    if rows is None and (base / 'rows.jsonl').exists():
        raise OSError(str(base / 'rows.jsonl') + ' is unreadable')
    reviews = M.fix_reviews(str(base / M.FIX_REVIEWS))
    out, seen = [], set()
    for fix, maker in (pair for row in rows or [] for pair in row_fixes(row)):
        sha = fix['commit']
        if sha in seen or M.mod_fix_shown({'mod_fix': fix}) is not None:
            continue
        seen.add(sha)
        if M.review_state(reviews, sha, maker)['state'] == 'sound':
            continue
        paths = changed_paths(root, sha)
        if not paths:
            continue  # text, data and art changes owe no source read
        ident = 'RIMMANDRAKE_READ_VISIT_FIX_' + sha[:12].upper() + '_BESIDE_VISIT'
        args = shlex.join([mod, str(visit), sha])
        out.append(dict(item=ident, mod=mod, kind='fresh_reader', read_only=True, paperwork=True,
                        needs='offline', fix=sha, paths=paths, maker=maker,
                        title=FR.title(sha, paths, maker), effect=EFFECT + args,
                        impact={'mod_stage': mod}))
    return out


def enqueue(root, mod, visit, run=subprocess.run):
    """File only absent jobs; a filing failure stays visible and sync retries it."""
    import maturation as M
    if M._not_own_repo(root):
        return []  # temporary/offline records never write the live ledger
    import model
    known = model.replay(model.read()).items
    queued = []
    for job in offers(root, mod, visit):
        if job['item'] in known:
            continue
        cmd = [sys.executable, str(ROOT / 'src/RimMandrake/rimflow/cli.py'), 'file', job['item'],
               '--for', 'BENCH', '--kind', 'fix', '--needs', 'offline', '--title', job['title'],
               '--effect', job['effect'], '--spec', 'design/specs/2026-12-10-visit-fix-reads/boundary.md',
               '--independent', 'The read holds the pass tag and runs beside the visit; no preceding job must end.',
               '--why', 'The recorded visit fix owes one independent read beside the visit.', '--publish']
        stop = run([sys.executable, str(ROOT / 'src/RimMandrake/rimflow/control.py'), 'hook'],
                   cwd=root, text=True, capture_output=True, timeout=120)  # budget: class=call
        if stop.returncode:
            raise OSError('visit read not queued; control hook: ' + (stop.stdout + stop.stderr).strip())
        result = run(cmd, cwd=root, env=dict(os.environ, RM_FILING_PROGRAM='visit_fix_reads'),
                     text=True, capture_output=True, timeout=21600)  # budget: class=publish
        if result.returncode:
            raise OSError('visit fix read filing: ' + (result.stdout + result.stderr).strip())
        queued.append(job['item'])
    return queued


def read_holds(root, sha, paths):
    import fresh_reader as FR
    with contextlib.redirect_stdout(io.StringIO()):
        return FR.holds_current(root, paths, legacy_sha=sha) == 0


def census_holds(root, mod):
    import mod_built as MB
    return MB.read(root, mod).get('state') == MB.BUILT


def complete(root, mod, visit, sha, reader):
    import maturation as M
    base = Path(M.mod_dir(root, mod)) / M.INGAME_DIR / ('visit_%d' % visit)
    rows = M._jsonl(str(base / 'rows.jsonl'))
    makers = [maker for row in rows or [] for fix, maker in row_fixes(row)
              if M._names({'fix': fix['commit']}, sha)]
    if not makers or not reader or any(set(M.run_lineage(reader)) & set(M.run_lineage(m)) for m in makers):
        return dict(ok=False, why='the read names no independent reader of this visit fix')
    paths = changed_paths(root, sha)
    if not paths or not read_holds(root, sha, paths):
        return dict(ok=False, why='the fixed source has no completed independent read')
    if not census_holds(root, mod):
        return dict(ok=False, why='The current build census still needs its independent reread.')
    path = base / M.FIX_REVIEWS
    with path.open('a+', encoding='utf-8') as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        f.seek(0)
        prior = f.read()
        review = dict(fix=sha, reader=reader, verdict='sound', at=M.iso(M.now_ts()),
                      why='The source fresh-read evidence holds for every changed code path.')
        f.write(('\n' if prior and not prior.endswith('\n') else '') + json.dumps(review, sort_keys=True) + '\n')
    return dict(ok=True, path=str(path))


def paperwork(root, mod):
    """All missing visit reads and the current build census, for the pass tag only."""
    import maturation as M
    import mod_built as MB
    why, fixes, reviews = [], {}, []
    for visit in M.visit_numbers(root, mod):
        base = Path(M.mod_dir(root, mod)) / M.INGAME_DIR / ('visit_%d' % visit)
        rows = M._jsonl(str(base / 'rows.jsonl'))
        if rows is None and (base / 'rows.jsonl').exists():
            why.append('visit %d rows.jsonl is unreadable' % visit)
        reviews.extend(M.fix_reviews(str(base / M.FIX_REVIEWS)))
        for row in rows or []:
            for fix, maker in row_fixes(row):
                fixes[fix['commit']] = maker
    visits = M.visit_numbers(root, mod)
    walk_fixes = M.landed_at_walk(root, mod, M.load(root, mod) or {}, max(visits)) if visits else []
    for sha in walk_fixes:
        fixes.setdefault(sha, 'the run that landed %s' % sha)
    for sha, maker in fixes.items():
        state = M.review_state(reviews, sha, maker)
        if state['state'] == 'sound':
            continue
        if sha not in walk_fixes and not changed_paths(root, sha):
            continue
        why.append('visit fix %s: %s' % (sha, state['why']))
    # Fixture mods with no visit have no deferred visit paperwork. The initial build gate remains unchanged.
    if M.visit_numbers(root, mod):
        built = MB.read(root, mod)
        if built.get('state') != MB.BUILT:
            why.append(MB.summary(built, mod))
    return why


def defer_census(root, mod, built, rec):
    """Defer only an outdated census after a recorded visit fix; real build faults still bind."""
    import maturation as M
    import mod_built as MB
    faults = built.get('faults') or []
    if rec.get('stage') not in ('in_game', 'pre_human', 'his_walk', 'passed') or not faults:
        return built
    if not all(str(w).startswith(MB.PAGE + ' (last changed in ') and ' is older than the change ' in str(w)
               for w, _ in faults):
        return built
    fixes = any(any(row_fixes(r)) for n in M.visit_numbers(root, mod)
                for r in M._jsonl(os.path.join(M.mod_dir(root, mod), M.INGAME_DIR, 'visit_%d' % n, 'rows.jsonl')) or [])
    if not fixes:
        return built
    return dict(built, state=MB.BUILT, faults=[], notes=list(built.get('notes') or []) +
                ['The visit census reread holds the pass tag; walk preparation continues.'])


def brief(effect):
    if not str(effect or '').startswith(EFFECT):
        return ''
    mod, visit, sha = shlex.split(effect[len(EFFECT):])
    return ('\nThis is a visit fix read beside the visit. Read and update design/concepts/%s/version/build_state.md '
            'against the fixed source, then publish that census. After the source read holds, run '
            '`python3 %s complete %s %s %s --reader <your-run-unit-or-session>` and publish the written '
            'fix_reviews.jsonl. The pass tag waits for these records; the visit and walk preparation continue.\n' %
            (mod, TOOL, shlex.quote(mod), visit, sha))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('command', choices=['sync', 'holds', 'complete'])
    p.add_argument('mod')
    p.add_argument('visit', type=int, nargs='?')
    p.add_argument('sha', nargs='?')
    p.add_argument('--reader')
    a = p.parse_args(argv)
    import maturation as M
    if a.command == 'sync':
        for n in ([a.visit] if a.visit else M.visit_numbers(str(ROOT), a.mod)):
            for item in enqueue(str(ROOT), a.mod, n): print('QUEUED ' + item)
        return 0
    if not a.visit or not a.sha:
        p.error('holds and complete need visit and sha')
    if a.command == 'complete':
        result = complete(str(ROOT), a.mod, a.visit, a.sha, a.reader)
        print(json.dumps(result)); return 0 if result['ok'] else 1
    reviews = M.fix_reviews(os.path.join(M.mod_dir(str(ROOT), a.mod), M.INGAME_DIR,
                                        'visit_%d' % a.visit, M.FIX_REVIEWS))
    rows = M._jsonl(os.path.join(M.mod_dir(str(ROOT), a.mod), M.INGAME_DIR,
                               'visit_%d' % a.visit, 'rows.jsonl')) or []
    makers = [maker for row in rows for fix, maker in row_fixes(row)
              if M._names({'fix': fix['commit']}, a.sha)]
    ok = bool(makers) and all(M.review_state(reviews, a.sha, maker)['state'] == 'sound' for maker in makers)
    print('SOUND' if ok else 'OWED'); return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
