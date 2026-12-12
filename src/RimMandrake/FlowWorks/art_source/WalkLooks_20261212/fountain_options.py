#!/usr/bin/env python3
"""Offline frames of three looks for the fountain's moving water (walk of FlowWorks 0.2.0, 2026-12-12).

Nothing here ships. Each frame is a pure function of (design, option, supply, time), drawn with textured quads and
ribbons that the game can draw: the dry stone, the pool, the falls along the same paths that RM_FountainJetMath uses, and
the same height law for the jet (so it never rises above its maximum head).

    python3 fountain_options.py OUT_DIR      stills (full, half, trickle) and one looping GIF for each option

renders/ (not committed) holds the Codex drawings: the art jobs fwlook_* of the art pipeline, one <job id>.png each.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent
MOD = HERE.parents[1]
TEX = MOD / "Textures" / "RimMandrake" / "FlowWorks" / "Fountain"
sys.path.insert(0, str(MOD / "art_source" / "Fountain"))
import jet  # noqa: E402

S = 3                     # canvas pixels are drawn at 3x
W, H = 256, 384
G = jet.G
LOOP = 4.0                # seconds; every motion repeats in it
GROUND = (122, 98, 72)
MAX_HEAD = 1.5


def strands(seed, rows=256, cols=64):
    """A tile of smooth noise that repeats down the fall: it opens the gaps and ragged edges that move with the water."""
    f = np.fft.rfft2(np.random.default_rng(seed).random((rows, cols)))
    ky = np.abs(np.fft.fftfreq(rows) * rows)[:, None]
    kx = (np.fft.rfftfreq(cols) * cols)[None, :]
    f *= (ky <= 5) & (kx <= 6) & ((ky + kx) > 0)
    n = np.fft.irfft2(f, s=(rows, cols))
    return (n.ravel().argsort().argsort() / n.size).reshape(n.shape)     # 0..1, evenly spread


BREAK = strands(7)


def load(name):
    return Image.open(HERE / "renders" / name).convert("RGBA")


def crop(im, box):
    c = im.crop(box)                                        # the renders carry faint alpha dust: cut it off first
    a = c.getchannel("A").point(lambda v: 0 if v < 40 else v)
    c.putalpha(a)
    return c.crop(a.getbbox())


def elements(kind):
    sheet = load("fwlook_fountain_water_%s.png" % kind)
    w, h = sheet.size
    q = [crop(sheet, (x, y, x + w // 2, y + h // 2)) for y in (0, h // 2) for x in (0, w // 2)]
    fall, column, spill, splash = q
    if kind == "graphic":                                   # its column was drawn with a splash at the foot
        column = column.crop((0, 0, column.width, int(column.height * 0.80)))
        column = column.crop(column.getbbox())
    return dict(fall=fall, column=column, spill=spill, splash=splash)


def arr(im):
    return np.asarray(im, float) / 255.0


def over(dst, src_rgb, src_a):
    a = src_a[..., None]
    dst[..., :3] = src_rgb * a + dst[..., :3] * (1 - a)


def stamp(dst, im, cx, cy, w, h, alpha=1.0):
    """Draw an element centred at canvas point (cx, cy), w x h canvas pixels."""
    W2, H2 = max(1, int(round(w * S))), max(1, int(round(h * S)))
    s = arr(im.resize((W2, H2), Image.LANCZOS))
    x0, y0 = int(round(cx * S - W2 / 2)), int(round(cy * S - H2 / 2))
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(dst.shape[1], x0 + W2), min(dst.shape[0], y0 + H2)
    if xb <= xa or yb <= ya:
        return
    p = s[ya - y0:yb - y0, xa - x0:xb - x0]
    over(dst[ya:yb, xa:xb], p[..., :3], p[..., 3] * alpha)


def ribbon(dst, tex, pts, width, phase, alpha=1.0, fade_top=5.0, tile_aspect=None, broken=False):
    """A textured ribbon along a path that runs down the screen: pts [(x, y)], width(y01) in canvas px, the texture
    scrolled by `phase` tiles."""
    t = arr(tex)
    cut = max(1, int(t.shape[0] * 0.04))
    t = np.concatenate([t[cut:-cut], t[cut:-cut][::-1]], axis=0)        # mirrored: the tile repeats with no seam
    th, tw = t.shape[:2]
    pts = np.asarray(pts, float)
    y0, y1 = pts[0, 1], pts[:, 1].max()
    if y1 - y0 < 1:
        return
    order = np.argsort(pts[:, 1])
    ys, xs = pts[order, 1], pts[order, 0]
    base_w = width(0.0)
    tile = base_w * th / tw if tile_aspect is None else tile_aspect * 2    # canvas px per texture tile
    for Y in range(int(y0 * S), int(math.ceil(y1 * S))):
        y = (Y + 0.5) / S
        if not (0 <= Y < dst.shape[0]) or y < y0 or y > y1:
            continue
        cx = np.interp(y, ys, xs)
        w = width((y - y0) / (y1 - y0))
        X0, X1 = int((cx - w / 2) * S), int(math.ceil((cx + w / 2) * S))
        xa, xb = max(0, X0), min(dst.shape[1], X1)
        if xb <= xa:
            continue
        X = np.arange(xa, xb)
        u = ((X + 0.5) / S - (cx - w / 2)) / w
        v = ((y - y0) / tile - phase) % 1.0
        lo = hi = 0.0
        if broken:                                          # both edges wander, and the wander travels down
            row = BREAK[int(v * (BREAK.shape[0] - 1))]
            lo, hi = 0.20 * row[3], 0.20 * row[40]
        inside = (u >= lo) & (u <= 1 - hi)
        px = t[int(v * (th - 1)), np.clip((u * (tw - 1)).astype(int), 0, tw - 1)]
        a = px[:, 3] * alpha * inside * min(1.0, 0.35 + (y - y0) / max(fade_top, 1e-3))
        a *= np.clip(np.minimum(u - lo, 1 - hi - u) * w / 1.2, 0, 1)      # a 1.2 px soft edge
        if broken:                                          # gaps in the sheet show the stone, and they fall
            gap = BREAK[int(v * (BREAK.shape[0] - 1)), np.clip((u * (BREAK.shape[1] - 1)).astype(int), 0, BREAK.shape[1] - 1)]
            a *= np.clip((gap - 0.20) / 0.24, 0.08, 1)
        over(dst[Y:Y + 1, xa:xb], px[:, :3][None], a[None])       # a slice is a view; an index list is a copy


def path_of(design, st, supply):
    """The stream's screen path and landing point, from the same numbers the game uses."""
    if st.kind == "path":
        p = list(st.path)
        return p
    sp = math.sqrt(max(supply, 0))
    vx, vy, vz = st.v[0] * sp, st.v[1] * sp, st.v[2] * sp
    level = st.z_land
    T = (vz + math.sqrt(max(vz * vz - 2 * G * level, 0))) / G
    K = design.K
    out = []
    for i in range(33):
        tau = T * i / 32
        z = vz * tau - 0.5 * G * tau * tau
        out.append((st.origin[0] + vx * tau, st.origin[1] + vy * tau * K - z))
    return out


