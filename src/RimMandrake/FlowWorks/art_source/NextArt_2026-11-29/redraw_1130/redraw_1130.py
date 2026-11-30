#!/usr/bin/env python3
"""FlowWorks redraws by his words of the morning of 2026-11-30 (item RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS).

His words, about 5:22 AM PST 2026-11-30: "The southern railing on E/W bridges is now correctly shown to be over a crossing
pawn, but the base of the railing should rest ON the bridge. Currently, it starts OFF the bridge and then extends upwards
until it meets the bridge. It should start soundly on the southern edge of the bridge and then continue upwards/over the
bridge to overlap it. So should the draw location of the Pawn. [...] The futuristic bridge railings still do not show the
correct depth relationship with the pawn. And the modern bridge is not shown and may need the same fix."

  steel     per look (Scrapper A, Industrial B, Futuristic B: his picks; Modern: what ships), one E-W scene pair
            (railings off over railings on), the same scene as redraw_his_notes/redraw.py, with two changes:
              - the south railing band's foot is on the deck picture's south edge row, and the band rises from there
                over the deck; it is composited after the pawn and the cables (the layer above a walking pawn);
              - the pawn stands where the next-version README entry says the game will draw it: its lowest row on
                the deck's south edge row (Part 1 measured today's game 9 to 12 px of 60 lower).
            Also the 256 px south layer per look, and a 2x close-up (before above, the redraw below).
  measure   from alpha, per look: the south band's lowest opaque row against the deck's south edge row, red on the
            pictures of 2026-11-29 (the band starts below the deck), green on these; and that the band covers the pawn.
  reels     Part 4: each reel look composed fully deployed (a pipe drawn under the reel's base, the hose paid out a few
            cells to a nozzle), from the art as it is.
  sheet     the question, references and labels files, and one pick image per steel look (pick_image.py).

    python3 redraw_1130.py steel | measure | reels | sheet
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
NA = HERE.parent
sys.path.insert(0, str(NA))
sys.path.insert(0, str(NA / "redraw_his_notes"))
import common as C  # noqa: E402

C.ITEM = "RIMMANDRAKE_REDRAW_FLOWWORKS_RAILINGS_REELS_ENACT_MORNING_PICKS"
SB = C.TEX / "RimMandrake/FlowWorks/SuspensionBridge"
OLD = NA / "redraw_his_notes"
PICK_DIR = Path("/mnt/d/ClaudeWork/rimmandrake/showings/flowworks_art_sheets_20261130/pick_redraw")
REL = "src/RimMandrake/FlowWorks/art_source/NextArt_2026-11-29/"

# look -> (mark of his pick, north strip, cable texture name or None, geometry); Modern keeps what ships
STEEL = {
    "Scrapper": ("A", NA / "g1_options/rail_Scrapper_A_edge.png", "wire_scrapper", {"cable_w": 0.034, "land_hangers": True}),
    "Industrial": ("B", NA / "g1_options/rail_Industrial_B_edge.png", "wire_industrial",
                   {"cable_w": 0.04, "land_hangers": True}),
    "Modern": ("now", SB / "Modern/RM_SuspensionRailing_Edge.png", None, {}),
    "Futuristic": ("B", NA / "g1_options/rail_Futuristic_B_edge.png", "wire_futuristic",
                   {"cable_w": 0.014, "hanger_w": 0.55, "post_w": 0.07, "web": True}),
}
DECK_ROW = 2            # the deck's cell row in the E-W scene (render.bridge: anchors at row 2)


# ============================================================================================== pure measurements
def deck_south_row(deck: Image.Image) -> int:
    """The lowest row of a deck picture (one cell tall) that is opaque across at least 70% of its width: the deck's
    south edge. A cable or a post is narrow; the deck spans the run."""
    a = np.asarray(deck.convert("RGBA"))[..., 3]
    rows = np.where((a > 128).mean(1) >= 0.7)[0]
    return int(rows.max())


def band_rows(layer: Image.Image) -> tuple[int, int]:
    """(top, bottom) opaque rows of a railing layer (alpha > 0 anywhere in the row)."""
    a = np.asarray(layer.convert("RGBA"))[..., 3]
    rows = np.where(a.max(1) > 0)[0]
    return int(rows.min()), int(rows.max())


def south_on_deck(north: Image.Image, P: int, edge: int) -> Image.Image:
    """The south railing layer of one cell (P x P): the north strip's band upright (not turned), its lowest opaque row on
    the deck's south edge row `edge`, rising from there over the deck."""
    tex = north.convert("RGBA").resize((P, P), Image.LANCZOS)
    top, bot = band_rows(tex)
    band = tex.crop((0, top, P, bot + 1))
    out = Image.new("RGBA", (P, P), (0, 0, 0, 0))
    out.alpha_composite(band, (0, edge - (bot - top)))
    return out


