#!/usr/bin/env python3
"""Selftest for geo_landmarks.py: the checker's rules on a toy graph, resolver sanity probes, and the frozen
landmark files themselves (offline check, no save)."""
import os
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo_landmarks as g

def excluded_tiles_preserve_output():
    with tempfile.TemporaryDirectory() as directory:
        spec = str(Path(directory) / "landmarks.csv")
        output = Path(g.tiles_path(spec))
        frozen = b"frozen landmark tiles\n"
        output.write_bytes(frozen)
        rows = [{"id": "RM_Geo_Test", "centre_tile": "0", "rings": "0"}]
        planet = {"biome": [next(iter(g.EXCLUDED_BIOMES))]}
        with patch.object(g, "read_spec", return_value=rows), patch.object(
            g, "read_neighbours", return_value={0: []}
        ), patch.object(g, "read_geo", return_value={0: (0, 0)}), patch.object(
            g, "load_planet", return_value=planet
        ):
            try:
                g.main(["author", "--spec", spec, "--save", "fixture", "--dump", "fixture", "--rewrite"])
            except SystemExit as exc:
                return "REFUSED" in str(exc) and output.read_bytes() == frozen
            except IndexError:
                return False
            return False


def main():
    rc = g.main(["selftest"])
    if not excluded_tiles_preserve_output():
        print("FAIL an all-excluded author run must refuse and preserve the existing tile list")
        return 1
    print("PASS an all-excluded author run refuses before replacing the existing tile list")
    if rc:
        return rc
    rc = g.main(["check"])
    if rc == 2:
        print("UNMEASURED, not a pass or a fail: the frozen landmark check needs the DefDump")
    return rc


if __name__ == "__main__":
    sys.exit(main())
