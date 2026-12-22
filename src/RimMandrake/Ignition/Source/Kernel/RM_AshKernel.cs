// Ash (contract AshAndBurn, bar ash): lofted ash rides the local wind like the smoke it leaves with, settles a share of
// itself on each cell it crosses, never on a roofed cell, and builds a sparse saved depth. The kernel reports each cell
// whose depth crosses the burial depth; the game buries that cell's loose supplies under a mound and gives them back
// when ShouldReveal holds (a sweep or the rain took the ash down). Verse-free: SelfTest/AshTests.cs compiles it.
using System;
using System.Collections.Generic;

namespace RimMandrake.Ignition
{
    public struct AshParcel
    {
        public double X;
        public double Y;
        public double Mass;
        /// <summary>Air steps aloft: the parcel's spread grows with it, as a smoke puff's does.</summary>
        public double Age;

        public AshParcel(double x, double y, double mass, double age = 0.0)
        {
            X = x;
            Y = y;
            Mass = mass;
            Age = age;
        }
    }

    public struct AshSnapshot
    {
        public List<AshParcel> Parcels;
        public double LostMass;
    }

    public sealed class RM_AshKernel
    {
        /// <summary>Cells per air step per unit of wind strength: the same drift as RM_PlumeKernel's puffs, because ash
        /// leaves a fire in its smoke and must land where that smoke is seen to go.</summary>
        public const double DriftPerStrength = 0.36;
        /// <summary>Share of a parcel's mass that settles on the cell under it each air step. At ordinary wind (about one
        /// cell a step) most ash lands within about four cells, so a path beside a fire takes it and the far map does not.</summary>
        public const double SettleShare = 0.25;
        /// <summary>Spread (cells squared) a parcel gains per air step: the diffusive part of RM_PlumeKernel's puff spread law
        /// (RM_PlumeKernel.DiffusiveGrowth), so ash lands across the width of the smoke it rides with, not on a one-cell line;
        /// ash lands within a few steps, before the puffs' turbulent widening matters.</summary>
        public const double SpreadPerStep = 0.20;
        /// <summary>A parcel lighter than this lands whole where it is: it would add nothing a player can see, and it keeps
        /// the parcel list from growing with dust.</summary>
        public const double LandWholeMass = 0.002;
        /// <summary>Ash depth (sand depth units) that covers a loose stack: Moving Dunes buries at 0.6 of sand; ash is
        /// lighter and drifts over a stack sooner, and at this depth a dropped steel stack no longer shows through.</summary>
        public const double BuryDepth = 0.35;
        /// <summary>Depth at or below which a buried stack shows again. Well below BuryDepth, so a thin new dusting over a
        /// just-recovered stack does not bury it again at once.</summary>
        public const double RevealDepth = 0.12;
        /// <summary>Depth the rain washes off an exposed cell per air step at full rain rate: a heavy rain clears burial
        /// depth in about half a game hour, a drizzle in hours.</summary>
        public const double RainClearPerStep = 0.012;

        private readonly int width;
        private readonly int height;
        private List<AshParcel> parcels = new List<AshParcel>();
        private readonly HashSet<int> cells = new HashSet<int>();

        public RM_AshKernel(int width, int height)
        {
            this.width = width;
            this.height = height;
        }

        public IReadOnlyList<AshParcel> Parcels => parcels;
        public IEnumerable<int> AshCells => cells;
        public int AshCellCount => cells.Count;
        /// <summary>Ash that fell on a roof or a wall top, or left the map (cumulative; kept for the mass balance).</summary>
        public double LostMass { get; private set; }

        public double AirborneMass
        {
            get
            {
                double s = 0;
                for (int i = 0; i < parcels.Count; i++) s += parcels[i].Mass;
                return s;
            }
        }

        public void Emit(double x, double y, double mass)
        {
            if (mass > 0 && !double.IsNaN(mass)) parcels.Add(new AshParcel(x, y, mass));
        }

