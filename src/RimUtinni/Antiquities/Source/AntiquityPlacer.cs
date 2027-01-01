using System;
using System.Collections.Generic;
using System.Linq;
using HarmonyLib;
using RimMandrake.Shared;
using RimWorld;
using Verse;

namespace RimMandrake.Utinni.Antiquities
{
    /// <summary>Lays the pieces on a map that the game has just made, as things that somebody left there: an urn on a shelf or in a
    /// niche, a stele beside a doorway, a grave-good in a closed sarcophagus, and the shards of others on the floor. How many is
    /// the world's count (PieceSupply.cs); which maps and which kinds is the def's (AntiquitySites.cs).</summary>
    public static class AntiquityPlacer
    {
        private static string KeyOf(Map map, SiteKind kind) { return map.Tile.tileId + "/" + kind; }

        private static List<CompAntiquity> Pieces(Map map)
        {
            var things = new List<Thing>();
            ThingOwnerUtility.GetAllThingsRecursively(map, ThingRequest.ForGroup(ThingRequestGroup.HaulableEver), things);
            return things.Select(t => t.TryGetComp<CompAntiquity>()).Where(c => c != null).ToList();
        }

        public static void MapMade(Map map)
        {
            AntiquityLedger ledger = AntiquityLedger.Current;
            if (ledger == null) return;
            PieceSupply supply = ledger.supply;
            AntiquitySitesDef def = AntiquitySitesDef.Current;
            List<CompAntiquity> uncounted = Pieces(map).Where(c => !c.counted && !c.fromTrade).ToList();
            SiteKind kind = def.Read(map, out List<List<IntVec3>> rooms);
            bool on = kind == SiteKind.Vault ? AntiquitiesSettings.vaultsHoldPieces : AntiquitiesSettings.ruinsHoldPieces;
            string key = KeyOf(map, kind);
            bool first = !supply.Knows(key);
            // off means that the game adds none to a new place; a place that the crew knows keeps what they left there
            bool add = on || !first;
            if (kind == SiteKind.None || (!add && uncounted.Count == 0))
            {
                foreach (CompAntiquity c in uncounted) { c.counted = true; supply.Came(false); }
                return;
            }
            if (!first)
            {
                // the place's own maker lays its pieces again on each new map, and the clan has had them
                foreach (CompAntiquity c in uncounted) c.parent.Destroy();
                uncounted.Clear();
            }
            int lying = first ? uncounted.Count : Pieces(map).Count(c => !c.catalogued);
            foreach (CompAntiquity c in uncounted) c.counted = true;
            int seed = Gen.HashCombineInt(Find.World.info.Seed, map.Tile.tileId);
            int lay = supply.Arrive(def.Rules(add), key, kind, lying, () => Rand.ValueSeeded(Gen.HashCombineInt(seed, 0x0A10)));
            string[] before = first ? null : ledger.scenes.TryGetValue(key, out string s) ? s.Split(';') : new[] { "0" };
            int want = first ? lay : int.Parse(before[0]);
            // The game makes the same map of a tile each time, so the same seed builds the same shelves and graves on each visit.
            Rand.PushState(Gen.HashCombineInt(seed, 0x0A11));
            try
            {
                var scene = new Scene(map, rooms);
                int laid = 0;
                while (laid < want && scene.Lay(def.RandomPiece(kind))) laid++;
                if (add) scene.Shards(def);
                if (first)
                {
                    supply.NotLaid(kind, lay - laid);
                    ledger.scenes[key] = laid.ToString();
                }
                else
                {
                    scene.TakeAll();
                    foreach (string left in before.Skip(1).Take(lay)) scene.Return(left.Split(','));
                }
            }
            finally
            {
                Rand.PopState();
            }
        }

        public static void MapGoes(Map map)
        {
            AntiquityLedger ledger = AntiquityLedger.Current;
            if (ledger == null || map.IsPocketMap || !map.Tile.Valid || map.Tile.LayerDef.isSpace) return;
            foreach (SiteKind kind in new[] { SiteKind.Ruin, SiteKind.Vault })
            {
                string key = KeyOf(map, kind);
                if (!ledger.supply.Knows(key)) continue;
                List<CompAntiquity> left = Pieces(map).Where(c => c.counted && !c.catalogued).ToList();
                ledger.supply.Leave(key, left.Count);
                string laid = ledger.scenes.TryGetValue(key, out string s) ? s.Split(';')[0] : "0";
                ledger.scenes[key] = laid + string.Concat(left.Select(c => c.parent)
                    .Select(t => ";" + t.def.defName + "," + t.PositionHeld.x + "," + t.PositionHeld.z));
            }
        }

