using RimWorld;
using Verse;

namespace RimMandrake.StarWars.Races
{
    /// <summary>The casket of a first Forsaken. A structure that sets a sleeper into a casket gives him no faction (KCSG), and the game sends only the ancients of the
    /// hostile faction against the crew when a casket opens: a ruler of the old empire would have woken as a stranger who stands about. He wakes as an enemy.</summary>
    public class Building_ForsakenSleeperCasket : Building_AncientCryptosleepCasket
    {
        public override void EjectContents()
        {
            if (!contentsKnown)
                foreach (Thing held in innerContainer)
                    if (held is Pawn sleeper && sleeper.Faction == null && sleeper.RaceProps.Humanlike)
                        sleeper.SetFaction(Faction.OfAncientsHostile);
            base.EjectContents();
        }
    }
}