# ============================================================================================== 1. steel scenes
def render_steel(look: str, rails: bool, ppc: int = 128, info: dict | None = None) -> Image.Image:
    """One E-W scene; with rails the north edge drawn into the deck as the game draws it, the south layer (its foot on
    the deck's south edge) composited after the pawn and the cables. The pawn's lowest row is put on the deck's south
    edge row. info gets the scene rows: deck_south, band_low, band_top, pawn_low, and the layers for the measurement."""
    import g1_bridges as G1
    opt, north_png, cable, geom = STEEL[look]
    G, R = G1.scenes()
    saved = dict(R.HOOKS)
    saved_spec, saved_result, saved_paste, saved_human = G.spec_for, R.Scene.result, R.Scene.paste, R.HUMAN
    geom = dict(geom)
    web = geom.pop("web", False)
    land = geom.pop("land_hangers", False)
    base_deck = R.HOOKS["deck"]
    st = {}
    info = {} if info is None else info

    def deck(n, lk, spec, seed, ends, P):
        im = base_deck(n, lk, spec, seed, ends, P)
        st["edge"], st["P"] = deck_south_row(im), P      # the scene draws at its own P (2x the output) and scales down
        if not rails:
            return im
        north = Image.open(north_png).convert("RGBA").resize((P, P), Image.LANCZOS)
        out = im.copy()
        for i in range(n):
            out.alpha_composite(north, (i * P, 0))
        layer = Image.new("RGBA", out.size, (0, 0, 0, 0))
        sl = south_on_deck(Image.open(north_png), P, st["edge"])
        for i in range(n):
            layer.alpha_composite(sl, (i * P, 0))
        st["layer"] = layer
        st["deck_id"] = id(out)
        return out

    def human(P):
        hum, m, off = saved_human(P)
        a = np.asarray(hum)[..., 3]
        low = int(np.where(a.max(1) > 128)[0].max())
        # pasted at y = hy - m/2 - off with hy = (DECK_ROW + 0.5) P: put its lowest row on the deck's south edge row
        new_off = int(round((DECK_ROW + 0.5) * P - m / 2 + low - (DECK_ROW * P + st["edge"])))
        info["pawn_low"] = DECK_ROW * P + st["edge"]
        info["pawn_raised_px"] = new_off - off
        st["hum"] = (hum, m, new_off)
        return hum, m, new_off

    def paste(sc, im, xy):
        if st.get("deck_id") == id(im):
            st["at"] = (int(xy[0]), int(xy[1]))
        return saved_paste(sc, im, xy)

    def result(sc):
        if "layer" in st and "at" in st:
            sc.img.alpha_composite(st["layer"], st["at"])
        return saved_result(sc)

    try:
        R.HOOKS["deck"] = deck
        R.Scene.paste = paste
        R.Scene.result = result
        R.HUMAN = human
        if land:
            G1._install_landing(R)
        if web:
            G1._install_web(G, R, result)
        if cable:
            G._cache[str(Path(G.GT.CABLES) / f"{cable}.png")] = Image.open(NA / "g1_cables" / f"{cable}.png").convert("RGBA")
            G.CABLE_THICK[cable] = 1.0

        def spec_for(k):
            name, text, spec = saved_spec(k)
            if cable:
                spec["gen_cable"] = cable
            spec.update(geom)
            return name, text, spec
        G.spec_for = spec_for
        out = G.bridge(G1.STEEL_KEY[look], False, ppc, human=True)
    finally:
        R.HOOKS.clear()
        R.HOOKS.update(saved)
        G.spec_for, R.Scene.result, R.Scene.paste, R.HUMAN = saved_spec, saved_result, saved_paste, saved_human
    k = ppc / float(st["P"])          # scene rows below are in output pixels (ppc a cell)
    info["deck_south"] = round((DECK_ROW * st["P"] + st["edge"]) * k, 1)
    info["pawn_low"] = round(info["pawn_low"] * k, 1)
    info["pawn_raised_px"] = round(info["pawn_raised_px"] * k, 1)
    if "layer" in st:
        t, b = band_rows(st["layer"])
        info["band_top"], info["band_low"] = round((st["at"][1] + t) * k, 1), round((st["at"][1] + b) * k, 1)
    return out


