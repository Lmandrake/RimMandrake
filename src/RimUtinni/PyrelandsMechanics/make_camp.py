#!/usr/bin/env python3
"""Draws the Tusken harvest camp: hearth, hide windbreak, struck cold camp. Stand-in art, made by code: no Codex spent.
Same hand as tools/art/make_cairn.py (field stones lit from the upper left, dark outlines, supersampled).
Run: python3 src/RimUtinni/PyrelandsMechanics/make_camp.py"""
import random, math, os
from PIL import Image, ImageDraw, ImageFilter
import numpy as np

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Textures/RUT/Camp/")
S = 4          # supersample
C = 128        # canvas px
W = C * S
PALETTE = [(150, 140, 128), (132, 124, 116), (160, 146, 126), (120, 114, 108), (142, 128, 112)]
OUTLINE = (24, 20, 18, 255)


def stone(img, cx, cy, rx, ry, base, rng, soot=0.0, rot=0.0, rim=0.0, ash=0.0):
    """The cairn's stone (make_cairn.stone), plus `rim`: a pale lit band on the upper-left edge so a sooted stone
    still reads on black burned ground; and `ash`: a pale dusting on the top face (the cold camp)."""
    w, h = int(rx*2+12*S), int(ry*2+12*S)
    yy, xx = np.mgrid[0:h, 0:w].astype(float)
    x = (xx - w/2); y = (yy - h/2)
    c, s = math.cos(rot), math.sin(rot)
    xr = (x*c + y*s)/rx; yr = (-x*s + y*c)/ry
    d = (np.abs(xr)**2.6 + np.abs(yr)**2.6)**(1/2.6)
    inside = d <= 1.0
    light = 0.78 + 0.34*(-(xr*0.55) - (yr*0.8))
    light -= 0.30*np.clip(d-0.55, 0, 1)
    noise = rng.normal(0, 0.055, (h//S+2, w//S+2)).repeat(S, 0).repeat(S, 1)[:h, :w]
    light = np.clip(light + noise, 0.25, 1.25)
    col = np.array(base, float)[None, None, :] * light[..., None]
    sootc = np.array((38, 33, 30), float)
    k = np.clip(soot + 0.25*(yr*0.5+0.5)*soot, 0, 0.92)
    col = col*(1-k[..., None]) + sootc[None, None, :]*k[..., None]
    if ash > 0:
        top = np.clip(-(yr*0.9) - xr*0.2 + 0.1, 0, 1) * ash
        top = np.clip(top + rng.normal(0, 0.08, top.shape)*ash, 0, 1)
        col = col*(1-top[..., None]) + np.array((196, 190, 180), float)[None, None, :]*top[..., None]
    if rim > 0:
        band = (d > 0.62) & (d <= 0.86)
        facing = np.clip(-(xr*0.6) - (yr*0.8), 0, 1)
        r_ = (band * facing * rim)[..., None]
        col = col*(1-r_) + np.array((196, 184, 166), float)[None, None, :]*r_
    edge = (d > 0.86) & inside
    col[edge] *= 0.45
    a = np.zeros((h, w), float); a[inside] = 255
    arr = np.dstack([np.clip(col, 0, 255), a]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(arr, "RGBA"), (int(cx-w/2), int(cy-h/2)))


def outlined(layer, px=1.6):
    """Put a dark outline under a layer's shapes (alpha grown by px final pixels)."""
    a = layer.getchannel("A")
    grow = a.filter(ImageFilter.MaxFilter(int(px*S*2) | 1))
    out = Image.new("RGBA", layer.size, OUTLINE)
    out.putalpha(grow)
    out.alpha_composite(layer)
    return out


def blob(draw, cx, cy, rx, ry, fill, n=40, jitter=0.0, r=None):
    pts = []
    for k in range(n):
        t = 2*math.pi*k/n
        j = 1 + (r.uniform(-jitter, jitter) if r else 0)
        pts.append((cx + math.cos(t)*rx*j, cy + math.sin(t)*ry*j))
    draw.polygon(pts, fill=fill)


def shadow(img, cx, cy, rx, ry, alpha=120, blur=4):
    sh = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([cx-rx, cy-ry, cx+rx, cy+ry], fill=(14, 12, 10, alpha))
    img.alpha_composite(sh.filter(ImageFilter.GaussianBlur(blur*S)))


def stick(draw, x0, y0, x1, y1, width, glow_end=False, char=(30, 24, 20), wood=(70, 52, 40)):
    """A charred stick: outline, char body, a faint brown lit line along its top edge."""
    draw.line([x0, y0, x1, y1], fill=OUTLINE, width=int((width+2.2)*S))
    draw.line([x0, y0, x1, y1], fill=char + (255,), width=int(width*S))
    dx, dy = x1-x0, y1-y0; L = math.hypot(dx, dy); nx, ny = -dy/L, dx/L
    if ny > 0: nx, ny = -nx, -ny                       # the upper side takes the light
    o = width*0.28*S
    draw.line([x0+nx*o, y0+ny*o, x0+dx*0.8+nx*o, y0+dy*0.8+ny*o], fill=wood + (255,), width=max(1, int(width*0.32*S)))
    for e, (ex, ey) in enumerate(((x0, y0), (x1, y1))):
        rr = width*0.5*S
        draw.ellipse([ex-rr, ey-rr, ex+rr, ey+rr], fill=(46, 40, 36, 255) if not (glow_end and e == 1) else (232, 96, 30, 255))


def ring_spots(n, cx, cy, rx, ry, r, skip=()):
    spots = []
    for i in range(n):
        if i in skip: continue
        t = 2*math.pi*(i + r.uniform(-0.15, 0.15))/n - math.pi/2
        spots.append((i, cx + math.cos(t)*rx, cy + math.sin(t)*ry, t))
    return spots


# --------------------------------------------------------------------------------------------------- hearth
def hearth(seed=101):
    rng = np.random.default_rng(seed); r = random.Random(seed)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    cx, cy = 64*S, 68*S
    RX, RY = 38*S, 28*S
    shadow(img, cx, cy+4*S, RX+14*S, RY+12*S, alpha=110, blur=5)
    # charcoal bed
    bed = Image.new("RGBA", (W, W), (0, 0, 0, 0)); bd = ImageDraw.Draw(bed)
    blob(bd, cx, cy, RX*0.86, RY*0.86, (34, 28, 25, 255), jitter=0.05, r=r)
    for _ in range(70):                               # charcoal lumps
        a = r.uniform(0, 2*math.pi); rr = math.sqrt(r.random())*0.78
        x, y = cx + math.cos(a)*RX*rr, cy + math.sin(a)*RY*rr
        s_ = r.uniform(2, 4.5)*S
        g = r.randint(22, 52)
        bd.ellipse([x-s_, y-s_*0.75, x+s_, y+s_*0.75], fill=(g, g-5, g-8, 255))
    img.alpha_composite(bed)
    # ember glow: a hot heart and scattered coals
    glow = Image.new("RGBA", (W, W), (0, 0, 0, 0)); gd = ImageDraw.Draw(glow)
    gd.ellipse([cx-22*S, cy-14*S, cx+22*S, cy+14*S], fill=(200, 60, 16, 150))
    img.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7*S)))
    coals = Image.new("RGBA", (W, W), (0, 0, 0, 0)); cd = ImageDraw.Draw(coals)
    for _ in range(22):
        a = r.uniform(0, 2*math.pi); rr = r.random()**1.4*0.55
        x, y = cx + math.cos(a)*RX*rr, cy + math.sin(a)*RY*rr
        s_ = r.uniform(1.4, 3.4)*S
        hot = 1 - rr/0.55
        col = (int(150 + 105*hot), int(40 + 150*hot*r.random()), int(12 + 40*hot), 255)
        s_ *= 0.8
        cd.ellipse([x-s_, y-s_*0.7, x+s_, y+s_*0.7], fill=col)
    img.alpha_composite(coals.filter(ImageFilter.GaussianBlur(0.9*S)))
    img.alpha_composite(coals)
    # sticks leaning in toward the heart, behind the front stones
    sd = ImageDraw.Draw(img)
    for ang, ln, wd in ((-2.4, 34, 4.6), (-0.75, 32, 4.2), (2.55, 30, 4.4), (0.55, 30, 3.8)):
        x0 = cx + math.cos(ang)*(RX+6*S); y0 = cy + math.sin(ang)*(RY+4*S)
        x1 = cx + math.cos(ang)*6*S;      y1 = cy + math.sin(ang)*4*S - 3*S
        stick(sd, x0, y0, x1, y1, wd, glow_end=True)
    # stone ring, back to front
    spots = ring_spots(8, cx, cy, RX, RY, r)
    spots.sort(key=lambda s: s[2])
    for i, x, y, t in spots:
        front = math.sin(t)                            # +1 front, -1 back
        rx = r.uniform(10, 13)*S*(1 + 0.08*front); ry = r.uniform(7.5, 9.5)*S*(1 + 0.08*front)
        stone(img, x, y, rx, ry, r.choice(PALETTE), rng, soot=0.55 + r.uniform(-0.08, 0.08), rot=t + math.pi/2 + r.uniform(-0.3, 0.3), rim=0.75)
    return img.resize((C, C), Image.LANCZOS)


