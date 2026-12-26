#!/usr/bin/env python3
"""species_heads_own.py: no xenotype of ours is dealt its head by lot, and `wire` gives a species its painted head once and
takes off the parts that the head paints. Offline."""
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import species_heads_own as O  # noqa: E402
import species_icons as I  # noqa: E402

fails = 0
# genes of the game and of other mods that force a head, read in the files of the game's 1.7 mods on 2026-12-25 (Outland's scaleskin put its
# own outlined head on two Rodians of two in the first live look)
VANILLA_HEADS = {"Furskin", "Head_Gaunt", "Jaw_Heavy", "Jaw_Baby", "Outland_ScaleSkin", "Outland_ChitinousSkin", "Outland_ChitinousSkinTinted", "Outland_DestinyMarks",
                 *(f"Outland_{h}Head" for h in ("Svelte", "Moth", "Insect", "Termite", "Draconic", "Ratty", "Monocular", "Cephalomorph", "Trencher", "LesserGoblinoid",
                                                "GreaterGoblinoid", "Canid", "Arachnid", "Feybark", "Feline", "Bovine"))}


def check(what, ok, detail=None):
    global fails
    print(("PASS " if ok else "FAIL ") + what + ("" if ok or detail is None else f"  ({detail})"))
    fails += 0 if ok else 1


def two_heads(xenotypes: list, forces: set) -> dict:
    """{xenotype: its genes that force a head}, where there is more than one."""
    held = {x.findtext("defName"): [li.text for li in x.findall("genes/li") if li.text in forces] for x in xenotypes}
    return {n: g for n, g in held.items() if len(g) > 1}


roots = [ET.parse(f).getroot() for f in sorted(O.REPO.glob("src/RimStarWars/*/Defs/**/*.xml"))]
forces = VANILLA_HEADS | {g.findtext("defName") for r in roots for g in r.iter("GeneDef") if g.find("forcedHeadTypes") is not None}
every = [x for r in roots for x in r.iter("XenotypeDef")]
check("the shipped xenotypes and head genes are read", len(every) > 60 and "RSW_WookieeHead" in forces, (len(every), len(forces)))
check("no xenotype carries two genes that force a head (the game picks one by lot, pawn by pawn)", not two_heads(every, forces),
      two_heads(every, forces))
for skin in (O.FUR, O.SCALES):
    fur = next((g for r in roots for g in r.iter("GeneDef") if g.findtext("defName") == skin), None)
    check(f"{skin} forces no head and does not fight the no-hair and no-beard genes", fur is not None and fur.find("forcedHeadTypes") is None
          and [li.text for li in fur.findall("exclusionTags/li")] == ["Fur"])

texts = [f.read_text(encoding="utf-8") for f in O.REPO.glob("src/RimStarWars/*/Defs/XenotypeDefs/*.xml")]
for x, (drops, adds) in O.SWAPS.items():
    t = next(t for t in texts if O.xenotype_block(t, x))
    check(f"{x}: nothing draws over its painted head any more", O.swap(t, x, drops, adds) == (t, []))
for sp, o in O.OWN.items():
    for x in o["xenotypes"]:
        t = next((t for t in texts if O.xenotype_block(t, x)), None)
        if t is None:
            check(f"{x} is a shipped xenotype", False)
            continue
        once, notes0 = O.wire_xenotypes(t, sp, x)
        twice, notes = O.wire_xenotypes(once, sp, x)
        before, after = ({b.findtext("defName"): [li.text for li in b.findall("genes/li")]
                          for b in ET.fromstring(re.sub(r"^<\?xml[^>]*\?>", "", s.strip())).iter("XenotypeDef")} for s in (t, once))
        mine = after[x]
        check(f"{x}: wired once, no painted part left, one head gene, nobody else changed",
              twice == once and not notes and (not O.installed(sp) or (once == t and not notes0))
              and mine.count(O.gene_name(sp)) == 1 and not set(mine) & set(o["drops"])
              and all(mine.count(g) == 1 for g in o["adds"]) and len([g for g in mine if g in forces | {O.gene_name(sp)}]) == 1
              and set(before[x]) - set(o["drops"]) - set(O.GENE_EYES) <= set(mine) and all(after[k] == v for k, v in before.items() if k != x),
              notes0 or [g for g in mine if g in forces])
    heads = ET.fromstring(f"<D>{O.head_xml(sp)}{O.gene_xml(sp, sp)}</D>")
    named = {h.findtext("defName") for h in heads.iter("HeadTypeDef")}
    check(f"{sp}: its gene forces exactly its own heads", {li.text for li in heads.findall("GeneDef/forcedHeadTypes/li")} == named)

