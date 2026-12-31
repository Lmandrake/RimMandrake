#!/usr/bin/env python3
"""Build RimMandrake_StarWarsRaces: a standalone mod that OWNS the Star Wars
species, so Star Wars Xenotypes, Outer Rim Galactic Diversity and BTD Xenotype
REMIX can all be switched off.

The three donor mods collide with each other and BTD ships a Harmony patch whose
only job is to delete the duplicates. Owning the composition removes the
collision at its root. What must be true when this finishes: with all three
donors OFF, every species still resolves and renders -- so every def and every
texture they reach is either copied into our namespace or belongs to a mod we
declare a dependency on.

WHAT IS COPIED           Star Wars Xenotypes + Outer Rim Galactic Diversity only:
                         genes, head types, textures, the name-maker rule packs
                         AND the word lists they read, and the sixteen Galactic
                         Diversity species pawn kinds our factions field.
WHAT IS DEPENDED ON      Biotech, Core, VEF, Outland Genetics, Integrated Genes,
                         LFS Eyes, Big and Small. Their genes are generic and stay
                         where they are.

verify() also scans src/RimUtinni/UtinniPatches and src/RimStarWars/StarWarsPatches:
it fails if any def there still reaches a departing mod, including through a
ParentName: an unresolved one logs one error and the child loads without its inherited fields.

Re-runnable. Reads the live def dump for the species table and the donor mods'
own XML on disk for the def bodies, so the copies are the authors' text rather
than a reconstruction from runtime fields.

  python3 src/RimMandrake/Utils/gen_races_mod.py [--no-textures] [--check]

  --check         stage everything, report which files WOULD change, write nothing
                  (exit 1 if any would). selftest_gen_races_mod.py runs this.
  RACES_GEN_OUT   env var: regenerate into a copy of the mod instead of the repo's.

ALL OR NOTHING: every output is staged in memory and written only after every
refusal guard has passed (see `stage`). A clean run on an unchanged repo writes 0
files; anything else is a hand edit the tables below have not absorbed.
"""
import io
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), "art"))
import species_heads_own  # noqa: E402
import species_icons  # noqa: E402
import species_parts  # noqa: E402
from dump_manifest import dump_db          # noqa: E402
from game_paths import DEF_DUMP, WORKSHOP  # noqa: E402

DUMP = DEF_DUMP
WS = WORKSHOP
BTD = WS + "/3458153185"
# RACES_GEN_OUT redirects every write (and every read of "what we ship") to a copy;
# the selftest regenerates into a scratch copy this way and diffs it against git.
OUT = os.environ.get("RACES_GEN_OUT") or os.path.join(REPO, "src/RimStarWars/StarWarsRaces")

# donor tag -> (mod root, texture roots in search order)
#
# Outer Rim's LoadFolders sends 1.6 at `Common`, which holds only an
# AssetBundle; its 1,000+ loose PNGs sit in `Common_Old`, which only <=1.5
# loads. Copying from Common_Old is deliberate and is half the reason this mod
# exists -- as loose files under our own path they load again.
DONORS = {
    "SWX": dict(root=WS + "/2915192253",
                tex=[WS + "/2915192253/Textures"],
                packageId="guy762.starwarsxenotypes",
                prefix="guy762_"),
    "OR": dict(root=WS + "/2980427615",
               tex=[WS + "/2980427615/Common_Old/Textures"],
               packageId="neronix17.outerrim.galacticdiversity",
               prefix="OuterRim_"),
}
DONOR_PIDS = {d["packageId"] for d in DONORS.values()}

# 🔴 TWO PREFIXES SINCE THE THREE-TIER RENAME (aa759446e4, 2026-08-31). That commit
# rewrote the OUTPUT's defNames to RSW_ but left these constants alone, so every
# later run named its copies RimMandrake_X, missed every shipped RSW_ def, rebuilt
# all 63 species from donors and refused on "331 genes LOST" (RACES_GEN_REPAIR_
# STOP_SHREDDING_FIRST, 2026-10-18). defNames carry DEF_PREFIX; Name= abstracts
# and exclusion/style tags kept PREFIX, measured on the shipped files.
PREFIX = "RimMandrake_"          # Name= abstracts, exclusionTags, styleTags
DEF_PREFIX = "RSW_"              # every copied defName
TEXNS = "RimMandrakeSW"          # our texture path namespace
STRNS = "RimMandrakeSWNames"     # our Languages/English/Strings namespace
SPECIES_PREFIX = "RSW_RimMandrake"   # xenotype defNames: RSW_RimMandrakeTwilek

# A RulePackDef's Rule_File entries name a plain text word list under some
# active mod's `Languages/<lang>/Strings`. Copying the RulePackDef without the
# word lists gives a namer that resolves and produces nothing.
LANG = {
    "SWX": WS + "/2915192253/Languages/English/Strings",
    "OR": WS + "/2980427615/1.6/Mods/ChissXenotype/Languages/English/Strings",
}

# Free-text blocks inside a RulePackDef. A bare word in one is grammar, not a
# def reference and not a texture path, and renaming it corrupts the grammar.
RAWTEXT_TAGS = ("rulesStrings", "rulesFiles", "keyword")

# Outer Rim - Galactic Diversity pawn kinds our FactionDefs field directly.
# Only Galactic Diversity's: the Droid Depot, Galactic Empire, Core, Separatist
# Droid Army and VFE Pirates kinds our factions also name belong to mods that
# stay installed.
RESCUE_KINDS = [
    "OuterRim_Aqualish", "OuterRim_Arkanian", "OuterRim_ArkanianTribal",
    "OuterRim_Geonosian", "OuterRim_GeonosianTribal", "OuterRim_Herglic",
    "OuterRim_Jawa", "OuterRim_JawaTribal", "OuterRim_Kaminoan",
    "OuterRim_MonCalamari", "OuterRim_Nikto", "OuterRim_NiktoTribal",
    "OuterRim_Quarren", "OuterRim_QuarrenTribal", "OuterRim_Wookiee",
    "OuterRim_WookieeTribal",
]
# Their two abstract parents. A ParentName that resolves to nothing logs one
# error and the child inherits nothing, so these travel and are renamed with them.
RESCUE_KIND_PARENTS = {"OuterRimTestColonyPawnKind": PREFIX + "ColonyPawnKind",
                       "OuterRimTestTribalPawnKind": PREFIX + "TribalPawnKind"}
# Owner ruling 2026-08-14: RSW_MandrakeJawa is the ONLY active Jawa xenotype. The
# rescued Jawa kinds roll it, not the BTD-derived RSW_RimMandrakeJawa the equivalence
# table would otherwise hand them.
RESCUE_XENOTYPE_OVERRIDE = {"OuterRim_Jawa": "RSW_MandrakeJawa"}

# Owner ruling 2026-08-15. Miraluka is not built. It was also the only def in
# the set whose geneClass lived in a donor assembly (OuterRimDiversity.
# Gene_NoEyes), so dropping it leaves this mod with no DONOR code (its one assembly is our own FA opt-out, dd394d076b).
DROP_SPECIES = {"Miraluka"}

# The Jawa move out of Jawa_Patches. Left side is the old defName, right side
# is what the moved def is called here. The gene XML files are hand-moved; this
# map only exists so generated gene lists point at the new names.
JAWA_GENES = {
    "Jawa_Gene_Skittish": DEF_PREFIX + "Jawa_Skittish",
    "Jawa_Eyes_HugeOrange": DEF_PREFIX + "Jawa_Eyes_HugeOrange",
    "Jawa_Eyes_HugeAmber": DEF_PREFIX + "Jawa_Eyes_HugeAmber",
    "Jawa_Head_Plain": DEF_PREFIX + "Jawa_Head_Plain",
}

# modExtension classes whose assembly LEAVES with the donor. A def carrying one
# logs "Could not find type named ..." once the donor is off, so the node is
# dropped from the copy. Cosmetic in both cases.
DROP_EXT_CLASSES = {"EyeOffsetSouth.ModExtension_EyeOffsetSouth",
                    # cc3cf5b0ce: no installed mod ships this type, and an unresolved
                    # modExtension Class discarded the four tattoo genes WHOLE.
                    "GeneTattooTagFilter.ModExtension_GeneTattooTagFilter"}

# modExtension classes whose assembly is a SOFT dependency (declared in
# SOFT_AFTER, never installed) rather than dropped outright. A <li Class=...>
# with no MayRequire on it cannot resolve when that mod is inactive, and per
# this repo's own lesson an unresolved modExtension Class discards the WHOLE
# containing def, not just the node -- so guard the <li> with MayRequire
# instead of stripping it (STARWARSRACES_TOOLBOX_SOFT_DEP_1, 2026-09-08).
MAYREQUIRE_EXT_CLASSES = {"TabulaRasa.DefModExt_HeadTypeStuff": "neronix17.toolbox",
                          # 44de462808: compiled into KotOR Core, which ships inside
                          # our armoury mod; guarded so the def survives without it.
                          "guy762_Ionization.ModExtension_HediffGiver": "mandrake.rsw.armoury"}

# Owner approved 2026-09-17 (bb51a1aac2): `useSkinShader false` stops a skin gene
# tinting the face, so it is REMOVED from every head type whose base texture is
# greyscale and KEPT only where it protects real baked colour (measured in the
# base image) and on the abstract parents that already carried it.
HEAD_KEEP_NO_SKIN_SHADER = {"RSW_Bith_Normal", "RSW_Geonosian_Normal", "RSW_Nikto",
                            "RimMandrake_MirialanHeadBase", "RimMandrake_PantoranHeadBase"}


def _species_heads_redraw():
    """art/species_heads_redraw.py owns the redrawn species heads (SPECIES_HEADS_REDRAW_GREY_FOR_TINT): their skin-shader
    head defs (skin_defs) and their picture slots (redrawn_sets()). A re-run keeps both: the Togruta and Dathomirian bases and
    the montrals take the skin shader, and no donor bytes are copied over a redrawn picture or a retired colour mask."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "art"))
    import species_heads_redraw
    return species_heads_redraw


def wire_skin_shader_heads(bytype):
    """The edit of species_heads_redraw.py `wire`, made on the donor text: the skin-shader head bases lose
    useSkinShader false + shaderType CutoutComplex, and RSW_TogrutaMontrals draws in the skin colour with the skin
    shader. Idempotent."""
    driver = _species_heads_redraw()
    bases = driver.skin_defs(driver.HEADS_XML.read_text())
    for e in bytype.get("HeadTypeDef", []):
        if _key(e) not in bases:
            continue
        for ext in e.iter("li"):
            for c in list(ext):
                if (c.tag, (c.text or "").strip()) in (("useSkinShader", "false"), ("shaderType", "CutoutComplex")):
                    ext.remove(c)
    for e in bytype.get("GeneDef", []):
        if e.findtext("defName") != DEF_PREFIX + "TogrutaMontrals":
            continue
        for li in e.findall("renderNodeProperties/li"):
            ct = li.find("colorType")
            if ct is not None and ct.text == "Hair":
                ct.text = "Skin"
            sh = li.find("shaderTypeDef")
            if sh is not None and sh.text == "CutoutComplex":
                at = list(li).index(sh)
                li.remove(sh)
                for k, tag in enumerate(("useSkinShader", "useRottenColor")):
                    if li.find(tag) is None:
                        el = ET.Element(tag)
                        el.text = "true"
                        li.insert(at + k, el)


def redrawn_texture(texrel):
    """True for a texture path (relative to Textures/, with or without .png) that is a facing or a colour mask of a
    redrawn species head: those bytes are ours, never the donor's."""
    texrel = texrel[:-4] if texrel.lower().endswith(".png") else texrel
    return any(texrel.startswith(s["tex"] + "_") for s in _species_heads_redraw().redrawn_sets())

# Rule-pack rules CUT after copying, keyed by OUR defName -> keywords whose Rule_File
# entry and every rulesStrings line naming them are removed.
# b9f4f6ba9e (2026-10-04): the SandP nickname list is empty, so the rule only ever
# produced blank nicknames; its Nick.txt is not copied either.
RULEPACK_CUT_KEYWORDS = {"RSW_NamerPersonSandP": ["NicknameSandP"]}

