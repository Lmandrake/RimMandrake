"""gen_junk_roster.py -- FASCINATING_WORLD_JUNK_1: write the two junk patches from the junk roster.

The roster (design/Jawa/worldbuilding/junk/junk_roster.json) is the data; the patches are derived from it, inside the
RimStarWars Patches setting `junkReskin`. The base game's own "ancient" scenery has no row: the Wreckage part takes it
off every new map (src/RimMandrake/Wreckage/Defs/RM_AncientLitterDefs/RM_AncientLitter.xml).

Patches/AncientJunk_RosterText.xml comes from the `text` rows: the scavenger label and description of every kept def
that keeps its vanilla picture.

Patches/AncientJunk_RosterReskin.xml comes from the `reskins` rows (the objects that read as Earth): picture folder,
size, label and description, in place. A row whose picture folder holds no picture of ours yet is left out and named,
so no def ever points at a picture that does not exist.

    python3 gen_junk_roster.py           write the patches
    python3 gen_junk_roster.py --check   exit 1 if a committed patch differs from what the roster makes
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
ROSTER = os.path.join(REPO, "design", "Jawa", "worldbuilding", "junk", "junk_roster.json")
OUT_TEXT = os.path.join(HERE, "Patches", "AncientJunk_RosterText.xml")
OUT_RESKIN = os.path.join(HERE, "Patches", "AncientJunk_RosterReskin.xml")
RUINS = "Things/Building/Ruins/"
GATE = "RimMandrake.StarWars.Patches.RSW_PatchOperationStarWarsPatchesSetting"

TAIL = """      </operations>
    </match>
  </Operation>
</Patch>
"""


def comment_text(value):
    return re.sub(r"-{2,}", lambda match: " ".join(match.group()), value)


TEXT_HEAD = """<?xml version="1.0" encoding="utf-8"?>
<!--
  AncientJunk_RosterText.xml        FASCINATING_WORLD_JUNK_1        GENERATED, do not edit by hand.
  Source: the `text` rows of design/Jawa/worldbuilding/junk/junk_roster.json via gen_junk_roster.py.

  Re-texts the kept junk that keeps its vanilla picture in the scavenger register (what it was, what it yields, what
  it risks), each yield and risk read from the def's own mechanics. Text only: no graphic, size or stat changes.
  Each field is replaced where the def writes it and added where it inherits it. Inside the Mod Settings gate
  "Star Wars junk" (junkReskin, default on).
-->
<Patch>
  <Operation Class="%s">
    <setting>junkReskin</setting>
    <match Class="PatchOperationSequence">
      <operations>
""" % GATE


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def field_op(d, tag, value):
    base = '/Defs/ThingDef[defName="%s"]' % d
    return ("        <li Class=\"PatchOperationConditional\">\n"
            "          <xpath>%s/%s</xpath>\n"
            "          <match Class=\"PatchOperationReplace\">\n"
            "            <xpath>%s/%s</xpath>\n"
            "            <value><%s>%s</%s></value>\n"
            "          </match>\n"
            "          <nomatch Class=\"PatchOperationAdd\">\n"
            "            <xpath>%s</xpath>\n"
            "            <value><%s>%s</%s></value>\n"
            "          </nomatch>\n"
            "        </li>\n") % (base, tag, base, tag, tag, esc(value), tag, base, tag, esc(value), tag)


def build_text(roster):
    body = []
    for d in sorted(roster.get("text", {})):
        t = roster["text"][d]
        body.append("        <!-- %s -->\n" % d)
        body.append(field_op(d, "label", t["label"]))
        body.append(field_op(d, "description", t["description"]))
    return TEXT_HEAD + "".join(body) + TAIL


RESKIN_HEAD = """<?xml version="1.0" encoding="utf-8"?>
<!--
  AncientJunk_RosterReskin.xml        RIMMANDRAKE_REPLACE_ALL_EARTH_JUNK_WITH_STAR_WARS_WRECKS        GENERATED, do not edit.
  Source: the `reskins` rows of design/Jawa/worldbuilding/junk/junk_roster.json via gen_junk_roster.py.

  Every placed object that reads as twentieth- or twenty-first-century Earth gets a picture of ours, a label and a
  description, in place: its size in cells, its loot and its behaviour stay. Each graphicData is replaced whole
  (Inherit="False"), so the old picture's shadow box, wire joining and draw size go with it. Objects of other authors'
  mods sit in a Conditional, so a list without that mod loads clean.
  Inside the Mod Settings gate "Star Wars junk" (junkReskin, default on).