def jet_height(st, supply):
    vz = st.v[2] * math.sqrt(max(supply - st.starts_above, 0))
    vz = min(vz, math.sqrt(2 * G * 256 * MAX_HEAD))
    return vz * vz / (2 * G)


class Look:
    def __init__(self, key):
        self.key = key
        self.el = elements("graphic" if key == "C" else "painted")
        surf = load("fwlook_fountain_pool_surface.png")       # the opaque square alone, mirrored so it repeats seamlessly
        box = surf.getchannel("A").point(lambda v: 255 if v > 250 else 0).getbbox()
        surf = surf.crop((box[0] + 6, box[1] + 6, box[2] - 6, box[3] - 6)).resize((95 * S, 95 * S), Image.LANCZOS)
        q = arr(surf)[..., :3]
        half = np.concatenate([q, q[:, ::-1]], axis=1)
        self.pool_surface = np.concatenate([half, half[::-1]], axis=0)

    # the basin surface, masked by the design's pool mask
    def pool(self, dst, design_key, t):
        mask = arr(Image.open(TEX / ("RM_Fountain_%s_pool.png" % design_key)).convert("RGBA").resize((W * S, H * S), Image.LANCZOS))
        a = mask[..., 3]
        if self.key == "B":                                 # today's surface, without its flat panels: tinted ripples
            rgb = mask[..., :3] * np.array([140, 200, 240]) / 255.0
            over(dst, rgb, a * 0.72)
            return
        dx = int(round(8 * S * math.sin(2 * math.pi * t / LOOP)))
        dy = int(round(4 * S * math.sin(4 * math.pi * t / LOOP)))
        side = self.pool_surface.shape[0]
        yy, xx = np.mgrid[0:H * S, 0:W * S]
        rgb = self.pool_surface[(yy + dy) % side, (xx + dx) % side]
        if self.key == "C":
            rgb = rgb * 0.35 + np.array([52, 140, 204]) / 255.0 * 0.65
            over(dst, rgb, a * 0.97)
        else:
            rgb = np.clip(rgb * 1.12 + (mask[..., :1] - 0.55) * 0.18, 0, 1)
            over(dst, rgb, a * 0.92)

    def impact(self, dst, x, y, K, t, offset, size, strength):
        """A splash patch that stays, and two rings that grow from it and fade."""
        sp = self.el["splash"]
        for i in range(2):
            ph = (t + offset + i * 0.5) % 1.0
            w = size * (0.55 + 0.75 * ph)
            stamp(dst, sp, x, y, w, w * K, alpha=strength * (1 - ph) ** 1.2 * (0.55 if self.key == "B" else 0.9))
        if self.key != "B":
            stamp(dst, sp, x, y, size * 0.52, size * 0.52 * K, alpha=0.9 * strength)

    def frame(self, design_key, supply, t):
        d = jet.DESIGNS[design_key]
        dry = Image.open(TEX / ("RM_Fountain_%s_dry.png" % design_key)).convert("RGBA")
        bg = Image.new("RGBA", (W, H), GROUND + (255,))
        bg.alpha_composite(dry)
        if supply <= 0:
            return to_image(arr(bg.resize((W * S, H * S), Image.LANCZOS)))
        jets = [st for st in d.streams if st.kind == "jet"]
        # Leave room for the crest's bob and filtering at every phase of the loop.
        pad_top = max([0] + [math.ceil(jet_height(st, supply) - (st.origin[1] + 2) + 4) for st in jets])
        canvas = Image.new("RGBA", (W, H + pad_top), GROUND + (255,))
        canvas.paste(bg, (0, pad_top))
        frame = arr(canvas.resize((W * S, (H + pad_top) * S), Image.LANCZOS)).copy()
        dst = frame[pad_top * S:]
        self.pool(dst, design_key, t)
        el, K = self.el, d.K
        fw = jet.flow_width(np.float64(supply))
        body = 0.72 if self.key == "B" else 0.96
        falls = [s for s in d.streams if s.kind in ("curtain", "arc", "path")]
        lands = []
        for i, st in enumerate(falls):
            pts = path_of(d, st, supply)
            width = {"curtain": 1.5, "arc": 1.7, "path": 1.15}[st.kind] * st.width * float(fw)
            if self.key == "C":
                width *= 1.18
            if self.key == "B":
                width *= 0.82
            lands.append((pts[-1], width, i))
        for (x, y), width, i in lands:                       # rings under the falls
            self.impact(dst, x, y + 1, K, t, i * 0.31, max(14.0, width * 2.3), min(1.0, 0.4 + supply))
        for i, st in enumerate(falls):
            pts = path_of(d, st, supply)
            width = lands[i][1]
            length = pts[-1][1] - pts[0][1]
            tile = 62.0
            speed_tiles = 3 / LOOP                           # 3 mirrored tiles (124 px each) a loop: about 93 px a second
            ribbon(dst, el["fall"], pts, lambda u, w=width: w * (1.0 - 0.14 * u), t * speed_tiles + i * 0.37, alpha=body, tile_aspect=tile, broken=self.key != "B")
        if self.key != "B":
            for (x, y), width, i in lands:                   # the foot of each fall, in front of it
                wob = 1.0 + 0.10 * math.sin(2 * math.pi * (t * 3 + i * 0.3))
                sp = el["spill"]
                foot = sp.crop((0, int(sp.height * 0.74), sp.width, sp.height))
                fw2 = width * 1.75 * wob
                stamp(dst, foot, x, y - 0.5, fw2, fw2 * foot.height / foot.width, alpha=0.95)
        for i, st in enumerate(falls):                       # a cascade breaks into foam on each stone step
            if st.kind == "path" and self.key != "B":
                for j, (sx, sy) in enumerate(st.path[1:-1]):
                    if j % 2 == 0:
                        continue
                    sp = el["spill"]
                    foot = sp.crop((0, int(sp.height * 0.74), sp.width, sp.height))
                    fw2 = lands[i][1] * 1.55 * (1.0 + 0.10 * math.sin(2 * math.pi * (t * 3 + j * 0.37)))
                    stamp(dst, foot, sx, sy, fw2, fw2 * foot.height / foot.width, alpha=0.92)
        # the spill over the front notch: a broad curtain, as wide at its foot as at its lip
        for st in d.streams:
            if st.kind != "spill":
                continue
            sp = el["spill"]
            width = st.width * (1.45 if design_key == "A" else 1.15) * (0.66 + 0.34 * min(supply, 1.0))
            top, bottom = st.origin[1] - 1, st.origin[1] - st.z_land + 6
            lip_h = int(sp.height * 0.10)
            foot_y = int(sp.height * 0.72)
            curtain = sp.crop((int(sp.width * 0.14), lip_h, int(sp.width * 0.86), foot_y))
            ribbon(dst, curtain, [(st.origin[0], top), (st.origin[0], bottom - 6)], lambda u, w=width: w * (1.0 + 0.06 * u),
                   t * (2 / LOOP), alpha=body, fade_top=2.0, tile_aspect=40.0, broken=self.key != "B")
            stamp(dst, sp.crop((0, 0, sp.width, lip_h)), st.origin[0], top + 1.5, width * 1.08, 5.0, alpha=0.9)
            foot = sp.crop((0, int(sp.height * 0.70), sp.width, sp.height))
            wob = 1.0 + 0.07 * math.sin(2 * math.pi * t * 3)
            stamp(dst, foot, st.origin[0], bottom - 4, width * 1.5 * wob, 13.0, alpha=0.75 if self.key == "B" else 0.96)
        # the jet, or the spring's dome
        for st in jets:
            h = jet_height(st, supply)
            x, y = st.origin[0], st.origin[1] + 2 + pad_top
            self.impact(frame, x, y, K, t, 0.6, 26.0, min(1.0, 0.3 + supply))
            w = max(7.0, st.width * 1.9 * float(fw))
            if self.key == "C":
                w *= 1.2
            col = el["column"]
            cap_h = int(col.width * 0.9)
            cap, shaft = col.crop((0, 0, col.width, cap_h)), col.crop((0, cap_h, col.width, col.height))
            bob = 1.0 * math.sin(2 * math.pi * t * 2.0 / 1.0)
            top = y - h - (bob if h > 6 else 0)
            cap_len = w * cap_h / col.width
            if h > cap_len:
                ribbon(frame, shaft.transpose(Image.FLIP_TOP_BOTTOM), [(x, top + cap_len - 1), (x, y)], lambda u, w=w: w * (0.82 + 0.18 * u),
                       -t * (2 / LOOP), alpha=body, fade_top=0.1, tile_aspect=48.0)
                stamp(frame, cap, x, top + cap_len / 2, w * 0.98, cap_len, alpha=body)
            else:                                           # a trickle: a short bubbling spout
                stamp(frame, cap, x, y - max(h, 4) / 2, w * 1.2, max(h, 4) + 2, alpha=body)
            if self.key != "B" and h > 20:                   # a few drops falling back from the crest
                for i in range(3):
                    ph = (t * 2 + i / 3) % 1.0
                    side = -1 if i % 2 else 1
                    dxp = side * (w * 0.45 + 9 * ph)
                    dyp = top + 3 + h * ph * ph
                    stamp(frame, el["splash"], x + dxp, dyp, 3.2, 4.6, alpha=0.85 * (1 - ph))
        if d.spring:
            cx, cy, rr = d.spring
            hgt = 10 * min(supply, 1.6)
            self.impact(dst, cx, cy + 3, K, t, 0.2, rr * 2.4, min(1.0, 0.4 + supply))
            stamp(dst, el["column"].crop((0, 0, el["column"].width, int(el["column"].width * 0.9))), cx, cy - hgt / 2 + 2 + math.sin(2 * math.pi * t * 2),
                  rr * 1.3, hgt + 4, alpha=body)
        return to_image(frame)


