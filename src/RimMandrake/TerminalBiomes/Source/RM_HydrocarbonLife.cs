using System;
using System.Collections.Generic;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using Verse;

namespace RimMandrake.TerminalBiomes
{
    // Owner, 2026-12-05, on the Chill: "This is also a hydrocarbon-based life form ... We can't eat anything on that
    // side, different biochemistry ... hydrocarbon-based life is inedible to us, it would be like drinking propane."
    // Every Chill race carries this marker. Its items carry no ingestible at all (validation.hydrocarbon_life_checks);
    // its corpses stay ingestible to the engine, so RM_Patch_HydrocarbonInedible refuses them to every eater that is not
    // hydrocarbon life itself.
    public class RM_HydrocarbonLife : DefModExtension
    {
    }

    // The Oddu: "ONE image that's open and ONE that's closed". Open is the kind's bodyGraphicData, closed its
    // stationaryGraphicData; RM_HydrocarbonKernel.ShellClosed picks by state.
    public class RM_AuroraShell : DefModExtension
    {
    }

    // The Oddu and the Tarnn never move and show one picture from every direction. Standing, the kind pins the facing
    // (useFixedRotation South, the engine's own field); lying (downed, dormant, dead) RM_Patch_SessileLying keeps it
    // South and level, because the engine's west mesh is a mirrored plane (GraphicMeshSet: meshes[3] flipped).
    public class RM_Sessile : DefModExtension
    {
    }

    public static class RM_HydrocarbonUtil
    {
        // PawnRenderer's own pawn (private readonly Pawn pawn): BodyAngle runs for every pawn every frame, so a field
        // ref, not FieldInfo.GetValue.
        public static readonly AccessTools.FieldRef<PawnRenderer, Pawn> RendererPawn = AccessTools.FieldRefAccess<PawnRenderer, Pawn>("pawn");

        private static HashSet<RaceProperties> hydrocarbonRaces;

        public static bool IsHydrocarbonRace(RaceProperties race)
        {
            if (hydrocarbonRaces == null)
            {
                var set = new HashSet<RaceProperties>();
                foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
                {
                    if (d.race != null && d.HasModExtension<RM_HydrocarbonLife>())
                    {
                        set.Add(d.race);
                    }
                }
                hydrocarbonRaces = set;
            }
            return race != null && hydrocarbonRaces.Contains(race);
        }

        public static bool IsHydrocarbonFood(ThingDef food)
        {
            if (food == null)
            {
                return false;
            }
            if (food.HasModExtension<RM_HydrocarbonLife>())
            {
                return true;
            }
            ThingDef source = food.IsCorpse ? food.ingestible?.sourceDef : null;
            return source != null && source.HasModExtension<RM_HydrocarbonLife>();
        }

        // The drowned aurora lives in Diving Interaction (a hard dependency in About.xml, but not an assembly
        // reference of this project), so it is read by name: RM_MapComponent_ChillDrownedAurora.CurrentAuroraIntensity,
        // 0..1, 0 off the Chill seabed or with its sensing switched off.
        private const string AuroraType = "RimMandrake.DivingInteraction.RM_MapComponent_ChillDrownedAurora";
        private static bool auroraLooked;
        private static Type auroraType;
        private static PropertyInfo auroraIntensity;

        public static bool TryAurora(Map map, out float intensity)
        {
            intensity = 0f;
            if (map == null)
            {
                return false;
            }
            if (!auroraLooked)
            {
                auroraType = GenTypes.GetTypeInAnyAssembly(AuroraType);
                auroraIntensity = auroraType?.GetProperty("CurrentAuroraIntensity", BindingFlags.Public | BindingFlags.Instance);
                auroraLooked = true;
                if (auroraIntensity == null)
                {
                    Log.Warning("[RM TerminalBiomes] " + AuroraType + ".CurrentAuroraIntensity not found: the Oddu stays open.");
                }
            }
            if (auroraIntensity == null)
            {
                return false;
            }
            MapComponent comp = map.GetComponent(auroraType);
            if (comp == null)
            {
                return false;
            }
            intensity = (float)auroraIntensity.GetValue(comp);
            return true;
        }

        public static bool ShellClosed(Pawn pawn)
        {
            bool readable = TryAurora(pawn.MapHeld, out float intensity);
            return RM_HydrocarbonKernel.ShellClosed(pawn.Dead, !pawn.Dead && pawn.Downed, readable, intensity);
        }
    }

    [HarmonyPatch(typeof(RaceProperties), nameof(RaceProperties.CanEverEat), new[] { typeof(ThingDef) })]
    public static class RM_Patch_HydrocarbonInedible
    {
        [HarmonyPostfix]
        public static void Postfix(RaceProperties __instance, ThingDef t, ref bool __result)
        {
            if (__result && !RM_HydrocarbonKernel.MayEat(RM_HydrocarbonUtil.IsHydrocarbonFood(t), RM_HydrocarbonUtil.IsHydrocarbonRace(__instance)))
            {
                __result = false;
            }
        }
    }