def closeup(before: Image.Image, after: Image.Image, dst: Path):
    """The deck round the pawn, railings on: before above, the redraw below, at 2x. A view, not an option."""
    h = before.height // 2
    box = (150, h + 200, 618, h + 400)
    cb, ca = before.crop(box), after.crop(box)
    out = Image.new("RGBA", (cb.width, cb.height * 2 + 6), (42, 30, 22, 255))
    out.paste(cb, (0, 0))
    out.paste(ca, (0, cb.height + 6))
    out.resize((out.width * 2, out.height * 2), Image.LANCZOS).save(dst)


def before_picture(look: str) -> Path:
    opt = STEEL[look][0]
    return OLD / f"steel_{look}_{opt}_lean_over.png" if look != "Modern" else NA / "g1_options/steel_Modern_now.png"


def build_steel():
    import g1_bridges as G1
    made = {}
    for look, (opt, north_png, _c, _g) in STEEL.items():
        tag = f"steel_{look}_{opt}" if opt != "now" else f"steel_{look}"
        off_info, on_info = {}, {}
        off = render_steel(look, False, info=off_info)
        on = render_steel(look, True, info=on_info)
        im = G1.stack(off, on)
        name = f"{tag}_foot_on_deck"
        im.save(HERE / f"{name}.png")
        P = 128
        # the 256 px south layer that the install would ship (its foot on the deck edge at 256 px a cell)
        deck256 = render_deck(look, 256)
        south_on_deck(Image.open(north_png), 256, deck_south_row(deck256)).save(HERE / f"{tag}_rail_south_on_deck.png")
        closeup(Image.open(before_picture(look)), im, HERE / f"{tag}_closeup.png")
        made[name] = dict(look=look, pick=opt, deck_south=on_info["deck_south"], band_low=on_info["band_low"],
                          band_top=on_info["band_top"], pawn_low=on_info["pawn_low"],
                          pawn_raised_px=on_info["pawn_raised_px"], ppc=P)
        print(name, im.size, made[name], flush=True)
    (HERE / "made_steel.json").write_text(json.dumps(made, indent=1) + "\n")


def render_deck(look: str, P: int) -> Image.Image:
    import g1_bridges as G1
    G, R = G1.scenes()
    name, text, spec = G.spec_for(G1.STEEL_KEY[look])
    return R.HOOKS["deck"](4, look, spec, 5, dict(root="joint", tip="joint"), P)


