#!/usr/bin/env python3
"""selftest_weapon_sizes.py -- a named variant of a KotOR weapon is drawn about as big as the plain weapon it varies.

The variants once drew through ModularWeapons2, whose graphic shrank the picture to half; when that mod was stripped the
doubled drawSize stayed, and 92 weapons showed at twice their size in the hand. Run bare; exit 0 = clean, 1 = a failure."""
import sys
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

DEFS = Path(__file__).resolve().parent / "Defs/Absorbed_KotorWeapons/ThingDefs_Weapons"
MOST = 1.7      # Bacca's great sword is 1.6 times a plain vibrosword; the fault was 2.0

# still doubled: Tusken gear belongs to the open line RIMMANDRAKE_REDRAW_TUSKEN_RAIDERS_TO_BEAST_ART_QUALITY
OTHER_LINE = {"guy762_slugrifle_tusken"}


def oversized(defs: Path) -> tuple:
    """(weapons read, [(defName, drawSize, the smallest drawSize of its family)])."""
    family = defaultdict(list)
    for x in sorted(defs.glob("*.xml")):
        for d in ET.parse(x).getroot().findall("ThingDef"):
            tex, size = d.findtext("graphicData/texPath"), d.findtext("graphicData/drawSize")
            if tex and size:
                family[tex.split("/")[-1].split("_")[0]].append((d.findtext("defName"), float(size)))
    bad = [(n, s, min(v for _, v in rows)) for rows in family.values() for n, s in rows
           if s > MOST * min(v for _, v in rows) and n not in OTHER_LINE]
    return sum(map(len, family.values())), bad


def main() -> int:
    n, bad = oversized(DEFS)
    if n < 100:
        print(f"FAIL read only {n} weapons under {DEFS}: the folder moved")
        return 1
    for name, size, least in bad:
        print(f"FAIL {name} draws at {size:g}, its plain weapon at {least:g}")
    print(f"selftest_weapon_sizes: {n} weapons, {len(bad)} too big for their family")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
