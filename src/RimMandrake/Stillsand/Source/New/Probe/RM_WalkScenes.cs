using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Text;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    // ════════════════════════════════════════════════════════════════════
    // Walk staging only (review_001 ST-7): one walk save holds many live scenes, and every scene started at the
    // first unpause, so the owner found bodies before he reached a sign. A held scene keeps its actors OFF the map
    // (despawned, saved here) until the camera comes within `radius` of the scene's centre; then they are spawned
    // where they stood and the scene's actions run (probe calls, e.g. "RM_SwimProbe.Order:hunterId,preyId").
    // review_002 SR-1: the colonists who wait at a scene are held off the map too (before, they stood drafted in the
    // sun: the game undrafts anyone after 10,000 ticks, and hunger and thirst ran). When their scene is released they
    // are spawned where they stood, drafted, and for KeepTicks after that they are kept drafted and fed, watered and
    // rested (the sun is NOT held off them then: that is what the scenes show).
    // Nothing in play uses this: only the staging script (tools/stage_walk.py) calls RM_WalkProbe.Hold.
    // ════════════════════════════════════════════════════════════════════
    public class RM_WalkScene : IExposable
    {
        public string name;
        public IntVec3 centre;
        public float radius = 22f;
        public List<Pawn> held = new List<Pawn>();
        public List<IntVec3> heldAt = new List<IntVec3>();
        public List<string> actions = new List<string>();
        /// <summary>Colonists who wait at the scene: off the map with the rest until it is released, then drafted for KeepTicks (unless the scene is free) and their needs kept.</summary>
        public List<Pawn> keepCool = new List<Pawn>();
        /// <summary>Its colonists are here to work (dig, salvage): never drafted, only fed and kept from collapse (review_003 ST-7:
        /// drafting them again every 250 ticks stopped the dig).</summary>
        public bool free;
        public bool released;
        public int releasedTick = -1;
        public string log = "";
        /// <summary>review_004 SR4-1: the scene's station number in the walk plan (0 = none). A numbered scene is released only once
        /// every scene of a lower number is released, or when the camera stands on its own sign (within SignRadius): the camera
        /// passing through a later scene's ring on its way between two earlier signs no longer starts it.</summary>
        public int order;

        public void ExposeData()
        {
            Scribe_Values.Look(ref name, "name");
            Scribe_Values.Look(ref centre, "centre");
            Scribe_Values.Look(ref radius, "radius", 22f);
            Scribe_Collections.Look(ref held, "held", LookMode.Deep);
            Scribe_Collections.Look(ref heldAt, "heldAt", LookMode.Value);
            Scribe_Collections.Look(ref actions, "actions", LookMode.Value);
            Scribe_Collections.Look(ref keepCool, "keepCool", LookMode.Reference);
            Scribe_Values.Look(ref free, "free");
            Scribe_Values.Look(ref released, "released");
            Scribe_Values.Look(ref releasedTick, "releasedTick", -1);
            Scribe_Values.Look(ref log, "log", "");
            Scribe_Values.Look(ref order, "order", 0);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                held = held ?? new List<Pawn>();
                heldAt = heldAt ?? new List<IntVec3>();
                actions = actions ?? new List<string>();
                keepCool = keepCool ?? new List<Pawn>();
                keepCool.RemoveAll(p => p == null);
            }
        }
    }

    public class RM_MapComponent_WalkScenes : MapComponent
    {
        public List<RM_WalkScene> scenes = new List<RM_WalkScene>();
        /// <summary>review_004 SR4-1: discs kept free of drifted sand (a clutch the owner must click on): centre x and z, the radius in y.</summary>
        public List<IntVec3> keepBare = new List<IntVec3>();

        public RM_MapComponent_WalkScenes(Map map) : base(map) { }

        public override void ExposeData()
        {
            Scribe_Collections.Look(ref scenes, "rmWalkScenes", LookMode.Deep);
            Scribe_Collections.Look(ref keepBare, "rmWalkKeepBare", LookMode.Value);
            Scribe_Collections.Look(ref caveGuards, "rmWalkCaveGuards", LookMode.Value);
            if (caveGuards == null) caveGuards = new List<int>();
            if (scenes == null) scenes = new List<RM_WalkScene>();
            if (keepBare == null) keepBare = new List<IntVec3>();
        }

        /// <summary>A camera this close to a scene's own centre releases it whatever the order (he went straight to that sign).</summary>
        public const float SignRadius = 3.5f;

        /// <summary>True when every numbered scene of a lower number than s is already released.</summary>
        public bool EarlierDone(RM_WalkScene s)
        {
            if (s.order <= 0) return true;
            for (int i = 0; i < scenes.Count; i++)
            {
                RM_WalkScene o = scenes[i];
                if (o.order > 0 && o.order < s.order && !o.released) return false;
            }
            return true;
        }

        /// <summary>Lays the drift off every kept-bare disc (y = the radius). Returns the cells cleared.</summary>
        public int ClearBare()
        {
            SandGrid grid = map.sandGrid;
            if (grid == null) return 0;
            int n = 0;
            foreach (IntVec3 d in keepBare)
            {
                IntVec3 c0 = new IntVec3(d.x, 0, d.z);
                foreach (IntVec3 c in GenRadial.RadialCellsAround(c0, Mathf.Max(1, d.y), true))
                {
                    if (c.InBounds(map) && grid.GetDepth(c) > 0f) { grid.SetDepth(c, 0f); n++; }
                }
            }
            return n;
        }

        /// <summary>How long after its release a scene's colonists are kept drafted and their needs full (a third of a day).</summary>
        public const int KeepTicks = 20000;
        public static int redrafts;

        public override void MapComponentTick()
        {
            int now = Find.TickManager.TicksGame;
            if (now % 250 == 0 && keepBare.Count > 0) ClearBare();
            if (scenes.Count == 0 || now % 250 != 0) return;
            // Nobody of the walk falls to the heat while the owner is elsewhere on the map: heatstroke is held under the
            // collapse (0.62) for every colonist on a walk map, for as long as the map is a walk map. The shade station shows
            // its climb up to there.
            foreach (Pawn p in map.mapPawns.FreeColonistsSpawned)
            {
                Hediff h = p.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
                if (h != null && h.Severity > HeatCap) h.Severity = HeatCap;
            }
            LeashCaveGuards();
            foreach (RM_WalkScene s in scenes)
            {
                if (!s.released) continue;
                foreach (Pawn p in s.keepCool)
                {
                    Keep(p, !s.free && now - s.releasedTick <= KeepTicks);
                    // people at work leave it for the shade at 0.15 (RM_StillsandShadeSeek): held under that while they show their work
                    Hediff h = s.free && now - s.releasedTick <= KeepTicks ? p?.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke) : null;
                    if (h != null && h.Severity > 0.1f) h.Severity = 0.1f;
                }
            }
        }
        public const float HeatCap = 0.55f;

        /// <summary>review_005 SR5-4: on a walk map the cave's woken guard rages in its cave and at its mouth only. A guard that
        /// stands under the open sky more than GuardLeash cells from the cave station comes out of its rage there: it hunted
        /// over the whole map and killed the people of later stations. Play is untouched (a map with no walk scene).</summary>
        public List<int> caveGuards = new List<int>();
        public const float GuardLeash = 12f, GuardNear = 40f;
        public static int guardsCalmed;

        private void LeashCaveGuards()
        {
            RM_WalkScene cave = null;
            for (int i = 0; i < scenes.Count; i++) if (scenes[i].name == "cave") { cave = scenes[i]; break; }
            if (cave == null || !cave.released) return;
            IReadOnlyList<Pawn> all = map.mapPawns.AllPawnsSpawned;
            for (int i = all.Count - 1; i >= 0; i--)
            {
                Pawn p = all[i];
                if (p.RaceProps == null || !p.RaceProps.Animal || p.MentalStateDef != MentalStateDefOf.Manhunter) continue;
                float d = p.Position.DistanceTo(cave.centre);
                if (!caveGuards.Contains(p.thingIDNumber))
                {
                    if (d <= GuardNear && p.Position.Roofed(map)) caveGuards.Add(p.thingIDNumber);
                    continue;
                }
                if (d > GuardLeash && !p.Position.Roofed(map))
                {
                    p.MentalState?.RecoverFromState();
                    p.jobs?.StopAll();
                    guardsCalmed++;
                }
            }
        }

        private static void Keep(Pawn p, bool draft)
        {
            if (p == null || !p.Spawned || p.Dead || p.Downed || p.InMentalState) return;
            if (draft && p.drafter != null && !p.drafter.Drafted) { p.drafter.Drafted = true; redrafts++; }
            if (p.needs == null) return;
            foreach (Need n in p.needs.AllNeeds)
            {
                string d = n.def.defName;
                if ((d == "Food" || d == "Rest" || d == "RM_Thirst" || d == "Joy") && n.CurLevelPercentage < 0.7f) n.CurLevelPercentage = 0.9f;
            }
        }

        public override void MapComponentUpdate()
        {
            if (scenes.Count == 0 || Find.CurrentMap != map) return;
            IntVec3 cam = Find.CameraDriver.MapPosition;
            for (int i = 0; i < scenes.Count; i++)
            {
                RM_WalkScene s = scenes[i];
                if (s.released) continue;
                if (!cam.InBounds(map)) continue;
                float d = cam.DistanceTo(s.centre);
                if (d <= SignRadius || (d <= s.radius && EarlierDone(s))) Release(s);
            }
        }

        public void Release(RM_WalkScene s)
        {
            if (s.released) return;
            s.released = true;
            s.releasedTick = Find.TickManager.TicksGame;
            StringBuilder sb = new StringBuilder();
            for (int i = 0; i < s.held.Count; i++)
            {
                Pawn p = s.held[i];
                if (p == null || p.Spawned || p.Destroyed) continue;
                IntVec3 c = i < s.heldAt.Count ? s.heldAt[i] : s.centre;
                try { GenSpawn.Spawn(p, c, map); sb.Append("spawned ").Append(p.ThingID).Append(' '); }
                catch (Exception e) { sb.Append("spawnERR ").Append(p.ThingID).Append(' ').Append(e.Message).Append(' '); }
            }
            s.held.Clear();
            s.keepCool.RemoveAll(p => p == null || !p.Spawned);   // one that could not be spawned is saved nowhere: drop the reference
            foreach (Pawn p in s.keepCool)
            {
                if (p == null || !p.Spawned) continue;
                Hediff h = p.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
                if (h != null) p.health.RemoveHediff(h);
                if (s.free && p.drafter != null) p.drafter.Drafted = false;
                Keep(p, !s.free);
            }
            foreach (string a in s.actions)
            {
                sb.Append("| ").Append(a).Append(" -> ").Append(RunAction(a));
            }
            s.log = sb.ToString();
            Log.Message("[Stillsand] walk scene '" + s.name + "' released at tick " + s.releasedTick + ": " + s.log);
            // a scene of several actions is held as several scenes of one station: they go together, after this one has put
            // its actors on the map (before that, the order to hunt found "no spawned pawn" and the drum scene never happened)
            foreach (RM_WalkScene twin in scenes)
            {
                if (!twin.released && twin != s && twin.order == s.order && s.order > 0 && twin.centre == s.centre) Release(twin);
            }
        }

        /// <summary>"Type.Method:arg" on a RimMandrake.Stillsand static probe taking one string.</summary>
        public static string RunAction(string a)
        {
            try
            {
                int colon = a.IndexOf(':');
                string head = colon < 0 ? a : a.Substring(0, colon);
                string arg = colon < 0 ? "x" : a.Substring(colon + 1);
                int dot = head.LastIndexOf('.');
                Type t = AccessTools_Type("RimMandrake.Stillsand." + head.Substring(0, dot));
                MethodInfo m = t?.GetMethod(head.Substring(dot + 1), BindingFlags.Public | BindingFlags.Static, null, new[] { typeof(string) }, null);
                if (m == null) return "no method " + head;
                string r = m.Invoke(null, new object[] { arg }) as string ?? "";
                return r.Length > 140 ? r.Substring(0, 140) : r;
            }
            catch (Exception e) { return "ERR " + (e.InnerException ?? e).Message; }
        }

        private static Type AccessTools_Type(string name)
        {
            return typeof(RM_WalkScenes_Probe).Assembly.GetType(name);
        }
    }

    /// <summary>Probe entry points (each takes one string).</summary>
    public static class RM_WalkScenes_Probe { }

    public static class RM_WalkProbe
    {
        private static RM_MapComponent_WalkScenes Comp => Find.CurrentMap?.GetComponent<RM_MapComponent_WalkScenes>();

        /// <summary>"name#x#z#radius#id;id;...#Type.Method:arg|Type.Method:arg#coolId;coolId[#free]": despawn the pawns (they wait here) and
        /// release them, then run the actions, when the camera comes within radius of (x,z). Ids may be empty.</summary>
        public static string Hold(string arg)
        {
            try
            {
                string[] f = arg.Split('#');
                RM_MapComponent_WalkScenes comp = Comp;
                if (comp == null) return "no component";
                RM_WalkScene s = new RM_WalkScene
                {
                    name = f[0],
                    centre = new IntVec3(int.Parse(f[1]), 0, int.Parse(f[2])),
                    radius = float.Parse(f[3], System.Globalization.CultureInfo.InvariantCulture),
                };
                Map map = Find.CurrentMap;
                if (f.Length > 4)
                {
                    foreach (string id in f[4].Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == id.Trim());
                        if (p == null) return "pawn not found " + id;
                        s.heldAt.Add(p.Position);
                        p.jobs?.StopAll();
                        p.DeSpawn(DestroyMode.Vanish);
                        s.held.Add(p);
                    }
                }
                if (f.Length > 5)
                {
                    s.actions.AddRange(f[5].Split(new[] { '|' }, StringSplitOptions.RemoveEmptyEntries));
                }
                if (f.Length > 6)
                {
                    foreach (string id in f[6].Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
                    {
                        Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == id.Trim());
                        if (p == null) continue;
                        s.keepCool.Add(p);
                        s.heldAt.Add(p.Position);
                        p.jobs?.StopAll();
                        p.DeSpawn(DestroyMode.Vanish);
                        s.held.Add(p);
                    }
                }
                s.free = f.Length > 7 && f[7].Trim() == "free";
                // review_004 SR4-1: the landing's own pass (a little after the first colonist is seen) would run at the first
                // unpause, long before he reaches the landing's sign; on a walk map only this held scene starts it.
                if (s.name == "landing") map.GetComponent<RM_MapComponent_LandingScene>()?.MarkDone();
                // a scene staged again under the same name: its waiting actors come back to the map first (never lost)
                foreach (RM_WalkScene old in comp.scenes.Where(x => x.name == s.name && !x.released).ToList()) comp.Release(old);
                comp.scenes.RemoveAll(x => x.name == s.name);
                comp.scenes.Add(s);
                return "held " + s.name + " at " + s.centre + " r=" + s.radius + " pawns=" + s.held.Count + " actions=" + s.actions.Count + " keepCool=" + s.keepCool.Count;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>review_004 SR4-1: "key=n;key=n;...": number the scenes by their station in the walk plan. A scene named key or
        /// key_1, key_2 ... (one per action) takes n. Unnamed scenes keep 0 (released by the camera alone, as before).</summary>
        public static string Order(string arg)
        {
            RM_MapComponent_WalkScenes comp = Comp;
            if (comp == null) return "no component";
            int n = 0;
            foreach (string pair in (arg ?? "").Split(new[] { ';' }, StringSplitOptions.RemoveEmptyEntries))
            {
                string[] kv = pair.Split('=');
                if (kv.Length != 2 || !int.TryParse(kv[1].Trim(), out int order)) return "bad pair " + pair;
                string key = kv[0].Trim();
                foreach (RM_WalkScene s in comp.scenes)
                {
                    if (s.name == key || s.name.StartsWith(key + "_")) { s.order = order; n++; }
                }
            }
            return "ordered " + n + " of " + comp.scenes.Count + ": " + string.Join(" ", comp.scenes.Select(s => s.name + "=" + s.order));
        }

        /// <summary>review_004 SR4-1: "x,z,r": keep the disc free of drifted sand from now on (cleared now and every 250 ticks).</summary>
        public static string KeepBare(string arg)
        {
            try
            {
                RM_MapComponent_WalkScenes comp = Comp;
                if (comp == null) return "no component";
                string[] a = arg.Split(',');
                comp.keepBare.Add(new IntVec3(int.Parse(a[0].Trim()), int.Parse(a[2].Trim()), int.Parse(a[1].Trim())));
                return "kept bare " + comp.keepBare.Count + " discs; cleared " + comp.ClearBare() + " cells";
            }
            catch (Exception e) { return "ERR " + e.Message; }
        }

        /// <summary>"name" (or "all"): release now, as if the camera had come.</summary>
        public static string Release(string arg)
        {
            RM_MapComponent_WalkScenes comp = Comp;
            if (comp == null) return "no component";
            int n = 0;
            foreach (RM_WalkScene s in comp.scenes.ToList())
            {
                if (s.released || (arg != "all" && s.name != arg)) continue;
                comp.Release(s); n++;
            }
            return "released " + n;
        }

        public static string State(string arg)
        {
            RM_MapComponent_WalkScenes comp = Comp;
            if (comp == null) return "no component";
            StringBuilder sb = new StringBuilder();
            sb.Append("tick=").Append(Find.TickManager.TicksGame).Append(" guardsCalmed=").Append(RM_MapComponent_WalkScenes.guardsCalmed).Append(" cam=").Append(Find.CameraDriver.MapPosition).Append(" scenes=").Append(comp.scenes.Count).Append(" redrafts=").Append(RM_MapComponent_WalkScenes.redrafts).Append('\n');
            foreach (RM_WalkScene s in comp.scenes)
            {
                sb.Append(s.name).Append(" at ").Append(s.centre).Append(" r=").Append(s.radius.ToString("0"))
                  .Append(" order=").Append(s.order).Append(" released=").Append(s.released).Append(s.free ? " free" : "").Append(" tick=").Append(s.releasedTick)
                  .Append(" held=").Append(string.Join(";", s.held.Select(p => p.ThingID)))
                  .Append(" colonists=").Append(string.Join(";", s.keepCool.Where(p => p != null).Select(p => p.ThingID + (p.Dead ? ":DEAD" : !p.Spawned ? ":off" : p.Downed ? ":down" : p.Drafted ? ":drafted" : ":loose"))))
                  .Append(" actions=").Append(string.Join("|", s.actions)).Append(" log=").Append(s.log).Append('\n');
            }
            return sb.ToString();
        }
    }
}
