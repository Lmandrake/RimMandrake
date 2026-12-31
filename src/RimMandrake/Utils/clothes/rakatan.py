#!/usr/bin/env python3
"""rakatan.py: the headgear, the dress and the hair of the Rakatan, whose skull is a cone that leans back, with the eyes on stalks at both sides.

    rakatan.py plans OUT.png [<piece>...]        the flat plans on the wearer
    rakatan.py file <piece>... [--priority 15]   the guide sheets and orders, into the art queue
    rakatan.py state [<piece>...]                which paintings are here
    rakatan.py fit <piece>... [--plans]          the paintings as worn pictures and as they lie on the ground, into --out; --plans: the flat plans instead, to try them
    rakatan.py worn OUT.png [<piece>...]         the fitted pictures on the wearer: +-joined pieces are worn together
    rakatan.py install <piece>...                through the art ledger into the mods Garments and StarWarsRaces

Nothing that is painted for a round head sits on this one, so each piece is drawn here to the measure of the head and body that the game shows.
The measure is the picture that the game shows, 512 wide and 640 high: a hat lies one to one on its upper 512 rows; a garment of the body hangs UP rows
lower, and the game draws the lean body and all on it WIDE times as wide (HeadShape.bodyFront and bodySide in RSW_HeadShapes.xml), from the side AHEAD
columns further back, because the head stands forward of the body (headOffset of the body type Thin).
"""
from __future__ import annotations
import argparse, io, json, sys
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as N
sys.path.insert(0, str(Path(__file__).parent))
import orders
from orders import HAND, HARD, QUEUE, VIEWS, WORK

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[2]
RACES = SRC / "RimStarWars/StarWarsRaces/Textures/RimMandrakeSW"
MOD = SRC / "RimStarWars/Garments/Textures"
ITEM = "RIMMANDRAKE_FIT_HATS_HAIR_CLOAK_AND_CROWN_THE_RAKATAN"
W, H, Z = 512, 640, 2
UP, WIDE, AHEAD = 116, dict(south=1.35, east=1.3, north=1.35), dict(south=0, east=31, north=0)
SKIN = (176, 136, 82)
PLATE, BLACK, BRONZE, BRIGHT, GOLD, RED, BLOOD, LEATHER, HIDE, STEEL, SILVER, TROUSER = (74, 72, 78), (44, 42, 48), (150, 108, 58), (196, 152, 84), (206, 164, 82), (150, 34, 32), (92, 26, 32), (112, 74, 46), (148, 112, 76), (128, 130, 136), (196, 200, 206), (120, 30, 30)
YELLOW, BLUE, LAMP, GEM, HAIR, INDIGO = (255, 214, 92), (120, 206, 255), (255, 70, 48), (18, 34, 32), (204, 200, 196), (52, 52, 78)


def _head(v): return Image.open(RACES / f"OR/Things/Pawn/Humanlike/Heads/Rakatan/Normal_{v}.png").convert("RGBA").resize((512, 512), Image.LANCZOS)


