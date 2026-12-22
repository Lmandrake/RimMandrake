#!/usr/bin/env python3
"""carried_gear_redraw.py — redraw the donor pictures of the weapons that people carry: one picture each, drawn at the
angle of the shipped one (the game turns it in the hand by equippedAngleOffset, so another angle points it wrong).

  list                             every weapon still on a donor's picture, most-met first
  file --round N [--from-run RUN | --fix TEXT] [slot ...]     file the drawing jobs on the art queue
  fetch / spec --round N [slot ...]    copy finished drawings here; lay them on the shipped box and write the judge's specs
  judge --run-id RUN slot ...      the art-eval path (template `weapon`)
  install [--dry-run] RUN ...      art.py install under the verdicts

The queue, judge and install steps are worn_gear_redraw.py's. Tusken weapons are excluded: another line owns them."""
from __future__ import annotations

import argparse
import json
import math
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402
from carried_gear_text import TEXT, text_for  # noqa: E402,F401

REPO, CANVAS = D.REPO, 512
# the gaffi stick is a Tusken weapon; the archotech gun is a turret's top, never carried
NOT_OURS = ("usken", "Sovereign/Stick", "OPArchotechTurretGun")
STRAP = ("Thermal_Detonator", "ECD_Grenade")    # grenades on a strap: no front end and no line to lie on
MODS = "src/RimStarWars/"
DIAGONAL = (35, 55)     # degrees of the shipped picture's long axis; the rest lie level
LONG = 3.0              # long axis over short axis: above it a small tilt of the drawing is measurable and corrected
TILT_MAX = 25
MARGIN = 10             # px left clear at the canvas edge, so a blade tip never reads as cut off
FRAME = ("A RimWorld weapon sprite: {what}. The whole weapon alone, {lie}. It fills most of the "
         "width of the canvas, centred, every part inside the frame, on a fully transparent background.")
LEVEL = "seen exactly from its side, lying level with its {front} pointing to the right edge of the canvas and its {back} at the left"
SLANT = ("seen exactly from its side, lying on the diagonal at forty-five degrees, its {front} at the upper right corner and its {back} at the lower "
         "left corner")
HUNG = "seen from the front, the strap slanting gently from the upper left down to the lower right"
STYLE = ("A hand-painted oil illustration in the manner of vanilla RimWorld item art: broad matte painted value planes with "
         "soft visible brushstrokes, worn metal with scuffed edges, simplified detail that reads at small size, softly "
         "blended painted edges, soft light from the upper left. Painted in full natural colour, rich but matte.")
HUES = ((15, "rust red"), (40, "brown orange"), (65, "brass yellow"), (95, "olive green"), (160, "green"), (195, "teal"),
        (250, "steel blue"), (290, "violet"), (335, "rose pink"), (361, "rust red"))


def slots() -> list[dict]:
    """Every weapon picture of ours that a def points at, most-met first."""
    defs, out = people_reach.defs(), {}
    reach = people_reach.weapons(defs)
    for name in reach:
        d, f = defs.defs[("ThingDef", name)]
        mod = "/".join(f.relative_to(REPO).parts[:3])
        tex = defs.text(d, "graphicData/texPath")
        if not mod.startswith(MODS) or any(x in tex for x in NOT_OURS) or not (REPO / mod / "Textures" / f"{tex}.png").is_file():
            continue
        s = out.setdefault((mod, tex), dict(
            mod=mod, tex=tex, defs=[], reach=0.0, label=defs.text(d, "label"),
            size=float((re.findall(r"[\d.]+", defs.text(d, "graphicData/drawSize")) or ["1"])[0]),
            turn=float(defs.text(d, "equippedAngleOffset") or 0),
            melee=defs.first(d, "verbs") is None, desc=defs.text(d, "description").split("\\n")[0].split("\n")[0]))
        s["defs"].append(name)
        s["reach"] += reach[name]
    res = sorted(out.values(), key=lambda s: (-s["reach"], s["tex"]))
    for s in res:
        name = s["tex"].split("/")[-1]
        s["key"] = name
        s["slot"] = ("jdsa_" if s["tex"].startswith("Things/") else "") + re.sub(r"\W+", "_", name)
    low = [s["slot"].lower() for s in res]
    if len(set(low)) != len(low):
        raise SystemExit(f"two weapons share a slot name: {sorted({n for n in low if low.count(n) > 1})}")
    return res


