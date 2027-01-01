using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using RimWorld;
using Verse;

namespace RimMandrake.Graffiti
{
    /// <summary>0.3.8 live probes (jawa/static_call; one string in, one line out) for review 037: what a remembered insult really holds near
    /// hostility, the memory switch turned off mid-memory, a cross-out order on a mark already crossed out, and the walk's camp (beds and
    /// medicine, so a colonist downed in a fight is rescued). Never called by play.</summary>
    public static class RM_Graffiti038Proof
    {
        private static IntVec3 CellOf(string s)
        {
            string[] a = s.Trim().Split(',');
            return new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
        }

        internal static Faction Named(string name)
        {
            name = (name ?? "").Trim();
            Faction f = Find.FactionManager.AllFactions.FirstOrDefault(x => x.Name == name);
            if (f != null) return f;
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            f = Find.FactionManager.AllFactions.FirstOrDefault(x => comp?.Of(x) != null);
            return f ?? Find.FactionManager.AllFactions.Where(x => !x.IsPlayer && !x.Hidden && !x.defeated && x.def.humanlikeFaction && x.HasGoodwill && !x.def.permanentEnemy
                && !x.HostileTo(Faction.OfPlayer)).OrderBy(x => x.loadID).FirstOrDefault();
        }

        internal static string Line(Faction f)
        {
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            RM_InsultMemory mem = comp.Of(f);
            return "faction " + f.Name + " | base " + Faction.OfPlayer.BaseGoodwillWith(f) + " | goodwill " + Faction.OfPlayer.GoodwillWith(f)
                + " | max " + Find.GoodwillSituationManager.GetMaxGoodwill(f) + " | held " + comp.HeldFor(f) + " | remembered " + (mem != null)
                + " | hostile " + f.HostileTo(Faction.OfPlayer) + " | letters " + comp.lettersSent + " | eases " + comp.easesSent + " | offCharges " + comp.offCharges
                + " | reasons " + Find.GoodwillSituationManager.GetExplanation(f).Replace("\n", "; ")
                + " | letter " + comp.lastLetter + " | ease " + comp.lastEase + " | off " + comp.lastOff;
        }

        /// <summary>"faction|-": the memory as the player meets it. -> HELD faction | base | goodwill | max | held | ... | letter | ease | off</summary>
        public static string Held(string args)
        {
            Faction f = Named(args);
            return f == null ? "REFUSED no faction" : "HELD " + Line(f);
        }

        /// <summary>"faction|-;n": write this faction's base goodwill exactly (both relations, no scaling). -> BASE ...</summary>
        public static string Base(string args)
        {
            string[] a = args.Split(';');
            Faction f = Named(a[0]);
            if (f == null) return "REFUSED no faction";
            int to = int.Parse(a[1].Trim());
            f.RelationWith(Faction.OfPlayer).baseGoodwill = to;
            Faction.OfPlayer.RelationWith(f).baseGoodwill = to;
            Find.GoodwillSituationManager.RecalculateAll(canSendHostilityChangedLetter: false);
            return "BASE " + Line(f);
        }

        /// <summary>" ": the memory's own refresh, now (it runs every 250 ticks in play). -> REFRESHED line</summary>
        public static string Refresh(string args)
        {
            GameComponent_GraffitiMemory.Get.Refresh();
            Faction f = Named(args);
            return f == null ? "REFRESHED" : "REFRESHED " + Line(f);
        }

        /// <summary>"faction": drop this faction's memory record with no charge (staging between cases). -> FORGOT</summary>
        public static string Forget(string args)
        {
            GameComponent_GraffitiMemory comp = GameComponent_GraffitiMemory.Get;
            var list = typeof(GameComponent_GraffitiMemory).GetField("memories", BindingFlags.Instance | BindingFlags.NonPublic).GetValue(comp) as List<RM_InsultMemory>;
            int n = list.Count; list.Clear();
            Find.GoodwillSituationManager.RecalculateAll(canSendHostilityChangedLetter: false);
            return "FORGOT " + n;
        }

        /// <summary>"x,z": what the paint designator says to a "crossed-out tag" order on this cell. -> SAYSCROSS accepted | reason</summary>
        public static string SaysCross(string args)
        {
            IntVec3 c = CellOf(args);
            var des = new Designator_PaintGraffitiMark();
            typeof(Designator_PaintGraffitiMark).GetField("chosenMark", BindingFlags.Instance | BindingFlags.NonPublic).SetValue(des, RMGraffitiDefOf.RM_Graffiti_CrossOut);
            AcceptanceReport rep = des.CanDesignateCell(c);
            Filth_Mark struck = JobDriver_PaintGraffiti.MarkStruckFrom(c, Find.CurrentMap);
            return "SAYSCROSS " + (rep.Accepted ? "accepted" : rep.Reason) + " | strikes " + (struck == null ? "-" : struck.def.defName.Replace("RM_Graffiti_", "") + "@" + struck.Position.x + "," + struck.Position.z
                + " w" + struck.Width.ToString("0.0") + (struck.defaced ? " crossed" : ""));
        }

