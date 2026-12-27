using System;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>
    /// When a gale breaks an overhead power wire (his words, 2026-12-27: "REALLY high winds should actually sometimes break
    /// the power lines"). Pure rules; RM_MapComponent_Aerial.GaleTick asks them once a second and holds the state.
    ///  * Only in a gale: Ignition's own top word for its wind ("gale", from 12, 3.0 on vanilla's scale), or without Ignition
    ///    the top of vanilla's range (2.6 of a most of 3.0; a common thunderstorm runs 1.25 to about 2.2).
    ///  * Rare: ten middling spans lose about one in a long gale (<see cref="LongGaleTicks"/>, half a day at full strength).
    ///  * Not blind luck: long, tight wires that stand across the open wind go first (<see cref="Exposure"/>).
    ///  * Seen coming: the span strains for <see cref="StrainTicks"/> (it whips hardest and sparks at one insulator), then snaps.
    ///  * One at a time, and a quiet spell after each (<see cref="QuietTicks"/>).
    /// </summary>
    public static class GaleRule
    {
        /// <summary>Ticks between two looks at the wind.</summary>
        public const int CheckTicks = 60;
        /// <summary>A long gale, ticks: half a day. The rate below is set on it.</summary>
        public const double LongGaleTicks = 30000;
        /// <summary>Wires that ten middling spans lose in one long gale at full strength.</summary>
        public const double LostOfTenInALongGale = 1.0;
        /// <summary>How long a span strains before it snaps (ticks; 7 s at speed 1).</summary>
        public const int StrainTicks = 420;
        /// <summary>After a wire snaps, no other begins to strain for this long (ticks, two hours): two at once is a rare sight.</summary>
        public const int QuietTicks = 5000;
        /// <summary>A gale is over when the wind has stayed under gale strength this long (ticks, two hours); the next one sends its own letter.</summary>
        public const int GaleOverTicks = 5000;
        /// <summary>A gust's strength fades from the wind reading over this many seconds, so the lulls between gusts are one gale.</summary>
        public const double GustFadeSec = 8;

        /// <summary>The wind (vanilla scale) a gale begins at, and the wind it is at full strength.</summary>
        public static double From(bool ignition) => ignition ? 3.0 : 2.6;
        public static double Full(bool ignition) => ignition ? 4.5 : 3.0;

        /// <summary>The gale's strength on a wire: 0 under a gale, a tenth as it begins, 1 at full strength, never more.</summary>
        public static double Force(double wind, bool ignition)
        {
            double a = From(ignition), b = Full(ignition);
            if (!(wind >= a)) return 0;
            return 0.1 + 0.9 * Math.Min(1, (wind - a) / (b - a));
        }

        /// <summary>The wind reading a gale is judged by: a gust counts at once and fades over <see cref="GustFadeSec"/>.</summary>
        public static double HoldGust(double held, double now, double sec) =>
            Math.Max(Math.Max(0, now), Math.Max(0, held) * Math.Exp(-Math.Max(0, sec) / GustFadeSec));

        /// <summary>How readily a span breaks beside a middling one (10 cells, shipped sag, wind at a slant, open ground = 1).</summary>
        /// <param name="len">span length, cells</param>
        /// <param name="sagShare">its sag as a share of its length</param>
        /// <param name="across">0 the wind runs along the wire, 1 straight across it</param>
        /// <param name="shelter">0 open ground, 1 wholly behind hills or walls</param>
        public static double Exposure(double len, double sagShare, double across, double shelter)
        {
            double l = Math.Min(3, Math.Pow(Math.Max(0, len) / 10, 1.6));
            double tight = Math.Max(0.5, Math.Min(2, Math.Pow(0.06 / Math.Max(0.015, sagShare), 0.7)));
            double x = Math.Max(0, Math.Min(1, across));
            double lie = (0.12 + 0.88 * x * x) / 0.56;
            return l * tight * lie * (1 - 0.9 * Math.Max(0, Math.Min(1, shelter)));
        }

        /// <summary>The chance that this span begins to strain in one look at the wind (<paramref name="setting"/>: the Mod
        /// Settings strength, 1 as shipped).</summary>
        public static double Chance(double wind, bool ignition, double exposure, double setting)
        {
            double f = Force(wind, ignition);
            if (f <= 0 || exposure <= 0 || setting <= 0) return 0;
            return Math.Min(1, LostOfTenInALongGale / 10 * CheckTicks / LongGaleTicks * f * exposure * setting);
        }

        /// <summary>Whether any span may begin to strain now: none strains already, and the quiet spell since the last snap is over.</summary>
        public static bool MayBegin(bool anyStraining, int now, int lastSnapTick) =>
            !anyStraining && (lastSnapTick < 0 || now - lastSnapTick >= QuietTicks);

        public enum Strain { Holds, Eases, Snaps }

        /// <summary>What a straining span does: it snaps when its time is up, and eases if the wind has fallen well below a gale.</summary>
        public static Strain Next(int age, double wind, bool ignition)
        {
            if (wind < 0.8 * From(ignition)) return Strain.Eases;
            return age >= StrainTicks ? Strain.Snaps : Strain.Holds;
        }

        /// <summary>How hard a straining span is drawn, 0..1: it comes on over the first second and a half and builds to the snap.</summary>
        public static double Shown(int age)
        {
            if (age < 0) return 0;
            double rise = Math.Min(1, age / 90.0), build = Math.Min(1, age / (double)StrainTicks);
            return rise * rise * (3 - 2 * rise) * (0.55 + 0.45 * build);
        }

        /// <summary>One letter for a gale: due for the first wire that snaps in it. <paramref name="galeSince"/> is the tick this
        /// gale was first felt (-1 not known: just after a load), <paramref name="lastSnapTick"/> the last wire a gale took (-1 none).</summary>
        public static bool LetterDue(int galeSince, int lastSnapTick, int now)
        {
            if (lastSnapTick < 0) return true;
            return galeSince >= 0 ? lastSnapTick < galeSince : now - lastSnapTick > LongGaleTicks;
        }

        /// <summary>When the gale that blows now was first felt.</summary>
        public struct Watch
        {
            /// <summary>The tick this gale was first felt; -1: no gale, or one already blowing at the first look after a load.</summary>
            public int Since;
            private int felt;
            private bool looked, blowing;
            public static Watch New => new Watch { Since = -1 };

            public void Look(bool galeWind, int now)
            {
                if (galeWind)
                {
                    if (!blowing) Since = looked ? now : -1;
                    blowing = true;
                    felt = now;
                }
                else if (blowing && now - felt > GaleOverTicks) { blowing = false; Since = -1; }
                looked = true;
            }
        }

        /// <summary>How far upwind a hill or a wall still shelters a wire, cells.</summary>
        public const int LeeCells = 6;

        /// <summary>How much of a span stands behind something, 0..1: at each point along it, a roof over it, or a cell that
        /// is filled (rock, a wall) within <see cref="LeeCells"/> upwind. (<paramref name="vx"/>, <paramref name="vz"/>) is the
        /// way the wind blows, length 1; 0,0 when the wind has no direction: then the share of the four sides that are closed.</summary>
        public static double Shelter(double ax, double az, double bx, double bz, double vx, double vz, Func<int, int, bool> filled, Func<int, int, bool> roofed)
        {
            double len = Math.Sqrt((bx - ax) * (bx - ax) + (bz - az) * (bz - az));
            int n = Math.Max(3, (int)Math.Ceiling(len / 2) + 1);
            double sum = 0;
            for (int i = 0; i < n; i++)
            {
                double t = (i + 0.5) / n, x = ax + (bx - ax) * t, z = az + (bz - az) * t;
                if (roofed((int)Math.Floor(x), (int)Math.Floor(z))) sum += 1;
                else if (vx != 0 || vz != 0) sum += Behind(x, z, -vx, -vz, filled) ? 1 : 0;
                else sum += ((Behind(x, z, 1, 0, filled) ? 1 : 0) + (Behind(x, z, -1, 0, filled) ? 1 : 0) + (Behind(x, z, 0, 1, filled) ? 1 : 0) + (Behind(x, z, 0, -1, filled) ? 1 : 0)) / 4.0;
            }
            return sum / n;
        }

        private static bool Behind(double x, double z, double dx, double dz, Func<int, int, bool> filled)
        {
            for (int k = 1; k <= LeeCells; k++) if (filled((int)Math.Floor(x + dx * k), (int)Math.Floor(z + dz * k))) return true;
            return false;
        }

        /// <summary>How a span stands to the wind, in the card's words (the tail of RM_GSS_Card_Gale_*).</summary>
        public static string Words(double exposure, double shelter)
        {
            if (shelter >= 0.6) return "Sheltered";
            if (exposure >= 2.2) return "First";
            if (exposure >= 0.8) return "Exposed";
            return "Safe";
        }
    }
}
