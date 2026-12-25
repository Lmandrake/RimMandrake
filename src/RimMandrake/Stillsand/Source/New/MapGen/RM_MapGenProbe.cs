using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>STILLSAND_ONE_ISLAND_1, F: a state read of the current map's generation (bars 1, 9, 10, 12).
    /// Static, string out, for the bridge's static call. Read-only.</summary>
    public static class RM_MapGenProbe
    {
        /// <summary>"pawnId": the cave takes this pawn as its guard (a check of the keeper's rules needs no lucky cave).</summary>
        public static string MakeGuard(string pawnId)
        {
            Map map = Find.CurrentMap;
            Pawn p = map?.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == (pawnId ?? "").Trim());
            RM_MapComponent_PreciousCave cave = map?.GetComponent<RM_MapComponent_PreciousCave>();
            if (p == null || cave == null) return "ERR no such pawn or no cave";
            if (!cave.denGuards.Contains(p)) cave.denGuards.Add(p);
            return p.ThingID + " is a guard of the cave; guards " + cave.denGuards.Count;
        }

        public static string Report()
        {
            Map map = Find.CurrentMap;
            if (map == null)
            {
                return "REFUSED: no current map";
            }
            StringBuilder sb = new StringBuilder();
            int w = map.Size.x;
            int h = map.Size.z;
            sb.Append("map ").Append(w).Append('x').Append(h).Append(" biome=").Append(map.Biome?.defName)
              .Append(" hilliness=").Append(map.TileInfo?.hilliness.ToString() ?? "?").Append('\n');

            // Rock outcrops: connected components (cardinal) of natural rock.
            bool[] rock = new bool[w * h];
            bool edgeRock = false;
            foreach (IntVec3 c in map.AllCells)
            {
                bool r = RM_RockIsland.IsNaturalRock(c.GetEdifice(map));
                rock[c.z * w + c.x] = r;
                if (r && (c.x == 0 || c.z == 0 || c.x == w - 1 || c.z == h - 1))
                {
                    edgeRock = true;
                }
            }
            // A pillar grown inside the grotto is part of the cave, not a second rock on the map.
            RM_MapComponent_PreciousCave grotto = RM_MapComponent_PreciousCave.For(map);
            List<List<int>> comps = Components(rock, w, h).Where(k => k.Count > 12 || grotto == null || grotto.caveCells.NullOrEmpty()
                || !k.All(i => GenAdj.CardinalDirections.Any(d => grotto.caveCells.Contains(new IntVec3(i % w, 0, i / w) + d)))).ToList();
            comps.Sort((a, b) => b.Count.CompareTo(a.Count));
            sb.Append("outcrops=").Append(comps.Count).Append(" cells=[")
              .Append(string.Join(",", comps.Take(12).Select(c => c.Count.ToString()))).Append(comps.Count > 12 ? ",..." : "")
              .Append("] rockTouchesEdge=").Append(edgeRock).Append('\n');
            if (comps.Count > 0)
            {
                List<int> big = comps[0];
                int minX = big.Min(i => i % w), maxX = big.Max(i => i % w), minZ = big.Min(i => i / w), maxZ = big.Max(i => i / w);
                double cx = big.Average(i => (double)(i % w)), cz = big.Average(i => (double)(i / w));
                int edgeGap = Math.Min(Math.Min(minX, minZ), Math.Min(w - 1 - maxX, h - 1 - maxZ));
                sb.Append("island bbox=(").Append(minX).Append(',').Append(minZ).Append(")-(").Append(maxX).Append(',').Append(maxZ)
                  .Append(") size=").Append(maxX - minX + 1).Append('x').Append(maxZ - minZ + 1)
                  .Append(" centre=(").Append(cx.ToString("0")).Append(',').Append(cz.ToString("0")).Append(')')
                  .Append(" fromMapCentre=").Append(Math.Sqrt((cx - w / 2.0) * (cx - w / 2.0) + (cz - h / 2.0) * (cz - h / 2.0)).ToString("0"))
                  .Append(" bearing=").Append(RM_PreciousCaveGeometry.CompassWord(cx - w / 2.0, cz - h / 2.0))
                  .Append(" areaPct=").Append((100.0 * big.Count / (w * h)).ToString("0.00"))
                  .Append(" edgeGap=").Append(edgeGap).Append('\n');
            }

            RM_MapComponent_PreciousCave cave = RM_MapComponent_PreciousCave.For(map);
            if (cave != null)
            {
                sb.Append("letter compass=").Append(cave.compassWord).Append(" sent=").Append(cave.letterSent)
                  .Append(" text=\"").Append(cave.hasOutcrop ? cave.LetterText().Replace("\n", " ") : "").Append("\"\n");
                sb.Append("cave has=").Append(cave.hasCave).Append(" kind=").Append(cave.rowDefName ?? "none")
                  .Append(" cells=").Append(cave.caveCells.Count)
                  .Append(" chamberCentre=").Append(cave.chamberCentreSaved)
                  .Append(" mouth=").Append(cave.mouthCellSaved)
                  .Append(" plug=").Append(cave.plugCell).Append(" plugStanding=")
                  .Append(cave.plugCell.IsValid && cave.plugDef != null && cave.plugCell.InBounds(map) && cave.plugCell.GetFirstThing(map, cave.plugDef) != null)
                  .Append(" sealedAtGen=").Append(cave.caveSealed)
                  .Append(" denHeld=").Append(cave.DenHeld()).Append(" denCleared=").Append(cave.denCleared).Append('\n');
                IntVec3 cc = cave.chamberCentreSaved.IsValid ? cave.chamberCentreSaved : (cave.caveCells.Count > 0 ? cave.caveCells[0] : IntVec3.Invalid);
                if (cc.IsValid && cc.InBounds(map))
                {
                    Room room = cc.GetRoom(map);
                    int dark = cave.caveCells.Count(c => c.InBounds(map) && map.glowGrid.GroundGlowAt(c) < 0.3f);
                    int thick = cave.caveCells.Count(c => c.InBounds(map) && (map.roofGrid.RoofAt(c)?.isThickRoof ?? false));
                    sb.Append("chamber roomTemp=").Append(room != null ? room.Temperature.ToString("0.0") : "?")
                      .Append(" outdoor=").Append(map.mapTemperature.OutdoorTemp.ToString("0.0"))
                      .Append(" usesOutdoorTemp=").Append(room?.UsesOutdoorTemperature.ToString() ?? "?")
                      .Append(" roomCells=").Append(room?.CellCount.ToString() ?? "?")
                      .Append(" thickRoofed=").Append(thick).Append('/').Append(cave.caveCells.Count)
                      .Append(" darkCells=").Append(dark).Append('/').Append(cave.caveCells.Count).Append('\n');
                }
                foreach (Pawn p in cave.denOccupants)
                {
                    if (p == null)
                    {
                        continue;
                    }
                    sb.Append("tenant ").Append(p.kindDef?.defName).Append(" at ").Append(p.Spawned ? p.Position.ToString() : "unspawned")
                      .Append(" dead=").Append(p.Dead).Append(" state=").Append(p.Dead ? "dead" : RM_CaveDormancy.StateOf(p))
                      .Append(" guard=").Append(cave.denGuards.Contains(p))
                      .Append(" inCave=").Append(p.Spawned && cave.caveCells.Contains(p.Position))
                      .Append(" food=").Append(p.needs?.food?.CurLevelPercentage.ToString("0.00") ?? "-").Append('\n');
                }
            }

            List<Thing> skel = map.listerThings.AllThings.Where(t => t is Building_GiantSkeleton || t.def.defName == "RM_GiantSkull").ToList();
            sb.Append("skeletons=").Append(skel.Count(t => t is Building_GiantSkeleton && t.def.defName != "RM_GiantSkull")).Append(": ")
              .Append(string.Join("; ", skel.Select(t => t.def.defName + "@" + t.Position + " d" + t.Position.DistanceTo(map.Center).ToString("0"))))
              .Append('\n');
            List<Thing> wrecks = map.listerThings.AllThings.Where(t => t.def.defName.StartsWith("RM_StillsandWreck")).ToList();
            sb.Append("nubField=").Append(RM_GenStep_NubField.lastCentre).Append(" nubs=").Append(RM_GenStep_NubField.lastNubs).Append(" piinnok=").Append(RM_GenStep_NubField.lastWatchers).Append("\n"); sb.Append("clutches=").Append(string.Join("; ", RM_GenStep_Clutches.last)).Append("\n"); sb.Append("firmLanding=").Append(RM_GenStep_FirmLanding.lastFirmed).Append(" cells\n"); sb.Append("wrecksMoved=").Append(RM_GenStep_WreckTidy.lastMoved).Append(" nearestToLanding=").Append(RM_GenStep_WreckTidy.lastNear.ToString("0")).Append(" wrecks=").Append(wrecks.Count).Append(": ")
              .Append(string.Join("; ", wrecks.Select(t => t.def.defName + "@" + t.Position))).Append('\n');

            RM_MapComponent_LandingTrack track = map.GetComponent<RM_MapComponent_LandingTrack>();
            if (track != null)
            {
                int funnel = track.funnelFilth == null ? 0 : track.funnelCells.Count(c => c.InBounds(map) && c.GetFirstThing(map, track.funnelFilth) != null);
                double nearest = track.cells.Count == 0 ? -1 : track.cells.Min(c => c.DistanceTo(map.Center));
                sb.Append("track covered=").Append(track.coveredNow).Append(" of ").Append(track.cells.Count).Append(" centreOnly=").Append(track.centreOnly).Append('\n');
                sb.Append("track start=").Append(track.start).Append(" end/funnel=").Append(track.end)
                  .Append(" cells=").Append(track.cells.Count).Append(" printed=").Append(track.PrintedCount())
                  .Append(" nearestCentre=").Append(nearest.ToString("0"))
                  .Append(" funnelFilth=").Append(funnel).Append('/').Append(track.funnelCells.Count)
                  .Append(" keeping=").Append(track.Keeping).Append(" keepUntil=").Append(track.keepUntilTick)
                  .Append(" relaid=").Append(track.relaid).Append('\n');
            }

            Dictionary<string, int> terr = new Dictionary<string, int>();
            int roofed = 0;
            foreach (IntVec3 c in map.AllCells)
            {
                string k = c.GetTerrain(map).defName;
                terr[k] = terr.TryGetValue(k, out int n) ? n + 1 : 1;
                if (map.roofGrid.Roofed(c))
                {
                    roofed++;
                }
            }
            sb.Append("terrain ").Append(string.Join(" ", terr.OrderByDescending(kv => kv.Value).Select(kv => kv.Key + "=" + kv.Value)))
              .Append(" | roofedCells=").Append(roofed).Append('\n');
            int chunks = map.listerThings.AllThings.Count(t => t.def.thingCategories != null && t.def.thingCategories.Contains(ThingCategoryDefOf.StoneChunks));
            sb.Append("stoneChunks=").Append(chunks);
            return sb.ToString();
        }

        private static List<List<int>> Components(bool[] grid, int w, int h)
        {
            bool[] seen = new bool[grid.Length];
            List<List<int>> all = new List<List<int>>();
            Queue<int> q = new Queue<int>();
            for (int s = 0; s < grid.Length; s++)
            {
                if (!grid[s] || seen[s])
                {
                    continue;
                }
                List<int> cur = new List<int>();
                seen[s] = true;
                q.Enqueue(s);
                while (q.Count > 0)
                {
                    int i = q.Dequeue();
                    cur.Add(i);
                    int x = i % w, z = i / w;
                    if (x > 0) V(i - 1);
                    if (x < w - 1) V(i + 1);
                    if (z > 0) V(i - w);
                    if (z < h - 1) V(i + w);
                }
                all.Add(cur);
            }
            return all;

            void V(int j)
            {
                if (grid[j] && !seen[j])
                {
                    seen[j] = true;
                    q.Enqueue(j);
                }
            }
        }
    }
}
