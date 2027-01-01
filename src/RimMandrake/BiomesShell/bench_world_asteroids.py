#!/usr/bin/env python3
"""The asteroids of the world map without a game: the real shader, sheets and looks. Page: design/specs/2026-12-30-asteroid-line/look.md.

  <venv>/bin/python bench_world_asteroids.py --out DIR [view..] [--size 1028x749] [--ground PICTURE] [--sheets DIR] [--clock 40]
  <venv>/bin/python bench_world_asteroids.py --out DIR --lineup [--px 300]     each look by each of its shapes, half in the sun
  <venv>/bin/python bench_world_asteroids.py --out DIR [view..] --belt 1.0      the same with the belt (belt.md) at this density
  <venv>/bin/python bench_world_asteroids.py --compile                          only compile the shader
  <venv>/bin/python bench_world_asteroids.py --check [--shader FILE]            the promises that a picture can break, one line of JSON (selftest_world_asteroids.py)
  <venv>/bin/python bench_world_asteroids.py --time [--belt 1.0]                milliseconds of the graphics card for each view: the asteroids, and the belt when it is there

It needs moderngl, numpy and Pillow and any OpenGL 4.5. Use llvmpipe: with GALLIUM_DRIVER=d3d12 each picture was black on Archmagi (2026-12-30). The numbers of the placing
come out of RM_WorldAsteroids.cs. The planet is a plain ball here. What the bench cannot show: clicks, the rings, the real ground, the frame of the game.
"""
import argparse, itertools, json, math, os, re, sys, xml.etree.ElementTree as ET
HERE = os.path.dirname(os.path.abspath(__file__)); RM = os.path.dirname(HERE)
SHADERS = os.path.join(RM, "TerminalBiomes/1.7/Shaders")
SHEETS = os.path.join(RM, "TerminalBiomes/1.7/WorldAsteroids")
LOOKS = os.path.join(RM, "TerminalBiomes/1.7/Defs/WorldAsteroids/RM_AsteroidLooks.xml")
LINE = os.path.join(RM, "TerminalBiomes/Defs/AsteroidLine/RM_AsteroidLine.xml")
TILES = os.path.join(os.path.dirname(os.path.dirname(RM)), "world/world_orbit_tiles_sub5.csv")
CS = os.path.join(HERE, "Source/RM_WorldAsteroids.cs"); BELT = os.path.join(HERE, "Source/RM_WorldBelt.cs")
ORBIT = 130.0
# longitude, latitude, distance from the middle of the planet: the views of the pictures of the game
VIEWS = {"1_sun_side": (0, 5, 1100), "2_edge_of_day": (80, 5, 900), "3_night_side": (180, 5, 1100), "4_oblique": (35, 28, 1100), "5_close": (88, 2, 430), "6_edge_near": (75, 0, 600)}


def number(name, file=CS):
    m = re.search(r"\b%s = ([\d.]+)f" % name, open(file, encoding="utf-8").read())
    if not m: raise SystemExit("%s has no number %s" % (os.path.basename(file), name))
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


def program(ctx, fragment="RM_WorldAsteroid.frag.glsl", vertex="RM_WorldAsteroid.vert.glsl"):
    return ctx.program(vertex_shader=source(vertex), fragment_shader=source(fragment))   # os.path.join keeps a full path as it is


def looks():
    trip = lambda t: [float(x) for x in re.findall(r"[\d.]+", t)]
    return {d.findtext("defName").split("_")[-1]: dict(stone=trip(d.findtext("stone")), ore=trip(d.findtext("ore") or "(0.8,0.8,0.8)"), much=float(d.findtext("much") or 0.7),
            shine=float(d.findtext("shine") or 0), shapes=[int(li.text) for li in d.findall("shapes/li")]) for d in ET.parse(LOOKS).getroot()}


def direction(lon, lat):
    lo, la = math.radians(lon), math.radians(lat)
    return [math.cos(la) * math.sin(lo), math.sin(la), -math.cos(la) * math.cos(lo)]       # the frame of the game: the sun stands at 0, 0


