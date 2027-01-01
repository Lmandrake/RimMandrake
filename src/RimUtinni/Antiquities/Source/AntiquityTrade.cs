using System.Collections.Generic;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    /// <summary>A town, a caravan or a ship now and then holds one piece that somebody else dug up. It comes out of the same world
    /// count as the ruins' pieces, and it counts when the clan has it (CompAntiquity).</summary>
    [HarmonyPatch(typeof(ThingSetMaker_TraderStock), "Generate", typeof(ThingSetMakerParams), typeof(List<Thing>))]
    [PatchFeature("Traders that hold a piece")]
    internal static class Patch_TraderStock_Piece
    {
        [HarmonyPostfix]
        public static void Postfix(ThingSetMakerParams parms, List<Thing> outThings)
        {
            AntiquityLedger ledger = AntiquityLedger.Current;
            if (ledger == null || !AntiquitiesSettings.tradersHoldPieces || parms.traderDef == null) return;
            AntiquitySitesDef def = AntiquitySitesDef.Current;
            if (!ledger.supply.TraderMayHold(def.Rules()) || !Rand.Chance(Chance(def, parms.traderDef, parms.makingFaction?.def))) return;
            Thing piece = ThingMaker.MakeThing(def.RandomPiece(SiteKind.Ruin));
            piece.TryGetComp<CompAntiquity>().fromTrade = true;
            outThings.Add(piece);
        }

        internal static float Chance(AntiquitySitesDef def, TraderKindDef trader, FactionDef faction)
        {
            faction = faction ?? trader.faction;
            float chance = AntiquitiesSettings.traderChance;
            if (faction == null) return chance;
            if (def.neverSell.Contains(faction.defName)) return 0f;
            if (faction.baseTraderKinds.Contains(trader)) chance *= def.townFactor;
            if (AntiquityUtility.LanguageDone && def.finders.Contains(faction.defName)) chance *= def.finderFactor;
            return chance;
        }
    }

    /// <summary>Each trader buys and sells the pieces: without this the row is grey at every trader whose stock list does not name them.</summary>
    [HarmonyPatch(typeof(TraderKindDef), nameof(TraderKindDef.WillTrade))]
    [PatchFeature("Each trader buys the pieces")]
    internal static class Patch_WillTrade_Piece
    {
        [HarmonyPostfix]
        public static void Postfix(ThingDef td, ref bool __result)
        {
            if (!__result && AntiquitiesSettings.tradersHoldPieces && td.HasComp(typeof(CompAntiquity))) __result = true;
        }
    }
}