# --- hair is drawn over the head picture, so a crown of horns painted on the scalp needs a bald pawn (an Iridonian lost its horns, live 2026-12-25)
crowned = {x: held for sp in ("Iridonian", "Chagrian", "Gamorrean", "Feeorin", "Nautolan", "Yoda") for x in O.OWN[sp]["xenotypes"]
           for held in [{li.text for li in next(e for e in every if e.findtext("defName") == x).findall("genes/li")}
                        | (set() if O.installed(sp) else set(O.OWN[sp]["adds"]))]}
check("no hair hides horns or head-tails that are painted on the scalp, or the low eyes of Yoda's kind",
      all("Hair_BaldOnly" in g and "Hair_LongOnly" not in g for g in crowned.values()),
      [x for x, g in crowned.items() if "Hair_BaldOnly" not in g or "Hair_LongOnly" in g])

# --- the game's drawn beards are outlined and made for a human jaw: a painted head bans them, or its gene list says which beard is the race's own
beards = {x: held[x] for held in [{x.findtext("defName"): {li.text for li in x.findall("genes/li")} for x in every}] for o in O.OWN.values() for x in o["xenotypes"]}
open_chins = [x for x, g in beards.items() if not any("Beard" in i for i in g)]
check("no painted head grows a beard of the game by chance", not open_chins, open_chins)
patched = [p.name for p in (Path(__file__).resolve().parents[3]).glob("RimStarWars/*/Patches/*.xml") if "RSW_RimMandrakeYoderForceGremlin" in p.read_text()
           and "Hair_BaldOnly" in p.read_text()]
check("the race itself says so, once: no patch of another mod adds the genes a second time", not patched, patched)

# --- one pair of eyes: nothing draws eyes on a head whose own eyes are painted, and no race of ours gets a random eye colour
painted = {**{n: [O.X + x for x in xs] for n, (*_, xs) in I.HEADS.items()}, **{sp: list(o["xenotypes"]) for sp, o in O.OWN.items() if O.installed(sp)}}
held = {x.findtext("defName"): [li.text for li in x.findall("genes/li")] for x in every}
two = {x: [g for g in held[x] if g in O.GENE_EYES or "Eye" in g] for xs in painted.values() for x in xs if x not in O.KEEPS_GENE_EYES}
check("no painted head has a gene that draws a second pair of eyes", not any(two.values()), {x: g for x, g in two.items() if g})
quiet = {g.findtext("defName"): g for r in roots for g in r.iter("LFS_GenesExpandedEyes.GeneGroups")}
owed = {x for x in held if x and x not in O.RANDOM_EYES}
check("every race of ours tells the eye-colour mod to add no random eyes", owed == set(quiet) and all(not g.findall("geneGroups/li") for g in quiet.values()),
      sorted(owed ^ set(quiet))[:8])
gen_quiet = {g.findtext("defName"): g for g in ET.fromstring(O.no_random_eyes_xml()).iter("LFS_GenesExpandedEyes.GeneGroups")}
bad_gen = [n for n, g in gen_quiet.items() if g.get("MayRequire") != "lazyfridaystudio.genesexpandedeyes" or g.findall("geneGroups/li")]
check("no_random_eyes_xml generates the same guarded empty entries for every non-random-eye race",
      owed == set(gen_quiet) and not bad_gen, sorted(owed ^ set(gen_quiet))[:8] or bad_gen[:8])
check("the races left with random human eyes have a human face and no eye gene", all(not any("Eye" in g for g in held[x]) for x in O.RANDOM_EYES)
      and not O.RANDOM_EYES & {x for xs in painted.values() for x in xs})
print(f"selftest_species_heads_own: {fails} failed")
sys.exit(1 if fails else 0)
