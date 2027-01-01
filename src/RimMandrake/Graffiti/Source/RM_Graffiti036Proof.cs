using HarmonyLib;
using System;
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using RimWorld.Planet;
using Verse;
using Verse.AI.Group;

namespace RimMandrake.Graffiti
{
    /// <summary>0.3.6 live probes (jawa/static_call; one string in, one line out): the arrival decision kept through a save, an order whose
    /// wall has gone, and marks on a gravship's walls through the game's own lift-off and landing calls. Never called by play.</summary>
    public static class RM_Graffiti036Proof
    {
        private static IntVec3 CellOf(string s)
        {
            string[] a = s.Trim().Split(',');
            return new IntVec3(int.Parse(a[0].Trim()), 0, int.Parse(a[1].Trim()));
        }

        private static Faction Enemy(string name)
        {
            var hostile = Find.FactionManager.AllFactions.Where(f => !f.IsPlayer && !f.Hidden && !f.defeated && f.def.humanlikeFaction && f.HostileTo(Faction.OfPlayer)).ToList();
            name = (name ?? "enemy").Trim();
            if (name == "enemy") return hostile.FirstOrDefault();
            if (name == "enemy2") return hostile.Skip(1).FirstOrDefault();
            return Find.FactionManager.AllFactions.FirstOrDefault(f => f.Name == name);
        }

        /// <summary>"faction[;lordId]": the arrival decisions kept, and which of the band's lures its breach would follow now.
        /// -> DECIDED faction id | kept ... | lures id@x,z=breach B ...</summary>
        public static string Decided(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            int lord = a.Length > 1 ? int.Parse(a[1]) : 424242;
            var all = RaiderLure.Standing(map, f);
            return "DECIDED " + f.Name + " id " + f.loadID + " | kept " + RaiderLure.DecidedRead() + " | tick " + Find.TickManager.TicksGame + " | lures "
                + string.Join(" ", all.Select(m => m.thingIDNumber + "@" + m.Position.x + "," + m.Position.z + "=" + RaiderLure.DrawsBreach(m, f, lord)));
        }

        /// <summary>" ": orders withdrawn for a wall gone (this process), and the paint orders standing on the map.
        /// -> FACELESS withdrawn N | orders K | messages ...</summary>
        public static string Faceless(string args)
        {
            Map map = Find.CurrentMap;
            var cells = map.designationManager.SpawnedDesignationsOfDef(RMGraffitiDefOf.RM_PaintGraffitiHere).Select(d => d.target.Cell).ToList();
            return "FACELESS withdrawn " + MapComponent_GraffitiOrders.FacelessWithdrawn + " | orders " + cells.Count + " " + string.Join(" ", cells.Select(c => c.x + "," + c.z + (GraffitiJobUtility.OnFace(c, map) ? "" : "(no face)")));
        }

        /// <summary>"faction;points;ticks[;breach]": a real raid of this band, put on the storyteller's own queue to fire `ticks` from now (edge
        /// walk-in, attacking at once; with "breach", the breaching strategy). It is saved with the game and fires with threats switched off.
        /// -> QUEUED band | fires at tick N (hour H) | queue n</summary>
        public static string QueueRaid(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Faction f = Enemy(a[0]);
            if (f == null) return "REFUSED no hostile faction";
            IncidentParms parms = StorytellerUtility.DefaultParmsNow(IncidentCategoryDefOf.ThreatBig, map);
            parms.faction = f;
            parms.forced = true;
            parms.points = float.Parse(a[1], System.Globalization.CultureInfo.InvariantCulture);
            parms.raidArrivalMode = PawnsArrivalModeDefOf.EdgeWalkIn;
            bool breach = a.Length > 3 && a[3].Trim() == "breach";
            parms.raidStrategy = breach ? DefDatabase<RaidStrategyDef>.GetNamed("ImmediateAttackBreaching") : RaidStrategyDefOf.ImmediateAttack;
            int fire = Find.TickManager.TicksGame + int.Parse(a[2]);
            Find.Storyteller.incidentQueue.Add(IncidentDefOf.RaidEnemy, fire, parms);
            int hour = GenDate.HourOfDay(Find.TickManager.TicksAbs + int.Parse(a[2]), Find.WorldGrid.LongLatOf(map.Tile).x);
            return "QUEUED " + f.Name + " | points " + parms.points + " | " + parms.raidStrategy.defName + " | fires at tick " + fire + " (hour " + hour + ") | queue " + Find.Storyteller.incidentQueue.Count
                + " | hour now " + GenLocalDate.HourOfDay(map);
        }