# ============================================================================================== verify: measurement
def measure():
    """Per look, from alpha: the south band's lowest opaque row against the deck's south edge row (256 px a cell, the
    texture scale), on the 2026-11-29 layer and on this one; and in the 128 px scene, that the band covers the pawn
    (pixels of the pawn that differ between railings off and on, inside the band). -> measure_steel.json; exit 1 when a
    new layer is not within 2 px or the band covers no pawn pixel."""
    res, bad = {}, []
    for look, (opt, north_png, _c, _g) in STEEL.items():
        tag = f"steel_{look}_{opt}" if opt != "now" else f"steel_{look}"
        edge256 = deck_south_row(render_deck(look, 256))
        old_p = OLD / f"steel_{look}_{opt}_rail_south_over.png"
        if look == "Modern":       # 2026-11-29 showed no Modern; the game today draws the north strip turned 180 degrees
            old = Image.open(north_png).convert("RGBA").resize((256, 256), Image.LANCZOS).rotate(180)
            old_src = "the shipped Modern edge turned 180 degrees, as Building_SuspensionRailing.Print draws it today"
        else:
            old = Image.open(old_p)
            old_src = str(old_p.relative_to(C.REPO))
        new = Image.open(HERE / f"{tag}_rail_south_on_deck.png")
        o_low, n_low = band_rows(old)[1], band_rows(new)[1]
        # the scene: does the band draw over the pawn?
        info_on, info_off = {}, {}
        on = np.asarray(render_steel(look, True, info=info_on).convert("RGB")).astype(int)
        off = np.asarray(render_steel(look, False, info=info_off).convert("RGB")).astype(int)
        hx = int(4.5 * 128)
        y0, y1 = int(info_on["band_top"]), int(info_on["band_low"]) + 1
        win = (slice(y0, y1), slice(hx - 40, hx + 40))
        covered = int((np.abs(on[win] - off[win]).sum(2) > 30).sum())
        r = dict(deck_south_256=edge256, old_band_low_256=o_low, old_below_px=o_low - edge256, old_source=old_src,
                 new_band_low_256=n_low, new_below_px=n_low - edge256,
                 old_verdict="RED" if abs(o_low - edge256) > 2 else "GREEN",
                 new_verdict="GREEN" if abs(n_low - edge256) <= 2 else "RED",
                 scene_deck_south=info_on["deck_south"], scene_band_low=info_on["band_low"],
                 scene_pawn_low=info_on["pawn_low"], band_pixels_over_pawn=covered)
        if r["new_verdict"] != "GREEN" or covered == 0:
            bad.append(look)
        res[look] = r
        print(look, r, flush=True)
    (HERE / "measure_steel.json").write_text(json.dumps(res, indent=1) + "\n")
    print("MEASURE_STEEL %s" % ("GREEN on every look" if not bad else "RED on " + ",".join(bad)))
    return 1 if bad else 0


# ============================================================================================== 4. the reel fully deployed
HOSE = C.TEX / "RimMandrake/FlowWorks/Hose"
PIPE = C.TEX / "RimMandrake/FlowWorks/Pipe"
REEL_DRAW = 2.15        # RM_HoseReelStyles.xml drawSize, every look
GROUND = (128, 104, 74, 255)


def hose_dir(look: str) -> Path:
    return HOSE if look == "Scrapper" else HOSE / "Styles" / look


def pipe_ew_tile(look: str) -> Image.Image:
    """The east-west straight of the look's pipe atlas (4 x 4 tiles): the tile whose pipe touches its left and right
    edges and neither the top nor the bottom."""
    a = Image.open(PIPE / look / "UniversalPipe_Atlas.png").convert("RGBA")
    s = a.width // 4
    al = np.asarray(a)[..., 3]
    for j in range(4):
        for i in range(4):
            t = al[j * s:(j + 1) * s, i * s:(i + 1) * s] > 64
            if t[:, :3].any() and t[:, -3:].any() and not t[:3, :].any() and not t[-3:, :].any():
                return a.crop((i * s, j * s, (i + 1) * s, (j + 1) * s))
    raise SystemExit("no east-west straight in %s's pipe atlas" % look)


