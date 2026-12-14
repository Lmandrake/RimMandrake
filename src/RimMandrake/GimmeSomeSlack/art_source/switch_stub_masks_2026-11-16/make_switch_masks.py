#!/usr/bin/env python3
"""The power switch drawn with only the stubs that carry a cord (RIMMANDRAKE_FINISH_SLACK_TONIGHT_TWO_DECIDERS_RED_AT_CERTIFICATE).

Owner 2026-11-16 (holding file row 2): "the junction box has stubby connectors that don't line up"; the bar
cords_join_stubs_on_position_and_slope: "no stub is drawn bare while a cord is attached elsewhere on its piece". Every look's
PowerSwitch art paints four stubs. This derives, from the kept art and nothing else, one texture per set of used stubs: each unused
arm is cut away at the box's edge (where the opaque width across the arm first drops under BODY px), only inside the arm's own
corridor, so the lever and the box stay whole. The cut positions are read off the ON art and used for both states.

Output beside each source: PowerSwitch[_Off]_p<mask>.png, mask bits E=1 N=2 W=4 S=8 (texture up is north), masks 1..14
(0 and 15 draw the full art). The C# side: Core/StubJoinAudit.cs SwitchStubs; Aerial/ConduitStylePicker.cs SwitchPath.
The + junction box the same way (RIMMANDRAKE_FIX_GSS_BOX_ARMS_OFF_SLOPE_IN_CROWDS: a box where cords leave on fewer than three
sides, two conduits side by side or a box in a crowd, drew bare arms): Junction_X_p<mask> / Junction_Tin_p<mask>, the same bits
(CordDecal.Ports, CordMaterials.MaskedBox); mask 4 is the device stub's one-arm box. The box art's body is narrower, so its edge is
read at BOX_BODY.

    python3 src/RimMandrake/GimmeSomeSlack/art_source/switch_stub_masks_2026-11-16/make_switch_masks.py          # write
    python3 src/RimMandrake/GimmeSomeSlack/art_source/switch_stub_masks_2026-11-16/make_switch_masks.py --check  # rc 1 if stale
"""
import io
import os
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..", "Utils", "art")))
import artledger  # noqa: E402  (art goes into Textures/ only through the art ledger)

HERE = os.path.dirname(os.path.abspath(__file__))
TEX = os.path.normpath(os.path.join(HERE, "..", "..", "Textures", "RimMandrake", "GimmeSomeSlack"))
LOOKS = {"Scrapper": "PowerSwitch", "Industrial": "Styles/Industrial/PowerSwitch", "Modern": "Styles/Modern/PowerSwitch",
         "Futuristic": "Styles/Futuristic/PowerSwitch"}
BODY = 40      # px of 128: narrower than this across the arm is arm, not box
BOX_BODY = 40  # the same for the + junction box art (bodies 24 to 62 px wide)
BOXES = ["Junction_Tin"] + ["Styles/%s/Junction_X" % s for s in ("Cybertek", "ExtCord", "ExtCord/Blue", "ExtCord/Brown", "ExtCord/Green",
                                                                   "ExtCord/Yellow", "StarWars")]
CORRIDOR = 26  # px either side of the centre line an arm (and its gland) lies in
E, N, W, S = 1, 2, 4, 8


def cuts(alpha, body=BODY):
    m = alpha > 20
    cc, rc = m.sum(0), m.sum(1)

    def first(counts, rng):
        for x in rng:
            if counts[x] < body:
                return x
        raise SystemExit("no box edge found")
    return {E: first(cc, range(64, 128)), W: first(cc, range(63, -1, -1)), N: first(rc, range(63, -1, -1)), S: first(rc, range(64, 128))}


def band(m, axis):
    hit = m.any(axis=axis).copy()
    hit[:64 - CORRIDOR] = False
    hit[64 + CORRIDOR:] = False
    nz = np.nonzero(hit)[0]
    return nz.min() - 3, nz.max() + 4


# The Scrapper's open lever is the only one that leaves the box. Its protruding
# tip is in this upper-right window of the 128px OFF art, clear of both stubs.
OPEN_LEVER = {"Scrapper": np.s_[14:46, 74:116]}

# Modern's switch art had dark-grey rubber cord tails outside its white/grey cable glands
# (W x<19, E x>107, N y<20, S y>106), which clashed against coloured Modern cords (Blue/Orange/Green/Yellow/Brown).
# Trim only those outer dark-grey rubber tails so every coloured cord meets the neutral cable gland directly.
MODERN_GLAND_LIMITS = {W: 19, E: 108, N: 20, S: 107}


