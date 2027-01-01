using System;
using System.Collections.Generic;

namespace RimMandrake.Utinni.Antiquities
{
    public enum SiteKind { None, Ruin, Vault }

    /// <summary>The numbers of the supply: Defs/AntiquitySites and the Mod Settings give them.</summary>
    public sealed class SupplyRules
    {
        /// <summary>The most pieces that the world ever gives.</summary>
        public int world = 86;
        public int ruinMin = 1, ruinMax = 3, vaultMin = 8, vaultMax = 15;
        /// <summary>So many vaults are kept a full hoard of <see cref="vaultMin"/>: ruins and traders never use it up.</summary>
        public int vaultsInWorld = 6;
        /// <summary>The most of the pieces that come through traders and towns.</summary>
        public int tradeMax = 6;
    }

    /// <summary>How many pieces the world has given and how many a place may still give, with no game in it (Source/SelfTest/Supply
    /// runs it offline). One count for the whole world, so that no two sources can both hand out the last piece. A place is asked
    /// at each new map of it: the first time it gives its pieces, and after that only those that a crew left there unread.</summary>
    public sealed class PieceSupply
    {
        public int ruins, vaults, trade, other, vaultSites;
        /// <summary>Each place that has given its pieces, and how many of them lie there still, unread.</summary>
        public Dictionary<string, int> left = new Dictionary<string, int>();

        public int Given => ruins + vaults + trade + other;

        public bool Knows(string key) { return left.ContainsKey(key); }

        /// <summary>What may still come into the world while every vault that nobody has opened keeps a full hoard.</summary>
        public int Room(SupplyRules r, bool openingVault = false)
        {
            int unopened = Math.Max(0, r.vaultsInWorld - vaultSites - (openingVault ? 1 : 0));
            return Math.Max(0, r.world - Given - unopened * r.vaultMin);
        }

        /// <summary>Pieces that the game lays at a place on its new map. <paramref name="lying"/>: pieces that lie there already,
        /// because the place's own maker put them there or because another mod kept them from the last visit.</summary>
        public int Arrive(SupplyRules r, string key, SiteKind kind, int lying, Func<float> rand01)
        {
            if (kind == SiteKind.None) return 0;
            if (left.TryGetValue(key, out int still)) return Math.Max(0, still - lying);
            left[key] = 0;
            bool vault = kind == SiteKind.Vault;
            int min = vault ? r.vaultMin : r.ruinMin, max = vault ? r.vaultMax : r.ruinMax;
            int lay = 0;
            if (lying < min)
            {
                int want = min + Math.Min(max - min, (int)(rand01() * (max - min + 1)));
                // a vault never gives less than a full hoard, also when a source that asks nobody has overdrawn the world
                int room = vault ? Math.Max(min, Room(r, true)) : Room(r);
                lay = Math.Max(0, Math.Min(want, room) - lying);
            }
            if (vault) { vaults += lying + lay; vaultSites++; } else ruins += lying + lay;
            return lay;
        }

        /// <summary>So many pieces found no free spot at the place, and the world keeps them for another.</summary>
        public void NotLaid(SiteKind kind, int n) { if (kind == SiteKind.Vault) vaults -= n; else ruins -= n; }

        /// <summary>The place's map goes away: what lies there unread waits for the next visit.</summary>
        public void Leave(string key, int unread)
        {
            if (left.ContainsKey(key)) left[key] = unread;
        }

        public bool TraderMayHold(SupplyRules r) { return trade < r.tradeMax && Room(r) > 0; }

        /// <summary>A piece came to the clan from elsewhere: bought, or made by another source.</summary>
        public void Came(bool fromTrade) { if (fromTrade) trade++; else other++; }
    }
}
