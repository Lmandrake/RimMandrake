#!/usr/bin/env python3
"""Keep a source sprite's sort order when a wilt-stage suffix is added."""

from itertools import pairwise
from pathlib import Path


READS = [
    "src/RimMandrake/Pyrelands/Textures/Things/Plant/RM_FE_EmberGrass",
    "src/RimMandrake/Pyrelands/Textures/Things/Plant/RM_FE_Quickgrass",
    "src/RimMandrake/Pyrelands/Textures/Things/Plant/RM_FE_QuickgrassStages/Half",
    "src/RimMandrake/Pyrelands/Textures/Things/Plant/RM_FE_QuickgrassStages/Sprout",
]


def main():
    for folder in map(Path, READS):
        names = sorted(path.stem.casefold() for path in folder.iterdir()
                       if path.is_file() and path.suffix.lower() == ".png")
        assert names, f"{folder} has no source sprites"
        for first, second in pairwise(names):
            # A suffix on the shorter name can sort against the next character of the longer name.
            assert not second.startswith(first), f"{folder}: {first} is a prefix of {second}"
    print("PASS: no wither-variant sprite name is a prefix of another")


if __name__ == "__main__":
    main()