def on_body(im, v):
    """A picture of the body canvas (512 x 512) where the game shows it."""
    out = Image.new("RGBA", (W, H)); w = round(512 * WIDE[v]); im = im.resize((w, 512), Image.LANCZOS)
    big = Image.new("RGBA", (W + 400, H)); big.paste(im, (200 + 256 - w // 2 - AHEAD[v], UP)); out.paste(big.crop((200, 0, 200 + W, H))); return out


def off_body(p, v):
    """The way back, for a premultiplied picture in the measure of the game: to the canvas of the body."""
    y, x = np.mgrid[0:512, 0:512].astype(float)
    return np.dstack([N.map_coordinates(p[..., k], (y + UP, 256 + (x - 256) * WIDE[v] - AHEAD[v]), order=1, mode="constant") for k in range(p.shape[2])])


@lru_cache(None)
def masks(v):
    """The head, its skull without the stalks, the stalks, the trunk and the trunk in a shirt."""
    head = np.zeros((H, W), bool); head[:512] = np.asarray(_head(v))[..., 3] > 128
    y, x = np.mgrid[0:H, 0:W]
    if v == "east": stalk = head & (((x - 344) / 27) ** 2 + ((y - 279) / 27) ** 2 < 1.12) | head & (x > 296) & (y > 250) & (y < 292)
    else: stalk = head & (y > 238) & (y < 306) & (np.abs(x - 256) > 60)
    bare = np.asarray(on_body(Image.open(RACES / f"SWX/Pawn/BodyType/Gaunt_{v}.png").convert("RGBA").resize((512, 512)), v))[..., 3] > 90
    shirt = np.asarray(on_body(Image.open(HERE / "people/bodies" / f"Thin_{v}.png").convert("RGBA").resize((512, 512)), v))[..., 3] > 90
    return dict(head=head, skull=N.binary_opening(head & ~stalk, iterations=2) if v != "east" else head & ~stalk, stalk=stalk, bare=bare, trunk=bare | shirt)


def grown(m, n): return N.distance_transform_edt(~m) <= n if n >= 0 else N.distance_transform_edt(m) > -n


class Plan:
    """Flat colours in the measure of the game's view; x and y in its points."""
    def __init__(self, v):
        self.v, self.im = v, Image.new("RGBA", (W * Z, H * Z)); self.d = ImageDraw.Draw(self.im); self.m = masks(v); self.y, self.x = np.mgrid[0:H, 0:W]

    def pts(self, p): return [(a * Z, b * Z) for a, b in p]
    def poly(self, c, *p): self.d.polygon(self.pts(p), fill=c); return self
    def both(self, c, *p): self.poly(c, *p); return self.poly(c, *[(512 - a, b) for a, b in p])

    def line(self, c, w, *p):
        self.d.line(self.pts(p), fill=c, width=round(w * Z), joint="curve")
        for a, b in self.pts(p): self.d.ellipse((a - w * Z / 2, b - w * Z / 2, a + w * Z / 2, b + w * Z / 2), fill=c)
        return self

    def lines(self, c, w, *p): self.line(c, w, *p); return self.line(c, w, *[(512 - a, b) for a, b in p])
    def disc(self, c, x, y, w, h=None): h = h or w; self.d.ellipse(((x - w / 2) * Z, (y - h / 2) * Z, (x + w / 2) * Z, (y + h / 2) * Z), fill=c); return self
    def discs(self, c, x, y, w, h=None): self.disc(c, x, y, w, h); return self.disc(c, 512 - x, y, w, h)

    def _big(self, mask):
        soft = N.gaussian_filter(mask.astype(np.float32), 1.5) > .5
        return Image.fromarray(soft.astype(np.uint8) * 255).resize((W * Z, H * Z), Image.BILINEAR).point(lambda a: 255 if a > 127 else 0)

    def fill(self, c, mask): self.im.paste(Image.new("RGBA", self.im.size, tuple(c) + (255,)), (0, 0), self._big(mask)); self.d = ImageDraw.Draw(self.im); return self

    def cut(self, mask):
        a = np.asarray(self.im).copy(); a[np.asarray(self._big(mask)) > 0] = 0; self.im = Image.fromarray(a, "RGBA"); self.d = ImageDraw.Draw(self.im); return self

    def keep(self, mask): return self.cut(~mask)
    def paint(self, c, mask): return self.fill(c, mask & (np.asarray(self.im.resize((W, H)))[..., 3] > 127))          # only where there is something already
    def within(self, *p): im = Image.new("L", (W, H)); ImageDraw.Draw(im).polygon(p, fill=255); return np.asarray(im) > 0
    def done(self): return self.im.resize((W, H), Image.LANCZOS)


# ---- for the head: a skull mask that is grown fits by itself ---------------------------------------------------------------------------------

def circlet(p, v):
    k = grown(p.m["skull"], 4); y, x = p.y, p.x
    if v == "east":
        mid = 212 - .19 * (x - 142)
        p.fill(BRONZE, k & (np.abs(y - mid) < 15)).paint(BLACK, np.abs(y - mid) < 7)
        for c, w, h in ((BRONZE, 15, 30), (GEM, 7, 19)): p.poly(c, *[(279 + (w * np.cos(t)) * .87 + (h * np.sin(t)) * .5, 188 - (w * np.cos(t)) * .5 + (h * np.sin(t)) * .87) for t in np.linspace(0, 2 * np.pi, 40)])
    else:
        bow = (190 if v == "south" else 214) + (.0016 if v == "south" else -.0016) * (x - 256) ** 2
        p.fill(BRONZE, k & (np.abs(y - bow) < 15)).paint(BLACK, np.abs(y - bow) < 7)
        if v == "south": p.poly(BRONZE, (212, 176), (300, 176), (292, 206), (220, 206)).disc(BRONZE, 256, 191, 58, 68).disc(GEM, 256, 191, 34, 44)
        else: p.poly(BRONZE, (238, 200), (274, 200), (274, 228), (238, 228)).poly(BLACK, (246, 207), (266, 207), (266, 221), (246, 221))


def _hood_front(p, grow, brow, low, half=44):
    """The skull with the face and the stalks free; the cheeks stay covered down to `low`."""
    y, x = p.y, p.x; t = np.clip((y - brow) / 70., 0, 1); face = (y > brow) & (np.abs(x - 256) < half * np.sqrt(np.clip(1 - (1 - t) ** 2, 0, 1)))
    return grown(p.m["skull"], grow) & ~face & (y < low) & ~grown(p.m["stalk"], 3)


def hood(p, v):
    y, x = p.y, p.x
    if v == "south":
        p.fill(BLOOD, _hood_front(p, 8, 176, 366)).lines(GOLD, 5, (209, 346), (208, 310)).lines(GOLD, 5, (209, 236), (218, 206), (236, 184), (256, 177)).line(GOLD, 5, (256, 176), (256, 100))
        p.paint(GOLD, grown(p.m["stalk"], 9)).cut(grown(p.m["stalk"], 3))
    elif v == "north":
        p.fill(BLOOD, grown(p.m["skull"], 8) & (y < 372)).line(GOLD, 5, (256, 96), (256, 368)).lines(BLACK, 3, (204, 232), (230, 222), (256, 232)); p.line(BRONZE, 9, (202, 340), (228, 350), (256, 353), (284, 350), (310, 340))
    else:
        p.fill(BLOOD, grown(p.m["skull"], 8) & p.within((60, 60), (244, 60), (262, 140), (284, 196), (296, 232), (286, 250), (280, 294), (264, 318), (262, 372), (60, 372))).cut(grown(p.m["stalk"], 3))
        p.line(GOLD, 5, (252, 142), (278, 196), (291, 232), (281, 250), (275, 294), (260, 318), (257, 352)).line(BLACK, 3, (150, 216), (190, 212), (226, 222), (262, 240)).line(BRONZE, 9, (164, 330), (200, 346), (256, 352))


def _sleeve(p, v, c, edge, glow):
    """An armoured sleeve for each stalk, a lit eye at its end."""
    if v == "south":
        p.both(c, (206, 238), (172, 244), (134, 236), (122, 254), (122, 292), (134, 308), (172, 300), (206, 306)).both(edge, (160, 241), (134, 236), (122, 254), (122, 292), (134, 308), (160, 303)).discs(BLACK, 146, 272, 40, 46).discs(glow, 146, 272, 28, 33).lines(glow, 4, (176, 271), (200, 271))
    elif v == "north":
        p.both(c, (206, 236), (172, 242), (134, 234), (122, 252), (122, 290), (134, 306), (172, 298), (206, 304)).both(edge, (152, 238), (134, 234), (122, 252), (122, 290), (134, 306), (152, 302)).lines(glow, 4, (162, 270), (198, 270))
    else:
        p.poly(c, (276, 240), (316, 246), (340, 240), (366, 250), (376, 278), (366, 306), (340, 314), (316, 304), (276, 304)).poly(edge, (330, 243), (340, 240), (366, 250), (376, 278), (366, 306), (340, 314), (330, 309)).disc(BLACK, 353, 279, 34, 46).disc(glow, 355, 279, 22, 33).line(glow, 4, (286, 272), (322, 274))


def war_helm(p, v):
    y, x = p.y, p.x
    if v == "south":
        p.poly(PLATE, (256, 74), (292, 92), (312, 140), (322, 200), (326, 250), (322, 316), (300, 356), (270, 380), (242, 380), (212, 356), (190, 316), (186, 250), (190, 200), (200, 140), (220, 92))
        p.both(BRONZE, (220, 92), (200, 140), (190, 200), (186, 250), (206, 250), (212, 196), (222, 140), (240, 104)).poly(BRONZE, (256, 74), (276, 98), (268, 206), (256, 232), (244, 206), (236, 98))
        p.lines(YELLOW, 5, (232, 112), (220, 150), (214, 200), (214, 240)).lines(YELLOW, 5, (222, 318), (246, 336), (246, 366)).both(BLACK, (218, 252), (250, 262), (250, 300), (226, 300)).poly(BRONZE, (256, 252), (270, 300), (256, 384), (242, 300)).both(BRONZE, (190, 316), (212, 356), (242, 380), (240, 350), (216, 312))
    elif v == "north":
        p.poly(PLATE, (256, 74), (292, 92), (312, 140), (322, 200), (328, 250), (326, 330), (304, 376), (208, 376), (186, 330), (184, 250), (190, 200), (200, 140), (220, 92))
        p.poly(BRONZE, (256, 74), (278, 98), (274, 240), (256, 268), (238, 240), (234, 98)).both(BRONZE, (186, 330), (208, 376), (250, 376), (246, 350), (212, 322)).lines(YELLOW, 5, (222, 110), (212, 160), (208, 226), (234, 262), (234, 330)).line(BLUE, 6, (246, 290), (256, 300), (266, 290))
    else:
        p.poly(PLATE, (188, 74), (228, 92), (270, 140), (306, 192), (330, 236), (332, 300), (344, 330), (338, 368), (300, 378), (214, 372), (164, 338), (132, 290), (128, 220), (130, 140), (150, 92))
        p.poly(BRONZE, (188, 74), (228, 92), (270, 140), (306, 192), (330, 236), (308, 236), (282, 196), (246, 146), (212, 108)).poly(BRONZE, (128, 220), (132, 290), (164, 338), (214, 372), (232, 352), (186, 318), (160, 276)).poly(BRONZE, (296, 318), (344, 330), (338, 368), (300, 378), (270, 374))
        p.line(YELLOW, 5, (164, 100), (150, 150), (150, 204), (196, 222), (252, 226), (286, 244)).line(YELLOW, 5, (262, 322), (252, 350), (258, 368)).line(BLUE, 6, (190, 252), (214, 262), (230, 288)).poly(BLACK, (300, 300), (334, 306), (338, 322), (300, 316))
    _sleeve(p, v, PLATE, BRONZE, YELLOW)


def crown(p, v):
    y, x = p.y, p.x
    if v == "south":
        p.lines(PLATE, 13, (222, 216), (186, 176), (160, 122), (152, 78)).lines(PLATE, 8, (160, 122), (152, 78), (158, 34)).lines(BRIGHT, 3, (216, 204), (188, 166), (166, 118), (159, 62))
        p.poly(PLATE, (256, 18), (266, 70), (286, 40), (292, 92), (312, 146), (322, 216), (320, 240), (290, 236), (256, 268), (222, 236), (192, 240), (190, 216), (200, 146), (220, 92), (226, 40), (246, 70))
        p.poly(BRONZE, (256, 40), (264, 110), (266, 200), (256, 222), (246, 200), (248, 110)).poly(BRONZE, (192, 240), (191, 220), (222, 214), (256, 238), (290, 214), (321, 220), (320, 240), (290, 236), (256, 270), (222, 236)).lines(BRONZE, 5, (222, 92), (212, 146), (206, 206)).disc(LAMP, 256, 238, 12, 18)
    elif v == "north":
        p.lines(PLATE, 13, (222, 216), (186, 176), (160, 122), (152, 78)).lines(PLATE, 8, (160, 122), (152, 78), (158, 34))
        p.poly(PLATE, (256, 18), (266, 70), (286, 40), (292, 92), (312, 146), (322, 216), (326, 262), (298, 276), (278, 322), (256, 352), (234, 322), (214, 276), (186, 262), (190, 216), (200, 146), (220, 92), (226, 40), (246, 70))
        p.poly(BRONZE, (256, 40), (264, 110), (266, 270), (256, 318), (246, 270), (248, 110)).both(BRONZE, (187, 240), (186, 262), (214, 276), (234, 322), (256, 352), (256, 336), (240, 310), (222, 262)).lines(BRONZE, 5, (222, 92), (212, 146), (206, 226))
    else:
        p.poly(PLATE, (152, 104), (150, 58), (168, 92), (176, 40), (192, 78), (206, 14), (222, 78), (246, 100), (276, 144), (304, 194), (320, 234), (318, 248), (264, 254), (222, 274), (196, 310), (182, 344), (158, 330), (138, 294), (130, 220), (134, 146))
        p.poly(BRONZE, (206, 14), (222, 78), (246, 100), (276, 144), (304, 194), (320, 234), (304, 232), (286, 200), (258, 154), (230, 116), (210, 96)).poly(BRONZE, (321, 230), (318, 250), (264, 256), (222, 276), (196, 312), (182, 346), (168, 334), (184, 296), (212, 258), (260, 238), (304, 232)).line(BRONZE, 5, (170, 88), (158, 160), (162, 280))
        p.line(BLACK, 19, (246, 226), (262, 184), (262, 128)).line(BLACK, 12, (262, 128), (256, 84), (240, 34)).line(PLATE, 13, (246, 226), (262, 184), (262, 128)).line(PLATE, 8, (262, 128), (256, 84), (240, 34)).line(BRIGHT, 3, (250, 206), (260, 176), (259, 120), (243, 46)).disc(BRONZE, 246, 226, 24)


def breather(p, v):
    y, x = p.y, p.x; k = grown(p.m["skull"], 6)
    if v == "south":
        p.fill(BRONZE, k & (y < 150 + .012 * (x - 256) ** 2)).paint(LEATHER, y > 138 + .012 * (x - 256) ** 2).lines(LEATHER, 8, (200, 306), (190, 262), (197, 200), (206, 160))
        p.both(LEATHER, (204, 250), (166, 256), (166, 290), (204, 296)).discs(PLATE, 150, 272, 60, 62).discs(BRONZE, 146, 272, 46, 48).discs(YELLOW, 146, 272, 31, 33)
        p.poly(PLATE, (226, 288), (256, 278), (286, 288), (300, 324), (284, 360), (256, 370), (228, 360), (212, 324)).lines(LEATHER, 9, (216, 318), (198, 306)).both(STEEL, (236, 340), (214, 334), (200, 356), (222, 372)).both(BRONZE, (214, 334), (200, 356), (207, 360), (220, 338)).disc(BRONZE, 256, 328, 44, 42).disc(BLACK, 256, 328, 28, 26)
    elif v == "north":
        p.fill(BRONZE, k & (y < 268 - .006 * (x - 256) ** 2)).paint(LEATHER, y > 254 - .006 * (x - 256) ** 2).line(PLATE, 5, (256, 100), (256, 250)).line(LEATHER, 9, (196, 322), (226, 332), (256, 335), (286, 332), (316, 322)).poly(BRONZE, (242, 322), (270, 322), (270, 346), (242, 346))
        p.both(LEATHER, (206, 250), (166, 254), (166, 288), (206, 294)).discs(PLATE, 150, 270, 60, 62).discs(BRONZE, 150, 270, 40, 42)
    else:
        p.fill(BRONZE, k & p.within((60, 40), (212, 80), (246, 140), (262, 200), (236, 222), (200, 222), (150, 236), (60, 250))).line(LEATHER, 12, (218, 104), (248, 150), (257, 196), (234, 218), (200, 217), (150, 230))
        p.line(LEATHER, 9, (152, 300), (210, 322), (300, 326)).line(LEATHER, 8, (254, 200), (276, 250), (290, 318)).poly(PLATE, (292, 298), (322, 292), (352, 306), (358, 334), (346, 358), (312, 368), (288, 350)).disc(BRONZE, 344, 330, 32, 42).disc(BLACK, 349, 330, 18, 28).poly(STEEL, (296, 344), (322, 352), (314, 380), (288, 372)).poly(BRONZE, (290, 366), (316, 374), (314, 382), (287, 374))
        p.poly(LEATHER, (286, 258), (324, 258), (324, 298), (286, 294)).disc(PLATE, 344, 278, 60, 62).disc(BRONZE, 350, 278, 44, 50).disc(YELLOW, 354, 278, 28, 34)


# ---- for the neck and the body. From the front and the side the head stands over them, from behind they lie over the head. ------------------------

def tall_collar(p, v):
    """It stands on the shoulders and opens upward and outward like a cup; the cone stands free above it."""
    if v == "south":
        p.poly(BRONZE, (186, 372), (164, 330), (150, 262), (140, 188), (190, 214), (256, 236), (322, 214), (372, 188), (362, 262), (348, 330), (326, 372), (292, 402), (256, 432), (220, 402))
        p.poly(BLACK, (192, 366), (172, 327), (159, 260), (151, 204), (190, 224), (256, 247), (322, 224), (361, 204), (353, 260), (340, 327), (320, 366), (288, 394), (256, 419), (224, 394))
        p.lines(BRONZE, 9, (206, 342), (226, 370), (256, 392)).both(BLOOD, (194, 342), (178, 322), (166, 258), (159, 215), (190, 231), (214, 240), (210, 332))
    elif v == "north":
        p.poly(BRONZE, (176, 388), (164, 330), (150, 262), (138, 184), (190, 222), (256, 248), (322, 222), (374, 184), (362, 262), (348, 330), (336, 388), (300, 402), (256, 407), (212, 402))
        p.poly(BLACK, (184, 381), (173, 328), (159, 260), (149, 202), (188, 232), (256, 259), (324, 232), (363, 202), (353, 260), (339, 328), (328, 381), (298, 392), (256, 397), (214, 392))
        p.line(BRONZE, 7, (256, 254), (256, 402)).lines(BRONZE, 6, (196, 230), (208, 300), (214, 396))
    else:
        p.poly(BRONZE, (76, 190), (128, 232), (170, 292), (212, 340), (252, 370), (288, 386), (288, 410), (250, 414), (196, 408), (146, 394), (124, 358), (104, 300), (88, 244))
        p.poly(BLACK, (88, 212), (121, 240), (162, 299), (206, 349), (248, 379), (279, 393), (278, 401), (249, 405), (198, 399), (152, 386), (132, 353), (113, 297), (98, 243)).line(BRONZE, 6, (106, 230), (142, 310), (190, 370), (240, 396))


def cowl(p, v):
    y, x = p.y, p.x
    if v == "south":
        p.poly(BLACK, (170, 300), (186, 262), (212, 250), (300, 250), (326, 262), (342, 300), (352, 342), (342, 384), (306, 412), (256, 422), (206, 412), (170, 384), (160, 342))
        p.lines(PLATE, 10, (176, 330), (196, 368), (256, 390)).lines(PLATE, 8, (172, 366), (210, 396), (256, 406)).line(PLATE, 8, (206, 348), (256, 372), (306, 348))
    elif v == "north":                                                             # the hood lies thrown back: its open mouth on top, its bag and its tip down the back
        p.poly(BLACK, (174, 306), (198, 274), (232, 262), (256, 268), (280, 262), (314, 274), (338, 306), (352, 346), (342, 386), (318, 412), (292, 452), (256, 506), (220, 452), (194, 412), (170, 386), (160, 346))
        p.poly(PLATE, (196, 306), (222, 284), (256, 290), (290, 284), (316, 306), (300, 330), (256, 344), (212, 330)).poly((26, 24, 28), (208, 308), (228, 296), (256, 301), (284, 296), (304, 308), (292, 322), (256, 333), (220, 322)).lines(PLATE, 7, (200, 350), (222, 400), (252, 470)).lines(PLATE, 7, (172, 360), (200, 392), (222, 402))
    else:
        p.poly(BLACK, (292, 362), (262, 346), (214, 332), (168, 300), (142, 268), (118, 276), (102, 312), (96, 366), (84, 420), (70, 480), (108, 462), (146, 428), (196, 428), (248, 424), (288, 402))
        p.poly((26, 24, 28), (142, 280), (124, 288), (114, 316), (132, 330), (160, 312)).line(PLATE, 8, (146, 272), (122, 280), (108, 314), (130, 338), (168, 314)).line(PLATE, 9, (138, 344), (196, 372), (284, 384)).line(PLATE, 7, (110, 356), (104, 410), (80, 468))


def throat_rings(p, v):
    y, x = p.y, p.x
    if v == "east":
        for i, (y0, l, r) in enumerate(((318, 166, 291), (335, 160, 292), (352, 153, 291))):
            top = [(l + (r - l) * t, y0 - 8 + 18 * t + 9 * np.sin(np.pi * t)) for t in np.linspace(0, 1, 15)]; at = lambda t, dy: (lambda q: (q[0], q[1] + dy))(top[round(t * 14)])
            p.poly(PLATE, *top, *[(a, b + 17) for a, b in top[::-1]]).line(BRONZE, 3, *[(a, b + 16) for a, b in top]); [p.poly(BLACK, at(t, 5), at(t + .1, 5), at(t + .1, 10), at(t, 10)) for t in (.18, .46, .74)]
    else:
        bow = .003 * (x - 256) ** 2 * (-1 if v == "south" else 1); y0 = 326 if v == "south" else 304
        for i, half in enumerate((63, 69, 74)):
            top = y0 + i * 17; p.fill(PLATE, (np.abs(x - 256) < half) & (y - bow > top) & (y - bow < top + 18)).fill(BRONZE, (np.abs(x - 256) < half) & (y - bow > top + 14) & (y - bow < top + 18))
            if v == "south": p.fill(BLACK, (np.abs(np.abs(x - 256) - 14) < 6) & (y - bow > top + 4) & (y - bow < top + 11))


def _cape_behind(p, v, c, edge, low=590, wide=122):
    """From the front only its two sides show beside the trunk, from the side its back, from behind the whole."""
    m = 256 - wide
    if v == "south": p.both(edge, (196, 312), (170, 330), (m, low), (206, low - 14)).both(c, (200, 318), (176, 334), (m + 9, low - 9), (206, low - 22))
    elif v == "north": p.poly(edge, (196, 306), (316, 306), (344, 330), (512 - m, low), (300, low + 8), (212, low + 8), (m, low), (168, 330)).poly(c, (198, 314), (314, 314), (337, 334), (512 - m - 10, low - 8), (300, low - 1), (212, low - 1), (m + 10, low - 8), (175, 334))
    else: p.poly(edge, (236, 306), (190, 306), (150, 340), (60, low), (120, low + 6), (190, low - 4), (228, 420)).poly(c, (234, 314), (192, 313), (157, 344), (71, low - 8), (121, low - 3), (182, low - 12), (220, 420))


def _cape_side(p, c, edge, low=590):
    """From the side the cape hangs from the shoulder over the flank and hides all behind it."""
    p.poly(edge, (222, 312), (186, 306), (150, 340), (60, low), (120, low + 6), (184, low - 4), (196, 520), (212, 430)).poly(c, (212, 316), (187, 314), (157, 344), (71, low - 8), (121, low - 3), (176, low - 12), (187, 518), (203, 428))
    p.line(edge, 3, (176, 350), (140, 450), (112, low - 10)).line(edge, 3, (196, 360), (170, 460), (150, low - 10))


def _trunk(p, c, grow, y0, y1, flare=0):
    y, x = p.y, p.x; m = grown(p.m["trunk"], grow) & (y > y0) & (y < y1)
    if flare:
        rows = np.where(p.m["trunk"][500])[0]; a, b = rows[0] - grow, rows[-1] + grow; t = np.clip((y - 420) / (y1 - 420), 0, 1)
        m |= (y > 430) & (y < y1) & (x > np.interp(y, (430, 500), (np.where(p.m["trunk"][430])[0][0] - grow, a)) - flare * t) & (x < np.interp(y, (430, 500), (np.where(p.m["trunk"][430])[0][-1] + grow, b)) + flare * t)
    return p.fill(c, m)


def tunic(p, v):
    y, x = p.y, p.x; _cape_behind(p, v, RED, GOLD)
    if v == "north":
        p.poly(GOLD, (180, 306), (332, 306), (348, 336), (300, 372), (256, 384), (212, 372), (164, 336)); [p.lines(BRONZE, 4, (256 - a, 306), (256 - a * 1.35, 376 - a * .45)) for a in (0, 24, 48)]; return
    _trunk(p, RED, 7, 300, 566, 6)
    if v == "south":
        p.poly(HIDE, (222, 390), (290, 390), (284, 458), (228, 458)); [p.line(LEATHER, 3, (224, k), (288, k)) for k in (408, 424, 440)]
        p.poly(GOLD, (180, 312), (332, 312), (350, 340), (300, 372), (256, 424), (212, 372), (162, 340)); [p.lines(BRONZE, 4, (256 - a, 318), (256 - a * 1.4, 412 - a * 1.02)) for a in (0, 20, 40, 60)]
        p.poly(GOLD, (180, 458), (332, 458), (334, 478), (178, 478)).poly(GOLD, (224, 476), (288, 476), (284, 548), (256, 562), (228, 548)).poly(RED, (232, 480), (280, 480), (277, 542), (256, 552), (235, 542)).poly(GOLD, (250, 480), (262, 480), (262, 548), (250, 548))
    else:
        _cape_side(p, RED, GOLD); p.poly(GOLD, (206, 306), (284, 330), (300, 356), (262, 400), (214, 366), (180, 340)); [p.line(BRONZE, 4, (a, 318 + (a - 220) * .3), (a + (a - 240) * .5, 372 + (a - 240) * .2)) for a in (222, 242, 262, 280)]
        p.poly(GOLD, (208, 452), (264, 460), (260, 480), (203, 474)).poly(GOLD, (222, 478), (246, 481), (232, 556), (206, 560)).poly(HIDE, (222, 404), (276, 396), (268, 456), (210, 450))


def gown(p, v):
    y, x = p.y, p.x; _trunk(p, INDIGO, 8, 298, 592, 34)
    if v == "south":
        p.poly(BRONZE, (206, 330), (306, 330), (318, 372), (256, 408), (194, 372)).poly(INDIGO, (212, 324), (300, 324), (308, 366), (256, 394), (204, 366)).lines(BRONZE, 6, (180, 330), (206, 384), (226, 450)).poly(BRONZE, (204, 432), (308, 432), (292, 470), (256, 520), (220, 470)).poly(BLACK, (222, 440), (290, 440), (280, 466), (256, 502), (232, 466)).line(LAMP, 5, (244, 450), (268, 450), (246, 466), (266, 474), (256, 488))
        p.lines(BRONZE, 6, (236, 494), (222, 586)).lines(BRONZE, 7, (150, 584), (200, 588), (256, 590))
    elif v == "north":
        p.poly(BRONZE, (196, 318), (316, 318), (326, 372), (256, 410), (186, 372)).poly(INDIGO, (204, 312), (308, 312), (316, 366), (256, 396), (196, 366)).line(BRONZE, 6, (256, 398), (256, 588)).lines(BRONZE, 7, (150, 584), (200, 588), (256, 590)).poly(BRONZE, (182, 440), (330, 440), (332, 456), (180, 456))
    else:
        p.poly(BRONZE, (196, 312), (286, 330), (294, 372), (262, 402), (182, 372)).poly(INDIGO, (200, 308), (280, 324), (286, 366), (258, 390), (190, 364)); p.paint(BRONZE, np.abs(y - 446 - .2 * (x - 200)) < 8).poly(BRONZE, (232, 448), (262, 452), (252, 500), (238, 512)).line(BRONZE, 7, (72, 584), (150, 590), (232, 584)).line(BRONZE, 6, (246, 510), (238, 586))


def battle_plate(p, v):
    y, x = p.y, p.x; _cape_behind(p, v, BLACK, PLATE)
    if v == "north":
        p.both(PLATE, (256, 312), (200, 310), (156, 322), (134, 360), (160, 384), (206, 372), (256, 398)).both(BRONZE, (156, 322), (134, 360), (160, 384), (172, 372), (156, 356), (172, 330)).line(BLUE, 5, (256, 322), (256, 388)).lines(YELLOW, 4, (180, 336), (222, 344), (250, 366)); return
    _trunk(p, PLATE, 8, 300, 562, 4)
    if v == "south":
        p.both(BRONZE, (196, 312), (156, 316), (128, 350), (140, 396), (178, 384), (192, 352)).both(PLATE, (190, 322), (160, 326), (140, 352), (148, 380), (172, 372), (184, 348)).lines(YELLOW, 4, (150, 356), (168, 344), (184, 338))
        p.both(BRONZE, (252, 340), (204, 330), (196, 376), (222, 414), (252, 404)).lines(YELLOW, 5, (210, 346), (208, 372), (226, 398), (246, 394)).poly(BLUE, (256, 352), (264, 368), (256, 384), (248, 368)).both(BLACK, (250, 416), (206, 420), (212, 462), (250, 470)).lines(BRONZE, 5, (212, 432), (250, 438)).lines(BRONZE, 5, (216, 450), (250, 456))
        p.poly(BRONZE, (180, 470), (256, 482), (332, 470), (328, 492), (256, 508), (184, 492)).both(PLATE, (250, 506), (190, 494), (186, 546), (214, 570), (248, 556)).lines(YELLOW, 4, (200, 508), (202, 542), (218, 558))
    else:
        _cape_side(p, BLACK, PLATE)
        p.poly(BRONZE, (200, 304), (252, 316), (260, 356), (226, 398), (172, 380), (166, 340)).poly(PLATE, (206, 314), (246, 324), (250, 354), (222, 384), (182, 370), (178, 342)).line(YELLOW, 4, (188, 352), (216, 340), (244, 344)).poly(BRONZE, (262, 334), (292, 346), (290, 400), (250, 410)).line(YELLOW, 5, (278, 350), (276, 394)).line(BLUE, 5, (236, 420), (262, 426))
        p.paint(BRONZE, (np.abs(y - 478 - .2 * (x - 200)) < 11) & (x > 206)).line(YELLOW, 4, (226, 510), (214, 550))


def harness(p, v):
    y, x = p.y, p.x; _cape_behind(p, v, BLACK, BRONZE, wide=128)
    if v == "north":
        [p.lines(BRONZE, 7, (a, 400), (a - 8, 450), (a + 6 - 20, 500), (a - 14, 560)) for a in (232, 200)]
        p.both(BLACK, (256, 300), (196, 296), (150, 300), (104, 276), (120, 330), (168, 362), (256, 372)).both(PLATE, (150, 302), (104, 276), (120, 330), (160, 352)).lines(SILVER, 4, (150, 304), (108, 280)).poly(PLATE, (204, 268), (308, 268), (314, 330), (198, 330)).lines(SILVER, 5, (206, 272), (200, 328)); return
    _trunk(p, BLACK, 7, 300, 566, 4)
    if v == "south":
        p.both(TROUSER, (250, 480), (184, 480), (184, 552), (214, 566), (250, 560)).both(BLACK, (194, 520), (184, 500), (178, 552), (206, 568), (214, 540))
        p.both(PLATE, (196, 306), (150, 306), (100, 278), (118, 334), (150, 366), (188, 356)).lines(SILVER, 4, (148, 308), (106, 283)).both(BLACK, (212, 266), (194, 262), (192, 400), (256, 408), (256, 330)).lines(SILVER, 6, (198, 268), (197, 396)).lines(SILVER, 5, (214, 346), (232, 338), (238, 360), (222, 384), (240, 394)).discs(SILVER, 224, 362, 11).line(LAMP, 12, (256, 340), (256, 398))
        for i, k in enumerate((420, 436, 452)): p.lines(LAMP, 5, (196 + i * 4, k - 6), (222, k + 4), (240, k + 2)).lines(PLATE, 6, (197 + i * 4, k + 3), (222, k + 12), (240, k + 10))
        p.poly(PLATE, (180, 464), (332, 464), (330, 484), (182, 484)).poly(BLACK, (228, 480), (284, 480), (278, 560), (256, 582), (234, 560)).lines(SILVER, 4, (236, 488), (242, 552), (256, 572)).line(SILVER, 4, (246, 496), (256, 540), (266, 496))
    else:
        p.paint(TROUSER, (y > 486) & (x < 236)); _cape_side(p, BLACK, BRONZE); p.poly(PLATE, (214, 306), (176, 304), (130, 270), (134, 336), (174, 376), (232, 368)).line(SILVER, 4, (176, 306), (134, 276)).poly(BLACK, (270, 330), (244, 296), (222, 300), (232, 390), (278, 402), (290, 372)).line(SILVER, 6, (236, 302), (244, 388)).line(LAMP, 7, (276, 362), (269, 394))
        for i, k in enumerate((408, 424, 440)): p.line(LAMP, 5, (214 - i * 3, k - 8), (246 - i * 3, k + 2), (268 - i * 4, k + 2))
        p.paint(PLATE, (np.abs(y - 468 - .2 * (x - 200)) < 10) & (x > 206)).poly(BLACK, (216, 476), (244, 480), (236, 560), (214, 578), (204, 556)).line(SILVER, 4, (230, 488), (220, 562))


def field_leathers(p, v):
    y, x = p.y, p.x; _trunk(p, HIDE, 6, 330, 560, 0)
    if v == "south":
        p.poly(LEATHER, (172, 402), (150, 352), (170, 314), (214, 306), (256, 330), (298, 306), (342, 314), (362, 352), (340, 402), (300, 372), (256, 396), (212, 372)).lines(HIDE, 4, (160, 352), (178, 322), (214, 316), (256, 342)).line(BLACK, 11, (196, 372), (308, 470)).disc(BRONZE, 256, 424, 24)
        p.poly(LEATHER, (178, 462), (334, 462), (336, 484), (176, 484)).disc(BRONZE, 256, 473, 26).poly(BLOOD, (224, 484), (288, 484), (296, 552), (270, 542), (256, 566), (240, 544), (216, 554)).both(LEATHER, (186, 420), (172, 424), (170, 492), (188, 490))
    elif v == "north":
        p.poly(LEATHER, (166, 408), (150, 352), (170, 310), (214, 300), (298, 300), (342, 310), (362, 352), (346, 408), (300, 384), (256, 412), (212, 384)).line(BLACK, 11, (316, 380), (204, 470)).poly(LEATHER, (178, 462), (334, 462), (336, 484), (176, 484)).poly(BLOOD, (216, 484), (296, 484), (302, 556), (274, 544), (256, 562), (238, 546), (210, 556))
    else:
        p.poly(LEATHER, (286, 336), (240, 304), (186, 304), (140, 336), (128, 392), (176, 384), (212, 414), (252, 386), (300, 392)).line(BLACK, 11, (226, 396), (178, 470)); p.paint(LEATHER, np.abs(y - 466 - .2 * (x - 200)) < 11).disc(BRONZE, 236, 474, 16, 24).poly(BLACK, (172, 402), (210, 412), (188, 502), (148, 492)).poly(LEATHER, (178, 408), (204, 415), (190, 450), (182, 494), (156, 486), (164, 440)).poly(BLOOD, (190, 480), (240, 486), (228, 562), (206, 546), (184, 558))


# ---- the hair: it grows from behind the crown, so from the front the cone hides its root ---------------------------------------------------------

def _hair(p, v, shape):
    p.fill(HAIR, shape)
    return p.cut(grown(masks(v)["head"], -2)) if v == "south" else p


def hair_long(p, v):
    if v == "south": _hair(p, v, p.within((226, 98), (240, 84), (272, 84), (286, 98), (316, 132), (334, 200), (346, 290), (352, 380), (344, 432), (322, 404), (308, 436), (300, 300), (212, 300), (204, 436), (190, 404), (168, 432), (160, 380), (166, 290), (178, 200), (196, 132)))
    elif v == "north": p.fill(HAIR, p.within((230, 92), (256, 80), (282, 92), (312, 130), (328, 200), (338, 290), (346, 380), (340, 436), (316, 414), (298, 452), (276, 426), (256, 460), (236, 426), (214, 452), (196, 414), (172, 436), (166, 380), (174, 290), (184, 200), (200, 130)))
    else: p.fill(HAIR, p.within((206, 100), (186, 84), (154, 92), (128, 130), (112, 200), (96, 290), (84, 380), (88, 436), (112, 416), (124, 448), (148, 420), (172, 436), (178, 380), (172, 310), (160, 262), (158, 214), (168, 160), (182, 126)))


def hair_tail(p, v):
    if v == "south": p.fill(HAIR, p.within((236, 112), (230, 74), (246, 56), (270, 58), (284, 76), (276, 112))).cut(grown(masks(v)["head"], -2)).poly(BRONZE, (238, 88), (274, 88), (276, 100), (236, 100)); p.cut(grown(masks(v)["head"], -2) & (p.y > 100))
    elif v == "north": p.poly(HAIR, (226, 118), (232, 74), (246, 56), (268, 56), (282, 74), (286, 118), (282, 220), (296, 320), (300, 410), (280, 446), (256, 470), (232, 446), (212, 410), (216, 320), (230, 220)).poly(BRONZE, (228, 104), (284, 104), (284, 122), (228, 122)).poly(BRONZE, (224, 262), (288, 262), (288, 278), (224, 278))
    else: p.poly(HAIR, (214, 104), (196, 74), (170, 60), (146, 70), (124, 106), (112, 180), (98, 262), (84, 340), (72, 410), (84, 452), (112, 440), (132, 400), (138, 330), (142, 262), (150, 190), (166, 132)).poly(BRONZE, (196, 78), (168, 92), (160, 110), (170, 122), (206, 104)).poly(BRONZE, (98, 256), (142, 262), (140, 278), (94, 272))


def hair_mane(p, v):
    if v == "south": _hair(p, v, p.within((230, 96), (222, 72), (244, 82), (252, 58), (266, 80), (288, 68), (284, 96), (318, 116), (312, 138), (336, 162), (324, 184), (344, 212), (330, 236), (346, 320), (322, 340), (306, 372), (300, 300), (212, 300), (206, 372), (190, 340), (166, 320), (182, 236), (168, 212), (188, 184), (176, 162), (200, 138), (194, 116)))
    elif v == "north": p.fill(HAIR, p.within((232, 92), (224, 70), (246, 80), (254, 56), (268, 78), (290, 66), (284, 94), (318, 116), (312, 138), (336, 162), (324, 184), (344, 212), (330, 236), (348, 322), (324, 334), (312, 376), (286, 356), (270, 392), (254, 360), (232, 388), (222, 354), (200, 376), (190, 334), (164, 322), (182, 236), (168, 212), (188, 184), (176, 162), (200, 138), (194, 116)))
    else: p.fill(HAIR, p.within((214, 104), (214, 78), (192, 88), (184, 60), (166, 84), (140, 72), (140, 100), (112, 112), (122, 136), (98, 162), (114, 188), (92, 220), (112, 246), (90, 290), (112, 306), (100, 346), (130, 344), (142, 378), (162, 346), (184, 350), (178, 310), (162, 268), (158, 214), (168, 160), (182, 126)))


GLOW = "The lines of light are thin, sharp and truly lit, warm yellow, a few cold blue. "
MAKE = ("It is the work of a dead empire of conquerors: strongly angular plates of dark blue-grey metal with edges of smooth worn bronze, each plate with a clear bevel, nothing round or friendly. ")
# head: it lies on the head canvas; the rest hangs on the body. hard: metal. own: what is said of its colours.
PIECES = {
 "circlet": dict(plan=circlet, name="RSW_RakatanCirclet", head=True, hard=True, kind="brow circlet with a jewel",
    what="a broad stiff band of dark metal between two rolled bronze edges that lies round the middle of a tall cone-shaped skull; in front, on the brow, it carries a heavy oval bronze setting with a large black-green stone with one deep soft light in it; behind, a plain clasp. Only the band and the setting are there: over it and under it the picture stays empty.",
    item="the circlet lying flat, the jewel in front", colour="Bronze edges, near-black band, black-green stone. "),
 "tall_collar": dict(plan=tall_collar, name="RSW_RakatanTallCollar", kind="tall standing collar",
    what="a stiff collar of thick black cloth over a frame that stands on the shoulders behind the head and opens upward and outward like a cup, half as high as the tall cone-shaped skull, which stands free above it; its edge all round is a strong angular rib of worn bronze, and two more ribs run up inside it; in front it closes on the chest in a deep point with a double bronze edge. In the front view we look at its dark red lined inside on both sides of the head and it ends below in the point on the chest; in the side view we see the outside of its near half: it sits close on the shoulder and the breast, leans out behind the head to a high corner and slopes forward and down to the throat; in the back view we see its outside: narrow at the shoulders, wider at the top, with two high outer corners and a rim that dips between them, and a bronze rib down the middle.",
    item="the collar standing on its base, its high back behind, the bronze edges clear", colour="Black cloth, light enough that every fold reads, deep red lining, worn bronze ribs. "),
 "cowl": dict(plan=cowl, name="RSW_RakatanCowl", kind="dark cowl",
    what="a cowl of heavy soft dark cloth with its hood thrown back: it lies round the neck and on the shoulders in two or three thick rolled folds, and behind it the empty hood hangs down between the shoulders like a loose bag that ends in a soft point. In the back view we look at the hood: its wide open mouth lies on top with a thick rolled rim round a dark hollow, below it the bag narrows down to its hanging tip. In the side view the bag of the hood hangs behind the shoulders. No head is in it and it is never pulled up.",
    item="the cowl lying with its hood spread out, the dark open mouth of the hood on show", colour="The cloth is a very dark warm grey-brown, almost black, light enough that every fold reads clearly from far. "),
 "war_helm": dict(plan=war_helm, name="RSW_RakatanWarHelm", head=True, hard=True, kind="closed war helm",
    what="a closed war helm for a head like a tall cone that leans back, with an eye on a stalk at each side: " + MAKE + "Angular plates close the whole cone; a long bronze ridge runs from the peak down between two dark sunk cheek plates to a point at the chin; at each side an armoured angular sleeve encloses the eyestalk and ends in a deep bronze socket in which one round eye lens is lit bright yellow, and narrow lines of light run in the joints between the plates. It is one solid closed thing: no face and no opening. In the back view the sleeves are seen from behind, without lenses.",
    item="the war helm alone, seen from the front and a little from the side, both sleeves with their lit eyes clear", colour="Dark blue-grey metal light enough to read from far, worn bronze. " + GLOW),
 "hood": dict(plan=hood, name="RSW_RakatanHood", head=True, kind="tight warrior's hood",
    what="a tight hood of thick dark red leather that is drawn over the whole of a tall cone-shaped skull like a second skin and leaves only the face and, at each side, the place of an eyestalk open; one raised seam with a dull gold cord runs from the brow over the crown and down behind, the edge round the face is a flat gold braid, at the nape it is held by a narrow bronze band. It lies close: no fold hangs, no tip.",
    item="the empty hood lying on its side, its open face and gold seam on show", colour="Dark red leather light enough to read from far, dull gold braid and seam. "),
 "crown": dict(plan=crown, name="RSW_RakatanCrown", head=True, hard=True, kind="tall horned crown of rank",
    what="the crown of a ruler with a head like a tall cone: " + MAKE + "A close tall sheath of long narrow plates covers the whole cone; a bronze ridge runs from the brow up its front edge and ends above it in one very long sharp spike, with shorter spikes beside and behind it; a broad bronze guard goes round the brow and comes to a sharp point between the eyes, where a small red light is set; from the brow two long slender horns of dark metal sweep out and up, thin and pointed; behind, the sheath runs down into one long point on the nape. Under the brow guard the face stays free and empty.",
    item="the crown standing, spikes and both horns up, seen from the front", colour="Dark blue-grey metal light enough to read from far, worn smooth bronze. "),
 "breather": dict(plan=breather, name="RSW_RakatanBreather", head=True, kind="breathing mask with eye cups",
    what="the gear of a soldier for bad air and hard light, for a head like a tall cone with an eye on a stalk at each side: a dark metal mask over mouth and nose with a round filter in the middle and two short round filter cans set close under it at both sides, no hose and no tube; on each eyestalk a metal cup with a big round lens that is lit yellow, joined by a leather sleeve that closes round the whole stalk; a smooth hard bronze cap over the back and the top of the cone with a leather edge; narrow leather straps join the parts. Between the parts there is only empty background: the brow and the cheeks stay open. In the back view the cap, the backs of the two cups and one strap with a buckle.",
    item="the mask with its two filter cans in front, both lit eye cups and the smooth cap behind it", colour="Dark worn metal, dull bronze cap and rims, brown leather, warm yellow lit lenses. "),
 "throat_rings": dict(plan=throat_rings, name="RSW_RakatanThroatRings", hard=True, kind="neck collar of metal rings",
    what="a neck collar made of three close rings of dark metal, one over the other, tight round the throat, each ring of short flat plates with a small slot in the middle of each plate and a thin bronze lower edge. The rings go all the way round the neck: at both sides of each picture they turn away from us and grow darker.",
    item="the ring collar alone, standing, seen from the front and a little from above", colour="Dark blue-grey metal light enough to read from far, thin bronze edges. "),
 "tunic": dict(plan=tunic, name="RSW_RakatanTunic", kind="warrior's tunic with a long cape",
    what="the dress of a warrior of an old empire: a red knee-long tunic; on the shoulders and the chest a wide collar of stiff gold cloth in sharp pressed pleats like an open fan that comes to a point on the breast; below it a panel of tan wrapped leather; a broad gold belt, from which a narrow red panel with gold edges hangs in front; and from the shoulders a long red cape that falls behind to the ankles in three or four deep folds. In the front view the cape shows only at both sides behind the trunk, in the side view it hangs from the shoulder over the whole flank and hides the belt behind it, in the back view the cape covers everything under the pleated collar.",
    item="the red tunic folded, its pleated gold collar and gold belt on top, a corner of the cape beside it", colour="Strong wine red cloth, dull gold, bronze, tan leather. "),
 "gown": dict(plan=gown, name="RSW_RakatanGown", kind="long closed gown of rank",
    what="the gown of a ruler or a priest: one closed robe of heavy dark blue-black cloth from the throat to the ground, wide at the hem, falling in long straight folds; a high stiff neck piece with a pointed bronze edge on the breast; bronze borders with angular corners along the front and the hem; at the waist a large bronze belt plate that ends below in a sharp point, with an angular sign in it that is lit red.",
    item="the dark gown folded, the pointed bronze belt plate with its red sign on top", colour="Dark blue-black cloth light enough that every fold reads clearly, worn smooth bronze, one red light. "),
 "battle_plate": dict(plan=battle_plate, name="RSW_RakatanBattlePlate", hard=False, kind="suit of battle plate with a dark cape",
    what="a full suit of battle armour: " + MAKE + "Broad pointed shoulder plates in two layers, a breastplate of two hard bronze wings with a small blue light between them, a waist of narrow dark plates like the belly of an insect, a bronze belt, and long thigh plates; narrow lines of light run in the joints. Behind it a long plain dark cape that falls to the ankles. In the front view the cape shows only at both sides behind the armour, in the side view it hangs from the shoulder over the whole flank, in the back view it covers everything under the shoulder plates.",
    item="the breastplate with its lines of light standing upright, one shoulder plate beside it", colour="Dark blue-grey metal light enough to read from far, worn smooth bronze, cape of dark grey cloth. " + GLOW),
 "harness": dict(plan=harness, name="RSW_RakatanWarlordHarness", kind="warlord's harness with a long cape",
    what="the harness of a warlord: a high stiff black collar that stands open at both sides of the neck and goes over into a square black breast panel with silver edges, on it one red stripe in the middle and at each side of it an angular silver sign; under it curved dark ribs with red light between them; at each shoulder a black shoulder blade like a wing that runs out into one long sharp spike with a silver edge; a dark belt; in front a long narrow black hanging with silver lines that ends in a point; red trousers beside it and black knee blades below; and behind a long black cape with an angular pattern of bronze lines. In the front view the cape shows only at both sides behind the trunk, in the side view it hangs from the shoulder over the flank down to the ground and the red trousers show only in front of it, in the back view it covers everything under the collar and the shoulder blades.",
    item="the black breast panel with its red stripe and silver signs, one spiked shoulder blade beside it, the patterned cape folded under them", colour="Black leather and metal light enough that every part reads, dull silver, deep red, red light between the ribs, bronze pattern. "),
 "field_leathers": dict(plan=field_leathers, name="RSW_RakatanFieldLeathers", kind="hunter's field leathers",
    what="the plain dress of a poor hunter: a short jerkin of rough tan hide; over the shoulders a wide stiff collar of thick brown leather with cut angular edges and a stitched border; one dark strap slanting over the chest with a bronze ring; a broad belt with a round bronze boss, from which a torn dark red cloth hangs in front and behind; at each flank a leather arm guard close to the body. Everything is worn, mended and sun-bleached.",
    item="the wide leather collar lying on the folded hide jerkin and its belt", colour="Tan hide, brown leather, dull bronze, faded dark red cloth. "),
}
HAIRS = {
 "hair_long": dict(plan=hair_long, name="RSW_RakatanHair_Long", kind="long loose hair", what="long straight loose hair that grows only from behind the crown of a tall cone-shaped skull that leans back, and falls down the back and behind the shoulders in long heavy strands with thin uneven ends."),
 "hair_tail": dict(plan=hair_tail, name="RSW_RakatanHair_Tail", kind="long bound tail of hair", what="long straight hair that grows only from behind the crown of a tall cone-shaped skull that leans back, gathered at the crown by a broad bronze ring into one thick heavy tail that falls down the back, with a second bronze ring half way down and a thin uneven end."),
 "hair_mane": dict(plan=hair_mane, name="RSW_RakatanHair_Mane", kind="rough mane of hair", what="a rough thick mane that grows only from behind the crown of a tall cone-shaped skull that leans back and runs down behind the head to the neck, in many coarse pointed tufts that stand out a little."),
}
for _k in HAIRS.values():
    _k.update(head=True, hair=True, what=_k["what"] + " The front view shows only what is seen of it beside and above the empty place of the head; that place stays empty. In the side view the front of the skull stays bare and empty.",
              colour="The hair is pale neutral grey, almost white in the light, with clear darker strands, because the game dyes it later; a ring on it is worn bronze. ")
ALL = {**PIECES, **HAIRS}
VERSION = {**dict.fromkeys(("circlet", "hood", "breather", "tunic", "gown", "battle_plate", "harness", "cowl"), "v2"), **dict.fromkeys(("crown", "tall_collar", "throat_rings"), "v3")}      # the painting that is used; all others: v1


@lru_cache(None)
def plan(piece, v):
    p = Plan(v); ALL[piece]["plan"](p, v)
    if ALL[piece].get("head"): p.keep(p.y < 511)
    return p.done()


@lru_cache(None)
def wearer(v, bald=True, dress=True):
    """The Rakatan as the game shows him, in his skin."""
    out = Image.new("RGBA", (W, H)); skin = lambda im: Image.fromarray(np.dstack([(np.asarray(im)[..., :3] * (np.array(SKIN) / 255.)).astype(np.uint8), np.asarray(im)[..., 3]]), "RGBA")
    out.alpha_composite(on_body(skin(Image.open(RACES / f"SWX/Pawn/BodyType/Gaunt_{v}.png").convert("RGBA").resize((512, 512), Image.LANCZOS)), v)); h = skin(_head(v)); out.alpha_composite(h, (0, 0)); return out


def ident(piece, item=False): return f"clothes_{'item_' if item else ''}rakatan_{piece}_{VERSION.get(piece, 'v1')}"


SHEET = ("This guide sheet has three columns and two rows: front view, side view facing right, back view. The top row shows one {kind} as flat plain cut-outs, empty, as a layer that a small game piece wears. "
         "The bottom row shows, at the very same size and place, the one who will wear it, already painted: a strange tall being with a head like a cone that leans back and an eye on a stalk at each side. It is the sample of the hand, the light and the finish, and it shows what the cut-outs are fitted to. "
         "Leave the bottom row unchanged. Paint over the three pictures of the top row so that they become the same {kind}, painted by the same painter: ")


def words(piece):
    k = ALL[piece]
    return (SHEET.format(kind=k["kind"]) + k["what"] + " " + orders.PLAN + ("" if k.get("head") else "The wearer has a trunk only, without arms and legs: no sleeve, no arm, no glove and no hand is painted, and the garment ends where the outline ends. ") + k["colour"]
            + (HAND.replace("a few big folds and seams that show what it is made of and how it hangs on a round body, ", "") + HARD if k.get("hard") else HAND.replace("on a round body", "on a lean body")) + orders.KEEP)


def window(piece):
    box = [512, 640, 0, 0]
    for v in VIEWS:
        b = plan(piece, v).getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox(); box = [min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3])]
    side = min(W, round(max(box[2] - box[0], box[3] - box[1]) * 1.12)); cx, cy = (box[0] + box[2]) // 2, (box[1] + box[3]) // 2
    return max(0, min(W - side, cx - side // 2)), max(0, min(H - side, cy - side // 2)), side


def guide(piece, out):
    x, y, s = window(piece); sheet = Image.new("RGBA", (1536, 1024))
    for i, v in enumerate(VIEWS):
        for row, im in enumerate((plan(piece, v), wearer(v))): sheet.alpha_composite(im.crop((x, y, x + s, y + s)).resize((496, 496), Image.LANCZOS), (i * 512 + 8, row * 512 + 8))
    sheet.save(out); Path(out).with_suffix(".json").write_text(json.dumps(dict(piece=piece, window=(x, y, s))))


def file(pieces, priority):
    rows = []
    for s in pieces:
        f = WORK / "guides" / f"{ident(s)}.png"; f.parent.mkdir(parents=True, exist_ok=True); guide(s, f)
        rows.append(dict(id=f.stem, rimflow_item_id=ITEM, prompt=words(s), canvas_w=1536, canvas_h=1024, reference=str(f), background="transparent", biome_neutral=True, drawsize=1.5, priority=priority,
                         no_subject="a sheet of one garment in three views for the painted clothes", style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines.", oversize_reason="one sheet holds six pictures"))
    f = WORK / "guides" / f"rows_{rows[0]['id']}_{len(rows)}.json"; f.write_text(json.dumps(rows)); return orders.send(rows, f)


def state(pieces):
    orders.fetch(); out = {}
    for s in pieces: out[s] = next((d for d in ("done", "failed", "active", "pending") if (QUEUE / d / f"{ident(s)}.json").exists() or (QUEUE / d / f"{ident(s)}.manifest.json").exists()), "absent")
    return out


# ---- from the painting to the pictures of the game -------------------------------------------------------------------------------------------------

def pre(a): a = np.asarray(a, np.float32).copy(); a[..., :3] *= a[..., 3:] / 255.; return a
def unpre(p): a = p.copy(); a[..., :3] *= 255. / np.maximum(p[..., 3:], 1); return Image.fromarray(np.clip(a, 0, 255).round().astype(np.uint8), "RGBA")


@lru_cache(None)
def painted(piece, v):
    """One view of the painted sheet in the measure of the game, laid on its plan: a painter moves and scales a cut-out by some points."""
    f = QUEUE / "_artsrc" / ident(piece) / f"{ident(piece)}.png"; x, y, s = window(piece); c = VIEWS.index(v)
    row = np.pad(np.asarray(Image.open(f).convert("RGBA").resize((1536, 1024), Image.LANCZOS))[:512], ((0, 0), (64, 64), (0, 0))); lab, n = N.label(row[..., 3] > 60)
    mine = max((b[1] for b in N.find_objects(lab) if c * 512 <= (b[1].start + b[1].stop) / 2 - 64 < c * 512 + 512), key=lambda b: b.stop - b.start, default=slice(c * 512 + 64, c * 512 + 576))
    left = c * 512 + 64 + min(0, mine.start - 4 - (c * 512 + 64)) + max(0, mine.stop + 4 - (c * 512 + 576)); a = row[:, max(0, left):max(0, left) + 512].copy(); lab, n = N.label(a[..., 3] > 60)
    if not n: raise SystemExit(f"{piece} {v}: nothing is painted there")
    size = N.sum(lab > 0, lab, range(1, n + 1)) * [b[0].stop - b[0].start > 14 for b in N.find_objects(lab)]
    a[~N.binary_dilation(np.isin(lab, 1 + np.flatnonzero(size > max(40, .01 * size.max()))), iterations=2)] = 0      # a stray hair-thin line across the sheet is no part
    Y, X = np.mgrid[0:512, 0:512]; Y, X = (Y - 8) * s / 496 + y, (X - 8) * s / 496 + x                        # the places of the plan
    if piece == "harness" and v == "south": a[(Y > 568) & (np.abs(np.abs(X - 256) - 38) < 16)] = 0     # two dark points below the trousers looked like feet
    if piece == "tunic" and v == "east": a[(X > 292) & (Y < 392)] = 0                                      # a corner of the collar stood out before the chest
    if piece == "tunic" and v == "north": a[(np.abs(X - 256) > 84) & (Y < 345)] = 0
    if piece == "breather" and v == "north":                                      # the strap at the nape lies on the skull, above the edge of an armour
        low = np.where((Y > 306)[..., None], a, 0); a[Y > 306] = 0; up = round(30 * 496 / s); a[:-up] = np.maximum(a[:-up], low[up:])
    if piece == "gown" and v == "north":                                          # its painter showed the inside of the neck piece, which lies behind the nape
        Y, X = np.mgrid[0:512, 0:512]; a[(np.abs(X - 312) < 96) & (Y < 45 + 15 * np.sqrt(np.clip(1 - ((X - 312) / 97) ** 2, 0, 1)))] = 0
    p = pre(a); want = np.asarray(plan(piece, v))[..., 3] > 127; Y, X = np.mgrid[0:H, 0:W].astype(float); k = 496 / s
    on, was = N.zoom(p[..., 3] > 127, 1, order=0), None
    def at(sx, sy, dx, dy): cx, cy = x + s / 2, y + s / 2; return ((Y - cy - dy) / sy + cy - y) * k + 8, ((X - cx - dx) / sx + cx - x) * k + 8
    def good(q): m = N.map_coordinates(on.astype(np.float32), [e[::4, ::4] for e in at(*q)], order=1) > .5; w = want[::4, ::4]; return (m & w).sum() / max((m | w).sum(), 1)
    best = (1., 1., 0., 0.); score = good(best)
    for step in ((.04, 8.), (.02, 4.), (.01, 2.), (.005, 1.)):
        moved = True
        while moved:
            moved = False
            for i in range(4):
                for sign in (-1, 1):
                    q = list(best); q[i] += sign * step[i // 2]
                    if .85 < q[0] < 1.18 and .85 < q[1] < 1.18 and (g := good(q)) > score + 1e-4: best, score, moved = tuple(q), g, True
    print(f"{piece:15s} {v:6s} overlap {score:.3f}  size {best[0]:.3f} x {best[1]:.3f}  moved {best[2]:+.0f} {best[3]:+.0f}")
    if score < .8: print(f"   LOOK: {piece} {v} left its plan")
    return unpre(np.dstack([N.map_coordinates(p[..., i], at(*best), order=1, mode="constant") for i in range(4)]))


def fitted(piece, v, get):
    """The picture that the game loads, 512 x 512."""
    im = get(piece, v); k = ALL[piece]
    if piece == "cowl" and v == "east": im = behind_the_head(im)
    if piece == "hair_mane" and v == "south":                                     # its painter left a gap at each eye stalk: what hangs behind the head shows there
        back = np.asarray(get(piece, "north").transpose(Image.FLIP_LEFT_RIGHT)).astype(float).copy(); back[..., :3] *= .72; back[grown(masks(v)["head"], -2)] = 0
        under = Image.fromarray(back.astype(np.uint8), "RGBA"); under.alpha_composite(im); im = under
    if k.get("hair") and v == "south":                                            # from the front all hair hangs behind the stalks, and behind the neck: under the chin it was a beard
        a = np.asarray(im).copy(); y, x = np.mgrid[0:H, 0:W]; head = masks(v)["head"]; off = np.abs(x - 256)
        gone = grown(masks(v)["stalk"], 1) | head & (y > 236) | head & (off < 56 * np.sqrt(np.clip((y - 120) / 90., 0, 1))) | (y > (262 if piece == "hair_mane" else 290)) & (off < (300 if piece == "hair_mane" else 48 + .1 * (y - 290)))
        a[gone] = 0; im = Image.fromarray(a, "RGBA")
    if k.get("head") and not k.get("hair"):                                       # no thin line of skin at the edge of what lies close to the skull
        im = Image.fromarray(np.where(N.binary_fill_holes(np.asarray(im)[..., 3] > 200)[..., None] & (np.asarray(im)[..., 3:] > 200), np.asarray(im) | np.array([0, 0, 0, 255], np.uint8), np.asarray(im)), "RGBA")
    if k.get("head"): return im.crop((0, 0, 512, 512))
    if piece == "tall_collar" and v == "north":                                  # from behind one eye on its stalk came out beside it when the head turned a little (the film of Dec 30 2026):
        y, x = np.mgrid[0:H, 0:W].astype(float); wide = 1 + .25 * np.clip((400 - y) / 100, 0, 1); p = pre(im)      # up to the rows of the stalks it spreads a quarter wider
        im = unpre(np.dstack([N.map_coordinates(p[..., i], (y, 256 + (x - 256) / wide), order=1, mode="constant") for i in range(4)]))
    out = unpre(off_body(pre(im), v)); return without_far_rim(out) if piece == "cowl" and v == "north" else out


COLLARS, UNDER = ("tall_collar", "cowl"), ("harness", "field_leathers")      # what is worn round the neck, and which dress has a second cut for under it (Heads.CollarCut of the mod Painted Clothes)


def under_collar(im, v, piece="harness"):
    """A coat as it is worn under a tall collar or a cowl, in the measure of the game: the spikes of the harness and the stiff shoulders of the leathers stood out past it like loose blades, from behind
    the neck piece of each looked out of the cowl, and from the side the red light of the harness burned under the chin. The shoulders lie close, the neck piece is gone from behind, the light is out."""
    y, x = np.mgrid[0:H, 0:W].astype(float); p = pre(im)
    if piece == "harness" and v == "east":
        lit = N.gaussian_filter(((y < 392) & (p[..., 0] > 70) & (p[..., 0] > 1.6 * p[..., 1])).astype(np.float32), 2.5); lit = np.clip(lit * 4, 0, 1)[..., None]
        cloth = p[..., 1:2] * np.array([1., .97, .98]) * .8; p[..., :3] = p[..., :3] * (1 - lit) + np.clip(cloth, 0, 46) * lit; return unpre(p)
    if piece == "harness":
        half = np.interp(y[:, 0], (300, 306, 314, 326, 344, 372), (30, 52, 66, 78, 84, 88)); half[:300] = -1; half[373:] = W
        if v == "south": half[:320] = np.maximum(half[:320], 62)                   # its open collar stands inside the other one
        inside, low = half[:, None] - np.abs(x - 256), 373
    else: t = masks(v)["trunk"]; inside, low = np.where(y < 412, 4 + np.where(t, N.distance_transform_edt(t), -N.distance_transform_edt(~t)), W), 412
    if v == "north": inside = np.where(y < 330, -1, inside)
    p *= np.clip(inside + .5, 0, 1)[..., None]; p[..., :3] *= np.where(y < low, .62 + .38 * np.clip(inside / 9, 0, 1), 1)[..., None]; return unpre(p)


def behind_the_head(im):
    """The cowl from the side: its hollow ended where the head began, and when the head turned a little the ground showed between them. It goes on under the head."""
    a = np.asarray(im).copy(); on = a[..., 3] > 200; head = grown(masks("east")["head"], -3)
    for y in range(262, 336):
        k = np.flatnonzero(on[y])
        if not len(k) or head[y, k].all(): continue
        gap = np.flatnonzero(head[y] & ~on[y] & (np.arange(W) > k[0]) & (np.arange(W) < np.flatnonzero(head[y])[0] + 20))      # no farther: hair is tucked in at the edge of this cloth
        if len(gap): a[y, gap] = (30, 27, 27, 255)
    return Image.fromarray(a, "RGBA")


def without_far_rim(im):
    """The cowl from behind is drawn over the head: its painter showed the dark hole of its neck and the rim before the throat, and it lay before the head like an empty garment. Only the near rim stays, and the head comes up out of it."""
    a = np.asarray(im).astype(np.float32).copy(); on = a[..., 3] > 128; tone = N.gaussian_filter(a[..., :3].mean(2), 1.5); first = np.argmax(on, 0); first[~on.any(0)] = 511; y, x = np.mgrid[0:512, 0:512]; top = int(first.min())
    lab, n = N.label(on & (tone < 38) & (y > top + 6) & (y < top + 70)); size = N.sum(lab > 0, lab, range(1, n + 1)); hole = lab == 1 + int(np.argmax(size)); cols = np.flatnonzero(hole.sum(0) > 3); low = np.full(512, np.nan)
    low[cols] = [np.flatnonzero(hole[:, c])[-1] for c in cols]; k = np.arange(512); side = low[cols[[0, -1]]] - 12      # beside the hole the rim turns down in a round shoulder
    ends = np.interp(k, [cols[0] - 14, cols[0], cols[-1], cols[-1] + 14], [side[0] + 8, side[0], side[1], side[1] + 8]); low = np.where(np.isnan(low), ends, low); low = N.gaussian_filter1d(low, 3)
    gone = (y < low[None] + 1) & (x > cols[0] - 30) & (x < cols[-1] + 30); a[..., 3] *= 1 - N.gaussian_filter(gone.astype(np.float32), 1); a[gone, 3] = 0; return Image.fromarray(a.clip(0, 255).astype(np.uint8), "RGBA")


def ground(piece, get):
    """As it lies on the ground: its front, as large as the canvas takes it."""
    im = get(piece, "south"); im = im.crop(im.getchannel("A").point(lambda a: 255 if a > 40 else 0).getbbox()); k = 232 / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
    out = Image.new("RGBA", (256, 256)); out.alpha_composite(im, ((256 - im.width) // 2, (256 - im.height) // 2)); return out


def paths(piece, v, under=False):
    k = ALL[piece]; n = k["name"]
    if under: return paths(piece, v).replace("Textures/", "Textures/RM_PaintedClothes/UnderCollars/")
    return f"StarWarsRaces/Textures/RimMandrakeSW/Hair/{n}_{v}.png" if k.get("hair") else f"Garments/Textures/Things/Pawn/Humanlike/Apparel/{n}/{n}{'' if k.get('head') else '_Thin'}_{v}.png"


def fit(pieces, out, get):
    for s in pieces:
        for v in VIEWS: f = Path(out) / paths(s, v); f.parent.mkdir(parents=True, exist_ok=True); fitted(s, v, get).save(f, optimize=True)
        for v in VIEWS if s in UNDER else ():
            f = Path(out) / paths(s, v, True); f.parent.mkdir(parents=True, exist_ok=True); fitted(s, v, lambda s, v: under_collar(get(s, v), v, s)).save(f, optimize=True)
        if not ALL[s].get("hair"): ground(s, get).save((Path(out) / paths(s, VIEWS[0])).parent / f"{ALL[s]['name']}.png", optimize=True)


def worn(root):
    def get(piece, v, under=False):
        im = Image.open(Path(root) / paths(piece, v, under)).convert("RGBA")
        if ALL[piece].get("hair"): a = np.asarray(im).astype(float); a[..., :3] *= .22; im = Image.fromarray(a.astype(np.uint8), "RGBA")      # black, as the game dyes it
        if not ALL[piece].get("head"): return on_body(im, v)
        o = Image.new("RGBA", (W, H)); o.paste(im, (0, 0)); return o
    get.cuts = True; return get


def install(pieces, src):
    sys.path.insert(0, str(HERE.parent / "art")); from artwrite import TextureWriter
    tw = TextureWriter(__file__)
    for s in pieces:
        files = [paths(s, v, u) for u in ((False, True) if s in UNDER else (False,)) for v in VIEWS]
        if not ALL[s].get("hair"): files.append(str(Path(files[0]).parent / f"{ALL[s]['name']}.png"))
        for f in files: tw.put((Path(src) / f).read_bytes(), SRC / "RimStarWars" / f)
    tw.report()


def order(piece, v):
    """How the game stacks them: from the front and the side the body's clothes, the head, the hair, the headgear; from behind the head, the clothes, the hair, what lies over the shoulders."""
    k = ALL[piece]
    if k.get("hair"): return 4
    if k.get("head"): return 3.9 if piece == "circlet" else 5
    return {"field_leathers": 0, "throat_rings": 3.5 if v == "north" else 1.5, "tall_collar": 1.8 if v == "south" else 6, "cowl": 6 if v == "north" else 1.8}.get(piece, 3 if v == "north" else 1)


def sheet(pieces, out, get, zoom=.5, start=0):
    w, h = round(W * zoom), round(H * zoom); im = Image.new("RGB", (6 * w, -(-len(pieces) // 2) * h), (112, 100, 82)); d = ImageDraw.Draw(im)
    for i, s in enumerate(pieces):
        for k, v in enumerate(VIEWS):
            c = Image.new("RGBA", (W, H)); m = masks(v); under = getattr(get, "cuts", False) and set(COLLARS) & set(s.split("+")); one = lambda q, v: get(q, v, True) if under and q in UNDER else get(q, v)
            on = sorted(s.split("+"), key=lambda q: order(q, v)); body = np.asarray(wearer(v)).copy(); skin = body.copy(); body[m["head"] & ~m["bare"]] = 0; skin[~grown(m["head"], 1)] = 0
            c.alpha_composite(Image.fromarray(body, "RGBA"))
            for q in on:
                if order(q, v) < 2: c.alpha_composite(one(q, v))
            if "war_helm" not in on: c.alpha_composite(Image.fromarray(skin, "RGBA"))
            for q in on:
                if order(q, v) >= 2: c.alpha_composite(one(q, v))
            c = c.resize((w, h), Image.LANCZOS); im.paste(c, ((i % 2) * 3 * w + k * w, (i // 2) * h), c)
        d.text(((i % 2) * 3 * w + 6, (i // 2) * h + 4), s, fill=(255, 240, 120))
    im.save(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("do"); ap.add_argument("what", nargs="*"); ap.add_argument("--priority", type=int, default=15); ap.add_argument("--out", default=str(WORK / "fit_rakatan")); ap.add_argument("--plans", action="store_true"); a = ap.parse_args()
    if a.do == "plans": sheet(a.what[1:] or list(ALL), a.what[0], plan)
    elif a.do == "words": print("\n\n".join(words(s) for s in a.what or ALL))
    elif a.do == "file": sys.exit(file(a.what or list(ALL), a.priority))
    elif a.do == "state": print("\n".join("%-20s %s" % kv for kv in state(a.what or list(ALL)).items()))
    elif a.do == "fit": fit(a.what or list(ALL), a.out, plan if a.plans else painted)
    elif a.do == "worn": sheet(a.what[1:] or list(ALL), a.what[0], worn(a.out))
    elif a.do == "install": install(a.what or list(ALL), a.out)
    else: ap.error(f"{a.do}: no such thing to do")
