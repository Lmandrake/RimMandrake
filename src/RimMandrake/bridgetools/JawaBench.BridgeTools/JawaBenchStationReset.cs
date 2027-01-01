// JawaBenchStationReset.cs - puts one station of a walk back as it stood when the map was loaded: its things, its people, its ground,
// its fire and its weather. The button of JawaBenchStationButtons.cs, "Reset this station".
//
// Why not load the save again: that puts back every station, costs a full load, and takes him away from where he stands.
//
//  * Remember() looks at the named ground once, when a sign with a reset button is placed or comes with its save. It keeps the things
//    themselves and the values that play changes. Later placings of the same sign keep the first picture (Again() takes a new one).
//  * Restore() brings the same objects back. The game lets a destroyed thing be spawned again once its state says unspawned, so a crate
//    that burned comes back as that crate, with its quality, its art and its owner.
//  * A thing that a mod took off the map into a list of its own (neither spawned, nor held, nor destroyed) is not torn out of that list:
//    a copy takes its place, and what Restore() says names it.
//  * New things on the named ground go. Creatures and fires that this station's buttons brought go wherever they are (Core.Brought).
//  * What it CANNOT bring back: what a mod remembers outside things and ground (a storm's phase, a list of lost goods, a counter in its
//    own building), things and people outside the named ground, goods that were merged into other stacks, visits and group orders,
//    relations, tales, research and the clock, a body that the game has discarded. A mod's own "end it" actions go in the plan as
//    steps of the reset button, before the reset.

using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using HarmonyLib;
using RimWorld;
using RimWorld.Planet;
using UnityEngine;
using Verse;
using Core = JawaBench.BridgeTools.JawaBenchStationButtonsCore;

namespace JawaBench.BridgeTools
{
    internal static class JawaBenchStationReset
    {
        private const int FireReach = 12;      // a fire of the station that crept this far off its ground is still its fire

        private sealed class Kept
        {
            public Thing Thing;
            public IntVec3 Cell;
            public Rot4 Rot;
            public int Stack, Hp;
            public char Slot;              // held by a person: 'e' in the hands, 'w' worn, 'i' carried
            public Faction Faction;
            public bool? Forbidden, Switch;
            public float Growth, FireSize, Rot01 = -1f, Fuel = -1f, Energy = -1f;
            public int Age, Thickness;
            public object Unlit, Leafless;
            public List<Pawn> Owners;
            public List<Kept> Inside = new List<Kept>();
            // a person or a creature
            public bool Dead, Drafted;
            public List<KeyValuePair<Hediff, float>> Hediffs;
            public Dictionary<NeedDef, float> Needs;
            public List<KeyValuePair<Thought_Memory, int>> Memories;
        }

        private struct Ground
        {
            public TerrainDef Top, Under, Foundation, Temp;
            public ColorDef Color;
            public RoofDef Roof;
            public float Snow, Sand;
            public bool Polluted;
            public uint Gas;
        }

        private sealed class Picture
        {
            public int MapId, Mark, Tick;      // Mark: every thing made later has this id or a higher one
            public string Station;
            public CellRect Area;
            public List<Kept> Things = new List<Kept>();
            public HashSet<Thing> All = new HashSet<Thing>();
            public Dictionary<IntVec3, Ground> Cells = new Dictionary<IntVec3, Ground>();
            public WeatherDef Weather, LastWeather;
            public int WeatherAge;
            public HashSet<GameCondition> Conditions;
            public string Last;
        }

        private static readonly Dictionary<string, Picture> Pictures = new Dictionary<string, Picture>();
        private static readonly List<Core.Press> Presses = new List<Core.Press>();
        private static readonly System.WeakReference<Game> Of = new System.WeakReference<Game>(null);
        private static readonly FieldInfo FUnlit = AccessTools.Field(typeof(Plant), "unlitTicks"), FLeafless = AccessTools.Field(typeof(Plant), "madeLeaflessTick"),
            FFuel = AccessTools.Field(typeof(CompRefuelable), "fuel"), FEnergy = AccessTools.Field(typeof(CompPowerBattery), "storedEnergy"),
            FSeverity = AccessTools.Field(typeof(Hediff), "severityInt");

