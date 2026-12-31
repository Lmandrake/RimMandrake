#!/usr/bin/env python3
"""page.py: write look.html and its pictures into the art folder (the page the user looks at)."""
import os, shutil
from PIL import Image
S = '/mnt/d/ClaudeWork/rimmandrake/scratch/jawa-ui'
ART = '/mnt/d/ClaudeWork/rimmandrake/art/jawa-interface-2026-12-31/'
REF = '/home/mandrake/rmbig/runs/clones/RIMMANDRAKE_ONE_JAWA_AND_STAR_WARS_LOOK_FOR_THE_WHOLE.det/design/Jawa/worldbuilding/ui_references/'
REFS = {'ref1': 'ref1_galaxys_edge_control_panel_red_rust.png', 'ref2': 'ref2_desert_adobe_embedded_panel.jpeg', 'ref3': 'ref3_tactical_display_amber_aurebesh.png',
        'ref4': 'ref4_grey_console_bank_cyan_navplot.jpg', 'cockpit': '01_07_5100052.webp', 'cutaway': 'c4e687d92e01e0941121d656f0e46449.jpg',
        'picker': 'How-Star-Wars-Zero-Company-blends-XCOM-with-Mass-Effect-00-04-08-1024x576.png'}
LOOKS = [
    ('B', 'panel', 'B. The helm panel', 'My pick',
     'You stand at the helm of the Utinni. An old control panel of the ship: a dark face in a thick grey-green metal frame, thin white lines that join lamps and keys. The main button is a lit white key.',
     ['ref2', 'ref4'], 'Old and worn, not rusted. The calmest of the three and the easiest to read, and it is the tech panel that you loved, grown to a whole window.'),
    ('A', 'wall', 'A. The crawler wall', '',
     'The interface is the wall of the workshop. Worn red paint, dark plates set into it, chalk lines round them, lamps that show a state.',
     ['ref1', 'ref2'], 'The warmest, and one piece with the shop picture. It is near the rusty scavenger look that you turned from in September.'),
    ('C', 'scope', 'C. The old scope', '',
     'An amber screen in a grimy housing with loose wires: lines of light on dark glass.',
     ['ref3', 'cockpit'], 'The strongest mood. One colour of light for every line can tire the eye over a whole game.'),
]
SCREENS = [('droids', 'The Droids page'), ('bills', 'A plain window: the bills of a bench'), ('bar', 'The bottom bar over a real map')]


def main():
    os.makedirs(ART + 'refs', exist_ok=True)
    for k, f in REFS.items():
        im = Image.open(REF + f).convert('RGB'); im.thumbnail((900, 900)); im.save(ART + f'refs/{k}.jpg', quality=88)
    for lk, nm, *_ in LOOKS:
        for sc, _ in SCREENS:
            shutil.copy(f'{S}/out/{lk}_{nm}_{sc}.png', ART + f'{lk}_{nm}_{sc}.png')
    cols = ''
    for lk, nm, title, tag, idea, refs, verdict in LOOKS:
        r = ''.join(f'<a href="refs/{k}.jpg"><img src="refs/{k}.jpg" alt="{k}"></a>' for k in refs)
        pics = ''.join(f'<h3>{label}</h3><a href="{lk}_{nm}_{sc}.png"><img class="shot" src="{lk}_{nm}_{sc}.png" alt="{title}, {label}"></a>' for sc, label in SCREENS)
        cols += f'<section class="{"pick" if tag else ""}"><h2>{title}{" <span>" + tag + "</span>" if tag else ""}</h2><p>{idea}</p><p class="v">{verdict}</p><div class="refs"><b>It comes from</b>{r}</div>{pics}</section>'
    both = ''.join(f'<a href="refs/{k}.jpg"><img src="refs/{k}.jpg" alt="{k}"></a>' for k in ('cutaway', 'picker'))
    html = f'''<!doctype html><html><head><meta charset="utf-8"><title>One Jawa interface: three looks</title><style>
body{{margin:0;background:#14110f;color:#e9e2d2;font:16px/1.45 Arial,sans-serif}}
header{{padding:22px 28px 6px}} h1{{margin:0 0 6px;font-size:26px}} header p{{margin:4px 0;max-width:1100px;color:#cfc6b2}}
main{{display:grid;grid-template-columns:repeat(3,1fr);gap:18px;padding:14px 28px 40px}}
section{{background:#1d1916;border:1px solid #3a322b;border-radius:8px;padding:14px 14px 18px;min-width:0}}
section.pick{{border-color:#ffc24a;box-shadow:0 0 0 1px #ffc24a}}
h2{{margin:0 0 6px;font-size:21px}} h2 span{{font-size:13px;background:#ffc24a;color:#1a1408;padding:2px 9px;border-radius:10px;vertical-align:3px;margin-left:8px}}
h3{{margin:16px 0 6px;font-size:14px;letter-spacing:1.2px;text-transform:uppercase;color:#bfb39b;font-weight:normal}}
p{{margin:4px 0}} p.v{{color:#ffd88a}}
.refs{{display:flex;gap:8px;align-items:center;margin:10px 0 2px;color:#bfb39b;font-size:13px}} .refs img{{height:74px;border-radius:4px;border:1px solid #4a4037}}
img.shot{{width:100%;border-radius:4px;display:block;border:1px solid #000}}
footer{{padding:0 28px 40px;color:#cfc6b2;max-width:1100px}} footer .refs img{{height:90px}}
</style></head><body>
<header><h1>One Jawa interface: three looks</h1>
<p>Each look shows the same three screens. Click a picture for its full size. The words and the layout are drawn by code in the game's own font; only the materials are painted.</p>
<p><b>My pick is B.</b> Your words of September 5 decide it: "The whole UI should look like you are at the helm of the Utinni. So it can look old and worn but not brown rusted." A fresh judge that saw only the pictures also chose B, as the easiest to read.</p>
<p>I would take one thing from C into B: its amber screen, for the screens of machines that sit in the panel (the droid that is not built yet, a scanner, the loading screen).</p></header>
<main>{cols}</main>
<footer><div class="refs"><b>All three draw a droid this way</b>{both}</div>
<p>From the cutaway plan: a ring with a number at the part, and a thin line to its name. From the head picker: the parts in a row or a grid, the droid itself large.</p>
<p>The shop picture with its wrenches and toolboxes is from the Droids window as it stands; those Earth tools are reported to that run and are not part of a look.</p>
<p>What I ask of you: A, B or C, and what to take from the others. Nothing of the skin is built yet.</p></footer>
</body></html>'''
    open(ART + 'look.html', 'w').write(html)
    print('wrote', ART + 'look.html')


main()
