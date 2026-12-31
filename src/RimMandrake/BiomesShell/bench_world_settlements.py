#!/usr/bin/env python3
"""The settlements of the world map without a game: the real shaders and pictures of RM_WorldSettle*, drawn over a real picture of the map with no
settlements on it. Page: design/specs/2026-12-30-world-map-settlements/boundary.md.

  <venv>/bin/python bench_world_settlements.py --grounds DIR --world world.pkl --out DIR [view..] [--hover view:Name ..] [--crop N]
  <venv>/bin/python bench_world_settlements.py --compile          only compile the shaders (no picture is needed)

It needs moderngl, numpy and Pillow, and any OpenGL 4.5 (llvmpipe does). DIR/<view>_clean.png are the grounds; the views (tile, height of the
camera) stand in design/specs/2026-12-30-world-map-settlements/method/views.json. The camera and the placing follow RM_WorldSettlements.cs; the
numbers come out of that file. What it cannot show: clicks, the game's own names and lines, the cost.
"""
import argparse, json, math, os, re, sys, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); SRC = os.path.dirname(os.path.dirname(HERE))
SHADERS = os.path.join(SRC, "RimMandrake/TerminalBiomes/1.7/Shaders")
CS = os.path.join(HERE, "Source/RM_WorldSettlements.cs")
ROWS = os.path.join(SRC, "RimUtinni/UtinniPatches/Defs/WorldMap/RUT_SettlementLooks.xml")
PICS = [os.path.join(SRC, "RimUtinni/UtinniPatches/Textures"), os.path.join(SRC, "RimMandrake/TerminalBiomes/Textures")]
LOOKS = os.path.join(HERE, "WorldLooks/looks.xml")
VIEWS = os.path.join(os.path.dirname(SRC), "design/specs/2026-12-30-world-map-settlements/method/views.json")
# the factions of the save that the grounds were taken from
SAVED = dict(Faction_12="Empire", Faction_5="Hive", Faction_6="FreeDroids", Faction_7="Helix", Faction_11="Blackstar", Faction_4="Wildsteam", Faction_3="Deepwater",
             Faction_2="Hutts", Faction_1="Junkers", Faction_0="Moot", Faction_10="Tusken", Faction_8="Homestead")


def number(name, file=CS, tail="f"):
    m = re.search(r"\b%s = ([\d.]+)%s" % (name, tail), open(file, encoding="utf-8").read())
    if not m: raise SystemExit("RM_WorldSettlements.cs has no number " + name)
    return float(m[1])


def source(name, seen=None):
    """A shader of the game as OpenGL reads it: the parts put in, the sets of the bindings left out."""
    seen = set() if seen is None else seen
    out = []
    for line in open(os.path.join(SHADERS, name), encoding="utf-8"):
        m = re.match(r'\s*#include "(.+?)"', line)
        if m:
            if m[1] not in seen: seen.add(m[1]); out.append(source(m[1], seen))
            continue
        out.append(line)
    s = "".join(out)
    s = re.sub(r"layout\(set = 0, binding = (\d)\) uniform", r"layout(std140, binding = \1) uniform", s)
    s = re.sub(r"layout\(set = 2, binding = 0\) uniform", "layout(std140, binding = 2) uniform", s)
    s = re.sub(r"layout\(set = 2, binding = (\d)\) uniform sampler2D", r"layout(binding = \1) uniform sampler2D", s)
    return s.replace("layout(push_constant) uniform Push { mat4 modelMatrix; } push;", "const struct { mat4 modelMatrix; } push = { mat4(1.0) };")


def programs(ctx):
    v = source("RM_WorldFx.vert.glsl")
    return {k: ctx.program(vertex_shader=v, fragment_shader=source("RM_WorldSettle%s.frag.glsl" % k)) for k in ("Ground", "Town", "Seal", "Holo")}


