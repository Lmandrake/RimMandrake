"""Native look input identities; transport names and PNG metadata are not pixels."""
import hashlib
from PIL import Image


def pixel_identity(path):
    with Image.open(path) as image:
        rgba=image.convert('RGBA')
        return {'size':[rgba.width,rgba.height],'rgba_sha256':hashlib.sha256(rgba.tobytes()).hexdigest()}


def identity(scene,contract,native,*,criteria):
    """Only the caller's committed contract/words and program-read native context."""
    import json
    if not isinstance(contract,dict) or not contract or not isinstance(criteria,dict) or not criteria:
        raise ValueError('the committed live scene contract/criteria are unreadable')
    if not isinstance(native,dict) or not native:
        raise ValueError('the program native look input context is absent')
    # The scene's label remains provenance in the sealed record. A label alone
    # is not a different original input regime.
    encoded=json.dumps({'contract':contract,'criteria':criteria,'native':native},
                       sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
    return 'sha256:'+hashlib.sha256(encoded).hexdigest()


def evidence_context(evidence):
    """The evidence's semantic pixels/reads, excluding transport paths and envelope stamps."""
    return {'scene_fingerprint':evidence['scene_fp_start'],
            'captures':[{'name':c['name'],'state':c.get('state'),'pixels':pixel_identity(c['path'])} for c in evidence['captures']],
            'state_reads':[{'name':r['name'],'state':r.get('state'),'data':r['data']} for r in evidence['state_reads']]}


def settled_context(native):
    """`native` with each capture's pixel hash dropped (its size kept). The in-run recheck between scope and judge compares this,
    not the pixels: animated water shimmers between two captures of one paused rect (measured 2026-12-12 on ArchBig: 247,322 of
    5,017,600 pixels differed, by at most 25 of 255), and an exact pixel match stopped every look with a water rect as 'the native
    scene inputs changed after scope was computed'. A change of tick, state read, fingerprint or capture size still differs."""
    if not isinstance(native, dict) or 'captures' not in native:
        return native
    out = dict(native)
    if isinstance(native['captures'], (list, tuple)):
        out['captures'] = [dict(c, pixels={'size': c['pixels'].get('size')})
                           if isinstance(c, dict) and isinstance(c.get('pixels'), dict) else c
                           for c in native['captures']]
    return out