def to_image(dst):
    return Image.fromarray((np.clip(dst[..., :3], 0, 1) * 255).astype(np.uint8), "RGB")


# Round two changes the preview only. Coordinates are measured on the dry stone picture,
# not inferred from the old streams: their lip centres missed the actual notches.
ROUND_TWO_BOUNDS = (-24, -180, 420, 380)
ROUND_TWO_PX_PER_CELL = 256 * S
ROUND_TWO_CASES = (("trickle", .10, 0), ("half", .45, 0), ("full", 1., 0),
                   ("very_high", 4., 0), ("wind", 1., .75), ("strong_wind", 1., 2.))


# These polygons follow the three carved channels, not the two raised merlons between them.
# The C receiving shelves start below the previous boulder's front foot: 126,164,206,255.
_RT_CHANNELS = {
 "A": [([(96,102),(91.5,114)],13), ([(129,105),(129,123)],18),
       ([(163,102),(167,114)],14), ([(128,281),(128,304)],43)],
 "B": [([(128,279),(129,299),(129,334)],55)],
 "C": [([(129,96),(129,113)],14), ([(131,125),(131,145)],16),
       ([(133,163),(133,187)],18), ([(134,205),(134,233)],18),
       ([(128,287),(128,328)],49)]}


# Perspective-sloped floors: left outer lip rises to screen left; right mirrors its slope.
# These are floor polygons, so the raised neighbouring merlons are never included.
_RT_SLOT_POLYGONS = (
    ((91,100),(102,105),(98,117),(85,111),(85,105)),
    ((155,105),(166,100),(173,105),(174,111),(160,117)),
)