        private static readonly HashSet<Thing> Loose = new HashSet<Thing>();      // while a reset runs: what it took up itself and has not put down yet

        private static int Now => Find.TickManager.TicksGame;

        // ------------------------------------------------------------------------------------------------ the picture

        /// <summary>Another save or another game: nothing that this one remembered is true there.</summary>
        internal static void Forget()
        {
            JawaBenchStationButtons.SettingsBack(null);
            Pictures.Clear();
            Presses.Clear();
            Loose.Clear();
            Of.SetTarget(null);
        }

        private static void SameGame()
        {
            if (Of.TryGetTarget(out Game g) && ReferenceEquals(g, Current.Game)) return;
            Forget();
            Of.SetTarget(Current.Game);
        }

        internal static void Pressed(string station)
        {
            SameGame();
            Presses.Add(new Core.Press { Station = station, Tick = Now, Thing = Find.UniqueIDsManager.GetNextThingID(), Condition = Find.UniqueIDsManager.GetNextGameConditionID() });
        }

        private static string Key(string station, CellRect area) => station + ":" + area.minX + "," + area.minZ + "," + area.maxX + "," + area.maxZ;

        internal static void Remember(Map map, string station, CellRect area)
        {
            SameGame();
            if (!Pictures.ContainsKey(Key(station, area))) Pictures[Key(station, area)] = Look(map, station, area);
        }

        /// <summary>Take the picture of this station (null: of every station of the map) again, as it stands now. Returns how many.</summary>
        internal static int Again(Map map, string station)
        {
            SameGame();
            var which = Pictures.Where(p => p.Value.MapId == map.uniqueID && (station == null || p.Value.Station == station)).ToList();
            foreach (var p in which) Pictures[p.Key] = Look(map, p.Value.Station, p.Value.Area);
            return which.Count;
        }

        private static Picture Look(Map map, string station, CellRect area)
        {
            var w = map.weatherManager;
            var pic = new Picture
            {
                MapId = map.uniqueID, Station = station, Area = area, Mark = Find.UniqueIDsManager.GetNextThingID(), Tick = Now,
                Weather = w.curWeather, LastWeather = w.lastWeather, WeatherAge = w.curWeatherAge,
                Conditions = new HashSet<GameCondition>(map.gameConditionManager.ActiveConditions)
            };
            foreach (Thing t in On(map, area))
                if (!(t is Mote) && t.def.category != ThingCategory.Projectile && !(t is Fire f && f.parent != null)) pic.Things.Add(Keep(t, pic.All));
            foreach (IntVec3 c in area) pic.Cells[c] = Read(map, c);
            return pic;
        }

        private static List<Thing> On(Map map, CellRect area) => area.Cells.SelectMany(c => map.thingGrid.ThingsListAtFast(c)).Distinct().ToList();

        private static Ground Read(Map map, IntVec3 c) => new Ground
        {
            Top = map.terrainGrid.TopTerrainAt(c), Under = map.terrainGrid.UnderTerrainAt(c), Foundation = map.terrainGrid.FoundationAt(c),
            Temp = map.terrainGrid.TempTerrainAt(c), Color = map.terrainGrid.colorGrid[map.cellIndices.CellToIndex(c)], Roof = map.roofGrid.RoofAt(c),
            Snow = map.snowGrid.GetDepth(c), Sand = map.sandGrid?.GetDepth(c) ?? 0f, Polluted = map.pollutionGrid.IsPolluted(c), Gas = map.gasGrid.GetDirect(c)
        };

        private static IEnumerable<ThingOwner> Holds(Thing t)
        {
            if (t is Pawn p)
            {
                if (p.equipment != null) yield return p.equipment.GetDirectlyHeldThings();
                if (p.apparel != null) yield return p.apparel.GetDirectlyHeldThings();
                if (p.inventory != null) yield return p.inventory.innerContainer;
                yield break;
            }
            if (t is IThingHolder h && h.GetDirectlyHeldThings() is ThingOwner own) yield return own;
            if (t is ThingWithComps tc)
                foreach (ThingComp c in tc.AllComps)
                    if (c is IThingHolder ch && ch.GetDirectlyHeldThings() is ThingOwner o) yield return o;
        }

