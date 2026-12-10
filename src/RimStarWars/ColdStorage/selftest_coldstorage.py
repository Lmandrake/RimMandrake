#!/usr/bin/env python3
"""selftest_coldstorage.py -- build and run the C# selftest of the cold storage engine (mandrake.rsw.coldstorage).

    python3 src/RimStarWars/ColdStorage/selftest_coldstorage.py   (exit 0 = clean)

Source/SelfTest/Program.cs compiles the REAL Source/Kernel/ColdStorageKernel.cs and checks it against the shipped
Assembly-CSharp's GenTemperature.RotRateAtTemperature: rot per tick for each unit type, the temperature an item
on a unit reads, and every engine switch off giving vanilla rot at room temperature
(COLD_STORAGE_ENGINE_BUILD_CLIMATE_COMP). dotnet.exe is Windows-native, so the project is staged on D: by
Utils/winbuild.stage_build and run with `dotnet run --no-build`. No dotnet.exe -> exit 2, UNMEASURED.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "src", "RimMandrake", "Utils"))
CSPROJ = os.path.join(HERE, "Source", "SelfTest", "RimMandrakeColdStorage.SelfTest.csproj")
DOTNET = ("/mnt/c/Users/Mandrake/.dotnet/dotnet.exe", "/mnt/c/Program Files/dotnet/dotnet.exe")


def static_checks():
    """Source-level pins the C# selftest cannot see. Returns a list of failure strings."""
    import re
    import xml.etree.ElementTree as ET
    fails = []
    # A class holding a static Texture2D/Material loaded at class init must be [StaticConstructorOnStartup], else
    # its cctor may run off the main thread (map load/gen are async long events) and DevMode warns every startup.
    src = os.path.join(HERE, "Source")
    for dirpath, dirnames, files in os.walk(src):
        dirnames[:] = [d for d in dirnames if d not in ("SelfTest", "obj", "bin")]
        for f in files:
            if not f.endswith(".cs"):
                continue
            path = os.path.join(dirpath, f)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if re.search(r"static\s+readonly\s+(Texture2D|Material)\b", text) and "[StaticConstructorOnStartup]" not in text:
                fails.append("%s: static Texture2D/Material field without [StaticConstructorOnStartup]" % os.path.relpath(path, HERE))
    # LWM.DeepStorage.Properties is a CompProperties (LWM's own Deep_Storage.xml puts it under <comps>);
    # under <modExtensions> it is a load error and the unit gets no deep storage.
    lwm = os.path.join(HERE, "Patches", "ColdStorage_LWMDeepStorage.xml")
    root = ET.parse(lwm).getroot()
    found = 0
    for parent in root.iter():
        for li in parent.findall("li"):
            if li.get("Class") == "LWM.DeepStorage.Properties":
                found += 1
                if parent.tag != "comps":
                    fails.append("%s: LWM.DeepStorage.Properties under <%s>, must be <comps>" % (os.path.basename(lwm), parent.tag))
    if found == 0:
        fails.append("%s: no LWM.DeepStorage.Properties found (instrument blind?)" % os.path.basename(lwm))
    fails += seal_static_checks(ET, re)
    fails += stasis_unlock_checks(ET)
    fails += encase_static_checks(ET, re)
    fails += cold_aging_dish_checks(ET, re)
    fails += drinks_chiller_checks(ET)
    fails += ancient_loot_checks(ET)
    fails += next_version_extras_checks(ET, re)
    fails += tier_move_checks(ET)
    return fails


def tier_move_checks(ET):
    """RIMMANDRAKE_MOVE_COLDSTORAGE_INTO_STAR_WARS_TIER pins: Cold Storage ships as one RimStarWars-tier package
    (mandrake.rsw.coldstorage, RimStarWars: Cold Storage, RSW_ defNames, cooling ladder and carbon press inside its own
    Defs/, no legacy RM packageId references)."""
    fails = []
    about = ET.parse(os.path.join(HERE, "About", "About.xml")).getroot()
    if (about.findtext("packageId") or "").strip() != "mandrake.rsw.coldstorage":
        fails.append("tier move: About.xml packageId is %r, want mandrake.rsw.coldstorage" % (about.findtext("packageId"),))
    if (about.findtext("name") or "").strip() != "RimStarWars: Cold Storage":
        fails.append("tier move: About.xml name is %r, want 'RimStarWars: Cold Storage'" % (about.findtext("name"),))
    for fname in ("RSW_CoolingUnits.xml", "RSW_CarbonFreezing.xml"):
        if not os.path.isfile(os.path.join(HERE, "Defs", fname)):
            fails.append("tier move: Defs/%s missing from ColdStorage" % fname)
        old = os.path.join(ROOT, "src", "RimStarWars", "Cuisine", "Defs", fname)
        if os.path.exists(old):
            fails.append("tier move: %s still exists in Cuisine/Defs" % fname)
    for dp, _, fs in os.walk(os.path.join(HERE, "Defs")):
        for f in sorted(fs):
            if not f.endswith(".xml"):
                continue
            for el in ET.parse(os.path.join(dp, f)).getroot():
                dn = (el.findtext("defName") or "").strip()
                if dn.startswith("RM_"):
                    fails.append("tier move: %s still defines RM_ defName %s" % (f, dn))
    return fails


VANILLA_DATA = "/mnt/c/Program Files (x86)/Steam/steamapps/common/RimWorld/Data"


def ancient_loot_checks(ET):
    """STASIS_LOCKER_BUILD_ANCIENT_COMPLEX_LOOT: the locker's generic loot route. Every prefab spawns a found grade
    (Wrecked or Kludged) of the locker, every prefab the patch adds is defined, each Add sits under a FindMod for its
    DLC, and (when the game install is readable) each target room exists in that DLC with a <prefabs> list, since an
    Add on a missing node fails."""
    fails = []
    lockers = {el.findtext("defName") for el in ET.parse(os.path.join(HERE, "Defs", "ColdStorage_StasisLockers.xml")).getroot()}
    prefabs = {}
    for el in ET.parse(os.path.join(HERE, "Defs", "ColdStorage_StasisLockerPrefabs.xml")).getroot():
        prefabs[el.findtext("defName")] = [t.tag for t in el.find("things")]
    if len(prefabs) < 2:
        return ["ancient loot: read %d locker prefabs (instrument blind?)" % len(prefabs)]
    for name, things in prefabs.items():
        if not things or any(t not in lockers or not t.endswith(("_Wrecked", "_Kludged")) for t in things):
            fails.append("ancient loot: prefab %s spawns %s, want a found grade of RSW_AncientStasisLocker" % (name, things))
    root = ET.parse(os.path.join(HERE, "Patches", "ColdStorage_AncientComplexLoot.xml")).getroot()
    adds = 0
    for op in root.findall("Operation"):
        dlc = [li.text for li in op.findall("mods/li")]
        if op.get("Class") != "PatchOperationFindMod" or len(dlc) != 1:
            fails.append("ancient loot: top-level operation must be a one-DLC PatchOperationFindMod")
            continue
        rooms_file = os.path.join(VANILLA_DATA, dlc[0], "Defs", "LayoutRoomDefs")
        vanilla = {}
        if os.path.isdir(rooms_file):
            for f in os.listdir(rooms_file):
                for el in ET.parse(os.path.join(rooms_file, f)).getroot():
                    vanilla[el.findtext("defName")] = el.find("prefabs") is not None
        for li in op.iter("li"):
            if li.get("Class") != "PatchOperationAdd":
                continue
            adds += 1
            xp = li.findtext("xpath") or ""
            room = xp.split('defName="')[-1].split('"')[0]
            if not xp.endswith("]/prefabs"):
                fails.append("ancient loot: %s Add must target the room's prefabs list" % room)
            if vanilla and not vanilla.get(room):
                fails.append("ancient loot: %s is no %s LayoutRoomDef with a <prefabs> list" % (room, dlc[0]))
            for p in li.find("value"):
                if p.tag not in prefabs:
                    fails.append("ancient loot: %s gets undefined prefab %s" % (room, p.tag))
                if not (p.findtext("minMaxRange") or "").startswith("0~"):
                    fails.append("ancient loot: %s %s minMaxRange must start at 0 (loot, not a fixture)" % (room, p.tag))
    if adds < 4:
        fails.append("ancient loot: only %d room Adds read (instrument blind?)" % adds)
    return fails


