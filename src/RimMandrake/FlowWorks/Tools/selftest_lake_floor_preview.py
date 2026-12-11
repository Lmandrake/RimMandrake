#!/usr/bin/env python3
"""A level shoreline contour must sit halfway between the land and lake cell centers."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from matplotlib.axes import Axes
import numpy as np

from lake_floor_preview import render


def main():
    lake = dict(w=8, h=8, cells=[27, 28, 35, 36], floor=[2] * 4, floorNoWayOut=[2] * 4,
                title="Flat test lake", biome="", roughness=0, band="plain", silted=False,
                siltCap=1, terraces=0, target=1, offRadial=0, wayOutMoved=0)
    contour = Axes.contour
    shoreline = []

    def capture(ax, *args, **kwargs):
        lines = contour(ax, *args, **kwargs)
        shoreline.extend(lines.allsegs[0])
        return lines

    with TemporaryDirectory() as tmp, patch.object(Axes, "contour", capture):
        render(lake, Path(tmp) / "lake.png")
    points = np.concatenate(shoreline)
    assert np.allclose(points.min(axis=0), [1.5, 1.5]), points
    assert np.allclose(points.max(axis=0), [3.5, 3.5]), points
    print("PASS: shoreline contour aligns with the top-view cells")


if __name__ == "__main__":
    main()