        /// <summary>One air step: move each parcel with the local wind, settle its share on the exposed cell under it,
        /// merge parcels that share a cell, and wash exposed ash with the rain. Returns the cells (y * width + x) that
        /// reached BuryDepth in this step and still hold it after the rain. Off: the airborne residual is dropped and nothing lands; rain still washes.</summary>
        public List<int> Step(float[] depth, Func<int, int, bool> exposed, Func<double, double, WindSample> windAt, bool enabled,
                              double rainRate)
        {
            var crossed = new List<int>();
            if (!enabled)
            {
                parcels.Clear();
            }
            else
            {
                var merged = new Dictionary<long, int>();
                var next = new List<AshParcel>(parcels.Count);
                for (int k = 0; k < parcels.Count; k++)
                {
                    AshParcel p = parcels[k];
                    WindSample w = windAt(p.X, p.Y);
                    double outsideBefore = OutsideDistance(p.X, p.Y);
                    p.X += DriftPerStrength * w.Vx;
                    p.Y += DriftPerStrength * w.Vy;
                    p.Age += 1.0;
                    int x = (int)Math.Round(p.X), y = (int)Math.Round(p.Y);
                    double settle = p.Mass < LandWholeMass ? p.Mass : p.Mass * SettleShare;
                    if (x < 0 || y < 0 || x >= width || y >= height)
                    {
                        // Off the map. Each step's share settles as on the map: lost beyond the edge, except the part of
                        // its spread that reaches the map's edge cells. Ash that leaves, or drifts along beyond the edge,
                        // is then gone. Ash a map-wide fall lofted beyond the upwind edge (RM_AshStormKernel.EmitFall) blows
                        // in and lands like the ash lofted over the map, so the upwind edge strip is not left bare.
                        double outsideAfter = OutsideDistance(p.X, p.Y);
                        p.Mass -= settle;
                        if (outsideAfter <= 2.0 * Math.Sqrt(SpreadPerStep * p.Age) + 1.0)
                            Settle(depth, p.X, p.Y, p.Age, settle, exposed, crossed);
                        else
                            LostMass += settle;
                        if (outsideAfter >= outsideBefore)
                        {
                            LostMass += p.Mass;
                            continue;
                        }
                    }
                    else
                    {
                        p.Mass -= settle;
                        Settle(depth, p.X, p.Y, p.Age, settle, exposed, crossed);
                    }
                    if (p.Mass <= 0) continue;
                    long i = ((long)y << 32) | (uint)x;
                    if (merged.TryGetValue(i, out int at))
                    {
                        AshParcel q = next[at];
                        double m = q.Mass + p.Mass;
                        next[at] = new AshParcel((q.X * q.Mass + p.X * p.Mass) / m, (q.Y * q.Mass + p.Y * p.Mass) / m, m,
                                                 (q.Age * q.Mass + p.Age * p.Mass) / m);
                    }
                    else
                    {
                        merged[i] = next.Count;
                        next.Add(p);
                    }
                }
                parcels = next;
            }
            if (rainRate > 0 && cells.Count > 0)
            {
                double wash = RainClearPerStep * Math.Min(1.0, rainRate);
                var dry = new List<int>();
                foreach (int i in cells)
                {
                    if (!exposed(i % width, i / width)) continue;
                    depth[i] = (float)Math.Max(0.0, depth[i] - wash);
                    if (depth[i] <= 0f) dry.Add(i);
                }
                foreach (int i in dry) cells.Remove(i);
                // a cell the same step's rain washed back under burial depth buries nothing
                crossed.RemoveAll(i => depth[i] < BuryDepth);
            }
            return crossed;
        }

        /// <summary>How far (cells) the point (x, y) lies outside the map's cells (0 on the map).</summary>
        private double OutsideDistance(double x, double y)
        {
            double dx = Math.Max(0.0, Math.Max(-0.5 - x, x - (width - 0.5)));
            double dy = Math.Max(0.0, Math.Max(-0.5 - y, y - (height - 0.5)));
            return Math.Sqrt(dx * dx + dy * dy);
        }

