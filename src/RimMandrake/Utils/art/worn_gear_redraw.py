#!/usr/bin/env python3
"""worn_gear_redraw.py — redraw the donor pictures of clothing, armour and headgear that people wear.

A worn garment is 15 pictures (Male, Female, Thin, Fat, Hulk x south, east, north) and headgear is 3; most also have an
inventory icon. The queue draws three (one individual garment: the east master and its derived south and north); `fit`
lays them onto the outline of the shipped picture of every body type, so the clothing covers the body it is worn on.

  list                 every donor slot, most-met first (people_reach.py orders the work)
  file --round N [slot ...]        file the drawing jobs on the art queue
  fetch --round N [slot ...]       copy finished drawings here
  fit --round N [slot ...]         -> <data>/fit/<slot>/ : every picture of the slot, and a worn preview
  spec / judge / install           the art-eval path (template `apparel`), then art.py install under the verdict

A slot is ours to redraw only while its installed bytes are a donor's (people_gear_provenance.json, worn_donor below).
Tusken gear is excluded: another line owns it."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import people_reach  # noqa: E402
import species_heads_redraw as D  # noqa: E402
from worn_gear_text import TEXT  # noqa: E402

REPO = D.REPO
FACINGS = D.FACINGS
BODIES = ("Male", "Female", "Thin", "Fat", "Hulk")
ITEM = "RIMMANDRAKE_FEED_ART_QUEUE_WITH_WEAK_PEOPLE_AND_GEAR"
PROVENANCE = HERE / "people_gear_provenance.json"
NOT_OURS = ("usken",)
SOLID_MIN = 0.80        # below it a garment is a harness (straps, an open vest): its rows have no one span to stretch
CHROMA_COLOUR = 0.06    # a donor picture above it is painted in colour and drawn untinted
CANVAS = 512

STYLE = ("A hand-painted oil illustration in the manner of vanilla RimWorld pawn art: broad matte painted value planes "
         "with soft visible brushstrokes that follow the folds and plates, simplified detail that reads at small size, "
         "softly blended painted edges, soft light from the upper left.")
GREY = ("Painted in neutral greyscale values only, the main material pale and near-white with soft mid-grey shading and "
        "its fittings darker grey, every surface free of hue, because the game multiplies the picture by the material's "
        "colour.")
COLOUR = "Painted in full natural colour, rich but matte."
BODY = ("A RimWorld worn-clothing texture for the game's apparel layer: {what}. It is shown exactly as the game wears it, "
        "an empty garment that keeps its worn shape: one compact torso shell from the shoulders to the hips, rounded at "
        "the shoulders, about as wide as three quarters of its height, its outline one simple smooth closed shape. "
        "Everything that is a person is empty transparent background: head, neck, arms, hands and legs are drawn by the "
        "game. The garment ends at the shoulder seams and at the hips. At the neck the dark inside of the collar shows.")
OPEN = ("A RimWorld worn-gear texture for the game's apparel layer: {what}. It is shown exactly as the game wears it, "
        "empty, hanging in its worn shape as if on an invisible torso from the shoulders to the hips. Every gap in it is "
        "empty transparent background, and so is everything that is a person: the game draws the wearer underneath.")
HEAD = ("A RimWorld worn-headgear texture for the game's headgear layer: {what}. It is shown exactly as the game wears "
        "it, empty, in its worn shape as if on an invisible head. Everything that is a person is empty transparent "
        "background: any opening for the face shows clean through, with no face, no hair and no neck; the game draws "
        "the wearer underneath.")


def key_of(worn: str) -> str:
    parts = worn.removeprefix("SWApparel/").split("/")
    if len(parts) > 1 and (parts[-1].lower() == "apparel" or parts[-1] == parts[-2]
                           or "Immortalus_SithLords" in parts and parts[-1] not in ("hood", "mask")):
        parts = parts[:-1]
    return "/".join(parts)


def slots() -> list[dict]:
    """Every worn texture set of ours that a def points at, most-met first."""
    defs = people_reach.defs()
    reach = people_reach.apparel(defs)
    out = {}
    for name, d in defs.of_type("ThingDef").items():
        worn = defs.text(d, "apparel/wornGraphicPath")
        if not worn or any(x in worn for x in NOT_OURS):
            continue
        mod = "/".join(defs.defs[("ThingDef", name)][1].relative_to(REPO).parts[:3])
        tex = REPO / mod / "Textures"
        kind = ("body" if (tex / f"{worn}_Male_south.png").is_file() else
                "head" if (tex / f"{worn}_south.png").is_file() else None)
        if kind is None:            # the game's own picture or another mod's
            continue
        s = out.setdefault((mod, worn), dict(
            mod=mod, worn=worn, kind=kind, reach=0.0, defs=[], label=defs.text(d, "label"), icons=[],
            desc=defs.text(d, "description").split("\\n")[0].split("\n")[0]))
        s["reach"] += reach[name]
        s["defs"].append(name)
        icon = defs.text(d, "graphicData/texPath")
        if icon and icon not in s["icons"] and (tex / f"{icon}.png").is_file():
            s["icons"].append(icon)
    res = sorted(out.values(), key=lambda s: (-s["reach"], s["worn"]))
    for s in res:
        s["key"] = key_of(s["worn"])
        s["slot"] = re.sub(r"\W+", "_", s["key"])
    names = [s["slot"] for s in res]
    if len(set(names)) != len(names):
        raise SystemExit(f"two worn sets share a slot name: {sorted({n for n in names if names.count(n) > 1})}")
    return res


def pictures(s: dict) -> dict:
    """{(body or '', facing): path} of the slot's installed worn pictures."""
    tex = REPO / s["mod"] / "Textures"
    return {(b, f): tex / f"{s['worn']}{'_' + b if b else ''}_{f}.png"
            for b in (BODIES if s["kind"] == "body" else ("",)) for f in FACINGS}


