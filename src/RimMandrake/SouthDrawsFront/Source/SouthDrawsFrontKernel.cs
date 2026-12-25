namespace RimMandrake.SouthDrawsFront
{
    // ════════════════════════════════════════════════════════════════════
    // RIMMASTER_FIX_SOUTH_DRAWS_FRONT_SAID_MANY_TIMES — owner, 2026-10-16: "if you are more south, you go in front."
    // Owner, 2026-11-08: "Can we somehow fix this once and for all, for ALL large pawns and objects in the game?"
    //
    // Pure math, no game types (the offline selftest parses these constants; the scenario test compiles this file).
    //
    // MEASURED from decompiled 1.6 (decomp/rw16/all/Verse):
    //   * Altitudes.cs:11,13      layers sit 0.36585367 apart; AltInc 0.03658537 is a tenth of a layer.
    //   * Pawn_DrawTracker.cs:43  a pawn draws at def.Altitude (Pawn = 8.4146) + FlightYOffset + SeededYOffset, and
    //     Pawn_DrawTracker.cs:60  SeededYOffset = Rand.RangeSeeded(-AltInc, +AltInc, thingIDNumber): which of two
    //                             overlapping pawns is in front is a coin flip fixed by their thing ids. THAT is the
    //                             Dalgo mare bug, and why "south in front" kept failing for big pawns.
    //   * PawnRenderUtility.cs:334 a render node sits AltitudeForLayer(clamp(layer,-10,100)) = layer * 0.000366 above
    //                             the pawn's y, so one pawn's stack spans -0.0037 .. +0.0366.
    //   * Printer_Plane.cs:67     a printed quad's north edge is topVerticesAltitudeBias (default 0.01) nearer the
    //                             camera: two buildings of different heights on one layer order by size, not by z.
    //
    // THE RULE: on every map, a pawn's y and a printed building's or plant's y rise with how far south it stands,
    // inside a band that never reaches the next used layer. More south = nearer the camera = in front.
    // ════════════════════════════════════════════════════════════════════
    public static class SouthDrawsFrontKernel
    {
        public const float AltInc = 0.03658537f;
        public const float LayerSpacing = 0.36585367f;

        // Pawns: offset from the Pawn layer (23). Vanilla's lowest seeded offset is the floor, so the northern edge of
        // a map draws exactly as low as vanilla's lowest pawn. Ground top = Floor + PawnBand + stack 0.0366 = 0.30,
        // under PawnUnused (24, +0.366, nothing in 1.6 prints there). A pawn in full flight adds another PawnBand on
        // top of vanilla's flight lift: up to 0.64, under PawnState (25, +0.732).
        public const float PawnFloor = -0.03658537f;
        public const float PawnBand = 0.30f;

        // Printed things (map mesh). Plants on LowPlant..BuildingOnTop print flat on BuildingOnTop, as the plant fix
        // did in our biomes since 2026-10-16; so do all other things on Building..BuildingOnTop (BuildingAltitude).
        public const int PlantMinLayer = 11;     // AltitudeLayer.LowPlant
        public const int CommonLayer = 17;       // AltitudeLayer.BuildingOnTop
        public const int BuildingMinLayer = 15;  // AltitudeLayer.Building
        public const float PrintBand = 0.30f;    // of the 0.366 to the next layer; an overlay's +AltInc still fits
        public const float MaxCarriedOffset = 0.01f;   // vanilla's snow-overlay lift (0.000366) rides along; more is foreign
        // Inside one row, things on Building..BuildingOnTop keep vanilla's layer order: LayerTie per layer below the common one.
        // Another mod reads this number and BuildingAltitude (Gimme Some Slack, WallFaceLift.cs): it prints half a tie under a
        // row's BuildingOnTop thing.
        public const float LayerTie = 0.00004f;

        // Two flat pictures at one height show horizontal stripes where they overlap: the graphics card rounds each picture's
        // depth by itself, so which one wins changes every four screen rows (the owner's walk of Greentide, 2026-12-25). One step
        // of the depth buffer is 65 / 2^24 of a cell (the camera's 0.5..65.5 over 24 bits). MEASURED on an RTX 2080 Ti with the
        // camera's own numbers, 24-bit and 32-bit depth, 1,500 pairs or more each: stripes at 0 to 2 steps, none from 2.05 up.
        public const float DepthStep = 65f / 16777216f;
        public const float MinGap = 2.25f * DepthStep;
        // So every picture of a row has a slot of its own, given by its column alone: the same after a reload, after a section is
        // printed again and across section borders (Plan, PlantAltitude). Columns repeat after this many cells at most, more than
        // the half widths of our two widest plants together (20 cells each).
        public const int MostPlantColumns = 24;

        // Rock and walls lay a dark patch on each inner corner of their picture, AltInc over it (Graphic_LinkedCornerFiller): 30 rows of
        // this order, so the patches of a mountain's rim lay over the crown of every tree south of it, as a black band half a cell
        // wide along unexplored rock (owner, 2026-12-25). A patch only has to lie over its own thing and the row north of it.
        public const float FillerTie = LayerTie * 0.5f;
        // The same where vanilla's order is kept: there a cell's picture is tilted by 0.01, 0.0059 of it at the upper patches.
        public const float VanillaFillerLift = 0.0075f;

        /// <summary>What a corner patch keeps of the height it prints over its thing; any other height is kept whole.</summary>
        public static float CornerPatchLift(float carried, bool ordered)
        {
            if (carried < AltInc - 0.0001f || carried > AltInc + 0.0001f) return carried;
            return ordered ? FillerTie : VanillaFillerLift;
        }

        // Large plants and animals (owner, 2026-12-22: "for all plants and animals in our entire game with size > 1 ...
        // proper sorted order so south draws before north for overlap purposes"). A plant that grows larger than one cell joins
        // the common layer from ANY layer in this range (ground mats of 1.1 cells sat on FloorEmplacement, a 20-cell
        // mushroom on Skyfaller, potted flowers of 1.05 on Item). A plant of one cell or less keeps its layer.
        public const float LargeSize = 1f;          // cells
        public const int LargePlantMinLayer = 1;    // the layer above AltitudeLayer.TerrainEdges' floor
        public const int LargePlantMaxLayer = 30;   // AltitudeLayer.Skyfaller
        // An animal's own render nodes and the tilt of its meshes are squeezed to this part of one row, so its pack, its wounds
        // or its back never draw over the animal in the next row south. The rest of the row holds the southern plants drawn over
        // that animal.
        public const float StackShare = 0.4f;
        public const float PawnMeshLift = 0.0018292684f;   // MeshMakerPlanes.BackLiftAmount: a pawn mesh's north edge
        // Pawns of one row, side by side, keep MinGap apart by their column, inside this part of a row.
        public const float PawnColumnShare = 0.07f;
        public const int MostPawnColumns = 8;
        // An animal's mesh is laid flat, or two of different sizes in one row would cross: its own y is scaled by this.
        public const float FlatMesh = 0.0001f;
        public const float OverPlantFloor = 0.5f;   // of one row above the row's lowest animal, so over every animal of that row
        public const float OverPlantBand = 0.495f;  // of that row: the levels of those copies, MinGap apart or more (OverPlantAltitude)
        public const float OverPlantMinRows = 0.5f; // the plant's cell centre must lie at least this far south of the animal

        /// <summary>0 at the map's north edge, 1 at its south edge.</summary>
        public static float Southness(float z, int mapSizeZ)
        {
            float t = (z + 1f) / (mapSizeZ + 2f);
            if (t < 0f) t = 0f;
            else if (t > 1f) t = 1f;
            return 1f - t;
        }

        /// <summary>How many neighbouring columns of one row hold pawns of different heights (3 on a map of 1000 rows).</summary>
        public static int PawnColumns(int mapSizeZ)
        {
            int n = 1 + (int)(PawnColumnShare * RowStep(mapSizeZ) / MinGap);
            return n > MostPawnColumns ? MostPawnColumns : n;
        }

        /// <summary>How much higher a pawn at x draws than the lowest one of its row.</summary>
        public static float PawnColumn(float x, int mapSizeZ)
        {
            int columns = PawnColumns(mapSizeZ);
            return x < 0f || columns < 2 ? 0f : (int)x % columns * (PawnColumnShare * RowStep(mapSizeZ) / (columns - 1));
        }

        /// <summary>Replaces vanilla's SeededYOffset: where the pawn stands, plus a lift while it flies.</summary>
        public static float PawnYOffset(float x, float z, int mapSizeZ, float flightFactor)
        {
            if (flightFactor < 0f) flightFactor = 0f;
            else if (flightFactor > 1f) flightFactor = 1f;
            return PawnFloor + PawnBand * Southness(z, mapSizeZ) + PawnColumn(x, mapSizeZ) + PawnBand * flightFactor;
        }

        /// <summary>Lift above a printed thing's layer altitude.</summary>
        public static float PrintOffset(float footZ, int mapSizeZ)
        {
            return PrintBand * Southness(footZ, mapSizeZ);
        }

        /// <summary>Vanilla's Altitudes.AltitudeFor: layer i sits at i * LayerSpacing (Altitudes.cs:25).</summary>
        public static float LayerAltitude(int layer)
        {
            return layer * LayerSpacing;
        }

        /// <summary>Does the rule order this printed or drawn thing? Plants on LowPlant..BuildingOnTop, everything else
        /// on Building..BuildingOnTop. (Pawns have their own path; layers outside these keep vanilla's altitude.)</summary>
        public static bool Orders(bool isPlant, int layer)
        {
            return layer >= (isPlant ? PlantMinLayer : BuildingMinLayer) && layer <= CommonLayer;
        }

        /// <summary>Does the rule order this plant? Every plant on LowPlant..BuildingOnTop, and from any other layer the
        /// ones that grow larger than one cell (max drawSize x the larger visualSizeRange).</summary>
        public static bool OrdersPlant(int layer, float matureCells)
        {
            return Orders(true, layer)
                || (matureCells > LargeSize && layer >= LargePlantMinLayer && layer <= LargePlantMaxLayer);
        }

        /// <summary>How much higher one row further south prints: PrintBand spread over the map's rows.</summary>
        public static float RowStep(int mapSizeZ)
        {
            return PrintBand / (mapSizeZ + 2f);
        }

        /// <summary>How one row's height is shared out. From the bottom: buildings on Building (one slot per column, down from
        /// two ties under the row's BuildingOnTop slot), ground mats, BuildingBelowTop, BuildingOnTop (one slot per column, up),
        /// tufts of grass, then the plants of one picture per cell, each with its snow. A deeper map has less height per row, so
        /// it shares one height between a plant and its snow first (the same picture outline: no stripes), then takes fewer
        /// columns.</summary>
        public struct RowPlan
        {
            public float gap;               // between two neighbouring slots
            public int buildingColumns;
            public bool fineTufts, snowSlot;
            public int plantColumns;
            public int Tufts => fineTufts ? 42 : 12;
        }

        public static RowPlan Plan(int mapSizeZ)
        {
            float room = RowStep(mapSizeZ) - 2f * LayerTie;
            int fits = (int)(room / MinGap);
            var p = new RowPlan { buildingColumns = 4, fineTufts = true, snowSlot = true };
            int left = fits - (2 * p.buildingColumns - 1) - p.Tufts;
            if (left >= 32)                       // to about 379 rows
                left /= 2;
            else if (left >= 16)                  // to about 461 rows
                p.snowSlot = false;
            else
            {
                p.snowSlot = p.fineTufts = false;
                p.buildingColumns = 1;
                left = fits - 1 - p.Tufts;        // 12 columns on a map of 1000 rows
            }
            p.plantColumns = left < 1 ? 1 : left > MostPlantColumns ? MostPlantColumns : left;
            p.gap = room / (2 * p.buildingColumns - 1 + p.Tufts + p.plantColumns * (p.snowSlot ? 2 : 1));
            return p;
        }

        /// <summary>The altitude one picture of a plant prints at: its cell's row, then its slot in that row. meshes is the def's
        /// maxMeshCount (1, 4, 9, 16 or 25 pictures per cell); atX, atZ the picture's centre inside its cell, 0..1. A plant from
        /// below LowPlant lies under the row's other plants; every plant lies over the row's buildings, so a flower stays over its
        /// pot.</summary>
        public static float PlantAltitude(int layer, int meshes, int cellX, int cellZ, float atX, float atZ, bool snow, int mapSizeZ)
        {
            float onTop = LayerAltitude(CommonLayer) + PrintOffset(cellZ, mapSizeZ);
            if (meshes <= 1 && layer < PlantMinLayer)
                return onTop - 2f * LayerTie + (1 + cellX % 3) * 0.25f * LayerTie;
            RowPlan p = Plan(mapSizeZ);
            int slot;
            if (meshes > 1)
                slot = TuftSlot(p, meshes, cellX, atX, atZ);   // its snow shares its height
            else
                slot = p.Tufts + cellX % p.plantColumns * (p.snowSlot ? 2 : 1) + (snow && p.snowSlot ? 1 : 0);
            return onTop + (p.buildingColumns + slot) * p.gap;
        }

        // The pictures of a tuft stand on a square grid of their cell. South rows of the grid are in front; along the row the slots
        // repeat after 3 cells (2 x 2 pictures: brambles are 1.5 cells wide), 1.2 cells (the finer grids), or 1.33 on a deep map.
        private static int TuftSlot(in RowPlan p, int meshes, int cellX, float atX, float atZ)
        {
            int side = meshes <= 4 ? 2 : meshes <= 9 ? 3 : meshes <= 16 ? 4 : 5;
            int gx = Cell(atX, side), gz = Cell(atZ, side);
            if (p.fineTufts && side == 2)
                return (1 - gz) * 6 + (2 * cellX + gx) % 6;
            int grid = p.fineTufts ? 5 : 3, columns = p.fineTufts ? 6 : 4;
            gx = (2 * gx + 1) * grid / (2 * side);
            gz = (2 * gz + 1) * grid / (2 * side);
            return (p.fineTufts ? 12 : 0) + (grid - 1 - gz) * columns + (grid * cellX + gx) % columns;
        }

        private static int Cell(float at, int side)
        {
            int i = (int)(at * side);
            return at <= 0f ? 0 : i >= side ? side - 1 : i;
        }

        /// <summary>The highest altitude any plant of this row prints at.</summary>
        public static float HighestPlant(int cellZ, int mapSizeZ)
        {
            RowPlan p = Plan(mapSizeZ);
            return LayerAltitude(CommonLayer) + PrintOffset(cellZ, mapSizeZ)
                + (p.buildingColumns + p.Tufts + p.plantColumns * (p.snowSlot ? 2 : 1) - 1) * p.gap;
        }

        /// <summary>The altitude a non-plant thing on Building..BuildingOnTop prints and draws at, from its donor
        /// layer and its footprint's south row (OccupiedRect().minZ). Every such thing joins the common layer, as plants do,
        /// so a building south of a mast, a tree or another building draws in front of it whatever its own layer and however
        /// far north its picture reaches (RIMMANDRAKE_ORDER_SLACK_MAST_BEHIND_TALL_SOUTHERN_PICTURES); its donor layer only
        /// breaks the tie inside one row.</summary>
        public static float BuildingAltitude(int layer, int footMinZ, int mapSizeZ)
        {
            return LayerAltitude(CommonLayer) + PrintOffset(footMinZ, mapSizeZ) - (CommonLayer - layer) * LayerTie;
        }

        /// <summary>What every quad and every real-time part of such a thing gets added to its vanilla altitude: one
        /// number per thing, so its own parts keep vanilla's order among themselves.</summary>
        public static float BuildingLift(int layer, int footMinZ, int mapSizeZ)
        {
            return BuildingAltitude(layer, footMinZ, mapSizeZ) - LayerAltitude(layer);
        }

        /// <summary>Added to that lift: two buildings of one layer and one row, side by side with pictures wider than their
        /// footprints, keep apart. Building goes down by its column and BuildingOnTop up, away from what another mod prints
        /// between them; BuildingBelowTop has no room.</summary>
        public static float BuildingColumn(int layer, int footMinX, int mapSizeZ)
        {
            RowPlan p = Plan(mapSizeZ);
            float up = footMinX % p.buildingColumns * p.gap;
            return layer == CommonLayer ? up : layer == BuildingMinLayer ? -up : 0f;
        }

        /// <summary>The scale of an animal's own lifts (render nodes and mesh tilt) whose largest is highestNode: at most StackShare of a
        /// row, never a stretch.</summary>
        public static float StackScale(float highestNode, int mapSizeZ)
        {
            float room = StackShare * RowStep(mapSizeZ);
            return highestNode <= room ? 1f : room / highestNode;
        }

        /// <summary>Is a plant whose cell centre is at plantZ far enough south to stand in front of an animal at animalZ?</summary>
        public static bool PlantCovers(float plantZ, float animalZ)
        {
            return animalZ - plantZ >= OverPlantMinRows;
        }

        /// <summary>How many copies of southern plants fit one over the other above one animal, MinGap apart.</summary>
        public static int OverPlantLevels(int mapSizeZ)
        {
            int n = (int)(OverPlantBand * RowStep(mapSizeZ) / MinGap);
            return n < 1 ? 1 : n;
        }

        /// <summary>The altitude at which a southern plant is drawn again over an animal whose row's lowest animal draws at rowY
        /// (its own altitude less PawnColumn): above every node of every animal of that row, under the next row's animals, level 0
        /// the lowest of OverPlantLevels.</summary>
        public static float OverPlantAltitude(float rowY, int level, int mapSizeZ)
        {
            float row = RowStep(mapSizeZ);
            return rowY + row * OverPlantFloor + level * (row * OverPlantBand / OverPlantLevels(mapSizeZ));
        }

        /// <summary>Where the side [lo, hi] is cut so that a veil given per cell is drawn as smoothly as a map mesh draws it:
        /// at every cell border and cell centre. Always starts at lo and ends at hi, always rising.</summary>
        public static void VeilCuts(float lo, float hi, System.Collections.Generic.List<float> cuts)
        {
            cuts.Clear();
            cuts.Add(lo);
            for (float c = (float)System.Math.Floor(lo * 2f) * 0.5f + 0.5f; c < hi - 0.01f; c += 0.5f)
                if (c > lo + 0.01f)
                    cuts.Add(c);
            cuts.Add(hi);
        }

        /// <summary>The part [lo, hi] of a quad side [min, max] inside [cropMin, cropMax], as fractions of the side; false
        /// when they do not overlap.</summary>
        public static bool Crop(float min, float max, float cropMin, float cropMax, out float lo, out float hi)
        {
            float side = max - min;
            lo = 0f;
            hi = 1f;
            if (side <= 0f) return false;
            if (cropMin > min) lo = (cropMin - min) / side;
            if (cropMax < max) hi = (cropMax - min) / side;
            return hi > lo;
        }
    }
}
