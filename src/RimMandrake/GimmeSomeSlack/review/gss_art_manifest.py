#!/usr/bin/env python3
"""Every texture Gimme Some Slack ships (plus the hose art that moved to FlowWorks), as review-sheet rows.

Most GSS art is drawn by C# (cords, junctions, plugs, wall holes, the tap clamp, span wires), so no ThingDef names it
and a def-driven art sheet cannot see it (the 2026-10-11 owner-walk sheet showed 4 rows for that reason). This walks the
Textures folders and gives each picture its PART, its LOOK (Scrapper / Industrial / Modern / Futuristic) and the size the
game draws it at, each size citing the source line that sets it. A texture no rule covers is an ERROR, never dropped.

    python3 src/RimMandrake/GimmeSomeSlack/review/gss_art_manifest.py            # writes gss_art_manifest.json beside it
    python3 src/RimMandrake/Utils/art/art_sheet.py --textures <that json> --name gss_all_art --label "..."
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[3]
GSS_TEX = REPO / "src/RimMandrake/GimmeSomeSlack/Textures"
FW_TEX = REPO / "src/RimMandrake/FlowWorks/Textures"
OUT = HERE / "gss_art_manifest.json"

LOOKS = ["Scrapper", "Industrial", "Modern", "Futuristic"]
# the ground-cord families behind each look (GimmeSomeSlackMod.StyleLabel, CordMaterials.Family)
FAMILY_LOOK = {"StarWars": "Industrial", "ExtCord": "Modern", "Cybertek": "Futuristic"}

AER = "Source/Aerial/RM_MapComponent_Aerial.cs"
CORDS = "Source/SectionLayer_RM_MessyCords.cs"
CB = "Source/Core/CordBuilder.cs"

# part -> (label, drawSize [w, h] in cells, footprint, source)
# the mast head is an overlay quad, not the mast's (2,4) graphic: TEXTURE WIDTH / 128 cells wide x 1 cell (main() sets the width
# per row from its own picture: 256 px style art -> 2 x 1, the 128 px base art -> 1 x 1)
MAST_TOP_SRC = f"{AER} DrawTops: plane10 scaled (top.mainTexture.width / 128f, 1, 1), i.e. texture px / 128 cells x 1 cell"
MAST_TOPS = ("AerialMastTop", "AerialLampMastTop")
STRAND = ([0.32, 0.08], "SectionLayer_RM_MessyCords.StrandWidth 0.08 cells across; RibbonInto tiles one texture every width*4 = 0.32 cells along the cord")
PARTS = {
    "TapClamp":        ("power-tap clamp", [1.5, 1.5], f"{AER}:129 TapSize = 1.5 (v3 upright clamp, bite = canvas centre, jaws on their cord AerialMath.TapBiteInset 0.12 in from the node)"),
    "AerialMast":      ("power mast", [2.0, 4.0], "Defs/Aerial/RM_AerialAnchors.xml + RM_AerialStyles.xml drawSize (2,4)"),
    "AerialMastTop":   ("power mast head (drawn above pawns)", [2.0, 1.0], MAST_TOP_SRC),
    "AerialLampMast":  ("lamp mast", [2.0, 4.0], "Defs/Aerial drawSize (2,4)"),
    "AerialLampMastTop": ("lamp mast head (drawn above pawns)", [2.0, 1.0], MAST_TOP_SRC),
    "WallBracket":     ("wall bracket", [1.0, 1.0], "Defs/Aerial drawSize (1,1), Graphic_Multi per facing"),
    "Insulator":       ("insulator", [0.25, 0.25], "AerialMaterials insulator overlay — size NOT located in source; 0.25 cells is an estimate"),
    "PoleTopDown":     ("pole seen from above", [1.0, 1.0], "AerialMaterials pole overlay — size NOT located in source; 1 cell is an estimate"),
    "SpanWire":        ("overhead span wire", [0.38, 0.095], "AerialMaterials.WidthOf 0.095 cells across; tiled at width*4 along the span"),
    "SpanShadow":      ("span wire shadow", [1.68, 0.42], "SectionLayer_RM_AerialGround.ShadowWidth 0.42 cells across, tiled at width*4"),
    "Strand":          ("ground cord", *STRAND),
    "StrandShadow":    ("ground cord shadow", [0.52, 0.13], "SectionLayer_RM_MessyCords.ShadowWidth 0.13 cells across, tiled at width*4"),
    "Junction_T":      ("cord junction (T, taped)", [1.15, 1.15], f"{CB}:501 JunctionScale 1.15"),
    "Junction_X":      ("cord junction (X, tin)", [1.15, 1.15], f"{CB}:501 JunctionScale 1.15 (pile junctions 0.6-1.05)"),
    "Plug":            ("plug", [0.55, 0.55], f"{CB}:502 PlugScale 0.55"),
    "PlugTop":         ("plug seated face-on in a socket", [0.3425, 0.3425], f"{CB} PlugTopScale 0.3425"),
    "CableTie":        ("cable tie band", [0.16, 0.16], f"{CB} CableTieScale 0.16"),
    "WallOutlet":      ("wall outlet (Modern cord plugs into a wall)", [0.8, 0.8], "Source/Core/WallMount.cs OutletDecal: v 0.277-0.727 drawn PlateAcross 0.36 across, so the whole art is 0.36 / 0.45 = 0.8 cells; foreshortened by Squash on the face"),
    "WallOutlet_Plugged": ("wall outlet, plug seated", [0.8, 0.8], "Source/Core/WallMount.cs OutletDecal (CordMaterials.OutletPlugged, same crop as WallOutlet)"),
    "StubWall":        ("wall hole (cord enters a wall)", [1.0, 1.0], "Source/Core/WallMount.cs PlateAcross, cropped to the plate; shown as the whole 1-cell art"),
    "StubRock":        ("rock hole (cord enters rock)", [1.0, 1.0], "Source/Core/WallMount.cs PlateAcross, cropped to the hole; shown as the whole 1-cell art"),
    "EndFrayed_Dead":  ("cut cord end, dead", [0.5, 0.5], f"{CB}:755 fray decal scale 0.5"),
    "EndFrayed_Live":  ("cut cord end, live (sparking)", [0.5, 0.5], f"{CB}:755 fray decal scale 0.5"),
    "PowerStrip":      ("power strip, lit", [0.8, 0.4], f"{CB}:782 scale 0.8, DecalAspect 0.5"),
    "PowerStrip_Off":  ("power strip, dark", [0.8, 0.4], f"{CB}:782 scale 0.8, DecalAspect 0.5"),
    "PowerSwitch":     ("power switch, on", [1.0, 1.0], "Defs/RM_ConduitStyles.xml: inherits vanilla PowerSwitch graphic (1x1)"),
    "PowerSwitch_Off": ("power switch, off", [1.0, 1.0], "Defs/RM_ConduitStyles.xml: inherits vanilla PowerSwitch graphic (1x1)"),
    "StandingLamp":    ("standing lamp", [1.0, 1.0], "Defs/RM_ConduitStyles.xml: inherits vanilla StandingLamp graphic (1x1)"),
    "SparkGlow":       ("spark glow", [0.5, 0.5], "CordMaterials.SparkGlow mote — size NOT located in source; 0.5 cells is an estimate"),
    # new parts go at the END: a row's key holds its part's rank here, and his decisions are filed under row keys
    "WallLamp":        ("wall lamp", [1.0, 1.0], "Defs/Aerial/RM_ConduitStyles.xml WallLamp_<Look>: Graphic_WallLampLook, no drawSize set (1x1), Graphic_Multi per facing"),
    "LookIcon":        ("look icon (menu picture, never drawn on the map)", [1.0, 1.0], "ConduitStyles.LookIconPath, a float-menu icon: it has no size in cells; shown at 1 cell"),
    "Battery":         ("battery in a look", [2.0, 3.0], "Defs/Aerial/RM_ConduitStyles.xml Battery_<Look>: Graphic_Multi, drawSize (2,3) as vanilla's battery; the east picture is drawn turned"),
    "PowerSwitch_Unlit": ("power switch, on, its glow out (no power)", [1.0, 1.0], "SwitchLightDraw.DrawGlowOut: drawn over the Futuristic closed switch at the switch's own size"),
    "ShockFloor":      ("shock floor mat", [1.0, 1.0], "Defs/Aerial/RM_ShockFloor.xml: drawSize (1,1), Graphic_Single per look"),
}
# FlowWorks hoses (moved there 2026-10-11): HoseMath / RM_MapComponent_Hoses constants (selftest_gss_art_manifest_sizes.py
# re-reads the width, wrap, lip and fitting constants from the C#, so a retune there fails the test instead of silently
# mis-sizing the sheet; the strand tile lengths and the reel drawSize are not pinned). Sizes are the shipped nominal case:
# WidthScale 1, an empty (flat) hose, a mid-hose fitting (a port coupling is drawn larger by its `widen`).
HM = "FlowWorks Source/Hose/HoseMath.cs"
HC = "FlowWorks Source/Hose/RM_MapComponent_Hoses.cs"
HOSE_W = 0.18                                   # HoseMath.FlatVisible (x WidthScale 1, the shipped thickness)
PIECE_BAND = 0.25                               # HoseMath.PieceBand: a fitting canvas's hose band
WRAP_K, WRAP_LEN, BIND_BAND = 1.3, 0.6, 0.95    # HoseMath.WrapK, HoseMath.WrapLength, RM_MapComponent_Hoses.BindBand
FIT_MAX = {"Coupling": 0.508, "Nozzle": 0.375, "EndCap": 0.344}   # HoseMath.CouplingMax, NozzleMax, EndCapMax


def fitting_size(max_band: float) -> float:
    """HoseMath.FittingSize: matched to the hose by its band, never wider than 0.95 x the wrap."""
    return round(min(HOSE_W / PIECE_BAND, 0.95 * WRAP_K * HOSE_W / max_band), 3)


HOSE = {
    "Strand_Flat":     ("hose, flat", [HOSE_W * 4, HOSE_W], f"{HM} FlatVisible {HOSE_W} cells across; tiled at width*4 (tile length estimated)"),
    "Strand_Plump":    ("hose, full", [HOSE_W * 4, HOSE_W], f"{HM} FlatVisible {HOSE_W} (+PlumpExtra 0.05) across; tile length estimated"),
    "Strand_Shadow":   ("hose shadow", [HOSE_W * 4, HOSE_W], "FlowWorks hose shadow at hose width; tile length estimated"),
    "Reel_PumpHookup": ("hose reel, stored", [2.15, 2.15], "FlowWorks Defs/Hose/RM_HoseReel*.xml drawSize (2.15,2.15)"),
    "Reel_Deployed":   ("hose reel, laid out", [2.15, 2.15], "FlowWorks reel drawSize (2.15,2.15)"),
    # Binding: the wrap, drawn len x across (HC Wrap -> PieceXZ(hm.Binding, .., WrapLength, WrapWidth(vis) / BindBand)), never a square
    "Binding":         ("hose binding wrap", [WRAP_LEN, round(WRAP_K * HOSE_W / BIND_BAND, 3)],
                        f"{HC} Wrap: PieceXZ(Binding, WrapLength {WRAP_LEN} along x WrapWidth(vis)=WrapK {WRAP_K} x {HOSE_W} / BindBand {BIND_BAND} across)"),
    # Mouth: EDGE-ON, a lip line (HoseMath.OpenEndLip: along 0.08 x vis, across 0.86 x vis), never a face-on disc
    "Mouth":           ("hose open mouth (EDGE-ON lip, seen side-on)", [round(0.08 * HOSE_W, 4), round(0.86 * HOSE_W, 4)],
                        f"{HM} OpenEndLip: drawn edge-on, along 0.08 x {HOSE_W} by across 0.86 x {HOSE_W} (HC PieceXZ(hm.Mouth, .., lipAlong, lipAcross))"),
}
for _p in ("Coupling_Brass", "Coupling_Bare", "Nozzle", "Nozzle_Bare", "EndCap", "EndCap_Bare"):
    _mb = FIT_MAX[_p.split("_")[0]]
    HOSE[_p] = (("hose " + _p.replace("_", " ").lower()), [fitting_size(_mb)] * 2,
                f"{HM} FittingSize(vis {HOSE_W}, PieceBand {PIECE_BAND}, maxBand {_mb}) = min(vis/band, 0.95 x wrap/maxBand)")
LOOK_ORDER = {l: i for i, l in enumerate(LOOKS)}


def png_width(path: Path) -> int:
    """A PNG's pixel width from its IHDR (bytes 16-20), no image library needed."""
    head = path.read_bytes()[:24]
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit(f"not a PNG: {path}")
    return int.from_bytes(head[16:20], "big")