        private sealed class Scene
        {
            private readonly Map map;
            private readonly List<List<IntVec3>> rooms;
            private readonly List<IntVec3> spots = new List<IntVec3>();
            private readonly List<Thing> laid = new List<Thing>();
            private readonly ThingDef stone;
            private int next;

            public Scene(Map map, List<List<IntVec3>> rooms)
            {
                this.map = map;
                this.rooms = rooms.InRandomOrder().ToList();
                stone = Find.World.NaturalRockTypesIn(map.Tile).Select(r => r.building?.mineableThing?.butcherProducts?.FirstOrDefault()?.thingDef)
                    .FirstOrDefault(d => d?.stuffProps != null);
            }

            /// <summary>One piece in the next room that has a fitting spot; a plain free cell when no room has one.</summary>
            public bool Lay(ThingDef def)
            {
                Thing piece = ThingMaker.MakeThing(def);
                piece.TryGetComp<CompAntiquity>().counted = true;
                for (int pass = 0; pass < 2; pass++)
                    for (int i = 0; i < rooms.Count; i++)
                    {
                        List<IntVec3> room = rooms[next++ % rooms.Count];
                        if (pass == 1 ? OnFloor(piece, room, c => true)
                            : def.defName == "RUT_Antiquity_Stele" ? AtDoor(piece, room)
                            : def.defName == "RUT_Antiquity_Gravegood" ? InGrave(piece, room)
                            : OnShelf(piece, room))
                        {
                            laid.Add(piece);
                            return true;
                        }
                    }
                piece.Destroy();
                return false;
            }

            /// <summary>The shelves and graves stay, and the crew has the pieces.</summary>
            public void TakeAll()
            {
                foreach (Thing piece in laid) piece.Destroy();
            }

            /// <summary>A piece that the crew left: its kind and its cell.</summary>
            public void Return(string[] left)
            {
                ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(left[0]);
                if (def == null) return;
                Thing piece = ThingMaker.MakeThing(def);
                piece.TryGetComp<CompAntiquity>().counted = true;
                var cell = new IntVec3(int.Parse(left[1]), 0, int.Parse(left[2]));
                if (cell.GetEdifice(map) is Building_Grave grave && !grave.HasAnyContents) { Bury(piece, grave); return; }
                if (GenPlace.TryPlaceThing(piece, cell, map, ThingPlaceMode.Near)) piece.SetForbidden(true, false);
            }

            private bool Inside(IntVec3 c) { return c.InBounds(map); }

            private bool Free(IntVec3 c)
            {
                return Inside(c) && c.Standable(map) && c.GetEdifice(map) == null && c.GetFirstItem(map) == null && !c.GetTerrain(map).IsWater;
            }

            private bool Wall(IntVec3 c) { return Inside(c) && c.Impassable(map) && !(c.GetEdifice(map) is Building_Door); }

            private bool NearDoor(IntVec3 c) { return GenAdj.AdjacentCells.Any(a => Inside(c + a) && (c + a).GetDoor(map) != null); }

            private int Walls(IntVec3 c) { return GenAdj.CardinalDirections.Count(d => Wall(c + d)); }

            private void Put(Thing piece, IntVec3 c)
            {
                GenSpawn.Spawn(piece, c, map);
                piece.SetForbidden(true, false);
                spots.Add(c);
            }

            private bool OnFloor(Thing piece, List<IntVec3> room, Predicate<IntVec3> fits)
            {
                if (!room.Where(c => Free(c) && fits(c)).TryRandomElement(out IntVec3 cell)) return false;
                Put(piece, cell);
                return true;
            }

            private bool OnShelf(Thing piece, List<IntVec3> room)
            {
                // a shelf of the place itself, or the one that an urn stands on already
                IntVec3 cell = room.Where(Inside).InRandomOrder().FirstOrDefault(c => c.GetEdifice(map) is Building_Storage s
                    && !s.def.preventDroppingThingsOn && c.GetItemCount(map) < s.def.building.maxItemsInCell);
                if (cell != default && Rand.Chance(.7f)) { Put(piece, cell); return true; }
                if (OnFloor(piece, room, c => Walls(c) == 3)) return true;
                ThingDef shelf = DefDatabase<ThingDef>.GetNamed("ShelfSmall");
                foreach (IntVec3 c in room.Where(c => Free(c) && !NearDoor(c)).InRandomOrder())
                    foreach (Rot4 rot in Rot4.AllRotations)
                    {
                        if (!Wall(c - rot.FacingCell) || !Free(c + rot.FacingCell)) continue;
                        Build(shelf, c, rot);
                        Put(piece, c);
                        return true;
                    }
                return false;
            }