def next_version_extras_checks(ET, re):
    """RIMMANDRAKE_SWITCH_COLDSTORAGE_EXTRAS_OFF_UNTIL_NEXT pins: the six next-version extras (salt-crust, sand-dry,
    brine, evaporative crock, frost aging, drinks chiller) default off in RM_ColdStorageSettings, its ExposeData and
    its ResetToDefaults, are labelled 'next version' in Keyed/ColdStorage.xml, and keep all defs in the tree.
    Kept 0.1.0 features (methodResin and the core cooling units) stay enabled by default."""
    fails = []
    mod_cs = open(os.path.join(HERE, "Source", "RM_ColdStorageMod.cs"), encoding="utf-8").read()
    defs_cs = open(os.path.join(HERE, "Source", "ColdStorageDefs.cs"), encoding="utf-8").read()
    aging_cs = open(os.path.join(HERE, "Source", "CompColdAging.cs"), encoding="utf-8").read()
    keyed_path = os.path.join(HERE, "Languages", "English", "Keyed", "ColdStorage.xml")
    keyed_root = ET.parse(keyed_path).getroot()
    keyed = {el.tag: (el.text or "") for el in keyed_root}

    reset_m = re.search(r"public static void ResetToDefaults\(\)\s*\{([\s\S]*?)\n        \}", mod_cs)
    reset_body = reset_m.group(1) if reset_m else ""
    expose_m = re.search(r"public override void ExposeData\(\)\s*\{([\s\S]*?)\n        \}", mod_cs)
    expose_body = expose_m.group(1) if expose_m else ""
    if not reset_body or not expose_body:
        return ["next-version extras: could not parse ExposeData/ResetToDefaults in RM_ColdStorageMod.cs"]

    off_bools = ("methodSandDry", "methodBrine", "methodEvaporativeCrock", "methodSaltCrust", "methodFrostAging")
    for field in off_bools:
        if not re.search(r"public static bool %s = false;" % field, mod_cs):
            fails.append("RM_ColdStorageMod.cs: %s does not default to false" % field)
        if not re.search(r'Scribe_Values\.Look\(ref %s,\s*"%s",\s*false\)' % (field, field), expose_body):
            fails.append("RM_ColdStorageMod.cs: ExposeData default for %s is not false" % field)
        if not re.search(r"\b%s = false;" % field, reset_body):
            fails.append("RM_ColdStorageMod.cs: ResetToDefaults does not set %s = false" % field)

    # Kept 0.1.0 resin method stays on by default.
    if not re.search(r"public static bool methodResin = true;", mod_cs):
        fails.append("RM_ColdStorageMod.cs: kept methodResin must stay true by default")

    # Drinks chiller defaults into disabledUnits in field init, PostLoadInit fallback, and ResetToDefaults.
    dc_pat = r'disabledUnits = new List<string>\s*\{\s*"RSW_DrinksChiller"\s*\}'
    if not re.search(r"public static List<string> " + dc_pat, mod_cs):
        fails.append("RM_ColdStorageMod.cs: disabledUnits field does not default to containing RSW_DrinksChiller")
    if not re.search(dc_pat, reset_body):
        fails.append("RM_ColdStorageMod.cs: ResetToDefaults does not reset disabledUnits to RSW_DrinksChiller")
    if not re.search(r'disabledUnits = disabledUnits \?\? new List<string>\s*\{\s*"RSW_DrinksChiller"\s*\}', expose_body):
        fails.append("RM_ColdStorageMod.cs: ExposeData PostLoadInit does not fall back to RSW_DrinksChiller")
    for kept_unit in ("RSW_CoolingSupplyUnit", "RSW_CoolingUnit_Wall", "RSW_CoolingChamber", "RSW_CryoUnit"):
        if re.search(r"disabledUnits\s*=\s*new List<string>\s*\{[^}]*%s" % kept_unit, mod_cs):
            fails.append("RM_ColdStorageMod.cs: kept unit %s must not be in default disabledUnits" % kept_unit)

    # FrostAging gate enum, GateOpen mapping, CompColdAging guard, and Seals_Frost recipes.
    if not re.search(r"\bFrostAging\b", defs_cs):
        fails.append("ColdStorageDefs.cs: ColdStorageGate enum lacks FrostAging")
    if not re.search(r"case ColdStorageGate\.FrostAging:\s*return methodFrostAging;", mod_cs):
        fails.append("RM_ColdStorageMod.cs: GateOpen does not map ColdStorageGate.FrostAging to methodFrostAging")
    if "RM_ColdStorageSettings.methodFrostAging" not in aging_cs:
        fails.append("CompColdAging.cs: does not check RM_ColdStorageSettings.methodFrostAging")

    frost_root = ET.parse(os.path.join(HERE, "Defs", "Seals", "Seals_Frost.xml")).getroot()
    frost_recipes = {d.findtext("defName"): d for d in frost_root if d.tag == "RecipeDef"}
    for rname in ("RSW_WrapFrostCureMeat", "RSW_WrapFrostCureRoe"):
        rec = frost_recipes.get(rname)
        if rec is None:
            fails.append("Seals_Frost.xml: missing recipe %s" % rname)
            continue
        gates = [li.findtext("gate") for li in rec.findall("modExtensions/li") if li.get("Class") == GATE_EXT]
        if "FrostAging" not in gates:
            fails.append("Seals_Frost.xml: %s lacks ColdStorageGateExtension gate FrostAging" % rname)

    # All six next-version switches are labelled "next version" in Keyed/ColdStorage.xml.
    nv_keys = (
        "RM_ColdStorage_SettingSandDry",
        "RM_ColdStorage_SettingBrine",
        "RM_ColdStorage_SettingCrock",
        "RM_ColdStorage_SettingSaltCrust",
        "RM_ColdStorage_SettingFrostAging",
        "RM_ColdStorage_SettingUnitBuildableNextVersion",
    )
    for k in nv_keys:
        if k not in keyed:
            fails.append("Keyed/ColdStorage.xml: missing key %s" % k)
        elif "next version" not in keyed[k].lower():
            fails.append("Keyed/ColdStorage.xml: %s (%r) is not labelled 'next version'" % (k, keyed[k]))
    for src_name, src_text in (("RM_ColdStorageMod.cs", mod_cs), ("CompColdAging.cs", aging_cs)):
        for key in sorted(set(re.findall(r'"(RM_ColdStorage_\w+)"\.Translate', src_text))):
            if key not in keyed:
                fails.append("%s: key %s missing from Keyed/ColdStorage.xml" % (src_name, key))
    return fails


