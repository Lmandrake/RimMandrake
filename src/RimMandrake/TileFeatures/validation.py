"""validation.py -- first script for RimMandrake: Tile Features (mandrake.rm.tilefeatures). VEE_FLORA_VENTS_BUILD_XML_FIRST.

THE MOD: 21 world-tile features ported from Vanilla Exploration Expanded (design/RimMandrake/vee_port_plan_2026-10-22.md groups
F, W, V; the deadlife vents were dropped by owner card VEE_DEADLIFE_VENTS_ASK_ZOMBIES_AGAIN). Every port has
chanceOnNonLandmarkTile 0 and no biome lists (no worldgen). VEF stays and carries the cacti, mycelium, vent prefabs and disease
factor through its own workers; Source/ has three workers, a vent comp, the rotten stench condition, two Harmony postfixes and
the Mod Settings applier (RM_TileFeatureApplier) that makes a switched-off group inert.
LANDFORMS (VEE_LANDFORMS_BUILD_CRATERS_AND_COMPANY, plan group L): 29 more tile features (VEE's quicksand pits are the existing
RM_QuicksandPits in EnvironmentalHazards) with 20 terrains, a barrel, a sulfur fissure, three gen steps and the rising-waters
tide condition. RM_LandformWorkers.cs holds eight data-driven workers (lake, river, delta, crater, lines, scatter, terrain swap,
deep snow, quicksand dunes) read from RM_LandformExtension; RM_LandformGeometry.cs is their pure geometry, unit-tested by
Utils/selftest_tilefeatures_landform_geometry.py; Utils/selftest_tilefeatures_landforms.py checks every L row's port offline.
The quicksand and sinkhole pits are FlowWorks terrain (RM_DeepSand, RM_Channel_Superdeep), so FlowWorks is a dependency.

STATIC (no game): `python3 validation.py` -> `STATIC: PASS (0 findings)`. `--art` runs only the own-art check (OWN_ART).
LIVE CHAIN (owed, needs the bridge; recorded here so the next poking session fills it in rather than inventing one):
  1. cold load with TileFeatures + VEF + Harmony: 0 config errors naming RM_TileFeature*, RM_CompGeyserGas, RM_Plant_*, RM_Day*,
     RM_*Vent*, RM_RottenStench, RM_DustStorm; the Harmony census line names no 'Poisonous flora' / 'More infestations' failure;
     no 'Failed to find any textures' / 'Could not load Texture2D' line names Things/Plant/RM_*Cactus or
     Things/Building/RM_*Vent (the own art of OWN_ART).                                                                  [UNMEASURED]
  2. quicktest map on a tile given RM_Cactus_Barrel (world_* tools): RM_Plant_BarrelCactus is among the wild plants.          [UNMEASURED]
  3. tile given RM_ToxicVents: 6-12 RM_ToxicVent on the map; one dev-forced active cycle puts ToxGas in the gas grid.          [UNMEASURED]
  4. tile given RM_RottenStench: the permanent condition is active; a colonist gains RM_RottenStench within 2500 ticks; weather
     switch off: the hediff is gone within 2500 ticks.                                                                                      [UNMEASURED]
  5. tile given RM_DustStorms: WeatherDecider commonality of RM_DustStorm > 0 (it is 0 on the same biome without the feature). [UNMEASURED]
  6. tile given RM_PoisonousFlora: harvesting a wild plant raises ToxicBuildup by ~0.05 x (1 - ToxicResistance); a sown one does not. [UNMEASURED]
  7. tile given RM_IncreasedInfestations: IncidentDefOf.Infestation Worker.ChanceFactorNow(map) is x1.5 against an ordinary map. [UNMEASURED]
  8. RM_IncreasedDiseases: VEF reads diseaseMTBMultiplier from the extension at each roll (so the slider applies to an
     existing map), or caches it at startup (then only a restart applies it).                                                  [UNMEASURED]
  9. every group switch off + settings closed: a new map on each feature's tile equals a plain map of the biome.               [UNMEASURED]
 10. LANDFORMS (plan section 5 L3): a throwaway quicktest map per landform port on a tile of the right kind (river ports on a river
     tile, coast ports on a coast tile, crater/ridge ports on a flat tile), a zoomed capture of each, judged against VEE's
     description by a judge agent; record per port: rim with breaches walkable (craters), ridge pass walkable, canyons cut
     a solid mountain, river water remapped (dry bed / stagnant / sulfuric / irradiated), 100-200 barrels on irradiated soil,
     salt/dust/sulfuric/irradiated lake terrains, cenote and sinkhole discs only on open land, red sand, full snow cover.  [UNMEASURED]
 11. RM_RisingWaters: over one in-game day the shore band floods with ShallowFloodwater up to tideReach cells and dries again;
     landforms switch off: the floodwater is gone within 250 ticks.                                                          [UNMEASURED]
 12. landforms switch off: a river port's tile still gets vanilla's plain river, a coast port's tile vanilla's coast.        [UNMEASURED]
 13. whether a <color> tint survives the water-depth overlay on the sulfuric/irradiated waters (RM_ColoredWater's open question). [UNMEASURED]
OWED OUTSIDE THIS SCRIPT: the one world stamp at the end (VEE_WORLD_RENAME_ONE_STAMP_AT_END) that puts these on tiles.
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))

SETTINGS = ["floraEnabled", "weatherEnabled", "ventsEnabled", "diseasesEnabled", "infestationsEnabled", "landformsEnabled",
            "diseaseMtbMultiplier", "infestationFactor", "ventCountScale", "poisonSeverityPerHarvest", "tideReach"]
PORTS = {  # VEE donor -> our port (vee_port_plan_2026-10-22.md section 2, groups F, W, V)
    "VEE_Cactus_Barrel": "RM_Cactus_Barrel", "VEE_Cactus_Beavertail": "RM_Cactus_Beavertail",
    "VEE_Cactus_Hedgehog": "RM_Cactus_Hedgehog", "VEE_Cactus_OrganPipe": "RM_Cactus_OrganPipe",
    "VEE_RedDesertPlants": "RM_RedDesertPlants", "VEE_Mycelium": "RM_Mycelium",
    "VEE_PlantLife_Overgrown": "RM_PlantLife_Overgrown", "VEE_PlantLife_Decimated": "RM_PlantLife_Decimated",
    "VEE_NoTrees": "RM_NoTrees", "VEE_PoisonousFlora": "RM_PoisonousFlora", "VEE_Fertility_Reduced": "RM_Fertility_Reduced",
    "VEE_MarineSanctuary": "RM_MarineSanctuary", "VEE_MechanoidShipChunks": "RM_MechanoidShipChunks",
    "VEE_Sandstorms": "RM_Sandstorms", "VEE_DustStorms": "RM_DustStorms", "VEE_RottenStench": "RM_RottenStench",
    "VEE_IncreasedDiseases": "RM_IncreasedDiseases", "VEE_IncreasedInfestations": "RM_IncreasedInfestations",
    "VEE_ToxicVents": "RM_ToxicVents", "VEE_RotstinkVents": "RM_RotstinkVents", "VEE_SmokeVents": "RM_SmokeVents",
}
LANDFORMS = ["Cenotes", "SaltPlains", "DryRiver", "FloodPlains", "SulfuricLake", "StagnantRivulet", "RisingWaters", "Sinkholes",
             "SerpentineCanyons", "DustBowl", "JaggedRocks", "GravelBeach", "MeteorCrater", "RockRidge", "PebbleDunes",
             "QuicksandDunes", "DeepSnow", "FleshPits", "RelictDelta", "RedDesert", "ContaminatedRiver", "AlluvialFan",
             "StoneForest", "ContaminatedReservoir", "LoneIsland", "SulfuricRiver", "Volcano", "ResurgentCaldera", "ToxicCrater"]
PORTS.update({"VEE_" + s: "RM_" + s for s in LANDFORMS})  # group L (VEE_QuicksandPits -> EnvironmentalHazards' RM_QuicksandPits)
# RM_ names defined by FlowWorks, a declared dependency (About.xml): the quicksand pools, the sinkhole pits and the liquids
# that the sulfuric and irradiated water terrains name (FlowWorks/Defs/LiquidTypes/LiquidDefs/RM_LiquidDefRegistry.xml)
FLOWWORKS_NAMES = {"RM_DeepSand", "RM_Channel_Superdeep", "RM_Liquid_AcidWater", "RM_Liquid_ToxicWater"}
# Tile features of our own that port no VEE feature (Geological Landforms replicated, LANDFORMS_PROBE_REPLACE_OR_KEEP_EXPERIMENT)
OWN_FEATURES = {"RM_LoneMountain"}
# Things that wear art of their own (TILEFEATURES_ART_REDRAW_BORROWED_SAGUAROS): defName -> graphicClass. Graphic_Random
# reads every PNG in the folder Textures/<texPath>/; Graphic_Single reads Textures/<texPath>.png.
OWN_ART = {"RM_Plant_" + c + "Cactus": "Graphic_Random" for c in ("Barrel", "Beavertail", "Hedgehog", "OrganPipe", "Cholla", "Hoodia")}
OWN_ART.update({v: "Graphic_Single" for v in ("RM_ToxicVent", "RM_RotstinkVent", "RM_SmokeVent")})
NS = "RimMandrake.TileFeatures."
FOLD_SWITCHES = "RimMandrake.EnvironmentalHazards.RM_FoldSwitchesExtension"
# Feature -> the number that alone takes its effect away, as its def must name it beside the switch of its group: at 0, or at
# the value after "=" (RM_FoldSwitchesExtension). Else a landing tells of a find that the slider has emptied.
FOLD_NUMBERS = {"RM_IncreasedDiseases": "diseaseMtbMultiplier=1", "RM_IncreasedInfestations": "infestationFactor=1",
                "RM_PoisonousFlora": "poisonSeverityPerHarvest", "RM_RisingWaters": "tideReach",
                "RM_ToxicVents": "ventCountScale", "RM_RotstinkVents": "ventCountScale", "RM_SmokeVents": "ventCountScale"}
GAS = {"ToxGas", "RotStink", "BlindSmoke"}
# Category strings are shared with VEE on purpose (they keep features of one kind from stacking on a tile); they name no def.
CATEGORY_PARENTS = {"categories", "overrideCategories"}


def _read(*p):
    return open(os.path.join(HERE, *p), encoding="utf-8").read()


def donor_refs(root):
    """Every 'VEE_' text in a def other than a category string: a reference to a def of the mod being retired."""
    out = []
    parent = {c: p for p in root.iter() for c in p}
    for e in root.iter():
        txt = (e.text or "").strip()
        if txt.startswith("VEE_") and parent.get(e) is not None and parent[e].tag not in CATEGORY_PARENTS:
            out.append("%s <%s>%s" % (root.findtext("defName"), e.tag, txt))
        for v in e.attrib.values():
            if v.startswith("VEE") or v.startswith("VanillaExplorationExpanded"):
                out.append("%s attribute %s" % (root.findtext("defName"), v))
    return out


def art_findings(defs, tex_root):
    """One finding per OWN_ART thing whose texPath does not resolve to a PNG under tex_root (this mod's Textures/)."""
    out = []
    for dn, gclass in sorted(OWN_ART.items()):
        e = defs.get(("ThingDef", dn))
        if e is None:
            out.append("own-art thing %s is not defined" % dn)
            continue
        tex, got = e.findtext("graphicData/texPath"), e.findtext("graphicData/graphicClass")
        if not tex or got != gclass:
            out.append("%s: graphicData must name a texPath and %s (has %r, %r)" % (dn, gclass, tex, got))
            continue
        base = os.path.join(tex_root, *tex.split("/"))
        if gclass == "Graphic_Random":
            pngs = [f for f in os.listdir(base) if f.lower().endswith(".png")] if os.path.isdir(base) else []
            if not pngs:
                out.append("%s: no PNG in this mod's Textures/%s/ (borrowed art, or the art is not installed)" % (dn, tex))
        elif not os.path.isfile(base + ".png"):
            out.append("%s: this mod ships no Textures/%s.png (borrowed art, or the art is not installed)" % (dn, tex))
    return out


def switch_findings(app, muts):
    """One finding per setting that takes a feature's effect away and that the feature's def does not name: the switch of its
    applier group, and its number in FOLD_NUMBERS."""
    out = []
    for group, switch in re.findall(r"ApplyGroup\((\w+), RM_TileFeaturesSettings\.(\w+)", app):
        names = re.findall(r'"(RM_\w+)"', re.search(r"string\[\] %s\s*=\s*\{(.*?)\};" % group, app, re.S).group(1))
        for n in names:
            said = [x.text for x in muts[n].findall("modExtensions/li[@Class='%s']/settings/li" % FOLD_SWITCHES)] if n in muts else []
            for setting in [switch] + ([FOLD_NUMBERS[n]] if n in FOLD_NUMBERS else []):
                if NS + "RM_TileFeaturesSettings." + setting not in said:
                    out.append("%s: its def does not name %s in RM_FoldSwitchesExtension" % (n, setting))
    return out


def static_checks():
    bad = []
    # settings: declared, scribed, drawn
    src = _read("Source", "RM_TileFeaturesMod.cs")
    body = src.split("class RM_TileFeaturesSettings", 1)[1].split("private static float Slider", 1)[0]
    fields = re.findall(r"public\s+static\s+(?:bool|float|int)\s+(\w+)\s*=", re.sub(r"//[^\n]*", "", body))
    if fields != SETTINGS:
        bad.append("settings fields changed: %s" % fields)
    draw = src.split("public static void Draw", 1)[1]
    for n in fields:
        if '"%s"' % n not in body or n not in draw:
            bad.append("setting %s is not scribed or has no control" % n)
    # every .cs in the csproj; every class the defs name exists
    proj = _read("Source", "RimMandrake_TileFeatures.csproj")
    classes = set()
    for fn in os.listdir(os.path.join(HERE, "Source")):
        if fn.endswith(".cs"):
            if fn not in proj:
                bad.append("%s is not in the csproj" % fn)
            classes |= set(re.findall(r"\bclass (\w+)", _read("Source", fn)))
    if "RM_CompGeyserGas" not in classes:
        bad.append("sanity: the class scan cannot see RM_CompGeyserGas")
    # defs
    defs, ours = {}, set()
    for dp, _, files in os.walk(os.path.join(HERE, "Defs")):
        for fn in files:
            if not fn.endswith(".xml"):
                continue
            for e in ET.parse(os.path.join(dp, fn)).getroot():
                dn = e.findtext("defName")
                if dn is None:
                    continue
                if not dn.startswith("RM_"):
                    bad.append("%s %s lacks the RM_ prefix" % (e.tag, dn))
                if (e.tag, dn) in defs:
                    bad.append("duplicate %s %s" % (e.tag, dn))
                defs[(e.tag, dn)] = e
                ours.add(dn)
                bad.extend("donor reference: " + r for r in donor_refs(e))
                for txt in (e.findtext("workerClass") or "", e.findtext("conditionClass") or "") + tuple(
                        li.get("Class") or "" for li in e.iter("li")):
                    if txt.startswith(NS) and txt[len(NS):] not in classes:
                        bad.append("%s names %s, which no Source class defines" % (dn, txt))
    if len(defs) < 40:
        bad.append("sanity: only %d defs seen (expected >= 40)" % len(defs))
    # every RM_ name a def mentions is defined here (plants, prefabs, gen step, condition, weather, hediff, thoughts)
    for (tag, dn), e in defs.items():
        for x in e.iter():
            t = (x.text or "").strip()
            if x.tag in ("blowingKey", "quietKey"):
                continue    # word keys, not defs: the vent check below reads them against Languages/English/Keyed
            if re.fullmatch(r"RM_\w+", t) and t not in ours and t not in FLOWWORKS_NAMES:
                bad.append("%s %s names %s, which this mod does not define" % (tag, dn, t))
    muts = {dn: e for (tag, dn), e in defs.items() if tag == "TileMutatorDef"}
    for donor, port in list(PORTS.items()) + [("(our own)", f) for f in sorted(OWN_FEATURES)]:
        e = muts.get(port)
        if e is None:
            bad.append("port %s of %s missing" % (port, donor))
            continue
        if (e.findtext("chanceOnNonLandmarkTile") or "").strip() != "0":
            bad.append("%s: chanceOnNonLandmarkTile must be 0 (no worldgen)" % port)
        for tag in ("biomeWhitelist", "biomeBlacklist"):
            if e.find(tag) is not None:
                bad.append("%s carries <%s> (no worldgen: the lists never act)" % (port, tag))
        if re.search(r"\d", (e.findtext("label") or "") + (e.findtext("description") or "")):
            bad.append("%s: label/description carries a number; numbers are Mod Settings" % port)
    extra = set(muts) - set(PORTS.values()) - OWN_FEATURES
    if extra:
        bad.append("tile features not in PORTS: %s" % sorted(extra))
    # the settings applier covers exactly the ports, each once
    app = _read("Source", "RM_TileFeatureApplier.cs")
    grouped = re.findall(r'"(RM_\w+)"', app.split("private const string VefExtension", 1)[0])
    features = set(PORTS.values()) | OWN_FEATURES
    if sorted(grouped) != sorted(features):
        bad.append("applier groups != features: missing %s, extra %s" % (
            sorted(features - set(grouped)), sorted(set(grouped) - features)))
    if len(grouped) != len(set(grouped)):
        bad.append("a feature is in two applier groups")
    # each feature names, for the hidden finds of the biomes, the settings that take it away (the letter of a landing must not
    # tell of it then)
    bad.extend(switch_findings(app, muts))
    # planted negative: a def that loses its number beside the group switch must be seen
    for n, number in sorted(FOLD_NUMBERS.items()):
        if n not in muts:
            continue
        bare = ET.fromstring(ET.tostring(muts[n]))
        for li in bare.findall("modExtensions/li[@Class='%s']/settings" % FOLD_SWITCHES):
            for x in [x for x in li if x.text == NS + "RM_TileFeaturesSettings." + number]:
                li.remove(x)
        if len(switch_findings(app, dict(muts, **{n: bare}))) != len(switch_findings(app, muts)) + 1:
            bad.append("sanity: the fold-switch check does not see %s without %s" % (n, number))
    # vents: rare ticker, a vanilla grid gas, a prefab that places them
    for (tag, dn), e in defs.items():
        if tag != "ThingDef":
            continue
        comp = e.find("comps/li[@Class='%sRM_CompProperties_GeyserGas']" % NS)
        if comp is None:
            if dn in ("RM_ToxicVent", "RM_RotstinkVent", "RM_SmokeVent"):
                bad.append("%s: missing RM_CompProperties_GeyserGas" % dn)
            continue
        if e.findtext("tickerType") != "Rare":
            bad.append("%s: the vent comp ticks only rarely; tickerType must be Rare" % dn)
        if comp.findtext("gasType") not in GAS:
            bad.append("%s: gasType %r is not a vanilla grid gas" % (dn, comp.findtext("gasType")))
        for tag2 in ("blowingKey", "quietKey"):
            if "<%s>" % comp.findtext(tag2) not in _read("Languages", "English", "Keyed", "RM_TileFeatures.xml"):
                bad.append("%s: %s %r has no keyed line (the pane shows the raw key)" % (dn, tag2, comp.findtext(tag2)))
    for v in ("RM_ToxicVents", "RM_RotstinkVents", "RM_SmokeVents"):
        e = muts.get(v)
        pf = e.findtext("modExtensions/li/prefabsToSpawn/li") if e is not None else None
        if pf is None or ("PrefabDef", pf) not in defs:
            bad.append("%s spawns prefab %r, which this mod does not define" % (v, pf))
    # patches target what the design says
    pt = _read("Source", "RM_TileFeaturePatches.cs")
    for needle in ("[HarmonyPatch(typeof(Plant), nameof(Plant.PlantCollected))]", "__instance.sown",
                   "[HarmonyPatch(typeof(IncidentWorker), nameof(IncidentWorker.ChanceFactorNow))]", "IncidentWorker_Infestation"):
        if needle not in pt:
            bad.append("RM_TileFeaturePatches.cs lacks %s" % needle)
    # switches mean what their tooltips say (TILEFEATURES_SOURCE_VET_STILL_WARM review fixes)
    tune = app.split("private static void Tune", 1)[1].split("private static object VefExt", 1)[0]
    if "Array.IndexOf(Vents, def.defName)" not in tune:
        bad.append("Tune scales prefabsToSpawnAmount on non-vent features (every VEF extension has a default 1~1)")
    gz = _read("Source", "RM_CompGeyserGas.cs").split("CompInspectStringExtra", 1)[1].split("PostExposeData", 1)[0]
    if "ventsEnabled" not in gz or "RM_TileFeatures_Pane_Vent_SwitchedOff" not in gz:
        bad.append("a switched-off vent still reads as a vent that blows")
    rs = _read("Source", "RM_GameCondition_RottenStench.cs")
    if "RemoveHediff" not in rs or "!RM_TileFeaturesSettings.weatherEnabled) return" in rs:
        bad.append("weather off leaves the two-day RM_RottenStench hediff on pawns (tooltip: 'stops at once')")
    # own art: each OWN_ART thing draws a texture that this mod ships, never a borrowed vanilla or donor one
    bad.extend(art_findings(defs, os.path.join(HERE, "Textures")))
    # planted negative: the donor-reference check must see a VEE_ def name and must pass a category string
    probe = ET.fromstring("<TileMutatorDef><defName>RM_Probe</defName><categories><li>VEE_Fertility</li></categories>"
                          "<additionalGameConditions><li>VEE_RottenStench</li></additionalGameConditions></TileMutatorDef>")
    if len(donor_refs(probe)) != 1:
        bad.append("sanity: donor-reference check returned %r on the planted probe" % donor_refs(probe))
    return bad


def own_defs():
    """(tag, defName) -> element for every def in this mod's Defs/."""
    defs = {}
    for dp, _, files in os.walk(os.path.join(HERE, "Defs")):
        for fn in files:
            if fn.endswith(".xml"):
                for e in ET.parse(os.path.join(dp, fn)).getroot():
                    if e.findtext("defName"):
                        defs[(e.tag, e.findtext("defName"))] = e
    return defs


if __name__ == "__main__":
    if sys.argv[1:] == ["--art"]:  # the outcome check of TILEFEATURES_ART_REDRAW_BORROWED_SAGUAROS: the own-art part only
        b = art_findings(own_defs(), os.path.join(HERE, "Textures"))
        print("ART: %s (%d findings)" % ("PASS" if not b else "FAIL", len(b)))
        for x in b:
            print("  -", x)
        sys.exit(1 if b else 0)
    b = static_checks()
    print("STATIC: %s (%d findings)" % ("PASS" if not b else "FAIL", len(b)))
    for x in b:
        print("  -", x)
    sys.exit(1 if b else 0)
