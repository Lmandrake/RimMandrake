using System.Collections.Generic;
using System.Globalization;
using System.Reflection;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.SouthDrawsFront
{
    public static partial class SouthDrawsFrontPatches
    {
        private const int MaxPairs = 40;   // of each kind: the answer travels as one line through the bridge

        /// <summary>Read-only live probe (prove_draw_order_live.py, by jawa/static_call): the setting, the routing, and every
        /// pair of large things on the current map whose pictures meet, as "south|north|zS|zN|yS|yN|seedS|seedN". Larger y =
        /// in front. y is the altitude the game drew or printed at last: `pair` two pawns (standing, lying or dead), `plants`
        /// two plants, `mixed` a plant and an animal. An animal that stands north of the other thing (half a row or more) is
        /// given by the highest point of its picture, with its packs and wounds and the tilt of its mesh. Allocates; never per
        /// frame.</summary>
        public static string Probe()
        {
            var sb = new StringBuilder();
            sb.Append("setting=").Append(SouthDrawsFrontSettings.southDrawsFront ? 1 : 0)
              .Append(";pawnRouted=").Append(pawnRouted ? 1 : 0).Append(";printRouted=").Append(printRouted ? 1 : 0)
              .Append(";animalsRouted=").Append(animalsRouted ? 1 : 0).Append(";plantsOverRouted=").Append(plantsOverRouted ? 1 : 0);
            Map map = Find.CurrentMap;
            if (map == null)
                return sb.Append(";map=none").ToString();
            var big = new List<Pawn>();
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
                if (DrawnOnGround(p, map))
                    big.Add(p);
            foreach (Thing c in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
                if (c is Corpse corpse && DrawnOnGround(corpse.InnerPawn, map))
                    big.Add(corpse.InnerPawn);
            var plants = new List<Thing>();
            CellRect view = Find.CameraDriver.CurrentViewRect;
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Plant))
                if (view.Contains(t.Position) && MatureCells(t.def) > SouthDrawsFrontKernel.LargeSize)
                    plants.Add(t);
            sb.Append(";big=").Append(big.Count).Append(";plantsInView=").Append(plants.Count);
            int n = 0;
            foreach (Pawn a in big)
                foreach (Pawn b in big)
                {
                    if (a == b || n >= MaxPairs || !view.Contains(a.PositionHeld) || !view.Contains(b.PositionHeld)) continue;
                    float za = StandZ(a), zb = StandZ(b);
                    if (zb - za <= 0f || zb - za > 2.5f || Mathf.Abs(b.PositionHeld.x - a.PositionHeld.x) > 1.5f) continue;
                    Add(sb, "pair", Name(a), Name(b), za, zb, a.Drawer.renderer.SilhouettePos.y, b.Drawer.renderer.SilhouettePos.y + (zb - za >= 0.5f ? Height(b) : 0f),
                        a.Drawer.SeededYOffset, b.Drawer.SeededYOffset);
                    n++;
                }
            n = 0;
            for (int i = 0; i < plants.Count && n < MaxPairs; i++)
            {
                float? ya = SouthernPlantsOverAnimals.PrintedAltitude(plants[i], out float ax0, out float ax1, out float az0, out float az1);
                if (ya == null) continue;
                foreach (Thing other in plants)
                {
                    if (n >= MaxPairs || other.Position.z <= plants[i].Position.z || other.Position.z > az1) continue;
                    float? yb = SouthernPlantsOverAnimals.PrintedAltitude(other, out float bx0, out float bx1, out float bz0, out float bz1);
                    if (yb == null || bx0 >= ax1 || bx1 <= ax0 || bz0 >= az1 || bz1 <= az0) continue;
                    Add(sb, "plants", plants[i].def.defName, other.def.defName, plants[i].Position.z, other.Position.z, ya.Value, yb.Value, 0f, 0f);
                    n++;
                }
            }
            n = 0;
            foreach (Pawn a in big)
                foreach (Thing t in plants)
                {
                    if (n >= MaxPairs || !SouthernPlantsOverAnimals.Meets(t, a, out float yp, out float y, out float z)) continue;
                    float zp = t.Position.z + 0.5f;
                    if (SouthDrawsFrontKernel.PlantCovers(zp, z))
                        Add(sb, "mixed", t.def.defName, Name(a), zp, z, yp, y + Height(a), 0f, 0f);
                    else if (zp > z)
                        Add(sb, "mixed", Name(a), t.def.defName, z, zp, y, yp, 0f, 0f);
                    else
                        continue;
                    n++;
                }
            return sb.ToString();
        }

        private static bool DrawnOnGround(Pawn p, Map map)
        {
            return LargeAnimals.Is(p) && !p.IsHiddenFromPlayer() && (p.flight == null || !p.flight.Flying)
                && (map.fogGrid == null || !map.fogGrid.IsFogged(p.PositionHeld));
        }

        private static float StandZ(Pawn p) => p.Spawned ? p.Drawer.tweener.TweenedPos.z : p.Corpse.DrawPos.z;

        private static readonly FieldInfo DrawRequests = typeof(PawnRenderTree).GetField("drawRequests", BindingFlags.Instance | BindingFlags.NonPublic);

        /// <summary>How far the animal's picture, as last drawn, reaches above its body position.</summary>
        private static float Height(Pawn p)
        {
            var requests = (List<PawnGraphicDrawRequest>)DrawRequests.GetValue(p.Drawer.renderer.renderTree);
            return LargeAnimals.Height(requests, p.Drawer.renderer.SilhouettePos.y);
        }

        private static string Name(Pawn p)
        {
            string state = p.Dead ? " (dead)" : p.GetPosture() == PawnPosture.Standing ? "" : " (lying)";
            return p.def.defName + state;
        }

        private static void Add(StringBuilder sb, string kind, string south, string north, float zS, float zN, float yS, float yN, float sS, float sN)
        {
            CultureInfo inv = CultureInfo.InvariantCulture;
            sb.Append(';').Append(kind).Append('=').Append(south).Append('|').Append(north).Append('|')
              .Append(zS.ToString("F3", inv)).Append('|').Append(zN.ToString("F3", inv)).Append('|')
              .Append(yS.ToString("F5", inv)).Append('|').Append(yN.ToString("F5", inv)).Append('|')
              .Append(sS.ToString("F5", inv)).Append('|').Append(sN.ToString("F5", inv));
        }
    }
}
