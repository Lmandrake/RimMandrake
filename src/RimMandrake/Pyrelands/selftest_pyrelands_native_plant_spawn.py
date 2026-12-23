#!/usr/bin/env python3
"""T_NATIVE_PLANT_SPAWN_OFFLINE (Pyrelands; owner, 2026-12-05).

His words: "No, plants spawn only natively in their own biomes. However, players can learn to plant them or transfer them
into other biomes if the conditions are right." (On a non-Pyrelands map he had seen scorch fruit form: "They should ONLY
happen in the Pyrelands".)

A static read of the shipped source (C# comments stripped), in two halves:
  spawn   every production method that makes a Pyrelands plant (a ThingMaker.MakeThing / GenSpawn.Spawn in a method that
          names an RM_FE_Plant_ def) is in CENSUS below; a new one, or one gone, is a failure until the census is read again.
          Each is one of:
            gated    the spawn reads the biome's data, RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome), through the kernel
                     RM_FireEcoKernel.NativePlantSpawn, before it makes any plant (the fire's scorch-fruit roll, yesterday's fire)
            genstep  a GenStep whose GenStepDef only RM_Pyrelands lists in extraGenSteps, and that no other C# calls: vanilla
                     runs a biome's extraGenSteps only on that biome's maps (the green ring by the water)
            home     the method refuses any map whose biome is not RM_Pyrelands (the wild-plant allowlist's proof)
          Biome defs and wildPlants patches keep vanilla wild spawning in the home biome.
          The traits patch sets nativeFirePlants true on RM_Pyrelands, and the accessor reads the trait, not a defName.
  living  a pod that exists on another map (a player planted or carried it) still grows and yields: the pod's def keeps a
          harvest (harvestedThingDef, harvestYield > 0, growDays > 0) and names no biome; no production method that names
          the pod, its yield or its class reads a biome, outside the gated spawns; no Harmony patch on Plant growth
          (typeof(Plant) / typeof(PlantUtility)) reads a biome.
Every planted fault (in memory, on a copy of the read texts) must go red and the clean copy stay green.

Range: the static text of the shipped source and defs. Left out: the live game (sc_scorchfruit owns the home map; a foreign
map's fire is the UNRUN live look of RIMMANDRAKE_FIX_SCORCH_FRUIT_GROWS_ONLY_IN_PYRELANDS_BIOME); creatures (a list only,
by his ruling of 2026-12-05).
Run: python3 <this file>      exit 0 = PASS, 1 = FAIL
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
SOURCE = os.path.join(HERE, "Source")
DEFS = os.path.join(HERE, "Defs")
PATCHES = os.path.join(HERE, "Patches")
TRAITS_PATCH = "Patches/RM_Pyrelands_BiomeTraits.xml"
POD_DEF_FILE = "Defs/ThingDefs_ScorchFruit/ScorchFruit.xml"
POD = "RM_FE_Plant_ScorchFruit"
NATIVE_PLANTS = {POD, "RM_FE_Plant_EmberGrass", "RM_FE_Plant_Quickgrass"}
POD_NAMES = re.compile(r"RM_FE_Plant_ScorchFruit|RM_FE_ScorchFruitYield|Plant_ScorchFruitPod")
BIOME_READ = re.compile(r"\.Biome\b|\bBiomeAt\(|\bBiomeDef\b|RM_PyrelandsBiomeTraits|NativeFirePlants")
SPAWN = re.compile(r"GenSpawn\.Spawn\(|ThingMaker\.MakeThing\(")
GATE = r"RM_FireEcoKernel\.NativePlantSpawn\(\s*%s\s*,\s*%sRM_PyrelandsBiomeTraits\.NativeFirePlants\(\s*map\.Biome\s*\)\s*\)"

# (file, class, method) -> kind. The census of 2026-12-05 (four methods made a Pyrelands plant); 1.0.1 added the fifth.
CENSUS = {
    ("FireEcologyHook.cs", "Patch_FireTick_AshAndScorchFruit", "Postfix"): "gated_fire_roll",
    ("PyrelandsFireFront.cs", "PyrelandsYesterdayFire", "Lay"): "gated_early_return",
    ("MapComponent_BurnLine.cs", "MapComponent_BurnLine", "BearRiteFruitNow"): "gated_early_return",
    ("GenStep_PyrelandsStandingWater.cs", "GenStep_PyrelandsGreenRing", "Generate"): "genstep",
    ("WildPlantAllowlist.cs", "RM_WildPlantAllowlistProof", "ProofMixedPatch"): "home",
}
HDR = re.compile(r"(?:(?:public|private|internal|protected|static|override|virtual|sealed|unsafe)\s+)+"
                 r"[\w<>\[\],.?]+\s+(\w+)\s*\([^;{}]*\)\s*\{")
CLS = re.compile(r"\bclass\s+(\w+)[^{;]*\{")


def strip_comments(cs):
    cs = re.sub(r"/\*.*?\*/", "", cs, flags=re.S)
    return re.sub(r"//[^\n]*", "", cs)


def _close(s, i):
    """Index just past the brace block whose '{' is at s[i-1]."""
    depth = 1
    while depth and i < len(s):
        depth += (s[i] == "{") - (s[i] == "}")
        i += 1
    return i


def methods(cs):
    """[(outermost-to-innermost enclosing class name, method name, body text)] of a comment-stripped C# file."""
    spans = [(m.group(1), m.start(), _close(cs, m.end())) for m in CLS.finditer(cs)]
    out = []
    for m in HDR.finditer(cs):
        if m.group(1) in ("if", "for", "foreach", "while", "switch", "using", "lock", "catch"):
            continue
        inner = [c for c in spans if c[1] < m.start() < c[2]]
        cls = min(inner, key=lambda c: c[2] - c[1])[0] if inner else "?"
        out.append((cls, m.group(1), cs[m.start():_close(cs, m.end())]))
    return out