        private static Kept Keep(Thing t, HashSet<Thing> all)
        {
            all.Add(t);
            var k = new Kept { Thing = t, Cell = t.Position, Rot = t.Rotation, Stack = t.stackCount, Hp = t.HitPoints, Faction = t.Faction };
            CompForbiddable forbid = t.TryGetComp<CompForbiddable>();
            if (forbid != null) k.Forbidden = forbid.Forbidden;
            if (t is Plant plant) { k.Growth = plant.Growth; k.Age = plant.Age; k.Unlit = FUnlit?.GetValue(plant); k.Leafless = FLeafless?.GetValue(plant); }
            if (t is Filth filth) k.Thickness = filth.thickness;
            if (t is Fire fire) k.FireSize = fire.fireSize;
            k.Rot01 = t.TryGetComp<CompRottable>()?.RotProgress ?? -1f;
            k.Fuel = t.TryGetComp<CompRefuelable>()?.Fuel ?? -1f;
            k.Energy = t.TryGetComp<CompPowerBattery>()?.StoredEnergy ?? -1f;
            k.Switch = t.TryGetComp<CompFlickable>()?.SwitchIsOn;
            k.Owners = t.TryGetComp<CompAssignableToPawn>()?.AssignedPawnsForReading.ToList();
            k.Inside = Holds(t).SelectMany(o => o).Select(i => Keep(i, all)).ToList();
            if (t is Pawn who)
                foreach (Kept i in k.Inside) i.Slot = who.apparel?.Contains(i.Thing) == true ? 'w' : who.equipment?.Contains(i.Thing) == true ? 'e' : 'i';
            if (t is Pawn p)
            {
                k.Dead = p.Dead;
                k.Drafted = p.Drafted;
                k.Hediffs = p.health.hediffSet.hediffs.Select(h => new KeyValuePair<Hediff, float>(h, h.Severity)).ToList();
                k.Needs = p.needs?.AllNeeds.ToDictionary(n => n.def, n => n.CurLevel);
                k.Memories = p.needs?.mood?.thoughts.memories.Memories.Select(m => new KeyValuePair<Thought_Memory, int>(m, m.age)).ToList();
            }
            return k;
        }

        // ------------------------------------------------------------------------------------------------ back

        /// <summary>A thing that is nowhere: not on a map, not held, not destroyed. A mod keeps it in a list of its own.</summary>
        private static bool Limbo(Thing t) => !Loose.Contains(t) && !t.Spawned && !t.Destroyed && t.holdingOwner == null && !(t is Pawn p && p.IsWorldPawn());

        private static bool InPlace(Kept k, Map map) =>
            k.Thing.Spawned && k.Thing.Map == map && k.Thing.Position == k.Cell && (k.Thing is Pawn || k.Thing.Rotation == k.Rot);

        private static void Detach(Thing t)
        {
            if (t is Pawn p && p.GetCaravan() != null) p.GetCaravan().RemovePawn(p);
            if (t.Spawned) t.DeSpawn();
            t.holdingOwner?.Remove(t);
            Loose.Add(t);
        }

