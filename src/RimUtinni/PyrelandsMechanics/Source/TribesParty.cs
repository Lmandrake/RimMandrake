using System.Collections.Generic;
using RimMandrake.Pyrelands;
using RimWorld;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// Putting a truce-bound party on a Pyrelands map: the fire rite (it lights the scheduled front itself) and the
    /// visit to a fire that is already standing (it lights nothing). One sender, one lord job.
    ///
    /// The rite is offered every scheduled front by the Pyrelands' fire clock through PyrelandsFireRiteHook; this class
    /// decides whether to take it. Returning false changes nothing and the clock lights its plain front.
    /// </summary>
    internal static class TribesParty
    {
        internal const float EntryFireClearance = 14f;

        /// <summary>The hook the fire clock calls with a lawful origin for the front.</summary>
        internal static bool TrySendRite(Map map, IntVec3 riteOrigin)
        {
            if (!PyrelandsMechanicsGate.On) return false;
            if (!RM_BurnKernel.RiteRoll(PyrelandsMechanicsSettings.fireRiteEnabled, Rand.Value, PyrelandsMechanicsSettings.fireRiteFraction))
            {
                return false;
            }
            return Send(map, riteOrigin, lightsFire: true, out _);
        }

        /// <summary>Why a party cannot come now, or null when it can.</summary>
        internal static string Refusal(Map map)
        {
            if (map == null) return "no map";
            if (!PyrelandsFactions.IsSacredGround(map)) return "not the Pyrelands";
            if (PyrelandsFactions.TribesOrNull() == null) return "no Tribes in this world";
            GameComponent_RUT_TribesTruce truce = GameComponent_RUT_TribesTruce.Instance;
            if (truce != null && truce.GrudgeHeld) return "the truce is broken";
            if (PartyOnMap(map)) return "a party is already here";
            return null;
        }

        internal static bool PartyOnMap(Map map)
        {
            List<Lord> lords = map.lordManager.lords;
            for (int i = 0; i < lords.Count; i++)
            {
                if (lords[i].LordJob is LordJob_RUT_FireRite) return true;
            }
            return false;
        }

        internal static bool Send(Map map, IntVec3 origin, bool lightsFire, out List<Pawn> party)
        {
            party = null;
            if (Refusal(map) != null || !origin.IsValid || !origin.InBounds(map)) return false;
            Faction truce = PyrelandsFactions.TruceBoundOrCreate();
            if (truce == null) return false;

            if (!TryFindEntry(map, origin, out IntVec3 entry)) return false;

            party = GenerateParty(map, truce);
            if (party.Count == 0) return false;

            for (int i = 0; i < party.Count; i++)
            {
                IntVec3 cell = CellFinder.RandomClosewalkCellNear(entry, map, PyrelandsTuning.FireRiteSpawnSpread, c => !FireNear(map, c, 4f));
                GenSpawn.Spawn(party[i], cell, map);
            }

            int harvestTicks = RM_BurnKernel.RiteHarvestTicks(PyrelandsMechanicsSettings.fireRiteHarvestHours, 2500f);
            LordMaker.MakeNewLord(truce, new LordJob_RUT_FireRite(origin, harvestTicks, lightsFire), map, party);

            Faction tribes = PyrelandsFactions.TribesOrNull();
            Find.LetterStack.ReceiveLetter(
                (lightsFire ? "RUT_FireRiteLetterLabel" : "RUT_FlameHarvest").Translate(),
                (lightsFire ? "RUT_FireRiteLetterText" : "RUT_FlameHarvestDesc").Translate(tribes.Name),
                LetterDefOf.NeutralEvent, new LookTargets(party[0]), tribes);
            return true;
        }

        /// <summary>An edge cell to walk in from with no fire near it: a party never spawns in the fire.</summary>
        /// <summary>An edge cell clear of fire, the nearest to where they are going of a handful of tries (measured
        /// 2026-12-18: a random edge put a visit 9,000 ticks of walking from its burn).</summary>
        private static bool TryFindEntry(Map map, IntVec3 origin, out IntVec3 entry)
        {
            entry = IntVec3.Invalid;
            float best = float.MaxValue;
            for (int i = 0; i < 16; i++)
            {
                if (!CellFinder.TryFindRandomEdgeCellWith(c => c.Standable(map) && !c.Fogged(map) && !FireNear(map, c, EntryFireClearance)
                        && map.reachability.CanReach(c, origin, Verse.AI.PathEndMode.OnCell, TraverseMode.PassDoors, Danger.Deadly),
                        map, CellFinder.EdgeRoadChance_Neutral, out IntVec3 c2))
                {
                    break;
                }
                float d = (c2 - origin).LengthHorizontalSquared;
                if (d < best) { best = d; entry = c2; }
            }
            if (entry.IsValid) return true;
            return CellFinder.TryFindRandomEdgeCellWith(c => c.Standable(map) && !c.Fogged(map) && !FireNear(map, c, EntryFireClearance),
                map, CellFinder.EdgeRoadChance_Neutral, out entry);
        }

        internal static bool FireNear(Map map, IntVec3 c, float radius)
        {
            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            float r2 = radius * radius;
            for (int i = 0; i < fires.Count; i++)
            {
                if ((fires[i].Position - c).LengthHorizontalSquared <= r2) return true;
            }
            return false;
        }

        private static List<Pawn> GenerateParty(Map map, Faction truce)
        {
            List<Pawn> party = new List<Pawn>();
            RM_BurnKernel.RitePartyRange(PyrelandsMechanicsSettings.fireRiteGroupMin, PyrelandsMechanicsSettings.fireRiteGroupMax, out int min, out int max);
            int count = Rand.RangeInclusive(min, max);
            PawnKindDef kind = TribesCast.HarvesterKind;
            if (kind == null) return party;
            for (int i = 0; i < count; i++)
            {
                Pawn pawn = PawnGenerator.GeneratePawn(new PawnGenerationRequest(
                    kind, truce, PawnGenerationContext.NonPlayer, map.Tile,
                    forceGenerateNewPawn: true, allowDead: false, allowDowned: false, canGeneratePawnRelations: false,
                    mustBeCapableOfViolence: true, colonistRelationChanceFactor: 0f));
                if (pawn != null) party.Add(pawn);
            }
            return party;
        }
    }

    /// <summary>The visit: with a lot of fire already standing on the Pyrelands, a truce-bound party walks in, picks in
    /// the black and carries it off. Rolled by the storyteller; it cannot fire without a burn.</summary>
    public class IncidentWorker_FlameHarvest : IncidentWorker
    {
        protected override bool CanFireNowSub(IncidentParms parms)
        {
            // The Pyrelands' Fire clock switch says that these visits never come when it is off: the kernel asks for all four switches.
            if (!RM_BurnKernel.TribesIncidentSwitchesOn(PyrelandsMechanicsSettings.flameHarvestEnabled, PyrelandsMechanicsGate.On,
                    RM_PyrelandsSettings.burnLineEnabled, RM_PyrelandsSettings.fireClockEnabled)) return false;
            if (!base.CanFireNowSub(parms) || !(parms.target is Map map)) return false;
            if (TribesParty.Refusal(map) != null) return false;
            MapComponent_BurnLine watch = MapComponent_BurnLine.For(map);
            return watch != null && watch.AnyBurn && watch.FireCount >= PyrelandsMechanicsSettings.flameHarvestMinFires;
        }

        protected override bool TryExecuteWorker(IncidentParms parms)
        {
            if (!(parms.target is Map map)) return false;
            MapComponent_BurnLine watch = MapComponent_BurnLine.For(map);
            if (watch == null || !watch.AnyBurn) return false;
            return TribesParty.Send(map, watch.BurnCenter, lightsFire: false, out _);
        }
    }
}