def drinks_chiller_checks(ET):
    """COLD_STORAGE_CHAMBER_BUILD_DRINKS_CHILLER pins. The drinks chiller is the cooling chamber with a drinks filter
    and a 4 C start: chamber and chiller are siblings under the abstract RSW_CoolingChamberBase, MayRequire'd on Cold
    Storage, with the same range, detents and fuel option; the chiller starts on a detent, and every non-vanilla filter
    entry is MayRequire'd on the mod that ships it.
    DRINKS_CHILLER_FIX_COMPS_DROP_STYLEABLE: no def on either chain may restate <comps Inherit="False">, which would
    drop vanilla ShelfBase's CompProperties_Styleable (and any comp other mods patch onto the shelf parents); each def
    resolves to the shared power/flick/breakdown comps plus exactly one climate comp."""
    fails = []
    path = os.path.join(HERE, "Defs", "RSW_CoolingUnits.xml")
    bases = os.path.join(HERE, "Defs", "ColdStorage_Bases.xml")
    nodes = list(ET.parse(path).getroot()) + list(ET.parse(bases).getroot())
    defs = {d.findtext("defName"): d for d in nodes if d.tag == "ThingDef" and d.findtext("defName")}
    named = {d.get("Name"): d for d in nodes if d.tag == "ThingDef" and d.get("Name")}
    chamber, chiller = defs.get("RSW_CoolingChamber"), defs.get("RSW_DrinksChiller")
    if chamber is None or chiller is None:
        return ["RSW_CoolingUnits.xml: RSW_CoolingChamber or RSW_DrinksChiller missing (instrument blind?)"]
    body = named.get("RSW_CoolingChamberBase")
    if body is None or body.get("Abstract") != "True":
        fails.append("RSW_CoolingChamberBase must exist and be Abstract")
    for d in (chamber, chiller):
        if d.get("ParentName") != "RSW_CoolingChamberBase":
            fails.append("%s: ParentName %r, want RSW_CoolingChamberBase" % (d.findtext("defName"), d.get("ParentName")))
        if d.get("MayRequire") is not None:
            fails.append("%s: MayRequire %r, want None (ships inside ColdStorage)" % (d.findtext("defName"), d.get("MayRequire")))
    climate = "RimMandrake.StarWars.ColdStorage.CompProperties_StorageClimate"
    shared = {"CompProperties_Power", "CompProperties_Flickable", "CompProperties_Breakdownable"}

    def resolved(d):
        """Comp classes down the in-repo parent chain, stopping where it leaves our files (vanilla StorageShelfBase)."""
        classes, chain, node = [], [], d
        while node is not None:
            chain.append(node.get("Name") or node.findtext("defName"))
            comps = node.find("comps")
            if comps is not None:
                classes += [li.get("Class") for li in comps.findall("li")]
                if comps.get("Inherit") == "False":
                    fails.append("%s: <comps Inherit=\"False\"> drops the shelf parents' CompProperties_Styleable"
                                 % chain[-1])
                    return classes
            node = named.get(node.get("ParentName"))
        if chain[-1] != "RSW_ColdStorageUnitBase":
            fails.append("%s: parent chain %s does not reach RSW_ColdStorageUnitBase (instrument blind?)" % (chain[0], chain))
        return classes

    for d in (chamber, chiller):
        classes = resolved(d)
        if classes.count(climate) != 1 or not shared <= set(classes) or len(classes) != len(set(classes)):
            fails.append("%s resolves to comps %s; want %s plus one climate comp, no duplicates"
                         % (d.findtext("defName"), sorted(classes), sorted(shared)))
    climates = [[li for li in d.find("comps") if li.get("Class") == climate] for d in (chamber, chiller)]
    if all(len(c) == 1 for c in climates):
        a, b = climates[0][0], climates[1][0]
        for tag in ("mode", "method", "minSetpoint", "maxSetpoint", "fuelAlternative", "fuelAlternativePerDay",
                    "fuelAlternativeCapacity"):
            if a.findtext(tag) != b.findtext(tag):
                fails.append("RSW_DrinksChiller %s %r differs from the chamber's %r" % (tag, b.findtext(tag), a.findtext(tag)))
        detents = [li.text for li in b.find("detents")]
        if detents != [li.text for li in a.find("detents")]:
            fails.append("RSW_DrinksChiller detents %s differ from the chamber's" % detents)
        if b.findtext("defaultSetpoint") != "4" or "4" not in detents:
            fails.append("RSW_DrinksChiller must start on the 4 C Cool detent, got %r" % b.findtext("defaultSetpoint"))
    else:
        fails.append("chamber and chiller must each declare their own climate comp")
    flt = chiller.find("building/defaultStorageSettings/filter")
    if flt is None or chiller.find("building/defaultStorageSettings").get("Inherit") != "False":
        fails.append("RSW_DrinksChiller: needs its own defaultStorageSettings (Inherit=\"False\") with a filter")
        return fails
    entries = flt.findall("thingDefs/li") + flt.findall("categories/li")
    if len(entries) < 4:
        fails.append("RSW_DrinksChiller filter has %d entries, floor 4" % len(entries))
    for li in entries:
        name = (li.text or "").strip()
        if name in ("Beer", "Milk"):
            continue
        want = "VanillaExpanded.VBrewE" if name.startswith("VBE_") else (
            "mandrake.rsw.swbestiary" if name.startswith("RSW_") else None)
        if want is None or li.get("MayRequire") != want:
            fails.append("RSW_DrinksChiller filter %s: MayRequire %r, want %r" % (name, li.get("MayRequire"), want))
    return fails


COLD_AGING = "RimMandrake.StarWars.ColdStorage.CompProperties_ColdAging"
GATE_EXT = "RimMandrake.StarWars.ColdStorage.ColdStorageGateExtension"


