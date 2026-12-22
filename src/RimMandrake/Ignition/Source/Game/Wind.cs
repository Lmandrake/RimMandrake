// Wind (contract Wind): one current weather wind per map, wandering or forced, plus bounded local sources (fans, fire
// inflow). Every reader reads the same per-cell vector (cellWindX/Z). Decisions: RM_WindKernel, RM_GameRulesKernel.
using System;
using System.Collections.Generic;
using Verse;

namespace RimMandrake.Ignition
{
    /// <summary>The Wind contract for a biome: a BiomeDef that carries this extension declares its prevailing ground
    /// bearing to Ignition when a map loads in that biome (bar incoming_fire_from_upwind). Ignition names no other mod's biome.</summary>
    public class RM_IgnitionBiomeWind : DefModExtension
    {
        public float prevailingBearingDegrees = 0f;
        public float prevailingBias = 0.35f;
    }

    public partial class RM_IgnitionMapComponent
    {
        public const int WindStepTicks = 15;

        internal RM_WindKernel windKernel;
        private double weatherBearing;
        private double weatherInputStrength;
        private ulong wanderRng;
        private int lastWindTick = -1;

        // registered forcings: the latest active one is the weather (key: the registrant's id)
        private readonly List<ForcingReg> forcings = new List<ForcingReg>();
        private readonly Dictionary<string, PrevailingWindSpec> prevailingRegs = new Dictionary<string, PrevailingWindSpec>();
        private readonly Dictionary<string, LocalWindSource> localSources = new Dictionary<string, LocalWindSource>();
        private bool localSourcesDirty = true;

        /// <summary>The wind sample at map centre now (the uniform weather part that fire, embers and plumes read).</summary>
        public WindSample WeatherWind;
        public bool WindForcedNow;

        private class ForcingReg
        {
            public string Id;
            public int Start;
            public List<WindForcingSegment> Segments;
        }

        private void InitWind()
        {
            if (windKernel == null) windKernel = new RM_WindKernel(biasSeed: (ulong)(map.uniqueID * 7919 + 101), gustSeed: (ulong)(map.uniqueID * 104729 + 202));
            if (wanderRng == 0UL) wanderRng = (ulong)(map.uniqueID + 1) * 0x9E3779B97F4A7C15UL;
            // ExposeData runs InitWind while a save loads, and a loading map has no world tile yet: reading its biome
            // there throws, and the game then drops this whole component with every saved field. FinalizeInit
            // registers the biome's wind for a loaded map (selftest_load_never_reads_biome.py).
            if (Scribe.mode == LoadSaveMode.Inactive) RegisterBiomeWind();
        }

        /// <summary>Registers the prevailing wind of this map's biome, once. Never call it while a save loads.</summary>
        private void RegisterBiomeWind()
        {
            RimWorld.BiomeDef biome = map?.Biome;
            RM_IgnitionBiomeWind biomeWind = biome?.GetModExtension<RM_IgnitionBiomeWind>();
            if (biomeWind != null && !prevailingRegs.ContainsKey("biome:" + biome.defName))
                RegisterPrevailingBearing("biome:" + biome.defName, biomeWind.prevailingBearingDegrees, biomeWind.prevailingBias);
        }

        // ------------------------------------------------------------ the public Wind contract
        // registered gust bounds (contracts.md Wind): the weather strength never exceeds the lowest one
        private readonly Dictionary<string, double> gustBounds = new Dictionary<string, double>();
        public void RegisterGustBound(string id, double maxStrength) { if (!string.IsNullOrEmpty(id)) gustBounds[id] = maxStrength; }
        public void UnregisterGustBound(string id) { if (id != null) gustBounds.Remove(id); }

        public void RegisterWeatherForcing(string id, List<WindForcingSegment> segments, int startTick)
        {
            forcings.RemoveAll(f => f.Id == id);
            forcings.Add(new ForcingReg { Id = id, Start = startTick, Segments = segments });
            lastWindTick = -1;
        }

