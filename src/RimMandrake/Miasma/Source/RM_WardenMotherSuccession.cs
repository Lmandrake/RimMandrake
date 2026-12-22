using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Miasma
{
    //   <li Class="RimMandrake.Miasma.RM_HediffCompProperties_CrecheYoung" />
    //
    // Ties a stranded young (a carrier of RM_StrandedDeformation) to the nearest crèche: the crèche's ledger
    // (RM_CompCrecheYoungLedger, below) then knows whose it is, for the mother's price and for the succession.
    // A young no longer tames itself and does no work: the user switched that off
    // (design/RimMandrake/biome_switch_off_2026-12-22.md). A held young is hand-tamed, then sold or returned.
    //
    // Deliberately holds NO reference to mandrake.rm.environmentalhazards; see RM_CompCrecheYoungLedger's header.
    public class RM_HediffCompProperties_CrecheYoung : HediffCompProperties
    {
        public float crecheSearchRadius = 24f;

        public RM_HediffCompProperties_CrecheYoung()
        {
            compClass = typeof(RM_HediffComp_CrecheYoung);
        }
    }

    public class RM_HediffComp_CrecheYoung : HediffComp
    {
        private const int SearchIntervalTicks = 250;

        private Thing crecheMarker;

        public RM_HediffCompProperties_CrecheYoung Props => (RM_HediffCompProperties_CrecheYoung)props;

        /// <summary>MIASMA_MOTHERS_PRICE_1: the crèche this young registered with (null until it found one).</summary>
        public Thing CrecheMarker => crecheMarker;

        public override void CompPostTick(ref float severityAdjustment)
        {
            base.CompPostTick(ref severityAdjustment);

            Pawn pawn = parent.pawn;
            if (pawn == null || !pawn.Spawned || pawn.Dead || pawn.Map == null || pawn.Faction == Faction.OfPlayer
                || !pawn.IsHashIntervalTick(SearchIntervalTicks))
            {
                return;
            }

            if (crecheMarker == null || crecheMarker.Destroyed)
            {
                crecheMarker = FindNearestCrecheMarker(pawn);
                crecheMarker?.TryGetComp<RM_CompCrecheYoungLedger>()?.RegisterYoung(pawn);
            }
        }

        private Thing FindNearestCrecheMarker(Pawn pawn)
        {
            ThingDef markerDef = DefDatabase<ThingDef>.GetNamedSilentFail("RM_CrecheMarker");
            if (markerDef == null)
            {
                return null;
            }

            List<Thing> markers = pawn.Map.listerThings.ThingsOfDef(markerDef);
            var distSq = new List<float>(markers.Count);
            for (int i = 0; i < markers.Count; i++) distSq.Add((markers[i].Position - pawn.Position).LengthHorizontalSquared);
            int nearest = RM_MiasmaKernel.NearestFirstInclusive(distSq, Props.crecheSearchRadius * Props.crecheSearchRadius);
            return nearest >= 0 ? markers[nearest] : null;
        }

        public override void CompExposeData()
        {
            base.CompExposeData();
            Scribe_References.Look(ref crecheMarker, "crecheMarker");
        }
    }

    //   <li Class="RimMandrake.Miasma.CompProperties_CrecheYoungLedger">
    //     <pollIntervalTicks>600</pollIntervalTicks>
    //   </li>
    //
    // WARDEN_MOTHER_SUCCESSION_1: which stranded young belong to this crèche, whether one was sold, and the
    // succession when the warden mother dies. Lives on RM_CrecheMarker (the permanent site identity).
    //
    // It learns of the mother's death by POLLING Pawn.Dead on a cached reference: that flag is right whatever
    // killed her, old age included, and a ~600-tick latency is immaterial to a succession beat. It also keeps this
    // file free of a reference to mandrake.rm.environmentalhazards's assembly.
    public class CompProperties_CrecheYoungLedger : CompProperties
    {
        public int pollIntervalTicks = 600;

        public float motherSearchRadius = 20f;

        public CompProperties_CrecheYoungLedger()
        {
            compClass = typeof(RM_CompCrecheYoungLedger);
        }
    }

    public class RM_CompCrecheYoungLedger : ThingComp
    {
        // The bookkeeping (young list, betrayal, one succession attempt, the heir) is RM_MiasmaKernel.CrecheLedger,
        // offline-fuzzed; this comp keeps the mother reference, the sold label and the engine reads. Scribed field for field below.
        private readonly RM_MiasmaKernel.CrecheLedger<Pawn> ledger = new RM_MiasmaKernel.CrecheLedger<Pawn>();
        private Pawn motherPawn;
        private string soldLabel;

        public CompProperties_CrecheYoungLedger Props => (CompProperties_CrecheYoungLedger)props;

        /// <summary>MIASMA_MOTHERS_PRICE_1: one of this crèche's young was sold.</summary>
        public bool Betrayed => ledger.betrayed;

        public int ReturnedCount => ledger.returnedCount;

        public bool SuccessionVoid => ledger.betrayed;

        /// <summary>A sale: succession void, the mother's tolerance revoked (the caller
        /// does that through RM_MothersPrice, which reaches the shared assembly's anchor comp).</summary>
        public void Betray(Pawn sold)
        {
            ledger.Betray();
            soldLabel = sold?.LabelShort ?? soldLabel;
        }

        public void NoteReturned(Pawn young)
        {
            ledger.NoteReturned(young);
        }

        public int YoungOwed =>
            ledger.YoungOwed(p => !p.Dead && !p.Destroyed && p.Faction != Faction.OfPlayer);

        public Pawn MotherNow()
        {
            if (RM_MiasmaKernel.MotherNeedsLookup(motherPawn != null, motherPawn != null && motherPawn.Dead, motherPawn != null && motherPawn.Destroyed))
            {
                motherPawn = FindNearestWardenMother();
            }
            return motherPawn;
        }

        public void RegisterYoung(Pawn p)
        {
            ledger.Register(p);
        }

        public override void CompTick()
        {
            base.CompTick();

            if (!ledger.PollDue(RM_MiasmaSettings.wardenSuccessionEnabled))
            {
                return;
            }

            if (!parent.IsHashIntervalTick(System.Math.Max(1, Props.pollIntervalTicks)))
            {
                return;
            }

            if (RM_MiasmaKernel.MotherNeedsLookup(motherPawn != null, motherPawn != null && motherPawn.Dead, motherPawn != null && motherPawn.Destroyed))
            {
                motherPawn = FindNearestWardenMother();
            }

            if (motherPawn != null && motherPawn.Dead)
            {
                TryPromoteSuccessor();
            }
        }

        private Pawn FindNearestWardenMother()
        {
            Map map = parent.Map;
            if (map == null)
            {
                return null;
            }

            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            float radiusSq = Props.motherSearchRadius * Props.motherSearchRadius;
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p.kindDef == null || p.kindDef.defName != "RM_WardenMother")
                {
                    continue;
                }

                float distSq = (p.Position - parent.Position).LengthHorizontalSquared;
                if (distSq <= radiusSq)
                {
                    return p; // one warden mother per creche site by construction (RM_GenStep_CrecheScatterer)
                }
            }

            return null;
        }

        private void TryPromoteSuccessor()
        {
            Pawn chosen = ledger.TryPromote(p => !p.Dead && !p.Destroyed && p.Faction == Faction.OfPlayer);   // one attempt per creche, ever

            if (chosen == null)
            {
                return; // no held young of hers survives her — "the crèche is just a place" per the roster's own "not guaranteed"
            }

            Messages.Message(
                "RM_WardenSuccessionMessage".Translate(chosen.LabelShort),
                chosen,
                MessageTypeDefOf.PositiveEvent);
        }

        public override string CompInspectStringExtra()
        {
            // MIASMA_MOTHERS_PRICE_1: her ledger, readable.
            var lines = new List<string>();
            if (ledger.heir != null && !ledger.heir.Destroyed)
            {
                lines.Add("RM_CrecheMarkerHeir".Translate(ledger.heir.LabelShort));
            }
            lines.Add("Young she is owed: " + YoungOwed + (ledger.returnedCount > 0 ? "; brought back to her: " + ledger.returnedCount : ""));
            if (ledger.betrayed)
            {
                lines.Add("Sold" + (soldLabel.NullOrEmpty() ? "" : ": " + soldLabel) + ". The crèche remembers: she will never tolerate you, and no young of hers will inherit it.");
            }
            return string.Join("\n", lines);
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Collections.Look(ref ledger.young, "registeredYoung", LookMode.Reference);
            Scribe_References.Look(ref motherPawn, "motherPawn");
            Scribe_References.Look(ref ledger.heir, "heirPawn");
            Scribe_Values.Look(ref ledger.successionDone, "successionDone", false);
            Scribe_Values.Look(ref ledger.betrayed, "betrayed", false);
            Scribe_Values.Look(ref ledger.returnedCount, "returnedCount", 0);
            Scribe_Values.Look(ref soldLabel, "soldLabel");

            if (Scribe.mode == LoadSaveMode.PostLoadInit && ledger.young == null)
            {
                ledger.young = new List<Pawn>();
            }
        }
    }
}
