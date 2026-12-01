#!/usr/bin/env python3
"""Selftest of the fountain's moving-liquid renderer (jet.py), RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN.

Checks (each a PASS/FAIL line):
  pure        the same inputs give the same frame, bit for bit, even after other frames were drawn in between
  loop        frame(t) and frame(t + P) are equal, bit for bit (several cases: gauge, wind, mucus, lit tar, frozen)
  flow0       at flow 0 no liquid is drawn: no quad, and the frame equals the dry picture on the ground
  winter      snow and tapered icicles are registered to the original stone
  round two   chemfuel, flames, outlets, supply and head, viewport bounds, spray handoff and wind
  planted     a planted fault, a particle pool carried from frame to frame, turns check "pure" red

The frames need the committed fountain pictures (media). In a slim clone without them it prints the unmeasured
phrase and exits 0: a missing picture is no finding about the renderer.
"""
import sys
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jet  # noqa: E402

UNMEASURED = "UNMEASURED, not a pass or a fail"


def frame_bytes(geom_fn, tick, case):
    return jet.render(geom_fn(tick, case), case).tobytes()


def check_pure(geom_fn, cases):
    """Frame at tick 50 drawn first, then after frames 10..49 were drawn: must be identical."""
    bad = []
    for c in cases:
        a = frame_bytes(geom_fn, 50, c)
        for t in range(10, 50, 7):
            geom_fn(t, c)
        b = frame_bytes(geom_fn, 50, c)
        if a != b:
            bad.append(f"{c.design} {c.liquid} {c.schedule}")
    return bad


def check_loop(cases):
    bad = []
    for c in cases:
        for t in (0, 33, c.period_ticks - 1):
            if frame_bytes(jet.geometry, t, c) != frame_bytes(jet.geometry, t + c.period_ticks, c):
                bad.append(f"{c.design} {c.liquid} {c.schedule} t={t}")
            if frame_bytes(jet.geometry, t, c) != frame_bytes(jet.geometry, t + 7 * c.period_ticks, c):
                bad.append(f"{c.design} {c.liquid} {c.schedule} t={t} +7P")
    return bad


def check_flow0():
    bad = []
    for d in "ABC":
        for lq in ("water", "mucus", "tar"):
            c = jet.Case(design=d, liquid=lq, schedule="off", wind=0.6)
            for t in (0, 40, 199):
                g = jet.geometry(t, c)
                if g.liquid_quads() != 0:
                    bad.append(f"{d} {lq} t={t}: {g.liquid_quads()} quads")
                if jet.render(g, c).tobytes() != jet._canvas(d).tobytes():
                    bad.append(f"{d} {lq} t={t}: frame differs from the dry picture")
    # the gauge's off phase (its first second) draws nothing either, once the parcels in flight have landed
    c = jet.Case(design="B", schedule="gauge", period_ticks=720)
    g = jet.geometry(58, c)
    if g.liquid_quads() != 0:
        bad.append(f"gauge off phase: {g.liquid_quads()} quads")
    return bad


def check_thin_stream():
    """A wide fall transmits its background, has a lit flank and breaks up toward its edges."""
    bad = []
    for liquid in ("water", "chemfuel"):
        case = jet.Case("B", liquid)
        lq = jet.LIQUIDS[liquid]
        ribbon = dict(pts=np.array([[120, 10], [120, 30], [120, 50], [120, 70]]),
                      w=np.full(4, 28.), phase=np.array([0.25, 0.79, 0.37, 0.92]),
                      body=lq.body, core=lq.core, hi=lq.hi, sheet=True, tar=False)
        g = jet.Geom(ribbons=[ribbon], surface=dict(t=0.4, P=4., frozen=False, burning=False))
        ox, oy = jet.PAD
        s = jet.SS
        crop = np.s_[(oy + 18)*s:(oy + 59)*s, (ox + 104)*s:(ox + 137)*s]
        samples = []
        for grey in (24, 224):
            with patch.object(jet, "_canvas", return_value=Image.new("RGB", jet._canvas("B").size, (grey,) * 3)):
                samples.append(np.asarray(jet.render(g, case), dtype=float)[crop])
        transmission = (samples[1] - samples[0]).mean(axis=2) / 200
        center = transmission[:, 15*s:17*s]
        shoulders = transmission[:, np.r_[4*s:7*s, 26*s:29*s]]
        brightness = samples[0].mean(axis=2)
        if transmission.min() < 0.23 or center.mean() > 0.85:
            bad.append(f"{liquid}: the fall must show both the liquid and the background")
        if shoulders.mean() - center.mean() < 0.13 or shoulders.std(axis=0).max() < 0.035:
            bad.append(f"{liquid}: the edges must fade and vary down the fall")
        if np.median(brightness.max(axis=1) - brightness[:, 16*s]) < 13:
            bad.append(f"{liquid}: the highlights must be brighter than the core")
        if not np.all(transmission[:, :s] == 1) or not np.all(transmission[:, -s:] == 1):
            bad.append(f"{liquid}: paint outside the stream width")
    case = jet.Case("B")
    g.ribbons[0]["pts"] = np.array([[120, 10], [140, 30], [160, 50], [180, 70]])
    painted = np.asarray(jet.render(g, case))
    dry = np.asarray(jet._canvas("B"))
    patch_away_from_arc = np.s_[(oy+9)*s:(oy+15)*s, (ox+160)*s:(ox+170)*s]
    if np.any(painted[patch_away_from_arc] != dry[patch_away_from_arc]):
        bad.append("a diagonal ribbon stains its empty bounding box")
    return bad


