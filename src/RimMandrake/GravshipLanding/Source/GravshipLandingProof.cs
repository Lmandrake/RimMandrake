// GRAVSHIPLANDING_COVERAGE_GAPS_1 -- live proof hook (jawa/static_call). Stages a 5x5 walled, roofed room in an
// open 21x21 rect of the current map, fogs the rect, and runs the SHIPPED RevealIfArrival three ways (arrival on,
// setting off, not an arrival). Walls, roof, fog and the setting are restored in finally.
using System.Collections.Generic;
using System.Linq;
using RimWorld;
using Verse;

namespace RimMandrake.GravshipLanding
{
    public static class GravshipLandingProof
    {
        /// <summary>"outdoor=A/B interiorFogged=C/9 off_unfogged=D nonarrival_unfogged=E" or "REFUSED: ..." / "ERROR ...".</summary>
        public static string ProofReveal(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            CellRect rect = CellRect.Empty;
            bool found = false;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(map.Center, 60f, true))
            {
                CellRect r = CellRect.CenteredOn(c, 10);
                if (!r.FullyContainedWithin(map.BoundsRect().ContractedBy(2))) continue;
                if (r.Cells.All(x => x.Standable(map) && !x.Roofed(map) && x.GetEdifice(map) == null && x.GetFirstPawn(map) == null))
                { rect = r; found = true; break; }
            }
            if (!found) return "REFUSED: no open unroofed 21x21 rect within 60 cells of the map centre";

            ThingDef stuff = DefDatabase<ThingDef>.GetNamedSilentFail("BlocksGranite") ?? ThingDefOf.Steel;
            CellRect room = CellRect.CenteredOn(rect.CenterCell, 2);           // 5x5 ring, 3x3 interior
            CellRect interior = room.ContractedBy(1);
            var snapshot = new Dictionary<IntVec3, bool>();
            foreach (IntVec3 c in rect) snapshot[c] = map.fogGrid.IsFogged(c);
            var walls = new List<Thing>();
            bool was = GravshipLandingSettings.revealOutdoorsBeforeLanding;
            try
            {
                foreach (IntVec3 c in room.EdgeCells)
                    walls.Add(GenSpawn.Spawn(ThingMaker.MakeThing(ThingDefOf.Wall, stuff), c, map));
                foreach (IntVec3 c in interior) map.roofGrid.SetRoof(c, RoofDefOf.RoofConstructed);
                var outdoor = rect.Cells.Where(c => !room.Contains(c)).ToList();

                GravshipLandingSettings.revealOutdoorsBeforeLanding = true;
                map.fogGrid.Refog(rect);
                Patch_GenStep_GravshipMarker_Generate.RevealIfArrival(map, true, rect);
                int outOpen = outdoor.Count(c => !map.fogGrid.IsFogged(c));
                int inFog = interior.Cells.Count(c => map.fogGrid.IsFogged(c));

                GravshipLandingSettings.revealOutdoorsBeforeLanding = false;
                map.fogGrid.Refog(rect);
                Patch_GenStep_GravshipMarker_Generate.RevealIfArrival(map, true, rect);
                int offOpen = rect.Cells.Count(c => !map.fogGrid.IsFogged(c));

                GravshipLandingSettings.revealOutdoorsBeforeLanding = true;
                map.fogGrid.Refog(rect);
                Patch_GenStep_GravshipMarker_Generate.RevealIfArrival(map, false, rect);
                int nonOpen = rect.Cells.Count(c => !map.fogGrid.IsFogged(c));

                return "outdoor=" + outOpen + "/" + outdoor.Count + " interiorFogged=" + inFog + "/" + interior.Area
                    + " off_unfogged=" + offOpen + " nonarrival_unfogged=" + nonOpen;
            }
            catch (System.Exception e)
            {
                return "ERROR " + e.GetType().Name + ": " + e.Message;
            }
            finally
            {
                GravshipLandingSettings.revealOutdoorsBeforeLanding = was;
                foreach (Thing w in walls) if (!w.Destroyed) w.Destroy(DestroyMode.Vanish);
                foreach (IntVec3 c in interior) map.roofGrid.SetRoof(c, null);
                foreach (var kv in snapshot)
                {
                    bool now = map.fogGrid.IsFogged(kv.Key);
                    if (kv.Value && !now) map.fogGrid.Refog(CellRect.SingleCell(kv.Key));
                    else if (!kv.Value && now) map.fogGrid.Unfog(kv.Key);
                }
            }
        }

