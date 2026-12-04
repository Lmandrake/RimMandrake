#!/usr/bin/env python3
"""
cherrypick_build.py — validate a Cherry Picker key list offline, then write its
settings file.

WHY THIS IS A SCRIPT AND NOT A HAND-EDIT. Cherry Picker fails silently in three
of its four failure modes, all read from `CherryPicker.dll` IL:

  1. 🔴 A key with no "/" throws IndexOutOfRangeException inside
     DefUtility.ToDefName (`key.Split('/')[1]`, no bounds check). That call sits
     OUTSIDE RemoveDef's catch, and ProcessList has no catch of its own, so it
     propagates to Setup and **every remaining removal in the list is lost**.
     One typo, no picks.
  2. A type or defName that does not resolve is skipped with NO report line.
  3. A def that resolves but is outside Cherry Picker's `allDefs` scope is
     dropped from the working set with NO report line — and is never purged from
     the file, so it sits there looking correct forever.

Only case 4 — def found, RemoveDef threw — produces " - FAILED: <key>". So the
game log CANNOT confirm a key list. This script is the confirmation.

WHAT IT CHECKS
  * exactly two segments (a third /Namespace segment is never needed here: ToKey
    appends one only when the namespace is outside {Verse, RimWorld}, and every
    type we use is in one of those)
  * the def actually exists, with that exact defType, in the live dump
  * the type is one Cherry Picker can reach at all
  * the per-type gates: ThingDef category must be Pawn/Item/Building/Plant and
    not a blueprint, frame or unfinished thing; PawnKindDef must not be Colonist;
    QuestScriptDef must not be referenced by any IncidentDef.

WHERE THE LIST COMES FROM. Three sources, unioned:

  1. RATIFIED — the SHIP list, `infrastructure/state/cherrypicker/CherryPicker.SHIP.xml`
     (cherrypicker.SHIP): the one cut list that every mod list loads (owner 2026-12-03). It is
     the ANCHOR: this script never drops a key that is in it, except by --sweep.
     `deployed/config/v1_freeze/` holds a copy with the same keys (FREEZE_COPY; --sweep writes it).
  2. KEYS — the hand-authored Anomaly + GravTech picks below. All of them are
     already inside (1); the list is kept because it carries the reasoning.
  3. `observed/inventory/decisions_*.json` — the owner's per-category keep/cut
     calls, made by hand through cherrypick_review.py. Untyped: a def TYPE is
     resolved for each name from the live dump.

⛔ A cut recorded in (3) but absent from (1) is REPORTED, never added. Changing
what is cut is the owner's decision, not this script's.
🔴 The code did NOT do this until 2026-08-23; it unioned them in, and that quietly
pushed 10 unratified cuts live — including two bows against the owner's standing
weapon floor. Removing a key from (1) is now enough to un-cut it, except where the
owner's own recorded decision must be overridden, which is what OWNER_EXCLUDE is
for (keyed by bare defName).

    python3 cherrypick_build.py                 # validate only
    python3 cherrypick_build.py --write         # validate, then write the file
    python3 cherrypick_build.py --sweep [--apply]   # drop each cut whose def no full-list mod defines

THE SWEEP (owner 2026-12-03: "a sweep of CherryPicker such that any items it references from mods we've totally retired
are no longer included"). game_defs.census() names each key of the SHIP list whose def no mod of the full list, and no
source of ours, defines. --sweep --apply removes those keys from the SHIP list and its v1_freeze copy, and the entries
of the decisions files whose def no full-list mod defines. A census that cannot read its index refuses (exit 2).
"""

import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from def_diff import iter_live_defs          # noqa: E402
import game_paths as GP                       # noqa: E402

DUMP = os.path.join(GP.DEF_DUMP, "defs")
OUT = os.path.join(GP.LOCALLOW, "Config", "Mod_3521312241_Mod_CherryPicker.xml")
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
import cherrypicker as CP                     # noqa: E402  the one reader of a cut list
RATIFIED = CP.SHIP
FREEZE_COPY = CP.RATIFIED
DECISIONS = os.path.join(REPO, "observed", "inventory", "decisions_*.json")

