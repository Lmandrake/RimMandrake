using HarmonyLib;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Graffiti
{
    // GRAFFITI_PUNK_IDEOLIGION_SCOPE_1 mechanism 7 / fork F7 (ruled
    // 2026-10-09): "Scrub semantics: own-faction and Devotional marks protected
    // from home-area auto-clean, a scrub designator overrides." Same
    // Harmony shape as BreachBiasHook.cs (a postfix there; this is a
    // prefix, since we want to SKIP the vanilla check entirely rather than
    // veto its result).
    //
    // Hook point: RimWorld.WorkGiver_CleanFilth.HasJobOnThing(Pawn pawn,
    // Thing t, bool forced) - the ambient ammbient-cleaning-work scan calls
    // this with forced=false; a player's explicit right-click "Clean now"
    // calls it with forced=true. That existing `forced` flag IS this
    // engine's "scrub designator override" - no new designator needed,
    // vanilla already gives the player an explicit bypass.
    [StaticConstructorOnStartup]
    public static class AutoCleanProtectionMod
    {
        static AutoCleanProtectionMod()
        {
            var harmony = new Harmony("mandrake.rm.graffiti.autocleanprotection");
            harmony.Patch(
                AccessTools.Method(typeof(WorkGiver_CleanFilth), nameof(WorkGiver_CleanFilth.HasJobOnThing)),
                prefix: new HarmonyMethod(typeof(AutoCleanProtectionMod), nameof(Prefix)));
            // Fix pass A-F12: the player's forced clean is for the thing clicked. Vanilla JobOnThing queues up to 15 other filth nearby through
            // HasJobOnThing with the same `forced`, which let every protected mark near a clicked patch of dirt through.
            harmony.Patch(
                AccessTools.Method(typeof(WorkGiver_CleanFilth), nameof(WorkGiver_CleanFilth.JobOnThing)),
                prefix: new HarmonyMethod(typeof(AutoCleanProtectionMod), nameof(JobOnThingPrefix)),
                finalizer: new HarmonyMethod(typeof(AutoCleanProtectionMod), nameof(JobOnThingFinalizer)));
            // ...and the game's "Clean room" order gathers every filth in the room without asking the work giver: protected marks are left out.
            var room = AccessTools.Method(AccessTools.TypeByName("RimWorld.FloatMenuOptionProvider_CleanRoom"), "GetRoomFilthCleanableByPawn");
            if (room != null) harmony.Patch(room, postfix: new HarmonyMethod(typeof(AutoCleanProtectionMod), nameof(CleanRoomPostfix)));
            else Log.Warning("[Graffiti] Clean room: GetRoomFilthCleanableByPawn not found; a room clean may take protected marks");
        }

        /// <summary>The thing the player clicked while a forced JobOnThing runs; null otherwise.</summary>
        private static Thing clicked;
        private static int depth;

        public static void JobOnThingPrefix(Thing t, bool forced)
        {
            if (depth++ == 0) clicked = forced ? t : null;
        }

        public static System.Exception JobOnThingFinalizer(System.Exception __exception)
        {
            if (--depth <= 0) { depth = 0; clicked = null; }
            return __exception;
        }

        /// <summary>Would an unordered clean leave this mark alone (protected, or this pawn refuses it)?</summary>
        internal static bool KeptFromClean(Pawn pawn, Filth_Mark mark)
        {
            if (mark == null) return false;
            if (GraffitiSocial.RefusesToClean(pawn, mark) != null) return true;
            ModExtension_Graffiti ext = mark.def.GetModExtension<ModExtension_Graffiti>();
            return RM_GraffitiKernel.ProtectsFromAutoClean(false, RM_GraffitiSettings.autoCleanProtectionEnabled, true, ext != null,
                ext != null && ext.protectedFromAutoClean, mark.makerFaction != null && mark.makerFaction == Faction.OfPlayer,
                ext != null && ext.category == GraffitiCategory.Devotional, RM_GraffitiSettings.raiderLuresEnabled, ext != null && ext.raiderLure);
        }

        public static void CleanRoomPostfix(Pawn pawn, System.Collections.Generic.List<Filth> __result)
        {
            if (__result == null || pawn == null) return;
            __result.RemoveAll(f => f is Filth_Mark m && KeptFromClean(pawn, m));
        }

        public static bool Prefix(Pawn pawn, Thing t, bool forced, ref bool __result)
        {
            Filth_Mark mark = t as Filth_Mark;
            if (forced && clicked != null && t != clicked) forced = false;     // A-F12: only the clicked thing is the player's order
            // Owner, card 2026-11-07: "if a person hates the subject, they will refuse to clean the insult". Ordered or not: the float menu says why.
            string refuses = mark != null ? GraffitiSocial.RefusesToClean(pawn, mark) : null;
            if (refuses != null)
            {
                JobFailReason.Is(refuses);
                __result = false;
                return false;
            }
            ModExtension_Graffiti ext = mark?.def.GetModExtension<ModExtension_Graffiti>();
            // design §2.3/§4 fork F7, verbatim: "own-faction AND Devotional marks protected" - two independent conditions,
            // either one is enough. Own-faction: this mark's maker was one of ours. Devotional: the mark's own category,
            // regardless of maker (a god's mark deserves the protection even if a visitor placed it via a future RUT placer).
            // A forced clean is the player's own explicit override - always allowed.
            if (!RM_GraffitiKernel.ProtectsFromAutoClean(forced, RM_GraffitiSettings.autoCleanProtectionEnabled, mark != null, ext != null,
                ext != null && ext.protectedFromAutoClean, mark != null && mark.makerFaction != null && mark.makerFaction == Faction.OfPlayer,
                ext != null && ext.category == GraffitiCategory.Devotional, RM_GraffitiSettings.raiderLuresEnabled, ext != null && ext.raiderLure))
            {
                return true;
            }
            __result = false;
            return false;
        }
    }
}