        /// <summary>What the player reads over the confirm button for the ship that waits now: the refusal, or what the landing destroys.</summary>
        public static string PendingReport(string args)
        {
            foreach (Map map in Find.Maps)
                foreach (Thing t in map.listerThings.ThingsOfDef(ThingDefOf.GravshipLandingMarker))
                    if (t is GravshipLandingMarker m && m.gravship != null)
                    {
                        RM_LandingJudge.Forget();
                        LandingReport r = RM_LandingJudge.Report(m.GravshipCells, m.Position, map);
                        return (r.Accepted ? "ACCEPTED " : "REFUSED: " + r.Reason) + (r.losses.Count > 0 ? LossText.For(r) : "");
                    }
            return "NO MARKER";
        }

        internal static GravshipLandingMarker Waiting()
        {
            foreach (Map map in Find.Maps)
                foreach (Thing t in map.listerThings.ThingsOfDef(ThingDefOf.GravshipLandingMarker))
                    if (t is GravshipLandingMarker m && m.gravship != null) return m;
            return null;
        }

        /// <summary>The player's own move tool in the hand, for the ship that waits: for a picture of what the player sees.</summary>
        public static string HoldShip(string args)
        {
            GravshipLandingMarker m = Waiting();
            if (m == null) return "REFUSED: no ship waits";
            Find.DesignatorManager.Select(new Designator_MoveGravship(m.Map, m));
            return "held";
        }

        /// <summary>For a proof with the hull of the Utinni on a save that has a smaller ship: the flying ship gets these deck cells too
        /// ("z:x0,x1;...", from its engine). Between the launch and the arrival, so that the new map is made for the large ship.</summary>
        public static string WidenShip(string hullText)
        {
            RimWorld.Planet.Gravship ship = Current.Game.Gravship;
            if (ship == null) return "REFUSED: no ship is flying";
            System.Type t = typeof(RimWorld.Planet.Gravship);
            var deck = HarmonyLib.AccessTools.Field(t, "foundations")?.GetValue(ship) as Dictionary<IntVec3, TerrainDef>;
            var box = HarmonyLib.AccessTools.Method(t, "UpdateBoundingBoxes");
            var kept = HarmonyLib.AccessTools.Field(t, "tmpFoundations");
            if (deck == null || box == null || kept == null) return "ERROR: Gravship.foundations, tmpFoundations or UpdateBoundingBoxes is gone";
            int was = deck.Count;
            foreach (KeyValuePair<int, int> c in RM_LandingCensus.ParseHull(hullText).Cells())
            {
                var cell = new IntVec3(c.Key, 0, c.Value);
                if (!deck.ContainsKey(cell)) deck[cell] = TerrainDefOf.Substructure;
            }
            box.Invoke(ship, new object[] { new HashSet<IntVec3>(deck.Keys) });
            kept.SetValue(ship, null);
            return "deck " + was + " -> " + ship.Foundations.Count + ", box " + ship.Bounds.Width + "x" + ship.Bounds.Height;
        }

