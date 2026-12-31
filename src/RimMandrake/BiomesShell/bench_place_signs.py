#!/usr/bin/env python3
"""The painted signs of the marked places without a game: the real shader and pictures over a real clean picture of the map, then the settlements over them.
Page: design/specs/2026-12-30-marked-places/boundary.md.

  <venv>/bin/python bench_place_signs.py --grounds DIR --world world.pkl --pictures DIR --out DIR [view..] [--spent] [--small PIXELS]
  <venv>/bin/python bench_place_signs.py --compile          only compile the shader (no picture is needed)

It needs what bench_world_settlements.py needs. --pictures is the folder that bake.py --out wrote. The places are those of the plan (called_out_tiles.csv),
thinned as from afar by their distance alone; the numbers come out of RM_PlaceSigns.cs. What it cannot show: which signs the game picks, clicks, the cost.
"""
import argparse, csv, json, math, os, re
import bench_world_settlements as B
CS = os.path.join(B.HERE, "Source/RM_PlaceSigns.cs")
PLAN = os.path.join(os.path.dirname(B.SRC), "design/specs/2026-12-30-marks-and-landforms/called_out_tiles.csv")
HERE_KIND = {"Old vault": "OldVault", "Old garrison": "OldGarrison", "Fuel works": "FuelWorks", "Launch site": "LaunchSite", "Old quarry": "OldQuarry", "Uplink": "Uplink", "Ruins": "Ruins",
             "Junk field": "JunkField", "Old harbor": "OldHarbor", "Oasis": "Oasis", "Great cavern": "GreatCavern", "Rich lode": "RichLode", "Sarlacc": "Sarlacc", "Dead sarlacc": "DeadSarlacc",
             "Giant bones": "GiantBones", "Old vent": "OldVent"}


def number(name):
    return float(re.search(r"\b%s = ([\d.]+)f" % name, open(CS, encoding="utf-8").read())[1])


def program(ctx):
    return ctx.program(vertex_shader=B.source("RM_WorldFx.vert.glsl"), fragment_shader=B.source("RM_WorldPlaceSign.frag.glsl"))


