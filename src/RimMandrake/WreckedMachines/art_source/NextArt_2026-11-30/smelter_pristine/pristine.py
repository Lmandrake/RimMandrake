#!/usr/bin/env python3
"""The Pristine automated smelter of Wrecked Machines, redrawn from the Vanilla Expanded smelter: three candidate looks.

Item RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE. The owner, about 9:23 PM PST 2026-11-30: "The Smelter
art should be redone as well, based on the pristine Smelter. I'd like to see what our modern graphics pipeline can do for
it instead of my old CODEX based experiments. Base it on the pristine VFE Smelter for inspiration (and it needs better art
on top of it... so I guess the order of operations would be to regenerate the VFE smelter at the very top pristine, THEN
go back and generate the others like we did for the refinery)."

The source: VFEFactory_AutomatedSmelter of Vanilla Furniture Expanded - Factory (workshop 3686924415), Graphic_Multi,
drawSize (4,5) on a 3 x 4 footprint; its textures are 512 x 640 (south, north) and 640 x 512 (east, west).
Each picture here is one Codex $imagegen edit. Image 1 is the VFE picture of the same facing at 2x: it holds the camera,
the footprint and the place of every part. For east, north and west, image 2 is the candidate's own accepted south: it
holds the look. Nothing here writes the mod's Textures tree, a def or C#: his pick decides.

    pristine.py prompt <A|B|C> <view>        print the prompt of one picture
    pristine.py draw <A|B|C>_<view> ...      draw raw pictures (one Codex edit each; skips one that exists)
    pristine.py accept <A|B|C>_<view> [raw]  fit a raw picture onto the VFE silhouette -> pictures/Smelter_Pristine<X>_<view>.png
    pristine.py sheets                       the judge's contact sheets (large, play zoom) -> judge/sheets/
    pristine.py judge <round>                the blind art judge: every candidate once, its pick -> judge/verdict_r<round>.json
    pristine.py pick <out.png> [A B C]       the owner's pick image (the candidates named are the ones shown)
"""
from __future__ import annotations

import json
import os
import secrets
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[5]
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils"))
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art_eval"))
sys.path.insert(0, str(REPO / "src/RimMandrake/Utils/art"))

VFE = Path("/mnt/c/Program Files (x86)/Steam/steamapps/workshop/content/294100/3686924415/Textures/Things/Building/"
           "Factories/AutomatedSmelter")
OLD = REPO / "src/RimMandrake/WreckedMachines/Textures/WreckedMachines/Factories/AutomatedSmelter"
STORE = Path("/mnt/d/ClaudeWork/rimmandrake/art/smelter_pristine_2026-11-30")   # agent storage: raw outputs, inputs
RAW, INP = STORE / "raw", STORE / "inputs"
FIN, JUDGE, PROMPTS = HERE / "pictures", HERE / "judge", HERE / "prompts"
VIEWS = ["south", "east", "north", "west"]
K = 2                                   # masters at 2x the VFE canvas: 256 px a cell (drawSize 4 x 5 -> 1024 x 1280)
GROUND = (96, 84, 66)

# ---------------------------------------------------------------------------------------------------------------------
# The prompts

STYLE = ("Painterly-realistic RimWorld building art, better painted than image 1: a few bold readable shapes; value and "
         "colour contrast carry the silhouette; soft overhead-front light; NO drawn black outline or keyline anywhere "
         "(image 1 has thick black outlines: drop them). Crisp hard-surface detail: panel seams, bolts, vents, hinges and "
         "cable runs, each panel its own clear shape with a clear seam round it, so that every part reads as its own part. "
         "Factory-new and perfect: clean, no rust, no dirt, no wear, no damage. Transparent background: only the machine, "
         "no ground, no cast shadow on the ground, no text, no frame, no border. Draw no smoke, no steam, no flame and no "
         "sparks; steady lamps, LEDs and the glowing heat ring may be lit.")

CAMERA = ("Keep image 1's camera exactly: the RimWorld building camera, looking down from the front and above, so the "
          "deck and conveyors are seen from above and the dome shows its top and its front face. The camera does NOT turn "
          "with the machine: the dome, its drum and its glowing ring are drawn the same way in every facing, lit from the "
          "top front, the dome's front face toward the BOTTOM of the picture.")

