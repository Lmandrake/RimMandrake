#!/usr/bin/env python3
"""Previews of the fountain's moving liquid (jet.py) for the owner's pick, RIMMANDRAKE_PROVE_FOUNTAIN_JET_OFFLINE_READS_AS_FOUNTAIN.

    previews.py gifs [NAME...]     one animated GIF per case: true scale (64 px a cell) and 4x, each beside a vanilla
                                   human, on the ground colour; plus a still strip per case for the judge
    previews.py sheet              one MP4 of every case at 4x, from the tiles the gifs step kept
    previews.py bench              quads per frame and time per frame, per algorithm and design (JSON + table)

Output: the showings folder (D:\\ClaudeWork\\rimmandrake\\showings\\flowworks_fountain_20261130\\, from the agent storage
root); tiles in its scratch folder. Nothing here is committed but this script.
"""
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


def storage_root():
    r = subprocess.run([sys.executable, os.path.expanduser("~/dev/Lodestar/bin/lib/agent_storage.py")],
                       capture_output=True, text=True, check=True).stdout.strip()
    if not r:
        raise SystemExit("agent_storage.py printed no root")
    return Path(r)


ROOT = storage_root()
OUT = ROOT / "rimmandrake" / "showings" / "flowworks_fountain_20261130"
TILES = ROOT / "scratch" / "fountain_jet_20261130_tiles"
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
    """The moments the judge sees: for the gauge, the middle of each of its five phases; else four evenly spaced."""
    if case.schedule == "gauge":
        want = [round(sec * case.period_ticks / 12.0) for sec in (0.5, 2.5, 4.8, 7.5, 10.5)]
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


def gifs(names):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "judge").mkdir(exist_ok=True)
    TILES.mkdir(parents=True, exist_ok=True)
    stats = {}
    for name in names:
        case = CASES[name]
        ticks, step = frames_of(case)
        frames, tiles, gms, rms, quads = [], [], [], [], []
        stills = {}
        for tk in ticks:
            t0 = time.perf_counter()
            g = jet.geometry(tk, case)
            t1 = time.perf_counter()
            im = jet.render(g, case)
            t2 = time.perf_counter()
            gms.append((t1 - t0) * 1e3); rms.append((t2 - t1) * 1e3); quads.append(g.quads())
            label = name.replace("_", "  ")
            fr, a, b = compose(im, f"Fountain {label}", sub_line(name, case, tk))
            frames.append(fr)
            tiles.append(np.asarray(b.resize((b.width // 2, b.height // 2), Image.LANCZOS)))
            if tk in still_ticks(case, ticks):
                stills[tk] = (a, b)
        dur = round(1000 * step / jet.TPS)
        pal = [f.quantize(colors=255, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f in frames]
        gp = OUT / f"{name}.gif"
        pal[0].save(gp, save_all=True, append_images=pal[1:], duration=dur, loop=0, optimize=False, disposal=1)
        np.save(TILES / f"{name}.npy", np.stack(tiles))
        # the judge's still strip: four moments at true scale (top), the same at 4x (bottom)
        A = [v[0] for k, v in sorted(stills.items())]
        B = [v[1] for k, v in sorted(stills.items())]
        sw = sum(x.width for x in B) + 8 * (len(B) - 1)
        sh = A[0].height * 3 + 8 + B[0].height
        strip = Image.new("RGB", (sw, sh), (30, 24, 20))
        x = 0
        for a in A:                                       # true scale; below it the same pixels at 2x, nearest (a pixel view for the judge)
            strip.paste(a, (x, 0))
            x += a.width + 8
        x = 0
        for a in A:
            big = a.resize((a.width * 2, a.height * 2), Image.NEAREST)
            strip.paste(big, (x, A[0].height + 4)) if x + big.width <= sw else None
            x += big.width + 8
        x = 0
        for b in B:
            strip.paste(b, (x, A[0].height * 3 + 8))
            x += b.width + 8
        strip.save(OUT / "judge" / f"{name}_stills.png")
        stats[name] = dict(frames=len(ticks), fps=round(jet.TPS / step, 1), geom_ms_mean=round(float(np.mean(gms)), 2),
                           geom_ms_max=round(float(np.max(gms)), 2), raster_ms_mean=round(float(np.mean(rms)), 1),
                           quads_mean=round(float(np.mean(quads)), 1), quads_max=int(np.max(quads)),
                           gif_mb=round(gp.stat().st_size / 1e6, 2))
        print(name, stats[name], flush=True)
    sp = OUT / "work" / "preview_stats.json"
    sp.parent.mkdir(exist_ok=True)
    old = json.loads(sp.read_text()) if sp.exists() else {}
    old.update(stats)
    sp.write_text(json.dumps(old, indent=1) + "\n")


def sheet():
    """One MP4: every case's 4x tile in a grid, 12 s; a shorter loop repeats."""
    names = list(CASES)
    tiles = {n: np.load(TILES / f"{n}.npy") for n in names}
    th, tw = tiles[names[0]].shape[1:3]
    cols = 6
    rows = (len(names) + cols - 1) // cols
    lab = 18
    Wd, H = cols * tw, rows * (th + lab)
    Wd += Wd % 2; H += H % 2
    fps = 30
    n_out = 12 * fps
    out = OUT / "flowworks_fountain_all_cases_sheet.mp4"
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


def bench():
    """Quads and time per frame of the pure function, per algorithm and design, water at full flow (geometry only: the
    part a C# port would run each frame; the raster here is PIL and says nothing about the GPU)."""
    rows = {}
    for alg in ("ribbon", "pieces"):
        for dk in "ABC":
            c = jet.Case(dk, alg=alg)
            q, ms = [], []
            for tk in range(0, 240):
                t0 = time.perf_counter()
                g = jet.geometry(tk, c)
                ms.append((time.perf_counter() - t0) * 1e3)
                q.append(g.quads())
            rows[f"{alg}_{dk}"] = dict(quads_mean=round(float(np.mean(q)), 1), quads_max=int(np.max(q)),
                                       geom_ms_median=round(float(np.median(ms)), 2), geom_ms_max=round(float(np.max(ms)), 2))
            print(alg, dk, rows[f"{alg}_{dk}"], flush=True)
    (OUT / "work").mkdir(parents=True, exist_ok=True)
    (OUT / "work" / "bench.json").write_text(json.dumps(rows, indent=1) + "\n")


if __name__ == "__main__":
    if sys.argv[1:2] == ["gifs"]:
        gifs(sys.argv[2:] or list(CASES))
    elif sys.argv[1:2] == ["sheet"]:
        sheet()
    elif sys.argv[1:2] == ["bench"]:
        bench()
    else:
        print(__doc__)