def round_two_slot_mask(design_key):
    """Native-pixel mask of the measured angled outer channel floors."""
    mask=Image.new("L",(W,H));d=ImageDraw.Draw(mask)
    if design_key=="A":
        for polygon in _RT_SLOT_POLYGONS:d.polygon(polygon,fill=255)
    return np.asarray(mask,float)/255.


def round_two_pool_mask(design_key):
    source=Image.open(TEX/("RM_Fountain_%s_pool.png"%design_key)).convert("RGBA")
    mask=source.getchannel("A")
    d=ImageDraw.Draw(mask)
    if design_key=="A":
        d.rectangle((0,0,W,135),fill=0)
        d.ellipse((83,68,173,109),fill=255)
    if design_key=="C":
        d.ellipse((116,84,143,101),fill=255)
    # Mask only the floors of the actual slots. Wider horizontal ellipses painted stone faces.
    return np.asarray(mask,float)/255.


def round_two_source_mask(design_key):
    im=Image.new("L",(W,H)); d=ImageDraw.Draw(im)
    if design_key=="B":
        d.ellipse((121,44,134,50),fill=255)
        d.ellipse((81,79,87,91),fill=255)
        d.ellipse((169,79,175,91),fill=255)
    return np.asarray(im,float)/255.


def _rt_arc(origin,velocity,fall,wind,steps=100,force=70):
    vx,vz=velocity
    age=(vz+math.sqrt(vz*vz+2*G*fall))/G
    ts=np.linspace(0,age,steps)
    return [(origin[0]+vx*t+force*wind*t*t,origin[1]-vz*t+.5*G*t*t) for t in ts]


