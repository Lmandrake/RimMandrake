"""What a sealed live look was OF: the scene's committed contract, the bars' words, and the producer's staging.

The one harm this identity guards: a pass carried onto a scene or a bar it never looked at. A sealed look of a scene for
a bar stands until concrete evidence says it does not apply (standing_rulings.md §A valid measurement stands until
evidence says it does not apply): the bar's words changed, the scene now stages another subject or reads another thing,
or a later look refused it. Readings of the game (capture pixels, ticks, state-read values, census bytes, settings
values, scene fingerprints, thing ids, process ids, worker and session names) are provenance in the sealed record and
decide nothing here: the game moves between two looks of one unchanged scene (the owner's ruling of 2026-12-15).
"""
import hashlib
import json

PREFIX = 'scene:sha256:'
# The producer's staging: which test checks and range scene, which stations with which subject roles, which states.
# Any other key a producer returns (a reading) never enters the identity.
STAGING_KEYS = ('schema', 'source', 'checks', 'range_scene', 'stations', 'states')
# The ordinary live evidence producer stages nothing beyond its committed contract.
LIVE_EVIDENCE = {'source': 'live_evidence'}


def staging(native):
    """-> the part of a producer's context that says what was staged; readings dropped."""
    if not isinstance(native, dict):
        raise ValueError('the program native look input context is absent')
    return {k: native[k] for k in STAGING_KEYS if k in native}


def identity(scene, contract, native, *, criteria):
    """-> the identity of the scene's committed contract, the bars' words and the producer's staging."""
    if not isinstance(contract, dict) or not contract or not isinstance(criteria, dict) or not criteria:
        raise ValueError('the committed live scene contract/criteria are unreadable')
    staged = staging(native)
    if not staged:
        raise ValueError('the program native look input context names no staging')
    # The scene's label remains provenance in the sealed record. A label alone is not a different scene.
    encoded = json.dumps({'contract': contract, 'criteria': criteria, 'staged': staged},
                         sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')
    return PREFIX + hashlib.sha256(encoded).hexdigest()


def is_current(stamp):
    """True when `stamp` was made by this identity (a seal before 2026-12-15 holds readings in its stamp)."""
    return isinstance(stamp, str) and stamp.startswith(PREFIX)
