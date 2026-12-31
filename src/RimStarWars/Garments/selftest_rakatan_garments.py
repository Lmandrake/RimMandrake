#!/usr/bin/env python3
"""selftest_rakatan_garments.py: the promises of DESIGN_RAKATAN.md that need no game. Exit 0 = kept, 1 = broken.

  1. The table names the same garments as Defs/ThingDefs_Apparel/RSW_Garments_Rakatan.xml, and says rightly which of them can be made.
  2. Each has its picture on the ground and three worn ones, for the head or for the thin body; each hairstyle has three.
  3. Each is cut for the Rakatan alone; what lies on the head is made for their head type, and the war helm shuts it in.
  4. Collar, cowl and throat rings go with every coat and all headgear; the rings go under a collar.
  5. Every tag that a kind asks for is on a garment, and every kind that is patched asks for a body garment.
  6. Every class of ours that these defs and the genes name is in the DLL that ships (a source file that the project file does not list builds into nothing).
  7. The hairstyles are theirs alone: the gene that allows them stands in their xenotype, and the "no hair" gene does not.
  8. The Rakata can wear them: the head gene that the code asks for is a gene of their xenotype, and their genes force the thin body and no other.
  9. Nothing of another people goes over their coats; hair goes into a collar and a cowl; from behind the head comes up out of the cowl.
 10. The hair switch says that it acts on new hair only, not on what is on the map now.
 11. Nothing of a coat stands out past a tall collar or a cowl, and no light of it burns under the chin; the hollow of the cowl goes on behind the head.
 13. The ruler comes armed: every weapon that wears a tag he asks for is within the least money he has for it (else he wakes with empty hands).
"""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[1]
RACES = SRC / "RimStarWars/StarWarsRaces"
VIEWS = "south", "east", "north"
fails = []


def check(name, ok, detail=""):
    print(("ok    " if ok else "FAIL  ") + name + ("" if ok else "  " + str(detail)[:500]))
    if not ok: fails.append(name)


defs = {d.findtext("defName"): d for d in ET.parse(HERE / "Defs/ThingDefs_Apparel/RSW_Garments_Rakatan.xml").getroot()}
of = lambda d, tag: {li.text for li in d.findall(f"apparel/{tag}/li")}
rows = re.findall(r"^\| [^|]+\| `(RSW_\w+)` \|(.*)\|$", (HERE / "DESIGN_RAKATAN.md").read_text(), re.M)
table = {n: [c.strip() for c in rest.split("|")] for n, rest in rows}
check("the table and the defs name the same garments", len(defs) == 13 and set(table) == set(defs), set(table) ^ set(defs))
check("the table says what can be made", all((c[3] == "yes") == (defs[n].find("recipeMaker") is not None) for n, c in table.items()), [n for n, c in table.items() if (c[3] == "yes") != (defs[n].find("recipeMaker") is not None)])

missing = []
for n, d in defs.items():
    head = of(d, "layers") & {"Overhead", "EyeCover"}; path = d.findtext("apparel/wornGraphicPath")
    for p in [d.findtext("graphicData/texPath")] + [f"{path}{'' if head else '_Thin'}_{v}" for v in VIEWS]:
        if not (HERE / "Textures" / f"{p}.png").exists(): missing.append(p)
hairs = {d.findtext("defName"): d for d in ET.parse(RACES / "Defs/Misc/RSW_RakatanHair.xml").getroot()}
missing += [f"{d.findtext('texPath')}_{v}" for d in hairs.values() for v in VIEWS if not (RACES / "Textures" / f"{d.findtext('texPath')}_{v}.png").exists()]
check("every picture is there", not missing, missing[:6])

