using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Property
{
    // The event spine's orchestrator (design/Jawa/ownership_settlement_spec.md
    // "act -> TakingEvent -> claim resolution -> perception roll -> ...
    // -> faction record"), and the one entry point future verb code calls.
    //
    // Fire() covers the six adversarial-or-transactional acts (Take, Use,
    // Strip, Sabotage, Buy, Claim). Non-adversarial provenance transfers
    // that have no "victim" to witness anything (Gift, Inherit, Loot) skip
    // straight to RecordTransfer/RecordLoot — spec item 3 lists them as
    // exception-recorded claims, not spine acts.
    public static class PropertyEngine
    {
        // --- The event spine ------------------------------------------------

        public static TakingEvent Fire(TakingEvent evt)
        {
            if (evt?.Thing == null) return evt;

            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();
            if (ledger == null) return evt; // no active Game (e.g. main menu) - nothing to do

            evt.PriorClaim = ClaimEngine.ResolveClaim(evt.Thing, evt.Tick);
            bool authorized = IsAuthorized(evt.Actor, evt.PriorClaim);
            evt.WasAuthorized = authorized;

            // Use / Sabotage write nothing: no ownership transfer - using or damaging someone's property
            // doesn't change whose it is. Friction only.
            switch (RM_PropertyKernel.SpineWrite((int)evt.Act, authorized, evt.PriorClaim.HasValue))
            {
                case RM_PropertyKernel.WritePurchased:
                    RecordTransfer(evt.Thing, evt.Actor, ClaimBasis.Purchased, 1f, evt.Tick);
                    PropertyTownBridge.PaidFor?.Invoke(evt.Thing);
                    break;

                case RM_PropertyKernel.WriteClaimFeePaid:
                    RecordTransfer(evt.Thing, evt.Actor, ClaimBasis.ClaimFeePaid, 1f, evt.Tick);
                    PropertyTownBridge.PaidFor?.Invoke(evt.Thing);
                    break;

                case RM_PropertyKernel.WriteStolenFromPrior:
                    // Origin claim preserved at ~1.0 regardless of who now
                    // holds the Thing (spec item 5) - this IS that record.
                    RecordTransfer(evt.Thing, evt.PriorClaim.Value.Claimant, ClaimBasis.Stolen, 1f, evt.Tick);
                    break;
            }

            // a completed sale or a paid claim is legitimate by definition
            evt.WasAuthorized = RM_PropertyKernel.AuthorizedAfter((int)evt.Act, authorized);

            // MOD_OPTIONS_RETROFIT_1: perceptionEnabled is the master switch for the "getting caught" half of the fabric.
            // Claim resolution above still runs (other mods, e.g. RaidRedesigner's Patch_CaravanRobbed, postfix Fire() and
            // read its resolved TakingEvent) - the switch only gates whether anyone ever witnesses or reports it.
            if (RM_PropertyKernel.RollsPerception(evt.WasAuthorized, PropertySettings.perceptionEnabled))
            {
                RollPerceptionAndPropagate(evt);
            }

            return evt;
        }

        private static bool IsAuthorized(ClaimantRef actor, ClaimResolution? priorClaim)
        {
            if (!priorClaim.HasValue) return true; // unclaimed - free to take

            ClaimantRef claimant = priorClaim.Value.Claimant;

            // Commons is implicitly usable by any member of the same faction
            // (spec item 4's "survival spine" - shared stuff, not fenced off
            // from the faction's own members).
            return RM_PropertyKernel.IsAuthorized(true, RM_PropertyKernel.ClaimantMayUse(
                claimant.Equals(actor), (byte)claimant.Kind, (byte)actor.Kind, actor.Pawn?.Faction == claimant.Faction));
        }

        // --- Perception + propagation ---------------------------------------

        private static void RollPerceptionAndPropagate(TakingEvent evt)
        {
            // A town with its own law: its people see and tell; nothing is known before that.
            if (PropertyTownBridge.HandledByTown(evt)) return;

            Pawn actorPawn = evt.Actor.Kind == ClaimantKind.Pawn ? evt.Actor.Pawn : null;
            List<Pawn> witnesses = PerceptionUtility.RollWitnesses(evt.Thing, actorPawn, PropertySettings.witnessRadius);
            evt.Witnesses = witnesses;
            if (witnesses.Count == 0) return; // nobody saw it - costs nothing, spec item 6

            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();

            Pawn ownerPawn = evt.PriorClaim.HasValue && evt.PriorClaim.Value.Claimant.Kind == ClaimantKind.Pawn
                ? evt.PriorClaim.Value.Claimant.Pawn
                : null;

            for (int i = 0; i < witnesses.Count; i++)
            {
                Pawn witness = witnesses[i];
                float confidence = PerceptionUtility.WitnessConfidence(witness, evt.Actor);

                // Each witness's observation is filed under THEIR OWN
                // faction, not the map's parent faction - a visiting trader
                // or guest who personally sees a theft tells their own
                // faction, not the player's. A witness with no faction has
                // nobody to file the observation with.
                if (witness.Faction != null)
                {
                    FactionRecord record = ledger?.GetOrCreateFactionRecord(witness.Faction);
                    record?.RegisterWitness(evt.Actor, confidence, evt.Tick);
                }

                // Colony-side friction hook (spec item 4/10): the wronged
                // party personally saw it happen.
                if (RM_PropertyKernel.OwnerWitnessed(ownerPawn != null, witness == ownerPawn))
                {
                    PropertyEvents.RaiseUnauthorizedTakingWitnessedByOwner(evt, ownerPawn);
                }
            }
        }

        // --- Direct provenance writes (no spine, no perception) -------------

        public static ClaimRecord RecordTransfer(Thing thing, ClaimantRef newClaimant, ClaimBasis basis, float strength, int tick)
        {
            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();
            if (ledger == null || thing == null) return null;

            var record = new ClaimRecord(newClaimant, strength, basis, tick);
            ledger.RecordClaim(thing, record);
            PropertyEvents.RaiseClaimRecorded(thing, record);
            return record;
        }

        // Spec item 5: battlefield loot keeps a strong origin claim
        // (basis BattleLootOrigin, ~1.0) for the DEFEATED owner, alongside a
        // separate Looted record for whoever now carries it. Both persist in
        // the same Thing's claim set; ClaimEngine picks a winner per query,
        // recency/strength decide it, nothing is deleted.
        public static void RecordLoot(Thing thing, ClaimantRef looter, ClaimantRef originalOwner, int tick)
        {
            if (RM_PropertyKernel.LootKeepsOrigin(originalOwner.IsUnclaimed))
            {
                RecordTransfer(thing, originalOwner, ClaimBasis.BattleLootOrigin, 1f, tick);
            }
            RecordTransfer(thing, looter, ClaimBasis.Looted, 1f, tick);
        }

        public static void RecordGift(Thing thing, ClaimantRef recipient, int tick)
            => RecordTransfer(thing, recipient, ClaimBasis.Gifted, 1f, tick);

        public static void RecordInheritance(Thing thing, ClaimantRef heir, int tick)
            => RecordTransfer(thing, heir, ClaimBasis.Inherited, 1f, tick);

        // --- Faction record writes (no spine, no Thing, no perception roll) -

        // SETTLEMENT_VERBS_WAVE_1, social-fabric pass: bribes / bought
        // rounds (spec item 9). The one entry point a verb calls to reduce
        // what a faction's record already knows about a suspect. Unlike
        // every Take/Buy/Claim case above, there is no Thing being acted on
        // and nothing to roll perception for — this WRITES to perception
        // state directly, the mirror image of "rumors as intel" READING it
        // (that direction still carries an open module-boundary question;
        // see SETTLEMENT_VERBS_WAVE_1's item file). Silently does nothing if
        // `faction` is null or the ledger has no active Game.
        public static void DampenSuspicion(Faction faction, ClaimantRef suspect, float fraction, int tick)
        {
            GameComponent_PropertyLedger ledger = GameComponent_PropertyLedger.Get();
            if (ledger == null || faction == null) return;

            FactionRecord record = ledger.GetOrCreateFactionRecord(faction);
            record?.DampenSuspicion(suspect, fraction, tick);
        }
    }
}