PARTS = {
    "south": ("This is its SOUTH facing (its front toward the bottom of the picture). Keep every part in its place and "
              "at its size: the THREE input conveyor bays side by side along the BOTTOM edge, each one cell wide, each "
              "with a small amber arrow lamp pointing UP into the machine; the ONE output conveyor bay at the TOP edge in "
              "the middle, standing out a little above the top edge, with a green arrow lamp pointing UP, out of the "
              "machine; a bank of three upright rounded magnet-coil housings in each TOP corner, left and right of the "
              "output; in the middle the big round furnace dome on its round drum, standing on an octagonal heat plate, "
              "with the ring of glowing orange segments round the dome's lower edge and the small triangular cap block "
              "with a short stub on the dome's top; the steel deck and frame round all of it."),
    "east": ("This is its EAST facing: the machine is turned so its front faces RIGHT. Keep every part in its place and at "
             "its size: the THREE input conveyor bays stacked down the RIGHT edge, each with a small amber arrow lamp "
             "pointing LEFT into the machine; the ONE output conveyor bay on the LEFT edge in the middle, standing out a "
             "little past the left edge, with a green arrow lamp pointing LEFT, out of the machine; a bank of three "
             "lying magnet-coil housings in the top-left corner and another in the bottom-left corner, above and below "
             "the output; in the middle the big round furnace dome on its round drum on its octagonal heat plate, with "
             "its ring of glowing orange segments and the triangular cap block on top; the steel deck and frame round "
             "all of it."),
    "north": ("This is its NORTH facing: the machine is turned so its front faces UP, away from the camera. Keep every "
              "part in its place and at its size: the THREE input conveyor bays side by side along the TOP edge, each "
              "with a small amber arrow lamp pointing DOWN into the machine; the ONE output conveyor bay at the BOTTOM "
              "edge in the middle, standing out a little below the bottom edge, with a green arrow lamp pointing DOWN, "
              "out of the machine; a bank of three upright rounded magnet-coil housings in each BOTTOM corner, left and "
              "right of the output; in the middle the big round furnace dome on its round drum on its octagonal heat "
              "plate, with its ring of glowing orange segments and the triangular cap block on top; the steel deck and "
              "frame round all of it."),
    "west": ("This is its WEST facing: the machine is turned so its front faces LEFT. Keep every part in its place and at "
             "its size: the THREE input conveyor bays stacked down the LEFT edge, each with a small amber arrow lamp "
             "pointing RIGHT into the machine; the ONE output conveyor bay on the RIGHT edge in the middle, standing out "
             "a little past the right edge, with a green arrow lamp pointing RIGHT, out of the machine; a bank of three "
             "lying magnet-coil housings in the top-right corner and another in the bottom-right corner, above and "
             "below the output; in the middle the big round furnace dome on its round drum on its octagonal heat plate, "
             "with its ring of glowing orange segments and the triangular cap block on top; the steel deck and frame "
             "round all of it."),
}

LOOKS = {
    "A": ("Factory steel",
          "The finish: an industrial factory machine at its very best. Warm mid-grey painted steel plates with brushed "
          "steel edges, a dark gunmetal frame and deck, black-and-yellow hazard stripes on the lips of the conveyor "
          "bays, black rubber belts over steel rollers in the bays, copper windings showing through slots in the "
          "magnet-coil housings, the dome in heat-tinted brushed steel with a ring of heavy flange bolts round its drum, "
          "the heat ring glowing orange through a slotted steel guard, a small green status lamp on the deck."),
    "B": ("Spacer ceramic",
          "The finish: a spacer machine of science fiction. Seamless white and pale-grey ceramic composite shells with "
          "fine panel lines, dark graphite trim and frame, brushed titanium details, thin glowing cyan LED light strips "
          "set into the shells (a line along each conveyor bay's lip, a band round the top of each magnet-coil housing, "
          "a line along the deck's edge), small green and amber status lights, a small dark glass readout panel with a "
          "steady cyan glow on the deck, the dome in pale ceramic with a graphite cap block. The dome's ring of heat "
          "segments still glows warm orange, the one warm light, so it still reads at a glance as a furnace."),
    "C": ("Graphite and copper",
          "The finish: a high-end machine between industrial and spacer. Dark graphite and gunmetal armoured panels with "
          "crisp bevelled edges, polished copper magnet coils seen through smoked-glass windows in the coil housings, "
          "a dome of dark brushed titanium with a polished rim and a ring of fine bolts, the heat ring glowing "
          "amber-orange, thin cyan LED status lines along the lips of the conveyor bays and the deck's edge, a small "
          "lit readout on the deck, dark rubber belts in the bays."),
}