    // PawnRenderNodeWorker_AnimalBody.GetGraphicState is protected: patched by name. Vanilla returns Stationary
    // whenever the kind has a stationaryGraphicData and the pawn is spawned and still, which for the Oddu is always.
    [HarmonyPatch(typeof(PawnRenderNodeWorker_AnimalBody), "GetGraphicState")]
    public static class RM_Patch_OdduShellPicture
    {
        [HarmonyPostfix]
        public static void Postfix(PawnRenderNode node, PawnDrawParms parms, ref GraphicStateDef __result)
        {
            Pawn pawn = parms.pawn;
            if (pawn == null || node.tree?.currentAnimation != null || !pawn.def.HasModExtension<RM_AuroraShell>())
            {
                return;
            }
            if (pawn.ageTracker?.CurKindLifeStage?.stationaryGraphicData == null)
            {
                return;
            }
            if (RM_HydrocarbonUtil.ShellClosed(pawn))
            {
                __result = GraphicStateDefOf.Stationary;
            }
            else if (__result == GraphicStateDefOf.Stationary)
            {
                __result = null;
            }
        }
    }

    [HarmonyPatch(typeof(PawnRenderer), nameof(PawnRenderer.LayingFacing))]
    public static class RM_Patch_SessileLyingFacing
    {
        [HarmonyPostfix]
        public static void Postfix(PawnRenderer __instance, ref Rot4 __result)
        {
            if (RM_HydrocarbonUtil.RendererPawn(__instance) is Pawn pawn && pawn.def.HasModExtension<RM_Sessile>())
            {
                __result = Rot4.South;
            }
        }
    }

    [HarmonyPatch(typeof(PawnRenderer), nameof(PawnRenderer.BodyAngle))]
    public static class RM_Patch_SessileLyingAngle
    {
        [HarmonyPostfix]
        public static void Postfix(PawnRenderer __instance, ref float __result)
        {
            if (RM_HydrocarbonUtil.RendererPawn(__instance) is Pawn pawn && pawn.def.HasModExtension<RM_Sessile>())
            {
                __result = 0f;
            }
        }
    }

    // RIMMANDRAKE_PRUNE_JELLY_FROM_OLD_DRUG_POLICIES: saves made before 379b8cb7707 keep RM_RimeNoduleEuphoric inside
    // each DrugPolicy. Vanilla DrugPolicy.ExposeData prunes only null entries at PostLoadInit and then calls
    // InitializeIfNeeded(false), which sorts entries by e.drug.GetCompProperties<CompProperties_Drug>().listOrder.
    // Because RM_RimeNoduleEuphoric lost both <ingestible> and CompProperties_Drug, SortBy throws a
    // NullReferenceException inside ExposeData, preventing any Harmony Postfix from running and leaving the entry in
    // place so Pawn_DrugPolicyTracker logs "RM_RimeNoduleEuphoric is not ingestible." on every drug check. Pruning in
    // a Prefix at PostLoadInit removes it before InitializeIfNeeded runs.
    [HarmonyPatch(typeof(DrugPolicy), nameof(DrugPolicy.ExposeData))]
    public static class RM_Patch_HydrocarbonDrugPolicyPrune
    {
        private static readonly AccessTools.FieldRef<DrugPolicy, List<DrugPolicyEntry>> EntriesRef =
            AccessTools.FieldRefAccess<DrugPolicy, List<DrugPolicyEntry>>("entriesInt");

        [HarmonyPrefix]
        public static void Prefix(DrugPolicy __instance)
        {
            if (Scribe.mode != LoadSaveMode.PostLoadInit || __instance == null)
            {
                return;
            }
            List<DrugPolicyEntry> entries = EntriesRef(__instance);
            if (entries == null)
            {
                return;
            }
            for (int i = entries.Count - 1; i >= 0; i--)
            {
                ThingDef drug = entries[i]?.drug;
                if (!RM_HydrocarbonKernel.ShouldPruneDrugPolicyEntry(
                        drug != null,
                        drug != null && drug.HasModExtension<RM_HydrocarbonLife>(),
                        drug != null && drug.IsDrug,
                        drug != null && drug.GetCompProperties<CompProperties_Drug>() != null))
                {
                    continue;
                }
                entries.RemoveAt(i);
                Log.Message("[RM TerminalBiomes] pruned inedible hydrocarbon item " + drug.defName
                    + " from saved drug policy '" + __instance.label + "'.");
            }
        }
    }
}