def rows():
    out = {}
    for d in ET.parse(ROWS).getroot():
        f = lambda k, o: float(d.findtext(k, str(o)))
        rgb = lambda k: [int(x) / 255 for x in re.findall(r"\d+", d.findtext(k))]
        out[d.findtext("defName").split("_")[-1]] = dict(town=d.findtext("town"), ground=d.findtext("ground"), lamps=d.findtext("lamps"), seal=d.findtext("seal"), sign=d.findtext("sign"),
            townSize=f("townSize", .8), groundSize=f("groundSize", 1.3), townLight=f("townLight", 1), groundLight=f("groundLight", 1), fromLand=f("fromLand", .22),
            windows=rgb("windows"), hologram=rgb("hologram"), firesByDay=f("firesByDay", 0), smokeGrey=f("smokeGrey", .7),
            chimneys=[[float(x) for x in re.findall(r"[\d.]+", li.text)] for li in d.findall("chimneys/li")])
    return out


def zoomed(name): return number(name, os.path.join(HERE, "Source/RM_WorldZoomKernel.cs"), "")
def near_(name): return number(name, os.path.join(HERE, "Source/RM_KnownPlacesKernel.cs"), "")


def parts(at, family, always):
    """RM_KnownPlacesKernel.Part: the reach at which each seal parts from its neighbours."""
    d = lambda a, b: math.dist(a, b)
    near, out = [min([d(a, o) * near_("Town") for o in always] or [math.inf]) for a in at], [None] * len(at)
    while None in out:
        k = max((i for i in range(len(at)) if out[i] is None), key=lambda i: (near[i], -i)); out[k] = near[k]
        near = [min(n, d(at[i], at[k]) * (1 if family[i] == family[k] else near_("OtherFamily"))) for i, n in enumerate(near)]
    return out


def smooth(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a))); return t * t * (3 - 2 * t)