# --------------------------------------------------------------------------------------------------- windbreak
def windbreak(seed=202):
    r = random.Random(seed)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    # ground line of the windbreak: a shallow arc, concave toward the viewer
    base = [(12*S, 92*S), (64*S, 58*S), (116*S, 90*S)]
    tops = [(22*S, 50*S), (63*S, 30*S), (106*S, 48*S)]  # hide top corners (lean-to tips back)
    shadow(img, 64*S, 84*S, 60*S, 16*S, alpha=130, blur=4)

    def bez(p0, p1, p2, t):
        return ((1-t)**2*p0[0] + 2*(1-t)*t*p1[0] + t*t*p2[0], (1-t)**2*p0[1] + 2*(1-t)*t*p1[1] + t*t*p2[1])

    N = 60
    bot = [bez(*base, k/N) for k in range(N+1)]
    top = []
    for k in range(N+1):                               # the hide sags between poles
        t = k/N
        seg = 0 if t < 0.5 else 1
        a, b = tops[seg], tops[seg+1]; u = (t - 0.5*seg)/0.5
        x = a[0] + (b[0]-a[0])*u
        y = a[1] + (b[1]-a[1])*u + math.sin(u*math.pi)*7*S
        top.append((x, y))
    hide = Image.new("RGBA", (W, W), (0, 0, 0, 0)); hd = ImageDraw.Draw(hide)
    hd.polygon(top + bot[::-1], fill=(255, 255, 255, 255))
    mask = np.array(hide.getchannel("A"), float)/255
    yy, xx = np.mgrid[0:W, 0:W].astype(float)
    # shading: lit from upper left, top edge lighter, folds as soft vertical bands
    light = 1.04 - 0.16*((yy-30*S)/(60*S))
    folds = 0.05*np.sin(xx/(8*S) + 0.6*np.sin(yy/(13*S)))
    light += folds
    noise = np.random.default_rng(seed).normal(0, 0.035, (C+2, C+2)).repeat(S, 0).repeat(S, 1)[:W, :W]
    light += noise
    # the left wing faces away from the upper-left light: shade it; it is also a greyer, older hide
    left = xx < 64*S
    light[left] *= 0.84 + 0.08*(xx[left]/(64*S))
    basec = np.array((186, 166, 130), float)
    col = basec[None, None, :]*np.clip(light, 0.45, 1.2)[..., None]
    col[left] = col[left]*0.88 + np.array((150, 146, 138), float)[None, :]*0.12*np.clip(light[left], 0.45, 1.2)[..., None]
    seam_x = lambda y: 90*S + (y-30*S)*0.05
    hide_arr = np.dstack([np.clip(col, 0, 255), mask*255]).astype(np.uint8)
    hide = Image.fromarray(hide_arr, "RGBA")
    hd = ImageDraw.Draw(hide)
    # dark worn bottom hem and a lit top hem
    hd.line(bot, fill=(96, 78, 56, 255), width=int(3*S))
    hd.line(top, fill=(214, 198, 164, 255), width=int(2*S))
    # seam with stitches
    sx0, sy0 = seam_x(44*S), 44*S; sx1, sy1 = seam_x(80*S), 80*S
    hd.line([sx0, sy0, sx1, sy1], fill=(92, 72, 50, 255), width=int(1.4*S))
    for k in range(5):
        t = 0.1 + k*0.2
        x, y = sx0 + (sx1-sx0)*t, sy0 + (sy1-sy0)*t
        hd.line([x-3.2*S, y-1*S, x+3.2*S, y+1*S], fill=(62, 46, 32, 255), width=int(1.3*S))
    # a patch with stitches on the left panel
    px, py = 34*S, 68*S
    hd.polygon([(px-9*S, py-6*S), (px+8*S, py-7*S), (px+9*S, py+6*S), (px-8*S, py+7*S)], fill=(176, 160, 126, 255))
    for (ax, ay, bx, by) in ((px-9*S, py-6*S, px+8*S, py-7*S), (px+8*S, py-7*S, px+9*S, py+6*S),
                             (px+9*S, py+6*S, px-8*S, py+7*S), (px-8*S, py+7*S, px-9*S, py-6*S)):
        hd.line([ax, ay, bx, by], fill=(98, 78, 54, 255), width=int(1.1*S))
        for k in range(3):
            t = 0.2 + k*0.3
            x, y = ax + (bx-ax)*t, ay + (by-ay)*t
            hd.line([x-1.2*S, y-1.6*S, x+1.2*S, y+1.6*S], fill=(58, 42, 30, 255), width=int(1.1*S))
    img.alpha_composite(outlined(hide, 1.5))
    # poles: crooked, poking above the hide, standing on the ground line
    pl = Image.new("RGBA", (W, W), (0, 0, 0, 0)); pd = ImageDraw.Draw(pl)
    for (bx, by), (tx, ty) in zip((base[0], bez(*base, 0.5), base[2]), tops):
        tipx, tipy = tx + (tx-bx)*0.22 + r.uniform(-2, 2)*S, ty - 11*S
        kx, ky = (bx+tipx)/2 + r.uniform(-2.5, 2.5)*S, (by+tipy)/2
        pts = [(bx, by+1*S), (kx, ky), (tipx, tipy)]
        pd.line(pts, fill=OUTLINE, width=int(6.4*S), joint="curve")
    for (bx, by), (tx, ty) in zip((base[0], bez(*base, 0.5), base[2]), tops):
        pass
    r2 = random.Random(seed)
    for (bx, by), (tx, ty) in zip((base[0], bez(*base, 0.5), base[2]), tops):
        tipx, tipy = tx + (tx-bx)*0.22 + r2.uniform(-2, 2)*S, ty - 11*S
        kx, ky = (bx+tipx)/2 + r2.uniform(-2.5, 2.5)*S, (by+tipy)/2
        pts = [(bx, by+1*S), (kx, ky), (tipx, tipy)]
        pd.line(pts, fill=(78, 54, 34, 255), width=int(3.8*S), joint="curve")
        pd.line([(p[0]-0.9*S, p[1]) for p in pts], fill=(118, 86, 56, 255), width=int(1.2*S), joint="curve")
        # lashing where the hide meets the pole
        lx, ly = tx + (tipx-tx)*0.0, ty + 2*S
        for k in range(3):
            pd.line([lx-3.2*S, ly+k*2*S-1*S, lx+3.2*S, ly+k*2*S+1*S], fill=(200, 182, 140, 255), width=int(1.1*S))
    img.alpha_composite(pl)
    # bedroll at the foot: a rolled hide with ties, and a small bundle
    br = Image.new("RGBA", (W, W), (0, 0, 0, 0)); bd = ImageDraw.Draw(br)
    x0, x1, yc, rh = 40*S, 82*S, 100*S, 7.5*S
    bd.rounded_rectangle([x0, yc-rh, x1, yc+rh], radius=int(rh), fill=(116, 70, 50, 255))
    bd.rounded_rectangle([x0+2*S, yc-rh+1.5*S, x1-3*S, yc-rh*0.2], radius=int(rh*0.5), fill=(150, 96, 68, 255))
    for sx in (47*S, 62*S, 66*S):
        bd.line([sx, yc-rh+0.5*S, sx+1*S, yc+rh-0.5*S], fill=(200, 176, 132, 255), width=int(2*S))
    bd.ellipse([x1-rh*1.3, yc-rh, x1+rh*0.5, yc+rh], fill=(150, 98, 70, 255))
    bd.arc([x1-rh*1.0, yc-rh*0.65, x1+rh*0.2, yc+rh*0.65], 0, 300, fill=(84, 60, 42, 255), width=int(1.2*S))
    for tx in (55*S, 74*S):
        bd.line([tx, yc-rh, tx+1*S, yc+rh], fill=(58, 40, 28, 255), width=int(1.8*S))
    # bundle: tied sack
    bx, by = 96*S, 98*S
    blob(bd, bx, by, 9*S, 7.5*S, (168, 152, 120, 255))
    blob(bd, bx-2*S, by-2.5*S, 5*S, 3.5*S, (192, 178, 146, 255))
    bd.polygon([(bx-2*S, by-7*S), (bx+2*S, by-7*S), (bx+3.5*S, by-11*S), (bx-3.5*S, by-11*S)], fill=(150, 132, 100, 255))
    bd.line([bx-3*S, by-7*S, bx+3*S, by-7*S], fill=(58, 40, 28, 255), width=int(1.6*S))
    shadow(img, 66*S, 106*S, 32*S, 5*S, alpha=140, blur=2)
    img.alpha_composite(outlined(br, 1.5))
    return img.resize((C, C), Image.LANCZOS)


