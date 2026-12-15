"""Retake one frame from a keeper save on a running game (Steve3 port 5176): load it, answer the VEF new-faction dialogs with Do nothing, focus the camera, capture. Usage: python3 ls_retake.py <save> <out.png> [root cx cz] (run from the clone root with the game env set)."""
import json, subprocess, sys, time, shutil, statistics
sys.path.insert(0, 'src/RimMandrake/Utils/rimbench')
import shotsettle
def call(tool, **p):
    r = subprocess.run(['python.exe', 'src/RimMandrake/Utils/rimbridge_client.py', '--port', '5176', '--call', tool, '--json', json.dumps(p), '--yes-i-know-this-is-live'], capture_output=True, text=True)
    o = r.stdout
    i = o.find('{')
    try:
        return json.loads(o[i:]) if i >= 0 else {'_raw': o[:300], '_err': r.stderr[:300]}
    except Exception:
        return {'_raw': o[:600], '_err': r.stderr[:300]}
save, out = sys.argv[1], sys.argv[2]
zoom_override = float(sys.argv[3]) if len(sys.argv) > 3 else None
focus_override = (int(sys.argv[4]), int(sys.argv[5])) if len(sys.argv) > 5 else None
t = time.time()
r = call('rimworld/load_game_ready', saveName=save)
print('load', round(time.time() - t, 1), str(r)[:300])
if r.get('success') is not True:
    reason = r.get('message') or r.get('error') or r.get('_err') or r
    sys.exit(f"Could not load keeper {save}: {reason}")
closed = []
for _ in range(80):
    lay = call('rimworld/get_ui_layout')
    tid = None
    title = None
    for el in lay.get('elements', lay.get('targets', [])) if isinstance(lay, dict) else []:
        if el.get('label') == 'Do nothing' and el.get('actionable'):
            tid = el.get('targetId')
        if str(el.get('label', '')).startswith('New faction:'):
            title = el.get('label')
    if not tid:
        js = json.dumps(lay)
        i = js.find('"Do nothing"')
        if i >= 0:
            j = js.rfind('"targetId": "', 0, i)
            tid = js[j + 13: js.find('"', j + 13)]
        k = js.find('New faction:')
        if k >= 0:
            title = js[k: js.find('"', k)]
    if not tid:
        break
    closed.append(title or 'a new-faction dialog')
    call('rimworld/click_ui_target', targetId=tid)
print('Do-nothing answered after load:', len(closed), closed)
info = call('rimworld/get_game_info'); print('info', str(info)[:200])
mi = call('jawa/map_info'); print('map', str(mi)[:300])
pw = call('jawa/list_pawns', limit=400)
rows = pw.get('pawns') or pw.get('rows') or []
print('pawns', len(rows), str(rows[:2])[:400])
xs = [p['x'] for p in rows if p.get('spawned') and 'x' in p]
zs = [p['z'] for p in rows if p.get('spawned') and 'z' in p]
if xs:
    cx, cz = int(statistics.median(xs)), int(statistics.median(zs))
    span = max(max(xs) - min(xs), max(zs) - min(zs))
else:
    cx, cz, span = 125, 125, 40
if focus_override:
    cx, cz = focus_override
zoom = zoom_override or max(18.0, min(50.0, span / 2.0 + 6))
print('focus', cx, cz, 'span', span, 'zoom', zoom)
for tool, kw in (('jawa/set_fog', dict(action='unfogAll')), ('jawa/clear_ui', {}), ('rimworld/jump_camera_to_cell', dict(x=cx, z=cz)), ('rimworld/set_camera_zoom', dict(rootSize=zoom))):
    print(tool, str(call(tool, **kw))[:120])
shot = shotsettle.settled_shot(lambda tool, **kw: call(tool, **kw), 'RETAKE_' + save, True)
gp = str(shot.get('path'))
if len(gp) > 2 and gp[1] == ':':
    gp = '/mnt/' + gp[0].lower() + gp[2:].replace('\\', '/')
shutil.copy(gp, out)
print('captured', out, 'camera', call('rimworld/get_camera_state').get('rootSize'))
