using RimMandrake.Shared.Slack;

namespace RimMandrake.GimmeSomeSlack.Core
{
    /// <summary>GSS_WATER_STUB_FIX_PASSED_LAST_WEEK: what one map cell is to the cord model (CordWorldAdapter.Snapshot).
    /// The adapter used to read "walkable on the path grid = open ground" before it looked at water. FlowWorks R12
    /// (DEEP_WATER_BUILD_SWIM_OR_SINK, 2026-10-17) makes deep water swimmable by the PATH GRID only (PathGrid.CalculatedCostAt),
    /// keeping WaterDeep's def passability Impassable; with FlowWorks loaded every deep-water cell read as open ground, so a
    /// waterproof conduit crossing a canal lay on the water as a plain cord instead of diving (matrix MX_F60_T15_S0: 0 of 2
    /// water stubs). Rule: water terrain whose DEF is impassable is Water whatever the path grid says (a swimmer crosses
    /// it; a cord still cannot lie on it). Verse-free so the selftest runs the production rule.</summary>
    internal static class SnapshotBlock
    {
        /// <summary>A real wall, by what the building is, never by its name: the game itself calls it one (BuildingProperties.isWall), or
        /// it holds a roof, fills its cell (an embrasure fills 0.75 to 0.95 of it) and draws linked to its neighbours. Asked only of
        /// an impassable building. A tank, a machine, a statue, a vent, a thruster and large furniture fail it
        /// (RIMMANDRAKE_GIMME_SOME_SLACK_DRAWS_A_WALL_PLATE_WHERE_A: a wall plate stood on the floor under a liquid tank).</summary>
        internal static bool RealWall(bool gameWall, bool holdsRoof, float fill, bool linked) =>
            gameWall || (holdsRoof && fill >= WallFillMin && linked);

        /// <summary>The least fill of a building that counts as filling its cell.</summary>
        internal const float WallFillMin = 0.5f;

        /// <summary>Rock: natural rock, and what links as rock alone and not as a wall (collapsed rock, a salt deposit, a cave plug), smoothed
        /// stone excepted: that is a wall.</summary>
        internal static bool RealRock(bool natural, bool holdsRoof, bool linksAsRock, bool linksAsWall, bool smoothed) =>
            natural || (holdsRoof && linksAsRock && !linksAsWall && !smoothed);

        /// <summary>null = open ground (the cord may lie there), else the block kind.
        /// walkable: the path grid's answer; hasEdifice/edificeRock/edificePowered/edificeWall: the edifice on the cell (RealRock, a power
        /// comp, RealWall); water: TerrainDef.IsWater; terrainImpassable: TerrainDef.passability == Impassable;
        /// edificeCorners: the edifice's def declares CordEntryMode.Corners. A wall plate stands only on Wall and a rock hole only on Rock:
        /// any other impassable building is Cover, and impassable ground with no building is met at its edge as water is.</summary>
        internal static BlockKind? Of(bool walkable, bool hasEdifice, bool edificeRock, bool edificePowered,
                                    bool water, bool terrainImpassable, bool edificeCorners, bool edificeWall)
        {
            if (!hasEdifice && water && terrainImpassable) return BlockKind.Water;
            // RIMMANDRAKE_DECLARE_CORD_ENTRY_SLACK_NAMES_NO_FLOWWORKS_DEVICE: a device that declares corner entry (CordEntry) is a
            // Device block even when pawns walk through it (FlowWorks' pump is PassThroughOnly): the conduit under it is hidden and
            // its cords come in at a corner (CordGraph.CornerUnder), never along the cell's centre line through a pipe port
            if (hasEdifice && edificeCorners) return BlockKind.Device;
            if (walkable) return null;
            if (hasEdifice) return edificeRock ? BlockKind.Rock : edificePowered ? BlockKind.Device : edificeWall ? BlockKind.Wall : BlockKind.Cover;
            return water || terrainImpassable ? BlockKind.Water : BlockKind.Cover;
        }
    }
}
