#!/usr/bin/env python3
"""scene_sitting_recapture.py: take a second capture of a keeper save with the camera on the scene's own pad.

    python.exe src/RimMandrake/Utils/scene_sitting_recapture.py Pyrelands [--only id,id]

Danger it guards: scene_sitting.py's first capture is taken wherever the camera happened to stand (the colonists' camp, for
the Pyrelands chains that framed the camera before they staged), so a keeper save can hold a scene its capture does not show.
This loads each keeper save and jumps the camera to the pad the chain stages on (`PAD_*` in Pyrelands/validation.py), pauses,
clears the UI, and shoots. It changes nothing in the save and writes `<save>_aimed.png` beside the first capture.
Pyrelands only: FlowWorks scenes do not keep their staging place in one table. A scene whose chains stage on no pad is skipped.
"""
import json
import os
import ntpath
import re
import shutil
import sys

U = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [U, os.path.join(U, 'modcheck')]
import rimbridge_client as rb  # noqa: E402
import validation_core as V  # noqa: E402
import test_site_saves as T  # noqa: E402


def pads(root):
    src = open(os.path.join(root, 'src/RimMandrake/Pyrelands/validation.py'), encoding='utf-8').read()
    const = {m.group(1): (int(m.group(2)), int(m.group(3))) for m in re.finditer(r'^(PAD_\w+)\s*=\s*\((\d+),\s*(\d+)\)', src, re.M)}
    out, cur = {}, None
    for line in src.splitlines():
        a = re.match(r'@suite\.chain\("([^"]+)"', line)
        if a:
            cur = a.group(1)
            continue
        b = re.search(r'_pad\(t, (PAD_\w+)\)', line)
        if cur and b and cur not in out and b.group(1) in const:
            out[cur] = const[b.group(1)]
    return out


def main():
    mod = sys.argv[1]
    only = [x for x in (sys.argv[sys.argv.index('--only') + 1].split(',') if '--only' in sys.argv else []) if x]
    root = os.getcwd()
    if mod != 'Pyrelands':
        sys.exit('only Pyrelands is mapped')
    shots = 'D:\\ClaudeWork\\rimmandrake\\showings\\scene_sitting_%s_20261214' % mod
    sys.path.insert(0, os.path.join(root, 'src/RimMandrake/Utils'))
    import scene_sitting_run as R
    pd = pads(root)
    keepers = {}
    try:
        with open(os.path.join(shots, 'sitting.jsonl'), encoding='utf-8') as report:
            for line in report:
                row = json.loads(line)
                if R.has_keeper(row):
                    sid = row['label'].split(' try')[0]
                    keepers[sid] = ntpath.splitext(ntpath.basename(row['hold']['save']))[0]
    except FileNotFoundError:
        pass
    B = V.Bridge()
    log = []
    for sc, sid, script, args in R.MANIFEST[mod]:
        if only and sid not in only:
            continue
        chains = (args[args.index('--chains') + 1] if '--chains' in args else '').split(',')
        xz = next((pd[c] for c in chains if c in pd), None)
        save = keepers.get(sid)
        if not save:
            log.append({'scene': sid, 'skipped': 'no recorded keeper'})
            continue
        if not xz:
            log.append({'scene': sid, 'skipped': 'no pad for chains %s' % chains})
            continue
        cx, cz = [c + 12 if c < 40 else c - 12 if c > 210 else c for c in xz]   # a pad near the map edge: keep the frame on the map
        receipt = T.load_site(B.call, 'pyrelands', name=save, check=False)
        if not receipt.get('verified'):
            log.append({'scene': sid, 'skipped': 'keeper load failed', 'problems': receipt.get('problems')})
            continue
        B.call('rimworld/jump_camera_to_cell', x=cx, z=cz)
        B.call('rimworld/pause_game')
        B.call('jawa/clear_ui')
        r = B.call('rimworld/take_screenshot', fileName=save + '_aimed', suppressMessage=True)
        d = rb._reply_dict(r)[0] if hasattr(rb, '_reply_dict') else r
        p = (d or {}).get('path') if isinstance(d, dict) else None
        dst = None
        if p and os.path.exists(p):
            dst = os.path.join(shots, save + '_aimed.png')
            shutil.copy2(p, dst)
        log.append({'scene': sid, 'pad': xz, 'aimed': dst})
        print(json.dumps(log[-1]), flush=True)
    open(os.path.join(shots, 'recapture.json'), 'w').write(json.dumps(log, indent=1))


if __name__ == '__main__':
    main()
