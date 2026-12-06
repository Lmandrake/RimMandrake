using System;
using System.Collections.Generic;

namespace RimMandrake.GimmeSomeSlack.Aerial
{
    /// <summary>GSS 0.4.0 (bar liquid_conducts_by_its_nature; cross-mod contract owned by Gimme Some Slack):
    /// terrain conductivity classes. FlowWorks declares each of its liquids against this contract on TerrainDef
    /// via RimMandrake.GimmeSomeSlack.RM_ConductivityExtension; undeclared terrains take DefaultFor.</summary>
    public enum LiquidConductivity { None = 0, Weak = 1, Water = 2, Strong = 3 }

    /// <summary>What kind of live wire source is electrifying a conductive liquid cell.</summary>
    public enum LiquidSourceKind { FallenWire = 0, FloorEnd = 1, DroppedCord = 2, ShockFloor = 3 }

    /// <summary>One live (or dead) wire source lying on a terrain cell.</summary>
    public struct LiquidSource
    {
        public int X, Z;
        public LiquidSourceKind Kind;
        public bool Live;

        public LiquidSource(int x, int z, LiquidSourceKind kind, bool live)
        {
            X = x; Z = z; Kind = kind; Live = live;
        }
    }

    /// <summary>One electrified liquid cell: which live source wire makes it live and its step distance from that source.</summary>
    public struct ElectrifiedCell
    {
        public int SourceX, SourceZ;
        public LiquidSourceKind SourceKind;
        public int Distance;
    }

    /// <summary>
    /// GSS 0.4.0 (bars live_wire_electrifies_liquid, electrified_liquid_shown_and_cut, liquid_conducts_by_its_nature):
    /// Verse-free conductivity contract and reach flood fill, compiled into both the mod DLL and the offline SelfTest.
    /// </summary>
    public static class ConductiveLiquid
    {
        /// <summary>Maximum reach in cells for each conductivity class (Strong > Water > Weak > None == 0).
        /// Salt water (Strong) carries a zap farther than fresh water (Water); non-conducting liquids (None) carry none.</summary>
        public static int ReachOf(LiquidConductivity c)
        {
            switch (c)
            {
                case LiquidConductivity.Weak: return 3;
                case LiquidConductivity.Water: return 6;
                case LiquidConductivity.Strong: return 10;
                default: return 0;
            }
        }

        /// <summary>Default conductivity when a TerrainDef carries no RM_ConductivityExtension:
        /// water-tagged terrains that extinguish fire conduct like Water; dry ground and burnable liquids
        /// (extinguishesFire == false, e.g. oil, tar, fuel) conduct None.</summary>
        public static LiquidConductivity DefaultFor(bool isWater, bool extinguishesFire) =>
            (isWater && extinguishesFire) ? LiquidConductivity.Water : LiquidConductivity.None;

        /// <summary>Strict parser for RM_ConductivityExtension.conductivity ("None", "Weak", "Water", "Strong").</summary>
        public static bool TryParseConductivity(string raw, out LiquidConductivity value)
        {
            value = LiquidConductivity.None;
            if (string.IsNullOrEmpty(raw)) return false;
            if (int.TryParse(raw, out _)) return false;
            if (!Enum.TryParse(raw, false, out LiquidConductivity parsed) || !Enum.IsDefined(typeof(LiquidConductivity), parsed))
                return false;
            value = parsed;
            return true;
        }

        /// <summary>Resolve a terrain's conductivity from an optional RM_ConductivityExtension. A malformed declaration logs a
        /// diagnostic through <paramref name="onMalformed"/>, is skipped, and falls back to <see cref="DefaultFor"/>.</summary>
        public static LiquidConductivity Resolve(string declaredRaw, bool hasExtension, bool isWater, bool extinguishesFire, Action<string> onMalformed = null)
        {
            if (!hasExtension) return DefaultFor(isWater, extinguishesFire);
            if (TryParseConductivity(declaredRaw, out LiquidConductivity parsed)) return parsed;
            onMalformed?.Invoke($"malformed RM_ConductivityExtension conductivity '{declaredRaw ?? "<null>"}'; skipping extension and using default");
            return DefaultFor(isWater, extinguishesFire);
        }