# Which def type a review category's names are expected to be. The dump is asked
# first; this is the tie-break when a name exists as more than one type.
CATEGORY_TYPE = {
    "animals": "ThingDef", "weapons": "ThingDef", "apparel": "ThingDef",
    "items": "ThingDef", "buildings": "ThingDef", "plants": "ThingDef",
    "biomes": "BiomeDef",
}

# Every def type Cherry Picker's Setup() puts into allDefs. Anything not here is
# unreachable — a key naming it is accepted and silently does nothing.
# 🔴 MutantDef is deliberately ABSENT: the assembly never references it, so
# `MutantDef/Shambler` would be a silent no-op. Shamblers are killed through
# their IncidentDefs and PawnKindDefs instead.
REACHABLE = {
    # gated — see check_gates()
    "ThingDef", "ResearchProjectDef", "BodyTypeDef", "FactionDef",
    "PawnKindDef", "QuestScriptDef",
    # unfiltered, whole database
    "TerrainDef", "RecipeDef", "TraitDef", "DesignationCategoryDef",
    "ThingStyleDef", "IncidentDef", "HediffDef", "ThoughtDef", "TraderKindDef",
    "GatheringDef", "WorkTypeDef", "MemeDef", "PreceptDef", "RitualPatternDef",
    "HairDef", "TattooDef", "BeardDef", "RaidStrategyDef", "MainButtonDef",
    "AbilityDef", "BiomeDef", "MentalBreakDef", "SpecialThingFilterDef",
    "GenStepDef", "InspirationDef", "StorytellerDef", "ScenarioDef",
    "DesignationDef", "PawnsArrivalModeDef", "GeneDef", "XenotypeDef",
    "BackstoryDef", "WeatherDef", "ScatterableDef", "RaidAgeRestrictionDef",
    "WeaponTraitDef", "RulePackDef", "InteractionDef",
}

# Pawn, Item, Building, Plant. ⚠️ The dump serialises ThingCategory as its NAME,
# not the underlying int, so both forms are accepted — the IL gate is on the int
# (1/2/3/4) and reading it as an int against a string silently rejects every
# ThingDef. That bug was caught by this script running against itself.
THINGDEF_OK_CATEGORIES = {1, 2, 3, 4, "Pawn", "Item", "Building", "Plant"}

# Cuts the owner RECORDED and then explicitly held back. Keyed by defName, valued
# by the reason, and printed every run — a silent exception is how a decision gets
# lost twice.
# 🔴 Cherry Picker sets `implemented = false` on a cut BiomeDef (it does not delete it;
# CherryPicker.dll read 2026-11-23), and the frozen Ash'karr map stands on both of these: AridShrubland 1,988
# tiles and Lake 312, together 2,300 of 21,872 (10.5%) plus 4 of the 72 settlements.
# Cutting them would leave the hand-authored world on biomes marked unimplemented.
# Owner, 2026-08-19: "Apply 28, keep AridShrubland + Lake".
OWNER_EXCLUDE = {
    "AridShrubland": "1,988 tiles of the frozen Ash'karr map are this biome",
    "Lake": "312 tiles of the frozen Ash'karr map are this biome",
    # UNCUT_VANILLA_NEOLITHIC_BOWS_1, DECIDE 2026-08-22. The owner's weapon floor
    # is "bows and knives for anyone". These four went out as collateral of the
    # vanilla INDUSTRIAL gun cut and are ruled back in. They are still recorded as
    # cuts in decisions_weapons.json, so without this they are re-added every run.
    # Bow_Great_Unique, MA_VerdantBow and VWE_Throwing_Rocks stay cut.
    "Bow_Recurve": "un-cut: the ONLY vanilla carrier of NeolithicRangedDecent",
    "Bow_Great": "un-cut: the only vanilla carrier of NeolithicRangedChief",
    "Pila": "un-cut: NeolithicRangedHeavy, part of the bows-and-knives floor",
    "MeleeWeapon_Ikwa": "un-cut: a knife by any reading of the weapon floor",
    # ANOMALY_CREATURE_RESTORE_1, owner 2026-09-03. He ruled the Anomaly CONTENT
    # was never cut - only the player's ability to research it - and asked for the
    # "terminator/night side creatures" back for our own repurposing (the sarlacc,
    # the Assailant dungeons). These five are the creature set; they are recorded
    # cuts in the decisions files, so without this they are re-added every run,
    # exactly as the bows above were. Keyed by bare NAME, which holds both the
    # PawnKindDef and the ThingDef of the same name - intended here.
    # ⛔ NOT restored, and deliberately: the IncidentDefs that make them ATTACK
    # (ShamblerAssault, ShamblerSwarm, SmallShamblerSwarm, ShamblerSwarmAnimals,
    # GhoulAttack, CreepJoinerJoin_Metalhorror) and RecipeDef/GhoulInfusion stay
    # cut. We place these deliberately; they do not come for the player on their own.
    "ShamblerSoldier": "un-cut: night-side creature, ours to place (owner 2026-09-03)",
    "ShamblerSwarmer": "un-cut: night-side creature, ours to place (owner 2026-09-03)",
    "Ghoul": "un-cut: night-side creature, ours to place (owner 2026-09-03)",
    "Metalhorror": "un-cut: the terminator - ours to place (owner 2026-09-03)",
    "Trispike": "un-cut: night-side creature, ours to place (owner 2026-09-03)",
}