def cold_aging_dish_checks(ET, re):
    """COLD_STORAGE_CUISINE_BUILD_PRESERVE_DISHES pins. Every CompColdAging names an agesInto def that exists and a
    real temperature; the Cuisine dishes ride Cold Storage classes and parents, so each is MayRequire'd on it; a
    bestiary meat is MayRequire'd on the bestiary (a missing def would be a red cross-reference error); every Cuisine
    gate names a real public static bool and settingInverted is a real field of the gate extension; the fresh pie is
    the inverted twin of the preserved one; RM_QeshraRoe is MayRequire'd on its source id mandrake.rm.bluedesert (repo
    convention: deploy rewrites folded ids to mandrake.rm.biomes in the deployed copy only)."""
    fails = []
    cuisine = os.path.join(ROOT, "src", "RimStarWars", "Cuisine")
    dishes = os.path.join(cuisine, "Defs", "RSW_PreservedDishes.xml")
    seal_dir = os.path.join(HERE, "Defs", "Seals")
    seal_files = [os.path.join(seal_dir, f) for f in sorted(os.listdir(seal_dir))]
    defined = set()
    for path in seal_files + [dishes]:
        for d in ET.parse(path).getroot():
            if d.findtext("defName"):
                defined.add(d.findtext("defName"))
    gsrc = open(os.path.join(HERE, "Source", "ColdStorageDefs.cs"), encoding="utf-8").read()
    if not re.search(r"public\s+bool\s+settingInverted\b", gsrc):
        fails.append("ColdStorageDefs.cs: ColdStorageGateExtension has no public bool settingInverted")
    settings = open(os.path.join(cuisine, "Source", "Cuisine", "CuisineSettings.cs"), encoding="utf-8").read()
    aging, inverted, bestiary = 0, 0, 0
    for path in seal_files + [dishes]:
        fname = os.path.basename(path)
        root = ET.parse(path).getroot()
        for d in root:
            name = d.findtext("defName") or d.get("Name") or "?"
            if path == dishes and "mandrake.rsw.coldstorage" not in (d.get("MayRequire") or "").split(","):
                fails.append("%s: %s %s lacks MayRequire mandrake.rsw.coldstorage" % (fname, d.tag, name))
            for li in d.iter("li"):
                if li.get("Class") == COLD_AGING:
                    aging += 1
                    into = li.findtext("agesInto")
                    if into not in defined:
                        fails.append("%s: %s ages into %r, which no seal or dish file defines" % (fname, name, into))
                    try:
                        float(li.findtext("agingDays") or "15")
                        float(li.findtext("maxTemperature") or "-25")
                    except ValueError:
                        fails.append("%s: %s CompColdAging has a non-number agingDays/maxTemperature" % (fname, name))
                if li.get("Class") == GATE_EXT and li.findtext("settingInverted") is not None:
                    inverted += 1
                    if li.findtext("settingInverted") != "true" or not li.findtext("settingField"):
                        fails.append("%s: %s settingInverted without a settingField, or not 'true'" % (fname, name))
                if (li.text or "").strip() == "RM_QeshraRoe" and li.get("MayRequire") != "mandrake.rm.bluedesert":
                    fails.append("%s: %s RM_QeshraRoe MayRequire %r, want mandrake.rm.bluedesert" % (fname, name, li.get("MayRequire")))
                if (li.text or "").strip() in ("Meat_RSW_Mynock", "RSW_Nerf_Meat", "RSW_EggRoeUnfertilized"):
                    bestiary += 1
                    if li.get("MayRequire") != "mandrake.rsw.swbestiary":
                        fails.append("%s: %s %s without MayRequire mandrake.rsw.swbestiary" % (fname, name, li.text))
            if path == dishes:
                for el in d.iter("settingField"):
                    typ, _, field = (el.text or "").strip().rpartition(":")
                    if typ != CUISINE_SETTINGS or not re.search(r"public\s+static\s+bool\s+%s\s*=" % re.escape(field), settings):
                        fails.append("%s: %s settingField %r names no public static bool of %s" % (fname, name, el.text, CUISINE_SETTINGS))
    root = ET.parse(dishes).getroot()
    pies = {d.findtext("defName"): d for d in root if d.tag == "RecipeDef" and d.get("ParentName") == "RSW_CookCarbonitePieBase"}
    fresh = pies.get("RSW_CookCarboniteNCreamPieFresh")
    if set(pies) != {"RSW_CookCarboniteNCreamPie", "RSW_CookCarboniteNCreamPieFresh"} or fresh is None \
            or fresh.findtext("modExtensions/li/settingInverted") != "true" \
            or "RSW_BlastChilledCream" not in [li.text for li in pies["RSW_CookCarboniteNCreamPie"].iter("li")]:
        fails.append("pie recipes: want the cream pie plus its inverted fresh-milk twin, found %s" % sorted(pies))
    # The VCE reskin runs only under the Cuisine setting it names: every top-level Operation (one per VCE mod since
    # 87329d67e2 added the fish-canning bill) is a FindMod whose match is a PatchOperation_CuisineSetting on a real bool.
    vce = ET.parse(os.path.join(cuisine, "Patches", "RSW_VceRationSealer.xml")).getroot()
    tops = [op for op in vce if op.tag == "Operation"]
    for op in tops:
        sw = op.find("match")
        if op.get("Class") != "PatchOperationFindMod" or sw is None \
                or sw.get("Class") != "RimMandrake.StarWars.Cuisine.PatchOperation_CuisineSetting" \
                or not re.search(r"public\s+static\s+bool\s+%s\s*=" % re.escape(sw.findtext("setting") or "?"), settings):
            fails.append("RSW_VceRationSealer.xml: a reskin operation is not a FindMod under a "
                         "PatchOperation_CuisineSetting naming a real bool")
    if not tops:
        fails.append("RSW_VceRationSealer.xml: no top-level Operation (instrument blind?)")
    if aging < 3 or inverted < 1 or bestiary < 3:
        fails.append("cold aging check: aging=%d inverted=%d bestiary=%d, want >=3/>=1/>=3 (instrument blind?)" % (aging, inverted, bestiary))
    return fails