        /// <summary>What a click on the game's own "Confirm landing" button does, for the ship that waits: the landing begins, and the
        /// controller forgets its marker. Vanilla Gravship Expanded puts its own method behind the button, so that one is called there.</summary>
        public static string PressConfirm(string args)
        {
            var controller = Find.GravshipController;
            var field = HarmonyLib.AccessTools.Field(typeof(WorldComponent_GravshipController), "landingMarker");
            var marker = field?.GetValue(controller) as GravshipLandingMarker;
            if (marker == null || !marker.Spawned) return "REFUSED: no ship waits with a place chosen";
            System.Type other = HarmonyLib.AccessTools.TypeByName("VanillaGravshipExpanded.WorldComponent_GravshipController_WorldComponentOnGUI_Patch");
            if (other != null)
            {
                HarmonyLib.AccessTools.Method(other, "TryBeginLanding").Invoke(null, new object[] { marker, controller });
                return "pressed, by Vanilla Gravship Expanded's button";
            }
            marker.BeginLanding(controller);
            field.SetValue(controller, null);
            if (!GenCommandLine.CommandLineArgPassed("Headless")) return "pressed";
            Patch_GravshipController_OnGUI.GiveBack(controller);        // a game with no window draws no screen, and the mod does this while it draws
            return "pressed, in a game with no window";
        }