# ---------------------------------------------------------------- the list
# Resolved in design/Jawa/worldbuilding/cherrypick_resolved.md. Every entry is
# there with the evidence for why it is that type and not another.
KEYS = [
    # 🔴 THE ANOMALY PICKS ARE IN. Owner, directly, 2026-08-14:
    #   "I did NOT agree to that anomaly ruling! ... leave them in with Anomaly
    #    set to zero but enabled, so we can still spawn them. And add my
    #    cherrypicks! Do not revert them!"
    #
    # ⭐ THE OBJECTION THAT NEARLY REMOVED THESE WAS BASED ON A CONFLATION, and
    # it is worth stating so it is not re-litigated a fourth time. The objection
    # was "deleting defs destroys the reskin donor library". True in general, and
    # irrelevant here, because the two sets are DISJOINT:
    #     donors = what the owner KEPT   — noctols, revenant, twisted obelisk,
    #                                      the sarlacc line, the scurrier...
    #     picks  = what the owner REJECTED — below
    # "Do not delete the donors" had been generalised into "do not delete
    # anything". Only the first was ever the instruction.
    #
    # ⚠️ And picking these does NOT stop the owner spawning them. PawnKindDef,
    # ThingDef and IncidentDef are NEUTERED in place, not deleted (§0c) — the
    # defs stay in the database and stay dev-spawnable. Only 13 def types are
    # really removed, which is exactly why the two GeneDefs below are excluded.

    # --- shamblers. There is NO Shambler race and NO Shambler PawnKindDef; it is
    # a MutantDef, which Cherry Picker cannot reach at all. Four incidents raise
    # them and two kinds are what get raised.
    "IncidentDef/ShamblerAssault",
    "IncidentDef/ShamblerSwarm",
    "IncidentDef/SmallShamblerSwarm",
    "IncidentDef/ShamblerSwarmAnimals",
    # ⬑ the five KINDS themselves were un-cut by the owner 2026-09-03 (see
    #   OWNER_EXCLUDE): the creatures are ours to place. The INCIDENTS that send
    #   them at the player, and the ghoul surgery, stay cut.

    # --- ghouls. The kind, the surgery that makes one, and the incident that
    # sends them at you. The inbox named only the recipe.
    "RecipeDef/GhoulInfusion",
    "IncidentDef/GhoulAttack",

    # --- metalhorror. ONE kind with three lifeStages, so the kind is enough —
    # but the arrival is a separate incident and survives without it.
    "IncidentDef/CreepJoinerJoin_Metalhorror",

    # --- trispike. The death-spawn half is NOT a pick: a neutered kind is still
    # summonable BY NAME, so Jawa_Patches/Patches/Fleshbeast_TrispikeCull.xml
    # strikes it from Bulbfreak's and Dreadmeld's divide lists.

    # --- objects. Both obelisks exist as a ThingDef AND an IncidentDef of the
    # same name; the type segment is the only thing telling them apart.
    "ThingDef/GoldenCube",
    "ThingDef/WarpedObelisk_Duplicator",
    "IncidentDef/WarpedObelisk_Duplicator",
    "ThingDef/WarpedObelisk_Abductor",
    "IncidentDef/WarpedObelisk_Abductor",
    "ThingDef/RevenantSpine",
    # ⭐ VoidNode's ARTWORK is being reused as a power-holding ore. Removing a def
    # never deletes a texture, so the art survives this pick. Recorded before
    # picking, because the reuse is the whole reason it is kept:
    #     texPath      Things/Building/VoidNode/Core
    #     graphicClass Verse.Graphic_Single_AgeSecs
    #     size         (7, 7)
    "ThingDef/VoidNode",

    # --- ⛔ THE TWO FLESHBEAST GENES STAY OUT. Owner ruled them dropped earlier
    # the same night, and that ruling is untouched by the reinstatement above:
    # GeneDef is one of the 13 types Cherry Picker genuinely DELETES, so these
    # two were the only keys that destroyed anything.
    #     GeneDef/AG_MeatBurst   ·   GeneDef/Turn_Gene_FleshbeastBurster
    # The pet-shower leak they caused is closed from the other side by
    # Fleshbeast_TrispikeCull.xml.

    # --- 🔴 GRAVTECH ECONOMY. A CONDITION, not a preference: the owner enabled
    # GravTech over forbidden_mods.md's FORBIDDEN ruling on the single condition
    # that its economy is picked out. Without these three, gravcores become
    # craftable and the quest-only scarcity gate is gone, silently.
    "ThingDef/GravForge",              # the forge, and its bills with it
    "RecipeDef/Make_GravcoreGF",       # "make gravcore" — the scarcity breaker
    # --- 🔴 FOUR TURRETS, GUN AND BUILDING TOGETHER. Owner, 2026-08-19, answering
    # the "11 recorded cuts that never landed" question with "all 11 + the 4 turret
    # buildings". The guns were on the owner's weapon sheet; the buildings were not,
    # and cutting a turretGunDef WITHOUT its building leaves a turret whose weapon
    # does not exist. Each pairing was read out of the dump's building.turretGunDef,
    # not guessed from the name:
    "ThingDef/FT_RecoillessGun",       # gun FT_Gun_Recoilless
    "ThingDef/FT_TurretEmpero",        # gun FT_Gun_TurretEmpero
    "ThingDef/FT_TurretHexMortar",     # gun FT_Gun_TurretHexMortar
    "ThingDef/FT_TurretQuadAA",        # gun FT_Gun_TurretQuadAA

    # ⚠️ ResearchProjectDef/GravForge and /GravEngineBuild deliberately NOT here:
    # neutralising a research project risks dangling another project's
    # prerequisite, and unreachable research is harmless once the building is
    # gone. (a retired seat's call, kept.)

    # ANCIENT_RUINS_FAMILY_CUT_1 (owner 2026-09-09): its 549 keys left with the retired mod in the sweep of
    # 2026-12-03 (RIMMANDRAKE_ENACT_CHERRY_PICKER_ON_EVERY_LIST_ONE_DEF_ACCESSOR_SWEEP_RETIRED); git history holds the block.

    # DONOR_FACTION_PROPER_NOUN_RENAMES_1 (owner 2026-09-11, Big and Small - Races and its Outland genes): its keys
    # left with the retired mod in the sweep of 2026-12-03; git history holds the block.
]