def donor_shas() -> set:
    return {r["sha"] for r in json.loads(PROVENANCE.read_text())["rows"]}


def worn_donor(s: dict, donor: set) -> bool:
    """True while a picture the slot shows is still a donor's byte for byte."""
    return any(p.is_file() and D.sha(p) in donor for p in pictures(s).values())


def owed(donor: set | None = None) -> list[dict]:
    donor = donor_shas() if donor is None else donor
    return [s for s in slots() if worn_donor(s, donor)]


def by_name(names) -> list[dict]:
    allv = slots()
    if not names:
        return owed()
    known = {s["slot"]: s for s in allv}
    bad = [n for n in names if n not in known]
    if bad:
        raise SystemExit(f"unknown slot(s): {bad}; `list` names them")
    return [known[n] for n in names]


# ------------------------------------------------------------------------------------------------- shape of a picture
def _rgba(p):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(p).convert("RGBA"), dtype=np.float32) / 255.0


def spans(alpha, thr=0.12):
    """(top, bottom, left[], right[]) of the opaque part, one left and right per row from top to bottom inclusive."""
    import numpy as np
    m = alpha > thr
    rows = np.flatnonzero(m.any(1))
    if not len(rows):
        raise ValueError("an empty picture has no outline")
    t, b = int(rows[0]), int(rows[-1])
    sub = m[t:b + 1]
    has = sub.any(1)
    left = np.where(has, sub.argmax(1), 0).astype(float)
    right = np.where(has, sub.shape[1] - 1 - sub[:, ::-1].argmax(1), 0).astype(float)
    idx = np.arange(len(sub))
    if not has.all():           # a gap between two parts: carry the outline across it
        left = np.interp(idx, idx[has], left[has])
        right = np.interp(idx, idx[has], right[has])
    return t, b, left, right


def solidity(alpha) -> float:
    t, b, left, right = spans(alpha)
    return float((alpha[t:b + 1] > 0.12).sum() / (right - left + 1).sum())


def is_open(s: dict) -> bool:
    """A harness, an open vest, a cloak: something with the wearer visible through it."""
    if s["kind"] == "head":
        return False
    return solidity(_rgba(pictures(s)[("Male", "south")])[..., 3]) < SOLID_MIN


def coloured(s: dict) -> bool:
    """Painted in its own colours, so the game does not tint it: most of the shipped picture has hue, or is one of the
    named lords' outfits (black cloth has no hue to measure)."""
    import numpy as np
    if "Immortalus_SithLords" in s["worn"]:
        return True
    a = _rgba(next(iter(pictures(s).values())))
    px = a[a[..., 3] > 0.5][:, :3]
    return bool(len(px)) and float(np.median(px.max(1) - px.min(1))) > CHROMA_COLOUR


