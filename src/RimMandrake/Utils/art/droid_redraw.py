#!/usr/bin/env python3
"""droid_redraw.py — redraw the donor pictures of the droids: each droid is one whole painted figure (front, side, back).

A donor droid is one body picture, or a body and a head that the game stacks. The redraw is the whole figure on the body
picture, and `wire` gives the race the blank head (painted_whole_droids.json, read by gen_droidworks_defs.py). A picture that
one race shows in one colour is painted in its real colours and drawn untinted; a picture that several colours share is
painted in greys, and the game multiplies it.

  list                             every droid still on a donor's picture, most-met first
  file --round N [--from-run RUN | --fix TEXT] [slot ...]     file the drawing jobs on the art queue
  fetch / spec --round N [slot ...]    copy finished drawings here; size them and write the judge's specs
  judge --run-id RUN slot ...      the art-eval path (template `droid`)
  install [--dry-run] RUN ...      art.py install under the verdicts
  wire [--dry-run]                 the race defs of every redrawn droid: blank head, no mask, its colour; retires what is unused

The queue, judge and install steps are worn_gear_redraw.py's."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402
from droid_text import REFUSED, TEXT  # noqa: E402

REPO, CANVAS, FACINGS = D.REPO, 512, D.FACINGS
LUMA = (0.299, 0.587, 0.114)
MOD = "src/RimStarWars/Droidworks"
TEX = REPO / MOD / "Textures"
RACES = REPO / MOD / "Defs"
GENERATOR = REPO / MOD / "Source/gen_droidworks_defs.py"
WHOLE = REPO / MOD / "Source/painted_whole_droids.json"     # {body picture: "colour" | "tinted"}, read by the generator
CANON = REPO / "design/RimStarWars/canon_references"
WHITE = (255, 255, 255)
HEAD_UP, HEAD_EAST = 116, 14    # px on the 512 px pawn canvas: where the game puts a head over a body
MARGIN = 8              # px left clear at the canvas edge
WIDER = 1.2             # a redraw may be this much wider than the widest donor view; past it the whole set is drawn smaller
FRAME = ("A RimWorld droid sprite: {what}. The whole robot alone, from the top of its head to its feet, standing still "
         "with its arms at its sides and nothing in its hands. It has the compact proportions of a RimWorld pawn: whatever head it "
         "has is large, about a quarter of its whole height, the body is stout and the legs are short and thick, with few big simple shapes that "
         "read at small size. It is centred, every part inside the frame, on a fully transparent background.")
STYLE = ("A hand-painted oil illustration in the manner of vanilla RimWorld pawn art: broad matte painted value planes with "
         "soft visible brushstrokes, scuffed and dusty worn metal, simplified detail, softly blended painted edges, soft light "
         "from the upper left.")
GREY = ("Painted in neutral greyscale values, the plating pale and near-white with soft mid-grey shading and its joints darker "
        "grey, every plate free of hue, because the game multiplies the picture by the droid's colour; only its glowing lights "
        "keep a colour.")
VARIANTS = {"HK-51": "HK51", "Sharpshooter variant": "Sharpshooter", "Mandalore": "Mandalore"}      # a canon line of one variant
NOT_SHARPSHOOTER = ("Two thin double-jointed arms", "Three red photoreceptors", "FINISH / COLOUR LAYOUT")


def slot_of(tex: str) -> str:
    """JDS/Things/B1_Battle_Droids -> jds_B1_Battle_Droids; KotOR/Droid/HK/HK_body -> kotor_HK; OuterRim/Droid/GNK -> or_GNK."""
    fam, _, name = tex.split("/")[:3]
    return {"JDS": "jds", "KotOR": "kotor", "OuterRim": "or"}.get(fam, fam.lower()) + "_" + re.sub(r"\W+", "_", name)


def reach() -> dict:
    """{race def: how often it is met}: 1 per pawn kind, 3 for a kind that a faction of ours fields."""
    defs = people_reach.defs()
    kinds = defs.of_type("PawnKindDef")
    fielded, out = people_reach.fielded_kinds(defs, kinds), {}
    for k, d in kinds.items():
        race = defs.text(d, "race")
        out[race] = out.get(race, 0) + (3 if k in fielded else 1)
    return out


def sets() -> list[dict]:
    """Every droid body picture that a race shows, most-met first."""
    met, out = reach(), {}
    for x in sorted(RACES.glob("Races_*.xml")):
        for d in ET.parse(x).getroot():
            tex = (d.findtext("alienRace/graphicPaths/body/path") or "").strip()
            if not tex or not (TEX / f"{tex}_south.png").is_file():
                continue
            name, gen = d.findtext("defName"), "alienRace/generalSettings/alienPartGenerator/"
            s = out.setdefault(tex, dict(mod=MOD, tex=tex, head="", slot=slot_of(tex), races=[], label=d.findtext("label"),
                                         colours=[], size=1.0, reach=0.0))
            s["races"].append(name)
            s["reach"] += met.get(name, 0)
            s["head"] = s["head"] or (d.findtext("alienRace/graphicPaths/head/path") or "").strip()
            s["size"] = float((re.findall(r"[\d.]+", d.findtext(gen + "customDrawSize") or "") or ["1"])[0])
            own = [tuple(int(v) for v in re.findall(r"\d+", o.text)[:3])
                   for li in d.iterfind(gen + "colorChannels/li") if li.findtext("name") == "skin" for o in li.iterfind("first/options/li/only")]
            s["colours"] += [c for c in own or [WHITE] if c not in s["colours"]]
    return sorted(out.values(), key=lambda s: (-s["reach"], s["tex"]))


def pictures(s: dict) -> dict:
    """{name: installed file}: the three views, the west view where the set has its own, and the lone picture ('')."""
    return {f: p for f in FACINGS + ("west", "") if (p := TEX / f"{s['tex']}{'_' + f if f else ''}.png").is_file()}


def owed() -> list[dict]:
    donor = W.donor_shas()
    return [s for s in sets() if s["tex"] in TEXT and s["tex"] not in REFUSED and any(D.sha(p) in donor for p in pictures(s).values())]


def undescribed() -> list[str]:
    """Donor droids that no job will draw: without words here, or refused by the image service."""
    donor = W.donor_shas()
    return [s["slot"] for s in sets() if (s["tex"] not in TEXT or s["tex"] in REFUSED) and any(D.sha(p) in donor for p in pictures(s).values())]


def by_name(names) -> list[dict]:
    if not names:
        return owed()
    known = {s["slot"]: s for s in sets()}
    if bad := [n for n in names if n not in known]:
        raise SystemExit(f"unknown slot(s): {bad}; `list` names them")
    return [known[n] for n in names]


def painted_colour(s: dict) -> bool:
    """True when the picture carries its own colours (droid_text.py gives them); False when it is grey because droids of
    several colours share it."""
    return bool(TEXT[s["tex"]][2]) if s["tex"] in TEXT else len(s["colours"]) == 1


def words(s: dict) -> str:
    _, form, colour = TEXT[s["tex"]]
    return f"{form}, in {colour}" if painted_colour(s) and colour else form


# ------------------------------------------------------------------------------------------------- size of a picture
def head_beside(tex: str) -> str:
    """The head picture that ships beside a body picture; `tex` itself for a droid of one whole picture."""
    return tex.replace("/Body/Naked_Male", "/Head/Head") if "/Body/" in tex else re.sub(r"_body$", "_head", tex)


def donor_alpha(s: dict, f: str):
    """The outline of the shipped droid on the 512 px pawn canvas, its head stacked on its body as the game does."""
    import numpy as np
    from PIL import Image

    def load(tex):
        im = Image.open(W.outline_of(TEX / f"{tex}_{f}.png")).convert("RGBA").getchannel("A").resize((CANVAS, CANVAS))
        return np.asarray(im, dtype=np.float32) / 255.0
    body = load(s["tex"])
    name = s["head"]
    if not name and (was := head_beside(s["tex"])) != s["tex"]:     # wired already: its def names no head, the kept outline has one
        kept = W.data() / "outline" / (TEX / f"{was}_{f}.png").relative_to(REPO)
        name = was if kept.is_file() else None
    if not name:
        return body
    head = W._shift(load(name)[..., None], HEAD_EAST if f == "east" else 0, -HEAD_UP)[..., 0]
    return np.maximum(body, head)


def box(alpha):
    import numpy as np
    y, x = np.nonzero(alpha > 0.12)
    return int(x.min()), int(y.min()), int(x.max()) + 1, int(y.max()) + 1


def fit_set(drawn: dict, donor: dict) -> dict:
    """{facing: picture}: a droid is equally tall from every side, so every view gets one height, the shipped droid's, and
    stands on its ground line; the set is drawn smaller when a view would be too wide."""
    import numpy as np
    from PIL import Image
    old = {f: box(a) for f, a in donor.items()}
    cut = {}
    for f, im in drawn.items():
        im = W.without_crumbs(im)
        x0, y0, x1, y1 = box(im[..., 3])
        cut[f] = Image.fromarray((np.clip(im[y0:y1, x0:x1], 0, 1) * 255 + 0.5).astype(np.uint8))
    tall = float(np.median([b[3] - b[1] for b in old.values()]))
    ground = min(float(np.median([b[3] for b in old.values()])), CANVAS - MARGIN)
    widest = min(WIDER * max(b[2] - b[0] for b in old.values()), CANVAS - 2 * MARGIN)
    tall = min([tall, ground - MARGIN] + [widest * c.height / c.width for c in cut.values()])
    out = {}
    for f, c in cut.items():
        c = c.resize((max(round(c.width * tall / c.height), 1), max(round(tall), 1)), Image.LANCZOS)
        mid = (old[f][0] + old[f][2]) / 2
        x = min(max(round(mid - c.width / 2), MARGIN), CANVAS - MARGIN - c.width)
        im = Image.new("RGBA", (CANVAS, CANVAS))
        im.paste(c, (x, round(ground) - c.height))
        out[f] = np.asarray(im, dtype=np.float32) / 255.0
    return out


def neutral(views: dict, donor: dict) -> dict:
    """The views of a droid that the game tints: plating in neutral grey (a warm side view and a cold front would change
    shade as the droid turns), at one gain for the set that makes it as light as the shipped one. Lights keep their colour."""
    import numpy as np

    def lit(pics):
        return float(np.percentile(np.concatenate([(a[..., :3] @ LUMA)[a[..., 3] > 0.8] for a in pics]), 95))
    gain = min(max(lit(donor.values()) / max(lit(views.values()), 0.01), 1.0), 1.5)
    out = {}
    for f, a in views.items():
        a = a.copy()
        rgb = a[..., :3]
        hue = np.clip((rgb.max(-1) - rgb.min(-1) - 0.18) / 0.12, 0, 1)[..., None]      # painted greys stay under 0.12
        a[..., :3] = np.clip((rgb @ LUMA)[..., None] * gain, 0, 1) * (1 - hue) + rgb * hue
        out[f] = a
    return out


def game_preview(s: dict, files: dict, out: Path) -> Path:
    """A vanilla person, then the droid's three views, at the size the game draws them; one row per colour it comes in."""
    import numpy as np
    from PIL import Image
    colours = [WHITE] if painted_colour(s) else s["colours"][:4]
    cell, person = 420, round(420 * 1.5 / max(s["size"] * 1.5, 1.5))
    sheet = Image.new("RGB", (cell * 4, cell * len(colours)), (120, 107, 84))

    def put(im, x, y, px):
        im = Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)).resize((px, px), Image.LANCZOS)
        sheet.paste(im, (x + (cell - px) // 2, y + (cell - px) // 2), im)
    for j, c in enumerate(colours):
        put(W.vanilla("Bodies/Naked_Male_south.png"), 0, j * cell + 30, person)
        put(W._shift(W.vanilla("Heads/Male/Male_Average_Normal_south.png"), 0, -HEAD_UP), 0, j * cell + 30, person)
        for i, f in enumerate(FACINGS, 1):
            im = W._rgba(files[f])
            im[..., :3] *= np.array(c, np.float32) / 255
            put(im, i * cell, j * cell + 30, round(person * s["size"]))
    q = out / "game.png"
    sheet.save(q)
    return q


# ------------------------------------------------------------------------------------------- queue, judge and install
def job_base(s: dict, rnd: int) -> str:
    return f"swdroid_{s['slot']}_v{rnd}"


def prompt_for(s: dict) -> str:
    return " ".join((FRAME.format(what=words(s)), STYLE, "Painted in full natural colour, rich but matte." if painted_colour(s) else GREY))


def row_for(s: dict, rnd: int, fix: str = "", priority: int = 30) -> dict:
    return dict(id=job_base(s, rnd), rimflow_item_id=W.ITEM, prompt=prompt_for(s) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=list(FACINGS), priority=priority, background="transparent",
                target_def=s["races"][0], target_texpath=s["tex"], install_to=f"{s['mod']}/Textures/{s['tex']}_{{facing}}.png",
                biome_neutral=True, drawsize=s["size"],
                oversize_reason="droids draw on the 1.5-cell pawn mesh; the redrawn people sets are 512 px",
                style_notes="One robot, no weapon in its hands. Realistic painted rendering, soft painted edges, never cartoonish, no outlines.")


def data() -> Path:
    p = D.data().parent / "droids"
    for n in ("renders", "fit", "specs"):
        (p / n).mkdir(parents=True, exist_ok=True)
    return p


def renders(s: dict, rnd: int) -> dict:
    return {f: data() / "renders" / f"{job_base(s, rnd)}_{f}.png" for f in FACINGS}


def canon_picture(s: dict) -> Path | None:
    """The canon folder's own picture of the droid (its infobox picture first)."""
    slug = TEXT[s["tex"]][0]
    pics = [p for p in sorted((CANON / slug).glob("wookieepedia_*")) if p.suffix in (".png", ".jpg")] if slug else []
    return next((p for p in pics if "infobox" in p.name), pics[0] if pics else None)


def canon_card(s: dict) -> dict | None:
    """The canon lines a droid's card answers. What the picture cannot carry moves to Engine limits with the reason: the
    colours of a greyscale picture, and a line about another variant of the droid."""
    sys.path.insert(0, str(D.ART_EVAL))
    import cards as C
    slug = TEXT[s["tex"]][0]
    c = C.canon_for(f"RSW_{slug}") if slug else None
    if not c:
        return None
    must, lim = [], list(c.get("engine_limits") or [])
    for line in c["must_show"]:
        other = next((v for k, v in VARIANTS.items() if k in line and v not in s["slot"]), None)
        if other or "Sharpshooter" in s["slot"] and line.startswith(NOT_SHARPSHOOTER):
            lim.append(f"(another variant of this droid) {line}")
        elif not painted_colour(s) and line.upper().startswith("FINISH"):
            lim.append(f"(the picture is grey and the game multiplies it by the droid's colour) {line}")
        else:
            must.append(line)
    lim.append("(pawn form) the droid is drawn 60 to 100 pixels tall beside people with big heads: a large head, a stout body, short thick "
               "legs and simplified small parts are the game's form, even where canon says tall, thin or small-headed, and any "
               "weapon it carries is drawn by the game")
    return dict(c, must_show=must, engine_limits=lim)


def cmd_list(a) -> int:
    rows = owed()
    for s in rows:
        print(f"{s['reach']:5.1f} {'colour' if painted_colour(s) else 'tinted'} {'body+head' if s['head'] else 'whole    '} {s['slot']:34} {s['label']}")
    print(f"{len(rows)} droids still on a donor's picture; undescribed: {undescribed()}")
    return 0


def cmd_file(a) -> int:
    if a.from_run:
        a.slots = a.slots or [k.removeprefix("swdroid_") for k, r in W.last_decisions(a.from_run).items() if r["decision"] == "REGEN"]
        if not a.slots:
            print("no REGEN in", a.from_run)
            return 0
    fix = lambda s: a.fix or (D.judge_fix(a.from_run, f"swdroid_{s['slot']}") if a.from_run else "")  # noqa: E731
    rows = [row_for(s, a.round, fix(s), min(a.priority + i // 4, 90)) for i, s in enumerate(by_name(a.slots)[:a.cap])]
    return W.send_rows(rows, f"droids_v{a.round}_{len(rows)}.json", a.dry_run)


def cmd_fetch(a) -> int:
    return W.fetch_renders([p.stem for s in by_name(a.slots) for p in renders(s, a.round).values()], data() / "renders")


def cmd_spec(a) -> int:
    import numpy as np
    from PIL import Image
    n = 0
    for s in by_name(a.slots):
        got = renders(s, a.round)
        if not all(p.is_file() for p in got.values()):
            continue
        out = data() / "fit" / s["slot"] / f"v{a.round}"
        out.mkdir(parents=True, exist_ok=True)
        files, drawn = {}, {f: W._rgba(p) for f, p in got.items()}
        if not painted_colour(s):
            drawn = neutral(drawn, {f: W._rgba(W.outline_of(TEX / f"{s['tex']}_{f}.png")) for f in FACINGS})
        for f, im in fit_set(drawn, {f: donor_alpha(s, f) for f in FACINGS}).items():
            files[f] = out / f"{f}.png"
            Image.fromarray((np.clip(im, 0, 1) * 255 + 0.5).astype(np.uint8)).save(files[f])
        subj = f"swdroid_{s['slot']}"
        sp = dict(template="droid", module="droid", subject=subj, candidate=f"r{a.round}", label=s["label"], tinted=not painted_colour(s),
                  owner_kept=False, kept_install=[], artpipe_job=job_base(s, a.round), description=words(s),
                  images=dict({f: str(p) for f, p in files.items()}, assembled=[str(game_preview(s, files, out))]),
                  target_texpath=s["tex"], previous_prompt=prompt_for(s), pictures={p.name: D.sha(p) for p in files.values()},
                  provenance=f"{W.ITEM}: our drawing, artpipe job {job_base(s, a.round)}, sized by droid_redraw.py")
        if canon := canon_card(s):
            sp["canon"] = canon
        if pic := canon_picture(s):
            sp["images"]["canon_pictures"] = [str(pic)]
        (data() / "specs" / f"{subj}.spec.json").write_text(json.dumps(sp, indent=1))
        print(subj)
        n += 1
    print(f"{n} spec(s) written", file=sys.stderr)
    return 0


def cmd_judge(a) -> int:
    specs = [p for s in by_name(a.slots) if (p := data() / "specs" / f"swdroid_{s['slot']}.spec.json").is_file()]
    if not specs:
        print("no specs")
        return 2
    return subprocess.run([sys.executable, "runner.py", "run", "--spec", *map(str, specs), "--run-id", a.run_id, "--record"],
                          cwd=D.ART_EVAL, timeout=6 * 3600).returncode     # hang guard: 1-3 min per droid


def install_plan(s: dict, sp: dict) -> list[tuple]:
    """[(texture path under Textures, file)]: the three views, the lone picture (the front), and a mirrored side view where the
    set has its own west. Raises when a file is not the one the verdict judged."""
    from PIL import Image, ImageOps
    d = Path(sp["images"]["south"]).parent
    for f in FACINGS:
        if D.sha(d / f"{f}.png") != sp["pictures"].get(f"{f}.png"):
            raise ValueError(f"{f}.png changed after the verdict")
    have, plan = pictures(s), [(f"{s['tex']}_{f}.png", d / f"{f}.png") for f in FACINGS]
    if "west" in have:
        ImageOps.mirror(Image.open(d / "east.png")).save(d / "west.png")
        plan.append((f"{s['tex']}_west.png", d / "west.png"))
    return plan + ([(f"{s['tex']}.png", d / "south.png")] if "" in have else [])


def cmd_install(a) -> int:
    return W.install_runs(a.runs, {f"swdroid_{s['slot']}": s for s in sets()}, data() / "specs", install_plan, a.dry_run)


def redrawn(table: dict) -> dict:
    """{body picture: "colour" | "tinted"} of every droid whose picture is ours now; an entry of `table` stays as it is."""
    donor = W.donor_shas()
    return {**{s["tex"]: "colour" if painted_colour(s) else "tinted" for s in sets()
               if s["tex"] in TEXT and not any(D.sha(p) in donor for p in pictures(s).values())}, **table}


def unused(table, all_heads: bool = False) -> list[Path]:
    """The colour masks and head pictures of the droids in `table` that no def names any more (all_heads: named or not)."""
    named = set() if all_heads else {(e.text or "").strip() for x in (REPO / MOD).rglob("*.xml") for e in ET.parse(x).getroot().iter()}
    out = []
    for tex in table:
        stem, folder = tex.split("/")[-1], (TEX / tex).parent
        out += [p for f in FACINGS + ("west",) for n in (f"{stem}_{f}m", f"{stem}mask_{f}", f"{stem}_mask_{f}")
                if (p := folder / f"{n}.png").is_file()]
        head = head_beside(tex)
        if head != tex and head not in named:
            hd, hs = (TEX / head).parent, head.split("/")[-1]
            out += [p for p in sorted(hd.glob("*.png")) if re.fullmatch(rf"{hs}(mask)?(_(south|east|north|west)m?)?", p.stem)]
    return out


def cmd_wire(a) -> int:
    old = json.loads(WHOLE.read_text())
    table = redrawn(old)
    print("\n".join(f"{t}: one whole figure, {table[t]}" for t in sorted(set(table) - set(old))) or "every redrawn droid is wired")
    if a.dry_run:
        return 0
    if table != old:
        WHOLE.write_text(json.dumps(table, indent=1, sort_keys=True) + "\n")
        r = subprocess.run([sys.executable, str(GENERATOR)], capture_output=True, text=True, timeout=600)     # hang guard: takes 2 s
        if r.returncode:
            WHOLE.write_text(json.dumps(old, indent=1, sort_keys=True) + "\n")
            print("NOT WIRED:", (r.stderr or r.stdout).strip()[-400:])
            return 1
    import artledger as L
    gone = unused(table)
    for p in gone:           # through the art ledger: archived in the store, then removed
        L.retire(p, reason="script:src/RimMandrake/Utils/art/droid_redraw.py")
    print("retired", len(gone), "masks and head pictures (art ledger)")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=cmd_list)
    for name, fn in (("file", cmd_file), ("fetch", cmd_fetch), ("spec", cmd_spec)):
        p = sub.add_parser(name)
        p.add_argument("--round", type=int, required=True)
        p.add_argument("slots", nargs="*")
        p.set_defaults(fn=fn)
        if name == "file":
            p.add_argument("--fix"); p.add_argument("--from-run", help="refile this run's REGENs"); p.add_argument("--dry-run", action="store_true")
            p.add_argument("--cap", type=int, default=None, help="file only the first N")
            p.add_argument("--priority", type=int, default=30, help="lower is drawn sooner")
    p = sub.add_parser("judge"); p.add_argument("--run-id", required=True); p.add_argument("slots", nargs="+"); p.set_defaults(fn=cmd_judge)
    p = sub.add_parser("install"); p.add_argument("--dry-run", action="store_true"); p.add_argument("runs", nargs="+"); p.set_defaults(fn=cmd_install)
    p = sub.add_parser("wire"); p.add_argument("--dry-run", action="store_true"); p.set_defaults(fn=cmd_wire)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
