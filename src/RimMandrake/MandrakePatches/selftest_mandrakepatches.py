"""selftest_mandrakepatches.py -- every_fix_is_guarded_static is green on the shipped Patches/ and reddens on
each break it exists to catch (planted in a temp copy, never the shipped files)."""
import importlib.util
import os
import shutil
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
UTILS = os.path.abspath(os.path.join(HERE, "..", "Utils"))
if UTILS not in sys.path:
    sys.path.insert(0, UTILS)
import game_paths  # noqa: E402
import unmeasured_exit as UE  # noqa: E402
FAILS = []
UNREAD = []


def check(name, cond, detail=""):
    print("%s  %s %s" % ("ok  " if cond else "FAIL", name, "" if cond else detail))
    if not cond:
        FAILS.append(name)


def unread(line):
    """A check that could not look: say so aloud and remember it, so a run with no FAIL but something unread is
    UNMEASURED at the end of main(), never a silent pass (unmeasured_exit.py)."""
    print("COULD NOT LOOK: %s - %s" % (line, UE.UNMEASURED_PHRASE))
    UNREAD.append(line)


def anima_check():
    """AnimaTree_NoRandomSpawn.xml: the two removals leave no random anima-tree route in Core's own XML
    (could-not-look, not failed, where the game install is not readable)."""
    try:
        from lxml import etree
    except ImportError:
        unread("anima: lxml missing")
        return
    core = os.path.join(game_paths.GAME_DATA, "Core", "Defs")
    pairs = [("MapGeneration/BasePlayerMapGenerator.xml", "/Defs/MapGeneratorDef[defName='Base_Player']/genSteps/li[text()='AnimaTrees']"),
             ("Storyteller/Storytellers.xml", "/Defs/StorytellerDef/comps/li[incident='AnimaTreeSpawn']")]
    patch = etree.parse(os.path.join(HERE, "Patches", "AnimaTree_NoRandomSpawn.xml"))
    xps = [x.text.replace('"', "'") for x in patch.iterfind(".//match/xpath")]
    check("anima patch carries both removals", xps == [p[1] for p in pairs], xps)
    for fn, xp in pairs:
        path = os.path.join(core, fn)
        if not os.path.exists(path):
            unread("anima: %s not readable" % fn)
            continue
        doc = etree.parse(path)
        before = doc.xpath(xp)
        for n in before:
            n.getparent().remove(n)
        check("anima: %s has the route before and none after" % fn, len(before) >= 1 and doc.xpath(xp) == [], len(before))


def ghost_target_ops(patch_dir):
    """[(file, xpath)] for leaf ops aimed at a MOD-namespaced def class (/Defs/Ns.Class[...]) that are NOT under a
    FindMod ancestor. A Conditional alone does not guard a nomatch Add: the target def is absent when the mod is,
    so the Add matches nothing and logs a red failure on every load (FACE_PATCH_FIX_ADDS_TO_A_GHOST)."""
    import re
    import xml.etree.ElementTree as ET
    out = []

    def walk(e, fn, under_findmod):
        c = (e.get("Class") or "").replace("PatchOperation", "")
        if c in ("Add", "Replace", "Remove", "AddModExtension", "Insert", "SetName"):
            xp = (e.findtext("xpath") or "").strip()
            if re.match(r"^/?Defs/[A-Za-z_]\w*\.\w+", xp) and not under_findmod:
                out.append((fn, xp))
            return
        for k in ("match", "nomatch"):
            for x in e.findall(k):
                walk(x, fn, under_findmod or (c == "FindMod" and k == "match"))
        for li in e.findall("operations/li"):
            walk(li, fn, under_findmod)

    for fn in sorted(os.listdir(patch_dir)):
        if fn.endswith(".xml"):
            for op in ET.parse(os.path.join(patch_dir, fn)).getroot().findall("Operation"):
                walk(op, fn, False)
    return out


def assembly_stamp_problems(about, srchash, cs_bytes):
    """[problem] for RimMandrakePatches.dll's About entries and .srchash stamp against Source/**/*.cs."""
    import hashlib
    import xml.etree.ElementTree as ET
    out = []
    root = ET.fromstring(about)
    if "brrainz.harmony" not in [e.text for e in root.iterfind("modDependencies/li/packageId")]:
        out.append("About: no Harmony modDependency")
    want = {hashlib.sha256(b).hexdigest() + " " + name for name, b in cs_bytes.items()}
    have = {l.strip() for l in srchash.splitlines() if l.strip() and not l.startswith("#")}
    if want != have:
        out.append("Assemblies/RimMandrakePatches.dll.srchash does not match Source/**/*.cs (rebuild): %s" % sorted(want ^ have))
    return out


def assembly_stamp_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    about = rd("About", "About.xml")
    srchash = rd("Assemblies", "RimMandrakePatches.dll.srchash")
    src_root = os.path.join(HERE, "Source")
    cs = {}
    for root, dirs, files in os.walk(src_root):
        dirs[:] = [d for d in dirs if d not in ("obj", "bin")]
        for fn in sorted(files):
            if fn.endswith(".cs"):
                full = os.path.join(root, fn)
                rel = os.path.relpath(full, src_root).replace(os.sep, "/")
                cs[rel] = open(full, "rb").read()
    check("assembly stamp: About and DLL srchash match Source/**/*.cs",
          assembly_stamp_problems(about, srchash, cs) == [],
          assembly_stamp_problems(about, srchash, cs))
    check("assembly stamp: RimMandrakePatches.dll is shipped",
          os.path.getsize(os.path.join(HERE, "Assemblies", "RimMandrakePatches.dll")) > 0)
    check("break: stale DLL stamp is reported",
          len(assembly_stamp_problems(about, srchash.replace(srchash.splitlines()[-1][:8], "00000000"), cs)) >= 1)


