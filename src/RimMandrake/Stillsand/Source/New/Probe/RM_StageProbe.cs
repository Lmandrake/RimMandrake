using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimWorld;
using Verse;
using Verse.AI;

namespace RimMandrake.Stillsand
{
    /// <summary>Test and walk staging aids (each takes one string). They change the game; they are not used by play.</summary>
    public static class RM_StageProbe
    {
        private static Thing Find_(string id)
        {
            Map map = Find.CurrentMap;
            return map.listerThings.AllThings.FirstOrDefault(t => t.ThingID == id)
                ?? map.mapPawns.AllPawnsSpawned.FirstOrDefault(p => p.LabelShort == id || (p.Name != null && p.Name.ToStringShort == id));
        }

        /// <summary>"pawnId,thingId": the pawn eats or drinks the thing now (forced Ingest job).</summary>
        public static string Ingest(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn; Thing t = Find_(a[1].Trim());
                if (p == null || t == null) return "not found";
                t.SetForbidden(false, false);
                Job j = JobMaker.MakeJob(JobDefOf.Ingest, t); j.count = 1;
                bool ok = p.jobs.TryTakeOrderedJob(j, JobTag.Misc);
                return "ok=" + ok + " job=" + p.CurJobDef?.defName;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"thingId,x,z": move a spawned thing or pawn to the cell.</summary>
        public static string Move(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Thing t = Find_(a[0].Trim());
                if (t == null) return "not found";
                IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2]));
                Map map = t.Map; Rot4 r = t.Rotation;
                if (t is Pawn p) { p.pather?.StopDead(); p.jobs?.StopAll(); }
                t.DeSpawn(); GenSpawn.Spawn(t, c, map, r);
                return t.ThingID + " at " + t.Position;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId" lists hediffs; "pawnId,HediffDef,severity" sets one (severity 0 removes it).</summary>
        public static string Hediff(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                if (a.Length >= 3)
                {
                    HediffDef d = DefDatabase<HediffDef>.GetNamed(a[1].Trim());
                    float s = float.Parse(a[2]);
                    Hediff h = p.health.hediffSet.GetFirstHediffOfDef(d);
                    if (s <= 0f) { if (h != null) p.health.RemoveHediff(h); }
                    else { if (h == null) h = p.health.AddHediff(d); h.Severity = s; }
                }
                StringBuilder sb = new StringBuilder(p.ThingID + " dead=" + p.Dead + " downed=" + p.Downed + " ambient=" + p.AmbientTemperature.ToString("0.0")
                    + " comfy=" + p.ComfortableTemperatureRange() + " :");
                foreach (Hediff h in p.health.hediffSet.hediffs) sb.Append(" ").Append(h.def.defName).Append("=").Append(h.Severity.ToString("0.00"));
                return sb.ToString();
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>How often the deep-sand-is-not-water rule answered 0 (bar 18).</summary>
        public static string SandWater(string _)
        {
            return "sandNotWaterHits=" + RM_StillsandScopePatches.sandNotWaterHits + " seekShadeJobs=" + RM_StillsandScopePatches.seekShadeJobs + " " + RM_StillsandShadeSeek.Counters() + " armed=" + RM_StillsandScopePatches.Armed;
        }

        /// <summary>"pawnId,ApparelDef": the pawn wears a new one (default stuff).</summary>
        public static string Wear(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null || p.apparel == null) return "not found";
                ThingDef d = DefDatabase<ThingDef>.GetNamed(a[1].Trim());
                Apparel ap = (Apparel)ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                p.apparel.Wear(ap, false);
                return p.ThingID + " wears " + ap.ThingID;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,w,h[,roof]": a hollow block of steel walls, roofed if asked: a stand-in for a landed hull.</summary>
        public static string Block(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Map map = Find.CurrentMap;
                CellRect r = new CellRect(int.Parse(a[0]), int.Parse(a[1]), int.Parse(a[2]), int.Parse(a[3]));
                int n = 0;
                foreach (IntVec3 c in r.EdgeCells)
                {
                    if (!c.InBounds(map) || c.GetEdifice(map) != null) continue;
                    GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel), c, map); n++;
                }
                if (a.Length > 4)
                    foreach (IntVec3 c in r) if (c.InBounds(map)) map.roofGrid.SetRoof(c, RoofDefOf.RoofConstructed);
                return "walls=" + n + " rect=" + r;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"defName,x,z[,count][,player]": place an item or building (owned by the colony with ",player").</summary>
        public static string Spawn(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                ThingDef d = DefDatabase<ThingDef>.GetNamed(a[0].Trim());
                IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2]));
                Thing t = ThingMaker.MakeThing(d, d.MadeFromStuff ? GenStuff.DefaultStuffFor(d) : null);
                bool player = a.Length > 3 && a[a.Length - 1].Trim() == "player";
                if (a.Length > 3 && !(player && a.Length == 4)) t.stackCount = int.Parse(a[3]);
                if (player && t.def.CanHaveFaction) t.SetFaction(Faction.OfPlayer);
                Thing res = GenSpawn.Spawn(t, c, Find.CurrentMap);
                return res.ThingID + " at " + res.Position;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"defName[,x,z,r]": ThingIDs and cells of things of that def (near the cell if given).</summary>
        public static string List(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Map map = Find.CurrentMap;
                string want = a[0].Trim().Trim('*');
                bool wild = a[0].Contains("*");
                var q = map.listerThings.AllThings.Where(t => wild ? t.def.defName.Contains(want) : t.def.defName == want);
                if (a.Length >= 4)
                {
                    IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2])); float r = float.Parse(a[3]);
                    q = q.Where(t => t.Position.DistanceTo(c) <= r);
                }
                return string.Join("; ", q.Take(60).Select(t => t.ThingID + "@" + t.Position.x + "," + t.Position.z + (t.stackCount > 1 ? "x" + t.stackCount : "")));
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"thingId": deconstruct it as a builder would (DestroyMode.Deconstruct); lists what lies around after.</summary>
        public static string Deconstruct(string arg)
        {
            try
            {
                Thing t = Find_(arg.Trim());
                if (t == null) return "not found";
                Map map = t.Map; IntVec3 c = t.Position; CellRect r = t.OccupiedRect().ExpandedBy(2);
                var before = new System.Collections.Generic.HashSet<int>(map.listerThings.AllThings.Select(x => x.thingIDNumber));
                t.Destroy(DestroyMode.Deconstruct);
                var now = map.listerThings.AllThings.Where(x => !before.Contains(x.thingIDNumber)).ToList();
                return "destroyed=" + t.Destroyed + " new: " + string.Join("; ", now.Select(x => x.def.defName + "x" + x.stackCount + "@" + x.Position.x + "," + x.Position.z));
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,r": every thing within r of the cell, as def x count @ cell (pawns and filth included).</summary>
        public static string Near(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                IntVec3 c = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1])); float r = float.Parse(a[2]);
                Map map = Find.CurrentMap;
                return string.Join("; ", map.listerThings.AllThings.Where(t => t.Position.DistanceTo(c) <= r).Take(1200)
                    .Select(t => t.ThingID + (t.stackCount > 1 ? "x" + t.stackCount : "") + "@" + t.Position.x + "," + t.Position.z));
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,w,h,before,after,half": a straight open walk for a big animal. The anchor (searched outward from the rect's
        /// centre) and one of the four directions, so that every cell from `before` cells behind it to `after` cells beyond it, `half`
        /// cells to each side, is open unroofed seen ground without building, water edge or item. -> "x,z,dx,dz" or "none".</summary>
        public static string Corridor(string arg)
        {
            try
            {
                int[] n = arg.Split(',').Select(v => int.Parse(v.Trim())).ToArray();
                Map map = Find.CurrentMap;
                IntVec3 mid = new IntVec3(n[0] + n[2] / 2, 0, n[1] + n[3] / 2);
                foreach (IntVec3 c in new CellRect(n[0], n[1], n[2], n[3]).Cells.OrderBy(c => c.DistanceToSquared(mid)))
                {
                    foreach (IntVec3 d in new[] { IntVec3.East, IntVec3.West, IntVec3.North, IntVec3.South })
                    {
                        IntVec3 side = new IntVec3(d.z, 0, d.x);
                        bool ok = true;
                        for (int a = -n[4]; ok && a <= n[5]; a++)
                            for (int b = -n[6]; ok && b <= n[6]; b++)
                            {
                                IntVec3 x = c + d * a + side * b;
                                if (!x.InBounds(map) || x.DistanceToEdge(map) < 6 || !x.Standable(map) || x.Roofed(map) || x.Fogged(map)
                                    || x.GetEdifice(map) != null || x.GetFirstPawn(map) != null) ok = false;
                            }
                        if (ok) return c.x + "," + c.z + "," + d.x + "," + d.z;
                    }
                }
                return "none";
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"Mine,x,z" or "Deconstruct,thingId": the player's own order, as the Orders menu gives it.</summary>
        public static string Designate(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Map map = Find.CurrentMap;
                if (a[0].Trim() == "Mine")
                {
                    IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2]));
                    if (c.GetFirstMineable(map) == null) return "nothing to mine at " + c;
                    if (map.designationManager.DesignationAt(c, DesignationDefOf.Mine) == null)
                        map.designationManager.AddDesignation(new Designation(c, DesignationDefOf.Mine));
                    return "marked to mine " + c;
                }
                Thing t = Find_(a[1].Trim());
                if (t == null) return "not found";
                if (map.designationManager.DesignationOn(t, DesignationDefOf.Deconstruct) == null)
                    map.designationManager.AddDesignation(new Designation(t, DesignationDefOf.Deconstruct));
                return "marked to deconstruct " + t.ThingID;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId": the pawn dies where it stands; answers with its corpse's id. "pawnId,cut": a bleeding cut instead.</summary>
        public static string Kill(string arg)
        {
            string[] a = (arg ?? "").Split(',');
            Pawn p = Find_(a[0].Trim()) as Pawn;
            if (p == null) return "not found";
            if (a.Length > 1)
            {
                p.TakeDamage(new DamageInfo(DamageDefOf.Cut, 12f, 0f, -1f, null, null));
                return "cut " + p.ThingID + " bleed=" + p.health.hediffSet.BleedRateTotal.ToString("0.00");
            }
            p.Kill(null, null);
            return p.Corpse == null ? "killed, no corpse" : "corpse " + p.Corpse.ThingID + " at " + p.Corpse.Position;
        }

        /// <summary>"thingId": take it off the map, leaving nothing.</summary>
        public static string Remove(string arg)
        {
            Thing t = Find_(arg.Trim());
            if (t == null) return "not found";
            t.Destroy(DestroyMode.Vanish);
            return "removed " + arg;
        }

        /// <summary>"pawnId,x,z,r,laps[,through]": walks laps round the cell at r cells (queued moves), stopping a moment at each quarter.</summary>
        public static string Lap(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2])); float r = float.Parse(a[3]); int n = 0;
                float start = (p.Position - c).ToVector3().AngleFlat();
                p.jobs.ClearQueuedJobs();
                for (int i = 0; i < 12 * int.Parse(a[4]); i++)
                {
                    IntVec3 g = (c.ToVector3Shifted() + UnityEngine.Quaternion.AngleAxis(start + 30f * i, UnityEngine.Vector3.up) * UnityEngine.Vector3.forward * r).ToIntVec3();
                    if (!g.InBounds(p.Map) || !p.CanReach(g, PathEndMode.OnCell, Danger.Deadly)) continue;
                    Job j = JobMaker.MakeJob(JobDefOf.Goto, g); j.locomotionUrgency = LocomotionUrgency.Walk; j.playerForced = true;
                    p.jobs.jobQueue.EnqueueLast(j); n++;
                    if (i % 3 != 0) continue;
                    Job w = JobMaker.MakeJob(JobDefOf.Wait, 120); w.playerForced = true;
                    p.jobs.jobQueue.EnqueueLast(w);
                }
                if (a.Length > 5 && a[5].Trim() == "through")
                {
                    // 0.3.1: across the field over its glass: onto the nearest nubs, and to and fro between two until one breaks
                    ThingDef nubDef = DefDatabase<ThingDef>.GetNamedSilentFail("RM_LightPipeNub");
                    List<IntVec3> nubs = new List<IntVec3>();
                    if (nubDef != null)
                    {
                        foreach (Thing t in p.Map.listerThings.ThingsOfDef(nubDef))
                        {
                            if (t.Position.InHorDistOf(c, r) && p.CanReach(t.Position, PathEndMode.OnCell, Danger.Deadly)) nubs.Add(t.Position);
                        }
                    }
                    IntVec3 from = p.Position;
                    nubs.Sort((x, y) => x.DistanceToSquared(from).CompareTo(y.DistanceToSquared(from)));
                    List<IntVec3> route = new List<IntVec3>();
                    if (nubs.Count >= 2) route.AddRange(new[] { nubs[0], nubs[1], nubs[0], nubs[1], nubs[0] });
                    else if (nubs.Count == 1) route.AddRange(new[] { nubs[0], c, nubs[0], c, nubs[0] });
                    for (int k = 2; k < nubs.Count && k < 5; k++) route.Add(nubs[k]);
                    route.Add(c);
                    foreach (IntVec3 g in route)
                    {
                        Job j = JobMaker.MakeJob(JobDefOf.Goto, g); j.locomotionUrgency = LocomotionUrgency.Walk; j.playerForced = true;
                        p.jobs.jobQueue.EnqueueLast(j); n++;
                    }
                }
                p.jobs.EndCurrentJob(JobCondition.InterruptForced);
                return p.ThingID + " walks " + n + " legs, job=" + p.CurJobDef?.defName;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"thingId": where it is, or gone. For outcome checks.</summary>
        public static string Where(string arg)
        {
            Thing t = Find_(arg.Trim());
            if (t == null) return "gone";
            Pawn p = t as Pawn;
            return t.ThingID + " at " + t.Position.x + "," + t.Position.z + (p == null ? " hp=" + t.HitPoints
                : " job=" + p.CurJobDef?.defName + " dead=" + p.Dead + " downed=" + p.Downed + " drafted=" + p.Drafted);
        }

        /// <summary>"pawnId,x,z[,Amble|Walk|Jog|Sprint]": a Goto job to the cell (any pawn, wild animals too).</summary>
        public static string Goto(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                IntVec3 c = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2]));
                if (!p.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) return "REFUSED: " + p.ThingID + " cannot reach " + c;
                Job j = JobMaker.MakeJob(JobDefOf.Goto, c);
                j.locomotionUrgency = a.Length > 3 ? (LocomotionUrgency)Enum.Parse(typeof(LocomotionUrgency), a[3].Trim()) : LocomotionUrgency.Walk;
                j.expiryInterval = 60000; j.checkOverrideOnExpire = false;
                p.jobs.StartJob(j, JobCondition.InterruptForced);
                return p.ThingID + " job=" + p.CurJobDef?.defName + " to " + c;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId,thingId,thingId...": mark each to be taken apart and order this pawn to do it now, one after the other. Marked
        /// alone, the work waited for a free hour: a hot worker went off to cool down and the wreck still stood 10,000 ticks later.</summary>
        public static string TakeApart(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found " + a[0];
                p.jobs.ClearQueuedJobs(); int n = 0;
                for (int i = 1; i < a.Length; i++)
                {
                    Thing t = Find_(a[i].Trim());
                    if (t == null) return "not found " + a[i];
                    if (p.Map.designationManager.DesignationOn(t, DesignationDefOf.Deconstruct) == null)
                        p.Map.designationManager.AddDesignation(new Designation(t, DesignationDefOf.Deconstruct));
                    Job j = JobMaker.MakeJob(JobDefOf.Deconstruct, t); j.playerForced = true;
                    if (n++ == 0) p.jobs.StartJob(j, JobCondition.InterruptForced); else p.jobs.jobQueue.EnqueueLast(j);
                }
                return p.ThingID + " job=" + p.CurJobDef?.defName + " things=" + n;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId": every wound, scar and illness gone. A colonist is made at random: one with a scar, a bad back and a bite went
        /// down the moment the clutch scene gave them their heatstroke.</summary>
        public static string Healthy(string arg)
        {
            try
            {
                Pawn p = Find_(arg.Trim()) as Pawn;
                if (p == null) return "not found " + arg;
                p.health.RemoveAllHediffs();
                return p.ThingID + " healthy, hediffs=" + p.health.hediffSet.hediffs.Count + " downed=" + p.Downed;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId,x,z,step": walk to the cell in a straight line, in legs of `step` cells. One long walk goes round deep
        /// sand and drift (the finder prefers firm ground), so a giant sent down a lane never came down it.</summary>
        public static string March(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                IntVec3 to = new IntVec3(int.Parse(a[1]), 0, int.Parse(a[2])), from = p.Position;
                int step = Math.Max(1, int.Parse(a[3])), legs = Math.Max(1, (int)Math.Ceiling(from.DistanceTo(to) / step));
                p.jobs.ClearQueuedJobs();
                for (int k = 1; k <= legs; k++)
                {
                    IntVec3 c = new IntVec3(from.x + (to.x - from.x) * k / legs, 0, from.z + (to.z - from.z) * k / legs);
                    if (!p.CanReach(c, PathEndMode.OnCell, Danger.Deadly)) return "REFUSED: " + p.ThingID + " cannot reach " + c;
                    Job j = JobMaker.MakeJob(JobDefOf.Goto, c);
                    j.locomotionUrgency = LocomotionUrgency.Walk;
                    j.expiryInterval = 60000; j.checkOverrideOnExpire = false;
                    if (k == 1) p.jobs.StartJob(j, JobCondition.InterruptForced);
                    else p.jobs.jobQueue.EnqueueLast(j);
                }
                return p.ThingID + " job=" + p.CurJobDef?.defName + " to " + to + " legs=" + legs;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"TerrainDef,x,z,w,h": lay a terrain rect (a test pad of rock or gravel).</summary>
        public static string Terrain(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                TerrainDef d = DefDatabase<TerrainDef>.GetNamed(a[0].Trim());
                Map map = Find.CurrentMap; int n = 0;
                for (int x = int.Parse(a[1]); x < int.Parse(a[1]) + int.Parse(a[3]); x++)
                    for (int z = int.Parse(a[2]); z < int.Parse(a[2]) + int.Parse(a[4]); z++)
                    {
                        IntVec3 c = new IntVec3(x, 0, z);
                        if (c.InBounds(map)) { map.terrainGrid.SetTerrain(c, d); n++; }
                    }
                return d.defName + " on " + n + " cells";
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId,NeedDef,level": set a need (Food, Rest ...).</summary>
        public static string Need(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                Need n = p.needs?.AllNeeds.FirstOrDefault(x => x.def.defName == a[1].Trim());
                if (n == null) return "no such need";
                if (a.Length > 2) n.CurLevel = float.Parse(a[2]);
                return p.ThingID + " " + n.def.defName + "=" + n.CurLevel.ToString("0.00");
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId[,true|false]": draft or undraft a colonist; reports job and drafted.</summary>
        /// <summary>"id,WorkTypeDef,priority": enable work priorities if needed and set one (walk staging, SR-4).</summary>
        public static string Work(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                WorkTypeDef w = DefDatabase<WorkTypeDef>.GetNamedSilentFail(a[1].Trim());
                if (p?.workSettings == null || w == null) return "not found";
                if (!p.workSettings.EverWork) p.workSettings.EnableAndInitialize();
                if (p.WorkTypeIsDisabled(w)) return p.ThingID + " cannot do " + w.defName;
                p.workSettings.SetPriority(w, int.Parse(a[2].Trim()));
                return p.ThingID + " " + w.defName + "=" + p.workSettings.GetPriority(w);
            }
            catch (Exception e) { return "ERR " + e; }
        }

        public static string Draft(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find_(a[0].Trim()) as Pawn;
                if (p == null) return "not found";
                if (a.Length > 1 && p.drafter != null) p.drafter.Drafted = bool.Parse(a[1].Trim());
                return p.ThingID + " at " + p.Position + " drafted=" + (p.drafter?.Drafted ?? false) + " job=" + p.CurJobDef?.defName + " mental=" + (p.MentalStateDef?.defName ?? "none");
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z,w,h": the first cell (row by row from the rect's centre outward) whose whole radius-r disc is
        /// plain Sand with nothing on it; "x,z,w,h,r". For choosing station anchors.</summary>
        public static string FindSand(string arg)
        {
            try
            {
                int[] n = arg.Split(',').Select(v => int.Parse(v.Trim())).ToArray();
                Map map = Find.CurrentMap; float r = n.Length > 4 ? n[4] : 5;
                IntVec3 centre = new IntVec3(n[0] + n[2] / 2, 0, n[1] + n[3] / 2);
                foreach (IntVec3 c in new CellRect(n[0], n[1], n[2], n[3]).Cells.OrderBy(c => c.DistanceToSquared(centre)))
                {
                    bool ok = true;
                    foreach (IntVec3 x in GenRadial.RadialCellsAround(c, r, true))
                    {
                        if (!x.InBounds(map) || map.terrainGrid.TerrainAt(x).defName != "Sand" || x.GetEdifice(map) != null || x.Roofed(map)
                            || x.GetThingList(map).Any(t => t.def.category == ThingCategory.Item || t.def.category == ThingCategory.Pawn || t.def.category == ThingCategory.Plant)) { ok = false; break; }
                    }
                    if (ok) return c.x + "," + c.z;
                }
                return "none";
            }
            catch (Exception e) { return "ERR " + e; }
        }
    }
}
