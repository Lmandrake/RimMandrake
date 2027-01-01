#!/usr/bin/env python3
"""The layers of one painted mark have a fixed order: aura, first coat and block shadow, the head or faction emblem, then the drawing.

The fault (seen in a game, 2027-01-01): the emblem and the drawing had the same render queue (3000), so the engine chose the order for each
material, and on some insults the emblem covered the painted X. Each wall print also lays a wall overlay one queue above its own paint
(WallPlane.Print), so the head must be at least two queues under the drawing. A source read (no game); the live reading is
jawa/cell_draw_census on the wall cell. Exit 0 PASS, 1 FAIL, 2 could not read."""
import os
import re
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Source")


def judge(filth, kernel):
    why = []
    c = {k: int(v) for k, v in re.findall(r"public const int (HeadUnder|CoatUnder|AuraUnder)\s*=\s*(\d+)\s*;", kernel)}
    if len(c) < 3:
        return ["RM_GraffitiKernel lacks HeadUnder, CoatUnder or AuraUnder"]
    if c["HeadUnder"] < 2:
        why.append("HeadUnder is under 2: the wall overlay of the head ties with the drawing")
    if not c["HeadUnder"] < c["CoatUnder"] < c["AuraUnder"]:
        why.append("the order is not aura, coat, head, drawing")
    i = filth.find("public override void Print(SectionLayer layer)")
    body = filth[i:filth.find("private void PrintSkill(", i) + 2500]
    for what, pat in (("the head or emblem", r"Material head = MaterialPool\.MatFrom\(new MaterialRequest\([^;]*renderQueue = mat\.renderQueue - RM_GraffitiKernel\.HeadUnder"),
                      ("the first coat", r"Material under = [^;]*renderQueue = mat\.renderQueue - RM_GraffitiKernel\.CoatUnder"),
                      ("the aura", r"Material aura = [^;]*renderQueue = mat\.renderQueue - RM_GraffitiKernel\.AuraUnder"),
                      ("the block shadow", r"Material shadow = [^;]*renderQueue = paint\.renderQueue - RM_GraffitiKernel\.CoatUnder")):
        if not re.search(pat, body):
            why.append("%s has no fixed queue under the drawing" % what)
    if re.search(r"WallPlane\.Print\(layer, this, cachedHeadMat\b", body):
        why.append("the head is printed in its bare material")
    return why


def main():
    try:
        f = open(os.path.join(SRC, "Filth_Mark.cs"), encoding="utf-8-sig").read()
        k = open(os.path.join(SRC, "Kernel", "RM_GraffitiKernel.cs"), encoding="utf-8-sig").read()
    except OSError as e:
        print("T_PRINT_ORDER: COULD NOT READ %s" % e)
        return 2
    why = judge(f, k)
    if why:
        print("T_PRINT_ORDER: FAIL - " + "; ".join(why))
        return 1
    plants = [("head one queue under", f, k.replace("HeadUnder = 2", "HeadUnder = 1")),
              ("coat level with the head", f, k.replace("CoatUnder = 3", "CoatUnder = 2")),
              ("head with no queue", f.replace("mat.renderQueue - RM_GraffitiKernel.HeadUnder", "mat.renderQueue"), k),
              ("shadow with the old queue", f.replace("paint.renderQueue - RM_GraffitiKernel.CoatUnder", "paint.renderQueue - 1"), k)]
    bad = [n for n, a, b in plants if (a, b) == (f, k) or not judge(a, b)]
    print("T_PRINT_ORDER: " + ("FAIL - a planted fault stayed green: " + ", ".join(bad) if bad else "PASS (head, coats and aura under the drawing; 4 planted faults red)"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
