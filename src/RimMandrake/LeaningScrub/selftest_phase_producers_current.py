#!/usr/bin/env python3
"""selftest_phase_producers_current - every phase producer hash in the committed judge_look_scenes.json matches the
producer source beside it.

Danger: phase_observation refuses a live read whose producer source differs from the hash the document holds
("committed phase producer source changed"). Rehearsal 52 (Steve1, 2026-12-14) spent 75 minutes of staging and then
stopped at home_routes_expedition, because 16 of 17 producer hashes had gone stale since 2026-12-12 and nothing offline
read them. Fix when red: regenerate the document with saved_family_frames.py --merge-existing --phase-matrix and the
inputs that its saved_family_generation block records."""
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DOC = ROOT / 'design/concepts/LeaningScrub/version/judge_look_scenes.json'


def producers(node, out):
    if isinstance(node, dict):
        p = node.get('producer')
        if isinstance(p, dict) and 'sha256' in p and 'file' in p:
            out.append(p)
        for v in node.values():
            producers(v, out)
    elif isinstance(node, list):
        for v in node:
            producers(v, out)
    return out


def stale(doc, root):
    """-> sorted [file] whose source hash differs from the document's hash (a missing file counts as stale)."""
    bad = set()
    for p in producers(doc, []):
        path = root / p['file']
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != p['sha256']:
            bad.add(p['file'])
    return sorted(bad)


def main():
    fails = []
    rows = producers(json.loads(DOC.read_text()), [])
    if not rows:
        fails.append('could not look: the document names no phase producer')
    # can-fail: a hash that differs from the source must read stale
    probe = dict(producer=dict(file=rows[0]['file'], sha256='0' * 64)) if rows else {}
    if rows and stale(probe, ROOT) != [rows[0]['file']]:
        fails.append('instrument: a wrong hash did not read stale')
    bad = stale(json.loads(DOC.read_text()), ROOT)
    if bad:
        fails.append('stale producer hashes for: ' + ', '.join(bad))
    for f in fails:
        print('FAIL', f)
    print('phase producers current worst=%d; limit=0; cases=%d' % (len(fails), len(rows)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