def check_pool():
    """Keep the light rim and landing marks inside the pool, over a painted dark center."""
    case = jet.Case("A")
    g = jet.Geom(surface=dict(t=0.4, P=4., frozen=False, burning=False))
    x, y, a, b = jet.DESIGNS["A"].water
    yy, xx = np.mgrid[:384, :256]
    mask = ((xx - x) / a) ** 2 + ((yy - y) / b) ** 2 < 1
    # Isolate the pool paint from any light already baked into the approved wet art.
    base = jet._base("A")[0], mask, np.full(mask.shape, 0.5)
    g.rings = [dict(x=np.array([x]), y=np.array([y]), rx=np.array([4.0]), ry=np.array([2.0]),
                    alpha=np.array([110.0]), rgb=np.array([[255., 255., 255.]]))]
    with patch.object(jet, "_base", return_value=base):
        with_landing = np.asarray(jet.render(g, case), dtype=float)
        g.rings[0]["alpha"][:] = 0
        pool = np.asarray(jet.render(g, case), dtype=float)
    s = jet.SS
    x, y = (x + jet.PAD[0]) * s, (y + jet.PAD[1]) * s
    bad = []
    if pool[y+43*s:y+52*s, x-20*s:x+20*s].mean() - pool[y-8*s:y+8*s, x-20*s:x+20*s].mean() < 14:
        bad.append("the basin rim must be brighter than the center")
    impact = (with_landing - pool)[y-5*s:y+5*s, x-6*s:x+6*s].mean(axis=2)
    if impact[4*s:6*s, 5*s:7*s].max() < 12 or impact.max() < 30:
        bad.append("a fresh landing must paint foam at the impact and a ripple around it")
    if np.any(with_landing[:y-8*s] != pool[:y-8*s]):
        bad.append("the landing paint extends beyond the impact area")
    return bad


def check_frozen():
    bad = []
    for design in "ABC":
        c = jet.Case(design, temp_c=-12, wind=1)
        g = jet.geometry(0, c)
        still = jet.render(g, c).tobytes()
        if not g.ice or g.ribbons or g.blobs or g.rings:
            bad.append(f"{design}: frozen geometry must have ice and no moving liquid")
        if still == jet._canvas(design).tobytes() or still != frame_bytes(jet.geometry, 59, c):
            bad.append(f"{design}: the ice must be visible and still")
    return bad


def check_winter_lips():
    bad = []
    expected = {"A": {"crown", "upper rim", "basin rim", "notch"},
                "B": {"crown", "left spout", "right spout", "basin rim", "notch"},
                "C": {"well", "upper step", "middle step", "lower step", "basin rim", "notch"}}
    for design, lips in expected.items():
        g = jet.geometry(37, jet.Case(design, temp_c=-12, wind=16, schedule="4.5"))
        snow = getattr(g, "snow", [])
        spikes = [item for item in g.ice if "lip" in item]
        if not snow or {item["lip"] for item in spikes} != lips or len(spikes) != len(g.ice):
            bad.append(f"{design}: snow caps and icicles are required at the stone features")
            continue
        lengths = []
        with Image.open(jet.ART / f"RM_Fountain_{design}_dry.png") as stone:
            alpha = stone.getchannel("A")
            for ice in spikes:
                pts, w = np.asarray(ice["pts"]), np.asarray(ice["w"])
                x, y = np.rint(pts[0]).astype(int)
                if (alpha.crop((x-2, y-2, x+3, y+3)).getextrema()[1] < 150
                        or np.any(np.diff(pts[:, 1]) <= 0)
                        or abs(pts[-1, 0] - x) > 0.25 * (pts[-1, 1] - y)
                        or w[-1] > w[0] * 0.25):
                    bad.append(f"{design}: {ice['lip']} must hang down from stone and taper")
                lengths.append(pts[-1, 1] - pts[0, 1])
        if max(lengths) < 22 or min(lengths) > max(lengths) / 2 or len(snow) < 3:
            bad.append(f"{design}: needs varied lengths, some long ice and snow on several tiers")
    return bad