def shipped(s: dict) -> Path:
    return REPO / s["mod"] / "Textures" / f"{s['tex']}.png"


def owed() -> list[dict]:
    donor = W.donor_shas()
    return [s for s in slots() if D.sha(shipped(s)) in donor]


def undescribed() -> list[str]:
    return [s["slot"] for s in owed() if not text_for(s["key"])]


def by_name(names) -> list[dict]:
    if not names:
        return owed()
    known = {s["slot"]: s for s in slots()}
    if bad := [n for n in names if n not in known]:
        raise SystemExit(f"unknown slot(s): {bad}; `list` names them")
    return [known[n] for n in names]


# ------------------------------------------------------------------------------------------------- shape of a picture
def axis(alpha) -> tuple[float, float]:
    """(angle of the long axis in degrees from level, counter-clockwise, -90..90; long axis over short axis)."""
    import numpy as np
    y, x = np.nonzero(alpha > 0.3)
    w, v = np.linalg.eigh(np.cov(np.stack([x, -y]).astype(float)))
    a = math.degrees(math.atan2(v[1, 1], v[0, 1]))
    return (a + 90) % 180 - 90, math.sqrt(w[1] / max(w[0], 1e-6))


def box(alpha):
    import numpy as np
    y, x = np.nonzero(alpha > 0.12)
    return x.min(), y.min(), x.max() + 1, y.max() + 1


def slanted(s: dict) -> bool:
    return DIAGONAL[0] <= axis(W._rgba(W.outline_of(shipped(s)))[..., 3])[0] <= DIAGONAL[1]


def finish(s: dict) -> str:
    """The two main colours of the shipped picture, in words: a variant is told from its family by them."""
    import colorsys
    from collections import Counter
    a = W._rgba(W.outline_of(shipped(s)))
    px = a[a[..., 3] > 0.5][::17, :3]
    names = Counter()
    for r, g, b in px[px.max(1) > 0.16]:        # the drawn outline is black and is no finish
        h, sat, v = colorsys.rgb_to_hsv(r, g, b)
        if sat < 0.16:
            n = "near-white" if v > 0.8 else "grey steel" if v > 0.42 else "dark gunmetal"
        else:
            n = ("dark " if v < 0.35 else "pale " if sat < 0.35 and v > 0.6 else "") + next(w for top, w in HUES if h * 360 < top)
        names[n] += 1
    total = sum(names.values())
    main = [n for n, c in names.most_common(3) if c >= 0.12 * total]
    return " and ".join(main[:2]) or "dark gunmetal"


def fit_picture(src, donor):
    """`src` scaled evenly into the box of the shipped picture and centred there, a small tilt of a long weapon turned out."""
    import numpy as np
    from PIL import Image
    im = Image.fromarray((np.clip(W.without_crumbs(src), 0, 1) * 255 + 0.5).astype(np.uint8))
    want, long_ = axis(donor[..., 3])
    have, _ = axis(src[..., 3])
    turn = (want - have + 90) % 180 - 90
    if long_ >= LONG and 1 < abs(turn) <= TILT_MAX:
        im = im.rotate(turn, Image.BICUBIC, expand=True)
    im = im.crop(box(np.asarray(im)[..., 3] / 255.0))
    k = CANVAS / donor.shape[0]
    x0, y0, x1, y1 = (v * k for v in box(donor[..., 3]))
    scale = max((x1 - x0) / im.width, (y1 - y0) / im.height) if long_ < LONG else math.hypot(x1 - x0, y1 - y0) / math.hypot(*im.size)
    scale = min(scale, (CANVAS - 2 * MARGIN) / im.width, (CANVAS - 2 * MARGIN) / im.height)
    im = im.resize((max(round(im.width * scale), 1), max(round(im.height * scale), 1)), Image.LANCZOS)
    out = Image.new("RGBA", (CANVAS, CANVAS))
    x = min(max(round((x0 + x1 - im.width) / 2), MARGIN), CANVAS - MARGIN - im.width)
    y = min(max(round((y0 + y1 - im.height) / 2), MARGIN), CANVAS - MARGIN - im.height)
    out.paste(im, (x, y))
    return np.asarray(out, dtype=np.float32) / 255.0


