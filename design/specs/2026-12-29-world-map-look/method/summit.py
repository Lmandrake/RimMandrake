"""summit.py [--draw]: the picture of the one tallest mountain, $WLOOK/tex/Orbit_Summit.png -> $WLOOK/ship/Orbit/Summit.png -> the mod's Orbit/Summit.dds.
--draw makes the drawing first (one, through the one Codex door). WLOOK and TEXCONV as in pack.py.
The drawing has a short shadow of its own. This program takes it away, lets the foot thin out into the ground and lays one long shadow to the right."""
import sys, os, subprocess, argparse
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
TEXT = """One single gigantic lone mountain on a fully transparent background, nothing else in the picture. It is centred a little left of the middle, and it fills about two thirds of the frame. Its foot spreads into wide dark shoulders of nearly black volcanic rock: long sharp ridges that run out from the summit like the arms of a star, with deep ravines between them. High above the shoulders one steep, narrow summit pyramid rises, far higher than everything round it. The top of the summit is deep blood red, a wet red growth that covers the highest slopes and runs down the ravines in thin red streaks for a third of the way, then stops. One small bright white cloud clings to the right side of the very top. Strong low light comes from the exact LEFT edge: the left faces are bright, the right faces are in deep shadow, and the mountain throws one very long, dark, soft-edged, pointed shadow to the RIGHT, which ends in transparency. The outer foot of the mountain has an irregular natural outline that thins out into scattered rock and transparency, so that it can be laid onto any ground. It is seen from orbit at a steep downward angle, about 60 degrees down, so that the height of the summit shows: the summit stands clearly above its own foot, toward the top of the picture. STYLE: a real high-resolution satellite photograph, natural slightly muted colour, photographic fine grain, readable mid-tone shadows, no text, no border."""
N, MW, MH, X0, Y0, DARK = 1024, 640, 760, 16, 96, (16, 13, 18)          # the picture; the mountain on it; the colour of a shadow


def curve(p, q, pull, n=40):
    return [(p[0]+(q[0]-p[0])*i/n, p[1]+(q[1]-p[1])*i/n+pull*np.sin(np.pi*i/n)) for i in range(n+1)]


def shade(alpha):
    o = np.zeros((N, N, 4)); o[..., :3] = DARK; o[..., 3] = np.clip(alpha, 0, 255)
    return Image.fromarray(o.astype('uint8'), 'RGBA')


def compose(drawing):
    a = np.array(drawing.convert('RGBA')).astype(float); al = a[..., 3]
    own = (al < 215) & (a[..., :3].max(-1) < 90)                        # its own short shadow: dark and half transparent
    a[..., 3] = np.where(own, np.clip((al-150)/65, 0, 1)*al, al)
    m = Image.fromarray(a.astype('uint8'), 'RGBA'); m = np.array(m.crop(m.getbbox()).resize((MW, MH), Image.LANCZOS)).astype(float); al = m[..., 3]
    ys, xs = np.where(al > 200); px = int(xs[ys < ys.min()+6].mean())
    # the foot ends in rock spurs, and between them the ground of the land comes in: a ravine thins out before the ridge beside it
    inner = np.array(Image.fromarray(np.where(al > 128, 255, 0).astype('uint8')).filter(ImageFilter.GaussianBlur(44)))/255.
    lum = m[..., :3].mean(-1); rock = Image.fromarray(np.clip(lum, 0, 255).astype('uint8'))
    ridge = np.clip((np.array(rock.filter(ImageFilter.GaussianBlur(4))).astype(float)-np.array(rock.filter(ImageFilter.GaussianBlur(26))))/40, -1, 1)
    x, y = (np.arange(MW)[None, :]/MW-.5)*2, np.arange(MH)[:, None]/MH; low = np.clip((y-.34)/.3, 0, 1)
    round_foot = (.97-.17*x*x-.05*np.sin(x*7+1)-y)/.22                    # the foot is round, as a cone on round ground is: no level line under it
    keep = np.clip((np.minimum((inner-.5)/.4, round_foot)+.42*ridge+.1)/.9, 0, 1); keep = keep*keep*(3-2*keep)
    m[..., 3] = al*(1-low*(1-keep)); m[..., :3] = np.clip(m[..., :3]*1.18+4, 0, 255)
    m = Image.fromarray(m.astype('uint8'), 'RGBA')
    top, tip, foot = (X0+px, Y0+int(MH*.18)), (N-14, Y0+int(MH*.55)), (X0+MW*.72, Y0+MH*.93)
    s = Image.new('L', (N*2, N*2), 0); ImageDraw.Draw(s).polygon([(x*2, y*2) for x, y in curve(top, tip, 34)+curve(tip, foot, -40)], fill=255); s = s.resize((N, N), Image.LANCZOS)
    near, far = (np.array(s.filter(ImageFilter.GaussianBlur(r))).astype(float) for r in (5, 16))
    t = np.clip((np.arange(N)-(X0+MW-60))/(N-(X0+MW-60)), 0, 1)[None, :]
    out = shade((near*(1-t)+far*t)*(.74-.22*t)+np.random.default_rng(7).uniform(-1.5, 1.5, (N, N))*(far > 4))
    c = Image.new('L', (N, N), 0); c.paste(m.split()[3], (X0+10, Y0+6))
    out = Image.alpha_composite(out, shade(np.array(c.filter(ImageFilter.GaussianBlur(16))).astype(float)*.5))
    k = Image.new('RGBA', (N, N)); k.paste(m, (X0, Y0)); o = np.array(Image.alpha_composite(out, k)); o[o[..., 3] == 0] = (*DARK, 0)
    return Image.fromarray(o)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0]); ap.add_argument('--draw', action='store_true'); draw = ap.parse_args().draw
    import pack
    pack.W, pack.TC = os.environ['WLOOK'], os.environ['TEXCONV']; src = pack.W+'/tex/Orbit_Summit.png'; dst = pack.W+'/ship/Orbit/Summit.png'
    if draw:
        tool = os.path.expanduser('~/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py')
        r = subprocess.run([sys.executable, tool, 'generate', '--prompt', TEXT, '--out', src, '--job-name', 'World map Orbit: Summit', '--force'], env=dict(os.environ, GPT_DOOR_IMAGE_MODEL='gpt-6.2-sol'))
        if r.returncode: sys.exit(r.returncode)
    os.makedirs(os.path.dirname(dst), exist_ok=True); compose(Image.open(src)).save(dst)
    pack.run([dst], 'BC3_UNORM', pack.OUT+'Orbit'); print(pack.OUT+'Orbit/Summit.dds')
