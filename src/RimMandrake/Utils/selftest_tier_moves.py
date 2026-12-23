#!/usr/bin/env python3
"""Selftest: six mods carry the names of their right tier, and the shared chitin has one home.

RIMMANDRAKE_RENAME_TWO_WRONG_TIER_MODS_BEFORE_THE_WORLD_SAVE and RIMMANDRAKE_RENAME_LAST_FOUR_WRONG_TIER_MODS_BEFORE_BUILDS
(2026-12-23). The danger: the frozen world save fixes every
def name and package id for good, and a reference left on an old name fails in silence (a patch that matches nothing, a
MayRequire that never fires). Offline, a few seconds. Checks:
 A  Sacred Marks is RimUtinni's: src/RimUtinni/SacredGraffiti passes naming_lint, and its DLL holds the new type names
 B  Assailant Salvage is RimMandrake's: src/RimMandrake/AssailantSalvage passes naming_lint
 AB no old name of a renamed def is left in a tracked file under src/, in a file name or in a DLL (the save alias of
    Star Wars Races names its two old traits on purpose)
 C  each leather that animals of two mods drop is defined once, in CreatureBehaviors, with the base, stat and stuff
    categories of the chitins; and every animal's own-prefix leather is defined by its mod or by a mod it depends on,
    so no animal loses its leather when its biome is loaded alone
 D  the four mods of the second line hold no def of another tier (big_mods.tier_faults), so src/big_mods.json lists no
    exception for them
 E  the visceral with its body and the moss are general: each is defined once, in a general mod, with its pictures, and
    names no campaign def; the campaign's own meat reaches the visceral through a campaign patch
 F  each save alias of the renamed traits maps an old name to a def that exists, of the type it states: his Pyrelands walk
    saves hold pawns with these traits

    python3 src/RimMandrake/Utils/selftest_tier_moves.py
"""
import glob
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import big_mods  # noqa: E402
import naming_lint  # noqa: E402

REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
SRC = os.path.join(REPO, "src")

# Records of past runs and a frozen replay of old tickets: they say what was true then.
RECORDS = re.compile(r"^src/RimMandrake/(rimflow/fixtures/|[^/]+/northstar/[^/]*_\d{8}T\d{6}\.json$)")


class Old:
    """The old names. Each pattern starts with plain letters, which re finds fast; one joined pattern took a minute."""
    IDS = ("mandrake.rm.sacredgraffiti", "mandrake.rut.assailantsalvage")
    PARTS = [re.compile(p) for p in (
        r"RimMandrake(?:[./\\]SacredGraffiti| Sacred Marks)",
        r"RimUtinni(?:[./\\]AssailantSalvage|: Assailant)",
        r"Salvation_(?<![A-Za-z0-9_]Salvation_)GraffitiScratches",
        r"RM_(?<![A-Za-z0-9_]RM_)(?:(?:SacredGraffiti|SacredMark|ViewedSacredMark|Ishko_|SalvationDialect)\w*"
        r"|(?:Submissive|Amorous|TwilekTropeTraits)(?!\w)"
        r"|(?:(?:Gene|Cond|Thought)_[AB]\d+_|AftermathRule_|AlliancePair_"
        # RM_ArmorerCovert, RM_GenStep_ArmorerCast and RM_GenStep_DetentionPost are C# class names too: check D reads their defs.
        r"|ArmorerCovert(?:Map|Layout)|GenStep_ArmorerCovertLayout|TribeOfTheArmorer|ArmorerOfTheTribe|CovertSworn"
        r"|CovertPawnBase|TheArmorer|ArmorerForge|Symbol_ArmorerForge|DoBillsArmorerForge|Recipe_ArmorerMelt|Reforge_"
        r"|ImperialDetentionPost|GenStep_DetentionPostLayout|BlackstarPrisonBreakOffer|Quest_ArmorerDebt"
        r"|Quest_ImperialPrisonBreak)\w*)",
        r"RUT_(?<![A-Za-z0-9]RUT_)(?:Ancient(?:Airlock|BlackBox|Decorative|FloorHeater|Landmine|Security|ShieldedTurret"
        r"|ShipLandingBeacon|SpacerAutocannon|TransmitterBeacon|WargamingTable)|BlueprintsBench|Busted(?:Shielded|Spacer)"
        r"|CryptoAncient|ForcedAncient|JammedAncient|FrozenEmptyCrypto|RuinedHospitalBed)\w*")]

    @classmethod
    def search(cls, text):
        """-> the first old name found, or None."""
        low = text.lower()
        return next((i for i in cls.IDS if i in low), None) or next((m.group(0) for m in (p.search(text) for p in cls.PARTS) if m), None)