NTC_TARGET = ("RimWorld.ReadingPolicyDatabase", "method", "GenerateStartingPolicies")
RW_DLL = next(
    (p for p in (
        os.path.join(game_paths.GAME_DIR, "Assembly-CSharp.dll"),
        os.path.join(game_paths.GAME_DIR, "RimWorldWin64_Data", "Managed", "Assembly-CSharp.dll"),
    ) if os.path.exists(p)),
    os.path.join(game_paths.GAME_DIR, "Assembly-CSharp.dll"),
)
RW_DECOMP = "/mnt/d/ClaudeWork/rimmandrake/decomp/rw16/all/RimWorld/ReadingPolicyDatabase.cs"


def null_guard_problems(src, mod_src):
    """[problem] for the null-thingClass guard (QUICKTEST_POLICY_NRE_FULLLIST_1): it prefixes the vanilla method that NREs,
    also runs at startup, repairs every null thingClass ThingDef, names def + mod + file in Log.Error, and is default-on."""
    import re
    out = []
    consts = dict(re.findall(r'public const string (\w+) = "([^"]*)";', src))
    if (consts.get("TargetType"), consts.get("TargetMethod")) != (NTC_TARGET[0], NTC_TARGET[2]):
        out.append("guard target constants %r != %r" % (consts, NTC_TARGET))
    if not re.search(r"AccessTools\.Method\(typeof\(ReadingPolicyDatabase\), TargetMethod\)", src):
        out.append("Install() does not resolve ReadingPolicyDatabase.TargetMethod")
    if not re.search(r"Patch\(target,\s*prefix: new HarmonyMethod\(typeof\(NullThingClassGuard\), nameof\(Prefix\)\)\)", src):
        out.append("no Harmony PREFIX on GenerateStartingPolicies")
    if 'public static void Prefix() => Repair(' not in src:
        out.append("the prefix does not repair")
    if not re.search(r"\[StaticConstructorOnStartup\]\s*public static class NullThingClassGuardStartup", src) or 'NullThingClassGuard.Repair("startup")' not in src:
        out.append("no startup repair")
    if "DefDatabase<ThingDef>.AllDefsListForReading" not in src or "def.thingClass != null)" not in src:
        out.append("Repair() does not walk every ThingDef skipping only non-null thingClass")
    if not re.search(r"def\.thingClass = FallbackClass\(", src):
        out.append("Repair() does not assign a fallback class")
    if "Log.Error(LogTag" not in src or "def.modContentPack?.PackageId" not in src or "def.fileName" not in src:
        out.append("the error does not name the def's mod (packageId) and file")
    if "if (!RM_PatchesSettings.nullThingClassGuard)\n                return;" not in src:
        out.append("Repair() ignores the toggle")
    if "public static bool nullThingClassGuard = true;" not in mod_src or 'Scribe_Values.Look(ref nullThingClassGuard, "nullThingClassGuard", true);' not in mod_src:
        out.append("the guard setting is not default-on in both the field and the Scribe default")
    if "ref RM_PatchesSettings.nullThingClassGuard" not in mod_src:
        out.append("no settings checkbox for the guard")
    return out


def null_guard_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    src, mod_src = rd("Source", "NullThingClassGuard", "NullThingClassGuard.cs"), rd("Source", "RM_PatchesMod.cs")
    got = null_guard_problems(src, mod_src)
    check("null-thingClass guard: shipped source", got == [], got)
    breaks = [("the target renamed", src.replace('"GenerateStartingPolicies"', '"GenerateStartingPolicy"'), mod_src),
              ("prefix becomes postfix", src.replace("prefix: new HarmonyMethod(typeof(NullThingClassGuard)",
                                                     "postfix: new HarmonyMethod(typeof(NullThingClassGuard)"), mod_src),
              ("startup repair dropped", src.replace('NullThingClassGuard.Repair("startup");', ""), mod_src),
              ("the null test inverted", src.replace("def.thingClass != null)", "def.thingClass == null)"), mod_src),
              ("no assignment", src.replace("def.thingClass = FallbackClass(", "var unused = FallbackClass("), mod_src),
              ("mod not named", src.replace("def.modContentPack?.PackageId", "def.defName"), mod_src),
              ("toggle ignored", src.replace("if (!RM_PatchesSettings.nullThingClassGuard)\n                return;", ""), mod_src),
              ("defaults off", src, mod_src.replace("nullThingClassGuard = true;", "nullThingClassGuard = false;")),
              ("checkbox removed", src, mod_src.replace("ref RM_PatchesSettings.nullThingClassGuard", "ref RM_PatchesSettings.metalStoneNonFlammable"))]
    for name, a, b in breaks:
        check("break: planted '%s' changed the text" % name, (a, b) != (src, mod_src))
        check("break: null guard %s is reported" % name, len(null_guard_problems(a, b)) >= 1)
    if os.path.exists(RW_DECOMP):
        dec = open(RW_DECOMP, encoding="utf-8", errors="replace").read()
        check("vanilla still derefs thingClass unguarded (the guard is still needed)",
              "item.thingClass.SameOrSubclassOf<Book>()" in dec, RW_DECOMP)
    else:
        unread("null guard: vanilla decomp not readable: %s" % RW_DECOMP)
    if not os.path.exists(RW_DLL):
        unread("guard target vs Assembly-CSharp.dll: not readable")
        return
    try:
        import lint_harmony_targets as lht
        index = {"types": lht.index_dll(RW_DLL)}
    except ImportError:
        unread("guard target vs Assembly-CSharp.dll: dnfile missing")
        return
    check("guard target exists in the installed Assembly-CSharp.dll", lht.has_member(index, *NTC_TARGET)[0] == "OK",
          lht.has_member(index, *NTC_TARGET))
    check("ThingDef.thingClass field exists", lht.has_member(index, "Verse.ThingDef", "field", "thingClass")[0] == "OK")
    check("sanity: the Assembly-CSharp probe can miss a member",
          lht.has_member(index, "RimWorld.ReadingPolicyDatabase", "method", "NoSuchMethodHere")[0] != "OK")