def round_two_geometry(design_key,supply,wind=0.):
    if design_key not in "ABC" or supply<0 or not math.isfinite(supply) or not math.isfinite(wind):
        raise ValueError("finite nonnegative supply and a fountain design are required")
    out=dict(falls=[],jets=[],spills=[],channels=[])
    if supply==0:return out
    def stream(points,width,landing="water",**extra):
        return dict(points=points,width=width,landing=landing,**extra)
    out["channels"]=[stream(points,width,"stone") for points,width in _RT_CHANNELS[design_key]]
    if design_key=="A":
        out["channels"][0]["polygon"]=_RT_SLOT_POLYGONS[0]
        out["channels"][2]["polygon"]=_RT_SLOT_POLYGONS[1]
        for index,(start,end,width) in enumerate([((91.5,114),(88,222),13),((129,123),(129,250),18),((167,114),(171,222),14)]):
            pts=_rt_arc(start,((end[0]-start[0])/math.sqrt(2*(end[1]-start[1])/G),0),end[1]-start[1],wind)
            flow=stream(pts,width)
            if index==0:flow["mouth"]=((85,111),(98,117))
            if index==2:flow["mouth"]=((160,117),(174,111))
            out["falls"].append(flow)
    elif design_key=="B":
        for origin,sign in (((84,84),-1),((172,84),1)):
            pts=_rt_arc(origin,(sign*42*min(math.sqrt(supply),1.15),22),142,wind*.45)
            out["falls"].append(stream(pts,10))
    else:
        for start,end,width in [((129,113),(130,126),14),((131,145),(131,164),16),
                                ((133,187),(132,206),18),((134,233),(134,255),18)]:
            # The short waterfalls strike the next horizontal shelf; channel floors carry the rest.
            pts=[(start[0]+(end[0]-start[0])*u,start[1]+(end[1]-start[1])*u) for u in np.linspace(0,1,20)]
            out["falls"].append(stream(pts,width))
    if design_key in "AB":
        origin=(128,83) if design_key=="A" else (127,47)
        vz=(362 if design_key=="A" else 273)*math.sqrt(supply)
        vz=min(vz,math.sqrt(2*G*256*MAX_HEAD))
        if design_key=="A":
            pts=_rt_arc(origin,(0,vz),0,wind)
            landing="bowl"
            if abs(pts[-1][0]-origin[0])>34:
                pts=_rt_arc(origin,(0,vz),340-origin[1],wind);landing="ground"
            out["jets"].append(stream(pts,10+min(supply,4)*2,landing))
            if supply>1:
                # Falling aerated fans, rather than a solitary rigid needle, reveal excess pressure.
                for sign in (-1,1):
                    out["jets"].append(stream(_rt_arc(origin,(sign*22,vz*.94),0,0),9,"bowl",spray=True))
        elif supply>=.4:
            # Returning jets clear the cap and pillar shoulders and land in the lower basin.
            for sign in ((-1,1) if wind==0 else ((1,) if wind>0 else (-1,))):
                vx=sign*58/max(math.sqrt(supply),.35)
                pts=_rt_arc(origin,(vx,vz),180,wind*.55)
                landing="water"
                if not 37<pts[-1][0]<219:
                    pts=_rt_arc(origin,(vx,vz),293,wind*.55);landing="ground"
                out["jets"].append(stream(pts,9+min(supply,4)*1.6,landing))
    # Water remains guided until the outermost stone lip. Only then can the gale move it sideways.
    x,y,width={"A":(128,304,43),"B":(129,334,55),"C":(128,328,49)}[design_key]
    out["spills"].append(stream(_rt_arc((x,y),(0,0),348-y,wind,force=1200),width,"ground"))
    return out