        internal static string Restore(Map map, string station, CellRect area, out string notBack)
        {
            notBack = null;
            SameGame();
            if (!Pictures.TryGetValue(Key(station, area), out Picture pic)) return "nobody remembered how this station stood";
            var gaps = new List<string>();
            if (FUnlit == null || FLeafless == null || FFuel == null || FEnergy == null || FSeverity == null) gaps.Add("a value whose field the game renamed");
            int removed = 0;
            Loose.Clear();

            // 1. everybody and everything of the station that is somewhere else leaves that place; the dead live again
            foreach (Kept k in pic.Things) Gather(k, map, gaps);
            // 2. what came since goes
            removed += Clear(map, pic);
            // 3. the ground, without roofs: a roof stands on walls
            foreach (var c in pic.Cells) Floor(map, c.Key, c.Value);
            // 4. the things, the walls first and the people last
            foreach (Kept k in pic.Things.OrderBy(Turn)) Place(k, map, pic, gaps);
            foreach (Kept k in pic.Things.Where(k => k.Owners != null))
                foreach (Pawn p in k.Owners.Where(p => !p.Dead && !p.Destroyed))
                {
                    var comp = k.Thing.TryGetComp<CompAssignableToPawn>();
                    if (comp != null && !comp.AssignedPawnsForReading.Contains(p)) comp.TryAssignPawn(p);
                }
            foreach (var c in pic.Cells) Above(map, c.Key, c.Value);
            // what fell out of a thing that went (the wood of a tree, the leavings of a wall) came while this ran
            for (int pass = 0, n = 1; pass < 3 && n > 0; pass++) removed += n = Clear(map, pic);
            map.roofCollapseBuffer.CellsMarkedToCollapse.RemoveAll(c => area.Contains(c));
            // 5. the sky
            Sky(map, pic);
            Loose.Clear();

            List<Kept> off = pic.Things.Where(k => !InPlace(k, map)).ToList();
            int wrong = off.Count;
            if (wrong > 0 && gaps.Count == 0) gaps.Add(string.Join(", ", off.Take(5).Select(k => k.Thing.LabelNoCount).Distinct()) + (wrong > 5 ? " and " + (wrong - 5) + " more" : "") + " (the game would not put " + (wrong == 1 ? "it" : "them") + " back)");
            notBack = gaps.Count == 0 ? null : string.Join("; ", gaps.Distinct());
            pic.Last = "tick " + Now + ": " + (pic.Things.Count - wrong) + " of " + pic.Things.Count + " things in place, " + removed + " new things removed" + (notBack == null ? "" : "; not back: " + notBack);
            return null;
        }

        private static int Turn(Kept k) => k.Thing is Pawn ? 5 : k.Thing is Fire ? 4 : k.Thing is Filth ? 3 : k.Thing is Plant ? 2 : k.Thing.def.category == ThingCategory.Building ? 0 : 1;

        private static void Gather(Kept k, Map map, List<string> gaps)
        {
            Thing t = k.Thing;
            if (t is Pawn p && !k.Dead)
            {
                if (p.Discarded) return;
                if (p.Dead)
                {
                    if (!ResurrectionUtility.TryResurrect(p, new ResurrectionParams { dontSpawn = true, noLord = true }))
                    {
                        gaps.Add(p.LabelShort);
                        return;
                    }
                    Loose.Add(p);
                }
            }
            if (!t.Destroyed && !Limbo(t) && !InPlace(k, map) && !(t is Pawn w && w.Spawned && w.Map == map)) Detach(t);
            foreach (Kept i in k.Inside)
                if (!i.Thing.Destroyed && !Limbo(i.Thing) && !Holds(t).Contains(i.Thing.holdingOwner)) Detach(i.Thing);
        }

        private static int Clear(Map map, Picture pic)
        {
            bool Ours(Thing t) => t.thingIDNumber < pic.Mark || Pictures.Values.Any(o => o.All.Contains(t));
            bool Brought(Thing t) => Core.Brought(Presses, pic.Station, t.spawnedTick, t.thingIDNumber);
            var gone = new HashSet<Thing>();
            CellRect near = pic.Area.ExpandedBy(FireReach);
            foreach (Thing t in map.listerThings.ThingsOfDef(ThingDefOf.Fire))
                if (!Ours(t) && (near.Contains(t.Position) || Brought(t))) gone.Add(t);
            foreach (Thing t in On(map, pic.Area))
                if (!Ours(t) && !(t is Pawn) && !(t is Mote) && !(t is Corpse dead && dead.InnerPawn != null && Ours(dead.InnerPawn))) gone.Add(t);
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
                if (!Ours(p) && p.Faction != Faction.OfPlayer && Brought(p)) gone.Add(p);
            foreach (Thing t in map.listerThings.ThingsInGroup(ThingRequestGroup.Corpse))
                if (!Ours(t) && Brought(t) && t is Corpse c && c.InnerPawn != null && !Ours(c.InnerPawn)) gone.Add(t);
            foreach (Thing t in gone)
            {
                if (t.Destroyed) continue;
                if (!(t is Corpse))          // an older thing inside a new one (a crate that the wind carries) is put down, not destroyed with it
                    foreach (Thing old in Holds(t).SelectMany(o => o).Where(Ours).ToList())
                    {
                        Detach(old);
                        GenPlace.TryPlaceThing(old, t.Position, map, ThingPlaceMode.Near);
                    }
                t.Destroy();
            }
            return gone.Count;
        }