CDG_DECOMP = "/mnt/d/ClaudeWork/rimmandrake/decomp/rw16/all/RimWorld/DrugPolicy.cs"


def cut_drug_guard_problems(src, mod_src):
    """[problem] for the cut-drug policy repair (BEER_DIAGNOSE_NON_DRUG_3200_LOG_ERRORS /
    RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES): a Harmony prefix on DrugPolicy.ExposeData that, only at
    PostLoadInit and only with the default-on toggle, drops each entry whose drug is no longer a drug or lacks
    CompProperties_Drug (before InitializeIfNeeded sorts by listOrder and NREs), keeps real drugs, and names each
    removal."""
    import re
    out = []
    if not re.search(r"AccessTools\.Method\(typeof\(DrugPolicy\), TargetMethod\)", src) or 'TargetMethod = "ExposeData"' not in src:
        out.append("Install() does not resolve DrugPolicy.ExposeData")
    if not re.search(r"Patch\(target,\s*prefix: new HarmonyMethod\(typeof\(CutDrugPolicyGuard\), nameof\(Prefix\)\)\)", src):
        out.append("no Harmony PREFIX on ExposeData")
    if "if (Scribe.mode != LoadSaveMode.PostLoadInit)\n                return;" not in src:
        out.append("the prefix runs outside PostLoadInit (it would also edit on save)")
    if "if (!RM_PatchesSettings.cutDrugPolicyGuard)\n                return;" not in src:
        out.append("the prefix ignores the toggle")
    if 'EntriesField = "entriesInt"' not in src or ".Field(EntriesField).GetValue<List<DrugPolicyEntry>>()" not in src:
        out.append("the prefix does not read DrugPolicy.entriesInt")
    if "if (drug == null || (drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null))\n                    continue;" not in src:
        out.append("the prefix does not keep only real drugs with CompProperties_Drug")
    if "entries.RemoveAt(i);" not in src or "i = entries.Count - 1; i >= 0; i--" not in src:
        out.append("the prefix does not remove while walking backwards")
    if 'Log.Message(LogTag + " " + drug.defName' not in src:
        out.append("a removal is not named in the log")
    if "public static bool cutDrugPolicyGuard = true;" not in mod_src or 'Scribe_Values.Look(ref cutDrugPolicyGuard, "cutDrugPolicyGuard", true);' not in mod_src:
        out.append("the setting is not default-on in both the field and the Scribe default")
    if "ref RM_PatchesSettings.cutDrugPolicyGuard" not in mod_src or "CutDrugPolicyGuard.Status" not in mod_src:
        out.append("no settings checkbox or status for the repair")
    return out


def cut_drug_guard_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    src, mod_src = rd("Source", "CutDrugPolicyGuard", "CutDrugPolicyGuard.cs"), rd("Source", "RM_PatchesMod.cs")
    src, mod_src = src.replace("\r\n", "\n"), mod_src.replace("\r\n", "\n")
    got = cut_drug_guard_problems(src, mod_src)
    check("cut-drug repair: shipped source", got == [], got)
    breaks = [("the target renamed", src.replace('"ExposeData"', '"ExposeDataX"'), mod_src),
              ("prefix becomes postfix", src.replace("prefix: new HarmonyMethod", "postfix: new HarmonyMethod"), mod_src),
              ("runs at every scribe mode", src.replace("if (Scribe.mode != LoadSaveMode.PostLoadInit)\n                return;", ""), mod_src),
              ("toggle ignored", src.replace("if (!RM_PatchesSettings.cutDrugPolicyGuard)\n                return;", ""), mod_src),
              ("the drug test inverted", src.replace("drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null", "!drug.IsDrug"), mod_src),
              ("CompProperties_Drug check dropped", src.replace("drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null", "drug.IsDrug"), mod_src),
              ("nothing removed", src.replace("entries.RemoveAt(i);", ""), mod_src),
              ("removal unnamed", src.replace('Log.Message(LogTag + " " + drug.defName', 'Log.Message(LogTag + " "'), mod_src),
              ("defaults off", src, mod_src.replace("cutDrugPolicyGuard = true;", "cutDrugPolicyGuard = false;")),
              ("checkbox removed", src, mod_src.replace("ref RM_PatchesSettings.cutDrugPolicyGuard", "ref RM_PatchesSettings.metalStoneNonFlammable"))]
    for name, a, b in breaks:
        check("break: planted '%s' changed the text" % name, (a, b) != (src, mod_src))
        check("break: cut-drug repair %s is reported" % name, len(cut_drug_guard_problems(a, b)) >= 1)
    if os.path.exists(CDG_DECOMP):
        dec = open(CDG_DECOMP, encoding="utf-8", errors="replace").read()
        check("vanilla still prunes only a null drug (the repair is still needed)",
              "x == null || x.drug == null" in dec and "IsDrug)" not in dec.split("PostLoadInit", 1)[-1].split("InitializeIfNeeded", 1)[0], CDG_DECOMP)
    else:
        unread("cut-drug repair: vanilla decomp not readable: %s" % CDG_DECOMP)
    if not os.path.exists(RW_DLL):
        unread("repair target vs Assembly-CSharp.dll: not readable")
        return
    try:
        import lint_harmony_targets as lht
        index = {"types": lht.index_dll(RW_DLL)}
    except ImportError:
        unread("repair target vs Assembly-CSharp.dll: dnfile missing")
        return
    check("repair target exists in the installed Assembly-CSharp.dll",
          lht.has_member(index, "RimWorld.DrugPolicy", "method", "ExposeData")[0] == "OK")
    check("DrugPolicy.entriesInt exists", lht.has_member(index, "RimWorld.DrugPolicy", "field", "entriesInt")[0] == "OK")
    check("sanity: the DrugPolicy probe can miss a member",
          lht.has_member(index, "RimWorld.DrugPolicy", "field", "noSuchFieldHere")[0] != "OK")



