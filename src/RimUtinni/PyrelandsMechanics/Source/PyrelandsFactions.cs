using RimWorld;
using Verse;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>
    /// Who the Tribes are, stated once.
    ///
    /// The Deep Desert Tribes are FactionDef TribeCivil (reskinned by this mod's Patches, and by the campaign's own patch
    /// when it is loaded). They are hostile (owner, 2026-12-18). A party that walks the Pyrelands under the sacred truce
    /// belongs to a second, hidden faction (RUT_TribesTruceBound) that carries the Tribes' name and religion and is
    /// neutral to the colony: that is how "the faction stays hostile, but a party on the Pyrelands does not attack" is
    /// coded without touching the engine's hostility test. Breaking the truce moves the party into the real faction.
    /// </summary>
    internal static class PyrelandsFactions
    {
        /// <summary>The Pyrelands are the Tribes' sacred ground: the truce, the rite and the visit hold on a map of
        /// that biome and nowhere else.</summary>
        internal static bool IsSacredGround(Map map)
        {
            return map?.Biome != null && map.Biome.defName == "RM_Pyrelands";
        }

        /// <summary>The Tribes as they exist in this save, or null (a world can lack them; a defeated faction sends nobody).</summary>
        internal static Faction TribesOrNull()
        {
            var all = Find.FactionManager?.AllFactionsListForReading;
            if (all == null) return null;
            for (int i = 0; i < all.Count; i++)
            {
                Faction f = all[i];
                if (f != null && f.def == PyrelandsMechanicsDefOf.TribeCivil && !f.defeated && !f.temporary && !f.IsPlayer)
                {
                    return f;
                }
            }
            return null;
        }

        /// <summary>The hidden truce-bound faction, made on first need (the canon world is a hand-painted save with no
        /// worldgen, so nothing else would ever create it). Null only if the Tribes themselves are absent.</summary>
        internal static Faction TruceBoundOrCreate()
        {
            Faction tribes = TribesOrNull();
            if (tribes == null) return null;
            Faction truce = Find.FactionManager.FirstFactionOfDef(PyrelandsMechanicsDefOf.RUT_TribesTruceBound);
            if (truce == null)
            {
                truce = FactionGenerator.NewGeneratedFaction(new FactionGeneratorParms(PyrelandsMechanicsDefOf.RUT_TribesTruceBound, default(IdeoGenerationParms), true));
                Find.FactionManager.Add(truce);
            }
            if (truce.Name != tribes.Name) truce.Name = tribes.Name;
            if (ModsConfig.IdeologyActive && tribes.ideos?.PrimaryIdeo != null && truce.ideos != null && truce.ideos.PrimaryIdeo != tribes.ideos.PrimaryIdeo)
            {
                truce.ideos.SetPrimary(tribes.ideos.PrimaryIdeo);
            }
            if (truce.RelationKindWith(Faction.OfPlayer) != FactionRelationKind.Neutral)
            {
                truce.SetRelationDirect(Faction.OfPlayer, FactionRelationKind.Neutral, canSendHostilityLetter: false);
            }
            return truce;
        }

        internal static bool IsTruceBound(Pawn p)
        {
            return p?.Faction != null && p.Faction.def == PyrelandsMechanicsDefOf.RUT_TribesTruceBound;
        }
    }
}
