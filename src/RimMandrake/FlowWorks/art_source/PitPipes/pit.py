"""pit.py: a pit as FlowWorks draws it (model/pitedges.py's plan, the relief law's tones), on a real vanilla ground."""
import sys, os, math
import numpy as np
from PIL import Image, ImageFilter, ImageDraw
from pipe3d import MOD
sys.path.insert(0, MOD + "/model")
import pitedges as M, pitedges_render as PR
VT = "/mnt/d/RimTest/data/vanilla17/bundle_textures/ludeon.rimworld.core/textures/Terrain/Surfaces/"
def ground(name, cols, rows, px, tint=(1, 1, 1), cells=None, bright=1.0):
    t = Image.open(VT + name + ".png").convert("RGB"); cells = cells or 8
    k = cells * px; t = t.resize((k, k), Image.LANCZOS); o = Image.new("RGB", (cols * px, rows * px))
    for x in range(0, cols * px, k):
        for y in range(0, rows * px, k): o.paste(t, (x, y))
    return np.asarray(o).astype(np.float32) * np.array(tint, np.float32) * bright
def pit(grid, g, px):
    old = PR.GROUND; PR.GROUND = (180, 180, 180); r = np.asarray(PR.render(grid, M.plan_new, px)).astype(np.float32); PR.GROUND = old
    k = r.mean(2, keepdims=True) / 180
    # the faces darken to the foot, and the sun of the north-west leaves a soft shade at the foot of the north and west walls
    return np.clip(g * k, 0, 255)
def over(base, spr, x, y, tint=None):
    """spr RGBA float, top-left at (x, y) px"""
    h, w = spr.shape[:2]; X0, Y0 = max(0, x), max(0, y); X1, Y1 = min(base.shape[1], x + w), min(base.shape[0], y + h)
    if X0 >= X1 or Y0 >= Y1: return
    s = spr[Y0 - y:Y1 - y, X0 - x:X1 - x]; a = s[..., 3:] / 255; c = s[..., :3]
    base[Y0:Y1, X0:X1] = base[Y0:Y1, X0:X1] * (1 - a) + c * a
