// The pure rules of the word of a thing: what starts a word, when it arrives, and how it is said. No Verse, so the selftest runs
// them with no game. The contract with other mods: ../../WORD_OF_A_THING.md.
namespace RimMandrake.Property
{
    /// <summary>The three events that start a word. There is no fourth.</summary>
    public enum RM_WordEvent { Town, Trader, Offer }

    public static class RM_WordKernel
    {
        /// <summary>One of the clan shows the thing (worn, or open in the hand) in a town, and somebody there looks who is not at war
        /// with the clan: a witness in a fight has other things to tell.</summary>
        public static bool InTown(bool shown, bool inTown, bool somebodyLooks) { return shown && inTown && somebodyLooks; }

        /// <summary>The one who deals shows the thing to the trader. A voice on the comms sees nothing.</summary>
        public static bool WithTrader(bool shown, bool overComms) { return shown && !overComms; }

        /// <summary>The thing was put up for sale. What becomes of the sale does not matter. A gift is no sale.</summary>
        public static bool Offered(int countForSale, bool gift) { return countForSale > 0 && !gift; }

        public static int Due(int seenTick, float days, int ticksPerDay) { return seenTick + (int)((days > 0f ? days : 0f) * ticksPerDay); }

        public static bool Arrives(int now, int due) { return now >= due; }

        /// <summary>How those who hear of it say how they heard.</summary>
        public static string Sentence(RM_WordEvent how, bool worn, string place)
        {
            switch (how)
            {
                case RM_WordEvent.Town: return "You were seen " + (worn ? "wearing" : "carrying") + " it in " + place + ".";
                case RM_WordEvent.Trader: return "You " + (worn ? "wore" : "carried") + " it when you dealt with " + place + ".";
                default: return "You offered it for sale to " + place + ".";
            }
        }

        /// <summary>The line at the moment when somebody notices. bearer: null when nobody has the thing on him.</summary>
        public static string Notice(string who, bool many, bool overComms, string things, string bearer)
        {
            if (overComms) return who + " asks twice about the " + things + ".";
            return who + (many ? " look" : " looks") + " a long time at the " + things + (bearer != null ? " on " + bearer : "") + ".";
        }
    }
}
