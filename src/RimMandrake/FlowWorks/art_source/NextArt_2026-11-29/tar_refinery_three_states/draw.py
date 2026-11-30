#!/usr/bin/env python3
"""Draw the tar refinery pristine in four facings, then Repaired, Kludged and Wrecked from the pristine pictures.

Item RIMMANDRAKE_PROVE_ONE_MACHINE_THREE_STATES_ON_TAR_REFINERY. Method (geometry.py holds the machine and the wound map):
  1. pristine <view>: one Codex $imagegen edit. Image 1 is the blockout of that facing (the camera, shape, size and place
     of every part, held by a picture); image 2 is the style source (the shipping Repaired picture for the south facing,
     the accepted pristine south for the other three).
  2. state <State> <view>: one Codex edit of the pristine picture of that facing; the prompt names only the wounds that
     the wound table lists as visible in that facing, at the table's places.
  3. compose: the edit is registered to the pristine picture and pasted back ONLY inside the table's mask for that state
     and facing, so every pixel outside a listed wound is the pristine pixel.
  4. check: each listed wound changed its region; nothing changed outside the mask (and how much the raw edit drifted
     there, which is why the paste-back exists).

    draw.py pristine <view>... | state <State> <view>... | compose | check | prompts
"""
from __future__ import annotations

import json
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
sys.path.insert(0, str(HERE))
import common as C  # noqa: E402
import geometry as G  # noqa: E402

RAW, FIN = HERE / "raw", HERE / "pictures"
SHIP = C.TEX / "Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired.png"
ROWS = json.loads((HERE / "wound_table.json").read_text()) if (HERE / "wound_table.json").exists() else []

CAM = ("Keep the canvas, the framing, the camera and the place and size of every part exactly as in image 1: orthographic, "
       "about 35 degrees above the horizon, light from overhead and in front, round tops are ellipses about 0.56 as tall "
       "as they are wide. Painterly-realistic RimWorld mod art, a few bold readable shapes, no drawn outline. Real "
       "transparent background (alpha channel), no ground, no cast shadow, no text. ")
PRISTINE = ("Pristine: newly built, clean paint, bright steel, no rust, no stains, no soot, no dents, no patches. ")
PART_WORDS = {
    "skid": "the low timber skid under the whole machine",
    **G.NAMES,
}


def part_layout(view: str) -> str:
    """Which part shows where in this facing, from the blockout's id buffer."""
    _, ids, *_ = G.render(G.PARTS, view)
    names = [p[0] for p in G.PARTS]
    my, mx = np.nonzero(ids >= 0)
    bx0, bx1, by0, by1 = mx.min(), mx.max(), my.min(), my.max()
    out = []
    for i, n in enumerate(names):
        ys, xs = np.nonzero(ids == i)
        if len(xs) < 400 or n not in PART_WORDS:
            continue
        fx = (xs.mean() - bx0) / (bx1 - bx0)
        h = "left" if fx < 0.3 else "right" if fx > 0.7 else "centre"
        col = {"skid": "brown base", "feed_tank": "black", "exchanger": "grey box", "red_vessel": "red",
               "column": "tall cream", "ladder": "brown strip", "platform": "grey ring", "overhead_pipe": "dark pipe",
               "accumulator": "pale blue-grey", "pump_box": "dark grey box", "tank_frame": "tan box",
               "chimney": "thin dark", "drop_pipe": "dark pipe", "manifold": "thin pipe"}.get(n, "")
        out.append(f"the {col} shape ({h}) is {PART_WORDS[n]}")
    return "; ".join(out) + ". "


def pristine_prompt(view: str) -> str:
    style = ("Image 2 is the same refinery's style and materials: copy its steel, paint, timber and pipe fittings. "
             if view != "south" else
             "Image 2 is the old tar refinery whose design and materials this machine keeps: copy its steel, paint, "
             "timber, pipe fittings, ladder and valve wheels. ")
    side = {"south": "This is the machine's FRONT, seen from in front.",
            "east": "This is the machine turned to face right: the camera sees its LEFT END (the feed tank's side), and "
                    "its long body runs away up the picture.",
            "north": "This is the machine's BACK, seen from behind: its left and right ends are swapped.",
            "west": "This is the machine turned to face left: the camera sees its RIGHT END (the timber tank frame and "
                    "chimney side), and its long body runs away up the picture."}[view]
    return ("Use $imagegen to edit. Image 1 is a flat-coloured blockout of a tar refinery for a RimWorld game, 4 cells "
            "long and 2 cells deep: it fixes the exact camera, shape, size and position of every part. " + side + " " +
            style + "Paint image 1 as the finished machine: " + part_layout(view) + PRISTINE +
            "Add small fittings (bolts, flanges, valve wheels, gauges, thin pipes) only on and between the parts. " + CAM)