class RoundTwoLook:
    """A translucent water drawing; all cases share one padded coordinate frame and one scale."""
    def __init__(self):
        self.dry={k:Image.open(TEX/("RM_Fountain_%s_dry.png"%k)).convert("RGBA") for k in "ABC"}
        self.mask={k:round_two_pool_mask(k) for k in "ABC"}
        l,t,r,b=ROUND_TWO_BOUNDS
        self.size=((r-l)*S,(b-t)*S)
        self.xx,self.yy=np.meshgrid(np.arange(self.size[0])/S+l,np.arange(self.size[1])/S+t)

    def _point(self,p):
        return ((p[0]-ROUND_TWO_BOUNDS[0])*S,(p[1]-ROUND_TWO_BOUNDS[1])*S)

    def _water(self, dst, mask, t, strength=1):
        box=mask.getbbox()
        if box is None:
            return
        x0,y0,x1,y1=box
        a=np.asarray(mask.crop(box),dtype=np.float32)/255.
        xx,yy=self.xx[y0:y1,x0:x1],self.yy[y0:y1,x0:x1]
        # Thin flowing streaks, with a continuous translucent body all the way to both edges.
        phase=(yy*.22 - t*2*math.pi*3 + np.sin(xx*1.6)*.55)
        streak=(.5+.5*np.sin(xx*2.8+np.sin(phase)))**10
        shine=(.5+.5*np.sin(phase))**10
        rgb=np.stack([.42+.38*streak, .70+.25*streak, .83+.17*streak],axis=-1)
        over(dst[y0:y1,x0:x1],rgb,a*(.30+.20*streak+.10*shine)*strength)

    def _pool(self,dst,mask,design_key,t):
        box=mask.getbbox()
        if not box:
            return
        x0,y0,x1,y1=box
        xx,yy=self.xx[y0:y1,x0:x1],self.yy[y0:y1,x0:x1]
        cx,cy,rx,ry=jet.DESIGNS[design_key].water
        radial=np.sqrt(((xx-cx)/rx)**2+((yy-cy)/ry)**2)
        if design_key=="A":
            radial=np.where(yy<132,np.sqrt(((xx-128)/45)**2+((yy-86)/21)**2),radial)
        if design_key=="C":
            radial=np.where(yy<105,np.sqrt(((xx-130)/14)**2+((yy-93)/8)**2),radial)
        rings=(.5+.5*np.cos(radial*31-t*math.pi*2))**16
        caustic=(.5+.5*np.sin(xx*.16+np.sin(yy*.13)+t*(2*math.pi/3))*np.sin(yy*.24+np.cos(xx*.09)))**10
        light=.4*rings+.3*caustic
        rgb=np.stack([.29+light,.56+light*.75,.68+light*.65],axis=-1)
        a=np.asarray(mask.crop(box),dtype=np.float32)/255.*(.45+.13*rings)
        over(dst[y0:y1,x0:x1],rgb,a)

    def _flow(self,dst,flow,t,supply,jet=False):
        im=Image.new("L",self.size)
        d=ImageDraw.Draw(im)
        pts=flow["points"]
        if "polygon" in flow:
            d.polygon([self._point(p) for p in flow["polygon"]],fill=255)
            self._water(dst,im,t,.35+.65*min(1,supply))
            return
        n=len(pts)
        pp=np.asarray(pts,float)
        tangent=np.gradient(pp,axis=0)
        norm=np.maximum(np.linalg.norm(tangent,axis=1),1e-9)
        normal=np.stack([-tangent[:,1]/norm,tangent[:,0]/norm],axis=1)
        if not jet:
            # A water sheet retains the horizontal lip cross-section; rotating that width into
            # the wind path's normal made a huge cloth-like band at nearly horizontal velocity.
            normal=np.tile([1.,0.],(n,1))
        u=np.linspace(0,1,n)
        if "mouth" in flow:
            a,b=flow["mouth"]
            normal[:,1]=(b[1]-a[1])/(b[0]-a[0])*(1-u)**2
        rate=.22+.78*min(supply,1.)
        if supply>1:rate=1+.14*min(supply-1,3)
        guided=flow["landing"]=="stone"
        taper=(.60+.40*np.abs(2*u-1)) if jet else 1-.03*u
        if guided:taper=np.ones_like(u)
        else:taper*=1+(rate-1)*np.minimum(u*4,1)
        half=flow["width"]*.5*taper[:,None]
        if jet:
            for i,(p,q) in enumerate(zip(pp,pp[1:])):
                w=flow["width"]*taper[i]*S
                d.line((self._point(p),self._point(q)),fill=255,width=max(1,round(w)))
                x,y=self._point(q)
                d.ellipse((x-w/2,y-w/2,x+w/2,y+w/2),fill=255)
        else:
            edge_a=pp+normal*half;edge_b=pp-normal*half
            d.polygon([self._point(p) for p in np.concatenate([edge_a,edge_b[::-1]])],fill=255)
        self._water(dst,im,t,.35+.65*min(1,supply))

    def _impact(self,dst,point,width,t,salt,ground=False,strength=1):
        im=Image.new("RGBA",self.size)
        d=ImageDraw.Draw(im)
        x,y=self._point(point)
        width=min(50,width)*S
        if ground:
            d.ellipse((x-width*.6,y-width*.18,x+width*.6,y+width*.18),fill=(42,96,115,80))
        for i in range(2):
            ph=(t+i*.5+salt*.13)%1
            w=width*(.5+.85*ph)
            d.ellipse((x-w/2,y-w*.14,x+w/2,y+w*.14),outline=(206,235,240,round(110*(1-ph))),width=max(1,round(S*.65)))
        # A narrow aerated contact patch only where water meets stone, pool or ground.
        for i in range(13):
            dx=math.sin(i*17.11+salt)*width*.29
            dy=math.cos(i*9.3+salt)*S*1.3
            radius=S*(.3+.7*(.5+.5*math.sin(i*5.13+t*2*math.pi)))
            d.ellipse((x+dx-radius,y+dy-radius,x+dx+radius,y+dy+radius),fill=(226,247,250,115 if ground else 190))
        box=im.getbbox()
        if box:
            x0,y0,x1,y1=box
            p=arr(im.crop(box))
            over(dst[y0:y1,x0:x1],p[...,:3],p[...,3]*strength)

    def _spray(self,dst,flow,t,supply):
        pts=flow["points"]
        crest=min(pts,key=lambda p:p[1])
        im=Image.new("RGBA",self.size);d=ImageDraw.Draw(im)
        count=10 if supply<=1 else 28
        for i in range(count):
            age=(t+i/count)%1
            side=-1 if i%2 else 1
            x=crest[0]+side*(3+age*(7+2*min(supply,4)))
            y=crest[1]+2+age*age*(14+8*min(supply,4))
            px,py=self._point((x,y));rx=S*(.45+.18*min(supply,4));ry=rx*(1.4+age)
            d.ellipse((px-rx,py-ry,px+rx,py+ry),fill=(188,224,239,round(165*(1-age))))
        box=im.getbbox()
        if box:
            x0,y0,x1,y1=box;p=arr(im.crop(box));over(dst[y0:y1,x0:x1],p[...,:3],p[...,3])

    def _cairn_boil(self,dst,supply,t):
        """An open well under excess pressure heaves a broad aerated mound, without a nozzle stalk."""
        excess=min(1.,max(0.,(supply-1)/3))
        if excess<=0:return
        # The base occupies the full open well. The profile narrows upwards, rather than
        # widening into a cap perched on a thin shaft. The froth lifts clear of the stone rim.
        profile=[(116,96),(115,82),(118,61),(123,49),(130,43),(137,49),(143,63),(145,82),(143,96)]
        profile=[(x,96+(y-96)*excess) for x,y in profile]
        mask=Image.new("L",self.size);d=ImageDraw.Draw(mask)
        d.polygon([self._point(p) for p in profile],fill=255)
        self._water(dst,mask,t,1.7)
        foam=Image.new("RGBA",self.size);fd=ImageDraw.Draw(foam)
        rng=np.random.default_rng(31)
        for i in range(110):
            x=float(rng.uniform(115,145));y=float(rng.uniform(43,96))
            y=96+(y-96)*excess
            px,py=self._point((x,y))
            if not mask.getpixel((round(px),round(py))):continue
            radius=S*(.7+float(rng.random())*.8)
            # Fine foam rises and settles over the mound; no opaque outline or solid mushroom cap.
            py+=S*excess*math.sin(t*2*math.pi+i)*1.1
            fd.ellipse((px-radius,py-radius*.75,px+radius,py+radius*.75),fill=(228,247,250,165))
        box=foam.getbbox()
        if box:
            x0,y0,x1,y1=box;p=arr(foam.crop(box));over(dst[y0:y1,x0:x1],p[...,:3],p[...,3])

    def frame(self,design_key,supply,t,wind=0.):
        l,top,r,b=ROUND_TWO_BOUNDS
        base=Image.new("RGBA",self.size,GROUND+(255,))
        base.alpha_composite(self.dry[design_key].resize((W*S,H*S),Image.LANCZOS),(-l*S,-top*S))
        dst=arr(base).copy()
        if supply <= 0:
            return to_image(dst)
        mask=Image.fromarray((self.mask[design_key]*255).astype(np.uint8)).resize((W*S,H*S),Image.LANCZOS)
        full=Image.new("L",self.size)
        full.paste(mask,(-l*S,-top*S))
        self._pool(dst,full,design_key,t)
        g=round_two_geometry(design_key,supply,wind)
        source=Image.fromarray((round_two_source_mask(design_key)*255).astype(np.uint8)).resize((W*S,H*S),Image.LANCZOS)
        source_full=Image.new("L",self.size);source_full.paste(source,(-l*S,-top*S))
        self._water(dst,source_full,t,1.5)
        # Guided channel films are drawn before the falls. They never drift across the notch walls.
        for flow in g["channels"]:
            self._flow(dst,flow,t,supply)
        for i,flow in enumerate(g["falls"]+g["jets"]+g["spills"]):
            strength=.25+.75*min(supply,1)+(min(supply,4)-1)*.20 if supply>=1 else .18+.82*supply
            self._impact(dst,flow["points"][-1],flow["width"]*(1.3 if supply<=1 else 1.8),t,i,flow["landing"]=="ground",strength)
        for flow in g["falls"]+g["spills"]:
            self._flow(dst,flow,t,supply)
        for flow in g["jets"]:
            self._flow(dst,flow,t,supply,True)
            self._spray(dst,flow,t,supply)
        if design_key=="C" and supply>1:
            self._cairn_boil(dst,supply,t)
            self._impact(dst,(129,96),32,t,17,False,1.8)
            for i,point in enumerate(((130,126),(131,164),(132,206),(134,255))):
                self._impact(dst,point,22,t,i,False,1.7)
        return to_image(dst)


