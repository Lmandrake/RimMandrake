// Fire (contracts IgnitionLaw, AshAndBurn): the sparse moving fuel front (RM_FireEdgeKernel) drives real vanilla Fire
// things, so pawns fight them and external readers see Fire. Existing vanilla fires are adopted once. Embers
// (RM_EmberKernel) ride the same front: every burning cell launches them; a landing lights through the same edge.
using System;
using System.Collections.Generic;
using RimWorld;
using Verse;

namespace RimMandrake.Ignition
{
    public partial class RM_IgnitionMapComponent
    {
        public const double WetFuelThreshold = 0.5;
        public const int FireStepTicks = IgnitionMath.StepTicks;

        internal RM_FireEdgeKernel fireEdge;
        internal RM_EmberKernel embers;
        /// <summary>The drawn embers (RM_EmberShow: his approved look). Draw only and not saved: after a load it starts empty
        /// and fills from the next step.</summary>
        internal readonly RM_EmberShow emberShow = new RM_EmberShow();
        private long lastShownSerial = -1;
        private readonly List<Fire> thingFires = new List<Fire>();
        private readonly List<int> fireNowCells = new List<int>();
        private readonly List<int> emberOverCells = new List<int>();
        private Dictionary<int, string> burnCause = new Dictionary<int, string>();
        private Dictionary<int, string> burnActor = new Dictionary<int, string>();
        private long lastEmberSerialSeen = -1;
        internal WindSample lastFireWind;
        internal bool hasLastFireWind;
        // declared ground fuel (a liquid fuel spill) and declared submersion, by cell
        private readonly HashSet<int> declaredGroundFuel = new HashSet<int>();
        private readonly HashSet<int> declaredSubmerged = new HashSet<int>();

        private void InitFire()
        {
            if (fireEdge == null) fireEdge = new RM_FireEdgeKernel();
            if (embers == null) embers = new RM_EmberKernel();
        }

        private void AfterLoadFire()
        {
            if (!S.EmbersOn || embers == null || fireEdge == null || gameMap == null) return;
            int now = Now;
            WindSample wind = hasLastFireWind ? lastFireWind : WeatherWind;
            ShowNewFlights(wind, now);
            // Draw-only RM_EmberShow is not saved; kernel Rise flights leave embers.Flights at LandsTick (~20-30 ticks)
            // while drawn Rise embers live up to 2.4 s (144 ticks). Warm-start the older [20..144]-tick window for
            // already-burning front cells and [0..144] for lit hearths so a paused loaded save immediately shows embers
            // and wispy smoke trails without changing kernel simulation state.
            foreach (KeyValuePair<Cell2, BurnRecord> kv in fireEdge.Fires)
            {
                double ageTicks = now - kv.Value.Born;
                if (ageTicks <= 20.0) continue;
                IntVec3 c = IV(kv.Key);
                if (!c.InBounds(map)) continue;
                bool sheltered = ShelteredAt(c);
                double heat = RM_EmberKernel.SourceHeat(kv.Value, gameMap.DrynessAt(kv.Key), now);
                double rate = RM_EmberKernel.EmberRate(heat, wind.Strength);
                emberShow.WarmStart(now, ageTicks, c.x + 0.5, c.z + 0.5, rate, RM_EmberShow.AirOf(wind, sheltered), minAgeTicks: 20.0);
            }
            List<ThingDef> defs = HearthDefs();
            for (int d = 0; d < defs.Count; d++)
            {
                List<Thing> things = map.listerThings.ThingsOfDef(defs[d]);
                for (int k = 0; k < things.Count; k++)
                {
                    Thing h = things[k];
                    if (!h.Spawned || !IsEmberHearthLit(h)) continue;
                    var push = h.def.GetCompProperties<CompProperties_HeatPusher>();
                    float perSecond = push != null ? push.heatPerSecond : 21f;
                    double scale = Math.Max(ShowMinScale, Math.Min(1.0, perSecond / 21.0));
                    bool sheltered = ShelteredAt(h.Position);
                    UnityEngine.Vector3 at = h.TrueCenter();
                    Vec2 air = RM_EmberShow.AirOf(wind, sheltered);
                    emberShow.WarmStart(now, 144.0, at.x, at.z, HearthTricklePerSecond * scale * (1.0 + 0.055 * wind.Strength), air);
                }
            }
        }

        /// <summary>Spent ground reads Burned until a plant that sprouted after the burn stands on it.</summary>
        public bool FuelRegrown(int i)
        {
            Plant p = CellOf(i).GetPlant(map);
            return p != null && burnedTick[i] >= 0 && p.Age < Now - burnedTick[i];
        }

        /// <summary>The cell's fuel is spent (reads Burned): the front burned it and no new fuel came after, neither a plant
        /// that sprouted since nor an edifice built since (RM_SpentFuelRule).</summary>
        public bool FuelSpent(int i)
        {
            if (burnedTick[i] < 0) return false;
            Building ed = CellOf(i).GetEdifice(map);
            return RM_SpentFuelRule.Spent(burnedTick[i], FuelRegrown(i), ed != null ? ed.spawnedTick : -1) && !SpillSince(i);
        }

