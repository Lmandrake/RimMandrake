#!/usr/bin/env python3
"""Offline acceptance check for RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES.

Verifies that saved DrugPolicy entries whose ThingDef is no longer a drug or no longer carries
CompProperties_Drug (specifically RM_RimeNoduleEuphoric after commit 379b8cb7707) are pruned in a
Harmony PREFIX on DrugPolicy.ExposeData during LoadSaveMode.PostLoadInit -- BEFORE vanilla
DrugPolicy.InitializeIfNeeded sorts entries by e.drug.GetCompProperties<CompProperties_Drug>().listOrder
and throws a NullReferenceException that prevents any Harmony Postfix from running.

Checks both:
  1. RimMandrake.TerminalBiomes (RM_HydrocarbonKernel.cs + RM_HydrocarbonLife.cs): standalone pruning
     of inedible RM_HydrocarbonLife defs (RM_RimeNoduleEuphoric) even when MandrakePatches is absent.
  2. RimMandrake.Patches (CutDrugPolicyGuard.cs): prefix pruning of any non-drug or comp-less drug so
     DrugPolicy.InitializeIfNeeded never NREs before the guard runs.
  3. Installed Assembly-CSharp.dll target existence + decompiled DrugPolicy.cs vanilla invariant +
     RM_TheChillFloraProducts.xml def invariant + planted-fault mutants (every mutant must go red).

Run:
    python3 src/RimMandrake/TerminalBiomes/selftest_prune_jelly_drug_policy.py
"""
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
UTILS = os.path.join(REPO, "src", "RimMandrake", "Utils")
sys.path.insert(0, UTILS)

import game_paths as GP  # noqa: E402

HYDRO_CS = os.path.join(HERE, "Source", "RM_HydrocarbonLife.cs")
KERNEL_CS = os.path.join(HERE, "Source", "Kernel", "RM_HydrocarbonKernel.cs")
PRODUCTS_XML = os.path.join(HERE, "Defs", "ThingDefs_Items", "RM_TheChillFloraProducts.xml")
CDG_CS = os.path.join(REPO, "src", "RimMandrake", "MandrakePatches", "Source", "CutDrugPolicyGuard", "CutDrugPolicyGuard.cs")
DECOMP_DP = "/mnt/d/ClaudeWork/rimmandrake/decomp/rw16/all/RimWorld/DrugPolicy.cs"
RW_DLL = next(
    (p for p in (
        os.path.join(GP.GAME_DIR, "Assembly-CSharp.dll"),
        os.path.join(GP.GAME_DIR, "RimWorldWin64_Data", "Managed", "Assembly-CSharp.dll"),
    ) if os.path.exists(p)),
    os.path.join(GP.GAME_DIR, "Assembly-CSharp.dll"),
)

FAILS = []


def check(name, cond, detail=""):
    print("%s  %s%s" % ("ok  " if cond else "FAIL", name, (" -- %s" % detail) if detail else ""))
    if not cond:
        FAILS.append(name)


def rd(path):
    return open(path, encoding="utf-8").read().replace("\r\n", "\n")


def terminalbiomes_problems(hydro_src, kernel_src):
    """Return list of contract faults for TerminalBiomes' DrugPolicy.ExposeData prefix."""
    out = []
    if "ShouldPruneDrugPolicyEntry(bool entryHasDef, bool isHydrocarbon, bool isDrug, bool hasDrugComp)" not in kernel_src:
        out.append("RM_HydrocarbonKernel lacks ShouldPruneDrugPolicyEntry(entryHasDef, isHydrocarbon, isDrug, hasDrugComp)")
    if "entryHasDef && isHydrocarbon && (!isDrug || !hasDrugComp)" not in kernel_src:
        out.append("ShouldPruneDrugPolicyEntry does not require entryHasDef && isHydrocarbon && (!isDrug || !hasDrugComp)")

    m = re.search(
        r"\[HarmonyPatch\(typeof\(DrugPolicy\),\s*nameof\(DrugPolicy\.ExposeData\)\)\]\s*"
        r"public static class RM_Patch_HydrocarbonDrugPolicyPrune\s*\{(.*)\Z",
        hydro_src,
        re.S,
    )
    if not m:
        out.append("RM_HydrocarbonLife.cs lacks [HarmonyPatch(typeof(DrugPolicy), nameof(DrugPolicy.ExposeData))] RM_Patch_HydrocarbonDrugPolicyPrune")
        return out
    body = m.group(1)
    # Trim to end of RM_Patch_HydrocarbonDrugPolicyPrune class block if another class follows.
    depth = 1
    end_idx = len(body)
    for idx, ch in enumerate(body):
        if ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                end_idx = idx
                break
    cls = body[:end_idx]

    if "[HarmonyPrefix]" not in cls or "public static void Prefix(DrugPolicy __instance)" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune must be a [HarmonyPrefix] (a Postfix never runs after InitializeIfNeeded NREs)")
    if "[HarmonyPostfix]" in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune uses [HarmonyPostfix] instead of [HarmonyPrefix]")
    if 'AccessTools.FieldRefAccess<DrugPolicy, List<DrugPolicyEntry>>("entriesInt")' not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not bind DrugPolicy.entriesInt via FieldRefAccess")
    if "if (Scribe.mode != LoadSaveMode.PostLoadInit || __instance == null)" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not guard on Scribe.mode == LoadSaveMode.PostLoadInit")
    if "for (int i = entries.Count - 1; i >= 0; i--)" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not walk entries backwards")
    if "RM_HydrocarbonKernel.ShouldPruneDrugPolicyEntry(" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not delegate decision to RM_HydrocarbonKernel.ShouldPruneDrugPolicyEntry")
    if "drug.HasModExtension<RM_HydrocarbonLife>()" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not check RM_HydrocarbonLife modExtension")
    if "drug.IsDrug" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not check drug.IsDrug")
    if "drug.GetCompProperties<CompProperties_Drug>() != null" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not check CompProperties_Drug")
    if "entries.RemoveAt(i);" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not remove matched entries")
    if "drug.defName" not in cls or "__instance.label" not in cls:
        out.append("RM_Patch_HydrocarbonDrugPolicyPrune does not log drug.defName and policy label")
    return out


