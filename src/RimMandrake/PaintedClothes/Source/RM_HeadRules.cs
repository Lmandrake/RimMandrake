using System.Collections.Generic;

namespace RimMandrake.PaintedClothes
{
    // The rules of RM_Heads.cs in plain values, without the game, so that a test can run them (selftest_clothes_regressions.py).
    public static class HeadRules
    {
        public const string Chins = "OnManChins/", Low = "OnPaintedBodies/", High = "OnHighBrows/", Snouts = "OnSnouts/";
        public static readonly string[] AllSets = { Chins + High, Chins + Low, Chins, High, Low };

        // marked: what the head says of itself; null when it says nothing. The heads of the painted men and women come from the mod Faces, not from the game.
        public static bool ManlikeChin(bool? marked, bool gamesOwn, bool paintedPerson) => marked ?? (gamesOwn || paintedPerson);

        // The sets of pictures that fit a head, the best first. A head without the chin of a man never gets a strap or a chin bar.
        public static IEnumerable<string> Sets(bool manlikeChin, bool highEyes, bool highBrows)
        {
            foreach (string set in AllSets)
                if ((manlikeChin || !set.StartsWith(Chins)) && (highBrows || !set.EndsWith(High)) && (highEyes || !set.EndsWith(Low))) yield return set;
        }

        // Which of its pictures a garment of the body takes. A head with a snout may have its own cut: it wins over the cut for the painted people, because the two
        // wear one body and his neck is not theirs.
        public static string Body(string plain, string painted, string snouted, bool snout, bool paintedTorso) =>
            snout && snouted != null ? snouted : paintedTorso && painted != null ? painted : plain;

        // What a person has on the head, garment by garment.
        public struct Worn
        {
            private bool any, closed, overFace, strange;

            // closed: shuts the whole head in. overFace: covers the eyes or the whole head. painted: its picture was made for heads like this one.
            public void Add(bool closed, bool overFace, bool painted)
            {
                any = true; this.closed |= closed; this.overFace |= overFace; strange |= !painted;
            }

            // Every hat lies where it was painted, so nothing may move it.
            public bool LiesAsPainted => any && !closed && !strange;

            // A hat that nobody painted for this head goes up so that the eyes show. From behind there are no eyes to clear, and a lifted hat shows the bare skull.
            public float Lift(float up, bool fromBehind) => any && strange && !closed && !overFace && !fromBehind ? up : 0f;
        }

        // How much wider than its picture a body is drawn. painted: the factor of the painted bodies of the mod Faces. asked: what the head asks of a lean body under
        // it. youngPicture: the mod Faces painted this body for somebody under 18, clothes and all. The greater one counts, never both.
        public static float BodyWidth(float painted, float asked, bool lean, bool youngPicture) => lean && !youngPicture && asked > painted ? asked : painted;

        // covers: the garment lies over the crown, the eyes or the whole head. airtight: it keeps a person alive in a vacuum, so it goes on every head that has no closed
        // helmet of its own shape. madeForIt: made for this very head. ownHelmet: such a helmet is in the game.
        public static bool Fits(bool noHats, bool noMasks, bool closed, bool overMouth, bool covers, bool airtight, bool madeForIt = false, bool ownHelmet = false) =>
            madeForIt || !(ownHelmet && covers && (closed || airtight)) && (closed || !(noMasks && overMouth) && !(noHats && covers && !airtight));
    }
}