def check_chemfuel():
    water, fuel = (jet.LIQUIDS[name] for name in ("water", "chemfuel"))
    water_case, fuel_case = (jet.Case("B", name, wind=2.8) for name in ("water", "chemfuel"))
    spread = [jet.wind_acc(np.array([0.4]), c, lq)[0][0]
              for c, lq in ((water_case, water), (fuel_case, fuel))]
    bad = []
    if fuel.theta >= water.theta or fuel.piece_r >= water.piece_r * 0.85:
        bad.append("chemfuel needs lower viscosity and smaller drops")
    if fuel.break_for("arc") >= water.break_for("arc") - 0.08:
        bad.append("the same chemfuel arc must break substantially earlier")
    if fuel.width_k >= water.width_k * 0.78:
        bad.append("chemfuel streams must be visibly thinner")
    if spread[1] < spread[0] * 1.35:
        bad.append("the same wind must carry chemfuel farther")
    return bad


def check_fire():
    bad = []
    for liquid in ("chemfuel", "tar"):
        c = jet.Case("B", liquid, lit=True)
        first, second = (jet.geometry(t, c) for t in (62, 65))
        flame = first.flames[0]
        for stream in (2, 3):
            arc = next((r for r in first.ribbons if r.get("sid") == stream), None)
            if arc is None:
                bad.append(f"{liquid}: arc flames need a continuous liquid path")
                continue
            x, y = flame["x"], flame["y"]
            distance = np.hypot(arc["pts"][:, 0, None] - x, arc["pts"][:, 1, None] - y)
            tall = flame["h"] >= 12
            if not tall.any() or distance[:, tall].min(axis=1).max() > 11:
                bad.append(f"{liquid}: flame tongues leave gaps along arc")
        crown = (abs(flame["x"] - 128) < 9) & (flame["y"] < 54)
        if crown.sum() < 3 or np.ptp(flame["h"][crown]) < 3:
            bad.append(f"{liquid}: multiple distinct tongues must overlap at the crown")
        else:
            other = second.flames[0]
            later = (abs(other["x"] - 128) < 9) & (other["y"] < 54)
            if later.sum() == crown.sum() and np.ptp(other["h"][later] - flame["h"][crown]) < 1:
                bad.append(f"{liquid}: the crown tongues need independent flicker")
        with patch.object(jet.paint, "flame"):
            glow = np.asarray(jet.render(first, c), dtype=int)
            first.flames.clear()
            unlit = np.asarray(jet.render(first, c), dtype=int)
        if np.count_nonzero(glow[..., 0] - unlit[..., 0] >= 12) < 120:
            bad.append(f"{liquid}: a soft halo should light the area beyond the tongues")
    img = Image.new("RGB", (80, 100), (22, 20, 18))
    jet.paint.flame(img, 40, 85, 65, 24, 0.12, 1.0, 1.2, False)
    rgb = np.asarray(img, dtype=int)
    pale = (rgb[..., 0] > 238) & (rgb[..., 1] > 203) & (rgb[..., 2] > 139)
    orange = (rgb[..., 0] > 163) & (rgb[..., 1] > 84) & (rgb[..., 1] < 165) & (rgb[..., 2] < 92)
    red = (rgb[..., 0] > 110) & (rgb[..., 0] > rgb[..., 1] * 2.2) & (rgb[..., 1] < 92)
    if pale.sum() < 20 or orange.sum() < 40 or red[:48].sum() < 12:
        bad.append("a tongue must have a hot pale core, orange body and red tip")
    return bad