def cut_drug_guard_prefix_problems(cdg_src):
    """Return list of contract faults for MandrakePatches' CutDrugPolicyGuard prefix repair."""
    out = []
    if not re.search(r"Patch\(target,\s*prefix:\s*new HarmonyMethod\(typeof\(CutDrugPolicyGuard\),\s*nameof\(Prefix\)\)\)", cdg_src):
        out.append("CutDrugPolicyGuard does not patch DrugPolicy.ExposeData as a Harmony prefix (Postfix fails when CompProperties_Drug is missing)")
    if "public static void Prefix(DrugPolicy __instance)" not in cdg_src:
        out.append("CutDrugPolicyGuard lacks Prefix(DrugPolicy __instance)")
    if "if (Scribe.mode != LoadSaveMode.PostLoadInit)\n                return;" not in cdg_src:
        out.append("CutDrugPolicyGuard does not guard on PostLoadInit")
    if "if (!RM_PatchesSettings.cutDrugPolicyGuard)\n                return;" not in cdg_src:
        out.append("CutDrugPolicyGuard ignores RM_PatchesSettings.cutDrugPolicyGuard")
    if "drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null" not in cdg_src:
        out.append("CutDrugPolicyGuard does not prune entries missing CompProperties_Drug alongside !IsDrug")
    if ('const string EntriesField = "entriesInt";' not in cdg_src
            or 'Traverse.Create(__instance).Field(EntriesField).GetValue<List<DrugPolicyEntry>>()' not in cdg_src):
        out.append("CutDrugPolicyGuard does not read DrugPolicy.entriesInt")
    if "entries.RemoveAt(i);" not in cdg_src:
        out.append("CutDrugPolicyGuard does not remove entries")
    return out