def signs(b, centre, alt, ground, folder, spent, every):
    """The ground with the signs on it."""
    import numpy as np
    from PIL import Image
    V, h, w = b.vec, ground.shape[0], ground.shape[1]
    n = V[centre]; right = np.cross(n, [0, 1, 0]); right /= np.linalg.norm(right); up = np.cross(right, n)
    focal = h / 2 / math.tan(math.radians(10)); eye = n * alt; R = 100.0
    view = np.eye(4); view[0, :3], view[1, :3], view[2, :3] = right, up, n; view[:3, 3] = -view[:3, :3] @ eye
    near, far = 1.0, 2000.0; pr = np.zeros((4, 4)); pr[0, 0], pr[1, 1] = 2 * focal / w, 2 * focal / h
    pr[2, 2], pr[2, 3], pr[3, 2] = -(far + near) / (far - near), -2 * far * near / (far - near), -1
    vp = (pr @ view).astype("f4")
    b.ctx.buffer(vp.T.tobytes()).bind_to_uniform_block(0)
    b.ctx.buffer(np.concatenate([np.array([-1, 0, 0, 0], "f4"), view.T.astype("f4").ravel(), vp.T.ravel()]).tobytes()).bind_to_uniform_block(1)
    fb = b.ctx.simple_framebuffer((w, h), 4); fb.use()
    base = b.ctx.texture((w, h), 3, ground[::-1].tobytes(), alignment=1); base.use(0)
    b.ctx.disable(b.gl.BLEND)
    quad = b.ctx.program(vertex_shader="#version 450\nout vec2 u;void main(){u=vec2(gl_VertexID%2,gl_VertexID/2);gl_Position=vec4(u*2-1,0,1);}",
                         fragment_shader="#version 450\nlayout(binding=0) uniform sampler2D t;in vec2 u;out vec4 o;void main(){o=vec4(texture(t,u).rgb,1);}")
    b.ctx.vertex_array(quad, []).render(b.gl.TRIANGLE_STRIP, vertices=4)
    b.ctx.enable(b.gl.BLEND); b.ctx.blend_func = b.gl.ONE, b.gl.ONE_MINUS_SRC_ALPHA
    b.prog["PlaceSign"] = program(b.ctx)
    wide = lambda x: 1 / math.sqrt(x * x / 1e4 - 1)
    least, close, mx, my, box = number("SizeFar") * h * (1 if alt <= 380 else wide(alt) / wide(380)), number("OnGround") * b.tile * R, number("MidX"), number("MidY"), number("Box")
    drawn = []
    gap = 0 if every else .088 * h * B.smooth(170, 340, alt)
    towns = [(eye, s) for s in b.S]
    for r in sorted(csv.DictReader(open(PLAN)), key=lambda r: r["shown"] != "famous"):
        t = int(r["tile"]); at = V[t]; d = at * R - eye
        if at @ d >= 0 or (r["shown"] == "found" and not every): continue
        depth = -float(d @ n); spot = np.array([d @ right, d @ up]) / depth * focal
        if abs(spot[0]) > w / 2 or abs(spot[1]) > h / 2: continue
        if not close * focal / depth > least and math.hypot(*spot) + least * .6 > focal * R / math.sqrt(alt * alt - R * R): continue      # it would hang over the edge
        if any(math.hypot(*(spot - o)) < (gap if k == r["idea"] else gap / 3.2) for o, k in drawn): continue
        drawn.append((spot, r["idea"]))
        size = max(least, close * focal / depth); toward = -d / np.linalg.norm(d); m = at + toward * number("Lean"); m /= np.linalg.norm(m)
        east = np.cross(m, [0, 1, 0]); east /= np.linalg.norm(east); north = np.cross(east, m); full = size * depth / focal / box
        name = HERE_KIND[r["idea"]]
        if spent and os.path.exists(os.path.join(folder, name + "_Spent.png")): name += "_Spent"
        if name not in b.tex:
            im = Image.open(os.path.join(folder, name + ".png")); tx = b.ctx.texture(im.size, 4, im.tobytes()); tx.build_mipmaps(); tx.filter = (b.gl.LINEAR_MIPMAP_LINEAR, b.gl.LINEAR); tx.repeat_x = tx.repeat_y = False
            b.tex[name] = tx
        land = b.colour.get(b.W["biome"][t], [.5, .5, .5]); afar = 1 - min(1, max(0, (size / least - 1.2) / 1.8)); verts = []
        for x, y in ((0, 1), (1, 1), (1, 0), (0, 0)):
            verts.append([*(at * R + east * (x - mx) * full + north * (my - y) * full), *land, 1, x, y, 1, 0, 1 if name.endswith("_Spent") else 0, afar, 0.6 if name == "DeadSarlacc" else 0, 0])
        b.draw("PlaceSign", verts, [0, 1, 2, 0, 2, 3], [b.tex[name]], _Show=[1, 0, 1, 0], _Land=[0, 0, 1, 0], _Color=[1 + (c - 1) * .5 for c in b.cast] + [1])
    return np.frombuffer(fb.read(components=3), "u1").reshape(h, w, 3)[::-1].copy(), len(drawn)


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("views", nargs="*"); [a.add_argument("--" + k) for k in ("grounds", "world", "pictures", "out")]
    a.add_argument("--spent", action="store_true"); a.add_argument("--every", action="store_true", help="the places that must be found too"); a.add_argument("--compile", action="store_true")
    a.add_argument("--tile", type=int); a.add_argument("--altitude", type=float)
    o = a.parse_args()
    if o.compile:
        import moderngl
        program(moderngl.create_standalone_context(backend="egl", require=450)); print("the shader compiles"); return
    import numpy as np
    from PIL import Image
    b = B.Bench(o.world); views = json.load(open(B.VIEWS)); os.makedirs(o.out, exist_ok=True)
    for v in o.views or views:
        tile, alt = views[v]
        im, n = signs(b, tile, alt, np.asarray(Image.open(os.path.join(o.grounds, v + "_clean.png")).convert("RGB")), o.pictures, o.spent, o.every)
        im, _ = b.view(tile, alt, im)
        f = os.path.join(o.out, v + ("_spent" if o.spent else "") + ".png"); Image.fromarray(im).save(f); print(f, n, "signs")


if __name__ == "__main__":
    main()
