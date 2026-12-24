#!/usr/bin/env python3
"""Selftest of droid_cast.py: what is ordered and what never is, the size of a set, and how the art queue is reached.
Offline, no queue, no model. Exit 0 all pass, 1 a failure."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import droid_cast as C  # noqa: E402
import droid_redraw as R  # noqa: E402
import species_heads_redraw as D  # noqa: E402
from droid_text import REFUSED  # noqa: E402

FAILS = []


def check(name, ok, info=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f"  {info}"))
    if not ok:
        FAILS.append(name)


def block(x0, y0, x1, y1):
    im = np.zeros((512, 512, 4), np.float32)
    im[y0:y1, x0:x1] = (0.7, 0.7, 0.7, 1)
    return im


def main() -> int:
    rows = [C.row_for(k, 1, 10) for k in C.ordered([])]
    check("the cast has sixteen droids", len(C.CAST) == 16, len(C.CAST))
    check("only `order` droids are filed", {r["target_def"][len("RSW_DW_Cast_"):] for r in rows} ==
          {k for k, v in C.CAST.items() if v[3] == "order"})
    refused = {R.job_base(dict(slot=R.slot_of(t)), 1) for t in REFUSED}
    check("a droid that the image service refused is never ordered here",
          all(C.CAST[k][3] != "order" for k in ("R2", "B1", "R5", "3PO", "21B")) and not refused & {r["id"] for r in rows})
    gone = [r["canon_reference"] for r in rows if Path(r["canon_reference"]).name not in
            (C.REPO / r["canon_reference"]).parent.joinpath("description.md").read_text()]
    check("every order attaches a picture that its canon entry lists", not gone, gone)
    check("no order lands on a picture that a def shows", not [r for r in rows if "/Textures/" in r["install_to"]])
    # a tall droid, and one that is wider than tall from the side
    for name, views, cells in (("tall", dict(east=block(200, 50, 260, 450), south=block(150, 50, 350, 440)), 1.4),
                               ("wide", dict(east=block(20, 200, 500, 300), south=block(150, 200, 350, 300)), 0.6)):
        out, ds = C.fit(views, cells)
        boxes = {f: im.getchannel("A").getbbox() for f, im in out.items()}
        tall = {b[3] - b[1] for b in boxes.values()}
        check(f"{name}: every view has one height and one ground line", max(tall) - min(tall) <= 1 and len({b[3] for b in boxes.values()}) == 1, boxes)
        check(f"{name}: the drawSize makes the droid its height in cells", abs(max(tall) / 512 * ds - cells) < 0.02, (tall, ds))
        check(f"{name}: no view touches the canvas edge", all(b[0] > 0 and b[1] > 0 and b[2] < 512 and b[3] < 512 for b in boxes.values()), boxes)
    ids = {(r, f): f"swcast_LIN_v{r}_{f}" for r in (1, 2) for f in C.FACINGS}
    one = {**{ids[1, f]: "done" for f in C.FACINGS}, **{ids[2, f]: "absent" for f in C.FACINGS}, ids[2, "north"]: "done"}
    check("one view drawn again joins the views of the first round",
          C.newest("LIN", 2, one) == {"south": ids[1, "south"], "east": ids[1, "east"], "north": ids[2, "north"]})
    part = {**one, **{ids[2, f]: "done" for f in C.FACINGS}, ids[2, "south"]: "failed"}
    check("a second round with a failed view is not mixed with the first", C.newest("LIN", 2, part) == {f: ids[1, f] for f in C.FACINGS})
    check("on Archmagi the queue is reached by a plain shell", D.queue_shell("Archmagi") == ["bash", "-c"])
    check("from another machine the queue is reached by ssh", D.queue_shell("SteveDesktop")[0] == "ssh")
    print(f"{len(FAILS)} failure(s)")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