def read_all():
    cs, xml = {}, {}
    for root, _, files in os.walk(SOURCE):
        for f in files:
            if f.endswith(".cs"):
                p = os.path.join(root, f)
                with open(p, encoding="utf-8-sig") as fh:
                    cs[os.path.relpath(p, SOURCE).replace(os.sep, "/")] = fh.read()
    for base in (DEFS, PATCHES):
        for root, _, files in os.walk(base):
            for f in files:
                if f.endswith(".xml"):
                    p = os.path.join(root, f)
                    with open(p, encoding="utf-8-sig") as fh:
                        xml[os.path.relpath(p, HERE).replace(os.sep, "/")] = fh.read()
    return {"cs": cs, "xml": xml}


def _call_args(s, i):
    """Top-level arguments of the call whose '(' is at s[i]."""
    d, start, args = 0, i + 1, []
    for j in range(i, len(s)):
        c = s[j]
        if c in "([{":
            d += 1
        elif c in ")]}":
            d -= 1
            if d == 0:
                args.append(s[start:j].strip())
                return [re.sub(r"\s+", " ", a) for a in args]
        elif c == "," and d == 1:
            args.append(s[start:j].strip())
            start = j + 1
    return None


def _gated_fire_roll(body):
    errs = []
    m = re.search(r"bool\s+(\w+)\s*=\s*" + GATE % (r"RM_PyrelandsSettings\.scorchFruitEnabled", r"usable\s*&&\s*"), body)
    if not m:
        return ["the fire's scorch-fruit roll does not read the biome's nativeFirePlants through "
                "RM_FireEcoKernel.NativePlantSpawn(scorchFruitEnabled, usable && ...NativeFirePlants(map.Biome))"]
    v = m.group(1)
    k = body.find("RM_FireEcoKernel.FireTickMayRoll(")
    args = _call_args(body, k + len("RM_FireEcoKernel.FireTickMayRoll")) if k >= 0 else None
    if not args or len(args) != 6 or args[2] != v:
        errs.append("the fire tick's FireTickMayRoll is not fed the native gate %s as its fruit argument (got %r)" % (v, args))
    if not re.search(r"if\s*\(\s*%s\s*\)\s*\{\s*ash\s*=\s*ash\s*\?\?" % v, body):
        errs.append("the fruit roll's block is not guarded by the native gate %s" % v)
    if len(re.findall(r"RM_PyrelandsSettings\.scorchFruitEnabled", body)) != 1:
        errs.append("the fire tick reads scorchFruitEnabled outside the native gate (an ungated fruit path)")
    if body.find("ThingMaker.MakeThing(") < m.end():
        errs.append("the fire tick makes a plant before its native gate")
    return errs


