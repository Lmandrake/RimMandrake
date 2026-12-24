#!/usr/bin/env python3
"""droid_cast.py — the pictures of the first cast: sixteen Star Wars droids of canon that have no def yet.

The cast and its order: concepts/Droidworks/FIRST_CAST.md in the HanSolo repo. Each droid is one whole painted figure in three
views (front, side, back), 512 px square. A droid of the cast never replaces a picture that a def shows now: it gets a
name of its own (RSW_DW_Cast_<key>), and the finished views wait in PIECES until a def wants them.

  list                       the cast in order: where each droid's pictures come from and how large the droid is
  file [--round N] [--fix TEXT] [--view VIEW --from-job JOB] [--dry-run] [key ...]
                             order the drawings on the art queue (`order` droids only); --fix adds the judge's instruction;
                             --view draws one view again, from the finished drawing JOB of the same droid
  fetch [--round N] [key ...]               copy finished drawings of rounds 1 to N here and write the sized views to PIECES
  sheet [--out DIR] [key ...]               one picture per droid (canon, our views, true size beside a vanilla human)
                                            and one line-up of the whole cast

droid_redraw.py redraws the droids that a def shows; this file orders the ones that no def shows. The queue steps are
worn_gear_redraw.py's, the sheet is facing_set_sheet.py's."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import droid_redraw as R  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

REPO, CANVAS, FACINGS = R.REPO, R.CANVAS, R.FACINGS
ITEM = "RIMMANDRAKE_FIRST_CAST_OF_REAL_STAR_WARS_DROIDS_FIND_THE_2"
PIECES = REPO / "src/RimStarWars/Droidworks/ArtIncoming/cast"
FILL = 0.94             # share of the canvas that the droid's longest side takes
FRAME = ("A RimWorld droid sprite: {what}. The whole robot alone, from top to bottom, standing still with nothing in its "
         "hands. Its proportions are true to the canon picture, drawn with few big simple shapes that read at small size; its thin "
         "limbs are a little thicker than in the picture. It is centred, every part inside the frame, on a fully transparent "
         "background.")

# key: (name, canon folder, height of the figure in cells, where the pictures come from, the canon picture to attach, words)
# A person stands about 1.3 cells tall. Canon heights set the cells; the smallest droids are drawn larger so that they read.
#   order          drawn by this file, artpipe job swcast_<key>_v<round>_<view>
#   job:<base>     finished earlier by the art queue and never installed; the drawing is taken as it is
#   tex:<path>     our picture that a def shows now
#   refused        the image service's safety system refused it (2026-12-24, round 1: R5, 3PO, and the front view of 2-1B). The refusal stands: it is
#                  never ordered again and no words are changed to get past it; it has no picture until the user picks another way
CAST = {
    "ASP7": ("ASP-7 labour droid", "droid_asp7", 1.2, "order", "wookieepedia_ASPlabordroid-NEGTD.png", (
        "an ASP-7 labour droid: a lean bare-metal worker robot whose head is a tall smooth blank bucket like a welding mask, a little "
        "wider at the top, with one thin dark horizontal slit for eyes; an open chest frame of two broad curved shoulder plates with a "
        "gap through the middle, and one small vented plate at the belly; round heavy bolts at the shoulders, thick sleeve-like "
        "forearms with blunt grippers, big smooth egg-shaped thigh shells, thin bent shins with round knees and flat wedge feet, in "
        "scuffed grey-brown bare metal, oil-stained and dusted with sand")),
    "GNK": ("GNK power droid (gonk)", "droid_gnk", 1.0, "tex:OuterRim/Droid/GNK", None, None),
    "R5": ("R5 astromech", "droid_r5", 0.8, "refused", "wookieepedia_R5-D4_Sideshow.png", (
        "an R5 astromech droid: a short upright barrel of a robot whose head is a flat-topped cone, wider at the bottom, like an upturned "
        "flowerpot, cream-white with a thin red ring round its flat top, three small dark round lenses at uneven heights and one thin "
        "aerial; a silver band of small square windows under the head, two stout side legs from round shoulders to wide wedge "
        "feet and a third small foot in front, in dusty cream-white with bright red bars and tall red stripes on the body and small blue "
        "details, scratched, dented and sand-stained")),
    "R2": ("R2 astromech", "droid_r2", 0.85, "job:swdroid_or_Astromech_v1", None, None),
    "3PO": ("3PO protocol droid", "droid_3po", 1.26, "refused", "wookieepedia_C-3PO_EP3.png", (
        "a 3PO-series protocol droid: a slim human-shaped robot in smooth gold plate, a rounded helmet of a head with two large round glowing "
        "yellow eyes, a small worried slot of a mouth and flat ear discs, a ringed neck, a smooth chest with a round disc of rings low in "
        "its middle, a bare dark belly full of red and yellow wires between chest and hips, stiff arms bent at the elbows with the hands held "
        "forward, and smooth stiff legs, the gold plate scratched and dulled by desert dust")),
    "Treadwell": ("WED Treadwell repair droid", "droid_wed_treadwell", 0.95, "order", "wookieepedia_WED_Septoid_anh.png", (
        "a WED-15 Treadwell repair droid: a low flat wide square base on small treads, with one tall thin white pole straight up from its "
        "middle and a short white crossbar with two round lenses on top of the pole like the letter T; from the foot of the pole a fan "
        "of five long thin white jointed arms spreads to both sides, each with a sharp elbow held high and a small tool hanging at its "
        "end; chipped white pole and arms, a pale grey base with a dark red top, thin black cables")),
    "DUM": ("DUM pit droid", "droid_dum_pit", 0.9, "tex:OuterRim/Droid/DUM", None, None),
    "MSE": ("MSE-6 mouse droid", "droid_mse", 0.4, "tex:OuterRim/Droid/MSE", None, None),
    "LIN": ("LIN mining droid", "droid_lin", 0.52, "order", "wookieepedia_LIN-V8K.png", (
        "a LIN demolitionmech mining droid: a knee-high robot that is one smooth heavy black metal dome like a tortoise shell, wider than "
        "it is tall, its rim almost on the ground over small hidden treads; one short thick black periscope with a small round lens stands "
        "out of the top of the dome and looks forward, with one thin straight aerial beside it; dull black metal with soft worn highlights, "
        "scratched, with pale sand dust along the rim")),
    "RA7": ("RA-7 protocol droid", "droid_ra7", 1.26, "order", "wookieepedia_RA7series-TGTB.png", (
        "an RA-7 protocol droid: a slim human-shaped robot in smooth plate whose head is a skull-like helmet with two huge dark bulging glassy "
        "insect eyes that fill half of the face and a narrow pinched sour muzzle under them; a plain smooth chest plate with one small "
        "round badge at the side, flared cuffs at the elbows, smooth stiff legs, in tarnished silver-grey plate, stained brown at the joints")),
    "SalvageAssist": ("Salvage assist unit (B2EMO's kind)", "droid_salvage_assist", 0.8, "order", "wookieepedia_B2EMO.png", (
        "a salvage assist unit: a squat tower of a robot built of three thick eight-sided bands of chipped red metal with dark gaps between "
        "them, under a flat red lid tilted like a cap; one large round dark lens and one smaller lens look out from under the front "
        "edge of the lid; four big blunt red wheel pods stick out at the corners of its foot like the paws of a dog; faded red paint "
        "scraped to grey metal on every edge, oil and dust in the gaps")),
    "B1": ("B1 battle droid", "droid_b1", 1.43, "job:swdroid_jds_B1_Battle_Droids_v1", None, None),
    "B2": ("B2 super battle droid", "droid_b2", 1.45, "tex:OuterRim/Droid/B2/Body/Naked_Male", None, None),
    "21B": ("2-1B surgical droid", "droid_21b", 1.31, "refused", "wookieepedia_21B-MF26.png", (
        "a 2-1B surgical droid: a tall thin medical robot with a bald smooth skull-like mask of a head, two sad downturned softly lit eyes and a "
        "small round grille of a mouthpiece with one thin tube down to its chest; a broad smooth chest plate with a small round silver badge, "
        "a pale see-through ribbed belly with tubes inside, thin bare silver arms with two-fingered curved pincers, and thin ribbed "
        "bronze piston legs with box knees and small round feet; chalky pale teal-green head, chest, hips and feet, worn and clean")),
    "IG": ("IG assassin droid", "droid_ig", 1.45, "order", "wookieepedia_IG-11_Sideshow.png", (
        "an IG-series assassin droid: a very tall, very thin robot of bare iron rods and pistons whose head is a tall narrow ringed cylinder that "
        "tapers to a blunt point, with small red lights and round dark holes set all round it; narrow shoulders, two crossed worn leather "
        "bands over a small dark chest, long thin arms with claw hands, long thin legs with ribbed joints and small flat feet, in dark "
        "gunmetal with rusty bronze on the arms and thighs")),
    "Viper": ("Viper probe droid", "droid_viper", 1.2, "order", "wookieepedia_Probot-SW100Objects.png", (
        "a Viper probe droid: a floating legless robot, a wide flattened dome over a wider ribbed bowl joined by a narrow neck; one big "
        "bulging black glass eye at the front of the dome, one small lit white lamp beside it and several smaller dark round lenses round it, two "
        "short aerials on top; four long thin jointed arms of different lengths hang down from under the body and end in small claws that dangle "
        "in the air; matte dark blue-grey metal, scuffed and frosted with dust")),
}

# what the reader of a page must know: the faults that the fresh judge of 2026-12-24 saw and that nobody may order again
FLAGS = {
    "R2": "What is wrong: the body is sand-tan with rust; in the films it is off-white with long blue vents. We do not ask for it again, "
          "because the drawing service had refused this droid before a later try gave this picture.",
    "B1": "The drawing service had refused this droid before a later try gave this picture. We do not ask for it again.",
    "B2": "What is wrong: the legs are too short and thick, and from the side the head is a beak; in the films the legs are long and slim and "
          "the head is a small smooth dome. We do not ask for it again, because the drawing service refused the redraw on Dec 22.",
}


def pick(keys) -> list[str]:
    if bad := [k for k in keys if k not in CAST]:
        raise SystemExit(f"unknown droid(s): {bad}; `list` names them")
    return list(keys) or list(CAST)


def ordered(keys) -> list[str]:
    return [k for k in pick(keys) if CAST[k][3] == "order"]


def job_base(key: str, rnd: int) -> str:
    src = CAST[key][3]
    return src.split(":", 1)[1] if ":" in src else f"swcast_{key}_v{rnd}"


def prompt_for(key: str) -> str:
    return " ".join((FRAME.format(what=CAST[key][5]), R.STYLE, "Painted in full natural colour, rich but matte."))


def row_for(key: str, rnd: int, priority: int, fix: str = "", view: str = "", from_job: str = "") -> dict:
    _, slug, cells, _, pic, _ = CAST[key]
    return dict(id=job_base(key, rnd), rimflow_item_id=ITEM, prompt=prompt_for(key) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=[view] if view else list(FACINGS), priority=priority,
                **({"derive_from": from_job} if from_job else {}), background="transparent", target_def=f"RSW_DW_Cast_{key}",
                canon_reference=f"design/RimStarWars/canon_references/{slug}/{pic}", biome_neutral=True, drawsize=round(cells / FILL, 2),
                install_to=f"{(PIECES / key).relative_to(REPO)}_{{facing}}.png",
                oversize_reason="droids stand beside people, whose redrawn sets are 512 px",
                style_notes="One robot, its hands empty. Realistic painted rendering, soft painted edges, never cartoonish, no outlines.")


def fit(views: dict, cells: float) -> tuple[dict, float]:
    """({view: picture}, drawSize): every view one height, standing on one ground line, centred, and the drawSize in cells that
    makes the droid `cells` tall. A droid that is wider than tall gets a larger drawSize, never a cut picture."""
    import numpy as np
    from PIL import Image
    cut = {}
    for f, im in views.items():
        im = W.without_crumbs(im)
        x0, y0, x1, y1 = R.box(im[..., 3])
        cut[f] = Image.fromarray((np.clip(im[y0:y1, x0:x1], 0, 1) * 255 + 0.5).astype(np.uint8))
    room = CANVAS * FILL
    tall = min([room] + [room * c.height / c.width for c in cut.values()])
    out = {}
    for f, c in cut.items():
        c = c.resize((max(round(c.width * tall / c.height), 1), max(round(tall), 1)), Image.LANCZOS)
        im = Image.new("RGBA", (CANVAS, CANVAS))
        im.paste(c, ((CANVAS - c.width) // 2, round((CANVAS + tall) / 2) - c.height))
        out[f] = im
    return out, round(cells * CANVAS / tall, 2)


def piece(key: str, f: str) -> Path:
    src = CAST[key][3]
    return R.TEX / f"{src[4:]}_{f}.png" if src.startswith("tex:") else PIECES / f"{key}_{f}.png"


def draw_size(key: str) -> float:
    """The size in cells of the square that the game must draw the picture on."""
    if not CAST[key][3].startswith("tex:"):
        return json.loads((PIECES / "sizes.json").read_text())[key]
    from PIL import Image
    im = Image.open(piece(key, "south")).convert("RGBA")
    _, y0, _, y1 = im.getchannel("A").point(lambda a: 255 * (a > 30)).getbbox()
    return round(CAST[key][2] * im.height / (y1 - y0), 2)


def cmd_list(a) -> int:
    for n, (k, (name, slug, cells, src, _, _)) in enumerate(CAST.items(), 1):
        have = all(piece(k, f).is_file() for f in FACINGS)
        print(f"{n:2} {k:14} {name:36} {cells:4.2f} cells tall  {src:40} {'pictures here' if have else 'NO PICTURES HERE'}")
    return 0


def cmd_file(a) -> int:
    if bool(a.view) != bool(a.from_job):
        raise SystemExit("--view and --from-job go together: one view is drawn from a finished drawing of the same droid")
    rows = [row_for(k, a.round, a.priority + i, a.fix, a.view, a.from_job) for i, k in enumerate(ordered(a.keys))]
    return W.send_rows(rows, f"cast_v{a.round}_{'_'.join(a.keys) or 'all'}.json", a.dry_run)


def newest(key: str, rnd: int, state: dict) -> dict:
    """{view: job id} of the newest finished drawings up to round `rnd`. A round counts only when every view that it ordered is
    finished, so one droid never mixes a new view with an old one that was drawn again and refused."""
    out = {}
    for r in range(rnd, 0, -1):
        jobs = {f: f"{job_base(key, r)}_{f}" for f in FACINGS}
        filed = {f: j for f, j in jobs.items() if state[j] != "absent"}
        if all(state[j] == "done" for j in filed.values()):
            out = {**filed, **out}
    return out


def cmd_fetch(a) -> int:
    keys, tmp = [k for k in pick(a.keys) if CAST[k][3].startswith(("order", "job:"))], R.data() / "cast"
    state = D.queue_states(sorted({f"{job_base(k, r)}_{f}" for k in keys for f in FACINGS for r in range(1, a.round + 1)}))
    use = {k: newest(k, a.round, state) for k in keys}
    if rc := W.fetch_renders([j for u in use.values() for j in u.values()], tmp):
        return rc
    PIECES.mkdir(parents=True, exist_ok=True)
    sizes_file = PIECES / "sizes.json"
    sizes = json.loads(sizes_file.read_text()) if sizes_file.is_file() else {}
    for k in keys:
        got = {f: tmp / f"{j}.png" for f, j in use[k].items()}
        if len(got) < 3 or not all(p.is_file() for p in got.values()):
            print("not finished:", k)
            continue
        views, sizes[k] = fit({f: W._rgba(p) for f, p in got.items()}, CAST[k][2])
        for f, im in views.items():
            im.save(piece(k, f), optimize=True)
        print(f"{k}: three views in {PIECES.relative_to(REPO)}, drawSize {sizes[k]}")
    sizes_file.write_text(json.dumps(sizes, indent=1, sort_keys=True) + "\n")
    return 0


def lineup(keys, out: Path, ppc: int = 150) -> Path:
    """Every droid of `keys`, front view, at one scale beside a vanilla human, with its name; below, the same at play zoom."""
    from PIL import Image, ImageDraw
    import facing_set_sheet as F
    import scale_panel as SP

    def strip(ppc, per_row, names):
        hum = SP.human_sprite(ppc)[0]
        hum = hum.crop(hum.getbbox())
        cw, ch = round(1.75 * ppc), round(1.75 * ppc) + (64 if names else 8)
        cells = [None] + list(keys)
        im = Image.new("RGBA", (cw * per_row, ch * -(-len(cells) // per_row)), SP.TERRAIN + (255,))
        d = ImageDraw.Draw(im)
        for i, k in enumerate(cells):
            x, base = (i % per_row) * cw, (i // per_row) * ch + round(1.7 * ppc)
            if k is None:
                im.alpha_composite(hum, (x + (cw - hum.width) // 2, max(base - hum.height, 0)))
            else:
                p = Image.open(piece(k, "south")).convert("RGBA")
                q = max(round(draw_size(k) * ppc), 1)
                p = SP._premul_resize(p, q, q)
                p = p.crop(p.getbbox())
                im.alpha_composite(p, (max(x + (cw - p.width) // 2, 0), max(base - p.height, 0)))
            if names:
                for j, ln in enumerate(F.wrap(d, "a person" if k is None else f"{order.index(k) + 1}  {CAST[k][0]}", F.f(19, True), cw - 12)[:2]):
                    d.text((x + 6, base + 8 + 24 * j), ln, font=F.f(19, True), fill=(250, 240, 220))
        return im
    order = list(CAST)
    big = strip(ppc, 6, True)
    small = strip(32, 17, False)
    gone = [f"{order.index(k) + 1} {CAST[k][0]}" for k in CAST if CAST[k][3] == "refused"]
    im = Image.new("RGBA", (max(big.width, small.width) + 40, big.height + small.height + 170), F.BG)
    d = ImageDraw.Draw(im)
    d.text((20, 12), "The first cast, front views, one scale", font=F.f(30, True), fill=F.COLOURS["gold"])
    im.alpha_composite(big, (20, 56))
    d.text((20, big.height + 72), "The same droids in the same order, as small as at normal play zoom", font=F.f(24, True), fill=F.COLOURS["text"])
    im.alpha_composite(small, (20, big.height + 110))
    d.text((20, big.height + small.height + 128), "Not here, because the drawing service refused them: " + ", ".join(gone) + ".",
           font=F.f(20), fill=F.COLOURS["text"])
    im.convert("RGB").save(out, optimize=True)
    return out


def cmd_sheet(a) -> int:
    import facing_set_sheet as F
    out = Path(a.out) if a.out else R.data() / "cast_sheet"
    out.mkdir(parents=True, exist_ok=True)
    order, ready = list(CAST), [k for k in pick(a.keys) if all(piece(k, f).is_file() for f in FACINGS)]
    says = {"order": "new, drawn from canon", "job:": "new, drawn on Dec 22", "tex:": "ours, in the game now"}
    for k in ready:
        name, slug, cells, src, pic, _ = CAST[k]
        s, folder = draw_size(k), R.CANON / slug
        tag = next(v for p, v in says.items() if src.startswith(p))
        labels = {p.name: "from the canon folder" for p in folder.glob("wookieepedia_*")}
        F.build(dict(num=order.index(k) + 1, title=name, texPath=k, drawSize=[s, s],
                     header=[f"The droid stands {cells:g} cells tall; a person stands about 1.3 cells tall."],
                     notes=[dict(text=FLAGS[k])] if k in FLAGS else [],
                     canon=dict(slug=slug, first=[pic] if pic else [], labels=labels), out=str(out / f"{order.index(k) + 1:02}_{k}.png"),
                     rows=[dict(title="Our picture", true_size=True, tiles=[dict(view=f, path=str(piece(k, f)), tag=tag) for f in F.VIEWS])],
                     **{"def": f"RSW_DW_Cast_{k}"}))
    print(lineup(ready, out / "00_line_up.png"))
    print(f"{len(ready)} droid(s) on the sheet; no pictures yet: {[k for k in pick(a.keys) if k not in ready] or 'none'}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    for name, fn in (("file", cmd_file), ("fetch", cmd_fetch), ("sheet", cmd_sheet)):
        p = sub.add_parser(name)
        p.add_argument("keys", nargs="*")
        p.set_defaults(fn=fn)
        if name == "sheet":
            p.add_argument("--out", help="folder for the pictures")
        else:
            p.add_argument("--round", type=int, default=1)
        if name == "file":
            p.add_argument("--dry-run", action="store_true")
            p.add_argument("--fix", default="", help="the judge's instruction, added to the words")
            p.add_argument("--view", default="", choices=["", *FACINGS])
            p.add_argument("--from-job", default="")
            p.add_argument("--priority", type=int, default=10, help="lower is drawn sooner")
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