def outlet_point(reel: Image.Image) -> tuple[int, int]:
    """The west outlet of a west-facing reel picture: the leftmost opaque column, and the middle of its opaque rows
    in the first 8 columns from there (the coupling)."""
    a = np.asarray(reel)[..., 3] > 64
    cols = np.where(a.any(0))[0]
    x0 = int(cols.min())
    rows = np.where(a[:, x0:x0 + 8].any(1))[0]
    return x0, int((rows.min() + rows.max()) / 2)


def deployed_scene(look: str, P: int = 128, cells: int = 4, reel_png: Path | None = None) -> tuple[Image.Image, dict]:
    """One reel fully deployed, west-facing as drawn: a pipe of the look runs in from the east map edge to the reel's
    cell centre and is drawn first (beneath the reel), the reel's deployed picture at its drawSize over its cell, and the
    charged hose strand laid from the reel's outlet coupling west to a nozzle `cells` cells away."""
    W, H = (cells + 4) * P, 3 * P
    img = Image.new("RGBA", (W, H), GROUND)
    rx, ry = (cells + 2.5) * P, 1.5 * P                      # the reel's cell centre (cell cells+2, row 1)
    tile = pipe_ew_tile(look).resize((P, P), Image.LANCZOS)
    img.alpha_composite(tile, (int(rx + 0.5 * P), int(ry - 0.5 * P)))            # the cell east of the reel
    img.alpha_composite(tile.crop((P // 2, 0, P, P)), (int(rx), int(ry - 0.5 * P)))  # to the reel's centre, under it
    reel = Image.open(reel_png or hose_dir(look) / "Reel_Deployed.png").convert("RGBA")
    d = round(REEL_DRAW * P)
    reel = reel.resize((d, d), Image.LANCZOS)
    rx0, ry0 = int(rx - d / 2), int(ry - d / 2)
    ox, oy = outlet_point(reel)
    ox, oy = rx0 + ox, ry0 + oy
    strand = Image.open(hose_dir(look) / "Strand_Plump.png").convert("RGBA")
    h = round(P * 0.22)
    st = strand.resize((round(strand.width * h / strand.height), h), Image.LANCZOS)
    end = int(1.5 * P)
    lay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    for x in range(end, ox + 6, st.width):
        lay.alpha_composite(st, (x, oy - h // 2))
    lay = lay.crop((0, 0, ox + 6, H))
    img.alpha_composite(lay, (0, 0))
    noz = Image.open(hose_dir(look) / "Nozzle_Bare.png").convert("RGBA").resize((P, P), Image.LANCZOS)
    noz = noz.transpose(Image.FLIP_LEFT_RIGHT)               # drawn pointing east; the hose runs west
    na = np.asarray(noz)[..., 3] > 64
    ncols = np.where(na.any(0))[0]
    nrows = np.where(na[:, ncols.max() - 4:ncols.max() + 1].any(1))[0]
    img.alpha_composite(noz, (end - int(ncols.max()) + 4, oy - int((nrows.min() + nrows.max()) / 2)))
    img.alpha_composite(reel, (rx0, ry0))
    return img, dict(look=look, reel_cell_centre=(rx, ry), outlet=(ox, oy), pipe_row=ry, hose_row=oy, P=P,
                     outlet_below_centre_cells=round((oy - ry) / P, 3))


def build_reels():
    made = {}
    for look in ("Scrapper", "Industrial", "Modern", "Futuristic"):
        img, info = deployed_scene(look)
        img.save(HERE / f"reel_{look}_deployed.png")
        made[look] = info
        print(look, info, flush=True)
    # Modern did not match (the judge, round 1): its pipe showed through the open frame above the thin pedestal. The
    # redraw (raw/reel_Modern_wide_base.png, gen_reel_modern.py): a wide plinth under the frame; composed the same way.
    # Try 1 still showed the pipe (the cell centre is the open space under the drum); try 2 (raw/reel_Modern_back_panel.png)
    # closes the frame behind the drum.
    for t in ("wide_base", "back_panel"):
        raw = HERE / "raw" / f"reel_Modern_{t}.png"
        if raw.exists():
            Image.open(raw).convert("RGBA").save(HERE / f"Reel_Deployed_Modern_{t}.png")
            img, info = deployed_scene("Modern", reel_png=HERE / f"Reel_Deployed_Modern_{t}.png")
            img.save(HERE / f"reel_Modern_deployed_{t}.png")
            made[f"Modern_{t}"] = info
            print(f"Modern_{t}", info, flush=True)
    (HERE / "made_reels.json").write_text(json.dumps(made, indent=1) + "\n")


# ============================================================================================== the sheets and pick images
STEEL_SRC = ("offline scene, two 6 x 5 cell scenes: railings OFF (top) over railings ON (bottom); drawn by "
             "JettyBridgeRedesign/gen_render.py through redraw_1130/redraw_1130.py")
CLOSE_SRC = "a 2x crop of the two pictures beside it, the deck round the pawn: before above, the redraw below"
PAWN_NOTE = ("the pawn stands where the game will draw it once the planned draw offset lands: its foot on the deck's "
             "south edge (the game today draws it about a fifth of a cell lower)")
JUDGE_STEEL = {"Scrapper": "judge KEEP: the south railing rests on the deck's south edge and its pipes cover the pawn's "
                           "lower body",
               "Industrial": "judge KEEP, and the judge's pick of the four: the yellow bar and mesh show the foot on the "
                             "deck and the overlap in front of the pawn most clearly",
               "Modern": "judge KEEP: the segmented south railing sits on the deck edge and covers the pawn's base",
               "Futuristic": "judge KEEP: the dark south band rests on the deck edge and its strands cross the pawn's "
                             "bottom hem, so the railing reads in front of him"}


def sheet_steel():
    import subprocess
    PICK_DIR.mkdir(parents=True, exist_ok=True)
    rc = 0
    for look, (opt, *_r) in STEEL.items():
        tag = f"steel_{look}_{opt}" if opt != "now" else f"steel_{look}"
        name = f"flowworks_redraw_1130_steel_{look}"
        before = (f"redraw_his_notes/steel_{look}_{opt}_lean_over.png" if opt != "now" else "g1_options/steel_Modern_now.png")
        bl = "before: the 2026-11-29 redraw of your pick" if opt != "now" else "now: as it ships (not shown to you before)"
        pics = [(before, "now", bl, (6, 10), STEEL_SRC),
                (f"redraw_1130/{tag}_foot_on_deck.png", "A", "the south railing's foot on the deck's south edge, rising "
                 "over the deck and over the pawn; " + PAWN_NOTE, (6, 10), STEEL_SRC),
                (f"redraw_1130/{tag}_closeup.png", "now", "close-up at 2x, not an option: the deck round the pawn, "
                 "railings on; before above, the redraw below", (3.66, 3.17), CLOSE_SRC)]
        key = f"RM_SuspensionDeck_Steel_{look}"
        refs = {key: [{"path": REL + f, "size": {"drawSize": list(sz), "footprint": list(sz), "source": src}}
                      for f, _m, _l, sz, src in pics]}
        pick = f"your pick {opt}" if opt != "now" else "what ships"
        q = {"key": "pick", "label": "Which picture should this use?",
             "explain": "The steel bridge, " + look + " look: before, then the south railing redrawn with its foot on "
                        "the deck.",
             "options": [["A", "use option A"], ["ship", "keep the picture before"], ["redraw", "none of these: redraw it"]],
             "rows": {key: {"prefill": "A", "why": JUDGE_STEEL[look],
                            "context": f"Steel bridge, {look} look ({pick}). A: the south railing's foot on the deck's "
                                       f"south edge; {PAWN_NOTE}."}}}
        labels = {name: {"title": f"Steel bridge, {look} look: the south railing stands on the deck (2026-11-30)",
                         "rows": {key: {"heading": f"Steel bridge, {look} look ({pick})", "per_line": 3,
                                        "pictures": {Path(f).name: {"mark": m, "label": lab} for f, m, lab, _s, _x in pics},
                                        "marks": {"A": pics[1][2]}}}}}
        (HERE / f"{name}.question.json").write_text(json.dumps(q, indent=1) + "\n")
        (HERE / f"{name}.references.json").write_text(json.dumps(refs, indent=1) + "\n")
        (HERE / f"{name}.labels.json").write_text(json.dumps(labels, indent=1) + "\n")
        rc |= subprocess.call([sys.executable, str(C.REPO / "src/RimMandrake/Utils/art/pick_image.py"), "--dir", str(HERE),
                               "--labels", str(HERE / f"{name}.labels.json"), "--out", str(PICK_DIR), "--root",
                               str(C.REPO), name])
    return rc



def sheet_reel():
    """The Modern reel in full deployment: his pick C as installed, then the redraw (plinth and back panel)."""
    import subprocess
    name, key = "flowworks_redraw_1130_reel_Modern", "RM_HoseReel_Modern"
    src = ("composed from the art: 8 x 3 cells, the reel's deployed picture (drawSize 2.15) on its cell, a Modern pipe "
           "drawn under it to the cell centre, the hose laid 4 cells west to a nozzle; redraw_1130.py reels")
    pics = [("redraw_1130/reel_Modern_deployed.png", "now", "now: your pick C as installed; the pipe under the reel shows "
             "through the open frame beneath the drum", (8, 3), src),
            ("redraw_1130/reel_Modern_deployed_back_panel.png", "A", "a wide plinth and a solid back panel behind the "
             "drum hide the pipe's end; if you pick it, the stored picture and the north and south facings get the same "
             "change before it is installed", (8, 3), src)]
    refs = {key: [{"path": REL + f, "size": {"drawSize": list(sz), "footprint": list(sz), "source": x}}
                  for f, _m, _l, sz, x in pics]}
    q = {"key": "pick", "label": "Which picture should this use?",
         "explain": "The Modern hose reel in full deployment: the pipe drawn beneath it, the hose paid out.",
         "options": [["A", "use option A"], ["ship", "keep your pick C as installed"], ["redraw", "none of these: redraw it"]],
         "rows": {key: {"prefill": "A", "why": "judge KEEP on the repair: the east pipe disappears behind the solid "
                                                 "panel; pick C's tan hose, red flanges and valve are kept",
                        "context": "Modern hose reel deployed. A: plinth and back panel so the pipe's end is hidden."}}}
    labels = {name: {"title": "The Modern hose reel in full deployment (2026-11-30)",
                     "rows": {key: {"heading": "Modern hose reel, deployed, a pipe built under it", "per_line": 2,
                                    "pictures": {Path(f).name: {"mark": m, "label": lab} for f, m, lab, _s, _x in pics},
                                    "marks": {"A": pics[1][2]}}}}}
    (HERE / f"{name}.question.json").write_text(json.dumps(q, indent=1) + "\n")
    (HERE / f"{name}.references.json").write_text(json.dumps(refs, indent=1) + "\n")
    (HERE / f"{name}.labels.json").write_text(json.dumps(labels, indent=1) + "\n")
    return subprocess.call([sys.executable, str(C.REPO / "src/RimMandrake/Utils/art/pick_image.py"), "--dir", str(HERE),
                            "--labels", str(HERE / f"{name}.labels.json"), "--out", str(PICK_DIR), "--root",
                            str(C.REPO), name])


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "steel":
        build_steel()
    elif cmd == "measure":
        sys.exit(measure())
    elif cmd == "reels":
        build_reels()
    elif cmd == "sheet":
        sys.exit(sheet_steel() | sheet_reel())
    else:
        print(__doc__)
