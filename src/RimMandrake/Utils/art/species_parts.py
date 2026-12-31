#!/usr/bin/env python3
"""species_parts.py — the parts of a Star Wars species that the game draws as a layer of their own, still another author's
outlined picture until now: the horn crowns of Dathomirian men, the Hutt tail, the ridged spine of Falleen and Trandoshans.

    species_parts.py file --round N [PART...] [--fix "text"]     queue the drawings (art queue on Archmagi)
    species_parts.py status|fetch --round N [PART...]
    species_parts.py build [PART=N ...]     cut, fit and lay them out -> DATA/parts/<texture path>.png, and look sheets
    species_parts.py wire [--dry-run]       the defs draw every part whose pictures are installed
    species_parts.py bills --out DIR         the Gungan's talking frames on the canvas of the shipped head, for the Faces mod
    species_parts.py install PART --why "..."     art.py install of a part's built pictures

A horn crown is an EDIT of the finished Dathomirian head with its skin turned magenta (the mannequin of human_heads.py), so it
stands where that head's skull stands; our heads share one skull. The spine is drawn once as a straight strip for each view and
laid along the back of every body type by this program, so five bodies wear one spine. The game tints: spine and tail by the
skin colour, horns by the gene's own bone colour. Everything is greyscale."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import human_heads as HH  # noqa: E402
import species_heads_redraw as SH  # noqa: E402
import vanilla_art as V  # noqa: E402

ITEM = "RIMMANDRAKE_REGENERATE_THE_ART_OF_FACIAL_ANIMATION_AND_THE"
MOD = "StarWarsRaces"
HORN_BASE = ("Dathomirian_Male1", 2)       # the accepted round of the head every horn crown is drawn on
HORN_RULES = ("Only the horns: smooth, matte, slightly weathered bone with a darker ring where each one leaves the skull, broad "
              "simple shapes that still read when the head is thirty pixels high, near-white at the tips. No skin, no hair, no band. ")
HORNS = {
    "horns_crown": "a crown of ten short, blunt, thorn-like horns rooted in the skull: one in the middle of the forehead at the "
                   "hairline, then a ring that runs back over both sides of the crown at even distances, each as long as an eye is wide.",
    "horns_tall": "a crown of eight horns rooted in the skull: two tall, sharp, slightly curved horns on top of the crown, each half as long as "
                  "the face, and a ring of six short blunt ones round them, over the brow and above the ears.",
    "horns_sparse": "six stout, sharp horns rooted in the skull, well apart: two above the brow, two on the sides of the crown and two at "
                    "the back, each as long as an eye is wide, leaning a little backward, one of them with a broken tip.",
}
# Masks come off by surgery, so each is a layer in its own colours. The painted Kel Dor head wears its mask always (his ruling of
# 2026-10-17 keeps no unmasked picture), so it needs none.
MASK_BASE = {"mask_gand_tube": ("Gand_Head", 2), "mask_gand_harness": ("Gand_Head", 2),
             "mask_kaleesh_plain": ("Kaleesh_Head", 4), "mask_kaleesh_split": ("Kaleesh_Head", 4), "mask_kaleesh_eye": ("Kaleesh_Head", 4)}
BONE = ("a mask carved from one piece of old bone, a long wedge-shaped beast's skull that covers the whole face from the crown of the brow to the end of "
        "the muzzle, with two slanted eye holes through which the eyes stay visible, long bone cheek plates at the sides, and the head's own tusks "
        "left free; dull ivory with brown cracks; ")
MASKS = {
    "mask_gand_tube": dict(
        south="a small breathing mask over the mouth only: a round grey metal filter with a grille in the middle, worn edges, and two short ribbed, sand-brown "
              "rubber tubes that run from it along the lower jaw to both sides of the head. The eyes and the brow stay free.",
        east="a small breathing mask over the mouth only: a round grey metal filter at the tip of the mouth and one short ribbed, sand-brown rubber tube that runs "
             "from it back along the lower jaw to behind the head. The eye and the brow stay free.",
        north="the back of the head, with only the tube of a breathing mask that is worn on the far side: two thin ribbed, sand-brown rubber tubes come round "
              "the lower jaw from both sides and join each other low on the back of the skull in one small plain ring no thicker than the tubes. The round "
              "filter with its grille is on the face, out of sight."),
    "mask_gand_harness": dict(
        south="a breathing mask over the mouth only, held by a worn leather harness: a round tarnished brass filter with a grille in the middle, a leather strap "
              "to each side of the head below the eyes, and two ribbed dark tubes along the lower jaw. The eyes and the brow stay free.",
        east="a breathing mask over the mouth only, held by a worn leather harness: a round tarnished brass filter at the tip of the mouth, a leather strap from it back "
             "below the eye, and one ribbed dark tube along the lower jaw to behind the head. The eye and the brow stay free.",
        north="only what is seen from behind of a breathing mask with a leather harness: two worn leather straps from both sides that meet in a brass buckle in the middle of "
              "the back of the head, and below them a small dull metal box with a ribbed dark tube to each side."),
    "mask_kaleesh_plain": {v: s for v, s in (
        ("south", BONE + "unpainted."), ("east", BONE + "unpainted; it ends in front of the ear flap."),
        ("north", "only what is seen from behind of a bone face mask: two dark leather straps from both sides that are knotted in the middle of the back of the head."))},
    "mask_kaleesh_split": {v: s for v, s in (
        ("south", BONE + "one broad stripe of dark red paint runs from the brow through each eye hole down to the jaw."),
        ("east", BONE + "one broad stripe of dark red paint runs from the brow through the eye hole down to the jaw; it ends in front of the ear flap."),
        ("north", "only what is seen from behind of a bone face mask: two red-dyed leather straps from both sides that are knotted in the middle of the back of the head."))},
    "mask_kaleesh_eye": {v: s for v, s in (
        ("south", BONE + "a ring of dark red paint round the eye hole at the right side of the picture and three short red strokes on the brow."),
        ("east", BONE + "a ring of dark red paint round the eye hole and three short red strokes on the brow; it ends in front of the ear flap."),
        ("north", "only what is seen from behind of a bone face mask: two broad, dark, braided cords from both sides that are knotted in the middle of the back of the head."))},
}
MASK_ASK = (
    "Turn the attached head into a flat mannequin that wears a mask. Keep the head at exactly the same place, the same size and the same outline "
    "on the canvas. Repaint every bit of the head itself, its eyes and mouth too, as one perfectly flat, solid, unshaded magenta, #FF00FF. On that flat "
    "magenta head paint only the mask: {text} Paint the mask in its own natural, muted colours, with nothing pink, violet or magenta in it and no magenta reflection. A hand-painted "
    "oil illustration in the manner of RimWorld art: broad matte painted value planes, soft visible brushstrokes, a few big shapes that still read when the head is thirty "
    "pixels high, softly painted edges, no outline, no lit lamp. Everything outside the head and the mask is empty and transparent. ")
PAINT = (" Neutral greyscale only, light skin as near-white and shading as soft mid greys, free of any hue, because the game multiplies the picture "
         "by the skin colour. A hand-painted oil illustration in the manner of RimWorld pawn art: broad matte painted value planes with soft visible "
         "brushstrokes, simplified detail, soft painted edges, no outline. Everything else is empty and transparent.")
DRAWN = {
    "spine_side": "One straight, exactly vertical row of seven overlapping, blunt, horny ridge plates of a reptile's back, seen from the side: "
                  "their roots stand on one straight vertical line at the right, their points lean out to the left and a little down; the plates in the "
                  "middle are the largest, the first and the last the smallest. Only the row of plates, no body; it runs from the top to the bottom of the picture.",
    "spine_back": "One straight, exactly vertical row of seven overlapping, blunt, horny ridge plates of a reptile's spine, seen from directly "
                  "behind: narrow, symmetrical, keeled shields like roof tiles, each over the root of the next one below, a light keel down the middle; the "
                  "plates in the middle are the largest. Only the row of plates, no body; it runs from the top to the bottom of the picture.",
    "tail_side": "The massive tail of a Hutt, a giant slug-like reptile, alone, seen from the side: at the right it is as thick as a "
                 "barrel and is cut off flat where it joins the body, it lies on the ground and tapers to the left to a blunt, slightly upturned tip; "
                 "thick, wrinkled, leathery hide with deep soft folds across it and a paler underside.",
    "tail_back": "The massive tail of a Hutt, a giant slug-like reptile, alone, seen from behind and a little above: at the top it is as "
                 "wide as a barrel and is cut off where it joins the body, it comes down towards the viewer, bends once to the left and tapers to a "
                 "blunt tip at the bottom; thick, wrinkled, leathery hide with deep soft folds across it.",
}
# Anzati wear a human face; the two feeding cords beside the nose are what marks them. Drawn on our own human head, in skin grey.
CORDS = {
    "anzati_cords": dict(
        south="two thick, smooth, fleshy cords, one on each side of the nose: each grows from a small swelling in the cheek close beside the nostril, curls outward and "
              "hangs down past the corner of the mouth to just below the jaw, with a blunt, slightly knobbed tip. The mouth, the eyes and the chin stay free.",
        east="one single thick, smooth, fleshy cord, the near one; the far one is hidden behind the head: it grows from a small swelling in the cheek close beside the nostril, curls backward and hangs down over the cheek to just "
             "below the jaw, with a blunt, slightly knobbed tip. The mouth, the eye and the chin stay free."),
}
CORD_BASE = "human_man_drifter_v1"
# The Gungan's bill opens when it talks (the Faces plan asks for painted steps: its program can only cut a wedge). Each frame is the shipped
# head again with only the bill changed, so the Faces mod can lay the changed patch over the head.
BILLS = {"bill_gungan_man": ("Gungan_MaleNormal", 8), "bill_gungan_woman": ("Gungan_FemaleNormal", 10)}
BILL_FRAMES = {
    "east_half": "the bill is a little open, as in the middle of a spoken word: the lower jaw has dropped by about ten degrees at its hinge under the cheek, and a thin dark gap with a hint of the tongue shows between the two halves",
    "east_open": "the bill is wide open, as in a loud spoken word: the lower jaw has dropped by about thirty degrees at its hinge under the cheek, and the dark inside of the mouth with a thick, pale tongue shows between the two halves",
    "south_open": "the bill is open, as in a loud spoken word: the lower jaw has dropped straight down, and a wide dark opening with a thick, pale tongue shows between the upper and the lower lip",
}
BILL_HEAD = {"bill_gungan_man": "RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/Gungan/Male_Normal", "bill_gungan_woman": "RimMandrakeSW/OR/Things/Pawn/Humanlike/Heads/Gungan/Female_Normal"}
BILL_ASK = ("Change one thing in the attached painted head: {text}. Everything else stays exactly as it is, in the same place, at the same size, in the same brushwork and the same "
            "greys: the skull, the eyes and their lids, the ears, the spots, the upper half of the bill and its nostrils. Neutral greyscale only. Everything outside the head is "
            "empty and transparent. ")
# The gene signs that no part of ours can make; every other sign is cut from a part or a head by species_icons.py.
SIGN = (" One game icon, a single object in the middle of the square canvas that fills most of it, seen plainly from the front, readable at 24 pixels on "
        "a dark panel. A hand-painted oil illustration in the manner of RimWorld art: broad matte painted planes, a few big shapes, light clearly brighter than a dark "
        "grey panel, soft painted edges, no outline, no text, no frame, no glow. Everything else is empty and transparent.")
SIGNS = {
    "sign_ink": "One small, plump, bright orange squid seen from the side, its arms to the left, and behind it to the right one big, dense, rounded cloud of light violet ink that it has just squirted.",
    "sign_primitive": "A stone hand axe: a chipped, pale flint blade bound with leather cord to a short, crooked wooden handle.",
    "sign_harmony": "Two calm human face masks of pale clay, one a little behind the other and turned to each other, joined by three soft curved bands of pale blue between their foreheads.",
    "sign_stomach": "A human stomach as one simple, plump, rosy pink organ, pulled in tight at its middle by a plain brown leather belt with a brass buckle.",
    "sign_predator": "Three long, curved, ivory claws of a beast's paw, side by side, strikingly sharp, with a little dark fur at their roots.",
    "sign_hourglass": "An hourglass of dark brass and thick clear glass with pale golden sand, half run through.",
    "sign_figure": "A small standing figure of a plain person carved from pale wood, whole from head to feet, seen from the front, broad and simple like a game piece, its arms at its sides.",
    "sign_gaunt": "The whole head of a living, starved, bald old man seen from the front, complete from the crown to the chin: deep hollow cheeks, big dark sunken eye sockets, sharp cheekbones, thin pale tan skin drawn tight over the skull.",
    "sign_sideburns": "The whole head of a bald man with warm light brown skin, seen from the front, complete from the crown to the chin: two very thick, bushy, bright rust-orange side whiskers run from the ears down both cheeks to the jaw and stand out at the sides; the chin and the upper lip are clean-shaven.",
    "sign_redeye": "One huge, round, bulging eyeball, deep solid red from edge to edge, with a small dark slit pupil and one soft matte highlight, held by two folds of blue-grey skin above and below it.",
    "sign_yelloweye": "Two huge, round, bright amber-yellow eyes side by side, each with a small round black pupil, looking straight out of the dark opening of a coarse, light sand-brown cloth hood that frames them closely.",
    "item_keldor_mask": "The breathing mask of a Kel Dor lying alone, empty, seen from the front: two round goggles of dull dark metal in short cups, side by side, joined by a "
                        "bridge to a pale bone-coloured, ribbed breathing mask below them that narrows to a blunt chin, with four dark slots one under the other in its middle "
                        "and one short pointed tusk on each side; a worn dark leather strap hangs loose from each goggle.",
}
OR_HORN = "RimMandrakeSW/Parts/Horns/Horns_{}"
SPINE = "RimMandrakeSW/Parts/Spine/Spine_{}"
TAIL = "RimMandrakeSW/Parts/Hutt/Tail"
MASK = "RimMandrakeSW/Parts/Masks/{}"
CORD = "RimMandrakeSW/Parts/Anzati/Cords"
MASK_NAME = {"mask_gand_tube": "Gand_Tube", "mask_gand_harness": "Gand_Harness", "mask_kaleesh_plain": "Kaleesh_Plain", "mask_kaleesh_split": "Kaleesh_Split",
             "mask_kaleesh_eye": "Kaleesh_Eye"}
OLD, OLD_HORN = "RimMandrakeSW/SWX/Pawn/", "RimMandrakeSW/OR/OuterRim/Genes/Headbone/Zabrak"
# the donor's path -> ours; five horn crowns become three, seven bone masks three, three Gand masks two (a repeated line goes)
SWAP = {
    **{f"{OLD_HORN}{i}": OR_HORN.format(n) for i, n in enumerate(("Crown", "Tall", "Sparse", "Crown", "Tall"))},
    **{f"{OLD}BodyAttachments/falleen/ridgedspine_{b}": f"RimMandrakeSW/Parts/Spine/Spine_{b.title()}" for b in ("thin", "female", "male", "hulk", "fat")},
    f"{OLD}BodyAttachments/hutt/bp_fat": TAIL,
    f"{OLD}HeadAttachments/feeorin/chintendril": CORD,
    f"{OLD}HeadAttachments/gand/mask_yuun": MASK.format("Gand_Tube"),
    f"{OLD}HeadAttachments/gand/mask_KotOR2": MASK.format("Gand_Harness"),
    f"{OLD}HeadAttachments/gand/mask_Zuckuss": MASK.format("Gand_Harness"),
    f"{OLD}HeadAttachments/gand/gand_mask_item": MASK.format("Gand_Item"),
    f"{OLD}HeadAttachments/keldor/keldor_mask_item": MASK.format("KelDor_Item"),
    f"{OLD}HeadAttachments/kaleesh/kaleesh_mask_item": MASK.format("Kaleesh_Item"),
    **{f"{OLD}HeadAttachments/kaleesh/mask_{n}": MASK.format(m) for n, m in (
        ("xalek", "Kaleesh_Plain"), ("qymaen", "Kaleesh_Split"), ("ronderu", "Kaleesh_Eye"), ("saes", "Kaleesh_Plain"), ("kaleesh1", "Kaleesh_Eye"),
        ("kaleesh2", "Kaleesh_Split"), ("kaleesh3", "Kaleesh_Plain"))},
    "RimMandrakeSW/SWX/UI/Icons/Ability_InkSpray": "RimMandrakeSW/Parts/Signs/Ink",
}
BONE_RGB = "(232, 218, 190)"
BODIES = ("Male", "Female", "Thin", "Fat", "Hulk")
VIEWS = ("south", "east", "north")
GROUPS = {"horns": tuple(HORNS), "gand": ("mask_gand_tube", "mask_gand_harness"),
          "kaleesh": ("mask_kaleesh_plain", "mask_kaleesh_split", "mask_kaleesh_eye"), "spine": ("spine_side", "spine_back"), "tail": ("tail_side", "tail_back"), "signs": tuple(SIGNS), "anzati": tuple(CORDS), "bills": tuple(BILLS)}


def jobs(part: str, rnd: int) -> list[str]:
    if part in CORDS or part in BILLS:
        return [f"swpart_{part}_v{rnd}_{v}" for v in CORDS.get(part, BILL_FRAMES)]
    return [f"swpart_{part}_v{rnd}_{v}" for v in VIEWS] if part in HORNS or part in MASKS else [f"swpart_{part}_v{rnd}"]


def rows(part: str, rnd: int, fix: str = "") -> list[dict]:
    base = dict(rimflow_item_id=ITEM, canvas_w=512, canvas_h=512, background="transparent", biome_neutral=True, drawsize=1.5, priority=20,
                no_subject="a body part layer of a Star Wars species", style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines.",
                oversize_reason="the shipped species heads are 512 px and this part is drawn beside them")
    tail = f" {fix}" if fix else ""
    if part in HORNS:
        head, hr = HORN_BASE
        return [dict(base, id=j, derive_from=f"sphead_{head}_v{hr}_{v}", prompt=HH.MANNEQUIN.format(
            what="horns", it="the horns", text=HORNS[part], rules=HORN_RULES, tint="horn") + " " + HH.VIEW_TEXT[v] + tail)
            for j, v in zip(jobs(part, rnd), VIEWS)]
    if part in MASKS:
        head, hr = MASK_BASE[part]
        return [dict(base, id=j, derive_from=f"sphead_{head}_v{hr}_{v}", prompt=MASK_ASK.format(text=MASKS[part][v]) + HH.VIEW_TEXT[v] + tail)
                for j, v in zip(jobs(part, rnd), VIEWS)]
    if part in CORDS:
        return [dict(base, id=j, derive_from=f"{CORD_BASE}_{v}", prompt=HH.MANNEQUIN.format(
            what="one cord" if v == "east" else "two cords", it="the cord" if v == "east" else "the cords", text=text, rules="Only the cord, as one thick simple shape. " if v == "east" else "Only the cords, in broad simple shapes.", tint="skin") + " " + HH.VIEW_TEXT[v] + tail)
            for j, (v, text) in zip(jobs(part, rnd), CORDS[part].items())]
    if part in BILLS:
        head, hr = BILLS[part]
        return [dict(base, id=j, derive_from=f"sphead_{head}_v{hr}_{f.split('_')[0]}", prompt=BILL_ASK.format(text=text) + HH.VIEW_TEXT[f.split("_")[0]] + tail)
                for j, (f, text) in zip(jobs(part, rnd), BILL_FRAMES.items())]
    if part in SIGNS:
        return [dict(base, id=jobs(part, rnd)[0], canvas_w=256, canvas_h=256, drawsize=1.0, prompt=SIGNS[part] + SIGN + tail)]
    return [dict(base, id=jobs(part, rnd)[0], prompt=DRAWN[part] + PAINT + tail)]


def data() -> Path:
    d = SH.data().parent / "species_parts"
    (d / "renders").mkdir(parents=True, exist_ok=True)
    return d


def picture(job: str) -> Path:
    """The drawing of a job, or, for a view that this round did not ask for again, the newest one of an earlier round."""
    head, rnd, view = re.fullmatch(r"(.+_v)(\d+)((?:_.+)?)", job).groups()
    tries = [data() / "renders" / f"{head}{r}{view}.png" for r in range(int(rnd), 0, -1)]
    return next((f for f in tries if f.is_file()), tries[0])


def wanted(names) -> list[str]:
    every = [*HORNS, *DRAWN, *MASKS, *SIGNS, *CORDS, *BILLS]
    out = [p for n in (names or [*HORNS, *DRAWN, *GROUPS["gand"]]) for p in GROUPS.get(n, (n,))]
    if bad := [p for p in out if p not in every]:
        raise SystemExit(f"unknown part(s) {bad}: {every}")
    return out


def restore_masters(rr: list[dict]) -> str:
    """The queue prunes old pictures; an edit of one waits for ever. Put back from our copy what is not there; the ids sent."""
    want = sorted({r["derive_from"] for r in rr if r.get("derive_from")})
    r = SH.remote(f"cd {SH.REMOTE_QUEUE}/_artsrc && for i in {' '.join(want)}; do [ -f $i/$i.png ] || echo $i; done") if want else None
    gone = r.stdout.split() if r else []
    for i in gone:
        here = (HH.data() if i.startswith("human_") else SH.data()) / "renders" / f"{i}.png"
        if not here.is_file():
            raise SystemExit(f"{i}: its picture is neither in the queue nor here: nothing filed")
        # hang guard: one 512 px picture over ssh
        p = subprocess.run(SH.ARCHMAGI + [f"mkdir -p {SH.REMOTE_QUEUE}/_artsrc/{i} && cat > {SH.REMOTE_QUEUE}/_artsrc/{i}/{i}.png"],
                           input=here.read_bytes(), capture_output=True, timeout=300)
        if p.returncode:
            raise SystemExit(f"{i}: could not be sent: {p.stderr.decode()[-200:]}")
    return " ".join(gone)


def cmd_file(a) -> int:
    rr = [r for p in wanted(a.parts) for r in rows(p, a.round, a.fix) if not a.view or r["id"].endswith(f"_v{a.round}_{a.view}")]
    if not rr:
        raise SystemExit(f"no drawing of {a.parts} is a {a.view} view")
    if back := restore_masters(rr):
        print("put back in the queue:", back)
    dest = f"{SH.REMOTE_ROWS}/swpart_v{a.round}_{rr[0]['id']}_{len(rr)}.json"
    r = SH.remote(f"mkdir -p {SH.REMOTE_ROWS} && cat > {dest}", json.dumps(rr))
    if r.returncode:
        print("COULD NOT SEND rows to Archmagi:", r.stderr.strip()[-300:])
        return 2
    r = SH.remote(f"cd {SH.REMOTE_CLONE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input {dest}")
    print("\n".join(ln for ln in (r.stdout + r.stderr).splitlines() if "unparseable" not in ln)[-3000:])
    return r.returncode


def cmd_status(a) -> int:
    print(SH.queue_states([j for p in wanted(a.parts) for j in jobs(p, a.round)]))
    return 0


def cmd_fetch(a) -> int:
    want = [j for p in wanted(a.parts) for j in jobs(p, a.round)]
    st = SH.queue_states(want)
    miss = []
    for j in want:
        out = data() / "renders" / f"{j}.png"
        if st[j] == "done" and not out.is_file():
            # hang guard: one 512 px picture over ssh
            r = subprocess.run(SH.ARCHMAGI + [f"cat {SH.REMOTE_QUEUE}/_artsrc/{j}/{j}.png"], capture_output=True, timeout=300)
            if r.returncode == 0 and r.stdout:
                out.write_bytes(r.stdout)
        if not out.is_file():
            miss.append(f"{j}={st[j]}")
    print(f"{len(want) - len(miss)} of {len(want)} here; not here: {miss}")
    return 1 if miss else 0


# ------------------------------------------------------------------------------------------------------ fitting
def trimmed(path: Path):
    """The drawing in greyscale, cut to what is drawn."""
    from PIL import Image
    im = Image.open(path).convert("RGBA")
    grey = im.convert("L")
    out = Image.merge("RGBA", (grey, grey, grey, im.getchannel("A").point(lambda v: 0 if v < SH.HAZE else v)))
    return out.crop(out.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox())


def back_edge(body: str) -> list[tuple[float, float]]:
    """The points of the back outline of a body seen from the side (its left edge), top to bottom, on a 512 canvas."""
    a = V.image(f"Things/Pawn/Humanlike/Bodies/Naked_{body}_east").convert("RGBA").resize((512, 512)).getchannel("A")
    out = []
    for y in range(512):
        xs = [x for x in range(0, 512, 2) if a.getpixel((x, y)) > 128]
        if xs:
            out.append((xs[0], y))
    return out


SPAN = (0.06, 0.78)     # the spine runs over this part of the back's outline, measured from the neck
SIDE_W, BACK_W = 34, 40  # px of the 512 canvas the plates stand out, and the width of the row seen from behind
SINK = 9                # px the roots reach under the body's drawn rim


def spine_side(strip, body: str):
    """The side strip bent along the body's back: a quad of the strip for each step of the outline."""
    import math
    from PIL import Image
    pts = back_edge(body)
    top = next(i for i, (x, y) in enumerate(pts))
    run = pts[top:]
    # start where the outline has turned from the shoulder into the back, so that no plate lies flat on the neck
    dist = [0.0]
    for (x0, y0), (x1, y1) in zip(run, run[1:]):
        dist.append(dist[-1] + math.hypot(x1 - x0, y1 - y0))
    total = dist[-1]

    def at(d):
        i = next((k for k, v in enumerate(dist) if v >= d), len(dist) - 1)
        return run[i]

    n = 24
    marks = [at(total * (SPAN[0] + (SPAN[1] - SPAN[0]) * i / n)) for i in range(n + 1)]
    smooth = []
    for i in range(n + 1):
        w = marks[max(0, i - 3):i + 4]
        smooth.append((sum(p[0] for p in w) / len(w), sum(p[1] for p in w) / len(w)))
    side = []
    for i in range(n + 1):
        (x0, y0), (x1, y1) = smooth[max(0, i - 1)], smooth[min(n, i + 1)]
        tx, ty = x1 - x0, y1 - y0
        ln = math.hypot(tx, ty) or 1
        nx, ny = -ty / ln, tx / ln                       # outward: left of the way down
        x, y = smooth[i]
        side.append(((x + nx * SIDE_W, y + ny * SIDE_W), (x - nx * SINK, y - ny * SINK)))
    k = 4
    big = Image.new("RGBA", (512 * k, 512 * k))
    sw, sh = strip.size
    for i in range(n):
        (o0, r0), (o1, r1) = side[i], side[i + 1]
        quad = [o0, r0, r1, o1]
        xs, ys = [p[0] * k for p in quad], [p[1] * k for p in quad]
        box = (int(min(xs)) - 1, int(min(ys)) - 1, int(max(xs)) + 2, int(max(ys)) + 2)
        src = [(0, sh * i / n), (sw, sh * i / n), (sw, sh * (i + 1) / n), (0, sh * (i + 1) / n)]
        coef = perspective([(px * k - box[0], py * k - box[1]) for px, py in quad], src)
        piece = strip.transform((box[2] - box[0], box[3] - box[1]), Image.PERSPECTIVE, coef, Image.BICUBIC)
        from PIL import ImageDraw
        mask = Image.new("L", piece.size)
        ImageDraw.Draw(mask).polygon([(px * k - box[0], py * k - box[1]) for px, py in quad], fill=255, outline=255)
        big.paste(piece, box[:2], mask)
    return big.resize((512, 512), Image.BOX)