def stasis_unlock_checks(ET):
    """COLD_STORAGE_STASIS_BUILD_RAKATAN_CHAMBERS: the chambers' unlock path is wired into systems that already exist,
    so its pins are cross-file: the Rakatan research sits in the Wrecked Machines ShipRelated restoration family, the
    Research Reinvented Analyse opportunity studies the broken grades, every grade of every line joins the Wrecked
    Machines ladder under the mod names the game matches, the Kludged/Refurbished/Original fallback rot factors follow
    the owner's grade ruling (strength 0.2/0.75/1), and the RUT V6 vault places the chambers as loot."""
    fails = []
    src = os.path.join(ROOT, "src")
    rsw = os.path.join(src, "RimStarWars", "Cuisine")
    wm = os.path.join(src, "RimMandrake", "WreckedMachines")
    rut = os.path.join(src, "RimUtinni", "StructureInjectionsRUT", "Defs", "VaultDungeons")

    def defs_by_name(path):
        out = {}
        for el in ET.parse(path).getroot():
            dn = el.findtext("defName")
            if dn:
                out[dn] = el
        return out

    def all_defnames(root_dir):
        names = set()
        for dirpath, _, files in os.walk(os.path.join(root_dir, "Defs")):
            for f in files:
                if f.endswith(".xml"):
                    names |= set(defs_by_name(os.path.join(dirpath, f)))
        return names

    def mod_name(mod_dir):
        return ET.parse(os.path.join(mod_dir, "About", "About.xml")).getroot().findtext("name")

    rsw_defs = defs_by_name(os.path.join(rsw, "Defs", "RSW_RakatanStasis.xml"))
    lockers = defs_by_name(os.path.join(HERE, "Defs", "ColdStorage_StasisLockers.xml"))
    cs_all, wm_all = all_defnames(HERE), all_defnames(wm)
    grades = ("Wrecked", "Kludged", "Refurbished", "Original")
    lines = {"RSW_AncientStasisLocker": lockers, "RSW_RakatanStasisCasket": rsw_defs, "RSW_RakatanStasisVault": rsw_defs}
    if len(rsw_defs) < 9 or len(lockers) < 4:
        fails.append("stasis unlock: read %d Rakatan / %d locker defs (instrument blind?)" % (len(rsw_defs), len(lockers)))
        return fails

    # 1. research: ShipRelated, after the cryo store and Wrecked Machines' restoration research
    proj = rsw_defs.get("RSW_RakatanStasis")
    if proj is None:
        fails.append("stasis unlock: no ResearchProjectDef RSW_RakatanStasis")
    else:
        if "ShipRelated" not in [li.text for li in proj.findall("tags/li")]:
            fails.append("stasis unlock: RSW_RakatanStasis lacks the ShipRelated tag")
        pre = {li.text: li.get("MayRequire") for li in proj.findall("prerequisites/li")}
        if "RSW_CryoStorage" not in pre or "RSW_CryoStorage" not in cs_all:
            fails.append("stasis unlock: RSW_RakatanStasis must follow RSW_CryoStorage (a ColdStorage def)")
        if pre.get("RM_WM_PowerCellRestoration") != "mandrake.rm.wreckedmachines" or "RM_WM_PowerCellRestoration" not in wm_all:
            fails.append("stasis unlock: RSW_RakatanStasis must follow RM_WM_PowerCellRestoration, MayRequire wreckedmachines")
    # 2. Research Reinvented Analyse opportunity on the broken grades
    opp = rsw_defs.get("RSW_AnalyseRakatanStasisChamber")
    if opp is None:
        fails.append("stasis unlock: no Analyse opportunity RSW_AnalyseRakatanStasisChamber")
    else:
        things = {li.text for li in opp.findall("things/li")}
        want = {"RSW_RakatanStasis%s_%s" % (k, g) for k in ("Casket", "Vault") for g in ("Wrecked", "Kludged")}
        if opp.findtext("project") != "RSW_RakatanStasis" or opp.findtext("opportunityType") != "Analyse" or things != want:
            fails.append("stasis unlock: Analyse opportunity must study %s for RSW_RakatanStasis" % sorted(want))
        if "petetimessix.researchreinvented" not in (opp.get("MayRequire") or ""):
            fails.append("stasis unlock: Analyse opportunity must MayRequire Research Reinvented")
    # 3. fallback strengths follow the grade ruling; every grade of every line exists
    want_rot = {"Kludged": 0.8, "Refurbished": 0.25, "Original": 0.0}
    for line, defs in lines.items():
        for g in grades:
            d = defs.get("%s_%s" % (line, g))
            if d is None:
                fails.append("stasis unlock: missing %s_%s" % (line, g))
                continue
            if g in want_rot:
                rot = d.findtext("comps/li/stasisRotFactor")
                if rot is None or abs(float(rot) - want_rot[g]) > 1e-6:
                    fails.append("stasis unlock: %s_%s stasisRotFactor %s, ruling says %s" % (line, g, rot, want_rot[g]))
    # 4. Wrecked Machines ladder: every grade gets its WreckedMachineGrade under the right line; FindMod names match
    for patch, mods, patch_lines in (
        (os.path.join(HERE, "Patches", "ColdStorage_WreckedMachinesLadder.xml"), [wm], ("RSW_AncientStasisLocker",)),
        (os.path.join(rsw, "Patches", "RSW_RakatanStasisLadder.xml"), [wm, HERE], ("RSW_RakatanStasisCasket", "RSW_RakatanStasisVault")),
    ):
        root = ET.parse(patch).getroot()
        named = {li.text for m in root.iter("mods") for li in m}
        for mdir in mods:
            if mod_name(mdir) not in named:
                fails.append("stasis unlock: %s FindMod never names %r" % (os.path.basename(patch), mod_name(mdir)))
        exts = {}
        for op in root.iter("li"):
            if op.get("Class") == "PatchOperationAddModExtension":
                ext = op.find("value/li")
                dn = (op.findtext("xpath") or "").split('defName="')[-1].split('"')[0]
                exts[dn] = (ext.findtext("grade"), ext.findtext("line"))
        for line in patch_lines:
            for g in grades:
                if exts.get("%s_%s" % (line, g)) != (g, line):
                    fails.append("stasis unlock: %s gives %s_%s no WreckedMachineGrade(%s, %s)"
                                 % (os.path.basename(patch), line, g, g, line))
    # 5. RUT V6 vault places the chambers as loot, MayRequire'd on both of their mods
    syms = defs_by_name(os.path.join(rut, "SymbolDefs_Vaults.xml"))
    layout = open(os.path.join(rut, "StructureLayoutDefs_Vaults.xml"), encoding="utf-8").read()
    v6 = layout[layout.find("RUT_VaultType3_FrozenRakata"):]
    placed = 0
    for name, el in syms.items():
        thing = el.findtext("thing") or ""
        if not thing.startswith("RSW_RakatanStasis"):
            continue
        placed += 1
        if thing not in rsw_defs:
            fails.append("stasis unlock: %s spawns %s, which is no Rakatan chamber def" % (name, thing))
        if set((el.get("MayRequire") or "").split(",")) != {"mandrake.rsw.cuisine", "mandrake.rsw.coldstorage"}:
            fails.append("stasis unlock: %s must MayRequire cuisine and coldstorage" % name)
        if v6.count(name) != 1:
            fails.append("stasis unlock: %s placed %d times in the V6 vault, want 1" % (name, v6.count(name)))
    if placed < 2:
        fails.append("stasis unlock: only %d Rakatan chamber symbols in the RUT vault symbols" % placed)
    fails += held_provisions_checks(ET, rut, syms)
    return fails


def held_provisions_checks(ET, rut, syms):
    """RAKATAN_STASIS_LOOT_BUILD_HELD_PROVISIONS: RUT_StasisHeldProvisions is a RUT food def, placed by a
    MayRequire'd item symbol in a LATER layout layer than the casket (so it spawns into it), and only ever on the
    cell of a Kludged casket (the one grade with a field). The V6 vault and the war lab each hold exactly one such
    stack; the war lab also places one Kludged and one Wrecked casket."""
    fails = []
    item = ET.parse(os.path.join(rut, "ThingDefs_Items_StasisProvisions.xml")).getroot()
    things = {el.findtext("defName"): el for el in item if el.tag == "ThingDef"}
    thoughts = {el.findtext("defName") for el in item if el.tag == "ThoughtDef"}
    food = things.get("RUT_StasisHeldProvisions")
    if food is None:
        return ["held provisions: no ThingDef RUT_StasisHeldProvisions"]
    doer = food.find("ingestible/outcomeDoers/li")
    if doer is None or doer.get("Class") != "RimMandrake.Utinni.StructureInjectionsRUT.IngestionOutcomeDoer_StasisHeld":
        fails.append("held provisions: the food has no IngestionOutcomeDoer_StasisHeld")
    elif doer.findtext("strange") not in thoughts:
        fails.append("held provisions: the doer's strange thought %r is not defined" % doer.findtext("strange"))
    cs = os.path.join(rut, "..", "..", "Source", "VaultDungeons", "IngestionOutcomeDoer_StasisHeld.cs")
    if not os.path.isfile(cs) or "class IngestionOutcomeDoer_StasisHeld" not in open(cs, encoding="utf-8").read():
        fails.append("held provisions: Source/VaultDungeons/IngestionOutcomeDoer_StasisHeld.cs is missing the class")
    sym = syms.get("RUT_Symbol_StasisHeldProvisions")
    if sym is None or sym.findtext("thing") != "RUT_StasisHeldProvisions":
        return fails + ["held provisions: no symbol RUT_Symbol_StasisHeldProvisions spawning the food"]
    if set((sym.get("MayRequire") or "").split(",")) != {"mandrake.rsw.cuisine", "mandrake.rsw.coldstorage"}:
        fails.append("held provisions: the symbol must MayRequire cuisine and coldstorage")
    if not (sym.findtext("maxStackSize") or "").isdigit():
        fails.append("held provisions: the symbol sets no maxStackSize (KCSG would roll up to the full stack)")
    kludged = "RUT_Symbol_RakataStasisCasket_Kludged"
    layouts = [(os.path.join(rut, "StructureLayoutDefs_Vaults.xml"), "RUT_VaultType3_FrozenRakata", {kludged: 1}),
               (os.path.join(rut, "..", "WarLab", "StructureLayoutDefs_WarLab.xml"), "RUT_WarLab_Complex",
                {kludged: 1, "RUT_Symbol_RakataStasisCasket_Wrecked": 1})]
    for path, name, want in layouts:
        el = next((d for d in ET.parse(path).getroot() if d.findtext("defName") == name), None)
        if el is None:
            fails.append("held provisions: no layout %s" % name)
            continue
        layers = [[row.text.split(",") for row in li] for li in el.find("layouts")]
        counts = {}
        for row in layers[0]:
            for v in row:
                counts[v] = counts.get(v, 0) + 1
        for s, n in want.items():
            if counts.get(s, 0) != n:
                fails.append("held provisions: %s places %s %d times, want %d" % (name, s, counts.get(s, 0), n))
        food_cells = [(k, r, c) for k, layer in enumerate(layers) for r, row in enumerate(layer)
                      for c, v in enumerate(row) if v == "RUT_Symbol_StasisHeldProvisions"]
        if len(food_cells) != 1:
            fails.append("held provisions: %s places the food %d times, want 1" % (name, len(food_cells)))
        for k, r, c in food_cells:
            if k == 0 or layers[0][r][c] != kludged:
                fails.append("held provisions: %s food at layer %d (%d,%d) is not on a Kludged casket in a later layer"
                             % (name, k + 1, r, c))
    return fails


