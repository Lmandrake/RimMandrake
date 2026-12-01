#!/usr/bin/env python3
"""Previews of the fountain's moving liquid (jet.py) for the owner's pick, RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN.

    previews.py gifs [NAME...]     one animated GIF per case: true scale (64 px a cell) and 4x, each beside a vanilla
                                   human, on the ground colour; plus a still strip per case for the judge
    previews.py stills [NAME...]   rebuild just the still strips
    previews.py sheet              one MP4 of every case at 4x, from the tiles the gifs step kept
    previews.py bench              quads per frame and time per frame, per algorithm and design (JSON + table)

All files, including sheet tiles and timing data, are written under --out DIR.
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import jet  # noqa: E402

REPO = HERE.parents[4]


OUT = REPO / "Transient" / "fountain_painterly_20261130"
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


def panel(canvas_rgb, ppc):
    """The canvas (jet.render at 512 px a cell, padded) at ppc px a cell, beside a vanilla human standing one cell to its
    left, on the ground colour. The fountain's cell bottom and the human's cell bottom share one line."""
    k = (jet.SS * 256) / ppc
    cw, ch = round(canvas_rgb.width / k), round(canvas_rgb.height / k)
    fountain = canvas_rgb.resize((cw, ch), Image.LANCZOS)
    hum, m, off = human(ppc)
    pad_x = round(jet.PAD[0] * ppc / 256)
    H = max(ch, round(2.0 * ppc))
    Wd = ppc + ppc // 4 - pad_x + cw
    out = Image.new("RGBA", (Wd, H), jet.GROUND + (255,))
    out.alpha_composite(hum, (int(ppc / 2 - m / 2), int(H - ppc / 2 - m / 2 - off)))
    out.paste(fountain, (ppc + ppc // 4 - pad_x, H - ch))
    return out.convert("RGB")


def compose(canvas_rgb, label, sub):
    a = panel(canvas_rgb, 64)
    b = panel(canvas_rgb, 256)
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
    if case.wind:
        parts.append(f"wind {case.wind:.1f} blowing east")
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
        images = {tick: (panel(im, 64), panel(im, 256))
                  for tick in sorted(still_ticks(case, ticks))
                  for im in [jet.frame(tick, case)]}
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


def gifs(names, out=OUT):
    tiles_dir = out / "work" / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)
    stats_path = out / "work" / "preview_stats.json"
    stats = json.loads(stats_path.read_text()) if stats_path.exists() else {}
    for name in names:
        case = CASES[name]
        ticks, step = frames_of(case)
        picks = still_ticks(case, ticks)
        frames, tiles, gms, rms, quads = [], [], [], [], []
        stills = {}
        for tk in ticks:
            t0 = time.perf_counter()
            g = jet.geometry(tk, case)
            t1 = time.perf_counter()
            im = jet.render(g, case)
            t2 = time.perf_counter()
            gms.append((t1 - t0) * 1e3)
            rms.append((t2 - t1) * 1e3)
            quads.append(g.quads())
            title = name.replace("_", " ")
            fr, a, b = compose(im, f"Fountain {title}", sub_line(name, case, tk))
            frames.append(fr)
            tiles.append(np.asarray(b.resize((b.width // 2, b.height // 2), Image.LANCZOS)))
            if tk in picks:
                stills[tk] = (a, b)
        gp = out / f"{name}.gif"
        _save_gif(gp, frames, step)
        np.save(tiles_dir / f"{name}.npy", np.stack(tiles))
        write_stills(out, name, stills)
        stats[name] = dict(frames=len(ticks), fps=round(jet.TPS / step, 1), geom_ms_mean=round(float(np.mean(gms)), 2),
                           geom_ms_max=round(float(np.max(gms)), 2), raster_ms_mean=round(float(np.mean(rms)), 1),
                           quads_mean=round(float(np.mean(quads)), 1), quads_max=int(np.max(quads)),
                           gif_mb=round(gp.stat().st_size / 1e6, 2))
        stats_path.write_text(json.dumps(stats, indent=1) + "\n")
        print(name, stats[name], flush=True)


def sheet(out_dir=OUT):
    """One MP4: every case's 4x tile in a grid, 12 s; a shorter loop repeats."""
    names = list(CASES)
    tiles = {n: np.load(out_dir / "work" / "tiles" / f"{n}.npy", mmap_mode="r") for n in names}
    th, tw = tiles[names[0]].shape[1:3]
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
            im.paste(Image.fromarray(tiles[n][k]), (x, y + lab))
            d.text((x + 4, y + 2), n, fill=(240, 232, 215), font=font)
        p.stdin.write(im.tobytes())
    p.stdin.close()
    rc = p.wait()
    print(out, "rc", rc, round(out.stat().st_size / 1e6, 2), "MB")


def bench(out=OUT):
    """Geometry cost over 240 frames and sampled Pillow raster time, with water at full flow."""
    rows = {}
    for alg in ("ribbon", "pieces"):
        for dk in "ABC":
            c = jet.Case(dk, alg=alg)
            q, ms, raster = [], [], []
            for tk in range(0, 240):
                t0 = time.perf_counter()
                g = jet.geometry(tk, c)
                ms.append((time.perf_counter() - t0) * 1e3)
                q.append(g.quads())
                if tk % 10 == 0:
                    t0 = time.perf_counter()
                    jet.render(g, c)
                    raster.append((time.perf_counter() - t0) * 1e3)
            rows[f"{alg}_{dk}"] = dict(quads_mean=round(float(np.mean(q)), 1), quads_max=int(np.max(q)),
                                       geom_ms_median=round(float(np.median(ms)), 2), geom_ms_max=round(float(np.max(ms)), 2),
                                       raster_ms_median=round(float(np.median(raster)), 2),
                                       raster_ms_max=round(float(np.max(raster)), 2))
            print(alg, dk, rows[f"{alg}_{dk}"], flush=True)
    (out / "work").mkdir(parents=True, exist_ok=True)
    (out / "work" / "bench.json").write_text(json.dumps(rows, indent=1) + "\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("gifs", "stills", "sheet", "bench"))
    parser.add_argument("names", nargs="*", metavar="CASE")
    parser.add_argument("--out", type=Path, default=OUT, metavar="DIR", help="directory for all generated files")
    args = parser.parse_intermixed_args()
    if args.names and args.command not in ("gifs", "stills"):
        parser.error("case names are accepted only by gifs and stills")
    if unknown := sorted(set(args.names) - CASES.keys()):
        parser.error("unknown cases: " + ", ".join(unknown))
    if args.command == "gifs":
        gifs(args.names or list(CASES), args.out)
    elif args.command == "stills":
        stills(args.names or list(CASES), args.out)
    elif args.command == "sheet":
        sheet(args.out)
    else:
        bench(args.out)


if __name__ == "__main__":
    main()