        /// <summary>"x,z[;beds[;medicine]]": the walk's camp near this cell: wooden beds in a row (one a hospital bed) and medicine beside
        /// them, and everyone who can doctor set to do it, so a colonist downed in a fight is rescued and tended. -> CAMP beds n @cells | medicine n | doctors n</summary>
        public static string Camp(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            IntVec3 at = CellOf(a[0]);
            int want = a.Length > 1 ? int.Parse(a[1]) : 4, med = a.Length > 2 ? int.Parse(a[2]) : 15;
            var placed = new List<string>();
            int made = 0;
            for (int ring = 0; ring < 12 && made < want; ring++)
            {
                for (int dx = -ring * 2; dx <= ring * 2 && made < want; dx += 2)
                {
                    foreach (int dz in ring == 0 ? new[] { 0 } : new[] { -ring * 3, ring * 3 })
                    {
                        if (made >= want) break;
                        IntVec3 c = at + new IntVec3(dx, 0, dz);
                        if (!Clear(c, map) || !Clear(c + IntVec3.North, map) || !Clear(c + IntVec3.South, map)) continue;
                        var bed = (Building_Bed)ThingMaker.MakeThing(ThingDefOf.Bed, ThingDefOf.WoodLog);
                        bed.SetFaction(Faction.OfPlayer);
                        GenSpawn.Spawn(bed, c, map, Rot4.South);
                        if (made == 0) bed.Medical = true;
                        placed.Add(c.x + "," + c.z + (made == 0 ? "(hospital)" : ""));
                        made++;
                    }
                }
            }
            int laid = 0;
            foreach (ThingDef d in new[] { ThingDefOf.MedicineIndustrial, ThingDefOf.MedicineHerbal })
            {
                Thing t = ThingMaker.MakeThing(d);
                t.stackCount = med;
                if (GenPlace.TryPlaceThing(t, at + new IntVec3(0, 0, -2), map, ThingPlaceMode.Near)) { t.SetForbidden(false, false); laid += med; }
            }
            // the debug colony's work priorities are as the quick start left them: often nobody doctors. Everyone who can, does.
            int doctors = 0;
            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
            {
                if (p.workSettings == null || p.WorkTypeIsDisabled(WorkTypeDefOf.Doctor)) continue;
                if (p.workSettings.GetPriority(WorkTypeDefOf.Doctor) == 0) p.workSettings.SetPriority(WorkTypeDefOf.Doctor, 2);
                doctors++;
            }
            map.areaManager.Home[at] = true;
            return "CAMP beds " + made + " @" + string.Join(" ", placed) + " | medicine " + laid + " | doctors " + doctors + " | " + Beds(" ");
        }

        private static bool Clear(IntVec3 c, Map map)
        {
            return c.InBounds(map) && c.Standable(map) && c.GetEdifice(map) == null && c.GetFirstBuilding(map) == null && !c.GetTerrain(map).IsWater;
        }

        /// <summary>" ": the colony's beds, who lies in each, who is downed, medicine on the map. -> BEDS n (m hospital) | in bed ... | downed ... | medicine n</summary>
        public static string Beds(string args)
        {
            Map map = Find.CurrentMap;
            var beds = map.listerBuildings.AllBuildingsColonistOfClass<Building_Bed>().ToList();
            var lying = beds.SelectMany(b => b.CurOccupants.Select(p => p.LabelShort + "@" + b.Position.x + "," + b.Position.z + (b.Medical ? "(hospital)" : ""))).ToList();
            var downed = map.mapPawns.FreeColonistsSpawned.Where(p => p.Downed).Select(p => p.LabelShort + "@" + p.Position.x + "," + p.Position.z
                + (p.InBed() ? " in bed" : " on the ground") + (p.health.HasHediffsNeedingTend() ? " untended" : " tended")).ToList();
            downed = map.mapPawns.FreeColonistsSpawned.Where(p => p.Downed).Select(p => p.LabelShort + "@" + p.Position.x + "," + p.Position.z
                + (p.InBed() ? " in bed" : " on the ground") + (p.health.HasHediffsNeedingTend() ? " untended" : " tended")
                + " [" + string.Join(",", p.health.hediffSet.hediffs.Where(h => h.Visible).GroupBy(h => h.def.label).Select(g => g.Key + (g.Count() > 1 ? "x" + g.Count() : ""))) + "]").ToList();
            var medics = map.mapPawns.FreeColonistsSpawned.Select(p => p.LabelShort + ":" + (p.WorkTypeIsDisabled(WorkTypeDefOf.Doctor) ? "cannot"
                : "doctor " + (p.workSettings?.GetPriority(WorkTypeDefOf.Doctor) ?? -1) + " med " + (p.skills?.GetSkill(SkillDefOf.Medicine)?.Level ?? -1))
                + " job " + (p.CurJobDef?.defName ?? "-")).ToList();
            int med = map.listerThings.ThingsInGroup(ThingRequestGroup.Medicine).Sum(t => t.stackCount);
            return "BEDS " + beds.Count + " (" + beds.Count(b => b.Medical) + " hospital) | in bed " + (lying.Count == 0 ? "-" : string.Join(", ", lying))
                + " | downed " + (downed.Count == 0 ? "-" : string.Join(", ", downed)) + " | medicine " + med
                + " | medics " + string.Join(", ", medics) + " | colonists " + map.mapPawns.FreeColonistsSpawnedCount + " | dead " + Find.Archive.ArchivablesListForReading.Count(x => x.ArchivedLabel != null && x.ArchivedLabel.StartsWith("Death"));
        }