def load_ratified():
    """The SHIP key list, in file order, through cherrypicker.raw_keys (malformed keys included, for check()). This is
    the anchor: every key here survives into the output, whether or not it still resolves."""
    return CP.raw_keys(RATIFIED)


# Names that the review recorded as cut and that the SHIP list keeps: reported each run, never cut (the 2026-08-23 rule
# above, "REPORTED, NEVER ADDED"). They are named here so that the decisions files agree with the one list.
SHIP_KEEPS = {
    "Bow_Short": "the bows-and-knives weapon floor; recorded cut, never ratified (2026-08-23)",
    "Flamebow": "the bows-and-knives weapon floor; recorded cut, never ratified (2026-08-23)",
    "IceSheet": "a biome of the frozen, hand-authored planet; recorded cut, never ratified (2026-08-23)",
    "SeaIce": "a biome of the frozen, hand-authored planet; recorded cut, never ratified (2026-08-23)",
    "GR_Boomsnake": "recorded cut, never ratified; the SHIP list keeps it",
    "Gun_Needle": "recorded cut, never ratified; the SHIP list keeps it",
    "Gun_Scattergun": "recorded cut, never ratified; the SHIP list keeps it",
    "VFEP_WarcasketGun_Autorifle": "recorded cut, never ratified; the SHIP list keeps it",
    "VFEP_WarcasketGun_HandheldCannon": "recorded cut, never ratified; the SHIP list keeps it",
    "VFEP_WarcasketGun_Minigun": "recorded cut, never ratified; the SHIP list keeps it",
}


