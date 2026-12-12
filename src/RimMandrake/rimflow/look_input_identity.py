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