marks = {n: {e.get("Class").rsplit(".", 1)[1]: e for e in d.findall("modExtensions/li")} for n, d in defs.items()}
check("each is cut for the Rakatan", all("MadeForTheRakatan" in m for m in marks.values()))
onhead = {n for n, d in defs.items() if of(d, "layers") & {"Overhead", "EyeCover"}}
defined = {d.findtext("defName"): d for f in (RACES / "Defs/GeneDefs").glob("*.xml") for d in ET.parse(f).getroot() if d.tag == "GeneDef"}
head = re.search(r'class MadeForTheRakatan\b.*?const string Head = "(\w+)"', (HERE / "Source/RSW_Garments.cs").read_text(), re.S).group(1)
heads = {d.findtext("defName") for f in (RACES / "Defs/HeadTypeDefs").glob("*.xml") for d in ET.parse(f).getroot()}
rakatan_heads = ({li.text for li in defined[head].findall("forcedHeadTypes/li")} if head in defined else set()) & heads
check("what lies on the head is made for a head of ours", bool(rakatan_heads) and all((n in onhead) == ("MadeForHeads" in marks[n]) for n in defs) and all((listed := [li.text for li in marks[n]["MadeForHeads"].findall("heads/li")]) and all(h in rakatan_heads for h in listed) for n in onhead))
check("the war helm alone shuts the head in", {n for n in defs if "ClosedHelmet" in marks[n]} == {"RSW_RakatanWarHelm"} and {"Hair", "Beard", "Eyes"} <= of(defs["RSW_RakatanWarHelm"], "renderSkipFlags"))

def classes(f):
    """Every class of ours that a file of defs names: a Class attribute, or the text of an element (geneClass, thingClass, nodeClass)."""
    return {s for e in ET.parse(f).getroot().iter() for s in (e.get("Class", ""), (e.text or "").strip()) if re.fullmatch(r"RimMandrake\.StarWars\.[\w.]+", s)}
named = {(mod, c) for mod, f in [(HERE, HERE / "Defs/ThingDefs_Apparel/RSW_Garments_Rakatan.xml")] + [(RACES, f) for f in (RACES / "Defs/GeneDefs").glob("*.xml")] for c in classes(f)}
built = {mod: b"".join(p.read_bytes() for p in mod.glob("Assemblies/*.dll")) for mod in (HERE, RACES)}
check("every class that the defs name is in the built mod", named and all(c.rsplit(".", 1)[1].encode() in built[mod] for mod, c in named), [c for mod, c in named if c.rsplit(".", 1)[1].encode() not in built[mod]])

FULL_HEAD = {"FullHead", "UpperHead", "Eyes", "Mouth", "Teeth"}
parts = lambda n: (p := of(defs[n], "bodyPartGroups")) | (FULL_HEAD if "FullHead" in p else set())
both = lambda a, b: not of(defs[a], "layers") & of(defs[b], "layers") or not parts(a) & parts(b)
neck, coats = {"RSW_RakatanTallCollar", "RSW_RakatanCowl"}, {n for n in defs if "Middle" in of(defs[n], "layers")}
check("the neck pieces go with every coat and all headgear", all(both(a, b) for a in neck | {"RSW_RakatanThroatRings"} for b in coats | onhead) and all(both(a, "RSW_RakatanThroatRings") for a in neck))
check("one collar, one coat, one headgear at a time", all(parts(n) for n in neck | coats | onhead) and not both(*neck) and not any(both(a, b) for a in coats for b in coats if a != b) and not any(both(a, b) for a in onhead for b in onhead if a != b))

order = {d.findtext("defName"): int(d.findtext("drawOrder")) for d in ET.parse(HERE / "Defs/ApparelLayerDefs/RSW_ApparelLayers.xml").getroot()}
def drawn(n, side, under):
    """The layer at which the game draws a garment of the body: the number of that facing, else of defaultData, else 20 and one more for each garment worn under it."""
    number = defs[n].findtext(f"apparel/drawData/{side}/layer") or defs[n].findtext("apparel/drawData/defaultData/layer")
    return 20 + under if number is None else float(number)
def rings_under(piece, side, coat):
    ring, over = (max(order[l] for l in of(defs[n], "layers")) for n in ("RSW_RakatanThroatRings", piece))       # the game wears the lower drawOrder first
    return drawn("RSW_RakatanThroatRings", side, coat + (ring >= over)) < drawn(piece, side, coat + (over > ring))
