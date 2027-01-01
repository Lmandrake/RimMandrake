#!/usr/bin/env python3
"""flier_coat_frames.py - the flight frames of a flier's second coat, made by program from the first coat's frames.

A kind with `alternateGraphics` has one flip-book in the game, so an animal in a second coat would change coat as it takes
off. RM_CoatFlight.cs (Creature Behaviors) plays `<coat texPath>_Flying_<n>_<facing>` instead when those frames exist.
This program makes them: it reads the colour change from the two ground pictures of one facing (first coat, second coat)
and paints each flight frame of the first coat with it. Shape and alpha stay those of the first coat's frame, so the body
stays as still as it was.

    ~/.venvs/rwgfx/bin/python3 src/RimMandrake/Utils/art/flier_coat_frames.py <defName>... --out DIR
        writes DIR/<coat>_Flying_<n>_<facing>.png (scipy: the system Python has none)
        prints, per facing, the mean error on ground pixels that the map did not see (0-255), and the two coats' overlap
It installs nothing: art.py install does, after a judge has looked.
"""
from __future__ import annotations

import argparse
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import binary_erosion, gaussian_filter
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
import flier_coats as FC  # noqa: E402

SOLID = 128
NEIGHBOURS = 12
AROUND = 0.6      # weight of the colour around a pixel: a dark spot on a wing and a dark claw are not the same place
PLACE = 60.0      # weight of the place on the body, for the whole canvas: breaks ties between two parts of one colour


def load(p: Path) -> np.ndarray:
    return np.array(Image.open(p).convert("RGBA")).astype(np.float32)


def around(a: np.ndarray) -> np.ndarray:
    """The mean colour near each pixel, of visible pixels only."""
    w = (a[..., 3] > SOLID).astype(np.float32)
    s = 3.0
    den = gaussian_filter(w, s) + 1e-4
    return np.stack([gaussian_filter(a[..., c] * w, s) / den for c in range(3)], -1)


def features(a: np.ndarray, canvas: float) -> np.ndarray:
    """Colour, colour around, place. Frames are cut on a larger canvas with the same centre and the same scale."""
    h, w = a.shape[:2]
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    place = np.stack([(x - w / 2) / canvas, (y - h / 2) / canvas], -1) * PLACE
    return np.concatenate([a[..., :3], around(a) * AROUND, place], -1)


def fit_to(a: np.ndarray, like: np.ndarray) -> np.ndarray:
    """`a` with its visible box laid on the visible box of `like` (a coat drawn a little larger or shifted)."""
    def box(z):
        ys, xs = np.where(z[..., 3] > SOLID)
        return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1
    b, t = box(a), box(like)
    part = Image.fromarray(a.astype(np.uint8)).crop(b).resize((t[2] - t[0], t[3] - t[1]), Image.LANCZOS)
    out = Image.new("RGBA", (like.shape[1], like.shape[0]))
    out.paste(part, (t[0], t[1]))
    return np.array(out).astype(np.float32)


class Coat:
    """The colour change first coat -> second coat on one facing."""

    def __init__(self, first: np.ndarray, second: np.ndarray):
        a, b = first[..., 3] > SOLID, second[..., 3] > SOLID
        self.overlap = float((a & b).sum() / (a | b).sum()) if a.shape == b.shape else 0.0
        if self.overlap < 0.995:
            second = fit_to(second, first)
            b = second[..., 3] > SOLID
            self.overlap = float((a & b).sum() / (a | b).sum())
        m = a & b
        inner = binary_erosion(m, iterations=1)
        self.canvas = float(first.shape[1])
        f = features(first, self.canvas)
        self.src, self.old, self.new = f[inner], first[..., :3][inner], second[..., :3][inner]
        rng = np.random.default_rng(0).random(len(self.src)) < 0.2       # held out: the map never saw these pixels
        part = cKDTree(self.src[~rng])
        d, i = part.query(self.src[rng], NEIGHBOURS)
        guess = self._mix(d, i, self.old[~rng], self.new[~rng], self.old[rng])
        self.error = float(np.abs(guess - self.new[rng]).mean())
        self.tree = cKDTree(self.src)

    @staticmethod
    def _mix(d, i, old, new, colour):
        w = 1.0 / (d + 2.0) ** 2
        w = (w / w.sum(1, keepdims=True))[..., None]
        was, now = (old[i] * w).sum(1), (new[i] * w).sum(1)
        ratio = np.clip((now + 8) / (was + 8), 0.25, 1.0)       # a small shade between neighbours follows the new coat's depth
        return np.clip(now + (colour - was) * ratio, 0, 255)

    def paint(self, frame: np.ndarray) -> np.ndarray:
        out = frame.copy()
        m = frame[..., 3] > 0
        seen = frame.copy()
        d, i = self.tree.query(features(seen, self.canvas)[m], NEIGHBOURS)
        out[..., :3][m] = self._mix(d, i, self.old, self.new, frame[..., :3][m])
        return out


def make(job) -> str:
    coat, facing, out = job
    c = Coat(load(coat.ground(coat.first, facing)), load(coat.ground(coat.tex, facing)))
    stem = Path(coat.own).name if coat.own else f"{Path(coat.tex).name}{FC.SUFFIX}"
    for n in range(1, coat.frames + 1):
        a = c.paint(load(coat.first_frame(n, facing)))
        Image.fromarray(a.round().astype(np.uint8)).save(Path(out) / f"{stem}{n}_{facing}.png")
    return f"{coat.kind} {Path(coat.tex).name} {facing}: error {c.error:.1f} of 255 on unseen ground pixels, overlap {c.overlap:.3f}"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("defs", nargs="+")
    ap.add_argument("--out", required=True, type=Path)
    a = ap.parse_args(argv)
    a.out.mkdir(parents=True, exist_ok=True)
    jobs = [(c, f, a.out) for c in FC.coats() if c.kind in a.defs for f in FC.FACINGS]
    unknown = set(a.defs) - {j[0].kind for j in jobs}
    if unknown:
        print(f"no second coat with a flip-book: {sorted(unknown)}")
        return 2
    with ProcessPoolExecutor(6) as ex:
        for line in ex.map(make, jobs):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