OLD = Old
ALIASES = "src/RimStarWars/StarWarsRaces/Defs/Misc/RSW_TraitRename_Aliases.xml"
LAST_FOUR = (("RimStarWars", "StarWarsRaces"), ("RimUtinni", "BeskarArmorer"), ("RimUtinni", "AftermathRites"),
             ("RimUtinni", "UtinniPatches"))
GENERAL = {("BodyPartGroupDef", "RM_RaptorialLegs"): "Cauldron", ("BodyPartDef", "RM_LeftRaptorialLeg"): "Cauldron",
           ("BodyPartDef", "RM_RightRaptorialLeg"): "Cauldron", ("BodyDef", "RM_BodyVisceral"): "Cauldron",
           ("ThingDef", "RM_Visceral"): "Cauldron", ("PawnKindDef", "RM_Visceral"): "Cauldron",
           ("ThingDef", "RM_Moss"): "CrackedLands"}
TEXT_EXT = (".xml", ".cs", ".csproj", ".py", ".json", ".md", ".csv", ".txt", ".tsv", ".srchash", ".sh", ".yml", ".toml", ".html")

SHARED = {("ThingDef", "RM_MediumChitin"), ("ThingDef", "RM_WeakChitin"), ("ThingDef", "RM_GrayChitin"), ("ThingDef", "RM_BlackChitin"),
          ("ThingDef", "RM_Fishskin"), ("ThingDef", "@RM_BiomesCore_ChitinBase"), ("StatDef", "RM_BC_StuffPower_FlammabilityOffset"),
          ("StuffCategoryDef", "RM_DeepChitinStuff"), ("StuffCategoryDef", "RM_ChitinStuff")}
HOME = "CreatureBehaviors"
JOINED_ID = "mandrake.rm.biomes"      # Baroque Biomes ships the folders of Biomes.compose.json inside itself

fails = []


def tracked():
    out = subprocess.run(["git", "-C", REPO, "ls-files", "--cached", "--others", "--exclude-standard", "-z", "src"],
                         capture_output=True, check=True).stdout.decode("utf-8")
    return [p for p in out.split("\0") if p]


def check_old_names():
    seen = 0
    me = os.path.relpath(os.path.abspath(__file__), REPO).replace(os.sep, "/")
    for rel in tracked():
        full = os.path.join(REPO, rel)
        if rel in (me, ALIASES) or RECORDS.match(rel) or not os.path.exists(full):   # a file moved but not yet committed
            continue
        m = OLD.search(rel)
        if m:
            fails.append("AB old name in a file name: %s" % rel)
        if rel.endswith(".dll"):
            raw = open(full, "rb").read()
            # type names are UTF-8; string literals are UTF-16 at any byte offset, so read both alignments
            m = next(filter(None, (OLD.search(t) for t in (raw.decode("latin-1"), raw.decode("utf-16-le", "replace"),
                                                           raw[1:].decode("utf-16-le", "replace")))), None)
        elif rel.endswith(TEXT_EXT):
            seen += 1
            m = OLD.search(open(full, encoding="utf-8-sig", errors="replace").read())
        else:
            continue
        if m:
            fails.append("AB old name %r in %s" % (m, rel))
    if seen < 3000:
        fails.append("AB sanity: only %d text files read" % seen)
    for bad in ("<li>mandrake.rm.SacredGraffiti</li>", "<li>mandrake.rm.sacredgraffiti</li>", 'defName="RUT_BustedShieldedTurret"',
                "Ancient/RUT_AncientBlackBox_Off_east", "src/RimUtinni/AssailantSalvage/validation.py", "<def>RM_Amorous</def>",
                "GeneDef/RM_Gene_B25_TheReek", 'root == ArmorerDefOf.RM_Quest_ArmorerDebt', '"RM_Reforge_" + product'):
        if not OLD.search(bad):
            fails.append("AB probe: the scan misses %r" % bad)
    for good in ("RUT_SacredMark_Ishko", "RM_AncientBlackBox", "RimMandrake.Utinni.SacredGraffiti", "RUT_AncientWarLab",
                 "RSW_Amorous", "RM_Gene_SlimeResistance", "RUT_Gene_B25_TheReek", "Aftermath.RM_AftermathRuleDef",
                 "RM_AftermathRuleRunner", "RM_QuestNode_RevealArmorerCovert"):
        if OLD.search(good):
            fails.append("AB probe: the scan refuses the good name %r" % good)
    return seen


