#!/usr/bin/env python3
"""Groups 9, 10 and 11.

9  A body fully under tar shows a sign (next-version README, "A body fully under tar or another opaque liquid shows a
   sign"): different from the living sign (a ring of froth and bubbles, RM_VentFroth / RM_VentBubble): a still shape or a
   stain, no froth and no bubbles. Shown on a tar pool beside the living sign for contrast.
10 The swale as a floor tile that soaks water (RIMMANDRAKE_REBUILD_SWALE_AS_SOAKING_FLOOR_NOT_FURNITURE; his words
   2026-11-14: "The Swale should be a floor-tile type that encourages rapid water absorption and transforms nearby terrain
   to fertile soil, not a weird metal slide-looking piece of furniture."): a seamless terrain texture, shown as a line of
   swale cells across vanilla Soil.
11 The rope bridge menu icon: art he kept (Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionDeck_Rope, kept
   2026-10-25); candidates beside it, the kept icon one of the options.

    g9_11.py gen | build | judge | sheets
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import common as C

HERE = Path(__file__).resolve().parent
RAW, OPT = HERE / "g9_11_raw", HERE / "g9_11_options"
VAN = Path("/mnt/d/Luke/dev/RimMandrake/observed/inventory/bundle_textures/ludeon.rimworld.core")
PPC = 128

SIGN = ("A single flat overlay sprite for a RimWorld top-down game, lying on the surface of a pool of black tar, seen from "
        "above, centred, filling the middle half of a square image. Fully transparent background (real alpha channel) "
        "everywhere outside the mark; no ground, no text. Square 1024x1024 image. Still and quiet: no bubbles, no froth, "
        "no splashes. ")
TERR = ("A seamless tileable ground texture for a RimWorld floor tile, seen straight from above, edges wrap perfectly in "
        "every direction, even lighting, no perspective, no objects standing up, no shadows cast. Square 1024x1024 image. ")
ICON = ("A single RimWorld build-menu icon, seen from the RimWorld building camera (about 35 degrees above the ground), "
        "centred, filling most of the square image. Fully transparent background (real alpha channel), no text, no frame. "
        "Square 1024x1024 image. ")
JOBS = {
    "corpse_A_hump": SIGN + C.STYLE + "A long body-shaped hump under the tar surface: the black tar is gently raised over "
                     "a lying shape, a soft glossy highlight along its ridge, a faint dull ring where it settled.",
    "corpse_B_stain": SIGN + C.STYLE + "A dull brownish-grey matte stain on the glossy black tar, roughly the length of a "
                      "lying person, with a thin film of dust and ash over it, its edges soft and irregular.",
    "corpse_C_boot": SIGN + C.STYLE + "Just the tip of a worn leather boot breaking the black tar surface, the tar smooth "
                     "and still around it with a thin glossy rim.",
    "swale_A_mulch_loam": TERR + C.STYLE + "Dark moist loam under a layer of shredded wood mulch and small pebbles, damp "
                          "patches, a few tiny green sprouts.",
    "swale_B_grassy_channel": TERR + C.STYLE + "Soft damp soil covered with short green grass and clover, darker wet "
                              "patches where water soaks in, a few flat stones.",
    "swale_C_gravel_bed": TERR + C.STYLE + "A soaking bed of rounded river gravel and coarse sand over dark wet soil, "
                          "small puddle glints, scattered moss.",
    "ropeicon_A_span": ICON + C.STYLE + "A short rope suspension bridge: weathered wooden planks lashed between two thick "
                       "hemp ropes, sagging gently between two stout wooden posts, one at each end.",
    "ropeicon_B_coil": ICON + C.STYLE + "A coil of thick hemp rope wrapped around a bundle of three weathered wooden planks, "
                       "a wooden stake beside it.",
}


def conform(raw: Path, size: int, fill: float) -> Image.Image:
    im = Image.open(raw).convert("RGBA")
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 12 else 0).getbbox())
    s = fill * size / max(im.size)
    im = im.resize((max(1, round(im.width * s)), max(1, round(im.height * s))), Image.LANCZOS)
    out = Image.new("RGBA", (size, size))
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def tar_pool(w, h):
    """A pool of black tar: near-black with a soft sheen (flat stand-in, not the game's liquid shader)."""
    im = Image.new("RGBA", (w * PPC, h * PPC), (20, 17, 15, 255))
    sheen = Image.new("L", im.size, 0)
    d = ImageDraw.Draw(sheen)
    for i in range(6):
        d.ellipse((i * 90 - 40, 40 + (i % 3) * 110, i * 90 + 220, 90 + (i % 3) * 110), fill=40)
    im.paste((70, 62, 56, 255), (0, 0), sheen.filter(ImageFilter.GaussianBlur(30)))
    return im


def corpse_scene(name):
    """A 4 x 3 tar pool: the living sign (froth ring and two bubbles, the shipped flecks) left, the corpse sign right."""
    img = tar_pool(4, 3)
    mote = C.TEX / "Things/Mote"
    froth = Image.open(mote / "RM_VentFroth.png").convert("RGBA").resize((int(1.15 * PPC),) * 2, Image.LANCZOS)
    bub = Image.open(mote / "RM_VentBubble.png").convert("RGBA").resize((int(0.12 * PPC),) * 2, Image.LANCZOS)
    img.alpha_composite(froth, (int(1.0 * PPC - froth.width / 2), int(1.5 * PPC - froth.height / 2)))
    for x, y in ((0.95, 1.4), (1.1, 1.6)):
        img.alpha_composite(bub, (int(x * PPC), int(y * PPC)))
    sign = conform(RAW / f"{name}.png", int(1.3 * PPC), 0.95)
    img.alpha_composite(sign, (int(2.9 * PPC - sign.width / 2), int(1.5 * PPC - sign.height / 2)))
    return img


def swale_scene(name):
    """6 x 4 cells of vanilla Soil with a line of 6 swale cells across row 2 (1 cell = 1/16 of the 1024 texture, the
    terrain scale used in g3_render)."""
    soil = Image.open(VAN / "Soil.png").convert("RGBA").resize((16 * PPC, 16 * PPC), Image.LANCZOS)
    img = soil.crop((0, 0, 6 * PPC, 4 * PPC))
    tex = Image.open(RAW / f"{name}.png").convert("RGBA").resize((8 * PPC, 8 * PPC), Image.LANCZOS)
    band = tex.crop((0, 0, 6 * PPC, PPC))
    mask = Image.new("L", band.size, 255)
    img.paste(band, (0, 2 * PPC), mask)
    return img


def build():
    OPT.mkdir(exist_ok=True)
    made = {}
    for n in ("corpse_A_hump", "corpse_B_stain", "corpse_C_boot"):
        conform(RAW / f"{n}.png", 256, 0.95).save(OPT / f"{n}_sprite.png")
        corpse_scene(n).save(OPT / f"{n}.png")
        made[n] = "left: the living sign as it ships (froth ring, bubbles); right: this corpse sign, on a tar pool"
    for n in ("swale_A_mulch_loam", "swale_B_grassy_channel", "swale_C_gravel_bed"):
        Image.open(RAW / f"{n}.png").convert("RGBA").resize((1024, 1024), Image.LANCZOS).save(OPT / f"{n}_texture.png")
        swale_scene(n).save(OPT / f"{n}.png")
        made[n] = "a line of six swale cells across vanilla Soil"
    kept = C.TEX / "Things/Building/FlowWorks/SuspensionBridge/RM_SuspensionDeck_Rope.png"
    Image.open(kept).convert("RGBA").save(OPT / "ropeicon_kept.png")
    made["ropeicon_kept"] = "the icon you kept (2026-10-25)"
    for n in ("ropeicon_A_span", "ropeicon_B_coil"):
        conform(RAW / f"{n}.png", 256, 0.92).save(OPT / f"{n}.png")
        made[n] = "a new menu icon, 256 px"
    (OPT / "made.json").write_text(json.dumps(made, indent=1) + "\n")
    print(json.dumps(made, indent=1))


def judge_all():
    from concurrent.futures import ThreadPoolExecutor
    import judge as J
    made = json.loads((OPT / "made.json").read_text())
    facts = " Facts: new art for the next FlowWorks version; nothing installed; scenes at 128 px per cell."
    jobs = [
        ("g9_corpse", "the sign over a dead body fully under tar (FlowWorks)",
         "(the Conductor's call 2026-11-27, next-version README) a sign for a hidden corpse that reads different from the "
         "living sign: a still shape or a stain, no froth and no bubbles",
         [(n, made[n], [OPT / f"{n}.png", OPT / f"{n}_sprite.png"], (4, 3)) for n in made if n.startswith("corpse")],
         "Each scene: a 4 x 3 cell tar pool (flat stand-in, not the game's shader); left, the LIVING sign as it ships; "
         "right, the candidate corpse sign, about 1.3 cells.", 128),
        ("g10_swale", "RM_Swale as a floor tile (TerrainDef) that soaks water and makes nearby ground fertile",
         "The Swale should be a floor-tile type that encourages rapid water absorption and transforms nearby terrain to "
         "fertile soil, not a weird metal slide-looking piece of furniture.",
         [(n, made[n], [OPT / f"{n}.png", OPT / f"{n}_texture.png"], (6, 4)) for n in made if n.startswith("swale")],
         "Each scene: 6 x 4 cells of vanilla Soil with a line of six swale cells across it; the raw 1024 px texture is "
         "attached too (it must tile seamlessly).", 128),
        ("g11_ropeicon", "the build-menu icon of the FlowWorks rope suspension bridge (RM_SuspensionDeck_Rope)",
         "(the icon is art the owner kept, 2026-10-25; candidates are offered beside it, the kept icon stays an option)",
         [(n, made[n], [OPT / f"{n}.png"]) for n in made if n.startswith("ropeicon_") and n != "ropeicon_kept"],
         "Each candidate is a 256 px icon; a menu draws it at about 64 px. The kept icon is attached as a reference.",
         256),
    ]

    def one(j):
        g, subj, own, cands, extra, ppc = j
        refs = [("the icon he kept", OPT / "ropeicon_kept.png")] if g == "g11_ropeicon" else []
        return J.judge(g, subj, own, cands, refs, extra + facts, ppc=ppc)
    with ThreadPoolExecutor(3) as ex:
        list(ex.map(one, jobs))


def sheets():
    OPTS = [["A", "use option A"], ["B", "use option B"], ["C", "use option C"],
            ["ship", "keep what ships now"], ["redraw", "none of these: redraw it (say what in the note)"]]
    made = json.loads((OPT / "made.json").read_text())
    rc = C.make_sheet(
        "flowworks_corpse_under_tar_sign", "FlowWorks: the sign over a body under tar",
        "<p>A living pawn fully under tar shows a ring of froth and bubbles; a dead body shows nothing, so the player "
        "cannot find it (next-version README). Options for a corpse sign that reads different: a still shape or a stain, "
        "no froth, no bubbles. Each picture: the living sign as it ships (left) and the corpse sign (right) on a tar pool, "
        "a vanilla human beside it for scale. A judge that did not draw them (GPT) checked each one. Nothing is installed "
        "until you pick.</p>",
        {"RM_Filth_Tar": dict(refs=[(OPT / f"{n}.png", (4, 3), "4 x 3 cell tar pool, flat stand-in") for n in made
                                    if n.startswith("corpse") and n != "corpse_C_boot"], prefill="B",
                              why="judge pick: the body-shaped stain reads as a corpse at play zoom",
                              context="The corpse sign. A: a body-shaped hump under the tar. B: a dull ash-dusted stain. "
                                      "(C, a boot tip breaking the surface, was refused by the judge: it shows the body instead of a sign over a hidden "
                                      "one.) The installed columns are the tar filth.")},
        "A, B or C is the corpse sign, named by the letter in the file names.", OPTS)
    rc = rc or C.make_sheet(
        "flowworks_swale_floor", "FlowWorks: the swale as a soaking floor",
        "<p>Your words, 2026-11-14: <i>\"The Swale should be a floor-tile type that encourages rapid water absorption and "
        "transforms nearby terrain to fertile soil, not a weird metal slide-looking piece of furniture.\"</i> Three floor "
        "textures, each laid as a line of six cells across vanilla soil. A judge that did not draw them (GPT) checked "
        "each one. Nothing is installed until you pick; the installed columns are today's metal swale.</p>",
        {"RM_Swale": dict(refs=[(OPT / f"{n}.png", (6, 4), "6 x 4 cells of vanilla Soil, a line of six swale cells")
                                for n in made if n.startswith("swale")], prefill="A",
                          why="judge pick: damp mulch and loam suggest soaking and enrichment, and read as floor",
                          context="The swale floor. A: mulch over dark moist loam. B: a grassy damp channel. C: a "
                                  "gravel soaking bed over wet soil.")},
        "A, B or C is the floor texture, named by the letter in the file names.", OPTS)
    rc = rc or C.make_sheet(
        "flowworks_rope_bridge_icon", "FlowWorks: the rope bridge menu icon",
        "<p>The rope bridge's build-menu icon is art you kept (2026-10-25): it is offered first, as 'keep what ships now'. "
        "A new candidate sits beside it (a second was refused by the judge). A judge that did not draw them (GPT) checked each one. Nothing is installed "
        "until you pick.</p>",
        {"RM_SuspensionDeck_Rope": dict(refs=[(OPT / f"{n}.png", (1, 1), "a 256 px menu icon (UI: no world size)")
                                              for n in ("ropeicon_kept", "ropeicon_A_span")],
                                        prefill="ship", why="the icon you kept stays unless you pick a new one",
                                        context="The rope bridge menu icon. ropeicon_kept: the one you kept. A: a short "
                                                "rope span between two posts. (B, a rope coil round planks, was refused "
                                                "by the judge: a loose stake, and it reads as supplies.)")},
        "A or B is a new icon; 'keep what ships now' keeps the icon you kept.", OPTS)
    return rc


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "gen":
        C.codex_many(JOBS, RAW, sys.argv[2:] or None, workers=8)
    elif cmd == "build":
        build()
    elif cmd == "judge":
        judge_all()
    elif cmd == "sheets":
        sys.exit(sheets())
    else:
        print(__doc__)