        /// <summary>The front spent the cell's fuel: the plant burns away, the flame goes out, ash marks the ground.</summary>
        public void MarkBurned(int i)
        {
            burnedTick[i] = Now;
            NoteSpent(i);
            IntVec3 c = CellOf(i);
            Fire f = (Fire)c.GetFirstThing(map, ThingDefOf.Fire);
            // the front spends the fuel it found: a plant that sprang up in the cell after its fire stood (another mod's
            // fire-born plant, a scorch-fruit pod) is not that fuel and stays
            int fireSpawned = f != null && !f.Destroyed ? f.spawnedTick : -1;
            if (f != null && f.parent == null && !f.Destroyed) f.Destroy();
            Plant p = c.GetPlant(map);
            bool bornOfThisFire = p != null && fireSpawned >= 0 && p.spawnedTick > fireSpawned;
            // nor is a plant that is no fuel at all (FuelAt's own test: a fireproof, fire-born pod)
            bool notFuel = p != null && p.def.BaseFlammability <= 0f;
            if (p != null && !p.Destroyed && !p.def.plant.IsTree && !bornOfThisFire && !notFuel) p.Destroy(DestroyMode.Vanish);
            BurnSpill(c);
            FilthMaker.TryMakeFilth(c, map, ThingDefOf.Filth_Ash);
        }

        // cells where a crew (beating, foam, water) or rain put a fire out this step: Extinguish damage reached the fire
        private readonly HashSet<int> putOut = new HashSet<int>();
        public void NotePutOut(IntVec3 c) { if (c.InBounds(map)) putOut.Add(Idx(c)); }

        /// <summary>IgnitionLaw read for native ignition routes: Ignition's own brakes on a cell (wet fuel, spent ground,
        /// declared submersion). A native fire attempt on such a cell does not take.</summary>
        public bool IgnitionBrakes(IntVec3 c)
        {
            if (!c.InBounds(map)) return false;
            int i = Idx(c);
            if (IsFloatingSpill(i)) return false;
            return wetness[i] >= WetFuelThreshold || FuelSpent(i) || IsDeclaredSubmerged(i);
        }

        public bool HasDeclaredGroundFuel(int i) => declaredGroundFuel.Contains(i);
        public bool IsDeclaredSubmerged(int i) => declaredSubmerged.Contains(i);
        public void DeclareGroundFuel(IntVec3 c, bool on) { if (on) declaredGroundFuel.Add(Idx(c)); else declaredGroundFuel.Remove(Idx(c)); }
        public void DeclareSubmerged(IntVec3 c, bool on) { if (on) declaredSubmerged.Add(Idx(c)); else declaredSubmerged.Remove(Idx(c)); }
        private readonly HashSet<int> floatingSpill = new HashSet<int>();
        public bool IsFloatingSpill(int i) => floatingSpill.Contains(i);

        /// <summary>IgnitionLaw: a declared liquid spill on a cell. Inert spills are never fuel; a floating fuel's fire is
        /// not suppressed by water.</summary>
        public void DeclareSpill(IntVec3 c, bool inert, bool floating)
        {
            if (!c.InBounds(map) || inert) return;
            declaredGroundFuel.Add(Idx(c));
            if (floating) floatingSpill.Add(Idx(c));
        }

        /// <summary>IgnitionLaw: a declared source submits a fire attempt with its heat. No heat (an inactive or absent
        /// declaration) adds none.</summary>
        public bool SubmitFireAttempt(IntVec3 c, float heat, string cause, Thing source)
        {
            if (heat <= 0f) return false;
            return TryIgnite(c, cause, source);
        }

        // ------------------------------------------------------------ the public IgnitionLaw contract
        /// <summary>Wet the fuel of a cell (the public wetting action: RM_WetGround, a water pulse, a fixture).</summary>
        public void WetCell(IntVec3 c, float wet = 1f)
        {
            if (!c.InBounds(map)) return;
            int i = Idx(c);
            wetness[i] = Math.Max(wetness[i], Math.Min(1f, wet));
            // a floating declared fuel burns on the water (its declaration): wetting never puts it out
            if (wetness[i] >= WetFuelThreshold && !IsFloatingSpill(i))
            {
                fireEdge.FuelCovered(C2(c));
                Fire f = (Fire)c.GetFirstThing(map, ThingDefOf.Fire);
                if (f != null && f.parent == null) { fireEdge.Extinguish(C2(c)); f.Destroy(); }
            }
        }

        /// <summary>A flammable thing (not a pawn) stands in the cell, it is not wet and not already burning.</summary>
        public bool ThingFuelCanLight(IntVec3 c) =>
            c.InBounds(map) && !IgnitionBrakes(c) && c.GetFirstThing(map, ThingDefOf.Fire) == null && HasTouchingFuel(c);

        /// <summary>Can fire take on this cell now (fuel, dry enough, not submerged or foamed, not already burning)?</summary>
        public bool CanIgnite(IntVec3 c) => c.InBounds(map) && fireEdge.IsAvailable(gameMap, C2(c));