def _gated_early_return(body):
    m = re.search(r"if\s*\(\s*!\s*" + GATE % ("true", "") + r"\s*\)\s*return(?:\s+0)?\s*;", body)
    if not m:
        return ["the method does not return before its plants on a biome without nativeFirePlants "
                "(if (!RM_FireEcoKernel.NativePlantSpawn(true, RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome))) return;)"]
    first = min([x.start() for x in SPAWN.finditer(body)] or [len(body)])
    if first < m.start():
        return ["the method makes a plant before its native gate"]
    return []


def _genstep(cls, d):
    errs = []
    gdefs = []
    for f, text in d["xml"].items():
        for gm in re.finditer(r"<GenStepDef\b.*?</GenStepDef>", re.sub(r"<!--.*?-->", "", text, flags=re.S), re.S):
            if re.search(r'Class="[\w.]*\b%s"' % cls, gm.group(0)):
                dn = re.search(r"<defName>\s*(\w+)\s*</defName>", gm.group(0))
                if dn:
                    gdefs.append(dn.group(1))
    if not gdefs:
        return ["genstep %s: no GenStepDef names it" % cls]
    for g in gdefs:
        homes = []
        for f, text in d["xml"].items():
            body = re.sub(r"<!--.*?-->", "", text, flags=re.S)
            for hit in re.finditer(r"<li>\s*%s\s*</li>" % g, body):
                biome = None
                for bm in re.finditer(r"<BiomeDef\b.*?</BiomeDef>", body, re.S):
                    if bm.start() < hit.start() < bm.end():
                        dn = re.search(r"<defName>\s*(\w+)\s*</defName>", bm.group(0))
                        biome = dn.group(1) if dn else "?"
                homes.append((f, biome))
        if not homes or any(b != "RM_Pyrelands" for _, b in homes):
            errs.append("genstep %s (%s) is listed outside RM_Pyrelands's extraGenSteps: %r" % (g, cls, homes))
    for f, text in d["cs"].items():
        t = strip_comments(text)
        if re.search(r"\b%s\b" % cls, t) and not re.search(r"\bclass\s+%s\b" % cls, t):
            errs.append("genstep %s is called from C# (%s): a runtime path can reach a foreign map" % (cls, f))
    return errs


def _home(body):
    if not re.search(r"map\.Biome\.defName\s*!=\s*\"RM_Pyrelands\"\s*\)\s*return\b", body):
        return ["the method no longer refuses a map whose biome is not RM_Pyrelands"]
    return []


def _wild_plant_errors(files):
    """Find foreign wild plant registrations in biome defs and patch payloads."""
    errors = []
    for path, text in files.items():
        try:
            root = ET.fromstring(text)
        except ET.ParseError as exc:
            errors.append("spawn: %s does not parse: %s" % (path, exc))
            continue
        for biome in root.iter("BiomeDef"):
            names = {entry.tag for entry in biome.findall("wildPlants/*")} & NATIVE_PLANTS
            if names and (biome.findtext("defName") or "").strip() != "RM_Pyrelands":
                errors.append("spawn: %s registers %s in foreign wildPlants" % (path, ", ".join(sorted(names))))
        for op in root.iter():
            xpath = (op.findtext("xpath") or "").strip()
            value = op.find("value")
            if value is None or not xpath:
                continue
            entries = value.findall("./wildPlants/*")
            if re.search(r"\bwildPlants\b", xpath):
                entries += list(value.iter())
            names = {entry.tag for entry in entries} & NATIVE_PLANTS
            home = re.fullmatch(r"""Defs/BiomeDef\[\s*defName\s*=\s*(['"])RM_Pyrelands\1\s*\](?:/wildPlants(?:/\w+)?)?""", xpath)
            if names and not home:
                errors.append("spawn: %s patches %s into wildPlants at %s" % (path, ", ".join(sorted(names)), xpath))
    return errors