def seal_static_checks(ET, re):
    """COLD_STORAGE_SEALS_BUILD_RESIN_SAND_BRINE / COLD_STORAGE_TARSEAL_BUILD_SUMP_VAT pins. An external "Type:field"
    setting that names no public static field reads as unreadable, and GateOpen then treats it as ON: a typo would
    silently ignore the player's switch. The Sump's tar defs ride Cold Storage parents, so each must be MayRequire'd."""
    fails = []
    sump = os.path.join(ROOT, "src", "RimMandrake", "TheSump")
    files = [os.path.join(HERE, "Defs", "Seals", f) for f in sorted(os.listdir(os.path.join(HERE, "Defs", "Seals")))]
    tar = os.path.join(sump, "Defs", "ThingDefs_Buildings", "RM_TarSealing.xml")
    files.append(tar)
    refs = 0
    for path in files:
        root = ET.parse(path).getroot()
        for tag in ("settingField", "chanceSettingField"):
            for el in root.iter(tag):
                refs += 1
                typ, _, field = (el.text or "").strip().rpartition(":")
                cls = typ.rpartition(".")[2]
                src = None
                for d in (HERE, sump):
                    for dp, dn, fs in os.walk(os.path.join(d, "Source")):
                        dn[:] = [x for x in dn if x not in ("SelfTest", "obj", "bin")]
                        for f in fs:
                            if f.endswith(".cs"):
                                t = open(os.path.join(dp, f), encoding="utf-8").read()
                                if re.search(r"class\s+%s\b" % re.escape(cls), t):
                                    src = t
                if src is None or not re.search(r"public\s+static\s+\w+\s+%s\s*=" % re.escape(field), src):
                    fails.append("%s: %s %r names no public static field" % (os.path.basename(path), tag, el.text))
        if path == tar:
            for d in root:
                if d.get("MayRequire") != "mandrake.rsw.coldstorage":
                    fails.append("RM_TarSealing.xml: %s %s lacks MayRequire mandrake.rsw.coldstorage" % (d.tag, d.findtext("defName")))
            # A crafting station heats only while worked: a CompHeatPusher on a consumeFuelOnlyWhenUsed firebox heats
            # 24/7. Building_WorkTable_HeatPush pushes heatPerTickWhileWorking from UsedThisTick only.
            vat = [d for d in root if d.findtext("defName") == "RM_TarSealingVat"]
            if len(vat) != 1:
                fails.append("RM_TarSealing.xml: RM_TarSealingVat not found (instrument blind?)")
            else:
                v = vat[0]
                if any("HeatPusher" in (li.get("Class") or "") for li in v.iter("li")):
                    fails.append("RM_TarSealingVat: has a CompHeatPusher (heats while idle)")
                if v.findtext("thingClass") != "Building_WorkTable_HeatPush" or not v.findtext("building/heatPerTickWhileWorking"):
                    fails.append("RM_TarSealingVat: must be Building_WorkTable_HeatPush with heatPerTickWhileWorking")
    if refs < 5:
        fails.append("seal settings refs: only %d found (instrument blind?)" % refs)
    # RecipeDef.AvailableNow only filters the add-bill list; WorkGiver_DoBill runs any bill whose ShouldDoNow is true,
    # so a method switch must also pause existing bills or a station built before the switch keeps working.
    hp = open(os.path.join(HERE, "Source", "HarmonyPatches.cs"), encoding="utf-8").read()
    m = re.search(r"\[HarmonyPatch\(typeof\(Bill_Production\),\s*nameof\(Bill_Production\.ShouldDoNow\)\)\][\s\S]*?\n    }\n", hp)
    if not m or "ColdStorageGates.RecipeOpen" not in m.group(0):
        fails.append("HarmonyPatches.cs: no Bill_Production.ShouldDoNow postfix gating on ColdStorageGates.RecipeOpen "
                     "(a switched-off method's existing bills keep running)")
    fails += duplicate_comp_checks(ET, files)
    fails += food_kind_checks(ET, files)
    return fails


ENCASE_WORKER = "RimMandrake.StarWars.ColdStorage.RecipeWorker_Encase"
CUISINE_SETTINGS = "RimMandrake.StarWars.Cuisine.RSW_CuisineSettings"
COLDSTORAGE_SETTINGS = "RimMandrake.StarWars.ColdStorage.RM_ColdStorageSettings"


