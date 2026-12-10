"""Redraw driver for RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES.
  nsw.py gen <name> [--facing north] [--extra "..."] [--round r1]      Codex edit from [opposite view, east]
  nsw.py fit <name> [--raw PATH] [--facing north]                     fit to the opposite view's height+feet, lint
Rows: the gate json (ROWS). <name> = last part of texPath. Candidates land in the clone's Transient/nsw_free_candidates/<texPath>_<facing>.png"""
import argparse, json, subprocess, sys, time, os
from pathlib import Path
from PIL import Image
REPO = Path(os.environ.get("REPO", "/home/mandrake/rm/runs/clones/RIMMANDRAKE_REDRAW_NARROW_BACK_VIEWS_OF_UNKEPT_CREATURES.det"))
sys.path[:0] = [str(REPO / "src/RimMandrake/Utils/art"), str(REPO / "src/RimMandrake/Utils")]
import facing_scale_lint as L
ROWS = Path(os.environ.get("ROWS", "/mnt/d/ClaudeWork/scratch/nsw/free_gate_before.json"))
WORK = Path(os.environ.get("WORK", "/mnt/d/ClaudeWork/scratch/nsw/r1210/work"))
CODEX = "/home/mandrake/dev/MandrakeWorkflows/skills/generating-images/scripts/codex_image.py"
BASE = """Image 1 is the {oview} view of a creature sprite for the game RimWorld. Image 2 is the same creature's SIDE view (profile).
Draw the {view} of exactly this creature, as the {back} of the same pose as image 1: the same low camera height and angle as image 1, never a top-down view of its back. The creature is about as tall as in image 1 and as wide as in image 1: a body seen from {side} is as wide as seen from {oside}. {noface}{extra}
STYLE: the same species, anatomy, proportions, palette, colour pattern, materials, line weight and painterly rendering as images 1 and 2; it must read as the same individual turned around.
One creature, centred, whole body visible. Fully transparent background, no ground, no shadow, no text, no border."""

def rows():
    return {r["texPath"].split("/")[-1]: r for r in json.load(open(ROWS))}

def cand_path(row, facing):
    return REPO / "Transient/nsw_free_candidates" / (row["texPath"] + f"_{facing}.png")

def gen(a):
    row = rows()[a.name]; f = row["files"]; other = "south" if a.facing == "north" else "north"
    p = BASE.format(oview="FRONT" if other == "south" else "REAR", view="REAR view (seen from directly behind)" if a.facing == "north" else "FRONT view (seen from directly in front)",
                    back="back" if a.facing == "north" else "front", side="behind" if a.facing == "north" else "the front",
                    oside="the front" if a.facing == "north" else "behind",
                    noface="Show no face: we see the back of the head." if a.facing == "north" else "Show its face.",
                    extra=(" " + a.extra) if a.extra else "")
    d = WORK / a.name / a.round; d.mkdir(parents=True, exist_ok=True)
    raw = d / f"raw_{a.facing}.png"
    t0 = time.time()
    r = subprocess.run([sys.executable, CODEX, "edit", "--out", str(raw), "--prompt", p, "--image", f[other], "--image", f["east"],
                        "--job-name", f"Art: {a.name} {a.facing} rear redraw"], capture_output=True, text=True)
    (d / "gen.json").write_text(json.dumps({"prompt": p, "rc": r.returncode, "s": round(time.time() - t0), "err": r.stderr[-800:]}, indent=1))
    print(a.name, "rc", r.returncode, round(time.time() - t0), "s", raw if raw.exists() else "NO RAW", r.stderr[-300:] if r.returncode else "")
    return r.returncode

def place(src, row, facing, scale):
    """src cropped silhouette; height = opposite view's height * scale; bottom on opposite view's bottom; centred at its cx."""
    other = "south" if facing == "north" else "north"
    o = row["silhouette"][other]; old = Image.open(row["files"][facing]); W, H = old.size
    th = max(1, round(o["h"] * H * scale)); tw = max(1, round(src.width * th / src.height))
    if tw > W - 2 or th > H - 2: return None
    small = src.convert("RGBa").resize((tw, th), Image.LANCZOS).convert("RGBA")
    bottom = round(o["bottom"] * H)  # silhouette bottom as fraction
    cx = o["cx"] if abs(o["cx"] - 0.5) > L.CENTRE_KEEP else 0.5
    x = max(1, min(W - tw - 1, round(cx * W - tw / 2))); y = bottom - th
    if y < 1: return None
    c = Image.new("RGBA", (W, H), (0, 0, 0, 0)); c.alpha_composite(small, (x, y))
    c.putalpha(c.getchannel("A").point(lambda v: 0 if v < 8 else v))
    return c

def fit(a):
    row = rows()[a.name]; d = WORK / a.name
    raw = Path(a.raw) if a.raw else sorted(d.glob(f"*/raw_{a.facing}.png"), key=lambda p: p.stat().st_mtime)[-1]
    src = Image.open(raw).convert("RGBA"); s = L.silhouette(src)
    a16 = src.getchannel("A").point(lambda v: 255 if v >= 16 else 0); bb = a16.getbbox()
    src = src.crop(bb)
    out = cand_path(row, a.facing); out.parent.mkdir(parents=True, exist_ok=True)
    res = []
    for sc in [x / 100 for x in range(100, 79, -2)] + [x / 100 for x in range(102, 121, 2)]:
        c = place(src, row, a.facing, sc)
        if c is None: continue
        tmp = d / f"try_{a.facing}_{sc:.2f}.png"; c.save(tmp)
        files = dict(row["files"]); files[a.facing] = str(tmp)
        t = L.truth(files, row["view"], None if row["plan"] in (None, "UNCLASSIFIED") else row["plan"], texpath=row["texPath"])
        res.append((sc, t["verdict"], t["flags"], t.get("ratios", {}).get("nsw")))
        print(f"  scale {sc:.2f}: {t['verdict']} nsw={t.get('ratios',{}).get('nsw')} {[(x['facing'],x['key'],round(x['value'],3)) for x in t['flags']]}")
        if t["verdict"] == "ok":
            c.save(out); print("PASS ->", out, "raw", raw); (d / "fit.json").write_text(json.dumps({"raw": str(raw), "scale": sc, "truth": t}, indent=1)); return 0
    print("NO SCALE PASSES", raw); return 1

ap = argparse.ArgumentParser(); ap.add_argument("cmd"); ap.add_argument("name"); ap.add_argument("--facing", default="north")
ap.add_argument("--extra", default=""); ap.add_argument("--round", default="r1"); ap.add_argument("--raw")
a = ap.parse_args(); sys.exit({"gen": gen, "fit": fit}[a.cmd](a))