covered = [(n, side, coat) for n in sorted(neck) for side in ("dataNorth", "dataEast", "dataSouth", "dataWest") for coat in (0, 1) if not rings_under(n, side, coat)]
check("the throat rings are drawn under the collar and the cowl from every side", not covered, covered)

north = {n: int(d.findtext("apparel/drawData/dataNorth/layer") or 0) for n, d in defs.items()}
caped = {n for n in coats if "Shell" in of(defs[n], "layers")}
check("from behind, coat, throat rings and hair stand at least four layers apart", len(caped) >= 4 and all(50 < north[n] <= 54 for n in caped) and all(50 < north[n] <= 54 for n in coats if north[n]) and north["RSW_RakatanThroatRings"] == 58, {n: north[n] for n in coats})
layer = lambda n, side: int(defs[n].findtext(f"apparel/drawData/{side}/layer") or 0)
check("the hair falls over the circlet; the tall collar stands over the head from behind and from both sides", 50 < layer("RSW_RakatanCirclet", "defaultData") <= 58 and all(layer("RSW_RakatanTallCollar", s) > 75 for s in ("dataNorth", "dataEast", "dataWest")))

check("no coat of another people goes over theirs: a shoulder stood out behind the parka", all({"Middle", "Shell"} <= of(defs[n], "layers") for n in coats))
check("hair goes into the tall collar and the cowl", {n for n in defs if "TucksHair" in marks[n]} == neck)
cowl = np.asarray(Image.open(HERE / "Textures/Things/Pawn/Humanlike/Apparel/RSW_RakatanCowl/RSW_RakatanCowl_Thin_north.png").convert("RGBA").resize((512, 512)))[..., 3] > 128; edge = np.argmax(cowl, 0)
check("from behind the head comes up out of the cowl: only the near rim, lower in the middle than at its sides", edge[256] > edge[212] + 6 and edge[256] > edge[300] + 6, (int(edge[212]), int(edge[256]), int(edge[300])))

sys.path.insert(0, str(SRC / "RimMandrake/Utils/clothes")); import rakatan                  # its measure of where the game shows head and body
eyes = rakatan.masks("north")["head"]
worn = np.asarray(rakatan.on_body(Image.open(HERE / "Textures/Things/Pawn/Humanlike/Apparel/RSW_RakatanTallCollar/RSW_RakatanTallCollar_Thin_north.png").convert("RGBA"), "north"))[..., 3] > 128
half = lambda q, y: (256 - np.flatnonzero(q[y])[0], np.flatnonzero(q[y])[-1] - 256)
TURN = 14                                                                                      # columns: in the film of Dec 30 2026 the faces mod turned the head so that one eye came out
spare = min(min(half(worn, y)) - max(half(eyes, y)) for y in range(248, 297, 4))              # the rows of the eye stalks
check("from behind the tall collar hides both eyes, the head turned a little", spare >= TURN, int(spare))

art = HERE / "Textures"; cut = lambda n, v: next(f for f in (art / f"{sub}Things/Pawn/Humanlike/Apparel/{n}/{n}_Thin_{v}.png" for sub in ("RM_PaintedClothes/UnderCollars/", "")) if f.exists())
seen = lambda f, v, th=128: np.asarray(rakatan.on_body(Image.open(f).convert("RGBA"), v))[..., 3] > th; row = np.arange(rakatan.H)[:, None]; past = {}
for c in sorted(coats):
    for n in sorted(neck):
        for v in ("south", "north"):                                                           # above the shoulders (row 296) nothing of a coat stands beside or above what is worn round the neck
            out = int((seen(cut(c, v), v, 20) & ~seen(art / f"Things/Pawn/Humanlike/Apparel/{n}/{n}_Thin_{v}.png", v) & (~rakatan.masks(v)["head"] if v == "south" else True) & (row < 296)).sum())
            if out > 40: past[c, n, v] = out