        /// <summary>Lay `amount` around (x, y) over a Gaussian of variance SpreadPerStep * age: each share lands on its cell
        /// when that cell is on the map and exposed, else it is lost (a roof, a wall top, off the map).</summary>
        private void Settle(float[] depth, double x, double y, double age, double amount, Func<int, int, bool> exposed, List<int> crossed)
        {
            if (amount <= 0) return;
            int cx = (int)Math.Round(x), cy = (int)Math.Round(y);
            double v = SpreadPerStep * Math.Max(0.0, age);
            if (v < 0.05)
            {
                if (cx >= 0 && cy >= 0 && cx < width && cy < height && exposed(cx, cy)) Lay(depth, cy * width + cx, amount, crossed);
                else LostMass += amount;
                return;
            }
            int r = (int)Math.Ceiling(2.0 * Math.Sqrt(v));
            // The Gaussian is separable: exp(-(ex^2 + ey^2) / 2v) = exp(-ex^2 / 2v) * exp(-ey^2 / 2v). A weight per column
            // and per row costs 2(2r + 1) exponentials, not 2(2r + 1)^2. A map-wide fall's full parcel load (the upwind
            // edge strip fed from beyond the map) settles in about the time the bare edge strip's lighter load took.
            int n = 2 * r + 1;
            if (weightX == null || weightX.Length < n) { weightX = new double[n]; weightY = new double[n]; }
            double sumX = 0, sumY = 0;
            for (int k = 0; k < n; k++)
            {
                double ex = cx + k - r - x, ey = cy + k - r - y;
                weightX[k] = Math.Exp(-(ex * ex) / (2.0 * v));
                weightY[k] = Math.Exp(-(ey * ey) / (2.0 * v));
                sumX += weightX[k];
                sumY += weightY[k];
            }
            double sum = sumX * sumY;
            for (int ky = 0; ky < n; ky++)
                for (int kx = 0; kx < n; kx++)
                {
                    double share = amount * weightX[kx] * weightY[ky] / sum;
                    int tx = cx + kx - r, ty = cy + ky - r;
                    if (tx >= 0 && ty >= 0 && tx < width && ty < height && exposed(tx, ty)) Lay(depth, ty * width + tx, share, crossed);
                    else LostMass += share;
                }
        }

        private double[] weightX, weightY;

        private void Lay(float[] depth, int i, double amount, List<int> crossed)
        {
            if (amount <= 0) return;
            float before = depth[i];
            depth[i] = (float)(before + amount);
            cells.Add(i);
            if (before < BuryDepth && depth[i] >= BuryDepth) crossed.Add(i);
        }

        /// <summary>A sweep takes all the ash off a cell. Returns the depth removed (0 off the map).</summary>
        public double Sweep(float[] depth, int x, int y)
        {
            if (x < 0 || y < 0 || x >= width || y >= height) return 0;
            int i = y * width + x;
            double d = depth[i];
            depth[i] = 0f;
            cells.Remove(i);
            return d;
        }

        /// <summary>Someone outside the kernel wrote depth[i] (Moving Dunes drifting the ash): keep the set of ash cells
        /// right for that one cell, so the rain and the mounds see it. Off the array: nothing.</summary>
        public void NoteDepth(float[] depth, int i)
        {
            if (i < 0 || i >= depth.Length) return;
            if (depth[i] > 0f) cells.Add(i);
            else cells.Remove(i);
        }

        public static bool ShouldReveal(double depth) => depth <= RevealDepth;

        /// <summary>What a write of a cell's ash depth from outside the kernel (Moving Dunes' drift, through SetAshDepth) does
        /// to the cell's loose items: +1 buries them (a rise to or through burial depth), -1 gives them back (a fall from
        /// above the reveal depth to it), 0 nothing.</summary>
        public static int OutsideCrossing(double before, double after)
        {
            if (before < BuryDepth && after >= BuryDepth) return 1;
            if (!ShouldReveal(before) && ShouldReveal(after)) return -1;
            return 0;
        }

        /// <summary>The most depth Ignition registers for its ash with Moving Dunes' powder registry. Moving Dunes clamps
        /// every write of the powder to it (ProviderDuneField.Write, RM_DuneKernel.SetDepthHysteretic), and a slab taken
        /// from a deeper cell would cut the cell down to it. Ignition's ash has no ceiling (the measured deepest bank,
        /// Pyrelands 1.0.6 on Steve2, 2026-12-21: 3.36), so the most is far above any depth a sky lays: the drift never
        /// cuts ash. Moving Dunes also scales its supply cap by it; ash has no supply (RM_Dunes_Ash influxPerDay 0).</summary>
        public const float DriftDepthMost = 1000f;