LOOK_FROM_SOUTH = ("Image 2 is this SAME machine already drawn in its south facing, in exactly the finish wanted: copy "
                   "its materials, colours, lights and the look of each part exactly onto the same part here (the same "
                   "dome, the same coil housings, the same conveyor bays and arrow lamps, the same deck). Do NOT copy "
                   "image 2's layout: the layout and the camera are image 1's.")


def prompt(cand: str, view: str) -> str:
    name, look = LOOKS[cand]
    lead = ("Image 1 is the automated smelter of a RimWorld factory mod. Redraw this SAME machine as a new, far better "
            "painted RimWorld building sprite. Change only the drawing and the finish; keep image 1's outline shape, "
            "its size on the canvas and the place of every part exactly.")
    parts = [lead, PARTS[view], CAMERA, look]
    if view != "south":
        parts.append(LOOK_FROM_SOUTH)
    parts.append(STYLE)
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------------------------------------------------
# Inputs, the draw and the fit

def vfe(view: str) -> Image.Image:
    return Image.open(VFE / f"AutomatedSmelter_{view}.png").convert("RGBA")


def canvas(view: str) -> tuple[int, int]:
    w, h = vfe(view).size
    return w * K, h * K


def vfe2x(view: str) -> Path:
    INP.mkdir(parents=True, exist_ok=True)
    p = INP / f"vfe_{view}_2x.png"
    if not p.exists():
        im = vfe(view)
        im.resize((im.width * K, im.height * K), Image.LANCZOS).save(p)
    return p


def final(cand: str, view: str) -> Path:
    return FIN / f"Smelter_Pristine{cand}_{view}.png"


def inputs(cand: str, view: str) -> list[Path]:
    imgs = [vfe2x(view)]
    if view != "south":
        imgs.append(final(cand, "south"))
    return imgs


def codex_one(out: Path, text: str, images: list[Path], *, job_name: str | None = None) -> int:
    import art_job_name
    import image_skills
    script = image_skills.require(image_skills.CODEX_IMAGE)
    out.parent.mkdir(parents=True, exist_ok=True)
    name = job_name or art_job_name.from_out_path(
        out, ticket="RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE"
    )
    art_job_name.write_item_txt(out.parent, name)
    cmd = [sys.executable, str(script), "edit", "--out", str(out), "--prompt", text, "--job-name", name, "--force"]
    for im in images:
        cmd += ["--image", str(im)]
    env = dict(os.environ)
    env["RM_ART_JOB_NAME"] = name
    with open(out.with_suffix(".log"), "w") as fh:
        return subprocess.call(cmd, stdout=fh, stderr=subprocess.STDOUT, env=env)


def draw(key: str) -> int:
    """key = <A|B|C>_<view>[_tag]"""
    import art_job_name
    cand, view, *tag = key.split("_")
    out = RAW / f"{key}.png"
    if out.exists():
        return 0
    imgs = inputs(cand, view)
    for i in imgs:
        if not i.is_file():
            raise SystemExit(f"{key}: input missing: {i}")
    text = prompt(cand, view)
    PROMPTS.mkdir(exist_ok=True)
    (PROMPTS / f"{key}.prompt.txt").write_text(text + "\n\nimages: " + ", ".join(str(i) for i in imgs) + "\n")
    job_name = art_job_name.art_job_name(
        "smelter, pristine", size_or_view=view,
        ticket="RIMMANDRAKE_REDRAW_SMELTER_PRISTINE_FROM_VFE_MODERN_PIPELINE",
    )
    return codex_one(out, text, imgs, job_name=job_name)


def solid_box(a: np.ndarray, thr: int = 128) -> tuple[int, int, int, int]:
    ys, xs = np.nonzero(a > thr)
    return int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1


