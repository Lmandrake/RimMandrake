"""Generate the armour retune: categories, ratings, penetration, and leather.

Derived from design/Jawa/worldbuilding/setting_physics.md. Runs entirely OFFLINE against
def_inventory, so it works while the live dump is disabled.

THE ENGINE, verified by decompiling Verse.ArmorUtility (do not re-derive):

    public const float MaxArmorRating = 2f;
    float eff = Mathf.Max(armorRating - armorPenetration, 0f);
    if (Rand.Value < eff * 0.5f)  damage = 0;              // deflect
    else if (Rand.Value < eff)  { damage /= 2; Sharp->Blunt; }

Three consequences the whole design rests on:
  * 2.0 IS IMMUNITY. RimWorld names the constant. Armour cannot be stretched
    like damage was; the top tier is "immune to ONE category", not a number.
  * AP subtracts from the rating, so HIGH AP DEFEATS IMMUNITY. A lightsaber with
    AP 0.7 would cut cortosis (2.0 -> 1.3 effective, 65% deflect). Hence
    lightsaber AP is ZERO: its 99 damage does the cutting, and the one armour
    meant to stop it still does.
  * Armour applies PER WORN LAYER and each rolls separately, so layers multiply.
    A single advanced layer near 0.8-0.9 meets the ~5-shot contract; 1.2+ would
    overshoot badly once anything is worn under it.

FOUR JOBS
  1. damage categories  - three defs point at the wrong armour stat
  2. armour ratings     - give powered / beskar / cortosis distinct identities
  3. armour penetration - the lever that was doing nothing
  4. leather            - 165 defs, all flat at 1.00, each able to carry the
                          character of the creature it came from
"""
import collections
import csv
import io
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
from def_inventory import build, D_CONFIG, D_WORKSHOP, D_LOCAL, D_DATA
from def_diff import iter_live_defs
from refresh import D_DUMP
from patch_provenance import guard
from retired_mods import is_retired

# PATCHDIR is where this mod's patches actually live and is NEVER redirected:
# self_supplied_tools_defnames() reads our own already-shipped subfolder
# patches off it. Pointing that read at an empty scratch directory (as --out
# does to OUTDIR, below) would silently make every self-supplied lightsaber
# look reachable again -- exactly the ARMOURY_PATCH_INNER_MISS_1 trap this
# guards against.
PATCHDIR = os.path.join(ROOT, "src", "RimStarWars", "Armoury", "Patches")
OUTDIR = PATCHDIR
# --out DIR sends the emit somewhere else. Without it this generator could
# only be checked by clobbering the very file you wanted to compare against,
# which is how its output silently diverged (ARMOURY_LEATHER_GEN_DESYNC_1).
if "--out" in sys.argv:
    _out_idx = sys.argv.index("--out") + 1
    if _out_idx >= len(sys.argv):
        sys.exit("REFUSING to run: --out requires a directory argument")
    OUTDIR = os.path.abspath(sys.argv[_out_idx])
ANIMALS = os.path.join(ROOT, "observed", "2026-08-13",
                       "inventory", "animals.csv")
NL = "\n"

_ADD_TOOLS_XPATH = re.compile(r'^/?Defs/ThingDef\[defName="([^"]+)"\]$')


def self_supplied_tools_defnames():
    """defNames whose <tools> is (re-)supplied by one of OUR OWN Armoury
    subfolder patches -- Absorbed_AdditionalMods, or any future sibling --
    rather than by the base def or an earlier-loading mod's own patches.

    Copied from gen_armoury_patch.py's function of the same name and purpose
    (ARMOURY_PATCH_INNER_MISS_1): this generator's own tool-AP work (section
    3, below) has the identical "injected" branch that trap already broke --
    aiming a PatchOperationConditional's <nomatch> Add at a concrete
    defName's tools/li[label=X], which does not exist until a LATER-loading
    subfolder patch adds the whole <tools Inherit="False"> node onto it.
    RimWorld applies one mod's own patch FILES in file-tree order, TOP-LEVEL
    FILES BEFORE SUBFOLDER FILES (ARMOURY_LIGHTSABER_FINDMOD_1); this
    generator's own output (Armour_Penetration.xml) is a top-level file, so a
    self-supplied defName is unreachable from it every load -- proven live,
    2026-09-07: `PatchOperationAdd(.../Force_Lightsaber_Custom.../tools/
    li[label="hilt"])` failed to find a node, because
    Absorbed_Kotorweapons_TheForceLightsabers_Patch_KotORLightsaberBalancing.xml
    (a subfolder file) is the one that creates that li, and it had not run
    yet.
    """
    out = set()
    if not os.path.isdir(PATCHDIR):
        return out
    for dirpath, _dirnames, filenames in os.walk(PATCHDIR):
        if os.path.abspath(dirpath) == os.path.abspath(PATCHDIR):
            continue          # top-level files -- run BEFORE subfolder files too
        for fn in filenames:
            if not fn.lower().endswith(".xml"):
                continue
            try:
                root = ET.parse(os.path.join(dirpath, fn)).getroot()
            except ET.ParseError:
                continue
            for li in root.iter("li"):
                if li.get("Class") not in ("PatchOperationAdd", "PatchOperationReplace"):
                    continue
                m = _ADD_TOOLS_XPATH.match((li.findtext("xpath") or "").strip())
                if not m:
                    continue
                val = li.find("value")
                if val is not None and val.find("tools") is not None:
                    out.add(m.group(1))
    return out


SELF_SUPPLIED_TOOLS = self_supplied_tools_defnames()
if SELF_SUPPLIED_TOOLS:
    print("self-supplied tools (our own subfolder patch adds them AFTER our "
          "top-level file runs -- skipped): %d defName(s)"
          % len(SELF_SUPPLIED_TOOLS))

