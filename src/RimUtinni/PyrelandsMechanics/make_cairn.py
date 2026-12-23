#!/usr/bin/env python3
"""Draws the burn cairn (three sizes) and the sacred-fire brand. Stand-in art, made by code: no Codex was spent.
Run: python3 src/RimUtinni/PyrelandsMechanics/make_cairn.py"""
import random, math, os
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Textures/RUT/Cairn/")
S = 4  # supersample
K = 1.4  # stone scale

def stone(img, cx, cy, rx, ry, base, rng, soot=0.0, rot=0.0):
    """One rounded stone: lit from the upper left, dark outline, speckle; soot darkens it."""
    w, h = int(rx*2+12*S), int(ry*2+12*S)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    x = (xx - w/2); y = (yy - h/2)
    c, s = math.cos(rot), math.sin(rot)
    xr = (x*c + y*s)/rx; yr = (-x*s + y*c)/ry
    # superellipse for a blocky field stone
    d = (np.abs(xr)**2.6 + np.abs(yr)**2.6)**(1/2.6)
    inside = d <= 1.0
    light = 0.78 + 0.34*(-(xr*0.55) - (yr*0.8))            # upper-left light
    light -= 0.30*np.clip(d-0.55, 0, 1)                      # rounded edge falls off
    noise = rng.normal(0, 0.055, (h//S+2, w//S+2)).repeat(S, 0).repeat(S, 1)[:h, :w]
    light = np.clip(light + noise, 0.25, 1.25)
    col = np.array(base, float)[None, None, :] * light[..., None]
    sootc = np.array((38, 33, 30), float)
    k = np.clip(soot + 0.25*(yr*0.5+0.5)*soot, 0, 0.92)
    col = col*(1-k[..., None]) + sootc[None, None, :]*k[..., None]
    edge = (d > 0.86) & inside
    col[edge] *= 0.45
    a = np.zeros((h, w), float); a[inside] = 255
    arr = np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8)
    im = Image.fromarray(arr, "RGBA")
    img.alpha_composite(im, (int(cx-w/2), int(cy-h/2)))

def cairn(name, rows, seed, canvas=192, ember=False):
    rng = np.random.default_rng(seed); r = random.Random(seed)
    W = canvas*S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # ash-dark footing
    foot = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    d = ImageDraw.Draw(foot)
    base_y = int(W*0.80)
    fw = K*rows[0][0]*rows[0][1]*1.1*S
    d.ellipse([W/2-fw/2-10*S, base_y-6*S, W/2+fw/2+10*S, base_y+16*S], fill=(30, 26, 24, 120))
    img.alpha_composite(foot.filter(ImageFilter.GaussianBlur(5*S)))
    y = base_y
    palette = [(150, 140, 128), (132, 124, 116), (160, 146, 126), (120, 114, 108), (142, 128, 112)]
    n_rows = len(rows)
    for ri, (count, sw, sh) in enumerate(rows):
        # a heap, not a wall: every stone its own width and height, the row leaning a little off centre
        ws = [sw*r.uniform(0.72, 1.32) for _ in range(count)]
        hs = [sh*r.uniform(0.8, 1.25) for _ in range(count)]
        total = K*sum(ws)*S*0.9
        lean = r.uniform(-3, 3)*S*(ri/max(1, n_rows-1))
        x = W/2 - total/2 + lean
        spots = []
        for i in range(count):
            w_ = K*ws[i]*S*0.9
            spots.append((x + w_/2, ws[i], hs[i])); x += w_
        r.shuffle(spots)
        for cx, w_, h_ in spots:
            cy = y - K*h_*S*0.5 + r.uniform(-2.5, 2.5)*S
            rx = K*w_*S*0.5; ry = K*h_*S*0.5
            soot = 0.42 - 0.30*(ri/max(1, n_rows-1)) + r.uniform(-0.12, 0.12)
            if ri == n_rows-1: soot = 0.5
            stone(img, cx + r.uniform(-1.5, 1.5)*S, cy, rx, ry, r.choice(palette), rng, soot=float(max(0.05, soot)), rot=r.uniform(-0.35, 0.35))
        y -= K*sh*S*r.uniform(0.66, 0.8)
    if ember:
        g = Image.new("RGBA", (W, W), (0, 0, 0, 0)); gd = ImageDraw.Draw(g)
        ty = y + rows[-1][2]*S*0.55
        gd.ellipse([W/2-5*S, ty-3*S, W/2+5*S, ty+3*S], fill=(255, 120, 30, 230))
        img.alpha_composite(g.filter(ImageFilter.GaussianBlur(1.2*S)))
    img = img.resize((canvas, canvas), Image.LANCZOS)
    img.save(OUT + name + ".png"); return img

def brand(canvas=128):
    """A wrapped stick with a flame, drawn large: on a pawn (1 cell = the canvas) it must read at a glance."""
    W = canvas*S
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    cx, cy = W/2, W/2
    x0, y0, x1, y1 = cx-5*S, cy+30*S, cx+4*S, cy-12*S
    d.line([x0, y0, x1, y1], fill=(34, 24, 18, 255), width=int(13*S))
    d.line([x0, y0, x1, y1], fill=(110, 82, 54, 255), width=int(8.5*S))
    for t in (0.2, 0.4, 0.6, 0.8):
        px, py = x0+(x1-x0)*t, y0+(y1-y0)*t
        d.line([px-6.5*S, py+2*S, px+6.5*S, py-2*S], fill=(176, 150, 112, 255), width=int(3.4*S))
    def flame(scale, col):
        pts = []
        for k in range(48):
            a = 2*math.pi*k/48
            rr = (21 + 6.0*math.cos(a*3+0.6))*scale
            px = x1 + math.sin(a)*rr*S*0.62
            py = y1 - 19*S*scale - math.cos(a)*rr*S*(1.3 if math.cos(a) > 0 else 0.75)
            pts.append((px, py))
        d.polygon(pts, fill=col)
    flame(1.1, (60, 22, 8, 255)); flame(1.0, (238, 100, 22, 255)); flame(0.68, (255, 182, 48, 255)); flame(0.36, (255, 240, 170, 255))
    img = img.resize((canvas, canvas), Image.LANCZOS)
    for rot in ("_south", "_east", "_north"):
        img.save(OUT + "Brand" + rot + ".png")
    return img

# rows: (stones in the row, stone width px, stone height px), bottom row first; canvas 192 px = 1.5 cells, so 128 px a cell
a = cairn("Cairn_small", [(3, 26, 17), (2, 24, 16), (1, 22, 15)], 11)
b = cairn("Cairn_mid",   [(4, 26, 17), (3, 25, 16), (2, 24, 16), (2, 20, 14), (1, 20, 14)], 23)
c = cairn("Cairn_tall",  [(4, 28, 18), (4, 24, 16), (3, 25, 16), (2, 26, 16), (2, 21, 15), (1, 22, 15), (1, 16, 12)], 37, ember=False)
br = brand()
