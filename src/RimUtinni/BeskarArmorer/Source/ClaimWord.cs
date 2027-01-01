// The Mandalorian answer to stolen beskar, part 4: the word. The Property mod notices beskar in a town, before a trader or up for sale,
// and carries the word (src/RimMandrake/RimProperty/WORD_OF_A_THING.md). Without that mod nobody hears and nobody comes.
using System.Collections.Generic;
using System.Runtime.CompilerServices;
using RimMandrake.Property;
using Verse;

namespace RimMandrake.Utinni.BeskarArmorer
{
    public static class ClaimWord
    {
        public const string Key = "beskar";

        /// <summary>Is there somebody to carry the word? Asked by the name of the type, so a mod that joins the Property mod counts too.</summary>
        public static readonly bool Carried = GenTypes.GetTypeInAnyAssembly("RimMandrake.Property.RM_WordOfAThing") != null;

        public static void Listen() { if (Carried) Declare(); }

        // a method of its own: the game reads the types of the Property mod only when it runs
        [MethodImpl(MethodImplOptions.NoInlining)]
        private static void Declare() { RM_WordOfAThing.Declare(Key, "beskar", "the Mandalorians", Covers, Seen, Arrived); }

        /// <summary>Beskar that is not the clan's own. What a guest of a quest wears is no affair of the clan.</summary>
        private static bool Covers(Thing t)
        {
            if (!RM_BeskarClaim.On || !BeskarUtil.Carries(t) || (ClaimPieces.Mark(t)?.forged ?? true)) return false;
            return !(t.ParentHolder?.ParentHolder is Pawn p) || !ClaimPieces.Exempt(p);
        }

        private static void Seen(List<Thing> things, int tick)
        {
            foreach (Thing t in things)
            {
                CompBeskarPiece c = ClaimPieces.Mark(t);
                if (c != null && c.seenTick < 0) c.seenTick = tick;
            }
        }

        private static void Arrived(List<Thing> things, int seenTick, string sentence) { RM_BeskarClaim.Get?.Hear(things, seenTick, sentence); }
    }
}
