using System;
using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Watchers
{
    /// <summary>
    /// WATCHER_CREATURES_MOD_1. The shared queries and the two state changes (hide, emerge), so the
    /// job, the comp and the death handler all ask and do the identical thing.
    /// </summary>
    public static class RM_WatcherUtility
    {
        public static float FlinchRadius(RM_WatcherExtension ext)
        {
            return RM_WatcherKernel.FlinchRadius(ext.flinchRadius, RM_WatchersSettings.flinchRadiusScale);
        }

        /// <summary>Nearest spawned pawn that is not its own kind within the watch radius, and
        /// whether any such pawn is inside the flinch radius. "Its own kind" = same race def.</summary>
        public static Pawn NearestOther(Pawn watcher, RM_WatcherExtension ext, out bool inFlinch)
        {
            inFlinch = false;
            Map map = watcher.Map;
            if (map == null)
            {
                return null;
            }
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            var others = new List<Pawn>(pawns.Count);
            var distSq = new List<float>(pawns.Count);
            for (int i = 0; i < pawns.Count; i++)
            {
                Pawn p = pawns[i];
                if (p == watcher || p.def == watcher.def)
                {
                    continue;
                }
                others.Add(p);
                distSq.Add((p.Position - watcher.Position).LengthHorizontalSquared);
            }
            int best = RM_WatcherKernel.Nearest(distSq, ext.watchRadius, FlinchRadius(ext), out inFlinch);
            return best < 0 ? null : others[best];
        }

        public static bool OnMedium(Pawn p, RM_WatcherExtension ext)
        {
            return p.Map != null && ext.IsMedium(p.Position.GetTerrain(p.Map));
        }

        public static bool IsHidden(Pawn p, RM_WatcherExtension ext)
        {
            return ext.hiddenHediff != null && p.health?.hediffSet != null && p.health.hediffSet.HasHediff(ext.hiddenHediff);
        }

        /// <summary>Go under: hediff on, sign on the cell, a puff. Returns the sign.</summary>
        public static RM_WatcherSign Hide(Pawn p, RM_WatcherExtension ext)
        {
            Map map = p.Map;
            if (map == null)
            {
                return null;
            }
            if (!IsHidden(p, ext))
            {
                p.health.AddHediff(HediffMaker.MakeHediff(ext.hiddenHediff, p));
                RM_CompWatcher eye = p.GetComp<RM_CompWatcher>();
                if (eye != null)
                {
                    // the eye's lid and sinking dome count from here; one that was still coming up goes down from where it is
                    int now = Find.TickManager.TicksGame;
                    eye.hideTick = now - RM_WatcherEyeKernel.HideFrom(eye.riseTick >= eye.hideTick ? now - eye.riseTick : -1);
                }
            }
            if (ext.puffScale > 0f)
            {
                FleckMaker.ThrowDustPuff(p.Position, map, ext.puffScale);
            }
            var sign = (RM_WatcherSign)ThingMaker.MakeThing(ext.signDef);
            sign.owner = p;
            GenSpawn.Spawn(sign, p.Position, map);
            return sign;
        }

        /// <summary>Come up (or clean up on any job exit): hediff off, sign gone with any order on it.</summary>
        public static void Emerge(Pawn p, RM_WatcherExtension ext, ref RM_WatcherSign sign, bool puff)
        {
            if (ext?.hiddenHediff != null && p?.health?.hediffSet != null)
            {
                Hediff h = p.health.hediffSet.GetFirstHediffOfDef(ext.hiddenHediff);
                if (h != null)
                {
                    p.health.RemoveHediff(h);
                    RM_CompWatcher eye = p.GetComp<RM_CompWatcher>();
                    if (eye != null)
                    {
                        // the eye's rise counts from here; one that was still going down comes up from where it is
                        int now = Find.TickManager.TicksGame;
                        eye.riseTick = now - RM_WatcherEyeKernel.RiseFrom(eye.hideTick > eye.riseTick ? now - eye.hideTick : -1);
                    }
                }
            }
            if (sign != null && !sign.Destroyed)
            {
                sign.MapHeld?.designationManager.RemoveAllDesignationsOn(sign);
                sign.Destroy();
            }
            sign = null;
            if (puff && p != null && p.Spawned && ext.puffScale > 0f)
            {
                FleckMaker.ThrowDustPuff(p.Position, p.Map, ext.puffScale);
            }
        }

        public static int ActiveWatchers(Map map)
        {
            int n = 0;
            IReadOnlyList<Pawn> pawns = map.mapPawns.AllPawnsSpawned;
            for (int i = 0; i < pawns.Count; i++)
            {
                if (pawns[i].CurJobDef == RM_WatchersDefOf.RM_WatcherWatch)
                {
                    n++;
                }
            }
            return n;
        }

        /// <summary>Nearest reachable standable medium cell within 40 (the radial pattern's reach).</summary>
        public static bool TryFindMediumCell(Pawn p, RM_WatcherExtension ext, out IntVec3 cell)
        {
            cell = IntVec3.Invalid;
            Map map = p.Map;
            if (map == null || !ext.HasMedium)
            {
                return false;
            }
            int reachFailures = 0;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(p.Position, 40f, false))
            {
                if (!c.InBounds(map) || !ext.IsMedium(c.GetTerrain(map)) || !c.Standable(map))
                {
                    continue;
                }
                if (p.CanReach(c, PathEndMode.OnCell, Danger.Some))
                {
                    cell = c;
                    return true;
                }
                if (++reachFailures > 30)
                {
                    return false;
                }
            }
            return false;
        }

        /// <summary>Every sign on the map owned by this pawn goes, with any order on it (death, orphan repair).</summary>
        public static void RemoveSignsOf(Pawn pawn, Map map, ThingDef signDef)
        {
            if (map == null || signDef == null)
            {
                return;
            }
            List<Thing> things = map.listerThings.ThingsOfDef(signDef);
            for (int i = things.Count - 1; i >= 0; i--)
            {
                if (things[i] is RM_WatcherSign s && s.owner == pawn && !s.Destroyed)
                {
                    map.designationManager.RemoveAllDesignationsOn(s);
                    s.Destroy();
                }
            }
        }
    }
}