# Same list gen_armoury_patch.py uses to keep ion/stun/sonic etc. UNCHANGED
# (the verb is the weapon, see this file's header). Without it a bare "slug"
# substring matches IonWeaponry's IW_Bullet_IonSlug and force-sets an ion
# projectile's AP as if it were a physical slugthrower round.
VERB_MARKERS = ("ion", "stun", "emp", "sonic", "disrupt", "electr", "shock",
                "extinguish", "smoke", "gas", "tear", "foam", "net", "web")

# --- 1. damage types aimed at the wrong armour stat -----------------------
# RSW_Blaster_Damage checking BLUNT means every JDS blaster is stopped by the wrong
# armour. Energy must be Heat (that is what makes ablative armour the answer);
# a sonic pressure wave is Blunt, not Sharp.
CATEGORY_FIX = {
    "RSW_Blaster_Damage": "Heat",
    "guy762_RangedDamage_sonic": "Blunt",
    "guy762_MeleeDamage_sonic": "Blunt",
    "guy762_GrenadeDamage_sonic": "Blunt",
    "OuterRim_Ion": "Heat",
}

# --- 2. armour identities -------------------------------------------------
# Not a ladder: suits that are good at different things. Powered armour is not
# "best", it is SPECIALISED, and a blaster ruins it.


class Cap(float):
    """A tier value that may only LOWER a stat, never raise it.

    A flat triple is the right shape for "this suit IS 1.40 sharp" and the
    wrong shape for a family that already ships 17 hand-authored identities.
    The warcaskets need a CEILING, not a value: drop the six sets sitting at
    the engine's MaxArmorRating without touching the plain Warcasket at 1.06.
    And for blunt they need nothing at all -- our 1.60 powered ceiling is ABOVE
    every warcasket blunt value in the load (max 1.50), so "applying" it would
    BUFF all 51 pieces. A tier could not say that before; it can now.

    A tier value is therefore one of:
        1.40        set flat            (every pre-existing tier; unchanged)
        Cap(1.40)   set only if higher  (a ceiling)
        None        leave this stat entirely alone
    """
    __slots__ = ()


ARMOUR_TIERS = [
    # Warcaskets go FIRST, and in their own tier. Both parts are load-bearing:
    #
    #  * They must not fall through into `powered`. Six of the 51 pieces are
    #    named ..._Marine or ..._Cataphract, so a warcasket tier placed AFTER
    #    powered would catch 45 pieces and hand those six a flat 1.60 blunt --
    #    a BUFF of up to +0.95 on suits this tier exists to bring DOWN.
    #  * `warcasket` used to be the first keyword of the powered tier and had
    #    never once matched, because these defs are VFEPirates.WarcasketDef and
    #    the loop below only walked ThingDef. See the of_type note at part 2.
    #
    # Measured 2026-08-12 over all 51 concrete pieces (VFE Pirates 2723801948 +
    # WarCasket Expanded 3535194807), read from source XML because nothing in
    # the load patches warcasket ArmorRating -- Farhan's Warcasket Tweaks
    # (3533261706) touches only Insulation_*, VacuumResistance and
    # equippedStatOffsets, so source values ARE live values:
    #     Sharp 1.02 .. 2.00   18 pieces sit AT 2.00 = engine MaxArmorRating,
    #                          i.e. immune to any zero-AP sharp weapon
    #     Blunt 0.55 .. 1.50   all of it already under our 1.60 -> leave alone
    #     Heat  0.64 .. 1.80   21 pieces above 0.90, several at/over beskar's
    #                          1.20 while wearing sealed plate on a desert world
    ("warcasket", ("warcasket",), (Cap(1.40), None, Cap(0.90))),
    ("powered", ("cataphract", "marine", "powerarmor", "power armor",
                 "exosuit", "forsaken"), (1.40, 1.60, 0.35)),
    ("beskar",  ("mando", "beskar", "malgus"),                 (1.00, 0.90, 1.20)),
    ("cortosis", ("cortosis",),                                (0.20, 0.15, 2.00)),
]

# Already retuned by hand, with its own dated rationale and a different number,
# in src/RimStarWars/Armoury/Patches/Warcasket_HazardRetune.xml (Heat 2.00
# -> 1.30 plus the Insulation_Heat 333 undo). Emitting a Heat op here too would
# put two operations from the SAME mod on one node, and which one wins would be
# a filename-ordering accident. Their Sharp is 1.20 -- already under the cap --
# and blunt is untouched, so skipping them outright loses nothing.
#
# All three names are VFE Pirates' own, read 2026-09-06 from
# .../workshop/content/294100/2723801948/1.6/Defs/ThingDefs_Misc/Apparel_Various.xml
# and confirmed against def_inventory (56 WarcasketDefs, exactly three with
# "Hazard" in the name, none prefixed). An exclusion list is silent when a name
# is wrong -- it simply matches nothing -- so these are checked, not typed.
HAND_TUNED = ("VFEP_Warcasket_Hazard", "VFEP_WarcasketHelmet_Hazard",
              "VFEP_WarcasketShoulders_Hazard")

# Apparel the keyword tiers catch by accident and that is not armour at all.
# guy762_Backpack_scorch is labelled "backpack, commando's": "mando" matches
# inside "commando", so it was tiered beskar (1.00/0.90/1.20, plus quality) on
# a Belt-layer Torso backpack whose own stats are 0.1/0.1/0.1. Dead while its
# gate named the retired KotOR donor; live from 61dcf6562d, removed by
# SCORCHBACKPACK_FIX_NOT_BESKAR. The commando-labelled ARMOUR defs the same
# substring catches are a balance call, filed as
# ARMOURTIER_DECIDE_COMMANDO_NOT_MANDO, not skipped here.
NOT_ARMOUR = ("guy762_Backpack_scorch",)

