#!/usr/bin/env python3
"""Explicit repair of one recorded automatic ejection; candidate plumbing, never a working-tree revert."""
import os
import re
import subprocess
import sys
import tempfile

MARKER = 'Publish-restores-ejection'


def _record_and_paths(P, top, revert, up):
    import tip_eject as E
    if not re.fullmatch(r'[0-9a-f]{40}', revert or ''):
        raise P.Refuse('--restore-ejected needs the full official revert SHA')
    rows = [r for r in E.ejections(P.RM_ROOT) if r.get('revert') == revert]
    if len(rows) != 1:
        raise P.Refuse('restoration needs one canonical automatic ejection record')
    row = rows[0]
    original = row.get('commit')
    if not re.fullmatch(r'[0-9a-f]{40}', original or '') or not P.is_ancestor(top, revert, up):
        raise P.Refuse('the recorded ejection is not on origin')
    if not P.is_ancestor(top, original, revert + '^'):
        raise P.Refuse('the recorded original is not before its ejection')
    if not re.fullmatch(r'[0-9a-f]{40}', row.get('tip') or '') or not P.is_ancestor(top, row['tip'], revert + '^'):
        raise P.Refuse('the recorded red tip is not before its automatic ejection')
    if not P.is_ancestor(top, original, row['tip']):
        raise P.Refuse('the recorded original is not before its red tip')
    trailer = E.TRAILER + ': ' + original
    if P.out(top, 'show', '-s', '--format=%B', revert).splitlines().count(trailer) != 1:
        raise P.Refuse('the ejection trailer does not match its canonical record')
    expected, paths, why = E.verify_ejection(top, original, row['tip'], revert + '^')
    if why or P.out(top, 'rev-parse', expected + '^{tree}') != P.out(top, 'rev-parse', revert + '^{tree}'):
        raise P.Refuse('the recorded revert is not the exact automatic ejection')
    if P.out(top, 'log', '--format=%H', revert + '..' + up, '--', *(paths or [])):
        raise P.Refuse('origin changed the ejected unit after its automatic ejection; refusing a later human decision')
    checks = row.get('checks') or [row.get('check')]
    if not checks or any(not isinstance(c, str) or not c for c in checks) or row.get('check') not in checks:
        raise P.Refuse('the ejection record has no deciding checks')
    if E.patch_id(top, original) != row.get('patch_id'):
        raise P.Refuse('the ejection patch identity does not match its record')
    return row, paths


def record(P, top, revert, up):
    return _record_and_paths(P, top, revert, up)[0]


def markers(P, top, up, head):
    found = []
    for c in P.out(top, 'rev-list', up + '..' + head).split():
        for line in P.out(top, 'show', '-s', '--format=%B', c).splitlines():
            if line.startswith(MARKER + ': '):
                found.append(line.split(': ', 1)[1])
    return found


def restore(P, top, up, head, requested, say=print):
    import seat_sync
    import tip_eject as E
    if not requested or requested in markers(P, top, up, head):
        return up
    row, paths = _record_and_paths(P, top, requested, up)
    original = row['commit']
    authored = []
    for line in P.out(top, 'reflog', '--all', '--format=%H%x00%gs').splitlines():
        sha, separator, event = line.partition('\0')
        if separator and event.startswith(('commit:', 'commit (')):
            authored.append(sha)
    # A fresh clone may retain any upstream ancestor. Only local creation of this patch proves ownership.
    if original not in authored and not any(E.patch_id(top, sha) == row['patch_id'] for sha in dict.fromkeys(authored)):
        raise P.Refuse('the ejected patch has no local creation provenance: refusing foreign restoration')
    owned = P.is_ancestor(top, original, head)
    if not owned:
        base = P.out(top, 'merge-base', up, head)
        for c in P.out(top, 'rev-list', base + '..' + head).split():
            try:
                twin = seat_sync.landed_twin(seat_sync.Git(top), requested + '^', c, base)
            except seat_sync.Refused:
                twin = None
            if twin == original:
                owned = True
                break
    if not owned:
        raise P.Refuse('the ejected unit is not retained on this clone: refusing foreign restoration')
    tip, why = E._apply_onto(top, up, requested, requested + '^', paths,
                            'Restore owned automatic ejection for repair\n\n%s: %s\n' % (MARKER, requested))
    if why:
        raise P.Refuse('the automatic ejection cannot be restored cleanly: ' + why)
    say('restored automatic ejection %s into the repair candidate' % requested[:12])
    return tip


def door_list(P, tree):
    """-> every check of the publish door in `tree`, keyed by (test, args): the pipeline tests and the tree checks."""
    rows = list((P.pipeline_cfg(tree) or {}).get("tests", ())) + list((P._committed(tree, P.TREE_CHECKS) or {}).get("checks", ()))
    return {(c["test"], tuple(c.get("args") or ())): c for c in rows}


def validate(P, top, head, up, requested=None):
    import tip_eject as E
    restores = markers(P, top, up, head)
    if requested and requested not in restores:
        raise P.Refuse('the requested ejection was not restored into this candidate')
    if not restores:
        return
    if len(restores) != len(set(restores)):
        raise P.Refuse('the candidate repeats an automatic ejection restoration')
    with P.full_head_tree(top, head, what='automatic-ejection repair') as tree:
        final_checks = door_list(P, tree)
        for revert in restores:
            row, paths = _record_and_paths(P, top, revert, up)
            diff = P.run(top, 'diff', '--quiet', revert + '^', head, '--', *paths, check=False)
            if diff.returncode == 0:
                raise P.Refuse('restoring the ejected unit requires a real repair to that unit')
            if diff.returncode != 1:
                raise P.Refuse('could not compare the restored unit with its repair: ' +
                               ((diff.stderr or '').strip() or 'git diff exit %s' % diff.returncode))
            with P.selection_tree(top, row.get('tip') or row['commit']) as old:
                old_checks = door_list(P, old)
            for check in dict.fromkeys(row.get('checks') or [row['check']]):
                previous = [(key, c) for key, c in old_checks.items() if key[0] == check]
                if not previous or any(key not in final_checks for key, _ in previous):
                    raise P.Refuse('the ejecting check must retain its original registration: ' + check)
                old_source = P._blob(top, row['tip'], check)
                if old_source is None or old_source != P._blob(top, head, check):
                    raise P.Refuse('the ejecting check executable changed: ' + check)
                for key, _ in previous:
                    command = [sys.executable, os.path.join(tree, check), *[str(arg) for arg in key[1]]]
                    try:
                        with tempfile.TemporaryDirectory(prefix="publish_eject_check_") as tdir:
                            env = P.door_env(scratch_dir=tdir)
                            if os.path.basename(check).startswith("selftest"):
                                env["RM_UNDER_SELFTEST"] = "1"
                            result = subprocess.run(command, cwd=tree, text=True, capture_output=True, env=env,
                                                    timeout=P.CHECK_CAP_S)
                    except (OSError, subprocess.SubprocessError) as exc:
                        raise P.Refuse('the ejecting check could not run: %s: %s' % (check, exc)) from exc
                    if result.returncode:
                        raise P.Refuse('the ejecting check is still red on the repaired candidate: %s\n%s' %
                                       (check, (result.stdout + result.stderr).strip()))
                    print('automatic-ejection repair: PASS ' + check, flush=True)