        public void UnregisterWeatherForcing(string id)
        {
            forcings.RemoveAll(f => f.Id == id);
            lastWindTick = -1;
        }

        public void RegisterPrevailingBearing(string id, double bearing, double bias = 0.35)
        {
            prevailingRegs[id] = new PrevailingWindSpec(true, bearing, bias);
        }

        public void UnregisterPrevailingBearing(string id) => prevailingRegs.Remove(id);

        /// <summary>A bounded local source (a powered fan, a fire's inflow). Inactive or zero sources add nothing.</summary>
        public void RegisterLocalWindSource(LocalWindSource src)
        {
            if (localSources.TryGetValue(src.Id, out LocalWindSource old) && old.Equals(src)) return;
            localSources[src.Id] = src;
            localSourcesDirty = true;
        }

        public void RemoveLocalWindSource(string id)
        {
            if (localSources.Remove(id)) localSourcesDirty = true;
        }

        public PrevailingWindSpec Prevailing
        {
            get
            {
                foreach (PrevailingWindSpec p in prevailingRegs.Values) return p;
                return default(PrevailingWindSpec);
            }
        }

        /// <summary>The wind vector at a cell now (the one read every reader shares).</summary>
        public WindSample WindAt(IntVec3 c)
        {
            if (!c.InBounds(map)) return WeatherWind;
            int i = Idx(c);
            double x = cellWindX[i], z = cellWindZ[i];
            double s = Math.Sqrt(x * x + z * z);
            if (s <= 0.0) return new WindSample(0.0, WeatherWind.BearingDegrees, 0.0, 0.0, true);
            return new WindSample(s, WindSample.WrapDegrees(Math.Atan2(z, x) * 180.0 / Math.PI), x, z, false);
        }

        /// <summary>The wind vector at a cell above every fire's ground inflow (the weather in the lee of walls, and fans):
        /// the flow that smoke born in flame rides (RM_PlumeKernel.Step, SmokeEmission.Rise). Outside every fire's
        /// inflow it is WindAt.</summary>
        public WindSample WindAboveInflowAt(IntVec3 c)
        {
            if (!c.InBounds(map) || leeShare == null) return WindAt(c);
            bool drawn = false;
            IReadOnlyList<LocalWindSource> sources = windKernel.LocalSources;
            for (int k = 0; k < sources.Count && !drawn; k++)
            {
                LocalWindSource src = sources[k];
                if (src.Kind != LocalWindSourceKind.FireInflow || !src.Active || src.Radius <= 0) continue;
                double dx = c.x - src.Origin.X, dz = c.z - src.Origin.Y;
                drawn = dx * dx + dz * dz <= src.Radius * src.Radius;
            }
            if (!drawn) return WindAt(c);
            return windKernel.SampleAt(C2(c), weatherInputStrength, windBearingDeg, Prevailing, S, WindForcedNow,
                BlocksAirFn, leeShare[Idx(c)], false);
        }

        /// <summary>One cached delegate for gameMap.BlocksAir (a method-group argument allocates a delegate per call; the
        /// local-source square calls SampleAt once per cell). Shared with Air (blocksAirAt): it reads gameMap at call time.</summary>
        private Func<Cell2, bool> BlocksAirFn => blocksAirAt ?? (blocksAirAt = c => gameMap.BlocksAir(c));

        /// <summary>Scratch copy of the kernel's local sources for one wind step (TickWind only; it is not re-entrant).</summary>
        private readonly List<LocalWindSource> savedSourcesScratch = new List<LocalWindSource>();