def _smooth(v, w):
    import numpy as np
    k = np.ones(w) / w
    return np.convolve(np.pad(v, w // 2, mode="edge"), k, mode="valid")[:len(v)]


def lay(src, donor_alpha, solid: bool):
    """`src` (RGBA 0..1) resampled onto the outline of `donor_alpha`: its box, and for a solid garment every row's span."""
    import numpy as np
    n_out, m_out = donor_alpha.shape
    st, sb, sl, sr = spans(src[..., 3])
    dt, db, dl, dr = spans(donor_alpha)
    pre = src.copy()
    pre[..., :3] *= pre[..., 3:]
    out = np.zeros((n_out, m_out, 4), np.float32)
    if solid:
        sl, sr, dl, dr = (_smooth(v, 9) for v in (sl, sr, dl, dr))
    else:
        sl[:], sr[:], dl[:], dr[:] = sl.min(), sr.max(), dl.min(), dr.max()
    xs = np.arange(m_out, dtype=np.float32)
    cols = np.arange(src.shape[1])
    for y in range(dt, db + 1):
        v = (y - dt) / max(db - dt, 1) * (sb - st)
        i = min(int(v), sb - st)
        j, w = min(i + 1, sb - st), v - i
        a, b = sl[i] * (1 - w) + sl[j] * w, sr[i] * (1 - w) + sr[j] * w
        l, r = dl[y - dt], dr[y - dt]
        x = a + (xs - l) / max(r - l, 1.0) * (b - a)
        row = pre[st + i] * (1 - w) + pre[st + j] * w
        for c in range(4):
            out[y, :, c] = np.interp(x, cols, row[:, c], left=0, right=0)
    al = np.clip(out[..., 3:], 0, 1)
    out[..., :3] = np.where(al > 1e-4, out[..., :3] / np.maximum(al, 1e-4), 0)
    return np.clip(out, 0, 1)


def face_hole(donor_alpha):
    """The see-through opening of headgear in the shipped picture (0..1, soft edge): transparent and enclosed by the
    outline, or open only downwards. The redraw must be open there or the wearer's face disappears."""
    import numpy as np
    from PIL import Image, ImageFilter
    t, b, left, right = spans(donor_alpha)
    xs = np.arange(donor_alpha.shape[1])
    inside = np.zeros_like(donor_alpha, bool)
    for y in range(t, b + 1):
        inside[y] = (xs > left[y - t]) & (xs < right[y - t])
    hole = inside & (donor_alpha < 0.12)
    if hole.sum() < 0.01 * inside.sum():
        return np.zeros_like(donor_alpha)
    im = Image.fromarray((hole * 255).astype("uint8")).filter(ImageFilter.GaussianBlur(1.5))
    return np.asarray(im, dtype=np.float32) / 255.0


def fit_picture(src, donor, solid: bool, head: bool):
    out = lay(src, donor[..., 3], solid)
    if head:
        out[..., 3] *= 1 - face_hole(donor[..., 3])
    return out


def coverage(out, donor) -> float:
    """The part of the shipped picture's opaque area that the redraw also covers."""
    d = donor[..., 3] > 0.5
    return float((out[..., 3][d] > 0.5).mean())


# --------------------------------------------------------------------------------------------------------- the queue
def job_base(s: dict, rnd: int) -> str:
    return f"wgear_{s['slot']}_v{rnd}"


def prompt_for(s: dict) -> str:
    what = TEXT.get(s["key"]) or f"{s['label']}: {s['desc']}".rstrip(". ")
    frame = HEAD if s["kind"] == "head" else OPEN if is_open(s) else BODY
    return " ".join((frame.format(what=what), COLOUR if coloured(s) else GREY, STYLE))


def row_for(s: dict, rnd: int, fix: str = "", priority: int = 35) -> dict:
    tail = "_Male_{facing}.png" if s["kind"] == "body" else "_{facing}.png"
    return dict(id=job_base(s, rnd), rimflow_item_id=ITEM, prompt=prompt_for(s) + (f" {fix}" if fix else ""),
                canvas_w=CANVAS, canvas_h=CANVAS, facings=list(FACINGS), priority=priority, background="transparent",
                target_def=s["defs"][0], target_texpath=s["worn"],
                install_to=f"{s['mod']}/Textures/{s['worn']}{tail}", biome_neutral=True, drawsize=1.0,
                oversize_reason="worn textures draw on the 1.5-cell pawn mesh; the shipped sets are 512 px",
                style_notes=("An empty garment, never a person or a mannequin. Realistic painted rendering, soft painted "
                             "edges, never cartoonish, no outlines."))


def cmd_list(a) -> int:
    donor = donor_shas()
    rows = [s for s in slots() if a.all or worn_donor(s, donor)]
    for s in rows:
        print(f"{s['reach']:6.1f} {s['kind']} {s['slot']:55} {s['label']}")
    print(f"{len(rows)} worn sets" + ("" if a.all else " still on donor pictures"))
    return 0


def cmd_file(a) -> int:
    rows = [row_for(s, a.round, a.fix or "", a.priority) for s in by_name(a.slots)[:a.cap]]
    name = f"worn_v{a.round}_{len(rows)}.json"
    r = D.remote(f"mkdir -p {D.REMOTE_ROWS} && cat > {D.REMOTE_ROWS}/{name}", json.dumps(rows))
    if r.returncode:
        print("COULD NOT SEND rows to Archmagi:", r.stderr.strip()[-300:])
        return 2
    r = D.remote(f"cd {D.REMOTE_CLONE} && python3 src/RimMandrake/Utils/artpipe/fill_queue.py --input "
                 f"{D.REMOTE_ROWS}/{name}" + (" --dry-run" if a.dry_run else ""))
    print((r.stdout + r.stderr).strip()[-4000:])
    return r.returncode


def data() -> Path:
    p = D.data().parent / "worn_gear"
    p.mkdir(exist_ok=True)
    return p


def renders(s: dict, rnd: int) -> dict:
    return {f: data() / "renders" / f"{job_base(s, rnd)}_{f}.png" for f in FACINGS}


def cmd_fetch(a) -> int:
    out = data() / "renders"
    out.mkdir(exist_ok=True)
    want = [p.stem for s in by_name(a.slots) for p in renders(s, a.round).values()]
    st = D.queue_states(want)
    get = [i for i in want if st[i] == "done" and not (out / f"{i}.png").is_file()]
    for k in range(0, len(get), 40):
        names = " ".join(f"{i}/{i}.png" for i in get[k:k + 40])
        r = subprocess.run(D.ARCHMAGI + [f"tar -C {D.REMOTE_QUEUE}/_artsrc -cf - {names}"], capture_output=True, timeout=600)
        if r.returncode or not r.stdout:
            print("COULD NOT FETCH:", r.stderr.decode(errors="replace").strip()[-300:])
            return 2
        subprocess.run(["tar", "-C", str(out), "--strip-components=1", "-xf", "-"], input=r.stdout, check=True)
    states = {}
    for i in want:
        states[st[i]] = states.get(st[i], 0) + 1
    print(f"fetched {len(get)}; {sum((out / f'{i}.png').is_file() for i in want)} of {len(want)} here; queue {states}")
    return 0


def fit_slot(s: dict, rnd: int) -> dict:
    """{(body, facing): fitted file} plus the icon, under <data>/fit/<slot>/v<rnd>/. Raises when a drawing is missing."""
    import numpy as np
    from PIL import Image
    src = {f: _rgba(p) for f, p in renders(s, rnd).items()}
    out = data() / "fit" / s["slot"] / f"v{rnd}"
    out.mkdir(parents=True, exist_ok=True)
    solid = s["kind"] == "body" and not is_open(s)
    res, cover = {}, {}
    for (b, f), p in pictures(s).items():
        donor = _rgba(D_SOURCE(p))
        im = fit_picture(src[f], donor, solid, s["kind"] == "head")
        cover[f"{b}{'_' if b else ''}{f}"] = round(coverage(im, donor), 3)
        q = out / f"{b}{'_' if b else ''}{f}.png"
        Image.fromarray((im * 255 + 0.5).astype(np.uint8)).save(q)
        res[(b, f)] = q
    (out / "coverage.json").write_text(json.dumps(cover))
    return res


def D_SOURCE(p: Path) -> Path:
    """The outline to fit to: the shipped picture as the repo first carried it (kept beside the fits, because an install
    replaces the file and a second round must still fit the original outline)."""
    keep = data() / "outline" / p.relative_to(REPO)
    if not keep.is_file():
        keep.parent.mkdir(parents=True, exist_ok=True)
        keep.write_bytes(p.read_bytes())
    return keep


def cmd_fit(a) -> int:
    bad = 0
    for s in by_name(a.slots):
        if not all(p.is_file() for p in renders(s, a.round).values()):
            continue
        res = fit_slot(s, a.round)
        c = json.loads((next(iter(res.values())).parent / "coverage.json").read_text())
        worst = min(c, key=c.get)
        print(f"{s['slot']:45} {len(res)} pictures, least coverage {c[worst]:.2f} ({worst})")
        bad += c[worst] < 0.85
    print(f"{bad} slot(s) cover less than 0.85 of an outline")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("list"); p.add_argument("--all", action="store_true"); p.set_defaults(fn=cmd_list)
    for name, fn in (("file", cmd_file), ("fetch", cmd_fetch), ("fit", cmd_fit)):
        p = sub.add_parser(name)
        p.add_argument("--round", type=int, required=True)
        p.add_argument("slots", nargs="*")
        p.set_defaults(fn=fn)
        if name == "file":
            p.add_argument("--fix"); p.add_argument("--dry-run", action="store_true")
            p.add_argument("--cap", type=int, default=None, help="file only the first N")
            p.add_argument("--priority", type=int, default=35, help="lower is drawn sooner (heads are 30)")
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