        /// <summary>Submit a fire attempt (IgnitionLaw). Lights through the moving edge and stands a real vanilla Fire.</summary>
        public bool TryIgnite(IntVec3 c, string cause, Thing instigator = null)
        {
            if (!c.InBounds(map)) return false;
            if (!S.MovingFireEnabled)
                return FireUtility.TryStartFireIn(c, map, 0.1f, instigator);
            int t = Now;
            bool lit = fireEdge.Light(gameMap, C2(c), t, WeatherWind, 0.1, cause ?? "unknown",
                                      instigator != null ? instigator.ThingID : "unknown", OnKernelIgnited);
            // no ground fuel, but a flammable thing stands in the cell (a log stack, a wooden crate): a vanilla fire on it
            if (!lit && ThingFuelCanLight(c) && FireUtility.TryStartFireIn(c, map, 0.3f, instigator))
            {
                lit = true;
                if (litTick[Idx(c)] < 0) litTick[Idx(c)] = t;
            }
            return lit;
        }

        /// <summary>The safe ignition query (Pyrelands Burn entry): a fuelled upwind edge among the candidates, or none.</summary>
        public bool TrySelectSafeIgnition(IReadOnlyList<IntVec3> candidates, IntVec3 centre, out IntVec3 picked)
        {
            picked = IntVec3.Invalid;
            var list = new List<Cell2>(candidates.Count);
            foreach (IntVec3 c in candidates) if (c.InBounds(map)) list.Add(C2(c));
            if (!RM_MovingFireKernel.SelectIncomingEdge(gameMap, fireEdge, WeatherWind, Prevailing, list, C2(centre),
                S.IncomingFiresEnabled, out Cell2 sel, out _)) return false;
            picked = IV(sel);
            return true;
        }

        /// <summary>Public incoming-fire contract (bar incoming_fire_from_upwind): chooses an upwind fuelled edge cell,
        /// lights it through the moving edge, and returns the exact lit cell so the caller's warning points at the fire
        /// that took. When incomingFiresEnabled is off, returns false with Disabled so the caller sends no warning.</summary>
        public bool TryStartIncomingFire(IReadOnlyList<IntVec3> candidates, IntVec3 centre, string cause, string actor,
            out IntVec3 litCell, out IncomingFireStatus status)
        {
            litCell = IntVec3.Invalid;
            var list = new List<Cell2>(candidates != null ? candidates.Count : 0);
            if (candidates != null)
                for (int k = 0; k < candidates.Count; k++)
                    if (candidates[k].InBounds(map)) list.Add(C2(candidates[k]));
            if (!RM_MovingFireKernel.TryStartIncomingFire(gameMap, fireEdge, WeatherWind, Prevailing, list, C2(centre),
                Now, S, cause, actor, OnKernelIgnited, out Cell2 sel, out status))
            {
                if (status == IncomingFireStatus.WaitingNoUpwindFuel) incomingWaited++;
                return false;
            }
            litCell = IV(sel);
            incomingLitX = litCell.x;
            incomingLitZ = litCell.z;
            incomingWarnX = litCell.x;
            incomingWarnZ = litCell.z;
            return true;
        }

        private void OnKernelIgnited(Cell2 cell, BurnRecord burn)
        {
            int i = Idx(cell.X, cell.Y);
            int t = Now;
            if (litTick[i] < 0) litTick[i] = t;
            if (declaredGroundFuel.Contains(i) && spillLitTick[i] < 0) spillLitTick[i] = t;
            burnCause[i] = burn.Cause;
            string actorName = RM_BurnRead.Name(burn.ActorId);
            burnActor[i] = actorName;
            RecordFireOrigin(cell, t, burn.Cause, actorName);
            embers.RegisterFireSource(t, cell, burn);
            IntVec3 c = IV(cell);
            if (c.GetFirstThing(map, ThingDefOf.Fire) == null)
            {
                Fire f = (Fire)ThingMaker.MakeThing(ThingDefOf.Fire);
                f.fireSize = 0.25f;
                GenSpawn.Spawn(f, c, map, Rot4.North);
            }
        }

        /// <summary>The size of a front cell's flame once its plant has burned away (and of the flame stood again there).</summary>
        public const float KeptFlameSize = 0.2f;

        /// <summary>The moving front still burns this cell, and no crew or rain has put it out this step.</summary>
        public bool FrontHolds(IntVec3 c) => S.MovingFireEnabled && fireEdge != null && fireEdge.Fires.ContainsKey(C2(c)) && !putOut.Contains(Idx(c));