def classify_gss(rel: str):
    """rel under Textures/ -> (part, look, variant, res) or None."""
    res = re.sub(r"\.png$", "", rel)
    p = res.split("/")[2:]                       # drop RimMandrake/GimmeSomeSlack
    variant = ""
    if p[0] == "Aerial":
        if len(p) >= 4 and p[1] == "Styles":
            look, name = p[2], p[3]
        else:
            look, name = ({"TapClamp": "Scrapper", "Insulator": "shared", "PoleTopDown": "shared", "SpanWire": "shared",
                           "SpanShadow": "shared"}.get(p[1], "base")), p[1]
        name = re.sub(r"_(north|east|south|west)$", "", name)
        res = re.sub(r"_(north|east|south|west)$", "", res)
        return name, look, variant, res
    if p[0] == "Styles":
        fam = p[1]
        if fam in LOOKS:
            look, name = fam, p[2]
        elif fam == "ExtCord" and len(p) == 4:      # ExtCord/<Colour>/<slot>
            look, variant, name = "Modern", p[2], p[3]
        else:
            look, name = FAMILY_LOOK[fam], p[2]
        if name.startswith("WallLamp_") or name.startswith("Battery_"):          # Graphic_Multi: the facings are one picture's row
            name, res = (re.sub(r"_(north|east|south|west)$", "", x) for x in (name, res))
        name = re.sub(r"_p\d+$", "", name)
        if name.startswith("Strand_"):
            variant, name = name[len("Strand_"):], "Strand"
        return name, look, variant, res
    if p[:2] == ["UI", "Looks"] and len(p) == 3 and p[2] in LOOKS:
        return "LookIcon", p[2], "", res          # UI/Looks/<Look>: that look's icon in every look menu
    if p[0] == "ShockFloor" and len(p) == 2 and p[1].startswith("ShockFloor_"):
        return "ShockFloor", p[1][len("ShockFloor_"):], "", res
    name = re.sub(r"_p\d+$", "", p[0])          # Junction_X_p1..p14, PowerSwitch_p1..: pile-variant copies of one part
    alias = {"Strand_Jawa": ("Strand", "Jawa"), "Strand_ScrapTaped": ("Strand", "ScrapTaped"), "Junction_Tape": ("Junction_T", ""), "Junction_Tin": ("Junction_X", "")}
    if name in alias:
        name, variant = alias[name]
    if name == "ConduitTransparent":
        return None                               # an invisible 1-px placeholder the clamp def carries; nothing to judge
    return name, "Scrapper" if name in PARTS and name not in ("StrandShadow", "SparkGlow") else "shared", variant, res