class Bench:
    def __init__(self, sheets, fragment="RM_WorldAsteroid.frag.glsl"):
        import moderngl, numpy as np
        from PIL import Image
        self.gl, self.np = moderngl, np
        self.ctx = moderngl.create_standalone_context(require=450, **({} if os.name == "nt" else {"backend": "egl"}))
        self.prog = program(self.ctx, fragment); self.looks = looks()
        for i, n in enumerate(("Shape", "Ground")):
            im = Image.open(os.path.join(sheets, n + ".png"))
            t = self.ctx.texture(im.size, 4, im.tobytes()); t.build_mipmaps(); t.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR); t.repeat_x = t.repeat_y = False
            t.use(i + 1)

    def line(self):
        """Each rock of the line and each stray on its real tile, with an ore by chance."""
        np = self.np; rng = np.random.default_rng(4); at = [r.split(",") for r in open(TILES).read().split("\n")[1:] if r]
        P = np.array([direction(float(lo), float(la)) for _, lo, la in at]); d = ET.parse(LINE).getroot()[0]; n = int(d.findtext("rocks")); first = float(d.findtext("first"))
        ways = [[math.cos(a), math.sin(a), 0] for a in (2 * math.pi * (k + first) / n for k in range(n))]
        ways += [direction(float(s.findtext("longitude")), float(s.findtext("latitude"))) for s in d.find("strays")]
        names = [k for k in self.looks if k not in ("Common", "Plasteel", "Machines")]
        out = []
        for w in ways:
            l = self.looks[names[rng.integers(len(names))]]; q = rng.normal(size=4); q /= np.linalg.norm(q) * (1 if q[3] > 0 else -1)
            out.append(dict(at=P[int((P @ np.array(w)).argmax())] * ORBIT, turn=q[:3], look=l, shape=l["shapes"][rng.integers(len(l["shapes"]))],
                            size=number("sizeSmall") + (number("sizeLarge") - number("sizeSmall")) * rng.random(), halo=[0, 0, 0, 0], lamp=0))
        return out

    def belt(self, density=1.0, kept=None):
        """What RM_WorldBelt.cs makes of the pieces of RM_AsteroidBeltKernel.cs: for each kind the points of its squares, and for the rocks their orders."""
        np = self.np
        if kept and os.path.exists(kept): n, got = json.load(open(kept))
        else:
            import belt_pieces as bp
            n = bp.numbers(); got = bp.run(bp.rows(n, density))
            if kept: json.dump((n, got), open(kept, "w"))
        stone = np.array(n["stone"]); self.kinds = {}; self.orders = {}
        for kind in ("dust", "gravel", "rocks"):
            p = np.array(got[kind]); c = np.zeros((len(p), 4, 23), "f4"); at = p[:, :3] * [1, 1, -1]                      # the sun stands at 0, 0, -1; x and y as they are
            light, warm = p[:, 8:9], p[:, 9:10]
            c[:, :, :3] = at[:, None]; c[:, :, 7:9] = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; c[:, :, 9] = p[:, 3:4]
            c[:, :, 10] = float(n["dustThick"]) * light if kind == "dust" else 1
            c[:, :, 11:14] = p[:, None, 4:7]; hue = stone if kind == "dust" else np.clip(stone * (1 + number("stoneLight", BELT) * light) * (1 + number("stoneWarm", BELT) * warm * [1, 0, -1.2]), 0, 1)
            c[:, :, 15:18] = np.broadcast_to(hue, (len(p), 3))[:, None]; c[:, :, 18] = np.array(n["shapes"])[p[:, 7:8].astype(int)]
            c[:, :, 19:22] = c[:, :, 15:18]; c[:, :, 22] = 0.2
            self.kinds[kind] = (at, self.ctx.buffer(c.tobytes()))
        self.belt_programs = {k: program(self.ctx, f, "RM_WorldAsteroidBelt.vert.glsl") for k, f in (("dust", "RM_WorldAsteroidDust.frag.glsl"), ("rocks", "RM_WorldAsteroid.frag.glsl"))}

    def draw_belt(self, eye):
        np = self.np; ways = np.array([w for w in itertools.product((-1, 0, 1), repeat=3) if any(w)], float); ways /= np.linalg.norm(ways, axis=1)[:, None]
        which = int((ways @ eye).argmax()); way = ways[which] * number("orderFrom", BELT)
        for kind, (at, vb) in self.kinds.items():
            if (id(vb), which) not in self.orders:
                order = np.argsort(-np.linalg.norm(at - way, axis=1)) if kind == "rocks" else np.arange(len(at))
                self.orders[id(vb), which] = self.ctx.buffer((order[:, None] * 4 + [0, 1, 2, 0, 2, 3]).astype("i4").tobytes())
            ib = self.orders[id(vb), which]
            self.ctx.vertex_array(self.belt_programs["dust" if kind == "dust" else "rocks"], [(vb, "3f 4f 4f 4f 4f 4f", "inPosition", "inColor", "inUv0", "inUv1", "inUv2", "inUv3")], ib, skip_errors=True).render()

    orders = {}
    kinds = None                       # of the belt
    veil = (1, 1)                      # _Veil: how much of all is seen, and of what stands before the globe

    def draw(self, rocks, eye, right, up, size, ground=None, clock=40.0, planet=True, focal=None, timed=False, sun=(0, 0, -1)):
        np = self.np; w, h = size; eye = np.array(eye, float); n = np.cross(up, right); n = n if n @ eye > 0 else -n
        focal = focal or h / 2 / math.tan(math.radians(10))
        view = np.eye(4); view[0, :3], view[1, :3], view[2, :3] = right, up, n; view[:3, 3] = -view[:3, :3] @ eye
        near, far = 1.0, 4000.0; pr = np.zeros((4, 4)); pr[0, 0], pr[1, 1] = 2 * focal / w, 2 * focal / h
        pr[2, 2], pr[2, 3], pr[3, 2] = -(far + near) / (far - near), -2 * far * near / (far - near), -1
        vp = (pr @ view).astype("f4")
        self.ctx.buffer(vp.T.tobytes()).bind_to_uniform_block(0)
        self.ctx.buffer(np.concatenate([np.array([*(-np.array(sun)), 0], "f4"), view.T.astype("f4").ravel(), vp.T.ravel()]).tobytes()).bind_to_uniform_block(1)
        self.ctx.buffer(np.array([1, 1, 1, 1, 0, 1, 0, 0, *self.veil, 0, 0, clock, 0, 0, 0], "f4").tobytes()).bind_to_uniform_block(2)
        fb = self.ctx.simple_framebuffer((w, h), 4); fb.use(); fb.clear(.068, .092, .122, 1)
        quad = "#version 450\nout vec2 u;void main(){u=vec2(gl_VertexID%2,gl_VertexID/2);gl_Position=vec4(u*2-1,0,1);}"
        self.ctx.disable(self.gl.BLEND)
        if ground is not None:
            t = self.ctx.texture((w, h), 3, ground[::-1].tobytes(), alignment=1); t.use(0)
            self.ctx.vertex_array(self.ctx.program(vertex_shader=quad, fragment_shader="#version 450\nlayout(binding=0) uniform sampler2D t;in vec2 u;out vec4 o;void main(){o=vec4(texture(t,u).rgb,1);}"), []).render(self.gl.TRIANGLE_STRIP, vertices=4)
        elif planet:
            p = self.ctx.program(vertex_shader=quad, fragment_shader="""#version 450
                uniform vec3 e, r, p, f; uniform vec2 k; in vec2 u; out vec4 o;
                void main(){ vec3 d=normalize(f+r*(u.x*2-1)*k.x+p*(u.y*2-1)*k.y); float b=dot(e,d), c=dot(e,e)-1e4, q=b*b-c; if(q<0) discard; vec3 n=(e+d*(-b-sqrt(q)))/100;
                float l=smoothstep(.45,.55,.5-.5*n.z); vec3 a=mix(vec3(.74,.58,.38),vec3(.52,.42,.32),.5+.5*sin(n.x*19+sin(n.y*23)*2)); o=vec4(a*mix(vec3(.24,.30,.36),vec3(1),l),1); }""")
            for name, v in (("e", eye), ("r", right), ("p", up), ("f", -n)): p[name].value = tuple(float(x) for x in v)
            p["k"].value = (w / 2 / focal, h / 2 / focal); self.ctx.vertex_array(p, []).render(self.gl.TRIANGLE_STRIP, vertices=4)
        self.ctx.enable(self.gl.BLEND); self.ctx.blend_func = self.gl.ONE, self.gl.ONE_MINUS_SRC_ALPHA
        if self.kinds and not timed: self.draw_belt(eye)
        verts, tris = [], []
        for k in sorted(rocks, key=lambda k: float((k["at"] - eye) @ n)):
            depth = -float((k["at"] - eye) @ n); R = max(k["size"], k.get("least", number("leastPixels") * (k["size"] / number("sizeLarge") + .25)) * depth / focal); g = 1.10 * R * (1.6 if k["halo"][3] and not k.get("mark") or k.get("shadow") else 1); l = k["look"]
            i = len(verts); tris += [i, i + 1, i + 2, i, i + 2, i + 3]
            for x, y in ((-g, -g), (g, -g), (g, g), (-g, g)):
                verts.append([*(k["at"] + np.array(right) * x + np.array(up) * y), *k["halo"], *k["at"], R, *k["turn"], k.get("show", 1), *l["stone"], k["shape"] + l["shine"] * .8, *l["ore"], l["much"] * .98 + 2 * k["lamp"] + 4 * k.get("mark", 0) + 8 * k.get("shadow", 0)])
        if not verts: return np.frombuffer(fb.read(components=3), "u1").reshape(h, w, 3)[::-1].copy()
        vb, ib = self.ctx.buffer(np.array(verts, "f4").tobytes()), self.ctx.buffer(np.array(tris, "i4").tobytes())
        names = ["inPosition", "inColor", "inUv0", "inUv1", "inUv2", "inUv3"]
        va = self.ctx.vertex_array(self.prog, [(vb, "3f 4f 4f 4f 4f 4f", *names)], ib)
        if timed:
            best = []
            for _ in range(30):
                q = self.ctx.query(time=True)
                with q:
                    if self.kinds: self.draw_belt(eye)
                    va.render()
                self.ctx.finish(); best.append(q.elapsed / 1e6)
            return sorted(best)[len(best) // 2]
        va.render()
        return np.frombuffer(fb.read(components=3), "u1").reshape(h, w, 3)[::-1].copy()

    def view(self, name, size, **k):
        np = self.np; lon, lat, far = VIEWS[name]; n = np.array(direction(lon, lat)); right = np.cross(n, [0, 1, 0]); right /= np.linalg.norm(right)
        rocks = k.pop("rocks", None) or self.line()
        if self.kinds:
            for q in rocks:                                                                      # Mark() of RM_WorldAsteroids.cs
                see = n * far - q["at"]; day = -float(see[2]) / np.linalg.norm(see); a = number("markDay") * (.5 + .5 * day) + number("markNight") * (.5 - .5 * day)
                q.update(mark=1, halo=[*(np.array(q["look"]["ore"]) * .65 + .35), a])
        return self.draw(rocks, n * far, right, np.cross(right, n), size, **k)

    def lineup(self, px, sun):
        """Rows = looks, columns = their shapes, as seen from straight before them."""
        np = self.np; rng = np.random.default_rng(7); rocks = []; names = list(self.looks); cols = max(len(l["shapes"]) for l in self.looks.values()); far = 3000.0
        focal = px * 0.46 * far / 5.0
        for y, n in enumerate(names):
            for x, s in enumerate(self.looks[n]["shapes"]):
                q = rng.normal(size=4); q /= np.linalg.norm(q) * (1 if q[3] > 0 else -1); u = px * far / focal
                rocks.append(dict(at=np.array([(x - (cols - 1) / 2) * u, ((len(names) - 1) / 2 - y) * u, 1000.]), turn=q[:3], look=self.looks[n], shape=s, size=5.0, halo=[0] * 4, lamp=0, least=0))
        eye = np.array([0, 0, 1000. + far])                                                  # far off, so that each is seen from the front; the planet is not there
        return self.draw(rocks, eye, np.array([1., 0, 0]), np.array([0, 1., 0]), (cols * px, len(names) * px), planet=False, focal=focal, sun=sun)


    def one(self, at, eye, sun=(0, 0, -1), size=5.0, halo=(0, 0, 0, 0), px=160, shape=3, look="Common", mark=0, **more):
        """One rock in the middle of the picture, seen from `eye`; as numbers from 0 to 1, with its half width in pixels = px * 0.4."""
        np = self.np; at, eye = np.array(at, float), np.array(eye, float); n = (eye - at) / np.linalg.norm(eye - at); right = np.cross([0, 1, 0], n); right /= np.linalg.norm(right)
        rock = dict(at=at, turn=np.array([.3, .5, .1]), look=self.looks[look], shape=shape, size=size, halo=list(halo), lamp=0, least=0, mark=mark, shadow=more.get("shadow", 0))
        return self.draw([rock], eye, right, np.cross(n, right), (px, px), planet=False, focal=px * .4 / size * np.linalg.norm(eye - at), sun=sun).astype(float).mean(-1) / 255

    def check(self):
        """Readings of real pictures; the bars stand in selftest_world_asteroids.py."""
        np = self.np; h = 80; y, x = np.mgrid[h - .5:-h:-1, -h + .5:h]; d = np.hypot(x, y) / (h * .8); sky = np.mean([.068, .092, .122]); out = {}
        unit = lambda v: np.array(v, float) / np.linalg.norm(v)
        def lean(im, way): lit = np.clip(im - sky - .03, 0, None) * (d < 1); return float((lit * (x * way[0] + y * way[1])).sum() / max(lit.sum(), 1e-6) / (h * .8))
        far = [0, 0, 5000.]                                                                      # no planet near: only the rock and the sun
        out["lean_free"] = min(lean(self.one(far, [0, 0, 5600.], unit([math.cos(a), math.sin(a), .2])), (math.cos(a), math.sin(a))) for a in np.arange(0, 6.2, .8))
        # the true place, sun and cameras: a rock of the line, seen from three sides; the sun stands at 0, 0, -1
        leans = []
        for eye in ([700., 60, -400], [700., 60, 300], [-300., 500, -700]):
            n = unit(np.array(eye) - [0, 130., 0]); right = unit(np.cross([0, 1, 0], n)); up = np.cross(n, right); way = unit([-right[2], -up[2]]); leans.append(lean(self.one([0, 130., 0], eye), way))
        out["lean_turned_camera"] = min(leans)
        bright = lambda im: float(im[d < .75].mean())
        full, back = self.one(far, [0, 0, 5600.], (0.1, 0.1, 1)), self.one(far, [0, 0, 5600.], unit([.1, .1, -1]))
        out["full"], out["dark"] = bright(full), bright(back)
        out["specks_past_the_shadow_edge"] = float(np.mean([(self.one(far, [0, 0, 5600.], unit([1, 0, .12]), shape=k)[(d < .8) & (x < -6)] > .12).mean() for k in (0, 3, 4, 7)]))
        out["behind_the_planet"] = [bright(self.one([0, o, 60.], [600., o, 60.], look="Silver")) for o in (60., 100.4, 112.)]          # deep in the shadow, on its edge, out of it
        out["found_in_shadow"] = float(np.abs(self.one([0, 40., 110.], [600., 40., 110.], look="Silver") - sky)[d < 1].mean())
        out["seen_through_the_planet"] = float(np.ptp(self.one([0, 0, 130.], [0, 0, -700.])[d < .5]))
        out["past_the_edge"] = float(np.abs(full - sky)[d > 1.03].max())
        out["halo"] = float((self.one(far, [0, 0, 5600.], (0.1, 0.1, 1), halo=(.8, .9, 1, .85)) - sky)[(d > 1.0) & (d < 1.1)].mean())
        # from the night side, a rock beside the planet (the planet is on the left): its form shows on that side alone, and one that can be flown to is lighter, with no ring round it
        night = [[self.one([130., 0, 0], [130., 0, 700.], look=l, **k) for l in self.looks] for k in ({}, dict(halo=(.8, .8, .8, .95), mark=1))]
        half = lambda i, s: float((i - sky)[(d > .5) & (d < .85) & (x * s > 0)].clip(0).mean())
        out["night_one_side"] = min(half(i, -1) / max(half(i, 1), 1e-3) for i in night[1])
        out["marked_lighter"] = min(bright(b) / bright(a) for a, b in zip(*night))
        out["marked_past_the_edge"] = max(float(np.abs(i - sky)[d > 1.03].max()) for i in night[1])
        shapes = [self.one(far, [0, 0, 5600.], unit([.5, .5, .7]), shape=k) for k in range(10)]
        out["least_unlike"] = min(float(np.abs(a - b)[d < 1].mean()) for i, a in enumerate(shapes) for b in shapes[:i])
        # before the globe a rock throws a shadow on the land, away from the sun, and its dark side shows stone. The bench draws no globe here: the shadow darkens the plain sky colour
        at, eye = [130., 0, 0], [320., 0, 0]; right = unit(np.cross([0, 1, 0], [1, 0, 0])); away = float(np.sign(right[2]))      # the sun stands at 0, 0, -1
        plain, thrown = (self.one(at, eye, shadow=k) for k in (0, 1)); ring = (d > 1.02) & (d < 1.1)
        fall = lambda side: float((plain - thrown)[ring & (x * side > h * .5)].mean())
        out["shadow_on_the_land"] = fall(away) - fall(-away)
        out["no_shadow_in_the_sky"] = float(np.abs(self.one([0, 130., 0], [0, 130., -400.], shadow=1) - self.one([0, 130., 0], [0, 130., -400.]))[ring].max())
        shade = (d < .6) & (x * away > h * .25)
        out["dark_side_over_the_land"] = [float(i[shade].mean()) for i in (plain, thrown)]
        tiny = self.one(far, [0, 0, 5600.], unit([1, 0, .4]), px=26)
        ty, tx = np.mgrid[12.5:-13:-1, -12.5:13]; lit = np.clip(tiny - sky, 0, None); out["lean_tiny"] = float((lit * tx).sum() / lit.sum() / 10.4)
        return out


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("views", nargs="*"); a.add_argument("--out", default=".")
    a.add_argument("--sheets", default=SHEETS); a.add_argument("--size", default="1028x749"); a.add_argument("--ground"); a.add_argument("--clock", type=float, default=40); a.add_argument("--belt", type=float, default=0); a.add_argument("--at", action="append", default=[], help="NAME=longitude,latitude,distance: a view of your own"); a.add_argument("--veil", default="1,1")
    a.add_argument("--pieces", help="where the pieces of the belt are kept: a Windows Python draws those that WSL wrote")
    for f in ("lineup", "compile", "time", "check"): a.add_argument("--" + f, action="store_true")
    a.add_argument("--px", type=int, default=260); a.add_argument("--shader", default="RM_WorldAsteroid.frag.glsl")
    o = a.parse_args(); VIEWS.update({k: tuple(float(x) for x in v.split(",")) for k, v in (t.split("=") for t in o.at)}); o.views += [t.split("=")[0] for t in o.at]
    shader = os.path.abspath(o.shader) if os.path.exists(o.shader) else o.shader
    if o.compile:
        import moderngl
        program(moderngl.create_standalone_context(require=450, **({} if os.name == "nt" else {"backend": "egl"})), shader); print("the shader compiles"); return
    from PIL import Image
    import numpy as np
    b = Bench(o.sheets, shader)
    if o.check: print(json.dumps(b.check())); return
    if o.belt: b.belt(o.belt, o.pieces); b.veil = tuple(float(x) for x in o.veil.split(","))
    size = tuple(int(x) for x in o.size.split("x")); os.makedirs(o.out, exist_ok=True)
    if o.time:
        print(b.ctx.info["GL_RENDERER"], size)
        for v in o.views or VIEWS: print("%-16s %.3f ms" % (v, b.view(v, size, timed=True)))
        return
    if o.lineup:
        Image.fromarray(b.lineup(o.px, np.array([.80, .28, .53]) / np.linalg.norm([.80, .28, .53]))).save(os.path.join(o.out, "lineup.png")); return
    g = np.asarray(Image.open(o.ground).convert("RGB")) if o.ground else None
    for v in o.views or VIEWS: Image.fromarray(b.view(v, size, ground=g, clock=o.clock)).save(os.path.join(o.out, v + ".png")); print(v)


if __name__ == "__main__": main()
