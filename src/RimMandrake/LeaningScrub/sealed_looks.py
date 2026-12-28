"""Reads the sealed look records that judges wrote for this mod (design/concepts/<Mod>/version/judge_looks/verdicts.jsonl).

A passed look stands until evidence says that it does not apply; the build and mod list named beside it are provenance only.
"""
import hashlib
import json
from pathlib import Path


def read_sealed_verdicts(root, mod):
    path = Path(root) / 'design/concepts' / mod / 'version/judge_looks/verdicts.jsonl'
    if not path.is_file():
        return []
    out = []
    for line in path.read_text(encoding='utf-8', errors='replace').splitlines():
        try:
            record = json.loads(line)
        except ValueError:
            continue
        if isinstance(record, dict) and record.get('sealed'):
            out.append(record)
    return out


def seal_digest(record):
    body = {key: value for key, value in record.items() if key != 'seal_sha256'}
    return hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False).encode('utf-8')).hexdigest()


def valid_seal(record):
    try:
        return record.get('sealed') is True and record.get('seal_sha256') == seal_digest(record)
    except UnicodeError:
        return False


def picture_look_valid(record, build, mod_list_hash):
    """build, mod_list_hash: provenance; a changed stamp alone never removes a pass."""
    return record.get('verdict') == 'PASS' and not record.get('void') and record.get('kind') != 'phase_observation'