        // ------------------------------------------------------------ the step
        // Per-step scratch and cached delegates (allocation clean-up: a method group or a lambda passed as an argument
        // allocates a delegate on every call). TickFire and TickEmbers are not re-entrant; the scratch never escapes.
        private readonly HashSet<Cell2> standingScratch = new HashSet<Cell2>();
        private readonly List<Cell2> goneScratch = new List<Cell2>();
        private Action<Cell2, BurnRecord> onKernelIgnitedFn;
        private Action<Cell2, Cell2> onSpreadFn;
        private Action<EmberLanding> onLandingFn;
        private Func<double, double, WindSample> emberLocalWindFn;
        private Func<Cell2, double> emberLoftAtFn;
        private Func<Cell2, bool> emberShelteredAtFn;
        private Func<Cell2, bool> atRiskFn;
        /// <summary>The tick of the ember step now running (read by onLandingFn).</summary>
        private int emberStepTick;

        private Action<Cell2, BurnRecord> OnKernelIgnitedFn => onKernelIgnitedFn ?? (onKernelIgnitedFn = OnKernelIgnited);

        private void OnFrontSpread(Cell2 source, Cell2 cell)
        {
            int si = Idx(cell.X, cell.Y);
            if (spreadLitTick[si] < 0 || burnedTick[si] >= 0 && spreadLitTick[si] < burnedTick[si])
            {
                spreadLitTick[si] = Now;
                spreadSourceX[si] = source.X;
            }
            RecordFireSpread(source, cell, Now, burnCause.TryGetValue(si, out string bc) ? bc : "unknown",
                burnActor.TryGetValue(si, out string ba) ? ba : "unknown");
        }

        private void TickFire(int t)
        {
            if (t % FireStepTicks != 0) return;
            // dev spans (RM_IgnitionProf.On): fire.things, fire.gone, fire.edge, fire.hearths, fire.thingFires,
            // fire.popFront, fire.embers (fire.embers.step/.show/.loop inside it), fire.weather
            bool prof = RM_IgnitionProf.On;
            long ps = prof ? RM_IgnitionProf.Stamp() : 0;
            for (int k = 0; k < fireNowCells.Count; k++) fireNow[fireNowCells[k]] = false;
            fireNowCells.Clear();

            List<Thing> fires = map.listerThings.ThingsOfDef(ThingDefOf.Fire);
            HashSet<Cell2> standing = standingScratch;
            standing.Clear();
            thingFires.Clear();
            for (int k = 0; k < fires.Count; k++)
            {
                var f = (Fire)fires[k];
                if (!f.Spawned) continue;
                IntVec3 pos = f.Position;
                int i = Idx(pos);
                if (!fireNow[i]) { fireNow[i] = true; fireNowCells.Add(i); }
                // a fire attached to a walking thing (a burning pawn) passes over cells; it lights none of them
                if (f.parent == null && litTick[i] < 0) litTick[i] = t;
                if (f.parent != null)
                {
                    if (S.EmbersOn) LaunchAttachedEmbers(f, t);
                    continue;
                }
                Cell2 pc = C2(pos);
                standing.Add(pc);
                // adopt a fire the front does not know (a placed fire, a vanilla ignition, a lightning strike); Light
                // returns true exactly when it put the cell in the front
                bool held = fireEdge.Fires.ContainsKey(pc);
                if (S.MovingFireEnabled && !held)
                    held = fireEdge.Light(gameMap, pc, t, WeatherWind, 0.1, "vanilla", "unknown", OnKernelIgnitedFn);
                // a fire the front cannot hold (burning furniture or items on ground that is not fuel) still throws embers
                if (!held) thingFires.Add(f);
            }

            if (prof) ps = RM_IgnitionProf.AddTime("fire.things", ps);
            WindSample wind = WeatherWind;
            WindSample before = hasLastFireWind ? lastFireWind : wind;
            lastFireWind = wind;
            hasLastFireWind = true;

            if (!S.MovingFireEnabled)
            {
                frontCellCount = 0;
                TickEmbers(t, before, wind);
                TickFireWeather(t);
                return;
            }

            // a front cell whose vanilla fire is gone: spent (its fuel burned away) or put out (fuel left)
            List<Cell2> gone = goneScratch;
            gone.Clear();
            foreach (Cell2 c in fireEdge.Fires.Keys) if (!standing.Contains(c)) gone.Add(c);
            for (int g = 0; g < gone.Count; g++)
            {
                Cell2 c = gone[g];
                int gi = Idx(c.X, c.Y);
                if (putOut.Contains(gi) || gameMap.FuelAt(c) == FuelKind.Wet || gameMap.IsSubmerged(c) || gameMap.HasFirefoam(c))
                    fireEdge.Extinguish(c);
                else
                {
                    // the vanilla flame shrank away on its own (its plant burned): the front cell still burns
                    Fire f = (Fire)ThingMaker.MakeThing(ThingDefOf.Fire);
                    f.fireSize = KeptFlameSize;
                    GenSpawn.Spawn(f, IV(c), map, Rot4.North);
                    if (prof) RM_IgnitionProf.AddCount("fire.respawned", 1);
                }
            }
            if (prof) RM_IgnitionProf.AddCount("fire.gone", gone.Count);
            gone.Clear();
            putOut.Clear();
            if (prof) ps = RM_IgnitionProf.AddTime("fire.gone", ps);

            if (onSpreadFn == null) onSpreadFn = OnFrontSpread;
            fireEdge.Step(gameMap, t, wind, S, OnKernelIgnitedFn, onSpread: onSpreadFn);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.edge", ps);
            EmitHearths(t);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.hearths", ps);
            EmitThingFires(t);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.thingFires", ps);
            PopFront(t);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.popFront", ps);
            TickEmbers(t, before, wind);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.embers", ps);
            TickFireWeather(t);
            if (prof) RM_IgnitionProf.AddTime("fire.weather", ps);
            frontCellCount = fireEdge.Fires.Count;
        }