def decision_defined(g, name, category):
    """-> verdict and explanation across the category's candidate types."""
    types = {CATEGORY_TYPE.get(category, "ThingDef"), "ThingDef", "PawnKindDef"}
    unmeasured = None
    for dtype in sorted(types):
        verdict, why = g.defined(dtype, name)
        if verdict == "IN_GAME":
            return verdict, why
        if verdict == "UNMEASURED":
            unmeasured = why
    if unmeasured is not None:
        return "UNMEASURED", unmeasured
    return "ABSENT", "no candidate type is defined"


def sweep(apply=False, g=None):
    """Drop each cut whose def no full-list mod defines. -> exit code: 0 done (or nothing to do), 2 could not look."""
    import game_defs
    g = g or game_defs.GameDefs()
    try:
        c = g.census()
    except IOError as exc:
        print("COULD NOT LOOK: %s" % exc)
        return 2
    if c["unmeasured"]:
        print("COULD NOT LOOK: %d key(s) read UNMEASURED, so the sweep removes nothing: %s"
              % (len(c["unmeasured"]), "; ".join("%s (%s)" % (k, g.defined(*k.split("/", 1))[1])
                                                 for k in c["unmeasured"][:3])))
        return 2
    orphans = set(c["orphans"])
    print("census: %d cut keys (MEASURED, SHIP list); %d name a def that no full-list mod defines"
          % (c["keys"], len(orphans)))
    for pid, n in sorted(c["by_package"].items(), key=lambda kv: -kv[1]):
        print("  %5d  %s" % (n, pid))
    with open(RATIFIED, encoding="utf-8") as fh:
        lines = fh.read().splitlines(True)
    keep = [ln for ln in lines if not (ln.strip().startswith("<li>") and
                                       ln.strip()[4:].split("</li>")[0].strip() in orphans)]
    dec_drop = {}
    for path in sorted(glob.glob(DECISIONS)):
        with open(path, encoding="utf-8") as fh:
            raw = fh.read()
        data = json.loads(raw)
        cat = data.get("category") or os.path.basename(path)[10:-5]
        gone = []
        for e in data.get("cut") or []:
            name = e if isinstance(e, str) else (e.get("key") or e.get("defName"))
            if not name or name.startswith("<"):
                gone.append(e)
                continue
            verdict, why = decision_defined(g, name, cat)
            if verdict == "UNMEASURED":
                print("COULD NOT LOOK: %s: %s: %s" % (path, name, why))
                return 2
            if verdict != "IN_GAME":
                gone.append(e)
        if gone:
            second = raw.split("\n", 2)[1] if raw.count("\n") > 1 else ""
            dec_drop[path] = (data, gone, len(second) - len(second.lstrip(" ")) or 1, raw.endswith("\n"), "\\u" in raw)
    n_li = lambda ls: sum(1 for ln in ls if ln.strip().startswith("<li>"))  # noqa: E731
    print("SHIP list: %d -> %d keys; decisions files: %d cut entries name no def of the full list"
          % (n_li(lines), n_li(keep), sum(len(v[1]) for v in dec_drop.values())))
    if not apply:
        print("(dry run - pass --apply to write the SHIP list, its v1_freeze copy and the decisions files)")
        return 0
    text = "".join(keep)
    for out in (RATIFIED, FREEZE_COPY):
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(text)
        print("  wrote %s" % os.path.relpath(out, REPO))
    for path, (data, gone, indent, nl, ascii_) in sorted(dec_drop.items()):
        ids = {id(e) for e in gone}
        data["cut"] = [e for e in data["cut"] if id(e) not in ids]
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=indent, ensure_ascii=ascii_)
            fh.write("\n" if nl else "")
        print("  %s: %d entries removed" % (os.path.relpath(path, REPO), len(gone)))
    return 0


