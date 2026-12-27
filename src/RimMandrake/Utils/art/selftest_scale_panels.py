#!/usr/bin/env python3
"""selftest_scale_panels.py — the scaled portrayal is on EVERY biome sheet (owner, 2026-10-05: "You also did not
include the scaled portrayal on that sheet"). Asserts, on the sheets as built: each carries scale items with a
picture (scale_ image), and the ground colour of Leaning Scrub is measured from a real texture."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import art_sheet as A  # noqa: E402

FAILS = []


def check(cond, msg):
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        FAILS.append(msg)


def main():
    sheets = sorted(A.BIOME_OUT.glob("*_sheet_*.html"))
    check(len(sheets) >= 20, f"sanity probe: found {len(sheets)} built biome sheets")
    total_rows = 0
    for f in sheets:
        h = f.read_text()
        m = re.search(r'<script id="ITEMS" type="application/json">(.*?)</script>', h, re.S)
        # No ITEMS block means the instrument cannot see this sheet's rows: FAIL, never a vacuous pass.
        check(m is not None, f"{f.stem}: ITEMS block found")
        items = json.loads(m.group(1)) if m else []
        total_rows += len(items)
        pictures = [(i.get("scale") or {}).get("img") for i in items]
        n = sum(1 for picture in pictures if picture and (f.parent / picture).is_file())
        check(n > 0 or not items, f"{f.stem}: {n} of {len(items)} rows carry a scale panel picture")
    check(total_rows > 0, f"sanity probe: the built sheets carry {total_rows} rows in all")
    rgb, src = A.measure_ground("RM_LeaningScrub")
    check(rgb is not None and "Sand" in src, f"Leaning Scrub ground measured: {rgb} from {src}")
    source_xml_fallback()
    runtime_offset_axes()
    print(f"{len(FAILS)} failed" if FAILS else "all passed")
    return 1 if FAILS else 0


def source_xml_fallback():
    """A plant NEWER than the live dump is sized from its source XML (ParentName followed within src/, engine defaults at
    a vanilla parent) and stays FALLBACK — never "measured" — with the real quad, so a tree is not drawn as one cell."""
    import tempfile
    import scale_panel as SP
    with tempfile.TemporaryDirectory() as td:
        d = Path(td) / "src" / "ModX" / "Defs"
        d.mkdir(parents=True)
        (d / "a.xml").write_text('<Defs><ThingDef ParentName="TreeBase" Name="ST_TreeAbs" Abstract="True">'
                                 '<plant><visualSizeRange>4~7.5</visualSizeRange></plant></ThingDef>'
                                 '<ThingDef ParentName="ST_TreeAbs"><defName>ST_NewTree</defName></ThingDef>'
                                 '<ThingDef ParentName="BuildingBase"><defName>ST_NotPlant</defName></ThingDef></Defs>')
        R = SP.Resolver()
        R.SRC_ROOT = Path(td) / "src"
        z = R.size({"key": "ST_NewTree", "defNames": ["ST_NewTree"]})
        check(z["status"] == "fallback" and z.get("kind") == "plant" and z.get("quad") == 7.5 and z.get("cells") == 7.5,
              f"source-XML tree: inherited visualSizeRange 7.5 x engine drawSize 1 = 7.5-cell quad, FALLBACK: {z.get('quad')} {z['status']}")
        check(z["source"].startswith("FALLBACK from source XML") and "TreeBase" in z["source"],
              f"source-XML size names its file, its chain and FALLBACK: {z['source'][:120]}")
        n = R.size({"key": "ST_NotPlant", "defNames": ["ST_NotPlant"]})
        check(n.get("cells") == 1.0 and "1 cell" in n["source"], "a non-plant missing from the dump keeps the 1-cell FALLBACK")
        m = R.size({"key": "ST_Absent", "defNames": ["ST_Absent"]})
        check(m.get("cells") == 1.0 and m["status"] == "fallback", "a def in neither dump nor src keeps the 1-cell FALLBACK")


def runtime_offset_axes():
    """A manifest offset of RimWorld's 3-axis drawOffset (x, y, z) is reduced to the panel's (x, z); other lengths refuse."""
    import scale_panel as SP
    base = {"drawSize": [2, 3], "source": "t"}
    two = SP.runtime_size("K", dict(base, offset=[0.5, 1.0]))["offset"]
    three = SP.runtime_size("K", dict(base, offset=[0.5, 9.0, 1.0]))["offset"]
    check(two == [0.5, 1.0] and three == [0.5, 1.0], f"runtime offset (x,z) and (x,y,z) both give x,z: {two} {three}")
    from PIL import Image
    gold = [(232, 182, 76, 255) in Image.Image.getdata(SP._scene(Image.new("RGBA", (8, 8)), SP.runtime_size("K", dict(base, footprint=fp)), 32, None))
            for fp in ([1, 1], [0, 0])]
    check(gold == [True, False], f"a footprint is outlined; [0, 0] says the thing has none: {gold}")
    try:
        SP.runtime_size("K", dict(base, offset=[1.0]))
        check(False, "a 1-value offset is refused")
    except ValueError as e:
        check("K" in str(e), "a 1-value offset is refused, naming the key")


if __name__ == "__main__":
    sys.exit(main())
