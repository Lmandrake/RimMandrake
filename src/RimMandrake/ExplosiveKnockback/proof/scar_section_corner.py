"""Live check: a blast scar that reaches past its map section is drawn whole (bar blast_show_crater_scar).

The fault it reads (in-game visit 2 of 0.3.0, art judge record visit_2/evidence/art_judge_sc_blast_show.md): a scar drawn
in its section's map mesh (drawerType MapMeshOnly) showed only the part inside the 17x17-cell section of its centre cell;
past the section's east and north lines the ground showed as if no scar were there (he_tile, anti_soil). A scar laid by a
blast near a section line in ordinary play is cut the same way.

The scene: on the loaded map (paused; with the default --corner 4,3 the map must be at least 140 cells wide and 90
long, since the second scar's corner is cell 118,67 and the cleared square reaches 20 cells past it), for each 20-cell scar def, pick the top-right cell
of a map section as the scar's cell, so the scar reaches into the three sections east, north and north-east of its own.
First clear plants, filth and items from 40x40 cells round the corner (a giant plant's canopy over the corner hid the scar
on a jungle quicktest map: own quadrant 0.29, a SITE fault, 2026-12-13). Capture the 14x14 cells round that corner before
and after spawning the scar (jawa/artboard_capture), then remove it.
Reading: the mean colour change of each quadrant of 6x6 cells round the corner. The own quadrant (south-west) always
changes. PASS when each other quadrant changes at least half as much as the own one; FAIL when one changes less than a
tenth of it (cut at the line); between, UNDECIDED (a look decides). Exit 0 PASS, 1 FAIL, 2 UNMEASURED or UNDECIDED.

Run from the repo root with python.exe, game paused on a map:
    python.exe src\\RimMandrake\\ExplosiveKnockback\\proof\\scar_section_corner.py --out D:\\RimTest\\data\\scratch\\scar_corner
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "Utils"))

SECTION = 17                       # Verse.Section.Size
DEFS = ("RM_KnockbackBlastCrater_20Wide", "RM_KnockbackBlastScorch_20Wide")
Q = 6                              # quadrant side in cells
PPC = 16
PASS_RATIO, FAIL_RATIO = 0.5, 0.1


def quadrant_changes(before, after, ppc=PPC, q=Q):
    """-> {quadrant: mean abs RGB change} for the 4 quadrants of q x q cells round the centre of two equal square shots
    (image v grows downward: the north quadrants are the top half)."""
    import numpy as np
    a = np.asarray(before.convert("RGB"), dtype=np.float32)
    b = np.asarray(after.convert("RGB"), dtype=np.float32)
    d = np.abs(a - b).mean(axis=2)
    c = d.shape[0] // 2
    s = q * ppc
    return {"SW": float(d[c:c + s, c - s:c].mean()), "SE": float(d[c:c + s, c:c + s].mean()),
            "NW": float(d[c - s:c, c - s:c].mean()), "NE": float(d[c - s:c, c:c + s].mean())}


def verdict(ch):
    """-> (PASS|FAIL|UNDECIDED|UNMEASURED, text) from quadrant_changes."""
    own = ch["SW"]
    if own <= 1.0:
        return "UNMEASURED", "the scar's own quadrant did not change (%.2f): no scar drawn to compare" % own
    low = min(("SE", "NW", "NE"), key=lambda k: ch[k])
    r = ch[low] / own
    text = "own SW %.1f, SE %.1f, NW %.1f, NE %.1f; weakest %s at %.2f of own" % (own, ch["SE"], ch["NW"], ch["NE"], low, r)
    if r >= PASS_RATIO:
        return "PASS", text
    if r < FAIL_RATIO:
        return "FAIL", text + " (cut at the section line)"
    return "UNDECIDED", text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="Windows folder for the shots")
    ap.add_argument("--corner", default=None, help="sx,sz: the section index of the scar's own section (default 4,3)")
    a = ap.parse_args(argv)
    from PIL import Image
    from rimbridge_client import RimBridge, resolve_endpoint
    sx, sz = (int(v) for v in (a.corner or "4,3").split(","))
    seen = []
    with RimBridge(*resolve_endpoint()) as rb:
        for k, name in enumerate(DEFS):
            cx, cz = (sx + 2 * k + 1) * SECTION - 1, (sz + 1) * SECTION - 1      # the top-right cell of a section
            rect = dict(x=cx + 1 - 7, z=cz + 1 - 7, w=14, h=14, ppc=PPC, frames=4, timeoutMs=60000)
            p0, p1 = os.path.join(a.out, name + "_before.png"), os.path.join(a.out, name + "_after.png")
            clear = rb.call("jawa/destroy_batch", {"rects": "%d,%d,%d,%d" % (cx - 19, cz - 19, 40, 40), "categories": "Plant,Filth,Item"})
            if (clear or {}).get("success") is not True:
                print("UNMEASURED %s: the site was not cleared (%s)" % (name, (clear or {}).get("message")))
                seen.append("UNMEASURED")
                continue
            r0 = rb.call("jawa/artboard_capture", dict(rect, path=p0))
            sp = rb.call("rimworld/spawn_thing", {"defName": name, "x": cx, "z": cz})
            r1 = rb.call("jawa/artboard_capture", dict(rect, path=p1))
            tid = (sp or {}).get("thingId")
            if tid:
                rb.call("rimworld/execute_debug_action", {"path": "Actions\\T: Destroy", "x": cx, "z": cz})
            if not (r0 or {}).get("success") is True or not (r1 or {}).get("success") is True or not tid:
                print("UNMEASURED %s: capture or spawn refused (before %s, spawn %s, after %s)" % (
                    name, (r0 or {}).get("message"), (sp or {}).get("message") or tid, (r1 or {}).get("message")))
                seen.append("UNMEASURED")
                continue
            v, text = verdict(quadrant_changes(Image.open(p0), Image.open(p1)))
            print("%s %s at %d,%d: %s; shots %s, %s" % (v, name, cx, cz, text, p0, p1))
            seen.append(v)
    rc = 1 if "FAIL" in seen else (0 if seen and all(v == "PASS" for v in seen) else 2)
    print("VERDICT %s" % {0: "PASS", 1: "FAIL", 2: "UNMEASURED"}[rc])
    return rc


if __name__ == "__main__":
    sys.exit(main())
