using System;
using RimWorld;
using Verse;

namespace RimMandrake.Property
{
    /// <summary>
    /// The seam for a town that keeps its own law: people there see, walk and tell, so on such a
    /// map this mod does not write down at once what a witness saw. The other mod finds this
    /// class by name and fills the three fields; without it nothing here changes anything.
    /// </summary>
    public static class PropertyTownBridge
    {
        /// <summary>Set by the town's mod: does this map keep its own law now?</summary>
        public static Func<Map, bool> TownKeepsLaw;

        /// <summary>Set by the town's mod: one of our verbs took this (taker, thing, count).</summary>
        public static Action<Pawn, Thing, int> TakenInTown;

        /// <summary>Set by the town's mod: this thing was bought or its claim paid.</summary>
        public static Action<Thing> PaidFor;

        public static bool KeepsLaw(Map map) => map != null && TownKeepsLaw != null && TownKeepsLaw(map);

        /// <summary>True: the town deals with who saw it, and the engine writes nothing.</summary>
        internal static bool HandledByTown(TakingEvent evt)
        {
            Pawn actor = evt.Actor.Kind == ClaimantKind.Pawn ? evt.Actor.Pawn : null;
            if (actor == null || !KeepsLaw(actor.MapHeld)) return false;
            if (evt.Act == TakingAct.Take || evt.Act == TakingAct.Strip) TakenInTown?.Invoke(actor, evt.Thing, evt.Thing.stackCount);
            return true;
        }

        /// <summary>The town has been told. Now it stands in the faction's record.</summary>
        public static void NoteTold(Thing thing, Pawn thief, Faction town)
        {
            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();
            if (ledger == null || thief == null || town == null) return;
            int tick = Find.TickManager.TicksGame;
            if (thing != null) PropertyEngine.RecordTransfer(thing, ClaimantRef.OfCommons(town), ClaimBasis.Stolen, 1f, tick);
            ledger.GetOrCreateFactionRecord(town)?.RegisterWitness(ClaimantRef.OfPawn(thief), 1f, tick);
        }

        /// <summary>The fine is paid or the thief has gone down: the theft is settled.</summary>
        public static void Cleared(Thing thing, Pawn thief, Faction town)
        {
            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();
            if (ledger == null || thief == null || town == null) return;
            if (thing != null) ledger.ClearForeignClaims(thing, ClaimantRef.OfCommons(town));
            PropertyEngine.DampenSuspicion(town, ClaimantRef.OfPawn(thief), 1f, Find.TickManager.TicksGame);
        }
    }
}
