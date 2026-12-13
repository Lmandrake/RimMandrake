"""Pure native-plus-phase join for saved_range.read.

Native FAIL and relevant official sealed refusals dominate. Missing, stale,
wrong-map, unsealed, void, stopped, incomplete or support-only evidence cannot
accept a locked bar.
"""
import copy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
for folder in (HERE, HERE.parent / 'Utils', HERE.parent / 'rimflow'):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import judge_beside as J
import phase_observation as PO


def _passed_clauses(record):
    rows = record.get('passed')
    if rows is None:
        rows = record.get('scope', ())
    return {r.get('clause') if isinstance(r, dict) else r for r in rows}


def _refusal_clauses(record):
    return {r.get('clause') if isinstance(r, dict) else r for r in (record.get('refusals') or ())}


def _record_covers_bar(rec, obs, bar, phase_groups):
    group_key = rec.get('group')
    if group_key and group_key in phase_groups and bar in phase_groups[group_key].get('bars', ()):
        return True
    if bar in (obs.get('scope') or ()):
        return True
    if bar in _refusal_clauses(obs):
        return True
    po = obs.get('phase_observation')
    if isinstance(po, dict) and bar in (po.get('bars') or ()):
        return True
    return False


def _is_refusal_for_bar(rec, obs, bar, phase_groups):
    if not _record_covers_bar(rec, obs, bar, phase_groups):
        return False
    ref_clauses = _refusal_clauses(obs)
    if ref_clauses:
        return bar in ref_clauses or bar not in _passed_clauses(obs)
    return obs.get('verdict') == 'REFUSE'


def _is_official_seal(obs, official, hooks):
    if not isinstance(obs, dict) or obs.get('void') or not J.valid_seal(obs):
        return False
    if not any(J.valid_seal(r) and r == obs for r in official):
        return False
    if obs.get('commit') != hooks.commit or obs.get('scene') != hooks.scene:
        return False
    return True


def _identity_matches(obs, hooks):
    build = obs.get('loaded_build')
    mod_list = obs.get('mod_list_hash')
    if not build or not mod_list:
        return False
    expected = getattr(hooks, 'expected_identity', None)
    if expected is not None:
        return (build, mod_list) == tuple(expected)
    return True


def _map_matches(po_map, rec_map, owned):
    if not isinstance(po_map, dict):
        return False
    mid = po_map.get('mapId')
    if mid not in owned or owned[mid] != po_map:
        return False
    if rec_map is not None and rec_map != po_map:
        return False
    return True


def _later_matching_refusal(obs, official):
    """Return True if a later official non-void refusal matches the same phase/scene_input/build/list."""
    seen = False
    for row in official:
        if row == obs:
            seen = True
            continue
        if not seen or not isinstance(row, dict) or row.get('void') or not J.valid_seal(row):
            continue
        if (
            row.get('kind') == obs.get('kind')
            and row.get('scene') == obs.get('scene')
            and row.get('scene_input') == obs.get('scene_input')
            and row.get('loaded_build') == obs.get('loaded_build')
            and row.get('mod_list_hash') == obs.get('mod_list_hash')
            and row.get('phase_observation') == obs.get('phase_observation')
            and (row.get('verdict') == 'REFUSE' or bool(row.get('refusals')))
        ):
            return True
    return False


def _seal_summary(rec, receipt, obs):
    po = obs.get('phase_observation') if isinstance(obs.get('phase_observation'), dict) else {}
    return dict(
        group=rec.get('group') or po.get('group'),
        look_id=obs.get('look_id'),
        seal_sha256=obs.get('seal_sha256'),
        verdict=obs.get('verdict'),
        verdict_path=receipt.get('verdict_path'),
        evidence_dir=receipt.get('evidence_dir'),
        reused=bool(receipt.get('reused', False)),
        original_map=copy.deepcopy(po.get('original_map') or rec.get('original_map')),
    )


def _is_owner_flight_row(row):
    ev = row.get('evidence')
    return (
        row.get('value') == 'UNMEASURED'
        and isinstance(ev, dict)
        and ev.get('acceptance') is False
        and 'owner flight' in str(ev.get('required_act', '')).lower()
    )