check("no spike and no neck piece of a coat stands out past the collar or the cowl", not past, past)
check("under_collar removes the neck piece from behind, centerline included", not (np.asarray(rakatan.under_collar(Image.new("RGBA", (rakatan.W, rakatan.H), (200, 200, 200, 255)), "north"))[:300, :, 3] > 0).any())
tips = {}
for c in sorted(coats):                                                                        # the film of Dec 31 2026: the stiff shoulders of the leathers stood out past the cowl as loose tips, and the red light of the harness burned under the chin
    if c in ("RSW_RakatanFieldLeathers", "RSW_RakatanWarlordHarness"):
        for v in VIEWS:
            coat = np.asarray(rakatan.on_body(Image.open(cut(c, v)).convert("RGBA"), v)).astype(int); cowled = seen(art / f"Things/Pawn/Humanlike/Apparel/RSW_RakatanCowl/RSW_RakatanCowl_Thin_{v}.png", v); trunk = rakatan.masks(v)["trunk"]
            tip = (coat[..., 3] > 128) & ~cowled & ~rakatan.grown(trunk, 8) & (row < 400) if "Leathers" in c else np.zeros_like(cowled)
            neck_piece = (coat[..., 3] > 128) & (row < 324) & (v == "north"); light = (coat[..., 3] > 128) & (coat[..., 0] > 150) & (coat[..., 0] > 2 * coat[..., 1]) & (row < 384) & (v == "east")
            if (n := int((tip | neck_piece | light).sum())) > 20: tips[c, v] = n
check("under a cowl no shoulder tip, no neck piece and no light of a coat shows", not tips, tips)
hood = seen(art / "Things/Pawn/Humanlike/Apparel/RSW_RakatanCowl/RSW_RakatanCowl_Thin_east.png", "east"); face = rakatan.masks("east")["head"]; moved = np.zeros_like(face); moved[:-8, TURN:] = face[8:, :-TURN]
gap = face & ~moved & ~hood & (row > np.flatnonzero(hood.any(1))[0]) & (row < 330) & (np.arange(rakatan.W) < 300)      # the skull, below the rim of the cowl; not the eye
check("from the side the hollow of the cowl goes on behind the head: the head turned a little and the ground showed between them", gap.sum() < 40, int(gap.sum()))
check("a cut for under a collar has all three sides", all(len(list(d.glob("*_Thin_*.png"))) == 3 for d in (art / "RM_PaintedClothes/UnderCollars/Things/Pawn/Humanlike/Apparel").glob("*")) and (art / "RM_PaintedClothes/UnderCollars").exists())

tags = set().union(*(of(d, "tags") for d in defs.values())); asked = {}
for f in (HERE / "Patches/RSW_ForsakenDress.xml", SRC / "RimUtinni/UtinniPatches/Patches/AncientsWearForsakenDress.xml"):
    for op in ET.parse(f).getroot():
        kind = re.search(r'defName="(\w+)"', op.findtext("xpath")).group(1); asked[kind] = [t.text for q in ("requiredTag", "tag") for t in op.iter(q)]
check("every tag that a kind asks for is on a garment", all(set(t) <= tags for t in asked.values()), {k: set(t) - tags for k, t in asked.items()})
check("every kind gets a garment for the body", len(asked) == 7 and all("Body" in t[0] for t in asked.values()), asked)