def trim_outer_cord_tails(rgba, limits):
    b = rgba.copy()
    lo, hi = 64 - CORRIDOR, 64 + CORRIDOR
    b[lo:hi, :limits[W], 3] = 0
    b[lo:hi, limits[E]:, 3] = 0
    b[:limits[N], lo:hi, 3] = 0
    b[limits[S]:, lo:hi, 3] = 0
    return b


def masked(rgba, mask, c, ref=None, lever=None):
    b = rgba.copy()
    m = (rgba if ref is None else ref)[:, :, 3] > 20

    def erase(ys, xs):
        b[ys, xs, 3] = 0

    if not mask & E:
        r0, r1 = band(m[:, c[E]:], 1); erase(slice(r0, r1), slice(c[E], None))
    if not mask & W:
        r0, r1 = band(m[:, :c[W] + 1], 1); erase(slice(r0, r1), slice(None, c[W] + 1))
    if not mask & N:
        c0, c1 = band(m[:c[N] + 1, :], 0); erase(slice(None, c[N] + 1), slice(c0, c1))
    if not mask & S:
        c0, c1 = band(m[c[S]:, :], 0); erase(slice(c[S], None), slice(c0, c1))
    if lever is not None:
        b[lever] = rgba[lever]
    return b


def detached_fragments(alpha, min_px=15):
    """Count opaque 8-connected components of at least `min_px` pixels after the largest body (a severed lever tip is ~200 px)."""
    m = alpha > 20
    seen = np.zeros_like(m, dtype=bool)
    sizes = []
    h, w = m.shape
    for y in range(h):
        for x in range(w):
            if m[y, x] and not seen[y, x]:
                st = [(y, x)]
                seen[y, x] = True
                cnt = 0
                while st:
                    cy, cx = st.pop()
                    cnt += 1
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dy == 0 and dx == 0:
                                continue
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < h and 0 <= nx < w and m[ny, nx] and not seen[ny, nx]:
                                seen[ny, nx] = True
                                st.append((ny, nx))
                sizes.append(cnt)
    sizes.sort(reverse=True)
    return [s for s in sizes[1:] if s >= min_px]


def outputs():
    for look, rel in LOOKS.items():
        on = np.array(Image.open(os.path.join(TEX, rel + ".png")).convert("RGBA"))
        if look == "Modern":
            on = trim_outer_cord_tails(on, MODERN_GLAND_LIMITS)
        c = cuts(on[:, :, 3])
        for state in ("", "_Off"):
            src = on if state == "" else np.array(Image.open(os.path.join(TEX, rel + state + ".png")).convert("RGBA"))
            if look == "Modern" and state == "_Off":
                src = trim_outer_cord_tails(src, MODERN_GLAND_LIMITS)
            if look == "Modern":
                yield os.path.join(TEX, "%s%s.png" % (rel, state)), src
            for mask in range(1, 15):
                yield os.path.join(TEX, "%s%s_p%d.png" % (rel, state, mask)), masked(src, mask, c, ref=on if state == "_Off" else None,
                    lever=OPEN_LEVER.get(look) if state == "_Off" else None)
    for rel in BOXES:
        box = np.array(Image.open(os.path.join(TEX, rel + ".png")).convert("RGBA"))
        c = cuts(box[:, :, 3], BOX_BODY)
        for mask in range(1, 15):
            yield os.path.join(TEX, "%s_p%d.png" % (rel, mask)), masked(box, mask, c)


def main():
    check = "--check" in sys.argv
    stale = written = 0
    for path, arr in outputs():
        current = os.path.exists(path) and np.array_equal(np.array(Image.open(path).convert("RGBA")), arr)
        if check:
            if not current:
                stale += 1
                print("STALE", path)
            elif "_Off_p" in os.path.basename(path):
                frags = detached_fragments(arr[:, :, 3])
                if frags:
                    stale += 1
                    print("DETACHED", path, frags)
        elif not current:
            buf = io.BytesIO()
            Image.fromarray(arr).save(buf, format="PNG", optimize=True)
            artledger.install_bytes(path, buf.getvalue(), reason="script:src/RimMandrake/GimmeSomeSlack/art_source/switch_stub_masks_2026-11-16/make_switch_masks.py unused stubs cut from the kept art")
            written += 1
    print(("%d stale" % stale) if check else "wrote %d textures" % written)
    return 1 if stale else 0


if __name__ == "__main__":
    sys.exit(main())