def join(hooks, rows):
    """Join native saved_range rows with hooks.records and completed phase groups after hook exit."""
    phase_groups = getattr(hooks, 'phase_groups', None) or {}
    matrix_sha = PO.digest(phase_groups) if phase_groups else None
    records = list(getattr(hooks, 'records', ()))
    group_runs = list(getattr(hooks, 'group_runs', ()))
    owned = getattr(hooks, 'owned', {}) or {}
    official = J.read_sealed_verdicts(hooks.root, hooks.mod)
    frame_bars = set((getattr(hooks, 'frame', None) or {}).get('bars', ()))
    out = {}

    for bar, row in rows.items():
        native_value = row['value']
        native_evidence = row['evidence']

        if native_value == 'LATER' or _is_owner_flight_row(row):
            out[bar] = copy.deepcopy(row)
            continue

        required_groups = sorted(
            k for k, g in phase_groups.items()
            if not g.get('support_only') and bar in g.get('bars', ())
        )
        support_groups = sorted(
            k for k, g in phase_groups.items()
            if g.get('support_only') and bar in g.get('bars', ())
        )
        completed_groups = sorted({
            r['key'] for r in group_runs
            if r.get('completed') and r.get('key') in set(required_groups) | set(support_groups)
        })

        # 1) Gather all relevant official refusals across hooks.records
        refusals = []
        for rec in records:
            if rec.get('kind') != 'sealed_original':
                continue
            receipt = rec.get('receipt') or {}
            obs = receipt.get('observed')
            if not _is_official_seal(obs, official, hooks):
                continue
            if _is_refusal_for_bar(rec, obs, bar, phase_groups):
                item = _seal_summary(rec, receipt, obs)
                item['refusals'] = copy.deepcopy(obs.get('refusals') or [])
                refusals.append(item)

        # 2) Validate required groups and seals when phase_groups are declared
        missing_groups = []
        missing_seals = []
        invalid_seals = []
        valid_seals = []

        if phase_groups and required_groups:
            for gkey in required_groups:
                spec = phase_groups[gkey]
                if not any(r.get('key') == gkey and r.get('completed') for r in group_runs):
                    missing_groups.append(gkey)
                g_records = [r for r in records if r.get('group') == gkey]
                for rec in g_records:
                    if rec.get('kind') == 'stopped_original':
                        invalid_seals.append(dict(group=gkey, why='stopped before original seal'))
                if spec.get('look', True):
                    sealed_recs = [r for r in g_records if r.get('kind') == 'sealed_original']
                    group_valid = []
                    for rec in sealed_recs:
                        receipt = rec.get('receipt') or {}
                        obs = receipt.get('observed')
                        if not _is_official_seal(obs, official, hooks):
                            invalid_seals.append(dict(group=gkey, why='unsealed, void, wrong commit/scene or absent from official ledger'))
                            continue
                        if not _identity_matches(obs, hooks):
                            invalid_seals.append(dict(group=gkey, why='loaded build or mod list hash differs'))
                            continue
                        po = obs.get('phase_observation')
                        if not (
                            obs.get('kind') == 'phase_observation'
                            and obs.get('phase_only') is True
                            and obs.get('bar_acceptance') is False
                            and isinstance(po, dict)
                            and po.get('group') == gkey
                            and po.get('matrix_sha256') == matrix_sha
                            and _map_matches(po.get('original_map'), rec.get('original_map'), owned)
                            and set(po.get('bars', ())) == set(spec.get('bars', ()))
                            and set(obs.get('scope', ())) == set(spec.get('bars', ()))
                        ):
                            invalid_seals.append(dict(group=gkey, why='phase observation descriptor, matrix, map or scope differs'))
                            continue
                        if obs.get('verdict') != 'PASS' or obs.get('refusals') or bar not in _passed_clauses(obs):
                            invalid_seals.append(dict(group=gkey, why='phase seal did not PASS this bar'))
                            continue
                        if _later_matching_refusal(obs, official):
                            invalid_seals.append(dict(group=gkey, why='later matching refusal invalidated phase seal'))
                            continue
                        group_valid.append(_seal_summary(rec, receipt, obs))
                    if group_valid:
                        valid_seals.extend(group_valid)
                    else:
                        missing_seals.append(gkey)

        join_meta = dict(
            required_groups=required_groups,
            completed_groups=completed_groups,
            missing_groups=missing_groups,
            missing_seals=missing_seals,
            invalid_seals=invalid_seals,
            seals=valid_seals,
            refusals=refusals,
            support_only=bool(support_groups and not required_groups),
        )

        # 3) Apply dominance rules
        if native_value == 'FAIL':
            value = 'FAIL'
        elif refusals:
            value = 'FAIL'
        elif native_value == 'UNMEASURED':
            value = 'UNMEASURED'
        elif phase_groups:
            if not required_groups and support_groups:
                value = 'UNMEASURED'
            elif not required_groups:
                value = 'UNMEASURED' if bar in frame_bars else native_value
            elif (
                not missing_groups
                and not missing_seals
                and not invalid_seals
                and not getattr(hooks, 'stopping', False)
                and getattr(hooks, 'blocked', None) is None
            ):
                value = 'PASS'
            else:
                value = 'UNMEASURED'
        else:
            # Legacy frame without phase_groups: refusals already blocked above; stop/block prevents PASS
            if native_value == 'PASS' and bar in frame_bars and (
                getattr(hooks, 'stopping', False)
                or getattr(hooks, 'blocked', None) is not None
                or any(r.get('kind') == 'stopped_original' for r in records)
            ):
                value = 'UNMEASURED'
            else:
                value = native_value

        out[bar] = dict(value=value, evidence=dict(native=native_evidence, phase_join=join_meta))

    return out
