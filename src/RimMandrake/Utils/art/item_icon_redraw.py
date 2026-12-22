#!/usr/bin/env python3
"""item_icon_redraw.py — redraw the donor pictures of items as they lie on the ground and stand in every list: medicine,
implants, crystals, droid parts, resources. A set is one item. Where the game shows a pile that grows with the count
(Graphic_StackCount), one unit is drawn and the piles are laid from copies of it, so they always match.

  list                             every item still on a donor's picture
  file --round N [--from-run RUN | --fix TEXT] [slot ...]     file the drawing jobs on the art queue
  fetch / spec --round N [slot ...]    copy finished drawings here; fit them and write the judge's specs
  judge --run-id RUN slot ...      the art-eval path (template `item`)
  install [--dry-run] RUN ...      art.py install under the verdicts

Weapons (carried_gear_redraw.py) and the icons a worn set repaints (worn_gear_redraw.py) are not items here."""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import carried_gear_redraw as C  # noqa: E402
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402
from item_icon_text import TEXT, text_for  # noqa: E402,F401

REPO, CANVAS, PREFIX = D.REPO, 512, "gicon_"
BEASTS = ("SWBestiary", "NunaArtOverride", "AnoobaArtOverride")      # creature mods: the biome audit walks them
NOT_ITEMS = ("Building", "Bullet", "Projectile", "Mote", "Filth", "Skyfaller")      # parents of defs that are no item
FRAME = ("A RimWorld item icon: {what}. The object alone as it lies on the ground, no hand and no person, filling most of the "
         "canvas, centred, every part inside the frame, on a fully transparent background.")
NEUTRAL = " Painted only in neutral greys from near-white to dark: the game multiplies its colour in."
# where the copies of one unit stand in a pile of n, in widths and heights of the unit, back to front
PILES = {1: ((0, 0),), 2: ((-0.3, -0.2), (0.3, 0.2)), 3: ((0, -0.36), (-0.36, 0.1), (0.36, 0.24)),
         4: ((-0.3, -0.36), (0.36, -0.3), (-0.36, 0.2), (0.3, 0.3)),
         5: ((-0.3, -0.42), (0.36, -0.36), (0, 0), (-0.36, 0.3), (0.36, 0.36)),
         6: ((-0.36, -0.42), (0.3, -0.46), (-0.3, -0.04), (0.36, -0.02), (-0.36, 0.36), (0.3, 0.42))}


def slots() -> list[dict]:
    """Every item of ours whose def shows a picture of ours, families together."""
    defs, out = people_reach.defs(), {}
    taken = {(s["mod"], i) for s in W.slots() for i in s["icons"]} | {(s["mod"], s["tex"]) for s in C.slots()}
    for name, d in defs.of_type("ThingDef").items():
        tex, kind = defs.text(d, "graphicData/texPath"), defs.text(d, "graphicData/graphicClass")
        if not tex or kind not in ("Graphic_Single", "Graphic_StackCount") or not defs.text(d, "label"):
            continue
        if any(defs.first(d, x) is not None for x in ("building", "projectile", "mote")) or any(
                w in (e.get("ParentName") or "") for e in defs.chain(d) for w in NOT_ITEMS):
            continue
        mod = "/".join(defs.defs[("ThingDef", name)][1].relative_to(REPO).parts[:3])
        root = REPO / mod / "Textures"
        if not mod.startswith(C.MODS) or mod.split("/")[-1] in BEASTS or any(x in tex for x in C.NOT_OURS) or (mod, tex) in taken:
            continue
        pics = ([tex] if (root / f"{tex}.png").is_file() else []) if kind == "Graphic_Single" else [
            f"{tex}/{p.stem}" for p in sorted((root / tex).glob("*.png")) if not re.search(r"(_m|m)$", p.stem)]
        if not pics:
            continue
        s = out.setdefault((mod, tex), dict(
            mod=mod, folder=tex, tex=pics[0], pics=pics, defs=[], label=defs.text(d, "label"),
            size=float((re.findall(r"[\d.]+", defs.text(d, "graphicData/drawSize")) or ["1"])[0]),
            tinted=any(defs.first(d, x) is not None for x in ("graphicData/color", "colorGenerator", "stuffCategories")),
            desc=defs.text(d, "description").split("\\n")[0].split("\n")[0]))
        s["defs"].append(name)
    res = sorted(out.values(), key=lambda s: (len(s["pics"]) == 1, s["mod"], s["folder"]))
    for s in res:
        s["slot"] = re.sub(r"\W+", "_", "_".join(s["folder"].split("/")[-2:]))
        s["key"] = s["folder"]
    low = [s["slot"].lower() for s in res]
    if len(set(low)) != len(low):
        raise SystemExit(f"two items share a slot name: {sorted({n for n in low if low.count(n) > 1})}")
    return res