        private static void Floor(Map map, IntVec3 c, Ground g)
        {
            TerrainGrid grid = map.terrainGrid;
            Ground now = Read(map, c);
            if (now.Top != g.Top || now.Under != g.Under || now.Foundation != g.Foundation || now.Temp != g.Temp)
            {
                if (now.Temp != null) grid.RemoveTempTerrain(c, false, true);
                if (grid.UnderTerrainAt(c) != null) grid.RemoveTopLayer(c, false);
                if (now.Foundation != g.Foundation)
                {
                    if (now.Foundation != null) grid.RemoveFoundation(c, false);
                    if (g.Foundation != null) grid.SetFoundation(c, g.Foundation);
                }
                grid.SetTerrain(c, g.Top);
                if (g.Under != null && grid.UnderTerrainAt(c) != g.Under) grid.SetUnderTerrain(c, g.Under);
                if (g.Temp != null) grid.SetTempTerrain(c, g.Temp);
            }
            if (grid.colorGrid[map.cellIndices.CellToIndex(c)] != g.Color) grid.SetTerrainColor(c, g.Color);
            if (now.Polluted != g.Polluted) map.pollutionGrid.SetPolluted(c, g.Polluted, true);
        }

        private static void Above(Map map, IntVec3 c, Ground g)
        {
            if (map.roofGrid.RoofAt(c) != g.Roof) map.roofGrid.SetRoof(c, g.Roof);
            if (map.snowGrid.GetDepth(c) != g.Snow) { map.snowGrid.SetDepth(c, g.Snow); map.snowGrid.MakeMeshDirty(c); }
            if (map.sandGrid != null && map.sandGrid.GetDepth(c) != g.Sand) { map.sandGrid.SetDepth(c, g.Sand); map.sandGrid.MakeMeshDirty(c); }
            if (map.gasGrid.GetDirect(c) != g.Gas) map.gasGrid.SetDirect(c, g.Gas);
        }

        private static Thing CopyOf(Kept k)
        {
            Thing old = k.Thing, t = ThingMaker.MakeThing(old.def, old.Stuff);
            if (old.TryGetQuality(out QualityCategory q)) t.TryGetComp<CompQuality>()?.SetQuality(q, null);
            if (old.TryGetComp<CompColorable>() is CompColorable col && col.Active) t.SetColor(col.Color, false);
            return t;
        }

        /// <summary>The object itself, ready to be spawned or held: revived when it was destroyed, a copy when a mod keeps it. False: gone.</summary>
        private static bool Ready(Kept k, Picture pic, bool copy, List<string> gaps)
        {
            Thing t = k.Thing;
            if (t is Pawn p)
            {
                if (p.Discarded || p.Dead != k.Dead || !p.Destroyed && Limbo(p)) { gaps.Add(p.LabelShort); return false; }
                if (p.Destroyed) p.ForceSetStateToUnspawned();
                if (!p.Dead) PawnComponentsUtility.CreateInitialComponents(p);
            }
            else if (copy || Limbo(t))
            {
                string name = t.LabelNoCount;
                k.Thing = CopyOf(k);
                pic.All.Add(k.Thing);
                if (!copy) gaps.Add(name + " itself (the mod keeps it; a copy stands there)");
                foreach (Kept i in k.Inside) Hold(i, k.Thing, pic, true, gaps);
                return true;
            }
            else if (t.Destroyed) t.ForceSetStateToUnspawned();
            t.stackCount = k.Stack;
            if (t.def.useHitPoints) t.HitPoints = k.Hp;
            return true;
        }