def round_two_main(out):
    import json
    out=Path(out)
    out.mkdir(parents=True,exist_ok=True)
    look=RoundTwoLook()
    for design in "ABC":
        for label,supply,wind in ROUND_TWO_CASES:
            look.frame(design,supply,.35,wind).save(out/("fountain_R2_design%s_%s.png"%(design,label)))
        # GIFs are intentionally derived from the same function as the still being judged.
        for label,supply,wind in (("full",1,0),("strong_wind",1,2),("very_high",4,0)):
            frames=[look.frame(design,supply,i/8,wind).resize((666,840),Image.LANCZOS) for i in range(24)]
            frames[0].save(out/("fountain_R2_design%s_%s.gif"%(design,label)),save_all=True,append_images=frames[1:],duration=125,loop=0)
        print("round two design",design,"done",flush=True)
    round_two_rim_proof(look).save(out/"fountain_R2_rim_geometry.png")
    (out/"fountain_R2_scale.json").write_text(json.dumps(dict(bounds=ROUND_TWO_BOUNDS,pixels_per_cell=ROUND_TWO_PX_PER_CELL,
                  dry_texture_cells=[1,1.5],notes="All cases share these original canvas bounds. No frame is fitted back into a fixed 1 x 1.5 quad."),indent=2)+"\n")
    return 0