        // ------------------------------------------------------------ the step
        private void TickWind(int t)
        {
            if (lastWindTick >= 0 && t - lastWindTick < WindStepTicks) return;
            int dt = lastWindTick < 0 ? WindStepTicks : t - lastWindTick;
            lastWindTick = t;

            PrevailingWindSpec prev = Prevailing;
            prevailingBearingDeg = prev.Enabled ? (float)prev.BearingDegrees : -1f;
            windKernel.AdvancePhase(dt);
            weatherBearing = RM_WeatherWander.Step(weatherBearing, prev, ref wanderRng, dt);

            double strength, bearing;
            bool forced = false;
            // the dev-mode dial outranks every registered forcing and every gust bound (WindReadout.cs)
            bool dialled = S.WindEnabled && windDialActive;
            if (dialled) forced = SetWeather(windDialStrength, windDialBearing);
            if (S.WindEnabled && !forced)
            {
                for (int i = forcings.Count - 1; i >= 0 && !forced; i--)
                    forced = RM_WindForcing.Evaluate(forcings[i].Segments, t - forcings[i].Start, out strength, out bearing)
                             && SetWeather(strength, bearing);
            }
            if (!forced)
            {
                strength = RM_WindLevels.FromVanillaWindSpeed(map.windManager.WindSpeed);
                // Wind off: the vanilla-compatible fallback (no Ignition bearing, no forcing, no extra drift).
                bearing = S.WindEnabled ? weatherBearing : 0.0;
                SetWeather(strength, bearing);
            }
            if (gustBounds.Count > 0 && S.WindEnabled && !dialled)
            {
                double bounded = RM_ContractRules.BoundGust(weatherInputStrength, gustBounds.Values);
                if (bounded < weatherInputStrength) SetWeather(bounded, windBearingDeg);
            }
            WindForcedNow = forced;

            if (localSourcesDirty)
            {
                windKernel.ClearLocalSources();
                foreach (LocalWindSource s in localSources.Values) windKernel.RegisterLocalSource(s);
                localSourcesDirty = false;
            }

            double ws = weatherInputStrength, wb = windBearingDeg;
            var centre = new Cell2(Width / 2, Height / 2);
            // the uniform weather part: sampled with no local source in reach of the centre
            List<LocalWindSource> savedSources = savedSourcesScratch;
            savedSources.Clear();
            savedSources.AddRange(windKernel.LocalSources);
            windKernel.ClearLocalSources();
            WeatherWind = windKernel.SampleAt(centre, ws, wb, prev, S, forced);
            for (int k = 0; k < savedSources.Count; k++) windKernel.RegisterLocalSource(savedSources[k]);

            // the weather part at each cell is cut by the lee of walls upwind of it (RM_WindLee)
            long ps = RM_IgnitionProf.On ? RM_IgnitionProf.Stamp() : 0;
            bool anyLocal = false;
            for (int k = 0; k < savedSources.Count && !anyLocal; k++) anyLocal = savedSources[k].Active && savedSources[k].Radius > 0;
            // the map's air-blocking cells, read once this step (nothing in the step changes them): the local-source
            // pass and a lee rebuild read this grid instead of the map
            if (anyLocal)
            {
                airGrid.UseRectangles = !RM_IgnitionProf.NoFix;
                airGrid.Rebuild(Width, Height, BlocksAirFn);
            }
            if (RM_IgnitionProf.On) ps = RM_IgnitionProf.AddTime("wind.grid", ps);
            UpdateLee(t, WeatherWind.BearingDegrees, anyLocal);
            if (RM_IgnitionProf.On) ps = RM_IgnitionProf.AddTime("wind.lee", ps);
            float ux = (float)WeatherWind.Vx, uz = (float)WeatherWind.Vy;
            for (int i = 0; i < N; i++) { cellWindX[i] = ux * leeShare[i]; cellWindZ[i] = uz * leeShare[i]; }
            // each local source's square: the per-cell SampleAt of every cell in it (RM_WindKernel.FillLocalSources is
            // that loop, bit for bit, with the per-step part hoisted and the wall walk skipped where no wall can be)
            if (anyLocal)
                windKernel.FillLocalSources(Width, Height, leeShare, cellWindX, cellWindZ, ws, wb, prev, S, forced, airGrid);
            if (RM_IgnitionProf.On) RM_IgnitionProf.AddTime("wind.local", ps);
        }

        /// <summary>The air-blocking cells for one wind step (TickWind only).</summary>
        private readonly RM_AirBlockGrid airGrid = new RM_AirBlockGrid();