# LOVIN_LOGSPAM_DIAGNOSE_IN_PLAY_EVICTIONS: the third-party debug sinks LogSpamOff.cs binds by name.
def log_spam_problems(src, mod_src):
    out = []
    for const, member in (('IntimacyType = "LoveyDoveySexWithEuterpe.SexUtilities"', "Intimacy's type"),
                          ('IntimacySink = "HandNotesToEuterpe"', "Intimacy's log method"),
                          ('MoodChainType = "MoodChainReaction.Hediff_MCRMoodChain"', "Mood Chain's type"),
                          ('MoodChainSink = "DebugLog"', "Mood Chain's log method")):
        if const not in src:
            out.append("%s is not bound as %s" % (member, const))
    if "Bind(harmony, IntimacyType, IntimacySink, nameof(Prefix_Intimacy))" not in src:
        out.append("Intimacy's sink is not patched")
    if "Bind(harmony, MoodChainType, MoodChainSink, nameof(Prefix_MoodChain))" not in src:
        out.append("Mood Chain's sink is not patched")
    if "if (!RM_PatchesSettings.quietThirdPartyLogSpam)\n                return true;" not in src:
        out.append("the prefix ignores the toggle")
    if "first line dropped from" not in src or "return false;\n        }\n    }" not in src:
        out.append("the prefix does not skip the original or never reports its first drop")
    if "harmony.Patch(target, prefix: new HarmonyMethod(typeof(LogSpamOff), prefix));" not in src:
        out.append("no Harmony prefix")
    if "public static bool quietThirdPartyLogSpam = true;" not in mod_src or 'Scribe_Values.Look(ref quietThirdPartyLogSpam, "quietThirdPartyLogSpam", true);' not in mod_src:
        out.append("the setting is not default-on in both the field and the Scribe default")
    if "ref RM_PatchesSettings.quietThirdPartyLogSpam" not in mod_src or "LogSpamOff.Status" not in mod_src:
        out.append("no settings checkbox or status")
    return out


def log_spam_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read().replace("\r\n", "\n")
    src, mod_src = rd("Source", "LogSpamOff", "LogSpamOff.cs"), rd("Source", "RM_PatchesMod.cs")
    got = log_spam_problems(src, mod_src)
    check("log spam off: shipped source", got == [], got)
    breaks = [("Intimacy's method renamed", src.replace('"HandNotesToEuterpe"', '"HandNotes"'), mod_src),
              ("Mood Chain's type renamed", src.replace('"MoodChainReaction.Hediff_MCRMoodChain"', '"MoodChainReaction.X"'), mod_src),
              ("Mood Chain left out", src.replace("Bind(harmony, MoodChainType", "Bind(null, MoodChainType"), mod_src),
              ("toggle ignored", src.replace("if (!RM_PatchesSettings.quietThirdPartyLogSpam)\n                return true;", ""), mod_src),
              ("the original still runs", src.replace("return false;\n        }\n    }", "return true;\n        }\n    }"), mod_src),
              ("defaults off", src, mod_src.replace("quietThirdPartyLogSpam = true;", "quietThirdPartyLogSpam = false;")),
              ("checkbox removed", src, mod_src.replace("ref RM_PatchesSettings.quietThirdPartyLogSpam", "ref RM_PatchesSettings.metalStoneNonFlammable"))]
    for name, a, b in breaks:
        check("break: planted '%s' changed the text" % name, (a, b) != (src, mod_src))
        check("break: log spam off %s is reported" % name, len(log_spam_problems(a, b)) >= 1)

def metal_nonflammable_problems(src, mod_src):
    out = []
    for needle, why in (
            ('MineralCategories = { "Metallic", "Stony", "Gemstones" }', "the categories are not Metallic, Stony, Gemstones"),
            ('OrganicCategories = { "Woody", "Fabric", "Leathery" }', "Woody/Fabric/Leathery are not excluded"),
            ("c.defName == name", "categories are not matched by defName (a mod-free generic match)"),
            ("m.stat == StatDefOf.Flammability", "the Flammability stat is not the one edited"),
            ("sp.statFactors = factors;", "stuffProps.statFactors is not set"),
            ("def.statBases = bases;", "the stuff's own statBases is not set"),
            ("new List<StatModifier>(sp.statFactors)", "the shared statFactors list is edited in place"),
            ("value = 0f", "the value is not 0"),
            ("if (!RM_PatchesSettings.metalStoneNonFlammable)", "the toggle is ignored"),
            ("stuff def(s) changed (", "no startup count line"),
            ("[StaticConstructorOnStartup]", "no startup hook"),
            ("public static string Probe()", "no live probe")):
        if needle not in src:
            out.append(why)
    for banned in ("RSW_", "RUT_", "RM_Steel", "Steel\"") :
        # the generic code names no mod's def; the Probe list legitimately does, so look only above it
        if banned in src.split("public static string Probe()")[0].split("[StaticConstructorOnStartup]")[1]:
            out.append("Apply names a mod def (%s): it must stay generic" % banned)
    if "public static bool metalStoneNonFlammable = true;" not in mod_src or 'Scribe_Values.Look(ref metalStoneNonFlammable, "metalStoneNonFlammable", true);' not in mod_src:
        out.append("the setting is not default-on in both the field and the Scribe default")
    if "ref RM_PatchesSettings.metalStoneNonFlammable" not in mod_src or "MetalNonFlammable.Status" not in mod_src:
        out.append("no settings checkbox or status")
    if "Metal, stone and gem buildings don't burn" not in mod_src:
        out.append("the checkbox label is not the owner-ordered text")
    return out