        private void OnEmberLanding(EmberLanding landing)
        {
            int t = emberStepTick;
            emberShow.Landed(landing, t);
            Cell2 tg = landing.Target;
            if (!gameMap.InBounds(tg)) return;
            int i = Idx(tg.X, tg.Y);
            emberLandTick[i] = t;
            emberLandCount[i]++;
            int si = gameMap.InBounds(landing.Flight.Source) ? Idx(landing.Flight.Source.X, landing.Flight.Source.Y) : -1;
            if (si >= 0)
            {
                double dx = tg.X - landing.Flight.Source.X, dz = tg.Y - landing.Flight.Source.Y;
                emberReach[si] = (float)Math.Sqrt(dx * dx + dz * dz);
            }
            if (landing.Lit)
            {
                emberLitTick[i] = t;
                emberLitSource[i] = si;
                if (litTick[i] < 0) litTick[i] = t;
                if (declaredGroundFuel.Contains(i) && spillLitTick[i] < 0) spillLitTick[i] = t;
                // the spot fire keeps its flight's lineage (contract AshAndBurn: cause and actor through spread)
                burnCause[i] = string.IsNullOrEmpty(landing.Flight.Cause) ? "ember" : landing.Flight.Cause;
                burnActor[i] = RM_BurnRead.Name(landing.Flight.ActorId);
                RecordFireSpread(landing.Flight.Source, tg, t, burnCause[i], burnActor[i]);
                IntVec3 c = IV(tg);
                if (c.GetFirstThing(map, ThingDefOf.Fire) == null)
                {
                    // the catch: a young flame on the touchdown spot that grows (vanilla Fire grows its size)
                    Fire f = (Fire)ThingMaker.MakeThing(ThingDefOf.Fire);
                    f.fireSize = YoungFlameSize;
                    GenSpawn.Spawn(f, c, map, Rot4.North);
                }
            }
        }

        private void TickEmbers(int t, WindSample before, WindSample now)
        {
            if (onLandingFn == null)
            {
                onLandingFn = OnEmberLanding;
                emberLocalWindFn = (lx, lz) => WindAt(new IntVec3((int)Math.Round(lx), 0, (int)Math.Round(lz)));
                emberLoftAtFn = c => gameMap.InBounds(c) ? loft[Idx(c.X, c.Y)] : 0.0;
                emberShelteredAtFn = c => ShelteredAt(IV(c));
            }
            emberStepTick = t;
            bool prof = RM_IgnitionProf.On;
            long ps = prof ? RM_IgnitionProf.Stamp() : 0;
            embers.Step(gameMap, fireEdge, t, before, now, S, onLanding: onLandingFn,
                localWind: emberLocalWindFn, loftAt: emberLoftAtFn, shelteredAt: emberShelteredAtFn);
            if (prof) ps = RM_IgnitionProf.AddTime("fire.embers.step", ps);
            ShowNewFlights();
            if (prof) ps = RM_IgnitionProf.AddTime("fire.embers.show", ps);
            // counts, the flights aloft over each cell, and their drift
            for (int k = 0; k < emberOverCells.Count; k++)
            {
                int i = emberOverCells[k];
                emberOver[i] = 0;
                emberDriftX[i] = 0f;
                emberDriftZ[i] = 0f;
            }
            emberOverCells.Clear();
            int aloft = 0;
            long maxSerial = lastEmberSerialSeen;

            foreach (EmberFlight fl in embers.Flights.Values)
            {
                aloft++;
                if (fl.Serial > lastEmberSerialSeen)
                {
                    emberLaunched++;
                    if (gameMap.InBounds(fl.Source)) emberLaunchedFrom[Idx(fl.Source.X, fl.Source.Y)]++;
                    if (fl.Serial > maxSerial) maxSerial = fl.Serial;
                }
                EmberPosition p = embers.PositionOf(fl, t);
                int x = (int)Math.Round(p.X), z = (int)Math.Round(p.Y);
                if (!InBounds(x, z)) continue;
                int ci = Idx(x, z);
                if (emberOver[ci] == 0) emberOverCells.Add(ci);
                int n = ++emberOver[ci];
                Vec2 v = embers.VelocityOf(fl, t, WindAt(new IntVec3(x, 0, z)), before);
                float vx = (float)v.X, vz = (float)v.Y;
                emberDriftX[ci] += (vx - emberDriftX[ci]) / n;
                emberDriftZ[ci] += (vz - emberDriftZ[ci]) / n;
            }
            lastEmberSerialSeen = maxSerial;
            emberAloft = aloft;
            if (prof) RM_IgnitionProf.AddTime("fire.embers.loop", ps);
        }