def fit(raw: Path, view: str) -> tuple[Image.Image, dict]:
    """Lay the edit's machine onto the VFE silhouette (2x): one uniform scale and a shift, chosen by alpha IoU. The edit
    may come back on any canvas size; only its machine is used."""
    W, H = canvas(view)
    ref = np.asarray(vfe(view).resize((W, H), Image.LANCZOS))[..., 3] > 128
    im = Image.open(raw).convert("RGBA")
    a = np.asarray(im)[..., 3]
    if (a < 250).mean() < 0.02:
        raise SystemExit(f"{raw}: no transparent background (alpha is solid)")
    x0, y0, x1, y1 = solid_box(a, 24)
    sub = im.crop((x0, y0, x1, y1))
    rx0, ry0, rx1, ry1 = solid_box(ref.astype(np.uint8) * 255)
    k0 = ((rx1 - rx0) / sub.width + (ry1 - ry0) / sub.height) / 2
    best = None
    for k in np.arange(k0 * 0.94, k0 * 1.0601, k0 * 0.005):
        w, h = max(1, round(sub.width * k)), max(1, round(sub.height * k))
        sc = sub.resize((w, h), Image.LANCZOS)
        cx, cy = (rx0 + rx1) / 2 - w / 2, (ry0 + ry1) / 2 - h / 2
        for dx in (-6, -3, 0, 3, 6):
            for dy in (-6, -3, 0, 3, 6):
                c = Image.new("RGBA", (W, H))
                c.paste(sc, (round(cx + dx), round(cy + dy)))
                m = np.asarray(c)[..., 3] > 128
                iou = float((m & ref).sum() / max(1, (m | ref).sum()))
                if best is None or iou > best[0]:
                    best = (iou, float(k), c, (round(cx + dx), round(cy + dy)))
    iou, k, c, off = best
    arr = np.asarray(c).copy()
    haze = int(((arr[..., 3] > 0) & (arr[..., 3] < 16)).sum())
    arr[arr[..., 3] < 16] = 0                     # the alpha haze trim (tar refinery nit): pixels at alpha 1..15 go
    return Image.fromarray(arr), {"raw": raw.name, "raw_size": list(im.size), "scale": round(k, 4), "offset": list(off),
                                  "iou_vs_vfe": round(iou, 3), "haze_px_trimmed": haze, "canvas": [W, H]}


def accept(key: str, raw: str | None = None) -> dict:
    cand, view = key.split("_")[:2]
    FIN.mkdir(exist_ok=True)
    src = RAW / f"{raw or key}.png"
    im, rec = fit(src, view)
    im.save(final(cand, view))
    p = HERE / "accepted.json"
    d = json.loads(p.read_text()) if p.exists() else {}
    d[f"{cand}_{view}"] = rec
    p.write_text(json.dumps(d, indent=1, sort_keys=True) + "\n")
    return rec


# ---------------------------------------------------------------------------------------------------------------------
# Sheets for the judge and the pick image

def font(sz: int, bold: bool = False):
    for f in (["DejaVuSans-Bold.ttf"] if bold else ["DejaVuSans.ttf"]):
        try:
            return ImageFont.truetype(f"/usr/share/fonts/truetype/dejavu/{f}", sz)
        except OSError:
            pass
    return ImageFont.load_default()


def on_ground(im: Image.Image) -> Image.Image:
    bg = Image.new("RGBA", im.size, GROUND + (255,))
    bg.alpha_composite(im)
    return bg


def at_ppc(im: Image.Image, view: str, ppc: int) -> Image.Image:
    """A texture at `ppc` px a cell: the full canvas maps onto the draw quad (4 x 5 cells, or 5 x 4 for east/west)."""
    cw, ch = (4, 5) if view in ("south", "north") else (5, 4)
    return im.resize((cw * ppc, ch * ppc), Image.LANCZOS)


def row_of(pics: list[tuple[str, Image.Image]], ppc: int, gap: int = 24, lab: int = 30) -> Image.Image:
    tiles = [(t, on_ground(at_ppc(im, v, ppc))) for (t, im), v in zip(pics, VIEWS)]
    W = sum(i.width for _, i in tiles) + gap * (len(tiles) + 1)
    H = max(i.height for _, i in tiles) + lab + gap
    out = Image.new("RGBA", (W, H), (30, 26, 21, 255))
    d = ImageDraw.Draw(out)
    x = gap
    for t, i in tiles:
        d.text((x, 4), t, font=font(max(12, lab - 8)), fill=(235, 225, 205))
        out.alpha_composite(i, (x, lab))
        x += i.width + gap
    return out