        /// <summary>"faction": the band's raiders on the map, where they stand and what their lord is doing; and the lure the last arrival
        /// made for. -> BAND n | centre x,z | toil | breach target x,z | last draw</summary>
        public static string Band(string args)
        {
            Map map = Find.CurrentMap;
            Faction f = Enemy(args);
            if (f == null) return "REFUSED no hostile faction";
            var ps = map.mapPawns.AllPawnsSpawned.Where(p => p.Faction == f).ToList();
            Lord lord = ps.Select(p => p.GetLord()).FirstOrDefault(l => l != null);
            string centre = ps.Count > 0 ? ((int)ps.Average(p => p.Position.x)) + "," + ((int)ps.Average(p => p.Position.z)) : "-";
            string breachAt = "-";
            if (lord?.LordJob is LordJob_AssaultColony)
            {
                var data = lord.CurLordToil?.data as LordToilData_AssaultColonyBreaching;
                if (data != null) breachAt = data.currentTarget != null ? data.currentTarget.Position.x + "," + data.currentTarget.Position.z : "none yet";
            }
            return "BAND " + f.Name + " " + ps.Count + " | downed " + ps.Count(p => p.Downed) + " | centre " + centre + " | toil " + (lord?.CurLordToil?.GetType().Name ?? "-")
                + " | breach target " + breachAt + " | last draw " + (RaiderLure.LastDraw ?? "-") + " | drawn lure " + (RaiderLure.LastDrawnLure != null ? RaiderLure.LastDrawnLure.Position.x + "," + RaiderLure.LastDrawnLure.Position.z : "-");
        }

        /// <summary>"x,z,len": the walls on that row are taken down (deconstructed, as the player's order ends). -> UNWALL n</summary>
        public static string Unwall(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(',');
            int x = int.Parse(a[0]), z = int.Parse(a[1]), len = int.Parse(a[2]), n = 0;
            for (int i = 0; i < len; i++)
                foreach (Thing t in new IntVec3(x + i, 0, z).GetThingList(map).Where(t => GraffitiJobUtility.IsPaintableWall(t.def)).ToList()) { t.Destroy(DestroyMode.Deconstruct); n++; }
            return "UNWALL " + n;
        }

        /// <summary>"painter;subject;x,z[;Def]": the painter's mockery (or Def) about the subject at that floor cell, by the brush's own call;
        /// names, or "#i" for the i-th free colonist by id. -> MOCK def about subject by painter | story</summary>
        public static string Mock(string args)
        {
            Map map = Find.CurrentMap;
            string[] a = args.Split(';');
            Pawn painter = Hand(a[0]), subject = Hand(a[1]);
            if (painter == null || subject == null) return "REFUSED want painter;subject;x,z";
            ThingDef def = a.Length > 3 ? DefDatabase<ThingDef>.GetNamed(a[3].Trim()) : RMGraffitiDefOf.RM_Graffiti_Mockery;
            Filth_Mark m = Filth_Mark.MakeMark(CellOf(a[2]), map, def, painter, subject, null);
            return m == null ? "MOCK none" : "MOCK " + m.def.defName + " | " + m.StoryLines() + " | painter " + painter.LabelShort + " subject " + subject.LabelShort;
        }

        private static Pawn Hand(string name)
        {
            name = (name ?? "").Trim();
            Map map = Find.CurrentMap;
            if (name.StartsWith("#")) return map.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).Skip(int.Parse(name.Substring(1))).FirstOrDefault();
            return map.mapPawns.AllPawnsSpawned.FirstOrDefault(p => p.LabelShort == name);
        }

