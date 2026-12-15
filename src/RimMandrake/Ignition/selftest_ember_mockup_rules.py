#!/usr/bin/env python3
"""selftest_ember_mockup_rules.py -- the mock-up tool ember_mockup.py keeps his Embers ruling of 2026-12-15 9:42 AM.

Danger guarded: a mock-up he judges that breaks his own rules (an ember landing in calm, a decoration ember touching
down so "an ember landed there" lies, a landing arc that misses its cell at risk, a green or dim-red ember) would put a
wrong design in front of him and then into the C# port. Evidence: the morning's embers read as green and as dim red
dots (his words, 2026-12-15).

    python3 src/RimMandrake/Ignition/selftest_ember_mockup_rules.py
"""
import colorsys
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ember_mockup as M  # noqa: E402


def check(cond, msg, fails):
    if not cond:
        fails.append(msg)


def main():
    fails = []
    for name, sc in M.SCENES.items():
        embers, catch, _ = M.build_embers(sc, np.random.default_rng(7))
        arcs = [e for e in embers if e.kind == "arc"]
        if sc["wind"] == 0.0:
            check(not arcs, f"{name}: an arc ember in calm (rule: with no wind none lands)", fails)
        for e in embers:
            end = e.end_of_flight()
            xy, h = e.pos(end)
            if e.kind == "rise" or e.dud_at is not None:
                check(h > 0.05, f"{name}: a decoration ember reaches the ground (h={h:.3f}) before it winks out", fails)
                check(e.glow(end + 1e-3) == 0.0, f"{name}: a decoration ember still glows after its flight", fails)
            else:
                cell = tuple(int(v) for v in np.floor(e.target))
                check(cell in [tuple(c) for c in sc["risk"]], f"{name}: a landing arc aims at a cell not at risk {cell}", fails)
                check(tuple(int(v) for v in np.floor(xy)) == cell and h < 1e-6,
                      f"{name}: a landing arc touches down at {xy} h={h:.3f}, not in its cell {cell}", fails)
        if sc.get("catch"):
            check(catch is not None and tuple(int(v) for v in np.floor(catch.target)) == tuple(sc["catch"][0]),
                  f"{name}: the catch is not drawn at a landing on its cell", fails)
    # colours: every ember colour is orange (hue 15..50 degrees), bright, never green and never a dim red dot
    for label, c in (("BODY_HOT", M.BODY_HOT), ("BODY_COOL", M.BODY_COOL), ("HALO", M.HALO)):
        hh, ll, ss = colorsys.rgb_to_hls(*(c / 255.0))
        check(15.0 <= hh * 360.0 <= 50.0, f"{label} hue {hh * 360:.0f} is not orange", fails)
        check(ll >= 0.45, f"{label} lightness {ll:.2f} reads as a dim dot", fails)
    for f in fails:
        print("FAIL", f)
    print("PASS" if not fails else f"FAIL {len(fails)}")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