DEPENDENCIES = [
    ("Ludeon.RimWorld.Biotech", "Biotech", ""),
    ("OskarPotocki.VanillaFactionsExpanded.Core", "Vanilla Expanded Framework",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2023507013"),
    ("Neronix17.Outland.Genetics", "Outland - Genetics",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2600618060"),
    ("Turnovus.Biotech.IntegratedGenes", "Integrated Genes",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2891845502"),
    # 9274831fab: the three gene dependencies MEASURED as real (genes we ship name them).
    ("RedMattis.BetterPrerequisites", "Big and Small - Framework",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2925432336"),
    ("RedMattis.BigSmall.Core", "Big and Small - Genes & More",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2920751126"),
    ("LazyFridayStudio.GenesExpandedEyes", "[LFS] Genes Expanded - Eyes",
     "https://steamcommunity.com/sharedfiles/filedetails/?id=2922457045"),
]
# dd394d076b (FACE_OPTOUT_REPAIR_ONLY_AT_HOME): the mod now ships an assembly
# (Assemblies/RimMandrakeStarWarsRaces.dll, the species traits and the Tusken look), so
# Harmony is a hard dependency: listed LAST in modDependencies, FIRST in loadAfter.
HARMONY_DEP = ("brrainz.harmony", "Harmony", "steam://url/CommunityFilePage/2009463077")
# loadAfter opens with these four (the original hard dependencies), then SOFT_AFTER.
LOAD_AFTER_DEPS = 4
# Reached only by a handful of genes or mod extensions, but reached: declared as
# loadAfter so our defs land on top of theirs, without forcing an install.
SOFT_AFTER = [
    "Ludeon.RimWorld",
    "RedMattis.BetterPrerequisites",
    "RedMattis.BigSmall.Core",
    "LazyFridayStudio.GenesExpandedEyes",
    "Neronix17.Toolbox",
    # one DamageDef modExtension, guy762_Ionization.ModExtension_HediffGiver,
    # is compiled into KotOR Core -- not into either donor.
    "guy762.MM.KotORCore",
    "guy762.starwarsxenotypes",
    "neronix17.outerrim.galacticdiversity",
    "btd.xenotyperemix.starwars",
]
# f869774f15 (DIRTY_CODE_REVIEW_STANDING_LOOP_1 wave 81): MayRequire targets in this mod
# that had no loadAfter declaration. Emitted under the sweep's own comment line.
WAVE81_AFTER = ["guy762.kotorweapons", "kentington.saveourship2", "ludeon.rimworld.anomaly",
                "ludeon.rimworld.ideology", "ludeon.rimworld.odyssey",
                "ludeon.rimworld.royalty", "mandrake.rm.flowworks", "pathfinding.framework"]
WAVE81_COMMENT = ("      <!-- Added DIRTY_CODE_REVIEW_STANDING_LOOP_1 wave 81: MayRequire "
                  "target(s) with no loadAfter declaration -->\n")

# 🔴 THE COPIER IS DRIVEN FROM THESE TWO LISTS. `copy_textures` is fed by
# `texhits`, which only `rewrite` populates -- so a field missing here is not
# merely a path left pointing at a donor, it is art that was NEVER COPIED. The
# symptom is a magenta box, and it appears only once the donor is switched off,
# which is the entire scenario this mod exists for. Adding a field here is
# therefore also the fix for the missing art behind it.
TEXFIELDS = ("texPath", "graphicPath", "iconPath", "path", "uiIconPath",
             "maskPath", "bodyNakedGraphicPath", "bodyDessicatedGraphicPath",
             "headDessicatedGraphicPath", "skullGraphicPath",
             # Added 2026-08-15 (B66/D-CHK2). Gendered and gene-icon fields --
             # `texPathFemale` is why female Chagrians went magenta while males
             # rendered, which reads as intermittent rather than as a missing field.
             "texPathFemale", "backgroundPathEndogenes", "backgroundPathXenogenes")
# Children of these are walked and rewritten. The walk takes EVERY child, not
# just `<li>` -- which is what lets `headPaths` work, whose children are the
# named tags `<Male>` and `<Female>` rather than a list.
TEXCONTAINERS = ("texPaths", "graphicPaths", "bodyTypeGraphicPaths",
                 # Added 2026-08-15 (B66/D-CHK2): `headPaths` (Male/Female --
                 # the Gand and Selkath heads) and `texturePaths` (<li> list --
                 # the Gand's mask_yuun, inside BigAndSmall.GraphicSetDef).
                 "headPaths", "texturePaths")
SUFFIXES = ("", "_north", "_south", "_east", "_west", "_side",
            "_m", "_northm", "_southm", "_eastm", "_westm")


# ---------------------------------------------------------------- utilities

def comment_safe(lines):
    """`--` is illegal INSIDE an XML comment and kills the WHOLE file at load,
    not just the comment. The `<!--` and `-->` delimiters are exempt, and so is
    a rule made of dashes."""
    out = []
    for ln in lines:
        s = ln.strip()
        if s in ("<!--", "-->") or set(s) <= set("-= "):
            out.append(ln)
            continue
        while "--" in ln:
            ln = ln.replace("--", "—", 1)
        out.append(ln)
    return out


def assert_comment_safe(text, where):
    """Guard, not a habit. Runs over every file we stage, BEFORE it is written."""
    for m in re.finditer(r"<!--(.*?)-->", text, re.S):
        if "--" in m.group(1):
            raise SystemExit("ILLEGAL `--` inside an XML comment: %s" % where)
    if "<!--" in text.split("-->")[-1]:
        raise SystemExit("unterminated XML comment: %s" % where)


def _xesc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


# ---------------------------------------------------------------- staging
#
# 🔴 ALL OR NOTHING. Every file this generator produces is STAGED here, in memory,
# and nothing touches disk until every refusal guard has passed (`commit_staged`).
# Before 2026-10-18 each writer wrote as it went, so the gene-loss guard in
# write_xenotypes fired AFTER SW_Genes, SW_HeadTypes, SW_Support, SW_Categories,
# SW_NameMakers and About.xml were already overwritten - a refused run left the mod
# half-regenerated, and a helper had to restore six files from git
# (RACES_GEN_REPAIR_STOP_SHREDDING_FIRST). The "what do we ship" readers all read
# DISK, which therefore stays the pre-run state for the whole run.
_STAGED = {}


def stage(path, text):
    assert_comment_safe(text, path)
    _STAGED[os.path.abspath(path)] = text


def read_current(path):
    """The staged text if this run produced one, else what is on disk."""
    ap = os.path.abspath(path)
    if ap in _STAGED:
        return _STAGED[ap]
    return io.open(ap, encoding="utf-8").read()


def commit_staged():
    """Write every staged file whose content changed. Returns the paths written."""
    wrote = []
    for ap, text in sorted(_STAGED.items()):
        if os.path.exists(ap) and io.open(ap, encoding="utf-8").read() == text:
            continue
        os.makedirs(os.path.dirname(ap), exist_ok=True)
        io.open(ap, "w", encoding="utf-8", newline="\n").write(text)
        wrote.append(ap)
    return wrote


def _parse_keep_comments(path):
    parser = ET.XMLParser(target=ET.TreeBuilder(insert_comments=True))
    return ET.parse(path, parser).getroot()


def _parse_shipped(path):
    """Root of the SHIPPED file at `path`: None when it does not exist, SystemExit when it exists but does not parse.
    An unparseable shipped file used to read as "nothing shipped": the never-subtract carry, the shipped gene lists and
    both loss guards all went blind together and the run rebuilt the curated catalogue from donors, reporting success."""
    if not os.path.exists(path):
        return None
    try:
        return ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise SystemExit("REFUSING TO WRITE (nothing has been written): the shipped file %s does not parse (%s). "
                         "Repair it (git has the last good copy); a rebuild over it would drop every def and "
                         "gene list this run cannot re-derive." % (path, exc))


def _key(e):
    # 🪤 ABSTRACT PARENTS HAVE NO defName — they are keyed by a Name= ATTRIBUTE.
    # Keying on defName alone silently skipped every abstract, and an abstract that
    # vanishes breaks its CHILDREN (a ParentName that resolves to nothing: they inherit
    # nothing). MEASURED 2026-08-23: RSW_GunganEars and two head types were lost here.
    return e.findtext("defName") or e.get("Name")


def _canon(e):
    """A def's MEANING: tags, attributes, stripped text, children - no comments, no
    layout whitespace, and no EMPTY <modExtensions> (what DROP_EXT_CLASSES leaves; the
    four tattoo genes ship that block commented out instead). Two elements with equal
    _canon load identically."""
    kids = tuple(_canon(c) for c in e if isinstance(c.tag, str)
                 and not (c.tag == "modExtensions" and not len(c)))
    return (e.tag, tuple(sorted(e.attrib.items())), (e.text or "").strip(), kids)


def own_fields(elements):
    """Lay our own texts, signs and values (gen_races_own.json: defName -> {tag: text, or null for "take it out"}) over the
    donors'. A field that a person or a run rewrites in the mod is recorded there, or the next regeneration undoes it."""
    with io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "gen_races_own.json"), encoding="utf-8") as f:
        own = json.load(f)
    for e in elements:
        for tag, text in own.get(_key(e), {}).items():
            c = e.find(tag)
            if text is None:
                if c is not None:
                    e.remove(c)
                continue
            if c is None:
                c = ET.SubElement(e, tag)
            c.text = text


def write_xml(path, header_lines, elements, keep_existing=True):
    """Stage a Defs file. 🔑 NEVER SUBTRACT, unless the caller says otherwise.

    ⭐ OWNER'S RULING 2026-08-23: this generator may ADD, it may never SUBTRACT.
    MEASURED that day, on a rebuild whose species count matched perfectly: SW_Genes
    lost **17** defs — `RSW_DevaronianHorns`, `RSW_GeonosianHead`,
    `RSW_Eyes_HugeRed` among them — while gaining 42. The losses are
    APPEARANCE genes the shipped xenotypes still name, so dropping them is a
    cross-reference error and a species losing its face.

    ⇒ Any def already in the file that this run did not produce is CARRIED.
    ⚠️ IT RATCHETS: a genuinely dead def needs deleting by hand. Taken knowingly.

    🔑 THE EXISTING FILE IS THE LAYOUT (2026-10-18). Each def keeps its place and
    the XML comments around it (owner rulings live in some of them - Ugnaught's dull
    pink, Umbaran's grey-blue, the disabled tattoo filter). A rebuilt def that MEANS
    the same as its old self (`_canon`) leaves the old text untouched, comments and
    whitespace included; one that differs replaces it in the same slot; a def new to
    the file goes in before the first def whose key sorts after it. Before this, a
    run re-sorted the file and dropped every comment, so no run could reproduce the
    committed file and every regeneration was an unreadable diff.
    """
    elements = list(elements)
    own_fields(elements)
    root = ET.Element("Defs")
    if keep_existing and os.path.exists(path):
        try:
            old_root = _parse_keep_comments(path)
        except ET.ParseError as exc:
            raise SystemExit("REFUSING TO WRITE (nothing has been written): the shipped file %s does not parse "
                             "(%s); carrying its defs is impossible, and rebuilding over it would drop them."
                             % (path, exc))
    else:
        old_root = None
    if old_root is None:
        for e in elements:
            root.append(e)
    else:
        new = {}
        for e in elements:
            new.setdefault(_key(e), e)
        placed = set()
        fresh = []                                   # elements this run laid out
        carried = replaced = 0
        for c in old_root:
            if not isinstance(c.tag, str):          # a comment
                root.append(c)
                continue
            k = _key(c)
            if k in new:
                e = new.pop(k)
                placed.add(id(e))
                if _canon(e) == _canon(c):
                    root.append(c)                  # same meaning: keep its text
                else:
                    e.tail = c.tail
                    root.append(e)
                    fresh.append(e)
                    replaced += 1
            elif k:
                root.append(c)
                carried += 1
        if carried:
            print("  %s: carried %d existing def(s) this run did not rebuild"
                  % (os.path.basename(path), carried), file=sys.stderr)
        if replaced:
            print("  %s: %d def(s) rebuilt DIFFERENTLY from the shipped text"
                  % (os.path.basename(path), replaced), file=sys.stderr)
        for e in elements:                       # new to the file (or a duplicate key)
            if id(e) in placed:
                continue
            k = _key(e) or ""
            at = next((i for i, c in enumerate(root)
                       if isinstance(c.tag, str) and (_key(c) or "") > k), len(root))
            root.insert(at, e)
            fresh.append(e)
        root.text = old_root.text if old_root.text is not None else "\n  "
        for e in fresh:
            ET.indent(e, space="  ", level=1)
            if e.tail is None:
                e.tail = "\n  "
        for c in root[:-1]:
            if not (c.tail or "").endswith("  "):
                c.tail = "\n  "
        if len(root):
            root[-1].tail = "\n"
    if old_root is None:
        ET.indent(root, space="  ")
    body = ET.tostring(root, encoding="unicode")
    head = comment_safe(['<?xml version="1.0" encoding="utf-8"?>', "<!--"]
                        + ["  " + l for l in header_lines] + ["-->"])
    stage(path, "\n".join(head) + "\n" + body + "\n")


# ---------------------------------------------------------------- loading

def load_dump():
    def j(n):
        return json.load(io.open(DUMP + "/defs/" + n, encoding="utf-8"))["defs"]
    x = {d["defName"]: d for d in j("XenotypeDef.json")}
    g = {d["defName"]: d for d in j("GeneDef.json")}
    return x, g


def donor_xml_files(root):
    """1.6 load folders only: the mod root and `1.6`. AdditionalMods folders are
    conditional on other mods and are not ours to copy."""
    skip = ("1.4", "1.5", "About", "Languages", "Source", "Assemblies",
            "Common", "Common_Old", "Textures", "Sounds", "BTD_Data")
    out = []
    for dp, dn, fn in os.walk(root):
        rel = os.path.relpath(dp, root).replace("\\", "/")
        if rel.split("/")[0] in skip or "AdditionalMods" in rel:
            continue
        out += [os.path.join(dp, f) for f in fn if f.endswith(".xml")]
    return sorted(set(out))


def index_donors():
    """defName -> (donorTag, element); Name= -> (donorTag, element).

    PawnKindDefs are held apart. Outer Rim names a xenotype and a pawn kind the
    same thing (`OuterRim_Wookiee` is both), and a single defName-keyed index
    silently keeps whichever file was walked last."""
    defs, absts, kinds = {}, {}, {}
    for tag, cfg in DONORS.items():
        for fp in donor_xml_files(cfg["root"]):
            try:
                r = ET.parse(fp).getroot()
            except ET.ParseError:
                continue
            if r.tag != "Defs":
                continue
            for el in r:
                if not isinstance(el.tag, str):
                    continue
                dn = el.findtext("defName")
                if el.tag == "PawnKindDef":
                    if dn:
                        kinds[dn] = (tag, el)
                    if el.get("Name"):
                        kinds["@" + el.get("Name")] = (tag, el)
                    continue
                if dn:
                    defs[dn] = (tag, el)
                if el.get("Name"):
                    absts[el.get("Name")] = (tag, el)
    return defs, absts, kinds


def index_strings():
    """donorTag -> {relative path without .txt (lowercased) -> abs file}."""
    idx = {}
    for tag, root in LANG.items():
        m = {}
        for dp, dn, fn in os.walk(root):
            for f in fn:
                if f.lower().endswith(".txt"):
                    rel = os.path.relpath(os.path.join(dp, f), root)
                    m[rel.replace("\\", "/")[:-4].lower()] = \
                        os.path.join(dp, f)
        idx[tag] = m
    return idx


def rawtext_ids(el):
    """ids of every node inside a RulePackDef's free-text blocks."""
    out = set()
    for parent in el.iter():
        if parent.tag in RAWTEXT_TAGS:
            for d in parent.iter():
                out.add(id(d))
    return out


def index_textures():
    """donorTag -> {relative path without .png (lowercased) -> abs file}."""
    idx = {}
    for tag, cfg in DONORS.items():
        m = {}
        for r in cfg["tex"]:
            for dp, dn, fn in os.walk(r):
                for f in fn:
                    if f.lower().endswith(".png"):
                        rel = os.path.relpath(os.path.join(dp, f), r)
                        m[rel.replace("\\", "/")[:-4].lower()] = \
                            os.path.join(dp, f)
        idx[tag] = m
    return idx


# ---------------------------------------------------------------- species

def species_table(x, donor_defs=None):
    """The roster: every species the donors define, however they are named.

    🔴 THE SECOND LOOP USED TO READ ONLY THE DUMP, AND THAT IS A ONE-WAY LEAK.
    A dump captured with the donors switched off does not contain their
    xenotypes, so every BTD-only species that is not in BTD's own equivalencies
    table simply vanished from the roster — and because the roster is what
    `pick_species` iterates, the generator would then REFUSE TO WRITE rather
    than ship a shrunken mod. Measured 2026-08-19: five species were being lost
    exactly this way (Anzati, Muun, Ortolan, SithZ, Togorian), and the refusal
    they caused is what had blocked D-CHK2's regenerate since 2026-08-15.

    ⇒ Read the donors' XML ON DISK, the same fallback `_gene_exists` already
    has. The dump stays as a secondary source so a species is picked up whether
    the donors are on or off. This permanently removes the dependency on
    donor-mods-active-at-dump-time.
    """
    rows = {}
    root = ET.parse(BTD + "/BTD_Data/XenotypeEquivalencies.xml").getroot()
    for grp in root.findall("EquivalentGroup"):
        rows[grp.findtext("Species")] = (grp.findtext("BTD"),
                                         grp.findtext("SWX"),
                                         grp.findtext("OR"))
    names = list(x)
    if donor_defs:
        names += [n for n, v in donor_defs.items()
                  if v[1].tag == "XenotypeDef" and n not in x]
    for n in names:
        if n.startswith("BTD_") and not any(n == v[0] for v in rows.values()):
            rows.setdefault(n[4:], (n, None, None))
    return rows


# Shipped xenotype defNames that are NOT SPECIES_PREFIX + species. Without an entry
# here the rebuilt species misses its shipped self, is rebuilt from donors under the
# old name, and the renamed one is carried beside it: two Sith Kissai.
SPECIES_DEFNAME = {
    # f894fe574d, XENOTYPE_CANON_CORRECTION_1: off the false "Pureblood"
    "SithKissaiPureblood": "RSW_RimMandrakeSithKissai",
}


def clean_name(species):
    return SPECIES_DEFNAME.get(species) or (
        SPECIES_PREFIX + re.sub(r"[^A-Za-z0-9]", "", species))


def _genes_of(el):
    """Gene list straight off a donor's XML element."""
    node = el.find("genes")
    return [li.text.strip() for li in node] if node is not None else []


def _forces_head(gene, g, donor_defs=None):
    """Does this gene force a head type?

    Checks the dump AND the donors' XML, because neither alone is complete:
    once a donor is switched off its genes vanish from the dump, and a gene
    from a mod we keep is not in the donor XML."""
    f = (g.get(gene) or {}).get("fields") or {}
    if f.get("forcedHeadTypes"):
        return True
    if donor_defs and gene in donor_defs:
        el = donor_defs[gene][1]
        node = el.find("forcedHeadTypes")
        return node is not None and len(node) > 0
    return False


def _gene_exists(gene, g, donor_defs):
    """A gene is real if the live game has it OR a donor's XML defines it.

    🔴 The dump alone is not enough and the reason is subtle: this generator is
    normally re-run AFTER the donors have been switched off, at which point
    their genes are absent from the dump exactly as their xenotypes are. Judging
    'does this gene resolve' from that dump rejects every species the donors
    supplied -- which is the whole catalogue."""
    return gene in g or gene in donor_defs


def _is_donor_gene(gene, g, donor_defs):
    """Is this gene one the donors supply — judged the same way `_gene_exists`
    judges existence, and for the same reason.

    🔴 Added 2026-08-15. `main` used a bare `g[gene]["packageId"]`, which threw
    `KeyError: 'GS_Primitive'` and stopped the generator DEAD once the three
    donors left the mod list: their genes vanish from the dump, so the lookup
    misses entirely rather than returning a non-donor answer. That is the
    chicken-and-egg this whole mod exists to break — the tool that frees us from
    the donors must not itself require them to be loaded.

    Dump first (it is authoritative about attribution when present), then the
    donors' own XML on disk, which survives being switched off."""
    if gene in g:
        return g[gene].get("packageId") in DONOR_PIDS
    return gene in donor_defs


def _is_specific(gene, species):
    """A head gene named for the species beats a generic one.

    `guy762_Head_rodian` gives a Rodian its snoot; `Outland_ScaleSkin` gives it
    a generic reptile head and renders a scaly human. Both force a head, so a
    count of head-forcing genes cannot tell them apart -- the NAME can."""
    key = re.sub(r"[^a-z]", "", species.lower())
    return bool(key) and key in re.sub(r"[^a-z]", "", gene.lower())



def _fields_from_xml(el):
    """The dump's `fields` shape, rebuilt from a donor's XML element.

    🔴 THE SAME ONE-WAY LEAK AS `species_table`, one field set later. `pick_species`
    was given a read-the-donors'-XML fallback for GENES on 2026-08-19, but the
    species' METADATA — description, iconPath, inheritable, canGenerateAsCombatant,
    combatPowerFactor — kept coming from the dump alone. A donor xenotype that is on
    disk but absent from the dump (BTD's Harmony patch deletes the SWX and Outer Rim
    duplicates at load, so most of them are) therefore built with EMPTY metadata:
    blank description, blank icon, `inheritable false`, `canGenerateAsCombatant
    false`. MEASURED 2026-08-23 on Abednedo — `OuterRim_Abednedo` is in the donor XML
    and not in the dump, and regenerating blanked all four.

    Half a fallback is worse than none: it looks like it works.
    """
    def t(tag, default=None):
        v = el.findtext(tag)
        return default if v is None else v
    f = {}
    for tag in ("label", "description", "iconPath", "nameMaker", "nameMakerFemale"):
        v = el.findtext(tag)
        if v is not None:
            f[tag] = v
    for tag in ("inheritable", "canGenerateAsCombatant"):
        v = el.findtext(tag)
        if v is not None:
            f[tag] = (v.strip().lower() == "true")
    for tag in ("combatPowerFactor", "chanceToUseNameMaker"):
        v = el.findtext(tag)
        if v is not None:
            try:
                f[tag] = float(v)
            except ValueError:
                pass
    return f


def pick_species(x, g, donor_defs):
    """Compose each species from the DONORS' XML ON DISK, unioning head genes.

    🔴 THIS USED TO READ THE LIVE DEF DUMP AND WAS STRUCTURALLY BLIND.
    The preference order was BTD, then SWX, then Outer Rim -- but the dump was
    captured with BTD ACTIVE, and BTD's Harmony patch DELETES the SWX and Outer
    Rim duplicates at load. Those two candidates were already absent from the
    dump, so the fallback could never fire and every species came from BTD.
    BTD's lists carry head-BONE genes without the head-TYPE genes the other
    donors have, so ten species rendered with plain human heads and others got
    a generic reptile head instead of their own.

    ⇒ Choosing between three donors by reading a post-dedup dump cannot work.
    Read the XML on disk, where all three still exist whatever the load order
    did to them.
    """
    built, skipped, stripped = [], [], []
    for species, cand in sorted(species_table(x, donor_defs).items()):
        if species in DROP_SPECIES:
            skipped.append((species, "dropped by owner ruling"))
            continue
        # every donor's version of this species, from DISK
        versions = [(c, donor_defs[c][1]) for c in cand if c and c in donor_defs]
        if not versions:
            skipped.append((species, "no donor XML defines it"))
            continue
        src, base_el = versions[0]
        glist = list(_genes_of(base_el))
        # union the head genes the base is missing
        extra = []
        for name, el in versions[1:]:
            for n in _genes_of(el):
                if (n not in glist
                        and _forces_head(n, g, donor_defs)
                        and _is_specific(n, species)):
                    extra.append(n)
        if extra:
            # a species-specific head wins; drop generic head-forcers so two
            # genes are not fighting over the same head slot
            glist = [n for n in glist
                     if not (_forces_head(n, g, donor_defs)
                             and not _is_specific(n, species))]
            glist += [n for n in extra if n not in glist]
        if not glist:
            skipped.append((species, "source carries no genes"))
            continue
        missing = [n for n in glist if not _gene_exists(n, g, donor_defs)]
        if missing:
            # 🔴 OWNER'S RULING 2026-08-15: "Remove any genes from our implementation
            # of the xenotypes that aren't supported in our mod at this time. We will
            # investigate what to do later."
            # ⇒ A SPECIES IS NEVER DROPPED FOR A GENE. This used to `continue`, which
            # cost six species to four genes — three Force genes that exist in NO donor
            # tree (so no re-dump could ever surface them) and one that lives in a path
            # `donor_xml_files` deliberately skips. Stripping was measured safe before it
            # was written: no species empties and not one loses its head-forcing gene.
            glist = [n for n in glist if n not in missing]
            stripped.append((species, missing))
            if not glist:
                skipped.append((species, "every gene unresolvable: %s" % missing[:3]))
                continue
        # dump first, donor XML second - see _fields_from_xml for why both are needed
        _f = (x.get(src) or {}).get("fields", {}) or _fields_from_xml(base_el)
        built.append(dict(species=species, src=src, f=_f,
                          genes=glist, headless=not [n for n in glist if _forces_head(n, g, donor_defs)]))
    if stripped:
        print("== genes STRIPPED (owner's ruling: never drop a species for a gene)")
        for sp, ms in sorted(stripped):
            print("  %-14s %s" % (sp, ", ".join(ms)))
    return built, skipped


# ---------------------------------------------------------------- closure

def closure(seeds, defs, absts):
    """Everything donor-owned that the seed defs can reach, plus the abstract
    parents they inherit from. A ParentName that resolves to nothing inherits
    nothing, so an abstract that is used must travel with the def."""
    seen, abstract = set(), set()
    queue = [("d", n) for n in seeds]
    while queue:
        kind, n = queue.pop()
        if kind == "d":
            if n in seen or n not in defs:
                continue
            seen.add(n)
            el = defs[n][1]
        else:
            if n in abstract or n not in absts:
                continue
            abstract.add(n)
            el = absts[n][1]
        raw = rawtext_ids(el)
        for sub in [el] + list(el.iter()):
            pn = sub.get("ParentName")
            if pn and pn in absts:
                queue.append(("a", pn))
            if id(sub) in raw:
                continue
            t = (sub.text or "").strip()
            if t and re.fullmatch(r"[A-Za-z0-9_.]+", t) and t in defs:
                queue.append(("d", t))
    return seen, abstract


def rename_map(names, prefix=DEF_PREFIX):
    """Strip the donor prefix so the result carries no trace of it -- otherwise
    a grep for `guy762_` can never come back clean and stops being a check."""
    out, taken = {}, {}
    for n in sorted(names):
        base = n
        for cfg in DONORS.values():
            if base.startswith(cfg["prefix"]):
                base = base[len(cfg["prefix"]):]
                break
        new = prefix + base
        if new in taken:
            new = prefix + n.replace(".", "_")
        taken[new] = n
        out[n] = new
    return out


# ---------------------------------------------------------------- rewriting

def resolve_tex(path, texidx, home):
    """Which donor owns this texture path, if any. A path that resolves nowhere
    in the donors belongs to Core or Biotech and MUST be left alone."""
    order = [home] + [t for t in DONORS if t != home]
    for tag in order:
        m = texidx[tag]
        low = path.lower()
        if any(low + s in m for s in SUFFIXES):
            return tag
        if any(k.startswith(low + "/") for k in m):     # Graphic_Random dir
            return tag
    return None


def cut_rules(el, keywords):
    """Remove each keyword's Rule_File entry and every rulesStrings line naming it;
    a rule that only fed a removed sub-rule (`nickName->[NicknameX]`) goes with it."""
    dead = set(keywords)
    for rr in el.iter("rulesRaw"):
        for li in list(rr):
            if li.findtext("keyword") in dead:
                rr.remove(li)
    for rs in el.iter("rulesStrings"):
        lines = list(rs)
        # names of sub-rules whose only body names a dead keyword
        subs = {(li.text or "").split("->", 1)[0].split("(")[0]
                for li in lines
                if any("[%s]" % k in (li.text or "") for k in dead)}
        for li in lines:
            t = li.text or ""
            if any("[%s]" % k in t for k in dead) or any("[%s]" % n in t for n in subs):
                rs.remove(li)


def rewrite(el, defmap, absmap, texidx, home, texhits,
            stridx=None, strhits=None):
    """Rename every reference in place. A reference left pointing at a donor
    name still resolves TODAY and breaks silently the moment the donor is
    switched off, which is the entire point of this mod."""
    for parent in list(el.iter()):
        for child in list(parent):
            cls = child.get("Class")
            if cls in DROP_EXT_CLASSES:
                parent.remove(child)
            elif cls in MAYREQUIRE_EXT_CLASSES and not child.get("MayRequire"):
                child.set("MayRequire", MAYREQUIRE_EXT_CLASSES[cls])
    raw = rawtext_ids(el)
    # Rule_File word lists. Claimed here, before the texture pass, because
    # `path` is also a texture field name and the two must not be confused.
    rulefiles = set()
    if stridx is not None:
        for li in el.iter("li"):
            if li.get("Class") != "Rule_File":
                continue
            p = li.find("path")
            if p is None or not (p.text or "").strip():
                continue
            rulefiles.add(id(p))
            rel = p.text.strip()
            tag = home if rel.lower() in stridx.get(home, {}) else next(
                (t for t in stridx if rel.lower() in stridx[t]), None)
            if tag is None:
                # b80d5967b1: a word list no donor ships but WE do (the canon Aqualish
                # and Neimoidian lists) is pointed at our copy; nothing to copy.
                if os.path.exists(os.path.join(OUT, "Languages/English/Strings", STRNS,
                                               home, rel + ".txt")):
                    p.text = "%s/%s/%s" % (STRNS, home, rel)
                continue
            strhits.add((tag, rel))
            p.text = "%s/%s/%s" % (STRNS, tag, rel)
    nm = el.get("Name")
    if nm in absmap:
        el.set("Name", absmap[nm])
    elif nm in defmap:
        el.set("Name", defmap[nm])
    for sub in [el] + list(el.iter()):
        pn = sub.get("ParentName")
        if pn in absmap:
            sub.set("ParentName", absmap[pn])
        elif pn in defmap:
            sub.set("ParentName", defmap[pn])
        if id(sub) in raw:
            continue
        if sub.tag in defmap:
            sub.tag = defmap[sub.tag]
        if sub.tag == "label":
            continue                    # the player reads it: a label that is also a def's name ("Cerean") stays a word
        t = (sub.text or "").strip()
        if t in defmap:
            sub.text = defmap[t]
        elif t in JAWA_GENES:
            sub.text = JAWA_GENES[t]
    # exclusionTags are free strings, not defs, and the donors namespace theirs.
    # Renaming keeps the grep for a surviving donor prefix meaningful; every
    # user of these tags is in this mod, so mutual exclusion is unaffected.
    for sub in [el] + list(el.iter()):
        if sub.tag not in ("exclusionTags", "styleTags", "styleItemTags"):
            continue
        for c in list(sub) + [sub]:
            t = (c.text or "").strip()
            for cfg in DONORS.values():
                if t.startswith(cfg["prefix"]):
                    c.text = PREFIX + t[len(cfg["prefix"]):]
    # texture paths
    def do_path(node):
        p = (node.text or "").strip()
        if not p:
            return
        tag = resolve_tex(p, texidx, home)
        if tag:
            node.text = "%s/%s/%s" % (TEXNS, tag, p)
            texhits.add((tag, p))
    for sub in [el] + list(el.iter()):
        if id(sub) in rulefiles or id(sub) in raw:
            continue
        if sub.tag in TEXFIELDS:
            do_path(sub)
        elif sub.tag in TEXCONTAINERS:
            for c in sub:
                do_path(c)
    return el


def copy_strings(strhits, stridx):
    """Always copied, even under --no-textures: a few hundred KB of word lists
    is not what that flag exists to skip, and verify() checks them."""
    n = 0
    for tag, rel in sorted(strhits):
        src = stridx[tag].get(rel.lower())
        if not src:
            continue
        dst = os.path.join(OUT, "Languages/English/Strings", STRNS, tag,
                           rel + ".txt")
        n += 1
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copyfile(src, dst)
    return n


def wire_surnames(bytype):
    """A donor namer ships a surname list (keyword LastName<X>, path .../Last) and
    then draws `lastGenerated` from the FIRST-name list [Name<X>], so a pawn gets
    two given names. Point lastGenerated at the surname keyword. Packs with no
    LastName keyword (Gand, Chiss) and packs already wired are left alone.
    Returns the number of packs changed."""
    n = 0
    for e in bytype.get("RulePackDef", []):
        kws = {k.text for k in e.findall("rulePack/rulesRaw/li/keyword")}
        changed = False
        for li in e.findall("rulePack/rulesStrings/li"):
            t = li.text or ""
            if not t.startswith("lastGenerated->"):
                continue
            for kw in kws:
                if kw.startswith("LastName") and ("Name" + kw[8:]) in kws:
                    new = t.replace("[Name" + kw[8:] + "]", "[" + kw + "]")
                    if new != t:
                        li.text, changed = new, True
        n += changed
    return n


# 🔴 SIZE GENES ARE REAL (owner, 2026-08-22: "I'd like it to affect carrying capacity,
# food, melee, etc. just as you say. Let's use this stuff right."). The donor ships
# every RSW_BodySizeGene_* as SM_Cosmetic_BodySizeOffset (sprite only, mechanical size
# 1.0). 1c3a673fe hand-edited them to SM_BodySizeOffset; 7707a6aca's regeneration
# rebuilt them from the donor and silently put the cosmetic stat back
# (SIZE_GENES_RECONCILE_LOST_IN_REGEN). So the change lives HERE, at the source, and
# selftest_size_genes_real.py fails if any of them is cosmetic again.
# defName suffix -> (SM_BodySizeOffset, biostatMet, description). Largest 1.70 stays
# under B&S's 1.99 BS_Giant (giant-weapon) threshold.
SIZE_GENES_REAL = {
    "big":      (0.2, -1, "Body size 1.20 against a baseliner's 1.00. Real size: carrying "
                          "capacity, food, melee and health scale all move with it."),
    "bigger":   (0.5, -2, "Body size 1.50 against a baseliner's 1.00. Real size: carrying "
                          "capacity, food, melee and health scale all move with it."),
    "biggest":  (0.7, -3, "Body size 1.70 against a baseliner's 1.00. Real size: carrying "
                          "capacity, food, melee and health scale all move with it."),
    "small":    (-0.2, 3, "Body size 0.80 against a baseliner's 1.00. Real size: eats less, "
                          "carries less, hits lighter."),
    "smaller":  (-0.5, 5, "Body size 0.50 against a baseliner's 1.00. Real size: eats much "
                          "less, carries much less, hits much lighter."),
    # No xenotype carries _smallest (2026-10-20); Yoda's species uses BS_RabbitFrame
    # (0.40, BodySizeIsReal.xml). Kept real so no cosmetic size gene exists to be
    # picked by mistake; metabolism +6 continues the +3/+5 step (FOUNDRY's number).
    "smallest": (-0.7, 6, "Body size 0.30 against a baseliner's 1.00. Real size: eats very "
                          "little, carries very little, hits very lightly."),
}


def make_size_genes_real(bytype):
    """Rewrite the donor's cosmetic RSW_BodySizeGene_* into real (mechanical) size."""
    seen = set()
    for e in bytype.get("GeneDef", []):
        name = e.findtext("defName") or ""
        if not name.startswith(DEF_PREFIX + "BodySizeGene_"):
            continue
        suffix = name[len(DEF_PREFIX + "BodySizeGene_"):]
        if suffix not in SIZE_GENES_REAL:
            raise SystemExit("size gene %s has no SIZE_GENES_REAL row: decide it" % name)
        off, met, desc = SIZE_GENES_REAL[suffix]
        so = e.find("statOffsets")
        if so is None:
            so = ET.SubElement(e, "statOffsets")
        for c in list(so):
            if c.tag in ("SM_Cosmetic_BodySizeOffset", "SM_BodySizeOffset"):
                so.remove(c)
        ET.SubElement(so, "SM_BodySizeOffset").text = repr(off)
        bm = e.find("biostatMet")
        if bm is None:
            bm = ET.SubElement(e, "biostatMet")
        bm.text = str(met)
        d = e.find("description")
        if d is None:
            d = ET.SubElement(e, "description")
        d.text = desc
        seen.add(suffix)
    missing = set(SIZE_GENES_REAL) - seen
    if missing and bytype.get("GeneDef"):
        print("  size genes not rebuilt this run (carried as shipped): %s"
              % ", ".join(sorted(missing)), file=sys.stderr)


def apply_overrides(bytype, texhits):
    """Edits we own that used to be PatchOperations against a donor def. Now
    that the def IS ours the patch has nowhere to apply, so the change is made
    at the source.

    The Jawa xenotype rolls between three big-eye colours. Two are authored here
    with the glow sprite; the third is the copied donor gene, whose flat art
    would make one roll in three look painted on rather than lit.
    """
    wire_surnames(bytype)
    make_size_genes_real(bytype)
    wire_skin_shader_heads(bytype)
    for e in bytype.get("HeadTypeDef", []):
        if _key(e) in HEAD_KEEP_NO_SKIN_SHADER:
            continue
        for ext in e.iter("li"):
            for u in ext.findall("useSkinShader"):
                if (u.text or "").strip().lower() == "false":
                    ext.remove(u)
    for e in bytype.get("GeneDef", []):
        if e.findtext("defName") != DEF_PREFIX + "Eyes_HugeYellow":
            continue
        for li in e.findall("renderNodeProperties/li"):
            li.find("texPath").text = TEXNS + "/Jawa/jawaeyes_glow"
            if li.find("shaderTypeDef") is None:
                ET.SubElement(li, "shaderTypeDef").text = "MoteGlow"
            ds = li.find("drawSize")
            if ds is not None:
                ds.text = "0.16"
        return True
    return False


def copy_textures(texhits, texidx, dry=False):
    """Every directional variant, not just the base name -- a body or head that
    ships only `_south` here renders from nothing in three of four facings."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "art"))
    from artwrite import TextureWriter     # ART_VERSION_WRANGLING_1: the only writer into Textures/
    tw = TextureWriter(__file__)
    n_files = n_absent = 0
    for tag, p in sorted(texhits):
        m = texidx[tag]
        low = p.lower()
        srcs = [m[low + s] for s in SUFFIXES if low + s in m]
        srcs += [v for k, v in m.items() if k.startswith(low + "/")]
        if not srcs:
            for other in DONORS:
                mm = texidx[other]
                srcs = [mm[low + s] for s in SUFFIXES if low + s in mm]
                srcs += [v for k, v in mm.items() if k.startswith(low + "/")]
                if srcs:
                    break
        for s in srcs:
            base = next(r for cfg in DONORS.values() for r in cfg["tex"]
                        if s.startswith(r))
            rel = os.path.relpath(s, base).replace("\\", "/")
            dst = os.path.join(OUT, "Textures", TEXNS, tag, rel)
            if redrawn_texture("/".join((TEXNS, tag, rel))):
                continue
            n_files += 1
            if dry:
                if not os.path.exists(dst):
                    n_absent += 1
                continue
            if os.path.exists(dst):
                continue           # what the mod has is ours, redrawn or not: a donor picture only fills a gap
            tw.copy(s, dst)        # through the art ledger
    if not dry:
        tw.report()
    else:
        print("  textures (dry): %d of %d not yet in the mod" % (n_absent, n_files),
              file=sys.stderr)
    return n_files


# ---------------------------------------------------------------- emitters

ABOUT = """<?xml version="1.0" encoding="utf-8"?>
<ModMetaData>
  <packageId>mandrake.rsw.starwarsraces</packageId>
  <name>RimMandrake - Star Wars Races</name>
  <author>mandrake</author>
  <supportedVersions>
    <li>1.6</li>
    <li>1.7</li>
  </supportedVersions>
{VERSION}  <description>{DESC}</description>
  <modDependencies>
{DEPS}  </modDependencies>
  <loadAfter>
{AFTER}  </loadAfter>
</ModMetaData>
"""

DESC = """{N} Star Wars species in one mod, from Abednedo to Zygerrian, each with its own genes, looks and icon. The clan's own Jawa come as well.

This mod replaces Star Wars Xenotypes, Outer Rim - Galactic Diversity and [BTD] Xenotype REMIX. Those three overlap and add many of the same species. Everything needed from them is included here, so all three can be switched off.

WHAT YOU GET
- The species, with their genes, heads and icons.
- Names that fit. A Twi'lek is still named like a Twi'lek.
- Sixteen kinds of people from Outer Rim, so that factions which use them can still send raids and caravans.
- Three species with a trait of their own. Geonosians work faster near other Geonosians and slower when alone. A Bothan's fur shows its mood, which helps or harms its trading and persuading. Abednedo mine and build faster under a mountain roof. Each trait has a switch in Mod Settings.
- Tuskens who stay masked.
- A setting for face tattoos on alien heads. It is off by default, because those tattoos are drawn for a human face.

CREDIT. Most of the art and the gene design is the work of others.
- Star Wars Xenotypes, by guy762 - Workshop 2915192253. Genes, textures and name lists.
- Outer Rim - Galactic Diversity, by Neronix17 - Workshop 2980427615. Genes, head types, species icons and the sixteen kinds of people.
- [BTD] Xenotype REMIX, by beeteedubs - Workshop 3458153185. The choice of which source supplies each species, and the gene lists.
- Sov.Sith - Workshop 3485069256. The bone head gene and one pair each of yellow and orange eyes.
- Alpha Genes, by sarg. Five of the Jawa's genes: weak teeth, survival instinct, table resistance, stinky and frail skin.
- Vanilla Races Expanded - Archon - Workshop 3067715093. The short pregnancy gene.

Made for this mod: the Jawa's skittishness, hooded face, inability to dig, and glowing orange and amber eyes.

REQUIRED. Biotech, Harmony, Vanilla Expanded Framework, Outland - Genetics, Integrated Genes, Big and Small - Framework, Big and Small - Genes & More, and [LFS] Genes Expanded - Eyes. Many species use genes from these mods, so keep them installed."""


def write_about(n_species):
    deps = ""
    for pid, name, url in DEPENDENCIES + [HARMONY_DEP]:
        deps += "    <li>\n      <packageId>%s</packageId>\n" % pid
        deps += "      <displayName>%s</displayName>\n" % _xesc(name)
        if url:
            deps += "      <steamWorkshopUrl>%s</steamWorkshopUrl>\n" % url
        deps += "    </li>\n"
    after = "".join("    <li>%s</li>\n" % p
                    for p in [HARMONY_DEP[0]]
                    + [d[0] for d in DEPENDENCIES[:LOAD_AFTER_DEPS]] + SOFT_AFTER)
    after += WAVE81_COMMENT + "".join("    <li>%s</li>\n" % p for p in WAVE81_AFTER)
    _after = ([HARMONY_DEP[0]] + [d[0] for d in DEPENDENCIES[:LOAD_AFTER_DEPS]]
              + SOFT_AFTER + WAVE81_AFTER)
    _undeclared = [d[0] for d in DEPENDENCIES + [HARMONY_DEP] if d[0] not in _after]
    if _undeclared:
        raise SystemExit("dependency missing from loadAfter: %s" % _undeclared)
    # 🔑 Count what the mod SHIPS, not what this run rebuilt. Six species have no
    # donor and are carried verbatim (ORPHAN_XENOTYPES), so `n_species` is 63 and the
    # catalogue is 69 - and an About.xml advertising 63 is simply a false claim on the
    # mod page. Same rule as everywhere else here: the shipped artifact is the answer.
    desc = DESC.format(N=(_shipped_species_count() or n_species))
    desc = _xesc(desc)
    p = os.path.join(OUT, "About/About.xml")
    shipped = _parse_shipped(p)          # the version is raised by whoever releases the mod, never by a regeneration
    version = shipped.findtext("modVersion") if shipped is not None else None
    stage(p, ABOUT.format(DESC=desc, DEPS=deps, AFTER=after,
                          VERSION="  <modVersion>%s</modVersion>\n" % version if version else ""))


RULE = "=" * 76


def header(title, body):
    return ([RULE, title, RULE, "",
             "GENERATED by src/RimMandrake/Utils/gen_races_mod.py. "
             "Do not hand-edit.", ""]
            + body.split("\n") + [RULE])


def namemaker_for(b, x, tbl, defmap):
    """(nameMaker, nameMakerFemale, chance) for one species, already renamed.

    First choice is whatever the donors put on this species, taken from any of
    the three candidate xenotypes -- the source we build the gene list from does
    not always carry the namer. Second choice is the namer whose name IS the
    species, which recovers the ones the donors left commented out: guy762
    disabled Twi'lek, Cathar, Echani and Miraluka because their namers fought
    the forced names on KotOR Weapons & Armor's hero pawnkinds. Those hero kinds
    reference guy762's xenotypes, not ours, so the conflict does not reach here
    and a Twi'lek gets a Twi'lek name."""
    for cand in tbl.get(b["species"], ()):
        if not cand or cand not in x:
            continue
        f = x[cand]["fields"]
        if f.get("nameMaker"):
            return (defmap.get(f["nameMaker"], f["nameMaker"]),
                    defmap.get(f.get("nameMakerFemale"),
                               f.get("nameMakerFemale")),
                    f.get("chanceToUseNameMaker"))
    bare = re.sub(r"[^A-Za-z0-9]", "", b["species"]).lower()
    for donor, ours in defmap.items():
        if donor.lower() == "kotor_namer" + bare:
            return ours, None, None
    return None, None, None


# Owner rulings 2026-10-09 (UNSUBSTANTIATED_SPECIES_ABILITIES_1, decided by question card):
# genes REMOVED from the shipped lists. Applied to the shipped list on every run, so the
# ratchet in _shipped_gene_lists can never bring them back. Everything not listed stays.
OWNER_GENE_REMOVALS = {
    "RSW_RimMandrakeCerean": ["PsychicAbility_Enhanced"],
    "RSW_RimMandrakeAnzati": ["TotalHealing", "PerfectImmunity", "DiseaseFree", "Robust",
                              "WoundHealing_Fast", "ArchiteMetabolism", "Superclotting", "LowSleep"],
    "RSW_RimMandrakeFeeorin": ["TotalHealing", "DiseaseFree", "Robust", "MeleeDamage_Strong"],
    "RSW_RimMandrakeKelDor": ["PsychicAbility_Enhanced", "Turn_Gene_LatentPsychic", "RSW_lifespan_double"],
    "RSW_RimMandrakeGand": ["PsychicAbility_Enhanced", "Pain_Reduced"],
    "RSW_RimMandrakeChagrian": ["WoundHealing_Fast", "ToxResist_Partial"],
    "RSW_RimMandrakeNautolan": ["WoundHealing_Fast"],
    "RSW_RimMandrakeFalleen": ["MeleeDamage_Strong", "Pain_Reduced", "Outland_ThickSkin"],
    "RSW_RimMandrakeWeequay": ["Pain_Reduced", "ToxicEnvironmentResistance_Total"],
    "RSW_RimMandrakeAqualish": ["Pain_Reduced"],
    "RSW_RimMandrakeKlatoonian": ["Robust"],
    "RSW_RimMandrakeEwok": ["Robust"],
    "RSW_RimMandrakeNikto": ["ToxicEnvironmentResistance_Total"],
    "RSW_RimMandrakeKubaz": ["ToxicEnvironmentResistance_Partial"],
    # XENOTYPE_CANON_CORRECTION_1, owner by card 2026-10-18
    "RSW_RimMandrakeNelvaanian": ["AptitudePoor_Intellectual"],   # slow-witted removed
    "RSW_RimMandrakeTaung": ["Outland_AcceleratedAgeing"],       # sourced lifespan 85 y
    "RSW_RimMandrakeUgnaught": ["RSW_lifespan_double"],          # replaced by quad below
    # XENOTYPE_CANON_CORRECTION_1 patterns 8 and 4, 2026-10-21 (non-cosmetic, ruling 2026-09-15)
    "RSW_RimMandrakeRakata": ["PsychicAbility_Enhanced", "Turn_Gene_LatentPsychic",
                              "Turn_Gene_FastNeuralHeat"],       # post-plague Rakata are Force-blind
    "RSW_RimMandrakeOrtolan": ["Hands_Pig"],                     # canon: dexterous articulated digits
    # SPECIES_TRAITS_OVER_APTITUDES_1 (owner 2026-09-20: the species gene REPLACES the aptitude that was its
    # surrogate). Each removal is paired with its replacement in OWNER_GENE_ADDITIONS below.
    "RSW_RimMandrakeGeonosianVariants": ["AptitudeTerrible_Social"],  # -> RSW_HiveMinded
    "RSW_RimMandrakeBothan": ["AptitudeStrong_Social"],               # -> RSW_WrenduiFur
    "RSW_RimMandrakeAbednedo": ["AptitudeStrong_Construction"],       # -> RSW_TunnelBorn
}

# Genes ADDED to the shipped list (after removals), same ruling: "sourced figure wins".
# Ugnaught canon is 200+ years / "centuries"; double is 160 on a baseline of 80, quad is 320.
OWNER_GENE_ADDITIONS = {
    "RSW_RimMandrakeUgnaught": ["RSW_lifespan_quad"],
    "RSW_RimMandrakeTusken": ["RSW_Tusken_Masked"],             # the mask and wraps ARE its head and body (Defs/GeneDefs/RSW_TuskenMasked.xml)
    "RSW_RimMandrakeDevaronian": ["PsychicAbility_Enhanced"],    # Force-sensitivity "higher frequency"
    # XENOTYPE_CANON_CORRECTION_1 Pattern 4, 2026-10-29: signature traits that had no gene.
    # Genes hand-authored in Defs/GeneDefs/RSW_SpeciesSignature.xml (never rewritten here).
    "RSW_RimMandrakeKaminoan": ["RSW_UltravioletVision"],        # canon infobox: ultraviolet vision
    "RSW_RimMandrakeKelDor": ["RSW_AntioxRespiration",            # canon: oxygen poisonous, antiox mask
                              "VacuumResistance_Partial"],       # canon: hide survives vacuum "for a time"
    "RSW_RimMandrakeDefel": ["RSW_LightAbsorbingFur"],           # canon infobox: absorbs visible light
    # SPECIES_TRAITS_OVER_APTITUDES_1: situational species genes, hand-authored in
    # Defs/GeneDefs/RSW_SpeciesCharacter.xml, C# conditions in Source/RSW_SpeciesConditions.cs.
    "RSW_RimMandrakeGeonosianVariants": ["RSW_HiveMinded"],      # hive: better among kin, worse cut off
    "RSW_RimMandrakeBothan": ["RSW_WrenduiFur"],                 # Legends: fur shows mood
    "RSW_RimMandrakeAbednedo": ["RSW_TunnelBorn"],               # underground-builder ancestry, "a light nod"
}

# Description sentences appended to the shipped description (owner 2026-10-18: Gand and
# Chadra-Fan keep small bodies and halved lifespans, the description names the borrow).
OWNER_DESCRIPTION_APPEND = {
    "RSW_RimMandrakeGand": " Canon gives the Gand no height or lifespan; the small frame is borrowed"
        " from the Defel, another stocky species documented as short, and the shortened"
        " lifespan is a game choice with no canon figure.",
    "RSW_RimMandrakeChadraFan": " Canon gives the Chadra-Fan a height of one meter but no lifespan; the"
        " small frame follows the Jawa and Ewok, both documented at one meter and 30 kilograms,"
        " and the shortened lifespan is a game choice with no canon figure.",
}

# 24c7115622 (XENOTYPE_NONCOSMETIC_FIXES_1): the donors wired these species to ANOTHER
# species' namer; no right one exists, so they take default names. verify() does not
# count them as having lost a name.
NAMER_DROPPED = {
    "RSW_RimMandrakeIthorian": "RSW_KoTOR_NamerSullustan",
    "RSW_RimMandrakeMonCalamari": "RSW_KoTOR_NamerQuarren",
    "RSW_RimMandrakeUgnaught": "RSW_KoTOR_NamerDevaronian",
    "RSW_RimMandrakeKelDor": "RSW_KoTOR_NamerDuros",
    "RSW_RimMandrakeKaleesh": "RSW_KoTOR_NamerNagai",
}

# XENOTYPE_CANON_CORRECTION_1, 2026-10-26: species name-makers authored from the named
# individuals of each Wookieepedia species category, hand-written in
# Defs/RulePackDefs/RSW_CanonSpeciesNamers.xml (this script never rewrites that file).
# Taung's category holds only epithets ("Mandalore the Ultimate"), so its namer is INVENTED,
# not canon: Defs/RulePackDefs/RSW_InventedSpeciesNamers.xml (TAUNG_NAMES_DESIGN_WITHOUT_CANON_POOL).
# Overrides whatever nameMaker the build carried (Massassi had the shared Sith one); SithZ
# (Zuguruk caste, no named canon individuals) takes the Sith namer its two sibling castes use.
OWNER_NAMERS = {
    "RSW_RimMandrakeIthorian": "RSW_NamerIthorian",
    "RSW_RimMandrakeMonCalamari": "RSW_NamerMonCalamari",
    "RSW_RimMandrakeUgnaught": "RSW_NamerUgnaught",
    "RSW_RimMandrakeKelDor": "RSW_NamerKelDor",
    "RSW_RimMandrakeKaleesh": "RSW_NamerKaleesh",
    "RSW_RimMandrakeIktotchi": "RSW_NamerIktotchi",
    "RSW_RimMandrakeSithMassassi": "RSW_NamerMassassi",
    "RSW_RimMandrakeSithZ": "RSW_NamerPersonPureblood",
    "RSW_RimMandrakeAbednedo": "RSW_NamerAbednedo",
    "RSW_RimMandrakeAnzati": "RSW_NamerAnzati",
    "RSW_RimMandrakeCerean": "RSW_NamerCerean",
    "RSW_RimMandrakeChagrian": "RSW_NamerChagrian",
    "RSW_RimMandrakeDefel": "RSW_NamerDefel",
    "RSW_RimMandrakeGeonosianVariants": "RSW_NamerGeonosian",
    "RSW_RimMandrakeGungan": "RSW_NamerGungan",
    "RSW_RimMandrakeHerglic": "RSW_NamerHerglic",
    "RSW_RimMandrakeKaminoan": "RSW_NamerKaminoan",
    "RSW_RimMandrakeMuun": "RSW_NamerMuun",
    "RSW_RimMandrakeOrtolan": "RSW_NamerOrtolan",
    "RSW_RimMandrakePyke": "RSW_NamerPyke",
    "RSW_RimMandrakeRakata": "RSW_NamerRakata",
    "RSW_RimMandrakeSelkath": "RSW_NamerSelkath",
    "RSW_RimMandrakeTogorian": "RSW_NamerTogorian",
    "RSW_RimMandrakeTaung": "RSW_NamerTaungInvented",
}

# Species with a painted head of their own (art/species_heads_own.py): the genes whose part the head paints stay off.
for _x, (_drops, _adds) in species_heads_own.gene_changes().items():
    OWNER_GENE_REMOVALS.setdefault(_x, []).extend(_drops)
    OWNER_GENE_ADDITIONS.setdefault(_x, []).extend(_adds)

_SHIPPED_GENES = {}


def apply_owner_tables(els):
    """The OWNER_* tables, applied to every XenotypeDef about to be written - built,
    carried from the shipped file, or an orphan from ORPHAN_XENOTYPES alike.
    Idempotent: re-applying to an already-ruled list changes nothing. Before
    2026-10-18 they were applied to the shipped gene lists only, so the Anzati
    orphan regrew the eight genes the owner removed on 2026-10-09."""
    for e in els:
        dn = e.findtext("defName")
        gl = e.find("genes")
        if gl is not None:
            for li in list(gl):
                if li.text in OWNER_GENE_REMOVALS.get(dn, ()):
                    gl.remove(li)
            have = {li.text for li in gl}
            for g in OWNER_GENE_ADDITIONS.get(dn, ()):
                if g not in have:
                    ET.SubElement(gl, "li").text = g
        nm = e.find("nameMaker")
        if nm is not None and nm.text == NAMER_DROPPED.get(dn):
            e.remove(nm)
            nm = None
        want = OWNER_NAMERS.get(dn)
        if want and (nm is None or nm.text != want):
            if nm is None:
                nm = ET.Element("nameMaker")
                at = e.find("genes")
                kids = list(e)
                e.insert(kids.index(at) if at is not None else len(kids), nm)
            nm.text = want
        t = OWNER_DESCRIPTION_APPEND.get(dn)
        d = e.find("description")
        if t and d is not None and t not in (d.text or ""):
            d.text = (d.text or "").rstrip() + t


def _shipped_kind_count():
    p = os.path.join(OUT, "Defs/PawnKindDefs/RimMandrakePawnKinds.xml")
    if not os.path.exists(p):
        return 0
    try:
        return len(ET.parse(p).getroot().findall("PawnKindDef"))
    except ET.ParseError:
        return 0


def _shipped_meta():
    """The per-species metadata the mod on disk ships, keyed by our defName.

    Same rule as `_shipped_gene_lists`, same reason: what is live and playtested
    wins over what today's donor resolution happens to produce. `description`,
    `iconPath`, `label`, `inheritable`, `canGenerateAsCombatant`,
    `combatPowerFactor` and the nameMaker fields all differed on a rebuild - in
    BOTH directions - because the donor a species resolves to now is not the one
    it was built from in August.
    """
    p = os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml")
    root = _parse_shipped(p)
    if root is None:
        return {}
    out = {}
    for xd in root.findall("XenotypeDef"):
        dn = xd.findtext("defName")
        if not dn:
            continue
        out[dn] = {c.tag: (c.text or "") for c in xd if c.tag != "genes"}
    return out


_SHIPPED_META = {}




def write_xenotypes(built, defmap, x, tbl):
    global _SHIPPED_GENES, _SHIPPED_META
    # Read the catalogue we currently ship BEFORE overwriting it. This IS the
    # never-subtract rule; without it the write below is the lossy one.
    # ⚠️ IT RATCHETS: this reads the file the last run WROTE, so one bad run
    # becomes the new floor. Test a change with --check, or with RACES_GEN_OUT
    # pointed at a copy, never by regenerating into the repo.
    _SHIPPED_GENES = _shipped_gene_lists()
    _SHIPPED_META = _shipped_meta()
    els = []
    unnamed = []

    def from_shipped(dn):
        e = ET.Element("XenotypeDef")
        for _t, _v in _SHIPPED_META[dn].items():
            ET.SubElement(e, _t).text = _v
        gl = ET.SubElement(e, "genes")
        for gn in _SHIPPED_GENES.get(dn, []):
            ET.SubElement(gl, "li").text = gn
        return e
    for b in built:
        f = b["f"]
        e = ET.Element("XenotypeDef")
        _dn = clean_name(b["species"])
        _meta = _SHIPPED_META.get(_dn)
        if _meta:
            # ⭐ SHIPPED METADATA WINS, exactly as the gene list does. Rebuilt values
            # differed in BOTH directions on 2026-08-23 - blanked descriptions and
            # icons where the dump lacked the donor, and changed labels and
            # combatPowerFactors where it had a different one. What is live and
            # playtested is the answer; a regeneration is not the place to relitigate
            # 69 species' identities.
            els.append(from_shipped(_dn))
            continue
        ET.SubElement(e, "defName").text = _dn
        ET.SubElement(e, "label").text = f.get("label") or b["species"]
        ET.SubElement(e, "description").text = f.get("description") or ""
        icon = f.get("iconPath") or ""
        ET.SubElement(e, "iconPath").text = icon
        ET.SubElement(e, "inheritable").text = \
            "true" if f.get("inheritable") else "false"
        ET.SubElement(e, "canGenerateAsCombatant").text = \
            "true" if f.get("canGenerateAsCombatant") else "false"
        # 0 keeps them out of the random-wanderer pool; our factions name the
        # species they field, which is the point of owning them.
        ET.SubElement(e, "factionlessGenerationWeight").text = "0"
        cpf = f.get("combatPowerFactor")
        if cpf and cpf != 1:
            ET.SubElement(e, "combatPowerFactor").text = str(cpf)
        nm, nmf, chance = namemaker_for(b, x, tbl, defmap)
        if nm:
            ET.SubElement(e, "nameMaker").text = nm
            if nmf:
                ET.SubElement(e, "nameMakerFemale").text = nmf
            if chance is not None and chance != 1:
                ET.SubElement(e, "chanceToUseNameMaker").text = str(chance)
        else:
            unnamed.append(b["species"])
        gl = ET.SubElement(e, "genes")
        # map first, then union with what we already ship — see _shipped_gene_lists.
        mapped = [defmap.get(gn, JAWA_GENES.get(gn, gn)) for gn in b["genes"]]
        keep = _SHIPPED_GENES.get(clean_name(b["species"]))
        if keep:
            # ⭐ THE SHIPPED LIST WINS OUTRIGHT. Not a union - measured 2026-08-23,
            # unioning ADDED 435 genes across the 69 species, because today's donor
            # resolution differs from August's. Nothing was lost, but a species
            # quietly gaining Aggression_Aggressive, a second skin colour or a
            # second head-forcer is an untested appearance and balance change to
            # every pawn in the mod - and it would arrive disguised as a no-op
            # regeneration. The shipped lists are the curated, playtested state.
            # ⇒ The generator preserves them verbatim and proposes nothing.
            # A genuinely new gene for a species is a deliberate edit, made here.
            names = list(keep)
        else:
            names = mapped
        for gn in names:
            ET.SubElement(gl, "li").text = gn
        els.append(e)
    # 🔑 The six species no donor defines. They are parsed from their verbatim XML
    # and merged into the SAME sorted order the rest come out in, so the file reads
    # as one catalogue rather than 63 plus an appendix. See ORPHAN_XENOTYPES for why
    # they cannot simply be built like the others.
    # ⛔ This is the step whose absence made the guard pass on a 63-species output.
    # Shipped wins for them too: the table is the floor for a from-scratch build, and
    # the shipped file carries every later ruling (SithZ's label, 24c7115622).
    for _name, _xml in ORPHAN_XENOTYPES.items():
        _o = ET.fromstring(_xml)
        _odn = _o.findtext("defName")
        els.append(from_shipped(_odn) if _odn in _SHIPPED_META else _o)
    els.sort(key=lambda el: el.findtext("defName") or "")
    apply_owner_tables(els)
    # ⭐ THE GENE GUARD, against what is ACTUALLY ABOUT TO BE WRITTEN.
    # The never-subtract union should make loss impossible; this proves it rather
    # than assuming it. If it ever fires, the union broke - do not raise the
    # threshold to get a build out.
    _have_g = sum(len(e.find("genes").findall("li"))
                  for e in els if e.find("genes") is not None)
    _want_g = _shipped_gene_count()
    if _want_g and _have_g < _want_g:
        raise SystemExit(
            "REFUSING TO WRITE (nothing has been written): %d gene entries about "
            "to be written against the %d the mod ships - %d would be LOST.\n"
            "Shipped lists win outright, so this means a shipped species was NOT "
            "matched by name: check clean_name / SPECIES_DEFNAME / the prefixes "
            "first (2026-10-18: a stale prefix lost 331). Do NOT lower this number."
            % (_have_g, _want_g, _want_g - _have_g))

    write_xml(os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml"),
              header("RimMandrakeXenotypes.xml",
                     "One XenotypeDef per species. Gene lists are inherited from "
                     "the best\navailable donor so a pawn looks exactly as it did "
                     "before; every gene that\ncame from a departing mod has been "
                     "rewritten to our copy of it.\n\nnameMaker points at our copy "
                     "of the donor RulePackDef, whose word lists\nship under "
                     "Languages/English/Strings."),
              els)
    return unnamed


def write_rescued_kinds(kinds, tbl, built, texidx):
    """The Outer Rim - Galactic Diversity pawn kinds our FactionDefs field.

    Copied rather than depended on because Galactic Diversity is one of the
    three mods this whole exercise switches off. Their `xenotypeChances` keys
    are repointed at our species; the two abstract parents travel with them."""
    orname = {}
    for b in built:
        for cand in tbl.get(b["species"], ()):
            if cand:
                orname[cand] = clean_name(b["species"])
    # 🔴 THE ORPHANS BELONG IN THIS MAP TOO, and leaving them out was a HARD STOP.
    # `built` excludes the six species no donor can rebuild, but they ARE in our
    # output (ORPHAN_XENOTYPES) — so a rescued pawn kind pointing at, say,
    # OuterRim_Herglic had nothing to repoint to and line ~1065 raised SystemExit.
    # ⚠️ That exit is BEFORE copy_textures, so the whole texture pass never ran, and
    # THAT is why the 42 genes this generator adds had no art and failed validation
    # with 64 errors. The missing art was never the bug; an early exit was.
    for _sp in ORPHAN_XENOTYPES:
        for cand in tbl.get(_sp, ()):
            if cand and cand not in orname:
                orname[cand] = clean_name(_sp)
        orname.setdefault("OuterRim_" + _sp, clean_name(_sp))
    els, missing = [], []
    for name, new in sorted(RESCUE_KIND_PARENTS.items()):
        if "@" + name not in kinds:
            missing.append(name)
            continue
        c = ET.fromstring(ET.tostring(kinds["@" + name][1]))
        c.set("Name", new)
        c.set("Abstract", "True")
        els.append(c)
    for dn in RESCUE_KINDS:
        if dn not in kinds:
            missing.append(dn)
            continue
        c = ET.fromstring(ET.tostring(kinds[dn][1]))
        c.find("defName").text = DEF_PREFIX + dn.split("_", 1)[1]
        pn = c.get("ParentName")
        if pn in RESCUE_KIND_PARENTS:
            c.set("ParentName", RESCUE_KIND_PARENTS[pn])
        # DICTIONARY-KEYED by defName: the xenotype is the ELEMENT NAME.
        for chances in c.iter("xenotypeChances"):
            for k in chances:
                if k.tag in RESCUE_XENOTYPE_OVERRIDE:
                    k.tag = RESCUE_XENOTYPE_OVERRIDE[k.tag]
                elif k.tag in orname:
                    k.tag = orname[k.tag]
                elif k.tag.startswith("OuterRim_"):
                    missing.append("%s -> xenotype %s" % (dn, k.tag))
        els.append(c)
    if missing:
        raise SystemExit("rescued pawn kinds unresolved: %s" % missing)
    # ⛔ HAND-OWNED, like RimMandrakePawnKinds.xml, and for a reason write_xml cannot
    # catch. Its never-subtract rule works at DEF level: it carries whole defs a run
    # did not rebuild. This file's curation is at FIELD level — the Jawa robes and
    # hoods (e479d8ae) and the faction colours (9bb5a5bb) sit INSIDE defs the run DOES
    # rebuild, so regenerating keeps all 16 defNames and quietly strips the equipment.
    # MEASURED 2026-08-23: 16 -> 16 defs, 0 lost, and apparelRequired, apparelTags and
    # apparelColor gone from the Jawa kinds. "Nothing lost" at the def level is not
    # "nothing lost".
    # 🔑 Delete the file to force a fresh build.
    _rk = os.path.join(OUT, "Defs/PawnKindDefs/SW_RescuedKinds.xml")
    if os.path.exists(_rk):
        print("  RescuedKinds: preserved (hand-owned equipment the generator cannot "
              "derive). Delete the file to rebuild from scratch.", file=sys.stderr)
        return
    write_xml(_rk,
              header("SW_RescuedKinds.xml",
                     "Outer Rim Galactic Diversity's own species pawn kinds, "
                     "copied and renamed\nbecause our FactionDefs field them "
                     "directly and that mod is switched off.\nBoth abstract "
                     "parents travel with them: a ParentName that resolves to\n"
                     "nothing discards the child silently."),
              els)
    return els


def write_pawnkinds(built):
    els = []
    for b in built:
        dn = clean_name(b["species"])
        e = ET.Element("PawnKindDef", ParentName="BasePlayerPawnKind")
        ET.SubElement(e, "defName").text = dn + "_Kind"
        ET.SubElement(e, "label").text = b["f"].get("label") or b["species"]
        ET.SubElement(e, "defaultFactionDef").text = "PlayerColony"
        at = ET.SubElement(e, "apparelTags")
        ET.SubElement(at, "li").text = "IndustrialBasic"
        ET.SubElement(e, "apparelMoney").text = "350~600"
        # `BasePlayerPawnKind` does not supply this, and without it every one of
        # these kinds throws `initial resistance range is undefined for humanlike
        # pawn kind` at load -- 69 lines, three quarters of the stack's config
        # errors. It is also what a prisoner's recruitment resistance rolls from,
        # so leaving it unset breaks the capture path, not just the log.
        # `10~20` is vanilla's humanlike value. It is not a balance knob; do not
        # retune it here.
        ET.SubElement(e, "initialResistanceRange").text = "10~20"
        xs = ET.SubElement(e, "xenotypeSet")
        xc = ET.SubElement(xs, "xenotypeChances")
        # DICTIONARY-KEYED by defName. An <li> here silently discards the def.
        ET.SubElement(xc, dn).text = "1.0"
        els.append(e)
    # ⛔ THIS FILE IS HAND-OWNED AND THE GENERATOR MUST NOT REWRITE IT.
    # It carries three days of edits this generator cannot derive - robes and hoods
    # (e479d8ae), faction colours across 31 kinds (9bb5a5bb), and
    # initialResistanceRange on all 69 (this morning). A rebuild produces 63 kinds,
    # so running it DELETES SIX and silently reverts the rest; that happened on
    # 2026-08-23 and was recovered from git.
    # 🔑 The generator still OWNS the file - it creates it if it is missing - it just
    # does not overwrite a curated one. Delete the file to force a fresh build.
    _pk = os.path.join(OUT, "Defs/PawnKindDefs/RimMandrakePawnKinds.xml")
    if os.path.exists(_pk):
        print("  PawnKinds: preserved (hand-owned, %d kinds). Delete the file to "
              "rebuild from scratch." % _shipped_kind_count(), file=sys.stderr)
        return
    write_xml(_pk,
              header("RimMandrakePawnKinds.xml",
                     "One colonist-grade kind per species. A XenotypeDef cannot be "
                     "spawned on\nits own -- pawn generation takes a PawnKindDef -- "
                     "so without these the\nspecies cannot be verified in game."),
              els)


# ---------------------------------------------------------------- main


def _shipped_gene_lists():
    """Every gene list the mod ON DISK currently ships, keyed by our defName.

    ⭐ OWNER'S RULING 2026-08-23: **the generator may ADD, it may never SUBTRACT.**

    Measured that day: a clean rebuild came back 356 gene entries lighter than the
    catalogue on disk — 1073 against 1429 — dropping whole families (`Outland_*`
    skins, `Outland_EggLayer`, `Outland_ThickSkin`, `Outland_DeceleratedPregnancy`).
    ⇒ Not stale references. `neronix17.outland.genetics` is ACTIVE and every one of
    those genes resolves in the live def set. The rebuild was discarding valid
    appearance, because the donor a species resolves to today is not the donor it
    was built from in August.

    🔑 So our own previous output becomes the DONOR OF LAST RESORT. A gene this mod
    already ships, which still resolves, is kept — in the order it already has, so
    the file barely moves — and anything the current donors newly offer is appended.
    A pawn can gain an attribute from a regeneration; it can never silently lose its
    face.

    ⚠️ These names are ALREADY REWRITTEN to our copies (`defmap` was applied when
    they were written), so this must be unioned at WRITE time, after mapping — never
    into `pick_species`'s pre-map list, where every name would miss.
    """
    p = os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml")
    root = _parse_shipped(p)
    if root is None:
        return {}
    out = {}
    for xd in root.findall("XenotypeDef"):
        dn = xd.findtext("defName")
        gl = xd.find("genes")
        if dn and gl is not None:
            out[dn] = [li.text for li in gl.findall("li") if li.text]
    return out


def _shipped_species_count():
    """How many species the mod on disk currently ships. 0 if it is absent."""
    p = os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml")
    root = _parse_shipped(p)
    return 0 if root is None else len(root.findall("XenotypeDef"))


def _shipped_gene_count():
    """How many GENE entries the shipped xenotypes carry, in total.

    🔴 A COUNT OF SPECIES IS NOT A ROSTER, and this is the proof. On 2026-08-23 the
    species guard was satisfied — 69 in, 69 out — and the regeneration was STILL
    lossy: the shipped catalogue carries **1429** gene entries and the rebuild
    produced **1073**. 356 genes gone, whole families with them (every `Outland_*`
    skin, `Outland_EggLayer`, `Outland_DeceleratedPregnancy`, `Outland_ThickSkin`),
    because the donor a species resolves to today is not the donor it was built
    from in August.

    A species that survives with half its genes is exactly the silent loss the
    species guard exists to prevent, and counting species could never see it.
    """
    p = os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml")
    root = _parse_shipped(p)
    if root is None:
        return 0
    return sum(len(gl.findall("li"))
               for xd in root.findall("XenotypeDef")
               for gl in xd.findall("genes"))



# ============================================================================
# ORPHAN SPECIES — RACES_GENERATOR_DIVERGED_1, reconciled 2026-08-23
# ============================================================================
#
# 🔴 SIX SPECIES THIS GENERATOR CANNOT REBUILD, AND THE REFUSAL IT CAUSED.
#
# `_guard_species_regression` has refused every regeneration since 2026-08-15
# with "would ship 63 species, but the mod on disk has 69". Its stated cause —
# "the dump was captured with the donors switched off, so their xenotypes are
# absent" — is WRONG, and was repeated into two items and a commit before it
# was checked. MEASURED 2026-08-23: all three captures contain the guy762
# donor xenotypes and all report 578 mods. Re-taking the dump never would have
# lifted it.
#
# The real cause: **no donor defines these six at all.** They exist ONLY in
# RimMandrakeXenotypes.xml — the generator's own output. Searched all 97 donor
# XenotypeDefs on disk: zero hits, and zero near-matches for four of them.
# Anzati, Muun, Ortolan and Togorian have no source anywhere; Herglic's donor
# "carries no genes"; Miraluka was dropped by owner ruling and is correctly
# absent from disk.
#
#     63 built + these 6 = 69 = what the mod ships. The arithmetic closes.
#
# 🔑 THIS IS THE FROZEN-ARTIFACT FAILURE, exactly: a generated file quietly
# accumulated entries its generator can no longer derive, so regenerating would
# delete them for good and report success. The guard is what stopped that, and
# it was right every single time it fired. ⛔ DO NOT WEAKEN THE GUARD — it is
# satisfied here by making the six genuinely present, not by lowering the bar.
#
# Carried VERBATIM, gene lists and all, because there is nothing to derive them
# from.
#
# write_xenotypes EMITS them (shipped text first, this table only as the floor
# for a from-scratch build), and write_rescued_kinds maps their OuterRim_ names.
# Counting the table without emitting it was tried on 2026-08-23 and silently
# shipped a 63-species mod over the live 69 - a guard counts what is WRITTEN.
# Byte-identical regeneration is asserted by selftest_gen_races_mod.py.
# ============================================================================

ORPHAN_XENOTYPES = {
 'Anzati': """  <XenotypeDef>
    <defName>RSW_RimMandrakeAnzati</defName>
    <label>Anzati</label>
    <description>Anzati were a long-lived humanoid species that hailed from the Mid Rim Territories planet of Anzat. They were feared and hated as they fed on the life force of other sentient species.</description>
    <iconPath>UI/Icons/Xenotypes/Sanguophage</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <genes>
      <li>ArchiteMetabolism</li>
      <li>DiseaseFree</li>
      <li>PerfectImmunity</li>
      <li>TotalHealing</li>
      <li>RSW_Beard_chintendril</li>
      <li>Hemogenic</li>
      <li>HemogenDrain</li>
      <li>Bloodfeeder</li>
      <li>Coagulate</li>
      <li>Deathrest</li>
      <li>LongjumpLegs</li>
      <li>WoundHealing_Fast</li>
      <li>Superclotting</li>
      <li>PsychicAbility_Enhanced</li>
      <li>LowSleep</li>
      <li>Robust</li>
      <li>Body_Standard</li>
      <li>Hair_SnowWhite</li>
      <li>Hair_DarkReddish</li>
      <li>Hair_MidBlack</li>
      <li>Hair_DarkBlack</li>
      <li>RSW_Skin_MidGray</li>
      <li>Skin_LightGray</li>
      <li>DarkVision</li>
      <li>Hair_Grayless</li>
      <li>AptitudeStrong_Melee</li>
      <li>AptitudeStrong_Social</li>
      <li>AptitudeStrong_Intellectual</li>
    </genes>
  </XenotypeDef>""",
 'Herglic': """  <XenotypeDef>
    <defName>RSW_RimMandrakeHerglic</defName>
    <label>Herglic</label>
    <description>Herglics are a hulking species with black skin, a wide mouth and oily eyes. They are a rare sight in the galaxy and can hit like a wrecking ball. Their thick skin allows them to shake off most blunt attacks.</description>
    <iconPath>RimMandrakeSW/OR/OuterRim/XenotypeIcons/Xenotype_Herglic</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <genes>
      <li>MeleeDamage_Strong</li>
      <li>Hair_BaldOnly</li>
      <li>Beard_NoBeardOnly</li>
      <li>RSW_HerglicHead</li>
      <li>Body_Hulk</li>
      <li>Skin_InkBlack</li>
      <li>Skin_SlateGray</li>
      <li>Outland_ThickSkin</li>
      <li>Outland_BodyScale_Large</li>
      <li>AptitudeStrong_Melee</li>
      <li>AptitudePoor_Medicine</li>
      <li>AptitudePoor_Social</li>
      <li>AptitudePoor_Intellectual</li>
    </genes>
  </XenotypeDef>""",
 'Muun': """  <XenotypeDef>
    <defName>RSW_RimMandrakeMuun</defName>
    <label>Muun</label>
    <description>Tall thin humanoids known for running the InterGalactic Ganking Clan.</description>
    <iconPath>UI/Icons/Xenotypes/Genie</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <combatPowerFactor>0.800000011920929</combatPowerFactor>
    <genes>
      <li>RSW_Head_quarren</li>
      <li>RSW_Body_gaunt</li>
      <li>RSW_BodySizeGene_bigger</li>
      <li>Immunity_Weak</li>
      <li>WoundHealing_Slow</li>
      <li>Delicate</li>
      <li>Hair_BaldOnly</li>
      <li>Beard_NoBeardOnly</li>
      <li>Body_Thin</li>
      <li>Outland_Skin_Sandstone</li>
      <li>Outland_Skin_Granite</li>
      <li>ElongatedFingers</li>
      <li>AptitudePoor_Shooting</li>
      <li>AptitudePoor_Melee</li>
      <li>AptitudeRemarkable_Crafting</li>
      <li>AptitudeStrong_Medicine</li>
      <li>AptitudeRemarkable_Intellectual</li>
    </genes>
  </XenotypeDef>""",
 'Ortolan': """  <XenotypeDef>
    <defName>RSW_RimMandrakeOrtolan</defName>
    <label>Ortolan</label>
    <description>A sentient elephantine species of squad, blue-skinned bipeds with large, floppy ears.</description>
    <iconPath>UI/Icons/Xenotypes/Pigskin</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <genes>
      <li>RSW_Eyes_Big</li>
      <li>RSW_Head_kubaz</li>
      <li>Immunity_Strong</li>
      <li>MinTemp_LargeDecrease</li>
      <li>Hair_BaldOnly</li>
      <li>Beard_NoBeardOnly</li>
      <li>Body_Fat</li>
      <li>Body_Hulk</li>
      <li>Skin_Blue</li>
      <li>Outland_Skin_PaleAzure</li>
      <li>Ears_Floppy</li>
      <li>Hands_Pig</li>
      <li>StrongStomach</li>
      <li>RobustDigestion</li>
      <li>Learning_Slow</li>
      <li>Nearsighted</li>
      <li>AptitudePoor_Cooking</li>
    </genes>
  </XenotypeDef>""",
 'SithZ': """  <XenotypeDef>
    <defName>RSW_RimMandrakeSithZ</defName>
    <label>Sith Zuguruk (Red Sith)</label>
    <description>Zuguruk were the caste of engineers within the Sith species known for constructing burial mounds and starships.</description>
    <iconPath>RimMandrakeSW/OR/OuterRim/XenotypeIcons/Xenotype_Sith</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <genes>
      <li>RSW_FacialRidges_bumpy</li>
      <li>RSW_Beard_chintendril</li>
      <li>Aggression_Aggressive</li>
      <li>Hair_BaldOnly</li>
      <li>Beard_NoBeardOnly</li>
      <li>Head_Gaunt</li>
      <li>Body_Standard</li>
      <li>Outland_Skin_DeepOrange</li>
      <li>Skin_Orange</li>
      <li>Outland_Skin_Brown</li>
      <li>Outland_Skin_PaleBrown</li>
      <li>Outland_Eye_Yellow</li>
      <li>ElongatedFingers</li>
      <li>Outland_RidgedSkin</li>
      <li>Outland_FamiliarScent</li>
      <li>AptitudeStrong_Construction</li>
      <li>AptitudeStrong_Mining</li>
      <li>AptitudeStrong_Cooking</li>
      <li>AptitudePoor_Artistic</li>
      <li>AptitudePoor_Social</li>
    </genes>
  </XenotypeDef>""",
 'Togorian': """  <XenotypeDef>
    <defName>RSW_RimMandrakeTogorian</defName>
    <label>Togorian</label>
    <description>Togirian were a sentient species of large, feline beings with digitgrade feet.</description>
    <iconPath>RimMandrakeSW/OR/OuterRim/XenotypeIcons/Xenotype_Cathar</iconPath>
    <inheritable>true</inheritable>
    <canGenerateAsCombatant>true</canGenerateAsCombatant>
    <factionlessGenerationWeight>0</factionlessGenerationWeight>
    <genes>
      <li>RSW_Furskin_shortfur</li>
      <li>RSW_statgene_predator</li>
      <li>RSW_BodySizeGene_big</li>
      <li>Immunity_Strong</li>
      <li>NakedSpeed</li>
      <li>MaxTemp_SmallIncrease</li>
      <li>BS_Diet_Carnivore</li>
      <li>Aggression_Aggressive</li>
      <li>MeleeDamage_Strong</li>
      <li>Robust</li>
      <li>Pain_Reduced</li>
      <li>Hair_BaldOnly</li>
      <li>Beard_NoBeardOnly</li>
      <li>Body_Standard</li>
      <li>Body_Hulk</li>
      <li>Hair_LightOrange</li>
      <li>Hair_ReddishBrown</li>
      <li>Hair_MidBlack</li>
      <li>Hair_BrightRed</li>
      <li>Outland_HairColor_DarkOrange</li>
      <li>Ears_Cat</li>
      <li>Hair_Grayless</li>
      <li>AptitudePoor_Shooting</li>
      <li>AptitudePoor_Social</li>
      <li>AptitudePoor_Intellectual</li>
    </genes>
  </XenotypeDef>""",
}


def _guard_species_regression(built, skipped):
    """🔴 REFUSE to regenerate a SMALLER catalogue than the one we ship.

    Added 2026-08-15 after this nearly shipped silently. `pick_species` reads
    its species from the DUMP (`x`), and unlike `_gene_exists` it has no
    on-disk fallback. Once the three donors left the mod list their xenotypes
    left the dump with them, so the generator quietly built **57** species where
    the mod ships **69** — dropping Herglic, Defel, Ithorian, KelDor and eight
    others. Nothing failed; the output was simply twelve species smaller, and it
    would have been deployed over a live mod sitting in `ModsConfig.xml`.

    The old `KeyError: 'GS_Primitive'` crash was accidentally the only thing
    preventing that. Fixing the crash removed the accident, so the protection
    has to be deliberate. This guard is that protection — do not weaken it to
    'just get a build out'.

    ⚠️ THE TWO SENTENCES THAT USED TO END THIS DOCSTRING WERE BOTH WRONG, and
    they were quoted into two queue items and a commit before anyone checked.
    They said the repair was a disk fallback for `pick_species`, and that until
    then a regenerate needed a dump taken with the donors ACTIVE.

      * `pick_species` HAS had that fallback since 2026-08-19 — it reads the
        donors' XML on disk and says so in its own docstring.
      * The dump was never the problem. MEASURED 2026-08-23: all three captures
        contain the guy762 donor xenotypes and all report 578 mods. Re-taking it
        would never have lifted this.

    🔑 THE ACTUAL CAUSE: six species have NO DONOR AT ALL. Anzati, Muun, Ortolan
    and Togorian appear in none of the 97 donor XenotypeDefs on disk, with no
    near-matches; Herglic's donor carries no genes. They exist ONLY in this
    generator's own output. 63 built + 6 = 69 = what the mod ships.

    ⇒ This is the frozen-artifact failure: a generated file quietly accumulated
    entries its generator cannot derive. The fix is to CARRY them (see
    ORPHAN_XENOTYPES) and EMIT them — not to relax this guard. Making the guard
    count the table without emitting it was tried on 2026-08-23 and deleted six
    species and six pawn kinds from the live mod. Reverted from git."""
    # ⚠️ The +len(ORPHAN_XENOTYPES) is legitimate ONLY because write_xenotypes now
    # actually emits them, and it was NOT on 2026-08-23: the table existed, the
    # guard counted it, nothing wrote it, and the generator deleted 6 species and
    # 6 pawn kinds from the live mod while reporting success. Caught by diffing,
    # reverted from git.
    # 🔑 THE RULE THAT COST: a guard must count what was WRITTEN, never what is
    # merely on hand to write. If you ever split these two again, delete this term.
    have, want = len(built) + len(ORPHAN_XENOTYPES), _shipped_species_count()

    # ⭐ THE GENE GUARD. Added 2026-08-23 after the species guard passed on a
    # rebuild that was still 356 genes lighter. Checked FIRST because it is the
    # one that catches the subtler loss, and a message about species would send
    # the reader down the wrong path entirely.
    # 🔑 The GENE loss check does NOT live here. It cannot: this runs before the
    # defmap exists, so it could only count the rebuild, and the rebuild alone is
    # legitimately smaller than the union the writer now emits. Counting it here
    # would refuse forever while nothing was being lost.
    # ⇒ It lives in write_xenotypes, against the elements about to be written.
    # A guard must count what gets WRITTEN — that is the whole lesson of the
    # 2026-08-23 near-miss, and putting this one in the wrong place would repeat it.

    if want and have < want:
        lost = "\n  ".join("%-14s %s" % (s, why) for s, why in skipped)
        raise SystemExit(
            "REFUSING TO WRITE: would ship %d species, but the mod on disk has "
            "%d.\n"
            "Regenerating now would DELETE %d species from a mod that is live "
            "in ModsConfig.xml. Nothing has been written.\n"
            "A shipped species no donor defines belongs in ORPHAN_XENOTYPES; one "
            "the donors define under another name needs a SPECIES_DEFNAME entry.\n"
            "Skipped:\n  %s"
            % (have, want, want - have, lost))


def main():
    dry = "--no-textures" in sys.argv
    x, g = load_dump()
    defs, absts, kinds = index_donors()
    texidx = index_textures()
    stridx = index_strings()
    print("donor defs indexed %d, abstracts %d, kinds %d, textures %d/%d, "
          "word lists %d/%d"
          % (len(defs), len(absts), len(kinds),
             len(texidx["SWX"]), len(texidx["OR"]),
             len(stridx["SWX"]), len(stridx["OR"])), file=sys.stderr)

    built, skipped = pick_species(x, g, defs)
    _guard_species_regression(built, skipped)
    # 🔴 `defs` IS NOT OPTIONAL HERE. species_table grew a read-the-donors'-XML
    # fallback on 2026-08-19 precisely so a dump captured with the donors deduped
    # away could not shrink the roster - and pick_species was updated to pass it
    # while THESE TWO call sites were not. The function was fixed; its callers
    # were not. Measured 2026-08-23: without it the roster came back 6 species
    # short and _guard_species_regression refused to write, blocking every
    # regeneration since 2026-08-15 with a message naming the wrong cause.
    tbl = species_table(x, defs)
    used = sorted({n for b in built for n in b["genes"]})
    seeds = [n for n in used if _is_donor_gene(n, g, defs)]
    # Every donor RulePackDef, not only the ones a xenotype currently names.
    # Owner's ruling: start from theirs. `include` is followed by the closure,
    # so a namer that delegates to another namer brings it along.
    seeds += [n for n, (t, el) in defs.items() if el.tag == "RulePackDef"]
    # forcedHeadTypes are reached through the genes, but seed them explicitly so
    # a head type that only a dropped species used never enters the closure.
    keep, abstract = closure(seeds, defs, absts)

    defmap = rename_map(keep)
    absmap = rename_map(abstract, PREFIX)

    texhits, strhits = set(), set()
    bytype = {}
    for n in sorted(keep):
        tag, el = defs[n]
        c = ET.fromstring(ET.tostring(el))
        if defmap.get(n) in RULEPACK_CUT_KEYWORDS:
            cut_rules(c, RULEPACK_CUT_KEYWORDS[defmap[n]])
        c = rewrite(c, defmap, absmap, texidx, tag, texhits, stridx, strhits)
        bytype.setdefault(c.tag, []).append(c)
    for a in sorted(abstract):
        tag, el = absts[a]
        c = rewrite(ET.fromstring(ET.tostring(el)), defmap, absmap, texidx,
                    tag, texhits, stridx, strhits)
        c.set("Abstract", "True")
        bytype.setdefault(c.tag, []).append(c)

    ok = apply_overrides(bytype, texhits)

    FILEMAP = {"GeneDef": "Defs/GeneDefs/SW_Genes.xml",
               "RulePackDef": "Defs/RulePackDefs/SW_NameMakers.xml",
               "HeadTypeDef": "Defs/HeadTypeDefs/SW_HeadTypes.xml",
               "GeneCategoryDef": "Defs/Misc/SW_Categories.xml",
               "StyleItemCategoryDef": "Defs/Misc/SW_Categories.xml",
               "FurDef": "Defs/Misc/SW_Categories.xml"}
    groups = {}
    for t, els in bytype.items():
        groups.setdefault(FILEMAP.get(t, "Defs/Misc/SW_Support.xml"),
                          []).extend(els)
    counts = {}
    for rel, els in sorted(groups.items()):
        els.sort(key=lambda e: (e.tag, e.findtext("defName") or e.get("Name")))
        write_xml(os.path.join(OUT, rel),
                  header(os.path.basename(rel),
                         "Copied from Star Wars Xenotypes (guy762) and Outer Rim "
                         "Galactic\nDiversity (Neronix17) and renamed into our "
                         "namespace, so this mod stands\nwithout either of them "
                         "installed."),
                  els)
        counts[rel] = len(els)

    write_about(len(built))
    unnamed = write_xenotypes(built, defmap, x, tbl)
    write_pawnkinds(built)
    rescued = write_rescued_kinds(kinds, tbl, built, texidx)

    # xenotype icons live on the xenotype defs, which are ours, not copies --
    # rewrite them the same way.
    fix_xenotype_icons(texidx, texhits)
    # ⭐ Every refusal guard above has passed; only now does anything touch disk.
    for ap in _STAGED:         # our own parts and icons take the place of the donors' (art/species_parts.py, species_icons.py)
        if ap.endswith(".xml"):
            _STAGED[ap] = species_icons.point_all(species_parts.wire_text(_species_heads_redraw().plain_heads(_STAGED[ap])[0]))
    if "--check" in sys.argv:
        # Compare-only: report what WOULD change and write nothing (the selftest's mode).
        changed = [ap for ap, t in sorted(_STAGED.items())
                   if not os.path.exists(ap) or io.open(ap, encoding="utf-8").read() != t]
        print("== --check: %d staged file(s) differ from disk" % len(changed))
        for ap in changed:
            print("     %s" % os.path.relpath(ap, OUT))
        raise SystemExit(1 if changed else 0)
    wrote = commit_staged()
    print("== files written %d (of %d staged; the rest were already identical)"
          % (len(wrote), len(_STAGED)), file=sys.stderr)
    n_files = copy_textures(texhits, texidx, dry)
    n_str = copy_strings(strhits, stridx)

    print("\n== species built %d  skipped %d" % (len(built), len(skipped)))
    for s, why in skipped:
        print("     %-24s %s" % (s, why))
    print("== genes referenced %d, of which copied %d"
          % (len(used), sum(1 for e in bytype.get("GeneDef", []))))
    print("== defs emitted")
    for t in sorted(bytype):
        print("     %-26s %d" % (t, len(bytype[t])))
    print("== abstracts %d" % len(abstract))
    print("== files")
    for rel, n in sorted(counts.items()):
        print("     %-40s %d defs" % (rel, n))
    print("== texture paths rewritten %d -> %d png files%s"
          % (len(texhits), n_files, " (dry)" if dry else ""))
    print("== word lists %d -> %d txt files" % (len(strhits), n_str))
    print("== rescued Galactic Diversity pawn kinds %s"
          % (len(rescued) if rescued is not None else "preserved (hand-owned)"))
    print("== eye-glow override applied: %s" % ok)
    print("== species with no name maker %d%s"
          % (len(unnamed), (": " + ", ".join(unnamed)) if unnamed else ""))
    if not verify():
        raise SystemExit(1)


DEPARTING = {"guy762.starwarsxenotypes",
             "neronix17.outerrim.galacticdiversity",
             "btd.xenotyperemix.starwars"}
PROSE = {"label", "description", "labelShortAdj", "labelNoun", "labelPlural",
         "title", "jobString", "symbol", "customLabel",
         # a PatchOperation xpath names a def in a mod it EDITS. Every such
         # operation here is Conditional or FindMod guarded, so the mod leaving
         # makes it a no-op, not a dead reference.
         "xpath", "keyword"}
# Only the DEFS. A PatchOperation naming a donor def is guarded by
# PatchOperationConditional or PatchOperationFindMod and becomes a no-op when
# that mod leaves; a def is not.
PATCHES = [os.path.join(REPO, "src/RimUtinni/UtinniPatches/Defs"),
           os.path.join(REPO, "src/RimStarWars/StarWarsPatches/Defs")]  # JAWA_PATCHES_SPLIT_1: the old single Defs tree split by tier


_SCAN_PARSE_ERRORS = []


def scan_defs(root):
    """(defined names, referenced name -> definers). `@X` is a Name= attribute,
    which is a second and separate global namespace."""
    trees = []
    for dp, _, fs in os.walk(root):
        for f in fs:
            if f.endswith(".xml"):
                try:
                    trees.append((os.path.join(dp, f),
                                  ET.parse(os.path.join(dp, f)).getroot()))
                except ET.ParseError:
                    _SCAN_PARSE_ERRORS.append(os.path.join(dp, f))   # verify() fails on these: skipped = unchecked
    ours, refs, parents = set(), {}, set()
    for fp, r in trees:
        for el in r.iter():
            if not isinstance(el.tag, str):
                continue
            if el.findtext("defName"):
                ours.add(el.findtext("defName"))
            if el.get("Name"):
                ours.add("@" + el.get("Name"))
    for fp, r in trees:
        for el in r:
            if not isinstance(el.tag, str):
                continue
            who = el.findtext("defName") or el.get("Name") or \
                os.path.basename(fp)
            raw = rawtext_ids(el)
            for sub in [el] + list(el.iter()):
                if sub.get("ParentName"):
                    parents.add(sub.get("ParentName"))
                if sub.tag in PROSE or id(sub) in raw:
                    continue
                for t in ((sub.text or "").strip(), sub.tag):
                    if t and re.fullmatch(r"[A-Za-z0-9_.]+", t):
                        refs.setdefault(t, set()).add(who)
    return ours, refs, parents, trees


def _owner_index():
    """defName -> {packageId…}, over the WHOLE capture.

    ⭐ One indexed query where this used to `json.load` every `defs/*.json` in
    turn — 641 MB, and the only whole-graph load left in the repo. It is a pure
    projection of two columns, which is the shape the db is fast at; a loader
    that wants the RECORDS is better off with the JSON file, measured.

    🔴 It also drops the ORPHANS. `defs/` accumulates — nothing prunes it — so
    the directory walk ingested def types from captures on 2026-08-10…15 whose
    mods are long gone. Every dead defName in this index makes a reference to a
    REMOVED def look owned, and this function's whole job is finding references
    that will NOT resolve once the donors are off. Fail-toward-success, in the
    one function built to prevent exactly that.

    Falls back to the directory walk when the db or the skill is absent.
    """
    with dump_db(DUMP) as db:
        if db is not None:
            owner = {}
            for name, pkg in db.sql("SELECT def_name, package_id FROM defs"):
                owner.setdefault(name, set()).add((pkg or "").lower())
            return owner

    owner = {}
    for fn in os.listdir(DUMP + "/defs"):
        if not fn.endswith(".json"):
            continue
        try:
            d = json.load(io.open(DUMP + "/defs/" + fn, encoding="utf-8"))
        except ValueError:
            continue
        if not isinstance(d, dict) or "defs" not in d:
            continue
        for x in d["defs"]:
            owner.setdefault(x["defName"], set()).add(
                (x.get("packageId") or "").lower())
    return owner


def verify():
    """The acceptance test, and the only one that answers the question the mod
    exists for: with the three donors OFF, does everything still resolve?

    validate_patch.py does not answer it -- it checks against the CURRENT load
    set, where the donors are still installed and every stale reference still
    resolves. That is exactly the failure this mod is built to prevent, so it
    has to be checked against the surviving set instead."""
    del _SCAN_PARSE_ERRORS[:]
    owner = _owner_index()
    if not owner:
        # an empty ownership index makes `dead` empty by construction: the check would pass vacuously
        print("   ⚠️ the def dump names no owners at all - the instrument is blind; failing")
        return False

    ours, refs, parents, trees = scan_defs(OUT + "/Defs")
    files = [fp for fp, _ in trees]
    pours, prefs, pparents = set(), {}, set()
    for _patchroot in PATCHES:
        _o, _r, _p, _ = scan_defs(_patchroot)
        _root = os.path.basename(_patchroot)
        pours |= set(_o)
        for _t, _who in _r.items():
            # provenance carries the actual mod folder (UtinniPatches /
            # StarWarsPatches), not the retired Jawa_Patches name
            prefs.setdefault(_t, set()).update(_root + "/" + w for w in _who)
        pparents |= set(_p)
    known = ours | pours
    if _SCAN_PARSE_ERRORS:
        # an unparseable Defs file is skipped by the scans: its dead references would pass unseen
        print("   ⚠️ %d Defs file(s) do not parse and were NOT checked - failing: %s"
              % (len(_SCAN_PARSE_ERRORS), ", ".join(os.path.relpath(p, REPO) for p in _SCAN_PARSE_ERRORS[:5])))
        return False

    dead = {t: v for t, v in refs.items()
            if t not in ours and t in owner and owner[t] <= DEPARTING}
    pdead = {t: v for t, v in prefs.items()
             if t not in known and t in owner and owner[t] <= DEPARTING}
    dead.update(pdead)
    ext_parents = sorted(p for p in parents if "@" + p not in ours)
    # A ParentName names a Name= attribute, which never appears in the def dump
    # -- so the dump cannot say who owns one. The donors' own XML can. A patch
    # inheriting from a departing abstract logs one error and inherits nothing.
    _, dabs, dkinds = index_donors()
    donor_names = set(dabs) | {k[1:] for k in dkinds if k.startswith("@")}
    dead_parents = sorted(p for p in pparents
                          if "@" + p not in known and p in donor_names)

    have = set()
    for dp, _, fs in os.walk(OUT + "/Textures"):
        for f in fs:
            if f.lower().endswith(".png"):
                have.add(os.path.relpath(os.path.join(dp, f),
                                         OUT + "/Textures")
                         .replace("\\", "/")[:-4].lower())
    dangling = set()
    for fp in files:
        for p in re.findall(r">(%s/[^<]+)<" % TEXNS,
                            io.open(fp, encoding="utf-8").read()):
            lp = p.lower()
            if any(lp + s in have for s in SUFFIXES) or \
                    any(k.startswith(lp.rstrip("/") + "/") for k in have):
                continue
            dangling.add(p)

    # Rule_File word lists. A namer whose word list is absent produces a blank
    # name, which is not an error and is invisible until a pawn is generated.
    words = set()
    for dp, _, fs in os.walk(OUT + "/Languages"):
        for f in fs:
            if f.lower().endswith(".txt"):
                words.add(os.path.relpath(os.path.join(dp, f),
                                          OUT + "/Languages/English/Strings")
                          .replace("\\", "/")[:-4].lower())
    dangling_words = set()
    for fp in files:
        for p in re.findall(r"<path>(%s/[^<]+)</path>" % STRNS,
                            io.open(fp, encoding="utf-8").read()):
            if p.lower() not in words:
                dangling_words.add(p)

    # Every species the donors NAMED must still be named. Species the donors
    # never named fall through to vanilla name generation, exactly as they do
    # today with the donors installed; that is not a regression and not a fail.
    x, _ = load_dump()
    _dd, _, _ = index_donors()          # same reason as main(): see species_table
    # 🔴 The dump ALONE read "donors named 0" once the donors left it, and a check
    # whose expected set is empty passes vacuously. The donors' XML on disk is the
    # same fallback species_table and _gene_exists use (2026-10-18).
    expect = {clean_name(sp) for sp, cand in species_table(x, _dd).items()
              if sp not in DROP_SPECIES
              and any(c and ((c in x and x[c]["fields"].get("nameMaker"))
                             or (c in _dd and _dd[c][1].findtext("nameMaker")))
                      for c in cand)}
    if not expect:
        print("   ⚠️ species the donors named: 0 - the instrument is blind; failing")
        return False
    expect -= set(NAMER_DROPPED)
    xd = os.path.join(OUT, "Defs/XenotypeDefs")
    named, namers = set(), set()
    for f in sorted(os.listdir(xd)):
        if not f.endswith(".xml"):
            continue
        for el in ET.parse(os.path.join(xd, f)).getroot():
            if el.findtext("nameMaker"):
                named.add(el.findtext("defName"))
                namers.add(el.findtext("nameMaker"))
    lost = sorted(expect - named)
    bad_namers = sorted(n for n in namers if n not in ours)

    print("\n== VERIFY (donors switched OFF)")
    print("   defs defined here      %d + %d abstracts"
          % (len([o for o in ours if not o.startswith("@")]),
             len([o for o in ours if o.startswith("@")])))
    print("   references that die    %d" % len(dead))
    for t, v in sorted(dead.items()):
        print("        %-40s <- %s" % (t, sorted(v)[:3]))
    print("   dangling texture paths %d" % len(dangling))
    for p in sorted(dangling)[:10]:
        print("        %s" % p)
    print("   dangling word lists    %d" % len(dangling_words))
    for p in sorted(dangling_words)[:10]:
        print("        %s" % p)
    print("   species named          %d (donors named %d)"
          % (len(named), len(expect)))
    print("   species that lost a name %d %s" % (len(lost), ", ".join(lost)))
    print("   namers that do not resolve %d %s"
          % (len(bad_namers), ", ".join(bad_namers[:10])))
    print("   ParentName from a departing mod (inherits nothing) %d %s"
          % (len(dead_parents), ", ".join(dead_parents)))
    print("   ParentName from elsewhere (must be a mod we keep): %s"
          % ", ".join(ext_parents))
    return not (dead or dangling or dangling_words or lost or bad_namers
                or dead_parents)


def fix_xenotype_icons(texidx, texhits):
    p = os.path.join(OUT, "Defs/XenotypeDefs/RimMandrakeXenotypes.xml")
    t = read_current(p)

    def sub(m):
        path = m.group(1)
        tag = resolve_tex(path, texidx, "OR")
        if not tag:
            return m.group(0)
        texhits.add((tag, path))
        return "<iconPath>%s/%s/%s</iconPath>" % (TEXNS, tag, path)
    t = re.sub(r"<iconPath>([^<]+)</iconPath>", sub, t)
    stage(p, t)


if __name__ == "__main__":
    main()