def held_preview(s: dict, pic, out: Path) -> Path:
    """The weapon as the game draws it on a vanilla person: aimed to the right, and carried at rest facing the viewer
    (PawnRenderUtility.DrawEquipmentAiming: turned by equippedAngleOffset, and at rest by 53 degrees more)."""
    import numpy as np
    from PIL import Image
    cell = 340                                  # pixels per map cell: a pawn's 1.5-cell canvas is 512
    im = Image.fromarray((pic * 255 + 0.5).astype(np.uint8)).resize((round(cell * s["size"]),) * 2, Image.LANCZOS)
    sheet = Image.new("RGB", (1800, 900), (120, 107, 84))
    for i, (face, turn, dx, dy) in enumerate((("east", 0, 0.4, 0.0), ("south", 53, 0.0, 0.22))):
        cx, cy = 420 + 900 * i, 480
        for rel, off in ((f"Bodies/Naked_Male_{face}.png", (0, 0)), (f"Heads/Male/Male_Average_Normal_{face}.png", (0.04 if face == "east" else 0, -0.34))):
            b = Image.fromarray((W.vanilla(rel) * 255).astype(np.uint8))
            sheet.paste(b, (round(cx + off[0] * cell) - 256, round(cy + off[1] * cell) - 256), b)
        w = im.rotate(-(turn + s["turn"]), Image.BICUBIC, expand=True)       # the game turns clockwise
        sheet.paste(w, (round(cx + dx * cell - w.width / 2), round(cy + dy * cell - w.height / 2)), w)
    q = out / "held.png"
    sheet.save(q)
    return q


# ------------------------------------------------------------------------------------------- queue, judge and install
def job_base(s: dict, rnd: int) -> str:
    return f"weap_{s['slot']}_v{rnd}"


def prompt_for(s: dict) -> str:
    ends = dict(front="blade or striking end", back="grip end") if s["melee"] else dict(front="muzzle", back="grip or stock end")
    lie = HUNG if s["key"] in STRAP else (SLANT if slanted(s) else LEVEL).format(**ends)
    what = f"{text_for(s['key']) or (s['label'] + ': ' + s['desc']).rstrip('. ')}, finished in {finish(s)}"
    return " ".join((FRAME.format(what=what, lie=lie), STYLE))


def row_for(s: dict, rnd: int, fix: str = "", priority: int = 40) -> dict:
    return dict(id=job_base(s, rnd), rimflow_item_id=W.ITEM, prompt=prompt_for(s) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=[], priority=priority, background="transparent",
                target_def=s["defs"][0], target_texpath=s["tex"], install_to=f"{s['mod']}/Textures/{s['tex']}.png",
                biome_neutral=True, drawsize=s["size"], oversize_reason="most shipped weapon pictures are 512 px",
                style_notes="Realistic painted rendering, soft painted edges, never cartoonish, no outlines. One weapon, no hand.")


def data() -> Path:
    p = D.data().parent / "carried_gear"
    for n in ("renders", "fit", "specs"):
        (p / n).mkdir(parents=True, exist_ok=True)
    return p


def render(s: dict, rnd: int) -> Path:
    return data() / "renders" / f"{job_base(s, rnd)}.png"


def cmd_list(a) -> int:
    rows = owed()
    for s in rows:
        print(f"{s['reach']:6.1f} {'slant' if slanted(s) else 'level'} {s['slot']:42} {s['label']} [{finish(s)}]")
    print(f"{len(rows)} weapon pictures still a donor's; undescribed: {undescribed()}")
    return 0


