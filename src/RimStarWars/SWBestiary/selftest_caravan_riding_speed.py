#!/usr/bin/env python3
"""Offline test for Step 3 (SWBestiary convoy riding speed):
RSW_Bantha, RSW_Dewback and RSW_Dalgo declare vanilla CaravanRidingSpeedFactor in step with MoveSpeed and peer mounts.
"""
import os
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
RACES = os.path.join(HERE, "Defs", "ThingDefs_Races")

EXPECTED = {
    "RSW_Bantha": (4.5, 1.3),   # MoveSpeed 4.5 -> 1.3 (peer with Dromedary 4.3, FoundryBeetle 4.5, Elephant 4.8)
    "RSW_Dewback": (4.7, 1.3),  # MoveSpeed 4.7 -> 1.3 (peer with Fambaa 4.7, Mastmot 4.7, Elephant 4.8)
    "RSW_Dalgo": (5.6, 1.6),    # MoveSpeed 5.6 -> 1.6 (peer with Thrumbo 5.5, Bolotaur 5.5, Horse 5.8)
}


def read_mount(def_name):
    path = os.path.join(RACES, f"{def_name}.xml")
    root = ET.parse(path).getroot()
    for td in root.findall("ThingDef"):
        if td.findtext("defName") == def_name:
            sb = td.find("statBases")
            ms = float(sb.findtext("MoveSpeed"))
            crf_raw = sb.findtext("CaravanRidingSpeedFactor")
            crf = float(crf_raw) if crf_raw is not None else None
            return ms, crf
    raise AssertionError(f"{def_name} not found in {path}")


def main():
    fails = []
    for dn, (want_ms, want_crf) in EXPECTED.items():
        ms, crf = read_mount(dn)
        ok = abs(ms - want_ms) < 1e-4 and crf is not None and abs(crf - want_crf) < 1e-4
        print(f"{'PASS' if ok else 'FAIL'}: {dn} MoveSpeed={ms} CaravanRidingSpeedFactor={crf} (want {want_crf})")
        if not ok:
            fails.append(dn)
    # Monotonicity: faster Dalgo must have strictly higher CaravanRidingSpeedFactor than plodding Bantha/Dewback
    _, crf_bantha = read_mount("RSW_Bantha")
    _, crf_dewback = read_mount("RSW_Dewback")
    _, crf_dalgo = read_mount("RSW_Dalgo")
    mono = (
        crf_bantha is not None
        and crf_dewback is not None
        and crf_dalgo is not None
        and 1.2 <= crf_bantha <= crf_dewback < crf_dalgo <= 1.8
    )
    print(f"{'PASS' if mono else 'FAIL'}: speed order Bantha({crf_bantha}) <= Dewback({crf_dewback}) < Dalgo({crf_dalgo})")
    if not mono:
        fails.append("monotonicity")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
