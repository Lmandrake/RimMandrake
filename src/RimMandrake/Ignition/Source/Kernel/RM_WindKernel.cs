// Pure C# wind composition kernel with saved phase and seeds (design/concepts/Ignition/plan.md §Wind).
// Composes weather strength & bearing, slow-changing bearing drift, gust and lull envelopes,
// optional prevailing bearing bias, and bounded local sources (powered fans and local fire inflow).
// Zero Verse/UnityEngine dependencies.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public enum LocalWindSourceKind
    {
        Fan = 0,
        FireInflow = 1,
    }

    public struct LocalWindSource
    {
        public string Id;
        public LocalWindSourceKind Kind;
        public Cell2 Origin;
        public double Radius;
        public double Strength;
        public double BearingDegrees;
        public bool Active;

        public LocalWindSource(
            string id,
            LocalWindSourceKind kind,
            Cell2 origin,
            double radius,
            double strength,
            double bearingDegrees,
            bool active)
        {
            Id = id ?? string.Empty;
            Kind = kind;
            Origin = origin;
            Radius = radius;
            Strength = strength;
            BearingDegrees = bearingDegrees;
            Active = active;
        }
    }

    public struct PrevailingWindSpec
    {
        public bool Enabled;
        public double BearingDegrees;
        public double Bias;

        public PrevailingWindSpec(bool enabled, double bearingDegrees, double bias)
        {
            Enabled = enabled;
            BearingDegrees = WindSample.WrapDegrees(bearingDegrees);
            Bias = IgnitionMath.Clamp(bias, 0.0, 1.0);
        }
    }

    public struct WindSnapshot
    {
        public double PhaseBias;
        public double PhaseGust;
        public double PhaseLull;
        public ulong BiasSeed;
        public ulong GustSeed;
        public double RateBiasPerTick;
        public double RateGustPerTick;
        public double RateLullPerTick;
        public double CalmThreshold;
    }

    public sealed class RM_WindKernel
    {
        public double PhaseBias;
        public double PhaseGust;
        public double PhaseLull;
        public ulong BiasSeed;
        public ulong GustSeed;
        public double RateBiasPerTick;
        public double RateGustPerTick;
        public double RateLullPerTick;
        public double CalmThreshold;

        private readonly List<LocalWindSource> _localSources = new List<LocalWindSource>();

        public RM_WindKernel(
            ulong biasSeed = 101UL,
            ulong gustSeed = 202UL,
            double phaseBias = 0.0,
            double phaseGust = 0.0,
            double phaseLull = 0.0,
            double rateBiasPerTick = 0.015,
            double rateGustPerTick = 0.085,
            double rateLullPerTick = 0.040,
            double calmThreshold = 0.08)
        {
            BiasSeed = biasSeed;
            GustSeed = gustSeed;
            PhaseBias = phaseBias;
            PhaseGust = phaseGust;
            PhaseLull = phaseLull;
            RateBiasPerTick = rateBiasPerTick;
            RateGustPerTick = rateGustPerTick;
            RateLullPerTick = rateLullPerTick;
            CalmThreshold = calmThreshold;
        }

        public IReadOnlyList<LocalWindSource> LocalSources => _localSources;

        public void ClearLocalSources() => _localSources.Clear();

        public void RegisterLocalSource(LocalWindSource source)
        {
            if (string.IsNullOrEmpty(source.Id))
            {
                _localSources.Add(source);
                return;
            }
            for (int i = 0; i < _localSources.Count; i++)
            {
                if (_localSources[i].Id == source.Id)
                {
                    _localSources[i] = source;
                    return;
                }
            }
            _localSources.Add(source);
        }

        public void AdvancePhase(int deltaTicks)
        {
            if (deltaTicks <= 0) return;
            PhaseBias += RateBiasPerTick * deltaTicks;
            PhaseGust += RateGustPerTick * deltaTicks;
            PhaseLull += RateLullPerTick * deltaTicks;
        }

        public WindSnapshot SaveState()
        {
            return new WindSnapshot
            {
                PhaseBias = PhaseBias,
                PhaseGust = PhaseGust,
                PhaseLull = PhaseLull,
                BiasSeed = BiasSeed,
                GustSeed = GustSeed,
                RateBiasPerTick = RateBiasPerTick,
                RateGustPerTick = RateGustPerTick,
                RateLullPerTick = RateLullPerTick,
                CalmThreshold = CalmThreshold,
            };
        }

        public void LoadState(WindSnapshot snap)
        {
            PhaseBias = snap.PhaseBias;
            PhaseGust = snap.PhaseGust;
            PhaseLull = snap.PhaseLull;
            BiasSeed = snap.BiasSeed;
            GustSeed = snap.GustSeed;
            RateBiasPerTick = snap.RateBiasPerTick;
            RateGustPerTick = snap.RateGustPerTick;
            RateLullPerTick = snap.RateLullPerTick;
            CalmThreshold = snap.CalmThreshold;
        }

        public static double AngularDiffDegrees(double fromDeg, double toDeg)
        {
            double d = (toDeg - fromDeg + 180.0) % 360.0;
            if (d < 0.0) d += 360.0;
            return d - 180.0;
        }

        /// <summary>Whether the weather strength the game stores (unscaled) reads calm in the active mode. Wind on: the
        /// player's strength scale applies. Wind off: the vanilla-compatible fallback reads the strength as it is.</summary>
        public bool WeatherCalm(double weatherStrength, RM_IgnitionSettingsData settings = null)
        {
            bool windOn = settings == null || settings.WindEnabled;
            double scale = windOn && settings != null ? Math.Max(0.0, (double)settings.WindStrengthScale) : 1.0;
            return Math.Max(0.0, weatherStrength) * scale < CalmThreshold;
        }

        /// <summary>
        /// Sample the composed wind vector at <paramref name="cell"/>.
        /// When <see cref="RM_IgnitionSettingsData.WindEnabled"/> is false, returns a neutral/vanilla-compatible
        /// fallback (zero extra drift, no local forcing, calm if weatherStrength &lt; CalmThreshold).
        /// </summary>
        public WindSample SampleAt(
            Cell2 cell,
            double weatherStrength,
            double weatherBearingDeg,
            PrevailingWindSpec prevailing,
            RM_IgnitionSettingsData settings = null,
            bool forced = false,
            Func<Cell2, bool> blocksAir = null,
            double weatherShare = 1.0,
            bool fireInflow = true)
        {
            bool windOn = settings == null || settings.WindEnabled;
            if (!windOn)
            {
                double neutralStrength = Math.Max(0.0, weatherStrength);
                if (neutralStrength < CalmThreshold)
                    return new WindSample(0.0, weatherBearingDeg, 0.0, 0.0, true);
                return new WindSample(neutralStrength, weatherBearingDeg);
            }

            double scale = settings != null ? Math.Max(0.0, (double)settings.WindStrengthScale) : 1.0;
            PrevailingWindSpec activePrevailing = prevailing;
            if (settings != null && settings.PrevailingBearingOverrideEnabled)
            {
                activePrevailing = new PrevailingWindSpec(true, settings.PrevailingBearingDegrees, settings.PrevailingBearingBias);
            }

            ulong bState = BiasSeed;
            ulong gState = GustSeed;
            double biasOffset = DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref bState)) * 2.0 * Math.PI;
            double gustOffset = DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref gState)) * 2.0 * Math.PI;

            // A forced weather (a registered forcing through the Wind contract) IS the weather: the kernel's own slow
            // drift, gust and lull envelope and the prevailing pull shape only wandering weather.
            double slowDriftDeg = forced ? 0.0 : 22.0 * Math.Sin(PhaseBias + biasOffset)
                                + 9.0 * Math.Cos(0.47 * PhaseBias + 1.3 * biasOffset);
            double gustWave = 0.5 + 0.5 * Math.Sin(PhaseGust + gustOffset);
            double lullWave = 0.5 + 0.5 * Math.Cos(PhaseLull + 0.7 * gustOffset);

            double envelope = forced ? 1.0 : (0.75 + 0.70 * (gustWave * gustWave)) * Math.Pow(lullWave, 1.5);
            double baseStrength = Math.Max(0.0, weatherStrength * scale * envelope);

            double rawBearing = WindSample.WrapDegrees(weatherBearingDeg + slowDriftDeg);
            double composedBearing = rawBearing;
            if (!forced && activePrevailing.Enabled && activePrevailing.Bias > 0.0)
            {
                double pull = IgnitionMath.Clamp(activePrevailing.Bias, 0.0, 1.0);
                double delta = AngularDiffDegrees(rawBearing, activePrevailing.BearingDegrees);
                composedBearing = WindSample.WrapDegrees(rawBearing + delta * pull);
            }

            double rad = composedBearing * (Math.PI / 180.0);
            // the weather part is scaled by the cell's lee share (RM_WindLee): a wall upwind shelters the cells behind it
            double share = Math.Max(0.0, Math.Min(1.0, weatherShare));
            double vx = baseStrength * share * Math.Cos(rad);
            double vy = baseStrength * share * Math.Sin(rad);

            bool allowFans = settings == null || settings.GasDriftAndFansEnabled;
            // fireInflow false: the flow that smoke born in flame rides, above every fire's ground inflow
            bool allowFireWeather = fireInflow && (settings == null || settings.FireWeatherEnabled);

            for (int i = 0; i < _localSources.Count; i++)
            {
                LocalWindSource src = _localSources[i];
                if (!src.Active || src.Radius <= 0.0 || src.Strength <= 0.0) continue;
                if (src.Kind == LocalWindSourceKind.Fan && !allowFans) continue;
                if (src.Kind == LocalWindSourceKind.FireInflow && !allowFireWeather) continue;

                double dx = cell.X - src.Origin.X;
                double dy = cell.Y - src.Origin.Y;
                double dist = Math.Sqrt(dx * dx + dy * dy);
                if (dist > src.Radius) continue;
                // air from a local source stops at a wall, as head-height smoke does (RM_PlumeKernel.WallBetween)
                if (blocksAir != null && RM_PlumeKernel.WallBetween(src.Origin.X, src.Origin.Y, cell, blocksAir)) continue;

                double falloff = Math.Max(0.0, 1.0 - dist / src.Radius);
                if (src.Kind == LocalWindSourceKind.Fan)
                {
                    double frad = src.BearingDegrees * (Math.PI / 180.0);
                    vx += src.Strength * falloff * Math.Cos(frad);
                    vy += src.Strength * falloff * Math.Sin(frad);
                }
                else if (src.Kind == LocalWindSourceKind.FireInflow && dist > 1e-6)
                {
                    vx += (-dx / dist) * src.Strength * falloff;
                    vy += (-dy / dist) * src.Strength * falloff;
                }
            }

            double totalStrength = Math.Sqrt(vx * vx + vy * vy);
            if (totalStrength < CalmThreshold)
            {
                return new WindSample(0.0, composedBearing, 0.0, 0.0, true);
            }

            double outBearing = WindSample.WrapDegrees(Math.Atan2(vy, vx) * (180.0 / Math.PI));
            return new WindSample(totalStrength, outBearing, vx, vy, false);
        }

        /// <summary>Per-cell stamp of FillLocalSources (a cell in the reach of several sources is sampled once).</summary>
        private int[] _fillStamp;
        private int _fillSerial;

        /// <summary>
        /// The local-source pass of the game's wind step, bit for bit: every cell in the square of each active local source
        /// (in registration order) gets SampleAt(cell, ..., blocksAir, share[i]).Vx/Vy as floats, as the per-cell loop over
        /// SampleAt did. What is the same for every cell (the weather part's strength and bearing, its cos and sin, the
        /// switches) is worked out once; a cell in the reach of several sources is sampled once (its sample does not depend
        /// on which square reached it); a source and a cell with no air-blocking cell in the rectangle between them skip the
        /// wall walk (the walk only visits cells inside that rectangle), and the walk itself reads the grid, not the map.
        /// grid: the map's air-blocking cells now (RM_AirBlockGrid.Rebuild this step). Main thread only (shared scratch).
        /// </summary>
        public void FillLocalSources(
            int width,
            int height,
            float[] share,
            float[] outX,
            float[] outZ,
            double weatherStrength,
            double weatherBearingDeg,
            PrevailingWindSpec prevailing,
            RM_IgnitionSettingsData settings,
            bool forced,
            RM_AirBlockGrid grid)
        {
            int n = width * height;
            if (_fillStamp == null || _fillStamp.Length != n) { _fillStamp = new int[n]; _fillSerial = 0; }
            if (++_fillSerial == int.MaxValue) { Array.Clear(_fillStamp, 0, n); _fillSerial = 1; }
            int serial = _fillSerial;
            int[] stamp = _fillStamp;
            Func<Cell2, bool> blocksAir = grid.BlocksFn;

            bool windOn = settings == null || settings.WindEnabled;
            if (!windOn)
            {
                // the neutral fallback reads no cell: SampleAt as it is
                for (int k = 0; k < _localSources.Count; k++)
                {
                    LocalWindSource src = _localSources[k];
                    if (!src.Active || src.Radius <= 0) continue;
                    int r = (int)Math.Ceiling(src.Radius);
                    for (int z = Math.Max(0, src.Origin.Y - r); z <= Math.Min(height - 1, src.Origin.Y + r); z++)
                        for (int x = Math.Max(0, src.Origin.X - r); x <= Math.Min(width - 1, src.Origin.X + r); x++)
                        {
                            int i = z * width + x;
                            if (stamp[i] == serial) continue;
                            stamp[i] = serial;
                            WindSample w = SampleAt(new Cell2(x, z), weatherStrength, weatherBearingDeg, prevailing, settings, forced, blocksAir, share[i]);
                            outX[i] = (float)w.Vx;
                            outZ[i] = (float)w.Vy;
                        }
                }
                return;
            }

            // ---- SampleAt's cell-independent part (same expressions, same order)
            double scale = settings != null ? Math.Max(0.0, (double)settings.WindStrengthScale) : 1.0;
            PrevailingWindSpec activePrevailing = prevailing;
            if (settings != null && settings.PrevailingBearingOverrideEnabled)
                activePrevailing = new PrevailingWindSpec(true, settings.PrevailingBearingDegrees, settings.PrevailingBearingBias);
            ulong bState = BiasSeed;
            ulong gState = GustSeed;
            double biasOffset = DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref bState)) * 2.0 * Math.PI;
            double gustOffset = DeterministicRng.RawToUnit(DeterministicRng.NextRaw(ref gState)) * 2.0 * Math.PI;
            double slowDriftDeg = forced ? 0.0 : 22.0 * Math.Sin(PhaseBias + biasOffset)
                                + 9.0 * Math.Cos(0.47 * PhaseBias + 1.3 * biasOffset);
            double gustWave = 0.5 + 0.5 * Math.Sin(PhaseGust + gustOffset);
            double lullWave = 0.5 + 0.5 * Math.Cos(PhaseLull + 0.7 * gustOffset);
            double envelope = forced ? 1.0 : (0.75 + 0.70 * (gustWave * gustWave)) * Math.Pow(lullWave, 1.5);
            double baseStrength = Math.Max(0.0, weatherStrength * scale * envelope);
            double rawBearing = WindSample.WrapDegrees(weatherBearingDeg + slowDriftDeg);
            double composedBearing = rawBearing;
            if (!forced && activePrevailing.Enabled && activePrevailing.Bias > 0.0)
            {
                double pull = IgnitionMath.Clamp(activePrevailing.Bias, 0.0, 1.0);
                double delta = AngularDiffDegrees(rawBearing, activePrevailing.BearingDegrees);
                composedBearing = WindSample.WrapDegrees(rawBearing + delta * pull);
            }
            double rad = composedBearing * (Math.PI / 180.0);
            double cosR = Math.Cos(rad), sinR = Math.Sin(rad);
            bool allowFans = settings == null || settings.GasDriftAndFansEnabled;
            bool allowFireWeather = settings == null || settings.FireWeatherEnabled;
            double calm = CalmThreshold;

            // ---- the sources that SampleAt would add (its skip tests are per source, not per cell)
            List<LocalWindSource> srcs = _fillSources;
            srcs.Clear();
            for (int k = 0; k < _localSources.Count; k++)
            {
                LocalWindSource src = _localSources[k];
                if (!src.Active || src.Radius <= 0.0 || src.Strength <= 0.0) continue;
                if (src.Kind == LocalWindSourceKind.Fan && !allowFans) continue;
                if (src.Kind == LocalWindSourceKind.FireInflow && !allowFireWeather) continue;
                srcs.Add(src);
            }
            int ns = srcs.Count;
            // the wall answer of each source's origin and a cell holds while the grid holds: kept across steps by origin
            if (!grid.UseRectangles || _wallMemoCells != n || grid.Width != _wallMemoWidth) DropWallMemos();
            else if (grid.Version != _wallMemoVersion)
            {
                // a few cells changed since the last step (a door opened, a wall went up): an answer can only change for
                // a cell whose rectangle with the origin holds a changed cell; forget those, keep the rest
                if (grid.Version == _wallMemoVersion + 1 && grid.ChangedCells != null) ForgetAround(grid, width, height);
                else DropWallMemos();
            }
            _wallMemoWidth = grid.Width;
            _wallMemoVersion = grid.Version;
            _wallMemoCells = n;
            if (_srcMemo.Length < ns) _srcMemo = new sbyte[ns][];
            _memoUsed.Clear();
            for (int s = 0; s < ns; s++)
            {
                Cell2 o = srcs[s].Origin;
                if (!grid.UseRectangles) { _srcMemo[s] = null; continue; }
                if (!_wallMemo.TryGetValue(o, out sbyte[] memo))
                {
                    memo = _memoPool.Count > 0 ? _memoPool.Pop() : null;
                    if (memo == null || memo.Length != n) memo = new sbyte[n];
                    _wallMemo[o] = memo;
                }
                _memoUsed.Add(o);
                _srcMemo[s] = memo;
            }

            for (int k = 0; k < _localSources.Count; k++)
            {
                LocalWindSource reach = _localSources[k];
                if (!reach.Active || reach.Radius <= 0) continue;
                int r = (int)Math.Ceiling(reach.Radius);
                int z0 = Math.Max(0, reach.Origin.Y - r), z1 = Math.Min(height - 1, reach.Origin.Y + r);
                int x0 = Math.Max(0, reach.Origin.X - r), x1 = Math.Min(width - 1, reach.Origin.X + r);
                for (int z = z0; z <= z1; z++)
                    for (int x = x0; x <= x1; x++)
                    {
                        int i = z * width + x;
                        if (stamp[i] == serial) continue;
                        stamp[i] = serial;
                        double sh = Math.Max(0.0, Math.Min(1.0, (double)share[i]));
                        double vx = baseStrength * sh * cosR;
                        double vy = baseStrength * sh * sinR;
                        for (int s = 0; s < ns; s++)
                        {
                            LocalWindSource src = srcs[s];
                            sbyte[] memo = _srcMemo[s];
                            double dx = x - src.Origin.X;
                            double dy = z - src.Origin.Y;
                            double dist = Math.Sqrt(dx * dx + dy * dy);
                            if (dist > src.Radius) continue;
                            bool wall;
                            if (memo == null) wall = grid.WallBetween(src.Origin.X, src.Origin.Y, x, z);
                            else
                            {
                                sbyte m = memo[i];
                                if (m == 0) { wall = grid.WallBetween(src.Origin.X, src.Origin.Y, x, z); memo[i] = wall ? (sbyte)2 : (sbyte)1; }
                                else wall = m == 2;
                            }
                            if (wall) continue;
                            double falloff = Math.Max(0.0, 1.0 - dist / src.Radius);
                            if (src.Kind == LocalWindSourceKind.Fan)
                            {
                                double frad = src.BearingDegrees * (Math.PI / 180.0);
                                vx += src.Strength * falloff * Math.Cos(frad);
                                vy += src.Strength * falloff * Math.Sin(frad);
                            }
                            else if (src.Kind == LocalWindSourceKind.FireInflow && dist > 1e-6)
                            {
                                vx += (-dx / dist) * src.Strength * falloff;
                                vy += (-dy / dist) * src.Strength * falloff;
                            }
                        }
                        double totalStrength = Math.Sqrt(vx * vx + vy * vy);
                        if (totalStrength < calm) { outX[i] = 0f; outZ[i] = 0f; }
                        else { outX[i] = (float)vx; outZ[i] = (float)vy; }
                    }
            }
            srcs.Clear();
            for (int s = 0; s < ns; s++) _srcMemo[s] = null;
            // an origin no source used this step is let go (a moving front's centre leaves its old cell for good)
            if (_wallMemo.Count > _memoUsed.Count)
            {
                _memoDrop.Clear();
                foreach (Cell2 o in _wallMemo.Keys) if (!_memoUsed.Contains(o)) _memoDrop.Add(o);
                for (int d = 0; d < _memoDrop.Count; d++) ReleaseMemo(_memoDrop[d]);
                _memoDrop.Clear();
            }
        }

        private readonly List<LocalWindSource> _fillSources = new List<LocalWindSource>();
        // wall memo by source origin: 0 not asked yet, 1 no wall between the origin and the cell, 2 a wall
        private readonly Dictionary<Cell2, sbyte[]> _wallMemo = new Dictionary<Cell2, sbyte[]>();
        private readonly Stack<sbyte[]> _memoPool = new Stack<sbyte[]>();
        private readonly HashSet<Cell2> _memoUsed = new HashSet<Cell2>();
        private readonly List<Cell2> _memoDrop = new List<Cell2>();
        private sbyte[][] _srcMemo = new sbyte[0][];
        private int _wallMemoVersion = -1, _wallMemoCells = -1, _wallMemoWidth = -1;

        private void ReleaseMemo(Cell2 o)
        {
            sbyte[] memo = _wallMemo[o];
            _wallMemo.Remove(o);
            if (_memoPool.Count < 8) { Array.Clear(memo, 0, memo.Length); _memoPool.Push(memo); }
        }

        private void DropWallMemos()
        {
            _memoDrop.Clear();
            _memoDrop.AddRange(_wallMemo.Keys);
            for (int d = 0; d < _memoDrop.Count; d++) ReleaseMemo(_memoDrop[d]);
            _memoDrop.Clear();
        }

        /// <summary>Forgets, in every origin's memo, the cells whose rectangle with the origin holds a changed cell (the
        /// walk between them stays inside that rectangle: no other answer can have changed).</summary>
        private void ForgetAround(RM_AirBlockGrid grid, int width, int height)
        {
            List<Cell2> changed = grid.ChangedCells;
            foreach (KeyValuePair<Cell2, sbyte[]> kv in _wallMemo)
            {
                Cell2 o = kv.Key;
                sbyte[] memo = kv.Value;
                for (int c = 0; c < changed.Count; c++)
                {
                    Cell2 ch = changed[c];
                    int x0 = ch.X > o.X ? ch.X : 0, x1 = ch.X < o.X ? ch.X : width - 1;
                    int z0 = ch.Y > o.Y ? ch.Y : 0, z1 = ch.Y < o.Y ? ch.Y : height - 1;
                    for (int z = z0; z <= z1; z++) Array.Clear(memo, z * width + x0, x1 - x0 + 1);
                }
            }
        }
    }

    /// <summary>The map's air-blocking cells at one moment, with a summed-area table of them: a rectangle holding no
    /// blocking cell has no wall on any straight line inside it (RM_PlumeKernel.WallBetween visits only cells inside the
    /// rectangle its two ends span). Off the map reads blocking, as the game's BlocksAir does.</summary>
    public sealed class RM_AirBlockGrid
    {
        public int Width { get; private set; }
        public int Height { get; private set; }
        private bool[] _blocked = new bool[0];
        private int[] _sum = new int[0];
        /// <summary>False: ClearBetween always answers "walk it" (an A/B switch to measure the summed-area early-out).</summary>
        public bool UseRectangles = true;
        public readonly Func<Cell2, bool> BlocksFn;

        public RM_AirBlockGrid() { BlocksFn = Blocks; }

        /// <summary>Reads every cell once through blocksAir.</summary>
        public void Rebuild(int width, int height, Func<Cell2, bool> blocksAir)
        {
            bool changed = width != Width || height != Height;
            _changed = _changedList;
            _changed.Clear();
            Width = width;
            Height = height;
            int n = width * height, w1 = width + 1;
            if (_blocked.Length != n) { _blocked = new bool[n]; changed = true; }
            if (changed) _changed = null;   // a new size: everything is new
            if (_sum.Length != w1 * (height + 1)) _sum = new int[w1 * (height + 1)];
            for (int z = 0; z < height; z++)
            {
                int row = 0;
                for (int x = 0; x < width; x++)
                {
                    bool b = blocksAir(new Cell2(x, z));
                    if (_blocked[z * width + x] != b)
                    {
                        _blocked[z * width + x] = b;
                        changed = true;
                        if (_changed != null) { if (_changed.Count < MaxChangedCells) _changed.Add(new Cell2(x, z)); else _changed = null; }
                    }
                    if (b) row++;
                    _sum[(z + 1) * w1 + x + 1] = _sum[z * w1 + x + 1] + row;
                }
            }
            if (changed) Version++;
        }

        /// <summary>Goes up whenever a Rebuild finds any cell changed (or the size): what was learned of the walls holds
        /// while it stays.</summary>
        public int Version { get; private set; }

        /// <summary>The cells the last Rebuild found changed, or null when there were more than MaxChangedCells (or the
        /// size changed).</summary>
        public List<Cell2> ChangedCells => _changed;
        private const int MaxChangedCells = 32;
        private List<Cell2> _changed;
        private readonly List<Cell2> _changedList = new List<Cell2>();

        public bool Blocks(Cell2 c) => c.X < 0 || c.Y < 0 || c.X >= Width || c.Y >= Height || _blocked[c.Y * Width + c.X];
        public bool Blocks(int x, int z) => x < 0 || z < 0 || x >= Width || z >= Height || _blocked[z * Width + x];

        /// <summary>RM_PlumeKernel.WallBetween(ox, oy, (tx, tz), Blocks), the same answer: is a blocking cell on the
        /// straight walk from (ox, oz) to (tx, tz), both ends left out? Both ends on the map. A walk only visits cells
        /// inside the rectangle its ends span, each within half a cell of the line: when that rectangle, or every box one
        /// cell around each short piece of the line, holds no blocking cell, there is none on the walk and it is skipped.</summary>
        public bool WallBetween(int ox, int oz, int tx, int tz)
        {
            if (ClearBetween(ox, oz, tx, tz) || ClearAlong(ox, oz, tx, tz)) return false;
            return Walk(ox, oz, tx, tz);
        }

        /// <summary>Line pieces of at most this many cells for ClearAlong.</summary>
        private const int PieceCells = 6;

        private bool ClearAlong(int ox, int oz, int tx, int tz)
        {
            if (!UseRectangles) return false;
            int rx0 = ox < tx ? ox : tx, rx1 = ox < tx ? tx : ox, rz0 = oz < tz ? oz : tz, rz1 = oz < tz ? tz : oz;
            int len = Math.Max(rx1 - rx0, rz1 - rz0);
            int pieces = (len + PieceCells - 1) / PieceCells;
            if (pieces < 2) return false;   // one piece is the whole rectangle, which ClearBetween already read
            double dx = tx - ox, dz = tz - oz;
            double ax = ox, az = oz;
            for (int j = 1; j <= pieces; j++)
            {
                double f = (double)j / pieces;
                double bx = j == pieces ? tx : ox + dx * f, bz = j == pieces ? tz : oz + dz * f;
                int x0 = (int)Math.Floor(Math.Min(ax, bx)) - 1, x1 = (int)Math.Ceiling(Math.Max(ax, bx)) + 1;
                int z0 = (int)Math.Floor(Math.Min(az, bz)) - 1, z1 = (int)Math.Ceiling(Math.Max(az, bz)) + 1;
                if (x0 < rx0) x0 = rx0;
                if (x1 > rx1) x1 = rx1;
                if (z0 < rz0) z0 = rz0;
                if (z1 > rz1) z1 = rz1;
                if (!ClearBetween(x0, z0, x1, z1)) return false;
                ax = bx; az = bz;
            }
            return true;
        }

        /// <summary>RM_PlumeKernel.WallBetween's walk from a whole cell, reading the grid (same arithmetic, same steps).</summary>
        private bool Walk(int ox, int oz, int tx, int tz)
        {
            double x = ox, y = oz;
            int cx = ox, cy = oz;
            double dx = tx - x, dy = tz - y;
            int stepX = Math.Sign(dx), stepY = Math.Sign(dy);
            while (cx != tx || cy != tz)
            {
                double nextX = cx == tx ? double.PositiveInfinity : (cx + stepX * 0.5 - x) / dx;
                double nextY = cy == tz ? double.PositiveInfinity : (cy + stepY * 0.5 - y) / dy;
                if (nextX <= nextY) cx += stepX;
                if (nextY <= nextX) cy += stepY;
                if ((cx != tx || cy != tz) && Blocks(cx, cy)) return true;
            }
            return false;
        }

        /// <summary>True when no blocking cell lies in the rectangle the two cells span (both on the map).</summary>
        public bool ClearBetween(int ax, int az, int bx, int bz)
        {
            int x0 = ax < bx ? ax : bx, x1 = ax < bx ? bx : ax, z0 = az < bz ? az : bz, z1 = az < bz ? bz : az;
            if (!UseRectangles || x0 < 0 || z0 < 0 || x1 >= Width || z1 >= Height) return false;
            int w1 = Width + 1;
            return _sum[(z1 + 1) * w1 + x1 + 1] - _sum[z0 * w1 + x1 + 1] - _sum[(z1 + 1) * w1 + x0] + _sum[z0 * w1 + x0] == 0;
        }
    }

    /// <summary>The lee of walls: weather wind does not blow through a cell that blocks air. A cell whose upwind line
    /// meets a blocking cell within LeeCells sits in that wall's wind shadow; the weather comes back linearly over the
    /// fetch (share = distance / LeeCells), and is whole past it or with no wall upwind. Local sources (fans, a fire's
    /// inflow) are not sheltered by this rule: they stop at walls by RM_PlumeKernel.WallBetween.</summary>
    public static class RM_WindLee
    {
        /// <summary>Cells of wind shadow behind a one-storey wall. Physical rule of thumb: the shadow of a solid wall runs
        /// about five to ten wall heights downwind; eight cells (guess within that range), not a bar.</summary>
        public const int LeeCells = 8;

        /// <summary>The share (0..1) of the weather that reaches cell (x, z) for weather blowing toward bearingDeg
        /// (0 = +x, 90 = +z, as WindSample). blocksAir(x, z) reads the map; off the map reads open.</summary>
        public static double Share(int x, int z, double bearingDeg, Func<int, int, bool> blocksAir, int width, int height)
        {
            double rad = bearingDeg * (Math.PI / 180.0);
            double ux = -Math.Cos(rad), uz = -Math.Sin(rad);   // march upwind
            int stepX = Math.Abs(ux) > 1e-12 ? Math.Sign(ux) : 0;
            int stepZ = Math.Abs(uz) > 1e-12 ? Math.Sign(uz) : 0;
            double tDeltaX = stepX != 0 ? 1.0 / Math.Abs(ux) : double.PositiveInfinity;
            double tDeltaZ = stepZ != 0 ? 1.0 / Math.Abs(uz) : double.PositiveInfinity;
            double tMaxX = stepX != 0 ? 0.5 * tDeltaX : double.PositiveInfinity;
            double tMaxZ = stepZ != 0 ? 0.5 * tDeltaZ : double.PositiveInfinity;
            int cx = x, cz = z;
            while (true)
            {
                double tNext = tMaxX < tMaxZ ? tMaxX : tMaxZ;
                if (tNext > LeeCells + 1e-9) return 1.0;
                if (Math.Abs(tMaxX - tMaxZ) <= 1e-9)
                {
                    int nx = cx + stepX, nz = cz + stepZ;
                    bool blockX = nx >= 0 && nx < width && cz >= 0 && cz < height && blocksAir(nx, cz);
                    bool blockZ = cx >= 0 && cx < width && nz >= 0 && nz < height && blocksAir(cx, nz);
                    if (blockX && blockZ)
                    {
                        double dist = Math.Max(Math.Abs(nx - x), Math.Abs(cz - z)) - 1;
                        return Math.Max(0.0, Math.Min(1.0, dist / LeeCells));
                    }
                    cx = nx; cz = nz;
                    tMaxX += tDeltaX; tMaxZ += tDeltaZ;
                }
                else if (tMaxX < tMaxZ)
                {
                    cx += stepX;
                    tMaxX += tDeltaX;
                }
                else
                {
                    cz += stepZ;
                    tMaxZ += tDeltaZ;
                }
                if (cx < 0 || cz < 0 || cx >= width || cz >= height) return 1.0;
                if (blocksAir(cx, cz))
                {
                    double dist = Math.Max(Math.Abs(cx - x), Math.Abs(cz - z)) - 1;   // open cells between the wall and here
                    return Math.Max(0.0, Math.Min(1.0, dist / LeeCells));
                }
            }
        }
    }
}
