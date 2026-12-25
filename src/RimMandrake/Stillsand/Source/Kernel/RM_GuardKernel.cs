using System.Collections.Generic;

namespace RimMandrake.Stillsand
{
    // Verse-free decisions that keep a rule from reaching too far: a cave's keeper is not a stranded swimmer, and what was
    // remembered under one clock is not trusted under an earlier one (a save loaded back).
    public static class RM_GuardKernel
    {
        /// <summary>A swimmer in a cave or in ground nobody has seen is a den's keeper: it is at home on the rock.</summary>
        public static bool DenKeeper(bool onSwimGround, bool roofed, bool fogged, bool denSleep)
        {
            return !onSwimGround && (roofed || fogged || denSleep);
        }

        /// <summary>Something remembered at <paramref name="tick"/> still counts at <paramref name="now"/>. A tick that lies
        /// ahead of the clock comes from another game or a later moment of this one: it never counts.</summary>
        public static bool Fresh(int now, int tick, int span)
        {
            return now >= tick && now - tick < span;
        }

        /// <summary>The load folder of one part of a joined mod (".../Biomes/Stillsand"), or null when the mod stands alone:
        /// then its own root may carry the part's name, and no folder lies under another one's "Biomes".</summary>
        public static string MemberFolder(IEnumerable<string> loadFolders, string part)
        {
            if (loadFolders == null) return null;
            foreach (string f in loadFolders)
            {
                string[] seg = (f ?? "").Replace('\\', '/').TrimEnd('/').Split('/');
                if (seg.Length > 2 && seg[seg.Length - 1] == part && seg[seg.Length - 2] == "Biomes") return f;
            }
            return null;
        }
    }
}