def load_decisions():
    """defName -> {"category":..., "mod":...} for every CUT entry the owner made
    through cherrypick_review.py. Untyped by design — the review sheet works in
    defNames, and the type is recovered from the dump."""
    out = {}
    for path in sorted(glob.glob(DECISIONS)):
        try:
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
        except (OSError, ValueError) as exc:
            sys.stderr.write("warning: unreadable %s: %s\n" % (path, exc))
            continue
        cat = data.get("category") or os.path.basename(path)[10:-5]
        for entry in data.get("cut") or []:
            if isinstance(entry, str):
                name, mod = entry, "?"
            else:
                name = entry.get("key") or entry.get("defName")
                mod = entry.get("mod") or "?"
            if name:
                out[name] = {"category": cat, "mod": mod}
    return out


def type_of(name, category, index):
    """Best def type for an untyped decision name: the dump's answer if it has
    one, else the category's expected type, else None."""
    got = sorted(index.get(name, {}))
    want = CATEGORY_TYPE.get(category)
    if want and want in got:
        return want
    if len(got) == 1:
        return got[0]
    if got:
        return got[0]
    return want


def load_index(types_needed):
    """defName -> {defType: record} for the types we care about, plus the set of
    QuestScriptDefs referenced by an IncidentDef (that gate needs a whole-type
    scan, not a lookup)."""
    index, quest_refs = {}, set()
    for path in sorted(glob.glob(os.path.join(DUMP, "*.json"))):
        t = os.path.basename(path)[:-5]
        if t not in types_needed and t != "IncidentDef":
            continue
        for d in iter_live_defs(path):
            if t == "IncidentDef":
                q = (d.get("fields") or {}).get("questScriptDef")
                if isinstance(q, str):
                    quest_refs.add(q)
            if t in types_needed:
                index.setdefault(d.get("defName"), {})[t] = d
    return index, quest_refs


def check(keys, g=None):
    """-> [(key, "FATAL"|"SILENT", why)]. Existence is asked of game_defs (the def index: every def a full-list mod
    defines, before Cherry Picker); the per-type gates read fields, so they read the dump when this machine has one."""
    import game_defs
    g = g or game_defs.default()
    types_needed = {k.split("/")[0] for k in keys if "/" in k}
    try:
        index, quest_refs = load_index(types_needed)
    except OSError:
        index, quest_refs = {}, set()

    problems = []
    for key in keys:
        # 0. 🔴 XML-illegal characters. WORSE than the no-slash case, and it is
        # not hypothetical: `<nodef#10>` shipped in the live config and the game
        # log reads "Caught exception while loading mod settings data for
        # 3521312241. Generating fresh settings." — the ENTIRE file is discarded
        # and every other cut in it silently stops existing.
        if any(c in key for c in "<>&"):
            problems.append((key, "FATAL", "contains XML-illegal <, > or & — the "
                                           "game cannot parse the settings file at "
                                           "all and DISCARDS EVERY KEY IN IT"))
            continue

        # 1. shape. This is the one that can destroy the whole list.
        parts = key.split("/")
        if len(parts) < 2 or not parts[0] or not parts[1]:
            problems.append((key, "FATAL", "no '/' — this ABORTS every removal "
                                           "after it, not just this one"))
            continue
        if len(parts) > 3:
            problems.append((key, "FATAL", "more than three segments"))
            continue
        dtype, dname = parts[0], parts[1]

        # 2. reachable at all
        if dtype not in REACHABLE:
            problems.append((key, "SILENT",
                             "%s is not in Cherry Picker's allDefs — accepted "
                             "and never applied, with no report line" % dtype))
            continue

        # 3. a mod of the full list (or ours) defines it, with that exact type
        verdict, why = g.defined(dtype, dname)
        if verdict != "IN_GAME":
            problems.append((key, "UNMEASURED" if verdict == "UNMEASURED" else "SILENT",
                             "%s; the sweep removes such a key from the SHIP list (cherrypick_build.py --sweep), and "
                             "cherrypicker_swap.py --ship --apply puts the SHIP list in a game" % why))
            continue
        got = index.get(dname, {}).get(dtype)
        if got is None:
            continue          # no dump record here: the gates below read fields, and this machine has none for it

        # 4. per-type gates
        f = got.get("fields") or {}
        if dtype == "ThingDef":
            cat = f.get("category")
            if cat not in THINGDEF_OK_CATEGORIES:
                problems.append((key, "SILENT",
                                 "category %r is outside Pawn/Item/Building/Plant" % cat))
            elif f.get("isUnfinishedThing"):
                problems.append((key, "SILENT", "isUnfinishedThing"))
        elif dtype == "PawnKindDef" and dname == "Colonist":
            problems.append((key, "SILENT", "PawnKindDefOf.Colonist is excluded"))
        elif dtype == "QuestScriptDef" and dname in quest_refs:
            problems.append((key, "SILENT",
                             "an IncidentDef references this questScriptDef, so "
                             "it is out of scope — remove that incident instead"))
    return problems