        /// <summary>The most ash clumps vanilla draws on one cell (Filth.MaxThickness; Graphic_Cluster draws a filth's
        /// thickness as that many clumps).</summary>
        public const int FilthThicknessMost = 5;

        /// <summary>How thick the drawn ash filth on a cell is (his words at the 0.2.0 walk, 2026-12-11: "Nothing was ever
        /// "buried" just dirtied"): none under the visible depth, one clump at it, then one more for each quarter of the way
        /// to BuryDepth, the most at burial depth and deeper. It thins again as a sweep or the rain lowers the depth.</summary>
        public static int FilthThickness(double depth, double visibleDepth)
        {
            if (!(depth >= visibleDepth)) return 0;
            double quarter = Math.Max(1e-9, (BuryDepth - visibleDepth) / (FilthThicknessMost - 1));
            return Math.Min(FilthThicknessMost, 1 + (int)Math.Floor((depth - visibleDepth) / quarter + 1e-9));
        }

        /// <summary>The opacity of the grey ash cover at its thinnest visible depth: a dusting greys the ground faintly.</summary>
        public const double CoverDustingOpacity = 0.25;
        /// <summary>Steps of cover opacity the drawn layer keeps (RM_AshShow redraws a cell only when its step changes).
        /// Danger it guards: a redraw on every small rise of the depth would rebuild every map section on every tick of
        /// a map-wide fall; 12 steps keep each step under a tenth of the full cover, below what a player tells apart.</summary>
        public const int CoverLevels = 12;

        /// <summary>How opaque the drawn ash cover is on a cell (his words at the 0.2.0 walk, 2026-12-12: "WAY more ash
        /// needs to stack up on the map and cover things"): none under the visible depth, CoverDustingOpacity at it, rising
        /// with the square root of the depth (thin ash greys the ground soon), whole cover at burial depth and deeper. The
        /// cover follows the depth alone: it stays as long as the ash does (a sweep or the rain lowers it).</summary>
        public static double CoverOpacity(double depth, double visibleDepth)
        {
            if (!(depth >= visibleDepth)) return 0.0;
            double u = Math.Sqrt(Math.Min(1.0, depth / BuryDepth));
            return Math.Max(CoverDustingOpacity, Math.Min(1.0, u));
        }

        /// <summary>Whether the cover at this drawn step hides the cell's ash clumps: wherever the cover draws, it draws the
        /// ash, and the dark vanilla clumps on it read as soot speckle, not as ash (live looks on Steve2, 2026-12-12: over
        /// heavy cover first, then a dark speckled mass over the thinner cover around a fall). The clumps stay as things
        /// (cleaning and the sweep are unchanged): only their drawing stops. Clumps that soot keeps on bare ground draw.</summary>
        public static bool CoverHidesClumps(int coverLevel) => coverLevel > 0;

        /// <summary>The cover's drawn step on a cell: 0 (none) .. CoverLevels (whole).</summary>
        public static int CoverLevel(double depth, double visibleDepth)
        {
            double a = CoverOpacity(depth, visibleDepth);
            return a <= 0.0 ? 0 : Math.Max(1, (int)Math.Round(a * CoverLevels));
        }

        /// <summary>The most opacity the cover has on a cell where a plant stands drawn (not hidden by the ash, not a
        /// tree). Danger it guards (Pyrelands review 020, F6, bar 2 "after ash falls, standing grass shows under the ash and
        /// bare ash shows only where no grass stands"): after days of ash fall every cell is past BuryDepth, the cover was
        /// whole under every tuft, and the grass carpet read as grey ash with pale tufts on it at both zooms. The ground
        /// between the blades now shows mostly through; bare ash beside it keeps the whole cover, and the corner blend
        /// (RM_AshCoverLook) keeps it one smooth cover.</summary>
        public const double CoverOverPlantOpacity = 0.40;

        /// <summary>The cover's opacity on a cell, with a plant standing drawn on it or not.</summary>
        public static double CoverOpacity(double depth, double visibleDepth, bool plantStands)
        {
            double a = CoverOpacity(depth, visibleDepth);
            return plantStands ? Math.Min(a, CoverOverPlantOpacity) : a;
        }

