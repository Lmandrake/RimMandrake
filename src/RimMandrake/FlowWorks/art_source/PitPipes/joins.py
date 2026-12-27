"""joins.py: every join of the pipe in one plumbing scene. python3 joins.py [today|new] out.png"""
import os, sys, math
from scene import *
import pipe3d as p3
sys.path[:0] = [p3.MOD + "/Tools", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "Hose")]
import hose_game as hg
import fw_scenes_pipejoins as pj, fw_compositor as fc
MODE, OUT = sys.argv[1], sys.argv[2]; NEW = MODE == "new"
C, Rw, N = 14, 9, 4
G = [[0] * C for _ in range(Rw)]
for z in (1, 2):
    for x in (2, 3, 4): G[Rw - 1 - z][x] = N
b = Board(C, Rw, pit.pit(G, pit.ground("Soil", C, Rw, PX), PX)); T = p3.MOD + "/Textures/"
_put = b.put; b.put = lambda im, x, z: _put(im, x, z + 1)      # the scene is laid out one row up, so the pit shows its near lip
_rot = b.rot; b.rot = lambda im, x, z, a: _rot(im, x, z + 1, a)
def art(path, cx, cz, w, h=None):
    h = h or w; im = Image.open(T + path + ".png").convert("RGBA").resize((round(w * PX), round(h * PX)), Image.LANCZOS); b.put(np.asarray(im).astype(np.float32), cx - w / 2, cz + h / 2)
def flange(x, z, ang):                      # the shipped flange, its face at (x, z), for a machine to its right at ang 0
    im = Image.open(T + "RimMandrake/FlowWorks/Joins/" + LOOK + "/Flange.png").convert("RGBA").resize((PX // 2, PX // 2), Image.LANCZOS); im = im if ang else im.transpose(Image.FLIP_LEFT_RIGHT)
    b.put(np.asarray(im).astype(np.float32), x - (.0 if ang == 0 else .5), z + .25)
def flow(segs):
    pts = []; 
    for sg in segs:
        n = 400
        for i in range(n): pts.append(fc.seg_end(sg, i / (n - 1)))
    P2 = np.array(pts); P3 = np.concatenate([P2, 0 * P2[:, :1]], 1); s = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(P2, axis=0).T))]); T3 = np.gradient(P3, axis=0); T3 /= np.linalg.norm(T3, axis=1, keepdims=True) + 1e-9
    bx = tuple(round(v * PX) / PX for v in (P2[:, 0].min(), P2[:, 1].min() - .1, P2[:, 0].max(), P2[:, 1].max() + .1)); m = p3.sweep(P3, T3, s, np.full(len(s), R), 0 * s, bx); a = p3.down(p3.shade(m, P3, T3, s, 0 * s, s)); b.put(a, bx[0], bx[3])
pipes = [(2, 4), (1, 4), (1, 3), (5, 5), (6, 5), (7, 5), (7, 6), (7, 7), (8, 5), (9, 5), (7, 4), (7, 3), (6, 3), (5, 3), (7, 2), (7, 1), (6, 1), (5, 1), (1, 1), (0, 1), (8, 1), (10, 1), (10, 6), (10, 4), (11, 5), (12, 5)]
extra = {(1, 3): 2, (5, 3): 8, (5, 1): 8, (1, 1): 2, (9, 5): 2, (10, 6): 1 | 4, (10, 4): 1 | 4, (11, 5): 8, (12, 5): 2, (8, 1): 2, (10, 1): 8 | 2}
S = set(pipes)
for x, z in pipes:
    m = extra.get((x, z), 0) | sum(q for q, (dx, dz) in fc.DIRS.items() if (x + dx, z + dz) in S)
    if (x, z) in ((2, 4), (5, 5)): continue
    b.put(tile(m), x, z + 1)