            private bool AtDoor(Thing piece, List<IntVec3> room)
            {
                return OnFloor(piece, room, c => Walls(c) > 0 && NearDoor(c) && !GenAdj.CardinalDirections.Any(d => Inside(c + d) && (c + d).GetDoor(map) != null));
            }

            private bool InGrave(Thing piece, List<IntVec3> room)
            {
                foreach (IntVec3 c in room.Where(Inside))
                    if (c.GetEdifice(map) is Building_Grave g && !g.HasAnyContents) { Bury(piece, g); return true; }
                ThingDef def = ThingDefOf.Sarcophagus;
                foreach (IntVec3 c in room.Where(Free).InRandomOrder())
                    foreach (Rot4 rot in Rot4.AllRotations)
                    {
                        CellRect rect = GenAdj.OccupiedRect(c, rot, def.size);
                        // the head or a long side stands at a wall, and no doorway is blocked
                        if (!rect.All(x => room.Contains(x) && Free(x) && !NearDoor(x)) || rect.Sum(Walls) == 0) continue;
                        Bury(piece, (Building_Grave)Build(def, c, rot));
                        return true;
                    }
                return false;
            }

            private void Bury(Thing piece, Building_Grave grave)
            {
                grave.GetDirectlyHeldThings().TryAdd(piece);
                spots.Add(grave.Position);
            }

            private Thing Build(ThingDef def, IntVec3 c, Rot4 rot)
            {
                ThingDef stuff = stone != null && stone.stuffProps.CanMake(def) ? stone : GenStuff.DefaultStuffFor(def);
                return GenSpawn.Spawn(ThingMaker.MakeThing(def, stuff), c, map, rot);
            }

            /// <summary>The ones that broke: by a piece, or alone in a ruin that somebody has emptied before.</summary>
            public void Shards(AntiquitySitesDef def)
            {
                for (int n = def.shardHeaps.RandomInRange; n > 0; n--)
                {
                    IEnumerable<IntVec3> near = spots.Count > 0
                        ? GenRadial.RadialCellsAround(spots.RandomElement(), 2.9f, false).Where(c => rooms.Any(r => r.Contains(c)))
                        : rooms.RandomElement();
                    if (near.Where(Free).TryRandomElement(out IntVec3 cell)) FilthMaker.TryMakeFilth(cell, map, def.shards, Rand.RangeInclusive(1, 3));
                }
            }
        }
    }

    // After the whole map, so that every room of every other mod's step stands. A fault here must not cost the player the map.
    [HarmonyPatch(typeof(MapGenerator), nameof(MapGenerator.GenerateMap))]
    [PatchFeature("Pieces of the makers' art in ruins and vaults")]
    internal static class Patch_GenerateMap_Pieces
    {
        [HarmonyPostfix]
        public static void Postfix(Map __result)
        {
            if (__result == null) return;
            try { AntiquityPlacer.MapMade(__result); }
            catch (Exception e) { Log.Error("[Antiquities] no pieces were laid on the new map of tile " + __result.Tile + ": " + e); }
        }
    }

    // Before the game clears the map: what the crew left there unread waits for the next visit.
    [HarmonyPatch(typeof(Game), nameof(Game.DeinitAndRemoveMap))]
    [PatchFeature("Pieces left behind wait for the next visit")]
    internal static class Patch_RemoveMap_Pieces
    {
        [HarmonyPrefix]
        public static void Prefix(Map map)
        {
            if (map == null) return;
            try { AntiquityPlacer.MapGoes(map); }
            catch (Exception e) { Log.Error("[Antiquities] the pieces left on tile " + map.Tile + " were not counted: " + e); }
        }
    }

    // A sarcophagus holding a grave-good (no corpse) still draws closed until opened.
    [HarmonyPatch(typeof(Building_Grave), nameof(Building_Grave.Graphic), MethodType.Getter)]
    [PatchFeature("Sarcophagi holding grave-goods draw closed")]
    internal static class Patch_GraveGraphic_Pieces
    {
        [HarmonyPostfix]
        public static void Postfix(Building_Grave __instance, ref Graphic __result)
        {
            if (__instance.HasCorpse || !__instance.HasAnyContents || __instance.def.building?.fullGraveGraphicData == null) return;
            __result = __instance.def.building.fullGraveGraphicData.GraphicColoredFor(__instance);
        }
    }
}