def _place(row: dict, site: dict, view: str, state: str) -> str:
    masks, _, ids = G.site_pixels(state, view)
    m = masks[row["site"]]
    ys, xs = np.nonzero(m)
    names = [p[0] for p in G.PARTS]
    host = names.index(site["on"]) if site["on"] in names and not site.get("whole") else None
    if host is not None:
        _, pids, *_ = G.render(G.PARTS, view)
        hy, hx = np.nonzero(pids == host)
        fx = (xs.mean() - hx.min()) / max(1, hx.max() - hx.min())
        fy = (hy.max() - ys.mean()) / max(1, hy.max() - hy.min())
        edge = ("at its LEFT edge" if fx < 0.3 else "at its RIGHT edge" if fx > 0.7 else "on its side facing the viewer")
        if row["visible"] == "partial":
            edge += ", only partly in view (it wraps round out of sight)"
        hh = f"about {int(round(fy * 10)) * 10}% of the way up it"
        return f"{PART_WORDS.get(site['on'], site['on'])}, {edge}, {hh} (in the picture: {row['words']})"
    part = ("; only part of it shows from this side: change only the part that faces this camera" if
            row["visible"] == "partial" else "")
    return f"{site['where']} (in the picture: {row['words']}{part})"


def state_prompt(state: str, view: str) -> str:
    items = []
    for row in ROWS:
        if row["state"] != state or row["view"] != view or row["visible"] == "hidden":
            continue
        site = next(s for s in G.SITES if s["site"] == row["site"])
        items.append(f"{len(items) + 1}) at {_place(row, site, view, state)}: {site[state]}.")
    lead = {"Repaired": "The machine has been repaired neatly: a few clean, careful repairs.",
            "Kludged": "The machine has been patched back to work with strange, mismatched salvage.",
            "Wrecked": "The machine is a wreck: broken, torn, burnt, parts missing."}[state]
    return ("Use $imagegen to edit. Image 1 is a finished tar refinery for a RimWorld game. " + lead + " Change ONLY "
            "these places; every other part stays exactly as in image 1, the same machine with the same parts in the "
            "same places: " + " ".join(items) + " " + CAM)


def codex(name: str, prompt: str, images: list[Path]) -> int:
    RAW.mkdir(exist_ok=True)
    out = RAW / f"{name}.png"
    if out.exists():
        return 0
    (RAW / f"{name}.prompt.txt").write_text(prompt + "\n\nimages: " + ", ".join(str(i) for i in images) + "\n")
    return C.codex_one(out, prompt, images)[1]


def to_canvas(p: Path) -> Image.Image:
    im = Image.open(p).convert("RGBA")
    return im if im.size == (G.CANVAS, G.CANVAS) else im.resize((G.CANVAS, G.CANVAS), Image.LANCZOS)


def shift_to(ref_alpha: np.ndarray, im: Image.Image) -> tuple[Image.Image, tuple[int, int]]:
    """Register `im` to a reference alpha by phase correlation (integer shift)."""
    a = np.asarray(im)[..., 3].astype(float) / 255
    b = ref_alpha.astype(float) / 255
    F = np.fft.fft2(b) * np.conj(np.fft.fft2(a))
    r = np.fft.ifft2(F / (np.abs(F) + 1e-9)).real
    dy, dx = np.unravel_index(np.argmax(r), r.shape)
    dy = dy - G.CANVAS if dy > G.CANVAS // 2 else dy
    dx = dx - G.CANVAS if dx > G.CANVAS // 2 else dx
    out = Image.new("RGBA", im.size)
    out.paste(im, (int(dx), int(dy)))
    return out, (int(dx), int(dy))


def pristine_final(view: str) -> Path:
    return FIN / f"TarRefinery_Pristine_{view}.png"


