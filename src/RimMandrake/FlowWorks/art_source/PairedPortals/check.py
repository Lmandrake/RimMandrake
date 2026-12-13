"""Offline asset checks; the fresh art judge decides the paired-tower reading.

The opening check catches the rejected solid pipe silhouette. It allows the
bracing to cross a window. Exact canvas and opaque cable-seat registration keep
PrintEnd's existing projection and cable attachment valid. Colours may differ.
"""
from pathlib import Path
import argparse
import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
FLOW = HERE.parents[1]
TEX = FLOW / "Textures/RimMandrake/FlowWorks/SuspensionBridge"
ASSETS = {
    "scrapper": ("Scrapper/RM_SuspensionDeck_Steel_Post.png", (129, 1006)),
    "industrial": ("Industrial/RM_SuspensionDeck_Steel_Post.png", (143, 1006)),
    "modern": ("Modern/RM_SuspensionDeck_Steel_Post.png", (155, 1176)),
    "futuristic": ("Futuristic/RM_SuspensionDeck_Steel_Post.png", (196, 1178)),
    "heavy": ("Industrial/RM_SuspensionDeck_Heavy_Post.png", (232, 1055)),
    "jetty_steel": ("Industrial/RM_SuspensionJetty_Steel_Post.png", (120, 1048)),
    "jetty_heavy": ("Industrial/RM_SuspensionJetty_Heavy_Post.png", (226, 1050)),
}


def check(root, candidates=False):
    failures = []
    for key, (rel, size) in ASSETS.items():
        path = root / (key + ".png" if candidates else rel)
        im = Image.open(path).convert("RGBA")
        a = np.asarray(im)[..., 3]
        h, w = a.shape
        # Ignore the saddle and feet; a lattice can cross the middle of a bay.
        open_pixels = bay_pixels = 0
        for row in a[int(h*.25):int(h*.8)]:
            opaque = np.flatnonzero(row >= 128)
            if len(opaque):
                bay = row[opaque[0]:opaque[-1]+1]
                open_pixels += int(np.count_nonzero(bay < 32))
                bay_pixels += bay.size
        gap = open_pixels / max(1, bay_pixels)
        rows = np.flatnonzero(a[:,w//2] >= 128)
        seat_row = float(rows[0]/h) if len(rows) else -1
        seat = .04 <= seat_row <= .06
        foot = bool((a[int(h*.98):, :] >= 128).any())
        # A parallel-sided ladder fuses into the next tower on EW ends (fresh
        # art review of the first candidates). Require visible taper; the judge
        # still decides whether the two towers actually separate at walk zoom.
        widths = np.array([np.ptp(xs)+1 if len(xs) else 0
                           for row in a for xs in [np.flatnonzero(row >= 128)]])
        taper = float(widths[int(h*.08):int(h*.2)].max() / max(1,widths[int(h*.8):].max()))
        good = im.size == size and gap >= .1 and seat and foot and taper < .85
        print(f'{"PASS" if good else "FAIL"} {key}: canvas={im.size} expected={size}; '
              f'openings={gap:.3f} minimum=.100 (solid pipe=0); cable_seat={seat_row:.4f} range=.04..06; '
              f'grounded={foot}; upper/base width={taper:.3f} maximum=.850 (parallel rails=1)')
        if not good:
            failures.append(key)
    return failures


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--candidates", type=Path)
    args = p.parse_args()
    raise SystemExit(bool(check(args.candidates or TEX, bool(args.candidates))))
