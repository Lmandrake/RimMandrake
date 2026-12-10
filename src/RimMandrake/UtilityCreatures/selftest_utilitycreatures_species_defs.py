#!/usr/bin/env python3
"""T_SPECIES_DEFS: verifies both utility species (RM_UtilityDigger, RM_UtilityFeller) exist as race ThingDefs
and PawnKindDefs with animal intelligence, tameable, pen-manageable (roamMtbDays), carrying their own new
specialTrainable (after Obedience on the Animals tab) and NOT Odyssey's Dig (R_NO_VANILLA_DIG). Also checks
biome roster XML elements (parsed as XML, never counting <li> tags; animalDensity set; at most one home biome
per species) once any species sitting adds a home-biome roster patch.

    python3 src/RimMandrake/UtilityCreatures/selftest_utilitycreatures_species_defs.py
"""
import glob
import math
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
DEFS = os.path.join(HERE, "Defs")
PATCHES = os.path.join(HERE, "Patches")

SPECIES = {
    "RM_UtilityDigger": {
        "trainable": "RM_Train_DigPit",
        "role": "Digger",
        "bare_handed": True,
    },
    "RM_UtilityFeller": {
        "trainable": "RM_Train_ClearTrees",
        "role": "Feller",
        "bare_handed": False,
    },
}


def load_defs():
    thing_defs = {}
    pawn_kinds = {}
    trainables = {}
    job_defs = {}
    stat_defs = {}
    think_trees = {}
    parse_errors = []

    for path in sorted(glob.glob(os.path.join(DEFS, "**", "*.xml"), recursive=True)):
        try:
            root = ET.parse(path).getroot()
        except ET.ParseError as e:
            parse_errors.append(f"{os.path.relpath(path, HERE)}: {e}")
            continue
        for el in root:
            dn = (el.findtext("defName") or "").strip()
            if not dn:
                continue
            if el.tag == "ThingDef":
                thing_defs[dn] = (el, path)
            elif el.tag == "PawnKindDef":
                pawn_kinds[dn] = (el, path)
            elif el.tag == "TrainableDef":
                trainables[dn] = (el, path)
            elif el.tag == "JobDef":
                job_defs[dn] = (el, path)
            elif el.tag == "StatDef":
                stat_defs[dn] = (el, path)
            elif el.tag == "ThinkTreeDef":
                think_trees[dn] = (el, path)

    return thing_defs, pawn_kinds, trainables, job_defs, stat_defs, think_trees, parse_errors