lords = {d.findtext("defName"): d for f in (RACES / "Defs/PawnKindDefs").glob("*.xml") for d in ET.parse(f).getroot() if d.findtext("defName") == "RSW_ForsakenLord"}
worn_by = lambda d: {li.text for li in d.findall("specificApparelRequirements/li/requiredTag")}
ruler = {"RSW_Wear_ForsakenBodyRuler", "RSW_Wear_ForsakenHeadRuler"}
check("a ruler kind asks for the gown and the crown", bool(lords) and worn_by(lords["RSW_ForsakenLord"]) == ruler and ruler <= tags and ruler <= {li.text for li in lords["RSW_ForsakenLord"].findall("apparelTags/li")})
lab = SRC / "RimUtinni/StructureInjectionsRUT/Defs/WarLab"
symbol = next((d for d in ET.parse(lab / "SymbolDefs_WarLab.xml").getroot() if "RSW_ForsakenLord" in [li.text for li in d.findall("containPawnKindAnyOf/li")]), None)
cells = [c for row in ET.parse(lab / "StructureLayoutDefs_WarLab.xml").getroot().findall(".//layouts/li/li") for c in row.text.split(",")]
casket = next((d for f in (RACES / "Defs").rglob("*.xml") for d in ET.parse(f).getroot() if d.findtext("defName") == (symbol.findtext("thing") if symbol is not None else "-")), None)
# A casket that takes the map's faction has contents the game calls known, and a sleeper with the site's faction stands about: neither may have one.
check("one lies asleep in the War Lab, in a casket that wakes him as an enemy", symbol is not None and symbol.findtext("spawnPartOfFaction") == "false" and cells.count(symbol.findtext("defName")) == 1 and casket is not None and casket.findtext("thingClass") == "RimMandrake.StarWars.Races.Building_ForsakenSleeperCasket" and b"Building_ForsakenSleeperCasket" in built[RACES])   # the whole name: the DLL also names the game's casket, its base

# The game gives no weapon whose value is over the money rolled: the Rakatan Battle Wand is worth more than a soldier's whole purse.
asked = {li.text for li in lords["RSW_ForsakenLord"].findall("weaponTags/li")} if "RSW_ForsakenLord" in lords else set()
arms = [d for f in (SRC / "RimStarWars/Armoury/Defs").rglob("*.xml") for d in ET.parse(f).getroot() if asked & {li.text for li in d.findall("weaponTags/li")}]
purse = float(lords["RSW_ForsakenLord"].findtext("weaponMoney", "0").split("~")[0]) if asked else 0
check("he comes armed", bool(arms) and all(float(d.findtext("statBases/MarketValue", "inf")) <= purse for d in arms), {d.findtext("defName"): d.findtext("statBases/MarketValue") for d in arms})

xeno = next(d for d in ET.parse(RACES / "Defs/XenotypeDefs/RimMandrakeXenotypes.xml").getroot() if d.findtext("defName") == "RSW_RimMandrakeRakata"); genes = [li.text for li in xeno.findall("genes/li")]
gene = next(d for f in (RACES / "Defs/GeneDefs").glob("*.xml") for d in ET.parse(f).getroot() if d.findtext("defName") == "RSW_RakatanHair"); tag = gene.findtext("modExtensions/li/styleTag")
check("the hairstyles are theirs", len(hairs) == 3 and "RSW_RakatanHair" in genes and "Hair_BaldOnly" not in genes and {li.text for li in gene.findall("hairTagFilter/tags/li")} == {"Bald", tag} and all([li.text for li in h.findall("styleTags/li")] == [tag] for h in hairs.values()))
check("the head that the code asks for is a gene of the Rakata", head in defined and head in genes, head)
body = {f"Body_{b}": b for b in ("Thin", "Fat", "Hulk", "Standard")} | {n: d.findtext("bodyType") for n, d in defined.items() if d.findtext("bodyType")}       # the first four are the game's
forced = {body[g] for g in genes if g in body}
check("their genes force the thin body", forced == {"Thin"}, forced)

settings = (RACES / "Source/RSW_StarWarsRacesMod.cs").read_text()
scopes = {n: scope for scope, names in re.findall(r'Group\(list, "[^"]*", RimMandrake\.Shared\.SettingScope\.(\w+),\s*new\[\] \{([^}]*)\}', settings) for n in re.findall(r'"(\w+)"', names)}
check("the hair switch is not shown as acting on the map", scopes.get("rakataHair") == "NextPulse" and scopes.get("faceTattoosOnAliens") == "Now", scopes)
print("%d fault(s)" % len(fails)); sys.exit(1 if fails else 0)