# --- 3. armour penetration ------------------------------------------------
LIGHTSABER_AP = 0.0     # see the header: any higher and cortosis stops working
VIBRO_AP = (0.90, 1.60)  # scaled by weapon mass; an axe opens a warcasket
SLUG_AP = 0.85
ALIEN_BLADE_AP = 0.60      # Yautja blades; see the penetration block

# Comfy-max above which a hide counts as genuinely ABLATIVE (L11).
#
# NOT the animal inventory's HEAT_HARDY flag, which triggers at 50C. That was
# set as a loose "desert-world candidate" screen, and 50C is simply ordinary --
# at that cutoff 61 of 152 hides qualified, including CHINCHILLA, GUINEA PIG and
# THRUMBO, none of which are heat-adapted by any reading.
#
# The data has a cliff: >=60 gives 51 hides, >=70 gives 19, >=75 gives 14. And
# the 14 are exactly right -- Bantha, Ronto, Rycrit, Wraid, Krayt Dragon (i.e.
# Tatooine's bestiary), plus sand lion, behemoth, the 145C geyser fauna and the
# insectoid chitins. When a threshold sweep produces a cliff AND the survivors
# are thematically coherent, that is the real boundary rather than a chosen one.
HEAT_ADAPTED_C = 75.0


def clamp(v, lo, hi):
    return max(lo, min(hi, v))


def fnum(x, d=None):
    try:
        return float(x)
    except (TypeError, ValueError):
        return d


# VFEPirates.WarcasketDef must be named explicitly. `types` filters on the XML
# ELEMENT NAME, which in RimWorld is the def's C# class -- and WarcasketDef
# SUBCLASSES ThingDef, so asking for "ThingDef" does not bring its subclasses
# along. Adding a type here is safe for everything else: it only widens
# ds.records / by_type / defs, and by_name (the inheritance index) is built over
# every node regardless of this filter.
ds = build(D_CONFIG, D_WORKSHOP, D_LOCAL, D_DATA,
           types=("ThingDef", "DamageDef", "VFEPirates.WarcasketDef"))

# Display names of the mods THIS repo ships. Derived, never typed: a hardcoded
# name rots the moment About.xml is renamed, and a guard that names a mod nobody
# loads is the exact failure this set exists to end (see OWN_NOTE at the emit).
OWN_MODS = {r.modName for r in ds.records
            if (r.packageId or "").lower().startswith("mandrake.")}

# ds.get() / ds.defs is LAST-IN-LOAD-ORDER-WINS over EVERY def sharing a
# (defType, defName) key. That is fine when only one mod ever declares a key,
# but a def we have ABSORBED (guy762_*, KotOR*) is co-declared by both our own
# Absorbed_* copy and the still-live donor mod, and which one is "last" is not
# something this generator should ever let ride on scan order -- os.walk()
# within a mod's own Defs/ is not guaranteed stable, and even mod load order
# is an input, not a constant. ARMOURY_DECLARER_ATTRIBUTION_FLIP_1: a regen
# with no repo changes flipped guy762_RangedDamage_sonic and four siblings
# from PatchOperationConditional (own attribution) to PatchOperationFindMod
# (donor attribution) between two runs. Index every co-declared record up
# front so the getter below can always prefer OUR OWN copy when one exists,
# instead of whichever copy happened to scan last.
_BY_KEY = collections.defaultdict(list)
for _r in ds.records:
    if _r.defName:
        _BY_KEY[(_r.defType, _r.defName)].append(_r)


def own_get(defType, defname):
    """ds.get(), but deterministic across runs for a co-declared def.

    When (defType, defname) is declared by more than one mod and at least one
    of them is OWN_MODS, always return OUR OWN record -- never whichever copy
    the offline scan happened to see last. Falls back to plain ds.get() (still
    last-in-load-order-wins) when no OWN_MODS copy exists at all, which is the
    ordinary single-declarer case and unaffected by this tiebreak.
    """
    for _r in reversed(_BY_KEY.get((defType, defname), ())):
        if _r.modName in OWN_MODS:
            return _r
    return ds.get(defType, defname)


def declarer(defname, node, defType="ThingDef"):
    """Patches hit raw XML before inheritance; aim at whoever DECLARES node."""
    rec = own_get(defType, defname)
    if rec is None:
        return None, None, None
    if rec.own.find(node) is not None:
        return defname, "defName", rec.own
    seen, pn = set(), rec.parentName
    while pn and pn not in seen:
        seen.add(pn)
        pel = ds.by_name.get(pn)
        pel = getattr(pel, "own", pel)
        if pel is None:
            return None, None, None
        if pel.find(node) is not None:
            return pn, "Name", pel
        pn = pel.get("ParentName")
    return None, None, None


def sel(owner, attr):
    return ('[defName="%s"]' % owner) if attr == "defName" else ('[@Name="%s"]' % owner)


# --- live tool truth ------------------------------------------------------
# Resolving inheritance offline is NOT enough for tools. KotOR Weapons injects
#
#     <tools Inherit="False">   (no <armorPenetration> anywhere in it)
#
# onto each concrete lightsaber, via a PatchOperationAdd in
#   .../2938932438/1.6/AdditionalMods/_TheForceLightsabers/Patches/
#   Patch_KotORLightsaberBalancing.xml            (read 2026-08-11)
#
# Inherit="False" discards the abstract base's tool list outright. So a patch
# aimed at Force_LightsaberBase APPLIES CLEANLY, logs nothing, and is then
# thrown away -- the failure mode with no error message. Confirmed live: 8 of
# 15 sabers kept power 26 / AP -1 while the 7 that still inherit went to 99/0.
#
# Only the live dump shows the tools a weapon actually ends up with, so tool
# work is driven from it and degrades to offline-only with a loud warning.
SABER_COMPS = ("CompProperties_LightsaberBlade", "Comp_LightsaberStance",
               "CompProperties_LightsaberStance")