def encase_static_checks(ET, re):
    """COLD_STORAGE_CARBONFREEZE_BUILD_FOOD_PRESS pins on Cold Storage's Defs/RSW_CarbonFreezing.xml.
    An encase or release recipe that runs vanilla's RecipeWorker DESTROYS the food it just put in the pack (vanilla
    consumes every ingredient), so each must name RecipeWorker_Encase. A pack that stacks merges two packs' contents
    into one label, so CompEncased needs stackLimit 1. Every gate and the shock-chance slider name a real public static
    field of Cold Storage's settings (an unreadable one reads as ON / the XML default and silently ignores the player)."""
    fails = []
    path = os.path.join(HERE, "Defs", "RSW_CarbonFreezing.xml")
    root = ET.parse(path).getroot()
    named = {d.get("Name"): d for d in root if d.get("Name")}

    def lookup(d, xp):
        while d is not None:
            v = d.find(xp)
            if v is not None:
                return v
            d = named.get(d.get("ParentName"))
        return None

    settings_src = os.path.join(HERE, "Source", "RM_ColdStorageMod.cs")
    src = open(settings_src, encoding="utf-8").read()
    packs, encase, release, gated, refs = set(), 0, 0, 0, 0
    for d in root:
        name = d.findtext("defName") or d.get("Name") or "?"
        mr = (d.get("MayRequire") or "").split(",")
        if any(x.endswith(".coldstorage") for x in mr):
            fails.append("RSW_CarbonFreezing.xml: %s %s should not MayRequire Cold Storage (ships inside it)" % (d.tag, name))
        if d.tag == "ThingDef" and d.get("Abstract") != "True":
            comps = lookup(d, "comps")
            if comps is not None and any(li.get("Class") == "RimMandrake.StarWars.ColdStorage.CompProperties_Encased" for li in comps):
                packs.add(name)
                if (lookup(d, "stackLimit").text if lookup(d, "stackLimit") is not None else "") != "1":
                    fails.append("%s: has CompEncased but stackLimit is not 1" % name)
        for tag in ("settingField", "shockChanceSettingField"):
            for el in d.iter(tag):
                refs += 1
                typ, _, field = (el.text or "").strip().rpartition(":")
                want = "bool" if tag == "settingField" else "float"
                if typ != COLDSTORAGE_SETTINGS or not re.search(r"public\s+static\s+%s\s+%s\s*=" % (want, re.escape(field)), src):
                    fails.append("%s: %s %r names no public static %s of %s" % (name, tag, el.text, want, COLDSTORAGE_SETTINGS))
    for d in root:
        if d.tag != "RecipeDef" or d.get("Abstract") == "True":
            continue
        name = d.findtext("defName")
        ru = lookup(d, "recipeUsers")
        users = [li.text for li in ru] if ru is not None else []
        exts = lookup(d, "modExtensions")
        classes = [li.get("Class") for li in (exts if exts is not None else [])]
        if "RSW_CarbonFreezingPress" in users:
            if "RimMandrake.StarWars.ColdStorage.ColdStorageGateExtension" not in classes:
                fails.append("%s: a press recipe without the carbonPressEnabled gate" % name)
            else:
                gated += 1
        ext = [li for li in (exts if exts is not None else []) if li.get("Class") == "RimMandrake.StarWars.ColdStorage.ColdStorageEncaseExtension"]
        if not ext:
            continue
        worker = lookup(d, "workerClass")
        if worker is None or worker.text != ENCASE_WORKER:
            fails.append("%s: encase extension but workerClass is not %s (vanilla consumes the encased food)" % (name, ENCASE_WORKER))
        mode = ext[0].findtext("mode") or "Encase"
        if mode == "Encase":
            encase += 1
            prod_el = d.find("products")
            prods = [p.tag for p in prod_el] if prod_el is not None else []
            if len(prods) != 1 or prods[0] not in packs:
                fails.append("%s: an encase recipe must make exactly one pack with CompEncased, makes %s" % (name, prods))
        else:
            release += 1
            taken = {li.text for li in d.iter("li") if li.text in packs}
            if taken != packs:
                fails.append("%s: the thaw recipe must take every pack; missing %s" % (name, sorted(packs - taken)))
    press = [d for d in root if d.findtext("defName") == "RSW_CarbonFreezingPress"]
    if len(press) != 1 or not any(li.get("Class") == "RimMandrake.StarWars.ColdStorage.ColdStorageGateExtension" for li in press[0].iter("li")):
        fails.append("RSW_CarbonFreezingPress: missing, or without the carbonPressEnabled gate")
    # CARBON_PRESS_FIX_NO_WORKGIVER_RUNS_BILLS: a bench's bills run only through a WorkGiver_DoBill listing it.
    wgs = [d for d in root if d.tag == "WorkGiverDef" and d.findtext("giverClass") == "WorkGiver_DoBill"
           and "RSW_CarbonFreezingPress" in [li.text for li in d.findall("fixedBillGiverDefs/li")]]
    if not wgs:
        fails.append("RSW_CarbonFreezingPress: no WorkGiver_DoBill lists it in fixedBillGiverDefs (nobody can run its bills)")
    elif wgs[0].findtext("workType") != "Cooking":
        fails.append("the press work giver needs a real Cooking workType")
    # COLD_INSPECT_FIX_PARTIAL_SAYS_ALL_HELD: a partial field must not say "nothing inside spoils".
    csrc = open(os.path.join(HERE, "Source", "CompStorageClimate.cs"), encoding="utf-8").read()
    kd = open(os.path.join(HERE, "Languages", "English", "Keyed", "ColdStorage.xml"), encoding="utf-8").read()
    if "RM_ColdStorage_StasisHoldingPartial" not in csrc or "<RM_ColdStorage_StasisHoldingPartial>" not in kd:
        fails.append("inspect text: a partial stasis field has no line of its own (it says nothing inside spoils, then that it does)")
    elif "nothing inside spoils" in re.search(r"<RM_ColdStorage_StasisHoldingPartial>(.*?)</", kd).group(1):
        fails.append("inspect text: the partial-field line claims nothing spoils")
    if len(packs) != 4 or encase != 4 or release != 1 or gated < 7 or refs < 8:
        fails.append("carbon freeze check: packs=%d encase=%d release=%d gated=%d refs=%d, want 4/4/1/>=7/>=8 (instrument blind?)"
                     % (len(packs), encase, release, gated, refs))
    # Every key Encasing.cs translates is in Cold Storage's English keyed file.
    keyed = open(os.path.join(HERE, "Languages", "English", "Keyed", "ColdStorage.xml"), encoding="utf-8").read()
    enc = open(os.path.join(HERE, "Source", "Encasing.cs"), encoding="utf-8").read()
    for key in sorted(set(re.findall(r'"(RM_ColdStorage_\w+)"\.Translate', enc))):
        if "<%s>" % key not in keyed:
            fails.append("Encasing.cs: key %s missing from Keyed/ColdStorage.xml" % key)
    return fails


# RimWorld.FoodKind (decomp rw16 FoodKind.cs) has exactly these members; any other text is a red parse error at load
# and the field stays Any. FoodUtility.GetFoodKind(ThingDef) rates an animal product (egg) Any, never Meat.
FOOD_KINDS = ("Meat", "NonMeat", "Any")


def food_kind_checks(ET, files):
    """Every CompProperties_Ingredients.noIngredientsFoodKind names a real FoodKind; an egg good is Any, as vanilla
    rates eggs, so an ingredient-less one does not upset a vegetarian."""
    fails, seen = [], 0
    for path in files:
        for d in ET.parse(path).getroot():
            name = d.findtext("defName") or "?"
            for el in d.iter("noIngredientsFoodKind"):
                seen += 1
                kind = (el.text or "").strip()
                if kind not in FOOD_KINDS:
                    fails.append("%s: %s noIngredientsFoodKind %r is not a FoodKind %s"
                                 % (os.path.basename(path), name, kind, FOOD_KINDS))
                elif "Egg" in name and kind != "Any":
                    fails.append("%s: %s is an egg good but noIngredientsFoodKind %s (vanilla eggs are Any)"
                                 % (os.path.basename(path), name, kind))
    if seen < 20:
        fails.append("food kind check: only %d noIngredientsFoodKind found (instrument blind?)" % seen)
    return fails


def duplicate_comp_checks(ET, files):
    """XML inheritance APPENDS <li> list items (Verse.XmlInheritance), so a child that re-declares a comp its parent
    already has gets two of it: two CompIngredients write two <ingredients> save nodes, show the ingredients twice and
    the parent's noIngredientsFoodKind wins. Resolve Name parents across the seal files; one comp class per def."""
    fails = []
    named, concrete = {}, []
    for path in files:
        for d in ET.parse(path).getroot():
            if d.tag != "ThingDef":
                continue
            if d.get("Name"):
                named[d.get("Name")] = d
            if d.get("Abstract") != "True":
                concrete.append((os.path.basename(path), d))
    checked = 0
    for fname, d in concrete:
        classes, node = [], d
        while node is not None:
            comps = node.find("comps")
            if comps is not None:
                classes += [li.get("Class") for li in comps.findall("li") if li.get("Class")]
                if comps.get("Inherit") == "False":
                    break
            node = named.get(node.get("ParentName"))
        checked += 1
        dup = sorted({c for c in classes if classes.count(c) > 1})
        if dup:
            fails.append("%s: %s has duplicate comps %s (parent and child both declare it)" % (fname, d.findtext("defName"), dup))
    if checked < 20:
        fails.append("duplicate comp check: only %d concrete seal ThingDefs found (instrument blind?)" % checked)
    return fails