def cmd_file(a) -> int:
    if a.from_run:
        a.slots = a.slots or [k.removeprefix("weap_") for k, r in W.last_decisions(a.from_run).items() if r["decision"] == "REGEN"]
        if not a.slots:
            print("no REGEN in", a.from_run)
            return 0
    fix = lambda s: a.fix or (D.judge_fix(a.from_run, f"weap_{s['slot']}") if a.from_run else "")  # noqa: E731
    rows = [row_for(s, a.round, fix(s), min(a.priority + i // 6, 90)) for i, s in enumerate(by_name(a.slots)[:a.cap])]
    return W.send_rows(rows, f"weapons_v{a.round}_{len(rows)}.json", a.dry_run)


def cmd_fetch(a) -> int:
    return W.fetch_renders([job_base(s, a.round) for s in by_name(a.slots)], data() / "renders")


def cmd_spec(a) -> int:
    import numpy as np
    from PIL import Image
    n = 0
    for s in by_name(a.slots):
        if not render(s, a.round).is_file():
            continue
        out = data() / "fit" / s["slot"] / f"v{a.round}"
        out.mkdir(parents=True, exist_ok=True)
        pic = fit_picture(W._rgba(render(s, a.round)), W._rgba(W.outline_of(shipped(s))))
        q = out / "single.png"
        Image.fromarray((pic * 255 + 0.5).astype(np.uint8)).save(q)
        subj = f"weap_{s['slot']}"
        sp = dict(template="weapon", module="melee" if s["melee"] else "ranged", subject=subj, candidate=f"r{a.round}",
                  label=s["label"], owner_kept=False, kept_install=[], artpipe_job=job_base(s, a.round),
                  description=f"{text_for(s['key']) or s['desc']}, finished in {finish(s)}. "
                              + ("It hangs from the upper left to the lower right and has no front end." if s["key"] in STRAP else
                                 "It must lie on the diagonal, front end at the upper right." if slanted(s) else
                                 "It must lie level, front end at the right."),
                  images=dict(single=str(q), scale=str(held_preview(s, pic, out))), target_texpath=s["tex"],
                  previous_prompt=prompt_for(s), pictures={"single.png": D.sha(q)},
                  provenance=f"{W.ITEM}: our drawing, artpipe job {job_base(s, a.round)}, fitted by carried_gear_redraw.py")
        (data() / "specs" / f"{subj}.spec.json").write_text(json.dumps(sp, indent=1))
        print(subj)
        n += 1
    print(f"{n} spec(s) written", file=sys.stderr)
    return 0


def cmd_judge(a) -> int:
    specs = [p for s in by_name(a.slots) if (p := data() / "specs" / f"weap_{s['slot']}.spec.json").is_file()]
    if not specs:
        print("no specs")
        return 2
    return subprocess.run([sys.executable, "runner.py", "run", "--spec", *map(str, specs), "--run-id", a.run_id, "--record"],
                          cwd=D.ART_EVAL, timeout=6 * 3600).returncode     # hang guard: 1-3 min per weapon


def install_plan(s: dict, sp: dict) -> list[tuple]:
    q = Path(sp["images"]["single"])
    if D.sha(q) != sp["pictures"]["single.png"]:
        raise ValueError("the picture changed after the verdict")
    return [(f"{s['tex']}.png", q)]


def cmd_install(a) -> int:
    return W.install_runs(a.runs, {f"weap_{s['slot']}": s for s in slots()}, data() / "specs", install_plan, a.dry_run)


def main(argv=None, m=None) -> int:
    """The command line of a one-picture driver: this module's, or that of `m`, which has the same cmd_* functions."""
    m = m or sys.modules[__name__]
    ap = argparse.ArgumentParser(description=m.__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list").set_defaults(fn=m.cmd_list)
    for name, fn in (("file", m.cmd_file), ("fetch", m.cmd_fetch), ("spec", m.cmd_spec)):
        p = sub.add_parser(name)
        p.add_argument("--round", type=int, required=True)
        p.add_argument("slots", nargs="*")
        p.set_defaults(fn=fn)
        if name == "file":
            p.add_argument("--fix"); p.add_argument("--from-run", help="refile this run's REGENs"); p.add_argument("--dry-run", action="store_true")
            p.add_argument("--cap", type=int, default=None, help="file only the first N")
            p.add_argument("--priority", type=int, default=40, help="lower is drawn sooner")
    p = sub.add_parser("judge"); p.add_argument("--run-id", required=True); p.add_argument("slots", nargs="+"); p.set_defaults(fn=m.cmd_judge)
    p = sub.add_parser("install"); p.add_argument("--dry-run", action="store_true"); p.add_argument("runs", nargs="+"); p.set_defaults(fn=m.cmd_install)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