def main():
    hydro_src = rd(HYDRO_CS)
    kernel_src = rd(KERNEL_CS)
    cdg_src = rd(CDG_CS)

    # 1. Shipped TerminalBiomes source
    tb_bad = terminalbiomes_problems(hydro_src, kernel_src)
    check("TerminalBiomes DrugPolicy.ExposeData prefix contract", tb_bad == [], tb_bad)

    # 2. Shipped MandrakePatches CutDrugPolicyGuard source
    cdg_bad = cut_drug_guard_prefix_problems(cdg_src)
    check("MandrakePatches CutDrugPolicyGuard prefix contract", cdg_bad == [], cdg_bad)

    # 3. Def invariant: RM_RimeNoduleEuphoric is hydrocarbon, non-ingestible, no CompProperties_Drug
    root = ET.parse(PRODUCTS_XML).getroot()
    defs = [d for d in root.findall("ThingDef") if d.findtext("defName") == "RM_RimeNoduleEuphoric"]
    check("RM_RimeNoduleEuphoric ThingDef exists once", len(defs) == 1, len(defs))
    if defs:
        d = defs[0]
        has_hc = d.find("modExtensions/li[@Class='RimMandrake.TerminalBiomes.RM_HydrocarbonLife']") is not None
        has_ing = d.find("ingestible") is not None
        has_comp = d.find("comps/li[@Class='CompProperties_Drug']") is not None
        check("RM_RimeNoduleEuphoric carries RM_HydrocarbonLife and lacks ingestible + CompProperties_Drug",
              has_hc and not has_ing and not has_comp,
              "hc=%s ing=%s comp=%s" % (has_hc, has_ing, has_comp))

    # 4. Planted-fault mutants (only when shipped source passes, so RED-before-fix is unambiguous)
    if not tb_bad:
        tb_mutants = [
            ("postfix instead of prefix", hydro_src.replace("[HarmonyPrefix]", "[HarmonyPostfix]", 1), kernel_src),
            ("runs outside PostLoadInit", hydro_src.replace("if (Scribe.mode != LoadSaveMode.PostLoadInit || __instance == null)", "if (__instance == null)", 1), kernel_src),
            ("drops CompProperties_Drug check", hydro_src.replace("drug.GetCompProperties<CompProperties_Drug>() != null", "true", 1), kernel_src),
            ("drops RM_HydrocarbonLife guard", hydro_src.replace("drug.HasModExtension<RM_HydrocarbonLife>()", "true", 1), kernel_src),
            ("drops entries.RemoveAt", hydro_src.replace("entries.RemoveAt(i);", "", 1), kernel_src),
            ("drops log defName", hydro_src.replace("drug.defName", '"item"', 1), kernel_src),
            ("wrong entriesInt field", hydro_src.replace('"entriesInt"', '"entriesWrong"', 1), kernel_src),
            ("kernel keeps comp-less drug", hydro_src, kernel_src.replace("(!isDrug || !hasDrugComp)", "(!isDrug)", 1)),
            ("kernel prunes non-hydrocarbon", hydro_src, kernel_src.replace("entryHasDef && isHydrocarbon && (!isDrug || !hasDrugComp)", "entryHasDef && (!isDrug || !hasDrugComp)", 1)),
        ]
        for label, mh, mk in tb_mutants:
            check("TB mutant '%s' changed text" % label, (mh, mk) != (hydro_src, kernel_src))
            got = terminalbiomes_problems(mh, mk)
            check("TB mutant '%s' goes red" % label, bool(got), (got or ["-"])[0])

    if not cdg_bad:
        cdg_mutants = [
            ("postfix instead of prefix", cdg_src.replace("prefix: new HarmonyMethod", "postfix: new HarmonyMethod", 1)),
            ("drops CompProperties_Drug check", cdg_src.replace("drug.IsDrug && drug.GetCompProperties<CompProperties_Drug>() != null", "drug.IsDrug", 1)),
            ("runs outside PostLoadInit", cdg_src.replace("if (Scribe.mode != LoadSaveMode.PostLoadInit)\n                return;", "", 1)),
            ("ignores toggle", cdg_src.replace("if (!RM_PatchesSettings.cutDrugPolicyGuard)\n                return;", "", 1)),
            ("wrong entriesInt field", cdg_src.replace('EntriesField = "entriesInt"', 'EntriesField = "entriesWrong"', 1)),
            ("drops RemoveAt", cdg_src.replace("entries.RemoveAt(i);", "", 1)),
        ]
        for label, mc in cdg_mutants:
            check("CDG mutant '%s' changed text" % label, mc != cdg_src)
            got = cut_drug_guard_prefix_problems(mc)
            check("CDG mutant '%s' goes red" % label, bool(got), (got or ["-"])[0])

    # 5. Vanilla decomp invariant: ExposeData calls InitializeIfNeeded which dereferences GetCompProperties<CompProperties_Drug>().listOrder
    if os.path.exists(DECOMP_DP):
        dec = rd(DECOMP_DP)
        check("vanilla DrugPolicy.ExposeData still prunes only null drugs then calls InitializeIfNeeded",
              "x == null || x.drug == null" in dec
              and "InitializeIfNeeded(overwriteExisting: false);" in dec
              and "GetCompProperties<CompProperties_Drug>().listOrder" in dec,
              DECOMP_DP)
    else:
        print("skip  vanilla decomp not readable (UNMEASURED): %s" % DECOMP_DP)

    # 6. Installed Assembly-CSharp.dll targets exist
    if os.path.exists(RW_DLL):
        try:
            import lint_harmony_targets as lht
            index = {"types": lht.index_dll(RW_DLL)}
            check("Assembly-CSharp.dll has RimWorld.DrugPolicy.ExposeData",
                  lht.has_member(index, "RimWorld.DrugPolicy", "method", "ExposeData")[0] == "OK")
            check("Assembly-CSharp.dll has RimWorld.DrugPolicy.entriesInt",
                  lht.has_member(index, "RimWorld.DrugPolicy", "field", "entriesInt")[0] == "OK")
            check("Assembly-CSharp.dll has RimWorld.CompProperties_Drug.listOrder",
                  lht.has_member(index, "RimWorld.CompProperties_Drug", "field", "listOrder")[0] == "OK")
            check("sanity: probe misses non-existent DrugPolicy field",
                  lht.has_member(index, "RimWorld.DrugPolicy", "field", "noSuchFieldHere")[0] != "OK")
        except ImportError:
            print("skip  Assembly-CSharp.dll probe: dnfile missing (UNMEASURED)")
    else:
        print("skip  Assembly-CSharp.dll not readable (UNMEASURED)")

    # 7. The live prover's own cases (prove_jelly_policy_live.py): each broken clause reads FAIL or UNMEASURED, the sound
    #    cases PASS on the game's own 1.7 log lines, and its --load path names only tools of the live bridge census.
    #    Until 2026-12-11 no registered test ran them, and the prover could not measure on any game.
    sys.path.insert(0, HERE)
    import prove_jelly_policy_live as prover
    check("live prover selftest (prove_jelly_policy_live.py --selftest)", prover.selftest() == 0)

    print("\n%s" % ("ALL OK" if not FAILS else "FAILED (%d): %s" % (len(FAILS), FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
