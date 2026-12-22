// The drawn ash's book (Verse-free; SelfTest/AshShowTests.cs runs it). The game side (Game/HeatAshSky.cs) shows the ash
// depth as a grey cover (Game/AshCover.cs), as vanilla ash filth, as path cost and as plants hidden under it. Before this book it asked the world about EVERY
// ash cell on every air step: on a burnt 250x250 Pyrelands map (59,000 ash cells) that was 150-175 ms in one tick under a
// clear sky and 284-440 ms under black rain, and the game fell to 8-28 ticks/s (testq J20261212T054643Z-e73d87 and
// J20261212T065258Z-926472, RIMMANDRAKE_TRACE_PYRE_BLACKRAIN_ASH_PATCH_STALLS_THE_CLOCK). The book keeps what it last drew
// on each cell, so a cell costs a world call only when its drawn state changes; each tick visits only the cells of that
// tick's phase, so the work of one air step is spread over its ticks instead of falling on one.
using System;

namespace RimMandrake.Ignition
{
    /// <summary>What the game does on one cell. RM_AshShow calls it only when the cell's drawn state must change, or on the
    /// cell's refresh visit.</summary>
    public interface IAshShowWorld
    {
        /// <summary>The thickness of the ash filth on cell i; 0 when there is none.</summary>
        int FilthAt(int i);
        /// <summary>Lay one clump of ash filth; false when the cell takes none.</summary>
        bool MakeFilth(int i);
        /// <summary>Thicken or thin the ash filth on cell i to k clumps (k at least 1, so it is never destroyed here).</summary>
        void SetFilthThickness(int i, int k);
        void RemoveFilth(int i);
        /// <summary>Soot shows on the cell: its ash filth stays when the ash goes.</summary>
        bool SootShows(int i);
        /// <summary>The path cost vanilla gives this depth of snow or sand (WeatherBuildupUtility).</summary>
        int PathCost(float depth);
        void PathCostChanged(int i);
        /// <summary>The plant on cell i; false when there is none.</summary>
        bool ReadPlant(int i, out double hideDepth, out bool tree, out double growth, out bool sown);
        /// <summary>Refresh a standing plant when its visibility or dusted appearance changes.</summary>
        void HideChanged(int i);
        /// <summary>The ash cover's step on cell i changed (RM_AshKernel.CoverLevel, or above burial depth its relief step,
        /// RM_AshKernel.ReliefStep): redraw the cover there and wherever its relief shade reaches (two cells); when
        /// clumpsFlip, the cover now hides (or no longer hides) the cell's clumps (RM_AshKernel.CoverHidesClumps): redraw
        /// the cell's things too.</summary>
        void CoverChanged(int i, bool clumpsFlip);
    }

    public sealed class RM_AshShow
    {
        /// <summary>A cell's plant and its filth are read again from the world on one visit in this many. Danger it guards:
        /// a plant sown, grown past a seedling or gone, or ash filth that a pawn cleaned, is seen late; at one visit per air
        /// step (60 ticks) the cell is read again within 960 ticks, about 16 s of play at normal speed. A full read of
        /// every ash cell on every visit is what stalled the game (header).</summary>
        public const int RefreshVisits = 16;

        private const byte PlantUnread = 0, PlantNone = 1, PlantHere = 2, PlantUnreadAfterLoad = 3;
        private const byte BitSmall = 1, BitSown = 2, BitStands = 4;

        private readonly int n;
        private readonly double visible;
        private readonly byte[] drawn;
        private readonly byte[] cover;
        private readonly byte[] relief;
        private readonly bool[] deepAsh;
        private readonly byte[] plant;
        private readonly byte[] plantBits;
        private readonly float[] plantHide;

        /// <summary>Counters for the offline model: cells visited with work, and world reads (FilthAt and ReadPlant).</summary>
        public long Visits, WorldReads;

        public RM_AshShow(int cells, double visibleDepth)
        {
            n = cells;
            visible = visibleDepth;
            drawn = new byte[cells];
            cover = new byte[cells];
            relief = new byte[cells];
            deepAsh = new bool[cells];
            plant = new byte[cells];
            plantBits = new byte[cells];
            plantHide = new float[cells];
        }

        /// <summary>The clumps the book last drew on cell i (0: none).</summary>
        public int Drawn(int i) => drawn[i];

        /// <summary>The cover step the book last drew on cell i (0: none; RM_AshKernel.CoverLevel).</summary>
        public int Cover(int i) => cover[i];
        /// <summary>Whether the cover drawn on cell i hides its ash clumps (RM_AshKernel.CoverHidesClumps).</summary>
        public bool ClumpsHidden(int i) => RM_AshKernel.CoverHidesClumps(cover[i]);
        /// <summary>Whether a plant stands drawn on cell i as the book last saw it (not hidden by the ash, not a tree): the
        /// cover under it is thinned (RM_AshKernel.CoverOverPlantOpacity).</summary>
        public bool PlantStands(int i) => (plantBits[i] & BitStands) != 0;
        /// <summary>The relief step the book last drew on cell i (0: at burial depth or less; RM_AshKernel.ReliefStep).
        /// Only the cover's redraw reads it; the clumps, burial, path cost and plants never do.</summary>
        public int Relief(int i) => relief[i];