def main():
    bad = []
    cases = 0

    if not os.path.isdir(DEFS):
        print("FAIL: Defs directory absent:", DEFS, file=sys.stderr)
        return 1

    thing_defs, pawn_kinds, trainables, job_defs, stat_defs, think_trees, parse_errors = load_defs()
    for err in parse_errors:
        bad.append(f"XML parse error: {err}")

    # 1. Check both species ThingDefs and PawnKindDefs.
    for dn, spec in SPECIES.items():
        cases += 1
        if dn not in thing_defs:
            bad.append(f"missing race ThingDef {dn}")
            continue
        td, _ = thing_defs[dn]
        if td.get("ParentName") != "AnimalThingBase":
            bad.append(f"{dn} must inherit ParentName='AnimalThingBase'")
        race = td.find("race")
        if race is None:
            bad.append(f"{dn} has no <race> element")
            continue
        trainability = (race.findtext("trainability") or "").strip()
        if trainability not in ("Intermediate", "Advanced"):
            bad.append(f"{dn} trainability={trainability!r}; must be Intermediate or Advanced to learn Obedience + species trainable")
        roam = (race.findtext("roamMtbDays") or "").strip()
        if not roam:
            bad.append(f"{dn} lacks <roamMtbDays> (must be a pen animal per pen_holds and R_COMMAND_LEAVES_PEN)")
        specials = [(li.text or "").strip() for li in race.findall("specialTrainables/li")]
        if spec["trainable"] not in specials:
            bad.append(f"{dn} specialTrainables={specials} lacks {spec['trainable']}")
        if "Dig" in specials:
            bad.append(f"{dn} carries Odyssey's Dig trainable (violates R_NO_VANILLA_DIG)")

        # Utility comp must be attached with matching role.
        comps = [li for li in td.findall("comps/li") if (li.get("Class") or "").endswith("CompProperties_UtilityCreature")]
        if len(comps) != 1:
            bad.append(f"{dn} carries {len(comps)} CompProperties_UtilityCreature comps, expected 1")
        elif (comps[0].findtext("role") or "").strip() != spec["role"]:
            bad.append(f"{dn} comp role={(comps[0].findtext('role') or '').strip()!r}, expected {spec['role']!r}")

        # Digger carries FlowWorks' RM_DigsBareHanded (no shovel ever required).
        exts = [li.get("Class") or "" for li in td.findall("modExtensions/li")]
        has_bare = any(c.endswith("RM_DigsBareHanded") for c in exts)
        if spec["bare_handed"] and not has_bare:
            bad.append(f"{dn} lacks RimMandrake.FlowWorks.RM_DigsBareHanded modExtension")

        # Stat RM_UtilityWorkSpeed present and >= 8.0 (derived from C_SPEED).
        stat_val = (td.findtext("statBases/RM_UtilityWorkSpeed") or "").strip()
        try:
            sv = float(stat_val)
            if sv < 8.0:
                bad.append(f"{dn} RM_UtilityWorkSpeed={sv} < 8.0 (C_SPEED requires > 2x skill-20 colonist)")
        except ValueError:
            bad.append(f"{dn} missing numeric statBases/RM_UtilityWorkSpeed (got {stat_val!r})")

        # Wildness must be tameable (< 1.0).
        wild_val = (td.findtext("statBases/Wildness") or "").strip()
        try:
            wv = float(wild_val)
            if not (0.0 < wv < 1.0):
                bad.append(f"{dn} Wildness={wv} must be strictly between 0 and 1 (tameable)")
        except ValueError:
            bad.append(f"{dn} missing numeric Wildness")

        # PawnKindDef present and references race.
        cases += 1
        if dn not in pawn_kinds:
            bad.append(f"missing PawnKindDef {dn}")
        else:
            pk, _ = pawn_kinds[dn]
            if (pk.findtext("race") or "").strip() != dn:
                bad.append(f"PawnKindDef {dn} race={(pk.findtext('race') or '').strip()!r} != {dn}")
            stages = pk.findall("lifeStages/li")
            if len(stages) < 3:
                bad.append(f"PawnKindDef {dn} has {len(stages)} lifeStages, expected >= 3")

    # 2. Check both new TrainableDefs: specialTrainable=true, prerequisite Obedience, listPriority < 1000 (after Obedience).
    for dn, spec in SPECIES.items():
        tname = spec["trainable"]
        cases += 1
        if tname not in trainables:
            bad.append(f"missing TrainableDef {tname}")
            continue
        tr, _ = trainables[tname]
        if (tr.findtext("specialTrainable") or "").strip().lower() != "true":
            bad.append(f"TrainableDef {tname} must set <specialTrainable>true</specialTrainable>")
        prereqs = [(li.text or "").strip() for li in tr.findall("prerequisites/li")]
        if "Obedience" not in prereqs:
            bad.append(f"TrainableDef {tname} prerequisites={prereqs} must include Obedience")
        try:
            prio = int((tr.findtext("listPriority") or "").strip())
            if not (0 < prio < 1000):
                bad.append(f"TrainableDef {tname} listPriority={prio} must sit after Obedience (1000) and above 0")
        except ValueError:
            bad.append(f"TrainableDef {tname} missing integer listPriority")

    # 3. Check custom StatDef, JobDefs, and ThinkTreeDef.
    cases += 1
    if "RM_UtilityWorkSpeed" not in stat_defs:
        bad.append("missing StatDef RM_UtilityWorkSpeed")
    for jn in ("RM_FellTreeAnimal", "RM_DigPitAnimal", "RM_MineRockAnimal", "RM_RefillPitAnimal", "RM_PlantSaplingAnimal"):
        cases += 1
        if jn not in job_defs:
            bad.append(f"missing JobDef {jn}")
    cases += 1
    if not any((tt.findtext("insertTag") or "").strip() == "Animal_PreWander" for tt, _ in think_trees.values()):
        bad.append("missing ThinkTreeDef inserting at Animal_PreWander")

    # 4. Check biome roster XML elements if any roster patches exist (one biome per species, XML element parsing).
    if os.path.isdir(PATCHES):
        biome_hits = {dn: [] for dn in SPECIES}
        for path in sorted(glob.glob(os.path.join(PATCHES, "**", "*.xml"), recursive=True)):
            try:
                root = ET.parse(path).getroot()
            except ET.ParseError as e:
                bad.append(f"Patch XML parse error {os.path.relpath(path, HERE)}: {e}")
                continue
            for op in root.iter("Operation"):
                xp = (op.findtext("xpath") or "").strip()
                if "wildAnimals" not in xp:
                    continue
                val = op.find("value")
                if val is None:
                    continue
                selector = re.fullmatch(r'Defs/BiomeDef\[defName="([^"]+)"\]/wildAnimals', xp)
                for child in val:
                    if child.tag in biome_hits:
                        if not selector:
                            bad.append(f"{child.tag} has unsupported wildAnimals selector {xp!r}")
                            continue
                        biome_hits[child.tag].append((os.path.relpath(path, HERE), selector.group(1)))
                        try:
                            weight = float(child.text or "")
                        except ValueError:
                            weight = 0
                        if not math.isfinite(weight) or weight <= 0:
                            bad.append(f"{child.tag} has invalid spawn weight {child.text!r} in {xp}")
        for dn, hits in biome_hits.items():
            cases += 1
            if len(hits) > 1:
                bad.append(f"{dn} appears in {len(hits)} biome wildAnimals patches (one biome per animal): {hits}")
    else:
        biome_hits = {dn: [] for dn in SPECIES}

    # 5. two_beasts / inv_two_new_species: each species lives wild in exactly ONE home biome, and that home is one of
    #    our own BiomeDefs (biome_rulings.md: never point our own content at a donor def). In-game visit 1 of Stage 6
    #    read no home at all for either species.
    own_biomes = {}
    for path in glob.glob(os.path.join(HERE, "..", "*", "Defs", "**", "*.xml"), recursive=True):
        try:
            for bd in ET.parse(path).getroot().iter("BiomeDef"):
                if bd.findtext("defName"):
                    own_biomes[bd.findtext("defName").strip()] = bd
        except ET.ParseError:
            continue
    for dn, hits in biome_hits.items():
        cases += 1
        if len(hits) != 1:
            bad.append(f"{dn} has {len(hits)} home biomes in wildAnimals patches; exactly one is owed: {hits}")
            continue
        _, home_name = hits[0]
        if home_name not in own_biomes:
            bad.append(f"{dn}'s home {home_name} is not one of our own BiomeDefs")
            continue
        # The patch is success=Always, so a home biome with no <wildAnimals> node takes the add silently and the
        # species never spawns wild; a home with no positive animalDensity spawns no wild animal at all.
        home = own_biomes[home_name]
        if home.find("wildAnimals") is None:
            bad.append(f"{dn}'s home {home_name} has no <wildAnimals> node; the Always patch would add nothing")
        try:
            density = float((home.findtext("animalDensity") or "").strip())
        except ValueError:
            density = 0.0
        if not math.isfinite(density) or density <= 0:
            bad.append(f"{dn}'s home {home_name} has no positive animalDensity; no wild animal spawns there")

    print(f"METRICS[species_defs]: cases_read={cases} worst_faults={len(bad)} limit=0")
    for line in bad:
        print("FAIL:", line, file=sys.stderr)
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
