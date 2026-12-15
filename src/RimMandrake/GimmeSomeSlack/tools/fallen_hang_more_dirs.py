#!/usr/bin/env python3
"""fallen_hang_more_dirs.py: on the map in hand (GSS_STAND_fallen_wire_curve after validation_aerial.py --fallen-curve), stage two more
killed spans so fallen wires lie north, south and diagonally (the scene itself shows only east and west), pause, and take close captures
for the judge of the owner's GSS walk fault of 2026-12-15 (fallen wires hang down the pole, curve onto the ground, meander). Changes only
the live map, never a save. Run: python.exe tools/fallen_hang_more_dirs.py OUTDIR (game up, bridge held)."""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import validation_aerial as VA  # noqa: E402

V = VA.V
X0, Z0 = VA.AX0, VA.AZ0


def main(out):
    os.makedirs(out, exist_ok=True)
    B = VA.A()
    site = (X0 + 28, Z0 - 10, 17, 33)
    vert = [(X0 + 38, Z0 - 8), (X0 + 38, Z0 + 3), (X0 + 38, Z0 + 14)]
    diag = [(X0 + 30, Z0 + 20), (X0 + 22, Z0 + 12), (X0 + 13, Z0 + 20)]
    for r in (site, (X0 + 10, Z0 + 10, 22, 12)):
        B.call("jawa/set_fog", action="unfog", rect="%d,%d,%d,%d" % r)
        B.call("jawa/set_roof_batch", ops="None:%d,%d,%d,%d" % r)
    B.call("jawa/build_batch", ops=V.ops("RM_AerialMast", vert + diag), faction="player", wipeExisting=False)
    B.call("jawa/map_commit")
    B.ticks(3)
    ab = VA.anchors_by_pos(B.ap("census"))
    if not all(m in ab for m in vert + diag):
        print("COULD NOT STAGE: anchors %s" % sorted(set(vert + diag) - set(ab)))
        return 2
    for line in (vert, diag):
        for a, b in zip(line, line[1:]):
            B.ap("link:%d,%d" % (ab[a]["id"], ab[b]["id"]))
    B.ticks(3)
    for line in (vert, diag):
        B.ap("kill:%d" % ab[line[1]]["id"])
    B.ticks(4)
    B.ap("poll")
    B.ticks(8)
    fp = B.ap("fallenpts")
    survivors = {vert[0], vert[2], diag[0], diag[2]}
    wires = [w for w in fp.get("wires") or [] if tuple(w.get("at") or ()) in survivors]
    missing = survivors - {tuple(w["at"]) for w in wires if len(w.get("pts") or []) >= 2}
    if missing:
        print("COULD NOT STAGE: missing fallen wires at", sorted(missing))
        return 2
    with open(os.path.join(out, "fallenpts_more_dirs.json"), "w") as output:
        json.dump({"wires": wires}, output)
    print("fallen wires staged:", len(wires))
    log = []
    shots = {
        "fw_falls_north": (vert[0][0] - 5, vert[0][1] - 2, 11, 13),
        "fw_falls_south": (vert[2][0] - 5, vert[2][1] - 9, 11, 13),
        "fw_falls_southwest": (diag[0][0] - 9, diag[0][1] - 9, 12, 13),
        "fw_falls_southeast": (diag[2][0] - 3, diag[2][1] - 9, 12, 13),
    }
    for name, rect in shots.items():
        dst = V.shot(B, name, rect, log, root=9)
        if not dst or not os.path.isfile(dst):
            print("COULD NOT CAPTURE:", name, log)
            return 2
        shutil.copyfile(dst, os.path.join(out, name + ".png"))
        print(name, dst)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
