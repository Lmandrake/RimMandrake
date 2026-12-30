"""draw.py: one drawing through the one Codex door -> $WLOOK/tex/<Look>_<name>.png. Texts are in drawtexts.py.
  draw.py Orbit RM_Pyrelands          one ground texture
  draw.py Orbit Land_C                one landform sheet of 4 x 4 cells
  draw.py --print Orbit Land_C        prints the text, draws nothing"""
import sys, os, subprocess, argparse
import drawtexts as D
ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--print', action='store_true', dest='show'); ap.add_argument('look', choices=('Orbit', 'LowSun', 'Relief', 'Chart')); ap.add_argument('name'); a = ap.parse_args()
text = D.text(a.look, a.name)
if a.show: print(text); sys.exit()
tool = os.path.expanduser('~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py'); out = f"{os.environ['WLOOK']}/tex/{a.look}_{a.name}.png"
kind = ['generate']
if a.name in D.RANGE and a.look != 'Orbit': kind = ['edit', '--image', f"{os.environ['WLOOK']}/tex/Orbit_{'Ridges' if a.name == 'Hills' and a.look in ('Relief', 'Chart') else a.name}.png"]     # a range is painted over the range of Orbit: a new drawing shows its peaks in profile, and the game turns the picture
r = subprocess.run([sys.executable, tool, *kind, '--prompt', text, '--out', out, '--job-name', f'World map {a.look}: {a.name}', '--force'], env=dict(os.environ, GPT_DOOR_IMAGE_MODEL='gpt-6.2-sol'), capture_output=True, text=True)
open(f"{os.environ['WLOOK']}/log_{a.look}_{a.name}.txt", 'w').write(r.stdout+r.stderr); print(a.look, a.name, 'rc', r.returncode, r.stdout.strip().splitlines()[-1:] or r.stderr[-300:])
sys.exit(r.returncode)