def live_proof_checks():
    """coldstorage_live_proof.verdict on canned probe replies (COLD_STORAGE_PROOF_VERIFY_ROT_RATES_LIVE): each clause
    passes its good line, fails a bad one, and reads UNMEASURED on REFUSED or a cold room. Every key the verdict reads
    must be written by RM_ColdStorageProof.cs, and every clause must be a case there."""
    import importlib.util
    import json
    import re
    spec = importlib.util.spec_from_file_location("cs_live", os.path.join(HERE, "coldstorage_live_proof.py"))
    lp = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(lp)
    good = {
        "A1": "COLDPROOF A1 floorRot=60000 heldRot=2100 room=25 heldAmbient=-25 unit=RSW_CryoUnit mode=Chill active=True"
              " unitTemp=-25 setpoint=-25 holding=True",
        "A2": "COLDPROOF A2 floorRot=60000 heldRot=0 room=25 heldAmbient=25 unit=RSW_AncientStasisLocker_Original"
              " mode=Stasis active=True unitTemp=25 setpoint=-10 holding=True",
        "A3": "COLDPROOF A3 floorRot=60000 heldRot=0 room=25 heldAmbient=25 sealed=True item=RSW_ResinSealedMeat",
        "A4": "COLDPROOF A4 agingTicks=1200 earlyHeld=True oldGone=True aged=RSW_AmberAgedMeat want=RSW_AmberAgedMeat"
              " stack=10 ingredientsKept=True",
        "A5": "COLDPROOF A5 food=Meat_Cow unitFacing=South roomCells=25 roomIntact=True roomSide=True holding=True"
              " insideProper=True outsideProper=False insideReach=True",
        "A6": "COLDPROOF A6 carried=True despawnedInFlight=True landed=True foodOnUnit=True registered=True"
              " setpointKept=True setpoint=-28 unitTemp=-28 foodAmbient=-28 stack=10",
    }
    bad = {"A1": ("heldRot=2100", "heldRot=30000"), "A2": ("heldRot=0", "heldRot=15000"),
           "A3": ("sealed=True", "sealed=False"), "A4": ("aged=RSW_AmberAgedMeat want=RSW_AmberAgedMeat", "aged=RM_PitchAgedMeat want=RM_PitchAgedMeat"),
           "A5": ("outsideProper=False", "outsideProper=True"), "A6": ("setpointKept=True", "setpointKept=False")}
    fails = []
    for c, line in good.items():
        wrapped = json.dumps({"result": line})       # the bridge reply is JSON; the verdict reads it dumped
        if lp.verdict(c, wrapped)[0] != 0:
            fails.append("live proof %s: good line judged %r" % (c, lp.verdict(c, wrapped)))
        if lp.verdict(c, wrapped.replace(*bad[c]))[0] != 1:
            fails.append("live proof %s: bad line %s not a FAIL" % (c, bad[c][1]))
        if lp.verdict(c, "REFUSED: %s no clear patch" % c)[0] != 2:
            fails.append("live proof %s: REFUSED not UNMEASURED" % c)
    # every condition each clause reads, broken one at a time, must FAIL (a verdict that drops a clause's own
    # condition goes red here); every key a clause reads, deleted from the line, must not PASS
    mutants = {
        "A1": [("heldRot=2100", "heldRot=6000"), ("heldAmbient=-25", "heldAmbient=5"), ("mode=Chill", "mode=Stasis"),
               ("active=True", "active=False"), ("holding=True", "holding=False")],
        "A2": [("heldRot=0", "heldRot=1"), ("mode=Stasis", "mode=Chill"), ("holding=True", "holding=False")],
        "A3": [("heldRot=0", "heldRot=1"), ("sealed=True", "sealed=False")],
        "A4": [("earlyHeld=True", "earlyHeld=False"), ("oldGone=True", "oldGone=False"),
               ("ingredientsKept=True", "ingredientsKept=False"), ("aged=RSW_AmberAgedMeat", "aged=RM_PitchAgedMeat"),
               ("want=RSW_AmberAgedMeat", "want=RM_PitchAgedMeat"), ("stack=10", "stack=9")],
        "A5": [("roomIntact=True", "roomIntact=False"), ("roomSide=True", "roomSide=False"),
               ("holding=True", "holding=False"), ("insideProper=True", "insideProper=False"),
               ("outsideProper=False", "outsideProper=True"), ("insideReach=True", "insideReach=False")],
        "A6": [("carried=True", "carried=False"), ("despawnedInFlight=True", "despawnedInFlight=False"),
               ("landed=True", "landed=False"), ("foodOnUnit=True", "foodOnUnit=False"),
               ("registered=True", "registered=False"), ("setpointKept=True", "setpointKept=False"),
               ("stack=10", "stack=9"), ("unitTemp=-28", "unitTemp=-20"), ("foodAmbient=-28", "foodAmbient=-10")],
    }
    mutated = set()
    for c, pairs in mutants.items():
        for old, new in pairs:
            key = old.split("=")[0]
            mutated.add(key)
            if old not in good[c]:
                fails.append("live proof %s: mutant %s matches nothing in the good line" % (c, old))
                continue
            got = lp.verdict(c, json.dumps({"result": good[c].replace(old, new)}))[0]
            if got != 1:
                fails.append("live proof %s: %s -> %s judged %d, want FAIL" % (c, old, new, got))
            got = lp.verdict(c, json.dumps({"result": good[c].replace(old, "").replace("  ", " ")}))[0]
            if got == 0:
                fails.append("live proof %s: line without %s judged PASS" % (c, key))
    for c in ("A1", "A2", "A3"):                     # the room guard: low or missing floor rot is UNMEASURED
        for new in ("floorRot=49999 ", ""):
            got = lp.verdict(c, json.dumps({"result": good[c].replace("floorRot=60000 ", new)}))[0]
            if got != 2:
                fails.append("live proof %s: floor line %r judged %d, want UNMEASURED" % (c, new or "missing", got))
    mutated.add("floorRot")
    if lp.verdict("A6", good["A6"].replace("unitTemp=-28", "unitTemp=-31"))[0] != 1:
        fails.append("live proof A6: a unit that lost its seeded -28 C must FAIL even on a frozen map")
    if lp.verdict("A1", good["A1"].replace("floorRot=60000", "floorRot=0"))[0] != 2:
        fails.append("live proof A1: a cold room (floor rot 0) must be UNMEASURED, not a comparison")
    src = open(os.path.join(HERE, "Source", "RM_ColdStorageProof.cs")).read()
    for c in lp.CLAUSES:
        if 'case "%s"' % c not in src:
            fails.append("live proof: RM_ColdStorageProof.Run has no case %s" % c)
    vsrc = open(os.path.join(HERE, "coldstorage_live_proof.py")).read()
    vsrc = vsrc[vsrc.index("def verdict("):vsrc.index("def main(")]
    keys = set(re.findall(r'(?:d\.get|_f)\((?:d, )?"(\w+)"', vsrc))
    for group in re.findall(r'(?:_t\(d, |keys = \()([^)]*)\)', vsrc):
        keys |= set(re.findall(r'"(\w+)"', group))
    if len(keys) < 20:
        fails.append("live proof: only %d verdict keys found (instrument blind?)" % len(keys))
    for k in sorted(keys):
        if not re.search(r'[" ]%s=' % k, src):
            fails.append("live proof: verdict reads %s but the probe never writes it" % k)
        if k not in mutated:
            fails.append("live proof: verdict reads %s but no mutant breaks it" % k)
    return fails


def main():
    fails = static_checks()
    fails += live_proof_checks()
    for f in fails:
        print("FAIL static: " + f)
    print("coldstorage static checks: %d failed" % len(fails))
    dotnet = next((c for c in DOTNET if os.path.exists(c)), None)
    if dotnet is None:
        print("UNMEASURED: dotnet.exe not found; the C# selftest needs the Windows-side .NET SDK")
        return 2
    import winbuild
    rc, rec = winbuild.stage_build(CSPROJ, stage_name="SelfTest_coldstorage")
    if rc:
        print("selftest build FAILED")
        return rc
    r = winbuild.run_interop_captured([dotnet, "run", "--project", winbuild.staged_win(rec, CSPROJ), "-c", "Release", "--no-build"],
                       capture_output=True, text=True)
    sys.stdout.write(r.stdout.replace("\r\n", "\n"))
    if r.stderr.strip():
        sys.stderr.write(r.stderr)
    return r.returncode or (1 if fails else 0)


if __name__ == "__main__":
    sys.exit(main())