def write_file(keys, out=None):
    out = out or OUT
    lines = ['<?xml version="1.0" encoding="utf-8"?>',
             "<SettingsBlock>",
             '\t<ModSettings Class="CherryPicker.ModSettings_CherryPicker">',
             "\t\t<keys>"]
    lines += ["\t\t\t<li>%s</li>" % k for k in keys]
    lines += ["\t\t</keys>", "\t</ModSettings>", "</SettingsBlock>", ""]
    text = "\n".join(lines)

    # 🔴 The last gate, and the one that was missing. An unparseable settings file
    # is not a bad key — it is the loss of the whole list, silently, at load.
    import xml.etree.ElementTree as ET
    try:
        ET.fromstring(text)
    except ET.ParseError as exc:
        raise SystemExit("REFUSING TO WRITE: the file would not be well-formed "
                         "XML (%s). The game would discard every key in it." % exc)

    if os.path.exists(out):
        backup = out + ".bak-create"
        if not os.path.exists(backup):
            with open(out, "rb") as src, open(backup, "wb") as dst:
                dst.write(src.read())
            print("  existing file backed up -> %s" % backup)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(text)
    print("  wrote %d keys -> %s" % (len(keys), out))


def main():
    if "--sweep" in sys.argv:
        return sweep(apply="--apply" in sys.argv)
    ratified = load_ratified()
    decided = load_decisions()

    # The union, in a deterministic order: the ratified list exactly as the owner
    # left it, then anything hand-authored that is somehow not already in it.
    keys, seen = list(ratified), set(ratified)
    for k in KEYS:
        if k not in seen:
            keys.append(k)
            seen.add(k)

    from_keys = len(keys) - len(ratified)

    # The recorded decisions, typed from the def index (game_defs). Everything the owner cut goes in
    # except what they held back by name.
    import game_defs
    g = game_defs.default()
    if g.index() is None:
        sys.exit("UNMEASURED: %s - typing the recorded cuts against nothing would prove nothing." % g._index_err)
    index = {n: {r[0]: None for r in rows} for n, rows in g.index()[1].items()}
    held, untypable, unratified, from_dec = [], [], [], 0
    for name in sorted(decided):
        if name in OWNER_EXCLUDE:
            held.append(name)
            continue
        if name in SHIP_KEEPS:
            continue
        dtype = type_of(name, decided[name]["category"], index)
        if not dtype:
            untypable.append(name)
            continue
        key = "%s/%s" % (dtype, name)
        if key not in seen:
            # 🔴 REPORTED, NEVER ADDED - restored 2026-08-23. This branch used to
            # append the key. It silently carried 10 unratified cuts into the live
            # config on the run that added the three tree cuts, among them
            # ThingDef/Bow_Short and ThingDef/Flamebow - two BOWS, against the
            # owner's standing "bows and knives for anyone" floor - plus
            # BiomeDef/IceSheet and BiomeDef/SeaIce on a frozen, hand-authored
            # planet. Changing what is cut is the owner's decision; this script
            # writes his ratified list, it does not extend it.
            unratified.append(key)

    print("sources: %d ratified + %d hand-authored (%d new) + %d recorded "
          "decisions (%d not ratified, NOT written)"
          % (len(ratified), len(KEYS), from_keys, len(decided), len(unratified)))
    if held:
        print("  held back by the owner, NOT cut:")
        for n in held:
            print("    %-24s %s" % (n, OWNER_EXCLUDE[n]))
    if unratified:
        print("  🔴 %d recorded cut(s) are NOT in the ratified list and were NOT "
              "written. Ratify them in deployed/config/v1_freeze/ to cut them, "
              "or leave them - either way it is the owner's call, not this "
              "script's:" % len(unratified))
        for k in sorted(unratified):
            print("    %s" % k)
    if untypable:
        print("  %d recorded cut(s) with no resolvable def type, skipped: %s"
              % (len(untypable), ", ".join(untypable)))
    print("validating %d keys against the def index (game_defs.py)..." % len(keys))
    if not glob.glob(os.path.join(DUMP, "*.json")):
        print("  the per-type gates (category, unfinished thing, quest scope) were NOT read: no dump on this machine "
              "(%s)" % DUMP)

    problems = check(keys)
    fatal = [p for p in problems if p[1] == "FATAL"]
    silent = [p for p in problems if p[1] != "FATAL"]

    if silent:
        print("\n%d key(s) DO NOT RESOLVE against the current mod set. They are "
              "kept — this script never edits the owner's list — but each one is "
              "inert in game and reports nothing there:" % len(silent))
        by_mod = {}
        for key, _kind, _why in silent:
            by_mod.setdefault(decided.get(key.split("/")[-1], {}).get(
                "mod", "not in any decisions_*.json"), []).append(key)
        for mod in sorted(by_mod):
            print("  %-42s %4d  %s" % (mod, len(by_mod[mod]),
                                       ", ".join(sorted(by_mod[mod])[:3]) +
                                       (" ..." if len(by_mod[mod]) > 3 else "")))

    # Anything recorded and still not in the file, that the owner did NOT hold back
    # on purpose. Should be empty; if it is not, a decision is being lost silently.
    listed = {k.split("/")[1] for k in keys if "/" in k}
    unapplied = sorted(n for n in decided
                       if n not in listed and n not in OWNER_EXCLUDE and n not in SHIP_KEEPS)
    if unapplied:
        cats = {}
        for n in unapplied:
            cats.setdefault(decided[n]["category"], []).append(n)
        print("\n⚠️  %d recorded cut(s) reached neither the file nor OWNER_EXCLUDE. "
              "That is a gap, not a decision:" % len(unapplied))
        for cat in sorted(cats):
            print("  %-12s %4d  %s" % (cat, len(cats[cat]),
                                       ", ".join(cats[cat][:4]) +
                                       (" ..." if len(cats[cat]) > 4 else "")))

    if fatal:
        dead = {k for k, _, _ in fatal}
        print("\n🔴 %d key(s) are structurally impossible and are DROPPED from the "
              "output. Keeping one costs the whole list, so this is a repair, not "
              "a change to what is cut — none of them can ever match a def:"
              % len(dead))
        for key, _kind, why in fatal:
            print("    %-40s %s" % (key, why))
        keys = [k for k in keys if k not in dead]
    if not problems and not unapplied:
        print("  all %d keys resolve, are in scope, and pass their gates." % len(keys))

    if "--write" in sys.argv:
        out = None
        if "--out" in sys.argv:
            out = sys.argv[sys.argv.index("--out") + 1]
        write_file(keys, out)
    else:
        print("\n(dry run — pass --write to create the settings file)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