        /// <summary>After a load: the ash drawn is the ash the depth draws; every plant is unread, so the first visit of each
        /// ash cell reads its plant and sets its filth to the depth.</summary>
        public void Load(float[] depth)
        {
            for (int i = 0; i < n; i++)
            {
                drawn[i] = (byte)RM_AshKernel.FilthThickness(depth[i], visible);
                cover[i] = (byte)RM_AshKernel.CoverLevel(depth[i], visible);   // a load draws every section from the depth
                relief[i] = (byte)RM_AshKernel.ReliefStep(depth[i]);
                deepAsh[i] = depth[i] >= (float)RM_AshKernel.BuryDepth;
                plant[i] = drawn[i] > 0 ? PlantUnreadAfterLoad : PlantUnread;
                plantBits[i] = 0;   // unread: whole cover until the first visit reads the plant and thins it
            }
        }

        /// <summary>One tick: visit each cell i with i = tick (mod period). With period = the air step, every cell is
        /// visited once in each air step, on its own tick.</summary>
        public void Tick(int tick, int period, float[] depth, int[] pathCost, bool[] hides, IAshShowWorld w)
        {
            if (period < 1) period = 1;
            int phase = ((tick % period) + period) % period;
            int round = tick / period;
            for (int i = phase; i < n; i += period) Visit(i, round, false, depth, pathCost, hides, w);
        }

        /// <summary>One cell now. <paramref name="full"/>: read its plant and filth from the world (a sweep cleared it).</summary>
        public void Visit(int i, int round, bool full, float[] depth, int[] pathCost, bool[] hides, IAshShowWorld w)
        {
            float d = depth[i];
            if (!full && d <= 0f && drawn[i] == 0 && cover[i] == 0 && pathCost[i] == 0 && !hides[i]) return;   // bare ground
            Visits++;
            bool loaded = plant[i] == PlantUnreadAfterLoad;
            if (loaded) plant[i] = PlantUnread;
            bool refresh = full || loaded || (d > 0f && plant[i] == PlantUnread) || (round + i) % RefreshVisits == 0;

            int had = drawn[i];
            int want = RM_AshKernel.FilthThickness(d, visible);
            if (want != had || (refresh && want > 0)) DrawFilth(i, had, want, loaded, w);

            if (refresh && d > 0f) ReadPlant(i, w);   // no ash hides no plant: a bare cell's plant is read when ash comes
            bool hide = d > 0f && plant[i] == PlantHere
                        && RM_AshKernel.HidesPlant(d, plantHide[i], false, (plantBits[i] & BitSmall) != 0 ? 0.0 : 1.0, visible,
                                                   (plantBits[i] & BitSown) != 0);
            // a plant drawn on the cell thins the cover under it (RM_AshKernel.CoverOverPlantOpacity); the layer reads
            // PlantStands, so a change of it is a change of the cover step and marks the section like a change of depth
            bool stands = d > 0f && plant[i] == PlantHere && !hide;
            plantBits[i] = (byte)(stands ? plantBits[i] | BitStands : plantBits[i] & ~BitStands);

            // the grey cover follows the depth and the standing plant, never the clumps: a pawn cleaning the clumps leaves it
            // above burial depth the opacity is whole, but the relief shade still reads the depth (finding N2, Moving
            // Dunes 0.2.5 review): its coarse step redraws the cover too, and never touches the cover step itself
            int level = RM_AshKernel.CoverLevel(d, visible, stands);
            int rel = RM_AshKernel.ReliefStep(d);
            if (level != cover[i] || rel != relief[i])
            {
                bool flip = RM_AshKernel.CoverHidesClumps(level) != RM_AshKernel.CoverHidesClumps(cover[i]);
                cover[i] = (byte)level;
                relief[i] = (byte)rel;
                w.CoverChanged(i, flip);
            }

            int cost = w.PathCost(d);
            if (cost != pathCost[i])
            {
                pathCost[i] = cost;
                w.PathCostChanged(i);
            }
            // A plant can change its dusted sprite within a single cover opacity step.
            bool deep = d >= (float)RM_AshKernel.BuryDepth;
            if (hide != hides[i] || deep != deepAsh[i])
            {
                hides[i] = hide;
                deepAsh[i] = deep;
                w.HideChanged(i);
            }
        }

        /// <summary>The drawn ash follows the depth both ways. Ash first shown lays a clump only where none lies; ash that
        /// goes takes its filth unless soot shows. The first visit after loading also lays a clump if a saved ash cell
        /// has none. Soot's own clump is never thinned away (k is at least 1).</summary>
        private void DrawFilth(int i, int had, int want, bool loaded, IAshShowWorld w)
        {
            drawn[i] = (byte)want;
            if (want == 0)
            {
                if (had > 0 && !w.SootShows(i)) w.RemoveFilth(i);
                return;
            }
            WorldReads++;
            int f = w.FilthAt(i);
            if ((had == 0 || loaded) && f == 0)
            {
                if (!w.MakeFilth(i)) return;
                f = 1;
            }
            if (f > 0 && f != want) w.SetFilthThickness(i, want);
        }

        private void ReadPlant(int i, IAshShowWorld w)
        {
            WorldReads++;
            if (!w.ReadPlant(i, out double hideDepth, out bool tree, out double growth, out bool sown) || tree)
            {
                plant[i] = PlantNone;
                return;
            }
            plant[i] = PlantHere;
            plantHide[i] = (float)hideDepth;
            plantBits[i] = (byte)((growth < RM_AshKernel.VerySmallGrowth ? BitSmall : 0) | (sown ? BitSown : 0));
        }
    }
}