def classify_hose(rel: str):
    res = re.sub(r"\.png$", "", rel)
    res = re.sub(r"_(north|east|south|west)$", "", res)   # the reel's Graphic_Multi facings are one picture's row
    p = res.split("/")[3:]                       # drop RimMandrake/FlowWorks/Hose
    if p[0] == "Styles":
        return p[2], p[1], "", res
    return p[0], ("shared" if p[0] == "Strand_Shadow" else "Scrapper"), "", res


def row(part, look, variant, res_list, table, section, rk):
    label, ds, src = table[part]
    if section == "GSS" and part in MAST_TOPS:      # an overlay quad whose width is its own picture's (MAST_TOP_SRC)
        widths = {png_width(GSS_TEX / f"{r}.png") for r in res_list}
        if len(widths) != 1:
            raise SystemExit(f"{part} {look}: its pictures differ in width {sorted(widths)}; one row cannot hold one size")
        ds = [widths.pop() / 128, 1.0]
    lk = look if look in LOOKS else ("all looks" if look == "shared" else "base def art (when no look is set)")
    if section == "GSS" and part == "SpanWire":
        if look == "Futuristic":
            ds = [0.266, 0.0665]
            src = "AerialMaterials.WidthOf: WireWidth 0.095 x FuturisticWidthFactor 0.7, tiled at width*4"
        elif look == "shared":
            lk = "Scrapper, Industrial, Modern"
    li = LOOK_ORDER.get(look, 9 if look == "base" else 8)
    key = f"{section}_{rk:02d}_{part}_{li}{look}" + (f"_{variant}" if variant else "")
    return {"key": key, "part": part, "look": look, "variant": variant, "section": section,
            "label": f"{label} — {lk}" + (f" ({variant})" if variant else ""),
            "resources": sorted(set(res_list)),
            "size": {"drawSize": ds, "footprint": [max(1, round(ds[0])), max(1, round(ds[1]))] if max(ds) >= 1 else [1, 1],
                     "source": src}}