def load_live_tools():
    # This generator is SAFE against reading its own output -- every value it
    # writes is a constant from the block above (LIGHTSABER_AP, VIBRO_AP by
    # mass, SLUG_AP, the armour tiers), never a function of the current value.
    # gen_armoury_patch.py is not, which is why it routes anchors through the
    # ledger. The banner prints either way: the 2026-08-11 near-miss happened
    # because nobody asked what the dump contained, not because anyone decided
    # wrongly.
    guard(D_DUMP, "gen_armour_patch (values are constants; structure only)")
    path = os.path.join(D_DUMP, "defs", "ThingDef.json")
    if not os.path.isfile(path):
        return None
    out = {}
    for d in iter_live_defs(path):
        f = d.get("fields") or {}
        tools = f.get("tools")
        if not tools:
            continue
        comps = json.dumps(f.get("comps") or [])
        out[d.get("defName")] = {
            # armorPenetration is -1 when the field is absent: Verse.Tool
            # defaults it to -1f, and VerbProperties.AdjustedArmorPenetration
            # then DERIVES it as damage * 0.015 -- so an unset AP silently
            # scales with power and quality. Decompiled 2026-08-11.
            "tools": [(t.get("label"), t.get("armorPenetration")) for t in tools],
            # Tools are not proof of a weapon. A rifle carries a "stock" bash
            # tool, and a RACE def carries its natural attacks: ABAlien_Yautja
            # is a Pawn with tools, so a mod-wide rule aimed at "Yautja blades"
            # otherwise re-armed the Yautja's own fists.
            "melee": bool((d.get("is") or {}).get("meleeWeapon")),
            # Structural, not name-based. "claw saber" (a megafauna weapon) and
            # "Echani Foil" (a vibro-sword) both matched the old substring test
            # and had their AP zeroed; neither carries a lightsaber comp. The
            # comp test also finds Force_ImbuedBlade, which has no saber-ish
            # name at all and the substring test missed entirely.
            "saber": any(c in comps for c in SABER_COMPS),
        }
    return out


LIVE = load_live_tools()
if LIVE is None:
    print("  ! no live dump at %s" % D_DUMP)
    print("  ! falling back to offline names; tool AP may miss injected tools")


# filename -> source mod -> [(defpath, op string)]. Grouping by mod is not
# cosmetic: an operation on a FOREIGN mod's def ends up inside a
# PatchOperationFindMod, because an unguarded Replace whose target mod is absent
# logs a red error on every launch, and this mod has to stay droppable.
#
# `defpath` is the def NODE the operation edits -- /Defs/<Type>[<selector>], the
# xpath with everything below the def stripped. It is what guards an op on a def
# we declare ourselves; see OWN_NOTE at the emit for why that is not the same
# guard as the mod name.
ops = collections.defaultdict(lambda: collections.defaultdict(list))


def _xml_escape(s):
    return str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _xml_comment(s):
    # Double hyphen inside an XML comment is illegal and takes the whole file down.
    return str(s).replace("--", "- -")


def replace(fn, mod, comment, defpath, xpath, tag, value):
    ops[fn][mod or "?"].append((defpath,
        "        <!-- %s -->" % _xml_comment(comment) + NL +
        '        <li Class="PatchOperationReplace">' + NL +
        "          <xpath>" + _xml_escape(xpath) + "</xpath>" + NL +
        "          <value><%s>%s</%s></value>" % (tag, _xml_escape(value), tag) + NL +
        "        </li>" + NL))


def children_xml(parent_xpath, tag, items):
    """Set some children of a block element, as patch text (LEATHERFACTORS_FIX_KEEP_OWN_STATS).

    When <tag> exists, each child in `items` is set ONE BY ONE (Replace when that child exists, Add into <tag> when not),
    so every child the def declares and we do not name -- a leather's own MaxHitPoints, Flammability, ... -- survives.
    Replacing the whole block wiped them (Leather_Thrumbo MaxHitPoints 2.0 -> 1.3 inherited from LeatherBase). When <tag>
    is absent, the block is added whole: nothing local to keep, and XML inheritance still merges the parent's children.
    Pure text, no module state: selftest_leather_factors.py renders it to check the shipped file is in this form.
    """
    block_path = "%s/%s" % (parent_xpath, tag)
    block = ("            <%s>" % tag) + NL + "".join(
        "              <%s>%s</%s>%s" % (n, v, n, NL) for n, v in items) + ("            </%s>" % tag) + NL
    out = ['        <li Class="PatchOperationConditional">' + NL,
           "          <xpath>%s</xpath>" % block_path + NL,
           '          <match Class="PatchOperationSequence">' + NL,
           "            <operations>" + NL]
    for n, v in items:
        out += ['              <li Class="PatchOperationConditional">' + NL,
                "                <xpath>%s/%s</xpath>" % (block_path, n) + NL,
                '                <match Class="PatchOperationReplace">' + NL,
                "                  <xpath>%s/%s</xpath>" % (block_path, n) + NL,
                "                  <value><%s>%s</%s></value>" % (n, v, n) + NL,
                "                </match>" + NL,
                '                <nomatch Class="PatchOperationAdd">' + NL,
                "                  <xpath>%s</xpath>" % block_path + NL,
                "                  <value><%s>%s</%s></value>" % (n, v, n) + NL,
                "                </nomatch>" + NL,
                "              </li>" + NL]
    out += ["            </operations>" + NL,
            "          </match>" + NL,
            '          <nomatch Class="PatchOperationAdd">' + NL,
            "            <xpath>%s</xpath>" % parent_xpath + NL,
            "            <value>" + NL + block + "            </value>" + NL,
            "          </nomatch>" + NL,
            "        </li>" + NL]
    return "".join(out)


