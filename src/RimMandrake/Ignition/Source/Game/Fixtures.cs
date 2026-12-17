// Test fixtures (dev-only buildables, Defs/Fixtures/). Each registers through the PUBLIC entry point of its contract
// (design/concepts/Ignition/contracts.md), so a scene drives the mod with a placed thing and never with a live write.
// One comp class serves every fixture; its props name the kind and the parameters of the row in runtime_surface.md.
using System;
using System.Collections;
using System.Collections.Generic;
using System.Reflection;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public class FixtureWindSegment
    {
        public int from;
        public int to = -1;
        public float strength;
        public float strengthTo = -1f;
        public float bearing;
    }

    public class FixtureAmountSegment
    {
        public int from;
        public int to = -1;
        public float amount;
    }

    public class CompProperties_IgnitionFixture : CompProperties
    {
        public string kind;
        public List<FixtureWindSegment> segments;
        public float bearing;
        public SmokeMaterialKind material = SmokeMaterialKind.OrdinaryFire;
        public SmokeLayer layer = SmokeLayer.Head;
        public float amount = 1f;
        public float heat = 1f;
        public List<FixtureAmountSegment> schedule;
        // the rect the fixture acts on: (dx, dz) offset of its south-west corner from the fixture, w x h; centred: around the fixture
        public int dx;
        public int dz;
        public int w = 1;
        public int h = 1;
        public bool centred = true;
        public int shiftAt = -1;
        public int shiftCells;
        public string gas;
        public int releaseTicks = 60;
        public DeckKind deck = DeckKind.Grated;
        public int delay;
        public int period = 250;
        public bool wet;
        public bool submerged;
        public bool floating;
        public bool inert;
        public float radius = 2f;
        public bool surface;
        public bool undeclared;

        public CompProperties_IgnitionFixture() { compClass = typeof(RM_CompAirFixture); }
    }

    public partial class RM_CompAirFixture : ThingComp
    {
        private int startTick = -1;
        private bool done;
        private int shifted;

        public CompProperties_IgnitionFixture Props => (CompProperties_IgnitionFixture)props;
        private RM_IgnitionMapComponent M => RM_IgnitionMapComponent.Of(parent.Map);
        private string Id => parent.ThingID;
        private int Rel => Find.TickManager.TicksGame - startTick;

        /// <summary>Stage-build helper (walk_dense_stage.py via jawa/static_call): despawn non-pawn mapgen things
        /// whose def.destroyable is false (e.g. SteamGeyser) that jawa/clear_area cannot destroy.</summary>
        public static int DespawnUndestroyablesForStage(Map map)
        {
            if (map == null || map.listerThings == null) return 0;
            var snapshot = new List<Thing>(map.listerThings.AllThings);
            int removed = 0;
            for (int i = 0; i < snapshot.Count; i++)
            {
                Thing t = snapshot[i];
                if (t == null || !t.Spawned || t is Pawn) continue;
                if (t.def == null || t.def.destroyable) continue;
                t.DeSpawn(DestroyMode.Vanish);
                removed++;
            }
            return removed;
        }

        /// <summary>Stage-build helper (walk_dense_stage.py via jawa/static_call): clear ghost mapgen natural-pond
        /// bodies and dry bed hollows recorded by FlowWorks' RM_MapComponent_Excavation before stage_map.make flattened
        /// the terrain to Granite_Rough (walk_look_arrival_1 Run 13 Station 4 Red sky: ghost pond Body 1 drew a black
        /// depth rim at z=76, x=148..152). Uses reflection so Ignition keeps zero compile-time dependency on FlowWorks;
        /// returns 0 when FlowWorks is absent or already clean.</summary>
        public static int ClearForeignStageBedsForStage(Map map)
        {
            if (map == null || map.components == null) return 0;
            const BindingFlags Flags = BindingFlags.Instance | BindingFlags.NonPublic | BindingFlags.Public;
            object ex = null;
            for (int i = 0; i < map.components.Count; i++)
            {
                object c = map.components[i];
                if (c != null && c.GetType().FullName == "RimMandrake.FlowWorks.RM_MapComponent_Excavation")
                {
                    ex = c;
                    break;
                }
            }
            if (ex == null) return 0;
            Type t = ex.GetType();
            int cleared = 0;
            object stock = t.GetField("stock", Flags)?.GetValue(ex);
            if (stock != null)
            {
                Type st = stock.GetType();
                if (st.GetField("bodies", Flags)?.GetValue(stock) is IList bodies && bodies.Count > 0)
                {
                    cleared += bodies.Count;
                    bodies.Clear();
                }
                if (st.GetField("cellToBody", Flags)?.GetValue(stock) is IDictionary c2b && c2b.Count > 0)
                {
                    cleared += c2b.Count;
                    c2b.Clear();
                }
                if (st.GetField("byId", Flags)?.GetValue(stock) is IDictionary byId && byId.Count > 0)
                {
                    cleared += byId.Count;
                    byId.Clear();
                }
                FieldInfo fDirty = st.GetField("indexDirty", Flags);
                if (fDirty != null && fDirty.FieldType == typeof(bool)) fDirty.SetValue(stock, false);
            }
            string[] byteGrids = { "bedGrid", "bedRecord" };
            for (int g = 0; g < byteGrids.Length; g++)
            {
                if (t.GetField(byteGrids[g], Flags)?.GetValue(ex) is byte[] arr)
                {
                    int nz = 0;
                    for (int k = 0; k < arr.Length; k++) if (arr[k] != 0) nz++;
                    if (nz > 0)
                    {
                        cleared += nz;
                        Array.Clear(arr, 0, arr.Length);
                    }
                }
            }
            FieldInfo fCount = t.GetField("bedCellCount", Flags);
            if (fCount != null && fCount.GetValue(ex) is int bc && bc != 0)
            {
                cleared += bc;
                fCount.SetValue(ex, 0);
            }
            string[] dicts = { "originalTerrain", "sunkFloor", "pondMudSince", "detachedBedCells" };
            for (int d = 0; d < dicts.Length; d++)
            {
                if (t.GetField(dicts[d], Flags)?.GetValue(ex) is IDictionary dict && dict.Count > 0)
                {
                    cleared += dict.Count;
                    dict.Clear();
                }
            }
            if (cleared > 0)
            {
                t.GetMethod("BumpClimbGeneration", Flags, null, Type.EmptyTypes, null)?.Invoke(ex, null);
                map.mapDrawer?.RegenerateEverythingNow();
            }
            return cleared;
        }

        public List<IntVec3> Rect(int shift = 0, Map onMap = null)
        {
            var cells = new List<IntVec3>();
            IntVec3 o = parent.Position;
            IntVec3 f = parent.Rotation.FacingCell * shift;
            int x0 = Props.centred ? o.x - Props.w / 2 : o.x + Props.dx;
            int z0 = Props.centred ? o.z - Props.h / 2 : o.z + Props.dz;
            for (int z = 0; z < Props.h; z++)
                for (int x = 0; x < Props.w; x++)
                {
                    var c = new IntVec3(x0 + x + f.x, 0, z0 + z + f.z);
                    if (c.InBounds(onMap ?? parent.Map)) cells.Add(c);
                }
            return cells;
        }

        public override void PostSpawnSetup(bool respawningAfterLoad)
        {
            base.PostSpawnSetup(respawningAfterLoad);
            if (startTick < 0) startTick = Find.TickManager.TicksGame;
            Register(respawningAfterLoad);
        }

        public override void PostDeSpawn(Map map, DestroyMode mode = DestroyMode.Vanish)
        {
            base.PostDeSpawn(map, mode);
            RM_IgnitionMapComponent m = RM_IgnitionMapComponent.Of(map);
            if (m == null) return;
            m.UnregisterWeatherForcing(Id);
            m.UnregisterPrevailingBearing(Id);
            m.UnregisterSmokeSource(Id);
            m.UnregisterHeatSource(Id);
            m.UnregisterAshFall(Id);
            m.UnregisterShade(Id);
            if (Props.kind == "Deck" || Props.kind == "DeckSpill") m.UnregisterDeck(Rect(0, map));   // parent.Map is null once despawned
        }

        private void Register(bool afterLoad)
        {
            RM_IgnitionMapComponent m = M;
            if (m == null) return;
            switch (Props.kind)
            {
                case "WindForcing":
                    var segs = new List<WindForcingSegment>();
                    foreach (FixtureWindSegment s in Props.segments ?? new List<FixtureWindSegment>())
                        segs.Add(new WindForcingSegment(s.from, s.to, s.strength, s.strengthTo >= 0 ? s.strengthTo : s.strength, s.bearing));
                    m.RegisterWeatherForcing(Id, segs, startTick);
                    applied = true;
                    break;
                case "Prevailing":
                    m.RegisterPrevailingBearing(Id, Props.bearing);
                    applied = true;
                    break;
                case "SmokeSource":
                    RegisterSmoke(m);
                    applied = true;
                    break;
                case "Roof":
                    if (!afterLoad)
                        foreach (IntVec3 c in Rect()) parent.Map.roofGrid.SetRoof(c, RoofDefOf.RoofConstructed);
                    applied = true;
                    break;
                case "ShadeCanopy":
                    // a parasol-like canopy: shade with no roof (no Direct Sun below; the air stays outdoor air)
                    m.RegisterShade(Id, Rect());
                    applied = true;
                    break;
                case "SmokyWeather":
                    // the nominal smoky-weather trigger of sc_red_sun's control: Ignition's sky reads the actual smoke
                    // only, so holding this trigger changes nothing by design
                    applied = true;
                    break;
                case "Deck":
                    m.RegisterDeck(Rect(), Props.deck);
                    applied = true;
                    break;
                case "DeckSpill":
                    // a fuel-less deck over a dry declared spill (the spill lies below the deck)
                    m.RegisterDeck(Rect(), Props.deck);
                    foreach (IntVec3 c in Rect()) m.DeclareSpill(c, false, false);
                    applied = true;
                    break;
                case "HeatSource":
                    m.RegisterHeatSource(new DeclaredHeatSource
                    {
                        Id = Id, Cells = Rect(), Heat = Props.heat, Surface = Props.surface,
                        UntilTick = Props.delay > 0 ? startTick + Props.delay : -1,
                    });
                    applied = true;
                    break;
                case "AshPlume":
                case "AshFall":
                    // a point column at the fixture's cell (until +delay when set), or a storm over the whole map
                    m.RegisterAshFall(new DeclaredAshFall
                    {
                        Id = Id, Cell = parent.Position, MapWide = Props.kind == "AshFall", Amount = Props.amount,
                        UntilTick = Props.delay > 0 ? startTick + Props.delay : -1,
                    });
                    applied = true;
                    break;
                case "Blast":
                    // one notice, sent twice with one identity (the handler takes it once)
                    if (!afterLoad && !done)
                    {
                        var n = new BlastNotice { Id = "fixture:" + Id, Center = parent.Position, Radius = Props.radius, Hot = Props.heat > 0f };
                        m.SubmitBlast(n);
                        m.SubmitBlast(n);
                        done = true;
                    }
                    applied = true;
                    break;
                case "VanillaBomb":
                    // a vanilla Bomb explosion (GenExplosion.DoExplosion) of `radius` and damage `amount` at its cell, once:
                    // every mod that hears Explosion.StartExplosion hears it (sc_each_effect_once)
                    if (!afterLoad && !done)
                    {
                        GenExplosion.DoExplosion(parent.Position, parent.Map, Props.radius, DamageDefOf.Bomb, null,
                                                 (int)Math.Round(Props.amount));
                        done = true;
                    }
                    applied = true;
                    break;
                case "CameraHere":
                    // the camera jumps to its cell (a mod that draws only in view, such as Explosive Knockback's show,
                    // sees what is staged there); a look aid, never a reading
                    if (!afterLoad && !done)
                    {
                        if (Find.CurrentMap == parent.Map) Find.CameraDriver.JumpToCurrentMapLoc(parent.Position);
                        done = true;
                    }
                    applied = true;
                    break;
                case "LiquidFlash":
                    // a declared flammable liquid pool on its cell, flashed once with a fresh event identity
                    if (!afterLoad && !done)
                    {
                        m.DeclareSpill(parent.Position, false, false);
                        m.SubmitFlash("fixture:" + Id, new List<IntVec3> { parent.Position }, FlashKind.FlammableLiquid, "liquid_flash");
                        done = true;
                    }
                    applied = true;
                    break;
                case "GasFlash":
                    // a declared combustible gas cloud of `radius` at its cell, flashed once with a fresh event identity
                    if (!afterLoad && !done)
                    {
                        m.SubmitFlash("fixture:" + Id, GenRadial.RadialCellsAround(parent.Position, Props.radius, true),
                                      FlashKind.CombustibleGas, "gas_flash");
                        done = true;
                    }
                    applied = true;
                    break;
                case "InertGasSpark":
                    // an UNDECLARED gas cloud (native RotStink, which declares no flammability) of `radius`; the spark comes at +delay
                    if (!afterLoad && !done)
                        foreach (IntVec3 c in GenRadial.RadialCellsAround(parent.Position, Props.radius, true))
                            if (c.InBounds(parent.Map)) GasUtility.AddGas(c, parent.Map, GasType.RotStink, 120);
                    applied = true;
                    break;
                case "SandCache":
                    // vanilla sand 1.0 on its 3 x 3, and the loose stack directly north buried through Moving Dunes' public burial
                    if (!afterLoad && !done)
                    {
                        foreach (IntVec3 c in Rect()) parent.Map.sandGrid?.SetDepth(c, 1f);
                        IntVec3 north = parent.Position + IntVec3.North;
                        if (north.InBounds(parent.Map))
                        {
                            var loose = new List<Thing>();
                            foreach (Thing th in north.GetThingList(parent.Map)) if (th.def.category == ThingCategory.Item) loose.Add(th);
                            RM_DunesAdapter.Bury(north, parent.Map, loose, 1f);
                        }
                        done = true;
                    }
                    applied = true;
                    break;
                case "BlastReplay":
                    if (!afterLoad && !done)
                    {
                        m.ReplayLastHotBlast();
                        done = true;
                    }
                    applied = true;
                    break;
                case "Soak":
                    if (!afterLoad) foreach (IntVec3 c in Rect()) m.WetCell(c, 1f);
                    applied = true;
                    break;
                case "Rain":
                    HoldRain();
                    applied = true;
                    break;
                case "OutsideHome":
                    ClearHome();
                    applied = true;
                    break;
                case "ForbidDoors":
                    if (ForbidDoors()) applied = true;
                    break;
                case "PackItems":
                    if (!afterLoad && PackItems()) applied = true;
                    break;
                case "Spill":
                    foreach (IntVec3 c in Rect()) m.DeclareSpill(c, Props.inert, Props.floating);
                    if (Props.submerged) foreach (IntVec3 c in Rect()) m.DeclareSubmerged(c, true);
                    if (Props.wet && !afterLoad) foreach (IntVec3 c in Rect()) m.WetCell(c, 1f);
                    applied = true;
                    break;
                case "LightningFire":
                    if (!afterLoad && !done)
                    {
                        done = m.TryIgnite(parent.Position, "lightning", null);
                    }
                    applied = true;
                    break;
                case "HungryColonist":
                    if (!afterLoad && !done)
                    {
                        Pawn hp = parent.Position.GetFirstPawn(parent.Map);
                        if (hp != null && hp.needs?.food != null)
                        {
                            hp.needs.food.CurLevelPercentage = 0.08f;
                            done = true;
                        }
                        Area_Home home = parent.Map.areaManager.Home;
                        if (home != null)
                            foreach (IntVec3 c in Rect()) home[c] = true;
                    }
                    applied = true;
                    break;
            }
        }

        /// <summary>The map's weather is vanilla Rain from placement to +delay (the native weather manager's own state, so
        /// Ignition and vanilla read it as ordinary rain); after +delay the native weather decider takes over again.</summary>
        private void HoldRain()
        {
            if (Rel >= Props.delay) return;
            WeatherManager wm = parent.Map.weatherManager;
            WeatherDef rain = DefDatabase<WeatherDef>.GetNamedSilentFail("Rain");   // vanilla Data/Core WeatherDef
            if (rain == null) return;
            if (wm.curWeather != rain)
            {
                wm.lastWeather = rain;
                wm.curWeather = rain;
            }
            wm.curWeatherAge = 0;   // the decider starts the next weather only after the current one's age passes its duration
        }

        /// <summary>The fixture's rect is outside the player's home area: colonists do not fight fires there (vanilla's
        /// WorkGiver_FightFires only takes fires in the home area), so a scene holds that player choice still.</summary>
        private void ClearHome()
        {
            Area_Home home = parent.Map.areaManager.Home;
            if (home == null) return;
            foreach (IntVec3 c in Rect()) if (home[c]) home[c] = false;
        }

        /// <summary>The player's forbid on each door in the rect (vanilla CompForbiddable): a player pawn neither paths
        /// through nor opens a forbidden door (ForbidUtility.IsForbiddenToPass), so a scene holds a door shut against
        /// every colonist. -> whether a door stood in the rect.</summary>
        private bool ForbidDoors()
        {
            bool any = false;
            foreach (IntVec3 c in Rect())
            {
                Building_Door d = c.GetDoor(parent.Map);
                if (d == null) continue;
                d.SetForbidden(true, false);
                any = true;
            }
            return any;
        }

        /// <summary>Each loose item in the rect goes into the pack (vanilla Pawn_InventoryTracker) of the player's humanlike
        /// pawn standing in the rect, as a player's colonist carries a tool: a scene stages a pawn already holding its
        /// tool (FlowWorks' shovel rule reads the pack). -> whether an item went into a pack.</summary>
        private bool PackItems()
        {
            Pawn carrier = null;
            var items = new List<Thing>();
            foreach (IntVec3 c in Rect())
            {
                foreach (Thing t in c.GetThingList(parent.Map))
                {
                    if (t.def.category == ThingCategory.Item) items.Add(t);
                    else if (carrier == null && t is Pawn p && p.Faction == Faction.OfPlayer && p.RaceProps.Humanlike
                             && p.inventory != null) carrier = p;
                }
            }
            if (carrier == null || items.Count == 0) return false;
            bool any = false;
            foreach (Thing t in items)
            {
                t.DeSpawn();
                if (carrier.inventory.innerContainer.TryAdd(t)) any = true;
                else GenSpawn.Spawn(t, carrier.Position, parent.Map);
            }
            return any;
        }

        private void RegisterSmoke(RM_IgnitionMapComponent m)
        {
            var src = new DeclaredSmokeSource
            {
                Id = Id,
                Material = Props.material,
                Layer = Props.layer,
                Heat = Props.heat,
                AmountPerStep = CurrentAmount(),
                Cells = Rect(shifted),
            };
            m.RegisterSmokeSource(src);
        }

        private float CurrentAmount()
        {
            if (Props.schedule == null) return Props.amount;
            int rel = Rel;
            float a = 0f;
            foreach (FixtureAmountSegment s in Props.schedule)
                if (rel >= s.from && (s.to < 0 || rel < s.to)) a = s.amount;
            return a;
        }

        public override void CompTick()
        {
            base.CompTick();
            RM_IgnitionMapComponent m = M;
            if (m == null || !parent.Spawned) return;
            int rel = Rel;
            switch (Props.kind)
            {
                case "Rain":
                    if (parent.IsHashIntervalTick(250)) HoldRain();
                    break;
                case "OutsideHome":
                    if (parent.IsHashIntervalTick(250)) ClearHome();   // vanilla's auto home area grows round new buildings
                    break;
                case "ForbidDoors":
                    // every tick until a door stands in the rect (a staging batch may spawn the door after the fixture)
                    if ((!applied || parent.IsHashIntervalTick(250)) && ForbidDoors()) applied = true;
                    break;
                case "PackItems":
                    // every tick until the item went into a pack (a staging batch may spawn the pawn or the item later)
                    if (!applied && PackItems()) applied = true;
                    break;
                case "SmokeSource":
                    if (Props.shiftAt >= 0 && shifted == 0 && rel >= Props.shiftAt) shifted = Props.shiftCells;
                    if (parent.IsHashIntervalTick(30)) RegisterSmoke(m);
                    break;
                case "GasRelease":
                    if (releasedTick >= 0) break;
                    if (rel < Props.releaseTicks)
                    {
                        int per = Math.Max(1, (int)Math.Round(Props.amount / Math.Max(1, Props.releaseTicks)));
                        GasUtility.AddGas(parent.Position, parent.Map, GasTypeOf(Props.gas), per);
                        applied = true;
                    }
                    else releasedTick = Find.TickManager.TicksGame;
                    break;
                case "GasHold":
                    if (parent.IsHashIntervalTick(20))
                    {
                        GasType g = GasTypeOf(Props.gas);
                        if (parent.Map.gasGrid.DensityAt(parent.Position, g) < 200)
                            GasUtility.AddGas(parent.Position, parent.Map, g, (int)Props.amount);
                        applied = true;
                    }
                    break;
                case "AttachFire":
                    if (done) break;
                    IntVec3 at = parent.Position + new IntVec3(Props.dx, 0, Props.dz);
                    Pawn p = at.InBounds(parent.Map) ? at.GetFirstPawn(parent.Map) : null;
                    if (p != null)
                    {
                        FireUtility.TryAttachFire(p, 0.4f, null);
                        applied = true;
                        done = true;
                    }
                    break;
                case "BurnQuery":
                    if (done || rel % Math.Max(1, Props.period) != 0) break;
                    if (m.TryStartIncomingFire(Rect(), parent.Position, "burn_query", "BurnQueryFixture", out _, out _))
                    {
                        applied = true;
                        done = true;
                    }
                    break;
                case "HungryColonist":
                    if (!done)
                    {
                        Pawn hp = parent.Position.GetFirstPawn(parent.Map);
                        if (hp != null && hp.needs?.food != null)
                        {
                            hp.needs.food.CurLevelPercentage = 0.08f;
                            done = true;
                            applied = true;
                        }
                    }
                    break;
                case "InertGasSpark":
                    if (done || rel < Props.delay) break;
                    done = true;
                    // the spark: a flash notice for gas of an undeclared kind, which the handler refuses
                    m.SubmitFlash("fixture:" + Id, GenRadial.RadialCellsAround(parent.Position, Props.radius, true), FlashKind.Undeclared, "spark");
                    break;
                case "ShotPreview":
                    // the hit chance a player reads when aiming: vanilla ShotReport.HitReportFor for the nearest turret,
                    // aimed at the hostile pawn nearest the offset cell (else the cell). Patch_ShotReport_HitReportFor_Watch
                    // stores the report on the turret's RM_CompShotWatch. No shot is fired and nothing is chosen for the
                    // turret: its own target search stays vanilla's (sc_cover: an undrafted pawn's AttackStatic fired no
                    // shot in four lanes of live pass 1, 2026-12-03, so the report was never made)
                    if (parent.IsHashIntervalTick(30)) PreviewShot();
                    break;
                case "Igniter":
                    if (done || rel < Props.delay) break;
                    done = true;
                    applied = m.SubmitFireAttempt(parent.Position + new IntVec3(Props.dx, 0, Props.dz), Props.heat, "declared_device", parent);
                    break;
            }
        }

        private void PreviewShot()
        {
            Map map = parent.Map;
            Building_TurretGun turret = null;
            foreach (IntVec3 c in GenRadial.RadialCellsAround(parent.Position, 3f, true))
            {
                if (!c.InBounds(map)) continue;
                if (c.GetFirstThing<Building_TurretGun>(map) is Building_TurretGun t && t.AttackVerb != null) { turret = t; break; }
            }
            if (turret == null) return;
            IntVec3 aim = parent.Position + new IntVec3(Props.dx, 0, Props.dz);
            if (!aim.InBounds(map)) return;
            LocalTargetInfo target = aim;
            float near = 9.01f;
            foreach (Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                if (p.Dead || !p.HostileTo(Faction.OfPlayer)) continue;
                float d = p.Position.DistanceToSquared(aim);
                if (d < near) { near = d; target = p; }
            }
            ShotReport.HitReportFor(turret, turret.AttackVerb, target);
            applied = true;
        }

        private static GasType GasTypeOf(string name)
        {
            switch (name)
            {
                case "ToxGas": return GasType.ToxGas;
                case "RotStink": return GasType.RotStink;
                case "DeadlifeDust": return GasType.DeadlifeDust;
                default: return GasType.BlindSmoke;
            }
        }

        public override void PostExposeData()
        {
            base.PostExposeData();
            Scribe_Values.Look(ref startTick, "startTick", -1);
            Scribe_Values.Look(ref applied, "applied");
            Scribe_Values.Look(ref releasedTick, "releasedTick", -1);
            Scribe_Values.Look(ref done, "done");
            Scribe_Values.Look(ref shifted, "shifted");
        }
    }
}
