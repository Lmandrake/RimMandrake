#!/usr/bin/env python3
"""Previews of the FlowWorks fountain's moving liquid (jet.py).

    previews.py gifs [NAME...]     one animated GIF per case: true scale (64 px a cell) and 4x, each beside a vanilla
                                   human, on the ground colour; plus a still strip per case for the judge
    previews.py stills [NAME...]   rebuild just the still strips
    previews.py sheet              one MP4 of every case at 4x, from the tiles the gifs step kept
    previews.py sheets             six review sheets for frozen stone, fire, outlets, supply, wind and chemfuel
    previews.py bench              quads per frame and time per frame by design and effect (JSON + table)

All files, including sheet tiles and timing data, are written under --out DIR.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jet  # noqa: E402

REPO = HERE.parents[4]


OUT = REPO / "Transient" / "fountain_round2_20261130"
ROUND_ONE = OUT.with_name("fountain_painterly_20261130")
REFERENCE = (REPO / "design/concepts/FlowWorks/version/next_version/references"
             / "frozen_fountain_his_reference_2026-11-30.png")
W_ = jet.Case

CASES = {
    # the algorithm comparison (water, full flow)
    "A_water_full": W_("A"), "B_water_full": W_("B"), "C_water_full": W_("C"),
    "A_water_full_piecesonly": W_("A", alg="pieces"), "B_water_full_piecesonly": W_("B", alg="pieces"),
    "C_water_full_piecesonly": W_("C", alg="pieces"),
    # the three liquids
    "A_mucus_full": W_("A", "mucus"), "B_mucus_full": W_("B", "mucus"), "C_mucus_full": W_("C", "mucus"),
    "A_tar_full": W_("A", "tar"), "B_tar_full": W_("B", "tar"), "C_tar_full": W_("C", "tar"),
    # the flow as a gauge: climbing, full height, sagging and sputtering, backed up (12 s loop)
    "A_water_gauge": W_("A", schedule="gauge", period_ticks=720),
    "B_water_gauge": W_("B", schedule="gauge", period_ticks=720),
    "C_water_gauge": W_("C", schedule="gauge", period_ticks=720),
    # the wind, blowing east, at three strengths
    "B_water_wind_light": W_("B", wind=0.3), "B_water_wind_moderate": W_("B", wind=0.6),
    "B_water_wind_strong": W_("B", wind=1.0),
    # the frozen jet
    "A_water_frozen": W_("A", temp_c=-12.0), "B_water_frozen": W_("B", temp_c=-12.0),
    "C_water_frozen": W_("C", temp_c=-12.0),
    # lit
    "B_chemfuel_lit": W_("B", "chemfuel", lit=True), "B_tar_lit": W_("B", "tar", lit=True),
}


SUPPLY = (("trickle", "Trickle · 0.15×", 0.15, None),
          ("half", "Half draw · 0.5×", 0.5, None),
          ("full", "Normal draw · 1×", 1, None),
          ("huge", "Huge pump · 4.5×", 4.5, None),
          ("huge_capped", "Huge pump · head set to 0.14 cells", 4.5, 0.14))
WIND = (("calm", "Calm", 0), ("breeze", "Breeze", 0.65), ("strong", "Strong", 1.4),
        ("gale", "Gale", 2.8), ("squall", "Squall", 6), ("storm", "Storm", 16))


def supply_name(design, label):
    return f"{design}_water_full" if label == "full" else f"{design}_water_supply_{label}"


def wind_name(label):
    if label == "calm":
        return "B_water_full"
    return f"B_water_wind_{label}" if label != "strong" else "B_water_wind_hard"


OUTLETS = tuple(f"{d}_{liquid}_full" for d in "ABC" for liquid in jet.LIQUIDS)
SUPPLIES = tuple(supply_name(d, key) for d in "ABC" for key, _, _, _ in SUPPLY)
WINDS = tuple(wind_name(key) for key, _, _ in WIND)
FROZEN = tuple(f"{d}_water_frozen" for d in "ABC")
FIRES = ("B_chemfuel_lit", "B_tar_lit")
FUEL_WIND = "B_chemfuel_wind_gale"
ROUND_TWO_CASES = tuple(dict.fromkeys((*OUTLETS, *FROZEN, *FIRES, *SUPPLIES, *WINDS, FUEL_WIND)))

for design in "ABC":
    CASES[f"{design}_chemfuel_full"] = W_(design, "chemfuel")
    for key, _, supply, head in SUPPLY:
        if key != "full":
            CASES[supply_name(design, key)] = W_(design, schedule=str(supply), max_head=head)
for key, _, force in WIND:
    if force:
        CASES[wind_name(key)] = W_("B", wind=force)
CASES[FUEL_WIND] = W_("B", "chemfuel", wind=2.8)


def _font(sz):
    for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",):
        if os.path.isfile(p):
            return ImageFont.truetype(p, sz)
    return ImageFont.load_default()


_HUMANS = {}


def human(ppc):
    if ppc not in _HUMANS:
        sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art"))
        import scale_panel
        _HUMANS[ppc] = scale_panel.human_sprite(ppc)
    return _HUMANS[ppc]


def at_scale(canvas_rgb, ppc):
    k = (jet.SS * 256) / ppc
    return canvas_rgb.resize((round(canvas_rgb.width / k), round(canvas_rgb.height / k)), Image.LANCZOS)


def panel(canvas_rgb, ppc, viewport=jet.DEFAULT_VIEW):
    """A whole scene, with the pawn one cell to the left and both cell bottoms aligned."""
    fountain = at_scale(canvas_rgb, ppc)
    hum, mesh, head = human(ppc)
    pad_x, _ = (round(v * ppc / 256) for v in viewport.offset)
    x0 = max(0, ppc + ppc // 4 - pad_x)
    pawn_x = x0 + pad_x - ppc - ppc // 4
    below = round((viewport.bottom - 384) * ppc / 256)
    H = max(fountain.height, 2 * ppc + below)
    out = Image.new("RGBA", (x0 + fountain.width, H), jet.GROUND + (255,))
    out.paste(fountain, (x0, H - fountain.height))
    out.alpha_composite(hum, (round(pawn_x + ppc / 2 - mesh / 2),
                              round(H - below - ppc / 2 - mesh / 2 - head)))
    return out.convert("RGB")


def compose(canvas_rgb, label, sub, viewport=jet.DEFAULT_VIEW):
    a = panel(canvas_rgb, 64, viewport)
    b = at_scale(canvas_rgb, 256)
    top = 40
    Wd = 10 + a.width + 24 + b.width + 10
    H = top + b.height + 10
    out = Image.new("RGB", (Wd, H), (30, 24, 20))
    out.paste(a, (10, top + b.height - a.height))
    out.paste(b, (10 + a.width + 24, top))
    d = ImageDraw.Draw(out)
    d.text((10, 4), label, fill=(240, 232, 215), font=_font(15))
    d.text((10, 22), sub, fill=(200, 190, 170), font=_font(12))
    d.text((10, top + b.height - a.height - 16), "true scale, 64 px a cell", fill=(200, 190, 170), font=_font(11))
    return out, a, b


def frames_of(case):
    step = 2 if case.period_ticks <= 240 else 3
    return list(range(0, case.period_ticks, step)), step


def still_ticks(case, ticks):
    """Show five phases of the gauge, giving the off phase time to drain, or four evenly spaced moments."""
    if case.schedule == "gauge":
        want = [round(sec * case.period_ticks / 12.0) for sec in (0.95, 2.5, 4.8, 7.5, 10.5)]
        return {min(ticks, key=lambda x: abs(x - w)) for w in want}
    return {ticks[0], ticks[len(ticks) // 4], ticks[len(ticks) // 2], ticks[3 * len(ticks) // 4]}


def sub_line(name, case, tick):
    t = (tick % case.period_ticks) / jet.TPS
    if case.schedule == "gauge":
        f, _ = jet.flow_at(np.array([t]), case)
        return f"gauge, {jet.gauge_phase(t, case.P)}: flow drawn {float(f[0]):.2f}  |  4x close look on the right"
    parts = [("pieces only" if case.alg == "pieces" else "ribbon + pieces")]
    if case.schedule != "full":
        parts.append(f"draw {case.schedule}×")
    if case.max_head is not None:
        parts.append(f"head limit {case.max_head:g} cells")
    if case.wind:
        parts.append(f"wind {case.wind:g} east")
    if case.temp_c < jet.LIQUIDS[case.liquid].freeze_c:
        parts.append(f"{case.temp_c:.0f} C, frozen")
    if case.lit:
        parts.append("lit")
    return ", ".join(parts) + "  |  4x close look on the right"


def write_stills(out, name, stills):
    """Four moments (five for the gauge) at 1x, enlarged by nearest neighbor, and at 4x."""
    judge = out / "judge"
    judge.mkdir(parents=True, exist_ok=True)
    small, large = zip(*(stills[tick] for tick in sorted(stills)))
    tile_w = large[0].width
    small_h = small[0].height
    width = (tile_w + 8) * len(large) - 8
    mid_y = small_h + 50
    large_y = mid_y + small_h * 2 + 23
    strip = Image.new("RGB", (width, large_y + large[0].height), (30, 24, 20))
    draw = ImageDraw.Draw(strip)
    for i, (tick, a, b) in enumerate(zip(sorted(stills), small, large)):
        x = i * (tile_w + 8)
        t = tick / jet.TPS
        case = CASES[name]
        phase = f"   {jet.gauge_phase(t, case.P)}" if case.schedule == "gauge" else ""
        draw.text((x + 8, 4), f"{t:.2f} s{phase}", font=_font(14), fill=(240, 232, 215))
        draw.text((x + 8, 24), "64 px/cell", font=_font(11), fill=(204, 190, 173))
        strip.paste(a, (x, 41))
        strip.paste(a.resize((a.width * 2, small_h * 2), Image.NEAREST), (x, mid_y))
        draw.text((x + 8, large_y - 17), "256 px/cell", font=_font(11), fill=(204, 190, 173))
        strip.paste(b, (x, large_y))
    strip.save(judge / f"{name}_stills.png")


def stills(names, out=OUT):
    for name in names:
        case = CASES[name]
        ticks, _ = frames_of(case)
        viewport = jet.loop_viewport(case)
        images = {tick: (panel(im, 64, viewport), panel(im, 256, viewport))
                  for tick in sorted(still_ticks(case, ticks))
                  for im in [jet.render(jet.geometry(tick, case), case, viewport)]}
        write_stills(out, name, images)


def _save_gif(path, frames, step):
    # A shared palette keeps shading and stone colors stable across frames.
    picks = frames[::max(1, len(frames) // 12)]
    sw, sh = frames[0].width // 2, frames[0].height // 2
    sample = Image.new("RGB", (sw, sh * len(picks)))
    for i, frame in enumerate(picks):
        sample.paste(frame.resize((sw, sh), Image.Resampling.BOX), (0, sh * i))
    palette = sample.quantize(colors=256, method=Image.Quantize.MEDIANCUT)
    pal = [f.quantize(palette=palette, dither=Image.Dither.NONE) for f in frames]
    # GIF stores centiseconds. Round each frame boundary to keep the full loop on time.
    boundaries = [round(i * step * 100 / jet.TPS) for i in range(len(frames) + 1)]
    dur = [10 * (b - a) for a, b in zip(boundaries, boundaries[1:])]
    pal[0].save(path, save_all=True, append_images=pal[1:], duration=dur, loop=0, optimize=False, disposal=1)


def _gif(task):
    out, name, gif_only = task
    case = CASES[name]
    viewport = jet.loop_viewport(case)
    ticks, step = frames_of(case)
    if gif_only:
        step = 3
        ticks = list(range(0, case.period_ticks, step))
    if case.temp_c < jet.LIQUIDS[case.liquid].freeze_c:
        ticks, step = [0], case.period_ticks
    picks = still_ticks(case, ticks)
    frames, tiles, gms, rms, quads = [], [], [], [], []
    still_frames = {}
    for tk in ticks:
        t0 = time.perf_counter()
        g = jet.geometry(tk, case)
        t1 = time.perf_counter()
        im = jet.render(g, case, viewport)
        t2 = time.perf_counter()
        gms.append((t1 - t0) * 1e3)
        rms.append((t2 - t1) * 1e3)
        quads.append(g.quads())
        title = name.replace("_", " ")
        fr, a, b = compose(im, f"Fountain {title}", sub_line(name, case, tk), viewport)
        frames.append(fr)
        if not gif_only:
            tiles.append(np.asarray(b.resize((b.width // 2, b.height // 2), Image.LANCZOS)))
            if tk in picks:
                still_frames[tk] = (a, b)
    gp = out / f"{name}.gif"
    _save_gif(gp, frames, step)
    if not gif_only:
        np.save(out / "work" / "tiles" / f"{name}.npy", np.stack(tiles))
        write_stills(out, name, still_frames)
    result = dict(frames=len(ticks), fps=round(jet.TPS / step, 1), geom_ms_mean=round(float(np.mean(gms)), 2),
                  geom_ms_max=round(float(np.max(gms)), 2), raster_ms_mean=round(float(np.mean(rms)), 1),
                  quads_mean=round(float(np.mean(quads)), 1), quads_max=int(np.max(quads)),
                  gif_mb=round(gp.stat().st_size / 1e6, 2))
    print(name, result, flush=True)
    return name, result


def gifs(names, out=OUT, gif_only=False, jobs=1):
    out.mkdir(parents=True, exist_ok=True)
    tasks = [(out, name, gif_only) for name in names]
    if not gif_only:
        (out / "work" / "tiles").mkdir(parents=True, exist_ok=True)
    if jobs == 1:
        results = dict(map(_gif, tasks))
    else:
        with ProcessPoolExecutor(max_workers=jobs, mp_context=get_context("spawn")) as pool:
            results = dict(pool.map(_gif, tasks))
    if not gif_only:
        stats_path = out / "work" / "preview_stats.json"
        stats = json.loads(stats_path.read_text()) if stats_path.exists() else {}
        stats.update(results)
        stats_path.write_text(json.dumps(stats, indent=1) + "\n")


def sheet(out_dir=OUT):
    """One MP4: every case's 4x tile in a grid, 12 s; a shorter loop repeats."""
    names = [n for n in CASES if (out_dir / "work" / "tiles" / f"{n}.npy").is_file()]
    tiles = {n: np.load(out_dir / "work" / "tiles" / f"{n}.npy", mmap_mode="r") for n in names}
    if not tiles:
        raise ValueError("generate GIFs with tiles before building the MP4")
    th = max(tile.shape[1] for tile in tiles.values())
    tw = max(tile.shape[2] for tile in tiles.values())
    cols = 6
    rows = (len(names) + cols - 1) // cols
    lab = 18
    Wd, H = cols * tw, rows * (th + lab)
    Wd += Wd % 2; H += H % 2
    fps = 30
    n_out = 12 * fps
    out = out_dir / "flowworks_fountain_all_cases_sheet.mp4"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{Wd}x{H}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "20", str(out)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    font = _font(12)
    for i in range(n_out):
        t = i / fps
        im = Image.new("RGB", (Wd, H), (30, 24, 20))
        d = ImageDraw.Draw(im)
        for j, n in enumerate(names):
            c = CASES[n]
            ticks, step = frames_of(c)
            k = int(round((t * jet.TPS) % c.period_ticks / step)) % len(ticks)
            x, y = (j % cols) * tw, (j // cols) * (th + lab)
            tile = tiles[n][k % len(tiles[n])]
            im.paste(Image.fromarray(tile), (x, y + lab + th - tile.shape[0]))
            d.text((x + 4, y + 2), n, fill=(240, 232, 215), font=font)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    rc = p.wait()
    print(out, "rc", rc, round(out.stat().st_size / 1e6, 2), "MB")


PAPER = (29, 26, 23)
PANEL_EDGE = (61, 53, 43)
TEXT = (247, 237, 219)
SUBTLE = (202, 188, 165)
REVIEW_TICK = 62


def review_pair(name, tick=REVIEW_TICK, viewport=None, grey=False):
    case = CASES[name]
    viewport = viewport or jet.loop_viewport(case)
    image = jet.render(jet.geometry(tick, case), case, viewport)
    close = at_scale(image, 256)
    native = panel(image, 64, viewport)
    if grey:
        close, native = (ImageOps.grayscale(im).convert("RGB") for im in (close, native))
    return close, native


def round_one_pair(folder, name, tick, viewport):
    """Read the original lossless same-tick still at both review scales."""
    source = folder / "judge" / f"{name}_stills.png"
    if not source.is_file():
        raise FileNotFoundError(f"Original fire still needed for comparison: {source}. Use --round-one DIR.")
    frame = (tick % 240) // 60
    old_width, old_scene, gap = 640, 384, 8
    x = frame * (old_width + gap)
    with Image.open(source) as im:
        # The old 4× pawn added 88 px of empty ground above the fountain's 424 px canvas.
        old_close = im.crop((x + old_width - old_scene, 545, x + old_width, 969))
        old_native = im.crop((x, 41, x + 160, 169))
    added_left = jet.DEFAULT_VIEW.left - viewport.left
    added_top = jet.DEFAULT_VIEW.top - viewport.top
    added_right = viewport.right - jet.DEFAULT_VIEW.right
    added_bottom = viewport.bottom - jet.DEFAULT_VIEW.bottom
    close = ImageOps.expand(old_close, (added_left, added_top, added_right, added_bottom), fill=jet.GROUND)
    native = ImageOps.expand(old_native, (added_left // 4, 0, added_right // 4, added_bottom // 4), fill=jet.GROUND)
    return close, native


def write_review(path, title, subtitle, rows):
    """Lay out labeled 4× panels with a native-scale strip immediately below each."""
    horizontal, vertical = 12, 14
    pad, label, footer = 18, 35, 24
    row_widths, row_heights = [], []
    for row in rows:
        row_widths.append(sum(max(close.width, 300) for _, close, _ in row) + horizontal * (len(row) - 1))
        row_heights.append(label + max(close.height for _, close, _ in row) + footer
                           + max(native.height for _, _, native in row if native is not None))
    w = max(row_widths) + 2 * pad
    h = 80 + pad + sum(row_heights) + (len(rows) - 1) * vertical
    sheet_img = Image.new("RGB", (w, h), PAPER)
    draw = ImageDraw.Draw(sheet_img)
    draw.text((pad, 13), title, font=_font(29), fill=TEXT)
    draw.text((pad, 49), subtitle, font=_font(15), fill=SUBTLE)
    y = 80
    for row, row_height in zip(rows, row_heights):
        max_close = max(close.height for _, close, _ in row)
        x = pad
        for title, close, native in row:
            width = max(close.width, 300)
            draw.rectangle((x, y, x + width - 1, y + row_height - 1), fill=PANEL_EDGE)
            draw.text((x + 9, y + 8), title, font=_font(15), fill=TEXT)
            # Ground lines align within a row, so the height differences are directly visible.
            sheet_img.paste(close, (x + (width - close.width) // 2, y + label + max_close - close.height))
            if native is not None:
                draw.text((x + 9, y + label + max_close + 4), "64 px/cell · vanilla human", font=_font(12), fill=TEXT)
                sheet_img.paste(native, (x + 8, y + label + max_close + footer))
            x += width + horizontal
        y += row_height + vertical
    sheet_img.save(path)


def reviews(out=OUT, round_one=ROUND_ONE, tick=REVIEW_TICK):
    out.mkdir(parents=True, exist_ok=True)

    def item(name, label, at=tick, viewport=None, grey=False):
        return (label, *review_pair(name, at, viewport, grey))

    frozen = [item(name, label) for name, label in zip(FROZEN, ("A · Tiered bowl", "B · Spout pillar", "C · Cairn spring"))]
    with Image.open(REFERENCE) as reference:
        reference = ImageOps.contain(reference.convert("RGB"), (675, 424), Image.Resampling.LANCZOS)
    write_review(out / "sheet_frozen.png", "When the fountain freezes",
                 "4× on the original stone · Snow on upper surfaces, ice below the lips, glazed pools",
                 [[frozen[0], ("Owner’s winter reference", reference, None)], frozen[1:]])

    fire_tick = (round(tick / 60) * 60) % 240
    fire = []
    for name, label in zip(FIRES, ("Chemfuel", "Tar")):
        viewport = jet.loop_viewport(CASES[name])
        fire.append([(f"{label} · Round one", *round_one_pair(round_one, name, fire_tick, viewport)),
                     item(name, f"{label} · Round two", fire_tick, viewport)])
    write_review(out / "sheet_fire.png", "Burning chemfuel and tar",
                 f"Matched moment at {fire_tick / jet.TPS:g} s · 4× above, native scale below", fire)

    outlet = [[item(f"{d}_{liquid}_full", f"{d} · {liquid.capitalize()}") for liquid in jet.LIQUIDS] for d in "ABC"]
    write_review(out / "sheet_outlet.png", "The front spillway",
                 "4× at full supply · Look at the shoulders of each notch and the narrowing fall below it", outlet)

    supply_view = [jet.loop_viewport(CASES[name]) for name in SUPPLIES]
    common = jet.Viewport(min(v.left for v in supply_view), min(v.top for v in supply_view),
                          max(v.right for v in supply_view), max(v.bottom for v in supply_view))
    supply = [[item(supply_name(d, key), f"{d} · {label}", viewport=common) for key, label, _, _ in SUPPLY] for d in "ABC"]
    write_review(out / "sheet_supply.png", "How high can it go?",
                 "Water at five settings at 4× · Shared baseline · Head measured above the spout", supply)

    wind = [item(wind_name(key), f"{label} · {force:g}") for key, label, force in WIND]
    write_review(out / "sheet_wind.png", "Reading the wind in the water",
                 "Six levels of eastward wind · Every panel is at 4× · Long panels show the entire spray tail",
                 [wind[:3], wind[3:5], [wind[5]]])

    write_review(out / "sheet_chemfuel_water.png", "Water and chemfuel",
                 "Same fountain and supply at 4× · Monochrome above · Eastward gale below",
                 [[item("B_water_full", "Water · Calm · Monochrome", grey=True),
                   item("B_chemfuel_full", "Chemfuel · Calm · Monochrome", grey=True)],
                  [item(wind_name("gale"), "Water · Wind 2.8"),
                   item(FUEL_WIND, "Chemfuel · Wind 2.8")]])


def quad_breakdown(g):
    return dict(ribbons=sum(len(r["pts"]) - 1 for r in g.ribbons if r.get("kind") != "spill"),
                outlet=sum(len(r["pts"]) - 1 for r in g.ribbons if r.get("kind") == "spill"),
                mist=sum(len(r["pts"]) - 1 for r in g.mist),
                drops=sum(len(b["x"]) for b in g.blobs),
                landings=sum(len(b["x"]) for b in g.rings),
                strands=sum(len(b["x0"]) for b in g.strands),
                tongues=sum(len(b["x"]) for b in g.flames),
                smoke=sum(len(b["x"]) for b in g.smoke),
                ice=len(g.ice), snow=len(g.snow))


def bench(out=OUT):
    """Time geometry over a full loop and sample the Python raster every tenth tick."""
    cases = {f"{alg}_{design}": W_(design, alg=alg) for alg in ("ribbon", "pieces") for design in "ABC"}
    names = [*FROZEN, *FIRES, FUEL_WIND, "B_chemfuel_full", "B_tar_full", "B_mucus_full"]
    names += [supply_name(d, key) for d in "ABC" for key in ("trickle", "huge", "huge_capped")]
    names += [wind_name(key) for key in ("strong", "gale", "storm")]
    cases.update({name: CASES[name] for name in names})
    rows = {}
    for name, c in cases.items():
        viewport = jet.loop_viewport(c)
        q, ms, raster = [], [], []
        effect_counts = {}
        for tk in range(c.period_ticks):
            t0 = time.perf_counter()
            g = jet.geometry(tk, c)
            ms.append((time.perf_counter() - t0) * 1e3)
            q.append(g.quads())
            for effect, count in quad_breakdown(g).items():
                effect_counts.setdefault(effect, []).append(count)
            if tk % 10 == 0:
                t0 = time.perf_counter()
                jet.render(g, c, viewport)
                raster.append((time.perf_counter() - t0) * 1e3)
        rows[name] = dict(quads_mean=round(float(np.mean(q)), 1), quads_max=int(np.max(q)),
                          geom_ms_median=round(float(np.median(ms)), 2), geom_ms_max=round(float(np.max(ms)), 2),
                          raster_ms_median=round(float(np.median(raster)), 2), raster_ms_max=round(float(np.max(raster)), 2),
                          canvas_px=viewport.size,
                          effects={key: round(float(np.mean(v)), 1) for key, v in effect_counts.items() if any(v)})
        print(name, rows[name], flush=True)
    (out / "work").mkdir(parents=True, exist_ok=True)
    (out / "work" / "bench.json").write_text(json.dumps(rows, indent=1) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("gifs", "stills", "sheet", "sheets", "bench"))
    parser.add_argument("names", nargs="*", metavar="CASE")
    parser.add_argument("--out", type=Path, default=OUT, metavar="DIR", help="directory for all generated files")
    parser.add_argument("--round-one", type=Path, default=ROUND_ONE, help="original fire still strips")
    parser.add_argument("--gifs-only", action="store_true", help="write the round-two GIFs without auxiliary tiles or strips")
    parser.add_argument("--jobs", type=int, default=1, help="parallel GIF workers")
    parser.add_argument("--tick", type=int, default=REVIEW_TICK, help="still moment for the review sheets")
    args = parser.parse_intermixed_args()
    if args.jobs < 1:
        parser.error("--jobs must be positive")
    if args.names and args.command not in ("gifs", "stills"):
        parser.error("case names are accepted only by gifs and stills")
    if unknown := sorted(set(args.names) - CASES.keys()):
        parser.error("unknown cases: " + ", ".join(unknown))
    if args.command == "gifs":
        names = ROUND_TWO_CASES if args.gifs_only else list(CASES)
        gifs(args.names or names, args.out, args.gifs_only, args.jobs)
    elif args.command == "stills":
        stills(args.names or list(CASES), args.out)
    elif args.command == "sheet":
        sheet(args.out)
    elif args.command == "sheets":
        reviews(args.out, args.round_one, args.tick)
    else:
        bench(args.out)


if __name__ == "__main__":
    main()