        private static List<ThingDef> hearthDefs;

        /// <summary>The flame size of a spot fire an ember lit: a young flame that grows (the catch of his approved look).</summary>
        public const float YoungFlameSize = 0.1f;

        /// <summary>The drawn trickle and log pops of a campfire (ember_mockup.py: 12 a second in all with the kernel's own
        /// sparks, and a pop of 4 to 8 about every 0.6 s), scaled for a smaller flame by its heat output against a campfire's
        /// 21/s (never under ShowMinScale); a burning pawn and a burning thing the front cannot hold throw fewer.</summary>
        public const double HearthTricklePerSecond = 3.5, HearthPopsPerSecond = 0.8, ShowMinScale = 0.3;
        public const double AttachedTricklePerSecond = 5.0, AttachedPopsPerSecond = 0.8;
        public const double ThingTricklePerSecond = 3.0, ThingPopsPerSecond = 0.4;
        /// <summary>A burning tree, brush or wooden wall pops now and then (wood cracks); grass does not.</summary>
        public const double WoodPopsPerSecond = 0.25;

        /// <summary>Every def whose building shows a flame of its own and throws embers by his rulings
        /// (RM_EmberSources.HearthThrows: a campfire, a torch, a brazier, a darktorch, a pyre, an effigy; never a stove or a
        /// fireplace). Read once from the loaded defs.</summary>
        private static List<ThingDef> HearthDefs()
        {
            if (hearthDefs != null) return hearthDefs;
            hearthDefs = new List<ThingDef>();
            foreach (ThingDef d in DefDatabase<ThingDef>.AllDefsListForReading)
            {
                if (d.comps == null) continue;
                foreach (CompProperties c in d.comps)
                    if (c.compClass != null && RM_EmberSources.HearthThrows(d.defName, d.label, c.compClass.Name)) { hearthDefs.Add(d); break; }
            }
            return hearthDefs;
        }

        /// <summary>A closed roofed room holds the cell: its embers take no map wind (his ruling, 10:57 AM PST 2026-12-15).
        /// Outdoors, under an open roof or in a room open to the outside (vanilla's own test: UsesOutdoorTemperature) the
        /// wind takes them.</summary>
        public bool ShelteredAt(IntVec3 c)
        {
            if (!c.InBounds(map) || !c.Roofed(map)) return false;
            Room room = c.GetRoom(map);
            return room != null && !room.UsesOutdoorTemperature && !room.TouchesMapEdge;
        }

        private Vec2 AirAt(IntVec3 c, bool sheltered) => RM_EmberShow.AirOf(WindAt(c), sheltered);

        /// <summary>A lit hearth is a fire too: it launches sparks (the kernel's steady-source draw at the hearth's heat) and
        /// the show adds its trickle and log pops. Lit = fuel left (CompRefuelable) and switched on (CompFlickable), where the
        /// building has those comps; a ritual fire (pyre, effigy) burns while its ritual burns it.</summary>
        private void EmitHearths(int t)
        {
            List<ThingDef> defs = HearthDefs();
            for (int d = 0; d < defs.Count; d++)
            {
                List<Thing> things = map.listerThings.ThingsOfDef(defs[d]);
                for (int k = 0; k < things.Count; k++)
                {
                    Thing h = things[k];
                    if (!h.Spawned || !IsEmberHearthLit(h)) continue;
                    var push = h.def.GetCompProperties<CompProperties_HeatPusher>();
                    float perSecond = push != null ? push.heatPerSecond : 21f;
                    double heat = RM_EmberKernel.HearthHeat(perSecond);
                    bool sheltered = ShelteredAt(h.Position);
                    embers.EmitSteady(t, C2(h.Position), heat, WindAt(h.Position).Strength, S.EmbersOn, "hearth", h.ThingID,
                        FireStepTicks, RM_EmberKernel.HearthSparkRate, sheltered);
                    if (!S.EmbersOn) continue;
                    double scale = Math.Max(ShowMinScale, Math.Min(1.0, perSecond / 21.0));
                    UnityEngine.Vector3 at = h.TrueCenter();
                    Vec2 air = AirAt(h.Position, sheltered);
                    emberShow.Trickle(t, FireStepTicks, at.x, at.z, HearthTricklePerSecond * scale * (1.0 + 0.055 * WindAt(h.Position).Strength), air);
                    emberShow.Pops(t, FireStepTicks, at.x, at.z, HearthPopsPerSecond * scale, air);
                }
            }
        }

        /// <summary>A building that throws embers is burning now: a ritual fire while its ritual burns it, any other while
        /// lit (IsLitHearth).</summary>
        public static bool IsEmberHearthLit(Thing h)
        {
            var ritual = h.TryGetComp<CompRitualFireOverlay>();
            if (ritual != null)
            {
                LordJob_Ritual job = h.TargetOfRitual();
                return job != null && job.Progress >= ritual.Props.minRitualProgress;
            }
            return IsLitHearth(h);
        }