# --------------------------------------------------------------------------------------------------- cold camp
def coldcamp(seed=303):
    rng = np.random.default_rng(seed); r = random.Random(seed)
    img = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    cx, cy = 62*S, 66*S
    RX, RY = 36*S, 26*S
    # ash bed: pale, smeared toward the broken side, with a darker scorched rim so it reads on pale grass too
    ash = Image.new("RGBA", (W, W), (0, 0, 0, 0)); ad = ImageDraw.Draw(ash)
    blob(ad, cx+4*S, cy+2*S, RX*1.05, RY*1.0, (70, 64, 60, 255), jitter=0.07, r=r)
    blob(ad, cx+12*S, cy+10*S, 24*S, 12*S, (70, 64, 60, 255), jitter=0.12, r=r)        # spill out the gap
    ash = outlined(ash.filter(ImageFilter.GaussianBlur(1.2*S)), 0.8)
    a2 = Image.new("RGBA", (W, W), (0, 0, 0, 0)); ad = ImageDraw.Draw(a2)
    blob(ad, cx+4*S, cy+2*S, RX*0.86, RY*0.82, (186, 180, 170, 255), jitter=0.08, r=r)
    blob(ad, cx+14*S, cy+11*S, 18*S, 8*S, (176, 170, 160, 255), jitter=0.15, r=r)
    for _ in range(90):
        a = r.uniform(0, 2*math.pi); rr = math.sqrt(r.random())*0.85
        x, y = cx+4*S + math.cos(a)*RX*0.86*rr, cy+2*S + math.sin(a)*RY*0.82*rr
        s_ = r.uniform(1.2, 3.2)*S
        g = r.choice((150, 162, 200, 212, 120, 96))
        ad.ellipse([x-s_, y-s_*0.7, x+s_, y+s_*0.7], fill=(g, g-4, g-10, 255))
    ash.alpha_composite(a2.filter(ImageFilter.GaussianBlur(0.6*S)))
    img.alpha_composite(ash)
    # charred stick ends lying in and out of the ash
    sd = ImageDraw.Draw(img)
    for x0, y0, x1, y1, wd in ((44, 58, 60, 66, 3.6), (70, 54, 78, 64, 3.2), (86, 80, 98, 86, 3.4), (56, 72, 66, 74, 2.8)):
        stick(sd, x0*S, y0*S, x1*S, y1*S, wd, char=(36, 32, 30), wood=(84, 74, 66))
    # broken ring: 8 places, two empty, two stones kicked out to the lower right
    spots = ring_spots(8, cx, cy, RX, RY, r, skip=(2, 3))
    kicked = {1: (16, 12, 0.9), 4: (24, 10, -0.6)}  # index -> pushed outward/down (px), new spin
    placed = []
    for i, x, y, t in spots:
        rot = t + math.pi/2 + r.uniform(-0.3, 0.3)
        if i in kicked:
            dx, dy, sp = kicked[i]; x += dx*S; y += dy*S; rot += sp
        placed.append((y, x, rot, i))
    placed.sort()
    for y, x, rot, i in placed:
        rx = r.uniform(9.5, 12.5)*S; ry = r.uniform(7, 9)*S
        stone(img, x, y, rx, ry, r.choice(PALETTE), rng, soot=0.34 + r.uniform(-0.08, 0.08), rot=rot, rim=0.55, ash=0.25)
    return img.resize((C, C), Image.LANCZOS)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    imgs = {"Hearth": hearth(), "Windbreak": windbreak(), "ColdCamp": coldcamp()}
    for k, im in imgs.items():
        im.save(OUT + k + ".png")
    print("ok")