        /// <summary>Inspect readout for an electrified liquid cell, naming the live source wire.</summary>
        public static string InspectReadout(int sourceX, int sourceZ, LiquidSourceKind kind)
        {
            string what = kind == LiquidSourceKind.ShockFloor ? "shock floor" : "live wire";
            return $"Electrified: {what} at ({sourceX}, {sourceZ})";
        }

        private static readonly (int dx, int dz)[] Cardinal = { (1, 0), (-1, 0), (0, 1), (0, -1) };

        /// <summary>Flood-fill electrified liquid cells from all live sources over a grid of conductivity classes.
        /// Never crosses LiquidConductivity.None (dry ground or non-conducting liquid). Each step into a cell of class c
        /// attenuates by 1.0 / ReachOf(c), so a uniform pool reaches exactly ReachOf(c) cells and mixed pools blend smoothly.
        /// When shockOn or electrifiedLiquidEnabled is false, or all sources are dead, returns an empty map immediately.</summary>
        public static Dictionary<(int x, int z), ElectrifiedCell> FloodFill(
            int width, int height,
            Func<int, int, LiquidConductivity> terrainAt,
            IEnumerable<LiquidSource> sources,
            bool shockOn, bool electrifiedLiquidEnabled)
        {
            var result = new Dictionary<(int x, int z), ElectrifiedCell>();
            if (!ShockRule.LiquidElectrifies(shockOn, electrifiedLiquidEnabled, true) || terrainAt == null || sources == null || width <= 0 || height <= 0)
                return result;

            var bestCost = new Dictionary<(int x, int z), double>();
            var queue = new Queue<(int x, int z, int sx, int sz, LiquidSourceKind kind, int dist, double cost)>();

            foreach (LiquidSource s in sources)
            {
                if (!s.Live || s.X < 0 || s.X >= width || s.Z < 0 || s.Z >= height) continue;
                LiquidConductivity c0 = terrainAt(s.X, s.Z);
                if (ReachOf(c0) <= 0) continue;
                var key = (s.X, s.Z);
                if (bestCost.TryGetValue(key, out double prev) && prev <= 0.0) continue;
                bestCost[key] = 0.0;
                result[key] = new ElectrifiedCell { SourceX = s.X, SourceZ = s.Z, SourceKind = s.Kind, Distance = 0 };
                queue.Enqueue((s.X, s.Z, s.X, s.Z, s.Kind, 0, 0.0));
            }

            while (queue.Count > 0)
            {
                var cur = queue.Dequeue();
                if (bestCost.TryGetValue((cur.x, cur.z), out double recorded) && cur.cost > recorded + 1e-9) continue;
                for (int i = 0; i < Cardinal.Length; i++)
                {
                    int nx = cur.x + Cardinal[i].dx;
                    int nz = cur.z + Cardinal[i].dz;
                    if (nx < 0 || nx >= width || nz < 0 || nz >= height) continue;
                    LiquidConductivity nc = terrainAt(nx, nz);
                    int reach = ReachOf(nc);
                    if (reach <= 0) continue;
                    double nextCost = cur.cost + (1.0 / reach);
                    if (nextCost > 1.0 + 1e-9) continue;
                    var nkey = (nx, nz);
                    if (bestCost.TryGetValue(nkey, out double prevCost) && prevCost <= nextCost + 1e-9) continue;
                    bestCost[nkey] = nextCost;
                    int nextDist = cur.dist + 1;
                    result[nkey] = new ElectrifiedCell { SourceX = cur.sx, SourceZ = cur.sz, SourceKind = cur.kind, Distance = nextDist };
                    queue.Enqueue((nx, nz, cur.sx, cur.sz, cur.kind, nextDist, nextCost));
                }
            }

            return result;
        }
    }
}