def set_children(fn, mod, comment, defpath, parent_xpath, tag, items):
    """Queue children_xml for one def: sets the named children, keeps the rest."""
    ops[fn][mod or "?"].append((defpath,
        "        <!-- %s -->" % _xml_comment(comment) + NL + children_xml(parent_xpath, tag, items)))


def set_field(fn, mod, comment, defpath, parent_xpath, tag, value):
    """Set a field that may or may not exist in the raw XML.

    Replace fails when the node is absent; Add duplicates it when present. The
    old code chose Replace and skipped anything lacking the node -- which is why
    ALL TWELVE Yautja blades silently received no armorPenetration at all: none
    of them declares one, so every candidate was skipped by the guard.

    Which case applies is not knowable offline, because another mod can inject
    the parent wholesale at patch time. PatchOperationConditional decides at
    load, so it is also idempotent when the generator is re-run against a dump
    that already contains this mod's own output.
    """
    epx = _xml_escape(parent_xpath)
    ev = _xml_escape(value)
    ops[fn][mod or "?"].append((defpath,
        "        <!-- %s -->" % _xml_comment(comment) + NL +
        '        <li Class="PatchOperationConditional">' + NL +
        "          <xpath>%s/%s</xpath>" % (epx, tag) + NL +
        '          <match Class="PatchOperationReplace">' + NL +
        "            <xpath>%s/%s</xpath>" % (epx, tag) + NL +
        "            <value><%s>%s</%s></value>" % (tag, ev, tag) + NL +
        "          </match>" + NL +
        '          <nomatch Class="PatchOperationAdd">' + NL +
        "            <xpath>%s</xpath>" % epx + NL +
        "            <value><%s>%s</%s></value>" % (tag, ev, tag) + NL +
        "          </nomatch>" + NL +
        "        </li>" + NL))


# ========================================================== 1. categories
for dn, cat in CATEGORY_FIX.items():
    rec = own_get("DamageDef", dn)
    if rec is None:
        continue
    cur = rec.element.findtext("armorCategory")
    if cur == cat:
        continue
    if rec.own.find("armorCategory") is None:
        print("  ! %s declares no armorCategory (inherited); skipped" % dn)
        continue
    replace("Armour_DamageCategories.xml", rec.modName,
            "%s: %s -> %s" % (dn, cur, cat),
            '/Defs/DamageDef[defName="%s"]' % dn,
            '/Defs/DamageDef[defName="%s"]/armorCategory' % dn,
            "armorCategory", cat)

# ========================================================== 2. ratings
STATS = ("ArmorRating_Sharp", "ArmorRating_Blunt", "ArmorRating_Heat")

# ThingDef is NOT the only apparel type in this load, and the loop below used
# to assume it was. `ds.of_type` keys on the XML element name, which is the
# def's C# class; all 51 warcasket pieces declare <VFEPirates.WarcasketDef>, a
# SUBCLASS of ThingDef. So of_type("ThingDef") never yielded one, `warcasket`
# -- the FIRST keyword of the powered tier -- matched nothing from the day it
# was written, and there was no error to notice. Found 2026-08-12.
#
# Two things are true at once and neither is a typo:
#   * the xpath root is /Defs/VFEPirates.WarcasketDef   (XML element = C# class)
#   * the live def dump files these under ThingDef.json (runtime type)
# Farhan's 39 ops use exactly this xpath root, which is independent
# confirmation; so does our own Warcasket_HazardRetune.xml.
APPAREL_TYPES = ("ThingDef", "VFEPirates.WarcasketDef")
tier_counts = collections.Counter()
for rec in [r for t in APPAREL_TYPES for r in ds.of_type(t)]:
    el = rec.element
    if el.find("apparel") is None:
        continue
    dn = rec.defName or ""
    if dn in HAND_TUNED or dn in NOT_ARMOUR:
        continue
    blob =(dn + " " + (el.findtext("label") or "")).lower()
    for tier, keys, vals in ARMOUR_TIERS:
        if not any(k in blob for k in keys):
            continue
        owner, attr, decl = declarer(dn, "statBases", rec.defType)
        if owner is None:
            continue
        for stat, val in zip(STATS, vals):
            if val is None:
                continue          # this tier deliberately leaves the stat alone
            if decl.find("statBases/" + stat) is None:
                continue          # not declared here; a Replace would miss
            note = ""
            if isinstance(val, Cap):
                # A ceiling, not a value. Read the DECLARER's number, since that
                # is the node the Replace will overwrite. Safe to trust offline:
                # nothing in the load patches warcasket ArmorRating.
                cur = fnum(decl.findtext("statBases/" + stat))
                if cur is None or cur <= val + 1e-9:
                    continue      # already at or under the ceiling; emit nothing
                note = " (was %.2f, capped)" % cur
            replace("Armour_Ratings.xml", rec.modName,
                    "%s [%s] %s -> %.2f%s" % (dn, tier, stat, val, note),
                    "/Defs/%s%s" % (rec.defType, sel(owner, attr)),
                    "/Defs/%s%s/statBases/%s"
                    % (rec.defType, sel(owner, attr), stat),
                    stat, "%.2f" % val)
        tier_counts[tier] += 1
        break