        /// <summary>The cover's drawn step on a cell, with a plant standing drawn on it or not.</summary>
        public static int CoverLevel(double depth, double visibleDepth, bool plantStands)
        {
            double a = CoverOpacity(depth, visibleDepth, plantStands);
            return a <= 0.0 ? 0 : Math.Max(1, (int)Math.Round(a * CoverLevels));
        }

        /// <summary>Depth per redraw step of the cover's relief above burial depth (finding N2 of the Moving Dunes 0.2.5
        /// review, 2026-12-19). The cover's opacity is whole at burial depth, so CoverLevel stops there; but the relief
        /// shade (RM_AshCoverLook.ReliefShade) reads the depth beyond it, and a drifted bank 1.4 deep must be redrawn as
        /// it grows. A tenth of a depth is a fifth of the shade's ramp (RM_AshCoverLook.ReliefFullDrop): coarse enough that
        /// a map-wide fall above burial depth redraws a cell about once per 0.1 of fallen ash (the danger CoverLevels names).</summary>
        public const double ReliefDepthStep = 0.1;
        /// <summary>The most relief steps a cell keeps (fits a byte; depth 0.35 + 250 * 0.1 is far beyond any ash).</summary>
        public const int ReliefStepsMost = 250;

        /// <summary>The relief redraw step of a cell: 0 at burial depth and below (CoverLevel alone decides there), then one
        /// more for each ReliefDepthStep of depth above it. Separate from CoverLevel, so what reads the cover step
        /// (CoverHidesClumps, RM_AshShow.Cover / ClumpsHidden) sees exactly what it saw before.</summary>
        public static int ReliefStep(double depth)
        {
            if (!(depth > BuryDepth)) return 0;
            return Math.Min(ReliefStepsMost, 1 + (int)Math.Floor((depth - BuryDepth) / ReliefDepthStep));
        }

        /// <summary>A plant under this much growth is very small (a seedling: less than a quarter grown, as a player reads it).</summary>
        public const double VerySmallGrowth = 0.25;
        /// <summary>How many times its show-through depth of ash a grown plant stands through before it hides.</summary>
        public const double GrownHideFactor = 6.0;

        /// <summary>Whether ash of `depth` hides a plant (plan.md: ordinary ash leaves grass visible, hides very small plants;
        /// deep ash hides low plants). A plant with a vanilla show-through depth (ThingDef.hideAtSnowOrSandDepth below 1:
        /// grass, bushes) hides above it, as under snow and sand. One with none (a crop) hides under visible ash only while
        /// very small, and so does any very small sown plant (`sown`: the plant can be sown; Moving Dunes gives crops a
        /// show-through depth). A tree never hides.</summary>
        public static bool HidesPlant(double depth, double vanillaHideDepth, bool tree, double growth, double visibleDepth,
            bool sown = false)
        {
            if (tree) return false;
            // a very small sown plant (a seedling) hides under visible ash whatever show-through depth another mod gave it
            if (sown && growth < VerySmallGrowth && depth >= visibleDepth) return true;
            // A grown plant stands up through the ash: it hides only under GrownHideFactor times its show-through depth.
            // Danger it guards (Pyrelands review 020, F6; bar 2 "after ash falls, standing grass shows under the ash"):
            // the depth has no ceiling, one ash fall adds 1.0, and at the bare show-through depth (grass 0.65-0.80) a
            // week of weather hid every grown grass on the map, which then read grey and bare. The show-through depth
            // still hides the very small.
            if (vanillaHideDepth < 1.0) return depth > (growth < VerySmallGrowth ? vanillaHideDepth : vanillaHideDepth * GrownHideFactor);
            return growth < VerySmallGrowth && depth >= visibleDepth;
        }

        /// <summary>What ash buries: a spawned, haulable item lying in the open. Never a pawn, plant or building, a thing
        /// that vanishes when dropped, a stack a pawn has reserved (it is being carried off), or anything under a roof.</summary>
        public static bool IsBurialCandidate(bool spawned, bool isItem, bool haulable, bool destroyOnDrop, bool reserved, bool roofed)
        {
            return spawned && isItem && haulable && !destroyOnDrop && !reserved && !roofed;
        }

