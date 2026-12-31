using System;
using System.Collections.Generic;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>A helper that is no person of flesh (a droid) lends its hands and nothing more: while it steadies or carries, the player can neither
    /// draft it nor order it. A person who helps stays a colonist like any other.</summary>
    public static class RSW_Helpers
    {
        public static bool LendsHandsOnly(Pawn p)
        {
            if (p == null || (p.RaceProps.Humanlike && p.RaceProps.IsFlesh)) return false;
            if (JawaKitMemory.Instance?.SteadiesSomebody(p) == true) return true;
            RSW_LoadPair e = RSW_Loads.pairs.Count == 0 ? null : RSW_Loads.Of(p);
            return e != null && e.second == p;
        }
    }

    public static class Patch_HelperNoDraft
    {
        public static void Postfix(Pawn ___pawn, ref bool __result) { if (__result && RSW_Helpers.LendsHandsOnly(___pawn)) __result = false; }
    }

    public static class Patch_HelperNoOrders
    {
        public static void Postfix(Pawn pawn, ref AcceptanceReport __result)
        {
            if (__result.Accepted && RSW_Helpers.LendsHandsOnly(pawn)) __result = "RSW_Second_NoOrders".Translate(pawn.LabelShortCap);
        }
    }

    /// <summary>A finished piece goes from the bench straight into the maker's hands. One too heavy for him is set down, and he calls a second.</summary>
    public static class Patch_FinishedLoad
    {
        public static void Postfix(Toil __result)
        {
            Action finish = __result.initAction;
            __result.initAction = () =>
            {
                Pawn p = __result.actor;
                finish();
                Thing t = p.carryTracker?.CarriedThing;
                if (t == null || p.CurJobDef != JobDefOf.HaulToCell || p.CurJob.targetA.Thing != t || p.Faction != Faction.OfPlayerSilentFail || !RSW_Loads.TooHeavy(p, t)) return;
                LocalTargetInfo store = p.CurJob.targetB;       // the bill may name its own stockpile
                if (!p.carryTracker.TryDropCarriedThing(p.Position, ThingPlaceMode.Near, out Thing lies)) return;
                Job call = lies == null || !lies.Spawned ? null : HaulAIUtility.HaulToStorageJob(p, lies, false);
                if (call != null && call.def == JawaKitDefOf.RSW_CallSecond) call.targetC = store;
                if (call != null) p.jobs.StartJob(call, JobCondition.InterruptForced);
                else p.jobs.EndCurrentJob(JobCondition.InterruptForced);
            };
        }
    }

    /// <summary>The look that a statue keeps of its model, in the place the game leaves for mods.</summary>
    public class RSW_StatueLook : IExposable
    {
        public List<RSW_JawaPartDef> parts = new List<RSW_JawaPartDef>();
        public void ExposeData() { Scribe_Collections.Look(ref parts, "parts", LookMode.Def); parts = parts ?? new List<RSW_JawaPartDef>(); }
    }

    public static class Patch_StatueTakesLook
    {
        public static void Postfix(Pawn p, Dictionary<string, object> dictToStoreDataIn)
        {
            if (!JawaKit.IsJawa(p)) return;
            var look = new RSW_StatueLook();
            foreach (RSW_JawaPartDef d in JawaKit.LookOf(p).parts) if (d != null) look.parts.Add(d);
            dictToStoreDataIn["RSW_JawaLook"] = look;
        }
    }

    public static class Patch_StatueShowsLook
    {
        public static void Postfix(Pawn fakePawn, Dictionary<string, object> additionalSavedPawnDataForMods)
        {
            if (additionalSavedPawnDataForMods == null || !additionalSavedPawnDataForMods.TryGetValue("RSW_JawaLook", out object o) || !(o is RSW_StatueLook look)) return;
            JawaKit.statues[fakePawn.thingIDNumber] = look.parts;
            JawaKit.Forget(fakePawn);
        }
    }
}
