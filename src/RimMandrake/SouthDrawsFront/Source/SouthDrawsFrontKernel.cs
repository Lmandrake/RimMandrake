namespace RimMandrake.SouthDrawsFront
{
    // ════════════════════════════════════════════════════════════════════
    // RIMMANDRAKE_SOUTH_DRAWS_IN_FRONT_OF_NORTH_FOR_EVERY_OBJECT — owner, 2026-12-31: "Can we simply set this to true for ALL
    // objects in the game, that south means above always, forever?" (Before: 2026-10-16 "if you are more south, you go in front.";
    // 2026-11-08 "once and for all, for ALL large pawns and objects in the game".)
    //
    // Pure math, no game types (the offline selftest parses these constants; the scenario test compiles this file).
    //
    // MEASURED from the decompiled game (1.6 and 1.7):
    //   * Altitudes.cs          layers sit 0.36585367 apart; AltInc 0.03658537 is a tenth of a layer. A larger y is nearer the
    //                           camera. The layer decides before anything else, so a pawn (layer 23) lay over every building
    //                           (15..17), every item (18) and every plant (11..17), however far north the pawn stood.
    //   * Pawn_DrawTracker.cs   a pawn also gets SeededYOffset, a random number of its thing id.
    //   * PawnRenderUtility.cs  a render node sits layer * 0.000366 above the pawn, layers -10..100.
    //
    // THE RULE: every thing that stands on the ground draws inside ONE band of heights, from just over the ground's own pictures
    // (shadows) to 0.30 over BuildingOnTop. The band is shared out to the map's rows, the south row on top. The row is that of the
    // thing's foot, the south edge of its cells. Inside its row a thing keeps vanilla's order of layers, pressed together:
    // doors, buildings, plants, items, who lies, who stands, fire. So layers decide only between two things of one row.
    // ════════════════════════════════════════════════════════════════════
    public static class SouthDrawsFrontKernel
    {
        public const float AltInc = 0.03658537f;
        public const float LayerSpacing = 0.36585367f;

        // AltitudeLayer numbers (the same in 1.6 and 1.7).
        public const int PlantMinLayer = 11;     // LowPlant
        public const int ShadowLayer = 13;       // Shadows: the ground's last picture
        public const int DoorLayer = 14;         // DoorMoveable
        public const int BuildingMinLayer = 15;  // Building
        public const int CommonLayer = 17;       // BuildingOnTop
        public const int ItemLayer = 18;         // Item
        public const int CorpseLayer = 19;       // ItemImportant, a corpse's own layer
        public const int LyingLayer = 20;        // LayingPawn
        public const int PawnLayer = 23;         // Pawn
        public const int FireLayer = 25;         // PawnState
        public const int BlueprintLayer = 26;    // Blueprint: a plan, not an object

        // The band. Its top leaves 0.30 to 0.366 over BuildingOnTop free, for other mods' pictures over all buildings (README).
        public const float PrintBand = 0.30f;
        public const float BandBottom = ShadowLayer * LayerSpacing + 0.06f;
        public const float BandTop = CommonLayer * LayerSpacing + PrintBand;
        // Where another mod lays a picture between the band and the pawns (a forest's dark, the murk of the Abyss), a pawn that
        // stands under it draws in a second band over that picture, so the player still sees it (OverPlaces.cs).
        public const float OverBottom = 7.30f;
        public const float OverTop = 8.72f;
        // What a thing draws at the Pawn layer or higher lies over people because its author wants that (a bridge's cable, a door's
        // lintel, a status mark): it keeps its height, over the band. Only pawns and fire have their place there in the band.
        public const float OverheadLayer = 22.9f;

        // Another mod reads this number and BuildingAltitude (Gimme Some Slack, WallFaceLift.cs): it prints half a tie under a row's
        // BuildingOnTop things, over the row's walls.
        public const float LayerTie = 0.00004f;

        // Two flat pictures at one height show horizontal stripes where they overlap: the graphics card rounds each picture's
        // depth by itself, so which one wins changes every four screen rows (the owner's walk of Greentide, 2026-12-25). One step
        // of the depth buffer is 65 / 2^24 of a cell (the camera's 0.5..65.5 over 24 bits). MEASURED on an RTX 2080 Ti with the
        // camera's own numbers, 24-bit and 32-bit depth, 1,500 pairs or more each: stripes at 0 to 2 steps, none from 2.05 up.
        public const float DepthStep = 65f / 16777216f;
        public const float MinGap = 2.25f * DepthStep;
        // A plant's columns repeat after this many cells at most, more than the half widths of our two widest plants together.
        public const int MostPlantColumns = 24;

        // Rock and walls lay a dark patch on each inner corner of their picture, AltInc over it (Graphic_LinkedCornerFiller). With
        // the order off, a cell's picture is tilted by 0.01, 0.0059 of it at the upper patches: the patch lies just over that.
        public const float VanillaFillerLift = 0.0075f;

        /// <summary>The order is off: what a corner patch keeps of the height it prints over its thing; any other height is kept
        /// whole. (In the band the patch's height is pressed into its row with the rest of its thing.)</summary>
        public static float CornerPatchLift(float carried)
        {
            return carried < AltInc - 0.0001f || carried > AltInc + 0.0001f ? carried : VanillaFillerLift;
        }

        // A plant that grows larger than one cell joins the band from ANY layer in this range (ground mats of 1.1 cells sat on
        // FloorEmplacement, a 20-cell mushroom on Skyfaller). A plant of one cell or less on a layer under LowPlant is flat ground.
        public const float LargeSize = 1f;          // cells
        public const int LargePlantMinLayer = 1;
        public const int LargePlantMaxLayer = 30;   // Skyfaller

        // Render nodes: a pawn's pictures are numbered from its body up, one node layer apart, and laid flat (PawnPictures.cs).
        public const float NodeUnit = AltInc / 100f;
        public const float FlatMesh = 0.0001f;

        // A pawn in the air: over everything on the ground.
        public const float FlightFloor = 0.31f;      // over the second band too
        public const float FlightBand = 0.25f;

        /// <summary>Vanilla's Altitudes.AltitudeFor: layer i sits at i * LayerSpacing (Altitudes.cs:25).</summary>
        public static float LayerAltitude(int layer)
        {
            return layer * LayerSpacing;
        }

        /// <summary>0 at the map's north edge, 1 at its south edge.</summary>
        public static float Southness(float z, int mapSizeZ)
        {
            float t = (z + 1f) / (mapSizeZ + 2f);
            return 1f - (t < 0f ? 0f : t > 1f ? 1f : t);
        }

        // Fliers of one row lie apart by their own number, in the lower part of the row's height.
        public const int FlightSlots = 24;
        public const float FlightSlot = 4f * DepthStep;

        /// <summary>A flying pawn's offset from the Pawn layer: southern ones in front, and higher the higher it flies. id: the
        /// pawn's own number, so two in one row never share a height (they showed stripes of each other).</summary>
        public static float FlightOffset(float z, int mapSizeZ, float flightFactor, int id)
        {
            float f = flightFactor < 0f ? 0f : flightFactor > 1f ? 1f : flightFactor;
            return FlightFloor + FlightBand * (Southness(z, mapSizeZ) + f) + Column(id, FlightSlots) * FlightSlot;
        }

        /// <summary>Does the rule order this building, and does another mod's picture on it move with it? (Gimme Some Slack asks
        /// for the wall under a plug.) Every thing: OrdersThing.</summary>
        public static bool Orders(bool isPlant, int layer)
        {
            return layer >= (isPlant ? PlantMinLayer : BuildingMinLayer) && layer <= CommonLayer;
        }

        /// <summary>Does a thing of this def layer stand in the band? (Not a plant; what flies, falls, floats in the air or is only
        /// a mark is sorted out by its kind first, see Band.KindOf.)</summary>
        public static bool OrdersThing(int layer)
        {
            return layer >= PlantMinLayer && layer <= FireLayer;
        }

        /// <summary>Does the rule order this plant? Every plant from LowPlant up, and from any layer the ones that grow larger than
        /// one cell (max drawSize x the larger visualSizeRange).</summary>
        public static bool OrdersPlant(int layer, float matureCells)
        {
            return layer <= LargePlantMaxLayer && (layer >= PlantMinLayer || matureCells > LargeSize && layer >= LargePlantMinLayer);
        }

        // ---- rows ----

        /// <summary>The height of one row.</summary>
        public static float RowStep(int mapSizeZ, bool over = false)
        {
            return (over ? OverTop - OverBottom : BandTop - BandBottom) / (mapSizeZ + 1f);
        }

        /// <summary>Where the row of a foot starts. foot: the south edge of the thing's cells, z; a walking pawn's lies between two
        /// rows. mapSizeZ itself is the row behind the north edge (a door in the northmost wall).</summary>
        public static float RowBase(float foot, int mapSizeZ, bool over = false)
        {
            float row = mapSizeZ - foot;
            if (row < 0f) row = 0f;
            else if (row > mapSizeZ) row = mapSizeZ;
            return (over ? OverBottom : BandBottom) + row * RowStep(mapSizeZ, over);
        }

        /// <summary>The foot of a pawn on its way between two rows. It goes behind the things of the southern row, or before them,
        /// halfway (0.44 to 0.56 of the way, by kind), as the eye expects; between two pawns the order stays that of their feet.</summary>
        public static float WalkingFoot(float foot)
        {
            float row = (float)System.Math.Floor(foot), way = foot - row;
            return row + (way < 0.35f ? way * (0.1f / 0.35f) : way < 0.55f ? 0.1f + (way - 0.35f) * 4f : 0.9f + (way - 0.55f) * (0.1f / 0.45f));
        }

        // ---- places inside one row, as parts of it (0..1) ----

        /// <summary>Whose picture it is: this decides how vanilla's heights are pressed into the row.</summary>
        public enum Owner { Thing, Item, Pawn, Fire }

        public const float PlantsFrom = 0.3605f, PlantsTo = 0.499f;
        public const float ItemsFrom = 0.502f, ItemSlot = 0.0114f;       // 2 columns x 3 depths on one shelf or table
        public const int ItemSlots = 6;
        public const float ItemStack = 0.085f;                           // of a layer: 8 stacks on one cell, 0.01 each (ItemCenterAt)
        public const float LyingFrom = 0.576f, StandingFrom = 0.737f, PawnSlot = 0.080f;
        public const int LyingColumns = 2, StandingColumns = 3;
        public const float FireFrom = 0.979f, FireTo = 0.993f;
        public const float OverItemsFrom = 0f, OverLyingFrom = 0.070f, OverStandingFrom = 0.241f;
        // The southern plants and buildings drawn once more over a pawn in the second band: over every pawn of its row.
        public const float CopiesFrom = 0.500f, CopiesTo = 0.995f;
        public const float ColumnShift = 0.0017f;                        // buildings of one row and layer: 4 columns

        // Vanilla's height in layers -> place in the row, for the parts of a building, a door, an item's furniture. Each layer's own
        // base has the most room: a turret's gun, a battery's bar and a lamp's lens lie 0.001 to 0.05 over their body.
        private static readonly float[] ThingAt =
        {
            13.164f, 14f, 14.3f, 14.999f, 15f, 15.01f, 15.3f, 15.999f, 16f, 16.01f, 16.3f, 16.999f, 17f, 17.01f, 17.3f, 17.999f,
            18f, 18.11f, 18.95f, 19f, 19.11f, 19.9f, 20f, 20.11f, OverheadLayer,
        };
        private static readonly float[] ThingTo =
        {
            0f, 0.004f, 0.028f, 0.032f, 0.036f, 0.060f, 0.122f, 0.130f, 0.136f, 0.154f, 0.190f, 0.196f, 0.206f, 0.230f, 0.345f, 0.355f,
            0.500f, 0.545f, 0.548f, 0.550f, 0.600f, 0.605f, 0.610f, 0.660f, 0.735f,
        };

        private static float Along(float[] at, float[] to, float v, out float slope)
        {
            int i = 1;
            while (i < at.Length - 1 && v >= at[i]) i++;
            slope = (to[i] - to[i - 1]) / (at[i] - at[i - 1]);
            float t = v < at[0] ? 0f : v > at[i] ? at[i] - at[i - 1] : v - at[i - 1];
            return to[i - 1] + t * slope;
        }

        // One pawn's own pictures, from its base: u in node layers. Its numbered nodes lie at -6..34, a weapon at -10 or 90.
        // The start of each pawn's place is kept for wide beasts (WidePlace).
        private static readonly float[] NodeAt = { -100f, -6f, 34f, 105f, 2700f };
        private static readonly float[] NodeTo = { 0.0214f, 0.0217f, 0.0749f, 0.077f, 0.0795f };

        // A beast wider than this reaches over the next one that has its column: three standing columns, two lying, were made for
        // people. Such beasts share the start of their column's place, four of them, each with four rungs: what is behind the body
        // (-1 node layer and further), the body, what lies on it (1), and everything above that (2 and up). So they lie behind a
        // smaller one of their column, and only two that stand 12 cells apart (lying: 8) have one height. A rung is 2.3 depth
        // steps at 250 rows and 2.1 at 275; all sixteen end under where a smaller pawn's place starts (NodeTo).
        public const float WideBeast = 2f;       // cells
        public const float WideRung = 0.00133f;  // of the row
        private const int WideSlots = 4, WideRungs = 4;

        private static float WidePlace(float u, int x, int columns, out float slope)
        {
            float rung = u + 1f;
            slope = rung <= 0f || rung >= WideRungs - 1 ? 0f : WideRung;
            rung = rung < 0f ? 0f : rung > WideRungs - 1 ? WideRungs - 1 : rung;
            return (Column(x, columns * WideSlots) / columns * WideRungs + rung) * WideRung;
        }

        /// <summary>The order between columns that stand side by side in one row: neighbours never share a place.</summary>
        public static int Column(int x, int columns)
        {
            int c = x % columns;
            return c < 0 ? c + columns : c;
        }

        /// <summary>Where a picture at vanilla's height y lies inside its row, 0..1; false when it keeps its height (under the
        /// band, or over people on purpose). slope: how much of a height difference is kept, as part of a row per cell of y.
        /// x: the thing's column. depth: how many rows its cell lies north of its foot (an item on a deep table).
        /// wide: a beast of more than WideBeast cells.</summary>
        public static bool Place(Owner owner, float y, int x, int depth, bool over, out float place, out float slope, bool wide = false)
        {
            float v = y / LayerSpacing;
            place = slope = 0f;
            if (y < BandBottom)
                return false;
            if (owner == Owner.Fire)
            {
                if (v >= BlueprintLayer + 1f) return false;
                slope = (FireTo - FireFrom) / (4f * LayerSpacing);
                float t = v < 23f ? 0f : v - 23f;
                place = FireFrom + t * LayerSpacing * slope + Column(x, 4) * 0.0012f;
                return true;
            }
            if (owner == Owner.Pawn && v >= 19.7f)
            {
                if (v >= PawnLayer + 1f) return false;
                bool stands = v >= OverheadLayer;
                float u = (y - LayerAltitude(stands ? PawnLayer : LyingLayer)) / NodeUnit;
                float at = wide ? WidePlace(u, x, stands ? StandingColumns : LyingColumns, out slope) : Along(NodeAt, NodeTo, u, out slope);
                slope /= NodeUnit;
                place = at + (stands
                    ? (over ? OverStandingFrom : StandingFrom) + Column(x, StandingColumns) * PawnSlot
                    : (over ? OverLyingFrom : LyingFrom) + Column(x, LyingColumns) * PawnSlot);
                return true;
            }
            if (v >= OverheadLayer)
                return false;
            if (owner == Owner.Item && v >= 17.9f)
            {
                float t = v < ItemLayer ? 0f : v - ItemLayer;
                int slot = (depth <= 0 ? 2 : depth == 1 ? 1 : 0) * 2 + Column(x, 2);
                slope = t < ItemStack ? ItemSlot * 0.95f / ItemStack : 0.0045f / (5f - ItemStack);
                place = (over ? OverItemsFrom : ItemsFrom)
                    + (t < ItemStack ? slot * ItemSlot + t * slope : ItemSlots * ItemSlot + (t - ItemStack) * slope);
                slope /= LayerSpacing;
                return true;
            }
            place = Along(ThingAt, ThingTo, v, out slope);
            slope /= LayerSpacing;
            if (v >= BuildingMinLayer && v < ItemLayer)
                place += Column(x, 4) * ColumnShift;
            if (over)
                place *= OverStandingFrom;   // (a thing's building parts under a pawn: none in the game)
            return true;
        }

        // ---- plants ----

        /// <summary>How one row's plants are shared out. From the bottom: ground mats (3 columns), tufts of grass, then the plants
        /// of one picture per cell, each with its snow. A deeper map has less height per row, so it shares one height between a
        /// plant and its snow first (the same picture outline, printed after it: no stripes), then takes fewer columns.</summary>
        public struct RowPlan
        {
            public float gap;               // between two neighbouring slots
            public bool fineTufts, snowSlot;
            public int plantColumns;
            public int Tufts => fineTufts ? 42 : 12;
        }

        public const int MatSlots = 3;

        public static RowPlan Plan(int mapSizeZ)
        {
            float room = (PlantsTo - PlantsFrom) * RowStep(mapSizeZ);
            int fits = (int)(room / MinGap);
            var p = new RowPlan { fineTufts = true, snowSlot = true };
            int left = fits - MatSlots - p.Tufts;
            if (left >= 2 * MostPlantColumns)   // to about 285 rows
                left /= 2;
            else if (left >= 16)               // to about 440 rows
                p.snowSlot = false;
            else
            {
                p.snowSlot = p.fineTufts = false;
                left = fits - MatSlots - p.Tufts;
            }
            p.plantColumns = left < 1 ? 1 : left > MostPlantColumns ? MostPlantColumns : left;
            p.gap = room / (MatSlots + p.Tufts + p.plantColumns * (p.snowSlot ? 2 : 1));
            return p;
        }

        /// <summary>The altitude one picture of a plant prints at: its cell's row, then its slot in that row. meshes is the def's
        /// maxMeshCount (1, 4, 9, 16 or 25 pictures per cell); atX, atZ the picture's centre inside its cell, 0..1. A plant from
        /// below LowPlant lies under the row's other plants; every plant lies over the row's buildings, so a flower stays over its
        /// pot.</summary>
        public static float PlantAltitude(int layer, int meshes, int cellX, int cellZ, float atX, float atZ, bool snow, int mapSizeZ)
        {
            RowPlan p = Plan(mapSizeZ);
            int slot;
            if (meshes <= 1 && layer < PlantMinLayer)
                slot = Column(cellX, MatSlots);
            else if (meshes > 1)
                slot = MatSlots + TuftSlot(p, meshes, cellX, atX, atZ);   // its snow shares its height
            else
                slot = MatSlots + p.Tufts + cellX % p.plantColumns * (p.snowSlot ? 2 : 1) + (snow && p.snowSlot ? 1 : 0);
            return RowBase(cellZ, mapSizeZ) + PlantsFrom * RowStep(mapSizeZ) + slot * p.gap;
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
            return RowBase(cellZ, mapSizeZ) + PlantsFrom * RowStep(mapSizeZ)
                + (MatSlots + p.Tufts + p.plantColumns * (p.snowSlot ? 2 : 1) - 1) * p.gap;
        }

        // ---- for other mods and tests ----

        /// <summary>The altitude the body of a thing of this layer draws at, by its foot (OccupiedRect().minZ): the first column's.
        /// Gimme Some Slack prints half a tie under BuildingAltitude(BuildingOnTop, a wall's row, map depth).</summary>
        public static float BuildingAltitude(int layer, int footMinZ, int mapSizeZ)
        {
            Asked++;
            Place(Owner.Thing, LayerAltitude(layer), 0, 0, false, out float place, out _);
            return RowBase(footMinZ, mapSizeZ) + place * RowStep(mapSizeZ);
        }

        /// <summary>How often BuildingAltitude was asked: a map layer that asked while it was made has placed its own pictures in the
        /// band, and they are left as they are (Band.LayerFinalizePrefix).</summary>
        public static int Asked;

        // ---- southern things drawn again over a pawn in the second band ----

        public const float OverPlantMinRows = 0.5f; // the thing's cell centre must lie at least this far south of the pawn's

        /// <summary>Is a thing whose cell centre is at plantZ far enough south to stand in front of a pawn at animalZ?</summary>
        public static bool PlantCovers(float plantZ, float animalZ)
        {
            return animalZ - plantZ >= OverPlantMinRows;
        }

        /// <summary>How many copies fit one over the other above one pawn, MinGap apart.</summary>
        public static int OverPlantLevels(int mapSizeZ)
        {
            int n = (int)((CopiesTo - CopiesFrom) * RowStep(mapSizeZ, true) / MinGap);
            return n < 1 ? 1 : n;
        }

        /// <summary>The altitude at which a southern thing is drawn again over a pawn whose row starts at rowY: above every picture
        /// of every pawn of that row, under the next row's, level 0 the lowest of OverPlantLevels.</summary>
        public static float OverPlantAltitude(float rowY, int level, int mapSizeZ)
        {
            float row = RowStep(mapSizeZ, true);
            return rowY + row * CopiesFrom + level * (row * (CopiesTo - CopiesFrom) / OverPlantLevels(mapSizeZ));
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