        /// <summary>" ": the free colonists by id: "#i name (traits) Artistic n drafted B at x,z". -> HANDS ...</summary>
        public static string Hands(string args)
        {
            Map map = Find.CurrentMap;
            int i = 0;
            return "HANDS " + string.Join(" | ", map.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).Select(p => "#" + (i++) + " " + p.LabelShort
                + " (" + string.Join(",", p.story.traits.allTraits.Select(t => t.LabelCap)) + ") Artistic " + (p.skills.GetSkill(SkillDefOf.Artistic).TotallyDisabled ? "none" : p.skills.GetSkill(SkillDefOf.Artistic).Level.ToString())
                + (p.Drafted ? " drafted" : "") + (p.Downed ? " downed" : "") + " at " + p.Position.x + "," + p.Position.z))
                + " | hour " + GenLocalDate.HourOfDay(map) + " tick " + Find.TickManager.TicksGame + " | map " + map.Size.x + "x" + map.Size.z;
        }

        /// <summary>" ": the walk's cast, chosen from the free colonists: the artist is the first who can do art (set to Artistic 10, Art at
        /// priority 1, plain of heart); of the other two, one is made Kind and one a Psychopath. -> CAST artist=A kind=K psycho=P</summary>
        public static string Cast(string args)
        {
            Map map = Find.CurrentMap;
            var all = map.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).ToList();
            Pawn artist = all.FirstOrDefault(p => !p.skills.GetSkill(SkillDefOf.Artistic).TotallyDisabled && !p.WorkTypeIsDisabled(DefDatabase<WorkTypeDef>.GetNamed("Art")));
            if (artist == null || all.Count < 3) return "REFUSED no colonist here can do art, or fewer than three";
            var rest = all.Where(p => p != artist).ToList();
            artist.skills.GetSkill(SkillDefOf.Artistic).Level = 10;
            Current.Game.playSettings.useWorkPriorities = true;
            artist.workSettings.SetPriority(DefDatabase<WorkTypeDef>.GetNamed("Art"), 1);
            foreach (Pawn p in all)
            {
                foreach (TraitDef t in new[] { TraitDefOf.Kind, TraitDefOf.Psychopath, TraitDefOf.Bloodlust, TraitDefOf.Wimp })
                {
                    Trait has = p.story.traits.GetTrait(t);
                    if (has != null) p.story.traits.RemoveTrait(has);
                }
                TraitDef nerves = DefDatabase<TraitDef>.GetNamedSilentFail("Nerves");
                Trait n = nerves != null ? p.story.traits.GetTrait(nerves) : null;
                if (n != null) p.story.traits.RemoveTrait(n);
            }
            // the walk's one raid must not end the colony (the first try: two raiders kidnapped two unarmed colonists): rifles, and hands that can use them
            foreach (Pawn p in all)
            {
                if (p.WorkTagIsDisabled(WorkTags.Violent)) continue;
                p.skills.GetSkill(SkillDefOf.Shooting).Level = 14;
                p.equipment.DestroyAllEquipment();
                p.equipment.AddEquipment((ThingWithComps)ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Gun_AssaultRifle")));
                if (p.playerSettings != null) p.playerSettings.hostilityResponse = HostilityResponseMode.Attack;
            }
            rest[0].story.traits.GainTrait(new Trait(TraitDefOf.Kind));
            rest[1].story.traits.GainTrait(new Trait(TraitDefOf.Psychopath));
            return "CAST artist=" + artist.LabelShort + " kind=" + rest[0].LabelShort + " psycho=" + rest[1].LabelShort
                + " | armed " + all.Count(p => p.equipment.Primary != null) + " of " + all.Count;
        }

        /// <summary>"x,z;n;step": a guard line for the walk's one raid: n steel mini-turrets every `step` cells from x,z+1 going east, on a
        /// conduit row at z fed by a full battery west of it. -> GUARD turrets n powered k | battery pct</summary>
        public static string Guard(string args)
        {
            try
            {
                Map map = Find.CurrentMap;
                string[] a = args.Split(';');
                IntVec3 o = CellOf(a[0]);
                int n = int.Parse(a[1]), step = int.Parse(a[2]);
                int len = (n - 1) * step + 1;
                // roofs off first, a little wider: clearing rock under an overhang brought the roof down (a "Roof collapse" letter in the walk)
                foreach (IntVec3 c in new CellRect(o.x - 3, o.z - 1, len + 5, 4).ExpandedBy(3)) if (c.InBounds(map)) map.roofGrid.SetRoof(c, null);
                foreach (IntVec3 c in new CellRect(o.x - 3, o.z - 1, len + 5, 4))
                    foreach (Thing t in c.GetThingList(map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy(DestroyMode.Vanish);
                for (int i = -1; i < len; i++)
                {
                    Thing wire = GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.PowerConduit), new IntVec3(o.x + i, 0, o.z), map);
                    wire.SetFaction(Faction.OfPlayer);
                }
                Thing battery = GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Battery")), new IntVec3(o.x - 2, 0, o.z), map, Rot4.North);
                battery.SetFaction(Faction.OfPlayer);
                battery.TryGetComp<CompPowerBattery>().SetStoredEnergyPct(1f);
                var turrets = new List<Thing>();
                for (int i = 0; i < n; i++)
                {
                    Thing t = GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("Turret_MiniTurret"), ThingDefOf.Steel), new IntVec3(o.x + i * step, 0, o.z + 1), map);
                    t.SetFaction(Faction.OfPlayer);
                    turrets.Add(t);
                }
                map.powerNetManager.UpdatePowerNetsAndConnections_First();
                return "GUARD turrets " + turrets.Count + " | wired " + turrets.Count(t => t.TryGetComp<CompPowerTrader>()?.PowerNet != null) + " | powered " + turrets.Count(t => t.TryGetComp<CompPowerTrader>()?.PowerOn == true)
                    + " | battery " + battery.TryGetComp<CompPowerBattery>().StoredEnergyPct.ToString("0.00");
            }
            catch (Exception e) { return "GUARD EXCEPTION " + e; }
        }

        private static Gravship ship;
        private static IntVec3 shipOrigin;
        private static readonly List<Filth_Mark> shipMarks = new List<Filth_Mark>();

        /// <summary>"x,z;Def": a 9x9 gravship with its engine and console at x,z (south-west corner), an inner wall (z+7, x+2..x+6) with two
        /// marks of Def on its south face (standing on the ship's floor), and its south hull wall (z+0, x+2..x+6) with two marks on the outer
        /// face (standing on the ground). -> SHIP substructure N | inner k | outer k</summary>
        public static string ShipBuild(string args)
        {
            try
            {
                Map map = Find.CurrentMap;
                string[] a = args.Split(';');
                IntVec3 o = CellOf(a[0]);
                ThingDef def = DefDatabase<ThingDef>.GetNamed(a[1].Trim());
                shipOrigin = o;
                shipMarks.Clear();
                CellRect rect = new CellRect(o.x, o.z, 9, 9);
                foreach (IntVec3 c in rect.ExpandedBy(2))
                {
                    foreach (Thing t in c.GetThingList(map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy(DestroyMode.Vanish);
                    map.roofGrid.SetRoof(c, null);
                }
                // bare ground first: a built floor keeps its under-terrain and the game refuses a foundation there (63 of 81 cells, no console aboard)
                foreach (IntVec3 c in rect.ExpandedBy(2)) if (map.terrainGrid.UnderTerrainAt(c) != null) map.terrainGrid.RemoveTopLayer(c, false);
                foreach (IntVec3 c in rect) map.terrainGrid.SetTerrain(c, TerrainDefOf.Substructure);
                Thing engine = GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.GravEngine), new IntVec3(o.x + 4, 0, o.z + 3), map);
                engine.SetFaction(Faction.OfPlayer);
                Thing console = GenSpawn.Spawn(ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed("PilotConsole")), new IntVec3(o.x + 4, 0, o.z + 5), map, Rot4.North);
                console.SetFaction(Faction.OfPlayer);
                for (int dx = 2; dx <= 6; dx++)
                {
                    foreach (int dz in new[] { 0, 7 })
                    {
                        Thing wall = ThingMaker.MakeThing(ThingDefOf.Wall, ThingDefOf.Steel);
                        wall.SetFaction(Faction.OfPlayer);
                        GenSpawn.Spawn(wall, new IntVec3(o.x + dx, 0, o.z + dz), map);
                    }
                }
                Pawn hand = map.mapPawns.FreeColonistsSpawned.OrderBy(p => p.thingIDNumber).First();
                int inner = 0, outer = 0;
                foreach (int dx in new[] { 3, 5 })
                {
                    Filth_Mark m = Filth_Mark.MakeMark(new IntVec3(o.x + dx, 0, o.z + 6), map, def, hand, null, null);
                    if (m != null) { inner++; shipMarks.Add(m); }
                    m = Filth_Mark.MakeMark(new IntVec3(o.x + dx, 0, o.z - 1), map, def, hand, null, null);
                    if (m != null) { outer++; shipMarks.Add(m); }
                }
                int sub = ((Building_GravEngine)engine).ValidSubstructure.Count;
                return "SHIP substructure " + sub + " | inner " + inner + " | outer " + outer + " | " + Marks();
            }
            catch (Exception e) { return "SHIP EXCEPTION " + e; }
        }

        private static string Marks()
        {
            return "marks " + string.Join(" ", shipMarks.Select(m => (m.Destroyed ? "destroyed" : m.Spawned ? "at " + m.Position.x + "," + m.Position.z + " side " + m.wallSide + " face " + GraffitiJobUtility.OnFace(m.Position, m.Map) : "aboard")))
                + " | carried " + Filth_Mark.ShipCarried + " kept " + Filth_Mark.ShipLandedKept + " lost " + Filth_Mark.ShipLandedLost;
        }

        /// <summary>" ": the game's own lift-off (GravshipUtility.GenerateGravship). -> LIFT things N | marks aboard|destroyed|at ...</summary>
        public static string ShipLift(string args)
        {
            try
            {
                Map map = Find.CurrentMap;
                Building_GravEngine engine = map.listerThings.ThingsOfDef(ThingDefOf.GravEngine).OfType<Building_GravEngine>().FirstOrDefault();
                if (engine == null) return "REFUSED ShipBuild first";
                ship = GravshipUtility.GenerateGravship(engine);
                return "LIFT things " + ship.Things.Count() + " | " + Marks();
            }
            catch (Exception e) { GravshipUtility.generatingGravship = false; return "LIFT EXCEPTION " + e; }
        }

        /// <summary>"x,z[;rot]": the game's own landing (GravshipPlacementUtility.PlaceGravshipInMap, then its PostSwapMap) with the engine
        /// at x,z, the ship turned by rot (0 none, 1 a quarter turn clockwise, 2 half, 3). -> LAND rot | marks ...</summary>
        public static string ShipLand(string args)
        {
            try
            {
                if (ship == null) return "REFUSED ShipLift first";
                Map map = Find.CurrentMap;
                string[] a = args.Split(';');
                IntVec3 root = CellOf(a[0]);
                int rot = a.Length > 1 ? int.Parse(a[1]) : 0;
                foreach (IntVec3 c in CellRect.CenteredOn(root, 9))
                {
                    if (!c.InBounds(map)) continue;
                    foreach (Thing t in c.GetThingList(map).ToList()) if (!(t is Pawn) && t.def.destroyable) t.Destroy(DestroyMode.Vanish);
                }
                ship.Rotation = new Rot4(rot);
                GravshipPlacementUtility.PlaceGravshipInMap(ship, root, map, out List<Thing> spawned);
                AccessTools.Method(typeof(GravshipPlacementUtility), "PostSwapMap").Invoke(null, new object[] { ship, spawned });
                if (Current.Game.Gravship == ship) Current.Game.Gravship = null;
                ship = null;
                return "LAND rot " + rot + " | spawned " + spawned.Count + " | " + Marks();
            }
            catch (Exception e) { return "LAND EXCEPTION " + e; }
        }
    }
}