def check(d):
    """-> (errors, cases read)."""
    errs, cases = [], 0
    cs = {k: strip_comments(v) for k, v in d["cs"].items()}
    found = {}
    for f, text in sorted(cs.items()):
        if f.startswith("SelfTest/"):
            continue
        for cls, meth, body in methods(text):
            if SPAWN.search(body) and "RM_FE_Plant_" in body:
                found[(os.path.basename(f), cls, meth)] = body
    for key in sorted(set(found) | set(CENSUS)):
        cases += 1
        kind = CENSUS.get(key)
        if kind is None:
            errs.append("spawn: %s %s.%s makes a Pyrelands plant and is not in the census" % key)
            continue
        if key not in found:
            errs.append("spawn: census row %s %s.%s no longer makes a Pyrelands plant (read the census again)" % key)
            continue
        body = found[key]
        sub = {"gated_fire_roll": lambda: _gated_fire_roll(body), "gated_early_return": lambda: _gated_early_return(body),
               "genstep": lambda: _genstep(key[1], d), "home": lambda: _home(body)}[kind]()
        errs += ["spawn: %s %s.%s: %s" % (key + (e,)) for e in sub]
    # The trait: declared, read by its accessor (not a defName), set true for RM_Pyrelands.
    cases += 1
    gate = cs.get("PyrelandsMechanicsGate.cs", "")
    if not re.search(r"public\s+bool\s+nativeFirePlants\s*;", gate):
        errs.append("spawn: RM_PyrelandsBiomeTraits declares no nativeFirePlants field")
    if not re.search(r"public\s+static\s+bool\s+NativeFirePlants\(\s*BiomeDef\s+biome\s*\)\s*=>\s*Of\(\s*biome\s*\)\?\."
                     r"nativeFirePlants\s*\?\?\s*false\s*;", gate):
        errs.append("spawn: NativeFirePlants(BiomeDef) does not read the biome's own trait (Of(biome)?.nativeFirePlants ?? false)")
    kern = cs.get("Kernel/RM_FireEcoKernel.cs", "")
    # A conjunction gives true only for (true, true) in the kernel's four-case truth table.
    if not re.search(r"\bstatic\s+bool\s+NativePlantSpawn\(\s*bool\s+(\w+)\s*,\s*bool\s+(\w+)\s*\)"
                     r"\s*=>\s*(?:\1\s*&&\s*\2|\2\s*&&\s*\1)\s*;", kern):
        errs.append("spawn: NativePlantSpawn must require both the spawn switch and the biome trait")
    patch = re.sub(r"<!--.*?-->", "", d["xml"].get(TRAITS_PATCH, ""), flags=re.S)
    if 'defName="RM_Pyrelands"' not in patch or not re.search(r"<nativeFirePlants>\s*true\s*</nativeFirePlants>", patch):
        errs.append("spawn: %s does not set nativeFirePlants true on RM_Pyrelands" % TRAITS_PATCH)
    for f, text in d["xml"].items():
        if f != TRAITS_PATCH and re.search(r"<nativeFirePlants>\s*true", re.sub(r"<!--.*?-->", "", text, flags=re.S)):
            errs.append("spawn: %s gives another def nativeFirePlants" % f)
    cases += 1
    errs.extend(_wild_plant_errors(d["xml"]))
    # Living: the pod's def keeps its harvest and names no biome.
    cases += 1
    try:
        root = ET.fromstring(d["xml"].get(POD_DEF_FILE, "<Defs/>"))
    except ET.ParseError as e:
        root = ET.fromstring("<Defs/>")
        errs.append("living: %s does not parse: %s" % (POD_DEF_FILE, e))
    pod = next((t for t in root.iter("ThingDef") if (t.findtext("defName") or "").strip() == POD), None)
    if pod is None:
        errs.append("living: no ThingDef %s in %s" % (POD, POD_DEF_FILE))
    else:
        def num(tag):
            try:
                return float((pod.findtext("plant/" + tag) or "").strip())
            except ValueError:
                return None
        if not (num("harvestYield") or 0) > 0:
            errs.append("living: the pod yields nothing (plant/harvestYield %r)" % pod.findtext("plant/harvestYield"))
        if not (pod.findtext("plant/harvestedThingDef") or "").strip():
            errs.append("living: the pod has no plant/harvestedThingDef")
        if not (num("growDays") or 0) > 0:
            errs.append("living: the pod has no growDays")
        if pod.find("plant/wildBiomes") is not None or re.search(r"biome", ET.tostring(pod, encoding="unicode"), re.I):
            errs.append("living: the pod's def names a biome")
    # Living: no code of ours puts a biome on a pod's life.
    for f, text in sorted(cs.items()):
        if f.startswith("SelfTest/"):
            continue
        for cls, meth, body in methods(text):
            if not POD_NAMES.search(body) and cls != "Plant_ScorchFruitPod":
                continue
            if (os.path.basename(f), cls, meth) in CENSUS:
                continue
            cases += 1
            m = BIOME_READ.search(body)
            if m:
                errs.append("living: %s %s.%s names the pod and reads a biome (%r): a pod on another map would not live"
                            % (os.path.basename(f), cls, meth, m.group(0)))
        if re.search(r"typeof\(\s*(?:Plant|PlantUtility)\s*\)", text):
            cases += 1
            m = BIOME_READ.search(text)
            if m:
                errs.append("living: %s patches Plant growth and reads a biome (%r)" % (f, m.group(0)))
    return errs, cases


