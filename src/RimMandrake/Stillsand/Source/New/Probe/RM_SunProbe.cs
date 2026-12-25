using System;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using RimMandrake.CreatureBehaviors;
using RimWorld;
using UnityEngine;
using Verse;

namespace RimMandrake.Stillsand
{
    /// <summary>Read-only state reads of the sun, shade and Direct Sun heat (CreatureBehaviors' engine) on the current
    /// map. Static, one string in, one string out, for the bridge's static call. Changes nothing.</summary>
    public static class RM_SunProbe
    {
        /// <summary>The grid's cap on one shadow (RM_MapComponent_ShadeGrid.MaxCastCells, private there).</summary>
        private const float MaxCastCells = 16f;

        private static string F(float v, string fmt = "0.000")
        {
            return float.IsNaN(v) ? "NaN" : v.ToString(fmt);
        }

        private static string Cell(IntVec3 c)
        {
            return c.x + "," + c.z;
        }

        /// <summary>review_005 SR5-6: "defName" = the sun lines on that garment's card; "pawnId" = what the pawn wears against the sun.</summary>
        public static string Ward(string arg)
        {
            try
            {
                arg = (arg ?? "").Trim();
                ThingDef def = DefDatabase<ThingDef>.GetNamedSilentFail(arg);
                if (def != null)
                {
                    var lines = new List<string>();
                    foreach (StatDrawEntry e in def.SpecialDisplayStats(StatRequest.For(def, null)))
                    {
                        if (e.LabelCap.ToString().ToLowerInvariant().Contains("sun"))
                            lines.Add(e.category?.defName + " | " + e.LabelCap + " | " + e.ValueString + " | " + e.GetExplanationText(StatRequest.For(def, null)));
                    }
                    return def.defName + " card: " + (lines.Count == 0 ? "NO SUN LINE" : string.Join(" ## ", lines));
                }
                Pawn p = Find.CurrentMap?.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == arg);
                if (p == null) return "not found";
                return p.ThingID + " ward=" + F(RimMandrake.CreatureBehaviors.RM_SunWard.WornWard(p)) + " names=" + RimMandrake.CreatureBehaviors.RM_SunWard.WornWardNames(p);
            }
            catch (Exception e) { return "ERR " + e; }
        }

