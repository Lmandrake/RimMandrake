using System;
using System.Collections.Generic;
using HarmonyLib;
using RimMandrake.CreatureBehaviors;
using Unity.Collections;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    // 0.2.0, found by the replay of STILL_WALK_6 (station "firm"): FlowWorks' deep sand has pathCost 300, firm sand almost
    // none. A swimmer that hunted somebody two cells inside a pool's far edge was given a path OUT of the pool, round it
    // over firm sand and in again; at the pool's edge it may not leave its ground, so the hunt was dropped and the person
    // never attacked. Here the cost is turned round for a swimmer that is confined to its swim ground: every cell that is
    // not its swim ground costs FirmCost more, so its path stays under the sand wherever sand leads to the target.
    //
    // Shape: PathRequest.IPathGridCustomizer (one ushort per cell, added to the cell's cost), the same that Direct Sun
    // uses; the grid is carried in Direct Sun's own class RM_SunPathCustomizer, so Direct Sun leaves the slot alone and a
    // swimmer under the sand pays no sun cost. Limit: a request whose slot another kit filled first (EnvironmentalHazards'
    // barriers, in a prefix on CreateRequest) keeps that kit's grid and gets none of ours. The path finder caches
    // by the customizer's identity, so a changed ground gets a NEW object, and the old array is disposed some ticks later
    // (RM_DeferredDisposal), never at once: a path job may still read it.
    public class RM_MapComponent_SwimGroundPaths : MapComponent
    {
        public const ushort FirmCost = 2000;       // far above deep sand's 300; below 10000, which would be impassable
        public const int RecheckTicks = 600;

        private sealed class Entry
        {
            public RM_SunPathCustomizer customizer;
            public int signature;
            public int checkedTick;
            public int[] pool;                 // per cell: the number of its connected pool of swim ground, 0 = not swim ground
        }

        private readonly Dictionary<RM_SandSwimExtension, Entry> byExt = new Dictionary<RM_SandSwimExtension, Entry>();
        private readonly RM_DeferredDisposal<RM_SunPathCustomizer> retired = new RM_DeferredDisposal<RM_SunPathCustomizer>(600);
        public static int served, built;

        public RM_MapComponent_SwimGroundPaths(Map map) : base(map)
        {
        }

        public PathRequest.IPathGridCustomizer For(RM_SandSwimExtension ext)
        {
            served++;
            return Fresh(ext).customizer;
        }

        /// <summary>True when a and b lie in one connected pool of this swimmer's ground (it can swim from one to the other).
        /// True also when the swimmer itself stands off its ground: then nothing is known and nothing is refused.</summary>
        public static bool SamePool(Pawn swimmer, IntVec3 a, IntVec3 b)
        {
            Map map = swimmer?.Map;
            RM_SandSwimExtension ext = swimmer?.TryGetComp<RM_CompSandSwim>()?.Ext ?? swimmer?.def.GetModExtension<RM_SandSwimExtension>();
            return SamePool(map, ext, a, b);
        }

        public static bool SamePool(Map map, RM_SandSwimExtension ext, IntVec3 a, IntVec3 b)
        {
            var comp = map?.GetComponent<RM_MapComponent_SwimGroundPaths>();
            if (ext == null || comp == null || !a.InBounds(map) || !b.InBounds(map)) return true;
            int[] pool = comp.Fresh(ext).pool;
            int pa = pool[map.cellIndices.CellToIndex(a)];
            return pa == 0 || pa == pool[map.cellIndices.CellToIndex(b)];
        }

        private Entry Fresh(RM_SandSwimExtension ext)
        {
            int now = Find.TickManager.TicksGame;
            if (!byExt.TryGetValue(ext, out Entry e))
            {
                e = new Entry { signature = int.MinValue, checkedTick = int.MinValue / 2 };
                byExt[ext] = e;
            }
            if (e.customizer == null || now - e.checkedTick >= RecheckTicks || now < e.checkedTick)
            {
                e.checkedTick = now;
                int sig = Signature(ext);
                if (e.customizer == null || sig != e.signature)
                {
                    retired.Retire(e.customizer, now);
                    e.customizer = Build(ext, out e.pool);
                    e.signature = sig;
                    built++;
                }
            }
            return e;
        }

        private int Signature(RM_SandSwimExtension ext)
        {
            int n = map.cellIndices.NumGridCells, h = 17;
            for (int i = 0; i < n; i++)
            {
                if (RM_SandSwimUtility.IsSwimTerrain(map.cellIndices.IndexToCell(i), map, ext)) h = unchecked(h * 31 + i);
            }
            return h;
        }

        private RM_SunPathCustomizer Build(RM_SandSwimExtension ext, out int[] pool)
        {
            int n = map.cellIndices.NumGridCells;
            var grid = new NativeArray<ushort>(n, Allocator.Persistent);
            pool = new int[n];
            for (int i = 0; i < n; i++)
            {
                bool swim = RM_SandSwimUtility.IsSwimTerrain(map.cellIndices.IndexToCell(i), map, ext);
                grid[i] = swim ? (ushort)0 : FirmCost;
                pool[i] = swim ? -1 : 0;
            }
            // flood each pool (eight neighbours, as a pawn moves)
            var open = new Stack<int>();
            int next = 0, w = map.Size.x, h = map.Size.z;
            for (int i = 0; i < n; i++)
            {
                if (pool[i] != -1) continue;
                next++;
                pool[i] = next;
                open.Push(i);
                while (open.Count > 0)
                {
                    int c = open.Pop(), cx = c % w, cz = c / w;
                    for (int dz = -1; dz <= 1; dz++)
                    {
                        for (int dx = -1; dx <= 1; dx++)
                        {
                            int x = cx + dx, z = cz + dz;
                            if (x < 0 || z < 0 || x >= w || z >= h) continue;
                            int j = z * w + x;
                            if (pool[j] == -1) { pool[j] = next; open.Push(j); }
                        }
                    }
                }
            }
            return new RM_SunPathCustomizer(grid);
        }

        public override void MapComponentTick()
        {
            if (retired.Count > 0 && Find.TickManager.TicksGame % 60 == 0) retired.DisposeDue(Find.TickManager.TicksGame);
        }

        public override void MapRemoved()
        {
            base.MapRemoved();
            // Not disposed here: MapRemoved runs before the map's path finder completes its jobs (Game.DeinitAndRemoveMap), and a
            // job of this tick may still read a grid. One grid is 2 bytes a cell; it is left to the process (audit of 2026-12-24).
            byExt.Clear();
        }
    }

    [StaticConstructorOnStartup]
    public static class RM_SwimGroundPathPatch
    {
        public static bool Armed;

        static RM_SwimGroundPathPatch()
        {
            try
            {
                var target = AccessTools.Method(typeof(Pawn_PathFollower), "GenerateNewPathRequest");
                if (target == null) { Log.Warning("[Stillsand] swim-ground pathing: GenerateNewPathRequest not found."); return; }
                var post = new HarmonyMethod(typeof(RM_SwimGroundPathPatch), nameof(Postfix)) { priority = Priority.First };
                new Harmony("mandrake.rm.stillsand.swimgroundpaths").Patch(target, null, post);
                Armed = true;
            }
            catch (Exception e) { Log.Warning("[Stillsand] swim-ground pathing not armed: " + e.Message); }
        }

        // Priority.First: before Direct Sun's postfix, which then finds the slot taken by its own class and leaves it.
        public static void Postfix(Pawn ___pawn, PathRequest __result)
        {
            if (__result == null || __result.customizer != null || ___pawn == null || !___pawn.Spawned) return;
            try
            {
                if (!RM_StillsandScope.Swimmers || !RM_StillsandScope.Ours(___pawn.def) || !RM_CreatureBehaviorsSettings.sandSwimEnabled) return;
                if (___pawn.Faction != null && ___pawn.Faction.IsPlayer) return;
                RM_SandSwimExtension ext = ___pawn.TryGetComp<RM_CompSandSwim>()?.Ext;
                if (ext == null || !ext.confinedToSwimTerrain) return;
                Map map = ___pawn.Map;
                if (!RM_SandSwimUtility.IsSwimTerrain(___pawn.Position, map, ext)) return;   // off its ground it may go home any way
                __result.customizer = map.GetComponent<RM_MapComponent_SwimGroundPaths>()?.For(ext);
            }
            catch (Exception e)
            {
                Log.ErrorOnce("[Stillsand] swim-ground pathing: " + e, 0x5711A2D);
            }
        }
    }
}
