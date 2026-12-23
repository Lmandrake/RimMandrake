using RimWorld;
using Verse;
using Verse.Sound;

namespace RimMandrake.Utinni.PyrelandsMechanics
{
    /// <summary>Who the Deep Desert Tribes are in this game (owner, 2026-12-19: "Impids used when not in Star Wars mode,
    /// Tusken Raiders when Star Wars present"). LoadFolders.xml loads exactly one cast folder by whether the Star Wars
    /// Races mod is active; the code asks here and never names a cast's defs anywhere else.</summary>
    public static class TribesCast
    {
        public const string StarWarsRacesId = "mandrake.rsw.starwarsraces";

        private static bool resolved;
        private static PawnKindDef harvester;
        private static XenotypeDef xenotype;

        /// <summary>True when the Tusken cast's defs are the ones loaded.</summary>
        public static bool IsTusken { get { Resolve(); return harvester != null && harvester.defName == "RUT_TuskenHarvester"; } }

        public static string Name => IsTusken ? "Tusken" : "Impid";

        /// <summary>The kind a rite or visit party is made of.</summary>
        public static PawnKindDef HarvesterKind { get { Resolve(); return harvester; } }

        /// <summary>The xenotype every member of the Tribes has.</summary>
        public static XenotypeDef Xenotype { get { Resolve(); return xenotype; } }

        private static void Resolve()
        {
            if (resolved) return;
            resolved = true;
            harvester = DefDatabase<PawnKindDef>.GetNamedSilentFail("RUT_TuskenHarvester")
                        ?? DefDatabase<PawnKindDef>.GetNamedSilentFail("RUT_ImpidHarvester");
            xenotype = DefDatabase<XenotypeDef>.GetNamedSilentFail("RUT_Tusken")
                       ?? DefDatabase<XenotypeDef>.GetNamedSilentFail("RUT_FireCaller");
            bool starWars = ModsConfig.IsActive(StarWarsRacesId);
            if (harvester == null || xenotype == null)
            {
                Log.Error("[Deep Desert Tribes] no cast is loaded (neither CastTusken nor CastImpid): no party can be made.");
            }
            else if (starWars != IsTusken)
            {
                Log.Warning("[Deep Desert Tribes] cast " + Name + " is loaded but Star Wars Races active=" + starWars + ".");
            }
        }

        /// <summary>The fire-caller breathes the rite's fire into the grass (the Impid cast; the Tuskens light it from
        /// the covered coal and show nothing). Show only: the line itself is lit by the caller.</summary>
        public static void ShowLighting(Pawn lead, IntVec3 toward)
        {
            if (IsTusken || lead == null || !lead.Spawned) return;
            Map map = lead.Map;
            IntVec3 at = toward;
            if (!at.IsValid || !at.InBounds(map) || at == lead.Position) at = lead.Position + lead.Rotation.FacingCell * 3;
            if (!at.InBounds(map)) return;
            lead.rotationTracker?.FaceCell(at);
            EffecterDef spew = DefDatabase<EffecterDef>.GetNamedSilentFail("Fire_Spew");
            if (spew != null)
            {
                Effecter e = spew.Spawn();
                e.Trigger(new TargetInfo(lead.Position, map), new TargetInfo(at, map));
                e.Cleanup();
            }
            DefDatabase<SoundDef>.GetNamedSilentFail("FireSpew_Resolve")?.PlayOneShot(new TargetInfo(lead.Position, map));
        }
    }
}