class Bench:
    def __init__(self, world):
        import moderngl, numpy as np, pickle
        self.gl, self.np = moderngl, np
        self.ctx = moderngl.create_standalone_context(backend="egl", require=450)
        self.prog = programs(self.ctx)
        self.W = pickle.load(open(world, "rb")); self.vec = np.asarray(self.W["vec"], float); self.nb = self.W["nb"]
        self.tile = float(np.median([np.linalg.norm(self.vec[self.nb[a][0]] - self.vec[a]) for a in range(100, 3000, 7)]))
        self.rows, self.tex = rows(), {}
        self.S = [dict(s, p=SAVED[s["faction"]]) for s in self.W["settlements"] if s["faction"] in SAVED]
        look = next(l for l in ET.parse(LOOKS).getroot().iter("look") if l.get("key") == "Orbit")
        self.colour = {b.get("def"): [int(x) / 255 for x in b.get("colour").split(",")] for b in look if b.tag in ("biome", "water") and b.get("colour")}
        self.wet = {b.get("def") for b in look if b.tag == "water"}
        g, c = look.find("grade"), look.find("coast"); trip = lambda s: [float(x) for x in s.split(",")]
        self.cast = trip(g.get("cast"))
        self.fixed = dict(_Grade=[float(g.get(k)) for k in ("saturation", "contrast", "lift", "gain")], _Cast=self.cast + [1], _Dark=trip(g.get("dark")) + [float(g.get("depth"))],
                          _Coast=[float(c.get(k)) for k in ("start", "ragged", "width")] + [0])

    def picture(self, path):
        from PIL import Image
        if path not in self.tex:
            f = next(p for p in (os.path.join(d, path + ".png") for d in PICS) if os.path.exists(p))
            im = Image.open(f).convert("RGBA")
            t = self.ctx.texture(im.size, 4, im.tobytes()); t.build_mipmaps(); t.filter = (self.gl.LINEAR_MIPMAP_LINEAR, self.gl.LINEAR); t.repeat_x = t.repeat_y = False
            self.tex[path] = t
        return self.tex[path]

    def draw(self, prog, verts, tris, textures, **fields):
        np = self.np
        if not len(tris): return
        names = ["_Color", "_Show", "_Town", "_Land", "_Light", "_Smoke0", "_Smoke1", "_Smoke2", "_Coast", "_Grade", "_Cast", "_Dark", "_Holo", "_Name"]
        std = dict(_Color=[1, 1, 1, 1], _Smoke0=[0] * 4, _Smoke1=[0] * 4, _Smoke2=[0] * 4)
        u = self.ctx.buffer(np.array([fields.get(n, self.fixed.get(n, std.get(n, [0] * 4))) for n in names], "f4").tobytes()); u.bind_to_uniform_block(2)
        for i, t in enumerate(textures): t.use(i + 1)
        p = self.prog[prog]
        vb, ib = self.ctx.buffer(np.array(verts, "f4").tobytes()), self.ctx.buffer(np.array(tris, "i4").tobytes())
        attr = [("inPosition", "3f"), ("inColor", "4f"), ("inUv0", "4f"), ("inUv1", "4f")]
        layout = " ".join(f if n in p else "%dx4" % int(f[0]) for n, f in attr)
        self.ctx.vertex_array(p, [(vb, layout, *[n for n, _ in attr if n in p])], ib).render()

    def view(self, centre, alt, ground, hover=None, own=(), blank=(), clock=40.0, name_px=None):
        """The map from over one tile. ground = a picture of it. Gives the picture and the marks."""
        np, V = self.np, self.vec
        h, w = ground.shape[:2]
        n = V[centre]; right = np.cross(n, [0, 1, 0]); right /= np.linalg.norm(right); up = np.cross(right, n)      # the game's space is left-handed
        focal = h / 2 / math.tan(math.radians(10)); eye = n * alt; R = 100.0
        view = np.eye(4); view[0, :3], view[1, :3], view[2, :3] = right, up, n; view[:3, 3] = -view[:3, :3] @ eye
        near, far = 1.0, 2000.0; pr = np.zeros((4, 4)); pr[0, 0], pr[1, 1] = 2 * focal / w, 2 * focal / h
        pr[2, 2], pr[2, 3], pr[3, 2] = -(far + near) / (far - near), -2 * far * near / (far - near), -1
        vp = (pr @ view).astype("f4")
        self.ctx.buffer(vp.T.tobytes()).bind_to_uniform_block(0)
        self.ctx.buffer(np.concatenate([np.array([-1, 0, 0, 0], "f4"), view.T.astype("f4").ravel(), vp.T.ravel()]).tobytes()).bind_to_uniform_block(1)
        fb = self.ctx.simple_framebuffer((w, h), 4); fb.use()
        base = self.ctx.texture((w, h), 3, ground[::-1].tobytes(), alignment=1); base.use(0)
        self.ctx.disable(self.gl.BLEND)
        quad = self.ctx.program(vertex_shader="#version 450\nout vec2 u;void main(){u=vec2(gl_VertexID%2,gl_VertexID/2);gl_Position=vec4(u*2-1,0,1);}",
                                fragment_shader="#version 450\nlayout(binding=0) uniform sampler2D t;in vec2 u;out vec4 o;void main(){o=vec4(texture(t,u).rgb,1);}")
        self.ctx.vertex_array(quad, []).render(self.gl.TRIANGLE_STRIP, vertices=4)
        self.ctx.enable(self.gl.BLEND); self.ctx.blend_func = self.gl.ONE, self.gl.ONE_MINUS_SRC_ALPHA

        town, seal = 1 - smooth(number("townFrom"), number("townGone"), alt), smooth(number("sealFrom"), number("sealWhole"), alt)
        rim = R / alt; disc = focal * math.tan(math.asin(rim)); wide = lambda x: 1 / math.sqrt((x / R) ** 2 - 1)
        ground_ = 1 - smooth(zoomed("FadeFrom"), zoomed("FadeGone"), alt); full = max(number("sealSize") * h, 30) / 2 * min(1, wide(alt) / wide(zoomed("FullSize")))
        px, own_px = full * (.4 + .6 * ground_), max(full * 1.12, number("ownLeast"))
        reach = zoomed("Widest") * min(1, max(0, (alt - zoomed("ThinFrom")) / (zoomed("ThinMost") - zoomed("ThinFrom"))))
        rest = [s for s in self.S if s["name"] not in own]
        part = {id(s): p for s, p in zip(rest, parts([V[s["tile"]] for s in rest], [s["faction"] for s in rest], [V[s["tile"]] for s in self.S if s["name"] in own]))}
        marks = []
        for s in self.S:
            at = V[s["tile"]]; d = at * R - eye; depth = -float(d @ n)
            if float(at @ n) <= rim: continue
            spot = np.array([d @ right, d @ up]) / depth * focal; p = s["p"]; mine = s["name"] in own; bare = p in blank
            lit = .5 + .5 * at[0]; share = 1.0 if mine or bare else seal; size = own_px if mine else px
            along, high = float(at @ n), min(alt, zoomed("ThinMost")) / R; faces = (high * along - 1) / math.sqrt(high * high - 2 * high * along + 1)      # RM_WorldZoomKernel.Faces
            stands = mine or reach <= 0 or part[id(s)] * faces / reach >= 1.075
            turn = s["tile"] * 0.6180339887498949 % 1.0; goes = zoomed("LeaveFrom") + turn * (zoomed("FadeGone") - zoomed("LeaveOver") - zoomed("LeaveFrom"))
            m = smooth(.2, 1.2, (disc - float(np.linalg.norm(spot))) / size)
            marks.append(dict(s=s, p=p, at=at, depth=depth, near=m, spot=spot, seen=spot, own=mine, bare=bare, seal=share * m * stands * (1 if mine else 1 - smooth(goes, goes + zoomed("LeaveOver"), alt)), dark=1 - smooth(.44, .54, lit), r=size))
        marks.sort(key=lambda k: not k["own"]); shown = [k for k in marks if k["seal"] > .003]

        def fields(p):
            r = self.rows[p]; f = dict(_Show=[town, clock, 1, 0], _Town=[r["townSize"], r["groundSize"], r["townLight"], r["groundLight"]], _Land=[r["fromLand"], .16, 1, 0],
                                       _Light=r["windows"] + [r["firesByDay"]], _Color=[1 + (c - 1) * .5 for c in self.cast] + [1])
            for i, c in enumerate(r["chimneys"][:3]): f["_Smoke%d" % i] = c + [r["smokeGrey"], 1]
            return f
        tiles = {}
        for k in marks:
            if not (k["own"] or k["bare"]) and town > .003: tiles.setdefault(k["p"], []).append(k)
        meshes = {p: self.tiles_of(t) for p, t in tiles.items()}
        for p, (v, t) in meshes.items(): self.draw("Ground", v, t, [self.picture(self.rows[p]["ground"])], **fields(p))
        for p, (v, t) in meshes.items(): self.draw("Town", v, t, [self.picture(self.rows[p]["town"]), self.picture(self.rows[p]["lamps"])], **fields(p))

        def quad_at(k, mid, unit, box, show, more, side=1):
            world = k["depth"] / focal; p = k["at"] * R + (right * (mid[0] - k["spot"][0]) + up * (mid[1] - k["spot"][1])) * world; out = []
            for x, y in ((box[0], box[1]), (box[2], box[1]), (box[2], box[3]), (box[0], box[3])):
                out.append([*(p + (right * x + up * y * side) * unit * world), 1, 1, 1, 1, x, y, show, k["dark"], *more])
            return out
        T2 = [0, 1, 2, 0, 2, 3]
        from PIL import ImageFont
        shape = lambda k: k["r"] * (1 if k["own"] or k["bare"] else .6 + .4 * seal)
        over = next((k for k in marks if hover == k["s"]["name"]), None)
        if over:
            t = min(1, max(0, (alt - 140) / 260)); size = max(h * (number("signClose") + t * (number("signFar") - number("signClose"))), 52)
            font = ImageFont.truetype("/mnt/c/Windows/Fonts/arial.ttf", 25); half = font.getlength(hover) / 2 / size
            foot = over["spot"] + (over["seen"] - over["spot"]) * over["seal"]; up_down = -1 if foot[1] + (number("NameAt") + .45) * size > h / 2 - 60 else 1

        def under(k):
            if not over or k is over or k["own"]: return False
            d = (k["seen"] - foot) / size; r = k["r"] / size; y = d[1] * up_down
            return math.hypot(d[0], y - number("SignUp")) < .55 + .8 * r or abs(d[0]) < half + .8 * r and abs(y - number("NameAt")) < .36 + .9 * r or abs(d[0]) < .8 * r and 0 < y < number("SignUp")
        for k in shown[::-1]:
            if under(k): continue
            r = self.rows[k["p"]]
            self.draw("Seal", quad_at(k, k["seen"], shape(k), (-1.8, -1.8, 1.8, 1.8), k["seal"], [1 if k["own"] else 0, *(-k["seen"] / shape(k)), disc / shape(k)]), T2,
                      [self.picture("World/RM_Settlements/Blank" if k["bare"] else r["seal"]), self.picture(r["sign"])], _Show=[1, clock, 1, 1 if k["bare"] else 0], _Light=(r["windows"] if not k["bare"] else [0, 0, 0]) + [0])
        name = None
        if over:
            r = self.rows[over["p"]]; wide = max(1.05, half * 1.9 + .35)
            self.draw("Holo", quad_at(over, foot, size, (-wide, -.6, wide, number("NameAt") + .8), 1, [over["seal"], shape(over) * (1.22 if over["own"] else 1) / size, 0, 0], up_down), T2, [self.picture(r["sign"])],
                      _Show=[1, clock, 0, 0], _Holo=r["hologram"] + [1], _Name=[half, 15 / size, up_down, 0])
            name = (hover, font, foot[0] + w / 2, h / 2 - foot[1] - number("NameAt") * up_down * size, r["hologram"])
        out = np.frombuffer(fb.read(components=3), "u1").reshape(h, w, 3)[::-1].copy()
        if name:
            from PIL import Image, ImageDraw
            im = Image.fromarray(out); d = ImageDraw.Draw(im); c = tuple(int(255 * (x * .45 + .55)) for x in name[4])
            dark = Image.new("L", im.size, 0); e = ImageDraw.Draw(dark)
            for x, y in ((-2, -2), (-2, 2), (2, -2), (2, 2)): e.text((name[2] + x, name[3] + y), name[0], font=name[1], fill=215, anchor="mm")
            im.paste((0, 0, 0), (0, 0), dark)
            d.text((name[2], name[3]), name[0], font=name[1], fill=c, anchor="mm"); out = np.asarray(im)
        return out, marks

    def tiles_of(self, towns):
        np, V = self.np, self.vec; verts, tris = [], []
        for k in towns:
            mid = k["s"]["tile"]; up = V[mid]; east = np.cross(up, [0, 1, 0]); east /= np.linalg.norm(east); north = np.cross(east, up)
            around = [mid]
            for _ in range(2): around += [int(b) for a in list(around) for b in self.nb[a] if b >= 0]
            around = list(dict.fromkeys(around)); corner = {i: len(verts) + j for j, i in enumerate(around)}
            land = self.colour.get(self.W["biome"][mid], [.5, .5, .5])
            for i in around:
                c = float(np.clip(V[i] @ up, -1, 1)); r = math.acos(c) / self.tile; way = V[i] - c * up; l = np.linalg.norm(way); way = way / l if l > 1e-9 else way
                verts.append([*(V[i] * 100.05), *land, 1, r * (way @ east), r * (way @ north), 0 if self.W["biome"][i] in self.wet and i != mid else 1, 0, (mid * 7919 % 9973) / 9973, 0, 0, 0])
                near = set(int(x) for x in self.nb[i])
                for a in near:
                    for b in near:
                        if i < a < b and a in corner and b in corner and b in self.nb[a]: tris += [corner[i], corner[a], corner[b]]
        return verts, tris