def reconstruct(seed: np.ndarray, allowed: np.ndarray) -> np.ndarray:
    """The pixels of `allowed` connected to `seed` (morphological reconstruction by repeated dilation)."""
    cur = seed & allowed
    allowed_im = allowed
    while True:
        im = Image.fromarray((cur * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(5))
        nxt = (np.asarray(im) > 0) & allowed_im
        if (nxt == cur).all():
            return cur
        cur = nxt


def edit_mask(state: str, view: str, pr: np.ndarray, ed: np.ndarray) -> tuple[np.ndarray, dict]:
    """Where the edit is kept: the table's grown region, plus every changed blob that touches it.
    Changed blobs that touch no listed wound are dropped (counted as `rejected_px`)."""
    table = np.asarray(G.masks_for(state, view, ROWS)) > 128
    d = np.abs(pr.astype(int) - ed.astype(int)).max(axis=2)
    ch = Image.fromarray(((d > 40) * 255).astype(np.uint8)).filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    changed = np.asarray(ch) > 0
    prot = G.protected(state, view, ROWS)
    kept = (reconstruct(changed & table, changed) & ~prot) | table
    rejected = changed & ~kept
    m = Image.fromarray((kept * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(3))
    m = np.asarray(m).astype(float) / 255 * (~prot | table)    # the soft edge never reaches into a protected part
    return m, {"changed_px": int(changed.sum()), "rejected_px": int(rejected.sum()), "blocked_on_unlisted_parts_px": int((changed & prot & ~table).sum()),
                                               "kept_beyond_table_px": int((kept & ~table).sum())}


def compose(state: str, view: str) -> dict:
    """Paste the registered edit into the pristine picture: inside the table's regions and the blobs that touch them."""
    FIN.mkdir(exist_ok=True)
    pr = Image.open(pristine_final(view)).convert("RGBA")
    ed, sh = shift_to(np.asarray(pr)[..., 3], to_canvas(RAW / f"{state}_{view}.png"))
    P, E = np.asarray(pr).astype(float), np.asarray(ed).astype(float)
    m, stats = edit_mask(state, view, np.asarray(pr), np.asarray(ed))
    (HERE / "masks").mkdir(exist_ok=True)
    Image.fromarray((m * 255).astype(np.uint8)).save(HERE / "masks" / f"{state}_{view}.png")
    out = (P * (1 - m[..., None]) + E * m[..., None]).round().clip(0, 255).astype(np.uint8)
    Image.fromarray(out).save(FIN / f"TarRefinery_{state}_{view}.png")
    drift = float(np.abs(P - E)[m < 0.004].mean())
    return {"shift": sh, "raw_drift_outside_mask": round(drift, 2), **stats}


def check(state: str, view: str) -> list[dict]:
    """Each listed wound changed its region; a hidden one has no region in this facing; outside the kept mask every
    pixel is the pristine pixel."""
    pr = np.asarray(Image.open(pristine_final(view)).convert("RGBA")).astype(float)
    fin = np.asarray(Image.open(FIN / f"TarRefinery_{state}_{view}.png").convert("RGBA")).astype(float)
    d = np.abs(pr - fin).max(axis=2)
    m = np.asarray(Image.open(HERE / "masks" / f"{state}_{view}.png")) > 0
    res = []
    for row in ROWS:
        if row["state"] != state or row["view"] != view:
            continue
        if row["visible"] == "hidden":
            res.append({"site": row["site"], "table": "hidden", "changed_share": None, "verdict": "ABSENT"})
            continue
        sm = np.asarray(G.site_mask(state, view, row["site"])) > 0
        share = float((d[sm] > 40).mean())
        res.append({"site": row["site"], "table": row["visible"], "changed_share": round(share, 3),
                    "verdict": "PRESENT" if share >= 0.15 else "MISSING"})
    out = float((d[~m] > 0).mean())
    res.append({"site": "(outside the kept mask)", "table": "unchanged", "changed_share": round(out, 5),
                "verdict": "UNCHANGED" if out == 0 else "CHANGED"})
    return res


def main(argv):
    cmd = argv[0] if argv else ""
    if cmd == "prompts":
        for v in G.VIEWS:
            print(f"--- pristine {v}\n{pristine_prompt(v)}\n")
        for s in G.STATES:
            for v in G.VIEWS:
                print(f"--- {s} {v}\n{state_prompt(s, v)}\n")
    elif cmd == "pristine":
        jobs = []
        for v in argv[1:]:
            img2 = SHIP if v == "south" else pristine_final("south")
            jobs.append((f"Pristine_{v}", pristine_prompt(v), [G.OUT / f"blockout_{v}.png", img2]))
        with ThreadPoolExecutor(4) as ex:
            for (n, _, _), rc in zip(jobs, ex.map(lambda j: codex(*j), jobs)):
                print(n, "rc", rc, (RAW / f"{n}.png").exists(), flush=True)
    elif cmd == "accept-pristine":       # register a pristine render onto its blockout and keep it
        FIN.mkdir(exist_ok=True)
        for v in argv[1:]:
            bo = np.asarray(Image.open(G.OUT / f"blockout_{v}.png"))[..., 3]
            im, sh = shift_to(bo, to_canvas(RAW / f"Pristine_{v}.png"))
            im.save(pristine_final(v))
            a = np.asarray(im)[..., 3] > 128
            iou = float((a & (bo > 128)).sum() / max(1, (a | (bo > 128)).sum()))
            print(v, "shift", sh, "silhouette IoU with blockout", round(iou, 3))
    elif cmd == "state":
        st, views = argv[1], argv[2:]
        jobs = [(f"{st}_{v}", state_prompt(st, v), [pristine_final(v)]) for v in views]
        with ThreadPoolExecutor(4) as ex:
            for (n, _, _), rc in zip(jobs, ex.map(lambda j: codex(*j), jobs)):
                print(n, "rc", rc, (RAW / f"{n}.png").exists(), flush=True)
    elif cmd == "compose":
        st, views = argv[1], argv[2:]
        rep = {}
        for v in views:
            rep[f"{st}_{v}"] = {**compose(st, v), "check": check(st, v)}
        prev = json.loads((HERE / "checks.json").read_text()) if (HERE / "checks.json").exists() else {}
        prev.update(rep)
        (HERE / "checks.json").write_text(json.dumps(prev, indent=1) + "\n")
        print(json.dumps(rep, indent=1))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