pz = 5.021
flow(pj.s_bend(2, 4.5, 3, pz) + [("L", 3, pz, 3.6, pz)]); flow(pj.s_bend(6, 5.5, 5, pz) + [("L", 5, pz, 4.4, pz)])
# floor run of the pit
if NEW:
    zf = 1.5 - drop_new(N); xw, xe = side(b, 2, 1.5, N, draw=False)[0], side(b, 5, 1.5, N, True, draw=False)[0]
    b.floor(xw, zf, xe, zf, tone(N)); side(b, 2, 1.5, N); side(b, 5, 1.5, N, True)
else:
    today_side_crossing(b, 2, 5, 1.5, N)
# reel feed under the base
RZ = 2.0; SEAT = RZ - .40           # the reel's centre row; the middle of its base plate lies .40 below it
b.straight(11, 1.5, 11.5, 1.5); flow(pj.s_bend(11.5, 1.5, 12.15, SEAT) + [("L", 12.15, SEAT, 12.9, SEAT)])
def under(x, z, w=.16):                     # the shade of a base plate on the pipe that goes in beneath it, its edge at x
    q = np.zeros((PX // 2, round(w * PX), 4), np.float32); yy = np.abs((np.arange(PX // 2) + .5) / PX - .25); q[..., 3] = 235 * np.linspace(0, 1, q.shape[1])[None] ** 1.6 * np.clip((.075 - yy) / .02, 0, 1)[:, None]; b.put(q, x - w, z + .25)
# the laid hose, its sleeves and its two fittings: drawn by Hose/hose_game.py at the widths of the mod's own HoseMath.cs
TIP = (13 - .974, RZ - .227); NOZ = (12.35, 2.86)       # the mouth of Reel_Deployed (ReelIntakeGeometry.cs), and the nozzle's end
hs = hg.Scene(b.a, PX, Rw - 1, mod=p3.MOD, art=os.path.join(hg.HERE, "pieces") if NEW else None)
hs.hose("Scrapper", np.concatenate([hg.bezier([(TIP[0] - .5, TIP[1]), (9.75, TIP[1]), (9.75, NOZ[1]), (NOZ[0] - .3, NOZ[1])])]), True)
b.a = hs.a
def ground(d, x, z): into_ground(b, d, x, z, NEW)
ground("W", 2, 3); ground("E", 4, 3); ground("S", 10, 7); ground("N", 10, 3)
art("RimMandrake/FlowWorks/Tank/" + LOOK + "/RM_LiquidTank", 4, 5, 2)
for d, (x, z) in (((-1, 0), (9, 5)), ): b.straight(10, 5.5, 10.2, 5.5)
art("Things/Building/FlowWorks/Machinery/RM_LiquidPump" if LOOK == "Scrapper" else f"RimMandrake/FlowWorks/Pump/{LOOK}/RM_LiquidPump", 10.5, 5.5, 1)
b.straight(10.5, 5.0, 10.5, 5.10); cap = sp("pump_south") if NEW else None
if NEW:   # the pipe's round end over the pump's south cap, inside its bolted rim
    q = cap; b.put(q, 10.5 - W0, 5.10 + q.shape[0] / PX)
b.straight(13, 5.5, 13.1, 5.5); art("RimMandrake/FlowWorks/Machinery/RM_Outlet", 13.5, 5.5, 1)
off = .103 if NEW else 0; b.straight(9, 1.5, 9.1, 1.5); b.straight(9.9, 1.5, 10, 1.5); art("Things/Building/FlowWorks/Machinery/RM_PipeAdapter_Chemfuel", 9.5, 1.5 + off, 1)
if NEW: flange(9, 1.5, 0); flange(10, 1.5, 180)
under(12.37, SEAT); hs.a = b.a; hs.reel("Scrapper", "Reel_Deployed", 13, RZ)
hs.fitting("Scrapper", "Coupling_Bare", (TIP[0] + .07, TIP[1]), (1, 0), True); hs.fitting("Scrapper", "Nozzle_Bare", NOZ, (1, 0), True); b.a = hs.a
b.image().save(OUT)