def main():
    a = argparse.ArgumentParser(); a.add_argument("views", nargs="*"); a.add_argument("--grounds"); a.add_argument("--world"); a.add_argument("--out")
    a.add_argument("--hover", action="append", default=[]); a.add_argument("--own", action="append", default=[]); a.add_argument("--blank", action="append", default=[])
    a.add_argument("--compile", action="store_true"); a.add_argument("--altitude", type=float); a.add_argument("--clock", type=float, default=40)
    o = a.parse_args()
    if o.compile:
        import moderngl
        programs(moderngl.create_standalone_context(backend="egl", require=450)); print("four shaders compile"); return
    import numpy as np
    from PIL import Image
    b = Bench(o.world); views = json.load(open(VIEWS)); hover = dict(x.split(":", 1) for x in o.hover); os.makedirs(o.out, exist_ok=True)
    for v in o.views or views:
        tile, alt = views[v]
        g = np.asarray(Image.open(os.path.join(o.grounds, v + "_clean.png")).convert("RGB"))
        im, marks = b.view(tile, o.altitude or alt, g, hover.get(v), set(o.own), set(o.blank), o.clock)
        f = os.path.join(o.out, v + ".png"); Image.fromarray(im).save(f); print(f, len(marks), "settlements")


if __name__ == "__main__": main()