def check_home(letter, tier, name):
    mod = Path(SRC) / tier / name
    if not (mod / "About" / "About.xml").exists():
        fails.append("%s src/%s/%s is missing" % (letter, tier, name))
        return
    tiers, sanctioned = naming_lint.load_map()
    if naming_lint.resolve_tier(mod, tiers) != tier:
        fails.append("%s naming_rename_map.csv still gives %s another tier" % (letter, name))
    for kind, what in naming_lint.lint_mod(mod, tier, sanctioned):
        fails.append("%s src/%s/%s %s: %s" % (letter, tier, name, kind, what))


def all_defs():
    """{(def type, defName): [(mod folder name, element, file)]} of each mod under src/, abstract parents left out."""
    out = {}
    for p in glob.glob(os.path.join(SRC, "*", "*", "Defs", "**", "*.xml"), recursive=True):
        mod = os.path.relpath(p, SRC).split(os.sep)[1]
        for d in ET.parse(p).getroot():
            if isinstance(d.tag, str) and d.findtext("defName"):
                out.setdefault((d.tag, d.findtext("defName").strip()), []).append((mod, d, p))
    return out


def alias_faults(rows, defs):
    """rows = [(from, to, defType)] -> why an alias would not carry a saved name to its def."""
    out = []
    for old, new, kind in rows:
        if (kind, new) not in defs:
            out.append("F alias %s -> %s: no %s of that name exists" % (old, new, kind))
        if (kind, old) in defs:
            out.append("F alias %s: a %s of the old name still exists, so the alias never applies" % (old, kind))
    return out


def check_last_four():
    listed = {p["folder"]: p for g in json.load(open(os.path.join(SRC, "big_mods.json"), encoding="utf-8"))["groups"].values()
              for p in g["parts"]}
    for tier, mod in LAST_FOUR:
        folder = "%s/%s" % (tier, mod)
        for why in big_mods.tier_faults(SRC, folder, tier):
            fails.append("D src/%s: %s" % (folder, why))
        if folder not in listed or listed[folder].get("tier_exception"):
            fails.append("D src/big_mods.json still lists %s as a tier exception, or not at all" % folder)
    defs = all_defs()
    for key, home in sorted(GENERAL.items()):
        at = defs.get(key, [])
        if [m for m, _, _ in at] != [home]:
            fails.append("E %s %s is defined in %s, not once in %s" % (*key, [m for m, _, _ in at] or "no mod", home))
            continue
        for e in at[0][1].iter():
            if re.match(r"(RUT_|RSW_|RimUtinni/|RimStarWars/)", (e.text or "").strip()):
                fails.append("E the general %s %s names %s" % (*key, e.text.strip()))
            if e.tag in ("texPath", "leaflessGraphicPath"):
                here = "src/RimMandrake/%s/Textures/%s" % (home, e.text.strip())
                if not any(t.startswith((here + "_", here + "/")) for t in PICTURES):
                    fails.append("E %s %s: no picture at %s" % (*key, here))
    patch = open(os.path.join(SRC, "RimUtinni", "UtinniPatches", "Patches", "Cauldron_ToxicPrizedMeat.xml"), encoding="utf-8").read()
    if not re.search(r'defName="RM_Visceral"\]/race</xpath>\s*<value>\s*<specificMeatDef>RUT_VisceralMeat<', patch):
        fails.append("E no campaign patch gives the visceral its prized meat")
    path = os.path.join(REPO, ALIASES)
    rows = [tuple((li.findtext(k) or "").strip() for k in ("from", "to", "defType"))
            for li in (ET.parse(path).getroot().iter("li") if os.path.exists(path) else ())]
    if {r[0] for r in rows} != {"RM_Submissive", "RM_Amorous"}:
        fails.append("F %s aliases %s, not the two old traits" % (ALIASES, sorted(r[0] for r in rows) or "nothing"))
    fails.extend(alias_faults(rows, defs))
    if len(defs) < 5000 or len(alias_faults([("RM_Visceral", "RSW_Nothing", "ThingDef")], defs)) != 2:
        fails.append("F probe: %d defs read, or a dead alias passes" % len(defs))