def picture(s: dict, tex: str) -> Path:
    return REPO / s["mod"] / "Textures" / f"{tex}.png"


def owed() -> list[dict]:
    donor = W.donor_shas()
    return [s for s in slots() if any(D.sha(picture(s, t)) in donor for t in s["pics"])]


def undescribed() -> list[str]:
    return [s["slot"] for s in owed() if not text_for(s["key"])]


def by_name(names) -> list[dict]:
    if not names:
        return [s for s in owed() if text_for(s["key"])]
    known = {s["slot"]: s for s in slots()}
    if bad := [n for n in names if n not in known]:
        raise SystemExit(f"unknown slot(s): {bad}; `list` names them")
    return [known[n] for n in names]


def pile(unit, n: int):
    """The picture of n units: copies of `unit` (RGBA 0..1, square), all scaled alike so that the pile stays on the canvas."""
    import numpy as np
    from PIL import Image
    if n == 1:
        return unit
    im = Image.fromarray((unit * 255 + 0.5).astype(np.uint8))
    im = im.crop(C.box(unit[..., 3]))
    at = PILES[min(n, max(PILES))]
    wide = 1 + max(x for x, _ in at) - min(x for x, _ in at)
    high = 1 + max(y for _, y in at) - min(y for _, y in at)
    room = CANVAS - 2 * C.MARGIN
    k = min(1.0, room / (im.width * wide), room / (im.height * high))
    im = im.resize((max(round(im.width * k), 1), max(round(im.height * k), 1)), Image.LANCZOS)
    cx = CANVAS / 2 - im.width * (max(x for x, _ in at) + min(x for x, _ in at)) / 2
    cy = CANVAS / 2 - im.height * (max(y for _, y in at) + min(y for _, y in at)) / 2
    out = Image.new("RGBA", (CANVAS, CANVAS))
    for x, y in at:
        out.alpha_composite(im, (round(cx + x * im.width - im.width / 2), round(cy + y * im.height - im.height / 2)))
    return np.asarray(out, dtype=np.float32) / 255.0


def look(s: dict, pics: list, out: Path) -> Path:
    """Every picture of the set as it lies on the ground beside a vanilla person, at the size the game draws it."""
    import numpy as np
    from PIL import Image
    cell = 340
    sheet = Image.new("RGB", (520 + round(cell * s["size"] * 1.05) * len(pics), 620), (120, 107, 84))
    for rel, up in (("Bodies/Naked_Male_south.png", 0), ("Heads/Male/Male_Average_Normal_south.png", 0.34)):
        b = Image.fromarray((W.vanilla(rel) * 255).astype(np.uint8))
        sheet.paste(b, (0, round(90 - up * cell)), b)
    for i, p in enumerate(pics):
        q = Image.fromarray((p * 255 + 0.5).astype(np.uint8)).resize((round(cell * s["size"]),) * 2, Image.LANCZOS)
        sheet.paste(q, (500 + round(cell * s["size"] * 1.05) * i, 600 - q.height), q)
    f = out / "scale.png"
    sheet.save(f)
    return f


# ------------------------------------------------------------------------------------------- queue, judge and install
def job_base(s: dict, rnd: int) -> str:
    return f"{PREFIX}{s['slot']}_v{rnd}"


def words(s: dict) -> str:
    return f"{text_for(s['key'])}" + ("" if s["tinted"] else f", finished in {C.finish(s)}")


def prompt_for(s: dict) -> str:
    return " ".join((FRAME.format(what=words(s)), C.STYLE.replace(" Painted in full natural colour, rich but matte.", NEUTRAL) if s["tinted"] else C.STYLE))


