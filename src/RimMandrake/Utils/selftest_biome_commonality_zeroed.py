#!/usr/bin/env python3
"""selftest_biome_commonality_zeroed.py -- offline selftest for biome_commonality_zeroed.py.

Verifies that:
1. `ours()` reads our live biome casts (inline BiomeDefs/*.xml AND UtinniPatches/Patches/WildAnimals_*.xml,
   both leading-slash and bare xpaths, inside <Operation>, <match>, or <li>) rather than exiting UNMEASURED
   on the retired BiomeCast_Ashkarr.xml.
2. `ours(paths=...)` still refuses (SystemExit with UNMEASURED) when given no readable cast files or files
   that parse to zero entries (never a silent empty-dict false clean).
3. CLI modes (`--capture`, `--ours`, `--animal`) work end-to-end against a synthetic capture and mark `*`
   only on entries our own cast writes.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, "biome_commonality_zeroed.py")
sys.path.insert(0, HERE)
import biome_commonality_zeroed as bcz  # noqa: E402

FAILS = []
CHECKED = [0]


def check(label, cond, detail=""):
    CHECKED[0] += 1
    if cond:
        print("  ok   %s" % label)
    else:
        print("  FAIL %s%s" % (label, ("  -- " + str(detail)) if detail else ""))
        FAILS.append(label)


def main():
    # 1. ours() parses live repo BiomeDefs + WildAnimals_*.xml (not deleted BiomeCast_Ashkarr.xml)
    try:
        mine = bcz.ours()
        check("ours() succeeds against live repo cast files", isinstance(mine, dict) and len(mine) > 0,
              type(mine))
    except SystemExit as exc:
        check("ours() succeeds against live repo cast files", False, exc)
        mine = {}

    # Pyrelands has inline RM_ creatures (BiomeDefs/Pyrelands.xml) AND patch RSW_ creatures (WildAnimals_Pyrelands.xml)
    pyre = mine.get("RM_Pyrelands", {})
    check("ours() includes inline BiomeDef wildAnimals for RM_Pyrelands",
          any(k.startswith("RM_") for k in pyre), sorted(pyre)[:6])
    check("ours() includes WildAnimals_Pyrelands.xml patch entry RSW_Gizka",
          "RSW_Gizka" in pyre, sorted(pyre)[:10])
    # WildAnimals_TwilightSea.xml uses a leading-slash xpath (/Defs/BiomeDef[defName="RM_TwilightSea"]/wildAnimals)
    twi = mine.get("RM_TwilightSea", {})
    check("ours() handles leading-slash WildAnimals_TwilightSea.xml patch entries",
          any(k.startswith("RSW_") for k in twi), sorted(twi)[:10])

    # 2. ours(paths=...) must still refuse on empty/missing/zero-entry inputs (never a false clean)
    for label, arg in (
        ("empty paths list", []),
        ("missing file path", [os.path.join(HERE, "__no_such_cast_file__.xml")]),
    ):
        try:
            bcz.ours(paths=arg)
            check("ours(%s) refuses with UNMEASURED" % label, False, "returned instead of SystemExit")
        except TypeError as exc:
            check("ours(%s) refuses with UNMEASURED" % label, False, exc)
        except SystemExit as exc:
            check("ours(%s) refuses with UNMEASURED" % label, "UNMEASURED" in str(exc), exc)

    with tempfile.TemporaryDirectory() as td:
        empty_xml = os.path.join(td, "empty.xml")
        with open(empty_xml, "w", encoding="utf-8") as fh:
            fh.write("<Defs><ThingDef><defName>NotABiome</defName></ThingDef></Defs>\n")
        try:
            bcz.ours(paths=[empty_xml])
            check("ours(zero-entry xml) refuses with UNMEASURED", False, "returned instead of SystemExit")
        except TypeError as exc:
            check("ours(zero-entry xml) refuses with UNMEASURED", False, exc)
        except SystemExit as exc:
            check("ours(zero-entry xml) refuses with UNMEASURED", "UNMEASURED" in str(exc), exc)

        # 3. End-to-end CLI probes against a synthetic capture
        cap = os.path.join(td, "cap")
        os.makedirs(os.path.join(cap, "defs"))
        payload = {
            "defs": [
                {
                    "defName": "RM_Pyrelands",
                    "fields": {
                        "wildAnimals": [
                            {"animal": "RSW_Gizka", "commonality": 0},
                            {"animal": "RSW_Iriaz", "commonality": 0.5},
                            {"animal": "StrayCutAnimal", "commonality": 0},
                        ]
                    },
                },
                {
                    "defName": "ForeignBiome",
                    "fields": {
                        "wildAnimals": [
                            {"animal": "ForeignZero", "commonality": 0},
                            {"animal": "ForeignLive", "commonality": 1.0},
                        ]
                    },
                },
            ]
        }
        with open(os.path.join(cap, "defs", "BiomeDef.json"), "w", encoding="utf-8") as fh:
            json.dump(payload, fh)

        p_all = subprocess.run([sys.executable, TOOL, "--capture", cap],
                               capture_output=True, text=True, timeout=60)
        check("CLI default (--capture) exits 0", p_all.returncode == 0, p_all.stderr)
        check("CLI default marks our cast entry RSW_Gizka* and leaves StrayCutAnimal unmarked",
              "RSW_Gizka*" in p_all.stdout and "StrayCutAnimal*" not in p_all.stdout
              and "StrayCutAnimal" in p_all.stdout and "ForeignBiome" in p_all.stdout,
              p_all.stdout)

        p_ours = subprocess.run([sys.executable, TOOL, "--capture", cap, "--ours"],
                                capture_output=True, text=True, timeout=60)
        check("CLI --ours exits 0", p_ours.returncode == 0, p_ours.stderr)
        check("CLI --ours scopes to our biomes only (includes RM_Pyrelands, excludes ForeignBiome)",
              "RM_Pyrelands" in p_ours.stdout and "RSW_Gizka*" in p_ours.stdout
              and "ForeignBiome" not in p_ours.stdout,
              p_ours.stdout)

        p_ani = subprocess.run([sys.executable, TOOL, "--capture", cap, "--ours", "--animal"],
                               capture_output=True, text=True, timeout=60)
        check("CLI --ours --animal exits 0 and reports RSW_Gizka ALWAYS OFF",
              p_ani.returncode == 0 and "RSW_Gizka" in p_ani.stdout and "ALWAYS OFF" in p_ani.stdout
              and "ForeignZero" not in p_ani.stdout,
              p_ani.stdout + p_ani.stderr)

        p_miss = subprocess.run([sys.executable, TOOL, "--capture", td],
                                capture_output=True, text=True, timeout=60)
        check("CLI missing BiomeDef.json exits nonzero with UNMEASURED",
              p_miss.returncode != 0 and "UNMEASURED" in (p_miss.stdout + p_miss.stderr),
              (p_miss.returncode, p_miss.stderr))

    print("\n%d assertion(s) checked, %d failed" % (CHECKED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