        /// <summary>A vanilla fire the front cannot hold (burning furniture, items, a corpse on ground that is not fuel) throws
        /// embers at its own size, as a steady source.</summary>
        private void EmitThingFires(int t)
        {
            if (!S.EmbersOn) return;
            for (int k = 0; k < thingFires.Count; k++)
            {
                Fire f = thingFires[k];
                if (!f.Spawned) continue;
                IntVec3 pos = f.Position;
                bool sheltered = ShelteredAt(pos);
                double heat = 0.5 + 0.5 * f.fireSize;
                double share = RM_FireKindKernel.Of(CompRM_IgnitionFireKind.KindOf(f))?.Embers ?? 1.0;   // a gas jet throws none
                if (share <= 0.0) continue;
                embers.EmitSteady(t, C2(pos), heat, WindAt(pos).Strength, true, "vanilla", "unknown", FireStepTicks, 1.0, sheltered);
                Vec2 air = AirAt(pos, sheltered);
                emberShow.Trickle(t, FireStepTicks, pos.x + 0.5, pos.z + 0.5, ThingTricklePerSecond * share, air);
                emberShow.Pops(t, FireStepTicks, pos.x + 0.5, pos.z + 0.5, ThingPopsPerSecond * share, air);
            }
        }

        /// <summary>The log pops of the front's wood: a burning tree, brush or wooden wall cracks and throws 4 to 8 embers now
        /// and then (draw only).</summary>
        private void PopFront(int t)
        {
            if (!S.EmbersOn) return;
            foreach (KeyValuePair<Cell2, BurnRecord> kv in fireEdge.Fires)
            {
                if (kv.Value.Fuel != FuelKind.Wood && kv.Value.Fuel != FuelKind.Brush) continue;
                IntVec3 c = IV(kv.Key);
                emberShow.Pops(t, FireStepTicks, c.x + 0.5, c.z + 0.5, WoodPopsPerSecond, AirAt(c, ShelteredAt(c)));
            }
        }

        /// <summary>Hands the show every kernel flight it has not seen (after the Step that decided its kind).</summary>
        // atRisk per cell for one ShowNewFlights (the show asks the 3x3 around every landing flight's end, and landings
        // crowd): nothing the show does changes the fires or the map, so the front's answer holds for the whole call
        private int[] atRiskStamp;
        private bool[] atRiskMemo;
        private int atRiskSerial;

        private bool AtRiskMemo(Cell2 c)
        {
            if (!gameMap.InBounds(c)) return fireEdge.IsAvailable(gameMap, c);
            int i = Idx(c.X, c.Y);
            if (atRiskStamp[i] == atRiskSerial) return atRiskMemo[i];
            bool v = fireEdge.IsAvailable(gameMap, c);
            atRiskStamp[i] = atRiskSerial;
            atRiskMemo[i] = v;
            return v;
        }

        private void ShowNewFlights(WindSample? windOverride = null, double maxBirthTick = double.PositiveInfinity)
        {
            if (atRiskStamp == null || atRiskStamp.Length != N) { atRiskStamp = new int[N]; atRiskMemo = new bool[N]; atRiskSerial = 0; }
            if (++atRiskSerial == int.MaxValue) { Array.Clear(atRiskStamp, 0, atRiskStamp.Length); atRiskSerial = 1; }
            long max = lastShownSerial;
            foreach (EmberFlight fl in embers.Flights.Values)
            {
                if (fl.Serial <= lastShownSerial) continue;
                if (fl.Serial > max) max = fl.Serial;
                if (S.EmbersOn)
                {
                    Vec2 air = windOverride.HasValue
                        ? RM_EmberShow.AirOf(windOverride.Value, fl.Sheltered)
                        : AirAt(IV(fl.Source), fl.Sheltered);
                    if (atRiskFn == null) atRiskFn = AtRiskMemo;
                    emberShow.SeeFlight(fl, air, embers, atRiskFn, maxBirthTick);
                }
            }
            lastShownSerial = max;
        }

        public static bool IsLitHearth(Thing h)
        {
            var fuel = h.TryGetComp<CompRefuelable>();
            if (fuel != null && !fuel.HasFuel) return false;
            var flick = h.TryGetComp<CompFlickable>();
            if (flick != null && !flick.SwitchIsOn) return false;
            return true;
        }

        /// <summary>A fire attached to a thing (a burning pawn) launches embers from where it stands, and the show adds its
        /// trickle and pops at the pawn's drawn place.</summary>
        private void LaunchAttachedEmbers(Fire f, int t)
        {
            if (!f.parent.Spawned) return;
            IntVec3 pos = f.parent.Position;
            bool sheltered = ShelteredAt(pos);
            UnityEngine.Vector3 at = f.parent.DrawPos;
            Vec2 air = AirAt(pos, sheltered);
            emberShow.Trickle(t, FireStepTicks, at.x, at.z, AttachedTricklePerSecond, air);
            emberShow.Pops(t, FireStepTicks, at.x, at.z, AttachedPopsPerSecond, air);
            if (t % IgnitionMath.TicksPerSecond != 0) return;
            double heat = 0.6 + f.fireSize;
            embers.Launch(t, C2(pos), heat, "attached", f.parent.ThingID, 0.0, sheltered);
            emberLaunchedAttached++;
        }