def mutate(d, kind, f, old, new):
    m = {"cs": dict(d["cs"]), "xml": dict(d["xml"])}
    src = m[kind].get(f)
    if src is None:
        if old != "":
            return None
        m[kind][f] = new
        return m
    if old not in src:
        return None
    m[kind][f] = src.replace(old, new, 1)
    return m


NATIVE_ROLL = "usable && RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome)"
LAY_GATE = "if (!RM_FireEcoKernel.NativePlantSpawn(true, RM_PyrelandsBiomeTraits.NativeFirePlants(map.Biome))) return;"
MUTANTS = [
    ("the kernel allows native spawns whenever enabled", "cs", "Kernel/RM_FireEcoKernel.cs",
     "=> spawnOn && biomeIsHome;", "=> spawnOn;"),
    ("vanilla wild plants grow scorch-fruit in TemperateForest", "xml", "Patches/ZZ_foreign_wild_plants.xml", "",
     '<Patch><Operation Class="PatchOperationAdd"><xpath>Defs/BiomeDef[defName="TemperateForest"]/wildPlants</xpath>'
     '<value><RM_FE_Plant_ScorchFruit>1</RM_FE_Plant_ScorchFruit></value></Operation></Patch>'),
    ("the fire's fruit roll back on the switch alone (the reported defect)", "cs", "FireEcologyHook.cs", NATIVE_ROLL, "usable"),
    ("the fruit block guarded by the switch, not the gate", "cs", "FireEcologyHook.cs",
     "if (fruitNative)", "if (RM_PyrelandsSettings.scorchFruitEnabled)"),
    ("FireTickMayRoll fed the switch as its fruit argument", "cs", "FireEcologyHook.cs",
     "RM_FireEcoKernel.FireTickMayRoll(PyrelandsMechanicsGate.On, false,\n                        fruitNative,",
     "RM_FireEcoKernel.FireTickMayRoll(PyrelandsMechanicsGate.On, false,\n                        RM_PyrelandsSettings.scorchFruitEnabled,"),
    ("yesterday's fire lays its plants with no native gate", "cs", "PyrelandsFireFront.cs", LAY_GATE, ""),
    ("yesterday's fire gates only the pods, after the sprouts", "cs", "PyrelandsFireFront.cs",
     LAY_GATE, "if (map == null) return;"),
    ("the accessor reads a defName", "cs", "PyrelandsMechanicsGate.cs",
     "Of(biome)?.nativeFirePlants ?? false;", "biome?.defName == \"RM_Pyrelands\";"),
    ("the traits patch drops nativeFirePlants", "xml", TRAITS_PATCH,
     "<nativeFirePlants>true</nativeFirePlants>", "<nativeFirePlants>false</nativeFirePlants>"),
    ("the green ring listed on another biome", "xml", "Patches/ZZ_planted.xml", "",
     "<Patch><Defs><BiomeDef><defName>TemperateForest</defName><extraGenSteps><li>RM_FE_GreenRing</li></extraGenSteps>"
     "</BiomeDef></Defs></Patch>"),
    ("the green ring called at runtime", "cs", "MapComponent_BurnLine.cs", "public static int RearmOpeningFront()",
     "public static void Regreen(Map m) { new GenStep_PyrelandsGreenRing().Generate(m, default); }\n"
     "        public static int RearmOpeningFront()"),
    ("a new, uncensused grass spawn", "cs", "PyrelandsAshField.cs", "public override void ExposeData()",
     "public void Sow(IntVec3 c) { GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(\"RM_FE_Plant_EmberGrass\")), c, map); }\n"
     "        public override void ExposeData()"),
    ("the pod refuses to live off its home biome", "cs", "FireEcologyHook.cs", "if (Destroyed) return;",
     "if (Destroyed || !RM_PyrelandsBiomeTraits.NativeFirePlants(Map.Biome)) return;"),
    ("the pod yields nothing", "xml", POD_DEF_FILE, "<harvestYield>5</harvestYield>", "<harvestYield>0</harvestYield>"),
    ("the pod's study gate reads the biome", "cs", "FireEcologyHook.cs", "Map map = t.Map;",
     "Map map = t.Map;\n            if (map.Biome.defName != \"RM_Pyrelands\") { __result = false; return; }"),
    ("the wet-roots growth patch reads the biome", "cs", "PyrelandsWetRoots.cs", "if (plantDef?.plant == null ||",
     "if (map.Biome == null || plantDef?.plant == null ||"),
    ("the allowlist proof stops refusing a foreign map", "cs", "WildPlantAllowlist.cs",
     "if (map.Biome == null || map.Biome.defName != \"RM_Pyrelands\") return", "if (map.Biome == null) return"),
]


def main():
    d = read_all()
    errs, cases = check(d)
    for e in errs:
        print("FAIL " + e)
    red = 0
    for what, kind, f, old, new in MUTANTS:
        m = mutate(d, kind, f, old, new)
        if m is None:
            print("FAIL mutant %r: its anchor %r is not in %s (the mutant cannot be planted)" % (what, old[:70], f))
            errs.append("mutant not planted")
            continue
        merrs, _ = check(m)
        if merrs:
            red += 1
        else:
            print("FAIL mutant %r stayed green" % what)
            errs.append("mutant green")
    print("T_NATIVE_PLANT_SPAWN_OFFLINE: worst %d failure(s), limit 0; %d cases read; %d of %d mutants red"
          % (len(errs), cases, red, len(MUTANTS)))
    if errs:
        print("FAIL")
        return 1
    print("PASS: every Pyrelands plant spawn is native to its biome (gated on its data, its own genstep, or the home map); "
          "a pod elsewhere keeps its growth and yield; %d of %d mutants red, the clean copy green" % (red, len(MUTANTS)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
