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


def producers(doc):
    for scene, frame in doc['scenes'].items():
        for group, row in frame.get('saved_family', {}).get('phase_groups', {}).items():
            yield scene, group, row.get('producer')


def stale(doc, root):
    """Report incomplete phase producer bindings and missing or changed source files."""
    bad = set()
    for scene, group, producer in producers(doc):
        if not isinstance(producer, dict) or not all(
            isinstance(producer.get(key), str) and producer[key] for key in ('file', 'sha256')
        ):
            bad.add(f'phase group {scene}/{group}: producer requires file and sha256')
            continue
        file = producer['file']
        path = root / file
        if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != producer['sha256']:
            bad.add(file)
    return sorted(bad)


def missing_hash_probe(root):
    # Keep a valid group so the empty-document check cannot catch the omission.
    source = Path(__file__).resolve()
    file = str(source.relative_to(root))
    groups = {
        'valid': {'producer': {'file': file, 'sha256': hashlib.sha256(source.read_bytes()).hexdigest()}},
        'missing_hash': {'producer': {'file': file}},
    }
    doc = {'scenes': {'fixture': {'saved_family': {'phase_groups': groups}}}}
    return stale(doc, root) == ['phase group fixture/missing_hash: producer requires file and sha256']


def main():
    fails = []
    if not missing_hash_probe(ROOT):
        fails.append('instrument: a phase producer without sha256 was skipped')
    doc = json.loads(DOC.read_text())
    rows = list(producers(doc))
    if not rows:
        fails.append('could not look: the document names no phase producer')
    # can-fail: a hash that differs from the source must read stale
    source = str(Path(__file__).resolve().relative_to(ROOT))
    probe = {'scenes': {'fixture': {'saved_family': {'phase_groups': {
        'wrong_hash': {'producer': {'file': source, 'sha256': '0' * 64}},
    }}}}}
    if stale(probe, ROOT) != [source]:
        fails.append('instrument: a wrong hash did not read stale')
    bad = stale(doc, ROOT)
    if bad:
        fails.append('stale or incomplete phase producers: ' + ', '.join(bad))
    for f in fails:
        print('FAIL', f)
    print('phase producers current worst=%d; limit=0; cases=%d' % (len(fails), len(rows)))
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
