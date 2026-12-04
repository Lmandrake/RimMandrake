// Gimme Some Slack core: Verse-free (see CordMath.cs header).
// RIMMANDRAKE_FIX_GIMMESOMESLACK_GROUND_CORDS_FLAT_ON_ONE_SEVEN, faults 2 and 3 (owner, ArchBig, 2026-12-04: "The holes where the cables went into the
// walls are gone"; Modern: "the plug on the wall is missing"). The pieces GSS draws on a wall's face (the hole plate, the wall outlet, the cord's lead
// into the hole, the plug seated on a side outlet, a hanging tail) printed at BuildingOnTop - 0.02: over every wall at Building, under a wall lamp
// (BuildingOnTop) in the same cell. The Patches mod's South-draws-front rule (mandrake.rm.patches, "Southern things draw in front") prints every
// building on Building..BuildingOnTop on the common layer (BuildingOnTop) lifted by how far south it stands (SouthDrawsFrontKernel.BuildingAltitude:
// up to 0.30 above BuildingOnTop, minus one LayerTie per layer below it). A wall then printed over the pieces (6.4647 against 6.2015 at row 45 of a
// 250-row map) and, writing depth, hid them. So over a wall that rule lifts, a piece prints in that wall's row band: half a tie under the row's
// BuildingOnTop slot, over its Building and BuildingBelowTop slots, under its BuildingOnTop things (a wall lamp), as before the lift.
namespace RimMandrake.GimmeSomeSlack.Core
{
    internal static class FaceAltitude
    {
        /// <summary>The wall faces' pieces against BuildingOnTop when no rule lifts the wall: just under it, over every wall, so a wall lamp hangs
        /// in front of a plate in its cell.</summary>
        public const float Lift = -0.02f;

        /// <summary>The altitude a wall-face piece prints at. <paramref name="liftedRowTop"/>: null when the wall it sits on prints at its own layer
        /// (vanilla, or South-draws-front off or absent); else the altitude South-draws-front gives a BuildingOnTop thing in that wall's row.
        /// <paramref name="step"/> orders the pieces against depth-writing things only when unlifted (the plate +0.002, its lead +0.003, a plug
        /// over its outlet +0.004); the pieces order among themselves by render queue either way (CordMaterials.FaceQueue, OverFaceOf).</summary>
        public static float Of(float buildingOnTop, float step, float? liftedRowTop, float tie) =>
            liftedRowTop.HasValue ? liftedRowTop.Value - 0.5f * tie : buildingOnTop + Lift + step;
    }
}