        /// <summary>The sun of the current map.</summary>
        public static string Sun(string _)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null)
                {
                    return "REFUSED: no current map";
                }
                StringBuilder sb = new StringBuilder();
                RM_MapComponent_PinnedSun pin = RM_MapComponent_PinnedSun.For(map);
                RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
                sb.Append("biome=").Append(map.Biome?.defName);
                if (map.Tile.Valid && Find.WorldGrid != null)
                {
                    Vector2 ll = Find.WorldGrid.LongLatOf(map.Tile);
                    sb.Append(" tile=").Append(map.Tile.ToString()).Append(" long=").Append(F(ll.x, "0.00")).Append(" lat=").Append(F(ll.y, "0.00"));
                }
                else
                {
                    sb.Append(" tile=invalid");
                }
                sb.Append(" planetGeometryDef=").Append(RM_PlanetSunGeometry.DefName ?? "none")
                  .Append(" planetFixedSun=").Append(RM_PlanetSunGeometry.FixedSun).Append('\n');

                if (pin != null)
                {
                    Vector2 d = pin.ShadowDirection;
                    Vector2 rv = pin.RenderedShadowVector;
                    sb.Append("pin: active=").Append(pin.IsActive).Append(" shadowOnly=").Append(pin.PinsShadowOnly)
                      .Append(" hasExt=").Append(pin.Extension != null)
                      .Append(" elev=").Append(F(pin.SunElevationDegrees, "0.00"))
                      .Append(" shadowDir=(").Append(F(d.x)).Append(',').Append(F(d.y)).Append(')')
                      .Append(" bearingToSun=").Append(F(BearingToSun(d), "0.0"))
                      .Append(" lenPerHeight=").Append(F(pin.ShadowLengthPerHeight))
                      .Append(" renderedVector=(").Append(F(rv.x)).Append(',').Append(F(rv.y)).Append(")\n");
                }
                else
                {
                    sb.Append("pin: no RM_MapComponent_PinnedSun\n");
                }

                if (grid != null)
                {
                    Vector2 gd = grid.SunShadowDirection;
                    sb.Append("grid: sunHeatActive=").Append(grid.SunHeatActive).Append(" directional=").Append(grid.IsDirectional)
                      .Append(" drawsRealShade=").Append(grid.DrawsRealShade)
                      .Append(" elev=").Append(F(grid.SunElevationDegrees, "0.00"))
                      .Append(" shadowDir=(").Append(F(gd.x)).Append(',').Append(F(gd.y)).Append(')')
                      .Append(" bearingToSun=").Append(grid.IsDirectional ? F(BearingToSun(gd), "0.0") : "n/a")
                      .Append(" lenPerHeight=").Append(F(grid.SunLengthPerHeight))
                      .Append(" fullSunOffsetC=").Append(F(grid.EffectiveHeatOffsetC, "0.0"))
                      .Append(" version=").Append(grid.GridVersion)
                      .Append(" mountainBandCells=").Append(grid.MountainBandCells).Append('\n');
                }
                else
                {
                    sb.Append("grid: no RM_MapComponent_ShadeGrid\n");
                }

                sb.Append("weather=").Append(map.weatherManager?.curWeather?.defName)
                  .Append(" weatherSunFactor=").Append(F(RM_WeatherSenseExtension.SunFactor(map)))
                  .Append(" skyGlow=").Append(F(map.skyManager.CurSkyGlow))
                  .Append(" outdoorTemp=").Append(F(map.mapTemperature.OutdoorTemp, "0.0"))
                  .Append(" hour=").Append(F(GenLocalDate.HourFloat(map), "0.00")).Append('\n');

                sb.Append("settings: shadeGrid=").Append(RM_CreatureBehaviorsSettings.shadeGridEnabled)
                  .Append(" directSun=").Append(RM_CreatureBehaviorsSettings.sunHeatEnabled)
                  .Append(" strength=").Append(F(RM_CreatureBehaviorsSettings.sunHeatStrength, "0.00"))
                  .Append(" zenithC=").Append(F(RM_CreatureBehaviorsSettings.directSunZenithC, "0.0"))
                  .Append(" weatherDims=").Append(RM_CreatureBehaviorsSettings.directSunWeatherDims)
                  .Append(" pinnedSun=").Append(RM_CreatureBehaviorsSettings.pinnedSunEnabled)
                  .Append(" directional=").Append(RM_CreatureBehaviorsSettings.directionalShadeEnabled)
                  .Append(" movingShade=").Append(RM_CreatureBehaviorsSettings.movingShadeEnabled)
                  .Append(" sandGlare=").Append(RM_CreatureBehaviorsSettings.sandGlareEnabled)
                  .Append(" parasol=").Append(RM_CreatureBehaviorsSettings.parasolShadeEnabled)
                  .Append(" tent=").Append(RM_CreatureBehaviorsSettings.shadeTentEnabled)
                  .Append(" lee=").Append(RM_CreatureBehaviorsSettings.sunShieldEnabled)
                  .Append(" mountain=").Append(RM_CreatureBehaviorsSettings.mountainShadeEnabled)
                  .Append(" canopy=").Append(RM_CreatureBehaviorsSettings.treeCanopyShadeEnabled);
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        /// <summary>One cell: "x,z".</summary>
        public static string At(string xz)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null)
                {
                    return "REFUSED: no current map";
                }
                if (!TryParseCell(xz, out IntVec3 c) || !c.InBounds(map))
                {
                    return "REFUSED: give \"x,z\" inside the map, got \"" + xz + "\"";
                }
                RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
                StringBuilder sb = new StringBuilder();
                sb.Append("cell=").Append(Cell(c)).Append(" terrain=").Append(c.GetTerrain(map)?.defName)
                  .Append(" roof=").Append(map.roofGrid.RoofAt(c)?.defName ?? "none")
                  .Append(" usesOutdoorTemp=").Append(c.UsesOutdoorTemperature(map))
                  .Append(" inSunlight(vanilla)=").Append(c.InSunlight(map))
                  .Append(" glow=").Append(F(map.glowGrid.GroundGlowAt(c))).Append('\n');
                float baseT = GenTemperature.GetTemperatureForCell(c, map);
                if (grid == null)
                {
                    sb.Append("grid: none\nambient=").Append(F(baseT, "0.0"));
                    return sb.ToString();
                }
                AppendCellShade(sb, map, grid, c);

                // Felt temperature of a size-1 pawn with no parasol standing here (the same route as SunOffsetFor).
                float exposure = grid.ExposureAt(c);
                float weather = RM_CreatureBehaviorsSettings.directSunWeatherDims ? RM_WeatherSenseExtension.SunFactor(map) : 1f;
                float sunAdd = grid.SunHeatActive
                    ? RM_DirectSun.FeltOffsetC(exposure * weather, grid.EffectiveHeatOffsetC, RM_CreatureBehaviorsSettings.sunHeatStrength, 1f)
                    : 0f;
                sb.Append("ambient=").Append(F(baseT, "0.0")).Append(" sunAddedSize1=").Append(F(sunAdd, "0.0"))
                  .Append(" feltSize1=").Append(F(baseT + sunAdd, "0.0"))
                  .Append(" (exposure ").Append(F(exposure)).Append(" x weather ").Append(F(weather))
                  .Append(" x fullSun ").Append(F(grid.EffectiveHeatOffsetC, "0.0")).Append("C x strength ")
                  .Append(F(RM_CreatureBehaviorsSettings.sunHeatStrength, "0.00")).Append(")\n");
                sb.Append("scaldExposed=").Append(RM_Hediff_SunScald.ExposedAt(map, c));
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        /// <summary>One pawn on the current map, by ThingID or short name.</summary>
        public static string Pawn(string idOrName)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null)
                {
                    return "REFUSED: no current map";
                }
                string key = (idOrName ?? "").Trim();
                Verse.Pawn p = map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => x.ThingID == key)
                    ?? map.mapPawns.AllPawnsSpawned.FirstOrDefault(x => string.Equals(x.LabelShort, key, StringComparison.OrdinalIgnoreCase)
                        || string.Equals(x.Name?.ToStringShort, key, StringComparison.OrdinalIgnoreCase));
                if (p == null)
                {
                    return "REFUSED: no spawned pawn \"" + key + "\" on the current map";
                }
                StringBuilder sb = new StringBuilder();
                IntVec3 c = p.Position;
                sb.Append("pawn=").Append(p.ThingID).Append(" name=").Append(p.LabelShort).Append(" race=").Append(p.def.defName)
                  .Append(" xenotype=").Append(p.genes?.Xenotype?.defName ?? "none")
                  .Append(" bodySize=").Append(F(p.BodySize, "0.00"))
                  .Append(" bodyFactor=").Append(F(RM_DirectSun.BodyFactor(p.BodySize), "0.00"))
                  .Append(" cell=").Append(Cell(c)).Append('\n');

                RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
                if (grid != null)
                {
                    AppendCellShade(sb, map, grid, c);
                }
                float worn = RM_ShadeGear.WornCover(p, out Apparel best);
                RM_MapComponent_ShadeGrid active = RM_SunHeatPatches.ActiveGridFor(p);
                float exposureFor = active != null ? active.ExposureFor(p) : 0f;
                float sunAdd = active != null ? RM_SunHeatPatches.SunOffsetFor(p, active) : 0f;
                float ambient = p.AmbientTemperature;
                sb.Append("wornCover=").Append(F(worn)).Append(" parasol=").Append(best?.def.defName ?? "none")
                  .Append(" sunWard=").Append(F(RM_SunWard.WornWard(p)))
                  .Append(" directSunActiveForPawn=").Append(active != null)
                  .Append(" exposureFor=").Append(F(exposureFor)).Append(" sunShare=").Append(F(exposureFor))
                  .Append(" shadeShare=").Append(F(1f - exposureFor)).Append('\n');
                FloatRange comfy = p.ComfortableTemperatureRange();
                FloatRange safe = p.SafeTemperatureRange();
                sb.Append("ambientTemperature=").Append(F(ambient, "0.0"))
                  .Append(" base=").Append(F(ambient - sunAdd, "0.0"))
                  .Append(" sunAdded=").Append(F(sunAdd, "0.0"))
                  .Append(" cellTemp=").Append(F(GenTemperature.GetTemperatureForCell(c, map), "0.0"))
                  .Append(" comfortable=").Append(F(comfy.min, "0.0")).Append("..").Append(F(comfy.max, "0.0"))
                  .Append(" safe=").Append(F(safe.min, "0.0")).Append("..").Append(F(safe.max, "0.0")).Append('\n');

                Hediff hs = p.health?.hediffSet?.GetFirstHediffOfDef(HediffDefOf.Heatstroke);
                sb.Append("heatstroke=").Append(hs != null ? F(hs.Severity) : "none");
                if (p.health?.hediffSet != null)
                {
                    foreach (Hediff h in p.health.hediffSet.hediffs)
                    {
                        bool scald = h is RM_Hediff_SunScald
                            || (h is HediffWithComps hc && hc.comps != null
                                && hc.comps.Any(k => k.GetType().Name == "RM_HediffComp_SunlightScald"));
                        string dn = h.def.defName;
                        if (scald || dn.IndexOf("Glare", StringComparison.OrdinalIgnoreCase) >= 0
                            || dn.IndexOf("Scald", StringComparison.OrdinalIgnoreCase) >= 0)
                        {
                            sb.Append(' ').Append(dn).Append('=').Append(F(h.Severity)).Append(scald ? "(scald)" : "");
                        }
                    }
                }
                sb.Append('\n');
                // The engine has no heat-tolerant flag: Direct Sun applies to every pawn alike (scaled by body size).
                // What it does have: glare-blind protection (a gene or eye cover, RM_GlareBlind.EyesProtected), and the
                // race's own comfortable range above.
                sb.Append("heatTolerantFlag=none-in-engine glareProtected=").Append(RM_GlareBlind.EyesProtected(p))
                  .Append(" glareAdaptedGene=").Append(p.genes != null && p.genes.GenesListForReading.Any(g => g.Active && g.def.defName == "RM_GlareAdapted"))
                  .Append(" raceComfyMax=").Append(F(p.def.GetStatValueAbstract(StatDefOf.ComfyTemperatureMax), "0.0"));
                return sb.ToString();
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        /// <summary>Things on the current map that put shade into the grid, up to 40 lines.</summary>
        /// <summary>The drawn shade layer's own report (shadows built, moving shades drawn last frame: ST-3).</summary>
        public static string Overlay(string _)
        {
            try { return RimMandrake.CreatureBehaviors.RM_ShadeOverlay.CrownShadowReport(Find.CurrentMap); }
            catch (System.Exception e) { return "ERR " + e.Message; }
        }

        public static string Casters(string _)
        {
            try
            {
                Map map = Find.CurrentMap;
                if (map == null)
                {
                    return "REFUSED: no current map";
                }
                RM_MapComponent_ShadeGrid grid = RM_MapComponent_ShadeGrid.For(map);
                float lph = grid?.SunLengthPerHeight ?? 0f;
                Vector2 dir = grid?.SunShadowDirection ?? Vector2.zero;
                List<string> lines = new List<string>();
                lines.Add("lenPerHeight=" + F(lph) + " shadowDir=(" + F(dir.x) + "," + F(dir.y) + ") directional=" + (grid?.IsDirectional ?? false)
                    + " tipShade=" + F(grid?.CastTipShade ?? 0f));

                // 1. Moving casters (living bodies with castShadeHeight > 0).
                foreach (Verse.Pawn p in map.mapPawns.AllPawnsSpawned)
                {
                    RM_Comp_ShadowCaster sc = p.TryGetComp<RM_Comp_ShadowCaster>();
                    if (sc == null || !sc.CastsMovingShade)
                    {
                        continue;
                    }
                    RM_CompProperties_ShadowCaster pr = sc.Props;
                    float len = grid != null && grid.IsDirectional ? RM_SunHeatMath.ShadowLength(pr.castShadeHeight, lph, MaxCastCells) : 0f;
                    IntVec3 probe = DownSun(p.Position, dir, pr.castShadeRadius + Mathf.Max(1f, len * 0.5f));
                    lines.Add("MOVING " + p.def.defName + " " + p.ThingID + " @" + Cell(p.Position) + " height=" + F(pr.castShadeHeight, "0.0")
                        + " radius=" + pr.castShadeRadius + " depth=" + F(pr.castShadeDepth, "0.00") + (pr.castShadeDepth >= 1f ? " FULL" : " PARTIAL")
                        + " shadowLen=" + F(len, "0.0") + " movingShadeAtBody=" + F(grid?.MovingShadeAt(p.Position) ?? 0f)
                        + " movingShadeDownSun@" + Cell(probe) + "=" + F(probe.InBounds(map) ? grid?.MovingShadeAt(probe) ?? 0f : 0f));
                }

                // 2. Shade gear buildings (tent footprints, lees: the skull and the ribs).
                List<Thing> all = map.listerThings.AllThings;
                foreach (Thing t in all)
                {
                    if (!(t is Building))
                    {
                        continue;
                    }
                    RM_CompProperties_ShadeGear g = t.def.GetCompProperties<RM_CompProperties_ShadeGear>();
                    if (g == null || g.mode == RM_ShadeGearMode.wearer)
                    {
                        continue;
                    }
                    float depth = RM_ShadeGear.DepthOf(t, g);
                    CellRect r = t.OccupiedRect();
                    string what = g.mode == RM_ShadeGearMode.footprint
                        ? "footprint " + r.Width + "x" + r.Height
                        : "lee leeHeight=" + F(g.leeHeight, "0.0") + " leeLen=" + F(Mathf.Max(1f, grid != null && grid.IsDirectional
                            ? RM_SunHeatMath.ShadowLength(g.leeHeight, lph, MaxCastCells) : g.fallbackLeeCells), "0.0");
                    lines.Add("GEAR " + t.def.defName + " @" + Cell(t.Position) + " rect=" + Cell(new IntVec3(r.minX, 0, r.minZ)) + "-" + Cell(new IntVec3(r.maxX, 0, r.maxZ))
                        + " " + what + " depth=" + F(depth, "0.00") + (depth >= 1f ? " FULL" : depth > 0f ? " PARTIAL" : " OFF(setting)")
                        + " (vanilla drawn shadow staticSunShadowHeight=" + F(t.def.staticSunShadowHeight, "0.00") + ", not used by grid)");
                }

                // 3. Static solid casters, grouped by def (walls, rock, buildings). Natural rock counted in one line.
                Dictionary<ThingDef, int> counts = new Dictionary<ThingDef, int>();
                Dictionary<ThingDef, IntVec3> first = new Dictionary<ThingDef, IntVec3>();
                int rock = 0;
                foreach (Thing t in all)
                {
                    if (!(t is Building) || t.def.HasComp(typeof(RM_CompShadeGear)))
                    {
                        continue;
                    }
                    float h = SolidHeight(t.def);
                    if (h <= 0f)
                    {
                        continue;
                    }
                    if (t.def.building != null && t.def.building.isNaturalRock)
                    {
                        rock++;
                        continue;
                    }
                    counts.TryGetValue(t.def, out int n);
                    counts[t.def] = n + 1;
                    if (n == 0)
                    {
                        first[t.def] = t.Position;
                    }
                }
                lines.Add("STATIC naturalRock cells=" + rock + " height=1.0 FULL (cast tapers to tip shade)");
                foreach (KeyValuePair<ThingDef, int> kv in counts.OrderByDescending(k => SolidHeight(k.Key)))
                {
                    float h = SolidHeight(kv.Key);
                    lines.Add("STATIC " + kv.Key.defName + " x" + kv.Value + " first@" + Cell(first[kv.Key]) + " height=" + F(h, "0.00")
                        + " shadowLen=" + F(RM_SunHeatMath.ShadowLength(h, lph, MaxCastCells), "0.0") + " FULL (tapers to tip)");
                }

                if (lines.Count > 40)
                {
                    int cut = lines.Count - 39;
                    lines = lines.Take(39).ToList();
                    lines.Add("... " + cut + " more lines cut");
                }
                return string.Join("\n", lines);
            }
            catch (Exception e)
            {
                return "ERROR: " + e;
            }
        }

        // ── helpers ──────────────────────────────────────────────────────

        /// <summary>The cell's layers, shade and exposure, the engine's cause word, and the up-sun source.</summary>
        private static void AppendCellShade(StringBuilder sb, Map map, RM_MapComponent_ShadeGrid grid, IntVec3 c)
        {
            float roof = grid.RoofShadeAt(c);
            float cast = grid.CastShadeAt(c);
            float canopy = grid.CanopyShadeAt(c);
            float mountain = grid.MountainShadeAt(c);
            float gear = grid.GearShadeAt(c);
            float moving = grid.MovingShadeAt(c);
            float glare = grid.GlareFloorAt(c);
            float light = grid.LightAt(c);
            float shade = grid.ShadeAt(c);
            float exposure = grid.ExposureAt(c);
            float plantShade = grid.LightShadeAt(c, null, out string lightCause);
            sb.Append("shade=").Append(F(shade)).Append(" sunShare(exposure)=").Append(F(exposure))
              .Append(" layers: roof=").Append(F(roof)).Append(" cast=").Append(F(cast)).Append(" (canopy=").Append(F(canopy))
              .Append(" mountain=").Append(F(mountain)).Append(") gear=").Append(F(gear)).Append(" moving=").Append(F(moving))
              .Append(" glareFloor=").Append(F(glare)).Append(" light=").Append(F(light))
              .Append(" plantLightShare=").Append(F(1f - plantShade)).Append('\n');

            string engineCause = grid.ShadeCauseAt(c) ?? "none";
            string cause;
            string source = "";
            if (!c.UsesOutdoorTemperature(map))
            {
                cause = "indoors";
            }
            else
            {
                float best = Mathf.Max(Mathf.Max(roof, cast), Mathf.Max(gear, moving));
                if (best <= 0.001f)
                {
                    cause = "none";
                }
                else if (roof >= best)
                {
                    cause = "roof";
                }
                else if (canopy >= best)
                {
                    cause = "canopy";
                    source = " species=" + (grid.CanopySpeciesAt(c)?.defName ?? "?");
                }
                else if (mountain >= best)
                {
                    cause = "mountain";
                }
                else if (cast >= best)
                {
                    cause = "building-cast";
                    source = UpSunSolid(map, c, grid);
                }
                else if (gear >= best)
                {
                    cause = "gear";
                    source = GearSource(map, c, grid);
                }
                else
                {
                    cause = "moving-creature";
                    source = MovingSource(map, c);
                }
            }
            sb.Append("cause=").Append(cause).Append(source).Append(" engineCause=").Append(engineCause).Append('\n');
        }

        /// <summary>The solid up-sun whose cast reaches this cell (nearest first).</summary>
        private static string UpSunSolid(Map map, IntVec3 c, RM_MapComponent_ShadeGrid grid)
        {
            if (!grid.IsDirectional)
            {
                return " source=ring(no sun direction)";
            }
            Vector2 d = grid.SunShadowDirection;
            for (float s = 0.5f; s <= MaxCastCells + 0.5f; s += 0.5f)
            {
                IntVec3 q = new IntVec3(Mathf.RoundToInt(c.x - d.x * s), 0, Mathf.RoundToInt(c.z - d.y * s));
                if (q == c || !q.InBounds(map))
                {
                    continue;
                }
                foreach (Thing t in q.GetThingList(map))
                {
                    float h = 0f;
                    if (t is Building && !t.def.HasComp(typeof(RM_CompShadeGear)))
                    {
                        h = SolidHeight(t.def);
                    }
                    else if (t is Plant pl && RM_MapComponent_ShadeGrid.IsShadeTree(pl.def))
                    {
                        h = 1f; // a trunk strip; its exact height is the grid's own
                    }
                    if (h > 0f && RM_SunHeatMath.ShadowLength(h, grid.SunLengthPerHeight, MaxCastCells) + 0.75f >= s)
                    {
                        return " source=" + t.def.defName + "@" + Cell(q) + " height=" + F(h, "0.00") + " dist=" + F(s, "0.0");
                    }
                }
            }
            return " source=?";
        }

        private static string GearSource(Map map, IntVec3 c, RM_MapComponent_ShadeGrid grid)
        {
            foreach (Thing t in c.GetThingList(map))
            {
                RM_CompProperties_ShadeGear g = t.def.GetCompProperties<RM_CompProperties_ShadeGear>();
                if (g != null && g.mode == RM_ShadeGearMode.footprint)
                {
                    return " source=" + t.def.defName + "@" + Cell(t.Position) + " footprint";
                }
            }
            Vector2 d = grid.IsDirectional ? grid.SunShadowDirection : Vector2.zero;
            if (d != Vector2.zero)
            {
                for (float s = 0.5f; s <= MaxCastCells + 0.5f; s += 0.5f)
                {
                    IntVec3 q = new IntVec3(Mathf.RoundToInt(c.x - d.x * s), 0, Mathf.RoundToInt(c.z - d.y * s));
                    if (!q.InBounds(map))
                    {
                        continue;
                    }
                    foreach (Thing t in q.GetThingList(map))
                    {
                        RM_CompProperties_ShadeGear g = t.def.GetCompProperties<RM_CompProperties_ShadeGear>();
                        if (g != null && g.mode == RM_ShadeGearMode.lee)
                        {
                            return " source=" + t.def.defName + "@" + Cell(t.Position) + " lee dist=" + F(s, "0.0");
                        }
                    }
                }
            }
            foreach (RM_ParasolWearer w in grid.ParasolWearers)
            {
                if (w.pawn != null && w.pawn.Position.DistanceTo(c) <= 1.5f)
                {
                    return " source=parasol of " + w.pawn.ThingID;
                }
            }
            return " source=?";
        }

        private static string MovingSource(Map map, IntVec3 c)
        {
            Verse.Pawn bestP = null;
            float bestD = float.MaxValue;
            foreach (Verse.Pawn p in map.mapPawns.AllPawnsSpawned)
            {
                RM_Comp_ShadowCaster sc = p.TryGetComp<RM_Comp_ShadowCaster>();
                if (sc == null || !sc.CastsMovingShade)
                {
                    continue;
                }
                float dd = p.Position.DistanceTo(c);
                if (dd < bestD)
                {
                    bestD = dd;
                    bestP = p;
                }
            }
            return bestP == null ? " source=?" : " source=" + bestP.def.defName + " " + bestP.ThingID + "@" + Cell(bestP.Position) + " dist=" + F(bestD, "0.0");
        }

        /// <summary>The grid's height rule for a solid (RM_MapComponent_ShadeGrid.CasterHeight).</summary>
        private static float SolidHeight(ThingDef def)
        {
            float h = def.staticSunShadowHeight;
            if (def.fillPercent >= 0.8f)
            {
                h = Mathf.Max(h, def.fillPercent);
            }
            return h;
        }

        private static IntVec3 DownSun(IntVec3 c, Vector2 dir, float cells)
        {
            return new IntVec3(Mathf.RoundToInt(c.x + dir.x * cells), 0, Mathf.RoundToInt(c.z + dir.y * cells));
        }

        /// <summary>Bearing toward the sun, degrees clockwise from north, from the shadow direction (which points away).</summary>
        private static float BearingToSun(Vector2 shadowDir)
        {
            float b = Mathf.Atan2(-shadowDir.x, -shadowDir.y) * Mathf.Rad2Deg;
            return b < 0f ? b + 360f : b;
        }

        private static bool TryParseCell(string s, out IntVec3 c)
        {
            c = IntVec3.Invalid;
            if (string.IsNullOrEmpty(s))
            {
                return false;
            }
            string[] parts = s.Trim().Trim('(', ')').Split(',');
            if (parts.Length == 2 && int.TryParse(parts[0].Trim(), out int x) && int.TryParse(parts[1].Trim(), out int z))
            {
                c = new IntVec3(x, 0, z);
                return true;
            }
            if (parts.Length == 3 && int.TryParse(parts[0].Trim(), out x) && int.TryParse(parts[2].Trim(), out z))
            {
                c = new IntVec3(x, 0, z);
                return true;
            }
            return false;
        }
    }
}