def metal_nonflammable_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read().replace("\r\n", "\n")
    src, mod_src = rd("Source", "MetalNonFlammable", "MetalNonFlammable.cs"), rd("Source", "RM_PatchesMod.cs")
    got = metal_nonflammable_problems(src, mod_src)
    check("metal non-flammable: shipped source", got == [], got)
    srchash = rd("Assemblies", "RimMandrakePatches.dll.srchash")
    check("metal non-flammable: the built DLL's srchash lists the source", "MetalNonFlammable/MetalNonFlammable.cs" in srchash)
    breaks = [("Stony dropped", src.replace('"Stony", ', ""), mod_src),
              ("Woody no longer excluded", src.replace('"Woody", ', ""), mod_src),
              ("factor left alone", src.replace("sp.statFactors = factors;", ""), mod_src),
              ("own statBases left alone", src.replace("def.statBases = bases;", ""), mod_src),
              ("list edited in place", src.replace("new List<StatModifier>(sp.statFactors)", "sp.statFactors"), mod_src),
              ("toggle ignored", src.replace("if (!RM_PatchesSettings.metalStoneNonFlammable)", "if (false)"), mod_src),
              ("a mod def named in Apply", src.replace("public static void Apply()", "public static void Apply()\n{ var x = \"RSW_Durasteel\";"), mod_src),
              ("defaults off", src, mod_src.replace("metalStoneNonFlammable = true;", "metalStoneNonFlammable = false;")),
              ("checkbox removed", src, mod_src.replace("ref RM_PatchesSettings.metalStoneNonFlammable", "ref RM_PatchesSettings.nullThingClassGuard"))]
    for name, a, b in breaks:
        check("break: planted '%s' changed the text" % name, (a, b) != (src, mod_src))
        check("break: metal non-flammable %s is reported" % name, len(metal_nonflammable_problems(a, b)) >= 1)
    # The def-level rule, offline, on the real def dump: every shipped stuff the C# would touch (mineral category, no organic one).
    env_dump = os.environ.get("RM_DEF_DUMP", "").strip()
    try:
        dump = os.path.join(env_dump or game_paths.DEF_DUMP, "defs", "ThingDef.json")
        import json
        with open(dump, encoding="utf-8") as f:
            defs = json.load(f)["defs"]
    except Exception as e:
        unread("metal non-flammable: def dump unreadable (%s)" % str(e)[:80])
        return
    hit = []
    for t in defs:
        if not t.get("is", {}).get("stuff"):
            continue
        cats = (t["fields"].get("stuffProps") or {}).get("categories") or []
        if set(cats) & {"Metallic", "Stony", "Gemstones"} and not set(cats) & {"Woody", "Fabric", "Leathery"}:
            hit.append(t["defName"])
    check("metal non-flammable: the dump has Steel, an RSW metal, and a custom stone in the covered set",
          {"Steel", "RSW_Durasteel", "RM_Lanternstone"} <= set(hit) and len(hit) >= 40, "%d covered; sample %s" % (len(hit), hit[:5]))


def unmeasured_paths_check():
    """Missing external inputs (DLLs, decomp files, dnfile) in null_guard_check and
    cut_drug_guard_check must record via unread() so main() exits UE.UNMEASURED_RC rather than 0."""
    import contextlib
    import io
    global RW_DECOMP, CDG_DECOMP, RW_DLL

    class _BlockLht:
        def find_spec(self, fullname, path, target=None):
            if fullname == "lint_harmony_targets":
                raise ImportError("blocked for test")
            return None

    def probe(fn, *, rw_decomp=None, cdg_decomp=None, rw_dll=None, block_lht=False):
        global RW_DECOMP, CDG_DECOMP, RW_DLL
        saved = (list(FAILS), list(UNREAD), RW_DECOMP, CDG_DECOMP, RW_DLL,
                 sys.modules.get("lint_harmony_targets"), list(sys.meta_path))
        blocker = _BlockLht()
        try:
            FAILS[:] = []
            UNREAD[:] = []
            if rw_decomp is not None:
                RW_DECOMP = rw_decomp
            if cdg_decomp is not None:
                CDG_DECOMP = cdg_decomp
            if rw_dll is not None:
                RW_DLL = rw_dll
            if block_lht:
                sys.modules.pop("lint_harmony_targets", None)
                sys.meta_path.insert(0, blocker)
            with contextlib.redirect_stdout(io.StringIO()):
                fn()
            return list(UNREAD)
        finally:
            FAILS[:] = saved[0]
            UNREAD[:] = saved[1]
            RW_DECOMP, CDG_DECOMP, RW_DLL = saved[2:5]
            if saved[5] is not None:
                sys.modules["lint_harmony_targets"] = saved[5]
            else:
                sys.modules.pop("lint_harmony_targets", None)
            sys.meta_path[:] = saved[6]

    missing = os.path.join(HERE, "__nonexistent_resource__")
    u3 = probe(null_guard_check, rw_decomp=missing, rw_dll=missing)
    check("unmeasured: null_guard_check records unread when RW_DECOMP and RW_DLL are absent", len(u3) == 2, u3)
    u4 = probe(null_guard_check, rw_decomp=missing, rw_dll=__file__, block_lht=True)
    check("unmeasured: null_guard_check records unread when dnfile is missing",
          len(u4) == 2 and any("dnfile" in s for s in u4), u4)
    u5 = probe(cut_drug_guard_check, cdg_decomp=missing, rw_dll=missing)
    check("unmeasured: cut_drug_guard_check records unread when CDG_DECOMP and RW_DLL are absent", len(u5) == 2, u5)
    u6 = probe(cut_drug_guard_check, cdg_decomp=missing, rw_dll=__file__, block_lht=True)
    check("unmeasured: cut_drug_guard_check records unread when dnfile is missing",
          len(u6) == 2 and any("dnfile" in s for s in u6), u6)