def round_two_rim_proof(look):
    """Dry and running upper rim at the same crop and scale; raised stones remain visible."""
    box = (70, 52, 190, 132)
    dry = Image.new("RGBA", (W, H), GROUND+(255,))
    dry.alpha_composite(look.dry["A"])
    l, top, _, _ = ROUND_TWO_BOUNDS
    wet_box = tuple(round((v-(l if i%2 == 0 else top))*S) for i,v in enumerate(box))
    panels = (dry.crop(box).convert("RGB"), look.frame("A",1,.35).crop(wet_box))
    result = Image.new("RGB", (1232, 444), (38,32,27))
    d = ImageDraw.Draw(result)
    for i, (label, im) in enumerate(zip(("Dry carved rim", "Same rim, full ribbon flow"), panels)):
        d.text((16+i*608,10),label,fill=(255,225,150))
        result.paste(im.resize((600,400),Image.Resampling.LANCZOS),(16+i*608,32))
    return result


def main(argv):
    out = Path(argv[0]) if argv else Path(".")
    if "--round-two" in argv:
        return round_two_main(out)
    out.mkdir(parents=True, exist_ok=True)
    for key in ("A", "B", "C"):
        look = Look(key)
        for design in "ABC":
            look.frame(design, 1.0, 0.35).save(out / ("fountain_%s_design%s_full.png" % (key, design)))
        for label, supply in (("half", 0.45), ("trickle", 0.10)):
            look.frame("A", supply, 0.35).save(out / ("fountain_%s_designA_%s.png" % (key, label)))
        frames = [look.frame("A", 1.0, i / 12.0).resize((512, 768), Image.LANCZOS) for i in range(48)]
        frames[0].save(out / ("fountain_%s_moving.gif" % key), save_all=True, append_images=frames[1:], duration=83, loop=0)
        print("option", key, "done")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