        public AshSnapshot SaveState() => new AshSnapshot { Parcels = new List<AshParcel>(parcels), LostMass = LostMass };

        public void LoadState(AshSnapshot snap)
        {
            parcels = snap.Parcels != null ? new List<AshParcel>(snap.Parcels) : new List<AshParcel>();
            LostMass = snap.LostMass;
        }

        /// <summary>After a load: the sparse set of ash cells from the saved depth.</summary>
        public void RebuildCells(float[] depth)
        {
            cells.Clear();
            for (int i = 0; i < depth.Length; i++) if (depth[i] > 0f) cells.Add(i);
        }
    }

    /// <summary>One sheet of storm ash the game draws: where it starts in the view (0..1 across, 0..1 up), how it moves
    /// (screen units per second, the way the wind blows), its size and opacity.</summary>
    public struct AshSheet
    {
        public double X01, Z01, Vx, Vz, Scale, Alpha;
    }

    /// <summary>The ash storm (Ignition 0.2.0, bar ash_storm): a rule, not a weather. A map-wide ash fall (a weather that
    /// declares its ash to Ignition, or a declared fall) in a hard wind is a storm: it lofts StormLoft times the ash and
    /// draws wind-driven sheets across the view. The wind carries the ash as it carries any ash (RM_AshKernel.Step), so a
    /// storm piles it on the open ground downwind and roofed ground stays clear. Off (Ash storm): an ash fall lays
    /// ordinary ash in any wind; off (Ash): nothing falls.</summary>
    public static class RM_AshStormKernel
    {
        /// <summary>A map-wide fall lofts at one point in every Spacing x Spacing block of the map: dense enough to lie
        /// evenly once it drifts, sparse enough to cost one parcel per block per step (Ignition 0.1.0's
        /// RM_IgnitionMapComponent.AshStormSpacing).</summary>
        public const int Spacing = 6;
        /// <summary>Ash a map-wide fall lofts at each point per air step at amount 1 (Ignition 0.1.0's AshStormPerStep): an
        /// open path buries in about six game hours, as Pyrelands' Ash fall did on its own (Pyrelands.xml: about 5 h).</summary>
        public const double PerStep = 0.05;
        /// <summary>A hard wind: Ignition's gust level (RM_WindLevels.Gust, about twice ordinary).</summary>
        public const double HardWind = RM_WindLevels.Gust;
        /// <summary>How much more ash a storm lofts: the slowest open path buries within one game hour of storm (his words:
        /// "watch an ash storm bury everything like snow"). It was 4, which took 90 air steps (over two game hours); at the
        /// Ignition 0.2.0 walk (2026-12-11) he watched a storm for the twenty seconds the station asked and saw "Nothing
        /// was ever "buried" just dirtied". Burial time stops falling near 27 steps however much more is lofted (the wind
        /// has to carry the ash onto the path): 16 buries the slowest path cell in about 34 steps.</summary>
        public const double StormLoft = 16.0;
        /// <summary>Storm sheets drawn per air step at a hard wind (more in harder wind, up to twice at a gale).</summary>
        public const int SheetsAtHardWind = 4;
        /// <summary>Screen speed of a sheet at a hard wind (cells per second), faster in harder wind.</summary>
        public const double SheetSpeed = 3.0;

        public static bool IsStorm(bool mapWideFall, double windStrength, RM_IgnitionSettingsData s) =>
            mapWideFall && windStrength >= HardWind && (s == null || (s.AshEnabled && s.AshStormEnabled));