def sheets() -> dict[str, Path]:
    out = JUDGE / "sheets"
    out.mkdir(parents=True, exist_ok=True)
    res = {}
    vf = [(f"{v}", vfe(v)) for v in VIEWS]
    row_of(vf, 128).convert("RGB").save(out / "source_vfe.png")
    res["source"] = out / "source_vfe.png"
    for c in LOOKS:
        if not all(final(c, v).exists() for v in VIEWS):
            continue
        pics = [(v, Image.open(final(c, v)).convert("RGBA")) for v in VIEWS]
        row_of(pics, 160).convert("RGB").save(out / f"cand_{c}_large.png")
        row_of(pics, 32, gap=12, lab=18).convert("RGB").save(out / f"cand_{c}_play32.png")
        res[c] = out / f"cand_{c}_large.png"
    return res


# ---------------------------------------------------------------------------------------------------------------------
# The blind judge (Opus, through the art evaluation pipeline's own call)

def last_json(text: str) -> dict | None:
    s = text.rfind("```json")
    if s >= 0:
        e = text.find("```", s + 7)
        try:
            return json.loads(text[s + 7:e])
        except Exception:
            pass
    for i in range(len(text) - 1, -1, -1):
        if text[i] == "{":
            depth = 0
            for j in range(i, len(text)):
                depth += {"{": 1, "}": -1}.get(text[j], 0)
                if depth == 0:
                    try:
                        v = json.loads(text[i:j + 1])
                        if isinstance(v, dict) and "candidates" in v:
                            return v
                    except Exception:
                        pass
                    break
    return None


def judge(rnd: str, only: list[str] | None = None) -> dict:
    import runner
    sh = sheets()
    cands = [c for c in LOOKS if c in sh and (not only or c in only)]
    cwd = Path("/mnt/d/ClaudeWork/rimmandrake/blind_smelter_pristine") / f"r{rnd}_{secrets.token_hex(3)}"
    cwd.mkdir(parents=True)
    files = {"source": cwd / "source_vfe.png"}
    Image.open(sh["source"]).save(files["source"])
    for c in cands:
        for kind in ("large", "play32"):
            p = cwd / f"cand_{c}_{kind}.png"
            Image.open(JUDGE / "sheets" / f"cand_{c}_{kind}.png").save(p)
            files[f"{c}_{kind}"] = p
    brief = (REPO / "design/RimMandrake/art_judge_brief.md").read_text()
    lines = "\n".join(f"- Candidate {c}: {cwd / f'cand_{c}_large.png'} (160 px a cell) and "
                      f"{cwd / f'cand_{c}_play32.png'} (32 px a cell, the game's normal play zoom)" for c in cands)
    q = f"""You are a fresh art judge for a RimWorld mod. You drew none of these pictures. Your written constraints are
the art judge brief, quoted in full at the end. This subject is a building; it has no canon entry (it is not a Star Wars
subject), and the owner has kept no picture of it, so A and E3 do not apply.

The subject: the PRISTINE level of the "automated smelter" of the Wrecked Machines mod: a machine in perfect factory
condition. Footprint 3 x 4 cells, drawSize 4 x 5 (5 x 4 in east and west), Graphic_Multi with four facings. Later runs will
damage this picture into Wrecked, Kludged and Refurbished levels, so its parts, seams and panels must read clearly.

The source it was drawn from (the donor; E1: donor art is never kept, so it is shown only as the layout to follow): the
smelter of the Vanilla Furniture Expanded - Factory mod, four facings: {files['source']}. Its parts: three input conveyor
bays along the machine's FRONT edge (amber arrow lamps pointing into the machine), one output conveyor bay at the BACK edge
in the middle (green arrow lamp pointing out), a bank of magnet-coil housings in each back corner, the furnace dome with its
glowing heat ring and triangular cap in the middle, a steel deck and frame. Facings follow RimWorld rotation: south =
front toward the bottom of the picture; east = front toward the RIGHT; north = front toward the TOP; west = front toward
the LEFT. The camera does not turn: the dome is lit and drawn the same way in every facing. The owner wants the same machine
as the source, the same footprint, the same parts in the same places, better drawn than the source, in the look of RimWorld.

The candidates (each a whole set of four facings: south, east, north, west, left to right, on plain ground):
{lines}

For EACH candidate:
1. Apply the brief's checklist to each facing (B style, C facings, D size and alpha). Give each facing KEEP, REDO or
   UNSURE. Every REDO quotes the violated brief line and says what you SAW. A wish no line states goes in "proposals".
   Polish is not a REDO.
2. The turning check: is each part where the turn puts it, in every facing (inputs on the front edge, output on the back
   edge, coil banks in the back corners, dome in the middle)? Name every disagreement. Are the four facings ONE machine
   (same parts, same finish, same size)? YES, NO or PARTLY.
3. Is it better drawn than the source? yes or no, with one line why.
4. Does it read as a Pristine, factory-new machine whose panels, seams and parts are clear enough for a later artist to
   damage single parts? yes or no.
Then name your PICK among the candidates that pass (all four facings KEEP and turning SENSIBLE or MOSTLY with no flaw),
with its reason in one or two sentences. If none passes, pick "none".

Read every picture with the Read tool before you answer. Look once; do not look again.

Answer with ONE JSON object in a ```json block and nothing else after it:
{{"candidates": {{"A": {{"facings": {{"south": {{"verdict": "KEEP|REDO|UNSURE", "notes": "", "violated": "", "quote": "",
"seen": "", "redo_brief": ""}}, "east": {{}}, "north": {{}}, "west": {{}}}}, "turning": "SENSIBLE|MOSTLY|NOT_SENSIBLE",
"disagreements": [{{"part": "", "facing": "", "seen": "", "severity": "flaw|polish"}}], "one_machine": "YES|NO|PARTLY",
"better_than_source": "yes|no", "better_why": "", "pristine_and_damageable": "yes|no", "polish": [""]}}}},
"pick": "A|B|C|none", "pick_why": "", "proposals": [""]}}

THE ART JUDGE BRIEF (design/RimMandrake/art_judge_brief.md):
{brief}"""
    (cwd / "question.txt").write_text(q)
    text, meta = runner.call_claude(q, cwd, "opus", timeout=2400)
    (cwd / "reply.txt").write_text(text + "\n\n" + json.dumps(meta, indent=1, default=str) + "\n")
    v = last_json(text) or {"error": "NOT JSON", "reply": text[:3000]}
    v["_seconds"] = meta.get("seconds")
    v["_cwd"] = str(cwd)
    v["_round"] = rnd
    JUDGE.mkdir(exist_ok=True)
    (JUDGE / f"verdict_r{rnd}.json").write_text(json.dumps(v, indent=1) + "\n")
    return v