def check_v_outlet():
    bad = []
    for design, d in jet.DESIGNS.items():
        st = d.streams[-1]
        for liquid in jet.LIQUIDS:
            c = jet.Case(design, liquid)
            g = jet.geometry(62, c)
            ribbon = next((r for r in g.ribbons if np.allclose(r["pts"][0], st.origin)), None)
            if ribbon is None or len(ribbon["pts"]) < 3:
                bad.append(f"{design} {liquid}: the notch must pour a sheet")
                continue
            dry = np.asarray(jet._canvas(design), dtype=int)
            image = jet._canvas(design)
            jet.paint.ribbon(image, ribbon["pts"] + jet.PAD, ribbon["w"],
                             jet.paint.PIGMENTS[liquid], True, g.surface["t"], jet.SS)
            delta = np.abs(np.asarray(image) - dry).max(axis=2)
            y0 = st.origin[1] + jet.PAD[1]
            widths = [np.count_nonzero(delta[round((y0 + f * -st.z_land) * jet.SS)] > 12) / jet.SS
                      for f in (0.13, 0.48, 0.82)]
            if widths[0] < st.width * 0.58 or not widths[0] > widths[1] > widths[2] > 0:
                bad.append(f"{design} {liquid}: the painted V should taper, measured {widths}")
    return bad


def check_supply_head():
    if "max_head" not in jet.Case.__dataclass_fields__:
        return ["a case needs an adjustable maximum head in cells"]
    bad = []
    for design in "ABC":
        def height(supply, cap=None):
            g = jet.geometry(62, jet.Case(design, schedule=str(supply), max_head=cap))
            launch = [r for r in g.ribbons if r.get("kind") == "jet"]
            apex = [r["pts"][0, 1] - r["pts"][:, 1].min() for r in launch]
            for b in g.blobs:
                if b.get("kind") == "jet" and len(b["y"]):
                    apex.append(jet.DESIGNS[design].streams[0].origin[1] - b["y"].min())
            return max(apex, default=0)
        low, normal, huge = (height(f) for f in (0.15, 1.0, 4.5))
        capped = height(4.5, 0.14)
        if not low < huge or huge < max(100, 3 * normal):
            bad.append(f"{design}: the huge pump needs a jet far higher than the normal flow ({low}, {normal}, {huge})")
        if not 0.135 * 256 <= capped <= 0.14 * 256 + 0.1:
            bad.append(f"{design}: a maximum head of 0.14 cells should hold near exactly ({capped})")
    return bad


def check_no_clipping():
    if not hasattr(jet, "loop_viewport"):
        return ["a fixed frame cuts the high jet, storm spray and drifting smoke"]
    bad = []
    stress = [jet.Case("A", schedule="4.5"), jet.Case("B", wind=16),
              jet.Case("B", "chemfuel", lit=True, schedule="4.5"),
              jet.Case("B", "tar", lit=True, wind=5, wind_dir_deg=180)]
    for c in stress:
        viewport = jet.loop_viewport(c)
        for tick in range(c.period_ticks):
            g = jet.geometry(tick, c)
            x0, y0, x1, y1 = jet.geometry_bounds(g)
            if viewport.left > x0 - 4 or viewport.top > y0 - 4 or viewport.right < x1 + 4 or viewport.bottom < y1 + 4:
                bad.append(f"{c.design} {c.liquid} at {tick}: the effects reach the image border")
                break
        g = jet.geometry(62, c)
        actual = np.asarray(jet.render(g, c, viewport))
        outer = jet.Viewport(viewport.left - 36, viewport.top - 36, viewport.right + 36, viewport.bottom + 36)
        wide = np.asarray(jet.render(g, c, outer))
        margin = 36 * jet.SS
        if np.any(actual != wide[margin:-margin, margin:-margin]):
            bad.append(f"{c.liquid}: changing the camera changes paint inside its bounds")
        if any(np.any(edge != jet.GROUND) for edge in (wide[:margin], wide[-margin:], wide[:, :margin], wide[:, -margin:])):
            bad.append(f"{c.liquid}: paint exists outside the preview")
    return bad


