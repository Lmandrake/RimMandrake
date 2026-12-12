"""read_save_signatures.py -- offline read of a Graffiti save: for each mark in a rect, does Filth_Mark.PrintSignature draw its writer's
tag, and in which pigment does the tag's search start? (RIMMANDRAKE_TRACE_GRAFFITI_CRIMSON_SMEAR_UNDER_PAINTED_MARKS)

It reads the mark records (`<thing Class="RimMandrake.Graffiti.Filth_Mark">`, plain XML elements, not the compressed map grids) and the
mod's ThingDefs (form, hasSubject, requiresAnyMeme of ModExtension_Graffiti). It ports the kernel's choice:
  Signed = form in (Stencil, Sigil, Paste) or hasSubject or requiresAnyMeme      (RM_GraffitiKernel.Signed)
  who    = maker's id number when the maker's faction is the player's, else makerFaction's loadID, else -1 (no tag)
  start  = HandChoice(who, 8, 2); the tag's ink is the first pigment from start that reads on the wall and stands off the mark
           (ContrastingPigment; the mark's paint colour is not in the save, so this prints the start pigment only).
Not covered: defaced and Fade >= 0.75 marks (PrintSignature skips them; this prints `defaced` and the placed tick) and the
contrast step past the start pigment.

    MEASURE_ALLOW_SCAN=1 python3 design/concepts/Graffiti/version/in_game/visit_2/read_save_signatures.py <save.rws> [x z w h]
"""
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", "..", "..", ".."))
DEFS = os.path.join(ROOT, "src", "RimMandrake", "Graffiti", "Defs")
PIGMENTS = ["crimson", "ochre", "chalk", "soot", "dusty pink", "slate blue", "plum", "turquoise"]


def hand_choice(id_, count, salt):
    """RM_GraffitiKernel.HandChoice, the same 32-bit hash."""
    if count <= 0:
        return 0
    h = (((id_ + salt * 40503) & 0xFFFFFFFF) * 2654435761) & 0xFFFFFFFF
    return (h >> 11) % count


def def_exts():
    out = {}
    for f in glob.glob(os.path.join(DEFS, "*.xml")):
        for td in ET.parse(f).getroot().iter("ThingDef"):
            name = td.findtext("defName")
            for ext in td.iter("li"):
                if (ext.get("Class") or "").endswith("ModExtension_Graffiti"):
                    out[name] = {"form": (ext.findtext("form") or "Scrawl").strip(),
                                 "hasSubject": (ext.findtext("hasSubject") or "false").strip().lower() == "true",
                                 "meme": ext.find("requiresAnyMeme") is not None and len(list(ext.find("requiresAnyMeme"))) > 0}
    return out


def main():
    save = sys.argv[1]
    rect = tuple(int(v) for v in sys.argv[2:6]) if len(sys.argv) >= 6 else None
    exts = def_exts()
    root = ET.parse(save).getroot()
    factions = {}            # Thing_HumanN -> its faction ref
    for p in root.iter("thing"):
        if p.get("Class") == "Pawn":
            factions["Thing_" + (p.findtext("id") or "")] = p.findtext("faction")
    player = None
    for f in root.iter("li"):
        if f.findtext("def") == "PlayerColony" and f.findtext("loadID"):
            player = "Faction_" + f.findtext("loadID")
    rows = []
    for t in root.iter("thing"):
        if t.get("Class") != "RimMandrake.Graffiti.Filth_Mark":
            continue
        x, _, z = (int(v) for v in re.findall(r"-?\d+", t.findtext("pos")))
        if rect and not (rect[0] <= x < rect[0] + rect[2] and rect[1] <= z < rect[1] + rect[3]):
            continue
        d = t.findtext("def")
        e = exts.get(d, {})
        signed = e.get("form") in ("Stencil", "Sigil", "Paste") or e.get("hasSubject", False) or e.get("meme", False)
        maker = t.findtext("rmMarkMaker") or "null"
        mf = t.findtext("rmMarkMakerFaction") or "null"
        if maker != "null" and factions.get(maker) == player:
            who = int(re.findall(r"\d+", maker)[-1])
        elif mf != "null":
            who = int(re.findall(r"\d+", mf)[-1])
        else:
            who = -1
        start = hand_choice(who, len(PIGMENTS), 2) if who >= 0 else None
        rows.append({"def": d, "pos": [x, z], "form": e.get("form"), "signed": signed, "maker": maker, "makerFaction": mf,
                     "who": who, "tag": signed and who >= 0, "tag_start_pigment": PIGMENTS[start] if start is not None else None,
                     "defaced": t.findtext("rmMarkDefacedBy") not in (None, "null"), "wallSide": t.findtext("rmMarkWallSide")})
    rows.sort(key=lambda r: (-r["pos"][1], r["pos"][0]))
    print(json.dumps({"save": os.path.basename(save), "rect": rect, "player": player, "marks": len(rows),
                      "tagged": sum(r["tag"] for r in rows), "rows": rows}, indent=1))


if __name__ == "__main__":
    main()