        private void ExposeFire()
        {
            LookInts(ref burnedTick, "fireBurnedTick", N, -1);
            LookInts(ref litTick, "fireLitTick", N, -1);
            LookInts(ref spreadLitTick, "fireSpreadLitTick", N, -1);
            LookInts(ref spreadSourceX, "fireSpreadSourceX", N, -1);
            LookInts(ref emberLitTick, "fireEmberLitTick", N, -1);
            LookInts(ref emberLitSource, "fireEmberLitSource", N, -1);
            LookFloats(ref wetness, "fireWetness", N);
            ExposeKinds();
            Scribe_Values.Look(ref emberLaunched, "fireEmberLaunched");
            Scribe_Values.Look(ref lastEmberSerialSeen, "fireLastEmberSerial", -1);
            // the burn lineage outlives the flame (contract AshAndBurn: cause and actor through spread, reload, extinction)
            Scribe_Collections.Look(ref burnCause, "fireBurnCause", LookMode.Value, LookMode.Value);
            Scribe_Collections.Look(ref burnActor, "fireBurnActor", LookMode.Value, LookMode.Value);
            if (Scribe.mode == LoadSaveMode.PostLoadInit)
            {
                if (burnCause == null) burnCause = new Dictionary<int, string>();
                if (burnActor == null) burnActor = new Dictionary<int, string>();
            }
            RM_IgnitionSave.LookFireEdge(this);
            RM_IgnitionSave.LookEmbers(this);
        }

        // ------------------------------------------------------------ the burn read (contract AshAndBurn; plan.md §Ash)
        /// <summary>What Ignition knows of a cell's fire: whether it burns now, when it was lit and spent, its cause and
        /// its actor ("unknown" for an anonymous ignition). A pristine cell reads Known false.</summary>
        public BurnInfo BurnAt(IntVec3 c)
        {
            var b = new BurnInfo { Cause = "unknown", Actor = "unknown", LitTick = -1, SpentTick = -1 };
            if (!c.InBounds(map)) return b;
            // Asked during map generation (a fertility read under GenStep_Plants), before this component's grids exist:
            // nothing has burned on a map that is still being made.
            if (litTick == null || burnedTick == null || burnCause == null || burnActor == null) return b;
            int i = Idx(c);
            b.LitTick = litTick[i];
            b.SpentTick = burnedTick[i];
            b.Burning = fireEdge != null && fireEdge.Fires.ContainsKey(C2(c));
            if (burnCause.TryGetValue(i, out string cause)) b.Cause = cause ?? "unknown";
            if (burnActor.TryGetValue(i, out string actor)) b.Actor = RM_BurnRead.Name(actor);
            b.Known = b.Burning || b.LitTick >= 0 || b.SpentTick >= 0;
            return b;
        }

        /// <summary>The cell's fuel was spent by fire within the last `withinTicks` ticks (for flora, fauna and soil
        /// effects; Pyrelands' fresh-burn soil reads this).</summary>
        public bool RecentBurn(IntVec3 c, int withinTicks) => c.InBounds(map) && RM_BurnRead.Recent(burnedTick[Idx(c)], Now, withinTicks);

        /// <summary>The active front: its burning cell count and its heat-weighted centre (Invalid with no front).</summary>
        public int FrontCount => fireEdge?.Fires.Count ?? 0;
        public IntVec3 FrontCentre
        {
            get
            {
                if (fireEdge == null || fireEdge.Fires.Count == 0) return IntVec3.Invalid;
                long sx = 0, sz = 0;
                foreach (Cell2 c in fireEdge.Fires.Keys) { sx += c.X; sz += c.Y; }
                return new IntVec3((int)(sx / fireEdge.Fires.Count), 0, (int)(sz / fireEdge.Fires.Count));
            }
        }
    }

    /// <summary>Public static incoming-fire entry for tenant mods (Pyrelands fire clock, bar incoming_fire_from_upwind).
    /// Returns true with litCell when an upwind edge fire took; false with Disabled when switched off (send no warning)
    /// or WaitingNoUpwindFuel when no safe upwind edge has fuel.</summary>
    public static class RM_IgnitionIncomingFire
    {
        public static bool TryStart(Map map, IReadOnlyList<IntVec3> candidates, IntVec3 centre, string cause, string actor,
            out IntVec3 litCell, out IncomingFireStatus status)
        {
            RM_IgnitionMapComponent comp = RM_IgnitionMapComponent.Of(map);
            if (comp == null)
            {
                litCell = IntVec3.Invalid;
                status = IncomingFireStatus.Disabled;
                return false;
            }
            return comp.TryStartIncomingFire(candidates, centre, cause, actor, out litCell, out status);
        }
    }
}