def passes(c: dict) -> bool:
    f = c.get("facings", {})
    flaw = any(d.get("severity") == "flaw" for d in c.get("disagreements", []))
    return (all(f.get(v, {}).get("verdict") == "KEEP" for v in VIEWS) and c.get("turning") in ("SENSIBLE", "MOSTLY")
            and not flaw and c.get("one_machine") == "YES")


def selftest_passes() -> None:
    """The pass rule of a candidate, red and green: python3 pristine.py selftest."""
    good = {"facings": {v: {"verdict": "KEEP"} for v in VIEWS}, "turning": "MOSTLY", "one_machine": "YES",
            "disagreements": [{"severity": "polish"}]}
    assert passes(good)
    bad = [dict(good, turning="NOT_SENSIBLE"), dict(good, one_machine="PARTLY"),
           dict(good, disagreements=[{"severity": "flaw"}]),
           dict(good, facings={**good["facings"], "east": {"verdict": "REDO"}}),
           dict(good, facings={v: {"verdict": "KEEP"} for v in VIEWS[:3]}),
           dict(good, facings={**good["facings"], "west": {"verdict": "UNSURE"}})]
    for b in bad:
        assert not passes(b), b
    print(f"selftest: PASS (1 passes, {len(bad)} refused)")


# ---------------------------------------------------------------------------------------------------------------------

def crop_machine(im: Image.Image, pad: int = 10) -> Image.Image:
    x0, y0, x1, y1 = solid_box(np.asarray(im)[..., 3], 40)
    return im.crop((max(0, x0 - pad), max(0, y0 - pad), min(im.width, x1 + pad), min(im.height, y1 + pad)))


BG, PANEL, TXT, DIM, GOOD, BAD = (40, 31, 22), (64, 52, 38), (240, 228, 205), (190, 172, 145), (150, 210, 120), \
    (235, 110, 90)


