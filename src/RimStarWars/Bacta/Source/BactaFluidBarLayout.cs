namespace RimMandrake.StarWars.Bacta
{
    /// <summary>
    /// Pure-math layout for CompBactaImmersion's fluid column, kept free of Verse/UnityEngine
    /// types so the offline selftest (Source/SelfTest, selftest_bacta_fluid_bar.py) compiles
    /// and drives this production file directly.
    ///
    /// Verse.GenDraw.DrawFillableBar scales the filled quad along local X and only shifts along
    /// world Z (bottom-up) when rotation is horizontal (Rot4.East / Rot4.West). Passing
    /// Rot4.East always makes fillPercent rise from the bottom of the glass in every tank
    /// orientation:
    ///   - North/South tank (1x2): barSize = (fluidBarSize.y, fluidBarSize.x) -> 0.55 wide x 1.45 tall;
    ///   - East/West tank (2x1):   barSize = (fluidBarSize.x, fluidBarSize.y) -> 1.45 wide x 0.55 tall.
    /// fluidBarOffset (authored for a North-facing tank: x = east, y = north) rotates into world
    /// XZ by tankRotInt matching Verse.Vector3Utility.RotatedBy(Rot4).
    /// </summary>
    public static class BactaFluidBarLayout
    {
        public const int RotNorth = 0;
        public const int RotEast = 1;
        public const int RotSouth = 2;
        public const int RotWest = 3;

        public static void Compute(
            float drawX,
            float drawZ,
            int tankRotInt,
            float fluidBarSizeX,
            float fluidBarSizeY,
            float fluidBarOffsetX,
            float fluidBarOffsetY,
            out float centerX,
            out float centerZ,
            out float barSizeX,
            out float barSizeY,
            out int barRotInt)
        {
            int rot = ((tankRotInt % 4) + 4) % 4;
            float offWorldX;
            float offWorldZ;
            switch (rot)
            {
                case RotEast:
                    offWorldX = fluidBarOffsetY;
                    offWorldZ = -fluidBarOffsetX;
                    break;
                case RotSouth:
                    offWorldX = -fluidBarOffsetX;
                    offWorldZ = -fluidBarOffsetY;
                    break;
                case RotWest:
                    offWorldX = -fluidBarOffsetY;
                    offWorldZ = fluidBarOffsetX;
                    break;
                default: // RotNorth
                    offWorldX = fluidBarOffsetX;
                    offWorldZ = fluidBarOffsetY;
                    break;
            }

            centerX = drawX + offWorldX;
            centerZ = drawZ + offWorldZ;

            bool isHorizontal = (rot == RotEast || rot == RotWest);
            if (isHorizontal)
            {
                barSizeX = fluidBarSizeX;
                barSizeY = fluidBarSizeY;
            }
            else
            {
                barSizeX = fluidBarSizeY;
                barSizeY = fluidBarSizeX;
            }

            barRotInt = RotEast;
        }
    }
}