        /// <summary>"z0;z1[;depth]": wall off the west map edge between z0 and z1 (a pocket `depth` cells deep that cannot walk to the
        /// colony), as a cut-off valley would be. -> POCKET walls n | edge cells inside n | reach inside B | reach outside B</summary>
        public static string Pocket(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            int z0 = int.Parse(a[0]), z1 = int.Parse(a[1]), depth = a.Length > 2 ? int.Parse(a[2]) : 3;
            var line = new List<IntVec3>();
            for (int z = z0; z <= z1; z++) line.Add(new IntVec3(depth, 0, z));
            for (int x = 0; x < depth; x++) { line.Add(new IntVec3(x, 0, z0)); line.Add(new IntVec3(x, 0, z1)); }
            int n = 0;
            foreach (IntVec3 c in line)
            {
                foreach (Thing t in c.GetThingList(map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy();
                if (!c.GetTerrain(map).affordances.Contains(TerrainAffordanceDefOf.Heavy)) map.terrainGrid.SetTerrain(c, TerrainDefOf.Soil);
                GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.BlocksGranite), c, map);
                n++;
            }
            // clear the pocket itself so its edge cells are walkable ground
            int inside = 0;
            for (int z = z0 + 1; z < z1; z++)
                for (int x = 0; x < depth; x++)
                {
                    IntVec3 c = new IntVec3(x, 0, z);
                    foreach (Thing t in c.GetThingList(map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy();
                    if (!c.Walkable(map)) map.terrainGrid.SetTerrain(c, TerrainDefOf.Soil);
                    if (x == 0 && c.Walkable(map)) inside++;
                }
            map.regionAndRoomUpdater.TryRebuildDirtyRegionsAndRooms();
            return "POCKET walls " + n + " | edge cells inside " + inside + " | reach inside " + map.reachability.CanReachColony(new IntVec3(0, 0, (z0 + z1) / 2))
                + " | reach outside " + map.reachability.CanReachColony(new IntVec3(0, 0, z1 + 3));
        }

        /// <summary>"x,z": the edge cell a raid drawn by the lure on this cell would arrive by. -> EDGE x,z | asks n | dist n</summary>
        public static string Edge(string args)
        {
            Map map = Find.CurrentMap;
            IntVec3 c = CellOf(args);
            Filth_Mark lure = c.GetThingList(map).OfType<Filth_Mark>().FirstOrDefault(m => RaiderLure.IsLure(m));
            if (lure == null) return "REFUSED no lure at " + c;
            IntVec3 e = RaiderLure.EdgeCellFor(lure, map);
            return "EDGE " + (e.IsValid ? e.x + "," + e.z : "none") + " | asks " + RaiderLure.EdgeAsks + " | dist " + (e.IsValid ? (int)(e - c).LengthHorizontal : -1);
        }

        /// <summary>"name[;x,z]": this colonist goes down as in a brawl (bruises until downed); with a cell, first moved to the nearest clear
        /// standable cell to it (a blind teleport can land in rock: no region there, and the game's own rest job then throws).
        /// -> DOWN name downed B @x,z</summary>
        public static string Down(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Pawn p = map.mapPawns.FreeColonistsSpawned.FirstOrDefault(x => x.LabelShort == a[0].Trim());
            if (p == null) return "REFUSED no colonist " + args;
            if (a.Length > 1)
            {
                IntVec3 want = CellOf(a[1]);
                if (!CellFinder.TryFindRandomCellNear(want, map, 4, c => Clear(c, map) && c.GetRegion(map) != null && map.reachability.CanReachColony(c), out IntVec3 to)) return "REFUSED no clear cell near " + want;
                p.Position = to;
                p.Notify_Teleported();
            }
            HealthUtility.DamageUntilDowned(p, allowBleedingWounds: true);
            return "DOWN " + p.LabelShort + " downed " + p.Downed + " @" + p.Position.x + "," + p.Position.z;
        }
    }
}