-->
<Patch>
  <Operation Class="%s">
    <setting>junkReskin</setting>
    <match Class="PatchOperationSequence">
      <operations>
""" % GATE


def pictures():
    """{folder under Ruins/: picture count} of the pictures that this mod holds, committed or new. git answers, so a slim
    clone without the media on disk reads the same."""
    r = subprocess.run(["git", "-C", HERE, "ls-files", "--cached", "--others", "--exclude-standard",
                        "Textures/" + RUINS + "RSW_Junk"], capture_output=True, text=True, check=True)
    out = {}
    for p in r.stdout.splitlines():
        if p.endswith(".png"):
            k = os.path.dirname(p).split("/Ruins/", 1)[1]
            out[k] = out.get(k, 0) + 1
    return out


def waiting(roster, have):
    """The reskin rows whose picture folder is still empty."""
    return sorted(d for d, r in roster.get("reskins", {}).items() if "art" in r and not have.get(r["art"]))


def reskin_op(d, r, field_ops):
    base = '/Defs/ThingDef[defName="%s"]' % d
    tex = r.get("base_game_art") or RUINS + r["art"]
    cls = "Graphic_Single" if "base_game_art" in r else "Graphic_Random"
    link = "<linkType>Basic</linkType><linkFlags><li>Fences</li></linkFlags>" if "base_game_art" in r else ""
    # a square object keeps its picture upright however it stands; a long one has a picture of its own for each way
    up = "" if r["draw"][0] != r["draw"][1] or "base_game_art" in r else "<drawRotated>false</drawRotated>"
    graphic = ('<graphicData Inherit="False"><texPath>%s</texPath><graphicClass>%s</graphicClass><drawSize>(%s,%s)</drawSize>'
               '%s%s</graphicData>') % (tex, cls, r["draw"][0], r["draw"][1], up, link)
    return ("        <!-- %s -->\n"
            "        <li Class=\"PatchOperationConditional\">\n"
            "          <xpath>%s</xpath>\n"
            "          <match Class=\"PatchOperationSequence\">\n"
            "            <operations>\n"
            "              <li Class=\"PatchOperationConditional\">\n"
            "                <xpath>%s/graphicData</xpath>\n"
            "                <match Class=\"PatchOperationRemove\"><xpath>%s/graphicData</xpath></match>\n"
            "              </li>\n"
            "              <li Class=\"PatchOperationAdd\">\n"
            "                <xpath>%s</xpath>\n"
            "                <value>%s</value>\n"
            "              </li>\n"
            "%s"
            "            </operations>\n"
            "          </match>\n"
            "        </li>\n") % (comment_text("%s: %s" % (d, r["why"])), base, base, base, base, graphic, field_ops)


def build_reskin(roster, have):
    body, skip = [], set(waiting(roster, have))
    for d, r in sorted(roster.get("reskins", {}).items()):
        if d in skip:
            continue
        words = "".join(field_op(d, k, r[k]) for k in ("label", "description") if r.get(k))
        if r.get("edge_shadow") is False:               # a table's square of shadow round a wreck that is no square
            words += field_op(d, "castEdgeShadows", "false")
        body.append(reskin_op(d, r, words))
        for extra in r.get("also", []):                 # the same picture in flight: a ship that lands and leaves
            body.append(reskin_op(extra, r, ""))
    return RESKIN_HEAD + "".join(body) + TAIL


def main():
    roster = json.load(open(ROSTER, encoding="utf-8"))
    have = pictures()
    pairs = [(OUT_TEXT, build_text(roster)), (OUT_RESKIN, build_reskin(roster, have))]
    for d in waiting(roster, have):
        print("WAITING FOR ART %s: no picture in Textures/%s%s" % (d, RUINS, roster["reskins"][d]["art"]))
    if "--check" in sys.argv:
        bad = 0
        for path, want in pairs:
            cur = open(path, encoding="utf-8").read() if os.path.exists(path) else ""
            if cur != want:
                print("STALE %s: run gen_junk_roster.py" % path)
                bad = 1
            else:
                print("ok  %s matches the roster" % os.path.relpath(path, REPO))
        return bad
    for path, want in pairs:
        with open(path, "w", encoding="utf-8", newline="\n") as f:
            f.write(want)
    print("WROTE %s (%d re-texted defs)" % (os.path.relpath(OUT_TEXT, REPO), len(roster.get("text", {}))))
    print("WROTE %s (%d of %d reskin rows have their picture)" % (os.path.relpath(OUT_RESKIN, REPO),
          len(roster["reskins"]) - len(waiting(roster, have)), len(roster["reskins"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