        // ------------------------------------------------------------ the lee of walls
        /// <summary>Ticks between full lee rebuilds at one bearing (a wall built or removed shows within this). A guess at
        /// what a player would not notice; not a bar.</summary>
        public const int LeeRebuildTicks = 600;
        private float[] leeShare;
        private double leeBearing = double.NaN;
        private int leeTick = -1;

        private void UpdateLee(int t, double bearing, bool gridNow = false)
        {
            if (leeShare == null || leeShare.Length != N) { leeShare = new float[N]; leeBearing = double.NaN; }
            bool turned = double.IsNaN(leeBearing) || Math.Abs(RM_WindKernel.AngularDiffDegrees(leeBearing, bearing)) > 3.0;
            if (!turned && t - leeTick < LeeRebuildTicks) return;
            leeBearing = bearing;
            leeTick = t;
            // gridNow: airGrid was rebuilt this step from the same map reads
            Func<int, int, bool> blocks = gridNow ? (Func<int, int, bool>)airGrid.Blocks : (x, z) => gameMap.BlocksAir(new Cell2(x, z));
            for (int z = 0; z < Height; z++)
                for (int x = 0; x < Width; x++)
                    leeShare[Idx(x, z)] = (float)RM_WindLee.Share(x, z, bearing, blocks, Width, Height);
        }

        // ------------------------------------------------------------ the dev-mode wind dial (held until cleared, saved)
        private bool windDialActive;
        private double windDialStrength;
        private double windDialBearing;   // the bearing the wind blows TOWARD, degrees anticlockwise from east
        public bool WindDialled => windDialActive;

        /// <summary>Holds the weather wind at this strength, blowing FROM this compass bearing (0 north, 90 east), until
        /// ClearWindDial. Fire, embers, smoke and shimmer read it from the next wind step (at once: the step is forced).</summary>
        public void DialWind(double strength, double fromCompassDegrees)
        {
            windDialActive = true;
            windDialStrength = Math.Max(0.0, strength);
            windDialBearing = WindSample.WrapDegrees(270.0 - fromCompassDegrees);
            lastWindTick = -1;
            if (Find.TickManager != null) TickWind(Find.TickManager.TicksGame);
        }

        public void ClearWindDial()
        {
            windDialActive = false;
            lastWindTick = -1;
            if (Find.TickManager != null) TickWind(Find.TickManager.TicksGame);
        }

        private bool SetWeather(double strength, double bearing)
        {
            bool calm = windKernel.WeatherCalm(strength, S);
            // Keep the raw input for vector composition, including weather below the calm threshold.
            weatherInputStrength = strength;
            windStrength = calm ? 0f : (float)strength;
            windBearingDeg = (float)WindSample.WrapDegrees(bearing);
            windCalm = calm;
            return true;
        }

        private void ExposeWind()
        {
            WindSnapshot snap = windKernel != null ? windKernel.SaveState() : default(WindSnapshot);
            Scribe_Values.Look(ref snap.PhaseBias, "windPhaseBias");
            Scribe_Values.Look(ref snap.PhaseGust, "windPhaseGust");
            Scribe_Values.Look(ref snap.PhaseLull, "windPhaseLull");
            Scribe_Values.Look(ref weatherBearing, "windWeatherBearing");
            Scribe_Values.Look(ref windDialActive, "windDialActive", false);
            Scribe_Values.Look(ref windDialStrength, "windDialStrength", 0.0);
            Scribe_Values.Look(ref windDialBearing, "windDialBearing", 0.0);
            long rng = (long)wanderRng;
            Scribe_Values.Look(ref rng, "windWanderRng");
            if (Scribe.mode == LoadSaveMode.LoadingVars)
            {
                wanderRng = (ulong)rng;
                if (windKernel != null)
                {
                    WindSnapshot cur = windKernel.SaveState();
                    cur.PhaseBias = snap.PhaseBias;
                    cur.PhaseGust = snap.PhaseGust;
                    cur.PhaseLull = snap.PhaseLull;
                    windKernel.LoadState(cur);
                }
            }
        }
    }
}