def wasded_pawn_fix_problems(src, mod_src):
    """[problem] for WasdedPawnDrawPathFix: installed from RM_PatchesMod's constructor (before CallAll),
    wrapped in try/catch, gated on addvans.wasdedpawn and on Prefix_DrawPath still having the broken
    Pawn_PathFollower parameter, intercepts Harmony.Patch only for (PawnPath.DrawPath, WASDHarmonyPatch.Prefix_DrawPath),
    and substitutes a parameterless wrapper forwarding to Prefix_DrawPath(null)."""
    import re
    out = []
    if ('TargetModId = "addvans.wasdedpawn"' not in src
            or 'TargetTypeName = "wasdedPawn.WASDHarmonyPatch"' not in src
            or 'TargetPrefixName = "Prefix_DrawPath"' not in src):
        out.append("missing TargetModId, TargetTypeName, or TargetPrefixName constant")
    if "catch (Exception ex)" not in src:
        out.append("Install() is not wrapped in try/catch to protect RM_PatchesMod construction")
    if 'ModLister.GetActiveModWithIdentifier(TargetModId, true) == null' not in src:
        out.append("not gated on addvans.wasdedpawn being active")
    if "ps.Length == 1 && ps[0].ParameterType == typeof(Pawn_PathFollower)" not in src:
        out.append("does not check that Prefix_DrawPath still takes Pawn_PathFollower")
    if "AccessTools.Method(typeof(PawnPath), nameof(PawnPath.DrawPath))" not in src:
        out.append("does not resolve PawnPath.DrawPath")
    if "harmony.CreateProcessor(harmonyPatch)" not in src or "processor.AddPrefix(" not in src or "processor.Patch();" not in src:
        out.append("does not install via CreateProcessor(harmonyPatch).AddPrefix(...).Patch() to avoid self-recursion")
    if "ref HarmonyMethod prefix" not in src or "prefix = replacement;" not in src:
        out.append("Prefix_HarmonyPatch does not take ref HarmonyMethod prefix and assign prefix = replacement")
    if "if (redirected || original == null || prefix == null)" not in src or "original != drawPathMethod || prefix.method != badPrefixMethod" not in src:
        out.append("Harmony.Patch prefix is not short-circuited and restricted to the single (PawnPath.DrawPath, badPrefixMethod) pair")
    if "private static bool Prefix_DrawPath_Fixed()" not in src or "fn(null)" not in src:
        out.append("replacement prefix is not a parameterless wrapper forwarding to Prefix_DrawPath(null)")
    if not re.search(r"public RM_PatchesMod\(ModContentPack content\)\s*:\s*base\(content\)\s*\{[^}]*WasdedPawnDrawPathFix\.Install\(\);", mod_src, re.S):
        out.append("RM_PatchesMod constructor does not call WasdedPawnDrawPathFix.Install() before CallAll")
    return out


def wasded_pawn_fix_check():
    rd = lambda *p: open(os.path.join(HERE, *p), encoding="utf-8").read()
    src = rd("Source", "WasdedPawnDrawPathFix", "WasdedPawnDrawPathFix.cs").replace("\r\n", "\n")
    mod_src = rd("Source", "RM_PatchesMod.cs").replace("\r\n", "\n")
    got = wasded_pawn_fix_problems(src, mod_src)
    check("wasded pawn DrawPath fix: shipped source", got == [], got)
    breaks = [
        ("try/catch removed", src.replace("catch (Exception ex)", "catch (InvalidOperationException ex)"), mod_src),
        ("active-mod gate removed", src.replace("if (ModLister.GetActiveModWithIdentifier(TargetModId, true) == null)\n                    return;", ""), mod_src),
        ("wrong-param signature guard removed", src.replace("ps.Length == 1 && ps[0].ParameterType == typeof(Pawn_PathFollower)", "true"), mod_src),
        ("TargetPrefixName misspelled", src.replace('"Prefix_DrawPath"', '"Prefix_DrawPaths"'), mod_src),
        ("processor.Patch() omitted", src.replace("processor.Patch();", ""), mod_src),
        ("ref dropped from prefix parameter", src.replace("ref HarmonyMethod prefix", "HarmonyMethod prefix"), mod_src),
        ("prefix reassignment omitted", src.replace("prefix = replacement;", ""), mod_src),
        ("filter widened", src.replace("original != drawPathMethod || prefix.method != badPrefixMethod", "false"), mod_src),
        ("not installed in Mod ctor", src, mod_src.replace("WasdedPawnDrawPathFix.Install();", "")),
    ]
    for name, a, b in breaks:
        check("break: planted '%s' changed the text" % name, (a, b) != (src, mod_src))
        check("break: wasded pawn fix %s is reported" % name, len(wasded_pawn_fix_problems(a, b)) >= 1)


