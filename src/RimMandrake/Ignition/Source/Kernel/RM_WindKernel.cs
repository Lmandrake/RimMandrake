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
