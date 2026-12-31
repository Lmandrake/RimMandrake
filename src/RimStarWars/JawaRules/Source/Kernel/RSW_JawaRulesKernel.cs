// Pure decision kernels of JawaRules (mandrake.rsw.jawarules): no Verse, no RimWorld, no UnityEngine, no Harmony. The Harmony postfixes
// call these with the same expressions they used inline and keep the engine half (defs, trackers, names).
using System;

namespace RimMandrake.StarWars.JawaRules
{
    /// <summary>The small rule gates of JawaRules' other Harmony patches.</summary>
    public static class RSW_RulesKernel
    {
        /// <summary>A Jawa is a pawn whose xenotype is the Jawa xenotype, by name.</summary>
        public static bool IsJawa(bool hasGenes, bool hasXenotype, string xenotypeDefName, string jawaXenotype) { return hasGenes && hasXenotype && xenotypeDefName == jawaXenotype; }

        /// <summary>Born a Jawa: nearly all inborn genes of the people are there. A child of two peoples gets about half of them.</summary>
        public static bool BornJawa(int has, int of) { return of >= 10 && has * 10 >= of * 9; }

        /// <summary>No-sow: a Jawa's "can sow" answer becomes false; everyone else keeps vanilla's.</summary>
        public static bool SowResult(bool enabled, bool vanillaResult, Func<bool> isJawa) { return enabled && vanillaResult && isJawa() ? false : vanillaResult; }

        /// <summary>A humanlike pawn generated without a relations tracker gets one.</summary>
        public static bool NeedsRelationsTracker(bool enabled, bool hasRaceProps, bool humanlike, bool hasTracker) { return enabled && hasRaceProps && humanlike && !hasTracker; }

        /// <summary>A pet gets a race-namer name when it is a player-owned animal with no name or a numerical placeholder.</summary>
        public static bool NeedsPetName(bool enabled, bool hasRaceProps, bool animal, bool hasFaction, bool playerFaction, bool hasName, bool nameNumerical)
        {
            if (!enabled || !hasRaceProps || !animal) return false;
            if (!hasFaction || !playerFaction) return false;
            if (hasName && !nameNumerical) return false;
            return true;
        }

        /// <summary>A redressed world pawn that came back as the wrong kind is forced onto the requested kind.</summary>
        public static bool ForceKind(bool enabled, bool hasPawn, bool hasRequestKind, bool kindDiffers) { return enabled && hasPawn && hasRequestKind && kindDiffers; }

        /// <summary>...and onto the requested xenotype when Biotech is on, the kind uses faction xenotypes and the wanted xenotype differs.</summary>
        public static bool ForceXenotype(bool biotech, bool hasGenes, bool usesFactionXenotypes, bool wantedExists, bool differs) { return biotech && hasGenes && usesFactionXenotypes && wantedExists && differs; }

        /// <summary>The world-label values the transpiled constants read: the wanted value while the boost is on, else the vanilla constant.</summary>
        public static float Current(bool boostEnabled, float wanted, float vanilla) { return boostEnabled ? wanted : vanilla; }
    }
}
