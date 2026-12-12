#!/usr/bin/env python3
"""The selected walk art is installed; tar feet meet the same footprint at every facing.
Exact PNG identity guards installing his selection. The live captures decide perspective and fit.
No simulation: these are defs and art, with no new decision logic.
"""
from pathlib import Path
import hashlib
import xml.etree.ElementTree as ET
from PIL import Image

READS = ['src/RimMandrake/FlowWorks/Source/Pits/Suspension/RM_DeckArt.cs', 'src/RimMandrake/FlowWorks/Source/Hose/RM_MapComponent_Hoses.cs', 'src/RimMandrake/FlowWorks/Defs/Machinery/RM_IndustrialLiquidWorks.xml', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_PumpingStation_Wrecked.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DetoxWorks_Wrecked.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_west.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_west.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_west.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_west.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_west.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_south.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_east.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_north.png', 'src/RimMandrake/FlowWorks/Textures/Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_west.png', 'src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_east.png', 'src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_root.png', 'src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_mid.png', 'src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_tip.png', 'src/RimMandrake/FlowWorks/Textures/RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_solo.png']
PICKS = {'Things/Building/FlowWorks/Machinery/RM_PumpingStation_Wrecked.png': '605d5d2ebd7df39889ddde893179cfafe4259f122e1dfe554ff6733a7b318925', 'Things/Building/FlowWorks/Machinery/RM_DetoxWorks_Wrecked.png': '5f0d0446287053fafb46ceecc4cc250003edd7335190baa715013d2a6275538f', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_south.png': '11b2677690e1ac08cf45d24152085804631ae66a1a2718516c5fa465aebc52f5', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_east.png': '36dde744534558dd8e42815db084a155deafc796baa0a5824752792f81377205', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_north.png': '14cba9916626b21f6b6034d3366203ddd212a8cb9bb628efcdffe799ccd33a06', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Wrecked_west.png': '906a821d2be334bd677c3f7abd90ad4deb408c126c37786c77af1ff967d61338', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_south.png': 'e0b7b6ca93bb55c7e892448d48b7748ce75f3accb3866e42fe28323f80897ec5', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_east.png': 'a01cc0bfbb110c74da1728dbadb81a01ffd24604abe33ec47e736d9a9b48cd94', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_north.png': '1445ac7443e1fe9b4a3f6303dd2e930b4ea7ba0cd5dab0a82f1c4af476415896', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Kludged_west.png': 'f55cfeae3d2665e2df9add165a73480b4b36ca9fc31b71ea49ba3dc46b67d38d', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_south.png': 'f8b56df61f7899434667d1aea3057a9e9b82715e94e74d8310988f547b5e3238', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_east.png': '794a93bd9ceb28d4140a1bca984bd80c071dfc9f7d4d79cd4cb165efd7a4439d', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_north.png': '091bae9d25d350acc1cc90827d56b6a8ffd1c05c92c1f81fbb3a18cdeb0320e2', 'Things/Building/FlowWorks/Machinery/RM_DesalPlant_Repaired_west.png': '5e2d1b07c67769e61eae948b45476bac08aa9652de31a7045e67a85ad9250d70', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_south.png': 'f12399ea0aaa58c03eadb694b77b5e99c1fe8ab6aa0e62c6dba85564ffbeca41', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_east.png': 'c1bc929bc82ace031773ce13e375c4182e5112bb59f2a6987cac10db4a1e0baa', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_north.png': '1f90eaac6e328b7e09af5f8bb3b13e5b7d6da27f76dcb494454db2cf1523fd4d', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Wrecked_west.png': 'fa0128ee07ae4435c8e8bf7b5da17639873b8aac71fded58351cb9ef0f7d6346', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_south.png': 'dd1200635be3b8f053338c769e7b00b8443861ad52a5c17a74fd32910d55b2e1', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_east.png': '1eb8e70f4c78b01edf5dc522f78067ae8acdb2ecec3c80f594d7a84eda2a5305', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_north.png': 'b23d91223e2b47e790318edb376a8c329d98c4e48d068e9d41d39b4d0b3081d0', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Kludged_west.png': 'ceae1fa65aad43bb9f5cdce89b53aae2cc6553b85a1c48d320aaae776395b8b6', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_south.png': '0f33e614c0ff243a3ac1510569df92fbc87e3c59b64c4f7af13122b1df393d95', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_east.png': 'fae9066ddca8beed00d5f5e599af74db282fc946607f416576b754d4d7901c83', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_north.png': '87ed0b59042e39a89735fff11bd0a6a94a15ba6146984ca78d6efc6243631eb1', 'Things/Building/FlowWorks/Machinery/RM_TarRefinery_Repaired_west.png': 'dd829648897fdab41ce3b4e18e47b8d3e81601567ee18439bb829ad057455300', 'RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_east.png': '8682f078e341f7bc8b82b5da2736f45428eba27204c67d86e7bea0fd8e49e565', 'RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_root.png': '3bb47e626092fdda2bc3f153812d2be0e566a04745bf8c845db6f5a02f6276f2', 'RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_mid.png': '0064deb074e791ac2b365fb3b6fa1cc204a6987bfafd8997f697db02fc6c2f9c', 'RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_tip.png': '29efcb36255699ffb8d8358315ba04c53509b2944d8a505e37ccc653a0061472', 'RimMandrake/FlowWorks/SuspensionBridge/Scrapper/RM_SuspensionJetty_Steel_Strip_solo.png': '16e43c878db2e0b00d60df3e24ddce4bf56ea253e14c6e67d51bd43ba35170fb'}
ROOT = Path(__file__).resolve().parents[4]
MOD = ROOT / "src/RimMandrake/FlowWorks"

def check():
    bad = []
    for rel, sha in PICKS.items():
        path = MOD / "Textures" / rel
        if not path.exists() or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
            bad.append("selected picture missing or different: " + rel)
    defs = {d.findtext("defName"): d for d in ET.parse(MOD / "Defs/Machinery/RM_IndustrialLiquidWorks.xml").getroot()}
    for kind in ("TarRefinery", "DesalPlant"):
        for level in ("Wrecked", "Kludged", "Repaired"):
            d = defs["RM_" + kind + "_" + level]
            if d.findtext("graphicData/graphicClass") != "Graphic_Multi":
                bad.append(kind + " " + level + ": four drawings need Graphic_Multi")
            if kind != "TarRefinery":
                continue
            if d.findtext("size") != "(4,2)" or d.findtext("graphicData/drawSize") != "(5.3,5.3)":
                bad.append(kind + " " + level + ": the accepted 4x2, 5.3-square fit is absent")
            for i, side in enumerate(("south", "east", "north", "west")):
                p = MOD / "Textures" / (d.findtext("graphicData/texPath") + "_" + side + ".png")
                off = d.findtext("graphicData/drawOffset" + side.title())
                if not p.exists() or off is None:
                    bad.append(kind + " " + level + " " + side + ": missing picture or offset")
                    continue
                im = Image.open(p).convert("RGBA")
                box = im.getchannel("A").point(lambda v: 255 if v > 128 else 0).getbbox()
                dx, dy, dz = [float(v) for v in off.strip("()").split(",")]
                deep = 4 if i % 2 else 2
                k = 5.3 / im.width
                if abs(dx + ((box[0] + box[2]) / 2 - im.width / 2) * k) > 0.002 or abs(dz - (box[3] - im.height / 2) * k + deep / 2) > 0.002:
                    bad.append(kind + " " + level + " " + side + ": feet miss the footprint")
    rail = (MOD / "Source/Pits/Suspension/RM_DeckArt.cs").read_text()
    body = rail[rail.index("private static void PrintTimberRail("):rail.index("private static void PrintTimberRail(") + 2700]
    if "line + flare + a * k" not in body or "p + flare, H + x.railThick" not in body or "x.railThick * 0.7f" in body:
        bad.append("timber posts must lean outward, with no knee brace")
    feed = (MOD / "Source/Hose/RM_MapComponent_Hoses.cs").read_text()
    body = feed[feed.index("private void DrawFeed("):feed.index("private void DrawFeed(") + 3000]
    if "V2 centre = r.Rect.Centre" not in body or "onNozzle = false;" not in body or "StraightMat(r.Port(), true)" not in body:
        bad.append("pipe feed must run in its own material under the reel to its base centre")
    return bad

if __name__ == "__main__":
    failures = check()
    for failure in failures:
        print("FAIL", failure)
    print("FAIL" if failures else "PASS selected walk pictures and all twelve refinery foot registrations")
    raise SystemExit(bool(failures))
