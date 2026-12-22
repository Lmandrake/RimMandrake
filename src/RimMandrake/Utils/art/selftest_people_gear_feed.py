#!/usr/bin/env python3
"""Selftest of people_gear_feed.py and worn_gear_redraw.py: which donor heads and worn sets are owed, their order, the
rows, and the fit of one drawing to a body outline. Offline, no queue, no model. Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import people_gear_feed as F  # noqa: E402
import species_heads_redraw as D  # noqa: E402
import worn_gear_redraw as W  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def disc(n, cx, cy, rx, ry, v=0.7):
    y, x = np.mgrid[0:n, 0:n]
    im = np.zeros((n, n, 4), np.float32)
    im[..., :3] = v
    im[..., 3] = (((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1).astype(np.float32)
    return im


def main() -> int:
    heads = [s for s in D.sets() if s["module"] == "head"]
    gear = W.slots()
    donor_heads, donor_gear = heads[:3], gear[:3]
    with (patch.object(F, "donor_heads", lambda: donor_heads), patch.object(F, "donor_gear", lambda: donor_gear),
          patch.object(F, "undescribed", lambda: [])):
        owed = F.owed(set())
        check("every donor head and worn set is owed", len(owed) == 6, len(owed))
        first = donor_gear[0]
        filed = {f"{W.job_base(first, 4)}_south", f"{D.job_base(donor_heads[0], 1)}_east"}
        ids = [r["id"] for r in F.owed(filed)]
        check("a set with a job of any round is not filed again (the judge refiles its own)", len(ids) == 4
              and not any(i.startswith((f"wgear_{first['slot']}_v", D.job_base(donor_heads[0], 1))) for i in ids), ids)
    longer = [s for s in gear if any(o["slot"].startswith(s["slot"] + "_") for o in gear)]
    check("a slot name that starts another's is not taken for it", all(
        not F.is_filed(W.job_base(s, 1), {f"{W.job_base(o, 1)}_south" for o in gear if o is not s}) for s in longer), longer)

    # what the real mod owes right now: every row is one the queue takes
    rows = F.owed(set())
    words = [r["id"] for r in rows if any(w in (r["prompt"] + r["style_notes"]).lower()
                                          for w in ("black outline", "keyline", "three facings"))]
    check("no row carries words the queue refuses", not words, words)
    check("rows have unique ids and a target", len({r["id"] for r in rows}) == len(rows)
          and all(r["target_def"] and r["install_to"].endswith(".png") for r in rows))
    check("no Tusken slot and none of our own sets is ever owed",
          not [r["id"] for r in rows if "usken" in r["install_to"] or "DesertWraps" in r["install_to"]])
    check("priority falls with reach", [r["priority"] for r in rows if r["id"].startswith("wgear_")]
          == sorted(r["priority"] for r in rows if r["id"].startswith("wgear_")))

    # the fit: any drawing takes the outline of the shipped picture, row by row
    donor = disc(256, 128, 150, 40, 80)
    drawn = disc(256, 100, 120, 90, 60)
    out = W.lay(drawn, donor[..., 3], True)
    check("a garment covers the outline it is fitted to", W.coverage(out, donor) > 0.99, W.coverage(out, donor))
    t0, b0, _, _ = W.spans(donor[..., 3])
    t1, b1, l1, r1 = W.spans(out[..., 3])
    check("and does not grow past it", abs(t1 - t0) <= 1 and abs(b1 - b0) <= 1 and (r1 - l1).max() <= 80 + 2 * W.EDGE + 3,
          (t0, t1, b0, b1, (r1 - l1).max()))
    crumbs = drawn.copy()
    crumbs[5:7, 5:7] = 1
    clean = W.without_crumbs(crumbs)
    check("detached specks go, the garment stays", clean[5, 5, 3] == 0 and (clean[..., 3] == drawn[..., 3]).all())
    hood = disc(256, 128, 128, 80, 90)
    hole = disc(256, 128, 140, 35, 45)[..., 3] > 0
    hood[hole] = 0
    solid = disc(256, 128, 128, 80, 90)
    check("the face opening of the shipped headgear stays open", W.fit_picture(solid, hood, False, True)[140, 128, 3] < 0.01)
    check("Sith lords are drawn in colour, cloth that the game tints is not",
          W.coloured(next(s for s in gear if "Immortalus" in s["worn"])) and not W.coloured(gear[0]))

    # an install takes only the bytes the verdict judged
    with tempfile.TemporaryDirectory() as td:
        s = next(x for x in gear if x["kind"] == "head")
        d = Path(td)
        for f in D.FACINGS:
            (d / f"{f}.png").write_bytes(f.encode())
        sp = dict(images=dict(south=str(d / "south.png")), pictures={f"{f}.png": D.sha(d / f"{f}.png") for f in D.FACINGS})
        plan = W.install_plan(s, sp)
        check("a verdict installs every facing", {r for r, _ in plan} >= {f"{s['worn']}_{f}.png" for f in D.FACINGS}, plan)
        (d / "north.png").write_bytes(b"changed")
        try:
            W.install_plan(s, sp)
            check("a picture changed after its verdict is refused", False)
        except ValueError:
            check("a picture changed after its verdict is refused", True)
    print(f"selftest_people_gear_feed: {len(FAILS)} failed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