def check_spray_handoff():
    if not hasattr(jet, "spray_position"):
        return ["spray drag is applied before breakup, leaving a gap at the ribbon tip"]
    d = jet.DESIGNS["B"]
    st = d.streams[0]
    c = jet.Case("B", wind=16)
    lq = jet.LIQUIDS["water"]
    s, brk = np.array([0.4]), np.array([0.19])
    delta = 0.0001
    before = jet.ballistic(st, lq, c, s, brk, d.K)
    at = jet.spray_position(st, lq, c, s, brk, d.K, brk)
    after = jet.spray_position(st, lq, c, s, brk + delta, d.K, brk)
    bad = []
    if not np.allclose(before[:3], at[:3]) or not np.allclose(
            (np.array(after[:2]) - at[:2]) / delta, before[3:5], atol=1.0):
        bad.append("breakup must preserve position and velocity")
    g = jet.geometry(62, c)
    spray = [b for b in g.blobs if b.get("kind") == "jet"]
    if not spray:
        return bad + ["no jet spray"]
    x, y, a = (np.concatenate([b[key] for b in spray]) for key in ("x", "y", "rgba"))
    crest = (x > 165) & (y < st.origin[1] + 10)
    descent = (x > 420) & (y > st.origin[1] + 25)
    if not crest.any() or not descent.any() or a[descent, 3].mean() >= a[crest, 3].mean():
        bad.append("spray should survive the descent and fade downwind")
    return bad


def check_wind_ladder():
    d = jet.DESIGNS["B"]
    reach = []
    for wind in (0, 0.65, 1.4, 2.8, 6, 16):
        g = jet.geometry(62, jet.Case("B", wind=wind))
        jet_spray = [b["x"] for b in g.blobs if b.get("kind") == "jet" and len(b["x"])]
        reach.append(max((np.percentile(x, 90) for x in jet_spray), default=128))
    if any(b - a < 12 for a, b in zip(reach, reach[1:])) or reach[-1] - 128 < 3 * 256:
        return [f"all six levels should separate and storm spray should reach three cells: {reach}"]
    storm = jet.geometry(62, jet.Case("B", wind=16))
    for sid in (2, 3):
        spray = [b for b in storm.blobs if b.get("sid") == sid and np.any(b["y"] > 225)]
        if not any(np.any(b["x"][b["y"] > 225] > d.water[0] + d.water[2]) for b in spray):
            return [f"storm must blow arc {sid} past the rim"]
    return []


class CarriedPool:
    """The planted fault: a particle pool kept between calls and stepped each call (the thing jet.py must not do)."""

    def __init__(self):
        self.p = np.zeros((0, 3))

    def __call__(self, tick, case):
        g = jet.geometry(tick, case)
        self.p = np.vstack([self.p, [[128.0, 84.0, 0.0]]])[-40:]     # spawn one each call
        self.p[:, 0] += 3.0                                          # step every particle
        self.p[:, 1] += 2.0
        r = np.full(len(self.p), 1.5)
        g.blobs.append(dict(x=self.p[:, 0].copy(), y=self.p[:, 1].copy(), ux=r, uy=r * 0, r=r,
                            rgba=np.tile([200.0, 230, 250, 220], (len(self.p), 1)), hi=None))
        return g


def main():
    for k in "ABC":
        for part in ("dry", "wet", "water_f1"):
            p = jet.ART / f"RM_Fountain_{k}_{part}.png"
            try:
                ok = p.stat().st_size > 0 and p.read_bytes()[:4] == b"\x89PNG"
            except OSError:
                ok = False
            if not ok:
                print(f"fountain picture missing ({p.name}; a slim clone): {UNMEASURED}")
                return 0
    cases = [jet.Case("A"), jet.Case("B", "mucus", wind=0.6), jet.Case("C", "tar"),
             jet.Case("B", "chemfuel", lit=True), jet.Case("B", "tar", lit=True),
             jet.Case("A", schedule="gauge", period_ticks=720), jet.Case("B", temp_c=-12.0),
             jet.Case("B", alg="pieces")]
    fails = 0
    for name, bad in (("pure", check_pure(jet.geometry, cases)), ("loop", check_loop(cases)), ("flow0", check_flow0()),
                      ("thin stream", check_thin_stream()), ("pool", check_pool()), ("frozen", check_frozen()),
                      ("winter lips", check_winter_lips()), ("chemfuel", check_chemfuel()), ("fire", check_fire()),
                      ("V outlet", check_v_outlet()), ("supply and head", check_supply_head()),
                      ("preview bounds", check_no_clipping()), ("spray handoff", check_spray_handoff()),
                      ("wind ladder", check_wind_ladder())):
        if bad:
            fails += 1
            print(f"FAIL {name}: " + "; ".join(bad[:6]))
        else:
            print(f"PASS {name}")
    red = check_pure(CarriedPool(), cases[:2])
    if red:
        print(f"PASS planted: a carried particle pool turns check pure red ({len(red)} of 2 cases differ)")
    else:
        fails += 1
        print("FAIL planted: a carried particle pool did NOT turn check pure red: the check is blind")
    print("RESULT", "GREEN" if fails == 0 else f"RED ({fails})")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