def pick(out: Path, shown: list[str]) -> None:
    import scale_panel as SP
    v = {}
    for p in sorted(JUDGE.glob("verdict_r*.json")):
        v = json.loads(p.read_text())          # the newest round (r1, then r2) speaks for each candidate it names
    W = 2800
    im = Image.new("RGBA", (W, 9000), BG + (255,))
    d = ImageDraw.Draw(im)
    d.text((30, 24), "Wrecked Machines: the automated smelter, PRISTINE, redrawn. Pick one: A, B or C",
           font=font(40, True), fill=TXT)
    d.multiline_text((30, 80), "Each candidate is one whole set of four facings (south, east, north, west), drawn from the "
                     "Vanilla Furniture Expanded - Factory smelter: same footprint, same parts in the same places.\n"
                     "Large rows are 140 px a cell. The strip under each candidate is true scale beside a vanilla human "
                     "(100 px a cell), then the game's normal play zoom (32 px a cell).\nBelow the candidates: the "
                     "VFE smelter (the source) and the most pristine smelter of today (the Repaired level of your old "
                     "Codex experiments), at the same scales.", font=font(24), fill=DIM, spacing=6)
    y = 200
    hum, m, hoff = SP.human_sprite(100)
    jc = v.get("candidates", {})

    def block(title: str, sub: str, pics: list[Image.Image], colour) -> None:
        nonlocal y
        d.text((30, y), title, font=font(36, True), fill=colour)
        y += 50
        if sub:
            d.multiline_text((30, y), sub, font=font(21), fill=DIM, spacing=4)
            y += 30 * (sub.count("\n") + 1) + 6
        x = 30
        big = [on_ground(at_ppc(p, vw, 140)) for p, vw in zip(pics, VIEWS)]
        for b, vw in zip(big, VIEWS):
            d.text((x, y), vw, font=font(24, True), fill=DIM)
            im.alpha_composite(b, (x, y + 32))
            x += b.width + 26
        y += 32 + max(b.height for b in big) + 20
        # true scale beside a human, then 32 px a cell
        base = y + 5 * 100 + 10
        im.alpha_composite(hum, (30, base - hum.height))
        x = 30 + m + 30
        for p, vw in zip(pics, VIEWS):
            t = at_ppc(p, vw, 100)
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 18
        x += 40
        for p, vw in zip(pics, VIEWS):
            t = on_ground(at_ppc(p, vw, 32))
            im.alpha_composite(t, (x, base - t.height))
            x += t.width + 10
        d.text((x - 4 * 150, base + 6), "32 px a cell (play zoom)", font=font(18), fill=DIM)
        d.text((30 + m + 30, base + 6), "true scale, 100 px a cell, beside a vanilla human", font=font(18), fill=DIM)
        y = base + 60

    for c in shown:
        name = LOOKS[c][0]
        j = jc.get(c, {})
        verdicts = ", ".join(f"{vw} {j.get('facings', {}).get(vw, {}).get('verdict', '?')}" for vw in VIEWS)
        sub = (f"Blind judge: {verdicts}; turning {j.get('turning', '?')}; one machine {j.get('one_machine', '?')}; "
               f"better than VFE: {j.get('better_than_source', '?')}")
        if v.get("pick") == c:
            sub += f"\nTHE JUDGE'S PICK: {v.get('pick_why', '')[:230]}"
        block(f"{c}. {name}" + ("   (judge's pick)" if v.get("pick") == c else ""), sub,
              [Image.open(final(c, vw)).convert("RGBA") for vw in VIEWS], GOOD if v.get("pick") == c else TXT)
    block("For comparison: the VFE smelter (the source)", "", [vfe(vw) for vw in VIEWS], DIM)
    block("For comparison: today's most pristine smelter (Repaired, your old Codex experiments)", "",
          [Image.open(OLD / "Repaired" / f"AutomatedSmelter_{vw}.png").convert("RGBA") for vw in VIEWS], DIM)
    im = im.crop((0, 0, W, y))
    out.parent.mkdir(parents=True, exist_ok=True)
    im.convert("RGB").save(out, optimize=True)
    print(out, im.size, out.stat().st_size)


def main(argv: list[str]) -> None:
    cmd = argv[0] if argv else ""
    if cmd == "prompt":
        print(prompt(argv[1], argv[2]))
    elif cmd == "draw":
        with ThreadPoolExecutor(6) as ex:
            for k, rc in zip(argv[1:], ex.map(draw, argv[1:])):
                print(k, "rc", rc, flush=True)
    elif cmd == "accept":
        print(json.dumps(accept(argv[1], argv[2] if len(argv) > 2 else None), indent=1))
    elif cmd == "sheets":
        print(sheets())
    elif cmd == "judge":
        print(json.dumps(judge(argv[1], argv[2:] or None), indent=1))
    elif cmd == "pick":
        pick(Path(argv[1]), argv[2:] or list(LOOKS))
    elif cmd == "selftest":
        selftest_passes()
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