        private static void Hold(Kept k, Thing holder, Picture pic, bool copy, List<string> gaps)
        {
            if (!copy && !k.Thing.Destroyed && Holds(holder).Contains(k.Thing.holdingOwner)) { Values(k); return; }
            if (!Ready(k, pic, copy, gaps)) return;
            Detach(k.Thing);
            bool held;
            if (k.Slot == 'w' && holder is Pawn p && p.apparel != null && k.Thing is Apparel worn)
            {
                p.apparel.Wear(worn, false);
                held = worn.Wearer == p;
            }
            else if (k.Slot == 'e' && holder is Pawn e && e.equipment != null && k.Thing is ThingWithComps arm)
            {
                e.equipment.AddEquipment(arm);
                held = true;
            }
            else held = holder is Pawn b ? b.inventory != null && b.inventory.innerContainer.TryAdd(k.Thing, false) : Holds(holder).Any(o => o.TryAdd(k.Thing, false));
            if (!held) gaps.Add(k.Thing.LabelNoCount + " inside " + holder.LabelShort);
            else Values(k);
        }

        private static void Place(Kept k, Map map, Picture pic, List<string> gaps)
        {
            Thing t = k.Thing;
            bool pawn = t is Pawn;
            if (!InPlace(k, map))
            {
                if (pawn && t.Spawned && t.Map == map) t.Position = k.Cell;
                else
                {
                    if (t.Spawned) Detach(t);
                    if (!Ready(k, pic, false, gaps)) return;
                    t = k.Thing;
                    if (!(t is Pawn)) Contents(k, t, pic, gaps);       // a packed thing draws what it holds
                    GenSpawn.Spawn(t, k.Cell, map, k.Rot, WipeMode.VanishOrMoveAside);
                    if (!t.Spawned) { gaps.Add(t.LabelNoCount); return; }
                }
            }
            if (t is Pawn p) Person(k, p, pic, gaps);
            else Contents(k, t, pic, gaps);
            Values(k);
        }

        /// <summary>What a thing holds: what was put in since goes out, what was in it goes in again.</summary>
        private static void Contents(Kept k, Thing t, Picture pic, List<string> gaps)
        {
            foreach (ThingOwner own in Holds(t).ToList())
                foreach (Thing extra in own.Where(i => !k.Inside.Any(o => o.Thing == i)).ToList())
                {
                    own.Remove(extra);
                    if (extra.thingIDNumber >= pic.Mark && !pic.All.Contains(extra) && !(extra is Pawn)) extra.Destroy();
                    else if (!pic.Things.Any(o => o.Thing == extra) && t.SpawnedOrAnyParentSpawned) GenPlace.TryPlaceThing(extra, t.PositionHeld, t.MapHeld, ThingPlaceMode.Near);
                }
            foreach (Kept i in k.Inside) Hold(i, t, pic, false, gaps);
        }

        private static void Values(Kept k)
        {
            Thing t = k.Thing;
            if (t is Pawn) return;
            if (t.Faction != k.Faction) t.SetFaction(k.Faction);
            bool dirty = t.stackCount != k.Stack;
            if (dirty)
            {
                t.stackCount = k.Stack;
                if (t.Spawned) t.Map.listerMergeables.Notify_ThingStackChanged(t);
            }
            if (t.def.useHitPoints && t.HitPoints != k.Hp)
            {
                int was = t.HitPoints;
                t.HitPoints = k.Hp;
                if (t is Building b && b.Spawned)
                {
                    BuildingsDamageSectionLayerUtility.Notify_BuildingHitPointsChanged(b, was);
                    b.Map.listerBuildingsRepairable.Notify_BuildingRepaired(b);
                }
            }
            if (k.Forbidden != null && t.TryGetComp<CompForbiddable>() is CompForbiddable f && f.Forbidden != k.Forbidden) f.Forbidden = k.Forbidden.Value;
            if (t is Plant plant)
            {
                dirty |= Math.Abs(plant.Growth - k.Growth) > 0.01f || !Equals(FLeafless?.GetValue(plant), k.Leafless);
                plant.Growth = k.Growth;
                plant.Age = k.Age;
                FUnlit?.SetValue(plant, k.Unlit);
                FLeafless?.SetValue(plant, k.Leafless);
            }
            if (t is Filth filth && filth.thickness != k.Thickness) { filth.thickness = k.Thickness; dirty = true; }
            if (t is Fire fire) fire.fireSize = k.FireSize;
            if (k.Rot01 >= 0f && t.TryGetComp<CompRottable>() is CompRottable rot) rot.RotProgress = k.Rot01;
            if (k.Fuel >= 0f && t.TryGetComp<CompRefuelable>() is CompRefuelable fuel) FFuel?.SetValue(fuel, k.Fuel);
            if (k.Energy >= 0f && t.TryGetComp<CompPowerBattery>() is CompPowerBattery battery) FEnergy?.SetValue(battery, k.Energy);
            if (k.Switch != null && t.TryGetComp<CompFlickable>() is CompFlickable flick && flick.SwitchIsOn != k.Switch) flick.SwitchIsOn = k.Switch.Value;
            if (dirty && t.Spawned) t.DirtyMapMesh(t.Map);
        }