# ========================================================== 3. penetration
saber_done = set()
vibro_n = slug_n = alien_n = 0
skipped_no_live = []
self_supplied_skipped = []
for rec in ds.of_type("ThingDef"):
    el = rec.element
    dn = rec.defName or ""
    b = (dn + " " + (el.findtext("label") or "")).lower()
    live = (LIVE or {}).get(dn)

    # The slugthrower rule keys off the PROJECTILE, so it is independent of all
    # the tool work below and must not sit behind its early-out.
    if any(k in b for k in ("slug", "cycler", "shatter", "massdriver")) \
            and not any(v in b for v in VERB_MARKERS) \
            and el.find("projectile/armorPenetrationBase") is not None:
        p_owner, p_attr, _ = declarer(dn, "projectile")
        if p_owner is not None:
            replace("Armour_Penetration.xml", rec.modName,
                    "%s slugthrower AP -> %.2f" % (dn, SLUG_AP),
                    "/Defs/ThingDef%s" % sel(p_owner, p_attr),
                    "/Defs/ThingDef%s/projectile/armorPenetrationBase"
                    % sel(p_owner, p_attr),
                    "armorPenetrationBase", "%.2f" % SLUG_AP)
            slug_n += 1

    if live is not None and not live["melee"]:
        continue

    if live is not None:
        is_saber = live["saber"]
    else:
        # Offline fallback only. "foil" is deliberately NOT a term: the sole
        # weapon it ever matched was guy762_vsword_echani, the "Echani Foil",
        # which is a VIBRO-sword -- so the one class built to shear armour had
        # its AP zeroed to lightsaber levels while its damage was raised.
        is_saber = "lightsaber" in b and el.find("tools") is not None
    is_vibro = (not is_saber) and el.find("tools") is not None \
        and ("vibro" in b or "vibra" in b or dn.startswith("guy762_v"))
    # Yautja blades are alien-forged: better than steel, but not the
    # purpose-built armour-shear a vibro-blade is.
    is_alien = (rec.modName == "[AB] Xenotype: Yautja"
                and el.find("tools") is not None and not is_saber and not is_vibro)

    if not (is_saber or is_vibro or is_alien):
        continue

    # The lightsaber mod's own swords have one hand-written file for damage and penetration, Patches/Armoury_Lightsabers.xml: that mod
    # moves their tools between Force_LightsaberBase and each sword, and an operation generated for one place fails at the other.
    if is_saber and rec.parentName == "Force_LightsaberBase":
        continue

    if is_saber:
        ap = LIGHTSABER_AP
    elif is_alien:
        ap = ALIEN_BLADE_AP
        alien_n += 1
    else:
        try:
            mass = float(el.findtext("statBases/Mass"))
        except (TypeError, ValueError):
            mass = 3.0
        # Mass is the honest size proxy: 0.35 (dagger) .. 8.0 (vibro-axe).
        frac = clamp((mass - 0.35) / (8.0 - 0.35), 0.0, 1.0)
        ap = VIBRO_AP[0] + (VIBRO_AP[1] - VIBRO_AP[0]) * frac
        vibro_n += 1

    owner, attr, decl = declarer(dn, "tools")
    if owner is None:
        continue
    decl_labels = [li.findtext("label") for li in list(decl.find("tools"))]

    # WHERE to aim. If the live tool labels match the ones the declarer wrote,
    # the weapon really does inherit and one operation on the declarer serves
    # every child. If they differ, some mod injected a local <tools> block and
    # only the concrete defName is reachable -- aiming at the base is the exact
    # silent no-op that left 8 of 15 sabers untouched.
    if live is None:
        labels = decl_labels
        skipped_no_live.append(dn)
    elif [l for l, _ in live["tools"]] == decl_labels:
        labels = decl_labels
    elif dn in SELF_SUPPLIED_TOOLS:
        # The concrete defName only differs from the declarer because OUR OWN
        # subfolder patch adds its tools AFTER Armour_Penetration.xml (a
        # top-level file) has already run. Aiming at the concrete defName
        # here -- the "injected" branch below -- targets a tools/li that does
        # not exist yet at patch time: ARMOURY_PATCH_INNER_MISS_1, proven live
        # 2026-09-07 (PatchOperationAdd on Force_Lightsaber_Custom's "hilt"
        # li failed to find a node). Skip; there is nothing reachable from
        # this file for this defName.
        self_supplied_skipped.append(dn)
        continue
    else:
        owner, attr = dn, "defName"
        labels = [l for l, _ in live["tools"]]

    if is_saber:
        if owner in saber_done:
            continue
        saber_done.add(owner)

    for lab in labels:
        if not lab:
            continue
        # Every tool, including the hilt. The old guard skipped tools with no
        # <armorPenetration>, which left the hilt deriving AP from its own
        # power -- and since this mod raises saber hilts to 42, that residue
        # showed up in-game as a "zero-AP" lightsaber reading 0.14%.
        set_field("Armour_Penetration.xml", rec.modName,
                  "%s / %s AP -> %.2f" % (owner, lab, ap),
                  "/Defs/ThingDef%s" % sel(owner, attr),
                  '/Defs/ThingDef%s/tools/li[label="%s"]'
                  % (sel(owner, attr), lab),
                  "armorPenetration", "%.2f" % ap)