        /// <summary>Loft air step `step` of a map-wide fall of `amount` into the ash kernel: ordinary ash, or a storm's. Each
        /// step lofts from another point inside each block (a hash of the step and the block): from one fixed point per
        /// block, a steady wind laid the ash in stripes along each point's lane and left the cells between them shallow
        /// (AshStormTests ash_storm/buries_open_paths, 11 of 20 path cells unburied at a hard diagonal wind).</summary>
        public static void EmitFall(RM_AshKernel ash, int width, int height, double amount, double windStrength, RM_IgnitionSettingsData s, int step)
        {
            if (ash == null || amount <= 0 || (s != null && !s.AshEnabled)) return;
            double m = PerStep * amount * (IsStorm(true, windStrength, s) ? StormLoft : 1.0);
            // The fall is map-wide and the sky beyond the map falls too: it lofts over a margin round the map, and the wind
            // blows the ash lofted beyond the upwind edge in (RM_AshKernel.Step keeps a parcel off the map only while it
            // nears the map). Without it the cells along the upwind edge took no ash at all (judge look
            // LOOK-Ignition-blind_round-1-1851c3: x 0..4 bare at a gale). Margin rounded out to whole blocks, so the blocks
            // over the map are the same as before.
            int blocks = (InflowMargin(windStrength) + Spacing - 1) / Spacing;
            for (int z0 = -blocks * Spacing; z0 < height + blocks * Spacing; z0 += Spacing)
                for (int x0 = -blocks * Spacing; x0 < width + blocks * Spacing; x0 += Spacing)
                {
                    uint h = Mix((uint)step * 0x9E3779B1u ^ (uint)(x0 * 73856093) ^ (uint)(z0 * 19349663));
                    int x = x0 + (int)(h % Spacing), z = z0 + (int)((h / Spacing) % Spacing);
                    if (x0 < width) x = Math.Min(width - 1, x);
                    if (z0 < height) z = Math.Min(height - 1, z);
                    ash.Emit(x, z, m);
                }
        }

        /// <summary>Share of a parcel's ash that is down by the time it has drifted InflowMargin: ash from beyond the margin
        /// would add under a twentieth to the upwind edge strip.</summary>
        public const double InflowShare = 0.95;

        /// <summary>How far beyond the map (cells) a map-wide fall lofts in wind `windStrength`: as far as the wind carries
        /// a parcel while it lays InflowShare of its ash (RM_AshKernel.SettleShare per step), plus its spread. 0 in calm
        /// air, about 75 cells in a gale.</summary>
        public static int InflowMargin(double windStrength)
        {
            double drift = RM_AshKernel.DriftPerStrength * Math.Max(0.0, windStrength);
            if (drift <= 0.0) return 0;
            double steps = Math.Ceiling(Math.Log(1.0 - InflowShare) / Math.Log(1.0 - RM_AshKernel.SettleShare));
            return (int)Math.Ceiling(steps * drift) + 3;
        }

        private static uint Mix(uint h)
        {
            h ^= h >> 16; h *= 0x7FEB352Du; h ^= h >> 15; h *= 0x846CA68Bu; h ^= h >> 16;
            return h;
        }

        public static List<AshSheet> Sheets(bool storm, double windStrength, double amount) =>
            Sheets(storm, windStrength, amount, 1.0, 0.0, 1);

        /// <summary>The sheets one air step of a storm draws, blowing along the unit wind (ux, uz).</summary>
        public static List<AshSheet> Sheets(bool storm, double windStrength, double amount, double ux, double uz, int seed)
        {
            var sheets = new List<AshSheet>();
            if (!storm || amount <= 0) return sheets;
            double hard = Math.Max(1.0, Math.Min(2.0, windStrength / HardWind));
            int n = Math.Max(1, (int)Math.Round(SheetsAtHardWind * hard * Math.Min(2.0, amount)));
            double len = Math.Sqrt(ux * ux + uz * uz);
            if (len < 1e-9) { ux = 1; uz = 0; len = 1; }
            ux /= len; uz /= len;
            var rng = new Random(seed);
            for (int i = 0; i < n; i++)
            {
                double v = SheetSpeed * hard * (0.8 + 0.4 * rng.NextDouble());
                double skew = (rng.NextDouble() - 0.5) * 0.3;          // a little scatter across the wind, never against it
                sheets.Add(new AshSheet
                {
                    X01 = rng.NextDouble(), Z01 = rng.NextDouble(),
                    Vx = v * (ux - skew * uz), Vz = v * (uz + skew * ux),
                    Scale = 3.0 + 3.0 * rng.NextDouble(), Alpha = 0.35 + 0.25 * rng.NextDouble(),
                });
            }
            return sheets;
        }
    }
}