def perspective(dst, src) -> list[float]:
    """The 8 numbers of Image.PERSPECTIVE that take the output points `dst` to the source points `src`."""
    import numpy as np
    m, v = [], []
    for (x, y), (u, w) in zip(dst, src):
        m += [[x, y, 1, 0, 0, 0, -u * x, -u * y], [0, 0, 0, x, y, 1, -w * x, -w * y]]
        v += [u, w]
    return list(np.linalg.lstsq(np.array(m, float), np.array(v, float), rcond=None)[0])


def spine_back(strip, body: str):
    from PIL import Image
    box = V.image(f"Things/Pawn/Humanlike/Bodies/Naked_{body}_north").convert("RGBA").resize((512, 512)).getchannel("A").getbbox()
    h = box[3] - box[1]
    top, bottom = box[1] + round(h * 0.06), box[1] + round(h * 0.80)
    w = min(BACK_W if body != "Thin" else 30, round((bottom - top) * strip.width / strip.height * 1.6))
    out = Image.new("RGBA", (512, 512))
    out.alpha_composite(strip.resize((w, bottom - top), Image.LANCZOS), (256 - w // 2, top))
    return out


# where the tail lies on its own 512 canvas: the box of the donor's picture, which the gene's offsets were made for
TAIL_BOX = {"east": (52, 240, 450, 456), "north": (96, 118, 412, 384)}


# Where the body's outline crosses the tail picture, as (along, across) points measured on the picture it replaces: the tail is drawn
# OVER the body, so a root that ends anywhere else shows as a cut block on the body's flank (seen live, 2026-12-25).
TAIL_ROOT = {"east": ((240, 390), (275, 397), (305, 402), (335, 409), (365, 418), (395, 428), (425, 440), (456, 453)),      # y -> last x
             "north": ((96, 118), (140, 136), (180, 152), (220, 160), (260, 163), (300, 161), (340, 153), (380, 141), (412, 130))}  # x -> first y
TAIL_SOFT = 10      # px over which the root fades in, so the skin runs on


def at_root(im, view: str):
    """The tail cut along the body's outline."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im).astype(float)
    n = np.arange(512)
    line = np.interp(n, *zip(*TAIL_ROOT[view]))
    inside = line[:, None] - n[None, :] if view == "east" else n[:, None] - line[None, :]
    a[..., 3] *= np.clip(inside / TAIL_SOFT, 0, 1)
    return Image.fromarray(a.round().astype("uint8"), "RGBA")


def tail(im, view: str):
    from PIL import Image
    x0, y0, x1, y1 = TAIL_BOX[view]
    f = min((x1 - x0) / im.width, (y1 - y0) / im.height)
    n = (round(im.width * f), round(im.height * f))
    out = Image.new("RGBA", (512, 512))
    at = (x1 - n[0], y1 - n[1]) if view == "east" else ((x0 + x1 - n[0]) // 2, y0)
    out.alpha_composite(im.resize(n, Image.LANCZOS), at)
    return at_root(out, view)


# The eyes painted on a head whose eye GENE is drawn over them, in units of the body's eye anchors: the game's own place for them is a
# human's and lay on the Hutt's mouth, four eyes in all (live, 2026-12-25). Measured on two live looks: 308 px of the 512 head canvas are
# one unit, a gene eye at height 0.18 lies at row 277.5, and a head seen from the side is drawn 0.058 back.
PAINTED_EYES = {"RSW_Male_Fathead": ((208, 304, 239), (327, 235.5)), "RSW_Female_Fathead": ((220, 292, 257.5), (313.5, 251))}
EYE_PX, EYE_AT, EYE_EAST = 308.0, (0.18, 277.5), 0.058


def eye_place(x: float, y: float, back: float = 0.0) -> str:
    return f"({(x - 256) / EYE_PX - back:.3f}, 0, {EYE_AT[0] + (EYE_AT[1] - y) / EYE_PX:.3f})"


def eyes_ext(head: str) -> str:
    (xr, xl, ys), (xe, ye) = PAINTED_EYES[head]
    return ("    <modExtensions>\n      <li Class=\"RimMandrake.StarWars.Races.RSW_PaintedEyes\">\n"
            f"        <southRight>{eye_place(xr, ys)}</southRight>\n        <southLeft>{eye_place(xl, ys)}</southLeft>\n"
            f"        <east>{eye_place(xe, ye, EYE_EAST)}</east>\n      </li>\n    </modExtensions>\n")


def wire_eyes(text: str) -> str:
    """Head defs that say where their painted eyes are. Idempotent."""
    import re
    for head in PAINTED_EYES:
        m = re.search(rf"<HeadTypeDef [^>]*>\s*<defName>{head}</defName>.*?</HeadTypeDef>", text, re.S)
        if m:
            bare = re.sub(r'    <modExtensions>\s*<li Class="[^"]*RSW_PaintedEyes">.*?</modExtensions>\n', "", m.group(0), flags=re.S)
            text = text.replace(m.group(0), bare.replace("  </HeadTypeDef>", eyes_ext(head) + "  </HeadTypeDef>"))
    return text


def unmix_colour(im):
    """(layer in its own colours, mannequin alpha): HH.unmix for a mask, which is not tinted. Nothing in a mask is violet, so what
    red and blue have over green is the magenta; the paint under it is what is left."""
    import numpy as np
    from PIL import Image
    a = np.asarray(im.convert("RGBA")).astype(float)
    k = np.clip((np.minimum(a[..., 0], a[..., 2]) - a[..., 1]) / 255.0, 0, 1)
    k = np.clip((k - 0.08) / (0.90 - 0.08), 0, 1)
    keep = 1 - k
    rgb = np.clip((a[..., :3] - k[..., None] * np.array(HH.KEY_RGB, float)) / np.maximum(keep, 0.05)[..., None], 0, 255)
    # on a soft edge the rest of the magenta still shows: take its red and blue down to what the green allows
    edge = (k > 0.02)[..., None]
    cap = rgb[..., 1:2] * 1.6 + 24
    rgb = np.where(edge, np.minimum(rgb, cap), rgb)
    la = a[..., 3] * keep
    la[la < SH.HAZE] = 0
    return (Image.fromarray(np.dstack([rgb, la]).round().astype("uint8"), "RGBA"),
            Image.fromarray((a[..., 3] * k).round().astype("uint8"), "L"))


def base_of(part: str) -> str:
    """The job name, without its view, of the head that the layer is drawn on."""
    if part in CORDS:
        return CORD_BASE
    head, hr = MASK_BASE.get(part, HORN_BASE)
    return f"sphead_{head}_v{hr}"


# A head whose side and back view were scaled on their own to stand level with the front: its mask takes the move of the shipped picture.
SHIPPED_HEAD = {"sphead_Kaleesh_Head_v4": "RimMandrakeSW/Heads/Kaleesh/Kaleesh_Head"}


# the painter put the ring on the pawn's left eye; the game's side view shows the right one
MIRRORED = {("mask_kaleesh_eye", "south")}


def layers(part: str, rnd: int) -> dict:
    """{view: the layer cut from its mannequin and moved with its head to the vanilla skull}."""
    from PIL import Image
    root = HH.data() if part in CORDS else SH.data()
    raw = {v: root / "renders" / f"{base_of(part)}_{v}.png" for v in VIEWS}
    tex = SHIPPED_HEAD.get(base_of(part))
    at = {v: SH.TEX / f"{tex}_{v}.png" for v in VIEWS} if tex else {}
    if at and all(p.is_file() for p in at.values()):
        moves = {v: shipped_move(Image.open(raw[v]).convert("RGBA"), Image.open(at[v]).convert("RGBA")) for v in VIEWS}
    else:
        moves = HH.head_moves(raw)
    out = {}
    for v, j in zip(CORDS.get(part, VIEWS), jobs(part, rnd)):
        layer, man = (unmix_colour if part in MASKS else HH.unmix)(Image.open(picture(j)))
        h = Image.open(raw[v]).convert("RGBA")
        if layer.size != h.size:
            layer, man = layer.resize(h.size, Image.LANCZOS), man.resize(h.size, Image.LANCZOS)
        m, q = HH.seat(h, man, layer)
        if q < HH.SEAT_MIN:
            print(f"POOR SEAT {j}: {q:.3f}: the painter moved the head; refile it")
        out[v] = HH.move(layer, HH.compose_moves(m, moves[v]))
        if (part, v) in MIRRORED:
            out[v] = HH.mirrored(out[v], HH.move(h, moves[v]))
    return out


def shipped_move(raw, shipped) -> tuple[float, float, float]:
    """(scale, dx, dy) that took the raw drawing to the shipped picture: read from what is drawn on both."""
    a, b = (i.convert("RGBA").getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox() for i in (raw, shipped))
    f = ((b[2] - b[0]) / (a[2] - a[0]) + (b[3] - b[1]) / (a[3] - a[1])) / 2
    return f, (b[0] + b[2]) / 2 - f * (a[0] + a[2]) / 2, (b[1] + b[3]) / 2 - f * (a[1] + a[3]) / 2


def bill_frames(rnd: int) -> dict:
    """{file name: the talking frame on the canvas of the shipped head}, and how far the closed head misses the shipped one."""
    import numpy as np
    from PIL import Image, ImageChops
    out = {}
    for part, (head, hr) in BILLS.items():
        moves = {}
        for v in ("south", "east"):
            raw = Image.open(SH.data() / "renders" / f"sphead_{head}_v{hr}_{v}.png").convert("RGBA")
            ship = Image.open(SH.TEX / f"{BILL_HEAD[part]}_{v}.png").convert("RGBA")
            moves[v] = shipped_move(raw, ship)
            off = float(np.asarray(ImageChops.difference(HH.move(raw, moves[v]), ship)).mean())
            print(f"{part} {v}: moved x{moves[v][0]:.3f}; the closed head differs from the shipped one by {off:.2f} of 255")
            if off > 3:
                raise SystemExit(f"{part} {v}: the shipped head is not this drawing; nothing written")
        for f, j in zip(BILL_FRAMES, jobs(part, rnd)):
            grey = Image.open(picture(j)).convert("RGBA")
            g = grey.convert("L")
            out[f"{Path(BILL_HEAD[part]).name}_{f}"] = HH.move(Image.merge("RGBA", (g, g, g, grey.getchannel("A"))), moves[f.split("_")[0]])
    return out


def cmd_bills(a) -> int:
    for name, im in bill_frames(a.round).items():
        f = Path(a.out) / f"{name}.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        im.save(f)
        print(f)
    return 0


def lift(ims: dict) -> dict:
    """One gain for all views: the brightest paint near white, because the game only darkens."""
    import numpy as np
    from PIL import Image
    top = max(float(np.percentile(np.asarray(i)[..., 0][np.asarray(i)[..., 3] > 128], 97)) for i in ims.values())
    g = min(max(238 / top, 1.0), 1.8)
    out = {}
    for k, i in ims.items():
        r, *_, a = i.split()
        r = r.point(lambda v: min(255, round(v * g)))
        out[k] = Image.merge("RGBA", (r, r, r, a))
    return out


def squared(im, size: int):
    """What is drawn, in the middle of a square with a small margin."""
    from PIL import Image
    im = im.crop(im.getchannel("A").point(lambda v: 255 if v > 30 else 0).getbbox())
    f = size * 0.92 / max(im.size)
    im = im.convert("RGBa").resize((max(1, round(im.width * f)), max(1, round(im.height * f))), Image.LANCZOS).convert("RGBA")
    out = Image.new("RGBA", (size, size))
    out.alpha_composite(im, ((size - im.width) // 2, (size - im.height) // 2))
    return out


def shown(path: str) -> bool:
    return any((SH.TEX / f"{path}{e}.png").is_file() for e in ("", "_south", "_east"))


def wire_text(text: str) -> str:
    """Def text that draws our parts where their pictures are installed. Idempotent; gen_races_mod.py runs it on what it writes."""
    import re
    for old, new in SWAP.items():
        if shown(new):
            text = re.sub(re.escape(old) + r"(?=<)", new, text)
    text = re.sub(r"(<texPaths>|<texturePaths>)(.*?)(</texPaths>|</texturePaths>)",       # two old pictures became one: named once
                  lambda m: m.group(1) + (once(m.group(2)) if "/Parts/" in m.group(2) else m.group(2)) + m.group(3), text, flags=re.S)
    if shown("RimMandrakeSW/Parts/Horns/Horns_Crown"):
        text = re.sub(r"(Parts/Horns/Horns_[^<]*</li>\s*</texPaths>\s*)<color>\(255, 255, 255\)</color>", rf"\1<color>{BONE_RGB}</color>", text)
    if shown(CORD):
        text = re.sub(r"(<defName>RSW_Beard_chintendril</defName>\s*)<label>[^<]*</label>(\s*(?:<labelShortAdj>[^<]*</labelShortAdj>\s*)?)<description>[^<]*</description>",
                      r"\1<label>feeding cords</label>\2<description>Carriers of this gene have two long, boneless feeding cords, one in each cheek beside the nose. The Anzati are born with them. The cords change only the face: the power to feed on blood comes from other genes.</description>", text)
    return wire_eyes(text)


def once(items: str) -> str:
    """The <li> lines without repeats."""
    seen, out = set(), []
    for line in items.splitlines(keepends=True):
        if "<li>" in line and line.strip() in seen:
            continue
        seen.add(line.strip()) if "<li>" in line else None
        out.append(line)
    return "".join(out)


def cmd_wire(a) -> int:
    n = 0
    for f in sorted((SH.REPO / SH.MOD / "Defs").rglob("*.xml")):
        t = f.read_text(encoding="utf-8")
        if (new := wire_text(t)) != t:
            n += 1
            print("draws our parts:", f.relative_to(SH.REPO))
            if not a.dry_run:
                f.write_text(new, encoding="utf-8")
    print(f"{n} file(s) changed")
    return 0


# the round of each part that the judge passed, where it is not the first: a bare build gives the installed pictures
PASSED_ROUND = {"mask_gand_tube": 3, "anzati_cords": 4, "item_keldor_mask": 2, "sign_ink": 3, "sign_predator": 2, "sign_sideburns": 2,
                "sign_yelloweye": 2, "sign_stomach": 3, "sign_gaunt": 3}


def cmd_build(a) -> int:
    from PIL import Image
    rounds = PASSED_ROUND | {k: int(v) for k, v in (p.split("=") for p in a.rounds)}
    have = lambda p: all(picture(j).is_file() for j in jobs(p, rounds.get(p, 1)))      # noqa: E731
    built = {}
    for p in HORNS:
        if have(p):
            built.update({f"{OR_HORN.format(p.split('_')[1].title())}_{v}": i for v, i in lift(layers(p, rounds.get(p, 1))).items()})
    if have("anzati_cords"):
        built.update({f"{CORD}_{v}": i for v, i in lift(layers("anzati_cords", rounds.get("anzati_cords", 1))).items()})
    for p in MASKS:
        if have(p):
            ims = layers(p, rounds.get(p, 1))
            built.update({f"{MASK.format(MASK_NAME[p])}_{v}": i for v, i in ims.items()})
            if p in ("mask_gand_tube", "mask_kaleesh_split"):       # the same mask as it lies on the ground
                built[MASK.format(MASK_NAME[p].split("_")[0] + "_Item")] = squared(ims["south"], 256)
    for p in SIGNS:
        if have(p):
            raw = Image.open(picture(jobs(p, rounds.get(p, 1))[0])).convert("RGBA")
            built[MASK.format("KelDor_Item") if p == "item_keldor_mask" else f"RimMandrakeSW/Parts/Signs/{p.split('_')[1].title()}"] = squared(raw, 256)
    one = lambda p: trimmed(picture(jobs(p, rounds.get(p, 1))[0]))      # noqa: E731
    if have("spine_side") and have("spine_back"):
        s = lift({"side": one("spine_side"), "back": one("spine_back")})
        for b in BODIES:
            built[f"{SPINE.format(b)}_east"] = spine_side(s["side"], b)
            built[f"{SPINE.format(b)}_north"] = spine_back(s["back"], b)
    if have("tail_side") and have("tail_back"):
        t = lift({"east": one("tail_side"), "north": one("tail_back")})
        built.update({f"{TAIL}_{v}": tail(i, v) for v, i in t.items()})
    for name, im in built.items():
        f = data() / "parts" / f"{name}.png"
        f.parent.mkdir(parents=True, exist_ok=True)
        im.save(f)
        print(f)
    return 0 if built else 1


SELF = "src/RimMandrake/Utils/art/species_parts.py"
# where the built pictures of a part lie; the Gungan bill frames are the Faces mod's and are not installed here
INSTALLS = {"horns": "Parts/Horns/", "spine": "Parts/Spine/", "tail": "Parts/Hutt/", "gand": "Parts/Masks/Gand", "kaleesh": "Parts/Masks/Kaleesh",
            "signs": "Parts/Signs/", "anzati": "Parts/Anzati/", "keldor": "Parts/Masks/KelDor"}


def staged(made: Path, root: Path) -> Path:
    """A copy inside the clone: `art install` takes a picture from nowhere else."""
    f = SH.REPO / "Transient/species_parts" / made.relative_to(root)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(made.read_bytes())
    return f


def install_command(rel: str, f: Path, why: str) -> list[str]:
    return [sys.executable, "src/RimMandrake/Utils/art/art.py", "install", MOD, rel, "--file", str(f), "--reason", f"script:{SELF}", "--why", why]


def cmd_install(a) -> int:
    root = data() / "parts"
    want = INSTALLS[a.part]
    bad = 0
    for made in sorted(p for p in root.rglob("*.png") if want in str(p) and re.search(a.only, p.name)):
        rel = str(made.relative_to(root))
        f = staged(made, root)
        r = subprocess.run(install_command(rel, f, a.why),
                           cwd=SH.REPO, capture_output=True, text=True, timeout=600)       # hang guard: about 5 s each
        print(rel, "rc", r.returncode, (r.stdout + r.stderr).strip().splitlines()[-1][:160])
        bad += r.returncode != 0
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("file", cmd_file), ("status", cmd_status), ("fetch", cmd_fetch)):
        q = sub.add_parser(name)
        q.add_argument("parts", nargs="*")
        q.add_argument("--round", type=int, required=True)
        q.add_argument("--fix", default="")
        q.add_argument("--view", default="", help="file: ask for this view alone; build takes the other views from the round before")
        q.set_defaults(fn=fn)
    q = sub.add_parser("build")
    q.add_argument("rounds", nargs="*")
    q.set_defaults(fn=cmd_build)
    q = sub.add_parser("bills")
    q.add_argument("--round", type=int, default=1)
    q.add_argument("--out", required=True)
    q.set_defaults(fn=cmd_bills)
    q = sub.add_parser("wire")
    q.add_argument("--dry-run", action="store_true")
    q.set_defaults(fn=cmd_wire)
    q = sub.add_parser("install")
    q.add_argument("part", choices=sorted(INSTALLS))
    q.add_argument("--why", required=True)
    q.add_argument("--only", default="", help="a pattern of the file names, when a judge refused some of the part")
    q.set_defaults(fn=cmd_install)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