def main():
    rows, unknown = {}, []
    part_rank = {p: i for i, p in enumerate(PARTS)}
    for f in sorted(GSS_TEX.rglob("*.png")):
        rel = f.relative_to(GSS_TEX).as_posix()
        c = classify_gss(rel)
        if c is None:
            continue
        part, look, variant, res = c
        if part not in PARTS:
            unknown.append(rel)
            continue
        k = ("GSS", part, look, variant)
        rows.setdefault(k, set()).add(res)
    # Futuristic falls back to the shared picture but draws a narrower ribbon.
    shared_span = ("GSS", "SpanWire", "shared", "")
    if shared_span in rows:
        rows.setdefault(("GSS", "SpanWire", "Futuristic", ""), rows[shared_span])
    hose_rank = {p: i for i, p in enumerate(HOSE)}
    for f in sorted((FW_TEX / "RimMandrake/FlowWorks/Hose").rglob("*.png")):
        rel = f.relative_to(FW_TEX).as_posix()
        part, look, variant, res = classify_hose(rel)
        if part not in HOSE:
            unknown.append(rel)
            continue
        rows.setdefault(("ZFW", part, look, variant), set()).add(res)
    if unknown:
        print("UNCLASSIFIED textures (add a rule):\n  " + "\n  ".join(unknown), file=sys.stderr)
        return 2
    out = []
    for (sec, part, look, variant), res in rows.items():
        if sec == "GSS":
            out.append(row(part, look, variant, res, PARTS, "GSS", part_rank[part]))
        else:
            r = row(part, look, variant, res, HOSE, "ZFW", hose_rank[part])
            r["label"] = "MOVED TO FLOWWORKS — " + r["label"]
            out.append(r)
    # the clamp's former texture path (MessyConduit, before the 2026-10-05 rename) so its older pictures show on the row
    for r in out:
        if r["part"] in PARTS and r["section"] == "GSS":
            r["former"] = [x.replace("RimMandrake/GimmeSomeSlack/", "RimMandrake/MessyConduit/") for x in r["resources"]]
    # a row keeps only renders of its own look (a render joined by the bare part name, e.g. "Strand", fits every look)
    fam = {"Scrapper": "Jawa|scrapper", "Industrial": "StarWars|industrial", "Modern": "ExtCord|modern",
           "Futuristic": "Cybertek|futuristic"}
    for r in out:
        if r["look"] in fam:
            r["render_match"] = fam[r["look"]] + ("|Hose" if r["section"] == "ZFW" and r["look"] == "Scrapper" else "")
        elif r["section"] == "ZFW":
            r["render_match"] = "Hose"
    # the clamp rows keep only renders meant for their own look (new candidates; the Scrapper row also the 10-03 render)
    for r in out:
        if r["part"] == "TapClamp" and r["section"] == "GSS":
            lk = r["look"].lower()
            r["render_match"] = f"tapclamp_v3_{lk}" + ("|Jawa_TapClamp" if lk == "scrapper" else "")
            r["jobs"] = [f"gss_tapclamp_v3_{lk}_c{n}" for n in (1, 2)] + (["RM_MessyConduit_Jawa_TapClamp"] if lk == "scrapper" else [])
        if r["part"] == "SpanShadow":     # the shipped span shadow is script-drawn; its render (queued 2026-10-11)
            r["jobs"] = ["gss_spanshadow_v2"]
    out.sort(key=lambda r: r["key"])
    n_tex = sum(1 for _ in GSS_TEX.rglob("*.png")) + sum(1 for _ in (FW_TEX / "RimMandrake/FlowWorks/Hose").rglob("*.png"))
    n_fw = sum(1 for r in out if r["section"] == "ZFW")
    lead = (f"<div style='border:2px solid #c9a227;padding:10px 14px;margin:0 0 12px;font-size:15px;line-height:1.5'>"
            f"<b>1. What this is:</b> every picture Gimme Some Slack draws in the game — {len(out) - n_fw} rows, one per part per look "
            f"(Scrapper, Industrial, Modern, Futuristic; Modern cords also per colour), each at its true in-game size beside a human, "
            f"the same part's looks banded together. The power-tap clamp is first; the last {n_fw} rows are hose art that "
            f"<b>moved to FlowWorks</b>.<br>"
            f"<b>2. What you rule on:</b> for each picture in each look, keep it or redo it (say why in the note). "
            f"The clamp rows also hold the new clamp candidates — pick one per look.<br>"
            f"<b>3. Your clicks save automatically.</b> The blue IN GAME frame is only the agent's starting point (a prefill, "
            f"counted separately), never your choice; nothing installs until you say the sheet is done.</div>")
    comp = "img/gss_tapclamp_v3"
    if (REPO / "Transient/biome_ffar" / comp).is_dir():
        cells = "".join(
            f"<figure style='margin:4px;display:inline-block;text-align:center'><img src='{comp}/{l}_cand{n}_on_wire_128.png' "
            f"style='width:288px;image-rendering:auto;border:1px solid #555'><figcaption>{l} — candidate {n}</figcaption></figure>"
            for l in LOOKS for n in (1, 2))
        lead += ("<details open style='margin:0 0 12px'><summary><b>New clamp candidates, in place:</b> each one biting its own look's "
                 "real ground cord, 128 px per cell (grid lines = cells; the clamp draws 1.5 cells wide). Pick on the clamp rows "
                 "below.</summary>" + cells + "</details>")
    OUT.write_text(json.dumps({"schema": 1, "rows": out, "textures_seen": n_tex, "lead_html": lead}, indent=1))
    print(f"{len(out)} rows from {n_tex} textures -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