def main():
    spec = importlib.util.spec_from_file_location("mp_v", os.path.join(HERE, "validation.py"))
    v = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(v)
    shipped = v.unguarded_ops()
    check("shipped Patches/: every top-level op guarded", shipped == [], shipped)
    anima_check()
    assembly_stamp_check()
    wasded_pawn_fix_check()
    null_guard_check()
    cut_drug_guard_check()
    log_spam_check()
    metal_nonflammable_check()
    unmeasured_paths_check()
    ghosts =ghost_target_ops(os.path.join(HERE, "Patches"))
    check("shipped Patches/: no op on a mod-namespaced def sits outside a FindMod", ghosts == [], ghosts)
    tmp0 = tempfile.mkdtemp()
    try:
        open(os.path.join(tmp0, "Ghost.xml"), "w").write(
            '<Patch><Operation Class="PatchOperationConditional"><xpath>/Defs/FA.D[defName="X"]/P</xpath>'
            '<nomatch Class="PatchOperationAdd"><xpath>/Defs/FA.D[defName="X"]</xpath><value><P></P></value></nomatch></Operation></Patch>')
        got = ghost_target_ops(tmp0)
        check("break: an unguarded Conditional/nomatch Add on a mod def is reported", len(got) == 1, got)
        open(os.path.join(tmp0, "Ghost.xml"), "w").write(
            '<Patch><Operation Class="PatchOperationFindMod"><mods><li>M</li></mods><nomatch Class="PatchOperationAdd">'
            '<xpath>/Defs/FA.D[defName="X"]</xpath><value><P></P></value></nomatch></Operation></Patch>')
        got = ghost_target_ops(tmp0)
        check("break: a FindMod/nomatch Add on a mod def is reported", len(got) == 1, got)
        open(os.path.join(tmp0, "Ghost.xml"), "w").write(
            '<Patch><Operation Class="PatchOperationFindMod"><mods><li>M</li></mods><match Class="PatchOperationConditional">'
            '<xpath>/Defs/FA.D[defName="X"]/P</xpath><nomatch Class="PatchOperationAdd"><xpath>/Defs/FA.D[defName="X"]</xpath>'
            '<value><P></P></value></nomatch></match></Operation></Patch>')
        check("the FindMod-wrapped form is clean", ghost_target_ops(tmp0) == [])
    finally:
        shutil.rmtree(tmp0, ignore_errors=True)
    tmp = tempfile.mkdtemp()
    try:
        pd = os.path.join(tmp, "Patches")
        shutil.copytree(os.path.join(HERE, "Patches"), pd)
        f = os.path.join(pd, "ThirdPartySignConfigErrors_Fix.xml")
        s = open(f, encoding="utf-8").read()
        brk = s.replace('<Operation Class="PatchOperationFindMod">', '<Operation Class="PatchOperationFindMod" MayRequire="Dark.Signs">', 1)
        open(f, "w", encoding="utf-8").write(brk)
        got = v.unguarded_ops(pd)
        check("break: top-level MayRequire is reported as inert", len(got) == 1 and "inert" in got[0][2], got)
        open(f, "w", encoding="utf-8").write(s)
        open(os.path.join(pd, "Bare.xml"), "w").write(
            '<Patch><Operation Class="PatchOperationReplace"><xpath>Defs/X</xpath><value><a/></value></Operation></Patch>')
        got = v.unguarded_ops(pd)
        check("break: a bare Replace is reported unguarded", got == [("Bare.xml", 0, "unguarded PatchOperationReplace")], got)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    # ---- fix_effects_vs_dump_static (MANDRAKEPATCHES_COVERAGE_GAPS_1 offline half) ----
    import copy
    ops = v.leaf_ops()
    try:
        rows, active = v._dump_inputs(sorted(set(o["type"] for o in ops)))
        installed = v._installed_names()
    except Exception as e:
        rows = None
        unread("fix effects vs dump: %s" % e)
        dump_unread = True
    else:
        dump_unread = False
    if rows:
        import collections
        kinds = collections.Counter(o["cls"] for o in ops)
        check("sanity probe: >= 15 leaf ops read (22 after the 2026-10-18 donor retirements) incl. Replace/Add/Remove", len(ops) >= 15 and all(kinds[k] for k in ("Replace", "Add", "Remove")), kinds)
        checked, skipped, bad = v.effect_findings(ops, rows, active, installed)
        # PATCHES_EFFECTFLOOR_FIX_FIVE_DONORS_NAPPING: the floor counts ops checked PLUS ops whose donor is inactive (named,
        # never passed: see the next check), so a smaller live list cannot redden a suite whose every op is accounted for.
        covered = checked + skipped.get("donor mod inactive", 0)
        check("shipped fixes vs the load-14 dump: %d checked, all show their effect (skipped %s)" % (checked, skipped),
              checked >= 1 and covered >= 15 and bad == [], (covered, bad[:3]))
        check("inactive donors are named, not passed", skipped["donor mod inactive"] >= 1, skipped)

        def fx(tag, mut, must, ops_=None, active_=None, installed_=None, expect_n=1, rows_=None):
            r2 = copy.deepcopy(rows_ if rows_ is not None else rows)
            mut(r2)
            got = v.effect_findings(ops_ or ops, r2, active_ if active_ is not None else active, installed_ if installed_ is not None else installed)[2]
            check("break fix: %-52s -> %s" % (tag, must[:30]), any(must in g for g in got), got)

        def first(cls, ty):
            return next(o for o in ops if o["cls"] == cls and o["type"] == ty and all(any(g.lower() in active for g in grp) for grp in o["guards"]))
        def staged(o, fields):
            """A donor the dump's mod set lacks (MiningCo. DrillTurret, the Buzzers) still gets its breaks: the fixture makes
            it active and installed and puts its patched def in a copy of the dump, and the control below proves that copy
            passes before any break is planted. -> (rows, active, installed)."""
            g = {x.lower() for grp in o["guards"] for x in grp}
            r2 = copy.deepcopy(rows)
            if r2.get(o["type"]) is None:
                r2[o["type"]] = {}
            r2[o["type"]][o["name"]] = {"defName": o["name"], "defType": o["type"], "fields": fields}
            return r2, active | g, installed | g

        wg = next(o for o in ops if o["cls"] == "Replace" and o["type"] == "WorkGiverDef")
        wg_rows, wg_active, wg_installed = staged(wg, {"workType": dict(wg["pairs"])["workType"]})
        ck = v.effect_findings([wg], wg_rows, wg_active, wg_installed)
        check("fixture control: the staged %s donor's patched def shows its effect" % wg["name"], ck[0] == 1 and ck[2] == [], ck)
        fx("turret job reverts to Mining", lambda r: r["WorkGiverDef"][wg["name"]]["fields"].__setitem__("workType", "Mining"), "workType",
           ops_=[wg], active_=wg_active, installed_=wg_installed, rows_=wg_rows)
        sg = first("Add", "ThingDef")
        fx("a sign loses its config-error field", lambda r: r["ThingDef"][sg["name"]]["fields"].__setitem__(sg["pairs"][0][0], False), sg["pairs"][0][0])
        wo = first("Replace", "WorldObjectDef")
        fx("settlement icon back to 1", lambda r: r["WorldObjectDef"][wo["name"]]["fields"].__setitem__("expandingIconDrawSize", 1.0), "expandingIconDrawSize")
        # the BiomeDef animal Removes retired with their donors; any active Remove serves (2026-11: Base_Player's AnimaTrees,
        # an xpath predicate leaf whose removed value lives in `gone`)
        rm = next(o for o in ops if o["cls"] == "Remove" and all(any(g.lower() in active for g in grp) for grp in o["guards"]))
        fld = rm["rest"].strip("/").split("/")[0]
        tok = (rm["gone"] or [rm["rest"].rstrip("/").split("/")[-1]])[0]
        fx("a removed value reappears (%s %s/%s)" % (rm["name"], fld, tok),
           lambda r: r[rm["type"]][rm["name"]]["fields"].__setitem__(fld, list(r[rm["type"]][rm["name"]]["fields"].get(fld) or []) + [tok]),
           "still in the dump")
        rp = next(o for o in ops if o["cls"] == "Replace" and o["type"] == "RulePackDef")
        rp_rows, rp_active, rp_installed = staged(rp, {"rulePack": {"rulesStrings": [dict(rp["pairs"])["li"]]}})
        ck = v.effect_findings([rp], rp_rows, rp_active, rp_installed)
        check("fixture control: the staged %s donor's patched def shows its effect" % rp["name"], ck[0] == 1 and ck[2] == [], ck)
        fx("the doubled apostrophe rule comes back", lambda r: r["RulePackDef"][rp["name"]]["fields"].__setitem__("rulePack", {"rulesStrings": ["maybeApostrophe->''"]}), "replaced-away",
           ops_=[rp], active_=rp_active, installed_=rp_installed, rows_=rp_rows)
        # GRiNDTerra's tex-path fixes were this break's fixture; they retired with that donor (2026-10-18). Any other active
        # PawnKindDef Replace with a `gone` texPath serves; none left means this break has nothing to bite, said aloud.
        pk = next((o for o in ops if o["cls"] == "Replace" and o["type"] == "PawnKindDef" and o["gone"] and all(any(g.lower() in active for g in grp) for grp in o["guards"])), None)
        if pk is not None:
            fx("an old texPath is still live (%s)" % pk["name"], lambda r: r["PawnKindDef"][pk["name"]]["fields"].__setitem__("lifeStages", [{"x": {"texPath": pk["gone"][0]}}]), "replaced-away")
        else:
            print("  skip break: no active PawnKindDef texPath Replace remains to break (UNMEASURED, not passed)")
        fx("an active donor's def vanishes (%s)" % wg["name"], lambda r: r["WorkGiverDef"].pop(wg["name"]), "not in the dump",
           ops_=[wg], active_=wg_active, installed_=wg_installed, rows_=wg_rows)
        fx("a FindMod name that no installed mod has", lambda r: None, "no installed mod is called",
           ops_=[wg], active_=wg_active, installed_=wg_installed - {g.lower() for g in wg["guards"][0]}, rows_=wg_rows)
        gone_names = {g.lower() for grp in wg["guards"] for g in grp}
        ck = v.effect_findings([wg], wg_rows, wg_active - gone_names, wg_installed)
        check("break: the same op with its donor INACTIVE is skipped, not flagged", ck[0] == 0 and ck[1]["donor mod inactive"] == 1 and ck[2] == [], ck)
        ck = v.effect_findings([dict(wg, type="NoSuchDumpedType")], dict(wg_rows, NoSuchDumpedType=None), wg_active, wg_installed)
        check("an undumped type is skipped and named", ck[0] == 0 and ck[1]["type not dumped"] == 1, ck)

        import runner
        from northstar_driver.session import FastSession
        from northstar_driver.transport import MockGame, MockTransport

        def chain(r_, active_=active):
            saved = v._dump_inputs
            v._dump_inputs = lambda types: (r_, active_)
            try:
                own = v.Suite("MandrakePatches")
                own.toggles = []
                own.chains = [(n, f) for n, f in v.suite.chains if n == "fix_effects_vs_dump_static"]
                with FastSession(transport=MockTransport(MockGame()), strict=False) as sess:
                    res = runner.run_suite(own, sess, anchor=None, mod=None)
            finally:
                v._dump_inputs = saved
            return dict((c["name"], c["verdict"]) for ch in res["chains"] for c in ch["components"])
        check("chain PASSes on the shipped patches", list(chain(rows).values()) == ["PASS"], chain(rows))
        check("chain PASSes with the staged DrillTurret donor active", list(chain(wg_rows, wg_active).values()) == ["PASS"],
              chain(wg_rows, wg_active))
        r9 = copy.deepcopy(wg_rows)
        r9["WorkGiverDef"][wg["name"]]["fields"]["workType"] = "Mining"
        check("chain reddens when a fix did not take", list(chain(r9, wg_active).values()) == ["FAIL"], chain(r9, wg_active))
    if FAILS:
        print("\n%d MandrakePatches selftest(s) FAILED" % len(FAILS))
        return 1
    if not rows and not dump_unread:
        unread("fix effects vs dump did not run")
    if UNREAD:
        # a FAIL wins over an UNMEASURED; with none, a check that could not look makes the whole run
        # UNMEASURED, never a silent pass (unmeasured_exit.py): exit 0 here read green where the game
        # install, the decomp tree or the def dump was absent, never proving what it claims.
        print("\n%s (%d could not look)" % (UE.UNMEASURED_PHRASE, len(UNREAD)))
        return UE.UNMEASURED_RC
    print("\nall MandrakePatches selftests passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