        /// <summary>The landing rule on staged ground, asked through the base game's own gate (so an unattached patch reads as the
        /// base game), then the touchdown crush of the same ground. Each key is got/wanted. Everything staged is taken away.</summary>
        public static string ProofLandingRule(string args)
        {
            Map map = Find.CurrentMap;
            if (map == null) return "REFUSED: no current map";
            CellRect rect = CellRect.Empty;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(map.Center, 60f, true))
            {
                CellRect r = CellRect.CenteredOn(c, 10);
                if (!r.FullyContainedWithin(map.BoundsRect().ContractedBy(15))) continue;
                if (r.Cells.All(x => x.Standable(map) && !x.Roofed(map) && x.GetEdifice(map) == null && x.GetFirstPawn(map) == null
                    && map.terrainGrid.FoundationAt(x) == null && GenConstruct.CanBuildOnTerrain(TerrainDefOf.Substructure, x, map, Rot4.North)))
                { rect = r; break; }
            }
            if (rect.IsEmpty) return "REFUSED: no open 21x21 rect of buildable ground within 60 cells of the map centre";
            var gate = HarmonyLib.AccessTools.Method(typeof(Designator_MoveGravship), "IsValidCell");
            if (gate == null) return "ERROR: Designator_MoveGravship.IsValidCell is gone";
            ThingDef rock = DefDatabase<ThingDef>.AllDefsListForReading.FirstOrDefault(d => d.building != null && d.building.isNaturalRock && !d.building.isResourceRock && d.modContentPack != null && d.modContentPack.IsOfficialMod);
            TerrainDef lava = DefDatabase<TerrainDef>.AllDefsListForReading.FirstOrDefault(d => d.dangerous && !d.IsWater);
            ThingDef tree = ThingDefOf.Plant_TreeOak;
            if (rock == null || lava == null || tree == null) return "REFUSED: no rock, lava or oak def";
            bool wasOn = GravshipLandingSettings.crushOnLanding;
            float wasTrunk = GravshipLandingSettings.trunkRefusalSize, wasWater = GravshipLandingSettings.waterOverhangShare;
            int wasBoulder = GravshipLandingSettings.boulderCells, wasSpur = GravshipLandingSettings.rockSpurCells;
            var terrain = new Dictionary<IntVec3, TerrainDef>();
            var staged = new List<Thing>();
            try
            {
                GravshipLandingSettings.crushOnLanding = true;
                GravshipLandingSettings.trunkRefusalSize = 12f;
                GravshipLandingSettings.boulderCells = 9;
                GravshipLandingSettings.rockSpurCells = 5;
                foreach (IntVec3 c in rect) foreach (Thing t in c.GetThingList(map).ToList()) if (t.def.destroyable && !(t is Pawn)) t.Destroy();
                System.Func<ThingDef, ThingDef, int, int, Thing> put = (d, stuff, x, z) =>
                {
                    Thing t = GenSpawn.Spawn(ThingMaker.MakeThing(d, stuff), new IntVec3(rect.minX + x, 0, rect.minZ + z), map);
                    staged.Add(t);
                    return t;
                };
                System.Func<Thing, bool> lets = t =>
                {
                    RM_LandingJudge.Forget();
                    return ((AcceptanceReport)gate.Invoke(null, new object[] { t.Position, map })).Accepted;
                };
                Thing wall = put(ThingDefOf.Wall, ThingDefOf.Steel, 2, 2);
                Thing machine = put(ThingDefOf.Battery, null, 5, 2);
                Thing chunk = put(ThingDefOf.ShipChunk, null, 8, 2);
                var oak = (Plant)put(tree, null, 12, 2);
                oak.Growth = 1f;
                var soft = new List<Thing> { wall, machine, chunk, oak };
                for (int i = 0; i < 9; i++) soft.Add(put(rock, null, 2 + i % 3, 6 + i / 3));
                var mountain = new List<Thing>();
                for (int i = 0; i < 64; i++) mountain.Add(put(rock, null, 12 + i % 8, 12 + i / 8));
                IntVec3 lavaCell = new IntVec3(rect.minX + 4, 0, rect.minZ + 15);
                terrain[lavaCell] = lavaCell.GetTerrain(map);
                map.terrainGrid.SetTerrain(lavaCell, lava);

                int softLet = soft.Count(lets), rockStops = mountain.Count(t => !lets(t));
                RM_LandingJudge.Forget();
                bool lavaStops = !((AcceptanceReport)gate.Invoke(null, new object[] { lavaCell, map })).Accepted;
                GravshipLandingSettings.trunkRefusalSize = 1f;
                bool trunkStops = !lets(oak);
                GravshipLandingSettings.trunkRefusalSize = 12f;
                GravshipLandingSettings.boulderCells = GravshipLandingSettings.rockSpurCells = 0;
                bool noBoulder = !lets(soft[4]);
                GravshipLandingSettings.boulderCells = 9;
                GravshipLandingSettings.rockSpurCells = 5;
                GravshipLandingSettings.crushOnLanding = false;
                bool offStops = !lets(wall);
                GravshipLandingSettings.crushOnLanding = true;

                var hull = new List<IntVec3>();
                foreach (IntVec3 c in new CellRect(rect.minX, rect.minZ, 21, 10)) hull.Add(c);
                RM_Crusher.Crush(hull, map);
                int gone = soft.Count(t => t.Destroyed);
                int left = hull.Sum(c => c.GetThingList(map).Count(t => !(t is Pawn)));
                return "soft=" + softLet + "/" + soft.Count + " mountain=" + rockStops + "/" + mountain.Count + " lava=" + (lavaStops ? 1 : 0) + "/1"
                    + " trunk=" + (trunkStops ? 1 : 0) + "/1 boulder0=" + (noBoulder ? 1 : 0) + "/1 off=" + (offStops ? 1 : 0) + "/1"
                    + " crushed=" + gone + "/" + soft.Count + " left=" + left;
            }
            catch (System.Exception e) { return "ERROR " + e.GetType().Name + ": " + (e.InnerException ?? e).Message; }
            finally
            {
                GravshipLandingSettings.crushOnLanding = wasOn;
                GravshipLandingSettings.trunkRefusalSize = wasTrunk;
                GravshipLandingSettings.waterOverhangShare = wasWater;
                GravshipLandingSettings.boulderCells = wasBoulder;
                GravshipLandingSettings.rockSpurCells = wasSpur;
                foreach (Thing t in staged) if (!t.Destroyed) t.Destroy(DestroyMode.Vanish);
                foreach (var kv in terrain) map.terrainGrid.SetTerrain(kv.Key, kv.Value);
                RM_LandingJudge.Forget();
            }
        }
    }
}