        private static void Person(Kept k, Pawn p, Picture pic, List<string> gaps)
        {
            if (p.Dead) return;
            p.MentalState?.RecoverFromState();
            p.stances?.CancelBusyStanceHard();
            p.stances?.stunner?.StopStun();
            p.jobs?.StopAll();
            if (p.carryTracker?.CarriedThing != null) p.carryTracker.TryDropCarriedThing(p.Position, ThingPlaceMode.Near, out _);
            p.Notify_Teleported();
            p.Rotation = k.Rot;
            if (p.Faction != k.Faction) p.SetFaction(k.Faction);

            List<Hediff> has = p.health.hediffSet.hediffs;
            foreach (Hediff h in has.Where(h => !k.Hediffs.Any(o => o.Key == h)).ToList())
                if (has.Contains(h)) p.health.RemoveHediff(h);
            foreach (var h in k.Hediffs)
            {
                if (!has.Contains(h.Key)) has.Add(h.Key);
                FSeverity?.SetValue(h.Key, h.Value);
            }
            p.health.Notify_HediffChanged(null);
            Contents(k, p, pic, gaps);
            if (p.needs != null && k.Needs != null)
                foreach (Need n in p.needs.AllNeeds)
                    if (k.Needs.TryGetValue(n.def, out float level)) n.CurLevel = level;
            if (p.needs?.mood != null && k.Memories != null)
            {
                List<Thought_Memory> memories = p.needs.mood.thoughts.memories.Memories;
                memories.Clear();
                foreach (var m in k.Memories) { m.Key.age = m.Value; memories.Add(m.Key); }
            }
            if (p.drafter != null && p.Drafted != k.Drafted) p.drafter.Drafted = k.Drafted;
            p.Drawer.renderer.SetAllGraphicsDirty();
        }

        private static void Sky(Map map, Picture pic)
        {
            foreach (GameCondition c in map.gameConditionManager.ActiveConditions.ToList())
            {
                if (pic.Conditions.Contains(c) || !Core.Brought(Presses, pic.Station, c.startTick, c.uniqueID, true) || JawaBenchCalm.OwnsWeather(c) || JawaBenchCalmProfile.OwnsWeather(c)) continue;
                c.suppressEndMessage = true;
                c.End();
            }
            WeatherManager w = map.weatherManager;
            if (w.curWeather == pic.Weather && w.lastWeather == pic.LastWeather) return;
            if (w.curWeather != pic.Weather) w.TransitionTo(pic.Weather);
            w.lastWeather = pic.LastWeather;
            w.curWeatherAge = pic.WeatherAge;
            w.ResetSkyTargetLerpCache();
        }

        internal static object Read() => Pictures.Values.Select(p => new
        {
            station = p.Station, area = new[] { p.Area.minX, p.Area.minZ, p.Area.maxX, p.Area.maxZ }, tick = p.Tick, things = p.Things.Count, people = p.Things.Count(k => k.Thing is Pawn), lastReset = p.Last
        }).ToList();
    }
}
