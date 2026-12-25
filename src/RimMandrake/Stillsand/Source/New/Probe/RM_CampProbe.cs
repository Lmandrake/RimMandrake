using System;
using System.Linq;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Walk staging only: one ordinary small colony, built as a player would build it here (the walk's NOMINAL region).</summary>
    public static class RM_CampProbe
    {
        private static Thing Put(Map map, string def, string stuff, IntVec3 c, Rot4 rot)
        {
            ThingDef d = DefDatabase<ThingDef>.GetNamed(def);
            ThingDef s = !d.MadeFromStuff ? null : stuff != null ? DefDatabase<ThingDef>.GetNamed(stuff) : GenStuff.DefaultStuffFor(d);
            Thing t = ThingMaker.MakeThing(d, s);
            if (d.CanHaveFaction) t.SetFactionDirect(Faction.OfPlayer);
            return GenSpawn.Spawn(t, c, map, rot, WipeMode.Vanish);
        }

        /// <summary>"x,z": an 11 by 8 sandstone house (door south, cooler north, beds, table, stove, lamp), a solar generator and a
        /// battery east of it, a shaded store west of it with meals and two water eggs. The centre needs about 12 clear cells round it.</summary>
        public static string Build(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Map map = Find.CurrentMap;
                IntVec3 o = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1]));
                const string st = "BlocksSandstone";
                CellRect house = new CellRect(o.x - 5, o.z - 3, 11, 8);
                TerrainDef floor = DefDatabase<TerrainDef>.GetNamed("TileSandstone");
                IntVec3 door = new IntVec3(o.x, 0, house.minZ), cooler = new IntVec3(o.x, 0, house.maxZ);
                foreach (IntVec3 c in house)
                {
                    map.terrainGrid.SetTerrain(c, floor);
                    map.sandGrid?.SetDepth(c, 0f);
                }
                foreach (IntVec3 c in house.EdgeCells)
                {
                    if (c == door) Put(map, "Door", st, c, Rot4.North);
                    else if (c.z != cooler.z || c.x < cooler.x || c.x > cooler.x + 2) Put(map, "Wall", st, c, Rot4.North);
                }
                // three coolers side by side: with one, a 54 C day held the room at 34 C
                Thing cool = null;
                for (int i = 0; i < 3; i++)
                {
                    Thing k = Put(map, "Cooler", null, cooler + new IntVec3(i, 0, 0), Rot4.North);
                    CompTempControl tc = k.TryGetComp<CompTempControl>();
                    if (tc != null) tc.TargetTemperature = 20f;
                    cool = cool ?? k;
                }
                foreach (IntVec3 c in house) map.roofGrid.SetRoof(c, RoofDefOf.RoofConstructed);
                for (int i = 0; i < 3; i++) Put(map, "Bed", "WoodLog", new IntVec3(house.minX + 2 + i * 2, 0, house.maxZ - 1), Rot4.South);
                Put(map, "Table2x2c", "WoodLog", new IntVec3(o.x - 3, 0, o.z - 2), Rot4.North);
                Put(map, "DiningChair", "WoodLog", new IntVec3(o.x - 4, 0, o.z - 2), Rot4.East);
                Put(map, "DiningChair", "WoodLog", new IntVec3(o.x - 1, 0, o.z - 1), Rot4.West);
                Put(map, "ElectricStove", null, new IntVec3(house.maxX - 2, 0, house.maxZ - 1), Rot4.South);
                Put(map, "StandingLamp", null, new IntVec3(house.maxX - 1, 0, o.z - 2), Rot4.North);
                Put(map, "SolarGenerator", null, new IntVec3(house.maxX + 4, 0, o.z), Rot4.North);
                Thing bat = Put(map, "Battery", null, new IntVec3(house.maxX + 2, 0, o.z - 2), Rot4.North);
                bat.TryGetComp<CompPowerBattery>()?.SetStoredEnergyPct(0.8f);
                // the hidden line: under the north and east walls, out to the generator and the battery
                for (int x = o.x; x <= house.maxX; x++) Put(map, "HiddenConduit", null, new IntVec3(x, 0, house.maxZ), Rot4.North);
                for (int z = house.minZ; z < house.maxZ; z++) Put(map, "HiddenConduit", null, new IntVec3(house.maxX, 0, z), Rot4.North);
                for (int x = house.maxX + 1; x <= house.maxX + 2; x++) Put(map, "HiddenConduit", null, new IntVec3(x, 0, o.z), Rot4.North);
                // the store: a stockpile in the house's own cool, against the south wall
                Zone_Stockpile z1 = new Zone_Stockpile(StorageSettingsPreset.DefaultStockpile, map.zoneManager);
                map.zoneManager.RegisterZone(z1);
                for (int x = o.x + 1; x <= house.maxX - 2; x++)
                    for (int z = o.z - 1; z <= o.z; z++) z1.AddCell(new IntVec3(x, 0, z));
                void Item(string def, int n, int dx, int dz)
                {
                    Thing t = ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(def)); t.stackCount = Mathf.Min(n, t.def.stackLimit);
                    GenSpawn.Spawn(t, new IntVec3(o.x + dx, 0, o.z + dz), map);
                }
                Item("MealSurvivalPack", 10, 1, 0); Item("MealSurvivalPack", 10, 2, 0); Item("RM_DrazzikEggUnfertilized", 1, 3, 0);
                Item("RM_DrazzikEggUnfertilized", 1, 1, -1); Item("Steel", 75, 2, -1); Item("MedicineIndustrial", 10, 3, -1);
                return "camp at " + o + " house=" + house + " power net=" + (cool.TryGetComp<CompPowerTrader>()?.PowerNet != null);
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"pawnId,WeaponDef": puts the weapon in the pawn's hands.</summary>
        public static string Equip(string arg)
        {
            try
            {
                string[] a = arg.Split(',');
                Pawn p = Find.CurrentMap.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == a[0].Trim());
                if (p?.equipment == null) return "not found";
                p.equipment.DestroyAllEquipment();
                p.equipment.AddEquipment((ThingWithComps)ThingMaker.MakeThing(DefDatabase<ThingDef>.GetNamed(a[1].Trim())));
                return p.ThingID + " holds " + p.equipment.Primary?.def.defName;
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>"x,z": the room there: temperature, whether it is shut, cells.</summary>
        public static string Room(string arg)
        {
            string[] a = arg.Split(',');
            Map map = Find.CurrentMap;
            Room r = new IntVec3(int.Parse(a[0]), 0, int.Parse(a[1])).GetRoom(map);
            return r == null ? "no room" : "temp=" + r.Temperature.ToString("0.0") + " outdoorTemp=" + r.UsesOutdoorTemperature + " cells=" + r.CellCount
                + " outdoors=" + map.mapTemperature.OutdoorTemp.ToString("0.0") + " tick=" + Find.TickManager.TicksGame;
        }

        /// <summary>"x,z,size": the camera there; "x": only the reading. How far the cave's hush has taken the wind, and the drips so far.</summary>
        public static string Sound(string arg)
        {
            string[] a = arg.Split(',');
            if (a.Length == 3) Find.CameraDriver.SetRootPosAndSize(new Vector3(int.Parse(a[0]) + 0.5f, 0f, int.Parse(a[1]) + 0.5f), float.Parse(a[2]));
            RM_MapComponent_SandListening l = Find.CurrentMap.GetComponent<RM_MapComponent_SandListening>();
            return l == null ? "none" : "hush=" + l.Hush.ToString("0.00") + " drips=" + l.drips + " camera=" + Find.CameraDriver.MapPosition + " size=" + Find.CameraDriver.RootSize.ToString("0");
        }

        /// <summary>"x,z,w,h[,depth]": how many cells there a swimmer may swim because sand has drifted over them (depth: lay that much sand first).</summary>
        public static string Drift(string arg)
        {
            int[] a = arg.Split(',').Take(4).Select(v => int.Parse(v.Trim())).ToArray();
            string[] all = arg.Split(',');
            Map map = Find.CurrentMap; int n = 0; float deep = 0f;
            foreach (IntVec3 c in new CellRect(a[0], a[1], a[2], a[3]))
            {
                if (all.Length > 4) map.sandGrid?.SetDepth(c, float.Parse(all[4]));
                if (RM_DriftSwim.IsDriftSwimCell(c, map)) n++;
                deep = Mathf.Max(deep, map.sandGrid?.GetDepth(c) ?? 0f);
            }
            return "driftSwim=" + n + " of " + a[2] * a[3] + " deepest=" + deep.ToString("0.00");
        }
    }
}