# ========================================================== 4. leather
# Every leather currently reads S=1.00 B=1.00 H=1.00 -- 165 defs with no
# character at all. Each one is the hide of a specific creature, so let the
# creature decide what its hide is good for.
animals = {}
if os.path.isfile(ANIMALS):
    with io.open(ANIMALS, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            lf = (r.get("leatherDef") or "").strip()
            if lf:
                animals.setdefault(lf, []).append(r)


def _median(vals, default=0.0):
    v = sorted(x for x in vals if x is not None)
    return v[len(v) // 2] if v else default


def leather_profile(defname):
    """
    (sharp, blunt, heat, beauty, comfort, why) for one hide.

    Uses the MEDIAN of the source animals, never the max. Leathers are SHARED:
    dozens of species drop Leather_Plain, so taking the max let a single
    heat-hardy outlier declare all plain leather ablative — 87 of 163 hides
    (53%) came out "heat-adapted", turning a rare desert exception into the
    default. Same shape as the shared-projectile bug in the weapon generator:
    when many things map to one output, an extreme is the wrong summary.

    Heat adaptation additionally requires a MAJORITY of the source species to
    qualify, and ignores the sentinel temperatures some mods ship (50000C,
    999, Fahrenheit-conversion artefacts), which would otherwise vote yes.
    """
    src = animals.get(defname) or []
    size = _median([fnum(r.get("baseBodySize")) for r in src])
    armoured = _median([fnum(r.get("armorSharp")) for r in src])

    # A sentinel is not evidence of adaptation.
    temps = [t for t in (fnum(r.get("effectiveTempMax")) for r in src)
             if t is not None and t < 200]
    hardy = sum(1 for r in src if (r.get("HEAT_HARDY") or "") == "YES")
    hot = bool(src) and hardy * 2 > len(src) and _median(temps) >= HEAT_ADAPTED_C

    # Baseline (L7/L11): hide is MASS armour. Good against teeth and claws,
    # poor against energy -- leather must not stop a blaster.
    sharp, blunt, heat = 1.20, 1.10, 0.40
    why = "baseline hide"

    if size and size < 0.2:
        # Vermin. A mouse pelt stops nothing; its value is that it is lovely.
        sharp, blunt, heat = 0.10, 0.10, 0.10
        why = "vermin: protects nothing, but fine and beautiful"
        return sharp, blunt, heat, 1.60, 1.35, why

    if hot:
        # THE DESERT EXCEPTION (L11). Heat-adapted hide is naturally ablative,
        # so it is the one leather that resists energy weapons -- which makes
        # hunting the terrifying thing worth doing.
        sharp, blunt, heat = 1.15, 1.05, 1.30
        why = "heat-adapted: ablative hide, resists energy (L11)"
    elif size >= 5.0:
        sharp, blunt, heat = 1.45, 1.40, 0.45
        why = "megafauna: thick mass armour"
    elif size >= 2.0:
        sharp, blunt, heat = 1.30, 1.25, 0.42
        why = "large beast"

    if armoured >= 0.3:
        sharp = min(sharp + 0.20, 1.60)
        why += "; naturally armoured"

    beauty = 1.25 if size >= 5.0 else 1.05
    comfort = 1.15 if size < 1.0 else 1.00
    return sharp, blunt, heat, beauty, comfort, why


FACTORS = (("ArmorRating_Sharp", 0), ("ArmorRating_Blunt", 1),
           ("ArmorRating_Heat", 2), ("Beauty", 3), ("Comfort", 4))
leather_n = collections.Counter()
for rec in ds.of_type("ThingDef"):
    dn = rec.defName or ""
    if not dn:
        continue
    # Category comes from the RESOLVED element (leathers inherit it from a
    # base) while statFactors are declared LOCALLY. Reading both off the same
    # node found 6 of 165 -- the classic inheritance mix-up this project keeps
    # paying for.
    res = rec.element.find("stuffProps")
    if res is None:
        continue
    cats = [c.text for c in res.findall("categories/li") if c.text]
    if not any("Leather" in (c or "") for c in cats):
        continue
    sp = rec.own.find("stuffProps")
    if sp is None:
        continue                      # inherits wholesale; nothing local to patch
    prof = leather_profile(dn)
    why = prof[5]
    leather_n[why.split(":")[0].split(";")[0]] += 1
    # Whether a <statFactors> node already exists is NOT knowable offline, and
    # guessing it wrong is not harmless. Leather_Megasquid read as having none,
    # so this emitted a bare Add -- and the def turned out to carry one anyway,
    # leaving TWO sibling <statFactors> nodes in the raw XML. The runtime
    # resolved to ours, but the info card enumerated both (Sharp 81% AND 130%),
    # and which one wins is then a load-order accident waiting to happen.
    #
    # Same bug class as the Yautja blades, opposite direction: that emitter only
    # ever replaced and skipped anything missing the node, this one only ever
    # added and duplicated anything that had it. The conditional decides at load
    # and is right either way, so the offline guess is removed entirely.
    # Per child, not the whole block (LEATHERFACTORS_FIX_KEEP_OWN_STATS): a hide's own MaxHitPoints/Flammability stay.
    set_children("Armour_Leather.xml", rec.modName,
                 "%s : %s" % (dn, why),
                 '/Defs/ThingDef[defName="%s"]' % dn,
                 '/Defs/ThingDef[defName="%s"]/stuffProps' % dn,
                 "statFactors",
                 [(name, "%.2f" % prof[i]) for name, i in FACTORS])

# ========================================================== emit
# A blind input (no armour tier matched, no leather found, no animals.csv) must not be written
# out as a normal run: the leather file would be regenerated at the flat baseline over its
# per-creature character, and a run that produced nothing would still exit 0.
if not sum(tier_counts.values()) or not leather_n or not animals:
    sys.exit("REFUSING to write: blind input (armour tiers matched %d, leather profiles %d, "
             "animals.csv rows %d at %s) - nothing was overwritten."
             % (sum(tier_counts.values()), sum(leather_n.values()),
                sum(len(v) for v in animals.values()), ANIMALS))
retired_skipped = collections.Counter()
os.makedirs(OUTDIR, exist_ok=True)
HDR = ('<?xml version="1.0" encoding="utf-8"?>' + NL +
       "<!-- %s" + NL +
       "     GENERATED by src/RimStarWars/Armoury/Source/gen_armour_patch.py" + NL +
       "     Do not hand-edit; re-run the generator." + NL +
       "     Rationale: design/Jawa/worldbuilding/setting_physics.md L3/L7/L8/L11/L14 -->" + NL +
       "<Patch>" + NL)
TITLES = {
    "Armour_DamageCategories.xml": "Point energy damage at Heat and sonic at Blunt (L7)",
    "Armour_Ratings.xml": "Armour identities: warcasket vs powered vs beskar vs cortosis (L7/L8)",
    "Armour_Penetration.xml": "Penetration: vibro shears, the lightsaber does not (L3/L14)",
    "Armour_Leather.xml": "Every hide carries the character of its creature (L7/L11)",
}
# No '--' anywhere in here: a double hyphen inside an XML comment is illegal and
# takes the WHOLE file down, not just the comment (validate_patch.py catches it).
OWN_NOTE = (
    "  <!-- Ops on defs THIS mod declares (mostly absorbed donors). No"
    + NL +
    "       PatchOperationFindMod: def and patch ship in the same mod, so naming"
    + NL +
    "       ourselves is a tautology dressed as a guard, and that shape has"
    + NL +
    "       already failed twice here. When a donor was absorbed and RETIRED the"
    + NL +
    "       FindMod went on naming a mod nobody loads; FindMod returns true on no"
    + NL +
    "       match, so whole blocks silently never ran (ARMOURY_RETIRED_GUARD_FIX_1)."
    + NL +
    "       The guard that means something is the target def itself, which is also"
    + NL +
    "       true whichever copy of a co-declared def the load ends up holding. -->"
    + NL)

own_dropped = 0
for fn, by_mod in sorted(ops.items()):
    n = 0
    # An absorbed def can be declared twice at once -- once by us, once by the
    # donor that has not retired yet -- and then the same op is emitted under
    # both mod names. Keep OUR copy: its guard is the def node, which is true
    # for either declaration, so it survives the donor's eventual retirement
    # AND the day our absorbed file stops being deployed. The donor-group twin
    # is pure duplication; a PatchOperationReplace hits every matching node, so
    # one op already covers both declarations.
    own_texts = {t for mod, lst in by_mod.items() if mod in OWN_MODS
                 for _, t in lst}
    with io.open(os.path.join(OUTDIR, fn), "w", encoding="utf-8") as fh:
        fh.write(HDR % TITLES.get(fn, fn))
        for mod, oplist in sorted(by_mod.items()):
            # The dump this reads predates the 2026-09-05 retirements and still
            # carries their defs. Emitting a FindMod block for a mod that is
            # gone is not merely dead weight: it undoes the hand cleanup in
            # bbf66830 every time anyone follows the header and re-runs.
            if is_retired(mod):
                retired_skipped[mod] += len(oplist)
                continue
            if mod in OWN_MODS:
                by_def = collections.OrderedDict()
                for defpath, text in oplist:
                    by_def.setdefault(defpath, []).append(text)
                fh.write(NL + OWN_NOTE)
                for defpath, texts in by_def.items():
                    n += len(texts)
                    fh.write(NL + '  <Operation Class="PatchOperationConditional">'
                             + NL)
                    fh.write("    <xpath>" + _xml_escape(defpath) + "</xpath>" + NL)
                    fh.write('    <match Class="PatchOperationSequence">' + NL)
                    fh.write("      <operations>" + NL)
                    for t in texts:
                        fh.write(t)
                    fh.write("      </operations>" + NL)
                    fh.write("    </match>" + NL + "  </Operation>" + NL)
                continue
            keep = [t for _, t in oplist if t not in own_texts]
            own_dropped += len(oplist) - len(keep)
            if not keep:
                continue
            n += len(keep)
            fh.write(NL + '  <Operation Class="PatchOperationFindMod">' + NL)
            fh.write("    <mods><li>" + _xml_escape(mod) + "</li></mods>" + NL)
            fh.write('    <match Class="PatchOperationSequence">' + NL)
            fh.write("      <operations>" + NL)
            for t in keep:
                fh.write(t)
            fh.write("      </operations>" + NL)
            fh.write("    </match>" + NL + "  </Operation>" + NL)
        fh.write(NL + "</Patch>" + NL)
    # Phase 0 (owner 2026-10-15, Q3): this scan still knows the donors' names, so end by migrating the file just written
    # onto our RSW_/RM_ twins (design/Jawa/mods/retarget_donor_patch.py); a re-run emits no donor names.
    sys.path.insert(0, os.path.join(ROOT, "design", "Jawa", "mods"))
    import retarget_donor_patch as _rdp
    _rdp.migrate_if_donor(os.path.join(OUTDIR, fn))
    print("  %-34s %4d operations in %d mod groups" % (fn, n, len(by_mod)))

if own_dropped:
    print("co-declared duplicates dropped from donor groups: %d "
          "(kept under our own def-guarded block)" % own_dropped)

if retired_skipped:
    print("retired mods excluded: %s"
          % ", ".join("%s (%d ops)" % (m, n)
                      for m, n in sorted(retired_skipped.items())))

print("\narmour tiers matched: %s" % dict(tier_counts))
print("vibro %d | alien blades %d | slugthrowers %d | lightsaber bases %d"
      % (vibro_n, alien_n, slug_n, len(saber_done)))
if self_supplied_skipped:
    print("  AP skipped (our own subfolder patch supplies tools later):",
          sorted(set(self_supplied_skipped)))
print("leather profiles: %s" % dict(leather_n))