def read_mods():
    """{packageId: (folder, dependencies, loadAfter)} for each mod under src/."""
    out = {}
    for about in glob.glob(os.path.join(SRC, "*", "*", "About", "About.xml")):
        r = ET.parse(about).getroot()
        ids = [[(e.text or "").strip().lower() for e in r.findall(q)] for q in ("modDependencies/li/packageId", "loadAfter/li")]
        out[(r.findtext("packageId") or "").strip().lower()] = (os.path.dirname(os.path.dirname(about)), ids[0], ids[1])
    return out


def joined_parts(mods):
    """packageIds of the folders that Baroque Biomes ships inside itself."""
    listed = json.load(open(os.path.join(SRC, "RimMandrake", "Biomes.compose.json"), encoding="utf-8"))["entries"]
    names = {e["source"].rstrip("/").split("/")[-1] for e in listed}
    return [pid for pid, (folder, _, _) in mods.items() if os.path.basename(folder) in names]


def closure(mods, pid, joined):
    seen, todo = set(), [pid]
    while todo:
        p = todo.pop()
        if p not in seen:
            seen.add(p)
            todo += joined if p == JOINED_ID else mods[p][1] if p in mods else []
    return seen


def leather_faults(leathers, homes, mods, joined):
    """leathers = [(packageId, animal, leather)]; homes = {leather: packageIds that define it}."""
    out = []
    for pid, animal, leather in leathers:
        if not homes.get(leather, set()) & closure(mods, pid, joined):
            out.append("C %s drops %s, which neither %s nor a mod it depends on defines (home: %s)"
                       % (animal, leather, pid, ", ".join(sorted(homes.get(leather, ()))) or "none"))
    return out


def check_leathers():
    mods = read_mods()
    joined = joined_parts(mods)
    where = {k: [] for k in SHARED}
    leathers, homes = [], {}
    base_tex = None
    for pid, (folder, _, _) in sorted(mods.items()):
        for p in glob.glob(os.path.join(folder, "Defs", "**", "*.xml"), recursive=True):
            for d in ET.parse(p).getroot():
                if not isinstance(d.tag, str):
                    continue
                name = (d.findtext("defName") or "").strip()
                for key in ((d.tag, name), (d.tag, "@" + (d.get("Name") or ""))):
                    if key in where:
                        where[key].append(os.path.basename(folder))
                if d.tag == "ThingDef":
                    homes.setdefault(name, set()).add(pid)
                    if d.get("Name") == "RM_BiomesCore_ChitinBase":
                        base_tex = d.findtext("graphicData/texPath")
                    leathers += [(pid, name or d.get("Name"), e.text.strip()) for e in d.iter("leatherDef")
                                 if (e.text or "").strip().startswith(("RM_", "RSW_", "RUT_")) and not e.get("MayRequire")]
    for key, at in sorted(where.items()):
        if at != [HOME]:
            fails.append("C %s %s is defined in %s, not once in %s" % (key[0], key[1].lstrip("@"), at or "no mod", HOME))
    fails.extend(leather_faults(leathers, homes, mods, joined))
    if len(leathers) < 100 or len(joined) < 20:
        fails.append("C sanity: read %d leathers and %d joined folders" % (len(leathers), len(joined)))
    if not leather_faults([("probe.alone", "probe", "RM_MediumChitin")], homes, mods, joined):
        fails.append("C probe: a mod with no dependencies passes with a leather of another mod")
    pics = [t for t in tracked() if t.startswith("src/RimMandrake/%s/Textures/%s/" % (HOME, base_tex))]
    if len(pics) < 3:      # Graphic_StackCount: one, some, a full stack
        fails.append("C the chitin base's texture folder %s holds %d pictures in %s" % (base_tex, len(pics), HOME))
    return len(leathers)


if __name__ == "__main__":
    check_home("A", "RimUtinni", "SacredGraffiti")
    check_home("B", "RimMandrake", "AssailantSalvage")
    PICTURES = [t for t in tracked() if t.endswith(".png")]
    check_last_four()
    n = check_old_names()
    u = check_leathers()
    for f in fails:
        print("FAIL", f)
    print("%s selftest_tier_moves: %d text files, %d animals with our own leather, %d failures" % ("FAIL" if fails else "PASS", n, u, len(fails)))
    sys.exit(1 if fails else 0)