def row_for(s: dict, rnd: int, fix: str = "", priority: int = 50) -> dict:
    return dict(id=job_base(s, rnd), rimflow_item_id=W.ITEM, prompt=prompt_for(s) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=[], priority=priority, background="transparent",
                target_def=s["defs"][0], target_texpath=s["tex"], install_to=f"{s['mod']}/Textures/{s['tex']}.png",
                biome_neutral=True, drawsize=s["size"], oversize_reason="the shipped item pictures are up to 512 px",
                style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines. One object, no writing.")


def data() -> Path:
    p = D.data().parent / "item_icons"
    for n in ("renders", "fit", "specs"):
        (p / n).mkdir(parents=True, exist_ok=True)
    return p


def render(s: dict, rnd: int) -> Path:
    return data() / "renders" / f"{job_base(s, rnd)}.png"


def fit(s: dict, rnd: int) -> list:
    """The set's pictures from its one drawing: greyscale where the game tints it, then one pile per shipped picture."""
    src = render(s, rnd)
    out = data() / "fit" / s["slot"] / f"v{rnd}"
    out.mkdir(parents=True, exist_ok=True)
    if s["tinted"]:
        grey = out / "tone.png"
        D.grey(src, grey, D.level_gain([src], min(D.peak([W.outline_of(picture(s, s["tex"]))]), D.SKIN_WHITE)))
        src = grey
    unit = C.fit_picture(W._rgba(src), W.squared(W._rgba(W.outline_of(picture(s, s["tex"])))))
    return [pile(unit, i + 1) for i in range(len(s["pics"]))]


def cmd_list(a) -> int:
    rows = owed()
    for s in rows:
        print(f"{len(s['pics'])} {'tinted' if s['tinted'] else '      '} {s['slot']:44} {s['label']}: {text_for(s['key']) and words(s)}")
    print(f"{len(rows)} items still a donor's; undescribed: {undescribed()}")
    return 0


def cmd_file(a) -> int:
    if a.from_run:
        a.slots = a.slots or [k.removeprefix(PREFIX) for k, r in W.last_decisions(a.from_run).items() if r["decision"] == "REGEN"]
        if not a.slots:
            print("no REGEN in", a.from_run)
            return 0
    fix = lambda s: a.fix or (D.judge_fix(a.from_run, PREFIX + s["slot"]) if a.from_run else "")  # noqa: E731
    rows = [row_for(s, a.round, fix(s), min(a.priority + i // 8, 90)) for i, s in enumerate(by_name(a.slots)[:a.cap])]
    return W.send_rows(rows, f"items_v{a.round}_{len(rows)}.json", a.dry_run)


def cmd_fetch(a) -> int:
    return W.fetch_renders([job_base(s, a.round) for s in by_name(a.slots)], data() / "renders")


def cmd_spec(a) -> int:
    import numpy as np
    from PIL import Image
    n = 0
    for s in by_name(a.slots):
        if not render(s, a.round).is_file():
            continue
        out, pics = data() / "fit" / s["slot"] / f"v{a.round}", fit(s, a.round)
        for i, p in enumerate(pics):        # at the shipped picture's size: 300 icons of 512 px are memory for nothing
            side = min(max(Image.open(W.outline_of(picture(s, s["pics"][i]))).width, 256), CANVAS)
            Image.fromarray((p * 255 + 0.5).astype(np.uint8)).resize((side, side), Image.LANCZOS).save(out / f"p{i}.png")
        subj = PREFIX + s["slot"]
        sp = dict(template="item", module="pile" if len(pics) > 1 else "single", subject=subj, candidate=f"r{a.round}", label=s["label"],
                  owner_kept=False, kept_install=[], artpipe_job=job_base(s, a.round), tinted=s["tinted"],
                  description=words(s) + (". It is greyscale by design: the game multiplies its colour in." if s["tinted"] else "."),
                  images=dict(single=str(out / "p0.png"), scale=str(look(s, pics, out))), target_texpath=s["tex"],
                  previous_prompt=prompt_for(s), pictures={f"p{i}.png": D.sha(out / f"p{i}.png") for i in range(len(pics))},
                  provenance=f"{W.ITEM}: our drawing, artpipe job {job_base(s, a.round)}, fitted by item_icon_redraw.py")
        (data() / "specs" / f"{subj}.spec.json").write_text(json.dumps(sp, indent=1))
        print(subj)
        n += 1
    print(f"{n} spec(s) written", file=sys.stderr)
    return 0


def cmd_judge(a) -> int:
    specs = [p for s in by_name(a.slots) if (p := data() / "specs" / f"{PREFIX}{s['slot']}.spec.json").is_file()]
    if not specs:
        print("no specs")
        return 2
    return subprocess.run([sys.executable, "runner.py", "run", "--spec", *map(str, specs), "--run-id", a.run_id, "--record"],
                          cwd=D.ART_EVAL, timeout=6 * 3600).returncode     # hang guard: 1-3 min per item


def install_plan(s: dict, sp: dict) -> list[tuple]:
    """Each picture of the item that is still a donor's, or that an earlier round of this driver put there, gets the judged
    picture of its count; any other stays as it is."""
    d, old = Path(sp["images"]["single"]).parent, W.donor_shas() | {D.sha(p) for p in (data() / "fit" / s["slot"]).glob("v*/p*.png")}
    if any(D.sha(d / n) != sha for n, sha in sp["pictures"].items()):
        raise ValueError("a picture changed after the verdict")
    return [(f"{t}.png", d / f"p{i}.png") for i, t in enumerate(s["pics"]) if D.sha(picture(s, t)) in old]


def cmd_install(a) -> int:
    return W.install_runs(a.runs, {PREFIX + s["slot"]: s for s in slots()}, data() / "specs", install_plan, a.dry_run)


def main(argv=None) -> int:
    return C.main(argv, sys.modules[__name__])


if __name__ == "__main__":
    sys.exit(main())
